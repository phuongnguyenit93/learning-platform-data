# Hands-on Practice with the Java 27 Incubator Module and API

Java 27 continues to provide the Vector API as the **Twelfth Incubator** under JEP 537, in the JDK module `jdk.incubator.vector` and package `jdk.incubator.vector`. The API expresses computations over multiple elements simultaneously using vectors with multiple lanes. The HotSpot JIT can compile these operations into SIMD instructions suited for the running CPU, such as AVX on x64 or NEON on AArch64. If the runtime cannot use vector instructions for a selected operation or shape, the API has a scalar implementation so the computation can still be performed.

This is an **incubator API**, not a stable Java SE API and not a preview feature. When using classpath applications, the module must be added via `--add-modules jdk.incubator.vector` at both compile and run time. Do not use `--enable-preview` to enable this module. JDK 27 continues the twelfth incubator round; JEP 537 introduces no significant implementation changes compared to recent prior rounds, though the API can still change or be withdrawn in a future release. [JEP 537](https://openjdk.org/jeps/537) · [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) · [Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).

## 1. What problem does the Vector API solve?

With a scalar loop, each iteration processes one element:

```java
for (int i = 0; i < a.length; i++) {
    c[i] = a[i] * b[i];
}
```

With the Vector API, a vector holds multiple values of the same primitive type. A `mul` operation applies multiplication across all corresponding lanes in a single Java expression:

```java
FloatVector va = FloatVector.fromArray(SPECIES, a, offset);
FloatVector vb = FloatVector.fromArray(SPECIES, b, offset);
FloatVector vc = va.mul(vb);
vc.intoArray(c, offset);
```

If the species has 8 lanes, a single `mul` represents 8 independent float multiplications. The runtime can map this operation into one or more CPU SIMD instructions. The actual number of lanes depends on the element type and vector shape chosen on the platform.

The Vector API is useful for workloads with many independent arithmetic operations over arrays or contiguous data, such as image processing, signal processing, matrices, simulations, statistics, and certain scientific computations. The API does not automatically turn every Java loop into vectors; the programmer expresses computations in terms of vectors so the JIT can optimize them.

### Core concepts

| Concept | Meaning | Commonly used API |
|---|---|---|
| **Lane** | A slot holding one primitive value inside a vector. | `Vector.length()`, `lane(i)` |
| **Element type** | Data type of each lane: `byte`, `short`, `int`, `long`, `float`, or `double`. | `IntVector`, `FloatVector`, `DoubleVector`... |
| **Vector shape** | Size of the vector in bits, e.g., 128, 256, or 512 bits. | `VectorShape` |
| **Vector species** | Combination of element type and shape; defines the vector type and lane count. | `VectorSpecies`, `FloatVector.SPECIES_PREFERRED` |
| **Lane-wise operation** | An operation applied independently to each pair of corresponding lanes. | `add`, `sub`, `mul`, `div`, `compare` |
| **Vector mask** | A set of boolean flags specifying which lanes are read, written, or participate in an operation. | `VectorMask`, `indexInRange` |
| **Vector shuffle** | Rearranges or moves lanes between vectors. | `VectorShuffle`, `rearrange`, `slice` |
| **Reduction** | Combines multiple lanes into a single scalar value. | `reduceLanes(VectorOperators.ADD)` |

A vector with element type `float` and a 256-bit shape contains 8 lanes because each float takes 32 bits. Never assume every CPU supports every shape. Start with the runtime-recommended species rather than hard-coding `SPECIES_512` or a specific hardware width.

## 2. Choosing a species suited to the running machine

`VectorSpecies<E>` manages vectors that share the same element type and shape. For each vector type, the API provides the `SPECIES_PREFERRED` constant. For example:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` selects the species with the preferred vector size on the current platform. `SPECIES.length()` returns the number of lanes of that vector. This selection approach lets code adapt to CPUs with different vector widths without manually detecting AVX, NEON, or SVE.

The API also provides fixed species such as `SPECIES_128`, `SPECIES_256`, `SPECIES_512`, and `SPECIES_MAX`. Choose a fixed shape only when the algorithm or data protocol truly requires it and support has been verified across all target environments. If a shape is not supported by hardware, the runtime may fall back to a scalar implementation; choosing a wider vector does not automatically make a program faster.

The Javadoc recommends storing species in local variables, parameters, or `static final` fields. Avoid storing vector, mask, or species objects in ordinary fields or array elements unnecessarily; although semantically valid, doing so can hinder JIT optimizations.

## 3. Enabling the incubator module on the classpath

Suppose the source file is `src/VectorMultiply.java` and the class declares no package. Use JDK 27's `javac` to compile:

```bash
javac --release 27 --add-modules jdk.incubator.vector -d out src/VectorMultiply.java
```

When running, the module must be added to the resolved module set:

```bash
java --add-modules jdk.incubator.vector -cp out VectorMultiply
```

`--add-modules` instructs the module system to resolve the incubator module so code on the classpath can read the `jdk.incubator.vector` package. Omitting this flag may cause the program to fail to find the module or package at compile/run time.

The compiler and launcher may print a warning indicating an incubating module is in use, such as `using incubating module(s): jdk.incubator.vector`. This is an API status warning, not a compilation error. Do not suppress the warning merely to hide the risk of depending on an unstable API.

The following two mechanisms serve different purposes:

| Mechanism | Used for | Flags to remember |
|---|---|---|
| Preview feature | Preview language or API features in a specific release. | `--enable-preview` at compile and run time, with the matching JDK release. |
| Incubator module | Experimental APIs packaged as a separate JDK module. | `--add-modules jdk.incubator.vector` when the module is not yet resolved; a module descriptor can declare `requires`. |

The Java 27 Vector API belongs to the second group. `--enable-preview` does not replace `--add-modules` and does not turn an incubator module into a stable API.

## 4. Declaring the dependency in modular applications

If the application uses the Java Platform Module System, declare the incubator module in `module-info.java`:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Example source structure:

```text
src/
└── com.example.vectorapp/
    ├── module-info.java
    └── com/example/vectorapp/VectorMultiply.java
```

Compile the module:

```bash
javac --release 27 --module-source-path src -d out -m com.example.vectorapp
```

Run the module:

```bash
java --module-path out -m com.example.vectorapp/com.example.vectorapp.VectorMultiply
```

When the application module declares `requires jdk.incubator.vector`, the module system resolves that dependency via the module graph. You do not need to add `--add-modules` for a dependency already declared in the module descriptor. If the application exports a public API referencing types like `Vector`, `FloatVector`, or `VectorSpecies`, the incubator dependency becomes part of the application's public contract; keep incubator types internal to the implementation whenever possible to minimize impact on consuming modules.

## 5. Practice: multiplying two float arrays with the Vector API

This exercise uses two input arrays of the same size and writes the result into a third array. The vector loop processes full blocks; the scalar loop handles leftover elements.

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Arrays must have the same length");
        }

        int upperBound = SPECIES.loopBound(a.length);
        int i = 0;

        // Each iteration processes one full vector.
        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            FloatVector vc = va.mul(vb);
            vc.intoArray(result, i);
        }

        // Handle remaining elements that do not fill a full vector.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    public static void main(String[] args) {
        float[] a = {1.0f, 2.0f, 3.0f, 4.0f, 5.0f};
        float[] b = {2.0f, 3.0f, 4.0f, 5.0f, 6.0f};
        float[] result = new float[a.length];

        multiply(a, b, result);

        System.out.println("lanes per vector: " + SPECIES.length());
        System.out.println(Arrays.toString(result));
    }
}
```

`SPECIES.loopBound(a.length)` returns the largest index not exceeding the array length that is a multiple of the lane count. Consequently, every call to `fromArray` and `intoArray` in the vector loop accesses a full complement of elements. The final scalar loop handles the tail whose length is less than `SPECIES.length()`.

The example can be run with JDK 27 using the two commands from the classpath section. If `SPECIES.length()` exceeds the number of elements in the array, the vector loop does not run and all data is processed by the scalar loop. If the array length is a multiple of the lane count, the scalar loop has no elements to process.

## 6. Handling the tail with `VectorMask`

Instead of a separate scalar loop, a mask can be used to mark the lanes within array bounds. `VectorSpecies.indexInRange(offset, limit)` creates a mask with valid lanes enabled and out-of-bounds lanes disabled.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

static void multiplyMasked(float[] a, float[] b, float[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Arrays must have the same length");
    }

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.mul(vb).intoArray(result, i, mask);
    }
}
```

When loading, lanes not set in the mask receive the type's default value (`0.0f` for float). When storing, unset lanes are not written to the array. Lanes excluded by the mask do not need valid indices in the array, so the final chunk does not read or write out of bounds.

The masked loop style is concise and useful when each block has its own conditions. However, the Javadoc notes that creating and passing a mask on every iteration may not achieve optimal performance on large arrays. For simple operations over contiguous data, using `loopBound` plus a scalar tail is typically a good starting point for benchmarking.

## 7. Reduction practice: computing dot product

Another example is the dot product: multiplying pairs of elements and summing the products. Multiplication is vectorized; `reduceLanes(ADD)` combines the lanes into a single scalar value.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

static float dot(float[] a, float[] b) {
    if (a.length != b.length) {
        throw new IllegalArgumentException("Arrays must have the same length");
    }

    int upperBound = SPECIES.loopBound(a.length);
    int i = 0;
    FloatVector partial = FloatVector.zero(SPECIES);

    for (; i < upperBound; i += SPECIES.length()) {
        FloatVector va = FloatVector.fromArray(SPECIES, a, i);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
        partial = partial.add(va.mul(vb));
    }

    float sum = partial.reduceLanes(VectorOperators.ADD);

    for (; i < a.length; i++) {
        sum += a[i] * b[i];
    }

    return sum;
}
```

`reduceLanes(VectorOperators.ADD)` sums the lanes in the vector into a scalar. For floating-point numbers, the order of addition may differ from a sequential scalar loop; float addition is not strictly associative due to rounding. Therefore, the vector dot product result may differ by a few ULPs (units in the last place) from the scalar version even though both are correct for their respective evaluation order. When testing, use an error tolerance suited to the data domain and business requirements, rather than defaulting to `==` comparisons.

## 8. Operations, masks, and shuffles

The Vector API provides the following primary operation groups:

- **Arithmetic:** `add`, `sub`, `mul`, `div`, `min`, `max`, `abs`, and vector-type-specific operations.
- **Comparison:** `compare(VectorOperators.LT, other)` returns a `VectorMask` representing per-lane conditions.
- **Masked operation:** mask-accepting overloads act only on selected lanes; `blend` picks data between two vectors or replaces selected lanes with a scalar.
- **Reduction:** `reduceLanes` combines lanes using operators such as `ADD`, `MUL`, `MIN`, `MAX`.
- **Conversion and reinterpretation:** converts lane types or reinterprets data under a different lane type; requires checking `part`, shape, and potential loss of information.
- **Shuffle and cross-lane:** rearranges or moves lanes when an algorithm requires data not located at corresponding indices.

Example creating a mask for negative lanes and replacing them with `0.0f`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

FloatVector values = FloatVector.fromArray(SPECIES, input, offset);
VectorMask<Float> negative = values.compare(VectorOperators.LT, 0.0f);
FloatVector nonNegative = values.blend(0.0f, negative);
```

This is a lane-wise operation. When writing results back to an array, you still need bounds handling via a `loopBound` loop or an appropriate mask.

## 9. Portability, fallback, and performance limitations

The Vector API aims for Java source-level portability: code picks a species suited to the runtime without manually branching for each CPU instruction set. However, portability does not mean every machine produces the same machine code or achieves the same performance.

- The runtime must support and be able to compile the vector operation to hardware instructions. Otherwise, a scalar implementation is used.
- Fixed shapes may not be supported by the CPU. Use `SPECIES_PREFERRED` when there is no clear reason to fix a shape.
- Vectorization pays off when data is sufficiently large, access is sequential, and computation is substantial relative to load/store and orchestration overhead.
- For small arrays, vector branches, bounds checks, and value creation costs can make the scalar version faster.
- Some float/double reductions change evaluation order and can introduce rounding differences.
- Vector, mask, shuffle, and species are value-based types. Avoid using `==` to compare contents; do not use them as monitors or rely on object identity.
- Do not assume each Java operation corresponds to exactly one CPU instruction. The JIT may fuse, split, or fall back to scalar depending on architecture and optimization state.

Do not infer performance solely from lane count. Measure with realistic data and workloads, on each key CPU type, after the JVM has warmed up. Use JMH or a proper benchmark harness to compare scalar and vector versions; avoid measuring once with `System.nanoTime()` and jumping to conclusions. Track throughput, latency, allocation, CPU utilization, and result accuracy.

## 10. Common errors and troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `package jdk.incubator.vector does not exist` | Incubator module was not resolved at compile time. | Add `--add-modules jdk.incubator.vector` or declare `requires jdk.incubator.vector` in the module descriptor. |
| `NoClassDefFoundError` or module readability error at runtime | Launcher did not resolve the incubator module for the classpath app. | Add `--add-modules jdk.incubator.vector` at runtime; for named modules, verify `requires`. |
| Incubating module warning | Compiler/launcher warns that an experimental API is used. | This is a status warning; document the risk and monitor release changes. |
| `IndexOutOfBoundsException` in `fromArray` or `intoArray` | Vector loop reads/writes full lanes when trailing elements do not form a complete vector. | Use `loopBound` with a scalar tail, or use an `indexInRange` mask. |
| Species mismatch | Two vectors have different element types, shapes, or lane counts. | Use the same species for vectors in an operation; verify with `check(species)` when needed. |
| No faster than scalar | Small arrays, memory-bound, unsupported shape, or JIT not warmed up. | Re-measure on representative workloads; use the preferred species and compare against an optimized scalar baseline. |
| Reduction result differs from scalar version | Lane addition/multiplication order differs and rounds float/double differently. | Define acceptable error tolerance; choose numerical algorithms matching precision requirements. |
| Unstable performance when storing vectors in fields/arrays | Relying on identity or hindering optimization of value-based vector objects. | Keep vectors in locals/parameters; store only species in `static final` when needed. |

## 11. Java 26 and Java 27 compatibility

The Vector API has appeared across multiple releases while remaining in incubation: Java 26 is the eleventh round (JEP 529), and Java 27 is the twelfth round (JEP 537). The module and package remain named `jdk.incubator.vector`. JDK 27 does not promote this API to a Java SE API, does not remove the module resolution requirement, and does not require the preview flag.

When upgrading from JDK 26 to JDK 27:

1. Switch the compile/runtime target to JDK 27 if the application is adopting JDK 27.
2. Keep `--add-modules jdk.incubator.vector` for classpath apps or keep `requires jdk.incubator.vector` in the module descriptor.
3. Re-read the JDK 27 Javadoc to confirm API signatures and behavior.
4. Recompile and run benchmarks on target CPUs; do not carry over performance conclusions from older JDKs/CPUs to the new runtime.
5. Isolate Vector API–dependent code so it is easy to adapt when the incubator API changes or is replaced in a future release.

Because this is an incubator API, public libraries should avoid exposing direct dependencies on `Vector`, `FloatVector`, or `VectorSpecies` if they cannot control the JDK of all consuming applications. A practical design accepts/returns stable Java types like `float[]`, `double[]`, or domain types, while keeping vectorization inside an internal implementation.

## 12. Pre-use checklist

- [ ] Confirmed JDK 27 and Vector API status as Twelfth Incubator.
- [ ] Distinguished incubator modules from preview features; did not use `--enable-preview` to enable the Vector API.
- [ ] Classpath applications pass `--add-modules jdk.incubator.vector` at both compile and run time.
- [ ] Modular applications declare `requires jdk.incubator.vector`.
- [ ] Used `SPECIES_PREFERRED` or verified fixed-shape support on target CPUs.
- [ ] Handled the tail using `loopBound` plus scalar tail or `VectorMask`.
- [ ] Vectors participating in the same operation have compatible species.
- [ ] Avoided relying on object identity of vector, mask, shuffle, and species.
- [ ] Checked rounding error when using float/double reductions.
- [ ] Measured performance with representative workloads and compared against a scalar baseline.
- [ ] Isolated incubator API usage so it can be updated if future JDK releases change it.

## Official references

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [JDK 27 Significant Changes — Vector API](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Java SE 27 — Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html)
- [Java SE 27 — Package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Java SE 27 — `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [Java SE 27 — `FloatVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [Java SE 27 — `VectorSpecies`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [Java SE 27 — `VectorMask`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html)
- [The `javac` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Java 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)

*Content updated: 27-11-2026. The Vector API remains an incubator module in JDK 27; check the target JDK's Javadoc and run benchmarks on deployment CPUs before committing to a long-term dependency.*
