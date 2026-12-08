# Bisection Method for Root Finding Under Proper Conditions

**The bisection method** is a technique for approximating a root of the equation `f(x)=0` by maintaining an **interval with mathematical grounds for containing a root**, then repeatedly splitting the interval into two halves and keeping the half that preserves that condition. This is a very reliable method when the **function is known to be continuous on the initial interval** and the two endpoints have **values of opposite signs**. It does not require derivatives and does not need the function to be monotonic to find *a* root, though it will not guarantee results if applied blindly to discontinuous functions or intervals without a sign change.

This lesson belongs to the **Numerical Algorithms** group of Computer Science Algorithms, focusing on **the bisection method for root finding under proper conditions**. Contents include problem formulation, the Intermediate Value Theorem, endpoint signs, the root-enclosing invariant, the role of monotonicity and uniqueness, stopping criteria via absolute/relative error, `double` floating-point limits, counterexamples, a standalone Java 17+ program with input validation and stop-status reporting, independent testing, and a clear distinction between real root finding and integer binary search on a predicate.

## 1. Problem: Solving f(x)=0 on an Interval

Given a real function `f` and an initial interval `[a,b]`, `a<b`. We want to find a number `x*∈[a,b]` such that:

`f(x*)=0`.

In numerical computing, we usually cannot represent the exact real root `x*` with absolute precision using floating-point numbers. Therefore, the practical desired output is:

- An **approximation** `x̂` of the root;
- A **remaining interval** `[l,r]` preserved to contain at least one root;
- A **position error guarantee** such as `|x̂−x*|≤ε`, when mathematical assumptions and width-based stopping are satisfied;
- A clear **stopping status**: function value evaluating to 0 detected, tolerance met, floating-point representation limit, or iteration limit reached.

Example:

`f(x)=x²−2`, find a root on `[1,2]`.

We have:

`f(1)=−1<0`,

`f(2)=2>0`.

The function is continuous on [1,2], so **at least one root exists** in the interval. The positive root is `√2≈1.4142135623730951`. Bisection approximates this root without directly calling `Math.sqrt(2)`.

### Do Not Confuse With Finding a Small f(x)

The goal `f(x)=0` differs from the **optimization** problem `min f(x)`. A function can attain a minimum without equaling 0. Sign-based bisection does not automatically find a minimum or maximum; optimization requires a corresponding model/algorithm.

## 2. Condition Guaranteeing Root Existence: Intermediate Value Theorem

**Intermediate Value Theorem (IVT):** If f is continuous on the closed interval [a,b], then every value between f(a) and f(b) is attained by f at least once in the interval.

Applying this to the target value 0:

- If `f(a)=0`, a is a root.
- If `f(b)=0`, b is a root.
- If `f(a)·f(b)<0`, meaning the two values have **opposite signs**, and f is **continuous on [a,b]**, there exists at least one `x*∈(a,b)` with `f(x*)=0`.

The **continuity + opposite signs** condition is a **sufficient condition** to guarantee a root lies in the interval. It is **not a necessary condition** for every equation with a root.

Example function:

`f(x)=(x−1)²` on [0,2].

The root x=1 exists, yet:

`f(0)=1>0`, `f(2)=1>0`.

Both endpoints have the **same sign**. Bisection **based on sign change** cannot certify this interval, even though it contains an even-multiplicity root. The program will **reject** an interval with same-sign endpoints, rather than falsely reporting that the equation has no roots at all.

### Three Questions That Must Be Separated

1. **Does the function have a root?** Must be argued from the problem.
2. **Is the interval guaranteed to contain a root by IVT?** Requires continuity and opposite endpoint signs, or an exact root at an endpoint.
3. **Is the root unique?** Requires additional conditions, such as f being **strictly monotonic** on the interval.

A non-monotonic function can still have multiple roots, and bisection can find **some root**, without guaranteeing it finds all roots.

## 3. Why Can't the Continuity Assumption Be Dropped?

Consider the step function:

~~~text
f(x) = -1 if x < 0
f(x) =  1 if x >= 0
~~~

On [−1,1]:

`f(−1)=−1`, `f(1)=1` — opposite signs at the two endpoints.

Yet **there is no x where f(x)=0**. The function is **discontinuous at 0**, so the Intermediate Value Theorem does not apply. A program that only looks at signs will shrink the interval around the jump and may print a number near 0 even though **no root was found**.

Another example:

`f(x)=1/(x−1)` on [0,2].

The endpoints have opposite signs, but the function is **undefined at x=1**. During bisection, evaluating f(1) may return Infinity or throw an exception; this is not a root.

**Safety rules:**

- Before running, know or prove that f is **continuous and defined** on the interval under consideration, not just look at the two endpoint values.
- When f(x) returns `NaN` or `Infinity` at an evaluated point, **report an error**; do not treat Infinity as a normal positive number to continue.
- For functions with restricted domains such as `log(x)`, `sqrt(x)`, or rational functions with zero denominators, choose an interval completely contained in **a single valid connected component** of the domain.
- Separate “interval has no sign change” from the conclusion “no root exists”: sign change **cannot detect** every even-multiplicity root.

The Java program later accepts the function via `DoubleUnaryOperator` and checks for **finite values at every evaluated position**, but it **cannot automatically prove continuity of an arbitrary function**. Continuity is the **mathematical responsibility of the algorithm's user**.

## 4. Monotonicity: Sufficient for Uniqueness, Not Required to Find One Root

If f is **continuous and strictly increasing** on [a,b], together with `f(a)<0<f(b)`, then there is **exactly one root**. Similarly for strictly decreasing f and reversed signs.

The uniqueness proof is simple: suppose there are two roots x₁<x₂; strict increase forces `f(x₁)<f(x₂)`, contradicting both being 0.

**Yet sign-based bisection does not require f to be increasing or decreasing!** Example:

`f(x)=x(x−1)(x+1)`.

On [−2,2]:

- `f(−2)=−6`,
- `f(2)=6`,
- f is continuous,
- there are **three roots** `−1,0,1`.

Bisection may pick midpoint x=0 and hit a root immediately. What is true is that the algorithm finds **a root** when the endpoints have opposite signs and f is continuous; one cannot conclude the root is unique.

### When Does Monotonicity Actually Help?

- When the problem requires a **unique root**, strict monotonicity can be used to guarantee it.
- When constructing an initial interval, knowing f is increasing helps direct the search toward negative/positive regions.
- When finding a **threshold** of a monotonic condition over integers, use **binary search on a predicate**; that is a different problem from IVT on a continuous function, as explained in Section 13.

## 5. Sign-Based Bisection Algorithm

Suppose initially f is continuous on `[a,b]`, `a<b`, and the two endpoints have opposite signs.

In each iteration:

1. Take the midpoint `m=(a+b)/2`.
2. Compute `f(m)`.
3. If `f(m)=0` per computation, we have a point where the machine function returns 0.
4. If `f(a)` and `f(m)` have the **same sign**, a root is guaranteed in `[m,b]`: update `a=m`.
5. Otherwise, `f(a)` and `f(m)` have **opposite signs**, a root is guaranteed in `[a,m]`: update `b=m`.
6. Repeat until tolerance or a safe stopping condition is reached.

Ideal pseudocode over real numbers:

~~~text
BISECTION(f, a, b, epsilon):
    require a < b
    require f continuous on [a,b]
    if f(a) == 0: return a
    if f(b) == 0: return b
    require f(a), f(b) have opposite signs

    while (b-a)/2 > epsilon:
        m = a + (b-a)/2
        if f(m) == 0: return m
        if f(m) has the same sign as f(a):
            a = m
        else:
            b = m

    return a + (b-a)/2
~~~

A practical program adds checks for `NaN`, Infinity, iteration limits, and **inability to subdivide further due to double representation**.

### Why Should You Not Multiply f(a)·f(m) to Check Signs?

In mathematics, `f(a)·f(m)>0` is equivalent to two values having the same sign. But in `double`:

- The product of two very large numbers can become `Infinity`.
- The product of two very small numbers can **underflow to 0.0**, even when each number is nonzero and has the same sign.
- `NaN` causes comparisons to return false in subtle ways.

Instead, use **direct sign comparison**:

~~~java
static boolean sameSign(double x, double y) {
    return (x < 0.0 && y < 0.0)
            || (x > 0.0 && y > 0.0);
}
~~~

This is an **illustrative snippet**, not the full program. The two endpoint values being nonzero and finite are already checked before calling.

## 6. Key Invariant: Always Maintaining a Root-Enclosing Interval

Let [l,r] be the current interval. For a continuous function and opposite-sign endpoints, the invariant is:

- `l≤r`;
- f is continuous on [l,r];
- `f(l)` and `f(r)` have opposite signs, except when 0 is encountered and we terminate;
- therefore **at least one root exists in [l,r]**.

**Initialization:** true by input assumptions.

**Iteration step:** m lies between l and r. If f(m)=0, a root is found (per evaluated function value). If f(l),f(m) have the same sign, by IVT a root lies in [m,r], and endpoints m,r have opposite signs. If f(l),f(m) have opposite signs, a root lies in [l,m]. In both cases, the new interval is **half** the length of the old interval in the real-number model.

**Termination:** after k actual successful halvings:

`r_k−l_k=(b−a)/2^k`.

Let the estimate be `x̂=(l_k+r_k)/2`. Since at least one root `x*∈[l_k,r_k]` exists:

`|x̂−x*|≤(r_k−l_k)/2=(b−a)/2^(k+1)`.

This is a **position error guarantee from the enclosing interval**, requiring neither differentiability nor monotonicity of f. If there are multiple roots, the guarantee is that **at least one root** is close to x̂, not that every other root on [a,b] is close to x̂.

### Proof of Convergence

Since the interval length decreases exponentially and approaches 0, both endpoints l_k,r_k converge to a single point x* inside all nested intervals. By opposite endpoint signs and continuity, that limit is a root. In finite-precision computers, the process cannot shrink indefinitely, so we must stop on tolerance or detect **stagnation**.

## 7. A Concrete Bisection Table: Finding √2

Solve `f(x)=x²−2` on [1,2]. We have f(1)<0, f(2)>0. At each step, if f(mid)>0 keep the **left** half; if f(mid)<0 keep the **right** half.

| Turn | Prior interval [l,r] | Midpoint m | f(m) | New interval |
| ---: | --- | ---: | ---: | --- |
| 1 | [1,2] | 1.5 | 0.25 | [1,1.5] |
| 2 | [1,1.5] | 1.25 | −0.4375 | [1.25,1.5] |
| 3 | [1.25,1.5] | 1.375 | −0.109375 | [1.375,1.5] |
| 4 | [1.375,1.5] | 1.4375 | 0.06640625 | [1.375,1.4375] |
| 5 | [1.375,1.4375] | 1.40625 | −0.0224609375 | [1.40625,1.4375] |
| 6 | [1.40625,1.4375] | 1.421875 | 0.021728515625 | [1.40625,1.421875] |

The intervals always contain √2 and keep shrinking. After enough turns, the result printed to 9 digits after the decimal point is:

`1.414213562`.

**Note:** the number of printed digits does not equate to a precision certificate down to every digit for every function; the result is certified by **bracket width** and mathematical conditions, not by eyeballing digit count.

## 8. Choosing Stopping Error: Interval Width Matters More Than |f(x)|

There are several types of “accuracy” that must not be confused:

### 8.1. Absolute Error in Variable x

Desired:

`|x̂−x*|≤ε_abs`.

When returning the **midpoint** of an interval still enclosing a root, it suffices to stop if:

`(r−l)/2≤ε_abs`.

In the program, we check the **half-width** rather than `r−l≤ε_abs`, because the error bound of the midpoint equals half the width. Either condition can be used if the error-reporting convention is consistent, but they must not be mixed.

### 8.2. Relative Error Scaled by Coordinate Magnitude

When the root has a very large magnitude, an absolute-only tolerance may be inappropriate. A mixed rule is:

`tolerance = max(ε_abs, ε_rel·max(|l|,|r|))`.

And stop when:

`(r−l)/2≤tolerance`.

This means **guaranteeing the absolute error does not exceed the mixed threshold** (a threshold partly proportional to coordinate magnitude), rather than automatically guaranteeing `|x̂−x*|/|x*|≤ε_rel` in all cases. When the root is near 0, denominator |x*| near 0 makes pure relative error meaningless; **ε_abs** must be chosen appropriately.

The Java code allows ε_abs≥0, 0≤ε_rel≤1, at least one of which may be positive; if both are 0, the algorithm continues until it evaluates to 0 or can no longer subdivide in double precision.

### 8.3. Equation Residual |f(x)|

One might want `|f(x̂)|≤ε_f`. This is a condition on **function value**, not root position. The two norms are not equivalent without further properties of f.

Example:

`f(x)=(x−100)³`.

At x=99.9, the residual is:

`|f(99.9)|=0.001`,

which looks small, yet the **position error** is 0.1. A function very **flat** near a root can give a tiny residual even when x is still far from the root. Conversely, a very steep function can have a large residual when x is quite close to the root.

To infer position error from residual, one generally needs a **lower bound on the slope** or another stability inequality, such as `|f'(x)|≥m>0` in the relevant region. Hence the demo stops based on the **root-enclosing interval**, not arbitrarily stopping just because `|f(m)|` is small.

### 8.4. Digit Count and Double Representability

Even if `ε_abs=10^(−20)` is requested, a double around 1 has a resolution of about 2.22×10^(−16). It can reach a point where the midpoint computed in double **equals one of the endpoints**, even though the two endpoints differ. Then no double exists strictly between them to split, so one must not claim an unsatisfied tolerance was reached. The program returns `PRECISION_LIMIT`.

## 9. At Most How Many Halvings Are Needed?

Given an initial interval of length `W=b−a>0` and absolute tolerance `ε>0`, after k ideal halvings, the midpoint error is at most:

`W / 2^(k+1)`.

To have ≤ ε, choose:

`k≥log₂(W/(2ε))`.

A sufficient bound is:

`k= max(0, ceil(log₂(W/(2ε))))`.

For example, W=1 and ε=10^(−6):

`log₂(1/(2·10^(−6)))≈18.93`,

so **19 bisection steps** suffice for a half-width bound ≤10^(−6) in the real-number model. If f(mid)=0 in between, the algorithm can stop **sooner**.

Because iterations grow **logarithmically** with the ratio W/ε, bisection is stable yet achieves only **linear convergence** (interval radius halved per iteration), usually slower than Newton near a root when Newton has favorable conditions. In return, bisection needs no derivatives and carries a guaranteed bracket.

### Iteration Limit Is a Distinct Status

If allowed to run, say, 1 turn on [1,2] for `f(x)=x²−2`, the new interval is [1,1.5]. The reported midpoint is 1.25, **not** meeting tolerance `10^(−15)`. The program must report `ITERATION_LIMIT` instead of printing “exact root found”.

Displaying an estimate **does not prove** tolerance was achieved. Always check the stopping status.

## 10. Safe Midpoint in Double Floating Point

Writing directly:

`m=(l+r)/2`

risks overflow when l,r are both very large even though the midpoint is representable. A common alternative is:

`m=l+(r−l)/2`.

Assuming `l<r` and finite `r−l`, the second way avoids overflow from **adding l+r**, while keeping m within the interval under consideration (possibly coinciding with an endpoint once resolution runs out).

The Java implementation:

- Requires `l,r` to be finite numbers, `l<r`, and **finite r−l**. This restriction is explicitly stated rather than silently mishandling intervals wider than double limits.
- Uses `mid = l + (r-l)/2.0`.
- If `mid==l` or `mid==r`, returns `PRECISION_LIMIT` with the current bracket.
- Checks `Double.isFinite(f(mid))` before deciding sign.
- After updating, checks **half-width** and stops when tolerance is met.

For very small intervals around large values, there may **exist no representable double in between**. This is not a counterexample to the Intermediate Value Theorem over real numbers, but a **computer representation limit**.

### Why Not Default to a Fixed Epsilon for Every Problem?

If the expected root is around 10^12, choosing absolute error 10^(−20) is unrealistic for double; if the root is near 0, using only relative epsilon will not guarantee approximation quality. A reliable program lets the caller choose tolerances according to **variable scale** and distinguishes **machine precision** from **enclosing-interval proof**.

## 11. Handling Special Inputs

### Exact Root at Endpoint

If `f(a)==0.0` or `f(b)==0.0` per computation, that point can be returned immediately in 0 iterations. Do not reject an interval solely for lacking **strict opposite signs** before checking for zero at the endpoints.

### Midpoint Evaluates to 0

For `f(x)=x³` on [−1,1], mid=0, the machine function value is 0 after one iteration; returns `ZERO_VALUE` and the degenerate interval [0,0].

**Important subtlety:** `ZERO_VALUE` only asserts that **double evaluation returned 0.0**. If the expression for f is computed approximately and suffers underflow/cancellation, it is not necessarily a mathematical proof that x is an exact root of the ideal function. Hence the program does not name the status “PROVEN_EXACT_ROOT”.

### Endpoints Do Not Change Sign

For `f(x)=x²+1` on [−1,1], both endpoints are positive, no IVT bracket exists. For `f(x)=(x−1)²` on [0,2], both also share the same sign **yet a root actually exists**. Thus reporting `NO_SIGN_BRACKET` or throwing an exception means **insufficient conditions to apply the method**, not a proof that the equation has no root.

### Non-Finite Function Values

`NaN` and `Infinity` must be rejected immediately. For instance, if f(mid) returns `Double.NaN`, it must not fall into an `else` branch “different sign so pick this interval”; comparisons with NaN all return false and will break the invariant.

### Invalid Initial Interval

If a≥b, or a,b are non-finite, or b−a is non-finite, the program reports a parameter error. It does not automatically swap the two endpoints because problem statements and display may depend on interval orientation.

### Discontinuous Function

Even if a step function's values are always finite and the two endpoints have opposite signs, bisection does not prove root existence. Checking `isFinite` is a **computational sanity check**, not a proof of mathematical continuity.

## 12. Java 17+ Program: Bisection with Status and Verification

Save file **`BisectionRootDemo.java`** in UTF-8. The program runs standalone, requiring no external libraries beyond the JDK.

Design:

- `bisect(f,left,right,absTol,relTol,maxIterations)`: finds an approximate point f(x)=0 based on a **sign-changing bracket**.
- `Result` records estimate, remaining interval endpoints, iteration count, and stop reason.
- `Stop.ZERO_VALUE`: f at an evaluated point equals 0 on the machine.
- `Stop.TOLERANCE`: bracket half-width ≤ mixed tolerance.
- `Stop.PRECISION_LIMIT`: midpoint no longer lies strictly between two doubles.
- `Stop.ITERATION_LIMIT`: iterations exhausted without meeting the target criterion.
- `sameSign` checks signs directly, avoiding multiplying very small/large floats.
- `evaluateFinite` rejects NaN, Infinity.
- `floorSqrt` illustrates **monotonic integer-predicate binary search** as distinct from IVT bisection.
- `randomCheck` tests 500 linear functions with known roots, 400 square root problems, and 1000 `long` values for `floorSqrt` checked against `BigInteger`. Oracles do not reuse bisection's half-interval selection logic.

### Source Code

~~~java
import java.math.BigInteger;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;
import java.util.function.DoubleUnaryOperator;

public class BisectionRootDemo {
    enum Stop {
        ZERO_VALUE,
        TOLERANCE,
        PRECISION_LIMIT,
        ITERATION_LIMIT
    }

    record Result(
            double estimate,
            double left,
            double right,
            int iterations,
            Stop stop) {}

    static boolean sameSign(double x, double y) {
        return (x < 0.0 && y < 0.0)
                || (x > 0.0 && y > 0.0);
    }

    static double evaluateFinite(
            DoubleUnaryOperator f, double x) {
        double y = f.applyAsDouble(x);
        if (!Double.isFinite(y)) {
            throw new IllegalArgumentException(
                    "Function must be finite at evaluated points");
        }
        return y;
    }

    static double tolerance(
            double l, double r,
            double absoluteTolerance,
            double relativeTolerance) {
        return Math.max(
                absoluteTolerance,
                relativeTolerance *
                        Math.max(Math.abs(l), Math.abs(r)));
    }

    // This API requires a finite bracket length and
    // mathematical continuity on [left, right].
    static Result bisect(
            DoubleUnaryOperator f,
            double left,
            double right,
            double absoluteTolerance,
            double relativeTolerance,
            int maxIterations) {

        Objects.requireNonNull(f, "f");
        if (!Double.isFinite(left)
                || !Double.isFinite(right)
                || !(left < right)
                || !Double.isFinite(right - left)) {
            throw new IllegalArgumentException(
                    "Invalid finite bracket");
        }
        if (!Double.isFinite(absoluteTolerance)
                || absoluteTolerance < 0.0
                || !Double.isFinite(relativeTolerance)
                || relativeTolerance < 0.0
                || relativeTolerance > 1.0
                || maxIterations <= 0) {
            throw new IllegalArgumentException(
                    "Invalid tolerance or iteration limit");
        }

        double l = left, r = right;
        double fl = evaluateFinite(f, l);
        double fr = evaluateFinite(f, r);

        // Exact equality of COMPUTED function values to zero.
        if (fl == 0.0) {
            return new Result(l, l, l, 0, Stop.ZERO_VALUE);
        }
        if (fr == 0.0) {
            return new Result(r, r, r, 0, Stop.ZERO_VALUE);
        }
        if (sameSign(fl, fr)) {
            throw new IllegalArgumentException(
                    "Endpoint values have no sign change");
        }

        double mid = l + (r - l) / 2.0;
        if ((r - l) / 2.0 <= tolerance(
                l, r, absoluteTolerance, relativeTolerance)) {
            return new Result(
                    mid, l, r, 0, Stop.TOLERANCE);
        }

        for (int iteration = 1;
                iteration <= maxIterations; iteration++) {
            mid = l + (r - l) / 2.0;

            // No representable double strictly inside (l, r).
            if (mid == l || mid == r) {
                return new Result(
                        mid, l, r, iteration - 1,
                        Stop.PRECISION_LIMIT);
            }

            double fm = evaluateFinite(f, mid);
            if (fm == 0.0) {
                return new Result(
                        mid, mid, mid, iteration,
                        Stop.ZERO_VALUE);
            }

            // After the update, endpoint signs remain opposed.
            if (sameSign(fl, fm)) {
                l = mid;
                fl = fm;
            } else {
                r = mid;
                fr = fm;
            }

            if ((r - l) / 2.0 <= tolerance(
                    l, r,
                    absoluteTolerance, relativeTolerance)) {
                return new Result(
                        l + (r - l) / 2.0,
                        l, r, iteration,
                        Stop.TOLERANCE);
            }
        }

        return new Result(
                l + (r - l) / 2.0,
                l, r, maxIterations,
                Stop.ITERATION_LIMIT);
    }

    // A DIFFERENT binary search: largest integer x>=0
    // satisfying x*x <= n, avoiding overflow via x <= n/x.
    static long floorSqrt(long n) {
        if (n < 0L)
            throw new IllegalArgumentException("Negative input");
        if (n < 2L) return n;

        long low = 1L;
        long high = n;
        long answer = 1L;

        while (low <= high) {
            long middle = low + (high - low) / 2L;
            // middle >= 1, so division is safe.
            if (middle <= n / middle) {
                answer = middle;
                low = middle + 1L;
            } else {
                high = middle - 1L;
            }
        }
        return answer;
    }

    static void show(
            String label,
            DoubleUnaryOperator f,
            double a, double b,
            double absoluteTolerance,
            int maxIterations) {
        Result result = bisect(
                f, a, b,
                absoluteTolerance, 0.0,
                maxIterations);
        System.out.printf(
                Locale.ROOT,
                "%s root=%.9f stop=%s iterations=%d%n",
                label,
                result.estimate(),
                result.stop(),
                result.iterations());
    }

    static void verifyBracket(
            Result r, double knownRoot,
            double maximumError) {
        if (!Double.isFinite(r.estimate())
                || !(r.left() <= knownRoot
                        && knownRoot <= r.right())
                || Math.abs(r.estimate() - knownRoot)
                        > maximumError) {
            throw new AssertionError(
                    "Wrong root estimate or lost bracket");
        }
    }

    static void randomCheck() {
        Random random = new Random(2026L);

        // Independent analytical roots of random lines.
        for (int test = 0; test < 500; test++) {
            int root = random.nextInt(2001) - 1000;
            int magnitude = 1 + random.nextInt(10);
            double slope = random.nextBoolean()
                    ? magnitude : -magnitude;
            DoubleUnaryOperator f =
                    x -> slope * (x - root);
            Result r = bisect(
                    f, root - 3.0, root + 5.0,
                    1.0e-10, 0.0, 100);
            verifyBracket(r, root, 1.0e-10);
            if (r.stop() == Stop.ITERATION_LIMIT
                    || r.stop() == Stop.PRECISION_LIMIT) {
                throw new AssertionError("Unexpected stop on line");
            }
        }
        System.out.println(
                "linearCheck=PASS (500 equations)");

        // Independent Math.sqrt reference, not binary search.
        for (int test = 0; test < 400; test++) {
            int number = 1 + random.nextInt(1_000_000);
            DoubleUnaryOperator f = x -> x * x - number;
            Result r = bisect(
                    f, 0.0, number + 1.0,
                    1.0e-9, 0.0, 120);
            verifyBracket(
                    r, Math.sqrt(number), 2.0e-9);
            if (r.stop() == Stop.ITERATION_LIMIT
                    || r.stop() == Stop.PRECISION_LIMIT) {
                throw new AssertionError(
                        "Unexpected stop on square root");
            }
        }
        System.out.println(
                "sqrtCheck=PASS (400 equations)");

        // Integer binary search checked by exact BigInteger
        // inequalities to avoid x*x overflow near Long.MAX_VALUE.
        for (int test = 0; test < 1000; test++) {
            long number = random.nextLong()
                    & Long.MAX_VALUE;
            long answer = floorSqrt(number);
            BigInteger n = BigInteger.valueOf(number);
            BigInteger x = BigInteger.valueOf(answer);
            BigInteger next = x.add(BigInteger.ONE);
            if (x.multiply(x).compareTo(n) > 0
                    || next.multiply(next).compareTo(n) <= 0) {
                throw new AssertionError(
                        "Wrong integer square root");
            }
        }
        System.out.println(
                "integerSqrtCheck=PASS (1000 values)");
    }

    public static void main(String[] args) {
        show("sqrt2",
                x -> x * x - 2.0,
                1.0, 2.0, 1.0e-12, 200);
        show("cubic",
                x -> x * x * x - x - 2.0,
                1.0, 2.0, 1.0e-12, 200);
        show("cos",
                x -> Math.cos(x) - x,
                0.0, 1.0, 1.0e-12, 200);
        show("endpoint",
                x -> x - 5.0,
                5.0, 9.0, 1.0e-12, 200);
        show("exactMid",
                x -> x * x * x,
                -1.0, 1.0, 1.0e-12, 200);
        show("limited",
                x -> x * x - 2.0,
                1.0, 2.0, 1.0e-15, 1);

        show("precision",
                x -> x - 1.0 - Double.MIN_VALUE,
                1.0, Math.nextUp(1.0), 0.0, 200);

        try {
            bisect(x -> x * x + 1.0,
                    -1.0, 1.0, 1.0e-12, 0.0, 80);
            throw new AssertionError(
                    "Expected same-sign rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("sameSign=rejected");
        }

        try {
            bisect(x -> (x - 1.0) * (x - 1.0),
                    0.0, 2.0, 1.0e-12, 0.0, 80);
            throw new AssertionError(
                    "Expected tangent-bracket rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("tangent=rejected");
        }

        try {
            bisect(x -> x == 0.0 ? Double.NaN : x,
                    -1.0, 1.0, 1.0e-12, 0.0, 80);
            throw new AssertionError(
                    "Expected non-finite function rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("nonFinite=rejected");
        }

        // Step functions are NOT continuous and cannot
        // justify a root via the Intermediate Value Theorem.
        System.out.println("stepFunction=notAValidIVTExample");

        long[] integers = {
            0L, 1L, 2L, 15L, 16L, 17L,
            Long.MAX_VALUE
        };
        for (long n : integers) {
            System.out.println(
                    "isqrt(" + n + ")=" + floorSqrt(n));
        }

        randomCheck();
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 BisectionRootDemo.java
java BisectionRootDemo
~~~

**Expected output** of the program above:

~~~text
sqrt2 root=1.414213562 stop=TOLERANCE iterations=39
cubic root=1.521379707 stop=TOLERANCE iterations=39
cos root=0.739085133 stop=TOLERANCE iterations=39
endpoint root=5.000000000 stop=ZERO_VALUE iterations=0
exactMid root=0.000000000 stop=ZERO_VALUE iterations=1
limited root=1.250000000 stop=ITERATION_LIMIT iterations=1
precision root=1.000000000 stop=PRECISION_LIMIT iterations=0
sameSign=rejected
tangent=rejected
nonFinite=rejected
stepFunction=notAValidIVTExample
isqrt(0)=0
isqrt(1)=1
isqrt(2)=1
isqrt(15)=3
isqrt(16)=4
isqrt(17)=4
isqrt(9223372036854775807)=3037000499
linearCheck=PASS (500 equations)
sqrtCheck=PASS (400 equations)
integerSqrtCheck=PASS (1000 values)
~~~

### Meaning of Each Test Group

**sqrt2:** f(x)=x²−2 continuous, endpoints of [1,2] opposite signs; 39 turns suffice for a bracket half-width ≤10^(−12). Printed estimate 1.414213562.

**cubic:** equation `x³−x−2=0`, has one root in [1,2], near 1.5213797068. Uses the same tolerance and reaches it after 39 turns. This test shows the algorithm is not only for square roots.

**cos:** root of `cos(x)=x` in [0,1], near 0.7390851332. With a continuous function and sign change, the same bisection model works even when f uses trigonometric functions.

**endpoint:** f(5)=0, immediately returns `ZERO_VALUE` in 0 iterations. This is an **evaluated zero function value**, not a general conclusion about all rounding errors.

**exactMid:** f(x)=x³ on [−1,1], midpoint 0 evaluates to exact 0, stops after one iteration.

**limited:** max 1 iteration for sqrt2 does not reach tolerance 10^(−15), so result 1.25 comes with `ITERATION_LIMIT`; 1.25 must not be mistaken for a satisfactory approximate root.

**precision:** on [1.0,Math.nextUp(1.0)], no double exists in between. With tolerance 0, the algorithm returns `PRECISION_LIMIT`, not claiming infinite subdivision succeeded.

**sameSign:** both endpoints of f(x)=x²+1 are positive, so an IVT bracket cannot be formed.

**tangent:** f(x)=(x−1)² actually has a root, but does not change sign on [0,2]; rejection here means **insufficient assumptions**, not a proof of “no root”.

**nonFinite:** function designed to return NaN at the midpoint; the program proactively throws an exception and rejects meaningless results.

**stepFunction:** just notes the discontinuous case with opposite-sign endpoints yet no root; **does not run bisection** on an IVT-violating example.

**isqrt:** computes the integer floor of the square root using **integer-predicate binary search**, safe even for `Long.MAX_VALUE` thanks to the condition `mid<=n/mid`.

**randomCheck:** 500 linear functions with predetermined integer roots and positive/negative slopes verified against algebraic roots, 400 equations `x²−n=0` verified against `Math.sqrt(n)` and the returned bracket, and 1000 integer square roots verified with exact BigInteger inequalities. PASS lines print only when all verifications succeed.

**Scope clarification:** randomized tests do not prove continuity of an arbitrary `DoubleUnaryOperator`. The IVT proof and root-enclosing invariant hold only when the user ensures the assumptions. `ZERO_VALUE`, `TOLERANCE`, `PRECISION_LIMIT`, `ITERATION_LIMIT` are **computational** statuses, not substitutes for the mathematical specification of f.

## 13. Real-Root Bisection Differs from Integer Answer Binary Search

Both methods take a midpoint and discard half the search space, but their **mathematical invariants differ**.

### 13.1. Bisection for Solving f(x)=0

- Space: real numbers in [a,b].
- Certificate: f **continuous**, f(a),f(b) change sign.
- Invariant: always retains **at least one root f(x)=0** inside the bracket.
- Stopping: half-width, iteration limit, double limit, or hitting 0.
- Result: real approximation along with bracket.

### 13.2. Binary Search on a Monotonic Predicate

Given `P(x)` over integers, of the form:

`false,false,…,false,true,true,…`

or reversed. We find the first/last position of the true region. Does not require a continuous real function or the Intermediate Value Theorem; only requires **P to be monotonic** along the ordered integer values examined.

Example **integer square root**:

`isqrt(n)=max{x∈Z, x≥0, x²≤n}`.

The predicate `P(x): x²≤n` is true for small x and false for large x. Code finds the **last true x**. Instead of multiplying `x*x` which can overflow long, for x>0 we check:

`x≤n/x`.

### 13.3. Do Not Misuse a Method Just Because Both Are Called “Binary”

- Discontinuous f where a threshold predicate is still monotonic: **integer/real binary search on a predicate** can be valid, while **IVT root bisection** must not be used solely on signs of f.
- Continuous function with multiple roots: root bisection can still find a root from an opposite-sign bracket, while predicate `f(x)<0` may be **non-monotonic** over the whole domain, precluding global binary search for a “false-to-true transition threshold”.
- Function with even-multiplicity tangent root: opposite signs at endpoints are not guaranteed, yet optimization or derivative/function-feature analysis can detect the root.
- A problem “find smallest x satisfying condition” requires **proving monotonicity of the condition**, not just looking at the expression f(x)=0.

## 14. Comparison with Newton and Secant

| Method | Required info | Strengths | Cautions |
| --- | --- | --- | --- |
| **Sign bisection** | Continuous function, opposite-sign bracket | Preserves enclosing interval, no derivative needed | Slower than fast-converging methods; misses even-multiplicity roots without sign change |
| **Newton–Raphson** | Derivative or derivative approximation; good starting point | Can converge quadratically near simple roots | Can diverge, leave domain, hit zero/near-zero derivative |
| **Secant** | Two initial approximations | No derivative needed, often fast | Standard version does not preserve bracket |
| **Brent** | Valid bracket and function values | Combines bracket reliability with fast interpolation | More complex implementation; still requires domain/discontinuity handling |

**Bisection is a good default** when stability and error bound proofs matter, without strong derivative assumptions. When high performance is the goal, a **hybrid** strategy can use Newton/secant when safe and fall back to bisection to preserve the bracket.

One should not advertise one algorithm as always faster: f evaluation cost, slope, initial conditions, and precision limits all affect the choice.

## 15. Finding an Initial Interval Properly

Not every problem gives [a,b] upfront. To create a **valid bracket**, one can:

1. Use understanding of domain and sign trends of f to choose a,b.
2. Evaluate f(a), f(b); check finiteness.
3. If an endpoint is 0, that is the computational result.
4. If the endpoints have opposite signs **and f is known to be continuous on the interval**, the bracket is valid.
5. If same sign, try other intervals or another approach; **do not** conclude “no root”.

### Expanding an Interval When Appropriate Guarantees Hold

For a monotonic function with a domain unbounded in one direction, one can expand b exponentially (doubling/exponential search) until a sign change is crossed, provided values are checked finite and inside the domain. However, “just double the endpoint until sign changes” **is not guaranteed to succeed for every function** and can run into asymptotes, double overflow, or skip tangent roots.

### Grid Scanning Also Has Limitations

Scanning a grid of points to find two opposite-sign points is useful for finding **multiple brackets**. However:

- A scan interval may contain **two roots**, leaving endpoint signs identical.
- Even-multiplicity roots may not change sign.
- Discontinuous functions can still change sign without a root.
- A coarse grid can miss closely spaced roots.

Thus grid scanning is only a tool to **detect bracket candidates**, not a replacement for mathematical checks.

## 16. Common Mistakes

1. Opposite endpoint signs yet **failing to check continuity** on the interval.
2. Assuming opposite endpoint signs always suffice for any function, including step functions or rational functions with poles.
3. Assuming same-sign endpoints prove the equation has no root.
4. Forgetting to check f(a)=0, f(b)=0 before requiring strict sign opposition.
5. Forgetting that even-multiplicity roots may **not cause a sign change**.
6. Assuming a unique root without monotonicity or another proof.
7. Thinking monotonicity is required to use bisection to find **one** root.
8. Using the wrong half-interval update rule when f is decreasing.
9. Hardcoding “if f(mid)<0 increase a” without checking the sign of f(a).
10. Failing to preserve the opposite-sign invariant of endpoints after each step.
11. Using `(a+b)/2` with very large a,b, causing unnecessary overflow.
12. Using `a+(b-a)/2` without realizing b-a can also overflow if the interval is too wide; the demo rejects that case.
13. Not checking `Double.isFinite` on endpoints or f(mid).
14. Using the sign of `f(a)*f(mid)` which can underflow or overflow instead of direct sign comparison.
15. Confusing number of printed digits with guaranteed error.
16. Stopping solely because `|f(mid)|<eps` without a condition relating residual to position error.
17. Using pure relative tolerance when the root is 0.
18. Setting absolute epsilon smaller than double resolution in the numeric region while still demanding the algorithm “must achieve it”.
19. Failing to detect mid==a or mid==b and looping infinitely.
20. Having maxIterations yet still reporting tolerance met upon exhausting iterations.
21. Using maxIterations=0 without a clear policy.
22. Returning a computed 0 due to underflow and claiming an exact algebraic root in all cases.
23. Computing bracket width but forgetting to divide by 2 when reporting the midpoint error bound.
24. Failing to distinguish guaranteeing **at least one** root near estimate from guaranteeing a **unique** root.
25. Returning only estimate and dropping bracket and reason in an API requiring reliability.
26. Forgetting that f can be undefined inside the interval even if defined at both endpoints.
27. Evaluating f outside its domain without reporting it.
28. Assuming `Math.sqrt`/`Math.log` are valid for all real inputs.
29. Applying real-root bisection to integer search without proving predicate monotonicity.
30. Using `mid*mid<=n` with long integers, causing overflow instead of `mid<=n/mid`.
31. Thinking all binary searches are the same algorithm and require the same IVT condition.
32. Using the wrong comparison sign causing integer binary search to skip the last valid element.
33. Failing to test roots exactly at endpoints, exact midpoint, and non-sign-changing roots.
34. Testing only increasing functions, not decreasing functions.
35. Failing to test low maxIterations to verify non-converged status.
36. Failing to test adjacent doubles to see resolution limits.
37. Failing to test near values causing f to return Infinity/NaN.
38. Treating a randomized test suite as proof that an arbitrary function is continuous.
39. Ignoring the possibility of multiple roots inside the interval when interpreting results.
40. Using bisection instead of extremum search without a valid problem transformation.

## 17. Exercises with Solutions

**Exercise 1.** Given f(x)=x²−2 on [1,2], is there a valid bracket? **Answer:** yes; the function is continuous and f(1)<0, f(2)>0.

**Exercise 2.** First midpoint of [1,2]? **Answer:** 1.5.

**Exercise 3.** For f(x)=x²−2, what is f(1.5)? **Answer:** 0.25 >0.

**Exercise 4.** After step 1, which half is kept? **Answer:** [1,1.5].

**Exercise 5.** At m=1.25, what is f(m)? **Answer:** −0.4375, so keep [1.25,1.5].

**Exercise 6.** After k ideal bisection steps, bracket width? **Answer:** (b−a)/2^k.

**Exercise 7.** Maximum position error when returning the midpoint? **Answer:** half the bracket width, i.e., (b−a)/2^(k+1).

**Exercise 8.** With W=1 and ε=10^(−6), roughly how many steps suffice? **Answer:** 19 ideal steps.

**Exercise 9.** Continuous function, f(a)f(b)<0: at least one root or unique root? **Answer:** at least one root; uniqueness requires additional conditions.

**Exercise 10.** Is strict monotonicity required for bisection to find one root? **Answer:** no.

**Exercise 11.** What additional conclusion does strict monotonicity with a bracket give? **Answer:** unique root.

**Exercise 12.** Does f(x)=(x−1)² on [0,2] have a root? **Answer:** yes, x=1; however, endpoints do not change sign.

**Exercise 13.** Can sign-based bisection conclude “no root” from Exercise 12? **Answer:** no; only conclude there is no suitable sign-changing bracket.

**Exercise 14.** Does step function f(x)=−1 if x<0, +1 if x≥0 on [−1,1] have a root? **Answer:** no; opposite signs are insufficient due to discontinuity.

**Exercise 15.** Is f(x)=1/(x−1) on [0,2] valid for applying IVT? **Answer:** no; undefined at x=1.

**Exercise 16.** Why check `Double.isFinite`? **Answer:** avoid using NaN/Infinity as the basis for choosing a half-bracket.

**Exercise 17.** Why not check signs via `f(a)*f(m)>0` in double? **Answer:** the product can overflow/underflow.

**Exercise 18.** If f(a),f(m) have the same sign, which interval is kept? **Answer:** [m,b], since f(m) and f(b) have opposite signs.

**Exercise 19.** If f(a),f(m) have opposite signs, which interval is kept? **Answer:** [a,m].

**Exercise 20.** When f(mid)==0 on the machine, what status? **Answer:** ZERO_VALUE; it describes the evaluation, not necessarily proving an exact algebraic root in all contexts.

**Exercise 21.** When half-width ≤ tolerance is reached, what status? **Answer:** TOLERANCE.

**Exercise 22.** When mid equals an endpoint because double has no intermediate value, what status? **Answer:** PRECISION_LIMIT.

**Exercise 23.** When iterations run out before reaching tolerance, what status? **Answer:** ITERATION_LIMIT.

**Exercise 24.** Why does a small residual not guarantee a small position error? **Answer:** the function can be flat near the root; e.g. (x−100)³.

**Exercise 25.** With relative epsilon yet a root near 0, what should be done? **Answer:** combine with absolute tolerance and clearly define the error norm.

**Exercise 26.** Way to compute mid avoiding overflow from adding a+b? **Answer:** `a+(b−a)/2` when b−a is finite.

**Exercise 27.** Does isqrt(n) need IVT? **Answer:** no; it uses monotonicity of the integer condition `x²≤n`.

**Exercise 28.** How to avoid overflow when checking `x²≤n` for x>0? **Answer:** `x≤n/x`.

**Exercise 29.** What is floorSqrt(Long.MAX_VALUE)? **Answer:** 3037000499.

**Exercise 30.** When a function has three roots −1,0,1 on [−2,2], does opposite-sign bisection find all roots? **Answer:** no; it finds one root, and in this example mid=0 stops immediately.

**Exercise 31.** Why can grid scanning miss an even-multiplicity root? **Answer:** sign does not change when crossing a tangent root.

**Exercise 32.** Given a strictly decreasing function with f(a)>0>f(b), is sign-based bisection still valid? **Answer:** yes; only compare sign with current f(a), without hardcoding an increasing direction.

**Exercise 33.** If f(a)=0, do we need to run the loop? **Answer:** no; return a immediately.

**Exercise 34.** When two doubles are adjacent, does requesting epsilon=0 guarantee stopping via zero-value? **Answer:** no; it can stop with PRECISION_LIMIT.

**Exercise 35.** If you want to find a root but cannot find a sign-changing bracket, what should you do? **Answer:** analyze function properties, try other intervals, search for extrema/multiple roots, or use another suitable method; do not assert no root exists.

## 18. Checklist Before Using Bisection

1. Clearly determined whether the problem is **f(x)=0** or finding a predicate threshold?
2. Is f **defined and continuous** on all of [a,b]?
3. Are a,b finite, with a<b and width b−a valid for the numeric type?
4. Computed f(a),f(b) and confirmed they are finite?
5. Handled f(a)==0 or f(b)==0?
6. If endpoints have the same sign, noted this is **lack of a bracket**, not certainty of no root?
7. Understood that even-multiplicity roots cannot be detected by sign change alone?
8. Is a **unique** root required; if so, proven strict monotonicity or another condition?
9. Updated the half-interval by **sign relative to the current endpoint**, working for both increasing and decreasing functions?
10. Preserved the opposite-endpoint-sign invariant after every step?
11. Used an overflow-safe midpoint for the chosen numeric type?
12. Checked f(mid) is not NaN/Infinity before deciding?
13. Avoided checking signs by multiplying f(a)*f(mid) which can overflow/underflow?
14. Is desired error measured in **x**, in **f(x)**, or both?
15. If stopping on half-width, able to report the midpoint error bound?
16. Is the absolute tolerance appropriate for the root's scale of magnitude?
17. If using relative tolerance, is there a plan when the root is near 0?
18. Enforced an iteration limit and distinguished “out of turns” from “tolerance met”?
19. Detected **mid coinciding with an endpoint** when double runs out of resolution?
20. Does the API result include **estimate, bracket, iterations, stop reason** so users can judge reliability?
21. When f evaluates approximately to 0, avoided claiming “mathematically exact root”?
22. If multiple roots exist, understood bisection only guarantees **one root inside the remaining bracket**?
23. Tested increasing functions, decreasing functions, endpoint roots, midpoint roots, and non-sign-changing cases?
24. Tested a discontinuous function to remember that the algorithm must be **applied conditionally**?
25. For integer binary search, proven predicate monotonicity and avoided index multiplication/addition overflow?
26. Cross-checked against known roots or independent checks, without confusing tests for an IVT proof?

**Remember:** real-root bisection is reliable only when **f is continuous** and the initial interval has **two opposite-sign values**, or a root is evaluated directly at an endpoint. Each turn keeps the **half-interval still containing a root**; the bracket midpoint has position error bounded by **half the width**. Monotonicity helps guarantee **uniqueness**, not required to find a root. In Java, one must check NaN/Infinity, compare signs without products, cap iterations, and stop honestly when `double` cannot subdivide further.
