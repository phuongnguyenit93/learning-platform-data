# Solving one recurrence via recursion tree, substitution, and a fitting theorem

## Learning objectives

After this lesson, you can:

- Read a recurrence and identify the number of subproblems, each subproblem's size, and the non-recursive work.
- Solve the same recurrence via recursion tree, substitution, and the Master theorem.
- Compute the cost at each level of a recursion tree and the total cost at the leaves.
- Use substitution to rigorously prove both upper and lower bounds.
- Identify \(a\), \(b\), \(f(n)\), and \(n^{\log_b a}\) when applying the Master theorem.
- Select the right Master theorem case and verify its applicability conditions.
- Compare the intuition, proof, and quick-calculation roles of the three methods.
- Verify results by substituting back into the recurrence or solving exactly by change of variables.
- Recognize common mistakes such as miscounting levels, forgetting leaf costs, or applying Master to an unsuitable recurrence.

## 1. Practice problem: solving one recurrence three ways

Consider the recurrence:

\[
\boxed{
T(n)=2T(n/2)+n,\qquad T(1)=d
}
\]

In this lesson, assume \(n\) is a power of 2 and \(d\geq0\) is a constant.

The recurrence describes an algorithm with the following characteristics:

- Each call processes an input of size \(n\).
- The algorithm creates two subproblems, each of size \(n/2\).
- Beyond recursive cost, each call performs \(n\) units of work.
- When the size equals 1, the algorithm stops and incurs cost \(d\).

The question is: how does the running time grow with \(n\)?

We will solve this exact recurrence using three methods:

1. **Recursion tree:** decompose work level by level to see the total cost structure.
2. **Substitution:** guess the solution form and prove it by induction.
3. **Master theorem:** identify the parameters and apply the matching theorem.

All three methods must lead to the same result:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Solving the same recurrence in multiple ways helps verify the correctness of the solution and clarifies what kind of information each tool provides.

## 2. Reading the recurrence structure before solving

A divide-and-conquer recurrence typically has the form:

\[
T(n)=aT(n/b)+f(n),
\]

where:

- \(a\): number of subproblems per call.
- \(n/b\): size of each subproblem.
- \(b>1\): size-reduction factor.
- \(f(n)\): work performed outside the recursive calls.

For the recurrence under consideration:

\[
T(n)=2T(n/2)+n,
\]

we identify:

| Component | Value | Meaning |
|---|---:|---|
| \(a\) | 2 | Each call spawns two subproblems |
| \(b\) | 2 | Each subproblem has half the size |
| \(f(n)\) | \(n\) | Non-recursive work at one call |
| Base size | 1 | Recursion stops when one element remains |
| Base cost | \(d\) | Time to process a subproblem of size 1 |

Do not confuse \(a\) with \(b\). \(a\) counts the number of subproblems; \(b\) describes the size reduction of each subproblem.

Also distinguish \(f(n)\) from the entire \(T(n)\). \(f(n)\) is only the cost outside recursive calls, excluding the time to solve the subproblems.

## 3. Guessing the result before proving

One way to build intuition is computing a few values for small \(n\).

With \(T(1)=d\):

\[
T(2)=2T(1)+2=2d+2.
\]

\[
T(4)=2T(2)+4=4d+8.
\]

\[
T(8)=2T(4)+8=8d+24.
\]

\[
T(16)=2T(8)+16=16d+64.
\]

Table:

| \(n\) | \(T(n)\) |
|---:|---:|
| 1 | \(d\) |
| 2 | \(2d+2\) |
| 4 | \(4d+8\) |
| 8 | \(8d+24\) |
| 16 | \(16d+64\) |

We observe the values match the form:

\[
T(n)=dn+n\log_2 n.
\]

This is a conjecture from a few small cases, not yet a proof. A general method is needed to confirm it.

## 4. Method 1: recursion tree

A recursion tree represents each call as a node. Child calls are nodes on the next level. At each level, we sum the non-recursive cost of all nodes at that level.

With:

\[
T(n)=2T(n/2)+n,
\]

each node has two children, and each child's size is half the parent's.

Level structure:

~~~text
Mức 0:                    T(n)
                         /    \
Mức 1:              T(n/2)    T(n/2)
                    /   \      /   \
Mức 2:          T(n/4) T(n/4) T(n/4) T(n/4)
                   ...
Mức i:              2^i nút, mỗi nút cỡ n/2^i
                   ...
Mức k:                n nút cỡ 1
~~~

Here:

\[
k=\log_2 n
\]

because after \(k\) halvings:

\[
\frac{n}{2^k}=1.
\]

## 5. Computing the node count at level i

At level 0 there is one node.

Each node spawns two child nodes, so the number of nodes doubles at every level:

| Level \(i\) | Node count |
|---:|---:|
| 0 | \(1=2^0\) |
| 1 | \(2=2^1\) |
| 2 | \(4=2^2\) |
| 3 | \(8=2^3\) |
| \(i\) | \(2^i\) |

Thus, level \(i\) has:

\[
\boxed{N_i=2^i}
\]

nodes.

Each node at level \(i\) processes a subproblem of size:

\[
\boxed{s_i=\frac{n}{2^i}.}
\]

These two expressions must be determined separately. One expression counts nodes; the other describes each node's size.

## 6. Cost at one level

The non-recursive cost of a node of size \(s\) is \(f(s)=s\).

At level \(i\), each node has cost:

\[
f(s_i)=\frac{n}{2^i}.
\]

There are \(2^i\) nodes, so the total cost of level \(i\) is:

\[
\begin{aligned}
C_i
&=2^i\cdot\frac{n}{2^i}\\
&=n.
\end{aligned}
\]

Therefore:

\[
\boxed{C_i=n}
\]

for every non-leaf level.

Notably, the number of nodes doubles while the cost per node halves. The two factors cancel out, keeping the total cost per level constant at \(n\).

This is a key hallmark of a balanced recurrence: work at every level has the same order of growth.

## 7. Counting levels and total internal cost

The tree starts at level 0. After each level, subproblem size halves.

We stop when:

\[
\frac{n}{2^k}=1
\quad\Longrightarrow\quad
k=\log_2 n.
\]

The levels with non-recursive work are:

\[
0,1,\ldots,k-1.
\]

Thus there are exactly \(k=\log_2 n\) internal levels.

Each level costs \(n\), so total non-recursive cost is:

\[
\begin{aligned}
C_{\text{internal}}
&=\sum_{i=0}^{k-1}n\\
&=nk\\
&=n\log_2 n.
\end{aligned}
\]

Note carefully: the number of internal levels is \(\log_2 n\), while the number of levels including leaves is \(\log_2 n+1\). Confusing these two counts can cause errors in exact formulas, even if the asymptotic result sometimes stays unchanged.

## 8. Cost at the leaves

At level \(k=\log_2 n\), each subproblem size is:

\[
\frac{n}{2^k}=1.
\]

Number of leaf nodes:

\[
2^k=2^{\log_2 n}=n.
\]

Each leaf costs \(T(1)=d\), so total leaf cost is:

\[
\boxed{
C_{\text{leaf}}=dn.
}
\]

Do not omit leaf cost when computing an exact formula. In asymptotic analysis, when \(d\) is constant, leaf cost has order \(\Theta(n)\), lower than \(\Theta(n\log n)\).

## 9. Summing the entire recursion tree

Total time is the sum of internal level costs and leaf costs:

\[
\begin{aligned}
T(n)
&=C_{\text{internal}}+C_{\text{leaf}}\\
&=n\log_2 n+dn.
\end{aligned}
\]

Hence:

\[
\boxed{
T(n)=n\log_2 n+dn.
}
\]

With nonnegative constant \(d\), the \(n\log n\) term dominates when \(n\) is sufficiently large:

\[
\boxed{
T(n)=\Theta(n\log n).
}
\]

The recursion tree not only yields the result. It also explains the origin of the two components:

- \(n\log n\): total work across internal levels.
- \(dn\): total cost of handling base cases.

## 10. Method 2: substitution

The substitution method typically begins with a guess for the solution's form, then uses induction to prove it.

The name “substitution” comes from substituting the inductive hypothesis into the right-hand side of the recurrence.

For the recurrence:

\[
T(n)=2T(n/2)+n,
\]

we guess:

\[
T(n)=\Theta(n\log n).
\]

To prove \(\Theta\) notation, both sides must be proved:

\[
T(n)=O(n\log n)
\]

and:

\[
T(n)=\Omega(n\log n).
\]

An upper bound alone does not suffice to conclude \(\Theta\). Likewise, a lower bound alone does not suffice.

## 11. Proving the upper bound by induction

We want to prove there exists a constant \(C>0\) such that:

\[
T(n)\leq Cn\log_2 n
\]

for all sufficiently large powers of 2.

Because \(\log_2 1=0\), this bound form is inconvenient to use directly at \(n=1\). We can choose \(n=2\) as the base case and prove for \(n\geq2\).

### Step 1: base case

From the recurrence:

\[
T(2)=2d+2.
\]

We need:

\[
2d+2\leq C\cdot2\log_2 2=2C.
\]

This holds if:

\[
C\geq d+1.
\]

### Step 2: inductive hypothesis

Assume for size \(n/2\):

\[
T(n/2)\leq C\frac n2\log_2(n/2).
\]

### Step 3: substitute into the recurrence

We have:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\leq2\left(C\frac n2\log_2(n/2)\right)+n\\
&=Cn\log_2(n/2)+n.
\end{aligned}
\]

Since:

\[
\log_2(n/2)=\log_2 n-1,
\]

we obtain:

\[
\begin{aligned}
T(n)
&\leq Cn(\log_2 n-1)+n\\
&=Cn\log_2 n-(C-1)n.
\end{aligned}
\]

If \(C\geq1\), we get:

\[
T(n)\leq Cn\log_2 n.
\]

Choose \(C\geq\max(1,d+1)\) to satisfy both the base case and the inductive step simultaneously.

It follows that:

\[
\boxed{T(n)=O(n\log n).}
\]

## 12. Proving the lower bound by induction

Now we need to prove there exists \(c>0\) such that:

\[
T(n)\geq cn\log_2 n.
\]

We can choose \(c=1\) in this recurrence because \(d\geq0\).

### Step 1: base case

For \(n=2\):

\[
T(2)=2d+2\geq2.
\]

On the other hand:

\[
2\log_2 2=2.
\]

Thus:

\[
T(2)\geq2\log_2 2.
\]

### Step 2: inductive hypothesis

Assume:

\[
T(n/2)\geq\frac n2\log_2(n/2).
\]

### Step 3: substitute into the recurrence

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\geq2\left(\frac n2\log_2(n/2)\right)+n\\
&=n(\log_2 n-1)+n\\
&=n\log_2 n.
\end{aligned}
\]

Therefore:

\[
\boxed{T(n)=\Omega(n\log n).}
\]

Combining both sides:

\[
T(n)=O(n\log n)
\quad\text{and}\quad
T(n)=\Omega(n\log n),
\]

yields:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

## 13. Why must both sides be proved?

Asymptotic notation describes bounding relations between two functions.

- \(O(g(n))\): there is a sufficiently large upper-bounding constant.
- \(\Omega(g(n))\): there is a positive lower-bounding constant.
- \(\Theta(g(n))\): both upper and lower bounds hold simultaneously.

For this problem, proving only:

\[
T(n)\leq Cn\log n
\]

merely states the algorithm does not grow faster than a constant times \(n\log n\). It does not rule out the possibility that actual running time is only \(\Theta(n)\).

The lower bound:

\[
T(n)\geq cn\log n
\]

rules out growth slower than order \(n\log n\).

By pairing both bounds, we pin down the exact order of growth up to constant factors.

## 14. Substitution when the guess is not tight enough

A common mistake is choosing an inductive hypothesis that is too weak or too tight.

For example, if one tries to prove:

\[
T(n)\leq Cn\log n+D,
\]

then the constant \(D\) can make the inductive step awkward or unnecessary.

Conversely, if one guesses:

\[
T(n)\leq Cn
\]

and substitutes into the recurrence:

\[
T(n)\leq2C(n/2)+n=(C+1)n.
\]

We do not recover \(Cn\) with the same \(C\). This indicates the linear guess does not fit.

If the inductive step fails to close, check:

- Is the guessed growth order right?
- Is the base case chosen sensibly?
- Does a lower-order term need to be added to absorb leftovers?
- Is the constant in the hypothesis large enough?
- Is a looser bound being used than necessary?

Substitution is a proof method, not a mechanical algebraic rule.

## 15. Method 3: Master theorem

The Master theorem provides a quick classification for a family of divide-and-conquer recurrences.

Standard form:

\[
\boxed{
T(n)=aT(n/b)+f(n)
}
\]

with \(a\geq1\), \(b>1\), and the corresponding regularity conditions of the theorem version used.

The central comparison quantity is:

\[
\boxed{
n^{\log_b a}.
}
\]

This represents the aggregate scale of subproblems at the leaf level.

We compare \(f(n)\), the non-recursive work at one node, against \(n^{\log_b a}\).

The three classic cases can be stated more precisely as follows, for a constant \(\varepsilon>0\):

1. If \(f(n)=O(n^{\log_b a-\varepsilon})\), then \(T(n)=\Theta(n^{\log_b a})\): aggregate cost at the leaves dominates.
2. If \(f(n)=\Theta(n^{\log_b a}\log^k n)\) with \(k\geq0\), then \(T(n)=\Theta(n^{\log_b a}\log^{k+1}n)\): levels contribute in a logarithmically balanced way.
3. If \(f(n)=\Omega(n^{\log_b a+\varepsilon})\) and satisfies the regularity condition \(a f(n/b)\leq c f(n)\) for some constant \(c<1\) when \(n\) is sufficiently large, then \(T(n)=\Theta(f(n))\): non-recursive cost at upper levels dominates.

Extended versions of the theorem can cover additional logarithmic forms or more complex \(f(n)\). Always check the exact version being applied.

## 16. Identifying Master parameters for the current recurrence

We have:

\[
T(n)=2T(n/2)+n.
\]

Matching against the standard form:

\[
T(n)=aT(n/b)+f(n),
\]

we obtain:

\[
a=2,\qquad b=2,\qquad f(n)=n.
\]

Compute the watershed term:

\[
n^{\log_b a}
=
n^{\log_2 2}
=
n.
\]

Therefore:

\[
f(n)=n=\Theta(n^{\log_b a}).
\]

Both quantities have the same order.

We are in case 2 of the Master theorem with \(k=0\), because:

\[
f(n)=\Theta(n^{\log_b a}\log^0 n).
\]

Result:

\[
\begin{aligned}
T(n)
&=\Theta(n^{\log_b a}\log^{k+1}n)\\
&=\Theta(n^1\log n).
\end{aligned}
\]

Thus:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

## 17. Understanding the intuition of case 2

In this recurrence:

\[
a=2,\quad b=2.
\]

The node count at level \(i\) is \(2^i\). Each node size is \(n/2^i\). Cost at one node is proportional to size.

Total cost at level \(i\):

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Because every level has total cost of the same order \(n\), and there are \(\Theta(\log n)\) levels, total work is:

\[
\Theta(n)\cdot\Theta(\log n)
=
\Theta(n\log n).
\]

That is the intuition behind the balanced case: no single level completely dominates; many levels contribute significantly.

The Master theorem summarizes the conclusion that the recursion tree revealed by summing level costs.

## 18. Three methods yield the same result

| Method | Main step | Result | Strength |
|---|---|---|---|
| Recursion tree | Count nodes and sum costs by level | \(n\log n+dn\) | Clearly reveals cost sources |
| Substitution | Guess bound then prove by induction | \(\Theta(n\log n)\) | Proves upper and lower bounds |
| Master | Compare \(f(n)\) with \(n^{\log_b a}\) | \(\Theta(n\log n)\) | Fast, systematic for standard form |

The three methods do not compete with each other. They complement one another:

- Use trees to understand structure and form guesses.
- Use substitution to prove results.
- Use Master for quick classification when the recurrence satisfies conditions.

If the three methods give different results, re-check level counting, the \(f(n)\) term, base conditions, or theorem applicability conditions.

## 19. Verifying via exact solution by change of variables

Beyond the three main methods, we can verify the recurrence via a change of variables.

Set:

\[
n=2^k
\]

and:

\[
S(k)=T(2^k).
\]

The recurrence becomes:

\[
S(k)=2S(k-1)+2^k.
\]

Divide both sides by \(2^k\):

\[
\frac{S(k)}{2^k}
=
\frac{S(k-1)}{2^{k-1}}+1.
\]

Set:

\[
U(k)=\frac{S(k)}{2^k}.
\]

We obtain:

\[
U(k)=U(k-1)+1.
\]

With \(U(0)=T(1)=d\):

\[
U(k)=d+k.
\]

Substitute back:

\[
S(k)=2^k(d+k).
\]

Since \(2^k=n\) and \(k=\log_2 n\):

\[
\boxed{
T(n)=n(d+\log_2 n).
}
\]

The result matches the total cost from the recursion tree. This provides an additional algebraic check, especially useful when a recurrence can be normalized via variable substitution.

## 20. Example: changing one term to select the Master case

To see why choosing the right case matters, compare three recurrences sharing the same two subproblems:

### Case A

\[
T(n)=2T(n/2)+1.
\]

We have \(f(n)=\Theta(1)\), polynomially smaller than \(n^{\log_2 2}=n\).

Result by case 1:

\[
T(n)=\Theta(n).
\]

### Case B

\[
T(n)=2T(n/2)+n.
\]

We have \(f(n)=\Theta(n)\), of the same order as \(n^{\log_2 2}=n\).

Result by case 2:

\[
T(n)=\Theta(n\log n).
\]

### Case C

\[
T(n)=2T(n/2)+n^2.
\]

We have \(f(n)=n^2\), polynomially larger than \(n\). The regularity condition holds because:

\[
2f(n/2)=2(n/2)^2=\frac12n^2.
\]

We can choose \(c=1/2<1\), so case 3 applies:

\[
T(n)=\Theta(n^2).
\]

Summary table:

| Recurrence | Comparison with \(n^{\log_b a}=n\) | Result |
|---|---|---|
| \(2T(n/2)+1\) | \(f(n)\) smaller | \(\Theta(n)\) |
| \(2T(n/2)+n\) | Same order | \(\Theta(n\log n)\) |
| \(2T(n/2)+n^2\) | \(f(n)\) larger, regular | \(\Theta(n^2)\) |

Changing only the non-recursive work shifted total time from linear to \(n\log n\) and then to quadratic.

## 21. When does the Master theorem not apply directly?

The basic Master theorem applies only to the form:

\[
T(n)=aT(n/b)+f(n)
\]

with a fixed number of subproblems and fixed size-reduction ratio under the standard model.

Several forms do not fit directly:

### Unequal subproblem sizes

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

The two child sizes differ. One can use a recursion tree, the Akra–Bazzi theorem, or another method depending on conditions.

### Subproblem count varying with n

\[
T(n)=\lceil\log n\rceil T(n/2)+n.
\]

The subproblem count coefficient is no longer constant.

### Multiple recurrences with different reduction rates

\[
T(n)=T(n/2)+T(n/4)+n.
\]

Does not match a single \(a\) and a single \(b\).

### Irregular non-recursive function

If \(f(n)\) oscillates strongly or has intervals of increase/decrease violating the theorem version's conditions, do not force it into a case.

In these situations, recursion trees, substitution, Akra–Bazzi, linear recurrences, or other summation methods may be more suitable.

## 22. Regularity condition is not always needed

In the classic Master version:

- Case 1 requires \(f(n)=O(n^{\log_b a-\varepsilon})\) for some \(\varepsilon>0\).
- Case 2 requires \(f(n)=\Theta(n^{\log_b a}\log^k n)\) with \(k\geq0\).
- Case 3 requires \(f(n)=\Omega(n^{\log_b a+\varepsilon})\) for some \(\varepsilon>0\), together with the regularity condition.

The regularity condition typically takes the form:

\[
a f(n/b)\leq c f(n)
\]

for some constant \(c<1\), for sufficiently large \(n\).

For the recurrence under study, we use case 2. There is no need to verify case 3's regularity condition.

A common mistake is trying to check the regularity condition for every recurrence, then wrongly concluding case 2 does not apply when that condition fails. Always check the exact condition of the case being used.

## 23. Handling floors, ceilings, and non-powers of 2

In real algorithms, subproblem sizes may be:

\[
\lfloor n/2\rfloor
\quad\text{or}\quad
\lceil n/2\rceil.
\]

The recurrence may be written:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+n.
\]

The tree no longer has all leaves at the exact same depth, yet the height remains \(\Theta(\log n)\). Total work at each level can still be bounded by \(\Theta(n)\) if child sizes partition the parent's size and non-recursive cost is linear.

Thus the result remains:

\[
T(n)=\Theta(n\log n)
\]

in this standard model.

Assuming \(n\) is a power of 2 makes calculations easier to present and yields exact formulas. With floors and ceilings, inequalities are typically needed to prove asymptotic bounds.

## 24. Reading a recursion tree by total size

A general way to compute level cost is:

\[
C_i=(\text{number of nodes at level }i)
\times
(\text{cost per node at level }i).
\]

Do not count only nodes while forgetting per-node cost.

For the recurrence under study:

\[
C_i=2^i\cdot f(n/2^i).
\]

Since \(f(x)=x\):

\[
C_i=2^i\cdot\frac{n}{2^i}=n.
\]

For a different recurrence, \(C_i\) may:

- Increase by level.
- Decrease by level.
- Stay constant by level.

This trait helps predict which level dominates:

- If level cost increases toward the leaves, lower levels can dominate.
- If level cost decreases toward the leaves, the top level can dominate.
- If level cost stays roughly constant, the number of levels usually introduces a \(\log n\) factor.

This is the intuition behind the three basic cases of the Master theorem.

## 25. Workflow for solving a new recurrence three ways

The following sequence can be used:

1. Write down the exact recurrence and base conditions.
2. Specify the domain of \(n\), such as \(n=2^k\), or handle floors and ceilings.
3. Identify the number of subproblems and each subproblem's size.
4. Draw the first few levels of the recursion tree.
5. Find the node count at level \(i\).
6. Compute the size and cost of each node.
7. Sum costs by level and find tree height.
8. Compute leaf cost.
9. Guess the form of the solution.
10. Use substitution to prove the upper bound.
11. Use substitution to prove the lower bound.
12. Cross-check with the Master case if the recurrence fits.
13. Verify the conditions of the chosen case.
14. Substitute the result back into the recurrence or use change of variables to check.
15. State assumptions and conclusions using \(O\), \(\Omega\), or \(\Theta\) notation.

Not every problem requires writing all three full solutions in a final report. However, when learning or checking a new solution, working through all three helps catch mistakes and build intuition.

## 26. Pseudocode simulating the recursion tree

One can simulate the recurrence structure by summing work at each node.

~~~text
totalWork(n):
    if n == 1:
        return d

    return n
           + totalWork(n / 2)
           + totalWork(n / 2)
~~~

This pseudocode directly models the recurrence. If implemented with true recursion, it constructs the exact tree with \(2T(n/2)\) calls.

To compute only total cost per level, one can use:

~~~text
levelCosts(n):
    level = 0
    while n / 2^level > 1:
        nodes = 2^level
        subproblemSize = n / 2^level
        costPerNode = subproblemSize
        levelCost = nodes * costPerNode

        report(level, nodes, subproblemSize, levelCost)
        level = level + 1

    leaves = n
    leafCost = leaves * d
    report("leaves", leaves, 1, leafCost)
~~~

When \(n\) is a power of 2, the printed table has:

- Node count at level \(i\): \(2^i\).
- Size of each node: \(n/2^i\).
- Level cost: \(n\).
- Leaf count: \(n\).
- Total leaf cost: \(dn\).

This is a learning support tool. In asymptotic analysis, one does not need to execute the actual tree; level formulas suffice to compute the sum.

## 27. Worksheet table when solving by hand

A table helps avoid confusion:

| Level \(i\) | Node count \(2^i\) | Size per node \(n/2^i\) | Cost per node | Total level cost |
|---:|---:|---:|---:|---:|
| 0 | 1 | \(n\) | \(n\) | \(n\) |
| 1 | 2 | \(n/2\) | \(n/2\) | \(n\) |
| 2 | 4 | \(n/4\) | \(n/4\) | \(n\) |
| 3 | 8 | \(n/8\) | \(n/8\) | \(n\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(n/2^i\) | \(n\) |
| \(\log_2 n\) | \(n\) | 1 | \(d\) | \(dn\) |

This table cleanly separates internal levels from the leaf level. Do not add \(n\) at the leaf level because at the leaves we use base cost \(d\), with no remaining non-recursive cost \(f(n)=n\) under the defined model.

## 28. Comparing difficulty and purpose of the three methods

### Recursion tree

Suitable when you want to understand:

- How many calls exist at each level?
- How much does each level cost?
- How deep is the tree?
- Is leaf cost significant?

Its weakness is that the tree can be hard to sum if subproblem counts are uneven or levels have complex structure.

### Substitution

Suitable when you need to:

- Prove upper and lower bounds.
- Handle recurrences not in Master form.
- Verify a specific guess.
- Adjust the inductive hypothesis to absorb lower-order terms.

Its weakness is requiring an upfront guess of solution form and finding matching constants.

### Master theorem

Suitable when the recurrence fits the standard form and \(f(n)\) satisfies the conditions of a case.

Its strength is speed and easy repeatability.

Its limitation is that it does not cover all recurrences. Applying the wrong case can give an incorrect conclusion even though plugging numbers into the formula looks plausible.

## 29. Common mistakes

- **Confusing node count with per-node size.** At level \(i\), there are \(2^i\) nodes, each of size \(n/2^i\).
- **Forgetting to multiply node count by per-node cost.** Level cost is the sum over all nodes at that level.
- **Miscounting levels.** There are \(\log_2 n\) internal levels plus one leaf level.
- **Forgetting leaf cost.** The tree has \(n\) leaves, each costing \(d\).
- **Adding leaf cost as if \(f(1)=1\) still applied.** By the given recurrence, at size 1 we use \(T(1)=d\).
- **Confusing \(f(n)\) with \(T(n)\).** \(f(n)\) excludes the cost of subproblems.
- **Proving only an upper bound and concluding \(\Theta\).** A lower bound is also needed.
- **Choosing an inductive constant that fails the base case.** The starting point must be checked separately.
- **Guessing \(O(n)\) because each call only does linear work.** Total call count and levels must also be accounted for.
- **Applying Master when subproblem sizes are unequal.** Standard form requires matching structure.
- **Using case 3 without checking the regularity condition.** The inequality must be verified for some \(c<1\).
- **Checking case 3's regularity condition while using case 2.** Conditions must match the chosen case.
- **Ignoring logarithm base in exact calculations.** \(\log_2 n\) matches the halving assumption; changing base only changes a constant factor in asymptotic notation.
- **Treating results from a few small values as proof.** Plugging in numbers helps guess and verify, while proof requires general reasoning.

## 30. Self-check

### Question 1

For \(T(n)=2T(n/2)+n\), how many nodes are at level \(i\) and what is the size of each node?

**Answer:** There are \(2^i\) nodes; each node has size \(n/2^i\).

### Question 2

What is the total non-recursive cost at each internal level?

**Answer:** \(2^i(n/2^i)=n\).

### Question 3

How many internal levels and how many leaves does the tree have?

**Answer:** There are \(\log_2 n\) internal levels, from 0 to \(\log_2 n-1\), and \(n\) leaves at level \(\log_2 n\).

### Question 4

What is the total leaf cost if \(T(1)=d\)?

**Answer:** There are \(n\) leaves, each costing \(d\), so the total is \(dn\).

### Question 5

When proving the upper bound by substitution, why choose \(C\geq1\)?

**Answer:** After substituting the inductive hypothesis, we obtain \(Cn\log n-(C-1)n\). The condition \(C\geq1\) ensures the expression does not exceed \(Cn\log n\).

### Question 6

For the recurrence under study, what are the Master parameters and which case does it belong to?

**Answer:** \(a=2\), \(b=2\), \(f(n)=n\), \(n^{\log_b a}=n\). This is case 2 because \(f(n)=\Theta(n^{\log_b a})\), giving \(\Theta(n\log n)\).

### Question 7

Why cannot basic Master be used directly for \(T(n)=T(n/3)+T(2n/3)+n\)?

**Answer:** The two subproblems have different sizes, so there is no single factor \(b\) to write \(aT(n/b)+f(n)\). Another method such as recursion trees or a more fitting theorem must be used.

### Question 8

If only \(T(n)=O(n\log n)\) is proved, is that enough to conclude \(T(n)=\Theta(n\log n)\)?

**Answer:** Not yet. One must also prove \(T(n)=\Omega(n\log n)\).

## Conclusion

For the recurrence \(T(n)=2T(n/2)+n\), the recursion tree shows each internal level costs \(n\), with \(\log_2 n\) levels and \(n\) leaves, so the exact total is \(n\log_2 n+dn\). Substitution confirms the result by induction: upper bound \(O(n\log n)\) and lower bound \(\Omega(n\log n)\), yielding \(\Theta(n\log n)\). The Master theorem gives the same conclusion upon identifying \(a=2\), \(b=2\), \(f(n)=n\), and \(n^{\log_b a}=n\), which is case 2. The three methods play complementary roles: trees help understand structure, substitution supplies proof, and Master quickly classifies recurrences of the right form. When solving a new recurrence, determine base conditions, count nodes and levels accurately, add leaf costs, prove both bounds, and apply theorems only when their conditions are satisfied.
