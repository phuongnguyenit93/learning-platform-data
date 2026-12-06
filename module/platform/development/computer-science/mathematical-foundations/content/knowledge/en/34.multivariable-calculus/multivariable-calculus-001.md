# Multivariable functions and input spaces

## 1. When an outcome depends on multiple factors

In many real-world problems, a quantity does not depend on just one variable. The temperature at a location depends on three spatial coordinates; processing cost may depend on the number of requests and data size; the time to complete a task may depend on the number of computation steps, input volume, and allocated resources.

We describe these relationships using **multivariable functions**. The input is an ordered tuple of multiple components, while the output can be a number or a vector. The set of all valid inputs is called the **domain** or **input space**.

Properly identifying the input space is an important step in modeling. It tells us which combinations of values are meaningful, which constraints must be satisfied, and which inputs the function is allowed to receive.

## 2. Definition of a multivariable function

### 2.1. Function from an input space

Let \(D\) be a subset of \(\mathbb R^n\), and \(C\) be a subset of \(\mathbb R^m\). A function

\[
f:D\rightarrow C
\]

is a rule that assigns to each element \(\mathbf x\in D\) exactly one element \(f(\mathbf x)\in C\).

We often write the input as a column vector:

\[
\mathbf x=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}.
\]

Then:

- \(D\) is the **domain**, consisting of all allowed inputs.
- \(C\) is the **codomain**, the set containing the output values that the function is declared to take.
- \(f(\mathbf x)\) is the function value at input \(\mathbf x\).
- The **image** or actual range (*image/range*) is the set of outputs actually achieved:

\[
f(D)=\{f(\mathbf x):\mathbf x\in D\}\subseteq C.
\]

A key distinction: the codomain is specified when defining the function, whereas the image is determined by the values that the function actually produces.

### 2.2. Functions of two variables

A real-valued function of two variables typically has the form

\[
z=f(x,y),
\]

where the pair \((x,y)\) is the input and \(z\) is the output. The domain is a set \(D\subseteq\mathbb R^2\).

Example:

\[
f(x,y)=x^2+3xy-y^2.
\]

For the input \((1,2)\), we have

\[
f(1,2)=1^2+3(1)(2)-2^2=3.
\]

Each valid input pair gives exactly one output number. The function does not require the two variables to have the same value or the same units.

### 2.3. Functions of \(n\) variables

With \(n\) input variables:

\[
z=f(x_1,x_2,\ldots,x_n).
\]

We can view the tuple \((x_1,\ldots,x_n)\) as a point in the space \(\mathbb R^n\). Although it is hard to visualize intuitively when \(n\) is greater than three, the definition of a function remains completely the same as in the two-variable case.

For example, a cost function might take three inputs:

\[
C(q,s,t)=a q+b s+c t,
\]

where \(q\) is the number of requests, \(s\) is the average data size, and \(t\) is the running time. The coefficients \(a,b,c\) convert each factor into cost according to the chosen model.

## 3. Input space and domain

### 3.1. The domain is the set of valid inputs

The domain \(D\) may be all of \(\mathbb R^n\), or it may be only a part of that space. An algebraic expression gives us the rule for computing values, while the domain tells us which inputs are allowed to use that rule.

Example:

\[
f(x,y)=x+y
\]

can be defined on all of \(\mathbb R^2\). However, the function

\[
g(x,y)=\frac{1}{x+y-1}
\]

is undefined at points satisfying \(x+y=1\). The natural domain of \(g\) is

\[
D=\{(x,y)\in\mathbb R^2:x+y\ne1\}.
\]

The line \(x+y=1\) is excluded from the input plane.

### 3.2. Common conditions

When determining a domain in \(\mathbb R^n\), one must examine the conditions of the expression:

| Expression component | Real-valued condition |
|---|---|
| Denominator \(h(\mathbf x)\) | \(h(\mathbf x)\ne0\) |
| Square root \(\sqrt{h(\mathbf x)}\) | \(h(\mathbf x)\ge0\) |
| Logarithm \(\ln(h(\mathbf x))\) | \(h(\mathbf x)>0\) |
| \(\arcsin(h(\mathbf x))\), \(\arccos(h(\mathbf x))\) | \(-1\le h(\mathbf x)\le1\) |

If an expression has multiple conditions, the domain is the intersection of all sets satisfying those conditions.

### 3.3. Example of a disk domain

Consider

\[
f(x,y)=\sqrt{9-x^2-y^2}.
\]

For the square root to be meaningful in the real numbers, we need:

\[
9-x^2-y^2\ge0.
\]

It follows that:

\[
\boxed{D=\{(x,y)\in\mathbb R^2:x^2+y^2\le9\}.}
\]

The domain is the closed disk centered at the origin with radius 3, including the boundary.

At \((0,0)\), \(f(0,0)=3\). At the point \((3,0)\) on the boundary, \(f(3,0)=0\). The point \((4,0)\) lies outside the domain, so the function has no real value there.

### 3.4. Example of a domain above a parabola

Consider

\[
g(x,y)=\ln(y-x^2).
\]

The logarithm requires a positive argument:

\[
y-x^2>0.
\]

Therefore:

\[
\boxed{D=\{(x,y)\in\mathbb R^2:y>x^2\}.}
\]

The domain consists of the points lying above the parabola \(y=x^2\), not including the parabola itself.

### 3.5. A domain need not be a Cartesian product

Some functions have domains in product form:

\[
D=A_1\times A_2\times\cdots\times A_n.
\]

That means each coordinate can be chosen independently within its corresponding set. However, a domain can also contain constraints linking multiple coordinates.

For example, the closed disk:

\[
D=\{(x,y):x^2+y^2\le9\}
\]

is not a rectangle \(A\times B\). The values of \(x\) and \(y\) must work together to satisfy the joint inequality.

In practical modeling, this often appears when total resources are limited, when proportions must sum to 1, or when variables must obey a physical relation.

## 4. Codomain and image of a function

### 4.1. Codomain

In the notation \(f:D\rightarrow C\), the set \(C\) is the declared codomain. It describes the type or set of values to which the output belongs, but does not assert that every element of \(C\) is reached by the function.

Example:

\[
f:\mathbb R^2\rightarrow\mathbb R,\qquad
f(x,y)=x^2+y^2.
\]

The codomain is \(\mathbb R\), even though the function produces no negative numbers.

### 4.2. Image of a function

The image of \(f\) is the set

\[
f(D)=\{f(x,y):(x,y)\in D\}.
\]

For the example \(f(x,y)=x^2+y^2\), we have:

\[
\boxed{f(\mathbb R^2)=[0,\infty).}
\]

Indeed, the sum of two squares is nonnegative. Conversely, for every \(r\ge0\), choosing \((x,y)=(\sqrt r,0)\) gives \(f(x,y)=r\). Therefore every nonnegative number is achieved.

### 4.3. The image depends on the domain

The same expression can have different images when the domain changes. Consider

\[
f(x,y)=x^2+y^2.
\]

- If \(D=\mathbb R^2\), the image is \([0,\infty)\).
- If \(D=\{(x,y):x^2+y^2\le1\}\), the image is \([0,1]\).
- If \(D=\{(x,y):x^2+y^2=1\}\), the image is only \(\{1\}\).

Therefore, one cannot determine the image from the formula alone while ignoring the domain.

## 5. Scalar functions and vector-valued functions

### 5.1. Multivariable scalar functions

A function

\[
f:D\subseteq\mathbb R^n\rightarrow\mathbb R
\]

has multiple input components but only one real output. It is called a **multivariable scalar function**.

Examples:

- Temperature \(T(x,y,z)\) at a location with spatial coordinates \((x,y,z)\).
- Cost \(C(q,s)\) depending on the number of requests \(q\) and data size \(s\).
- Loss function \(L(w_1,\ldots,w_n)\) depending on the parameters of a machine learning model.

Scalar functions are commonly used to describe a measurable quantity or a criterion to be optimized.

### 5.2. Multivariable vector-valued functions

A function can return multiple components:

\[
\mathbf F:D\subseteq\mathbb R^n\rightarrow\mathbb R^m.
\]

We write:

\[
\mathbf F(\mathbf x)=
\begin{bmatrix}
f_1(\mathbf x)\\
f_2(\mathbf x)\\
\vdots\\
f_m(\mathbf x)
\end{bmatrix}.
\]

Each \(f_i\) is a scalar function on the same input domain. The output of \(\mathbf F\) is a vector with \(m\) components.

Example:

\[
\mathbf F(x,y)=(x+y,\ x-y).
\]

For input \((3,1)\):

\[
\mathbf F(3,1)=(4,2).
\]

This function maps a point in \(\mathbb R^2\) to a vector in \(\mathbb R^2\).

### 5.3. State model example

Suppose the input describes a working session:

\[
\mathbf x=(q,s,t),
\]

where \(q\) is the number of requests, \(s\) is the data size, and \(t\) is the session duration. An output function might simultaneously return CPU usage, memory usage, and latency:

\[
\mathbf F(q,s,t)=
\begin{bmatrix}
f_1(q,s,t)\\
f_2(q,s,t)\\
f_3(q,s,t)
\end{bmatrix}.
\]

The input domain must reflect valid values, such as \(q\ge0\), \(s\ge0\), \(t>0\). Each output component may have different units; units must be clearly stated when building the model.

## 6. Graphs of multivariable functions

### 6.1. Graph of a two-variable function

For a scalar function of two variables

\[
z=f(x,y),
\]

the graph is a set of points in \(\mathbb R^3\):

\[
\boxed{
G_f=\{(x,y,z)\in\mathbb R^3:
(x,y)\in D,\ z=f(x,y)\}.
}
\]

The input \((x,y)\) lies on the base plane, and the value \(z\) determines the height of the surface above each point in the domain.

Example:

\[
f(x,y)=x^2+y^2
\]

has a graph that is an upward-opening paraboloid. At the origin, the height is 0; moving away from the origin, the height increases.

### 6.2. Graphs of single-variable and multivariable functions

The dimension of the graph increases with the number of input variables:

| Function | Input space | Space containing the graph |
|---|---|---|
| \(y=f(x)\) | \(\mathbb R\) | \(\mathbb R^2\) |
| \(z=f(x,y)\) | \(\mathbb R^2\) | \(\mathbb R^3\) |
| \(w=f(x,y,z)\) | \(\mathbb R^3\) | \(\mathbb R^4\) |

The graph of a three-variable function cannot be drawn completely in ordinary three-dimensional space because it lies in \(\mathbb R^4\). When the dimension is higher, we often use slices, level surfaces, projections, or numerical representations instead of a direct drawing.

### 6.3. Level surfaces and contour lines

For a scalar function \(f:D\subseteq\mathbb R^n\rightarrow\mathbb R\), the level set at constant \(c\) is

\[
\boxed{L_c=\{\mathbf x\in D:f(\mathbf x)=c\}.}
\]

When \(n=2\), level sets are usually contour lines (level curves) on the input plane. Each curve connects points having the same function value.

For example, with \(f(x,y)=x^2+y^2\), the level set \(f(x,y)=4\) is the circle:

\[
x^2+y^2=4.
\]

This contour line represents all points 2 units from the origin and having the same function value equal to 4.

Level surfaces help visualize multivariable functions without needing to draw the entire graph. On topographic maps, contour lines represent equal elevation; in optimization, they represent inputs with the same objective function value.

## 7. Holding some variables fixed to investigate

One way to study a multivariable function is to fix some inputs and observe the change with respect to the remaining variables. For \(z=f(x,y)\):

- Fixing \(y=y_0\), we obtain a single-variable function \(z=f(x,y_0)\) in \(x\).
- Fixing \(x=x_0\), we obtain a single-variable function \(z=f(x_0,y)\) in \(y\).

The resulting curves are the intersections of the graph surface with the corresponding coordinate planes.

Example:

\[
f(x,y)=x^2+2y.
\]

If we fix \(y=1\), we have:

\[
z=x^2+2.
\]

If we fix \(x=2\), we have:

\[
z=4+2y.
\]

Examining individual slices helps understand the effect of each variable and prepares for the concept of partial derivatives in subsequent lessons.

## 8. Constrained inputs in practical models

The input space must often reflect the conditions of the problem, not just the algebraic conditions of the formula.

### 8.1. Nonnegativity constraints

Number of requests, file size, running time, and memory capacity are usually nonnegative. If a model uses variables \(q,s,t,m\), the input domain may include the conditions:

\[
q\ge0,\quad s\ge0,\quad t\ge0,\quad m\ge0.
\]

If \(t\) represents a duration that must be strictly positive, we use \(t>0\).

### 8.2. Total resource constraint

Suppose two processes use resources in proportions \(x,y\), and total resources do not exceed 1:

\[
D=\{(x,y):x\ge0,\ y\ge0,\ x+y\le1\}.
\]

This domain is a triangle in the plane. The pairs \((0,0)\), \((0,1)\), \((1,0)\) lie in the domain; the pair \((0.8,0.5)\) is invalid because the sum exceeds 1.

### 8.3. Proportion constraints

If \(p_1,\ldots,p_n\) are weights or probabilities, we often require:

\[
p_i\ge0,\qquad \sum_{i=1}^{n}p_i=1.
\]

The input space is then a simplex, i.e., a subset of \(\mathbb R^n\) constrained to sum to 1. The components cannot be chosen completely independently.

### 8.4. Constraints from data and business logic

A model may have an algebraic domain broader than the domain valid in business logic. For instance, a forecasting formula may be computable at \(q=-5\), but a negative number of requests is meaningless. When defining a domain, one must combine:

- Conditions for the mathematical expression to be meaningful.
- Physical or business conditions.
- The data range on which the model was built and validated.

A computable input is not necessarily a meaningful input in the model.

## 9. Comprehensive example: two-variable cost function

A service processes requests with two features:

- \(q\): number of requests in a time interval.
- \(s\): average data size per request.

Suppose the computational cost model is

\[
C(q,s)=2q+0.5qs.
\]

The natural input domain is

\[
D=\{(q,s)\in\mathbb R^2:q\ge0,\ s\ge0\}.
\]

If \(q\) represents a countable number of requests, its actual value is a nonnegative integer. When using calculus tools, we often extend \(q\) to nonnegative real values as a continuous approximation; this assumption should be stated explicitly when interpreting results.

The codomain can be chosen as \(\mathbb R\), while the actual image of the function on this domain is \([0,\infty)\), because both terms are nonnegative and the value 0 is attained at \(q=0\).

With \(q=100\) and \(s=4\):

\[
C(100,4)=2(100)+0.5(100)(4)=400.
\]

If the number of requests increases while data size is held constant, the cost changes with \(q\). If the number of requests is held constant and data size increases, the cost also changes. Both factors contribute together to a single output.

This example illustrates why it is necessary to view inputs as a point in a multidimensional space and define the valid domain before computing or optimizing.

## 10. How to read and define a multivariable function

When encountering a multivariable function model, identify in order:

1. **What are the inputs?** List each variable, its meaning, and its units.
2. **How many input dimensions are there?** \(n\) variables are represented by a point in \(\mathbb R^n\).
3. **What is the output?** A real number or a vector with multiple components.
4. **What is the domain?** Combine algebraic conditions with the constraints of the problem.
5. **What is the chosen codomain?** Specify the set containing the outputs.
6. **What is the actual image?** Find the output values that the function can attain on the given domain.
7. **How can it be represented geometrically?** Use a graph when the dimension is suitable, or use slices and level sets.
8. **Do the variables have coupled constraints?** Check conditions such as total resources, proportions, or physical relationships.

Explicitly stating these components helps avoid using the function outside its valid range and makes the model verifiable and interpretable.

## 11. Common misconceptions

1. **Confusing the number of variables with the number of outputs.** A two-variable function can return just one number; a vector-valued function can return multiple components.
2. **Confusing domain with codomain.** The domain contains inputs; the codomain contains allowed output values.
3. **Confusing codomain with image.** The image is the set of actually attained values and is only a subset of the codomain.
4. **Assuming the input domain is always all of \(\mathbb R^n\).** Roots, logarithms, denominators, and business constraints can exclude many points.
5. **Assuming input coordinates are independent.** Sum constraints or relationships between variables can prevent the domain from being a Cartesian product.
6. **Using 3D graphs for every multivariable function.** The graph of a three-variable function already lies in \(\mathbb R^4\); other representations must be used.
7. **Ignoring units.** A formula adding quantities with different units requires conversion factors or a clearly meaningful model.

## 12. Self-check exercises

**Exercise 1.** Given \(f(x,y)=x^2+2y\). Compute \(f(2,3)\).

\[
f(2,3)=2^2+2(3)=4+6=10.
\]

**Exercise 2.** Find the real domain of

\[
g(x,y)=\sqrt{16-x^2-y^2}.
\]

Nonnegativity condition under the square root:

\[
16-x^2-y^2\ge0.
\]

Thus:

\[
D=\{(x,y)\in\mathbb R^2:x^2+y^2\le16\},
\]

which is the closed disk centered at the origin with radius 4.

**Exercise 3.** Given \(h(x,y)=\ln(x-y)\). What is the domain?

The logarithm requires \(x-y>0\), so

\[
D=\{(x,y)\in\mathbb R^2:x>y\}.
\]

**Exercise 4.** Given \(f:\mathbb R^2\rightarrow\mathbb R\), \(f(x,y)=x^2+y^2\). What are the codomain and the image of the function?

The declared codomain is \(\mathbb R\). Because the sum of two squares is nonnegative and every \(r\ge0\) is attained at \((\sqrt r,0)\), the image is \([0,\infty)\).

**Exercise 5.** Given \(\mathbf F(x,y)=(x+y,2x-y)\). Compute \(\mathbf F(2,1)\) and state the input and output dimensions.

\[
\mathbf F(2,1)=(2+1,2(2)-1)=(3,3).
\]

The input has two components, so it belongs to \(\mathbb R^2\); the output has two components, so it belongs to \(\mathbb R^2\).

**Exercise 6.** A resource allocator has two proportions \(x,y\), with \(x,y\ge0\) and \(x+y\le1\). Does the point \((0.4,0.7)\) belong to the valid domain?

No, because \(0.4+0.7=1.1>1\). This point violates the total resource constraint.

**Exercise 7.** For \(f(x,y)=x^2+y^2\), describe the level set \(f(x,y)=9\).

\[
x^2+y^2=9
\]

is the circle centered at the origin with radius 3. Every point on the circle has the same function value equal to 9.

**Exercise 8.** Why cannot a function \(f(x,y,z)\) be fully represented by a surface in ordinary three-dimensional space?

The graph of the function consists of points \((x,y,z,w)\) with \(w=f(x,y,z)\), so it lies in four-dimensional space \(\mathbb R^4\). One can use slices, projections, or level surfaces to visualize it, but a three-dimensional figure cannot fully display all coordinates of the graph.

The exercises test evaluating function values, determining domains, distinguishing codomain from image, reading vector-valued functions, applying constraints, and geometric interpretation.
