# `--release` Limits, Runtime, and Preview Bytecode Compatibility Across Versions

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Feature Flags and Compatibility.
>
> **Objective:** distinguish the JDK used for compilation, the target `--release`, build-time APIs, class-file version, and the actual running JVM; test compatibility of stable Java 24 code versus preview code; and establish an upgrade workflow not dependent on outdated flags or assumptions.

**Key principle:** `javac --release N` selects **the language level, class-file level, and platform APIs of Java SE N** within the compiler's supported range. It does not turn a **preview** feature of an older Java version into a stable feature, nor does it prove all dependencies and runtime configurations are compatible. A class file depending on a **JDK 24** preview feature can only be loaded by a **JDK 24** JVM with `--enable-preview` enabled; JVMs on JDK 25, 26, 27, or newer **cannot load a 24 preview class file**, even when enabling preview for that newer version.

This content applies to Java 24 (standard JEPs such as Stream Gatherers, Class-File API, virtual threads/JEP 491, AOT, post-quantum algorithms) as well as development on current modern JDKs. **Preview is a feature's status in a specific release**, not an immutable property of an API name. Check the JEPs, Java Language Specification, Java Virtual Machine Specification, and `javac` documentation of the version you will deploy.

## 1. There Are Multiple "Java Versions" in a Single Run

| Concept | Example | What It Determines |
| --- | --- | --- |
| **Compiler JDK** | `javac 27` | The executing compiler version, supported `--release` levels, and preview features **of JDK 27** |
| **Source language level** | `--release 21` | Which Java syntax is accepted during compilation |
| **Platform API level** | `--release 21` | Which public Java SE/JDK APIs from release 21 code is allowed to reference at compile time |
| **Class file version** | `65.0`, `68.0`, `68.65535` | Which JVMs may load the class file; `65535` has special meaning for preview |
| **Runtime JDK** | `java 24` or `java 27` | The JVM, modules, APIs, preview features, and VM options actually available at runtime |
| **Library/build/test runtime** | Dependency JARs, forked test JVMs, containers | Actual classes and services that must operate alongside the application |

Three distinct scenarios:

1. Compiling with **JDK 27** using `--release 21` and running on **JDK 21**: feasible for code using release-21-compatible features/APIs where all dependencies support that runtime.
2. Compiling with **JDK 24** using `--release 24` and running on **JDK 27**: generally feasible if class files **do not depend on preview** and no breaking API/implementation changes occur; still requires real testing.
3. Compiling with **JDK 24** using **JDK 24 preview**, producing `68.65535`, then running on **JDK 27** with `--enable-preview`: **invalid**, because JDK 27's flag only enables preview features **of JDK 27**.

```text
   Compiler JDK (javac 24/25/26/27)
              │
              ├── --release N
              │     ├── language at N
              │     ├── public APIs at N
              │     └── class-file major version of N
              │
              └── --enable-preview + current release
                    └── classes using preview may carry minor = 65535
                                      │
                                      ▼
                     Runtime JVM must accept major/minor
                                      │
                                      ▼
                      APIs, modules, dependencies, config
                                      │
                                      ▼
                              Application runs
```

Failures can occur at any layer, so never rely solely on `javac BUILD SUCCESS` or `java --version` to conclude an application is compatible.

## 2. What Does `--release` Constrain?

According to `javac` command documentation, `--release N` instructs the compiler to:

- Use syntax and language rules belonging to **Java SE N**.
- Emit class files with the **major version** for Java N.
- Check calls against public Java SE/JDK APIs from **N**, preventing older-targeted code from accidentally calling APIs introduced only in the newer compiler JDK.

This is the preferred option when **compiling on a newer JDK for an older Java runtime**.

```bash
# Using a javac supporting release 21, e.g., javac from JDK 24.
javac --version
javac --release 21 Portable.java
```

Example `Portable.java` without Java 24 API dependencies:

```java
import java.util.List;

public class Portable {
    public static void main(String[] args) {
        List<String> values = List.of("A", "B", "C");
        System.out.println(values.size());
    }
}
```

With `javac --release 21 Portable.java`, a normal class file gets **major 65, minor 0**. It can run on Java 21, 24, or newer if all runtime conditions are satisfied. For example, Java 17 does not support class file major 65, so that build is not for runtime 17.

### 2.1. Distinguishing `--release`, `--source`, and `--target`

| Option | Scope | Limitation |
| --- | --- | --- |
| `--source N` | Java N syntax/language | **Insufficient** to restrict platform APIs to Java N |
| `--target N` | Class-file format for JVM level N | **Insufficient** to restrict callable APIs to Java N |
| `--release N` | Language + target class file + Java N platform APIs | Supports **several** prior Java releases depending on `javac`; does not fix external dependencies |

Do not use `--release N` together with `--source` or `--target` in the same `javac` invocation: that flag combination is invalid. Only use `--source`/`--target` for controlled special cases while supplying the exact libraries of the target runtime.

A classic historical mistake is passing `-source 8 -target 8` on a newer compiler while calling `List.of(...)` from Java 9. The old syntax compiles because the compiler sees the newer library, yet Java 8 lacks that API. Targeting Java 8 with `--release 8` catches this issue immediately at compile time. This example only illustrates why API checking matters, not a recommendation to run an end-of-life runtime.

### 2.2. `--release` Is Not an Old Runtime Emulator

`--release N` **does not**:

- Run tests on a Java N JVM or replace having a Java N runtime.
- Verify the bytecode version of every **JAR dependency** fetched from Maven/Gradle.
- Switch native/JNI libraries, GC behavior, TLS, timezone data, or JVM flags back to version N.
- Guarantee that libraries using reflection, `ServiceLoader`, or dynamic class loading will not fail at runtime.
- Allow using an API introduced in Java 24 and "downgrading it to Java 21" by selecting release 21.
- Enable old previews from Java N when the compiler is at a newer release.

For JPMS-enabled Java targets, `--release` also restricts expanding platform module `exports`: do not rely on `--add-exports` to bypass internal JDK packages encapsulated in the target release's API. For durable deployments, use supported APIs and express dependency requirements via module descriptors if the project uses modules.

## 3. Standard Java 24 APIs Cannot Be "Backported" with `--release 21`

**Stream Gatherers** (JEP 485) and **Class-File API** (JEP 484) became standard APIs in Java 24. When source code actually uses `java.util.stream.Gatherers` or `java.lang.classfile`, the minimum API level is **Java 24**, no matter how new the compiler is.

Example:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class Api24 {
    public static void main(String[] args) {
        var groups = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(groups); // [[1, 2], [3, 4], [5]]
    }
}
```

With JDK 24 or a newer JDK supporting Java 24 source/APIs:

```bash
# Works: standard API introduced in Java 24.
javac --release 24 Api24.java
java Api24
```

Whereas:

```bash
# Compile error: java.util.stream.Gatherers does not exist in Java 21.
javac --release 21 Api24.java
```

Adding `--enable-preview` **cannot fix a missing API** in an older Java release: Gatherers is no longer preview in Java 24, and `--release 21` cannot unlock Java 24 APIs.

**Separating a different kind of change:** the `synchronized` improvement on virtual threads in **JEP 491** is a runtime change from JDK 24; it does not add a keyword requiring compilation with `--release 24`. Source using standard Java 21 `synchronized` and virtual threads can be compiled with `--release 21` and run on Java 24+ to benefit from the new monitor mechanics. **Syntax/API compatibility does not mean identical runtime mechanics or performance across every JDK.**

## 4. `.class` Major/Minor Version: Two Numbers to Inspect

Per the Java Virtual Machine Specification, the class-file header contains:

```text
CA FE BA BE       // magic number
minor_version      // 16-bit unsigned integer
major_version      // 16-bit unsigned integer
... constant pool and remaining structures ...
```

From Java 12 onward (major 56 and above), **minor must only be 0 or 65535**:

- `M.0`: normal class file, **not marked as depending on preview VM features**.
- `M.65535`: class file depending on **preview features of the exact release with major M**.

| Java SE | Class-File Major | Normal Class Example | Preview-Dependent Class (if any) |
| --- | ---: | --- | --- |
| Java 17 | 61 | `61.0` | `61.65535` |
| Java 21 | 65 | `65.0` | `65.65535` |
| Java 23 | 67 | `67.0` | `67.65535` |
| **Java 24** | **68** | **`68.0`** | **`68.65535`** |
| Java 25 | 69 | `69.0` | `69.65535` |
| Java 26 | 70 | `70.0` | `70.65535` |
| Java 27 | 71 | `71.0` | `71.65535` |

The number `65535` is a **preview format marker**, not "Java 65535" or a patch level. Not every class built under a command with `--enable-preview` necessarily gets minor 65535; inspect the **actual `.class` files**. Only classes that genuinely depend on preview under JVM rules are subject to strict loading restrictions tied to that exact release.

### 4.1. Inspecting Bytecode with `javap`

```bash
javac --release 21 Portable.java
javap -verbose Portable
```

Near the top of the output, you will see lines such as:

```text
  minor version: 0
  major version: 65
```

To filter on Linux/macOS:

```bash
javap -verbose Portable | grep -E "minor version|major version"
```

Or in PowerShell:

```powershell
javap -verbose Portable | Select-String "minor version|major version"
```

Use a `javap` recent enough to read the generated class format; an older tool may not recognize newer formats. For JARs, specify the exact class to inspect (and multi-release JAR entry if applicable):

```bash
jar tf app.jar
javap -verbose -classpath app.jar com.example.Main
```

A JAR can mix classes from many dependencies alongside some preview-dependent classes. The entry-point class being `68.0` **does not prove** all other classes lack `68.65535`. Inspect the entire artifact and its actual dependencies when preparing a release.

## 5. Preview Bytecode Loading Contract: Same Release, Flag Enabled

JVM rules for Java SE N (N from 12 onward):

1. Class file `M.65535` corresponding to Java N is **only** loaded when the runtime is also **Java N** and **N's preview is enabled**.
2. A JVM of a Java version **other than N** must not load that `M.65535` class, **even if** the other runtime passes `--enable-preview`.
3. A normal class file `M.0` can load on a JVM supporting major M and carries no preview-dependency marker, yet may still fail due to APIs, modules, dependencies, or binary compatibility.

This makes previews fundamentally different from the backward-compatibility model of stable class files. For example:

```text
             Preview .class 68.65535 (compiled on JDK 24)
                            |
           +----------------+----------------+
           |                |                |
       JVM JDK 24       JVM JDK 24        JVM JDK 25+
    --enable-preview     disabled         --enable-preview
           |                |                |
          PASS             FAIL              FAIL
                            (preview         (preview 25/26/27
                             disabled)       differs from 24)
```

Even when a feature that was preview in Java 24 becomes standardized in Java 25, **old `68.65535` classes do not automatically turn into `69.0`**. You must **recompile compatible source** on a JDK 25+ compiler with an appropriate source/release level and verify the result.

## 6. Concrete Example: Source Using Java 24 Preview, Old Class Unusable on JDK 25

**Flexible Constructor Bodies** (JEP 492) was a preview feature in JDK 24 and became a standard feature in Java 25 (JEP 513). Use it to demonstrate the difference between **source valid in newer Java** and **preview bytecode from an older release**.

Save as `PreviewCtor24.java`:

```java
import java.util.Objects;

class BaseTicket {
    BaseTicket(String id) {
        System.out.println("Base receives: " + id);
    }
}

public class PreviewCtor24 extends BaseTicket {
    private final String id;

    PreviewCtor24(String raw) {
        // Prologue before super(...) call: preview in Java 24.
        String checked = Objects.requireNonNull(raw, "raw").strip();
        if (checked.isEmpty()) {
            throw new IllegalArgumentException("Empty ID");
        }
        super(checked);
        this.id = checked;
    }

    public static void main(String[] args) {
        System.out.println(new PreviewCtor24("  T-001  ").id);
    }
}
```

### 6.1. Compiling and Running on JDK 24

```bash
java --version
javac --version
javac --enable-preview --release 24 PreviewCtor24.java
java --enable-preview PreviewCtor24
javap -verbose PreviewCtor24
```

Program output with preview enabled:

```text
Base receives: T-001
T-001
```

`javap -verbose PreviewCtor24` for the class using Java 24 preview syntax will show version:

```text
  minor version: 65535
  major version: 68
```

This is **`68.65535`**, not `68.0`. If you omit `--enable-preview` on the Java 24 launch command, the JVM refuses to load that preview class. During compilation, `javac` likewise requires enabling preview and may emit notes; use `-Xlint:preview` when you want to locate which lines in source rely on preview.

### 6.2. Moving to JDK 25 and Newer

**Do not carry `.class` files** compiled with JDK 24 preview directly to JDK 25. JVM 25 loads `68.0` normally, but **rejects `68.65535`** per the JVMS.

Because this example's source using Flexible Constructor Bodies is standard as of JDK 25, on **JDK 25** you can recompile with:

```bash
# Run with JDK 25 javac and java in a clean build environment.
javac --release 25 PreviewCtor24.java
java PreviewCtor24
javap -verbose PreviewCtor24
```

The class compiled by JDK 25 at source level 25 can be `69.0` (with no preview marker if no other preview feature is used) and runs on supporting JDK 25+ runtimes. It will **not** run on JDK 24 because major 69 is newer than JVM 24. If using a JDK 26/27 compiler to build for a JDK 25 runtime, you can specify `--release 25` **if source/APIs are compatible** and the compiler supports that target.

**Do not use** `javac --release 24 --enable-preview` on JDK 25/26/27 to "rebuild Java 24 previews": `--enable-preview` at **compile time** only supports **preview features of `javac`'s current release**. If code used a preview feature from JDK 24 that was later withdrawn or had its semantics changed, update the source code rather than tweaking flags.

## 7. Runtime Compatibility Matrix: Reading Each Row Properly

| Class File / Compile Condition | JVM 21 | JVM 24 | JVM 25+ (incl. 27) |
| --- | --- | --- | --- |
| `65.0`, stable Java 21 code/APIs | **Can run** | **Can run** | **Can run** |
| `68.0`, stable Java 24 code/APIs | **No**: JVM too old | **Can run** | **Can run** |
| `68.65535`, Java 24 preview | **No** | **Only with `--enable-preview`** | **No**, even with `--enable-preview` |
| `69.0`, stable Java 25 code/APIs | **No** | **No** | **Can run** on JVM 25+ |
| `71.0`, stable Java 27 code/APIs | **No** | **No** | **Only JVM 27+** |

"Can run" means **the class-file format is accepted by the JVM version-wise**; the application still needs APIs present, valid dependencies, module resolution, native libraries, and runtime compatibility. In particular, a `65.0` file generated by a bytecode transformer might reference an API absent from Java 21; checking the header alone is not enough to conclude the whole program runs properly.

**Two common misconceptions:**

- Java 27 supporting **major 68.0** does not mean Java 27 supports **68.65535**. The JVM identifies preview releases by **both major and minor**.
- `java --enable-preview` on Java 27 only permits **Java 27** previews; it never re-enables any historical Java 24 preview.

## 8. Flag Placement and Version Discipline

### 8.1. At Compile Time

```bash
# Code using only stable Java 24 syntax/APIs:
javac --release 24 Api24.java

# Code actually using Java 24 preview:
javac --enable-preview --release 24 PreviewCtor24.java

# On JDK 24 compiler: cannot use 24 preview with release 21:
javac --enable-preview --release 21 Portable.java
```

The third command **is rejected** because `--enable-preview` must match the compiler's **current release level**, which is **24** when using JDK 24 `javac`. You can substitute `-source 24` for `--release 24` alongside `--enable-preview` where appropriate, though `--release` is generally clearer because it also checks platform APIs.

### 8.2. At Runtime

```bash
# JDK 24 JVM: class with 24 preview dependency
java --enable-preview PreviewCtor24

# JDK 24 JVM: stable class, preview not needed
java Api24
```

Place `--enable-preview` **before the main class name or `-jar app.jar`** so the JVM parses it as a VM option. After `-jar app.jar`, the string is passed as a program argument unless handled by the app itself. If a dependency is loaded lazily later, a preview-version error may appear **after the application has already started running**, rather than immediately at `main`.

### 8.3. Mechanisms to Keep Distinct

| Mechanism | Flag / Usage | Produces Preview Class-File Binding? |
| --- | --- | --- |
| Java language/API **preview** | `--enable-preview` of the exact release at build and runtime | **May** emit `M.65535` classes; check with `javap` |
| **Incubator** API | `--add-modules` with the appropriate module name | A different mechanism; does not auto-create preview markers just for being incubator |
| **Experimental** JVM feature | `-XX:+UnlockExperimentalVMOptions` and specific feature flag while experimental | Does not mean Java code depends on a language preview |
| **Standard Java 24** API/feature | Call APIs under appropriate source/release | Does not require `--enable-preview` merely for debuting in Java 24 |
| JVM flags/product options | Per the corresponding runtime documentation | Does not modify compiled class-file versions |

For instance, Stream Gatherers and Class-File API were standardized in JDK 24, while virtual thread pinning improvements (JEP 491) are a runtime mechanism. AOT and post-quantum cryptography changes have their own deployment requirements; they are **not** tied automatically to `--enable-preview`. Read each JEP's status before configuring builds.

## 9. When Upgrading the JDK: What Needs Recompilation?

### 9.1. Applications Using Only Standard APIs

For a Java 24 application using `Stream.gather(...)`, `68.0` class files can continue running on JDK 25/26/27 as long as libraries/runtime remain compatible. **Recompilation is not strictly mandatory just for switching JVMs**, though you must still test the system on the new runtime (modules, reflection, native access, security providers, GC, performance, tooling).

If it must also run on Java 21, you must **change the source or isolate Java 24 API usage into a separate module**; compiling code containing `Gatherers` with `--release 21` will be rejected.

### 9.2. Cases Containing `M.65535`

You must review the **source** and how each preview feature is now handled:

1. **Standardized in a newer release**: switch to the standard API/syntax and recompile with `--release` of the supported version; for example, Flexible Constructor Bodies became standard in Java 25.
2. **Preview changed**: update source according to the new specification instead of relying on old behavior as a contract.
3. **Preview withdrawn or discontinued**: replace with an appropriate standard solution; avoid locking the project onto an obsolete JVM.
4. **Uses a different preview of the new release**: only enable `--enable-preview` with clear justification, matching compiler/runtime, and an upgrade plan.

**Never use bytecode rewriting to change `68.65535` into `68.0` as a "feature conversion" trick.** The preview marker expresses dependency on semantics another JVM may not support. Arbitrarily editing headers or the constant pool can trigger class-verification failures or contract-violating undefined behavior, and never replaces recompilation and testing.

### 9.3. Third-Party Libraries Also Have Limits

An application can build with `--release 21` yet bundle dependencies built at `68.0` or `68.65535`. If the compiler actually needs to resolve those classes, the build may fail immediately; if loaded late via reflection/plugins, failure can occur at runtime.

When building a library targeting multiple runtimes, inspect **both the library's own class files and transitive dependencies**, not just the application's `main`. Multi-release JARs can also contain `META-INF/versions/N` directories holding Java-N-specific classes; verify runtime class selection and every supported branch.

## 10. CI/CD: A Proper Testing Workflow for Multi-JDK Applications

Define compatibility targets **before compiling**. For example, an organization picks Java 21 as the lowest supported runtime while the build host has JDK 27:

```text
Source using only Java 21 APIs / syntax
               │
       javac 27 --release 21
               │
          Class file 65.0
               │
      ┌────────┼─────────┐
      │        │         │
  Test JVM21 Test JVM24  Test JVM27
      │        │         │
      └────── deploy to actual runtime ──────┘
```

Checklist:

1. **Pin compiler JDK and runtime JDKs explicitly** via toolchains, containers/images, and CI matrices. Print `java --version` and `javac --version` in build/test logs.
2. **Set `--release` to the lowest runtime** that must be supported, not the highest JDK installed. Verify that the compiler still accepts `N` via `javac --help`.
3. **If previews are used**, build on the preview's exact JDK, pass the flag to both compiler and test JVM, and maintain a job to catch breakage on newer JDKs.
4. **Inspect release artifacts** with `javap -verbose` or a class-file scanner; catch majors higher than the target runtime or minor 65535.
5. **Run tests on every supported runtime**, including integration tests with realistic data and dependencies. Do not equate `--release` compilation with having tested that JVM.
6. **Check plugins/forked test JVMs**: Maven Surefire, Gradle Test, IDEs, and server-spawned processes must receive the proper runtime flags; passing `--enable-preview` to the compiler **does not automatically** pass it to the test JVM.
7. **Check runtime packaging**: executable JARs, `jlink` module images, container images, and embedded runtimes must actually bundle the intended JDK version.
8. **Run post-upgrade verification**: keep baselines for behavior, startup, GC, JIT, security, and sensitive service calls; only remove preview flags once code and dependencies no longer need them.

Example release-level config for Maven (with a supporting compiler plugin):

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Or Gradle Kotlin DSL when using the Java plugin:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

These lines **only set the compilation release level**. The JDK running Maven/Gradle itself, Java toolchain settings, and test/run JVMs must be configured separately per the build system. Never attach Java 24 preview flags to a `--release 21` configuration.

## 11. Diagnosing by Symptom Rather Than Guessing

| Symptom | Typical Cause | Action |
| --- | --- | --- |
| `invalid source release` or `release version ... not supported` | `javac` is too old or dropped support for the selected `--release` value | Check `javac --version` and `javac --help`, update toolchain, or choose a valid target |
| Compiler reports `Gatherers` API does not exist | Compiling with `--release 21` while source calls a Java 24 API | Raise minimum target to 24 or rewrite logic using APIs present in 21 |
| `--enable-preview` cannot be used with `--release 21` on JDK 24 | Preview belongs only to the compiler's current release | Use JDK 24 and release 24 for 24 previews; do not try to work around building old previews |
| `UnsupportedClassVersionError`, e.g., major 68 on JVM 21 | Runtime does not support the newer class format | Run a sufficiently new JVM or recompile source with a lower target and compatible APIs |
| `UnsupportedClassVersionError` related to `68.65535` on JVM 24 | Preview class file without flag enabled at runtime | If preview is genuinely required, run `java --enable-preview` with JDK 24 itself |
| JDK 25+/27 runtime rejects `68.65535` even with preview enabled | Class file depends on **release 24** preview | Migrate source to the new version's semantics and **recompile** |
| `NoSuchMethodError`, `NoClassDefFoundError` | API or dependency mismatch, class loading, module graph | Inspect classpath/module path, loaded JARs, and matching API/runtime |
| Build PASSES but test JVM fails elsewhere | Compiler, test fork, IDE, and container use different Java versions | Log the version in each process; align test runtime to the matrix |
| Source using 24 preview fails to compile with `--release 24` on JDK 27 | Source 24 cannot accept previews belonging to a different release | Migrate syntax/APIs and compile under the new release instead of re-enabling old previews |

**Distinguishing errors:** `UnsupportedClassVersionError` concerns **loading the class file**, whereas `NoSuchMethodError` can occur even when the class header is valid if binary calls do not match the runtime API. Each error requires a different investigation path.

## 12. Hands-On Labs and Self-Check Questions

### Lab A — Checking Stable Class Files

1. Create `Portable.java` from section 2, compile on JDK 24 (or newer) with `--release 21`.
2. Run `javap -verbose Portable` and confirm `65.0`.
3. If both JDK 21 and JDK 24 are available, use **each runtime separately** to run the same `.class`; verify not only output but also the actual `java` binary path.
4. Recompile with `--release 24`, observe `68.0`, and explain why JVM 21 cannot load this version.

### Lab B — Testing API Boundaries

1. Compile `Api24.java` containing `Gatherers.windowFixed` with `--release 21` and observe the error.
2. Compile the same source with `--release 24` and observe `68.0`.
3. Explain why adding `--enable-preview` does not resolve the missing Gatherers API in Java 21.

### Lab C — Observing the Preview Marker

1. Using **actual JDK 24**, compile `PreviewCtor24.java` with `--enable-preview --release 24`.
2. Use `javap -verbose` to inspect `68.65535`.
3. Test running with and without `java --enable-preview` on JVM 24 and note the difference.
4. In a separate **JDK 25 test environment**, observe the JVM refusing to load `68.65535`, then recompile the source as standard Java 25 and check the new `69.0` class.
5. State why you must never manually edit minor `65535` down to `0`.

### Lab D — CI Matrix

Design a library project with a policy to "support Java 21, 24, and 27 runtimes". Propose:

- Chosen compiler JDK and target `--release`.
- List of JVMs for running unit/integration tests.
- Rule for handling a dependency containing only `68.0` classes.
- Method to detect artifacts containing `68.65535`.
- Assessment approach if the team wants to use Gatherers in a module that must support Java 21.

### Self-Check Questions

- In `javac 27 --release 21`, what independent meanings do 27 and 21 have?
- Why is `--release` more reliable than using `--source`/`--target` alone when building applications for older Java versions?
- Why can `68.0` run on JDK 27 while `68.65535` is rejected?
- Why cannot `--enable-preview` be used to enable **Java 24 previews** on **JDK 27**?
- Once a preview feature becomes standard in a later JDK, what must be done with **bytecode** built during the preview release?
- Why is a matching class-file version not enough to prove runtime APIs, modules, and dependencies are compatible?
- When building with Maven/Gradle, which JVMs besides the compiler JDK must be checked?

## 13. Official Sources for Version-Specific Verification

- [Oracle JDK 24 — `javac` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): `--release`, `--source`, `--target`, `--enable-preview`, platform API limits.
- [Oracle JDK 27 — `javac` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): verifying `--release` rules still apply on newer JDKs.
- [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): building and running previews with the **exact matching release**.
- [Java Virtual Machine Specification SE 24 §4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html): version 68, minor `0`/`65535`, and preview loading conditions.
- [Java Virtual Machine Specification SE 27 §4.1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html): JVM 27 accepts major 71 and does not load `M.65535` classes from older releases.
- [Java Virtual Machine Specification SE 27 §1.5](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html): previews from different releases cannot be mixed.
- [JDK 24 Class-File API — `ClassFileVersion`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html): explicitly describes `majorVersion`/`minorVersion` and that only a matching-version JVM with preview enabled loads the corresponding marker.
- [JDK 24 Class-File API — `ClassFile.JAVA_24_VERSION`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): classfile major constant `68`.
- [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485), [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492), [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): comparing standard APIs and features promoted from preview to standard.

**Key takeaway for sustainable upgrades:** decide the **minimum runtime** before choosing `--release`; verify **APIs + class files + dependencies** in the artifact; use previews only from **the exact release being compiled/run**; and when upgrading to a newer JDK, **recompile `M.65535` classes after updating source for the new feature status**. `--release` controls compatibility at compile time, while runtime matrices and tests verify actual deployment.
