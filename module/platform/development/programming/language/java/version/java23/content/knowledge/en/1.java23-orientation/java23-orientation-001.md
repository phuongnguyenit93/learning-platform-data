# The Role of Java 23 in the Evolution of Java

> **Java 23 Orientation — updated as of November 29, 2026.** **Java 23**, released on **September 17, 2024**, is a **non-LTS feature release** with **12 JDK Enhancement Proposals (JEPs)**. The primary value of Java 23 today does not lie in choosing **JDK 23 as the runtime for a new project**, but in understanding how its ideas were **standardized, continued as previews, incubated, or changed** in **JDK 25 LTS and JDK 27**. This article analyzes that progression and prioritizes **APIs/mechanisms that still apply on modern JDKs**; Java 23 preview source code in older documentation is used only to **understand history**, not copied as current guidance.

## 1. Where Does Java 23 Stand in the Java Release Cadence?

Modern Java is released on an **approximately six-month cadence**. Each feature release can introduce into the platform:

- **Final/permanent features:** part of the release's Java SE/JDK contract; used normally when selecting an appropriate target/runtime.
- **Preview language/API:** intentionally provided for developers to experience and give feedback; **syntax, types, and contracts may change** in the next release. Requires `--enable-preview` at both compile time and runtime.
- **Incubator API/module:** experimental APIs distributed via modules such as `jdk.incubator.vector`; may be adjusted or removed; typically requires `--add-modules` and should not be assumed to have long-term binary stability.
- **Runtime/tooling/integrity changes:** for example garbage collectors, dangerous API warnings, Javadoc, or the compiler. Not necessarily new Java syntax.

**Release dates and positioning:**

| Release | Released | Type | Significance for learning/upgrading |
|---|---|---|---|
| **Java 21** | Sep 19, 2023 | **LTS** | Already includes virtual threads, record patterns, and pattern matching for `switch` in final status. |
| **Java 22** | Mar 19, 2024 | Feature release | The FFM API (`java.lang.foreign`) became final; several Java 23 ideas were already in preview around this time. |
| **Java 23** | **Sep 17, 2024** | **Feature release, non-LTS** | Finalized **Javadoc Markdown**, and experimented with next steps for the language, Stream Gatherers, the Class-File API, Structured Concurrency, and Scoped Values. |
| **Java 24** | Mar 18, 2025 | Feature release | **Stream Gatherers** and the **Class-File API** became final, along with significant runtime and security changes. |
| **Java 25** | **Sep 16, 2025** | **LTS** | Convergence point: module imports, compact source files, flexible constructor bodies, and Scoped Values became final. |
| **Java 26** | Mar 17, 2026 | Feature release | Continued evolving preview APIs/language features and added runtime improvements. |
| **Java 27** | **Sep 15, 2026** | Current feature release at the time of writing | Primitive patterns and Structured Concurrency are **still preview**, and the Vector API is **still incubator**; do not confuse "latest" with "LTS". |

**LTS does not mean earlier releases are erased from history**, and non-LTS does not mean the technology is "not useful". Java 23 is an **experimentation/standardization step** in the release chain, though its support lifecycle is generally shorter than an LTS release. For applications requiring stability and long-term security updates, choosing **JDK 25 LTS** (or an LTS supported by your organization) makes more sense than **deploying a new project on a Java 23 release whose feature release cycle has already ended**. Choose your JDK vendor, update schedule, and operational policy based on actual requirements, not just version numbers.

### Learning Objectives

After this lesson, learners can:

1. Identify **what milestone** Java 23 represents between Java 21 LTS and 25 LTS, distinguishing a release from the features within it.
2. Recognize the **12 JEPs of JDK 23** and their corresponding status in JDK 25/27.
3. Know that **Javadoc Markdown** has been final since JDK 23, and understand its practical application in API documentation.
4. Distinguish **finalized Stream Gatherers / Class-File API** from **preview Structured Concurrency / primitive patterns** and the **incubating Vector API**.
5. Understand why certain **Java 23 preview code samples cannot be moved verbatim** to Java 25/27.
6. Determine what should go into **production** and what should only be **tested in a branch/PoC**.
7. Plan upgrades for code, builds, toolchains, CI, and runtime observability without reusing legacy choices.

## 2. Overview of the 12 Java 23 JEPs and Their Current Status

Oracle/OpenJDK lists **12 JEPs** for JDK 23. The following table classifies them by their **status at JDK 23** and their **position as of late 2026**, rather than just reading release titles and assuming everything is a stable API.

| Java 23 JEP | Topic | Status at 23 | Status on JDK 25/27 and how to apply |
|---|---|---|---|
| **JEP 467** | **Markdown Documentation Comments** | **Final** | **Stable** since 23; Javadoc supports `///` and Markdown on JDK 25/27. |
| **JEP 466** | **Class-File API (Second Preview)** | Second preview | **Final since JDK 24 (JEP 484)**; use `java.lang.classfile` in bytecode analysis/transformation tools. |
| **JEP 473** | **Stream Gatherers (Second Preview)** | Second preview | **Final since JDK 24 (JEP 485)**; use `Stream.gather` and `Gatherers`. |
| **JEP 476** | **Module Import Declarations** | First preview | **Final since JDK 25 (JEP 511)**; `import module ...;` syntax can be used without preview. |
| **JEP 477** | **Implicitly Declared Classes and Instance Main Methods** | Third preview | Evolved into **Compact Source Files and Instance Main Methods**, **final since JDK 25 (JEP 512)**. |
| **JEP 482** | **Flexible Constructor Bodies** | Second preview | **Final since JDK 25 (JEP 513)**, allowing validation/preparation before constructor calls within constraints. |
| **JEP 481** | **Scoped Values (Third Preview)** | Third preview | **Final since JDK 25 (JEP 506)**; choose the stabilized `ScopedValue` API for scoped context propagation. |
| **JEP 455** | **Primitive Types in Patterns, `instanceof`, and `switch`** | First preview | **Still preview in JDK 27 (JEP 532, fifth preview)**; do not treat as finalized syntax. |
| **JEP 480** | **Structured Concurrency (Third Preview)** | Third preview | **Still preview in JDK 27 (JEP 533, seventh preview)**; the `StructuredTaskScope` API changed significantly after 23. |
| **JEP 469** | **Vector API (Eighth Incubator)** | Eighth incubator | **Still an incubator in JDK 27**, not stabilized as a final Java SE API. |
| **JEP 474** | **ZGC: Generational Mode by Default** | **Final runtime** change | **Generational ZGC remains relevant**; as of **JDK 24 (JEP 490)**, the **non-generational** ZGC mode was removed. |
| **JEP 471** | **Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal** | **Deprecation for removal** policy | Guidance to avoid dangerous APIs remains valid: use **VarHandle, the FFM API, or appropriate standard APIs**; do not build new dependencies on `Unsafe` methods scheduled for removal. |

**Four core distinctions:**

- **Not 12 brand-new features:** many items are the **second, third, or eighth preview/incubator** round. A feature may have first appeared in an earlier release.
- **Becoming final later does not mean Java 23 retroactively supports the final version:** `Gatherers` becoming final on JDK 24 does not make the 23 preview binary/API "final on 23".
- **Deprecation/default changes are not new syntax:** JEP 471 signals migration away from `Unsafe`; JEP 474 changes GC behavior when ZGC is enabled.
- **This table is a late-2026 snapshot:** when JDKs after 27 are released, verify against the target version's JEPs and Javadoc rather than assuming previews will automatically be standardized.

## 3. Evolution Diagram: From Java 23 Ideas to Stabilized APIs

```text
JDK 21 LTS           JDK 23              JDK 24              JDK 25 LTS                 JDK 27
    |                   |                   |                    |                         |
    |                   +-- Javadoc Markdown [FINAL] ---------------------------------------->
    |                   |
    |                   +-- Gatherers preview --> Gatherers [FINAL] ------------------------>
    |                   +-- Class-File preview -> Class-File [FINAL] ------------------------>
    |                   |
    |                   +-- Module imports preview ----------------> [FINAL] --------------->
    |                   +-- Simple source preview -----------------> Compact source [FINAL] ->
    |                   +-- Flexible constructors preview ---------> [FINAL] --------------->
    |                   +-- Scoped Values preview -----------------> [FINAL] --------------->
    |                   |
    |                   +-- Primitive patterns preview ----------------------> [PREVIEW 5] -+
    |                   +-- Structured Concurrency preview ------------------> [PREVIEW 7] -+
    |                   +-- Vector API incubator --------------------------------> INCUBATOR -+
    |
    +-- Virtual threads [FINAL] ------------------------------------------------------------>
```

Notably, **Java 23 does not have to be deployed in production to benefit from its ideas**. You can study the progression in Java 23 and then program using the **final APIs of JDK 25 LTS**. This approach aligns with the requirement to use only knowledge that **remains applicable today**.

### Choosing Topics by Need

| What are you doing? | Where to start? | When to go deeper? |
|---|---|---|
| Writing a library needing readable API docs | **Javadoc Markdown `///`** from JDK 23 | When you want docs with headings, code fences, links, tables, and doclint. |
| Processing Streams with windows, grouping, running accumulation | Final **`Stream.gather`/`Gatherers`** from JDK 24 | When `map/filter/flatMap` and terminal collectors cannot cleanly express an intermediate transformation. |
| Analyzing or generating `.class` files without an external bytecode framework | Final **Class-File API** from JDK 24 | For compiler plugins, instrumentation, and analysis/transformation pipelines. |
| Writing Java for beginners or sample scripts | Final **Compact Source Files/Instance Main Methods** in JDK 25 | When learning simple code organization before moving to full classes/modules. |
| Writing more concise module imports | Final **Module Import Declarations** in JDK 25 | When actually using JPMS and wanting to import exported packages from a module. |
| Validating parameters before constructor chaining | Final **Flexible Constructor Bodies** in JDK 25 | For class hierarchies with complex validation. |
| Passing request context across methods and structured subtasks | Final **`ScopedValue`** in JDK 25 | For high-concurrency request servers / virtual threads with immutable context. |
| Fan-out with sibling task cancellation | Preview **Structured Concurrency** in JDK 27 | Only when your organization accepts previews; otherwise, use existing stable APIs with explicit lifecycles. |
| High-performance SIMD | Incubating **Vector API** | For workloads benchmarked on specific hardware where an incubating module is acceptable. |
| Optimizing GC latency | **Generational ZGC** on modern JDKs | After measuring GC pauses, throughput, heap, and matching OS/CPU characteristics. |

## 4. A Final Feature Directly from Java 23: Javadoc Written in Markdown

The **most stable and immediate contribution of JDK 23** is **JEP 467 — Markdown Documentation Comments**. Previously, much Java documentation used `/** ... */` syntax combining HTML and Javadoc tags. Starting in JDK 23, the `javadoc` standard doclet also accepts **consecutive `///` lines** containing **Markdown** (CommonMark with Javadoc extensions).

**Key points to remember:**

- `///` is **syntax for Javadoc comments**, not syntax for creating new classes or methods.
- Every documentation line must start with `///` (optional leading whitespace allowed). To add a **blank line inside the block**, still write a `///` line.
- You can use headings, lists, code fences, links, and tables; while continuing to use **`@param`, `@return`, `@throws`, `{@link ...}`**.
- `--enable-preview` is not needed on **JDK 23 and later**.
- When mixing Markdown with Javadoc inline tags, inspect the **actual HTML output** with `javadoc`/doclint, rather than looking only at the source comments.

### 4.1. Complete Example `ReportStats.java`

```java
import java.util.List;

/// # ReportStats
///
/// Utility to aggregate numbers according to a simple rule.
///
/// - Accepts a list of integers.
/// - Rejects `null` elements or negative values.
/// - Checks for overflow when summing.
///
/// Example:
///
/// ```java
/// long result = ReportStats.total(List.of(2L, 3L, 5L));
/// // result == 10
/// ```
///
/// The input list is a {@link java.util.List}.
public final class ReportStats {
    private ReportStats() { }

    /// Computes the sum of non-negative integers.
    ///
    /// @param values non-`null` list without negative elements
    /// @return sum of the values, as a `long`
    /// @throws IllegalArgumentException if the input is invalid
    /// @throws ArithmeticException if the sum overflows `long`
    public static long total(List<Long> values) {
        if (values == null) {
            throw new IllegalArgumentException("Missing values");
        }
        long total = 0;
        for (Long value : values) {
            if (value == null || value < 0) {
                throw new IllegalArgumentException("Invalid score");
            }
            total = Math.addExact(total, value);
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println(total(List.of(2L, 3L, 5L)));
    }
}
```

**Run on JDK 25 LTS or later:**

```bash
java -version
javac --release 25 ReportStats.java
java ReportStats
javadoc -encoding UTF-8 -charset UTF-8 -d api-docs ReportStats.java
```

Program output:

```text
10
```

The `javadoc` command creates the **`api-docs/`** directory containing HTML generated by the **standard doclet**. Open `api-docs/ReportStats.html` to verify headings, bullet lists, rendered code fences, the `List` link, and `@param/@return/@throws` info. This HTML file is a **practice exercise artifact**, not a file created by a worker in the current repository.

**Do not confuse ```java inside a Javadoc comment with ```java inside this lesson's Markdown file.** In Java source, Markdown fence lines inside comments must still **start with `///`**; omitting `///` causes the compiler to treat them as Java code and fail.

### 4.2. When Should You Use `///`?

| Scenario | Benefit | Caveat |
|---|---|---|
| API docs with code examples | Easier to read than long HTML `<pre>` blocks. | Enable doclint; verify both Java syntax and example content. |
| Library guides / team conventions | Markdown fits tables, headings, and lists well. | Keep consistency between `///` and existing `/** ... */` docs; full conversion is not mandatory. |
| Source using static analysis | Javadoc comments are understood by the `javadoc` tool. | Do not confuse Markdown `///` with **three slashes inside a string literal**. |
| Generating docs in CI | Produces HTML from source, catching broken links/tags easily. | Use the target JDK's own `javadoc` and review the output. |

**Do not automatically replace every `/** ... */` comment with `///`.** Legacy-style Javadoc comments **remain supported**. Use Markdown comments where they improve readability, and convert a codebase only after testing your doclet/plugin/documentation pipeline. In structures with complex block tags, test the output to ensure Markdown/HTML and Javadoc tags do not conflict.

### 4.3. Security and Documentation Accuracy

Code fences in documentation **do not execute on their own**, so important examples must be tested separately. Javadoc supports many kinds of links, but links in HTML/documentation files must not point to fake sources or sensitive addresses. If docs include data samples, use illustrative data; do not copy secrets, tokens, or internal endpoints into public documentation.

## 5. Two Java 23 Preview Ideas That Became Java 24 APIs: Gatherers and Class-File

This is a prime example of Java 23's **"bridge"** role: both **Stream Gatherers (JEP 473)** and the **Class-File API (JEP 466)** were in their **second preview** in 23, yet became **final right in Java 24**. Therefore:

- **New code on JDK 25/27 should use the final APIs** of `java.util.stream.Gatherers` and `java.lang.classfile`, **not old preview signatures if they changed**.
- `--enable-preview` is not needed for these two APIs on JDK 24+.
- When targeting Java 21 or 23 compatibility, you **cannot** assume these classes/libraries exist: you must pick an alternative or raise the minimum runtime.

### 5.1. Stream Gatherers: Adding Intermediate Operations to Streams

`Stream` already has `map`, `filter`, `flatMap`, and terminal operations like `collect`. Certain **stateful stream transformations** are hard to express with older intermediate operations: **fixed/sliding windows**, **prefix scans**, **folds**, or **bounded concurrent mapping**.

`Stream.gather(gatherer)` lets you add **an intermediate operation** following the `Gatherer` contract. JDK 25 includes built-in gatherers such as `windowFixed`, `windowSliding`, `scan`, `fold`, and `mapConcurrent`.

**Complete example `GathererOverview.java`:**

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class GathererOverview {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7)
                .gather(Gatherers.windowFixed(3))
                .toList();

        List<Integer> prefix = Stream.of(2, 3, 5)
                .gather(Gatherers.scan(
                        () -> 0, (sum, value) -> sum + value))
                .toList();

        System.out.println("Windows: " + windows);
        System.out.println("Prefix sums: " + prefix);

        if (!windows.equals(List.of(
                List.of(1, 2, 3),
                List.of(4, 5, 6),
                List.of(7)))
                || !prefix.equals(List.of(2, 5, 10))) {
            throw new AssertionError("Unexpected stream result");
        }
    }
}
```

**Compile and run on JDK 25+:**

```bash
javac --release 25 GathererOverview.java
java GathererOverview
```

Output:

```text
Windows: [[1, 2, 3], [4, 5, 6], [7]]
Prefix sums: [2, 5, 10]
```

**Architectural significance:** `gather` is an **intermediate stream operation**, unlike `collect` which is a **terminal operation**. You can chain additional transformations before `toList` or `collect`. However, `Gatherers.windowFixed` **does not turn Stream into a distributed stream processing engine** and may allocate windows in memory. For infinite streams or large datasets, check gatherer semantics, bounded windows, backpressure, and memory profiles.

**Do not force `gather` everywhere.** If `map/filter` suffices, keep it simple. For a list of items that needs grouping by key and a terminal result, `Collectors.groupingBy` may be a better fit. `Gatherers.mapConcurrent` can use virtual threads while bounding concurrency by its parameter, yet you must still protect downstream I/O with realistic quotas and timeouts.

### 5.2. Class-File API: Standardizing Bytecode Reading/Transformation Tools

Before `java.lang.classfile`, many analysis/instrumentation systems relied on third-party bytecode libraries or internal APIs coupled to JDK implementations. **JEP 484** finalized the Class-File API in **JDK 24**, enabling parsing, generation, and transformation of class files via a public JDK API.

Core abstractions:

| Type | Role |
|---|---|
| `ClassFile` | Entry point to `parse`, `build`, `transformClass`, `verify`. |
| `ClassModel` | Immutable/lazy model of a parsed `.class` file. |
| `MethodModel` / `FieldModel` | Methods/fields within the class. |
| `CodeModel`, instruction elements | Structured representation and handling of bytecode. |
| Attribute mappers / processing options | Controls keeping/transforming/dropping certain attributes; understand compatibility consequences. |

**Complete example `ClassFileOverview.java`** (does not modify `.class` files):

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Path;

public final class ClassFileOverview {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFileOverview <file.class>");
        }
        var model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println("Class: "
                + model.thisClass().asInternalName());
        System.out.println("Classfile major version: "
                + model.majorVersion());
        System.out.println("Methods: " + model.methods().size());
        System.out.println("Fields: " + model.fields().size());
    }
}
```

Test with the compiled class from the Javadoc example in Section 4:

```bash
javac --release 25 ReportStats.java
javac --release 25 ClassFileOverview.java
java ClassFileOverview ReportStats.class
```

Output includes:

```text
Class: ReportStats
Classfile major version: 69
Methods: ...
Fields: ...
```

`69` is the **major class-file version of Java 25**. Method/field counts depend on source code and the compiler, and do not have to match if you change the example. `ClassFile.of().parse(Path)` **reads** bytecode without injecting instrumentation or rewriting the file. When actually transforming classes:

- Understand classfile version compatibility with the target runtime.
- Preserve/transform **attributes** appropriately (annotations, debug info, stack map frames, unknown attributes) per the API contract.
- Use `ClassFile.verify`/tests and verify class loading of the transformed artifact.
- Do not use internal JDK packages merely out of convenience in a build; the public API is far better for long-term compatibility.

### 5.3. Why Don't These Two Examples Need Preview?

`Stream.gather`/`Gatherers` and `ClassFile` are both **marked `Since: 24`** in Java 25 Javadoc, therefore:

```text
JDK 23:  both were in PREVIEW
JDK 24+: both are FINAL

JDK 25:
    javac --release 25 GathererOverview.java
    javac --release 25 ClassFileOverview.java

Not needed:
    --enable-preview
```

This is a great illustration of **"learn the mechanism through Java 23, implement with the finalized version"**.

## 6. Three Java 23 Preview Syntax Improvements Finalized in Java 25

In Java 23, several language improvements aimed at **reducing boilerplate, helping beginners, and making the module system easier to use** were still in preview. JDK 25 LTS is a notable milestone because **JEPs 511, 512, and 513** brought those directions into Java as final features.

### 6.1. Module Import Declarations: Writing `import module ...;` Intentionally

**JEP 476** introduced `import module` as a preview in Java 23, continued it in JDK 24, and it became **final via JEP 511 in JDK 25**. The idea: a module can export many packages; instead of writing individual package imports, code can import **public top-level types in packages exported by that module**, following Java's name resolution rules.

Example file **`ModuleImportDemo.java`** on JDK 25:

```java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình", "Chi");
        System.out.println(names.stream()
                .map(String::toUpperCase)
                .toList());
    }
}
```

Compile/run:

```bash
javac --release 25 ModuleImportDemo.java
java ModuleImportDemo
```

**Illustrative output:**

```text
[AN, BÌNH, CHI]
```

`List`, `String`, `System`, and other types are available through the module import. However:

- `import module java.base;` is **not equivalent** to `requires java.base;` in a `module-info.java` module descriptor; one resolves imports within a compilation unit, while the other defines **readability/dependencies** in the JPMS module graph.
- Module import only brings **exported** types into scope; it does not break module encapsulation or automatically expose private APIs.
- When there are **simple-name collisions** across multiple packages or other imports, precedence rules or qualified names are needed; do not assume module imports eliminate ambiguity.
- Code not on the module path can still benefit in certain source files, though explicit imports remain preferable when **readability and clear dependency auditing** are needed.

**Why is this example still current?** The syntax is final as of JDK 25, so `--enable-preview` is not enabled. In a project with a Java 21 minimum runtime/source, do **not** use `import module` directly until raising the baseline.

### 6.2. Compact Source Files and Instance Main Methods

JDK 23's **JEP 477** called the feature **Implicitly Declared Classes and Instance Main Methods (Third Preview)**. After design iterations, JDK 25 **finalized JEP 512** under the name **Compact Source Files and Instance Main Methods**.

**Example `HelloModern.java`** (no explicit class declaration):

```java
void main() {
    IO.println("Hello modern Java!");
}
```

Run on **JDK 25+**:

```bash
java HelloModern.java
```

`IO.println` is the `java.lang.IO` API used in JDK 25's compact source program model, useful for introductory examples. When transitioning to larger libraries/applications, continue using **named packages, explicit classes, tests, modules, and build systems** as appropriate; compact source files do not replace system design.

Do **not** copy JDK 23 examples verbatim that rely on `--enable-preview` or the "implicitly declared class" name and assume identical behavior on JDK 25. Keep the idea of simplifying early Java learning, but practice with the **final syntax of JEP 512**.

### 6.3. Flexible Constructor Bodies

**JEP 482** in JDK 23 was the **second preview**. The goal is to allow certain statements **to execute before an explicit constructor invocation (`super(...)` or `this(...)`)**, such as validating arguments or initializing data within permitted limits. **JEP 513** finalized the change in JDK 25.

Example **`ConstructorValidation.java`**:

```java
class BaseAccount {
    BaseAccount(String accountId) {
        System.out.println("Created account " + accountId);
    }
}

public class ConstructorValidation extends BaseAccount {
    private final int quota;

    public ConstructorValidation(String id, int quota) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing id");
        }
        if (quota < 0) {
            throw new IllegalArgumentException("Invalid quota");
        }
        super(id);
        this.quota = quota;
    }

    public static void main(String[] args) {
        var account = new ConstructorValidation("a-101", 10);
        System.out.println("Quota: " + account.quota);
    }
}
```

Compile and run:

```bash
javac --release 25 ConstructorValidation.java
java ConstructorValidation
```

Output:

```text
Created account a-101
Quota: 10
```

**Practical benefit:** you can **fail fast before calling the superclass constructor**, avoiding superclass side effects before discovering invalid arguments. However, the **early construction context** has strict constraints: you cannot arbitrarily access `this`, call instance methods, or read instance fields before the superclass is fully initialized. Consult the JLS/JEP 513 when writing complex logic.

**Never treat flexible constructors as a license to bypass class hierarchy invariants.** Parameter checks must be deterministic, and you should not perform unexpected I/O or side effects before `super` just because the syntax allows certain statements.

### 6.4. Scoped Values: From Java 23 Preview to Final Java 25 API

`ScopedValue` took a different path: it is a **library API**, not language syntax. JEP 481 brought it into JDK 23 in its **third preview**, passed through a fourth preview in JDK 24, and became **final in JDK 25 (JEP 506)**.

On JDK 25+, you can write:

```java
public final class ScopedContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void process() {
        System.out.println(REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42").run(
                ScopedContextDemo::process);

        System.out.println("Bound afterward: "
                + REQUEST_ID.isBound());
    }
}
```

```bash
javac --release 25 ScopedContextDemo.java
java ScopedContextDemo
```

Output:

```text
req-42
Bound afterward: false
```

**No preview is required** for `ScopedValue` on JDK 25/27. However, **Structured Concurrency**, which involves inheriting scoped values into subtasks, still has a **preview** `StructuredTaskScope` API; do not conflate the status of these two technologies.

### Usage Comparison

| Technology | Late-2026 example | Use in production? | Note |
|---|---|---|---|
| `import module java.base;` | Import types exported by `java.base` | **Yes, JDK 25+** | Does not replace `module-info.java` / module graph. |
| Compact source `void main()` | Introductory learning, sample scripts | **Yes, JDK 25+**; consider scale | Use packages/classes/builds in large projects. |
| Pre-`super` validation | Constructor parameter validation | **Yes, JDK 25+** | Obey early construction restrictions. |
| `ScopedValue.where(...).run(...)` | Read-only request context | **Yes, JDK 25+** | Does not provide authorization by itself; do not mutate mutable objects. |

## 7. Java 23 Ideas Still in Preview or Incubator in Java 27

Not every JEP followed a "preview in 23 → final in 25" path. Two language/library tracks are still evolving as of late 2026:

- **Primitive Types in Patterns, `instanceof`, and `switch`** — first preview **JEP 455** in Java 23, continuing to **JEP 532 (fifth preview) in Java 27**.
- **Structured Concurrency** — third preview **JEP 480** in Java 23, continuing to **JEP 533 (seventh preview) in Java 27**.
- **Vector API** — eighth incubator **JEP 469** in Java 23, still in **`jdk.incubator.vector`** in Java 27. A high incubator round count does not mean the API has stabilized.

### 7.1. Primitive Type Patterns Are Still Preview: A JDK 27-Only Example

The idea of `JEP 455` is to let Java cleanly express checks/conversions on primitive types in pattern matching, `instanceof`, and `switch`, rather than restricting certain contexts to reference types.

Example **`PrimitivePatternPreview.java`**, **for JDK 27 with preview only**:

```java
public class PrimitivePatternPreview {
    static String describe(int value) {
        return switch (value) {
            case byte small -> "fits in byte: " + small;
            default -> "outside byte range: " + value;
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(42));
        System.out.println(describe(1000));
    }
}
```

```bash
# Use javac/java FROM JDK 27.
javac --enable-preview --release 27 PrimitivePatternPreview.java
java --enable-preview PrimitivePatternPreview
```

Output:

```text
fits in byte: 42
outside byte range: 1000
```

**Technical note:** `case byte small` matches when the `int` value can convert to `byte` **exactingly** without data loss; `1000` cannot convert exactly, so `default` is selected. This is an example of **JDK 27 preview syntax**, not a finalized Java SE feature. When LTS compatibility is needed **without enabling preview**, writing an explicit range check before casting is stably maintainable:

```java
static String describeStable(int value) {
    if (value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE) {
        return "fits in byte: " + (byte) value;
    }
    return "outside byte range: " + value;
}
```

**Do not do the following:** compile preview code with `javac --release 25` while running `java` from JDK 27, or assume every Java 23 preview syntax still works identically in JDK 27. Match **compiler and runtime to the same major JDK**, review JEP changes, and configure preview flags in builds, tests, and container entrypoints.

### 7.2. Structured Concurrency Remains Preview Despite Being Very Useful

**JEP 480** (JDK 23, third preview) improves managing **groups of related tasks** under a structured lifecycle: subtasks are forked within a request's scope, and the parent joins/handles errors/cancels/closes to avoid leaving orphaned work.

The catch is that **the API was redesigned in subsequent previews**:

| JDK | JEP | Key note |
|---|---|---|
| 23 | **480** — third preview | Examples commonly used `StructuredTaskScope.ShutdownOnFailure`/`ShutdownOnSuccess`. |
| 24 | **499** — fourth preview | Continued the older model during this stage. |
| 25 | **505** — fifth preview | Switched to the `StructuredTaskScope.open()` factory and `Joiner`. |
| 26 | **525** — sixth preview | Further refined API and exception contracts. |
| 27 | **533** — seventh preview | Still preview; default `join` has new error/exception mechanics compared to JDK 25. |

**`StructuredTaskScope` snippet on JDK 27**, solely to illustrate the idea:

```java
import java.util.concurrent.StructuredTaskScope;

public class ScopedTasksPreview {
    static String aggregate() throws Exception {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> "profile");
            var orders = scope.fork(() -> "orders");

            scope.join();
            return user.get() + "/" + orders.get();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(aggregate());
    }
}
```

```bash
javac --enable-preview --release 27 ScopedTasksPreview.java
java --enable-preview ScopedTasksPreview
```

Output:

```text
profile/orders
```

This is a **JDK 27 preview demo** and carries no guarantee of becoming the final API unchanged. For libraries needing multi-JDK support **without accepting previews**, use stable APIs such as `ExecutorService`/`Future`/virtual-thread-per-task executor (final since JDK 21), while **manually managing lifecycle, cancellation, deadlines, and closing**. Do not blindly swap structured scopes for `CompletableFuture` assuming both mechanisms share identical cancellation semantics.

### 7.3. The Vector API Remains an Incubator

The Vector API expresses **SIMD** (single instruction, multiple data) computations so the JIT can emit optimal vector code on supported hardware. In JDK 23, this API was the **eighth incubator (JEP 469)**; in JDK 27, the **`jdk.incubator.vector`** module still exists and remains subject to change.

**This does not contradict "Java 27 is very new":** an incubating module may be retained across many releases to evaluate design and hardware support, with no guarantee of finalization merely because it has incubated many times.

Example selecting **JDK 27** to compile code using the Vector API:

```bash
# Illustrates module options only when source imports
# jdk.incubator.vector.*:
javac --add-modules jdk.incubator.vector VectorWorkload.java
java --add-modules jdk.incubator.vector VectorWorkload
```

No `VectorWorkload.java` is provided because this is a **module flag illustration**; to write a program, first import and use types like `IntVector`/`FloatVector` from the right JDK's Javadoc. **Do not pass `--enable-preview` just because a module is an incubator**; the incubator mechanism differs from preview.

**Do not recommend the Vector API immediately for every numeric addition loop.** First measure a scalar baseline on real CPUs, sufficiently large datasets, memory bandwidth, vector species, mask/tail handling, and floating-point rounding differences. When optimizing cross-architecture, test Intel x64 and ARM AArch64 separately; SIMD code does not guarantee higher performance for small workloads or CPUs lacking optimal SIMD support.

### 7.4. Choosing Ways to Experiment Without Breaking Production Pipelines

**A sensible separation:**

- **Stable product branch:** use JDK 25 LTS and finalized APIs (Markdown Javadoc, Gatherers, Class-File API, ScopedValue, module imports, compact source, flexible constructors).
- **PoC / JDK 27 branch:** test **preview** primitive patterns and Structured Concurrency with `--enable-preview`, and the **incubating** Vector API with `--add-modules`.
- **Release adoption decision criteria:** real value, vendor/runtime support level, JDK upgrade compatibility, maintenance cost, and fallback options if a preview changes.

Do not turn on `--enable-preview` globally across all projects just to test one sample. Configure modules/tasks individually and remember that **preview bytecode is tied to its target release**, requiring recompilation upon upgrades.

## 8. Java 23 Also Advances the Runtime and Platform Integrity

Two JEPs less flashy in syntax carry real **engineering and operational significance**:

1. **JEP 474 — ZGC: Generational Mode by Default** changes the default mode when **ZGC is selected**, rather than replacing the default garbage collector for all Java applications.
2. **JEP 471 — Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal** guides migration away from dangerous internal memory APIs toward standard APIs.

### 8.1. Generational ZGC Across Release Milestones

ZGC is a garbage collector aimed at **low application pause times**. In JDK 23, enabling ZGC makes **generational mode** the default per JEP 474. By **JDK 24 (JEP 490)**, **non-generational ZGC mode was removed**; there is no longer any reason to force an old ZGC mode "for compatibility" on modern JDKs.

| Statement | Accurate? | Explanation |
|---|---|---|
| "Java 23 makes ZGC the default GC for all applications." | **False.** | Only changes **ZGC's default mode when ZGC is selected**. |
| "Generational ZGC remains useful on JDK 25/27." | **True.** | Use for suitable workloads after measuring pauses, throughput, and memory. |
| "Use `-XX:-ZGenerational` to revert to old ZGC." | **No.** | Non-generational mode has been removed; do not recommend legacy flags. |
| "Faster GC in one benchmark justifies enabling it system-wide." | **Insufficient.** | Must measure p99 GC pauses, heap occupancy, CPU, allocation rate, and real SLAs. |

Example checking the HotSpot runtime in a **test environment**:

```bash
java -version
java -XX:+UseZGC -Xlog:gc* -version
```

The logs show the JVM build and selected GC; if a vendor/runtime/platform does not support ZGC or specific options, the command may error and you should consult that **runtime's own documentation**. **Do not** conclude ZGC is always better than G1 or Shenandoah; choose a GC based on workload, hosts, heap, and latency goals.

### 8.2. From `sun.misc.Unsafe` Memory Access to Well-Contracted APIs

`sun.misc.Unsafe` was historically used by many frameworks/runtimes to read/write memory or bypass typical type/bounds checks. JEP 471 **marks its memory-access methods for removal**, discouraging new dependencies.

**Intent classification:**

| Use case | Current replacement API to examine | Boundaries |
|---|---|---|
| Java field/array access or atomic operations | **`VarHandle`**, `Atomic*`, or appropriate concurrency structures. | Obey the Java Memory Model; do not infer thread safety from bit-level reads/writes. |
| Off-heap memory allocation/access | **Foreign Function & Memory (FFM) API**, `Arena`, `MemorySegment`, `ValueLayout`. | Manage lifetime, bounds, alignment; restricted native operations have separate permission policies. |
| Calling native functions | **FFM API** or JNI per current plans; control native access. | ABI, lifetime, thread safety, and OS security must still be tested. |
| Handling byte arrays/buffers | `ByteBuffer`, `VarHandle`, `MemorySegment` depending on need. | Do not assume byte order or alignment. |

**A complete `VarHandle` example on JDK 25+:**

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class VarHandleOverview {
    private static final VarHandle ARRAY_INT =
            MethodHandles.arrayElementVarHandle(int[].class);

    public static void main(String[] args) {
        int[] state = { 0 };

        boolean updated = (boolean) ARRAY_INT.compareAndSet(
                state, 0, 0, 1);
        int value = (int) ARRAY_INT.getVolatile(state, 0);

        System.out.println("CAS updated: " + updated);
        System.out.println("Value: " + value);
    }
}
```

```bash
javac --release 25 VarHandleOverview.java
java VarHandleOverview
```

Output:

```text
CAS updated: true
Value: 1
```

This example demonstrates atomic compare-and-set on a **Java array element**, **not** off-heap memory. For production code, `AtomicInteger` or `AtomicIntegerArray` can be clearer when `VarHandle` specifically is not required.

### 8.3. The FFM API and Native Access — Distinguishing Two Issues

**The FFM API became final in JDK 22 (JEP 454)**, prior to Java 23. Certain methods marked **restricted** (calling native functions, reinterpreting certain memory segments, etc.) are governed by **`--enable-native-access`** on modern JDKs; that is a **separate concern** from deprecating `sun.misc.Unsafe`. Do not enable global native-access permissions everywhere just to "silence warnings" before identifying which modules or call sites actually require access.

**Do not use `Unsafe` APIs just for bit/int manipulations already solved by standard APIs.** For legacy binary-compatibility libraries, run an inventory with tools like `jdeps`/`jdeprscan` and upgrade dependencies rather than hiding warnings across all of CI.

## 9. Preview, Incubator, and `--release`: Running Correctly Without Mixing Flags

Java 23 tutorials often contain examples requiring `--enable-preview`. For projects deployed today, there are **three distinct behavioral groups**:

| Group | Examples | Command on the matching JDK | Stable for code compiled for another release? |
|---|---|---|---|
| **Final standard API/language** | `///` Javadoc, Gatherers, Class-File API, `ScopedValue` in JDK 25 | `javac --release 25 ...`, `java ...` | Compatibility expectations align with the Java SE/JDK public API and matching target/runtime. |
| **Preview language/API** | Primitive patterns, `StructuredTaskScope` in JDK 27 | `javac --enable-preview --release 27 ...` and `java --enable-preview ...` | **No** promise of cross-JDK binary/source preview compatibility. |
| **Incubator module** | `jdk.incubator.vector` | `javac --add-modules jdk.incubator.vector ...` and `java --add-modules jdk.incubator.vector ...` | The API/module may change or be absent in another runtime. |

**Correct preview syntax for JDK 27:**

```bash
java -version
javac --version
javac --enable-preview --release 27 PrimitivePatternPreview.java
java --enable-preview PrimitivePatternPreview
```

**Correct stable API syntax for JDK 25:**

```bash
javac --release 25 GathererOverview.java
java GathererOverview
```

### 9.1. Common Mistakes

- **`javac --enable-preview --release 23` using JDK 27:** not a valid way to enable preview **from an older version**. A compiler's preview support applies only to its **own current release**.
- **`javac --release 23` using JDK 27:** can compile **syntax/APIs finalized at or before Java 23** depending on the compiler, but does **not** grant access to Stream Gatherers / Class-File API finalized in 24, nor old previews that changed.
- **`java --enable-preview` without matching `--release`/`-source` at compile time:** will not turn Java 23 preview syntax into modern syntax.
- **Compiling a 25 preview on JDK 25 and running on JDK 27:** preview classfiles are **release-bound**; there is no guarantee JVM 27 will load them. You must **recompile/retest** with JDK 27 preview and current APIs.
- **`--add-modules jdk.incubator.vector` on a JDK lacking the module:** flags cannot turn a missing module into a public API.
- **Using `-Xlint:-preview` to hide warnings:** does not make a preview feature final or guarantee long-term compatibility.

### 9.2. Purpose of `--release`

`javac --release N` constrains:

1. **Syntax/semantics** matching release N.
2. **JDK public APIs** allowed to be referenced in release N.
3. **Target classfile version** corresponding to N.

However, `--release N` **does not bundle a runtime** inside the JAR, **does not supply dependencies**, and **does not freeze all JVM data/behaviors** (Unicode data, GC implementations, timezone updates, TLS defaults, etc.) when later run on a different JDK. For example, `--release 25` does not inject `Gatherers` into JDK 21: the app still requires a **sufficiently new runtime**.

**Right strategy:** explicitly declare `minimum runtime version`, verify it in CI, add startup checks when needed, and deploy a bundled or managed runtime. Use `--release` to prevent accidentally referencing overly new APIs, **not** as a substitute for runtime testing plans.

### 9.3. Can a Dependency That Used Preview Affect an App Even If the App Doesn't Write Preview Code?

**Yes.** A library compiled with an incompatible preview release can cause the application to fail with **`UnsupportedClassVersionError`** or API errors when loading classes. Therefore, before upgrading the JDK, inspect the **binary artifacts of dependencies as well**, not just the app's `pom.xml`/`build.gradle`. If a dependency relies on an unsupported old preview, **upgrade the dependency** or replace it with a final API alternative rather than hunting for magic flags to keep old preview binaries alive forever.

## 10. Upgrade Direction from Java 21/23 to JDK 25 LTS

Java 23 is useful as a **change map**, but to upgrade a real service you should plan around **risk and runtime contracts**, rather than bundling every JEP arbitrarily into a single commit.

### 10.1. Initial Assessment

In the **repository of the application being migrated** (not this lesson's documentation repository), you can run:

```bash
java -version
javac -version
mvn -version
# Or:
gradle --version

# With a built application JAR:
jdeps --jdk-internals app.jar
jdeprscan --for-removal app.jar
```

`jdeps --jdk-internals` helps uncover some references to **JDK internal APIs** (such as `sun.misc.Unsafe`); `jdeprscan --for-removal` finds APIs deprecated for removal. **Do not treat scan results as the complete truth**: reflection, dynamically generated bytecode, native libraries, plugins, and launcher configurations may not show up fully in static analysis.

**Distinguish "finding old APIs" from "being allowed to modify them":** for third-party libraries you do not own, upgrade official dependencies rather than patching JARs. Code calling new final APIs must reside in source sets compiled for the matching target/runtime.

### 10.2. Low-Risk Upgrade Sequence

| Phase | Tasks | Exit criteria |
|---|---|---|
| **A. Inventory** | Record JDK vendor/build, frameworks, dependencies, GC flags, agents, native DLL/SOs, modules. | Current baseline and risk list established. |
| **B. Upgrade toolchain** | Select **JDK 25 LTS**, update Maven/Gradle/IDE/test runners/plugins for Java 25. | CI compiles and runs unit tests. |
| **C. Fix compatibility** | Update dependencies, remove removed/unsupported flags, reduce `Unsafe`/internal API usage. | Builds cleanly without suppressing critical warnings. |
| **D. Stabilize runtime** | Verify GC, TLS, encoding, Unicode, OS/container, filesystem, networking. | Integration/security tests pass. |
| **E. Adopt valuable final features** | Incrementally adopt Javadoc Markdown, Gatherers, Class-File API, ScopedValue, module imports. | Readability/effectiveness proven via reviews/tests. |
| **F. Preview PoCs** | Isolate Structured Concurrency / primitive patterns / vector experiments. | Benefits & costs evaluated; minimum runtime promise intact. |
| **G. Rollout** | Canary/rolling updates, logs/metrics, rollback plan, patch cadence. | SLOs and security baseline remain stable. |

**Avoid changing the JDK, GC, DB driver, serialization, and validation framework simultaneously** if they can be separated: when a regression happens, isolating the root cause becomes difficult. You can group changes strictly required for JDK compatibility, provided you preserve a clear baseline, test coverage, and rollback path.

### 10.3. Why You Don't Need to Run Java 23 in Production to "Pass Through Step 23"

No Java rule requires **sequentially deploying 21 → 22 → 23 → 24 → 25**. Normally you can **upgrade directly from one LTS to the next LTS** if your toolchain and dependencies support it, followed by thorough testing. Intermediate JEPs explain **why current APIs look the way they do**, not mandatory runtime upgrade hops.

**Still, you must read the migration guides of each intermediate release**, because runtime changes accumulate: removals/deprecations, encapsulation, security defaults, garbage collection, font/Unicode data, native access, classfile format, compiler warnings, launcher options, and more. Never jump across multiple versions and test only "Hello World".

### 10.4. A Decision-Making Scenario

Suppose an enterprise runs a service on **JDK 21 LTS** with:

- Java Streams processing log batches.
- A bytecode instrumentation tool relying on an older bytecode library.
- Code using `ThreadLocal` to store correlation IDs.
- P99 latency issues from GC pauses.

**A grounded roadmap:**

1. Upgrade the runtime to **JDK 25 LTS** once frameworks/agents are compatible, keeping existing behavior intact.
2. Trial `Gatherers.windowFixed` on **one specific data flow**, comparing memory/throughput against the current implementation.
3. Evaluate `java.lang.classfile` for **internal tools** if it lowers dependencies/maintenance cost; no need to rewrite every ASM-based tool if it already works well and is supported.
4. Use `ScopedValue` for **immutable context passed across a dynamic scope**, while keeping `ThreadLocal` where mutable state or legacy frameworks demand it; do not replace every `ThreadLocal` mechanically.
5. Measure **G1 vs ZGC** on real workloads/heaps rather than switching GC just because Java 23 has JEP 474.
6. Keep Structured Concurrency / primitive pattern previews in a **separate branch**, adopting them only with acceptable risk and clear evidence.

The lesson's takeaway is not "use every JEP", but **"pick the mature tools that solve real problems"**.

## 11. When to Learn, Experiment, and Ship to Production

### 11.1. Value–Risk Matrix

| Group | Representative features | Code change level | Version risk | Recommendation |
|---|---|---|---|---|
| **Quick, stable value** | `///` Markdown Javadoc | Low | Low from JDK 23+ | Adopt for new library docs; update Javadoc/IDE tools. |
| **Final, conditional benefit** | Stream Gatherers | Medium | Low on JDK 24+ | Adopt when new intermediate stream ops are needed; measure memory. |
| **Final, specialized tooling** | Class-File API | Medium/high | Low with current public API, though bytecode domain is complex | Use for tooling/transforms with strong test coverage. |
| **Final, readability aids** | Module imports, compact sources, constructor bodies | Low/medium | Low on JDK 25+ | Follow team style guide; avoid arbitrary use. |
| **Final, context support** | ScopedValue | Medium | Low on JDK 25+ | Fits read-only context in a dynamic scope. |
| **Preview, API still changing** | Primitive patterns | Potentially low | **High** | PoC on JDK 27; avoid in libraries needing binary stability. |
| **Preview, concurrency architecture** | StructuredTaskScope | Medium/high | **High** due to API/exception changes | PoC with cancellation/timeout tests; budget for JDK upgrade effort. |
| **Incubator, performance optimization** | Vector API | High | **High** and CPU-dependent | Use only with real benchmarks and acceptance of incubating modules. |
| **Runtime tuning** | Generational ZGC | Virtually no source changes | Medium for resources/tuning | A/B test by SLO, heap/RSS, and throughput. |
| **Mandatory long-term migration** | Avoiding `sun.misc.Unsafe` memory methods | Potentially high | High if delayed | Upgrade frameworks/deps and adopt standard APIs. |

### 11.2. A Short Technical Decision Rubric

Before choosing a feature, document:

1. **What is the current problem?** (Boilerplate, hard-to-write docs, latency, memory safety, bytecode compatibility, context propagation, etc.)
2. **What is the feature's status on the production JDK?** (final/preview/incubator/removed)
3. **What is the product/library's minimum Java version?**
4. **Which compiler/runtime flags are needed?** Do they affect containers/IDEs/test runners/CI?
5. **Is there a simpler stable alternative?** (e.g., range check instead of preview primitive patterns)
6. **How will value and risk be measured/tested?** Are there negative tests, upgrade tests, and a rollback strategy?

**Recommendation:** For new Java 25 LTS projects, prioritize **finalized APIs**. Previews and incubators are valuable for learning and controlled product exploration, but **never turn a research example into an unupgradable production dependency**.

## 12. Java 23 Misconceptions and Outdated Practices to Avoid

Java evolves along parallel tracks, so a "Java 23 new features" guide published in 2024 may now be **outdated regarding feature status**, even if not entirely wrong about the underlying idea.

| Misconception | What is true today | Action |
|---|---|---|
| "Java 23 is the next LTS after Java 21." | **No.** Java 23 is a feature release; **Java 25 is the LTS**. | Base your baseline on vendor/LTS support policies, not tutorials. |
| "All 12 Java 23 JEPs are final." | **False.** Many JEPs are preview/incubator, and some are deprecations/GC changes. | Label each feature's status individually. |
| "Gatherers always require `--enable-preview`." | **No longer true on JDK 24+.** JEP 485 finalized it. | Use final `Stream.gather`/`Gatherers` and drop unnecessary preview flags. |
| "The Class-File API is forever an experimental preview library." | **Final since JDK 24.** | Use public `java.lang.classfile` APIs with tests covering classfile versions/attributes. |
| "`ScopedValue` is still preview because it previewed in Java 23." | **Final since JDK 25.** | Use the stable API, verifying scope, immutability, and authorization. |
| "`StructuredTaskScope` in Java 27 uses Java 23's `ShutdownOnFailure` unchanged." | **The preview API was redesigned.** JDK 27 uses `StructuredTaskScope.open`/Joiner. | Read Javadoc/JEP 533 and compile specifically for JDK 27. |
| "Primitive patterns are final because they reached fifth preview." | **Not yet:** still preview in JDK 27. | Use only when preview is acceptable, keeping a stable fallback. |
| "The Vector API in `jdk.incubator` is a long-term production API like final Java SE." | **No finalization commitment yet.** | Benchmark/isolate module dependencies and evaluate JDK upgrade impact. |
| "Java 23's default GC is ZGC." | **False.** JEP 474 made **generational mode the default when ZGC is chosen**. | Check which GC your runtime actually uses rather than guessing from JEP titles. |
| "Older apps still need non-generational ZGC." | **No.** That mode was removed in JDK 24. | Drop legacy flags/assumptions and re-measure on current GCs. |
| "`sun.misc.Unsafe` will stay usable forever because it still compiles." | **Maintenance trap.** Memory-access methods are deprecated for removal. | Migrate to `VarHandle`/FFM or upgrade dependencies. |
| "String Templates is a Java 23 feature suitable as a standard example." | **No.** The JDK 21/22 preview feature **was withdrawn before Java 23**. | Do not use `STR."..."` or old string-template processors in current material. |
| "Java 23 lacks final Stream Gatherers, so I should keep 23 preview code." | **Unnecessary.** | Raise the minimum runtime to get the final API rather than keeping preview classfiles indefinitely. |
| "Compiling with `--release 25` lets the app carry JDK 25 everywhere." | **No.** It only constrains compiler/API/classfile targets. | Manage runtime deployment or bundle a runtime explicitly. |
| "`--enable-preview` re-enables withdrawn/removed features." | **No.** Preview flags only enable previews present in the active JDK. | Choose supported APIs; do not look for flags to resurrect old String Templates. |

### 12.1. String Templates: The Clear Proof That Preview Is Not a Finality Guarantee

**JEP 430** (JDK 21) and **JEP 459** (JDK 22) previewed **String Templates**. Older tutorials showed code like:

```java
// WITHDRAWN PREVIEW SYNTAX, SHOWN ONLY FOR AUDIT RECOGNITION:
// String line = STR."Hello \{name}";
```

Oracle Language Changes confirms that **JEP 465 intended a re-preview in JDK 23 but was withdrawn**. **JDK 23 did not ship this feature**, and on JDK 25/27 `STR` should not be treated as a standard templating mechanism that can be re-enabled with a flag.

**Current approaches by need:**

- Simple string assembly: `String.format`, string concatenation, or `StringBuilder` as appropriate.
- Generating HTML/XML/JSON: use an **encoder/serializer/template engine** enforcing proper format escaping, **never** arbitrary concatenation of untrusted input.
- Parameterized SQL: use **`PreparedStatement`/bind parameters**, not direct string interpolation.
- Structured logging: use logging APIs/structured fields without embedding secrets in strings.

**Design takeaway:** even widely publicized previews can **change or be withdrawn** after community feedback. That is why final APIs must be separated from PoCs.

### 12.2. Do Not Confuse New Features, Deprecation Policies, and Operational Improvements

JEP 467 makes API documentation **easier to write**; JEP 471 aims to **reduce unsafe memory access risks**; JEP 474 changes the **default GC mode when choosing ZGC**. All belong to Java 23, yet serve **three different goals**. Never judge a release solely by how many new Java syntax constructs it adds.

### 12.3. Caution with "Java 23 Code" Documentation on JDK 25+

Some Java 23 snippets rely on:

- Preview packages/classes **whose signatures changed**.
- `java.io.IO` from a compact source preview; in JDK 25 the final class is **`java.lang.IO`**, and its static methods are **not automatically imported into scope** as in early previews.
- `StructuredTaskScope.ShutdownOnFailure`, which is no longer the modern JDK 25/27 approach.
- Unsupported GC options after non-generational ZGC removal.

**Right way to read tutorials:** keep the **core ideas** (reducing boilerplate, structured lifecycle, immutable context, SIMD, bytecode API...), while **verifying syntax and runtime flags against the target JDK's documentation**.

## 13. CI and Testing: Separating Stable Code from Experiments

### 13.1. Three Distinct Pipelines

```text
                    Same source repository
                             |
           +-----------------+-------------------+
           |                 |                   |
           v                 v                   v
   LTS production        API docs job        Experimental PoC
       JDK 25               JDK 25                JDK 27
       (final)              (javadoc)       (--enable-preview)
           |                 |                   |
           |         Markdown /// check          +--> Vector incubator
           |                 |                         (--add-modules)
           v                 v                   v
    Unit/integration      HTML/doclint        PoC/test/benchmark
           |                 |                   |
           +-------+---------+                   |
                   v                             v
             Release gates                 Not published by default
```

**This is a suggested model; not every team needs three separate CI systems.** A single CI pipeline can organize three **jobs/stages** with pinned toolchains. What matters is preventing experimental flags from **quietly leaking into** production builds simply because PoC tests share the source tree.

### 13.2. Java Version Test Matrix

| Job | Compiler/runtime | Representative input | Pass criteria |
|---|---|---|---|
| **Docs** | JDK 25 | `ReportStats.java` | `javadoc` generates HTML, `///` Markdown renders cleanly, zero link/tag errors. |
| **Final library API** | JDK 25 | `GathererOverview.java` | Window/prefix outputs match without needing `--enable-preview`. |
| **Bytecode tooling** | JDK 25 | `ClassFileOverview.java` + valid class | `ClassFile.of().parse` reads class accurately, identifies version, does not corrupt bytecode. |
| **Final language** | JDK 25 | `ModuleImportDemo`, `HelloModern`, `ConstructorValidation` | Compiles and runs without preview flags. |
| **Context API** | JDK 25 | `ScopedContextDemo` | Binding is revoked once the scope exits. |
| **Native/internal API audit** | JDK 25 | `jdeps`/`jdeprscan` on app JAR | Internal/deprecated references classified with remediation plans. |
| **Performance GC** | Production-equivalent JDK 25 | Realistic workload | Before/after p95/p99/CPU/heap/error rates recorded, not just total throughput. |
| **Preview language** | JDK 27 | `PrimitivePatternPreview.java` | Builds with JDK 27 preview, correct output, no mixed release binaries. |
| **Preview concurrency** | JDK 27 | `ScopedTasksPreview.java` | `fork/join/get/close` behave properly; cancellation/error tests if extended. |
| **Vector experiment** | JDK 27 + incubator module | SIMD benchmark | Scalar-equivalent correctness; benchmarked across multiple CPUs/sizes, no single-sample claims. |

### 13.3. Verifying Tool Versions Before Execution

```bash
java -version
javac -version
javadoc --version

# List available runtime modules, including incubator if distributed:
java --list-modules
```

**Do not infer from `JAVA_HOME` and skip `java -version`**: PATH, IDEs, test runners, or container entrypoints may pick a different JDK. For reproducible builds, pin **vendor/build**, dependency versions, flags, OS images, and commit references—not merely the major version.

### 13.4. Valuable Negative Tests

1. A JDK 25 build **without preview** still succeeds for all **finalized** sources.
2. JDK 27 preview primitive pattern code **cannot accidentally enter** an artifact targeting Java 25 runtime.
3. Dependencies/modules lacking `jdk.incubator.vector` must have a **fallback** or be **excluded from production configs**, avoiding sudden crashes.
4. `javadoc` catches links to nonexistent APIs or broken examples; use doclint and review output.
5. `ClassFile` parsing on malformed bytecode or unsupported versions **fails cleanly**, never ignoring exceptions and loading corrupt classes.
6. Custom/parallel gatherer pipelines include tests for ordering, empty input, short-circuiting, and resource usage where relevant.
7. Native/`Unsafe` usages are not "fixed" by silencing all warnings; audit the actual packaged application and libraries.
8. Removed GC options are caught at JVM startup rather than failing only in production.

### 13.5. When to Benchmark Performance

For Gatherers/Vector/ZGC, **benchmarks must be separated from functional unit tests**:

- **Representative inputs:** realistic data sizes, distributions, and user patterns.
- **Warm-up and multiple runs:** avoid concluding from a single cold start.
- **Resources:** CPU model, core count, memory, heap options, GC logs, JDK vendor/build.
- **Metrics:** p50/p95/p99 latency, throughput, allocations, RSS, GC pauses, backend errors.
- **Reproducibility:** record code, inputs, flags, configuration, and **measurement limitations**.

A Stream pipeline written more concisely with Gatherers is **not automatically faster** than an optimized loop. A SIMD program written with the Vector API is **not guaranteed to beat** scalar code on small workloads. Generational ZGC is **not the best choice for every heap**. Measure and explain.

## 14. Guided Practice Roadmap: From Java 23 to JDK 25/27

The goal of this exercise set is **not** to run every Java 23 preview feature on an old Java 23 machine. Instead, learners **recognize ideas at JDK 23**, use **final APIs where available**, and test **still-preview APIs** in isolated environments.

### Exercise A — Write and Publish Markdown Javadoc

**Input:** `ReportStats.java` from Section 4.

**Steps:**

1. Select **JDK 25 LTS**, verifying `java/javac/javadoc` come from the same JDK.
2. Compile `ReportStats.java` with `--release 25`, testing positive sums and invalid inputs.
3. Generate HTML using `javadoc -encoding UTF-8 -charset UTF-8 -d api-docs ReportStats.java`.
4. Open the HTML and inspect the `java.util.List` link, headings, code fences, bullet list, and `@param`/`@return`/`@throws`.
5. Intentionally break a Javadoc link in a scratch copy to observe doclint feedback; fix it before committing.

**Acceptance:** docs have valid Markdown structure and **do not enable preview**. You can explain why `///` is a **feature introduced as final in JDK 23**.

### Exercise B — Final Stream Gatherers from JDK 24

**Input:** stream `1,2,3,4,5,6,7` and `GathererOverview.java`.

**Tasks:**

1. Use `Gatherers.windowFixed(3)` to create groups.
2. Switch `windowFixed(3)` to `windowSliding(3)` and compare outputs.
3. Test empty input and input shorter than the window size.
4. Use `Gatherers.scan` to compute running totals and verify each step.
5. Write an equivalent simple loop version and compare readability and test coverage.

**Acceptance:** code runs on JDK 25 **without preview**; outputs are accurate; you can distinguish **intermediate gather** from **terminal collect**.

### Exercise C — Analyze Class Files with the Public API

**Input:** `ReportStats.class` and `ClassFileOverview.java`.

**Tasks:**

1. Compile a class with `--release 25`, reading its name, major version, and method count.
2. Recompile a Java 21-compatible class with `--release 21`; compare major versions.
3. Feed a corrupted bytecode file to the parser in a test environment and identify the exception.
4. Explain why you **should not rewrite a classfile** simply because it parsed, without understanding attributes and the verifier.

**Acceptance:** understand the differences among **source compatibility**, **binary classfile version**, and **runtime compatibility**. With a JDK 25 compiler, classfile version **65** targets Java 21 and **69** targets Java 25.

### Exercise D — Choosing Stable vs. Preview

A service has two requirements: classify an `int` by `byte` range and fan out to two backends.

- **Stable JDK 25 design:** use explicit range checks; use `ExecutorService`/`Future` and virtual threads (if appropriate) with custom cancellation/cleanup logic.
- **Preview JDK 27 PoC:** use `case byte b` and `StructuredTaskScope.open`, with the same test suite for success/error/timeout.

**Question:** if a public library must support multiple LTS versions, which approach do you pick and why? What costs arise if choosing preview? Do not decide solely by fewer lines of code while ignoring support policies.

### Exercise E — Vector and ZGC: Measuring Instead of Guessing

Choose a **reproducible workload**, such as adding two large integer arrays or processing batches in a service:

1. Build a correct **scalar baseline**.
2. Try the Vector API on JDK 27 if the team accepts incubating modules, noting `--add-modules jdk.incubator.vector`.
3. Compare at least two input sizes, with warm-up and repeated runs.
4. For the backend service, test G1 and ZGC on the same controlled workload/heap, measuring p95/p99, throughput, CPU, and RSS.
5. Do not use removed non-generational ZGC flags.

**Acceptance:** produce a quantitative report with environment details, rather than merely asserting "Java 23 boosts performance".

### Exercise F — Evaluating Existing Tools and Dependencies

Suppose an artifact contains `sun.misc.Unsafe`, a library using a private class-file parsing API, and a Java 22 `String Templates` document.

Categorize them:

| Dependency | Severity | Remediation |
|---|---|---|
| `sun.misc.Unsafe` memory-access methods | Deprecated for removal; upgrade risk | Locate call sites/dependencies; prefer versions with VarHandle/FFM/official support. |
| Bytecode parser relying on JDK internals | Breaks if JDK changes implementation | Evaluate the final Class-File API from JDK 24 or a maintained public library. |
| String Templates syntax | Preview withdrawn | Use supported string/templating/serialization APIs; do not attempt preview flags to restore it. |

**Acceptance:** avoid regressions from blind code deletion; establish a dependency upgrade and testing plan.

## 15. Review Questions and Key Terms

### 15.1. Self-Check Questions

1. On what date was Java 23 released? Is it LTS? Which LTS came after Java 21?
2. Why do **12 JEPs** not equate to **12 brand-new final APIs**?
3. Which feature was standardized **immediately in Java 23** and uses `///` syntax?
4. What preview number were `Stream Gatherers` and the `Class-File API` in Java 23? In which release did they become final?
5. Does `Gatherers.windowFixed(3)` turn a Stream into a distributed data processing system?
6. How does `ClassFile.of().parse` differ in risk from bytecode transformation?
7. In which JDK did `import module java.base;` become final? Does it replace `requires java.base;` in `module-info.java`?
8. What feature name did "implicitly declared classes" from Java 23 evolve into in Java 25?
9. Which package holds `IO.println` in Java 25? Why do preview-era `java.io.IO` tutorials need updating?
10. In which JDK did Flexible Constructor Bodies become final? Can you freely access `this` before `super(...)`?
11. What status did `ScopedValue` have in Java 23, and in which version did it become final?
12. Is Java 23's `StructuredTaskScope.ShutdownOnFailure` still the up-to-date idiom in JDK 27?
13. Are primitive type patterns final in JDK 27? Which compiler/runtime flags are needed?
14. Is the Vector API an **incubator** or a **preview** in JDK 27? How does module selection differ from `--enable-preview`?
15. Did Java 23 make ZGC the JVM-wide default collector? Does non-generational ZGC still exist in JDK 25?
16. Which kind of methods does JEP 471 advise developers to avoid? Name two replacement API groups.
17. Were String Templates released in JDK 23? Why shouldn't `STR` be taught as an active feature?
18. When compiling with `javac --release 25`, can a Java 21 runtime run classes using `Gatherers`?
19. Is `--enable-preview` needed for Javadoc Markdown on JDK 25?
20. Why can a team **upgrade directly from JDK 21 LTS to 25 LTS** without deploying JDK 22/23/24 step-by-step?
21. Is a single Vector API benchmark win sufficient justification to adopt it? Why or why not?
22. With Java 23 preview code, why must you **read the target JDK's JEPs/Javadoc** before moving to 27?
23. If `jdeps --jdk-internals` reports no `Unsafe`, are all dynamic dependencies guaranteed clean?
24. Why do `Structured Concurrency` and `ScopedValue`, though often paired, have **different stability statuses** on JDK 27?

### 15.2. Concise Answers

| Question | Key answer |
|---|---|
| 1–3 | **Sep 17, 2024**, Java 23 is non-LTS; Java 25 is LTS; **JEP 467 Javadoc Markdown** final in Java 23. |
| 4–6 | Gatherers/Class-File were both **second preview** in 23, **final in 24**; gather != distributed stream processing; parse != transform. |
| 7–10 | Module imports (**JEP 511**), compact sources (**JEP 512**), flexible constructor bodies (**JEP 513**) are all final in JDK 25; `java.lang.IO`; early construction restrictions still apply. |
| 11–12 | `ScopedValue` final in **JDK 25**; `StructuredTaskScope` **still preview in JDK 27**, with a different API than JDK 23. |
| 13–14 | Primitive patterns **preview JEP 532**, `--enable-preview`; Vector **incubator JEP 537**, `--add-modules jdk.incubator.vector`. |
| 15–17 | Only ZGC **generational mode became default when ZGC is chosen**; non-gen removed; `Unsafe` memory access deprecated; String Templates withdrawn before 23. |
| 18–20 | `--release` does not bundle a runtime; final Markdown needs no preview; you can upgrade **directly LTS → LTS** once tests/migrations pass. |
| 21–24 | Proper benchmarks, verifying static/dynamic dependencies, checking preview JEPs per release, and separating `ScopedValue` from `StructuredTaskScope` statuses are essential. |

### 15.3. Minimal Glossary

| Term | Meaning in this article |
|---|---|
| **Feature release** | A JDK released on the regular cadence, potentially containing final, preview, incubator, and runtime changes. |
| **LTS** | Long-Term Support: extended support lifecycle depending on vendor/contract, suited as a production baseline. |
| **JEP** | JDK Enhancement Proposal: proposal to enhance the JDK across language, API, tooling, runtime, or integrity. |
| **Final/Permanent** | Feature standardized in a release requiring no preview flag. |
| **Preview** | Experimental syntax/API requiring `--enable-preview` that may change in the next JDK. |
| **Incubator** | Experimental module/API (such as `jdk.incubator.vector`) without a guarantee of finalization. |
| **Javadoc doclet** | Component of the `javadoc` tool transforming documentation comments into outputs like HTML. |
| **Gatherer** | Component defining an intermediate operation for a Stream pipeline. |
| **Classfile** | `.class` bytecode format defined by the JVM Specification, carrying major/minor versions. |
| **JPMS** | Java Platform Module System: organizes modules/packages, readability, and exports/opens. |
| **Scoped binding** | Value bound to a dynamic call scope, automatically restored/revoked when the scope exits. |
| **Structured task lifecycle** | Subtasks spawned by a scope with an owner and managed join/close/cancellation. |
| **Garbage collector** | Component managing heap memory; chosen and tuned by workload and runtime. |
| **Deprecation for removal** | Signal that an API is slated for future removal; plan migration accordingly. |

**Memory tip:** attach **two labels** to each Java 23 idea: **"what was it in Java 23?"** and **"what is it on today's production JDK?"**. Never answer the second question solely from a JEP number or syntax found in an old blog post.

## 16. Official Sources for Verification and Further Study

### Java 23 Release and the Modern Java Roadmap

- [Oracle — JDK 23 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): September 17, 2024 release date, 12 JEPs, and runtime, tooling, and library changes.
- [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/): collection of enhancements in the JDK 23 release.
- [Oracle — Java 23 Language Changes by Release](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): preview rounds of primitive patterns, module imports, flexible constructors, implicit classes, and **String Templates being withdrawn from JDK 23**.
- [Oracle — Java 27 Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): final milestones for module imports, compact source files, flexible constructors, and primitive patterns status in JDK 27.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): concurrency/preview updates, **Vector API (Twelfth Incubator, JEP 537)**, and runtime improvements.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): distinguishing LTS/non-LTS support lifecycles; support schedules depend on vendor and terms.

### JEPs in Java 23 Itself

| JEP | OpenJDK Document | Why read it |
|---|---|---|
| **455** | [Primitive Types in Patterns, `instanceof`, and `switch` (Preview)](https://openjdk.org/jeps/455) | Starting point for primitive pattern preview syntax. |
| **466** | [Class-File API (Second Preview)](https://openjdk.org/jeps/466) | Design rationale for a public bytecode API. |
| **467** | [Markdown Documentation Comments](https://openjdk.org/jeps/467) | Standout finalized feature of Java 23; `///`. |
| **469** | [Vector API (Eighth Incubator)](https://openjdk.org/jeps/469) | SIMD, vector species, and incubating module details. |
| **471** | [Deprecate Memory-Access Methods in `sun.misc.Unsafe` for Removal](https://openjdk.org/jeps/471) | Strategy to reduce reliance on dangerous memory APIs. |
| **473** | [Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) | History of intermediate stream operations. |
| **474** | [ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) | Distinguishing generational mode from JVM-wide default GC selection. |
| **476** | [Module Import Declarations (Preview)](https://openjdk.org/jeps/476) | Concise module import syntax direction. |
| **477** | [Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) | Origin of compact source files. |
| **480** | [Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480) | Task-group lifecycles with error handling and cancellation. |
| **481** | [Scoped Values (Third Preview)](https://openjdk.org/jeps/481) | Safe context propagation over a dynamic scope. |
| **482** | [Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) | Early construction context and validation before `super`. |

### Post-Java 23 JEPs Establishing Current Status

- [JEP 484 — Class-File API](https://openjdk.org/jeps/484): **final in JDK 24**.
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): **final in JDK 24**.
- [JEP 490 — Remove the Non-Generational Mode of ZGC](https://openjdk.org/jeps/490): **JDK 24**, removes the old ZGC mode.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): **final in JDK 25**.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): **final in JDK 25**.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): **final in JDK 25**.
- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): **final in JDK 25**.
- [JEP 532 — Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://openjdk.org/jeps/532): **still preview in JDK 27**.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): **still preview in JDK 27**.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): **still incubator in JDK 27**.

### Javadoc, Standard Libraries, and Build Tooling — Java 25/27 Docs

- [Oracle — Markdown in Documentation Comments, JDK 25](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): `///` syntax, Markdown extensions, Javadoc tags/code fences, and errors.
- [Oracle — JavaDoc Documentation Comment Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): normative meaning of documentation comments in the standard doclet.
- [Oracle — Gatherers API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): `windowFixed`, `scan`, `fold`, `windowSliding`, `mapConcurrent` — **Since: 24** API.
- [Oracle — ClassFile API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html): `of`, `parse`, `transformClass`, `verify` — **Since: 24** API.
- [Oracle — Class-File API Package, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/package-summary.html): ClassModel/method/field/attribute structure and transformation limits.
- [Oracle — Compact Source Files and Instance Main Methods, JDK 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): final `void main()` syntax, `java.lang.IO`, automatic imports.
- [Oracle — Module Import Declarations, JDK 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): import rules, name resolution, and modules.
- [Oracle — Flexible Constructor Bodies, JDK 25](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): early construction restrictions.
- [Oracle — ScopedValue API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): binding/lifetime and `where`/`run`/`call`.
- [Oracle — Java 27 Language Updates](https://docs.oracle.com/en/java/javase/27/language/index.html): latest preview syntax for primitive patterns.
- [Oracle — StructuredTaskScope API, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`/`Joiner` and subtask management contract in current preview.
- [Oracle — Vector API, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html): JDK incubator module and SIMD rules.
- [Oracle — `javac` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--enable-preview`, and public API compatibility.
- [Oracle — `jdeps` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): `--jdk-internals`, dependency analysis before migration.
- [Oracle — `jdeprscan` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html): checking APIs deprecated for removal.

### Conclusion

**Java 23 is an influential evolutionary milestone, not the default production LTS choice as of late 2026.** Its immediate finalized highlight is **Javadoc Markdown**; many of its preview ideas became **final Stream Gatherers / Class-File API in JDK 24** and **final module imports, compact source, flexible constructors, and Scoped Values in JDK 25**. Meanwhile, **primitive patterns / Structured Concurrency remain preview**, the **Vector API remains incubator**, and **generational ZGC and moving off `sun.misc.Unsafe`** are operational/integrity shifts with lasting impact.

In modern Java development, **study Java 23 to understand the "why"**, but **build against stabilized versions and API contracts on your target JDK**, test preview/incubator technologies in isolation, and maintain a disciplined upgrade pipeline. The true value of a release lies not in "trying all 12 JEPs", but in **selecting the mature changes that solve real problems**.
