# Math, StrictMath, and the Need for Reproducible Results

## 1. The Same Formula Is Not Enough to Yield the Same Result

A simulation program may need to be rerun to track down a bug. A test suite may need to compare results between a developer machine and a CI machine. In such situations, "two numbers are very close" and "two results have the exact same representation" are different requirements.

With floating-point numbers, separate three questions:

| Goal | Question to answer |
|---|---|
| Accuracy | How close is the result to the true mathematical value? |
| Algorithm stability | Are input errors and rounding errors amplified strongly? |
| Reproducibility | Given fixed data and process, does another run produce the same result under the chosen criterion? |

An algorithm can reproduce the exact same wrong result every time. Another algorithm may produce results differing in a few low-order bits while still meeting business tolerance. Therefore, define requirements before choosing `Math`, `StrictMath`, and how to test.

This lesson uses Java 17 or later. The topic group name "Java 6" does not mean you must install JDK 6 or relearn how older JVMs handled floating-point evaluation.

## 2. What Roles Do the Two Classes Play?

`java.lang.Math` and `java.lang.StrictMath` provide static methods such as `sqrt`, `sin`, `cos`, `log`, and `exp`. They are used directly without instantiating objects or adding libraries.

The main distinction lies in **the result contract of each method**, not in one class using a "better" `double` than the other.

### `Math`: Adheres to Its Contract with Room for Optimization

Some `Math` functions allow valid implementations to return results differing in the last bit(s). Implementations may leverage hardware instructions or platform libraries, while still meeting error bounds and conditions in the method specification. Thus, `Math` is suitable when an application accepts the specified tolerance and needs performance evaluated under real workloads. [Math class contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html).

This does not mean every call to `Math.sin(x)` returns a random number, or that two machines are guaranteed to return different results. An example run on one machine often reveals no difference; not observing a difference adds no guarantee beyond the API contract.

### `StrictMath`: Fixes Algorithmic Semantics for Designated Functions

`StrictMath` requires a designated group of functions to return results matching the published algorithms of fdlibm 5.3, supporting portability and reproducibility. This group includes `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`, `exp`, `log`, `log10`, `cbrt`, `pow`, `sinh`, `cosh`, `tanh`, `hypot`, `expm1`, and `log1p`. [StrictMath class contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StrictMath.html).

With deterministic finite inputs and the same sequence of operations, this is the appropriate choice when a pipeline needs those functions' results under the same specified semantics. However, switching the class name does not automatically lock down inputs, addition order, concurrent execution schedules, or how results are stored.

Do not infer that every method in `StrictMath` is an fdlibm algorithm, or that every method in `Math` is permitted to vary. For example, `sqrt` in both classes requires a correctly rounded square root; for `2.0`, both must return the exact same `double` value. [Math.sqrt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#sqrt(double)), [StrictMath.sqrt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StrictMath.html#sqrt(double)).

### Choosing by Requirement

| Situation | Selection guidance |
|---|---|
| General calculations tested with an acceptable tolerance | Start with `Math` and the specific method's contract |
| Simulations or workflows needing cross-platform consistency for transcendental functions | Use `StrictMath` for the reproducible part while also fixing the entire workflow |
| Exact decimal numbers required by business rules | Evaluate another numeric model, such as `BigDecimal` with an explicit rounding rule |
| Algorithm suffers from loss of significant digits or overflow | Fix the algorithm and data domain; switching `Math` to `StrictMath` will not fix the root cause |

Do not assume `StrictMath` is always more accurate or always slower. Reproducibility and error bounds are separate criteria; performance must be measured for the actual method, JVM, and workload.

## 3. Java 17+ Always Evaluates Floating-Point Expressions in Strict Mode

Since Java 17, all Java floating-point expressions are evaluated with strict semantics. Adding `strictfp` does not change expression evaluation on these versions. Therefore, new code does not need that keyword to "enable reproducibility". [JLS §15.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.4).

Distinguish two layers:

- `a + b`, `a * b`: language operators governed by Java's evaluation and rounding rules.
- `Math.sin(a)`, `StrictMath.sin(a)`: library calls additionally governed by the called method's contract.

Always-strict evaluation does not turn `Math.sin` into `StrictMath.sin`. Nor does it make floating-point numbers associative. Java preserves the evaluation structure specified by the program; if a programmer alters the structure of operations, the result can change. [JLS §15.7.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.7.3).

## 4. Factors `StrictMath` Does Not Solve on Its Own

### 4.1. Addition Order Still Matters

Consider two sequences:

```text
A: 10^16, 1, -10^16
B: 10^16, -10^16, 1
```

When summing sequentially in `double` starting from `0.0`:

- A yields `0.0`: at scale `10^16`, adding `1.0` is lost to rounding.
- B yields `1.0`: the two large numbers cancel first, and then `1.0` is added.

This is a consequence of rounding steps, not a sign of a buggy JVM. Using `StrictMath` in another method of the program does not fix this addition order.

For parallel computation, if strict reproducibility is required, specify the partitioning and reduction tree. Having an ordered data source does not prove that every parallel reduction uses the same addition structure. Without that contract, a sequential loop over fixed data is easier to control.

### 4.2. Multiply-Then-Add Differs from FMA

`Math.fma(a, b, c)` and `StrictMath.fma(a, b, c)` represent fused multiply-add: compute the product and sum mathematically exact, then round once to the result type. The ordinary expression `a * b + c` has a rounding step at multiplication and another at addition. [Math.fma](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#fma(double,double,double)).

Choose:

```text
d = 2^-27
a = 1 + d
b = 1 - d
c = -1
```

Algebraically, `a*b+c = -2^-54`. In the separate expression, the product `a*b` rounds to `1.0`, and subtracting `1.0` yields `+0.0`. FMA preserves the product's precision through the addition step and returns `-2^-54`.

Therefore, replacing separate expressions with FMA is an algorithmic change that can change results. Use FMA when it aligns with error goals; if bitwise reference outputs already exist, re-evaluate those reference outputs when making this change.

### 4.3. Data and Configuration Are Also Part of the Pipeline

For a finite calculation to be comparable across runs, specify at least:

1. Input data and its representation, including how it is parsed from files or strings.
2. Algorithm, operation order, `float`/`double` types, and cast locations.
3. Selected library methods, including whether FMA is used.
4. Partitioning, sum reduction, and shared-data management if running concurrently.
5. Comparison criteria, result storage format, and algorithm version.

If pseudorandom numbers are involved, specify the generator, seed, and sampling order. Fixing the seed alone while changing call counts or call order can still change all subsequent data. Likewise, `StrictMath` in the class name does not make `StrictMath.random()` a fixed input source.

## 5. Complete Runnable Program

Save as `ReproducibleMathLab.java`. The program uses Java 17+ with no external libraries.

```java
public final class ReproducibleMathLab {
    private ReproducibleMathLab() {
    }

    private static double sum(double[] values) {
        double total = 0.0;
        for (double value : values) {
            total += value;
        }
        return total;
    }

    private static double score(double[] input) {
        double total = 0.0;
        for (double x : input) {
            if (!Double.isFinite(x)) {
                throw new IllegalArgumentException("finite input required");
            }
            total += StrictMath.sin(x);
        }
        return total;
    }

    private static boolean sameRepresentation(double a, double b) {
        return Double.doubleToLongBits(a) == Double.doubleToLongBits(b);
    }

    public static void main(String[] args) {
        System.out.println("sin(1)=" + Double.toHexString(StrictMath.sin(1.0)));
        System.out.println("sqrtBits="
                + sameRepresentation(Math.sqrt(2.0), StrictMath.sqrt(2.0)));
        System.out.println("sumA=" + sum(new double[] {1e16, 1.0, -1e16}));
        System.out.println("sumB=" + sum(new double[] {1e16, -1e16, 1.0}));

        double delta = Math.scalb(1.0, -27);
        double a = 1.0 + delta;
        double b = 1.0 - delta;
        System.out.println("plain=" + Double.toHexString(a * b - 1.0));
        System.out.println("fma=" + Double.toHexString(StrictMath.fma(a, b, -1.0)));

        System.out.println("zeroNumeric=" + (+0.0 == -0.0));
        System.out.println("zeroBits=" + sameRepresentation(+0.0, -0.0));

        double[] input = {0.0, 0.5, 1.0};
        double first = score(input);
        double second = score(input);
        System.out.println("score=" + Double.toHexString(first));
        System.out.println("repeatBits=" + sameRepresentation(first, second));
    }
}
```

Compile and run from the directory containing the file:

```shell
javac -Xlint:all -Werror ReproducibleMathLab.java
java ReproducibleMathLab
```

Stdout:

```text
sin(1)=0x1.aed548f090ceep-1
sqrtBits=true
sumA=0.0
sumB=1.0
plain=0x0.0p0
fma=-0x1.0p-54
zeroNumeric=true
zeroBits=false
score=0x1.52264649747f3p0
repeatBits=true
```

How to read the output:

- `Double.toHexString` displays the binary value in hexadecimal: `p-54` means multiplied by `2^-54`. This display makes the actual `double` value clear.
- `sqrtBits=true` illustrates that both classes can share the same deterministic contract for a method.
- `sumA`/`sumB` demonstrate that changing addition order can alter the result even within the same run.
- `plain`/`fma` show two different rounding models.
- `score` uses `StrictMath.sin`, sums in a fixed order, and uses an input array that is not mutated during computation.
- `repeatBits=true` confirms that two runs of the method in this program produce the same representation. This local check alone is not proof across all JVMs; portability guarantees must rest on the specifications of the operations used.

`score` intentionally rejects NaN/infinity inputs so the example has a clear data domain. That is a policy of the example method, not a mandatory rule for every application.

## 6. Which Criterion Should Be Used to Compare Results?

### Comparing Values with `==`

`+0.0 == -0.0` is `true`, whereas `NaN == NaN` is `false`. Therefore, `==` is not an "all bits match" check. Zero's sign can also affect subsequent operations, such as `1.0 / -0.0` yielding negative infinity. [Double comparison contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html).

### Comparing Canonicalized-NaN Representations

The `sameRepresentation` method in the program uses `Double.doubleToLongBits`: it distinguishes the two zero signs and collapses all NaNs to a canonical representation. It fits criteria that treat all NaNs as one group while still caring about zero's sign.

If you need to distinguish NaN bit patterns, `Double.doubleToRawLongBits` preserves differences observable by the conversion. However, do not infer that operations with NaN will preserve all payload information across all platforms. Problems requiring exact reproducibility of special bit patterns need their own policy. [Double.doubleToLongBits](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html#doubleToLongBits(double)), [Double.doubleToRawLongBits](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html#doubleToRawLongBits(double)).

### Approximate Comparison Based on Problem Domain Requirements

If the goal is business tolerance or numerical error tolerance, you can use absolute error, relative error, or distance in ulps, depending on the data domain. ULP is a unit related to the spacing between adjacent floating-point values at the scale under consideration. Do not apply a single arbitrary threshold to every quantity.

Example of the **concept** for checking finite results:

```text
|actual - expected| <= absoluteTolerance
or
|actual - expected| <= relativeTolerance * max(|actual|, |expected|)
```

This is a guiding formula, not general-purpose test code. When implementing it, control overflow in subtraction/multiplication, handle NaN/infinity, define units, and choose thresholds based on requirements. Near zero, absolute error typically plays a clearer role; for large quantities, relative error may be more appropriate.

Two results falling within tolerance does not mean they are bitwise identical. Conversely, two bitwise identical results do not prove they are close to the true mathematical answer. Nor should you assume `StrictMath` is the "absolute ground truth" for grading every other algorithm.

## 7. Applying This to a Workflow Requiring Reproducibility

Suppose a simulation needs to compare results between a developer machine and CI:

1. Lock down test data in versioned files; do not pull data that changes with run time.
2. Lock down the valid domain and policies for NaN, infinity, and signed zero.
3. Use `StrictMath` for functions whose reproducible algorithmic contract is required.
4. Lock down calculation order; if running in parallel, lock down the reduction structure rather than only the thread count.
5. Record algorithm, input, and environment details so discrepancies can be investigated.
6. Run the same dataset on target environments and verify results against published criteria.

If you change the summation algorithm, switch to FMA, or change partitioning, treat that as a change capable of altering results. You may need to update reference outputs after evaluating numerical quality; do not tweak expected values just to make tests turn green.

## 8. Common Mistakes and Self-Check Exercises

| Easy-to-make misconception | How to double-check |
|---|---|
| Adding `strictfp` makes `Math.sin` reproducible on Java 17+ | Separate expression rules from library method contracts; `strictfp` no longer changes evaluation |
| `StrictMath` eliminates all error | `double` is still finite; see the addition-order example |
| `Math` always differs from `StrictMath` | No guarantee of difference; `sqrt` has a correctly rounded contract |
| `StrictMath` is always slower | Benchmark the exact method, JVM, and workload before concluding |
| Adding the same set of numbers always yields the same sum | Check addition order and reduction tree |
| Matching printed decimal strings is enough | Specify display precision and value comparison criteria |
| `strict` in the class name means the entire program is deterministic | Check inputs, random numbers, processing order, and shared data as well |

Practice:

1. Change the element order of `input` in the example and compare `score` in hex format. Not every permutation is required to produce a difference; what needs checking is whether the program still commits to the same calculation order.
2. Replace `StrictMath.sin` with `Math.sin` and run on your target environments. Record the observed results, then compare against the API contract; distinguish empirical observation from specification guarantees.
3. Add `Double.NaN` to the input and explain why `score` rejects that data.
4. Before storing results for a specific application, write one clear sentence: "how much error is acceptable" or "which rule governs representation comparison", along with the data domain. This sentence determines how to test and what level of reproducibility is genuinely needed.
