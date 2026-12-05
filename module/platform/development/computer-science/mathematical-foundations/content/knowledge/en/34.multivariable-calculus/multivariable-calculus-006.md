# Total differentiability and linear approximation

In multivariable calculus, a function can change in many directions at once. To describe accurately how a function varies near a point, we need a concept stronger than merely computing individual partial derivatives: **total differentiability**. A function is differentiable at a point if near that point, the change in the function can be approximated by a linear map with an error smaller than first order relative to the input displacement.

This linear map is the total derivative. For scalar functions, it is represented by the gradient; for vector-valued functions, it is represented by the Jacobian matrix. From this we construct linear approximations, tangent planes, the chain rule, and approximation methods in optimization, machine learning, simulation, and data science.

## 1. Multivariable functions and variation near a point

### 1.1. Multivariable scalar functions

An n-variable scalar function has the form:

\[
f:\mathbb R^n\rightarrow\mathbb R.
\]

The input is a vector:

\[
x=(x_1,\ldots,x_n),
\]

and the output is a real number \(f(x)\).

Example:

\[
f(x,y)=x^2+3xy+y^2.
\]

This function takes a point in the plane and returns a real value.

### 1.2. Vector-valued functions

A vector-valued function can map from n variables to m components:

\[
F:\mathbb R^n\rightarrow\mathbb R^m.
\]

We can write:

\[
F(x)=
\begin{bmatrix}
f_1(x)\\
f_2(x)\\
\vdots\\
f_m(x)
\end{bmatrix}.
\]

For example, a coordinate transformation in the plane:

\[
F(x,y)=
\begin{bmatrix}
x^2-y\\
xy
\end{bmatrix}.
\]

Each component of F is a scalar function.

### 1.3. Input displacement

Consider a point \(a\in\mathbb R^n\). A point near a can be written:

\[
x=a+h,
\]

where h is a small displacement vector:

\[
h=(h_1,\ldots,h_n).
\]

The magnitude of the displacement is usually measured by the Euclidean norm:

\[
\|h\|_2=\sqrt{h_1^2+\cdots+h_n^2}.
\]

We want to describe \(f(a+h)-f(a)\) as \(\|h\|\) approaches 0.

### 1.4. What is linear approximation?

If f is differentiable at a, the change of the function near a is approximated by an expression linear in h:

\[
f(a+h)-f(a)\approx L(h),
\]

where L is a linear map. For a scalar function, L has the form of a dot product with a vector; for a vector-valued function, L is represented by a matrix.

The key point is that the error of the approximation must be smaller than first order relative to \(\|h\|\), rather than simply having the error approach 0.

## 2. Definition of total differentiability

### 2.1. Definition for scalar functions

Let \(f:\mathbb R^n\to\mathbb R\) and let a be a point in the open domain. The function f is totally differentiable at a if there exists a linear map:

\[
L:\mathbb R^n\rightarrow\mathbb R
\]

such that:

\[
\boxed{
f(a+h)=f(a)+L(h)+r(h),
}
\]

with the remainder satisfying:

\[
\boxed{
\lim_{h\to0}\frac{|r(h)|}{\|h\|}=0.
}
\]

We also write:

\[
r(h)=o(\|h\|).
\]

The map L is called the total derivative of f at a, denoted \(Df(a)\) or \(df_a\).

### 2.2. Definition for vector-valued functions

For \(F:\mathbb R^n\to\mathbb R^m\), F is differentiable at a if there exists a linear map:

\[
L:\mathbb R^n\rightarrow\mathbb R^m
\]

such that:

\[
\boxed{
F(a+h)=F(a)+L(h)+r(h),
\qquad
\frac{\|r(h)\|}{\|h\|}\to0.
}
\]

In finite-dimensional spaces, every linear map can be represented by matrix multiplication. Therefore there exists a matrix J such that:

\[
L(h)=Jh.
\]

The matrix J is precisely the Jacobian matrix at a.

### 2.3. Why is the remainder condition needed?

The condition:

\[
\frac{\|r(h)\|}{\|h\|}\to0
\]

means that when the displacement is sufficiently small, the error is significantly smaller than the magnitude of the displacement. Requiring only \(r(h)\to0\) is not enough, because continuity also gives a change approaching 0 without guaranteeing a good linear approximation.

For example, the function \(f(x)=|x|\) is continuous at 0 but does not have a single straight line describing its variation well from both sides there.

### 2.4. The total derivative is unique

If two linear maps L and M both satisfy the definition, then:

\[
\frac{\|(L-M)(h)\|}{\|h\|}\to0.
\]

Suppose we pick an arbitrary vector v and set \(h=tv\). With \(t\ne0\):

\[
\frac{\|(L-M)(tv)\|}{\|tv\|}
=\frac{|t|\|(L-M)(v)\|}{|t|\|v\|}
=\frac{\|(L-M)(v)\|}{\|v\|}.
\]

The right-hand side does not depend on t. Since the limit equals 0, we have \((L-M)(v)=0\). This holds for every v, so L=M.

Therefore the total derivative at a point, if it exists, is unique.

## 3. Jacobian matrix

### 3.1. Definition

For the function:

\[
F:\mathbb R^n\rightarrow\mathbb R^m,
\]

if the partial derivatives exist, the Jacobian matrix is written:

\[
\boxed{
J_F(a)=
\begin{bmatrix}
\dfrac{\partial f_1}{\partial x_1}&\cdots&
\dfrac{\partial f_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\dfrac{\partial f_m}{\partial x_1}&\cdots&
\dfrac{\partial f_m}{\partial x_n}
\end{bmatrix}_{x=a}.
}
\]

J has m rows and n columns.

Row i describes the first-order variation of output component \(f_i\); column j describes the first-order effect of input variable \(x_j\).

### 3.2. Total derivative via the Jacobian

If F is differentiable at a, then:

\[
\boxed{DF(a)(h)=J_F(a)h.}
\]

Therefore:

\[
F(a+h)=F(a)+J_F(a)h+o(\|h\|).
\]

This is the matrix form of multivariable linear approximation.

### 3.3. Scalar functions and the gradient

For \(f:\mathbb R^n\to\mathbb R\), the Jacobian has only one row:

\[
J_f(a)=
\begin{bmatrix}
\dfrac{\partial f}{\partial x_1}&
\cdots&
\dfrac{\partial f}{\partial x_n}
\end{bmatrix}.
\]

The gradient is usually written as a column vector:

\[
\boxed{
\nabla f(a)=
\begin{bmatrix}
\dfrac{\partial f}{\partial x_1}\\
\vdots\\
\dfrac{\partial f}{\partial x_n}
\end{bmatrix}_{x=a}.
}
\]

Therefore:

\[
Df(a)(h)=\nabla f(a)^Th
=\nabla f(a)\cdot h.
\]

### 3.4. Dimensions should be checked

If F maps from \(\mathbb R^3\) to \(\mathbb R^2\), the Jacobian has size \(2\times3\). When multiplying J by a displacement vector h having 3 components, the result has 2 components, matching the output dimension.

Checking dimensions helps avoid mixing up row and column order or using the wrong transpose.

## 4. Connection with partial derivatives

### 4.1. Partial derivatives measure variation along one axis

For \(f(x,y)\), the partial derivative with respect to x at \((a,b)\):

\[
f_x(a,b)=
\lim_{t\to0}
\frac{f(a+t,b)-f(a,b)}{t},
\]

if the limit exists.

Similarly:

\[
f_y(a,b)=
\lim_{t\to0}
\frac{f(a,b+t)-f(a,b)}{t}.
\]

Each partial derivative examines only one coordinate direction at a time.

### 4.2. Differentiability implies existence of partial derivatives

If f is totally differentiable at a, then all partial derivatives at a exist and the entries of the Jacobian are precisely those partial derivatives.

To see this, choose \(h=te_j\), where \(e_j\) is the unit vector along axis j. From the definition:

\[
f(a+te_j)=f(a)+tL(e_j)+o(|t|).
\]

Dividing by t and taking the limit:

\[
\frac{\partial f}{\partial x_j}(a)=L(e_j).
\]

These values determine the entire linear map L.

### 4.3. The converse does not hold

Having all partial derivatives exist at a is not enough to conclude that the function is differentiable at a. Partial derivatives only check variation along the coordinate axes, whereas differentiability requires a linear approximation that holds when approaching a along every direction.

We must check the remainder along every vector h, not only h lying on an axis.

### 4.4. Example having partial derivatives yet not continuous

Consider:

\[
f(x,y)=
\begin{cases}
\dfrac{x^2y}{x^4+y^2},&(x,y)\ne(0,0),\\[6pt]
0,&(x,y)=(0,0).
\end{cases}
\]

On the two coordinate axes:

\[
f(h,0)=0,\qquad f(0,k)=0.
\]

Therefore:

\[
f_x(0,0)=0,\qquad f_y(0,0)=0.
\]

However, along the curve \(y=x^2\), with \(x\ne0\):

\[
f(x,x^2)=
\frac{x^2x^2}{x^4+x^4}
=\frac12.
\]

As x approaches 0, the function value along the curve remains \(1/2\), while \(f(0,0)=0\). The function is not continuous at the origin, so it cannot be differentiable there.

This example shows that having all partial derivatives at a point still does not guarantee continuity, let alone differentiability.

### 4.5. Even having all directional derivatives exist is not enough

For the example above, consider a fixed direction \(v=(a,b)\). When \(b\ne0\):

\[
\begin{aligned}
D_vf(0,0)
&=\lim_{t\to0}\frac{f(ta,tb)-f(0,0)}{t}\\
&=\lim_{t\to0}
\frac{a^2b}{t^2a^4+b^2}\\
&=\frac{a^2}{b}.
\end{aligned}
\]

If \(b=0\), the directional derivative equals 0. These directional derivatives exist yet depend on v in a nonlinear way. A total derivative must be a linear map in the direction h. Therefore the function is still not differentiable at the origin.

## 5. Sufficient condition for differentiability

### 5.1. Theorem on continuous partial derivatives

A commonly used sufficient condition:

If the first-order partial derivatives of f exist in an open neighborhood of a and are continuous at a, then f is totally differentiable at a.

For vector-valued functions, applying this condition to each component implies that F is differentiable.

### 5.2. The class \(C^1\)

If first-order partial derivatives exist and are continuous on an open domain, we say the function belongs to class \(C^1\) on that domain.

We have:

\[
f\in C^1\Longrightarrow f\text{ is differentiable}.
\]

The converse does not hold in general: a function can be differentiable even if its partial derivatives are not continuous at that point.

### 5.3. Intuition of the proof

Consider a two-variable function and a change from \((a,b)\) to \((a+h,b+k)\). We can split the variation into two steps:

\[
\begin{aligned}
f(a+h,b+k)-f(a,b)
={}&[f(a+h,b+k)-f(a,b+k)]\\
&+[f(a,b+k)-f(a,b)].
\end{aligned}
\]

Applying the single-variable mean value theorem to each segment, the variation is expressed in terms of partial derivatives at points near \((a,b)\), multiplied by h or k.

If the partial derivatives are continuous at \((a,b)\), they are close to the values at that point when h,k are small. The remaining discrepancy divided by \(\sqrt{h^2+k^2}\) approaches 0. Therefore the main linear part is:

\[
f_x(a,b)h+f_y(a,b)k.
\]

### 5.4. How to use in exercises

For functions composed of polynomials, exponentials, trigonometric functions, and standard compositions, the partial derivatives are typically continuous on the domain. Then one can use the theorem above to conclude differentiability without directly computing the remainder limit.

At points with a zero denominator, radical boundaries, or piecewise definitions, one must carefully check the domain and the continuity of partial derivatives.

## 6. Linear approximation

### 6.1. General formula

If f is differentiable at a, the linear approximation of f near a is:

\[
\boxed{
L_f(x)=f(a)+\nabla f(a)^T(x-a).
}
\]

Here \(x-a\) is the displacement vector from the base point a to the point to be estimated.

For a vector-valued function F:

\[
\boxed{
L_F(x)=F(a)+J_F(a)(x-a).
}
\]

### 6.2. Two-variable form

For \(f(x,y)\) differentiable at \((a,b)\):

\[
\boxed{
\begin{aligned}
L(x,y)={}&f(a,b)\\
&+f_x(a,b)(x-a)\\
&+f_y(a,b)(y-b).
\end{aligned}
}
\]

This is the approximate linear plane for the graph z=f(x,y).

### 6.3. Geometric meaning

The graph of a two-variable function is a surface in three-dimensional space. If the function is differentiable at \((a,b)\), the plane:

\[
z=L(x,y)
\]

is the tangent plane in the sense of first-order approximation at the point \((a,b,f(a,b))\).

This plane has the same function value at the base point and the same slopes along both coordinate axes.

### 6.4. Example of computing an approximation

Given:

\[
f(x,y)=x^2+3xy+y^2
\]

and the point \(a=(1,-1)\).

Value at the point:

\[
f(1,-1)=1-3+1=-1.
\]

Partial derivatives:

\[
f_x=2x+3y,\qquad f_y=3x+2y.
\]

At \((1,-1)\):

\[
f_x(1,-1)=-1,\qquad f_y(1,-1)=1.
\]

Thus:

\[
\boxed{
L(x,y)=-1-(x-1)+(y+1).
}
\]

Simplifying:

\[
L(x,y)=-x+y+1.
\]

If we need to estimate at \((1.02,-0.97)\):

\[
L(1.02,-0.97)
=-1.02-0.97+1=-0.99.
\]

True value:

\[
f(1.02,-0.97)=1.02^2+3(1.02)(-0.97)+(-0.97)^2
=-0.9869.
\]

The absolute error equals \(0.0031\), which matches the second-order remainder:

\[
0.02^2+3(0.02)(0.03)+0.03^2=0.0031.
\]

The error is small compared to the function value and is of second order in the displacement.

### 6.5. Tangent plane

For \(z=f(x,y)\), the equation of the tangent plane at \((a,b,f(a,b))\):

\[
\boxed{
z-f(a,b)
=f_x(a,b)(x-a)+f_y(a,b)(y-b).
}
\]

If both partial derivatives equal 0, the tangent plane is horizontal. That point may be an extremum or a saddle point; a zero gradient alone is not enough to classify it.

## 7. Error of linear approximation

### 7.1. Remainder smaller than order one

Differentiability at a means:

\[
f(a+h)=f(a)+Df(a)h+r(h)
\]

with:

\[
\lim_{h\to0}\frac{|r(h)|}{\|h\|}=0.
\]

The notation \(r(h)=o(\|h\|)\) states that the error is smaller than first order.

### 7.2. Distinguishing \(o(\|h\|)\) and \(O(\|h\|^2)\)

If:

\[
r(h)=O(\|h\|^2),
\]

then there exist a constant C and a neighborhood of 0 such that:

\[
|r(h)|\leq C\|h\|^2.
\]

This is stronger than \(r(h)=o(\|h\|)\), because:

\[
\frac{C\|h\|^2}{\|h\|}=C\|h\|\to0.
\]

Differentiability only guarantees that the error is \(o(\|h\|)\), not necessarily \(O(\|h\|^2)\). To obtain a quadratic bound, one typically needs the assumption that second-order derivatives are bounded in a neighborhood.

### 7.3. Error bound from the Hessian

If f has continuous second-order derivatives on the segment connecting a and a+h, and the operator norm of the Hessian is bounded by M on that segment, then:

\[
\boxed{
|f(a+h)-f(a)-\nabla f(a)^Th|
\leq\frac{M}{2}\|h\|_2^2.
}
\]

This is a first-order Taylor remainder bound. It allows quantifying the reliability of the approximation.

### 7.4. Example with a quadratic function

With:

\[
f(x,y)=x^2+3xy+y^2
\]

at \((1,-1)\), set \(h=(h_1,h_2)\). We have:

\[
\begin{aligned}
f(1+h_1,-1+h_2)
={}&-1-h_1+h_2\\
&+h_1^2+3h_1h_2+h_2^2.
\end{aligned}
\]

The linear part is:

\[
-1-h_1+h_2,
\]

and the remainder is:

\[
r(h)=h_1^2+3h_1h_2+h_2^2.
\]

Since all terms are of degree two:

\[
r(h)=O(\|h\|_2^2).
\]

## 8. Directional derivatives and the gradient

### 8.1. Directional derivative

With a unit direction vector \(u\), the directional derivative of f at a is:

\[
D_uf(a)=
\lim_{t\to0}
\frac{f(a+tu)-f(a)}{t},
\]

if the limit exists.

If f is differentiable at a, substituting the differentiability expansion:

\[
f(a+tu)=f(a)+tDf(a)u+o(|t|).
\]

It follows that:

\[
\boxed{
D_uf(a)=\nabla f(a)^Tu.
}
\]

### 8.2. Direction of steepest ascent

By the Cauchy–Schwarz inequality:

\[
\nabla f(a)^Tu
\leq\|\nabla f(a)\|_2\|u\|_2.
\]

With \(\|u\|_2=1\), the maximum directional derivative is:

\[
\boxed{
\max_{\|u\|_2=1}D_uf(a)=\|\nabla f(a)\|_2.
}
\]

If the gradient is nonzero, the direction of steepest ascent is:

\[
u=\frac{\nabla f(a)}{\|\nabla f(a)\|_2}.
\]

The direction of steepest descent is the opposite direction.

### 8.3. Gradient perpendicular to contour lines

A contour line (level curve) of a two-variable function is defined by:

\[
f(x,y)=c.
\]

At a point where the gradient is nonzero, the gradient vector is perpendicular to the tangent of the contour line. This explains why the gradient points in the direction of steepest ascent and is commonly used in optimization algorithms.

## 9. Derivative of vector-valued functions

### 9.1. Vector linear approximation

With:

\[
F:\mathbb R^n\to\mathbb R^m,
\]

if F is differentiable at a:

\[
\boxed{
F(a+h)=F(a)+J_F(a)h+o(\|h\|).
}
\]

Each row of the Jacobian provides the linear approximation for one output component.

### 9.2. Example

Given:

\[
F(x,y)=
\begin{bmatrix}
x^2+y\\
xy
\end{bmatrix}.
\]

Jacobian:

\[
J_F(x,y)=
\begin{bmatrix}
2x&1\\
y&x
\end{bmatrix}.
\]

At \(a=(1,2)\):

\[
F(1,2)=
\begin{bmatrix}3\\2\end{bmatrix},
\qquad
J_F(1,2)=
\begin{bmatrix}
2&1\\
2&1
\end{bmatrix}.
\]

For a displacement \(h=(h_1,h_2)^T\), the approximation is:

\[
F(1+h_1,2+h_2)
\approx
\begin{bmatrix}3\\2\end{bmatrix}
+
\begin{bmatrix}
2&1\\
2&1
\end{bmatrix}
\begin{bmatrix}h_1\\h_2\end{bmatrix}.
\]

### 9.3. The derivative as a local transformation

The Jacobian matrix describes how a very small region around a is deformed to first order. It can:

- Stretch along some directions.
- Shrink along some directions.
- Rotate or reflect.
- Collapse some dimensions if the rank is not full.

The SVD of the Jacobian can accurately describe the scaling factors and corresponding directions.

## 10. The chain rule

### 10.1. Composite functions

Given:

\[
F:\mathbb R^n\to\mathbb R^m,\qquad
G:\mathbb R^m\to\mathbb R^p.
\]

If F is differentiable at a and G is differentiable at \(F(a)\), then the composite function \(G\circ F\) is differentiable at a and:

\[
\boxed{
D(G\circ F)(a)=DG(F(a))\,DF(a).
}
\]

In matrix form:

\[
\boxed{
J_{G\circ F}(a)
=J_G(F(a))J_F(a).
}
\]

The order of multiplication is very important: the Jacobian of G stands on the left, the Jacobian of F stands on the right.

### 10.2. Meaning

A small change h in the input is mapped by F to a change close to \(J_F(a)h\). Then G transforms this change into approximately:

\[
J_G(F(a))J_F(a)h.
\]

Therefore the derivative of the composite function is the product of the local linear maps in the exact order of application.

### 10.3. Example

Set:

\[
F(x,y)=
\begin{bmatrix}
x+y\\
xy
\end{bmatrix},
\qquad
G(u,v)=u^2+v.
\]

Composite function:

\[
H(x,y)=(x+y)^2+xy.
\]

We have:

\[
J_F(x,y)=
\begin{bmatrix}
1&1\\
y&x
\end{bmatrix},
\]

and:

\[
J_G(u,v)=
\begin{bmatrix}2u&1\end{bmatrix}.
\]

Substituting \(u=x+y\) and multiplying:

\[
\begin{aligned}
J_H(x,y)
&=
\begin{bmatrix}2(x+y)&1\end{bmatrix}
\begin{bmatrix}
1&1\\
y&x
\end{bmatrix}\\
&=
\begin{bmatrix}
2(x+y)+y&2(x+y)+x
\end{bmatrix}.
\end{aligned}
\]

Direct computation:

\[
H_x=2(x+y)+y,\qquad
H_y=2(x+y)+x,
\]

which gives the same result.

## 11. Linear approximation in computation

### 11.1. Propagation of input error

Suppose input x is measured with a small error \(\Delta x\). For a differentiable scalar function:

\[
\Delta f\approx\nabla f(x)^T\Delta x.
\]

Therefore:

\[
|\Delta f|
\lesssim\|\nabla f(x)\|_2\|\Delta x\|_2.
\]

A large gradient indicates that the output is sensitive to input error in certain directions.

### 11.2. Error propagation for vector-valued functions

For \(F:\mathbb R^n\to\mathbb R^m\):

\[
\Delta F\approx J_F(x)\Delta x.
\]

It follows that:

\[
\|\Delta F\|_2
\lesssim\|J_F(x)\|_2\|\Delta x\|_2.
\]

The spectral norm of the Jacobian is the maximum first-order error amplification factor.

### 11.3. Engineering example

A sensor measures two quantities x and y, and then software computes:

\[
f(x,y)=x^2+3xy+y^2.
\]

If the sensor has small errors \(\Delta x,\Delta y\), the approximate output change is:

\[
\Delta f\approx(2x+3y)\Delta x
+(3x+2y)\Delta y.
\]

The expression shows how each measurement error contributes to the output error at the current state.

## 12. Differentiability and continuity

### 12.1. Differentiability implies continuity

If f is differentiable at a:

\[
f(a+h)-f(a)=Df(a)h+o(\|h\|).
\]

Because a linear map is continuous in finite-dimensional space:

\[
\|Df(a)h\|\leq C\|h\|
\]

for a suitable constant C. As h approaches 0, both parts approach 0. Therefore:

\[
\boxed{
f\text{ is differentiable at }a
\Longrightarrow
f\text{ is continuous at }a.
}
\]

### 12.2. Continuity does not imply differentiability

The function:

\[
f(x)=|x|
\]

is continuous at 0 but not differentiable at 0 because the left derivative is -1 and the right derivative is 1.

Consider in two variables:

\[
g(x,y)=\sqrt{x^2+y^2}.
\]

g is continuous at the origin yet has no unique linear approximation satisfying the differentiability condition there.

### 12.3. Implication chain

Some relationships to remember:

\[
\text{differentiable}
\Longrightarrow
\text{continuous}
\Longrightarrow
\text{not necessarily differentiable}.
\]

Existence of partial derivatives at a point is not enough to conclude differentiability. Continuous partial derivatives in a neighborhood is a convenient sufficient condition.

## 13. Continuous differentiability and the classes \(C^k\)

### 13.1. Class \(C^1\)

A function belongs to \(C^1\) if its first-order partial derivatives exist and are continuous on an open domain. Then the function is differentiable at every point in the domain.

### 13.2. Class \(C^2\)

A function belongs to \(C^2\) if partial derivatives up to second order exist and are continuous. Then the Hessian can be used to describe curvature and construct a second-order Taylor expansion.

### 13.3. Class \(C^k\)

In general, \(C^k\) is the class of functions having continuous partial derivatives up to order k. These classes help state smoothness conditions for theorems and algorithms.

### 13.4. Smooth functions

A function belongs to \(C^\infty\) if it has continuous derivatives of all orders. Polynomials, exponential functions, and trigonometric functions are examples of smooth functions on appropriate domains.

## 14. Connection to multivariable Taylor expansion

### 14.1. First-order expansion

Differentiability is precisely the ability to approximate a function by a first-degree polynomial:

\[
f(a+h)=f(a)+\nabla f(a)^Th+o(\|h\|).
\]

This is the first-order Taylor expansion in the sense of a remainder smaller than first order.

### 14.2. Second-order expansion

If f has continuous second-order derivatives, we have:

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h+o(\|h\|^2),
}
\]

where \(H_f(a)\) is the Hessian matrix:

\[
H_f(a)=
\begin{bmatrix}
f_{x_1x_1}&\cdots&f_{x_1x_n}\\
\vdots&\ddots&\vdots\\
f_{x_nx_1}&\cdots&f_{x_nx_n}
\end{bmatrix}_{x=a}.
\]

### 14.3. Why is second order useful?

The first-order approximation only describes slope. The Hessian term describes curvature, helping evaluate:

- Whether the function increases or decreases along each direction.
- Whether a stationary point is a minimum, maximum, or saddle point.
- The magnitude of the linear approximation error.
- Update steps in second-order optimization algorithms.

## 15. Applications in computer science

### 15.1. Optimization and machine learning

A loss function typically depends on many parameters:

\[
J(\theta_1,\ldots,\theta_n).
\]

The gradient describes the direction of steepest ascent. To reduce the loss function, gradient descent updates:

\[
\boxed{
\theta_{k+1}=\theta_k-\eta\nabla J(\theta_k),
}
\]

with \(\eta>0\) as the learning rate.

Linear approximation helps explain why a small step in the negative gradient direction can decrease the function when the gradient is nonzero and the step is sufficiently small.

### 15.2. Backpropagation

A neural network is a composition of many vector-valued functions. The chain rule allows multiplying Jacobians layer by layer to compute the gradient of the loss function with respect to parameters.

Backpropagation is a way to organize this computation efficiently, avoiding explicitly forming and multiplying huge full Jacobians when only vector–Jacobian products are needed.

### 15.3. Computer graphics

Coordinate transformations, projections, and geometric deformations can be locally approximated using Jacobians. This is useful when computing normal directions, area variation, and texture mapping.

### 15.4. Physical simulation

In multivariable models, the total derivative shows how a small change in state affects the output. It is used in linearizing dynamical systems, stability analysis, and controller design.

### 15.5. Estimation and sensitivity

In statistics and data science, the Jacobian describes the sensitivity of predicted quantities with respect to parameters. It supports error approximation, covariance propagation, and assessing parameter identifiability.

## 16. Procedure for checking differentiability and forming approximations

When encountering a multivariable function:

1. **Determine the domain:** check whether the point under consideration lies in an open domain of the function.
2. **Compute partial derivatives:** form the gradient or Jacobian if the derivatives exist.
3. **Check the sufficient condition:** if partial derivatives are continuous near the point, one can conclude the function is differentiable.
4. **If the sufficient condition does not apply:** return to the definition, find a candidate linear map, and check the remainder.
5. **Write the approximation:** use \(f(a)+\nabla f(a)^T(x-a)\) or \(F(a)+J_F(a)(x-a)\).
6. **Estimate the error:** use the little-o remainder or a Hessian bound if second-order assumptions hold.
7. **Check dimensions:** ensure the Jacobian multiplies the displacement vector properly.
8. **Plug in a nearby point:** compare the approximation with the true value if computable.

One should not merely see that partial derivatives exist and immediately conclude differentiability. At special points, continuity and the remainder along all directions must be carefully checked.

## 17. Common mistakes

- **Equating partial derivatives with the total derivative:** partial derivatives only check coordinate directions.
- **Assuming having all partial derivatives is enough:** that does not guarantee the function is continuous or differentiable.
- **Checking along only a few paths:** differentiability requires the remainder limit to hold along every way of approaching the point.
- **Confusing directional derivatives with differentiability:** all directional derivatives may exist yet depend nonlinearly on direction.
- **Forgetting the remainder condition:** \(r(h)=o(\|h\|)\) is needed, not just \(r(h)\to0\).
- **Mixing up Jacobian dimensions:** a function from \(\mathbb R^n\) to \(\mathbb R^m\) has a Jacobian with m rows and n columns.
- **Confusing row and column gradients:** the common convention is a column gradient, while the Jacobian of a scalar function is the row transpose of the gradient.
- **Evaluating at the wrong point in the chain rule:** the Jacobian of the outer function must be evaluated at the output value of the inner function.
- **Reversing the Jacobian multiplication order:** \(J_G(F(a))J_F(a)\), not the reverse order.
- **Using the approximation far from the expansion point:** linear approximation is only guaranteed to be good when the displacement is sufficiently small.
- **Asserting the error is always quadratic:** differentiability only guarantees an \(o(\|h\|)\) remainder; a quadratic bound requires stronger assumptions.
- **Forgetting the expansion center:** \(x-a\), not x, must be used when expanding at a different from the origin.
- **Concluding a zero gradient is an extremum:** the Hessian or other conditions must also be examined.

## 18. Self-check

1. Define total differentiability at a point using the remainder.
2. Why can the linear map in the definition of differentiability be represented by a matrix?
3. What are the dimensions of the Jacobian of \(F:\mathbb R^n\to\mathbb R^m\)?
4. How does the gradient relate to the Jacobian of a scalar function?
5. What properties regarding partial derivatives and continuity does differentiability imply?
6. Why is the existence of partial derivatives not enough to conclude differentiability?
7. State a common sufficient condition for a function to be differentiable.
8. Write the linear approximation formula for a multivariable scalar function.
9. How does the directional derivative relate to the gradient when the function is differentiable?
10. State the chain rule for vector-valued functions.
11. Distinguish \(o(\|h\|)\) and \(O(\|h\|^2)\).
12. How is the Jacobian used in error propagation?
13. Why is linear approximation useful in gradient descent?
14. When should the Hessian be used to evaluate error?

**Suggested answers:**

1. There exists a linear map L such that \(f(a+h)=f(a)+L(h)+r(h)\) and \(r(h)/\|h\|\to0\).
2. In finite-dimensional space, every linear map has a matrix representation with respect to the chosen bases.
3. \(m\times n\).
4. The Jacobian is the row \(\nabla f(a)^T\) under the column gradient convention.
5. All partial derivatives exist and the function is continuous at the point.
6. Partial derivatives only check variation along axes, not the remainder along all directions.
7. First-order partial derivatives exist in a neighborhood and are continuous at the point.
8. \(L_f(x)=f(a)+\nabla f(a)^T(x-a)\).
9. \(D_uf(a)=\nabla f(a)^Tu\) with u as a unit direction.
10. \(J_{G\circ F}(a)=J_G(F(a))J_F(a)\).
11. \(o(\|h\|)\) requires the ratio to \(\|h\|\) to approach 0; \(O(\|h\|^2)\) bounds the error by a constant times the square of the displacement and is stronger.
12. \(\Delta F\approx J_F(x)\Delta x\).
13. The gradient gives the direction of steepest ascent; moving opposite to that direction with a sufficiently small step generally decreases the function.
14. When a second-order error bound is needed or to describe curvature and extremum conditions.

## 19. Connections to subsequent topics

Total differentiability is the condition for a multivariable function to have a unique local linear model. The total derivative is represented by the Jacobian; for scalar functions, the Jacobian relates directly to the gradient. Linear approximation shows that the output change is approximately the derivative times the input change, while the remainder must be smaller than first order.

These concepts form the foundation for the chain rule, Taylor expansions, multivariable optimization, backpropagation, sensitivity analysis, and system linearization. When applying them, one must distinguish the existence of partial derivatives from true differentiability, check matrix dimensions, and trust the approximation only in a region sufficiently close to the expansion point.
