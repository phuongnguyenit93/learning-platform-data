# Gradient Descent for Differentiable Optimization

**Gradient descent** is a technique for solving differentiable optimization problems by repeatedly updating variables in the **direction opposite the gradient** of the objective function. For sufficiently smooth functions, taking a small step in this direction decreases the objective value; however, guaranteeing convergence requires analyzing **step size, smoothness, convexity, and stopping criteria**. In Java programming, verifying gradients, handling non-finite floating-point numbers, and validating results against analytical solutions are just as important as the optimization loop itself.

This lesson belongs to the **Numerical Algorithms** group of Computer Science Algorithms. Contents cover multivariable optimization, partial derivatives and gradients, the descent lemma and learning rate conditions, fixed steps and **Armijo backtracking**, convergence in convex/strongly convex/non-convex settings, ridge regression, finite-difference gradient checking, stopping rules, standalone **Java 17+** code with independent verification tests, failure modes, and exercises with solutions.

## 1. Problem Model and Gradient

Given a real-valued function:

`f: R^d → R`.

The unconstrained optimization goal is to find:

`x* ∈ argmin_(x∈R^d) f(x)`.

The variable vector `x=(x₁,…,x_d)` has d coordinates; `f(x)` is a real scalar. If f is differentiable, the gradient at x is the vector of partial derivatives:

`∇f(x)=[∂f/∂x₁,…,∂f/∂x_d]ᵀ`.

For a direction v with Euclidean norm 1, the directional derivative is:

`D_v f(x)=∇f(x)ᵀv`.

By Cauchy–Schwarz, the direction minimizing the directional derivative is:

`v=−∇f(x)/||∇f(x)||₂`,

when the gradient is nonzero. Therefore **−gradient** is the **locally steepest descent direction in the Euclidean norm**. This conclusion does not mean taking an arbitrarily long step in that direction will always decrease f.

**Single-variable example.** Given `f(x)=(x−3)²`. We have `f'(x)=2(x−3)`. At x=0, f'(0)=−6 so stepping along `−f'(0)` increases x, moving toward the optimum x*=3.

**Two-variable example.** Given:

`f(x,y)=(x−3)²+2(y+2)²`.

Gradient:

`∇f(x,y)=[2(x−3),4(y+2)]ᵀ`.

The global minimum is (3,−2) with f*=0. The two variables have different curvatures, so a safe learning step must account for the steeper curvature direction.

### Definitions of Two Terms

- **Stationary point:** `∇f(x)=0`. In non-convex problems, a stationary point can be a minimum, maximum, or saddle point.
- **Global optimum:** a point x* such that `f(x*)≤f(x)` for all x in the domain. Do not equate the two concepts.

## 2. Gradient Descent Formula and Meaning of Learning Rate

At iteration k:

`g_k=∇f(x_k)`,

`x_(k+1)=x_k−η_k g_k`,

where `η_k>0` is the **learning rate / step size**. The **minus** sign is crucial; writing a plus sign turns it into gradient ascent, moving in the direction of locally increasing f.

One update requires:

1. Compute the gradient at the **current x**.
2. Choose the learning rate.
3. Compute all coordinates of the new x **simultaneously** from the old x.
4. Evaluate stopping criteria or continue.

**Never update x[0] and then use the new x[0] to compute the gradient for x[1]** when the formula requires a synchronous gradient at x_k. Compute the gradient into a separate array before mutating x.

### Hand-Calculation Example with η=0.25

At (0,0), the gradient is (−6,8). Thus:

`(x₁,y₁)=(0,0)−0.25(−6,8)=(1.5,−2)`.

Objective value decreases from:

`f(0,0)=9+8=17`

down to:

`f(1.5,−2)=2.25`.

Subsequent steps:

| Step k | x_k | y_k | f(x_k,y_k) |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 17 |
| 1 | 1.5 | −2 | 2.25 |
| 2 | 2.25 | −2 | 0.5625 |
| 3 | 2.625 | −2 | 0.140625 |
| 4 | 2.8125 | −2 | 0.03515625 |
| 5 | 2.90625 | −2 | 0.0087890625 |

From step 1 onward, y=−2 stays fixed. Coordinate x satisfies `x_(k+1)=0.5x_k+1.5`, so:

`x_k=3−3·(1/2)^k`.

The sequence approaches 3 without reaching exact 3 in finitely many steps in this setting.

### Too Large a Step Can Increase Loss

If from (0,0) we use `η=1`:

`(x₁,y₁)=(6,−8)`,

`f(6,−8)=9+72=81>17`.

The direction is still −gradient, yet the step overshoots the optimum. Thus **the right direction does not substitute for choosing an appropriate step size**.

## 3. Computing Gradients Correctly

The gradient is the derivative of the **specific objective function**, not the value f(x) itself, and not an arbitrary derivative.

Rules to remember:

- `d(x²)/dx=2x`.
- `d((x−a)²)/dx=2(x−a)`.
- `d((1/2)(x−a)²)/dx=x−a`.
- `d(exp x)/dx=exp x`.
- `d(log x)/dx=1/x`, x>0.
- `d(sin x)/dx=cos x`.
- `d[g(h(x))]/dx=g'(h(x))h'(x)` (chain rule).
- `∇(f₁+f₂)=∇f₁+∇f₂`.
- `∇[(1/2)||Ax−b||₂²]=Aᵀ(Ax−b)`.

**Chain rule example:**

`f(x,y)=(x²+3y−4)²`.

Let `u=x²+3y−4`, giving:

`∂f/∂x=2u·2x=4x(x²+3y−4)`,

`∂f/∂y=2u·3=6(x²+3y−4)`.

Omitting a chain-rule factor makes the algorithm optimize in the **wrong direction**. On large-data problems, gradient bugs can be very hard to spot from final loss alone; always verify with finite differences before optimizing.

## 4. L-Smoothness and Sufficient Descent Conditions

Suppose the gradient of f is **L-Lipschitz** in the relevant region:

`||∇f(u)−∇f(v)||₂≤L||u−v||₂`,

with `L>0`. Then f is called **L-smooth**. We have the **descent lemma**:

`f(y)≤f(x)+∇f(x)ᵀ(y−x)+(L/2)||y−x||₂²`.

Set `g=∇f(x)` and `y=x−ηg`. Substituting gives:

`f(x−ηg)≤f(x)−η(1−Lη/2)||g||₂²`.

This is the mathematical foundation for choosing learning rates.

- For `0<η<2/L`, the coefficient before `||g||²` is positive; if g≠0, f **strictly decreases** in exact real arithmetic.
- For `0<η≤1/L`, we have:

`f(x−ηg)≤f(x)−(η/2)||g||₂²`.

Step `η=1/L` is a common simple choice with guarantees. However, **differentiable f does not automatically possess a finite global L across all of R^d**. When the domain is large, curvature varies, or L is unknown, use an adaptive step-search strategy.

### Quadratic Case

For:

`f(x,y)=(x−3)²+2(y+2)²`,

Hessian `H=diag(2,4)`, so L=4. Hence `0<η<0.5` is the safe range per the descent lemma. Step 0.25 satisfies it, step 1 does not.

### Step Bound for a 1D Quadratic

Consider:

`f(x)=(λ/2)(x−x*)²` with λ>0.

We have:

`x_new−x*=(1−ηλ)(x−x*)`.

Let `e_k=x_k−x*`:

`e_(k+1)=(1−ηλ)e_k`.

The sequence converges if `|1−ηλ|<1`, equivalent to `0<η<2/λ`. When η is too large, error alternates sign and grows, causing divergence.

## 5. Convex, Strongly Convex, and Non-Convex

A **convex function** satisfies:

`f(tx+(1−t)y)≤tf(x)+(1−t)f(y)`,

for all x,y and t∈[0,1]. If f is differentiable and convex on an unconstrained domain, any point with `∇f(x)=0` is a global optimum.

A **μ-strongly convex** function with μ>0 satisfies:

`f(y)≥f(x)+∇f(x)ᵀ(y−x)+(μ/2)||y−x||₂²`.

If a strongly convex problem has a minimum, that minimum is unique. For f both μ-strongly convex and L-smooth, gradient descent with step `1/L` converges **linearly** in function value gap:

`f(x_k)−f*≤(1−μ/L)^k(f(x₀)−f*)`.

The ratio `κ=L/μ` is called the **condition number**. If κ is large, convergence can be slow due to directions with disparate curvatures. Feature scaling or preconditioning can improve optimization conditioning.

**Non-convex functions** can have many non-optimal stationary points. Example:

`f(x,y)=x²−y²`.

Gradient `[2x,−2y]` equals 0 at (0,0), yet f(0,1)=−1<0=f(0,0). Thus (0,0) is a **saddle point**. An algorithm stopping on a small gradient will stop there and **by no means proves that point is a minimum**.

Distinguish:

- **Decreasing f per step:** provable via L-smoothness or Armijo.
- **Approaching a stationary point:** achievable under suitable smoothness, lower-bound, and learning-rate assumptions.
- **Global optimality:** requires stronger structure, such as convexity and optimality conditions.

## 6. Choosing Learning Rate and Variable Scaling

Learning rate η can be:

- **Too small:** tiny progress per step, slow speed, easily hits iteration limit.
- **Appropriate:** steady decrease.
- **Too large:** overshoots minimum, increases f, oscillates or diverges.
- **Negative:** turns descent into ascent, violating the algorithm's contract.

When variables have vastly different scales, gradient magnitudes across dimensions diverge sharply. For instance, one variable in meters and another in micrometers: the same η may be tiny for one coordinate and huge for the other. Remedies:

1. Standardize features before regression.
2. Scale/reparameterize variables so axes have comparable curvature.
3. Where problem structure permits, use a **preconditioned gradient** instead of a single scalar step for all coordinates.
4. Use **backtracking line search** to reduce reliance on guessing a fixed η.

Do not tweak η just to make initial loss drop if gradient computation or data scaling is wrong.

## 7. Armijo Backtracking: Line Search Guaranteeing Descent

An adaptive way to pick η is **Armijo line search**. Given `g=∇f(x)` and two parameters:

`c∈(0,1)` and `β∈(0,1)`.

Start with `η=η₀`, test:

`candidate=x−ηg`.

Accept the new point only when:

`f(candidate)≤f(x)−cη||g||₂²`.

Otherwise, update `η←βη` and retry.

Pseudocode:

~~~text
BACKTRACKING_GRADIENT_DESCENT(f, gradient, x):
    g = gradient(x)
    if norm(g) <= tolerance: return x

    step = initialStep
    while step >= minStep:
        candidate = x - step * g
        if candidate is finite and candidate != x:
            if f(candidate) is finite and
                    f(candidate) <= f(x) - c*step*norm(g)^2:
                accept candidate
                return candidate
        step = step * beta

    report LINE_SEARCH_FAILED
~~~

**Why is this sound?** When g≠0, the directional derivative along `−g` is `−||g||²<0`. For f differentiable in a neighborhood and c∈(0,1), sufficiently small steps satisfy Armijo in ideal real arithmetic. On a computer, however, candidate can coincide with x due to double resolution or new f can round to old f. The Java implementation requires **candidate to actually move** and new f to be **strictly smaller than old f** to reject spurious steps.

### Two-Variable Armijo Example

With f(x,y) from Section 2, at (0,0):

- Try η=1: candidate=(6,−8), f=81, **rejected**.
- Shrink η=0.5: candidate=(3,−4), f=8, **accepted**.

At (3,−4), gradient=(0,−8):

- η=1: candidate=(3,4), f=72, rejected.
- η=0.5: candidate=(3,0), f=8, no decrease, rejected.
- η=0.25: candidate=(3,−2), f=0, accepted.

After **two accepted steps**, we are at the exact optimum with zero gradient.

### When Line Search Fails

If `minStep=1`, step η=1 fails Armijo and η=0.5 cannot be tried. The algorithm must return `LINE_SEARCH_FAILED` and retain the old point, rather than silently updating with an unverified step.

Armijo does not guarantee global optimality on non-convex functions, and trying multiple η incurs higher f evaluation cost than a fixed step.

## 8. Stopping Criteria and Status Meanings

A numerical program must distinguish **condition satisfied** from **cannot or should not continue**.

**GRADIENT_SMALL:** `||∇f(x)||₂≤ε_g`. This checks a stopping condition; it **does not** guarantee a minimum in non-convex problems or at saddle points.

**MAX_ITERATIONS:** iteration limit reached while gradient still exceeds threshold. The program returns the best point reached so far, without claiming desired convergence.

**LINE_SEARCH_FAILED:** within `minStep` limits, no valid step met the condition; or updates hit finite precision limits. Returns the point prior to failure.

### Why Not Check Only |f_new−f_old|?

If η is tiny, f changes very little even while the gradient is still large. Stopping on small loss change is therefore **not** proof of proximity to an optimum. It can be combined with gradient norm and step checks, always interpreted per problem conditions.

### Why Not Rely Only on Small f?

Adding a constant C to f leaves gradients and minimizer locations unchanged, while shifting every f value. A numerically small f does not imply near-optimality when f* is unknown.

### Difference from Root-Finding Bisection

Sign-based bisection maintains a **root-enclosing bracket** and can bound position error by half the width. Standard gradient descent **does not maintain a bracket**. Inferring distance to the optimum from gradient or f value requires extra assumptions like strong convexity.

## 9. Practical Example: Ridge Linear Regression

Suppose we want to fit the model:

`ŷ_i=w t_i+b`

to n data pairs `(t_i,y_i)`.

Objective function:

`J(w,b)= (1/(2n)) Σ_i (w t_i+b−y_i)² + (λ/2)w²`,

with `λ≥0`. Let residual `e_i=w t_i+b−y_i`.

Gradient:

`∂J/∂w = (1/n)Σ_i e_i t_i + λw`,

`∂J/∂b = (1/n)Σ_i e_i`.

**Important:** regularization applies only to w, not to b. Erroneously adding λb to the gradient of b makes the program optimize **a different problem**.

### Example with an Independent Analytical Solution

Take:

~~~text
t = [-2, -1, 0, 1, 2]
y = [-3, -1, 1, 3, 5]
lambda = 0.2
~~~

Samples lie on the line `y=2t+1`. Because mean t=0 and mean t²=2:

`∂J/∂w=(2+0.2)w−4=2.2w−4`,

`∂J/∂b=b−1`.

Optimal solution:

`w*=4/2.2=20/11≈1.818181818`,

`b*=1`.

Objective value at the optimum:

`J(w*,b*)=4/11≈0.3636363636`.

Gradient descent with η=0.4 and gradient tolerance `10^(−10)` converges to these coefficients. This is an **independent cross-check**, because the solution formula comes from setting derivatives to 0, not from running gradient updates.

### Why Is the Optimal Slope Not 2?

When λ=0 and the model fits perfectly, w=2. With λ=0.2, regularization shrinks w toward 0 to reduce parameter magnitude, trading off data-fit error. Consequently the optimal loss is **nonzero**.

## 10. Batch, Mini-Batch, and Stochastic Gradient

**Batch GD:** each update uses the gradient computed over the **entire dataset**. In ridge regression, the loop averages residuals and residual×t products over all n samples.

**Stochastic GD (SGD):** each step uses one sample or a random gradient estimate. Cheaper per step yet introduces noise, needing sampling assumptions and typically different learning-rate schedules.

**Mini-batch GD:** uses a batch of samples to balance computation cost and noise.

The Java code below is **batch gradient descent**, not SGD. Do not call an algorithm “stochastic” merely because it uses sample arrays or `Random` in tests.

## 11. Checking Gradients via Central Finite Differences

If a gradient is written via hand differentiation or backpropagation, verify it independently using **central finite differences**:

`∂f/∂x_i ≈ [f(x+h e_i)−f(x−h e_i)]/(2h)`,

where e_i is the i-th standard unit vector.

For double and moderately scaled smooth functions, try:

`h=10^(−6)·max(1,|x_i|)`.

Then compare:

`|g_i−g_numeric| ≤ 10^(−5)·max(1,|g_i|)`.

**Do not make h as tiny as possible:** subtracting two nearly equal values causes rounding errors, especially when f is large relative to the difference.

Finite difference serves as a **QA oracle**, not the primary gradient per step, because a d-dimensional gradient requires 2d f evaluations. For non-differentiable functions, bounded domains, or noisy evaluations, the check must be adapted accordingly.

## 12. Floating-Point and API Considerations

- All initial coordinates must be finite; never compute with NaN/Infinity.
- Objective value at the current point and gradient must be finite.
- Sum of squared gradient entries `Σg_i²` can overflow even when every g_i is finite; the demo checks this.
- Updated candidate can contain Infinity, or **equal x identically** when double lacks resolution. In that case, reject the spurious step.
- All gradient components must be computed from the **same x**. The code uses a dedicated gradient array prefilled with NaN before each call to catch gradient implementations that forget to assign a component.
- Objective value and gradient must follow the **exact same conventions** such as 1/2 factors, averaging over n samples, and how b is regularized.
- Returned vectors are **defensively copied**, preventing external code from mutating stored results.

This is an educational implementation for moderate-scale data. For massive numerical optimization or severe ill-conditioning, more stable norm computations, data scaling, and preconditioning methods may be needed.

## 13. Java 17+: Multivariable Optimization, Fixed Step, and Armijo

Save as **`GradientDescentDemo.java`**, requiring no libraries outside the JDK. Classes included:

- `Objective`: interface for multivariable differentiable functions.
- `Settings`: learning rate, gradient tolerance, max iterations, Armijo flag, shrink factor, Armijo constant, and minimum step.
- `Result`: coordinates, loss, step count, status, and last step size.
- `DiagonalQuadratic`: strongly convex problem with diagonal Hessian and analytical solution.
- `RidgeObjective`: two-variable ridge linear regression.
- `checkGradient`: independent central difference checker.
- `randomCheck`: 200 quadratics, 100 ridge problems, 150 Armijo problems, and 300 gradient checks.

### Complete Program

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;

public class GradientDescentDemo {
    interface Objective {
        int dimension();
        double value(double[] x);
        void gradient(double[] x, double[] out);
    }

    enum Stop {
        GRADIENT_SMALL, MAX_ITERATIONS, LINE_SEARCH_FAILED
    }

    record Settings(double rate, double tolerance,
            int maxIterations, boolean backtracking,
            double shrink, double armijo, double minStep) {
        Settings {
            if (!Double.isFinite(rate) || rate <= 0.0
                    || !Double.isFinite(tolerance)
                    || tolerance < 0.0 || maxIterations < 1
                    || !Double.isFinite(shrink)
                    || !(shrink > 0 && shrink < 1)
                    || !Double.isFinite(armijo)
                    || !(armijo > 0 && armijo < 1)
                    || !Double.isFinite(minStep)
                    || !(minStep > 0 && minStep <= rate)) {
                throw new IllegalArgumentException("Bad settings");
            }
        }
    }

    record Result(double[] point, double value,
            int iterations, Stop stop, double lastStep) {
        Result { point = point.clone(); }

        @Override
        public double[] point() { return point.clone(); }
    }

    static void dimension(double[] x, int expected) {
        if (x == null || x.length != expected)
            throw new IllegalArgumentException("Wrong dimension");
    }

    static double finiteValue(Objective obj, double[] x) {
        double v = obj.value(x);
        if (!Double.isFinite(v))
            throw new IllegalArgumentException("Nonfinite value");
        return v;
    }

    static double normSquared(double[] g) {
        double sum = 0.0;
        for (double v : g) {
            if (!Double.isFinite(v))
                throw new IllegalArgumentException("Nonfinite gradient");
            sum += v * v;
        }
        if (!Double.isFinite(sum))
            throw new IllegalArgumentException("Norm overflow");
        return sum;
    }

    static Result minimize(
            Objective obj, double[] initial, Settings settings) {
        Objects.requireNonNull(obj, "obj");
        Objects.requireNonNull(settings, "settings");
        if (obj.dimension() <= 0)
            throw new IllegalArgumentException("No variables");
        dimension(initial, obj.dimension());

        double[] x = initial.clone();
        for (double v : x) {
            if (!Double.isFinite(v))
                throw new IllegalArgumentException("Nonfinite input");
        }
        double value = finiteValue(obj, x);
        double[] g = new double[x.length];
        int updates = 0;
        double lastStep = 0.0;

        while (true) {
            Arrays.fill(g, Double.NaN);
            obj.gradient(x, g);
            double norm2 = normSquared(g);

            // Check gradient at the CURRENT point.
            if (Math.sqrt(norm2) <= settings.tolerance())
                return new Result(x, value, updates,
                        Stop.GRADIENT_SMALL, lastStep);

            if (updates >= settings.maxIterations())
                return new Result(x, value, updates,
                        Stop.MAX_ITERATIONS, lastStep);

            double step = settings.rate();
            double[] candidate = new double[x.length];
            double nextValue = Double.NaN;
            boolean accepted = false;

            while (step >= settings.minStep()) {
                boolean moved = false;
                boolean valid = true;
                for (int i = 0; i < x.length; i++) {
                    candidate[i] = x[i] - step * g[i];
                    if (!Double.isFinite(candidate[i])) valid = false;
                    if (candidate[i] != x[i]) moved = true;
                }

                if (valid && moved) {
                    nextValue = obj.value(candidate);
                    if (Double.isFinite(nextValue)) {
                        if (!settings.backtracking()) {
                            accepted = true;
                        } else {
                            double bound = value
                                    - settings.armijo()
                                    * step * norm2;
                            if (nextValue < value
                                    && nextValue <= bound)
                                accepted = true;
                        }
                    }
                }

                if (accepted || !settings.backtracking()) break;
                step *= settings.shrink();
            }

            if (!accepted)
                return new Result(x, value, updates,
                        Stop.LINE_SEARCH_FAILED, lastStep);

            x = candidate;
            value = nextValue;
            lastStep = step;
            updates++;
        }
    }

    static final class DiagonalQuadratic implements Objective {
        final double[] curvature, center;

        DiagonalQuadratic(double[] curvature, double[] center) {
            Objects.requireNonNull(curvature);
            Objects.requireNonNull(center);
            if (curvature.length == 0
                    || curvature.length != center.length)
                throw new IllegalArgumentException("Bad quadratic");
            this.curvature = curvature.clone();
            this.center = center.clone();
            for (int i = 0; i < curvature.length; i++) {
                if (!Double.isFinite(curvature[i])
                        || curvature[i] <= 0
                        || !Double.isFinite(center[i]))
                    throw new IllegalArgumentException(
                            "Need positive finite curvature");
            }
        }

        public int dimension() { return center.length; }

        public double value(double[] x) {
            dimension(x, dimension());
            double result = 0;
            for (int i = 0; i < x.length; i++) {
                double delta = x[i] - center[i];
                result += .5 * curvature[i] * delta * delta;
            }
            return result;
        }

        public void gradient(double[] x, double[] out) {
            dimension(x, dimension());
            dimension(out, dimension());
            for (int i = 0; i < x.length; i++)
                out[i] = curvature[i] * (x[i] - center[i]);
        }
    }

    static final class RidgeObjective implements Objective {
        final double[] t, y;
        final double lambda;

        RidgeObjective(double[] t, double[] y, double lambda) {
            Objects.requireNonNull(t);
            Objects.requireNonNull(y);
            if (t.length == 0 || t.length != y.length
                    || !Double.isFinite(lambda) || lambda < 0)
                throw new IllegalArgumentException("Bad ridge data");
            this.t = t.clone();
            this.y = y.clone();
            this.lambda = lambda;
            for (int i = 0; i < t.length; i++) {
                if (!Double.isFinite(t[i]) || !Double.isFinite(y[i]))
                    throw new IllegalArgumentException("Nonfinite data");
            }
        }

        public int dimension() { return 2; }

        public double value(double[] x) {
            dimension(x, 2);
            double loss = 0;
            for (int i = 0; i < t.length; i++) {
                double error = x[0] * t[i] + x[1] - y[i];
                loss += error * error;
            }
            return loss / (2.0 * t.length)
                    + .5 * lambda * x[0] * x[0];
        }

        public void gradient(double[] x, double[] out) {
            dimension(x, 2);
            dimension(out, 2);
            double gw = 0, gb = 0;
            for (int i = 0; i < t.length; i++) {
                double error = x[0] * t[i] + x[1] - y[i];
                gw += error * t[i];
                gb += error;
            }
            out[0] = gw / t.length + lambda * x[0];
            out[1] = gb / t.length;
        }
    }

    static void checkGradient(Objective obj, double[] x) {
        double[] g = new double[x.length];
        obj.gradient(x, g);
        normSquared(g);

        for (int i = 0; i < x.length; i++) {
            double h = 1e-6 * Math.max(1, Math.abs(x[i]));
            double[] plus = x.clone();
            double[] minus = x.clone();
            plus[i] += h;
            minus[i] -= h;
            double numeric = (finiteValue(obj, plus)
                    - finiteValue(obj, minus)) / (2 * h);
            if (!Double.isFinite(numeric)
                    || Math.abs(numeric - g[i])
                    > 1e-5 * Math.max(1, Math.abs(g[i]))) {
                throw new AssertionError("Incorrect gradient");
            }
        }
    }

    static Settings fixed(double rate, double tol, int steps) {
        return new Settings(rate, tol, steps,
                false, .5, 1e-4, 1e-12);
    }

    static Settings armijo(double rate, double tol,
            int steps, double minStep) {
        return new Settings(rate, tol, steps,
                true, .5, 1e-4, minStep);
    }

    static void show(String name, Result r) {
        double[] x = r.point();
        if (x.length != 2)
            throw new IllegalArgumentException("Display needs 2D");
        System.out.printf(Locale.ROOT,
                "%s x=[%.6f, %.6f] f=%.9f steps=%d stop=%s%n",
                name, x[0], x[1], r.value(),
                r.iterations(), r.stop());
    }

    static void randomCheck() {
        Random random = new Random(2026L);
        int gradientChecks = 0;

        // 200 random diagonal strongly convex quadratics.
        for (int test = 0; test < 200; test++) {
            int d = 1 + random.nextInt(6);
            double[] c = new double[d];
            double[] center = new double[d];
            double[] initial = new double[d];
            double L = 0;
            for (int i = 0; i < d; i++) {
                c[i] = 1 + random.nextInt(6);
                center[i] = random.nextInt(11) - 5;
                initial[i] = random.nextInt(21) - 10;
                L = Math.max(L, c[i]);
            }
            DiagonalQuadratic f = new DiagonalQuadratic(c, center);
            checkGradient(f, initial);
            gradientChecks++;
            Result r = minimize(f, initial, fixed(1.0/L, 1e-9, 500));
            if (r.stop() != Stop.GRADIENT_SMALL
                    || f.value(r.point()) > 1e-13)
                throw new AssertionError("Bad quadratic optimum");
            double[] got = r.point();
            for (int i = 0; i < d; i++) {
                if (Math.abs(got[i] - center[i]) > 1e-8)
                    throw new AssertionError("Wrong quadratic center");
            }
        }
        System.out.println("quadraticRandom=PASS (200 cases)");

        // 100 synthetic ridge datasets with analytic coefficients.
        double[] t = {-2, -1, 0, 1, 2};
        for (int test = 0; test < 100; test++) {
            double trueW = random.nextInt(9) - 4;
            double trueB = random.nextInt(9) - 4;
            double[] y = new double[5];
            for (int i = 0; i < 5; i++)
                y[i] = trueW * t[i] + trueB;
            RidgeObjective f = new RidgeObjective(t, y, .2);
            checkGradient(f, new double[]{.7, -1.3});
            gradientChecks++;
            Result r = minimize(f, new double[]{0, 0},
                    fixed(.4, 1e-9, 300));
            double[] got = r.point();
            double optimalW = 2.0 * trueW / 2.2;
            if (r.stop() != Stop.GRADIENT_SMALL
                    || Math.abs(got[0] - optimalW) > 1e-8
                    || Math.abs(got[1] - trueB) > 1e-8)
                throw new AssertionError("Wrong ridge optimum");
        }
        System.out.println("ridgeRandom=PASS (100 cases)");

        // 150 Armijo tests against known quadratic minimizers.
        for (int test = 0; test < 150; test++) {
            int d = 1 + random.nextInt(6);
            double[] c = new double[d];
            double[] center = new double[d];
            double[] initial = new double[d];
            for (int i = 0; i < d; i++) {
                c[i] = 1 + random.nextInt(6);
                center[i] = random.nextInt(11) - 5;
                initial[i] = random.nextInt(21) - 10;
            }
            DiagonalQuadratic f = new DiagonalQuadratic(c, center);
            Result r = minimize(f, initial,
                    armijo(1.0, 1e-8, 500, 1e-12));
            if (r.stop() != Stop.GRADIENT_SMALL)
                throw new AssertionError("Armijo did not converge");
            double[] got = r.point();
            for (int i = 0; i < d; i++) {
                if (Math.abs(got[i] - center[i]) > 1e-7)
                    throw new AssertionError("Wrong Armijo solution");
            }
        }
        System.out.println("armijoRandom=PASS (150 cases)");
        System.out.println("gradientCheck=PASS ("
                + gradientChecks + " points)");
    }

    public static void main(String[] args) {
        DiagonalQuadratic quadratic = new DiagonalQuadratic(
                new double[]{2, 4}, new double[]{3, -2});

        show("fixedFive", minimize(quadratic,
                new double[]{0, 0}, fixed(.25, 0, 5)));
        show("backtracking", minimize(quadratic,
                new double[]{0, 0},
                armijo(1.0, 1e-10, 100, 1e-12)));

        RidgeObjective ridge = new RidgeObjective(
                new double[]{-2, -1, 0, 1, 2},
                new double[]{-3, -1, 1, 3, 5}, .2);
        Result learned = minimize(ridge,
                new double[]{0, 0}, fixed(.4, 1e-10, 300));
        show("ridge", learned);
        double[] coeffs = learned.point();
        System.out.println("ridgeMatchesAnalytic="
                + (Math.abs(coeffs[0] - 20.0/11.0) < 1e-8
                && Math.abs(coeffs[1] - 1) < 1e-8));

        Result large = minimize(quadratic,
                new double[]{0, 0}, fixed(1, 0, 1));
        show("tooLarge", large);
        System.out.println("tooLargeIncreased="
                + (large.value()
                > quadratic.value(new double[]{0, 0})));

        Result failure = minimize(quadratic,
                new double[]{0, 0}, armijo(1, 0, 100, 1));
        System.out.println("lineSearchFailure=" + failure.stop()
                + " xUnchanged=" + Arrays.equals(
                    failure.point(), new double[]{0, 0}));

        Objective saddle = new Objective() {
            public int dimension() { return 2; }
            public double value(double[] x) {
                return x[0]*x[0] - x[1]*x[1];
            }
            public void gradient(double[] x, double[] g) {
                g[0] = 2*x[0];
                g[1] = -2*x[1];
            }
        };
        Result stationary = minimize(saddle,
                new double[]{0, 0}, fixed(.25, 1e-10, 5));
        boolean isMinimum = saddle.value(new double[]{0, 1})
                >= saddle.value(new double[]{0, 0});
        System.out.println("saddleStop=" + stationary.stop()
                + " isMinimum=" + isMinimum);

        try {
            minimize(quadratic, new double[0],
                    fixed(.25, 1e-8, 20));
            throw new AssertionError("Expected bad dimension");
        } catch (IllegalArgumentException expected) {
            System.out.println("emptyVector=rejected");
        }

        randomCheck();
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 GradientDescentDemo.java
java GradientDescentDemo
~~~

**Expected output:**

~~~text
fixedFive x=[2.906250, -2.000000] f=0.008789063 steps=5 stop=MAX_ITERATIONS
backtracking x=[3.000000, -2.000000] f=0.000000000 steps=2 stop=GRADIENT_SMALL
ridge x=[1.818182, 1.000000] f=0.363636364 steps=46 stop=GRADIENT_SMALL
ridgeMatchesAnalytic=true
tooLarge x=[6.000000, -8.000000] f=81.000000000 steps=1 stop=MAX_ITERATIONS
tooLargeIncreased=true
lineSearchFailure=LINE_SEARCH_FAILED xUnchanged=true
saddleStop=GRADIENT_SMALL isMinimum=false
emptyVector=rejected
quadraticRandom=PASS (200 cases)
ridgeRandom=PASS (100 cases)
armijoRandom=PASS (150 cases)
gradientCheck=PASS (300 points)
~~~

### Analyzing the Output Lines

**fixedFive:** five turns at η=0.25 give (2.90625,−2), f=0.0087890625; iteration limit reached while gradient is still nonzero, so `MAX_ITERATIONS` is accurate.

**backtracking:** trial step η=1 increases f so it is rejected; Armijo shrinks η to 0.5, then on the next iteration to 0.25, reaching exact (3,−2) in two updates; gradient equals 0.

**ridge:** optimizes loss consisting of squared error plus regularization, approximating analytical solution w=20/11, b=1. Gradient tolerance is met after 46 iterations in this example. Optimal f is nonzero due to the regularization penalty.

**tooLarge:** η=1 from (0,0) gives (6,−8), raising f from 17 to 81. The fixed-step branch intentionally omits Armijo checks to illustrate how an improper learning rate can break function decrease.

**lineSearchFailure:** minStep=1 blocks trying 0.5 after step 1 is rejected; the algorithm reports `LINE_SEARCH_FAILED` and keeps the original point.

**saddleStop:** gradient at (0,0) of f=x²−y² equals 0, so the algorithm hits `GRADIENT_SMALL`. Yet f(0,1)<f(0,0), so it is **not a minimum**.

**emptyVector:** two-variable problem rejects a length-0 initial vector.

**quadraticRandom:** across 200 diagonal quadratics with positive curvature, results are compared against the **analytical solution (the center vector)**, not computed by the algorithm under test.

**ridgeRandom:** across 100 linear datasets symmetric around t=0, analytical ridge solution is `w=2w_true/2.2`, `b=b_true`. The algorithm must recover the corresponding coefficients.

**armijoRandom:** 150 quadratic tests verifying backtracking across varied centers, curvatures, and starting points; requires converging near the center.

**gradientCheck:** total of 300 checks verifying analytical gradients of quadratic and ridge against central finite differences within an appropriate tolerance.

Tests provide empirical evidence **within the tested domain**, not a proof that gradient descent always converges on every differentiable function or finds global optima when f is non-convex.

## 14. Why Is the Algorithm Sound Within Its Assumptions?

**Fixed step.** If f is L-smooth, choosing η∈(0,2/L) with g≠0 guarantees f decreases by the descent lemma in exact arithmetic. If η≤1/L, the decrease is bounded below by `(η/2)||g||²`. The code intentionally permits fixed steps outside this range so learners can observe divergence; the API does not automatically certify every η.

**Armijo.** The backtracking branch accepts only a finite candidate, distinct from the current point, satisfying new f < old f and `f_new≤f_old−cη||g||²`. Each accepted step genuinely decreases f in machine arithmetic. If no valid step exists in `η≥minStep`, the code returns failure and leaves the current point untouched.

**Stopping status.** Each iteration recomputes the gradient at the **current x**. If gradient norm is small it returns `GRADIENT_SMALL`; if budget is exhausted it returns `MAX_ITERATIONS`; if no valid step exists it returns `LINE_SEARCH_FAILED`. Checking the gradient before the iteration limit ensures reaching an optimum on the final step is classified properly.

**Global optimality.** For differentiable convex f, zero gradient is sufficient for global optimality. For non-convex f, the same condition only marks stationarity and does not certify a minimum.

## 15. Extensions: Big Data, Constraints, and Non-Differentiability

**Big data:** if each gradient scans millions of samples, batch GD can be slow. Mini-batch and SGD use gradient estimates at lower cost per iteration at the expense of higher variance. Learning-rate schedules, validation evaluation, and statistical assumptions become essential.

**Constraints:** if x must stay in a set C, step `x−η∇f(x)` can exit C. For closed convex sets with feasible projection, **projected gradient descent** uses:

`x_new=Π_C(x−η∇f(x))`.

This is an algorithm with its own stopping conditions and guarantees, not merely running unconstrained code and ignoring feasibility of x.

**Non-differentiable functions:** for `f(x)=|x|` at x=0, classical derivatives do not exist. Subgradient or proximal methods can be used depending on structure, never applying classical gradient formulas everywhere indiscriminately.

**Functions without finite minima:** `f(x)=−x` decreases without bound as x→+∞. No learning rate can turn an unbounded problem into one with a minimizer; formulate the model properly before picking an optimizer.

**Ill-conditioned curvature:** if the Hessian has widely disparate eigenvalues, a safe η for steep directions is tiny for flat directions. Standardization, preconditioning, conjugate gradient on suitable systems, or second-order methods can be used.

## 16. Comparison with Related Methods

| Method | Mechanism | Strengths | Limitations |
| --- | --- | --- | --- |
| Fixed-step gradient descent | `x←x−η∇f(x)` | Simple, few f evaluations | Must pick η |
| Armijo backtracking | Try η and shrink until sufficient decrease | Adaptive step, no need to know L | More f evaluations |
| SGD / mini-batch | Gradient from subset of data | Suited for large datasets | Noisy, needs step schedule |
| Momentum / Nesterov | Incorporates velocity state | Can accelerate some problems | Extra hyperparameters |
| Newton | Uses Hessian to adjust step | Rapid convergence near good optima | Hessian costly / may be indefinite |
| Projected gradient | Update and project onto feasible set | Handles some constraints | Depends on projection and convexity |
| Coordinate descent | Updates selected coordinates per turn | Useful for separable functions | Can be slow with strong correlation |

No single algorithm wins every problem. Consider convexity/smoothness, dimension, gradient cost, objective evaluation cost, memory limits, and desired accuracy.

## 17. Common Mistakes

1. Writing a plus sign instead of minus when minimizing.
2. Using value f(x) instead of gradient.
3. Dropping a partial derivative component or chain-rule factor.
4. Computing gradient using partially updated parameters instead of synchronously.
5. Using too large a learning rate and expecting f to always decrease.
6. Using too small a learning rate and declaring convergence because f barely changed.
7. Confusing differentiability with convexity.
8. Mistaking gradient=0 for global optimum on non-convex functions.
9. Failing to check for saddle points when interpreting GRADIENT_SMALL.
10. Applying L-smoothness theory without that condition holding.
11. Applying strongly convex convergence rates to arbitrary functions.
12. Failing to scale variables with vastly different magnitudes.
13. Not checking gradients via finite differences.
14. Picking h too small, ruining finite differences with rounding error.
15. Forgetting to divide by sample count n in mean squared error.
16. Accidentally regularizing the intercept when loss penalizes slope only.
17. Computing gradient from a different objective than value(x).
18. Failing to check NaN/Infinity in f and g.
19. Letting squared gradient norm overflow undetected.
20. Failing to check candidate coincides with x due to finite floating-point precision.
21. Accepting an Armijo step when f increases due to flipped inequality.
22. Picking shrink≥1 so trial steps fail to shrink.
23. Setting minStep too large so no valid step can be accepted.
24. Lacking an iteration cap or confusing iteration exhaustion with convergence.
25. Claiming a minimum solely because f is small on an arbitrary scale.
26. Calling batch GD “SGD” even though every pass uses all samples.
27. Using unconstrained optimization on a constrained problem.
28. Evaluating gradient at a non-differentiable point without defining subgradients.
29. Failing to test on analytically solvable functions before complex data.
30. Failing to test oversized steps that increase loss.
31. Failing to test line search failure and precision limits.
32. Failing to check analytical gradients against an independent method.
33. Mutating an input array in-place unexpectedly.
34. Treating small gradient as proof no better solution exists.
35. Treating randomized tests as sufficient proof of mathematical convergence.

## 18. Exercises with Solutions

**Exercise 1.** For `f(x)=(x−3)²`, what is the gradient? **Answer:** `2(x−3)`.

**Exercise 2.** At x=0, η=0.25, what is the new step? **Answer:** `x=1.5`.

**Exercise 3.** For `f(x,y)=(x−3)²+2(y+2)²`, gradient? **Answer:** `[2(x−3),4(y+2)]`.

**Exercise 4.** Gradient at (0,0) in Exercise 3? **Answer:** `(−6,8)`.

**Exercise 5.** Step η=0.25 from (0,0) gives what point? **Answer:** (1.5,−2).

**Exercise 6.** f drops from what value to what value in Exercise 5? **Answer:** 17 down to 2.25.

**Exercise 7.** After five steps of η=0.25 from (0,0), point? **Answer:** (2.90625,−2).

**Exercise 8.** Value of f at the point in Exercise 7? **Answer:** 0.0087890625.

**Exercise 9.** What happens with η=1 from (0,0)? **Answer:** goes to (6,−8), f increases to 81.

**Exercise 10.** Steepest descent direction in Euclidean norm when g≠0? **Answer:** `−g/||g||₂` if unit direction is requested.

**Exercise 11.** What form does the descent lemma take for a gradient step? **Answer:** `f(x−ηg)≤f(x)−η(1−Lη/2)||g||²`.

**Exercise 12.** With L=4, step range guaranteeing decrease when g≠0? **Answer:** `0<η<0.5`.

**Exercise 13.** Choose η=1/L with L=4? **Answer:** 0.25.

**Exercise 14.** With Hessian diag(2,4), μ and L? **Answer:** μ=2, L=4.

**Exercise 15.** What is the condition number? **Answer:** κ=L/μ=2.

**Exercise 16.** Differentiable convex function with gradient=0 at x, conclusion? **Answer:** x is a global optimum on the unconstrained domain.

**Exercise 17.** Does x²−y² at (0,0) have a minimum? **Answer:** no; it is a saddle point since f(0,1)<f(0,0).

**Exercise 18.** Armijo condition? **Answer:** `f(x−ηg)≤f(x)−cη||g||²`.

**Exercise 19.** With β=0.5, if step η=1 fails, which step is tried next? **Answer:** 0.5.

**Exercise 20.** First backtracking step from (0,0) on quadratic goes where? **Answer:** (3,−4) with η=0.5.

**Exercise 21.** Next turn from (3,−4) takes η=0.25 to where? **Answer:** (3,−2).

**Exercise 22.** When no step ≥minStep satisfies Armijo, status? **Answer:** LINE_SEARCH_FAILED.

**Exercise 23.** When gradient norm≤tolerance, status? **Answer:** GRADIENT_SMALL.

**Exercise 24.** When iterations run out while gradient is still not small enough, status? **Answer:** MAX_ITERATIONS.

**Exercise 25.** Why is small f change not enough to prove convergence? **Answer:** a tiny learning rate or rounding error can also cause tiny changes.

**Exercise 26.** Ridge gradient w.r.t. w? **Answer:** `(1/n)Σeᵢtᵢ+λw`.

**Exercise 27.** Ridge gradient w.r.t. b when bias is unregularized? **Answer:** `(1/n)Σeᵢ`.

**Exercise 28.** With t=[−2,−1,0,1,2], y=2t+1, and λ=0.2, ridge solution? **Answer:** w=20/11, b=1.

**Exercise 29.** Optimal J value in Exercise 28? **Answer:** 4/11.

**Exercise 30.** Central difference formula checking the i-th gradient component? **Answer:** `[f(x+h eᵢ)−f(x−h eᵢ)]/(2h)`.

**Exercise 31.** Partial derivative w.r.t. x of `(x²+3y−4)²`? **Answer:** `4x(x²+3y−4)`.

**Exercise 32.** Partial derivative w.r.t. y of the same function? **Answer:** `6(x²+3y−4)`.

**Exercise 33.** How does SGD differ from batch GD? **Answer:** SGD uses one sample / random estimate, batch uses the entire dataset.

**Exercise 34.** When x must lie in feasible set C, which variant is commonly used? **Answer:** projected gradient with projection `Π_C` if suitable.

**Exercise 35.** For f(x)=|x| at 0, can classical gradient be used? **Answer:** no, derivative does not exist at 0; non-smooth methods are required.

## 19. Implementation Checklist

1. Precisely defined f(x) and valid variable domain?
2. Is f differentiable at the points the algorithm will visit?
3. Does each gradient component have the right partial derivative, chain rule, and sign?
4. Do value(x) and gradient(x) describe the exact same objective?
5. Verified gradients with finite differences at representative points?
6. Distinguished unconstrained optimization from constrained problems?
7. Is the learning rate positive, finite, and suitable for curvature?
8. If using a fixed step, supported by L-smoothness and step bounds or appropriate testing?
9. If using Armijo, set c∈(0,1), β∈(0,1), minStep, and failure reporting?
10. Evaluated the gradient from the same point x before updating any coordinate?
11. Rejected NaN/Infinity in parameters, gradients, and objective?
12. Detected steps that fail to change x due to double resolution?
13. Reported GRADIENT_SMALL, MAX_ITERATIONS, LINE_SEARCH_FAILED distinctly?
14. Understood small gradient does not certify global optimality when f is non-convex?
15. Standardized data/variables if the condition number is too large?
16. For ridge, divided by n, included factor 1/2, and regularized the right parameter?
17. Distinguished batch, mini-batch, and SGD?
18. Tested on quadratic and ridge problems with analytical solutions?
19. Tested an oversized learning rate causing f to increase?
20. Tested line search failure and verified x remains unchanged?
21. Verified input arrays are not mutated unexpectedly?
22. Clearly stated assumed convergence conditions rather than claiming all differentiable functions converge?

**Remember:** gradient descent has a concise formula `x←x−η∇f(x)`, yet reliability rests on **correct gradients, proper step sizes, smoothness/convexity, and honest stopping criteria**. A small fixed step under L-smoothness guarantees decrease, while **Armijo backtracking** searches for steps when curvature is unknown. For non-convex functions, small gradient norm only confirms **stationarity within tolerance**, not a global minimum. In Java, guard against non-finite values, update synchronously, verify against analytical solutions, and clearly separate success/failure statuses.
