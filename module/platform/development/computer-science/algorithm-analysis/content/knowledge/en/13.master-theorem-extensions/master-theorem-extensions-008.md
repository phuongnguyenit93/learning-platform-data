# Logarithmic factors and extended Master Theorem cases

The Master Theorem is a familiar tool for solving divide-and-conquer recurrence relations of the form:

\[
T(n)=aT(n/b)+f(n).
\]

When \(f(n)\) is a polynomial function, comparing \(f(n)\) with \(n^{\log_b a}\) is usually enough to determine the growth order of \(T(n)\). However, many algorithms have a cost at each recursion level that includes an additional logarithmic factor, such as \(n\log n\), \(n/\log n\), or \(n/(\log n)^2\). These functions can lie very close to the balance threshold between the work at the root node and the total work at the leaves.

The extended version of the Master Theorem handles those cases precisely. In particular, when:

\[
f(n)=\Theta\left(n^c(\log n)^k\right),
\qquad c=\log_b a,
\]

the result depends on \(k\):

- If \(k>-1\), the total work across levels produces an additional \(\log n\) factor.
- If \(k=-1\), the sum produces \(\log\log n\).
- If \(k<-1\), the sum across levels converges and the cost has order \(\Theta(n^c)\).

The threshold \(-1\) arises from the generalized harmonic sum \(\sum j^k\), rather than from an arbitrary rule of thumb. This lesson builds the result using a recursion tree, extends it to \(f(n)=\Theta(n^d(\log n)^k)\), presents examples, applicability conditions, and situations requiring tools stronger than the Master Theorem.

This lesson belongs to the **Master Theorem and Extensions** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. When solving recurrence relations, one must clearly state the input size, non-recursive cost, base conditions, and assumptions about the balance of subproblems. There are no additional notes for this lesson.

## 1. Divide-and-conquer recurrence relations

A divide-and-conquer algorithm typically performs three operations:

1. Divide the problem of size \(n\) into smaller subproblems.
2. Solve each subproblem recursively.
3. Combine the results and perform work outside the recursive calls.

If there are \(a\) subproblems, each of size approximately \(n/b\), and the divide/combine work is \(f(n)\), we have:

\[
T(n)=aT(n/b)+f(n),
\]

with \(a\ge1\), \(b>1\).

The base condition is usually:

\[
T(n)=\Theta(1)\quad\text{when }n\le n_0,
\]

where \(n_0\) is a sufficiently small constant.

### 1.1. Meaning of each component

- \(a\): number of subproblems per call.
- \(b\): size reduction factor of each subproblem.
- \(T(n/b)\): cost of processing one subproblem.
- \(f(n)\): total cost at the current node, excluding the recursive calls.

For example, Merge Sort splits an array into two halves, sorts each half, and merges the two results:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Multiplying two matrices using block partitioning can produce seven subproblems of size \(n/2\), together with a combining cost linear in the number of elements:

\[
T(n)=7T(n/2)+\Theta(n^2).
\]

### 1.2. Depth of the recursion tree

After \(i\) levels, the size of each subproblem is approximately:

\[
\frac{n}{b^i}.
\]

It stops when the size reaches a constant:

\[
\frac{n}{b^h}=\Theta(1).
\]

It follows that:

\[
h=\Theta(\log_b n).
\]

Thus, the recursion tree has roughly \(\log_b n\) levels before hitting the base condition.

### 1.3. Total work at the leaves

The number of leaves is:

\[
a^h
=
a^{\log_b n}
=
n^{\log_b a}.
\]

Set:

\[
c=\log_b a.
\]

When each leaf costs \(\Theta(1)\), the total cost at the leaves is:

\[
\Theta(n^c).
\]

The quantity \(n^c\) is the benchmark for comparing against the non-recursive cost \(f(n)\).

## 2. The classical Master Theorem

Consider:

\[
T(n)=aT(n/b)+f(n),
\qquad c=\log_b a.
\]

The classical form of the Master Theorem is usually presented via three cases.

### 2.1. Case 1: smaller non-recursive cost

If there exists \(\varepsilon>0\) such that:

\[
f(n)=O(n^{c-\varepsilon}),
\]

then:

\[
T(n)=\Theta(n^c).
\]

The total cost at the leaves dominates.

### 2.2. Case 2: two balanced components

If:

\[
f(n)=\Theta(n^c),
\]

then every level of the tree has total work of the same order \(\Theta(n^c)\). There are \(\Theta(\log n)\) levels, so:

\[
T(n)=\Theta(n^c\log n).
\]

### 2.3. Case 3: larger non-recursive cost

If there exists \(\varepsilon>0\) such that:

\[
f(n)=\Omega(n^{c+\varepsilon}),
\]

and the regularity condition is satisfied, for instance there exists \(q<1\) such that:

\[
a f(n/b)\le q f(n)
\]

for all sufficiently large \(n\), then:

\[
T(n)=\Theta(f(n)).
\]

The cost at the upper levels of the tree decreases geometrically, so the root node dominates.

### 2.4. Why is the classical form not enough?

The classical form is usually applied directly when \(f(n)\) is a power of \(n\), or that power multiplied by a non-negative logarithm depending on the textbook version.

However, functions such as:

\[
n\log n,\quad
\frac{n}{\log n},\quad
\frac{n}{(\log n)^2}
\]

all lie right next to \(n\) in polynomial degree. One cannot merely say they are larger or smaller than \(n\) and ignore the total contribution across \(\Theta(\log n)\) levels.

The extended version resolves this boundary region accurately.

## 3. The comparison benchmark \(n^c\)

In the recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

set \(c=\log_b a\). Then:

\[
a=b^c.
\]

At level \(i\), there are \(a^i\) subproblems, each of size \(n/b^i\). The total non-recursive work at that level is:

\[
W_i=a^i f(n/b^i).
\]

If:

\[
f(n)=n^d(\log n)^k,
\]

then:

\[
W_i
=
a^i
\left(\frac{n}{b^i}\right)^d
\left(\log\frac{n}{b^i}\right)^k.
\]

Simplifying the polynomial part:

\[
W_i
=
n^d\left(\frac{a}{b^d}\right)^i
\left(\log\frac{n}{b^i}\right)^k.
\]

Since \(a=b^c\):

\[
\frac{a}{b^d}=b^{c-d}.
\]

The sign of \(c-d\) determines the trend of the polynomial part across levels:

- \(d<c\): the work per level increases toward the leaves.
- \(d>c\): the work per level decreases as we move down the tree.
- \(d=c\): the polynomial part cancels out; the logarithmic factor determines the sum.

This is the basis of the extended version.

## 4. Extended Master Theorem for \(n^d(\log n)^k\)

Consider the recurrence:

\[
T(n)=aT(n/b)+\Theta\left(n^d(\log n)^k\right),
\]

where \(a\ge1\), \(b>1\), \(d\) is a constant, and \(k\) is a real constant. Set:

\[
c=\log_b a.
\]

Assume non-negative costs, constant base condition, uniformly decreasing subproblem sizes, and that the usual conditions of divide-and-conquer recurrences are satisfied.

General result:

\[
T(n)=
\begin{cases}
\Theta(n^c),&d<c,\\[4pt]
\Theta(n^d(\log n)^k),&d>c,\\[4pt]
\Theta(n^c(\log n)^{k+1}),&d=c,\ k>-1,\\[4pt]
\Theta(n^c\log\log n),&d=c,\ k=-1,\\[4pt]
\Theta(n^c),&d=c,\ k<-1.
\end{cases}
\]

In the case \(d>c\), the family of functions \(n^d(\log n)^k\) satisfies the regularity condition for sufficiently large \(n\). For other general functions, this condition must still be checked.

### 4.1. Case \(d<c\)

The non-recursive cost is smaller than \(n^c\) by a polynomial gap. Even when multiplied by a fixed logarithmic power, the polynomial gap still dominates.

The total work at the leaves is \(\Theta(n^c)\), so:

\[
T(n)=\Theta(n^c).
\]

### 4.2. Case \(d>c\)

The cost at the root is:

\[
f(n)=\Theta(n^d(\log n)^k).
\]

Moving down one level, the polynomial part decreases by approximately the ratio:

\[
\frac{a}{b^d}=b^{c-d}<1.
\]

The logarithmic factor does not alter the geometric decay because \(d-c\) is a positive constant. The sum across levels therefore has the same order as the root level:

\[
T(n)=\Theta(n^d(\log n)^k).
\]

### 4.3. Critical case \(d=c\)

When \(d=c\):

\[
\frac{a}{b^d}=1.
\]

The polynomial part of the total work per level neither grows nor decays geometrically. We must sum the logarithmic factors across all levels.

This is the case that has three different outcomes depending on \(k\).

## 5. Proof of the critical case via a recursion tree

Assume:

\[
T(n)=aT(n/b)+\Theta(n^c(\log n)^k),
\qquad c=\log_b a.
\]

The height of the tree is:

\[
h=\Theta(\log n).
\]

At level \(i\), the total work is:

\[
W_i
=
a^i
\left(\frac{n}{b^i}\right)^c
\left(\log\frac{n}{b^i}\right)^k.
\]

Since \(a=b^c\):

\[
a^i\left(\frac{n}{b^i}\right)^c
=
b^{ci}\frac{n^c}{b^{ci}}
=
n^c.
\]

Therefore:

\[
W_i
=
\Theta\left(
n^c\left(\log\frac{n}{b^i}\right)^k
\right).
\]

Set \(j=h-i\), i.e., the number of levels remaining to the leaves. Then the problem size at level \(i\) has order \(b^j\), so the logarithm of the size has order \(j+1\). Thus:

\[
W_i=\Theta(n^c(j+1)^k).
\]

Summing across all levels:

\[
T(n)
=
\Theta\left(
n^c\sum_{j=0}^{h}(j+1)^k
\right)
+
\Theta(n^c).
\]

Since \(h=\Theta(\log n)\), the result depends on the sum:

\[
\sum_{j=1}^{h}j^k.
\]

### 5.1. When \(k>-1\)

The power sum has order:

\[
\sum_{j=1}^{h}j^k
=
\Theta(h^{k+1}).
\]

Substituting \(h=\Theta(\log n)\):

\[
T(n)=\Theta(n^c(\log n)^{k+1}).
\]

### 5.2. When \(k=-1\)

The sum becomes the harmonic sum:

\[
\sum_{j=1}^{h}\frac1j
=
\Theta(\log h).
\]

Since \(h=\Theta(\log n)\):

\[
T(n)=\Theta(n^c\log\log n).
\]

### 5.3. When \(k<-1\)

The series:

\[
\sum_{j=1}^{\infty}j^k
\]

converges. The total work across levels is \(\Theta(n^c)\), the same order as the cost at the leaves:

\[
T(n)=\Theta(n^c).
\]

The threshold \(k=-1\) therefore stems directly from the convergence of the power series.

## 6. Example: \(n\log n\) at the balance threshold

Consider:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

We have:

\[
a=2,\quad b=2,\quad c=\log_2 2=1.
\]

Here \(d=1=c\), \(k=1\). Since \(k>-1\):

\[
T(n)=\Theta(n(\log n)^2).
\]

### 6.1. View through the recursion tree

At the root level, the work is:

\[
\Theta(n\log n).
\]

At the next level, there are two problems of size \(n/2\), with total work:

\[
2\cdot\Theta\left(\frac n2\log\frac n2\right)
=
\Theta(n(\log n-1)).
\]

Each level reduces the logarithm by a constant amount, yet there are \(\Theta(\log n)\) levels. The sum is roughly:

\[
n\left(\log n+(\log n-1)+\cdots+1\right)
=
\Theta(n(\log n)^2).
\]

### 6.2. Comparison with Merge Sort

Merge Sort has:

\[
T(n)=2T(n/2)+\Theta(n)
=
\Theta(n\log n).
\]

If the combine cost at each call increases from \(n\) to \(n\log n\), the total time increases by an extra logarithmic factor:

\[
\Theta(n\log n)
\longrightarrow
\Theta(n\log^2 n).
\]

## 7. Example: \(n/\log n\) at the balance threshold

Consider:

\[
T(n)=2T(n/2)+\Theta\left(\frac n{\log n}\right).
\]

We have \(c=1\), \(d=1\), \(k=-1\).

Applying the critical case \(k=-1\):

\[
\boxed{T(n)=\Theta(n\log\log n)}.
\]

### 7.1. Explanation via the tree

At a level \(j\) layers away from the leaves, the total work has order:

\[
\Theta\left(\frac{n}{j+1}\right).
\]

Summing across levels:

\[
n\sum_{j=1}^{\Theta(\log n)}\frac1j
=
\Theta(n\log\log n).
\]

This is a classic example showing that a logarithm in the denominator cannot be ignored.

### 7.2. Distinguishing from \(n\)

The two functions:

\[
n,\qquad \frac n{\log n}
\]

have the same polynomial exponent 1, but when accumulated across \(\Theta(\log n)\) levels, the sum of the second function only gains \(\log\log n\), whereas the sum of the first gains \(\log n\).

## 8. Example: \(n/(\log n)^2\) at the balance threshold

Consider:

\[
T(n)=2T(n/2)+\Theta\left(\frac n{(\log n)^2}\right).
\]

Here \(c=d=1\), \(k=-2<-1\).

Since:

\[
\sum_{j=1}^{\infty}\frac1{j^2}
\]

converges, the total level cost does not exceed a constant times \(n\). The leaf cost is also \(\Theta(n)\).

Therefore:

\[
\boxed{T(n)=\Theta(n)}.
\]

Even though each node has cost \(n/(\log n)^2\), the leaves still play the decisive role in the overall order.

## 9. Example: positive logarithmic factor above the threshold

Consider:

\[
T(n)=2T(n/2)+\Theta(n\log^3 n).
\]

We have \(c=d=1\), \(k=3\). Since \(k>-1\):

\[
T(n)=\Theta(n\log^4 n).
\]

The rule in the critical case is to increment the logarithmic exponent by one:

\[
(\log n)^k
\longrightarrow
(\log n)^{k+1}.
\]

## 10. Example: non-recursive cost larger than the benchmark

Consider:

\[
T(n)=2T(n/2)+\Theta(n^2\log n).
\]

We have:

\[
c=1,\qquad d=2.
\]

Since \(d>c\), the cost at the root dominates:

\[
T(n)=\Theta(n^2\log n).
\]

We can verify regularity:

\[
\frac{a f(n/2)}{f(n)}
=
\frac{2\cdot (n/2)^2\log(n/2)}
{n^2\log n}
=
\frac12\cdot\frac{\log(n/2)}{\log n}
\longrightarrow\frac12<1.
\]

Since the ratio approaches a constant less than 1, the regularity condition is satisfied for sufficiently large \(n\).

## 11. Example: non-recursive cost smaller than the benchmark

Consider:

\[
T(n)=2T(n/2)+\Theta(\sqrt n\log^5 n).
\]

We have \(c=1\), \(d=1/2<c\). The polynomial gap between \(n^{1/2}\) and \(n\) outweighs any fixed logarithmic factor.

Therefore:

\[
T(n)=\Theta(n).
\]

The leaves dominate even though the cost at each node is not constant.

## 12. Example: number of subproblems not a power of \(b\)

Consider:

\[
T(n)=3T(n/2)+\Theta(n\log n).
\]

We have:

\[
c=\log_2 3\approx1.585.
\]

The non-recursive cost has \(d=1<c\). Therefore:

\[
T(n)=\Theta(n^{\log_2 3}).
\]

The \(\log n\) factor is not enough to bridge the polynomial gap between \(n\) and \(n^{1.585}\).

This example reminds us to compute \(c=\log_b a\) first and not assume the benchmark is always \(n\).

## 13. Perspective through sums and integrals

The extended version can be understood through the sum:

\[
\sum_{j=1}^{\log n}j^k.
\]

This sum can be estimated using the integral:

\[
\int_1^{\log n}x^k\,dx.
\]

If \(k\ne-1\):

\[
\int x^k\,dx=\frac{x^{k+1}}{k+1}.
\]

If \(k=-1\):

\[
\int\frac1x\,dx=\log x.
\]

Therefore:

- \(k>-1\): the integral grows like \((\log n)^{k+1}\).
- \(k=-1\): the integral grows like \(\log\log n\).
- \(k<-1\): the integral converges to a constant as the upper limit approaches infinity.

The integral method is an intuitive explanation; when a rigorous proof is needed, use sum–integral comparison with an appropriate positive monotonic function.

## 14. Extension with \(\log\log n\)

Some cost functions include an iterated logarithm:

\[
f(n)=\Theta\left(
n^c(\log n)^k(\log\log n)^q
\right).
\]

At the threshold \(d=c\), the work per level \(j\) layers from the leaves has order:

\[
n^c j^k(\log j)^q
\]

for sufficiently large \(j\).

The sum to evaluate is:

\[
n^c\sum_{j=2}^{\Theta(\log n)}j^k(\log j)^q.
\]

Several useful results:

- If \(k>-1\), the sum has order \((\log n)^{k+1}(\log\log n)^q\).
- If \(k=-1\) and \(q>-1\), the sum has order \((\log\log n)^{q+1}\).
- If \(k=-1\) and \(q=-1\), the sum has order \(\log\log\log n\).
- If \(k=-1\) and \(q<-1\), the sum converges.
- If \(k<-1\), the sum converges for any fixed \(q\).

Therefore, when \(k=-1,q>-1\):

\[
T(n)=
\Theta\left(n^c(\log\log n)^{q+1}\right).
\]

When \(k=-1,q=-1\):

\[
T(n)=\Theta(n^c\log\log\log n).
\]

When \(k=-1,q<-1\) or \(k<-1\):

\[
T(n)=\Theta(n^c).
\]

These formulas are the next iteration of the same level-summing principle. When there are multiple logarithmic layers or complex slowly varying functions, one should check the sum/integral directly instead of forcing a classical Master Theorem case.

## 15. Multiple non-recursive cost terms

Some recurrences have:

\[
T(n)=aT(n/b)+f_1(n)+f_2(n).
\]

If the functions are non-negative, they can be combined into:

\[
f(n)=f_1(n)+f_2(n).
\]

The term with the larger growth rate usually dominates the sum, though among terms with the same polynomial exponent, logarithms determine the order.

Example:

\[
f(n)=n\log n+n(\log n)^{1/2}+n.
\]

The first term is the largest, so:

\[
f(n)=\Theta(n\log n).
\]

If:

\[
f(n)=\frac n{\log n}+\frac n{(\log n)^2},
\]

the first term is larger, hence:

\[
f(n)=\Theta(n/\log n).
\]

After simplifying \(f(n)\), apply the corresponding Master version.

## 16. Regularity condition and assumptions

Not every function \(f(n)\) can be plugged into the three extended cases mechanically.

### 16.1. Base condition

One must specify:

\[
T(n)=\Theta(1)
\]

for \(n\) smaller than a fixed threshold. If the base cost depends on data or other sizes, it must be included in the model.

### 16.2. Non-negative cost

The recursion tree sums node costs. Usual cost functions are non-negative. If there is algebraic cancellation or negative terms, the direct cost-summing argument cannot be applied.

### 16.3. Evenly divided sizes

The form \(aT(n/b)\) assumes subproblems have nearly equal sizes. If the sizes differ significantly, each branch must be analyzed separately or a more general theorem must be used.

### 16.4. Regularity in the large-cost case

In the classical form, when \(f(n)\) is larger than \(n^c\) by a polynomial gap, one must check:

\[
a f(n/b)\le qf(n)
\]

for a sufficiently small \(q<1\).

For \(f(n)=\Theta(n^d(\log n)^k)\), \(d>c\), the asymptotic ratio is \(a/b^d<1\), so this condition holds in the standard model.

For strongly oscillating or non-monotonic functions, the root-dominant conclusion may fail if unchecked.

### 16.5. Integers and rounding

Input sizes are usually integers. The expression \(n/b\) may be replaced by \(\lfloor n/b\rfloor\) or \(\lceil n/b\rceil\). For balanced recurrences under usual conditions, rounding does not change the asymptotic order.

However, one should state the convention clearly if small sizes introduce special cases.

## 17. When the extended Master Theorem does not apply directly

### 17.1. Unequal subproblem sizes

Example:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

The two subproblems have different sizes and cannot be written directly as \(aT(n/b)\) with a single \(b\).

One can use a recursion tree or the Akra–Bazzi theorem.

### 17.2. Varying number of subproblems

If the number of branches depends on \(n\), for example:

\[
T(n)=\sqrt n\,T(\sqrt n)+f(n),
\]

the standard Master model is not suitable.

### 17.3. Size reduction not by a fixed ratio

If each step reduces \(n\) to \(n-\sqrt n\) or \(n-1\), other methods are needed such as direct summation, substitution and induction proof, or discrete difference equations.

### 17.4. Oscillating cost functions

If \(f(n)\) does not have the form \(\Theta(n^d(\log n)^k)\) and oscillates strongly, comparing exponents may not suffice. Build the recursion tree and sum the actual costs level by level.

## 18. The Akra–Bazzi theorem as a more general tool

For recurrences with multiple different subproblem sizes:

\[
T(x)=\sum_{i=1}^{m}a_iT(b_ix+h_i(x))+g(x),
\]

where \(a_i>0\), \(0<b_i<1\), and the perturbation functions \(h_i(x)\) are suitably bounded, the Akra–Bazzi theorem provides a more general solution method.

Find \(p\) satisfying:

\[
\sum_{i=1}^{m}a_ib_i^p=1.
\]

Under the regularity conditions of the theorem, the solution has the form:

\[
T(x)=
\Theta\left(
x^p
\left(
1+\int_{1}^{x}\frac{g(u)}{u^{p+1}}\,du
\right)
\right).
\]

The integral formula also explains why logarithms appear: when the integrand is close to \(1/u\), the integral yields \(\log x\); if \(1/(u\log u)\) appears, we get \(\log\log x\).

Akra–Bazzi is not an unconditional replacement. One must check the assumptions on coefficients, reduction ratios, perturbation functions, and regularity before using it.

## 19. Procedure for solving a recurrence with logarithmic factors

The following procedure can be applied:

1. Write down the recurrence form and base condition clearly.
2. Identify \(a\), \(b\), \(f(n)\).
3. Compute \(c=\log_b a\).
4. Express \(f(n)\) in the form \(n^d(\log n)^k\), or a closely equivalent form.
5. Compare \(d\) with \(c\).
6. If \(d<c\), check the polynomial gap and conclude that the leaves dominate.
7. If \(d>c\), check the regularity condition and conclude that the root dominates.
8. If \(d=c\), check whether \(k>-1\), \(k=-1\), or \(k<-1\).
9. If \(\log\log n\) is present, use power sums with logarithms or integrals.
10. If subproblems are unbalanced, consider a recursion tree or Akra–Bazzi.
11. Verify the result by substituting back into the recurrence or comparing with the tree.
12. Explicitly note assumptions on rounding, base cost, and non-negativity.

### 19.1. Quick decision table

Set \(c=\log_b a\), \(f(n)=\Theta(n^d(\log n)^k)\).

| Relation | Condition | Solution |
|---|---|---|
| \(d<c\) | fixed \(k\) | \(\Theta(n^c)\) |
| \(d>c\) | Regularity; standard family satisfies when \(d>c\) | \(\Theta(n^d(\log n)^k)\) |
| \(d=c\) | \(k>-1\) | \(\Theta(n^c(\log n)^{k+1})\) |
| \(d=c\) | \(k=-1\) | \(\Theta(n^c\log\log n)\) |
| \(d=c\) | \(k<-1\) | \(\Theta(n^c)\) |

## 20. Checking results by back-substitution

After guessing a solution, it can be checked by substituting into the recurrence.

Example:

\[
T(n)=2T(n/2)+n\log n.
\]

Guess:

\[
T(n)=\Theta(n\log^2 n).
\]

If we substitute a representative function \(n\log^2 n\):

\[
2\cdot\frac n2\log^2(n/2)+n\log n
=
n(\log n-\log2)^2+n\log n.
\]

Expanding:

\[
n\log^2 n
-2n(\log2)\log n
+n(\log2)^2
+n\log n.
\]

The highest-order term remains \(n\log^2 n\). This agrees with the predicted solution.

Back-substitution helps check the order, but a single substitution does not replace upper- and lower-bound proofs. When \(\Theta\) needs to be proved, both sides must be proved or one must rely on the stated theorem with all hypotheses satisfied.

## 21. Summary examples

| Recurrence | \(c=\log_b a\) | \(d,k\) | Result |
|---|---:|---:|---|
| \(2T(n/2)+n\log n\) | 1 | \(d=1,k=1\) | \(\Theta(n\log^2 n)\) |
| \(2T(n/2)+n/\log n\) | 1 | \(d=1,k=-1\) | \(\Theta(n\log\log n)\) |
| \(2T(n/2)+n/\log^2 n\) | 1 | \(d=1,k=-2\) | \(\Theta(n)\) |
| \(2T(n/2)+n^2\log n\) | 1 | \(d=2,k=1\) | \(\Theta(n^2\log n)\) |
| \(2T(n/2)+\sqrt n\log^5 n\) | 1 | \(d=1/2,k=5\) | \(\Theta(n)\) |
| \(3T(n/2)+n\log n\) | \(\log_2 3\) | \(d=1\) | \(\Theta(n^{\log_2 3})\) |
| \(4T(n/2)+n^2/\log n\) | 2 | \(d=2,k=-1\) | \(\Theta(n^2\log\log n)\) |
| \(4T(n/2)+n^2/\log^3 n\) | 2 | \(d=2,k=-3\) | \(\Theta(n^2)\) |

The results assume balanced recurrences, non-negative costs, and constant base conditions.

## 22. Common mistakes

- **Comparing only polynomial exponents.** When \(d=c\), the logarithmic exponent must also be examined.
- **Always adding one logarithm.** That rule only holds when \(d=c\) and \(k>-1\).
- **Ignoring the case \(k=-1\).** This is the case that yields \(\log\log n\).
- **Assuming every \(k<0\) leads to \(n^c\).** Only when \(k<-1\); \(k=-1\) produces an extra \(\log\log n\).
- **Confusing \(n/\log n\) with \(n/\log^2 n\).** The two recurrences have different solutions: \(n\log\log n\) and \(n\).
- **Using the Master Theorem when subproblem sizes are unequal.** A recursion tree or Akra–Bazzi is needed.
- **Omitting the regularity condition.** The large-\(f(n)\) case requires checking cost decay across levels.
- **Forgetting the leaf cost.** The total work at the leaves can determine the solution when the level sum converges.
- **Confusing different logarithm bases.** Changing bases only multiplies by a constant and does not change the asymptotic order.
- **Handling \(\log\log n\) carelessly at small inputs.** Asymptotic formulas only consider sufficiently large \(n\); the base condition handles the small domain.
- **Treating back-substitution as a complete proof.** Upper and lower bounds are needed, or the theorem must be applied under valid conditions.
- **Ignoring additive terms.** Sums of non-negative costs must be simplified before comparing.
- **Confusing work at one level with total work.** The solution is the sum of all levels plus the leaves.
- **Applying iterated-log formulas without checking convergence.** With \(\log\log n\), the exponent of \(\log\log n\) must also be checked.
- **Forgetting the definition \(c=\log_b a\).** The comparison benchmark changes with the number of branches and reduction ratio.

## 23. Self-check exercises

1. For \(T(n)=aT(n/b)+f(n)\), what do \(a\), \(b\), and \(f(n)\) represent?
2. Set \(c=\log_b a\). What order is the number of leaves in the recursion tree?
3. State the three classical Master Theorem cases.
4. Why must the logarithmic factor be examined separately when \(d=c\)?
5. Solve \(T(n)=2T(n/2)+n\log n\).
6. Solve \(T(n)=2T(n/2)+n/\log n\).
7. Solve \(T(n)=2T(n/2)+n/\log^2 n\).
8. Solve \(T(n)=2T(n/2)+n\log^4 n\).
9. Solve \(T(n)=2T(n/2)+n^2\log^3 n\).
10. Solve \(T(n)=2T(n/2)+\sqrt n\log^7 n\).
11. Solve \(T(n)=3T(n/2)+n\log^2 n\).
12. When \(k=-1\), what quantity in \(n\) does the harmonic sum produce?
13. Why does \(k<-1\) lead to a convergent sum across levels?
14. Why does \(k>-1\) add an extra logarithmic factor?
15. Write the formula for the total work at level \(i\) of the recursion tree.
16. What does the regularity condition ensure?
17. When should Akra–Bazzi be used instead of the Master Theorem?
18. For \(f(n)=n^c(\log n)^{-1}(\log\log n)^2\), what order is the solution?
19. Why do base-2 and base-10 logarithms not change the \(\Theta\) result?
20. Outline the procedure for solving a recurrence with a logarithmic factor.

**Suggested answers**

1. \(a\) is the number of subproblems; \(b\) is the size reduction factor; \(f(n)\) is the work outside the recursive calls.
2. \(\Theta(a^{\log_b n})=\Theta(n^{\log_b a})=\Theta(n^c)\).
3. \(f\) smaller than \(n^c\): leaves dominate; same order: multiply by \(\log n\); polynomially larger with regularity: root dominates.
4. Because the polynomial part of the work per level cancels out; the remaining sum is the sum of logarithmic powers over the distance to the leaves.
5. \(c=d=1,k=1\), so \(\Theta(n\log^2 n)\).
6. \(c=d=1,k=-1\), so \(\Theta(n\log\log n)\).
7. \(c=d=1,k=-2\), so \(\Theta(n)\).
8. \(c=d=1,k=4\), so \(\Theta(n\log^5 n)\).
9. \(c=1,d=2>c\), so \(\Theta(n^2\log^3 n)\).
10. \(c=1,d=1/2<c\), so \(\Theta(n)\).
11. \(c=\log_2 3>1=d\), so \(\Theta(n^{\log_2 3})\).
12. \(\log\log n\).
13. Because the series \(\sum j^k\) converges when \(k<-1\).
14. Because \(\sum_{j=1}^{h}j^k=\Theta(h^{k+1})\), with \(h=\Theta(\log n)\).
15. \(W_i=a^i f(n/b^i)\).
16. Ensures that level costs decrease fast enough so that the sum of lower levels has the same order as the cost at the root.
17. When subproblem sizes are unequal or there are multiple different reduction ratios.
18. At the threshold \(d=c\), \(k=-1,q=2>-1\), so \(\Theta(n^c(\log\log n)^3)\).
19. Two bases differ only by a multiplicative constant factor.
20. Write the recurrence and base case; compute \(c\); put \(f\) into the form \(n^d\log^k n\); compare \(d,c\); if equal examine \(k\); check conditions; verify with a tree or back-substitution.

## 24. Key takeaways

For a balanced recurrence:

\[
T(n)=aT(n/b)+\Theta(n^d(\log n)^k),
\qquad c=\log_b a,
\]

compare \(d\) with \(c\) first. If \(d<c\), the leaves dominate and the solution is \(\Theta(n^c)\). If \(d>c\), the cost at the root dominates under the regularity condition and the solution is \(\Theta(n^d(\log n)^k)\).

The key extension lies at \(d=c\). Then:

\[
T(n)=
\begin{cases}
\Theta(n^c(\log n)^{k+1}),&k>-1,\\
\Theta(n^c\log\log n),&k=-1,\\
\Theta(n^c),&k<-1.
\end{cases}
\]

The three cases arise from the sum \(\sum j^k\) over the levels of the tree. If iterated logarithms, uneven subproblem sizes, or oscillating cost functions appear, analyze the sum/integral directly or use a more general tool such as Akra–Bazzi after checking its assumptions.
