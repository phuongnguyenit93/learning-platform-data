# Distinguishing Source, Binary, and Behavioral Compatibility When Upgrading the JDK

> **Chapter:** Java 16 Overview  
> **Scope:** Understand the three essential compatibility layers when upgrading a JDK or updating libraries: source compatibility, binary compatibility, and behavioral compatibility. Examples use finalized Java 16 features and platform changes that remain relevant on modern JDKs.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish source code still compiling, bytecode still linking, and an application preserving expected behavior.
2. Identify which API changes can break source compatibility, binary compatibility, or both.
3. Explain why compiling cleanly on a newer JDK does not prove runtime compatibility.
4. Recognize JDK upgrade risks such as strong encapsulation of internal APIs, default charset changes, and dependency mismatches.
5. Design a compatibility verification process using the compiler, `jdeps`, `javap`, and tests on the target runtime.

## 1. "Compatible" Has Multiple Meanings

When someone says an application is "compatible with a new JDK," clarify what continues to work:

- **Source compatibility:** existing source code can be recompiled by the new compiler under the chosen language/API configuration.
- **Binary compatibility:** previously compiled class files and libraries still link and run against the new API/runtime version without recompiling every caller.
- **Behavioral compatibility:** the program still produces the outputs, side effects, exceptions, and operational characteristics expected by users and dependent systems.

These three layers are related, not interchangeable. Source code might fail to recompile because a new overload makes a call ambiguous while previously compiled bytecode still links cleanly. Conversely, bytecode might link cleanly while program output changes because the default charset or timezone data was updated.

| Compatibility Layer | Core Question | Typical Check |
| --- | --- | --- |
| Source | Does it recompile? | Recompile all source code with the target compiler/JDK and appropriate release |
| Binary | Do existing class files link with the new API? | Inspect descriptors, dependencies, class files, and run tests with compiled artifacts |
| Behavioral | Does it still behave correctly in business and operations? | Unit, integration, regression, security, and performance tests on the target runtime |

**A green build is only partial evidence.** A JDK upgrade process must check all three layers.

## 2. Source Compatibility

Source compatibility concerns whether source code still compiles. When upgrading a compiler or changing language levels, certain changes can prevent old code from compiling even when the runtime library keeps the old method.

Common causes:

- New syntax or keywords alter how existing code is parsed.
- A new overload makes an existing call ambiguous or resolves to a different overload.
- Generic type or signature changes expose type-checking errors not previously flagged.
- A method adds a checked exception, forcing callers to catch or declare it.
- Source code relies on an API that has been removed or is no longer present in the target JDK.

### Example: A New Overload Makes Existing Source Code Ambiguous

Suppose version 1 of a library defines:

```java
public class MessageParser {
    public static void parse(String text) {
        System.out.println(text);
    }
}
```

An application calls:

```java
MessageParser.parse(null);
```

This compiles cleanly when only the `String` overload exists. Later, the library adds:

```java
public static void parse(java.nio.file.Path path) {
    System.out.println(path);
}
```

When the application is recompiled, `parse(null)` becomes ambiguous because `null` matches both `String` and `Path`. This is **source incompatibility**.

A previously compiled application still references the `parse(String)` descriptor; if the library retains that method, old bytecode can continue to link. The source fix is to specify the type explicitly:

```java
MessageParser.parse((String) null);
```

This example shows how a change can break source compatibility while preserving binary compatibility.

### Example: Adding a Checked Exception

If a method previously declared no checked exceptions and later adds `throws IOException`, recompiled callers may be forced to catch or declare `IOException`. The `throws` clause is not part of a JVM method descriptor, so such a change can affect source compatibility without necessarily changing the binary descriptor.

When designing library APIs, consider both recompiled callers and pre-compiled binary callers.

## 3. Binary Compatibility

Binary compatibility concerns whether already-compiled bytecode continues to resolve the right classes, methods, fields, and type relationships when running against a newer library or JDK version.

The JVM links references in bytecode by class name, member name, and descriptor. A method descriptor includes parameter types and return type; it does not include parameter names or `throws` clauses.

Changes that risk breaking binary compatibility:

- Removing or renaming a class, method, or field used by callers.
- Changing parameter types or return type, which alters the descriptor.
- Changing an instance method to `static` or vice versa.
- Narrowing access visibility of a member that callers access.
- Altering inheritance/interface hierarchies in ways that invalidate old references.
- Raising a dependency's bytecode version above what the deployment JVM can load.

### Example: Changing a Method Return Type

Initial library version:

```java
public class PriceService {
    public java.math.BigDecimal total() {
        return new java.math.BigDecimal("12.50");
    }
}
```

Compiled callers reference a descriptor equivalent to:

```text
PriceService.total:()Ljava/math/BigDecimal;
```

If the new library changes the method to:

```java
public class PriceService {
    public long total() {
        return 1250L;
    }
}
```

the descriptor has changed. Old callers still look for a method returning `BigDecimal`; when linking against the new library, the JVM can throw `NoSuchMethodError`. This is **binary incompatibility**, and source callers may also require updates on recompilation.

To preserve binary compatibility, keep the old method and introduce a new method with a distinct name, then migrate callers gradually on a clear versioning plan.

### Records Also Have a Binary Contract

Records became finalized in Java 16. A record's components generate its canonical constructor and accessors, and affect `equals()`, `hashCode()`, and `toString()`.

Initial version:

```java
public record Customer(String id, String name) {}
```

Compiled callers may invoke the constructor descriptor taking two `String`s. If a newer library version changes it to:

```java
public record Customer(String id, String name, String email) {}
```

the canonical constructor now takes three components. Pre-compiled callers look for the two-parameter constructor and can fail with `NoSuchMethodError`. At the same time, the record's value semantics change because `email` participates in equality and string representation.

Do not treat adding a record component as a harmless "additive data change." For public APIs, evaluate source, binary, and behavioral impacts before releasing.

### Dependency Bytecode Must Match the Runtime

Class files compiled for a newer Java version may be rejected by an older JVM. For example, major version 60 corresponds to Java 16, and major version 65 corresponds to Java 21. If your application targets Java 16 while a dependency was built with Java 21, a Java 16 runtime can fail with `UnsupportedClassVersionError`.

`javac --release 16` constrains the source module being compiled; it **does not downgrade third-party library bytecode**. Inspect your dependency tree and artifact bytecode levels.

## 4. Behavioral Compatibility

Behavioral compatibility asks whether the program still does what callers and users expect. API signatures may remain unchanged and bytecode may still link, yet outputs or side effects can differ.

Sources of behavioral change during JDK upgrades:

- Defaults for charset, locale, timezone, or Unicode data.
- TLS policies, cryptographic algorithms, and certificate validation.
- Reflection permissions, module encapsulation, and internal JDK APIs.
- Filesystem, networking, process, serialization, or ordering behavior.
- Updates to timezone data, locale rules, and platform defaults.
- GC/JIT behavior, cleanup timing, latency, and memory footprint.

A program that "throws no errors" yet outputs corrupted text encoding or changes validation behavior is still a behavioral compatibility failure.

### Example: Default Charset Change Across JDK Upgrades

Java 18 standardized Java SE's default charset to UTF-8 via JEP 400. Previously, the default charset could depend on the host environment. Code relying on the implicit default could read or write data differently after upgrading JDKs.

Environment-dependent code:

```java
import java.nio.file.Files;
import java.nio.file.Path;

String content = new String(Files.readAllBytes(Path.of("data.txt")));
```

If the application's file format specifies UTF-8, specify the charset explicitly:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String content = new String(
        Files.readAllBytes(Path.of("data.txt")),
        StandardCharsets.UTF_8
);
```

Specifying the charset decouples the data contract from machine configuration and JDK version. During JDK upgrades, check file, protocol, and data-exchange encodings; never rely on platform defaults when a format requires a specific charset.

### Example: `Stream.toList()` Returns an Unmodifiable List

Java 16 added `Stream.toList()`, which returns a list that cannot be modified via add, remove, or replace operations:

```java
import java.util.List;

List<String> names = List.of("An", "Binh", "Chi")
        .stream()
        .map(String::toUpperCase)
        .toList();

// names.add("DUNG"); // UnsupportedOperationException
```

If business logic needs a mutable list, make a mutable copy:

```java
import java.util.ArrayList;
import java.util.List;

List<String> editableNames = new ArrayList<>(names);
editableNames.add("DUNG");
```

This illustrates why you must understand an API's **behavioral contract**. Never assume every method returning `List` returns an `ArrayList` or a mutable collection.

## 5. Specific Risks During JDK Upgrades

### 5.1. Strong Encapsulation of Internal APIs

Java 16 changed the default to strongly encapsulate internal JDK elements (JEP 396); Java 17 tightened this further (JEP 403). Older libraries using reflection to access internal fields or methods may throw `InaccessibleObjectException` on newer JDKs.

Recommended remediation:

1. Upgrade libraries to versions supporting the target JDK.
2. Replace internal access with public, documented APIs.
3. Run `jdeps --jdk-internals` to detect static dependencies on internal APIs.
4. Only with a clear operational need, open specific packages with narrowly scoped module flags during migration; document and plan to eliminate that dependency.

Do not treat an application running with broad global access flags as proof of long-term compatibility. JDK internals can change between releases.

### 5.2. New, Deprecated, and Removed APIs

Newer JDKs add APIs and may deprecate or remove components across releases. Check Javadoc for your **target JDK**—including `Since`, `Deprecated`, and `forRemoval` tags—along with migration guides and release notes.

Do not scan only for removed class names. Changes in behavior, exception contracts, default algorithms, or access permissions can impact an application without changing a method signature.

### 5.3. Libraries, Frameworks, and Agents

Applications depend on more than Java SE: frameworks, drivers, monitoring agents, bytecode instrumentation, annotation processors, and native libraries.

A library might:

- Not yet support the new JDK even if your application source compiles.
- Rely on reflection or encapsulated internal APIs.
- Ship bytecode newer than your minimum runtime.
- Change behavior between library versions.
- Require an updated plugin or agent version to work with the new JVM.

Verify vendor compatibility matrices and upgrade dependencies in controlled steps. Avoid upgrading all dependencies at once without isolating failures.

## 6. Example Matrix: Which Compatibility Layer Does a Change Affect?

| Change | Source | Binary | Behavioral | Explanation |
| --- | --- | --- | --- | --- |
| Adding an overload making `parse(null)` ambiguous | May break | Usually preserved if old method stays | May change on caller recompile | Compiler resolves overloads differently |
| Changing return type of `total()` | Breaks on recompile | Breaks descriptor | May alter semantics | Old callers look up old descriptor |
| Adding a component to a public record | Breaks affected constructor/callers | May break constructor/accessors | Changes equality and data | Record components form part of public contract |
| Using default charset for file I/O, then upgrading JDK | Still compiles | Still links | Output may change | Default charset standardized to UTF-8 in Java 18 |
| Reflection into JDK internals | May still compile | May link | May fail at runtime | Strong encapsulation blocks deep reflective access |
| Dependency with bytecode newer than runtime | App source may compile | Incompatible at class load | App fails to start | JVM cannot load newer class file version |
| Calling `add()` on `Stream.toList()` result | Compiles | Links | Throws `UnsupportedOperationException` | Returned list is unmodifiable |

This matrix is a classification guide, not an exhaustive rulebook for every API change. Consult the JLS, Javadoc, and migration guides for the exact JDK and libraries you are upgrading.

## 7. Which Tools Should You Use to Verify?

### 7.1. Recompile Against the Baseline

If you need to preserve Java 16 runtime support, use a supported modern JDK compiler with `--release 16`:

```bash
javac --release 16 -d out src/example/*.java
```

`--release` validates language syntax/semantics, supported Java SE/JDK APIs, and target class files. It does not check third-party library APIs, downgrade dependencies, or emulate the Java 16 runtime.

### 7.2. Inspect Bytecode

```bash
javap -verbose -classpath out example.Customer
```

Look for `major version` to verify class file level. Java 16 corresponds to major version 60. When investigating dependencies, inspect the dependency artifacts' class files themselves, not only your application's classes.

### 7.3. Detect Internal API Dependencies

```bash
jdeps --jdk-internals application.jar
```

`jdeps` detects static references to internal JDK APIs. Its output does not cover all reflective access, dynamically loaded class names, service loading, or native behavior. Combine static analysis with integration tests.

### 7.4. Scan for Deprecated APIs

You can run `jdeprscan` on artifacts to detect static references to deprecated JDK APIs:

```bash
jdeprscan --release 16 application.jar
```

Specify the release matching the baseline under evaluation and run `jdeprscan --help` on your JDK to confirm supported options. Deprecated does not mean removed; consult API docs to assess impact and replacement paths.

### 7.5. Run Tests on Actual Runtimes

Define a test matrix covering your minimum runtime and intended deployment runtime. For example:

| Goal | Build | Test Runtime | Purpose |
| --- | --- | --- | --- |
| Maintain Java 16 baseline | Modern LTS JDK with `--release 16` | Java 16 runtime in an isolated test environment only if historical verification is truly needed | Verify app and actual dependencies run on older runtime |
| Modern deployment | Approved LTS JDK | Same LTS runtime line | Verify behavior in primary deployment environment |
| Prepare next JDK upgrade | New target JDK | Target JDK runtime | Catch source, binary, and behavioral changes before release |

If a Java 16 runtime is end-of-support under your organization's policy, do not deploy it to production just because code targets 16. Plan a runtime upgrade and validate compatibility against the new baseline.

## 8. A Controlled JDK Upgrade Process

1. **Lock targets:** define source JDK, target JDK, minimum supported runtime, and vendor.
2. **Review platform changes:** read release notes, migration guides, relevant JEPs, and API changes for the target JDK.
3. **Inventory dependencies:** list frameworks, drivers, agents, build plugins, and native libraries; check compatibility matrices.
4. **Verify source:** recompile all source code with the target compiler; resolve overloads, generics, checked exceptions, and removed APIs.
5. **Verify binary:** inspect class files, descriptors, dependency trees, and pre-compiled libraries.
6. **Verify runtime:** check reflection/internal APIs, modules, charsets, locales, timezones, TLS, and OS settings.
7. **Run tests:** execute unit, integration, regression, security, and performance tests on the target runtime.
8. **Roll out with observability:** release progressively across environments while monitoring logs, linkage errors, output data, latency, and memory usage.
9. **Finalize new baseline:** update toolchains, `--release`, CI, containers, and operations docs once all checks pass.

```mermaid
flowchart TD
    A["Choose target JDK and baseline"] --> B["Read migration guide / release notes"]
    B --> C["Check dependencies and tools"]
    C --> D["Recompile: source compatibility"]
    D --> E["Inspect class files / linkage: binary"]
    E --> F["Run regression and integration tests"]
    F --> G["Evaluate data, security, and performance"]
    G --> H{"Do all three layers pass?"}
    H -->|No| I["Triage failures and fix systematically"]
    I --> C
    H -->|Yes| J["Deploy in stages"]
```

## 9. Questions to Answer Before Release

| Question | Required Evidence |
| --- | --- |
| Does source code recompile on the target JDK? | Clean build with chosen compiler/toolchain and release |
| Do called APIs exist in the baseline? | `--release`, Javadoc, and dependency analysis |
| Can the runtime load compiled libraries? | Bytecode version, dependency tree, and integration tests |
| Is there any internal JDK API access? | `jdeps`, reflection audit, and runtime logs |
| Do data formats and encodings remain unchanged? | Regression tests with real data and explicit charsets |
| Do TLS, permissions, and authentication still behave properly? | Security/integration tests in deployment configuration |
| Has performance changed significantly? | Before/after benchmarks and metrics under representative load |
| Can we roll back? | Clear rollback plan for artifacts, configuration, and data |

## 10. Practice Exercises

### Exercise 1 — Classify Source vs. Binary Failures

A library adds overload `parse(Path)` while keeping `parse(String)`. An existing caller invokes `parse(null)`.

1. Why can recompiling the caller fail?
2. Why can previously compiled bytecode still link?
3. Fix the call so the compiler selects the intended overload.

### Exercise 2 — Analyze a Record Change

A library changes `record Customer(String id, String name)` to `record Customer(String id, String name, String email)`.

Identify the impact on the canonical constructor, accessors, `equals()`, previously compiled callers, and recompiled source callers.

### Exercise 3 — Spot a Behavioral Bug

An application uses `new String(Files.readAllBytes(path))` even though the data file format requires UTF-8. Explain why `StandardCharsets.UTF_8` should be passed explicitly and how to write a test that catches encoding regressions during JDK upgrades.

### Exercise 4 — Audit Dependencies

An application compiles with `--release 16`, yet one library contains class files with major version 65. Explain why compiling the application cleanly does not prove a Java 16 runtime can run the full application; list the steps to audit dependencies and runtimes.

### Exercise 5 — Plan a JDK Upgrade

Choose a real or sample Java project. Document its current JDK, target JDK, frameworks/dependencies, source/binary/behavioral checks, and required test suites. State the release decision criteria.

## Official Documentation

- [Java Language Specification — Chapter 13: Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se16/html/jls-13.html) — Java's binary compatibility rules.
- [Oracle JDK Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html) — preparing source code, dependencies, and environments for JDK upgrades.
- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396) — default strong encapsulation change in Java 16.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — further tightening of internal API encapsulation in Java 17.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400) — default charset change starting in Java 18.
- [Java SE 16 — Stream API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html) — contracts for `Stream.toList()` and `mapMulti()`.
- [The `jdeps` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html) — analyzing dependencies and internal API references.
- [The `jdeprscan` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html) — scanning for deprecated API references.

**Rule of thumb:** When upgrading a JDK, verify source compatibility, binary compatibility, and behavioral compatibility separately. Use the compiler/release flag to check source and platform APIs, inspect bytecode and dependencies to verify linkage, and run regression/integration/security/performance tests on the real runtime. Declare compatibility only when all three layers have solid evidence.
