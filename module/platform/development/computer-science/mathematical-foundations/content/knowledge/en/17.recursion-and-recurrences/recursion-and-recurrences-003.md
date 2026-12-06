# Solving recurrences by iterative substitution

A recursive algorithm usually solves a problem of size `n` by calling itself on smaller subproblems. To analyze its running time, we describe the cost using a **recurrence relation**. Solving a recurrence by iterative substitution is a method of repeatedly substituting the expression on the right-hand side, recognizing the emerging pattern, and continuing until reaching the base case.

This method turns a recursive definition into a sum of costs at each step or each level. After expanding, we can use arithmetic sums, geometric sums, and asymptotic bounds to find a closed-form formula or growth order. This is the bridge between recursion, series summation, and algorithm analysis in the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module.

## 1. Recurrence equations and base cases

A recurrence equation defines a sequence or function in terms of its values at other inputs. For example:

\[
T(n)=T(n-1)+3,\qquad T(1)=2.
\]

The rule states that to compute `T(n)`, we take the previous value `T(n-1)` and add 3. The value `T(1)=2` is the **base case**, which uniquely determines the sequence.

In algorithm analysis, `T(n)` is usually the number of operations or running time for an input of size `n`. A recurrence needs sufficient information:

- **Recurrence relation:** how `T(n)` is expressed in terms of smaller values.
- **Base case:** the value at a small size where the recursion stops.
- **Domain of `n`:** usually positive integers; must be stated clearly when using `n/2`, `n-1`, or divisions with rounding.

Without a base case, multiple sequences often satisfy the same recurrence relation. Therefore, one cannot solve exactly from the recursive formula alone while ignoring the initial value.

## 2. Idea of iterative substitution

Iterative substitution (*iteration* or *repeated substitution*) consists of these steps:

1. Rewrite the recurrence by expanding `T(n)` according to its definition.
2. Continue substituting the remaining `T` calls.
3. Observe the new terms appearing and conjecture a formula after `k` expansions.
4. Determine `k` so that the argument reaches the base case.
5. Substitute the base case into the general formula.
6. Simplify the sum and determine the closed-form formula or growth order.
7. Substitute the result back into the original recurrence to verify.

The key point is to expand all the way to the base case. An expression still containing `T(n-k)` is not yet a complete solution if `k` has not been determined and the base value has not been substituted.

## 3. Recurrence decreasing by one with constant cost

Consider:

\[
T(n)=T(n-1)+c,\qquad T(1)=d,
\]

where `c,d` are constants.

Expand:

\[
\begin{aligned}
T(n)&=T(n-1)+c\\
&=T(n-2)+c+c\\
&=T(n-3)+3c\\
&\ \vdots\\
&=T(n-k)+kc.
\end{aligned}
\]

For the argument to reach 1, choose `k=n-1`. Then:

\[
T(n)=T(1)+(n-1)c=d+(n-1)c.
\]

If `c>0`, we have:

\[
\boxed{T(n)=\Theta(n).}
\]

**Example:** `T(n)=T(n-1)+4`, `T(1)=3`. Then:

\[
T(n)=3+4(n-1)=4n-1.
\]

Each step adds only a fixed amount of work, but there are `n-1` steps so the total cost grows linearly.

## 4. Recurrence decreasing by one with n-dependent cost

Consider:

\[
T(n)=T(n-1)+n,\qquad T(1)=1.
\]

Expand a few steps:

\[
\begin{aligned}
T(n)&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=T(n-3)+(n-2)+(n-1)+n\\
&\ \vdots\\
&=T(1)+2+3+\cdots+n.
\end{aligned}
\]

Since `T(1)=1`, we obtain:

\[
T(n)=1+2+\cdots+n=\frac{n(n+1)}2.
\]

Therefore:

\[
\boxed{T(n)=\Theta(n^2).}
\]

This example shows that the number of recursive steps is linear, yet the cost at each step is not constant. We cannot merely count the number of recursive calls; we must sum the costs incurred at all steps.

More generally, if:

\[
T(n)=T(n-1)+f(n),\qquad T(1)=d,
\]

then expansion gives:

\[
\boxed{T(n)=d+\sum_{i=2}^{n}f(i).}
\]

Solving the recurrence now becomes evaluating the sum of the sequence `f(i)`.

## 5. Halving recurrence with constant cost

Consider the simple case when `n` is a power of 2:

\[
T(n)=T(n/2)+c,\qquad T(1)=d.
\]

Expand:

\[
\begin{aligned}
T(n)&=T(n/2)+c\\
&=T(n/4)+2c\\
&=T(n/8)+3c\\
&\ \vdots\\
&=T(n/2^k)+kc.
\end{aligned}
\]

The process stops when `n/2^k=1`, i.e.,

\[
2^k=n\quad\Rightarrow\quad k=\log_2 n.
\]

Substitute the base case:

\[
T(n)=T(1)+c\log_2 n=d+c\log_2 n.
\]

For `c>0`:

\[
\boxed{T(n)=\Theta(\log n).}
\]

This is a common pattern when each step processes only a single subproblem of half the size and performs a constant amount of additional work.

## 6. Recurrence with multiple subproblems and constant cost

Consider:

\[
T(n)=2T(n/2)+1,\qquad T(1)=d,
\]

with `n=2^k`.

Expand:

\[
\begin{aligned}
T(n)&=2T(n/2)+1\\
&=2\left(2T(n/4)+1\right)+1\\
&=4T(n/4)+3\\
&=8T(n/8)+7\\
&\ \vdots\\
&=2^kT(n/2^k)+(2^k-1).
\end{aligned}
\]

When `k=log₂n`, the argument reaches 1 and `2^k=n`:

\[
T(n)=nT(1)+n-1=nd+n-1.
\]

Hence:

\[
\boxed{T(n)=\Theta(n).}
\]

Even though each call creates two child calls, the total number of nodes at the final level is only proportional to `n`; the sum of constant costs across all nodes is also proportional to `n`.

## 7. Halving recurrence with linear cost

Consider:

\[
T(n)=2T(n/2)+n,\qquad T(1)=d,
\]

with `n=2^k`.

Expand:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
&=2\left(2T(n/4)+n/2\right)+n\\
&=4T(n/4)+2n\\
&=8T(n/8)+3n\\
&\ \vdots\\
&=2^kT(n/2^k)+kn.
\end{aligned}
\]

In each expansion, the total newly added cost is `n`: there are `2^j` subproblems of size `n/2^j`, each paying cost `n/2^j`, so the total at that level is:

\[
2^j\cdot\frac{n}{2^j}=n.
\]

Set `k=log₂n`:

\[
T(n)=nT(1)+n\log_2n.
\]

Therefore:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

This is the classic recurrence of many divide-and-conquer algorithms, where each level performs `Θ(n)` total work and there are `Θ(log n)` levels.

## 8. Halving recurrence with quadratic cost

Consider:

\[
T(n)=2T(n/2)+n^2,\qquad T(1)=d.
\]

Expand a few times:

\[
\begin{aligned}
T(n)&=2T(n/2)+n^2\\
&=4T(n/4)+2(n/2)^2+n^2\\
&=4T(n/4)+\frac{n^2}{2}+n^2\\
&=8T(n/8)+\frac{n^2}{4}+\frac{n^2}{2}+n^2.
\end{aligned}
\]

After `k` times:

\[
T(n)=2^kT(n/2^k)+n^2\sum_{j=0}^{k-1}\left(\frac12\right)^j.
\]

With `k=log₂n`, we have `2^k=n` and:

\[
\sum_{j=0}^{k-1}\left(\frac12\right)^j
=\frac{1-(1/2)^k}{1-1/2}<2.
\]

Thus the cost sum part does not exceed `2n²`, while the first level already has cost `n²`. Hence:

\[
\boxed{T(n)=\Theta(n^2).}
\]

In this recurrence, the cost at upper levels is larger than at deeper levels by a decreasing geometric progression; the sum is dominated by the cost at the first level.

## 9. General expansion formula for `aT(n/b)+f(n)`

Consider the recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

where `a` is the number of subproblems, `b>1` is the size-reduction factor, and assume temporarily `n=b^k` to avoid handling rounding.

Expand:

\[
\begin{aligned}
T(n)
&=a\left(aT(n/b^2)+f(n/b)\right)+f(n)\\
&=a^2T(n/b^2)+a f(n/b)+f(n)\\
&=a^3T(n/b^3)+a^2f(n/b^2)+a f(n/b)+f(n).
\end{aligned}
\]

After `k` times:

\[
\boxed{
T(n)=a^kT(n/b^k)
+\sum_{j=0}^{k-1}a^j f(n/b^j).
}
\]

When `k=log_b n`, the argument reaches 1:

\[
\boxed{
T(n)=a^{\log_b n}T(1)
+\sum_{j=0}^{\log_b n-1}a^j f\left(\frac{n}{b^j}\right).
}
\]

The identity `a^{log_b n}=n^{log_b a}` shows that the cost at the leaves has scale `n^{log_b a}`. The remaining sum adds the costs of all internal levels.

This is the most important expansion formula for divide-and-conquer recurrences with the same number of subproblems and the same size-reduction ratio at every step.

## 10. Comparing costs across levels via geometric series

A common case is:

\[
T(n)=aT(n/b)+n^d,
\]

with `a≥1`, `b>1`, `d>0` fixed, and `n=b^k`.

Substitute `f(n)=n^d` into the expansion formula:

\[
\begin{aligned}
T(n)
&=a^kT(1)+\sum_{j=0}^{k-1}a^j\left(\frac{n}{b^j}\right)^d\\
&=a^kT(1)+n^d\sum_{j=0}^{k-1}\left(\frac{a}{b^d}\right)^j.
\end{aligned}
\]

The last sum is a geometric series with ratio `r=a/b^d`. We examine three cases.

### Case 1: `a < b^d`

Then `0<r<1`. The geometric sum is bounded by a constant:

\[
\sum_{j=0}^{k-1}r^j=\Theta(1).
\]

The sum part of the cost is `Θ(n^d)`. At the same time `a^k=n^{log_b a}` and `log_b a<d`, so the cost at the leaves has lower order. Therefore:

\[
\boxed{T(n)=\Theta(n^d).}
\]

### Case 2: `a = b^d`

Then `r=1`, and each level contributes the same amount `n^d`. There are `k=log_b n` levels:

\[
\sum_{j=0}^{k-1}1=k=\Theta(\log n).
\]

It follows that:

\[
\boxed{T(n)=\Theta(n^d\log n).}
\]

### Case 3: `a > b^d`

Then `r>1`. The geometric sum has order `Θ(r^k)`. We have:

\[
n^d r^k=n^d\left(\frac{a}{b^d}\right)^{\log_b n}
=n^{\log_b a}.
\]

The cost at the leaves also has order `a^k=n^{log_b a}`. Hence:

\[
\boxed{T(n)=\Theta(n^{\log_b a}).}
\]

These three cases are a direct derivation of a familiar form of the Master theorem from iterative substitution. The hypotheses on `f(n)` and the recurrence form must be checked before applying it; this conclusion should not be used for arbitrary recurrences.

## 11. Examples applying the three cases

| Recurrence | Comparison | Result |
|---|---|---|
| `T(n)=2T(n/2)+n²` | `a=2 < b^d=4` | `Θ(n²)` |
| `T(n)=2T(n/2)+n` | `a=2 = b^d=2` | `Θ(n log n)` |
| `T(n)=4T(n/2)+n` | `a=4 > b^d=2` | `Θ(n²)` |

The third example has four subproblems, each of half the size. The number of leaves grows to `4^{log₂n}=n²`, so the cost at the leaves is already quadratic and dominates the sum.

## 12. First-order recurrence with a multiplicative coefficient

Not every recurrence reduces size by division. Consider:

\[
T(n)=aT(n-1)+c,\qquad T(1)=d.
\]

Expand:

\[
\begin{aligned}
T(n)&=aT(n-1)+c\\
&=a(aT(n-2)+c)+c\\
&=a^2T(n-2)+ac+c\\
&=a^3T(n-3)+a^2c+ac+c\\
&\ \vdots\\
&=a^{n-1}T(1)+c\sum_{j=0}^{n-2}a^j.
\end{aligned}
\]

If `a≠1`, the geometric sum gives:

\[
\boxed{T(n)=a^{n-1}d+c\frac{a^{n-1}-1}{a-1}.}
\]

If `a=1`, we have:

\[
\boxed{T(n)=d+c(n-1).}
\]

For `a>1` and non-negative `c,d`, the cost usually grows exponentially as `Θ(a^n)` if the coefficient of the exponential term is nonzero. For `0≤a<1`, the power part decreases and the sum may be bounded. One must examine signs and initial values before concluding the growth order.

## 13. Checking formulas by substitution and induction

Iterative substitution helps guess a formula; mathematical induction can verify that formula.

Consider:

\[
T(n)=T(n-1)+n,\qquad T(1)=1.
\]

We guess:

\[
T(n)=\frac{n(n+1)}2.
\]

**Base case:** for `n=1`, both sides equal 1.

**Inductive step:** assume the formula holds at `n-1`:

\[
T(n-1)=\frac{(n-1)n}{2}.
\]

By the recurrence:

\[
\begin{aligned}
T(n)&=T(n-1)+n\\
&=\frac{(n-1)n}{2}+n\\
&=\frac{n(n+1)}2.
\end{aligned}
\]

Thus the formula holds for all `n≥1`.

This process separates two tasks: expanding to find a candidate form, then using induction to prove the candidate satisfies the recurrence and base case.

## 14. Handling rounding bounds and non-power sizes

The expansions above used `n=b^k` for neat expressions. In real algorithms, the size may not be divisible by `b`. Then the recurrence usually takes the form:

\[
T(n)=aT(\lceil n/b\rceil)+f(n)
\]

or:

\[
T(n)=aT(\lfloor n/b\rfloor)+f(n).
\]

The number of levels is still typically of order `Θ(log_b n)` when the size decreases by a fixed ratio each time. However, an exact formula may require separate treatment of `floor`, `ceiling`, stopping conditions, and small sizes.

For example, if each step replaces `n` with `⌈n/2⌉`, the number of steps to reach 1 is still `⌈log₂ n⌉`. Therefore, for the recurrence `T(n)=T(⌈n/2⌉)+c`, we still have `T(n)=Θ(log n)`.

Rounding symbols should not be dropped when an exact formula is needed. They usually do not change the asymptotic order in standard balanced divide-and-conquer recurrences, but they can affect values at specific sizes.

## 15. Linear recursion and the Fibonacci sequence

A familiar recurrence example is the Fibonacci sequence:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}.
\]

Expand a few terms:

\[
0,1,1,2,3,5,8,13,\ldots
\]

This is a second-order linear recurrence, because the new value depends on two previous values. It can be solved using the characteristic equation:

\[
r^2-r-1=0,
\]

which has two roots:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

With the given initial conditions, the closed-form formula is:

\[
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}.
\]

Since `|ψ|<1` and `φ>1`, we have `F_n=Θ(φ^n)`. This example illustrates that for recurrences of order higher than one, expanding a few steps helps recognize the structure, while finding a general formula may require additional methods such as the characteristic equation.

## 16. Applications to recursive algorithm analysis

### Binary search

Each step keeps only half of the data and does a constant amount of extra work:

\[
T(n)=T(n/2)+\Theta(1).
\]

Expansion creates `Θ(log n)` levels, each with constant cost, so:

\[
T(n)=\Theta(\log n).
\]

### Merge sort

Merge sort splits the data into two halves, sorts recursively, and merges the two halves in linear time:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Each level has total cost `Θ(n)` and there are `Θ(log n)` levels, so:

\[
T(n)=\Theta(n\log n).
\]

### Traversing a full binary tree

If each node is processed in constant time and the algorithm visits every node, the time is proportional to the number of nodes. For a full binary tree of height `h`, the number of nodes is:

\[
1+2+4+\cdots+2^h=2^{h+1}-1.
\]

If the input size is measured by the number of nodes `n`, the time is `Θ(n)`. If measured by height `h`, the number of nodes is `Θ(2^h)`. One must clearly state which quantity the input variable measures.

## 17. Common mistakes

**Stopping expansion too early.** An expression still containing `T(n/2^k)` is not yet a complete solution. One must solve the equation to find `k` when the argument reaches the base case.

**Forgetting the base case.** Two identical recurrences with different initial values can yield different formulas. The exact base value must be substituted.

**Miscounting the number of levels.** For `T(n)=T(n/2)+c`, the number of levels is `log₂n` when `n` is a power of 2; for arbitrary `n`, `⌈log₂n⌉` or a corresponding rounded expression is usually needed.

**Dropping the subproblem-count factor.** `T(n)=2T(n/2)+f(n)` has a different number of nodes per level than `T(n)=T(n/2)+f(n)`. The factor of 2 must not be dropped during expansion.

**Summing level costs inaccurately.** At level `j`, one must multiply the cost per subproblem by the number of subproblems at that level. For `aT(n/b)+f(n)`, the number of subproblems is `a^j` and the size of each is `n/b^j`.

**Confusing decreasing and increasing geometric sums.** Check the ratio `r=a/b^d`: if `r<1`, the sum is bounded; if `r=1`, the sum is proportional to the number of levels; if `r>1`, deeper levels dominate.

**Applying a formula when assumptions fail.** A formula for `n=b^k` is not automatically exact when floor/ceiling is present. State the domain and rounding clearly.

**Using a closed-form formula without checking.** Substituting the formula into the recurrence and checking the base case by induction detects wrong coefficients or wrong summation bounds.

## 18. Procedure for solving recurrences by iterative substitution

1. **Write the complete recurrence:** identify the number of subproblems, the size of each subproblem, the work outside recursive calls, and the base case.
2. **Expand 2–3 steps:** write intermediate expressions to see the coefficients and term pattern.
3. **Conjecture the form after `k` steps:** check the number of child calls and accumulated cost.
4. **Find the stopping `k`:** solve the equation setting the remaining size equal to the base size.
5. **Substitute the base case:** eliminate the remaining recursive call.
6. **Identify the sum:** constant sum, arithmetic progression, geometric progression, or sum of powers.
7. **Simplify and compare:** determine the dominant term and growth order.
8. **Verify:** substitute the formula back into the recurrence, check the base case; use induction if a rigorous proof is needed.

## 19. Self-check

1. Solve `T(n)=T(n-1)+2`, `T(1)=5` by iterative substitution.
2. Solve `T(n)=T(n-1)+n`, `T(1)=1` and determine its Θ class.
3. For `n=2^k`, solve `T(n)=T(n/2)+3`, `T(1)=2`.
4. For `n=2^k`, solve `T(n)=2T(n/2)+1`, `T(1)=1`.
5. For `n=2^k`, solve `T(n)=2T(n/2)+n`, `T(1)=1`.
6. For `n=2^k`, determine the growth order of `T(n)=2T(n/2)+n²`.
7. In `T(n)=aT(n/b)+n^d`, why must we compare `a` with `b^d`?
8. Why does `T(n)=T(1)+c log₂n` require assuming size decreases by exactly half or handling rounding?
9. Solve `T(n)=3T(n-1)+2`, `T(1)=1`.
10. Why should an iteratively substituted formula be re-checked by substitution or induction?

**Suggested answers:**

1. `T(n)=5+2(n-1)=2n+3`, so `Θ(n)`.
2. `T(n)=1+2+3+...+n=n(n+1)/2`, so `Θ(n²)`.
3. There are `log₂n` steps: `T(n)=2+3log₂n`, so `Θ(log n)`.
4. Expanding gives `T(n)=nT(1)+n-1=2n-1`, so `Θ(n)`.
5. Each level adds `n`, with `log₂n` levels and `n` leaves: `T(n)=n+nlog₂n`, so `Θ(nlog n)`.
6. Cost at level `j` is `n²/2^j`; the geometric sum is bounded by `2n²`, while the first level is already `n²`, so `Θ(n²)`.
7. The ratio of level cost terms is `a/b^d`; it determines whether the geometric sum is bounded, grows with the number of levels, or is dominated by deep levels.
8. The exact number of steps depends on division and rounding. With `n=2^k`, the number of steps is `log₂n`; with arbitrary size, an appropriate rounded bound is needed.
9. `T(n)=3^{n-1}T(1)+2(1+3+...+3^{n-2})=3^{n-1}+ (3^{n-1}-1)=2·3^{n-1}-1`.
10. Expansion can have index, coefficient, or stopping-condition errors; substituting into the recurrence and checking the base confirms the formula truly satisfies the problem.

## Conclusion

Solving recurrences by iterative substitution means repeatedly substituting the recurrence relation until reaching the base case, then simplifying the accumulated sum of costs. For recurrences decreasing by one, the result is usually a sum of costs over indices; for size-dividing recurrences, the result is the sum of costs across levels. When the number of subproblems is `a`, size decreases by factor `b`, and per-node cost has power form `n^d`, the ratio `a/b^d` determines which level dominates. After finding a formula, verify it by substituting into the recurrence and checking the base case. This method helps analyze recursive algorithms such as binary search, merge sort, and many divide-and-conquer algorithms.
