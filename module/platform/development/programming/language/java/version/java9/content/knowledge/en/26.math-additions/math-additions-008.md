# Comparing Math Results with the StrictMath Contract When Necessary

`Math` and `StrictMath` both provide mathematical functions for primitive numbers in Java. The key difference lies in the **contract for result reproducibility**: many functions in `Math` allow implementations to leverage platform math libraries or hardware instructions, whereas the corresponding functions in `StrictMath` are defined to produce consistently reproducible results across Java implementations.

Therefore, the choice is not which function is "right" and which is "wrong". Use `Math` for general calculations when its contract meets your requirements; choose `StrictMath` when mathematical function results must be reproducible bit-for-bit across Java implementations conforming to the same specification.

## Objectives

- Distinguish the purpose and contract of `Math` from `StrictMath`.
- Understand accuracy, ULP, semi-monotonicity, and strict reproducibility.
- Know when to use `Math` and when `StrictMath` is required.
- Understand why both APIs may return the same result on one runtime yet must not be assumed identical across all implementations.
- Distinguish library function reproducibility from language floating-point expression evaluation rules.
- Design numeric tests suited to the application's precision requirements.

## 1. What are the goals of the two APIs?

`Math` is the general-purpose API for arithmetic operations and mathematical functions such as `sin`, `cos`, `sqrt`, `log`, `exp`, `pow`, `hypot`, and many others. `StrictMath` provides the corresponding functions with a stricter result reproducibility contract.

| Criterion | `Math` | `StrictMath` |
| --- | --- | --- |
| Goal | General mathematical computation, allowing implementation optimizations | Reproducibility of results for specified functions |
| Bit-for-bit identity across implementations | Not guaranteed for functions where the specification allows variation | Functions with strict reproducibility contract yield identical results across compliant Java implementations |
| Implementation approach | May leverage math libraries or platform-specific optimizations | Based on specified algorithms to ensure reproducible results; historical specs cite the fdlibm algorithmic foundation |
| When to choose | When accuracy under `Math`'s contract is sufficient | When function numeric results must be consistent across Java platforms |

Not every call to `Math` and `StrictMath` produces different results. Many implementations of `Math` may delegate directly to the corresponding method in `StrictMath`, or use algorithms that yield the same result bits. What must be distinguished is the **guaranteed contract**, not what is observed in a single run.

## 2. Accuracy of Math: ULP and semi-monotonicity

### 2.1. What is a ULP?

ULP (*unit in the last place*) measures the spacing between adjacent floating-point values around a result. It is an appropriate way to describe rounding error in floating-point representations.

For instance, a mathematical function cannot return the exact real value if that exact value is not representable as a `double`. The specification may allow the result to differ by a certain number of ULPs. Allowed error tolerances must be read in the contract of the specific method.

For many floating-point methods in `Math`, the API documentation specifies result quality using ULP bounds and semi-monotonicity requirements. Do not infer a single universal bound for all overloads or methods; check the documentation for the specific function being used.

### 2.2. Semi-monotonicity

A semi-monotonic function does not arbitrarily reverse order when inputs increase over the domain considered by the specification. Simply put, as inputs increase, the approximated output must not produce a downward step violating the monotonic relationship required by the mathematical function.

Accuracy and semi-monotonicity are result quality constraints. They do not imply that every implementation must return the exact same bit sequence.

### 2.3. Approximate results can still satisfy the contract

Two implementations may return two `double` values that differ in the last bit while both still satisfy `Math`'s error bounds. If an application needs to compare approximate results, define a tolerance according to the data domain and business requirements instead of defaulting to `==`.

~~~java
double actual = Math.sin(1.0);
double expected = 0.8414709848078965;
double tolerance = 1.0e-15;

boolean closeEnough = Math.abs(actual - expected) <= tolerance;
~~~

The tolerance in the example is illustrative only. The actual value must be chosen based on input range, accumulated error, and the application's acceptance criteria.

## 3. The reproducibility contract of StrictMath

`StrictMath` defines algorithms for its mathematical functions to guarantee reproducible results across Java implementations. The algorithms are designed around fdlibm (*Freely Distributable Math Library*) and the requirements stated in the API specification.

This means that given the same input and the same `StrictMath` method, compliant Java implementations will return the same floating-point result per the specification, rather than picking platform algorithms that might produce different trailing bits.

### 3.1. Reproducibility does not mean absolute real-number exactness

`StrictMath.sin(1.0)` still returns a finite `double` value representing an approximation of sin(1). It cannot turn a finite binary representation into an exact representation for every real number.

Strict reproducibility answers the question: *do implementations return the same specified result?* It does not answer that the result is the mathematically exact real value.

### 3.2. Scope of the guarantee

StrictMath only makes results reproducible for methods carrying the corresponding contract. It does not automatically guarantee the entire program produces identical output if the program also depends on:

- Different input data or data ordering.
- Parallel accumulation with differing execution order.
- Different application algorithms, rounding rules, or type conversions.
- Locale, number formatting, serialization, or data writing methods.
- Other libraries with their own numeric contracts.

If full numerical pipeline reproducibility is required, all sources of variation must be identified and tested, rather than merely replacing `Math` with `StrictMath`.

## 4. When should you use Math?

Use `Math` when the application needs general-purpose operations and accepts the method's error contract. This is usually the default choice for ordinary application code.

Suitable scenarios include:

- Geometry, graphics, or simulation calculations where errors fall within acceptable bounds.
- Data processing where results are compared using a tolerance.
- Applications that do not require bit-for-bit identical results across Java implementations.
- When platform implementations can optimize math functions and performance has been benchmarked.

Do not blindly replace all `Math` calls with `StrictMath` just because the name contains "Strict". Determine reproducibility requirements first, then pick the appropriate API.

## 5. When should you use StrictMath?

Use `StrictMath` when the same operation must return reproducible results across compliant Java implementations.

Scenarios that may need this choice:

- Computations that must yield stable mathematical function results across multiple Java platforms.
- Generating reference data or numeric fixtures shared across environments.
- Tests that must compare result bits of a function specified with strict reproducibility.
- Simulations or algorithms requiring reproducible results for transcendental operations to aid investigation and cross-checking.

Before choosing it, verify whether the software genuinely requires identical result bits or only error within a tolerance. If tolerance suffices, `Math` is typically simpler and more flexible.

## 6. Math and StrictMath do not always produce different results

The following example calls both sine functions with the same input:

~~~java
double angle = 1.0;
double mathValue = Math.sin(angle);
double strictValue = StrictMath.sin(angle);

boolean sameBits = Double.doubleToLongBits(mathValue)
    == Double.doubleToLongBits(strictValue);
~~~

`sameBits` may be `true` on a specific runtime. That only indicates the two calls yielded the same bits in that run. It does not elevate `Math.sin()`'s contract into a bit-for-bit guarantee across all implementations.

Do not write tests requiring `Math.sin(x)` to always be bit-identical to `StrictMath.sin(x)` across all JVMs. If the application needs a reproducibility contract, call `StrictMath` directly in the logic requiring that guarantee.

## 7. Distinguishing StrictMath from strict floating-point evaluation

Java also has rules governing how floating-point expressions are evaluated. Since Java 17, floating-point expressions use strict semantics by default on all platforms. This relates to language-level operation evaluation and intermediate representation.

That rule **does not replace `StrictMath`**. An expression like `a * b + c` and a call like `Math.sin(x)` are two distinct concerns:

- Strict expression semantics govern how basic floating-point operations are executed.
- Choosing `Math` versus `StrictMath` determines the contract of the library mathematical function called.

Thus, on Java 17 and later, having all expressions strict does not mean all `Math` functions produce bit-for-bit identical results to `StrictMath` across implementations.

## 8. How to test and compare results

### 8.1. When only approximation is needed

With `Math`, check results using a tolerance defined for the problem. Avoid using `==` for two approximate floating-point results when the data domain permits error.

~~~java
double actual = Math.cos(0.7);
double expected = 0.7648421872844885;

if (Math.abs(actual - expected) > 1.0e-15) {
    throw new AssertionError("Result outside accepted tolerance");
}
~~~

Tolerance should not be chosen arbitrarily too large so tests always pass, nor too small so tests fail on valid implementation differences.

### 8.2. When bit reproducibility is needed

Choose `StrictMath` in the logic generating results that need to be reproducible. When testing bit patterns, use `Double.doubleToLongBits()` or `Float.floatToIntBits()` to convert results into comparable bit representations.

~~~java
double value = StrictMath.sin(1.0);
long bits = Double.doubleToLongBits(value);
System.out.println(Long.toHexString(bits));
~~~

Do not use a `Math` bit pattern as a cross-platform golden value for a function whose contract allows implementations to return different trailing bits.

### 8.3. Do not confuse single-runtime testing with cross-platform testing

Running tests on a single JVM only verifies that implementation's behavior. If the requirement is reproducibility across multiple platforms, tests should be run on the relevant target implementations or environments. More importantly, the code must use the API with the desired contract; tests cannot create a guarantee that the API does not provide.

## 9. Complete example running on Java 9

The example below displays results from `Math` and `StrictMath`, and shows bit comparison on the running runtime. `Math.sin()` and `StrictMath.sin()` may match on one implementation; the `same sine bits` line is not a universal commitment across all implementations.

**File:** `MathStrictMathDemo.java`

~~~java
import java.util.Locale;

public class MathStrictMathDemo {
    public static void main(String[] args) {
        double angle = 1.0;

        double mathSin = Math.sin(angle);
        double strictSin = StrictMath.sin(angle);
        double strictSqrt = StrictMath.sqrt(2.0);

        System.out.printf(Locale.ROOT, "Math.sin(1.0) = %.17g%n", mathSin);
        System.out.printf(Locale.ROOT, "StrictMath.sin(1.0) = %.17g%n", strictSin);
        System.out.printf(Locale.ROOT, "StrictMath.sqrt(2.0) = %.17g%n", strictSqrt);
        System.out.println("Math.addExact(20, 22) = " + Math.addExact(20, 22));

        boolean sameBits = Double.doubleToLongBits(mathSin)
            == Double.doubleToLongBits(strictSin);
        System.out.println("same sine bits on this runtime = " + sameBits);
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 MathStrictMathDemo.java
java MathStrictMathDemo
~~~

Output on the runtime used to test the example:

~~~text
Math.sin(1.0) = 0.84147098480789650
StrictMath.sin(1.0) = 0.84147098480789650
StrictMath.sqrt(2.0) = 1.4142135623730951
Math.addExact(20, 22) = 42
same sine bits on this runtime = true
~~~

The `Math.sin(1.0)` and `same sine bits` output lines describe the current runtime. Another implementation may return different trailing bits for `Math.sin()` within its contract bounds. The values for `StrictMath.sin(1.0)` and `StrictMath.sqrt(2.0)` are provided under `StrictMath`'s reproducibility contract.

## 10. Common mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Thinking `Math` and `StrictMath` always return different results | Many implementations return the same result | Compare contracts, do not rely on results differing |
| Thinking they are always identical because tests on the current machine match | One runtime does not prove a cross-implementation guarantee | Use `StrictMath` when strict reproducibility is needed |
| Using `==` for approximate `Math` results | Valid differences in trailing bits can make comparisons fail | Use an appropriate tolerance if the problem allows error |
| Using `StrictMath` thinking results are exact real numbers | Strict reproducibility does not eliminate floating-point representation error | Distinguish reproducible results from mathematically exact results |
| Replacing all `Math` with `StrictMath` | Can add unnecessary constraints and obscure intent | Choose based on actual reproducibility requirements and measure performance |
| Thinking Java 17 strict floating-point makes `Math` identical to `StrictMath` | Strict expression evaluation and library function contracts are two different layers | Choose `StrictMath` for functions needing reproducible results |
| Thinking using `StrictMath` makes the entire program deterministic | Other sources such as data ordering, parallel algorithms, and formatting can still differ | Identify the entire pipeline that needs reproducibility |

## 11. Practical rules

1. Use `Math` as the default choice when the method's accuracy contract satisfies requirements.
2. Use `StrictMath` for mathematical functions when reproducible results across Java implementations are required.
3. Read each method's documentation to understand ULP limits, monotonicity, and special cases.
4. Do not assume `Math` and `StrictMath` are always bit-for-bit different or always identical.
5. Use tolerance for approximate comparisons; use `StrictMath` when function result reproducibility is required.
6. Distinguish strict floating-point expression evaluation from strict reproducibility of library functions.
7. Do not assume replacing `Math` with `StrictMath` makes the whole program deterministic.
8. Benchmark on real workloads if performance is a selection criterion; do not guess that one API is always faster than the other.

## 12. Self-check

- What is the core difference between `Math` and `StrictMath`? `Math` allows implementation optimizations within contract bounds; `StrictMath` provides a result reproducibility contract for specified functions.
- Can `Math.sin(x)` differ from `StrictMath.sin(x)` in the last bit? Yes, as long as the difference stays within `Math`'s contract.
- If both APIs return the same result on the current JVM, can you conclude all JVMs behave the same? No.
- Does strict reproducibility mean an exact result in real numbers? No, it guarantees reproducibility of the specified floating-point result.
- When should `StrictMath` be chosen? When mathematical function results must be reproducible across Java implementations.
- When should `Math` be chosen? When accuracy under `Math`'s contract is sufficient and bit-for-bit reproducibility is not needed.
- Does Java 17 strict floating-point evaluation eliminate the need for `StrictMath`? No; the two mechanisms solve two different problems.

Key takeaway: **choose `Math` for general computational needs; choose `StrictMath` when a mathematical function's reproducibility contract is an actual requirement.** Never infer from a single run that the two APIs are always identical or always different.
