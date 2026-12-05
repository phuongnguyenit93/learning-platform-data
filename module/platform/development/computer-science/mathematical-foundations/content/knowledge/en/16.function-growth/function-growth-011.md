# Proving bounds from definitions rather than sample points

When analyzing the growth rate of a function or algorithm complexity, we often want to know whether a function is bounded above, bounded below, or has the same growth order as a reference function. The notations \(O\), \(\Omega\), and \(\Theta\) express those relationships. However, looking at a few initial values and concluding one function grows faster than another is not a proof.

An asymptotic bound is a statement about **all sufficiently large inputs**. To prove it, one must find constants and a threshold such that the inequality holds for all indices from that threshold onward. This is the core content of the definitions of Big-O, Big-Omega, and Big-Theta.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Learners need to develop the ability to reason about correctness and analyze algorithm growth. After this lesson, learners can:

- State the definitions of \(O\), \(\Omega\), and \(\Theta\) accurately using quantifiers, constants, and thresholds.
- Distinguish an empirical observation from an asymptotic proof.
- Choose a constant \(c\) and threshold \(n_0\) to prove a bound.
- Transform expressions into inequalities that hold for all \(n\geq n_0\).
- Prove a bound does not hold by contradiction or by choosing a sufficiently large input.
- Combine upper and lower bounds to prove a tight bound.
- Apply these techniques when analyzing the operation count of an algorithm.

## 1. Asymptotic bounds talk about the tail of a function

In this lesson, consider functions on positive integers:

\[
f,g:\mathbb{N}_{>0}\to\mathbb{R}_{\geq0}.
\]

The value \(f(n)\) can represent running time, memory usage, or a quantity depending on input size \(n\). The function \(g(n)\) is a reference function used for comparison, such as \(1\), \(\log n\), \(n\), \(n\log n\), \(n^2\), or \(2^n\).

When speaking of asymptotic growth, we care about behavior when \(n\) is sufficiently large. A number of small values may differ substantially without changing the asymptotic relationship if, past some threshold, the required inequality always holds.

For example, the two functions:

\[
f(n)=n^2+100n,\qquad g(n)=n^2
\]

have different values at every \(n>0\), yet the \(100n\) part can be bounded by a constant times \(n^2\) when \(n\geq1\). Therefore, the two functions have the same growth order in the sense of \(\Theta\).

### 1.1. Constants and threshold

A proof of an asymptotic bound usually must specify:

- \(c>0\): multiplicative constant in the inequality.
- \(n_0\geq1\): starting threshold from which the inequality holds.
- Condition: the inequality must hold for **all** \(n\geq n_0\).

The constant \(c\) and threshold \(n_0\) may depend on the two functions being considered, but must not change with \(n\). If each value of \(n\) requires a different constant, the definition has not been satisfied.

There is no need to find the smallest constant or the smallest threshold. One only needs to find a valid pair and prove the inequality holds from that threshold onward.

### 1.2. Why are a few values not enough?

Suppose we check two functions at \(n=1,2,3,4,5\) and see \(f(n)\leq g(n)\). This only proves the inequality at those five inputs.

One can construct a function that matches \(f(n)\) on all checked values, yet grows faster than \(g(n)\) afterward. For instance:

\[
h(n)=
\begin{cases}
n,&1\leq n\leq100,\\
n^2,&n>100.
\end{cases}
\]

In the first 100 values, \(h(n)=n\). If we only observe those values, we might mistakenly think \(h\) grows linearly. Yet for \(n>100\), the function equals \(n^2\).

A table of values can help form conjectures, spot patterns, and check calculations. It does not replace proving the inequality for all sufficiently large \(n\).

## 2. Definition of Big-O: upper bound

Let \(f,g\) be non-negative functions on positive integers with \(g(n)>0\) when \(n\) is sufficiently large. We say:

\[
\boxed{f\in O(g)}
\]

if there exist constants \(c>0\) and \(n_0\geq1\) such that:

\[
\boxed{
0\leq f(n)\leq c\,g(n)
\quad\text{for all }n\geq n_0.
}
\]

Big-O expresses an **asymptotic upper bound**: from some threshold onward, \(f(n)\) does not exceed a constant times \(g(n)\).

The notation \(f(n)=O(g(n))\) is often used as shorthand, though set-theoretically, \(O(g)\) is the set of functions bounded above by a constant times \(g\).

### 2.1. Reading quantifiers correctly

The definition has the form:

\[
\exists c>0\;\exists n_0\geq1\;
\forall n\geq n_0:
f(n)\leq c\,g(n).
\]

The order of quantifiers is very important:

- We get to choose one constant \(c\).
- We get to choose one threshold \(n_0\).
- Once chosen, the inequality must hold for every \(n\) from the threshold onward.

One must not choose \(c\) depending on each \(n\), and one must not merely check a finite number of values.

### 2.2. Simple example: prove \(3n+5\in O(n)\)

We need to find \(c>0,n_0\) such that:

\[
3n+5\leq cn
\]

for all \(n\geq n_0\).

For \(n\geq1\), we have \(5\leq5n\). Therefore:

\[
3n+5\leq3n+5n=8n.
\]

Choose:

\[
c=8,\qquad n_0=1.
\]

Because the inequality holds for all \(n\geq1\), by definition:

\[
\boxed{3n+5\in O(n).}
\]

We do not need to prove by building a table of values of \(n\). The inequality \(5\leq5n\) applies simultaneously to every integer \(n\geq1\).

### 2.3. Polynomial example: prove \(4n^2+7n+9\in O(n^2)\)

For \(n\geq1\):

\[
n\leq n^2,\qquad 1\leq n^2.
\]

Multiply the inequalities by the positive coefficients and add them up:

\[
\begin{aligned}
4n^2+7n+9
&\leq4n^2+7n^2+9n^2\\
&=20n^2.
\end{aligned}
\]

Choose \(c=20\), \(n_0=1\). We have:

\[
0\leq4n^2+7n+9\leq20n^2
\]

for all \(n\geq1\). Therefore:

\[
\boxed{4n^2+7n+9\in O(n^2).}
\]

This is a common technique for polynomials: when \(n\geq1\), every power lower than \(n^k\) does not exceed \(n^k\).

### 2.4. An upper bound does not need to be the tightest

From the example above, we can also prove:

\[
4n^2+7n+9\in O(n^3)
\]

because \(n^2\leq n^3\), \(n\leq n^3\), and \(1\leq n^3\) when \(n\geq1\). Yet \(O(n^3)\) is a looser bound than \(O(n^2)\).

Big-O only requires a valid upper bound. In algorithm analysis, we usually want to find a bound of the smallest provable growth order, though that is a goal of better description rather than a requirement in the definition.

## 3. Definition of Big-Omega: lower bound

We say:

\[
\boxed{f\in\Omega(g)}
\]

if there exist constants \(c>0\) and \(n_0\geq1\) such that:

\[
\boxed{
0\leq c\,g(n)\leq f(n)
\quad\text{for all }n\geq n_0.
}
\]

Big-Omega expresses an **asymptotic lower bound**: from some threshold onward, \(f(n)\) is at least a positive constant times \(g(n)\).

Quantifier form:

\[
\exists c>0\;\exists n_0\geq1\;
\forall n\geq n_0:
c\,g(n)\leq f(n).
\]

### 3.1. Example: prove \(5n^2+3n+2\in\Omega(n^2)\)

For \(n\geq1\), the terms \(3n\) and 2 are both non-negative. Therefore:

\[
5n^2+3n+2\geq5n^2.
\]

Choose:

\[
c=5,\qquad n_0=1.
\]

We have:

\[
5n^2\leq5n^2+3n+2
\]

for all \(n\geq1\). Thus:

\[
\boxed{5n^2+3n+2\in\Omega(n^2).}
\]

### 3.2. Linear lower bound example

Consider:

\[
f(n)=7n+4.
\]

For \(n\geq1\):

\[
7n\leq7n+4.
\]

Choosing \(c=7,n_0=1\), we obtain:

\[
\boxed{7n+4\in\Omega(n).}
\]

When proving a lower bound, we often drop non-negative terms to retain an easier-to-compare part. One must ensure the chosen domain makes the dropped terms genuinely non-negative.

### 3.3. A lower bound cannot be inferred from a few large values

Suppose \(f(1)\geq g(1)\), \(f(2)\geq g(2)\), and \(f(3)\geq g(3)\). This does not guarantee \(f(n)\geq c g(n)\) with a constant \(c>0\) for all sufficiently large \(n\).

An asymptotic lower bound requires the same positive constant and a fixed threshold. If the ratio \(f(n)/g(n)\) approaches 0, then there cannot be an \(\Omega(g(n))\) bound.

## 4. Definition of Big-Theta: tight bound

We say:

\[
\boxed{f\in\Theta(g)}
\]

if there exist constants \(c_1,c_2>0\) and \(n_0\geq1\) such that:

\[
\boxed{
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\quad\text{for all }n\geq n_0.
}
\]

Big-Theta expresses that \(f\) and \(g\) have the same asymptotic growth order: \(f\) has both an upper bound and a lower bound in terms of \(g\), ignoring constant factors.

### 4.1. Proving \(\Theta\) using two inequalities

Consider:

\[
f(n)=3n^2+5n+7.
\]

**Lower bound:** for \(n\geq1\):

\[
3n^2\leq3n^2+5n+7=f(n).
\]

**Upper bound:** because \(n\leq n^2\) and \(1\leq n^2\):

\[
\begin{aligned}
f(n)
&=3n^2+5n+7\\
&\leq3n^2+5n^2+7n^2\\
&=15n^2.
\end{aligned}
\]

Choose:

\[
c_1=3,\qquad c_2=15,\qquad n_0=1.
\]

Combining both sides:

\[
3n^2\leq f(n)\leq15n^2
\]

for all \(n\geq1\). Hence:

\[
\boxed{3n^2+5n+7\in\Theta(n^2).}
\]

The important point is that both inequalities are proved on the same domain \(n\geq1\).

### 4.2. Linear example

Consider:

\[
f(n)=7n+4.
\]

For all \(n\geq1\):

\[
7n\leq7n+4
\]

and because \(4\leq4n\):

\[
7n+4\leq11n.
\]

Therefore:

\[
7n\leq f(n)\leq11n.
\]

Choosing \(c_1=7,c_2=11,n_0=1\), it follows that:

\[
\boxed{7n+4\in\Theta(n).}
\]

### 4.3. Relationship among the three notations

From the definitions:

\[
\boxed{
f\in\Theta(g)
\iff
f\in O(g)\ \text{and}\ f\in\Omega(g).
}
\]

If we have proved both an upper bound and a lower bound with the same reference function, we have a tight bound.

The converse also holds: if we have two separate proofs for \(O(g)\) and \(\Omega(g)\), we take the larger of the two thresholds so that both inequalities hold simultaneously.

## 5. Procedure for proving a bound from the definition

A clear proof typically has six steps:

1. **Write the statement to be proved.** For example, \(f(n)\in O(g(n))\).
2. **Write the exact inequality from the definition.** For Big-O, we need \(f(n)\leq c g(n)\).
3. **Choose a candidate threshold.** Use \(n\geq1\), \(n\geq2\), or an appropriate threshold to simplify the expression.
4. **Find the constant.** Use inequalities valid on the chosen domain to bound the terms.
5. **Check non-negativity.** Verify that the function and compared side do not violate the definition's condition.
6. **Conclude with quantifiers.** Clearly state \(c\), \(n_0\) and assert the inequality holds for all \(n\geq n_0\).

### 5.1. Complete example with a polynomial having negative coefficients

Consider:

\[
f(n)=6n^2-4n+10.
\]

We want to prove \(f(n)\in O(n^2)\).

For \(n\geq1\), we have:

\[
-4n\leq0,\qquad10\leq10n^2.
\]

It follows that:

\[
\begin{aligned}
f(n)
&=6n^2-4n+10\\
&\leq6n^2+10n^2\\
&=16n^2.
\end{aligned}
\]

Furthermore, \(f(n)\geq0\) for all \(n\geq1\), because:

\[
6n^2-4n+10
=2n(3n-2)+10>0.
\]

Choose \(c=16,n_0=1\). Thus:

\[
\boxed{6n^2-4n+10\in O(n^2).}
\]

There is no need to take the absolute value of every coefficient and add mechanically. Each transformation must preserve the correct inequality direction on the chosen domain.

### 5.2. Example of choosing a threshold to handle a denominator

Consider:

\[
f(n)=\frac{n^2+3n}{2n+1}.
\]

We want to prove \(f(n)\in O(n)\).

For \(n\geq1\):

\[
2n+1\geq2n>0
\]

and:

\[
n^2+3n\leq4n^2.
\]

Since the denominator is positive:

\[
\begin{aligned}
f(n)
&=\frac{n^2+3n}{2n+1}\\
&\leq\frac{4n^2}{2n}\\
&=2n.
\end{aligned}
\]

Choose \(c=2,n_0=1\). Thus \(f(n)\in O(n)\).

If the denominator can equal 0 or change sign, one must determine the domain before cross-multiplying or dividing both sides.

### 5.3. Example with a square root

Consider:

\[
f(n)=\sqrt{n^2+4n}.
\]

For \(n\geq1\), we have \(4n\leq4n^2\). Since both sides are non-negative:

\[
n^2+4n\leq5n^2
\]

which gives:

\[
\sqrt{n^2+4n}\leq\sqrt5\,n.
\]

Choose \(c=\sqrt5,n_0=1\). Hence \(f(n)\in O(n)\).

For a lower bound, we also have:

\[
\sqrt{n^2+4n}\geq\sqrt{n^2}=n
\]

for \(n\geq1\). Thus:

\[
n\leq f(n)\leq\sqrt5\,n,
\]

so \(f(n)\in\Theta(n)\).

## 6. Proving a bound statement is false

Not every bound relationship holds. To refute \(f(n)\in O(g(n))\), one must prove that no pair of constants \(c,n_0\) satisfying the definition exists.

A common approach is to assume the bound holds and derive a contradiction by choosing \(n\) sufficiently large.

### 6.1. Proving \(n^2\notin O(n)\)

Suppose to the contrary that there exist \(c>0,n_0\) such that:

\[
n^2\leq cn
\]

for all \(n\geq n_0\).

Because \(n>0\), divide both sides by \(n\):

\[
n\leq c.
\]

However, we can choose an integer \(n\) larger than both \(n_0\) and \(c\). Then \(n\leq c\) cannot hold. Contradiction.

Therefore:

\[
\boxed{n^2\notin O(n).}
\]

### 6.2. Proving \(n\notin\Omega(n^2)\)

Suppose there exist \(c>0,n_0\) such that:

\[
cn^2\leq n
\]

for all \(n\geq n_0\).

Divide by \(n>0\):

\[
cn\leq1.
\]

Choose an integer \(n\) larger than \(1/c\) and no smaller than \(n_0\). Then \(cn>1\), a contradiction.

Thus:

\[
\boxed{n\notin\Omega(n^2).}
\]

### 6.3. A true upper bound does not mean the tight bound is true

Consider:

\[
f(n)=2n+3.
\]

For \(n\geq1\), we have:

\[
2n+3\leq5n\leq5n^2.
\]

Hence \(f(n)\in O(n^2)\). However, \(f(n)\notin\Theta(n^2)\).

If \(f(n)\in\Theta(n^2)\), there must exist \(c_1>0,n_0\) such that:

\[
c_1n^2\leq2n+3
\]

for all \(n\geq n_0\).

Yet for \(n\geq1\), \(2n+3\leq5n\). Hence the condition above implies:

\[
c_1n^2\leq5n
\quad\Rightarrow\quad
c_1n\leq5.
\]

Choosing an integer \(n\) larger than \(5/c_1\) and no smaller than \(n_0\) gives a contradiction. Thus there cannot be a lower bound in terms of \(n^2\).

In fact, \(2n+3\in\Theta(n)\), which is a tighter description.

## 7. Common inequality techniques

When proving bounds, we do not need to guess the exact constant from the start. We can use several basic inequalities to find a valid bound.

### 7.1. Comparing powers on \(n\geq1\)

For integers \(0\leq j\leq k\):

\[
n^j\leq n^k.
\]

Therefore, if:

\[
f(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_0
\]

and the coefficients \(a_i\) are non-negative, then for \(n\geq1\):

\[
f(n)\leq(a_k+a_{k-1}+\cdots+a_0)n^k.
\]

This is how one proves a polynomial with non-negative coefficients belongs to \(O(n^k)\).

If there are negative coefficients, one must analyze signs and transform separately; one cannot automatically replace all coefficients by their absolute values without explanation.

### 7.2. Bounding a sum by its largest term

If \(a_i\geq0\) and \(a_i\leq M\) for all \(i\) in a set of \(n\) elements, then:

\[
\sum_{i=1}^{n}a_i\leq nM.
\]

Example:

\[
\sum_{i=1}^{n}i\leq n\cdot n=n^2.
\]

Hence this sum belongs to \(O(n^2)\).

For a lower bound, if each term in a subset of size \(m\) is at least \(L\), then the sum is at least \(mL\).

### 7.3. Using \(n\geq n_0\) to replace terms

Some useful inequalities:

For \(n\geq1\):

\[
1\leq n,\quad n\leq n^2,\quad
\log_2 n\leq n,\quad
\sqrt n\leq n.
\]

For \(n\geq2\), we have:

\[
\log_2 n\geq1.
\]

One must not use an inequality without determining the domain on which it holds.

### 7.4. Separating out a sufficiently large threshold

Sometimes an expression is only easy to bound past a threshold larger than 1. For example, for \(n\geq10\):

\[
n+100\leq11n.
\]

We can choose \(c=11,n_0=10\) to prove \(n+100\in O(n)\).

It is not required to make the inequality hold from \(n=1\). The definition allows ignoring a finite initial segment.

## 8. Using limits as an aid, while still understanding the definition

If \(g(n)>0\) from some threshold onward and the limit of the ratio exists, we can deduce bound relationships:

- If \(\lim_{n\to\infty}f(n)/g(n)=L\) with \(0<L<\infty\), then \(f\in\Theta(g)\).
- If the limit equals 0, then \(f\in o(g)\), hence \(f\in O(g)\).
- If the limit equals \(+\infty\), then \(f\in\omega(g)\), hence \(f\in\Omega(g)\).

Limit criteria are useful, yet they do not replace the fundamental definition. When the limit does not exist or oscillates, we must return to direct inequalities or use other methods.

### 8.1. Example of a ratio with a finite positive limit

Consider:

\[
f(n)=5n^2+2n,\qquad g(n)=n^2.
\]

We have:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=
\lim_{n\to\infty}\left(5+\frac2n\right)=5.
\]

The limit equals 5, lying between 0 and infinity. Therefore \(f\in\Theta(g)\).

We can also prove directly: for \(n\geq1\), \(5n^2\leq f(n)\leq7n^2\). The direct method clearly shows the constants \(c_1=5,c_2=7,n_0=1\).

### 8.2. When the ratio has no limit

Consider:

\[
f(n)=n(2+(-1)^n),\qquad g(n)=n.
\]

The ratio:

\[
\frac{f(n)}{g(n)}=2+(-1)^n
\]

has no limit as \(n\to\infty\) because it alternates between 1 and 3. We have:

\[
n\leq f(n)\leq3n.
\]

Hence \(f\in\Theta(n)\), even though the ratio limit does not exist.

This example shows that the definition using constants and inequalities is broader than the limit criterion.

## 9. Applying to algorithm analysis

To analyze an algorithm, one must first model the operation count in terms of input size. Then prove bounds for the operation-counting function from the definition.

### 9.1. Single linear loop

Consider the pseudocode:

~~~text
for i = 0 to n - 1:
    perform one constant-time operation
~~~

If each iteration performs a fixed number of operations and the loop runs exactly \(n\) times, the operation count has the form:

\[
T(n)=an+b
\]

with constants \(a>0,b\geq0\).

For \(n\geq1\):

\[
an\leq an+b\leq(a+b)n.
\]

Therefore:

\[
T(n)\in\Theta(n).
\]

The conclusion is based on the loop count and two inequalities, not on running the program for a few values of \(n\).

### 9.2. Two nested loops

Consider the pseudocode:

~~~text
for i = 1 to n:
    for j = 1 to i:
        perform one constant-time operation
~~~

The number of inner operations is:

\[
T(n)=1+2+\cdots+n
=\frac{n(n+1)}2.
\]

For \(n\geq1\), we have:

\[
\frac{n^2}{2}
\leq
\frac{n(n+1)}2
\leq n^2,
\]

because \(n+1\leq2n\).

Choose \(c_1=1/2,c_2=1,n_0=1\). It follows that:

\[
\boxed{T(n)\in\Theta(n^2).}
\]

This is how one converts loop counts into an expression and then proves a tight bound.

### 9.3. Loop doubling the counter

Consider:

~~~text
i = 1
while i < n:
    perform one constant-time operation
    i = 2 * i
~~~

After \(k\) iterations, \(i=2^k\). The loop stops when \(2^k\geq n\), so the number of iterations is approximately \(\log_2 n\).

One can prove the bound by identifying the smallest integer \(k\) such that \(2^k\geq n\). Then:

\[
k=\lceil\log_2 n\rceil.
\]

For \(n\geq2\):

\[
\log_2 n\leq k<\log_2 n+1\leq2\log_2 n.
\]

Hence the number of iterations belongs to \(\Theta(\log n)\). Using base 2 or another base greater than 1 only changes a constant factor.

### 9.4. Bound of an algorithm and bound across all cases

One must clarify what the function \(T(n)\) represents:

- Running time on a specific input.
- Best-case time among inputs of size \(n\).
- Worst-case time among inputs of size \(n\).
- Average-case time under a stated distribution.

Only after specifying this do we prove \(O\), \(\Omega\), or \(\Theta\) for the corresponding function. One must not take data from one case and conclude a bound for all inputs without justification.

## 10. Inference rules from the definitions

The rules below help combine bounds that have already been proved.

### 10.1. Adding two Big-O bounds

If:

\[
f(n)\in O(g(n)),\qquad h(n)\in O(g(n)),
\]

then:

\[
f(n)+h(n)\in O(g(n))
\]

assuming the functions are non-negative from some threshold onward.

Suppose we have:

\[
f(n)\leq c_1g(n)\quad(n\geq n_1)
\]

and:

\[
h(n)\leq c_2g(n)\quad(n\geq n_2).
\]

For \(n\geq\max(n_1,n_2)\):

\[
f(n)+h(n)\leq(c_1+c_2)g(n).
\]

Choose the new constant \(c=c_1+c_2\) and the new threshold as the larger of the two thresholds.

### 10.2. Multiplying by a positive constant

If \(f\in O(g)\) and \(a>0\) is a constant, then:

\[
af\in O(g).
\]

Indeed, from \(f(n)\leq cg(n)\), it follows that:

\[
af(n)\leq acg(n).
\]

A constant factor does not change the asymptotic growth order.

### 10.3. Transitivity of Big-O

If:

\[
f\in O(g),\qquad g\in O(h),
\]

then:

\[
f\in O(h).
\]

Suppose from some threshold onward:

\[
f(n)\leq c_1g(n),\qquad
g(n)\leq c_2h(n).
\]

When \(n\) is larger than both thresholds:

\[
f(n)\leq c_1c_2h(n).
\]

Choose the constant \(c=c_1c_2\). This is an inference from the definition, not a rule based on intuition about growth rates.

### 10.4. Product of bounds

If \(f\in O(g)\) and \(h\in O(k)\), with non-negative functions, then:

\[
fh\in O(gk).
\]

Indeed, if \(f(n)\leq c_1g(n)\) and \(h(n)\leq c_2k(n)\), then:

\[
f(n)h(n)\leq c_1c_2g(n)k(n)
\]

from the larger of the two original thresholds onward.

Similar rules can be applied to \(\Omega\) and \(\Theta\) when sign and domain conditions are satisfied.

## 11. Common reasoning mistakes

**Only tabulating a few values.** A table helps observe patterns, but does not prove an inequality for all \(n\geq n_0\). Return to the quantifiers in the definition.

**Choosing a constant that depends on \(n\).** The constant \(c\) must be chosen once and kept fixed across the entire tail of the domain.

**Forgetting to state the threshold.** An inequality may fail at small values yet hold from a threshold onward. One must state \(n_0\) and prove the applicable domain.

**Reversing an inequality when multiplying or dividing.** One may only multiply or divide both sides by a positive number without reversing direction. If an expression can be negative, analyze its sign first.

**Proving only an upper bound and concluding \(\Theta\).** Big-Theta requires both an upper bound and a lower bound with positive constants.

**Using a loose bound and calling it a tight bound.** \(n\in O(n^2)\) is true, yet \(n\notin\Theta(n^2)\). One must check both sides.

**Dropping negative terms incorrectly.** When finding an upper bound, dropping a negative term makes the expression larger, which can be helpful; when finding a lower bound, one must analyze in the opposite way. Every dropped term must preserve the right inequality direction.

**Using a threshold for one inequality while forgetting the other.** For \(\Theta\), choose the larger of the upper-bound and lower-bound thresholds so both hold together.

**Confusing Big-O with worst-case running time.** Big-O is an upper-bound notation for an already specified function. To talk about worst case, one must define the worst-case time function first.

**Confusing asymptotic growth with actual performance at small sizes.** Constant factors, memory overhead, hardware, and data can cause an algorithm with a better asymptotic bound to run slower on small inputs.

## 12. Self-check exercises

**Exercise 1 — Proving Big-O.** Prove:

\[
6n+11\in O(n)
\]

by explicitly stating \(c\) and \(n_0\).

**Exercise 2 — Proving Big-O for a polynomial.** Prove:

\[
2n^3+4n^2+7n+9\in O(n^3).
\]

**Exercise 3 — Proving Big-Omega.** Prove:

\[
8n^2+3n+1\in\Omega(n^2).
\]

**Exercise 4 — Proving Big-Theta.** Find \(c_1,c_2,n_0\) to prove:

\[
5n+6\in\Theta(n).
\]

**Exercise 5 — Refuting a bound.** Prove:

\[
n^3\notin O(n^2).
\]

**Exercise 6 — Distinguishing upper bound and tight bound.** Prove \(4n+7\in O(n^2)\), then explain why \(4n+7\notin\Theta(n^2)\).

**Exercise 7 — Choosing a threshold.** Prove \(n+50\in O(n)\). What threshold \(n_0\) can be chosen to use the inequality \(50\leq n\)?

**Exercise 8 — Rational function.** Prove:

\[
\frac{n^2+2n}{3n+1}\in O(n).
\]

State the condition for dividing inequalities to be valid.

**Exercise 9 — Summation.** Use inequalities to prove:

\[
\sum_{i=1}^{n}i\in O(n^2).
\]

**Exercise 10 — Nested loops.** An algorithm performs exactly \(1+2+\cdots+n\) operations. Prove the operation count belongs to \(\Theta(n^2)\).

**Exercise 11 — Geometric progression.** A loop starts from \(i=1\), doubles \(i\) on each iteration, and stops when \(i\geq n\). Explain why the iteration count belongs to \(\Theta(\log n)\).

**Exercise 12 — Reasoning about quantifiers.** Explain why the statement "for every \(n\), there exists \(c_n>0\) such that \(f(n)\leq c_ng(n)\)" is not enough to prove \(f\in O(g)\).

**Suggested answers:**

1. For \(n\geq1\), \(11\leq11n\), so \(6n+11\leq17n\). Choose \(c=17,n_0=1\).
2. For \(n\geq1\), \(n^2\leq n^3\), \(n\leq n^3\), \(1\leq n^3\). Hence the expression does not exceed \((2+4+7+9)n^3=22n^3\). Choose \(c=22,n_0=1\).
3. \(8n^2+3n+1\geq8n^2\) for all \(n\geq1\). Choose \(c=8,n_0=1\).
4. For \(n\geq1\), \(5n\leq5n+6\leq11n\). Choose \(c_1=5,c_2=11,n_0=1\).
5. Suppose \(n^3\leq cn^2\) from some threshold onward. Dividing by \(n^2>0\) gives \(n\leq c\), a contradiction when choosing an integer \(n\) larger than \(c\) and the threshold.
6. For \(n\geq1\), \(4n+7\leq11n\leq11n^2\), so it belongs to \(O(n^2)\). If it belonged to \(\Theta(n^2)\), we would need \(c n^2\leq4n+7\leq11n\), implying \(cn\leq11\), which cannot hold for all sufficiently large \(n\).
7. Choose \(n_0=50\). For \(n\geq50\), \(50\leq n\), so \(n+50\leq2n\). Choose \(c=2\).
8. For \(n\geq1\), the numerator does not exceed \(3n^2\), and the denominator is at least \(3n>0\). Hence the rational expression does not exceed \(n\). Choose \(c=1,n_0=1\).
9. Each term \(i\leq n\), and there are \(n\) terms. Therefore the sum does not exceed \(n\cdot n=n^2\).
10. For \(n\geq1\), \(n^2/2\leq n(n+1)/2\leq n^2\). Choose \(c_1=1/2,c_2=1,n_0=1\).
11. After \(k\) iterations, the value is \(2^k\); the number of iterations is \(\lceil\log_2n\rceil\). For \(n\geq2\), \(\log_2n\leq k<2\log_2n\), so it belongs to \(\Theta(\log n)\).
12. Because \(c_n\) can grow arbitrarily with \(n\), for example by choosing \(c_n=f(n)/g(n)\) when \(g(n)>0\). The Big-O definition requires one fixed constant \(c\) that works for all \(n\) from some threshold onward.

## 13. Learning conclusion

Proving an asymptotic bound means proving an inequality that holds uniformly across the tail of the domain. Big-O needs an upper bound \(f(n)\leq c g(n)\), Big-Omega needs a lower bound \(c g(n)\leq f(n)\), and Big-Theta needs both bounds holding simultaneously from a threshold onward.

The key skill is not guessing a growth order from a few values, but reading quantifiers correctly, choosing constants independent of the input, determining a threshold, and transforming expressions using valid inequalities. When wanting to refute a bound, one can assume the definition holds and then choose a sufficiently large input to create a contradiction.

In algorithm analysis, start from operation counts or loop counts, formulate the function \(T(n)\), and then prove bounds on that function. When concluding, clearly state which case is being considered and which bound has been proved.
