# Asymptotic tight bounds with Big-Theta notation

In **Computer Science Mathematical Foundations**, function growth analysis helps describe the amount of time or memory an algorithm requires as the input size increases. The notation \(O\) is typically used to talk about upper bounds, while \(\Omega\) talks about lower bounds. When we want to describe the exact growth order from both sides, we use **Θ (Theta) notation**.

A function \(f(n)\) belongs to \(\Theta(g(n))\) when, from a sufficiently large input size onward, \(f(n)\) always lies between two fixed positive multiples of \(g(n)\). In other words, the two functions grow at the same order, ignoring constant factors and behavior on small inputs. This lesson presents the formal definition, the relationship between Θ and O and \(\Omega\), how to prove tight bounds, manipulation rules, and how to apply them to loops and algorithms.

## 1. Comparing growth rates

A function describing cost can represent operation count, running time, or memory usage in terms of input size \(n\). As \(n\) increases, what usually matters is the growth trend rather than the value at a single input.

For example, consider two functions:

\[
f(n)=3n^2+5n+7,\qquad g(n)=n^2.
\]

When \(n\) is large, the component \(3n^2\) dominates the lower-order components. The two functions have the same growth order, even though their specific values are not equal.

Θ notation expresses the exact idea of "same growth order". We do not require \(f(n)=g(n)\), nor do we require their ratio to equal 1. It suffices that the ratio stays between two positive constants when \(n\) is sufficiently large.

## 2. Formal definition of Θ

Let \(f(n)\) and \(g(n)\) be two functions that are non-negative from some point onward, with \(g(n)>0\) when \(n\) is sufficiently large. We say:

\[
f(n)\in\Theta(g(n))
\]

if there exist constants \(c_1,c_2>0\) and an integer \(n_0\) such that for all \(n\geq n_0\):

\[
\boxed{c_1g(n)\leq f(n)\leq c_2g(n)}.
\]

The three components in the definition mean:

- \(c_1\) is a positive constant forming the lower bound.
- \(c_2\) is a positive constant forming the upper bound.
- \(n_0\) is the threshold from which both inequalities must hold for all \(n\).

The constants \(c_1,c_2,n_0\) must not depend on \(n\). We can choose different ones for each proof problem.

The condition only needs to hold from \(n_0\) onward. A number of small values may fail to satisfy the inequalities without affecting the asymptotic conclusion.

### Visualizing with two bounds

If \(f(n)\in\Theta(g(n))\), the graph of \(f\) lies between the two curves \(c_1g(n)\) and \(c_2g(n)\) starting from the threshold \(n_0\). The gap between the two curves can be large or small, as long as both coefficients are positive constants.

This means \(f\) grows neither too much slower than \(g\) nor too much faster than \(g\), up to constant ratios.

## 3. Relationship among Θ, O, and Ω

The three notations describe three types of bounds:

**Big O — upper bound**

\[
f(n)\in O(g(n))
\]

if there exist \(c>0,n_0\) such that:

\[
0\leq f(n)\leq cg(n),\qquad n\geq n_0.
\]

**Big Omega — lower bound**

\[
f(n)\in\Omega(g(n))
\]

if there exist \(c>0,n_0\) such that:

\[
0\leq cg(n)\leq f(n),\qquad n\geq n_0.
\]

**Big Theta — two-sided tight bound**

\[
\boxed{\Theta(g(n))=O(g(n))\cap\Omega(g(n))}
\]

in the sense that a function belongs to \(\Theta(g)\) when it simultaneously has an upper bound O and a lower bound \(\Omega\) with respect to the same function \(g\).

### Distinguishing examples

For \(f(n)=3n^2+5n+7\):

- \(f(n)\in O(n^2)\).
- \(f(n)\in\Omega(n^2)\).
- Hence \(f(n)\in\Theta(n^2)\).

This function also belongs to \(O(n^3)\), because \(n^2\) grows no faster than \(n^3\) when \(n\) is large. However, \(f(n)\notin\Theta(n^3)\), because it is impossible to find a positive constant \(c_1\) such that \(c_1n^3\leq f(n)\) for all sufficiently large \(n\).

A function can belong to many different O classes; Θ is typically used to state the tighter growth order.

## 4. Proof using inequalities

The most direct way is to find two positive constants and a threshold \(n_0\) satisfying the definition.

### Example: prove \(3n^2+5n+7\in\Theta(n^2)\)

For \(n\geq1\), we have:

\[
3n^2\leq3n^2+5n+7.
\]

On the other hand, since \(n\leq n^2\) and \(1\leq n^2\) when \(n\geq1\):

\[
\begin{aligned}
3n^2+5n+7
&\leq3n^2+5n^2+7n^2\\
&=15n^2.
\end{aligned}
\]

Thus for all \(n\geq1\):

\[
3n^2\leq3n^2+5n+7\leq15n^2.
\]

Choose \(c_1=3\), \(c_2=15\), \(n_0=1\). By definition:

\[
\boxed{3n^2+5n+7\in\Theta(n^2)}.
\]

### Example: prove \(4n+6\in\Theta(n)\)

For \(n\geq1\):

\[
4n\leq4n+6\leq4n+6n=10n.
\]

Choose \(c_1=4\), \(c_2=10\), \(n_0=1\). Therefore:

\[
4n+6\in\Theta(n).
\]

There is no need to find the smallest constants. They only need to be positive, independent of \(n\), and make both inequalities hold from some threshold onward.

## 5. Proof using limit of ratios

A quick way to compare two functions is to examine the ratio:

\[
\frac{f(n)}{g(n)}.
\]

If the limit exists and:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=L,
\qquad 0<L<\infty,
\]

then:

\[
f(n)\in\Theta(g(n)).
\]

Reason: when the ratio approaches a finite positive constant, from a sufficiently large threshold onward the ratio will lie in an interval with two positive endpoints. For instance, one can choose the interval \([L/2,3L/2]\) when \(n\) is sufficiently large.

### Example

For:

\[
f(n)=3n^2+5n+7,\qquad g(n)=n^2,
\]

we have:

\[
\begin{aligned}
\lim_{n\to\infty}\frac{f(n)}{g(n)}
&=\lim_{n\to\infty}
\left(3+\frac5n+\frac7{n^2}\right)\\
&=3.
\end{aligned}
\]

Since the limit equals 3, a finite positive number:

\[
f(n)\in\Theta(n^2).
\]

### When the limit equals 0 or infinity

If \(f(n)/g(n)\to0\), then \(f\) grows slower than \(g\) in the sense \(f\in o(g)\), and it cannot be that \(f\in\Theta(g)\).

If \(f(n)/g(n)\to\infty\), then \(f\) grows faster than \(g\) in the sense \(f\in\omega(g)\), and it also does not belong to \(\Theta(g)\).

If the limit does not exist, we cannot conclude immediately. The definition of Θ only requires the ratio to be bounded above and below by positive constants; the ratio does not necessarily have to converge.

## 6. Growth order of polynomials

For a polynomial:

\[
p(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0,
\]

if \(a_d>0\), then when \(n\) is sufficiently large, the highest-degree term dominates the lower-degree terms. Therefore:

\[
\boxed{p(n)\in\Theta(n^d)}.
\]

Example:

\[
7n^4-3n^2+20n+1\in\Theta(n^4).
\]

The components \(n^2,n,1\) do not change the tight growth order as \(n\) approaches infinity.

### Why drop constant coefficients?

For every constant \(a>0\):

\[
a\,n^d\in\Theta(n^d).
\]

The coefficient \(a\) is absorbed into \(c_1,c_2\) in the definition. However, this does not mean constant coefficients do not matter in practice: they can significantly affect running time at moderate input sizes.

### Comparison examples

| Function | Θ class |
|---|---|
| \(8n+100\) | \(\Theta(n)\) |
| \(4n^2+3n+1\) | \(\Theta(n^2)\) |
| \(2n^3-7n+9\) | \(\Theta(n^3)\) |
| \(5n^4+n^2\) | \(\Theta(n^4)\) |

## 7. Common algebraic rules

Assume the functions under consideration are non-negative from some point onward and all domain conditions are satisfied.

### Adding functions of the same or different orders

If:

\[
f(n)\in\Theta(g(n)),\qquad
h(n)\in\Theta(k(n)),
\]

then:

\[
f(n)+h(n)\in\Theta(g(n)+k(n)).
\]

A common consequence is that for two non-negative functions with \(\max(f(n),g(n))\) positive from some threshold onward:

\[
f(n)+g(n)\in\Theta(\max(f(n),g(n))).
\]

Example:

\[
n^2+7n+3\in\Theta(n^2),
\]

because \(n^2\) is the fastest-growing component.

### Multiplying functions

If \(f(n)\in\Theta(g(n))\) and \(h(n)\in\Theta(k(n))\), with non-negative functions, then:

\[
f(n)h(n)\in\Theta(g(n)k(n)).
\]

Example:

\[
(3n+1)(2n^2+5)\in\Theta(n^3).
\]

### Multiplying by a positive constant

For \(a>0\):

\[
a f(n)\in\Theta(f(n)).
\]

Multiplying by a positive constant does not change the Θ class.

### Logarithms with different bases

For \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Two logarithms with different bases differ only by a fixed positive factor, so:

\[
\log_a n\in\Theta(\log_b n).
\]

Therefore, in asymptotic analysis, it is usually unnecessary to write the base of a logarithm if the base is a constant greater than 1.

## 8. Comparing common growth classes

Several common growth classes are ordered from slowest to fastest:

\[
1
\prec\log n
\prec n
\prec n\log n
\prec n^2
\prec n^3
\prec2^n
\prec n!.
\]

The notation \(\prec\) on this line denotes a slower growth rate in an asymptotic sense, not an order relation between values at every small \(n\).

| Class | Example scenario |
|---|---|
| \(\Theta(1)\) | Accessing an element by index in an array |
| \(\Theta(\log n)\) | Binary search on sorted data |
| \(\Theta(n)\) | Traversing an entire list |
| \(\Theta(n\log n)\) | Merge sort |
| \(\Theta(n^2)\) | Iterating over all pairs of elements |
| \(\Theta(2^n)\) | Enumerating all subsets of \(n\) elements |

These are typical examples; actual complexity depends on the implementation, cost model, and type of input considered.

## 9. Analyzing loops with Θ

When analyzing pseudocode, we count how many times basic operations are executed and then find the growth class of that total count.

### Single linear loop

```python
for i in range(n):
    process(i)
```

If the function process has cost \(\Theta(1)\), the loop body runs \(n\) times. Total cost:

\[
T(n)=n\cdot\Theta(1)=\Theta(n).
\]

### Two nested loops

```python
for i in range(n):
    for j in range(n):
        process(i, j)
```

The inner body runs \(n\) times for each value of \(i\), and there are \(n\) values of \(i\). Total number of calls:

\[
T(n)=n\cdot n=n^2,
\]

so:

\[
T(n)\in\Theta(n^2).
\]

### Triangular loop

```python
for i in range(1, n + 1):
    for j in range(1, i + 1):
        process(i, j)
```

The number of times the inner body runs is:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2.
\]

Because:

\[
\frac12n^2\leq\frac{n(n+1)}2\leq n^2
\]

for \(n\geq1\), we have:

\[
T(n)\in\Theta(n^2).
\]

### Loop doubling the index

```python
i = 1
while i < n:
    process(i)
    i *= 2
```

After \(k\) iterations, \(i=2^k\). The loop stops when \(2^k\geq n\), so the number of iterations is approximately \(\log_2 n\). Hence:

\[
T(n)\in\Theta(\log n).
\]

### Two sequential loops

If one block runs in \(\Theta(n)\) and the next block runs in \(\Theta(n^2)\), the total cost is:

\[
T(n)=\Theta(n)+\Theta(n^2)=\Theta(n^2).
\]

The faster-growing component dominates the sum when \(n\) is sufficiently large.

## 10. Θ in describing algorithm complexity

When writing \(T(n)\in\Theta(g(n))\), one must clearly state what \(T(n)\) measures and under which case:

- Running time or memory?
- Is the input of size \(n\) measured in number of elements, bits, or string length?
- Are we examining best-case, average-case, or worst-case?
- Does the cost model treat an integer operation as constant or dependent on bit count?

For example, the statement "the algorithm has complexity \(\Theta(n^2)\)" is incomplete if it is unknown what size \(n\) represents and which cost function is being analyzed.

Θ also does not automatically mean the algorithm is optimal. It describes the growth order of the chosen cost function. To conclude optimality, one additionally needs a lower bound for the problem or a proof that no algorithm in the considered model can do better.

## 11. Distinguishing tight bounds from best and worst cases

Θ is a notation about relationships between functions. It is not the name of an input case.

Suppose \(T_{\mathrm{worst}}(n)\) is the worst-case running time and \(T_{\mathrm{best}}(n)\) is the best-case running time. It is possible to have:

\[
T_{\mathrm{worst}}(n)\in\Theta(n^2),
\]

while:

\[
T_{\mathrm{best}}(n)\in\Theta(n).
\]

Both statements are valid because they refer to two different cost functions. Similarly, average-case running time may have its own Θ class.

When presenting results, one should state clearly which cost function is being considered, such as "worst-case running time is \(\Theta(n^2)\)".

## 12. How to prove a function is in Θ

One can use the following procedure:

1. **Identify the function to analyze.** Clearly write \(f(n)\), the domain of \(n\), and the condition for the function to be non-negative.
2. **Propose a comparison function \(g(n)\).** Based on the highest-degree term, loop counts, or algorithm structure.
3. **Find a lower bound.** Prove \(c_1g(n)\leq f(n)\) with a constant \(c_1>0\).
4. **Find an upper bound.** Prove \(f(n)\leq c_2g(n)\) with a constant \(c_2>0\).
5. **Choose a threshold \(n_0\).** State clearly from which value onward both inequalities hold simultaneously.
6. **Conclude using the definition.** Write \(f(n)\in\Theta(g(n))\).

If the limit of the ratio is easy to compute, one can use the limit criterion with a positive and finite result. If the limit does not exist, return to the definition using two inequalities.

## 13. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Assuming \(f\in\Theta(g)\) means \(f=g\) | The two functions only need to lie between two fixed positive multiples of each other from a threshold onward. |
| Proving only an upper bound and concluding Θ | Both an upper bound O and a lower bound \(\Omega\) are required. |
| Thinking constants \(c_1,c_2\) may depend on \(n\) | The constants must be fixed and not vary with the input. |
| Requiring the inequality to hold for all \(n\) | It only needs to hold for all \(n\geq n_0\). |
| Confusing Θ with worst case | Θ describes two bounds of an already specified cost function; that function can be best, average, or worst case. |
| Assuming dropping constant factors means practical performance is the same | Θ ignores constant factors asymptotically; constants can still have a large impact in practice. |
| Assuming every function in O is in Θ | O is only an upper bound; a lower bound of the same order is also needed. |
| Concluding Θ from a ratio limit of 0 | A limit of 0 shows \(f\) is proportionally smaller than \(g\), not of the same order. |

## 14. Self-check

**Question 1.** State the definition of \(f(n)\in\Theta(g(n))\).

**Hint:** There exist \(c_1,c_2>0\) and \(n_0\) such that \(c_1g(n)\leq f(n)\leq c_2g(n)\) for all \(n\geq n_0\).

**Question 2.** Prove \(5n^2+4n+9\in\Theta(n^2)\).

**Hint:** For \(n\geq1\), a lower bound is \(5n^2\); an upper bound can be chosen as \(18n^2\).

**Question 3.** If \(\lim_{n\to\infty}f(n)/g(n)=7\), what can be concluded?

**Hint:** Since 7 is positive and finite, \(f(n)\in\Theta(g(n))\).

**Question 4.** Does the function \(n^2\) belong to \(\Theta(n^3)\)?

**Hint:** No. The ratio \(n^2/n^3=1/n\) approaches 0, so no positive lower bound in terms of \(n^3\) exists.

**Question 5.** A loop runs \(n\) times, each time executing an inner loop that runs \(\log n\) times. Which class does the total number of inner body executions belong to?

**Hint:** \(n\log n\), so it belongs to \(\Theta(n\log n)\).

**Question 6.** If worst-case time belongs to \(\Theta(n^2)\), does that tell us best-case time also belongs to \(\Theta(n^2)\)?

**Hint:** No. The two cases define two different cost functions and must be analyzed separately.

## 15. Connecting to subsequent topics

Θ notation completes the picture of asymptotic growth by combining upper and lower bounds. It helps state the tight growth order of a cost function, compare algorithms, and simplify multi-component expressions.

In computer science, start from the cost model and input size, construct the operation-counting function, and then prove both bounds using positive constants. When using results to compare algorithms, clearly state whether best, average, or worst case is being considered. This presentation gives complexity conclusions a mathematical basis and makes them verifiable.
