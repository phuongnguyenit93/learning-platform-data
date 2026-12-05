# Upper bounds, lower bounds, and comparing recurrence solutions

When analyzing a recursive algorithm, we often do not need to find an exact formula for the step count at every input size. What matters more may be proving that the step count does not exceed a certain level, must grow at least to a certain level, or lies between two levels of the same growth order.

These conclusions are expressed as **upper bounds**, **lower bounds**, and **tight bounds** on recurrence solutions. They help us evaluate algorithm cost, compare two approaches, and prove that a growth model is sound. This lesson focuses on how to derive and prove bounds using recursion trees, the substitution method, and the Master theorem for a class of divide-and-conquer recurrences.

## 1. Recurrence solutions and analysis goals

A recurrence describes the current value based on values at smaller sizes. In algorithm analysis, the commonly used notation is \(T(n)\), where \(n\) is the input size and \(T(n)\) is the cost under the chosen model.

Example:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

This model describes a problem split into two subproblems of half the size, plus \(n\) units of work to divide and combine results.

A **solution of a recurrence** is a function satisfying both the recurrence rule and the initial conditions. In analysis, we may seek:

- An exact formula \(T(n)\), if solving the recurrence allows it.
- An upper bound \(T(n)\in O(g(n))\).
- A lower bound \(T(n)\in\Omega(g(n))\).
- A tight bound \(T(n)\in\Theta(g(n))\), when both the upper and lower bounds have the same order.

Complexity conclusions usually assume \(T(n)\) is non-negative from a sufficiently large size onward.

## 2. Upper and lower bounds of a function

Given two non-negative functions \(f(n)\) and \(g(n)\), with \(g(n)>0\) for sufficiently large \(n\).

### Big O upper bound

We write:

\[
f(n)\in O(g(n))
\]

if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\le f(n)\le c\,g(n)
\quad\text{for all }n\ge n_0
\]

This means from a sufficiently large size onward, \(f\) does not exceed a constant multiple of \(g\).

### Big Omega lower bound

We write:

\[
f(n)\in\Omega(g(n))
\]

if there exist \(c>0\) and \(n_0\) such that:

\[
0\le c\,g(n)\le f(n)
\quad\text{for all }n\ge n_0
\]

This means from a sufficiently large size onward, \(f\) is at least a constant multiple of \(g\).

### Big Theta tight bound

We write:

\[
f(n)\in\Theta(g(n))
\]

if there exist \(c_1,c_2>0\) and \(n_0\) such that:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\quad\text{for all }n\ge n_0
\]

This is equivalent to:

\[
f(n)\in O(g(n))\quad\text{and}\quad
f(n)\in\Omega(g(n))
\]

In other words, \(g(n)\) captures the exact growth order of \(f(n)\), ignoring constant factors.

### Why is an upper bound insufficient to conclude a tight bound?

For \(n\ge1\):

\[
n\le n^2
\]

Thus \(n\in O(n^2)\). Yet \(n\notin\Theta(n^2)\), because there is no \(c_1>0\) such that \(c_1n^2\le n\) for all sufficiently large \(n\).

An upper bound can be loose. To conclude \(\Theta(g(n))\), both sides must be proved.

## 3. Bounds for recurrence solutions

Suppose a recurrence defines \(T(n)\). We want to prove:

\[
T(n)\le c\,g(n)
\]

or:

\[
T(n)\ge c\,g(n)
\]

for some constant \(c>0\) and all sufficiently large \(n\).

Unlike guessing a formula and substituting it, we can use recurrence inequalities directly. If all costs are non-negative, a bound for the subproblems can be substituted into the right-hand side to produce a bound for the larger problem.

For example, if:

\[
T(n)=2T(n/2)+n
\]

and we already know \(T(n/2)\le c(n/2)\log_2(n/2)\), we can substitute that bound:

\[
T(n)\le2c\frac n2\log_2(n/2)+n
\]

Simplify:

\[
T(n)\le cn(\log_2n-1)+n
\]

Choosing \(c\ge1\), we obtain:

\[
T(n)\le cn\log_2n
\]

This is the idea of the substitution method: assume an appropriate bound for smaller sizes, substitute into the recurrence, and prove the bound continues to hold at the larger size.

## 4. Proving bounds by induction

The substitution method usually uses mathematical induction. A bound proof for a recurrence needs:

1. The bound statement to prove, such as \(T(n)\le c\,g(n)\).
2. Base cases for the smallest sizes.
3. Inductive hypothesis for smaller sizes.
4. Substituting the hypothesis into the recurrence and proving the statement at the current size.

### Example: upper bound for a halving recurrence

Consider:

\[
T(n)=T(n/2)+1,\qquad T(1)=1
\]

where \(n\) is a power of 2.

We want to prove \(T(n)\le 1+\log_2n\).

**Base case:** for \(n=1\):

\[
T(1)=1=1+\log_21
\]

**Inductive step:** assume:

\[
T(n/2)\le1+\log_2(n/2)
\]

Then:

\[
\begin{aligned}
T(n)&=T(n/2)+1\\
&\le1+\log_2(n/2)+1\\
&=1+(\log_2n-1)+1\\
&=1+\log_2n
\end{aligned}
\]

Thus the upper bound holds for all \(n\) that are powers of 2. In fact, expanding the recurrence also gives \(T(n)=1+\log_2n\), so:

\[
T(n)\in\Theta(\log n)
\]

### When a guessed bound lacks a term

Sometimes a bound \(T(n)\le cn\) looks plausible yet is not strong enough to go through the inductive step. Upon substituting into the recurrence, we may get an extra constant or term that cannot be absorbed.

For example, with \(T(n)=2T(n/2)+n\), suppose we only use \(T(n)\le cn\). Substituting gives:

\[
T(n)\le2c(n/2)+n=(c+1)n
\]

The result is \((c+1)n\), which does not imply \(T(n)\le cn\). This indicates that a linear bound does not fit this recurrence. We need to try a larger function, such as \(n\log n\).

## 5. Full example: proving \(\Theta(n\log n)\)

Consider:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

with \(n=2^m\).

We prove:

\[
T(n)\in\Theta(n\log_2n)
\]

### Lower bound

We prove \(T(n)\ge n\log_2n\) for \(n\ge2\).

**Base case:** \(T(2)=2T(1)+2=4\), so:

\[
T(2)=4\ge2\log_22=2
\]

**Inductive step:** assume:

\[
T(n/2)\ge\frac n2\log_2(n/2)
\]

Then:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
&\ge2\cdot\frac n2\log_2(n/2)+n\\
&=n(\log_2n-1)+n\\
&=n\log_2n
\end{aligned}
\]

Thus \(T(n)\in\Omega(n\log n)\).

### Upper bound

We prove \(T(n)\le2n\log_2n\) for \(n\ge2\).

**Base case:** \(T(2)=4=2\cdot2\log_22\).

**Inductive step:** assume:

\[
T(n/2)\le2\frac n2\log_2(n/2)
\]

Then:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
&\le2\left(2\frac n2\log_2(n/2)\right)+n\\
&=2n(\log_2n-1)+n\\
&\le2n\log_2n
\end{aligned}
\]

Thus \(T(n)\in O(n\log n)\).

Combining both sides:

\[
\boxed{T(n)\in\Theta(n\log n)}
\]

This proof shows that a tight bound is formed from an independent lower bound and an independent upper bound. The constants in the two bounds need not be equal.

## 6. Recursion trees for finding bounds

A recursion tree represents child calls as nodes. Each level shows the total cost of the subproblems at that level.

Consider:

\[
T(n)=2T(n/2)+n
\]

At the root level, the cost outside child calls is \(n\). The next level has 2 nodes, each processing \(n/2\), so the total cost is still:

\[
2\cdot\frac n2=n
\]

The second level has 4 nodes, each processing \(n/4\), and the total cost is still \(n\). This pattern continues until the subproblem size becomes 1.

~~~text
                    n
                  /   \
                n/2   n/2
               / \     / \
             n/4 n/4 n/4 n/4
             ...
          n lá có kích thước 1
~~~

The depth of the tree is \(\log_2n\). Each internal level has total cost \(n\), and the leaf level has \(n\) leaves, each costing \(T(1)=1\). Therefore:

\[
T(n)=n\log_2n+n
\]

It follows that:

\[
T(n)\in\Theta(n\log n)
\]

### Generalizing the cost per level

For a divide-and-conquer recurrence:

\[
T(n)=aT(n/b)+f(n)
\]

where \(a\ge1,b>1\), at level \(i\):

- There are \(a^i\) nodes.
- Each node processes a subproblem of size \(n/b^i\).
- The cost outside child calls at that level is \(a^i f(n/b^i)\).

If \(n=b^h\), the tree depth is approximately \(h=\log_bn\), and the number of leaves is:

\[
a^h=a^{\log_bn}=n^{\log_ba}
\]

If each leaf has base cost \(T(1)=d\), the total cost at the leaves is \(d\,a^h\). Therefore, the total cost can be viewed as the sum of internal level costs plus leaf cost:

\[
T(n)\approx
\sum_{i=0}^{h-1}a^if(n/b^i)
+\text{leaf cost}
\]

This is a tool for guessing a bound before proving it by induction.

## 7. Geometric series determine recursion tree bounds

A recursion tree often produces a geometric sum. If the cost of level \(i\) has the form:

\[
C_i=n^\alpha q^i
\]

then the sum over \(h\) levels is:

\[
\sum_{i=0}^{h-1}n^\alpha q^i
=n^\alpha\frac{1-q^h}{1-q}
\quad(q\ne1)
\]

There are three situations:

- If \(0\le q<1\), the sum is bounded by a constant multiple of \(n^\alpha\); the first levels dominate.
- If \(q=1\), every level has the same cost; the sum picks up a factor of the number of levels \(h\), usually \(\log n\).
- If \(q>1\), later levels are more expensive; the sum is usually dominated by the final level.

Examples:

### Cost decreasing by level

\[
n+\frac n2+\frac n4+\cdots
\]

The sum is less than \(2n\), so it has bound \(\Theta(n)\) if the first term is \(n\).

### Constant cost per level

\[
n+n+\cdots+n
\]

with \(\log_2n\) levels, the sum is \(\Theta(n\log n)\).

### Cost increasing by level

\[
1+2+4+\cdots+n
\]

The sum is \(2n-1\), so it has bound \(\Theta(n)\), since the final levels dominate.

One should not merely count the number of levels. One must compute the total cost of all nodes at each level and then sum across levels.

## 8. Comparing solutions of two recurrences

We can compare two recurrence solutions by proving one solution is never larger than the other.

Consider two recurrences:

\[
\begin{aligned}
T(n)&=aT(n/b)+f(n)\\
U(n)&=aU(n/b)+g(n)
\end{aligned}
\]

Assume:

- \(a\ge0\), and all costs are non-negative.
- The initial conditions satisfy \(T(n)\le U(n)\) on all base sizes.
- \(f(n)\le g(n)\) for the sizes under consideration.
- Both recurrences use the same size splitting.

Then, by induction on size:

\[
T(n)\le U(n)
\]

Indeed, if \(T(n/b)\le U(n/b)\), then:

\[
\begin{aligned}
T(n)&=aT(n/b)+f(n)\\
&\le aU(n/b)+g(n)\\
&=U(n)
\end{aligned}
\]

This is a simple comparison principle. If the coefficients, subproblem sizes, or base domains differ, the conditions must be re-checked before applying it.

### Example comparing two costs

Given:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
U(n)&=2U(n/2)+3n
\end{aligned}
\]

with \(T(1)=U(1)=1\) and \(n\) a power of 2.

We have \(n\le3n\), the two recurrences have the same coefficients and subproblem sizes, and equal base conditions. By the comparison principle:

\[
T(n)\le U(n)
\]

Both functions belong to \(\Theta(n\log n)\), yet \(U\) has a larger cost outside child calls at each node.

## 9. Comparing two solution classes by growth rate

It is not always possible to compare individual values directly. We can compare the growth orders of two solutions.

Example:

\[
T(n)=2T(n/2)+n
\]

and:

\[
U(n)=4U(n/2)+n
\]

with positive base conditions and \(n\) a power of 2.

For \(T\), the recursion tree has \(\log_2n\) levels with cost \(n\) per level:

\[
T(n)\in\Theta(n\log n)
\]

For \(U\), each node creates 4 subproblems of size \(n/2\). The number of leaves is:

\[
4^{\log_2n}=n^2
\]

and the leaf cost has order \(n^2\). The internal level costs are smaller than that order, so:

\[
U(n)\in\Theta(n^2)
\]

Since:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0
\]

we have:

\[
T(n)\in o(U(n))
\]

This means \(T\) grows strictly slower than \(U\) as \(n\) approaches infinity. This is a conclusion about growth rates, and does not necessarily describe the ordering between the two values at every small size.

## 10. The Master theorem and deriving bounds

The Master theorem applies to certain divide-and-conquer recurrences of the form:

\[
T(n)=aT(n/b)+f(n)
\]

with \(a\ge1\), \(b>1\), \(f(n)\) non-negative from a sufficiently large size onward, and a positive constant base cost, such as \(T(1)=\Theta(1)\). One may assume \(n\) is a power of \(b\); variants using \(\lfloor n/b\rfloor\) or \(\lceil n/b\rceil\) usually yield the same asymptotic result when appropriate conditions are met. Set:

\[
p=\log_ba
\]

We compare \(f(n)\) with \(n^p\).

### Case 1: smaller external cost

If there exists \(\varepsilon>0\) such that:

\[
f(n)\in O(n^{p-\varepsilon})
\]

then:

\[
T(n)\in\Theta(n^p)
\]

The cost at or near the leaves dominates the sum.

### Case 2: balanced cost

If:

\[
f(n)\in\Theta(n^p\log^k n)
\]

with \(k\ge0\), then:

\[
T(n)\in\Theta(n^p\log^{k+1}n)
\]

Level costs have the same order, so we multiply by the number of levels \(\Theta(\log n)\).

### Case 3: larger external cost

If there exists \(\varepsilon>0\) such that:

\[
f(n)\in\Omega(n^{p+\varepsilon})
\]

and the regularity condition holds: there exists \(c<1\) such that for sufficiently large \(n\):

\[
a f(n/b)\le c f(n)
\]

then:

\[
T(n)\in\Theta(f(n))
\]

The cost of upper levels is larger than deeper levels by a sufficiently strong ratio, so the sum is dominated by the part near the root.

The Master theorem has conditions for application. If \(f(n)\) does not fall into the cases above, or the regularity condition is not satisfied, one cannot automatically pick one of the three results; recursion tree analysis, substitution, or another method is needed.

## 11. Examples applying the Master theorem

### Example A

\[
T(n)=2T(n/2)+n
\]

We have \(a=2,b=2\), so:

\[
n^{\log_22}=n
\]

Since \(f(n)=n=\Theta(n)\), this is Case 2 with \(k=0\):

\[
T(n)\in\Theta(n\log n)
\]

### Example B

\[
T(n)=4T(n/2)+n
\]

We have:

\[
n^{\log_24}=n^2
\]

Since \(n=O(n^{2-1})\), this is Case 1:

\[
T(n)\in\Theta(n^2)
\]

### Example C

\[
T(n)=2T(n/2)+n^2
\]

We have \(n^{\log_22}=n\), while \(f(n)=n^2\) is larger than the base polynomial by one degree. The regularity condition is satisfied because:

\[
2(n/2)^2=\frac12n^2
\]

Choose \(c=1/2<1\), so it falls into Case 3:

\[
T(n)\in\Theta(n^2)
\]

## 12. When should each method be used?

| Method | Suitable when | Main outcome |
|---|---|---|
| Iterative expansion | Can expand a few levels and recognize a sum | Guessing a formula or bound |
| Recursion tree | Need to see the cost at each level | Upper bound, lower bound, or total cost |
| Substitution and induction | Already have a guessed bound to prove | Formal bound proof |
| Comparison principle | Two recurrences have compatible structures | Relation between two solutions |
| Master theorem | Recurrence has standard divide-and-conquer form and satisfies hypotheses | \(\Theta\) bound in standard cases |

An effective workflow is to use a recursion tree to guess the growth order, and then use the substitution method to prove the upper and lower bounds.

## 13. Common mistakes

- **Proving only an upper bound and concluding \(\Theta\):** a lower bound of the same order is also needed.
- **Skipping base cases:** induction is incomplete if the smallest sizes are not checked.
- **Choosing too weak a bound:** the assumed bound may fail to close through the recurrence step.
- **Choosing the constant before checking the inequality:** \(c\) must be chosen large enough or the bound form adjusted to absorb extra terms.
- **Counting levels while forgetting per-level cost:** total cost depends on both the number of nodes and the cost per node.
- **Mis-summing leaf costs:** both the number of leaves and the cost per leaf must be included.
- **Using the comparison principle when base cases do not match:** both external costs and base sizes must be checked.
- **Comparing two functions from only a few initial values:** relations at a few small inputs do not determine asymptotic ordering.
- **Applying the Master theorem when hypotheses are missing:** especially check that Case 3 satisfies the regularity condition.
- **Confusing asymptotic bounds with exact values:** \(T(n)\in\Theta(n\log n)\) does not give the exact step count at a specific \(n\).

## 14. Self-check

**Exercise 1.** If \(f(n)\in O(n^2)\) and \(f(n)\in\Omega(n^2)\), what can be concluded?

\[
f(n)\in\Theta(n^2)
\]

Because both an upper bound and a lower bound of the same order are established.

**Exercise 2.** With:

\[
T(n)=T(n/2)+1,\qquad T(1)=1
\]

and \(n\) a power of 2, what growth order does the solution have?

There are \(\log_2n\) halvings and each adds one unit of cost. Therefore:

\[
T(n)=1+\log_2n\in\Theta(\log n)
\]

**Exercise 3.** With:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

state the total cost of each level in the recursion tree.

At each internal level, the number of nodes times the cost per node equals \(n\). There are \(\log_2n\) internal levels; the leaf level has \(n\) leaves. The total has order \(\Theta(n\log n)\).

**Exercise 4.** Why does \(n\in O(n^2)\) not mean \(n\in\Theta(n^2)\)?

Because \(n^2\) is a valid upper bound yet there is no lower bound \(c n^2\le n\) with \(c>0\) for all sufficiently large \(n\).

**Exercise 5.** Consider:

\[
T(n)=4T(n/2)+n
\]

What result does the Master theorem give?

We have \(n^{\log_24}=n^2\) and \(n=O(n^{2-1})\), so Case 1 gives:

\[
T(n)\in\Theta(n^2)
\]

**Exercise 6.** Two recurrences have the same coefficients and the same subproblem sizes. If the base conditions of \(T\) are no larger than those of \(U\), and \(f(n)\le g(n)\), what can we conclude when costs are non-negative?

By induction on size, it follows that \(T(n)\le U(n)\) on the applicable domain.

Analyzing bounds of recurrence solutions combines reading the recurrence structure, computing level-by-level costs, comparing functions, and proving by induction. An upper bound tells a cost level not exceeded, a lower bound tells a minimum cost level under the model, and a tight bound identifies the exact growth class. When comparing two solutions, rely on the recurrence hypotheses and proofs rather than merely observing a few initial values.
