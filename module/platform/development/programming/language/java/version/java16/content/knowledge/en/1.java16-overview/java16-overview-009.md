# Reading Compiler Diagnostics to Detect APIs Exceeding Java 16

> **Chapter:** Java 16 Overview  
> **Scope:** Use `javac` diagnostics to spot API calls not present in Java 16 and distinguish version mismatches from type, import, dependency, or module errors. This lesson focuses on stable practices: locking the baseline with `--release 16`, checking version-specific Javadoc, and choosing appropriate alternatives.

## Learning Objectives

After completing this lesson, you will be able to:

1. Read `symbol`, `location`, types, and error messages in `javac` output.
2. Recognize symptoms of code calling an API added after Java 16.
3. Distinguish baseline-exceeding APIs from typos, missing imports, classpath, module path, or dependency errors.
4. Use `--release 16` to reproduce errors reliably.
5. Check `Since` in Javadoc to confirm when an API was introduced.
6. Choose a Java 16-compatible alternative or intentionally raise the baseline.

## 1. Why Read Compiler Diagnostics Carefully?

A project may be developed on a newer JDK while the application must still support Java 16. In that setup, source code accidentally calling a newer method might compile cleanly if the build does not lock the target API surface. The application then fails only when executed on an older runtime—often with `NoSuchMethodError` or `NoClassDefFoundError`.

The compiler can catch most of these cases at build time if `--release 16` is configured. However, the diagnostic usually states only that the compiler cannot find a symbol or method. `javac` does not automatically say "this API was added in Java 21"; developers must inspect the reported type, identify the API, and check version documentation.

For instance, `List.getFirst()` has existed since Java 21. If code calls it while the project uses a Java 16 baseline, the compiler rejects it. Reading the diagnostic properly lets you recognize an API newer than the baseline rather than blindly editing imports or changing JDKs.

## 2. Always Reproduce the Error Against the Intended Baseline

Before analyzing a diagnostic deeply, verify the actual compiler and release setting:

```bash
javac --version
java --version
javac --help
```

On a newer JDK (such as JDK 25), compile with:

```bash
javac --release 16 -Xdiags:verbose -d out src/example/*.java
```

Meaning of the flags:

- `--release 16`: constrains language rules, supported Java SE/JDK APIs, and class files to Java 16.
- `-Xdiags:verbose`: asks the compiler to show more detailed diagnostic output where available.
- `-d out`: writes `.class` files to the `out` directory.

Do not use `--source 16` or `--target 16` alone to validate APIs. Those options do not lock the target platform's API surface the way `--release` does.

If building with Maven or Gradle, check the actual command and toolchain used. An IDE might compile with a different JDK than your terminal or CI. Identify which compiler emitted the diagnostic before drawing conclusions.

## 3. How to Read the Structure of a Diagnostic

A `javac` message typically includes the file path and line number, the relevant source line, a `^` caret pointing to the position, the error kind, and details about the symbol the compiler could not resolve.

Illustrative example:

```text
ApiLevelDemo.java:6: error: cannot find symbol
        return values.getFirst();
                     ^
  symbol:   method getFirst()
  location: variable values of type List<String>
```

Read from bottom to top or field by field:

| Part | What to Read | Diagnostic Question |
| --- | --- | --- |
| `ApiLevelDemo.java:6` | File and line number | Which call site failed? |
| `cannot find symbol` | Compiler could not resolve a name | Is a class, method, field, or variable missing? |
| `symbol: method getFirst()` | Name and signature the compiler is looking for | Was this API added after Java 16? |
| `location: variable values of type List<String>` | Declared type of the receiver | On which exact type is the compiler looking up the method? |
| Source line and `^` | Exact expression causing the error | Are other calls or imports involved? |

**`location` is especially important.** If the compiler prints `type List<String>`, check the `java.util.List` API in Java 16. If the receiver is actually another type or generic type, verify its declared and inferred types before blaming an API version mismatch.

The error message proves what the compiler failed to resolve; it does not by itself prove the cause is a newer API. Verify release setting, types, imports, and dependencies.

## 4. Example: Detecting `List.getFirst()` Exceeding Java 16

Create `ApiLevelDemo.java`:

```java
import java.util.List;

public class ApiLevelDemo {
    static String first(List<String> values) {
        return values.getFirst();
    }
}
```

`List.getFirst()` belongs to the `SequencedCollection` API added in Java 21. Because Java 16's `List` lacks this method, compiling with baseline 16:

```bash
javac --release 16 -Xdiags:verbose -d out16 ApiLevelDemo.java
```

produces a diagnostic similar to:

```text
error: cannot find symbol
        return values.getFirst();
                     ^
  symbol:   method getFirst()
  location: variable values of type List<String>
```

Exact wording may vary slightly across JDK versions and compiler invocations, but the key facts are:

1. The unresolved symbol is method `getFirst()`.
2. The receiver has type `List<String>`.
3. The build is using `--release 16`.
4. `List.getFirst()` was added in Java 21 and is outside the target API set.

Cross-checking Javadoc:

- Java SE 16 `List`: does not have `getFirst()`.
- Java SE 21 `List`: has `getFirst()`; documentation states `Since: 21`.

This is a classic example of an API exceeding Java 16. If you remove `--release 16` and compile with defaults on JDK 21 or later, the call compiles, yet the resulting class file and referenced API no longer satisfy a Java 16 baseline.

## 5. Distinguishing Newer APIs from Other Common Errors

Not every `cannot find symbol` error is caused by a newer API. Use `symbol` and `location` to narrow it down:

| Diagnostic | Possible Cause | How to Verify |
| --- | --- | --- |
| `cannot find symbol: method getFirst()` on `List<String>` | Method absent in target release API; or misspelled method name | Check `List` Javadoc for the target release and verify spelling |
| `cannot find symbol: class SomeType` | Missing import, wrong package, class absent in release, or missing dependency | Check imports, package, API `Since` tag, and classpath |
| `package some.api does not exist` | Package absent in target platform or dependency/module missing from build | Check JDK APIs, dependencies, and module path |
| `no suitable method found` | Method name exists, but no overload matches current argument types | Read the listed candidate overloads; check types and generics |
| `method ... cannot be applied to given types` | Wrong argument count/types or mismatched overload | Compare method signature with argument types |
| `incompatible types` | Return or argument type mismatch | Check generics, assignments, and type inference |
| `class file has wrong version` | Dependency compiled for a newer Java version than compiler/runtime supports | Check artifact major version and library version |
| `module not found` or package not exported | Missing module or module does not export the needed package | Check `module-info.java`, module path, and module graph |

### Control Comparison Test

When you suspect an API is newer than the baseline, compile the same file under two configurations:

```bash
# Check the baseline to support.
javac --release 16 -Xdiags:verbose -d out16 ApiLevelDemo.java

# Check whether the newer JDK compiler recognizes the API.
javac -Xdiags:verbose -d outCurrent ApiLevelDemo.java
```

If the first fails and the second succeeds, that is strong evidence the code uses syntax or an API newer than your baseline. Even then, verify Javadoc and confirm the exact type to rule out classpath or dependency differences.

Do not treat a default compilation success on a newer JDK as evidence that the application runs on Java 16.

## 6. Checking Javadoc to Confirm Which Release Introduced an API

When a diagnostic flags a missing method or class, do not guess its version from its name. Open Javadoc for the exact class and Java version:

1. Identify the receiver type from `location` in the error.
2. Open Javadoc for that type in Java SE 16.
3. Search for the method or class; if absent, check subsequent Java releases.
4. Read the `Since` tag on the exact added member or class.
5. Inspect parameter types, return type, exceptions, and behavioral contract.

Example with `List.getFirst()`:

| Reference | Lookup Result |
| --- | --- |
| [Java SE 16 `List`](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/List.html) | No `getFirst()` |
| [Java SE 21 `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html) | Present, inherited from `SequencedCollection` |
| [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431) | Introduces ordered collections and first/last operations in Java 21 |

The `Since` tag confirms when the API joined the platform. If a method is inherited, open the superinterface documentation (such as `SequencedCollection`) to read the full contract.

### Distinguish `Since` from Compiler Version

`Since: 21` means the API has existed since Java 21. It does not mean the Java 16 compiler is broken or that you should turn on a special flag. When targeting Java 16, that API simply is not part of the permitted API surface.

A method name might also exist in a third-party library or a different type. Always check the exact class shown in `location`, rather than searching for a method name in isolation.

## 7. Choosing a Java 16-Compatible Fix

Once you confirm an API exceeds the baseline, there are three paths:

1. Use an equivalent API already present in Java 16.
2. Write a small adapter that preserves the required business contract.
3. Raise the project's minimum baseline if the ecosystem and deployment environments permit.

For `List.getFirst()`, Java 16 already has `List.get(0)`. However, the two methods differ on empty lists: `getFirst()` throws `NoSuchElementException`, whereas `get(0)` throws `IndexOutOfBoundsException`. If you must preserve `getFirst()`'s contract, handle the empty case explicitly:

```java
import java.util.List;
import java.util.NoSuchElementException;

public class ApiLevelDemo {
    static String first(List<String> values) {
        if (values.isEmpty()) {
            throw new NoSuchElementException();
        }
        return values.get(0);
    }
}
```

If your business contract allows representing emptiness explicitly, you can change the return type to `Optional<String>` and use `values.stream().findFirst()`. That changes your own application's API because callers must handle `Optional`; update tests and contract docs accordingly.

Do not swap in a "similar" API without checking:

- Behavior on empty collections.
- Handling of `null` elements.
- Element ordering.
- Thrown exceptions.
- Mutability of the returned result.
- Time complexity or runtime cost if performance-sensitive.

### When Should You Raise the Baseline?

If the application genuinely needs the new API, or frameworks/dependencies already require a newer Java version, you may raise the minimum Java version. Before doing so:

- Confirm production, container, and customer runtimes support the new version.
- Check framework, build tool, and dependency compatibility matrices.
- Run tests on the target runtime.
- Update `--release`, CI, Docker/base images, and operations documentation.
- Communicate the updated runtime requirement clearly to users or deployment teams.

Do not raise the baseline merely to silence a compiler error when the newer API adds no real value.

## 8. Other Diagnostics and How to Isolate Them

### Missing Class or Package

Example:

```text
error: cannot find symbol
import java.util.SequencedCollection;
                ^
  symbol:   class SequencedCollection
  location: package java.util
```

If a package or type was added in a newer release, `--release 16` will not expose it. Yet the exact same error appears when a third-party dependency is undeclared or a module is missing from the module path.

Check in order:

1. Does the package belong to Java SE/JDK, or to an external library?
2. If JDK, is it listed in Java 16 Javadoc?
3. If external, is the dependency on the classpath or module path?
4. If using modules, does `module-info.java` require the module and does the module export the package?

### `no suitable method found`

This typically means a method with that name exists, but none of its overloads accept the argument types passed. Read the compiler's listing of candidate overloads and required types. Possible causes:

- Wrong argument type passed.
- Generic type inferred differently from what you expected.
- The matching overload was added in a newer release.
- A different version of a dependency is visible to the compiler than intended.

Do not automatically assume this means the API exceeds Java 16. Check Javadoc and verify signatures in the target release.

### `class file has wrong version`

This usually indicates a dependency was compiled with a newer Java version than the compiler or runtime can read. For example, class file major version 65 is Java 21, while Java 16 uses major version 60.

Distinguish these failures:

- **Compiler reading a dependency:** may report an unsupported class file version.
- **Runtime loading a dependency:** may throw `UnsupportedClassVersionError`.
- **Method missing at runtime:** may throw `NoSuchMethodError`.

`--release 16` validates the source code being compiled; it does not downgrade Java 21 dependency bytecode to Java 16 bytecode. Choose a dependency version that supports your target runtime.

### `module not found` or Package Not Exported

When a project uses the module system, check:

- Is the required module on the module path?
- Is the module name in `requires` accurate?
- Does the providing module export that package?
- Are you using the right JDK and module descriptors for the target release?

Module errors usually require fixing the module path or module descriptor; bumping the release version is not always the solution.

## 9. Reading Errors in Maven and Gradle

In build tools, compiler errors are often buried inside build logs. Locate the first `javac` diagnostic, then verify which JDK/toolchain and release flag were passed to the compiler.

### Maven

Set the baseline in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>16</maven.compiler.release>
</properties>
```

Run the build:

```bash
mvn -version
mvn -e -DskipTests compile
```

`mvn -version` shows which JVM runs Maven. To inspect detailed compiler configuration, enable debug logs:

```bash
mvn -X -DskipTests compile
```

Debug logs can be long and contain environment details. When sharing logs, include only the compiler-relevant excerpt and redact sensitive machine or repository information.

### Gradle

Configure toolchain and release in Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 16
}
```

Compile with info logging:

```bash
./gradlew --version
./gradlew compileJava --info
```

On Windows, use `gradlew.bat`. `--info` displays task and toolchain details; if further detail is needed, use `--debug` selectively and avoid sharing raw logs containing internal paths or credentials.

In both Maven and Gradle, verify:

- The JDK running the build tool.
- The JDK toolchain executing compilation.
- The release value passed to the compiler.
- That the classpath/module path has the intended dependencies.
- Which API, type, or dependency the first diagnostic points to.

## 10. Quick Diagnostic Workflow

```mermaid
flowchart TD
    A["javac reports error"] --> B["Verify javac and --release 16"]
    B --> C["Read symbol and location"]
    C --> D{"Error kind?"}
    D -->|Method/class not found| E["Check Javadoc for exact type and release"]
    D -->|Type/overload mismatch| F["Check signatures and argument types"]
    D -->|Package/module missing| G["Check imports, dependencies, module path"]
    D -->|Wrong class file version| H["Check dependency bytecode"]
    E --> I{"API added after Java 16?"}
    I -->|Yes| J["Replace API or intentionally raise baseline"]
    I -->|No| K["Check typo, imports, and classpath"]
    F --> L["Fix types or overload"]
    G --> M["Fix dependencies/modules"]
    H --> N["Pick artifact supporting target runtime"]
```

Follow these steps in order:

1. Record `javac --version` and the target release.
2. Read the first diagnostic; note `symbol` and `location`.
3. Identify the receiver type or missing class.
4. Check Javadoc for the exact version and inspect `Since`.
5. Check imports, classpath, module path, and dependencies if the API appears to exist.
6. Choose a compatible API or decide to raise the baseline.
7. Run a clean build and execute tests on the minimum runtime supported by the project.

Fix the first error and recompile. One initial type or import error can cascade into many secondary diagnostics; do not treat every message as an independent bug.

## 11. Practice Exercises

### Exercise 1 — API Exceeding the Baseline

Create a program calling `List.getFirst()`. Compile it with a newer JDK using `--release 16`, record `symbol` and `location`, then check Javadoc to confirm `Since: 21`.

### Exercise 2 — Distinguish API Errors from Type Errors

Call an existing method with incorrect argument types. Compare `no suitable method found` with `cannot find symbol`. Explain why the two diagnostics call for different fixes.

### Exercise 3 — Fix for Java 16 Compatibility

Rewrite the `List.getFirst()` example using Java 16 APIs. Test both non-empty and empty lists; verify that the exception or return type matches your chosen contract.

### Exercise 4 — Dependency Version Mismatch

Simulate a dependency compiled with a newer Java version. Read the `class file has wrong version` message, identify the major version, and propose a compatible artifact version.

### Exercise 5 — Build Tool Diagnostics

In Maven or Gradle, intentionally use an API newer than Java 16, run compilation, and locate the first diagnostic in the log. Confirm the JDK/toolchain and release flag, then replace the API or adjust the baseline and re-run tests.

## Official Documentation

- [The `javac` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release` and `-Xdiags` options.
- [Java SE 16 API Specification](https://docs.oracle.com/en/java/javase/16/docs/api/index.html) — verify APIs for the baseline.
- [Java SE 21 — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html) — `List` API with newly inherited methods.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431) — Java 21 milestone for ordered collections.
- [Java Language Specification — Chapter 13](https://docs.oracle.com/javase/specs/jls/se16/html/jls-13.html) — linkage and binary compatibility.
- [Maven Compiler Plugin — Setting the `--release` of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — locking target API and bytecode in Maven.
- [Gradle Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — specifying the JDK used for compilation.

**Rule of thumb:** When encountering a compiler error, read `symbol` and `location` first, verify `--release 16`, and then inspect Javadoc for the exact type. Conclude an API exceeds the baseline only after ruling out typos, type errors, imports, dependencies, and module configuration. Choose a compatible alternative or raise the baseline deliberately, then run a clean build and test on the target runtime.
