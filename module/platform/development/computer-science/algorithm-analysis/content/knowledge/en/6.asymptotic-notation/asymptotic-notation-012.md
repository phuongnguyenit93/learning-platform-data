# O-tilde and O* notations and their hidden factors

## Learning objectives

After this lesson, you will be able to:

- Explain why besides \(O\), \(\Omega\), and \(\Theta\), algorithm analysis also uses shorthand notations such as \(\tilde O\) and \(O^*\).
- Distinguish polylogarithmic factors hidden in \(\tilde O\) from polynomial factors hidden in \(O^*\).
- Accurately interpret a statement like \(\tilde O(n)\) or \(O^*(2^n)\) under the chosen convention.
- Recognize factors that must not be hidden, especially exponential bases and parameters that change the nature of complexity.
- Convert a full cost expression into a shorthand notation form without losing important information.
- Compare algorithms by identifying the visible part of the cost and the hidden part of the cost.
- Clearly state the input size, parameters, and resource model when using shorthand notation.

## 1. Why are Õ and O* notations needed?

In algorithm analysis, the \(O(g(n))\) notation represents an asymptotic upper bound. However, there are areas where cost expressions often contain additional slow factors or factors that do not change the focus of comparison.

For example:

\[
T(n)=O(n\log n),\qquad
T(n)=O(n\log^2 n),\qquad
T(n)=O(n\log^5 n).
\]

If the goal is to focus on the near-linear growth part and temporarily set aside fixed powers of logarithms, one can write these upper bounds in the form:

\[
T(n)=\tilde O(n).
\]

In another group of algorithms, especially exact algorithms with exponential running time, expressions can have the form:

\[
T(n)=O(n^3 2^n),\qquad
T(n)=O(n^7 2^n).
\]

When wanting to focus on the exponential part \(2^n\) and ignore polynomial factors, we often write:

\[
T(n)=O^*(2^n).
\]

These two shorthand notations make expressions shorter and highlight the factor being studied. However, they also lose part of the information. Therefore, one must understand the convention and scope of hidden factors before using them to compare algorithms.

In this lesson, the convention used is:

- \(\tilde O\) (read as soft-O, which can be written using the symbol Õ) hides polylogarithmic factors of the relevant size.
- \(O^*\) (read as O-star) hides polynomial factors of the specified input size.

Different texts and fields sometimes use slightly different variables or hidden scopes. When a paper, textbook, or library defines its own convention, follow the definition at that source.

## 2. Reviewing standard Big O bounds

Before hiding additional factors, we need to know what the full expression says.

For two sufficiently large non-negative functions, we write:

\[
f(n)=O(g(n))
\]

if there exist constants \(c>0\) and \(n_0\) such that:

\[
f(n)\leq c\,g(n)
\qquad\text{for all }n\geq n_0.
\]

Example:

\[
5n\log n+3n=O(n\log n).
\]

Big O already ignores multiplicative constants and non-dominant terms. However, it still retains the \(\log n\) factor. Therefore, \(O(n\log n)\) and \(O(n)\) are two different bounds; one must not drop the logarithm without stating the use of a shorthand notation that permits doing so.

A complexity statement always needs to specify the size variable. In this lesson, \(n\) is usually the number of elements or input size. For problems with multiple parameters, such as number of vertices \(V\), number of edges \(E\), or input size \(N\) and parameter \(k\), one must clearly state which quantity the hidden factor depends on.

## 3. Õ notation: hiding polylogarithmic factors

The \(\tilde O\) notation, commonly called soft-O, is used to ignore factors that are fixed powers of a logarithm.

Under the common single-parameter convention:

\[
f(n)=\tilde O(g(n))
\]

means there exists a constant \(c\geq0\) such that:

\[
f(n)=O\big(g(n)\log^c n\big).
\]

Here \(c\) is a constant independent of \(n\). We can write more explicitly:

\[
\tilde O(g(n))
=
O\big(g(n)\operatorname{polylog}(n)\big),
\]

where \(\operatorname{polylog}(n)\) is a logarithmic power with a fixed exponent, or an expression bounded by such a logarithmic power.

Examples:

\[
n\log n=\tilde O(n),
\]

\[
n\log^2 n=\tilde O(n),
\]

\[
n^2\log^4 n=\tilde O(n^2).
\]

In this way of writing, the \(n\) or \(n^2\) part is retained; fixed exponents of the logarithm are hidden.

### Some interpretations

| Full expression | Shorthand notation |
|---|---|
| \(O(n\log n)\) | \(\tilde O(n)\) |
| \(O(n\log^3 n)\) | \(\tilde O(n)\) |
| \(O(n^2\log^2 n)\) | \(\tilde O(n^2)\) |
| \(O((m+n)\log^4 n)\) | \(\tilde O(m+n)\), if logarithms in \(n\) are the factors allowed to be hidden |

In the last row, the condition on parameters needs to be stated clearly: soft-O notation must indicate which quantity's polylogarithm is being hidden. If the problem has independent \(m\) and \(n\), one should not arbitrarily replace \(\log n\) with \(\log(m+n)\) or vice versa before proving a relationship between them.

### Õ does not mean dropping every slow factor

Soft-O only hides polylogarithmic factors according to the stated convention. It does not permit dropping a polynomial factor like \(n^{0.1}\), \(n\), or an exponential factor like \(2^{\sqrt n}\).

For instance:

\[
n^{1.1}\ne \tilde O(n).
\]

The reason is that the ratio:

\[
\frac{n^{1.1}}{n}=n^{0.1}
\]

cannot be bounded by any fixed logarithmic power when \(n\) grows sufficiently large.

Conversely:

\[
n\log^7 n=\tilde O(n)
\]

because the \(\log^7 n\) factor is polylogarithmic.

## 4. O* notation: hiding polynomial factors

The \(O^*\) notation, read as O-star, is often used in the analysis of exponential algorithms to ignore polynomial factors in the input size.

Under the common single-parameter convention:

\[
f(n)=O^*(g(n))
\]

means there exists a constant \(c\geq0\) such that:

\[
f(n)=O\big(g(n)n^c\big).
\]

In other words, \(O^*(g(n))\) retains the main growth part \(g(n)\), while not displaying a polynomial factor of fixed degree in \(n\).

Examples:

\[
n^3 2^n=O^*(2^n),
\]

\[
n^{10} 1.5^n=O^*(1.5^n),
\]

\[
n^2 3^n=O^*(3^n).
\]

This notation is often useful when analyzing improved exhaustive search algorithms, dynamic programming over subsets, branch-and-bound algorithms, or exact algorithms for hard problems.

### Example: iterating over all subsets

A set of \(n\) elements has \(2^n\) subsets. Suppose an algorithm iterates over each subset and performs at most \(O(n^2)\) work for each subset. The total time is:

\[
T(n)=O(2^n n^2).
\]

When the focus is on the number of subsets, we can write:

\[
T(n)=O^*(2^n).
\]

The \(2^n\) part shows the number of configurations growing exponentially; the \(n^2\) factor is the polynomial cost to process each configuration and is hidden under the O-star convention.

### Must specify which size is hidden

In parameterized algorithms, one commonly distinguishes:

- \(N\): total input size, such as file length or graph size.
- \(k\): structural parameter, such as the size of the sought solution or the width of a partition.

A statement of the form:

\[
T(N,k)=O^*(2^k)
\]

usually means:

\[
T(N,k)=O(2^k N^c)
\]

with a fixed constant \(c\). Here, the polynomial factor is measured in the total input size \(N\), while the exponential dependence on parameter \(k\) is retained.

This is a common way of writing in parameterized algorithms. However, another source may define the hidden scope under its own convention. Therefore, if \(O^*(2^k)\) appears in a document, find out whether the author is hiding a polynomial in \(N\), in \(k\), or in another input size.

## 5. Core differences between Õ and O*

Both notations simplify expressions, but hide different kinds of factors:

| Notation | Factor usually hidden | Example |
|---|---|---|
| \(\tilde O(g(n))\) | Polylogarithmic \(\log^c n\) | \(n\log^4 n=\tilde O(n)\) |
| \(O^*(g(n))\) | Polynomial \(n^c\) | \(n^4 2^n=O^*(2^n)\) |

A logarithmic power grows slower than every positive power of \(n\). Therefore, under the standard conventions above, the factor hidden in soft-O is narrower than the factor hidden in O-star.

Example:

\[
n\log^5 n=\tilde O(n)
\]

and can also be written:

\[
n\log^5 n=O^*(n),
\]

because \(\log^5 n\) is bounded by a polynomial in \(n\) from a sufficiently large threshold onward.

However, the converse is not true:

\[
n^2=O^*(n)
\]

under the convention allowing polynomial hiding, whereas:

\[
n^2\ne\tilde O(n).
\]

The ratio \(n^2/n=n\) is larger than every fixed logarithmic power when \(n\) is sufficiently large.

Therefore, if more detailed comparison is needed, soft-O retains more information than O-star regarding polynomial factors.

## 6. Shorthand notations do not replace standard bounds

The Õ and O-star notations are conventional shorthands. They do not change the definition of Big O, and do not make a bound tight.

Example:

\[
T(n)=O^*(2^n)
\]

does not mean:

\[
T(n)=\Theta(2^n).
\]

The algorithm might take \(n^2 2^n\), \(n^7 2^n\), or another polynomial factor times \(2^n\). All can be written as \(O^*(2^n)\), yet actual running times differ.

Similarly:

\[
T(n)=\tilde O(n)
\]

does not mean \(T(n)=\Theta(n)\). The algorithm might take \(n\log^2 n\), which still matches soft-O of \(n\), yet is not tight linear time.

Remember:

- \(O\), \(\Omega\), \(\Theta\) still carry the meanings of upper bound, lower bound, and tight bound.
- The tilde or asterisk indicates that a certain type of factor is allowed to be hidden in the notation.
- Shorthand notation does not automatically provide a lower bound.
- Shorthand notation does not tell us the specific constant or exponent of the hidden factor.

If a result needs to be checked rigorously, expand the shorthand notation into a full Big O statement with factors explicitly stated.

## 7. What is not allowed to be hidden?

When using Õ or O-star, the goal is to simplify presentation while retaining the important dominant factor. One must not hide a component that changes the essence of the result.

### Do not hide the exponential base

Two expressions:

\[
2^n
\qquad\text{and}\qquad
3^n
\]

differ exponentially. If the actual time has order \(\Theta(3^n)\), it cannot be bounded by \(2^n\) times a polynomial. The ratio:

\[
\frac{3^n}{2^n}=\left(\frac32\right)^n
\]

grows exponentially, not polynomially. Therefore:

\[
O^*(2^n)
\]

cannot be used to describe an algorithm with \(\Theta(3^n)\) time. Knowing only a loose upper bound \(O(3^n)\) is not enough to rule out a better bound such as \(O^*(2^n)\); one must consider the actual growth rate or have an additional lower bound.

The exponential base is crucial information to preserve when comparing exact algorithms.

### Do not hide a superpolynomial factor

Example:

\[
2^{n+\sqrt n}=2^n\cdot2^{\sqrt n}.
\]

The factor \(2^{\sqrt n}\) grows faster than every polynomial in \(n\). Therefore, if the actual time has order \(\Theta(2^{n+\sqrt n})\), one cannot write:

\[
2^{n+\sqrt n}\ne O^*(2^n).
\]

Similarly, this factor is not polylogarithmic so as to be hidden in \(\tilde O(2^n)\). A loose upper bound for a larger expression does not by itself prove that no better upper bound exists; the statement should be read as a description of the actual growth rate or combined with a lower bound.

### Do not arbitrarily drop independent parameters

If time depends on both \(m\) and \(n\), such as:

\[
T(m,n)=O(mn),
\]

one cannot drop \(m\) just because the focus is on \(n\), unless a relationship between \(m\) and \(n\) or which scope is allowed to be hidden has been stated clearly.

In graph algorithms, the number of vertices \(V\) and the number of edges \(E\) can vary independently over a significant domain. An \(O(E+V)\) bound and an \(O(V)\) bound cannot be treated as equivalent without assumptions about graph density.

### Do not confuse hidden factors with additive terms

Suppose:

\[
T(n)=2^n+n^{10}.
\]

Since \(2^n\) is larger than \(n^{10}\) when \(n\) is sufficiently large, we have \(T(n)=\Theta(2^n)\), and therefore also \(O^*(2^n)\).

However, with:

\[
T(n)=2^n+3^n,
\]

the \(3^n\) term dominates, so the growth rate is \(\Theta(3^n)\); the appropriate shorthand bound is \(O^*(3^n)\), not \(O^*(2^n)\).

The sum must be simplified before selecting the main growth part to keep.

## 8. Examples of using Õ in algorithms

### Shortest path finding with a priority queue

A Dijkstra implementation using a binary priority queue usually has a time bound of:

\[
O((V+E)\log V),
\]

where \(V\) is the number of vertices and \(E\) is the number of edges.

If the goal is to focus on the near-linear part in terms of the graph representation size and allow hiding a logarithmic factor, we can write:

\[
\tilde O(V+E).
\]

This way of writing is concise, though it no longer shows the specific logarithmic exponent or queue operation cost.

### Matrix multiplication algorithms faster than the naive approach

An algorithm with \(O(n^2\log n)\) time can be written:

\[
\tilde O(n^2)
\]

if the convention permits hiding polylogarithmic factors in \(n\).

Shorthand notation helps compare the main polynomial degree without repeating logarithmic exponents in every expression. However, when implementing or estimating actual running time, logarithmic exponents and constants can still be very significant.

### When multiple parameters appear together

Suppose an algorithm processes \(V\) vertices, \(E\) edges, and uses a structure with logarithmic cost in \(V\):

\[
T(V,E)=O((V+E)\log V).
\]

We can write:

\[
T(V,E)=\tilde O(V+E)
\]

with the clear convention that the polylogarithmic factor is in \(V\). If there is an additional parameter \(k\) and a logarithmic factor in \(k\), one must clearly state whether both \(\log V\) and \(\log k\) are hidden.

## 9. Examples of using O* in exponential algorithms

### Dynamic programming over subsets

Suppose an algorithm considers all subsets of an \(n\)-element set. There are \(2^n\) subsets. If each subset needs at most \(O(n^2)\) time to update state, the total time is:

\[
T(n)=O(2^n n^2).
\]

When focusing on the exponential number of states, one can write:

\[
T(n)=O^*(2^n).
\]

If an improvement reduces the number of states from \(2^n\) down to \(1.8^n\), then:

\[
T(n)=O^*(1.8^n)
\]

is a significant improvement in the exponential part, even though a hidden polynomial factor may still remain.

### Algorithm with multiple stages

Suppose the time consists of:

\[
T(n)=O(n^4 2^n+n^3 1.5^n).
\]

Since \(2^n\) grows faster than \(1.5^n\), the first term dominates when \(n\) is sufficiently large. Therefore:

\[
T(n)=O(n^4 2^n)=O^*(2^n).
\]

When using O-star, the largest exponential term must be identified first. One cannot pick a smaller base just to make the expression look nicer.

### Parameterized algorithms

In parameterized problems, we often want to separate the dependence on parameter \(k\) from the polynomial part in the total input \(N\).

Example:

\[
T(N,k)=O(2^k N^3)
\]

can be written:

\[
T(N,k)=O^*(2^k)
\]

if the O-star convention hides polynomials in \(N\).

This statement emphasizes that the growth part in the parameter is \(2^k\), while the rest is polynomial in the input size. This is an important form for describing fixed-parameter tractable (FPT) algorithms, when time has the form \(f(k)N^{O(1)}\).

However, not every algorithm with \(O^*(2^k)\) is fast for all values of \(k\). When \(k\) is close to \(N\), the exponential part can still be very large. O-star only helps separate types of dependence; it does not eliminate actual cost.

## 10. Comparing two algorithms when there are hidden factors

Suppose two algorithms have times:

\[
T_A(n)=O(n^2\log n)
\]

and:

\[
T_B(n)=O(n^2\log^4 n).
\]

Both can be written as:

\[
\tilde O(n^2).
\]

That does not mean they have the same running time or the same constants. Algorithm B can be significantly slower because of the extra logarithmic factors.

Similarly, two algorithms:

\[
T_A(n)=O(n^2 2^n),
\qquad
T_B(n)=O(n^8 2^n)
\]

can both be written as \(O^*(2^n)\). This notation is not enough to compare performance at practical sizes if the polynomial factor has a large impact.

When needing to compare more closely, expand the bound:

| Description level | Still-visible information |
|---|---|
| \(O(n^2\log n)\) | Polynomial degree and one logarithm |
| \(\tilde O(n^2)\) | Polynomial degree, logarithmic exponent hidden |
| \(O(n^8 2^n)\) | Exponential base and polynomial factor |
| \(O^*(2^n)\) | Exponential base, polynomial factor hidden |

Therefore, shorthand notation is suitable for structural analysis and high-level comparison. When making implementation decisions, return to detailed expressions, constants, memory, and empirical data.

## 11. How to read and write shorthand notation accurately

When encountering an \(\tilde O\) or \(O^*\) expression, follow these steps:

1. **Identify the cost function:** are we talking about time, memory, operation count, I/O count, or another quantity?
2. **Identify the input size:** \(n\), \(N\), \(V\), \(E\), or parameter \(k\)?
3. **Find the document's convention:** which variable's polylogarithm is soft-O hiding? Which size's polynomial is O-star hiding?
4. **Expand the hidden part:** rewrite as \(O(g(n)\log^c n)\) or \(O(g(n)n^c)\) with the appropriate scope.
5. **Check the retained part:** exponential bases, key parameters, and dominant terms must still appear.
6. **Compare at the same level of detail:** do not compare a full bound with a bound that has hidden many factors while ignoring the lost information.
7. **Note the convention:** if the document defines its own notation, follow that exact convention consistently.

### Interpretation templates

- \(T(n)=\tilde O(n)\): there exists a constant \(c\) such that \(T(n)=O(n\log^c n)\), under the soft-O convention in \(n\).
- \(T(n)=O^*(2^n)\): there exists a constant \(d\) such that \(T(n)=O(2^n n^d)\), under the O-star convention in \(n\).
- \(T(N,k)=O^*(2^k)\): usually means \(T(N,k)=O(2^k N^d)\), if polynomials are hidden in the total input size \(N\).

One should not simply write "hides small factors" or "ignores unimportant parts". Polylogarithmic and polynomial are two specifically defined classes of factors; a factor may be small at one size yet change the complexity class as the size increases.

## 12. Relationship with time, memory, and algorithm guarantees

A shorthand notation does not by itself state which type of resource is being measured. Example:

\[
T(n)=O^*(2^n)
\]

is a time bound if \(T\) is defined as running time. If the algorithm needs memory \(S(n)=O(2^n)\), one cannot infer that memory is also \(O^*(2^n)\) solely from the time bound. Each resource needs to be analyzed separately.

Similarly, one must specify whether the bound is speaking about:

- Worst case.
- Expectation over the algorithm's randomness.
- Expectation over an input distribution.
- A high-probability guarantee.
- Amortized cost over a sequence of operations.

For example, \(O^*(2^n)\) in the worst case differs from \(O^*(2^n)\) for expected time. The O-star notation only describes the type of factor hidden; it does not replace the description of the guarantee.

When evaluating algorithms on large data, I/O and memory must also be considered. An algorithm with \(\tilde O(n)\) CPU time yet requiring \(O(n^2)\) memory may not be feasible on large inputs. Do not let shorthand notation obscure the resource that is the bottleneck.

## 13. Common mistakes

- **Treating Õ and O as the same notation.** Soft-O additionally hides polylogarithmic factors, whereas standard Big O keeps them in the expression.
- **Treating O* as hiding only constants.** O-star typically hides polynomial factors, which are much larger than constants.
- **Assuming O* can hide anything.** It is not allowed to conceal a superpolynomial factor or change an exponential base.
- **Confusing polylogarithmic with polynomial.** \(\log^c n\) and \(n^\epsilon\) have different growth rates.
- **Omitting independent parameters.** It is necessary to state clearly whether the polynomial is hidden in \(N\), \(k\), or another quantity.
- **Comparing bounds at different levels of detail.** Two algorithms both in \(O^*(2^n)\) can still have very different practical running times.
- **Inferring a tight bound from a shorthand upper bound.** \(O^*(2^n)\) does not mean \(\Theta(2^n)\).
- **Forgetting the resource type.** A time bound is not automatically a memory bound.
- **Using notation without defining the convention.** Different fields or texts may choose different size variables for the hidden part.

## 14. Self-check

### Question 1

An algorithm has time \(O(n\log^3 n)\). How can this bound be written using soft-O?

**Answer:** \(\tilde O(n)\), under the convention hiding fixed powers of logarithms in \(n\).

### Question 2

An algorithm has time \(O(n^5 2^n)\). How can it be written using O-star?

**Answer:** \(O^*(2^n)\), because \(n^5\) is a polynomial factor in the input size.

### Question 3

Can we conclude \(n^2=\tilde O(n)\)?

**Answer:** No. The factor \(n\) is not polylogarithmic. The ratio \(n^2/n=n\) is larger than every \(\log^c n\) with fixed \(c\) when \(n\) is sufficiently large.

### Question 4

An algorithm has time \(\Theta(2^{n+\sqrt n})\). Can we write \(O^*(2^n)\)?

**Answer:** No. The factor \(2^{\sqrt n}\) is not bounded by a polynomial in \(n\), so it cannot be hidden in O-star.

### Question 5

In parameterized algorithms, what does a statement \(O^*(2^k)\) usually need clarified?

**Answer:** It is necessary to specify whether the polynomial is hidden in the total input size \(N\), in parameter \(k\), or in another variable. The common convention is \(O(2^k N^c)\) with fixed \(c\).

## Conclusion

The \(\tilde O\) and \(O^*\) notations help simplify complexity expressions by hiding specified classes of factors. Soft-O typically hides logarithmic powers, while O-star typically hides polynomial factors in the input size. They are useful when wanting to focus on the main growth part such as polynomial degree or exponential base, yet do not remove the responsibility to clearly state parameters, resource types, and the guarantee under consideration. When comparing algorithms or drawing rigorous conclusions, expand the hidden part to know exactly what information has been omitted.
