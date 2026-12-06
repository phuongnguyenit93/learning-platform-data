# Verifying solutions by back-substitution and checking small values

After setting up a recurrence relation for running time, we often need to guess or find a formula describing the solution. A formula that looks plausible can still be wrong due to a missing constant, a wrong base case, an index mismatch, or ignoring rounding. A direct way to verify is to **back-substitute** the candidate formula into the recurrence relation, and then check against the first few values computed from the definition.

These two checks complement each other. Back-substitution shows whether the formula is compatible with the recursive rule; computing small values helps catch boundary errors, initialization mistakes, and arithmetic discrepancies. For an exact solution, both the recurrence relation and initial conditions must be checked. For an asymptotic solution such as \(O(n\log n)\) or \(\Theta(n)\), inequalities and an inductive proof are needed to confirm the bound. Several matching initial values are not yet a proof for all sizes.

This lesson belongs to the **Solving Recurrences** chapter of the course analyzing correctness, time, and memory of algorithms. The course uses asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability to evaluate algorithms by input scale. This lesson focuses on verifying a solution before using it to draw conclusions about growth rate. After this lesson, learners will be able to:

- Distinguish an exact solution, an asymptotic solution, and an upper or lower bound of a recurrence.
- Substitute a candidate formula into a recurrence and inspect the remainder.
- Compare the formula against initial conditions and a table of small values.
- Use induction to prove an exact formula or an asymptotic bound.
- Recognize errors caused by constants, indices, logarithm bases, rounding, and base cases.
- Verify candidate solutions for linear recurrences and divide-and-conquer recurrences.
- Understand the limits of small-value checks and avoid treating a few matching points as complete evidence.

## 1. Recurrences always come with initial conditions

A recurrence relation describes the value at the current size in terms of smaller sizes. Example:

\[
T(n)=T(n-1)+n,\qquad n\geq1
\]

This relation does not yet uniquely determine a sequence without knowing the initial value. If \(T(0)=0\), we have one sequence; if \(T(0)=5\), all values will differ by an amount of 5.

Therefore, a recurrence problem needs to state clearly:

1. The domain of \(n\), such as non-negative integers or powers of 2.
2. From which size onward the recurrence rule applies.
3. One or more initial conditions, such as \(T(0)=0\) or \(T(1)=1\).
4. The quantity being described: number of operations, time, memory, or another quantity.

When verifying a solution, one must check the formula against both the recurrence rule and all initial conditions. Substituting only into the right-hand side while ignoring initial conditions can accept a wrong formula.

## 2. Three types of results to distinguish

An expression proposed as a solution can carry one of three meanings:

| Result type | What needs to be checked | Example |
|---|---|---|
| Exact solution | Recurrence equality and all initial conditions | \(T(n)=n(n+1)/2\) |
| Asymptotic solution | Upper and lower bounds holding from some threshold | \(T(n)=\Theta(n\log n)\) |
| A bound | Only needs to prove the corresponding inequality | \(T(n)=O(n^2)\) |

If the problem asks for an exact solution, a formula that merely has the same order is not enough. Conversely, if the goal is asymptotic complexity, there is no need to find every lower-order term and exact constant, provided the required bound is proved.

For example, the two functions \(3n^2+5n+7\) and \(n^2\) are not equal, yet both belong to \(\Theta(n^2)\). In algorithm analysis, the conclusion \(\Theta(n^2)\) may suffice; when solving a recurrence exactly, one still must keep the terms and initial conditions.

## 3. Back-substituting a candidate solution

Consider the general recurrence:

\[
T(n)=F(T(n_1),T(n_2),\ldots,T(n_k),n)
\]

Suppose we guessed a formula \(G(n)\). To verify:

1. Substitute \(G(n_i)\) into the positions of \(T(n_i)\) on the right-hand side.
2. Simplify the right-hand side.
3. Compare the result with \(G(n)\).
4. Check the initial conditions separately.

For a simple linear recurrence:

\[
T(n)=T(n-1)+g(n)
\]

we substitute \(G(n-1)\) in:

\[
G(n)\stackrel{?}{=}G(n-1)+g(n)
\]

If the equality holds on the entire recurrence domain and \(G\) satisfies the initial conditions, then \(G\) is an exact solution. If there is only an inequality, we may be checking a bound rather than an exact solution.

### 3.1. Remainder upon back-substitution

To organize the check, one can define the remainder:

\[
R_G(n)=G(n)-F(G(n_1),\ldots,G(n_k),n)
\]

- If \(R_G(n)=0\) on the domain of applicability, the formula satisfies the recurrence equality.
- If \(R_G(n)\geq0\), the formula may be a candidate for an upper bound, though one still must establish the inequality direction and initial conditions.
- If \(R_G(n)\leq0\), the formula may be a candidate for a lower bound.
- If the remainder changes sign or has no suitable relation, the candidate is not confirmed in that way.

A zero remainder is still not enough if the initial condition fails. Conversely, a nonzero remainder does not necessarily refute an asymptotic bound; it only indicates the formula is not an exact solution of the equality.

## 4. Example: recurrence adding the index

Consider:

\[
T(n)=T(n-1)+n,\quad n\geq1,\qquad T(0)=0
\]

We guess the solution:

\[
G(n)=\frac{n(n+1)}{2}
\]

Back-substitute:

\[
G(n-1)+n
=\frac{(n-1)n}{2}+n
=\frac{n(n-1)+2n}{2}
=\frac{n(n+1)}{2}
=G(n)
\]

The recurrence equality is satisfied. Check the initial condition:

\[
G(0)=\frac{0(0+1)}2=0=T(0)
\]

Therefore the candidate formula matches the recurrence and initial condition. We can prove this is the unique solution by induction on \(n\): the case \(n=0\) holds; if the formula holds at \(n-1\), the recurrence gives the exact formula at \(n\).

### 4.1. Checking small values

Compute directly from the recurrence:

| \(n\) | Computed from recurrence | \(T(n)\) |
|---:|---|---:|
| 0 | Initial condition | 0 |
| 1 | \(T(0)+1\) | 1 |
| 2 | \(T(1)+2\) | 3 |
| 3 | \(T(2)+3\) | 6 |
| 4 | \(T(3)+4\) | 10 |
| 5 | \(T(4)+5\) | 15 |

The formula \(n(n+1)/2\) gives the exact values above. This table is a quick check; the back-substitution and inductive proof are what confirm the formula for all \(n\) in the domain.

## 5. Example: halving recurrence with constant cost

Consider the domain \(n=2^k\), with:

\[
T(n)=T(n/2)+1,\quad n>1,\qquad T(1)=1
\]

Guess:

\[
G(n)=\log_2 n+1
\]

Back-substitute:

\[
G(n/2)+1
=\log_2(n/2)+1+1
=\log_2 n-1+2
=\log_2 n+1
=G(n)
\]

The initial condition also holds:

\[
G(1)=\log_2 1+1=1=T(1)
\]

Therefore the exact solution on the domain of powers of 2 is:

\[
T(n)=\log_2 n+1
\]

### 5.1. Checking small values

| \(n\) | Recurrence | Formula |
|---:|---:|---:|
| 1 | 1 | 1 |
| 2 | \(1+1=2\) | 2 |
| 4 | \(2+1=3\) | 3 |
| 8 | \(3+1=4\) | 4 |
| 16 | \(4+1=5\) | 5 |

The table shows that each time the size doubles, the number of steps increases by 1. This is logarithmic behavior.

If \(n\) is not a power of 2 and the recurrence uses \(\lfloor n/2\rfloor\), the formula \(\log_2 n+1\) may no longer be an exact solution. In that case, one must clearly state the rounding rule and verify a formula with suitable floor or ceiling, or simply prove the bound \(\Theta(\log n)\).

## 6. Example: halving recurrence with linear cost

Consider:

\[
T(n)=T(n/2)+n,\quad n=2^k,\ n>1,\qquad T(1)=1
\]

We guess:

\[
G(n)=2n-1
\]

Back-substitute:

\[
G(n/2)+n
=\left(2\frac n2-1\right)+n
=2n-1
=G(n)
\]

Initial condition:

\[
G(1)=2-1=1=T(1)
\]

Therefore:

\[
T(n)=2n-1=\Theta(n)
\]

### 6.1. Viewing the solution via expansion

Substitute the recurrence repeatedly:

\[
\begin{aligned}
T(n)&=T(n/2)+n\\
&=T(n/4)+n/2+n\\
&=T(n/8)+n/4+n/2+n\\
&\ \vdots\\
&=T(1)+2+4+\cdots+n
\end{aligned}
\]

Geometric sum:

\[
2+4+\cdots+n=2n-2
\]

Since \(T(1)=1\), it follows that \(T(n)=2n-1\). Back-substitution confirms the formula; expansion helps understand why the total cost is linear.

## 7. Divide-and-conquer example: \(2T(n/2)+n\)

Consider the recurrence on the domain \(n=2^k\):

\[
T(n)=2T(n/2)+n,\quad n>1,\qquad T(1)=1
\]

An exact candidate is:

\[
G(n)=n\log_2 n+n
\]

Back-substitute:

\[
\begin{aligned}
2G(n/2)+n
&=2\left(\frac n2\log_2\frac n2+\frac n2\right)+n\\
&=n(\log_2 n-1)+n+n\\
&=n\log_2 n+n\\
&=G(n)
\end{aligned}
\]

Initial condition:

\[
G(1)=1\cdot\log_2 1+1=1=T(1)
\]

Therefore:

\[
T(n)=n\log_2 n+n=\Theta(n\log n)
\]

### 7.1. Table of small values

| \(n\) | Computed from recurrence | \(G(n)=n\log_2n+n\) |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | \(2(1)+2=4\) | 4 |
| 4 | \(2(4)+4=12\) | 12 |
| 8 | \(2(12)+8=32\) | 32 |
| 16 | \(2(32)+16=80\) | 80 |

The values match the formula. Each level of the recursion tree has total work linear in \(n\), and there are \(\log_2 n\) levels, so the total is \(n\log_2 n\), plus the cost at the leaves.

## 8. How can a wrong candidate be detected?

Still consider:

\[
T(n)=2T(n/2)+n
\]

A learner might guess \(G(n)=n^2\) because the recurrence has two subproblems. Back-substitute:

\[
2G(n/2)+n
=2(n/2)^2+n
=\frac{n^2}{2}+n
\]

This expression does not equal \(n^2\) in general. Therefore \(n^2\) is not an exact solution of the recurrence.

Checking the value table also quickly shows the discrepancy:

| \(n\) | Recurrence value | \(n^2\) |
|---:|---:|---:|
| 1 | 1 | 1 |
| 2 | 4 | 4 |
| 4 | 12 | 16 |
| 8 | 32 | 64 |

The first two values match, yet subsequent values do not match. This is an important example: checking one or two small inputs may fail to catch an incorrect formula.

The candidate \(n^2\) also does not have the same order as the true solution \(n\log n+n\), so it cannot be used as a \(\Theta\) bound. However, \(n^2\) is still an upper bound \(O(n^2)\) for this recurrence. To use it as an upper bound, one must prove the inequality, not call it an exact solution.

## 9. Back-substitution to verify asymptotic bounds

For asymptotic solutions, we usually do not have an exact equality. The goal is to prove:

\[
c_1f(n)\leq T(n)\leq c_2f(n)
\]

with positive constants \(c_1,c_2\) and all sufficiently large \(n\). This is how to prove \(T(n)=\Theta(f(n))\).

We usually use strong induction. Suppose the recurrence has the form:

\[
T(n)=aT(n/b)+g(n)
\]

with \(a\geq1\), \(b>1\), and a suitable size domain. To prove an upper bound, assume:

\[
T(m)\leq C f(m)
\]

for sizes smaller than \(n\), then substitute into the recurrence:

\[
T(n)\leq aC f(n/b)+g(n)
\]

We need to choose \(C\) so that the right-hand side does not exceed \(C f(n)\), while handling base sizes. For a lower bound, do similarly in the reverse inequality direction.

Back-substituting a candidate function into the recurrence is the algebraic step; induction proves that the inequality holds across the entire domain. Both parts must go together when proving asymptotic bounds.

## 10. Example of proving a bound by induction

Consider:

\[
T(n)=2T(n/2)+1,\quad n=2^k,\ n>1,\qquad T(1)=1
\]

We guess \(T(n)=2n-1\).

**Back-substitution check:**

\[
2(2(n/2)-1)+1=2n-1
\]

**Initial condition check:**

\[
2\cdot1-1=1=T(1)
\]

**Proof by induction:** the case \(n=1\) holds. Assume \(T(n/2)=2(n/2)-1=n-1\). Then:

\[
T(n)=2(n-1)+1=2n-1
\]

Thus the formula holds for all \(n\) that are powers of 2. It follows that \(T(n)=\Theta(n)\).

If only a bound is needed, one can prove \(n\leq T(n)\leq2n-1\) by induction: use the hypothesis \(T(n/2)\leq n-1\) for the upper bound and \(T(n/2)\geq n/2\) for the lower bound. This approach deduces \(\Theta(n)\) without re-deriving the entire solution expansion.

## 11. Verifying recurrences with rounding

In algorithms, subproblem sizes are often \(\lfloor n/2\rfloor\) or \(\lceil n/2\rceil\). Then, the formula being checked must match the integer domain.

Example:

\[
T(n)=T(\lfloor n/2\rfloor)+1,\quad n>1,\qquad T(1)=1
\]

For arbitrary \(n\), the number of floor divisions by 2 to bring \(n\) down to 1 is \(\lfloor\log_2 n\rfloor\). Therefore:

\[
T(n)=\lfloor\log_2 n\rfloor+1
\]

Check with \(n=5\):

\[
5\rightarrow2\rightarrow1
\]

There are two non-base calls, so \(T(5)=3\). The formula gives:

\[
\lfloor\log_2 5\rfloor+1=2+1=3
\]

If replaced with \(\lceil\log_2 n\rceil+1\), we get 4 when \(n=5\), off by one unit.

For recurrences with two branches:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+n
\]

both child sizes must be checked separately. Replacing both branches with \(n/2\) alone can overlook discrepancies at odd values. These discrepancies usually do not change the asymptotic order, yet can make an exact formula wrong.

## 12. Checking small values systematically

Instead of testing randomly, build a table from the initial conditions and apply the recurrence step by step. For each size, record clearly:

1. Values of the subproblems used.
2. Local cost at the current size.
3. Sum of components to get the new value.
4. Value predicted by the candidate formula.
5. Difference between the two values.

Example for \(T(n)=2T(n/2)+n\), \(T(1)=1\):

| \(n\) | \(2T(n/2)\) | Non-recursive cost \(n\) | \(T(n)\) | Candidate \(n\log_2n+n\) |
|---:|---:|---:|---:|---:|
| 1 | — | — | 1 | 1 |
| 2 | 2 | 2 | 4 | 4 |
| 4 | 8 | 4 | 12 | 12 |
| 8 | 24 | 8 | 32 | 32 |
| 16 | 64 | 16 | 80 | 80 |

The table helps detect:

- A missing or extra constant.
- Confusing \(T(0)\) with \(T(1)\).
- Confusing the number of levels with the number of calls.
- Wrong logarithm base or wrong rounding.
- Omitting a branch or a cost outside the recursive calls.

One should pick the smallest size, the size right above the base case, an odd size, and several sizes that are powers of 2 when the recurrence involves halving. These points often expose boundary and rounding errors.

## 13. Checking a solution by expanding the recurrence

Back-substitution is usually easier once a candidate formula is available. If the solution has not been guessed yet, expanding a few times can help reveal the pattern.

With:

\[
T(n)=T(n-1)+n,\quad T(0)=0
\]

we have:

\[
\begin{aligned}
T(n)&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=T(n-3)+(n-2)+(n-1)+n\\
&=\cdots\\
&=T(0)+1+2+\cdots+n
\end{aligned}
\]

Using the sum:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

we guess the solution. Then back-substitute to confirm algebraically and against the initial condition.

With:

\[
T(n)=2T(n/2)+n
\]

expanding level by level shows each level contributes \(n\) in total, while the number of levels is \(\log_2 n\). Hence we guess the main growing part is \(n\log_2 n\), then add the cost at the leaves to find the exact solution.

Expansion and back-substitution are two different operations:

- **Expansion:** going from the recurrence to a sum expression or a pattern to guess the solution.
- **Back-substitution:** going from a candidate formula back to the recurrence to confirm it fits.

## 14. Verifying first-order linear recurrences

Consider the form:

\[
T(n)=T(n-1)+g(n)
\]

We can verify a candidate using differences:

\[
G(n)-G(n-1)\stackrel{?}{=}g(n)
\]

For example, if \(g(n)=2n-1\) and \(T(0)=0\), try:

\[
G(n)=n^2
\]

We compute:

\[
G(n)-G(n-1)
=n^2-(n-1)^2
=2n-1
\]

Matches the increment of the recurrence; also \(G(0)=0\). Therefore:

\[
T(n)=n^2
\]

If the candidate is \(G(n)=n^2+5\), the difference still equals \(2n-1\), yet \(G(0)=5\neq0\). This formula solves the difference equation yet does not satisfy the initial condition of the problem. This is why initial conditions must be checked separately.

## 15. Verifying linear recurrences with multiple previous calls

For the recurrence:

\[
T(n)=T(n-1)+T(n-2)+1
\]

one cannot verify using only a single difference. Both candidate values must be substituted:

\[
G(n)\stackrel{?}{=}G(n-1)+G(n-2)+1
\]

If the candidate involves the Fibonacci sequence, one must check the exact indices and initial conditions. For instance, the conventions \(F_0=0,F_1=1\) and \(F_1=1,F_2=1\) lead to different index notations.

For linear recurrences with constant coefficients, one can guess the solution from the characteristic equation. Regardless of how it was found, back-substitution remains the verification step:

1. Substitute the formula into each \(T(n-i)\) term.
2. Simplify the powers or expressions.
3. Check the coefficients and the constant term.
4. Check all necessary initial conditions.

If the solution has the form of a combination of multiple components, the entire combination must be substituted; checking only a single individual component may miss terms needed to match initial conditions.

## 16. Verifying upper bounds and lower bounds

When an exact solution is not needed, we can verify a candidate bound.

Suppose:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

For \(n\) being a power of 2, we prove a stronger upper bound using the inductive hypothesis:

\[
T(m)\leq C(m\log_2m+m)
\]

Substitute in:

\[
\begin{aligned}
T(n)
&\leq 2C\left(\frac n2\log_2\frac n2+\frac n2\right)+n\\
&=Cn(\log_2n-1)+Cn+n\\
&=Cn\log_2n+n\\
&\leq C(n\log_2n+n)
\end{aligned}
\]

The base case \(m=1\) holds because \(T(1)=1\leq C\) when \(C\geq1\). Thus \(T(n)=O(n\log n+n)=O(n\log n)\) for \(n\geq2\).

For the lower bound, use similar induction. Since \(T(1)=1\), assume \(T(m)\geq m\log_2m+m\) for smaller sizes. Then:

\[
T(n)\geq
2\left(\frac n2\log_2\frac n2+\frac n2\right)+n
=n\log_2n+n
\]

The base case holds with equality, so:

\[
T(n)=\Omega(n\log n+n)=\Omega(n\log n)
\]

Combining the upper bound and lower bound, we get \(T(n)=\Theta(n\log n)\). Back-substitution checks the algebraic structure; induction confirms the inequality on the entire domain.

## 17. When is a table of small values not enough?

A finite table of values cannot prove a formula holds for infinitely many \(n\). There are infinitely many functions that coincide on the tested points yet differ at larger points.

For example, the two functions:

\[
f(n)=n^2,\qquad
g(n)=n^2+\prod_{i=0}^{5}(n-i)
\]

coincide at \(n=0,1,2,3,4,5\), because the product in \(g(n)\) equals 0 at those points. Yet from larger values onward, the two functions differ.

Therefore, checking small values serves to:

- Catch calculation errors or initial-condition errors.
- Check the consistency of a candidate formula.
- Suggest the solution form or correct indices.
- Produce a counterexample for a wrong candidate.

It does not replace an algebraic or inductive proof. A candidate that passes the check table still needs to be confirmed over the entire domain.

## 18. Procedure for verifying a recurrence solution

When given or having guessed a formula \(G(n)\), follow this sequence:

1. **Record the recurrence domain:** which integers \(n\) are valid, whether they are powers of 2, and from where the recurrence applies.
2. **Record all initial conditions:** do not omit \(T(0)\), \(T(1)\), or multiple base values.
3. **Compute a few small values:** use the recurrence itself to build a table independent of the candidate formula.
4. **Back-substitute:** substitute \(G\) into all child calls on the right-hand side.
5. **Simplify:** check equality or determine the inequality direction.
6. **Inspect the remainder:** check whether the difference is 0, non-negative, or non-positive according to the goal.
7. **Check initial conditions:** the formula must match all base values if it is to be an exact solution.
8. **Prove:** use induction or an equivalent argument to confirm over the entire domain.
9. **Extract the growth order:** only after the solution or bound is confirmed, drop lower-order terms and constants under asymptotic notation.
10. **Document assumptions:** state clearly how floor, ceiling, logarithm base, and cost model are handled.

If a candidate fails back-substitution, determine the cause before guessing again: wrong function form, missing constant, wrong index, or wrong domain of applicability.

## 19. Common mistakes

- **Checking only a few small values and concluding correctness.** Different formulas can agree on a finite set of points.
- **Back-substituting while forgetting initial conditions.** A solution of the recurrence part is not necessarily the solution of the specific problem.
- **Confusing an exact solution with an asymptotic bound.** Having the same order does not mean two expressions are equal.
- **Ignoring the size domain.** A formula on powers of 2 may not hold exactly for all integers.
- **Ignoring floor and ceiling.** \(\lfloor n/2\rfloor\) and \(\lceil n/2\rceil\) can lead to different small values.
- **Wrong constant term.** An additive constant does not affect the \(\Theta\) order, yet can make an exact solution wrong.
- **Using a table generated from the candidate formula itself.** The check table must be computed independently from initial conditions and the recurrence.
- **Failing to distinguish zero remainder from bounded remainder.** Exact equality and asymptotic inequality are two different requirements.
- **Omitting multi-value base cases.** A recurrence may step back two levels or split into multiple child sizes and require multiple initial conditions.
- **Simplifying too early.** Dropping terms before checking can hide important discrepancies.

## 20. Practice exercises

**Exercise 1.** Given:

\[
T(n)=T(n-1)+2n-1,\quad n\geq1,\qquad T(0)=0
\]

Check the candidate \(G(n)=n^2\) by back-substitution and compare the first three values.

**Answer hint:** We have:

\[
G(n-1)+2n-1=(n-1)^2+2n-1=n^2=G(n)
\]

The initial condition \(G(0)=0\) holds. The first values are \(T(0)=0,T(1)=1,T(2)=4,T(3)=9\), matching \(n^2\). Induction on \(n\) confirms the formula for all \(n\geq0\).

**Exercise 2.** Given:

\[
T(n)=T(n/2)+1,\quad n=2^k,\ n>1,\qquad T(1)=1
\]

A student proposes \(G(n)=\log_2 n\). Find the error by checking the initial condition and back-substituting.

**Answer hint:** Back-substituting for \(n>1\):

\[
G(n/2)+1=\log_2(n/2)+1=\log_2 n
\]

The recurrence part holds, yet \(G(1)=0\neq T(1)=1\). The exact formula must be \(\log_2 n+1\).

**Exercise 3.** Given:

\[
T(n)=2T(n/2)+n,\quad n=2^k,\qquad T(1)=1
\]

Check the candidate \(G(n)=n^2\). Can this candidate be an exact solution? Can it be an upper bound \(O(n^2)\)?

**Answer hint:** Back-substituting:

\[
2G(n/2)+n=n^2/2+n\neq n^2
\]

so it is not an exact solution. However, the true solution is \(n\log_2 n+n\), and for \(n\geq1\), this expression is bounded above by a constant times \(n^2\). Therefore \(O(n^2)\) is a valid yet loose upper bound.

**Exercise 4.** A recurrence is only defined for \(n=1,2,4,8,\ldots\), with initial condition \(T(1)=1\). Why can we not immediately use the table \(n=1,2,3,4,5\) to confirm an exact solution?

**Answer hint:** The values 3 and 5 lie outside the stated recurrence domain. One must compute and check on the valid domain, such as \(1,2,4,8,16\). If wanting to extend the recurrence to all integers, the division and rounding rules must be defined clearly first.

## Conclusion

Back-substitution and checking small values are two important verification steps when solving recurrence relations. Back-substitution confirms whether the formula fits the recursive rule; initial conditions determine the exact sequence sought; a table of small values helps catch boundary, constant, and index errors. For exact solutions, one must prove the equality and initial conditions, usually by induction. For asymptotic bounds, one must prove the inequality over the entire domain. A few matching points are only initial verification evidence and cannot replace a general proof.
