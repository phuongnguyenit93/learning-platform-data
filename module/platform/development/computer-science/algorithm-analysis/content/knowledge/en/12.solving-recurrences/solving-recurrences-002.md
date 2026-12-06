# Change of variables to transform recurrences into tractable forms

A recurrence relation sometimes looks complicated simply because the problem size is expressed in an unsuitable variable. For example, if each call processes a problem of half the previous size, the number of consecutive divisions does not grow linearly with \(n\), but grows as \(\log n\). Setting a new variable equal to the logarithm of the size can turn division into subtracting one unit, thereby bringing the recurrence into a form that is easy to expand or to which familiar tools can be applied.

Change of variables is a technique that transforms how the size is represented in order to clarify the structure of the recurrence. We must consistently transform all recursive arguments, the non-recursive cost, the base conditions, and the domain. If you only replace \(n\) in one expression and forget the remaining components, the resulting solution can be wrong.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, recurrence relations connect recursive structure with time and memory. This lesson presents how to choose a logarithmic variable for recurrences that divide by a ratio or take a root, how to handle recurrences that decrease by a fixed step, how to normalize by an extra factor to solve linear recurrences, and how to check base conditions and rounding. The goal is to choose a change of variables based on the size transformation the algorithm performs.

## 1. General idea of change of variables

Suppose \(T(n)\) is the cost of an algorithm on an input of size \(n\). A recurrence has the general form:

\[
T(n)=F\big(T(g_1(n)),\ldots,T(g_k(n))\big)+h(n),
\]

where \(g_i(n)\) are the sizes of the subproblems, and \(h(n)\) is the cost of splitting data, combining results, or processing at the current node.

We choose a monotonic transformation function \(\phi\) and set:

\[
n=\phi(m),\qquad S(m)=T(\phi(m)).
\]

Then replace every occurrence of \(T(g_i(n))\) with an expression in terms of \(S\). Specifically, if:

\[
g_i(\phi(m))=\phi(q_i(m)),
\]

then:

\[
T(g_i(\phi(m)))=S(q_i(m)).
\]

At the same time, we must transform the non-recursive cost:

\[
h(n)=h(\phi(m)).
\]

The result is a new recurrence in \(m\). After solving \(S(m)\), we return to the original variable by substituting \(m=\phi^{-1}(n)\).

A useful change of variables usually has the following characteristics:

- Transforms division or root extraction into a simpler operation.
- Makes the subproblem size decrease according to an easy-to-count pattern.
- Preserves growth relationships when converting the solution back to the original variable.
- Allows the base conditions and domain of applicability to be clearly described.

## 2. Logarithmic change of variables for proportional-division recurrences

Consider the recurrence:

\[
T(n)=T(n/b)+c,\qquad b>1,
\]

where \(T(n)\) has a base value when the size is sufficiently small and \(c>0\) is a constant.

Each call divides the size by \(b\). After \(k\) times:

\[
\frac{n}{b^k}.
\]

The number of steps required for the size to decrease to a constant satisfies:

\[
\frac{n}{b^k}\le n_0
\quad\Longleftrightarrow\quad
k\ge\log_b(n/n_0).
\]

Therefore the number of levels is \(\Theta(\log n)\). We can turn this argument into an explicit change of variables.

Set:

\[
m=\log_b n,\qquad n=b^m,
\]

and:

\[
S(m)=T(b^m).
\]

Then:

\[
\begin{aligned}
S(m)
&=T(b^m)\\
&=T(b^m/b)+c\\
&=T(b^{m-1})+c\\
&=S(m-1)+c.
\end{aligned}
\]

The new recurrence decreases the index by one unit. Expanding:

\[
S(m)=S(m_0)+c(m-m_0)=\Theta(m).
\]

Substituting \(m=\log_b n\), we get:

\[
T(n)=\Theta(\log n).
\]

Change of variables does not alter the essence of the algorithm; it turns the number of consecutive divisions into the number of unit-decrement steps in the new variable.

## 3. Example: recurrence \(T(n)=T(n/2)+1\)

Suppose \(n\) is a power of 2 and:

\[
T(n)=
\begin{cases}
d,&n=1,\\
T(n/2)+1,&n>1.
\end{cases}
\]

Set \(n=2^m\), \(S(m)=T(2^m)\). The base condition \(n=1\) corresponds to \(m=0\), so:

\[
S(0)=d.
\]

For \(m>0\):

\[
S(m)=S(m-1)+1.
\]

Expanding:

\[
S(m)=d+m.
\]

Since \(m=\log_2 n\):

\[
T(n)=d+\log_2 n=\Theta(\log n).
\]

If we do not restrict \(n\) to be a power of 2, we can use \(\lfloor n/2\rfloor\) or \(\lceil n/2\rceil\). The number of divisions until reaching a constant is still \(\Theta(\log n)\), but we need to keep the rounding in the argument or prove by bounding between power-of-2 sizes.

## 4. Logarithmic change of variables when taking square roots of size

Another form is:

\[
T(n)=T(\sqrt n)+c.
\]

The size decreases by taking the square root. Using the variable \(n\) directly makes the sequence of arguments \(n,\sqrt n,n^{1/4},\ldots\) harder to count. Set:

\[
m=\log_2 n,\qquad S(m)=T(2^m).
\]

We have:

\[
\sqrt n=\sqrt{2^m}=2^{m/2}.
\]

Therefore:

\[
S(m)=S(m/2)+c.
\]

The number of times \(m\) is divided by 2 until reaching a constant is \(\Theta(\log m)\). It follows that:

\[
S(m)=\Theta(\log m).
\]

Substituting \(m=\log_2 n\):

\[
T(n)=\Theta(\log\log n).
\]

This is an important example: if each call takes the square root of the size, the number of recursion levels is typically the logarithm of the logarithm of the initial size.

## 5. When the non-recursive cost also depends on size

The change of variables must also be applied to \(h(n)\), not just to the arguments of the recursive call.

Consider:

\[
T(n)=T(n/2)+\log_2 n,
\]

with \(n=2^m\) and \(T(1)=d\). Set \(S(m)=T(2^m)\). Then:

\[
S(m)=S(m-1)+m,\qquad S(0)=d.
\]

Expanding:

\[
\begin{aligned}
S(m)
&=d+m+(m-1)+\cdots+1\\
&=d+\frac{m(m+1)}2\\
&=\Theta(m^2).
\end{aligned}
\]

Substituting back \(m=\log_2 n\):

\[
T(n)=\Theta((\log n)^2).
\]

If we forget to change \(\log n\) into \(m\), we might mistake the per-level cost for a constant and wrongly conclude \(\Theta(\log n)\). When changing variables, every component of the recurrence must be expressed in the new variable.

## 6. Square-root recurrence with cost linear in the logarithm

Consider:

\[
T(n)=T(\sqrt n)+\log_2 n.
\]

Set \(n=2^m\) and \(S(m)=T(2^m)\). We obtain:

\[
S(m)=S(m/2)+m.
\]

Expanding by size:

\[
S(m)=m+\frac m2+\frac m4+\cdots+O(1).
\]

This is a geometric progression whose sum is bounded by \(2m\), so:

\[
S(m)=\Theta(m).
\]

Therefore:

\[
T(n)=\Theta(\log n).
\]

Compare with the previous example:

- \(T(n)=T(n/2)+\log n\) produces the sum \(m+(m-1)+\cdots+1=\Theta(m^2)\).
- \(T(n)=T(\sqrt n)+\log n\) produces the sum \(m+m/2+m/4+\cdots=\Theta(m)\).

The difference comes from how the size in the logarithmic variable decreases: subtracting one unit or dividing by two.

## 7. General form for power-based reduction

If the subproblem size is \(n^\alpha\), with \(0<\alpha<1\), set:

\[
m=\log_b n,\qquad n=b^m,\qquad S(m)=T(b^m)
\]

Then:

\[
n^\alpha=(b^m)^\alpha=b^{\alpha m},
\]

so the recurrence transforms into:

\[
S(m)=S(\alpha m)+h(b^m)
\]

if there is only one subproblem and the non-recursive cost is \(h(n)\).

The number of iterations of the transformation \(m\mapsto\alpha m\) until reaching a constant is the solution to:

\[
\alpha^k m=O(1).
\]

Taking logarithms:

\[
k\log(1/\alpha)=\Theta(\log m).
\]

Since \(m=\Theta(\log n)\), the number of levels is:

\[
\Theta(\log\log n).
\]

If the cost per level is constant, the time solution is \(\Theta(\log\log n)\). If the cost per level varies, the costs after the change of variables must be summed.

## 8. Change of variables combined with normalizing a growth factor

Some recurrences after a change of variables still retain multiplicative coefficients on the recursive calls. We can further normalize by dividing the unknown function by a chosen function.

Consider:

\[
T(n)=2T(n/2)+n,\qquad T(1)=d,
\]

with \(n=2^m\). Set:

\[
S(m)=T(2^m).
\]

Then:

\[
S(m)=2S(m-1)+2^m.
\]

The factor of 2 in front of \(S(m-1)\) causes direct expansion to produce powers of 2. We normalize with:

\[
V(m)=\frac{S(m)}{2^m}.
\]

Dividing the recurrence by \(2^m\):

\[
\begin{aligned}
V(m)
&=\frac{2S(m-1)}{2^m}+1\\
&=\frac{S(m-1)}{2^{m-1}}+1\\
&=V(m-1)+1.
\end{aligned}
\]

Therefore \(V(m)=\Theta(m)\), so:

\[
S(m)=2^mV(m)=\Theta(m2^m).
\]

Since \(2^m=n\) and \(m=\log_2 n\):

\[
T(n)=\Theta(n\log n).
\]

This transformation has two distinct steps:

1. Substitute \(n=2^m\) so that halving becomes decrementing by one unit.
2. Divide by \(2^m\) to eliminate the multiplicative coefficient in the homogeneous recurrence part.

This is a common normalization when the recurrence has a multiplicative factor matching the growth rate of a base function.

## 9. Change of variables to handle a fixed step decrease

Not every recurrence divides the size proportionally. Consider:

\[
T(n)=T(n-c)+g(n),
\]

where \(c\) is a fixed positive integer.

If \(c=1\), the recurrence already decreases by one unit. If \(c>1\), we can separate the indices by residue classes modulo \(c\). For each \(r\in\{0,1,\ldots,c-1\}\), set:

\[
S_r(m)=T(cm+r).
\]

Then:

\[
\begin{aligned}
S_r(m)
&=T(cm+r)\\
&=T(cm+r-c)+g(cm+r)\\
&=S_r(m-1)+g(cm+r).
\end{aligned}
\]

We obtain \(c\) unit-decrement recurrences, each corresponding to a residue class. The base condition of each class must be taken from the smallest value in that class belonging to the valid domain.

For example:

\[
T(n)=T(n-3)+n,\qquad n>3.
\]

For a fixed residue class \(r\), set \(S_r(m)=T(3m+r)\). We have:

\[
S_r(m)=S_r(m-1)+(3m+r).
\]

Expanding the sum of linear terms gives:

\[
S_r(m)=\Theta(m^2).
\]

Since \(m=\Theta(n)\) when \(c=3\) is fixed, it follows that:

\[
T(n)=\Theta(n^2),
\]

provided the base conditions are finite and the base costs are non-negative and finite. Analyzing by each residue class ensures no sizes not divisible by 3 are missed.

## 10. Shifting the variable to simplify base conditions

Sometimes a recurrence starts from a threshold \(n_0\) instead of 0 or 1. We can shift the variable:

\[
m=n-n_0,\qquad S(m)=T(m+n_0).
\]

If:

\[
T(n)=T(n-1)+c,\qquad n>n_0,
\]

with \(T(n_0)=d\), then:

\[
S(m)=S(m-1)+c,\qquad S(0)=d.
\]

Then:

\[
S(m)=d+cm.
\]

Substituting \(m=n-n_0\), we get:

\[
T(n)=d+c(n-n_0)=\Theta(n)
\]

when \(c>0\). Shifting the variable helps place the starting point at 0 and clarifies the number of recursive steps.

If the recurrence decreases by a fixed step \(c>1\), one must combine variable shifting with residue class analysis as in the previous section. Variable shifting alone does not turn \(T(n-c)\) into \(S(m-1)\) if we still set \(m=n-n_0\) without adjusting the step.

## 11. Choosing a change of variables from the argument structure

The following table summarizes some common forms:

| Argument in the call | Suggested change of variables | New argument |
|---|---|---|
| \(n/b\), \(b>1\) | \(m=\log_b n\) | \(m-1\) |
| \(\sqrt n\) | \(m=\log n\) | \(m/2\) |
| \(n^\alpha\), \(0<\alpha<1\) | \(m=\log n\) | \(\alpha m\) |
| \(n-c\), \(c\) fixed | \(S_r(m)=T(cm+r)\) by residue class | \(m-1\) |
| \(n-n_0\) with fixed threshold | \(m=n-n_0\) | \(m-1\) |

These are suggestions, not mechanical rules. Choose the variable so that all child arguments are conveniently expressed and the non-recursive cost does not become more complicated.

## 12. Base conditions after changing variables

The base conditions must be transformed along with the function. If:

\[
T(n)=d\quad\text{when }n\le n_0
\]

and we set \(m=\log_b n\), then the new base domain is:

\[
m\le\log_b n_0.
\]

If \(n_0=1\), the base point corresponds to \(m=0\). If \(n_0>1\), the new threshold is not necessarily 0.

When using \(m=\log_b n\), \(m\) might not be an integer. If we only want to present a simple discrete recurrence, we can restrict beforehand to \(n=b^m\). For arbitrary integer sizes, we must keep floor/ceiling or use comparison bounds.

Do not arbitrarily replace the base condition of the old recurrence with a new value. The change of variables must preserve the mapping between the base states and the new states.

## 13. Handling floor, ceiling, and inconvenient sizes

In actual algorithms, halving often produces:

\[
\lfloor n/2\rfloor,\qquad \lceil n/2\rceil.
\]

If \(n\) is a power of 2, changing \(n=2^m\) gives an exact formula. For arbitrary \(n\), the two subproblem sizes are still approximately \(n/2\), and the number of levels is typically \(\Theta(\log n)\).

One way to argue is to choose \(k\) such that:

\[
2^k\le n<2^{k+1}.
\]

Then \(k=\lfloor\log_2 n\rfloor\). If the recurrence nearly halves the size each time, the depth lies in the range corresponding to \(k\) and \(k+1\), differing by a constant. Hence the logarithmic order is preserved.

However, not every recurrence with floor/ceiling can ignore rounding. If the branches behave differently depending on parity or remainder, separate cases must be examined. The change of variables must preserve the domain and structure of all calls.

## 14. When does change of variables not help?

Not every recurrence becomes simpler after a change of variables. For example:

\[
T(n)=T(n/2)+T(n/3)+n.
\]

Setting \(n=2^m\) turns the \(n/2\) branch into \(m-1\), but turns the \(n/3\) branch into:

\[
\log_2(n/3)=m-\log_2 3.
\]

The new recurrence has two different shifts and may be harder to solve than direct recursion-tree analysis. In this case, one should compare methods instead of forcing a change of variables.

Some signs that change of variables is not beneficial:

- The branches use multiple incompatible size transformations.
- The cost \(h(n)\) becomes more complicated after changing variables.
- The new base conditions are hard to describe or create many case classes.
- The change of variables is not monotonic or lacks a clear inverse mapping on the domain of interest.
- The original recurrence is already in a form with a direct solving tool, such as the Master theorem with satisfied conditions.

The goal is not always to invent a new variable, but to choose a representation that makes the analysis shorter and more reliable.

## 15. Comparing results before and after changing variables

After solving the new recurrence, we must return to the original variable. Some common asymptotic conversions:

| Result in \(m\) | Relation \(m=\log_b n\) | Result in \(n\) |
|---|---|---|
| \(\Theta(m)\) | \(m=\Theta(\log n)\) | \(\Theta(\log n)\) |
| \(\Theta(\log m)\) | \(m=\Theta(\log n)\) | \(\Theta(\log\log n)\) |
| \(\Theta(m^2)\) | \(m=\Theta(\log n)\) | \(\Theta((\log n)^2)\) |
| \(\Theta(m\log m)\) | \(m=\Theta(\log n)\) | \(\Theta(\log n\log\log n)\) |
| \(\Theta(2^m)\) | \(2^m=n\) | \(\Theta(n)\) |
| \(\Theta(m2^m)\) | \(2^m=n\) | \(\Theta(n\log n)\) |

Since the base of the logarithm only changes a constant factor:

\[
\log_b n=\frac{\ln n}{\ln b}=\Theta(\log n),
\]

in \(\Theta\) notation, a convenient logarithmic base can be used. But when transforming an exact formula or a base condition, the base must be kept consistent.

## 16. Procedure for solving recurrences by change of variables

The following procedure can be used:

1. **Write the complete recurrence.** Record the function to analyze, the domain of \(n\), base conditions, and non-recursive cost.
2. **Observe the size transformation.** Determine whether the argument decreases proportionally, takes a root, decreases by a fixed step, or has another form.
3. **Choose the new variable.** Use a logarithm to turn proportional division into subtraction; use shifting or residue class separation for a fixed step decrease.
4. **Define the new function.** For example \(S(m)=T(b^m)\), rather than just writing \(n=b^m\) and substituting loosely.
5. **Transform all components.** Replace all recursive arguments, the cost \(h(n)\), the domain, and the base conditions.
6. **Solve the new recurrence.** Use expansion, sums, a recursion tree, or a suitable theorem.
7. **Normalize if needed.** If a difficult multiplicative coefficient remains, try dividing by the solution of the homogeneous part or a suitable growth function.
8. **Return to variable \(n\).** Substitute \(m=\phi^{-1}(n)\) and simplify the asymptotic notation.
9. **Check assumptions.** Review floor/ceiling, integrality, monotonicity, stopping threshold, and residue classes.
10. **Cross-check with the algorithm.** Ensure the solution accurately describes the number of calls, cost at each node, and stack memory.

## 17. Synthesis example: comparing three recurrences

Suppose \(n=2^m\), base costs are constant, and cost functions are non-negative.

**Case A**

\[
T_A(n)=T_A(n/2)+1.
\]

Set \(S_A(m)=T_A(2^m)\):

\[
S_A(m)=S_A(m-1)+1=\Theta(m).
\]

Therefore:

\[
T_A(n)=\Theta(\log n).
\]

**Case B**

\[
T_B(n)=T_B(\sqrt n)+1.
\]

Set \(S_B(m)=T_B(2^m)\):

\[
S_B(m)=S_B(m/2)+1=\Theta(\log m).
\]

Therefore:

\[
T_B(n)=\Theta(\log\log n).
\]

**Case C**

\[
T_C(n)=2T_C(n/2)+n.
\]

Set \(S_C(m)=T_C(2^m)\):

\[
S_C(m)=2S_C(m-1)+2^m.
\]

Normalize \(V_C(m)=S_C(m)/2^m\):

\[
V_C(m)=V_C(m-1)+1=\Theta(m).
\]

Therefore:

\[
T_C(n)=\Theta(n\log n).
\]

The three examples can be seen immediately after choosing the right variable: halving gives a logarithmic number of levels, taking square roots gives a doubly logarithmic number of levels, while two halving branches with linear cost at each level give \(n\log n\).

## 18. Common mistakes

- **Only substituting \(n\) without defining a new function.** Clearly write \(S(m)=T(\phi(m))\) to avoid confusing variables.
- **Forgetting to transform the non-recursive cost.** \(\log n\) becomes \(m\) when \(m=\log n\), no longer a constant.
- **Transforming the recursive argument incorrectly.** If \(n=b^m\), then \(n/b=b^{m-1}\), while \(\sqrt n=b^{m/2}\).
- **Forgetting to transform base conditions.** The base domain in \(n\) must be mapped to the base domain in \(m\).
- **Confusing \(\log n\) with \(\log\log n\).** A recurrence reducing \(n\) proportionally produces \(\Theta(\log n)\) levels; a recurrence reducing \(\log n\) proportionally can produce \(\Theta(\log\log n)\) levels.
- **Ignoring the number of leaves.** A recurrence with multiple branches can have a large total base-case cost even if each leaf only takes constant time.
- **Using a logarithmic change of variables for every recurrence.** If the branches transform sizes incompatibly, the new recurrence may be harder.
- **Ignoring floor and ceiling.** Integer input sizes are not necessarily divisible by the base.
- **Not returning to the original variable.** A result of \(\Theta(m^2)\) only completes the solution after substituting \(m=\log n\).
- **Treating change of variables as proof of the cost model.** The transformation solves an already formulated recurrence; it does not replace proving that the recurrence accurately reflects the algorithm.

## 19. Self-check

**Question 1.** For \(T(n)=T(n/2)+1\), which variable should be chosen so that halving becomes subtracting one unit?

**Answer:** Set \(m=\log_2 n\) and \(S(m)=T(2^m)\). Then \(S(m)=S(m-1)+1\).

**Question 2.** If \(T(n)=T(\sqrt n)+1\), what is the asymptotic result?

**Answer:** Set \(m=\log n\), giving \(S(m)=S(m/2)+1\), which has solution \(\Theta(\log m)\). Hence \(T(n)=\Theta(\log\log n)\).

**Question 3.** In the recurrence \(T(n)=T(n/2)+\log n\), what does the non-recursive cost become when setting \(m=\log_2 n\)?

**Answer:** It becomes \(m\), so \(S(m)=S(m-1)+m\) and the solution is \(\Theta(m^2)=\Theta((\log n)^2)\).

**Question 4.** Why does \(T(n)=2T(n/2)+n\) need an additional normalization step after substituting \(n=2^m\)?

**Answer:** The new recurrence \(S(m)=2S(m-1)+2^m\) still has a multiplicative factor of 2. Setting \(V(m)=S(m)/2^m\) turns it into \(V(m)=V(m-1)+1\).

**Question 5.** For \(T(n)=T(n-3)+n\), why is it necessary to examine residue classes modulo 3?

**Answer:** Each call preserves the remainder of \(n\) when divided by 3. Separating \(S_r(m)=T(3m+r)\) turns each class into a unit-decrement recurrence and misses no indices.

**Question 6.** If the result after changing variables is \(S(m)=\Theta(m\log m)\) and \(m=\log n\), what is the solution in \(n\)?

**Answer:** \(T(n)=\Theta(\log n\log\log n)\).

---

Change of variables helps put the size transformation in a recurrence into an easier-to-count form. Choose the variable from the argument structure, define the new function clearly, transform both the cost and the base conditions, solve the recurrence in the new variable, and then return to \(n\). For proportional divisions, logarithms typically turn division into subtraction; for root extraction, they turn it into proportional shrinking; for fixed-step decreases, variable shifting or separating residue classes helps normalize the index. Every transformation must be checked against the exact input domain and cost model of the algorithm.
