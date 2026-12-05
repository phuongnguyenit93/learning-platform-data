# Comparing f(n) against n^(log_b a)

For a divide-and-conquer algorithm with the recurrence relation

\[
T(n)=aT(n/b)+f(n),
\]

we need to compare the cost outside the recursive calls \(f(n)\) against the quantity \(n^{\log_b a}\). This quantity represents the total number of leaves of the recursion tree, and is therefore a natural measure of the amount of work at the deepest level. If \(f(n)\) is smaller than it by a polynomial factor, leaf cost usually dominates. If the two quantities are of the same order, many levels of the tree contribute comparably. If \(f(n)\) is larger by a polynomial factor, the cost at the upper levels can dominate, provided the amount of work decreases regularly down the tree.

This comparison is at the heart of the Master Theorem and its extensions. It enables fast solution of many recurrence relations, but one must check the exact asymptotic gap and the conditions of each case. A function \(f(n)\) that is smaller than \(n^{\log_b a}\) by only a logarithmic factor does not fall into the polynomially-smaller case of the basic Master Theorem. In that situation, one must use an extended version or sum the level costs in the recursion tree directly.

This lesson belongs to the chapter **Master Theorem and Extensions** of the course on analyzing correctness, time, and memory of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, the learner can:

- Determine \(d=\log_b a\) and the benchmark quantity \(n^d\).
- Compare \(f(n)\) against \(n^d\) using a ratio or exponent difference.
- Correctly apply the three cases of the basic Master Theorem.
- Check the regularity condition when \(f(n)\) is larger.
- Explain the cases using a recursion tree.
- Handle logarithmic factors in the extended version.
- Recognize recurrence relations not covered by the standard Master Theorem.

## 1. Divide-and-conquer recurrence relation

Consider the relation:

\[
\boxed{T(n)=aT(n/b)+f(n)}
\]

with the standard assumptions:

- \(a\geq1\) is the number of child calls at each node.
- \(b>1\) is the subproblem size-reduction factor.
- \(f(n)\geq0\) is the cost at one node excluding the cost of child calls.
- For sufficiently small \(n\), \(T(n)=\Theta(1)\).
- \(n\) can be treated as a power of \(b\) to simplify depth; rounding subproblem sizes does not change the order in standard cases.

For example, Merge Sort has the recurrence:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Each call creates two subproblems of half the size and spends linear time merging the results.

## 2. Determining the critical exponent d

Let:

\[
\boxed{d=\log_b a}
\]

Then:

\[
a=b^d
\]

and:

\[
a^{\log_b n}=n^{\log_b a}=n^d
\]

The quantity \(n^d\) is the number of leaves of the recursion tree when the tree is split evenly down to constant-size problems. Since each leaf has base cost \(\Theta(1)\), the total cost at the leaves is:

\[
\boxed{\Theta(n^d)}
\]

Therefore, \(n^d\) is the benchmark quantity for comparison with \(f(n)\).

### 2.1. Computing d with logarithms

Examples:

| \(a\) | \(b\) | \(d=\log_b a\) | \(n^d\) |
|---:|---:|---:|---:|
| 2 | 2 | 1 | \(n\) |
| 4 | 2 | 2 | \(n^2\) |
| 8 | 2 | 3 | \(n^3\) |
| 3 | 2 | \(\log_2 3\approx1.585\) | \(n^{1.585}\) |
| 9 | 3 | 2 | \(n^2\) |
| 2 | 4 | \(1/2\) | \(n^{1/2}\) |

An exact decimal value is not needed if only an exponent comparison is required. One can keep \(d=\log_b a\) in symbolic form.

## 3. Comparing f(n) against n^d

We examine the asymptotic relationship between:

\[
f(n)\quad\text{and}\quad n^d.
\]

There are three main forms:

1. \(f(n)\) is smaller than \(n^d\) by a polynomial factor.
2. \(f(n)\) has the same order as \(n^d\), possibly with logarithmic factors.
3. \(f(n)\) is larger than \(n^d\) by a polynomial factor.

The key point is that “smaller” or “larger” in the basic Master Theorem requires a gap of a power \(n^\varepsilon\), with \(\varepsilon>0\). Merely having \(f(n)/n^d\to0\) or \(f(n)/n^d\to\infty\) is not yet enough to conclude Case 1 or Case 3 of the basic theorem.

### 3.1. Using a ratio

Let:

\[
R(n)=\frac{f(n)}{n^d}
\]

Then:

- If \(R(n)=O(n^{-\varepsilon})\) for some \(\varepsilon>0\), we have a polynomial gap in the smaller direction.
- If \(R(n)=\Theta(1)\), the two quantities are of the same order.
- If \(R(n)=\Omega(n^\varepsilon)\) for some \(\varepsilon>0\), we have a polynomial gap in the larger direction.

The ratio is a quick checking tool, but it does not replace the regularity condition in Case 3.

### 3.2. Comparing by exponents

If:

\[
f(n)=\Theta(n^q)
\]

then one only needs to compare \(q\) with \(d\):

- \(q<d\): \(f(n)\) is smaller than \(n^d\) by a polynomial power.
- \(q=d\): the two quantities are of the same order.
- \(q>d\): \(f(n)\) is larger than \(n^d\) by a polynomial power.

For example, if \(d=2\):

\[
n^{3/2}=O(n^{2-1/2})
\]

so \(n^{3/2}\) is smaller than \(n^2\) by a polynomial gap.

Conversely:

\[
n^3=\Omega(n^{2+1})
\]

so \(n^3\) is larger than \(n^2\) by a polynomial gap.

## 4. Basic Master Theorem

For:

\[
T(n)=aT(n/b)+f(n),\qquad d=\log_b a,
\]

the three standard cases are stated as follows.

### Case 1: f(n) is smaller than n^d

If there exists \(\varepsilon>0\) such that:

\[
f(n)=O(n^{d-\varepsilon}),
\]

then:

\[
\boxed{T(n)=\Theta(n^d)}
\]

The cost at the leaves or deep levels near the leaves dominates the total. The cost \(f(n)\) at each node grows more slowly than the work accumulated at deep levels.

### Case 2: f(n) has the same order as n^d

If:

\[
f(n)=\Theta(n^d),
\]

then:

\[
\boxed{T(n)=\Theta(n^d\log n)}
\]

Each level of the tree has total cost of the same order \(\Theta(n^d)\). There are \(\Theta(\log n)\) levels, so the total cost increases by a logarithmic factor.

### Case 3: f(n) is larger than n^d

If there exists \(\varepsilon>0\) such that:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

and there is a constant \(c<1\) satisfying the regularity condition:

\[
\boxed{a f(n/b)\leq c f(n)}
\]

for all sufficiently large \(n\), then:

\[
\boxed{T(n)=\Theta(f(n))}
\]

The cost at the root and upper levels dominates the total. The regularity condition ensures that the total cost of successive levels decreases geometrically relative to the previous level.

## 5. Why does Case 3 need the regularity condition?

Knowing only that \(f(n)\) is larger than \(n^d\) by a power is not enough to guarantee that the total cost at lower levels decreases steadily. A function \(f(n)\) can oscillate sharply across scales, causing some child levels to have abnormally large costs.

The condition:

\[
a f(n/b)\leq c f(n),\qquad c<1
\]

compares the total non-recursive cost across all \(a\) child nodes with the non-recursive cost at the parent node.

At level 0, the cost is \(f(n)\). At level 1, the total cost is:

\[
a f(n/b)\leq c f(n)
\]

At level 2:

\[
a^2 f(n/b^2)\leq c^2 f(n)
\]

Continuing, level \(i\) has total cost at most:

\[
c^i f(n)
\]

Therefore:

\[
\sum_{i=0}^{\infty}c^i f(n)
=\frac{f(n)}{1-c}
=\Theta(f(n))
\]

Since \(f(n)=\Omega(n^{d+\varepsilon})\) is also larger than the leaf cost \(\Theta(n^d)\), the total over the entire tree is \(\Theta(f(n))\).

The regularity condition is an essential technical assumption of Case 3, not a detail that can be skipped.

## 6. Explaining the three cases with a recursion tree

At level \(i\):

- There are \(a^i\) nodes.
- Each node processes a problem of size \(n/b^i\).
- The non-recursive cost at one node is \(f(n/b^i)\).

Therefore, the total non-recursive cost at level \(i\) is:

\[
\boxed{W_i=a^i f(n/b^i)}
\]

The tree depth is approximately:

\[
L=\log_b n
\]

At the leaf level there are:

\[
a^L=a^{\log_b n}=n^d
\]

leaves. With cost \(\Theta(1)\) per leaf, the total leaf cost is \(\Theta(n^d)\).

In general, for \(n=b^L\), we can write:

\[
T(n)=
\Theta\left(
\sum_{i=0}^{L-1}a^i f(n/b^i)+n^d
\right)
\]

This expression shows that the Master Theorem is essentially a rule for identifying which term or group of levels dominates the sum.

### 6.1. When f(n) is small

If \(f(n)=O(n^{d-\varepsilon})\), the level-\(i\) sum has the form:

\[
a^i O((n/b^i)^{d-\varepsilon})
=O(n^{d-\varepsilon}b^{\varepsilon i})
\]

The cost increases as we go down the tree. The levels near the leaves and the total leaf cost are of order \(\Theta(n^d)\), so \(T(n)=\Theta(n^d)\).

### 6.2. When f(n) is of the same order

If \(f(n)=\Theta(n^d)\), then:

\[
a^i f(n/b^i)
=\Theta(a^i(n/b^i)^d)
=\Theta(n^d)
\]

because \(a=b^d\). Each level contributes \(\Theta(n^d)\), and there are \(\Theta(\log n)\) levels, so:

\[
T(n)=\Theta(n^d\log n)
\]

### 6.3. When f(n) is large and regular

If the regularity condition holds, the cost of level \(i\) does not exceed \(c^i f(n)\). The sum of the upper levels is a geometric series converging to \(\Theta(f(n))\). The leaf cost is smaller than \(f(n)\) because \(f(n)=\Omega(n^{d+\varepsilon})\). Therefore:

\[
T(n)=\Theta(f(n))
\]

## 7. Example 1: cost smaller than n^d

Consider:

\[
T(n)=4T(n/2)+n
\]

We have:

\[
a=4,\quad b=2,\quad d=\log_2 4=2
\]

Therefore:

\[
n^d=n^2
\]

With \(f(n)=n\):

\[
n=O(n^{2-1})
\]

Case 1 applies with \(\varepsilon=1\):

\[
\boxed{T(n)=\Theta(n^2)}
\]

There is no need to sum the cost \(n\) separately at every level because the total cost is dominated by the number of leaves and the deep levels.

## 8. Example 2: cost of the same order as n^d

Consider:

\[
T(n)=2T(n/2)+n
\]

We have:

\[
d=\log_2 2=1,\qquad n^d=n
\]

And:

\[
f(n)=n=\Theta(n^d)
\]

Case 2 gives:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

This is the recurrence of Merge Sort. Each level of the recursion tree processes a total of \(\Theta(n)\) elements and there are \(\Theta(\log n)\) levels.

## 9. Example 3: cost larger than n^d

Consider:

\[
T(n)=2T(n/2)+n^2
\]

We have \(d=1\), so \(n^d=n\). The function \(f(n)=n^2\) satisfies:

\[
n^2=\Omega(n^{1+1})
\]

Check the regularity condition:

\[
a f(n/b)
=2(n/2)^2
=\frac12n^2
\]

Therefore:

\[
2f(n/2)\leq c f(n)
\]

with \(c=1/2<1\). Case 3 applies:

\[
\boxed{T(n)=\Theta(n^2)}
\]

The cost at the root is of larger order than the total cost of subsequent levels.

## 10. Example 4: branching factor not a power of b

Consider:

\[
T(n)=3T(n/2)+n^2
\]

We have:

\[
d=\log_2 3\approx1.585
\]

Since:

\[
n^2=\Omega(n^{d+\varepsilon})
\]

for a sufficiently small \(\varepsilon>0\), such as \(\varepsilon=0.4\), the function \(f(n)=n^2\) is larger than \(n^d\) by a polynomial gap.

Check the regularity condition:

\[
3f(n/2)=3(n/2)^2=\frac34n^2
\]

We choose \(c=3/4<1\). Therefore:

\[
\boxed{T(n)=\Theta(n^2)}
\]

This example shows that \(a\) does not need to be a power of \(b\). One only needs to compute \(d=\log_b a\) correctly.

## 11. Example 5: logarithmic factor in the boundary case

Consider:

\[
T(n)=2T(n/2)+n\log n
\]

We have \(d=1\), so:

\[
f(n)=\Theta(n^d\log n)
\]

Each level has total cost:

\[
2^i\cdot\frac n{2^i}
\log(n/2^i)
=\Theta(n\log(n/2^i))
\]

The levels have costs approximately:

\[
n\log n,\quad
n\log(n/2),\quad
n\log(n/4),\ldots
\]

The sum has order:

\[
n(1+2+\cdots+\log n)
=\Theta(n(\log n)^2)
\]

Therefore:

\[
\boxed{T(n)=\Theta(n\log^2 n)}
\]

This is the extended version of Case 2: a \(\log n\) factor in \(f(n)\) creates an additional logarithmic power when summing across levels.

## 12. Extension for f(n)=n^d log^k n

Consider the relation:

\[
T(n)=aT(n/b)+\Theta(n^d\log^k n)
\]

with \(d=\log_b a\) and \(k\) a real constant. In the domain \(n\geq2\), we can use extended versions based on the total level cost:

### If k > -1

\[
\boxed{
T(n)=\Theta(n^d\log^{k+1}n)
}
\]

The sum across levels corresponds to the sum of powers:

\[
\sum_{j=1}^{L}j^k=\Theta(L^{k+1})
\]

with \(L=\Theta(\log n)\).

### If k = -1

\[
f(n)=\Theta\left(\frac{n^d}{\log n}\right)
\]

The level sum has the form:

\[
n^d\sum_{j=1}^{L}\frac1j
=\Theta(n^d\log L)
\]

Since \(L=\Theta(\log n)\):

\[
\boxed{
T(n)=\Theta(n^d\log\log n)
}
\]

### If k < -1

The sum:

\[
\sum_{j=1}^{L}j^k
\]

is bounded by a constant as \(L\) grows. The leaf cost remains \(\Theta(n^d)\), so:

\[
\boxed{T(n)=\Theta(n^d)}
\]

### 12.1. Extension summary table

| Form of \(f(n)\) | Result for \(T(n)\) |
|---|---|
| \(\Theta(n^d\log^k n),\ k>-1\) | \(\Theta(n^d\log^{k+1}n)\) |
| \(\Theta(n^d/\log n)\) | \(\Theta(n^d\log\log n)\) |
| \(\Theta(n^d\log^k n),\ k<-1\) | \(\Theta(n^d)\) |

These results assume the relation has the standard equal-split form, \(f(n)\) is non-negative, and recursion-tree analysis applies. For oscillating functions or relations with unequal subproblem sizes, one must check the level sum directly instead of applying the table mechanically.

## 13. Cases where the basic Master Theorem is inconclusive

The basic Master Theorem may not apply when:

- \(f(n)\) is smaller than \(n^d\) but not smaller by a polynomial power.
- \(f(n)\) is larger than \(n^d\) but does not satisfy the regularity condition.
- \(f(n)\) oscillates so that no stable asymptotic relationship can be established.
- The number or sizes of subproblems do not follow the form \(aT(n/b)\).
- The costs across different branches are not uniform.

Example:

\[
T(n)=2T(n/2)+\frac n{\log n}
\]

Here \(d=1\), and:

\[
\frac{f(n)}{n^d}=\frac1{\log n}\to0
\]

but there is no fixed \(\varepsilon>0\) such that:

\[
\frac n{\log n}=O(n^{1-\varepsilon})
\]

Case 1 of the basic Master Theorem does not apply. The extended version with \(k=-1\) gives:

\[
\boxed{T(n)=\Theta(n\log\log n)}
\]

If the theorem does not apply, that does not mean the relation cannot be solved. One can use a recursion tree, substitution, or more general theorems.

## 14. Comparing using logarithms and limits

For functions with multiple factors, one can use the ratio:

\[
R(n)=\frac{f(n)}{n^d}
\]

Examples:

| \(f(n)\) | \(R(n)\) | Remark |
|---|---|---|
| \(n^{d-1}\) | \(1/n\) | Polynomially smaller |
| \(n^d\) | 1 | Same order |
| \(n^d\log n\) | \(\log n\) | Larger, but only by a log |
| \(n^{d+1}\) | \(n\) | Polynomially larger |
| \(n^d/\log n\) | \(1/\log n\) | Smaller, but without a polynomial gap |
| \(n^d/(\log n)^2\) | \(1/(\log n)^2\) | Extended boundary case with \(k=-2\) |

If using logarithms to compare exponents:

\[
\log f(n)-d\log n
=\log\left(\frac{f(n)}{n^d}\right)
\]

This form is useful when \(f(n)\) is a product of powers and logarithms. However, one must examine limits or \(O,\Theta,\Omega\) relations, not merely compare values at a small \(n\).

## 15. Procedure for applying the Master Theorem

For each recurrence relation, follow these steps in order:

1. Put the relation into the form \(T(n)=aT(n/b)+f(n)\), if possible.
2. Identify \(a\), \(b\), the base condition, and the domain of \(n\).
3. Compute \(d=\log_b a\).
4. Write down the benchmark quantity \(n^d\).
5. Compare \(f(n)\) against \(n^d\).
6. If \(f(n)=O(n^{d-\varepsilon})\), apply Case 1.
7. If \(f(n)=\Theta(n^d)\), apply Case 2.
8. If \(f(n)=\Omega(n^{d+\varepsilon})\), also check the regularity condition before applying Case 3.
9. If there is a logarithmic factor at the boundary, use the extended version or sum the level costs.
10. If the assumptions are not met, switch to a recursion tree, substitution, or another method.
11. Verify the result by substituting the conjectured order back into the relation or comparing against the level sum.

One should not choose a case merely by glancing at exponents while skipping the regularity condition or the polynomial gap.

## 16. Common mistakes

- **Computing \(d\) wrongly.** Use \(d=\log_b a\), not \(\log_a b\).
- **Comparing \(f(n)\) against \(n\) instead of \(n^d\).** The benchmark exponent depends on the branching factor and the size-reduction ratio.
- **Confusing \(f(n)=o(n^d)\) with Case 1.** Case 1 requires a polynomial gap \(O(n^{d-\varepsilon})\).
- **Applying Case 3 while omitting the regularity condition.** One must verify \(a f(n/b)\leq c f(n)\) with \(c<1\).
- **Treating \(f(n)=n^d\log n\) as basic Case 2.** This is an extension that adds a logarithmic power.
- **Overlooking negative logarithmic cases.** \(n^d/\log n\) does not belong to basic Case 1 even though the ratio tends to 0.
- **Forgetting the cost at the leaves.** The total leaf cost is \(\Theta(n^d)\), which can dominate when the sum of upper levels converges.
- **Using the formula for unequal-split relations.** If branches have different sizes or costs, a more general model is required.
- **Concluding that the theorem not applying means no solution exists.** It only means the assumptions of that version are insufficient.
- **Omitting the base condition.** The leaf cost must be specified for the recursion-tree sum to be accurate.

## 17. Practice exercises

**Exercise 1.** Solve the relation:

\[
T(n)=8T(n/2)+n^2
\]

**Answer hint:** \(d=\log_2 8=3\), so \(n^d=n^3\). Since \(n^2=O(n^{3-1})\), Case 1 gives:

\[
T(n)=\Theta(n^3)
\]

**Exercise 2.** Solve the relation:

\[
T(n)=9T(n/3)+n^2
\]

**Answer hint:** \(d=\log_3 9=2\), so \(f(n)=\Theta(n^d)\). Case 2:

\[
T(n)=\Theta(n^2\log n)
\]

**Exercise 3.** Solve the relation:

\[
T(n)=2T(n/2)+\frac n{\log n}
\]

**Answer hint:** \(d=1\), and \(f(n)=\Theta(n^d\log^{-1}n)\). This is the extended case \(k=-1\):

\[
T(n)=\Theta(n\log\log n)
\]

**Exercise 4.** For:

\[
T(n)=3T(n/2)+n^2,
\]

check the regularity condition and draw a conclusion.

**Answer hint:** \(d=\log_2 3\approx1.585\). Choosing \(\varepsilon=0.4\), we have \(n^2=\Omega(n^{d+0.4})\). Also:

\[
3f(n/2)=3(n/2)^2=\frac34n^2
\]

The regularity condition holds with \(c=3/4\), so:

\[
T(n)=\Theta(n^2)
\]

## Conclusion

For the relation \(T(n)=aT(n/b)+f(n)\), the exponent \(d=\log_b a\) determines the benchmark quantity \(n^d\), corresponding to the total cost at the leaves of the recursion tree. If \(f(n)\) is smaller by a polynomial gap, the result is \(\Theta(n^d)\); if of the same order, the result is \(\Theta(n^d\log n)\); if larger by a polynomial gap and satisfying the regularity condition, the result is \(\Theta(f(n))\). Logarithmic factors at the boundary require an extended version or summing level costs. When applying the theorem, one must verify \(a,b\), the benchmark exponent, the asymptotic gap, the regularity condition, and the leaf cost; if they are not satisfied, fall back to a recursion tree or another solving method.