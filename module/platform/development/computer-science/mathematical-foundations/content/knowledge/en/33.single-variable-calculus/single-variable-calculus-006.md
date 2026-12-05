# Mean value theorem and its hypotheses

The derivative describes the instantaneous rate of change of a function at a point. Meanwhile, many practical questions concern the amount of change over an entire interval: if an algorithm's runtime increases from \(f(a)\) to \(f(b)\), does there exist a point where the instantaneous rate equals the average rate of change? If the derivative is always positive, does the function increase on the entire interval? If the derivative is known to be bounded, can we bound the error when approximating a function by a straight line?

The **Mean Value Theorem** (MVT) connects the average rate of change on an interval with the derivative at least at one point inside that interval. The theorem seems simple, but the conclusion only holds when the hypotheses of continuity and differentiability are met.

This lesson presents Rolle's theorem, the Lagrange mean value theorem, and the generalized Cauchy form; explains the role of each hypothesis; illustrates with examples; and then uses the theorem to prove monotonicity, inequalities, uniqueness, and error bounds in computation.

## 1. Average and instantaneous rate of change

Given a function \(f\) defined on an interval containing \(a\) and \(b\), with \(a<b\).

The average rate of change of \(f\) on the closed interval \([a,b]\) is:

\[
\boxed{\frac{f(b)-f(a)}{b-a}}
\]

This is precisely the slope of the line passing through two points on the graph:

\[
(a,f(a)),\qquad (b,f(b))
\]

That line is called the **secant line**.

If \(f\) is differentiable at \(c\), the derivative:

\[
f'(c)=\lim_{h\to0}\frac{f(c+h)-f(c)}{h}
\]

is the instantaneous rate of change of the function at \(c\), and is also the slope of the tangent line at the point \((c,f(c))\).

The mean value theorem states that, under appropriate hypotheses, there is at least one point \(c\) between \(a\) and \(b\) such that:

\[
\boxed{
f'(c)=\frac{f(b)-f(a)}{b-a}
}
\]

In other words, at an interior point of the interval, the tangent line to the graph is parallel to the secant line connecting the two endpoints of the interval.

## 2. Rolle's theorem

Rolle's theorem is a special case that forms the foundation for the mean value theorem.

**Statement.** Suppose the function \(f\) satisfies:

1. \(f\) is continuous on the closed interval \([a,b]\).
2. \(f\) is differentiable on the open interval \((a,b)\).
3. \(f(a)=f(b)\).

Then there exists at least one point \(c\in(a,b)\) such that:

\[
\boxed{f'(c)=0}
\]

### Geometric intuition

If the graph starts and ends at the same height, while being unbroken and having derivatives inside, then there must be at least one point where the tangent line is horizontal.

That point can be a maximum, a minimum, or a stationary point that is not an extremum.

### Example

Consider:

\[
f(x)=x^2-4x+3
\]

on the interval \([1,3]\).

We have:

\[
f(1)=1-4+3=0
\]

\[
f(3)=9-12+3=0
\]

The polynomial function is continuous on \([1,3]\) and differentiable on \((1,3)\). Therefore, Rolle's theorem applies.

Derivative:

\[
f'(x)=2x-4
\]

Solve \(f'(c)=0\):

\[
2c-4=0\Rightarrow\boxed{c=2}
\]

The point \(c=2\) lies in \((1,3)\), exactly as the theorem states.

## 3. Lagrange's mean value theorem

**Statement.** Suppose the function \(f\) satisfies:

1. \(f\) is continuous on the closed interval \([a,b]\).
2. \(f\) is differentiable on the open interval \((a,b)\).

Then there exists at least one point \(c\in(a,b)\) such that:

\[
\boxed{
f'(c)=\frac{f(b)-f(a)}{b-a}
}
\]

This is the Lagrange form of the mean value theorem.

The point \(c\) is not necessarily unique. The theorem only guarantees that there is at least one point satisfying the equality.

### Example 1: square function

Given:

\[
f(x)=x^2
\]

on the interval \([1,3]\).

The function is continuous on \([1,3]\) and differentiable on \((1,3)\). The average rate of change is:

\[
\frac{f(3)-f(1)}{3-1}
=\frac{9-1}{2}=4
\]

By the theorem, there exists \(c\in(1,3)\) such that:

\[
f'(c)=4
\]

Since \(f'(x)=2x\), we solve:

\[
2c=4\Rightarrow\boxed{c=2}
\]

### Example 2: cubic function

Given \(f(x)=x^3\) on \([0,2]\). Average rate of change:

\[
\frac{8-0}{2}=4
\]

Derivative \(f'(x)=3x^2\). We need:

\[
3c^2=4
\]

so:

\[
c=\frac{2}{\sqrt3}
\]

This positive solution lies in \((0,2)\), so it satisfies the conclusion of the theorem.

## 4. Proving the mean value theorem using Rolle's theorem

We construct an auxiliary function that has the same value at both endpoints of the interval.

Let:

\[
m=\frac{f(b)-f(a)}{b-a}
\]

be the slope of the secant line. Set:

\[
g(x)=f(x)-\bigl(f(a)+m(x-a)\bigr)
\]

The function \(g\) is the difference between \(f\) and the line passing through \((a,f(a))\) with slope \(m\).

Since \(f\) is continuous on \([a,b]\) and differentiable on \((a,b)\), \(g\) is also continuous on \([a,b]\) and differentiable on \((a,b)\).

At the left endpoint:

\[
g(a)=f(a)-f(a)=0
\]

At the right endpoint:

\[
\begin{aligned}
g(b)
&=f(b)-\bigl(f(a)+m(b-a)\bigr)\\
&=f(b)-\bigl(f(a)+f(b)-f(a)\bigr)\\
&=0
\end{aligned}
\]

Therefore \(g(a)=g(b)\). By Rolle's theorem, there exists \(c\in(a,b)\) such that:

\[
g'(c)=0
\]

On the other hand:

\[
g'(x)=f'(x)-m
\]

It follows that:

\[
f'(c)-m=0
\]

or:

\[
\boxed{
f'(c)=\frac{f(b)-f(a)}{b-a}
}
\]

The mean value theorem is proved.

## 5. Role of each hypothesis

The two main hypotheses of Lagrange's theorem are continuity on the closed interval and differentiability on the open interval. Each condition ensures an essential part of the argument.

### Continuity on the closed interval

Continuity on \([a,b]\) ensures the function has no breaks at points in the interval, including both endpoints. It also allows applying the maximum and minimum value theorem on a closed interval in a classic proof of Rolle's theorem.

If the function is discontinuous, the conclusion may fail.

Example:

\[
f(x)=
\begin{cases}
0,&x<1\\
1,&x\ge1
\end{cases}
\]

on \([0,2]\). The function has:

\[
\frac{f(2)-f(0)}{2-0}=\frac12
\]

However, the derivative is 0 at every point \(x\ne1\), while at \(x=1\) the derivative does not exist. There is no point \(c\in(0,2)\) such that \(f'(c)=1/2\).

### Differentiability on the open interval

Differentiability ensures the derivative exists at every point inside the interval. If the function has a sharp corner or cusp, the conclusion may fail.

Example:

\[
f(x)=|x|
\]

on \([-1,1]\). The function is continuous on the interval and:

\[
\frac{f(1)-f(-1)}{1-(-1)}=0
\]

However:

\[
f'(x)=
\begin{cases}
-1,&x<0\\
1,&x>0
\end{cases}
\]

The derivative does not exist at \(x=0\). There is no point in \((-1,1)\) with derivative equal to 0.

### Why is differentiability not required at the two endpoints?

The theorem only needs the derivative at a point \(c\) lying in \((a,b)\). Therefore, one-sided or two-sided derivatives at \(a,b\) are not needed. The function only needs to be continuous at the two endpoints.

### Why is the condition \(a<b\) important?

The denominator \(b-a\) must be nonzero. The theorem is stated on an interval of positive length.

## 6. Cauchy's mean value theorem

Cauchy's theorem generalizes Lagrange's theorem to two functions.

**Statement.** Suppose \(f,g\) are continuous on \([a,b]\) and differentiable on \((a,b)\). Then there exists \(c\in(a,b)\) such that:

\[
\boxed{
(f(b)-f(a))g'(c)
=(g(b)-g(a))f'(c)
}
\]

If \(g'(c)\ne0\), we can write:

\[
\frac{f'(c)}{g'(c)}
=\frac{f(b)-f(a)}{g(b)-g(a)}
\]

when the denominator on the right-hand side is nonzero.

The cross-multiplied equality form is the safer statement because it does not require dividing by quantities that might be 0.

### Proof using Rolle's theorem

Set:

\[
h(x)=(f(b)-f(a))(g(x)-g(a))
-(g(b)-g(a))(f(x)-f(a))
\]

We have:

\[
h(a)=0
\]

and:

\[
\begin{aligned}
h(b)
&=(f(b)-f(a))(g(b)-g(a))\\
&\quad -(g(b)-g(a))(f(b)-f(a))\\
&=0
\end{aligned}
\]

The function \(h\) is continuous on \([a,b]\) and differentiable on \((a,b)\). By Rolle's theorem, there exists \(c\in(a,b)\) such that \(h'(c)=0\).

Compute the derivative:

\[
h'(x)=(f(b)-f(a))g'(x)
-(g(b)-g(a))f'(x)
\]

Substituting \(x=c\), we obtain:

\[
(f(b)-f(a))g'(c)
=(g(b)-g(a))f'(c)
\]

That is the conclusion of Cauchy's theorem.

### Lagrange as a special case

Choose \(g(x)=x\). Then:

\[
g(b)-g(a)=b-a,\qquad g'(c)=1
\]

Cauchy's theorem becomes:

\[
f(b)-f(a)=(b-a)f'(c)
\]

which is Lagrange's mean value theorem.

## 7. Geometric interpretation

For Lagrange's theorem, the secant line connecting the two endpoints of the graph has slope:

\[
m=\frac{f(b)-f(a)}{b-a}
\]

The theorem guarantees there is at least one tangent line at an interior point of the interval with the same slope.

~~~text
 y
 |
 |                         • (b, f(b))
 |                    ____/
 |               ____/       tiếp tuyến song song
 |          ____/             với đường cát tuyến
 |     •___/
 | (a, f(a))
 +-------------------------------- x
        a       c               b
~~~

The illustration only depicts the intuition. A function may have multiple points \(c\) satisfying the conclusion, and the graph does not necessarily have a simple shape like the drawing.

## 8. Using the theorem to prove a function is increasing or decreasing

The mean value theorem helps turn the sign of the derivative into a comparison of function values.

### Positive derivative

If \(f\) is continuous on \([a,b]\), differentiable on \((a,b)\), and:

\[
f'(x)>0\quad\text{for all }x\in(a,b)
\]

then \(f\) is strictly increasing on \([a,b]\).

Indeed, take any two points \(x_1<x_2\) in the interval. Applying the MVT on \([x_1,x_2]\), there exists \(c\in(x_1,x_2)\) such that:

\[
f(x_2)-f(x_1)=f'(c)(x_2-x_1)
\]

Since \(f'(c)>0\) and \(x_2-x_1>0\), it follows that:

\[
f(x_2)>f(x_1)
\]

### Negative derivative

Similarly, if:

\[
f'(x)<0
\]

on the interval under consideration, then the function is strictly decreasing.

### Nonnegative or nonpositive derivative

If \(f'(x)\ge0\) then \(f\) is nondecreasing; if \(f'(x)\le0\) then \(f\) is nonincreasing, under the corresponding continuity and differentiability hypotheses.

Note: the condition \(f'(x)\ge0\) does not necessarily give a strictly increasing function. For example, \(f(x)=x^3\) is strictly increasing even though its derivative is 0 at \(x=0\); whereas a constant function on an interval has derivative equal to 0 but is not strictly increasing.

## 9. Using the theorem to bound the change of a function

Suppose \(f\) is continuous on \([a,b]\), differentiable on \((a,b)\), and:

\[
|f'(x)|\le M
\]

for all \(x\in(a,b)\). By the MVT, for two points \(x,y\) in the interval, there exists \(c\) between them such that:

\[
f(x)-f(y)=f'(c)(x-y)
\]

Taking the absolute value:

\[
|f(x)-f(y)|
=|f'(c)||x-y|
\le M|x-y|
\]

Therefore:

\[
\boxed{|f(x)-f(y)|\le M|x-y|}
\]

This is a Lipschitz condition with constant \(M\). It indicates that the function cannot change faster than the rate bound \(M\).

### Example

For \(f(x)=\sin x\), we have:

\[
f'(x)=\cos x,\qquad |\cos x|\le1
\]

Thus, for all \(x,y\in\mathbb{R}\):

\[
\boxed{|\sin x-\sin y|\le|x-y|}
\]

This inequality is very useful when evaluating function sensitivity and error propagation.

## 10. Using the theorem to prove inequalities

The MVT often turns an inequality about a function into an inequality about its derivative.

### Example: logarithmic inequality

For \(x>0\), consider:

\[
f(x)=\ln x
\]

We have:

\[
f'(x)=\frac1x
\]

If \(x>1\), applying the MVT on \([1,x]\), there exists \(c\in(1,x)\) such that:

\[
\ln x-\ln1=\frac1c(x-1)
\]

Since \(c>1\), we have \(1/c<1\). Therefore:

\[
\boxed{\ln x<x-1\quad (x>1)}
\]

If \(0<x<1\), applying the MVT on \([x,1]\), there exists \(c\in(x,1)\) such that:

\[
0-\ln x=\frac1c(1-x)
\]

Since \(c<1\), we have \(1/c>1\), which implies:

\[
-\ln x>1-x
\]

or:

\[
\ln x<x-1
\]

Thus the inequality holds for all \(x>0,\ x\ne1\), and equality holds at \(x=1\).

### Example: trigonometric inequality

Since \(|\cos t|\le1\), from the result in the previous section:

\[
|\sin x-\sin y|\le|x-y|
\]

We obtain a global inequality without needing a Taylor series expansion.

## 11. Using the theorem to prove uniqueness

A common way to prove that an equation \(f(x)=0\) has at most one root is to prove that \(f\) is strictly monotonic.

Suppose \(f'(x)>0\) on an interval. Then \(f\) is strictly increasing. If there exist two roots \(x_1<x_2\), we must have:

\[
f(x_1)<f(x_2)
\]

but both are equal to 0, a contradiction.

Therefore, the equation has at most one root.

### Example

Consider the equation:

\[
x^3+x+1=0
\]

Set:

\[
f(x)=x^3+x+1
\]

We have:

\[
f'(x)=3x^2+1>0
\]

for all \(x\in\mathbb{R}\). Therefore \(f\) is strictly increasing and the equation has at most one real root.

On the other hand:

\[
f(-1)=-1<0,\qquad f(0)=1>0
\]

By the intermediate value theorem, there exists at least one root in \((-1,0)\). Combining the two results, the equation has exactly one real root.

## 12. Using the theorem to prove two functions are equal

Suppose \(f\) and \(g\) are continuous on the interval and differentiable in the open interval. If:

\[
f'(x)=g'(x)
\]

for all points inside the interval, then:

\[
(f-g)'(x)=0
\]

By the MVT, for all \(x<y\), there exists \(c\in(x,y)\) such that:

\[
(f-g)(y)-(f-g)(x)
=(f-g)'(c)(y-x)=0
\]

Therefore \(f-g\) is a constant function. That is, there exists a constant \(C\) such that:

\[
\boxed{f(x)=g(x)+C}
\]

This is the basis for the familiar conclusion: two antiderivatives of the same function on a connected interval differ only by a constant.

## 13. Relation to linear approximation error

At point \(a\), the linear approximation of \(f\) is:

\[
L(x)=f(a)+f'(a)(x-a)
\]

If the second derivative exists and is bounded:

\[
|f''(t)|\le M
\]

on the interval connecting \(a\) and \(x\), then the remainder of the linear approximation satisfies:

\[
\boxed{
|f(x)-L(x)|\le\frac{M}{2}|x-a|^2
}
\]

This result can be proved using Taylor's theorem with the Lagrange remainder; the mean value theorem is an important component in that argument.

Meaning: if the curvature of the function is bounded, the linear approximation error grows no faster than the square of the distance to the expansion point.

### Example

Consider \(f(x)=\cos x\) around \(a=0\). We have:

\[
L(x)=1
\]

because \(f(0)=1\), \(f'(0)=0\). Second derivative:

\[
f''(x)=-\cos x
\]

so \(|f''(x)|\le1\). Therefore:

\[
\boxed{|\cos x-1|\le\frac{x^2}{2}}
\]

for all \(x\) in the domain under consideration, especially on the interval connecting 0 and \(x\).

## 14. The mean value theorem and limits

The MVT also helps prove some limits. For example, if \(f\) is differentiable in a neighborhood of \(a\), then for \(x\ne a\), applying the MVT on the interval with endpoints \(a,x\), there exists \(c_x\) lying between \(a\) and \(x\) such that:

\[
\frac{f(x)-f(a)}{x-a}=f'(c_x)
\]

As \(x\to a\), the point \(c_x\to a\). If \(f'\) is continuous at \(a\), we deduce:

\[
\lim_{x\to a}\frac{f(x)-f(a)}{x-a}=f'(a)
\]

This is a direct interpretation of the definition of the derivative using average rates of change over increasingly smaller intervals.

It should be noted that differentiability at \(a\) is already the existence of the limit of the difference quotient; continuity of the derivative is a convenient sufficient condition for the limit argument above, not a necessary condition for the function to be differentiable.

## 15. Applications in algorithm and system analysis

### Growth rate of a cost function

Suppose \(T(n)\) is a runtime model extended to a real differentiable function \(T(x)\). On the interval \([a,b]\), the MVT states that there exists \(c\in(a,b)\) such that:

\[
T'(c)=\frac{T(b)-T(a)}{b-a}
\]

This relates the average runtime increase when the input size changes to the instantaneous growth rate at an intermediate size.

The continuous model is an analytical tool; actual input sizes are usually integers, so appropriate interpretation is needed when transferring results back to discrete algorithms.

### Bounding model sensitivity

If the output \(f(x)\) of a model has a derivative bounded by \(M\), then:

\[
|f(x)-f(y)|\le M|x-y|
\]

A small change in the input can only make the output change at most proportionally to \(M\). This is a foundational idea in stability analysis and sensitivity evaluation.

### Numerical error

If a function is replaced by a linear approximation in a computation step, bounds on the first or second derivative help control the error. The MVT provides quantitative bounds instead of relying solely on drawings or intuition.

## 16. Distinguishing the mean value theorem from the mean value theorem for integrals

Lagrange's mean value theorem states that there is a point where the derivative equals the average rate of change of the function:

\[
f'(c)=\frac{f(b)-f(a)}{b-a}
\]

Another theorem, often called the mean value theorem for integrals, states that if \(f\) is continuous on \([a,b]\), then there exists \(c\in[a,b]\) such that:

\[
\int_a^b f(x)\,dx=f(c)(b-a)
\]

The two theorems have different forms and conditions:

- Lagrange's MVT applies to functions continuous on the closed interval and differentiable in the open interval.
- The mean value theorem for integrals applies to functions continuous on the closed interval and relates the integral to a function value.

One should not confuse the two results just because both have "mean value" in their names.

## 17. Common mistakes when applying the MVT

- **Ignoring continuity on the closed interval:** knowing only that the function is differentiable in the open interval is not enough if the function is discontinuous at an endpoint.
- **Ignoring differentiability inside:** a function with a sharp corner or non-differentiable point can make the conclusion fail.
- **Looking for \(c\) outside the interval:** the guaranteed point must belong to \((a,b)\).
- **Assuming \(c\) is unique:** the theorem only guarantees the existence of at least one point.
- **Confusing average rate with derivative at endpoints:** the derivative equals the average rate at an interior point, not necessarily at \(a\) or \(b\).
- **Dividing in Cauchy's theorem when the denominator may be 0:** one should keep the cross-multiplied form if it is not yet known whether the derivative or difference in the denominator is nonzero.
- **Using the sign of the derivative incorrectly:** \(f'>0\) gives strictly increasing; \(f'\ge0\) only guarantees nondecreasing.
- **Claiming a function is differentiable when only continuity is known:** continuity does not imply differentiability.
- **Using the MVT for discrete functions:** the theorem requires a real function continuous and differentiable on the corresponding domains; an integer sequence does not automatically meet the conditions.
- **Forgetting to check \(a<b\):** the interval must have positive length for the difference quotient to be defined.

## 18. Problem-solving procedure

When needing to apply the mean value theorem:

1. Identify the interval \([a,b]\) and check \(a<b\).
2. Check that the function is continuous on the entire interval, including both endpoints.
3. Check that the function is differentiable at every point in the open interval.
4. Compute the difference quotient \((f(b)-f(a))/(b-a)\).
5. Write the equation \(f'(c)=(f(b)-f(a))/(b-a)\).
6. Solve the equation to find candidate points.
7. Keep the solutions lying in \((a,b)\).
8. If the goal is to prove monotonicity or an inequality, apply the MVT on an arbitrary subinterval.
9. Clearly state the hypotheses and conclusion; do not claim uniqueness unless proved separately.

## 19. Self-check

**Exercise 1.** State Lagrange's mean value theorem.

If \(f\) is continuous on \([a,b]\) and differentiable on \((a,b)\), there exists \(c\in(a,b)\) such that:

\[
f'(c)=\frac{f(b)-f(a)}{b-a}
\]

**Exercise 2.** Given \(f(x)=x^2+1\) on \([1,3]\). Find the point \(c\) guaranteed by the MVT.

We have:

\[
\frac{f(3)-f(1)}{3-1}
=\frac{10-2}{2}=4
\]

Since \(f'(x)=2x\), we solve \(2c=4\), obtaining:

\[
\boxed{c=2}
\]

**Exercise 3.** Why does \(f(x)=|x|\) on \([-1,1]\) not satisfy the differentiability hypothesis of the MVT?

The function is not differentiable at \(x=0\), even though it is continuous on the interval.

**Exercise 4.** If \(f'(x)>0\) on an interval and the function satisfies the necessary hypotheses, what do we conclude?

The function is strictly increasing on that interval.

**Exercise 5.** If \(|f'(x)|\le3\), state a bound for \(|f(5)-f(2)|\), assuming the MVT hypotheses hold on \([2,5]\).

\[
|f(5)-f(2)|\le3|5-2|=9
\]

**Exercise 6.** When is Rolle's theorem a special case of the MVT?

When \(f(a)=f(b)\), the difference quotient is 0, so there exists \(c\in(a,b)\) such that \(f'(c)=0\).

**Exercise 7.** How does Cauchy's theorem differ from Lagrange's theorem?

Cauchy's theorem considers two functions \(f,g\) and gives the equality:

\[
(f(b)-f(a))g'(c)
=(g(b)-g(a))f'(c)
\]

Lagrange's theorem is obtained when choosing \(g(x)=x\).

**Exercise 8.** Does the MVT state that the point \(c\) is unique?

No. The theorem only guarantees the existence of at least one point; there may be multiple points satisfying it.

The mean value theorem connects the average rate of change to the derivative at an interior point of the interval. The two core hypotheses are that the function is continuous on the closed interval and differentiable on the open interval. From Rolle's, Lagrange's, and Cauchy's theorems, we have tools to prove monotonicity, uniqueness, inequalities, and error bounds. Each time it is applied, one must check the hypotheses first, identify the correct interval, and interpret the existing point \(c\) within the scope of the theorem's conclusion.