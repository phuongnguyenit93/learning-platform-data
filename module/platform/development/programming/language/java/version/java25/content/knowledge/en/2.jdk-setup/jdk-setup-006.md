# Configuring Preview Features, Incubator Modules, and Experimental Options in JDK 25

## 1. Why Is Separate Configuration Needed?

This lesson belongs to the **JDK 25 Setup** chapter of module **JAVA_VERSION_JAVA25**. Java 25 is an LTS release suited for exploring capabilities that remain valuable in modern Java development: compact source files, module import declarations, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT cache, and observability with JFR.

However, **not every new capability in Java 25 shares the same stability level**. Some are finalized parts of Java/JDK, some are gathering design feedback (*preview*), some are APIs housed in *incubator* modules, and others are *experimental* at the JVM/JFR layer. How you enable each differs and directly impacts builds, tests, runtime execution, and JDK upgrades.

This lesson focuses on **mechanisms still applicable to JDK 25 at the time of study**. JEP numbers and options are tied accurately to Java 25 so you avoid carrying over outdated instructions from older JDKs—especially for features that became permanent in Java 25.

After completing this lesson, you will be able to:

1. Classify Java 25 features into **final/product**, **preview**, **incubator**, and **experimental**.
2. Compile and run preview code with the matching pair of `javac` and `java` flags.
3. Add the `jdk.incubator.vector` module for the Vector API without confusing it with preview features.
4. Distinguish HotSpot experimental VM unlock flags from JFR events labeled experimental.
5. Apply intentional configurations across Gradle, Maven, IDEs, tests, containers, and CI.
6. Recognize deprecated flags to keep out of JDK 25, and plan transitions when a feature changes status in another JDK release.

## 2. Java 25 Feature Status Map

The table below reflects statuses **as of JDK 25**; on newer JDKs, re-check JEPs and release notes instead of copying old labels.

| Category | Java 25 Examples | How to Enable | How to Evaluate |
| --- | --- | --- | --- |
| **Final / permanent** | `ScopedValue` (JEP 506), module import (JEP 511), compact source files (JEP 512), flexible constructor bodies (JEP 513), KDF API (JEP 510) | No `--enable-preview` needed | Use standard Java 25 APIs/syntax normally; still verify minimum execution environment version |
| **Preview language** | Primitive types in patterns, `instanceof`, and `switch`, third preview (JEP 507) | `javac --enable-preview --release 25` and `java --enable-preview` | Tightly bound to JDK 25; spec may change in another release |
| **Preview API** | `StructuredTaskScope` (JEP 505, fifth preview); `StableValue` (JEP 502); PEM encoding APIs (JEP 470) | Enable preview at compile **and** runtime when used | Do not treat the API as a stable contract across JDKs |
| **Incubator module** | Vector API tenth incubator, `jdk.incubator.vector` (JEP 508) | Resolve module via `--add-modules jdk.incubator.vector` or `requires` in a named module | API may change or be withdrawn; check module presence in runtime images |
| **Experimental JFR** | JFR CPU-Time Profiling (JEP 509), `jdk.CPUTimeSample` event on Linux | Enable the **JFR event** in the recording; not `--enable-preview` | Controlled trials; compare overhead and availability |
| **Experimental HotSpot option** | Specific VM flags marked `experimental` in your HotSpot build | Only when required by that specific flag: `-XX:+UnlockExperimentalVMOptions` preceding it | Use only in controlled environments; never unlock globally by default |
| **Product VM feature** | Compact Object Headers (JEP 519), Generational Shenandoah (JEP 521) | Each feature's product flag; **no** experimental unlock needed in JDK 25 | Benchmark performance and compatibility before enabling in production |

**Quick rule of thumb:** `--enable-preview` is for preview language/APIs; `--add-modules` adds modules into the module graph; `-XX:+UnlockExperimentalVMOptions` unlocks **HotSpot options marked experimental**. These three flags are **not interchangeable**.

### 2.1. Features Formerly in Preview That Are Final in Java 25

Do not add `--enable-preview` to guides merely because you recognize these names:

- `ScopedValue` — finalized in JDK 25 (JEP 506), no longer preview.
- `import module java.base;` — module import declarations are finalized (JEP 511).
- Compact source files and instance `main` methods — finalized (JEP 512).
- Flexible constructor bodies — finalized (JEP 513).
- Key Derivation Function API — finalized standard API (JEP 510).

Compact source example usable directly with JDK 25:

~~~java
// Hello.java — --enable-preview not needed in Java 25
void main() {
    IO.println("Xin chào từ Java 25");
}
~~~

~~~bash
java Hello.java
~~~

Calling `IO.println` is the proper Java 25 form; avoid older examples that assumed `println(...)` was implicitly imported inside compact source files.

## 3. Verifying You Are Running JDK 25

When multiple JDKs exist on a machine, the same terminal might pick `java` from one JDK and `javac` from another. Before configuring optional flags, verify the compiler, launcher, and paths used by build tools.

~~~bash
java -version
javac -version
java --list-modules
~~~

Both `java -version` and `javac -version` should report `25.x`. Patch/build strings differ by vendor (Temurin, Oracle, Corretto, Liberica, etc.), but the **major version** must match.

On Windows PowerShell:

~~~powershell
Get-Command java
Get-Command javac
$env:JAVA_HOME
java -version
javac -version
java --list-modules | Select-String "jdk.incubator.vector"
~~~

On Linux/macOS:

~~~bash
command -v java
command -v javac
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
java -version
javac -version
java --list-modules | grep '^jdk.incubator.vector@'
~~~

If `jdk.incubator.vector` is absent from `--list-modules`, inspect the **JDK distribution or runtime image** in use; a slim runtime image may omit this module. Never attempt to fix this by downloading a `jdk.incubator.vector` JAR from an untrusted site.

**Separate two concerns:** `JAVA_HOME`/toolchains decide which JDK runs; preview/incubator/experimental flags decide which capabilities of that **selected JDK** are enabled.

## 4. Preview: Both Compilation and Execution Must Enable It

JEP 12 specifies that preview features must be opted into explicitly. For JDK 25, the standard syntax is:

~~~bash
javac --enable-preview --release 25 -d out src/PrimitiveDemo.java
java --enable-preview -cp out PrimitiveDemo
~~~

- `--release 25` selects JDK 25 language, library, and bytecode targets.
- `--enable-preview` enables preview specifications for **that exact release 25**.
- `-d out` keeps class files separate from source files.
- When running class files that depend on preview features, `java` must also receive `--enable-preview` on a matching JDK 25.

You may write `javac --enable-preview --source 25 ...` instead of `--release 25`, though normal projects should prefer `--release 25` so the compiler validates APIs against the target. Never combine `--release` with `--source`/`--target`.

### 4.1. JEP 507 Example: switch with a long Selector

Create `src/PrimitiveDemo.java`:

~~~java
public class PrimitiveDemo {

    static String group(long value) {
        return switch (value) {
            case long v when v < 0L -> "âm";
            case 0L -> "bằng không";
            default -> "dương";
        };
    }

    public static void main(String[] args) {
        System.out.println(group(-8L));
        System.out.println(group(0L));
        System.out.println(group(12L));
    }
}
~~~

What requires preview here is `switch` taking a `long` selector and using primitive type pattern `case long v`—part of **JEP 507** in Java 25. Ordinary statements like `System.out.println` do not require preview.

Run:

~~~bash
javac --release 25 --enable-preview -Xlint:preview -d out src/PrimitiveDemo.java
java --enable-preview -cp out PrimitiveDemo
~~~

Expected output:

~~~text
âm
bằng không
dương
~~~

`-Xlint:preview` surfaces warnings wherever preview features are used. Preview features are useful for evaluating upcoming language design, but **do not publish public libraries by default** containing preview bytecode.

### 4.2. Common Preview Errors

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Compiler says preview features are disabled | `--enable-preview` missing from `javac` | Add the compile flag and specify `--release 25` |
| Compiler states preview is only supported for the current release | Wrong JDK or `--release` does not match compiler version | Use JDK 25 `javac` and `--release 25` |
| Runtime reports class file depends on preview and it is not enabled | Flag passed at compile time but missing on `java` | Add `--enable-preview` to launcher/test JVM |
| Runtime reports class file version or minor version mismatch | Compiler and runtime use mismatched JDKs | Verify `java -version`, `javac -version`, and toolchain/CI |
| Works in IDE but fails in CI | IDE enabled preview while CI test/app tasks did not | Check flags on compile, test, and `JavaExec`/deployed JVM |
| Older JDK preview code fails to compile on 25 | Preview API/syntax evolved across releases | Read the JDK 25 JEP/spec and update the code |

Class files that use preview features carry a special minor version `65535`; do not assume they will run on any newer JDK merely because its major version is higher. Preview bytecode is bound to the specific release it was compiled for.

### 4.3. Preview APIs Also Require Opt-In

In JDK 25, APIs such as:

~~~java
import java.lang.StableValue;                   // JEP 502 - preview
import java.util.concurrent.StructuredTaskScope; // JEP 505 - preview
import java.security.PEMDecoder;                // JEP 470 - preview
~~~

are annotated as preview in the official Javadoc. Code using them requires `--enable-preview` at compile and run time as shown above; do **not** try to download a separate “preview JAR” for `java.base`.

Specifically, `StructuredTaskScope` in Java 25 is in its **fifth preview**, introducing `StructuredTaskScope.open(...)`. Do not copy examples from earlier previews expecting identical classes or methods. Consult the Java 25 Javadoc during evaluation, and recompile/retest against the target API whenever moving to another JDK.

## 5. Configuring Preview in Gradle and Maven

In real projects, manually passing flags per command is error-prone. Ensure **compiler, test JVM, and application JVM** all enforce the same policy.

### 5.1. Gradle Kotlin DSL — Only for Modules Needing Preview

Example `build.gradle.kts` for an experimental learning module:

~~~kotlin
plugins {
    java
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
~~~

This requires a Gradle version compatible with Java 25 and matching Java source. Gradle Java toolchains select JDK 25 for tasks managed by Gradle; they do not automatically configure an external `java` command invoked outside Gradle in containers or deploy scripts.

Configuring `Test` and `JavaExec` is mandatory because they spawn **separate JVMs** that do not automatically inherit `JavaCompile`'s `options.compilerArgs`.

### 5.2. Maven Compiler and Surefire

For Maven projects, in `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <release>25</release>
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Place this snippet inside a complete Maven project using up-to-date plugins running on JDK 25. If your project already uses `argLine` for JaCoCo or another agent, **append the preview flag to the existing `argLine`** rather than overwriting and losing Java agents. Apply a matching runtime configuration to `maven-failsafe-plugin` for integration tests.

A passing build does not prove the packaged JAR launches. Deployment/launcher commands still need:

~~~bash
java --enable-preview -jar build/app.jar
~~~

The JAR path is illustrative. With Spring Boot, adjust `bootRun` or the container/service JVM flags accordingly; do not mistake Maven Surefire's `argLine` for production runtime flags.

**Recommendation:** enable preview only in experimental modules or apps explicitly accepting the tradeoff—never add `--enable-preview` across every library in a workspace when unnecessary.

## 6. Incubator Modules: Vector API Requires Module Resolution

In JDK 25, **JEP 508 — Vector API (Tenth Incubator)** places the API inside `jdk.incubator.vector`. Incubator modules differ from preview features:

- The API lives in a **separate JDK module**, rather than inside standard `java.base`.
- You must add the module to the application's module graph via `--add-modules jdk.incubator.vector` or `requires jdk.incubator.vector;` in a named module.
- **`--enable-preview` is not required** just for using the incubator Vector API.
- The compiler and launcher may emit a warning “using incubating module(s)”—that is intentional.
- APIs may evolve across JDK releases; retest and re-evaluate upon JDK upgrades.

### 6.1. Example: Summing Two Arrays with the Vector API

Create `src/VectorDemo.java`:

~~~java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorDemo {

    static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static float[] add(float[] left, float[] right) {
        if (left.length != right.length) {
            throw new IllegalArgumentException("Length mismatch");
        }

        float[] result = new float[left.length];
        int i = 0;
        int limit = SPECIES.loopBound(left.length);

        for (; i < limit; i += SPECIES.length()) {
            FloatVector a = FloatVector.fromArray(SPECIES, left, i);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        // Remainder when array length is not divisible by lane count.
        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }

        return result;
    }

    public static void main(String[] args) {
        float[] result = add(
            new float[] {1, 2, 3, 4, 5},
            new float[] {10, 20, 30, 40, 50}
        );
        System.out.println(Arrays.toString(result));
    }
}
~~~

Compile and run on a **full JDK 25**:

~~~bash
javac --add-modules jdk.incubator.vector -d out src/VectorDemo.java
java --add-modules jdk.incubator.vector -cp out VectorDemo
~~~

Expected output (independent of whether hardware has matching SIMD instructions):

~~~text
[11.0, 22.0, 33.0, 44.0, 55.0]
~~~

Always include a scalar tail loop for remaining elements; vectorization gains depend on CPU, JIT, and workload. Proper benchmarking requires warmup and dedicated harnesses—never assume “Vector API is always faster” from a single run.

### 6.2. Named Modules

If code lives inside a Java module with `module-info.java`, declare:

~~~java
module demo.vector {
    requires jdk.incubator.vector;
}
~~~

When building actual modules, use `--module-path` and `--module` execution. For unnamed-module programs without `module-info.java`, `--add-modules` as shown earlier cleanly injects the incubator module into the graph.

Do not confuse two distinct constructs:

- `import module java.base;` is a **finalized language syntax** in Java 25 (JEP 511) and does not enable incubator modules.
- `requires jdk.incubator.vector;` is a **module dependency** in `module-info.java` that resolves APIs in the incubator module.

### 6.3. Gradle Setup for the Vector API

Kotlin DSL for a module's source set testing the Vector API:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
    options.compilerArgs.addAll(
        listOf("--add-modules", "jdk.incubator.vector")
    )
}

tasks.withType<Test>().configureEach {
    jvmArgs("--add-modules=jdk.incubator.vector")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--add-modules=jdk.incubator.vector")
}
~~~

For **named modules**, `requires` plus the module path may already resolve the module; choose the right setup to avoid redundant flags. If an app uses both preview and incubator features simultaneously, **both** flag groups may be needed because they govern separate mechanisms.

For `jlink` images, confirm the custom image contains `jdk.incubator.vector` if the app depends on it. Never test only on a full JDK locally and assume a slim runtime image includes the same modules.

## 7. Experimental: Knowing What Is Marked Experimental

The word “experimental” can apply either to a **HotSpot VM option** or to a **JFR event**. They operate differently.

### 7.1. HotSpot Experimental Flags

For a VM option tagged `experimental`, HotSpot rejects it unless unlocked first:

~~~bash
java -XX:+UnlockExperimentalVMOptions <VM-option-specific> -jar app.jar
~~~

`<VM-option-specific>` is a **placeholder**: replace it with an actual flag present in your HotSpot build after checking its documentation and risks. **Never copy the line verbatim to run.**

To inspect the flag catalog (and VM version) in a permitted test environment:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version
~~~

Output is lengthy, so filter for a **known flag name**; do not toggle unfamiliar flags blindly. Do not add `UnlockExperimentalVMOptions` just to pass `--enable-preview` or `--add-modules`—they are unrelated mechanisms.

Also distinguish `-XX:+UnlockDiagnosticVMOptions` (diagnostic options) from `-XX:+UnlockExperimentalVMOptions` (experimental options). Both are advanced HotSpot controls, not stable business APIs.

### 7.2. JFR CPU-Time Profiling in JDK 25

**JEP 509 — JFR CPU-Time Profiling (Experimental)** adds the `jdk.CPUTimeSample` event to JDK 25 for more accurate CPU-time observability on **Linux**, including threads executing native code. The event is **disabled by default**.

Example recording JFR during a run:

~~~bash
java -XX:StartFlightRecording=jdk.CPUTimeSample#enabled=true,filename=cpu-time.jfr \
     -cp out CpuWorkload
~~~

Once the program exits or the recording dumps, inspect it with JDK 25's `jfr` tool:

~~~bash
jfr summary cpu-time.jfr
jfr view cpu-time-hot-methods cpu-time.jfr
~~~

`CpuWorkload` is a sample class you prepare; on Windows, multiline `\` continuations do not work verbatim, and this experimental CPU-time profiler specifically targets **Linux**. Measure configuration and sampling overhead on your target Linux environment.

**Crucial distinction:** even though `jdk.CPUTimeSample` is labeled experimental, JDK 25 documentation does not require `-XX:+UnlockExperimentalVMOptions` to enable this JFR event. You enable the **JFR event** via recording settings. Never assume everything labeled “Experimental” requires unlocking HotSpot experimental VM options.

### 7.3. Compact Object Headers Is a Product Option in Java 25

JDK 24 required unlocking experimental options for compact object headers. Starting in **JDK 25, JEP 519** promotes this to a **product feature**. Enable it in JDK 25 with:

~~~bash
java -XX:+UseCompactObjectHeaders -jar app.jar
~~~

**`-XX:+UnlockExperimentalVMOptions` is not required for this flag in JDK 25.** Compact headers remain off by default in JDK 25. Benchmark performance, heap usage, GC behavior, and compatibility before enabling in production.

Similarly, Generational Shenandoah is a product feature in JDK 25 (JEP 521) with its own GC configuration; do not carry over experimental instructions from earlier JDK releases verbatim. This illustrates checking **feature status on your actual JDK**, not a mandate to enable new GCs everywhere.

## 8. Managing Configuration Across IDE, Tests, CI, and Containers

### 8.1. Separating When and Which Process Receives Flags

~~~mermaid
flowchart LR
    S["Java 25 Source"] --> C["javac (compiler flags)"]
    C --> B["Class files / JAR"]
    B --> T["Test JVM (test flags)"]
    B --> A["App JVM (runtime flags)"]
    A --> O["JFR / metrics / logs"]
    T --> R["Test result"]
~~~

Not every tool automatically shares the same flags:

| Stage | Preview | Incubator | Experimental |
| --- | --- | --- | --- |
| `javac` | `--enable-preview --release 25` | `--add-modules jdk.incubator.vector` or `requires` in module | Do not pass HotSpot VM options just to compile |
| `java` execution | `--enable-preview` | `--add-modules jdk.incubator.vector` when needed | Only specific JVM flags per VM docs |
| JUnit/Surefire/Gradle Test | Test JVM needs `--enable-preview` if preview used | Test JVM must resolve incubator module | Enable event/flag only when tests actually require it |
| IDE Run/Debug | Select JDK 25 and add VM option | Set proper module path / VM option | Isolate in a separate experimental run configuration |
| Docker/Kubernetes | Ensure JDK/JRE 25 image and flags in entrypoint | Ensure runtime image includes incubator module | Do not push experimental flags into default deployments |
| CI/CD | Build and test on same JDK 25 | Verify module presence | Run separate job/benchmark recording VM, OS, and flags |

**Be careful with `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS`:** both affect multiple Java processes and hinder traceability. Prefer explicit configuration on the exact task or entrypoint and log the command line in CI. Never set `--enable-preview` machine-wide just to get one experimental module working.

### 8.2. Special Cases to Watch

- **IDE:** set Language level to 25 and Project SDK to JDK 25. Compiler preview settings must match Run/Debug VM options.
- **Gradle:** the JDK 25 toolchain controls compile/test/`JavaExec` tasks; `java` commands run outside Gradle must be checked separately. Verify Gradle version compatibility with JDK 25.
- **Maven:** Maven may launch on one JDK while `maven-toolchains-plugin` picks another to compile; cross-check `mvn -version` against compiler/test configs. Ensure Surefire does not run tests without the preview flag.
- **Spring Boot:** when packaging a fat JAR, `java --enable-preview -jar app.jar` needs the matching version. `bootRun` also needs configuring if sources use preview.
- **Native image / AOT:** do not assume HotSpot JVM flags, incubator modules, or preview APIs behave identically on GraalVM Native Image. Check that tool's specific documentation.
- **`jlink`/`jpackage`:** when creating slim runtime images, verify all required modules are bundled, especially incubator `jdk.incubator.vector`.
- **Security:** never use `--add-opens` or `--add-exports` arbitrarily to mask missing preview or module issues; those govern internal encapsulation, a separate concern.

### 8.3. Relationship to Finalized Java 25 Features

`ScopedValue` is finalized in JDK 25 and designed for sharing scoped data across execution scopes, especially valuable with virtual threads and structured concurrency. `ScopedValue` itself needs no preview flags, whereas **Structured Concurrency in JDK 25 remains preview**, so programs combining both still need preview flags if they use `StructuredTaskScope`.

AOT cache and JFR are separate runtime optimization and observability mechanisms. **Do not attach `--enable-preview` to AOT cache** just because it is a prominent Java 25 improvement. Read the AOT flags from JEP 514/515 in the JDK 25 `java` documentation and validate with benchmarks.

The Key Derivation Function API (KDF, JEP 510) is a finalized standard API—not an incubator module—and needs neither preview nor `--add-modules jdk.incubator.vector`. These features can coexist in the same application, each configured according to its actual status.

## 9. Quick Diagnostic Matrix

| Error / Warning | Common Cause | Verification / Fix |
| --- | --- | --- |
| `preview features are disabled by default` | Compiler lacks preview flag | `javac --release 25 --enable-preview ...` |
| `UnsupportedClassVersionError` mentioning preview | Runtime missing preview or wrong JDK 25 | Check `java -version`, add `--enable-preview` to launcher |
| `invalid source release: 25` | `javac` is older than JDK 25 | Select proper toolchain/`JAVA_HOME`/`PATH` |
| `package jdk.incubator.vector is not visible` | Module not resolved | Pass `--add-modules jdk.incubator.vector` at compile time |
| `Module jdk.incubator.vector not found` | Runtime image/JDK omits module | Run `java --list-modules`, switch image, or fix `jlink` |
| `WARNING: Using incubator modules` | Incubator module resolved | Expected warning; track JEPs across JDK upgrades |
| `VM option ... is experimental and must be enabled via -XX:+UnlockExperimentalVMOptions` | HotSpot experimental flag not unlocked | Add unlock only if flag is intentional and verified |
| `Unrecognized VM option` | Flag absent or removed in active JDK build | Check `java` docs for exact JDK 25, drop obsolete flag |
| `jdk.CPUTimeSample` missing in JFR | Event not enabled, non-Linux OS, no data, or unsupported build | Check OS, recording config, `jfr summary` |
| App compiles/runs locally, CI fails | Test JVM uses different JDK or lacks runtime flags | Compare toolchains, Surefire/Gradle test settings, container entrypoint |
| Compact object headers asks for unlock per old post | Following JDK 24 instructions | On JDK 25 use `-XX:+UseCompactObjectHeaders` without unlock |
| Preview flag fails on older runtime | Running Java 25 preview bytecode on another JDK | Pin Java 25 for build/runtime or remove preview APIs |

Never “fix” missing-module errors by attempting to disable the Java module system. Determine whether the app runs on classpath or module path and whether the required module exists in the runtime image.

## 10. Integrated Hands-On Lab

**Scenario:** A team wants to evaluate primitive patterns in `switch` and the Vector API on Java 25 while profiling CPU usage of a workload on Linux, keeping ordinary production apps unaffected.

Execute three independent configuration tracks:

### Track A — Preview Language

1. Select JDK 25 `java` and `javac`.
2. Write `PrimitiveDemo.java` from Section 4.
3. Compile with `--release 25 --enable-preview`; run with `--enable-preview`.
4. Omit the flag separately at compile time and runtime to observe the two distinct errors.
5. Add the flag to test/`JavaExec` tasks of a single experimental module without enabling it workspace-wide.

**Pass:** program prints the three expected lines, compiler and runtime are both JDK 25, and the test JVM runs cleanly without extra external JARs.

### Track B — Incubator Vector API

1. Verify `java --list-modules` lists `jdk.incubator.vector`.
2. Create `VectorDemo.java` as in Section 6.
3. Compile/run with `--add-modules jdk.incubator.vector`, without `--enable-preview`.
4. Observe the incubator warning and verify array results against scalar addition.
5. Test a slim runtime image only after verifying the module is included.

**Pass:** output array is `[11.0, 22.0, 33.0, 44.0, 55.0]` and you can explain why no preview flag is needed.

### Track C — Experimental JFR

1. On Linux with JDK 25, create a suitable CPU workload (e.g., a computation loop running long enough to sample).
2. Enable a JFR recording with `jdk.CPUTimeSample#enabled=true`.
3. Inspect `jfr summary` and CPU-time hotspots with `jfr view cpu-time-hot-methods`.
4. Compare against standard JFR profiling and record sampling/overhead.
5. Explain why `UnlockExperimentalVMOptions` is unnecessary to enable this JFR event.

**Pass:** the recording contains meaningful data, you distinguish experimental **events** from experimental **VM options**, and experimental flags do not leak into production without an evaluated decision.

### Evidence Summary Table

| Track | Compile Needs | Runtime Needs | Evidence |
| --- | --- | --- | --- |
| Preview `PrimitiveDemo` | `--release 25 --enable-preview` | `--enable-preview` | Three-line output, same JDK 25 for compile/runtime |
| Incubator `VectorDemo` | `--add-modules jdk.incubator.vector` | `--add-modules jdk.incubator.vector` | Incubator warning and matching array output |
| JFR CPU sample | No special compile flag | JFR recording enabling `jdk.CPUTimeSample` on Linux | `cpu-time.jfr` and `jfr view` output |
| Compact object headers (optional) | No compile flag | `-XX:+UseCompactObjectHeaders` | Before/after heap/GC/latency measurements |

## 11. When to Use Each in Real Projects?

**Preview:** appropriate for evaluating language/API designs or applications accepting JDK 25 lock-in. Maintain tests, plan migrations across JDK bumps, and avoid publishing preview-dependent libraries as public SDKs without explicit compatibility contracts.

**Incubator:** appropriate when applications gain measurable benefit from the Vector API and the team accepts module/API evolution across JDK releases. Benchmark realistically, verify CPU features, and check runtime images.

**Experimental:** appropriate for lab observation or controlled profiling. Enable only verified flags or events, always capturing a baseline and keeping a disable path. Experimental is never a default production stability tier.

**Final/product:** preferred whenever it solves the problem. On Java 25, adopt `ScopedValue`, module imports, compact source files, flexible constructor bodies, or the KDF API **without outdated preview labels**. Even product VM options like compact object headers remain opt-in settings that merit measurement rather than mandatory flags.

When upgrading to another JDK, re-check every JEP's status. For instance, primitive patterns may remain in preview with revisions in post-25 releases; **preview code carries no binary or source compatibility guarantees across versions**. What endures is **knowing how to classify and configure per release**, not memorizing flags from an older release.

## 12. Self-Assessment Questions

1. Why does `ScopedValue` not require `--enable-preview` in Java 25 while `StructuredTaskScope` does?
2. How do `--release 25` and `--enable-preview` solve two different problems?
3. Why must `--enable-preview` be supplied to both `javac` and `java` for preview code?
4. Is a preview class file compiled on JDK 25 guaranteed to run on JDK 26/27? Why or why not?
5. When using `jdk.incubator.vector`, why is `--add-modules` the right flag rather than `--enable-preview`?
6. If `VectorDemo` runs on a full JDK 25 but fails on a `jlink` image, what must you check?
7. What is the difference between an experimental HotSpot flag and an experimental JFR event?
8. Why is passing `-XX:+UnlockExperimentalVMOptions` for `UseCompactObjectHeaders` on Java 25 redundant?
9. Which processes in Gradle, Maven, and CI require preview flags separately?
10. Why should you avoid enabling `--enable-preview` across an entire workspace just because one experimental module uses JEP 507?
11. When combining the finalized KDF API, the incubator Vector API, and JFR CPU profiling, which feature requires which opt-in mechanism?
12. What evidence should be recorded before adopting an experimental JVM option in operations?

## 13. Official References and Practice Resources

- [Oracle Java SE 25 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): compile/run rules for `--enable-preview`.
- [Oracle Java SE 25 — Preview API List](https://docs.oracle.com/en/java/javase/25/docs/api/preview-list.html): preview APIs including `StableValue`, `StructuredTaskScope`, and `PEMDecoder`.
- [Oracle Java SE 25 — Type Patterns with Primitive Types](https://docs.oracle.com/en/java/javase/25/language/type-patterns.html): JEP 507 examples.
- [Oracle JDK 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--enable-preview`, and `--add-modules`.
- [Oracle JDK 25 — java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): launcher, module options, and HotSpot experimental flags.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): status of JEP 470/502/505/507/508/509, JEP 519, and finalized features.
- [Oracle — JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): product and tool changes.
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): preview setup for `JavaCompile`, `Test`, and `JavaExec`.
- [OpenJDK JEP 12 — Preview Features](https://openjdk.org/jeps/12): lifecycle and compatibility boundaries.
- [OpenJDK JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508): incubator status in Java 25.
- [OpenJDK JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): CPU-time sampling mechanism on Linux.
- [OpenJDK JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): product option in JDK 25.
