# Language Version Constraints of the Active Compiler: JavaCompiler API and `--release`

## 1. The Problem to Solve

In a modern Java project, the **JDK used to compile** may be newer than **the Java version the application must support at runtime**. For instance, the build tool runs on JDK 21 while the product must run on Java 17. Without locking compatibility versions, source code can accidentally use syntax or APIs available only in newer JDKs, causing deployment failures.

Java has two common ways to invoke the compiler:

- The `javac` command line.
- **The Java Compiler API** in `javax.tools`, including `ToolProvider.getSystemJavaCompiler()`, `JavaCompiler.getTask(...)`, `DiagnosticCollector`, and `StandardJavaFileManager`.

Both approaches share a fundamental constraint: **a specific compiler only understands the language versions and targets that it supports itself**. A compiler running on JDK 17 cannot compile syntax introduced in Java 21. A JDK 21 compiler can generally compile Java 17-compatible code when given `--release 17`. However, a newer compiler **is not guaranteed to support every older Java version**; you must check the `--release` list published by that compiler.

Lesson objectives:
1. Distinguish the **running compiler/JDK** version, **source** syntax level, **bytecode target**, and **Java SE API** level.
2. Choose `--release` to simultaneously constrain language syntax, bytecode, and platform APIs.
3. Pass version configuration via `JavaCompiler.getTask(...)`; observe errors through diagnostics.
4. Use `SourceVersion` appropriately without making false assumptions about supported releases.
5. Apply the configuration in Gradle/Maven and verify artifacts on the target runtime.

The content uses APIs and options **still supported on modern Java**; examples run directly on JDK 17 and above.

## 2. Four Distinct Version Layers

| Version layer | Example | Meaning |
| --- | --- | --- |
| **Actual JDK/compiler** | `javac 21`, `javac 25` | The invoked compiler, determining which syntax and releases the tool *is capable* of handling. |
| **Source language level** | `--source 17` | The set of Java syntax/semantic rules applied to source code. |
| **Target class-file level** | `--target 17` | The `.class` format version emitted by the compiler; does not restrict which library APIs are called. |
| **Java platform API** | `--release 17` | Constrains public Java SE/JDK APIs as well as both source and target layers to Java 17. |

For example, JDK 21 has `Stream.toList()` and supports `record`, whereas JDK 11 lacks both features. When releasing an application to run on Java 11, merely generating class files with Java 11 bytecode version is **not enough**. The code must also avoid calling Java APIs added after Java 11.

Different questions require different answers:

- **Which compiler is the machine using?** Run `javac -version`, check the Java toolchain in the build, or inspect the actual compiler provided to the process.
- **Which source versions does this compiler support?** Read `javac --help` options and `JavaCompiler.getSourceVersions()`.
- **Does this compiler still support `--release 11`?** Check the `--release` target list in `javac --help` or test the configuration on that compiler.
- **Can the compiled JAR run on Java 17?** Check source/API/bytecode as well as dependencies, then run integration/smoke tests on an actual JRE/JDK 17.

`java -version` shows the JVM invoked by `java`. It **does not guarantee** that `javac` on `PATH`, a Gradle toolchain, or an embedded IDE compiler is the same version; verify the exact compiler executing the task.

## 3. Why Prefer `--release`

When compiling for Java 17 with a newer compiler, the recommended configuration is:

```bash
javac --release 17 -d out src/demo/App.java
```

Here, `out` is the directory for class output, and `src/demo/App.java` is an example source path in a project. The `--release 17` option forces the compiler to:

1. Check **syntax and language rules** according to Java 17.
2. Emit **Java 17-compatible class files**.
3. Allow only **public Java SE/JDK platform APIs published for Java 17**, preventing accidental references to newer JDK APIs.

Meanwhile, setting only:

```bash
javac -source 17 -target 17 -d out src/demo/App.java
```

does not provide full API-level assurance. `-source` controls syntax, while `-target` controls class-file version. Without matching platform API configuration, `javac` running on a newer JDK can accept newer platform APIs and emit older bytecode. When deployed to the older runtime, the application risks errors such as `NoSuchMethodError` or `NoClassDefFoundError`.

**Rule:** When targeting a specific Java release on a compiler that supports it, prefer **`--release N`**. Do not combine `--release` with `--source` or `--target` in the same compilation; `javac` forbids this combination.

Decision table:

| Goal | Configuration |
| --- | --- |
| Compile with JDK 21 while supporting execution on Java 17 | `--release 17` |
| Compile with JDK 17 for Java 17 itself, needing an explicit target lock | `--release 17` |
| Check Java 11 syntax on a JDK supporting Java 11 | `--release 11` (locks both APIs and bytecode) |
| Test a Java 21-only feature when the compiler is JDK 17 | **Cannot be done on this compiler**; requires a compiler supporting Java 21 source. |
| Target an old release no longer supported by the current compiler | Use a different toolchain/compiler that still supports the target release; do not force `--release` with an invalid value. |

**No "future compilation":** a JDK cannot understand and fully support syntax from a future release it has not implemented. For example, passing `--release 25` on JDK 17 does not conjure a Java 25 compiler.

## 4. Where Does the Compiler API Receive Version Constraints?

Standard Java Compiler API:

```java
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
```

The snippet above sits inside a Java method; `compiler` may be `null` if the runtime environment lacks a compiler, such as a runtime image without the `jdk.compiler` module. Detect this case and report clearly; do not assume every Java runtime has `javac`.

Once you have the compiler, `getTask` creates a compilation task:

```java
JavaCompiler.CompilationTask task = compiler.getTask(
        null,          // Writer for other output if needed
        fileManager,   // JavaFileManager
        diagnostics,   // DiagnosticListener
        List.of("--release", "17", "-d", outputDir.toString()),
        null,          // classes for dedicated annotation processing, if any
        sources        // JavaFileObjects of sources
);

boolean ok = Boolean.TRUE.equals(task.call());
```

This snippet explains the API: `fileManager`, `diagnostics`, `outputDir`, and `sources` must exist before calling. In `getTask`, the `options` parameter receives **individual tokens exactly like `javac` options**, e.g., `"--release", "17"`. Calling `task.call()` runs compilation and returns a `Boolean` indicating success/failure; syntax/API errors normally appear via `DiagnosticCollector` when provided.

`JavaCompiler` is an API requesting the JVM's compiler; it **does not automatically download another JDK** to compile unsupported releases. If an invalid release is selected, the compiler may report an invalid option or throw a configuration exception; handle this separately from ordinary Java source errors.

## 5. Runnable Java 17+ Example: One Compiler, Two Target Releases

The example below uses the **real Compiler API** to compile Java source from in-memory strings and then tests two cases:

- **Syntax:** `record` has been supported since Java 16; running with `--release 17` succeeds, while `--release 11` fails.
- **Platform API:** `Stream.toList()` was added in Java 16; running with `--release 17` succeeds, while `--release 11` fails, even though the source uses no modern syntax constructs.

The example requires **a JDK whose compiler supports both `--release 11` and `--release 17`** (behavior verified on JDK 24). When running on another JDK, verify both releases in `javac --help` first. You do not need to install Java 11 separately.

Create a file named **`CompilerVersionDemo.java`**:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class CompilerVersionDemo {

    // A "virtual" source file to feed Java content from a String into the compiler.
    static final class Source extends SimpleJavaFileObject {
        private final String text;

        Source(String type, String text) {
            super(
                URI.create("string:///" + type + Kind.SOURCE.extension),
                Kind.SOURCE
            );
            this.text = text;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return text;
        }
    }

    static boolean compile(
            JavaCompiler compiler,
            String release,
            JavaFileObject source) throws IOException {

        Path dir = Files.createTempDirectory("compiler-release-");
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager manager =
                     compiler.getStandardFileManager(
                             diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

            var task = compiler.getTask(
                    null,
                    manager,
                    diagnostics,
                    List.of(
                            "--release", release,
                            "-d", dir.toString(),
                            "-proc:none"
                    ),
                    null,
                    List.of(source)
            );

            // false when source fails to satisfy the release requirements.
            return Boolean.TRUE.equals(task.call());
        } finally {
            // Delete class files and temporary directory after the check.
            try (var paths = Files.walk(dir)) {
                for (Path path :
                        paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }

    public static void main(String[] args) throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "No Java compiler: use a JDK with jdk.compiler");
        }

        JavaFileObject recordSource = new Source(
                "Point",
                "public record Point(int x, int y) {}"
        );

        JavaFileObject apiSource = new Source(
                "ModernApi",
                "public class ModernApi { "
                + "public static int count() { "
                + "return java.util.stream.Stream.of(1, 2).toList().size(); "
                + "} }"
        );

        System.out.println(
                "record@17=" + compile(compiler, "17", recordSource));
        System.out.println(
                "record@11=" + compile(compiler, "11", recordSource));
        System.out.println(
                "streamApi@17=" + compile(compiler, "17", apiSource));
        System.out.println(
                "streamApi@11=" + compile(compiler, "11", apiSource));
    }
}
```

**Note:** the program declares `throws IOException` on `main` and `compile`. The illustrative options were pre-verified; for simplicity, the example does not handle every compiler configuration error beyond `IOException`. In a real service, distinguish option errors from source errors.

Compile and run:

```bash
javac CompilerVersionDemo.java
java CompilerVersionDemo
```

**Exact stdout**, when the compiler supports both target releases:

```text
record@17=true
record@11=false
streamApi@17=true
streamApi@11=false
```

Detailed explanation:
1. `recordSource` uses `record`, Java 16+ syntax. The compiler under `--release 17` accepts it; under `--release 11` it rejects it.
2. `apiSource` uses only conventional syntax, yet calls `Stream.toList()`. Java 11 lacks this method; `--release 11` checks platform APIs and rejects it even though the source contains no `record`.
3. `DiagnosticCollector` captures compilation errors; here the program prints only success/failure status so output stays consistent across operating systems and locales. In a real application, use `diagnostics.getDiagnostics()` to show codes, positions, and error messages.
4. Each test writes class files (when successful) into a distinct temporary directory; `finally` cleans up the directory after each task. `-proc:none` disables annotation processing to keep the experiment focused on source/API checks.
5. The Java code of the test driver itself runs on JDK 17+; **the checked sources** adhere to their respective releases via options, so there is no conflict between `toList()` in the driver and `toList()` in the target.

### 5.1. If You Want to Inspect Errors Instead of Printing Only true/false

Replace the error-handling logic of `compile` with the following snippet **inside the block where `diagnostics` is in scope**:

```java
boolean success = Boolean.TRUE.equals(task.call());
if (!success) {
    for (var d : diagnostics.getDiagnostics()) {
        if (d.getKind() == javax.tools.Diagnostic.Kind.ERROR) {
            System.out.println(
                d.getKind() + " line=" + d.getLineNumber()
                + " code=" + d.getCode()
            );
        }
    }
}
return success;
```

This is **not a standalone program** and if applied will produce additional stdout compared to the four lines above. Exact error codes and line numbers may vary by compiler, source, and JDK; do not hardcode `javac` message wording into portable tests.

## 6. What Does `SourceVersion` Tell You, and What Does It Not?

Related APIs:

```java
import javax.lang.model.SourceVersion;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();

if (compiler != null) {
    System.out.println(compiler.getSourceVersions());
}
System.out.println(SourceVersion.latestSupported());
```

This is a snippet placed inside a Java method. Output depends on the running JDK/compiler, so there is no fixed stdout across all environments.

Distinguishing the APIs:

| API | Result | Appropriate usage |
| --- | --- | --- |
| `JavaCompiler.getSourceVersions()` | Set of `SourceVersion` values the compiler implementation declares it supports. | Inspect **source language** limits of the active compiler. |
| `SourceVersion.latestSupported()` | Latest source version fully supported by **the current execution environment**. | Reference language-handling capability of the running environment/tool. |
| `SourceVersion.latest()` | Latest source version the API can **model**. | Not equivalent to the release `javac` can emit classes for on a target runtime. |
| `javac --help` | Options/release values published by **a specific `javac`**. | Verify supported `--release N`, `--source N`, `--target N`. |

**Subtle point:** `getSourceVersions()` and `SourceVersion.latestSupported()` are **not a guaranteed list** of every `--release N` value that can produce output. `--release` also depends on the compiler bundling appropriate API/target metadata for each Java version. A compiler may understand a release's syntax while not retaining cross-compilation data for every older release. When designing a UI for users to select a Java target, retrieve the range actually supported by the compiler/build tool and handle configuration errors.

Additionally:
- Do not hardcode enum constants like `SourceVersion.RELEASE_25` in code that must **compile with JDK 17**, because that enum constant does not exist on JDK 17.
- `SourceVersion.RELEASE_17` is an appropriate constant when the compiler/API is at Java 17+, yet that does not replace verifying `--release 17`.
- To inspect emitted class files, run `javap -verbose` on the artifact; do not guess solely from IDE settings.

## 7. Clearly Seeing the Difference Between Syntax Limits and API Limits

Here is `ModernApi.java`, using fairly simple language syntax yet calling a method introduced in Java 16:

```java
import java.util.stream.Stream;

public class ModernApi {
    public static void main(String[] args) {
        System.out.println(Stream.of("a", "b").toList());
    }
}
```

On a JDK supporting both Java 11 and Java 17, running:

```bash
javac --release 17 ModernApi.java
```

succeeds. However:

```bash
javac --release 11 ModernApi.java
```

will **fail to compile**, because `Stream.toList()` is not part of Java 11's API. The exact error message depends on the compiler version.

If replaced with `-source 11 -target 11` on a newer JDK compiler without supplying Java 11 platform APIs, the compiler may still allow `Stream.toList()` to compile into a Java 11 class file. When run on Java 11, the bytecode calls a method that does not exist in Java 11, risking `NoSuchMethodError`. This is why **bytecode version compatibility does not equal API compatibility**.

In this scenario, if the JDK compiler reports an error, do not proceed to run an old `ModernApi.class` remaining on disk from an earlier compilation. Use a clean build directory or separate output directories so stale artifacts are never tested by mistake.

## 8. Integrating Java Levels in Gradle and Maven

### 8.1. Gradle Java Toolchain and Release

In Gradle Groovy DSL, an example building with a **JDK 21 compiler** while releasing classes compatible with **Java 17**:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

This is `build.gradle` content, not Java code. The two settings address **two different concerns**:
- `toolchain.languageVersion = 21` asks Gradle to select JDK 21 as the compiler, provided that toolchain is available or Gradle is configured to provision it.
- `options.release = 17` passes the intent to compile for Java 17 compatibility to `javac`.

If the project runs unit tests or code-generation tools, verify which JDK is used for **other tasks** (especially test runtime and plugins/annotation processors). `options.release` on `JavaCompile` does not automatically switch the JVM running tests/applications to Java 17; add proper testing on the target runtime.

Do not set `options.release = 17` alongside conflicting `javac` options such as `--source 21` or `--target 21`.

### 8.2. Maven Compiler Plugin

With a modern Maven Compiler Plugin, you can set in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

The goal is to instruct Maven Compiler Plugin to pass the equivalent of `--release 17` when supported by the compiler. **The Java version used to run Maven/the compiler** must still be managed separately via the JDK in CI or Maven toolchains. Do not assume setting the property above downloads or switches to JDK 17 automatically.

### 8.3. IDE and CI/CD

A build can pass in an IDE yet fail in CI, or vice versa, if compilers differ. For a multi-environment pipeline:

1. Explicitly document the minimum supported runtime, e.g., Java 17.
2. Pin the JDK/toolchain used for compilation and the chosen `release`.
3. Print/log the actual compiler/JDK in CI (`javac -version`, `java -version`, or toolchain metadata).
4. Compile with `--release 17` and run tests/smoke tests on a real Java 17 runtime.
5. Check external libraries: `--release` restricts **JDK platform APIs**, not third-party libraries to Java 17 compatibility. A dependency compiled for Java 21 can still cause a Java 17 runtime to report a class-file version error.

In multi-module projects, apply the appropriate release level per module. If an API module must run on Java 17 while an application module requires Java 21, do not automatically bump the API module's release to 21 merely because the application uses a newer compiler.

## 9. Verifying Class File Version After Build

The bytecode format has its own version (class-file major version). For example:

| Target Java release | Class-file major version |
| --- | ---: |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

After building, inspect:

```bash
javap -verbose -classpath out demo.App
```

or run `javap -verbose ModernApi.class` if you have a class file from a successful compilation. In the output, look for `major version: 61` for Java 17 class files. The `javap` command above assumes the class exists at the proper output path.

**Limitation:** `major version: 61` confirms the bytecode level yet **does not by itself prove** that the code only uses Java 17 APIs or that all dependencies are compatible. You must combine `--release`, dependency checks, and target-runtime testing.

## 10. Special Cases

**Preview language features.** `--enable-preview` only supports preview features of the current release that the compiler is running on, with a matching `-source` or `--release`. You cannot use a preview feature in JDK 21 and expect `--release 17` to compile/emit classes runnable on Java 17. Preview features have separate compile-time and runtime constraints; for stable production releases, prefer finalized features in your minimum supported release.

**Does not automatically downgrade application APIs.** `--release` guards calls to Java platform APIs; it does not check runtime implementation behavior, JNI, reflection, native dependencies, or third-party library versions. The application still needs testing on the target runtime.

**JDK running `JavaCompiler` API lacks a compiler.** `ToolProvider.getSystemJavaCompiler()` can return `null` when the runtime image lacks the `jdk.compiler` module. Running a code-generation/dynamic-compilation app requires a JDK/runtime image with the appropriate tools. `java.compiler` holds the API interfaces, while `jdk.compiler` provides the compiler implementation in standard OpenJDK/JDK builds.

**Compiler differs from the JVM running the tool.** Although the Java Compiler API by default returns the compiler bundled with the current runtime, a build tool/IDE may pick a different JDK compiler via toolchains or a separate process. The only way to verify the actual target is checking which toolchain the build task uses, which options are passed, and what artifacts are produced.

**Unsupported release.** Requesting a release outside the compiler's supported range is a configuration error; do not silently fall back to "latest" and bypass compatibility policy. Report the compiler version, requested release, and how to select the right toolchain.

## 11. Common Errors and Resolutions

| Error/symptom | Cause | Resolution |
| --- | --- | --- |
| `error: release version ... not supported` | Compiler is too old for a newer target, or current compiler dropped support for that target. | Check `javac -version` and `--release` list; switch JDK toolchain or pick a release supported per product requirements. |
| `record is not supported in -source 11` | Using post-Java 11 syntax while target is locked to Java 11. | Rewrite using supported syntax or raise target when product allows. |
| `cannot find symbol: method toList()` when compiling `--release 11` | This API did not exist in Java 11. | Use an API available in the target, or update the minimum runtime. |
| `UnsupportedClassVersionError` at runtime | A class/dependency has a higher major version than the runtime. | Check artifacts and dependencies; compile for a genuinely supported release. |
| `NoSuchMethodError` on older Java | Bytecode calls an API absent in the runtime or from a different dependency version. | Check `--release`, actual APIs, and dependencies; test on the target JRE. |
| JavaCompiler API returns `null` | Runtime lacks a system compiler. | Use a JDK/runtime image containing `jdk.compiler` or provision an appropriate compiler. |
| Compilation passes in IDE, fails in CI | Different JDK, compiler options, and dependencies. | Pin toolchain, compare `java/javac -version` and build logs. |
| `getSourceVersions()` lists a release yet `--release N` rejects it | Language list and cross-compilation data are not the same contract. | Verify option/value against the actual compiler instead of relying solely on the enum. |
| Tests still run old classes after a failed compile | Old outputs were not deleted. | Use clean builds or separate output directories; only execute artifacts from successful compilations. |

## 12. Key Takeaways

- **Compiler version** is the upper bound on syntax/semantics the compiler can understand; future source releases cannot be enabled just by changing options.
- **`--release N`** is the right choice to compile for an older Java release supported by the compiler: locks **language + bytecode + platform APIs**.
- **`-source N` and `-target N`** only address the first two aspects; watch out for platform APIs when compiling with a newer JDK.
- **`JavaCompiler.getTask`** passes options like `"--release", "17"` to the compiler; `DiagnosticCollector` helps inspect actual errors.
- **`SourceVersion` and `getSourceVersions`** assist in describing/checking language versions, not replacing verification of the `--release` list.
- True compatibility requires **the right compiler + right dependencies + actual runtime testing**.

## 13. Official Documentation

- [Oracle JDK 25: javac command — --release, --source, --target](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html).
- [Java SE 17: javax.tools.JavaCompiler](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaCompiler.html).
- [Java SE 17: javax.tools.ToolProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/ToolProvider.html).
- [Java SE 25: javax.lang.model.SourceVersion](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/SourceVersion.html).
- [Gradle: Java toolchains](https://docs.gradle.org/current/userguide/toolchains.html).
- [Gradle: Java plugin --release](https://docs.gradle.org/current/userguide/building_java_projects.html#sec:java_cross_compilation).
- [Maven Compiler Plugin: setting the --release option](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html).
