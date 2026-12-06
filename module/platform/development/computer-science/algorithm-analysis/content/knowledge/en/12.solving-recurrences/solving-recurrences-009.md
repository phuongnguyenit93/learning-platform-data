# Choosing constants, base thresholds, and strong enough inductive hypotheses

Solving a recurrence relation usually starts by guessing the growth rate of the solution, but a correct guess is not enough for an asymptotic proof. We also have to choose appropriate constants, determine the threshold from which the inequality to prove takes effect, handle all base cases completely, and construct an inductive hypothesis strong enough to substitute into every recursive call.

A common mistake is guessing \(T(n)=O(g(n))\) correctly, then writing an inductive step that does not close. For instance, with \(T(n)=2T(n/2)+n\), the hypothesis \(T(n)\leq cn\) leads to \(T(n)\leq cn+n\), which cannot imply \(T(n)\leq cn\) for any fixed c. The problem here is not choosing a larger c; the linear guess is too small. We need the guess \(n\log n\). In another recurrence, the solution is genuinely linear, yet the hypothesis \(T(n)\leq cn\) may still lack slack to absorb an additive constant. In that case, adding a constant term such as \(cn-d\) helps the induction close.

This lesson presents how to turn an asymptotic guess into a verifiable inductive proof. We will distinguish constants in upper and lower bounds, choose base thresholds, use strong induction when there are multiple subproblem sizes, and examine examples with \(n\log n\), linear, and quadratic solutions.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; we also examine lower bounds, complexity, parallel algorithms, I/O costs, and empirical measurement. This lesson belongs to the **Solving Recurrences** chapter and focuses on choosing constants, base thresholds, and strong enough inductive hypotheses.

After this lesson, you will be able to:

- State \(O\), \(\Omega\), and \(\Theta\) bounds using constants and a threshold.
- Explain why a correct guess can still come with an inductive hypothesis that is too weak.
- Choose a base threshold so that the recurrence formula and inductive inequality take effect together.
- Choose constant c for an upper bound and constant d for a lower bound.
- Write a strong inductive hypothesis covering all subproblem sizes smaller than n.
- Prove an \(O(n\log n)\) bound for halving recurrences.
- Strengthen a hypothesis with an additive or subtractive term when slack is needed.
- Prove \(\Theta(n)\) and \(\Theta(n^2)\) bounds via induction.
- Handle thresholds, rounding, and finite base cases.
- Diagnose a failing inductive step and decide whether to change the guess or strengthen the hypothesis.

## 1. From a recurrence relation to the statement to prove

A recurrence relation describes a quantity of a problem of size n through smaller problems. Example:

\[
T(n)=2T(n/2)+n
\]

describes two subproblems of size n/2 together with n units of work outside the recursion.

To prove a growth rate, we do not just manipulate formulas. We need to state a claim with clear quantifiers, and then prove that claim by induction.

### 1.1. Big-O upper bound

We want to prove:

\[
T(n)=O(g(n))
\]

By definition, there must exist two constants \(c>0\) and \(n_0\) such that:

\[
0\leq T(n)\leq c\,g(n)
\quad\text{for all }n\geq n_0
\]

Where:
- c is a fixed multiplier, independent of n.
- \(n_0\) is the threshold from which the inequality must hold.
- g(n) is the predicted growth function.
- Values smaller than \(n_0\) do not determine Big-O notation, yet still must be handled if used in the inductive step.

A proof does not need to find the smallest c. It only needs to find a finite c satisfying all conditions.

### 1.2. Big-Omega lower bound

To prove:

\[
T(n)=\Omega(g(n))
\]

we need constants \(d>0\) and \(n_0\) such that:

\[
T(n)\geq d\,g(n)\geq0
\quad\text{for all }n\geq n_0
\]

The constant d is usually chosen small enough so that the inequality holds in both the inductive step and the base cases.

### 1.3. Tight Theta bound

We have:

\[
T(n)=\Theta(g(n))
\]

when both sides are proved:

\[
d\,g(n)\leq T(n)\leq c\,g(n)
\quad\text{for all }n\geq n_0
\]

Two different thresholds can be used for the two proofs and then the larger threshold taken. The constants c and d are not required to be equal.

### 1.4. Constants must not depend on input size

In a Big-O proof, c must be a fixed constant. One cannot choose \(c=n\) in the inductive step and then call it a linear bound.

Similarly, \(n_0\) must be a fixed number. A statement that only holds when the threshold grows with n itself is not a Big-O proof.

### 1.5. Why must quantifiers be stated explicitly?

The following two statements differ:

- For each n, there exists a c possibly depending on n such that \(T(n)\leq c g(n)\).
- There exists a fixed c such that \(T(n)\leq c g(n)\) for all sufficiently large n.

Only the second statement proves Big-O. When using induction, we are proving a statement with the same constant c for all sizes in scope.

## 2. Three components of an inductive proof

An inductive proof for a recurrence usually has three parts:

1. Inductive statement: state precisely the bound to be proved.
2. Base case: verify the statement at one or more small sizes.
3. Inductive step: assume the statement holds for the subproblems and deduce it holds for the current size.

For recurrences with multiple different child sizes, strong induction is usually the most natural way to write it.

### 2.1. The statement to prove

For example, if predicting \(T(n)=O(n\log n)\), a concrete statement can be:

\[
P(n):\quad T(n)\leq c\,n\log_2 n
\]

We need to choose the domain of n so that the right-hand side expression is meaningful and large enough. For n = 1, \(n\log_2 n=0\), whereas T(1) is usually positive. Therefore, one can start from n = 2, or use a positive function such as \(n\log_2(n+1)\) in a general statement.

### 2.2. Base cases

If the recurrence only takes effect when n is greater than a threshold, one must check the sizes before that threshold.

For example, if the formula only applies for n ≥ 4 and each subproblem has size n/2, we must verify the small sizes that recursive calls can reach.

One should not write "the small cases are obvious" if the bound being used equals 0, if there is division by 0, or if the chosen constant is not yet large enough to cover them.

### 2.3. Inductive step

With strong induction, at step n we assume the statement holds for all integers m satisfying:

\[
1\leq m<n
\]

Then use this hypothesis for each subproblem size.

For example, if the recurrence contains \(T(\lfloor n/2\rfloor)\) and \(T(\lceil n/2\rceil)\), both indices are smaller than n when n ≥ 2. The strong hypothesis provides bounds for both calls.

### 2.4. Conclusion

After proving the base case and inductive step, we conclude the statement holds over the entire chosen domain. If the statement is \(T(n)\leq c g(n)\), with fixed c, we have the corresponding Big-O bound.

## 3. Why is strong induction usually suited to recurrences?

Ordinary induction assumes the statement holds at n−1 to prove it at n. Strong induction assumes the statement holds for all sizes smaller than n.

### 3.1. One subproblem

With:

\[
T(n)=T(n-1)+n
\]

the hypothesis at n−1 is usually enough to substitute directly into the recurrence. Strong induction is still valid, even if its full strength is not yet needed.

### 3.2. Multiple subproblems

With:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+f(n)
\]

we need bounds for both sizes. Strong induction directly expresses that the statement holds for all sizes smaller than n.

### 3.3. Child sizes not fixed by a single formula

An algorithm may generate subproblems of sizes \(n_1,n_2,\ldots,n_k\), where:

\[
0\leq n_i<n
\]

and the sum of sizes may equal n or be smaller than n. The strong hypothesis allows substituting bounds into all \(T(n_i)\) without separately proving each chain of inductive steps.

### 3.4. Necessary condition

Strong induction can only be used when every recursive call actually has size smaller than n. If a branch calls size n or larger again, the recurrence or size measure needs to be re-examined.

## 4. Choosing the guessed function before choosing constants

The constant c cannot fix a guess that grows too slowly.

### 4.1. Guessing from a recursion tree

For the recurrence:

\[
T(n)=aT(n/b)+f(n)
\]

the recursion tree suggests:
- Number of levels roughly \(\log_b n\).
- Number of nodes at level i roughly \(a^i\).
- Size of each node at level i roughly \(n/b^i\).
- Work at each node depends on f.

The total work across levels helps choose a function g(n) as the hypothesis.

### 4.2. Guessing from the Master theorem

When a recurrence satisfies the assumptions of the Master theorem, the theorem can give an asymptotic guess. Then, induction is a direct way to prove the guessed bound.

Not every recurrence satisfies the conditions of the Master theorem. For skewed child sizes, varying coefficients, or irregular terms, one may need a recursion tree, substitution, Akra–Bazzi, or another method to guess g(n).

### 4.3. The guess must be large enough to absorb non-recursive work

If the total recursive cost is already of order g(n), while f(n) also has the same order, the hypothesis needs enough slack to absorb f(n).

For example, with \(T(n)=2T(n/2)+n\), if we try g(n)=n then the two child calls already use up the entire c n budget, leaving the +n term unaccounted for. No fixed c resolves that inequality.

### 4.4. Do not confuse a wrong guess with a weak hypothesis

There are two situations:

- Function g(n) is smaller than the true solution: need to change the guess.
- Function g(n) has the right order but the inequality form lacks slack: need to strengthen the hypothesis.

For instance, the halving recurrence has solution \(n\log n\), so the O(n) hypothesis is a wrong guess. The recurrence summing two halves plus 1 has a linear solution, yet the form \(T(n)\leq cn\) can lack slack; the form \(T(n)\leq cn-d\) fixes this.

## 5. Template for choosing constants for an upper bound

Consider the general recurrence:

\[
T(n)=\sum_{i=1}^{k} a_i T(n_i)+f(n)
\]

where \(a_i\geq0\), every \(n_i<n\), and f(n) is non-negative in the domain under consideration.

We want to prove:

\[
T(n)\leq c\,g(n)
\]

### 5.1. Substituting the inductive hypothesis

Assume for all m < n:

\[
T(m)\leq c\,g(m)
\]

Then:

\[
T(n)\leq c\sum_{i=1}^{k}a_i g(n_i)+f(n)
\]

To deduce \(T(n)\leq c g(n)\), it suffices to prove:

\[
c\left(g(n)-\sum_{i=1}^{k}a_i g(n_i)\right)\geq f(n)
\]

### 5.2. Remainder of the guessed function

Set:

\[
\Delta(n)=g(n)-\sum_{i=1}^{k}a_i g(n_i)
\]

If \(\Delta(n)>0\), the inductive step condition becomes:

\[
c\geq\frac{f(n)}{\Delta(n)}
\]

We need a fixed c large enough for the inequality to hold for all n in the induction domain.

If there exists a constant C such that:

\[
\frac{f(n)}{\Delta(n)}\leq C
\]

for all sufficiently large n, we can choose c ≥ C.

### 5.3. Choosing c from base cases

Suppose we want the statement to hold for all n ≥ 1 and g(n)>0. With the finite base set \(1\leq n<N\), choose:

\[
c\geq
\max_{1\leq n<N}\frac{T(n)}{g(n)}
\]

Then increase c if needed to satisfy the inductive step condition.

Then a single c covers both the base cases and the inductive step.

### 5.4. When the remainder is non-positive

If \(\Delta(n)\leq0\) while f(n)>0, simple substitution cannot prove the bound using the chosen hypothesis form.

There are three possibilities:
- The guess g(n) is too small.
- The hypothesis form lacks an extra term to create slack.
- A different proof method is needed.

Do not keep increasing c indefinitely. If the remainder is non-positive, increasing c does not make the inequality better.

### 5.5. Constants and thresholds

One can choose c and threshold N in two ways:
- Find a threshold N so that the algebraic inequalities hold, then choose c large enough to cover the base cases.
- Choose c first, then find N so that the inductive step holds from N onward.

Both ways are valid if in the end there are a fixed c and N, and all cases smaller than N are checked.

## 6. Choosing the base threshold n₀

The base threshold is not a decorative number. It guarantees the mathematical conditions required for the recurrence and induction.

### 6.1. Where does the recurrence start?

An algorithm usually stops recursing when n ≤ n_base. The recurrence formula only applies for n larger than that threshold.

We must check separately every value in the stopping domain or exception domain.

### 6.2. Ensuring subproblems are smaller than n

For halving recurrences, n ≥ 2 ensures \(\lfloor n/2\rfloor<n\) and \(\lceil n/2\rceil<n\). For the \(T(n-1)\) recurrence, n ≥ 2 is needed.

If there are calls of sizes n−c, n/b, or \(\lfloor n/b\rfloor\), one must verify they are valid and smaller than n in the chosen domain.

### 6.3. Ensuring function g is positive

If the proof uses the ratio \(T(n)/g(n)\), we need g(n)>0 on the base domain. With \(g(n)=n\log n\), at n=1 the value equals 0. One can:
- Start the statement from n ≥ 2.
- Handle T(1) as a separate base case.
- Use an asymptotically equivalent function such as \(n\log(n+1)\), positive for n ≥ 1.

### 6.4. Ensuring auxiliary inequalities

We may need n sufficiently large so that:
- \(\log n\geq1\).
- \(n^p\) is larger than a lower-order term.
- A denominator is positive.
- A function is monotonic in the considered domain.
- Rounding can be ignored or rounding error absorbed.

State the condition explicitly as \(n\geq n_0\), without using an inequality that only holds "when n is large" without showing the threshold exists.

### 6.5. Base cases must match the hypothesis

If the hypothesis is:

\[
T(n)\leq c\,n\log_2 n
\]

then check at n=2, n=4, or the small values used as bases. If the stronger hypothesis is:

\[
T(n)\leq c\,n\log_2 n+d n
\]

one must check this exact form, with the same c and d at every size.

## 7. Example 1: Proving O(n log n) for a halving recurrence

Consider:

\[
T(n)=2T(n/2)+n
\]

with n being a power of 2, \(T(1)=1\), and the recurrence formula applying for n ≥ 2.

We predict:

\[
T(n)=O(n\log n)
\]

### 7.1. Changing variables to use induction

Since n is a power of 2, set:

\[
n=2^k
\]

and:

\[
U(k)=T(2^k)
\]

Then:

\[
U(k)=2U(k-1)+2^k
\]

with \(U(0)=1\).

The equivalent goal is to prove:

\[
U(k)=O(k2^k)
\]

### 7.2. Choosing the hypothesis

We try the statement:

\[
P(k):\quad U(k)\leq c\,k2^k
\]

for k ≥ 1.

Using k instead of n prevents the expression from hitting the \(\log 1=0\) issue at the base case k=0. We start from k=1 and handle U(0) when substituting into the first step if needed.

### 7.3. Base case

Compute:

\[
U(1)=2U(0)+2=2\cdot1+2=4
\]

The statement at k=1 requires:

\[
4\leq c\cdot1\cdot2
\]

Therefore we need:

\[
c\geq2
\]

### 7.4. Inductive step

Assume for all j satisfying \(1\leq j<k\):

\[
U(j)\leq c\,j2^j
\]

For k ≥ 2, the recurrence gives:

\[
U(k)=2U(k-1)+2^k
\]

Applying the hypothesis at k−1:

\[
U(k)\leq2\left(c(k-1)2^{k-1}\right)+2^k
\]

Simplify:

\[
U(k)\leq c(k-1)2^k+2^k
\]

\[
U(k)\leq(c(k-1)+1)2^k
\]

To obtain:

\[
U(k)\leq ck2^k
\]

we only need:

\[
c(k-1)+1\leq ck
\]

equivalent to:

\[
1\leq c
\]

### 7.5. Choosing the constant

The base case condition requires c ≥ 2. The inductive step condition requires c ≥ 1.

Choosing:

\[
c=2
\]

satisfies both.

Thus:

\[
U(k)\leq2k2^k
\]

Substituting \(2^k=n\) and \(k=\log_2 n\):

\[
T(n)\leq2n\log_2 n
\]

Therefore:

\[
\boxed{T(n)=O(n\log n)}
\]

### 7.6. What makes the proof close?

- The guessed function \(k2^k\) is large enough to absorb the \(2^k\) term.
- The constant c is chosen after considering both the base case and the inductive step.
- The hypothesis is used for the smaller size k.
- Each inequality is deduced from an explicit condition.

### 7.7. Proving the lower bound to get Theta

We can also prove:

\[
U(k)=\Omega(k2^k)
\]

Choose a constant d>0 and hypothesis:

\[
U(k)\geq d\,k2^k
\]

The base case k=1 requires:

\[
4\geq2d
\]

so d ≤ 2.

Assume \(U(k-1)\geq d(k-1)2^{k-1}\). Then:

\[
U(k)=2U(k-1)+2^k
\]

\[
U(k)\geq d(k-1)2^k+2^k
\]

\[
U(k)\geq(d(k-1)+1)2^k
\]

To deduce \(U(k)\geq dk2^k\), we need:

\[
d(k-1)+1\geq dk
\]

or:

\[
1\geq d
\]

Choosing d=1 satisfies both the base case and the inductive step. Therefore:

\[
U(k)\geq k2^k
\]

Combining both sides:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

on the domain of n being powers of 2. Rounded variants can be handled by induction on n with an appropriate threshold and constants.

## 8. Why does the O(n) hypothesis fail in the example above?

Suppose we try:

\[
T(n)\leq cn
\]

with the recurrence:

\[
T(n)=2T(n/2)+n
\]

Substituting the hypothesis into both subproblems:

\[
T(n)\leq2c(n/2)+n
\]

\[
T(n)\leq cn+n
\]

To deduce \(T(n)\leq cn\), we need:

\[
cn+n\leq cn
\]

This is equivalent to n ≤ 0, which does not hold for positive n.

### 8.1. Increasing c does not help

Whether c is 10, 100, or a million, the +n term remains intact after substituting the hypothesis. No fixed c makes \(cn+n\leq cn\).

### 8.2. Correct conclusion

The failed inductive step here is a sign that the O(n) guess is too small. The recursion tree also shows each level has total work of order n and there are about log n levels, so \(n\log n\) is a more suitable guess.

### 8.3. How to diagnose

When an inductive step fails, ask in order:
1. Does the constant c appear in the remainder with a positive coefficient?
2. Can a larger c be chosen to absorb the extra term?
3. If increasing c still does not help, is the function g(n) too small?
4. If g(n) has the right order, does the hypothesis need an added extra term?

Do not assume every failed inductive step is due to choosing c not large enough.

## 9. Example 2: Strengthening a linear hypothesis with a subtractive term

Consider the recurrence:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+1
\]

with \(T(1)=1\), applying for n ≥ 2.

We predict a linear solution because the sum of the two subproblem sizes equals n and each node adds only one unit of work.

### 9.1. Trying the simple hypothesis

Assume:

\[
T(m)\leq cm
\quad\text{for all }m<n
\]

Set:

\[
a=\lfloor n/2\rfloor,\quad b=\lceil n/2\rceil
\]

We have a+b=n. Substituting the hypothesis:

\[
T(n)\leq ca+cb+1
\]

\[
T(n)\leq cn+1
\]

This result does not yet give \(T(n)\leq cn\). The remainder +1 is not absorbed.

That does not prove the solution is non-linear. It only shows the current hypothesis form lacks slack.

### 9.2. Strengthening the statement

We try a stronger form:

\[
P(n):\quad T(n)\leq cn-d
\]

where c and d are positive constants.

Assume the statement holds for all m<n. With a and b as above:

\[
T(n)\leq(ca-d)+(cb-d)+1
\]

Since a+b=n:

\[
T(n)\leq cn-2d+1
\]

To deduce:

\[
T(n)\leq cn-d
\]

we only need:

\[
cn-2d+1\leq cn-d
\]

equivalent to:

\[
d\geq1
\]

### 9.3. Choosing c from the base case

For n=1, the statement requires:

\[
1=T(1)\leq c-d
\]

Therefore:

\[
c\geq d+1
\]

Choose d=1 and c=2. Then:

\[
T(n)\leq2n-1
\]

for all n≥1.

### 9.4. Exact result

In this recurrence, the actual equality is:

\[
T(n)=2n-1
\]

We can check:
- T(1)=1.
- If two subproblems have total size n and each subproblem has value \(2m-1\), then:

\[
T(n)=(2a-1)+(2b-1)+1
\]

\[
T(n)=2(a+b)-1=2n-1
\]

Thus the strengthened hypothesis is just enough to prove the linear solution.

### 9.5. Lesson learned

A stronger inductive hypothesis may contain an extra term that does not change the asymptotic order. The form \(2n-1\) is still O(n), yet has enough slack to absorb the additive constant at each node.

## 10. Example 3: Proving Theta(n²) for a linear recurrence

Consider:

\[
T(n)=T(n-1)+n
\]

with \(T(1)=1\).

Guess:

\[
T(n)=\Theta(n^2)
\]

We will prove the upper bound and lower bound separately.

### 10.1. Upper bound

To prove O(n²), try:

\[
T(n)\leq cn^2
\]

with c>0.

The base case n=1 requires:

\[
1\leq c
\]

Choose c≥1.

Assume:

\[
T(n-1)\leq c(n-1)^2
\]

Then:

\[
T(n)=T(n-1)+n
\]

\[
T(n)\leq c(n-1)^2+n
\]

Expand:

\[
T(n)\leq cn^2-2cn+c+n
\]

To have \(T(n)\leq cn^2\), we need:

\[
n\leq c(2n-1)
\]

For n≥1, we have \(n\leq2n-1\). Therefore c≥1 is sufficient.

Thus:

\[
T(n)\leq n^2
\]

with the choice c=1, and \(T(n)=O(n^2)\).

### 10.2. Lower bound

To prove \(\Omega(n^2)\), try:

\[
T(n)\geq dn^2
\]

with d>0.

The base case n=1 requires:

\[
1\geq d
\]

Assume:

\[
T(n-1)\geq d(n-1)^2
\]

We have:

\[
T(n)\geq d(n-1)^2+n
\]

To deduce \(T(n)\geq dn^2\), we need:

\[
d(n-1)^2+n\geq dn^2
\]

Simplify:

\[
n\geq d(2n-1)
\]

Since:

\[
\frac{n}{2n-1}\geq\frac12
\]

for n≥1, choosing d=1/2 is sufficient.

Therefore:

\[
T(n)\geq\frac12n^2
\]

and \(T(n)=\Omega(n^2)\).

### 10.3. Conclusion

Combining both sides:

\[
\boxed{T(n)=\Theta(n^2)}
\]

We do not need to find a closed-form solution to prove the growth order. Induction with appropriate constants is already enough.

## 11. Choosing constants for a lower bound

Lower bounds use logic similar to upper bounds, except the direction of the inequality reverses.

Consider the recurrence:

\[
T(n)=\sum_{i=1}^{k}a_iT(n_i)+f(n)
\]

with non-negative coefficients and costs.

We want to prove:

\[
T(n)\geq d\,g(n)
\]

### 11.1. Substituting the hypothesis

Assume for all m<n:

\[
T(m)\geq d\,g(m)
\]

Then:

\[
T(n)\geq d\sum_{i=1}^{k}a_i g(n_i)+f(n)
\]

To deduce \(T(n)\geq d g(n)\), we need:

\[
f(n)\geq d\left(g(n)-\sum_{i=1}^{k}a_i g(n_i)\right)
\]

If the remainder \(\Delta(n)\) is positive, the equivalent condition is:

\[
d\leq\frac{f(n)}{\Delta(n)}
\]

### 11.2. Choosing d from the induction domain

We choose d small enough so that:
- The statement holds on the base cases.
- The inductive step condition holds for all n in the considered domain.

If g(n)>0 on a finite base domain, one can require:

\[
d\leq
\min_{1\leq n<N}\frac{T(n)}{g(n)}
\]

then decrease d further if needed.

### 11.3. Do not choose d equal to 0

An inequality \(T(n)\geq0\) does not prove \(\Omega(g(n))\) for unboundedly growing g. The constant d must be positive and fixed.

### 11.4. A lower bound does not follow automatically from an upper bound

Proving O(g(n)) does not prove \(\Omega(g(n))\). An independent argument for the lower bound is needed, or an exact solution strong enough to imply both.

## 12. How to handle thresholds and small subproblems

A recurrence usually has the form:

\[
T(n)=
\begin{cases}
\text{base cost}, & n\leq n_b\\
\text{recurrence expression}, & n>n_b
\end{cases}
\]

The recursion stopping threshold \(n_b\) and the proof threshold \(n_0\) are related, though not necessarily equal.

### 12.1. Stopping threshold of the algorithm

\(n_b\) is the size at which the algorithm processes directly and no longer recurses. For example, a divide-and-conquer algorithm may switch to direct sorting when a segment has at most 16 elements.

### 12.2. Threshold of the inequality

\(n_0\) is the size from which the asymptotic bound is required to hold. One may choose \(n_0\) larger than \(n_b\) if auxiliary inequalities are needed.

### 12.3. Checking all base cases

If the recurrence stops when n≤16, the inductive proof needs to cover all base sizes to which the hypothesis applies, not just n=1.

If the algorithm has multiple cases by even/odd parity, each branch must be checked or a common bound covering all of them must be proved.

### 12.4. Rounding sizes

With the recurrence:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+f(n)
\]

the two child sizes can differ by one unit. We need to substitute bounds for both, and must not arbitrarily replace both with n/2 if doing so drops part of the cost or reverses an inequality.

### 12.5. Ensuring all indices lie in the hypothesis domain

If the hypothesis is only stated for m≥n0 while a recursive call has m<n0, the hypothesis cannot be applied to that call. There are two ways:
- State the hypothesis for all m≥1 and choose constants covering the small cases.
- Separate the small calls and use the base bound directly.

The first way is usually shorter if the function g is positive on the whole domain.

## 13. Stronger hypotheses may contain multiple terms

The form \(c g(n)\) does not always create enough slack. One can try:

\[
T(n)\leq c g(n)+h(n)
\]

or:

\[
T(n)\leq c g(n)-h(n)
\]

with h(n) having lower order than g(n), or being a constant.

### 13.1. Additive term

The form:

\[
T(n)\leq c g(n)+d h(n)
\]

can be useful if the recurrence generates a positive remainder not yet absorbed by g(n).

For example, when a division involves rounding, an O(1) or O(log n) term may appear. A hypothesis containing an extra term helps track this part.

### 13.2. Subtractive term

The form:

\[
T(n)\leq c g(n)-d
\]

can create fixed slack to absorb an additive constant at each step, as in the \(2n-1\) example.

### 13.3. Adding multiple components

In some proofs, we use:

\[
T(n)\leq c_1g_1(n)+c_2g_2(n)+\cdots+c_rg_r(n)
\]

Each component handles a different source of growth. One must choose coefficients so that the system of inequalities in the inductive step holds simultaneously.

### 13.4. Do not complicate the hypothesis pointlessly

A stronger hypothesis should make the inductive step easier to prove. If adding many parameters does not produce a closing inequality, it only makes the proof harder to read.

Add extra terms based on the specific remainder that appears after substituting the hypothesis, not arbitrarily.

## 14. Strong induction for recurrences with multiple subproblem sizes

Consider a general recurrence:

\[
T(n)=T(n_1)+T(n_2)+\cdots+T(n_k)+f(n)
\]

where each \(n_i<n\).

A suitable strong hypothesis is:

\[
P(n):\quad T(m)\leq c g(m)
\quad\text{for all }1\leq m\leq n
\]

In the proof step for n, we use the hypothesis for the \(n_i\).

### 14.1. Do not assume only at n−1

If n has subproblems of sizes \(\lfloor n/3\rfloor\), \(\lfloor 2n/3\rfloor\), or data-dependent sizes, a hypothesis at exactly n−1 cannot be substituted directly for all of them without an extra argument.

Strong induction solves this by assuming the statement holds for the entire domain smaller than n.

### 14.2. The sum of sizes does not necessarily equal n

An algorithm may create subproblems with overlapping data or with total size larger than n. Then, one cannot separately use \(n_1+\cdots+n_k=n\) if the equality does not hold.

We must keep the actual sizes in the expression:

\[
\sum_i g(n_i)
\]

and then prove the appropriate inequality.

### 14.3. Subproblems may have size 0

If a call has size 0, one must define T(0) or handle that branch as a base case. Do not apply a formula containing \(\log 0\) or division by 0.

### 14.4. Multi-branch recursion and coefficients

If there are a calls of the same size n/b, the total contribution is \(aT(n/b)\). Do not forget the coefficient a when substituting the hypothesis; this is a common cause of underestimating the bound.

## 15. Using a recursion tree to choose the hypothesis, then induction to prove it

Recursion trees and induction are two complementary tools.

### 15.1. Recursion trees answer the guessing question

We compute:
- Cost per node.
- Number of nodes per level.
- Number of levels.
- Total cost of leaves.
- Work outside recursion.

From there, guess g(n).

### 15.2. Induction answers whether the bound holds

After obtaining g(n), choose c, n0, and the statement. Induction checks that the bound is preserved when going from subproblems up to a problem of size n.

### 15.3. When the two methods do not match

If a recursion tree suggests g(n) yet simple induction does not close, check:
- Rounding.
- Terms at the leaves.
- Cost at each level.
- Additive constants.
- Whether the hypothesis has enough slack.

It may be necessary to change the form of the statement without changing the order of growth.

## 16. Common proof mistakes

### 16.1. Choosing c depending on n

If c grows with n, it is not a Big-O constant. Find a fixed c covering the entire domain.

### 16.2. Checking only one base case

If the recurrence only takes effect from n≥4 or has even/odd branches, one base case may not be enough. Check all required small sizes.

### 16.3. Omitting the second recursive call

For a recurrence splitting into two unequal parts, bounds must be substituted for both parts. Handling only one branch will miss work.

### 16.4. Using the hypothesis at n−1 for another size

If a subproblem has size \(\lceil n/2\rceil\), state clearly that it is smaller than n and use strong induction. Do not replace it with n−1 without justification.

### 16.5. Forgetting the non-recursive term

When substituting bounds for child calls, f(n) must be preserved. This is often the part that creates the need to strengthen the hypothesis.

### 16.6. Increasing c when the remainder has the wrong sign

If \(g(n)-\sum_i a_i g(n_i)\leq0\) while f(n)>0, increasing c does not help prove the bound in that form. Change g or add an extra term.

### 16.7. Ignoring small n

An asymptotic bound only needs to hold from n0 onward, but if induction starts from a base smaller than n0, intermediate values still must be controlled.

### 16.8. Using undefined logarithms

If g(n)=n log n, handle n=1 separately or choose an equivalent positive function on the entire domain such as n log(n+1).

### 16.9. Proving O and concluding Theta

An upper bound is not enough to conclude Theta. An independent lower bound is needed.

### 16.10. Failing to state the domain of n

If the recurrence only applies to powers of 2, the direct conclusion only covers that domain. To extend to all positive integers n, one must handle rounded variants or compare with neighboring sizes.

## 17. Practical workflow to close a proof

When needing to prove a recurrence solution has order g(n), follow this procedure.

1. **Write the recurrence accurately.** Record base cases, domain of applicability, rounding, and number of calls.
2. **Guess g(n).** Use a recursion tree, substitution, or a suitable theorem.
3. **Choose the statement form.** Start with \(T(n)\leq c g(n)\); if the remainder is insufficient, consider extra terms.
4. **Choose the induction domain.** Determine n0 so that the recurrence formula and auxiliary inequalities take effect.
5. **Write the strong hypothesis.** Assume the statement holds for all sizes smaller than n.
6. **Substitute every call.** Do not omit branches or coefficients.
7. **Simplify the remainder.** Separate the part containing c from f(n).
8. **Find conditions on c.** Determine what c must be greater than or less than.
9. **Check base cases.** Choose c to satisfy the small values at the same time.
10. **Prove the inductive step.** State clearly which inequality guarantees the conclusion.
11. **Repeat for the lower bound.** Use d>0 and the appropriate inequality direction.
12. **Conclude with the right notation.** Conclude O, Omega, or Theta only according to the bounds proved.
13. **Check scope.** State clearly whether the result is for powers of b, all integers, or a specific parameter domain.

## 18. Template for presenting a proof

The following template can be used to write a clear solution:

**Goal.** Prove \(T(n)=O(g(n))\).

**Hypothesis.** Choose c>0 and prove \(T(m)\leq c g(m)\) for all m in the induction domain.

**Base case.** Check each m in the base set. From this obtain the condition \(c\geq C_0\).

**Inductive step.** Assume the bound holds for all sizes smaller than n. Substitute these bounds into the recurrence:

\[
T(n)\leq c\sum_i a_i g(n_i)+f(n)
\]

**Constant condition.** Prove:

\[
f(n)\leq c\left(g(n)-\sum_i a_i g(n_i)\right)
\]

for all n≥n0. Choose c large enough to simultaneously satisfy both the base case and the inductive step.

**Conclusion.** Deduce \(T(n)\leq c g(n)\) for all n in the proved domain, so \(T(n)=O(g(n))\).

For lower bounds, reverse the inequality sign and choose d>0 according to the corresponding condition. For Theta, present two separate proofs.

## 19. Self-check exercises

### Exercise 1: Definition of Big-O

To prove \(T(n)=O(g(n))\), what needs to be chosen?

**Reference answer:** Two fixed constants c>0 and n0 such that \(T(n)\leq c g(n)\) for all n≥n0.

### Exercise 2: Constant depending on n

A solution chooses \(c=n\) to prove \(T(n)\leq c n\). Is this an O(n) proof?

**Reference answer:** No. The constant in Big-O must not depend on n.

### Exercise 3: Strong induction

Why does a recurrence with two subproblems of sizes \(\lfloor n/2\rfloor\) and \(\lceil n/2\rceil\) usually use strong induction?

**Reference answer:** We need the hypothesis to hold for all sizes smaller than n in order to apply it to both calls. Strong induction directly expresses that.

### Exercise 4: Guess too small

For \(T(n)=2T(n/2)+n\), why does the O(n) hypothesis not close?

**Reference answer:** Substituting \(T(n/2)\leq c(n/2)\) for both branches gives \(T(n)\leq cn+n\), which cannot imply \(T(n)\leq cn\) for fixed c. The correct guess is O(n log n).

### Exercise 5: Choosing c

In the O(n log n) proof for the halving recurrence in the lesson, what minimum c does the inductive step condition require?

**Reference answer:** c≥1; the base case condition k=1 requires c≥2, so choosing c=2 satisfies both.

### Exercise 6: Choosing a threshold

If a recurrence only holds for n≥8, can the inductive step start at n=2?

**Reference answer:** No, unless there is another formula or argument for the range 2 through 7. One must handle base cases and choose a threshold matching the recurrence's domain.

### Exercise 7: Strengthened hypothesis

For \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+1\), why is the form \(T(n)\leq cn\) not enough?

**Reference answer:** Substitution gives \(T(n)\leq cn+1\). The +1 term is not absorbed. The form \(T(n)\leq cn-d\) creates slack.

### Exercise 8: Choosing d

In the form \(T(n)\leq cn-d\) of the example above, what condition on d does the inductive step require?

**Reference answer:** \(d\geq1\), because the two subproblems produce a subtraction of 2d while the recurrence adds 1.

### Exercise 9: Lower bound

To prove \(T(n)=\Omega(g(n))\), what properties must the constant d have?

**Reference answer:** d must be positive, fixed, and make \(T(n)\geq d g(n)\) hold from some threshold onward.

### Exercise 10: Theta bound

We have proved \(T(n)=O(n^2)\). Can we conclude \(T(n)=\Theta(n^2)\) yet?

**Reference answer:** Not yet. We still need to prove \(T(n)=\Omega(n^2)\).

### Exercise 11: Linear recurrence

For \(T(n)=T(n-1)+n\), what growth guess is appropriate?

**Reference answer:** \(\Theta(n^2)\), because the sum of terms from 1 to n is quadratic.

### Exercise 12: Rounding

In a recurrence with floor and ceil, why should we not replace both child sizes with n/2 without explanation?

**Reference answer:** Because actual child sizes can differ by one unit; one must prove the inequality still holds after rounding.

### Exercise 13: Remainder

Set \(\Delta(n)=g(n)-\sum_i a_i g(n_i)\). For an upper bound, what basic condition needs to be checked?

**Reference answer:** We need \(c\Delta(n)\geq f(n)\). If \(\Delta(n)\leq0\) while f(n)>0, simple substitution cannot close.

### Exercise 14: Finite base

If g(n)>0 and there is a finite base set, how can c be chosen to cover those cases?

**Reference answer:** Choose c no smaller than \(\max T(n)/g(n)\) over the base set, then increase c if needed for the inductive step.

### Exercise 15: Scope of conclusion

A proof only considers n as powers of 2. Can we automatically conclude the same bound for all positive integers?

**Reference answer:** No. One must handle rounded recurrences or compare arbitrary sizes with neighboring powers of 2.

## 20. Key takeaways

An asymptotic recurrence proof needs three coordinated components: guessing the right growth function, choosing fixed constants, and choosing an appropriate base threshold. Big-O bounds require \(T(n)\leq c g(n)\) from some threshold onward; Big-Omega bounds require \(T(n)\geq d g(n)\) with d>0; Theta requires both.

Strong induction is suited when a recurrence step calls multiple subproblems of different sizes. The hypothesis must cover all sizes smaller than n, and all base cases must be checked with the same constants.

If substitution produces an insufficient remainder, identify the cause. A guess that is too small needs to be replaced by an appropriate growth function, such as moving from n to \(n\log n\) in the halving recurrence. If the growth order is right yet slack is lacking, one can strengthen the hypothesis with an extra term, such as \(cn-d\) for the halving-and-adding-1 recurrence.

Finally, choose c and d from both the base conditions and the inductive step; choose n0 so that the formula, logarithms, rounding, and auxiliary inequalities are all valid. A solution is complete only when the constants do not depend on n, every recursive call is covered, and the O, Omega, or Theta conclusion matches precisely what was proved.
