# Problem sensitivity and condition numbers

In the **Computer Science Mathematical Foundations** module, numerical computation studies how to represent and solve mathematical problems using finite numbers on a computer. Input data often contains measurement error, model error, or rounding error; thus, a very small change in the data can cause the result to change little or very much. **Problem sensitivity** describes the inherent amplification of input deviations by the problem itself, while the **condition number** quantifies that sensitivity under a chosen norm model. This concept helps distinguish problems that are inherently difficult due to sensitive data from computational algorithms that are unstable.

## 1. Computational problems and input perturbations

A computational problem can be viewed as a mapping:

```text
y = F(x)
```

Where `x` is the input data, `y` is the result to be found, and `F` describes the exact mathematical relationship between them. On a computer, the actual data is often `x+δx` instead of `x`. The algorithm therefore processes:

```text
ŷ = F(x+δx)
```

The output deviation is:

```text
δy = F(x+δx)-F(x)
```

If a small perturbation `δx` causes only a small change in `y`, the problem is relatively insensitive. If a small perturbation can make `y` change greatly, the problem is sensitive or ill-conditioned.

Sources of perturbation can come from:

- Physical measurements with finite precision.
- Data stored or transmitted in a finite number format.
- Model parameters known only approximately.
- Rounding error when converting real numbers to floating-point numbers.
- Approximations in preprocessing or in an earlier computation step.

Sensitivity is a property of the problem together with how input/output errors are measured; it does not directly depend on the specific program used to compute it.

## 2. Absolute error and relative error

For a true value `x` and an approximate value `x̃`, the **absolute error** is:

```text
E_abs = |x̃-x|
```

If `x≠0`, the **relative error** is:

```text
E_rel = |x̃-x|/|x|
```

Absolute error indicates the deviation in the original units. Relative error compares the deviation to the magnitude of the true value, making it useful when comparing quantities with different scales.

For example, an error of `0.01` can be tiny for a distance of `1000 km`, yet huge for a component of size `0.02 mm`. Relative error makes the proportional difference clear.

For vectors and matrices, we replace absolute value with a norm, such as the Euclidean norm `||·||₂`, 1-norm, or infinity norm. The norm being used must be explicitly stated when citing a condition number.

## 3. Absolute and relative condition numbers

Consider a scalar problem `y=f(x)` and suppose `f` is differentiable at `x`. For a small perturbation `δx`, first-order expansion gives:

```text
δy ≈ f'(x) δx
```

Hence local absolute sensitivity is measured by:

```text
κ_abs(x) = |f'(x)|
```

It approximates the absolute change in output per unit of absolute change in input.

If `x≠0` and `f(x)≠0`, the local relative condition number is:

```text
κ_rel(x) = |x f'(x)/f(x)|
```

Meaning: for a small relative perturbation `δx/x`, we have approximately:

```text
|δy|/|y| ≈ κ_rel(x) · |δx|/|x|
```

The relative condition number is dimensionless. It indicates roughly how many times larger the output relative error can be than the input relative error to first order.

If `f(x)=0`, the relative condition number by the formula above is undefined. When the output is near `0`, relative error may become inappropriate; in that case, one should consider absolute error or a measure normalized by the application scale.

## 4. Example: squaring and square root

Consider `f(x)=x²` with `x>0`. We have:

```text
f'(x)=2x
κ_abs(x)=2x
κ_rel(x)=|x·2x/x²|=2
```

Thus, a small input relative error is amplified roughly twofold into an output relative error, regardless of whether `x` is large or small positive.

For `g(x)=√x`, `x>0`:

```text
g'(x)=1/(2√x)
κ_abs(x)=1/(2√x)
κ_rel(x)=|x·(1/(2√x))/√x|=1/2
```

Taking a square root has a relative condition number of `1/2`: a small input relative error is reduced by about half in the output under the first-order approximation.

This example shows that the absolute condition number depends on scale, whereas the relative condition number measures proportional amplification.

## 5. Example: subtracting two nearly equal numbers

Consider the problem:

```text
f(a,b)=a-b
```

Suppose the relative errors of both inputs are bounded by the same level `ε`:

```text
|δa|≤ε|a|
|δb|≤ε|b|
```

The change in output is:

```text
δf = δa-δb
|δf| ≤ |δa|+|δb| ≤ ε(|a|+|b|)
```

Since the true result is `a-b`, the output relative error is approximately bounded by:

```text
|δf|/|a-b| ≤ ε (|a|+|b|)/|a-b|
```

Therefore, the relative condition number under componentwise perturbations is:

```text
κ_rel(a,b) = (|a|+|b|)/|a-b|
```

If `a` and `b` are nearly equal, the denominator is very small while the numerator remains large; the condition number increases sharply. This is a sensitive subtraction problem: a small discrepancy in each input can cause a large change in the relative result.

For example `a=1.000001`, `b=1`: the true result is `10⁻⁶`, while:

```text
κ_rel ≈ (2.000001)/(0.000001) ≈ 2,000,001
```

Inputs off by only about `10⁻⁸` relatively can produce an output relative error on the order of percent in unfavorable perturbation cases.

This phenomenon is often associated with **numerical cancellation**. However, two issues must be distinguished: the problem of taking the difference of two close numbers is inherently sensitive to input perturbations; a specific implementation can additionally increase or decrease rounding error.

## 6. Condition number of multivariable mappings

For a differentiable mapping `F:ℝⁿ→ℝᵐ`, at point `x`, the Jacobian `J_F(x)` describes the first-order change:

```text
F(x+δx) ≈ F(x)+J_F(x)δx
```

A local normwise absolute sensitivity measure is defined as:

```text
κ_abs(x) = ||J_F(x)||
```

where the matrix norm is the operator norm compatible with the chosen vector norm.

When `x` and `F(x)` are nonzero vectors, a normalized relative condition number is:

```text
κ_rel(x) = ||J_F(x)|| · ||x|| / ||F(x)||
```

This is a normwise measure; problems with componentwise structure may use a different componentwise condition number. If the output is near the zero vector, relative normalization by `||F(x)||` can be very large or unhelpful, so absolute measures should be considered.

## 7. Matrix condition number

Given an invertible square matrix `A`. The condition number with respect to operator norm `||·||` is defined as:

```text
κ(A)=||A||·||A⁻¹||
```

With the 2-norm:

```text
κ₂(A)=σ_max(A)/σ_min(A)
```

Where `σ_max` and `σ_min` are the largest and smallest singular values of `A`. The condition number is always at least `1` for an invertible matrix.

- `κ(A)` near `1`: the matrix is relatively insensitive under the chosen norm.
- `κ(A)` large: the matrix can amplify input perturbations significantly.
- `A` singular: has no inverse; the condition number is treated as infinite under the common extension.

The condition number depends on the norm. When comparing results, the same norm and normalization convention must be used.

### 7.1. Diagonal matrix

Given:

```text
A = [1       0]
    [0  0.0001]
```

In the 2-norm, the singular values are `1` and `10⁻⁴`, hence:

```text
κ₂(A)=1/10⁻⁴=10⁴
```

The matrix shrinks the second component much more strongly than the first. When solving `Ax=b`, a small perturbation in the second component of `b` gets divided by `10⁻⁴`, which can create a large change in the second component of the solution.

## 8. Geometry of the condition number

Matrix `A` maps a unit sphere `||x||₂≤1` into an ellipsoid. The semi-axes of the ellipsoid have lengths equal to the singular values of `A`.

- `σ_max` is the longest semi-axis.
- `σ_min` is the shortest semi-axis.
- The ratio `σ_max/σ_min` measures uneven stretching.

If the ellipsoid is nearly spherical, the condition number is near `1`. If the ellipsoid is very flat or elongated, the condition number is large. When solving a system, directions that are strongly compressed are very sensitive: a small perturbation in the right-hand side along that direction can strongly alter the solution.

For symmetric positive definite matrices, the singular values equal the absolute values of the eigenvalues and:

```text
κ₂(A)=λ_max(A)/λ_min(A)
```

with `0<λ_min≤λ_max`. This is why the eigenvalue ratio is often used to assess the conditioning of systems arising from positive definite matrices.

## 9. Sensitivity of a linear system solution when the right-hand side changes

Consider the system:

```text
A x = b
```

with `A` invertible. If only the right-hand side is perturbed to `b+δb`, the new solution is:

```text
x+δx = A⁻¹(b+δb)
δx = A⁻¹δb
```

Hence:

```text
||δx|| ≤ ||A⁻¹||·||δb||
```

Since `b=Ax`, we have `||b||≤||A||·||x||`. Combining both inequalities:

```text
||δx||/||x|| ≤ κ(A) · ||δb||/||b||
```

Thus, the condition number of `A` bounds the amplification of relative error in the right-hand side into relative error in the solution, for small perturbations and fixed `A`.

### 9.1. Perturbation amplification example

Given:

```text
A = [1  0]
    [0  10⁻⁸]

x = [1]
    [1]

b = Ax = [1]
          [10⁻⁸]
```

We have `κ₂(A)=10⁸`. Add perturbation:

```text
δb = [0]
     [10⁻⁸]
```

Then:

```text
δx=A⁻¹δb=[0,1]ᵀ
```

The relative perturbation of `b` is approximately `10⁻⁸`, yet the relative change of the solution is on the order of `1`. This illustrates how a matrix with a large condition number strongly amplifies perturbations along a particular direction.

## 10. When both the matrix and the right-hand side are perturbed

In practice, both `A` and `b` can change. Consider the perturbed system:

```text
(A+δA)(x+δx)=b+δb
```

Suppose `A` is invertible and `||A⁻¹δA||<1`. From the expansion:

```text
Aδx + δA x + δA δx = δb
(I + A⁻¹δA)δx = A⁻¹δb - A⁻¹δA x
```

Using norm inequalities and the condition `||A⁻¹δA||<1`, we obtain the bound:

```text
||δx||/||x|| ≤
  κ(A)/(1-κ(A)||δA||/||A||) ·
  (||δA||/||A|| + ||δb||/||b||)
```

This bound applies when the denominators are nonzero and the perturbations are small enough that invertibility is still guaranteed. It shows that perturbations in the matrix can also affect the solution, and the larger the condition number, the smaller the allowable perturbation region.

If `κ(A)||δA||/||A||` approaches `1`, the denominator in the bound approaches `0`; at that point there is no longer a guarantee that the perturbed matrix remains invertible or that the solution stays close to the original solution.

## 11. Condition numbers and potentially lost precision

In a rough estimate, if the relative condition number is `κ`, the number of decimal digits that may be lost due to error amplification scales as:

```text
digits_lost ≈ log₁₀(κ)
```

For example, if `κ≈10⁶`, roughly six significant digits may be lost due to sensitivity. This is only a rule of thumb to gauge scale, not an exact guarantee of digit counts for every computation.

If the data has a relative error around `10⁻ᵖ`, and `κ≈10ᵏ`, the output relative error in a first-order estimate can be around `10^{k-p}`. When `k` approaches `p`, almost all significant digits of the input can be consumed by sensitivity.

An extremely ill-conditioned problem cannot be completely fixed merely by increasing the number of digits in the program; one must revisit data quality, the model, variable formulation, or the target quantity to compute.

## 12. Ill-conditioned problems and unstable algorithms

Two concepts must be distinguished:

**Well-conditioned or ill-conditioned problem:** describes the inherent sensitivity of the mathematical relation `F`. An ill-conditioned problem amplifies data noise even when the algorithm is well designed.

**Stable or unstable algorithm:** describes how the algorithm reacts to rounding errors and internal approximations. A stable algorithm does not produce deviations larger than necessary relative to a slightly perturbed problem.

We have four general scenarios:

| Problem | Algorithm | Consequence |
|---|---|---|
| Well-conditioned | Stable | Usually gives reliable results |
| Ill-conditioned | Stable | Can still be significantly wrong because the data is sensitive |
| Well-conditioned | Unstable | The algorithm can ruin an otherwise easy problem |
| Ill-conditioned | Unstable | Both data and computation pose risks |

This is the core distinction of numerical error analysis: conditioning speaks of the problem; stability speaks of the algorithm.

## 13. Forward error, backward error, and backward stability

For a problem with true solution `x` and computed result `x̃`, the **forward error** measures the distance from the computed result to the true solution:

```text
forward error = ||x̃-x||
```

**Backward error** asks: `x̃` is the exact solution of a problem altered by how small a change? For a linear system, we look for small perturbations `δA,δb` such that:

```text
(A+δA)x̃ = b+δb
```

An algorithm is called backward stable if the computed result is the exact solution of a problem close to the original problem, with a small relative perturbation under an appropriate model.

The key idea is:

```text
sai số tiến ≲ số điều kiện × sai số lùi
```

This is a qualitative relationship; exact bounds also depend on norms, perturbation models, and problem assumptions. A backward stable algorithm can yield a large forward error if the problem is ill-conditioned.

## 14. Residual of an approximate solution

For an approximate solution `x̃` of `Ax=b`, the **residual** is:

```text
r = b-Ax̃
```

The residual measures how much the approximate solution fails to satisfy the given system. If `r=0`, `x̃` is an exact solution in exact arithmetic; in floating-point arithmetic, the residual is usually nonzero.

A common normwise backward error measure is:

```text
η = ||b-Ax̃|| / (||A||·||x̃||+||b||)
```

If `η` is small, `x̃` is the exact solution of a system with a small relative perturbation under this normwise model.

However, a small residual does not by itself guarantee a small forward error. If `A` has a large condition number, a solution can satisfy the system very closely yet still lie far from the exact solution corresponding to the original data.

### 14.1. Forward error bound from residual

With `A` invertible and true solution `x=A⁻¹b`, we have:

```text
r=b-Ax̃=A(x-x̃)
x-x̃=A⁻¹r
```

Hence:

```text
||x-x̃|| ≤ ||A⁻¹||·||r||
```

Since `||b||=||Ax||≤||A||||x||`, it follows that:

```text
||x-x̃||/||x|| ≤ κ(A)·||r||/||b||
```

This bound explains why both the residual and the condition number must be considered together. A small residual is a good sign regarding backward error; the condition number indicates how much that error can be amplified into forward error.

## 15. Example: same residual, different solution accuracy

Consider two matrices:

```text
A₁ = [1  0]       A₂ = [1  0]
     [0  1]            [0  10⁻⁸]
```

We have `κ₂(A₁)=1`, while `κ₂(A₂)=10⁸`. A small residual of the same magnitude can produce a much larger solution error when using `A₂`, if the residual lies along the strongly compressed direction.

Therefore, reporting only `||r||` without examining the scales of `A`, `b`, and `κ(A)` can be misleading. Relative residual or backward error should be reported together with a condition estimate.

## 16. Conditioning of the least squares problem

In the least squares problem:

```text
minimize ||Ax-b||₂
```

the solution is typically found using QR or SVD. If the normal equations are used:

```text
AᵀA x = Aᵀb
```

then for a matrix `A` with full column rank, the 2-norm condition number satisfies:

```text
κ₂(AᵀA)=κ₂(A)²
```

Forming the normal equations squares the condition number, so it can cause additional loss of precision when `A` is already ill-conditioned. QR is usually more stable for solving least squares; SVD also helps diagnose near-rank deficiency and nearly dependent directions.

## 17. Normalization and rescaling

Normwise condition numbers can be affected by how units and variable scales are represented. For example, one variable measured in meters may have values around `10⁻³`, while another measured in kilometers may have values around `10⁴`. Scale disparity can make numerical algorithms struggle even though the physical model has not changed.

**Scaling** changes units or multiplies equations by suitable factors to balance the magnitudes of rows, columns, or variables. Proper scaling can improve conditioning under the considered norm and reduce rounding error.

However, one must distinguish improving the conditioning of a representation from changing true physical sensitivity. Changing units does not erase measurement error information; it makes the numerical model more balanced in representation. For linear systems, the solution must be converted back to the original variables and units.

## 18. Techniques for handling sensitive problems

It is not always possible to make a problem well-conditioned, but risks can be reduced:

- **Improve data:** measure more accurately, remove outlier noise, and use appropriate precision.
- **Scaling:** balance variable and equation scales before solving.
- **Choose an appropriate model:** avoid expressions that produce subtraction of close numbers if a more stable equivalent form exists.
- **Use stable algorithms:** prefer methods with small backward error that have been analyzed.
- **Use QR or SVD:** especially when the matrix is near-singular or the least squares problem is sensitive.
- **Increase arithmetic precision:** can be useful when rounding error dominates, though it does not fix inherent data noise.
- **Report reliability:** provide condition number estimates, residuals, and model assumptions rather than reporting only a single number.

### 18.1. Example of a more stable equivalent expression

For `x>0`, the expression:

```text
√(x+1)-√x
```

can end up subtracting two close numbers when `x` is very large. Multiply numerator and denominator by the conjugate expression:

```text
√(x+1)-√x
= [(x+1)-x]/[√(x+1)+√x]
= 1/[√(x+1)+√x]
```

The second form avoids subtracting two nearly equal numbers and is usually computed more stably in floating-point arithmetic. This is an improvement of the **computational formula**, not a change to the mathematical function to compute.

## 19. Conditioning in floating-point arithmetic

Computers typically represent real numbers with a finite set of floating-point numbers. Basic operations can be modeled approximately as:

```text
fl(a ∘ b) = (a ∘ b)(1+δ),  |δ|≤u
```

where `∘` is an arithmetic operation, `fl` is the rounded result, and `u` is the unit roundoff, provided no abnormal overflow or underflow occurs.

With the common IEEE 754 binary64 type, `u` is approximately `2⁻⁵³`. Some texts call `2⁻⁵²` machine epsilon, i.e., the distance from `1` to the next representable number; the two conventions differ by a factor of `2`, so it is necessary to state which convention is used.

Across many operations, rounding error can accumulate. If the problem has a large condition number, small errors in operations or data can be strongly amplified. Therefore, hardware precision and condition numbers must be considered together.

## 20. Workflow for evaluating sensitivity and condition numbers

1. Clearly specify the problem as a mapping `y=F(x)` or a specific system of equations.
2. Identify which input quantities may be perturbed and whether the perturbation model is absolute, relative, normwise, or componentwise.
3. Choose a norm or scale consistent with units and application goals.
4. If it is a scalar function, compute the derivative and local absolute/relative condition numbers.
5. If it is a multivariable mapping, form the Jacobian and estimate its operator norm.
6. If it is a system `Ax=b`, check invertibility and estimate `κ(A)`.
7. Analyze the most sensitive directions using singular values or singular vectors if needed.
8. Estimate the output error level from input error using the condition number.
9. Distinguish forward error, backward error, and the residual of the computed solution.
10. Evaluate whether the algorithm is backward stable; do not infer this solely from the condition number.
11. Consider scaling, QR/SVD, more stable equivalent formulas, or higher precision.
12. Report assumptions, norms, condition numbers, residuals, and interpretation limits of the result.

## 21. Common mistakes

1. **Confusing sensitivity with computational error:** sensitivity is a property of the problem; actual error also depends on the algorithm and data.
2. **Confusing condition number with error:** condition number measures amplification, not the actual error present in a run.
3. **Omitting the norm:** matrix condition numbers depend on the norm used.
4. **Using relative error when the true value is `0`:** in that case absolute error or another measure must be used.
5. **Assuming large `κ` means the algorithm is wrong:** the problem can be sensitive even when the algorithm is stable.
6. **Assuming small `κ` guarantees the program is always accurate:** an unstable algorithm can still produce large errors.
7. **Looking only at the residual:** a small residual does not guarantee a small forward error if the matrix is ill-conditioned.
8. **Forgetting to distinguish forward error and backward error:** one quantity measures closeness to the true solution, the other measures closeness to a perturbed problem.
9. **Forming normal equations while ignoring squaring the condition number:** `κ₂(AᵀA)=κ₂(A)²` when `A` has full column rank.
10. **Treating scaling as a cure-all:** scaling can improve numerical representation but does not erase data noise or intrinsic sensitivity.
11. **Equating machine epsilon with unit roundoff:** the floating-point convention must be stated.
12. **Using formulas with numerical cancellation without evaluation:** algebraically equivalent expressions can have different computational stability.

## 22. Self-check

1. What does problem sensitivity describe? How much the output changes when the input is perturbed.
2. What is absolute error? `|x̃-x|`.
3. What is relative error when `x≠0`? `|x̃-x|/|x|`.
4. What is the relative condition number of a scalar differentiable function? `|x f'(x)/f(x)|` when the denominators are nonzero.
5. What is the normwise condition number of an invertible matrix? `κ(A)=||A||||A⁻¹||`.
6. Which ratio equals the 2-norm condition number of a matrix? `σ_max/σ_min`.
7. Does a singular matrix have a finite condition number? No; the condition number is treated as infinite.
8. Why is subtracting two nearly equal numbers sensitive? Because input error is divided by a very small difference when computing relative error.
9. For `Ax=b` with perturbations only in `b`, what quantity bounds the solution error? `κ(A)||δb||/||b||` under the normwise relative bound.
10. Can an ill-conditioned problem be solved by a stable algorithm? Yes, though data error can still cause the solution to change greatly.
11. What does a backward stable algorithm mean? The result is the exact solution of a problem close to the original problem.
12. What is the residual of an approximate solution? `r=b-Ax̃`.
13. Does a small residual always guarantee a small forward error? No; it also depends on the condition number.
14. Why can normal equations be less stable than QR? Because they square the 2-norm condition number of the design matrix.
15. What does scaling do? Balances scales and improves the numerical representation of the problem.
16. Is a large condition number an algorithm error? No; it measures the sensitivity of the problem.

Sensitivity describes how a mathematical result reacts to data perturbations; condition numbers quantify that amplification under a chosen norm and normalization. For linear systems, `κ(A)` relates relative error in the right-hand side to relative error in the solution. Residuals and backward error help evaluate algorithm quality, while condition numbers explain why small errors can still create large forward errors. When analyzing numerical results, examine the perturbation model, condition number, residual, and stability of the computational method simultaneously.
