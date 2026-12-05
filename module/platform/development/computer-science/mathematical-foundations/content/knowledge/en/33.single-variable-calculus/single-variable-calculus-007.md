# Monotonicity, extrema, and curve analysis

In **Computer Science Mathematical Foundations**, single-variable calculus helps describe how a quantity changes when the input changes. We can use derivatives to determine whether a function is increasing or decreasing, find maximum or minimum values, and understand the overall shape of its graph. These techniques appear when optimizing runtime, cost, resource usage, load thresholds, and performance models.

A **monotonic function** maintains a single direction of variation on an interval: always increasing or always decreasing in either the non-strict or strict sense. **Extrema** are the maximum or minimum values locally or over the entire domain under consideration. **Curve analysis** combines the sign of the first derivative, the second derivative, limits, and special points to sketch the behavior of a function.

This lesson develops the monotonicity and extrema tests, distinguishes local extrema from global extrema, explains concavity and inflection points, and then applies the curve analysis procedure to polynomial and rational function examples.

## 1. Monotonicity of a function

Let a function \(f\) be defined on an interval \(I\).

- \(f\) is **nondecreasing** on \(I\) if for all \(x_1<x_2\) in \(I\):
  \[
  f(x_1)\leq f(x_2).
  \]
- \(f\) is **nonincreasing** on \(I\) if:
  \[
  f(x_1)\geq f(x_2).
  \]
- \(f\) is **strictly increasing** if:
  \[
  x_1<x_2\implies f(x_1)<f(x_2).
  \]
- \(f\) is **strictly decreasing** if:
  \[
  x_1<x_2\implies f(x_1)>f(x_2).
  \]

Nondecreasing and nonincreasing allow the function to have flat segments; strictly increasing and strictly decreasing do not. When briefly saying “monotonically increasing” or “monotonically decreasing”, one must specify whether the non-strict or strict sense is being used.

A function may be monotonic on individual intervals without being monotonic on its entire domain. Therefore, when analyzing it, we split the domain at the points where the sign of the derivative can change.

## 2. Derivatives and direction of variation

The derivative \(f'(x)\) represents the instantaneous rate of change of \(f\) with respect to \(x\). The sign of the derivative indicates the direction of variation:

- \(f'(x)>0\): the graph goes up as \(x\) increases.
- \(f'(x)<0\): the graph goes down as \(x\) increases.
- \(f'(x)=0\): the tangent line is horizontal at that point, if the derivative exists.

The mean value theorem explains this relationship. If \(f\) is continuous on \([a,b]\) and differentiable on \((a,b)\), there exists \(c\in(a,b)\) such that:

\[
f'(c)=\frac{f(b)-f(a)}{b-a}.
\]

If \(f\) is continuous on every closed subinterval and differentiable inside those subintervals, \(f'(x)\geq0\) on an interval implies \(f\) is nondecreasing on the interval. If \(f'(x)>0\) at every point in the interval, \(f\) is strictly increasing. Similarly, \(f'(x)\leq0\) gives a nonincreasing function, while \(f'(x)<0\) gives a strictly decreasing function.

The condition \(f'(x)>0\) is a simple sufficient condition to conclude strict increase. The derivative can equal 0 at a few points while the function is still strictly increasing, for example \(f(x)=x^3\).

## 3. Critical points and stationary points

A number \(c\) in the interior of the domain of \(f\) is called a **critical number** if:

\[
f'(c)=0
\]

or the derivative \(f'(c)\) does not exist.

If \(f'(c)=0\), \(c\) is also called a **stationary point**. A critical point can be a maximum, a minimum, an inflection point with a horizontal tangent, or not an extremum.

Critical points are the candidates to check when finding extrema in the interior of the domain. A point where the function is undefined is not a critical point of the function; however, it can split the domain into separate intervals that need to be analyzed individually.

For problems on a closed interval \([a,b]\), the two endpoints \(a,b\) must also be checked when finding the global maximum and minimum values, even though they are not called critical points under the interior-point definition.

## 4. Local extrema and global extrema

A point \(c\) is a **local maximum point** if there exists a neighborhood of \(c\) such that:

\[
f(x)\leq f(c)
\]

for all \(x\) in the domain sufficiently close to \(c\).

Similarly, \(c\) is a **local minimum point** if:

\[
f(x)\geq f(c)
\]

in a neighborhood of \(c\).

If the inequality holds for all \(x\) in the entire domain under consideration, we have an **absolute/global maximum** or **absolute/global minimum**.

It is necessary to distinguish between a point and a value:

- \(c\) is the point where the extremum is attained.
- \(f(c)\) is the extremum value.

A function may have multiple points attaining the same global maximum or minimum value. A local extremum is not necessarily a global extremum.

## 5. Fermat's theorem on extrema

If \(f\) has a local extremum at an interior point of its domain and \(f\) is differentiable at that point, then:

\[
\boxed{f'(c)=0}.
\]

This theorem tells us that a differentiable local extremum must be a stationary point. However, the converse is not true: \(f'(c)=0\) does not guarantee an extremum.

Example:

\[
f(x)=x^3,\qquad f'(x)=3x^2.
\]

At \(x=0\), the derivative is 0, but the function continues to increase through that point. Therefore \(0\) is neither a maximum nor a minimum.

Fermat's theorem also does not rule out points where the derivative does not exist. The function \(f(x)=|x|\) has a minimum at \(x=0\), even though the derivative does not exist there.

## 6. Finding global extrema on a closed interval

If \(f\) is continuous on a closed interval \([a,b]\), the extreme value theorem guarantees that \(f\) attains both a global maximum and a global minimum on that interval.

To find these values:

1. Find the points \(c\in(a,b)\) such that \(f'(c)=0\).
2. Find the points in \((a,b)\) where \(f'\) does not exist while \(f\) is still defined.
3. Evaluate \(f\) at all candidate points and at the two endpoints \(a,b\).
4. Compare the values: the largest is the global maximum, and the smallest is the global minimum.

For example, consider \(f(x)=x^2-2x\) on \([0,3]\). We have:

\[
f'(x)=2x-2=0\implies x=1.
\]

Evaluate at the candidates:

\[
f(0)=0,\qquad f(1)=-1,\qquad f(3)=3.
\]

Thus the global minimum value is \(-1\) at \(x=1\), and the global maximum value is \(3\) at \(x=3\).

On an open interval or an unbounded domain, a function may fail to attain a maximum or minimum value. For instance, \(f(x)=x\) on \((0,1)\) attains neither a maximum nor a minimum, even though its upper and lower bounds are 1 and 0, respectively.

## 7. First derivative test

The **first derivative test** uses the sign of \(f'\) on both sides of a critical point \(c\). For a point where the derivative does not exist, additionally assume \(f\) is continuous at \(c\); otherwise, an isolated value of the function at \(c\) could create an extremum even if the signs of the derivative on both sides are the same.

| Sign of \(f'\) before and after \(c\) | Conclusion at \(c\) |
|---|---|
| \(+\) then \(-\) | Local maximum |
| \(-\) then \(+\) | Local minimum |
| \(+\) then \(+\) | No extremum by the sign test |
| \(-\) then \(-\) | No extremum by the sign test |

If the sign does not change and the function is continuous at \(c\), the critical point is not a local extremum according to this test. That point may still be an inflection point or another special point.

For example, \(f(x)=x^3\) has \(f'(x)=3x^2\), which is positive on both sides of 0. The function does not change direction of variation, so there is no extremum at 0.

The first derivative test applies even when \(f'(c)\) does not exist, as long as we can determine the sign of the derivative on both sides of \(c\).

## 8. Second derivative test

If \(f'(c)=0\) and \(f\) has a continuous second derivative in a neighborhood of \(c\), the **second derivative test** gives the conclusion:

- If \(f''(c)>0\), the graph is concave up around \(c\), so \(c\) is a local minimum.
- If \(f''(c)<0\), the graph is concave down around \(c\), so \(c\) is a local maximum.
- If \(f''(c)=0\), the test is inconclusive.

Example:

\[
f(x)=x^2,\quad f'(0)=0,\quad f''(0)=2>0.
\]

Thus \(x=0\) is a local minimum point.

With:

\[
g(x)=-x^2,\quad g'(0)=0,\quad g''(0)=-2<0,
\]

the point \(x=0\) is a local maximum.

If \(f''(c)=0\), we must return to the first derivative sign test or use another method. For instance, \(x^4\) has a minimum at 0, whereas \(x^3\) has no extremum at 0; both have first and second derivatives equal to 0 at that point.

## 9. Concavity of a graph

**Concavity** describes how the slope of the graph changes.

- If \(f''(x)>0\) on an interval, \(f'\) is increasing and the graph is **concave up**.
- If \(f''(x)<0\) on an interval, \(f'\) is decreasing and the graph is **concave down**.

One can visualize a concave-up graph as a bowl opening upward, and a concave-down graph as an arch opening downward. This is a description of curvature, not merely whether the function is increasing or decreasing.

A function can be increasing while concave down, or decreasing while concave up. The sign of \(f'\) determines the direction of variation; the sign of \(f''\) determines the change in slope.

If \(f''\) does not exist at a point, we can still examine concavity on both sides using the sign of \(f''\) on the neighboring intervals.

## 10. Inflection points

An **inflection point** is a point on the graph where the function changes concavity as it passes through that point: from concave up to concave down or vice versa. Typically, the function also needs to be continuous at the inflection point so that the two branches of the graph connect through that point.

To find inflection point candidates, we usually solve:

\[
f''(x)=0
\]

and find the points in the domain where \(f''\) does not exist. Then we must check the sign of \(f''\) on both sides to confirm that the concavity actually changes.

The condition \(f''(c)=0\) only produces candidates; it does not automatically prove that \(c\) is an inflection point.

Example:

\[
f(x)=x^3,\qquad f''(x)=6x.
\]

For \(x<0\), \(f''(x)<0\), so the graph is concave down. For \(x>0\), \(f''(x)>0\), so the graph is concave up. Therefore \((0,0)\) is an inflection point.

Conversely, \(f(x)=x^4\) has \(f''(0)=0\), but \(f''(x)=12x^2\) does not change sign when crossing 0. Thus 0 is not an inflection point.

## 11. Other elements in curve analysis

Besides monotonicity and concavity, a complete curve analysis usually examines:

**Domain:** the values of \(x\) for which the function is defined. Denominators cannot be 0; expressions under square roots must be nonnegative in the real numbers; arguments of logarithms must be positive.

**Axis intercepts:** the roots of \(f(x)=0\) give the \(x\)-intercepts; \(f(0)\) gives the \(y\)-intercept if 0 is in the domain.

**Symmetry:** if \(f(-x)=f(x)\), the function is even and its graph is symmetric about the \(y\)-axis. If \(f(-x)=-f(x)\), the function is odd and its graph is symmetric about the origin.

**Limits and asymptotes:** limits at boundary points or infinity describe the behavior near regions where the graph may approach a line.

- A vertical asymptote \(x=a\) can occur if \(f(x)\to+\infty\) or \(-\infty\) as \(x\to a\) from at least one appropriate side.
- A horizontal asymptote \(y=L\) occurs if:
  \[
  \lim_{x\to+\infty}f(x)=L
  \quad\text{or}\quad
  \lim_{x\to-\infty}f(x)=L.
  \]
- An oblique (slant) asymptote \(y=mx+b\) can be examined when \(f(x)-(mx+b)\to0\) at one side of infinity.

A graph may have different asymptotes at the two infinities. Not every function has asymptotes.

## 12. Curve analysis procedure

A function can be analyzed in the following sequence:

1. **Find the domain:** clearly state excluded points or valid intervals.
2. **Find intercepts and symmetry:** solve \(f(x)=0\), compute \(f(0)\) if defined, and check even/odd symmetry.
3. **Compute the first derivative:** simplify \(f'(x)\), find its roots and non-differentiable points in the domain.
4. **Build the sign table for \(f'\):** divide the domain into intervals and determine where the function increases/decreases.
5. **Determine extrema:** use sign changes of \(f'\), or use the second derivative test when its conditions are met.
6. **Compute the second derivative:** find concave-up/concave-down intervals and inflection point candidates.
7. **Check inflection points:** confirm that the sign of \(f''\) changes across each candidate point.
8. **Examine limits and asymptotes:** analyze near points excluded from the domain and as \(x\to\pm\infty\).
9. **Check endpoints:** if the domain under consideration is a closed interval, evaluate at the two endpoints when finding global extrema.
10. **Synthesize:** combine the information into a consistent description or sketch of the graph.

The sign table should be split at all roots of \(f'\), points where \(f'\) does not exist, and points that need attention regarding the domain. Do not omit a point simply because the derivative is not 0 there.

## 13. Complete example: cubic function

Consider:

\[
f(x)=x^3-3x.
\]

**Step 1 — Domain and intercepts.**

The domain is \(\mathbb R\). We factor:

\[
f(x)=x(x^2-3),
\]

so the \(x\)-intercepts are:

\[
x=-\sqrt3,\quad 0,\quad \sqrt3.
\]

**Step 2 — First derivative.**

\[
f'(x)=3x^2-3=3(x-1)(x+1).
\]

The critical points are \(x=-1\) and \(x=1\).

Sign table:

| Interval | \((-\infty,-1)\) | \((-1,1)\) | \((1,+\infty)\) |
|---|---:|---:|---:|
| Sign of \(f'(x)\) | \(+\) | \(-\) | \(+\) |
| Variation | Increasing | Decreasing | Increasing |

Since \(f'\) changes from positive to negative at \(-1\), the function attains a local maximum:

\[
f(-1)=(-1)^3-3(-1)=2.
\]

Since \(f'\) changes from negative to positive at \(1\), the function attains a local minimum:

\[
f(1)=1-3=-2.
\]

**Step 3 — Concavity and inflection point.**

\[
f''(x)=6x.
\]

- For \(x<0\), \(f''(x)<0\): the graph is concave down.
- For \(x>0\), \(f''(x)>0\): the graph is concave up.

Concavity changes when crossing \(x=0\), and \(f(0)=0\), so \((0,0)\) is an inflection point.

**Step 4 — Behavior at infinity.**

\[
\lim_{x\to-\infty}f(x)=-\infty,\qquad
\lim_{x\to+\infty}f(x)=+\infty.
\]

The function has no global maximum or minimum on \(\mathbb R\), even though it has two local extrema.

## 14. Complete example: rational function and horizontal asymptote

Consider:

\[
g(x)=\frac{x}{x^2+1}.
\]

**Domain:** since \(x^2+1>0\) for all \(x\), the domain is \(\mathbb R\).

**Derivative:**

\[
g'(x)=\frac{(x^2+1)-2x^2}{(x^2+1)^2}
=\frac{1-x^2}{(x^2+1)^2}.
\]

The denominator is always positive, so the sign of the derivative depends on \(1-x^2\):

- \(g'(x)<0\) when \(x<-1\).
- \(g'(x)>0\) when \(-1<x<1\).
- \(g'(x)<0\) when \(x>1\).

Therefore \(x=-1\) is a local minimum point and \(x=1\) is a local maximum point:

\[
g(-1)=-\frac12,\qquad
g(1)=\frac12.
\]

**Horizontal asymptote:**

\[
\lim_{x\to\pm\infty}\frac{x}{x^2+1}=0.
\]

Thus \(y=0\) is a horizontal asymptote at both infinities. The function has global minimum \(-1/2\) and global maximum \(1/2\), attained at \(-1\) and \(1\), respectively.

The second derivative is:

\[
g''(x)=\frac{2x(x^2-3)}{(x^2+1)^3}.
\]

The denominator is positive. The sign of \(g''\) changes at the roots \(-\sqrt3,0,\sqrt3\), so all three points are the \(x\)-coordinates of inflection points. The points on the graph are:

\[
\left(-\sqrt3,-\frac{\sqrt3}{4}\right),\quad
(0,0),\quad
\left(\sqrt3,\frac{\sqrt3}{4}\right).
\]

This example combines monotonicity, extrema, concavity, inflection points, and asymptotes in a single analysis.

## 15. Optimizing an objective function

Many computer science problems can be modeled using a single-variable objective function:

\[
C(x)=\text{cost when choosing parameter }x.
\]

We want to find \(x\) that minimizes or maximizes \(C(x)\) within the allowed domain. The derivative helps identify stationary points, while the constraint domain and endpoints help select the global optimum.

For example, a simple cost model is:

\[
C(x)=x^2-8x+20,\qquad 0\leq x\leq6.
\]

We have:

\[
C'(x)=2x-8.
\]

The stationary point \(x=4\) lies in the domain. Since:

\[
C''(x)=2>0,
\]

this is a local minimum. Check both endpoints:

\[
C(0)=20,\quad C(4)=4,\quad C(6)=8.
\]

Thus \(x=4\) gives the global minimum cost on the domain \([0,6]\).

In practice, an objective function may not be differentiable everywhere, may have multiple variables, or may have complex constraints. In such cases it is necessary to extend to multivariable optimization, convex optimization, or numerical methods; the results of single-variable calculus remain the foundation for understanding slopes and extremum conditions.

## 16. Applications in computer science

### Cost and performance analysis

A continuous model \(T(n)\) can approximate runtime as a function of input size. A positive derivative indicates that time increases with size on the interval under consideration; a negative derivative can indicate a region where increasing an input resource reduces cost in the model.

### Choosing configuration parameters

If \(C(x)\) represents cost as a function of a parameter such as batch size, number of threads, or cache level, extrema of \(C\) suggest good configurations. It is necessary to check the feasible domain and the endpoints, because practical configurations are constrained.

### Thresholds and sensitivity

The derivative indicates the approximate change in output when the input changes slightly. If \(|f'(x)|\) is large, the output is sensitive to changes in \(x\); if it is close to 0, the output is less sensitive in that region. The second derivative indicates whether sensitivity is increasing or decreasing.

### Machine learning

A loss function in one parameter can be analyzed using derivatives to find stationary points and understand curvature. Local minima, global minima, and concavity are important concepts when studying optimization.

### Model reliability

A function describing success probability or error rate as a function of load can increase, decrease, or reach an extremum. Curve analysis helps identify stable operating regions and regions where quality degrades.

## 17. Notes on using continuous models for discrete data

In algorithms, input size \(n\), number of threads, or number of tasks are usually integers. Derivatives are defined for functions of a real variable, so when using calculus we often construct a continuous model or an interpolation to approximate behavior.

Derivative results indicate the trend of the continuous model. They do not automatically prove the monotonicity of the sequence of values at integers, nor do they guarantee that the real-valued optimum is a valid integer choice.

If an integer \(n\) must be chosen in a finite domain, check the integers near the continuous optimal solution along with the valid endpoints. For discrete sequences, the finite difference:

\[
\Delta f(n)=f(n+1)-f(n)
\]

is a direct tool to check increase or decrease between consecutive indices.

## 18. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Concluding a function is increasing from only a few sample values | Must prove over the entire interval, usually via the sign of the derivative or the definition. |
| Thinking \(f'(c)=0\) is always an extremum | A stationary point can be an inflection point or not an extremum. |
| Ignoring points where the derivative does not exist | If the function is defined there, the point can still be a critical point or an extremum. |
| Confusing local extrema with global extrema | Must compare over the entire domain; on a closed interval, endpoints must also be checked. |
| Using the second derivative test when \(f''(c)=0\) and drawing a conclusion | This case is inconclusive; use the first derivative sign test or another method. |
| Claiming \(f''(c)=0\) proves an inflection point | Must confirm that concavity changes sign across the point. |
| Confusing the sign of \(f'\) with the sign of \(f''\) | \(f'\) determines increasing/decreasing; \(f''\) determines concavity. |
| Forgetting the domain when building a sign table | Split intervals at both points excluded from the domain and relevant critical points. |
| Assuming a function on an open interval always attains global extrema | The function may only approach a bound without attaining it. |
| Ignoring endpoints when optimizing on a closed interval | A global extremum can be attained at an endpoint. |
| Using the real-valued optimal solution directly for an integer variable | Must check neighboring feasible integer values and boundaries. |
| Treating a sketched graph as proof | A graph supports intuition; conclusions must rely on definitions, derivatives, and limits. |

## 19. Self-check

**Question 1.** If \(f'(x)>0\) on an interval, what property does the function have?

**Hint:** The function is strictly increasing on that interval.

**Question 2.** What is a critical point?

**Hint:** A point in the domain where the derivative is 0 or does not exist.

**Question 3.** What does Fermat's theorem say about a local extremum at a differentiable interior point of the domain?

**Hint:** The derivative at that point must equal 0.

**Question 4.** What does a derivative sign change from negative to positive indicate?

**Hint:** A local minimum.

**Question 5.** If \(f'(c)=0\) and \(f''(c)<0\), what is the conclusion when the second derivative test applies?

**Hint:** \(c\) is a local maximum point.

**Question 6.** Why is \(f''(c)=0\) not sufficient to conclude that \(c\) is an inflection point?

**Hint:** One must check whether concavity changes sign across \(c\).

**Question 7.** When finding global extrema on a closed interval, which points need to be checked?

**Hint:** Interior critical points and the two endpoints of the interval.

**Question 8.** When a cost model is continuous but the actual parameter must be an integer, why can we not immediately pick the real-valued optimal solution?

**Hint:** The real solution may not be valid in the integer domain; one must check neighboring integers and feasible endpoints.

**Question 9.** What do the first and second derivatives respectively indicate?

**Hint:** The first derivative gives the direction of variation; the second derivative gives concavity and the change in slope.

## 20. Connection to upcoming topics

Derivatives turn the question “how does a function change?” into analyzing signs and solving equations. From there we determine monotonic intervals, find extrema, analyze concavity, and detect inflection points. Combined with the domain, limits, asymptotes, and endpoints, we can describe the overall shape of a graph.

In computer science, these tools support cost optimization, performance analysis, parameter selection, loss function analysis, and sensitivity evaluation. When solving a problem, determine the domain first, construct the derivative sign table, distinguish local from global extrema, and verify every conclusion against the appropriate assumptions.
