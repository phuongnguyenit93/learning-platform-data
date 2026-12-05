# Partial derivatives and coordinate-wise variation

In many computer science problems, a quantity depends simultaneously on multiple inputs. Running time may depend on data size and thread count; model cost may depend on many parameters; the temperature at a point may depend on spatial coordinates. When we want to know how changing one input affects the output, we use **partial derivatives**.

A partial derivative measures the rate of change of a function with respect to one variable while holding the remaining variables fixed. Thanks to this, we can analyze the individual effect of each factor, build linear approximations, compute gradients, and understand multivariable models.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Partial derivatives are a foundational tool in optimization, machine learning, data modeling, graphics, and systems depending on multiple parameters.

## 1. Multivariable functions

A single-variable function takes one input \(x\) and returns one value \(f(x)\). A multivariable function takes a tuple of inputs:

\[
f:\mathbb R^n\to\mathbb R.
\]

With two variables, we usually write:

\[
z=f(x,y).
\]

Here \(x,y\) are the input variables, and \(z\) is the output value. The domain is the set of pairs \((x,y)\) for which the function's expression is meaningful.

Example:

\[
f(x,y)=x^2+3xy+2y^2.
\]

When \(x=1,y=2\):

\[
f(1,2)=1+6+8=15.
\]

We can vary \(x\) while holding \(y=2\), or vary \(y\) while holding \(x=1\). These two ways of varying generally make the output change at different rates.

### Data-related example

Suppose the processing time \(T\) of a program is modeled in terms of the number of records \(n\) and the number of processing threads \(p\):

\[
T=f(n,p).
\]

The partial derivative with respect to \(n\) describes the approximate change in time when increasing the number of records while holding the number of threads fixed. The partial derivative with respect to \(p\) describes the effect of thread count while holding the number of records fixed.

This is a local analysis according to the mathematical model. In a real system, running time may be affected by cache, resource contention, and other factors not yet included in the model.

## 2. Limit definition of partial derivatives

Given a two-variable function \(f(x,y)\) and a point \((a,b)\) in the domain, where the domain contains a suitable neighborhood of the point. The **partial derivative with respect to \(x\)** at \((a,b)\) is defined as:

\[
\boxed{
f_x(a,b)=
\frac{\partial f}{\partial x}(a,b)
=\lim_{h\to0}
\frac{f(a+h,b)-f(a,b)}{h},
}
\]

if the limit exists.

In this calculation, \(y=b\) is held fixed; only \(x\) varies.

Similarly, the **partial derivative with respect to \(y\)** at \((a,b)\) is:

\[
\boxed{
f_y(a,b)=
\frac{\partial f}{\partial y}(a,b)
=\lim_{h\to0}
\frac{f(a,b+h)-f(a,b)}{h}.
}
\]

This time \(x=a\) is held fixed and only \(y\) varies.

If the limits exist at points in a domain, we can view \(f_x\) and \(f_y\) as new functions:

\[
f_x(x,y)=\frac{\partial f}{\partial x}(x,y),
\qquad
f_y(x,y)=\frac{\partial f}{\partial y}(x,y).
\]

### Common notation

The partial derivative with respect to \(x\) can be written:

\[
f_x,\qquad
\frac{\partial f}{\partial x},\qquad
\partial_x f.
\]

The partial derivative with respect to \(y\) can be written:

\[
f_y,\qquad
\frac{\partial f}{\partial y},\qquad
\partial_y f.
\]

The symbol \(\partial\) emphasizes that we are differentiating with respect to one variable of a multivariable function.

## 3. How to compute: hold the remaining variables fixed

When computing partial derivatives, we apply familiar differentiation rules such as the power rule, exponential, trigonometric, and chain rules. The main difference is treating the variables not being differentiated as constants.

### Example 1: two-variable polynomial

Given:

\[
f(x,y)=x^2y+3xy^2.
\]

**Differentiating with respect to \(x\):** treat \(y\) as a constant:

\[
\begin{aligned}
f_x(x,y)
&=\frac{\partial}{\partial x}(x^2y+3xy^2)\\
&=2xy+3y^2.
\end{aligned}
\]

**Differentiating with respect to \(y\):** treat \(x\) as a constant:

\[
\begin{aligned}
f_y(x,y)
&=\frac{\partial}{\partial y}(x^2y+3xy^2)\\
&=x^2+6xy.
\end{aligned}
\]

At the point \((1,2)\):

\[
f_x(1,2)=2\cdot1\cdot2+3\cdot2^2=16,
\]

\[
f_y(1,2)=1^2+6\cdot1\cdot2=13.
\]

Thus near \((1,2)\), if only \(x\) increases by a small amount while \(y=2\) is held fixed, the output changes by approximately 16 times the increase in \(x\). If only \(y\) increases while \(x=1\) is held fixed, the local rate of change is 13.

### Example 2: exponential combined with trigonometric

Given:

\[
g(x,y)=e^{xy}+\sin(x+2y).
\]

With respect to \(x\):

\[
\boxed{
g_x(x,y)=ye^{xy}+\cos(x+2y).
}
\]

With respect to \(y\):

\[
\boxed{
g_y(x,y)=xe^{xy}+2\cos(x+2y).
}
\]

The factor \(y\) in the derivative of \(e^{xy}\) appears because the derivative of the inner expression \(xy\) with respect to \(x\) equals \(y\). Similarly, the derivative of \(x+2y\) with respect to \(y\) equals 2.

### Example 3: sum of single-variable functions

Given:

\[
h(x,y)=\ln x+y^3,\qquad x>0.
\]

We have:

\[
h_x(x,y)=\frac1x,\qquad h_y(x,y)=3y^2.
\]

When differentiating with respect to \(x\), the term \(y^3\) is constant so its derivative is 0. When differentiating with respect to \(y\), the term \(\ln x\) is constant so its derivative is 0.

## 4. Definition via surface slices

A two-variable function \(z=f(x,y)\) can be visualized as a surface in three-dimensional space.

To understand partial derivatives at \((a,b)\), we slice the surface with coordinate planes:

- Holding \(y=b\), we obtain a single-variable curve \(z=f(x,b)\). The derivative of this curve at \(x=a\) is precisely \(f_x(a,b)\).
- Holding \(x=a\), we obtain a curve \(z=f(a,y)\). The derivative of this curve at \(y=b\) is precisely \(f_y(a,b)\).

Therefore, a partial derivative is the slope of the tangent line to the corresponding slice.

### Tangent approximation along each coordinate direction

In the slice \(y=b\), the tangent line at \(x=a\) has the equation:

\[
z=f(a,b)+f_x(a,b)(x-a).
\]

In the slice \(x=a\), the tangent line at \(y=b\) has the equation:

\[
z=f(a,b)+f_y(a,b)(y-b).
\]

These two tangent lines indicate the slope of the surface along the two coordinate directions at the point under consideration.

## 5. Interpreting partial derivatives as sensitivity

The value \(f_x(a,b)\) describes the local sensitivity of the output to the variable \(x\), when other variables are held fixed. Similarly, \(f_y(a,b)\) describes the sensitivity to \(y\).

If:

- \(f_x(a,b)>0\): slightly increasing \(x\), holding \(y\) fixed, makes \(f\) increase near that point.
- \(f_x(a,b)<0\): slightly increasing \(x\), holding \(y\) fixed, makes \(f\) decrease near that point.
- \(f_x(a,b)=0\): the first-order variation along the \(x\)-direction alone is 0 at that point; this does not mean the function does not change when \(x\) changes.

Similar remarks apply to \(f_y\).

### Units of measurement

If \(f\) is measured in seconds and \(x\) is measured in number of records, then:

\[
\frac{\partial f}{\partial x}
\]

has units of seconds per record. A partial derivative is not just a number; its units tell us how much the output changes per unit change in the input.

### Cost example

Suppose the cost of a service is modeled as:

\[
C(n,p)=0.02n+5p+0.001np,
\]

where \(n\) is the number of thousands of requests and \(p\) is the number of resource units.

Partial derivatives:

\[
C_n(n,p)=0.02+0.001p,
\]

\[
C_p(n,p)=5+0.001n.
\]

At \((n,p)=(10,4)\):

\[
C_n(10,4)=0.024,\qquad C_p(10,4)=5.01.
\]

According to the model, at this operating level, increasing \(n\) by one unit while holding \(p\) fixed increases cost by approximately 0.024 cost units; increasing \(p\) by one unit while holding \(n\) fixed increases cost by approximately 5.01 units. The interpretation must retain the agreed units for \(n,p,C\).

## 6. Functions with more than two variables

For a function:

\[
f(x_1,x_2,\ldots,x_n),
\]

the partial derivative with respect to \(x_i\) is defined by varying only the coordinate \(x_i\), holding the remaining coordinates fixed:

\[
\boxed{
\frac{\partial f}{\partial x_i}(\mathbf a)
=\lim_{h\to0}
\frac{
f(a_1,\ldots,a_i+h,\ldots,a_n)-f(\mathbf a)
}{h}.
}
\]

When they exist, we have \(n\) first-order partial derivatives:

\[
\frac{\partial f}{\partial x_1},\ldots,
\frac{\partial f}{\partial x_n}.
\]

### Three-variable example

Given:

\[
F(x,y,z)=x^2y+yz^2+3xz.
\]

We have:

\[
\boxed{F_x=2xy+3z,}
\]

\[
\boxed{F_y=x^2+z^2,}
\]

\[
\boxed{F_z=2yz+3x.}
\]

Each time we differentiate with respect to only one variable; the other two variables are treated as constants.

## 7. Second-order and higher-order partial derivatives

If the first-order partial derivatives remain differentiable, we can take partial derivatives again.

For \(f(x,y)\), the second-order partial derivatives include:

\[
f_{xx}=\frac{\partial}{\partial x}
\left(\frac{\partial f}{\partial x}\right),
\qquad
f_{yy}=\frac{\partial}{\partial y}
\left(\frac{\partial f}{\partial y}\right),
\]

and two mixed derivatives:

\[
f_{xy}=\frac{\partial}{\partial y}
\left(\frac{\partial f}{\partial x}\right),
\qquad
f_{yx}=\frac{\partial}{\partial x}
\left(\frac{\partial f}{\partial y}\right).
\]

Under the subscript convention here, \(f_{xy}\) means differentiating with respect to \(x\) first, then differentiating the result with respect to \(y\):

\[
f_{xy}=\frac{\partial}{\partial y}(f_x)
=\frac{\partial^2 f}{\partial y\,\partial x}.
\]

### Example

With:

\[
f(x,y)=x^2y^3+4xy,
\]

first-order derivatives:

\[
f_x=2xy^3+4y,\qquad
f_y=3x^2y^2+4x.
\]

Second-order derivatives:

\[
f_{xx}=2y^3,\qquad
f_{yy}=6x^2y,
\]

\[
f_{xy}=6xy^2+4,\qquad
f_{yx}=6xy^2+4.
\]

In this example, the two mixed derivatives are equal at every point.

## 8. When are mixed partial derivatives equal?

Clairaut's theorem (also known as Schwarz's theorem on mixed derivatives) gives a common sufficient condition:

If \(f_{xy}\) and \(f_{yx}\) exist and are continuous in a neighborhood of the point \((a,b)\), then:

\[
\boxed{f_{xy}(a,b)=f_{yx}(a,b).}
\]

For functions with continuous second-order derivatives on the domain under consideration, we can usually swap the order of mixed differentiation.

One should not assert that two mixed derivatives are always equal merely because they are written from the same function. Without appropriate regularity conditions, they may be unequal or one of them may fail to exist.

### Meaning

Mixed derivatives describe how sensitivity to one variable changes when another variable changes. For instance, \(f_{xy}\) measures the change of \(f_x\) with respect to \(y\). In a cost model, it represents interaction between two input factors.

## 9. Partial derivatives and the total differential

Partial derivatives describe change along each axis. When multiple variables change by small amounts simultaneously, we combine them using the **total differential**.

If \(f(x,y)\) is differentiable at \((a,b)\), then for small \(\Delta x,\Delta y\):

\[
\boxed{
\Delta f
\approx f_x(a,b)\Delta x
+f_y(a,b)\Delta y.
}
\]

The total differential is written:

\[
\boxed{df=f_x\,dx+f_y\,dy.}
\]

For an \(n\)-variable function:

\[
df=\sum_{i=1}^{n}
\frac{\partial f}{\partial x_i}dx_i.
\]

This is the first-order linear approximation of the output change. It requires differentiability, a condition stronger than merely having partial derivatives at a point.

### Example

Given:

\[
f(x,y)=x^2+xy.
\]

We have:

\[
f_x=2x+y,\qquad f_y=x.
\]

At \((1,2)\):

\[
f_x(1,2)=4,\qquad f_y(1,2)=1.
\]

If \(x\) increases by about \(0.01\) and \(y\) decreases by about \(0.02\), then:

\[
\Delta f\approx4(0.01)+1(-0.02)=0.02.
\]

This value is a linear approximation; the actual change may differ due to higher-order terms.

## 10. Distinguishing partial derivatives from derivatives along a path

A partial derivative varies only one coordinate and holds the others fixed. In many problems, the input variables vary together with time or with a parameter \(t\).

Suppose:

\[
z=f(x,y),\qquad x=x(t),\quad y=y(t).
\]

Then \(z\) becomes a function of \(t\). The chain rule gives:

\[
\boxed{
\frac{dz}{dt}
=\frac{\partial f}{\partial x}\frac{dx}{dt}
+\frac{\partial f}{\partial y}\frac{dy}{dt}.
}
\]

The partial derivatives are evaluated at \((x(t),y(t))\).

### Example

Given:

\[
f(x,y)=x^2+y^2,\qquad
x(t)=t,\quad y(t)=2t.
\]

Partial derivatives:

\[
f_x=2x,\qquad f_y=2y.
\]

Since:

\[
\frac{dx}{dt}=1,\qquad
\frac{dy}{dt}=2,
\]

we have:

\[
\begin{aligned}
\frac{dz}{dt}
&=2x\cdot1+2y\cdot2\\
&=2t+8t\\
&=10t.
\end{aligned}
\]

Check by direct substitution:

\[
z(t)=t^2+(2t)^2=5t^2
\quad\Rightarrow\quad
z'(t)=10t.
\]

Both methods give the same result.

## 11. Gradients and directional derivatives

The collection of first-order partial derivatives of a scalar function forms the **gradient**:

\[
\boxed{
\nabla f=
\left(
\frac{\partial f}{\partial x_1},
\ldots,
\frac{\partial f}{\partial x_n}
\right).
}
\]

For a two-variable function:

\[
\nabla f=(f_x,f_y).
\]

The gradient is a vector pointing in the direction of steepest ascent of the function at a point when the function is differentiable, and its length gives the maximum rate of increase per unit direction.

If \(\mathbf u\) is a unit vector, the directional derivative along \(\mathbf u\) is:

\[
\boxed{D_{\mathbf u}f=\nabla f\cdot\mathbf u.}
\]

The partial derivative with respect to \(x_i\) is the special case where \(\mathbf u\) is the unit vector along the \(x_i\)-axis.

### Example

Given:

\[
f(x,y)=x^2+3y^2.
\]

Gradient:

\[
\nabla f=(2x,6y).
\]

At \((1,1)\):

\[
\nabla f(1,1)=(2,6).
\]

Length of the gradient:

\[
\|\nabla f(1,1)\|=\sqrt{2^2+6^2}=\sqrt{40}.
\]

The direction of steepest ascent is the direction of the vector \((2,6)\), while the derivative in any unit direction \(\mathbf u\) is computed by the dot product with the gradient.

## 12. Existence of partial derivatives does not guarantee continuity

For a single-variable function, differentiability at a point implies continuity at that point. For a multivariable function, the existence of all partial derivatives at a point is not enough to conclude that the function is continuous at that point.

Consider:

\[
f(x,y)=
\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\neq(0,0),\\[4pt]
0,&(x,y)=(0,0).
\end{cases}
\]

Partial derivative with respect to \(x\) at the origin:

\[
\begin{aligned}
f_x(0,0)
&=\lim_{h\to0}\frac{f(h,0)-f(0,0)}h\\
&=0.
\end{aligned}
\]

Similarly:

\[
f_y(0,0)=0.
\]

However, along the line \(y=x\), with \(x\neq0\):

\[
f(x,x)=\frac{x^2}{2x^2}=\frac12.
\]

This value does not approach \(f(0,0)=0\). Therefore the function is not continuous at the origin even though both partial derivatives exist there.

## 13. Continuity and differentiability are also two distinct conditions

Even when a function is continuous and has partial derivatives at a point, it can still fail to be differentiable at that point.

Consider the function:

\[
g(x,y)=\sqrt{|xy|}.
\]

In particular, \(g(0,0)=0\).

On the two coordinate axes:

\[
g(h,0)=0,\qquad g(0,h)=0.
\]

Therefore:

\[
g_x(0,0)=g_y(0,0)=0.
\]

The function is continuous at the origin because:

\[
0\leq\sqrt{|xy|}
\leq\frac{\sqrt{x^2+y^2}}{\sqrt2}.
\]

But if the function were differentiable at the origin with both partial derivatives equal to 0, the linear approximation would have to be 0 and we would need:

\[
\frac{|g(x,y)|}{\sqrt{x^2+y^2}}\to0.
\]

On the line \(y=x\), \(x\neq0\):

\[
\frac{g(x,x)}{\sqrt{x^2+x^2}}
=\frac{|x|}{\sqrt2|x|}
=\frac1{\sqrt2},
\]

which does not approach 0. Thus \(g\) is not differentiable at the origin.

### Common sufficient condition

If the first-order partial derivatives of \(f\) exist in a neighborhood of a point and are continuous at that point, then \(f\) is differentiable at that point.

This is an important sufficient condition. It is not a necessary condition in every case: a function can be differentiable even if its partial derivatives are not continuous at the point under consideration.

## 14. Approximating partial derivatives with finite differences

When no analytical formula for the function is available or only computational data is given, we can estimate partial derivatives using finite differences.

For a two-variable function:

\[
f_x(x,y)\approx
\frac{f(x+h,y)-f(x,y)}h
\]

is the forward difference in \(x\), while:

\[
f_x(x,y)\approx
\frac{f(x+h,y)-f(x-h,y)}{2h}
\]

is the central difference.

Similarly in \(y\):

\[
f_y(x,y)\approx
\frac{f(x,y+h)-f(x,y)}h
\]

and:

\[
f_y(x,y)\approx
\frac{f(x,y+h)-f(x,y-h)}{2h}.
\]

If the function is sufficiently smooth, the truncation error of the forward difference is typically of order \(O(h)\), whereas that of the central difference is of order \(O(h^2)\). However, choosing \(h\) too small can make floating-point rounding error significant.

## 15. Applications in computer science

### Machine learning and optimization

A loss function may depend on many parameters:

\[
L(\theta_1,\ldots,\theta_n).
\]

The partial derivative:

\[
\frac{\partial L}{\partial\theta_i}
\]

measures the local change of the loss when only parameter \(\theta_i\) changes. The gradient collects the partial derivatives and is used in parameter update methods such as gradient descent:

\[
\theta_i^{\text{new}}
=\theta_i-\eta\frac{\partial L}{\partial\theta_i},
\]

where \(\eta>0\) is the learning rate. This update formula is applied simultaneously to the parameters according to the gradient.

### Sensitivity analysis

In a predictive model, partial derivatives indicate how sensitive the output is to each input around an operating point. This helps identify factors with large local influence and examine the impact of input measurement errors.

### Economics and resource optimization

If \(Q(K,L)\) is output depending on capital \(K\) and labor \(L\), then:

\[
\frac{\partial Q}{\partial K}
\]

is interpreted as the marginal product of capital while holding labor fixed; similarly for labor. This interpretation helps compare the local impact of resources.

### Graphics and physical fields

A temperature field \(T(x,y,z)\) depends on position in space. Partial derivatives tell how temperature changes along each coordinate axis when the other coordinates are held fixed. The temperature gradient combines those components into the direction of steepest increase.

### Basis of backpropagation

In neural networks, outputs and loss functions depend on many weights. The chain rule combines partial derivatives through each operation to compute the gradient of the loss with respect to each weight. This is the mathematical foundation of backpropagation.

## 16. Procedure for computing partial derivatives

For a function \(f(x_1,\ldots,x_n)\), one can follow these steps:

1. Identify the variable with respect to which to differentiate.
2. Hold all remaining variables fixed.
3. Apply single-variable differentiation rules to the expression in the variable under consideration.
4. If there is a composite function, use the chain rule.
5. Simplify the expression and clearly state domain conditions.
6. If a value at a point is needed, substitute the coordinates after differentiating.
7. Check units and interpret the sign and magnitude according to the meaning of the problem.

When analyzing multiple variables changing together, use the total differential or the chain rule instead of only a single partial derivative.

## 17. Common mistakes

- **Letting all variables change when taking a partial derivative:** only one variable is varied; the remaining variables must be held fixed.
- **Treating remaining variables as 0:** holding fixed does not mean setting to 0; one must keep the symbolic value of that variable.
- **Forgetting the chain rule:** the derivative of \(e^{xy}\) with respect to \(x\) is \(ye^{xy}\), not just \(e^{xy}\).
- **Confusing partial derivatives with time derivatives:** when multiple variables depend on \(t\), the chain rule must be used.
- **Treating a zero partial derivative as a constant function:** it only indicates the first-order rate of change along one coordinate direction at that point.
- **Assuming mixed derivatives are always equal:** regularity conditions are needed, such as continuity of the mixed derivatives in a neighborhood.
- **Deducing continuity from the existence of partial derivatives at a point:** this conclusion is false for multivariable functions.
- **Deducing differentiability solely from continuity and existence of partial derivatives at a point:** those two conditions are not enough; a stronger condition is needed.
- **Forgetting units:** a partial derivative has units of output divided by units of the corresponding input.
- **Choosing a finite difference step too small:** rounding error can make the result inaccurate.

## 18. Self-check exercises

**Exercise 1.** Given \(f(x,y)=x^2y+3xy^2\). Compute \(f_x\) and \(f_y\).

**Exercise 2.** For the function in Exercise 1, compute both partial derivatives at \((1,2)\).

**Exercise 3.** Given \(g(x,y)=e^{xy}+\sin(x+2y)\). Compute \(g_x\) and \(g_y\).

**Exercise 4.** Given \(F(x,y,z)=x^2y+yz^2+3xz\). Compute \(F_x,F_y,F_z\).

**Exercise 5.** Explain using limits the meaning of \(f_x(a,b)\). Which variable is held fixed?

**Exercise 6.** Given \(f(x,y)=x^2+y^2\), with \(x=t,y=2t\). Compute \(dz/dt\) using the chain rule.

**Exercise 7.** If \(f_{xy}\) and \(f_{yx}\) are continuous in a neighborhood of a point, what can we conclude at that point?

**Exercise 8.** State one reason why the existence of both partial derivatives at the origin does not guarantee that the function is continuous at the origin.

**Exercise 9.** For \(f(x,y)=x^2+3y^2\), compute the gradient at \((1,2)\).

**Exercise 10.** Write the central difference formula to approximate \(f_y(x,y)\).

### Suggested answers

1. \(f_x=2xy+3y^2\), \(f_y=x^2+6xy\).
2. \(f_x(1,2)=16\), \(f_y(1,2)=13\).
3. \(g_x=ye^{xy}+\cos(x+2y)\), \(g_y=xe^{xy}+2\cos(x+2y)\).
4. \(F_x=2xy+3z\), \(F_y=x^2+z^2\), \(F_z=2yz+3x\).
5. \(f_x(a,b)=\lim_{h\to0}[f(a+h,b)-f(a,b)]/h\); the variable \(y=b\) is held fixed.
6. \(f_x=2x\), \(f_y=2y\), so \(dz/dt=2t+2(2t)\cdot2=10t\).
7. By Clairaut's theorem, \(f_{xy}(a,b)=f_{yx}(a,b)\).
8. For example, the function \(f(x,y)=xy/(x^2+y^2)\) outside the origin and \(f(0,0)=0\) has both partial derivatives at the origin equal to 0, yet along the line \(y=x\), the value is always \(1/2\), so it is not continuous.
9. \(\nabla f=(2x,6y)\), hence \(\nabla f(1,2)=(2,12)\).
10. \(f_y(x,y)\approx[f(x,y+h)-f(x,y-h)]/(2h)\).

## Conclusion

The partial derivative of a multivariable function is the derivative with respect to one variable while holding the remaining variables fixed. It measures the slope of a surface slice and the local sensitivity of the output to each input. Partial derivatives can be combined into the gradient, total differential, and chain rule to describe change when multiple variables vary together. Mixed derivatives describe interaction between variables; their equality requires appropriate regularity conditions. One must distinguish the existence of partial derivatives, continuity, and differentiability because they are distinct properties. These concepts provide the foundation for optimization, machine learning, sensitivity analysis, and modeling multivariable systems.
