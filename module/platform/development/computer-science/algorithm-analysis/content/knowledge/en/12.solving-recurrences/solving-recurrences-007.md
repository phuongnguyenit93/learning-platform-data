# Substitution method and proving upper bounds by induction

The substitution method is a way to solve a recurrence relation by **guessing the form of the bound**, and then proving that guess by induction. We can rely on recurrence expansion, recursion trees, known theorems, or intuition about growth rates to propose a hypothesis such as \(T(n)=O(n\log n)\). The essential part is proving that the hypothesis holds for all sufficiently large input sizes.

An algebraic manipulation that looks plausible is not yet a proof. When using induction, one must identify the base case, state a strong enough inductive hypothesis, substitute the hypothesis into the recurrence, and verify the remaining inequality. Many proofs fail because they choose too small a constant, omit base sizes, or guess a bound of the right order but lack slack for the inductive step to close.

This lesson belongs to the **Solving Recurrences** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, problem hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

After this lesson, learners will be able to:

- Explain the substitution method and the role of inductive proof.
- Guess an asymptotic bound from expanding a recurrence.
- Choose suitable constants and threshold \(n_0\) to prove an upper bound.
- Use strong induction when a recurrence depends on multiple smaller sizes.
- Handle floor, ceiling terms, and base sizes.
- Recognize when an inductive hypothesis is too weak and know how to strengthen it.
- Prove O bounds for linear, halving, and divide-and-conquer recurrences.
- Distinguish proving an O upper bound from proving a tight Θ bound.

## 1. What is the substitution method?

Consider an algorithm whose running time \(T(n)\) is described by a recurrence. Example:

\[
T(n)=T(n-1)+n,\qquad T(1)=1
\]

We can expand:

\[
\begin{aligned}
T(n)
&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=\cdots\\
&=T(1)+2+3+\cdots+n
\end{aligned}
\]

The sum of integers from 1 to n has order Θ(n²), so we conjecture:

\[
T(n)=\Theta(n^2)
\]

The expansion suggests the form of the solution, but to prove an upper bound O(n²), we need to show there exist a constant c > 0 and threshold \(n_0\) such that:

\[
T(n)\le c n^2
\]

for all sufficiently large n.

The substitution method performs two tasks:

1. **Guess:** propose a bound whose form matches the recurrence.
2. **Prove:** use induction to confirm that the bound holds.

The name "substitution method" comes from substituting the inductive hypothesis for smaller values into the right-hand side of the recurrence. It does not mean merely plugging in a few values of n to guess a pattern.

### 1.1. Why is induction needed?

A recurrence relates \(T(n)\) to values such as \(T(n-1)\), \(T(\lfloor n/2\rfloor)\), or \(T(n/3)\). If we already know an inequality holds for smaller sizes, we can use it to prove the inequality at n.

The structure of the proof is typically:

- Base case: confirm the bound holds at one or more small sizes.
- Inductive hypothesis: assume the bound holds for sizes smaller than n.
- Inductive step: use the recurrence and hypothesis to prove the bound holds at n.

For recurrences that can call multiple different child sizes, strong induction is usually convenient: assume the statement holds for all sizes from the base case up to n - 1, instead of only assuming it holds at n - 1.

### 1.2. How is an O upper bound stated?

To prove:

\[
T(n)=O(f(n))
\]

we need to find constants c > 0 and \(n_0\) such that:

\[
T(n)\le c f(n)
\]

for all \(n\ge n_0\).

The constant c does not need to be the smallest possible value. We only need to choose a constant large enough for the inequality to hold from some threshold onward.

This allows handling base cases separately. If a formula does not yet hold at n = 1 or n = 2 but holds from n = 10 onward, we can choose \(n_0=10\), provided the smaller values are properly handled when applying induction.

### 1.3. O, Ω, and Θ bounds

The substitution method can be used to prove both upper bounds and lower bounds:

- Upper bound: assume \(T(n)\le c f(n)\).
- Lower bound: assume \(T(n)\ge c f(n)\) with c > 0.
- Tight bound: prove both, thereby concluding \(T(n)=\Theta(f(n))\).

This lesson focuses on proving upper bounds by induction. When only \(T(n)=O(f(n))\) has been proved, one must not conclude \(T(n)=\Theta(f(n))\) without a corresponding lower bound.

## 2. Template for proving an upper bound by induction

Suppose we want to prove:

\[
T(n)\le c f(n)
\]

for all sufficiently large n.

We can carry this out in the following steps.

### Step 1: Identify the domain of n and base cases

Read the recurrence to know whether n is a positive integer, a power of a number, or belongs to another domain. Determine the values of T at the sizes where the recurrence stops.

If the recurrence has the form \(T(n)=2T(n/2)+g(n)\), the domain of n can be simplified by considering n as a power of 2. If a result for all integers is desired, one must handle floor, ceil, or prove a suitable enveloping bound.

### Step 2: Guess the form of f(n)

Use expansion, a recursion tree, familiar sums, or learned theorems to guess the order of growth.

Examples:

\[
T(n)=T(n-1)+\Theta(1)
\]

suggests f(n) = n.

\[
T(n)=T(n/2)+\Theta(1)
\]

suggests f(n) = log n.

\[
T(n)=2T(n/2)+\Theta(n)
\]

suggests f(n) = n log n.

### Step 3: State a strong enough statement

Write clearly the statement to prove, for example:

\[
P(n): T(n)\le c n\log_2 n
\]

If the inductive step does not close, it may be necessary to add a slack term or change the form of the bound.

### Step 4: Check the base case

Substitute the base sizes into the statement. If the formula contains \(\log n\), note \(\log 1=0\); a bound of the form \(c n\log n\) cannot bound a positive value T(1) at n = 1. One can choose base n = 2, or use the form \(c n\log n+d n\).

### Step 5: Assume the statement holds at smaller sizes

With strong induction, assume:

\[
T(k)\le c f(k)
\]

for all k from the base domain to n - 1.

If the recurrence only uses \(T(n-1)\), the hypothesis at n - 1 may suffice. If it uses multiple child sizes or sizes that do not decrease by a fixed unit, strong induction is usually more natural.

### Step 6: Substitute the hypothesis into the recurrence

For example, if:

\[
T(n)=2T(n/2)+n
\]

then the inductive hypothesis gives:

\[
T(n/2)\le c\frac n2\log_2(n/2)
\]

Substituting in:

\[
T(n)\le 2c\frac n2\log_2(n/2)+n
\]

### Step 7: Prove the remaining inequality

Simplify the right-hand side and choose c large enough so that it does not exceed the guessed bound.

If a positive term remains that cannot be absorbed, check whether a larger c can be chosen, the base threshold can be raised, or the inductive hypothesis can be strengthened.

### Step 8: Conclude with the exact scope

Once both the base case and the inductive step hold, conclude the bound proved for all n in the considered domain. State clearly if the result applies only to powers of 2 or to sufficiently large n.

## 3. Example 1: Unit-decrement recurrence with linear cost

Consider:

\[
T(n)=T(n-1)+n,\qquad T(1)=1
\]

We guess \(T(n)=O(n^2)\), because the sum of costs across levels is:

\[
2+3+\cdots+n=O(n^2)
\]

We will prove there exists c such that:

\[
T(n)\le c n^2
\]

for all n ≥ 1.

### 3.1. Inductive base

At n = 1:

\[
T(1)=1
\]

We need:

\[
1\le c
\]

Choosing c ≥ 1 is sufficient.

### 3.2. Inductive hypothesis

Assume for some n > 1:

\[
T(n-1)\le c(n-1)^2
\]

### 3.3. Inductive step

From the recurrence:

\[
T(n)=T(n-1)+n
\]

Substituting the inductive hypothesis:

\[
\begin{aligned}
T(n)
&\le c(n-1)^2+n\\
&=c(n^2-2n+1)+n\\
&=cn^2-2cn+c+n
\end{aligned}
\]

To prove \(T(n)\le cn^2\), we only need:

\[
-2cn+c+n\le0
\]

Or:

\[
c(2n-1)\ge n
\]

For n ≥ 1, choosing c ≥ 1 makes the inequality true. Therefore:

\[
T(n)\le cn^2
\]

### 3.4. Conclusion

Both the base case and inductive step hold, so:

\[
\boxed{T(n)=O(n^2)}
\]

To conclude Θ(n²), we also need a lower bound. From the recurrence, T(n) contains the sum of terms from 2 to n:

\[
T(n)=1+\sum_{i=2}^{n}i
\]

This sum is Θ(n²), therefore:

\[
T(n)=\Theta(n^2)
\]

The lower bound part is a supplementary argument, not part of the upper bound proof just performed.

## 4. Example 2: Halving recurrence

Consider the recurrence:

\[
T(n)=T(\lfloor n/2\rfloor)+1,\quad n\ge2
\]

with:

\[
T(1)=1
\]

We guess:

\[
T(n)=O(\log n)
\]

because the problem size shrinks by roughly half after each call and each level adds only one unit of work.

To avoid confusion over logarithm bases, use \(\log_2 n\). We will prove there exists c ≥ 1 such that:

\[
T(n)\le c\log_2 n+1
\]

for all n ≥ 1.

### 4.1. Base case

At n = 1:

\[
T(1)=1
\]

The right-hand side is:

\[
c\log_2 1+1=1
\]

so the base case holds.

### 4.2. Inductive hypothesis

Assume the inequality holds for all k < n, in particular for \(k=\lfloor n/2\rfloor\):

\[
T(\lfloor n/2\rfloor)
\le
c\log_2\lfloor n/2\rfloor+1
\]

### 4.3. Inductive step

From the recurrence:

\[
\begin{aligned}
T(n)
&=T(\lfloor n/2\rfloor)+1\\
&\le c\log_2\lfloor n/2\rfloor+2
\end{aligned}
\]

Since:

\[
\lfloor n/2\rfloor\le n/2
\]

we have:

\[
\log_2\lfloor n/2\rfloor
\le\log_2(n/2)
=\log_2 n-1
\]

It follows that:

\[
\begin{aligned}
T(n)
&\le c(\log_2 n-1)+2\\
&=c\log_2 n+(2-c)
\end{aligned}
\]

For the right-hand side not to exceed \(c\log_2 n+1\), we only need \(2-c\le1\), i.e., c ≥ 1. Thus choosing c = 1 is sufficient:

\[
T(n)\le\log_2 n+1
\]

The inductive step is complete.

### 4.4. Conclusion

We have:

\[
T(n)\le\log_2 n+1
\]

so:

\[
\boxed{T(n)=O(\log n)}
\]

The recursion path also has Θ(log n) levels and each level has constant cost, so the lower bound Ω(log n) holds. Therefore the solution is Θ(log n).

## 5. Example 3: Two halving branches and linear cost

Consider the recurrence on n being a power of 2:

\[
T(n)=2T(n/2)+n,\quad n\ge2
\]

with:

\[
T(1)=1
\]

We predict:

\[
T(n)=O(n\log_2 n)
\]

We prove there exists c such that:

\[
T(n)\le c n\log_2 n
\]

for all n ≥ 2 that are powers of 2.

### 5.1. Base case

For n = 2:

\[
T(2)=2T(1)+2=4
\]

We need:

\[
4\le2c\log_2 2=2c
\]

Therefore choose c ≥ 2.

### 5.2. Inductive hypothesis

Assume for n/2:

\[
T(n/2)\le c\frac n2\log_2(n/2)
\]

### 5.3. Inductive step

Substitute into the recurrence:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\le2\left(c\frac n2\log_2(n/2)\right)+n\\
&=cn\log_2(n/2)+n\\
&=cn(\log_2 n-1)+n\\
&=cn\log_2 n-(c-1)n
\end{aligned}
\]

Since c ≥ 2, we have \((c-1)n\ge0\). Therefore:

\[
T(n)\le cn\log_2 n
\]

The inductive step is complete.

### 5.4. Conclusion

\[
\boxed{T(n)=O(n\log n)}
\]

To obtain a tight bound, one can use a recursion tree: each level has total cost Θ(n), and there are Θ(log n) levels. Hence T(n) = Ω(n log n), which implies:

\[
T(n)=\Theta(n\log n)
\]

This example shows the substitution method can confirm a solution already predicted from a recursion tree.

## 6. When the inductive hypothesis is too weak

One of the common difficulties is that the predicted bound has the right order, yet the inequality form is too weak for the inductive step to close.

Consider:

\[
T(n)=2T(n/2)+1
\]

with n being a power of 2 and \(T(1)=1\).

We guess T(n) = O(n). Try proving directly:

\[
T(n)\le cn
\]

Assume:

\[
T(n/2)\le c(n/2)
\]

Substitute into the recurrence:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\le2c(n/2)+1\\
&=cn+1
\end{aligned}
\]

We only obtain \(T(n)\le cn+1\), which is not enough to conclude \(T(n)\le cn\).

This does not prove the O(n) guess wrong. It only shows that the current inductive hypothesis is not strong enough to complete the proof step.

### 6.1. Strengthening the hypothesis

Instead of guessing:

\[
T(n)\le cn
\]

we prove the stronger statement:

\[
T(n)\le cn-1
\]

Choose c = 2.

**Base case:** at n = 1:

\[
T(1)=1=2\cdot1-1
\]

**Inductive hypothesis:**

\[
T(n/2)\le2(n/2)-1=n-1
\]

**Inductive step:**

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\le2(n-1)+1\\
&=2n-1
\end{aligned}
\]

Thus:

\[
T(n)\le2n-1
\]

and therefore T(n) = O(n).

### 6.2. Meaning of the slack term

The term -1 creates room to absorb the +1 cost in the recurrence. This is a common technique: replace a simple bound with a stronger bound containing an extra term, so that after substituting the inductive hypothesis, the inequality closes.

Some common strengthened forms:

- \(T(n)\le cn-d\) instead of \(T(n)\le cn\).
- \(T(n)\le cn\log n-dn\) instead of \(T(n)\le cn\log n\).
- \(T(n)\le cn^p-dn^{p-1}\) to create slack at a lower order.
- Using multiple constants for different kinds of states.

Adding a negative term is not always needed. Sometimes one only needs to increase c, change the threshold \(n_0\), or use stronger induction.

## 7. Choosing constant c and threshold n₀

In O notation, we get to choose both the constant c and the threshold \(n_0\). These two parameters play different roles:

- c adjusts the height of the bounding function.
- \(n_0\) allows ignoring a number of small sizes when stating the asymptotic claim.

Suppose after substituting the inductive hypothesis, we obtain:

\[
T(n)\le c f(n)-c h(n)+g(n)
\]

To conclude \(T(n)\le c f(n)\), we only need to prove:

\[
c h(n)\ge g(n)
\]

If h(n) grows fast enough compared to g(n), we can choose c large so the inequality holds.

If the inequality only holds for sufficiently large n, choose \(n_0\) so that it holds from that threshold onward and check the required base values.

### 7.1. Do not choose c arbitrarily after using the hypothesis

The constant c must be chosen so that it simultaneously satisfies:

1. The base cases.
2. The inequality in the inductive step.
3. Auxiliary conditions such as c ≥ 1 or c ≥ 2.

A proof might find the condition c ≥ 3 in the inductive step while the base case requires c ≥ 5. Then choosing c ≥ 5 is sufficient.

### 7.2. The constant must not depend on n

In an O proof, c is a fixed constant, not allowed to vary with n. If one must choose c = n for the inequality to hold, one has not proved O(f(n)); the coefficient is growing with the input size.

One may choose c depending on fixed parameters of the problem, but not depending on n if n is the asymptotic variable under consideration.

### 7.3. Using a reasonable threshold n₀

If the recurrence is only defined from n ≥ 2, we do not need to force the inductive step formula to apply to n = 1. We can:

- Determine the base values from 1 to 1.
- Start the inductive step from n = 2.
- Or choose a larger threshold if an auxiliary inequality only holds from that threshold onward.

However, every size smaller than the threshold must be checked separately if it lies in the input domain.

## 8. Strong induction for recurrences with multiple child sizes

Simple induction assumes the statement holds at n - 1 to prove it at n. Strong induction assumes the statement holds for all sizes smaller than n.

This approach suits recurrences such as:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lfloor n/3\rfloor)+n
\]

The two child sizes are different and may not equal n - 1. Strong induction allows replacing both values directly with their corresponding bounds.

We will prove a bound form with an added linear term:

\[
T(n)\le c n\log_2 n+d n
\]

Suppose the recurrence applies for n ≥ 6. The values T(0), T(1) are finite base cases; the values T(2),\ldots,T(5) are checked directly. Choose d ≥ 6, then choose c large enough so that the statement holds at sizes 2 through 5. For all k satisfying \(2\le k<n\), the strong inductive hypothesis is:

\[
T(k)\le c k\log_2 k+d k
\]

Applying the strong inductive hypothesis to both child sizes:

\[
\begin{aligned}
T(n)
&\le c\lfloor n/2\rfloor\log_2\lfloor n/2\rfloor
  +d\lfloor n/2\rfloor\\
&\quad+c\lfloor n/3\rfloor\log_2\lfloor n/3\rfloor
  +d\lfloor n/3\rfloor+n
\end{aligned}
\]

Since \(x\log_2 x\) increases on the domain x ≥ 2 and \(\lfloor n/b\rfloor\le n/b\), we can bound each term by replacing the child size with n/b. At the same time:

\[
\log_2(n/2)\le\log_2 n,\qquad
\log_2(n/3)\le\log_2 n
\]

Therefore:

\[
\begin{aligned}
T(n)
&\le c\left(\frac n2+\frac n3\right)\log_2 n
  +d\left(\frac n2+\frac n3\right)+n\\
&=\frac{5c}{6}n\log_2 n+\frac{5d}{6}n+n
\end{aligned}
\]

Since d ≥ 6:

\[
\frac{5d}{6}n+n\le dn
\]

On the other hand, \(\frac{5c}{6}n\log_2 n\le cn\log_2 n\). Therefore:

\[
T(n)\le cn\log_2 n+dn
\]

The statement is preserved across the inductive step. It follows that T(n) = O(n log n), because the term dn is absorbed into O(n log n) when n is sufficiently large.

This example shows the linear slack term both handles the base values and absorbs the non-recursive cost. Strong induction allows substituting bounds for both child sizes.

## 9. Handling floor, ceil, and size domains

In algorithms, subproblem sizes are often:

\[
\lfloor n/2\rfloor,\quad
\lceil n/2\rceil,\quad
\lfloor n/3\rfloor
\]

One should not ignore rounding if it affects the validity of the inductive step or base conditions.

### 9.1. Using simple inequalities

Some useful relations for positive n:

\[
\lfloor n/b\rfloor\le n/b
\]

\[
\lceil n/b\rceil\le n/b+1
\]

with b a positive integer.

If f is non-decreasing, one can deduce:

\[
f(\lfloor n/b\rfloor)\le f(n/b)
\]

when the right-hand expression is suitably defined. For ceil, one must keep the added 1 or choose a threshold to absorb it.

### 9.2. Using power sizes to simplify

For halving recurrences, we sometimes consider n = 2^k. Then n/2 is always an integer and rounding disappears.

This is valid for analyzing a sequence of sizes. However, if the problem asks for a bound for all integers n, an additional argument extending from powers of 2 to other sizes is needed.

A common method is choosing the nearest power of 2 greater than n and proving the time at n is bounded by the time at that power size, if monotonicity or an input-containment relation permits.

### 9.3. Checking the domain of the logarithmic function

If using \(\log n\), one must specify n sufficiently large and the logarithm base. Fixed bases greater than 1 differ only by a constant factor, so they do not change the O or Θ class.

But in a concrete proof, the base affects the constants. Choosing \(\log_2\) makes some halving manipulations direct.

## 10. How to guess a bound before proving

The substitution method needs an initial guess. Some useful ways:

### 10.1. Expanding a few levels

With:

\[
T(n)=T(n-1)+n
\]

expanding produces the sum 1 + 2 + ... + n, suggesting n².

With:

\[
T(n)=T(n/2)+1
\]

expanding produces roughly log n constant terms, suggesting log n.

Expansion only helps recognize the structure; one should not stop at the first few steps.

### 10.2. Using a recursion tree

With:

\[
T(n)=2T(n/2)+n
\]

each level has total cost Θ(n), and the number of levels is Θ(log n), suggesting n log n.

The recursion tree provides intuition about the term to prove. The substitution method then checks the guessed bound.

### 10.3. Comparing with familiar sums

Some common sums:

\[
\sum_{i=1}^{n}1=\Theta(n)
\]

\[
\sum_{i=1}^{n}i=\Theta(n^2)
\]

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1})
\quad\text{for }p>-1
\]

\[
\sum_{i=1}^{n}\frac1i=\Theta(\log n)
\]

If expanding the recurrence produces a familiar sum, we can guess the form of the bound and then prove it by induction or summation inequalities.

### 10.4. Checking with small values

Computing T(1), T(2), T(4), T(8) or some small sizes can help spot an unreasonable guess. However, small data does not prove an asymptotic relation.

The goal of this step is to catch guessing errors, such as confusing n log n with n², not to replace proof.

## 11. Proving lower bounds and tight bounds by induction

Although the focus is on upper bounds, the substitution method can also be used to prove lower bounds.

To prove:

\[
T(n)=\Omega(f(n))
\]

we need to find c > 0 and \(n_0\) such that:

\[
T(n)\ge c f(n)
\]

for all n ≥ n₀.

For example, with:

\[
T(n)=T(n-1)+n,\quad T(1)=1
\]

we have:

\[
T(n)\ge n
\]

and:

\[
T(n)=T(n-1)+n
\]

Repeating the inequality shows T(n) contains the sum of numbers from a threshold up to n. One can prove directly:

\[
T(n)\ge\sum_{i=\lceil n/2\rceil}^{n}i
\]

The sum has roughly n/2 terms, each at least n/2, so:

\[
T(n)\ge\frac n2\cdot\frac n2
=\frac{n^2}{4}
\]

for sufficiently large n. Hence T(n) = Ω(n²). Combined with the upper bound O(n²), we have Θ(n²).

### 11.1. Why are two proofs needed?

An upper bound O(n²) only says the algorithm grows no faster than a multiple of n². It could still be O(n log n), O(n), or smaller.

Only a lower bound Ω(n²) shows the cost is at least of order n². When both hold, we conclude Θ(n²).

### 11.2. Lower bounds do not necessarily use the same hypothesis

When proving an upper bound, we may need a strong inductive hypothesis to absorb extra terms. When proving a lower bound, we may use a simpler inequality or a subset of terms in the sum.

There is no need to force both proofs to have the same structure. The goal is to confirm each side independently.

## 12. Common mistakes in inductive proofs

1. **Just guessing and asserting.** A result from expansion or a few initial values is not yet a proof.
2. **Forgetting the base case.** The inductive step does not verify the initial values by itself.
3. **Choosing c too small.** The constant must satisfy both the base case and the inductive step.
4. **Letting c depend on n.** The coefficient in the definition of O must be a fixed constant.
5. **Using an inductive hypothesis that is not strong enough.** Try strengthening the bound with a slack term or using strong induction.
6. **Not checking all child sizes.** A recurrence may use floor, ceil, or multiple different sizes.
7. **Omitting the non-recursive cost.** The g(n) term must be retained during transformations.
8. **Confusing an upper bound with a tight bound.** Proving O(f(n)) is not enough to conclude Θ(f(n)).
9. **Using logarithms on the wrong domain.** Logarithms require positive arguments and a valid base.
10. **Applying monotonicity without proving it.** To replace f(floor n/2) with a bound in n/2, one must know the bounding function has the appropriate property.
11. **Ignoring sizes that are not powers of 2.** If concluding for all n, one must handle floor, ceil, or extend the domain.
12. **Substituting the hypothesis without simplifying to the inequality to be proved.** The inductive step must end with a clear condition on c and n.

## 13. Practical workflow

When solving a recurrence by the substitution method, the following template can be used:

**Model**

- Record the recurrence and base conditions.
- Identify the domain of n and the number of child calls.
- State any hidden constants in the cost if needed.

**Guess**

- Expand a few levels or draw a recursion tree.
- Identify the sum or number of levels.
- Propose f(n) for the O bound.

**Proof**

- State \(P(n):T(n)\le c f(n)\).
- Choose c and threshold \(n_0\).
- Check the base cases.
- Assume P holds for all sizes smaller than n.
- Substitute the hypothesis into the recurrence.
- Simplify and prove the remaining inequality.

**Conclusion**

- State the exact bound proved.
- If Θ is needed, also prove Ω.
- State clearly the size domain and assumptions on rounding or input distribution.

Short presentation template:

\[
\begin{aligned}
T(n)&=\text{recurrence}\\
&\le\text{substitute inductive hypothesis}\\
&\le c f(n)
\end{aligned}
\]

Then explain why the inequalities are valid and c is chosen to satisfy all conditions.

## 14. Self-check exercises

### Exercise 1: Linear recurrence

Given:

\[
T(n)=T(n-1)+1,\quad T(1)=1
\]

Use induction to prove \(T(n)=O(n)\).

**Answer:**

Guess \(T(n)\le cn\).

Base case n = 1 requires c ≥ 1.

Assume \(T(n-1)\le c(n-1)\). Then:

\[
T(n)=T(n-1)+1
\le c(n-1)+1
=cn-c+1
\]

If c ≥ 1 then \(cn-c+1\le cn\). Thus T(n) ≤ cn and T(n) = O(n).

### Exercise 2: Halving recurrence

Given:

\[
T(n)=T(\lfloor n/2\rfloor)+2,\quad T(1)=1
\]

Prove \(T(n)=O(\log n)\).

**Answer:**

Guess:

\[
T(n)\le c\log_2 n+d
\]

Choose d = 1 to satisfy base case n = 1. Assume the bound holds for all k < n. Then:

\[
\begin{aligned}
T(n)
&\le c\log_2\lfloor n/2\rfloor+d+2\\
&\le c(\log_2 n-1)+d+2\\
&=c\log_2 n+d+(2-c)
\end{aligned}
\]

Choose c ≥ 2 so \(2-c\le0\), thus the inductive step holds. Hence T(n) = O(log n).

### Exercise 3: Two halving branches

For n a power of 2, given:

\[
T(n)=2T(n/2)+1,\quad T(1)=1
\]

Why does the hypothesis \(T(n)\le cn\) not directly close? Strengthen the hypothesis.

**Answer:**

Substituting the hypothesis \(T(n/2)\le c n/2\) gives:

\[
T(n)\le cn+1
\]

not enough to conclude T(n) ≤ cn.

Use a stronger statement:

\[
T(n)\le2n-1
\]

Base case n = 1 holds. If \(T(n/2)\le n-1\), then:

\[
T(n)=2T(n/2)+1
\le2(n-1)+1=2n-1
\]

Thus T(n) ≤ 2n - 1, implying O(n).

### Exercise 4: Linear cost sum

Given:

\[
T(n)=T(n-1)+n,\quad T(1)=1
\]

Prove the upper bound O(n²).

**Answer:**

Set \(P(n):T(n)\le cn^2\), choose c ≥ 1.

Base case n = 1 holds. Assume \(T(n-1)\le c(n-1)^2\). Then:

\[
\begin{aligned}
T(n)
&\le c(n-1)^2+n\\
&=cn^2-2cn+c+n\\
&\le cn^2
\end{aligned}
\]

because \(c(2n-1)\ge n\) for c ≥ 1 and n ≥ 1. It follows that T(n) = O(n²).

### Exercise 5: Recurrence with two child sizes

Given:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lfloor n/3\rfloor)+n
\]

Explain why strong induction should be used when proving a bound in n.

**Answer:**

The two child calls have different sizes and both are smaller than n. Strong induction assumes the bound holds for all k < n, so it can be applied simultaneously to floor(n/2) and floor(n/3). Then substitute both into the recurrence and choose c large enough to absorb the n term.

### Exercise 6: Distinguishing O and Θ

An inductive proof shows \(T(n)\le 10n\log n\). Can we conclude \(T(n)=\Theta(n\log n)\)?

**Answer:**

No. The proof only gives the upper bound O(n log n). A lower bound Ω(n log n) is needed, for example from a recursion tree or an inductive lower-bound proof, before concluding Θ(n log n).

### Exercise 7: Base case of a logarithmic bound

Why is the statement \(T(n)\le c n\log_2 n\) unsuitable as a positive bound at n = 1 if T(1) > 0?

**Answer:**

Because \(\log_2 1=0\), the right-hand side equals 0 while T(1) is positive. One can start the proof from n = 2, or use the bound \(c n\log_2 n+d n\) with d large enough to handle the base case.

### Exercise 8: Choosing a constant

After substituting the inductive hypothesis, a proof requires c ≥ 2 in the inductive step and c ≥ 5 in the base case. How should c be chosen?

**Answer:**

Choose any fixed constant c ≥ 5. The constant must simultaneously satisfy all conditions, so take the strongest condition.

### Exercise 9: Supplementary lower bound

For \(T(n)=T(n-1)+n\), show a way to prove Ω(n²) by keeping part of the sum.

**Answer:**

Expansion shows T(n) contains the sum of numbers from 1 to n. Keep only the terms from ceil(n/2) to n. There are at least about n/2 terms, each at least n/2, so the sum is at least a constant times n². Therefore T(n) = Ω(n²).

## 15. Conclusion on the substitution method

The substitution method combines a guess about the recurrence's solution with an inductive proof. The guess may come from expansion, a recursion tree, or familiar sums; the proof must clearly state the base cases, constants, threshold, and how the inductive hypothesis leads to the needed inequality.

If the inductive step does not close, that does not necessarily mean the predicted bound is wrong. The hypothesis may be too weak and need a slack term, strong induction, or an appropriate base threshold. For recurrences with multiple child sizes, strong induction usually helps apply the bound to all smaller calls.

Finally, state the conclusion at the exact level warranted: proving \(T(n)=O(f(n))\) only confirms an upper bound. To assert \(T(n)=\Theta(f(n))\), one needs to additionally prove a lower bound of the same order. Keeping the two sides clearly separated makes the recurrence solution rigorous and verifiable.
