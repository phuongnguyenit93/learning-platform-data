# Choosing Math vs. StrictMath for Cross-Platform Reproducibility

## 1. Why Does Java Have Both Math and StrictMath?

Java provides two math utility classes with many corresponding methods:

- `Math` is geared toward common arithmetic operations and allows implementations to leverage platform optimizations where the API contract permits.
- `StrictMath` focuses on reproducible results across Java implementations. Mathematical functions are specified according to fdlibm-compatible algorithms so that the same inputs produce the same specified results.

Both are standard APIs, still used in modern Java. Which class to choose depends on the application's requirements:

- Choose `Math` as the default for general calculations when bit-for-bit identical math function results across platforms are not required.
- Choose `StrictMath` when math function results must be reproducible across Java implementations, such as simulations, reference tests, or scientific workflows requiring result comparison.
- Choose `BigDecimal` with rounding rules when exact business decimal arithmetic, such as currency, is required. `StrictMath` does not turn floating-point numbers into exact decimal numbers.

This lesson belongs to the **Math and Bitwise Operations** chapter of module `JAVA_VERSION_JAVA5`. The content focuses on differences in result contracts, the scope of reproducibility, how to test floating-point results, and choosing APIs by goal. Examples use Java 5 syntax, without relying on APIs added in newer language versions.

## 2. Common Ground Between Math and StrictMath

`Math` and `StrictMath` provide common mathematical operations such as:

- Absolute value: `abs`.
- Maximum and minimum: `max`, `min`.
- Square root: `sqrt`.
- Powers and logarithms: `pow`, `exp`, `log`, `log10`.
- Trigonometry: `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`.
- Rounding: `ceil`, `floor`, `rint`, `round`.
- Functions related to exponents and floating-point numbers.

Calling them is identical, just changing the class name:

```java
double angle = 0.75;

double fastPath = Math.sin(angle);
double reproduciblePath = StrictMath.sin(angle);

System.out.println(fastPath);
System.out.println(reproduciblePath);
```

There is no need to create an instance because the methods are static. Both classes also have mathematical constants like `PI` and `E`.

### 2.1. The Difference Lies in Each Method's Result Contract

You should not assume every `Math` method produces a different result from `StrictMath`. Many operations have the same result contract or are specified tightly enough that results coincide. Notable differences appear in functions where `Math` is allowed to use its own optimized implementation, whereas `StrictMath` requires reproducible results per the class specification.

For example, transcendental functions such as `sin`, `cos`, `exp`, `log`, and `pow` are the group whose specification should be read carefully when an application needs to compare results across implementations. For each method, the Java API specifies accuracy, maximum error in ulps, and monotonicity per the corresponding contract.

Do not infer that `StrictMath` is always mathematically completely exact. Reproducibility means the result is specified consistently; it does not mean every function returns an infinitely exact mathematical value.

### 2.2. StrictMath and fdlibm

`StrictMath` is specified according to algorithms compatible with the fdlibm math library for the relevant functions. The goal is for different Java implementations to produce the same results for the same inputs per the API contract.

This is useful when:

- Running the same calculation across multiple JVMs or operating systems.
- Comparing computed results between nodes in a distributed system.
- Using math function results as reference data in tests.
- Wanting to reduce differences caused by each platform's native math library.

However, `StrictMath` only addresses the contract of the functions it provides. It does not automatically make the entire application algorithm deterministic.

## 3. Math: The Default Choice for General Calculations

`Math` is usually the appropriate choice when an application needs standard math functions and has no requirement for bit-for-bit identical results across all implementations.

Example:

```java
double radius = 4.5;
double area = Math.PI * radius * radius;
double distance = Math.sqrt(3.0 * 3.0 + 4.0 * 4.0);

System.out.println("area=" + area);
System.out.println("distance=" + distance);
```

Common use cases for `Math`:

- UI and graphics calculations.
- Angle, coordinate, or distance conversions.
- Computing statistics, rankings, or scores when floating-point error is within acceptable limits.
- Numerical algorithms that do not require bit-for-bit matching across multiple platforms.
- Ordinary applications wanting to use implementations that the JDK can optimize.

### 3.1. Do Not Assume Math Is Always Faster

The class name `Math` is not a guarantee that every call is faster than `StrictMath`. The JIT compiler can optimize or intrinsify some methods; specific implementations also depend on JDK, CPU, and platform.

If performance is the reason for choosing an API:

1. Measure on the actual JDK and hardware.
2. Use input data representative of the workload.
3. Measure the overall cost of the algorithm, not just a single call.
4. Verify that results still meet the tolerance accepted by the business domain.

Do not switch from `StrictMath` to `Math` solely on the assumption that the class name implies speed.

## 4. StrictMath: When Reproducible Math Function Results Are Needed

`StrictMath` is suitable when math function results must be consistent across Java implementations per the API contract.

Example of a simulation calculation needing the same inputs to produce the same trigonometric function values:

```java
double phase = 1.2345;

double signal = StrictMath.sin(phase);
double envelope = StrictMath.exp(-0.25 * phase);
double response = signal * envelope;

System.out.println(response);
```

Cases where `StrictMath` can be considered:

- Simulations requiring result comparison across machines.
- Test suites using stable reference values for transcendental functions.
- Scientific or engineering calculations needing to minimize variance from math function implementations.
- Distributed systems requiring nodes to use the same math function contract.
- Bug reproduction tools requiring repeatable math function results.

`StrictMath` does not replace specifying error tolerances, measurement units, operation order, and input data handling rules.

### 4.1. Reproducible Results Do Not Mean Absolute Exactness

A function may be specified to return results within one or two ulps. That result can be reproducible yet still differ from the exact mathematical value due to finite computation and rounding.

For example, `StrictMath.sin(x)` returns a finite double value. This value is a floating-point result per the API contract, not an infinitely exact representation of sin(x).

If an application needs error smaller than a threshold, analyze the algorithm's error and input domain. Do not simply switch classes to `StrictMath` and conclude the error is solved.

## 5. How Far Does Reproducibility Extend?

Distinguish three layers:

1. **Library functions:** `StrictMath` specifies consistent results for the specified functions.
2. **Basic floating-point operations:** addition, subtraction, multiplication, division, and conversions follow Java's floating-point semantics.
3. **Overall algorithm:** operation order, input data, NaN/infinity handling, data flow, and business branches are still determined by the application.

Choosing `StrictMath` does not automatically guarantee two different programs produce the same result if they execute steps in a different order.

### 5.1. Floating-Point Operations Are Not Associative

Floating-point numbers have finite precision. Therefore, changing the order of addition can change the result:

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

double first = (a + b) + c;
double second = a + (b + c);

System.out.println(first);  // 1.0
System.out.println(second); // 0.0
```

Both mathematical expressions have the same true sum, yet rounding after each addition produces different floating-point results.

To improve reproducibility:

- Keep operation order stable.
- Do not redistribute calculations across workers in a way that alters addition order if exact matching is needed.
- Specify how parallel results are aggregated.
- Record the algorithm version and computation configuration when results need to be reproduced.

### 5.2. Floating-Point Semantics on Modern JDKs

Since Java 17, Java's floating-point operations always use strict semantics per the language specification; the `strictfp` modifier became redundant in modern JDKs. Therefore, when developing new applications on current JDKs, there is no need to add `strictfp` just to require basic operations to follow Java's floating-point semantics.

This does not make `Math` and `StrictMath` identical classes. Differences in result contracts of library functions still need to be examined per API.

For code running on older runtimes, historical floating-point rules may differ; this module prioritizes behaviors and APIs still relevant in modern Java.

## 6. Examples of Choosing an API by Goal

### 6.1. Ordinary Application

When only computing distance or angle for UI:

```java
double x = 3.0;
double y = 4.0;

double distance = Math.sqrt(x * x + y * y);
double angle = Math.atan2(y, x);

System.out.println("distance=" + distance);
System.out.println("angle=" + angle);
```

`Math` is the natural choice because the application does not require function results to be bit-for-bit identical across every Java implementation.

### 6.2. Simulation Requiring Cross-Machine Comparison

When trigonometric function results are part of simulation state compared across multiple JVMs:

```java
double phase = 0.75;
double amplitude = 2.0;

double x = amplitude * StrictMath.cos(phase);
double y = amplitude * StrictMath.sin(phase);

System.out.println("x=" + x);
System.out.println("y=" + y);
```

Using `StrictMath` for the relevant math functions helps implementations follow the same result contract. You must still keep the order of multiplications, additions, and data conversions stable.

### 6.3. An Application Can Use Both

There is no rule requiring an application to use only one class. You can use `StrictMath` in parts needing reproducibility and `Math` in utility parts without that requirement:

```java
double simulationValue = StrictMath.exp(-time) * StrictMath.sin(angle);

double displayMagnitude = Math.abs(simulationValue);

System.out.println(displayMagnitude);
```

Clearly document the boundary of reproducibility requirements. If the final value is compared bit-for-bit across machines, evaluate both the operations after the StrictMath call and how the result is serialized.

## 7. Floating-Point Error and Testing

Not every numerical test should use exact equality comparison. The comparison method depends on requirements:

- If the contract requires bit-for-bit results, compare the bit representation of the value.
- If the contract allows error, use absolute and relative tolerance.
- If checking NaN or infinity, handle separately instead of applying normal error formulas.

### 7.1. Bit Comparison When Exact Identical Results Are Required

For finite results specified to have identical bits:

```java
double expected = 0.8414709848078965;
double actual = StrictMath.sin(1.0);

boolean sameBits =
        Double.doubleToLongBits(expected)
        == Double.doubleToLongBits(actual);

System.out.println(sameBits);
```

`Double.doubleToLongBits` normalizes NaN representations to a canonical NaN form. If the problem needs to distinguish NaN payloads, use `Double.doubleToRawLongBits`; most applications do not need to inspect this payload.

Bit comparison distinguishes +0.0 and -0.0. If business logic treats both zeros as numerically equivalent, use numeric comparison or a separate rule instead of bit comparison.

### 7.2. Comparison by Tolerance

For algorithms accepting error, you can combine absolute and relative tolerance:

```java
static boolean nearlyEqual(
        double expected,
        double actual,
        double absoluteTolerance,
        double relativeTolerance) {

    if (Double.isNaN(expected) || Double.isNaN(actual)) {
        return false;
    }

    if (Double.isInfinite(expected) || Double.isInfinite(actual)) {
        return expected == actual;
    }

    if (expected == actual) {
        return true;
    }

    double difference = Math.abs(expected - actual);
    double scale = Math.max(
            Math.abs(expected),
            Math.abs(actual)
    );

    double tolerance = Math.max(
            absoluteTolerance,
            relativeTolerance * scale
    );

    return difference <= tolerance;
}
```

Absolute tolerance handles the region near zero; relative tolerance scales the threshold with value magnitude. Choose both thresholds based on measurement units and allowed algorithm error, not an arbitrary constant for every problem.

The example above assumes tolerances are non-negative finite numbers. In production code, validate tolerance configuration before use.

### 7.3. Testing Boundary Values

The test suite should include:

- Positive zero and negative zero.
- Very large and very small values.
- Subnormal values if the input domain can produce them.
- NaN and positive/negative infinity.
- Inputs near sign-change points or extrema.
- Inputs at the domain boundaries supported by the algorithm.
- Negative values if the function accepts a negative domain.
- Values where intermediate operations easily overflow or underflow.

Do not test only one ordinary value and conclude the function is always safe.

## 8. Math.hypot and StrictMath.hypot

`hypot(x, y)` computes the hypotenuse length:

```text
sqrt(x × x + y × y)
```

Both `Math` and `StrictMath` have `hypot`. This API was added in Java 5 and remains useful in 2D distance calculations.

`hypot` is designed to compute more stably than the hand-written expression `sqrt(x * x + y * y)`, avoiding some cases of unnecessary intermediate squaring overflow or underflow.

Example:

```java
double x = 1.0e200;
double y = 1.0e200;

double stable = Math.hypot(x, y);
double reproducible = StrictMath.hypot(x, y);

System.out.println(stable);
System.out.println(reproducible);
```

Choose `Math.hypot` when stable computation is needed without bit-for-bit reproducibility requirements. Choose `StrictMath.hypot` when results are needed per StrictMath's reproducibility contract.

### 8.1. Handling Infinity and NaN

Per the `hypot` contract:

- If either argument is infinite, the result is positive infinity, even if the other argument is NaN.
- If there is no infinity but there is NaN, the result is NaN.
- Two zeros produce positive zero.

Do not replace `hypot` with squaring and taking the square root if the data domain contains very large or very small numbers. For multi-dimensional distance, choose an appropriate stable norm algorithm rather than summing squares directly without control.

## 9. StrictMath Does Not Replace BigDecimal

`StrictMath` makes specified math functions produce reproducible results; it does not change the binary floating-point representation nature of `float` and `double`.

Example:

```java
double decimalFraction = 0.1 + 0.2;

System.out.println(decimalFraction == 0.3); // false
```

Switching from `Math` to `StrictMath` does not fix this issue. If exact decimal representation is needed:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");

BigDecimal sum = a.add(b);

System.out.println(sum); // 0.3
```

Choose the tool by data type:

| Need | Tool |
| --- | --- |
| General trigonometry, logarithms, square roots | `Math` |
| Math functions needing reproducible results across implementations | `StrictMath` |
| Currency, exact decimals, and scale rules | `BigDecimal` |
| Approximate result comparison | Tolerance determined by unit and value domain |
| Exact binary representation comparison | Bit comparison when the contract requires it |

## 10. Limits to Remember When Reproducibility Is Required

Using `StrictMath` is one part of reproducible design, not the sole solution. For two runs to be comparable, you must also control:

1. **Inputs:** identical binary values, identical data order, and identical conversion methods.
2. **Algorithm:** identical formulas and operation order.
3. **Parallel aggregation:** identical partitioning and reduction strategy.
4. **Rounding:** identical scale, precision, and rounding mode if using BigDecimal.
5. **Special values:** identical policy for NaN, infinity, and signed zero.
6. **Formatting:** identical number serialization, independent of implicit locale.
7. **Versions:** record JDK and algorithm version when historical results need to be reproduced.

If a distributed system requires nodes to make identical decisions, check the entire pipeline. Using the same StrictMath function cannot compensate for differences caused by nodes receiving different inputs, processing records in different orders, or applying different rounding rules.

## 11. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking every Math method differs from StrictMath | Choosing the wrong API by overestimating differences | Read each method's contract |
| Thinking StrictMath gives mathematically exact results | Ignoring floating-point error | Analyze ulp, input domain, and algorithm error |
| Using Math and requiring bit-for-bit across all JVMs | Function results may vary within API bounds | Use StrictMath where reproducibility is needed |
| Thinking StrictMath makes the whole program deterministic | Operation order or input data can still differ | Control the entire pipeline |
| Thinking Math is always faster | May mis-optimize based on class name | Benchmark on actual JDK and hardware |
| Using StrictMath to fix 0.1 + 0.2 | Still encounters binary floating-point representation | Use BigDecimal when exact decimal is needed |
| Comparing doubles with a single fixed epsilon across all ranges | Wrong for very large or near-zero numbers | Combine absolute and relative tolerance |
| Using tolerance without handling infinity | Error formula may accept wrong values | Handle NaN/infinity first |
| Summing in parallel in changing order | Floating-point results can change | Fix the reduction strategy |
| Writing sqrt(x*x+y*y) for huge numbers | Intermediate squaring can overflow | Use hypot |
| Switching Math/StrictMath without boundary testing | Misses NaN, infinity, signed zero, or subnormals | Add boundary value tests |
| Using default-locale toString as a protocol | Exchanged data may be unstable | Define machine-readable format and explicit locale |

## 12. Checklist for Choosing Math or StrictMath

Before choosing an API, answer:

1. Must results be bit-for-bit identical across Java implementations?
2. Does the called function have the same result contract between Math and StrictMath?
3. Does the application require reproducible simulations or reference tests?
4. Does the method's maximum ulp error meet business requirements?
5. Does the algorithm change operation order between runs?
6. Are results aggregated in parallel with non-fixed order?
7. Can data contain NaN, infinity, or signed zero?
8. Is BigDecimal needed instead of double?
9. Do test comparisons require bit equality or tolerance?
10. Has performance been benchmarked on the target JDK?
11. Are charset, locale, and serialization format stable?
12. Are the JDK and configuration needed to reproduce results recorded?

## 13. Self-Check Exercises

1. What is the main difference between Math and StrictMath?
2. Why can you not conclude every Math method differs from StrictMath?
3. What guarantee does StrictMath aim for across Java implementations?
4. Does reproducibility imply absolute mathematical exactness?
5. Why is Math usually the default choice for ordinary applications?
6. Why should you not assume Math is always faster than StrictMath?
7. Does StrictMath automatically make an entire program deterministic?
8. Why can `(a + b) + c` differ from `a + (b + c)` for double?
9. Since Java 17, how does strict floating-point semantics affect the need for strictfp?
10. When should results be compared bitwise?
11. When should absolute and relative tolerance be used?
12. Why must NaN and infinity be handled before the tolerance formula?
13. How does Math.hypot differ in goal from `sqrt(x*x+y*y)`?
14. Which version added Math.hypot and StrictMath.hypot?
15. Why does StrictMath not fix the 0.1 + 0.2 error?
16. When should BigDecimal be used instead of Math or StrictMath?

**Suggested Answers:**

1. StrictMath prioritizes reproducible math function results; Math permits platform optimizations where the API contract allows.
2. Because many methods share the same contract or are specified tightly enough that results coincide.
3. Consistent results per StrictMath's specification, compatible with fdlibm algorithms in the relevant functions.
4. No. Results are still finite floating-point values with contract-bounded error.
5. When bit-for-bit equality across implementations is not needed and a standard math API is desired.
6. Because JIT and intrinsics can optimize both; benchmarking is required.
7. No. Inputs, operation order, and aggregation logic still affect results.
8. Because each finite floating-point rounding step can discard different small parts.
9. Floating-point operations are strict by default on modern JDKs; strictfp is redundant since Java 17.
10. When the contract requires the exact same binary representation.
11. When the algorithm accepts error in both absolute and relative magnitude.
12. Because NaN/infinity do not follow normal finite tolerance interpretation.
13. hypot avoids certain intermediate overflows/underflows and computes norms more stably.
14. Java 5.
15. Because both classes still use binary double; StrictMath does not change representation type.
16. When business logic requires exact decimal numbers and explicit scale/rounding rules.

## 14. References

- [Java SE API — Math](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): accuracy contracts and mathematical operations.
- [Java SE API — StrictMath](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StrictMath.html): reproducibility guarantees and fdlibm-compatible algorithms.
- [Java Language Specification — Floating-Point Types, Formats, and Values](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html): floating-point types and value semantics.
- [Java Language Specification — Floating-Point Operations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html): semantics of floating-point operations.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): exact decimal numbers and rounding rules.

**Takeaway:** Use Math for ordinary calculations; use StrictMath when the contract requires reproducible math function results across Java implementations; use BigDecimal for business-exact decimals. StrictMath does not replace error analysis, operation order control, or boundary data testing. Choose the API according to verifiable requirements, then fix inputs, algorithm, rounding, and result comparison methods.
