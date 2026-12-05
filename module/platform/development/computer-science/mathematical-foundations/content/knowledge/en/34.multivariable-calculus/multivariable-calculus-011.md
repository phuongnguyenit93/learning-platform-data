# Multiple integrals and change of variables

In the **Multivariable Calculus** chapter, this lesson presents how to integrate over two-dimensional and three-dimensional domains, how to write multiple integrals as iterated integrals, and how to change coordinate systems to simplify calculations. When changing variables, we must transform simultaneously the integrand, the domain of integration, and the area or volume element. The Jacobian factor tells us by how many times the transformation locally stretches or shrinks area or volume. Polar, cylindrical, and spherical coordinate systems are particularly useful special cases when domains have circular or spherical symmetry.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; while developing the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Multiple integrals support computing probabilities over multidimensional spaces, mass and density, energy, volumes in graphics, as well as continuous models in machine learning and data science.

After this lesson, learners can:

- Interpret double integrals and triple integrals via Riemann sums.
- Describe integration domains using inequalities and integration limits.
- Write multiple integrals as iterated integrals.
- Apply Fubini's theorem when appropriate conditions are satisfied.
- Change the order of integration by re-describing the same domain.
- Set up a general change of variables and compute the Jacobian determinant.
- Explain why the area or volume element must be multiplied by the absolute value of the Jacobian.
- Use polar, cylindrical, and spherical coordinates to simplify domains and integrands.
- Compute areas, volumes, masses, and integrals over symmetric domains.
- Identify conditions and common mistakes when changing variables.

## 1. From single-variable integrals to multiple integrals

For a single-variable function, the definite integral accumulates function values over an interval. For a two-variable function `f(x,y)`, the double integral accumulates values over a planar domain `D`:

\[
\boxed{\iint_D f(x,y)\,dA.}
\]

Here `dA` is the area element. In Cartesian coordinates, we usually write `dA=dx\,dy` or `dy\,dx` depending on the order of integration.

If `f(x,y)\ge0`, the double integral can be understood as the volume of the solid lying above the domain `D` and below the surface `z=f(x,y)`. If the function has both positive and negative values, the integral is the signed volume: the part lying above the plane `z=0` contributes positively, and the part lying below contributes negatively.

Similarly, for a three-variable function `f(x,y,z)` over a spatial domain `E`:

\[
\boxed{\iiint_E f(x,y,z)\,dV,}
\]

where `dV` is the volume element, usually `dx\,dy\,dz` in Cartesian coordinates.

## 2. Riemann sums and the meaning of double integrals

Partition the domain `D` into small pieces `D_1,D_2,\ldots,D_n`. Choose a point `(x_i^*,y_i^*)` in each piece and let the area of the piece be `\Delta A_i`. The sum:

\[
\sum_{i=1}^{n} f(x_i^*,y_i^*)\,\Delta A_i
\]

estimates the total value of the function over the entire domain. As the largest size of the pieces approaches 0 and the limit exists, we obtain:

\[
\iint_D f(x,y)\,dA
=\lim_{\max \operatorname{diam}(D_i)\to0}
\sum_{i=1}^{n} f(x_i^*,y_i^*)\,\Delta A_i.
\]

If `f` is continuous on a closed and bounded domain `D` with a sufficiently nice boundary, the double integral exists.

### Common cases

- If `f(x,y)=1`, the integral equals the area of the domain:

  \[
  \iint_D 1\,dA=\operatorname{Area}(D).
  \]

- If `f(x,y)=\rho(x,y)` is mass density on a thin plate, the integral gives the total mass:

  \[
  M=\iint_D \rho(x,y)\,dA.
  \]

- If `f(x,y)` is a joint probability density, integrating over a domain gives the probability that the random variables fall into that domain.

## 3. Rectangular domains and iterated integrals

For a rectangular domain:

\[
D=[a,b]\times[c,d],
\]

the double integral of a continuous function can be computed as an iterated integral:

\[
\boxed{
\iint_D f(x,y)\,dA
=\int_a^b\left(\int_c^d f(x,y)\,dy\right)dx.
}
\]

We can also integrate in the reverse order:

\[
\iint_D f(x,y)\,dA
=\int_c^d\left(\int_a^b f(x,y)\,dx\right)dy.
\]

In the inner integral, the variable being integrated is treated as the variable of integration; the remaining variables are held fixed.

### Example

Compute:

\[
I=\int_0^2\int_0^1 (x+2y)\,dy\,dx.
\]

Inner integral with respect to `y`:

\[
\begin{aligned}
\int_0^1(x+2y)\,dy
&=[xy+y^2]_0^1\\
&=x+1.
\end{aligned}
\]

Next:

\[
I=\int_0^2(x+1)\,dx
=\left[\frac{x^2}{2}+x\right]_0^2=4.
\]

## 4. Type I and Type II domains

Not every domain is a rectangle. We often describe domains using dependent limits.

### Type I domain: limits of y depend on x

The domain has the form:

\[
D=\{(x,y):a\le x\le b,\ g_1(x)\le y\le g_2(x)\}.
\]

Integral:

\[
\boxed{
\iint_D f(x,y)\,dA
=\int_a^b\int_{g_1(x)}^{g_2(x)}
f(x,y)\,dy\,dx.
}
\]

We sweep the domain using vertical slices: fix `x` and let `y` run from the lower boundary to the upper boundary.

### Type II domain: limits of x depend on y

The domain has the form:

\[
D=\{(x,y):c\le y\le d,\ h_1(y)\le x\le h_2(y)\}.
\]

Integral:

\[
\boxed{
\iint_D f(x,y)\,dA
=\int_c^d\int_{h_1(y)}^{h_2(y)}
f(x,y)\,dx\,dy.
}
\]

We sweep the domain using horizontal slices: fix `y` and let `x` run from the left boundary to the right boundary.

A domain may be describable in both forms. Which form to choose depends on the shape of the domain and the integrand expression.

## 5. Changing the order of integration

Changing the order of integration means describing the same domain `D` using slices in another direction. One must not merely swap the symbols `dx` and `dy` while keeping the same limits; the boundaries of the domain must be re-determined.

### Triangular domain example

Given:

\[
D=\{(x,y):0\le x\le1,\ 0\le y\le x\}.
\]

Using vertical slices:

\[
\iint_D f(x,y)\,dA
=\int_0^1\int_0^x f(x,y)\,dy\,dx.
\]

To reverse the order, from the inequalities we have `0\le y\le x\le1`. With `y` fixed, `x` runs from `y` to 1. Therefore:

\[
\boxed{
\iint_D f(x,y)\,dA
=\int_0^1\int_y^1 f(x,y)\,dx\,dy.
}
\]

If we choose `f(x,y)=1`, both ways give the area:

\[
\int_0^1\int_0^x1\,dy\,dx
=\int_0^1x\,dx=\frac12,
\]

\[
\int_0^1\int_y^1 1\,dx\,dy
=\int_0^1(1-y)\,dy=\frac12.
\]

The results match because both integrals describe the same triangle.

## 6. Fubini's and Tonelli's theorems

**Fubini's theorem** allows converting a multiple integral into iterated integrals and swapping the order of integration when the function is absolutely integrable. For a continuous function on a closed rectangular domain, this condition is satisfied.

In the general case, if:

\[
\iint_D |f(x,y)|\,dA<\infty,
\]

then the corresponding iterated integrals exist in the appropriate sense and:

\[
\iint_D f(x,y)\,dA
=\int\left(\int f(x,y)\,dy\right)dx
=\int\left(\int f(x,y)\,dx\right)dy.
\]

**Tonelli's theorem** applies to nonnegative measurable functions: the order of integration can be swapped even when the integral value is infinite.

One should not mechanically apply Fubini's theorem to improper integrals whose positive and negative parts both diverge. In that case, swapping the order may change the result or make the expression undefined.

## 7. Triple integrals

For a spatial domain `E`, the triple integral:

\[
\iiint_E f(x,y,z)\,dV
\]

accumulates function values over small volume elements.

If the domain is a box:

\[
E=[a,b]\times[c,d]\times[e,g],
\]

we can write:

\[
\iiint_E f\,dV
=\int_a^b\int_c^d\int_e^g
f(x,y,z)\,dz\,dy\,dx
\]

under suitable integrability conditions. Other orders of integration can be chosen.

### Domains with dependent limits

For example, a domain lying below the surface `z=u(x,y)`, above the surface `z=l(x,y)`, and having projection `D` on the `xy`-plane:

\[
E=\{(x,y,z):(x,y)\in D,\ l(x,y)\le z\le u(x,y)\}.
\]

Then:

\[
\boxed{
\iiint_E f(x,y,z)\,dV
=\iint_D\int_{l(x,y)}^{u(x,y)}
f(x,y,z)\,dz\,dA.
}
\]

## 8. Multiple integrals in physics and probability problems

### Mass of a solid

If a three-dimensional solid has mass density `\rho(x,y,z)`:

\[
M=\iiint_E \rho(x,y,z)\,dV.
\]

If the density is constant `\rho_0`:

\[
M=\rho_0\operatorname{Volume}(E).
\]

### Center of mass of a thin plate

With density `\rho(x,y)` over domain `D`:

\[
M=\iint_D\rho(x,y)\,dA,
\]

\[
\bar x=\frac1M\iint_Dx\rho(x,y)\,dA,\qquad
\bar y=\frac1M\iint_Dy\rho(x,y)\,dA.
\]

### Joint probability

If `f_{X,Y}(x,y)` is a joint probability density:

\[
P((X,Y)\in D)=\iint_D f_{X,Y}(x,y)\,dA.
\]

Normalization condition:

\[
\iint_{\mathbb R^2}f_{X,Y}(x,y)\,dA=1.
\]

Expectation of a two-variable function `g(X,Y)`:

\[
E[g(X,Y)]
=\iint_{\mathbb R^2}g(x,y)f_{X,Y}(x,y)\,dA,
\]

when the expectation exists.

## 9. Why change variables?

In Cartesian coordinates, an integration domain may have curved boundaries or a complicated integrand expression. Changing variables helps:

- Turn curved domains into simpler rectangles, disks, or spheres.
- Turn an expression containing `x^2+y^2` into an expression depending only on radius.
- Separate variables in the integrand.
- Exploit symmetry of the domain.
- Bring the problem into coordinate systems matching its geometry.

However, changing variables must preserve the value of the integral. When coordinates change, the area or volume element also changes. The adjustment factor is precisely the absolute value of the Jacobian determinant.

## 10. Change of variables theorem in two dimensions

Suppose a transformation:

\[
T(u,v)=(x(u,v),y(u,v))
\]

maps a domain `U` in the `uv`-plane to a domain `D` in the `xy`-plane. If the transformation is differentiable, one-to-one on the domain under consideration, and has a nonzero Jacobian (except possibly on appropriate boundaries or sets of measure zero), then:

\[
\boxed{
\iint_D f(x,y)\,dx\,dy
=\iint_U f(x(u,v),y(u,v))
\,|J_T(u,v)|\,du\,dv.
}
\]

Where:

\[
\boxed{
J_T(u,v)=
\frac{\partial(x,y)}{\partial(u,v)}
=
\begin{vmatrix}
\dfrac{\partial x}{\partial u}
&
\dfrac{\partial x}{\partial v}\\[6pt]
\dfrac{\partial y}{\partial u}
&
\dfrac{\partial y}{\partial v}
\end{vmatrix}.
}
\]

Expanding:

\[
J_T=
\frac{\partial x}{\partial u}
\frac{\partial y}{\partial v}
-
\frac{\partial x}{\partial v}
\frac{\partial y}{\partial u}.
\]

We take the absolute value because area is always nonnegative, whereas the determinant can be negative when the transformation reverses orientation.

### Geometric meaning of the Jacobian

Consider a small rectangle with sides `du` and `dv` in the parameter plane. After the transformation, it becomes approximately a parallelogram in the `xy`-plane. The area of the parallelogram is approximately:

\[
dA=|J_T(u,v)|\,du\,dv.
\]

Therefore, the Jacobian is the local area scaling factor.

## 11. Derivative matrix and Jacobian determinant

The matrix:

\[
DT(u,v)=
\begin{bmatrix}
\partial x/\partial u&\partial x/\partial v\\
\partial y/\partial u&\partial y/\partial v
\end{bmatrix}
\]

is called the derivative matrix (or Jacobian matrix) of the transformation. Its determinant is the Jacobian.

If `J_T(u,v)=0` at a point, the derivative matrix is singular and the inverse function theorem does not guarantee the existence of a differentiable inverse in a neighborhood of that point. The transformation may collapse a direction to a lower dimension, so singular points must be examined separately.

A global change of variables requires checking one-to-oneness on the domain or splitting the domain into pieces on which the transformation is one-to-one. If a region in the parameter domain is mapped multiple times onto the same points, the integral may be overcounted.

## 12. Linear change of variables

A linear transformation in two dimensions has the form:

\[
\begin{bmatrix}x\\y\end{bmatrix}
=A\begin{bmatrix}u\\v\end{bmatrix},
\qquad
A=\begin{bmatrix}a&b\\c&d\end{bmatrix}.
\]

The Jacobian is:

\[
J_T=\det(A)=ad-bc.
\]

Therefore:

\[
dA=|\det(A)|\,du\,dv.
\]

If `A` is invertible, the unit square in the `uv`-plane is mapped to a parallelogram in the `xy`-plane with area `|\det(A)|`.

### Example: area of an ellipse

Consider the ellipse:

\[
\frac{x^2}{a^2}+\frac{y^2}{b^2}\le1,
\qquad a,b>0.
\]

Set:

\[
x=au,\qquad y=bv.
\]

The elliptical domain is mapped to the unit disk:

\[
u^2+v^2\le1.
\]

Jacobian:

\[
J_T=
\begin{vmatrix}
a&0\\
0&b
\end{vmatrix}
=ab.
\]

Area of the ellipse:

\[
\begin{aligned}
\operatorname{Area}(D)
&=\iint_{u^2+v^2\le1}ab\,du\,dv\\
&=ab\pi.
\end{aligned}
\]

Thus:

\[
\boxed{\operatorname{Area}(D)=\pi ab.}
\]

## 13. Polar coordinates

When the domain has the shape of a disk, annulus, or when the integrand depends on `x^2+y^2`, polar coordinates are usually simpler than Cartesian coordinates.

Coordinate transformation:

\[
\boxed{x=r\cos\theta,\qquad y=r\sin\theta.}
\]

Where:

- `r\ge0` is the distance from the point to the origin.
- `\theta` is the angle formed by the position vector with the positive `x`-axis.

We have:

\[
r=\sqrt{x^2+y^2},\qquad
\theta=\operatorname{atan2}(y,x).
\]

### Jacobian of polar coordinates

Derivative matrix:

\[
\begin{bmatrix}
\partial x/\partial r&\partial x/\partial\theta\\
\partial y/\partial r&\partial y/\partial\theta
\end{bmatrix}
=
\begin{bmatrix}
\cos\theta&-r\sin\theta\\
\sin\theta&r\cos\theta
\end{bmatrix}.
\]

Determinant:

\[
\begin{aligned}
J
&=r\cos^2\theta+r\sin^2\theta\\
&=r.
\end{aligned}
\]

Since `r\ge0`:

\[
\boxed{dA=r\,dr\,d\theta.}
\]

The factor `r` must not be omitted when changing from `dx\,dy` to `dr\,d\theta`.

### Circular domains

A disk of radius `R` centered at the origin has the description:

\[
0\le r\le R,\qquad0\le\theta\le2\pi.
\]

For a sector with angle `\alpha\le\theta\le\beta`:

\[
0\le r\le R,\qquad \alpha\le\theta\le\beta.
\]

For an annulus with inner radius `R_1` and outer radius `R_2`:

\[
R_1\le r\le R_2,\qquad0\le\theta\le2\pi.
\]

## 14. Example of integration in polar coordinates

Compute the integral:

\[
I=\iint_D(x^2+y^2)\,dA,
\]

where `D` is the disk of radius `R` centered at the origin.

In polar coordinates:

\[
x^2+y^2=r^2,\qquad dA=r\,dr\,d\theta.
\]

Therefore:

\[
\begin{aligned}
I
&=\int_0^{2\pi}\int_0^R r^2\cdot r\,dr\,d\theta\\
&=\int_0^{2\pi}\left[\frac{r^4}{4}\right]_0^R d\theta\\
&=\int_0^{2\pi}\frac{R^4}{4}\,d\theta\\
&=\boxed{\frac{\pi R^4}{2}.}
\end{aligned}
\]

If the Jacobian factor `r` is forgotten, the result will be wrong in both value and dimension.

### Example: area of a disk

Set `f(x,y)=1`:

\[
\begin{aligned}
\operatorname{Area}(D)
&=\int_0^{2\pi}\int_0^R r\,dr\,d\theta\\
&=2\pi\cdot\frac{R^2}{2}\\
&=\boxed{\pi R^2.}
\end{aligned}
\]

## 15. Three-dimensional integrals and the change of variables theorem

For a transformation:

\[
T(u,v,w)=(x(u,v,w),y(u,v,w),z(u,v,w)),
\]

the Jacobian is the determinant:

\[
\boxed{
J_T=
\frac{\partial(x,y,z)}{\partial(u,v,w)}
=
\begin{vmatrix}
x_u&x_v&x_w\\
y_u&y_v&y_w\\
z_u&z_v&z_w
\end{vmatrix}.
}
\]

The volume element transforms as:

\[
\boxed{dV=|J_T|\,du\,dv\,dw.}
\]

Therefore:

\[
\boxed{
\iiint_E f(x,y,z)\,dV
=\iiint_U f(T(u,v,w))|J_T|\,du\,dv\,dw.
}
\]

Differentiability, one-to-oneness, and nondegeneracy conditions apply analogously to the two-dimensional case.

## 16. Cylindrical coordinates

Cylindrical coordinates are the extension of polar coordinates to three-dimensional space:

\[
\boxed{x=r\cos\theta,\quad
y=r\sin\theta,\quad
z=z.}
\]

The first two coordinates describe position in the `xy`-plane; the `z` coordinate keeps the height unchanged.

Jacobian:

\[
J=
\begin{vmatrix}
\cos\theta&-r\sin\theta&0\\
\sin\theta&r\cos\theta&0\\
0&0&1
\end{vmatrix}
=r.
\]

Therefore:

\[
\boxed{dV=r\,dr\,d\theta\,dz.}
\]

Cylindrical coordinates are suitable for domains symmetric around an axis, such as cylinders, pipes, thick disks, or solids with circular cross-sections.

### Example: volume of a cylinder

A cylinder of radius `R` and height `H` has the domain:

\[
0\le r\le R,\quad
0\le\theta\le2\pi,\quad
0\le z\le H.
\]

Volume:

\[
\begin{aligned}
V
&=\int_0^H\int_0^{2\pi}\int_0^R
r\,dr\,d\theta\,dz\\
&=H\cdot2\pi\cdot\frac{R^2}{2}\\
&=\boxed{\pi R^2H.}
\end{aligned}
\]

## 17. Spherical coordinates

Spherical coordinates are suitable for domains symmetric around a point, such as spheres or spherical shells.

We use the convention:

- `\rho\ge0`: distance to the origin.
- `\theta`: azimuthal angle in the `xy`-plane, from the positive `x`-axis.
- `\phi`: polar angle measured from the positive `z`-axis, with `0\le\phi\le\pi`.

Coordinate transformation:

\[
\boxed{
\begin{aligned}
x&=\rho\sin\phi\cos\theta,\\
y&=\rho\sin\phi\sin\theta,\\
z&=\rho\cos\phi.
\end{aligned}
}
\]

Full angular domain:

\[
0\le\theta<2\pi,\qquad0\le\phi\le\pi.
\]

The Jacobian of the spherical coordinate transformation has absolute value:

\[
\boxed{|J|=\rho^2\sin\phi.}
\]

Therefore:

\[
\boxed{dV=\rho^2\sin\phi\,d\rho\,d\phi\,d\theta.}
\]

The factor `\rho^2\sin\phi` reflects how spherical surface area grows with the square of the radius and arc length scales along the polar angle.

Some texts swap the roles of the symbols `\theta` and `\phi`. When using spherical coordinate formulas, check the angle convention before applying the Jacobian.

## 18. Example: volume of a sphere using spherical coordinates

Consider the solid ball of radius `R` centered at the origin:

\[
x^2+y^2+z^2\le R^2.
\]

In spherical coordinates, the domain becomes:

\[
0\le\rho\le R,\quad
0\le\phi\le\pi,\quad
0\le\theta\le2\pi.
\]

Volume:

\[
\begin{aligned}
V
&=\int_0^{2\pi}\int_0^\pi\int_0^R
\rho^2\sin\phi\,d\rho\,d\phi\,d\theta\\
&=\left[\frac{\rho^3}{3}\right]_0^R
\left[-\cos\phi\right]_0^\pi
[\,\theta\,]_0^{2\pi}\\
&=\frac{R^3}{3}\cdot2\cdot2\pi\\
&=\boxed{\frac{4\pi R^3}{3}.}
\end{aligned}
\]

Spherical coordinates turn the spherical domain into a box in the variables `\rho`, `\phi`, `\theta`, making the integration limits simple.

## 19. Comparison of Cartesian, polar, cylindrical, and spherical coordinates

| Coordinate system | Transformation | Area/volume element | Suitable domains |
|---|---|---|---|
| 2D Cartesian | `x,y` | `dx\,dy` | Rectangles, domains with simple function limits |
| 2D Polar | `x=r\cos\theta`, `y=r\sin\theta` | `r\,dr\,d\theta` | Disks, annuli, sectors |
| 3D Cartesian | `x,y,z` | `dx\,dy\,dz` | Boxes, domains with simple Cartesian limits |
| Cylindrical | `x=r\cos\theta`, `y=r\sin\theta`, `z=z` | `r\,dr\,d\theta\,dz` | Cylinders, symmetry around an axis |
| Spherical | `\rho,\phi,\theta` | `\rho^2\sin\phi\,d\rho\,d\phi\,d\theta` | Spheres, spherical shells, central symmetry |

Choose the coordinate system based on the shape of the domain and the integrand expression. Not every circular domain requires polar coordinates; sometimes Cartesian coordinates still allow simpler computation.

## 20. Example: integral over an annular domain

Given the domain:

\[
D=\{(x,y):R_1^2\le x^2+y^2\le R_2^2\},
\qquad0\le R_1<R_2.
\]

Compute:

\[
I=\iint_D (x^2+y^2)\,dA.
\]

Both the domain and function have circular symmetry, so use polar coordinates:

\[
R_1\le r\le R_2,\qquad0\le\theta\le2\pi.
\]

We have:

\[
\begin{aligned}
I
&=\int_0^{2\pi}\int_{R_1}^{R_2}r^2\cdot r\,dr\,d\theta\\
&=2\pi\left[\frac{r^4}{4}\right]_{R_1}^{R_2}\\
&=\boxed{\frac{\pi}{2}(R_2^4-R_1^4).}
\end{aligned}
\]

## 21. Changing variables to separate an integral

A suitable change of variables can turn a complicated expression into a product of functions of individual variables.

For example, if after changing variables we have:

\[
f(x(u,v),y(u,v))|J_T(u,v)|
=g(u)h(v)
\]

and the new domain is a rectangle `U=[a,b]\times[c,d]`, then:

\[
\begin{aligned}
\iint_Ug(u)h(v)\,du\,dv
&=\left(\int_a^b g(u)\,du\right)
\left(\int_c^d h(v)\,dv\right),
\end{aligned}
\]

when the integrals exist. Separating variables reduces a multiple integral into independent single-variable integrals.

However, one may only separate when both the domain and the integrand genuinely factor by variables. One cannot separate an integral over a triangular domain into a product of two independent integrals if the limits of one variable depend on the other variable.

## 22. General change of variables in three dimensions and local volume

A three-dimensional transformation has derivative matrix:

\[
DT=
\begin{bmatrix}
x_u&x_v&x_w\\
y_u&y_v&y_w\\
z_u&z_v&z_w
\end{bmatrix}.
\]

The columns of the matrix represent the three tangent vectors of the image when varying `u`, `v`, `w` respectively. The volume of the parallelepiped formed by those three vectors equals the absolute value of the determinant:

\[
dV=|\det(DT)|\,du\,dv\,dw.
\]

This is the three-dimensional version of the area scaling factor. In `n` dimensions, the absolute value of the Jacobian determinant continues to describe the `n`-dimensional volume scaling factor.

## 23. Conditions and limitations of change of variables

When using the change of variables theorem, pay attention to:

1. The transformation must be sufficiently smooth on the domain under consideration (typically continuously differentiable).
2. The transformation must be one-to-one on the domain, or the domain must be partitioned into one-to-one pieces.
3. The Jacobian must not be 0 in the interior region essential for the change of variables; singular points on the boundary can be handled separately if they have measure zero and the integral is appropriate.
4. The new domain must be described accurately, without omitting or double-counting.
5. The absolute value of the Jacobian must be used in area or volume integrals.
6. The transformed integrand must properly substitute `x=x(u,v)` and `y=y(u,v)` (or the three corresponding variables).

With polar coordinates, the angle at the origin is not uniquely defined and the Jacobian equals 0 at `r=0`. This does not break integration over a disk because the origin is a point of area zero; the domain can be handled by limits or by excluding that point from the interior.

With spherical coordinates, the azimuthal angle is undefined at the two poles and angles are meaningless at the origin. These degenerate sets have volume zero; the Jacobian formula still allows integrating over an ordinary ball.

## 24. Procedure for solving multiple integral problems

When given a double or triple integral problem, follow these steps:

1. **Identify the quantity:** area, volume, mass, probability, or expectation.
2. **Describe the domain:** express the domain via a sketch, inequalities, or limits.
3. **Choose the coordinate system:** use Cartesian, polar, cylindrical, or spherical coordinates based on symmetry and domain boundaries.
4. **If using iterated integration:** choose an integration order that makes limits simple and expressions easy to compute.
5. **If changing variables:** explicitly write the transformation and the corresponding parameter domain.
6. **Compute the Jacobian:** form the derivative matrix and compute its determinant.
7. **Transform the measure element:** replace `dA` with `|J|du\,dv`, or `dV` with `|J|du\,dv\,dw`.
8. **Substitute into the function:** express the entire integrand in terms of the new variables.
9. **Evaluate the integral:** perform iterated integration in the chosen order.
10. **Check the result:** verify whether the sign, units, domain, and symmetry cases are reasonable.

Before concluding, ask yourself:

- Do the integration limits accurately describe the entire domain and only once?
- Does the order of integration match the description of the domain?
- Are the conditions to use Fubini or Tonelli satisfied?
- Is the change of variables one-to-one on the domain under consideration?
- Has the Jacobian been computed in the right variable order and wrapped in absolute value?
- Have the function, the domain, and the area/volume element all been transformed?
- Does the result match a simple geometric case as a check?

## 25. Common mistakes

| Mistake | Why it is wrong or insufficient | How to fix |
|---|---|---|
| Swapping `dx`, `dy` while keeping old limits | Old limits may describe slices in the other direction and are no longer valid | Sketch or rewrite the domain before changing order |
| Forgetting the area/volume element | The integral no longer accumulates geometric size properly | Write `dA`, `dV` immediately when setting up the integral |
| Using Fubini on improper integrals not absolutely convergent | Swapping the order may be invalid | Check absolute integrability or Tonelli's conditions |
| Forgetting the Jacobian when changing variables | The transformation has stretched or shrunk area/volume | Compute the derivative determinant before integrating |
| Using a signed Jacobian in area integrals | Orientation reversal can make the determinant negative even though area is nonnegative | Use `|J|` |
| Transforming only the integrand without changing the domain | The limits still belong to the old coordinate system | Convert the entire domain to the new variables |
| Using the wrong spherical coordinate formula | Angle conventions can differ across textbooks | Clearly write angle definitions before computing the Jacobian |
| Omitting the factor `r` in polar or cylindrical coordinates | Area and volume are miscalculated | Use `dA=r\,dr\,d\theta`, `dV=r\,dr\,d\theta\,dz` |
| Omitting the factor `\rho^2\sin\phi` in spherical coordinates | Volume element is incorrect | Use `dV=\rho^2\sin\phi\,d\rho\,d\phi\,d\theta` under the stated convention |
| Letting a transformation cover a region multiple times | The integral is overcounted | Check one-to-oneness or partition the domain |
| Choosing an unsuitable coordinate system | Limits and expressions may become more complex | Choose coordinates according to symmetry and domain boundaries |

## 26. Applications in computer science

### Multivariate probability densities

A probability model for multiple features often uses a joint density `f(x_1,\ldots,x_n)`. Integrating over a domain gives probability, while integrating over the entire domain checks normalization. Change of variables helps compute probabilities after a data transformation or switch to variables with more convenient structure.

### Graphics and computational geometry

Computing solid volume, mass, center of mass, or accumulated quantities over spatial regions often leads to triple integrals. Cylindrical and spherical coordinates are suited to objects with circular or spherical symmetry.

### Machine learning

Latent-variable models, generative models, and probabilistic inference may require transforming continuous random variables. The Jacobian appears when transforming probability densities through an invertible mapping. This is the mathematical basis of normalizing flows (*normalizing flows*).

### Signal processing and simulation

Energy, accumulated power, or density over spatial domains can be computed using multiple integrals. Choosing appropriate coordinates helps reduce computational cost and exploit symmetry.

## 27. Key takeaways

- Double integrals accumulate a function over a planar domain; triple integrals accumulate a function over a spatial domain.
- Iterated integrals are a way to compute multiple integrals variable by variable when appropriate conditions are satisfied.
- Fubini's theorem allows changing integration order when the function is absolutely integrable; Tonelli applies to nonnegative functions.
- Changing the order of integration requires re-describing the domain and limits, not merely swapping `dx` with `dy`.
- A general change of variables transforms the area/volume element by the absolute value of the Jacobian determinant.
- In two dimensions, `dA=|J|du\,dv`; in three dimensions, `dV=|J|du\,dv\,dw`.
- Polar coordinates: `x=r\cos\theta`, `y=r\sin\theta`, `dA=r\,dr\,d\theta`.
- Cylindrical coordinates: `dV=r\,dr\,d\theta\,dz`.
- Spherical coordinates under polar angle convention `\phi`: `dV=\rho^2\sin\phi\,d\rho\,d\phi\,d\theta`.
- When changing variables, the function, domain, and measure element must all be transformed simultaneously.
- Checking one-to-oneness, the Jacobian, limits, and units helps avoid undercounting or double-counting.
- Multiple integrals and Jacobians have applications in probability, machine learning, graphics, simulation, and signal processing.
