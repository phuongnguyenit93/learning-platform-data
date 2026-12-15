# Map of Applicable Java 23 Features and Current Versions

## 1. Reading Java 23 from the Perspective of a Modern JDK

**Java 23**, released on **September 17, 2024**, is a six-month-cadence feature release, **not an LTS**. It contained **12 JEPs**, in which many language and library enhancements were at that time *preview* or *incubator*. As of the verification date **November 29, 2026**, **Java 27** has been released, while **Java 25 is the LTS release** suitable to consider as a long-term upgrade baseline when vendor-supported.

This lesson belongs to the **Java 23 Orientation** chapter of module `JAVA_VERSION_JAVA23`, directly addressing the topic: **"Map of Applicable Java 23 Features and Current Versions"**. Its purpose is not to recommend deploying old JDK 23 into new products, but to **trace an idea that appeared around Java 23 to the APIs and mechanisms supported today**, especially across Javadoc Markdown, tooling, libraries, and language evolution trends.

A sound decision must distinguish:

1. **Starting point**: in what form was the feature present in JDK 23?
2. **Evolution**: did subsequent JEPs alter the API, syntax, or flags?
3. **Current status**: is it final, still preview, incubating, deprecated, or removed?
4. **JDK threshold to use**: can it use `--release 23` or does it require `24`/`25`/`27`?
5. **Application decision**: should it be used in production, tested under control, or migrated away from legacy practices?

> **Lesson principle:** recommend only mechanisms **that remain applicable today**. Java 23 statuses and preview flags of that era serve strictly as **history to understand evolution**, not as default instructions for JDK 27.

### Learning Objectives

After this lesson, you will be able to:

- Name and categorize all **12 JEPs of Java 23**.
- Consult **JEPs / Oracle Release Notes / Javadoc** to verify current status.
- Recognize that the **Class-File API** and **Stream Gatherers** became final in JDK 24.
- Recognize that **Scoped Values**, **module imports**, **compact source files**, and **flexible constructor bodies** became final in JDK 25.
- Recognize that **primitive patterns**, **structured concurrency**, and the **Vector API** are still not final in JDK 27.
- Use **Markdown Javadoc `///`** from JEP 467 with JDK 23+ without preview flags.
- Understand that **Generational ZGC** is used when selecting ZGC and non-generational mode has been removed.
- Build a checklist for choosing APIs and build configurations matching the minimum supported JDK.

## 2. Status Labels Must Not Be Equated

| Status | Meaning | Usage rule |
| --- | --- | --- |
| **Final / permanent / standard** | Language/API/mechanism has become an official feature in the specified JDK. | Safe to use once the minimum JDK qualifies, though testing and vendor/runtime verification remain necessary. |
| **Preview** | Language or API gathering feedback; may change significantly in the next JDK. | Use **`--enable-preview` on the exact JDK releasing that preview**; no cross-release source/binary compatibility guarantee. |
| **Incubator** | Experimental API inside a dedicated `jdk.incubator.*` module. | Add `--add-modules` and verify module presence in the JDK; **do not treat as a final API**. |
| **Deprecated** | May still be present, yet discouraged or flagged for removal. | Plan a replacement; check `since`, `forRemoval`, and target release status. |
| **Removed** | API/mechanism was deleted from upstream JDK in that version. | Cannot be restored merely with `--enable-preview` or adding a JVM flag. |
| **Withdrawn** | Proposal/preview was retracted and does not continue in newer JDKs under the old design. | Do not build new code from old preview examples. |
| **JDK-specific** | Tooling, VM flag, or module outside general Java SE guarantees. | Check exact JDK vendor, VM implementation, runtime image, and release notes. |

In particular, **`--enable-preview` does not mean "turn on all new features"**. For instance, **Markdown Javadoc**, final `Gatherers` in JDK 24, and final `ScopedValue` from JDK 25 **do not require** this flag. Conversely, `jdk.incubator.vector` uses `--add-modules` rather than relying on `--enable-preview`.

## 3. Complete Map of All 12 Java 23 JEPs, Updated Through Java 27

The table below is the **primary navigation map**: the first columns record the **status when appearing in Java 23**, and the later columns state the **verified status as of November 29, 2026**.

| JEP in Java 23 | Category / **JDK 23** status | Progression to **JDK 27** | Current recommendation |
| --- | --- | --- | --- |
| **[JEP 455](https://openjdk.org/jeps/455)** — Primitive Types in Patterns, `instanceof`, `switch` | **First Preview** — language | JDK 24 JEP 488 (2nd); 25 JEP 507 (3rd); 26 JEP 530 (4th); **27 JEP 532 (5th Preview)**. | **Not yet final**; experiment with exact JDK 27/`--enable-preview`, do not treat 23 preview syntax as standard. |
| **[JEP 466](https://openjdk.org/jeps/466)** — Class-File API | **Second Preview** — library | **Final in JDK 24, JEP 484**, package `java.lang.classfile`. | Usable in new **JDK 24+** code with no preview needed. |
| **[JEP 467](https://openjdk.org/jeps/467)** — Markdown Documentation Comments | **Final right in JDK 23** — Javadoc tool | Still supported by `javadoc` across JDK 24–27. | **Use immediately** when `javadoc` toolchain ≥23; write `///` comments. |
| **[JEP 469](https://openjdk.org/jeps/469)** — Vector API | **Eighth Incubator** — `jdk.incubator.vector` | Continues incubating; **JDK 27: JEP 537 (12th Incubator)**. | Use only when accepting non-final APIs, adding `--add-modules jdk.incubator.vector`, and benchmarking. |
| **[JEP 471](https://openjdk.org/jeps/471)** — Deprecate Unsafe memory access for removal | **Deprecated for removal** since JDK 23 | JDK 24 **JEP 498** starts runtime warnings; JDK 27 retains `allow/warn/debug/deny` policies. | **Migrate** to `VarHandle` and `MemorySegment`/FFM; write no new code using `sun.misc.Unsafe` memory access. |
| **[JEP 473](https://openjdk.org/jeps/473)** — Stream Gatherers | **Second Preview** — Stream API | **Final in JDK 24, JEP 485**. | Use `Stream.gather`/`Gatherers` on JDK 24+ without preview. |
| **[JEP 474](https://openjdk.org/jeps/474)** — ZGC: Generational Mode by Default | **Final VM/GC change** | **JDK 24 JEP 490 removed non-generational mode**; generational is the remaining ZGC mode through 27. | Pass `-XX:+UseZGC` when latency warrants it, measure GC; **do not use old `ZGenerational` flags**. |
| **[JEP 476](https://openjdk.org/jeps/476)** — Module Import Declarations | **First Preview** — language | JDK 24 JEP 494 (2nd); **final JDK 25, JEP 511**. | Use `import module java.base;` on **JDK 25+** where it improves readability. |
| **[JEP 477](https://openjdk.org/jeps/477)** — Implicitly Declared Classes and Instance Main Methods | **Third Preview** — language | JDK 24 JEP 495 (4th); **JDK 25 JEP 512 final** as *Compact Source Files and Instance Main Methods*. | Use **JDK 25+** syntax and `java.lang.IO`; do not copy old preview `java.io.IO`. |
| **[JEP 480](https://openjdk.org/jeps/480)** — Structured Concurrency | **Third Preview** — library | Still evolving; **JDK 27 JEP 533 (Seventh Preview)**. | **Not yet final**; check `StructuredTaskScope` for the target JDK, do not keep 23 preview code verbatim. |
| **[JEP 481](https://openjdk.org/jeps/481)** — Scoped Values | **Third Preview** — library | JDK 24 JEP 487 (4th); **final JDK 25, JEP 506**. | Use standard **JDK 25+** `ScopedValue` to pass readable scoped context. |
| **[JEP 482](https://openjdk.org/jeps/482)** — Flexible Constructor Bodies | **Second Preview** — language | JDK 24 JEP 492 (3rd); **final JDK 25, JEP 513**. | Use safe validation/computation before `super(...)` per **JDK 25+**. |

**Quick takeaway:** **12 JEPs does not mean Java 23 finalized 12 features.** In Java 23, **Markdown Javadoc** and **ZGC's default mode change** were finalized changes, while most "new language" items were still previews and the Vector API remained an incubator. Likewise, JEP 471's deprecation of an internal API is **not a feature to start adopting**.

**Sources:** [Oracle JDK 23 Release Notes, Sep 17, 2024](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html), [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html), [Oracle JDK 27 Release Notes, Sep 15, 2026](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [Java Language Changes Summary JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html).

## 4. Timeline Map: From Preview to Final or Continued Experimentation

```mermaid
flowchart TD
    A["JDK 23 • 09/2024\n12 JEPs • many preview/incubator"] --> B["JDK 24 • 03/2025\nClass-File API & Gatherers final\nNon-generational ZGC removed"]
    B --> C["JDK 25 LTS • 09/2025\nScoped Values final\nModule imports final\nCompact source final\nFlexible constructors final"]
    C --> D["JDK 26 • 03/2026\nPrimitive patterns: 4th preview\nStructured: 6th preview\nVector: 11th incubator"]
    D --> E["JDK 27 • 09/2026\nPrimitive patterns: 5th preview\nStructured: 7th preview\nVector: 12th incubator"]
    A --> F["JEP 467 Markdown Javadoc\nFinal since JDK 23\nStill supported in JDK 27"]
    A --> G["JEP 471 Unsafe memory access\nDeprecated for removal JDK 23\nRuntime warnings since JDK 24"]
```

### 4.1. Features Finalized Later Do Not Keep Preview APIs Intact

In JDK 23, `ScopedValue` or `StructuredTaskScope` code required preview flags and older signatures. When an API is standardized or re-previewed:

- Package/class/method names may be revised.
- Lifecycle/cancellation/error handling may be redesigned.
- Startup/compile flags change.
- Bytecode using JDK 23 previews is not guaranteed to run on JDK 24/25/27.

**There is no mechanism to "enable 23 previews" on JDK 27.** Build source against the exact API of the JDK used to compile and run the program; earlier versions serve only for reading history.

### 4.2. Final Status Does Not Mean Mandatory Usage

`Gatherers` is handy for building pipelines with new intermediate operations, yet if `map/filter` is already clear there is no reason to replace it. `ScopedValue` fits **immutable context data within a dynamic scope**, not replacing every `ThreadLocal` holding data that needs mutation. `Module import` cuts down import lines, yet explicit imports are sometimes clearer in large libraries. **Pick solutions based on need**, not on the newest JEP number.

## 5. JEP 467 — Markdown Javadoc: Stable Value Since Java 23

This is one of the changes **immediately usable from JDK 23 and continuing to apply today**.

Starting in JDK 23, the `javadoc` standard doclet accepts **CommonMark** documentation comments written with adjacent lines beginning with **three slashes `///`**. Instead of forcing long descriptions to mix in HTML tags, developers can write:

- Markdown headings, ordered/unordered lists, and simple tables.
- Inline code and code blocks.
- Links between Java elements, plus Javadoc tags `@param`, `@return`, `@throws`.
- `doc-files/*.md` for supplemental package documentation.

### 5.1. Compilable Example: `MarkdownDoc23.java`

```java
/// # Score Calculator
///
/// Contains a scoring helper using standard Java APIs.
///
/// * Returns a new result without mutating inputs.
/// * Uses `Math.multiplyExact` to detect overflow.
///
/// @see java.lang.Math
public final class MarkdownDoc23 {
    private MarkdownDoc23() { }

    /// Computes double bonus points.
    ///
    /// @param points base points, must be non-negative
    /// @return doubled value
    /// @throws IllegalArgumentException if `points` is negative
    /// @throws ArithmeticException if the result overflows
    public static int doublePoints(int points) {
        if (points < 0) {
            throw new IllegalArgumentException("Negative points");
        }
        return Math.multiplyExact(points, 2);
    }

    public static void main(String[] args) {
        System.out.println(doublePoints(21));
    }
}
```

**Note:** `///` is a **Java source comment** understood by the `javadoc` tool, **not a language preview feature**. To easily link types/methods in prose, use Javadoc tags or Markdown links per the [Doc Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html).

Run inside a practice directory:

```bash
javac --release 23 MarkdownDoc23.java
java MarkdownDoc23

# Generate HTML and check doclet warnings.
javadoc -d api-docs -Xdoclint:all MarkdownDoc23.java
```

Business output:

```text
42
```

The `api-docs` directory will contain HTML pages generated by `javadoc`. From **JDK 23 onward, `--enable-preview` is not required** to use Markdown comments.

### 5.2. Common Mistakes with `///`

- Place the comment **immediately before the declaration** being documented, before annotations/modifiers per the spec.
- A Markdown comment series must be **adjacent**; a blank line **not starting with `///`** breaks the block.
- Writing `///` inside a string or ordinary comment **does not produce Javadoc**.
- Markdown documentation comments differ from a root repository `README.md`; to integrate supplemental docs via the doclet, use `doc-files` or doc comments properly.
- Do not build examples using `{@code ...}`/`<pre>` and claim Markdown cannot work alongside Javadoc tags: the standard doclet supports mixing appropriate forms.

**Practical application:** improves Java API docs, puts README-like snippets close to source code, benefits client libraries, and lowers Javadoc maintenance effort.

## 6. JEP 466 → JEP 484: Class-File API Final Since Java 24

**Java 23:** Class-File API was in **second preview** (JEP 466). **Java 24:** JEP 484 turned `java.lang.classfile` into a **standard API**. Consequently, on JDK 24–27, applications can read, generate, and transform Java class files without relying on unstable JDK-internal APIs.

**Practical uses:**

- `.class` inspection tools checking metadata or bytecode.
- Generating bytecode for compilers or DSL frameworks.
- Class transforms when instrumenting applications.
- Test pipelines verifying class-file versions, bytecode models, and class attributes.
- Improved tooling compatibility as the JVM class-file format evolves.

### 6.1. JDK 24+ Example: `ClassFileReader24.java`

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public final class ClassFileReader24 {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFileReader24 path/to/File.class");
        }
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println("Class: "
                + model.thisClass().asInternalName());
        System.out.println("Superclass: "
                + model.superclass().map(
                        symbol -> symbol.asInternalName()).orElse("<none>"));
    }
}
```

Compile/run:

```bash
javac --release 24 ClassFileReader24.java
java ClassFileReader24 ClassFileReader24.class
```

`ClassFile.of().parse(Path)` is an official JDK 24+ API. When building production tooling, test against **real classfile versions/attributes**, version-sensitive transformations, and handling policies for malformed classfiles.

**No `--enable-preview` needed on JDK 24–27.** Also do not use internal packages like `jdk.internal.org.objectweb.asm` in place of the standardized API; JDK internals are not a library contract.

## 7. JEP 473 → JEP 485: Stream Gatherers Final Since Java 24

**Java 23:** `Stream.gather`/`Gatherer` was in **second preview** (JEP 473). **Java 24:** **JEP 485** standardized Stream Gatherers, providing a way to add **custom intermediate operations** to Streams.

Notable built-in gatherers in `java.util.stream.Gatherers`:

| Gatherer | Well suited for |
| --- | --- |
| `windowFixed(n)` | Grouping consecutive elements into non-overlapping windows. |
| `windowSliding(n)` | Sliding windows for analyzing observation sequences. |
| `scan(initial, integrator)` | Computing running accumulated state and emitting results incrementally. |
| `fold(initial, integrator)` | Reducing a stream of elements into a final value. |
| `mapConcurrent(maxConcurrency, mapper)` | Mapping with bounded concurrency; verify ordering and workload patterns. |

### 7.1. JDK 24+ Example: `Gatherers24Demo.java`

```java
import java.util.List;
import java.util.stream.Gatherers;

public final class Gatherers24Demo {
    public static void main(String[] args) {
        List<List<Integer>> batches = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(batches);
    }
}
```

```bash
javac --release 24 Gatherers24Demo.java
java Gatherers24Demo
```

Output:

```text
[[1, 2], [3, 4], [5]]
```

**Do not equate:** `windowFixed` does not guarantee the last group reaches size `n`. For custom gatherers, you must understand **state, integrator, finisher, cancellation, and parallel execution**; never assume every gatherer suits parallel streams. With `mapConcurrent`, cap concurrency according to I/O/downstream capacity.

**Decision:** use directly on JDK 24+ when pipelines need intermediate behavior; on a JDK 21 minimum, do not import `Gatherers` in baseline code because the API does not exist there.

## 8. JEP 481 → JEP 506: Scoped Values Final Since Java 25

**Java 23:** `ScopedValue` was in **third preview** (JEP 481). **Java 24:** fourth preview (JEP 487). **Java 25:** **JEP 506** finalized the API. JDK 25–27 use standard `java.lang.ScopedValue`.

### 8.1. When Should You Use It?

- Passing a request/correlation ID down a call chain without repeating parameters.
- Immutable context such as a tenant ID, tracing metadata, or already-authenticated security context.
- Combining with virtual threads and structured tasks per current API inheritance rules.

**Do not use `ScopedValue` to replace every `ThreadLocal`**. It targets **binding within a dynamic scope**, offering no mechanism for arbitrary mutation or long-lived thread-local state. When carrying security data, manage **scope, key visibility, and context provenance**; never treat the API as an authorization mechanism.

### 8.2. Standard JDK 25+ Example: `ScopedContext25Demo.java`

```java
import java.lang.ScopedValue;

public final class ScopedContext25Demo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static void handleRequest() {
        System.out.println("Request = " + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42")
                .run(ScopedContext25Demo::handleRequest);

        System.out.println("Bound afterwards = "
                + REQUEST_ID.isBound());
    }
}
```

```bash
javac --release 25 ScopedContext25Demo.java
java ScopedContext25Demo
```

Output:

```text
Request = req-42
Bound afterwards = false
```

The program **needs no `--enable-preview`** on JDK 25+. It only requires an **actual JDK 25+**: `javac --release 25` on the target toolchain and a runtime carrying the API. Do not copy Java 23 preview examples and assume every API detail or structured-concurrency interaction stayed the same.

## 9. Three Java 23 Language Changes Finalized Together in Java 25

### 9.1. Module Import Declarations — JEP 476 → JEP 511

In Java 23, `import module M;` was **preview**. Starting in **JDK 25**, **JEP 511** brought the syntax into the standard language.

```java
// ModuleImport25Demo.java
import module java.base;

public final class ModuleImport25Demo {
    public static void main(String[] args) {
        List<String> labels = List.of("a", "b", "c");
        System.out.println(labels);
    }
}
```

```bash
javac --release 25 ModuleImport25Demo.java
java ModuleImport25Demo
```

`import module java.base;` brings public top-level types from packages exported by the module into type-name search scope; it **does not mean the application automatically gains access to non-exported packages**. In large codebases prone to name collisions, explicit imports still help readability.

### 9.2. Compact Source Files + Instance Main — JEP 477 → JEP 512

In Java 23, implicitly declared classes and instance main were still preview. Since **JDK 25**, **JEP 512** standardized *Compact Source Files and Instance Main Methods*.

Short file **`Hello25.java`**:

```java
void main() {
    IO.println("Hello from Java 25+");
}
```

Run on **JDK 25+**:

```bash
java Hello25.java
```

**Do not use `java.io.IO` from JDK 23/24 previews as current guidance**: in final JDK 25, **`IO` resides in `java.lang.IO`**, and you should write `IO.println` explicitly. Compact source files work nicely for examples, simple scripts, and onboarding, yet **do not replace module/package organization** in large applications.

### 9.3. Flexible Constructor Bodies — JEP 482 → JEP 513

In Java 23, safe statements **before `super(...)`/`this(...)`** were in second preview. Since **JDK 25**, **JEP 513** is final.

```java
// Constructor25Demo.java
import java.util.Objects;

class NamedThing {
    NamedThing(String label) {
        System.out.println("Constructed: " + label);
    }
}

public final class Constructor25Demo extends NamedThing {
    Constructor25Demo(String value) {
        String checked = Objects.requireNonNull(value).trim();
        if (checked.isEmpty()) {
            throw new IllegalArgumentException("Blank label");
        }
        super(checked);
    }

    public static void main(String[] args) {
        new Constructor25Demo(" example ");
    }
}
```

```bash
javac --release 25 Constructor25Demo.java
java Constructor25Demo
```

**Constraint:** statements before `super(...)` may not read or use **`this` improperly**; object initialization and constructor safety rules remain governed by the Java Language Specification. For subclasses needing fields initialized before the superclass constructor runs—to prevent default state leaking through overridden methods—this capability is especially valuable.

## 10. Three Features from Java 23 Still Not Final in Java 27

| Capability | Java 23 | Java 27 | Controlled usage |
| --- | --- | --- | --- |
| **Primitive patterns, `instanceof`, and `switch`** | JEP 455 — first preview | **JEP 532 — fifth preview** | Compile only with `--enable-preview --release 27` on JDK 27; test exhaustiveness/dominance/numeric conversion against updated rules. |
| **Structured Concurrency** | JEP 480 — third preview | **JEP 533 — seventh preview** | `StructuredTaskScope` and join/cancellation policies may change; consult exact-version Javadoc. |
| **Vector API** | JEP 469 — eighth incubator | **JEP 537 — twelfth incubator** | Add `jdk.incubator.vector`, benchmark, and keep fallbacks across CPUs/JDKs. |

### 10.1. Primitive Patterns: Principles Matter More Than Copying Syntax

The goal is extending pattern matching to primitive types and `switch`, validating **exact/safe** conversions. Having gone through five preview rounds, **dominance, conversion, and type-checking rules have continued to evolve**.

Experiment on **JDK 27**:

```bash
javac --enable-preview --release 27 PrimitivePatterns27Demo.java
java --enable-preview PrimitivePatterns27Demo
```

`PrimitivePatterns27Demo.java` here is a **placeholder name** for experiments following the [JDK 27 guide](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html). No sample program is included here because **we should not teach old preview syntax while pretending it is a final modern API**.

### 10.2. Structured Concurrency Is Still Evolving

Structured Concurrency groups related concurrent tasks under **one explicit lifetime**, aiding cancellation and error propagation. However, **Java 27 remains preview (JEP 533)**. JDK 23 examples using old API styles, constructors, or policies **are no longer recipes to copy**.

For applications requiring stability:

- Start with **virtual threads final since JDK 21** via `Executors.newVirtualThreadPerTaskExecutor()` when appropriate.
- If trying Structured Concurrency, isolate the code in a bounded module following the **JDK 27 `java.util.concurrent.StructuredTaskScope` API** with explicit preview builds and tests.
- Do not base public multi-version library APIs on preview types unless a specific support policy permits it.
- Always test **join**, deadlines, cancellation, failure propagation, interruption, and resource closure.

### 10.3. Vector API: Incubator Is Not Preview

On **JDK 27**:

```bash
# Hypothetical example file VectorExperiment.java importing jdk.incubator.vector.*
javac --add-modules jdk.incubator.vector VectorExperiment.java
java --add-modules jdk.incubator.vector VectorExperiment
```

Here `VectorExperiment.java` is a file **not created in this lesson**, shown solely to illustrate **enabling the incubating module**. No `--enable-preview` flag is needed merely to use `jdk.incubator.vector`. Speedup depends on the **CPU instruction set, JIT backend, data, and compiler/runtime**, so compare against a scalar baseline on real hardware.

**Do not infer that Java 27 has a final Vector API** just because the incubator count reached 12; it remains an experimental module.

## 11. JEP 474 — Generational ZGC: Stable, Yet Understand "Default" Accurately

**JDK 23 JEP 474** made **generational mode ZGC's default**, while deprecating **non-generational ZGC**. **JDK 24 JEP 490 removed non-generational mode**.

This does **not** mean "JDK 23 changed every program's default garbage collector to ZGC". The JVM still picks its default GC according to the environment and JDK policy; generational is the **operating mode once you select ZGC**.

### 11.1. Current Configuration Example

```bash
# Example only: selecting ZGC to evaluate latency.
java -XX:+UseZGC -Xmx2g -Xlog:gc* -jar app.jar
```

On JDK 24–27, `ZGC` runs in **generational** mode, leaving no non-generational option to toggle back to. **Do not carry `-XX:+ZGenerational` or `-XX:-ZGenerational` from older JDK docs into JDK 27 recommendations**, because `ZGenerational` was deleted under JEP 490.

### 11.2. How to Decide on a Collector

Do not pick ZGC just because JEP 474 sounds "newer than G1". Measure:

- **p95/p99 latency and GC pause distribution** under representative load.
- **Allocation rate, live-set, heap headroom, RSS, and GC CPU time**.
- **Request throughput and CPU quota / cgroup limits**.
- Startup/warmup, memory pressure, OS, and architecture.
- Operational characteristics, metrics/logs, and performance of other collectors on the **target JDK**.

In a throughput-oriented system, G1 may fit better; in a low-latency system, ZGC may help. **Benchmark results and SLAs decide.**

## 12. JEP 471 — Deprecation of `sun.misc.Unsafe`: A Migration Signal, Not a New API

JDK 23 marked numerous **memory-access methods** of **`sun.misc.Unsafe`** as **deprecated for removal** under JEP 471. These operations have supported replacements:

| Legacy code need | Current approach |
| --- | --- |
| Field read/write by memory offset | `VarHandle` or ordinary Java field access. |
| CAS / volatile / acquire-release | `VarHandle.compareAndSet`, `AtomicInteger`, `AtomicReference`. |
| Buffers / arrays | Java arrays, `ByteBuffer`, `VarHandle` for array elements. |
| Off-heap allocation / read / write | FFM `MemorySegment` + `Arena`. |
| Calling native functions | JNI when required, or FFM `Linker`/`SymbolLookup` per current native-access policy. |

**JDK 24 JEP 498** introduced **runtime warnings** when deprecated memory-access methods are invoked. Current modes are:

```bash
--sun-misc-unsafe-memory-access=allow
--sun-misc-unsafe-memory-access=warn
--sun-misc-unsafe-memory-access=debug
--sun-misc-unsafe-memory-access=deny
```

- **`warn`**: default in JDK 24–27; at most one warning per JVM run.
- **`debug`**: warning + stack trace on **every invocation**, suited for bounded staging diagnostics.
- **`deny`**: throws `UnsupportedOperationException` on deprecated memory-access methods, testing readiness.
- **`allow`**: runs without warnings; **not a long-term maintenance solution**.

This **differs** from JNI/FFM's `--illegal-native-access`, which blocks per module via `IllegalCallerException`. **Do not confuse the two flags.**

### 12.1. Finding Dependencies Still Using Unsafe

```bash
jdeps --jdk-internals --recursive app.jar

# Supply app runtime dependencies when needed.
jdeps --jdk-internals --recursive --class-path 'lib/*' app.jar
```

`jdeps` is **static analysis**: it can miss reflection or dynamic code. Combine it with integration tests and `--sun-misc-unsafe-memory-access=debug/deny` on representative workloads to pinpoint call sites. Never write a new Java demo using `Unsafe` as an API to learn; choose `VarHandle`/FFM instead.

## 13. Items Outside the 12 JEPs and Historical Assumptions to Drop

### 13.1. String Templates **Were Not Included in Java 23**

**String Templates** was previously previewed in **JDK 21 (JEP 430)** and **JDK 22 (JEP 459)**. A re-preview was planned for JDK 23 but **withdrawn**. Oracle's JDK 23 release notes state explicitly that it is **absent from Java 23**.

Therefore:

- Do not use `STR."..."`/template syntax from older previews as supported Java 23–27 syntax.
- Do not place legacy template expressions in modern production Java courses.
- For string formatting, use `String.format`, text blocks, `MessageFormat`, or standard APIs suited to the context.
- **Escape SQL/HTML parameters with dedicated APIs** (prepared statements, escaping template engines), never treating custom string interpolation as injection protection.

### 13.2. Do Not Misattribute Java 21/22 Features to Java 23

| Technology | Correct final milestone | Distinction from Java 23 |
| --- | --- | --- |
| **Virtual Threads** | **JDK 21, JEP 444** | `Structured Concurrency`/`ScopedValue` previews in 23 build on them, yet virtual threads finalized earlier. |
| **Record Patterns** | **JDK 21, JEP 440** | Primitive patterns in JEP 455 are a still-preview extension, not record patterns debuting in 23. |
| **Pattern Matching for switch** | **JDK 21, JEP 441** | Java 23 previews extended it for primitive patterns/conversions. |
| **Unnamed Variables and Patterns** | **JDK 22, JEP 456** | Final before JDK 23; no `--enable-preview` needed. |
| **Foreign Function & Memory API** | **JDK 22, JEP 454** | Standard replacement for off-heap Unsafe, not a new JDK 23 preview. |
| **KEM API** | **JDK 21, JEP 452** | JDK 24 added the ML-KEM implementation under JEP 496; do not attribute JEP 496 to 23. |

**Distinguishing "present in JDK 23" from "introduced in JDK 23"** is an essential skill when writing release notes or upgrade guides.

## 14. How to Verify Feature Status Before Adoption

### 14.1. Priority Sources and Questions to Answer

| Official source | Used to verify |
| --- | --- |
| **Oracle JDK 23 Release Notes** | The 12 JEPs, names, and preview/incubator/final levels **at JDK 23 launch**. |
| **JEP page** | Goals, target release, revision history, and classification. |
| **Oracle JDK 27 Release Notes** | Latest previews/incubators as of Nov 29, 2026, removals, and runtime changes. |
| **Java Language Changes by Release** | Status and syntax differences across releases. |
| **Javadoc 24/25/27** | Packages, method signatures, `Since`, `PREVIEW`, `Deprecated`. |
| **Migration Guide** | Removed features/flags, behavioral changes, security providers, GC. |
| **`java --version` / `javac --version`** | Actual runtime/compiler versions, preventing `JAVA_HOME`/PATH mismatches. |
| **`jdeps` / `jdeprscan`** | Dependencies on JDK internals and deprecated Java SE APIs. |

**Do not use a 2024 article saying "JDK 23 preview" as final advice for Java 27.** Open the documentation for the **version actually running** and use older posts only to explain origins.

### 14.2. Checking Toolchain and Modules

```bash
java --version
javac --version
javadoc --version

# Inspects modules present in the runtime.
java --list-modules

# Inspect actual compiler help/capabilities.
javac --help
```

`java --list-modules` reveals **modules inside the runtime image**, not whether **a preview feature has been finalized**. Determine that from release documentation and the compiler.

### 14.3. Compile/Runtime Flag Table by Status

| Situation | Command and meaning |
| --- | --- |
| **Markdown Javadoc final since 23** | `javac --release 23 MarkdownDoc23.java`; `javadoc -d api-docs MarkdownDoc23.java`. |
| **Gatherers / ClassFile final since 24** | `javac --release 24 Gatherers24Demo.java`; **no preview**. |
| **ScopedValue + language syntax final since 25** | `javac --release 25 ScopedContext25Demo.java`; **no preview**. |
| **JDK 27 Preview** | `javac --enable-preview --release 27 Feature27.java` and `java --enable-preview Feature27`; **exact JDK 27**. |
| **JDK 27 Vector incubator** | `javac --add-modules jdk.incubator.vector VectorExperiment.java` and same flag at runtime. |
| **JDK 23 preview code** | Research/valid only under **JDK 23 + `--enable-preview --release 23`**, not as a modern build approach. |
| **Current ZGC** | `java -XX:+UseZGC ...`, without old `ZGenerational`. |

**Important:** `--release N` constrains both the **class-file version** and **available APIs** to release `N`. A JAR targeting **JDK 21+** cannot directly call `Stream.gather` or `ScopedValue` in a `--release 21` baseline. Compiling with `-source 21 -target 21` while calling newer APIs will not solve this.

## 15. Decision Matrix by Minimum Supported JDK

| Lowest product support level | Usable directly | Avoid / control |
| --- | --- | --- |
| **JDK 21 LTS** | Virtual Threads, record patterns, pattern switch, KEM API, standard Java APIs through 21. | Markdown Javadoc requires tool ≥23; do not call `Gatherers`/`ClassFile`/`ScopedValue` directly in a 21 baseline. |
| **JDK 23** (only if required by custom runtime/vendor policy) | Markdown Javadoc; APIs finalized prior to 23. | Most new 23 features were preview/incubator; do not choose 23 as a new long-term production baseline. |
| **JDK 24** | **Class-File API, Gatherers, Markdown Javadoc**, generational ZGC. | `ScopedValue`, module imports, flexible constructors were still preview in 24; do not pass non-generational ZGC flags. |
| **JDK 25 LTS** | Everything final in 24; **final ScopedValue, module imports, compact source, flexible constructors**. | Primitive patterns, Structured Concurrency, Vector not yet final; keep separate from stable public APIs. |
| **JDK 27** | Features finalized in 23–25 that remain supported; plus current runtime improvements. | Primitive patterns **fifth preview**, Structured **seventh preview**, Vector **twelfth incubator**. |

**Architectural recommendation:** Pick the **minimum supported JDK** by product lifecycle and vendor support, never because of a slick code snippet. For apps adopting newer APIs while still needing to run on JDK 21, consider versioned adapters/modules **only when truly warranted**; avoid hiding version incompatibility behind untested reflection.

### 15.1. Role of LTS

**Java 23 is not LTS**. **JDK 25 is an LTS release** on the current roadmap, whereas JDK 27 is the newest feature release as of this article. Choose JDK 25 LTS for a long-lived product foundation when its support lifecycle fits; choose JDK 27 for early testing of changes/previews, or for production if vendor support and processes allow. **Never treat "LTS" as an automatic guarantee that all dependencies are compatible.**

## 16. Learning and Upgrade Path from Java 23 to Modern Java

### 16.1. Learning Path by Practical Payoff

1. **Start with Javadoc Markdown**: practice `///` and generate docs from code using JDK 25/27. Final since 23, low adoption risk.
2. **Learn the Class-File API** if writing bytecode tooling: use final `java.lang.classfile` from 24 and run `.class` parse/validate examples.
3. **Learn Stream Gatherers** to extend Stream pipelines: batch/sliding/scan, testing state and parallel semantics.
4. **Learn Scoped Values** for read-only/request context on virtual threads: use final JDK 25+, not 23 preview.
5. **Learn final JDK 25 language features**: `import module`, compact source `IO`, pre-super constructor statements.
6. **Observe and tune GC**: current generational ZGC benchmarked against G1/other collectors on real workloads.
7. **Audit internal APIs**: locate `sun.misc.Unsafe`, replace with VarHandle/FFM, run warning/deny checks.
8. **Research previews/incubators separately**: primitive patterns, Structured Concurrency, Vector API matching JDK 27; keep production free of dependencies on them.
9. **Integrate into CI**: compile release targets, unit/integration/security tests, and latency/throughput baselines.
10. **Stay updated per JDK release**: review final JEPs and removals rather than copying 2024 flags into 2026 runtimes.

### 16.2. Migration Workflow for a Project

```mermaid
flowchart TD
    A["Inventory old JDK, code, dependencies"] --> B["Choose min JDK / target JDK"]
    B --> C["Map JDK 23 JEPs → JDK 27 status"]
    C --> D{"Feature final?"}
    D -->|"Yes, fits min JDK"| E["Adopt standard API / test"]
    D -->|"Preview/incubator"| F["Isolate experiments, do not lock public contract"]
    D -->|"Deprecated/removed"| G["Replace API or architecture"]
    E --> H["Build --release + test matrix"]
    F --> H
    G --> H
    H --> I["Benchmarks + security review"]
    I --> J["Canary + rollback + updated docs"]
```

**Do not enable `--enable-preview` across the entire project "just in case"**: that makes libraries harder to maintain and raises the risk of mixing preview binaries. Flags belong only where a specific module/test intentionally uses a preview feature and the team accepts its compatibility limits.

## 17. Testing and Operability When Selecting "Still Applicable" Java 23 Features

| Topic | Minimum tests | Do not infer from a single test |
| --- | --- | --- |
| **Javadoc Markdown** | Run `javadoc -Xdoclint:all`, verify HTML links/tags and doc examples. | Code compiling does not guarantee error-free documentation. |
| **Class-File API** | Parse real classfiles across versions, malformed inputs, class attributes. | Parsing one `.class` does not prove transforms work safely on all bytecode. |
| **Gatherers** | Ordering, partial windows, cancellation, stateful operations, parallel vs. sequential. | A clean pipeline does not mean faster execution or zero RAM overhead. |
| **Scoped Values** | Binding scope, restoration on exception, nested bindings, virtual threads. | Correctness on one thread does not prove propagation or security across tasks. |
| **Module import / compact files** | Compile on actual minimum JDK, check ambiguity, source launcher. | JDK 25 features do not exist on JDK 21. |
| **Constructor bodies** | Reject null/invalid inputs before `super`, inheritance invariants, side effects. | Pre-`super` statements do not permit unrestricted `this` access. |
| **Generational ZGC** | p99 latency, allocations, live-set, heap/RSS, GC logs vs. baseline. | Using ZGC does not automatically yield best CPU/memory usage. |
| **Unsafe migration** | `jdeps`, runtime `debug/deny`, concurrency, off-heap lifetimes. | Silencing warnings with `allow` does not prove Unsafe was removed. |
| **Preview primitive patterns** | Compile/run per JDK 27, numeric conversions/overlaps. | Passing JDK 23 preview does not guarantee JDK 27. |
| **Structured preview** | Failure/cancellation/join/deadline/interruption, task leakage. | Old blog snippets are not the final API. |
| **Vector incubator** | Scalar/vector correctness, CPU features, and multi-architecture benchmarks. | Intrinsics on a laptop do not guarantee speed in a different container. |

### 17.1. Separating Unit, Integration, and JVM-Level Checks

- **Unit**: verify semantics of gatherers, context, constructors, and error conditions.
- **Integration**: run on actual minimum JDK, container/OS, and real frameworks/dependencies.
- **Tooling**: `javadoc`, `jdeps`, `jdeprscan`, and JDK release docs.
- **Runtime**: GC logs, JFR, memory/CPU, API/CLI flags, testing Java modules in the runtime image.
- **Security**: dependency inventory, internal-API migration, reflection/JNI/FFM controls, vendor patches.
- **Performance**: at least warm-up plus a representative workload, never one-off runs.

**Final status does not automatically make new code faster or safer in all scenarios.**

## 18. Easy-to-Make Misconceptions About Java 23

| Incorrect claim | Accurate distinction |
| --- | --- |
| "Java 23 finalized the Class-File API and Gatherers." | **Not yet**: both were **second preview in 23**, **final since JDK 24**. |
| "Java 23 having 12 JEPs means 12 new Java SE APIs." | False: includes previews, incubator, tooling, GC policy, and deprecation. |
| "Java 27 still requires preview to use `ScopedValue`." | False: `ScopedValue` has been **final since JDK 25**. |
| "Module imports/flexible constructors need preview on JDK 25." | False: **JEP 511/513 became final** in JDK 25. |
| "`java.io.IO` from 23 preview demos is the API to use today." | False: final JDK 25 uses **`java.lang.IO`** with explicit `IO.println`. |
| "Primitive patterns became final in JDK 27." | False: **JEP 532, fifth preview**. |
| "`StructuredTaskScope` finalized in JDK 25 because `ScopedValue` did." | False: structured concurrency **remains seventh preview in JDK 27**. |
| "After 12 incubators, the Vector API must be final." | False: **JEP 537 (12th Incubator)** on JDK 27. |
| "JEP 474 made ZGC the default GC for every app." | False: only **generational became the default when using ZGC**. |
| "Passing `-XX:-ZGenerational` restores old ZGC on JDK 27." | False: non-generational mode and `ZGenerational` were **removed in JDK 24**. |
| "Deprecating `sun.misc.Unsafe` memory access meant removing it in JDK 23." | False: deprecated for removal since 23; runtime warnings since 24—plan migration. |
| "String Templates is a new feature in JDK 23." | False: the 21/22 preview **was withdrawn** and is **absent from JDK 23**. |
| "`--enable-preview --release 23` on JDK 27 preserves old preview syntax." | False: previews are **release-specific**. |
| "`--add-modules jdk.incubator.vector` is equivalent to `--enable-preview`." | False: incubator modules and previews are two distinct mechanisms. |
| "Compiling with `--release 21` still lets you call 24 APIs if the compiler is JDK 27." | False: `--release` restricts APIs to the target. |
| "JDK 27 being out means every provider supports every JDK-specific flag." | False: depends on vendor, OS, JVM, and runtime image. |
| "Non-LTS Java 23 must run in production to learn JEP 467 properly." | False: Markdown Javadoc is supported on modern JDKs ≥23. |
| "Final = never receives changes or bug fixes." | False: features carry contracts while still getting compatibility, performance, and security updates. |

## 19. Version-Targeted Practice Exercises

1. Open [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html), list all **12 JEPs**, and group each by final/preview/incubator/deprecation/runtime.
2. Explain why **JEP 467 Markdown Javadoc** is ready for immediate production use, while **JEP 469 Vector** requires isolated testing.
3. Run `MarkdownDoc23.java` on JDK ≥23, generate HTML Javadoc, and break a link/tag intentionally to observe `-Xdoclint:all`.
4. Run `ClassFileReader24.java` and `Gatherers24Demo.java` on JDK ≥24; try `javac --release 23` to prove they were not yet final Java 23 APIs.
5. Run `ScopedContext25Demo.java`, observing the binding inside `run` and `isBound()==false` after the scope exits.
6. Run `ModuleImport25Demo.java` with `import module java.base;`; explain the difference between module imports and JPMS `requires`.
7. Run `Hello25.java` with the source launcher, explaining `java.lang.IO` and why not to use old preview `java.io.IO`.
8. Run `Constructor25Demo.java`; adjust it to check null/blank before `super`, then test an illegal `this` access to see the restrictions.
9. Compare **JEP 455 / 488 / 507 / 530 / 532**; note why dominance/exactness changes can force preview snippets to change between releases.
10. Inspect **JEP 480 / 533** and list criteria for cancellation, error propagation, deadlines, and resource lifecycles before trialing Structured Concurrency.
11. Run `java --list-modules` on JDK 27 to confirm `jdk.incubator.vector` exists in the runtime image; explain why presence does not mean finalization.
12. Benchmark a representative workload with **ZGC** and the default collector, recording p95/p99, CPU, and heap headroom. Why omit `-XX:-ZGenerational`?
13. Run `jdeps --jdk-internals` on a sample dependency JAR; sketch a migration from `Unsafe` to `VarHandle`/FFM.
14. Explain why **String Templates** should not appear in Java 23 production demos.
15. Create a table of **min JDK = 21, 24, 25, 27** for each feature in Section 3 and specify the corresponding `--release`.
16. Draft a code review checklist covering: final API? target JDK? preview/incubator? fallback? security/performance tests? vendor support?
17. Explain why `Thread.ofVirtual()`, **final since JDK 21**, should not be counted as a "new Java 23 feature" even though 23's Scoped Values and Structured Concurrency often pair with virtual threads.

### Pre-JDK-Upgrade Inventory Checklist

- [ ] Confirmed **Java 23 shipped Sep 17, 2024** and is not LTS; current reference date is Nov 29, 2026.
- [ ] Verified all **12 JEPs** and their JDK 23/24/25/27 statuses individually.
- [ ] Recommended **`///` Markdown Javadoc** only with `javadoc` ≥23.
- [ ] Adopted **final Gatherers / Class-File API** from JDK 24 without preview flags.
- [ ] Adopted **final Scoped Values, module imports, compact source, flexible constructors** from JDK 25.
- [ ] Avoided teaching **primitive patterns / Structured Concurrency / Vector** as final JDK 27 APIs.
- [ ] Avoided using **withdrawn String Templates** or old preview `java.io.IO` as current standards.
- [ ] Dropped removed `ZGenerational` flags; measured GC on actual JVMs.
- [ ] Planned replacement of deprecated **Unsafe memory-access methods**.
- [ ] Set explicit `javac --release` and **minimum supported JDK**.
- [ ] Configured CI on the exact supported JDK, vendor, container, OS, and CPU.
- [ ] Included security tests and benchmarks wherever runtime, native memory, or concurrency is affected.
- [ ] Established a process to read **Javadoc/release notes of the actual running version**, not just old blog posts.

## 20. Official Sources and Summary

### 20.1. Java 23 Sources

- [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): 12 JEPs, **Sep 17, 2024** milestone, previews/incubators, ZGC/Javadoc/Unsafe, withdrawn String Templates.
- [Oracle JDK 23 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/23/migrate/significant-changes-jdk-release.html): impact on existing code.
- [Oracle Java 23 Language Changes](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): primitive patterns, module imports, implicit classes, constructor bodies.
- [Oracle JDK 23 Javadoc Doc Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): Markdown `///`, `doc-files`, Javadoc tags.
- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): final since 23.
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): ZGC change applied in 23.
- [JEP 471 — Deprecate `sun.misc.Unsafe` Memory Access](https://openjdk.org/jeps/471): deprecation history and replacement APIs.
- [JEP 455](https://openjdk.org/jeps/455), [JEP 466](https://openjdk.org/jeps/466), [JEP 469](https://openjdk.org/jeps/469), [JEP 473](https://openjdk.org/jeps/473), [JEP 476](https://openjdk.org/jeps/476), [JEP 477](https://openjdk.org/jeps/477), [JEP 480](https://openjdk.org/jeps/480), [JEP 481](https://openjdk.org/jeps/481), [JEP 482](https://openjdk.org/jeps/482): starting points of Java 23 previews and incubators.

### 20.2. Sources on Status Evolution Through Java 27

- [Oracle JDK 24 Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): **Class-File API/Gatherers final**, ZGC non-generational removal, Unsafe warnings.
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484), [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): final in JDK 24.
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490), [Oracle ZGC JDK 24](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): `ZGenerational` removed.
- [JEP 498 — Warn on `sun.misc.Unsafe` Memory Access](https://openjdk.org/jeps/498), [Oracle `java` Launcher JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `warn/debug/deny/allow` modes.
- [Oracle JDK 25 Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html): final module imports / compact source / flexible constructors.
- [Oracle JDK 25 `ScopedValue` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): stable scoped value binding.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506), [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511), [JEP 512 — Compact Source Files](https://openjdk.org/jeps/512), [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): final in JDK 25.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): **JEP 532 fifth preview**, **JEP 533 seventh preview**, **JEP 537 twelfth incubator**.
- [Oracle JDK 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): primitive pattern changes 2024–2026.
- [Oracle JDK 27 Java SE & JDK API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/): reference when developing on current JDKs.

### 20.3. Key Takeaways

**Remember:** A feature **discussed in Java 23** is not necessarily a **standardized feature of Java 23**. As of **November 29, 2026**, **JEP 467 Markdown Javadoc** has been final since 23; the **Class-File API and Gatherers** have been final since **JDK 24**; and **Scoped Values, module imports, compact source files, and flexible constructor bodies** have been final since **JDK 25**. Conversely, **primitive patterns (JEP 532)** and **Structured Concurrency (JEP 533)** remain **preview** in **JDK 27**, while the **Vector API (JEP 537)** remains **incubator**. **Generational ZGC** remains appropriate when ZGC is selected, though non-generational mode was removed in 24; **`sun.misc.Unsafe`** memory access needs migration; and preview **String Templates** from earlier releases were withdrawn. When adopting features, **choose a supported JDK, verify status in the target version's Javadoc/JEPs, compile with `--release` matching your minimum JDK, and test on the real runtime** — do not copy 2024 flags or preview APIs into 2026 systems.
