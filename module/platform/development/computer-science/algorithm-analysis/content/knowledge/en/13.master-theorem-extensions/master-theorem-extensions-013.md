# Selecting an appropriate solving method rather than forcing every recurrence into one formula

A recurrence relation describes a quantity in terms of smaller cases or earlier states. In algorithm analysis, recurrences often appear when an algorithm splits a problem into subproblems, makes recursive calls, processes one element per step, or builds results from previously computed states. Solving a recurrence allows us to turn an algorithm description into time and memory bounds in terms of input size.

No single theorem solves every form of recurrence. The Master Theorem is very useful for a family of equal-split recurrences, yet it does not apply directly to all subproblem sizes. Recursion trees reveal total cost level by level; the substitution method proves a guess by induction; Akra–Bazzi handles multiple branches with different shrinking ratios; characteristic equations suit linear recurrences with constant coefficients. For recurrences involving differences between consecutive states, telescoping summation or algebraic transformation is sometimes the more natural choice.

Therefore, the essential skill is not just memorizing formulas. We must recognize the recurrence structure, check the assumptions of each method, choose an appropriate tool, and verify the result with an independent argument. A good solution should clearly state initial conditions, the domain of definition, the cost at each step, and why the chosen method applies.

This lesson belongs to the **Computer Science Algorithm Analysis** course, focusing on the correctness, time, and memory of algorithms. The content will build a method-selection workflow, explain commonly used tools, compare scopes of applicability, and present examples ranging from divide-and-conquer to linear recurrences.

After this lesson, you will be able to:

- Read a recurrence and identify subproblem structure, non-recursive cost, and stopping conditions.
- Distinguish equal-split recurrences, multi-ratio recurrences, linear recurrences, and cumulative-sum recurrences.
- Check assumptions before applying the Master Theorem.
- Use recursion trees to compute level-by-level costs and leaf cost.
- Use the substitution method to prove upper or lower bounds by induction.
- Recognize when the Akra–Bazzi theorem fits branches of different sizes.
- Solve linear recurrences using characteristic equations.
- Use summation, change of variables, or transformations to simplify recurrences.
- Handle rounding, initial conditions, and input sizes that are not powers of the division factor.
- Cross-check results by substituting back into the recurrence or using a second method.
- Clearly state assumptions and the scope of an asymptotic conclusion.

## 1. What is the recurrence describing?

A recurrence typically has the form:

\[
T(n)=\text{cost at size }n+\text{cost of smaller states}.
\]

Here \(T(n)\) may be running time, auxiliary memory, operation count, or another quantity. Before solving, one must clearly identify what quantity is being modeled.

### Divide-and-conquer example

An algorithm splits a problem of size \(n\) into two subproblems of size near \(n/2\), solves them recursively, and combines the results with linear cost:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d.
\]

The two parts have distinct meanings:

- \(2T(n/2)\): total cost of the two recursive calls.
- \(cn\): cost of splitting data, combining results, or processing outside the calls.

If \(cn\) is omitted, we may underestimate the algorithm. If \(cn\) is counted twice, we may overestimate it.

### Element-by-element processing example

An algorithm that processes one element and then calls itself on the remainder may have:

\[
T(n)=T(n-1)+cn,\qquad T(0)=d.
\]

This is not a fixed-ratio shrinking recurrence. The number of recursion levels is linear in \(n\), and the cost per level varies with the remaining size.

### Linear recurrence example

The Fibonacci sequence satisfies:

\[
F(n)=F(n-1)+F(n-2),\qquad F(0)=0,\quad F(1)=1.
\]

This is a linear recurrence in previous terms. It differs from the time recurrence of a naive recursive Fibonacci algorithm, which may satisfy a recurrence for call count or time with constant cost per node.

The same recurrence expression can describe different quantities. Clearly specify what \(T(n)\) represents before calculating.

## 2. Method selection workflow

We can start with a series of questions. The goal is to recognize the mathematical structure before picking a theorem.

### Step 1: identify domain and initial conditions

State clearly:

- Is \(n\) a positive integer, non-negative integer, or real variable?
- Does the recurrence stop at \(n\le n_0\) or at a set of base states?
- Are base values bounded by constants or growing with another parameter?
- Are \(\lfloor n/b\rfloor\), \(\lceil n/b\rceil\), or unequal sizes used?

Initial conditions are part of the problem. A recurrence cannot be fully solved from the formula for large sizes alone.

### Step 2: count branches and branch sizes

For example:

\[
T(n)=aT(n/b)+f(n)
\]

has \(a\) branches of the same size \(n/b\).

Whereas:

\[
T(n)=T(n/2)+T(n/3)+f(n)
\]

has two branches with different shrinking ratios.

And:

\[
T(n)=T(n-1)+f(n)
\]

has only one branch, while size decreases by constant subtraction.

### Step 3: identify non-recursive cost

Let \(f(n)\) be the cost outside the smaller calls. It can be:

- Constant: \(\Theta(1)\).
- Linear: \(\Theta(n)\).
- Linearithmic: \(\Theta(n\log n)\).
- Polynomial: \(\Theta(n^k)\).
- Cost varying by branch or by state.

If there are multiple branches with different costs, write the sum of their costs instead of merging them arbitrarily.

### Step 4: choose a tool

| Recurrence form or clue | Tool to consider | Reason |
|---|---|---|
| \(T(n)=aT(n/b)+f(n)\), constant \(a,b\) | Master Theorem | Branches share the same ratio and count |
| Multiple branches \(T(b_i n)\) with distinct \(b_i\) | Akra–Bazzi or recursion tree | Non-uniform branch sizes |
| Want to see total cost level by level | Recursion tree | Separates node count, per-node cost, and number of levels |
| Have a guess for \(\Theta\), need a proof | Substitution method | Induction on size |
| \(T(n)\) depends on \(T(n-1),\ldots,T(n-k)\) with constant coefficients | Characteristic equation | Linear structure |
| \(T(n)=T(n-1)+f(n)\) | Accumulation or summation | Eliminates recurrence via expansion |
| Recurrence has remainders, irregular conditions, or unusual forms | Transformation, substitution, tree, or bounding comparison | Needs reduction to an understood structure |

This table is a guide for choosing a tool, not an automatic rule. A recurrence may be solvable by multiple methods; pick the one that makes the assumptions and calculations clearest.

## 3. Master Theorem: use on the right recurrence family

The classical Master Theorem considers the recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

where \(a\ge1\), \(b>1\) are constants, \(f(n)\) is non-negative on a sufficiently large domain, and base conditions are appropriate. Set:

\[
p=\log_b a.
\]

The quantity \(n^p\) is the total leaf scale at the final level if each node creates \(a\) child nodes of size \(n/b\).

A common version has three cases.

### Case 1: smaller non-recursive cost

If there exists \(\varepsilon>0\) such that:

\[
f(n)=O(n^{p-\varepsilon}),
\]

then:

\[
\boxed{T(n)=\Theta(n^p).}
\]

Work at the leaves dominates total cost.

### Case 2: balanced cost

If:

\[
f(n)=\Theta(n^p\log^k n)
\]

with \(k\ge0\), then:

\[
\boxed{T(n)=\Theta(n^p\log^{k+1}n).}
\]

Each level has cost of the same order, and there are \(\Theta(\log n)\) levels.

### Case 3: larger non-recursive cost

If there exists \(\varepsilon>0\) such that:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

and the regularity condition holds, such as there existing \(c<1\) such that for sufficiently large \(n\):

\[
a f(n/b)\le c f(n),
\]

then:

\[
\boxed{T(n)=\Theta(f(n)).}
\]

The regularity condition prevents costs at sublevels from growing too strongly compared to the cost at the current level. This condition must not be omitted when using Case 3 of the classical version.

### Example: \(T(n)=2T(n/2)+n\)

We have \(a=2\), \(b=2\), so:

\[
p=\log_2 2=1.
\]

And \(f(n)=n=\Theta(n^p)\), belonging to Case 2 with \(k=0\). Therefore:

\[
T(n)=\Theta(n\log n).
\]

### Example: \(T(n)=3T(n/2)+n\)

Here:

\[
p=\log_2 3\approx1.585.
\]

The cost \(f(n)=n\) is polynomially smaller than \(n^p\): we can choose \(\varepsilon=p-1>0\). Case 1 gives:

\[
T(n)=\Theta(n^{\log_2 3}).
\]

### When Master does not apply directly

Do not apply the formula above if:

- The number of branches is not fixed.
- Branch sizes are not all \(n/b\).
- Coefficients or shrinking ratios depend strongly on \(n\).
- The recurrence has the form \(T(n)=T(n-1)+f(n)\).
- Costs or base conditions fail to satisfy the required assumptions.
- The function \(f(n)\) oscillates strongly so that it cannot be placed in one of the stated cases.

Some extensions of the Master Theorem handle variants, but the exact version and conditions must be stated. If assumptions are not yet verified, switch to a recursion tree, substitution method, or Akra–Bazzi.

## 4. Recursion tree: seeing total cost by level

A recursion tree turns a recurrence into a tree of calls. Each node represents a call, and the node's weight is its cost outside the subcalls.

For:

\[
T(n)=aT(n/b)+f(n),
\]

at level \(i\):

- The number of nodes is \(a^i\).
- The size of each subproblem is \(n/b^i\).
- The non-recursive cost of each node is \(f(n/b^i)\).
- The total cost of level \(i\) is \(a^i f(n/b^i)\).

If sizes shrink down to a constant, the tree height is \(\Theta(\log_b n)\). Leaf cost must be added separately or included in the last level sum.

Hence, a common summation form is:

\[
T(n)=
\sum_{i=0}^{\lfloor\log_b n\rfloor}
a^i f(n/b^i)
+\text{leaf cost},
\]

with appropriate adjustments for the final levels and base conditions.

### Example: \(T(n)=2T(n/2)+n\)

At level \(i\):

- There are \(2^i\) nodes.
- Each node processes data of size \(n/2^i\).
- Cost per node is \(n/2^i\).

Therefore, total level cost:

\[
2^i\cdot\frac{n}{2^i}=n.
\]

There are \(\log_2 n\) levels before the leaves, each costing \(\Theta(n)\). The number of leaves is \(n\), each costing \(\Theta(1)\), so total leaf cost is \(\Theta(n)\).

It follows that:

\[
T(n)=\Theta(n\log n).
\]

### When recursion trees are especially useful

A recursion tree is useful when:

- Checking intuition before applying Master.
- Costs differ across levels.
- Branch sizes are unequal yet can still be summed.
- Identifying which level dominates.
- Inspecting leaf cost, combining cost, and depth separately.

### Do not stop at the drawing

A nicely drawn tree is not yet a proof. Write out the number of nodes per level, per-node cost, level total, and number of levels. If the tree is unbalanced, do not mechanically use the node-count formula \(a^i\).

## 5. Substitution method: guess and prove

The *substitution method* consists of two parts:

1. Guess the asymptotic form from the recurrence structure or another exploratory method.
2. Prove the guess by induction, substituting the inductive hypothesis into the recurrence.

This method is very flexible, though it is only valid when the inductive step is presented completely.

### Example: proving an upper bound for \(T(n)=2T(n/2)+n\)

We guess:

\[
T(n)=O(n\log n).
\]

Assume for all sizes smaller than \(n\), we have:

\[
T(n/2)\le c(n/2)\log_2(n/2)
\]

for a constant \(c>0\). Substituting into the recurrence:

\[
\begin{aligned}
T(n)
&\le 2c\frac n2\log_2(n/2)+n\\
&=cn(\log_2 n-1)+n\\
&=cn\log_2 n-(c-1)n.
\end{aligned}
\]

If \(c\ge1\), we have:

\[
T(n)\le cn\log_2 n.
\]

Choosing \(c\) large enough to cover the base cases gives the upper bound \(O(n\log n)\).

To conclude \(\Theta(n\log n)\), we also need the lower bound \(\Omega(n\log n)\). It can be proved similarly with a lower inequality or by using a recursion tree.

### Why is a stronger guess sometimes needed?

A guess that is too weak may not be enough to close the inductive step. For instance, if trying to prove \(T(n)\le cn^2\), substitution may produce an extra linear term that cannot be absorbed with the chosen constant in certain recurrences.

We can try a stronger hypothesis, such as:

\[
T(n)\le cn^2-dn
\]

with \(d>0\), then choose suitable \(c,d\). Adding a correction term does not change the asymptotic order, yet can close the inductive inequality.

### Upper and lower bounds must be separate

To prove \(\Theta(g(n))\), both are needed:

\[
T(n)=O(g(n))
\]

and:

\[
T(n)=\Omega(g(n)).
\]

An induction proving only one direction is insufficient to conclude \(\Theta\). Clearly state the inductive hypothesis, size domain, constants, and base conditions for each bound.

## 6. Akra–Bazzi: multiple branches with different ratios

The Akra–Bazzi theorem extends the analysis of many divide-and-conquer recurrences with non-uniform subproblem sizes.

A commonly used form is:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x),
\]

where:

- \(a_i>0\) is the weight or multiplicity of the \(i\)-th branch.
- \(0<b_i<1\) is the shrinking ratio of the branch.
- \(h_i(x)\) is a small deviation from \(b_i x\), typically needing a sufficiently small growth condition such as \(h_i(x)=O(x/\log^2x)\) in a standard version.
- \(g(x)\) is the non-recursive cost, non-negative and satisfying the regularity conditions of the theorem.

Find real number \(p\) satisfying:

\[
\boxed{\sum_{i=1}^{k}a_i b_i^p=1.}
\]

Under appropriate assumptions, the asymptotic solution has the form:

\[
\boxed{
T(x)=\Theta\left(
x^p\left(1+\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)
\right).
}
\]

One must check the conditions of the Akra–Bazzi version being used; the formula does not automatically apply to every multi-branch recurrence.

### Example: \(T(n)=T(n/2)+T(n/3)+n\)

We have \(a_1=a_2=1\), \(b_1=1/2\), \(b_2=1/3\). The number \(p\) satisfies:

\[
2^{-p}+3^{-p}=1.
\]

The root is a positive constant, approximately \(p\approx0.788\). Since \(g(u)=u\), the integral has the form:

\[
\int_1^n\frac{u}{u^{p+1}}\,du
=
\int_1^n u^{-p}\,du
=
\Theta(n^{1-p})
\]

because \(0<p<1\). Substituting into the formula:

\[
T(n)=\Theta(n^p(1+n^{1-p}))
=\Theta(n).
\]

The linear-cost term dominates.

### Example: same structure with constant external cost

Consider:

\[
T(n)=T(n/2)+T(n/3)+1.
\]

Still \(p\) satisfies \(2^{-p}+3^{-p}=1\). Now:

\[
\int_1^n\frac{1}{u^{p+1}}\,du=\Theta(1)
\]

since \(p>0\). Hence:

\[
T(n)=\Theta(n^p).
\]

In this example, total leaves and branching structure dominate.

### When should you choose Akra–Bazzi?

Consider this method when:

- There is a fixed number of branches.
- Branch sizes are distinct ratios of \(n\).
- Deviations from rounding or additive constants can be modeled.
- Non-recursive cost is sufficiently regular.
- The Master Theorem does not fit because branches do not share the same size.

If deviations or the cost function violate the assumptions, a recursion tree or the substitution method may be a safer choice.

## 7. Linear recurrences and characteristic equations

A linear recurrence with constant coefficients has the form:

\[
T(n)=c_1T(n-1)+c_2T(n-2)+\cdots+c_kT(n-k)+g(n),
\]

where \(c_i\) are constants. If \(g(n)=0\), the recurrence is homogeneous.

For a homogeneous recurrence, test a solution of the form:

\[
T(n)=r^n.
\]

Substituting into the recurrence and dividing by \(r^{n-k}\) (for \(r\ne0\)) yields the characteristic equation. The roots of this equation determine the general solution form.

### Fibonacci example

Consider:

\[
F(n)=F(n-1)+F(n-2).
\]

Setting \(F(n)=r^n\) gives:

\[
r^2=r+1.
\]

Characteristic equation:

\[
r^2-r-1=0.
\]

Two roots:

\[
\phi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

General solution:

\[
F(n)=A\phi^n+B\psi^n.
\]

Since \(|\psi|<1<\phi\), with standard Fibonacci initial conditions, the \(\phi^n\) term dominates:

\[
F(n)=\Theta(\phi^n).
\]

### Repeated roots

If the characteristic equation has a root \(r\) of multiplicity \(m\), the corresponding solution terms have the forms:

\[
r^n,\;nr^n,\;n^2r^n,\;\ldots,\;n^{m-1}r^n.
\]

If there are multiple distinct roots, the general solution is a linear combination of the corresponding components. When complex roots occur, conjugate pairs produce oscillatory real expressions, yet magnitude is still governed by the modulus of the root.

### Non-homogeneous recurrences

When \(g(n)\ne0\), the general solution consists of:

- The solution to the homogeneous recurrence.
- A particular solution matching \(g(n)\).

A particular solution can be found by guessing the form, undetermined coefficients, or generating functions. If \(g(n)\) has a special form, check whether the guessed form overlaps with the homogeneous solution; if it overlaps, multiply by a power of \(n\).

### When to use characteristic equations?

This method fits when the recurrence is linear in previous terms with finitely many steps back and constant coefficients. It is not a direct tool for divide-and-conquer recurrences like \(T(n)=2T(n/2)+n\).

## 8. Cumulative recurrences and direct expansion

A recurrence with only one previous state is sometimes solved fastest by expansion.

### Form \(T(n)=T(n-1)+f(n)\)

Expanding:

\[
\begin{aligned}
T(n)
&=T(n-1)+f(n)\\
&=T(n-2)+f(n-1)+f(n)\\
&=\cdots\\
&=T(0)+\sum_{i=1}^{n}f(i).
\end{aligned}
\]

The problem becomes estimating a sum.

### Example: \(T(n)=T(n-1)+n\)

We have:

\[
T(n)=T(0)+\sum_{i=1}^{n}i
=T(0)+\frac{n(n+1)}2.
\]

Therefore:

\[
T(n)=\Theta(n^2).
\]

### Example: \(T(n)=T(n-1)+1/n\)

Expanding into a harmonic sum:

\[
T(n)=T(0)+\sum_{i=1}^{n}\frac1i
=\Theta(\log n).
\]

### Recurrence with a multiplicative coefficient

For:

\[
T(n)=cT(n-1)+f(n),
\]

expansion gives:

\[
T(n)=c^nT(0)+\sum_{i=1}^{n}c^{n-i}f(i).
\]

This summation form shows the effect of initial conditions and per-step costs. Depending on \(c\) and \(f(i)\), one can use geometric sums, comparison, or substitution to find the asymptotic order.

## 9. Transforming a recurrence before solving

Some recurrences do not match a theorem right away, yet can be transformed to become simple.

### Variable change on size

If size shrinks by repeated division or roots, setting \(m=\log_b n\) sometimes turns a recurrence in \(n\) into a recurrence in \(m\).

Example:

\[
T(n)=T(\sqrt n)+1.
\]

Set \(m=\log_2 n\). Then \(\log_2\sqrt n=m/2\), so the recurrence becomes:

\[
U(m)=U(m/2)+1,
\]

with \(U(m)=T(2^m)\). The depth is \(\Theta(\log m)\), so:

\[
T(n)=\Theta(\log\log n).
\]

Domain and stopping conditions must be checked after the variable change.

### Eliminating a term

If the recurrence contains \(T(n)-T(n-1)\), taking differences can simplify it:

\[
T(n)-T(n-1)=f(n).
\]

Then one only needs to sum \(f(n)\).

### Bounding with simpler recurrences

If an exact solution cannot be found, one may find functions \(L(n)\), \(U(n)\) such that:

\[
L(n)\le T(n)\le U(n)
\]

and solve two simpler recurrences to deduce bounds. One must prove that the comparison relation is preserved through recursion; do not substitute individual components without checking monotonicity or signs.

## 10. Rounding and non-power sizes

In source code, problem sizes are usually split using integer division:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+cn.
\]

This is not completely identical to \(2T(n/2)+cn\), yet the two branches remain nearly equal.

Under ordinary base conditions and regularity, rounding down or up usually does not change the asymptotic order of an equal-split recurrence. Nevertheless, one should explain why constant differences do not alter the result.

### Things to check

- Every branch has size smaller than \(n\) for sufficiently large \(n\).
- Sizes shrink fast enough for the recurrence to terminate.
- Base cases cover all small sizes.
- Remainders from integer division do not produce an unusually large branch.
- Per-level cost can still be bounded by the asymptotic function used.

If a recurrence has unequal subproblem sizes, consider a recursion tree or Akra–Bazzi rather than replacing all sizes with \(n/b\) yourself.

## 11. Expected-time recurrences in randomized algorithms

Randomized algorithms can lead to recurrences for expected time. In that case, expectations must be taken properly over the random variables of the algorithm.

For example, an algorithm randomly chooses a partition position. Let \(T(n)\) be the expected time. If all partition positions are equally likely and partitioning costs \(cn\), we have the form:

\[
T(n)=cn+\frac1n\sum_{k=0}^{n-1}
\left(T(k)+T(n-1-k)\right).
\]

By symmetry:

\[
T(n)=cn+\frac2n\sum_{k=0}^{n-1}T(k)
\]

with index adjustments according to base conditions.

One cannot pick an average subproblem size and write \(2T(n/2)\) without proving that this substitution preserves expectation. The function \(T\) can be nonlinear in size, so in general:

\[
\mathbb{E}[T(K)]\ne T(\mathbb{E}[K]).
\]

### Adaptive adversary

If inputs are chosen based on observed random decisions, the expected recurrence may depend on state or history. In that case, conditional expectation given history must be used before choosing the next request.

State clearly:

- Whether randomness comes from the algorithm or the input.
- Which variable the expectation is taken over.
- Whether the input is fixed before random coins are flipped.
- What state determines the distribution of subsequent branches.

## 12. Comparing tools through examples

The following recurrences have different forms and require different tools.

| Recurrence | Natural method | Result |
|---|---|---|
| \(T(n)=2T(n/2)+n\) | Master or recursion tree | \(\Theta(n\log n)\) |
| \(T(n)=3T(n/2)+n\) | Master | \(\Theta(n^{\log_2 3})\) |
| \(T(n)=T(n/2)+T(n/3)+n\) | Akra–Bazzi or tree | \(\Theta(n)\) |
| \(T(n)=T(n-1)+n\) | Expansion into sum | \(\Theta(n^2)\) |
| \(T(n)=T(n-1)+1/n\) | Harmonic sum | \(\Theta(\log n)\) |
| \(F(n)=F(n-1)+F(n-2)\) | Characteristic equation | \(\Theta(\phi^n)\) |
| \(T(n)=T(\sqrt n)+1\) | Logarithmic change of variable | \(\Theta(\log\log n)\) |

A recurrence may have multiple valid solutions. The table lists natural methods, not claiming they are the only paths.

## 13. End-to-end method selection example

Suppose an algorithm splits data into two unequal parts of sizes approximately \(n/2\) and \(n/3\), processes both, and scans the entire input with linear cost. The recurrence is:

\[
T(n)=T(n/2)+T(n/3)+cn.
\]

### Identify structure

There are two branches, but their shrinking ratios differ. Thus, the recurrence does not directly fit the \(aT(n/b)+f(n)\) form of the classical Master Theorem.

### Choose tool

We can use a recursion tree to inspect total data size at each level, or use Akra–Bazzi if the branch and cost assumptions hold.

### Use Akra–Bazzi

Find \(p\) from:

\[
(1/2)^p+(1/3)^p=1.
\]

Since \(0<p<1\), the integral for \(g(u)=cu\) has order:

\[
\int_1^n\frac{cu}{u^{p+1}}\,du
=\Theta(n^{1-p}).
\]

Hence:

\[
T(n)=\Theta(n^p(1+n^{1-p}))=\Theta(n).
\]

### Check intuition

At each call, the sizes of the two branches add up to about:

\[
n/2+n/3=5n/6.
\]

Total size at a level shrinks by a ratio less than 1. Total scanning cost across levels is therefore bounded by a geometric series with sum \(\Theta(n)\), matching the result.

This example illustrates the benefit of identifying branch ratios before choosing a theorem.

## 14. Separating time, memory, and call counts

A recurrence is often written for time, yet one should not assume it simultaneously describes memory.

### Time

If subproblems are processed sequentially, branch times are added. If they run in parallel, separate work and span models are needed instead of adding times sequentially.

### Stack memory

For sequential recursion, stack memory usually depends on recursion depth and live local data at each level. For instance, depth \(\Theta(\log n)\) with \(O(1)\) per stack frame gives \(O(\log n)\) stack memory.

### Data memory

If each call allocates an array proportional to the subproblem size and keeps it until subcalls finish, peak memory can differ from the total volume allocated across the entire process.

### Call count

A separate recurrence \(N(n)\) can be written for the number of nodes or calls. Sometimes \(N(n)\) has the same form as time if each node has constant cost; however, if node cost depends on size, the two quantities will differ.

Name the recurrence after the quantity being analyzed, such as \(T(n)\) for time, \(S(n)\) for memory, or \(N(n)\) for call count.

## 15. Common mistakes when choosing a method

**Applying Master just upon seeing the notation \(T(n)\).** Master requires a specific branching structure and shrinking ratio. Recurrences decreasing by \(n-1\) or having branches of different sizes do not automatically belong to this form.

**Ignoring the regularity condition of Case 3.** A larger order of non-recursive cost is not sufficient in every classical Master version.

**Adding costs of parallel branches when computing span.** For span, independent branches contribute the longest branch; for work or sequential time, total work must still be summed.

**Counting only the number of levels while forgetting cost per level.** A tree of height \(\log n\) does not mean time is \(O(\log n)\). One must multiply node count by per-node cost at each level.

**Omitting leaf cost.** Leaves can contribute the majority of total work.

**Using a \(\Theta\) result as an imprecise inductive hypothesis.** When proving, convert to inequalities with explicit constants and handle base conditions.

**Proving an upper bound and concluding \(\Theta\).** A lower bound is also needed.

**Replacing the expectation of a function by the function at the expected value.** In general, \(\mathbb{E}[T(K)]\) does not equal \(T(\mathbb{E}[K])\).

**Forgetting rounding.** If a branch has size \(\lfloor n/2\rfloor\), one must explain why rounding discrepancies do not change the order or incorporate them into the argument.

**Using characteristic equations for divide-and-conquer recurrences.** Characteristic equations are for recurrences linear in previous terms with constant coefficients, not the default tool for every recurrence.

**Choosing a method solely based on the desired result.** Assumptions must be stated and proved so that the method genuinely applies.

## 16. Checklist for presenting a recurrence solution

A solution can be checked in the following order:

1. Record the quantity to analyze and the domain of \(n\).
2. Copy the recurrence along with all initial conditions.
3. Identify the number of branches, size of each branch, and non-recursive cost.
4. State why the chosen theorem or method is suitable.
5. Record the required parameters and conditions of the method.
6. Compute intermediate quantities, such as \(p=\log_ba\), characteristic equation, or level sums.
7. Handle leaf cost, rounding, and base cases.
8. Prove upper and lower bounds if concluding \(\Theta\).
9. Substitute the predicted result back into the recurrence to check consistency.
10. Clearly state whether the conclusion is for time, memory, work, span, or another quantity.

If an important step has not been proved yet, mark it as an assumption or complete the argument rather than skipping it.

## 17. Self-check exercises

### Exercise 1 — Identifying Master

Does the recurrence \(T(n)=4T(n/2)+n^2\) belong to the classical Master form?

**Answer:** Yes. \(a=4\), \(b=2\), \(p=\log_2 4=2\), and \(f(n)=\Theta(n^2)\) falls in the balanced case. Therefore \(T(n)=\Theta(n^2\log n)\).

### Exercise 2 — Identifying unequal branches

Can classical Master be applied directly to the recurrence \(T(n)=T(n/2)+T(n/3)+n\)?

**Answer:** No, because the two branches have different shrinking ratios. Akra–Bazzi can be used if assumptions hold, or recursion tree analysis can be used.

### Exercise 3 — Accumulation

Solve \(T(n)=T(n-1)+2n\), \(T(0)=1\).

**Answer:**

\[
T(n)=1+2\sum_{i=1}^{n}i
=1+n(n+1)=\Theta(n^2).
\]

### Exercise 4 — Harmonic sum

Solve for the asymptotic order of \(T(n)=T(n-1)+1/n\), with \(T(1)=1\).

**Answer:**

\[
T(n)=1+\sum_{i=2}^{n}\frac1i=\Theta(\log n).
\]

### Exercise 5 — Characteristic equation

Which tool suits the recurrence \(F(n)=F(n-1)+F(n-2)\)?

**Answer:** Characteristic equation, because this is a constant-coefficient linear recurrence in the two previous terms.

### Exercise 6 — Change of variable

For \(T(n)=T(\sqrt n)+1\), set \(m=\log_2n\). What is the new recurrence?

**Answer:** With \(U(m)=T(2^m)\), we have \(U(m)=U(m/2)+1\), so \(U(m)=\Theta(\log m)\) and \(T(n)=\Theta(\log\log n)\).

### Exercise 7 — Role of leaves

For \(T(n)=2T(n/2)+1\), what is the order of the number of leaves and the time result?

**Answer:** There are \(\Theta(n)\) leaves, each with constant cost; total time is \(\Theta(n)\).

### Exercise 8 — \(\Theta\) bound

If the substitution method only proves \(T(n)=O(n\log n)\), can we conclude \(T(n)=\Theta(n\log n)\)?

**Answer:** No. A proof of \(T(n)=\Omega(n\log n)\) is also needed.

### Exercise 9 — Expectation

Can \(\mathbb{E}[T(K)]\) be replaced by \(T(\mathbb{E}[K])\) in every randomized recurrence?

**Answer:** No. The function \(T\) is not linear in general, and the two expectation expressions are not necessarily equal.

### Exercise 10 — Choosing a tool

A recurrence has multiple branches of sizes \(b_i n\) with different \(b_i\) and a smooth non-recursive cost. Which tool should be considered?

**Answer:** Akra–Bazzi if the theorem's conditions are satisfied; a recursion tree is also an intuitive way to analyze the total cost.

## 18. Lesson completion criteria

You have mastered how to choose a recurrence-solving method when you can:

- Identify the quantity, domain, and initial conditions of a recurrence.
- Recognize the number of branches, shrinking ratios, and non-recursive cost.
- Correctly state the assumptions of the Master Theorem before using it.
- Compute level-by-level total cost using a recursion tree.
- Use induction to prove guesses via the substitution method.
- Choose Akra–Bazzi for branches with distinct ratios when conditions hold.
- Solve linear recurrences using characteristic equations.
- Reduce cumulative recurrences to sums or apply a change of variable to simplify.
- Handle base conditions, rounding, and leaf cost.
- Distinguish upper bounds, lower bounds, and \(\Theta\) conclusions.
- Analyze expectation properly when recurrences arise in randomized algorithms.
- Explain why a method fits a specific recurrence structure.

No formula can replace the step of reading the recurrence structure. Start from the number of branches, subproblem sizes, non-recursive cost, and initial conditions; then choose the tool whose assumptions match best. Once a result has been found, check it again by substituting into the recurrence or using an independent argument to ensure the asymptotic bound accurately reflects the algorithm.
