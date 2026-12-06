# Akra-Bazzi theorem for unequal divide-and-conquer recurrences

Many divide-and-conquer algorithms do not split the input into equal parts. A single call may create two subproblems of sizes \(n/3\) and \(2n/3\), or three subproblems of sizes \(n/2\), \(n/4\), and \(n/8\). In that case, the familiar recurrence form of the Master Theorem:

\[
T(n)=aT(n/b)+g(n)
\]

does not directly describe the problem structure, because the subcalls have different sizes.

The **Akra–Bazzi theorem** extends this analysis to a class of divide-and-conquer recurrences with unequal subproblem sizes. Instead of only comparing the number of branches against a single common division factor, we find an exponent \(p\) satisfying a characteristic equation of the size ratios. Afterward, an integral tells us how much the non-recursive cost contributes to the total time.

This lesson belongs to the **Computer Science Algorithm Analysis** course, which studies the correctness, time, and memory of algorithms by input size. We will construct the Akra–Bazzi recurrence form, understand the meaning of the exponent \(p\), apply the integral formula, handle common rounding operations, and analyze examples such as unequal partitioning, multi-branch search, and divide-and-conquer algorithms.

After this lesson, you will be able to:

- Recognize when a divide-and-conquer recurrence does not fit the basic Master form.
- Write recurrences with multiple subproblem size ratios.
- Set up and solve the equation determining the exponent \(p\).
- Apply the Akra–Bazzi formula to compute running time.
- Analyze non-recursive costs in polynomial and polynomial-times-logarithm forms.
- Handle rounding discrepancies such as floor, ceiling, or small additive perturbations.
- Check assumptions before applying the theorem.
- Distinguish total sequential work from the depth and memory of an algorithm.

## 1. Why is Akra–Bazzi needed?

The basic Master Theorem is commonly used for the recurrence:

\[
T(n)=aT(n/b)+g(n),
\]

where each call creates \(a\) subproblems, each of size approximately \(n/b\).

For example:

\[
T(n)=2T(n/2)+n
\]

has two equal subproblems. The recursion tree is balanced in size, so the cost at each level is easy to compute.

Now consider:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

The current call creates two subproblems of different sizes. No single \(b\) can be chosen to write both as \(n/b\). Directly applying the basic Master Theorem loses information about the partitioning structure.

Akra–Bazzi lets us model:

\[
T(n)=T(n/3)+T(2n/3)+g(n)
\]

and more general forms:

\[
T(n)=\sum_{i=1}^{k}a_iT(b_i n)+g(n).
\]

Here the ratios \(b_i\) may differ. The theorem determines the exponent \(p\) from the equation:

\[
\sum_{i=1}^{k}a_i b_i^p=1.
\]

Then, the running time is determined through an integral depending on \(g(n)\).

### When should you think of Akra–Bazzi?

- A call creates multiple subproblems with different size ratios.
- Subproblem sizes are \(n/3\) and \(2n/3\), or other fixed fractions.
- There are multiple branches with non-uniform counts and shrinking ratios.
- Subproblem sizes have small rounding differences relative to ideal ratios.
- Total running time of an unbalanced divide-and-conquer algorithm needs to be analyzed.

If all subproblems have the same size \(n/b\), the Master Theorem is usually more concise. Akra–Bazzi is useful when distinct ratios must be preserved.

## 2. The Akra–Bazzi recurrence form

A commonly used form of the Akra–Bazzi recurrence is:

\[
\boxed{
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x)
}
\]

with typical conditions:

- \(a_i>0\) are fixed coefficients.
- \(0<b_i<1\) are fixed size-shrinking ratios.
- \(h_i(x)\) are additive perturbations, typically satisfying:

\[
h_i(x)=O\left(\frac{x}{\log^2 x}\right).
\]

- \(g(x)\) is the non-recursive cost, non-negative and bounded by a polynomial in \(x\) in the standard version of the theorem.
- The recurrence holds for sufficiently large \(x\); values in the base domain are appropriately bounded.

For many algorithms, we use the simplified form:

\[
\boxed{
T(n)=\sum_{i=1}^{k}a_iT(b_i n)+g(n).
}
\]

The coefficients \(a_i\) usually represent the multiplicity of subproblems with the corresponding ratio. For example, if there are two subproblems of size \(n/3\) and one subproblem of size \(n/2\), we write:

\[
T(n)=2T(n/3)+T(n/2)+g(n).
\]

When sizes are integers, the actual recurrence often takes the form:

\[
T(n)=T(\lfloor n/3\rfloor)+T(\lceil 2n/3\rceil)+g(n).
\]

Rounding discrepancies are constants or bounded much smaller than \(n/\log^2 n\), so they typically fall within what the theorem handles.

### Meaning of the components

| Symbol | Meaning |
|---|---|
| \(T(x)\) | Running time on a problem of size \(x\) |
| \(k\) | Number of subproblem groups with distinct ratios |
| \(a_i\) | Coefficient for the number of subproblems in group \(i\) |
| \(b_i\) | Size ratio of the \(i\)-th subproblem group |
| \(h_i(x)\) | Additive deviation from the ideal size |
| \(g(x)\) | Non-recursive cost at the current call |

In an algorithm model, \(g(x)\) can include partitioning, data scanning, copying, merging, checking, or other operations performed at the current call.

## 3. Equation determining the exponent \(p\)

The most important step of Akra–Bazzi is finding \(p\) satisfying:

\[
\boxed{
\sum_{i=1}^{k}a_i b_i^p=1.
}
\]

This is the characteristic equation of the splitting ratios.

With \(a_i>0\) and \(0<b_i<1\), the function:

\[
F(p)=\sum_{i=1}^{k}a_i b_i^p
\]

is continuous and strictly decreasing in \(p\), because each \(b_i^p\) decreases as \(p\) increases. As \(p\) approaches positive infinity, \(F(p)\) approaches \(0\); as \(p\) approaches negative infinity, \(F(p)\) grows without bound. Therefore, there is a unique real root.

In typical algorithmic recurrences, the total number of branches \(\sum_i a_i\) is usually at least \(1\), so the root \(p\) is typically non-negative.

### Intuition behind the equation

If all subproblems have the same ratio \(1/b\) and there are \(a\) branches, the equation becomes:

\[
a(1/b)^p=1.
\]

Which gives:

\[
a=b^p
\quad\Longrightarrow\quad
p=\log_b a.
\]

This is precisely the exponent appearing in the Master Theorem. Thus, Akra–Bazzi generalizes the exponent \(\log_b a\) to the case of multiple distinct ratios \(b_i\).

### How to solve for \(p\)

There are three common ways:

1. **Algebraic analysis:** used when ratios are simple powers or the equation allows substitution.
2. **Numerical root finding:** used with a calculator or numerical methods when no closed-form solution exists.
3. **Bounding the root:** choose two values \(p_1,p_2\), compute \(F(p_1)\) and \(F(p_2)\), then use monotonicity to locate an interval containing the root.

To approximate the root by bisection:

- Choose \(p_L,p_R\) such that \(F(p_L)\geq1\) and \(F(p_R)\leq1\).
- Compute \(p_M=(p_L+p_R)/2\).
- If \(F(p_M)>1\), raise the left bound to \(p_M\).
- If \(F(p_M)<1\), lower the right bound to \(p_M\).
- Repeat until the interval is sufficiently small.

Because \(F\) is strictly decreasing, this procedure converges to the unique root.

## 4. The Akra–Bazzi formula

After finding \(p\), the standard version of the theorem gives:

\[
\boxed{
T(x)=
\Theta\left(
x^p\left(
1+\int_1^x\frac{g(u)}{u^{p+1}}\,du
\right)
\right).
}
\]

Where:

- \(p\) is the root of \(\sum_i a_i b_i^p=1\).
- \(g(u)\) is the non-recursive cost at size \(u\).
- The integral accumulates the effect of non-recursive cost over scales from a constant up to \(x\).
- The term \(1\) preserves the contribution of the recursive structure and base levels.

The formula can be read in two parts:

\[
T(x)=
\Theta\left(
x^p
+
x^p\int_1^x\frac{g(u)}{u^{p+1}}\,du
\right).
\]

The \(x^p\) part reflects the number and structure of subproblems at the bottom of the tree. The integral part reflects the total non-recursive cost.

### Why is there an integral?

In a recursion tree, each level contains problems of various sizes. When sizes shrink by fixed ratios, we can group costs by scale \(u\). The integral acts as an approximation to the summed contribution across scales, weighted by the number of subproblems at that scale.

The factor \(u^{-(p+1)}\) scales the cost \(g(u)\) according to the characteristic exponent \(p\). Thanks to this, the formula handles non-recursive costs that grow fast, grow slowly, or sit right at the balance threshold.

### How to use it in practice

For the recurrence:

\[
T(n)=\sum_i a_iT(b_i n)+g(n),
\]

follow these steps:

1. Record the pairs \((a_i,b_i)\).
2. Solve \(\sum_i a_i b_i^p=1\).
3. Substitute \(g(u)\) into the integral.
4. Compute the asymptotic order of the integral for large \(u\).
5. Multiply by \(n^p\).
6. Compare with the \(n^p\) term outside.
7. Conclude \(\Theta\) under the theorem's assumptions.

## 5. Case where the non-recursive cost is polynomial

A common form is:

\[
g(n)=\Theta(n^d),
\]

with constant \(d\geq0\).

Substituting into the integral:

\[
\int_1^n\frac{u^d}{u^{p+1}}\,du
=
\int_1^n u^{d-p-1}\,du.
\]

The result depends on the relation between \(d\) and \(p\).

### Case 1: \(d<p\)

When \(d-p<0\), the integral is bounded by a constant as \(n\) grows:

\[
\int_1^n u^{d-p-1}\,du=\Theta(1).
\]

Therefore:

\[
\boxed{T(n)=\Theta(n^p).}
\]

The non-recursive cost grows more slowly than the contribution from the branching structure. The \(n^p\) term dominates.

### Case 2: \(d=p\)

When \(d=p\):

\[
\int_1^n\frac{u^p}{u^{p+1}}\,du
=
\int_1^n\frac1u\,du
=
\ln n.
\]

Hence:

\[
\boxed{T(n)=\Theta(n^p\log n).}
\]

Costs across different scales balance out, introducing an extra logarithmic factor.

### Case 3: \(d>p\)

When \(d>p\):

\[
\int_1^n u^{d-p-1}\,du
=
\Theta(n^{d-p}).
\]

Multiplying by \(n^p\):

\[
T(n)=\Theta(n^p n^{d-p})
=\boxed{\Theta(n^d).}
\]

The non-recursive cost grows faster than the branching structure, so it dominates the total.

### Summary table

| Exponent comparison | Integral | Running time |
|---|---|---|
| \(d<p\) | \(\Theta(1)\) | \(\Theta(n^p)\) |
| \(d=p\) | \(\Theta(\log n)\) | \(\Theta(n^p\log n)\) |
| \(d>p\) | \(\Theta(n^{d-p})\) | \(\Theta(n^d)\) |

This table resembles the three cases of the Master Theorem. The difference is that \(p\) is computed from all ratios \(b_i\), so subproblems do not need to have the same size.

## 6. Example 1: Two subproblems of sizes \(n/3\) and \(2n/3\)

Consider:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

We have:

\[
a_1=a_2=1,\qquad
b_1=\frac13,\quad b_2=\frac23,
\]

and:

\[
g(n)=\Theta(n).
\]

### Step 1 — Find \(p\)

Characteristic equation:

\[
\left(\frac13\right)^p+
\left(\frac23\right)^p=1.
\]

Trying \(p=1\):

\[
\frac13+\frac23=1.
\]

So:

\[
p=1.
\]

### Step 2 — Compare cost \(g(n)\) with \(n^p\)

We have \(g(n)=\Theta(n)\), i.e. \(d=1=p\).

### Step 3 — Apply the formula

\[
T(n)=
\Theta\left(
n\left(
1+\int_1^n\frac{u}{u^2}\,du
\right)
\right).
\]

Simplifying:

\[
\begin{aligned}
T(n)
&=\Theta\left(
n\left(1+\int_1^n\frac1u\,du\right)
\right)\\
&=\Theta(n(1+\ln n)).
\end{aligned}
\]

Therefore:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

This example is useful because the two subproblems have unequal sizes, yet their sizes sum to \(n\). A linear total partitioning cost is repeated across roughly \(\log n\) levels.

## 7. Example 2: Two ratios \(1/2\) and \(1/4\), constant cost

Consider:

\[
T(n)=T(n/2)+T(n/4)+1.
\]

We have:

\[
a_1=a_2=1,\qquad
b_1=\frac12,\quad b_2=\frac14,
\]

and \(g(n)=\Theta(1)\).

### Step 1 — Find \(p\)

Equation:

\[
\left(\frac12\right)^p+
\left(\frac14\right)^p=1.
\]

Set:

\[
y=2^{-p}.
\]

Then:

\[
2^{-p}+4^{-p}=y+y^2=1.
\]

Solving the quadratic equation:

\[
y=\frac{-1+\sqrt5}{2}
=\frac1\varphi,
\]

where \(\varphi=(1+\sqrt5)/2\). Therefore:

\[
2^{-p}=\frac1\varphi.
\]

Which gives:

\[
\boxed{p=\log_2\varphi.}
\]

This value is approximately \(0.694\).

### Step 2 — Compare \(g(n)\) with \(n^p\)

Since \(g(n)=\Theta(1)=\Theta(n^0)\), we have \(d=0<p\).

### Step 3 — Conclusion

By the case \(d<p\):

\[
\boxed{
T(n)=\Theta(n^{\log_2\varphi}).
}
\]

This example shows that the growth exponent does not have to be an integer. It is determined by the equation summing the powered ratios.

## 8. Example 3: Two subproblems \(n/2\) and \(n/3\), linear cost

Consider:

\[
T(n)=T(n/2)+T(n/3)+n.
\]

We have:

\[
a_1=a_2=1,\qquad
b_1=\frac12,\quad b_2=\frac13.
\]

Characteristic equation:

\[
(1/2)^p+(1/3)^p=1.
\]

There is no simple closed-form solution. However, we can locate the root by testing two values:

- For \(p=0\), the sum equals \(2>1\).
- For \(p=1\), the sum equals \(1/2+1/3=5/6<1\).

Since the function is strictly decreasing, the unique root satisfies:

\[
0<p<1.
\]

The non-recursive cost is \(g(n)=\Theta(n)\), so \(d=1>p\). By the case where non-recursive cost dominates:

\[
\boxed{T(n)=\Theta(n).}
\]

There is no need to compute \(p\) to many decimal places to draw this conclusion. Proving \(p<1\) is sufficient.

### Algorithmic meaning

Each call splits into two subproblems whose sizes sum to:

\[
\frac n2+\frac n3=\frac{5n}{6}<n.
\]

The total work size at subsequent levels shrinks by a ratio less than \(1\). Therefore, the linear cost at the root plus the remaining levels is still \(\Theta(n)\).

## 9. Example 4: Non-recursive cost right at the threshold \(n^p\)

Reusing the recurrence:

\[
T(n)=T(n/2)+T(n/4)+n^p,
\]

where \(p\) is the root of:

\[
(1/2)^p+(1/4)^p=1.
\]

We already know \(p=\log_2\varphi\). Now \(g(n)=\Theta(n^p)\), so the exponent of the non-recursive cost equals the characteristic root.

By the case \(d=p\):

\[
\boxed{
T(n)=\Theta(n^p\log n).
}
\]

This example demonstrates the role of the balance threshold. Changing only the non-recursive cost from a constant to \(n^p\) increases the result by a factor of \(\log n\).

## 10. Non-recursive cost with a logarithmic factor

Akra–Bazzi also handles forms such as:

\[
g(n)=\Theta(n^d\log^q n)
\]

for suitable values of \(q\) and under the required regularity assumptions.

The integral to evaluate is:

\[
I(n)=
\int_1^n
u^{d-p-1}\log^q u\,du.
\]

### If \(d>p\)

The positive power dominates the growth of the integral:

\[
I(n)=\Theta(n^{d-p}\log^q n)
\]

for standard cases of \(q\), so:

\[
T(n)=\Theta(n^d\log^q n).
\]

### If \(d<p\)

The integral converges to a constant as \(n\) grows, in standard fixed-\(q\) cases. Thus:

\[
T(n)=\Theta(n^p).
\]

### If \(d=p\)

We need to compute:

\[
I(n)=\int_1^n\frac{\log^q u}{u}\,du.
\]

Substituting \(v=\ln u\) gives:

\[
I(n)=\int_0^{\ln n}v^q\,dv.
\]

For \(q>-1\):

\[
I(n)=\Theta((\log n)^{q+1}).
\]

Therefore:

\[
\boxed{
T(n)=\Theta(n^p(\log n)^{q+1})
}
\]

in this case.

### Example

If:

\[
T(n)=T(n/3)+T(2n/3)+n\log n,
\]

we have \(p=1\), \(d=1\), \(q=1\). Hence:

\[
T(n)=\Theta(n(\log n)^2).
\]

This result can also be derived by summing level costs: deeper levels have total cost proportional to \(n\) times the logarithm of the remaining size.

## 11. Rounding discrepancies and subproblem size perturbations

In real algorithms, subproblem sizes are usually integers. For example:

\[
T(n)=T(\lfloor n/3\rfloor)+T(\lceil2n/3\rceil)+g(n).
\]

We can approximate:

\[
\lfloor n/3\rfloor=n/3+O(1),
\]

\[
\lceil2n/3\rceil=2n/3+O(1).
\]

Thus, the two subproblem sizes have the form:

\[
b_i n+h_i(n)
\]

with \(h_i(n)=O(1)\).

This is a much smaller perturbation than:

\[
O(n/\log^2 n),
\]

so it fits the perturbation form allowed in a standard version of Akra–Bazzi.

### Example with three unequal parts

An algorithm divides the input into parts of sizes:

\[
\lfloor n/2\rfloor,\quad
\lfloor n/3\rfloor,\quad
n-\lfloor n/2\rfloor-\lfloor n/3\rfloor.
\]

The third part is approximately \(n/6\), with the rounding difference bounded by a constant. The idealized recurrence is:

\[
T(n)=T(n/2)+T(n/3)+T(n/6)+g(n).
\]

Characteristic equation:

\[
(1/2)^p+(1/3)^p+(1/6)^p=1.
\]

After determining \(p\), apply the integral formula with \(g(n)\). Rounding does not change the asymptotic order when it satisfies the small-perturbation condition.

### Not every perturbation is allowed

If a subproblem size is:

\[
n/2+n^{0.9}
\]

then the perturbation \(n^{0.9}\) is smaller than \(n\), though not automatically seen to satisfy \(O(n/\log^2 n)\) without checking. We need to verify:

\[
\frac{n^{0.9}}{n/\log^2 n}
=
\frac{\log^2 n}{n^{0.1}}
\longrightarrow0.
\]

In this case, the perturbation is still asymptotically smaller than the \(n/\log^2 n\) threshold. However, if the perturbation is \(n/\log n\), the standard condition stated above is not guaranteed. One must not apply the theorem while ignoring the condition on \(h_i(n)\).

## 12. Meaning of the exponent \(p\) in the recursion tree

The equation:

\[
\sum_i a_i b_i^p=1
\]

can be understood as a weight-balancing rule.

Assign a problem of size \(m\) the weight \(m^p\). A call of size \(m\) creates subproblems of sizes approximately \(b_i m\). The total weight of the children is:

\[
\sum_i a_i(b_i m)^p
=
m^p\sum_i a_i b_i^p.
\]

Since \(p\) is chosen so that the inner sum equals \(1\), we have:

\[
\sum_i a_i(b_i m)^p=m^p.
\]

In other words, the total weight of the subproblems equals the weight of the parent problem in the idealized model.

This helps explain why \(n^p\) is the natural scale of the tree structure overall. If the non-recursive cost is smaller than \(n^p\), the branching structure dominates. If the non-recursive cost is of the same order, every level contributes significantly and adds a logarithm. If the cost is larger, work at the upper nodes dominates.

This is useful intuition for understanding the theorem, not a replacement for its formal assumptions.

## 13. Comparing Akra–Bazzi with the Master Theorem

| Feature | Basic Master | Akra–Bazzi |
|---|---|---|
| Typical form | \(T(n)=aT(n/b)+g(n)\) | \(T(n)=\sum_i a_iT(b_i n+h_i(n))+g(n)\) |
| Subproblem sizes | Same ratio \(1/b\) | Can have multiple ratios \(b_i\) |
| Characteristic exponent | \(\log_b a\) | Root \(p\) of \(\sum_i a_i b_i^p=1\) |
| Non-recursive cost | Compared against \(n^{\log_b a}\) | Uses integral \(\int g(u)/u^{p+1}\,du\) |
| Rounding deviations | Usually handled within standard form | Has explicit perturbation condition on \(h_i\) |
| When to use | Equal splits | Unequal splits or multiple ratios |

If a recurrence has the basic Master form, Master can be used for a quick solution. Akra–Bazzi also applies to many such recurrences, but there is no need to use a general tool when the problem already has a simple structure.

### Akra–Bazzi does not solve every recurrence

The theorem is not a universal tool for every recursive relation. Other methods must be considered when:

- The subproblem size is not a fixed ratio of \(n\).
- The coefficients or number of branches vary strongly with \(n\).
- Branches overlap in states and use memoization.
- The recurrence depends on multiple parameters that cannot be reduced to a single variable.
- The non-recursive cost does not satisfy the growth condition of the theorem version.
- There are dependencies between branches that make the independent sum model unsuitable.

In those cases, one can use a direct recursion tree, substitution and proof, multi-parameter recurrences, generating functions, or another specialized theorem.

## 14. Procedure for applying Akra–Bazzi

When encountering an unequal-split recurrence, proceed in order:

1. **Identify input size:** choose variable \(n\) or \(x\) representing problem scale.
2. **Count subproblem groups:** record coefficient \(a_i\) for each group.
3. **Identify size ratios:** record \(b_i\) and perturbations \(h_i(n)\) if any.
4. **Separate non-recursive cost:** determine \(g(n)\), including partitioning, copying, and combining.
5. **Check assumptions:** verify \(a_i>0\), \(0<b_i<1\), perturbations are small enough, and \(g\) is suitable.
6. **Set up characteristic equation:** \(\sum_i a_i b_i^p=1\).
7. **Find \(p\):** solve exactly or bracket the root using monotonicity.
8. **Set up the integral:** \(\int_1^n g(u)/u^{p+1}\,du\).
9. **Compute the order of the integral:** compare the exponent of \(g\) with \(p\), or integrate directly.
10. **Multiply by \(n^p\):** keep the \(1\) term in the formula and simplify.
11. **State the type of guarantee:** worst-case, average-case, or expected if subproblem sizes depend on data or randomness.

### Solution presentation template

For:

\[
T(n)=\sum_{i=1}^{k}a_iT(b_i n)+g(n),
\]

we write:

**Step 1.** Record the pairs \((a_i,b_i)\).

**Step 2.** Solve:

\[
\sum_{i=1}^{k}a_i b_i^p=1
\]

to find the unique root \(p\).

**Step 3.** Use the formula:

\[
T(n)=
\Theta\left(
n^p\left(
1+\int_1^n\frac{g(u)}{u^{p+1}}\,du
\right)
\right).
\]

**Step 4.** Evaluate the integral and conclude the asymptotic order.

This presentation lets the reader check the modeling part, the equation-solving part, and the integral-evaluation part separately.

## 15. Common mistakes

**Forcing all subproblems into the same ratio.** With sizes \(n/3\) and \(2n/3\), no single \(b\) represents both. Keep each ratio separate.

**Using the wrong equation for \(p\).** The equation is \(\sum_i a_i b_i^p=1\), not the sum of \(a_i/b_i^p\) or the sum of unpowered ratios.

**Forgetting the subproblem count coefficient.** If there are two subproblems of size \(n/3\), the corresponding term is \(2(1/3)^p\), not just \((1/3)^p\).

**Miscomparing \(d\) with \(p\).** For \(g(n)=\Theta(n^d)\), the exponent \(d\) must be compared with the root \(p\), not with the number of branches or a single ratio.

**Dropping the \(1\) term in the integral formula.** This term preserves the contribution of the recursive structure. In the \(d<p\) case, it determines the \(\Theta(n^p)\) result.

**Miscalculating the integral in the balanced case.** When \(d=p\), the integral is \(\int du/u=\Theta(\log n)\), not a constant.

**Applying the theorem when perturbations are too large.** Floors and ceilings usually produce \(O(1)\) deviations, whereas an \(n\)-dependent deviation must be checked against the theorem's condition.

**Omitting non-recursive cost.** Partitioning, copying, or merging can dominate running time. Everything must be included in \(g(n)\).

**Confusing total time with parallel time.** Akra–Bazzi in the form above models total work or sequential time. The critical path of parallel execution requires a different recurrence.

**Computing the root too precisely when unnecessary.** If you only need to know \(p<1\), you can prove it by evaluating the equation at \(p=1\). There is no need to compute many decimal digits.

## 16. Self-check exercises

### Exercise 1 — Two unequal ratios

Given:

\[
T(n)=T(n/3)+T(2n/3)+1.
\]

Find \(p\) and determine the running time.

**Hint:** Try \(p=1\), then compare \(g(n)=\Theta(1)\) with \(n^p\).

**Answer:** \(1/3+2/3=1\), so \(p=1\). Since \(d=0<p\), \(T(n)=\Theta(n)\).

### Exercise 2 — Linear cost in the example above

Given:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Find \(p\) and evaluate the integral.

**Answer:** \(p=1\), and:

\[
T(n)=\Theta\left(n\left(1+\int_1^n\frac1u\,du\right)\right)
=\Theta(n\log n).
\]

### Exercise 3 — Two subproblems \(n/2\) and \(n/4\)

Given:

\[
T(n)=T(n/2)+T(n/4)+1.
\]

Find \(p\) by setting \(y=2^{-p}\).

**Answer:** \(y+y^2=1\), so \(y=1/\varphi\). Therefore \(p=\log_2\varphi\). Since non-recursive cost is constant, \(T(n)=\Theta(n^{\log_2\varphi})\).

### Exercise 4 — Bounding the root

Given \(p\) satisfying:

\[
(1/2)^p+(1/3)^p=1.
\]

Prove \(0<p<1\) without numerical approximation.

**Answer:** At \(p=0\), the sum is \(2>1\). At \(p=1\), the sum is \(5/6<1\). Since the function is strictly decreasing, the root lies between \(0\) and \(1\).

### Exercise 5 — Quadratic non-recursive cost

Given:

\[
T(n)=T(n/2)+T(n/3)+n^2.
\]

Based on Exercise 4, determine the running time.

**Answer:** \(0<p<1<2=d\), so the non-recursive cost dominates and \(T(n)=\Theta(n^2)\).

### Exercise 6 — Cost right at the threshold

For the recurrence:

\[
T(n)=T(n/2)+T(n/4)+n^p,
\]

where \(p\) is the root of the characteristic equation, determine the running time.

**Answer:** \(d=p\), so \(T(n)=\Theta(n^p\log n)\).

### Exercise 7 — Two branches with the same ratio

A call creates two subproblems of size \(n/3\), one subproblem of size \(n/2\), and performs linear work. Write the equation determining \(p\).

**Answer:**

\[
2(1/3)^p+(1/2)^p=1.
\]

After finding \(p\), compare \(d=1\) with \(p\) to apply the formula.

### Exercise 8 — Checking rounding deviations

A recurrence has subproblem sizes \(\lfloor n/3\rfloor\) and \(\lceil2n/3\rceil\). What is the order of the deviations from the ideal ratios? Does it satisfy Akra–Bazzi's small-perturbation condition?

**Answer:** Each deviation is \(O(1)\), smaller than \(O(n/\log^2 n)\) for sufficiently large \(n\), so it satisfies the standard perturbation condition.

### Exercise 9 — Distinguishing Master and Akra–Bazzi

For:

\[
T(n)=3T(n/2)+n,
\]

which tool should be used? And for:

\[
T(n)=T(n/3)+T(2n/3)+n,
\]

which tool should be used?

**Answer:** The first recurrence has the same \(n/2\) ratio, so the basic Master Theorem is suitable. The second recurrence has two distinct ratios, so Akra–Bazzi is suitable.

### Exercise 10 — Cost with a logarithm

Given:

\[
T(n)=T(n/3)+T(2n/3)+n\log n.
\]

Determine \(p\) and the running time.

**Answer:** \(p=1\). Since \(g(n)=\Theta(n\log n)\) and the exponent is \(d=p=1\), the integral is \(\Theta((\log n)^2)\). Therefore:

\[
T(n)=\Theta(n(\log n)^2).
\]

## 17. Lesson completion criteria

You have mastered the Akra–Bazzi theorem when you can:

- Recognize recurrences with multiple subproblem size ratios.
- Write the form \(T(n)=\sum_i a_iT(b_i n+h_i(n))+g(n)\).
- Check conditions on coefficients, ratios, and size deviations.
- Set up the equation \(\sum_i a_i b_i^p=1\).
- Find the root \(p\) algebraically, by bracketing, or numerically.
- Apply the Akra–Bazzi integral formula.
- Analyze the three cases \(d<p\), \(d=p\), and \(d>p\).
- Handle non-recursive costs with logarithmic factors.
- Solve recurrences with unequal subproblem sizes.
- Explain why rounding usually does not change the asymptotic order.
- Distinguish the scope of Akra–Bazzi from the basic Master Theorem.
- Clearly state when a recursion tree or another method is needed.

Akra–Bazzi extends divide-and-conquer analysis by keeping each subproblem size ratio separate. The equation \(\sum_i a_i b_i^p=1\) determines the characteristic exponent of the branching structure; the integral of \(g(u)/u^{p+1}\) measures the contribution of non-recursive work. When the recurrence model and assumptions are properly verified, we can analyze even unequal-split algorithms that the basic Master Theorem cannot represent directly.
