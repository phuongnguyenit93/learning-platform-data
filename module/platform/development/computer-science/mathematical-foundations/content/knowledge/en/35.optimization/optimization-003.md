# Local minima, global minima, and solution existence

In the **Computer Science Mathematical Foundations** module, optimization studies how to choose inputs so that an objective function attains its smallest or largest value. These problems arise when minimizing loss functions in machine learning, allocating resources, scheduling, routing, and tuning system parameters. Three questions need to be kept separate: whether a point is optimal in a local neighborhood, whether it is optimal over the entire feasible region, and whether any optimal point actually exists. An algorithm finding a stationary point or a very small value does not automatically prove that a global solution exists or has been found.

## 1. Optimization problems and feasible regions

Given an objective function `f:D→ℝ`, where `D⊆ℝⁿ` is the feasible region. A minimization problem has the form:

```text
minimize   f(x)
subject to x ∈ D
```

We call `x∈D` a **feasible point**. The value `f(x)` is the objective value at that point. The set `D` may be all of `ℝⁿ`, a region bounded by inequalities, a plane, a discrete set, or another structured set.

In constrained optimization, we only compare points belonging to `D`. A point may have a smaller value outside `D`, but a point outside the feasible region is not a solution to the problem.

For example, if `x` is the number of servers allocated to a service and the total budget only allows `1≤x≤10`, then the feasible region is `D=[1,10]` (or the integers from `1` to `10` if the number of servers must be an integer). The objective function may be cost, latency, or a combination of multiple criteria.

## 2. Global minimum

A point `x*∈D` is a **global minimizer** of `f` on `D` if:

```text
f(x*) ≤ f(x)  với mọi x ∈ D
```

This means no feasible point yields a smaller objective value than `x*`.

The value `f(x*)` is called the **global minimum value**. One must distinguish between the minimizer and the minimum value:

- `x*` is the input point achieving the solution.
- `f(x*)` is the smallest value of the function.

The set of all global minimizers is commonly denoted:

```text
argmin_{x∈D} f(x)
```

If multiple points achieve the same smallest value, `argmin` contains all of those points. The minimum value can still be unique even when the point achieving it is not unique.

## 3. Local minimum

A point `x*∈D` is a **local minimizer** if there exists a radius `ε>0` such that:

```text
f(x*) ≤ f(x)
với mọi x ∈ D và ||x-x*|| < ε
```

We only compare `x*` against feasible points sufficiently close to it. Therefore, a local minimum does not need to be the best point over the entire domain.

If the inequality is strict for all `x≠x*` sufficiently close and in `D`, we call it a **strict local minimizer**. Similarly, replacing `≤` with `<` in the global definition gives a strict global minimizer.

In constrained problems, neighborhoods are always considered relative to `D`. A boundary point can be a local minimum even if the gradient is not zero.

### 3.1. Example: a local minimum that is not a global minimum

Consider a feasible region disconnected into two intervals:

```text
D = [-2,-1] ∪ [1,2]
f(x) = x
```

On the component `[1,2]`, the point `x=1` is a local minimum relative to `D`: one can choose a radius smaller than `2` so that the neighborhood of `1` in `D` contains only points in `[1,2]`, and all those points have values at least `1`.

However, on the component `[-2,-1]`, the point `x=-2` has value `-2`, which is smaller than `f(1)=1`. Thus `x=1` is not a global minimum; the global minimum is attained at `x=-2`.

This example emphasizes that "local" always depends on the neighborhood within the feasible region, while "global" considers all feasible points.

## 4. Infimum and minimum: the smallest value may not be attained

The **infimum** (greatest lower bound) of the value set `f(D)` is the largest number among all lower bounds of that set. Notation:

```text
inf_{x∈D} f(x)
```

The infimum is the best lower bound, but there may not be a point that attains it. A **minimum** exists only when there is `x*∈D` such that `f(x*)=inf f(D)`.

Example:

```text
D = (0,1)
f(x) = x²
```

We have `inf_{x∈D} f(x)=0`, because the values can get arbitrarily close to `0`. But `x=0` does not belong to `D`, so no point attains the value `0`. The problem has no global minimum even though the infimum is finite.

Conversely, with `D=[0,1]` and the same function `f(x)=x²`, the point `x*=0` belongs to the domain and attains the value `0`; therefore the minimum exists.

This is an important distinction in numerical optimization: a sequence of solutions whose objective values approach the infimum does not guarantee an optimal solution exists in the domain.

## 5. Global and local minima on a graph

For a single-variable function, local minima often appear at the bottom of a "valley" of the graph. The global minimum is the lowest point across the entire domain.

```text
Giá trị f(x)
   ^
   |       __
   |  __  /  \       __
   | /  \/    \_____/  \
   |/                     \__
   +----------------------------> x
      đáy cục bộ       đáy thấp nhất
```

A graph can have multiple local bottoms at different heights. Algorithms relying on local derivative information typically find a stationary point or a local minimum; concluding global optimality requires additional structure such as convexity, or a comparison proof across the entire domain.

## 6. Weierstrass extreme value theorem

A fundamental sufficient condition guaranteeing that a minimum and maximum exist is the Weierstrass theorem.

**Weierstrass Theorem.** If `D` is a compact, non-empty set in `ℝⁿ` and `f:D→ℝ` is continuous, then there exist `x_min,x_max∈D` such that:

```text
f(x_min) ≤ f(x) ≤ f(x_max)
với mọi x ∈ D
```

Therefore, a continuous function on a compact set attains both its minimum value and its maximum value.

In `ℝⁿ`, a compact set is equivalent to a **closed and bounded** set (Heine–Borel theorem). Thus, an easy-to-check condition is:

- `D` is non-empty, closed, and bounded.
- `f` is continuous on `D`.

When both conditions hold, we know a global solution exists, even before knowing where it lies or what formula can compute it.

### 6.1. Why does compactness matter?

A closed set contains its limit points; boundedness prevents points from escaping to infinity. These two properties ensure that from a sequence of feasible points, one can extract a subsequence converging to a point still inside the domain.

If `x_k` is a sequence of points for which `f(x_k)` approaches the infimum, compactness allows taking a convergent subsequence `x_{k_j}→x*∈D`. Continuity implies:

```text
f(x*) = lim_j f(x_{k_j}) = inf_{x∈D} f(x)
```

Thus `x*` attains the infimum and is a global minimum. A similar argument applies to the supremum to prove a maximum exists.

## 7. Example applying Weierstrass

Consider:

```text
f(x,y) = x² + 2y² - 2x + 4y
D = [0,2] × [-2,1]
```

The domain `D` is a closed and bounded rectangle, hence compact. The function `f` is a polynomial, hence continuous. By Weierstrass, `f` attains both a minimum and a maximum on `D`.

We can complete the search for the minimum by completing the square:

```text
f(x,y) = (x-1)² + 2(y+1)² - 3
```

The point `(1,-1)` belongs to `D` and makes both squares `0`. Therefore:

```text
min_D f = -3, đạt duy nhất tại (1,-1)
```

The theorem guarantees existence before we find the specific point; algebraic manipulation gives the solution and optimal value in this example.

## 8. What can happen when the domain is not compact?

Compactness is sufficient but not necessary. If the domain is not compact, a minimum may still exist, though we cannot directly apply the Weierstrass theorem.

**Non-closed domain:**

```text
D = (0,1),  f(x)=x
```

The infimum is `0` but is not attained because `0∉D`.

**Unbounded domain that still has a solution:**

```text
D = ℝ,  f(x)=x²
```

The domain is unbounded, yet `x*=0` is a global minimum.

**Unbounded domain with no minimum:**

```text
D = ℝ,  f(x)=e^x
```

We have `inf f(D)=0`, yet `e^x>0` for all finite `x`; the value `0` is only approached as `x→−∞`.

Thus, non-compactness does not mean no solution exists. It only means the simple sufficient condition of Weierstrass is not satisfied; another argument or an additional condition is needed.

## 9. Coercivity guarantees existence on closed unbounded domains

An important tool replacing boundedness of the domain is **coercivity**. A function `f:D→ℝ` is called coercive on `D⊆ℝⁿ` if:

```text
f(x) → +∞ khi ||x|| → ∞ và x∈D
```

In other words, the function value grows without bound as feasible points move far out toward infinity.

**Proposition.** If `D` is a closed, non-empty set and `f` is continuous and coercive on `D`, then `f` attains a global minimum on `D`.

Proof idea: pick a feasible point `x₀`. Because `f` is coercive, all sufficiently distant points have `f(x)>f(x₀)`. Hence we only need to search for the minimum in a sublevel set:

```text
K = {x∈D | f(x)≤f(x₀)}
```

The set `K` is closed because `D` is closed and `f` is continuous; it is bounded because `f` is coercive; and it is non-empty because it contains `x₀`. Thus `K` is compact. By Weierstrass, `f` attains a minimum on `K`. Every point outside `K` has value greater than `f(x₀)`, so the minimizer on `K` is also a global minimizer on `D`.

### 9.1. Quadratic function example

With:

```text
f(x)=x²+3x+5
D=ℝ
```

As `|x|→∞`, we have `f(x)→∞`; the function is coercive. Completing the square:

```text
f(x)=(x+3/2)²+11/4
```

Therefore, the global minimum is attained at `x*=-3/2`, with value `11/4`, even though the domain `ℝ` is unbounded.

## 10. Lower semicontinuity and general versions

Continuity of `f` is the sufficient condition in Weierstrass. To guarantee a minimum, it can be relaxed to **lower semicontinuity**.

A function `f:D→ℝ∪{+∞}` is lower semicontinuous at `x` if for every sequence `x_k→x` in `D`:

```text
f(x) ≤ lim inf_(k→∞) f(x_k)
```

Intuition: when approaching `x`, the lower limit of nearby values cannot be smaller than the value at `x`. A lower semicontinuous function on a non-empty compact set, taking no `−∞` values and having a finite infimum, attains its infimum.

This concept is useful when the objective function has upward jump discontinuities or when constraints are described by an extended function taking `+∞` outside the feasible region.

One should not replace lower semicontinuity with upper semicontinuity when proving the existence of a minimum; the two concepts play dual roles for minima and maxima.

## 11. Stationary points and first-order derivative conditions

Derivative conditions help find minimum candidates, though necessary conditions must be distinguished from sufficient conditions.

**Fermat's Theorem (first-order necessary condition).** If `f` is differentiable on an open neighborhood of `x*` in `ℝⁿ` and `x*` is an unconstrained local minimum, then:

```text
∇f(x*) = 0
```

A point satisfying `∇f(x)=0` is called a **stationary point**. Every local minimum in an open differentiable domain is a stationary point, but not every stationary point is a minimum.

Examples:

- `f(x)=x²` has stationary point `0`, which is a global minimum.
- `f(x)=−x²` has stationary point `0`, which is a local maximum.
- `f(x)=x³` has stationary point `0`, which is neither a minimum nor a maximum.

On the boundary of a feasible region, the gradient need not be `0`. For example, `f(x)=x` on `[0,1]` attains its minimum at `x=0`, yet `f'(0)=1`.

## 12. Second-order derivative conditions

Suppose `f` has continuous second-order derivatives near a stationary point `x*`. The Hessian matrix is:

```text
∇²f(x*) = [∂²f/∂xᵢ∂xⱼ]ᵢⱼ
```

For a local minimum in an open domain:

- If `x*` is a local minimum and the Hessian exists, the Hessian must be positive semidefinite (PSD).
- If `∇f(x*)=0` and the Hessian is positive definite (PD), then `x*` is a strict local minimum.
- If the Hessian is negative definite, the stationary point is a strict local maximum.
- If the Hessian is indefinite, the stationary point is a saddle point, neither a minimum nor a maximum.

If the Hessian is only positive semidefinite, the second-order test is often inconclusive. For example, `f(x)=x⁴` has Hessian `0` at `0`, yet `0` is still a strict minimum.

### 12.1. Two-variable example

Given:

```text
f(x,y)=x²+3y²
```

Gradient and Hessian:

```text
∇f(x,y) = (2x, 6y)ᵀ
∇²f(x,y) = [2  0]
           [0  6]
```

The only stationary point is `(0,0)`. The Hessian has two positive eigenvalues `2` and `6`, so it is positive definite. The point `(0,0)` is a strict local minimum; moreover, since a sum of two squares is non-negative, it is also the global minimum.

## 13. Constraints and minima on the boundary

For the problem:

```text
minimize f(x)
subject to x∈D
```

minimum conditions are considered relative to `D`. An optimal point may lie in the interior of the domain or on the boundary.

Example:

```text
f(x,y)=x²+y²
D={(x,y) | x≥1}
```

The point `(1,0)` is the global minimum on `D`, because every feasible point has `x²+y²≥1`. The gradient there is `(2,0)`, which is not `0`; the point lies on the boundary `x=1`.

In smooth constrained problems, optimality conditions are often described using gradients and constraint normals. The Karush–Kuhn–Tucker (KKT) conditions are a system of necessary conditions under suitable regularity assumptions. One cannot apply KKT mechanically if regularity conditions fail; one must also distinguish whether KKT is necessary or sufficient depending on the convex structure of the problem.

## 14. Convex functions: local minima are global minima

Let `C⊆ℝⁿ` be a convex set. A function `f:C→ℝ` is **convex** if for all `x,y∈C` and `λ∈[0,1]`:

```text
f(λx+(1-λ)y) ≤ λf(x)+(1-λ)f(y)
```

The graph of a convex function lies below or coincides with the chord connecting any two points on the graph.

**Key property.** For a convex function on a convex set, every local minimum is a global minimum.

Idea: suppose `x*` is a local minimum but there exists `y` with `f(y)<f(x*)`. For `λ` sufficiently small and positive, the point `z=λy+(1−λ)x*` lies close to `x*`. Convexity gives:

```text
f(z) ≤ λf(y)+(1-λ)f(x*) < f(x*)
```

This contradicts local minimality. Therefore no better point `y` can exist; `x*` must be a global minimum.

### 14.1. Strict convexity and uniqueness

A function `f` is **strictly convex** if for `x≠y` and `λ∈(0,1)`:

```text
f(λx+(1-λ)y) < λf(x)+(1-λ)f(y)
```

If a strictly convex function attains a minimum on a convex set, that minimizer is unique. If there were two distinct minimizers, the midpoint between them would have a value strictly smaller than the minimum value, creating a contradiction.

For a twice-differentiable function on an open convex set, a PSD Hessian everywhere is a sufficient condition for convexity; a PD Hessian everywhere is a sufficient condition for strict convexity on appropriate domains. The PD Hessian condition is a strong criterion; strict convexity does not necessarily require the Hessian to be PD at every point.

## 15. Convexity does not automatically guarantee solution existence

Convexity helps distinguish local minima from global minima, but it does not by itself guarantee a point attains the minimum.

Example:

```text
D=(0,1)
f(x)=x²
```

The function is strictly convex on the convex domain `D`, yet the infimum is `0` and is not attained because `0` is not in the domain. Hence the problem has no minimizer.

To have both globality and existence, one must combine convex structure with a suitable existence condition, such as a compact domain and continuous function, or a closed domain together with a coercive function.

## 16. Minimization algorithms and limits of conclusions

Gradient descent updates:

```text
x_{k+1}=x_k-η_k∇f(x_k)
```

Here `η_k>0` is the learning rate or step size. For unconstrained problems, the algorithm typically heads toward points with small gradients; for constrained problems, projection or another constraint-handling method may be needed.

An algorithm converging to a stationary point does not by itself prove that point is a global minimum. Stronger conclusions require assumptions about the objective function, step sizes, and algorithm.

- For a differentiable convex function, a stationary point is a global minimum.
- For a strictly convex function, if a minimum exists, it is unique.
- For a non-convex function, gradient descent may stop at a local minimum, a saddle point, or a small-gradient region.
- For a coercive and continuous function on a closed domain, a global solution can be guaranteed to exist; this does not automatically guarantee a specific algorithm will find it.

In numerical optimization, one must also distinguish convergence of the point sequence, convergence of objective values, and convergence to a solution. These three concepts are related but not identical without compactness or regularity assumptions.

## 17. Synthesis example: optimizing a convex function on a closed interval

Consider:

```text
f(x)=(x-3)²+2
D=[0,5]
```

The domain `D` is compact and `f` is continuous, so Weierstrass guarantees a minimum exists. The function is strictly convex because `f''(x)=2>0`. The stationary point `f'(x)=2(x-3)=0` gives `x*=3`, which belongs to `D`.

Value:

```text
f(3)=2
```

Because the function is convex, the stationary point is a global minimum; because it is strictly convex, the solution is unique.

If the domain is changed to `D=[0,2]`, the stationary point `3` is infeasible. The function decreases on `[0,2]`, so the minimum is attained at the boundary `x=2`, with `f(2)=3`. This shows that boundaries must also be examined when the domain is constrained.

## 18. Concept comparison table

| Concept | Compared over which domain? | Condition / meaning |
|---|---|---|
| Local minimum | A neighborhood of the point, intersected with `D` | No closer point in `D` yields a smaller value |
| Global minimum | All of `D` | No feasible point yields a smaller value |
| Strict local minimum | A neighborhood | Every other nearby point has a strictly larger value |
| Infimum | Value set `f(D)` | Greatest lower bound, not necessarily attained |
| Minimum | Value set `f(D)` | Infimum attained at least at one point in `D` |
| Stationary point | Point in open domain, differentiable function | `∇f(x)=0`; insufficient to conclude a minimum |

## 19. Process for analyzing a minimization problem

1. Identify the objective function `f` and feasible region `D`.
2. Check whether the domain is non-empty, closed, bounded, or compact.
3. Check the continuity of `f` on the domain.
4. If the domain is compact and the function is continuous, conclude a minimum exists by Weierstrass.
5. If the domain is closed but unbounded, check coercivity or compactness of a sublevel set.
6. Distinguish infimum from minimum; check whether the point attaining the lower bound belongs to `D`.
7. Find interior candidates using the condition `∇f=0` if the function is differentiable.
8. Check the Hessian to classify stationary points when second-order assumptions hold.
9. Examine boundary points and constraint conditions separately.
10. If the function is convex on a convex domain, use the property that local minima are global minima.
11. If the function is strictly convex and a solution exists, conclude the solution is unique.
12. Check the objective value at all necessary candidates and interpret the solution in context.

## 20. Common mistakes

1. **Equating local minima with global minima:** the best point in a neighborhood can be worse than a distant point.
2. **Confusing the minimizer with the minimum value:** `x*` is the point, `f(x*)` is the value.
3. **Confusing infimum with minimum:** the infimum may not be attained if the domain does not contain the limit point.
4. **Assuming every problem with a continuous function has a solution:** additional conditions on the domain, such as compactness, are needed.
5. **Assuming a non-compact domain has no solution:** `x²` on `ℝ` still attains a minimum at `0`.
6. **Treating `∇f=0` as sufficient:** a stationary point can be a maximum or a saddle point.
7. **Ignoring the boundary of the feasible region:** constrained solutions often lie on the boundary where the gradient is not necessarily `0`.
8. **Assuming convexity automatically guarantees solution existence:** a convex function on an open domain may still only have an infimum.
9. **Confusing sufficient conditions with necessary conditions:** compactness and continuity are sufficient conditions of Weierstrass, not necessary conditions.
10. **Using KKT without checking regularity conditions:** KKT requires suitable assumptions and its necessary/sufficient role depends on the problem.
11. **Taking algorithm convergence as proof of global optimality:** convexity assumptions or another proof are needed.
12. **Overlooking coercivity on closed domains:** this is an important way to prove existence when the domain is unbounded.

## 21. Self-check

1. How is a global minimum of `f` on `D` defined? Answer: `f(x*)≤f(x)` for all `x∈D`.
2. Which points does a local minimum compare against? Feasible points in a neighborhood of `x*`.
3. What does `argmin` represent? The set of points attaining the minimum value.
4. Must the infimum necessarily be attained? No.
5. For `f(x)=x²` on `(0,1)`, is the infimum a minimum? No; the infimum is `0`, but `0` is not in the domain.
6. What basic conditions does the Weierstrass theorem require? A compact, non-empty domain and a continuous function.
7. What characterizes a compact set in `ℝⁿ`? Closed and bounded.
8. Can an unbounded domain still have a minimum? Yes; for example, `x²` on `ℝ`.
9. What does coercivity mean? The function approaches `+∞` as the norm of feasible points approaches infinity.
10. What is the first-order necessary condition for an unconstrained minimum in an open domain? `∇f(x*)=0`.
11. What does a positive definite Hessian at a stationary point imply? A strict local minimum.
12. Is a positive semidefinite Hessian always sufficient to conclude a minimum? No; the second-order test may be inconclusive.
13. For a convex function on a convex set, is a local minimum global? Yes.
14. Can a strictly convex function have two different global minimizers? No, if a minimum exists.
15. Does convexity automatically guarantee solution existence? No; additional existence conditions are needed.
16. Why might a boundary solution not satisfy `∇f=0`? This form of Fermat's condition applies to local minima in an unconstrained open domain.

A local minimum only compares feasible points near the solution, whereas a global minimum compares across the entire domain. The infimum is the best lower bound, becoming a minimum only when a point attains it. Continuity on a compact domain is the classic sufficient condition for a solution to exist; on closed unbounded domains, coercivity can replace boundedness. Convexity elevates local conclusions to global ones, though by itself it does not guarantee a solution is attained. When analyzing a problem, keep existence, optimality, and solution-finding methods clearly separated.
