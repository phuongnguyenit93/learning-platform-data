# Derivatives and local rates of change

In the **Single-Variable Calculus** chapter, this lesson presents the derivative as the limit of the average rate of change as the interval of change approaches 0. The derivative of a function at a point describes the instantaneous rate of change of the output when the input changes by a very small amount; geometrically, it is the slope of the tangent line to the graph at that point. This concept allows us to measure speed, describe sensitivity, approximate functions by straight lines near a point, and build optimization algorithms.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Derivatives play a role in optimizing machine learning models, analyzing system sensitivity, simulating motion, signal processing, and studying the growth rates of continuous quantities.

After this lesson, learners can:

- Distinguish between average rate of change and instantaneous rate of change.
- Define the derivative as the limit of the difference quotient.
- Interpret the derivative geometrically, algebraically, and in terms of units of measurement.
- Compute the derivative at a point from the definition in basic examples.
- Recognize left-hand derivatives, right-hand derivatives, and conditions for differentiability.
- Explain the relationship between differentiability and continuity.
- Use basic differentiation rules to compute rates of change.
- Write the tangent line equation and linear approximation near a point.
- Apply derivatives to describe speed and sensitivity in practical problems.
- Identify non-differentiable points and the limitations of local approximation.

## 1. Average rate of change

Given a function `y=f(x)` and two input values `a` and `b`, with `a≠b`. The average rate of change of the function on the interval from `a` to `b` is:

\[
\boxed{\frac{f(b)-f(a)}{b-a}.}
\]

This is the ratio between the change in output and the change in input. On the graph, this value is the slope of the line passing through the two points:

\[
(a,f(a)),\qquad (b,f(b)).
\]

That line is called a **secant line**.

### Example: position and average speed

An object moves according to position:

\[
s(t)=t^2
\]

with `s` measured in meters and `t` measured in seconds. In the interval from `t=2` to `t=5`, the average rate of change of position is:

\[
\frac{s(5)-s(2)}{5-2}
=\frac{25-4}{3}=7\text{ m/s}.
\]

The figure 7 m/s describes the average rate of change over the entire three-second interval. It does not yet tell the exact speed at each moment inside the interval.

## 2. From average speed to instantaneous speed

To measure the speed at the exact instant `a`, we consider a very small interval from `a` to `a+h`. The average rate of change over that interval is:

\[
\frac{f(a+h)-f(a)}{h},\qquad h\ne0.
\]

As `h` approaches 0, the second point on the graph approaches the first point. If the limit exists and is finite, we define the **derivative** of `f` at `a` by:

\[
\boxed{f'(a)=\lim_{h\to0}\frac{f(a+h)-f(a)}{h}.}
\]

The derivative is the instantaneous rate of change of the function at that point. It tells approximately how many units the output changes when the input changes by one unit, within a region very close to the point under consideration.

If the limit does not exist or is not finite, the finite derivative at that point does not exist.

## 3. Difference quotient and meaning of the limit

The expression:

\[
\frac{f(a+h)-f(a)}h
\]

is called the **difference quotient**. The numerator is the change in the function, and the denominator is the change in the independent variable.

One must not substitute `h=0` directly into the difference quotient because the denominator is 0. We must compute the limit as `h` approaches 0 through nonzero values.

Crucially, the limit must yield the same value when `h` approaches 0 from the positive side and from the negative side:

\[
\lim_{h\to0^+}\frac{f(a+h)-f(a)}h
=
\lim_{h\to0^-}\frac{f(a+h)-f(a)}h.
\]

If the two one-sided limits differ, the two-sided derivative does not exist.

## 4. Examples of computing derivatives from the definition

Consider:

\[
f(x)=x^2.
\]

We compute the derivative at an arbitrary point `a`:

\[
\begin{aligned}
f'(a)
&=\lim_{h\to0}\frac{(a+h)^2-a^2}{h}\\
&=\lim_{h\to0}\frac{a^2+2ah+h^2-a^2}{h}\\
&=\lim_{h\to0}(2a+h)\\
&=2a.
\end{aligned}
\]

Thus:

\[
\boxed{f'(a)=2a.}
\]

Since `a` is an arbitrary point, the derivative function is:

\[
\boxed{f'(x)=2x.}
\]

At `x=3`, the instantaneous rate of change equals `f'(3)=6`. If `x` is measured in seconds and `f(x)` is measured in meters, the unit of the derivative is meters per second.

### Example: linear function

Given:

\[
f(x)=mx+c.
\]

By definition:

\[
\begin{aligned}
f'(a)
&=\lim_{h\to0}\frac{m(a+h)+c-(ma+c)}h\\
&=\lim_{h\to0}\frac{mh}{h}=m.
\end{aligned}
\]

Hence:

\[
\boxed{(mx+c)'=m.}
\]

The constant slope of the line is the derivative at every point.

## 5. Alternative limit form of the derivative

Setting `x=a+h`, as `h→0` we have `x→a`. The definition of the derivative can also be written as:

\[
\boxed{f'(a)=\lim_{x\to a}\frac{f(x)-f(a)}{x-a}.}
\]

The two formulas are equivalent:

- The `h` form is often convenient when expanding `f(a+h)`.
- The `x` form is often convenient when examining the difference quotient directly around `a`.

Common notations:

\[
f'(a),\quad
\left.\frac{dy}{dx}\right|_{x=a},\quad
\left.\frac{d}{dx}f(x)\right|_{x=a}.
\]

When viewing the derivative as a new function, we write `f'(x)` or `dy/dx`.

## 6. Geometric meaning: slope of the tangent line

The derivative `f'(a)` is the slope of the **tangent line** to the graph `y=f(x)` at the point `(a,f(a))`, when the finite derivative exists.

The secant line through `(a,f(a))` and `(a+h,f(a+h))` has slope:

\[
m_h=\frac{f(a+h)-f(a)}h.
\]

As `h→0`, if `m_h→f'(a)`, the secant line approaches the tangent line.

The equation of the tangent line at `x=a` is:

\[
\boxed{y-f(a)=f'(a)(x-a).}
\]

### Example

With `f(x)=x²`, at `a=2`:

\[
f(2)=4,\qquad f'(2)=4.
\]

The tangent line has equation:

\[
y-4=4(x-2)
\]

or:

\[
\boxed{y=4x-4.}
\]

This line describes the direction of change of the graph right near the point `(2,4)`.

## 7. Physical meaning and units of measurement

If `s(t)` represents position over time, the derivative:

\[
v(t)=s'(t)
\]

is instantaneous velocity. The derivative of velocity:

\[
a(t)=v'(t)=s''(t)
\]

is instantaneous acceleration.

The unit of the derivative is determined by:

\[
\frac{\text{unit of the output}}{\text{unit of the input}}.
\]

Examples:

| Function | Derivative represents | Unit |
|---|---|---|
| Distance with respect to time | Velocity | m/s |
| Storage size with respect to time | Storage growth rate | GB/second |
| Cost with respect to number of products | Marginal cost | VND/product |
| Temperature with respect to time | Rate of temperature change | °C/minute |
| Error rate with respect to system load | Sensitivity of error rate to load | rate unit/load unit |

The derivative can be negative: this means the output decreases locally as the input increases. A derivative equal to 0 indicates that the linear approximation at the point has horizontal slope, but is not enough to conclude whether that point is a maximum or minimum.

## 8. Left-hand and right-hand derivatives

The left-hand derivative at `a` is defined as:

\[
f'_-(a)=\lim_{h\to0^-}\frac{f(a+h)-f(a)}h.
\]

The right-hand derivative at `a`:

\[
f'_+(a)=\lim_{h\to0^+}\frac{f(a+h)-f(a)}h.
\]

The two-sided derivative exists when both one-sided derivatives exist, are finite, and are equal:

\[
\boxed{f'_-(a)=f'_+(a).}
\]

### Example: absolute value function

Consider:

\[
f(x)=|x|.
\]

At `a=0`:

\[
f'_-(0)=-1,\qquad f'_+(0)=1.
\]

The two values differ, so `f'(0)` does not exist. The graph has a sharp corner at the origin.

At every `x<0`, the derivative equals `−1`; at every `x>0`, the derivative equals `1`.

## 9. Differentiability and continuity

A function `f` is **differentiable** at `a` if the finite derivative `f'(a)` exists.

An important theorem:

\[
\boxed{\text{Differentiable at }a\Longrightarrow\text{continuous at }a.}
\]

### Explanation

If `f'(a)` exists, then:

\[
\frac{f(a+h)-f(a)}h
\]

approaches a finite number as `h→0`. We write:

\[
f(a+h)-f(a)
=h\cdot\frac{f(a+h)-f(a)}h.
\]

As `h→0`, the first factor approaches 0, and the second factor approaches `f'(a)`, so:

\[
\lim_{h\to0}[f(a+h)-f(a)]=0.
\]

Therefore:

\[
\lim_{h\to0}f(a+h)=f(a),
\]

which matches the definition of continuity.

The converse does not hold: a continuous function is not necessarily differentiable. For example, `f(x)=|x|` is continuous at 0 but not differentiable at 0.

## 10. Reasons a derivative fails to exist

A finite derivative may fail to exist at a point for several reasons:

### Point of discontinuity

If a function is not continuous at `a`, it cannot be differentiable there.

Example:

\[
f(x)=
\begin{cases}
0,&x<0,\\
1,&x\ge0.
\end{cases}
\]

The function is discontinuous at 0 and therefore has no derivative there.

### Sharp corner or cusp

The left-hand and right-hand derivatives may exist yet differ, such as `f(x)=|x|` at 0.

### Vertical tangent

The derivative may grow without bound in magnitude. Example:

\[
f(x)=\sqrt[3]{x}.
\]

For `x≠0`:

\[
f'(x)=\frac1{3x^{2/3}}.
\]

As `x→0`, the derivative approaches `+∞`; a finite derivative at 0 does not exist, even though the graph is continuous and has a vertical tangent.

### Excessive oscillation near the point

A function can be continuous while the difference quotient has no limit due to oscillation. Example:

\[
f(x)=
\begin{cases}
x^2\sin(1/x),&x\ne0,\\
0,&x=0
\end{cases}
\]

has a derivative at 0 because:

\[
\frac{f(h)-f(0)}h=h\sin(1/h)\to0.
\]

Conversely, if `x²` is replaced by `x` in the numerator, the difference quotient is `sin(1/h)`, which has no limit. This example shows that continuity is not sufficient to guarantee differentiability.

## 11. Basic differentiation rules

Once the definition is understood, we can use differentiation rules to compute derivatives without returning to limits for each function.

### Constant and power functions

\[
\frac{d}{dx}c=0,
\qquad
\frac{d}{dx}x^n=nx^{n-1}
\]

for positive integer exponent `n`; the power rule also extends to real exponents on domains where the function is defined and differentiable.

Examples:

\[
\frac{d}{dx}x^5=5x^4,\qquad
\frac{d}{dx}\sqrt{x}=\frac1{2\sqrt{x}}
\quad(x>0).
\]

### Constant multiple and sum

\[
\frac{d}{dx}[cf(x)]=cf'(x),
\]

\[
\frac{d}{dx}[f(x)+g(x)]=f'(x)+g'(x).
\]

Similarly:

\[
\frac{d}{dx}[f(x)-g(x)]=f'(x)-g'(x).
\]

### Product rule

\[
\boxed{(fg)'=f'g+fg'.}
\]

### Quotient rule

If `g(x)≠0`:

\[
\boxed{\left(\frac fg\right)'=\frac{f'g-fg'}{g^2}.}
\]

### Chain rule

If `y=f(u)` and `u=g(x)`, then:

\[
\boxed{\frac{dy}{dx}=\frac{dy}{du}\frac{du}{dx}=f'(g(x))g'(x).}
\]

The chain rule allows computing rates of change across multiple layers of transformation.

## 12. Examples applying the rules

Given:

\[
f(x)=3x^4-2x^2+5x-7.
\]

Differentiate term by term:

\[
\boxed{f'(x)=12x^3-4x+5.}
\]

At `x=1`:

\[
f'(1)=12-4+5=13.
\]

### Product rule example

Given:

\[
y=(x^2+1)(3x-2).
\]

Set `u=x²+1`, `v=3x−2`. Then `u'=2x`, `v'=3`:

\[
\begin{aligned}
y'
&=u'v+uv'\\
&=2x(3x-2)+3(x^2+1)\\
&=\boxed{9x^2-4x+3.}
\end{aligned}
\]

### Chain rule example

Given:

\[
y=(2x^3+1)^5.
\]

Set `u=2x³+1`, so `du/dx=6x²`. Then:

\[
\frac{dy}{du}=5u^4.
\]

Hence:

\[
\boxed{y'=5(2x^3+1)^4\cdot6x^2=30x^2(2x^3+1)^4.}
\]

## 13. Local linear approximation

If `f` is differentiable at `a`, when `x` is close to `a`, we can approximate:

\[
\boxed{f(x)\approx f(a)+f'(a)(x-a).}
\]

The line:

\[
L(x)=f(a)+f'(a)(x-a)
\]

is called the **linear approximation** or linearization at `a`.

A more precise way to write the error is:

\[
f(a+h)=f(a)+f'(a)h+o(h),\qquad h\to0,
\]

where `o(h)` is an error term whose ratio to `h` approaches 0. This expresses that the linear part accurately captures the first-order change when `h` is very small.

### Example

Estimate `√{4.1}` by linearizing `f(x)=√x` at `a=4`.

We have:

\[
f(4)=2,\qquad f'(x)=\frac1{2\sqrt{x}},\qquad f'(4)=\frac14.
\]

Therefore:

\[
\sqrt{4.1}\approx2+\frac14(0.1)=2.025.
\]

The true value is near `2.02485`, so the approximation is quite good because `4.1` is close to `4`.

## 14. Differentials and small changes

When `y=f(x)` is differentiable, the **differential** of `y` is denoted:

\[
dy=f'(x)\,dx.
\]

Here `dx` is a chosen small change in the input variable; `dy` is the predicted linear change in the output.

For an actual change `Δx`, we have:

\[
Δy=f(x+Δx)-f(x).
\]

When `Δx` is small:

\[
Δy\approx f'(x)Δx=dy.
\]

Differentials help quickly estimate the impact of input measurement errors on the output. It is a linear approximation; one must not assume `dy=Δy` exactly for finite changes.

## 15. Derivatives and sensitivity

The derivative measures the local sensitivity of the output with respect to the input. If `|f'(a)|` is large, a small change in the input around `a` can produce a larger change in magnitude in the output. If `f'(a)` is close to 0, the output changes slowly in that direction at the point under consideration.

For example, a system has processing time `T` depending on load `r`:

\[
T=f(r).
\]

The derivative:

\[
f'(r)
\]

measures the local change in processing time when the load increases by one unit. If `f'(r)` increases sharply as the load approaches the limit, the system becomes more sensitive to additional load.

Relative sensitivity is sometimes measured by elasticity:

\[
E(r)=\frac{r f'(r)}{f(r)}
\]

when `r` and `f(r)` are nonzero. This quantity approximates the percentage change in the output when the input changes by 1% locally.

## 16. Higher-order derivatives

If the derivative `f'` is also differentiable, we have the second-order derivative:

\[
f''(x)=\frac{d}{dx}f'(x).
\]

Similarly, the third-order and higher-order derivatives are denoted `f'''(x)`, `f⁽⁴⁾(x)`, ...

The second derivative describes the rate of change of the first derivative. In motion:

- `s'(t)` is velocity.
- `s''(t)` is acceleration.

In optimization, the sign of the second derivative helps describe local curvature:

- `f''(a)>0` typically indicates the graph curves upward near `a`.
- `f''(a)<0` typically indicates the graph curves downward near `a`.

To conclude an extremum using the second derivative, appropriate conditions are also required, such as `f'(a)=0` and `f''(a)` nonzero.

## 17. Derivatives of composite functions in multi-layer models

In computer science, a quantity is often computed through multiple functions. For example:

\[
x\longrightarrow u=g(x)\longrightarrow y=f(u).
\]

The overall rate of change is:

\[
\frac{dy}{dx}=f'(g(x))g'(x).
\]

For example, suppose data volume `D` depends on time `t` through the number of requests `r(t)`, while each request generates data volume `g(r)`:

\[
D(t)=g(r(t)).
\]

When the functions are differentiable:

\[
\frac{dD}{dt}=g'(r(t))r'(t).
\]

The growth rate of data volume equals the sensitivity of data volume to the number of requests multiplied by the growth rate of the number of requests over time.

## 18. Derivatives and numerical computation

In practice, a function may only be known through data or a program that evaluates it. Then we can approximate the derivative using finite differences.

### Forward difference

\[
f'(x)\approx\frac{f(x+h)-f(x)}h.
\]

For sufficiently smooth functions, the truncation error is typically of order `O(h)`.

### Backward difference

\[
f'(x)\approx\frac{f(x)-f(x-h)}h.
\]

This method also typically has truncation error of order `O(h)`.

### Central difference

\[
\boxed{f'(x)\approx\frac{f(x+h)-f(x-h)}{2h}.}
\]

For sufficiently differentiable and smooth functions, the truncation error is typically of order `O(h²)`, so the central difference is usually more accurate than the two one-sided formulas when conditions are suitable.

However, choosing `h` too large makes the local approximation poor; choosing `h` too small can cause numerical cancellation and amplify rounding error. In floating-point computation, there is no benefit to decreasing `h` indefinitely.

## 19. Applications in computer science

### Optimizing machine learning models

A loss function `L(θ)` depends on parameter `θ`. The derivative:

\[
\frac{dL}{d\theta}
\]

indicates the direction and local magnitude of change of the loss when the parameter changes. Gradient-based optimization algorithms use this information to update parameters in order to reduce the objective function.

### Performance analysis

If running time `T(n)` is modeled as a continuous function of input size `n`, the derivative `T'(n)` describes the local increase in running time as size increases. This is a complementary perspective to asymptotic analysis; Big-O complexity still describes growth rate for large `n`, whereas the derivative describes sensitivity over a specific region.

### Graphics and simulation

The derivative of trajectory with respect to time gives velocity, and the second derivative gives acceleration. These quantities are used in animation, game physics, and simulation.

### Signal processing

The derivative describes the rate of change of a signal. Rapid variations can show up through the magnitude of the derivative, but differentiation also amplifies high-frequency noise, so filtering and numerical stability must be considered.

## 20. Common mistakes

| Mistake | Why is it wrong or incomplete? | How to fix |
|---|---|---|
| Substituting `h=0` directly into the difference quotient | The denominator becomes 0 | Compute the limit as `h` approaches 0 |
| Confusing average rate with instantaneous rate | One quantity is measured over an interval, the other is a limit at a point | Explicitly state the interval or point under consideration |
| Checking only the limit from the right | A two-sided derivative requires both one-sided limits to be equal | Check both left and right |
| Assuming continuity implies differentiability | The absolute value function is continuous yet has a sharp corner | Check the difference quotient or one-sided derivatives |
| Assuming `f'(a)=0` is definitely an extremum | It could be a horizontal inflection point or non-extremum stationary point | Check the sign of the derivative or additional conditions |
| Forgetting the unit of the derivative | The derivative is the ratio of output to input | Write the unit by dividing the units |
| Confusing the product rule with the product of derivatives | `(fg)'` does not equal `f'g'` | Use `(fg)'=f'g+fg'` |
| Dropping the inner factor in the chain rule | Misses the rate of change of the inner function | Multiply the outer derivative by the inner derivative |
| Using linear approximation too far from the expansion point | The derivative only describes local behavior | Check the distance and error |
| Making the finite-difference step too small | Rounding error can dominate | Choose an appropriate step and check stability |

## 21. Procedure for computing and interpreting derivatives

When encountering a rate-of-change problem, follow these steps:

1. **Identify variables:** clearly state the input, output, and domain under consideration.
2. **Identify the question:** is the average rate over an interval or the instantaneous rate at a point needed?
3. **If using the definition:** write the difference quotient and take the limit; do not directly set the step change to 0.
4. **Check differentiability:** see whether the function is continuous, or has a sharp corner, discontinuity, or vertical tangent at the point.
5. **Compute the derivative:** use the definition or appropriate differentiation rules.
6. **Evaluate at the point:** compute `f'(a)` at the specific input value.
7. **Check units:** divide the output unit by the input unit.
8. **Interpret sign and magnitude:** the sign indicates the direction of change; the magnitude indicates local sensitivity.
9. **If a tangent line is needed:** use `y−f(a)=f'(a)(x−a)`.
10. **If an approximation is needed:** use `f(a+h)≈f(a)+f'(a)h` and assess how small `h` is.

Before concluding, ask yourself:

- Is the derivative being computed at a point in the domain of definition?
- Do the two-sided limits exist and equal each other?
- Are average change and instantaneous change being confused?
- Are the unit and sign of the result reasonable for the context?
- Is the linear approximation being used close enough to the expansion point?

## 22. Key takeaways

- The average rate of change on `[a,b]` is `(f(b)−f(a))/(b−a)`.
- The derivative at `a` is the limit `f'(a)=lim_{h→0}(f(a+h)−f(a))/h`, if the finite limit exists.
- The derivative is the slope of the tangent line and the instantaneous rate of change.
- Left-hand and right-hand derivatives must exist, be finite, and be equal for the two-sided derivative to exist.
- Differentiability at a point implies continuity at that point; continuity does not imply differentiability.
- Sum, product, quotient, and chain rules help compute derivatives of composite functions.
- The tangent line at `a` has equation `y−f(a)=f'(a)(x−a)`.
- The linear approximation `f(a+h)≈f(a)+f'(a)h` is valid when `h` is sufficiently small.
- The unit of the derivative is the output unit divided by the input unit.
- Finite differences provide numerical approximations; too large a step causes truncation error, while too small a step can cause rounding error.
