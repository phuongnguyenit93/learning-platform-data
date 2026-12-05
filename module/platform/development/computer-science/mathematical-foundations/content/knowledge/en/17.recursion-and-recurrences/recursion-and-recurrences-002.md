# Recurrence relations, initial conditions, and solutions

In the **Recursion and Recurrences** chapter, this lesson presents how to describe a sequence using a recurrence relation, the role of initial conditions, and how to find solutions to that relation. A recurrence relation specifies how to produce a term from preceding terms; initial conditions determine the starting point. Both components must go together to determine a specific sequence.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; it also develops the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Recurrence relations are an important tool for describing sequences, recursive algorithms, execution steps, memory, and processes built from previous states.

After this lesson, learners will be able to:

- Identify recurrence relations, recurrence order, and necessary initial conditions.
- Explain why a recurrence rule and initial conditions together determine a sequence.
- Compute initial terms and check a candidate formula.
- Find closed-form solutions for some first-order and second-order linear recurrence relations with constant coefficients.
- Use the characteristic equation for distinct roots and repeated roots.
- Handle some simple non-homogeneous recurrences.
- Prove solution formulas by induction and verify initial conditions.
- Relate recurrences to recursive algorithm analysis.

## 1. What is a recurrence relation?

A **recurrence relation** describes a term of a sequence in terms of one or more preceding terms. For instance:

\[
a_n=a_{n-1}+3,\qquad n\ge1
\]

specifies that each term equals the immediately preceding term plus 3.

A recurrence relation typically consists of:

- **Recurrence rule:** the formula determining a new term from preceding terms.
- **Initial conditions:** one or more starting values of the sequence.
- **Index domain:** the values of `n` for which the rule applies.

For example, the rule `aₙ=aₙ₋₁+3` does not uniquely determine a sequence if `a₀` is unknown. If we additionally give `a₀=2`, we have:

\[
a_0=2,\quad a_1=5,\quad a_2=8,\quad a_3=11,\ldots
\]

If we replace the initial condition with `a₀=10`, the rule remains the same, but the resulting sequence is `10,13,16,19,...`.

Therefore, when a problem asks for a sequence or a recurrence solution, we must read both the rule and the initial conditions.

## 2. Order of a recurrence relation and number of initial conditions

For a linear recurrence of the form:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
\]

where `cₖ≠0`, we call this a recurrence of order `k`. To determine the sequence under this rule, we usually need `k` consecutive initial values:

\[
a_0,a_1,\ldots,a_{k-1}.
\]

Once those values are available, the rule can compute `aₖ`, then `aₖ₊₁`, and subsequent terms.

For example, the Fibonacci recurrence:

\[
F_n=F_{n-1}+F_{n-2},\qquad n\ge2
\]

requires two initial conditions `F₀=0` and `F₁=1`. If only `F₀=0` is given, `F₁` is unknown, so the sequence cannot be uniquely determined.

The number of initial conditions needed depends on the form and domain of the recurrence. For nonlinear recurrences or recurrences with coefficients depending on `n`, we must also check whether the rule uniquely determines the next term.

## 3. Computing initial terms from a recurrence

Before finding a closed-form formula, compute a few initial terms directly from the initial conditions and the rule.

Consider:

\[
a_0=1,\qquad a_n=2a_{n-1}+1\quad(n\ge1).
\]

We compute successively:

\[
\begin{aligned}
a_1&=2\cdot1+1=3,\\
a_2&=2\cdot3+1=7,\\
a_3&=2\cdot7+1=15,\\
a_4&=2\cdot15+1=31.
\end{aligned}
\]

The initial terms are `1,3,7,15,31,...`. We may conjecture `aₙ=2ⁿ⁺¹−1`, but a sequence of a few terms only suggests a formula; we need to prove the formula holds for all `n` in the domain.

## 4. First-order recurrence with constant addition

Consider the sequence:

\[
a_0=A,\qquad a_n=a_{n-1}+d\quad(n\ge1),
\]

where `A,d` are constants.

Each step adds `d`:

\[
\begin{aligned}
a_1&=A+d,\\
a_2&=A+2d,\\
a_3&=A+3d.
\end{aligned}
\]

Hence the closed-form solution is:

\[
\boxed{a_n=A+nd.}
\]

### Proof by induction

Let `P(n): aₙ=A+nd`.

**Base case:** `n=0`, we have `a₀=A=A+0·d`.

**Inductive step:** assume `aₖ=A+kd`. Then:

\[
\begin{aligned}
a_{k+1}&=a_k+d\\
&=A+kd+d\\
&=A+(k+1)d.
\end{aligned}
\]

Thus the formula holds for all `n≥0`.

This is an arithmetic progression. The case `d=0` gives a constant sequence `aₙ=A`.

## 5. First-order recurrence with constant multiplication

Consider:

\[
a_0=A,\qquad a_n=ra_{n-1}\quad(n\ge1),
\]

where `r` is a constant. We have:

\[
a_1=Ar,\quad a_2=Ar^2,\quad a_3=Ar^3.
\]

The closed-form solution is:

\[
\boxed{a_n=Ar^n.}
\]

The inductive proof is similar: base case `a₀=A`; if `aₖ=Arᵏ` then `aₖ₊₁=raₖ=Arᵏ⁺¹`.

This is a geometric progression. If `r=0`, the sequence has `a₀=A` and all subsequent terms equal 0. If `A=0`, the entire sequence equals 0.

## 6. First-order non-homogeneous linear recurrence

A commonly encountered form is:

\[
a_0=A,\qquad a_n=ca_{n-1}+d\quad(n\ge1),
\]

with `c,d` constants. This is a first-order non-homogeneous linear recurrence because of the added term `d`.

If `c≠1`, the solution is:

\[
\boxed{a_n=c^nA+d\frac{c^n-1}{c-1}.}
\]

It can be written equivalently as:

\[
a_n=\left(A-\frac{d}{1-c}\right)c^n+\frac{d}{1-c}.
\]

If `c=1`, the recurrence becomes `aₙ=aₙ₋₁+d`, so:

\[
\boxed{a_n=A+nd.}
\]

### Example

With:

\[
a_0=0,\qquad a_n=2a_{n-1}+1,
\]

we have `c=2`, `d=1`, `A=0`. Therefore:

\[
a_n=2^n\cdot0+\frac{2^n-1}{2-1}
=\boxed{2^n-1}.
\]

Check: `a₀=0`, `a₁=1`, `a₂=3`, `a₃=7`, matching the recurrence.

## 7. Checking whether a candidate formula is a solution

A sequence `aₙ` is a solution to the recurrence when simultaneously:

1. The formula satisfies all initial conditions.
2. Substituting the formula into both sides of the recurrence relation yields an equality for every index where the recurrence applies.

For example, propose `aₙ=2ⁿ⁺¹−1` for the recurrence:

\[
a_0=1,\qquad a_n=2a_{n-1}+1.
\]

The initial condition is satisfied because `2⁰⁺¹−1=1`. For `n≥1`:

\[
\begin{aligned}
2a_{n-1}+1
&=2(2^n-1)+1\\
&=2^{n+1}-1\\
&=a_n.
\end{aligned}
\]

Thus the formula is a solution.

If a formula only satisfies the recurrence without satisfying the initial conditions, it is still a solution to the recurrence equation in a broad sense, but not a solution to the initial-value problem under consideration. The initial conditions select the unique sequence from the family of possible solutions.

## 8. Homogeneous linear recurrences with constant coefficients

A `k`-th order homogeneous linear recurrence with constant coefficients has the form:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
\qquad n\ge k,
\]

where the coefficients `c₁,...,cₖ` do not depend on `n` and there is no added forcing term.

We search for solutions by trying the power form:

\[
a_n=r^n.
\]

Substituting into the recurrence:

\[
r^n=c_1r^{n-1}+c_2r^{n-2}+\cdots+c_kr^{n-k}.
\]

For `r` nonzero, divide by `rⁿ⁻ᵏ` to obtain the characteristic equation:

\[
\boxed{r^k-c_1r^{k-1}-c_2r^{k-2}-\cdots-c_k=0.}
\]

The roots of the characteristic equation determine the form of the general solution of the recurrence. Then we use the initial conditions to find the unknown constants.

## 9. Distinct characteristic roots

For a `k`-th order recurrence, if the characteristic equation has `k` distinct roots `r₁,...,rₖ` (over the complex numbers if needed), the general solution has the form:

\[
\boxed{a_n=C_1r_1^n+C_2r_2^n+\cdots+C_kr_k^n.}
\]

The constants `Cᵢ` are determined from the `k` initial conditions.

### Example: second-order recurrence with two distinct roots

Consider:

\[
\begin{cases}
a_0=2,\\
a_1=5,\\
a_n=5a_{n-1}-6a_{n-2},&n\ge2.
\end{cases}
\]

Characteristic equation:

\[
r^2-5r+6=0
\]

factors into:

\[
(r-2)(r-3)=0.
\]

The two roots are 2 and 3, so:

\[
a_n=C_1 2^n+C_2 3^n.
\]

Using initial conditions:

\[
C_1+C_2=2,
\]

\[
2C_1+3C_2=5.
\]

Solving the system gives `C₁=1`, `C₂=1`. Therefore:

\[
\boxed{a_n=2^n+3^n.}
\]

Check the first two terms: `a₀=1+1=2`, `a₁=2+3=5`. Substituting the formula into the recurrence also gives:

\[
5(2^{n-1}+3^{n-1})-6(2^{n-2}+3^{n-2})
=2^n+3^n.
\]

Thus the formula satisfies both the recurrence equation and the initial conditions.

## 10. Repeated characteristic roots

If the characteristic equation has a root `r` of multiplicity `m`, the corresponding solutions are not just copies of `rⁿ`. We need the independent forms:

\[
r^n,\quad nr^n,\quad n^2r^n,\quad\ldots,\quad n^{m-1}r^n.
\]

Therefore, for a root `r` of multiplicity `m`, the corresponding part of the solution has the form:

\[
\boxed{(C_0+C_1n+\cdots+C_{m-1}n^{m-1})r^n.}
\]

### Example: double root

Consider:

\[
\begin{cases}
a_0=1,\\
a_1=6,\\
a_n=6a_{n-1}-9a_{n-2},&n\ge2.
\end{cases}
\]

Characteristic equation:

\[
r^2-6r+9=(r-3)^2=0.
\]

The root `r=3` has multiplicity 2. General solution:

\[
a_n=(C_0+C_1n)3^n.
\]

From `a₀=1`, it follows that `C₀=1`. From `a₁=6`:

\[
(1+C_1)3=6\quad\Rightarrow\quad C_1=1.
\]

Thus:

\[
\boxed{a_n=(n+1)3^n.}
\]

Repeated roots are the reason polynomial factors in `n` are needed; if we only wrote `C·3ⁿ`, we could not simultaneously satisfy two arbitrary initial conditions of a second-order recurrence.

## 11. Complex roots case

A characteristic equation with real coefficients can still have complex roots. If `r=α+iβ` is a root, then its conjugate `α−iβ` is also a root.

The two components:

\[
C_1(\alpha+i\beta)^n+C_2(\alpha-i\beta)^n
\]

can be combined to write the real solution in a form involving amplitude and trigonometric functions. If expressing the solution with complex numbers, one must choose appropriate conjugate constants so that the final sequence is real-valued when the initial conditions and recurrence coefficients are real.

At an introductory level, it is important not to discard complex roots from the characteristic equation. Complex roots still contribute to producing the real solution of the sequence, often leading to oscillation combined with growth or decay.

## 12. Non-homogeneous recurrences

A non-homogeneous linear recurrence has the form:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}+g(n),
\]

where `g(n)` is the forcing term. The solution is usually found by adding:

\[
\text{general solution}
=\text{homogeneous solution}
+\text{a particular solution}.
\]

The homogeneous solution solves the equation obtained by setting `g(n)=0`. A particular solution is a specific sequence satisfying the non-homogeneous recurrence. The form of the particular solution is usually guessed based on the form of `g(n)`, then substituted to determine coefficients; if the guessed form overlaps with the homogeneous solution, it must be multiplied by an appropriate power of `n`.

### Example: constant additive term

Consider:

\[
a_0=0,\qquad a_n=2a_{n-1}+1.
\]

The corresponding homogeneous recurrence is:

\[
a_n=2a_{n-1},
\]

which has solution `C·2ⁿ`. We try a constant particular solution `p`. Substituting into the recurrence:

\[
p=2p+1\quad\Rightarrow\quad p=-1.
\]

Thus the general solution is:

\[
a_n=C2^n-1.
\]

Using `a₀=0`, we get `C−1=0`, so `C=1`. Result:

\[
\boxed{a_n=2^n-1.}
\]

This is the same example solved by iteration earlier, now viewed through a homogeneous solution and a particular solution.

## 13. Recurrences and recursive algorithms

A recursive algorithm calls itself on subproblems. The number of execution steps or amount of memory can be described by a recurrence relation.

### Example: binary search algorithm

For a sorted array with `n` elements, each step of binary search eliminates roughly half of the elements. Ignoring the constant cost of comparisons, the number of steps has the form:

\[
T(n)=T(\lfloor n/2\rfloor)+c,
\]

with `T(1)` as a base value and `c` as the per-step cost. The recursion depth is proportional to `log₂ n`, so:

\[
T(n)=\Theta(\log n).
\]

This relation reflects the number of times the input size is halved before reaching the base case.

### Example: Tower of Hanoi

To move `n` disks, the algorithm moves `n−1` disks to an auxiliary peg, moves the largest disk, and then moves `n−1` disks onto the target peg. The number of steps satisfies:

\[
T(0)=0,\qquad T(n)=2T(n-1)+1.
\]

Solving the recurrence yields:

\[
\boxed{T(n)=2^n-1.}
\]

Therefore the number of steps grows exponentially. An algorithm with a short recursive description can still require a very large amount of time as the input size grows.

## 14. Proving solutions by induction

After finding a closed-form formula, we should prove that it satisfies the recurrence and initial conditions. For a `k`-th order recurrence, the inductive step usually uses the `k` previous hypotheses.

For example, with Fibonacci:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}.
\]

Suppose a formula `G(n)` has been proposed. To prove `Fₙ=G(n)`, we need to:

1. Check `G(0)=F₀` and `G(1)=F₁`.
2. Assume `Fₖ=G(k)` and `Fₖ₊₁=G(k+1)`.
3. Use the recurrence to write `Fₖ₊₂=Fₖ₊₁+Fₖ`.
4. Substitute the inductive hypotheses and prove the result equals `G(k+2)`.

For higher-order recurrences, the number of initial values and the number of inductive hypotheses used must match the order of the recurrence. One cannot use a single initial condition to prove a second-order recurrence without additional information.

## 15. Uniqueness of a sequence given sufficient initial conditions

Consider a recurrence determining the next term from previous terms, for example:

\[
a_n=F(n,a_{n-1},\ldots,a_{n-k}).
\]

If `k` consecutive initial values are known and the function `F` uniquely determines one result for each valid input tuple, then the sequence is uniquely determined.

This can be proved by induction. Two sequences `aₙ` and `bₙ` both satisfy the recurrence and share the same `k` initial conditions. They are equal at the initial indices. Assume they are equal at the indices before `n`; substituting into the same rule `F`, we obtain the same value at index `n`. Therefore they are equal at all indices.

This explains the role of initial conditions: they not only help compute the initial terms, but also select a unique solution from the solution family of the recurrence relation.

## 16. Common mistakes

| Mistake | Why it is wrong or insufficient | How to fix |
|---|---|---|
| Stating only the recurrence without initial conditions | Multiple sequences may satisfy the same rule | Provide enough initial values according to the recurrence order |
| Confusing the starting index | The formula may use `a₀` while the recurrence starts at `n=1` or vice versa | State the index domain clearly and check the initial terms |
| Finding a formula and only checking a few terms | A few examples do not prove the general formula | Substitute into the recurrence and prove by induction |
| Using wrong signs in the characteristic equation | Characteristic polynomial coefficients do not match the recurrence | Substitute `rⁿ` directly into the recurrence before forming the equation |
| Ignoring repeated roots | Missing independent solutions to satisfy initial conditions | For a root of multiplicity `m`, use `n^j r^n` for `j=0,...,m−1` |
| Dropping complex roots | May lose essential components of the real solution | Keep conjugate complex roots or convert to trigonometric form |
| Applying homogeneous formulas to a recurrence with an additive term | Ignores the effect of `g(n)` | Find an additional particular solution or use an appropriate method |
| Not checking the particular solution | The general formula may fail the initial conditions | Use the initial conditions to determine all constants |
| Confusing step-count recurrence with data sequence formula | May omit the per-call work cost | Clearly identify the quantity being counted and the cost per step |

## 17. Procedure for solving a recurrence problem

When encountering a recurrence relation, proceed in order:

1. **Identify the sequence to describe:** note the meaning of `aₙ` or `T(n)`.
2. **Record the index domain:** determine whether the recurrence starts at `n=1`, `n=2`, or another value.
3. **Check initial conditions:** determine how many starting values are given and whether they are complete.
4. **Compute a few initial terms:** use them to understand the rule and catch index mismatches.
5. **Identify the recurrence type:** first-order, linear with constant coefficients, homogeneous, or non-homogeneous.
6. **Choose a method:** direct iteration, transforming the recurrence, characteristic equation, or finding a particular solution.
7. **Use initial conditions:** determine the constants in the general solution.
8. **Verify the solution:** substitute the formula into the recurrence and each initial condition.
9. **Prove:** use induction to confirm the formula over the entire index domain.
10. **Interpret:** if the recurrence describes an algorithm, translate the solution into a statement about time or memory.

Before concluding, ask yourself:

- Does the rule uniquely determine the next term?
- Are there enough initial conditions?
- Is the order of the recurrence identified correctly?
- Does the characteristic equation have repeated or complex roots?
- Is there a non-homogeneous term that needs separate handling?
- Does the formula satisfy both the recurrence and the initial conditions?

## 18. Key takeaways

- A recurrence relation determines new terms from previous terms; initial conditions determine the starting point.
- A `k`-th order recurrence typically requires `k` consecutive initial values to uniquely determine the sequence.
- Constant-addition recurrences produce arithmetic progressions; constant-multiplication recurrences produce geometric progressions.
- Homogeneous linear recurrences with constant coefficients are solved via the characteristic equation.
- Distinct characteristic roots produce `rᵢⁿ` components; repeated roots require polynomial factors in `n`.
- Non-homogeneous recurrences require considering both the homogeneous solution and a particular solution.
- A solution formula must satisfy both the recurrence equation and all initial conditions.
- Induction is the way to confirm closed-form formulas; recurrences are the tool for describing recursive algorithms and analyzing their growth.
