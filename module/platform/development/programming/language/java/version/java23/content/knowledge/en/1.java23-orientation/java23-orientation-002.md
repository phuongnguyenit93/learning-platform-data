# Change Categories: Language, Libraries, JVM, and Tooling

> **Chapter: Java 23 Orientation.** Java 23 was released on **September 17, 2024** as a **non-LTS** release containing language and library experiments, HotSpot improvements, Javadoc Markdown, and build policy changes. This lesson organizes the changes into **language, libraries, JVM/runtime, and tooling**, clearly distinguishing **standard**, **preview**, **incubator**, **experimental**, and **deprecated for removal** statuses. As of **November 29, 2026**, many Java 23 ideas have become finalized features in **Java 24/25**, while **Structured Concurrency**, **primitive patterns**, and the **Vector API** are still evolving in **JDK 27**. Therefore, do not copy 2024 preview syntax or JVM flags into production without verifying against the target release.

## 1. Orientation: Why Group Changes into Four Categories?

A Java application can be affected even without changing a single line of source code. Conversely, a feature highlighted in release notes is not guaranteed to be a **stable production API**.

| Category | Representative changes in Java 23 | Affected areas | What to verify today |
| --- | --- | --- | --- |
| **Language** | Primitive patterns, module imports, flexible constructor bodies, implicit classes / instance main — **4 preview JEPs** | Java syntax, parser, compiler, IDE | Which features became **final in 25**, and which remain **preview in 27** |
| **Libraries** | Class-File API, Stream Gatherers, Structured Concurrency, Scoped Values — **4 preview JEPs**; Vector API — **1 incubator** | JDK libraries, module graph, frameworks, business logic | Class-File/Gatherers final in **24**, ScopedValue final in **25**, Structured/Vector still under experimentation |
| **JVM / runtime** | **JEP 474**: Generational ZGC becomes the default mode when ZGC is chosen; **JEP 471**: advance notice of removing certain `Unsafe` memory-access methods | GC, performance, internal dependencies, native memory | JDK 24 keeps only Generational ZGC; replace Unsafe with VarHandle/FFM |
| **Tooling** | **JEP 467**: Markdown in Javadoc; change to `javac` default annotation processing | API docs, code generation, CI/build pipelines | Javadoc Markdown is stable; declare processors explicitly |

**Do not confuse "introduced in Java 23" with "became a standard Java SE API in Java 23".** Most language and library JEPs that year were still **preview/incubator**. Conversely, **Markdown Documentation Comments (JEP 467)** became a normal, ready-to-use tool directly in JDK 23.

### A Decision Flowchart

```mermaid
flowchart TD
    A["Found a feature in Java 23"] --> B{"Which category?"}
    B -->|Language / Libraries| C{"Standard, preview, or incubator?"}
    B -->|JVM / Runtime| D["Measure behavior on target JDK and active flags"]
    B -->|Tooling| E["Check javac, javadoc, build plugins, and CI"]
    C -->|Standard| F["Use on supported JDK and test"]
    C -->|Preview| G["Check JDK 25/27 status, recompile"]
    C -->|Incubator| H["Separate module, compatibility, and benchmarks"]
    D --> I["Do not retain legacy flags/guidance"]
    E --> I
    F --> J["Choose a maintained runtime"]
    G --> J
    H --> J
    I --> J
```

## 2. Language Category: Four Java 23 Previews

Java 23 **did not finalize any of these four language changes**. They served as public previews to refine syntax rules and semantics.

| Java 23 | JEP / status **at 23** | Purpose | Verified status **as of JDK 27** |
| --- | --- | --- | --- |
| **Primitive Types in Patterns, `instanceof`, and `switch`** | **JEP 455 — First Preview** | Extend pattern matching, `instanceof`, and `switch` to primitive types with safe conversion rules | **JEP 532 — Fifth Preview in JDK 27**; not yet final |
| **Module Import Declarations** | **JEP 476 — First Preview** | Use `import module ...;` to import packages exported by a module | **JEP 511 — Final in JDK 25** |
| **Flexible Constructor Bodies** | **JEP 482 — Second Preview** | Allow certain statements and validation checks before `super(...)` or `this(...)` | **JEP 513 — Final in JDK 25** |
| **Implicitly Declared Classes and Instance Main Methods** | **JEP 477 — Third Preview** | Reduce boilerplate when starting small Java programs | Evolved into **Compact Source Files and Instance Main Methods — JEP 512, Final in JDK 25**; name and some API details changed |

### 2.1. Primitive Patterns: Valuable Concept, Release-Locked Syntax

The goal of **JEP 455** is to expand how pattern matching handles primitive types, incorporating conversion-exactness checks. For example, one idea is matching a `long` value only if it converts to `int` without loss of information. This is not an invitation to replace every `if` statement or ordinary cast with preview primitive patterns.

As of JDK 27, primitive patterns are still **preview (JEP 532, fifth round)**. For applications requiring stability, keep using **comparison expressions, range checks, and controlled casts** in current Java SE; if experimenting with previews, consult the **JLS/JEP of the target release** and compile/test separately.

### 2.2. Module Imports: From Java 23 Experiment to Final Java 25 Language Feature

In Java 23, `import module java.base;` required preview flags. Since **Java 25 finalized it** under JEP 511, the practical path today is **reading Java 25+ documentation**, rather than copying Java 23 `--enable-preview` examples as production guidance.

A module import is **not** a replacement for a JPMS `requires` dependency declaration in `module-info.java`. It is **syntax to import type names from packages exported by a module**, whereas resolution and the module graph are a separate concern.

### 2.3. Flexible Constructor Bodies: Final in Java 25

The initial idea behind JEP 482 lets you validate inputs or prepare values before calling a super constructor. However, restrictions on accessing an **uninitialized object** remain crucial: you cannot arbitrarily call instance methods or read `this` as if constructor chaining had already completed.

In **JDK 25, JEP 513 became final**. When upgrading applications, update source code based on final semantics; do not use Java 23 preview syntax to infer every valid case in newer versions.

### 2.4. Low-Boilerplate Programs: The Name Changed

JEP 477 in Java 23 used the term **Implicitly Declared Classes and Instance Main Methods**. When finalized in Java 25, the feature was named **Compact Source Files and Instance Main Methods (JEP 512)**.

One version-specific point: **the `IO` class and implicit imports changed** during the transition from preview to final. Consequently, tutorials or blogs using `java.io.IO` or implicit `println` calls from earlier previews **should not be copied verbatim into Java 25+**. For modern introductory Java lessons, use the **final JEP 512** syntax and guidance.

### 2.5. Examples Not to Use for New Production Code

- Do not add `--enable-preview` across every project just to try out a few expressions.
- Do not ship **JDK 23 preview class files (minor version 65535)** into applications running on JDK 24/25/27.
- Do not assume a language JEP is final simply because it went through 3–5 preview rounds.
- Do not rely on implicit `IO` semantics from preview-era articles when Java 25 final is available.

## 3. Library Category: Preview, Incubator, and Paths to Finalization

| Java 23 | JEP / status at 23 | Technical value | Post-Java 23 status |
| --- | --- | --- | --- |
| **Class-File API** | **JEP 466 — Second Preview** | API to read/generate/transform class files, avoiding JDK-internal implementation dependencies | **JEP 484 — Final in JDK 24**, namespace `java.lang.classfile` |
| **Stream Gatherers** | **JEP 473 — Second Preview** | Custom intermediate operations in Stream pipelines | **JEP 485 — Final in JDK 24**, `Stream.gather(...)` and `Gatherers` |
| **Scoped Values** | **JEP 481 — Third Preview** | Propagate immutable data across a dynamic scope, useful with virtual threads | **JEP 506 — Final in JDK 25**, using the updated API |
| **Structured Concurrency** | **JEP 480 — Third Preview** | Manage lifecycle/cancellation of related tasks as a single unit | **JEP 533 — Seventh Preview in JDK 27**, still not final |
| **Vector API** | **JEP 469 — Eighth Incubator** | High-level SIMD/vector operations in `jdk.incubator.vector` | **JEP 537 — Twelfth Incubator in JDK 27**, not yet Java SE standard |

### 3.1. Class-File API: Reducing Internal Dependencies Requires a Suitable JDK

JDK 23 let developers test the Class-File API in preview; **JDK 24 finalized it**. This is the current choice for building bytecode analyzers, generators, or transformations matching the Java class-file format.

Do not treat Java 23 Class-File preview examples as if **all method signatures remained identical**. Use the **`java.lang.classfile` Javadoc of your target JDK**, and check class-file versions, verification, module boundaries, and Java agents.

If a library must run on minimum JDK 21, it cannot invoke JDK 24+ APIs along always-executed code paths. Either raise the minimum runtime or separate tested module/classpath variants.

### 3.2. Stream Gatherers: Lessons from Preview to Final

In Java 23, JEP 473 enabled testing custom gatherers; **JEP 485 finalized them in Java 24**. Use the final version when you need chunking, windowing, stateful intermediate operations, or composition in Stream pipelines.

Example **running on JDK 24+ only**:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(windows);
        // [[1, 2], [3, 4], [5]]
    }
}
```

```sh
# JDK 24+; --enable-preview is NOT needed for final Gatherers.
javac --release 24 WindowDemo.java
java WindowDemo
```

On JDK 25/27, compile with the appropriate target. If a product must still run on JDK 21, stick to standard Stream operations from 21 or isolate new features in a separate component rather than mixing class files.

### 3.3. Scoped Values and Structured Concurrency Do Not Share the Same Status

- **ScopedValue** was only in preview in JDK 23; after JEP 506 in **JDK 25 it is final**. For new code, use the final API, paying attention to binding lifetimes and avoiding confusion with mutable thread-local state.
- **StructuredTaskScope / Structured Concurrency** remains **preview in JDK 27**; APIs from earlier previews can change drastically. Do not use JDK 23 `ShutdownOnFailure`-style subclasses as durable templates for JDK 27. When evaluating it, consult **JEP 533 and JDK 27 Javadoc**, isolating experimental code from stable API contracts.

Both ideas relate to managing context and tasks with virtual threads, yet their **stability and finalization timelines differ**.

### 3.4. Vector API: Incubator Is Not Preview

The Vector API in JDK 23 was in its **Eighth Incubator**, located in module **`jdk.incubator.vector`**. Example commands using the module on a supporting JDK:

```sh
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
```

You do not attach `--enable-preview` solely for the Vector API; it is an **incubating module**, not a preview language feature. However, **the API can change between releases**, and there is no guarantee SIMD is always faster than a scalar loop. Benchmark against CPU features, JIT compilation, array sizes, allocations, and fallback paths.

As of **JDK 27 (JEP 537, twelfth incubator)**, the Vector API is still not final. Do not lock long-term system architecture to an incubator version without a fallback plan.

## 4. JVM and Runtime Category: ZGC, Performance, and Unsafe APIs

### 4.1. JEP 474 — Generational ZGC Becomes the Default Mode **of ZGC**

Before Java 23, ZGC had two operating modes: **non-generational** and **generational**. **JEP 474** made **generational the default choice when an application explicitly selects ZGC**, while deprecating non-generational mode.

**Never say "Java 23 changed the JVM's global default GC to ZGC".** In typical HotSpot environments, G1 remains the default collector; **JEP 474 only changes the mode inside ZGC**. Selecting the collector and selecting its mode are two independent decisions.

```mermaid
flowchart TD
    A["JDK 23, no GC configured"] --> B["Default collector per JDK/ergonomics"]
    C["JDK 23, -XX:+UseZGC"] --> D["Generational ZGC default"]
    E["JDK 24+, -XX:+UseZGC"] --> F["Generational ZGC only (JEP 490)"]
    D --> G["Measure GC pauses, allocations, CPU, memory"]
    F --> G
```

**Next milestone:** **JEP 490 in Java 24 removed non-generational ZGC**, keeping only generational mode. Today, therefore, `-XX:-ZGenerational` should not appear in new deployment guides expecting to restore the old collector.

Observation example on a **current JDK with ZGC**:

```sh
# Staging example; heap size must be chosen based on real workload.
java -XX:+UseZGC -Xms512m -Xmx512m \
     -Xlog:gc*:file=zgc.log:time,uptime,level,tags \
     -jar app.jar
```

**When measuring performance**, hold hardware/CPU quotas, heap sizing, concurrency, input datasets, and test duration constant; compare **throughput, allocation rate, p95/p99 latency, footprint, and startup time**. Never conclude "ZGC is always better than G1" from one small GC pause metric. The right collector depends on workload and service goals.

### 4.2. JEP 471 — Deprecated for Removal Differs from Removed

**JEP 471** in Java 23 marked **a defined set of memory-access methods in `sun.misc.Unsafe`** with **`@Deprecated(forRemoval=true)`**. This means:

- `javac` can emit **`[removal]` warnings** when source directly calls those APIs.
- The API is **not deleted yet** merely because this annotation is present.
- It is a strong signal to **migrate to supported APIs**.

Starting in Java 24, **JEP 498** adds runtime warnings when these memory-access methods are invoked, controlled by `--sun-misc-unsafe-memory-access=allow|warn|debug|deny`. Per JDK 27 docs, this method group is still described as **deprecated for removal**; do not claim the entire `Unsafe` class has been deleted.

| Legacy need | Supported modern approach |
| --- | --- |
| Read/write fields or atomic updates by offset | **`VarHandle`**, with explicit memory-ordering modes |
| Working with native/off-heap memory | **`MemorySegment`, `Arena`** from the **FFM API (JEP 454, final in JDK 22)** |
| Finding hidden callers in dependency JARs | `jdeps --jdk-internals` combined with integration tests |
| Testing readiness without memory-access methods | `--sun-misc-unsafe-memory-access=deny` in test/staging, not directly on production |

Use `Unsafe` methods **only to explain legacy risks or write migration tests**, never as sample code for new projects.

### 4.3. Experimental Graal JIT: Do Not Reapply Java 23 Flags

Oracle **included Graal JIT as an experimental option** in **Oracle JDK 23**, which is not guaranteed across all OpenJDK distributions. Historical guides from that period might mention:

```text
-XX:+UnlockExperimentalVMOptions -XX:+UseGraalJIT
```

However, **Oracle JDK 25 removed this built-in experimental Graal JIT**. Therefore, **those flags belong strictly to release 23 context, not JDK 25/27 configurations**. If evaluating GraalVM compilers today, check the **specific GraalVM distribution's product and documentation**, rather than assuming availability across every Oracle JDK or OpenJDK build.

**Do not confuse Graal JIT with GraalVM Native Image:** one optimizes bytecode running inside the JVM, whereas the other produces native executables using a different toolchain and packaging model.

## 5. Tooling Category: JEP 467 — Markdown Documentation Comments

**JEP 467** is the most durable change from the **Java 23 tooling** perspective. Since **JDK 23**, the **`javadoc`** standard doclet supports **documentation comments starting with `///`**, written in Markdown/CommonMark with Java element linking extensions.

**This is not a preview.** It works on JDK 23+ **without** `--enable-preview`. Traditional `/** ... */` comments remain supported, and both styles can coexist in the same source file.

### 5.1. Complete Markdown Javadoc Example

File **`src/com/example/PriceLabels.java`**:

```java
package com.example;

import java.util.List;

/// Utilities for processing display price labels.
///
/// - Input is a [List] of [String] values.
/// - Empty or whitespace-only values are skipped.
/// - Result is the count of valid labels.
///
/// Example:
///
/// ```java
/// int count = (int) PriceLabels.countValid(List.of(" A ", "", "B"));
/// // count == 2
/// ```
///
/// @since 23
public final class PriceLabels {
    private PriceLabels() { }

    /// Counts non-empty strings after trimming whitespace.
    ///
    /// @param labels the labels; **must not** contain `null`
    /// @return number of non-blank labels
    /// @throws NullPointerException if input or an element is `null`
    public static long countValid(List<String> labels) {
        return labels.stream()
                .filter(label -> !label.isBlank())
                .count();
    }
}
```

Compile and generate documentation using **JDK 23+**:

```sh
javac --release 23 -d out src/com/example/PriceLabels.java
javadoc -encoding UTF-8 -d apidocs -sourcepath src com.example
```

Then open the generated HTML docs in `apidocs`. Verify rendering of `[List]`/`[String]` links, lists, code blocks, `@param`/`@return` tags, and the example section. For large doc sets, enable appropriate doclint warnings and check CI documentation builds.

**Key point:** Markdown in Javadoc **does not alter how `javac` executes methods**. It is **documentation syntax** recognized by `javadoc`; the example program uses standard Java 11+ APIs and requires no preview.

### 5.2. Easily Mistaken Rules

- `///` lines of **the same comment must be adjacent**; for a blank line inside a documentation comment, write **`///` on that line itself** rather than inserting a physical blank line.
- You can use headings, lists, inline code, fenced code, Markdown links, and Javadoc tags.
- To link to Java elements, write **`[List]`**, **`[String#isBlank()]`**, or fully qualified names when imports are absent. This is a Javadoc feature, not arbitrary Markdown links.
- Tags such as **`@param`**, **`@return`**, **`@throws`**, and **`{@inheritDoc}`** continue to work inside `///` comments.
- Do not assume plain Markdown will magically generate valid method links if the Java reference does not exist.
- **Javadoc Markdown and GFM are not 100% identical**: syntax is based on CommonMark plus extensions like tables and links; special HTML still has cases where it is needed.
- Standalone Markdown files can reside in `doc-files`, but that does not make `javadoc` a general-purpose Markdown site generator supporting Pandoc-style YAML frontmatter.

### 5.3. How to Decide Whether to Convert Old Docs to Markdown

| Situation | Recommended action |
| --- | --- |
| Project minimum JDK 23+, doc pipeline uses `javadoc` 23+ | Write new docs using `///` Markdown |
| Source targets Java 17/21, while Javadoc toolchain is updated to 23+ | Assess docs vs. source pipeline separately; do not assume older compilers share the Markdown doclet |
| Existing `/** ... */` docs with many `{@link}`/HTML blocks work well | No need for mass conversion just to "follow a trend" |
| Docs need tables with captions, accessibility attributes, or custom HTML | Keep intentional HTML or combine Markdown + HTML |
| Pipeline uses DocLint, API doc checks, or custom doclets | Test HTML output and update custom doclets/parsers if needed |

**Safe strategy:** adopt `///` for new APIs first, build a golden docs snapshot, and check accessibility and links; migrate legacy docs only when there is clear maintenance benefit.

## 6. An Important `javac` Change That Is Not a Language JEP: Annotation Processing

**JDK-8321314** changed the **default annotation processing policy in `javac` starting in JDK 23**: the compiler **no longer automatically runs processors discovered on the classpath** without explicit configuration or annotation processing options.

This reduces the risk of **unintended processor code execution** during builds. However, if a project relies on generated code (MapStruct, Dagger, Lombok, mapping/serialization adapters, etc.), upgrading the JDK without updating compiler plugin configs can result in **missing generated sources**.

| Scenario | Before JDK 23 | From JDK 23 onward |
| --- | --- | --- |
| Processor JAR happens to be on classpath | Could be discovered and run implicitly | **Does not run automatically** without processor configuration |
| Build declares explicit processor path | Works as configured | **Recommended approach** for reproducibility |
| Processor not updated for newer compiler | Risk of build failures | Upgrade processor / compiler plugin |
| Plain Java code needing no processing | Minimal impact | No extra processor flags required |

**Illustrative** command; replace JAR paths with actual dependencies:

```sh
javac --release 23 \
  --processor-path libs/my-processor-and-deps.jar \
  -proc:full \
  -cp libs/app-api.jar \
  -d out \
  src/com/example/Model.java
```

**Do not treat `-proc:full` as advice to blindly run every unvetted processor.** In real projects, **explicitly specify processor artifacts/paths, pin versions, verify provenance, and inspect generated outputs**; Maven and Gradle provide dedicated processor path / `annotationProcessor` dependency configurations.

### 6.1. Signs a Build Is Hitting Annotation Processing Changes

- Source compiled on JDK 21, but upgrading to JDK 23+ produces `cannot find symbol` for generated classes.
- Code compiles in an IDE, yet generated implementation classes are missing on CI.
- The processor ran, but fails to parse new Java compiler constructs or dependency versions.
- A shaded/fat JAR stripped `META-INF/services/javax.annotation.processing.Processor`.

**How to verify:** run a clean build with explicit processor declarations, inspect the generated source directory, build logs, actual module/classpath, and dependency resolution. Do not try to patch around it by adding `--add-opens` or dumping all dependencies onto an arbitrary classpath.

## 7. Release Statuses: Which Flag Goes Where?

Classify features **on the release you will run**, not merely when the feature was first introduced.

| Status | Technical meaning | Suitable for long-term production? | Execution mechanism |
| --- | --- | --- | --- |
| **Final/standard** | Language/API incorporated into official spec or tooling | Yes, once runtime supports it and testing passes | `javac --release N`, no preview flag |
| **Preview (language/library)** | Experimental feature whose API/syntax may change or be withdrawn | Not as a default dependency for stable contracts | `javac --enable-preview --release N` and `java --enable-preview` on matching release |
| **Incubating module** | JDK module outside standard Java SE; subject to change | Only when explicitly accepting version risk management | `--add-modules jdk.incubator.vector`, update module/compile paths |
| **Experimental VM option** | JVM capability that may disappear; HotSpot/vendor-dependent | Should not be relied upon for SLAs or build portability | JDK/version-specific flags; verify continued existence |
| **Deprecated for removal** | API/mechanism still exists but is marked for deletion | Migrate away; do not keep adding dependencies | `-Xlint:removal`, read migration notes |
| **Removed/withdrawn** | API/port/preview no longer supported in that release | No | Update source/dependencies or replace approach |

### 7.1. Commonly Confused CLI Commands

A Java 23 program using a preview **specifically targeting release 23** can be compiled with:

```sh
# Only for testing in a JDK 23 environment.
javac --enable-preview --release 23 PreviewDemo.java
java --enable-preview PreviewDemo
```

This illustrates **status identification**; do not assume a `PreviewDemo.java` file exists or advise late-2026 products to run old previews.

On **JDK 25**, when using **finalized features** such as module imports or flexible constructor bodies:

```sh
# Run on JDK 25 with corresponding source code.
javac --release 25 ModuleImports25.java
java ModuleImports25
```

On **JDK 27**, if still evaluating a **preview** of release 27, you must use `--enable-preview --release 27` and **JDK 27 APIs**, rather than copying Java 23 preview bytecode.

For the **Vector API** on a JDK containing the module:

```sh
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
```

**Do not enable `--enable-preview` for incubators**, do not use `--add-modules` to "finalize" a preview API, and do not look for runtime flags to resurrect a removed feature.

### 7.2. Preview Class Files Are Version-Locked

Normal Java 23 class files have **major 67 / minor 0**. Java 23 class files marked as preview have **major 67 / minor 65535**. JVMs on JDK 24/25/27 **reject Java 23 preview class files**, even when `--enable-preview` is enabled on the newer runtime.

```sh
# Inspect compiled class metadata; substitute actual paths.
javap -verbose -classpath out com.example.MyClass
```

Look for `major version` and `minor version`. When a preview evolves or becomes final, **update source if the API changed and recompile for the target release**; never edit bytecode versions manually to bypass the loader.

## 8. Timeline 23 → 24 → 25 → 27: What to Use Today?

| Idea from Java 23 | **Java 23** | **Java 24** | **Java 25** | **Java 27 (Nov 2026)** |
| --- | --- | --- | --- | --- |
| Primitive type patterns | JEP 455 — preview 1 | JEP 488 — preview 2 | JEP 507 — preview 3 | **JEP 532 — preview 5** |
| Module import | JEP 476 — preview 1 | JEP 494 — preview 2 | **JEP 511 — final** | Remains final |
| Flexible constructor bodies | JEP 482 — preview 2 | JEP 492 — preview 3 | **JEP 513 — final** | Remains final |
| Implicit/compact source, instance main | JEP 477 — preview 3 | JEP 495 — preview 4 | **JEP 512 — final** | Remains final |
| Class-File API | JEP 466 — preview 2 | **JEP 484 — final** | Remains final | Remains final |
| Stream Gatherers | JEP 473 — preview 2 | **JEP 485 — final** | Remains final | Remains final |
| Scoped Values | JEP 481 — preview 3 | JEP 487 — preview 4 | **JEP 506 — final** | Remains final |
| Structured Concurrency | JEP 480 — preview 3 | JEP 499 — preview 4 | JEP 505 — preview 5 | **JEP 533 — preview 7** |
| Vector API | JEP 469 — incubator 8 | JEP 489 — incubator 9 | JEP 508 — incubator 10 | **JEP 537 — incubator 12** |
| ZGC generational | **Default mode when ZGC is chosen** | **Non-generational removed, JEP 490** | Generational-only | Generational-only |
| Markdown Javadoc | **JEP 467 — standard** | Standard | Standard | Standard |
| Memory access `Unsafe` | **JEP 471 — deprecated for removal** | **JEP 498 — runtime warning** | Continues warning / policy-controlled | Still discouraged |
| Oracle JDK experimental Graal JIT | **Present in Oracle JDK 23 (experimental)** | Only supported on releases containing it | **Removed from Oracle JDK 25** | Do not recommend JDK 23 flags |

**This table shows evolutionary history alongside current status**, not an endorsement of every technology listed. In particular, **Structured Concurrency, primitive patterns, and the Vector API are not final** in JDK 27.

**Note on version 26:** Java 26 also exists between Java 25 and Java 27, where preview/incubator JEPs continued evolving. The table omits column 26 for clarity, **which does not mean features jumped directly between 25 and 27**. When deploying on 26, consult release 26 Javadoc and JEPs.

### Final Java 25 Example: Module Import

File `ModuleImports25.java`:

```java
import module java.base;

public class ModuleImports25 {
    public static void main(String[] args) {
        List<String> values = List.of("java", "23", "25");
        System.out.println(values);
    }
}
```

```sh
# JDK 25+, import module is no longer a preview.
javac --release 25 ModuleImports25.java
java ModuleImports25
```

On **JDK 23**, this syntax was **JEP 476 preview**, so it could not compile under `javac --release 23` without preview flags. For systems required to run on Java 21, stick to regular package imports or upgrade the minimum runtime.

## 9. Choosing by Technical Need, Not by JEP Checklist

| Problem | Appropriate choice today | What to avoid |
| --- | --- | --- |
| Write readable API docs linking to Java elements | **Javadoc Markdown `///` on JDK 23+** | Unnecessary preview flags, immediately rewriting all old docs |
| Generate/read class files via a JDK API | **Final Class-File API on JDK 24+** | JDK-internal bytecode APIs or Java 23 preview |
| Custom Stream intermediate operations | **Final Gatherers on JDK 24+** | Using the JDK 23 preview API version |
| Share immutable request context in a task hierarchy | **Final ScopedValue on JDK 25+** | Treating 23 preview ScopedValue as final |
| Complex task lifecycle/cancellation | Use stable `ExecutorService`/`CompletableFuture`; evaluate preview Structured Concurrency separately | Pulling JDK 23 preview `StructuredTaskScope` into unmanaged production code |
| SIMD/vector workloads | Benchmark scalar vs. Vector API on the exact JDK; keep a fallback | Assuming vectorized code is always faster |
| Maintaining off-heap memory | **FFM `MemorySegment`/`Arena`, final since JDK 22** | Continuing `Unsafe.allocateMemory` in new code |
| Reducing GC pauses for large workloads | Evaluate **Generational ZGC** and G1 with metrics | Re-enabling removed non-generational ZGC |
| Triggering annotation code generation | Explicit processor paths, pinned versions, and tests | Letting random classpath JARs run processors implicitly |
| Optimizing startup/JIT | JFR, GC/JIT profiling, and AOT capabilities of your JDK | Using experimental Graal JIT flags removed from Oracle JDK 25 |

**Minimum runtime rule:** if an application must still support JDK 21 LTS, do not invoke APIs introduced in 24/25 on code paths required by runtime 21. Decide on the target JVM before accepting dependencies on final `ClassFile`, `Gatherer`, or `ScopedValue`.

## 10. A Meaningful Upgrade Process for Modern Java

Java 23 lessons are most helpful when **evaluating Java 21/22 projects or apps that experimented with JDK 23 before upgrading to a maintained JDK**.

### 10.1. Lock Down Three Distinct Variables: Build JDK, Class-File Target, Runtime JDK

| Concept | Example | Accurate conclusion |
| --- | --- | --- |
| **Compiler JDK** | `javac` 25 | Compiler recognizes newer APIs/syntax |
| **`--release` target** | `--release 21` | Restricts Java language/API/class-file target to Java 21 |
| **Runtime JDK** | `java` 21, 25, or 27 | The runtime JVM and libraries govern actual behavior |
| **Preview runtime version** | JDK 23 + preview class **67.65535** | Do not copy preview artifacts onto JDK 25 |
| **Modules/providers** | `jdk.incubator.vector` | Availability depends on the specific JDK and module graph |

For example, **on JDK 25**, a project needing no new APIs can preserve Java 21 compatibility:

```sh
javac --release 21 -d out src/com/example/PriceLabels.java

# PriceLabels is a utility without main: run the application's unit
# tests on Java 21 and Java 25 runtimes to confirm compatibility.
```

`PriceLabels` is a **utility class** without a `main` method. Test using your test runner or application entrypoint on each target JVM; never infer that **compiling successfully** with `--release 21` means external library binaries also run on JDK 21.

### 10.2. Inventory and Check the Right Risks

1. Record exact **JDK vendor, major/minor/patch**, OS/architecture, launch flags, and runtime image.
2. Separate source **using standard Java SE** from code relying on **preview/incubator/internal APIs**.
3. Inventory **Maven/Gradle dependencies, annotation processors, Java agents, and native libraries**.
4. Run `jdeps --jdk-internals` to find static references to JDK internals; remember **reflection/JNI are not fully analyzed**.
5. Check the **Javadoc build**, as JDK 23 changed handling of `///`.
6. Audit **memory access via Unsafe** and plan migration to VarHandle/FFM.
7. Review **ZGC flags** and GC results on the target JDK.
8. Establish a **CI matrix** covering compilation, unit tests, integration tests, runtime behavior, and performance.

Commands to inspect the current environment:

```sh
java --version
javac --version
javadoc --version

# Static scan for internal dependencies; substitute real project artifact.
jdeps --jdk-internals --recursive app.jar

# Check class-file major/minor of a built class.
javap -verbose -classpath out com.example.MyClass
```

**Never treat empty `jdeps` output as an absolute guarantee**, since dependencies may load classes via reflection or execute native paths only in rare business branches.

### 10.3. Experimenting on JDK 23 Without Accumulating Technical Debt

If you need to reproduce **JDK 23 preview behavior** to understand history:

- Use a dedicated workspace/lab, explicitly noting **JDK 23** and `--enable-preview`.
- Document the JEP/API signatures and programs with assertions verifying semantics.
- Never publish preview class `67.65535` as a long-term supported artifact.
- Afterward, **port source to JDK 25 final APIs** where finalized (module imports, constructor bodies, compact source, Scoped Values) or **JDK 24 final APIs** (Class-File, Gatherers).
- For **primitive patterns / Structured Concurrency / Vector API**, build experimental branches with tests and fallbacks; do not assume backward compatibility across preview/incubation cycles.

### 10.4. Production Strategy as of Late 2026

Java 23 has been **non-LTS** since 2024. For systems upgrading today, pick a JDK **still receiving vendor security patches** and compatible with your frameworks/dependencies; **JDK 25 LTS** offers a long-term support lifecycle. JDK 27 includes preview/incubator features useful for **early evaluation**, though being a newer release does not make them stable APIs.

**There is no requirement to deploy Java 23 or Java 24 to production to benefit from the Class-File API, Stream Gatherers, Scoped Values, or Javadoc Markdown.** Those finalized features are present in newer JDKs.

## 11. Three Common Situations When Reading Java 23 Release Notes

### Scenario A: A Project on JDK 21 Upgrades to JDK 25 and Loses Generated Mappers

**Symptom:** source has annotation processors on the classpath, yet mapper implementations are no longer generated after switching compilers.

**Likely cause:** **the `javac` policy change introduced in JDK 23** was overlooked on the 21 → 25 path; the processor framework/plugin may also be outdated.

**Resolution:** explicitly declare annotation processor dependencies and processor paths; verify generated sources and compiler logs, and pin versions. **Do not** give up on the newer JDK or blindly enable implicit execution of all processors.

### Scenario B: A Java 23 Article Shows `StructuredTaskScope`, Which Fails to Compile on JDK 27

**Symptom:** imports, type names, factories, constructors, or methods used in JDK 23 preview examples no longer match current docs.

**Cause:** **Structured Concurrency remains in preview after multiple API redesigns**; JDK 27 is at **JEP 533, seventh preview**.

**Resolution:** consult the target JDK's Javadoc/JEP; rewrite the code for the new preview API if still experimenting. For stable APIs where teams do not want preview churn, use `ExecutorService` or suitable final concurrency primitives.

### Scenario C: Legacy Startup Scripts Pass `-XX:-ZGenerational` and `-XX:+UseGraalJIT` on JDK 25

**Symptom:** startup fails due to unrecognized options, or performance differs from expectations.

**Cause:** flags meaningful in older JDKs **became invalid after non-generational ZGC was deleted in 24 and built-in experimental Graal JIT was removed from Oracle JDK 25**.

**Resolution:** read the **target vendor/JDK's release notes**, strip obsolete flags, pick a supported GC, and re-benchmark with JFR/GC logs. Do not try restoring a removed compiler option via `--enable-preview`.

## 12. Common Errors: Distinguishing Compile, Linkage, Behavior, and Tooling Issues

| Symptom | Problem category | Diagnostic direction |
| --- | --- | --- |
| `javac: preview features are disabled by default` | **Source/tooling** | Is preview matching the right JDK/release? If finalized, drop the flag and use the final API |
| `UnsupportedClassVersionError` | **Binary / class file** | Check major/minor, `javap -verbose`, runtime JDK; preview bytes cannot cross releases |
| `cannot find symbol` on generated classes | **Annotation processing / build** | Check processor path and plugin versions, not just source logic |
| `NoSuchMethodError` / `NoSuchFieldError` | **Binary linkage** | Inspect libraries, classpath conflicts, removed APIs |
| `Module ... not found` running Vector API | **Module configuration** | `--add-modules jdk.incubator.vector`, module availability in that JDK |
| `javadoc` fails to render `///` as expected | **Tooling version/format** | Verify Javadoc JDK 23+ and adjacent comments; inspect HTML output |
| Doc links `[List]` fail to resolve | **Doc reference / import** | Check imports/qualified references and doclint |
| ZGC selected, yet GC stats differ from older builds | **VM behavior** | JEP 474/490, GC logs, heap/CPU/latency |
| Compiler emits `[removal]` warning for Unsafe | **Deprecation** | JEP 471; code still runs but needs migration |
| Runtime warns on `sun.misc.Unsafe` | **JDK 24+ integrity warning** | JEP 498; run debug/deny tests and fix dependencies |
| Graal JIT option unrecognized on JDK 25 | **Removed experimental VM feature** | Do not carry Oracle JDK 23 flags to newer JDKs |
| Java 22 preview String Templates fail to compile on Java 23 | **Withdrawn proposal** | String Templates were withdrawn prior to JDK 23; use stable Java APIs |
| App runs, yet date/number formatting differs | **Behavioral compatibility** | Locale/CLDR/tzdata/JDK defaults; golden tests |
| Pure Java package runs, yet native DLL fails | **Native ABI/OS** | Separate JVM target from native binaries; test JNI/JNA |
| Benchmark numbers vary without regression tests | **Uncontrolled measurement** | Hold CPU/OS, heap, JDK flags, workload, and warm-up constant |

**Note on String Templates:** JEP 430/459 previewed in Java 21/22, **were withdrawn, and were not included in JDK 23**. This clearly illustrates why **a preview is not a promise of a future feature**. Never write current material advising learners to use `STR."..."` as a standard Java 23 API.

## 13. Recommended Test Matrix for a Project Moving from 21 Past 23 to Modern JDKs

| Test | Artifact/JDK | Evidence to retain |
| --- | --- | --- |
| **SRC-01** — Current code compiles | Target compiler with chosen `--release` | Compiler output, source/API compatibility |
| **SRC-02** — Preview check | Target JDK + source with/without preview | No preview bytes carried from old releases |
| **SRC-03** — Generated code | Explicit processor path, clean build | Generated classes present and tests pass |
| **DOC-01** — Markdown Javadoc | Javadoc 23+ | HTML output, links/anchors, doclint |
| **LIB-01** — Class-File/Gatherers | JDK 24+ | Non-preview compilation, regression tests |
| **LIB-02** — Final ScopedValue | JDK 25+ | Release-matching API, context/lifetime tests |
| **LIB-03** — Structured preview | JDK 27 if experimenting | Current JEP 533 API, explicit preview and tests |
| **LIB-04** — Vector module | JDK with module | Correctness vs. scalar fallback, JMH benchmarks |
| **VM-01** — Generational ZGC | Target JVM + `-XX:+UseZGC` | GC logs, memory, p99 latency |
| **VM-02** — Unsafe dependencies | Target runtime | `jdeps`, warnings, compat tests |
| **OPS-01** — Runtime JDK and dependencies | Actual Docker/image/installer | Vendor, patch, architecture, binary provenance |
| **OPS-02** — Safe rollout | Staging/canary/prod | Error rate, p95/p99, CPU, RSS, and rollback triggers |

**Key point:** a "green" CI run is meaningful only when executed **on the actual target JDK/runtime** covering critical business paths. Finalized features do not eliminate the need to test third-party dependencies and behavioral changes.

## 14. Common Misconceptions to Avoid

| Claim | Reality |
| --- | --- |
| "Every JEP in Java 23 is standardized." | **False:** most language/library JEPs were preview or incubator |
| "Javadoc Markdown requires `--enable-preview`." | **False:** **JEP 467 has been standard since Java 23** |
| "`///` syntax is a new preview Java language feature." | **False:** it is a tooling/documentation doc-comment syntax; it does not alter program logic |
| "Java 23 switched the JVM's global default collector to ZGC." | **False:** **JEP 474 changed the default mode when ZGC is selected** |
| "JDK 24 still supports non-generational ZGC." | **False:** JEP 490 removed the old mode |
| "`Unsafe` was completely deleted in Java 23." | **False:** its memory-access methods were marked **for removal**; JDK 24 added runtime warnings |
| "Passing `--enable-preview` enables the Vector API." | **False:** an incubator requires module `jdk.incubator.vector` |
| "Scoped Values and Structured Concurrency both became final in 25." | **False:** Scoped Values finalized in 25; Structured Concurrency remains preview through 27 |
| "Primitive patterns are definitely final in 27." | **False:** JEP 532 is still the **fifth preview** |
| "Class-File API and Gatherers require preview on JDK 25." | **False:** both became **final in 24** |
| "Java 23's `import module` is still preview in Java 27." | **False:** JEP 511 finalized it in Java 25 |
| "JDK 23's experimental Graal JIT flag works across all modern vendors." | **False:** it was vendor-specific and removed from Oracle JDK 25 |
| "String Templates is a Java 23 feature." | **False:** the earlier preview proposal was **withdrawn** and absent from JDK 23 |
| "A processor JAR on the classpath automatically runs in `javac` 23 as before." | **False:** starting in JDK 23, annotation processing requires explicit configuration |
| "Java 23 preview classes run fine on JDK 27 just by adding `--enable-preview`." | **False:** preview class files are tied to the exact release that built them |
| "A VM JEP speeds up every workload." | **False:** measure SLOs, GC/JIT behavior, and real dependencies on the target environment |

## 15. Review Questions and Answer Guides

**Q1 — How many categories of changes exist in Java 23, and which are ready for new projects?**

They can be grouped into **language, libraries, JVM/runtime, and tooling**. Javadoc Markdown is a stable choice from 23; Java 23 language/library preview proposals should be checked to see whether they are final on your current JDK.

**Q2 — Why didn't Java 23's JEP 467 require `--enable-preview`?**

Because it is an **officially released standard Javadoc doclet feature**. `///` is a documentation comment form recognized by Javadoc.

**Q3 — Did JEP 474 switch HotSpot's global default GC to ZGC?**

No. **It only defaulted generational mode when ZGC is explicitly chosen**. The JVM's default collector depends on the JDK/ergonomics; check the actual runtime.

**Q4 — Why might Java 23 Structured Concurrency preview code fail to compile on JDK 27?**

Because the API went through multiple preview cycles and changed; **JDK 27 is still preview per JEP 533**. Preview APIs carry no cross-release source/binary compatibility guarantee.

**Q5 — When upgrading a build from JDK 21 to 25 and generated classes disappear, what should you check?**

Check the **annotation processing default change from Java 23**, compiler plugins, processor paths, dependency versions, and generated source outputs before editing business logic.

**Q6 — Does Java 23 have String Templates?**

No. Preview JEP 430/459 from Java 21/22 was withdrawn prior to Java 23. Do not use that syntax as a current Java feature.

**Q7 — Does JEP 471 mean `sun.misc.Unsafe` is gone?**

No. JEP 471 is **deprecated for removal** for the memory-access method group; to migrate, use **VarHandle** or the **FFM API**, and watch runtime warnings on newer JDKs.

**Q8 — Should you choose JDK 23 or JDK 25 to use Stream Gatherers in production in late 2026?**

JDK 23 only had Gatherers in preview; **JDK 24+ is final**. Choose a **maintained JDK**, such as **25 LTS**, use the final API, and verify the product's minimum runtime.

## 16. Controlled Adoption Checklist

- [ ] Confirmed we are evaluating **Java 23 (Sep 17, 2024)**, not treating it as LTS.
- [ ] Categorized each change as **language, library, JVM, or tooling**.
- [ ] Distinguished **final, preview, incubator, experimental, deprecated, and removed**.
- [ ] If using Javadoc Markdown, selected **Javadoc 23+** and verified HTML output.
- [ ] Ensured `///` comments are adjacent, and checked links/Javadoc tags.
- [ ] Did not add `--enable-preview` when using `///` comments alone.
- [ ] If using the Class-File API, adopted the **final JDK 24+ version**.
- [ ] If using Stream Gatherers, adopted the **final JDK 24+ version**.
- [ ] If using Scoped Values, adopted the **final JDK 25+ API**.
- [ ] If using module imports, compact sources, or flexible constructor bodies, used **final JDK 25+**.
- [ ] Identified primitive patterns and Structured Concurrency as still **preview in 27**, with isolated branches and tests if evaluated.
- [ ] Identified the Vector API as still **incubator in 27**, with module config and scalar fallbacks.
- [ ] Avoided shipping **67.65535** preview class files from Java 23 onto 24/25/27 runtimes.
- [ ] Declared annotation processors explicitly, pinned versions/pipelines, and tested generated outputs.
- [ ] Understood JEP 474 as **ZGC's generational mode**, not a global JVM default GC.
- [ ] Removed non-generational ZGC flags following JEP 490's removal.
- [ ] Discontinued `sun.misc.Unsafe` memory-access methods in new code.
- [ ] Removed Oracle JDK 23 experimental Graal JIT flags on Oracle JDK 25+.
- [ ] Avoided teaching String Templates as a Java 23 feature.
- [ ] Verified **source, binary, runtime behavior, documentation, and performance** separately in CI.
- [ ] Used a JDK/vendor **still receiving security updates** in production, with patching/rollback plans rather than locking to Java 23.

**Conclusion:** Java 23 delivered a **lasting documentation tool (Javadoc Markdown)**, **preview/incubator language and library ideas**, progress on **Generational ZGC**, and important **build and `Unsafe` safety changes**. Its academic value today lies not in preserving 2024 flags or preview source code, but in **tracking JEPs from experimentation to finalization, separating compiler from runtime changes, testing dependency paths, and choosing a maintained JDK**.

## Official References

### Java 23 Release and Tooling

- [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — JEP list, release date, JDK-8321314, and String Templates withdrawal.
- [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/) — release scope and integrated JEPs.
- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) — standard Javadoc feature.
- [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html) — `///` syntax, links, tags, tables, and fenced code.
- [Oracle Java 23 — Javadoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — Markdown and traditional comment rules.
- [Oracle Java 23 — javac Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — compilation, preview, `-proc`, and annotation processing.
- [OpenJDK JDK-8321314](https://bugs.openjdk.org/browse/JDK-8321314) — annotation processing no longer runs automatically from the default classpath.

### Language and Library JEPs

- [JEP 455 — Primitive Types in Patterns, instanceof, and switch](https://openjdk.org/jeps/455) — Java 23 preview; [JEP 532](https://openjdk.org/jeps/532) — fifth preview in JDK 27.
- [JEP 476 — Module Import Declarations](https://openjdk.org/jeps/476) — Java 23 preview; [JEP 511](https://openjdk.org/jeps/511) — final in Java 25.
- [JEP 482 — Flexible Constructor Bodies](https://openjdk.org/jeps/482) — Java 23 preview; [JEP 513](https://openjdk.org/jeps/513) — final in Java 25.
- [JEP 477 — Implicitly Declared Classes and Instance Main Methods](https://openjdk.org/jeps/477) — Java 23 preview; [JEP 512](https://openjdk.org/jeps/512) — compact source final in Java 25.
- [JEP 466 — Class-File API](https://openjdk.org/jeps/466) — Java 23 preview; [JEP 484](https://openjdk.org/jeps/484) — final in Java 24.
- [JEP 473 — Stream Gatherers](https://openjdk.org/jeps/473) — Java 23 preview; [JEP 485](https://openjdk.org/jeps/485) — final in Java 24.
- [JEP 481 — Scoped Values](https://openjdk.org/jeps/481) — Java 23 preview; [JEP 506](https://openjdk.org/jeps/506) — final in Java 25.
- [JEP 480 — Structured Concurrency](https://openjdk.org/jeps/480) — Java 23 preview; [JEP 533](https://openjdk.org/jeps/533) — seventh preview in JDK 27.
- [JEP 469 — Vector API](https://openjdk.org/jeps/469) — Java 23 incubator; [JEP 537](https://openjdk.org/jeps/537) — twelfth incubator in JDK 27.

### JVM, Migration, and Updated Status

- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) and [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490).
- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) and [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498).
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — final in Java 22, replacing off-heap Unsafe.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — Class-File/Gatherers final, ZGC, and Unsafe.
- [Oracle — Java 25 Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html) — final language features in Java 25.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — final features and **experimental Graal JIT removed**.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — current preview primitive patterns/Structured Concurrency and Vector incubator.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirming JDK 27 status.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — selecting JDKs that still receive security patches.
