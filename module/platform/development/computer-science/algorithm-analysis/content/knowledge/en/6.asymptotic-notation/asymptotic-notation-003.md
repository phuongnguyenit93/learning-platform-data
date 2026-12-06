# Definition of Θ and conditions for a tight bound

When analyzing an algorithm, we often want to know at what order the cost grows as the input size increases. An upper bound tells us the cost does not grow faster than a certain level; a lower bound tells us the cost cannot be smaller than a certain level. When both bounds have the same order, we have an **asymptotic tight bound**, denoted \(\Theta\).

The \(\Theta\) notation helps answer the question: from a sufficiently large input size onward, is the cost function bounded both above and below by constants multiplied by the same benchmark function?

This lesson belongs to the **Computer Science Algorithm Analysis** course, focusing on analyzing the correctness, time, and memory of algorithms as a function of input scale. We will build the formal definition, relate \(\Theta\) to \(O\) and \(\Omega\), learn how to prove using two constants and a threshold, and then apply it to specific loops, sums, and algorithms.

After this lesson, you will be able to:

- State the definition of \(\Theta(g(n))\) using constants \(c_1,c_2\) and threshold \(n_0\).
- Explain why both an upper bound and a lower bound are needed simultaneously.
- Prove a function belongs to \(\Theta(g(n))\) using inequalities.
- Refute a \(\Theta\) claim when one of the two sides cannot be satisfied.
- Distinguish a tight asymptotic bound from exact equality or asymptotic equivalence.
- Use \(\Theta\) to describe the time and memory of algorithms with clear assumptions.

## 1. Meaning of an asymptotic tight bound

Suppose the running time of an algorithm is modeled by:

\[
T(n)=5n^2+8n+12,
\]

where \(n\) is the input size. When \(n\) is large, the term \(5n^2\) dominates the growth rate; the remaining two terms are of lower order.

We can prove there exist positive constants \(c_1,c_2\) and a threshold \(n_0\) such that:

\[
c_1n^2\leq T(n)\leq c_2n^2
\quad\text{for all }n\geq n_0.
\]

When this holds, we write:

\[
T(n)=\Theta(n^2).
\]

This conclusion says that the cost grows at the same order as \(n^2\), up to fixed multiplicative factors. It provides more information than a single upper bound such as \(T(n)=O(n^3)\).

A tight bound does not tell us the exact running time in seconds, nor does it determine the execution constants on a real machine. It describes the growth order of the cost function in the chosen model.

## 2. Formal definition

Given two functions \(f(n)\) and \(g(n)\), where \(g(n)\) is positive from some threshold onward. For non-negative cost functions, we say:

\[
f(n)=\Theta(g(n))
\]

if there exist constants \(c_1>0\), \(c_2>0\), and \(n_0\) such that:

\[
\boxed{
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\quad\text{for all }n\geq n_0
}
\]

If the domain of \(n\) is the positive integers, \(n_0\) is usually chosen to be a positive integer. What is important is that \(c_1,c_2,n_0\) must be fixed after being chosen; they must not change with each value of \(n\).

For functions that can take negative values, a general form uses absolute values:

\[
f(n)=\Theta(g(n))
\iff
\exists c_1,c_2>0,\ n_0:
\quad
c_1|g(n)|\leq |f(n)|\leq c_2|g(n)|
\]

for all \(n\geq n_0\), while \(g(n)\) is not equal to \(0\) from some threshold onward. In algorithm analysis, cost functions are usually non-negative, so we mainly use the definition without absolute values.

### Role of each component

| Component | Meaning | Requirement |
|---|---|---|
| \(f(n)\) | Cost function to analyze | Usually number of operations, modeled time, or memory |
| \(g(n)\) | Benchmark function for comparison | Positive from a threshold onward in standard usage |
| \(c_1\) | Factor creating the lower bound | Positive constant, independent of \(n\) |
| \(c_2\) | Factor creating the upper bound | Positive constant, independent of \(n\) |
| \(n_0\) | Threshold where both bounds begin to apply | Both inequalities must hold for all \(n\geq n_0\) |

We can visualize this as:

\[
\underbrace{c_1g(n)}_{\text{lower bound}}
\ \leq\
\underbrace{f(n)}_{\text{function to bound}}
\ \leq\
\underbrace{c_2g(n)}_{\text{upper bound}}.
\]

The lower bound ensures the function is not smaller than a positive multiple of \(g(n)\); the upper bound ensures the function is not larger than a fixed multiple of \(g(n)\). When both hold, \(f\) and \(g\) have the same growth order.

### The order of quantifiers is very important

The definition has the structure:

\[
\exists c_1>0,\ \exists c_2>0,\ \exists n_0:
\quad
\forall n\geq n_0,\ 
c_1g(n)\leq f(n)\leq c_2g(n).
\]

This means we choose the three constants first, and then the inequalities must hold for all inputs beyond the threshold. One must not choose a different \(c_1\), \(c_2\) for each \(n\).

It is not necessary to find optimal constants or the smallest threshold. One valid set of values is enough to prove it.

## 3. Relationship among Θ, O, and Ω

The three notations describe different types of bounds:

| Notation | Typical condition | Meaning |
|---|---|---|
| \(O(g(n))\) | \(f(n)\leq c_2g(n)\) from a threshold onward | Asymptotic upper bound |
| \(\Omega(g(n))\) | \(f(n)\geq c_1g(n)\) from a threshold onward | Asymptotic lower bound |
| \(\Theta(g(n))\) | \(c_1g(n)\leq f(n)\leq c_2g(n)\) from a threshold onward | Upper and lower bounds of the same order |

For non-negative functions with \(g(n)\) positive from a threshold onward:

\[
\boxed{
f(n)=\Theta(g(n))
\iff
f(n)=O(g(n))
\ \text{and}\
f(n)=\Omega(g(n)).
}
\]

This is the most important way to understand it: to prove \(\Theta\), we must prove both sides.

If we only have an upper bound, we do not yet know whether the function actually reaches that order. If we only have a lower bound, we do not yet know whether the function grows much faster.

### Example of an upper bound looser than the tight bound

For \(n\geq 1\):

\[
n^2\leq n^3.
\]

Therefore:

\[
n^2=O(n^3).
\]

However, \(n^2\) does not belong to \(\Theta(n^3)\), because there exists no \(c_1>0\) such that:

\[
c_1n^3\leq n^2
\]

for all sufficiently large \(n\). Dividing both sides by \(n^2\) gives \(c_1n\leq 1\), which cannot hold when \(n\) grows without bound.

We have a more precise conclusion:

\[
n^2=\Theta(n^2),
\]

and at the same time \(n^2=O(n^3)\). The bound \(O(n^3)\) is true but looser than necessary.

## 4. How to prove a function belongs to Θ

A direct proof usually has five steps:

1. Identify \(f(n)\), \(g(n)\), and the domain of \(n\).
2. Find a threshold \(n_0\) so that simple inequalities become true.
3. Prove the lower bound \(c_1g(n)\leq f(n)\).
4. Prove the upper bound \(f(n)\leq c_2g(n)\).
5. Explicitly state the constants and conclude according to the definition.

The two sides can be proved in either order. The important thing is not to miss either side.

### Example 1: Quadratic polynomial

Consider:

\[
f(n)=5n^2+3n+8.
\]

We want to prove \(f(n)=\Theta(n^2)\).

For \(n\geq 1\), all terms are non-negative, so:

\[
5n^2\leq 5n^2+3n+8.
\]

This is the lower bound with \(c_1=5\).

On the other hand, for \(n\geq 1\):

\[
3n\leq 3n^2,\qquad 8\leq 8n^2.
\]

Therefore:

\[
\begin{aligned}
5n^2+3n+8
&\leq 5n^2+3n^2+8n^2\\
&=16n^2.
\end{aligned}
\]

This is the upper bound with \(c_2=16\).

Choose \(n_0=1\), we have:

\[
5n^2\leq f(n)\leq 16n^2
\quad\text{for all }n\geq 1.
\]

Therefore:

\[
\boxed{5n^2+3n+8=\Theta(n^2).}
\]

### Example 2: Linear function plus a constant

Consider:

\[
f(n)=7n+12.
\]

For \(n\geq 1\):

\[
7n\leq 7n+12\leq 19n.
\]

Choose \(c_1=7\), \(c_2=19\), \(n_0=1\). Hence:

\[
\boxed{7n+12=\Theta(n).}
\]

### Example 3: Function with a logarithm

Consider:

\[
f(n)=4n\log_2n+6n,\qquad n\geq 2.
\]

We want to prove \(f(n)=\Theta(n\log n)\).

Since \(\log_2n\geq 1\) when \(n\geq 2\), we have:

\[
4n\log_2n
\leq f(n).
\]

That is the lower bound with \(c_1=4\).

At the same time:

\[
6n\leq 6n\log_2n,
\]

so:

\[
f(n)\leq 10n\log_2n.
\]

Choose \(c_2=10,n_0=2\). Conclusion:

\[
\boxed{4n\log_2n+6n=\Theta(n\log n).}
\]

### Example 4: Function with a floor

Consider:

\[
f(n)=\left\lfloor\frac{n}{2}\right\rfloor.
\]

For \(n\geq 2\):

\[
\frac{n}{4}\leq
\left\lfloor\frac{n}{2}\right\rfloor
\leq \frac{n}{2}.
\]

Choose \(c_1=1/4,c_2=1/2,n_0=2\). Therefore:

\[
\boxed{\left\lfloor\frac{n}{2}\right\rfloor=\Theta(n).}
\]

This example reminds us that rounding usually does not change the growth order if we can find two valid linear bounds.

## 5. Using the ratio to check the Θ condition

If \(g(n)>0\) from a threshold onward, the definition can be rewritten by dividing by \(g(n)\):

\[
f(n)=\Theta(g(n))
\]

if and only if there exist \(c_1,c_2>0,n_0\) such that:

\[
c_1\leq \frac{f(n)}{g(n)}\leq c_2
\quad\text{for all }n\geq n_0.
\]

In other words, the ratio \(f(n)/g(n)\) must be bounded above and simultaneously bounded below by a positive number.

This perspective is useful when the expression has many terms or when we know the limiting behavior of the ratio.

### Case of a finite positive limit

If:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=L
\]

with \(0<L<\infty\), then \(f(n)=\Theta(g(n))\).

Reason: from the definition of limit, when \(n\) is sufficiently large, the ratio lies in a finite positive interval around \(L\). For example, one can choose:

\[
\frac{L}{2}\leq\frac{f(n)}{g(n)}\leq\frac{3L}{2}.
\]

Therefore, choosing \(c_1=L/2,c_2=3L/2\) suffices.

Example:

\[
f(n)=3n^2+4n+1,\qquad g(n)=n^2.
\]

We have:

\[
\lim_{n\to\infty}\frac{3n^2+4n+1}{n^2}=3.
\]

Since the limit equals a finite positive constant:

\[
f(n)=\Theta(n^2).
\]

### Limit equal to 0 or infinity

If:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0,
\]

then \(f(n)\) is strictly smaller than \(g(n)\) asymptotically, so there cannot be a lower bound \(c_1g(n)\) with \(c_1>0\). Therefore \(f(n)\) does not belong to \(\Theta(g(n))\).

If the ratio grows to infinity, there cannot be an upper bound \(c_2g(n)\), so it also does not belong to \(\Theta(g(n))\).

However, the non-existence of the ratio's limit is not enough to conclude that \(\Theta\) does not hold. The ratio may oscillate while still remaining within a finite positive interval.

### A non-convergent ratio can still be Θ

Consider:

\[
f(n)=n\left(2+\frac{(-1)^n}{2}\right),
\qquad g(n)=n.
\]

The ratio is:

\[
\frac{f(n)}{g(n)}
=2+\frac{(-1)^n}{2}.
\]

The ratio alternates between \(3/2\) and \(5/2\), so it has no limit. However:

\[
\frac32n\leq f(n)\leq\frac52n.
\]

Therefore:

\[
f(n)=\Theta(n).
\]

Conclusion: the necessary condition is that the ratio be bounded above and bounded below by a positive constant; it does not necessarily have to converge.

## 6. Θ is neither exact equality nor asymptotic equivalence

The three expressions below have different meanings.

**Exact equality:**

\[
f(n)=g(n)
\]

means the two functions have the same value at every \(n\) in the domain under consideration.

**Asymptotic tight bound:**

\[
f(n)=\Theta(g(n))
\]

means the two functions bound each other within fixed positive multiplicative factors from a threshold onward.

**Asymptotic equivalence:**

\[
f(n)\sim g(n)
\]

means:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=1.
\]

Asymptotic equivalence is stronger than \(\Theta\). If \(f(n)\sim g(n)\) and \(g(n)\) is positive from a threshold onward, then certainly \(f(n)=\Theta(g(n))\). The converse does not necessarily hold.

Example:

\[
3n^2+4n+1=\Theta(n^2),
\]

but:

\[
\frac{3n^2+4n+1}{n^2}\to 3,
\]

rather than approaching \(1\). Therefore, this function is not asymptotically equivalent to \(n^2\), even though it has the same order \(\Theta(n^2)\).

In algorithm analysis, \(\Theta\) is usually sufficient to describe the growth rate without needing to determine exact coefficients.

## 7. Useful properties of Θ

### 7.1. Symmetry

If \(f(n)=\Theta(g(n))\), then \(g(n)=\Theta(f(n))\), provided both functions are positive from a threshold onward.

Indeed, from:

\[
c_1g(n)\leq f(n)\leq c_2g(n),
\]

we deduce:

\[
\frac{1}{c_2}f(n)\leq g(n)\leq\frac{1}{c_1}f(n).
\]

The two functions can bound each other in both directions.

### 7.2. Transitivity

If:

\[
f(n)=\Theta(g(n))
\quad\text{and}\quad
g(n)=\Theta(h(n)),
\]

then:

\[
f(n)=\Theta(h(n)).
\]

Suppose:

\[
a_1g(n)\leq f(n)\leq a_2g(n)
\]

and:

\[
b_1h(n)\leq g(n)\leq b_2h(n).
\]

Substituting the bounds of \(g(n)\), we get:

\[
a_1b_1h(n)\leq f(n)\leq a_2b_2h(n).
\]

The products of constants are still positive constants, so the \(\Theta\) condition is satisfied.

### 7.3. Multiplying by a positive constant

If \(f(n)=\Theta(g(n))\) and \(a>0\) is a constant, then:

\[
af(n)=\Theta(g(n)).
\]

The factor \(a\) only changes the bounding constants, not the growth order.

### 7.4. Adding two non-negative functions

If \(f(n)=\Theta(g(n))\), \(h(n)=\Theta(k(n))\), and the functions are all non-negative from a threshold onward, with \(g(n)+k(n)\) positive from a threshold onward, then:

\[
f(n)+h(n)=\Theta(g(n)+k(n)).
\]

A commonly used consequence is that if \(f,g\) are non-negative and \(\max\{f(n),g(n)\}\) is positive from a threshold onward, then:

\[
f(n)+g(n)=\Theta(\max\{f(n),g(n)\}).
\]

Because the sum is not smaller than the largest term and not larger than twice the largest term:

\[
\max\{f(n),g(n)\}
\leq f(n)+g(n)
\leq 2\max\{f(n),g(n)\}.
\]

This is the basis for simplifying the total cost of sequential program segments.

### 7.5. Changing logarithms with fixed bases

For fixed \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

The factor \(1/\log_b a\) is a positive constant, so:

\[
\log_a n=\Theta(\log_b n).
\]

Therefore, in asymptotic notation, we usually write \(\Theta(\log n)\) without needing to emphasize the base, as long as the base is fixed and greater than \(1\).

## 8. Combined examples

### Example 1: Total cost of sequential segments

A program has three parts running sequentially with costs:

\[
T_1(n)=4n,\qquad
T_2(n)=3n^2+2n,\qquad
T_3(n)=10.
\]

Total cost:

\[
T(n)=T_1(n)+T_2(n)+T_3(n)
=3n^2+6n+10.
\]

For \(n\geq 1\):

\[
3n^2\leq T(n)\leq 19n^2.
\]

Therefore:

\[
T(n)=\Theta(n^2).
\]

The quadratic part dominates the sum when \(n\) is sufficiently large.

### Example 2: Two nested loops

~~~text
for i = 1 to n:
    for j = 1 to n:
        perform one constant-cost operation
~~~

The loop body runs exactly \(n^2\) times. If each iteration has a positive fixed cost \(c\), the total cost is:

\[
T(n)=cn^2.
\]

Choosing \(c_1=c_2=c\) and \(n_0=1\), we have:

\[
T(n)=\Theta(n^2).
\]

In practice, the total time may also include initialization and loop-control costs; those costs do not change the order if they are still bounded by appropriate constants.

### Example 3: Triangular loop

~~~text
for i = 1 to n:
    for j = 1 to i:
        perform one constant-cost operation
~~~

The number of times the operation is performed is:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}.
\]

For \(n\geq 1\):

\[
\frac12n^2
\leq
\frac{n(n+1)}{2}
\leq n^2.
\]

Hence:

\[
T(n)=\Theta(n^2).
\]

### Example 4: Linear search

Linear search checks elements one by one until the value is found or the array ends.

- Best case: the element is at the first position, cost \(\Theta(1)\).
- Worst case: the element is at the end or does not exist, cost \(\Theta(n)\).
- Average case: if the occurrence position is uniformly distributed and the element is present, the average number of comparisons is \((n+1)/2=\Theta(n)\). If the input model also allows the absent case, the probability of that case must be stated.

Therefore, one should not simply say "linear search is \(\Theta(n)\)" without specifying which cost function is under consideration. A tight bound is always attached to a specific function, such as worst-case cost or expected cost under an input distribution.

### Example 5: Auxiliary memory

An algorithm creates an auxiliary array of \(n\) elements, each using a fixed amount of memory. If it always allocates all \(n\) slots, the auxiliary memory is:

\[
S(n)=cn+d
\]

with appropriate positive constants. Therefore:

\[
S(n)=\Theta(n).
\]

If the algorithm only uses a fixed number of scalar variables, the auxiliary memory can be \(\Theta(1)\). One must distinguish auxiliary memory from memory storing input and output according to the problem's convention.

## 9. Conditions for a Θ conclusion to be meaningful

A \(\Theta\) statement is only accurate when we specify the right function, domain, and model.

### 9.1. Must identify the function being bounded

The same algorithm can have multiple cost functions:

- \(T_{\text{best}}(n)\): best-case time.
- \(T_{\text{worst}}(n)\): worst-case time.
- \(T_{\text{avg}}(n)\): average-case time under the chosen distribution.
- \(S(n)\): memory used.

A conclusion like \(T(n)=\Theta(n\log n)\) is incomplete if it is unknown which case \(T\) represents when that affects the conclusion.

For example, quicksort with a pivot selection that does not guarantee balance has a worst case of \(\Theta(n^2)\), whereas under appropriate assumptions on the input or randomized pivot selection, the expected time can be \(\Theta(n\log n)\).

### 9.2. Must identify the input size

For graph algorithms, the size may depend on both the number of vertices \(V\) and the number of edges \(E\). For arithmetic algorithms, the encoding length of an integer may matter more than its numerical value.

If the input has multiple parameters, one can write:

\[
T(n,m)=\Theta(g(n,m)).
\]

One should not replace \(m\) with \(n\) or \(n^2\) on one's own if the problem has not specified a relationship between the two parameters.

### 9.3. Constants must be independent of the growing variable

If \(n\) is the input size, \(c_1,c_2,n_0\) must not depend on \(n\). They may depend on another parameter if that parameter is held fixed in the analysis, but that assumption must be stated clearly.

For example, if the number of processors \(p\) is treated as fixed, the constants may depend on \(p\). If \(p\) also grows with the input size, \(p\) needs to be kept in the expression.

### 9.4. The benchmark function must match the domain

In the standard definition for cost functions, \(g(n)\) must be positive from a threshold onward. If \(g(n)\) equals \(0\) infinitely many times or changes sign, the standard non-negative inequality form cannot be applied directly. Choose an appropriate domain and definition, or use absolute values in the general case.

If \(f(n)\) equals \(0\) at infinitely many values of \(n\) while \(g(n)>0\), there cannot be a lower bound \(c_1g(n)\leq f(n)\) with \(c_1>0\) on the entire tail. In that case, \(f(n)\) does not belong to \(\Theta(g(n))\).

## 10. Common false claims

### Mistake 1: Proving only the upper bound

From:

\[
f(n)=O(g(n))
\]

one cannot automatically conclude:

\[
f(n)=\Theta(g(n)).
\]

For example, \(f(n)=n\), \(g(n)=n^2\). We have \(n=O(n^2)\), but there is no \(c_1>0\) such that \(c_1n^2\leq n\) for all sufficiently large \(n\).

### Mistake 2: Proving only the lower bound

From \(f(n)=\Omega(g(n))\), it is also not enough to conclude \(\Theta\). For example, \(n^3=\Omega(n^2)\), but \(n^3\) does not belong to \(\Theta(n^2)\) because there is no upper bound \(c_2n^2\).

### Mistake 3: Assuming the largest term determines the entire function without proof

For polynomials with positive coefficients and non-negative terms, the highest-order term usually gives the \(\Theta\) order. However, one must check the domain and signs of coefficients. If there is cancellation between terms, or the function is defined piecewise, one cannot simply look at the largest exponent and conclude.

Example:

\[
f(n)=n^2-n^2+n= n
\]

has linear order, not quadratic.

### Mistake 4: Thinking Θ requires the ratio to have a limit

The \(\Theta\) condition only requires the ratio to lie within a finite positive interval from a threshold onward. The ratio can oscillate and not converge, as in the example \(n(2+(-1)^n/2)\).

### Mistake 5: Confusing Θ with actual running time

Two algorithms both having \(\Theta(n^2)\) time can still differ significantly in measured time due to constants, memory access, I/O, parallelism, and implementation. \(\Theta\) compares growth orders in the chosen model.

### Mistake 6: Forgetting the threshold \(n_0\)

The inequality does not necessarily hold for all small values. However, there must be a fixed threshold such that both sides hold simultaneously for all \(n\geq n_0\). The threshold must not be changed case by case.

## 11. Procedure for proving Θ in exercises and code analysis

When needing to prove a cost function belongs to \(\Theta(g(n))\), present it according to this template:

**Step 1 — State the goal.**

\[
\text{Need to prove } f(n)=\Theta(g(n)).
\]

State the domain of \(n\), assumptions on \(f,g\), and the meaning of the cost function.

**Step 2 — Choose a threshold.**

Find \(n_0\) so that relationships such as \(1\leq n\), \(\log n\geq 1\), or \(n\leq n^2\) apply validly.

**Step 3 — Prove the lower bound.**

Find \(c_1>0\) such that:

\[
c_1g(n)\leq f(n)
\]

for all \(n\geq n_0\).

**Step 4 — Prove the upper bound.**

Find \(c_2>0\) such that:

\[
f(n)\leq c_2g(n)
\]

for all \(n\geq n_0\).

**Step 5 — Conclude.**

Combine the two inequalities and restate the constants:

\[
c_1g(n)\leq f(n)\leq c_2g(n),
\qquad n\geq n_0.
\]

By definition, \(f(n)=\Theta(g(n))\).

### Short presentation template

~~~text
Xét f(n) = ...

Với mọi n >= n0, ta có:
    c1 * g(n) <= f(n)       (cận dưới)

Đồng thời:
    f(n) <= c2 * g(n)       (cận trên)

Chọn c1 > 0, c2 > 0 và n0 cố định.
Vậy với mọi n >= n0:
    c1 * g(n) <= f(n) <= c2 * g(n).

Suy ra f(n) = Theta(g(n)).
~~~

In formal mathematical writing, replace the ellipses with specific transformations. Do not merely write "drop constants and lower-order terms" if the problem asks for a proof by definition.

## 12. Self-check exercises

### Exercise 1 — Polynomial

Prove:

\[
f(n)=9n^2+2n+6=\Theta(n^2).
\]

**Hint:** For \(n\geq 1\), use \(n\leq n^2\) and \(1\leq n^2\). One can choose \(c_1=9\), \(c_2=17\), \(n_0=1\).

### Exercise 2 — Linear function

Prove:

\[
f(n)=5n+20=\Theta(n).
\]

**Hint:** For \(n\geq 1\), \(5n\leq 5n+20\leq 25n\).

### Exercise 3 — Refuting a tight bound

A student claims \(n^2=\Theta(n^3)\). Identify which side cannot be satisfied.

**Hint:** The upper bound \(n^2\leq c_2n^3\) can hold. Check whether there exists \(c_1>0\) such that \(c_1n^3\leq n^2\) for all sufficiently large \(n\).

### Exercise 4 — Oscillating ratio

Given:

\[
f(n)=n\left(3+\frac{(-1)^n}{3}\right).
\]

Prove \(f(n)=\Theta(n)\), even though the ratio \(f(n)/n\) does not converge.

**Hint:** Find the minimum and maximum values of the coefficient inside the parentheses.

### Exercise 5 — Triangular loop

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

Set up the sum of the number of times count is incremented and prove the result is \(\Theta(n^2)\).

**Hint:** Use the formula \(1+2+\cdots+n=n(n+1)/2\), then choose two constants.

### Exercise 6 — Distinguishing cost functions

Linear search has best-case cost \(\Theta(1)\) and worst-case cost \(\Theta(n)\). Do these two conclusions contradict each other? Explain.

**Hint:** The two conclusions apply to two different cost functions. Clearly state the function under consideration before using \(\Theta\) notation.

### Exercise 7 — Ratio condition

Suppose \(g(n)>0\) and:

\[
2\leq \frac{f(n)}{g(n)}\leq 8
\]

for all \(n\geq 12\). Conclude the asymptotic relationship between \(f\) and \(g\), and indicate \(c_1,c_2,n_0\).

**Answer:** \(f(n)=\Theta(g(n))\), with \(c_1=2,c_2=8,n_0=12\).

## 13. Lesson completion criteria

You have mastered the definition of \(\Theta\) and conditions for a tight bound when you can:

- Correctly state the two inequalities and three constants in the definition.
- Explain the role of the threshold \(n_0\) and the order of quantifiers.
- Distinguish upper bound \(O\), lower bound \(\Omega\), and tight bound \(\Theta\).
- Prove a function belongs to \(\Theta(g(n))\) by finding \(c_1,c_2,n_0\).
- Use the ratio \(f(n)/g(n)\) to check both sides of the bound.
- Recognize that a non-convergent ratio can still satisfy the \(\Theta\) condition.
- Distinguish \(\Theta\) from exact equality and asymptotic equivalence.
- Clearly state whether best-case, worst-case, average-case time, or memory is being analyzed.
- Refute a \(\Theta\) conclusion when either the upper or lower bound does not exist.

The \(\Theta\) notation is a tool to express a tight asymptotic bound: the cost function neither grows faster than a fixed multiple of the benchmark function nor is smaller than a fixed positive multiple of that function from a threshold onward. When both sides can be proved and the model, input domain, and cost function are clearly stated, we can accurately describe the growth order of an algorithm within the chosen analysis scope.
