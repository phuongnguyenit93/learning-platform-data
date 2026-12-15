# Distinguishing Standard, Preview, and Incubator Features in Java 23 — Applying Them Properly on Current JDKs

> **Chapter:** Java 23 Orientation  
> **Module:** `JAVA_VERSION_JAVA23` — surveying the improvement directions introduced around Java 23 that remain valuable in modern Java, especially **Markdown Javadoc, tooling, libraries, and language evolution**; distinguishing stabilized features from evolving previews/incubators to use the right version.  
> **Reference date:** November 29, 2026. **Java 23** was released on **September 17, 2024** and is now a historical feature release, **not an LTS release, so it should not be chosen as the default new target**. Production examples in this lesson prioritize APIs **standardized in JDK 23, 24, or 25**; previews and incubators are presented only with their flags, conditions, limitations, and status updated as of **JDK 27 (GA Sep 15, 2026)**. Planned information for **JDK 28 (not yet GA at this time)** is clearly labeled and not treated as a released official API.

## 1. Objective: Understand Feature Status Before Writing Code

Reading the announcement "JDK 23 has 12 JEPs" easily leads to a misconception: that every JEP equals **a newly stabilized Java SE capability**. In reality, JDK 23 contains **8 preview features, 1 incubator, and 3 tooling/runtime/policy changes**. These items have different lifecycles, compilation rules, and compatibility guarantees.

After this lesson, readers should be able to do five things:

1. Distinguish **standard/final/permanent** from **preview**, **incubating API**, **deprecation/removal**, and **runtime default changes**.
2. Identify the exact **JEP and version**: whether JDK 23 introduced or re-previewed an idea; JDK 24/25/27 determine whether the API stayed the same.
3. Use the right `javac`/`java` options: production APIs need no flags; previews use `--enable-preview` with a release **matching the JDK**; incubators use `--add-modules jdk.incubator.vector`.
4. Assess **source/API/binary compatibility** risks, especially that preview class files are tightly bound to an exact Java version.
5. Make practical decisions: **what to adopt immediately** on supported JDKs, what to explore only in research, and what **not to start new work on** because it has been withdrawn or slated for removal.

Typical examples:

- **Markdown Documentation Comments** from [JEP 467](https://openjdk.org/jeps/467) is a **stable tooling capability since JDK 23** — no `--enable-preview` required.
- **Stream Gatherers** in JDK 23 was in **Second Preview** ([JEP 473](https://openjdk.org/jeps/473)), yet became **final in JDK 24** ([JEP 485](https://openjdk.org/jeps/485)) — use the **standard API** when writing new applications.
- **Vector API** remains in its **twelfth incubator in JDK 27** ([JEP 537](https://openjdk.org/jeps/537)), not a stable Java SE API, and is not enabled with `--enable-preview`.
- **Primitive Types in Patterns** still exists in JDK 27 as its fifth preview, yet **OpenJDK announced on November 11, 2026 that it will be withdrawn from JDK 28**. This is a prime example of why you should **never bet production code on a preview**.

## 2. Four Labels to Distinguish, Not Sorted by "New/Old"

| Category | Commitment | How to enable | Recommended action |
|---|---|---|---|
| **Final / standard / permanent** | Standard API or language feature carrying Java SE compatibility requirements starting from its final release; not exempt from implementation behavior differences. | Use directly on the **minimum JDK** supporting the feature. | Use in production when runtime and vendor support match. |
| **Preview (language/VM/API)** | Design, specification, and implementation are complete enough for feedback, yet **presence or stability is not guaranteed** in the next release. | `javac --enable-preview --release N ...` and `java --enable-preview ...`, both using **JDK N**. | Test in an isolated module with tests and a fallback plan; do not ship in public libraries requiring multi-JDK compatibility. |
| **Incubator API/module** | Experimental API packaged as a JDK **incubating module**, not a stable part of Java SE; may change or be removed. | `javac --add-modules jdk.incubator.vector ...` and `java --add-modules jdk.incubator.vector ...`. | Test with benchmarks, keep a scalar fallback, and lock JDK/toolchain versions. |
| **Runtime/tooling or stewardship change** | Does not necessarily add a new API. May be a GC policy, deprecation, tool change, or technical debt removal. | Depends on JDK/config/tool; may have **no** new enablement flags at all. | Read release notes, check defaults, and review migration risks. |

**Two additional labels often seen alongside them:**

- **Deprecated / deprecated for removal**: an older API still present in the release being discussed, yet warned against and scheduled for removal; **not a preview**. Example: `sun.misc.Unsafe` memory-access methods ([JEP 471](https://openjdk.org/jeps/471)).
- **Withdrawn/removed preview**: a feature once previewed that **did not continue** in later versions; even adding `--enable-preview` cannot make withdrawn syntax compile in those releases.

### 2.1. Selection Flowchart

```mermaid
flowchart TD
  A["Want to use a Java capability introduced in JDK 23"] --> B{"Final in target JDK?"}
  B -->|"Yes"| C["Use standard API/syntax + unit/integration tests"]
  B -->|"No"| D{"Is it preview?"}
  D -->|"Yes"| E["--enable-preview matching exact JDK; experiment only with fallback"]
  D -->|"No"| F{"Is it incubator?"}
  F -->|"Yes"| G["--add-modules incubator; benchmark + compatibility plan"]
  F -->|"No"| H["Read JEP: policy/runtime/deprecation/withdrawal"]
  E --> I["Check status in subsequent releases"]
  G --> I
  H --> I
  I --> J{"Withdrawn or no longer suitable?"}
  J -->|"Yes"| K["Do not start new deployments; switch to stable alternative"]
  J -->|"No"| L["Assess exact scope and JDK lifecycle"]
```

**A JEP marked "Closed / Delivered" does not mean the feature is final.** A preview or incubator JEP can be **successfully delivered** to JDK 23 and then continue previewing/incubating in JDK 24, 25, 26, and 27. To check the Java SE commitment, read the **JEP title, preview/incubator status in release notes, and the target version's API docs**.

## 3. Exact Overview of All 12 JEPs in JDK 23

Oracle confirms that JDK 23 shipped **12 JEPs, consisting of 8 previews and 1 incubator**. The table below separates their status **at JDK 23 launch** from **what should actually be used as of November 2026**.

| JDK 23 JEP | Change | Status **at JDK 23** | Status / usage guidance on current JDKs |
|---|---|---|---|
| **[455](https://openjdk.org/jeps/455)** | Primitive Types in Patterns, `instanceof`, `switch` | **1st Preview** | **JDK 27: 5th preview** ([JEP 532](https://openjdk.org/jeps/532)); **Nov 11, 2026 withdrawal from JDK 28 announced** — **do not start new code on it**. |
| **[466](https://openjdk.org/jeps/466)** | Class-File API | **Second Preview** | **Final since JDK 24** ([JEP 484](https://openjdk.org/jeps/484)); use standard `java.lang.classfile` for bytecode parsing/generation/transformation. |
| **[467](https://openjdk.org/jeps/467)** | Markdown Documentation Comments | **Final (tooling)** | **Stable since JDK 23**. Write `///` Javadoc Markdown with no preview flag needed. |
| **[469](https://openjdk.org/jeps/469)** | Vector API | **Eighth Incubator** | **JDK 27: Twelfth Incubator** ([JEP 537](https://openjdk.org/jeps/537)). Continue testing in `jdk.incubator.vector`; not yet Java SE standard. |
| **[471](https://openjdk.org/jeps/471)** | Deprecate memory-access methods of `sun.misc.Unsafe` | **Stewardship / deprecated for removal** | **JDK 24/JEP 498** adds runtime warnings; use standard `VarHandle` or FFM from JDK 22, never write new code on Unsafe. |
| **[473](https://openjdk.org/jeps/473)** | Stream Gatherers | **Second Preview** | **Final since JDK 24** ([JEP 485](https://openjdk.org/jeps/485)); use `Stream.gather` and `Gatherers` without preview flags. |
| **[474](https://openjdk.org/jeps/474)** | ZGC: Generational Mode by Default | **Implemented runtime change** | Generational ZGC is the current mode; **JDK 24/JEP 490** deleted non-generational ZGC. **JDK 27/JEP 523** makes G1 the default GC across all environments; select ZGC when backed by workload data. |
| **[476](https://openjdk.org/jeps/476)** | Module Import Declarations | **1st Preview** | **Final since JDK 25** ([JEP 511](https://openjdk.org/jeps/511)); `import module java.base;` is standard syntax on 25+. |
| **[477](https://openjdk.org/jeps/477)** | Implicitly Declared Classes and Instance Main Methods | **Third Preview** | **Final since JDK 25** under the name **Compact Source Files and Instance Main Methods** ([JEP 512](https://openjdk.org/jeps/512)); `IO` usage details changed compared to old previews. |
| **[480](https://openjdk.org/jeps/480)** | Structured Concurrency | **Third Preview** | **JDK 27: Seventh Preview** ([JEP 533](https://openjdk.org/jeps/533)); **JEP 543 is integrated for finalization in in-development JDK 28**, not yet a final API in GA 27. |
| **[481](https://openjdk.org/jeps/481)** | Scoped Values | **Third Preview** | **Final since JDK 25** ([JEP 506](https://openjdk.org/jeps/506)); use immutable dynamic-scope bindings via the standard API. |
| **[482](https://openjdk.org/jeps/482)** | Flexible Constructor Bodies | **Second Preview** | **Final since JDK 25** ([JEP 513](https://openjdk.org/jeps/513)); allows safe prologue before `super(...)`/`this(...)`. |

### 3.1. Grouping by Category at JDK 23 Release

<escape>**Preview (8):** 455, 466, 473, 476, 477, 480, 481, 482.</escape>

<escape>**Incubator (1):** 469.</escape>

<escape>**Non-preview/incubator (3):** 467 (Markdown Javadoc), 474 (ZGC runtime policy), and 471 (deprecation stewardship).</escape>

Do not call **JEP 471** a "new opt-in feature" or **JEP 474** a Java API to import. Likewise, do not count **String Templates** among the 12 JDK 23 JEPs: the draft re-preview [JEP 465](https://openjdk.org/jeps/465) was **withdrawn**, so JDK 23 **contains no String Templates preview**. This is a historical example showing that **preview status never guarantees finalization**.

## 4. Evolution Timeline to JDK 27 and Technical Decisions

```text
JDK 23 (09/2024): 8 previews + 1 incubator
   |
   +--> JDK 24 (03/2025)
   |      Class-File API FINAL (JEP 484)
   |      Stream Gatherers FINAL (JEP 485)
   |      ZGC generational-only (JEP 490)
   |      Primitive patterns still preview
   |
   +--> JDK 25 (09/2025, LTS)
   |      Scoped Values FINAL (JEP 506)
   |      Module Import Declarations FINAL (JEP 511)
   |      Compact Source Files / Instance Main FINAL (JEP 512)
   |      Flexible Constructor Bodies FINAL (JEP 513)
   |      Structured Concurrency still preview
   |
   +--> JDK 26 (03/2026): Vector API still incubator
   |
   +--> JDK 27 (09/2026, GA)
          Primitive Patterns FIFTH PREVIEW (JEP 532)
          Structured Concurrency SEVENTH PREVIEW (JEP 533)
          Vector API TWELFTH INCUBATOR (JEP 537)
          |
          +--> 11/11/2026: Primitive Patterns announced
                for withdrawal from JDK 28 (not yet GA).
          +--> In-development JDK 28: JEP 543 integrated
                for final Structured Concurrency, not yet
                counted as GA Java SE as of 29/11/2026.
```

**Two important milestones that are easy to confuse:**

- **Delivered JDK 23 JEP** does not mean the feature remains identical in JDK 27, because it may have **become final**, **changed API signatures**, or **been slated for withdrawal**.
- **JDK 28 EA/integrated** is not **Java SE 28 GA**. Future updates require checking JEP release status once 28 actually ships.

### 4.1. Learning and Adoption Priority Rules

| Goal | Priority in 2026 | Why |
|---|---|---|
| Write readable API docs in Markdown | **Use JEP 467** (JDK 23+). | Zero preview dependency. |
| Parse/generate class files for instrumentation/build tools | **Final Class-File API** (JDK 24+). | Avoids relying on JDK 23 preview APIs that may differ. |
| Batch/window/scan inside Streams | **Final Stream Gatherers** (JDK 24+). | Stable API eliminating stream workarounds. |
| Immutable context across virtual threads | **Final Scoped Values** (JDK 25+). | Proper replacement for scoped `ThreadLocal` use cases. |
| Module imports, constructor prologues, compact source files | **Final JDK 25+ syntax**. | No `--enable-preview` required with standard features. |
| Structured Concurrency | **Test JDK 27 preview per JEP 533** or use structured task patterns with existing `ExecutorService` where production forbids preview; watch finalization in JDK 28. | APIs across JDK 23/25/26 changed multiple times. |
| SIMD/vectorized compute | **Test JDK 27 Vector incubator**, benchmark real CPUs, keep scalar fallback. | No Java SE API guarantee; may change in later JDKs. |
| JDK 23–27 primitive patterns | **Do not write new code on this preview.** | Already announced for removal in JDK 28. |
| Extending native memory via `Unsafe` | **Do not use**; choose `VarHandle` and FFM. | Unsupported/deprecated for removal with runtime warnings. |

## 5. Official JDK 23 Example: Markdown Javadoc Without Preview

[JEP 467](https://openjdk.org/jeps/467) is the ideal example of a **new feature already final when JDK 23 shipped**. It extends the **`javadoc`** tool rather than adding Java expression syntax or turning into a runtime preview API.

File `Greeting.java`:

```java
import java.util.Objects;

/// A simple utility for generating greetings.
///
/// - Input is a **non-null** name.
/// - Output is prefixed with `Hello, `.
public final class Greeting {
    private Greeting() {}

    /// Builds a greeting with a validated name.
    ///
    /// @param name non-null name
    /// @return greeting string
    public static String hello(String name) {
        return "Hello, " + Objects.requireNonNull(name);
    }
}
```

**Current syntax:** Three slashes **`///`** at the start of adjacent lines form a *Markdown documentation comment*. You can use CommonMark and Javadoc tags like `@param`, `@return`, `{@link String}`; not every GitHub Flavored Markdown construct is guaranteed by the standard doclet.

Compile and generate HTML pages:

```bash
# JDK 23+ includes JEP 467. Do not pass --enable-preview.
javac Greeting.java
javadoc -d docs Greeting.java
```

**How to read this:** if `javadoc` produces docs with properly rendered lists and bold text, you have used the Markdown Javadoc tool. `javac` itself does not "turn Markdown into code"; it simply compiles Java. **No `--enable-preview` is required** for this capability on any JDK 23–27 release.

### 5.1. Documentation Review Checks

1. **Source compile PASS**: `///` comments never alter runtime behavior.
2. **Javadoc render PASS**: emphasis, lists, and Javadoc tags render properly.
3. **API Links**: `{@link java.util.Map}` links to the symbol; avoid fragile hand-written URLs that break on renaming.
4. **HTML safety**: when embedding HTML inside Markdown, never feed untrusted external content into the doclet unchecked.
5. **IDE/build tools**: use a JDK 23+ Javadoc toolchain rather than older tools that do not understand `///`.

An application **still targeting an older JDK** whose team wants modern Javadoc can build docs with a newer toolchain while keeping `javac --release` for the target bytecode. Verify **source language compatibility**; do not assume `///` bumps the class-file version if the rest of the code is unchanged.

## 6. JDK 23 Preview APIs Finalized in JDK 24: Stream Gatherers and Class-File API

### 6.1. Stream Gatherers

In JDK 23, [JEP 473](https://openjdk.org/jeps/473) was in **second preview**, so JDK 23 samples required preview flags back then. **Since JDK 24/JEP 485**, `Stream.gather(...)` and `Gatherers` are **final**. Modern guides should use the **standard JDK 24+ syntax**.

File `WindowedOrders.java`:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class WindowedOrders {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream
                .of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();
        System.out.println(batches);
    }
}
```

```bash
# JDK 24 and up; --enable-preview is NOT required.
javac --release 24 WindowedOrders.java
java WindowedOrders
```

Output:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

**Known limitations:** the last window may be smaller than the requested size, window lists are **unmodifiable**, and gatherers have specific state, short-circuit, and concurrency semantics. Never assume every stream gatherer runs infinitely in parallel or automatically enforces backpressure. When using `Gatherers.mapConcurrent(...)`, understand virtual threads, result ordering, and side effects. Read the **standard release's** API docs rather than a blog post using JDK 23 preview.

### 6.2. Class-File API

In JDK 23, [JEP 466](https://openjdk.org/jeps/466) was the **second preview** of the class-file parsing/generation/transformation API. **JDK 24/JEP 484** made `java.lang.classfile` a standard API—the right choice when building bytecode tooling for modern JDKs.

File `ClassFileVersionInspector.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public final class ClassFileVersionInspector {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFileVersionInspector <file.class>");
        }
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println("Class major: " + model.majorVersion());
        System.out.println("Class minor: " + model.minorVersion());
        System.out.println("Methods: " + model.methods().size());
    }
}
```

```bash
# Compile standard API on JDK 24+.
javac --release 24 ClassFileVersionInspector.java
javac --release 24 WindowedOrders.java
java ClassFileVersionInspector WindowedOrders.class
```

**Expected result:** class files compiled targeting Java 24 typically carry **major 68, minor 0**. When a class uses preview features stamped by `javac`, **minor 65535** carries special meaning (see Section 9). `ClassFile.of().parse(Path)` can fail on malformed classes or versions newer than the runtime; never parse class files from untrusted sources without bounding size and resources.

**Practical note:** no preview flags are needed for `java.lang.classfile` code **on JDK 24+**, yet do not assume the exact same code compiles on JDK 23 without preview. APIs may have shifted between preview and final, so migrate sources/tests before packaging tooling.

## 7. Four Java 23 Preview Features Standardized in JDK 25

JDK 25 exemplifies a release where **several previews completed their feedback cycles**. For a lesson on feature status, the key point is: *as of JDK 25 they are official features no longer needing `--enable-preview`* — though code written against **JDK 23's preview shape** might still need changes.

### 7.1. Module Import Declarations — Final Since JDK 25, JEP 511

In JDK 23, [JEP 476](https://openjdk.org/jeps/476) let developers trial `import module ...;` as a preview. As of [JDK 25/JEP 511](https://openjdk.org/jeps/511), the syntax is final.

File `ModuleImportDemo.java`:

```java
import module java.base;

public final class ModuleImportDemo {
    public static void main(String[] args) {
        Map<String, Integer> counts = Map.of("ok", 2, "error", 1);
        System.out.println(counts);
    }
}
```

```bash
# JDK 25+ — import module is final.
javac --release 25 ModuleImportDemo.java
java ModuleImportDemo
```

**Distinction:** `import module java.base;` is **syntax for importing type names into source scope**; it **does not replace** `requires java.base;` in JPMS `module-info.java` and does not grant `--add-opens` or `--enable-native-access`. This syntax can introduce type-name collisions: do not treat it as universally better than explicit imports in large libraries.

### 7.2. Compact Source Files and Instance Main Methods — Final Since JDK 25, JEP 512

[JEP 477](https://openjdk.org/jeps/477) was called **Implicitly Declared Classes and Instance Main Methods (Third Preview)** in JDK 23. Since [JDK 25/JEP 512](https://openjdk.org/jeps/512), its final form is **Compact Source Files and Instance Main Methods**. One notable change: class `IO` now lives in **`java.lang`**, and its static methods are **no longer implicitly imported** into compact source files as in older previews.

File `HelloCompact.java`:

```java
void main() {
    IO.println("Hello from Java 25+!");
}
```

```bash
# Source can be launched directly with JDK 25+.
java HelloCompact.java
```

**Do not reuse JDK 23 preview guides** telling you to call bare `println(...)` or expect `java.io.IO` as current practice. When larger apps require maintainability, packages/modules, dependencies, and testing, compact files remain a **useful option** for small programs and teaching rather than a mandate to convert every class.

### 7.3. Scoped Values — Final Since JDK 25, JEP 506

JDK 23/JEP 481 was the **Third Preview**. Since [JDK 25/JEP 506](https://openjdk.org/jeps/506), `ScopedValue` is a standard API for binding **immutable context** to a dynamic scope, helpful with virtual threads and request handling.

File `ScopedContextDemo.java`:

```java
public final class ScopedContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static void handle() {
        System.out.println("Request ID = " + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42").run(
                ScopedContextDemo::handle);
    }
}
```

```bash
javac --release 25 ScopedContextDemo.java
java ScopedContextDemo
```

Output:

```text
Request ID = req-42
```

**Scope and access:** outside a binding, calling `get()` does not yield a default value; use `isBound()` or an explicit fallback. Do not treat `ScopedValue` as mutable shared storage replacing every `ThreadLocal` use case; propagating context across threads/concurrency must maintain proper scope inheritance and lifetimes.

### 7.4. Flexible Constructor Bodies — Final Since JDK 25, JEP 513

JDK 23/JEP 482 was the **Second Preview**. Since [JDK 25/JEP 513](https://openjdk.org/jeps/513), constructors may execute **safe statements** before `super(...)` or `this(...)`, obeying the rule **against accessing the under-construction instance in the early construction context**.

File `ConstructorValidation.java`:

```java
class Base {
    Base(int size) {
        System.out.println("Created base size=" + size);
    }
}

public final class ConstructorValidation extends Base {
    ConstructorValidation(int size) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be > 0");
        }
        super(size);
    }

    public static void main(String[] args) {
        new ConstructorValidation(3);
    }
}
```

```bash
javac --release 25 ConstructorValidation.java
java ConstructorValidation
```

**Safety conditions:** statements before `super(...)` here only check **parameters**, without using `this` or calling instance methods. This does not permit arbitrary logic on an uninitialized object; the JLS sets strict rules on the early construction context. Never copy JDK 22–24 preview guides if syntax or code differs from the final spec.

## 8. Actual Previews Remaining in JDK 27: Structured Concurrency and Evolutionary Lifecycles

[JEP 480](https://openjdk.org/jeps/480) was the **Third Preview** of Structured Concurrency in JDK 23. This feature went through many rounds:

| JDK | JEP | Status |
|---|---|---|
| 23 | [480](https://openjdk.org/jeps/480) | Third Preview |
| 24 | [499](https://openjdk.org/jeps/499) | Fourth Preview |
| 25 | [505](https://openjdk.org/jeps/505) | Fifth Preview |
| 26 | [525](https://openjdk.org/jeps/525) | Sixth Preview |
| 27 | [533](https://openjdk.org/jeps/533) | **Seventh Preview**; current GA version. |
| 28 (in development) | [543](https://openjdk.org/jeps/543) | **Integrated** for **final API**; **JDK 28 not yet GA** as of 29/11/2026. |

**A JDK 27 API example** demonstrates how preview is enabled. Do not use JDK 23 APIs such as `StructuredTaskScope.ShutdownOnFailure` in current code: the API was redesigned in subsequent previews.

File `StructuredPreview27.java`:

```java
import java.util.concurrent.StructuredTaskScope;

public final class StructuredPreview27 {
    public static void main(String[] args) throws Exception {
        try (var scope = StructuredTaskScope.<String>open()) {
            var first = scope.fork(() -> "hello");
            var second = scope.fork(() -> "world");
            scope.join();  // default: every subtask must succeed
            System.out.println(first.get() + " " + second.get());
        }
    }
}
```

```bash
# JDK 27 only; compiler/runtime share the same release.
javac --enable-preview --release 27 \
  -Xlint:preview StructuredPreview27.java
java --enable-preview StructuredPreview27
```

**Expected output:** `hello world`; the program uses a **JDK 27** preview API and requires flags in both steps. In real code, if a task fails, `join()` can throw `ExecutionException`; cancellation/interruptibility, timeouts, and structured lifetimes must be tested. This snippet is an **isolated preview demo**, not something that compiles on JDK 23 or a guarantee the API stays unchanged in every future release.

**Production guidance:** if your organization disallows previews, use **standard `ExecutorService`/virtual threads** with explicit cancellation/timeout management, then evaluate the final JDK 28 API **once GA actually ships and vendors support it**. On JDK 27, do not label Structured Concurrency a standard API even though JEP 543 has been integrated on the 28 development branch.

### 8.1. Do Not Misread "Seventh Preview"

The number of preview rounds **does not guarantee** finalization in the very next release. Multiple previews indicate the design continues to be refined; each release may change signatures, the exception model, or execution semantics. For instance, JDK 27 introduces generic exception type parameters `StructuredTaskScope<T,R,R_X>`, differing from JDK 26. **Always compile and test against the target JDK's API** rather than changing only `--release`.

## 9. How Are Previews Enabled and Versioned?

### 9.1. Commands for JDK 23 and JDK 27 Are Separate Workflows

```bash
# HISTORICAL SYNTAX PATTERN to test JDK 23 preview:
# must run on JDK 23 itself, not recommended for new deployments:
javac --enable-preview --release 23 -Xlint:preview Example23.java
java --enable-preview Example23

# CURRENT PATTERN for source using JDK 27 preview:
javac --enable-preview --release 27 -Xlint:preview Example27.java
java --enable-preview Example27
```

**Do not run the first two commands on a nonexistent placeholder `Example23.java`**; that is an **option pattern**, whereas `StructuredPreview27.java` in Section 8 is an example with **complete source**. The matching JDK must be installed.

- `javac --enable-preview --release N` must run with compiler **JDK N**; never run JDK 27's compiler asking for `--release 23 --enable-preview` expecting JDK 23 preview semantics.
- `java --enable-preview` runs on JVM **JDK N** to load classes compiled with N's preview features.
- `-Xlint:preview` surfaces where source references preview APIs/constructs; `-Werror` can block warnings on production modules if build config is carefully set up.
- `--enable-preview` **does not allow selecting a single preview feature** in a release; it enables all preview features offered by that release.
- Once a feature is **final** as of JDK 24 or 25, **do not pass unneeded preview flags** for code using only standard APIs.

### 9.2. Class-File Major/Minor: What Decides Runtime Compatibility

When a class **depends on preview features** of Java N, the Java Virtual Machine Specification states:

- **Major version** corresponds to Java N.
- **Minor version = 65535** indicates the class file depends on preview features of **exact release N**.
- A JVM of another release **must not** load preview classes of N, **even with `--enable-preview`** enabled on that other version.

| Java | Class major | Regular class | Preview-dependent class |
|---|---:|---|---|
| 23 | **67** | `67.0` | `67.65535` |
| 24 | **68** | `68.0` | `68.65535` |
| 25 | **69** | `69.0` | `69.65535` |
| 26 | **70** | `70.0` | `70.65535` |
| 27 | **71** | `71.0` | `71.65535` |

Try this with `StructuredPreview27.java`:

```bash
javac --enable-preview --release 27 StructuredPreview27.java
javap -v StructuredPreview27.class | grep -E 'major version|minor version'
```

For a class relying on JDK 27 preview features, expect **major 71 / minor 65535**. However, **not every source compiled with `--enable-preview` necessarily carries minor 65535**: the JVM/class-file spec and compiler decisions depend on whether the class actually *participates in* preview features.

**Why is this risky?** A library shipping `.class` files tied to Java 23 preview **cannot** be treated as Java 27-ready simply by adding `--enable-preview` on JVM 27 startup. You must **port the source to current APIs/syntax, recompile, and retest**; if the feature was withdrawn, you **must change the design**.

### 9.3. Practical Warning from the Withdrawal of Primitive Patterns

[JEP 455](https://openjdk.org/jeps/455) previewed in JDK 23 and continued through JDK 24/25/26/27, yet an [Inside.java post on Nov 11, 2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) announced that the design team is **stopping development** and **will drop the feature from JDK 28**. The original [amber-spec-experts](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/) thread explains a different direction called **Constant Patterns** under development; **Constant Patterns cannot be treated as a standard JDK 27 feature**.

**Separating present from future:**

- **Present (JDK 27 GA):** [JEP 532](https://openjdk.org/jeps/532) still lists Primitive Types in Patterns (Fifth Preview).
- **Announced decision:** withdraw this preview from in-development **JDK 28**.
- **Recommendation:** do not write new code with it; migrate existing preview code to **range checks, explicit conversions, and stable traditional `switch`/reference pattern matching**, then test against upcoming builds/target JDKs.

**Stable Java 17+** code example instead of relying on preview primitive patterns:

```java
public final class SafeByteRange {
    static boolean fitsByte(int value) {
        return value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE;
    }

    static byte checkedCast(int value) {
        if (!fitsByte(value)) {
            throw new IllegalArgumentException("Out of byte range: " + value);
        }
        return (byte) value;
    }

    public static void main(String[] args) {
        System.out.println(checkedCast(42));
    }
}
```

```bash
# Neither --enable-preview nor Vector incubator needed.
javac --release 17 SafeByteRange.java
java SafeByteRange
```

**Principle:** the stable option here does not replicate all ergonomics of primitive patterns, yet it **preserves safe conversion semantics** without tying a production module to a feature about to be withdrawn.

## 10. Incubator: The Vector API Is Not Preview and Uses a Different Flag

JDK 23 carried [JEP 469](https://openjdk.org/jeps/469) **Vector API (Eighth Incubator)**. By JDK 27, [JEP 537](https://openjdk.org/jeps/537) remains the **Twelfth Incubator**, in module **`jdk.incubator.vector`**.

**An incubating module:**

- **Is not a Java SE standard API**. Package/module names and APIs can change in the next release.
- May **not be resolved automatically** on the classpath or module-path; testing it requires adding the module at compile time and runtime.
- **Does not** use `--enable-preview` to enable the Vector API; use `--add-modules jdk.incubator.vector` on the relevant commands.
- Typically prints an **incubating module warning** even when the program works; this warning differs from a preview warning.
- SIMD performance depends on CPU ISA, JIT, vector species, data size, and overhead. **Vectorized operations are never guaranteed to beat scalar code.**

### 10.1. Simple Vectorized Code with a Scalar Tail

File `VectorSum27.java`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public final class VectorSum27 {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static int sum(int[] values) {
        int sum = 0;
        int i = 0;
        int bound = SPECIES.loopBound(values.length);

        for (; i < bound; i += SPECIES.length()) {
            IntVector v = IntVector.fromArray(SPECIES, values, i);
            sum += v.reduceLanes(VectorOperators.ADD);
        }
        for (; i < values.length; i++) {
            sum += values[i];
        }
        return sum;
    }

    public static void main(String[] args) {
        int[] values = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        System.out.println(sum(values));
    }
}
```

Commands **on JDK 27 with the incubator module**:

```bash
javac --add-modules jdk.incubator.vector VectorSum27.java
java --add-modules jdk.incubator.vector VectorSum27
```

Output:

```text
45
```

**What to verify:** for empty arrays, arrays smaller than the vector species, or lengths not divisible by species length, the scalar tail loop must produce exact results. The demo adds `int` values, so overflow semantics match standard `int` addition; for floating-point reductions, ordering/rounding differences can alter results when vectorized. **Benchmark on target CPUs against a scalar path** before adopting in high-throughput workloads.

### 10.2. A Named Module with an Incubating Dependency

Under JPMS, to use an incubator from a named module, `module-info.java` needs:

```java
module com.example.simd {
    requires jdk.incubator.vector;
}
```

When building a modular project, make sure the toolchain sees `jdk.incubator.vector` (adding `--add-modules jdk.incubator.vector` where needed) and run integration tests on the **exact target JDK vendor/build**. The `module-info.java` snippet here merely illustrates dependency declaration and **cannot run standalone** without application packages/classes; a self-contained compilable example appears in Section 10.1.

If publishing a library that uses the Vector API, do not force an incubating module as a mandatory dependency on consumers needing stable/multi-JDK Java SE. Consider **optional modules, runtime feature detection, or scalar fallbacks** backed by measured gains.

### 10.3. Quick Comparison of the Three CLI Modes

```bash
# STANDARD (JDK 24+): Stream Gatherers / Class-File API
javac --release 24 WindowedOrders.java
java WindowedOrders

# PREVIEW (JDK 27): Structured Concurrency JEP 533
javac --release 27 --enable-preview StructuredPreview27.java
java --enable-preview StructuredPreview27

# INCUBATOR (JDK 27): Vector API JEP 537
javac --add-modules jdk.incubator.vector VectorSum27.java
java --add-modules jdk.incubator.vector VectorSum27
```

**Never swap these two flag sets:** passing `--enable-preview` will not fix a missing incubator module; passing `--add-modules jdk.incubator.vector` will not authorize a JDK 27 preview API. If an app uses **both**, configure both sets and test thoroughly on the matching JDK.

## 11. Runtime and Stewardship JEPs: Do Not Confuse Them with APIs

### 11.1. JEP 474 — Generational ZGC Default When Using ZGC

**JDK 23/JEP 474** made **generational mode** the default behavior **when ZGC is selected**, which does not mean ZGC became the default GC **for all Java 23 applications**. As of **JDK 24/JEP 490**, non-generational ZGC mode was removed; do not follow old guides advising switching back to non-generational mode. Moreover, **JDK 27/JEP 523** sets **G1 as the default GC across all environments**.

| Statement | True or false? | Explanation |
|---|---|---|
| "JDK 23 enables generational ZGC by default **if ZGC is selected**." | True. | JEP 474 governs ZGC's mode, not the JVM-wide default collector. |
| "In JDK 27, all applications default to ZGC." | False. | JEP 523: **G1** is selected by default across all environments. |
| "Since JDK 24, non-generational ZGC can be re-enabled with a flag." | False. | JEP 490 removed that mode. |
| "ZGC no longer exists in Java 27." | False. | ZGC remains selectable depending on workload and JVM config. |

Example **diagnosing actual collector selection**, requiring neither preview nor incubator:

```bash
# JDK 27: inspect the GC chosen without forcing flags.
java -Xlog:gc=info -version

# Explicitly choose ZGC for testing on a supporting JVM.
java -XX:+UseZGC -Xlog:gc=info -version

# For real apps, use GC logs/JFR and representative workloads.
java -XX:+UseZGC -Xlog:gc*:file=gc.log:uptime,level,tags -jar app.jar
```

Never treat `java -version` as a **GC benchmark**; it checks only VM options and collector selection. In production, choose G1 vs. ZGC based on **heap, pauses, throughput, CPU, allocation rate, and SLOs**, never on a JEP's "newness".

### 11.2. JEP 471 — Deprecation of `sun.misc.Unsafe` Memory Access

**JEP 471** is a **stewardship** change: it deprecates for removal unsupported memory-access methods of `sun.misc.Unsafe` in JDK 23. Starting in **JDK 24/JEP 498**, the runtime warns when these methods are called; **JDK 27** retains the `warn/debug/deny/allow` modes, defaulting to warnings. Do not state "JDK 27 deleted the entire `Unsafe` class" when that has not happened.

| Need previously met with Unsafe | Current standard direction |
|---|---|
| Atomic field updates, CAS | `VarHandle` ([JEP 193](https://openjdk.org/jeps/193)) or `java.util.concurrent.atomic`. |
| Managing native off-heap memory | FFM `Arena`, `MemorySegment`, `ValueLayout` ([JEP 454](https://openjdk.org/jeps/454), standard since JDK 22). |
| Raw field/array offset manipulation | Use Java APIs, `VarHandle`, and supported collections. |
| Third-party library using Unsafe | Upgrade to a version supporting current JDKs, keeping integration/performance regression tests. |

To **audit application compatibility** (in staging/CI only where permitted):

```bash
# Identify classes/JARs referencing JDK internal APIs.
jdeps --jdk-internals --class-path "lib/*" app.jar

# Test a stricter policy for deprecated memory-access methods:
java --sun-misc-unsafe-memory-access=deny -jar app.jar
```

**Do not blindly set `allow` to hide warnings long-term.** `deny` can cause some paths to throw `UnsupportedOperationException`; thorough testing requires exercising **relevant flows**, not just application startup. Remember `jdeps` is static analysis and will not catch every call site via reflection or generated bytecode.

### 11.3. A Stable Example Replacing Unsafe with VarHandle

File `AtomicCounter.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class AtomicCounter {
    private volatile int value;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(AtomicCounter.class, "value", int.class);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    int incrementAndGet() {
        return ((int) VALUE.getAndAdd(this, 1)) + 1;
    }

    public static void main(String[] args) {
        var counter = new AtomicCounter();
        System.out.println(counter.incrementAndGet());
        System.out.println(counter.incrementAndGet());
    }
}
```

```bash
# VarHandle has been standard since JDK 9; demo compiles on JDK 17+.
javac --release 17 AtomicCounter.java
java AtomicCounter
```

Output:

```text
1
2
```

Do not replace atomic `getAndAdd` with a non-atomic `get()`/`set()` pair during migration; verify **visibility, happens-before, contention, and thread safety** to preserve original guarantees.

## 12. Compatibility Layers to Verify Separately

Calling a feature "final" does not mean **every** artifact or deployment using it runs on **every** Java version.

| Layer | Question | Example |
|---|---|---|
| **Language syntax** | Does the compiler recognize the keyword/construct? | `import module ...` final in JDK 25: JDK 23 needed preview; JDK 24/25 semantics may differ. |
| **Java SE API availability** | In which JDK was the class/method introduced? | `Stream.gather` exists only since final JDK 24; `ScopedValue` final since JDK 25. |
| **Class-file version** | Does the JVM support the class's major version? | Java 23 class major **67**, Java 27 major **71**. |
| **Preview marker** | Is minor version 65535, and does the JVM match Java N + preview flags? | `67.65535` will **not** load on JVM 27. |
| **Module graph** | Are incubator/named modules resolved? | `jdk.incubator.vector` needs module flags at compile and runtime. |
| **Source/binary compatibility** | Did package/type/method change upon finalization? | JDK 23 implicit classes → JDK 25 compact files / `IO` differed. |
| **Runtime/tool behavior** | Did GC, native, TLS, JIT, or Javadoc policies change? | JDK 23 ZGC generational default, JDK 27 G1 default; Javadoc `///` is stable. |
| **Vendor support** | Are CPU/OS/security-update lifecycles valid? | JDK 23 feature release is not a default long-term support choice. |

### 12.1. Non-Preview vs. Preview Errors

| Symptom | Common cause | How to distinguish |
|---|---|---|
| `UnsupportedClassVersionError` | Runtime is too old for the class major version. | `javap -v`, `java --version`, `javac --release` target. |
| `Preview features are not enabled` or preview minor mismatch | Preview not enabled for matching JDK, or class relies on another release's preview. | `--enable-preview` on both compiler/runtime, check major/minor, **recompile** on target JDK. |
| `package jdk.incubator.vector is not visible` | Incubating module not added/resolved. | `--add-modules jdk.incubator.vector`, module graph. |
| Warning `using incubating module(s)` | Incubator module is active (expected behavior). | Not a compile failure; evaluate support policy. |
| Cannot find `java.lang.classfile` on JDK 23 without preview | API was preview back then, not final. | Use JDK 24+ final Class-File API. |
| `cannot find symbol: IO` in old preview code after upgrading JDK | Import/namespace changed upon finalization. | Use `java.lang.IO` and `IO.println(...)` per JDK 25+. |
| `SecurityException` / native access warnings | JVM security policy changed, **unrelated** directly to previews. | Read JDK migration/release notes and dedicated flags. |

### 12.2. How to Read Oracle/OpenJDK Docs Without Misinterpreting

A 2024 blog post might state "available in JDK 23" without mentioning **preview**. Verification steps:

1. Find the **JEP number** and **feature name** in [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html).
2. Read the JEP title: `(Preview)`, `(Second Preview)`, `(Eighth Incubator)`, `Deprecated for Removal`, or no qualifier.
3. Read the **release notes and API docs for your target JDK** (e.g., Java SE 27) instead of defaulting to Java 23 docs.
4. For preview features, check the **next-round JEP** and latest **withdrawal/finalization** announcements—especially Primitive Patterns as of Nov 2026.
5. Check packages/modules, annotations, or **PREVIEW** badges in API docs; if **incubator**, inspect modules and `--add-modules`.
6. Cross-check **minimum JDK, compiler flags, runtime flags, class file version**, and build tool plugins.
7. Run **automated tests on the target JDK** and archive results; never guess from an IDE's version string.

## 13. CI/CD: Isolating Stable Builds from Preview/Incubator Experiments

An organization can explore Java's evolving directions **without letting production applications depend on previews**. Separate modules and build matrices:

```mermaid
flowchart TD
  A["Source repository"] --> B["Stable module (final Java SE APIs)"]
  A --> C["Preview experiments (exact JDK N)"]
  A --> D["Incubator/vector experiments"]
  B --> E["CI: --release 25, no preview/incubator flags"]
  C --> F["CI: --release 27 --enable-preview"]
  D --> G["CI: --add-modules jdk.incubator.vector"]
  E --> H["Production artifact & regression tests"]
  F --> I["Report + feedback, not shipped in public API"]
  G --> J["SIMD benchmark + scalar fallback"]
```

### 13.1. Suggested Policy for Production Modules

1. **Declare minimum Java SE:** code using Gatherers/Class-File API requires at least **JDK 24**; code using Scoped Values / module imports / compact source / flexible constructors requires at least **JDK 25**.
2. **Never enable preview flags in main production artifacts** if using only finalized features. CI should catch unintended preview class files.
3. **Avoid mandatory incubator dependencies** in public libraries supporting multiple JDKs; optional module paths or abstractions are cleaner.
4. **Record SHA-256 hashes of runtimes/JARs**, compiler versions, `javac --release` targets, and plugin versions, especially for multi-release JARs and bytecode instrumentation.
5. **Negative tests:** a stable module must not silently depend on `--enable-preview`; an experimental module must fail meaningfully when required flags are omitted.
6. **Never rely on withdrawn features:** preview String Templates are absent from JDK 23, and Primitive Patterns have an announced withdrawal.

### 13.2. Minimum Test Matrix

| Job | Compiler/runtime | Primary command | Purpose |
|---|---|---|---|
| **Stable Javadoc** | JDK 23+ | `javadoc -d docs Greeting.java` | Verify JEP 467 works without preview. |
| **Stable API 24** | JDK 24/25/27 | `javac --release 24 WindowedOrders.java` | Final Gatherers API needs no flags. |
| **Stable Class-File** | JDK 24/25/27 | `javac --release 24 ClassFileVersionInspector.java` | Standard tooling inspects `.class` files. |
| **Stable API 25** | JDK 25/27 | `javac --release 25 ScopedContextDemo.java` | ScopedValue is final. |
| **Stable language 25** | JDK 25/27 | `javac --release 25 ModuleImportDemo.java` | Module import is final. |
| **Preview JDK 27** | **JDK 27** | `javac --release 27 --enable-preview StructuredPreview27.java` | Verify seventh preview API, strictly experimental. |
| **Vector incubator JDK 27** | **JDK 27** | `javac --add-modules jdk.incubator.vector VectorSum27.java` | SIMD module and scalar parity. |
| **Deprecation scan** | Target JDK tools | `jdeps --jdk-internals` / `jdeprscan --for-removal` | Eliminate Unsafe/legacy APIs without relying on previews. |

A build server running JDK 27 with `javac --release 24` **does not** "enable Java 24 preview features". `--release` sets the source/API/class-file target, whereas preview **requires the compiler/runtime of the exact preview release**. Despite similar flags, distinguish the semantics clearly.

### 13.3. Using `jdeps`, `javap`, `jdeprscan`

```bash
# Run on artifacts you built yourself, using a supporting JDK.
jdeps --jdk-internals myapp.jar
jdeprscan --for-removal --release 27 myapp.jar

# Check whether a class file carries a preview marker.
javap -v -classpath . StructuredPreview27 |
  grep -E 'major version|minor version'
```

**Scope:** `jdeps` checks static links, and `jdeprscan` detects deprecated Java SE APIs within its supported scope. Neither is an automatic scanner finding every preview language construct or every path invoked via reflection, `ServiceLoader`, or generated bytecode. To verify preview markers, check **class major/minor**; to verify runtime behavior, **run tests on the target JDK**.

On Windows PowerShell, the inspection step can use:

```powershell
javap -v -classpath . StructuredPreview27 |
  Select-String -Pattern 'major version|minor version'
```

These commands **assume the artifact already exists** and should not be mistaken for automatic packaging steps.

## 14. Decision Workflow Before Adopting a JEP

A short assessment card prevents teams from confusing "new" with "stable".

| Field | Answer to record |
|---|---|
| **Feature/JEP** | Name, JEP number, JDK of first preview/incubation/finalization. |
| **Status on target JDK** | Standard, which preview round, which incubator round, deprecated/withdrawn. |
| **Release/JVM** | Exact supported JDK vendor/build + OS/architecture. |
| **Minimum Java SE** | First **final** release if on the stable path, or experimental preview/incubator release. |
| **Compiler/runtime options** | `--release`, `--enable-preview`, `--add-modules`, module graph, specific flags. |
| **Compatibility risks** | Source/API signatures, binary preview minor version, reflection/framework support, library ABI. |
| **Alternative** | Stable API/idiom if the preview/incubator changes or is removed. |
| **Testing** | Compile, runtime, negative tests, and workload performance/security tests. |
| **Owner and deadline** | Who tracks JEP/JDK updates, and when to revisit final/withdrawal migration. |

**Sample assessment card:**

```text
Feature          : Primitive Types in Patterns, instanceof, switch
Origin           : JDK 23 / JEP 455 first preview
As-of JDK 27     : JEP 532 fifth preview
New official news: Nov 11 2026, withdrawal from JDK 28 announced
Production usage : NOT RECOMMENDED
Stable alternative: range check + checked conversions + stable switch
CI action        : detect preview class files/source, port away before JDK 28
Owner            : application language/platform team
```

The crucial point is that **"a feature's status" is not an immutable property frozen in 2024 documentation**. Every new JDK release can revise decisions; by Nov 2026 there is concrete evidence around Primitive Patterns.

## 15. Application Scenarios with Different Decisions

### 15.1. SDK / Documentation Team

**Context:** an SDK publishes Javadoc for public APIs needing clear docs, while the library itself must still run on Java 17–21.

**Reasonable decision:** use **JEP 467 Markdown Javadoc** with a JDK 23+ doc toolchain; keep `javac --release 17` for runtime bytecode provided Java source and APIs stay compatible. Because `///` documentation comments are not a preview language feature, no preview class files are produced.

**Checks:** HTML rendering, links, Markdown tables/headings, and custom doclets/plugins; never assume every third-party doclet supports `///` just because the standard doclet does.

### 15.2. Order Processing Service Needing Windowing

**Context:** the team originally wrote JDK 23 Gatherers preview code, but now targets runtime 25.

**Reasonable decision:** update to the **standard JEP 485 API** on JDK 24+, drop preview flags, and run regression tests on window sizes, stream ordering, null/empty streams, and memory footprint.

**Checks:** if using custom gatherers, inspect `Gatherer.Integrator`/`Downstream.push(...)` and short-circuit semantics of the **final** API; do not assume a preview integrator still compiles unchanged on 27.

### 15.3. Bytecode Framework Requiring Instrumentation

**Context:** a framework builds class files internally, originally modeled after Java 23 JEP 466 preview.

**Reasonable decision:** adopt the **standard Class-File API** from JDK 24. Build tests for classfile roundtrip/verification, module access, bytecode versions, stack maps, and transforms; cross-check against ASM/Byte Buddy where applicable.

**Checks:** do not stop at compiling; test `verify`, class loading, exception tables, generic annotations, code models, and dependency class-file versions.

### 15.4. Backend Concurrency with Virtual Threads

**Context:** a team wants Structured Concurrency, Scoped Values, and virtual threads.

**Reasonable decision:** use **standard JDK 25+ Scoped Values** for one-way immutable context, noting **Structured Concurrency in JDK 27 remains preview**. If production forbids previews, use stable executors/virtual threads with an explicit cancellation strategy. Once JDK 28 GA arrives, evaluate final JEP 543 after vendor support lands.

**Checks:** cancellation, interrupts, timeouts, owner thread checks, try-with-resources, ThreadLocal/scoped propagation, and shutdown error handling.

### 15.5. SIMD Computation Optimization Team

**Context:** an image/signal/ML team wants higher throughput via the Vector API.

**Reasonable decision:** isolate an experimental module with a **scalar fallback**, use `jdk.incubator.vector` on JDK 27, and measure on real CPUs; never force an incubator as a mandatory dependency on all customer runtimes.

**Checks:** tiny/large arrays, tail lanes, overflow/NaN, varying species, x64/AArch64, JIT warm-up, p95 throughput, and fallback behavior when the module is absent.

## 16. Pre-Pull-Request Checklist

```text
[ ] Looked up JEP numbers and statuses in JDK 23 release notes.
[ ] Re-verified statuses on the target JDK (at least JDK 24/25/27).
[ ] Distinguished preview, incubator, standard, and deprecation/runtime policies.
[ ] JDK 23: did not count String Templates as a delivered JEP.
[ ] Verified JEP 467 Markdown Javadoc has been final since JDK 23.
[ ] Gatherers / Class-File API use final JDK 24+, without old preview flags.
[ ] Module imports / compact source / ScopedValue / constructors use final JDK 25+.
[ ] JDK 23 StructuredTaskScope.ShutdownOnFailure code is not reused blindly on JDK 27.
[ ] JDK 27 Structured Concurrency treated as seventh preview; JDK 28 is not yet GA.
[ ] Primitive Patterns withdrawal from JDK 28 noted; no new code written on it.
[ ] JDK 27 Vector API treated as twelfth incubator; not called Java SE standard.
[ ] Did not swap --enable-preview and --add-modules jdk.incubator.vector.
[ ] Compiler and runtime match release N if classes depend on preview N.
[ ] Inspected class major/minor; no preview-dependent classes shipped across wrong versions.
[ ] JDK 23 generational ZGC default not mistaken for JDK 27 ZGC global default.
[ ] JDK 23 deprecated Unsafe memory access -> migrated to VarHandle/FFM.
[ ] Stable code does not accidentally depend on previews/incubators.
[ ] Unit/integration/negative tests executed on actual OS, vendor JDK, and builds.
[ ] Fallback/owner/deadline assigned for every incubator/preview experiment.
[ ] Not relying on JDK 23 artifacts for new long-term production releases.
```

## 17. Comprehension Exercises

**Exercise 1 — Classification:** Explain the three labels **standard / preview / incubator** using one Java 23 example each. Why do JEP 471 and JEP 474 **not** belong to preview/incubator?

**Exercise 2 — JEP Count:** Among JDK 23's 12 JEPs, list the 8 previews, 1 incubator, and 3 remaining changes. Is **String Templates** among the 12 delivered JEPs? Why or why not?

**Exercise 3 — Javadoc Markdown:** Write a `greet(String)` API documented with `///` Markdown, `@param`, and `@return`; generate docs with JDK 23+ and verify whether `--enable-preview` is needed.

**Exercise 4 — Gatherers Migration:** A JDK 23 snippet uses `Stream.gather(...)` with preview flags. After upgrading to JDK 25, which JEP applies and how should build flags be updated?

**Exercise 5 — Class-File API:** Using `ClassFileVersionInspector`, read the major/minor of a final JDK 24 class and a JDK 27 preview-dependent class. Why does minor 65535 matter?

**Exercise 6 — Final Since JDK 25:** Map JEPs 476/477/481/482 to JEPs 511/512/506/513. Do any still need `--enable-preview` on JDK 25+?

**Exercise 7 — ScopedValues:** A `ScopedValue` is bound within a dynamic scope. What happens when calling `get()` inside vs. after exiting the scope? When should `orElse(...)` be used?

**Exercise 8 — Structured Concurrency:** Why might JDK 23 code using `ShutdownOnFailure` fail to compile on JDK 27? Cite the current JEP and exact preview conditions.

**Exercise 9 — Vector API:** Compare the compile/run commands of `VectorSum27` and `StructuredPreview27`. Why doesn't `--enable-preview` automatically resolve `jdk.incubator.vector`?

**Exercise 10 — Preview Withdrawal:** As of Nov 29, 2026, a team is using JDK 27's Primitive Types in Patterns. What is its status on JDK 27? Which JDK version was announced to drop it, and what should replace it?

**Exercise 11 — GC:** Under what condition is ZGC generational mode the default in JDK 23? Does G1 being default in JDK 27 contradict this? Design a test verifying actual GC selection.

**Exercise 12 — Unsafe:** A legacy library calls `sun.misc.Unsafe::objectFieldOffset`. What do JEP 471 and JEP 498 specify? Name standard replacement APIs and how to test in CI before enabling `deny`.

**Exercise 13 — Release Matrix:** A project targets JDK 25 LTS while a library runs on 21, 24, and 25. Can `Stream.gather` be mandatory in an artifact targeting 21? Propose multi-release/module separation or an API fallback.

**Exercise 14 — Preview Class-File Mismatch:** Why doesn't `67.65535` run on JVM 27 even with `--enable-preview`? Outline how to port the source and recompile.

**Exercise 15 — Production Review:** A PR enables all preview flags at startup, depends on the Vector API, and uses `import module` and `ScopedValue` inside the same module. Describe how to split the stable JDK 25 portion, preview experiments, and optional SIMD.

**Exercise 16 — JEP Assessment Card:** Pick a feature re-previewed in JDK 23 and fill out feature/JEP, target JDK status, build flags, risks, fallback, and acceptance tests.

## 18. Reference Answers and Grading Criteria

| Exercise | Required key points |
|---|---|
| 1–2 | Exact 8 previews (455/466/473/476/477/480/481/482), 1 incubator (469), 3 others (467/471/474); String Templates not delivered. |
| 3 | `///` Javadoc is standard JDK 23+, **no preview**. |
| 4–5 | Gatherers final JEP 485 JDK 24; Class-File API final JEP 484; preview class minor 65535 binds to exact JVM release. |
| 6–7 | JEP 511/512/506/513 final JDK 25; ScopedValue bindings are dynamically scoped with no value outside. |
| 8–9 | JDK 27 `StructuredTaskScope` JEP 533 seventh preview uses `--enable-preview`; Vector JEP 537 twelfth incubator uses `--add-modules`. |
| 10 | JDK 27 primitive patterns remain fifth preview yet withdrawal from JDK 28 was announced; write no new code on it. |
| 11–12 | ZGC generational default **when ZGC is selected**, G1 default system-wide in JDK 27; Unsafe deprecated/warned, replace with VarHandle/FFM. |
| 13–16 | Include migration/version gates, fallbacks, exact major/minor checks, and separation of stable vs. experimental dependencies. |

**Overall grading rubric:** accurate on both **2024 history** and **Nov 2026 status**, clearly separates tooling/APIs/runtime, provides code runnable on the **exact target JDK**, and outlines a compatibility plan. Do not award high marks for "using lots of previews" if instability or withdrawal risks are ignored.

## 19. Practical Conclusion for Modern Java

**Java 23 matters as an evolutionary milestone, not as a list of uniformly stable APIs to carry verbatim into JDK 27.** Certain changes stabilized directly in JDK 23 (**Markdown Javadoc**); library ideas became standard in JDK 24 (**Stream Gatherers, Class-File API**); several language features and context APIs became final in JDK 25 (**module imports, compact source files, Scoped Values, Flexible Constructor Bodies**).

Meanwhile, **Structured Concurrency remains preview in JDK 27**, the **Vector API remains incubator**, and **Primitive Types in Patterns has been announced for withdrawal from JDK 28**. The remaining two JDK 23 items—**ZGC generational default** and **Unsafe deprecation**—must be read as **runtime/stewardship changes**, not preview Java syntax.

A sound 2026 product strategy: **pick a supported JDK vendor/release**, favor stable APIs and Javadoc/tooling, quarantine preview experiments in separate modules, keep fallbacks for incubators, document compiler/runtime versions, and test class files. **Never label something "final" merely because a JEP was Delivered in Java 23.**

## 20. Official References and Updates

1. [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — 12 JEPs, 8 previews, 1 incubator, Java 23 GA 2024, Unsafe deprecation.
2. [Oracle — Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/23/migrate/significant-changes-jdk-release.html) — distinguishing previews, Javadoc, ZGC, and withdrawn String Templates.
3. [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/) — release and official JEP list.
4. [OpenJDK — JEP 12: Preview Features](https://openjdk.org/jeps/12) — concepts, enablement/finalization/withdrawal rules.
5. [Oracle — Preview Features (JDK 27)](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — `javac`/`java` flags and version-specific preview compatibility.
6. [Oracle — Java Virtual Machine Specification 27 §1.5 & §4.1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html) — major/minor preview 65535 and cross-release limits.
7. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467), [Oracle Javadoc Markdown](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — finalized feature in JDK 23+.
8. [OpenJDK — JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466), [JEP 484: Class-File API](https://openjdk.org/jeps/484), [Oracle ClassFile API JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — preview cycle through standard JDK 24 API.
9. [OpenJDK — JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473), [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485), [Oracle Gatherers API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — final in JDK 24.
10. [OpenJDK — JEP 476: Module Import Declarations](https://openjdk.org/jeps/476), [JEP 511: Final](https://openjdk.org/jeps/511) — final in JDK 25.
11. [OpenJDK — JEP 477: Implicitly Declared Classes](https://openjdk.org/jeps/477), [JEP 512: Compact Source Files & Instance Main](https://openjdk.org/jeps/512), [Oracle JDK 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html).
12. [OpenJDK — JEP 481: Scoped Values](https://openjdk.org/jeps/481), [JEP 506: Final](https://openjdk.org/jeps/506), [Oracle ScopedValue API JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html).
13. [OpenJDK — JEP 482: Flexible Constructor Bodies](https://openjdk.org/jeps/482), [JEP 513: Final](https://openjdk.org/jeps/513), [Oracle Language Guide](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html).
14. [OpenJDK — JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480), [JEP 533: Seventh Preview JDK 27](https://openjdk.org/jeps/533), [Oracle Structured Concurrency JDK 27](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).
15. [OpenJDK — JEP 543: Structured Concurrency (JDK 28 target)](https://openjdk.org/jeps/543) — integrated into in-development JDK 28, **not yet GA** as of 11/2026.
16. [OpenJDK — JEP 455: Primitive Patterns (Preview)](https://openjdk.org/jeps/455), [JEP 532: Fifth Preview](https://openjdk.org/jeps/532), [Inside.java — Withdrawing Primitive Patterns (11/11/2026)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — withdrawal from JDK 28 announced.
17. [OpenJDK mailing list — Primitive Patterns Withdrawal](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/) — direct message from the language group on 09/11/2026.
18. [OpenJDK — JEP 469: Vector API (Eighth Incubator)](https://openjdk.org/jeps/469), [JEP 537: Twelfth Incubator JDK 27](https://openjdk.org/jeps/537), [Oracle IntVector API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html).
19. [OpenJDK — JEP 471: Unsafe Memory Access Deprecation](https://openjdk.org/jeps/471), [JEP 498: Runtime Warnings](https://openjdk.org/jeps/498), [JEP 454: FFM Standard](https://openjdk.org/jeps/454) — guidance away from Unsafe.
20. [OpenJDK — JEP 474: ZGC Generational by Default](https://openjdk.org/jeps/474), [JEP 490: Remove Non-Generational ZGC](https://openjdk.org/jeps/490), [JEP 523: G1 Default](https://openjdk.org/jeps/523) — GC policy changes across versions.
21. [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — GA preview/incubator inventory; JDK 27 released Sep 15, 2026.
22. [Oracle — Java Language Changes by Release (JDK 27)](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — evolution of language features.
23. [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing a JDK/vendor with an appropriate support lifecycle.

> **Academic caveat:** Example commands assume the Java files created by the learner per lesson content, using the **exact JDK/version** and an environment permitted to run them. This lesson was written at **STEP 4**; real builds/tests/benchmarks have not yet been executed and it has not gone through **STEP 6 specialist Content QA**. JDK 28 status and in-development features must be re-verified once release 28 reaches GA.
