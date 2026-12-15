# How to Read Specifications, Javadoc, and Release Notes for the Exact Java 24 Version

## Objectives and Scope

When investigating a Java API or behavior change, the first question is not "Does Java support this feature?" but **"How is this feature specified, provided, and supported on the exact version in use?"**. Code written against a newer JDK's Javadoc may fail to compile on JDK 24; conversely, a *preview* example from JDK 24 may have changed syntax or APIs in a later release.

This lesson explains how to look up **Java SE 24 / JDK 24**, released **March 18, 2025**, to evaluate capabilities such as Stream Gatherers, the Class-File API, virtual-thread improvements, AOT, and post-quantum cryptography. Java 24 is a release milestone for technical reference, **not a Java LTS release**. When choosing a JDK for a live system, separately check which versions are currently vendor-supported along with their security update policies; do not treat Java 24 documentation as the latest status of every feature at reading time.

After this lesson, you will be able to:

1. Select the right authoritative source for questions about **syntax**, **bytecode/JVM**, **API contracts**, **release changes**, or **bug fixes**.
2. Distinguish **final/standard**, **preview**, **incubator**, and **experimental** features specifically for JDK 24.
3. Read `@since`, method descriptions, exception conditions, deprecated/preview markers, and compatibility notes in version-matched documentation.
4. Turn lookup results into verifiable compilation, testing, and upgrade decisions.

## 1. Documentation Source Map: Each Source Answers a Distinct Question

| Source | What Can Be Concluded From It? | Limits to Remember |
| --- | --- | --- |
| **Java Language Specification (JLS) 24** | Grammar, type system, compilation rules, expressions, statements, variable scope, and Java 24 language semantics | Not a catalog of library methods or bug fixes in a JDK update release |
| **Java Virtual Machine Specification (JVMS) 24** | `.class` file format, bytecode, linking, class loading/initialization, and VM rules | Does not describe every tuning option of a specific HotSpot build |
| **Java SE 24 & JDK 24 API Specification (Javadoc)** | Modules, packages, classes, methods, signatures, parameters, exceptions, API contracts, and availability in JDK 24 | APIs in `jdk.*` modules may be JDK-specific; not every Java SE implementation provides them |
| **JDK 24 Tool Specifications** | Usage of `javac`, `java`, `javadoc`, `jdeps`, `jlink`, and flags corresponding to JDK 24 | Tool options in newer versions may differ; always cross-check the tool actually running |
| **JDK 24 Release Notes and Migration Guide** | Actual release changes: added/removed features, deprecations, behavior changes, known issues/limits, compatibility notes | Release notes for **24 GA** and **24.0.x** cover different scopes; one vendor's notice does not automatically apply to all distributions |
| **OpenJDK JEPs** | Motivation, goals, design, and status of a feature targeted at a release | JEPs explain design intent but do not replace final specification text or version-matched Javadoc |

**Official, versioned entry points:**

- [JDK 24 Documentation Home](https://docs.oracle.com/en/java/javase/24/) and [Java SE/JDK 24 Specifications Index](https://docs.oracle.com/en/java/javase/24/docs/specs/index.html).
- [JLS, Java SE 24 Edition](https://docs.oracle.com/javase/specs/jls/se24/html/index.html) and [JVMS, Java SE 24 Edition](https://docs.oracle.com/javase/specs/jvms/se24/html/index.html).
- [Java SE 24 & JDK 24 API Specification](https://docs.oracle.com/en/java/javase/24/docs/api/index.html).
- [JDK 24 Release Notes (initial release)](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [24.0.x update release notes list](https://www.oracle.com/java/technologies/javase/24u-relnotes.html), and [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html).
- [OpenJDK 24 Feature List](https://openjdk.org/projects/jdk/24/).

> **Lookup rule:** When asking "What does Java 24 specify?", prefer URLs containing `se24` or `/java/javase/24/`. Paths with `/java/javase/25/`, `/26/`, `/27/`, or `latest` are useful for **comparing evolution**, not as proof that a feature exists in Java 24.

## 2. Pin the Version Before Reading Documentation or Testing Code

Three concepts are often conflated:

- **Java SE 24**: the platform version and standard specification (JSR 399).
- **JDK 24**: the concrete toolkit and implementation of Java SE 24, including compiler, runtime, and JDK-specific APIs.
- **JDK 24.0.x update releases**: still conform to Java SE 24, while delivering bug fixes, security updates, time-zone data, and implementation adjustments. For example, Oracle JDK **24.0.2** was released on **July 15, 2025**; notes for this update do not imply all changes were present in 24 GA.

Verify tools in your active terminal:

```bash
java --version
javac --version
```

Especially on machines with multiple JDKs, `java` and `javac` can point to two different installations. Check IDE settings, `JAVA_HOME`, executable paths, and the CI JDK before concluding an error stems from source code.

For code **not using preview features**, when compiling with JDK 24, you can run:

```bash
javac --release 24 Example.java
```

`--release 24` instructs the compiler to check syntax, class-file target, and documented APIs of Java 24. It differs from simply setting `--source 24`/`--target 24`: those two options alone do not guarantee code only references APIs present in Java 24 when compiled with a newer JDK. A newer `javac` only supports the `--release` values listed by its own `javac --help`; *preview features from an older release* cannot be preserved simply by passing `--release 24` on a newer JDK.

For code **using Java 24 preview features**, you must use **JDK 24** and enable preview at both compilation and execution:

```bash
javac --enable-preview --release 24 Example.java
java --enable-preview Example
```

This flag is strictly an evaluation mechanism for that exact release, not something that makes a preview API stable. The [JDK 24 Preview Features guide](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) emphasizes that preview code from one release may not compile or run unchanged on another.

## 3. Reading JLS, JVMS, and Javadoc in a Logical Order

### 3.1. For Language Questions: Open JLS 24

For instance, to check whether **`import module` declarations** are valid on Java 24, inspect the *Preview Features* section and `import` declaration rules in JLS 24. If an article about Java 25 compiles an example without preview flags, that **does not prove** Java 24 behaves the same: `import module` was *second preview* in Java 24 (JEP 494) before becoming permanent in Java 25 (JEP 511).

Similarly, for `instanceof`/`switch` with primitive types, read JLS 24 rules alongside JEP 488 (*Second Preview*), rather than mistakenly applying rules or status from a later release.

### 3.2. For Class-File and JVM Questions: Open JVMS 24

For example, class files emitted by `javac --release 24` carry **major version 68**. That belongs to the class-file format defined in JVMS 24, rather than being inferred from the `ClassFile` API. Practical inspection command:

```bash
javap -verbose Example.class
```

Look for the `major version: 68` line. If running that class file on an older JVM throws `UnsupportedClassVersionError`, compare the class-file version against the target JVM version; changing `JAVA_HOME` in one shell does not automatically change the runtime of a deployed server.

### 3.3. For Library Contract Questions: Open Javadoc 24

Lookup path on the [Java 24 API Specification](https://docs.oracle.com/en/java/javase/24/docs/api/index.html):

1. Locate **module → package → class/interface → method**. Verify the fully qualified name to avoid confusing identically named types or modules absent in the target runtime.
2. Read the **signature**, type parameters, `Parameters`, `Returns`, and especially `Throws`; reading the method name alone is not enough to understand its contract.
3. Read `Since`, `Deprecated`, `API Note`, `Implementation Requirements`, or `Implementation Note` when present. `Since: 24` indicates the element appeared in version 24; it does **not** mean the entire enclosing class is new, nor does it prove the element is preview.
4. Check status in the [New API](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html), [Preview API](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html), [Deprecated API](https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html), and [Restricted Methods](https://docs.oracle.com/en/java/javase/24/docs/api/restricted-list.html) index pages.
5. If the element belongs to a `jdk.*` module, confirm the target runtime includes that module; JDK-specific APIs are not automatically standard Java SE APIs. If an incubator/preview banner appears, record that constraint in your technical decision.

Do not confuse **API contracts** with implementation details. `API Note` typically explains usage guidance; `Implementation Requirements` specifies requirements on implementations; `Implementation Note` typically explains how a particular implementation behaves. Reading source code or one OpenJDK build does not substitute for the public contract stated in Javadoc.

**Examples of verifying Java 24 APIs:**

- [`java.util.stream.Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) has `Since: 24`. `windowFixed(int)` states that the final window may contain fewer elements than the requested size and that `windowSize < 1` throws `IllegalArgumentException`.
- [`java.lang.classfile.ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) also carries `Since: 24`, offering parsing, generation, and transformation of class files. This is the **standardized Class-File API**, distinct from the **`.class` format** itself specified in the JVMS.
- [`java.lang.ScopedValue`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) appears in Java 24 documentation but is marked **PREVIEW**. Appearing in Javadoc does not mean an API is stabilized for unconditional use.

## 4. Classifying Features of **JDK 24 Specifically**

| Capability | Status in JDK 24 | Source to Read First | Deployment Consequence |
| --- | --- | --- | --- |
| **Stream Gatherers** (JEP 485) | **Final/standard** | `Stream.gather`, `Gatherer`, `Gatherers` in Javadoc 24 | Use as a standard API without `--enable-preview`; verify stateful logic, ordering, and memory consumption |
| **Class-File API** (JEP 484) | **Final/standard** | `java.lang.classfile` Javadoc 24 | Process bytecode using an official API since Java 24; still verify input/output class-file versions |
| **Synchronize Virtual Threads without Pinning** (JEP 491) | **Official runtime change** | JDK 24 JEP and release notes | Waiting on `synchronized` locks no longer pins carrier threads as before; still load-test and check other blocking/pinning causes |
| **AOT Class Loading & Linking** (JEP 483) | **Official runtime capability** | JDK 24 JEP and VM/JDK docs | Review AOT cache creation/usage conditions and measure startup impact; not new Java syntax |
| **ML-KEM / ML-DSA** (JEPs 496/497) | **Official cryptographic algorithm additions** | Security Guide, related Javadoc, and release notes 24 | Provides foundations for post-quantum key encapsulation/signatures; still evaluate protocols, system compatibility, and providers |
| **KDF API** (JEP 478) | **Preview** | `javax.crypto.KDF` on Preview API list | Do not treat this Java 24 API as a stable contract when packaging products |
| **Scoped Values** (JEP 487) | **Fourth Preview** | `ScopedValue`, Preview API list | Java 24 examples may differ from Java 25+, so check the exact target version |
| **Structured Concurrency** (JEP 499) | **Fourth Preview** | `StructuredTaskScope`, Preview API list | Experimental API may change signatures/behavior across preview iterations |
| **Module Import Declarations** (JEP 494), **Flexible Constructor Bodies** (JEP 492), **Simple Source Files and Instance Main Methods** (JEP 495), **Primitive Types in Patterns / `instanceof` / `switch`** (JEP 488) | **Language previews** | JLS 24 and corresponding JEPs | Use `--enable-preview`; do not copy syntax verbatim from documentation of later versions |
| **Vector API** (JEP 489) | **Ninth Incubator** | `jdk.incubator.vector` module in Javadoc 24 | Requires adding the incubator module and accepting possible future API changes or removal |

**Do not conflate labels:**

- **Final/standard**: a feature/API that has completed standardization for that release; still verify whether its scope is Java SE or JDK-specific.
- **Preview**: provided for trial and feedback, requiring preview flags to use; no compatibility guarantees between preview rounds.
- **Incubator**: an incubating API/module such as `jdk.incubator.vector`; must not be treated as an official Java SE API.
- **Experimental**: an experimental implementation mechanism (such as GC/runtime options) that may require dedicated VM flags; enabling rules cannot be inferred from language preview rules.

**Comparing status with newer releases:** Java 25 finalized *Scoped Values* (JEP 506), *KDF API* (JEP 510), *Module Import Declarations* (JEP 511), *Compact Source Files and Instance Main Methods* (JEP 512), and *Flexible Constructor Bodies* (JEP 513). Those changes occurred **after Java 24**; do not project Java 25's final status retroactively onto Java 24. When planning an upgrade to a newer version, open the Javadoc/JLS and JEPs of **the target version** to verify current signatures, syntax, and constraints.

## 5. Reading Release Notes as Upgrade-Impact Documentation

Javadoc answers "how must this method behave?". Release notes add "**what changes when running this JDK?**". Specifically for JDK 24, read in order:

1. **JDK 24 GA Release Notes** to check *Major New Functionality*, *New Features*, *Removed Features and Options*, *Deprecated Features and Options*, *Known Issues*, and *Other Notes*.
2. **JDK 24 Migration Guide** when moving from earlier releases: inspect impacts on the runtime environment, dependencies, toolchain, GC, JNI, and internal-API warnings.
3. **Release notes for the exact patch release deployed**, e.g., `24.0.2` if the real runtime is `24.0.2`, to catch security changes, time-zone updates, and bug fixes; also note the JDK vendor/build.
4. **The original JEP** when design goals or feature boundaries are needed; verify actual conclusions against the final API specification and release notes.

Evaluate changes across the three compatibility dimensions used in JDK migration guides:

| Compatibility Dimension | Verification Question | Example Verification Methods |
| --- | --- | --- |
| **Source** | Does existing code still compile? | Build on JDK 24; check syntax errors, removed APIs, or deprecation/preview warnings |
| **Binary** | Do compiled `.class`/JAR files still link? | Run tests on the target runtime; watch for `NoSuchMethodError`, `UnsupportedClassVersionError`, module or dependency changes |
| **Behavioral** | Does running code change outputs, performance, security, or resource usage? | Regression/integration tests, controlled benchmarks, checking startup time, concurrency, GC, time zones, security algorithms |

Examples of reading within the right scope:

- **JEP 491:** Release notes state that `synchronized` interacts better with virtual threads on JDK 24. This is a runtime behavioral change to verify under load; there is no new API users must import to benefit.
- **JEP 483:** AOT requires an appropriate workflow and JVM configuration. Merely seeing "Ahead-of-Time" in a feature list is not enough to conclude an application has AOT enabled or starts faster.
- **JEPs 496/497:** "Post-quantum algorithms added" does not mean TLS/PKI applications or related protocols automatically switch to ML-KEM/ML-DSA. Verify the provider, requested algorithms, and two-way interoperability.
- **JEP 486:** The Security Manager is permanently disabled in JDK 24. If a legacy system still relies on the Security Manager, seek an architectural security replacement instead of applying instructions from earlier JDKs to enable it.

## 6. Two Examples of Working from Java 24 Documentation

### Example A — Finding a Standard API and Running Stream Gatherers

**Question:** Can a stream be split into 2-element groups in Java 24 without third-party libraries and without enabling preview?

**Verification:** Open Java 24 Javadoc for `Gatherers.windowFixed(int)`; confirm `Since: 24`, the final-window description, and that it is not marked as a Preview API. Then test:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GathererDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(windows);
    }
}
```

Compile and run with JDK 24:

```bash
javac --release 24 GathererDemo.java
java GathererDemo
```

Expected output:

```text
[[1, 2], [3, 4], [5]]
```

If you get `cannot find symbol: Gatherers`, check **the compiler JDK** and the actual `--release` value before trying to swap APIs. `Gatherers` is a standard API **from 24 onward**, so it does not exist when targeting versions below 24.

### Example B — Preview Features Require the Matching Version

**Question:** Why does an `import module java.base` example compile in a Java 25 environment yet fail in a Java 24 project?

JEP 494 placed module import declarations into **second preview** in Java 24. This example demonstrates that experimental **Java 24** feature:

```java
import module java.base;

class ModuleImportDemo {
    public static void main(String[] args) {
        List<String> labels = List.of("Java", "24");
        System.out.println(labels);
    }
}
```

Compile and run **on JDK 24**:

```bash
javac --enable-preview --release 24 ModuleImportDemo.java
java --enable-preview ModuleImportDemo
```

In Java 25, this feature became final (JEP 511), which does not alter JDK 24's requirements. Conversely, for previews whose APIs continued evolving across releases, such as Structured Concurrency, do **not** assume JDK 24 code remains compatible on newer JDKs.

## 7. Workflow for Looking Up and Recording Evidence for a Technical Decision

Suppose a team considers adopting the Class-File API in a `.class` analysis tool. A short "decision record" might look like:

| Question | Information to Record |
| --- | --- |
| Which version does it run on? | E.g., `javac 24`, runtime `24.0.2+...`, actual vendor and OS |
| When was the feature released? | `ClassFile`: `Since: 24` in Java 24 Javadoc; reference JEP 484 |
| Is it stable on this target? | Class-File API is a final API in JDK 24; distinguish from preview APIs |
| What technical contract must be respected? | Links to specific classes/methods, exceptions, inputs/outputs, bytecode read/write limits |
| What are the operational/upgrade risks? | Class-file major version; class files from newer JDKs may have versions/structures unsupported by older runtimes; test on real data |
| What is the verification evidence? | Build commands, bytecode parsing/transformation test suite, source and target JDK versions, CI results |

Reusable checklist:

- [ ] Verify `java --version`, `javac --version`, IDE/CI JDK versions, and **deployment runtime**.
- [ ] Use **`se24`/`/24/`** documentation URLs to confirm syntax, APIs, and feature status in Java 24.
- [ ] Distinguish Java SE APIs, JDK-specific APIs, preview, incubator, and experimental features; check required modules/flags.
- [ ] Read `Since`, `Throws`, deprecations, Preview API lists, and release notes for the exact JDK patch level.
- [ ] Run source/binary/behavioral testing on real workloads and dependent libraries.
- [ ] When moving to a newer JDK, open **the target version's specifications and Javadoc** to verify current status rather than carrying over assumptions from Java 24.

## Official References

1. [Java SE 24: JLS, JVMS, and JDK specifications](https://docs.oracle.com/en/java/javase/24/docs/specs/index.html).
2. [Java SE 24 & JDK 24 API Specification](https://docs.oracle.com/en/java/javase/24/docs/api/index.html), along with [Javadoc Help](https://docs.oracle.com/en/java/javase/24/docs/api/help-doc.html) and [New API List](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html).
3. [Java SE 24 Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) and [Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html).
4. [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [JDK 24.0.x Release Notes](https://www.oracle.com/java/technologies/javase/24u-relnotes.html), and [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html).
5. [OpenJDK 24 Features](https://openjdk.org/projects/jdk/24/) and JEPs: [483 (AOT)](https://openjdk.org/jeps/483), [484 (Class-File API)](https://openjdk.org/jeps/484), [485 (Stream Gatherers)](https://openjdk.org/jeps/485), [491 (Virtual Threads)](https://openjdk.org/jeps/491), [496 (ML-KEM)](https://openjdk.org/jeps/496), [497 (ML-DSA)](https://openjdk.org/jeps/497).
6. [Java SE 25 Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) to **cross-reference** features that were preview in Java 24 and later became final; do not use it as a replacement for Java 24 documentation.
