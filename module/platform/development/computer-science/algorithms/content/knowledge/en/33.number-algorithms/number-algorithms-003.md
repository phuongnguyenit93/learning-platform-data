# Ternary Search on Unimodal Functions and Applicability Limits

**Ternary search** is a technique for **narrowing the interval containing an extremum** of a function with a **unimodal** structure. On an interval, if a function decreases then increases once, we can find the **global minimum**; if it increases then decreases, we find the **global maximum**. At each step, the algorithm picks two interior points in the interval and compares function values at those two points to discard a portion guaranteed not to contain the extremum.

This technique is often presented with formulas dividing the interval into **three parts**. However, whether it works **does not lie in the number three**: what decides validity is whether **the function's shape allows deducing the branch containing the solution from two values**.

This lesson belongs to the **Numerical Algorithms** group, focusing on:

- Definition of unimodality for continuous functions and discrete sequences, minimum/maximum cases.
- Formulas for choosing m₁,m₂, segment-discarding rules, and safety proofs.
- Implementations for **real domains** and **integer domains**.
- Handling **equal** values, flat extremum segments, and other plateaus.
- Distinguishing **convex functions**, **strictly unimodal functions**, and **weakly unimodal functions**.
- Complexity in terms of function calls; floating-point error and index overflow.
- When **slope binary search** is more appropriate than ternary search.
- Counterexamples for insufficiently strong unimodality, multimodal functions, and noisy discrete functions.
- Standalone **Java 17+** program, sample run output, and oracle-based verification.

**Important warning:** do not treat every “non-increasing then non-decreasing” function as a case where you can arbitrarily shrink the interval when **f(m₁)=f(m₂)**. If there is a plateau outside the valley floor, two equal points may both lie on a high flat segment while the minimum lies outside the interval between them. A conventional ternary search implementation can then **return the wrong answer**.

## 1. Single-Variable Optimization on an Interval

Given a function f and an input interval:

**[L,R]**, with L≤R.

We may need:

- **argmin f(x):** a value x at which f(x) is smallest on the interval.
- **min f(x):** the smallest value of the function.
- **argmax f(x):** a value x at which f(x) is largest.
- **max f(x):** the largest value.

**Returning the position** and **returning the value** are different tasks: a function can have multiple optimal points. If the problem requires the **optimal point with the smallest index**, there must be an explicit tie-breaking rule.

Example:

**f(x)=(x−7)²+3** over integers from −20 to 20.

The unique minimum is **x=7**, value **3**.

Maximum example:

**g(x)=100−(x+4)²**.

The unique maximum is **x=−4**, value **100**.

These quadratic functions are classic unimodal cases, though not every function shares that same structure.

## 2. Strictly Unimodal and Weakly Unimodal

For the goal of **finding a minimum**, a strong definition that makes algorithmic proofs straightforward is:

There exists x* such that:

- f **strictly decreases** as x increases on [L,x*].
- f **strictly increases** as x increases on [x*,R].

We call this **strictly unimodal for a minimum**. The cases x*=L or x*=R are allowed: then the function may be purely increasing or purely decreasing over the whole interval.

For a maximum, reverse both directions:

- **Strictly increasing** up to x*.
- Then **strictly decreasing**.

This is the class of functions where comparing two points and narrowing three segments works cleanly.

### Weakly Unimodal

A weaker definition for a minimum:

- f is **non-increasing** up to a bottom point/interval.
- Then f is **non-decreasing**.

It allows **flat segments** at various heights. These flat segments can lie **before or after** the minimum.

Under the weak definition, comparing two equal values **is insufficient to prove** the minimum lies between them. This is one of the most easily overlooked limitations of ternary search.

### Flat Bottom Yet Strict on Both Sides

A very useful intermediate case:

- f strictly decreases before a bottom interval [a,b].
- f attains the same minimum value at every point in [a,b].
- f strictly increases after the bottom interval.

Ternary search can find **one** optimal point when equality is handled properly. However, it **does not automatically guarantee finding the optimal point with the smallest index** in all of [a,b].

## 3. Convex Functions and Unimodality

A **convex** function on an interval satisfies:

**f(λx+(1−λ)y) ≤ λf(x)+(1−λ)f(y)**

for all x,y in the interval and λ∈[0,1].

A convex function on an interval can have:

- A unique minimum.
- A flat minimum interval.
- A minimum at the left or right endpoint.

For a finite convex function on an interval, equal values at m₁<m₂ do not permit a **strictly lower** minimum to lie strictly left of m₁ or strictly right of m₂; we can keep [m₁,m₂] to find a minimum. This is a stronger property than general weak unimodality.

**Convex does not mean strictly unimodal.** A constant function is convex yet has infinitely many minimum points.

### A Unimodal Function Is Not Necessarily Convex

For instance, f(x)=|x|^(1/2) has a minimum at x=0 and decreases then increases on an interval containing 0. It can illustrate comparison-based minimum finding, yet is not convex on the whole interval.

Thus ternary search can be used for many **strictly unimodal** functions without proving convexity. Conversely, when **convexity** is proven, additional tools like slope search or derivatives become available.

### Maximum of a Concave Function

If g is concave, then −g is convex. Finding max g is equivalent to finding min (−g) if negation is computationally safe.

In code, one can use a **maximize** flag and reverse comparison direction without actually computing −g; this avoids overflow if g returns a `long` equal to Long.MIN_VALUE.

## 4. Two Points m₁ and m₂ Dividing the Interval into Three Parts

For the real domain:

**m₁=L+(R−L)/3**.

**m₂=R−(R−L)/3**.

We have:

**L<m₁<m₂<R**, as long as the interval is wide enough and floating-point arithmetic still distinguishes the numbers.

The three parts are:

**[L,m₁]**, **[m₁,m₂]**, **[m₂,R]**.

For **finding a minimum** of a strictly unimodal function, compare:

- **f(m₁)>f(m₂):** the minimum cannot lie left of m₁; keep **[m₁,R]**.
- **f(m₁)<f(m₂):** the minimum cannot lie right of m₂; keep **[L,m₂]**.
- **f(m₁)=f(m₂):** the minimum lies in **[m₁,m₂]** if the shape assumption is strong enough (e.g., strictly unimodal or convex); keep the middle segment.

For **finding a maximum**, flip the signs of the two inequality cases:

- **f(m₁)<f(m₂):** keep [m₁,R].
- **f(m₁)>f(m₂):** keep [L,m₂].
- **Equal:** keep [m₁,m₂] only if assumptions guarantee safety of the equality branch.

### Continuous Pseudocode

~~~text
TERNARY_MIN_REAL(f, L, R):
    require suitable shape on [L,R]

    repeat a fixed number of iterations:
        m1 = L + (R-L)/3
        m2 = R - (R-L)/3

        if f(m1) > f(m2):
            L = m1
        else if f(m1) < f(m2):
            R = m2
        else:
            L = m1
            R = m2

    return (L+R)/2
~~~

Pseudocode is a mathematical model; a floating-point implementation must also check **NaN, infinity, loss of progress, and error**.

## 5. Why Is the f(m₁)>f(m₂) Branch Safe?

Suppose f strictly decreases then strictly increases and we seek the min.

Let L<m₁<m₂<R and **f(m₁)>f(m₂)**.

If x*≤m₁, the entire segment [m₁,m₂] would lie on the **non-decreasing** side after the optimum, so:

**f(m₁)≤f(m₂)**.

This contradicts **f(m₁)>f(m₂)**.

Thus x*>m₁, and keeping **[m₁,R]** does not discard the solution.

Even under **weak unimodality**, the strict-inequality branch remains safe: if a minimum lay left of m₁, f would be non-decreasing from m₁ to m₂, making f(m₁)>f(m₂) impossible.

### The f(m₁)<f(m₂) Branch

Symmetrically: if x*≥m₂, f must be non-increasing from m₁ to m₂. Observing f(m₁)<f(m₂) makes this impossible. Hence keeping **[L,m₂]** is safe.

### Equality Case Requires Additional Conditions

Under **strictly decreasing then strictly increasing**, if x*<m₁ then f(m₁)<f(m₂); if x*>m₂ then f(m₁)>f(m₂). Therefore:

**f(m₁)=f(m₂) ⇒ x*∈[m₁,m₂]**.

Similarly, for convex f, one can prove a minimum exists in [m₁,m₂]. But for weak unimodality **without convexity or strictness on both sides**, this implication can be false.

## 6. Counterexample: High Plateau Hiding the Minimum

Consider a sequence over indices **0..11**:

~~~text
index:  0  1  2  3  4  5  6  7  8  9 10 11
f(i):  10 10 10 10 10 10 10 10 10  0  1  2
~~~

This sequence is **non-increasing** from 0 to 9, then **increasing** from 9 to 11, so it satisfies the **weakly unimodal** definition for a minimum.

The unique optimal point is **i=9**, f(9)=0.

Ternary search on [0,11]:

**m₁=0+floor(11/3)=3**.

**m₂=11−floor(11/3)=8**.

We see:

**f(3)=f(8)=10**.

If implemented with the equality branch:

**L=m₁=3**, **R=m₂=8**,

we have **discarded i=9**, the true optimum.

The result of an algorithm continuing to search on [3,8] certainly cannot be the right answer.

### This Is Not a Rounding Error

All values are small integers and computed exactly. The root cause is that **the function-shape assumption was not strong enough**.

There is also a symmetric counterexample with a high plateau on the right and the minimum left of m₁. Therefore one cannot always choose to discard either the left or right part when two values are equal and still be correct on **every** weakly unimodal sequence.

### Practical Lesson

Do not write “ternary search is always correct for any non-increasing then non-decreasing sequence” without adding rules/assumptions for plateau handling.

If you only know a sequence is **weakly unimodal** and high plateaus can appear anywhere, the general safe approach is an **O(n) scan** or acquiring more structure to prove a faster algorithm. A case where nearly all elements are equal and only one element is lower can force a search to inspect very many positions.

## 7. Continuous Example: Quadratic Function with Minimum at x=2.5

Consider:

**f(x)=(x−2.5)²+1**.

The function strictly decreases before 2.5 and strictly increases after 2.5.

Exact minimum:

**x*=2.5**, **f(x*)=1**.

On [−20,20], trisect at two points. First turn:

**m₁=−20+40/3≈−6.6667**.

**m₂=20−40/3≈6.6667**.

Evaluate:

**f(m₁)≈85.0278**.

**f(m₂)≈18.3611**.

Since **f(m₁)>f(m₂)**, discard the part left of m₁; the minimum still lies in the new interval [m₁,20].

Repeating the process narrows the enclosing interval around 2.5.

### Practical Output Should Be Understood as an Approximation

In the real domain, the program uses double. The returned value is usually **very close to 2.5**, not a pledge to represent every irrational x* or every function with absolute exactness.

For example, printing to six decimal places:

~~~text
Continuous minimum: x=2.500000, value=1.000000
~~~

To avoid confusion, “accurate to six digits” only describes the formatting and illustrative test case; the accuracy of the algorithm on an arbitrary problem must be analyzed based on arithmetic conditions and the shape of f.

## 8. Maximum Finding Example

Given:

**g(x)=12−(x+3)²**.

This is a downward-opening parabola, increasing before x=−3 and decreasing afterward. Global maximum on any interval containing −3:

**x*=−3**, **g(x*)=12**.

When running maximum search:

- If **g(m₁)<g(m₂)**, better points are on the right, keep [m₁,R].
- If **g(m₁)>g(m₂)**, better points are on the left, keep [L,m₂].
- If equal, under sufficiently strong shape, keep [m₁,m₂].

Example output:

~~~text
Continuous maximum: x=-3.000000, value=12.000000
~~~

### No Need to Multiply Function Values by −1

One could turn max g into min (−g), but if g returns a **long** near Long.MIN_VALUE, negation can overflow.

A general function with a **maximize** flag and **reversed comparisons** avoids the −g operation when unnecessary.

## 9. Extremum at the Boundary

A monotonic function over the entire interval can also be viewed as a unimodal case with an extremum at the boundary.

Example:

**f(x)=2x+3** on [−5,5].

The function is strictly increasing, so the minimum is at:

**x=−5**, **f(−5)=−7**.

Continuous ternary search keeps the left part repeatedly and converges to the left boundary.

In the opposite case, if the function strictly decreases over the entire interval, the minimum lies at the **right boundary**.

### Do Not Skip Endpoints When Scanning Discrete Sequences

In the integer domain, the algorithm must check both **L and R** if they remain in the final interval. Checking only interior points and dropping endpoints can miss the exact answer.

If only one point L=R remains, return that point directly; no need to compute m₁,m₂.

## 10. Floating-Point Error, EPS, and Iteration Count

For the continuous domain, two common stopping methods:

1. **Fixed number of iterations**, e.g., 120–200 iterations for double on problems with moderate coordinates.
2. **Stop when R−L≤EPS**.

The first is easy to write, though not every problem needs 200 turns. The second relates directly to **x-axis accuracy**.

### Interval Contraction Rate

If we always keep [m₁,R] or [L,m₂], the new interval length is approximately:

**2/3 of the old length**.

After k iterations:

**width_k≤(2/3)^k·width_0**,

in ideal real arithmetic.

To get width_k≤EPS, we need roughly:

**k≥log(width_0/EPS)/log(3/2)**.

Hence the iteration count is:

**O(log((R−L)/EPS))**.

### Error in x Does Not Equal Error in f(x)

If f has Lipschitz constant K on the interval of interest:

**|f(x)−f(y)|≤K|x−y|**,

then an x error bound can yield a function-value error bound via K. Without smoothness conditions or variation bounds, “short interval” alone does not quantitatively imply small f(x) error.

### Double Has Resolution Limits

When L,R are very close relative to their absolute magnitudes, it can happen that:

- m₁ rounds to L.
- m₂ rounds to R.
- m₁ and m₂ round to the same number.
- f(m₁) and f(m₂) become the same double value despite differing mathematically.

The demo program checks that the points must be **strictly distinct** before updating. Otherwise narrowing can stall or the loop can repeat the same set of values.

### Rule for Setting EPS

EPS should derive from **answer requirements and data scale**, not copying a constant mechanically. With coordinates around 10^15, EPS=10^−12 may be smaller than the gap between adjacent doubles; such a requirement may be infeasible in standard double.

## 11. Integer Domain: Cannot Use EPS Alone

For a discrete domain:

**x∈{L,L+1,...,R}**.

There is no notion of “stop when length is smaller than 10^−9 and take midpoint” to return an exact integer index. We must:

1. Narrow the interval using integer indices m₁,m₂.
2. Guarantee the number of elements strictly decreases after each turn.
3. When very few indices remain, **scan all of them** and pick the best f value.

Formula:

**third=floor((R−L)/3)**.

**m₁=L+third**.

**m₂=R−third**.

When R−L>3, we have at least third≥1 and m₁<m₂, so the two points do not overlap.

### Rule for Discrete Min

For a strictly unimodal function or a sufficiently strong function class like **discrete convex functions**:

- f(m₁)>f(m₂) ⇒ discard indices ≤m₁, keep **[m₁+1,R]**.
- f(m₁)<f(m₂) ⇒ discard indices ≥m₂, keep **[L,m₂−1]**.
- f(m₁)=f(m₂) ⇒ keep **[m₁,m₂]** under assumptions guaranteeing an optimum exists in this segment.

When **R−L≤3**, at most **4 indices** remain; scan them directly to get the answer.

### Why Can +1 or −1 Be Used?

When **f(m₁)>f(m₂)**, m₁ **cannot be a minimum point** because m₂ already has a smaller value. We can discard m₁.

Symmetrically, if f(m₁)<f(m₂) then m₂ cannot be a minimum point.

This is only valid if function comparisons/evaluations are genuinely exact and the function meets appropriate shape conditions.

## 12. Flat Bottom in the Integer Domain

Consider the function:

**f(x)=2+dist(x,[4,6])²**,

with dist(x,[4,6]) equal to:

- 4−x if x<4.
- 0 if 4≤x≤6.
- x−6 if x>6.

The function has optimal points:

**x=4,5,6**, all with value **2**.

It strictly decreases before 4, is flat at the bottom, and strictly increases after 6; it is also a discrete convex function.

A valid ternary search may return **4, 5, or 6**.

If the problem asks for **any argmin**, all three are right.

If the problem asks for the **smallest argmin**, the answer must be **4**, yet the narrowing rule [m₁,m₂] on equality can discard optimal points on the left edge of the plateau.

### Tie-Break Rule in the Final Scan

In code, when two values are equal, the final scan loop only updates on a **strictly better** value. This keeps the smallest index **within the remaining final interval**.

It does **not** guarantee the smallest optimal index of the **entire initial interval** if interval shrinking already discarded other optimal points.

To find the **left end of a minimum plateau**, if f is discrete convex, use binary search via f(mid)≤f(mid+1) presented in the next section.

## 13. Discrete Convex Functions and Slope

A sequence f over integer indices is **discrete convex** if its forward differences:

**Δf(i)=f(i+1)−f(i)**

are non-decreasing as i increases.

That is:

**Δf(i+1)≥Δf(i)**.

For a discrete convex function, differences can be negative, then 0, then positive; the order never reverses.

### Binary Search for the Leftmost argmin

On an interval [L,R] of integer indices:

~~~text
while L < R:
    mid = L + floor((R-L)/2)

    if f(mid) <= f(mid+1):
        R = mid
    else:
        L = mid+1

return L
~~~

Since the differences are non-decreasing, when f(mid)≤f(mid+1), a leftmost minimum lies at or before mid. Conversely, if f(mid)>f(mid+1), all minima lie after mid.

This takes **O(log(R−L+1)) comparisons**, each using two function values.

### Why Does This Not Apply to Every Weakly Unimodal Sequence?

With the high-plateau counterexample:

~~~text
10 10 10 10 10 10 10 10 10 0 1 2
~~~

f(mid)=f(mid+1) on the high flat region. The ≤ rule can cut off the right side where the true minimum lies.

That sequence is **not discrete convex** because the differences are 0 and then suddenly drop to −10: the difference sequence decreased.

**Proof of discrete convexity** is required as valid grounds for slope binary search when arbitrary flat segments exist.

## 14. Why Does Ternary Search Need Fewer/Different Function Evaluations Than Derivative Search?

Ternary search finds an extremum **solely from f values**, without requiring:

- A derivative formula.
- Gradients.
- Stable finite-difference computation for complex continuous functions.

Each iteration typically evaluates f at **two points**. For functions with high evaluation cost (e.g., running a simulation), the number of function calls can matter more than a few additions/multiplications.

### Binary Search by Derivative Sign

If f is differentiable and **f' has appropriate monotonicity**, one can solve f'(x)=0 via binary search on the sign of the derivative. However:

- The derivative might not exist at minima like |x|.
- The derivative might be hard or expensive to compute.
- If f has multiple extrema, derivative sign alone cannot deduce a global extremum.

### Golden-Section Search

**Golden-section search** also narrows an extremum-enclosing interval for unimodal functions and can **reuse one function value** from the previous iteration, reducing f evaluations when evaluations are very expensive.

Ternary search divides by three using a simple formula, easy to prove and implement; it is not necessarily optimal in evaluation count for every setting.

Choose based on problem conditions: query count, cost of f, error, and shape, not just because an algorithm has a short name.

## 15. Multimodal Functions: Ternary Search Does Not Guarantee Global Optimum

Example:

**f(x)=sin(x)** on [0,10π].

The function has many minima and maxima. Comparing two points m₁,m₂, the position with the better value **is insufficient to tell** which part contains the desired global minimum.

A discarded branch may contain another global minimum.

Similarly, if f has two “valleys” separated by a “hill”, discarding one side from two probe samples can miss the answer.

### Continuous Does Not Mean Unimodal

Continuity only guarantees (on a closed bounded interval) that extrema exist by Weierstrass's theorem. It **does not guarantee a single-valley or single-peak structure**.

To use ternary search, one needs a **proof from the formula**, from convexity/concavity, derivatives, or problem structure that the shape holds across **the entire interval considered**.

### A Plot “Looking Like One Peak” Is Not Enough

Sampling a few points can miss a narrow extremum. Noise, discontinuities, or measurement errors can also break unimodality.

If the shape cannot be proven, the algorithm needs another strategy: scanning, structure-based interval splitting, global optimization with assumptions, or specialized numerical methods.

## 16. Potential Applications

### Optimizing a Geometric Quantity by a Parameter

For example, point P moves along a line, and we want to pick parameter t to minimize the **sum of squared distances** to a set of points. The objective function is quadratic in t, convex, and has one valley.

If the problem needs a 1D minimum and the objective formula is defined, ternary search is easy to implement.

### Choosing a Time Minimizing Total Cost

A cost might consist of one part **decreasing with time** and one part **increasing with time**. The sum is not automatically unimodal just because components have opposite monotonicities; check **rates of change** or prove convexity/unimodality.

Example:

**f(t)=a(t−t₀)²+c** with a>0 is convex and has minimum t=t₀.

### Optimizing Length/Value in a Discrete Sequence

If a score by index k truly strictly increases then strictly decreases, ternary search can find the **peak** instead of scanning all elements.

However, if the score comes from complex dynamic programming, do not guess unimodality from just a few small tests.

### When Not to Use

- Functions with multiple increasing/decreasing regions.
- Constraints creating **multiple disjoint feasible intervals**.
- Sequences known only to be “non-increasing then non-decreasing” that may have high plateaus before the minimum.
- Evaluating f is expensive without a call-count bound.
- Problem requires error smaller than double resolution.
- Discrete problems needing **all minimum positions** or left-boundary tie-breaking that ternary search does not preserve.

## 17. Complete Java 17+: Continuous, Discrete, Convex, and Counterexample

The standalone program contains:

1. **ternaryReal** for real functions strictly unimodal or cases with equivalent contraction guarantees; returns an approximate x and f(x).
2. **ternaryInt** for closed int intervals [left,right], using long index subtraction to avoid overflow and **scanning at most four final points**.
3. **leftmostConvexMin** for a discrete convex sequence, returning the **smallest index** attaining the minimum.
4. Examples of quadratics, absolute value, boundary extrema, minimum plateau, and the **high plateau** case intentionally violating safety conditions.

Both ternary functions **rely on a shape contract**: the caller must provide a function with sufficiently strong unimodality. They **do not automatically detect or prove unimodality** of f.

**Save file: TernarySearchUnimodalDemo.java**

~~~java
import java.util.Locale;
import java.util.function.DoubleUnaryOperator;
import java.util.function.IntToLongFunction;

public class TernarySearchUnimodalDemo {

    record RealResult(double arg, double value) {}

    record IntResult(int arg, long value) {}

    // For continuous strictly unimodal functions, or another
    // shape assumption that justifies the equality branch.
    static RealResult ternaryReal(
            DoubleUnaryOperator f,
            double left, double right,
            boolean maximize) {

        if (!Double.isFinite(left)
                || !Double.isFinite(right)
                || left > right) {
            throw new IllegalArgumentException(
                    "Invalid real interval");
        }

        for (int iteration = 0; iteration < 180; iteration++) {
            double third = (right - left) / 3.0;
            double m1 = left + third;
            double m2 = right - third;

            // Stop if floating-point rounding prevents progress.
            if (!(left < m1 && m1 < m2 && m2 < right)) {
                break;
            }

            double y1 = f.applyAsDouble(m1);
            double y2 = f.applyAsDouble(m2);

            if (!Double.isFinite(y1)
                    || !Double.isFinite(y2)) {
                throw new ArithmeticException(
                        "Function returned non-finite value");
            }

            if (maximize ? y1 < y2 : y1 > y2) {
                left = m1;
            } else if (maximize ? y1 > y2 : y1 < y2) {
                right = m2;
            } else {
                // Safe only under the declared shape assumption.
                left = m1;
                right = m2;
            }
        }

        double arg = left + (right - left) / 2.0;
        double value = f.applyAsDouble(arg);

        if (!Double.isFinite(value)) {
            throw new ArithmeticException(
                    "Non-finite optimum value");
        }

        return new RealResult(arg, value);
    }

    // Inclusive integer interval; O(log N) comparisons under
    // strict unimodality or suitable discrete convexity.
    static IntResult ternaryInt(
            IntToLongFunction f,
            int left, int right,
            boolean maximize) {

        if (left > right) {
            throw new IllegalArgumentException(
                    "Empty integer interval");
        }

        while ((long) right - left > 3L) {
            long third = ((long) right - left) / 3L;
            int m1 = (int) (left + third);
            int m2 = (int) (right - third);

            long y1 = f.applyAsLong(m1);
            long y2 = f.applyAsLong(m2);

            if (maximize ? y1 < y2 : y1 > y2) {
                left = m1 + 1;
            } else if (maximize ? y1 > y2 : y1 < y2) {
                right = m2 - 1;
            } else {
                // Not safe for arbitrary weak unimodality.
                left = m1;
                right = m2;
            }
        }

        int best = left;
        long bestValue = f.applyAsLong(left);

        // Use a long loop counter to avoid overflow at MAX_VALUE.
        for (long x = (long) left + 1; x <= right; x++) {
            long value = f.applyAsLong((int) x);
            if (maximize ? value > bestValue
                         : value < bestValue) {
                best = (int) x;
                bestValue = value;
            }
        }

        return new IntResult(best, bestValue);
    }

    // For DISCRETE CONVEX f only:
    // delta(i) = f(i+1) - f(i) is nondecreasing.
    // Returns the globally leftmost minimizer.
    static IntResult leftmostConvexMin(
            IntToLongFunction f, int left, int right) {

        if (left > right) {
            throw new IllegalArgumentException(
                    "Empty integer interval");
        }

        while (left < right) {
            int mid = (int) (
                    (long) left + ((long) right - left) / 2L);

            long a = f.applyAsLong(mid);
            long b = f.applyAsLong(mid + 1);

            if (a <= b) {
                right = mid;
            } else {
                left = mid + 1;
            }
        }

        return new IntResult(left, f.applyAsLong(left));
    }

    static long quadratic(int x) {
        long d = x - 7L;
        return d * d + 3L;
    }

    static long plateau(int x) {
        long distance = x < 4 ? 4L - x
                : x > 6 ? (long) x - 6L : 0L;
        return 2L + distance * distance;
    }

    static void showReal(
            String title, RealResult result) {
        System.out.printf(Locale.ROOT,
                "%s: x=%.6f, value=%.6f%n",
                title, result.arg(), result.value());
    }

    static void showInt(
            String title, IntResult result) {
        System.out.println(title + ": arg=" + result.arg()
                + ", value=" + result.value());
    }

    public static void main(String[] args) {

        showReal("Continuous minimum",
                ternaryReal(
                        x -> (x - 2.5) * (x - 2.5) + 1.0,
                        -20.0, 20.0, false));

        showReal("Continuous maximum",
                ternaryReal(
                        x -> 12.0 - (x + 3.0) * (x + 3.0),
                        -20.0, 20.0, true));

        showReal("Continuous absolute value",
                ternaryReal(
                        x -> Math.abs(x - 4.25),
                        -10.0, 10.0, false));

        showReal("Continuous boundary minimum",
                ternaryReal(
                        x -> 2.0 * x + 3.0,
                        -5.0, 5.0, false));

        showInt("Discrete quadratic",
                ternaryInt(
                        TernarySearchUnimodalDemo::quadratic,
                        -30, 30, false));

        showInt("Discrete flat minimum",
                ternaryInt(
                        TernarySearchUnimodalDemo::plateau,
                        -20, 20, false));

        showInt("Discrete maximum",
                ternaryInt(
                        x -> {
                            long d = x + 4L;
                            return 100L - d * d;
                        },
                        -20, 20, true));

        showInt("Discrete boundary minimum",
                ternaryInt(
                        x -> 2L * x + 3L,
                        -5, 5, false));

        showInt("Discrete singleton",
                ternaryInt(
                        TernarySearchUnimodalDemo::quadratic,
                        9, 9, false));

        showInt("Convex leftmost flat minimum",
                leftmostConvexMin(
                        TernarySearchUnimodalDemo::plateau,
                        -20, 20));

        // This function is only WEAKLY unimodal:
        // a high plateau hides a narrow dip at index 9.
        long[] weak = {
                10, 10, 10, 10, 10, 10,
                10, 10, 10, 0, 1, 2
        };

        IntResult incorrect = ternaryInt(
                index -> weak[index], 0, weak.length - 1,
                false);

        System.out.println(
                "Weak counterexample: f(3)=" + weak[3]
                + ", f(8)=" + weak[8]
                + ", ternary arg=" + incorrect.arg()
                + ", ternary value=" + incorrect.value()
                + ", true arg=9, true value=0");
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 TernarySearchUnimodalDemo.java
java TernarySearchUnimodalDemo
~~~

**Exact sample output from the program:**

~~~text
Continuous minimum: x=2.500000, value=1.000000
Continuous maximum: x=-3.000000, value=12.000000
Continuous absolute value: x=4.250000, value=0.000000
Continuous boundary minimum: x=-5.000000, value=-7.000000
Discrete quadratic: arg=7, value=3
Discrete flat minimum: arg=4, value=2
Discrete maximum: arg=-4, value=100
Discrete boundary minimum: arg=-5, value=-7
Discrete singleton: arg=9, value=7
Convex leftmost flat minimum: arg=4, value=2
Weak counterexample: f(3)=10, f(8)=10, ternary arg=4, ternary value=10, true arg=9, true value=0
~~~

The last line is an **intentional failure illustration**: a function that is only weakly unimodal with a high plateau **is not within the contract of `ternaryInt`**. The program runs and shows that ternaryInt's result is suboptimal, not a “success” example of the algorithm.

### Why Does ternaryInt Use long for Index Arithmetic?

If right=Integer.MAX_VALUE and left=Integer.MIN_VALUE, the difference **right−left** does not fit in int.

The code uses:

~~~java
(long) right - left
~~~

to compute the span, and casts after computing the two points within valid range. The final scan loop uses **long x** to avoid overflow when incrementing x past Integer.MAX_VALUE.

### Why Not Take Math.abs(f(x)) or −f(x) for Maximum?

Maximum is not equivalent to minimum of the absolute value. And with long, −Long.MIN_VALUE overflows.

The code performs **reversed comparisons when maximize=true**, preserving the original function values.

### Cost of the Objective Function

In the demo, f is just a few arithmetic operations, but in real problems f can be a simulation costing O(K), so total discrete ternary search cost is:

**O(K·log N)**,

with N=R−L+1, plus scanning at most 4 final points.

In the continuous domain, using T iterations requires O(T) calls to f; with each f taking O(K), total is O(KT).

## 18. Discrete-Domain Implementation Details and Large Integers

For an int domain, the maximum number of indices is about 2³² even though each index is a signed int. Differences must be computed in **long**, as in the code.

If the domain is long from Long.MIN_VALUE to Long.MAX_VALUE, the difference R−L can also exceed long. In that case, one must:

- Use BigInteger for indices/trisection arithmetic, or
- Transform the problem to reduce the domain to an element count that does not overflow, or
- Use a midpoint/third formula with appropriate mathematical checks.

Do not merely change m₁,m₂ types to long and assume every long subtraction is safe.

### Overflow in f

The code returns **long value**. If f itself computes:

~~~java
return (x - 7) * (x - 7);
~~~

with x as int, both operations can execute in int and overflow before returning long.

Better:

~~~java
long d = x - 7L;
return d * d;
~~~

and still must ensure d*d fits in long. For inputs or f values exceeding long, **BigInteger** and `compareTo` can be used, or a safe bound proven.

### No Need to Store All f(i)

Ternary search only evaluates f at chosen indices, without building a full array of values. If f is very expensive and an index might be queried again, results can be memoized, trading memory for distinct queries.

## 19. Multiple Optima Scenarios and Answer Selection Rules

If f(x)=0 for all x in the interval, then:

**Every x is an argmin and argmax**.

For a completely flat convex function, ternary search keeps the middle segment on every equality and eventually returns a point in the middle. That is **still optimal in value** though not the **smallest** index in the interval.

If the problem needs:

- **One optimal point:** ternary search fits strong shape assumptions.
- **Leftmost/rightmost optimal point:** need a method finding the plateau boundary via monotonic derivative/difference structure, e.g., leftmostConvexMin.
- **Count of optimal points:** need to find both boundaries of the solution set if it is contiguous and exact boundary-finding exists.
- **All optimal points:** may have to output O(K) results, cannot beat output size.

### Ties Are Not “Always Discard Outside the Middle”

For equal comparisons, there should be a concrete proof ensuring the retained segment still contains at least one optimum. No equality-handling rule is automatically valid on every non-increasing then non-decreasing sequence.

## 20. When the Function Is Undefined at Some Points

In single-variable optimization, there may be **invalid** x values, such as division by 0 or constraint violations.

If the feasible region is **a single contiguous interval** [L,R] and f is unimodal on that interval, one can search directly in that domain.

But if the feasible region consists of multiple disjoint intervals:

**[a,b] ∪ [c,d]** with b<c,

one cannot call ternary search over [a,d] and evaluate f in invalid regions.

Ways to handle:

- Split into feasible components, optimize each separately, compare results.
- Transform the problem so the function is always defined and preserves unimodality.
- Use constrained optimization methods as appropriate.

### NaN and Infinity

In Java:

- **Double.NaN** has no ordinary ordering; >, < comparisons with NaN all return false.
- **Double.POSITIVE_INFINITY** and NEGATIVE_INFINITY can render the two comparison branches less meaningful unless part of the function contract.
- Additions/subtractions when computing midpoints can also overflow to Infinity.

The demo rejects non-finite interval inputs and non-finite function values at sample points. In practical problems using infinity as a “forbidden value”, design a clear API instead of letting ternary logic branch on NaN.

## 21. Complexity and Function Call Count

### Continuous Domain

After each iteration, the interval has length at most 2/3 of the previous in real arithmetic, so reaching width EPS requires:

**O(log((R−L)/EPS)) iterations**.

Each iteration evaluates f(m₁), f(m₂), i.e., **two calls to f** if uncached, plus one call when returning the final point's value.

If a fixed iteration count T is used, the number of evaluations is **O(T)**.

### Integer Domain

Let N=R−L+1.

When span>3, safe branches reduce remaining positions by a constant factor. Hence **O(log N) iterations** are needed, plus O(1) evaluations in the final segment.

If evaluating f takes O(K), total time is **O(K log N)**.

Auxiliary space is **O(1)** for the iterative version when representing indices and function values with fixed-width types.

### Warning on Iterative Data

Even with millions of elements, do not automatically assume ternary search will be correct. **Low complexity does not replace correctness assumptions**. An O(log N) algorithm that accidentally discards the minimum is not a valid solution.

## 22. Verification with Brute-Force Oracles

For integer domains and functions f with known structure, the easiest oracle is a full scan:

~~~text
BRUTE_MIN(f, L, R):
    best = L
    for i from L+1 to R:
        if f(i) < f(best):
            best = i
    return (best, f(best))
~~~

Similarly, use > for max.

When there are multiple optima, compare the **optimal value** and verify the returned index actually attains that value. Do not require argmin indices to match unless the problem specifies the same tie-break.

### Valuable Test Suite

1. f(x)=(x−c)²+d, with c a random integer in the interval.
2. g(x)=d−(x−c)², to test maximum.
3. V-shaped function f(x)=|x−c|, having a unique minimum.
4. Flat-bottom function: distance(x,[a,b])²+d.
5. Strictly increasing/decreasing functions, extremum at boundary.
6. Interval with only **one** or **two** indices.
7. Domain containing negative numbers.
8. Domain with indices near Integer.MIN_VALUE or Integer.MAX_VALUE, with overflow-safe f calculation.
9. Constant function on the interval: any optimal point is valid, though not guaranteed leftmost.
10. **High-plateau** counterexample: used to confirm documentation makes no false applicability claims.

### Comparison with Convex Binary Search

For discrete convex functions, compare:

- Optimal value from ternaryInt.
- Optimal value from brute force.
- **Leftmost** index from leftmostConvexMin.

This tests both APIs with their slightly different contracts.

## 23. Continuous-Domain Testing

For functions with analytical solutions, returned x can be compared with the known answer:

- f(x)=(x−c)²+d ⇒ argmin=c.
- f(x)=|x−c| ⇒ argmin=c.
- g(x)=d−(x−c)² ⇒ argmax=c.
- f(x)=ax+b with a>0 ⇒ min at L, max at R.
- f(x)=ax+b with a<0 ⇒ min at R, max at L.

Try many random c inside the interval, various widths [L,R], and check **x deviation**.

### Choosing Appropriate Test Thresholds

If printing six decimal places, an x comparison threshold can be 10^−5 for moderate-coordinate tests. But if c or the input domain is huge, such an absolute tolerance may be infeasible due to double limits.

Do not use:

~~~java
actual == expected
~~~

for general floating-point answers. Instead, check **|actual−expected|≤EPS** with EPS chosen per specification and problem conditioning.

### Do Not Over-Infer from Random Tests

Random tests can catch many indexing bugs, **but do not prove** an arbitrary function is always unimodal. That requires mathematical proof or the problem contract.

In particular, random trials on parabolas cannot detect bugs when code is applied to a **high plateau** without a targeted test.

## 24. Common Mistakes

1. **Applying ternary search to multimodal functions**, missing the global extremum.
2. **Confusing weak unimodality with strict unimodality**, allowing a high plateau to hide the solution.
3. **Always keeping [m₁,m₂] when f(m₁)=f(m₂)** without proving a strong enough shape condition.
4. **Thinking f(m₁)>f(m₂) in min means moving R**, when in fact L must move.
5. **Forgetting to flip comparison direction for max**, optimizing the wrong way.
6. **Taking −f(x) on long to convert max to min**, risking overflow on Long.MIN_VALUE.
7. **Checking only m₁,m₂ without scanning endpoints in integer domain**, missing boundary solutions.
8. **Stopping integer domain by EPS**, failing to guarantee exact index return.
9. **Using while(left<right) with m₁=m₂ or m₁=left**, causing non-advancing loop.
10. **Computing right−left in int** when endpoints are near signed int extremes, causing overflow.
11. **Letting both m₁,m₂ become equal due to double rounding** yet still updating, risking infinite loop.
12. **Using Double.NaN in comparisons** unchecked, breaking relational branches.
13. **Evaluating f with long overflow**, causing comparisons on corrupted values.
14. **Forgetting f can cost O(K)**, misreporting total time as O(log N) when K is large.
15. **Assuming ternaryInt always returns the leftmost argmin on plateaus**, without guarantee.
16. **Applying binary slope search to a weak sequence with a high plateau**, failing even without ternary search.
17. **Failing to prove f(mid) and f(mid+1) have monotonic relation**, picking the wrong branch.
18. **Forgetting the L=R case**, accessing out-of-bounds indices.
19. **Using midpoint (L+R)/2 on int** without overflow protection.
20. **Setting EPS smaller than double resolution around the domain**, creating an unachievable stopping criterion.
21. **Confusing error in x with error in f(x)** without variation bounds on f.
22. **Assuming continuous functions are automatically unimodal**, when multiple extrema may exist.
23. **Assuming any “first decreases then increases” shape allows arbitrary equality handling**, ignoring strictness.
24. **Optimizing over an interval containing invalid points**, leading to NaN or Infinity.
25. **Setting m₁=L+(R−L)/2 and m₂ equal to m₁**, losing two distinct ternary probes.
26. **Failing to maintain the solution-enclosing interval**, invalidating the invariant proof.
27. **Assuming ternary search is always better than binary search**, even when convexity and monotonic differences hold.
28. **Validating only with parabola examples without testing boundary extrema**, missing off-by-one bugs.
29. **Expecting an exact mathematical extremum in double**, ignoring floating-point rounding.
30. **Failing to distinguish local optimum from global optimum**, trusting an arbitrary extremum as the answer.
31. **Failing to cap expensive function calls**, risking timeouts despite O(log N) iterations.
32. **Failing to specify the assumed domain is all of [L,R]**, as a function may be unimodal on a narrow subinterval but not on a wider domain.
33. **Ignoring equality in comparisons** or handling the equality branch arbitrarily, losing solutions on plateaus.
34. **Keeping f(m₁) yet wrongly comparing against f(R) instead of f(m₂)**, violating the proof formula.
35. **Evaluating an impure (stateful/random) function at different points**, where comparisons do not reflect a static function.
36. **Failing to validate finite input constants**, letting m₁,m₂ become NaN/Infinity.
37. **Confusing 1D optimization ternary search with searching in a ternary search tree**, two unrelated concepts.
38. **Failing to handle requirements to output all extremum positions**, when the algorithm returns only one point.

## 25. Self-Study Questions and Exercises

**Q1.** What assumptions does ternary search for min require?  
**Answer:** The function must have a decreasing-then-increasing structure strong enough to discard part of the interval from two comparisons; for equality, it must guarantee the retained segment still holds an argmin, such as strict unimodality or convexity.

**Q2.** Formulas for m₁,m₂ on [L,R]?  
**Answer:** m₁=L+(R−L)/3, m₂=R−(R−L)/3.

**Q3.** If f(m₁)>f(m₂) in min, which side is kept?  
**Answer:** Keep [m₁,R] in the real domain; in the integer domain, [m₁+1,R] can be kept under suitable assumptions.

**Q4.** If f(m₁)<f(m₂) in max?  
**Answer:** Keep [m₁,R].

**Q5.** Can every “non-increasing then non-decreasing” function handle equality by keeping the middle segment?  
**Answer:** No; a high plateau can lie before a narrow minimum.

**Q6.** Why is the sequence [10,10,10,10,10,10,10,10,10,0,1,2] a counterexample?  
**Answer:** m₁=3,m₂=8 both have value 10 while min is at i=9, which gets discarded if [3,8] is kept.

**Q7.** What is argmin of f(x)=(x−7)²+3 over integers?  
**Answer:** x=7, value 3.

**Q8.** What is argmax of g(x)=100−(x+4)²?  
**Answer:** x=−4, value 100.

**Q9.** If only four integer indices remain, what is the safest approach?  
**Answer:** Scan all four indices and pick the optimal value.

**Q10.** If f is constant on the whole interval, are all points optimal?  
**Answer:** Yes; any point is optimal, though not automatically the leftmost.

**Q11.** Discrete convexity condition via differences?  
**Answer:** Δf(i)=f(i+1)−f(i) is a non-decreasing sequence.

**Q12.** If f is discrete convex and f(mid)≤f(mid+1), where is the leftmost argmin?  
**Answer:** Not after mid; [L,mid] can be kept.

**Q13.** In the real domain, how many iterations to reach width≤EPS?  
**Answer:** O(log((R−L)/EPS)) under the real-arithmetic model and valid shrinking branches.

**Q14.** When f takes O(K) to evaluate, what is the cost of integer ternary search?  
**Answer:** O(K log N) with N indices in the interval.

**Q15.** Why use long to compute (intRight−intLeft)?  
**Answer:** The difference of two valid ints can exceed int limits.

**Q16.** Is sin(x) over multiple periods suitable?  
**Answer:** No, because it has multiple extrema, not unimodal across the whole interval.

**Q17.** Why does choosing EPS in x not guarantee small error in f?  
**Answer:** A variation bound on f, such as Lipschitz, is additionally required to infer value error.

**Q18.** If a function has a minimum plateau, does ternary search guarantee the leftmost point?  
**Answer:** No. For discrete convex functions, binary slope search can be used to find the leftmost.

**Q19.** What if DoubleUnaryOperator returns NaN at a probe point?  
**Answer:** Handle according to API contract; the demo code throws an error instead of continuing meaningless comparisons.

**Q20.** When should an O(n) scan be used instead of ternary search?  
**Answer:** When assumptions are insufficient to safely discard intervals, such as a weakly unimodal sequence with a high plateau hiding a minimum.

## 26. Problem-Solving Checklist and Conclusion

Before using ternary search:

1. **Identify the domain clearly:** real or integer, closed interval or discrete set.
2. **Identify the extremum:** min or max; returning any argopt or needing leftmost/rightmost.
3. **Prove the shape of f:** strict, convex/concave, or another condition ensuring cut branches are valid.
4. **Check equality:** if f(m₁)=f(m₂), prove a solution remains in [m₁,m₂]. Do not rely on the word “unimodal” and overlook plateaus.
5. **Maintain the solution-enclosing interval:** m₁,m₂ lie strictly inside and the interval must shrink after every turn.
6. **Integer domain:** use overflow-safe index arithmetic, stop when few points remain, and scan all of them.
7. **Real domain:** pick reasonable EPS/iteration count, guard against NaN/Infinity, and detect rounding-induced stall.
8. **If f is discrete convex**, consider binary search via f(mid)≤f(mid+1) to find the leftmost.
9. **If f has multiple extrema or disjoint feasible domains**, do not apply ternary search blindly.
10. **Control f evaluation cost**, especially when each probe is a large subproblem.
11. **Test with brute force** on small integer domains and analytical solutions on formula-based real functions.
12. **Test the high-plateau counterexample**, not just parabolas and typical smooth functions.
13. **Return exactly what is asked**: optimal value, optimal position, allowed tolerance, and tie-breaking.
14. **Document assumptions** in comments or solutions: O(log N) is meaningful only when the algorithm is proven to retain the solution.

**Conclusion:** Ternary search is a fast interval-narrowing technique for single-variable functions with structured extrema. It is simple, intuitive, and effective when **the function's shape is sufficiently strong**. Its most important limitation is that **two equal values cannot be used to discard segments on arbitrary weakly unimodal functions**; proving contraction conditions and handling plateaus matter more than the three-way split itself.
