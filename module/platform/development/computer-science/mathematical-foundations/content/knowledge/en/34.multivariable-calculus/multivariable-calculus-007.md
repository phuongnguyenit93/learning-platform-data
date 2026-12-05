# Jacobian matrices for vector-valued functions

In the **Computer Science Mathematical Foundations** module, multivariable calculus describes how an input consisting of multiple coordinates changes one or more outputs. When a mapping takes `n` input variables and returns `m` values, we need a structure that records the local effect of each input on each output. The **Jacobian matrix** performs exactly that task: it arranges all first-order partial derivatives into an `m×n` matrix. The Jacobian is the central tool for linearizing mappings, applying the chain rule, sensitivity analysis, multivariable optimization, and propagating gradients in machine learning.

## 1. Vector-valued mappings

Consider a mapping:

```text
f: ℝⁿ → ℝᵐ
```

The input is a column vector:

```text
x = (x₁, x₂, ..., xₙ)ᵀ
```

The output is also a column vector consisting of `m` component functions:

```text
f(x) = (f₁(x), f₂(x), ..., fₘ(x))ᵀ
```

Each component `fᵢ` is a scalar function depending on the variables `x₁,...,xₙ`. For example, a program takes two input features such as temperature and system load, and returns three predictions such as latency, CPU utilization, and error probability. Then `n=2`, `m=3`.

We assume the component functions have partial derivatives at the point under consideration. To obtain a good linear approximation and apply standard differential theorems, we usually require the mapping to be differentiable; a familiar sufficient condition is that the partial derivatives are continuous in a neighborhood of the point.

## 2. Definition of the Jacobian matrix

The Jacobian matrix of `f` at point `x` is the matrix consisting of the partial derivatives of each output with respect to each input:

```text
             ∂f₁/∂x₁  ∂f₁/∂x₂  ...  ∂f₁/∂xₙ
             ∂f₂/∂x₁  ∂f₂/∂x₂  ...  ∂f₂/∂xₙ
J_f(x)  =    ...       ...      ...  ...
             ∂fₘ/∂x₁  ∂fₘ/∂x₂  ...  ∂fₘ/∂xₙ
```

Written in index notation:

```text
[J_f(x)]ᵢⱼ = ∂fᵢ/∂xⱼ
```

The convention in this lesson is that **each row corresponds to an output, and each column corresponds to an input**. Therefore, if `f:ℝⁿ→ℝᵐ`, the Jacobian has `m` rows and `n` columns:

```text
J_f(x) ∈ ℝᵐˣⁿ
```

The entry at row `i`, column `j` tells how much the `i`-th output changes instantaneously when varying only the `j`-th input, at the point under consideration.

### 2.1. Single-output case

If `m=1`, the mapping is a scalar function:

```text
f: ℝⁿ → ℝ
```

The Jacobian becomes a single-row matrix:

```text
J_f(x) = [ ∂f/∂x₁  ∂f/∂x₂  ...  ∂f/∂xₙ ]
```

It is the transpose of the commonly used column-vector gradient:

```text
∇f(x) = (∂f/∂x₁, ..., ∂f/∂xₙ)ᵀ
J_f(x) = ∇f(x)ᵀ
```

### 2.2. Multi-output case

If `m>1`, each output has its own gradient. The Jacobian stacks the gradients as rows:

```text
J_f(x) = [ ∇f₁(x)ᵀ ]
         [ ∇f₂(x)ᵀ ]
         [    ...    ]
         [ ∇fₘ(x)ᵀ ]
```

Thanks to this, a single matrix describes the sensitivity of all outputs with respect to all inputs.

## 3. Example: mapping from ℝ² to ℝ²

Given:

```text
f(x,y) = (f₁(x,y), f₂(x,y))
f₁(x,y) = x² + 3y
f₂(x,y) = xy
```

Compute the partial derivatives:

```text
∂f₁/∂x = 2x       ∂f₁/∂y = 3
∂f₂/∂x = y        ∂f₂/∂y = x
```

Therefore:

```text
J_f(x,y) = [2x  3]
           [ y  x]
```

At the point `(1,2)`:

```text
J_f(1,2) = [2  3]
           [2  1]
```

The matrix tells how at this point, a small change `Δx` in the first input and `Δy` in the second input approximately change the two outputs:

```text
Δf₁ ≈ 2Δx + 3Δy
Δf₂ ≈ 2Δx + 1Δy
```

This is a local approximation; for large changes, higher-order terms may be significant.

## 4. Example: mapping with more outputs than inputs

Consider the mapping `f:ℝ²→ℝ³`:

```text
f(x,y) = (x²+y, xy, sin(x))
```

The three component functions are:

```text
f₁(x,y)=x²+y
f₂(x,y)=xy
f₃(x,y)=sin(x)
```

The partial derivatives:

```text
∂f₁/∂x=2x      ∂f₁/∂y=1
∂f₂/∂x=y       ∂f₂/∂y=x
∂f₃/∂x=cos(x)  ∂f₃/∂y=0
```

Hence:

```text
J_f(x,y) = [2x      1]
           [ y      x]
           [cos(x)  0]
```

The Jacobian has size `3×2`, matching two input variables and three outputs. At `(1,2)`:

```text
J_f(1,2) = [2      1]
           [2      1]
           [cos(1) 0]
```

The Jacobian does not need to be square. For multi-output mappings, rectangular matrices are completely normal.

## 5. The Jacobian describes linearization

Suppose `f:ℝⁿ→ℝᵐ` is differentiable at `x`. For a small perturbation `h∈ℝⁿ`, we have the approximation:

```text
f(x+h) ≈ f(x) + J_f(x)h
```

Stated more precisely:

```text
f(x+h) = f(x) + J_f(x)h + r(h)
||r(h)|| / ||h|| → 0 khi ||h|| → 0
```

`J_f(x)h` is the first-order linear variation; `r(h)` is the remainder smaller than first order as `h` approaches the zero vector.

Therefore, the Jacobian is the matrix of the **total derivative** with respect to the standard coordinate basis. It not only collects the partial derivatives, but also represents the best linear map approximating the change of `f` at the point.

### 5.1. Example of approximation near a point

For the mapping in Section 3, at `(1,2)` we have:

```text
f(1,2) = (1²+3·2, 1·2) = (7,2)
J_f(1,2) = [2  3]
           [2  1]
```

Given an input perturbation `h=(0.01,-0.02)ᵀ`. The linear approximation predicts:

```text
J_f(1,2)h = [2·0.01 + 3·(-0.02)]
            [2·0.01 + 1·(-0.02)]
          = [-0.04]
            [ 0.00]
```

Thus:

```text
f(1.01,1.98) ≈ (7,2) + (-0.04,0)
             = (6.96,2)
```

The exact value is:

```text
f₁(1.01,1.98) = 1.01² + 3·1.98 = 6.9601
f₂(1.01,1.98) = 1.01·1.98 = 1.9998
```

The linear approximation is very close to the exact result because the perturbation is small. The discrepancy arises from neglected higher-order terms.

## 6. Differentials and relations between variables

For each output `fᵢ`, the total differential at `x` is:

```text
dfᵢ = (∂fᵢ/∂x₁)dx₁ + ... + (∂fᵢ/∂xₙ)dxₙ
```

Gathering the differentials into column vectors:

```text
df = (df₁, ..., dfₘ)ᵀ
dx = (dx₁, ..., dxₙ)ᵀ
```

We have the matrix form:

```text
df = J_f(x) dx
```

This equality expresses the first-order change. For small finite variations, we use `Δf≈J_f(x)Δx`; for differentials, the formula is a linear relation between differentials.

## 7. Chain rule for multivariable mappings

The Jacobian matrix turns the chain rule into matrix multiplication.

Given two differentiable mappings:

```text
f: ℝⁿ → ℝᵐ
g: ℝᵐ → ℝᵖ
```

The composition is:

```text
g∘f: ℝⁿ → ℝᵖ
```

Then:

```text
J_(g∘f)(x) = J_g(f(x)) J_f(x)
```

Dimensions match naturally:

```text
J_g(f(x)) : p×m
J_f(x)    : m×n
Tích      : p×n
```

The matrix of the outer mapping `g` is on the left, and the matrix of the inner mapping `f` is on the right because `f` is applied first.

### 7.1. Example of computing the chain rule

Set:

```text
f(x,y) = (u,v) = (x+y, xy)
g(u,v) = (u², u+3v)
h = g∘f
```

Jacobian of `f`:

```text
J_f(x,y) = [1  1]
           [y  x]
```

Jacobian of `g`:

```text
J_g(u,v) = [2u  0]
           [ 1  3]
```

Substituting `u=x+y`, we multiply:

```text
J_g(f(x,y))J_f(x,y)
= [2(x+y)  0] [1  1]
  [   1    3] [y  x]

= [2(x+y)       2(x+y)]
  [1+3y         1+3x ]
```

Therefore:

```text
J_h(x,y) = [2(x+y)  2(x+y)]
           [1+3y    1+3x ]
```

Check by writing the composition directly:

```text
h(x,y) = ((x+y)², (x+y)+3xy)
```

Taking partial derivatives of the two components gives the exact Jacobian just found.

## 8. Directional derivatives

The Jacobian allows computing the rate of change of all outputs along an input direction.

Given a direction vector `v∈ℝⁿ`. The directional derivative of the mapping at `x` is:

```text
Df(x)[v] = J_f(x)v
```

If `v` is a unit vector, the expression gives the rate of change when moving at unit speed in that direction. If `v` is not a unit vector, the result also depends on the length of `v`.

For a multi-output mapping, `J_f(x)v` is the vector consisting of the directional derivatives of each component:

```text
J_f(x)v = (Df₁(x)[v], ..., Dfₘ(x)[v])ᵀ
```

For example, if `J_f(1,2)=[[2,3],[2,1]]` and `v=(1,0)ᵀ`, then:

```text
J_f(1,2)v = (2,2)ᵀ
```

When increasing only the first input, both outputs have an instantaneous rate of change equal to `2` at the point under consideration.

## 9. Rank of the Jacobian and number of variation directions

The rank of the Jacobian matrix at `x`, denoted `rank(J_f(x))`, is the maximum number of linearly independent columns or rows. It indicates how many independent output variation directions the linear derivative has at that point.

For `f:ℝⁿ→ℝᵐ`, we always have:

```text
rank(J_f(x)) ≤ min(m,n)
```

Some interpretations:

- If the rank equals `n` (which is only possible when `m≥n`), the derivative does not lose any input direction at first order.
- If the rank is less than `n`, there exists a nonzero input direction along which the first-order output variation equals `0`.
- If the rank equals `m` (only possible when `n≥m`), the derivative can produce every output direction at first order.

These are local conclusions about the derivative at the point; deducing the global structure of the mapping requires additional assumptions.

### 9.1. Example of losing a direction

Given:

```text
f(x,y) = (x+y, 2x+2y)
```

The Jacobian does not depend on the point:

```text
J_f = [1  1]
      [2  2]
```

The two rows are linearly dependent so the rank equals `1`. In fact, the second output is always twice the first output. The two outputs contain only one independent direction of information.

## 10. Square Jacobians and determinants

When `m=n`, the Jacobian is a square matrix and we can compute its determinant:

```text
det(J_f(x))
```

The Jacobian determinant describes the signed volume scaling factor of the linearized transformation at the point:

- `|det(J_f(x))|>1`: small volumes are magnified to first order.
- `0<|det(J_f(x))|<1`: small volumes are shrunk.
- `det(J_f(x))<0`: the linearized transformation also reverses orientation.
- `det(J_f(x))=0`: the linearization collapses at least one direction, so `n`-dimensional volume is flattened to a lower dimension.

The determinant does not have this meaning for rectangular Jacobians. In the case `m≠n`, we use rank and other quantities to describe variation.

### 10.1. Inverse function theorem

If `f:ℝⁿ→ℝⁿ` is continuously differentiable in a neighborhood of `x₀` and:

```text
det(J_f(x₀)) ≠ 0
```

then the inverse function theorem guarantees that `f` has a differentiable inverse in suitable neighborhoods around `x₀` and `f(x₀)`. The condition that the determinant is nonzero is an important sufficient condition for local invertibility.

If the determinant equals `0`, this theorem yields no conclusion. One cannot assert solely from `det(J_f(x₀))=0` that the mapping definitely has no local inverse; the hypotheses of the theorem may fail even while the mapping remains invertible in some sense.

## 11. Jacobians of linear and affine mappings

If:

```text
f(x)=Ax
```

with a fixed matrix `A∈ℝᵐˣⁿ`, then:

```text
J_f(x)=A
```

The Jacobian does not depend on `x`, because the derivative of a linear mapping is that mapping itself.

For an affine mapping:

```text
f(x)=Ax+b
```

We also have:

```text
J_f(x)=A
```

The translation vector `b` shifts the output position but does not affect local sensitivity.

For nonlinear mappings, the Jacobian typically depends on the point `x`. It describes a different linearization matrix at each point.

## 12. Connection to gradients and backpropagation

In machine learning, a model may map an input feature vector to a multi-component prediction vector. The Jacobian describes the effect of each feature on each output.

Suppose:

```text
y=f(x),  x∈ℝⁿ, y∈ℝᵐ
J_f(x)∈ℝᵐˣⁿ
```

If a loss function `L` is a scalar function of `y`, and gradients are written as column vectors, the chain rule gives:

```text
∇_x L = J_f(x)ᵀ ∇_y L
```

The transpose appears because under this lesson's convention the Jacobian has outputs as rows and inputs as columns. The formula enables propagating gradients from a later layer back to input variables or parameters of an earlier layer.

For example, a linear layer with `y=Wx+b`, where `W∈ℝᵐˣⁿ`, has Jacobian with respect to `x` equal to `W`. When backpropagating gradients:

```text
∇_x L = Wᵀ ∇_y L
```

If a layer has an elementwise activation function, the Jacobian of the activation function is a diagonal matrix containing the derivatives at each output; Jacobians are multiplied in the order dictated by the chain rule.

## 13. Applications in modeling and engineering

**Multi-output sensitivity:** a system with multiple output metrics can use the Jacobian to identify which input variables strongly affect each metric. This aids bottleneck analysis and selecting control variables.

**Robotics and kinematics:** the Jacobian relates joint velocities to the linear/angular velocity of the end-effector. If `q` is the joint angle vector and `p(q)` is the end-effector position, then `ṗ≈J_p(q)q̇`.

**Optimization:** when updating multiple constraint functions or multiple outputs, the Jacobian collects the gradients of component functions into one matrix, serving Newton's method, Gauss–Newton, and constrained optimization algorithms.

**Error propagation:** for small input noise with covariance matrix `Σ_x`, the linear approximation gives the output covariance matrix:

```text
Σ_y ≈ J_f(x) Σ_x J_f(x)ᵀ
```

This is a first-order approximation, suitable when noise is small and the mapping is well linearized around the operating point.

**Change of variables in multidimensional integrals:** for a locally invertible transformation between two spaces of the same dimension, the absolute value of the Jacobian determinant appears in the volume scaling factor:

```text
dV_y = |det(J_f(x))| dV_x
```

Here `dV_x` and `dV_y` are volume elements in the two coordinate systems; the formula describes the volume change factor at point `x`.

This formula requires appropriate differentiability and invertibility conditions; it does not apply directly to rectangular mappings.

## 14. Checking the Jacobian with finite differences

When implementing a multi-output function in a program, one can approximately check each column of the Jacobian using central finite differences.

Let `eⱼ` be the unit vector along the `j`-th input coordinate. When `h` is small:

```text
∂f/∂xⱼ ≈ [f(x+h eⱼ)-f(x-h eⱼ)]/(2h)
```

The right-hand side is an `m`-dimensional vector approximating the `j`-th column of the Jacobian. Repeating for `j=1,...,n` yields an `m×n` matrix.

Pseudocode:

```text
numerical_jacobian(f, x, h):
    y = f(x)
    m = length(y)
    n = length(x)
    J = zeros(m, n)

    for j = 1 .. n:
        e = zero_vector(n)
        e[j] = 1
        J[:, j] = (f(x + h*e) - f(x - h*e)) / (2*h)

    return J
```

Choosing `h` too large increases approximation error; choosing `h` too small can allow rounding error to dominate. Numerical checking is only a bug-detection tool, not a replacement for proofs or condition analysis of the problem.

## 15. Procedure for constructing a Jacobian matrix

1. Clearly write the mapping `f:ℝⁿ→ℝᵐ` and list the order of input variables.
2. Separate the output into component functions `f₁,...,fₘ`.
3. Compute the partial derivative `∂fᵢ/∂xⱼ` for each output/input pair.
4. Place the derivatives of the same output on the same row.
5. Place the derivatives with respect to the same input variable in the same column.
6. Verify that the resulting dimensions are `m×n`.
7. If the Jacobian at a point is needed, substitute the point coordinates after differentiating.
8. If the mapping is a composition, apply `J_(g∘f)(x)=J_g(f(x))J_f(x)` and check intermediate dimensions.
9. If directional sensitivity along `v` is needed, compute `J_f(x)v`.
10. If the Jacobian is square and local invertibility needs to be checked, examine `det(J_f(x))` together with the hypotheses of the inverse function theorem.
11. If the result is used in numerical code, it can be cross-checked with finite differences using several reasonable step sizes `h`.

## 16. Common mistakes

1. **Swapping Jacobian dimensions:** for `f:ℝⁿ→ℝᵐ`, the matrix under this convention has size `m×n`.
2. **Placing input variables as rows and outputs as columns:** this lesson uses column input/output vectors; Jacobian rows correspond to outputs.
3. **Confusing the Jacobian with the gradient:** the standard gradient of a scalar function is usually a column vector; the Jacobian of a scalar function under this convention is a row.
4. **Differentiating with respect to only one variable:** derivatives of all outputs with respect to all inputs must be computed.
5. **Substituting point coordinates before differentiating:** one should generally differentiate the general expression first and substitute the point afterwards to avoid losing variable dependence information.
6. **Assuming existence of all partial derivatives suffices for differentiability:** differentiability must be checked; continuity of partial derivatives in a neighborhood is a familiar sufficient condition.
7. **Applying the chain rule in the wrong order:** for `g∘f`, the product is `J_g(f(x))J_f(x)`.
8. **Omitting the argument `f(x)` of the outer Jacobian:** `J_g` must be evaluated at the output of `f`.
9. **Assuming Jacobians are always square:** multi-output mappings often have rectangular matrices.
10. **Computing determinants for rectangular matrices:** determinants are only defined for square matrices.
11. **Concluding a mapping is not invertible solely because the Jacobian determinant is `0` at a point:** the inverse function theorem does not apply, but that alone is insufficient to conclude there is no local inverse.
12. **Confusing linear approximation with the exact value:** the formula `f(x+h)≈f(x)+Jh` is good only when `h` is small enough and higher-order remainders are negligible.
13. **Forgetting the transpose in gradient backpropagation:** with column gradients and an `m×n` Jacobian, the formula is `∇_xL=Jᵀ∇_yL`.
14. **Using the wrong input variable order:** changing the order of input columns alters the interpretation of the Jacobian.

## 17. Self-check

1. For `f:ℝⁿ→ℝᵐ`, what are the dimensions of the Jacobian? Answer: `m×n`.
2. What is the entry at row `i`, column `j`? `∂fᵢ/∂xⱼ`.
3. What does row `i` describe? The sensitivity of the `i`-th output with respect to all inputs.
4. If `f:ℝ³→ℝ²`, what size does the Jacobian have? `2×3`.
5. If `f(x,y)=(x²+y,xy)`, what is the Jacobian? `[[2x,1],[y,x]]`.
6. How is linearization at `x` written? `f(x+h)≈f(x)+J_f(x)h`.
7. What matrix form does the total differential have? `df=J_f(x)dx`.
8. What is the chain rule for `g∘f`? `J_(g∘f)(x)=J_g(f(x))J_f(x)`.
9. How is the directional derivative along `v` computed? `Df(x)[v]=J_f(x)v`.
10. What bounds the Jacobian rank from above? `min(m,n)`.
11. When can the Jacobian determinant be considered? When `m=n`.
12. What does the condition `det(J_f(x₀))≠0` imply if `f` is continuously differentiable near `x₀`? The mapping has a locally differentiable inverse around the corresponding point.
13. What is the Jacobian of an affine mapping `f(x)=Ax+b`? `A`.
14. If `y=f(x)` and `L=L(y)`, with column gradients, what is the input gradient? `∇_xL=J_f(x)ᵀ∇_yL`.
15. How does central finite difference approximate the `j`-th column? `[f(x+heⱼ)-f(x-heⱼ)]/(2h)`.

The Jacobian matrix gathers partial derivatives of every output with respect to every input into a local linear transformation. Its dimensions are number of outputs by number of inputs; multiplying Jacobians obeys the chain rule and allows computing sensitivities of composite mappings. When using it, fix variable ordering, verify dimensions, distinguish the Jacobian from the gradient, and remember that linear approximation only describes behavior near the point under consideration.
