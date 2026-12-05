# Recurrences depending on multiple parameters

Not every problem is fully described by a single input size. An algorithm processing a matrix may depend on the number of rows \(m\) and the number of columns \(n\); an algorithm on a graph may depend on the number of vertices \(V\) and the number of edges \(E\); an algorithm processing two strings may depend on the lengths \(m\) and \(n\) of each string. When recursion alters these quantities, the recurrence relation must retain multiple parameters.

If all parameters are collapsed into a single variable too early, we may lose information about input shape, subproblem count, or cost per level. A bound \(O((m+n)^2)\) can be correct yet very loose compared to \(O(mn)\) when the two dimensions differ greatly. Conversely, a result valid only when \(m=\Theta(n)\) cannot be applied to all pairs \(m,n\).

This lesson builds methods for modeling, unrolling, and solving multi-parameter recurrence relations. The examples range from recurrences reducing one dimension, to recursion trees dividing one parameter, to recurrences with two branches reducing two different parameters. Through this, we also see why pure recursion can create many duplicate calls, whereas memoization or dynamic programming processes each state only once.

## 1. Learning objectives

After this lesson, you will be able to:

- Identify independent parameters governing the size of a problem.
- Write multi-parameter recurrence relations along with their domains and base conditions.
- Distinguish individual dimension sizes from a combined quantity such as \(m+n\) or \(mn\).
- Solve recurrences using unrolling, cost summation, induction, and recursion trees.
- Count subproblems and per-level costs when multiple sizes change together.
- Analyze recurrences with two branches reducing different parameters.
- Distinguish a recursive call tree from a state graph using memoization.
- Choose a complexity expression suited to the domain of relationships among parameters.
- Recognize when the single-parameter Master theorem cannot be applied directly.
- Check stopping conditions, rounding, and costs at boundary states.

## 2. Why are multiple parameters needed?

A single parameter \(n\) is usually suitable when all inputs are measured by one primary size quantity. However, some problems have two or more important dimensions.

| Problem | Natural parameters | Dominant quantity |
|---|---|---|
| Matrix traversal | \(m\) rows, \(n\) columns | Number of cells \(mn\) |
| Tensor/block matrix processing | \(m,n,p\) | Dimension sizes and operation count |
| Comparing two strings | Lengths \(m,n\) | States on an \(m\times n\) grid |
| Graph traversal | \(V\) vertices, \(E\) edges | Number of vertices and edges |
| Searching in a 2D table | \(m\) rows, \(n\) columns | Table shape and target position |

If an algorithm processes each cell of a matrix, the natural time is \(\Theta(mn)\). Only under the assumption \(m=\Theta(n)\) can we equivalently write \(\Theta(n^2)\) with \(n\) representing one dimension.

### 2.1. Two parameters are not necessarily the same size

Consider three inputs:

- A \(100\times100\) matrix: has \(10\,000\) cells.
- A \(10\times1\,000\) matrix: also has \(10\,000\) cells.
- A \(1\times10\,000\) matrix: also has \(10\,000\) cells.

If the algorithm merely visits each cell, all three cases have the same number of cell visits. However, if the algorithm recurses along the longer dimension, halves along each dimension, or must process the boundary of each row, the input shape can affect depth and auxiliary cost.

Therefore, keep \(m,n\) separate until a relationship between them is proved or it is proved that only the product \(mn\) matters.

### 2.2. Choosing a combined quantity when appropriate

Sometimes we can set:

\[
N=m+n
\]

or:

\[
N=mn.
\]

A combined quantity is useful when the algorithm and proof depend solely on it. However, the two ways of combining are not equivalent across all domains.

We always have:

\[
mn\le\frac{(m+n)^2}{4}.
\]

Therefore \(O(mn)\) implies \(O((m+n)^2)\). Yet the converse does not hold if \(m,n\) can differ widely. With \(m=1,n=N-1\), we have \(mn=\Theta(N)\), whereas \((m+n)^2=\Theta(N^2)\).

If the problem guarantees \(m=\Theta(n)\), then:

\[
mn=\Theta((m+n)^2)=\Theta(n^2).
\]

Relationships between parameters are part of the assumptions, not to be inferred solely from notation.

## 3. Defining multi-parameter recurrences

A two-parameter recurrence relation expresses the cost \(T(m,n)\) in terms of the costs of subproblems with different sizes along each dimension, plus the work performed at the current state.

General form:

\[
T(m,n)
=
\sum_{r=1}^{q}T(m_r,n_r)
+f(m,n),
\]

where:

- \(q\) is the number of recursive calls at state \((m,n)\).
- \((m_r,n_r)\) is the size of the \(r\)-th subproblem.
- \(f(m,n)\) is the non-recursive cost at the current state.

Base conditions must be included, such as:

\[
T(0,n)=\Theta(1),\qquad
T(m,0)=\Theta(1).
\]

These conditions are merely examples. Depending on the algorithm, bases can be \(m\le1\), \(n\le1\), \(m+n\le c\), or another boundary region.

### 3.1. Domain of definition

Before solving, state the domain of the parameters. Typically:

\[
m,n\in\mathbb Z_{\ge0}.
\]

If the algorithm only accepts non-empty inputs, one can use \(m,n\ge1\) and describe the empty case separately.

We also need to state the condition ensuring child calls are smaller under a valid measure. A commonly used measure is:

\[
\mu(m,n)=m+n.
\]

If every recursive call decreases \(\mu\) by at least 1 and \(\mu\ge0\), the recursion is guaranteed to terminate.

In some algorithms, one can use \(mn\), \(\max(m,n)\), or a lexicographical order on the parameters. What matters is proving that every call moves closer to the base domain.

### 3.2. Do not ignore rounding

Problem sizes are integers, so halving typically produces:

\[
\left\lfloor\frac m2\right\rfloor
\quad\text{and}\quad
\left\lceil\frac m2\right\rceil.
\]

When finding asymptotic order, these two sizes are usually of the same order \(m/2\). Yet at small states, one must ensure no call is created with size equal to the old state or failing to decrease.

For example, if \(m=1\), do not continue calling \(T(\lfloor m/2\rfloor,n)\) if the algorithm has not defined the state \(m=0\). Base conditions must be checked before performing the split step.

## 4. Recurrence reducing one parameter while keeping the other fixed

Consider an algorithm processing \(m\) rows, each step processing all \(n\) columns of one row and then recursing on the remaining \(m-1\) rows.

Relation:

\[
T(m,n)=T(m-1,n)+\Theta(n)
\]

with:

\[
T(0,n)=\Theta(1).
\]

Unrolling:

\[
\begin{aligned}
T(m,n)
&=T(m-1,n)+\Theta(n)\\
&=T(m-2,n)+2\Theta(n)\\
&=\cdots\\
&=T(0,n)+m\Theta(n).
\end{aligned}
\]

Therefore:

\[
\boxed{T(m,n)=\Theta(mn+1)}.
\]

For \(m,n\ge1\), this can be written concisely as:

\[
T(m,n)=\Theta(mn).
\]

### 4.1. Pseudocode example

~~~text
process_rows(A, m, n):
    if m == 0:
        return

    process_one_row(A[m - 1], n)
    process_rows(A, m - 1, n)
~~~

If processing one row traverses \(n\) elements and performs constant work per element, each non-base call costs \(\Theta(n)\). There are \(m\) such calls, so total time is \(\Theta(mn)\).

### 4.2. Proof by induction

We prove \(T(m,n)=O(mn+n)\) for \(m,n\ge1\).

Assume for \(m-1\):

\[
T(m-1,n)\le c((m-1)n+n)
\]

above an appropriate threshold. Then:

\[
\begin{aligned}
T(m,n)
&\le c((m-1)n+n)+dn\\
&=cmn+dn.
\end{aligned}
\]

Choosing a constant \(c'\) large enough to absorb the coefficient \(d\), we have \(T(m,n)\le c'(mn+n)\).

The lower bound follows because each of the \(m\) rows must perform at least work proportional to \(n\), so \(T(m,n)=\Omega(mn)\). Hence \(T(m,n)=\Theta(mn)\).

In concrete problems, a shorter proof can be written by directly summing row costs. Induction is useful when proving a general bound for a recurrence.

## 5. Recurrence splitting one dimension into two subproblems

Consider an algorithm splitting a set of \(m\) rows into two nearly equal parts, recursively processing each part, and performing additional work proportional to \(n\) at each call.

We have:

\[
T(m,n)=
T\left(\left\lfloor\frac m2\right\rfloor,n\right)
+
T\left(\left\lceil\frac m2\right\rceil,n\right)
+\Theta(n)
\]

with base condition:

\[
T(1,n)=\Theta(n).
\]

### 5.1. Recursion tree analysis

Each node performs \(\Theta(n)\) work. Splitting continues until each subproblem has only one row left.

- The number of leaves is \(m\), because the initial \(m\) rows are eventually partitioned into \(m\) single-row groups.
- A full binary tree has \(m-1\) internal nodes.
- Total number of nodes is \(2m-1\).

Thus, total cost at internal nodes is:

\[
\Theta((m-1)n)=\Theta(mn).
\]

Total cost at leaves is:

\[
m\cdot\Theta(n)=\Theta(mn).
\]

Adding the two parts:

\[
\boxed{T(m,n)=\Theta(mn)}.
\]

### 5.2. Significance

Tree depth is \(\Theta(\log m)\), yet one cannot take depth and multiply by the root cost \(\Theta(n)\) to conclude \(\Theta(n\log m)\). Node count grows across levels. At deeper levels, there are more subproblems; total work across an entire level can increase.

For a recurrence that halves one parameter, account for all of:

- Node count at each level.
- Size of each subproblem.
- Non-recursive cost at each node.
- Cost of the leaves.

Only once total cost per level is determined can one sum across depth.

## 6. Recurrence with two branches reducing two different parameters

A common structure arises when an algorithm can remove an element from either of two strings or two dimensions of a state table.

Consider:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1
\]

with:

\[
T(0,n)=1,\qquad T(m,0)=1.
\]

Each non-base call spawns two child calls. One call reduces \(m\); the other reduces \(n\).

### 6.1. Exact solution via binomial coefficients

Set:

\[
S(m,n)=T(m,n)+1.
\]

From the recurrence:

\[
\begin{aligned}
S(m,n)
&=T(m,n)+1\\
&=T(m-1,n)+T(m,n-1)+2\\
&=S(m-1,n)+S(m,n-1).
\end{aligned}
\]

Boundary conditions become:

\[
S(0,n)=2,\qquad S(m,0)=2.
\]

This is Pascal's rule for binomial coefficients. Therefore:

\[
S(m,n)=2\binom{m+n}{m}.
\]

It follows that:

\[
\boxed{
T(m,n)=2\binom{m+n}{m}-1
}.
\]

### 6.2. Case when both parameters are equal

If \(m=n\), we have:

\[
T(n,n)=2\binom{2n}{n}-1.
\]

The central binomial coefficient has the asymptotic approximation:

\[
\binom{2n}{n}
\sim\frac{4^n}{\sqrt{\pi n}}.
\]

Therefore:

\[
T(n,n)=\Theta\left(\frac{4^n}{\sqrt n}\right).
\]

This is exponential growth. The pure recursion tree has very many branches and many calls solving the same state \((m,n)\).

### 6.3. When the two parameters differ

The formula:

\[
\binom{m+n}{m}
\]

shows that complexity depends strongly on both parameters and the relationship between them. If \(m\) is fixed while \(n\) grows, the binomial coefficient grows as a polynomial of degree \(m\) in \(n\). If \(m\) and \(n\) grow proportionally together, the number of calls grows exponentially.

Therefore, one cannot state a result only for the case \(m=n\) and treat it as a complete description for all pairs \(m,n\).

## 7. Memoization and dynamic programming

The recurrence in the previous section has many calls repeating the same state. Example:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1.
\]

Both branches can lead to state \((m-1,n-1)\), and deeper branches continue encountering many identical states again.

Without saving results, the algorithm recomputes the same state many times. With memoization, each pair \((i,j)\) is computed only once.

### 7.1. Counting states

With:

\[
0\le i\le m,\qquad 0\le j\le n,
\]

there are in total:

\[
(m+1)(n+1)=\Theta(mn)
\]

states.

If each state requires only constant work besides calls to smaller states, running time with memoization is:

\[
\boxed{T_{\mathrm{memo}}(m,n)=\Theta(mn)}.
\]

Table memory is also:

\[
\Theta(mn).
\]

### 7.2. Dynamic programming pseudocode

~~~text
for i = 0 to m:
    dp[i][0] = base_value

for j = 0 to n:
    dp[0][j] = base_value

for i = 1 to m:
    for j = 1 to n:
        dp[i][j] = dp[i - 1][j] + dp[i][j - 1] + 1
~~~

Each cell is computed once using a constant number of operations. There are \(mn\) inner cells, so running time is \(\Theta(mn)\).

### 7.3. Call tree versus state graph

Two structures must be distinguished:

- **Call tree:** every time a function is called, a new node is created, even if problem sizes match a previous call.
- **State graph:** each state \((i,j)\) is a unique vertex; multiple states can point to it.

Memoization transforms computation on a call tree into processing each vertex of the state graph once. This is why a recursive algorithm can take exponential time, while a dynamic programming version runs in polynomial time.

## 8. Recurrence reducing both parameters simultaneously

Not every multi-parameter recurrence has multiple branches. An algorithm can divide both dimensions simultaneously while calling only one subproblem.

Consider:

\[
T(m,n)=T\left(
\left\lceil\frac m2\right\rceil,
\left\lceil\frac n2\right\rceil
\right)
+\Theta(m+n)
\]

with base condition when \(m\le1\) or \(n\le1\), and base cost proportional to the remaining dimension.

At each level, both sizes decrease by nearly half. Cost at level \(k\) has the form:

\[
\Theta\left(\frac m{2^k}+\frac n{2^k}\right).
\]

Summing across levels:

\[
\begin{aligned}
T(m,n)
&=\Theta(m+n)
+\Theta\left(\frac{m+n}{2}\right)
+\Theta\left(\frac{m+n}{4}\right)+\cdots\\
&=\Theta(m+n),
\end{aligned}
\]

because the geometric sum is bounded by a constant multiple of the first term.

Recursion depth is:

\[
\Theta(\log\min(m,n))
\]

when both dimensions are sufficiently large. However, total time is not \(\Theta((m+n)\log\min(m,n))\), because the cost per level decreases geometrically.

This example illustrates a principle: recursion depth and total work are two distinct quantities.

## 9. Solving multi-parameter recurrences by unrolling

Unrolling a recurrence replaces a formula by subsequent recursive steps until reaching a base case.

Consider:

\[
T(m,n)=T(m-1,n)+n
\]

with \(T(0,n)=c\).

Unrolling step by step:

\[
\begin{aligned}
T(m,n)
&=T(m-1,n)+n\\
&=T(m-2,n)+2n\\
&=T(m-3,n)+3n\\
&=\cdots\\
&=T(0,n)+mn.
\end{aligned}
\]

Therefore:

\[
T(m,n)=c+mn=\Theta(mn)
\]

when \(m,n\ge1\).

### 9.1. Unrolling along one parameter first

If the recurrence only reduces \(m\) while keeping \(n\) unchanged, we can treat \(n\) as a fixed parameter during unrolling.

Afterward, evaluate the resulting expression in terms of both \(m,n\).

This approach is useful when one parameter plays the role of step count, while the other is the cost per step.

### 9.2. When both parameters change together

For the recurrence:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1,
\]

one cannot simply unroll in \(m\) while treating \(n\) as constant, because the second branch also changes \(n\). One needs a call tree, binomial coefficients, or a total measure \(m+n\).

Before unrolling, list all branches completely and check which parameters change in each branch.

## 10. Solving by multi-parameter induction

An inductive proof for two parameters needs to specify how the inductive hypothesis covers smaller states.

A common approach is induction on the sum:

\[
s=m+n.
\]

Suppose we want to prove:

\[
T(m,n)\le c(m+1)(n+1)
\]

for all \(m,n\ge0\).

Check the base states first. For an internal state, suppose:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1.
\]

By the inductive hypothesis for the two states with smaller sum, we have:

\[
T(m-1,n)\le cm(n+1)
\]

and:

\[
T(m,n-1)\le c(m+1)n.
\]

Adding them:

\[
T(m,n)
\le c[m(n+1)+(m+1)n]+1.
\]

The coefficient of \(mn\) on the right-hand side is around \(2c\), while the target expression only has coefficient \(c\). Thus this substitution does not close under the chosen hypothesis form. That agrees with the binomial coefficient formula earlier: when \(m=n\), the recurrence has exponential growth, so it cannot have a polynomial bound like the initial guess. If an induction fails to close, re-examine the bound form or choose a different measure function.

### 10.1. Choosing an appropriate measure function

One can use:

- \(m+n\), when every branch decreases at least one parameter.
- \(\max(m,n)\), when dimensions decrease simultaneously.
- \(mn\), when the area size decreases along every branch.
- A lexicographical tuple, when one parameter can stay fixed while a higher-priority parameter decreases.

Induction must rest on an acyclic order relation where every child state is smaller than the parent state under that relation.

### 10.2. Strong inductive hypothesis

In a multi-parameter recurrence, one branch may reduce \(m\) while keeping \(n\), and another branch may reduce \(n\) while keeping \(m\). When proving, one often needs to assume the statement holds for all parameter pairs with sum smaller than \(m+n\), rather than just a single immediate predecessor.

This is strong induction on total size.

## 11. Recursion trees in multi-dimensional space

A multi-parameter recursion tree must record each node's sizes along every dimension.

For example, if a problem of size \((m,n)\) is divided into \(a\) subproblems of approximate size \((m/b,n/c)\), then at level \(k\):

- Node count can be \(a^k\).
- Each node's size is approximately \((m/b^k,n/c^k)\).
- Cost per node depends on both sizes.

If cost per node is \(\Theta(m'n')\), total cost at level \(k\) has the form:

\[
a^k\cdot
\Theta\left(\frac{mn}{(bc)^k}\right)
=
\Theta\left(mn\left(\frac{a}{bc}\right)^k\right).
\]

The ratio:

\[
\frac{a}{bc}
\]

tells whether total work per level increases, decreases, or stays constant geometrically, assuming splitting and branch counts maintain the form above.

- If \(a/(bc)<1\), later levels shrink rapidly; the first level usually dominates.
- If \(a/(bc)=1\), every level has work of the same order; multiply by the number of levels.
- If \(a/(bc)>1\), later levels grow; leaves or deep levels can dominate.

This is analysis by subproblem area. If cost is not proportional to the product \(m'n'\), replace it with the actual cost expression.

## 12. Relationships among parameters and asymptotic conclusions

A multi-parameter result must state clearly the domain on which it holds.

For example:

\[
T(m,n)=\Theta(mn)
\]

is a statement on the domain \(m,n\ge1\), if constants independent of both \(m,n\) exist bounding both sides from a sufficiently large domain onward.

If it is proved only when \(m=\Theta(n)\), write that condition:

\[
T(m,n)=\Theta(n^2)
\qquad\text{when }m=\Theta(n).
\]

Do not write this result as if it held for all \(m,n\).

### 12.1. Common domains

| Input domain | Usable relationship |
|---|---|
| \(m,n\ge1\), unconstrained | Keep the expression in both \(m,n\) |
| \(m=\Theta(n)\) | Can replace \(mn\) with \(\Theta(n^2)\) |
| \(m\le n\) | Can simplify some bounds using \(m+n=\Theta(n)\) |
| \(m=1\) | Problem degenerates to one dimension |
| \(n=0\) or \(m=0\) | Use the defined boundary conditions |

### 12.2. Do not convert product to square without an assumption

Since:

\[
mn\le\frac{(m+n)^2}{4},
\]

the bound \(O(mn)\) certainly implies \(O((m+n)^2)\). Yet if \(m=1\) and \(n\) is large, the two expressions have orders \(n\) and \(n^2\) respectively.

When exact cost description is needed, keeping \(mn\) is better. Convert to a square only when the input domain allows the equivalence conclusion.

## 13. Master theorem and limits of single-parameter application

The Master theorem typically considers recurrences of the form:

\[
T(n)=aT(n/b)+f(n).
\]

It assumes a single primary size parameter, branch count, and reduction ratio expressed in that parameter.

For multi-parameter recurrences such as:

\[
T(m,n)=
2T(m/2,n)+f(m,n),
\]

we can apply a similar argument in \(m\) if \(n\) is held fixed and \(f(m,n)\) can be evaluated consistently in \(m\). Yet one must not replace \(m,n\) with an arbitrary variable \(N\) and use Master without proving that subproblem sizes and corresponding costs genuinely have a single-parameter form.

A safe approach is:

1. Pick the parameter that is decreasing.
2. Keep the remaining parameters as auxiliary parameters.
3. Write the non-recursive cost in terms of all parameters.
4. Analyze the recursion tree with sizes along each dimension.
5. Reduce to a single-parameter theorem only once the required relationships are proved.

The Master theorem is a useful tool, but does not automatically solve every recurrence with multiple variables.

## 14. From recurrence to dynamic programming algorithm

When multiple recursive branches lead to the same state, consider the number of distinct states rather than the number of calls.

Suppose the state is a pair \((i,j)\), with:

\[
0\le i\le m,\qquad0\le j\le n.
\]

If each state depends on some smaller states and each state is computed exactly once, the number of states is:

\[
(m+1)(n+1)=\Theta(mn).
\]

If processing one state costs \(O(1)\), total time is \(O(mn)\). If each state further examines \(d(i,j)\) choices, total time must sum that cost across the entire table.

For example, if each state examines at most \(k\) choices, time is:

\[
O(kmn).
\]

If \(k\) is constant, the result is \(O(mn)\).

### 14.1. Space optimization

An \(m\times n\) table needs \(\Theta(mn)\) cells. Yet if each row depends only on the immediately preceding row and cells to the left in the same row, one can keep just two rows or one row updated in the proper order.

Then memory can drop to:

\[
O(n)
\]

or \(O(\min(m,n))\) if the roles of the two dimensions are swapped appropriately.

Time can still be \(\Theta(mn)\). Space optimization does not automatically reduce the number of states that must be computed.

## 15. Procedure for solving a multi-parameter recurrence

When encountering a relation with two or more variables, proceed in order:

1. **Define parameters.** Which dimension or characteristic of the input does each variable measure?
2. **State the domain of definition.** Are variables non-negative integers, positive integers, or constrained by some relation?
3. **Write base conditions.** Fully specify the boundaries of the domain.
4. **Check progress.** Choose a measure such as parameter sum and prove every branch decreases.
5. **Write each subproblem.** Do not merge dimensions before understanding how they change.
6. **Identify node cost.** Non-recursive work can be \(m\), \(n\), \(mn\), \(m+n\), or another function.
7. **Choose a method.** Unrolling, strong induction, recursion tree, or state counting.
8. **Track each dimension's size.** Record node count and sizes separately at each level.
9. **Check for duplicate calls.** If the same state appears multiple times, distinguish pure recursion from memoization.
10. **Find upper and lower bounds.** Both sides must hold on the same parameter domain.
11. **Simplify using given relationships.** Replace \(m\) with \(n\) or \(mn\) with \(n^2\) only when assumptions allow.
12. **Check degenerate cases.** Examine \(m=0\), \(n=0\), one dimension equal to 1, or vastly unequal dimensions.

## 16. Common mistakes

- **Merging two parameters into one too early.** This can hide the effect of input shape.
- **Using \(n\) for both dimensions without stating an assumption.** Valid only when the two dimensions have a suitable relationship.
- **Forgetting base conditions on one dimension.** The recurrence may be undefined on the boundary.
- **Failing to prove recursion terminates.** A measure that decreases across every call is needed.
- **Counting only tree depth.** Total work also depends on node count per level and cost per node.
- **Treating all child calls as distinct states.** Pure recursion may recompute one state many times.
- **Using state count to deduce time while ignoring cost per state.** Each state may need to examine multiple choices.
- **Applying single-parameter Master directly.** One must prove sizes and costs reduce to a single parameter.
- **Ignoring floor and ceiling at boundaries.** Integer division can keep a branch from decreasing if base cases are not handled properly.
- **Proving bounds only along the line \(m=n\).** That conclusion does not automatically hold over the whole domain \(m,n\).
- **Confusing time with space.** A state table may need \(O(mn)\) space, yet can be optimized to \(O(\min(m,n))\) in some recurrences.
- **Failing to specify the input case.** Best, worst, and expected bounds can differ across each parameter.

## 17. Self-check exercises

### Exercise 1: Recurrence reducing one dimension

Given:

\[
T(m,n)=T(m-1,n)+n,\qquad T(0,n)=1.
\]

Find the asymptotic order in both parameters.

**Solution.** Unrolling \(m\) times:

\[
T(m,n)=1+mn.
\]

For \(m,n\ge1\):

\[
T(m,n)=\Theta(mn).
\]

### Exercise 2: Splitting one dimension into two parts

Given:

\[
T(m,n)=
T(\lfloor m/2\rfloor,n)
+
T(\lceil m/2\rceil,n)
+n
\]

and \(T(1,n)=\Theta(n)\). Find the asymptotic order.

**Solution.** The recursion tree has \(m\) leaves, each processing one row at cost \(\Theta(n)\). The binary tree has \(m-1\) internal nodes, each also costing \(\Theta(n)\). Total node count is \(2m-1\), so:

\[
T(m,n)=\Theta(mn).
\]

### Exercise 3: Two-branch recurrence

Given:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1
\]

with \(T(0,n)=T(m,0)=1\). Write an exact formula for \(T(m,n)\).

**Solution.** Set \(S(m,n)=T(m,n)+1\). Then:

\[
S(m,n)=S(m-1,n)+S(m,n-1)
\]

and boundary values equal 2. By Pascal's rule:

\[
S(m,n)=2\binom{m+n}{m}.
\]

Hence:

\[
T(m,n)=2\binom{m+n}{m}-1.
\]

### Exercise 4: Memoizing states

For the recurrence in Exercise 3, if a memo table is used and each pair \((i,j)\) is computed only once, how many states are there and what is the running time?

**Solution.** States have \(0\le i\le m\) and \(0\le j\le n\), so there are:

\[
(m+1)(n+1)=\Theta(mn)
\]

states. Each state does constant work besides two lookups of child states, so time is \(\Theta(mn)\) and space is \(\Theta(mn)\).

### Exercise 5: Relationship between two parameters

An algorithm has running time \(\Theta(mn)\). Can we write \(\Theta(n^2)\)?

**Solution.** Only if there is an assumption such as \(m=\Theta(n)\). If \(m=1\), time is \(\Theta(n)\), not \(\Theta(n^2)\). Thus keep both parameters or state the relationship between them clearly.

### Exercise 6: Cost per level

A recurrence has one subproblem of size near \((m/2,n/2)\), and cost at each node is \(\Theta(m+n)\). Explain why total time is \(\Theta(m+n)\).

**Solution.** At level \(k\), cost is \(\Theta((m+n)/2^k)\). Summing across levels is a geometric sum:

\[
(m+n)\left(1+\frac12+\frac14+\cdots\right)
=\Theta(m+n).
\]

### Exercise 7: Choosing a termination measure

For a recurrence with two branches \((m-1,n)\) and \((m,n-1)\), what measure proves termination?

**Solution.** Choose \(\mu(m,n)=m+n\). Each branch reduces the parameter sum by exactly 1. Since the sum is non-negative, after finitely many steps every branch hits the boundary \(m=0\) or \(n=0\).

## 18. Conclusion

Multi-parameter recurrences must keep each dimension of the input clear, because each child call may alter parameters in different ways. A complete relation must have a domain of definition, base conditions, cost at the current state, and rules for creating child states. They can be solved via unrolling, strong induction, recursion trees, or state counting, depending on the dependency structure.

The examples show that recurrences reducing one dimension can incur \(\Theta(mn)\) cost; splitting one parameter into two parts requires counting nodes at each level; and two-branch recurrences reducing two parameters can produce exponential call counts if states are recomputed. Memoization or dynamic programming can reduce work to the number of distinct states, often \(\Theta(mn)\) in a two-dimensional table.

When concluding, state clearly the domain of relationships among parameters. Simplify \(\Theta(mn)\) to \(\Theta(n^2)\) only when \(m=\Theta(n)\) is assumed, and always distinguish call count, state count, total work, recursion depth, and state storage memory.
