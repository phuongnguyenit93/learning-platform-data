# Adding an Incubator Module and Checking Supported Platforms in Java 27

Not every API shipped with a JDK carries the same compatibility commitment. Some features are standardized and ready for ordinary applications; some **preview** features require enabling experimental language or JVM modes; and some APIs are released in **incubator modules** so the community can experiment, benchmark performance, and send feedback before deciding on a final design.

In the **Controlled Experimental Features** chapter of the **Java 27** curriculum, this lesson explains how to **identify, add, and verify an incubator module** on the right JDK, how to declare it for `javac`, `java`, Gradle/Maven, and CI, and how to determine **which platforms actually include the module and can accelerate it**. Successfully loading the module proves only one technical condition; it does not prove that the API is stable or will achieve optimal performance on every CPU.

**Java 27 specific status:** The Vector API remains in its **twelfth incubator**, under **JEP 537**, distributed under module name `jdk.incubator.vector`. Official module documentation clearly marks this API as **unstable and subject to removal in a future JDK release**. Under the academic constraint of using only currently applicable knowledge, this lesson uses **Java 27-accurate** examples while intentionally isolating them within **controlled experiments**. Stable implementation paths should still use official non-incubating Java APIs, unless the organization explicitly accepts, controls, and tests incubator dependency risk.

Official sources: [Oracle JDK 27 — Module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html), [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html), [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537).

## 1. What is an incubator module?

An **incubator module** is a Java Platform Module System (JPMS) module provided with a JDK distribution to let developers use experimental APIs. Unlike external libraries fetched from a dependency repository, Java 27's `jdk.incubator.vector` module resides inside **a JDK installation or runtime image that includes it**.

~~~~text
JDK 27 (full, includes Vector module)
│
├── java.base                  Core Java APIs
├── java.logging               Standard Java APIs
├── ...
└── jdk.incubator.vector       Incubating Vector API
        │
        └── jdk.incubator.vector.IntVector,
            FloatVector, VectorSpecies, VectorMask ...
~~~~

**Three statements that must be kept separate:**

1. **The module is present in the JDK:** the module system *observes* `jdk.incubator.vector` among system modules.
2. **The module is resolved:** the module is in the running program's **module graph**, typically after specifying `--add-modules` or being required by another module via `requires`.
3. **The feature is effective on the current CPU:** the implementation can compile vector operations into optimal SIMD instructions; this depends on architecture, CPU flags, the JIT compiler, data characteristics, and other operational conditions.

A module **can be present without being resolved**. A module **can be resolved without delivering clear performance gains** on the current hardware. Do not equate all three with "well supported".

### 1.1. Incubator is not a stable API

The Java 27 Vector API remains marked *Incubating Feature*. Code compiled on Java 27 may require changes when moving to a future Java version if the module changes signatures, renames, is standardized into another module, or is removed from the JDK.

These properties must be accounted for in design:

- **No long-term compatibility commitment** equivalent to finalized Java SE APIs.
- Module or package names may change; do not "freeze" this dependency like a stable library.
- Stripped-down runtime images may **omit** the module even though a full JDK of the same major version includes it.
- Build, test, run, and packaging flags must be **consistent**.
- Policies are needed for enabling experiments, measurement, compatibility, and how to **exit the incubator dependency**.

### 1.2. Comparing stable, preview, and incubator

| Feature type | Java 27 example | Basic enablement | Commitment level |
| --- | --- | --- | --- |
| **Stable** | `java.util.concurrent.CompletableFuture`, `java.lang.foreign.Arena`, virtual threads | Use normally; no preview/incubator flags needed | Finalized API per release contract |
| **Preview** | Structured Concurrency under JEP 533 in Java 27 | `--enable-preview` with matching compiler and runtime release | Experimental; subject to change |
| **Incubator module** | `jdk.incubator.vector` — JEP 537 | `--add-modules jdk.incubator.vector` when resolving the module | Experimental API; may change or be removed |
| **JVM experimental flag** | VM flags marked experimental, if any | HotSpot-specific flag mechanism, when supported by the JVM | Not synonymous with a JPMS incubator module |

**Important note:** `--enable-preview` is **not** the flag to enable the Vector API. Conversely, `--add-modules jdk.incubator.vector` does **not** enable Java 27 preview features. The two mechanisms have different purposes and conditions.

Illustrative example of two invocations that **do not substitute for each other**:

~~~~text
# Incubator module; --enable-preview is not needed just to use the Vector API:
javac --release 27 --add-modules jdk.incubator.vector VectorExperiment.java
java --add-modules jdk.incubator.vector VectorExperiment

# Only for comparing preview syntax; DO NOT use for the Vector API:
# javac --enable-preview --release 27 PreviewDemo.java
# java --enable-preview PreviewDemo
~~~~

**Do not blindly add `--enable-preview` or `--add-exports` when hitting compile errors** without understanding the root cause. `--add-exports` addresses special module encapsulation cases and is **not a valid way to turn an incubating module into a stable API**.

## 2. Confirming JDK 27 has the required module

### 2.1. Checking Java and compiler versions

~~~~text
java --version
javac --version
~~~~

Output must show JDK/Java **27** if following the lesson examples. However, `java --version` only describes the `java` command invoked in the shell; in projects using Gradle, Maven, an IDE, or a custom runtime image, **the JDK actually compiling and the JVM actually running** may differ.

Do not assume "JDK major 27 = every vendor/installation contains the exact same modules" when using custom runtimes; check the **exact distribution or deployment image**.

### 2.2. Listing present modules

On Linux/macOS:

~~~~text
java --list-modules | grep '^jdk.incubator.vector@'
~~~~

In PowerShell:

~~~~powershell
java --list-modules | Select-String "^jdk\.incubator\.vector@"
~~~~

Sample output:

~~~~text
jdk.incubator.vector@27
~~~~

`--list-modules` shows the **observable modules** in the Java launcher's system module universe, not the list of modules already present in the **application's boot layer**. Nor does it confirm that SIMD instructions are in use.

If the check does not show the module:

1. Confirm the launcher points to the right JDK/runtime image.
2. Check whether the JDK distribution includes this module.
3. If using a `jlink` image, inspect the list of modules included in the image.
4. Do not rush to download a JAR named `jdk.incubator.vector` from an unknown source to "replace" the system module.

### 2.3. Inspecting the JPMS module descriptor

~~~~text
java --describe-module jdk.incubator.vector
~~~~

Depending on version/implementation, output can display the module, exported packages, and required modules. This is a way to **read runtime metadata** instead of guessing from JDK directory names.

If the launcher reports the module is not found, do not enable experimental flags in production CI. Determine whether the environment is missing the **module**, using the **wrong JDK**, or running a **custom image that stripped the module**.

### 2.4. `--validate-modules` and `--dry-run`

~~~~text
java --validate-modules
java --dry-run --add-modules jdk.incubator.vector -cp . VectorExperiment
~~~~

`--validate-modules` checks module system issues such as conflicting modules in the universe under consideration; it does not test vector calculations. `--dry-run` initializes the runtime and validates launcher configuration **without invoking `main`** — useful for verifying module flags once classes exist. The second command assumes `VectorExperiment.class` is on the current classpath.

Do not replace **unit tests** with `--dry-run`: it only validates part of the startup path.

## 3. Enabling an incubator module at compile time and runtime

### 3.1. Classpath applications: module resolution needed at two points

If the application is in the **unnamed module** (no `module-info.java`), a common example is:

~~~~text
# JDK 27, directory containing VectorExperiment.java:
javac --release 27 --add-modules jdk.incubator.vector VectorExperiment.java

# Using the JDK 27 runtime module:
java --add-modules jdk.incubator.vector -cp . VectorExperiment
~~~~

`--add-modules jdk.incubator.vector` instructs the module system to **add that module as a root during resolution**. `javac` can thus see the exported packages; `java` can thus resolve the module when the program runs.

In JDKs shipping incubator modules, the compiler/runtime may emit a **warning about using incubating module(s)**. This is an API-status warning, **not a SQL error, dependency error, or missing-module error**. Do not suppress warnings just to legitimize an unstable dependency.

**If the flag is added only at compile time** and omitted when running:

- The module may be absent from the boot layer.
- A class directly using the Vector API may fail to load or link, for example throwing `NoClassDefFoundError`, depending on when the JVM needs the class.
- Do not assume one exact exception in all scenarios; inspect the module graph and class loading.

**If the flag is added only at runtime** while the compiler could not resolve the module, `javac` may report the package is not visible or the module is missing from the graph. Fix the compile invocation.

### 3.2. `--module-path` is not a place to drop fake incubator JARs

`jdk.incubator.vector` is a **system module** in an appropriate full JDK 27. You generally **do not need to add the module as a Maven dependency or repackage a JMOD as a JAR**. `--module-path` is for **application/library modules** outside system modules when JPMS resolution is required.

Components:

| Component | Role |
| --- | --- |
| `--add-modules jdk.incubator.vector` | Adds the system module as a root |
| `--module-path /path/to/modules` | Specifies where to locate application/library modules |
| `module-info.java: requires jdk.incubator.vector;` | Declares an explicit dependency from a **named application module** |
| `--enable-preview` | Enables language/VM preview for the current release; does not enable incubator |

Placing a `jdk.incubator.vector.jar` downloaded from the Internet onto the classpath is **not the standard way to supply a system incubator module**; it also increases the risk of untrusted dependencies and ABI mismatches.

### 3.3. Named modules: use `requires` in `module-info.java`

For a JPMS application named `com.example.vectorlab`, declare:

~~~~java
// module-info.java
module com.example.vectorlab {
    requires jdk.incubator.vector;
}
~~~~

The `requires` directive informs the module graph of the dependency **from the application module to the incubator module**. Running the named module resolves its `requires` when the application module is a root, so **you do not always need to pass `--add-modules` again** for a module already directly `requires`-ed.

Example layout:

~~~~text
src/
  module-info.java
  com/example/vectorlab/Main.java
~~~~

Compile and run, assuming `Main` has a `main` method and JDK 27 actually includes the module:

~~~~text
javac --release 27 -d out src/module-info.java src/com/example/vectorlab/Main.java
java --module-path out --module com.example.vectorlab/com.example.vectorlab.Main
~~~~

This is **one single-module source layout**, not a Gradle/Maven command for every modular project. In multi-module builds, `--module-path`, `--module-source-path`, and task settings may differ. Application code using the Vector API still depends on that module's incubating status.

### 3.4. Reading JPMS errors accurately

| Message or symptom | Primary suspect | Action |
| --- | --- | --- |
| `package jdk.incubator.vector is not visible` | Module present but not resolved/read | Check `--add-modules` or `requires` |
| `module jdk.incubator.vector not found` | Wrong JDK/custom runtime or stripped module | Run `java --list-modules` on the exact launcher |
| `package jdk.incubator.vector does not exist` | Compiler JDK lacks the API or graph is wrong | Check toolchain/flags |
| Warning "using incubating module(s)" | Experimental API is in use | Record risk; do not treat as compile error |
| `NoClassDefFoundError` at runtime | Runtime graph lacks required module/class | Check launch flags/packaging |
| `UnsupportedClassVersionError` | JVM too old for bytecode | Check `javac --release` and runtime version |
| Program runs but is not fast | CPU/JIT/workload lacks SIMD advantage | Benchmark and inspect vector shape |

Exact messages may vary by JVM/version. Read the full stack trace, compiler arguments, and module introspection output before changing flags.

## 4. Checking modules via Java API, not only the shell

Applications or CI tools can self-check **module presence** and **module resolution** using the stable APIs `java.lang.module.ModuleFinder` and `java.lang.ModuleLayer`.

### 4.1. Complete `IncubatorPlatformProbe.java` program

~~~~java
import java.lang.module.ModuleFinder;
import java.util.Optional;

public final class IncubatorPlatformProbe {
    private static final String VECTOR_MODULE =
            "jdk.incubator.vector";

    public static void main(String[] args) {
        System.out.println("Java version: " + Runtime.version());
        System.out.println("Java feature: " +
                Runtime.version().feature());
        System.out.println("VM: " +
                System.getProperty("java.vm.name"));
        System.out.println("OS: " +
                System.getProperty("os.name"));
        System.out.println("Architecture: " +
                System.getProperty("os.arch"));

        boolean present = ModuleFinder.ofSystem()
                .find(VECTOR_MODULE)
                .isPresent();

        Optional<Module> resolved = ModuleLayer.boot()
                .findModule(VECTOR_MODULE);

        System.out.println("Module present in runtime: " + present);
        System.out.println("Module resolved in boot layer: " +
                resolved.isPresent());

        if (!present) {
            System.out.println(
                    "Do not run incubator experiment: module unavailable.");
        } else if (resolved.isEmpty()) {
            System.out.println(
                    "Available but not resolved: check --add-modules.");
        } else {
            System.out.println(
                    "Module resolved. SIMD performance is not yet verified.");
        }
    }
}
~~~~

This code **does not import any incubator API**, so it can be compiled and run on Java 27 without `--add-modules`:

~~~~text
javac --release 27 IncubatorPlatformProbe.java
java IncubatorPlatformProbe
java --add-modules jdk.incubator.vector IncubatorPlatformProbe
~~~~

On a full JDK 27 containing the Vector API, outputs from the two runs may look like:

~~~~text
# Without --add-modules:
Module present in runtime: true
Module resolved in boot layer: false

# With --add-modules:
Module present in runtime: true
Module resolved in boot layer: true
~~~~

These lines are **examples**, not a guaranteed output for every launch mode: when the module is required by another **named module** or under a different module graph configuration, it may already be resolved without adding it as a root in the illustrated way. If a custom runtime omits `jdk.incubator.vector`, `present=false`.

### 4.2. Each check measures a separate aspect

| Check | What it can verify | What it cannot prove |
| --- | --- | --- |
| `Runtime.version().feature() == 27` | Executing JVM is Java 27 | Whether the incubator module is packaged in the image |
| `ModuleFinder.ofSystem().find(NAME)` | Module can be found among system modules | Whether the module is resolved |
| `ModuleLayer.boot().findModule(NAME)` | Module is in the boot layer | Whether SIMD is JIT-optimized on this CPU |
| `System.getProperty("os.arch")` | Architecture reported by OS/JVM | Actual instruction flags or performance |
| `java --list-modules` | Set of modules advertised by the runtime | Whether the API is stable |
| Unit tests against scalar | Correctness of computation on tested cases | Performance gains or future API stability |
| Proper microbenchmark | Performance on measured workload/hardware | Performance in every production environment |

**Do not use `Class.forName("jdk.incubator.vector.IntVector")` as the primary detection mechanism** without understanding class loading/module resolution. It can fail because the module is unresolved even when installed in the JDK, leading to the false conclusion that "the JDK lacks the Vector API".

### 4.3. Do not let the check itself cause class loading failures

An environment probe must **not import or initialize** classes in `jdk.incubator.vector` while deciding whether the module is available. `IncubatorPlatformProbe` uses only **stable APIs from `java.base`**, making it dependency-safe with respect to the incubator module itself.

If the probe class has a field or static initializer directly referencing `IntVector`, a JVM lacking the module may fail during load/link/initialize **before** the code ever reports that the module is absent.

## 5. Supported platforms: execution capability vs. SIMD acceleration

The Vector API lets you write operations in **SIMD — Single Instruction, Multiple Data**: a vector holds multiple *lanes* of the same primitive type, and operations apply lane-wise. In JDK 27, the module is documented to execute correctly even on platforms without dedicated SIMD instructions, though **performance benefits are not guaranteed**.

### 5.1. Optimized platforms documented in Vector API Javadoc

Java 27's `Vector` Javadoc states that the implementation is currently best optimized on:

| Architecture | Documented acceleration support | Notes |
| --- | --- | --- |
| **x64** | CPUs supporting **AVX2** and up to **AVX-512** | Some masking/instruction features have limitations |
| **AArch64** | **NEON** | API is designed with SVE in mind, though specific SVE optimization paths are not yet fully implemented per current docs |
| Other platforms or no suitable SIMD | API can still execute accurately | **No special performance expectations** |

This is an **implementation description as of Java 27**, not a hardware acceleration contract across every vendor/JVM/CPU. Specifics may change in subsequent JDK releases; do not hardcode application logic assuming "ARM always uses SVE" or "x64 always has AVX-512".

### 5.2. CPU architecture is insufficient to confirm instruction sets

~~~~java
System.out.println(System.getProperty("os.arch"));
~~~~

`os.arch` may return values like `amd64`, `x86_64`, or `aarch64` depending on the environment. However, this value **does not report CPU feature flags**. For instance, two x64 CPUs may differ in AVX2/AVX-512 support; virtualization/container environments can also mask CPU features.

If performance is an acceptance criterion, you must:

1. Record the exact **JDK vendor/update and JVM implementation**.
2. Record OS/architecture and CPU capabilities using reliable system tools.
3. Verify **correctness of results**.
4. Run benchmarks after warm-up on representative workloads.
5. Verify results on each target environment rather than inferring from generic CPU names.

### 5.3. Vector species is a runtime-selected parameter

`VectorSpecies<E>` describes element type, lane count, and vector shape. Java 27 provides:

~~~~java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

System.out.println("Lanes: " + species.length());
System.out.println("Bits: " + species.vectorBitSize());
System.out.println("Shape: " + species.vectorShape());
~~~~

This snippet must reside in a method/class compiled with `--add-modules jdk.incubator.vector`. The value of `SPECIES_PREFERRED` is chosen for the **running platform**, not a predictable constant lane count across every machine.

Do not force every machine to use `SPECIES_512` to "optimize". When hardware lacks matching capabilities, a hardcoded choice can hurt efficiency or add execution overhead. For cross-platform experiments, `SPECIES_PREFERRED` is usually a sensible starting point for evaluation.

**Do not cite `species.isSupported()` as a general API**: Java 27's `VectorSpecies` interface documents `length`, `loopBound`, `vectorBitSize`, and other APIs, but has no boolean check method like that to decide overall CPU run/acceleration capability.

### 5.4. Only benchmarking confirms real gains

A scalar loop may already be auto-optimized/vectorized by HotSpot in several cases. Conversely, using the Vector API can introduce overhead for small data, branch-heavy operations, or memory-bound workloads. Do not conclude "using Vector API = always faster".

Performance evaluation requires warm-up, preventing dead-code elimination, controlling GC, data, and CPU frequency, measuring appropriate latency/throughput, and comparing against an **optimized scalar implementation**. Tools such as **JMH** help structure microbenchmarks; use an approved JMH version rather than writing a single `System.nanoTime()` measurement and announcing speedup factors.

## 6. Complete example: adding two arrays with Vector API and scalar fallback

The code below uses only `jdk.incubator.vector.IntVector` and `VectorSpecies` per JDK 27; **no preview APIs are used**. Save as `VectorExperiment.java` in a separate experiment directory.

~~~~java
import java.util.Arrays;
import java.util.Objects;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorExperiment {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    private VectorExperiment() {
    }

    static int[] addScalar(int[] left, int[] right) {
        checkInputs(left, right);
        int[] result = new int[left.length];

        for (int i = 0; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }
        return result;
    }

    static int[] addVector(int[] left, int[] right) {
        checkInputs(left, right);
        int[] result = new int[left.length];

        int laneCount = SPECIES.length();
        int bound = SPECIES.loopBound(left.length);
        int i = 0;

        for (; i < bound; i += laneCount) {
            IntVector a = IntVector.fromArray(SPECIES, left, i);
            IntVector b = IntVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        // Handle trailing elements fewer than a full vector.
        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }

        return result;
    }

    private static void checkInputs(int[] left, int[] right) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        if (left.length != right.length) {
            throw new IllegalArgumentException(
                    "Input arrays must have the same length");
        }
    }

    public static void main(String[] args) {
        int[] left = {1, 2, 3, 4, 5, 6, 7};
        int[] right = {10, 20, 30, 40, 50, 60, 70};

        int[] scalar = addScalar(left, right);
        int[] vector = addVector(left, right);

        if (!Arrays.equals(scalar, vector)) {
            throw new AssertionError("Vector result differs from scalar");
        }

        System.out.println("Preferred lanes: " + SPECIES.length());
        System.out.println(Arrays.toString(vector));
        // [11, 22, 33, 44, 55, 66, 77]
    }
}
~~~~

Run on **JDK 27 having system module `jdk.incubator.vector`**:

~~~~text
javac --release 27 --add-modules jdk.incubator.vector VectorExperiment.java
java --add-modules jdk.incubator.vector VectorExperiment
~~~~

### 6.1. Why does the example handle arbitrary array sizes?

`SPECIES.loopBound(left.length)` returns the largest index limit that is a **multiple of the lane count** not exceeding the array length. The vector loop processes full blocks; the scalar loop afterward processes remaining elements.

Example when the lane count is 4 and the array has 7 elements:

~~~~text
Index:        0  1  2  3 | 4  5  6
Vector block: [==========]|
Scalar tail:               [======]
loopBound(7) = 4
~~~~

On a CPU selecting 8 lanes, a 7-element array will execute zero vector loop iterations and be processed **entirely by the scalar tail**. The result remains correct, though performance benefits are uncertain.

### 6.2. Correctness before optimization

Both methods use `int` addition and thus share **Java integer overflow** semantics per element; the code does not automatically switch to saturating addition or wider integers. If a domain requires overflow detection via `Math.addExact`, **you cannot swap in `IntVector.add` and assume identical overflow behavior**; a dedicated arithmetic policy must be designed.

When using `float` or `double`, operation ordering, reduction associativity, and NaN/signed zero handling can affect comparisons; do not assume every vector operation is bitwise identical to every scalar evaluation order. Define required precision according to business requirements.

### 6.3. A program does not become portable just by having a scalar method

`VectorExperiment` **directly imports** incubator classes. That means this class still has a **binary dependency** on the module, even though it contains `addScalar`.

To achieve a truly stable build running on runtimes **without the module**, place the scalar implementation in an artifact/module **with no incubator dependency**. Put vector code into a separate *opt-in* module/component and load it **only after** verifying the environment.

Do not rely on an `if (vectorAvailable)` branch inside a class whose static initializers or method signatures reference the Vector API and claim it avoids all class-loading errors. Incubator dependencies should be **isolated at module/artifact boundaries**.

## 7. Gradle: passing the right flags to compiler, test JVM, and launcher

In a Java build, there are **multiple processes or tasks**:

~~~~text
Gradle daemon JVM
       |
       +--> JavaCompile task -> javac flags
       |
       +--> Test task -> test JVM flags
       |
       +--> JavaExec/run task -> application JVM flags
       |
       +--> installDist scripts -> launcher JVM flags
~~~~

Adding `--add-modules` to the **Gradle daemon JVM** does not mean `JavaCompile` and the application/test JVMs automatically receive those flags. This is a common source of failures where code compiles in the IDE yet fails in CI.

### 7.1. Complete Kotlin DSL configuration for a Java 27 lab

Example `build.gradle.kts` for an experimental project, using a **Gradle version supporting Java 27 (from Gradle 9.8.0)**:

~~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test

plugins {
    application
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.encoding = "UTF-8"
    options.compilerArgs.addAll(
        listOf("--add-modules", "jdk.incubator.vector")
    )
}

tasks.withType<Test>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}

application {
    mainClass.set("VectorExperiment")
    applicationDefaultJvmArgs = listOf(
        "--add-modules", "jdk.incubator.vector"
    )
}
~~~~

**Explanation by configured target:**

| Configuration | Applies to | Reason |
| --- | --- | --- |
| `JavaLanguageVersion.of(27)` | Java toolchain selected by Gradle | Provides Java 27 compiler/runtime |
| `options.release.set(27)` | `javac` | Pins language/class file/API level to 27 |
| `options.compilerArgs` | `javac` | Resolves incubator module at compile time |
| `Test.jvmArgs` | JVM used by Gradle Test | Resolves module when running tests |
| `applicationDefaultJvmArgs` | `run` task and launch scripts generated by the Application plugin | Resolves module when running the experimental app |

In this example, `mainClass` is in the unnamed module/classpath. If using a **named module**, `application.mainModule` and `module-info.java` configuration will differ; do not blindly apply classpath settings to every modular project.

**Note on Gradle:** `applicationDefaultJvmArgs` is not a global mechanism automatically injected into every Java task created by third-party plugins. If integration tests, benchmarks, or code generators spawn separate JVMs, configure **those exact tasks/JVMs**.

### 7.2. Equivalent Gradle Groovy DSL

For projects using `build.gradle`:

~~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
    options.compilerArgs += [
        '--add-modules', 'jdk.incubator.vector'
    ]
}

tasks.withType(Test).configureEach {
    jvmArgs '--add-modules', 'jdk.incubator.vector'
}

application {
    mainClass = 'VectorExperiment'
    applicationDefaultJvmArgs = [
        '--add-modules', 'jdk.incubator.vector'
    ]
}
~~~~

This is an **alternative** to Kotlin DSL; do not create both files simultaneously. Keep the team-approved Gradle version via the Gradle Wrapper and verify the actual JDK 27 toolchain.

### 7.3. Gradle verification commands

~~~~text
./gradlew --version
./gradlew -q javaToolchains
./gradlew clean test
./gradlew run
~~~~

On Windows use `.\gradlew.bat`. `./gradlew --version` reports the JVM running Gradle; `javaToolchains` lists detected toolchains; logs from `compileJava` and `test` help confirm the actual JDK/flags used.

If a project only experiments with the Vector API, place the lab in a **separate source set or subproject** to avoid adding `--add-modules` across all production code.

### 7.4. Should the flag be passed via `org.gradle.jvmargs`?

`org.gradle.jvmargs` configures the JVM running the **Gradle daemon**, not a recommended way to pass an incubator module to every `JavaCompile`, `Test`, and `JavaExec` task. Do not write:

~~~~properties
# Do not use as the sole substitute for task JVMs:
org.gradle.jvmargs=--add-modules jdk.incubator.vector
~~~~

If the incubator requirement applies only to one lab module, you should definitely avoid attaching the flag to the entire daemon. Configure **where the module is consumed**: compile, test, and runtime of that specific experiment.

## 8. Maven: compilerArgs and test runner JVM

Maven Compiler Plugin **3.16.0** provides `compilerArgs` to pass supported `javac` flags; Maven Surefire Plugin runs unit tests and can configure `argLine` for the forked JVM.

### 8.1. Example POM for a Java 27 experimental project

The following are elements placed inside a valid Maven 3 `pom.xml`; the project still needs `groupId`, `artifactId`, and basic POM fields:

~~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>27</release>
                <compilerArgs>
                    <arg>--add-modules</arg>
                    <arg>jdk.incubator.vector</arg>
                </compilerArgs>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <forkCount>1</forkCount>
                <argLine>--add-modules jdk.incubator.vector</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~~

**Distinctions:**

- `<release>27</release>` sets `javac --release 27`; it **does not select JDK 27 by itself**.
- `<compilerArgs>` passes the incubator module to the **compiler invocation**.
- `<argLine>` passes the flag to **Surefire's forked JVM**, not Maven's JVM.
- The project needs a **JDK 27 compiler** via the Maven Toolchains Plugin or an appropriate Maven environment; when using toolchains, verify selection.

If a coverage plugin such as JaCoCo needs to attach a Java agent to `argLine`, **do not accidentally overwrite** the agent arguments string. Merge parameters according to the exact Surefire/coverage plugin version docs; do not assume a plain `argLine` setting preserves every JVM flag added by other tools.

### 8.2. Running the application after Maven compiles it

~~~~text
mvn --version
mvn clean test

# Assuming VectorExperiment is a package-less class:
java --add-modules jdk.incubator.vector -cp target/classes VectorExperiment
~~~~

The final `java` command is a **launcher outside Maven**; it must point to a Java 27 runtime containing the module. Do not assume that because Maven configured `<argLine>` for Surefire, standalone production Java commands automatically receive the flag.

If using Maven Exec Plugin, check the goal and execution mode (inside or outside Maven's JVM) and its version-specific docs rather than assuming all JVM arguments get forwarded.

### 8.3. Modular Maven differs from classpath Maven

If the application has a `module-info.java` containing:

~~~~java
module com.example.vectorlab {
    requires jdk.incubator.vector;
}
~~~~

Maven Compiler Plugin can perform modular compilation, where module dependencies are described via `requires`. Check how the plugin handles `module-path`/`classpath`, test runtime, and the module graph in the actual build. **Do not** add every classpath flag just because you saw a guide for unnamed modules.

### 8.4. Do not declare a system incubator module as a third-party Maven dependency

Anti-pattern:

~~~~xml
<!-- DO NOT do this to 'install' jdk.incubator.vector. -->
<!--
<dependency>
    <groupId>jdk.incubator</groupId>
    <artifactId>vector</artifactId>
    <version>27</version>
</dependency>
-->
~~~~

In Java 27, `jdk.incubator.vector` is distributed via the **JDK module image**. The runtime dependency comes from the **JDK installation**, not standard Maven Central coordinates.

## 9. Checking platforms in CI: run conditions vs. performance conditions

An experimental test pipeline should separate two gates:

1. **Functional gate:** module exists, resolves, code compiles, results are correct.
2. **Performance gate:** target CPU/JVM actually yields sufficient improvement for the workload; these metrics are noisy and require rigorous measurement methodology.

Do not let "a fast microbenchmark on one laptop" replace the JVM/OS/architecture compatibility matrix or business tests.

### 9.1. Preflight of a CI job using JDK 27

POSIX shell example inside a **suitably authorized experimental job**:

~~~~sh
set -eu

java --version
javac --version
java --list-modules | grep '^jdk.incubator.vector@'

javac --release 27 --add-modules jdk.incubator.vector \
      VectorExperiment.java

java --add-modules jdk.incubator.vector \
     VectorExperiment
~~~~

The script assumes the filename is present in the current directory. It **fails** if the JDK does not advertise the module or compile/run errors occur; this is appropriate behavior for a job dedicated to testing the Vector API.

On Windows PowerShell, write an explicit module check instead of relying solely on a grep pipeline:

~~~~powershell
java --version
javac --version

$modules = java --list-modules
if (-not ($modules | Select-String "^jdk\.incubator\.vector@")) {
    throw "Required incubator module is absent"
}

javac --release 27 --add-modules jdk.incubator.vector VectorExperiment.java
if ($LASTEXITCODE -ne 0) {
    throw "Compilation failed"
}

java --add-modules jdk.incubator.vector VectorExperiment
if ($LASTEXITCODE -ne 0) {
    throw "Runtime check failed"
}
~~~~

**Note:** PowerShell 5.1 does not handle all command pipelines and native errors the same way newer PowerShell versions do; checking `$LASTEXITCODE` prevents CI from **reporting PASS when `javac`/`java` failed**.

### 9.2. Platform matrix to consider

| Environment | Mandatory checks | Performance checks if needed |
| --- | --- | --- |
| Linux x64 with JDK 27 containing module | Compile/run, compare against scalar results | CPU flags AVX2/AVX-512, JIT, benchmark |
| Linux AArch64 with JDK 27 containing module | Compile/run, boundary data | NEON, preferred shape, benchmark |
| Windows x64 using JDK 27 | Launcher flags, Gradle/Maven tests | Inspect actual CPU/JIT/OS version |
| macOS supported by JDK 27 vendor | Right module/version, arithmetic results | Benchmark on exact device architecture |
| Custom Java 27 `jlink` runtime | `--list-modules` on the **final image** | Observe JIT and performance after packaging |
| Runtime lacking module or different JDK | Scalar baseline must work independently | Do not run mandatory incubator checks |

The matrix is a **design suggestion**, not a promise that every cell has a JDK distribution released by every vendor. If a target OS/CPU is unsupported by the organization or no vendor ships JDK 27 for it, mark its status explicitly as **unsupported** rather than running scripts on another machine and marking PASS.

### 9.3. When to SKIP, FAIL, and FALLBACK?

| Situation | Appropriate policy |
| --- | --- |
| Job dedicated to testing Java 27 Vector API, module missing | **FAIL** because environment violates experimental preconditions |
| Compatibility baseline job for runtimes without the module | **PASS** if scalar implementation works |
| Optional benchmark test lacking appropriate measurement hardware | **SKIP with reason**, explicitly recording missing hardware/metrics |
| Incubator feature disabled via feature flag | **FALLBACK** per policy; do not swallow unrelated exceptions |
| Main build has direct incubator dependency while product requires stable runtime | **Architecture FAIL** or require formal risk review |

Do not let a job use a global `continueOnError` or `ignoreFailures` flag and still release an artifact that bypassed functional gates. If the incubator check is optional, surface **optional and skip reason** openly in reports.

## 10. Custom runtime images: `jlink` can omit incubator modules

A build running on full JDK 27 may succeed, yet the deployment artifact uses a **custom runtime image** built by `jlink` containing only a minimal module set. If that image lacks `jdk.incubator.vector`, it **cannot resolve the module**, even though `java --version` in the image still reports Java 27.

### 10.1. Creating a dedicated runtime image for the lab

Assuming `jlink` comes from a **full JDK 27** with complete JMODs:

~~~~text
jlink --add-modules java.base,jdk.incubator.vector --output vector-lab-runtime
~~~~

Then verify **using the launcher of the newly created image**:

~~~~text
vector-lab-runtime/bin/java --version
vector-lab-runtime/bin/java --list-modules
vector-lab-runtime/bin/java --describe-module jdk.incubator.vector
~~~~

If `VectorExperiment.class` is in the current directory:

~~~~text
vector-lab-runtime/bin/java --add-modules jdk.incubator.vector \
    -cp . VectorExperiment
~~~~

The `\` line continuation is **POSIX shell** syntax. In Windows PowerShell, use a single line or appropriate continuation syntax, for example:

~~~~powershell
.\vector-lab-runtime\bin\java.exe --add-modules jdk.incubator.vector -cp . VectorExperiment
~~~~

**Note:** A `jlink` image is **platform-specific**: tied to OS, architecture, and distribution/runtime details. Do not copy a Linux x64 image to Windows or AArch64 expecting it to run. Because the Vector API involves hardware optimizations, test on the **final deployment platform**, not only the build machine.

### 10.2. An image missing the module can still report Java 27

Comparison example:

~~~~text
# Minimal image excluding incubator:
jlink --add-modules java.base --output scalar-runtime

# The following still reports Java 27:
scalar-runtime/bin/java --version

# Yet jdk.incubator.vector is absent:
scalar-runtime/bin/java --list-modules
~~~~

Attempting to run the Vector program on this image with `--add-modules jdk.incubator.vector` fails module resolution. **Do not try to fix it with `--enable-preview`**, as preview has nothing to do with an absent system module.

### 10.3. Do not treat `jdeps` as the sole verification

`jdeps` assists with class/module dependency analysis and is useful for finding statically referenced modules. However, with reflection, `ServiceLoader`, native libraries, or dynamically loaded classes, the runtime dependency graph can be broader than static analysis results.

A safe workflow:

1. Use dependency analysis to draft the expected module list.
2. Specify appropriate `--add-modules` when building the image.
3. Read `--list-modules` on the **final runtime image**.
4. Run integration tests/smoke tests **using that image's launcher**.
5. If an optional plugin/vector implementation exists, test both when the module is **present** and **absent** per contract.

Do not check `java --list-modules` on the build host JDK alone and assume the final image is identical.

### 10.4. `jpackage` and containers must also carry module requirements

If `jpackage` creates a custom runtime image for an application, ensure the incubator module is included per configuration and the launcher has the proper module graph. For containers, inspect the runtime **inside the final image** rather than only checking the Docker builder stage.

A system using a Java 27 base image that relies on `jlink` to strip experimental modules will not automatically include the Vector API. When moving between environments, do not treat an image tag name as proof the module is present: verify **digest, runtime module list, and smoke test results**.

## 11. Designing a scalar baseline and opt-in feature

This section is crucial for the requirement "use only current knowledge; do not treat experimental APIs as default stable components".

### 11.1. Separating dependencies at artifact boundaries

A simple architecture:

~~~~text
stable-core/
    ArrayOperations.java
    ScalarArrayOperations.java
       └── does not import jdk.incubator.vector

optional-vector-lab/
    VectorArrayOperations.java
       └── depends on incubator; built/run only on compatible JDK 27

launcher / test harness
    ├── checks Java version and system modules
    ├── selects optional artifact per config/check
    └── runs stable scalar implementation by default
~~~~

**Benefits:**

- Stable core continues running in custom runtime images lacking incubator modules.
- Optional implementation has its own lifecycle, dependencies, and CI job.
- When a future JDK alters/removes the module, you can temporarily **stop distributing the vector lab** without breaking core functionality.
- Benchmarks have a genuine scalar baseline for comparison.

### 11.2. Stable interface without incubator types in the public API

In the stable module, keep the contract in plain Java APIs:

~~~~java
public interface ArrayOperations {
    int[] add(int[] left, int[] right);
}
~~~~

Stable implementation:

~~~~java
import java.util.Objects;

public final class ScalarArrayOperations implements ArrayOperations {
    @Override
    public int[] add(int[] left, int[] right) {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
        if (left.length != right.length) {
            throw new IllegalArgumentException("Array lengths differ");
        }

        int[] result = new int[left.length];
        for (int i = 0; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }
        return result;
    }
}
~~~~

These are **two separate Java files** (`ArrayOperations.java` and `ScalarArrayOperations.java`), not a single file containing two public types. Both compile on Java 27 **without `--add-modules`**.

In `optional-vector-lab`, the Vector implementation can implement the same `ArrayOperations` interface while being built/deployed **only when** the runtime meets experimental conditions.

### 11.3. Selecting the optional implementation via an explicit contract

Several approaches:

- **Artifact selection at deploy time:** stable build contains only scalar; lab build includes both scalar and vector.
- **Module selection at launch time:** supply the optional Vector module after preflight; configure module path and flags explicitly.
- **Service provider/plugin mechanism:** load implementation only after verifying module and environment suitability; handle provider discovery errors per policy.

Avoid doing this:

~~~~java
// Anti-pattern: class on the stable path already depends on Vector API.
// import jdk.incubator.vector.IntVector;
// private static final IntVector VALUE = ...;
~~~~

Even with an `if (featureEnabled)` check later, a class containing direct dependencies can fail during load/link/initialization on environments lacking the module.

**Note:** `ServiceLoader` or reflection does not automatically prevent dependency leaks; optional providers must actually be packaged and tested on a runtime **without the incubator**. Do not use `catch (Throwable)` and silently swallow all errors — that can mask serious bugs unrelated to the module.

### 11.4. When should the experiment be disabled?

Example policy:

~~~~text
Vector lab enabled when ALL conditions hold:
  - Java feature == 27 (or a release separately verified by the team)
  - system module jdk.incubator.vector is present
  - module is resolved per launcher configuration
  - optional implementation passes functional tests
  - platform is within the allowed test matrix
  - operator/owner enables the experimental feature flag

If any condition fails:
  - fall back to stable scalar implementation
  - log event and reason if operationally meaningful
  - do not fabricate SIMD results or mark benchmarks as PASS
~~~~

Not every environment needs automatic in-process fallback. High-safety applications may choose **not to deploy the optional artifact** in production at all, keeping things simpler and reducing integration risk.

## 12. Testing correctness across lane counts and boundary data

Testing only on an 8-element array is usually insufficient. `SPECIES_PREFERRED.length()` can vary across CPUs/JVMs, and bugs commonly appear in the **tail** loop or when arrays are smaller than one vector.

### 12.1. Test data matrix

| Group | Sizes / data | What to verify |
| --- | --- | --- |
| Empty input | `length = 0` | No out-of-bounds reads; empty result |
| Shorter than one vector | `1, 2, 3` | Scalar tail works properly |
| Equal to lane count | `species.length()` | Exactly one full vector |
| One element beyond a vector | `species.length() + 1` | Vector loop + single-element tail |
| Not divisible by lanes | `7, 13, 31` | No skipped or over-written elements |
| Multiple blocks | `1024` or suitably long data | Accuracy across many iterations |
| Negative/zero values | `-1, 0, 1` | Signs and zero handled properly |
| `int` boundary values | `Integer.MAX_VALUE`, `Integer.MIN_VALUE` | Appropriate overflow semantics |
| Mismatched input lengths | `[1,2]` and `[3]` | `IllegalArgumentException` per contract |
| Null references | `null` | `NullPointerException` thrown clearly |
| Multiple platforms | x64, AArch64, different images | Correctness independent of vector shape |

### 12.2. Additional test snippet for `VectorExperiment`

Place the following **method** inside `VectorExperiment` (or a test class in the same package with access to `addScalar` and `addVector`):

~~~~java
static void verifyManyLengths() {
    int[] sizes = {
        0, 1, 2, 3, 7, 8, 15, 16, 17, 31, 32, 33, 1024
    };

    for (int size : sizes) {
        int[] a = new int[size];
        int[] b = new int[size];

        for (int i = 0; i < size; i++) {
            a[i] = (i % 2 == 0) ? i : -i;
            b[i] = Integer.MAX_VALUE - i;
        }

        int[] expected = addScalar(a, b);
        int[] actual = addVector(a, b);

        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError(
                    "Different results for size=" + size);
        }
    }
}
~~~~

If added to `main`:

~~~~java
verifyManyLengths();
System.out.println("All vector/scalar comparisons passed");
~~~~

This logic test **does not require thread concurrency**, but does require a runtime with the Vector module. Include sizes `SPECIES.length() - 1`, `SPECIES.length()`, and `SPECIES.length() + 1` in automated tests to verify on each platform.

### 12.3. Do not substitute benchmarks for unit tests

Vector methods can be accurate without being faster than scalar, and conversely a fast benchmark **does not guarantee all boundary inputs are correct**. Separate:

- **Functional testing:** strict correctness across inputs and lane counts.
- **Compatibility testing:** JDK, modules, OS/CPU.
- **Performance testing:** controlled multi-iteration benchmarks with appropriate thresholds.

If a feature cannot meet correctness requirements, do not ship an experiment just because benchmarks look good.

## 13. JDK upgrades and incubator lifecycle governance

### 13.1. Do not let incubator upgrades drift automatically

A JDK update or major release can change packaged modules, optimization behavior, or incubator API availability. For experimental features, maintain:

- Tested **JDK major/update/vendor**, not just `"27"`.
- Approved Gradle/Maven/build plugin versions.
- Module name, JEP, and Javadoc links for the exact release used.
- List of tested CPU/OS/architectures.
- Functional test and baseline benchmark results.
- Accepted risk level, owner, and review expiry date.

Do not pick up a new JVM and pass `--add-modules jdk.incubator.vector` in production without verifying the API still exists.

### 13.2. Checklist when upgrading from Java 27 to another JDK

1. Read release notes and the incubator module list of the new JDK.
2. Run `java --list-modules` on the **actual new JDK**.
3. Compare Javadoc/API signatures, JEP status, and platform limitations.
4. Recompile the optional Vector implementation with the exact new compiler.
5. Run both scalar tests and vector comparison tests.
6. Check toolchain/CI/test/runtime flags and custom `jlink` images.
7. Run performance benchmarks on target CPUs.
8. Decide whether to **continue experimentation**, **update the adapter**, **migrate to a stabilized API if available**, or **retire module usage**.

**Do not** do the following to mask API changes:

- Manually copy an untrusted `jdk.incubator.vector` JAR onto the module path.
- Use `--add-opens`/`--add-exports` to break encapsulation and pretend the API still exists.
- Disable entire integration test suites or silence warnings without review.

### 13.3. Track API changes, not just JEP numbers

The JEP number **537** identifies the **12th Vector API incubator round in JDK 27**, not a promise that every Java 27 method/interface will remain unchanged in future JDKs.

Therefore, when a future release officially standardizes the API, review **package names, module names, compile/run flags, semantics, and migration paths** before updating. Do not assume you can simply strip `jdk.incubator.` from package names and be done.

## 14. Experimentation rules and operational risks

The theme of this lesson is **controlled module addition**, not finding a trick to force experimental APIs into every system.

### 14.1. Experiment decision template

| Question | Required information |
| --- | --- |
| Why is the incubator needed? | Concrete problem, measured baseline, expected gain |
| Which API? | `jdk.incubator.vector`, **Java 27**, JEP 537 |
| Stability? | Incubating, subject to change or removal |
| Where deployed? | Controlled lab/test/staging, or separately approved scope |
| Which platforms? | Target JDK/OS/architecture/CPU list |
| How enabled? | `--add-modules` in compile/runtime/test and module dependencies |
| Fallback? | Stable scalar implementation independent of the module |
| Tests to pass? | Correctness, boundary cases, runtime compatibility, performance if targeted |
| Owner? | Team accountable for code, JDK upgrades, and risk reviews |
| Stop criteria? | Module removed, poor performance, correctness bugs, or policy violation |

If you cannot specify **fallback and owner**, bringing an incubator dependency into a critical data path is usually an unacceptable risk.

### 14.2. Deployment permissions and feature flags

A feature flag enabling an experiment may need:

- Value **off by default** in production.
- Role-restricted toggle permissions with an audit log.
- Small experiment scope with non-sensitive data when possible.
- Enabled only on runtimes passing **preflight**.
- Ability to turn off **without altering stored data**.
- Dashboards/metrics to catch performance regressions or computation errors.

**Feature flags do not solve missing-module errors before code runs**: if the entire app fails to link due to a direct dependency, a flag in a config file cannot save the process. Design **module isolation** so the stable path can still start up.

### 14.3. Do not substitute incubator APIs for other mechanisms

These mechanisms **have different purposes**:

| Mechanism | What it is not |
| --- | --- |
| `--add-modules` | Not an OS/process security permission grant |
| `--enable-preview` | Does not enable incubator system modules |
| `--add-opens` | Does not conjure missing modules; primarily alters reflective access |
| `--add-exports` | Does not turn internals into stable APIs |
| `--enable-native-access` | Controls native access in relevant scenarios; does not enable Vector API |
| `-XX:+UnlockExperimentalVMOptions` | Not a general option for resolving JPMS incubator modules |

JPMS controls module graph structure and package accessibility; it **does not replace** business authentication/authorization or OS-level permission controls.

## 15. Troubleshooting table

| Symptom | Likely cause | Verification step | Fix |
| --- | --- | --- | --- |
| Compiler cannot find Vector package | Wrong JDK or module unresolved | `javac --version`; module list; flags | JDK 27 + `--add-modules` |
| Runtime reports module not found | Different JDK or custom image missing module | Run `--list-modules` **on final runtime** | Use proper image or disable optional lab |
| Incubating module warning | Incubator API is in use | Inspect warning and JEP status | Acknowledge in lab; do not treat as stable |
| Compiles OK, tests fail `NoClassDefFoundError` | Test JVM did not resolve module | Gradle Test JVM args / Surefire `argLine` | Add proper runtime args |
| Gradle `run` behaves differently from IDE | Run JVM/IDE launcher lacks same flags | Run configuration, `applicationDefaultJvmArgs` | Synchronize launch flags |
| Maven compiles, `mvn test` fails | Surefire JVM differs from compiler JVM | Toolchains / forked JVM and `argLine` | Configure test runner, check JDK |
| Named module cannot see Vector API | Missing `requires` or module unobservable | `module-info.java` / JPMS graph | Declare `requires` and use right JDK |
| `--enable-preview` doesn't help | Confusing preview with incubator | Check feature status | Use `--add-modules` |
| Runs correctly on CPU but slower than scalar | Small workload, unoptimized CPU/JIT/shape | JMH/benchmark on target CPU | Use scalar or adjust algorithm |
| Wrong results on odd array lengths | Forgot tail/mask | Test length < lanes or lanes+1 | `loopBound` + proper scalar tail/mask |
| `IndexOutOfBoundsException` from `fromArray` | Vector read past array end | Loop bound and vector shape | Fix loop/tail |
| Built on JDK 27, deployed on runtime 27, fails | Runtime image missing module | Module list on final image | Include module in `jlink` or use stable path |
| Added module but no AVX-512 | CPU flags/JIT lack that optimization path | OS CPU capabilities, benchmark | Do not assume SIMD width; use preferred species |
| Code fails to compile after upgrade | Incubator API changed/removed | JEP and Javadoc for new JDK | Update adapter or disable lab |
| All tests skipped yet CI passes | Skip policy too broad | CI matrix/test reports | Fail closed on mandatory functional tests |
| Stable code fails even with flag OFF | Stable core still has direct type dependency | Static imports/bytecode/module graph | Truly separate optional artifact |

### 15.1. Quick investigation flow

~~~~text
1. Confirm compiler JDK and runtime JDK
        |
        v
2. Is jdk.incubator.vector in system modules?
       / \
      No Yes
      |   |
      |   v
      | 3. Is module resolved at compile/run/test?
      |      / \
      |     No Yes
      |     |   |
      |     |   v
      |     | 4. Do unit tests against scalar PASS?
      |     |        / \
      |     |       No Yes
      |     |       |   |
      |     |       |   v
      |     |       | 5. Do benchmarks show real gain?
      |     |       |       / \
      |     |       |      No Yes
      |     |       |      |   |
      v     v       v      v   v
   Stable  Fix    Fix    Stable  May continue
   fallback flag  logic  fallback lab per policy
~~~~

This is a **decision workflow**, not a promise that fixing a flag solves every performance issue.

## 16. Decision matrix: when to add an incubator module?

| Context | Recommended approach |
| --- | --- |
| Learning Java 27 Vector API in a sandbox | Enable `jdk.incubator.vector` per compile/run instructions |
| Studying SIMD on specific CPUs | Benchmark with preferred species + scalar baseline |
| Production app needing long-term compatibility | Prefer stable APIs and scalar/JIT optimizations |
| Module absent from JDK/runtime image | Do not install fake JARs; use stable path or verified JDK |
| Need to support multiple JDK majors | Isolate optional versioned incubator adapter; test each target |
| CI testing Vector module functionality | Require JDK 27 and module; fail if missing |
| CI testing compatibility without incubator | Run stable core standalone; skip Vector lab with explicit reason |
| Runtime has module, CPU does not accelerate | Correctness allowed, though benchmarks may decide to turn opt-in off |
| Project uses JPMS named modules | Declare `requires jdk.incubator.vector` in experimental module |
| Gradle/Maven classpath project | Pass `--add-modules` to compiler, tests, and launcher |
| Using `jlink` or `jpackage` | Inspect modules of the **final image** and run smoke tests |

## 17. Verifiable hands-on exercises

### Exercise A — Present vs. resolved

1. Run `java --list-modules` on a full JDK 27.
2. Confirm `jdk.incubator.vector` appears.
3. Compile `IncubatorPlatformProbe.java` without flags.
4. Run the probe without `--add-modules`, recording `present` and `resolved`.
5. Re-run with `--add-modules jdk.incubator.vector`.

**PASS criterion:** explain why the module is present yet unresolved on the first run. No specific lane count is required.

### Exercise B — Adding arrays of multiple sizes

1. Compile `VectorExperiment.java` with JDK 27 and the incubator flag.
2. Run `main`, comparing scalar and vector outputs.
3. Add `verifyManyLengths()`.
4. Test empty arrays and sizes smaller than, equal to, and larger than `SPECIES.length()`.
5. Record `SPECIES.length()` on the running machine.

**PASS criterion:** outputs match across all tested inputs without out-of-bounds reads or writes. Speed is not a criterion of this exercise.

### Exercise C — Gradle/Maven flags in every stage

1. Place Vector code in a separate lab project.
2. Declare a **Java 27 JDK toolchain** and `--release 27`.
3. Add `--add-modules jdk.incubator.vector` to the compiler.
4. Add the corresponding flag to `Test`/Surefire.
5. Run unit tests and the launcher.
6. Intentionally remove the flag **only from the test JVM** in a test environment to observe the resulting failure; restore the configuration afterward.

**PASS criterion:** understand that compiler, Gradle/Maven daemon, and test/application runtimes do not automatically share all JVM flags.

### Exercise D — Custom runtime missing the module

1. Build a `jlink` image containing only `java.base`.
2. Use the image's launcher to confirm `jdk.incubator.vector` is absent.
3. Run `IncubatorPlatformProbe`, confirming `present=false`.
4. Build a second image containing both `java.base,jdk.incubator.vector`.
5. Run the module probe and `VectorExperiment` on the second image.

**PASS criterion:** results reflect the **currently running runtime image**, not the build machine JDK's module list.

### Exercise E — Designing a truly independent fallback

1. Write `ArrayOperations` and `ScalarArrayOperations` without importing incubator packages.
2. Compile stable code without passing `--add-modules`.
3. Run it on an image containing only `java.base`.
4. Keep the Vector implementation in a separate optional artifact/subproject.
5. Deploy the optional artifact only into environments passing preflight with experimentation enabled.

**PASS criterion:** stable core runs normally even when the Vector module is absent; do not use broad class-loading error catching as the primary fallback design.

## 18. Checklist before enabling an incubator module

### Before compiling

- [ ] Feature genuinely still exists in the **JDK in use**, not copied from an older version.
- [ ] For Java 27, confirmed **JEP 537 / Vector API (Twelfth Incubator)** and module name `jdk.incubator.vector`.
- [ ] Read **incubating** status in Oracle Javadoc; not treated as a stable Java SE API.
- [ ] Selected the right Java 27 JDK/compiler; not relying solely on a generic `JAVA_HOME`.
- [ ] Verified module appears in `java --list-modules` of the target runtime.
- [ ] Clear policy on CPU/OS/JDK vendor and permitted test configurations.
- [ ] Independent scalar/stable baseline with no direct imports of incubator types.

### When integrating

- [ ] Added `--add-modules jdk.incubator.vector` to compiler when needed.
- [ ] Added matching flags for **test JVM** and **launcher**, or declared JPMS `requires` where appropriate.
- [ ] Not confusing `--enable-preview`, `--add-opens`, or experimental VM flags with incubator resolution.
- [ ] If using Gradle, checked `JavaCompile`, `Test`, and `Application/JavaExec` separately.
- [ ] If using Maven, checked Compiler Plugin, Surefire/Failsafe, and the actual app runtime JVM.
- [ ] Did not add the incubator as a fake Maven dependency.
- [ ] If using `jlink`/`jpackage`/containers, verified modules inside the **final image**.
- [ ] Incubator warnings recorded; not masked by uncontrolled configuration.

### Before concluding success

- [ ] Program actually **compiles + runs** on the exact JDK 27.
- [ ] Functional tests compare vector against scalar across diverse inputs and sizes.
- [ ] Verified tail/masks and empty/small array cases.
- [ ] Distinguished module **present**, **resolved**, and **CPU acceleration**.
- [ ] Benchmarks executed using proper methodology if performance is a goal.
- [ ] Separate results collected for x64/AArch64/OS and virtualized environments per support matrix.
- [ ] No incubator dependencies leaked into public stable APIs outside approved scope.
- [ ] Owner, feature flag, rollback/disable policy, and JDK upgrade plan established.
- [ ] Mandatory CI jobs **fail closed**, never silently ignoring module errors.

## 19. Official references

- [Java SE 27 — Module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html): module name, exported package, and incubating status.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): Vector API (twelfth incubator), preview features, and Java 27 changes.
- [OpenJDK — JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): goals and incubation progress in JDK 27.
- [Java SE 27 — Vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): SIMD, lanes, hardware limitations, and platform optimization.
- [Java SE 27 — IntVector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html): `SPECIES_PREFERRED`, `fromArray`, `add`, `intoArray`.
- [Java SE 27 — VectorSpecies](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `length`, `loopBound`, `vectorBitSize`, `indexInRange`.
- [Java SE 27 — javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release` and `--add-modules` at compile time.
- [Java SE 27 — java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--add-modules`, `--list-modules`, `--describe-module`, `--dry-run`.
- [Java SE 27 — ModuleFinder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleFinder.html): inspecting system modules via stable Java APIs.
- [Java SE 27 — ModuleLayer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ModuleLayer.html): `boot()` and `findModule`.
- [Java SE 27 — jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): customizing runtime modules and inspecting images.
- [Gradle — Java Compatibility](https://docs.gradle.org/current/userguide/compatibility.html) and [Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): Java 27 toolchains and runtime flags in `run`/start scripts.
- [Maven Compiler Plugin — Compiler Arguments](https://maven.apache.org/plugins/maven-compiler-plugin/examples/pass-compiler-arguments.html): passing `--add-modules` during compilation.
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): unit test JVM and `argLine`.

**Conclusion:** In **Java 27**, `jdk.incubator.vector` is a shipped **experimental module**, not a stable API. To use it properly, **verify the module exists in the JDK/runtime image**, resolve it with `--add-modules` or `requires`, pass the proper flags to **compile, tests, and runtime**, and verify actual results on each **target JVM/OS/CPU**. Module presence or resolution **does not guarantee fast SIMD execution**: `SPECIES_PREFERRED` and benchmarks are merely evaluation tools. In systems requiring long-term stability, **isolate the incubator behind an opt-in boundary**, keep a module-free scalar implementation, enforce fail-closed CI, and maintain clear fallback and version-upgrade plans.
