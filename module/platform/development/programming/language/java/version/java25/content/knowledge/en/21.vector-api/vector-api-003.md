# Configuring the Incubator Module and Checking JVM and Hardware Support

## 1. Objectives and status of the Vector API

The **Vector API** provides types and operations to express SIMD (Single Instruction, Multiple Data) computations: a single operation is applied simultaneously across multiple data lanes. The JVM can compile vector operations into CPU SIMD instructions, such as AVX on Intel/AMD x64 or NEON on ARM AArch64.

In module **JAVA_VERSION_JAVA25**, this lesson focuses on configuring the incubator module and inspecting the environment before evaluating performance:

- Verify whether the `jdk.incubator.vector` module is present in the JDK in use.
- Add the module when compiling and running an application placed on the classpath.
- Declare the dependency in `module-info.java` when the application uses the Java Platform Module System.
- Inspect the CPU features recognized by HotSpot and the vector species preferred by the runtime.
- Distinguish between a CPU having SIMD and the JVM actually generating vector code for a specific operation.
- Handle cases where the API runs without hardware acceleration.

### Status across JDK releases

The Vector API is an **incubator API**, not a finalized Java SE API and not a preview language feature.

| JDK | JEP | Status |
|---|---|---|
| JDK 25 | JEP 508 | Tenth Incubator |
| JDK 26 | JEP 529 | Eleventh Incubator |
| JDK 27 | JEP 537 | Twelfth Incubator |

As of 27/11/2026, the Vector API is still incubating. JEP 537 continues maintaining the API in JDK 27; the API has not yet become a final feature. Continued incubation relates to value object changes in Project Valhalla that the Vector API expects to leverage when appropriate.

**Example scope:** configuration commands and APIs in this lesson are written for JDK 25 using JEP 508. When using JDK 26 or JDK 27, compile with the target JDK and read the module documentation for that release. Do not assume every incubator version has binary compatibility like a finalized Java SE API.

## 2. Understanding the jdk.incubator.vector module

The Vector API resides in the module:

```text
jdk.incubator.vector
```

This module exports the package:

```text
jdk.incubator.vector
```

Commonly used types:

| Type | Role |
|---|---|
| `Vector` | Base class representing a vector with multiple lanes |
| `IntVector` | Vector of `int` values |
| `LongVector` | Vector of `long` values |
| `FloatVector` | Vector of `float` values |
| `DoubleVector` | Vector of `double` values |
| `VectorSpecies` | Selects element type and vector shape |
| `VectorShape` | Represents vector bit width |
| `VectorMask` | Mask selecting lanes to be processed |
| `VectorShuffle` | Permutes or rearranges lanes |
| `VectorOperators` | Lane-wise operators such as addition, comparison, conversion |

The module name starting with `jdk.` indicates it is a JDK-provided module. An incubator module may change its API or be removed in a future release. It is not guaranteed to be present in every Java runtime implementation or every custom runtime image built with `jlink`.

### How does incubator differ from preview?

| Mechanism | How to enable | Meaning |
|---|---|---|
| Incubator module | `--add-modules jdk.incubator.vector` or declaring `requires` | Adds a non-final module/API to the module graph |
| Preview language/API feature | `--enable-preview` | Enables preview features of the exact JDK release |

For the Vector API, use **module configuration**. Do not add `--enable-preview` just because the API is incubating. These two mechanisms address different concerns.

## 3. Checking whether the JDK provides the module

Before modifying the build, verify which JDK the shell invokes:

```bash
java -version
javac -version
```

Check the module list:

```bash
java --list-modules | grep jdk.incubator.vector
```

On Windows PowerShell:

```powershell
java --list-modules | Select-String "jdk.incubator.vector"
```

If the module appears, inspect its module descriptor:

```bash
java --describe-module jdk.incubator.vector
```

This command confirms that the module is in the runtime image and exports the package. If the module is missing:

1. Check whether `java` and `javac` belong to the same JDK distribution/version.
2. Confirm you are using a full JDK rather than a custom stripped-down runtime image.
3. Check whether the vendor/build provides the Vector API module per their distribution configuration.
4. If using a custom runtime built with `jlink`, confirm the module was included in the image.

Do not try to fix a “module not found” error by downloading a standalone Vector API JAR from Maven Central. The Vector API is a module bundled with the JDK; choose an appropriate JDK containing the module.

## 4. Compiling and running an application on the classpath

For applications without `module-info.java`, the incubator module is not automatically resolved just because source code imports its package. The module must be added at both compile time and runtime.

Suppose we have `src/VectorProbe.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorProbe {
    public static void main(String[] args) {
        VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;

        System.out.printf(
            "shape=%s, bits=%d, lanes=%d%n",
            species.vectorShape(),
            species.vectorBitSize(),
            species.length()
        );
    }
}
```

Compile with JDK 25:

```bash
javac --release 25 \
  --add-modules jdk.incubator.vector \
  -d out src/VectorProbe.java
```

Run:

```bash
java --add-modules jdk.incubator.vector \
  -cp out VectorProbe
```

Explanation:

- `--release 25` compiles source targeting Java SE 25.
- `--add-modules jdk.incubator.vector` adds the incubator module to the module graph.
- When the application is on the classpath, classes in the unnamed module need to read the resolved incubator module.
- Must be configured at both compile time and runtime. Successful compilation does not mean runtime resolves the module automatically.

When running, the JDK may print a warning stating that an incubator module is being used. This is an API status notice, not a compile or runtime error.

## 5. Declaring the dependency when using named modules

If the application has `module-info.java`, declare the dependency directly:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Example directory structure:

```text
src/
  com.example.vectorapp/
    module-info.java
    com/example/vectorapp/Main.java
```

Class `Main.java`:

```java
package com.example.vectorapp;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class Main {
    public static void main(String[] args) {
        VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;
        System.out.println(species);
    }
}
```

Compile the module:

```bash
javac --release 25 \
  --module-source-path src \
  -d out \
  -m com.example.vectorapp
```

Run the module:

```bash
java --module-path out \
  -m com.example.vectorapp/com.example.vectorapp.Main
```

Because the descriptor includes `requires jdk.incubator.vector`, the module system resolves that dependency when resolving the application. If the module cannot be found, verify the JDK compiler/runtime and module image in use.

**Do not add `requires transitive` just so your application can call the Vector API.** Use standard `requires` when the dependency serves only internal implementation. Only consider re-exporting the dependency if the module's public API actually forces consumers to read types from the incubator module; such a design increases coupling to a non-final API.

## 6. Build tool and IDE configuration

The module configuration must be applied wherever the compiler or JVM executes. Adding imports in source code alone is insufficient.

### Gradle (Groovy DSL), classpath application

```groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 25
    options.compilerArgs += [
        "--add-modules",
        "jdk.incubator.vector"
    ]
}

tasks.withType(Test).configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}

tasks.withType(JavaExec).configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}
```

If using Gradle Kotlin DSL, the configuration syntax will differ accordingly; keep the same two JVM arguments `--add-modules` and `jdk.incubator.vector`.

### Maven, classpath application

In `maven-compiler-plugin`, add compiler arguments:

```xml
<configuration>
    <release>25</release>
    <compilerArgs>
        <arg>--add-modules</arg>
        <arg>jdk.incubator.vector</arg>
    </compilerArgs>
</configuration>
```

For forked test JVMs, additionally configure the VM argument `--add-modules jdk.incubator.vector` in the test runner plugin (for example `maven-surefire-plugin`). For applications executed via a separate plugin or launcher, ensure the launched JVM also receives this option.

### IDE

In Run/Debug configurations:

1. Select JDK 25 as the Project SDK/Gradle JVM/Maven JDK.
2. Add `--add-modules jdk.incubator.vector` to VM options if running on the classpath.
3. Add the same module option to the test runner configuration if tests run in a separate JVM.
4. If using a named module, keep `requires jdk.incubator.vector` in the module descriptor.
5. Verify startup logs show the right JDK and module.

A working IDE configuration does not prove CI or production has the same VM options. Inspect the build and launch scripts committed or generated in the pipeline.

## 7. Checking CPU features recognized by HotSpot

Three layers must be distinguished:

1. **Physical/virtual CPU has SIMD features:** for example AVX2, AVX-512, or NEON.
2. **OS and JVM can use those features:** CPU features may be masked by a hypervisor, VM, or system configuration.
3. **JIT actually emits vector instructions for a specific method:** still depends on shape, operation, profile, compilation, and implementation limitations.

On HotSpot, inspect CPU information at JVM startup:

```bash
java -Xlog:os+cpu=info -version
```

This log shows the architecture and CPU features recognized by the JVM. It is usually more useful evidence than merely reading the host CPU model name.

On Linux, you can check further:

```bash
lscpu
grep -m1 -E 'flags|Features' /proc/cpuinfo
```

- On x86-64, look for flags like `avx2`, `avx512f`, and related extensions.
- On AArch64, look for the `asimd` feature (Advanced SIMD, commonly known as NEON).
- Inside containers/VMs, output may reflect CPU features exposed to the guest, not necessarily the full host capabilities.

If the CPU model supports AVX-512 but the JVM does not report the corresponding features, do not conclude the Vector API is running AVX-512. Check BIOS/OS, hypervisor, VM CPU model, and JDK build before investigating code.

## 8. Which hardware is optimized in JDK 25?

The JDK 25 Vector API documentation describes the best-optimized platforms as follows:

| Platform | Support described in JDK 25 | Notes |
|---|---|---|
| Intel/AMD x64 | AVX2 through AVX-512 | AVX-512 mask-register operations and mask-accepting hardware instructions are not yet supported by the implementation |
| ARM AArch64 | NEON | This is the supported SIMD path in the implementation |
| ARM SVE | API is designed to support SVE | JDK 25 does not yet have a corresponding SVE implementation |
| Platforms without suitable SIMD | Scalar fallback | API still executes correctly, typically with no vector speedup |

This list describes the JDK 25 implementation status, not a permanent limitation of the Vector API. CPU features and backends may change in later JDK releases.

**Do not infer “CPU has vector registers” means “every Vector API operation has a corresponding SIMD instruction”.** Some operations or mask patterns may not yet be optimally mapped on a specific architecture.

## 9. Checking preferred species and vector shape

The Vector API uses `VectorSpecies` to represent the combination of element type and vector shape.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class SpeciesProbe {
    public static void main(String[] args) {
        VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;

        System.out.println("species       = " + species);
        System.out.println("shape         = " + species.vectorShape());
        System.out.println("vector bits   = " + species.vectorBitSize());
        System.out.println("lane size     = " + species.elementSize());
        System.out.println("lane count    = " + species.length());
    }
}
```

Values to understand:

- **Element size:** bits per lane, e.g., `float` is 32 bits.
- **Vector bit size:** total bits in the vector.
- **Lane count:** number of elements processable in one vector, equal to vector bit size divided by element size.
- **Vector shape:** vector width represented by the species.

`FloatVector.SPECIES_PREFERRED` chooses the platform-preferred species for `float`. Per the API, the preferred species is chosen by the largest shape satisfying constraints for supporting lane types; preferred species across different element types share the same underlying shape to facilitate reinterpretation.

This is a more general style than hard-coding `SPECIES_512`. A machine with only 256-bit vector width may fail to emit vector instructions for a 512-bit species; the implementation will use scalar fallback for operations that cannot compile into vector instructions.

## 10. Do not hard-code shapes without measured justification

The Vector API provides fixed species such as:

- `FloatVector.SPECIES_128`
- `FloatVector.SPECIES_256`
- `FloatVector.SPECIES_512`
- `FloatVector.SPECIES_MAX`
- `FloatVector.SPECIES_PREFERRED`

Fixed shapes are useful when controlling a specific experiment. In general code, start with `SPECIES_PREFERRED`.

Do not assume:

- Every CPU supports 512-bit vectors.
- Every vector shape supports all lane types equally.
- `SPECIES_MAX` is always the fastest choice.
- Lane count is always a power of two.
- A larger shape is always faster.

The API documentation advises against depending on a specific shape because unsupported shapes can cause operations to run scalar fallbacks or become slower. Use `species.loopBound(length)` to compute the elements processed by the vector loop; do not compute it manually via bit masks assuming lane count is a power of two.

## 11. Functional verification and handling array tail elements

A vector loop must handle leftover elements when the array length is not divisible by the lane count. Two common approaches exist:

- Use `VectorMask` to process only lanes within bounds.
- Use `loopBound` for the vector loop and then process the remainder with a scalar loop.

Example adding two `float` arrays:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorAdd {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void add(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            FloatVector vr = va.add(vb);
            vr.intoArray(result, i);
        }

        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
    }
}
```

Compile and run using the classpath steps in section 4. The final scalar loop ensures all elements are processed without reading out of array bounds.

If you want to use a mask, create it with `SPECIES.indexInRange(offset, limit)` and pass the mask to `fromArray` and `intoArray`. For very large arrays, an unmasked vector loop plus scalar tail may be more optimal than constructing a mask on every iteration; measure on real workloads.

## 12. Why is the module enabled yet the program is no faster?

Having the module in the module graph only proves that code can access the API. It does not prove hardware SIMD was used.

| Symptom | Possible cause | How to check |
|---|---|---|
| Compile reports package not found | Module not resolved at compile time | Add `--add-modules` or `requires` |
| Runtime reports package/module not readable | Runtime did not resolve module or module descriptor lacks dependency | Check `--add-modules`, `requires`, and exact runtime |
| Program runs as slow as scalar | CPU lacks suitable SIMD, unsupported shape, or workload too small | Inspect `-Xlog:os+cpu=info` and preferred species |
| Species is 512-bit but CPU supports only 256-bit | Code chose too wide a shape | Use `SPECIES_PREFERRED` or a supported shape |
| Benchmark fluctuates in speed | JIT not warmed up, CPU frequency, thermal throttling, or varying workloads | Use JMH, multiple forks, and consistent conditions |
| Vector loop is fast but overall program is not | Memory bandwidth, copying, allocation, or other scalar parts dominate | Profile the entire workload |
| API works on CPU without SIMD support | Scalar fallback is executing | Functionally correct, does not imply acceleration |

The Vector API depends on the runtime's dynamic compilation capabilities. The package includes default scalar implementations for operations that cannot be compiled into vector instructions. This is why the API executes properly on hardware without dedicated SIMD.

## 13. Verifying performance reproducibly

Before keeping the Vector API in a hot path:

1. Write a simple scalar baseline and verify correct results.
2. Write the vector version using preferred species and a scalar tail.
3. Use the same inputs, array sizes, and data distribution.
4. Warm up sufficiently so the JIT compiles hot methods.
5. Use JMH or a proper benchmark harness instead of single-shot timing in `main`.
6. Run multiple forks/iterations, keeping JDK, CPU, heap, and runtime flags consistent.
7. Compare throughput, latency, allocation, and CPU utilization.
8. Test small, medium, and large data sizes; SIMD overhead may not pay off for small arrays.
9. Check numerical error if operations alter addition/multiplication order or use reductions.
10. Re-measure on each target CPU architecture.

Do not use results on an AVX-512 laptop to claim the same code will speed up similarly on ARM NEON. Vector shapes, instruction sets, memory bandwidth, and JIT backends vary across platforms.

## 14. Keeping the incubator dependency replaceable

Because the Vector API is not yet final, design so it can be replaced if the API changes:

- Keep code depending on `jdk.incubator.vector` in an isolated package or module.
- Expose a stable business interface, such as `ArrayMath` or `ImageKernel`.
- Provide a scalar implementation as a baseline and fallback.
- Do not expose `Vector`, `VectorSpecies`, or `VectorMask` in public APIs unless consumers truly need an incubator dependency.
- Pin the JDK/toolchain in builds and tests; deliberately update dependencies along with the JDK.
- When upgrading JDKs, recompile and run correctness/performance tests rather than assuming binary compatibility.
- Verify custom runtime images include the `jdk.incubator.vector` module.

Incubator does not mean the API is obsolete. The feature continues active development in JDK 27, but its contract and compatibility do not yet carry the guarantees of finalized Java SE APIs. Use it only when measured benefits justify tracking changes.

## 15. Lab exercise: verifying module, CPU, and species

### Step 1 — Check JDK and module

```bash
java -version
javac -version
java --list-modules | grep jdk.incubator.vector
java --describe-module jdk.incubator.vector
```

On Windows PowerShell, replace `grep` with `Select-String`.

### Step 2 — Inspect HotSpot CPU features

```bash
java -Xlog:os+cpu=info -version
```

Record the architecture and features recognized by the JVM. If running inside a container, also record the CPU model/features visible to the guest.

### Step 3 — Compile and run SpeciesProbe

```bash
javac --release 25 --add-modules jdk.incubator.vector -d out src/SpeciesProbe.java
java --add-modules jdk.incubator.vector -cp out SpeciesProbe
```

Record the vector shape, vector bit size, element size, and lane count.

### Step 4 — Run vector addition

Compile and run `VectorAdd`. Use arrays smaller than one vector, equal to exactly one vector, one element larger than one vector, not divisible by lane count, and large enough for meaningful performance measurement.

Compare every element against the scalar reference, including the tail.

### Step 5 — Classify the observations

| Observation | Conclusion |
|---|---|
| Module missing in runtime | JDK/build or custom image does not provide the module |
| Module present but compile fails | Module unresolved or compiler is using a different JDK |
| Module present, reasonable species, correct output | Configuration and basic functionality are working |
| CPU has SIMD, suitable species | Environment satisfies conditions for JIT to emit SIMD |
| No suitable SIMD | Program still runs via scalar implementation |
| Benchmark shows no improvement | No justification to keep vector implementation yet; revisit workload and JIT |

Do not conclude SIMD was generated solely from the species value. To confirm performance, benchmark; to confirm specific instructions, inspect JIT machine code using tools appropriate for the JDK/platform and corresponding symbols/disassembler.

## 16. Configuration checklist before adding to a pipeline

- [ ] JDK release/vendor pinned for compile and run.
- [ ] Confirmed `jdk.incubator.vector` module exists via `--list-modules`.
- [ ] Understand that Vector API is an incubator module, not a preview feature.
- [ ] `--enable-preview` is not enabled solely to use the Vector API.
- [ ] Classpath applications add `--add-modules jdk.incubator.vector` at compile and runtime.
- [ ] Named module applications declare `requires jdk.incubator.vector`.
- [ ] Test runner, IDE, service launcher, and CI receive the right module option.
- [ ] Custom runtime images include the incubator module.
- [ ] Use `-Xlog:os+cpu=info` to inspect CPU features recognized by the JVM.
- [ ] Verify architecture and actual SIMD features inside VMs/containers.
- [ ] Use `SPECIES_PREFERRED` for general code; choose fixed shapes only when measured.
- [ ] Handle leftover elements with a mask or scalar tail.
- [ ] Do not treat species width as proof that the JIT emitted SIMD instructions.
- [ ] Maintain a scalar baseline and correctness tests.
- [ ] Benchmark multiple data sizes, warm-up, multiple forks, and multiple architectures.
- [ ] Keep the incubator dependency inside a replaceable implementation.
- [ ] Re-read Vector API documentation when upgrading JDKs since incubator APIs can change.

### Official references

1. [JEP 508 — Vector API (Tenth Incubator, JDK 25)](https://openjdk.org/jeps/508)
2. [Oracle Java SE 25 — Module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/module-summary.html)
3. [Oracle Java SE 25 — Package jdk.incubator.vector, Performance Notes and Hardware Dependencies](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
4. [Oracle Java SE 25 — VectorSpecies](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
5. [Oracle Java SE 25 — VectorShape](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html)
6. [Oracle Java SE 25 — FloatVector](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
7. [Oracle Java SE 25 — javac command and --add-modules](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
8. [Oracle Java SE 25 — java command and --add-modules](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
9. [JEP 529 — Vector API (Eleventh Incubator, JDK 26)](https://openjdk.org/jeps/529)
10. [JEP 537 — Vector API (Twelfth Incubator, JDK 27)](https://openjdk.org/jeps/537)
11. [Oracle Java SE 26 — Vector API (Eleventh Incubator)](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
12. [Oracle Java SE 27 — Vector API (Twelfth Incubator)](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
