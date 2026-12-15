# Loading Incubator Modules with `--add-modules jdk.incubator.vector`

## 1. Context: Java 24 Has the Vector API, So Why Still Load the Module?

In Java 24, the **Vector API** (JEP 489, **Ninth Incubator**) resides in the `jdk.incubator.vector` module. This API provides operations across multiple elements of the same type in a single operation, giving the JVM an opportunity to compile those computations into **SIMD** (Single Instruction, Multiple Data) instructions on capable CPUs. This is a useful optimization approach for image processing, numerical data, search indices, and heavy compute loops.

However, `jdk.incubator.vector` is an **incubator module** and not yet part of the stable Java SE API. For programs running on the **classpath** (the unnamed module), incubator modules are not included in the default root module set. Therefore, even though the JDK distribution contains the module, code with `import jdk.incubator.vector.*` will normally **fail to compile** unless the compiler is instructed to resolve that module. At runtime, the JVM must also resolve the module.

Core syntax:

```bash
javac --add-modules jdk.incubator.vector VectorAddDemo.java
java  --add-modules jdk.incubator.vector VectorAddDemo
```

> **Timeline note (November 29, 2026):** on **JDK 24**, the Vector API is *Ninth Incubator* (JEP 489). On **JDK 25** it is *Tenth Incubator* (JEP 508), on **JDK 26** *Eleventh Incubator* (JEP 529), and on **JDK 27** it remains *Twelfth Incubator* (JEP 537). Accordingly, this module-loading guide **remains applicable on JDK 27**, though you cannot assume the API will keep the exact same signatures or always remain present in future releases. For new projects, consider a **JDK 25 LTS** baseline alongside your vendor's support policy; the examples below use JDK 24 to match the chapter scope.

### What Will You Be Able to Do After This Lesson?

1. Understand the difference between a **module existing in the JDK** and a **module resolved** into the application's module graph.
2. Use `--add-modules jdk.incubator.vector` properly at compile time and runtime, including classpath programs, JARs, and modular applications.
3. Write an `IntVector` example that handles trailing array elements and understand why SIMD is not automatically faster than an ordinary loop.
4. Diagnose errors caused by missing modules, JDK version mismatches, IDE/CI configuration, or custom runtime images; choose suitable testing and upgrade practices.

## 2. Understanding the `--add-modules` Mechanism Properly

The Java Platform Module System (JPMS) determines which modules are **observable**, which are selected as **root modules**, and which are **resolved** along with their dependencies. Existing in the JDK does not mean every module is resolved when a program runs.

| Component | Role |
| --- | --- |
| `jdk.incubator.vector` | Module name provided by the JDK, exporting the `jdk.incubator.vector` package containing `IntVector`, `FloatVector`, `VectorSpecies`, `VectorMask`, etc. |
| `--add-modules jdk.incubator.vector` | Adds this module to the list of **root modules** to resolve, alongside the default root modules. |
| `javac --add-modules ...` | Allows the compiler to resolve the module so Vector API classes are visible when compiling classpath programs. |
| `java --add-modules ...` | Allows the Java launcher to resolve the module when running ordinary classpath/JAR programs. |
| `requires jdk.incubator.vector;` | Declares a **direct dependency** in a **named module**'s `module-info.java`; JPMS automatically resolves the dependency when compiling/running that module, provided the runtime contains the module. |
| `--module-path` / `-p` | Specifies the path to locate **application modules**, such as modular JARs; not the required default path to find incubator modules already bundled in the JDK. |
| `--enable-preview` | Mechanism for **preview features**; **not the flag required** to enable the Vector API incubator. |

Typical configuration flow:

```mermaid
flowchart TD
    A[Application using Vector API] --> B{Has module-info.java?}
    B -->|No: classpath / unnamed module| C[javac --add-modules jdk.incubator.vector]
    C --> D[java --add-modules jdk.incubator.vector]
    B -->|Yes: named module| E[requires jdk.incubator.vector]
    E --> F[Compile and run via JPMS]
    D --> G[Target JDK runtime must contain the module]
    F --> G
    G --> H[Test the API and benchmark on the target JDK]
```

An important distinction: `--add-modules` **does not install or download** modules from Maven or the network. The flag simply instructs the Java tool to include an **already present, observable module** into the module graph. If a custom runtime image has stripped out this module, the flag will not restore it.

## 3. Checking Your Environment Before Starting

Verify that `java` and `javac` point to the intended JDK:

```bash
java -version
javac -version
```

Check that the module actually exists in the JDK distribution:

```bash
java --list-modules
java --describe-module jdk.incubator.vector
```

The `--list-modules` output must contain a line starting with `jdk.incubator.vector@` (version matching the JDK). `--describe-module` shows exported packages and module dependencies. On Windows you can filter the list with `findstr jdk.incubator.vector`; on Linux/macOS you can use `grep jdk.incubator.vector`.

Do not infer the active JDK solely from `JAVA_HOME`: IDEs, Maven, Gradle, CI, containers, and terminals can invoke different `java` executables. In pipelines, log `java -version`, `javac -version`, and the distribution name for easier diagnostics.

## 4. Complete Example: Running the Vector API on the Classpath

Create **`VectorAddDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorAddDemo {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static int[] add(int[] left, int[] right) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        if (left.length != right.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int[] result = new int[left.length];
        int i = 0;
        int upperBound = SPECIES.loopBound(left.length);

        // Process full vector-sized chunks of elements.
        for (; i < upperBound; i += SPECIES.length()) {
            IntVector a = IntVector.fromArray(SPECIES, left, i);
            IntVector b = IntVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        // Process remaining tail elements without reading past the array end.
        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }
        return result;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11};
        int[] b = {10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110};
        System.out.println(Arrays.toString(add(a, b)));
    }
}
```

Run in the directory containing the file with **JDK 24** (or a newer JDK that includes the Vector API incubator):

```bash
# Step 1: compile, adding the incubator module to javac's module graph.
javac --add-modules jdk.incubator.vector -d out VectorAddDemo.java

# Step 2: run, adding the module to the JVM's module graph.
java --add-modules jdk.incubator.vector -cp out VectorAddDemo
```

Application output:

```text
[11, 22, 33, 44, 55, 66, 77, 88, 99, 110, 121]
```

You may also see a warning such as:

```text
WARNING: Using incubator modules: jdk.incubator.vector
```

That is an **intentional JDK warning**: the code depends on an incubator module, and **it does not mean compilation or execution failed**. Keep the warning visible during development so everyone knows the dependency is not yet final.

### Why Does the Example Handle Trailing Elements?

- `IntVector.SPECIES_PREFERRED` selects a vector shape with a lane count suited to the platform; it does not hardcode element count per vector to a specific CPU.
- `SPECIES.loopBound(left.length)` finds the upper bound that can be processed in full vector-lane chunks.
- The final scalar loop handles leftover elements when the array length is not divisible by `SPECIES.length()`, preventing out-of-bounds reads/writes.
- Lanes perform `int` addition following Java `int` expression semantics: overflow wraps per Java rules, with no automatic saturating arithmetic.

An alternative is using **`VectorMask`** with `SPECIES.indexInRange(i, length)` and the `fromArray(..., mask)` / `intoArray(..., mask)` variants. That approach is often convenient for handling the tail directly inside the vector loop; no single approach is universally optimal for every workload.

## 5. When the Application Is Packaged as a JAR

If `app.jar` is a **JAR on the classpath** or an executable JAR launched with `-jar` and depends directly on the Vector API, pass the flag to the Java launcher **before** `-jar`:

```bash
java --add-modules jdk.incubator.vector -jar app.jar
```

If the application runs via classpath and main class:

```bash
java --add-modules jdk.incubator.vector -cp app.jar com.example.Main
```

The following command is **incorrect** for enabling the module:

```bash
# WRONG: argument comes after the class name, so the JVM treats it as a program argument.
java -cp out VectorAddDemo --add-modules jdk.incubator.vector
```

Assuming `main(String[] args)` accepts business arguments, the trailing `--add-modules` string only goes into `args`; it does not control JPMS. The rule is **JVM flags come before the class name, `-jar`, or `-m`**.

## 6. When the Application Uses `module-info.java`

For a **named module**, the durable way to express the dependency inside the project itself is:

```java
// src/com.example.vector/module-info.java
module com.example.vector {
    requires jdk.incubator.vector;
}
```

Example of a class inside this module:

```java
// src/com.example.vector/com/example/vector/VectorApp.java
package com.example.vector;

import jdk.incubator.vector.IntVector;

public class VectorApp {
    public static void main(String[] args) {
        System.out.println("Number of int lanes: "
                + IntVector.SPECIES_PREFERRED.length());
    }
}
```

Compile and run under JPMS:

```bash
javac -d mods --module-source-path src -m com.example.vector
java --module-path mods -m com.example.vector/com.example.vector.VectorApp
```

`requires jdk.incubator.vector;` establishes an explicit dependency and JPMS **automatically resolves** this module when the application module is selected to run. Therefore, **it is not strictly necessary** to pass `--add-modules jdk.incubator.vector` on both commands if `requires` is present and the JDK provides the module. You may still pass the flag explicitly when operational workflows require it, but do not treat it as a replacement for `requires` in a named module.

If your JAR/application lives on the **classpath**, merely dropping a `module-info.java` into a sample will not turn an existing classpath JAR into a named module; you need proper modular structure and JPMS launch configuration. Do not confuse `--module-path` with `--add-modules`: the two options solve different problems.

## 7. Configuring Flags in Build Tools, Testing, and Deployment

For classpath projects, it is essential that the compiler, unit/integration test JVMs, and application runtime JVM all receive the required configuration.

### 7.1. Maven (Plugin Configuration Snippet)

In `pom.xml`, for projects **without `module-info.java`**; merge into your existing plugin configuration instead of overwriting the project's configuration:

```xml
<build>
  <plugins>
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
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <configuration>
        <argLine>--add-modules jdk.incubator.vector</argLine>
      </configuration>
    </plugin>
  </plugins>
</build>
```

In real projects, manage **plugin versions** via the parent POM or `pluginManagement`; if `argLine` already holds other arguments (such as coverage instrumentation), **merge** the options rather than replacing `argLine`. Likewise, `maven-failsafe-plugin` for integration tests or JVMs launched by other plugins must be configured accordingly. After building a JAR, the deployment launch command must still include `java --add-modules ...` if running on the classpath.

### 7.2. Gradle Kotlin DSL (Configuration Sample)

For classpath applications with an appropriate Java toolchain:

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

This is a **reference snippet for `build.gradle.kts`**, and does not require running Gradle as part of the lesson. When using named modules, prefer declaring `requires` and standard modular build configuration. Check launch commands external to Gradle (containers, service managers, IDEs) separately because they may not inherit `JavaExec` task flags.

### 7.3. CI and Runtime Environments

At minimum, a pipeline should verify:

1. Confirm the **same intended JDK/toolchain** across compile, test, and runtime; log `java -version` and `--list-modules`.
2. Compile successfully with the incubator module; run unit tests verifying correctness across edge array sizes and boundary inputs.
3. Run a smoke test using the **exact runtime command** used in production, including `--add-modules` if running on the classpath.
4. Test JDK upgrades in a dedicated branch or CI job to detect incubator API changes; pin the tested JDK version for main releases.
5. If creating a custom runtime image with `jlink`, verify the image contains `jdk.incubator.vector` via `<runtime>/bin/java --list-modules`; do not assume the module is present just because the build JDK had it.

For custom runtimes, you can use `jlink --add-modules <app-module>,jdk.incubator.vector --output <image-dir>` **when all required modules are available and the application packaging is compatible**. This is a **runtime image packaging** step, distinct from `java --add-modules` at launch time. Test the command on your project's specific JDK/vendor and module layout.

## 8. Diagnosing Errors Related to `jdk.incubator.vector`

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `package jdk.incubator.vector is not visible` saying the module is not in the module graph | Compiling code on the classpath without resolving the incubator module. | Add `javac --add-modules jdk.incubator.vector ...`, or declare `requires` if compiling a named module. |
| `package jdk.incubator.vector does not exist` | Compiler uses a JDK lacking the module or restricting the module set. | Check `javac -version`, `java --list-modules`, build toolchain, and `--release`/module limits. |
| `java.lang.NoClassDefFoundError: jdk/incubator/vector/IntVector` or missing incubator class error | Module not resolved at runtime, runtime lacks module, or classpath/module path misconfigured. | Place `java --add-modules jdk.incubator.vector` **before** the class name/`-jar`; inspect the runtime image. |
| `Module jdk.incubator.vector not found` | Runtime/JDK or custom runtime image does not provide a module by that name. | Check `--list-modules`; use a JDK that includes the module and inspect `jlink` configuration if applicable. |
| `WARNING: Using incubator modules: jdk.incubator.vector` | Warning about a non-final API. | If exit code is zero and output is right, it is not an error; record the incubator dependency in the maintenance plan. |
| `UnsupportedClassVersionError` | Bytecode compiled for a higher Java version than the active runtime. | Align toolchain/target/runtime and rebuild for the target version. |
| Works in IDE but fails in CI (or vice versa) | Run configurations and test/build JVMs do not receive the same flags and JDK. | Compare Java home, module list, compiler flags, test JVM flags, launcher, and actual runtime image. |

In particular, avoid two wrong "fixes":

- **Do not use `--enable-preview` instead of `--add-modules`.** The Vector API is incubating, not enabled by the preview switch. `--enable-preview` is only needed if **other code** simultaneously uses preview features of the target JDK.
- **Do not use `--add-exports` to treat every package error.** The `jdk.incubator.vector` package is already exported publicly by the incubator module; the usual issue is that the module **has not been resolved**, not encapsulation. `--add-exports` is for a different scenario and will not make an absent module appear.

Note on `--release`: this option sets the **target API/bytecode version**, not a way to install new modules into a JDK. When using an incubator API outside Java SE, verify the combination of `--release`, `javac` version, and modules present in the **actual JDK**. In particular, do not expect compiling for an older JDK target to grant access to APIs only present in newer JDKs.

## 9. When Should You Use the Vector API in Production Systems?

The Vector API is worth trying when data is stored in numeric arrays, operations repeat many times, and benchmarks show vectorization delivers a meaningful gain. However, **successfully loading the module does not guarantee a speedup**:

- **CPU and JVM:** The JIT can emit AVX/NEON on suitable platforms; for unsupported operations or vector shapes, the JVM may fall back to scalar execution.
- **Data and overhead:** small datasets, heavy branching, non-contiguous memory access, or conversion/allocation costs can erase SIMD benefits.
- **Behavior and correctness:** test empty arrays, single-element arrays, odd lengths, mismatched lengths, negative values, and `int` overflow; for `float`/`double`, carefully evaluate rounding differences and floating-point semantics.
- **Deployability:** incubator APIs may change or be withdrawn in the future. Do not expose `jdk.incubator.vector` directly in the public contract of a stable library.
- **Fallback path:** for products targeting multiple vendors/JDKs, consider isolating the vector computation as a conditional implementation while keeping an equivalent scalar path. Ensure the JVM does not load classes depending on the incubator when the module is unavailable.

For example, an image processing service can benchmark **scalar** and **vector** implementations on 10,000, 1,000,000, and 20,000,000 elements, measuring throughput, memory allocation, warmup time, and latency on deployment hardware. Choose vectorization only when it demonstrates consistent gains on the target setup. **JDK 25 LTS** may be preferable to non-LTS JDK 24 for long-term operations, yet the Vector API **remains in incubator status** even on JDK 25, 26, and 27; LTS does not make an incubator API final.

### Self-Check Exercises

1. Remove the `--add-modules` flag from the **`javac`** command and compare the error message with the original command. Then remove the flag only from the **`java`** command and observe what the JVM reports.
2. Change the two sample array lengths to 0, 1, 7, and 1003 elements; compare against scalar addition to verify tail elements are handled properly.
3. Try `IntVector.SPECIES_128` vs. `SPECIES_PREFERRED` on your target CPU and check differences in lane count and performance with an appropriate benchmark; do not infer performance from printed console output alone.
4. Convert the example into a named module with `module-info.java`, and verify how `requires jdk.incubator.vector;` differs from `--add-modules` used for classpath applications.
5. If two JDKs are installed (e.g., JDK 24 and JDK 25/27), build/test on both versions and note any warnings, behaviors, or API adjustments needed.

## 10. Official Reference Sources

- [OpenJDK JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): goals and warning principles of incubator modules.
- [OpenJDK JEP 489 — Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): official status in **JDK 24**.
- [OpenJDK JEP 508](https://openjdk.org/jeps/508), [JEP 529](https://openjdk.org/jeps/529), and [JEP 537](https://openjdk.org/jeps/537): subsequent incubator rounds in **JDK 25, 26, and 27**.
- [Oracle JDK 24 — Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html) and [package API](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): package exports, `IntVector`, `VectorSpecies`, masked operations, and performance notes.
- [Oracle JDK 27 — Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html), [JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirming incubator status at the time of writing.
- [Oracle JDK 24 — `javac` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) and [`java` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): syntax and module resolution with `--add-modules`.
- [Oracle JDK 24 — `jlink` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): packaging custom runtime images.

**Remember:** For classpath applications, `--add-modules jdk.incubator.vector` is typically needed on **both `javac` and `java`**. For named modules, `requires jdk.incubator.vector;` is the direct dependency declaration appropriate for JPMS. In both cases, the runtime must **actually contain the module**, and the project must accept that the Vector API **is not yet a final API**, even when running on newer JDKs.
