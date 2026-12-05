# Multivariable chain rule

In **Computer Science Mathematical Foundations**, many quantities of a system depend simultaneously on multiple inputs. Processing time may depend on data size and thread count; memory consumption may depend on the number of elements and the size of each element; the loss function in machine learning depends on many model parameters. When those inputs in turn depend on other variables, we need a rule to compute the rate of change of the output across the entire dependency chain.

The **multivariable chain rule** describes the derivative of a composite function when intermediate variables depend on one or more independent variables. This rule combines partial derivatives of the outer function with derivatives of the inner functions. It is the foundation of differentiating composite functions, derivatives along paths, Jacobians, and gradient propagation in machine learning.

The lesson begins with the single-parameter case, extends to multiple parameters and vector-valued functions, and then presents the Jacobian matrix form, gradients, worked examples, and applications in computation graphs.

## 1. Review of partial derivatives

Given a two-variable function:

\[
z=f(x,y).
\]

The partial derivative with respect to \(x\), denoted \(f_x\) or \(\frac{\partial f}{\partial x}\), measures the rate of change of \(f\) when varying \(x\) and holding \(y\) fixed. Similarly, \(f_y\) measures the rate of change with respect to \(y\) when holding \(x\) fixed.

Example:

\[
f(x,y)=x^2y+3y.
\]

Then:

\[
f_x(x,y)=2xy,\qquad
f_y(x,y)=x^2+3.
\]

If both \(x\) and \(y\) change simultaneously, the partial derivatives considered individually do not describe the full rate of change. We need to combine them with the rates of change of each input.

## 2. Composite functions and dependency chains

Suppose:

\[
z=f(x,y),\qquad x=x(t),\quad y=y(t).
\]

Then \(z\) depends on \(t\) through two intermediate variables \(x\) and \(y\):

\[
z(t)=f(x(t),y(t)).
\]

We can visualize the dependency relation:

\[
t\longrightarrow
\begin{cases}
x(t)\\
y(t)
\end{cases}
\longrightarrow z=f(x,y).
\]

When \(t\) changes, both \(x\) and \(y\) can change; each change produces a contribution to the rate of change of \(z\).

## 3. Chain rule with one parameter

If \(f\), \(x(t)\), and \(y(t)\) are appropriately differentiable, then:

\[
\boxed{
\frac{dz}{dt}
=
\frac{\partial f}{\partial x}\frac{dx}{dt}
+\frac{\partial f}{\partial y}\frac{dy}{dt}
}.
\]

The partial derivatives of \(f\) are evaluated at \((x(t),y(t))\). Written compactly:

\[
\boxed{
z'(t)=f_x(x(t),y(t))x'(t)
+f_y(x(t),y(t))y'(t)
}.
\]

Each term is the contribution of one dependency path:

- \(f_x x'\): the part of the change in \(z\) due to \(x\) changing.
- \(f_y y'\): the part of the change in \(z\) due to \(y\) changing.

For a function \(f\) with \(n\) intermediate variables \(x_1(t),\ldots,x_n(t)\):

\[
\boxed{
\frac{dz}{dt}
=
\sum_{i=1}^{n}
\frac{\partial f}{\partial x_i}
\frac{dx_i}{dt}
}.
\]

The general rule is to sum the contributions of all intermediate variables.

## 4. Example: computing a time derivative

Given:

\[
z=x^2y+\sin y,\qquad
x=t^2,\quad y=e^t.
\]

First, compute the partial derivatives:

\[
f_x=2xy,\qquad f_y=x^2+\cos y.
\]

Derivatives of the intermediate variables:

\[
\frac{dx}{dt}=2t,\qquad
\frac{dy}{dt}=e^t.
\]

Apply the chain rule:

\[
\frac{dz}{dt}
=(2xy)(2t)+(x^2+\cos y)e^t.
\]

Substitute \(x=t^2\) and \(y=e^t\):

\[
\boxed{
\frac{dz}{dt}
=4t^3e^t+(t^4+\cos(e^t))e^t
}.
\]

We can also substitute the intermediate functions first:

\[
z(t)=t^4e^t+\sin(e^t)
\]

and differentiate directly. Both methods must yield the same result. Using the chain rule clearly shows the role of each intermediate variable and is more convenient when there are multiple dependency layers.

## 5. Total differential form

If \(f(x,y)\) is differentiable, the total differential is:

\[
df=f_x\,dx+f_y\,dy.
\]

When \(x=x(t)\), \(y=y(t)\), the rate of change along the path is given by:

\[
\frac{df}{dt}
=f_x\frac{dx}{dt}+f_y\frac{dy}{dt}.
\]

This is precisely the chain rule with one parameter.

The total differential also gives the linear approximation for small changes:

\[
\Delta f\approx f_x\Delta x+f_y\Delta y.
\]

This approximation is useful when \(\Delta x,\Delta y\) are sufficiently small and \(f\) is differentiable at the point under consideration. It is not an exact equality for arbitrary finite changes.

## 6. Chain rule with two independent variables

Suppose \(z=f(x,y)\), while \(x\) and \(y\) depend on two variables \(u,v\):

\[
x=x(u,v),\qquad y=y(u,v).
\]

Then \(z\) is also a function of \(u,v\):

\[
z(u,v)=f(x(u,v),y(u,v)).
\]

Partial derivative with respect to \(u\):

\[
\boxed{
\frac{\partial z}{\partial u}
=
\frac{\partial f}{\partial x}\frac{\partial x}{\partial u}
+\frac{\partial f}{\partial y}\frac{\partial y}{\partial u}
}.
\]

Partial derivative with respect to \(v\):

\[
\boxed{
\frac{\partial z}{\partial v}
=
\frac{\partial f}{\partial x}\frac{\partial x}{\partial v}
+\frac{\partial f}{\partial y}\frac{\partial y}{\partial v}
}.
\]

The partial derivatives of \(f\) are evaluated at \(x(u,v),y(u,v)\). When differentiating with respect to \(u\), we vary \(u\) and hold \(v\) fixed; when differentiating with respect to \(v\), we hold \(u\) fixed.

When \(x,y\) depend on \(m\) variables \(u_1,\ldots,u_m\), the analogous formula applies for each \(u_j\).

## 7. Example: coordinate transformation

Given:

\[
f(x,y)=x^2+y^2,
\]

and:

\[
x=u+v,\qquad y=uv.
\]

We need to compute the partial derivatives of \(z=f(x(u,v),y(u,v))\).

Derivatives of the outer function:

\[
f_x=2x,\qquad f_y=2y.
\]

Derivatives of the inner functions:

\[
x_u=1,\quad y_u=v,\qquad
x_v=1,\quad y_v=u.
\]

Therefore:

\[
\begin{aligned}
z_u&=2x\cdot1+2y\cdot v\\
&=2(u+v)+2uv^2,
\end{aligned}
\]

and:

\[
\begin{aligned}
z_v&=2x\cdot1+2y\cdot u\\
&=2(u+v)+2u^2v.
\end{aligned}
\]

Thus:

\[
\boxed{
z_u=2(u+v)+2uv^2,\qquad
z_v=2(u+v)+2u^2v
}.
\]

This can be checked by expanding directly:

\[
z(u,v)=(u+v)^2+u^2v^2
\]

and then taking partial derivatives with respect to \(u\) and \(v\).

## 8. Multiple dependency layers

An output variable can depend on intermediate variables through multiple layers. For example:

\[
w=f(x,y),\qquad
x=g(u,v),\qquad
y=h(u,v).
\]

Then:

\[
w_u=f_xx_u+f_yy_u,
\qquad
w_v=f_xx_v+f_yy_v.
\]

If \(x,y\) depend on further variables, continue applying the rule layer by layer. Each path from an input variable to the output produces a product of local derivatives; the total derivative is the sum of contributions over all paths.

This is the mathematical interpretation of the chain rule in computation graphs.

## 9. Chain rule for vector-valued functions

Suppose the inner function takes an input vector and returns an intermediate vector:

\[
g:\mathbb R^n\to\mathbb R^m,
\]

and the outer function is:

\[
f:\mathbb R^m\to\mathbb R^p.
\]

The composite function is:

\[
h=f\circ g:\mathbb R^n\to\mathbb R^p.
\]

The chain rule has the form:

\[
\boxed{
J_h(x)=J_f(g(x))J_g(x)
}
\]

where \(J_g\) and \(J_f\) are Jacobian matrices. The order of matrix multiplication matters: the Jacobian of the outer function stands on the left, the Jacobian of the inner function stands on the right.

If \(n=m=p=1\), the Jacobians are ordinary derivatives and the formula reduces to the single-variable chain rule.

## 10. Jacobian matrix

For a vector-valued function:

\[
g(x_1,\ldots,x_n)
=
\begin{bmatrix}
g_1(x_1,\ldots,x_n)\\
\vdots\\
g_m(x_1,\ldots,x_n)
\end{bmatrix},
\]

the Jacobian matrix is:

\[
\boxed{
J_g=
\begin{bmatrix}
\frac{\partial g_1}{\partial x_1}&\cdots&
\frac{\partial g_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial g_m}{\partial x_1}&\cdots&
\frac{\partial g_m}{\partial x_n}
\end{bmatrix}
}.
\]

The matrix has \(m\) rows and \(n\) columns:

- Each row corresponds to an output component.
- Each column corresponds to an input variable.
- The entry at row \(i\), column \(j\) is the partial derivative of \(g_i\) with respect to \(x_j\).

The Jacobian describes the approximate linear transformation of the vector-valued function at a point. For a small change \(\Delta x\):

\[
g(x+\Delta x)\approx g(x)+J_g(x)\Delta x.
\]

## 11. Example of Jacobian multiplication

Given:

\[
g(u,v)=
\begin{bmatrix}
u^2+v\\
uv
\end{bmatrix},
\qquad
f(x,y)=
\begin{bmatrix}
x+y\\
xy
\end{bmatrix}.
\]

Jacobian of \(g\):

\[
J_g(u,v)=
\begin{bmatrix}
2u&1\\
v&u
\end{bmatrix}.
\]

Jacobian of \(f\):

\[
J_f(x,y)=
\begin{bmatrix}
1&1\\
y&x
\end{bmatrix}.
\]

By the chain rule:

\[
J_{f\circ g}(u,v)
=
\begin{bmatrix}
1&1\\
uv&u^2+v
\end{bmatrix}
\begin{bmatrix}
2u&1\\
v&u
\end{bmatrix}.
\]

Multiplying the matrices:

\[
\boxed{
J_{f\circ g}(u,v)=
\begin{bmatrix}
2u+v&1+u\\
2u^2v+u^2v+v^2&uv+u(u^2+v)
\end{bmatrix}
}.
\]

We can simplify the entry in row two, column one to \(3u^2v+v^2\), and the entry in row two, column two to \(u^3+2uv\). Therefore:

\[
\boxed{
J_{f\circ g}(u,v)=
\begin{bmatrix}
2u+v&1+u\\
3u^2v+v^2&u^3+2uv
\end{bmatrix}
}.
\]

Jacobian multiplication automatically combines the local derivatives of the two function layers.

## 12. Gradients and the chain rule

For a scalar function \(f:\mathbb R^n\to\mathbb R\), the **gradient** is the vector of partial derivatives:

\[
\nabla f(x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}.
\]

If \(g:\mathbb R^m\to\mathbb R^n\) and \(h=f\circ g\), then:

\[
\boxed{
\nabla h(u)=J_g(u)^T\nabla f(g(u))
}.
\]

This formula uses the column-vector convention for gradients. The Jacobian transpose appears to bring the gradient from the output space of \(g\) back to its input space.

When the gradient is nonzero, the direction of the gradient is the direction of steepest ascent of the scalar function with respect to the Euclidean dot product; the magnitude of the gradient is the maximum rate of increase per unit direction. When the gradient is the zero vector, the steepest ascent conclusion does not apply directly. When combined through a composite function, the Jacobian transforms the gradient into the coordinate system of the variable to be optimized.

## 13. Directional derivatives

For a differentiable function \(f:\mathbb R^n\to\mathbb R\), the directional derivative along a unit vector \(u\) is:

\[
\boxed{
D_u f(x)=\nabla f(x)^T u
}.
\]

If the path is \(x(t)\), the rate of change of \(f\) along the path is:

\[
\frac{d}{dt}f(x(t))
=
\nabla f(x(t))^T x'(t).
\]

This is the vector form of the single-parameter chain rule. The vector \(x'(t)\) describes the direction and speed of motion in the input space; the gradient tells how sensitive the output is along each direction.

## 14. Second-order chain rule with one parameter

If the second-order partial derivatives of \(f(x,y)\) are continuous in a neighborhood of the path and \(x(t),y(t)\) are twice differentiable, we can differentiate a second time. Continuity ensures \(f_{xy}=f_{yx}\):

\[
\begin{aligned}
\frac{d^2z}{dt^2}
={}&f_{xx}(x')^2+2f_{xy}x'y'\\
&+f_{yy}(y')^2+f_xx''+f_yy''.
\end{aligned}
\]

The partial derivatives of \(f\) are evaluated at \((x(t),y(t))\). The two mixed terms combine into \(2f_{xy}x'y'\) due to continuity of the second-order partial derivatives.

The formula has two groups of contributions:

- \(f_{xx}(x')^2+2f_{xy}x'y'+f_{yy}(y')^2\): the curvature of the outer function along the direction of motion.
- \(f_xx''+f_yy''\): the acceleration of the path in the input space.

One must not take only the second-order derivatives of the outer function while omitting \(x''\) and \(y''\), unless the path has zero acceleration.

## 15. Second-order derivative example

Given:

\[
z=f(x,y)=x^2+y^2,\qquad
x=t^2,\quad y=3t.
\]

We have:

\[
f_x=2x,\quad f_y=2y,\quad
f_{xx}=2,\quad f_{xy}=0,\quad f_{yy}=2.
\]

Derivatives of the path:

\[
x'=2t,\quad x''=2,\qquad
y'=3,\quad y''=0.
\]

Applying the formula:

\[
\begin{aligned}
z''
&=2(2t)^2+2(3)^2+(2x)(2)+(2y)(0)\\
&=8t^2+18+4t^2\\
&=\boxed{12t^2+18}.
\end{aligned}
\]

Direct check: \(z(t)=t^4+9t^2\), so \(z''(t)=12t^2+18\), matching the result from the second-order chain rule.

## 16. Computation graphs and backpropagation

A computational model can be represented as a directed acyclic graph (DAG). Each node performs an operation or a function; edges represent the dependence of one node's output on another node's input.

Example:

\[
a=x^2,\qquad b=\sin y,\qquad z=a+b.
\]

Local derivatives:

\[
\frac{\partial a}{\partial x}=2x,\qquad
\frac{\partial b}{\partial y}=\cos y,\qquad
\frac{\partial z}{\partial a}=1,\quad
\frac{\partial z}{\partial b}=1.
\]

Therefore:

\[
\frac{\partial z}{\partial x}=2x,\qquad
\frac{\partial z}{\partial y}=\cos y.
\]

In neural networks, the loss function depends on the outputs of many layers, while each layer depends on parameters and the output of the previous layer. **Backpropagation** applies the chain rule in the reverse direction of the graph to compute the gradient of the loss function with respect to each parameter.

Each node only needs to provide its local derivatives. The system combines them via the chain rule to compute the overall gradient, avoiding having to expand the entire composite expression into one giant formula.

## 17. Procedure for applying the chain rule

When solving a problem, proceed in order:

1. **Identify the output:** clearly write the quantity to be differentiated.
2. **Draw the dependency chain:** identify input variables, intermediate variables, and the outer function.
3. **Compute local derivatives:** take partial derivatives of each function with respect to its own inputs.
4. **List the dependency paths:** each path from input to output forms a product of local derivatives.
5. **Sum the contributing paths:** use the sum of products when an output depends on multiple variables.
6. **Choose the representation form:** use the scalar formula for a single output, Jacobians for vector-valued functions, and gradients when the output is scalar.
7. **Substitute intermediate functions:** only substitute expressions after correctly identifying the local derivatives.
8. **Check dimensions:** for Jacobians, verify row and column counts so matrix multiplication is valid.
9. **Check independently:** if the composite expression expands simply, differentiate directly to cross-check.

## 18. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Taking only \(f_x\) and omitting \(f_y\) | Must sum contributions from all intermediate variables that depend on the variable under consideration. |
| Forgetting to multiply by the inner variable's derivative | Each partial derivative of the outer function must be multiplied by the rate of change of the corresponding intermediate variable. |
| Taking partial derivatives after substituting variables without keeping the right independent variables | Clearly identify which variables are held fixed when taking each partial derivative. |
| Using the wrong Jacobian multiplication order | \(J_{f\circ g}=J_f(g(x))J_g(x)\), outer function on the left. |
| Mixing up Jacobian dimensions | A function \(\mathbb R^n\to\mathbb R^m\) has a Jacobian of size \(m\times n\). |
| Treating gradient as a row when formulas assume column vectors | With column gradients, the formula is \(J_g^T\nabla f\). |
| Omitting a branch in a computation graph | The total derivative must include all dependency paths from input to output. |
| Omitting second-order derivatives of intermediate variables | Second-order derivatives along a path include extra terms containing \(x''\), \(y''\). |
| Confusing partial derivatives with total derivatives | Partial derivatives hold other variables fixed; total derivatives account for indirect dependencies. |
| Treating the differential approximation as an exact equality | \(df\) describes the first-order linear part of small changes. |

## 19. Self-check

**Question 1.** If \(z=f(x,y)\), \(x=x(t)\), \(y=y(t)\), what is the formula for \(dz/dt\)?

**Hint:** \(z'=f_xx'+f_yy'\).

**Question 2.** Why must two terms be added in the chain rule?

**Hint:** Because the output changes through both intermediate variables \(x\) and \(y\).

**Question 3.** When \(x,y\) depend on \(u,v\), what is the formula for \(z_u\)?

**Hint:** \(z_u=f_xx_u+f_yy_u\).

**Question 4.** What are the dimensions of the Jacobian matrix of a function from \(\mathbb R^n\) to \(\mathbb R^m\)?

**Hint:** \(m\times n\).

**Question 5.** How is the chain rule for the composite function \(f\circ g\) written using Jacobians?

**Hint:** \(J_{f\circ g}(x)=J_f(g(x))J_g(x)\).

**Question 6.** With gradients as column vectors, how is the gradient of \(f(g(u))\) computed?

**Hint:** \(J_g(u)^T\nabla f(g(u))\).

**Question 7.** What components does the second-order derivative along a path have?

**Hint:** A component from the second-order derivatives of the outer function and a component from the acceleration of the intermediate variables.

**Question 8.** What mathematical principle is backpropagation based on?

**Hint:** Repeated application of the chain rule on a computation graph.

**Question 9.** Why is it necessary to check Jacobian dimensions before multiplying matrices?

**Hint:** To ensure the multiplication is valid and the result has the exact dimension of the composite function.

## 20. Connections to subsequent topics

The multivariable chain rule connects the partial derivatives of each component to the rate of change of the entire composite function. In scalar form, we sum the contributions along each intermediate variable; in vector form, we multiply Jacobians in the proper order; for multidimensional scalar functions, the gradient is propagated via the transposed Jacobian.

In computer science, this principle appears in backpropagation, parameter optimization, sensitivity analysis, coordinate transformations, and modeling multi-layered systems. When applying it, clearly sketch the dependency chain, compute local derivatives, combine all paths, and check the dimensions of vectors and matrices.
