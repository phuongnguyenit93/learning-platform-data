# Subtracting lower-order terms to close an inductive substitution

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, problem hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Solving Recurrences** chapter. The substitution method proves a bound by induction: we guess the form of the solution, assume the statement holds for smaller problems, substitute the hypothesis into the recurrence, and then prove the result for n. Sometimes the asymptotic solution form we guess is correct, yet direct substitution does not close. After substituting the hypothesis, the right-hand side has a leftover term or the base condition fails.

The way to handle this is **strengthening the inductive hypothesis with a correction term**. We add a lower-order term, an additive or subtractive constant, or another expression matching the remainder. The goal is not to change the order of the solution, but to create enough algebraic room for the inductive proof to go through.

## 1. Reviewing the substitution method

Consider a recurrence describing the running time of an algorithm:

\[
T(n)=aT(n/b)+f(n)
\]

with suitable constants a and b, along with base conditions at small sizes.

The substitution method usually consists of the steps:

1. Guess a bound, for example \(T(n)=O(g(n))\).
2. Write a strong enough inductive hypothesis for all sizes smaller than n.
3. Substitute the hypothesis into the child calls in the recurrence.
4. Simplify and check whether the desired bound at size n can be deduced.
5. Choose constants and check base cases separately.

For example, to prove \(T(n)=O(n)\), we might try the hypothesis:

\[
T(n)\leq cn
\]

with a positive constant c. However, guessing the right order \(n\) does not guarantee the inductive inequality will close on its own. When substituting into the recurrence, every term must be checked, including the local cost.

### 1.1. What does "not closing" mean?

Suppose the recurrence has the form:

\[
T(n)=2T(n/2)+1
\]

and we try \(T(n)\leq cn\). If we assume the bound holds for n/2, we obtain:

\[
\begin{aligned}
T(n)
&\leq 2c(n/2)+1\\
&=cn+1
\end{aligned}
\]

The result is \(cn+1\), larger than the bound \(cn\) to be proved. Direct substitution fails to prove the hypothesis.

That does not mean \(O(n)\) is a wrong conclusion. It only indicates that the hypothesis \(T(n)\leq cn\) is not strong enough to use in this inductive step. We need to modify the hypothesis form so that the remainder is absorbed.

### 1.2. The remainder after substitution is the clue to choosing a correction

When substituting the hypothesis into the recurrence, keep the difference between the right-hand side and the desired bound.

If the goal is to prove \(T(n)\leq F(n)\), the remainder can be written as:

\[
R(n)=\sum_i F(n_i)+f(n)-F(n)
\]

If \(R(n)\leq 0\), substitution has closed. If \(R(n)>0\), we need to adjust F or add a term to the hypothesis to handle the remainder.

The remainder may be:

- A constant, such as \(+1\).
- A linear term, such as \(+n\).
- A term due to rounding, such as a constant added at each level.
- A discrepancy at the base condition.
- A term depending on a logarithm or another parameter.

Do not choose the correction term arbitrarily. Choose it from the exact shortfall in the inequality.

## 2. Example 1: linear recurrence with constant additive cost

Consider the recurrence:

\[
T(n)=2T(n/2)+1,\qquad T(1)=1
\]

Assume n is a power of two so that halving produces integers. The recursion tree has n leaves, and each internal node adds one unit of cost. The solution has linear order. We want to prove a linear bound by the substitution method.

### 2.1. Trying the simple hypothesis

Set the hypothesis:

\[
T(n)\leq cn
\]

with c a positive constant. By the inductive hypothesis:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\leq 2c(n/2)+1\\
&=cn+1
\end{aligned}
\]

We cannot conclude \(T(n)\leq cn\). The remainder \(+1\) remains after the two linear terms of the child calls add up to exactly cn.

Increasing c does not solve the problem: for any c, substitution still produces \(cn+1\), rather than cn. This is a sign that the form of the hypothesis needs to change.

### 2.2. Adding a negative correction term

We try a structurally stronger hypothesis:

\[
T(n)\leq cn-d
\]

where d is a positive constant. The term \(-d\) makes the hypothesis tighter than cn, yet when substituted into the recurrence, it appears twice in the two child calls:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\leq 2\left(c\frac n2-d\right)+1\\
&=cn-2d+1
\end{aligned}
\]

To deduce:

\[
T(n)\leq cn-d
\]

we only need:

\[
cn-2d+1\leq cn-d
\]

or:

\[
d\geq 1
\]

Choose \(d=1\). The base condition is:

\[
T(1)=1\leq c-1
\]

so choose \(c\geq 2\). With \(c=2,d=1\), the hypothesis becomes:

\[
T(n)\leq 2n-1
\]

The inductive inequality closes:

\[
2\left(2\frac n2-1\right)+1=2n-1
\]

Hence \(T(n)\leq 2n-1\) for all n that are powers of two. It follows that:

\[
T(n)=O(n)
\]

In fact, this recurrence has the exact solution \(T(n)=2n-1\), though to prove the asymptotic order we only need a linear bound.

### 2.3. Why is a negative correction still a stronger hypothesis?

We are proving an upper bound. The statement \(T(n)\leq cn-d\) is stronger than \(T(n)\leq cn\), because the right-hand side is smaller. A stronger hypothesis may seem harder to prove, yet it has a structure matching the recurrence: the two correction terms in the children add up to \(-2d\), enough to absorb the \(+1\) cost at the parent node.

This is the core idea of strengthened substitution. We do not just add a term to make the expression longer; we choose a term whose transformation under the recurrence helps the inequality close.

## 3. Example 2: \(n\log n\) recurrence and linear correction term

Consider the recurrence:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

with n a power of two. The recursion tree shows each level has linear total cost and there are \(\log_2 n\) levels, so we conjecture:

\[
T(n)=\Theta(n\log n)
\]

We will prove the upper bound by the substitution method.

### 3.1. Trying the form \(T(n)\leq cn\log_2 n\)

Assume:

\[
T(n/2)\leq c\frac n2\log_2(n/2)
\]

Substitute into the recurrence:

\[
\begin{aligned}
T(n)
&\leq 2c\frac n2\log_2(n/2)+n\\
&=cn(\log_2 n-1)+n\\
&=cn\log_2 n+(1-c)n
\end{aligned}
\]

If \(c\geq 1\), the term \((1-c)n\) is non-positive. For n greater than 1, the inequality appears to close.

However, at the base condition n = 1:

\[
c\cdot 1\cdot\log_2 1=0
\]

whereas \(T(1)=1\). The hypothesis \(T(n)\leq cn\log_2 n\) fails at the base case, even though the induction part for large sizes can work.

We need a correction term to cover the base value.

### 3.2. Adding the linear term \(dn\)

Try the hypothesis:

\[
T(n)\leq cn\log_2 n+dn
\]

with c and d positive constants.

At size n/2:

\[
T(n/2)\leq
c\frac n2\log_2(n/2)+d\frac n2
\]

Substitute into the recurrence:

\[
\begin{aligned}
T(n)
&\leq 2\left(
c\frac n2\log_2(n/2)+d\frac n2
\right)+n\\
&=cn(\log_2 n-1)+dn+n\\
&=cn\log_2 n+dn+(1-c)n
\end{aligned}
\]

If we choose \(c\geq 1\), we have:

\[
cn\log_2 n+dn+(1-c)n
\leq cn\log_2 n+dn
\]

The induction has closed.

At n = 1, the base condition requires:

\[
1=T(1)\leq d
\]

Choose \(d\geq 1\), for example d = 1, and c = 1. We obtain:

\[
T(n)\leq n\log_2 n+n
\]

Since \(n\log n+n=O(n\log n)\) for sufficiently large n:

\[
T(n)=O(n\log n)
\]

The lower bound can be proved by a recursion tree or substitution in the reverse direction. Therefore:

\[
T(n)=\Theta(n\log n)
\]

### 3.3. Role of the correction term

The term \(dn\) plays two roles:

- It makes the hypothesis hold at the base condition, because \(n\log n\) equals 0 at n = 1.
- When substituted into both child calls, \(2\cdot d(n/2)=dn\), so it is preserved across halving.

In this example, the linear term does not change the main growth order \(n\log n\). It merely creates enough flexibility for the proof.

## 4. A general formula for choosing correction terms

Suppose we want to prove the upper bound:

\[
T(n)\leq F(n)
\]

with the recurrence:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+f(n)
\]

If direct substitution produces:

\[
\sum_iF(n_i)+f(n)=F(n)+R(n)
\]

then:

- If \(R(n)\leq 0\), the bound has closed.
- If \(R(n)>0\), the current hypothesis is not yet enough to prove.

We can replace F by a form with correction \(H(n)\):

\[
T(n)\leq F(n)+H(n)
\]

The inductive condition becomes:

\[
\sum_i[F(n_i)+H(n_i)]+f(n)
\leq F(n)+H(n)
\]

Or:

\[
R(n)+\sum_iH(n_i)\leq H(n)
\]

This is the inequality to solve when choosing H. We want H large enough or of suitable sign to absorb the remainder, while still keeping:

\[
F(n)+H(n)=O(F(n))
\]

if the initial goal is the bound O(F(n)).

For lower bounds, the direction of the inequality reverses. We need to choose a correction so that the remainder does not break the condition \(T(n)\geq F(n)\).

### 4.1. Not always adding a positive term

From the two examples:

- \(T(n)=2T(n/2)+1\): the linear bound \(cn\) lacks room at each node. The correction term \(-d\) gives the two child calls a total correction of \(-2d\), enough to absorb +1.
- \(T(n)=2T(n/2)+n\): the form \(cn\log n\) has room in the inductive step, yet fails to cover the base condition. The term \(+dn\) resolves that issue.

Therefore, "adding a correction term" does not always mean adding a positive term. The sign and form of the term depend on the inequality to be proved.

### 4.2. Choosing a term by remainder

Some common suggestions:

| Remainder or obstacle | Correction form to try |
|---|---|
| A constant \(+c_0\) at each node | Additive or subtractive constant, depending on bound and branching factor |
| Base condition not covered | \(+d\), \(+dn\), or a term large enough at small sizes |
| Linear discrepancy | \(dn\) or a suitable linear correction |
| Logarithmic discrepancy | \(d\log n\), \(dn\log n\), or a corresponding term |
| Discrepancy from rounding | A constant or lower-order term that can bound accumulated error |

The table is only a search guide. One must substitute the candidate form into the recurrence and solve the inequality to confirm.

## 5. Strengthening a hypothesis with a lower-order term

A common pattern is that the main solution has the form \(n\log n\), yet substitution needs a linear component. We try:

\[
F(n)=cn\log n+dn
\]

Because \(n=O(n\log n)\) for sufficiently large n, the term dn does not change the asymptotic order. It only acts as a correction.

Similarly, if the main solution is \(n^2\), one can try a form:

\[
F(n)=cn^2+dn
\]

or:

\[
F(n)=cn^2+dn+e
\]

Depending on the recurrence, lower-order terms can help handle the remainder and base conditions.

However, do not arbitrarily add a larger term or an uncontrolled term of the same order. If the goal is proving \(O(n^2)\), a hypothesis \(cn^3\) may hold yet fails to prove the desired bound. The correction term must satisfy two conditions:

1. It makes the inductive inequality close.
2. It does not change the growth order we want to prove.

## 6. Example 3: unit-decrement recurrence and constant correction

Consider:

\[
T(n)=T(n-1)+n,\qquad T(1)=1
\]

We predict the solution is \(\Theta(n^2)\), because the sum of costs across levels is:

\[
2+3+\cdots+n=\Theta(n^2)
\]

Try proving the upper bound \(T(n)\leq cn^2\):

\[
\begin{aligned}
T(n)
&=T(n-1)+n\\
&\leq c(n-1)^2+n\\
&=cn^2-2cn+c+n
\end{aligned}
\]

To keep the right-hand side no greater than \(cn^2\), we need:

\[
-2cn+c+n\leq 0
\]

This condition is equivalent to:

\[
(2c-1)n\geq c
\]

For sufficiently large c, the inequality holds for sufficiently large n. Yet we still need to check the base values.

If we want a tighter form, we can guess:

\[
T(n)\leq cn^2+dn
\]

Substitute in:

\[
\begin{aligned}
T(n)
&\leq c(n-1)^2+d(n-1)+n\\
&=cn^2+dn+(-2c+1)n+(c-d)
\end{aligned}
\]

To keep the right-hand side no greater than \(cn^2+dn\), we need:

\[
(-2c+1)n+(c-d)\leq 0
\]

Choose c large enough and d suitable so that the inequality holds on the domain of n under consideration; then choose c, d large enough to cover the base conditions. In this example, the simple \(cn^2\) could already suffice, yet the corrected form shows how to handle situations when a lower-order term still appears.

One can solve exactly by expansion:

\[
T(n)=1+\sum_{i=2}^{n}i
=\frac{n(n+1)}2
\]

so \(T(n)=\Theta(n^2)\).

This example also reminds us that not every recurrence needs a correction. Use it only when direct substitution fails to prove the bound or the hypothesis fails to cover the base condition.

## 7. Handling base conditions and multiple small sizes

An inductive proof often breaks at the base condition even when the inductive step already holds. This commonly occurs when the candidate form equals 0 or is too small at n = 1.

Example:

\[
T(n)=2T(n/2)+n
\]

and the candidate \(cn\log n\) equals 0 at n = 1. One can:

- Add \(dn\), as in the previous example.
- Start the proof from sufficiently large n and then check a finite number of small sizes separately.
- Use \(\log(n+1)\) instead of \(\log n\) if that form is convenient and asymptotically equivalent.

All sizes belonging to the base domain of the recurrence must be checked. If the recurrence only applies when n is greater than a threshold n₀, values from 1 to n₀ may need to be verified separately.

### 7.1. Using a shifted logarithm

Another form is:

\[
T(n)\leq cn\log(n+1)
\]

For n = 1, the right-hand side is \(c\log 2\), positive and able to cover the base value if c is chosen appropriately. However, when substituting into the recurrence, one must check the inequality with \(\log(n/2+1)\), not automatically use the identity for \(\log(n/2)\).

The shifted form can be convenient for base conditions, yet does not replace the inductive checking step.

### 7.2. Logarithm base and domain

In halving examples, using \(\log_2 n\) helps express the number of levels accurately. Changing to a logarithm of another base greater than 1 only changes a multiplicative constant. However, at the base condition, numerical values can differ; keep consistency throughout the entire proof.

If n is not a power of two, the recurrence usually has floor or ceiling. One can prove on n being powers of two first to understand the idea, then handle rounding with a suitable bound or extend the hypothesis to all n.

## 8. Correction terms in lower bound proofs

The substitution method is also used to prove lower bounds. When wanting to prove:

\[
T(n)\geq G(n)
\]

we assume the lower bound holds for the subproblems and substitute into the recurrence. If the remainder makes the right-hand side lower than G(n), the hypothesis is not strong enough.

For example with:

\[
T(n)=2T(n/2)+1
\]

we can try:

\[
T(n)\geq cn-d
\]

Substitute in:

\[
\begin{aligned}
T(n)
&\geq 2\left(c\frac n2-d\right)+1\\
&=cn-2d+1
\end{aligned}
\]

To deduce \(T(n)\geq cn-d\), we need:

\[
cn-2d+1\geq cn-d
\]

or \(d\leq 1\). Choose d = 1 and c matching the base condition. With \(T(1)=1\), choosing c = 2 gives the bound \(T(n)\geq 2n-1\), matching the exact solution.

In lower bound proofs, the correction term can also carry a negative sign. What matters is the direction of the inequality and the remainder after substitution.

## 9. When should strengthened substitution be used?

Strengthened substitution is especially useful when:

- A recursion tree or the Master theorem already suggested the order of the solution, yet a direct inductive proof gets stuck on an extra term.
- The hypothesis is asymptotically right but fails at the base condition.
- An additive constant at each call is not absorbed by the trial bound.
- Floor, ceiling, or lower-order terms create a remainder that needs to be bounded.
- One wants to prove a tighter bound instead of settling for a loose bound.

It is also a way to test the quality of a guess. If no reasonable correction term can be found, it may be that the initial solution form is wrong, the recurrence undercounted local cost, or the hypothesis in use is missing a parameter.

### 9.1. When is no correction needed?

If direct substitution already closes and the base conditions hold, no term needs to be added. For example, for a recurrence where the bound \(cn\) creates enough room to absorb local cost, the simple hypothesis is best.

Corrections make the proof longer and can complicate choosing constants. Only add one when there is a specific obstacle to resolve.

## 10. A practical workflow to find a correction term

When substitution does not close, follow these steps:

1. **Rewrite the complete recurrence:** state clearly child sizes, local cost, and base conditions.
2. **Record the initial hypothesis:** for example \(T(n)\leq cn\), \(T(n)\leq cn\log n\), or \(T(n)\geq cn^2\).
3. **Substitute every child call:** do not omit additive terms.
4. **Simplify the remainder:** write the post-substitution expression as the target bound plus or minus a remainder.
5. **Classify the obstacle:** is the remainder constant, linear, logarithmic, due to rounding, or due to the base condition?
6. **Choose a correction form:** try \(+d\), \(-d\), \(+dn\), \(+d\log n\), or a form matching the remainder.
7. **Solve conditions for the constants:** determine c, d, and other constants needed to satisfy the inequality.
8. **Check base conditions:** check all small sizes where the recurrence does not yet apply.
9. **Confirm asymptotic order:** prove the correction term is lower order or bounded by the main function.
10. **Conclude with exact scope:** state clearly whether it is an upper bound, lower bound, or tight bound, and the assumptions on the domain of n.

A concise presentation template:

- Guess \(T(n)=O(g(n))\).
- Direct substitution leaves remainder \(R(n)\).
- Choose strengthened hypothesis \(T(n)\leq cg(n)+h(n)\).
- Prove \(R(n)+\sum_i h(n_i)\leq h(n)\).
- Choose constants so base conditions hold.
- Conclude \(T(n)=O(g(n))\) if \(h(n)=O(g(n))\).

## 11. Common mistakes

**Increasing constant c without changing the form of the hypothesis.** If the remainder is always +1 after the cn terms cancel, increasing c does not eliminate the +1 term. One must add a suitable correction structure.

**Checking only the inductive step while forgetting the base condition.** A bound may hold for sufficiently large n yet fail at n = 1. Add a term or check the base domain separately.

**Adding too large a correction term.** If the goal is \(O(n\log n)\), adding \(n^2\) may make the inequality easy to satisfy yet fails to prove the desired bound.

**Choosing an inappropriate correction sign.** Upper bounds and lower bounds have opposite inequality directions. Deduce the sign from the remainder instead of guessing.

**Failing to track the correction across child calls.** The term \(dn\) can be preserved across halving, whereas a constant d can be multiplied by the branching factor. One must sum the correction of all child calls.

**Confusing an asymptotic bound with an exact equality.** A correction term can help prove an inequality; it does not mean the exact solution equals the hypothesis expression.

**Ignoring floor and ceiling.** For non-divisible sizes, one must bound subproblems and rounding remainders. One cannot replace every \(\lfloor n/2\rfloor\) with n/2 in an exact proof without explanation.

**Concluding Θ from only one side.** Proving an upper bound by substitution is not enough to conclude \(\Theta\). A lower bound is also needed.

**Failing to state the size domain.** If the proof only applies to n being powers of two, state so clearly or extend the argument to all n.

## 12. Self-check exercises

**Exercise 1.** For \(T(n)=2T(n/2)+1\), why does the hypothesis \(T(n)\leq cn\) not close? Find a correction term to prove the linear bound.

**Exercise 2.** For \(T(n)=2T(n/2)+n\), \(T(1)=1\), why does the hypothesis \(T(n)\leq cn\log_2 n\) run into trouble at the base condition? Strengthen the hypothesis.

**Exercise 3.** When wanting to prove \(T(n)\leq F(n)+H(n)\), write the inequality H(n) must satisfy in terms of the remainder R(n).

**Exercise 4.** Why does increasing c in the hypothesis \(T(n)\leq cn\) not resolve the +1 remainder of the recurrence \(2T(n/2)+1\)?

**Exercise 5.** If an upper bound hypothesis already holds for all n greater than n₀ yet fails for smaller n, how can it be handled?

**Exercise 6.** A hypothesis adding an \(n^2\) term helps prove a bound for a recurrence whose actual solution is \(n\log n\). Why is that not enough to conclude \(O(n\log n)\)?

**Exercise 7.** In a recurrence with a child calls, how many times does a constant correction term d appear after substituting the hypothesis? Why must this coefficient be accounted for?

### Answer hints

1. Substituting \(T(n/2)\leq cn/2\) gives \(T(n)\leq cn+1\), which does not imply cn. Try \(T(n)\leq cn-d\); substitution gives \(cn-2d+1\), so choose d ≥ 1. With \(T(1)=1\), choose d = 1 and c ≥ 2.
2. Since \(\log_2 1=0\), the right-hand side at n = 1 equals 0 while T(1)=1. Use \(T(n)\leq cn\log_2 n+dn\), choosing c ≥ 1 and d ≥ 1.
3. If the remainder of F is \(R(n)\), we need \(R(n)+\sum_i H(n_i)\leq H(n)\) for the upper bound to close.
4. After substitution, the two cn/2 parts add up to exactly cn for every c; the +1 term remains. Increasing c creates no room.
5. Choose threshold n₀ large enough so that the inductive step holds, then directly check the finite number of base cases from the small domain up to n₀.
6. Because \(n^2\) is asymptotically larger than \(n\log n\). Proving \(T(n)=O(n^2)\) does not prove the tighter bound \(O(n\log n)\).
7. With a child calls, the term d appears a times, totaling ad. This coefficient determines whether the correction is amplified, canceled, or sufficient to absorb the cost at the parent node.

## Conclusion

A substitution that does not close usually indicates that the inductive hypothesis lacks a term to handle the remainder or the base condition. We can strengthen the hypothesis with a correction term such as \(-d\), \(+dn\), or another expression chosen from the post-substitution inequality.

Identify the remainder, choose a correction form matching the branching factor and subproblem sizes, solve the conditions for the constants, and then check the base conditions. The added term must help the proof close while keeping the target asymptotic order unchanged. This approach turns a correct yet hard-to-prove guess into a clear and verifiable inductive argument.
