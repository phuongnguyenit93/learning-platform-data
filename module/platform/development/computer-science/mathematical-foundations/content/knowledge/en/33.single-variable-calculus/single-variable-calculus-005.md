# Differentiation rules and the chain rule

The derivative describes the instantaneous rate of change of a function with respect to its input variable. When building a model, optimizing an objective function, or analyzing program sensitivity, we often need to compute the derivatives of expressions constructed from multiple simpler functions. Differentiation rules allow computing such expressions systematically without returning to the limit definition at every step.

Important rules include the constant, power, sum, product, and quotient rules. The **chain rule** is especially important when one function is placed inside another function: we take the derivative of the outer function and multiply by the derivative of the inner function. Mastering the order of applying these rules helps avoid algebraic errors and is the foundation for multivariable calculus, optimization, and backpropagation in machine learning.

## 1. Review of the meaning of the derivative

Given a function \(y=f(x)\). The derivative of \(f\) at \(x\), if the limit exists, is defined as:

\[
\boxed{
f'(x)=\lim_{h\to0}\frac{f(x+h)-f(x)}{h}
}.
\]

The ratio inside the limit is the average rate of change over the interval from \(x\) to \(x+h\). As \(h\) approaches 0, it describes the instantaneous rate of change.

The derivative \(f'(x)\) has two familiar interpretations:

- **Geometric:** the slope of the tangent line to the graph \(y=f(x)\) at the point with abscissa \(x\), when the derivative exists.
- **Applied:** the instantaneous rate of change of the quantity \(f(x)\) with respect to the variable \(x\).

For example, if \(s(t)\) is the position of an object over time, \(s'(t)\) is the instantaneous velocity. If \(C(q)\) is the cost to produce \(q\) units, \(C'(q)\) describes the marginal cost under a continuous model.

Derivative notation can include:

\[
f'(x),\qquad \frac{dy}{dx},\qquad Df(x).
\]

They represent the same idea in different notational contexts. For the second derivative, we write \(f''(x)\) or \(\frac{d^2y}{dx^2}\).

## 2. Derivative rules for constants and the identity function

If \(c\) is a constant, the function \(f(x)=c\) does not change when x changes. Therefore:

\[
\boxed{\frac{d}{dx}c=0}.
\]

The identity function \(f(x)=x\) has a rate of change equal to 1:

\[
\boxed{\frac{d}{dx}x=1}.
\]

Examples:

\[
\frac{d}{dx}(7)=0,\qquad
\frac{d}{dx}x=1.
\]

These are the two basic rules used in almost all derivative computations.

## 3. Power rule

For a positive integer exponent \(n\):

\[
\boxed{\frac{d}{dx}x^n=nx^{n-1}}.
\]

This rule also applies to real exponents on the domain where the function \(x^n\) is defined and differentiable. For instance, for \(x>0\), the formula holds for every real number \(n\):

\[
\frac{d}{dx}x^n=nx^{n-1}.
\]

Examples:

\[
\frac{d}{dx}x^5=5x^4,
\]

\[
\frac{d}{dx}x^{-2}=-2x^{-3},
\]

and for \(x>0\):

\[
\frac{d}{dx}\sqrt{x}
=\frac{d}{dx}x^{1/2}
=\frac{1}{2\sqrt{x}}.
\]

When the exponent is not an integer, attention must be paid to the domain. For example, \(x^{1/2}\) is a real-valued function on \(x\geq0\), but the derivative by the above formula is finite only when \(x>0\).

### Example: Derivative of a polynomial

Given:

\[
f(x)=4x^5-3x^3+2x-8.
\]

Differentiate term by term:

\[
\begin{aligned}
f'(x)
&=4\cdot5x^4-3\cdot3x^2+2-0\\
&=\boxed{20x^4-9x^2+2}.
\end{aligned}
\]

## 4. Constant multiple rule and sum rule

If \(c\) is a constant and \(f\) is differentiable, we have:

\[
\boxed{\frac{d}{dx}[cf(x)]=cf'(x)}.
\]

The derivative of a sum or difference equals the sum or difference of the derivatives:

\[
\boxed{
\frac{d}{dx}[f(x)\pm g(x)]
=f'(x)\pm g'(x)
}.
\]

This rule extends to finite sums:

\[
\frac{d}{dx}\left(\sum_{i=1}^{n}f_i(x)\right)
=\sum_{i=1}^{n}f_i'(x).
\]

Example:

\[
\begin{aligned}
f(x)&=3x^4+5\sin x-2e^x,\\
f'(x)&=12x^3+5\cos x-2e^x.
\end{aligned}
\]

We differentiate each component, keep the constant coefficients unchanged, and add the results.

## 5. Derivatives of exponential and logarithmic functions

For the natural base exponential function:

\[
\boxed{\frac{d}{dx}e^x=e^x}.
\]

For base \(a>0\), \(a\neq1\):

\[
\boxed{\frac{d}{dx}a^x=a^x\ln a}.
\]

For the natural logarithm:

\[
\boxed{\frac{d}{dx}\ln x=\frac1x,\qquad x>0}.
\]

For the logarithm with base \(a>0\), \(a\neq1\):

\[
\boxed{\frac{d}{dx}\log_a x=\frac{1}{x\ln a},\qquad x>0}.
\]

Examples:

\[
\frac{d}{dx}(2^x)=2^x\ln2,
\qquad
\frac{d}{dx}\ln(3x)=\frac1x
\]

on the domain \(x>0\). The second formula can be verified using the chain rule: the derivative of \(\ln(3x)\) is \(\frac{1}{3x}\cdot3=\frac1x\).

## 6. Derivatives of basic trigonometric functions

The basic formulas, with angles measured in radians, are:

\[
\begin{aligned}
\frac{d}{dx}\sin x&=\cos x,\\
\frac{d}{dx}\cos x&=-\sin x,\\
\frac{d}{dx}\tan x&=\sec^2x,
\qquad \cos x\neq0.
\end{aligned}
\]

Where \(\sec x=1/\cos x\). For the inverse trigonometric functions:

\[
\begin{aligned}
\frac{d}{dx}\arcsin x
&=\frac{1}{\sqrt{1-x^2}},\quad -1<x<1,\\
\frac{d}{dx}\arccos x
&=-\frac{1}{\sqrt{1-x^2}},\quad -1<x<1,\\
\frac{d}{dx}\arctan x
&=\frac{1}{1+x^2},\quad x\in\mathbb{R}.
\end{aligned}
\]

If angles are measured in degrees instead of radians, the trigonometric derivative formulas must include an extra conversion factor of \(\pi/180\). In calculus, radians are the standard unit for using the formulas above.

## 7. Product rule

The derivative of the product of two differentiable functions is not the product of the two derivatives. The correct rule is:

\[
\boxed{
\frac{d}{dx}[f(x)g(x)]
=f'(x)g(x)+f(x)g'(x)
}.
\]

It can be remembered as: the derivative of the first function times the second function, plus the first function times the derivative of the second function.

### Example

Given:

\[
y=x^2\sin x.
\]

Let \(f(x)=x^2\), \(g(x)=\sin x\). Then \(f'(x)=2x\), \(g'(x)=\cos x\), so:

\[
\boxed{y'=2x\sin x+x^2\cos x}.
\]

If mistakenly written as \(2x\cos x\), one has taken the product of the two derivatives and missed the two terms according to the product rule.

The product rule extends to three functions:

\[
\frac{d}{dx}(fgh)
=f'gh+fg'h+fgh'.
\]

With multiple factors, each term differentiates exactly one factor and keeps the remaining factors unchanged.

## 8. Quotient rule

With \(g(x)\neq0\), the derivative of the quotient of two differentiable functions is:

\[
\boxed{
\left(\frac{f}{g}\right)'
=\frac{f'g-fg'}{g^2}
}.
\]

The order in the numerator must be kept correct: derivative of the numerator times the denominator, minus the numerator times derivative of the denominator.

### Example

Given:

\[
y=\frac{x^2+1}{x-2},\qquad x\neq2.
\]

We have:

\[
f=x^2+1,\quad f'=2x,\qquad
g=x-2,\quad g'=1.
\]

Applying the quotient rule:

\[
\begin{aligned}
y'
&=\frac{2x(x-2)-(x^2+1)}{(x-2)^2}\\
&=\frac{x^2-4x-1}{(x-2)^2}.
\end{aligned}
\]

Another way is to write the quotient as a product with \(g^{-1}\) and then use the product rule and the chain rule. Both ways yield the same result.

## 9. The chain rule: derivative of composite functions

The chain rule is used when the variable \(x\) affects the output through an intermediate function. Suppose:

\[
y=f(u),\qquad u=g(x).
\]

Then \(y=f(g(x))\), and if the functions are differentiable at the corresponding points:

\[
\boxed{
\frac{dy}{dx}
=\frac{dy}{du}\cdot\frac{du}{dx}
}.
\]

Written in function notation:

\[
\boxed{
(f\circ g)'(x)=f'(g(x))g'(x)
}.
\]

Stated in words:

1. Take the derivative of the outer function, keeping the inner expression intact.
2. Multiply by the derivative of the inner function.

### Example 1: Power function of a linear expression

Given:

\[
y=(3x+2)^5.
\]

Let \(u=3x+2\), then \(y=u^5\). We have:

\[
\frac{dy}{du}=5u^4,\qquad
\frac{du}{dx}=3.
\]

Thus:

\[
\begin{aligned}
\frac{dy}{dx}
&=5u^4\cdot3\\
&=\boxed{15(3x+2)^4}.
\end{aligned}
\]

If one only writes \(5(3x+2)^4\), one has forgotten to multiply by the derivative of the inner function, which is 3.

### Example 2: Trigonometric function of a polynomial

Given:

\[
y=\sin(x^2+1).
\]

The outer function is \(\sin u\), and the inner function is \(u=x^2+1\). Therefore:

\[
\boxed{y'=2x\cos(x^2+1)}.
\]

### Example 3: Logarithm of a function

Given:

\[
y=\ln(1+x^2).
\]

Applying the chain rule:

\[
y'=\frac{1}{1+x^2}\cdot2x
=\boxed{\frac{2x}{1+x^2}}.
\]

## 10. Multi-layer composite functions

An expression may consist of multiple nested layers of functions. In that case, we apply the chain rule from the outside in, multiplying the derivatives of each layer.

Example:

\[
y=e^{\sin(2x^3-1)}.
\]

Let:

\[
u=2x^3-1,\qquad v=\sin u,\qquad y=e^v.
\]

The layer-by-layer derivatives:

\[
\frac{dy}{dv}=e^v,\qquad
\frac{dv}{du}=\cos u,\qquad
\frac{du}{dx}=6x^2.
\]

Multiplying together:

\[
\begin{aligned}
\frac{dy}{dx}
&=\frac{dy}{dv}\frac{dv}{du}\frac{du}{dx}\\
&=e^v\cos u\cdot6x^2\\
&=\boxed{6x^2e^{\sin(2x^3-1)}
\cos(2x^3-1)}.
\end{aligned}
\]

A safe way to present this is to name each intermediate expression, compute the derivative at each layer, and then substitute back into the final result.

## 11. Combining the product, quotient, and chain rules

In practical problems, an expression often requires multiple rules simultaneously. We should identify the outer structure first, and then proceed to differentiate the inner components.

### Example: Product with a composite function

Given:

\[
y=x^2e^{3x}.
\]

Using the product rule:

\[
y'=2xe^{3x}+x^2\frac{d}{dx}e^{3x}.
\]

Using the chain rule:

\[
\frac{d}{dx}e^{3x}=3e^{3x}.
\]

Thus:

\[
\boxed{y'=e^{3x}(2x+3x^2)}.
\]

### Example: Quotient with a composite function

Given:

\[
y=\frac{\sin(2x)}{x^2+1}.
\]

Let \(f=\sin(2x)\), \(g=x^2+1\). We have:

\[
f'=2\cos(2x),\qquad g'=2x.
\]

By the quotient rule:

\[
\boxed{
y'=\frac{2(x^2+1)\cos(2x)-2x\sin(2x)}
{(x^2+1)^2}
}.
\]

## 12. Derivative of inverse functions

If \(f\) is differentiable and has an inverse function \(f^{-1}\) in a suitable neighborhood, and \(f'(x)\neq0\), then:

\[
\boxed{
(f^{-1})'(y)
=\frac{1}{f'(f^{-1}(y))}
}.
\]

The idea comes from:

\[
f(f^{-1}(y))=y.
\]

Differentiate with respect to y and apply the chain rule:

\[
f'(f^{-1}(y))(f^{-1})'(y)=1.
\]

Solve for the formula above.

For example, the function \(f(x)=e^x\) has the inverse function \(\ln x\). Since \(f'(x)=e^x\), then:

\[
(\ln x)'=\frac{1}{e^{\ln x}}=\frac1x,\qquad x>0.
\]

The condition \(f'(x)\neq0\) is necessary for this form of the formula at the point under consideration. If the derivative is 0, the inverse function may not be differentiable at the corresponding value.

## 13. Implicit differentiation

We cannot always express \(y\) explicitly in the form \(y=f(x)\). A relation such as:

\[
x^2+y^2=25
\]

defines \(y\) implicitly as a function of x on each appropriate branch.

We differentiate both sides with respect to x. Since y depends on x, the chain rule gives:

\[
2x+2y\frac{dy}{dx}=0.
\]

Solving for the derivative:

\[
\boxed{\frac{dy}{dx}=-\frac{x}{y}},\qquad y\neq0.
\]

The result describes the slope of the tangent line to the circle at points where \(y\neq0\). At points where \(y=0\), the tangent line is vertical and the derivative \(dy/dx\) is not finite.

### Another example

Given:

\[
x^2+xy+y^2=7.
\]

Differentiate with respect to x:

\[
2x+\left(x\frac{dy}{dx}+y\right)
+2y\frac{dy}{dx}=0.
\]

Group the terms containing \(dy/dx\):

\[
(x+2y)\frac{dy}{dx}=-(2x+y).
\]

Therefore:

\[
\boxed{
\frac{dy}{dx}=-\frac{2x+y}{x+2y}
}
\]

when \(x+2y\neq0\).

## 14. Logarithmic differentiation

When a function is a complicated product, quotient, or power, taking the natural logarithm of both sides can simplify the calculation. This method is called **logarithmic differentiation**.

Example:

\[
y=x^x,\qquad x>0.
\]

Take the logarithm:

\[
\ln y=x\ln x.
\]

Differentiate both sides with respect to x, using the chain rule on the left-hand side and the product rule on the right-hand side:

\[
\frac{y'}{y}=\ln x+1.
\]

Since \(y=x^x\), it follows that:

\[
\boxed{y'=x^x(\ln x+1)},\qquad x>0.
\]

This method is useful when both the base and the exponent depend on the variable. Attention must be paid to the domain when taking logarithms; in the real numbers, the expression inside the logarithm must be positive.

## 15. Summary table of rules

For differentiable functions and expressions defined on the domain under consideration:

| Function | Derivative |
|---|---|
| \(c\) | \(0\) |
| \(x\) | \(1\) |
| \(x^n\) | \(nx^{n-1}\) |
| \(cf\) | \(cf'\) |
| \(f+g\) | \(f'+g'\) |
| \(fg\) | \(f'g+fg'\) |
| \(f/g\) | \((f'g-fg')/g^2\), \(g\neq0\) |
| \(f(g(x))\) | \(f'(g(x))g'(x)\) |
| \(e^x\) | \(e^x\) |
| \(\ln x\) | \(1/x\), \(x>0\) |
| \(\sin x\) | \(\cos x\) |
| \(\cos x\) | \(-\sin x\) |
| \(\tan x\) | \(\sec^2x\), \(\cos x\neq0\) |

## 16. Applications in computer science

### Objective function optimization

In single-variable optimization, the derivative indicates the local direction of change of the objective function. If \(f'(x)>0\), the function increases at that point in the sense of having a positive derivative; if \(f'(x)<0\), the function decreases locally. An interior point in the domain where \(f'(x)=0\) is a critical point that needs further checking, not automatically a minimum.

For example, the simple loss function:

\[
L(w)=(aw-b)^2
\]

has the derivative:

\[
L'(w)=2a(aw-b).
\]

The derivative shows how changing the parameter \(w\) affects the loss. Gradient-based optimization algorithms use this information to update parameters.

### Backpropagation in neural networks

A neural network is a sequence of transformations and activation functions. The output is a composite function of many layers. The chain rule allows computing the derivative of the loss function with respect to the parameters at each layer by propagating the derivatives through the sequence of transformations.

In a scalar chain:

\[
z=f(g(h(x))),
\]

we have:

\[
\frac{dz}{dx}
=f'(g(h(x)))g'(h(x))h'(x).
\]

Multidimensional neural networks use the matrix version of the chain rule, in which derivatives are represented by Jacobian matrices. This is the mathematical foundation of backpropagation.

### Sensitivity analysis

If \(y=f(x)\) describes the output of a program or model as a function of an input parameter, the derivative \(f'(x)\) indicates how sensitive the output is to small changes in x. A derivative value with a large magnitude indicates that a small change in the input can produce a large change in the output around the point under consideration.

### Rate and cost

Derivatives can describe the rate of change of latency, resource usage, or cost with respect to load. For instance, if \(C(n)\) is the estimated cost with respect to input size \(n\), the derivative \(C'(n)\) describes the local growth rate of the cost in a continuous model. For discrete algorithms, the result needs to be interpreted as an approximation or finite differences should be used when appropriate.

## 17. Checking derivatives with finite differences

Derivatives can be numerically approximated using forward differences:

\[
f'(x)\approx\frac{f(x+h)-f(x)}{h}
\]

with small \(h\). A usually more accurate approximation is the central difference:

\[
\boxed{
f'(x)\approx\frac{f(x+h)-f(x-h)}{2h}
}.
\]

The central difference typically has a truncation error of order \(O(h^2)\) when the function is sufficiently smooth, whereas the forward difference has a truncation error of order \(O(h)\). However, choosing h too small can make floating-point rounding errors significant.

Python example:

~~~python
def f(x):
    return x**3 + 2*x


def derivative_central(function, x, h=1e-5):
    return (function(x + h) - function(x - h)) / (2 * h)


x = 2.0
approximation = derivative_central(f, x)
exact = 3 * x**2 + 2

print(approximation)
print(exact)
~~~

For the function \(f(x)=x^3+2x\), the exact derivative is \(3x^2+2\). Finite differences are an approximate checking tool, not a replacement for proofs or analytical derivative formulas.

## 18. Procedure for differentiating a composite expression

When encountering a new expression, one can proceed in order:

1. **Determine the domain:** check nonzero denominators, positive logarithm arguments, valid radicals, and domains of inverse trigonometric functions.
2. **Look at the outermost structure:** is the expression a sum, product, quotient, or composite function?
3. **Choose the corresponding rule:** do not use the product rule for a sum or the chain rule for two functions merely added together.
4. **Introduce intermediate variables if needed:** helps clearly see the layers of the composite function.
5. **Compute the derivative of each component:** keep the coefficients and the derivatives of the inner functions accurate.
6. **Substitute back the original expression:** check that the result is written in terms of variable x.
7. **Simplify and verify:** test a simple value or compare with finite differences if possible.

## 19. Common mistakes

- **Forgetting the derivative of the inner function:** for \(\sin(3x)\), the result is \(3\cos(3x)\), not just \(\cos(3x)\).
- **Confusing the product rule:** \((fg)'\) is \(f'g+fg'\), not \(f'g'\).
- **Wrong order in the quotient rule:** the numerator must be \(f'g-fg'\).
- **Omitting the squared denominator in the quotient rule:** the denominator is \(g^2\).
- **Differentiating a sum as a product:** the derivative of \(f+g\) is \(f'+g'\).
- **Not distinguishing between composite functions and products:** \(\sin(x^2)\) is a composite function, whereas \(x^2\sin x\) is a product of two functions.
- **Forgetting domain conditions:** \(\ln x\) requires \(x>0\); a quotient requires a nonzero denominator.
- **Using trigonometric formulas with degrees:** standard formulas assume angles are measured in radians.
- **Assuming \(f'(x)=0\) is definitely an extremum:** a stationary point can be a maximum, minimum, or horizontal inflection point.
- **Choosing a finite difference step too small:** rounding errors can make the approximation worse even though h is smaller.

## 20. Self-check exercises

**Exercise 1.** Compute the derivative:

\[
f(x)=5x^4-3x^2+7.
\]

**Answer:**

\[
f'(x)=20x^3-6x.
\]

**Exercise 2.** Compute the derivative:

\[
y=(x^2+1)\cos x.
\]

**Answer:** Using the product rule:

\[
y'=2x\cos x-(x^2+1)\sin x.
\]

**Exercise 3.** Compute the derivative:

\[
y=\frac{2x+1}{x^2+1}.
\]

**Answer:** Using the quotient rule:

\[
\begin{aligned}
y'
&=\frac{2(x^2+1)-(2x+1)2x}{(x^2+1)^2}\\
&=\frac{-2x^2-2x+2}{(x^2+1)^2}.
\end{aligned}
\]

**Exercise 4.** Compute the derivative:

\[
y=\sqrt{4x^2+3}.
\]

**Answer:** Write \(y=(4x^2+3)^{1/2}\), apply the chain rule:

\[
y'=\frac12(4x^2+3)^{-1/2}\cdot8x
=\frac{4x}{\sqrt{4x^2+3}}.
\]

**Exercise 5.** Compute the derivative:

\[
y=\ln(\sin x)
\]

on the domain \(\sin x>0\).

**Answer:**

\[
y'=\frac{1}{\sin x}\cos x=\cot x.
\]

**Exercise 6.** Given the relation \(x^2+xy+y^2=7\). Find \(dy/dx\).

**Answer:** Using implicit differentiation:

\[
2x+y+x\frac{dy}{dx}+2y\frac{dy}{dx}=0.
\]

It follows that:

\[
\frac{dy}{dx}=-\frac{2x+y}{x+2y},
\]

when \(x+2y\neq0\).

**Exercise 7.** Compute the derivative of \(y=x^x\) for \(x>0\).

**Answer:** Take the logarithm of both sides:

\[
\ln y=x\ln x.
\]

Differentiate:

\[
\frac{y'}y=\ln x+1.
\]

Therefore:

\[
y'=x^x(\ln x+1).
\]

**Exercise 8.** Use the central difference with small \(h\) to approximate the derivative of \(f(x)=x^2\) at \(x=3\). What is the exact value?

**Answer:** The central difference formula:

\[
\frac{f(3+h)-f(3-h)}{2h}
=\frac{(3+h)^2-(3-h)^2}{2h}
=6.
\]

The exact derivative is \(f'(x)=2x\), so \(f'(3)=6\). For this quadratic function, the central difference yields the exact result in ideal arithmetic for every \(h\neq0\).

Differentiation rules help decompose a complex expression into small verifiable calculations. The product and quotient rules handle operations between functions, while the chain rule handles nested relationships between functions. By always checking the domain and keeping all derivatives of each layer, one can reliably apply single-variable calculus to optimization, sensitivity analysis, and machine learning algorithms.
