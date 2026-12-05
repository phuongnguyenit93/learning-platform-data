# Transitivity, symmetry of Θ, and relationships among notations

## Learning objectives

After this lesson, you will be able to:

- State precisely the asymptotic definitions of \(O\), \(\Omega\), \(\Theta\), \(o\), and \(\omega\).
- Prove transitivity of asymptotic relations by combining constants.
- Explain why the \(\Theta\) relation is symmetric, whereas \(O\) and \(\Omega\) are not in general.
- Convert between upper bounds, lower bounds, and tight bounds.
- Distinguish inclusion relations among notations from equality between functions.
- Recognize when two functions are incomparable under \(O\), \(\Omega\), or \(\Theta\).
- Apply these properties when simplifying sums, products, and algorithm cost expressions.

## 1. Why study relationships among notations?

When analyzing algorithms, we often do not need to know the exact number of operations for every input size. What matters is the growth rate of the cost as the size \(n\) grows large. Asymptotic notations help describe the growth rate by ignoring multiplicative constants and lower-order effects.

Five commonly encountered notations are:

- \(O(g(n))\): asymptotic upper bound.
- \(\Omega(g(n))\): asymptotic lower bound.
- \(\Theta(g(n))\): asymptotic tight bound.
- \(o(g(n))\): strict upper bound.
- \(\omega(g(n))\): strict lower bound.

These notations are not isolated formulas. They have logical relationships with one another. For example:

- If \(f(n)\) is both \(O(g(n))\) and \(\Omega(g(n))\), then \(f(n)\) is \(\Theta(g(n))\).
- If \(f(n)=\Theta(g(n))\), we also have \(g(n)=\Theta(f(n))\).
- If \(f(n)=O(g(n))\) and \(g(n)=O(h(n))\), then \(f(n)=O(h(n))\).

These properties allow us to chain known bounds, replace functions with functions of the same order, and simplify expressions without having to re-prove everything from scratch.

In this lesson, assume the functions under consideration are non-negative from a sufficiently large threshold onward, and functions used as bounds are positive from a sufficiently large threshold onward. This is the standard assumption when analyzing algorithm time and memory. If a function can be negative or equal to 0 infinitely many times, an appropriate domain and definition must be stated before using the properties below.

## 2. Review of asymptotic notation definitions

### Big O: upper bound

We say \(f(n)=O(g(n))\) if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\leq f(n)\leq c\,g(n)
\qquad\text{for all }n\geq n_0.
\]

This means from a sufficiently large size onward, \(f\) does not grow faster than \(g\), up to a fixed multiplicative factor.

Example:

\[
3n+7=O(n).
\]

For \(n\geq1\), we have \(3n+7\leq10n\), so we can choose \(c=10\) and \(n_0=1\).

### Big Omega: lower bound

We say \(f(n)=\Omega(g(n))\) if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\leq c\,g(n)\leq f(n)
\qquad\text{for all }n\geq n_0.
\]

This means from a sufficiently large size onward, \(f\) grows at least at the rate of \(g\), up to a fixed multiplicative factor.

Example:

\[
3n+7=\Omega(n).
\]

For \(n\geq1\), we have \(3n\leq3n+7\), so we can choose \(c=3\).

### Big Theta: tight bound

We say \(f(n)=\Theta(g(n))\) if there exist constants \(c_1,c_2>0\) and \(n_0\) such that:

\[
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\qquad\text{for all }n\geq n_0.
\]

This means \(f\) and \(g\) have the same asymptotic growth order: each function bounds the other by a multiplicative constant.

From the definitions, we have:

\[
f(n)=\Theta(g(n))
\iff
\big(f(n)=O(g(n))\ \text{and}\ f(n)=\Omega(g(n))\big).
\]

Example:

\[
3n+7=\Theta(n).
\]

### Little o: strict upper bound

We say \(f(n)=o(g(n))\) if for every constant \(c>0\), there exists \(n_0\) such that:

\[
0\leq f(n)<c\,g(n)
\qquad\text{for all }n\geq n_0.
\]

If \(g(n)>0\) from a threshold onward, this is equivalent to:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0.
\]

Example:

\[
n=o(n\log n)
\]

because \(n/(n\log n)=1/\log n\) approaches 0.

### Little omega: strict lower bound

We say \(f(n)=\omega(g(n))\) if for every constant \(c>0\), there exists \(n_0\) such that:

\[
0\leq c\,g(n)<f(n)
\qquad\text{for all }n\geq n_0.
\]

When the functions are sufficiently large and positive, this is equivalent to:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty.
\]

Example:

\[
n\log n=\omega(n).
\]

### Quick comparison table

| Notation | Meaning | Inequality form from a threshold |
|---|---|---|
| \(O(g)\) | Upper bound | \(f\leq c g\) |
| \(\Omega(g)\) | Lower bound | \(f\geq c g\) |
| \(\Theta(g)\) | Tight bound | \(c_1g\leq f\leq c_2g\) |
| \(o(g)\) | Strictly smaller | For all \(c>0\), \(f<c g\) |
| \(\omega(g)\) | Strictly larger | For all \(c>0\), \(f>c g\) |

The constants and thresholds may differ across statements. The same \(c\) or \(n_0\) is not required for all relations.

## 3. Transitivity of Big O

Transitivity says that if one function is bounded above by a second function, and the second function is bounded above by a third function, then the first function is also bounded above by the third function.

**Proposition:** If

\[
f(n)=O(g(n))
\quad\text{and}\quad
g(n)=O(h(n)),
\]

then:

\[
f(n)=O(h(n)).
\]

### Proof

From \(f(n)=O(g(n))\), there exist \(c_1>0\), \(n_1\) such that:

\[
f(n)\leq c_1g(n)
\qquad(n\geq n_1).
\]

From \(g(n)=O(h(n))\), there exist \(c_2>0\), \(n_2\) such that:

\[
g(n)\leq c_2h(n)
\qquad(n\geq n_2).
\]

Choose:

\[
n_0=\max(n_1,n_2).
\]

When \(n\geq n_0\), both inequalities hold. Substituting the second inequality into the first inequality:

\[
f(n)\leq c_1g(n)
\leq c_1c_2h(n).
\]

Since \(c_1c_2>0\) is a constant, we have:

\[
f(n)=O(h(n)).
\]

That is the transitivity of \(O\).

### Example

We know:

\[
n=O(n\log n)
\]

and:

\[
n\log n=O(n^2)
\]

for sufficiently large \(n\). By transitivity:

\[
n=O(n^2).
\]

In algorithm analysis, this allows chaining intermediate bounds. For example, if the cost of a subroutine is bounded by \(g(n)\), and \(g(n)\) is bounded by \(h(n)\), we can use \(h(n)\) as a direct upper bound.

## 4. Transitivity of Big Omega and Big Theta

### Big Omega is also transitive

**Proposition:** If:

\[
f(n)=\Omega(g(n))
\quad\text{and}\quad
g(n)=\Omega(h(n)),
\]

then:

\[
f(n)=\Omega(h(n)).
\]

**Proof:** There exist \(c_1,c_2>0\) and corresponding thresholds such that:

\[
f(n)\geq c_1g(n),
\qquad
g(n)\geq c_2h(n).
\]

For \(n\) larger than both thresholds:

\[
f(n)\geq c_1g(n)
\geq c_1c_2h(n).
\]

Since \(c_1c_2>0\), it follows that \(f(n)=\Omega(h(n))\).

### Big Theta is transitive

**Proposition:** If:

\[
f(n)=\Theta(g(n))
\quad\text{and}\quad
g(n)=\Theta(h(n)),
\]

then:

\[
f(n)=\Theta(h(n)).
\]

**Proof:** From the two \(\Theta\) relations, there exist positive constants such that:

\[
c_1g(n)\leq f(n)\leq c_2g(n)
\]

and:

\[
d_1h(n)\leq g(n)\leq d_2h(n)
\]

when \(n\) is sufficiently large. Combining the two pairs of inequalities:

\[
c_1d_1h(n)\leq f(n)\leq c_2d_2h(n).
\]

The products \(c_1d_1\) and \(c_2d_2\) are still positive constants. Therefore:

\[
f(n)=\Theta(h(n)).
\]

### Example of a chain of relations

Suppose:

\[
f(n)=5n+2,\quad
g(n)=n,\quad
h(n)=2n+10.
\]

We have \(f=\Theta(g)\) and \(g=\Theta(h)\). By transitivity:

\[
f(n)=\Theta(h(n)).
\]

There is no need to find the constants again from scratch if proofs for the two component relations are already available.

## 5. Why is Θ symmetric?

This is an important property of the \(\Theta\) notation.

**Proposition:** If:

\[
f(n)=\Theta(g(n)),
\]

then:

\[
g(n)=\Theta(f(n)).
\]

### Proof

By definition, there exist \(c_1,c_2>0\) and \(n_0\) such that:

\[
c_1g(n)\leq f(n)\leq c_2g(n)
\qquad(n\geq n_0).
\]

From the right-hand inequality:

\[
f(n)\leq c_2g(n)
\]

it follows that:

\[
\frac{1}{c_2}f(n)\leq g(n).
\]

From the left-hand inequality:

\[
c_1g(n)\leq f(n)
\]

it follows that:

\[
g(n)\leq\frac{1}{c_1}f(n).
\]

Combining them:

\[
\frac{1}{c_2}f(n)
\leq g(n)
\leq\frac{1}{c_1}f(n).
\]

Both factors \(1/c_2\) and \(1/c_1\) are positive. This is precisely the definition of \(g(n)=\Theta(f(n))\).

### Example

Because:

\[
3n+5=\Theta(n),
\]

we also have:

\[
n=\Theta(3n+5).
\]

Both functions bound each other by multiplicative constants when \(n\) is sufficiently large. We are saying they have the same growth order, not that they have equal values.

### Significance of symmetry

Symmetry allows replacing a function with a function of the same order in asymptotic analysis. If we already know the cost \(T(n)=\Theta(n\log n)\), we can say \(n\log n=\Theta(T(n))\) when the conditions of the definition are satisfied.

This is useful when comparing two ways of writing a cost expression or when wanting to use a simpler form for further calculations.

## 6. Θ is an equivalence relation

A relation is called an equivalence relation if it has all three properties:

1. **Reflexivity:** every object is related to itself.
2. **Symmetry:** if \(a\) is related to \(b\), then \(b\) is related to \(a\).
3. **Transitivity:** if \(a\) is related to \(b\), and \(b\) is related to \(c\), then \(a\) is related to \(c\).

For sufficiently large non-negative functions:

- \(f(n)=\Theta(f(n))\), so \(\Theta\) is reflexive.
- \(f(n)=\Theta(g(n))\Rightarrow g(n)=\Theta(f(n))\), so \(\Theta\) is symmetric.
- \(f(n)=\Theta(g(n))\) and \(g(n)=\Theta(h(n))\Rightarrow f(n)=\Theta(h(n))\), so \(\Theta\) is transitive.

Therefore, \(\Theta\) forms an equivalence relation on the set of appropriate functions. We can group functions with the same growth order into an equivalence class.

For example, the following functions belong to the same class \(\Theta(n)\):

\[
n,\quad 3n+2,\quad 100n-7,\quad \frac{n}{2}+20.
\]

They are not identical at every value, but they have the same asymptotic growth rate.

## 7. Why is Big O not symmetric?

Big O is reflexive and transitive, but **not symmetric in general**.

Consider:

\[
f(n)=n,\qquad g(n)=n^2.
\]

We have:

\[
n=O(n^2)
\]

because \(n\leq n^2\) for \(n\geq1\).

However:

\[
n^2\ne O(n).
\]

If we assume there exists \(c>0\) such that \(n^2\leq cn\) for all sufficiently large \(n\), dividing both sides by \(n>0\) gives \(n\leq c\). This cannot hold for all sufficiently large \(n\).

Therefore:

\[
f=O(g)\not\Rightarrow g=O(f).
\]

### Big Omega is also not symmetric

With the same two functions:

\[
n^2=\Omega(n)
\]

but:

\[
n\ne\Omega(n^2).
\]

Therefore:

\[
f=\Omega(g)\not\Rightarrow g=\Omega(f).
\]

### Relationship between O and Ω when swapping two functions

Although \(O\) is not symmetric, it has a duality relationship with \(\Omega\):

\[
f(n)=O(g(n))
\iff
g(n)=\Omega(f(n)).
\]

Indeed, the inequality:

\[
f(n)\leq c\,g(n)
\]

is equivalent to:

\[
\frac{1}{c}f(n)\leq g(n).
\]

This is a lower bound for \(g\) in terms of \(f\). Note that the relation changes from \(O\) to \(\Omega\), rather than keeping the same notation.

## 8. Relationship among O, Ω, and Θ

The three big notations are directly related through upper and lower bounds:

\[
f(n)=\Theta(g(n))
\iff
\big(f(n)=O(g(n))\ \text{and}\ f(n)=\Omega(g(n))\big).
\]

One can understand this as:

- \(O\) indicates the function does not exceed a certain growth rate.
- \(\Omega\) indicates the function is not lower than a certain growth rate.
- \(\Theta\) combines both, determining the tight growth order.

### Example

Given:

\[
T(n)=4n^2+3n+10.
\]

We have:

\[
T(n)=O(n^2)
\]

and:

\[
T(n)=\Omega(n^2).
\]

Therefore:

\[
T(n)=\Theta(n^2).
\]

If we only prove \(T(n)=O(n^2)\), we only have an upper bound. Logically, the function \(T(n)=n\) is also \(O(n^2)\), yet not \(\Theta(n^2)\). To conclude a tight bound, both sides are required.

### The same function has many O and Ω bounds

If \(f(n)=\Theta(n^2)\), then we also have:

\[
f(n)=O(n^3),\qquad f(n)=O(n^2),
\]

and:

\[
f(n)=\Omega(n),\qquad f(n)=\Omega(n^2).
\]

The loose bounds are still true, but they do not describe the growth order as accurately as the tight bound \(\Theta(n^2)\).

Therefore, whenever possible, use \(\Theta\) to state the tight growth rate. Use \(O\) or \(\Omega\) when the actual goal is to state one side of the bound.

## 9. Relationship between o, ω and the big notations

The two lowercase notations \(o\) and \(\omega\) express stricter relations.

For non-negative functions and sufficiently large positive denominators:

\[
f(n)=o(g(n))
\Rightarrow f(n)=O(g(n)).
\]

However, the converse does not always hold. Example:

\[
n=O(n)
\]

but:

\[
n\ne o(n),
\]

because the ratio \(n/n=1\) does not approach 0.

Similarly:

\[
f(n)=\omega(g(n))
\Rightarrow f(n)=\Omega(g(n)),
\]

but \(f(n)=\Omega(g(n))\) does not necessarily imply \(f(n)=\omega(g(n))\).

Example:

\[
n^2=\Omega(n)
\]

and at the same time:

\[
n^2=\omega(n).
\]

Meanwhile:

\[
n=\Omega(n)
\]

but \(n\ne\omega(n)\).

### Duality relation

We have:

\[
f(n)=o(g(n))
\iff
g(n)=\omega(f(n)).
\]

This is similar to the relationship between \(O\) and \(\Omega\), but applies to strict bounds.

The two strict relations are also transitive. If \(f=o(g)\) and \(g=o(h)\), for each \(c>0\), we can choose a threshold sufficiently large so that \(f<(c/2)g\) and \(g<2h\). Combining the two inequalities gives \(f<ch\), so \(f=o(h)\). Similarly, if \(f=\omega(g)\) and \(g=\omega(h)\), we have \(f=\omega(h)\).

### Little o is not symmetric

Example:

\[
n=o(n^2)
\]

but:

\[
n^2\ne o(n).
\]

Little omega is also not symmetric. If \(f=\omega(g)\), that means \(f\) grows faster than \(g\), so one cannot automatically swap the two functions while keeping \(\omega\).

### Inclusion table

| Stronger relation | Weaker relation always implied |
|---|---|
| \(f=o(g)\) | \(f=O(g)\) |
| \(f=\omega(g)\) | \(f=\Omega(g)\) |
| \(f=\Theta(g)\) | \(f=O(g)\) and \(f=\Omega(g)\) |

The converse of each row does not hold in all cases.

## 10. Some rules for combining functions

Transitivity and symmetry help simplify expressions. In addition, we can combine bounds when adding or multiplying non-negative functions.

### Sum rule

For sufficiently large non-negative \(f,g\):

\[
f(n)+g(n)=\Theta(\max(f(n),g(n))).
\]

Reason:

\[
\max(f,g)\leq f+g\leq2\max(f,g).
\]

Therefore the sum has the same order as the larger term.

If:

\[
f(n)=O(g(n)),
\]

then:

\[
f(n)+g(n)=\Theta(g(n))
\]

when \(g\) is sufficiently large and positive. Since \(g\leq f+g\), we have the lower bound; and \(f\leq cg\) gives \(f+g\leq(c+1)g\), creating the upper bound.

Example:

\[
n^2+5n+7=\Theta(n^2).
\]

The term \(n^2\) dominates the sum when \(n\) is sufficiently large.

### Product rule

If:

\[
f(n)=O(g(n)),
\qquad
h(n)=O(k(n)),
\]

and the functions are sufficiently large and non-negative, then:

\[
f(n)h(n)=O(g(n)k(n)).
\]

We multiply the two upper-bound inequalities to obtain the result. If both relations are \(\Theta\), we also have:

\[
f(n)h(n)=\Theta(g(n)k(n)).
\]

For example, if a loop has \(n\) iterations and each iteration calls an operation costing \(\Theta(\log n)\), the total cost is:

\[
\Theta(n)\cdot\Theta(\log n)
=\Theta(n\log n).
\]

### Constant multiplication rule

For a constant \(a>0\):

\[
a f(n)=\Theta(f(n))
\]

if \(f\) is sufficiently large and non-negative. A fixed multiplicative factor does not change the growth order.

Example:

\[
100n\log n=\Theta(n\log n).
\]

### Adding lower-order terms

If \(f(n)=\Theta(g(n))\) and \(h(n)=O(g(n))\), then:

\[
f(n)+h(n)=\Theta(g(n))
\]

under the non-negativity assumptions. This is how dropping non-dominant terms is formalized.

## 11. When are two functions incomparable?

Not every pair of functions has an \(O\) relation in one direction or the other. There are functions where each is sometimes larger and sometimes smaller than the other, preventing a fixed multiplicative bound in either direction.

Consider two functions:

\[
f(n)=
\begin{cases}
n,&n\text{ even},\\
n^2,&n\text{ odd},
\end{cases}
\qquad
g(n)=
\begin{cases}
n^2,&n\text{ even},\\
n,&n\text{ odd}.
\end{cases}
\]

When \(n\) is even:

\[
\frac{f(n)}{g(n)}=\frac{1}{n}.
\]

When \(n\) is odd:

\[
\frac{f(n)}{g(n)}=n.
\]

The ratio sometimes approaches 0 and sometimes grows without bound. Therefore:

\[
f\ne O(g)
\quad\text{and}\quad
g\ne O(f).
\]

The two functions have no \(\Theta\) relationship with each other.

This example reminds us that asymptotic relations do not always allow ordering all functions into a single total order. In practical algorithm analysis, cost functions usually have familiar monotonic forms, but the definition does not require every function to be comparable.

## 12. How to use the relationships in algorithm analysis

When analyzing an algorithm, the properties can be applied in sequence:

1. Construct the cost expression from loop counts, recursive calls, and inner operations.
2. Find an upper bound by replacing each component with its \(O\) bound.
3. If needing to prove the tight growth rate, also find a lower bound \(\Omega\).
4. Combine both bounds to conclude \(\Theta\).
5. Use transitivity to chain intermediate bounds.
6. Use symmetry of \(\Theta\) when swapping the roles of two functions of the same order.
7. Use \(o\) or \(\omega\) when needing to assert one function grows strictly slower or faster.

### Example: total cost of an algorithm

Suppose an algorithm performs:

- An outer loop of \(n\) iterations.
- Each outer loop iteration calls a binary search function on an array of size \(n\).
- After the loop, the algorithm scans an additional \(n\) elements.

The cost is:

\[
T(n)=n\cdot\Theta(\log n)+\Theta(n).
\]

Using the product rule:

\[
n\cdot\Theta(\log n)=\Theta(n\log n).
\]

Since \(n=O(n\log n)\), using the sum rule:

\[
T(n)=\Theta(n\log n)+\Theta(n)
=\Theta(n\log n).
\]

If one part of the cost is already known to be \(O(n\log n)\) and the remainder is \(O(n)\), we can use transitivity or inclusion relations to choose an appropriate common bound. To conclude \(\Theta\), we still need to ensure there is a corresponding lower bound.

## 13. Common mistakes

- **Assuming O is symmetric.** From \(n=O(n^2)\), one cannot deduce \(n^2=O(n)\).
- **Swapping two functions while keeping the same notation.** The correct duality relation is \(f=O(g)\) is equivalent to \(g=\Omega(f)\).
- **Confusing O with Θ.** An upper bound \(O(n^2)\) does not assert that the algorithm actually grows quadratically.
- **Forgetting to prove both sides of Θ.** To have a tight bound, both an upper bound and a lower bound are needed.
- **Using transitivity without unifying the sufficiently large domain.** One must choose the new threshold as the maximum of the component thresholds.
- **Multiplying or adding bounds while ignoring non-negativity.** The simple rules in this lesson rely on the assumption of sufficiently large non-negative functions.
- **Assuming every pair of functions is comparable.** There are oscillating functions for which neither O relation holds.
- **Confusing \(o\) with O.** \(n=O(n)\) but \(n\ne o(n)\).
- **Confusing \(\omega\) with Ω.** \(n=\Omega(n)\) but \(n\ne\omega(n)\).
- **Treating functions with the same Θ as equal.** They only have the same asymptotic growth order, not necessarily equal values.

## 14. Self-check

### Question 1

If \(f(n)=O(g(n))\) and \(g(n)=O(h(n))\), what can we conclude?

**Answer:** \(f(n)=O(h(n))\). This is the transitivity of Big O; the new bounding constant is the product of the two old constants, and the new threshold is the maximum of the two thresholds.

### Question 2

If \(f(n)=\Theta(g(n))\), does the reverse relation hold?

**Answer:** Yes. \(\Theta\) is symmetric. From \(c_1g\leq f\leq c_2g\), we deduce \((1/c_2)f\leq g\leq(1/c_1)f\).

### Question 3

Why does \(n=O(n^2)\) not imply \(n^2=O(n)\)?

**Answer:** The \(O\) bound only limits the growth rate on one side. \(n^2\) cannot be bounded by \(c n\) with a fixed constant when \(n\) grows arbitrarily.

### Question 4

If \(f(n)=o(g(n))\), which weaker relation always holds?

**Answer:** \(f(n)=O(g(n))\). However, the converse does not always hold; for example, \(n=O(n)\) yet \(n\ne o(n)\).

### Question 5

Given \(T(n)=3n^2+7n+4\). State an upper bound, a lower bound, and conclude the tight bound.

**Answer:** \(T(n)=O(n^2)\), \(T(n)=\Omega(n^2)\), therefore \(T(n)=\Theta(n^2)\).

## Conclusion

Asymptotic notations form a system of relations with clear rules. Big O, Big Omega, and Big Theta are all transitive; Theta alone is also symmetric and reflexive, so it is an equivalence relation on appropriate functions. Big O and Big Omega are not symmetric, but are dual to each other when swapping the two functions. The little-o and little-omega notations describe stricter differences in growth rates. Mastering these relationships helps combine bounds, simplify cost expressions, and make accurate conclusions about the time or memory of algorithms.
