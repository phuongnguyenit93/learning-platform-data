# Fundamental theorem of calculus

In the **Computer Science Mathematical Foundations** module, single-variable calculus provides the language to describe rates of change and accumulated quantities. The derivative measures the instantaneous rate of change; the definite integral measures the total accumulated quantity over an interval. The **Fundamental Theorem of Calculus** connects these two operations: the derivative of the accumulation function returns the integrand, while the definite integral can be computed as the difference of the values of an antiderivative at the two endpoints. Thanks to this theorem, we can turn a limit of Riemann sums into finding an antiderivative, while also using integrals to recover total change from rates.

## 1. Two operations: derivatives and integrals

Let a function `f` describe a quantity changing with respect to the variable `x`.

The **derivative** at `x` describes the instantaneous rate of change of `f`:

```text
f'(x) = lim(h→0) [f(x+h)-f(x)]/h
```

When the limit exists, `f'(x)` is the slope of the tangent line to the graph and indicates how fast or slow `f` changes at that point.

The **definite integral** of `f` on `[a,b]` describes the signed accumulated quantity:

```text
∫_a^b f(x) dx
```

If `f(x)≥0`, the integral can be interpreted as the area of the region lying under the graph `y=f(x)` and above the x-axis. If `f` takes negative values as well, the integral is the signed area: the part above the x-axis contributes positively, and the part below contributes negatively.

Derivatives and integrals at first glance answer two different questions, but the Fundamental Theorem of Calculus shows that they are closely connected.

## 2. Definite integrals and Riemann sums

Partition the interval `[a,b]` into small subintervals. With the partition:

```text
a = x₀ < x₁ < ... < xₙ = b
```

Choose a sample point `ξᵢ∈[xᵢ₋₁,xᵢ]` in each subinterval and set `Δxᵢ=xᵢ−xᵢ₋₁`. The Riemann sum is:

```text
Σᵢ₌₁ⁿ f(ξᵢ) Δxᵢ
```

If the limit of these sums exists as the length of the largest subinterval approaches `0`, that limit is the Riemann integral:

```text
∫_a^b f(x) dx = lim(||P||→0) Σᵢ f(ξᵢ) Δxᵢ
```

Here `||P||=max Δxᵢ` is the mesh of the partition. Every continuous function on a closed interval `[a,b]` is Riemann integrable.

Geometric idea: each term `f(ξᵢ)Δxᵢ` approximates the signed area of a small rectangle. Adding the rectangles and making them thinner and thinner approaches the integral.

## 3. Accumulation function

Let `f` be continuous on an interval containing `a` and `x`. Define the accumulation function:

```text
A(x) = ∫_a^x f(t) dt
```

The variable `t` is a dummy integration variable; `x` is the varying endpoint. When `x` increases, we add the amount of `f(t)` over the new segment; when `x` decreases, the integral reverses direction and carries a negative sign.

We have:

```text
A(a) = ∫_a^a f(t)dt = 0
A(x) - A(c) = ∫_c^x f(t)dt
```

If `f` is positive, `A(x)` increases with `x`. If `f` is negative, `A(x)` decreases. If `f` changes sign, the direction of change of `A` also changes according to the sign of `f`.

The accumulation function is the natural bridge between Riemann sums and derivatives: it records the total amount of `f` accumulated from the reference point `a` up to position `x`.

## 4. Fundamental Theorem of Calculus — Part I

**Statement.** If `f` is continuous on an interval containing `a` and `x`, and:

```text
A(x) = ∫_a^x f(t) dt
```

then `A` is differentiable and:

```text
A'(x) = f(x)
```

In other words, the derivative of the accumulation function equals the integrand itself at the endpoint.

This is **Part I** of the Fundamental Theorem. It states that integration produces an antiderivative of `f`.

### 4.1. Intuition from a very small interval

Consider the accumulated quantity when the endpoint changes from `x` to `x+h`:

```text
A(x+h)-A(x) = ∫_x^{x+h} f(t)dt
```

Dividing by `h`:

```text
[A(x+h)-A(x)]/h = (1/h) ∫_x^{x+h} f(t)dt
```

When `h` is very small, `f(t)` on the interval from `x` to `x+h` is close to `f(x)`. The average of `f` over that small interval therefore approaches `f(x)`. Taking the limit `h→0` gives `A'(x)=f(x)`.

### 4.2. Proof using the definition of the derivative

We have:

```text
A'(x) = lim(h→0) [A(x+h)-A(x)]/h
      = lim(h→0) (1/h)∫_x^{x+h} f(t)dt
```

For `h>0`, since `f` is continuous, the Mean Value Theorem for Integrals guarantees the existence of `c_h` lying between `x` and `x+h` such that:

```text
(1/h)∫_x^{x+h} f(t)dt = f(c_h)
```

As `h→0`, the point `c_h→x`. Continuity of `f` gives `f(c_h)→f(x)`. A similar argument applies when `h<0`. Therefore:

```text
A'(x)=f(x)
```

Continuity is a simple sufficient hypothesis to guarantee the conclusion. In more general theorems, weaker integrability conditions and continuity at the point under consideration can be used.

## 5. Examples applying Part I

Consider:

```text
A(x) = ∫_2^x (3t² - 4t + 1) dt
```

Since `f(t)=3t²−4t+1` is continuous, by Part I:

```text
A'(x) = 3x² - 4x + 1
```

We do not need to compute the integral first and then differentiate. The theorem gives the result directly by replacing the integration variable `t` with the endpoint `x` in the integrand.

Another example:

```text
B(x) = ∫_0^x cos(t²) dt
B'(x) = cos(x²)
```

Even though an antiderivative of `cos(t²)` has no familiar elementary expression, the derivative of the accumulation function is still determined simply thanks to Part I.

## 6. Fundamental Theorem of Calculus — Part II

**Statement.** If `f` is continuous on `[a,b]` and `F` is an antiderivative of `f` on that interval, meaning:

```text
F'(x)=f(x)
```

then:

```text
∫_a^b f(x) dx = F(b)-F(a)
```

We often write compactly:

```text
∫_a^b f(x) dx = [F(x)]_a^b
                         = F(b)-F(a)
```

This is **Part II** of the Fundamental Theorem. It turns the calculation of a definite integral into finding an antiderivative and taking the difference at the two endpoints.

Order is very important: the value at the upper endpoint `b` minus the value at the lower endpoint `a`.

### 6.1. Why does the difference of an antiderivative give the integral?

Define the accumulation function:

```text
A(x)=∫_a^x f(t)dt
```

By Part I, `A'(x)=f(x)`. On the other hand, by hypothesis `F'(x)=f(x)`. Therefore:

```text
(F(x)-A(x))' = F'(x)-A'(x) = 0
```

A function whose derivative equals `0` on an interval is constant. Since `A(a)=0`, we have:

```text
F(a)-A(a)=F(a)
```

so `F(x)-A(x)=F(a)`, or:

```text
A(x)=F(x)-F(a)
```

Substituting `x=b`:

```text
∫_a^b f(t)dt = A(b) = F(b)-F(a)
```

That is the proof of Part II based on Part I and the property of a function with derivative `0`.

## 7. Examples of evaluating definite integrals using antiderivatives

Consider:

```text
∫_0^2 (3x² - 4x + 1) dx
```

An antiderivative is:

```text
F(x)=x³-2x²+x
```

Applying Part II:

```text
∫_0^2 (3x² - 4x + 1)dx
= F(2)-F(0)
= (8-8+2)-0
= 2
```

The result `2` is the signed area. The function may be negative on part of the interval, so the integral value does not necessarily equal the total geometric area between the graph and the x-axis.

### 7.1. Example with an exponential function

```text
∫_0^1 e^(2x) dx
```

An antiderivative is `F(x)=e^(2x)/2`. Therefore:

```text
∫_0^1 e^(2x) dx
= [e^(2x)/2]_0^1
= (e²-1)/2
```

### 7.2. Example with a trigonometric function

```text
∫_0^(π/2) cos(x) dx
= [sin(x)]_0^(π/2)
= 1-0
= 1
```

## 8. Antiderivatives are not unique, but the difference is constant

If `F'(x)=f(x)`, then for any constant `C`, the function `F(x)+C` is also an antiderivative of `f`:

```text
(F(x)+C)'=f(x)
```

However, when taking the difference at the two endpoints, the constant cancels out:

```text
(F(b)+C)-(F(a)+C)=F(b)-F(a)
```

Therefore, Part II does not depend on which antiderivative is chosen. We do not need to add a constant of integration when evaluating definite integrals, provided the same antiderivative is used at both endpoints.

## 9. Integrals with variable limits and the chain rule

Part I handles an accumulation function whose upper limit is `x`. If the upper limit is a function `g(x)`, we need to combine the theorem with the chain rule.

Set:

```text
G(x)=∫_a^{g(x)} f(t)dt
```

If `f` is continuous and `g` is differentiable, then:

```text
G'(x)=f(g(x))g'(x)
```

We evaluate the integrand at the upper limit, then multiply by the derivative of the upper limit.

### 9.1. Example where the upper limit is x²

```text
G(x)=∫_1^{x²} cos(t)dt
```

By the chain rule:

```text
G'(x)=cos(x²)·2x
```

Do not omit the factor `2x`; it appears because the upper limit is `x²`, not `x`.

### 9.2. Both lower and upper limits vary

If:

```text
H(x)=∫_{u(x)}^{v(x)} f(t)dt
```

with `f` continuous and `u,v` differentiable, then:

```text
H'(x)=f(v(x))v'(x)-f(u(x))u'(x)
```

The upper limit contributes with a positive sign; the lower limit contributes with a negative sign because increasing the lower limit shortens the accumulation interval.

Example:

```text
H(x)=∫_x^{x²} e^(t²)dt
H'(x)=e^(x⁴)·2x - e^(x²)·1
```

## 10. Oriented integrals and reversing the limits

The definite integral satisfies:

```text
∫_a^a f(x)dx = 0
∫_a^b f(x)dx = -∫_b^a f(x)dx
```

If `a<c<b`, additivity gives:

```text
∫_a^b f(x)dx = ∫_a^c f(x)dx + ∫_c^b f(x)dx
```

This is an oriented integral. If the order of the two limits is swapped, the sign of the integral changes. This matches the accumulation function: `A(x)=∫_a^x f(t)dt` is negative when `x<a` and `f` is positive on the corresponding interval.

## 11. Signed area and geometric area

The integral:

```text
∫_a^b f(x)dx
```

is the signed area between the graph and the x-axis. If the goal is the total geometric area, the absolute value must be used:

```text
Area = ∫_a^b |f(x)| dx
```

If `f` changes sign at points `c₁,...,cₖ`, we split the interval at those points and negate the parts lying below the x-axis.

For example, `f(x)=x−1` on `[0,2]`:

```text
∫_0^2 (x-1)dx = [x²/2-x]_0^2 = 0
```

The integral equals `0` because the negative area on `[0,1]` cancels the positive area on `[1,2]`. However, the geometric area is:

```text
∫_0^2 |x-1|dx = 1/2 + 1/2 = 1
```

## 12. Application: total change from rate

Suppose `s(t)` is the position of an object and `v(t)=s'(t)` is its velocity. By Part II:

```text
∫_a^b v(t)dt = s(b)-s(a)
```

Integrating velocity gives the **displacement**, i.e., final position minus initial position. It does not necessarily equal the distance traveled, because velocity can be negative when the object moves in the opposite direction.

Distance is computed by:

```text
Distance = ∫_a^b |v(t)|dt
```

For example, `v(t)=3t²−6t` on `[0,3]`. An antiderivative is `F(t)=t³−3t²`. Displacement:

```text
∫_0^3 (3t²-6t)dt
= F(3)-F(0)
= 0
```

The object returns to its initial position. However, `v(t)<0` on `(0,2)` and `v(t)>0` on `(2,3)`. The distance is:

```text
Distance = -∫_0^2 v(t)dt + ∫_2^3 v(t)dt
         = -[F(2)-F(0)] + [F(3)-F(2)]
         = -(-4) + 4
         = 8
```

## 13. Application: processing rate and total work

Suppose `r(t)` is the task processing rate, measured in tasks per second. The total number of tasks processed from time `a` to `b` is:

```text
N(b)-N(a)=∫_a^b r(t)dt
```

If the rate is constant `r(t)=r₀`, we obtain:

```text
Total = r₀(b-a)
```

If the rate varies with system load, the integral accumulates all contributions over time. The derivative of the total accumulated work `N(t)` is the instantaneous rate `r(t)`, under the conditions where the theorem applies.

Units also help verify the model: `(tasks/second) × seconds = tasks`.

## 14. Application: cumulative probability from density

If a continuous random variable has probability density `f(x)`, the probability of lying in the interval `[a,b]` is:

```text
P(a≤X≤b)=∫_a^b f(x)dx
```

The cumulative distribution function is:

```text
F(x)=P(X≤x)=∫_{-∞}^x f(t)dt
```

If the density `f` is continuous at `x`, Part I gives:

```text
F'(x)=f(x)
```

Therefore, the density is the rate of increase of the cumulative probability. This is a direct application of the relationship between derivatives and integrals.

## 15. Improper integrals: convergence must be checked

Part II in its basic form applies to integrals on a finite interval with a continuous function. If a limit is infinite or the function is unbounded at a point, we have an **improper integral** and must define it using a limit.

Example:

```text
∫_1^∞ 1/x² dx
= lim_(b→∞) ∫_1^b 1/x² dx
= lim_(b→∞) [-1/x]_1^b
= 1
```

The integral converges because the limit is finite. For `∫_1^∞ 1/x dx`, we get:

```text
lim_(b→∞) [ln(b)-ln(1)] = ∞
```

so the integral diverges. One must not directly substitute `∞` into the antiderivative formula as if it were a real number; one must write the limit and check whether the limit is finite.

## 16. Conditions and limitations of the theorem

In the basic version:

- Part I: if `f` is continuous on the interval under consideration, the accumulation function `A(x)=∫_a^x f(t)dt` is differentiable and `A'(x)=f(x)`.
- Part II: if `f` is continuous on `[a,b]` and `F'=f`, then `∫_a^b f=F(b)-F(a)`.

Continuity is an easy-to-check sufficient condition, not the weakest possible condition. There exist discontinuous functions that are still integrable and to which a generalized form of the theorem can apply; however, at a point of discontinuity, the derivative of the accumulation function may not equal the function's value at that point.

If `f` is only Riemann integrable, the accumulation function is still continuous; its derivative equals `f(x)` at points where `f` is continuous. Stronger statements belong to advanced real analysis.

## 17. How to solve problems using the Fundamental Theorem

1. Determine whether the problem asks for the derivative of an accumulation function or the value of a definite integral.
2. If encountering `A(x)=∫_a^x f(t)dt`, use Part I: `A'(x)=f(x)` when the appropriate conditions hold.
3. If the upper limit is `g(x)`, multiply by `g'(x)` according to the chain rule.
4. If both limits depend on `x`, use `f(v(x))v'(x)-f(u(x))u'(x)`.
5. If you need to evaluate `∫_a^b f(x)dx`, find an antiderivative `F` and compute `F(b)-F(a)`.
6. Check the signs and the order of the limits.
7. Distinguish between signed area and geometric area.
8. For improper integrals, convert to a limit before using the antiderivative formula.
9. Check units and interpret the result in terms of the problem's quantities.

## 18. Common mistakes

1. **Reversing the order of endpoints:** the formula is `F(b)-F(a)`, not `F(a)-F(b)`.
2. **Forgetting the dummy integration variable:** in `∫_a^x f(t)dt`, the variable `t` runs inside the integral; `x` is the varying limit.
3. **Forgetting the chain rule:** the derivative of `∫_a^{g(x)}f(t)dt` is `f(g(x))g'(x)`.
4. **Wrong sign on the lower limit:** a varying lower limit contributes `-f(u(x))u'(x)`.
5. **Confusing the integral with geometric area:** the integral is signed; geometric area requires integrating `|f|`.
6. **Assuming antiderivatives are unique:** all antiderivatives on a connected interval differ only by a constant.
7. **Adding a constant C to the result of a definite integral:** the constant cancels out when taking the difference at the two endpoints.
8. **Using the theorem without checking conditions:** the basic version assumes the function is continuous on the corresponding open or closed interval.
9. **Substituting infinity like a real number:** improper integrals must be handled using limits.
10. **Confusing displacement with distance:** displacement integrates signed velocity; distance integrates the absolute value of velocity.
11. **Confusing the derivative of the accumulation function with an antiderivative:** Part I states that the derivative of `∫_a^x f` is `f(x)`.
12. **Ignoring units:** integrating a rate with respect to time gives the accumulated quantity, no longer in rate units.

## 19. Self-check

1. What does Part I of the Fundamental Theorem state? Answer: if `f` is continuous and `A(x)=∫_a^x f(t)dt`, then `A'(x)=f(x)`.
2. How does Part II allow evaluating a definite integral? `∫_a^b f(x)dx=F(b)-F(a)` with `F'=f`.
3. Why is the variable `t` in `∫_a^x f(t)dt` called a dummy variable? Because it is merely the running variable inside the integral; the result depends on the limit `x`.
4. If `A(x)=∫_3^x (t²+1)dt`, what is `A'(x)`? `x²+1`.
5. If `G(x)=∫_0^{x²} sin(t)dt`, what is `G'(x)`? `2x sin(x²)`.
6. If `H(x)=∫_x^{2x} f(t)dt`, what is `H'(x)` when `f` is continuous? `2f(2x)-f(x)`.
7. What is an antiderivative of `2x`? `x²+C`.
8. What is `∫_1^3 2x dx`? `[x²]_1^3=9-1=8`.
9. What is the signed integral of `x−1` on `[0,2]`? `0`.
10. What is the geometric area between `y=x−1` and the x-axis on `[0,2]`? `1`.
11. What quantity does the integral of velocity give? Displacement.
12. To compute distance from velocity, which function must be integrated? `|v(t)|`.
13. When must limits be used for improper integrals? When a limit of integration is infinite or the function is unbounded at a point of integration.
14. Why can any antiderivative be chosen in Part II? Because two antiderivatives differ only by a constant and the constant cancels out in the difference.

The Fundamental Theorem of Calculus connects two core operations: the derivative of the accumulated quantity returns the instantaneous rate, while the definite integral equals the difference of an antiderivative at the two endpoints. When applying it, identify the variables and limits accurately, use the chain rule if the limits vary, keep the correct signs, and check continuity or convergence conditions. Thereby, an accumulated sum represented by an integral can be computed and interpreted using differentiation tools.
