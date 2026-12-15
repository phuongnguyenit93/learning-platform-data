# JEP 489: Vector API, Ninth Incubator in Java 24

## 1. What problem does JEP 489 solve?

When processing large numeric arrays, a typical Java loop usually computes **element by element**:

```java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
```

On modern CPUs, a **SIMD (Single Instruction, Multiple Data)** instruction can apply the same operation to **multiple elements** across the *lanes* of a vector register. The JIT compiler sometimes vectorizes scalar loops automatically (*auto-vectorization*), but not every algorithm or loop structure is recognized well.

The **Vector API** allows a Java program to **express lane-wise computational intent directly**. On supported architectures and JVMs, the JIT can compile this into SIMD instructions such as AVX on x64 or NEON on AArch64; if suitable acceleration is unavailable, the API still has an equivalent scalar execution path. The goal is numeric code that is easier to read than writing native intrinsics and portable across platforms.

In the `JAVA_VERSION_JAVA24` module, [JEP 489 – Vector API (Ninth Incubator)](https://openjdk.org/jeps/489) **continues incubating the Vector API for the ninth time**. This is **not a final release** and not a brand-new SIMD API appearing for the first time in Java 24: the Vector API began incubating in **JDK 16 (JEP 338)**. JEP 489 mainly maintains the API/implementation to continue gathering feedback; there are no major API surface changes compared to the previous incubator round.

### Lesson Objectives

1. Distinguish between an **incubator module**, a **preview feature**, and a **standardized API**.
2. Understand SIMD, lanes, `VectorSpecies`, shape, masked operations, and scalar fallback.
3. Write a Java 24 program using `IntVector` that runs properly with `--add-modules jdk.incubator.vector`.
4. Handle array lengths not divisible by the lane count using **`loopBound` + scalar tail** or **`VectorMask`**.
5. Test correctness, evaluate performance, and manage the risks of depending on an incubator across newer JDKs.

## 2. Current status: ninth round does not mean final

As of the **29/11/2026** update note, the Vector API still belongs to **`jdk.incubator.vector`**. Key milestones:

| JDK | JEP | Status |
| --- | --- | --- |
| **16** | [JEP 338](https://openjdk.org/jeps/338) | Vector API first appeared as an **incubator**. |
| **23** | [JEP 469](https://openjdk.org/jeps/469) | **Eighth Incubator**, the milestone prior to Java 24. |
| **24** | **[JEP 489](https://openjdk.org/jeps/489)** | **Ninth Incubator** – the main topic of this lesson. |
| **25 LTS** | [JEP 508](https://openjdk.org/jeps/508) | **Tenth Incubator**, **not yet final even though it is an LTS JDK**. |
| **26** | [JEP 529](https://openjdk.org/jeps/529) | **Eleventh Incubator**. |
| **27** | [JEP 537](https://openjdk.org/jeps/537) | **Twelfth Incubator**; at the time of writing, still **not part of the standard Java SE API**. |

Subsequent incubator rounds mainly maintain and refine the existing mechanism while waiting for related capabilities of **Project Valhalla** to mature enough to consider moving the Vector API to the **preview** stage. This is a **project direction**, not a promise that the API will become final in JDK 28 or any specific version.

### 2.1. How does an incubator differ from a preview feature?

| Attribute | Vector API: **incubator** | Preview language/API feature | **Final** API |
| --- | --- | --- | --- |
| Purpose | Provide an experimental module prior to standardization; may change or be removed | Gather feedback for a feature progressing toward completion | Official API/language feature in the target release |
| How to enable for Vector API | `--add-modules jdk.incubator.vector` to resolve the module | Usually uses `--enable-preview` for preview features of the exact JDK version | No special flag needed to enable the feature |
| Compatibility expectations | No stability commitment like a Java SE API; must test when upgrading JDKs | May change between preview rounds, typically tied to the JDK in use | Follows the Java SE compatibility policy |
| Examples in Java 24 | **JEP 489 Vector API** | Structured Concurrency in Java 24 is preview | Stream Gatherers (JEP 485) and Class-File API (JEP 484) are final |

**Do not use `--enable-preview` instead of `--add-modules`.** The two flags address two different mechanisms. Likewise, do not add an external Maven dependency to "install" `jdk.incubator.vector`: this is a **module bundled with a compatible JDK**, not an ordinary library JAR.

### 2.2. Why has it remained in incubation for so long?

The Vector API is currently optimized so the JIT has opportunities to represent vector operations efficiently. However, the Vector API aims to leverage more efficient value/object representations from Project Valhalla before long-term standardization. This helps explain the sequence of re-incubations across multiple JDK releases: **do not interpret each new incubator number as a brand-new feature**, nor assume that "having incubated nine times" means it is already a stable API.

If used in production, treat it as a **dependency with upgrade risk**, even though its syntax today looks quite complete.

## 3. The SIMD model: vector, lane, element type, and species

Suppose an array has two sequences:

```text
a = [ 1,  2,  3,  4]
b = [10, 20, 30, 40]
             +
c = [11, 22, 33, 44]
```

In SIMD addition, four independent additions can be expressed as **one lane-wise vector addition**, provided the vector size and hardware allow it. Each result lane corresponds to a pair of elements.

Core types:

| Component | Meaning |
| --- | --- |
| `Vector<E>` | General type for an immutable sequence of lanes; `E` is the boxed wrapper type of the primitive type, e.g., `Integer`. |
| `ByteVector`, `ShortVector`, `IntVector`, `LongVector`, `FloatVector`, `DoubleVector` | Vector types for the six primitive numeric types supported by the API. There is no corresponding `BooleanVector` or `CharVector`. |
| `VectorSpecies<E>` | Describes a combination of **element type + shape** for creating compatible vectors. |
| `VectorShape` | Total bit size of a vector, such as 128 or 256 bits; hardware/JDK support may vary. |
| **Lane** | A single primitive element within a vector. `VectorSpecies.length()` returns the number of lanes. |
| `VectorMask<E>` | A set of boolean flags corresponding to each lane, controlling which lanes are loaded, stored, or processed. |
| `VectorShuffle<E>` | A remapping order/index list of lanes for permuting data. |
| `VectorOperators` | Tokens such as `ADD`, `MUL`, `GT` to specify lane-wise operations. |

For example, a **256-bit** wide vector with `int` (**32-bit**) lanes can hold **8 lanes**. However, code **should not hardcode "8 lanes"** just because a development machine today supports 256-bit vectors.

### 3.1. Why use `SPECIES_PREFERRED`?

`IntVector.SPECIES_PREFERRED` selects the preferred species for the `int` type on the current runtime. For simple lane-wise operations, this is usually a sensible choice so code can adapt across different CPU/JVM architectures.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;

int lanes = SPECIES.length();
```

- `SPECIES.length()` is the **number of elements**, not the total bit count.
- `SPECIES.vectorBitSize()` represents the bit size of the vector species.
- `SPECIES_PREFERRED` is **platform-dependent**. For instance, running on two different machines may print different lane counts, yet must produce the same computational result.
- `SPECIES_MAX` or `S_512_BIT` is not automatically better than `SPECIES_PREFERRED`. Choosing a shape beyond hardware capabilities may cause the JVM to fall back to scalar execution or generate less efficient code.
- Do not compare vector objects with `==` to determine numeric content: many objects in the API are **value-based**, so avoid relying on object identity.

### 3.2. SIMD is not multi-threading

`IntVector.add(...)` can perform multiple additions **on a single thread** via SIMD instructions. It does not spawn worker threads. Conversely, `parallelStream()` or virtual threads address **distributing work across threads**; they do not guarantee that the CPU generates vector instructions.

You can combine splitting data into large chunks and vectorizing each chunk with SIMD, but you must account for partitioning overhead, memory, result ordering, and CPU resource contention. For small problems, a scalar loop can be faster than both.

## 4. Preparing the JDK and resolving the incubator module

Before writing code, verify that the **compiler and runtime actually use the right JDK**:

```bash
java -version
javac -version
java --list-modules
java --describe-module jdk.incubator.vector
```

In the `--list-modules` output, look for `jdk.incubator.vector@...`; the `--describe-module` command shows whether the module is available. On full JDK 24–27 builds, this module is shipped with the JDK. A **custom runtime image** built with `jlink` may **not contain the module**, so you cannot assume every runtime image has it.

For a program in the **unnamed module/classpath**, you must add the incubator module to the **root modules to resolve** at both compile and run time:

```bash
javac --add-modules jdk.incubator.vector VectorAddJep489.java
java --add-modules jdk.incubator.vector VectorAddJep489
```

You may see a message like:

```text
WARNING: Using incubator modules: jdk.incubator.vector
```

This is an **intentional warning**, not a compilation error. However, it reminds you that the API is still experimental. You should not suppress the warning with log-hiding tricks and present the API as final.

**Do not enable `--enable-preview`** for an example that only uses the Vector API, because the Vector API is an **incubator module**, not a preview feature. If an application also uses a separate preview feature, that feature's flags are an independent concern.

## 5. Runnable example: adding two arrays with `IntVector`

This is the core example for JEP 489. It keeps two implementations—**standard scalar** and **Vector API**—and compares their results. The array length is chosen as `SPECIES.length() + 1` so there is **one full vector block and one trailing element** whenever the species has more than one lane.

Create a single file **`VectorAddJep489.java`**:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAddJep489 {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    private static void checkSameLength(int[] a, int[] b) {
        if (a == null || b == null) {
            throw new IllegalArgumentException("arrays must not be null");
        }
        if (a.length != b.length) {
            throw new IllegalArgumentException("array lengths differ");
        }
    }

    public static int[] addScalar(int[] a, int[] b) {
        checkSameLength(a, b);
        int[] result = new int[a.length];
        for (int i = 0; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    public static int[] addVector(int[] a, int[] b) {
        checkSameLength(a, b);
        int[] result = new int[a.length];
        int i = 0;

        // Enter the vector loop only when a full lane block is available.
        int upperBound = SPECIES.loopBound(a.length);
        for (; i < upperBound; i += SPECIES.length()) {
            IntVector va = IntVector.fromArray(SPECIES, a, i);
            IntVector vb = IntVector.fromArray(SPECIES, b, i);

            IntVector vc = va.add(vb);
            vc.intoArray(result, i);
        }

        // Handle the remainder with fewer than SPECIES.length() elements.
        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    public static void main(String[] args) {
        int n = SPECIES.length() + 1;
        int[] a = new int[n];
        int[] b = new int[n];

        for (int i = 0; i < n; i++) {
            a[i] = i + 1;
            b[i] = (i + 1) * 10;
        }

        int[] scalar = addScalar(a, b);
        int[] vector = addVector(a, b);

        System.out.println("Preferred lanes = " + SPECIES.length());
        System.out.println("Vector == scalar: "
                + Arrays.equals(scalar, vector));
        System.out.println("First = " + vector[0]);
        System.out.println("Last = " + vector[n - 1]);
    }
}
```

Run **with JDK 24, 25, 26, or 27** that includes the `jdk.incubator.vector` module:

```bash
javac --add-modules jdk.incubator.vector VectorAddJep489.java
java --add-modules jdk.incubator.vector VectorAddJep489
```

The output looks like:

```text
Preferred lanes = <lane count of the current machine>
Vector == scalar: true
First = 11
Last = <11 * (Preferred lanes + 1)>
```

The two placeholders in angle brackets are **values computed at runtime**, not literal strings the program will print. The `Preferred lanes` value varies by runtime/CPU; `Vector == scalar: true` and `First = 11` are the key invariant expectations.

**This code uses Java `int` arithmetic rules**, including overflow (wrap-around). `IntVector.add` on `int` lanes preserves the corresponding integer addition semantics; if you want **overflow errors** per financial or measurement policies, you need to design explicit checks rather than assuming the Vector API detects overflow in place of `Math.addExact`.

### 5.1. Step-by-step walkthrough

| Statement | Meaning |
| --- | --- |
| `IntVector.SPECIES_PREFERRED` | Selects `int` lanes and the runtime-preferred shape. |
| `SPECIES.loopBound(a.length)` | Returns the largest multiple of the lane count not exceeding `a.length`. |
| `IntVector.fromArray(SPECIES, a, i)` | Loads `SPECIES.length()` consecutive elements starting at offset `i`. |
| `va.add(vb)` | Adds two vectors lane-wise; the result is a new vector. |
| `vc.intoArray(result, i)` | Stores the lanes into `result` at the corresponding positions. |
| Loop `for (; i < a.length; i++)` | Handles the **remainder (tail)**, avoiding out-of-bounds access past the end of the array. |

`loopBound` keeps the code from guessing hardware shapes. **Do not replace `loopBound` with a bit mask that assumes a fixed lane length**; the API lets the platform determine the shape.

### 5.2. Do not skip the remainder

If `a.length` is not divisible by `SPECIES.length()`, an **unmasked** `IntVector.fromArray(SPECIES, a, i)` requires a full set of valid lanes. Loading at an offset too close to the end of the array can throw `IndexOutOfBoundsException`.

Wrong:

```java
// WRONG when element count is not divisible by lane count:
for (int i = 0; i < a.length; i += SPECIES.length()) {
    IntVector va = IntVector.fromArray(SPECIES, a, i);
    // ... may go past the end of the array!
}
```

Right: use `loopBound + scalar tail` as shown above, **or** use a mask as in the next section.

## 6. Second approach: handling the remainder with `VectorMask`

`VectorMask<Integer>` indicates which lanes still correspond to elements within the array. `SPECIES.indexInRange(i, a.length)` creates a mask with `true` lanes at valid positions.

The alternative method below can be added to the `VectorAddJep489` class:

```java
import jdk.incubator.vector.VectorMask;

// Add inside class VectorAddJep489:
public static int[] addVectorMasked(int[] a, int[] b) {
    checkSameLength(a, b);
    int[] result = new int[a.length];

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Integer> valid = SPECIES.indexInRange(i, a.length);
        IntVector va = IntVector.fromArray(SPECIES, a, i, valid);
        IntVector vb = IntVector.fromArray(SPECIES, b, i, valid);

        // Only valid lanes are written back to the result array.
        va.add(vb).intoArray(result, i, valid);
    }
    return result;
}
```

**Note:** Because this is an addition to an existing file, place `import jdk.incubator.vector.VectorMask;` together with the other imports **at the top of the file**, not inside the class body.

For an input with `SPECIES.length() + 1` elements, the final load enables the mask for only **one lane**; disabled lanes are loaded with the default `int` value of 0 and ignored when storing the result. Consequently, no out-of-bounds array load/store occurs for disabled lanes.

Comparing the two approaches:

| `loopBound + scalar tail` | Mask per block |
| --- | --- |
| Uses unmasked vectors for full blocks, scalar for the end of the array. | Uses `indexInRange` and masked load/store on every iteration. |
| Often clear and may be advantageous for large arrays. | Uniform loop code that also handles arrays shorter than the lane count. |
| Two code paths to maintain; must ensure identical semantics. | Mask creation/application overhead and codegen depend on CPU/JVM. |
| Does not attempt out-of-bounds reads because the vector loop stops at `loopBound`. | The mask guarantees out-of-range lanes are not accessed. |

**Do not claim that masking is always faster or always slower.** Depending on the CPU, shape, data, and JIT, the difference can vary. Measure on representative workloads and **compare against scalar**.

## 7. Beyond addition: lane-wise operations, comparisons, and blend

The Vector API provides many operations, for example:

| Category | API Examples | Meaning |
| --- | --- | --- |
| Lane-wise arithmetic | `add`, `sub`, `mul` | Applies the same operation to pairs of lanes. |
| Comparison | `compare(VectorOperators.GT, 0)` | Returns a boolean mask for each lane. |
| Conditional selection | `blend(other, mask)` | Selects lanes from the second vector where the mask is `true`. |
| Lane-wise combinator | `lanewise(VectorOperators.ADD, ...)` | Syntax expressing operators as tokens. |
| Cross-lane reduction | `reduceLanes(VectorOperators.ADD)` | Useful for aggregations; reduction semantics require careful testing. |
| Data movement | `rearrange`, `VectorShuffle` | Permutes or reorders lanes according to a mapping. |

Image/numeric processing example: keep only **positive** elements, replacing negative and zero elements with 0.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

// Can be placed in a class that defines SPECIES as in the main example:
static int[] keepPositive(int[] input) {
    int[] output = new int[input.length];

    for (int i = 0; i < input.length; i += SPECIES.length()) {
        VectorMask<Integer> valid = SPECIES.indexInRange(i, input.length);
        IntVector values = IntVector.fromArray(SPECIES, input, i, valid);
        VectorMask<Integer> positive =
                values.compare(VectorOperators.GT, 0);
        IntVector selected =
                IntVector.zero(SPECIES).blend(values, positive);
        selected.intoArray(output, i, valid);
    }
    return output;
}
```

This is a **method snippet for integration**, not a standalone Java file. `blend` takes values from `values` at positive lanes and keeps 0 at the remaining lanes. `valid` is the **array bounds mask**, whereas `positive` is the **business-condition mask**. The two masks serve different roles; do not forget `valid` in the `intoArray` call on the final block.

**Verification example:** with input `[-3, 2, 0, 5, -1]`, the result must be `[0, 2, 0, 5, 0]` on every machine.

### 7.1. Tricky operations that require caution

- **Floating-point:** `float`/`double` involve rounding, `NaN`, infinities, and `+0.0`/`-0.0`. A reduction or reordering of additions may produce different results from scalar due to floating-point **non-associativity**.
- **FMA (fused multiply-add):** can round differently than separate multiply and add; do not compare results with arbitrary tolerances when bit-for-bit exactness is required.
- **Lane type conversions:** some conversions change the lane count/shape or lose information. Check the Javadoc of the operator and target element types.
- **Gather/scatter operations:** access via an index map behaves differently from contiguous loads/stores. Check indices, irregular access patterns, and memory cost.
- **Masks:** avoid assuming disabled lanes trigger overflow/exception checks or write memory like enabled lanes; read the specific API contract.

When calculations involve money or quantities requiring zero error, clearly define the arithmetic operations, overflow possibilities, rounding policy, and comparison criteria before replacing them with vectors.

## 8. Hardware boundaries: speedup is not a promise

The Vector API **expresses** lane-wise computations, while **optimizing them into hardware instructions** is decided by the runtime/JIT. Influencing factors include:

1. **CPU and instruction set:** architectures have different vector capabilities, such as x64 AVX and AArch64 NEON. Not every machine supports the same shapes or instruction sets.
2. **JVM/JIT:** vectorization algorithms, warmup, escape analysis, register pressure, and other optimizations affect codegen.
3. **Species:** `SPECIES_PREFERRED` is usually a sensible starting point, though not guaranteed to be fastest for every operation.
4. **Memory:** for light computations like adding two arrays, speed can be bottlenecked by **memory bandwidth/cache** rather than the number of add instructions.
5. **Data size:** for small inputs, vector setup or tail-handling overhead can outweigh the gains.
6. **Scalar auto-vectorization:** simple scalar loops are sometimes already vectorized by the JIT, so the benefit of explicitly using the Vector API may be small or zero.
7. **Access patterns:** contiguous, sequential access is usually much easier to optimize than scattered index-map access.

The `jdk.incubator.vector` documentation describes **scalar fallback** for operations that the JVM cannot compile into suitable vector instructions. That helps preserve **valid results**, but **does not guarantee speedup** or API support if the module is missing altogether.

### 8.1. How to evaluate performance properly

**JMH** is recommended for microbenchmarks and load tests for real applications:

- Compare the **same algorithm**, same inputs, and same length checks, avoiding extra work in the scalar baseline that does not exist in the vector version.
- Warm up sufficiently for the JIT to compile the code; run multiple forks/iterations and report result distributions rather than a single `System.nanoTime()` call.
- Test varying array sizes: `0`, `1`, smaller than lane count, exact lane count, lane count + 1, large, and very large.
- Measure on the target CPU/JDK/JVM; record JDK version, flags, species length, CPU features, GC, and data layout.
- Avoid dead-code elimination: consume results using JMH `Blackhole` or a systematic validation check; do not print to the console inside a hot loop.
- If using floating-point numbers, confirm numerical criteria before letting performance numbers drive decisions.
- If the application runs with `parallel()`/multiple threads, measure SIMD and thread-level parallelism benefits separately.

**Practical goal:** verify whether the Vector API version is faster than the scalar baseline **on your actual production workload**. Do not attach a fixed speedup factor such as "8x faster because there are 8 lanes."

## 9. Project integration: classpath, named modules, builds, and runtime

### 9.1. Classpath programs

For the file `VectorAddJep489.java`:

```bash
# Compile (JDK 24+).
javac --add-modules jdk.incubator.vector VectorAddJep489.java

# Run the compiled class.
java --add-modules jdk.incubator.vector VectorAddJep489
```

If using an output directory `out`:

```bash
javac --add-modules jdk.incubator.vector -d out VectorAddJep489.java
java --add-modules jdk.incubator.vector -cp out VectorAddJep489
```

**Remember to pass `--add-modules` at both compile and run time**, even if the source only calls a single method from the Vector API.

### 9.2. Named modules with `requires`

When an application uses JPMS, for example:

```text
src/
  vectordemo/
    module-info.java
    demo/
      VectorMain.java
```

File `src/vectordemo/module-info.java`:

```java
module vectordemo {
    requires jdk.incubator.vector;
}
```

File `src/vectordemo/demo/VectorMain.java`:

```java
package demo;

import jdk.incubator.vector.IntVector;

public class VectorMain {
    public static void main(String[] args) {
        System.out.println("lanes = " + IntVector.SPECIES_PREFERRED.length());
    }
}
```

Compile and run:

```bash
javac --module-source-path src -d out -m vectordemo
java --module-path out -m vectordemo/demo.VectorMain
```

`requires jdk.incubator.vector;` in `module-info.java` expresses an **explicit module dependency**; when resolving module `vectordemo`, the module system resolves the required module. Therefore, JPMS examples usually **do not need to repeat `--add-modules`**, unlike unnamed module/classpath setups. If your build system, test runner, or launcher organizes modules differently, inspect the actual module graph.

An incubator module **is not a module on the module path that you download**; it is a JDK-provided module. If a custom runtime image does not contain `jdk.incubator.vector`, a `requires` declaration cannot conjure that module out of thin air.

### 9.3. Maven, Gradle, CI, and runtime environments

For projects **not using `module-info.java`**, flags must be passed to both the compiler tool and any JVMs executing tests or the application:

| Stage | What to ensure |
| --- | --- |
| Java compiler | Configure `javac` with `--add-modules jdk.incubator.vector`. |
| Unit/integration tests | Add the same JVM arg to Surefire/Failsafe or the corresponding test task. |
| Running via IDE | Add the VM option in Run/Debug configurations; verify the IDE uses the same JDK as the build. |
| Running JAR/service/container | The launching JVM must include `--add-modules jdk.incubator.vector` and the module must actually exist in the runtime. |
| Custom runtime image | Check the list of packaged modules; do not exclude `jdk.incubator.vector` if the code needs it. |
| CI across multiple JDKs | Build and run the test suite for each version. Incubator APIs can change across JDK releases. |

**Gradle Kotlin DSL** example (configuration snippet only in `build.gradle.kts`):

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf("--add-modules", "jdk.incubator.vector")
    )
}

tasks.withType<Test>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}
```

Configure the toolchain to match the execution JDK. For Maven, set `--add-modules` in `maven-compiler-plugin` and the `argLine` of test-running plugins, and also pass the flag to the `java` command at deployment. These parameters **do not turn an incubator module into a stable dependency**.

### 9.4. Why shouldn't you rely on `--release 21`?

The Vector API **is not a standard Java SE API in `java.base`**. Even when JDK 24/27 includes the module, choosing `javac --release 21` does not automatically provide the Vector API to a Java 21 runtime environment. If a product must run on Java 21, choose a scalar algorithm or another suitable backend rather than trying to force code depending on `jdk.incubator.vector` into Java 21 bytecode.

For code using incubator modules, the safe practice is to **compile and run/test against the specific target JDK**; do not assume `--release` alone provides compatibility across incubator rounds.

## 10. Architectural design to limit incubator risk

A library using the Vector API in production can gain significant benefits but also carries the risk of API/behavior changes on JDK upgrades. Avoid letting most business logic directly reference `jdk.incubator.vector`.

**Separate business interfaces from implementations**:

```text
Application / domain logic
          |
          v
NumericKernel (contract: add(int[], int[]))
          |
          +---- ScalarKernel (no Vector API dependency)
          |
          +---- VectorKernel (depends on jdk.incubator.vector)
```

Illustrative contract:

```java
public interface NumericKernel {
    int[] add(int[] left, int[] right);
}
```

- `ScalarKernel` is an incubator-independent fallback that can be tested on older baseline JDKs.
- `VectorKernel` isolates `jdk.incubator.vector.*` imports and module flags.
- Select the backend via **build variants/packaging or a controlled initialization mechanism**. If the application must run when the runtime **lacks** the module, **decouple loading/linking of the vector backend** so classes referencing the incubator are not accidentally loaded when scalar is selected.
- At startup, you can check `ModuleLayer.boot().findModule("jdk.incubator.vector")` to detect whether the module was resolved, though **checking alone cannot resolve the module**. For the unnamed module, `--add-modules` is still required when the launcher starts.
- Generally, expose a stable interface within your application's module/package; do not expose `IntVector`/`VectorSpecies` in public APIs requiring long-term support unless you accept the incubator risk.

### 10.1. Correctness risks specific to numerical algorithms

A vector backend must be verified against the scalar backend by **output contract**:

- `null` arrays, empty arrays, mismatched lengths, and lengths near species boundaries.
- `int` overflow, offset indices, disabled masks, and proper exceptions per case.
- `float`/`double`: `NaN`, infinities, signed zero, subnormal values, reductions; distinguish exact-bit contracts from tolerance contracts.
- Data from diverse sources: inputs constructed from files, buffers, `MemorySegment`, or external APIs.
- Different CPUs and VM flags; when the runtime does not emit optimal SIMD code, it must still yield **correct results**.

Consider `Math.addExact`/`BigInteger` when the contract requires **overflow detection** rather than wrap-around; do not equate vector arithmetic results with overflow-checked arithmetic.

## 11. Common errors

| Message / Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `package jdk.incubator.vector is not visible` | Module exists on the JDK but **is not resolved** for the current compilation. | For classpath, add `--add-modules jdk.incubator.vector`; for named modules, declare `requires`. |
| `module jdk.incubator.vector not found` | Incompatible JDK or custom runtime missing the module. | Check `java -version`, `java --list-modules`, toolchain/container image. |
| Vector-related `NoClassDefFoundError`/`ClassNotFoundException` | Runtime missing the module, not enabled, or classpath/module graph differs from build. | Check actual launcher and JVM args; isolate fallback if environment lacks the module. |
| `WARNING: Using incubator modules` | Incubator is being loaded as designed. | Informational warning; still review compatibility risks and tests. |
| `IndexOutOfBoundsException` at end of array | Loading/storing full lanes when remaining data is shorter than `SPECIES.length()`. | Use `loopBound + scalar tail` or `VectorMask` for loads/stores. |
| `IllegalArgumentException` due to different vector species | Mixing incompatible shapes or element types. | Use the same `VectorSpecies` or convert intentionally. |
| Correct on machine A but wrong on machine B | Hardcoded lane count, omitted tail, or data/mask assumptions. | Use `SPECIES_PREFERRED`, test across varying lengths and shapes. |
| Vector slower than scalar | JIT already auto-vectorizes scalar, small data, memory-bound, unsupported shape, mask overhead. | Run JMH benchmarks, inspect codegen, and profile on target CPU/JDK. |
| `--enable-preview` does not fix module error | Confusing **preview** with **incubator**. | Use `--add-modules` (or JPMS `requires`) appropriately. |
| `UnsupportedClassVersionError` | Class compiled with a newer JDK than the runtime. | Align JDK and bytecode target; do not infer incubator support from bytecode version numbers. |
| Application stops working after JDK upgrade | Incubator API, toolchain/flags, or runtime layout changed. | Pin versions, rebuild, run regression tests, and check target JEP/Javadoc. |

## 12. Test suite and practice exercises

### Minimum checklist

For `addVector` and `addVectorMasked`, write tests comparing against `addScalar` at these lengths:

| Size | Why test it |
| --- | --- |
| `0` | No loop runs; result is an empty array. |
| `1` | Data shorter than a vector. |
| `SPECIES.length() - 1` | Boundary right before one full block. |
| `SPECIES.length()` | Exactly one block, no tail. |
| `SPECIES.length() + 1` | One full block plus one remainder element. |
| `2 * SPECIES.length() + 1` | Multiple blocks plus a single-element tail. |
| A large random array | Finds bugs appearing only across multiple-block loops; also serves as a benchmark baseline. |

In addition to length checks, test:

1. Elements with `Integer.MIN_VALUE` and `Integer.MAX_VALUE` to confirm `int` wrap-around matches scalar.
2. Input arrays that are `null` or differ in length to verify exceptions match the defined contract.
3. Negative, 0, and positive values with `keepPositive`, including when end-of-array data sits in the masked tail.
4. Test on at least two environments with different `SPECIES.length()` values if CI/infrastructure permits.
5. Compare codegen/performance across varying array sizes. Do not treat a higher lane count as automatic proof of real-world gain.
6. Verify compile/run commands in CI and the runtime image, not only inside the IDE.

### Practice exercises

1. Change `add` to `mul` in the vector example, write a scalar counterpart, and test lengths `0`, `1`, and `SPECIES.length() + 2`.
2. Write `subtractVector(int[] a, int[] b)` and `subtractScalar`, ensuring both tail-handling approaches produce identical results.
3. Experiment with `FloatVector` on floating-point data containing `NaN`, infinities, and signed zero. Choose clear comparison criteria before benchmarking.
4. Write a `max(value, 0)` transformation using `VectorMask` and `blend`, testing alternating negative/positive arrays.
5. Intentionally hardcode 8 lanes, then explain why it can fail on other hardware; fix it using `SPECIES.length()`.
6. Compile/run the same example on **JDK 24 and JDK 27**; record the incubator warning, lane count, and regression results. Do not use one machine's results to claim speed on another.
7. Design a `NumericKernel` interface with two implementations: scalar and vector. Describe how to build/deploy when the runtime does not provide `jdk.incubator.vector`.
8. Draft a JMH and load-testing plan: metrics to collect, variables to hold constant, and acceptance criteria for declaring the vector backend faster.

## 13. Current reference documentation

- [OpenJDK JEP 489 — Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): Vector API context in **JDK 24**.
- [Oracle JDK 24 — Vector API module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html): purpose and **incubating** status of the module.
- [Oracle JDK 24 — Package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): vectorization examples with `SPECIES_PREFERRED`, `indexInRange`, and `loopBound`, performance and fallback notes.
- [Oracle JDK 24 — `IntVector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html): `fromArray`, `add`, `intoArray` operations and mask support.
- [Oracle JDK 24 — `VectorSpecies`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): shape, length, `loopBound`, and `indexInRange`.
- [Oracle JDK 24 — `VectorMask`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html): masked operations and species compatibility.
- [OpenJDK JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508): status in **JDK 25 LTS**.
- [OpenJDK JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): status in **JDK 26**.
- [OpenJDK JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) and [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirms the Vector API remains in **Twelfth Incubator** in JDK 27.
- [Oracle JDK 27 — Vector API package](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): currently applicable usage, SIMD and fallback notes.
- [OpenJDK JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): meaning and lifecycle of incubator modules.
- [Oracle JDK 24 — `javac`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): how to add root modules during compilation.

**Takeaway:** **JEP 489 = Vector API Ninth Incubator in Java 24**, not a final Java SE API. The Vector API expresses **lane-wise SIMD** operations, uses `VectorSpecies` to choose shape, `IntVector`/`FloatVector` for computation, and `loopBound` or `VectorMask` to handle trailing elements. For classpath code, `--add-modules jdk.incubator.vector` is required at **both compile and run time**; **`--enable-preview` does not replace this flag**. As of **JDK 27, the Vector API is still in its Twelfth Incubator (JEP 537)**. When an application needs durable compatibility, **keep a scalar baseline**, isolate the incubator backend, verify results across CPUs/JDKs, and optimize only after realistic benchmarking.
