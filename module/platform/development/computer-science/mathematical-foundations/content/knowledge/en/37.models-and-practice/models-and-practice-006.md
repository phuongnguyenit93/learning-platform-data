# Formulating and solving recurrences for discrete processes

## 1. Discrete processes and recurrence relations

A discrete process evolves step by countable step: iterations of an algorithm, operating days of a system, state transitions, or generations of a model. Instead of describing each step by listing every value, we often use a rule showing how the current state depends on previous states.

A **recurrence relation** is an equation that defines a term of a sequence from one or more preceding terms. For example:

\[
a_n=a_{n-1}+3,\qquad n\ge1.
\]

This rule states that at each step, the value increases by 3. Given \(a_0=2\), we can compute:

\[
a_1=5,\quad a_2=8,\quad a_3=11,\ldots
\]

A recurrence relation usually needs to be accompanied by **initial conditions**, such as \(a_0=2\). Having only a recurrence rule without enough initial conditions can allow multiple different sequences to satisfy the same rule.

A recurrence problem typically has three components:

- **State:** the quantity tracked after each step, denoted \(a_n\), \(x_n\), \(T(n)\), ...
- **Transition rule:** the formula relating the state at the new step to previous steps.
- **Initial conditions:** the state at one or several starting steps to uniquely determine the process.

The goal of solving a recurrence is to find a direct expression in terms of \(n\), commonly called a **closed form**, or at least determine the growth rate of the sequence.

## 2. Identifying state and building a model

Before writing formulas, we need to identify precisely which quantity is changing. A good model must clearly state the meaning of variables, units, step index, and assumptions.

### 2.1. Modeling workflow

A recurrence relation can be constructed through these steps:

1. Choose the state to track after step \(n\).
2. Identify which factors from previous steps affect the current state.
3. Write the update rule as an equation.
4. Determine the domain of the index \(n\), usually non-negative integers.
5. State enough initial conditions for the order of the recurrence.
6. Verify the formula by computing a few initial steps and checking against the scenario.

For example, if \(a_n\) is the number of pending tasks after day \(n\), we need to know the backlog from the previous day, the newly arriving tasks, and the tasks processed during the day.

### 2.2. Recurrences with external inputs

A simple model can be written as:

\[
\boxed{x_{n+1}=x_n+u_n-v_n,}
\]

where:

- \(x_n\): amount of work present at the start of step \(n\).
- \(u_n\): amount of new work arriving at step \(n\).
- \(v_n\): amount of work processed at step \(n\).

If \(u_n,v_n\) are known, the recurrence determines the evolution of the queue. In a real-world model, we must add a non-negativity condition or a handling rule when the amount of work could drop below 0. For instance, a system cannot process more work than is currently available unless advance processing is allowed.

### 2.3. First-order and higher-order recurrences

A recurrence has **order** \(k\) if the latest value is determined by at most \(k\) consecutive preceding values.

- First-order:
  \[
  a_n=F(n,a_{n-1}).
  \]
  Requires one initial condition.
- Second-order:
  \[
  a_n=F(n,a_{n-1},a_{n-2}).
  \]
  Usually requires two initial conditions.
- Order \(k\):
  \[
  a_n=F(n,a_{n-1},\ldots,a_{n-k}).
  \]
  Usually requires \(k\) initial conditions.

The number of required initial conditions depends on the index domain and how the recurrence is defined. For a \(k\)-th-order linear recurrence whose coefficient of \(a_{n-k}\) is nonzero, \(k\) consecutive initial values usually uniquely determine the entire sequence.

## 3. Solving first-order recurrences by unfolding

The most direct method is repeatedly substituting the recurrence formula into itself until the initial condition appears. This technique is called **unfolding** (or recurrence expansion).

Consider:

\[
a_n=a_{n-1}+c,\qquad a_0=A,
\]

where \(c\) is a constant. Unfolding:

\[
\begin{aligned}
a_n&=a_{n-1}+c\\
&=a_{n-2}+2c\\
&=a_{n-3}+3c\\
&\ \vdots\\
&=a_0+nc.
\end{aligned}
\]

Substituting \(a_0=A\):

\[
\boxed{a_n=A+nc.}
\]

We can verify by induction:

- For \(n=0\), the formula gives \(a_0=A\), matching the initial condition.
- Assume \(a_n=A+nc\). Then
  \[
  a_{n+1}=a_n+c=A+(n+1)c.
  \]
  The formula holds for the next step.

### 3.1. Multiplicative recurrence with a fixed factor

Consider:

\[
a_n=ra_{n-1},\qquad a_0=A.
\]

Unfolding:

\[
a_n=r^na_0.
\]

Therefore,

\[
\boxed{a_n=Ar^n.}
\]

If \(|r|<1\), the sequence approaches 0 as \(n\to\infty\) (except for \(r=0\), which should be considered separately, where the result is also 0 from the next step onward). If \(|r|>1\) and \(A\ne0\), the magnitude grows exponentially. If \(r=1\), the sequence is constant; if \(r=-1\), the sequence alternates in sign.

### 3.2. Non-homogeneous first-order linear recurrence

Consider:

\[
\boxed{a_n=ra_{n-1}+b,\qquad a_0=A.}
\]

If \(r\ne1\), unfolding gives:

\[
\begin{aligned}
a_n
&=r(ra_{n-2}+b)+b\\
&=r^2a_{n-2}+rb+b\\
&=\cdots\\
&=r^nA+b(1+r+\cdots+r^{n-1}).
\end{aligned}
\]

Using the geometric series sum:

\[
\boxed{
a_n=r^nA+b\frac{1-r^n}{1-r}
\qquad(r\ne1).
}
\]

If \(r=1\), we have \(a_n=a_{n-1}+b\), so

\[
\boxed{a_n=A+nb.}
\]

For \(r\ne1\), this can be rewritten as:

\[
a_n=a^*+r^n(A-a^*),
\qquad
a^*=\frac{b}{1-r}.
\]

The value \(a^*\) is a fixed point of the update because \(a^*=ra^*+b\). If \(|r|<1\), the deviation term \(r^n(A-a^*)\) approaches 0, so \(a_n\to a^*\).

## 4. Example: resource level approaching equilibrium

A system starts with \(x_0=20\) units of resource. Each cycle, the system retains 80% of its current amount and receives 10 new units. Model:

\[
x_{n+1}=0.8x_n+10.
\]

The equilibrium point \(x^*\) satisfies:

\[
x^*=0.8x^*+10
\quad\Longrightarrow\quad
x^*=50.
\]

Let \(e_n=x_n-50\). Then:

\[
\begin{aligned}
e_{n+1}
&=x_{n+1}-50\\
&=0.8x_n+10-50\\
&=0.8(x_n-50)\\
&=0.8e_n.
\end{aligned}
\]

Since \(e_0=20-50=-30\), we have

\[
e_n=-30(0.8)^n.
\]

Hence,

\[
\boxed{x_n=50-30(0.8)^n.}
\]

A few initial values:

| \(n\) | \(x_n\) |
|---:|---:|
| 0 | 20 |
| 1 | 26 |
| 2 | 30.8 |
| 3 | 34.64 |
| 4 | 37.712 |

Since \(0.8^n\to0\), the resource level gradually approaches 50. This model illustrates how a recurrence describes state over time and how an equilibrium point helps explain long-term behavior.

## 5. Homogeneous linear recurrences with constant coefficients

An important form is the \(k\)-th-order linear recurrence:

\[
\boxed{
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
}
\]

where \(c_1,\ldots,c_k\) are constants and the recurrence holds from a sufficiently large index onward.

We look for solutions by trying an exponential form:

\[
a_n=r^n.
\]

Substituting into the recurrence:

\[
r^n=c_1r^{n-1}+\cdots+c_kr^{n-k}.
\]

If \(r\ne0\), dividing by \(r^{n-k}\) gives:

\[
\boxed{
r^k-c_1r^{k-1}-c_2r^{k-2}-\cdots-c_k=0.
}
\]

This equation is called the **characteristic equation**. Its roots determine the form of the solution to the recurrence.

### 5.1. Distinct characteristic roots

For a \(k\)-th-order recurrence, if the characteristic equation has \(k\) distinct roots \(r_1,\ldots,r_k\), the general solution has the form:

\[
\boxed{
a_n=A_1r_1^n+\cdots+A_kr_k^n.
}
\]

The constants \(A_i\) are determined by the initial conditions.

### 5.2. Repeated characteristic roots

If \(r\) is a root of multiplicity \(m\) of the characteristic equation, the corresponding solution components have the form:

\[
\boxed{
r^n,\ nr^n,\ n^2r^n,\ldots,n^{m-1}r^n.
}
\]

For example, if the characteristic equation has a double root \(r\), the general solution of the second-order recurrence is

\[
a_n=(A+Bn)r^n.
\]

Multiplying by polynomials in \(n\) is necessary to produce enough linearly independent solutions for the repeated root.

### 5.3. Complex conjugate root pairs

If the recurrence has real coefficients and the characteristic equation has a complex conjugate root pair

\[
r_{1,2}=\rho e^{\pm i\theta},
\]

then it can be written as a real solution:

\[
\boxed{
a_n=\rho^n
\left(A\cos(n\theta)+B\sin(n\theta)\right).
}
\]

The factor \(\rho^n\) determines whether the amplitude grows or decays, while sine and cosine produce oscillation.

## 6. Classic example: the Fibonacci sequence

The Fibonacci sequence is defined by:

\[
\boxed{
F_n=F_{n-1}+F_{n-2},\qquad n\ge2,
}
\]

with initial conditions:

\[
F_0=0,\qquad F_1=1.
\]

The first few terms are:

\[
0,\ 1,\ 1,\ 2,\ 3,\ 5,\ 8,\ 13,\ldots
\]

### 6.1. Solving via the characteristic equation

Trying \(F_n=r^n\), we get:

\[
r^n=r^{n-1}+r^{n-2}.
\]

Dividing by \(r^{n-2}\):

\[
r^2-r-1=0.
\]

The two roots are:

\[
r_1=\frac{1+\sqrt5}{2},\qquad
r_2=\frac{1-\sqrt5}{2}.
\]

Since the two roots are distinct, the general solution is:

\[
F_n=Ar_1^n+Br_2^n.
\]

Using \(F_0=0\):

\[
A+B=0\quad\Longrightarrow\quad B=-A.
\]

Using \(F_1=1\):

\[
A(r_1-r_2)=1
\quad\Longrightarrow\quad
A=\frac1{\sqrt5}.
\]

This yields Binet's formula:

\[
\boxed{
F_n=\frac1{\sqrt5}
\left[
\left(\frac{1+\sqrt5}{2}\right)^n
-
\left(\frac{1-\sqrt5}{2}\right)^n
\right].
}
\]

Even though the formula contains irrational numbers, the result is still an integer for all \(n\ge0\), because it equals the sequence defined by an integer recurrence with integer initial conditions.

### 6.2. Growth rate

We have \(|r_2|<1\), so \(r_2^n\to0\), while \(r_1>1\). Therefore:

\[
F_n\sim\frac{r_1^n}{\sqrt5}.
\]

Hence, the Fibonacci sequence grows exponentially with a base of approximately \(1.618\). This example shows that the characteristic root with the largest modulus usually dominates the long-term growth rate.

## 7. Non-homogeneous linear recurrences

A non-homogeneous linear recurrence has the form:

\[
\boxed{
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}+g(n),
}
\]

where \(g(n)\) is a known input function.

The general solution is usually written as:

\[
\boxed{a_n=a_n^{(h)}+a_n^{(p)},}
\]

where:

- \(a_n^{(h)}\): general solution of the corresponding homogeneous recurrence, obtained by setting \(g(n)=0\).
- \(a_n^{(p)}\): a particular solution of the non-homogeneous recurrence.

Initial conditions are then used to determine the constants in the homogeneous solution.

### 7.1. Example: cumulative cost growing with loop index

Suppose the cumulative cost \(T(n)\) increases by \(n\) units at step \(n\):

\[
T(n)=T(n-1)+n,\qquad T(0)=0.
\]

Unfolding:

\[
T(n)=1+2+\cdots+n.
\]

Therefore:

\[
\boxed{T(n)=\frac{n(n+1)}2.}
\]

The result has growth order \(\Theta(n^2)\). If \(T(n)\) represents the number of operations of an algorithm, we can conclude that the algorithm has quadratic cost.

### 7.2. Method of guessing a particular solution

When \(g(n)\) has a simple form, we can guess a particular solution and substitute it into the recurrence to determine the coefficients.

Common trial forms:

| Form of \(g(n)\) | Common trial form for particular solution |
|---|---|
| Constant \(C\) | Constant \(A\) |
| Polynomial of degree \(d\) | Polynomial of degree \(d\) |
| \(q^n\) | \(Aq^n\) |
| Polynomial of degree \(d\) times \(q^n\) | \(q^n\) times polynomial of degree \(d\) |

If the trial form overlaps with a term of the homogeneous solution, it must be multiplied by \(n\) enough times to avoid overlap. This is the phenomenon of resonance.

For example, consider:

\[
a_n=2a_{n-1}+1,\qquad a_0=0.
\]

The homogeneous solution is \(A2^n\). Since the input \(g(n)=1\) is a constant, try a particular solution \(C\):

\[
C=2C+1\quad\Longrightarrow\quad C=-1.
\]

Thus the general solution is \(a_n=A2^n-1\). Using \(a_0=0\), we get \(A=1\), so:

\[
\boxed{a_n=2^n-1.}
\]

If the input were \(2^n\), the trial form \(C2^n\) overlaps with the homogeneous solution; in that case we must try \(Cn2^n\) instead of \(C2^n\).

## 8. Recurrences describing recursive algorithms

Many algorithms are defined by calling themselves on smaller inputs. Their running time \(T(n)\) often satisfies a recurrence.

### 8.1. Algorithms reducing size by one

Suppose an algorithm processes an input of size \(n\), then calls itself once on size \(n-1\), and performs \(cn\) additional operations:

\[
T(n)=T(n-1)+cn,\qquad T(1)=d.
\]

Unfolding:

\[
T(n)=d+c(2+3+\cdots+n)
\]

if \(T(1)=d\) and the per-step cost applies from 2 to \(n\). Since the sum of the first integers is of order \(n^2\), we have:

\[
\boxed{T(n)=\Theta(n^2).}
\]

If the additional cost per step were only a constant \(c\), the recurrence would be \(T(n)=T(n-1)+c\), giving \(T(n)=\Theta(n)\).

### 8.2. Algorithms dividing in half

Suppose an algorithm splits the input into two subproblems, each of size roughly \(n/2\), and requires \(cn\) additional operations to combine the results:

\[
\boxed{T(n)=2T(n/2)+cn,\qquad T(1)=d.}
\]

At each level of the recursion tree, the total amount of extra work is roughly \(cn\). The number of levels is approximately \(\log_2 n\), so the total cost is

\[
\boxed{T(n)=\Theta(n\log n).}
\]

This is the recurrence commonly encountered in divide-and-conquer algorithms such as Merge Sort.

### 8.3. Algorithms creating only one subproblem of half size

Consider:

\[
T(n)=T(n/2)+c,\qquad T(1)=d.
\]

After \(k\) steps, the remaining size is roughly \(n/2^k\). It stops when \(n/2^k\le1\), i.e., \(k\approx\log_2n\). Each step costs a constant \(c\), so:

\[
\boxed{T(n)=\Theta(\log n).}
\]

These examples show how subproblem splitting and combining cost determine the growth rate of an algorithm.

## 9. Recursion trees and the Master theorem

For divide-and-conquer recurrences of the form:

\[
\boxed{T(n)=aT(n/b)+f(n),}
\]

where \(a\ge1\) and \(b>1\), we can use recursion trees or the Master theorem to estimate the growth rate.

- \(a\): number of subproblems at each split.
- \(n/b\): size of each subproblem.
- \(f(n)\): cost of splitting, combining, or work outside the recursive calls.

Set:

\[
p=\log_b a.
\]

The value \(n^p\) describes the total leaf work in the balanced recursion tree.

With non-negative \(f(n)\) and suitable regularity conditions, the Master theorem has three basic cases:

**Case 1: non-recursive cost is smaller**

If there exists \(\varepsilon>0\) such that

\[
f(n)=O(n^{p-\varepsilon}),
\]

then

\[
\boxed{T(n)=\Theta(n^p).}
\]

The cost at the leaves dominates.

**Case 2: costs are of the same order**

If

\[
f(n)=\Theta(n^p\log^k n),\qquad k\ge0,
\]

then

\[
\boxed{T(n)=\Theta(n^p\log^{k+1}n).}
\]

Each level has cost of the same order and the number of levels is proportional to \(\log n\).

**Case 3: non-recursive cost is larger**

If there exists \(\varepsilon>0\) such that

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

and the regularity condition

\[
a f(n/b)\le c f(n)
\]

holds for some constant \(c<1\) when \(n\) is sufficiently large, then

\[
\boxed{T(n)=\Theta(f(n)).}
\]

The cost at the top level dominates the total.

The Master theorem applies to evenly divided recurrences of the form above and requires the corresponding hypotheses to hold. It should not be applied mechanically to recurrences with unequal subproblem sizes, data-dependent numbers of subproblems, or cost functions that violate the conditions.

### 9.1. Application examples

For

\[
T(n)=2T(n/2)+n,
\]

we have \(a=2,b=2\), so \(p=\log_2 2=1\). Since \(f(n)=n=\Theta(n^p)\), this falls under Case 2 with \(k=0\):

\[
T(n)=\Theta(n\log n).
\]

For

\[
T(n)=2T(n/2)+1,
\]

we still have \(p=1\), but \(f(n)=1=O(n^{1-\varepsilon})\) for some \(\varepsilon>0\). This falls under Case 1:

\[
T(n)=\Theta(n).
\]

For

\[
T(n)=T(n/2)+n,
\]

we have \(a=1,b=2\), \(p=\log_2 1=0\), and \(f(n)=n\) is polynomially larger than \(n^0\) and satisfies the regularity condition. Therefore:

\[
T(n)=\Theta(n).
\]

## 10. Verifying a recurrence formula

After finding a closed-form formula, we need to verify that it actually satisfies both the recurrence and the initial conditions.

A common proof technique is **mathematical induction**:

1. **Base case:** check that the formula holds at the given initial indices.
2. **Inductive hypothesis:** assume the formula holds for the preceding indices needed.
3. **Inductive step:** substitute the hypothesis into the recurrence relation and prove that the formula holds at the next index.

For example, for

\[
a_n=a_{n-1}+2n-1,\qquad a_0=0,
\]

we guess:

\[
a_n=n^2.
\]

Check the base case \(n=0\): \(a_0=0=0^2\).

Assume \(a_{n-1}=(n-1)^2\). Then:

\[
\begin{aligned}
a_n
&=a_{n-1}+2n-1\\
&=(n-1)^2+2n-1\\
&=n^2.
\end{aligned}
\]

Thus the formula \(a_n=n^2\) holds for all \(n\ge0\).

Verification by induction is especially useful when a formula is guessed from the first few terms or obtained by unfolding.

## 11. Comparing closed-form formulas and asymptotic forms

An exact formula is not always needed. In algorithm analysis, we often care about the growth rate when \(n\) is large.

For example:

\[
T(n)=3n^2+5n+7.
\]

The exact formula preserves both coefficients and lower-order terms. In asymptotic analysis, however:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Similarly, if a recurrence yields:

\[
T(n)=2^n-1,
\]

then \(T(n)=\Theta(2^n)\).

We should distinguish:

- **Closed-form formula:** gives the exact value of the sequence as a function of \(n\).
- **Asymptotic notation:** describes the growth rate while ignoring constant factors and lower-order terms.
- **Approximate value:** numerical approximation over a specific range of \(n\).

A recurrence may be solvable exactly, yet for large algorithmic problems, a \(\Theta\) bound is often sufficient to compare scale.

## 12. Common mistakes when formulating and solving recurrences

- **Missing initial conditions:** the same rule can generate multiple sequences if enough initial values are not specified.
- **Index errors:** confusing \(a_0\) with \(a_1\), or using \(T(n-1)\) when the problem reduces size differently.
- **Insufficient initial terms:** a second-order model given only one initial condition.
- **Confusing state with cost:** the number of remaining elements and the number of operations performed are two different quantities, which may require two separate recurrences.
- **Omitting work outside recursive calls:** when writing a runtime recurrence, you must include splitting, combining, and current-level work.
- **Using the characteristic equation for nonlinear recurrences:** the characteristic root method in this lesson applies to linear recurrences with constant coefficients.
- **Forgetting repeated roots:** a characteristic root of multiplicity \(m\) requires terms \(n^jr^n\), not just \(r^n\).
- **Applying the Master theorem to the wrong form:** you must verify the number of subproblems, subproblem sizes, function \(f(n)\), and regularity condition.
- **Checking only a few terms:** matching a few initial values does not prove a formula holds for all \(n\).
- **Equating exact formulas with asymptotic order:** \(\Theta(n^2)\) does not mean the function equals exactly \(n^2\).

## 13. Procedure for solving a recurrence problem

When encountering a discrete process or recursive algorithm, follow this sequence:

1. State in words the tracked state and the meaning of the index \(n\).
2. Identify which previous states the current state depends on.
3. Formulate the recurrence relation, clearly noting the index domain.
4. Determine enough initial conditions from the starting scenario.
5. Identify the recurrence type:
   - First-order can be unfolded or solved via a fixed point.
   - Linear with constant coefficients can use the characteristic equation.
   - Non-homogeneous requires finding a particular solution.
   - Divide-and-conquer can use a recursion tree or the Master theorem.
6. Solve for a closed-form formula or asymptotic form.
7. Check the base cases and recurrence step.
8. Interpret the result in terms of units and practical meaning.
9. Check the assumptions: input size, integrality, resource limits, stopping cases, and per-step cost.

For real-world models, a mathematical formula is meaningful only when the state, initial conditions, and transition rule accurately reflect the process being modeled.

## 14. Self-check exercises

**Exercise 1.** A sequence satisfies

\[
a_n=a_{n-1}+4,\qquad a_0=3.
\]

Find a closed-form formula and compute \(a_{10}\).

**Exercise 2.** Solve the recurrence

\[
a_n=2a_{n-1}+3,\qquad a_0=1.
\]

**Exercise 3.** Solve the Fibonacci recurrence

\[
F_n=F_{n-1}+F_{n-2},\qquad F_0=0,\quad F_1=1
\]

using the characteristic equation. State the asymptotic growth rate.

**Exercise 4.** An algorithm has recurrence

\[
T(n)=T(n-1)+5n,\qquad T(1)=2.
\]

Use sum expansion to determine its growth order.

**Exercise 5.** An algorithm splits its input into two equal parts, recursively solves both parts, and requires \(n\) additional operations to combine them. Write the recurrence and determine its growth order.

**Exercise 6.** For

\[
a_n=2a_{n-1}-a_{n-2},\qquad a_0=1,\quad a_1=3,
\]

formulate the characteristic equation and find a closed-form formula.

**Exercise 7.** A queue has \(q_n\) tasks at the start of cycle \(n\), receives \(u_n\) new tasks, and processes \(v_n\) tasks during the cycle. Write a suitable recurrence and state a condition needed to keep the number of tasks non-negative.

**Exercise 8.** When applying the Master theorem to

\[
T(n)=4T(n/2)+n^2,
\]

determine \(a,b,p\), the applicable case, and the asymptotic result.

**Check answers:**

- Exercise 1:

\[
a_n=3+4n,\qquad a_{10}=43.
\]

- Exercise 2: The recurrence has homogeneous solution \(A2^n\). Trying a constant particular solution \(C\):
  \[
  C=2C+3\Rightarrow C=-3.
  \]
  Using \(a_0=1\), we have \(A-3=1\), so \(A=4\). Thus
  \[
  \boxed{a_n=4\cdot2^n-3.}
  \]

- Exercise 3: Characteristic equation \(r^2-r-1=0\), with two roots \((1\pm\sqrt5)/2\). Formula:
  \[
  F_n=\frac1{\sqrt5}
  \left[
  \left(\frac{1+\sqrt5}{2}\right)^n
  -
  \left(\frac{1-\sqrt5}{2}\right)^n
  \right].
  \]
  Hence \(F_n=\Theta(\varphi^n)\), where \(\varphi=(1+\sqrt5)/2\).

- Exercise 4:

\[
T(n)=2+5\sum_{k=2}^{n}k
=2+5\left(\frac{n(n+1)}2-1\right).
\]

Therefore \(T(n)=\Theta(n^2)\).

- Exercise 5:

\[
T(n)=2T(n/2)+n.
\]

By the Master theorem, \(a=2,b=2\), so \(p=\log_2 2=1\). We have \(f(n)=n=\Theta(n^p)\), which falls under Case 2, hence

\[
T(n)=\Theta(n\log n).
\]

- Exercise 6: Characteristic equation:
  \[
  r^2-2r+1=(r-1)^2=0.
  \]
  Double root \(r=1\), so \(a_n=A+Bn\). From \(a_0=1\), \(A=1\); from \(a_1=3\), \(B=2\). Thus
  \[
  \boxed{a_n=1+2n.}
  \]

- Exercise 7: Basic recurrence:
  \[
  q_{n+1}=q_n+u_n-v_n.
  \]
  We must ensure \(v_n\le q_n+u_n\) if new tasks arrive before processing; if processing happens before arrival, the condition and update order must be modeled differently. In all cases, the queue cannot have a negative number of tasks.

- Exercise 8: \(a=4,b=2\), so \(p=\log_2 4=2\). Since \(f(n)=n^2=\Theta(n^p)\), this falls under Case 2 with \(k=0\). Result:
  \[
  \boxed{T(n)=\Theta(n^2\log n).}
  \]

Recurrence relations turn a discrete process into an analyzable mathematical rule. Initial conditions specify the starting state; unfolding, characteristic equations, and recursion trees help find closed forms or growth rates. When applying these to algorithms and systems, we must check the model, stopping conditions, and practical meaning of each variable to ensure the solved result accurately reflects the original process.
