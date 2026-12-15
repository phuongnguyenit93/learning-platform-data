# Tenth Incubator Status of the Vector API in JDK 25

The **Vector API** allows writing operations across multiple elements simultaneously using the **SIMD (Single Instruction, Multiple Data)** model. Instead of describing an addition only element by element, Java code describes an addition over a vector consisting of multiple lanes; the JIT can compile that operation into vector instructions suitable for the running CPU.

In JDK 25, the Vector API enters its **tenth incubator** via **JEP 508**. This is an experimental API in the separate module `jdk.incubator.vector`, not a preview feature and not yet a stable Java SE API. Currently, JDK 27 has continued with the twelfth incubator via JEP 537; the API is still incubating. Therefore, when learning the state of JDK 25, it is necessary to understand both the historical milestone JEP 508 and the latest status so as not to confuse an incubator API with a standardized API.

This lesson belongs to the **Vector API** chapter of the **Java 25** module (`JAVA_VERSION_JAVA25`), following the topic **“Tenth Incubator Status of the Vector API in JDK 25”**. The content explains the meaning of incubator, the progression from JDK 16 to JDK 27, how to enable the module and verify a current SIMD example, hardware limitations, numerical correctness, and how to evaluate performance. The examples use APIs that still exist in JDK 25 and JDK 27; older API forms that changed across previous incubator rounds are not used.

## 1. What problem does SIMD solve?

Many programs process a dataset by repeating the same operation on each element:

```java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
```

This is the scalar style: each loop iteration processes one pair of elements. With SIMD, the CPU can execute one operation across multiple lanes in a single vector instruction. For example, a 256-bit vector can hold eight 32-bit `float` values; a vector addition can add eight pairs of elements in the same SIMD operation.

```text
Scalar:
  a[0] + b[0] -> result[0]
  a[1] + b[1] -> result[1]
  a[2] + b[2] -> result[2]
  a[3] + b[3] -> result[3]

SIMD vector:
  [a0, a1, a2, a3] + [b0, b1, b2, b3]
                |
                v
  [a0+b0, a1+b1, a2+b2, a3+b3]
```

SIMD exploits **data parallelism within a single execution thread**. It differs from creating multiple threads to process multiple requests or independent tasks. The Vector API also does not automatically split work into threads; the developer still decides the loop structure and how data is partitioned.

Types of workloads that can benefit:

- Image, audio, and digital signal processing.
- Matrix, vector, statistical calculations, and numerical simulations.
- Computations over large arrays applying the same operation to each element.
- Certain data processing steps, similarity search, and numerical algorithms.

SIMD is generally less useful for code that mainly waits on database/network I/O, business logic with many heterogeneous branches, or datasets too small to offset processing overhead. Measure the actual workload before deciding.

## 2. What is the Vector API and how does it differ from auto-vectorization?

HotSpot JIT already has **auto-vectorization** capabilities: the compiler can recognize certain scalar loops and automatically transform them into vector instructions. However, recognition depends on loop shape, data types, dependencies between operations, conditional branches, and compiler version.

The Vector API lets developers express lane-wise operations explicitly:

| Approach | Who describes SIMD? | Characteristics |
| --- | --- | --- |
| Scalar loop | Developer writes element-by-element operations; JIT detects automatically | Simple code, JIT can auto-vectorize some loops |
| Vector API | Developer describes vectors, lanes, masks, and operations | More control over SIMD operations, but requires managing tail and shape |
| Native SIMD via JNI/FFM | Developer or library writes native code | Deep hardware control, at the cost of integration effort and portability |

The Vector API does not guarantee being faster than every scalar loop. The JIT may already vectorize the scalar loop; a loop bound by memory bandwidth may also not get faster when switched to SIMD. Benchmark both the scalar baseline and the vector implementation.

## 3. Meaning of the tenth incubator status in JDK 25

JEP 508 places the Vector API into its **tenth incubator** in JDK 25. Incubator means the API is provided for the community to experiment, evaluate, and give feedback while the design can still change.

| Status | Meaning |
| --- | --- |
| Incubator module | API resides in a separate module and must be explicitly resolved; may change or be removed in a later JDK release |
| Preview feature | API/language feature released for experimentation under the preview mechanism; typically enabled with `--enable-preview` |
| Standard API | API has been standardized in Java SE; no longer requires incubator/preview mechanisms to use |

The Vector API in JDK 25 belongs to the first row. **Do not use `--enable-preview` to enable the Vector API.** The right way to use it is to add the `jdk.incubator.vector` module via `--add-modules` at compile/run time, or declare `requires` in `module-info.java` if the application uses named modules.

JDK 25 is a Java LTS release, but that does not make every bundled API a stable API. The Vector API remains an incubator in JDK 25 and should be evaluated as a dependency carrying API change risk.

## 4. History of incubator rounds

The Vector API was first released in JDK 16 and continued through subsequent releases:

| JDK | JEP | Incubator round |
| --- | --- | ---: |
| 16 | JEP 338 | 1 |
| 17 | JEP 414 | 2 |
| 18 | JEP 417 | 3 |
| 19 | JEP 426 | 4 |
| 20 | JEP 438 | 5 |
| 21 | JEP 448 | 6 |
| 22 | JEP 460 | 7 |
| 23 | JEP 469 | 8 |
| 24 | JEP 489 | 9 |
| 25 | JEP 508 | **10** |
| 26 | JEP 529 | 11 |
| 27 | JEP 537 | 12 |

Therefore, the title “tenth incubator” accurately describes the state of JDK 25. When deploying on a newer JDK, read the JEP and documentation for that exact release; do not assume the tenth round is still the latest status.

## 5. Latest status: JDK 27 is still an incubator

According to the release notes of JDK 27 released on 15/09/2026, the Vector API continues as the **Twelfth Incubator** under JEP 537. The current module remains `jdk.incubator.vector`. JDK 26 before it was the Eleventh Incubator under JEP 529.

This has three practical implications:

1. **Not yet a standard API:** the Vector API should not be presented as part of the stable Java SE API.
2. **Need to track changes across JDKs:** code using incubator APIs may require modifications when upgrading JDKs.
3. **Should not be exposed as a long-term public contract:** if a public library exposes types such as `Vector`, `VectorSpecies`, or `VectorMask`, library users become coupled to an incubator API.

JEP 537 continues incubating while waiting for required capabilities from Project Valhalla. The goal is to align vector representation with value classes/value objects before advancing to preview status. Continuing to incubate does not mean the API cannot run; it means the design and stability are still being refined.

JDK 27 does not significantly change the Vector API programming model compared to JDK 25. Thus, the basic examples in this lesson still illustrate usage in both releases, though they must be compiled and run with the right target JDK.

## 6. Module and how to enable the Vector API

The Vector API resides in the module:

```text
jdk.incubator.vector
```

This module is not automatically resolved in every application. For standard classpath applications, add the module at both compile time and run time.

Compile with JDK 25:

```bash
javac --release 25 \
  --add-modules jdk.incubator.vector \
  -d out \
  src/VectorAdd.java
```

Run with JDK 25:

```bash
java --add-modules jdk.incubator.vector \
  -cp out \
  VectorAdd
```

With JDK 27, replace the release/compiler with JDK 27:

```bash
javac --release 27 \
  --add-modules jdk.incubator.vector \
  -d out \
  src/VectorAdd.java

java --add-modules jdk.incubator.vector \
  -cp out \
  VectorAdd
```

Do not add `--enable-preview` just because the module contains the word `incubator`. Preview and incubator are two different mechanisms.

### Applications using named modules

In `module-info.java`, declare the dependency:

```java
module com.example.simd {
    requires jdk.incubator.vector;
}
```

When the module is declared with `requires`, the module system knows the application depends on the Vector API. With build tools, ensure both compiler and JVM runtime resolve this module; configuration for tests, integration tests, and packaged applications must be consistent.

At startup, the JDK may print a warning stating that the program is using an incubating module. This is an API status warning, not a compile/runtime error.

## 7. Core concepts: Vector, lane, species, and shape

A vector is a sequence with a fixed number of lanes. Each lane holds a value of the same element type.

| Concept | Meaning |
| --- | --- |
| Vector | A vector value consisting of multiple lanes |
| Lane | A scalar element within a vector |
| Element type | Primitive type of a lane: byte, short, int, long, float, or double |
| Vector shape | Vector size in bits, for example 128, 256, or 512 bits if supported by the platform |
| VectorSpecies | Combines element type and shape; determines the lane count and vector type |
| VectorMask | Mask indicating which lanes participate in an operation |
| VectorShuffle | Rule for selecting and rearranging lanes from one or more vectors |

Examples:

- `FloatVector.SPECIES_128` has 128 bits; with 32-bit `float` lanes, it has 4 lanes.
- `FloatVector.SPECIES_256` has 256 bits; with `float` lanes, it has 8 lanes.
- `IntVector.SPECIES_512` has 512 bits; with 32-bit `int` lanes, it has 16 lanes.

Not every CPU supports every shape. Use `SPECIES_PREFERRED` so the runtime selects a suitable shape on the current platform instead of hard-coding 256/512 bits.

## 8. Current example: adding two float arrays

The following example uses the `FloatVector` API available in JDK 25 and JDK 27. The vector loop processes full blocks; remaining elements at the end of the array are handled by a scalar loop.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorAdd {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void add(float[] left, float[] right, float[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int upperBound = SPECIES.loopBound(left.length);
        int i = 0;

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector a = FloatVector.fromArray(SPECIES, left, i);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        // Handle the tail that does not fill a whole vector.
        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }
    }

    public static void main(String[] args) {
        float[] left = {1, 2, 3, 4, 5, 6, 7};
        float[] right = {10, 20, 30, 40, 50, 60, 70};
        float[] result = new float[left.length];

        add(left, right, result);
        System.out.println(java.util.Arrays.toString(result));
    }
}
```

Expected output:

```text
[11.0, 22.0, 33.0, 44.0, 55.0, 66.0, 77.0]
```

### Why use SPECIES_PREFERRED and loopBound?

- `SPECIES_PREFERRED` queries the shape suitable for the running platform.
- `SPECIES.length()` returns the lane count of the vector.
- `SPECIES.loopBound(length)` returns the largest bound so the loop only processes full-lane blocks.
- The scalar tail processes remaining elements without reading or writing out of array bounds.

Do not assume the lane count is always 4, 8, or 16. A valid shape on another platform may have a different size than on the development machine.

## 9. Using a mask when you want to handle the tail in the same loop

Another approach is to use `VectorMask` to enable only lanes within array bounds:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

final class MaskedVectorAdd {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void add(float[] left, float[] right, float[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < left.length; i += SPECIES.length()) {
            VectorMask<Float> mask =
                    SPECIES.indexInRange(i, left.length);

            FloatVector a = FloatVector.fromArray(SPECIES, left, i, mask);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i, mask);
            a.add(b).intoArray(result, i, mask);
        }
    }
}
```

The mask protects the trailing lanes that have no corresponding elements. Depending on the workload and hardware, a masked loop may not be as fast as an unmasked vector loop plus a scalar tail. Benchmark both approaches on real data.

## 10. Operations and capabilities of the API

The Vector API provides several groups of operations:

| Group | Members | Purpose |
| --- | --- | --- |
| Arithmetic | `add`, `sub`, `mul`, `div`, `min`, `max` | Lane-wise arithmetic operations |
| Comparison | `compare` and `VectorMask` | Compare each lane |
| Selection | `blend` | Select values according to a mask |
| Reduction | `reduceLanes` | Combine lanes into a single result |
| Rearrangement | `VectorShuffle`, `rearrange`, `slice`, `unslice` | Move or rearrange lanes |
| Conversion | `convert`, `castShape` | Convert element type or shape |
| Memory | `fromArray`, `intoArray`, MemorySegment overloads | Read/write vectors from memory regions |

Example of comparison and mask:

```java
FloatVector values = FloatVector.fromArray(SPECIES, input, 0);
VectorMask<Float> positive = values.compare(
        jdk.incubator.vector.VectorOperators.GT, 0.0f);

FloatVector zeros = FloatVector.broadcast(SPECIES, 0.0f);
FloatVector selected = zeros.blend(values, positive);
```

This snippet illustrates keeping positive lanes and replacing the remaining lanes with zero. When using masks, understand clearly that masked-out lanes do not perform the corresponding operation and the resulting value of skipped lanes depends on the operation type.

## 11. Hardware compatibility and fallback

The Vector API is designed to leverage SIMD instructions when supported by the CPU and JIT. Commonly optimized platforms include:

- Intel/AMD x64 with vector instruction sets such as AVX2 and AVX-512 depending on CPU/JDK.
- 64-bit ARM with NEON; exact instruction support depends on runtime and platform.

Do not infer that a CPU supports AVX-512 just because the application runs on x64. Nor should you infer that every operation has a corresponding hardware instruction.

The JDK has default scalar implementations for operations if the runtime cannot compile them into suitable vector instructions. This allows code to run correctly on platforms without the necessary SIMD support, though there may be no performance benefit.

Therefore:

1. Choose `SPECIES_PREFERRED` instead of hard-coding a shape.
2. Use shape-invariant operations when possible to improve portability.
3. Verify target CPU, JDK vendor/build, and runtime flags in benchmarks.
4. Do not treat a vector API name as proof that the CPU executed a specific SIMD instruction.

## 12. Numerical correctness and limitations to know

Vectorization can change the order of execution of operations, especially for floating-point reductions. Floating-point addition is not strictly associative due to rounding:

\[
(a+b)+c \ne a+(b+c)
\]

Therefore, `reduceLanes(ADD)` can produce a result differing by a few bits from a sequential scalar addition loop. For numerical algorithms, determine the tolerance, error budget, and reproducibility requirements before converting to vectors.

Points to check:

- **Tail handling:** do not read or write outside array bounds.
- **Overflow:** integer arithmetic is still subject to the overflow rules of primitive types.
- **Floating-point rounding:** reduction order and fused multiply-add can affect results.
- **NaN and signed zero:** confirm semantics match the algorithm.
- **Mask correctness:** skipped lanes must not be mistakenly used in results.
- **Memory bandwidth:** if the workload is memory-bound, SIMD may not improve performance much.
- **Small inputs:** loop, dispatch, and vector processing overhead may outweigh benefits.

Vectors and helpers such as `VectorMask` and `VectorShuffle` are value-based types. Do not rely on object identity, do not use `==` to compare vector values, and do not synchronize on vector instances. Use `equals` or lane-wise comparisons depending on your goal.

## 13. When should you consider the Vector API?

| Scenario | Recommendation |
| --- | --- |
| Arithmetic loop over large arrays is a measured hot path | Worth trying the Vector API |
| Image/audio processing or repeated lane-wise operations | May be suitable |
| JIT fails to auto-vectorize an important loop | Vector API can help express SIMD explicitly |
| Workload mainly waits on database/network | Prioritize addressing I/O/dependency latency |
| Very small arrays or infrequent operations | Scalar code is usually simpler |
| Code with many branches or cross-iteration dependencies | Hard to exploit SIMD; redesign or keep scalar |
| Public library requiring API stability across JDKs | Carefully weigh incubator risk |

A practical rule: **measure scalar first, check JIT auto-vectorization, then try the Vector API**. Do not rewrite an entire codebase with the Vector API just because one microbenchmark shows one loop is faster.

## 14. Benchmarking and performance verification

A useful benchmark should compare at least:

1. An easy-to-read scalar implementation.
2. The scalar implementation after JIT warm-up (to give JIT a chance to auto-vectorize).
3. The Vector API implementation with preferred species.
4. If appropriate, the masked tail version and the scalar tail version.

Use JMH or a controlled benchmark harness; avoid measuring a simple `System.nanoTime` loop and drawing conclusions. Requirements:

- Warm up long enough for the JIT to compile hot methods.
- Multiple forks/iterations and representative input sizes.
- Keep the same CPU, OS, JDK build, power mode, and runtime flags.
- Consume outputs to avoid dead-code elimination.
- Measure multiple data sizes, not just a single array size.
- Track throughput, latency, allocation, and CPU utilization.
- Verify numerical results between scalar and vector within defined tolerance.

If machine code confirmation is needed, use profiling/disassembly tools appropriate for the JDK and platform. Do not rely on code calling `FloatVector.add` to conclude with certainty that the compiler emitted a specific instruction.

## 15. Managing risk while the API is still incubating

Before introducing the Vector API into an application component:

- Confine usage to an internal package/module.
- Avoid exposing Vector API types in public method signatures if library consumers do not control the JDK.
- Provide an easily testable scalar fallback to keep a runnable path on unsuitable platforms.
- Pin the JDK vendor/build in CI and test JDK upgrades early.
- Track new Vector API JEPs in each release.
- Be prepared to update source/build flags if the API changes or the module is removed.
- Record benchmarks and correctness tests for each important target CPU.

Incubator does not mean the API is guaranteed to be removed; it means developers must accept the risk that the design may still change. Evaluate risk against measured performance gains and the organization's control over the JDK runtime.

## 16. Lab exercise: checking status and running the Vector API on JDK 25

### Objective

Confirm that the Vector API in JDK 25 is the tenth incubator module, enable the module properly, and run array addition using the preferred species.

### Tasks

1. Check `java -version` and record the JDK 25 vendor/build.
2. Read the release notes/JEP 508 to confirm the Vector API is the Tenth Incubator.
3. Inspect the `jdk.incubator.vector` module in the JDK API docs.
4. Compile the `VectorAdd` example using `--add-modules jdk.incubator.vector`.
5. Run the program with the same module flag and verify the output.
6. Test array lengths smaller than, equal to, and not divisible by `SPECIES.length()`.
7. Run both scalar and vector implementations on the same data.
8. Use a benchmark harness to compare multiple input sizes after warm-up.
9. Re-run on JDK 27 and confirm the API is still at its twelfth incubator.
10. Record performance differences, numerical results, JDK, and CPU; do not fill in fabricated figures.

### Report template

| Item | Result to record |
| --- | --- |
| JDK 25 vendor/build | Not measured |
| JEP 508 status | Tenth Incubator |
| Module | `jdk.incubator.vector` |
| Compile/run flags | `--add-modules jdk.incubator.vector` |
| Preferred species | Not measured |
| CPU/OS | Not recorded |
| Scalar result | Not measured |
| Vector API result | Not measured |
| Correctness/tolerance | Not verified |
| JDK 27 status | JEP 537, Twelfth Incubator |

### Completion criteria

- Can explain SIMD and the role of the Vector API.
- Can distinguish an incubator module from a preview feature and a standard API.
- Correctly state that JDK 25 is the tenth incubator under JEP 508.
- Correctly state that JDK 27 is the twelfth incubator under JEP 537.
- Can compile/run the example using `--add-modules`, without confusing it with `--enable-preview`.
- Correctly handle the tail using `loopBound` or a mask.
- Benchmark scalar and vector under reproducible conditions.
- Can explain incubator API risks and a tracking plan for JDK upgrades.

## References

- [JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508): status and scope of the Vector API in JDK 25.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms the Vector API is the Tenth Incubator.
- [Oracle Java SE 25 — Module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/module-summary.html): module, incubating status, and SIMD purpose.
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): status in JDK 26.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): status in JDK 27.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirms the Vector API remains an incubating feature.
- [Oracle Java SE 27 — Package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): Vector, species, mask, preferred shape, loopBound, and performance notes.

**Summary:** JDK 25 marks the tenth incubator of the Vector API under JEP 508; it is the `jdk.incubator.vector` module, not a preview feature or a standard API. The latest status in JDK 27 is the twelfth incubator under JEP 537, and the API continues to evolve. Enable the module with `--add-modules`, write shape-portable code with `SPECIES_PREFERRED`, handle the tail with `loopBound` or a mask, and adopt it only when benchmarks show gains on real workloads. Because the API is still incubating, isolate the dependency, test on the target JDK/CPU, and track JEPs in upcoming releases.
