# Configuring javac --release 16 to Validate Syntax, APIs, and Target Bytecode

> **Chapter:** Java 16 Overview  
> **Scope:** Use a modern, supported JDK to compile code against a Java 16 baseline. This lesson explains exactly what `--release` checks, how it differs from `--source`/`--target`, how to configure build tools, and which limitations still require runtime testing.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain how `javac --release 16` simultaneously locks language rules, platform APIs, and class file version.
2. Distinguish `--release` from `--source` and `--target`.
3. Compile finalized Java 16 features using a newer LTS JDK.
4. Verify bytecode with `javap` and read errors when an API exceeds the baseline.
5. Configure Maven, Gradle, and IDEs to avoid accidentally compiling against a newer JDK or API than intended.
6. Recognize what `--release` does not verify—especially third-party libraries and runtime behavior.

## 1. Why Is `--release` Needed?

A project may be built on a machine running a new JDK while still needing to run on an older Java version. For example, a team may have JDK 25 installed, yet the application must remain runnable on Java 16.

If you only instruct the compiler to emit Java 16-compatible class files, source code could still accidentally call a newer API that exists only in JDK 25. At runtime on Java 16, the program can fail with `NoSuchMethodError` or `NoClassDefFoundError`.

The **`javac --release 16`** option handles compiler-side validation: it compiles under Java 16 language rules, allows only APIs supported in Java 16, and emits class files targeting Java 16.

Key point: `--release 16` **does not downgrade the installed JDK**. The compiler is still the modern JDK's compiler; only the compilation target platform is set to Java 16. This is the recommended way to learn and maintain a Java 16 baseline using a JDK that still receives security updates.

## 2. `--release` Controls Three Layers

When you invoke:

```bash
javac --release 16 MyClass.java
```

the compiler applies all three constraints at once:

| Layer | What Is Checked / Set | Example |
| --- | --- | --- |
| **Language** | Java 16 syntax and language rules | `record` and pattern matching for `instanceof` are accepted because they were finalized in Java 16 |
| **Platform API** | Supported, documented Java SE and JDK APIs in release 16 | `Stream.toList()` exists in 16; APIs introduced after Java 16 cannot be called |
| **Bytecode** | Class file format compatible with release 16 | Major version is **60** |

Therefore, `--release` is generally the right choice whenever a project needs a specific Java baseline. This is also the recommendation in Oracle's JDK migration guide for compilers from JDK 11 onward.

### Which APIs Are Allowed?

The JDK 25 `javac` documentation states that `--release` compiles according to the language rules of the specified Java SE release and against the **set of Java SE and JDK APIs for that release**. For earlier releases, the API surface is determined by that older release.

These are public, supported, documented APIs. `--release` does not allow code to rely on internal JDK classes, nor can encapsulation-breaking flags be used to expand the API surface of the target release. This keeps code less coupled to implementation details and more resilient during upgrades.

Do not interpret `--release` as "only `java.*` packages are allowed." A release includes documented and exported JDK APIs as specified for that release. Consult official Javadoc and `javac` documentation to verify specific APIs.

## 3. Differences Among `--source`, `--target`, and `--release`

These three options serve distinct roles:

| Option | Primary Role | Limitation If Used Alone |
| --- | --- | --- |
| `--source 16` | Accepts Java 16 language/syntax rules | Does not restrict the APIs visible to the compiler |
| `--target 16` | Emits class files targeting Java 16 format | Does not restrict syntax or APIs |
| `--release 16` | Combines Java 16 language rules, platform APIs, and class file format | Does not fully validate dependencies, environment, or runtime behavior |

Risk example: the compiler runs on JDK 25, and code uses only Java 11 syntax while calling `Stream.toList()`. If you pass only `--source 11 --target 11`, the compiler can still see JDK 25's Stream API. The resulting class file has major version 55 yet references a method that does not exist in Java 11. On Java 11, linkage can fail with `NoSuchMethodError`.

With `--release 11`, the compiler uses Java 11 platform APIs, so the call to `Stream.toList()` is rejected at compile time.

### Do Not Combine `--release` with `--source` or `--target`

Do not write:

```bash
# Invalid: javac rejects --release combined with --source/--target.
javac --release 16 --source 16 --target 16 MyClass.java
```

Use only:

```bash
javac --release 16 MyClass.java
```

`--release` already sets all three. Adding `--source`/`--target` does not make checks stricter; it causes the compiler to report conflicting options.

## 4. Example: Using Finalized Java 16 Features

Create `Java16ReleaseDemo.java`:

```java
import java.util.List;
import java.util.stream.Stream;

public class Java16ReleaseDemo {
    record OrderLine(String sku, int quantity) {}

    static List<Integer> positiveQuantities(List<OrderLine> lines) {
        return lines.stream()
                .<Integer>mapMulti((line, downstream) -> {
                    if (line.quantity() > 0) {
                        downstream.accept(line.quantity());
                    }
                })
                .toList();
    }

    static String describe(Object value) {
        if (value instanceof OrderLine line) {
            return line.sku() + " x " + line.quantity();
        }
        return "Unknown value";
    }

    public static void main(String[] args) {
        var lines = List.of(
                new OrderLine("BOOK", 2),
                new OrderLine("PEN", 0),
                new OrderLine("BAG", 3)
        );

        System.out.println(positiveQuantities(lines)); // [2, 3]
        System.out.println(describe(lines.get(0)));    // BOOK x 2
    }
}
```

What the example combines:

- `record OrderLine(...)`: data modeling with records, finalized in Java 16.
- `value instanceof OrderLine line`: pattern matching for `instanceof`, finalized in Java 16.
- `mapMulti(...)` and `toList()`: Stream methods introduced in Java 16.
- `var`: local variable type inference introduced in Java 10; not a new Java 16 feature.

Assuming JDK 25 is installed and `javac --version` confirms the compiler is JDK 25:

```bash
javac --release 16 -d out Java16ReleaseDemo.java
java -cp out Java16ReleaseDemo
```

Output:

```text
[2, 3]
BOOK x 2
```

You used the JDK 25 compiler to validate code against Java 16 and ran the compiled class files on the JDK 25 runtime. No preview flag is required because every feature in the example is finalized in Java 16.

## 5. Verifying the Target Bytecode

After compiling, run `javap`:

```bash
javap -verbose -classpath out Java16ReleaseDemo
```

Locate the line:

```text
major version: 60
```

Major version 60 is the Java 16 class file format. Common milestones:

| Java | Class File Major Version |
| --- | ---: |
| 8 | 52 |
| 11 | 55 |
| 16 | 60 |
| 17 | 61 |
| 21 | 65 |
| 25 | 69 |

Checking the major version verifies bytecode format; it does not prove full compatibility with every runtime of that version. An application also depends on APIs, modules, third-party libraries, native libraries, and JVM behavior.

### Quick Compiler Version Check

```bash
javac --version
java --version
javac --help
```

The first two commands may point to different JDK installations if `PATH` is misconfigured. `javac --help` lists the releases supported by the current compiler. The `javac` documentation specifies that supported `--release` values cover the current release and a set of earlier releases; the exact list depends on the compiler version. JDK 25 supports target Java 16.

If the compiler reports `release version 16 not supported`, check `javac --version` and your compiler path. This error usually means you are invoking an overly old compiler or a different JDK than intended.

## 6. Verifying APIs with an Isolated Example

To separate API errors from syntax errors, create `StreamApiCheck.java`:

```java
import java.util.List;
import java.util.stream.Stream;

public class StreamApiCheck {
    public static void main(String[] args) {
        List<String> names = Stream.of("an", "binh")
                .map(String::toUpperCase)
                .toList();
        System.out.println(names);
    }
}
```

Compile for Java 16:

```bash
javac --release 16 -d out16 StreamApiCheck.java
```

This succeeds because `Stream.toList()` has existed since Java 16. Now try Java 11:

```bash
javac --release 11 -d out11 StreamApiCheck.java
```

The compiler reports that it cannot find `toList()` on `Stream`, because that API did not exist in Java 11. Use this isolated test whenever you need to verify which release introduced an API.

### Verifying Syntax Separately

Create `RecordSyntaxCheck.java`:

```java
public class RecordSyntaxCheck {
    record Point(int x, int y) {}
}
```

Compile:

```bash
javac --release 16 -d out16 RecordSyntaxCheck.java
```

This succeeds because records are finalized in Java 16. Under `--release 11`, the compiler rejects `record` syntax. Thus, one check tests **language syntax**, and the other tests **API availability**.

## 7. Configuring `--release 16` in Build Systems

When working with Maven or Gradle, declare the baseline in project configuration so the terminal, IDE, and CI share the same target.

### Maven

With a `maven-compiler-plugin` version that supports `maven.compiler.release`:

```xml
<properties>
    <maven.compiler.release>16</maven.compiler.release>
</properties>
```

If the project configures the plugin explicitly, verify that the plugin version supports both the build JDK and the `release` property. The JDK running Maven/toolchain is a modern JDK; the property sets the target Java level of the source code. Do not confuse these two settings.

### Gradle (Kotlin DSL)

Select JDK 25 as the compiler toolchain and set the release target to 16:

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

The toolchain determines which JDK executes compilation; `options.release` constrains language, APIs, and output bytecode. Use a Gradle version that supports JDK 25 and check DSL syntax against your project's Gradle plugin docs.

### IDE

In IntelliJ IDEA, Eclipse, or VS Code with Java extensions:

1. Select JDK 25 as the project JDK/toolchain.
2. Set the compiler release to 16 if the project requires a Java 16 baseline.
3. Sync Maven/Gradle configuration; avoid letting the IDE use a different compiler than the terminal.
4. Inspect the actual build command in logs to confirm `--release 16` is passed.

If the IDE highlights syntax as an error while the command line compiles cleanly, check the language level and Project SDK. If the IDE succeeds while CI fails, check the JDK, toolchain, and compiler configuration in the pipeline.

## 8. Limitations of `--release`: What Still Requires Testing?

`--release` is an essential compile-time check, but **it is not a full emulator of a Java 16 environment**.

| Item | Checked by `--release 16`? | Additional Work Needed |
| --- | --- | --- |
| Java 16 language syntax and semantics | Yes | Check preview features separately if any; prefer finalized features |
| Supported Java SE/JDK APIs in release 16 | Yes | Read Javadoc for contracts, exceptions, and behavior |
| Java 16 class file target | Yes | Verify major version 60 with `javap -verbose` |
| Third-party library APIs | No | Check library versions, JDK requirements, and release notes |
| Dependency bytecode | Not downgraded | Verify artifacts/dependencies support the target runtime |
| Reflection, service loading, dynamic configuration | Incomplete | Run integration tests with realistic configuration |
| Native libraries, OS, CPU architecture | No | Test on the deployment platform |
| GC, JIT, performance, specific JVM behavior | No | Benchmark and observe on the target runtime |
| Packaging tools / runtime images | No | Test `jlink`, `jpackage`, and distribution packages separately |

### Dependencies Can Break Your Baseline

Suppose your application code is compiled with `--release 16`, yet a third-party library was built with Java 21. That library's class files may have major version 65. A Java 16 runtime cannot load those class files even though your application's own class files are major version 60.

Therefore:

- Check the JDK support matrix of every library and framework.
- Inspect dependency bytecode when a project requires running on Java 16.
- Read library release notes when upgrading versions.
- Run integration tests on the minimum supported runtime.

Do not conclude "the application runs on Java 16" merely because your application module compiles with `--release 16`.

### Annotation Processors and Build Plugins

Annotation processors, compiler plugins, and some build tools **execute on the JDK running the build**, not necessarily the target release. They may require a newer JDK or generate source/bytecode with their own requirements. Check processor/plugin versions, toolchain settings, and generated outputs.

## 9. Preview Features and Internal APIs Are Outside `--release 16` Scope

The focus here is finalized Java 16 features. Keep these distinctions clear:

- `record` and pattern matching for `instanceof` were finalized in Java 16 and do not require `--enable-preview`.
- Sealed classes were still preview in Java 16; they became final in Java 17. Do not use Java 16 preview syntax as a stable baseline example.
- The Vector API and Foreign-Memory Access API were in incubator status in Java 16; do not treat old incubator APIs as stable contracts.
- Internal JDK APIs are not guaranteed compatibility surfaces. `--release` restricts code to supported/documented APIs and does not open internal packages with encapsulation-breaking flags.

`--enable-preview` on a modern compiler applies only to preview features of that compiler's own release. You cannot pass `--release 16 --enable-preview` on JDK 25 to re-enable Java 16 preview features. If a project needs a previously previewed feature, look up its current finalized version and adopt the finalized API/syntax.

## 10. Diagnosing Common Errors

| Message / Situation | Common Cause | How to Resolve |
| --- | --- | --- |
| `release version 16 not supported` | Current compiler does not support release 16 | Check `javac --version`, `PATH`, `JAVA_HOME`; use a modern JDK |
| `invalid flag: --release` | Compiler is too old | Install and invoke a newer JDK; `--release` was introduced in JDK 9 |
| `cannot find symbol: method toList()` when targeting Java 11 | API added in Java 16 | Raise baseline to 16 if allowed, or use an API available in the older baseline |
| Syntax error on `record` declaration when targeting Java 11 | Records are not part of Java 11 language | Pick an appropriate baseline; do not change only `--target` |
| `class file has wrong version` or `UnsupportedClassVersionError` | Runtime is older than the bytecode being loaded | Upgrade the runtime or rebuild all application/dependency artifacts for the target baseline |
| `NoSuchMethodError` despite matching major version | Dependency/runtime lacks the referenced API or has a version conflict | Inspect dependency tree, runtime APIs, and test on the target runtime |
| IDE and CI give different results | JDK/toolchain or `--release` mismatch | Align Project SDK, Maven/Gradle toolchains, and pipeline |
| `--release` conflicts with `--source`/`--target` | Mutually exclusive flags configured together | Keep only `--release` |

When the compiler rejects an API, read the first error and inspect Javadoc for that exact method. When a failure occurs at runtime, inspect both the runtime and dependencies; do not rush to change compiler flags if a library is the culprit.

## 11. Standard Workflow for a Project with a Java 16 Baseline

```mermaid
flowchart TD
    A["Choose a currently supported JDK for builds"] --> B["Check javac --version"]
    B --> C["Configure --release 16"]
    C --> D["Compile source code and annotation processors"]
    D --> E{"Compilation succeeds?"}
    E -->|No| F["Read error: syntax, API, or config"]
    F --> C
    E -->|Yes| G["Verify major version 60 with javap"]
    G --> H["Check dependencies and modules"]
    H --> I["Run unit/integration tests on target runtime"]
    I --> J{"Compatible?"}
    J -->|No| K["Fix dependency, runtime, or baseline"]
    K --> C
    J -->|Yes| L["Package and release for target platform"]
```

These steps separate compiler-side source validation from runtime verification. If your production system has already moved to a newer LTS JDK, set the baseline to match your system's actual requirements; keep `--release 16` only while Java 16 compatibility is needed.

## 12. Practice Exercises

### Exercise 1 — Distinguish the Three Options

Explain why `--source 16 --target 16` does not guarantee Java 16 API compliance when compiling on JDK 25. Rewrite the command using `--release 16` and list the three aspects it locks.

### Exercise 2 — Check an API

Create a program calling `Stream.toList()`. Compile it with `--release 16`, then with `--release 11`. Record the error and cross-reference `Since: 16` in the `Stream` Javadoc.

### Exercise 3 — Inspect Bytecode

Compile a class with `--release 16`, run `javap -verbose`, and locate `major version`. Explain why major version 60 alone does not prove dependencies are compatible with Java 16.

### Exercise 4 — Inspect Build Configuration

In a Maven or Gradle project, record the JDK toolchain, release target, compiler plugin version, and CI runtime. Ensure the IDE and CI use the same baseline; explain how to verify the actual compiler invocation.

### Exercise 5 — Diagnose a Failure

An application compiles cleanly with `--release 16`, but running on Java 16 throws `UnsupportedClassVersionError` when loading a third-party library. Identify the cause and list the steps to check the artifact, dependency tree, and library compatibility matrix.

## Official Documentation

- [The `javac` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — details on `--release`, Java SE/JDK APIs, mutually exclusive flags, and supported releases.
- [JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247) — design and goals of `--release`.
- [Oracle JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html) — recommendation to use `--release` instead of `-source`/`-target` when compiling on modern JDKs.
- [Preview Language and VM Features — Java SE 25](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html) — rules tying `--enable-preview` to the specific JDK release that defines a preview feature.
- [Java SE 16 API Specification](https://docs.oracle.com/en/java/javase/16/docs/api/index.html) — Java 16 API reference.
- [Java SE 16 — Stream API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html) — `Since` and contracts for `toList()` and `mapMulti()`.
- [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394) and [JEP 395 — Records](https://openjdk.org/jeps/395) — finalized Java 16 language features.
- [JEP 397 — Sealed Classes (Second Preview)](https://openjdk.org/jeps/397) and [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409) — distinguish Java 16 preview from Java 17 finalization.

**Rule of thumb:** Use a currently supported JDK compiler and set `--release 16` when validating code against a Java 16 baseline. This option locks language rules, supported platform APIs, and target bytecode; afterward, still verify dependencies, modules, runtime behavior, OS, and actual application behavior before releasing.
