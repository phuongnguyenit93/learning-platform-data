# Checking edge cases, units, and sensitivity

A mathematical model can be correct for ordinary values and still give wrong results when inputs are near a limit, when units are mixed up, or when a very small change in the data causes a large fluctuation in the output. Therefore, checking a model is not just plugging a few values into a formula. We need to actively look for **edge cases**, verify **units of measurement**, and evaluate the **sensitivity** of the result to the inputs.

These three tasks are closely linked. Edge cases show where the model works and where it may break; unit analysis helps detect formulas that are wrong in dimension; sensitivity analysis shows how reliable the result is when the data have errors or change. They are especially important when a model is turned into an algorithm in computer science.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. These checking techniques train the ability to reason about correctness, model problems with symbols, and evaluate the limits of computational results.

## 1. From a model to the questions that need checking

A model usually has the form:

\[
y=f(x_1,x_2,\ldots,x_n;\boldsymbol\theta),
\]

where:

- \(x_i\) are the input data.
- \(\boldsymbol\theta\) are the parameters of the model.
- \(y\) is the output to be predicted or computed.
- The domain specifies which input tuples the model accepts.

When evaluating a model, at least four questions need to be answered:

1. **Valid domain:** which values are allowed? Are there any values that make the expression undefined or cause numeric overflow?
2. **Edge cases:** does the model properly handle minimum, maximum, zero, empty, unit, or degenerate-structure values?
3. **Unit consistency:** do both sides of an equation have the same dimension? Are additions combining the same kind of quantity?
4. **Sensitivity:** how much change in the output does a small perturbation in the inputs or parameters cause?

A model can pass ordinary examples yet fail one of the questions above. Systematic checking helps uncover bugs that are hard to see by random testing.

## 2. What is an edge case?

An **edge case** (or boundary case) is an input that lies at, near, or just outside an important boundary of the valid domain or data structure.

Common boundaries:

- Minimum and maximum allowed values.
- Zero, the smallest negative number, a very small positive number.
- Empty set, single-element list, maximum-size list.
- Zero matrix, degenerate matrix, low-rank matrix.
- Two equal or nearly equal values.
- A point lying right on a geometric boundary.
- The start or end time of an interval.
- Integers close to representation limits.
- Values that make a denominator zero, a logarithm have a non-positive argument, or a square root have a negative expression.

An edge case is not necessarily an invalid input. For example, \(n=0\) can be a valid size of an empty dataset; \(x=0\) can be a meaningful physical value. The model must clearly define which values are valid, which values are rejected, and what result should be returned in each case.

### Distinguishing valid boundaries from out-of-domain values

Suppose a function takes a ratio \(p\) with:

\[
0\leq p\leq1.
\]

The points:

- \(p=0\): lower boundary, still valid.
- \(p=1\): upper boundary, still valid.
- \(p=-0,01\): out of domain.
- \(p=1,01\): out of domain.

If we only test a value in the middle of the interval, such as \(p=0,5\), we do not yet know whether the program handles the boundaries properly.

## 3. Partitioning the input domain to design tests

One way to organize testing is to divide the input domain into equivalence classes. Values in the same class are expected to follow the same processing branch or share the same relevant property.

For example, a function validating an age in the range from 0 to 120 can partition the domain as:

| Input class | Example | Expected result |
|---|---:|---|
| Below lower boundary | \(-1\) | Reject |
| Exact lower boundary | \(0\) | Accept |
| Interior | \(35\) | Accept |
| Exact upper boundary | \(120\) | Accept |
| Above upper boundary | \(121\) | Reject |
| Not an integer per specification | \(35,5\) | Reject or handle per specification |

From each class, choose one or more representative values. For boundaries, test at least:

\[
b-\varepsilon,\qquad b,\qquad b+\varepsilon,
\]

where \(b\) is the boundary and \(\varepsilon\) is a small step suitable for the data type, unit, and precision of the system.

For integers, instead of using an arbitrary \(\varepsilon\), one usually tests \(b-1,b,b+1\). For floating-point numbers, attention must be paid to the closest representable values on both sides of the boundary.

## 4. Groups of edge cases to consider

There is no fixed list that applies to every model, but the following groups are a useful starting point.

### Empty values and small sizes

- Empty dataset.
- Single-element list.
- Matrix with one row or one column.
- Empty string and single-character string.
- Graph with no edges or only one vertex.

These cases often expose bugs that assume there are always at least two elements, that a first element always exists, or that division by the number of elements is always valid.

### Zero values and signs

- Input equal to 0.
- Very small positive number.
- Very small negative number.
- Sign flip of the input.
- Negative zero in floating-point arithmetic when relevant.

For example, the ratio formula:

\[
r=\frac{a-b}{b}
\]

is undefined when \(b=0\). If \(b\) can be close to 0, the result can also become very large and sensitive to error.

### Extremely large and extremely small values

Test values close to data type limits, such as signed 32-bit integers:

\[
-2^{31}\leq n\leq2^{31}-1.
\]

Addition or multiplication can cause integer overflow if the result exceeds the limit. For floating-point numbers, consider overflow, underflow, infinity, and NaN.

### Coincident and nearly coincident values

Sorting, classification, intersection-finding, and equation-solving algorithms may have special branches when two values are equal or nearly equal. For example, two coincident points can make a direction vector zero; two nearly parallel lines can cause the computed intersection point to be very far away.

### Degenerate structures

In linear algebra and geometry, test:

- Matrix with a zero row or zero column.
- Matrix with linearly dependent rows.
- Triangle with zero area because three points are collinear.
- Polygon with a zero-length edge.
- Vector with zero norm.

These cases often invalidate formulas containing division, normalization, or inversion.

## 5. Values near thresholds and floating-point discrepancies

In numerical computation, testing right at the threshold is not enough. One must test the closest representable values on both sides of the threshold.

For example, a program accepts a point if:

\[
f(x)\leq\tau.
\]

If the computed result is \(\tau\) plus a very small rounding error, the comparison may send the point to the reject branch even though the exact mathematical value lies right on the boundary.

One should not arbitrarily replace every equality comparison with an approximate condition. The comparison method must match the meaning of the quantity:

- For exact integer counts, equality comparison is usually appropriate.
- For experimental measurements, use a tolerance based on instrument precision.
- For floating-point numbers, use an absolute, relative, or combined tolerance.

An approximate equality check rule typically has the form:

\[
|a-b|\leq \text{atol}+\text{rtol}\cdot\max(|a|,|b|),
\]

where atol is the absolute tolerance and rtol is the relative tolerance. Both tolerances must be chosen according to the unit and scale of the quantity.

## 6. Checking units of measurement

An equation can be algebraically valid in form yet physically wrong if the units are incompatible.

**Dimensional analysis** checks the physical quantity type of each term, independent of specific numerical values.

For example:

\[
\text{distance}=\text{speed}\times\text{time}.
\]

If speed is measured in km/h and time is measured in hours, the result has units of km. But if time is provided in seconds without conversion, the multiplication will be wrong in units.

### Base dimensions

In the SI system, the common base dimensions are:

| Quantity | Dimension symbol | SI unit |
|---|---|---|
| Length | \(L\) | meter (m) |
| Mass | \(M\) | kilogram (kg) |
| Time | \(T\) | second (s) |
| Electric current | \(I\) | ampere (A) |
| Thermodynamic temperature | \(\Theta\) | kelvin (K) |
| Amount of substance | \(N\) | mole (mol) |
| Luminous intensity | \(J\) | candela (cd) |

A derived quantity is expressed as a product of powers of base dimensions. For example, speed has dimension:

\[
[v]=LT^{-1}.
\]

Acceleration:

\[
[a]=LT^{-2}.
\]

Force:

\[
[F]=MLT^{-2}.
\]

## 7. Dimensional homogeneity rule

In a meaningful physical equation, terms being added or subtracted must have the same dimension. Both sides of the equation must also have the same dimension.

For example, the formula:

\[
s=v_0t+\frac12at^2
\]

has terms:

\[
[s]=L,
\]

\[
[v_0t]=(LT^{-1})T=L,
\]

\[
[at^2]=(LT^{-2})T^2=L.
\]

Therefore, the equation is dimensionally homogeneous.

Conversely, the expression:

\[
s=v_0+t
\]

is dimensionally invalid if \(v_0\) is velocity and \(t\) is time, because \(LT^{-1}\) cannot be added to \(T\).

Dimensional analysis is a necessary check, but not sufficient to prove a formula correct. Two different formulas can still share the same dimension; one must also check assumptions, initial conditions, and experimental data.

## 8. Controlled unit conversion

Unit conversion should be performed using conversion factors that carry dimensions. For example:

\[
1\text{ km}=1000\text{ m},
\qquad
1\text{ h}=3600\text{ s}.
\]

Speed \(72\text{ km/h}\) converted to m/s:

\[
72\frac{\text{km}}{\text{h}}
\times
\frac{1000\text{ m}}{1\text{ km}}
\times
\frac{1\text{ h}}{3600\text{ s}}
=20\text{ m/s}.
\]

The units km and h cancel out, leaving m/s.

### Converting area and volume units

The conversion factor itself must be raised to the power:

\[
1\text{ cm}=10^{-2}\text{ m}
\]

so:

\[
1\text{ cm}^2=10^{-4}\text{ m}^2,
\qquad
1\text{ cm}^3=10^{-6}\text{ m}^3.
\]

A common mistake is using the length conversion factor for area or volume while forgetting to square or cube it.

### Temperature as a case requiring care

Converting from degrees Celsius to kelvin is an offset addition:

\[
T_K=T_{^\circ C}+273,15.
\]

Converting a temperature difference gives:

\[
\Delta T_K=\Delta T_{^\circ C}.
\]

Therefore, one must not apply the absolute temperature conversion formula like a simple multiplication to every temperature quantity.

## 9. Dimensionless quantities and normalization

A dimensionless quantity is a quantity in which all base dimensions cancel out. For example, the ratio:

\[
\frac{\text{first length}}{\text{second length}}
\]

is dimensionless if both have the same unit.

Dimensionless ratios are useful when comparing systems at different scales. In computation, normalizing variables also helps bring quantities with vastly different scales into a manageable range of values.

For example, if \(x\) has a domain from \(10^6\) to \(10^7\), while \(y\) has a domain from \(10^{-4}\) to \(10^{-3}\), an optimization algorithm may struggle due to the scale disparity. We can define dimensionless variables:

\[
\widetilde x=\frac{x}{10^6},
\qquad
\widetilde y=\frac{y}{10^{-4}}.
\]

The normalization must be properly reversed when interpreting the solution in the original units.

## 10. Sensitivity of a function

Sensitivity describes how much the output changes when the input changes. For a single-variable function:

\[
y=f(x),
\]

the derivative:

\[
f'(x)=\frac{dy}{dx}
\]

measures the local rate of change of \(y\) with respect to \(x\).

For a small perturbation \(\Delta x\), if the function is differentiable:

\[
\boxed{
\Delta y\approx f'(x)\Delta x.
}
\]

Hence:

\[
|\Delta y|\approx|f'(x)|\,|\Delta x|.
\]

A derivative with large magnitude indicates that the output is sensitive to absolute changes in the input at the point under consideration.

### Example

Given:

\[
f(x)=x^2.
\]

Derivative:

\[
f'(x)=2x.
\]

At \(x=1\), the local sensitivity is 2. At \(x=100\), the sensitivity is 200. The same small absolute change in \(x\) produces a larger absolute change in \(f\) in the region \(x=100\).

However, comparing sensitivity solely by the absolute derivative can be misleading if the input units or scales differ.

## 11. Relative sensitivity and condition number

To compare sensitivity independently of units, we consider relative changes:

\[
\frac{|\Delta y|}{|y|}
\quad\text{and}\quad
\frac{|\Delta x|}{|x|}.
\]

For \(x\neq0\), \(f(x)\neq0\), the local relative condition number of a single-variable function is:

\[
\boxed{
\kappa_f(x)=
\left|\frac{x f'(x)}{f(x)}\right|.
}
\]

In the small-perturbation limit:

\[
\frac{|\Delta f|}{|f(x)|}
\approx
\kappa_f(x)\frac{|\Delta x|}{|x|}.
\]

If \(\kappa_f(x)\) is large, a small relative error in the input can produce a large relative error in the output.

### Example: squaring

For \(f(x)=x^2\):

\[
\kappa_f(x)=
\left|\frac{x\cdot2x}{x^2}\right|=2
\]

when \(x\neq0\). This means that for small perturbations, the relative error of the square is approximately twice the relative error of the input.

### Example: reciprocal

For \(f(x)=1/x\):

\[
f'(x)=-\frac1{x^2},
\qquad
\kappa_f(x)=
\left|\frac{x(-1/x^2)}{1/x}\right|=1.
\]

The reciprocal function has a local relative condition number equal to 1 at every \(x\neq0\), even though the absolute sensitivity grows sharply as \(x\) approaches 0. This shows why absolute error and relative error must be distinguished.

## 12. Sensitivity of a multivariable function

For:

\[
y=f(x_1,\ldots,x_n),
\]

the gradient:

\[
\nabla f=
\left(
\frac{\partial f}{\partial x_1},
\ldots,
\frac{\partial f}{\partial x_n}
\right)
\]

indicates the local rate of change along each variable.

For a small perturbation \(\Delta\mathbf x\), if the function is differentiable:

\[
\boxed{
\Delta f\approx
\nabla f(\mathbf x)^T\Delta\mathbf x.
}
\]

By the Cauchy–Schwarz inequality:

\[
|\Delta f|
\lesssim
\|\nabla f(\mathbf x)\|_2
\|\Delta\mathbf x\|_2.
\]

This is a first-order local bound in the 2-norm. It shows that a large gradient can make the output sensitive to input perturbations, though sensitivity also depends on the perturbation direction.

### Directional derivative

If \(\mathbf u\) is a unit vector, the directional derivative is:

\[
D_{\mathbf u}f(\mathbf x)
=\nabla f(\mathbf x)^T\mathbf u.
\]

The gradient direction is the direction of steepest local increase; the opposite direction of the gradient is the direction of steepest decrease.

### Example

Given:

\[
f(x,y)=x^2+3y^2.
\]

Gradient:

\[
\nabla f=(2x,6y).
\]

At \((1,2)\):

\[
\nabla f(1,2)=(2,12).
\]

Because the \(y\)-component is larger, among changes of equal magnitude along each coordinate axis, the output is more sensitive in the \(y\)-direction at this point.

## 13. Propagation of input error

In practice, inputs are rarely exact. If the input variables have small errors, we can estimate the output error via linearization.

For a multivariable function:

\[
y=f(\mathbf x),
\]

we have:

\[
\Delta y\approx
\sum_{i=1}^{n}
\frac{\partial f}{\partial x_i}\Delta x_i.
\]

If only error bounds are known:

\[
|\Delta x_i|\leq\varepsilon_i,
\]

then the first-order bound is:

\[
\boxed{
|\Delta y|
\lesssim
\sum_{i=1}^{n}
\left|\frac{\partial f}{\partial x_i}\right|
\varepsilon_i.
}
\]

This bound assumes that perturbations can align in the same direction to increase error magnitude. If the probability distribution and correlation of the noise are known, statistical models can be used to estimate uncertainty differently.

### Example: area of a rectangle

Area:

\[
A=lw,
\]

with length \(l\) and width \(w\). Differential:

\[
dA=w\,dl+l\,dw.
\]

If:

\[
|\Delta l|\leq0,1\text{ cm},\qquad
|\Delta w|\leq0,05\text{ cm},
\]

and \(l=20\text{ cm},w=10\text{ cm}\), the first-order error bound is:

\[
|\Delta A|
\lesssim10(0,1)+20(0,05)
=2\text{ cm}^2.
\]

The nominal area is \(200\text{ cm}^2\), so the estimated relative error does not exceed about 1% according to this first-order bound.

## 14. Propagating uncertainty with the Jacobian matrix

For a multidimensional output:

\[
\mathbf y=F(\mathbf x),
\]

the Jacobian matrix:

\[
J_F(\mathbf x)=
\begin{bmatrix}
\frac{\partial F_1}{\partial x_1}&\cdots&
\frac{\partial F_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial F_m}{\partial x_1}&\cdots&
\frac{\partial F_m}{\partial x_n}
\end{bmatrix}
\]

is the linearization from input changes to output changes:

\[
\Delta\mathbf y\approx J_F(\mathbf x)\Delta\mathbf x.
\]

If the random input has covariance matrix \(\Sigma_x\), the first-order approximation for the output covariance is:

\[
\boxed{
\Sigma_y\approx
J_F\Sigma_xJ_F^T.
}
\]

This formula assumes the perturbation is small enough that linearization around the nominal point is reasonable. If the function is strongly nonlinear or the input distribution is wide, simulation methods such as Monte Carlo or higher-order analysis are needed.

## 15. Sensitivity, conditioning, and stability

Three concepts are often used closely together but describe different issues:

- **Sensitivity:** how much the output changes when the input changes.
- **Condition number:** a quantitative measure of a problem's sensitivity under a specific norm and perturbation model.
- **Algorithmic stability:** whether an algorithm controls the errors introduced during computation.

A model can be inherently sensitive to its inputs. In that case, even if the algorithm is very stable, insufficiently accurate measured data can still make the output unreliable.

Conversely, a well-conditioned model paired with an unstable computation algorithm can still yield wrong results.

When evaluating a numerical result, separate:

1. Error due to input data.
2. Error due to modeling and assumptions.
3. Error due to algorithm and finite-precision arithmetic.
4. Error due to measurement or output rounding.

## 16. Property-based and invariant testing

We do not always know the exact answer for every input. In such cases, we can check the mathematical properties that the model must satisfy.

### Invariant

An invariant is a condition that must hold for every valid state or result.

For example:

- Probability always lies in the interval \([0,1]\).
- The sum of allocation ratios equals 1 if the model specifies allocating all resources.
- Length or distance is non-negative.
- A covariance matrix is symmetric and positive semidefinite in the theoretical model.
- A sort operation must preserve the number of elements and the multiset of values.

### Property-based testing

Instead of checking a single specific output, we generate many inputs and check general properties.

For example, with the Euclidean distance function:

\[
d(\mathbf x,\mathbf y)=\|\mathbf x-\mathbf y\|_2,
\]

the properties required are:

\[
d(\mathbf x,\mathbf y)\geq0,
\]

\[
d(\mathbf x,\mathbf y)=d(\mathbf y,\mathbf x),
\]

\[
d(\mathbf x,\mathbf x)=0.
\]

If checking the triangle inequality:

\[
d(\mathbf x,\mathbf z)
\leq d(\mathbf x,\mathbf y)+d(\mathbf y,\mathbf z).
\]

In floating-point computation, inequalities should be checked with an appropriate tolerance.

### Metamorphic testing

When a reference answer is not easy to compute, we transform the input according to a relation under which the output must transform by a known rule.

For example, if all coordinates are translated by the same vector \(\mathbf c\), the distance does not change:

\[
d(\mathbf x+\mathbf c,\mathbf y+\mathbf c)
=d(\mathbf x,\mathbf y).
\]

If a distance-computing program changes significantly after a common translation, there may be a bug in the formula or in numerical handling.

## 17. Comprehensive example: checking a processing-time model

Suppose the processing time of a data batch is modeled as:

\[
T(n,p)=\alpha n+\frac{\beta n}{p}+\gamma,
\]

where:

- \(n\) is the number of records.
- \(p\) is the number of processing threads.
- \(\alpha,\beta,\gamma\) are parameters calibrated from data.
- \(T\) is measured in seconds.

### Domain and edge-case checks

The number of records is a non-negative integer:

\[
n\in\{0,1,2,\ldots\}.
\]

The number of threads must be a positive integer:

\[
p\in\{1,2,\ldots,p_{\max}\}.
\]

Cases to test:

- \(n=0,p=1\).
- \(n=1,p=1\).
- Maximum \(n\) within system limits.
- \(p=1\).
- \(p=p_{\max}\).
- \(p=0\), must be rejected because of division by 0.
- \(p<0\), must be rejected.

### Unit check

If \(\alpha\) and \(\beta\) have units of seconds per record, then:

\[
[\alpha n]=[\beta n/p]=T.
\]

Because \(n,p\) are counts, they have no physical dimension. Therefore \(\gamma\) must also have units of seconds so that it can be added to the remaining two terms.

### Sensitivity check

Partial derivatives:

\[
\frac{\partial T}{\partial n}
=\alpha+\frac{\beta}{p},
\]

\[
\frac{\partial T}{\partial p}
=-\frac{\beta n}{p^2}.
\]

The model predicts that increasing the number of threads reduces time via the second term, but the improvement diminishes according to \(p^2\). When \(p\) is large, adding one more thread may bring only a small improvement.

This is a conclusion of the model. A real system may have synchronization overhead, CPU contention, and bandwidth limits, so it must be verified by measurement.

## 18. Comprehensive example: the quadratic formula

Consider:

\[
ax^2+bx+c=0,\qquad a\neq0.
\]

Discriminant:

\[
\Delta=b^2-4ac.
\]

Cases:

- \(\Delta>0\): two distinct real roots.
- \(\Delta=0\): a double root.
- \(\Delta<0\): no real roots.

### Edge cases

Must check:

- \(a=0\): the equation is no longer quadratic.
- \(\Delta=0\): the boundary between two real roots and no real roots.
- \(\Delta\) very close to 0: the sign of the discriminant may be sensitive to rounding error.
- \(b^2\) and \(4ac\) nearly equal: subtraction can cause cancellation of significant digits.

### Unit check

If \(x\) is time, the terms \(ax^2\), \(bx\), \(c\) must have the same unit. Therefore:

\[
[b]=[a]T,\qquad[c]=[a]T^2.
\]

### Stability of the root formula

The direct formula:

\[
x_{1,2}=\frac{-b\pm\sqrt{\Delta}}{2a}
\]

can lose precision when \(|b|\) is large and \(\sqrt{\Delta}\) is close to \(|b|\), because one numerator can be the difference of two nearly equal numbers.

A more stable way to compute in many cases is to set:

\[
q=-\frac12\left(b+\operatorname{sign}(b)\sqrt{\Delta}\right),
\]

with the convention \(\operatorname{sign}(0)=1\), and then compute:

\[
x_1=\frac qa,\qquad x_2=\frac cq.
\]

If \(q=0\), handle it separately instead of dividing by 0. For example, when \(b=0\) and \(\Delta\geq0\), the two roots can be computed by:

\[
x_{1,2}=\pm\sqrt{-\frac ca}.
\]

One must also separately handle \(a=0\), a negative discriminant when only real roots are sought, and arithmetic overflow or underflow cases. The alternative formula does not eliminate every issue; it only reduces cancellation in appropriate situations.

## 19. Planning checks for a model

A practical plan can follow this order:

1. **Write the domain specification:** define data types, units, valid domain, and forbidden values.
2. **Partition input classes:** group values that share the same expected behavior.
3. **List boundaries:** test just below, at, and just above each boundary.
4. **Check degenerate structures:** empty, single-element, equal values, linear dependence, zero denominator.
5. **Perform dimensional analysis:** check each term, both sides, and conversion factors.
6. **Choose sensitivity measures:** absolute, relative, derivative, condition number, or Jacobian.
7. **Build an error budget:** separate data noise, model error, and arithmetic error.
8. **Check invariants:** confirm results always lie in the domain or satisfy mathematical properties.
9. **Run metamorphic tests:** change inputs via transformations with predictable output effects.
10. **Document limitations:** state clearly the region where the model has been tested and the assumptions that have not been verified.

## 20. Common mistakes

- **Testing only ordinary values:** skipping boundaries, empty values, and degenerate structures.
- **Treating boundaries as out of domain:** a value right on the limit may still be valid per specification.
- **Testing only right at the boundary:** both sides of the boundary should be tested to verify the processing branch.
- **Using an arbitrary epsilon:** test steps must suit the data type and unit.
- **Adding quantities with different units:** convert units and check dimensional homogeneity before adding.
- **Forgetting powers when converting area or volume:** conversion factors must be squared or cubed.
- **Confusing absolute temperature with temperature difference:** conversion between Celsius and Kelvin has an offset.
- **Using only the absolute derivative to compare sensitivity:** consider units and use the relative condition number when appropriate.
- **Equating sensitivity with algorithmic stability:** a sensitive model can be computed by a stable algorithm yet still be sensitive to data.
- **Ignoring correlation between input errors:** simple bound formulas may be overly conservative or fail to reflect statistical structure.
- **Using linearized results for large perturbations:** derivatives only describe a local approximation; simulation or nonlinear analysis is needed when changes are large.
- **Assuming testing proves the model correct on all inputs:** testing provides evidence within the tested scope; mathematical proof and empirical validation still have their own roles.

## 21. Self-check exercises

**Exercise 1.** A function takes \(n\) as the number of elements in a list. List at least five edge cases to check.

**Exercise 2.** An API takes a ratio \(p\) in the interval \([0,1]\). State the values to test around both boundaries and the expected results.

**Exercise 3.** Check the dimensional homogeneity of:

\[
s=v_0t+\frac12at^2.
\]

**Exercise 4.** Convert \(90\text{ km/h}\) to m/s.

**Exercise 5.** Why does \(1\text{ cm}^2\) equal \(10^{-4}\text{ m}^2\), not \(10^{-2}\text{ m}^2\)?

**Exercise 6.** Compute the local relative condition number of \(f(x)=x^3\) at \(x\neq0\).

**Exercise 7.** For \(A=lw\), write the differential formula and estimate the first-order output error in terms of \(\Delta l,\Delta w\).

**Exercise 8.** State the difference between sensitivity, condition number, and algorithmic stability.

**Exercise 9.** A program computes Euclidean distance. State two invariants and one metamorphic test.

**Exercise 10.** Why can the quadratic formula lose precision when \(-b\) and \(\sqrt{\Delta}\) are nearly equal?

### Suggested answers

1. Empty list, single-element list, two-element list, maximum size, size exceeding the limit, duplicate elements, and invalid elements.
2. Test \(p=-\varepsilon,0,\varepsilon,1-\varepsilon,1,1+\varepsilon\). The two values outside the interval are rejected; the two boundaries 0 and 1 are accepted; interior values are handled per specification.
3. \([v_0t]=LT^{-1}T=L\), \([at^2]=LT^{-2}T^2=L\), the same dimension as \(s\).
4. \(90\times1000/3600=25\text{ m/s}\).
5. Because the length conversion factor must be squared: \((10^{-2})^2=10^{-4}\).
6. \(\kappa_f=|xf'(x)/f(x)|=|x(3x^2)/x^3|=3\).
7. \(dA=w\,dl+l\,dw\), so \(|\Delta A|\lesssim|w||\Delta l|+|l||\Delta w|\).
8. Sensitivity measures output change; condition number quantifies sensitivity under a norm and perturbation model; stability describes how well an algorithm controls computational errors.
9. \(d(\mathbf x,\mathbf y)\geq0\), \(d(\mathbf x,\mathbf y)=d(\mathbf y,\mathbf x)\); translating both points by the same vector does not change the distance.
10. Subtracting two nearly equal numbers causes cancellation of significant digits, sharply increasing the relative rounding error of the numerator.

## Conclusion

Checking edge cases helps determine whether a model works properly at limits, with empty data, extreme values, and degenerate structures. Unit analysis detects dimensionally inconsistent additions, multiplications, or conversions. Sensitivity analysis uses derivatives, gradients, condition numbers, and error propagation to assess how reliable the output is when data change. Combining these techniques with invariants, property-based testing, and metamorphic testing helps build mathematical models with clear assumptions that are easier to verify and safer when implemented as algorithms.
