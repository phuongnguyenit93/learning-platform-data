# Specifying Source Level, Libraries, and Runtime for Java 15 Examples

## Objectives

After this lesson, you will be able to select and specify **the language version used for compilation**, **the libraries that code depends on**, and **the JVM used to run** an example; verify whether those three choices are compatible; and reproduce the results on another machine or in CI.

Java 15 is a **non-LTS** release and is no longer a maintained runtime choice for new applications. Nevertheless, Java 15 compatibility rules remain useful when learning features that became finalized in Java 15 or when verifying source code that commits to running on Java 15+. For today's learning and operations environments, use a vendor-supported JDK/JVM (such as an appropriate LTS release like Java 21 or 25) while explicitly setting the compilation level. **You do not need to install an end-of-life Java 15 JVM just to learn Java 15 syntax.**

## 1. Separating Four Commonly Confused Parameters

| Parameter | Question Answered | Example |
| --- | --- | --- |
| **Source level** | Up to which Java version does the compiler allow language syntax/features? | Java 15 |
| **APIs and libraries** | Which standard APIs may the code call, and which external dependencies are needed? | Standard APIs available in Java 15; no external dependencies |
| **Bytecode target** | For which minimum JVM level are `.class` files generated? | Class file version **59**, corresponding to Java 15 |
| **Compiler JDK / Runtime JDK** | Which JDK is used to compile, and which JVM is used to run? | Compile with JDK 21; run on JVM 21 or 25 |

**Source level is not the installed JDK version.** JDK 21 can compile code targeting Java 15 when its `javac` supports that option. Conversely, lowering only the bytecode target does not prove the code avoids calling APIs newer than that target.

For a Java 15 example with a genuine Java 15 compatibility requirement, the standard command is:

```bash
javac --release 15 -encoding UTF-8 -d out Java15Example.java
```

`--release 15` simultaneously constrains **Java 15 syntax**, **publicly accessible Java 15 platform APIs**, and **the Java 15 bytecode format**. Unlike merely combining `-source 15 -target 15`, it prevents code from accidentally using standard APIs introduced only in newer JDKs. Do not combine `--release` with `-source` or `-target` in the same invocation. Check the levels supported on your machine with `javac --help`, as a compiler supports only a subset of previous releases.

## 2. Choosing the Source Level Based on the Example's Goal

First determine what the example is **demonstrating** and where it **commits to running**:

1. **Teaching finalized Java 15 features:** use `--release 15`, using only syntax and APIs already present in Java 15. Appropriate examples: *text blocks* (multi-line strings) and `String.formatted(...)`; both remain usable in modern Java.
2. **Teaching APIs/libraries requiring newer Java:** choose a `--release` level equal to or higher than the minimum version that API requires. Do not label code "Java 15 compatible" if it needs newer APIs.
3. **Writing a new application with no Java 15 requirement:** pick a maintained Java LTS release suited to the deployment environment, and align source level, dependencies, and runtime with that decision. Do not downgrade to 15 merely because the example sits in a chapter about Java 15.

An important detail: in Java 15, **text blocks are a finalized feature**, whereas several other features from the Java 15 era were still in *preview*. For runnable, long-lived examples, prefer finalized features at the chosen source level; do not include Java 15 preview code in ordinary Java 15 examples. Syntax standardized in a later Java release requires at least that release's source level.

## 3. Choosing Libraries: Start from Java SE, Add Dependencies Only When Needed

### Standard Library

If the task only handles strings, lists, files, dates/times, streams, or basic operations, check the Java SE API first. The example below uses only `java.lang` and `java.util` from the standard `java.base` module, requiring no JAR downloads, no repositories, and no dependency declarations:

- `List.of(...)` has existed since before Java 15.
- `String.formatted(...)` was added in Java 15.
- Text blocks became finalized syntax in Java 15.

Do not assume an API present in "the JDK installed on your machine" belongs to Java 15. For example, `Stream.toList()` appeared after Java 15: code calling that method will fail to compile under `--release 15`, even when the compiler itself runs on a newer JDK.

### External Libraries

Only add a dependency when it solves a requirement that the standard API does not reasonably cover. For each dependency (including transitive dependencies), verify:

- **Minimum Java version:** do the library and its dependencies require a higher JVM than the example's target? The latest release of a library does not automatically support Java 15.
- **Purpose and scope:** is the dependency genuinely needed for the example, or does it just force learners to add configuration?
- **Maintainability:** prefer versions that still receive bug fixes and fit supported runtimes; use a lockfile/BOM or the project's version-pinning mechanism when reproducible builds are needed.
- **Classpath/module path:** non-modular code can run via `-cp`; if a project has `module-info.java`, declare and verify the module path according to the actual structure. Do not switch to the module path just because you are using Java 15.
- **Runtime classpath:** libraries required at runtime must also be present at runtime; `--release` only checks Java platform APIs and **does not verify the bytecode version or compatibility of external JARs**.

When using a build tool, inspect the dependency tree via `./gradlew dependencies --configuration runtimeClasspath` or `mvn dependency:tree` (on Windows, use `gradlew.bat` instead of `./gradlew`). If you promise support for an older JVM, test with that target JVM and the pinned JARs.

## 4. Complete Java 15 Example with No External Dependencies

Create the file **`Java15Example.java`** with the following content:

```java
import java.util.List;

public class Java15Example {
    public static void main(String[] args) {
        List<String> topics = List.of("source", "libraries", "runtime");
        String message = """
                Java 15: %d components
                Library: java.base
                """.formatted(topics.size());

        System.out.print(message);
    }
}
```

Here, `List.of` comes from the standard library, `"""..."""` is a text block finalized in Java 15, and `formatted` substitutes the element count for `%d`. The closing line of the text block follows indentation-stripping rules; the printed output contains none of the source code's leading indentation spaces.

Use a **JDK whose `javac` supports `--release 15`** (for example, JDK 21) and run from the directory containing the file:

```bash
javac -version
java -version
javac --release 15 -encoding UTF-8 -d out Java15Example.java
java -cp out Java15Example
```

**Expected stdout:**

```text
Java 15: 3 components
Library: java.base
```

The first two version commands simply confirm which compiler and runtime you are invoking; the printed version strings depend on your environment. `javac` produces `out/Java15Example.class`, and `java -cp out Java15Example` runs the class by class name, **without** appending `.class`. `--enable-preview` is unnecessary because the example uses only finalized features.

To inspect the class file target:

```bash
javap -verbose -classpath out Java15Example
```

Look for `major version: 59` in the output, which means the bytecode targets Java 15. That number alone **does not prove** the entire application and external libraries will run on a Java 15 JVM: you still need to check dependencies, APIs, and run real runtime tests if the project commits to compatibility.

## 5. Choosing the Right Runtime

Fundamental rule: **the JVM must understand the bytecode of every loaded class**, including both your code and libraries. Java 15 class files (major 59) will not run on a JVM older than Java 15; newer JVMs can generally run older bytecode, though you still must check dependencies and behavioral/API changes when deploying.

| Scenario | Appropriate Choice |
| --- | --- |
| Learning finalized Java 15 syntax | Compile with `--release 15` on a supported JDK; run on a modern LTS JVM validated by build/tests |
| New application deploying only on Java 21 | Set `--release 21` and runtime Java 21; no need to force target 15 |
| Example requires a dependency needing Java 17+ | Choose target/runtime Java 17 or higher, or replace the dependency; do not claim Java 15 support |
| Must maintain commitment to run on Java 15 | Compile with `--release 15`, check **all** JARs, and test on that exact JVM in an isolated test environment; for production, plan an upgrade to a supported Java release |

Distinguish between the **JDK used to build** (includes `javac`) and the **runtime** used to run (provides `java`). In packaged applications or containers, the runtime version also depends on the base image and packaging, not necessarily matching the JDK on a developer's machine. Choose an image/runtime that still receives security updates and pin versions according to project policy.

## 6. Configuring Projects Without Depending on Each Machine's Local JDK

If an example spans more than one file, use a build tool and declare the release level explicitly.

**Gradle, `build.gradle.kts` (example: JDK 21 compiler, Java 15 API-compatible code):**

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(15)
    options.encoding = "UTF-8"
}
```

The toolchain selects the **compiler JDK**; `options.release` is what constrains **language/APIs/bytecode**. Having Gradle run tests with JDK 21 does not substitute for testing on JVM 15 if the project promises compatibility at that level. Use a Gradle version that supports the chosen JDK toolchain and configure toolchain provisioning if environments lack that JDK.

**Maven, `<properties>` section in `pom.xml`:**

```xml
<properties>
    <maven.compiler.release>15</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

This configuration instructs a compatible Maven Compiler Plugin to pass `--release 15` to `javac`; it **does not automatically select** the JDK running Maven. Pin the plugin version in the project's build configuration, use a JDK supporting release 15, and verify the result with real build/test commands.

Choose **one** build tool per project; the single-file example in Section 4 does not require Gradle or Maven.

## 7. Troubleshooting Common Errors

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `release version 15 not supported` or `invalid target release: 15` | The `javac` in use does not support target 15 | Check `javac -version`, `javac --help`; select a supporting compiler JDK |
| `cannot find symbol` when calling an API newer than Java 15 | API is restricted by `--release 15` | Replace with an API available in Java 15, or raise the target if actually required |
| `UnsupportedClassVersionError` | The running JVM does not understand a class's bytecode, possibly from a dependency | Read the class file version in the error; check both application code and JARs; pick a compatible runtime |
| `NoClassDefFoundError` / `ClassNotFoundException` | Missing class/JAR on the runtime classpath or module path | Check packaging, runtime dependencies, and class/module names |
| `NoSuchMethodError` | A library was compiled against a different API version than the one loaded at runtime | Inspect the dependency tree and actual JAR loaded; align compile and runtime versions |
| Works in IDE but fails in CI/container | IDE, build tool, and runtime select different JDKs or classpaths | Log `javac -version`, `java -version`, toolchain config, and dependencies; re-verify in the deployment environment |

Do not work around these errors by removing `--release` or turning on preview flags arbitrarily. First identify the exact compiler, target, dependencies, and JVM involved.

## 8. Pre-Publication Checklist for an Example

1. **Goal:** Which finalized feature does the example teach? What is the minimum Java level?
2. **Source/API/bytecode:** Is `--release` set accurately? Did any API newer than the target slip in?
3. **Dependencies:** Can it use pure Java SE? If not, are the JARs compatible and maintained?
4. **Build:** Record compiler/toolchain JDK version, encoding, and compilation commands; do not rely on implicit IDE settings.
5. **Runtime:** Specify the JVM version used to run, verify classpath/module path, and test in a realistic environment.
6. **Output:** Re-run from a clean directory, verify stdout, exit code, and behavior; do not publish version-dependent output as if it were invariant.

**Reference configuration for this lesson:** `source/API/bytecode = Java 15` via `--release 15`; `dependencies = Java SE`; `compiler = JDK 21 supporting release 15`; `runtime = maintained JVM 21`. This combination accurately represents Java 15 knowledge still applicable today and produces reproducible examples.

## Official References

- Oracle, `javac` and `--release` meaning: https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html
- Oracle, Java SE 15 `String.formatted`: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html
- Oracle, Text Blocks guide (Java 15+): https://docs.oracle.com/en/java/javase/17/text-blocks/index.html
- Gradle, Java Toolchains and `options.release`: https://docs.gradle.org/current/userguide/toolchains.html
- Apache Maven Compiler Plugin, configuring compiler release: https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/set-compiler-release.html
