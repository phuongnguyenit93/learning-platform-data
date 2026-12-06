# Continuity and properties on closed intervals

A continuous function has no jumps or holes at points within the domain under consideration. This intuition becomes especially useful when the domain is a closed interval \([a,b]\): in addition to continuity at interior points, the function must also be one-sided continuous at both endpoints. The combination of continuity and the closed, bounded nature of the interval produces the foundational theorems of calculus.

Two important results are the **extreme value theorem** and the **intermediate value theorem**. The first guarantees that a continuous function on a closed interval attains both a maximum and a minimum value. The second guarantees that the function takes on every value between the two values at the endpoints. From there we can prove the existence of roots, guarantee that an optimal solution exists, and construct root-finding algorithms by bisecting intervals.

This topic belongs to the Single-Variable Calculus chapter of COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. It connects limits, continuity, and compactness with existence arguments in optimization, numerical algorithm analysis, and modeling with real functions.

## Learning objectives

After this lesson, learners can:

- Define continuity at a point using limits and using the epsilon–delta condition.
- Distinguish continuity inside an interval from one-sided continuity at the endpoints.
- Use algebraic rules and function composition to deduce continuity.
- State and apply the extreme value theorem on a closed interval.
- State and apply the intermediate value theorem to prove the existence of roots.
- Explain the role of compactness of a closed and bounded interval.
- Distinguish pointwise continuity from uniform continuity.
- Identify conclusions that no longer hold when the domain is not closed or not bounded.
- Relate the theorems to optimization and root-finding algorithms.

## 1. Closed intervals and continuity

### 1.1. The closed interval \([a,b]\)

For two real numbers \(a<b\), the closed interval:

\[
[a,b]=\{x\in\mathbb R:a\leq x\leq b\}
\]

includes both endpoints a and b. This is a closed and bounded set in \(\mathbb R\), and therefore compact by the Heine–Borel theorem.

Compactness is the reason why important theorems of calculus can guarantee the existence of a maximum value, a minimum value, or a point attaining an intermediate value.

### 1.2. Continuity at an interior point

Let a function \(f\) be defined in a neighborhood of a point c. The function f is **continuous at c** if:

\[
\boxed{\lim_{x\to c}f(x)=f(c)}
\]

This requires that the limit exists and equals the value of the function at c.

By the epsilon–delta definition, f is continuous at c if for every \(\varepsilon>0\), there exists \(\delta>0\) such that:

\[
|x-c|<\delta
\quad\Longrightarrow\quad
|f(x)-f(c)|<\varepsilon
\]

for all x in the domain of the function.

Meaning: if the input x is sufficiently close to c, then the output f(x) can be guaranteed to be arbitrarily close to f(c).

### 1.3. Continuity at endpoints

When considering a function on a closed interval \([a,b]\), at the endpoint a we can only approach from the right. Therefore, f is right-continuous at a if:

\[
\boxed{\lim_{x\to a^+}f(x)=f(a)}
\]

At the endpoint b, we require left-continuity:

\[
\boxed{\lim_{x\to b^-}f(x)=f(b)}
\]

We say that f is continuous on \([a,b]\) if:

- f is continuous at every \(c\in(a,b)\).
- f is right-continuous at a.
- f is left-continuous at b.

It is not required for f to be defined outside the interval \([a,b]\).

### 1.4. Examples

The function:

\[
f(x)=x^2
\]

is continuous on all of \(\mathbb R\), and therefore continuous on any finite closed interval.

The function:

\[
g(x)=\sqrt{x}
\]

is continuous on \([0,+\infty)\). At 0, continuity is understood from the right:

\[
\lim_{x\to0^+}\sqrt{x}=0=g(0)
\]

The function:

\[
h(x)=\frac1x
\]

is continuous on \([1,2]\), but cannot be extended to a continuous function on \([0,2]\) by that formula because the function is undefined at 0.

## 2. Ways to recognize continuity

### 2.1. Sequential criterion

A function f is continuous at c if and only if for every sequence \((x_n)\) in the domain satisfying \(x_n\to c\), we have:

\[
\boxed{f(x_n)\to f(c)}
\]

This criterion is useful when proving that a function is not continuous. One only needs to find a sequence \(x_n\to c\) such that \(f(x_n)\) does not converge to \(f(c)\).

For example, the function:

\[
f(x)=
\begin{cases}
1,&x\ne0\\
0,&x=0
\end{cases}
\]

is not continuous at 0. Choosing \(x_n=1/n\), we have \(x_n\to0\), yet \(f(x_n)=1\) for all n, so \(f(x_n)\not\to f(0)=0\).

### 2.2. Limit criterion

To check continuity at c, three conditions must be verified:

1. \(f(c)\) is defined.
2. \(\lim_{x\to c}f(x)\) exists.
3. The limit equals \(f(c)\).

If the left-hand and right-hand limits exist but differ, the two-sided limit does not exist and the function is not continuous at c.

### 2.3. Continuity on an interval

Continuity on an interval is continuity at each point of the interval according to the permitted direction of approach. The phrase “continuous on a closed interval” includes the two one-sided conditions at the endpoints, rather than only checking points strictly between a and b.

## 3. Rules that preserve continuity

If f and g are continuous at c, then the following functions are also continuous at c:

\[
f+g,\qquad f-g,\qquad fg
\]

When \(g(c)\ne0\), the quotient:

\[
\frac{f}{g}
\]

is also continuous at c.

If g is continuous at c and f is continuous at \(g(c)\), then the composite function:

\[
(f\circ g)(x)=f(g(x))
\]

is continuous at c.

### 3.1. Elementary functions

Polynomial functions are continuous on \(\mathbb R\). Rational functions are continuous at every point where the denominator is nonzero. The square root function is continuous on its domain \([0,+\infty)\); exponential, logarithmic, trigonometric, and inverse trigonometric functions are continuous on their respective domains.

From the sum, product, quotient, and composition rules, we can deduce the continuity of many expressions without returning to an epsilon–delta proof from scratch.

### 3.2. Example applying the rules

Consider:

\[
f(x)=\frac{x^2+3x+1}{x+2}
\]

Both the numerator and denominator are polynomials and thus continuous on \(\mathbb R\). The denominator is nonzero when \(x\ne-2\). Therefore f is continuous on:

\[
(-\infty,-2)\cup(-2,+\infty)
\]

The function is not defined at \(x=-2\), so one cannot say f is continuous on an interval containing that point.

### 3.3. Absolute value, maximum, and minimum of two functions

If f and g are continuous on a domain, then:

\[
\max(f,g)=\frac{f+g+|f-g|}{2}
\]

and:

\[
\min(f,g)=\frac{f+g-|f-g|}{2}
\]

are also continuous, because the absolute value function is continuous and the operations preserve continuity.

This is useful when describing a function defined in terms of the larger or smaller of two quantities.

## 4. Extreme value theorem

### 4.1. Statement

If f is continuous on a closed interval \([a,b]\), then f is bounded on that interval and attains both its maximum and minimum values. Specifically, there exist \(x_{\min},x_{\max}\in[a,b]\) such that:

\[
\boxed{
f(x_{\min})\leq f(x)\leq f(x_{\max})
\quad\text{for all }x\in[a,b]
}
\]

The value \(f(x_{\min})\) is the absolute minimum, and \(f(x_{\max})\) is the absolute maximum of f on \([a,b]\).

This theorem is also known as the Weierstrass extreme value theorem.

### 4.2. Distinguishing boundedness from attaining extrema

A function is bounded if there exist real numbers m, M such that:

\[
m\leq f(x)\leq M
\quad\text{for all }x\in[a,b]
\]

This does not yet guarantee that m or M is a value that the function actually takes. The extreme value theorem makes a stronger claim: there are points in the interval where the function attains those exact two extreme values.

### 4.3. Example

Consider:

\[
f(x)=x^2-2x+3,\qquad x\in[0,3]
\]

We write:

\[
f(x)=(x-1)^2+2
\]

The minimum value is 2 at \(x=1\). On the interval [0,3], the maximum value is:

\[
f(3)=9-6+3=6
\]

Hence:

\[
2\leq f(x)\leq6
\quad\text{for all }x\in[0,3]
\]

The continuous function and closed interval guarantee that both extreme values are attained.

### 4.4. Why are both continuity and a closed interval needed?

The closedness and boundedness of the domain together with the continuity of the function create the existence guarantee. If any condition is missing, the conclusion can fail.

**Non-closed domain:** consider \(f(x)=x\) on \((0,1)\). The function is continuous and bounded, but attains neither the minimum value 0 nor the maximum value 1 because the two endpoints do not belong to the domain.

**Unbounded domain:** consider \(f(x)=x\) on \([0,+\infty)\). The function is continuous and attains the minimum value 0, but is not bounded above and therefore has no maximum value.

**Discontinuous function on a closed interval:** consider:

\[
g(x)=
\begin{cases}
x,&0<x<1\\
2,&x=0\text{ or }x=1
\end{cases}
\]

The function is bounded on [0,1], but has no minimum value: the infimum is 0 yet is not attained at any point. Thus the conclusion of the theorem can fail when continuity is lacking.

This example shows that continuity is an essential condition to guarantee that both extrema are attained.

## 5. Proof idea for the extreme value theorem

The proof relies on the compactness of a closed interval and the property that the image of a compact set under a continuous function remains compact.

### 5.1. Two results on compactness

In the space of real numbers:

- A set is compact if and only if it is closed and bounded.
- The image of a compact set under a continuous function is compact.

Since \([a,b]\) is closed and bounded, it is compact. If f is continuous on \([a,b]\), the image set:

\[
f([a,b])=\{f(x):x\in[a,b]\}
\]

is also compact in \(\mathbb R\).

### 5.2. Deducing the two extrema

A nonempty compact set in \(\mathbb R\) is closed and bounded. Therefore \(f([a,b])\) has a finite infimum and supremum, and since the set is closed, these two values belong to the image set itself.

Consequently, there exist \(x_{\min},x_{\max}\in[a,b]\) such that:

\[
f(x_{\min})=\min f([a,b])
\]

and:

\[
f(x_{\max})=\max f([a,b])
\]

That is the conclusion of the theorem.

### 5.3. What the theorem does not say

The theorem guarantees that points attaining extrema exist, but does not indicate where those points lie. It also does not guarantee that the extremum point is unique, and it does not provide a formula for computing the extreme values.

To find specific extremum points, we may additionally need derivatives, sign analysis, endpoint checks, or other optimization methods.

## 6. Intermediate value theorem

### 6.1. Statement

If f is continuous on \([a,b]\) and L is a number lying between \(f(a)\) and \(f(b)\), then there exists at least one \(c\in[a,b]\) such that:

\[
\boxed{f(c)=L}
\]

If:

\[
f(a)\leq L\leq f(b)
\]

or:

\[
f(b)\leq L\leq f(a)
\]

then the value L is attained by the function at a point in the closed interval.

This theorem is also called the Bolzano–Cauchy intermediate value theorem.

### 6.2. Root-existence case

Set:

\[
g(x)=f(x)-L
\]

The function g is continuous on [a,b]. If:

\[
g(a)\cdot g(b)<0
\]

then g(a) and g(b) have opposite signs. By the intermediate value theorem, there is \(c\in(a,b)\) such that \(g(c)=0\), or:

\[
\boxed{f(c)=L}
\]

In particular, for \(L=0\), if f is continuous and:

\[
\boxed{f(a)f(b)<0}
\]

then the equation \(f(x)=0\) has at least one root in \((a,b)\).

### 6.3. Example proving an equation has a root

Prove that the equation:

\[
x^3+x-1=0
\]

has at least one root in [0,1].

Set:

\[
f(x)=x^3+x-1
\]

This is a polynomial and thus continuous on [0,1]. We compute:

\[
f(0)=-1<0,\qquad f(1)=1>0
\]

The two values have opposite signs. By the intermediate value theorem, there exists \(c\in(0,1)\) such that:

\[
f(c)=0
\]

Thus the equation has at least one root in (0,1). This argument proves existence without needing to solve the equation exactly.

### 6.4. Example with a nonzero intermediate value

Consider:

\[
f(x)=x^2,\qquad x\in[1,3]
\]

We have \(f(1)=1\) and \(f(3)=9\). Since \(L=5\) lies between 1 and 9, there exists c in [1,3] such that:

\[
c^2=5
\]

In fact \(c=\sqrt5\), but the theorem only needs to guarantee that c exists.

## 7. Proof idea for the intermediate value theorem

Assume \(f(a)<L<f(b)\). Consider the set:

\[
S=\{x\in[a,b]:f(x)\leq L\}
\]

Since \(f(a)<L\), the set S is nonempty. Since S lies in [a,b], it is bounded above. Set:

\[
c=\sup S
\]

We prove \(f(c)=L\).

Because \(f(a)<L<f(b)\) and f is one-sided continuous at both endpoints, S contains points greater than a sufficiently close to a and contains no points sufficiently close to b. Therefore \(a<c<b\), so two-sided continuity at c can be used.

If \(f(c)<L\), continuity at c guarantees the existence of a neighborhood of c on which f remains less than L. Then there is a point greater than c that still belongs to S, contradicting that c is the least upper bound.

If \(f(c)>L\), continuity at c guarantees that f remains greater than L in a neighborhood of c. However, by the definition of supremum, there are points of S approaching c from the left; at those points f does not exceed L. This contradicts continuity.

Since both possibilities \(f(c)<L\) and \(f(c)>L\) cannot occur, we have:

\[
f(c)=L
\]

The case \(f(b)<L<f(a)\) is proved similarly, or by applying the argument to the function \(-f\).

## 8. Consequences of the intermediate value theorem

### 8.1. Every value between the endpoints is attained

If f is continuous on [a,b], the image \(f([a,b])\) contains every number between \(f(a)\) and \(f(b)\). Thus the graph of the function cannot “jump over” an intermediate value.

### 8.2. The image of an interval is an interval

For any \(x_1,x_2\in[a,b]\), suppose \(f(x_1)\leq f(x_2)\). Every number L lying between these two values is attained by f at a point between \(x_1\) and \(x_2\), owing to continuity on the segment joining the two points.

Therefore, the set \(f([a,b])\) is an interval. Combined with the extreme value theorem, we also know this image interval has the form:

\[
\boxed{f([a,b])=[m,M]}
\]

where:

\[
m=\min_{x\in[a,b]}f(x),\qquad
M=\max_{x\in[a,b]}f(x)
\]

### 8.3. Uniqueness of roots is not guaranteed

The intermediate value theorem only asserts that at least one point c exists. A value L may be attained at multiple points.

Example:

\[
f(x)=x(x-1)(x-2),\qquad x\in[0,2]
\]

We have \(f(0)=0\), \(f(2)=0\), and the equation \(f(x)=0\) has three roots \(0,1,2\). Continuity alone does not guarantee monotonicity or uniqueness of a root.

To prove uniqueness of a root, an additional condition such as f being strictly monotonic on the interval is usually required.

## 9. Uniform continuity on closed intervals

### 9.1. Pointwise continuity

A function f is continuous at c if for each \(\varepsilon>0\), we can find a \(\delta>0\) such that:

\[
|x-c|<\delta
\Longrightarrow
|f(x)-f(c)|<\varepsilon
\]

The value \(\delta\) may depend on both c and \(\varepsilon\). As c changes, we may have to choose a different \(\delta\).

### 9.2. Uniform continuity

A function f on a set D is called **uniformly continuous** if for every \(\varepsilon>0\), there exists a \(\delta>0\) such that:

\[
\boxed{
|x-y|<\delta
\Longrightarrow
|f(x)-f(y)|<\varepsilon
}
\]

for all \(x,y\in D\).

The difference is that the same \(\delta\) must work for all pairs of points in D. \(\delta\) depends only on \(\varepsilon\), not on the position x or y.

### 9.3. Heine–Cantor theorem

If f is continuous on a compact set D in \(\mathbb R\), then f is uniformly continuous on D. In particular:

\[
\boxed{
f\text{ is continuous on }[a,b]
\Longrightarrow
f\text{ is uniformly continuous on }[a,b]
}
\]

This theorem guarantees that on a closed and bounded interval, the variation of the function can be controlled uniformly across the entire domain.

### 9.4. Proof idea

Suppose f is continuous on [a,b] but not uniformly continuous. Then there exist \(\varepsilon_0>0\) and two sequences \(x_n,y_n\in[a,b]\) such that:

\[
|x_n-y_n|<\frac1n
\]

yet:

\[
|f(x_n)-f(y_n)|\geq\varepsilon_0
\]

Since [a,b] is compact, the sequence \(x_n\) has a subsequence converging to a point c in [a,b]. Because the distance between \(x_n\) and \(y_n\) tends to 0, the corresponding subsequence of \(y_n\) also converges to c.

Continuity at c tells us that the function values along both subsequences converge to \(f(c)\). Then the difference \(|f(x_n)-f(y_n)|\) along the subsequences must tend to 0, contradicting the fact that it is always at least \(\varepsilon_0\).

Therefore f must be uniformly continuous on [a,b].

### 9.5. Comparative examples

The function:

\[
f(x)=x^2
\]

is uniformly continuous on [0,2] by the Heine–Cantor theorem.

On \(\mathbb R\), the function \(x^2\) is not uniformly continuous. Choose:

\[
x_n=n,\qquad y_n=n+\frac1n
\]

We have:

\[
|x_n-y_n|=\frac1n\to0
\]

but:

\[
|x_n^2-y_n^2|
=2+\frac1{n^2}\to2
\]

Hence no single \(\delta\) can be found that works on all of \(\mathbb R\) for every \(\varepsilon\).

The function:

\[
g(x)=\frac1x
\]

is continuous on (0,1] but not uniformly continuous on this interval. Choosing:

\[
x_n=\frac1n,\qquad
y_n=\frac1{n+1}
\]

gives \(|x_n-y_n|\to0\), while:

\[
|g(x_n)-g(y_n)|=1
\]

for all n. This shows that missing the endpoint 0 can destroy uniform continuity.

### 9.6. A simple sufficient condition: Lipschitz

If there exists a constant \(K\geq0\) such that:

\[
|f(x)-f(y)|\leq K|x-y|
\quad\text{for all }x,y\in D
\]

then f is called a Lipschitz function on D. Every Lipschitz function is uniformly continuous: for \(K>0\), choose \(\delta=\varepsilon/K\); if \(K=0\), the function is constant and trivially uniformly continuous.

If f is continuous on [a,b], differentiable on (a,b), and its derivative is bounded by \(|f'(x)|\leq K\) for all \(x\in(a,b)\), the mean value theorem gives:

\[
|f(x)-f(y)|\leq K|x-y|
\]

for all x, y in the interval. Therefore f is Lipschitz and uniformly continuous.

## 10. Counterexamples when hypotheses are missing

The theorems on closed intervals generally cannot be applied intact on open intervals or unbounded intervals.

### 10.1. Continuous but not attaining extrema on an open interval

Consider:

\[
f(x)=x,\qquad x\in(0,1)
\]

The function is continuous and bounded:

\[
0<f(x)<1
\]

yet attains neither 0 nor 1. The infimum is 0 and the supremum is 1; neither belongs to the range.

### 10.2. Continuous but unbounded on a non-compact domain

Consider:

\[
g(x)=\frac1x,\qquad x\in(0,1]
\]

The function is continuous on its domain, but is unbounded above as x approaches 0 from the right. Therefore it has no maximum value.

### 10.3. Lack of continuity breaks the intermediate value property

Consider the function on [-1,1]:

\[
h(x)=
\begin{cases}
-1,&x<0\\
1,&x\geq0
\end{cases}
\]

We have \(h(-1)=-1\) and \(h(1)=1\), yet there is no x satisfying \(h(x)=0\). The function jumps at 0, so it is not continuous and the intermediate value theorem cannot be applied.

### 10.4. Summary table of the role of hypotheses

| Hypothesis | Guaranteed conclusion |
|---|---|
| f continuous on [a,b] | Bounded and attains max, min |
| f continuous on [a,b] | Attains every value between f(a) and f(b) |
| f continuous on a compact set | Uniformly continuous |
| Only continuous on an open interval | Not enough to guarantee attaining max or min |
| Only continuous on an unbounded domain | Not enough to guarantee boundedness |
| Discontinuous function | Does not satisfy conditions to apply the intermediate value theorem |

## 11. Applications in root finding and optimization

### 11.1. Proving root existence without solving exactly

In many problems, the expression \(f(x)=0\) is too complicated to solve explicitly. If two points a, b can be found such that f is continuous on [a,b] and:

\[
f(a)f(b)<0
\]

then one can conclude that the equation has at least one root in that interval. This is an existence proof, not a formula for the root.

### 11.2. Bisection method

Suppose f is continuous on [a,b] and \(f(a)f(b)<0\). Set the midpoint:

\[
m=\frac{a+b}{2}
\]

If \(f(m)=0\), we have found a root. Otherwise:

- If \(f(a)f(m)<0\), a root is still guaranteed in [a,m].
- If \(f(m)f(b)<0\), a root is still guaranteed in [m,b].

Each step retains an interval whose two endpoints have opposite signs, so it still contains at least one root. The interval length is halved after each iteration.

After n steps, the remaining interval length is:

\[
\frac{b-a}{2^n}
\]

If the midpoint of the final interval is chosen as the root approximation, the absolute error does not exceed:

\[
\boxed{\frac{b-a}{2^{n+1}}}
\]

This is a positional error guarantee based on continuity and the sign-change condition at the endpoints.

### 11.3. Bisection pseudocode

~~~text
bisection(f, a, b, n):
    require f(a) * f(b) < 0

    for i = 1 to n:
        m = (a + b) / 2

        if f(m) == 0:
            return m

        if f(a) * f(m) < 0:
            b = m
        else:
            a = m

    return (a + b) / 2
~~~

In floating-point computation, the case where \(f(m)\) is very close to 0 must be handled with an appropriate tolerance, avoiding exact floating-point equality checks. It is also necessary to ensure that evaluating f does not overflow or produce non-finite values.

### 11.4. Guaranteeing the existence of an optimal solution

Suppose a cost function f is continuous on a compact feasible region K. By the extreme value theorem, f attains its minimum value on K:

\[
\exists x^*\in K:
\quad f(x^*)=\min_{x\in K}f(x)
\]

This guarantees that the optimization problem has at least one optimal solution. However, the theorem does not guarantee uniqueness of the solution, does not tell which algorithm will find it, and does not guarantee that the global extremum can be computed quickly.

### 11.5. Applications in computer science

- **Threshold finding:** a continuous function representing error as a function of a parameter can be used to prove the existence of a value that makes the error reach a threshold.
- **Numerical algorithm analysis:** the intermediate value theorem helps prove that an equation defining an equilibrium point or a root has a solution.
- **Parameter optimization:** if the parameter domain is closed and bounded and the objective function is continuous, at least one optimal configuration exists.
- **Numerical convergence checking:** uniform continuity allows uniform control over output changes when input errors are small on a compact domain.

## 12. Common mistakes

**Checking continuity only on the interior of the interval.** On [a,b], one must also check right-continuity at a and left-continuity at b.

**Confusing the limit with the function value.** For continuity at c, the limit must exist, the function must be defined at c, and the two values must be equal.

**Assuming a continuous function always attains its maximum and minimum values.** This requires a compact domain, such as a closed and bounded interval [a,b]. On an open interval or unbounded domain, the conclusion can be false.

**Confusing boundedness with attaining extrema.** The function \(f(x)=x\) on (0,1) is bounded yet attains neither its infimum 0 nor its supremum 1.

**Using the intermediate value theorem when the function is not continuous.** Opposite-sign values at the endpoints are not enough if the function has a jump inside.

**Concluding that the intermediate value theorem guarantees a unique root.** The theorem only guarantees at least one root. Uniqueness requires an extra condition, such as strict monotonicity.

**Confusing an intermediate value with the arithmetic mean.** The value L can be any number between the two endpoint values; it does not have to be their average.

**Confusing pointwise continuity with uniform continuity.** In the definition of uniform continuity, the same \(\delta\) must work for every pair of points in the domain.

**Assuming continuity on any domain implies uniform continuity on that domain.** The function \(x^2\) is continuous on \(\mathbb R\) but not uniformly continuous on all of \(\mathbb R\).

**Assuming the extreme value theorem shows how to find extrema.** The theorem guarantees that extremum points exist; finding specific points requires additional methods.

**Using the bisection method when both endpoints have the same sign.** The sign-change condition is how the basic bisection procedure guarantees a root. If both endpoints have the same sign, a root may still exist, but a different argument or method is needed.

**Confusing the interval length with the midpoint error.** After n steps, the interval length is \((b-a)/2^n\); the midpoint error is at most half of that length.

## 13. Procedure for applying theorems on closed intervals

When you need to prove that a function attains an extremum or takes on a value, follow this sequence:

1. **Identify the domain.** Check whether the domain is truly [a,b] with finite a, b or another compact set.
2. **Check the domain of definition.** Ensure the function is defined at every point in the domain, including both endpoints.
3. **Prove continuity.** Use limits, algebraic rules, or continuity of elementary functions.
4. **Choose the right theorem.** To prove max/min attainment, use the extreme value theorem; to prove an intermediate value is attained, use the intermediate value theorem.
5. **Check endpoint conditions.** For root-finding problems, compute f(a), f(b) and inspect the signs or position of the target value.
6. **Write the conclusion accurately.** State “there exists at least one point” if the theorem does not guarantee uniqueness.
7. **Find specific values if needed.** Use derivatives, algebraic manipulation, bisection, or a suitable numerical algorithm.
8. **State limitations.** Distinguish existence guarantees from the ability to find roots, uniqueness, and convergence speed.

## 14. Self-check exercises

### Exercise 1: Checking continuity at an endpoint

Given \(f(x)=\sqrt{x}\) on [0,4]. Is the function continuous at the endpoint 0?

**Answer:** Yes. We examine the right-hand limit:

\[
\lim_{x\to0^+}\sqrt{x}=0=f(0)
\]

### Exercise 2: Classifying continuous functions

Is the function \(f(x)=1/(x-2)\) continuous on [0,1]?

**Answer:** Yes. The denominator is nonzero throughout [0,1], so the rational function is continuous on this interval.

### Exercise 3: Finding extrema on a closed interval

Find the minimum and maximum values of \(f(x)=x^2\) on [-2,3].

**Answer:** The minimum value is 0 at x = 0. The maximum value is 9 at x = 3.

### Exercise 4: Open interval

Does the function \(f(x)=x\) on (0,1) attain a maximum value?

**Answer:** No. The function is bounded above by 1, but there is no x in (0,1) such that \(f(x)=1\). The supremum equals 1 but is not a maximum.

### Exercise 5: Intermediate value theorem

Prove that \(x^3-2=0\) has a root in [1,2].

**Answer:** Set \(f(x)=x^3-2\). The function is continuous on [1,2], \(f(1)=-1<0\), and \(f(2)=6>0\). By the intermediate value theorem, there exists c in (1,2) such that \(f(c)=0\).

### Exercise 6: Root existence for a nonzero value

A continuous function f on [0,2] has \(f(0)=3\) and \(f(2)=9\). Is there guaranteed to exist c such that \(f(c)=6\)?

**Answer:** Yes. 6 lies between 3 and 9, so the intermediate value theorem guarantees the existence of c in [0,2] with \(f(c)=6\).

### Exercise 7: Is sign change necessary for a root?

If f is continuous on [a,b] and \(f(a)f(b)>0\), can we conclude that f has no root in the interval?

**Answer:** No. For example, \(f(x)=x^2-1\) on [-2,2] has positive values at both endpoints yet has two roots −1 and 1. Sign change is a sufficient condition to guarantee a root, not a necessary condition.

### Exercise 8: Uniqueness

Does the intermediate value theorem guarantee that the equation \(f(x)=L\) has only one root?

**Answer:** No. The theorem only guarantees at least one root. Strict monotonicity is a sufficient condition commonly used to guarantee at most one root.

### Exercise 9: Number of bisection steps

An initial interval has length 8. After 4 bisection steps, what is the remaining interval length?

**Answer:**

\[
\frac{8}{2^4}=\frac12
\]

### Exercise 10: Midpoint error

The initial interval [0,4] is bisected 5 times. What is the guaranteed upper bound on the error of the final interval's midpoint?

**Answer:**

\[
\frac{4}{2^{5+1}}=\frac1{16}=0,0625
\]

### Exercise 11: Uniform continuity

Is the function \(f(x)=x^2\) uniformly continuous on [−1,1]?

**Answer:** Yes, because f is continuous on the closed and bounded interval [−1,1], so by the Heine–Cantor theorem, f is uniformly continuous.

### Exercise 12: Counterexample to uniform continuity

Is the function \(f(x)=x^2\) uniformly continuous on \(\mathbb R\)?

**Answer:** No. Choosing \(x_n=n\), \(y_n=n+1/n\), the input distance tends to 0 while the difference in function values tends to 2.

### Exercise 13: Role of continuity

Given the function h on [-1,1] equal to −1 when x < 0 and equal to 1 when x ≥ 0. Why can the intermediate value theorem not be used to conclude there is \(h(c)=0\)?

**Answer:** h is not continuous at 0. In fact, h only takes the values −1 and 1, not 0.

### Exercise 14: Optimization on a compact domain

A cost function is continuous on a closed and bounded parameter set K. What can be concluded about the minimum value?

**Answer:** By the extreme value theorem on a compact set, the function attains its minimum value at least at one point of K. The theorem does not guarantee a unique optimal point.

## Conclusion

On a closed interval [a,b], continuity must be understood at every interior point together with one-sided continuity at both endpoints. Continuity combined with compactness guarantees that the function is bounded and attains its maximum and minimum values; meanwhile, the intermediate value theorem guarantees that the function attains every value between the two endpoint values. On a compact interval, a continuous function is also uniformly continuous, helping control output variation uniformly. These theorems prove the existence of roots and optimal solutions, but do not by themselves guarantee uniqueness or provide an algorithm to find them. When applying them, one must thoroughly check the domain, continuity, and endpoint conditions before drawing conclusions.
