# Floating-Point Precision and Problem-Driven Comparisons

Real numbers in mathematics form an infinite domain, whereas Java's `double` can represent only **a finite set of binary values**. Consequently, `double` arithmetic can diverge from exact algebra: `0.1 + 0.2 == 0.3` evaluates to `false`, many distinct large integers round to the same `double`, subtracting two nearly equal numbers causes catastrophic cancellation, and "close within tolerance ε" is **not** necessarily transitive. Picking the wrong comparison breaks binary search, sorting, computational geometry, simulations, and algorithm testing.

This lesson, **"Floating-Point Precision and Problem-Driven Comparisons"**, belongs to **Implementation and Testing** in Computer Science Algorithms. It guides you to classify comparison requirements before coding: **exact discrete values**, **exact decimal data**, **approximate values within a unit-aware tolerance**, **a total order for sorting**, or **the exact sign of an algebraic expression**. It explains IEEE 754 binary64, ULP, rounding error, cancellation, absolute/relative tolerance, NaN/Infinity/negative zero, exact rational comparison via `BigInteger`, exact geometric orientation on `long` coordinates, and Neumaier compensated summation.

At the end is a **standalone Java 17+ program** with verified stdout. The test suite checks the orientation sign of 15,625 grid point triples and 4,000 extreme point triples against a `BigDecimal` oracle; compares 5,184 small fraction pairs and 3,202 extreme fraction pairs against an independent oracle; verifies symmetry of approximate equality across 20,000 `double` pairs, along with NaN, Infinity, `-0.0`, ULP, comparator transitivity, summation loss, and invalid-input rejection.

## 1. What Does "Correct" Mean for the Problem?

Before choosing `==`, `Double.compare`, an ε-tolerance check, or exact arithmetic, answer **what kind of correctness the problem requires**:

| Scenario | Subject | Typically Appropriate Standard |
| --- | --- | --- |
| Comparing two integer `long` IDs | Discrete, exact | `==` or `Long.compare` |
| Ordering two rationals a/b, c/d with integer a,b,c,d | Exact rational | `BigInteger` cross-multiplication with denominator-sign normalization |
| Orientation of three points with integer coordinates | Exact determinant sign | Cross product in sufficiently wide integers |
| Comparing two approximate simulation outputs | Measured/approximate quantities | Appropriate absolute, relative, or analytical bound |
| Sorting `double`s for binary search or `TreeMap` | Consistent, transitive order | `Double.compare`, with explicit NaN/`-0.0` policy |
| Currency entered from decimal digits | Decimal with rounding rules | `BigDecimal(String)` or smallest integer unit |
| Testing numerical solutions | Approximating a reference result | Choose tolerance by units, conditioning, and stability |

"Use EPS for every comparison" is a widespread mistake. In many problems, results must be exact; in others, `==` is overly strict because of rounding error.

## 2. What Does Java's IEEE 754 binary64 Store?

Java `double` uses **IEEE 754 binary64**: 1 sign bit, 11 exponent bits, and 52 stored fraction bits; for normal numbers, an implicit leading 1 bit gives **53 binary bits of significand precision**.

~~~text
double finite normal:
  (-1)^sign × (1.fraction_52_bits) × 2^exponent

Typically about 15–17 significant decimal digits.
~~~

Not every finite decimal fraction has a finite binary representation. For example, `0.5` is exact because it equals 1/2, whereas `0.1` has an infinite repeating binary expansion and must be rounded.

`float` uses binary32 with fewer precision bits; `double` offers wider range and precision but **is not an infinite-precision real number**. Casting from `float` to `double` cannot recover precision already lost during input or `float` arithmetic.

## 3. The `0.1 + 0.2` Example and "Printing Looks Right"

Running in Java:

~~~java
System.out.println(0.1 + 0.2 == 0.3);
System.out.println(0.1 + 0.2);
~~~

Outputs:

~~~text
false
0.30000000000000004
~~~

The approximate representations of 0.1, 0.2, and 0.3 are rounded independently; after addition and rounding, the resulting bit pattern differs from the literal `0.3`.

Sometimes Java prints a compact string that **hides the error**: `Double.toString` picks the shortest decimal representation that parses back to the exact same `double`. Thus never use displayed digits as proof that two values are mathematically equal.

The fix is not Java itself, but **your data model and comparison criterion**. If a quantity is an exact decimal value, use `BigDecimal` or integer smallest units; if it is an approximate measurement or numerical computation, choose a justified tolerance.

## 4. Unit Error and Exact Integer Bounds

In binary64, **every integer with magnitude at most 2^53 is represented exactly**. Beyond this boundary, not all consecutive integers remain distinct `double` values.

~~~text
2^53 = 9007199254740992

long a = 9007199254740993
long b = 9007199254740992

Long.compare(a,b)    = 1
Double.compare((double)a,(double)b) = 0
~~~

In that region, the spacing between adjacent `double`s can already be 2 rather than 1. Never cast nanosecond timestamps, integer IDs, minor currency units, record counts, or exact indices to `double` just to compare them.

An integer above 2^53 can still be exact if it aligns with binary64 spacing; the crucial fact is that **not every consecutive integer** is representable. Do not falsely claim that every integer above 2^53 is inaccurate.

## 5. Rounding Model and Machine Epsilon

For basic operations on normal numbers without overflow or significant underflow, numerical analysis often models:

~~~text
fl(a op b) = (a op b) × (1 + delta),
|delta| <= u.

With binary64 round-to-nearest:
  u is about 2^-53.
~~~

Here `fl` denotes the rounded result and `u` is unit roundoff. This is a local error model **under proper assumptions**, not a theorem covering NaN, Infinity, division by zero, or total precision loss very close to 0.

Java's `Math.ulp(1.0)` returns **2^-52**, the distance to the next larger `double` around 1.0. Distinguish `ulp(1.0)` from **unit roundoff u=2^-53**; they are not the same quantity.

## 6. ULP and Spacing Between `double`s Scales with Magnitude

**ULP (unit in the last place)** represents the spacing around a value. Java provides:

~~~java
Math.ulp(1.0);
Math.nextUp(1.0);
Math.nextDown(1.0);
~~~

Near 1, the step upward is roughly 2^-52. At large magnitudes, ULP grows proportionally; near zero lie **subnormals** with tiny steps (smallest positive `double` is 2^-1074).

Because ULP varies, a fixed absolute threshold like `1e-9` can be **far too loose** for tiny results and **impossibly tight** for very large results. Conversely, allowing only a few ULPs can wrongly reject results whose accumulated algorithmic error across many steps is acceptable to the application.

ULP is an analysis tool, not a universal answer to every approximation question. Derive tolerances from the **problem's error requirements**, rather than picking "4 ULP" or "EPS 1e-9" by habit.

## 7. Absolute and Relative Error

Two standard metrics:

~~~text
Absolute error:
    |computed - reference|.

Relative error:
    |computed - reference| / |reference|,
    when reference is nonzero.
~~~

For example, if coordinates in meters have physical error 0.001 m, an absolute threshold in meters is appropriate. If a result is around 10^12, an absolute error of 1 is tiny relatively, yet huge if the problem tracks exact currency units.

**Relative error is unstable near 0** because the denominator is tiny or zero. Hence many applications combine absolute and relative tolerances.

Never divide to form a ratio assuming zero, NaN, or Infinity are harmless. Every quantity needs a domain policy.

## 8. A Clear Approximate-Equality Contract

The Java program uses:

~~~text
close(a,b; absTol,relTol) holds if:

a == b
or
|a-b| <= max(
    absTol,
    relTol * max(|a|, |b|)
).

NaN or differing infinities
are handled separately beforehand.
~~~

`absTol` carries the same **physical units** as a,b. `relTol` is dimensionless and scales with the larger magnitude. Using `max(...)` works cleanly for many approximate comparisons; some APIs use `absTol + relTol*scale`, which is a **different contract** and must align with problem specs and tests.

Near zero: `a=0`, `b=0.75e-9`, `absTol=1e-9`, `relTol=0` gives `close=true`. Near 10^12, choosing `relTol=1e-12` allows roughly 1 unit of slack, whereas `absTol=1e-9` alone would be too strict.

Tolerance ε must **reflect the quantity's meaning**, operation count, and acceptable deviation. There is no universal EPS valid for every program.

## 9. Why `close` Handles NaN/Infinity First

In IEEE 754:

- `Double.NaN == Double.NaN` is `false`.
- `Double.POSITIVE_INFINITY == Double.POSITIVE_INFINITY` is `true`.
- Infinity and a finite number have no finite difference.
- `Double.POSITIVE_INFINITY - Double.POSITIVE_INFINITY` produces NaN, unsuitable for direct distance comparison.
- `+0.0 == -0.0` is `true` under primitive `==`.

Our `close` implementation **returns false if either side is NaN**, **returns true if `a == b`** (including matching-sign infinities), and evaluates tolerance only when both values are distinct and finite. This is a **specific API convention**; problems forbidding infinities should reject non-finite inputs upfront.

Rejecting negative/NaN/infinite `absTol` and `relTol` outside `[0,1)` prevents meaningless tolerances. Never evaluate `a==b` before validating tolerance parameters and accidentally accept invalid tolerances.

## 10. Overflow When Subtracting Two `double`s

When `a=-Double.MAX_VALUE` and `b=Double.MAX_VALUE`, their mathematical difference exceeds the finite `double` range, so in Java:

~~~text
Math.abs(a-b) = Infinity.
~~~

This is not automatically a bug in `close`: for `relTol<1`, two huge values of opposite signs are genuinely far apart. In code, `max(absTol,relTol*scale)` is finite, so `Infinity <= limit` evaluates to `false`, matching the contract.

However, if an application needs the **exact arithmetic difference** rather than an approximate-equality predicate, use wider precision or overflow-safe reformulation. Never compute differences mechanically on extreme inputs.

## 11. Approximate Equality Is Not Transitive

With absolute EPS = 1e-9:

~~~text
a = 0.
b = 0.75e-9.
c = 1.50e-9.

close(a,b)=true.
close(b,c)=true.
close(a,c)=false.
~~~

Therefore "within ≤EPS" is **not an equivalence relation**: it lacks transitivity. It works for judging numerical deviation, yet **must never serve as equality in Sets/Maps or sorting comparators**.

Shrinking EPS cannot fix this: for any EPS>0, three numbers spaced just right reproduce the counterexample.

If grouping by proximity is required, **define an explicit clustering or bucketing algorithm** with clear semantics rather than assuming `close` is transitive.

## 12. Why an EPS Comparator Breaks Sorting

A common but broken comparator:

~~~java
// WRONG example for sorting.
int compare(double a,double b) {
    if (Math.abs(a-b) <= EPS) return 0;
    return a < b ? -1 : 1;
}
~~~

It treats a and b as "equal" without guaranteeing consistent ordering with respect to c. Java's `Comparator` must satisfy a **strict weak ordering**: antisymmetry, transitivity, and transitivity of equivalence.

Violating this contract can cause `Arrays.sort`/`Collections.sort` to misorder elements or throw on detecting a contract violation. `TreeMap`/`TreeSet` use comparator equality to deduplicate keys and can silently drop valid keys.

**Solution:** to sort `double`s, use `Double.compare(a,b)` or `Comparator.comparingDouble(...)` with an agreed NaN/Infinity policy. Apply approximate-equality predicates **at evaluation time**, never in place of a total order.

## 13. `Double.compare` vs. the `==` Operator

`Double.compare` defines a total order over Java `double` values where **`-0.0` is less than `+0.0`** and **`NaN` orders above `+Infinity`**. All `NaN` values compare equal under `Double.compare`.

~~~text
-0.0 == +0.0                  -> true.
Double.compare(-0.0,+0.0)    -> -1.

Double.NaN == Double.NaN     -> false.
Double.compare(NaN,NaN)      -> 0.
~~~

This is intentional: total ordering for sorting and map keys differs from primitive `==`. If an application wants **both zeros treated as the same key**, normalize `-0.0` to `+0.0` before keying or build a consistent comparator.

`Double.doubleToLongBits` canonicalizes NaN bit patterns, whereas `Double.doubleToRawLongBits` preserves NaN payloads. Use bit-level equality only when the problem explicitly inspects **bit patterns**, not approximate real values.

## 14. Exact Comparisons with Decimal Values

For currency or decimal numbers parsed from text, use:

~~~java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal sum = a.add(b);
System.out.println(sum.toPlainString());
~~~

Stdout:

~~~text
0.3
~~~

**Avoid `new BigDecimal(0.1)`** when you mean the user-typed decimal 0.1: the `double` constructor converts the **already-approximated binary value**, producing a long decimal tail. `BigDecimal.valueOf(0.1)` uses the `double`'s canonical string representation; convenient if input is already a `double`, though it **cannot restore precision lost earlier**.

`BigDecimal.equals` distinguishes scale (e.g., `1.0` and `1.00` are not equal), while `compareTo` compares numeric value. When comparing numeric equality, consider `compareTo()==0` alongside domain-defined scale rules.

## 15. `BigDecimal` Division and Rounding Rules

Using decimal does not make every division terminate: 1/3 has infinitely many decimal digits. Thus:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal q = one.divide(
    three, 10, RoundingMode.HALF_EVEN);
~~~

This step **deliberately rounds to 10 decimal places**. In financial calculations, the rounding mode (`HALF_EVEN`, `HALF_UP`, floor, ceiling...) and rounding point must come from business or problem specifications.

Calling `one.divide(three)` without precision or rounding throws `ArithmeticException` on non-terminating expansions. Never catch it and silently return 0 or truncate arbitrarily.

## 16. Exact Comparison of Rational Fractions

Given two fractions a/b and c/d with b,d nonzero, compare them accurately. Using `double`:

~~~text
(double)a/b vs (double)c/d
~~~

can fail to distinguish very close fractions, losing mathematical ordering. In particular, `a` and `c` may be large `long`s no longer represented exactly when cast.

The integer-arithmetic solution is **cross-multiplication**:

~~~text
After normalizing denominators to be positive:
a/b < c/d  if and only if  a*d < c*b.
~~~

Do not multiply directly in `long` when |a|,|b|,|c|,|d| are large because `a*d` can overflow. The code converts to `BigInteger` **before multiplying**, normalizes negative denominators via `negate` on `BigInteger`, and then compares `a*d` with `c*b`.

This method is exact for every valid `long`, including `Long.MIN_VALUE`, with no tolerance. Zero denominators are rejected instead of assigning arbitrary infinite meanings to an invalid fraction.

## 17. Proof of Cross-Multiplication and Handling Negative Denominators

If b>0 and d>0, multiplying both sides of `a/b < c/d` by the positive product b*d **preserves the inequality sign**, yielding a*d<c*b.

If a denominator is negative, replace `a/b` with `(-a)/(-b)` first. However, `-Long.MIN_VALUE` overflows in `long`; therefore the code constructs `BigInteger.valueOf` first and then negates, preserving signs accurately.

Example:

~~~text
1/3 and 2/6:
1*6 = 6.
2*3 = 6.
Compare result = 0, exact.

-1/-3 and 1/3:
both equal 1/3, compare = 0.
~~~

Reducing fractions by gcd before comparing is unnecessary, although reduction can shrink `BigInteger` sizes in some workloads. Correctness depends on sign normalization and overflow-free multiplication.

## 18. Geometry: Orientation of Three Integer Points

For A(ax,ay), B(bx,by), C(cx,cy), the sign of the cross product is:

~~~text
cross = (bx-ax)*(cy-ay)
      - (by-ay)*(cx-ax).

cross > 0: A->B->C counterclockwise.
cross < 0: clockwise.
cross = 0: collinear.
~~~

This is the foundational predicate for convex hulls, segment intersection, point-on-line classification, and many geometric algorithms. With `long` integer coordinates, the subtraction `bx-ax` **can overflow before multiplication**, and the product of two differences can require more than 64 bits.

**It is insufficient** to cast products to `double` after subtracting in `long`; overflow has already occurred. The Java implementation converts each coordinate to `BigInteger` **before subtracting**, forms vectors via `subtract`, computes the cross product with `multiply`/`subtract`, and returns exact `signum`.

Because the problem asks for **the sign of the determinant**, an approximate decimal value is not needed; exact arithmetic prevents a relatively tiny nonzero determinant from rounding to 0.

## 19. Geometry Example at `long` Limits

Choose:

~~~text
A = (Long.MIN_VALUE, Long.MIN_VALUE).
B = (Long.MAX_VALUE, Long.MIN_VALUE).
C = (Long.MIN_VALUE, Long.MAX_VALUE).
~~~

Vector AB runs horizontally along a huge positive x-direction; AC runs vertically along a huge positive y-direction. The true cross product must be positive:

~~~text
orientation(A,B,C)=+1.
~~~

The difference `Long.MAX_VALUE - Long.MIN_VALUE` **does not fit in `long`**. The product magnitude exceeds `long` limits by far. Using `BigInteger` preserves exactness and returns +1 as shown in stdout.

If input coordinates are already `double`s from measurements or prior floating-point steps, you cannot arbitrarily cast them to `long` and claim geometric exactness is restored. When inputs are already approximate, **robust geometric predicates** suited to that input model are needed, such as adaptive precision or exact arithmetic over the binary input values.

## 20. Accumulation Error and Non-Associativity

Real addition is associative, whereas `double` addition after rounding **does not guarantee associativity**:

~~~text
(1e16 + 1) - 1e16
  in double can become 0.

1e16 + (1 - 1e16)
  can also lose small digits depending on order.
~~~

Classic example:

~~~text
terms = [1e16, 1, -1e16].

Mathematical sum = 1.
Sequential double sum = 0.
~~~

When adding `1e16 + 1`, the value 1 is too small relative to the ULP spacing at `1e16` and gets **absorbed**. Subtracting `1e16` afterward cannot recover the lost rounding error.

Thus a `double` sum can depend on **data ordering**. This affects parallelization, stream reductions, snapshot tests, and algorithms summing millions of values across wide scales.

## 21. Catastrophic Cancellation

Subtracting two nearly equal values yields a small true difference. Small pre-existing absolute errors in each operand can become a **huge relative error** in the difference.

~~~text
a ≈ b,
a-b is a very small number.

Errors prior to subtraction:
 a = a_true + err_a.
 b = b_true + err_b.

Computed difference contains:
 (a_true-b_true)+(err_a-err_b).
~~~

When a_true≈b_true, the `err_a-err_b` term can match or exceed the true difference. No final EPS check can fully cure this: a **numerically stable formula** is needed from the start.

Techniques include algebraic reformulation to avoid subtracting nearby values, `log1p`/`expm1` for specific formulas, compensated summation, higher precision, or exact arithmetic when inputs are discrete.

## 22. Neumaier Compensated Summation to Reduce Information Loss

The Java implementation uses a form of **Neumaier compensated summation**: maintaining `sum` plus a `correction` term capturing recoverable low-order rounding error.

~~~text
sum=0, correction=0.
for each x:
    t=sum+x.
    if abs(sum)>=abs(x):
        correction += (sum-t)+x.
    else:
        correction += (x-t)+sum.
    sum=t.
answer=sum+correction.
~~~

On `[1e16,1,-1e16]`, naive addition yields 0 while Neumaier gives **1**. Across 10,000 repetitions of the triple (30,000 terms), the test confirms naive addition yields 0 while compensated summation yields **10,000**.

Neumaier **reduces error**; it does not turn `double` into exact arithmetic under all conditions. The code rejects NaN/Infinity inputs and throws `ArithmeticException` if an intermediate sum or correction overflows finite bounds. A problem whose mathematical sum is finite yet overflows intermediate `double`s may still require **a different summation strategy**.

## 23. When to Use Direct Floating-Point Equality?

`==` is not always wrong. If a problem asks whether two variables hold the exact same **stored `double` value**, `a==b` has well-defined semantics (except NaN per standard). When data originates from the same computational path and identical representation, exact equality can be the right contract.

For example, checking a sentinel like `Double.POSITIVE_INFINITY` can use `==`, or distinguishing NaN uses `Double.isNaN`. If the problem asks about **bit patterns**, use the appropriate bit-level API.

However, for two **different computational paths** producing the same mathematical quantity, `==` may fail due to differing rounding steps. In that case, use error bounds, numerical analysis, or domain-appropriate exact arithmetic.

## 24. Choosing Tolerance from Specific Requirements

Guidelines:

1. **Units:** if coordinates are in meters and deviation must stay under 1 mm, absolute tolerance can be centered around 0.001 m, provided the error budget allows it.
2. **Scale:** when comparing accumulated values around 10^12, relative tolerance is usually more suitable than a tiny absolute tolerance.
3. **Near zero:** include an absolute floor to avoid meaningless ratios when reference≈0.
4. **Algorithm:** step count, cancellation, and problem conditioning can amplify errors; EPS must cover expected error rather than being arbitrary.
5. **Safety:** in exact geometry, integer rationals, or sorting orders, tolerances can break required exact invariants; choose another representation or algorithm instead.
6. **Valid domain:** specify NaN/Infinity/`-0.0`, input overflow, and underflow behavior upfront.

If a problem states "accept absolute error ≤10^-6 **or** relative error ≤10^-6," verify how "or" applies: the demo's `max` rule matches one interpretation, whereas `abs + rel` defines another criterion. **Follow the problem's exact contract**, without guessing.

## 25. Rounding, Scaling, and Numerically Stable Formulas

Sometimes two mathematically equivalent algorithms differ in numerical stability. For example, solving a quadratic equation with large `b` can cause cancellation in `-b ± sqrt(discriminant)`. Selecting the non-canceling sign first and obtaining the second root via the product of roots reduces error under valid conditions.

When averaging two huge numbers, `(a+b)/2` can overflow despite a finite mean; `a/2+b/2` avoids overflow with a different rounding profile, while `a+(b-a)/2` can overflow in the difference when `a` and `b` have opposite signs. No single transformation is optimal across every domain.

For multi-term sums, use pairwise or compensated summation; for exact decimals, use `BigDecimal` with an explicit rounding policy; for integer problems, stay in integer arithmetic and switch to `BigInteger` when intermediate degrees grow large.

**The goal is reducing error during computation**, not merely slapping an EPS onto the final `if`.

## 26. Binary Search and Monotonicity Conditions

Binary search requires a **monotone predicate** in the parameter. Using EPS comparisons in a way that distorts inequalities can break the true/false boundary relative to the desired solution.

For example, when finding the smallest integer satisfying `f(x) >= T`, compare according to the specification: if `f(x)` is an exact integer, avoid converting to `double`. If `f(x)` is an approximate numerical output, know its error bound so you do not misclassify near the boundary.

When binary searching on `double` for a real root, stop after a fixed iteration count or by criteria on **interval width and function error**, ensuring endpoints do not stall when `mid` rounds to an endpoint. `Math.nextUp`/`nextDown` help detect when no `double` remains strictly between endpoints.

Do not use `while (left != right)` blindly in floating-point binary search because rounding can prevent the loop from advancing.

## 27. Why Are Geometry Problems Most Prone to Bugs?

In convex hull, three nearly collinear points have a true cross product tiny relative to coordinate scale. Computing the cross product in `double` with a fixed EPS can let rounding flip the sign, causing:

- Mistakenly dropping a hull vertex.
- Inverting segment orientation, producing an invalid polygon.
- Treating intersecting segments as disjoint or vice versa.
- Inconsistent angular sorting comparators.

If coordinates are **integers** within range, `BigInteger` orientation is reliable and exact; if coordinates are **floating-point** measurements, you may need adaptive-precision predicates, verified error intervals, or geometric rules with unit-derived tolerances.

Never replace every `cross==0` with `abs(cross)<EPS` without evaluating scale and global algorithmic consistency.

## 28. Designing Arithmetic Testing Oracles

Floating-point comparison tests need not just "nice" examples, but extreme boundaries and **independent oracles**.

The Java program pairs two distinct implementations:

- `orientation` uses `BigInteger` and returns the sign of the difference of two products.
- `independentOrientation` uses `BigDecimal` with **exact** conversion of `long` coordinates, builds vectors, and compares products via `compareTo`.
- `compareFractions` uses `BigInteger` cross-multiplication.
- `independentFraction` uses `BigDecimal` cross-multiplication with normalized denominators, without dividing into `double`.
- `close` is checked for symmetry and edge-case contracts, **not** forced to satisfy transitivity since transitivity is false.

The purpose of an oracle is **independent arithmetic representation** to maximize bug detection. Both `BigDecimal` and `BigInteger` perform exact arithmetic on `long` inputs while using different classes and operations.

## 29. Testing 15,625 Grid Point Triples

Each coordinate is chosen from `{-2,-1,0,1,2}` in both x and y. There are **25 grid points**; a triple A,B,C has:

~~~text
25 × 25 × 25 = 15625 triples.
~~~

Coincident and collinear points are included. Each triple's `BigInteger` orientation is compared against the `BigDecimal` oracle. This catches bugs such as:

- Wrong sign of the cross product.
- Swapped order of A, B, C.
- Forgetting to subtract the origin point.
- Wrong handling of collinear/coincident points.
- Comparisons returning values other than −1/0/+1 when cross has a sign.

Beyond the small grid, the suite tests **4,000 extreme coordinate triples** alternating values from `Long.MIN/MAX`, `±(2^53+1)`, 0, ±1, and full-range random `long`s against the same oracle. Both groups **PASS**.

## 30. Testing 5,184 Small Fractions and 3,202 Extreme Cases

The exhaustive test chooses `a` and `c` in `[-4,4]`, and `b` and `d` in `[-4,4]` excluding 0. Candidate fractions:

~~~text
9 numerator choices × 8 denominator choices = 72.
72 × 72 = 5184 comparison pairs.
~~~

Every pair is evaluated in `BigInteger` and checked against `BigDecimal` cross-multiplication. Tests cover negative denominators, negative fractions, equivalent fractions with distinct representations, and many zero numerators.

Another 4,000 draws from extreme `long` values filter out zero denominators, executing **3,202** valid cases. This count is **observed under seed 5382026**, not a probabilistic estimate.

The exact comparison of `1/3` vs. `2/6` is **0**. Never convert fractions to `double` to decide order when mathematical exactness is required.

## 31. Testing Tolerance and Comparators

The lesson's `close` function is designed to be **symmetric**: it scales by `max(|a|,|b|)` rather than only `b`. The test generates **20,000 random `double` bit-pattern pairs**, including possible NaN/Infinity/subnormal patterns, and checks:

~~~text
close(a,b,absTol,relTol)
  == close(b,a,absTol,relTol).
~~~

Dedicated tests confirm `close` is **not transitive**, `-0.0` and `+0.0` are close, matching infinities satisfy the contract, and NaN is not close to anything.

For the sorting comparator, tests construct an array containing NaN, ±Infinity, ±0, negative/positive values, and huge finite values; check transitivity of `Double.compare` across all triples, sort, and verify nondecreasing order. This checks **ordering properties**, distinct from floating-point rounding error.

Tests also verify `Math.ulp(1.0)==2^-52` and `Math.nextUp(1.0)>1.0`.

## 32. Testing Summation Loss and Invalid Inputs

The program builds 30,000 numbers by repeating 10,000 times the triple:

~~~text
[1e16, 1, -1e16].
~~~

The exact sum is 10,000. Sequential `double` addition produces **0**, while Neumaier produces **10,000** in the run. This example is crafted specifically to expose absorption/cancellation, not to claim Neumaier computes every sequence exactly.

The test suite also requires rejecting these invalid inputs:

- Negative or NaN absolute tolerance.
- Relative tolerance equal to 1 or Infinity.
- Zero fraction denominator.
- Null summation array or array containing NaN.
- Sum of two `Double.MAX_VALUE`s causing overflow.

These checks are part of the **API contract**, not optional corner cases. Changing policy on Infinity/NaN requires updating the corresponding tests.

## 33. Complete Java 17+ Program

Save the full code as **FloatingComparisonLesson.java**. It uses only the Java standard library, reading no external files and requiring no external dependencies. Components:

1. `close(a,b,absTol,relTol)`: symmetric approximate equality validating tolerances, NaN/Infinity, and signed zero.
2. `compareFractions(a,b,c,d)`: exact for `long` fractions via `BigInteger` cross-multiplication and denominator normalization.
3. `orientation(A,B,C)`: `BigInteger` determinant for `long` coordinates, returning sign −1/0/+1.
4. `neumaierSum(values)`: compensated summation on finite `double`s, throwing on overflow.
5. Two `BigDecimal` oracles, plus exhaustive/random and invalid-input tests.
6. `main`: clear counterexamples, calls `verify`, prints observed stdout.

~~~java
import java.math.*;
import java.util.*;

public final class FloatingComparisonLesson {
    private FloatingComparisonLesson() {}

    public static boolean close(double a, double b,
                                double absTol, double relTol) {
        if (!Double.isFinite(absTol) || absTol < 0
                || !Double.isFinite(relTol)
                || relTol < 0 || relTol >= 1) {
            throw new IllegalArgumentException("invalid tolerance");
        }
        if (Double.isNaN(a) || Double.isNaN(b)) return false;
        if (a == b) return true;
        if (!Double.isFinite(a) || !Double.isFinite(b)) return false;
        double scale = Math.max(Math.abs(a), Math.abs(b));
        double limit = Math.max(absTol, relTol * scale);
        return Math.abs(a - b) <= limit;
    }

    public static int compareFractions(long a, long b,
                                       long c, long d) {
        if (b == 0 || d == 0) {
            throw new IllegalArgumentException("zero denominator");
        }
        BigInteger an = BigInteger.valueOf(a);
        BigInteger bn = BigInteger.valueOf(b);
        BigInteger cn = BigInteger.valueOf(c);
        BigInteger dn = BigInteger.valueOf(d);
        if (bn.signum() < 0) {
            an = an.negate();
            bn = bn.negate();
        }
        if (dn.signum() < 0) {
            cn = cn.negate();
            dn = dn.negate();
        }
        return an.multiply(dn).compareTo(cn.multiply(bn));
    }

    public static int orientation(long ax, long ay,
                                  long bx, long by,
                                  long cx, long cy) {
        BigInteger abx = BigInteger.valueOf(bx)
                .subtract(BigInteger.valueOf(ax));
        BigInteger aby = BigInteger.valueOf(by)
                .subtract(BigInteger.valueOf(ay));
        BigInteger acx = BigInteger.valueOf(cx)
                .subtract(BigInteger.valueOf(ax));
        BigInteger acy = BigInteger.valueOf(cy)
                .subtract(BigInteger.valueOf(ay));
        BigInteger cross = abx.multiply(acy)
                .subtract(aby.multiply(acx));
        return cross.signum();
    }

    public static double neumaierSum(double[] values) {
        if (values == null) {
            throw new IllegalArgumentException("null terms");
        }
        double sum = 0.0;
        double correction = 0.0;
        for (double x : values) {
            if (!Double.isFinite(x)) {
                throw new IllegalArgumentException("non-finite term");
            }
            double t = sum + x;
            if (!Double.isFinite(t)) {
                throw new ArithmeticException("non-finite partial sum");
            }
            if (Math.abs(sum) >= Math.abs(x)) {
                correction += (sum - t) + x;
            } else {
                correction += (x - t) + sum;
            }
            if (!Double.isFinite(correction)) {
                throw new ArithmeticException("correction overflow");
            }
            sum = t;
        }
        double total = sum + correction;
        if (!Double.isFinite(total)) {
            throw new ArithmeticException("final overflow");
        }
        return total;
    }

    private static int independentOrientation(
            long ax, long ay, long bx, long by, long cx, long cy) {
        BigDecimal x1 = BigDecimal.valueOf(bx)
                .subtract(BigDecimal.valueOf(ax));
        BigDecimal y1 = BigDecimal.valueOf(by)
                .subtract(BigDecimal.valueOf(ay));
        BigDecimal x2 = BigDecimal.valueOf(cx)
                .subtract(BigDecimal.valueOf(ax));
        BigDecimal y2 = BigDecimal.valueOf(cy)
                .subtract(BigDecimal.valueOf(ay));
        return x1.multiply(y2).compareTo(y1.multiply(x2));
    }

    private static int independentFraction(
            long a, long b, long c, long d) {
        if (b == 0 || d == 0) {
            throw new IllegalArgumentException("zero denominator");
        }
        BigDecimal an = BigDecimal.valueOf(a);
        BigDecimal bn = BigDecimal.valueOf(b);
        BigDecimal cn = BigDecimal.valueOf(c);
        BigDecimal dn = BigDecimal.valueOf(d);
        if (bn.signum() < 0) {
            an = an.negate();
            bn = bn.negate();
        }
        if (dn.signum() < 0) {
            cn = cn.negate();
            dn = dn.negate();
        }
        return an.multiply(dn).compareTo(cn.multiply(bn));
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static void invalid(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    private static void arithmeticError(Runnable operation) {
        try {
            operation.run();
        } catch (ArithmeticException expected) {
            return;
        }
        throw new AssertionError("overflow accepted");
    }

    public static void verify() {
        int geometric = 0;
        for (long ax = -2; ax <= 2; ax++)
            for (long ay = -2; ay <= 2; ay++)
                for (long bx = -2; bx <= 2; bx++)
                    for (long by = -2; by <= 2; by++)
                        for (long cx = -2; cx <= 2; cx++)
                            for (long cy = -2; cy <= 2; cy++) {
                                int actual = orientation(
                                        ax, ay, bx, by, cx, cy);
                                int expected = Integer.signum(
                                        independentOrientation(
                                                ax, ay, bx, by, cx, cy));
                                require(actual == expected,
                                        "geometric exhaustive mismatch");
                                geometric++;
                            }

        long[] edges = {
            Long.MIN_VALUE, Long.MIN_VALUE + 1, -9007199254740993L,
            -1, 0, 1, 9007199254740993L,
            Long.MAX_VALUE - 1, Long.MAX_VALUE
        };
        Random rng = new Random(5382026L);
        int largeGeometry = 0;
        for (int i = 0; i < 4000; i++) {
            long[] c = new long[6];
            for (int j = 0; j < c.length; j++) {
                c[j] = (i % 2 == 0)
                        ? edges[rng.nextInt(edges.length)]
                        : rng.nextLong();
            }
            require(orientation(c[0], c[1], c[2], c[3], c[4], c[5])
                    == Integer.signum(independentOrientation(
                            c[0], c[1], c[2], c[3], c[4], c[5])),
                    "geometric extreme mismatch");
            largeGeometry++;
        }

        int rational = 0;
        for (long a = -4; a <= 4; a++)
            for (long b = -4; b <= 4; b++) {
                if (b == 0) continue;
                for (long c = -4; c <= 4; c++)
                    for (long d = -4; d <= 4; d++) {
                        if (d == 0) continue;
                        require(Integer.signum(compareFractions(a,b,c,d))
                                == Integer.signum(
                                        independentFraction(a,b,c,d)),
                                "rational exhaustive mismatch");
                        rational++;
                    }
            }
        int largeRational = 0;
        for (int i = 0; i < 4000; i++) {
            long a = edges[rng.nextInt(edges.length)];
            long b = edges[rng.nextInt(edges.length)];
            long c = edges[rng.nextInt(edges.length)];
            long d = edges[rng.nextInt(edges.length)];
            if (b == 0 || d == 0) continue;
            require(Integer.signum(compareFractions(a,b,c,d))
                    == Integer.signum(independentFraction(a,b,c,d)),
                    "rational extreme mismatch");
            largeRational++;
        }

        double epsilon = 1e-9;
        double a = 0;
        double b = 0.75e-9;
        double c = 1.5e-9;
        require(close(a,b,epsilon,0)
                && close(b,c,epsilon,0)
                && !close(a,c,epsilon,0),
                "close should not be transitive");
        require(close(-0.0,+0.0,0,0)
                && Double.compare(-0.0,+0.0) < 0,
                "signed zero contract");
        require(!close(Double.NaN,Double.NaN,1,0)
                && close(Double.POSITIVE_INFINITY,
                         Double.POSITIVE_INFINITY,0,0)
                && !close(Double.POSITIVE_INFINITY,
                          Double.NEGATIVE_INFINITY,1,0),
                "NaN/infinity contract");
        require(close(1e12,1e12+1,1e-8,1e-12)
                && !close(1e12,1e12+1,1e-8,1e-13),
                "relative tolerance contract");
        require(!close(-Double.MAX_VALUE,
                       Double.MAX_VALUE,1,0.5),
                "overflowing difference must be far");
        require(Math.ulp(1.0)==Math.scalb(1.0,-52)
                && Math.nextUp(1.0)>1.0,
                "ULP contract");

        double[] totalOrder = {
            Double.NaN, Double.POSITIVE_INFINITY, 1.0,
            +0.0, -0.0, -1.0, -Double.MAX_VALUE,
            Double.NEGATIVE_INFINITY, Double.NaN
        };
        for (double x : totalOrder)
            for (double y : totalOrder)
                for (double z : totalOrder)
                    if (Double.compare(x,y)<=0
                            && Double.compare(y,z)<=0)
                        require(Double.compare(x,z)<=0,
                                "total-order transitivity");
        Arrays.sort(totalOrder);
        for (int i=1; i<totalOrder.length; i++)
            require(Double.compare(totalOrder[i-1],
                                   totalOrder[i])<=0,
                    "Double.compare sorting");

        int symmetric = 0;
        for (int i=0; i<20000; i++) {
            double x = Double.longBitsToDouble(rng.nextLong());
            double y = Double.longBitsToDouble(rng.nextLong());
            double absTol = (i % 2 == 0) ? 0 : 1e-6;
            double relTol = (i % 3 == 0) ? 0 : 1e-8;
            require(close(x,y,absTol,relTol)
                    == close(y,x,absTol,relTol),
                    "approximate equality must be symmetric");
            symmetric++;
        }

        double[] values = new double[30000];
        for (int i=0; i<10000; i++) {
            values[i*3] = 1e16;
            values[i*3+1] = 1;
            values[i*3+2] = -1e16;
        }
        double naive = 0;
        for (double v : values) naive += v;
        require(naive == 0.0 && neumaierSum(values) == 10000.0,
                "compensated summation regression");

        invalid(() -> close(1,1,-1,0));
        invalid(() -> close(1,1,0,1));
        invalid(() -> close(1,1,Double.NaN,0));
        invalid(() -> close(1,1,0,Double.POSITIVE_INFINITY));
        invalid(() -> compareFractions(1,0,2,3));
        invalid(() -> compareFractions(1,2,3,0));
        invalid(() -> neumaierSum(null));
        invalid(() -> neumaierSum(new double[]{Double.NaN}));
        arithmeticError(() -> neumaierSum(
                new double[]{Double.MAX_VALUE,Double.MAX_VALUE}));

        System.out.println("Grid orientations: "+geometric+" PASS");
        System.out.println("Extreme orientations: "+largeGeometry+" PASS");
        System.out.println("Small rational comparisons: "+rational+" PASS");
        System.out.println("Extreme rational comparisons: "
                +largeRational+" PASS");
        System.out.println("Tolerance symmetry: "+symmetric+" PASS");
        System.out.println("NaN, infinity, zero, ULP, sorting: PASS");
        System.out.println("Compensated sum and bad inputs: PASS");
    }

    public static void main(String[] args) {
        System.out.println("0.1+0.2 == 0.3: "+(0.1+0.2==0.3));
        System.out.println("0.1+0.2 close to 0.3: "
                +close(0.1+0.2,0.3,1e-12,1e-12));
        BigDecimal exact = new BigDecimal("0.1")
                .add(new BigDecimal("0.2"));
        System.out.println("Exact decimal sum: "
                +exact.toPlainString());
        long a = 9007199254740993L, b = 9007199254740992L;
        System.out.println("Long compare past 2^53: "
                +Long.compare(a,b));
        System.out.println("Double compare past 2^53: "
                +Double.compare((double)a,(double)b));
        System.out.println("Exact fraction compare 1/3 vs 2/6: "
                +compareFractions(1,3,2,6));
        System.out.println("Extreme orientation sign: "
                +orientation(Long.MIN_VALUE,Long.MIN_VALUE,
                             Long.MAX_VALUE,Long.MIN_VALUE,
                             Long.MIN_VALUE,Long.MAX_VALUE));
        System.out.println("Double.compare(-0.0,+0.0): "
                +Double.compare(-0.0,+0.0));
        System.out.println("close is transitive: "
                +(close(0,0.75e-9,1e-9,0)
                  && close(0.75e-9,1.5e-9,1e-9,0)
                  && close(0,1.5e-9,1e-9,0)));
        double[] cancellation = {1e16,1,-1e16};
        double naive = 0;
        for (double v : cancellation) naive += v;
        System.out.println("Cancellation naive: "+naive);
        System.out.println("Cancellation Neumaier: "
                +neumaierSum(cancellation));
        verify();
    }
}
~~~

Compile and run commands:

~~~bash
javac FloatingComparisonLesson.java
java FloatingComparisonLesson
~~~

**Actual stdout from running Java:**

~~~text
0.1+0.2 == 0.3: false
0.1+0.2 close to 0.3: true
Exact decimal sum: 0.3
Long compare past 2^53: 1
Double compare past 2^53: 0
Exact fraction compare 1/3 vs 2/6: 0
Extreme orientation sign: 1
Double.compare(-0.0,+0.0): -1
close is transitive: false
Cancellation naive: 0.0
Cancellation Neumaier: 1.0
Grid orientations: 15625 PASS
Extreme orientations: 4000 PASS
Small rational comparisons: 5184 PASS
Extreme rational comparisons: 3202 PASS
Tolerance symmetry: 20000 PASS
NaN, infinity, zero, ULP, sorting: PASS
Compensated sum and bad inputs: PASS
~~~

When executed via JShell for testing, the shell environment may print a diagnostic BOM at the start or a stderr line on exit; the lines above are **stdout printed by the program** and all internal checks completed before the PASS lines. When compiling and running a UTF-8 Java source file with `javac`/`java` as instructed, no BOM needs to be prepended to the file.

## 34. Common Implementation Mistakes Checklist

1. **Using `==` to compare two different floating-point calculation paths** even when only approximate equality is required.
2. **Using EPS on two exact integers**, causing distinct values to compare equal.
3. **Picking a fixed absolute EPS** regardless of units or data scale.
4. **Using relative error near zero** without an absolute floor.
5. **Ignoring NaN**, letting comparisons silently return false unpredictably.
6. **Ignoring ±Infinity**, subtracting infinities to get NaN/Infinity and miscomparing.
7. **Confusing `-0.0` and `+0.0` between `Double.compare` and `==`**.
8. **Treating `close` as an equivalence relation**, even though it is not transitive.
9. **Using an epsilon comparator in `Arrays.sort` or `TreeMap`**, violating the contract.
10. **Using `a-b` cast to `int` in comparators**, failing on large values and overflow.
11. **Converting `long` IDs or integer coordinates to `double` before comparing**, losing distinctness past 2^53.
12. **Using `long` to cross-multiply huge fractions**, causing overflow.
13. **Negating `Long.MIN_VALUE` in `long`**, overflowing at the minimum value.
14. **Computing vector differences in `long` before converting to `BigInteger`**, after overflow already happened.
15. **Using a default EPS for exact integer orientation**, turning a nonzero cross product into 0.
16. **Using `BigDecimal(double)` when an exact decimal from text was intended**, getting the rounded binary value.
17. **Omitting `RoundingMode` on non-terminating decimal division**, hitting `ArithmeticException`.
18. **Using `BigDecimal.equals` for numeric equality while ignoring scale**, producing unexpected results.
19. **Treating ULP as a fixed absolute error across the whole domain**, ignoring magnitude scaling.
20. **Confusing machine epsilon `2^-52` with unit roundoff `2^-53`**.
21. **Claiming every integer `>2^53` is unrepresentable**, which is false.
22. **Omitting overflow/underflow checks**, assuming all results remain finite and normal.
23. **Adding a small number to a huge number and subtracting the huge number**, losing the contribution to absorption.
24. **Assuming reordering additions does not change `double` results**, forgetting non-associativity.
25. **Adding tolerance to an `if` to mask a numerically unstable algorithm**, instead of fixing the formula.
26. **Testing only small positive numbers and neat fractions**, missing extremes.
27. **Lacking an independent oracle**, letting two implementations share one bug.
28. **Using approximate equality to test comparator ordering contracts**, testing the wrong property.
29. **Assuming compensated summation is always exact**, when it only reduces error under suitable assumptions.
30. **Applying the same epsilon to meter coordinates, money, and radian angles**, ignoring units.
31. **Ignoring error introduced upstream**, such as prior casts to `float`.
32. **Conflating roundoff, truncation, modeling error, and measurement error**.
33. **Using `close` to decide discrete counts or rule boundaries**, instead of exact comparison per contract.
34. **Assuming all NaN payloads share one bit pattern**, while `Double.compare` merely defines Java's total order.
35. **Failing to check monotonicity in floating-point binary search**, risking stalling at an unchanging midpoint.

## 35. Practice Exercises

**Exercise 1 — Representation:** Why is `0.5` exact in binary while `0.1` is not? Print `0.1+0.2` and explain why `==0.3` returns `false`.

**Exercise 2 — The 2^53 Threshold:** Compute `Long.compare(9007199254740993L,9007199254740992L)` and compare after casting both to `double`.

**Exercise 3 — Abs/Rel:** For `a=0, b=1e-10` and `a=1e12, b=1e12+1`, select meaningful absolute/relative tolerances and explain both outcomes.

**Exercise 4 — Non-Transitivity:** Construct three numbers a,b,c with `close(a,b)` and `close(b,c)` true yet `close(a,c)` false; explain why it must not be used as a comparator.

**Exercise 5 — Comparator:** Sort an array containing `-0.0`, `+0.0`, `NaN`, and `±Infinity` with `Double.compare`, comparing against `==` on special pairs.

**Exercise 6 — Fractions:** Compare `1/3` and `2/6` exactly, then test negative denominators and `Long.MIN_VALUE`. Why is direct `long` multiplication dangerous?

**Exercise 7 — Orientation:** Compute the cross-product sign for three integer points and prove why conversion to `BigInteger` must happen **before subtraction**.

**Exercise 8 — Geometry Oracle:** Enumerate all triples from a 5×5 grid and use two distinct exact arithmetic approaches to check orientation signs.

**Exercise 9 — Signed Zero:** Describe `-0.0 == +0.0`, `Double.compare(-0.0,+0.0)`, and when zero must be normalized in a Map.

**Exercise 10 — Decimal:** Build `BigDecimal` from `"0.1"+"0.2"` and compare against `new BigDecimal(0.1)` and `BigDecimal.valueOf(0.1)`.

**Exercise 11 — Rounding:** Compute 1/3 with `BigDecimal` to 10 decimal places and `RoundingMode.HALF_EVEN`; also try division without rounding.

**Exercise 12 — Summation:** On `[1e16,1,-1e16]`, compare naive, Kahan, and Neumaier summation. Permute terms and explain why Kahan does not necessarily fix every case.

**Exercise 13 — ULP:** Print `Math.ulp(1.0)`, `Math.ulp(1e16)`, `Math.nextUp(1.0)` and compare step sizes.

**Exercise 14 — Infinity:** Design a decision table for `close` with matching-sign infinities, opposite-sign infinities, Infinity vs. finite, and NaN.

**Exercise 15 — Binary Search:** Specify termination criteria for real-valued root finding when midpoint rounds to an interval endpoint.

**Exercise 16 — Problem-Driven Predicates:** For "sum money exact to the cent," "measure temperature within ±0.1°C," and "sort 1 million `double`s containing NaN," pick numeric types and comparisons.

**Exercise 17 — Differential Test:** Generate 4,000 random extreme `long` coordinate triples and compare `BigInteger` cross signs against an exact `BigDecimal` oracle.

**Exercise 18 — Risk Analysis:** In a numerical project, list which quantities are **exact** and which are **approximate**, the acceptable error budget at each step, and edge cases to test.

## 36. Summary and Decision Workflow

Before writing a floating-point comparison, ask in order:

1. **Is the quantity integer/discrete or an approximate measurement?** If exact, keep integer types and use `BigInteger`/`BigDecimal` when needed.
2. **Does the problem require exact equality or an error budget?** If approximate, specify tolerance with units and scale.
3. **Is sorting/heap/tree/binary search involved?** If ordering is needed, use a consistent transitive comparator; avoid epsilon-equality as a comparator.
4. **Can NaN, Infinity, `-0.0`, or extreme values occur?** Handling policies must be tested.
5. **Can intermediate operations overflow before comparing?** Widen **before subtracting or multiplying**, not just on the final result.
6. **Can accumulated error grow through near-cancellation or large sums?** Use stable formulas, pairwise/compensated summation, or exact arithmetic where appropriate.
7. **Is there an independent oracle?** Cross-check exact arithmetic with another numeric type, test boundaries/ties/NaN/extremes, and evaluate against the contract.

**Conclusion:** Floating-point comparison is not picking one `EPS` and using it everywhere. Correctness flows from **problem semantics**: keep exact data exact; for approximate outputs, specify unit-aware tolerances and NaN/Infinity rules; when data structures require ordering, ensure a transitive comparator; when expressions risk overflow or cancellation, choose stable representations and formulas. A comparison is trustworthy only when **the numeric model, algorithm, and test suite** all uphold that same contract.
