# Meaning of expressions with O in the exponent

In algorithm analysis, we often encounter expressions such as \(2^{O(n)}\), \(2^{O(\log n)}\), \(2^{O(n\log n)}\), or \(n^{O(1)}\). Here, the letter \(O\) lies inside the exponent, so the meaning of the expression differs from writing \(O(2^n)\). Properly understanding the position of asymptotic notation helps classify algorithms, compare growth rates, and avoid false conclusions about whether an algorithm is polynomial or exponential.

This lesson explains how to read and interpret expressions with \(O\) in the exponent, their relationships to familiar growth classes, how to change bases, and how to handle them when adding or multiplying costs. Examples are connected to state counts, subset exhaustion, permutations, and running time as a function of input size.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The learning scope also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

## 1. Reading notation with O in the exponent

Consider the expression:

\[
T(n)=2^{O(f(n))}.
\]

It is read as "\(T(n)\) is bounded above by an exponential function whose exponent belongs to \(O(f(n))\)". In other words, the growth part inside the exponent is bounded in terms of \(f(n)\).

For non-negative cost functions and \(f(n)\) non-negative when \(n\) is sufficiently large, the practical interpretation is: there exist constants \(c>0\), \(C>0\), and \(n_0\) such that:

\[
T(n)\le C\,2^{c f(n)}
\qquad\text{for all }n\ge n_0.
\]

When \(f(n)\) grows without bound, the fixed outer multiplicative factor \(C\) can usually be absorbed by adjusting the constant in the exponent. This notation is an **asymptotic upper bound**. It does not assert that \(T(n)\) must equal \(2^{c f(n)}\), nor does it provide a lower bound.

For example, if:

\[
T(n)\le 2^{5n+3},
\]

then one can write \(T(n)=2^{O(n)}\), because \(5n+3=O(n)\).

Similarly, if \(T(n)\le 7\cdot 2^{2n}\), we still have \(T(n)=2^{O(n)}\). Both the outer factor 7 and the factor 2 in the exponent are constants, so they do not change the \(2^{O(n)}\) form.

### 1.1. Meaning of O in the right position

The position of \(O\) determines which part is bounded:

- \(O(2^n)\): the entire cost function is bounded above by a constant times \(2^n\).
- \(2^{O(n)}\): the exponent is bounded above by a linear function in \(n\).
- \(O(n^2)\): the entire cost function is bounded above by a quadratic polynomial.
- \(n^{O(1)}\): the exponent of base \(n\) is some constant, so it has a polynomial bound.

One must not drop parentheses or move \(O\) across exponentiation without justification. The two notations \(O(2^n)\) and \(2^{O(n)}\) are related but not equivalent.

### 1.2. O in the exponent is not a specific number

The expression \(2^{O(n)}\) does not mean \(2^{O}\), nor does it mean \(O\) is a constant substituted directly into the exponent. \(O(n)\) denotes a class of functions with a linear upper bound. Therefore, \(2^{O(n)}\) describes a growth class.

If needing to state a specific bound, write the constant explicitly, such as:

\[
T(n)\le 2^{3n+2}
\]

or:

\[
T(n)=O(2^{3n}).
\]

If only needing to classify by growth order, \(2^{O(n)}\) is usually concise and sufficient.

## 2. Distinguishing \(2^{O(n)}\) and \(O(2^n)\)

This is the easiest pair of notations to confuse.

### 2.1. \(O(2^n)\): upper bound on the entire function

If:

\[
T(n)=O(2^n),
\]

then there exist a constant \(C>0\) and \(n_0\) such that:

\[
T(n)\le C\,2^n,\qquad n\ge n_0.
\]

The exponent is fixed to be \(n\); the constant only multiplies on the outside.

### 2.2. \(2^{O(n)}\): upper bound on the exponent

If:

\[
T(n)=2^{O(n)},
\]

then the exponent can be \(cn\), \(5n+2\), \(n/10\), or another function bounded above by a constant multiple of \(n\). For instance:

\[
2^{2n},\quad 2^{5n+2},\quad 3^n
\]

all belong to the form \(2^{O(n)}\).

In particular, \(3^n=2^{n\log_2 3}\), where \(\log_2 3\) is a constant, so \(3^n=2^{O(n)}\).

### 2.3. Relationship between the two notations

For non-negative cost functions, \(O(2^n)\) is a more specific bound and lies within the class \(2^{O(n)}\):

\[
O(2^n)\ \subseteq\ 2^{O(n)}.
\]

The converse is not true. Example:

\[
T(n)=2^{2n}=4^n
\]

belongs to \(2^{O(n)}\), yet does not belong to \(O(2^n)\), because the ratio:

\[
\frac{2^{2n}}{2^n}=2^n
\]

is not bounded by a constant.

One can remember that \(O(2^n)\) keeps the exponential rate \(2^n\) intact and only allows multiplying by a constant on the outside; \(2^{O(n)}\) allows changing the coefficient of \(n\) in the exponent.

## 3. Expression \(2^{O(\log n)}\) and polynomial time

One of the most important conversions is:

\[
\boxed{2^{O(\log n)}=n^{O(1)}}.
\]

To understand this, assume the logarithm is base 2. If the exponent is bounded by \(c\log_2 n\), then:

\[
2^{c\log_2 n}
=(2^{\log_2 n})^c
=n^c.
\]

Since \(c\) is a constant, \(n^c\) is a polynomial in \(n\). Therefore, a function with a \(2^{O(\log n)}\) bound has a polynomial bound.

Example:

\[
2^{3\log_2 n}=n^3,
\]

and:

\[
2^{O(\log n)}
\]

can be interpreted as \(n^{O(1)}\).

If the natural logarithm is used, we still get the same result because:

\[
2^{c\ln n}=n^{c\ln 2},
\]

where \(c\ln2\) is still a constant.

### 3.1. A polynomial does not have to have a known fixed degree

The notation \(n^{O(1)}\) means there exists a constant \(d\) such that the function is bounded by \(n^d\) (possibly with a constant factor) when \(n\) is sufficiently large. It does not say the polynomial degree is specifically 1, 2, or 3.

For example, \(n^2\), \(n^{10}\), \(n^{100}\) all belong to \(n^{O(1)}\). However, in a specific analysis, knowing whether the degree is 2 or 100 can be very important for practical performance.

### 3.2. Some equivalent transformations

Under the convention of a fixed logarithm base greater than 1:

\[
n^{O(1)}=2^{O(\log n)},
\]

\[
n^{O(\log n)}=2^{O((\log n)^2)},
\]

\[
(\log n)^{O(1)}=2^{O(\log\log n)}.
\]

These relationships help convert between power notation and exponential notation. When comparing algorithms, choose the form that makes the growth class easiest to see.

## 4. Common growth classes

Expressions with \(O\) in the exponent are often used to distinguish polynomial, quasi-polynomial, subexponential, and exponential time.

| Expression | Equivalent form or interpretation | Growth class |
|---|---|---|
| \(2^{O(\log n)}\) | \(n^{O(1)}\) | Polynomial |
| \(2^{O(\log\log n)}\) | \((\log n)^{O(1)}\) | Polylogarithmic |
| \(2^{O((\log n)^2)}\) | \(n^{O(\log n)}\) | Quasi-polynomial |
| \(2^{O(\sqrt n)}\) | Sublinear exponent | Subexponential |
| \(2^{O(n)}\) | Linear exponent | Exponential in \(n\) |
| \(2^{O(n\log n)}\) | \(n^{O(n)}\) | Larger than linear-exponential form |
| \(2^{O(n^k)}\), \(k\) fixed | Exponential of a polynomial | Exponential in a polynomial |

### 4.1. Polylogarithmic

\[
2^{O(\log\log n)}=(\log n)^{O(1)}.
\]

For example, if an algorithm performs a number of operations bounded by \(2^{4\log_2\log_2 n}\), then:

\[
2^{4\log_2\log_2 n}=(\log_2 n)^4.
\]

This is a polynomial function in \(\log n\), commonly called polylogarithmic.

### 4.2. Quasi-polynomial

A commonly encountered form is:

\[
2^{O((\log n)^2)}
=n^{O(\log n)}.
\]

The exponent of \(n\) grows as \(\log n\), so this bound is not a polynomial bound with fixed degree. The representative function \(2^{(\log n)^2}=n^{\log n}\) grows faster than every \(n^c\) with fixed \(c\) when \(n\) is sufficiently large, yet slower than \(2^{n^\varepsilon}\) for every constant \(\varepsilon>0\). This class of bounds is commonly called quasi-polynomial; because this is an upper-bound notation, an algorithm satisfying the bound may still run faster than the representative function.

Example:

\[
2^{(\log_2 n)^2}
=n^{\log_2 n}.
\]

As \(n\) grows, the exponent \(\log_2 n\) also grows, so this expression cannot be called polynomial time.

### 4.3. Subexponential

If the exponent grows slower than linearly, for example:

\[
T(n)=2^{O(\sqrt n)},
\]

then:

\[
\sqrt n=o(n).
\]

Therefore, \(T(n)\) can be bounded above by a function of the form \(2^{o(n)}\), which is called a subexponential time bound in \(n\).

Forms like \(2^{O(n/\log n)}\) are also subexponential in \(n\), because \(n/\log n=o(n)\).

Note that "subexponential" can still grow very fast. \(2^{\sqrt n}\) is not polynomial; it only grows slower than \(2^{cn}\) for every constant \(c>0\) when \(n\) is sufficiently large.

### 4.4. Exponential in the input size

\[
2^{O(n)}
\]

is an exponential upper bound with an exponent growing linearly in \(n\). This is the form commonly encountered when an algorithm examines all subsets, all binary configurations, or all choices in a set whose number of states grows exponentially.

If wanting to assert that the growth rate genuinely has a linear-exponential order, bounds on both sides are needed:

\[
T(n)=2^{\Theta(n)}.
\]

The notation \(2^{O(n)}\) alone is only an upper bound; it also includes polynomial or subexponential functions.

## 5. Changing base and bases depending on n

For a fixed base \(a>1\):

\[
a^{O(f(n))}=2^{O(f(n))}.
\]

The reason is:

\[
a^{c f(n)}
=2^{c f(n)\log_2 a},
\]

where \(\log_2 a\) is a constant. Therefore, changing between fixed bases only changes the coefficient in the exponent.

Example:

\[
3^{O(n)}=2^{O(n)},\qquad
10^{O(\log n)}=2^{O(\log n)}=n^{O(1)}.
\]

However, if the base depends on \(n\), that dependence must be preserved. We have the formula:

\[
a(n)^{g(n)}
=2^{g(n)\log_2 a(n)}.
\]

Example:

\[
n^{O(n)}
=2^{O(n\log n)},
\]

not \(2^{O(n)}\). The base \(n\) introduces an extra \(\log n\) factor in the exponent after changing base.

A common mistake is assuming every base can be replaced by 2 without changing the expression. This is only safe when the base is a positive constant greater than 1.

## 6. Distinguishing \(2^{O(n)}\), \(2^{\Theta(n)}\), and \(2^{\Omega(n)}\)

The three notations express different levels of information.

- \(2^{O(n)}\): has an exponential upper bound with an at-most-linear exponent.
- \(2^{\Omega(n)}\): has an exponential lower bound with an at-least-linear exponent.
- \(2^{\Theta(n)}\): has both an upper bound and a lower bound with linear exponents.

Specifically, for \(2^{\Theta(n)}\), there exist constants \(c_1,c_2>0\) such that:

\[
2^{c_1n}\le T(n)\le2^{c_2n}
\]

when \(n\) is sufficiently large.

Examples:

- \(T(n)=2^{3n}\) belongs to \(2^{\Theta(n)}\).
- \(T(n)=3^n\) also belongs to \(2^{\Theta(n)}\).
- \(T(n)=n^5\) belongs to \(2^{O(n)}\), yet does not belong to \(2^{\Omega(n)}\).
- \(T(n)=2^{\sqrt n}\) belongs to \(2^{O(n)}\), yet does not belong to \(2^{\Omega(n)}\).

Therefore, when a document states an algorithm takes \(2^{O(n)}\) time, one should only conclude an exponential upper bound has been established. One cannot deduce that the algorithm necessarily requires exponential time in all cases.

## 7. How to transform common expressions

### 7.1. Putting a polynomial into the exponent

For a constant \(d>0\):

\[
n^d=2^{d\log_2 n}.
\]

Therefore:

\[
n^{O(1)}=2^{O(\log n)}.
\]

For example, \(n^4+3n^2\) has bound \(O(n^4)\), and can be expressed as \(2^{O(\log n)}\).

### 7.2. Putting base n into power-of-2 form

For \(n>1\):

\[
n^n=2^{n\log_2 n}.
\]

Hence:

\[
n^n=2^{\Theta(n\log n)}.
\]

Similarly, \(n^{cn}=2^{cn\log_2 n}\) for fixed \(c>0\), so it belongs to \(2^{\Theta(n\log n)}\).

### 7.3. Combining products of exponentials

For non-negative \(f(n),g(n)\):

\[
2^{O(f(n))}\cdot2^{O(g(n))}
=2^{O(f(n)+g(n))}.
\]

Because multiplying two powers of the same base corresponds to adding their exponents.

Example:

\[
2^{O(n)}\cdot2^{O(n\log n)}
=2^{O(n+n\log n)}
=2^{O(n\log n)}.
\]

### 7.4. Combining sums of exponentials

For non-negative functions:

\[
2^{O(f(n))}+2^{O(g(n))}
=2^{O(\max\{f(n),g(n)\})}.
\]

The sum of two positive terms is dominated in growth order by the term with the larger exponent, under standard asymptotic conditions.

Example:

\[
2^{O(n)}+2^{O(n^2)}
=2^{O(n^2)}.
\]

### 7.5. Absorbing polynomial factors

Since:

\[
n^d=2^{d\log_2 n},
\]

we have:

\[
n^d\cdot2^{O(f(n))}
=2^{O(\log n+f(n))}.
\]

If \(f(n)=\Omega(\log n)\), we have \(\log n=O(f(n))\), therefore:

\[
n^d\cdot2^{O(f(n))}=2^{O(f(n))}.
\]

An important special case is:

\[
n^d2^{O(n)}=2^{O(n)}.
\]

This is why in many analyses, a polynomial factor can be absorbed into a linear-exponential bound.

## 8. Examples in algorithm analysis

### 8.1. Iterating over all subsets

A set of \(n\) elements has:

\[
2^n
\]

subsets. If an algorithm checks each subset and each check takes \(O(n)\) operations, the total time is:

\[
O(n2^n).
\]

Since \(n=2^{O(\log n)}\) and \(\log n=O(n)\), we have:

\[
O(n2^n)=2^{O(n)}.
\]

The algorithm has an exponential time bound in the number of elements.

### 8.2. Trying all configurations of n binary choices

If each of \(n\) positions has two choices, the total number of configurations is \(2^n\). If each configuration is evaluated in polynomial time \(n^d\), the total time is:

\[
O(2^n n^d)=2^{O(n)}.
\]

The polynomial factor does not change the linear-exponential bound class.

### 8.3. Trying all permutations

There are \(n!\) permutations of \(n\) elements. By Stirling's formula:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Taking the base-2 logarithm:

\[
\log_2(n!)=\Theta(n\log n).
\]

Therefore:

\[
n!=2^{\Theta(n\log n)}.
\]

This is a faster growth rate than \(2^{O(n)}\). If each permutation is also checked in polynomial time, the total cost still has the form \(2^{\Theta(n\log n)}\) when the number of checks is the dominant factor and the corresponding lower bound is preserved.

### 8.4. Algorithm with quasi-polynomial state count

Suppose an algorithm generates at most:

\[
2^{O((\log n)^2)}
\]

states and processes each state in polynomial time. The total time still has quasi-polynomial form:

\[
2^{O((\log n)^2)}
=n^{O(\log n)}.
\]

This should not be called polynomial time because the exponent of \(n\) is not fixed.

### 8.5. Subexponential algorithm

If an algorithm has time:

\[
T(n)=2^{O(\sqrt n)}\cdot n^3,
\]

then the \(n^3\) factor can be absorbed into the \(2^{O(\sqrt n)}\) bound, because \(\log n=O(\sqrt n)\). Therefore:

\[
T(n)=2^{O(\sqrt n)}.
\]

This is subexponential time in \(n\), even though it is still larger than any fixed polynomial when \(n\) is sufficiently large.

## 9. Reading O in the exponent by input size

An expression such as \(2^{O(n)}\) only has clear meaning when we know what \(n\) measures.

In a graph problem, \(n\) can be the number of vertices \(V\), the number of edges \(E\), or the total encoding length of the graph. In an arithmetic problem, \(n\) can be the numerical value or the number of bits representing the integer. Different choices can lead to different conclusions.

For example, an algorithm performing \(N\) iterations is \(O(N)\) in the value \(N\). If \(N\) is given in binary with \(b\) bits, then \(N\) can be close to \(2^b\), so the time in encoding length can be \(O(2^b)\). Changing the input parameter can turn an algorithm that looks linear into an exponential one.

When reading or writing a bound with \(O\) in the exponent, always state:

- The input size variable.
- The unit of size measurement.
- Whether the exponential base is fixed or depends on the input.
- Whether the expression is an upper bound, lower bound, or tight bound.
- Assumptions about best, worst, or average cases if they affect the cost function.

## 10. Common mistakes

- **Confusing \(2^{O(n)}\) with \(O(2^n)\).** The first notation allows the coefficient in the exponent to vary; the second only allows an outer multiplicative constant.
- **Assuming \(2^{O(n)}\) always means exact exponential time.** It only gives an upper bound; polynomial functions also belong to this bound class.
- **Calling \(2^{O(\log n)}\) exponential.** This expression is equivalent to \(n^{O(1)}\), meaning a polynomial bound.
- **Calling \(2^{O((\log n)^2)}\) polynomial.** It is equivalent to \(n^{O(\log n)}\), which is quasi-polynomial.
- **Changing base when the base depends on \(n\) without changing the exponent.** \(n^{O(n)}\) is equivalent to \(2^{O(n\log n)}\), not \(2^{O(n)}\).
- **Dropping polynomial factors without stating conditions.** One can absorb \(n^{O(1)}\) into \(2^{O(f(n))}\) when \(f(n)=\Omega(\log n)\); do not apply mechanically if the condition does not hold.
- **Inferring a tight bound from an upper bound.** \(2^{O(n)}\) does not mean \(2^{\Theta(n)}\).
- **Failing to specify the input size.** The same algorithm can have different complexity when measured by numerical value versus encoding length.

## 11. Procedure for reading and simplifying expressions

When encountering an expression with \(O\) in the exponent, follow these steps:

1. **Find the part inside the exponent.** Clearly identify which function \(O(f(n))\) wraps.
2. **Check the base.** If the base is a constant greater than 1, it can be converted to base 2 while only changing the coefficient in the exponent.
3. **Convert to familiar forms.** Use \(2^{c\log n}=n^c\), \(n^{g(n)}=2^{g(n)\log n}\), and similar formulas.
4. **Identify the growth class.** Polynomial, polylogarithmic, quasi-polynomial, subexponential, or exponential.
5. **Check the position of O.** Distinguish \(O(2^n)\) from \(2^{O(n)}\), and distinguish upper bounds from tight bounds.
6. **Combine stage costs.** For sums, the fastest-growing term usually dominates; for products, add the exponents.
7. **Tie the result to the input size.** Confirm that the variable \(n\) is indeed the encoding size required by the problem.

## 12. Self-check exercises

1. Interpret in words the expression \(2^{O(n)}\).
2. Why is \(2^{O(\log n)}\) equivalent to \(n^{O(1)}\)?
3. Distinguish \(O(2^n)\) and \(2^{O(n)}\) with an example.
4. Which base-2 form is the expression \(n^{O(n)}\) equivalent to?
5. Why is \(2^{O((\log n)^2)}\) not a polynomial bound?
6. If \(T(n)=2^{O(\sqrt n)}n^5\), can the \(n^5\) factor be absorbed into the exponent? Which class does the result belong to?
7. Can we conclude \(T(n)=2^{\Theta(n)}\) from \(T(n)=2^{O(n)}\)?
8. What growth form does the number of permutations of \(n\) elements have using notation with O in the exponent?

**Suggested answers**

1. The function is bounded above by an exponential function whose exponent is at most a constant multiple of \(n\).
2. Because \(2^{c\log_2 n}=n^c\), where \(c\) is a constant.
3. \(2^{2n}\) belongs to \(2^{O(n)}\), yet does not belong to \(O(2^n)\).
4. \(n^{O(n)}=2^{O(n\log n)}\).
5. Because \(2^{O((\log n)^2)}=n^{O(\log n)}\), the exponent of \(n\) grows as \(\log n\), not fixed.
6. Yes, because \(n^5=2^{5\log_2 n}\) and \(\log n=O(\sqrt n)\). The total time remains \(2^{O(\sqrt n)}\), belonging to the subexponential class.
7. No. \(2^{O(n)}\) is only an upper bound; a lower bound \(2^{\Omega(n)}\) is also needed.
8. \(n!=2^{\Theta(n\log n)}\), by Stirling's formula.

## 13. Key takeaways

When \(O\) lies in the exponent, it describes the growth rate of the exponent itself. Therefore \(2^{O(n)}\) is a wider upper-bound class than \(O(2^n)\), while \(2^{O(\log n)}\) is equivalent to the polynomial bound \(n^{O(1)}\). The forms \(2^{O((\log n)^2)}\), \(2^{O(\sqrt n)}\), and \(2^{O(n)}\) represent quasi-polynomial, subexponential, and exponential levels in size \(n\), respectively.

Always check the base, the position of the \(O\) notation, the variable measuring input size, and whether the expression gives only an upper bound or both upper and lower bounds. These checks help convert notation accurately and classify algorithms more precisely.
