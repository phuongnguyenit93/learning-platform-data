# Guess-and-verify solutions using induction

Many problems in computer science describe a quantity by relating the current value to one or more previous values. For example, the number of steps of a recursive algorithm, the number of ways to build a structure of size \(n\), or the number of elements processed after each loop iteration can be described by a **recurrence relation**. From a few initial values, we can recognize a pattern and guess an explicit formula. However, initial values only suggest a hypothesis; to confirm that the formula holds for all indices under consideration, we usually use **mathematical induction**.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Combining guessing the solution of a recurrence with inductive proofs helps move from pattern observation to justified reasoning, while also supporting algorithm analysis and proving formulas for step counts.

## 1. Recurrence sequences and explicit formulas

A **sequence** is a function whose domain consists of integer indices, typically \(\mathbb{N}_0=\{0,1,2,\ldots\}\) or \(\mathbb{N}=\{1,2,3,\ldots\}\). The value at index \(n\) is denoted \(a_n\).

A sequence can be described by:

- **An explicit formula:** computes \(a_n\) directly from \(n\), for example \(a_n=3n+2\).
- **A recurrence relation:** computes \(a_n\) from one or more previous values, together with initial values, for example \(a_0=2\), \(a_n=a_{n-1}+3\) for \(n\geq1\).

For the second example, the initial values are:

\[
a_0=2,\quad a_1=5,\quad a_2=8,\quad a_3=11,\quad a_4=14.
\]

We notice each step increases by \(3\), so we guess:

\[
\boxed{a_n=3n+2.}
\]

An explicit formula lets us compute a value directly without sequentially computing all previous values. Yet checking a few terms is not enough to prove the formula holds for all \(n\).

## 2. Guessing a formula from initial values

When only a few initial values are known, look for the structure of the sequence before choosing a formula. Some common signs:

| Observed sign | Candidate form to guess |
|---|---|
| Difference \(a_n-a_{n-1}\) is constant | Linear formula in \(n\) |
| First differences change evenly, second differences are constant | Quadratic formula |
| Ratio \(a_n/a_{n-1}\) is constant (when denominator \(\neq 0\)) | Exponential or geometric form |
| Each value depends on multiple previous values | Use a multi-step recurrence relation |
| Values grow by a factor plus a constant | Non-homogeneous linear recurrence |

These are signs for forming a hypothesis, not automatic conclusions. A finite number of values can always fit many different formulas.

### Using differences to recognize polynomials

Consider the sequence:

\[
0,\ 1,\ 4,\ 9,\ 16,\ 25,\ldots
\]

First differences:

\[
1,\ 3,\ 5,\ 7,\ 9,\ldots
\]

Second differences:

\[
2,\ 2,\ 2,\ 2,\ldots
\]

Constant second differences suggest a quadratic formula. The values are also squares of the index, so we guess:

\[
a_n=n^2,\qquad n\geq0.
\]

Afterward, we need to verify this guess using the sequence definition or induction.

### Using recurrence expansion

For the recurrence:

\[
a_0=4,\qquad a_n=a_{n-1}+5\quad(n\geq1),
\]

we expand:

\[
\begin{aligned}
a_1&=a_0+5=4+5,\\
a_2&=a_1+5=4+5+5,\\
a_3&=a_2+5=4+5+5+5.
\end{aligned}
\]

After \(n\) steps, the number \(5\) is added \(n\) times. Thus we guess:

\[
a_n=4+5n.
\]

Expanding the recurrence helps reveal how many times a component is added or multiplied. When the number of steps is large, describe the general pattern rather than merely writing more lines.

## 3. What is mathematical induction used for?

The **principle of mathematical induction** allows proving a statement \(P(n)\) holds for all integers \(n\geq n_0\) in two parts:

1. **Base case:** prove \(P(n_0)\) holds.
2. **Inductive step:** assume \(P(k)\) holds for some \(k\geq n_0\), then prove \(P(k+1)\) also holds.

Once both parts are proved, we conclude:

\[
\forall n\geq n_0,\quad P(n)\text{ holds}.
\]

The assumption \(P(k)\) in the inductive step is called the **inductive hypothesis**. We are allowed to use that assumption to prove the next case, but we must not assume what needs to be proved for \(k+1\).

### Why are both parts necessary?

- Without the base case, no starting point is established. A statement may be implied by the previous case yet be false right at \(n_0\).
- Without the inductive step, we only know an isolated case, with no reason to conclude subsequent cases hold.

In recurrence sequence problems, the initial values serve as the base case. The inductive step usually uses the recurrence relation itself to relate \(a_{k+1}\) to \(a_k\).

## 4. Procedure for guessing and then proving a recurrence solution

A systematic approach consists of the following steps:

1. **Read the index domain and initial conditions.** Determine whether the sequence starts at \(0\) or \(1\), and from which index the recurrence applies.
2. **Compute a few initial values.** Use them to detect differences, ratios, or repeating patterns.
3. **Expand the recurrence.** Write a few steps to see which component is repeatedly added or multiplied.
4. **Propose a formula.** Guess a linear, polynomial, exponential, or other form matching the structure.
5. **Test the formula at small indices.** If it fails, revise the hypothesis before proving.
6. **State the inductive proposition.** Formulate precisely what is to be proved, such as \(P(n):a_n=3n+2\).
7. **Prove the base case and inductive step.** Use the initial conditions and the recurrence relation.
8. **Conclude with the proper index domain.** Clearly state that the formula is proved for all \(n\geq n_0\).

Testing initial values is a step for catching arithmetic mistakes and helping find the formula. It does not replace a general proof.

## 5. Example 1: constant-addition recurrence

Given the sequence:

\[
a_0=2,\qquad a_n=a_{n-1}+3\quad(n\geq1).
\]

The first terms:

\[
2,\ 5,\ 8,\ 11,\ 14,\ldots
\]

Each step increases by \(3\), so we guess:

\[
\boxed{a_n=3n+2.}
\]

### Proof by induction

Let \(P(n)\) be the statement \(a_n=3n+2\).

**Base case \(n=0\):**

\[
a_0=2=3\cdot0+2.
\]

Thus \(P(0)\) holds.

**Inductive step:** assume \(P(k)\) holds, that is:

\[
a_k=3k+2.
\]

By the recurrence relation:

\[
\begin{aligned}
a_{k+1}
&=a_k+3\\
&=(3k+2)+3\\
&=3(k+1)+2.
\end{aligned}
\]

Thus \(P(k+1)\) holds. By the principle of induction:

\[
\boxed{a_n=3n+2\quad\text{for all }n\geq0.}
\]

## 6. Example 2: recurrence generating squares

Given:

\[
a_0=0,\qquad a_n=a_{n-1}+2n-1\quad(n\geq1).
\]

Compute several values:

\[
\begin{aligned}
a_0&=0,\\
a_1&=0+1=1,\\
a_2&=1+3=4,\\
a_3&=4+5=9,\\
a_4&=9+7=16.
\end{aligned}
\]

We obtain the sequence \(0,1,4,9,16,\ldots\), suggesting:

\[
\boxed{a_n=n^2.}
\]

### Proof by induction

Let \(P(n):a_n=n^2\).

**Base case \(n=0\):**

\[
a_0=0=0^2.
\]

**Inductive step:** assume \(a_k=k^2\). Then:

\[
\begin{aligned}
a_{k+1}
&=a_k+2(k+1)-1\\
&=k^2+2k+1\\
&=(k+1)^2.
\end{aligned}
\]

Thus \(P(k+1)\) holds. It follows that:

\[
\boxed{a_n=n^2\quad\text{for all }n\geq0.}
\]

This example shows that a sequence whose first differences are consecutive odd integers can lead to a square formula. The inductive step verifies that guess precisely.

## 7. Example 3: recurrence multiplying by a constant and adding a constant

Given:

\[
a_0=1,\qquad a_n=3a_{n-1}+2\quad(n\geq1).
\]

The initial values are:

\[
1,\ 5,\ 17,\ 53,\ 161,\ldots
\]

We can try noticing the expression \(a_n+1\):

\[
a_n+1=3a_{n-1}+3=3(a_{n-1}+1).
\]

Thus the sequence \(b_n=a_n+1\) satisfies:

\[
b_0=2,\qquad b_n=3b_{n-1}.
\]

This is a geometric progression, so we guess \(b_n=2\cdot3^n\). It follows that:

\[
\boxed{a_n=2\cdot3^n-1.}
\]

### Proof by induction

Let \(P(n):a_n=2\cdot3^n-1\).

**Base case \(n=0\):**

\[
a_0=1=2\cdot3^0-1.
\]

**Inductive step:** assume:

\[
a_k=2\cdot3^k-1.
\]

Applying the recurrence:

\[
\begin{aligned}
a_{k+1}
&=3a_k+2\\
&=3(2\cdot3^k-1)+2\\
&=2\cdot3^{k+1}-1.
\end{aligned}
\]

Thus \(P(k+1)\) holds, so the formula is proved for all \(n\geq0\).

The trick of transforming \(a_n+1\) helps reveal the homogeneous multiplicative structure. For recurrences of the form \(a_n=ra_{n-1}+c\), one can sometimes choose a shifting constant to turn the sequence into a geometric progression. Regardless of how it is guessed, the final formula still needs verification.

## 8. Example 4: guessing a sum via a recurrence

Let:

\[
S_n=\sum_{i=1}^{n}i,\qquad S_0=0.
\]

From the definition of the sum:

\[
S_n=S_{n-1}+n.
\]

The initial values \(0,1,3,6,10,\ldots\) suggest the formula:

\[
\boxed{S_n=\frac{n(n+1)}{2}.}
\]

**Proof by induction:**

Let \(P(n):S_n=n(n+1)/2\).

Base case:

\[
S_0=0=\frac{0(0+1)}{2}.
\]

Assume \(S_k=k(k+1)/2\). Then:

\[
\begin{aligned}
S_{k+1}
&=S_k+(k+1)\\
&=\frac{k(k+1)}{2}+(k+1)\\
&=\frac{(k+1)(k+2)}{2}.
\end{aligned}
\]

This is precisely the formula to be proved at \(k+1\). Therefore:

\[
\boxed{\sum_{i=1}^{n}i=\frac{n(n+1)}{2}\quad(n\geq0).}
\]

This example illustrates using the definition of a sum to form a recurrence, guessing a closed form from initial values, and confirming it by induction.

## 9. When a recurrence depends on multiple previous terms

Not every recurrence depends only on \(a_{n-1}\). For example, the Fibonacci sequence is defined by:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_n=F_{n-1}+F_{n-2}\quad(n\geq2).
\]

The first terms are:

\[
0,\ 1,\ 1,\ 2,\ 3,\ 5,\ 8,\ 13,\ldots
\]

To prove a property of \(F_n\), we often need to know both preceding cases simultaneously. In that situation, **strong induction** is the natural tool.

### Strong induction

To prove \(P(n)\) holds for all \(n\geq n_0\), strong induction consists of:

1. Proving the necessary base cases.
2. Assuming \(P(j)\) holds for all \(j\) from \(n_0\) to \(k\).
3. Using all those hypotheses to prove \(P(k+1)\).

For a second-order recurrence like Fibonacci, two initial cases must be proved because \(F_{k+1}\) uses \(F_k\) and \(F_{k-1}\).

### Example of proving a bound for Fibonacci

We prove:

\[
F_n\leq2^{n-1}\quad\text{for all }n\geq1.
\]

**Base case:** \(F_1=1\leq1=2^0\), and \(F_2=1\leq2=2^1\).

**Strong inductive step:** assume that for all \(j\) from \(1\) to \(k\), the statement holds, where \(k\geq2\). Then:

\[
\begin{aligned}
F_{k+1}
&=F_k+F_{k-1}\\
&\leq2^{k-1}+2^{k-2}\\
&=3\cdot2^{k-2}\\
&\leq4\cdot2^{k-2}\\
&=2^k.
\end{aligned}
\]

Thus \(F_{k+1}\leq2^k\), completing the inductive step. Therefore the upper bound is proved.

Note: this is a growth bound, not an exact explicit formula for \(F_n\). One must distinguish guessing a solution with an equality formula from proving an upper or lower bound inequality.

## 10. Guessing formulas for algorithm step counts

Recurrence relations frequently arise when analyzing recursive algorithms. For instance, an algorithm processing \(n\) elements by calling one subproblem of size \(n-1\) and performing \(c\) additional operations can have an operation count:

\[
T(0)=d,\qquad T(n)=T(n-1)+c.
\]

Expand:

\[
T(n)=d+\underbrace{c+c+\cdots+c}_{n\text{ times}}=d+cn.
\]

We guess \(T(n)=d+cn\), then prove it by induction just like the constant-addition recurrence example.

If each step multiplies the amount of work by a factor \(r\), we may encounter:

\[
T(0)=d,\qquad T(n)=rT(n-1).
\]

Then we guess \(T(n)=dr^n\). Induction confirms the formula:

\[
T(k+1)=rT(k)=r(dr^k)=dr^{k+1}.
\]

These formulas help distinguish linear growth from exponential growth. For more complex recurrences, finding a solution may require the characteristic equation, recursion trees, or the Master theorem; induction remains the way to confirm a guessed formula or bound.

## 11. Testing hypotheses with a program

One can write a program to generate initial values to catch arithmetic mistakes or evaluate a hypothesis:

~~~python
def sequence_terms(count):
    values = [1]
    for _ in range(1, count):
        values.append(3 * values[-1] + 2)
    return values

terms = sequence_terms(8)
for n, value in enumerate(terms):
    predicted = 2 * (3 ** n) - 1
    assert value == predicted
~~~

This snippet checks the first eight cases of the recurrence \(a_0=1\), \(a_n=3a_{n-1}+2\). It is useful for checking calculations and catching a wrong guess early. However, a finite program only checks finitely many cases; it does not prove the statement holds for all non-negative integers. An inductive proof provides that general argument.

## 12. Common mistakes when guessing and proving

- **Treating a few initial values as sufficient proof:** many different sequences can agree at finitely many positions.
- **Forgetting the starting index:** a formula valid from \(n=1\) may not hold at \(n=0\); one must check the proper domain.
- **Missing initial conditions:** a recurrence relation usually does not uniquely determine a sequence without enough initial values.
- **Misusing the inductive hypothesis:** in the inductive step, one may only assume the statement at \(k\) (or at indices before \(k+1\) in strong induction) holds as stated.
- **Circular reasoning:** one must not use the conclusion \(P(k+1)\) itself as an assumption to prove \(P(k+1)\).
- **Forgetting a base case:** second-order recurrences usually require at least two initial values.
- **Confusing an exact formula with a bound:** \(a_n= f(n)\) is stronger than \(a_n\leq f(n)\); one must prove the exact type of statement given.
- **Ignoring the domain of definition:** formulas with denominators, roots, or powers need to be examined on the domain where the expression is defined.

## 13. Procedure for verifying a guessed solution

Suppose we need to prove the formula \(a_n=f(n)\) for a sequence given by a recurrence:

1. Write the proposition \(P(n)\) in the form \(a_n=f(n)\), along with the index domain.
2. Substitute the starting index into the formula and compare with the initial condition.
3. Assume \(a_k=f(k)\).
4. Use the recurrence relation to express \(a_{k+1}\) in terms of previous values.
5. Substitute the inductive hypothesis into the resulting expression.
6. Perform algebraic manipulation to obtain \(f(k+1)\).
7. Conclude by the principle of induction.

For recurrences depending on multiple terms, use strong induction or design an inductive proposition strong enough to cover all needed values.

## 14. Self-check exercises

**Exercise 1.** Given \(a_0=5\), \(a_n=a_{n-1}+2\) for \(n\geq1\). Guess the explicit formula and prove it by induction.

**Exercise 2.** Given \(b_0=1\), \(b_n=b_{n-1}+2n+1\) for \(n\geq1\). Compute the first five terms, guess the formula, and prove it.

**Exercise 3.** Given \(c_0=2\), \(c_n=2c_{n-1}\) for \(n\geq1\). Guess the solution and prove it.

**Exercise 4.** Given \(S_0=0\), \(S_n=S_{n-1}+n\). Guess a formula for \(S_n\) and verify it by induction.

**Exercise 5.** Given \(F_0=0,F_1=1,F_n=F_{n-1}+F_{n-2}\). Why are two base cases needed when using induction to prove a property for all \(n\geq1\)?

**Exercise 6.** An algorithm has operation count \(T(0)=4\), \(T(n)=T(n-1)+7\). Guess \(T(n)\), then prove the formula.

### Suggested solutions

1. \(a_n=2n+5\). Base case \(a_0=5\). If \(a_k=2k+5\), then \(a_{k+1}=a_k+2=2k+7=2(k+1)+5\).
2. Initial terms: \(1,4,9,16,25\). Guess \(b_n=(n+1)^2\). Base case \(b_0=1\). If \(b_k=(k+1)^2\), then \(b_{k+1}=b_k+2(k+1)+1=(k+2)^2\).
3. \(c_n=2^{n+1}\). Base case \(c_0=2=2^1\). If \(c_k=2^{k+1}\), then \(c_{k+1}=2c_k=2^{k+2}\).
4. \(S_n=n(n+1)/2\). Base case \(S_0=0\). If \(S_k=k(k+1)/2\), then \(S_{k+1}=S_k+k+1=(k+1)(k+2)/2\).
5. Because the formula \(F_n\) simultaneously uses \(F_{n-1}\) and \(F_{n-2}\). To start the first inductive step with enough data, the first two cases \(F_0,F_1\) (or the first two indices in the domain under consideration) must be verified.
6. \(T(n)=4+7n\). Base case \(T(0)=4\). If \(T(k)=4+7k\), then \(T(k+1)=T(k)+7=4+7(k+1)\).

## Conclusion

Guessing the solution of a recurrence relation starts with computing initial values, observing differences or ratios, and expanding the recurrence to recognize a pattern. Those observations produce a hypothesis rather than proving the formula. Mathematical induction confirms the formula by checking the base cases and proving each case implies the next. When a recurrence depends on multiple previous terms, strong induction is usually more suitable. This approach helps verify formulas for sequences, sums, and operation counts in algorithms systematically.
