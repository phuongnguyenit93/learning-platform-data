# Java 10 – Version Model: Determining JDK Requirements of Libraries and Build Tools

> **Context:** Java 10 → **Version Model** → **Determining JDK Requirements of Libraries and Build Tools**. This lesson teaches how to determine **which JDK a project needs to run Maven/Gradle**, **which JDK to compile and test with**, and **the minimum Java version on which a product/library can run**. Java 10 serves as the concrete milestone: class-file major version **54**, local `var`, and `List.copyOf` from Java 10. Techniques including `javac --release`, Java toolchains, bytecode inspection, dependency validation, and CI matrices remain in active use on Java 17+ and modern JDKs. **Starting new projects on a JDK no longer supported by vendors is not recommended; choose a current supported JDK suited to deployment requirements.**

## 1. Objectives and core answer

After this lesson, you can:

1. State the difference between **the JDK running the build tool**, **the JDK used by the compiler/toolchain**, **the Java language/API target**, **the test JDK**, and **the production JDK**.
2. Determine JDK requirements from official documentation, framework versions, build tool wrappers, plugins, direct libraries, and **transitive dependencies**.
3. Inspect class-file versions with `javap -verbose`; understand that Java 10 corresponds to **major 54**, Java 17 to **major 61**, and why that is only a necessary condition.
4. Use `javac --release 10` to enforce **Java 10 syntax + Java 10 platform APIs + bytecode target 10**, rather than adjusting only `source`/`target`.
5. Explain why a library built with JDK 17 **can still** emit classes runnable on JDK 10 if properly cross-compiled, yet you cannot infer that from `Build-Jdk` in the manifest.
6. Read `maven.compiler.release`, Gradle `java.toolchain`, and `options.release` configurations; distinguish the JDK running Maven/Gradle from the selected compiler.
7. Understand that Maven/Gradle plugins and annotation processors can require a **higher** JDK than the artifact's target runtime.
8. Handle multi-release JARs (`META-INF/versions/N`), module metadata, and aspects a single class-file inspection cannot fully verify.
9. Verify execution on the product's lowest supported JVM and diagnose `UnsupportedClassVersionError`, `NoSuchMethodError`, `ClassNotFoundException`/`NoClassDefFoundError`, and `InaccessibleObjectException` by root cause.
10. Organize reproducible builds using Maven Wrapper/Gradle Wrapper, toolchains, dependency versions, CI matrices, and testing on real runtimes.
11. Know how to check JDK requirements when upgrading library, plugin, framework, Gradle/Maven, or JDK versions.
12. Compile and run a Java 10 demo with a modern compiler to observe class major 54 and how `--release` restricts Java APIs.

**First principle:** **There is no single "Java version" for every part of a project.** A project may **run Gradle on JDK 17**, use a **JDK 17 compiler toolchain**, compile code with **`--release 10`**, and then **run integration tests on JDK 17**. However, this **does not prove** libraries and all dependencies run on Java 10; to commit to a Java 10 runtime, you must verify dependencies and **test directly on a Java 10 JVM** or a suitable compatibility verification environment.

## 2. Five "Java versions" to keep distinct

| Decision layer | Question to answer | Where determined |
| --- | --- | --- |
| **Build tool runtime JDK** | Which JVM runs the Maven/Gradle daemon, and what minimum JVM do the tool/plugin versions require? | `mvn -version`, `./gradlew --version`, compatibility matrix |
| **Build/compiler toolchain JDK** | Which JDK's compiler does `JavaCompile` or `maven-compiler-plugin` actually invoke? | Gradle `java.toolchain`, `javaToolchains`, Maven Toolchains |
| **Language/API/bytecode target** | Which Java syntax/APIs may code use and what class-file version is emitted? | `javac --release N`, `options.release`, `maven.compiler.release` |
| **Test JVM** | Which JVM runs unit/integration tests? | Gradle Test launcher, Maven Surefire/Failsafe toolchain/fork settings, CI jobs |
| **Production runtime JDK** | Which JVM runs on the real server/container/function? Can it run all classes and dependencies? | Docker image, deployment manifest, `java -version` on runtime, startup/functional tests |

An accurate deployment target should be a **set of constraints**, not a single number:

~~~text
Build tool: Gradle version X (checked against X's compatibility matrix)
Build JVM: JDK 17 (example)
Compiler JDK: JDK 17 via toolchain
Source/API target: --release 10 (illustrative target only)
Test JVMs: 10 and 17 if genuinely committing to Java 10 support
Deploy JVM: a version currently supported by a vendor
Library A: minimum runtime JDK published by the specific release
Library B / plugin C: separate requirement, may differ from Library A
~~~

**Do not confuse these concepts:**

- **"Built with JDK 17"** does not mean **"requires Java 17 to run"**.
- **"Bytecode 54"** does not mean the entire program is proven safe on Java 10.
- **"Source compatibility 10"** does not mean platform APIs are truly restricted to Java 10.
- **"IDE Project SDK 17"** does not guarantee the Gradle daemon/tests/toolchain also use 17.
- **"JDK 10 library"** does not mean the latest releases of that library still support JDK 10.

## 3. Start from product requirements and work backward

Before editing `pom.xml` or `build.gradle.kts`, determine:

1. **What is the lowest runtime the product must support?** This comes from customer/infrastructure requirements or library contracts. Without a backward-compatibility requirement, pick a currently supported JDK and framework-recommended version rather than keeping Java 10 as a default target merely because you are studying Java 10.
2. **Which version does the framework/app server/servlet container require?** For instance, new major versions of a framework may raise the JDK baseline. Check release notes and support tables for **the exact major/minor version used**.
3. **What baseline do direct and transitive dependencies require?** A single dependency raising its minimum to Java 17 can prevent the whole application from running on Java 10.
4. **Are the build tool and plugins recent enough to run on the chosen build JDK?** Gradle publishes compatibility matrices **per Gradle version**; Maven core, compiler plugin, test plugins, and static analyzers each have different requirements.
5. **Does the compiler support the `--release N` target?** A modern JDK supports only a limited set of older releases; verify with actual `javac --help`.
6. **Do tests, plugins, and tooling support separate toolchain/run JVMs?** Some plugins or code-generation tasks run inside the build tool's JVM.
7. **How is the product packaged?** Executable JARs, library JARs, modules/JMODs, `jlink` images, Android, native images, or Docker carry different constraints.

### 3.1. Information matrix to record for a decision

| Source | What to extract | Inferred constraint |
| --- | --- | --- |
| Library README/docs for exact version | Minimum Java/JDK, supported releases | Runtime baseline **committed by the publisher** |
| Release notes/migration guide | JDK bump requirements across upgrades | Dependency update risks |
| Published `pom.xml`/POM | Dependency versions, relevant plugin/config | Evidence aiding investigation, insufficient to guarantee runtime |
| Gradle module metadata | Variant/capability or Java compatibility attributes if present | Helps Gradle pick a matching variant; verify in practice |
| Class files inside JAR | Major/minor, preview markers, class entries | Minimum bytecode limit of loaded classes |
| `META-INF/versions/N` | Class variants for JDK ≥N | Can run on a lower baseline than **some newer variants** |
| Test suite on lowest runtime | Linkage, APIs, ServiceLoader, real code paths | Reliable operational evidence |
| CI/build logs | Actual toolchain, compiler flags, test JVM | Proves the build did not accidentally use another JDK |

**Priority order:** official docs and compatibility matrices for **the version in use** → build config/metadata → class-file/JAR inspection → testing on a real runtime. Do not stop at guessing from a class file or generic README.

## 4. Inspect the actual environment before guessing

In the project terminal:

~~~bash
java -version
javac -version
echo "$JAVA_HOME"
./mvnw -version
./gradlew --version
~~~

These are **illustrative commands**: run only whichever wrapper the project has (`mvnw` for Maven, `gradlew` for Gradle). Projects rarely need or include both. In Windows PowerShell:

~~~powershell
java -version
javac -version
$env:JAVA_HOME
.\mvnw.cmd -version
.\gradlew.bat --version
~~~

Outputs to compare:

- `java -version`: first launcher on `PATH`, which may differ from the compiler or daemon.
- `javac -version`: compiler found by the terminal; if the project uses toolchains, a task's compiler **may differ**.
- `JAVA_HOME`: default consulted by many tools, yet **insufficient to prove** Maven/Gradle/tests/IDE use that JDK.
- `mvnw -version`/`mvn -version`: Maven version and Java runtime executing Maven.
- `gradlew --version`: Gradle version and JVM/daemon/runtime details. Check logs/task config to see compiler toolchains.
- `gradlew -q javaToolchains`: lists Java toolchains detected by Gradle, when applicable plugins/tasks exist.
- Images/containers may use a different JDK than a developer machine; check **inside the runtime container** or CI, not only on a laptop.

### 4.1. Wrappers are part of reproducibility

- **Gradle Wrapper** (`gradlew`, `gradle-wrapper.properties`) pins the Gradle distribution used by the project. Run commands via the wrapper instead of relying on an uncontrolled global `gradle`.
- **Maven Wrapper** (`mvnw`, `maven-wrapper.properties`) serves the same role for the Maven version.
- Wrappers **do not automatically pin the compiler JDK**, the wrapper's Java runtime, or all dependencies/plugins; toolchains, CI images, and dependency versions still require configuration.
- On CI, pin/discover JDKs per project policy, log runtimes/versions, and catch mismatches early.

**In practice:** A project that builds cleanly in an IDE yet fails in CI is usually caused by differing Gradle JVM/Maven JVM, compiler toolchain, or plugin versions—not Java "compiling randomly."

## 5. Class-file major version: a quick diagnostic step

Every `.class` file starts with a binary header containing magic `0xCAFEBABE`, **minor version**, and **major version**. The JVM checks the class format version before loading. Classes compiled for a newer release than the runtime throw `UnsupportedClassVersionError`.

| Java SE release | Class-file major (common) |
| --- | ---: |
| 8 | 52 |
| 9 | 53 |
| **10** | **54** |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |
| 25 | 69 |
| 26 | 70 |

For Java releases **from Java 5 onward**, the basic major rule is:

~~~text
class-file major = 44 + Java feature version
Java 10 → 44 + 10 = 54
Java 17 → 44 + 17 = 61
~~~

This is a handy rule for recognizing **standard** class files, not a formula guaranteeing every class/feature runs on every runtime. Class files using **preview features** in applicable Java releases can set minor `65535`; those carry extra constraints tying them to **that exact release** and `--enable-preview`. Never read only the major version and assume preview bytecode runs on any newer JVM.

### 5.1. Inspecting a compiled `.class`

~~~bash
javap -verbose -classpath target/classes com.example.App
~~~

In the output:

~~~text
minor version: 0
major version: 54
~~~

On Windows you can filter:

~~~powershell
javap -verbose -classpath target/classes com.example.App |
  Select-String "major version"
~~~

On POSIX:

~~~bash
javap -verbose -classpath target/classes com.example.App |
  grep "major version"
~~~

If `major version: 54`, the class was emitted in Java 10 format. Still, remember:

- It can still call code in a Java 17 dependency that does not show up in **that class itself**.
- It may call Java APIs absent from Java 10 if miscompiled using only `-target`.
- It may rely on reflection, JNI, native libraries, or resources incompatible with the runtime.
- Other classes in the library may have a **higher major version** than the one you inspected.
- Multi-release JARs have rules selecting class variants by runtime.
- Too-old class-file tools may fail to parse newer class formats even when the JVM can run them; update inspection tools when needed.

### 5.2. Inspecting a class inside a library JAR

~~~bash
jar --list --file my-library.jar
javap -verbose -classpath my-library.jar com.example.lib.PublicApi
~~~

`com.example.lib.PublicApi` must be replaced with a **known real class name** in the JAR. These commands do not automatically discover all Java requirements across all classes. Checking an entire library requires scanning relevant `.class` files, direct/transitive dependencies, and dynamically loaded runtime classes.

**Trap:** If a library contains many classes, running `javap` on a single class with major 54 proves info only for **that class**. It is insufficient to claim every class in the JAR and its full dependency graph run on JDK 10.

## 6. `UnsupportedClassVersionError`: diagnosing accurately

A typical error message looks like:

~~~text
java.lang.UnsupportedClassVersionError:
  ... has been compiled by a more recent version of the Java Runtime
  (class file version 61.0), this version of the Java Runtime only
  recognizes class file versions up to 54.0
~~~

This is an **error-structure example**, not stdout from the end-of-lesson demo.

Explanation:

- `61.0` means the class was emitted using the **Java 17 class-file format**.
- The JVM recognizes only up to `54.0`, corresponding to **Java 10**.
- The error concerns **ability to read the class format**, not directly claiming every source line used a Java 17 language feature.
- The right fix is running a runtime supported by the product/library, or selecting a compatible dependency version and rebuilding/releasing with the right target if permitted and required.

### 6.1. Do not "patch the major byte" as a workaround

Modern class files can contain structures, semantics, or APIs that older JVMs do not understand. Never hex-edit a class binary to change `major 61` to `54` to "downgrade JDK," nor merely tweak JAR metadata and treat it as compatible. You must **compile with an appropriate toolchain and target**, then verify APIs, dependencies, and runtime.

### 6.2. When major version is valid yet execution still fails

| Error | Common cause | Investigation direction |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Class file newer than JVM, or invalid preview class | Check major/minor, actual running JVM, compile target |
| `NoSuchMethodError` | Runtime has the class but lacks the needed method/signature; API or dependency version mismatch | Check dependency graph, whether method exists on runtime |
| `NoClassDefFoundError` | Class failed to load/initialize, missing dependency, or initializer failure | Read cause, classpath/module path, runtime logs |
| `ClassNotFoundException` | Dynamic lookup could not find class | Check classpath/module path, service loader, shading |
| `IllegalAccessError` | Access violation at runtime linking | Check API/module exports and binary compatibility |
| `InaccessibleObjectException` | Reflection blocked by module encapsulation | Use supported public APIs, upgrade libraries |
| `UnsupportedOperationException` | API/capability unsupported under current conditions | Check behavior/runtime contract; do not always blame JDK |
| Compiler `cannot find symbol` on new API | `--release N` lacks that API in release N | Raise target if allowed or switch to a compatible API |

Do not blame every startup failure on "wrong Java installed." Read **the class name, stack trace, and dependency provenance**, and inspect the executing JDK and specific APIs.

## 7. `javac --release`: controlling Java language + API + bytecode

On JDK 9+ compilers supporting the target release, syntax is:

~~~bash
javac --release 10 -encoding UTF-8 Example.java
~~~

`--release 10` instructs the compiler to:

1. Apply language rules for **Java 10**.
2. Emit class files targeting **Java 10** (major 54).
3. Allow code to reference only **publicly available platform APIs for Java 10** per the compiler's target release API data.

This is a major advantage over `-source 10 -target 10`: `-source` mainly limits syntax and `-target` limits class files, **without preventing** code from referencing APIs of the newer JDK running the compiler.

### 7.1. Example of a Java 11 API absent in Java 10

~~~java
public class NeedsJava11 {
    public static void main(String[] args) {
        System.out.println("a".repeat(2));
    }
}
~~~

`String.repeat(int)` was added in **Java 11**. If the compiler is JDK 17, running:

~~~bash
javac --release 10 NeedsJava11.java
~~~

will **fail** because `String.repeat` is not in the Java 10 API. This is an **expected-failure test**, not a bug to fix by removing `--release`. On the test system, the compiler reports `cannot find symbol` for `repeat`.

~~~bash
javac --release 17 NeedsJava11.java
java NeedsJava11
~~~

on JDK 17+ prints:

~~~text
aa
~~~

**Lesson:** Compiling Java 10 source on **JDK 17** is not enough. Without `--release 10`, code can accidentally call Java 11+ APIs while claiming Java 10 support.

### 7.2. Practical limits of `--release`

- Only `--release` values **supported by the available compiler** can be used. Check `javac --help`; do not assume future JDKs will keep building every old release.
- `--release` cannot be combined with `-source`/`-target` in the same command.
- It guards **compiled JDK/platform APIs for the target release**; it does not automatically control **third-party libraries**, reflection, JNI, native images, OS packages, configuration, or annotation processor behavior.
- It does not convert an already-compiled Java 17 library into a Java 10-compatible library. Every dependency must be verified separately.
- If the target Java version is too old for the current compiler to support, use an appropriate supported toolchain/compiler or raise the target by product decision; do not drop API restrictions with `-target` just to make the build "look green."

### 7.3. Comparing compile switches

| Tool | Selects compiler JDK? | Limits language? | Limits class file? | Limits target JDK APIs? |
| --- | --- | --- | --- | --- |
| `javac --release 10` | No | Yes | Yes | **Yes** |
| `javac -source 10 -target 10` | No | Yes | Yes | **Incomplete** |
| Gradle `java.toolchain = 17` | **Yes** | Defaults to toolchain | Defaults to toolchain | **Does not set 10 automatically** |
| Gradle `options.release = 10` | No | Yes | Yes | **Yes** |
| Maven `maven.compiler.release=10` | No | Yes | Yes | **Yes** with supporting compiler/plugin |
| Maven/Gradle/JAVA_HOME running JDK 17 | Selects/defaults build controller JVM | Not directly | Not directly | Not directly |

**Standard design:** Select the compiler JDK via toolchain and select the target via `--release`. The two decisions complement each other and do not replace each other.

## 8. A Java 10 example that still compiles on modern JDKs

Java 10 introduced `var` for local variables and `List.copyOf` to create an unmodifiable list from an existing collection:

~~~java
var fields = java.util.List.copyOf(
        java.util.Arrays.asList("var", "copyOf"));

System.out.println(fields); // [var, copyOf]
~~~

This snippet stays within Java 10 APIs. When compiled with `--release 10` on a compatible compiler, the output class file is **major 54**.

**Distinction:** `List.of` arrived in **Java 9**, while `List.copyOf` arrived in **Java 10**. `var` is **local-variable type inference**, not dynamic typing; it does not make a List immutable and is disallowed for fields or method return types. This helps identify why source code actually requires Java 10 without deciding dependencies' minimum JDK.

## 9. Multi-release JARs: why scanning a JAR needs context

A **multi-release JAR**, standardized since Java 9, may contain:

~~~text
META-INF/MANIFEST.MF
com/example/Api.class
META-INF/versions/11/com/example/Api.class
META-INF/versions/17/com/example/Api.class
~~~

If the manifest enables `Multi-Release: true`, a multi-release-capable Java runtime picks the class variant matching **the running JVM version** (preferring the highest variant not exceeding the runtime) instead of always using the base class.

This affects how minimum JDK is determined:

- The base `com/example/Api.class` may be compiled for an older Java version.
- The variant in `META-INF/versions/11` may use Java 11 features.
- The variant in `META-INF/versions/17` may use Java 17 features.
- **You cannot conclude min JDK = 17 simply because the JAR contains a major 61 class** if it is only an optional version-specific variant and the base variant runs on lower JDKs.
- Conversely, if **a base class** or shared dependency unconditionally loads a Java 17 class, the application baseline may still be 17.
- To know behavior on Java 10, inspect **the exact class variant a Java 10 JVM selects**, the manifest, and all required class-loading paths.

Useful commands:

~~~bash
jar --list --file library.jar
javap --multi-release 10 -verbose -classpath library.jar com.example.Api
javap --multi-release 17 -verbose -classpath library.jar com.example.Api
~~~

`javap --multi-release` inspects the class variant for a given release when supported by the JAR and tool. Testing on the corresponding JVM remains the final confirmation. Never scan for **the highest major across all entries** and blindly declare it the minimum runtime for a multi-release JAR.

### 9.1. Signals that can mislead

- `Multi-Release: true` is a manifest attribute; merely having a `META-INF/versions` directory does not mean the runtime automatically uses every variant in all contexts.
- `Automatic-Module-Name` or module descriptors help with module naming, yet **do not state** the minimum Java runtime for the artifact.
- `Build-Jdk` or `Build-Jdk-Spec` in the manifest usually reflects part of the build environment; it is **not a minimum runtime commitment**, because artifacts can be cross-compiled with `--release`.
- A JAR published from CI running JDK 21 can contain major 54 classes; recording JDK 21 in the manifest **does not change** major 54 class files.
- Versioned service/resource behavior and runtime APIs still require checking per implementation.

## 10. Determining a library's JDK requirements

### 10.1. From documentation and release notes for **the exact version**

When adding or upgrading a library:

1. Pin exact coordinates and version: Maven `groupId:artifactId:version` or Gradle dependency notation.
2. Read the **system requirements/minimum Java** page, release notes, and migration guide for that exact version, not just the `main` branch README.
3. For frameworks, check compatibility across **JDK, servlet container, bytecode enhancement, annotation processors**, build tools, and plugins.
4. Check secondary artifacts/modules that may have different baselines, e.g., core library vs. optional integrations.
5. Inspect the actually resolved versions and transitive dependencies (which may differ from directly declared versions).
6. When variant metadata (`org.gradle.jvm.version`, etc.) exists, check variant selection rules; **do not assume all module metadata includes this attribute**.
7. Inspect class files of classes the code actually loads; watch for multi-release JARs and dynamic loading.
8. Run smoke/integration tests on **the lowest supported target runtime**.

**Why must it be the exact release?** Maintainers can raise minimum JDK in **a new major release**. Library X version A running on Java 10 does not imply version B released later will as well.

### 10.2. Scanning the dependency graph

With Maven:

~~~bash
./mvnw dependency:tree
./mvnw help:effective-pom
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency some-library --configuration runtimeClasspath
~~~

These are **illustrative commands**; replace `some-library` with a real name. Dependency resolution via BOMs/platforms, dependency constraints, profiles, scopes, and conflict resolution may pick a different version than what you see on one line of a build file.

**Always check at least:**

- `compileClasspath`: classes needed to compile.
- `runtimeClasspath`: classes needed at execution time; may include dependencies not directly visible at compile time.
- Test dependencies/annotation processors: have their own JDK requirements.
- Plugin/buildscript dependencies: execute inside the build tool's JVM or separate workers, unlike the final library's runtime.

Do not run only `dependency:tree` and guess baselines from version names; inspect requirements and/or classes.

### 10.3. Metadata can help, but is not an absolute guarantee

Maven POMs may contain `maven.compiler.release`, Enforcer plugin rules, or Java target properties. However, a published POM does not always reflect exactly how an artifact was built; parent profiles or build systems may override settings. Gradle metadata may declare JVM variant compatibility depending on how a library was published. Treat metadata as **one piece of evidence**, not a replacement for testing on a real runtime.

### 10.4. Libraries using reflection, JNI, and classpath scanning

Even when class-file majors match and the compiler used `--release`, the runtime may still lack:

- Modules/JDK services/providers required by the library.
- Public methods invoked via reflection or `MethodHandle` missed by static checks.
- Native libraries compatible with OS/architecture/JNI.
- Resource files/ServiceLoader implementations.
- Runtime dependencies loaded conditionally via configuration/feature flags.
- Reflective access blocked by module encapsulation.
- Behavioral differences across JDK/tzdb/locale/security settings.

Therefore, concluding "Java 10 compatible" requires **testing real execution paths**, not merely reading `major version: 54`.

## 11. Gradle: the JDK running Gradle differs from Java toolchains

Gradle maintains a **Java compatibility matrix per Gradle version**, covering two distinct capabilities:

1. JVMs permitted to **run Gradle**.
2. JDKs usable as a **toolchain to compile/test**.

A JDK may be supported by Gradle as a toolchain before or after it is supported as the JVM running the Gradle daemon itself. Do not assume the highest JDK usable for compilation can run the daemon.

### 11.1. Verifying Gradle wrapper and runtime

~~~bash
./gradlew --version
./gradlew -q javaToolchains
~~~

On Windows use `.\gradlew.bat`. The first command shows how Gradle itself is executing; the second lists JDKs detected/configured as toolchains (when the Java plugin is applied).

Before upgrading a build JDK or Gradle wrapper, check:

- [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) for **your chosen Gradle version**.
- Release notes/migration guides for Gradle and critical plugins.
- How Gradle daemon JVM, Gradle toolchains, Gradle Test launchers, and IDE Gradle JVM are configured.
- JDK requirements for Groovy/Kotlin/Android plugins and annotation processors.

Never apply a blanket claim like "Gradle always needs Java 8/11/17" across all Gradle versions. Baselines **change by Gradle release**. Read the **current compatibility table matching your wrapper version**, not numbers from an old blog post.

### 11.2. Gradle Kotlin DSL: JDK 17 compiler, Java 10 target

Example **`build.gradle.kts`**:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 10
}
~~~

This is an **illustrative configuration**; a real project must ensure the Gradle wrapper supports the JVM running Gradle and toolchain JDK 17, install/provision the proper JDKs, and configure test JVMs to match supported targets.

Meaning:

- `toolchain.languageVersion=17`: instructs Gradle Java compile tasks to use a compiler from toolchain 17.
- `options.release=10`: instructs `javac` to target Java 10 syntax/JDK APIs/class files.
- Does **not** mean the Gradle daemon runs JDK 10 or production JVM must be 17.
- Does **not** mean every library/annotation processor class file targets Java 10.
- If Java 10 is genuinely a contracted target, test on a matching Java 10 JVM (or drop/update that commitment if no longer supported in the product).

### 11.3. `sourceCompatibility`/`targetCompatibility` do not replace `--release`

~~~kotlin
// Illustrative only: INSUFFICIENT to prevent calling newer JDK APIs.
java {
    sourceCompatibility = JavaVersion.VERSION_10
    targetCompatibility = JavaVersion.VERSION_10
}
~~~

This configuration **does not automatically ensure** compilation against Java 10 platform APIs; a compiler running on JDK 17 can still see newer APIs if API level is not constrained. Use `options.release` and toolchains when strict compatibility is required.

### 11.4. Gradle Test JVM may require separate configuration

The Java plugin's toolchain generally applies to standard Java tasks, while custom tasks, plugins, or separate test launchers might not follow defaults. For a test matrix:

~~~kotlin
tasks.register<Test>("testOn17") {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
    useJUnitPlatform()
}
~~~

This is an **illustrative snippet**: you need JUnit Platform dependencies and proper `testClassesDirs` and `classpath` configuration if defining a custom test task outside project defaults; do not assume pasting it verbatim into any build script runs cleanly. The point is showing `Test.javaLauncher` can differ from the default Java toolchain.

### 11.5. Watch Kotlin/Scala/Android plugins

Kotlin/JVM, Scala, Groovy, annotation processors, the Android Gradle Plugin, and bytecode-enhancement plugins may have separate runtime/compile requirements. Do not assume `options.release=10` applies completely to every `kotlinc`/`scalac` task or generated class. Check each language compiler/plugin's documentation and inspect final artifacts.

## 12. Maven: the JVM running Maven differs from the JDK chosen by the Compiler Plugin

Maven also has two decision levels:

- The JVM running **Maven core and plugins**.
- The compiler/toolchain JDK used by a **toolchain-aware** plugin.

Maven Toolchains lets you pick a JDK for compiling/testing independently of the JVM running Maven, provided the relevant plugins support toolchains.

### 12.1. Configuring Maven 3 Compiler Plugin targeting Java 10

In `pom.xml`, with Maven 3 and a Maven Compiler Plugin supporting `release`:

~~~xml
<project>
  <!-- Standard project coordinates and metadata -->
  <properties>
    <maven.compiler.release>10</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
~~~

This is an **illustrative configuration snippet**, not a complete runnable POM; a real project needs `groupId`/`artifactId`/`version`, plugin management, and dependencies.

Depending on Maven major/Compiler Plugin version, recommended syntax may evolve; check [Maven Compiler Plugin – Set Compiler Release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) and documentation for **the exact plugin version**. Never set a property and assume an older unsupported plugin does what you expect.

### 12.2. Maven toolchains

Maven provides a plugin/toolchains mechanism so a build can request a specific compiler JDK (e.g., 17) distinct from Maven's runtime. Depending on Maven/plugin versions, configure `maven-toolchains-plugin`/toolchain selection in the POM alongside installed or discovered toolchains.

Official documentation: [Maven – Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains).

**What to verify:**

1. `./mvnw -version` shows which Java runs Maven core.
2. Selected Compiler Plugin version, `release`, and active toolchain requirements.
3. Which compiler the task actually uses, not just `JAVA_HOME`.
4. Whether Surefire/Failsafe/test forked JVMs use the requested version.
5. Which JDKs other Maven plugins (shading, static analysis, codegen, formatting, annotation processors) require.
6. Whether `effective-pom` and build logs show settings overridden by parent POMs, plugin management, or profiles.

**There is no rule saying "if Maven runs on JDK 17, every built artifact targets Java 17."** Targets and toolchains govern compilation; dependencies and runtime testing govern actual support.

### 12.3. Enforcer rules and environment control

If a project wants to fail fast when Maven's JVM violates constraints, the Maven Enforcer Plugin offers rules such as `requireJavaVersion`. This is a **build-environment guard**, not proof that the output library targets that same Java version. You must still configure Compiler Plugin release, toolchains, and test runtimes.

Do not confuse "Maven itself must run on JDK N" with "the artifact requires JDK N." An Enforcer rule may legitimately require a higher Maven JVM than the app runtime.

## 13. Plugins, annotation processors, and code generators are also JDK dependencies

When assessing JDK requirements, components **outside ordinary compile/runtime dependencies** are often overlooked:

| Component | Where it can run | Common issue |
| --- | --- | --- |
| Gradle plugin | Gradle daemon JVM | Newer plugin raises minimum JVM and breaks build at configuration time |
| Maven plugin | Maven JVM or fork/toolchain | Plugin fails to load even when project target is low |
| Annotation processor | Compiler JVM/process | Processor requires a higher JDK than the compiler toolchain |
| Kotlin/Scala/Groovy compiler | Separate toolchain/daemon/worker | Java target and plugin JVM requirement differ |
| Unit test engine/runner | Separate test JVM | Cannot run tests on an older JVM even if app code runs |
| Code generator | Build process or external executable | Generated source/API/bytecode requires another target |
| Bytecode transformer/shader | Build tool process | Tool cannot parse newer class-file versions |
| Coverage/test instrumentation | Test JVM, agents, or build plugins | Agent does not support chosen JVM/bytecode |
| Docker/base image | Deployment runtime | Container's real JVM is lower than artifact's |
| JNI/native libraries | Runtime per OS/architecture | Java bytecode matches yet native binding fails |

These components have **their own version compatibility matrices**; it is not enough that the Java compiler supports `--release 10`. An "Unsupported class file major version" error in Gradle/Groovy/bytecode parsers may be **an outdated class-file analysis tool** rather than an insufficient runtime JVM; read the stack trace to distinguish them.

### 13.1. Why inspect annotation processors separately?

Production code compiles with `--release 10`, yet an annotation processor runs inside **the modern compiler process** and may require JDK 17 APIs. It is not necessarily packaged into the runtime artifact; that setup can be completely valid. Conversely, classes/sources generated by a processor might invoke library APIs absent from the target runtime. Verify both output and tests.

### 13.2. Do not "upgrade the runtime JDK" just to fix every plugin issue

If a build plugin requires a newer JDK while the app must keep a lower target, you can sometimes upgrade **the build tool or compiler JDK** and retain `--release` to emit artifacts for the lower target. Do so only when Gradle/Maven/plugin versions support that combination and you have real tests on the target runtime. Never force one Java version across all tools merely to simplify a diagram.

## 14. `jdeps` finds static dependencies, cannot prove minimum runtime alone

`jdeps` analyzes Java class/archive dependencies. Examples:

~~~bash
jdeps --multi-release 10 --jdk-internals library.jar
jdeps --multi-release 10 --print-module-deps library.jar
~~~

Explanation:

- `--multi-release 10` analyzes multi-release JARs for that release, when supported by the JAR and tool.
- `--jdk-internals` helps detect static dependencies on **JDK internal APIs**.
- `--print-module-deps` helps identify needed modules for a valid analysis; it **does not promise** to assemble every dynamic runtime dependency.
- For external dependencies, pass appropriate `--class-path`/`--module-path` so output is not filled with unresolved references.
- Code using reflection/`ServiceLoader`, dynamic proxies, native code, or conditional/config-driven loading may not appear in static analysis.

Do not treat `jdeps` output as a "Java 10 compatibility certificate" or a substitute for integration tests. Use it to narrow investigation, especially during modularization or migrating off JDK internals.

### 14.1. Module path and JDK internals

The Java Platform Module System arrived in Java 9. A library with class-file major 54 that relies on non-exported JDK APIs may encounter access errors on another runtime. `--release` prevents compiling against non-public platform APIs for the target, yet legacy code, reflection, and third-party libraries still require inspection.

Avoid treating `--add-exports`/`--add-opens` to open internals as a long-term solution for new libraries; prefer upgrading/migrating to supported public APIs. Depending on modules/runtime, using those flags may be restricted or incompatible with `--release` compilation.

## 15. Building a CI matrix to validate support claims

A solid workflow for a library or application:

1. **Build on a supported build JDK**, with pinned wrapper/plugin versions.
2. Install/select an explicit **compiler toolchain** and `--release` matching the declared baseline.
3. Verify the class-file major version of produced artifacts.
4. Analyze direct/transitive dependencies and multi-release JARs.
5. Run unit and integration tests on **the lowest committed runtime** (if a valid supported environment still exists).
6. Run additionally on one or more newer JVMs supported by the product.
7. Exercise startup, class loading/`ServiceLoader`, serialization, reflection, database drivers, networking/TLS, time zones, Unicode, and native integrations where relevant.
8. Preserve the matrix results in CI instead of relying on "works on my machine."

### 15.1. Example intentional matrix

| Job | Build JDK | Compiler target | Test JVM | Meaning |
| --- | --- | --- | --- | --- |
| Compile baseline | 17 | `--release 10` | 17 | Enforces target source + Java platform APIs and produces major 54 |
| Runtime compatibility | 17 | Uses built artifact | 10 **if committed and organizationally accepted for support** | Verifies dependencies and code paths on lowest JVM |
| Newer runtime | 17 | Uses built artifact | 17 | Checks forward compatibility on newer JVMs |
| Tooling verification | Per Gradle/Maven matrix | Per build file | Per plugin requirements | Verifies build tool/plugins work with the chosen JDK |

**Note:** Java 10 is an old non-LTS release. A Java 10 matrix suits only **training examples** or projects with explicit legacy-platform contracts and approved security mitigations. For new projects, set the minimum runtime to **an actively supported JDK** and include that exact version in CI.

### 15.2. Why testing on JDK 17 does not prove Java 10 compatibility

JDK 17 can load major 54 classes, whereas JDK 10 cannot load major 61 dependencies and lacks newer JDK methods a library might invoke dynamically. Testing "passes on the new JDK" proves only the new-JVM case in the matrix, **not** backward compatibility.

Conversely, some issues occur only on newer JVMs due to module encapsulation, security policy changes, TLS defaults, tzdb updates, or legacy reflection code. Therefore, if a library declares multi-JVM support, test both **min** and **key newer versions**.

## 16. Publishing libraries: declare minimum JDK explicitly

As a library author, you should:

1. Publish in README/release notes: **Minimum supported Java runtime** and tested JVMs.
2. Specify compiler/target language and toolchains in build config, not solely in docs.
3. Pin/manage Gradle/Maven versions so CI builds stay reproducible.
4. Verify actual built artifacts (`javap`/bytecode scanner/Gradle metadata).
5. Ensure dependencies do not exceed the promised baseline, even as dependency resolution shifts versions.
6. Document minimum-Java bumps as **breaking changes/migration requirements** across major/minor releases.
7. For multi-release JARs, document the base runtime baseline and version-specific enhanced implementations.
8. Check runtime integrations and non-class-file requirements like OS/architecture/JNI.
9. Never cite `Build-Jdk-Spec` in a README as "proof of minimum Java runtime."
10. Never advertise Java 10 compatibility if you no longer test it or cannot meet security requirements.

Example of a clear declaration:

~~~text
Library 2.x:
- minimum runtime: JDK N (per library support policy)
- compiled/tested using: compiler/toolchain JDK M, --release N
- tested JVMs: N, ... [actual versions in CI]
- build requires: Gradle/Maven + JDK satisfying the corresponding compatibility matrix
- special requirements: modules/native support/Android/etc. if any
~~~

This is a **documentation template**, not a claim about a real library. Avoid vague labels like "Java 10+" without specifying plugin/framework/runtime matrices and maintaining baseline tests.

## 17. Java 10 demo runnable on modern JDKs: reading a class's own version

This example uses:

- `var` and `List.copyOf` — two Java 10 markers.
- `DataInputStream` to read the first 8 bytes of a class file (`CAFEBABE`, minor, major).
- `Class.getResourceAsStream` to open the bytecode of the loaded class itself.
- `Runtime.version().feature()` to verify the current JVM is Java 10+ without **printing an environment-specific JDK number**, keeping stdout deterministic.
- A simulated comparison: a Java 10 JVM cannot load major 61 classes, while a Java 17 JVM accepts standard major 54 format. **This simulation checks only class-file major bounds**, without guaranteeing API/dependency compatibility.

Save **`JdkRequirementDemo.java`**:

~~~java
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class JdkRequirementDemo {
    static int majorOf(Class<?> type) throws IOException {
        String resource = type.getSimpleName() + ".class";
        try (InputStream raw = type.getResourceAsStream(resource)) {
            if (raw == null) {
                throw new IOException("Missing class resource: " + resource);
            }
            DataInputStream data = new DataInputStream(raw);
            if (data.readInt() != 0xCAFEBABE) {
                throw new IOException("Invalid class-file magic");
            }
            data.readUnsignedShort(); // minor version
            return data.readUnsignedShort(); // major version
        }
    }

    static int majorForJava(int javaVersion) {
        if (javaVersion < 5) {
            throw new IllegalArgumentException("Use Java 5 or later");
        }
        return javaVersion + 44;
    }

    static boolean supportsClass(int jdkFeature, int classMajor) {
        return classMajor <= majorForJava(jdkFeature);
    }

    public static void main(String[] args) throws Exception {
        var features = List.copyOf(Arrays.asList("var", "copyOf"));
        int major = majorOf(JdkRequirementDemo.class);
        System.out.println("features=" + features);
        System.out.println("self-class-major=" + major);
        System.out.println("self-minimum-java=" + (major - 44));
        System.out.println("java-10-major=" + majorForJava(10));
        System.out.println("java-11-major=" + majorForJava(11));
        System.out.println("java-17-major=" + majorForJava(17));
        System.out.println("jdk10-loads-class54=" + supportsClass(10, 54));
        System.out.println("jdk10-loads-class61=" + supportsClass(10, 61));
        System.out.println("jdk17-loads-class54=" + supportsClass(17, 54));
        System.out.println("running-jdk-at-least-10=" +
                (Runtime.version().feature() >= 10));
        System.out.println("java10-list-copy=" +
                Objects.equals(features, List.of("var", "copyOf")));
    }
}
~~~

Compile with **JDK 17+ supporting `--release 10`**:

~~~bash
javac --release 10 -encoding UTF-8 JdkRequirementDemo.java
java JdkRequirementDemo
javap -verbose JdkRequirementDemo
~~~

If compiling into a separate directory, use `javac --release 10 -d out ...` and `java -cp out JdkRequirementDemo`; `javap -verbose -classpath out JdkRequirementDemo`.

**Verified program stdout:**

~~~text
features=[var, copyOf]
self-class-major=54
self-minimum-java=10
java-10-major=54
java-11-major=55
java-17-major=61
jdk10-loads-class54=true
jdk10-loads-class61=false
jdk17-loads-class54=true
running-jdk-at-least-10=true
java10-list-copy=true
~~~

With `javap -verbose`, the header metadata includes:

~~~text
minor version: 0
major version: 54
~~~

### 17.1. Explaining each group of stdout

1. `features=[var, copyOf]`: code uses local-variable inference and the immutable list factory appropriate for Java 10.
2. `self-class-major=54`: compiler emitted bytecode targeting Java 10.
3. `self-minimum-java=10`: computed as `54 - 44`. This is **a bound from the demo's own class file**, not a runtime dependency analysis.
4. `java-10-major=54`, `java-11-major=55`, `java-17-major=61`: each new Java feature release increases major per the class-file rule.
5. `jdk10-loads-class54=true`: simulates only the **bytecode version condition** for loading.
6. `jdk10-loads-class61=false`: a Java 10 JVM cannot understand Java 17 class files.
7. `jdk17-loads-class54=true`: Java 17 understands ordinary Java 10 class files.
8. `running-jdk-at-least-10=true`: program is running on JDK >= 10, supporting the source APIs used.
9. `java10-list-copy=true`: `List.copyOf` worked as expected.

### 17.2. Limitations of the detector demo

`majorOf` reads the exact class reachable via `getResourceAsStream`, yet:

- It does not scan every application class or transitive dependency.
- It does not check `minor=65535`/preview features.
- It does not handle all packaging formats like JMOD/nested JAR/fat JAR.
- It does not read release-specific variants of multi-release JARs generally.
- It does not prove absence of Java 11/17 API references, reflection, JNI, or module runtime restrictions.
- It must not be used to determine "a product's exact min JDK" solely by `major - 44`.

For real applications, combine **metadata → class-file scan → source/API target → dependency graph → CI runtime**.

## 18. API compilation test example: Java 11 `String.repeat`

Auxiliary file used to test compiler targets, not mixed into the Java 10 runnable demo:

~~~java
public class NeedsJava11 {
    public static void main(String[] a) {
        System.out.println("a".repeat(2));
    }
}
~~~

Actual verification results:

| Command | Result |
| --- | --- |
| `javac --release 10 NeedsJava11.java` | **Expected FAIL**: compiler cannot find method `String.repeat(int)` |
| `javac --release 17 NeedsJava11.java` | **PASS** |
| `java NeedsJava11` after compiling target 17 on JVM >=17 | Prints `aa` |

Do not "fix" Java 10 code by disabling `--release`. If a genuine Java 10 runtime is required, replace `String.repeat` with an API available in Java 10; if the product has adopted Java 17 as its baseline, raise the target per policy and verify all dependencies.

**Important boundary:** `javac --release 10` checks **JDK APIs** at compile time, yet an indirectly referenced Java 17 library can still cause runtime linkage errors on JDK 10. You must inspect the full dependency graph and test on the exact runtime.

## 19. Troubleshooting workflow from symptom to decision

### Scenario A – Application builds yet throws `UnsupportedClassVersionError` at runtime

1. Record the JVM **actually running the application** (Docker/container, service launcher, CI test JVM).
2. Read the error's class major/minor and **exact class name**.
3. Identify whether the class comes from project output or a dependency JAR.
4. Check `--release` build target and plugin/compiler toolchains.
5. If a dependency: look up the minimum JDK of the resolved version and class-file/MR-JAR variants.
6. Choose a supported runtime or compatible dependency; never hex-edit class files.
7. Run integration tests on the selected runtime.

### Scenario B – Gradle/Maven fails to start after switching JDKs

1. Run wrapper version and inspect the JDK requirement for **running the build tool**, which differs from app runtime requirements.
2. Check the compatibility matrix for your exact Gradle/Maven version.
3. Verify whether plugins/annotation processors support the new JDK.
4. Inspect `JAVA_HOME`, daemon JVM, IDE Gradle JVM, Maven JVM, and toolchains.
5. Upgrade wrapper/plugins under a tested plan; do not tweak only `sourceCompatibility`.
6. If the product target remains lower, you can still keep `--release` and runtime tests for the baseline.

### Scenario C – Runs on JDK 17, throws `NoSuchMethodError` on an older JDK

1. Check whether the missing method/class belongs to a Java Platform API newer than target or an external dependency.
2. Check whether source was compiled with `-source/-target` without `--release`.
3. If an external dependency, check resolved version/variant on the runtime classpath.
4. Rebuild source with the proper target and pick library versions supporting that runtime.
5. Test on the minimum JVM prior to release.

### Scenario D – Build plugin reports it cannot understand a newer class-file major

1. Identify who threw the error: JVM loader, Groovy/ASM/Javassist/Byte Buddy/test agent, or compiler.
2. Compare the parser/tool/plugin version against the Java class-file version it supports.
3. Upgrade the compatible tool/agent or adjust toolchain/target appropriately.
4. Never blame application source code simply because an older instrumentation plugin cannot parse newer bytecode.

### Scenario E – New plugin requires JDK 17 while application targets Java 10

This can be completely valid when **the plugin runs on build JVM 17** and the compiler targets `--release 10`, provided plugins/toolchains support the build and Java 10 tests pass. If JDK/Gradle/Maven constraints conflict, agree on officially supported version combinations. Never claim that a plugin running on JDK 17 turns all runtime dependencies into Java 10-compatible ones.

## 20. Common reasoning errors

| Wrong conclusion | Why it is wrong | Correct practice |
| --- | --- | --- |
| "`java -version` shows 17, so the compiler is also 17" | PATH, toolchains, and build daemons can differ | Inspect actual `JavaCompile`/Maven compiler |
| "`mvn -version` shows 17, so artifacts target 17" | Maven JVM differs from compiler target | Check `maven.compiler.release` and toolchains |
| "`sourceCompatibility=10` guarantees no Java 11 APIs are used" | Source compatibility does not strictly restrict JDK APIs | `options.release=10` |
| "`-target 10` means full Java 10 compatibility" | Bytecode target does not block newer APIs | `--release 10` and runtime tests |
| "Major 54 proves the whole library is Java 10 compatible" | Dependencies/reflection/native/MR-JARs may differ | Scan artifact graph + CI runtime |
| "Having Java 17 classes in `META-INF/versions/17` means min Java=17" | Multi-release JARs can have a lower base variant | Check manifest and variant per runtime |
| "Manifest `Build-Jdk-Spec` is the minimum runtime" | Describes the build environment, not public runtime contract | Docs + target + runtime tests |
| "One direct dependency supporting Java 10 is enough" | Transitive dependencies can raise the baseline | Inspect `runtimeClasspath`/graph |
| "New Maven/Gradle always runs on every Java" | Tool versions have support ranges | Check version-specific compatibility matrix |
| "A high compiler JDK cannot build lower targets" | `--release` and toolchains support cross-compilation | Separate build JDK from target |
| "A plugin requiring a high JDK forces the app runtime higher" | Plugins usually are not packaged into the artifact | Separate plugin/build classpath from runtime classpath |
| "Testing on JDK 17 proves Java 10 support" | Newer JVMs support broader APIs/bytecode | Test the baseline JVM |
| "Compiler `--release` definitely checks all native/reflection" | Checks only JDK APIs/language/class files | Integration tests and dependency audits |
| "JDK 10 is old, so deploy new apps on Java 10 to learn" | Old JDKs carry maintenance/security risks | Learn Java 10 semantics, deploy a supported JDK |
| "Changing the binary major version downgrades the runtime" | Format/API semantics may be incompatible | Recompile with the right target |
| "Gradle Java toolchain automatically changes target runtime API" | Toolchain selects compiler, does not restrict target APIs | Use `options.release` |
| "One Java version number solves every constraint" | Build JVM, compiler, test JVM, runtime, and plugins are independent | Build a constraint matrix |

## 21. Self-check exercises and answers

**Exercise 1.** A JAR contains a `major 54` class. Which Java version was it compiled for at the class-file level?

**Answer:** Java 10. That is bytecode format info, **not** automatic proof of all runtime dependencies.

**Exercise 2.** Can a `major 61` class run on a Java 10 JVM?

**Answer:** No. Java 10 accepts class formats up to major 54; it typically throws `UnsupportedClassVersionError`.

**Exercise 3.** Does `javac --release 10` restrict Java 10 APIs in source code?

**Answer:** Yes, for Java/JDK platform APIs supported for that target, along with syntax and class-file version; it does not automatically control third-party libraries or dynamic code.

**Exercise 4.** Why is `javac -source 10 -target 10` insufficient?

**Answer:** It can compile code using newer APIs from the JDK running the compiler because it does not constrain JDK platform APIs as `--release` does.

**Exercise 5.** An application is built with JDK 17, producing a major 54 artifact. Does it **definitely** run on JDK 10?

**Answer:** No. You must check runtime dependencies, API calls, multi-release entries, reflection/JNI, and integration tests on a Java 10 JVM if that is the committed baseline.

**Exercise 6.** Can `String.repeat` (Java 11) be called in code targeting `--release 10`?

**Answer:** No. The compiler rejects references to Java 11 APIs under target 10.

**Exercise 7.** Which JDK does `mvn -version` show?

**Answer:** The JVM running Maven, not necessarily the compiler JDK or product runtime.

**Exercise 8.** Which JDK does `gradlew --version` show? Is it enough to infer the Test task's JDK?

**Answer:** It shows build-tool runtime info, yet Java toolchains or the Test Java launcher may differ; inspect task/toolchain config.

**Exercise 9.** What do Gradle `java.toolchain.languageVersion=17` and `options.release=10` mean?

**Answer:** Java 17 compiler toolchain, Java 10 source/API/class-file target. Does not automatically prove dependencies run on a Java 10 JVM.

**Exercise 10.** A multi-release JAR has major 61 classes in `META-INF/versions/17` and major 54 base classes. Is the minimum JDK definitely 17?

**Answer:** No. A Java 10 runtime can use the base variant if the JAR is properly configured as MR and other dependencies fit. Inspect the entire JAR and runtime behavior.

**Exercise 11.** Will a new Gradle 9.x/JDK version definitely start on every JDK?

**Answer:** No. Consult the compatibility matrix for **that exact Gradle wrapper version**. Running Gradle differs from using a JDK as a compile/test toolchain.

**Exercise 12.** A Maven plugin requires a Java 17 build JVM while the artifact targets Java 10. Can that be valid?

**Answer:** Yes, if compiler/toolchain/plugins support that combination and the artifact plus dependencies are tested on the baseline runtime.

**Exercise 13.** Does `Build-Jdk-Spec: 17` in a manifest suffice to conclude minimum runtime Java 17?

**Answer:** No. It may describe only the JDK that built the artifact; `--release 10` can still emit major 54 classes.

**Exercise 14.** Does `jdeps` prove there are no reflection/JNI or dynamic service-loading errors?

**Answer:** No. It analyzes static dependencies; dynamic behavior and native libraries still need testing.

**Exercise 15.** Why must you inspect `runtimeClasspath` in addition to `compileClasspath`?

**Answer:** Runtime may select different dependency versions or add libraries not used directly at compile time; minimum runtime JDK must cover all actual dependencies.

**Exercise 16.** Can you run tests on Java 17 and claim Java 10 support?

**Answer:** No. If committing to Java 10, test on Java 10 or follow a scoped compatibility process with sufficient evidence, not just tests on a newer JDK.

**Exercise 17.** What about a major 54 class using preview minor 65535?

**Answer:** Preview class files impose strict constraints tying them to the exact JVM feature release with preview enabled per that release's rules. Never check only major; note that Java 10 did not have preview features in the mechanism of later releases, so this example serves as a general warning about `minor=65535`.

**Exercise 18.** If source still uses Java 10 semantics for learning, should you deploy production JDK 10 today?

**Answer:** Not purely for learning purposes. Operate on a vendor-supported JDK and verify security policies; Java 10 is an example for the version/bytecode model.

**Exercise 19.** When a bytecode-parsing plugin reports "Unsupported class file major version," does that mean the Java runtime cannot load the class?

**Answer:** Not necessarily. Determine whether the error came from the JVM loader or a third-party tool such as ASM/Groovy/an agent. An older parser may fail to read newer class files even when the target JVM supports them.

**Exercise 20.** What makes a "minimum Java N" claim trustworthy?

**Answer:** Version-exact docs/release notes; `--release N` build target; matching compiler/toolchain and plugins; inspecting class files/dependency graph/multi-release entries; and CI testing on runtime N plus other supported versions.

## 22. Checklist when adding a library or upgrading a build tool

1. **What is the lowest JDK the product must run on?** Is it a currently supported, safe version to operate?
2. **Which runtime JDK does the exact library version require?** Have you read that version's release notes/migration guide?
3. **Do frameworks/app servers/drivers/plugins require a higher version?**
4. **What transitive dependencies resolve?** Does any runtime-only artifact bump min Java?
5. **Are there multi-release JARs?** Have base/variants been checked against the real JVM?
6. **Do class-file majors/minors of the artifact and dependencies match?** Are there preview markers?
7. **Which JDK does the compiler actually use?** Do toolchains and `javac -version` match expectations?
8. **Which JVM runs the build tool itself?** What do `mvnw -version`/`gradlew --version` report?
9. **Do Gradle wrapper/Maven core/plugin versions support that JVM?**
10. **Do language/API targets use `--release`?** If not, why, and what is the alternative?
11. **Do any annotation processors/code generators/bytecode agents use a separate JDK?**
12. **Is the test JVM actually running the declared minimum version?**
13. **Are there integration tests for reflection/ServiceLoader/JNI/TLS/databases/native resources?**
14. **Are container/base images and serverless/runtime configurations aligned?**
15. **Is any framework/tool version implicitly overridden by a CI/IDE profile?**
16. **Are `UnsupportedClassVersionError`/`NoSuchMethodError` bugs masked by testing only on a newer JDK?**
17. **Have OS/CPU architecture and container libc/JNI been checked when native dependencies exist?**
18. **Is the minimum runtime JDK clearly documented in the library's README and changelog?**
19. **Are dependencies and wrappers locked/pinned for reproducible builds?**
20. **Is there a plan to raise baselines and retire unsupported JVMs instead of staying tied to Java 10 forever?**

## 23. Official sources to verify when applying

1. [Oracle – `javac` command, `--release`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): differs from `-source`/`-target`; restricts target platform APIs.
2. [OpenJDK – current javac man page](https://github.com/openjdk/jdk/blob/master/src/jdk.compiler/share/man/javac.md): compiler supports only a limited set of release targets; check `javac --help` on the actual toolchain.
3. [Oracle JDK 10 Release Notes – Class File Version 54.0](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): confirms Java 10 class-file major **54**.
4. [Java SE 17 – JVM Specification `4.1, ClassFile Structure`](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html#jvms-4.1): magic, minor, and major version.
5. [Java SE 17 – `UnsupportedClassVersionError`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/UnsupportedClassVersionError.html): class-file version unsupported by JVM.
6. [Java SE 17 – `javap`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): inspecting class-file info with `-verbose`.
7. [Java SE 17 – `jar`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html): creating/listing/multi-release JARs and manifests.
8. [Java SE 17 – `jdeps`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jdeps.html): analyzing dependencies and multi-release variants.
9. [Gradle – Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): distinguishes JVM running Gradle from compile/test toolchains, updated per Gradle release.
10. [Gradle – Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): combining JDK toolchains and `options.release`, checking `JavaCompile`/`Test` launchers, toolchain discovery.
11. [Gradle – Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): targeting Java via toolchains/release.
12. [Apache Maven – Compiler Plugin `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): restricting language/platform APIs/bytecode and plugin configuration.
13. [Apache Maven – Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains): selecting a compiler JDK different from Maven's runtime JVM.
14. [Apache Maven – Enforcer requireJavaVersion](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html): checking JDK conditions of the build environment.
15. [Java SE 17 – Runtime.Version](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html): `feature()` and runtime versioning.
16. [Java SE 17 – `String.repeat`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#repeat(int)): API from Java 11, used to show `--release 10` disallows accessing newer APIs.
17. [Java SE 17 – `List.copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): API from Java 10, used in the runnable example.

**Final summary:** To **determine JDK requirements of libraries and build tools**, separate **the JVM running Maven/Gradle**, **compiler toolchain**, **Java language/API/bytecode target**, **test JVM**, and **real runtime JVM**. For Java 10, the class-file major is **54**; `javac --release 10` emits code adhering to Java 10 syntax and APIs, yet **does not automatically prove** all dependencies, reflective calls, or native paths work on a Java 10 JVM. Obtain requirements from documentation for the exact library and build-tool versions, inspect JARs/multi-release entries/dependency graphs, configure toolchains/`--release` explicitly, and **test on the actual JDKs the product commits to support**. For new projects, prefer an actively supported JDK instead of deploying Java 10 simply because it is the lesson's subject.
