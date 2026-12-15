# Testing Primitive Patterns and Vector with Appropriate Java 27 Configuration

This lab combines two experimental mechanisms in Java 27 into a single data-processing pipeline: using primitive patterns to test and classify numeric values, and then using the Vector API to sum a `long` array across SIMD lanes. The goal is to understand how to compile and run them properly, handle non-matching elements and tails smaller than a vector, and compare the result against a scalar calculation.

The two features have different statuses:

| Feature | Status in JDK 27 | How to enable |
|---|---|---|
| Primitive Types in Patterns, `instanceof`, and `switch` — JEP 532 | Fifth preview language feature. Requires `--enable-preview` at compile and run time. | `--enable-preview` |
| Vector API — JEP 537 | Twelfth incubator module, module `jdk.incubator.vector`. | `--add-modules jdk.incubator.vector` |

Java 27 was released on 15-09-2026. However, on 11-11-2026, the Amber team announced that development of primitive patterns was halted: the sixth preview was withdrawn and the feature will be removed from JDK 28. Accordingly, the primitive patterns example below is strictly for lab use on JDK 27; do not use it as a foundation for new production code or binaries shared across releases. The Vector API remains an incubator and is also not yet a stable API to commit to long term. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) · [JEP 532](https://openjdk.org/jeps/532) · [Primitive patterns withdrawal announcement](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) · [JEP 537](https://openjdk.org/jeps/537).

## 1. Lab Goals and Data

We have an `Object[]` array receiving numeric data from multiple sources. Some elements are `Long`, while others are strings or `null`. The program must:

1. Accept only values that can match the primitive pattern `long`.
2. Classify each value as negative, less than 100, or 100 and above using a primitive pattern in `switch`.
3. Store valid values in a contiguous `long[]`.
4. Compute the sum using the Vector API.
5. Recompute using a scalar loop and verify both results match.

```text
Object[] from multiple sources
        |
        v
primitive instanceof long
        |
        +---- no match (String, null, ...)
        |          |
        |          +---- skipped per input rules
        |
        +---- matches, extract long value
                   |
                   v
             primitive switch
             negative / small / large
                   |
                   v
             contiguous long[]
                   |
          +--------+--------+
          |                 |
          v                 v
      Vector API        scalar loop
          |                 |
          +--------+--------+
                   |
                   v
             compare results
```

This is a lab on syntax and API usage. You cannot conclude that Vector is faster merely because the program runs correctly; performance also depends on CPU, JIT, data size, memory allocation, and warm-up.

## 2. Primitive Patterns in Java 27

JEP 532 extends pattern matching so primitive types can appear in pattern contexts. `instanceof` can test conversions between primitive types and reference types; `switch` can accept any primitive type as its selector; `case` labels can use primitive type patterns with `when` guards.

Example checking whether an `Object` value can convert exactly to `long`:

```java
static boolean isLongValue(Object candidate) {
    return candidate instanceof long value;
}
```

When the pattern matches, the variable `value` already has primitive type `long`. The check is not equivalent to a cast `(long) candidate`: a cast can throw an exception or lose information, whereas a primitive pattern testing conversion matches only when the conversion is exact according to JLS rules.

Primitive patterns also let you check whether a narrowing conversion is safe for a specific value:

```java
static Integer toIntIfExact(long value) {
    if (value instanceof int narrowed) {
        return narrowed;
    }
    return null;
}
```

`value instanceof int narrowed` matches only when the `long` value can be represented exactly as an `int`. If it falls outside `Integer.MIN_VALUE..Integer.MAX_VALUE`, the pattern does not match. This expresses the checking intent more clearly than casting and comparing back.

### Primitive Patterns vs. Wrapper Patterns

`candidate instanceof Long number` is a reference type pattern: the variable `number` has type `Long`. `candidate instanceof long number` is a primitive type pattern: the variable `number` has type `long`, meaning the value has been unboxed.

| Expression | Pattern variable type | Status |
|---|---|---|
| `value instanceof Long n` | `Long` | Stable since Java 16. |
| `value instanceof long n` | `long` | Preview in Java 27, JEP 532. |
| `switch (value) { case Long n -> ... }` | `Long` | Pattern switch stable since Java 21. |
| `switch (value) { case long n -> ... }` | `long` | Primitive pattern preview in Java 27. |

If you only need to test for a specific wrapper and extract its value, using a stable reference pattern is usually the better choice. Primitive patterns are useful in experimentation when directly expressing unboxing or checked numeric conversions.

## 3. `when` Guards in Primitive `switch`

A primitive selector can be classified using guarded patterns:

```java
static String classify(long value) {
    return switch (value) {
        case long n when n < 0L -> "negative";
        case long n when n < 100L -> "small";
        case long n -> "large";
    };
}
```

Each `case long n` introduces a pattern variable of type `long`. The `when` guard accepts a value only when the pattern matches and the guard expression evaluates to `true`. The final label has no guard and thus covers the remaining `long` values, making the switch expression exhaustive.

Label order matters. Two guarded labels do not automatically cause the latter to be dominated because the earlier guard can evaluate to `false`. Placing an unguarded pattern first can prevent subsequent patterns from ever being reached, causing the compiler to report a dominance error.

Primitive patterns also do not turn `null` into a primitive value. For a `switch` with a primitive selector, the value cannot be `null`; for a reference selector, handle `case null` or check for null before matching.

Java 27 documentation describes primitive patterns, safe casting, record patterns, and primitive `switch` at [Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html). The preview JLS describes testing conversions and dominance rules at [JLS 27 — Fifth Preview](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html).

## 4. The Vector API and the SIMD Model

The Vector API represents a sequence of lanes of the same primitive type. An operation such as `add` is applied simultaneously across corresponding lanes. This execution model is called SIMD — Single Instruction, Multiple Data.

For example, if a vector has four lanes:

```text
a = [ 10, 20, 30, 40 ]
b = [  1,  2,  3,  4 ]
        a.add(b)
      = [ 11, 22, 33, 44 ]
```

A single vector instruction can perform multiple lane-wise additions on supporting hardware. The Vector API does not spawn multiple Java threads; it leverages CPU vector registers and SIMD instructions. On platforms without specialized SIMD support, the program must still produce correct results, though it may not see performance gains.

Key concepts to understand:

- **Lane:** a single primitive element inside a vector.
- **Vector length:** the number of lanes in a vector.
- **Vector shape:** the size of the vector in bits.
- **Species:** a combination of element type and shape; determines how many lanes a vector holds.
- **Mask:** selects which lanes participate in an operation or load/store.
- **Preferred species:** the best-suited species recommended by the current runtime for that element type.

Do not hard-code assumptions that all CPUs have the same number of lanes. Obtain `LongVector.SPECIES_PREFERRED` or another appropriate species and use it consistently throughout the loop.

```java
private static final VectorSpecies<Long> SPECIES =
        LongVector.SPECIES_PREFERRED;
```

The Vector API Javadoc recommends querying the shape supported on the platform and keeping operations shape-invariant. Vectors participating in normal lane-wise operations must have the same species. [Java 27 `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) · [Java 27 `LongVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/LongVector.html).

## 5. Vector Summation and Tail Handling

Vectors have a fixed lane count. If the array length is not divisible by the lane count, the vector loop must not load past the end of the array. Two common approaches exist:

1. Run the vector loop over the portion of the array with full vectors, then process the remainder with a scalar loop.
2. Use a masked load to load only lanes within the valid range.

The example below uses the first approach for clarity of inspection:

```java
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

final class VectorSum {
    private static final VectorSpecies<Long> SPECIES =
            LongVector.SPECIES_PREFERRED;

    static long sum(long[] values, int length) {
        int upperBound = length - length % SPECIES.length();
        int i = 0;

        LongVector accumulator = LongVector.zero(SPECIES);

        for (; i < upperBound; i += SPECIES.length()) {
            LongVector chunk = LongVector.fromArray(SPECIES, values, i);
            accumulator = accumulator.add(chunk);
        }

        long total = accumulator.reduceLanes(VectorOperators.ADD);

        // Process remaining elements that do not fill a full vector.
        for (; i < length; i++) {
            total += values[i];
        }

        return total;
    }
}
```

`upperBound` is the largest multiple of `SPECIES.length()` not exceeding `length`. Therefore, every `LongVector.fromArray` call has enough valid lanes. After the vector loop, the tail containing fewer than one vector's worth of elements is summed in scalar form.

`reduceLanes(VectorOperators.ADD)` sums the lanes in the accumulator vector into a single `long` value. Then the scalar tail is added to the total. In this example, the data must lie within a range whose sum does not overflow `long`; vector addition does not automatically detect integer overflow.

If using masked loads, you can construct a mask from the array bounds and load the final vector without reading out of bounds. Regardless of the approach chosen, check array bounds and verify results against an independent scalar implementation.

## 6. Complete Integrated Lab

Create `PatternVectorLab.java`:

```java
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class PatternVectorLab {
    private static final VectorSpecies<Long> SPECIES =
            LongVector.SPECIES_PREFERRED;

    static String classify(long value) {
        return switch (value) {
            case long n when n < 0L -> "negative";
            case long n when n < 100L -> "small";
            case long n -> "large";
        };
    }

    static int collectLongValues(Object[] source, long[] destination) {
        int count = 0;

        for (Object candidate : source) {
            if (candidate instanceof long value) {
                destination[count++] = value;
                System.out.printf("%d -> %s%n", value, classify(value));
            }
        }

        return count;
    }

    static long sumScalar(long[] values, int length) {
        long total = 0L;
        for (int i = 0; i < length; i++) {
            total += values[i];
        }
        return total;
    }

    static long sumVector(long[] values, int length) {
        int upperBound = length - length % SPECIES.length();
        int i = 0;
        LongVector accumulator = LongVector.zero(SPECIES);

        for (; i < upperBound; i += SPECIES.length()) {
            LongVector chunk = LongVector.fromArray(SPECIES, values, i);
            accumulator = accumulator.add(chunk);
        }

        long total = accumulator.reduceLanes(VectorOperators.ADD);

        for (; i < length; i++) {
            total += values[i];
        }

        return total;
    }

    public static void main(String[] args) {
        Object[] rawValues = {
                Long.valueOf(12L),
                Long.valueOf(35L),
                Long.valueOf(-7L),
                Long.valueOf(128L),
                "not a number",
                null,
                Long.valueOf(9L)
        };

        long[] accepted = new long[rawValues.length];
        int count = collectLongValues(rawValues, accepted);

        long scalarResult = sumScalar(accepted, count);
        long vectorResult = sumVector(accepted, count);

        if (scalarResult != vectorResult) {
            throw new AssertionError(
                    "Mismatch: scalar=" + scalarResult
                            + ", vector=" + vectorResult);
        }

        System.out.println("Accepted values: " + count);
        System.out.println("Scalar sum: " + scalarResult);
        System.out.println("Vector sum: " + vectorResult);
        System.out.println("Species: " + SPECIES);
        System.out.println("Vector length: " + SPECIES.length());
    }
}
```

Classification results of the sample values:

| Value | Primitive `instanceof long` | Primitive `switch` |
|---:|---|---|
| `12` | Matches, extracts `long` | `small` |
| `35` | Matches, extracts `long` | `small` |
| `-7` | Matches, extracts `long` | `negative` |
| `128` | Matches, extracts `long` | `large` |
| `"not a number"` | Does not match | Does not call `classify` |
| `null` | Does not match | Does not call `classify` |
| `9` | Matches, extracts `long` | `small` |

The scalar and vector sums must match. The example data has few elements so it usually does not show SIMD performance gains; the objective here is to verify the processing pipeline and tail handling.

With the sample data, the program accepts 5 values and both computation methods return a sum of `177`.

## 7. Java 27 Compiler and Runtime Configuration

The two flags serve independent purposes:

- `--enable-preview` enables Java 27's primitive patterns preview.
- `--add-modules jdk.incubator.vector` resolves the incubator module containing the Vector API.

When a source file uses both, both flags must be supplied at compile time and runtime. Use `javac` and `java` from the same JDK 27:

```bash
# Verify the right JDK first.
java -version
javac -version

# Compile: preview language feature + incubator module.
javac --release 27 \
      --enable-preview \
      --add-modules jdk.incubator.vector \
      -d out \
      PatternVectorLab.java

# Run: enable preview and resolve the Vector API module.
java --enable-preview \
     --add-modules jdk.incubator.vector \
     -cp out \
     PatternVectorLab
```

`--release 27` tells the compiler to use Java 27 language rules, class file target, and APIs. `--enable-preview` must accompany `--release 27` when compiling. The runtime must also enable preview. `--add-modules` is needed at both compile and run time because `jdk.incubator.vector` is not resolved by default.

Because the source uses the primitive patterns preview, the generated class file carries the Java 27 preview marker (major version `71`, minor version `65535`). Only a Java 27 JVM with preview enabled can load that class file. A Java 26 or Java 28 JVM cannot use `--enable-preview` to unlock this preview binary. The Vector API alone does not produce a preview marker; the marker appears because the source uses primitive patterns.

If testing only primitive patterns, omit `--add-modules jdk.incubator.vector`. If testing only the Vector API, omit `--enable-preview` while keeping `--add-modules jdk.incubator.vector`. Do not confuse an incubator module with a preview feature: enabling one flag does not enable the other feature category.

For modular projects, declare the module dependency in `module-info.java`:

```java
module com.example.vectorlab {
    requires jdk.incubator.vector;
}
```

When compiling/running a module, `jdk.incubator.vector` must still be present in the module graph. For classpath projects without `module-info.java`, use `--add-modules` as shown above.

## 8. Checking Flags and Warnings

Because the Vector API is an incubator module, the compiler and runtime may emit warnings that the program uses an incubating module. This is an intentional signal informing users that the dependency is not yet stable. Do not suppress the warning and treat the API as stable.

Common situations:

| Symptom | Cause | Resolution |
|---|---|---|
| Compiler reports preview features are disabled | Missing `--enable-preview` or `--release 27` not used. | Use JDK 27 and pass both options when compiling. |
| Runtime reports preview features are not enabled | Compiled with preview, but the `java` command lacks the flag. | Add `--enable-preview` when running with JDK 27. |
| `package jdk.incubator.vector is not visible` or unresolved module | Missing `--add-modules jdk.incubator.vector`. | Pass the option at compile and run time, or declare `requires` in a named module. |
| `NoClassDefFoundError`/`ClassNotFoundException` related to Vector API | Runtime did not resolve the module or ran on a JDK without the module. | Verify `java -version`, module graph, and runtime flags. |
| Preview class does not run on another JDK | Preview class files are tied to the compiled release. | Recompile from source with the target JDK; do not reuse preview binaries across releases. |
| Vector code runs correctly but is no faster | Small array, CPU lacks suitable SIMD, JIT not warmed up, or overhead dominates. | Measure on realistic workloads, target CPUs, with warm-up and a scalar baseline. |

You can check that the module exists in the JDK:

```bash
java --list-modules | findstr jdk.incubator.vector
```

On Linux/macOS, use `grep` instead of `findstr`. A module being present in the JDK does not mean it is automatically resolved into the application module graph.

## 9. Measuring Performance Properly

Do not compare a single scalar run against a single vector run using `System.nanoTime()` and draw conclusions. The JVM needs warm-up; the JIT may recompile code; CPU frequency scaling, caches, and garbage collection cause variance.

A meaningful benchmark needs:

1. Sufficiently large data representative of real workloads.
2. Identical input data for scalar and vector paths.
3. Warm-up of both implementations prior to measurement.
4. Multiple iterations, reporting distributions/ranges rather than a single number.
5. Verification that outputs match.
6. Testing multiple array sizes, especially sizes smaller than one vector and sizes with a tail.
7. Running on the actual deployment CPU and JDK; checking supported vector species and SIMD hardware.
8. Using JMH or an appropriate benchmark harness instead of writing a naive timing loop.

The Vector API does not guarantee every operation will vectorize into a single instruction. Memory access, branching, data conversions, and reductions can affect results. If most time is spent in I/O or object allocation, replacing a scalar loop with a vector loop may not improve throughput.

The Java 27 Javadoc explicitly notes that the Vector API can run even on platforms without dedicated SIMD support, where performance benefits are not guaranteed. Current implementations are optimized primarily for Intel x64 with AVX2 or higher and ARM AArch64 with NEON. Check the CPU constraints of your deployment environment before selecting this API.

## 10. Distinguishing Preview and Incubator When Upgrading

The two experimental mechanisms have different lifecycles:

| Attribute | Primitive patterns — JEP 532 | Vector API — JEP 537 |
|---|---|---|
| Category | Preview language feature | Incubator module/API |
| Module | Java language; no extra module needed | `jdk.incubator.vector` |
| Primary flag | `--enable-preview` | `--add-modules jdk.incubator.vector` |
| Compile | JDK 27 + `--release 27 --enable-preview` | JDK 27 + `--add-modules jdk.incubator.vector` |
| Runtime | JDK 27 + `--enable-preview` | Resolve module via `--add-modules` |
| Class file | Preview-dependent class file tied to release | Using an incubator API does not by itself mark the class file as preview |
| Risk | Syntax/semantics can change; preview binaries are non-portable across releases | API/module can change or be removed; must recompile/retest against new JDKs |

As of 28-11-2026, primitive patterns are still present in JDK 27 as a fifth preview. However, the 11-11-2026 announcement stated that development was halted, the sixth-preview JEP was withdrawn, and the feature will be removed from JDK 28. Do not use primitive patterns in shared libraries or products that must upgrade through Java 28.

The Vector API continues as an incubator in JDK 27. Using the Vector API does not require `--enable-preview`; the module is resolved via `--add-modules`. Neither preview nor incubator features should be treated as stable API contracts for long-term production dependencies.

## 11. Stable Alternatives to Primitive Patterns

If you need code maintainable across future JDK releases, use stable reference type patterns and check conversions explicitly:

```java
static String classifyStable(Object value) {
    if (!(value instanceof Long number)) {
        return "unsupported";
    }

    if (number < 0L) {
        return "negative";
    }
    if (number < 100L) {
        return "small";
    }
    return "large";
}
```

`instanceof Long number` is a stable reference pattern; `--enable-preview` is not required. If inputs can be `Integer`, `Short`, or `Byte`, handle each wrapper according to your data contract or normalize at the ingestion boundary. Avoid unchecked numeric casts where information loss is possible.

For summation, a scalar loop is a stable fallback requiring no incubator module:

```java
static long sumStable(long[] values) {
    long total = 0L;
    for (long value : values) {
        total += value;
    }
    return total;
}
```

If a product requires API stability, use scalar code and finalized language features. Move to the Vector API only when the organization accepts the incubator dependency, benchmarks demonstrate real gains, and there is a plan to adapt as the module evolves.

## 12. Self-Check Exercises

1. Replace `Long` with `Integer` in one input element. Does the primitive pattern `instanceof long` match based on static type and testing conversion? Write a separate test with an `Integer`-typed variable to contrast with an `Object`-typed variable.
2. Add a `long` outside the `int` range. Use `value instanceof int narrowed` to determine whether it can be safely narrowed.
3. Add `Long.MIN_VALUE`, `Long.MAX_VALUE`, and a negative number to the data. Determine the sum range to avoid overflow.
4. Create arrays shorter than `SPECIES.length()`, equal to `SPECIES.length()`, and longer by one lane. Verify the tail is always processed.
5. Replace `LongVector.SPECIES_PREFERRED` with a fixed species if supported by your platform, then compare lane count and output; do not assume a fixed shape is portable.
6. Remove `--enable-preview` while keeping `--add-modules`, and observe the compile/run errors from primitive patterns.
7. Keep `--enable-preview` while removing `--add-modules`, and observe the Vector API resolution errors.
8. Compile the stable code in Section 11 without enabling preview and without adding the Vector module.
9. Benchmark scalar and vector sums on sufficiently large data using JMH, verify the results, and report the CPU/JDK.

## 13. Completion Checklist

- [ ] Distinguished primitive patterns from wrapper/reference patterns.
- [ ] Understood that testing conversions match only when the conversion is valid and exact.
- [ ] Used `when` guards and ensured `switch` is exhaustive without dominance errors.
- [ ] Noted that JEP 532 is a fifth preview in JDK 27 and has been announced as withdrawn from JDK 28.
- [ ] Used `--release 27 --enable-preview` when compiling primitive patterns.
- [ ] Used `--enable-preview` when running preview classes on JDK 27.
- [ ] Understood that the Vector API is an incubator module, not a preview feature.
- [ ] Added `--add-modules jdk.incubator.vector` at compile and runtime.
- [ ] Used `SPECIES_PREFERRED` rather than assuming a fixed lane count.
- [ ] Handled full vector chunks and scalar tail or safe masked loads.
- [ ] Compared vector results against a scalar reference.
- [ ] Checked value ranges to avoid overflow.
- [ ] Benchmarked with an appropriate harness on target hardware.
- [ ] Maintained a stable fallback for long-lived code.
- [ ] Avoided shipping preview/incubator dependencies as stable production APIs.

## Official References

- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JEP 532 — Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://openjdk.org/jeps/532)
- [Java SE 27 — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html)
- [Java SE 27 — Pattern Matching with `switch`](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html)
- [Java SE 27 — JLS Preview Specification for Primitive Patterns](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
- [Inside Java — Withdrawing the Primitive Patterns Preview Feature (11-11-2026)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [Java SE 27 — `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [Java SE 27 — `LongVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/LongVector.html)
- [JDK 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [JDK 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)

*Content updated: 28-11-2026. Primitive patterns are for experimentation with JDK 27 only and will be removed from JDK 28 per project announcement. The Vector API remains an incubator module; always maintain a stable scalar fallback and re-verify API status when upgrading the JDK.*
