# The jdk.incubator.vector Module and CPU Conditions for SIMD Support

> **Chapter:** Vector API · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> This lesson guides you through determining the status of the Vector API module, checking CPU and JDK SIMD support levels, choosing `VectorSpecies`, handling array tails, and verifying performance. The material prioritizes rules that **still apply in JDK 27**; the Vector API remains an **incubator**, and must not be mistakenly presented as a standard Java SE API.

## 1. Vector API in JDK 24 and status as of late 2026

**JEP 489 — Vector API (Ninth Incubator)** is the ninth incubation round of the Vector API, released with **JDK 24**. By **JDK 27**, this feature is still **JEP 537 — Twelfth Incubator**, not a finalized preview or standard API. Java 24 is a non-LTS release and should not be chosen as a long-term runtime for production services in late 2026.

| JDK | JEP | Vector API Status | How to enable on classpath |
| --- | --- | --- | --- |
| **24** | [JEP 489](https://openjdk.org/jeps/489) | **Ninth Incubator** | `--add-modules jdk.incubator.vector` |
| 25 (LTS) | [JEP 508](https://openjdk.org/jeps/508) | Tenth Incubator | `--add-modules jdk.incubator.vector` |
| 26 | [JEP 529](https://openjdk.org/jeps/529) | Eleventh Incubator | `--add-modules jdk.incubator.vector` |
| **27** | [JEP 537](https://openjdk.org/jeps/537) | **Twelfth Incubator** | `--add-modules jdk.incubator.vector` |

Both the [JDK 24 release notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) and [JDK 27 release notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) explicitly mark it as incubating. The module Javadoc in [Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html) and [Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html) also warns that the API may be removed in a future release.

The Vector API continues incubating while its design awaits suitable capabilities from **Project Valhalla**. The module's presence across multiple releases does not mean the API contract is immutable; when upgrading JDKs, you must cross-check the Javadoc and recompile/retest.

**Incubator and preview use two different mechanisms:** `--enable-preview` cannot resolve `jdk.incubator.vector`. When compiling/running on the **classpath**, you need `--add-modules jdk.incubator.vector`. For a **named module**, declare the dependency with `requires jdk.incubator.vector;`. The "Using incubator modules" warning when enabling the module is normal. JDK 25 LTS may still include the incubating Vector API, but **LTS does not turn the module into a standard API**.

## 2. What is SIMD, and which problems suit it?

**SIMD (Single Instruction, Multiple Data)** allows a single instruction to process multiple values across the **lanes** of a vector. For example, a 256-bit vector holds **8 32-bit `float` values**; one vector multiplication can process eight pairs of elements when the JIT emits the corresponding instruction.

```text
Scalar: c[0] = a[0] * b[0]
        c[1] = a[1] * b[1]
        c[2] = a[2] * b[2]
        ...

Vector: [a0, a1, a2, a3, ...] * [b0, b1, b2, b3, ...]
        = [a0*b0, a1*b1, a2*b2, a3*b3, ...]
```

This is **data parallelism on the CPU**, not:

- **Virtual threads**: optimize waiting overhead across many I/O tasks; do not automatically turn compute loops into SIMD.
- **`Stream.parallel()`**: distributes work across worker threads/CPU cores, unlike the lanes of a single vector instruction.
- **Stream Gatherers (JEP 485)**: create intermediate Stream transformations, do not guarantee SIMD.
- **GPU**: the Vector API does not automatically offload computations to a GPU.
- **AOT, Class-File API, or post-quantum cryptography algorithms**: Java 24 capabilities independent of this module.

Applications that can benefit: image/audio array transforms, digital signal processing, sensor array filtering, math over contiguous numeric data, vector distances, and parts of AI inference. Code mostly waiting on databases/HTTP, containing heavy data-dependent branching, or processing very short arrays rarely benefits.

### Foundational classes

| API Type | Role |
| --- | --- |
| `Vector<E>` | Vector model consisting of homogeneously typed lanes; completely distinct from the `java.util.Vector` collection |
| `ByteVector`, `ShortVector` | `byte` and `short` lanes |
| `IntVector`, `LongVector` | Integer lanes |
| `FloatVector`, `DoubleVector` | Floating-point lanes |
| `VectorSpecies<E>` | Combines lane type with shape, indicating lane count |
| `VectorShape` | Vector width, such as 128/256/512 bits or a JVM-chosen shape |
| `VectorMask<E>` | Specifies active lanes, especially for array tails |
| `VectorShuffle<E>` | Permutes lane positions |
| `VectorOperators` | Operators for lane-wise arithmetic, comparison, and reduction |

Lanes store primitive values, without individually boxing each `Integer`/`Float`. Do not rely on object identity or `synchronized(vector)` for vector classes that are **value-based**.

Sources: [`jdk.incubator.vector` package Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html), [Vector Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html).

## 3. Conditions to actually receive acceleration

There are **three independent layers of conditions**:

```mermaid
flowchart TD
    A["Application uses jdk.incubator.vector"] --> B{"JDK packages the module and it is resolved?"}
    B -- "No" --> C["Compile/link error; use an appropriate JDK or scalar code"]
    B -- "Yes" --> D{"CPU + OS/VM have matching SIMD ISA?"}
    D -- "No or limited" --> E["API can still execute via scalar fallback"]
    D -- "Yes" --> F["Choose an appropriate species"]
    F --> G{"JIT optimizes operations and data access?"}
    G -- "Yes" --> H["Likely to emit SIMD; verify with benchmark/profiler"]
    G -- "No" --> E
```

1. **Module:** must exist in the **running JDK/runtime image** and be added to the module graph. A missing module is a resolution/class-loading failure, not caused by a CPU lacking AVX.
2. **CPU and OS:** the CPU must have an ISA like AVX2/NEON; the OS must permit using those CPU registers/state. Guest VMs or containers may mask out CPU features.
3. **JVM/JIT:** code must have a form the JIT knows how to map to vector instructions; operations and memory accesses are not always optimized. The API has a **scalar fallback** when SIMD cannot be generated.

**Having a SIMD-capable CPU does not guarantee code uses SIMD.** **Using the Vector API does not guarantee running faster than scalar.** The HotSpot JVM can also **auto-vectorize** ordinary Java loops, so fair benchmarking is essential.

### 3.1. CPU matrix and current limitations

According to the *Hardware platform dependencies and limitations* section of [JDK 24 Vector Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) and [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html):

| Platform | Capabilities worth checking | Current limitations in Javadoc |
| --- | --- | --- |
| **x64/x86_64** | CPU supports **AVX2**; many CPUs also support **AVX-512** | Primary optimization path is described for **Intel x64, at least AVX2 up to AVX-512**; instructions using **native AVX-512 mask registers** are not yet fully supported |
| **AArch64/arm64** | **NEON / Advanced SIMD** | Primary optimization path is for **NEON**; API design accounts for **SVE**, though JDK 27 Javadoc still notes **no general SVE and corresponding masking implementation yet** |
| Older / limited x86/x64 | SSE or restricted ISA, depending on CPU/JDK | Can use the API **without receiving strong optimization**; must measure |
| RISC-V / other CPUs | JDK vendor/build, intrinsics, extensions actually present | Do not infer from ISA existence that the JDK optimizes every vector operation |
| VM/container | CPU flags visible to the **guest** | Virtualization config can hide AVX2/AVX-512 or restrict shapes |

Do not assume that because AVX-512 has mask registers, the API definitely uses native mask instructions. Likewise, do not claim SVE acceleration merely because an AArch64 CPU has SVE. Changes may occur in future JDKs; always rely on the documentation and build of the **target version**.

### 3.2. Inspecting CPU/OS before optimizing

**Linux (prefer running inside the container if the app runs containerized):**

```bash
uname -m
lscpu
grep -m1 '^flags' /proc/cpuinfo     # x86: look for avx2, avx512f...
grep -m1 '^Features' /proc/cpuinfo  # some ARM Linux systems
java -version
```

On some distros, `lscpu` or `/proc/cpuinfo` fields may be missing or renamed; consult trusted OS/vendor sources. The `avx2` flag is only **initial evidence** and does not prove HotSpot JIT uses vector intrinsics.

**Windows PowerShell:**

```powershell
Get-CimInstance Win32_Processor |
    Select-Object Name, Architecture, AddressWidth
java -version
```

These commands show the CPU name/architecture, **not AVX2 confirmation**. To verify the actual instruction set, use a reliable CPU feature detection tool such as **Microsoft Sysinternals Coreinfo** if your organization permits it.

**macOS:**

```bash
uname -m
sysctl -n machdep.cpu.features       # Mainly Intel macOS, if present
sysctl -n machdep.cpu.leaf7_features # Intel: sometimes lists avx2/avx512
java -version
```

The `machdep.cpu.*` keys may not exist on Apple Silicon. On macOS ARM64, run a **native AArch64 JDK** and inspect species/runtime; do not equate an x64 build running under Rosetta with native ARM capabilities.

### 3.3. Checking whether the JDK includes the module

```text
java --list-modules
```

Look for `jdk.incubator.vector` in the output. If the module is absent, adding `--add-modules` **cannot** recreate a module stripped from the runtime image. Some minimal runtimes packaged with `jlink` omit this module even though the full JDK has it. Always check the **actual `java` binary** running in IDE/CI/containers rather than only `JAVA_HOME` in another shell.

## 4. Enabling the module properly without confusing it with preview

### 4.1. Running with classpath

Create `VectorPlatformInfo.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorPlatformInfo {
    static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        System.out.println("JDK: " + Runtime.version());
        System.out.println("OS/arch: " + System.getProperty("os.name")
                + " / " + System.getProperty("os.arch"));
        System.out.println("Species: " + SPECIES);
        System.out.println("Lane count: " + SPECIES.length());
        System.out.println("Shape: " + SPECIES.vectorShape());
    }
}
```

Compile and run with the exact target JDK (24 or 27):

```text
javac --add-modules jdk.incubator.vector VectorPlatformInfo.java
java --add-modules jdk.incubator.vector VectorPlatformInfo
```

You may see a warning like `using incubating module(s): jdk.incubator.vector`. It only confirms the **experimental status of the API**, not an error or proof of acceleration.

If `SPECIES` is **256-bit** wide, `FloatVector` has **8 lanes**; if 128-bit, **4 lanes**. That is a simple `bits / 32` calculation, not a default value on all CPUs. Lane count can vary by hardware/JDK.

### 4.2. Named module in JPMS

In `module-info.java`:

```java
module com.example.vectorlab {
    requires jdk.incubator.vector;
}
```

When the module resolver sees the explicit dependency and the module is present in the runtime image, the modular application can use the API. If your public library exposes `FloatVector`/`VectorSpecies` in method signatures, consumers also inherit the incubator dependency and version lifecycle.

| Configuration | Effect | Sufficient to use Vector API? |
| --- | --- | --- |
| `--add-modules jdk.incubator.vector` | Resolves incubator when using classpath | **Yes**, if the JDK contains the module |
| `requires jdk.incubator.vector;` | JPMS dependency in a named module | **Yes**, when the corresponding module graph is resolved |
| `--enable-preview` | Enables preview API/language for the exact Java version | **No**, because the Vector API here is an incubator |
| `--release 24` | Class file format, target Java SE API, language level | **No**; does not automatically bring incubator into target API; does not replace module flag |
| `-Xmx` and other CPU/JIT flags | Changes memory/VM policies (build-dependent) | **No**; does not resolve the module |

For code using experimental modules, compile on a **JDK that actually contains the module** and set `--add-modules` at both compile and run time. Do not assume `--release 24` on JDK 27 can provide JDK 24's incubator API: `--release` primarily targets standard Java SE APIs.

## 5. `VectorSpecies`: the key to portability

A **species** combines an **element type** and a **vector shape**. For example:

```text
FloatVector.SPECIES_128   -> 128 bit / 32 bit = 4 float lanes
FloatVector.SPECIES_256   -> 256 bit / 32 bit = 8 float lanes
FloatVector.SPECIES_512   -> 512 bit / 32 bit = 16 float lanes
FloatVector.SPECIES_PREFERRED -> chosen by JVM for the platform
```

Prefer `SPECIES_PREFERRED` (or `VectorSpecies.ofPreferred(...)`) when an application runs across diverse CPUs. Do not hardcode `SPECIES_512` just because a laptop has AVX-512: another machine lacking that instruction set may fall back to scalar execution and show no performance improvement.

Vector operators generally require all operands to share the **same species**; check lengths/shapes when combining vectors from different sources. `VectorSpecies.loopBound(length)` computes the bound covering full-lane chunks; the tail shorter than `species.length()` must be handled via scalar or masked operations. Do not replace `loopBound` with bit-twiddling that assumes lane count is always a power of two for all shapes.

### 5.1. Complete example: pairwise multiplication of two float arrays

Create `VectorMultiply.java`:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private static void validate(float[] a, float[] b, float[] out) {
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("Arrays must have the same length");
        }
    }

    static void scalar(float[] a, float[] b, float[] out) {
        validate(a, b, out);
        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] * b[i];
        }
    }

    static void vector(float[] a, float[] b, float[] out) {
        validate(a, b, out);
        int i = 0;
        int limit = SPECIES.loopBound(a.length);

        for (; i < limit; i += SPECIES.length()) {
            FloatVector left = FloatVector.fromArray(SPECIES, a, i);
            FloatVector right = FloatVector.fromArray(SPECIES, b, i);
            left.mul(right).intoArray(out, i);
        }

        // Tail: remaining elements after the vector loop.
        for (; i < a.length; i++) {
            out[i] = a[i] * b[i];
        }
    }

    public static void main(String[] args) {
        float[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        float[] b = {9, 8, 7, 6, 5, 4, 3, 2, 1};
        float[] expected = new float[a.length];
        float[] actual = new float[a.length];

        scalar(a, b, expected);
        vector(a, b, actual);
        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Vector result differs from scalar");
        }

        System.out.println("Species: " + SPECIES);
        System.out.println(Arrays.toString(actual));
        // [9.0, 16.0, 21.0, 24.0, 25.0, 24.0, 21.0, 16.0, 9.0]
    }
}
```

```text
javac --add-modules jdk.incubator.vector VectorMultiply.java
java --add-modules jdk.incubator.vector VectorMultiply
```

The vector loop processes full-lane chunks; the scalar loop handles the **tail**. If the array is empty or shorter than one vector, the SIMD loop may not execute, yet the result remains correct. The code **does not assume** SIMD instructions are definitely emitted. HotSpot may auto-vectorize the scalar branch as well, so do not use this nine-element example as a benchmark.

### 5.2. Masked tail alternative

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

// Place the members below inside a class.
static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

static void multiplyMasked(float[] a, float[] b, float[] out) {
    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Lengths differ");
    }
    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Float> m = SPECIES.indexInRange(i, a.length);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, m);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, m);
        va.mul(vb).intoArray(out, i, m);
    }
}
```

The mask marks lanes within the array bounds; the `fromArray(..., mask)` and `intoArray(..., mask)` overloads prevent out-of-bounds access. Invalid lanes receive default values on load and are not written back to the array. **A masked loop is not necessarily faster than vector + scalar tail**: mask implementations as of JDK 27 may use `blend` sequences or extra instructions.

## 6. Fallback: distinguishing a machine lacking SIMD from a runtime missing the module

**Scenario A — JDK has the module, but CPU/JIT does not emit SIMD:** The Vector API can still run using the default scalar implementation for operations that cannot be optimized. Data must yield correct results; performance may be equal to or lower than a scalar loop.

**Scenario B — JDK/runtime image does not contain or resolve the module:** A program **directly linked** to `jdk.incubator.vector` will be unable to load the required classes. Putting a scalar version inside the same class that references the Vector API **is not enough to guarantee** the application starts cleanly on a runtime missing the module.

Practical design when portability is needed:

```text
Application (standard Java API, e.g., float[] -> float[])
    |
    +-- ScalarImplementation (does not import jdk.incubator.vector)
    |
    +-- VectorImplementation (in a separate module/artifact, with incubator dependency)
           |
           +-- Selected only when runtime has the module and benchmarks prove benefit
```

The application should expose a **standard Java interface** to the rest of the system; keep classes using `FloatVector` in an optional adapter so they are easy to replace when a JDK changes the incubator API. Deployment configuration decides which adapter to use; do not treat `Class.forName(...)` or `SPECIES.length()` values as proof that the CPU is running SIMD.

## 7. Gradle, Maven, and containers/CI

### Gradle Kotlin DSL

Choose a JDK where the environment actually bundles the Vector API and pass the flag to both compiler and test/app JVMs. Example using **JDK 25 LTS where the Vector API is still incubating**:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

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

This is a **JDK 25** configuration example; if targeting JDK 24, select toolchain 24. Compile/test flags in Gradle **do not automatically propagate** to the production `java -jar` command. Do not casually set `options.release.set(24)` in a project compiling with JDK 25 and assume every JDK 24 incubator module is accessible: you need to build against the **exact JDK version that contains the non-standard module**.

### Maven

Maven Compiler Plugin:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <compilerArgs>
      <arg>--add-modules</arg>
      <arg>jdk.incubator.vector</arg>
    </compilerArgs>
  </configuration>
</plugin>
```

Maven Surefire:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <argLine>--add-modules jdk.incubator.vector</argLine>
  </configuration>
</plugin>
```

If `argLine` already has JaCoCo/agent flags, **merge** rather than overwrite them. Ensure `mvn -version`, the Java toolchain, and the JVM running tests follow the same version policy.

### Containers, `jlink`, and CI

- Verify the **JDK distribution/update and architecture** of the image; if using `jlink`, confirm the runtime image actually contains `jdk.incubator.vector`.
- For `linux/amd64` and `linux/arm64` images, run smoke/integration tests on each platform and observe the species. x64 CI does not prove NEON support or speed on AArch64.
- Vectorization capability depends on CPU flags visible to the **guest/container**; do not look only at the host CPU model.
- If you must run on Java 21 or a runtime without the matching incubator, use a standard Java scalar adapter or an appropriate build/runtime. Do not assume binary compatibility of incubator APIs from 24/27 with earlier rounds.
- Record `java` and `javac` versions, hardware targets, CPU flags, `SPECIES` output, unit test results, and benchmark results in release notes.

## 8. Benchmarking and numerical correctness

To determine whether the CPU actually benefits from the Vector API, you must measure. Printing `SPECIES_PREFERRED = 256-bit` alone **is not enough**, because the JIT may still use scalar fallback.

### 8.1. Reliable performance measurement workflow

1. Write a **simple scalar baseline** over primitive arrays (no boxing, no logging in the hot loop).
2. Compare **results** with the Vector API branch at sizes 0, 1, `lanes-1`, `lanes`, `lanes+1`, and large arrays; test length mismatches.
3. Use [JMH](https://openjdk.org/projects/code-tools/jmh/) for warmup, multiple forks/iterations, and ensuring computations are not eliminated by the JIT due to unused outputs. Do not benchmark with a single `System.nanoTime()` on a short array.
4. Run on the **same JVM vendor/update, CPU allocation, OS, and dataset**. Hold variables constant to compare scalar/vector.
5. If you need to prove SIMD instructions were emitted, use platform-appropriate profilers/hardware counters and disassembly; `-XX:+PrintCompilation` **does not** prove SIMD was generated.
6. Re-run on target x64/AVX2, x64/AVX-512, AArch64/NEON, and guest VMs. Compare CPU usage, latency, and GC as well.

| Scenario | Acceleration opportunity | Limitation |
| --- | --- | --- |
| Large primitive arrays, sequential access, lane-wise ops | Good | JVM may auto-vectorize scalar |
| Very short arrays | Usually low | Loop and setup overhead |
| Heavy transcendental `SIN`/`LOG` ops | Not guaranteed | Javadoc notes optimization for these is limited |
| Heavily conditional/masked code | ISA-dependent | Native AVX-512 masking remains limited as of JDK 27 |
| Random access, frequent cache misses | Likely low | Memory latency and bandwidth |
| Floating-point dot product / reduction | Potentially good | Changing addition order changes rounding |

### 8.2. Floating-point results may differ from scalar order

Independent lane-wise operations are usually straightforward to verify; however, reductions and fused operations such as FMA can **alter computation/rounding order** compared to a scalar loop. For `float`/`double`, define appropriate **absolute/relative/ULP tolerances**, and test `NaN`, ±Infinity, `+0.0/-0.0`, and overflow/underflow. For currency requiring exact decimal arithmetic, do not switch to `float` just to use SIMD; evaluate `BigDecimal` or fixed-point.

Do not assume AVX-512 or 512-bit width is always faster than 256-bit; it depends on CPU, data size, register pressure, and frequency throttling. Start with `SPECIES_PREFERRED` and measure to decide.

## 9. Common issues

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `package jdk.incubator.vector is not visible` | Module not resolved at compile time | Add `--add-modules jdk.incubator.vector`, check JDK |
| `Module jdk.incubator.vector not found` | Runtime image lacks module or wrong JDK | Check `java --list-modules` and the exact `java` binary |
| Incubating warning appears | Experimental API | Normal; document compatibility risk |
| Code runs correctly but no faster than scalar | JIT using scalar fallback or scalar already auto-vectorized | Use preferred species, measure with JMH, inspect generated instructions |
| Machine has AVX-512 but masked code isn't fast | Native mask instructions incomplete per Javadoc | Benchmark masked tail vs scalar tail |
| Wrong results at end of array | Tail unhandled or wrong mask | Use `loopBound`/`indexInRange` and test boundary lengths |
| `IndexOutOfBoundsException` | Unmasked `fromArray` used with fewer than lane count left | Masked load/store or scalar tail |
| Reduction differs in last few digits | Addition order, rounding, FMA | Define tolerance or suitable numerical algorithm |
| Differences between x64 and ARM64 | Different preferred species, intrinsics, and CPUs | Benchmark and test on both platforms |
| `--enable-preview` fails to compile | Confusing preview with incubator | Use `--add-modules` and a JDK containing the module |

## 10. Selection checklist for new projects

- [ ] Noted that Vector API is **JEP 489 in JDK 24** and **JEP 537 in JDK 27**, both in incubator status.
- [ ] JDK/runtime image includes `jdk.incubator.vector` and it is properly enabled in compiler/JVM.
- [ ] An independent scalar implementation exists if the product must run where the module is absent.
- [ ] Identified the CPU/ISA actually visible to the runtime; did not infer from generic x64/arm64 labels.
- [ ] Selected `SPECIES_PREFERRED`; handled empty arrays, tails, mismatched lengths, and masked operations.
- [ ] Checked AVX2/AVX-512/NEON conditions and native masking/SVE limitations in the exact JDK docs.
- [ ] Measured with JMH on real workloads against scalar, accounting for JIT auto-vectorization.
- [ ] Defined float/double precision policies, including reductions and special values.
- [ ] Did not expose incubator types in stable public APIs unless required; used a separate adapter.
- [ ] Re-ran compile, unit/integration tests, and benchmarks when changing JDK/vendor/CPU.
- [ ] For systems requiring a stable Java SE API, chose standard Java or proven libraries instead of defaulting to an incubator dependency.

## Official references

1. [JEP 489 — Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): status in **JDK 24**.
2. [JEP 508](https://openjdk.org/jeps/508), [JEP 529](https://openjdk.org/jeps/529), [JEP 537 — Twelfth Incubator](https://openjdk.org/jeps/537): incubation rounds through **JDK 27**.
3. [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) and [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirm non-final status.
4. [Javadoc JDK 24 — module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html) and [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).
5. [Javadoc JDK 24 — package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): masked loads, `loopBound`, and scalar fallback.
6. [Javadoc JDK 27 — `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): optimized CPU platforms, AVX-512 masking and SVE limitations.
7. [Javadoc JDK 24 — `VectorSpecies`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): preferred species and shape selection.
8. [JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): rules for non-standardized modules.
9. [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/): microbenchmarking under JIT.

> **Takeaway:** `jdk.incubator.vector` remains in **incubator status through JDK 27**. Having a SIMD-capable CPU is a necessary condition for hardware optimization, but **not sufficient**: you need a JDK with the module, suitable CPU/OS, proper species, JIT instruction emission, and benchmarks on real workloads. Code must include tail handling, numerical verification, and a scalar fallback when long-term compatibility is required.
