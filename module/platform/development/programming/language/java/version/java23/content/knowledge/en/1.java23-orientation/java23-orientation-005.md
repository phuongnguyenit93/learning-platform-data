# Java 23 as a Knowledge Milestone; Examples Using Newer JDKs Must Specify Their Version

> **Module:** `JAVA_VERSION_JAVA23` · **Chapter:** Java 23 Orientation.
>
> **Objective:** read Java 23 as a **historical milestone to understand modern Java's direction**, identify **standard / preview / incubator / deprecated / newer-JDK-only** features, and write examples and run instructions with **accurate version labels**. The focus is on ideas still applicable today: Markdown Javadoc, tooling, standard libraries, language evolution, dependency management, and runtime upgrades.

**Currency scope: November 29, 2026.** Java 23 was released on **September 17, 2024** with **12 JEPs**. It is a **non-LTS feature release**, not the default choice for long-term new application deployments in late 2026. Many Java 23 ideas became standard APIs/language features in **JDK 24 or JDK 25**; others remain **preview/incubator in JDK 27**. Therefore, **"introduced in Java 23" does not mean "standardized in Java 23" or "usable only on JDK 23"**.

**Authoring and learning principle of this lesson:** every version-dependent example must carry a **JDK label**, its status on that JDK, **compile** commands, **run** commands, preview/incubator requirements if any, and **usage guidance on current JDKs**. Never drop a JDK 27 snippet into a Java 23 lesson and imply it runs on JDK 23.

## 1. Why Treat Java 23 as a Knowledge Milestone?

A Java release retains educational value long after its support cycle ends. Java 23 clearly illustrates the journey from **idea/JEP** to **standardized API/syntax**:

~~~text
                 JDK 23 — Sep 17, 2024
                   /    |       \
                  /     |        \
          Standard     Preview    Incubator
          right at 23   at 23      at 23
            |            |             |
      Markdown Javadoc   |         Vector API
            |            |             |
        Keep using   API may change  Still incubating
            |        across JDKs     through JDK 27
            |
        JDK 24: Class-File API, Stream Gatherers standardized
        JDK 25: module imports, compact source, constructor bodies,
                Scoped Values standardized
        JDK 27: primitive patterns and Structured Concurrency
                still preview; Vector API still incubator
~~~

**Studying the milestone** explains why an API was designed and how it affects applications; **production usage** must be grounded in the **running version**, vendor, maintenance policy, stability level, and real tests.

Three questions must always be kept separate:

1. **In which version did the feature first appear?** For example, `Markdown Documentation Comments` in JDK 23.
2. **What was its status in that version?** `JEP 467` was already standard; `JEP 476` was only a preview.
3. **How is it used today?** Module imports became standard in JDK 25; JDK 23 preview constructs must be recompiled when moving to newer compilers.

### 1.1. Reliable Sources When Versions Change

For every feature, prioritize:

- **OpenJDK JEP**: JEP number, feature title, Release, and Preview/Incubator/Final status.
- **Oracle/OpenJDK JDK release notes** for the **GA** release and **updates**: what actually shipped or was removed.
- **Java Language Updates**, **Javadoc**, and the **API Specification** of the exact release.
- **Migration Guide**: behavioral differences, runtime options, deprecations, and compatibility limits.
- **Actual compiler and JVM**: `javac --version`, `java --version`, testing real sources and deployed artifacts.

Do not treat blog posts, feature slides, or snippets run on **early-access builds** as proof that a feature is standardized once an official JDK ships.

## 2. Four Distinct Statuses to Master

| Status | Meaning | Correct usage |
| --- | --- | --- |
| **Standard / Final** | Supported part of the corresponding Java SE or JDK release | Use per Java API/Language Specification; no `--enable-preview` needed for this feature |
| **Preview** | Experimental syntax/API under JEP 12, **subject to change or withdrawal** | Use only with the exact JDK and `--enable-preview` at compile/run time; re-verify on later JDKs |
| **Incubator** | API inside an incubating module, lacking Java SE standard stability guarantees | Add the module such as `--add-modules jdk.incubator.vector`, check exact JEP docs, and test per JDK |
| **Deprecated for removal** | API marked for potential deletion, no longer a choice for new code | Plan replacement with supported APIs; check runtime warnings and release notes |

**Do not equate:**

- `--enable-preview` applies to **previews** of that exact Java release, **not** a switch for every incubator.
- `--add-modules` resolves incubating modules or modules not resolved by default; it **does not** turn preview language syntax into standard syntax.
- A standard API can be deprecated later; "standard" does not mean immutable forever.
- "Appeared in a JEP" does not guarantee every provider, architecture, framework, or Java distribution supports that feature on the same day.

### 2.1. One Example of Same Name, Different Status

**JEP 473** in **JDK 23** was **Stream Gatherers (Second Preview)**. In **JDK 24**, **JEP 485** standardized Stream Gatherers. Therefore:

- Code using `Stream.gather` **on JDK 23** required preview.
- Code using `Stream.gather` **on JDK 24+** requires no preview because that API is standard.
- Do not write "Stream Gatherers is a Java preview feature" in current materials without specifying **JDK 23**.

## 3. Full Matrix of All 12 Java 23 JEPs and Status Through JDK 27

| JEP in JDK 23 | Feature / status **at JDK 23** | Status and interpretation **through JDK 27** |
| --- | --- | --- |
| **455** | Primitive Types in Patterns, `instanceof`, `switch` — **first preview** | Still **fifth preview** in JDK 27 (**JEP 532**); do not present as standard syntax |
| **466** | Class-File API — **second preview** | **Standard since JDK 24**, **JEP 484** |
| **467** | Markdown Documentation Comments — **standard since JDK 23** | Usable on newer JDKs via `javadoc`; no preview needed |
| **469** | Vector API — **eighth incubator** | **Twelfth incubator** in JDK 27, **JEP 537**; module and API still evolving |
| **471** | Deprecate Memory-Access Methods in `sun.misc.Unsafe` for Removal — **deprecation decision** | From **JDK 24/JEP 498** emits runtime warnings; move to `VarHandle`/FFM, avoid in new code |
| **473** | Stream Gatherers — **second preview** | **Standard since JDK 24**, **JEP 485** |
| **474** | Generational ZGC default when **selecting ZGC** | From JDK 24/**JEP 490** non-generational mode was removed; does not mean ZGC is the global default GC |
| **476** | Module Import Declarations — **first preview** | **Standard since JDK 25**, **JEP 511** |
| **477** | Implicitly Declared Classes and Instance Main Methods — **third preview** | **Standard since JDK 25**, renamed **Compact Source Files and Instance Main Methods**, **JEP 512** |
| **480** | Structured Concurrency — **third preview** | **Seventh preview** in JDK 27, **JEP 533**; signatures/APIs changed and may still change |
| **481** | Scoped Values — **third preview** | **Standard since JDK 25**, **JEP 506**; use JDK 25+'s `java.lang.ScopedValue` API |
| **482** | Flexible Constructor Bodies — **second preview** | **Standard since JDK 25**, **JEP 513** |

**Especially easy to misread:** JDK 23 included **3 active non-preview items** in its JEP set: JEP 467 (Markdown Javadoc), JEP 471 (formal deprecation), and JEP 474 (ZGC default mode change). However, JEP 471/474 are **status/VM changes**, not new language APIs. Never claim all 12 JEPs are previews or all 12 are "final features".

### 3.1. Reading Historical Milestones vs. Current Milestones

For example, a 2024 document states: "The Class-File API is a second preview in JDK 23." That is a **historical fact**.

A guide for JDK 27 users today must state:

> The Class-File API was tested in JDK 23 via JEP 466; **it was standardized in JDK 24 via JEP 484**. The following example uses the **standard JDK 24+ API**.

Similarly, for Structured Concurrency, **do not** swap "preview" for "final" just because it persisted across many JDKs: **JDK 27** release notes still record **seventh preview (JEP 533)**.

## 4. Version-Labeling Rules for Every Code Snippet

In technical documentation, place **metadata directly beside examples**, never leaving readers to guess from a course title:

| Suggested field | Content |
| --- | --- |
| **Example** | File name or functional area |
| **Required JDK** | `23`, `24+`, `25+`, or exact `27` |
| **Status on that JDK** | Standard / Preview / Incubator |
| **Compile command** | `javac` command with matching `--release`/`--enable-preview` |
| **Run command** | `java` command and required options |
| **Compatibility** | Recompilation needed? Did syntax/API change? |
| **Purpose** | Historical study or current project adoption? |

A clear labeling style:

~~~text
[CODE — JDK 23 — STANDARD]
[CODE — JDK 23 — PREVIEW: --enable-preview]
[CODE — JDK 24+ — STANDARD: JEP 485]
[CODE — JDK 25+ — STANDARD: JEP 506]
[DISCUSSION — JDK 27 — SEVENTH PREVIEW: JEP 533]
~~~

**Never use the label `Java 23+`** for code that only compiles on JDK 25+, and avoid `+` if later JDKs introduce breaking changes during a preview phase.

## 5. Example A — Markdown Javadoc: A Standard Feature Directly from JDK 23

**Version:** JDK 23+ · **Status:** Standard · **JEP:** 467 · **Preview flag:** Not required.

Markdown documentation comments use **consecutive lines beginning with `///`**. Standard Javadoc in JDK 23 and later interprets CommonMark Markdown with extensions supporting Javadoc tags and links.

### 5.1. Runnable Code: `LineItem.java`

~~~java
/// An immutable line item of an order.
///
/// - Item code `sku` must not be blank.
/// - `quantity` must not be negative.
///
/// Example:
///
///     LineItem item = new LineItem("SKU-42", 3);
///
/// @param sku system-defined item code
/// @param quantity quantity, greater than or equal to 0
public record LineItem(String sku, int quantity) {
    public LineItem {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
    }
}
~~~

**Run on JDK 23** or newer:

~~~bash
java --version
javac --release 23 -encoding UTF-8 LineItem.java
javadoc -encoding UTF-8 -d docs LineItem.java
~~~

The `record` construct itself has been standard since before JDK 23. The **new JDK 23 part of the example** is the **`///` Markdown Javadoc** format: the `javadoc` tool generates HTML documentation from these lines.

**No `--enable-preview` is needed** to compile or generate Markdown Javadoc on JDK 23+. For apps compiling with `--release 17` on JDK 27, check `javadoc` behavior and build policy; `///` is documentation syntax for **modern tooling**, and does not make newer APIs available on a Java 17 runtime.

### 5.2. Avoiding Mistakes When Writing Markdown Javadoc

- All `///` lines of the same comment must be **adjacent**. An **actual blank line** between two groups breaks the comment; to insert a blank line in the content, write a line containing only `///`.
- Bullets, lists, headings, and code blocks use Markdown formatting; manual HTML is unnecessary in most cases.
- Javadoc block tags such as `@param`, `@return`, and `@throws` remain supported without losing API contract documentation.
- Do not copy a `README.md` directly into source expecting all image paths and links to resolve accurately in Javadoc context; verify link resolution.
- `javadoc` processes comments; it is **not** a security contract analyzer. Parameter and permission notes in docs must match actual code and tests.

**Versioning lesson:** an older source introducing "new Markdown Javadoc in Java 23" remains accurate; however, modern docs **must not call JEP 467 a preview** or tell JDK 27 users to pass an unnecessary flag.

## 6. Example B — Module Import in JDK 23 (Preview), Then Moving to JDK 25 (Standard)

**First version:** JDK 23 · **Status then:** Preview (JEP 476). **Since JDK 25:** Standard (JEP 511).

### 6.1. File `ModuleImport23.java`

~~~java
// JDK 23: module-import was PREVIEW.
// JDK 25+: the same basic syntax is STANDARD.
import module java.base;

public class ModuleImport23 {
    public static void main(String[] args) {
        List<String> values = List.of("gamma", "alpha", "beta");
        System.out.println(values.stream().sorted().toList());
    }
}
~~~

Because `import module java.base;` makes public types exported by that module's packages available by simple name, the source omits a separate `java.util.List` import. However, importing does not create a **named module** or automatically add module dependencies for the application.

**On JDK 23 — JEP 476 Preview:**

~~~bash
# javac/java MUST be from JDK 23.
javac --release 23 --enable-preview ModuleImport23.java
java --enable-preview ModuleImport23
~~~

Expected output:

~~~text
[alpha, beta, gamma]
~~~

**On JDK 25 or later — JEP 511 Standard:** Recompile from source with the target runtime's `javac`:

~~~bash
# JDK 25 or later.
javac --release 25 ModuleImport23.java
java ModuleImport23
~~~

No preview flag is needed for `import module`. When invoking JDK 27's `javac` with `--release 25`, the compiler targets public Java SE 25; do not use this code to assume JDK 27 preview features are also allowed.

### 6.2. Two Things to Avoid

1. **Do not run preview class files built on JDK 23 on JDK 25** and try adding `--enable-preview` to "fix" it. Preview class files are tied to their exact Java release; you **must recompile** from source for the newer JDK.
2. **Do not confuse `import module` with `requires`** in `module-info.java`. `import` controls which type names are visible in a source file; `requires` declares module dependencies/readability when the application is a **named module**.

When multiple modules export the same simple class name, module-import-on-demand can cause ambiguity. In production libraries, use single-type imports or fully qualified names where clarity matters.

## 7. Example C — Stream Gatherers: Standard JDK 24+ Version, Do Not Confuse with JDK 23 Preview

**Code below:** JDK 24+ · **Status:** Standard · **JEP:** 485. **Do not run verbatim under a standard JDK 23 label.**

With Stream Gatherers, you can build custom intermediate operations, such as splitting a stream into fixed-size windows.

**File `Window24.java`:**

~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class Window24 {
    public static void main(String[] args) {
        List<List<Integer>> windows = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(windows);
    }
}
~~~

**Run with JDK 24+**:

~~~bash
javac --release 24 Window24.java
java Window24
~~~

Output:

~~~text
[[1, 2], [3, 4], [5]]
~~~

**Evolution milestone:** JDK 23 had **JEP 473 — Stream Gatherers (Second Preview)**, so code using the API back then followed the preview version; **JDK 24/JEP 485** finalized it. Never copy old preview API examples without checking against the standard API.

**When an app runs on JDK 21:** `Stream.gather` was not in Java SE 21. Write equivalent logic with loops or existing utilities; do not paste Java 24 source into a `--release 21` project and pass `--enable-preview` expecting the new method to appear.

## 8. Example D — Scoped Values: Present Only the Standard JDK 25+ Version

**Code below:** JDK 25+ · **Status:** Standard · **JEP:** 506. **Not a non-preview JDK 23 runnable example.**

Scoped Values propagate a value across a **dynamic scope** during request handling, suited for data like trace IDs or immutable context. JDK 23 introduced the **third preview (JEP 481)**, but production examples should target the final API in **JDK 25**.

**File `ScopedTrace25.java`:**

~~~java
public class ScopedTrace25 {
    private static final ScopedValue<String> TRACE_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TRACE_ID, "trace-42").run(
                ScopedTrace25::logContext);
    }

    private static void logContext() {
        System.out.println(TRACE_ID.get());
    }
}
~~~

**Run with JDK 25+**:

~~~bash
javac --release 25 ScopedTrace25.java
java ScopedTrace25
~~~

Output:

~~~text
trace-42
~~~

**No `--enable-preview` is needed** for `ScopedValue` alone on JDK 25+. However, if the code **also uses `StructuredTaskScope`**, that Structured Concurrency part **remains preview in JDK 27** and requires preview flags separately. **A program combining standard APIs and preview APIs does not become "100% standard".**

**Design warning:** Scoped Values propagate data across a scope; they **do not provide authorization** and do not make sensitive data safe merely by storing it in a context. Context must be immutable or properly controlled, and access permissions must still be enforced at the application boundary.

## 9. Example E — Compact Source Files: Standard Since JDK 25, Do Not Write Like JDK 23

**Code below:** JDK 25+ · **Status:** Standard · **JEP:** 512. The JDK 23/JEP 477 form was only a third preview.

**File `Hello25.java`:**

~~~java
void main() {
    System.out.println("Hello from a compact source file");
}
~~~

**Run on JDK 25+**:

~~~bash
java Hello25.java
~~~

This is a **compact source file** with an instance main method, **requiring no enclosing class declaration**. Source-file launcher mode in `java` dates back to JDK 11; what became standard in JDK 25 is this learner-friendly source/entry-point form.

JDK 23 called it **Implicitly Declared Classes and Instance Main Methods (Third Preview, JEP 477)**. **Do not call JDK 25 code "a Java 23 preview"** when using it in late 2026.

### 9.1. Changes to `IO` Must Not Be Carried Verbatim from Old Previews

During experimentation, I/O helpers changed across JDKs. **JDK 25/JEP 512** places class `IO` in `java.lang` and **no longer automatically static-imports** `println`/`readln` into compact source files. To use this helper on JDK 25+:

~~~java
void main() {
    IO.println("Hello");
}
~~~

Or use `System.out.println` as in the primary example to avoid depending on auto-import behavior from old previews. **Never present `java.io.IO` from a JDK 24 preview article as if it were the standard JDK 27 API.**

## 10. Two Tracks Still Evolving Through JDK 27: Do Not Paste JDK 23 Preview Code

### 10.1. Primitive Types in Patterns, `instanceof`, `switch`

- **JDK 23:** JEP 455 — first preview.
- **JDK 24:** JEP 488 — second preview.
- **JDK 25:** JEP 507 — third preview.
- **JDK 26:** JEP 530 — fourth preview.
- **JDK 27:** JEP 532 — **fifth preview**.

The feature extends pattern matching and `switch` to primitive types with rules around conversions, exhaustiveness, and matching. **It should not be described as finalized Java SE syntax in JDK 27.**

If prototyping on JDK 27:

~~~bash
# Illustrates FLAGS, not a JDK 23 source sample.
javac --release 27 --enable-preview PrimitivePatterns27.java
java --enable-preview PrimitivePatterns27
~~~

`PrimitivePatterns27.java` is a **placeholder name for a separate lab**, not an included file in this lesson. Verify JEP 532 / JLS syntax for **JDK 27** before writing source. Do not bring a JEP 455 preview snippet from JDK 23 to JDK 27 assuming zero edits.

### 10.2. Structured Concurrency

- **JDK 23:** JEP 480 — third preview.
- **JDK 24:** JEP 499 — fourth preview.
- **JDK 25:** JEP 505 — fifth preview.
- **JDK 26:** JEP 525 — sixth preview.
- **JDK 27:** JEP 533 — **seventh preview**.

The idea of **managing the lifecycle of a group of tasks as one unit** remains valuable: a parent task coordinates waiting, cancellation, and error handling for child tasks. Yet **the `StructuredTaskScope` API and details changed across previews**.

Therefore, for an orientation lesson:

- Explain the **principles**: structured lifetime, cancellation, error propagation, observability.
- If writing sample code, **tie it to JDK 27 + JEP 533**, using that version's exact Javadoc/JEP with preview enabled.
- Never show old-JDK `StructuredTaskScope.ShutdownOnFailure` examples as a recipe usable verbatim on JDK 27.
- If previews are disallowed in production, structure tasks using existing standard APIs without labeling them JEP 533.

### 10.3. Vector API

- **JDK 23:** `jdk.incubator.vector` — JEP 469, eighth incubator.
- **JDK 27:** JEP 537, twelfth incubator.

**Never present the Vector API as standard Java SE in JDK 27.** The incubator evolves alongside Project Panama/Valhalla and CPU optimizations; depending on the application, measure real performance and retain a fallback.

If testing the incubating module on a supporting JDK:

~~~bash
# Sample commands assuming the module exists in the active JDK.
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
~~~

`VectorDemo.java` is only a **placeholder for a separate exercise**. Do not substitute `--enable-preview` for `--add-modules`; if an app also uses a preview feature, supply the flags for **both groups**.

## 11. JDK 23 Runtime Changes That Still Matter: ZGC and Unsafe

### 11.1. JEP 474: Generational ZGC Default **When Choosing ZGC**

In JDK 23, JEP 474 changed **ZGC's default mode** to **generational**. However:

~~~text
Does NOT mean:
  JDK 23 uses ZGC as the default garbage collector for every program.

What IS true:
  When an application selects ZGC, generational mode is the default in JDK 23.
~~~

As of **JDK 24/JEP 490**, **non-generational ZGC was removed**. On modern runtimes, pass `-XX:+UseZGC` when choosing ZGC and check GC logs; stop writing configs relying on toggling the old mode with `ZGenerational`.

~~~bash
# Example on JDK 24+ once the application has decided to use ZGC.
java -XX:+UseZGC -Xlog:gc -jar app.jar
~~~

The command above illustrates **configuration policy**, not a universal benchmark across workloads; `app.jar` is a placeholder. A workload may fit G1 better than ZGC; choose based on pause times, CPU, heap size, throughput, and memory headroom. **JDK 27/JEP 523** even sets G1 as the default collector across all environments rather than making ZGC the default.

### 11.2. JEP 471: Beginning the Removal of Unsafe Memory-Access Dependencies

**JDK 23/JEP 471** marked **`sun.misc.Unsafe` memory-access methods** as deprecated for removal. **JDK 24/JEP 498** added runtime warnings for calls within the affected set.

Supported, **standardized replacements**:

| Legacy need | Preferred modern API | Why |
| --- | --- | --- |
| Field/array access, CAS, access modes | `VarHandle` / `java.util.concurrent.atomic` | Clear memory-ordering model and type safety |
| Off-heap allocation and access | `java.lang.foreign.MemorySegment`, `Arena` | Explicit bounds/lifetime; FFM finalized in JDK 22 |
| Java object serialization / performance hacks | Maintained library versions and standard APIs | Avoids coupling to JVM object layouts/internals |

Run `jdeps --jdk-internals` to scan static dependencies, paired with runtime testing via `--sun-misc-unsafe-memory-access=debug` when locating call sites on JDK 24+. Never treat `--sun-misc-unsafe-memory-access=allow` as a long-term migration solution.

**Keep milestones exact:** JDK 23 **deprecated**, JDK 24 **added runtime warnings**. Saying "JDK 23 emits JEP 498-style runtime warnings by itself" is version-inaccurate.

## 12. Java 23-Related Practices: What to Use and What to Avoid Today

| Area | What to do in new projects | What to avoid |
| --- | --- | --- |
| Markdown Javadoc | Write clear `///` comments and `@` tags in API docs | Mistaking it for preview and adding needless flags |
| Module imports | Use final **JDK 25+** syntax where it improves readability | Copying JDK 23 preview snippets without checking name resolution |
| Stream Gatherers | Use standard **JDK 24+** API for suitable intermediate ops | Permanently leaving `--enable-preview` on just for Gatherers |
| Class-File API | Use standard **JDK 24+** API for bytecode tooling | Blindly relying on older JEP 466 preview APIs |
| Scoped Values | Use standard **JDK 25+** API with explicit scope | Keeping JDK 23 preview signatures without checking breaking changes |
| Compact source files | Use **JDK 25+** for scripts/teaching | Assuming every class should drop enclosing class declarations |
| Flexible constructor bodies | Use standard **JDK 25+** syntax when pre-`super(...)` setup is needed | Copying Java 23 preview code without verifying constructor rules |
| Primitive patterns | Treat as **JDK 27 preview**, respecting policy | Advertising as standard and building without flags |
| Structured Concurrency | Learn semantics, test JDK 27 preview with tests | Putting preview `StructuredTaskScope` in libraries disallowing breaking changes |
| Vector API | Benchmark the incubating API with a fallback | Assuming vectorization is always faster on every CPU/JDK |
| ZGC | Measure with tooling; remember generational-only on newer JDKs | Keeping removed non-generational flags |
| Unsafe memory access | Migrate to `VarHandle`/FFM or update libraries | Keeping unsupported internal APIs |

### 12.1. An Example of "Not a Java 23 Bug, Yet Still Not for Use"

**String Templates** previewed in **JDK 21/22** yet **is not among the 12 JEPs of JDK 23**, because the earlier preview design was withdrawn from this release track. Never include old `STR."..."` snippets in a Java 23 lesson labeled "Java 23 standard". When string formatting is needed today, use supported APIs like `String.format`, `formatted`, or maintained templating engines depending on escaping and security requirements.

## 13. Strategy for Running Examples on the Exact Release

### 13.1. Verify the Actual Active JDK

~~~bash
java --version
javac --version
javadoc --version
~~~

Also check `JAVA_HOME` and PATH inside terminals, IDEs, CI runners, build tools, and Docker images. `java` and `javac` can come from **two different JDKs**; running on a different JVM can yield different behavior.

### 13.2. Test Command Table by JDK

| Target | Compile | Run | Status |
| --- | --- | --- | --- |
| Markdown Javadoc JDK 23 | `javac --release 23 LineItem.java` | `javadoc -d docs LineItem.java` | JDK 23 standard |
| Module Import JDK 23 | `javac --release 23 --enable-preview ModuleImport23.java` | `java --enable-preview ModuleImport23` | JDK 23 preview |
| Gatherers JDK 24 | `javac --release 24 Window24.java` | `java Window24` | JDK 24 standard |
| Module Import JDK 25 | `javac --release 25 ModuleImport23.java` | `java ModuleImport23` | JDK 25 standard, **recompile** |
| Scoped Values JDK 25 | `javac --release 25 ScopedTrace25.java` | `java ScopedTrace25` | JDK 25 standard |
| Compact Source JDK 25 | `java Hello25.java` (source launcher) | Same command | JDK 25 standard |
| Structured Concurrency JDK 27 | `javac --release 27 --enable-preview ...` | `java --enable-preview ...` | JDK 27 preview; source follows JEP 533 |

**These commands assume `javac`/`java` match the target.** For example, do not run `javac --release 25` on a JDK 23 compiler expecting it to understand release 25 source. Furthermore, a Java 23 preview class file **must not be treated as binary portable** to Java 25/27; the right step is **recompiling source** against the final API.

### 13.3. Incubators Follow a Different Command Pattern

When using `jdk.incubator.vector`:

~~~bash
# Use with a JDK providing this incubating module.
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
~~~

Never confuse `--add-modules` with `--enable-preview`: they solve two distinct problems. If source also uses preview syntax, compiler and runtime need both sets of flags; never apply one flag universally across all JEPs.

### 13.4. Why `javac --release` Is Not Magic

`javac --release N` constrains the source/language/API target **within what the compiler supports**. It **does not**:

- Backport new JDK 24 APIs into a JDK 21 runtime.
- Turn a JDK 23 preview class into a standard JDK 27 class.
- Alter the runtime's GC, tzdb, security providers, or module system.
- Run benchmarks on the learner's behalf.
- Guarantee compatibility of native or third-party dependencies.

Always pair **compile checks** with **runtime/integration checks**, especially when deploying on a different JDK than the build machine.

## 14. Distinguishing Three Compatibility Layers During a JDK Upgrade

~~~text
                    Source Code
                        │
         ┌──────────────┴─────────────┐
         │                            │
  Compile-time checks           Dependency analysis
         │                      jdeps / jdeprscan
         │                            │
         └──────────────┬─────────────┘
                        │
                    JVM target
                        │
          Startup + module linkage + flags
                        │
       Integration / security / regression tests
                        │
             Measure GC, latency, memory
~~~

| Layer | Question | A Java 23 → modern JDK example |
| --- | --- | --- |
| **Source** | Does the syntax/API still compile? | 23 preview module import finalized in 25; recompile and possibly update imports |
| **Binary** | Do previously built class files still load/link? | Preview class files are version-locked; never run 23 preview binaries on JDK 27 |
| **Behavioral** | Are runtime results/semantics still valid? | ZGC generational-only in JDK 24; Unsafe warnings; locale/tzdb updates |
| **Operational** | Are the runtime, flags, containers, and libraries supported? | JDK 23 is non-LTS; select a JDK with a maintenance/security patch policy |

In particular, **JDK 25 is LTS** among vendors offering corresponding LTS support programs; JDK 27 is a newer feature release. When selecting a production runtime, **read the exact vendor and patch support policy**, never relying solely on GA dates or the "LTS" label.

## 15. A Reusable Version-Note Template for Teams

For every example involving previews or incubators, store a small metadata block beside the source or inside documentation:

~~~yaml
lesson: "Markdown Javadoc"
introduced_in: 23
jdk_for_example: 23
status_on_example_jdk: "standard"
preview_flag_required: false
current_status_at_jdk_27: "standard"
minimum_supported_jdk: 23
source_file: "LineItem.java"
compile: "javac --release 23 LineItem.java"
verify: "javadoc -d docs LineItem.java"
~~~

This is a **sample metadata template for learners**, **not a new YAML file created in the module**. Keep `minimum_supported_jdk` distinct from `jdk_for_example`: a JEP appearing in JDK 23 does not mean a project supporting back to Java 8 can directly call that feature.

For a preview example:

~~~yaml
lesson: "Module Imports — historical preview"
introduced_in: 23
jdk_for_example: 23
status_on_example_jdk: "preview"
preview_flag_required: true
current_status_at_jdk_27: "standard since 25"
source_file: "ModuleImport23.java"
compile: "javac --release 23 --enable-preview ModuleImport23.java"
run: "java --enable-preview ModuleImport23"
migration: "Recompile with JDK 25+ without preview"
~~~

**Rule:** metadata must accompany the actual prose. If borrowing an example from JDK 25, state **JDK 25+** explicitly in the text—not hidden only in YAML or a filename the reader might miss.

## 16. A Practical Learning Plan for Java 23

A recommended learning sequence:

1. **Milestones and statuses**: review the 12 JEPs and separate standard/preview/incubator/deprecation.
2. **Markdown Javadoc — JDK 23 standard**: write API docs and run `javadoc`.
3. **Stream Gatherers / Class-File API — JDK 24 standard**: practice the final APIs without relying on older previews.
4. **Module imports / compact source / flexible constructor bodies / Scoped Values — JDK 25 standard**: solve practical tasks using standard APIs.
5. **Structured Concurrency / primitive patterns — JDK 27 preview**: study design goals and experiment per latest JEPs without relying on old preview binaries.
6. **Vector API — JDK 27 incubator**: explore only when workloads require SIMD and CPU measurements are planned.
7. **ZGC and Unsafe**: review operational changes and clean up legacy flags and dependencies before upgrading.
8. **Tooling / CI**: `javac --release`, `jdeps --jdk-internals`, `jdeprscan`, and integration tests on actual JDKs.

This approach captures **Java 23's value as a milestone** while keeping materials **accurate for current JDKs**.

## 17. Frequent Misinterpretations

| False statement | Accurate understanding |
| --- | --- |
| "Being in a JDK 23 JEP means it is Java 23 standard." | JDK 23 includes standard, preview, incubator, deprecation, and runtime changes |
| "`Stream.gather` is still preview in Java 27 because it previewed in Java 23." | Stream Gatherers **became standard in JDK 24** |
| "Class-File API debuted in Java 23, so all JEP 466 examples run unchanged on JDK 27." | JEP 466 was preview; use **standard JEP 484 from JDK 24** |
| "Module imports always need `--enable-preview`." | Needed only in JDK 23/24; **standard in JDK 25+** |
| "Scoped Values stay preview forever." | **Standard in JDK 25**; paired Structured Concurrency remains preview if used |
| "Structured Concurrency is final because it previewed many times." | **Seventh preview in JDK 27**, JEP 533 |
| "The Vector API became Java SE standard after 12 incubators." | **Still incubator in JDK 27** |
| "Primitive type patterns became final in JDK 27." | **Fifth preview in JDK 27**, JEP 532 |
| "JDK 23 defaults to running ZGC." | JEP 474 only changed **ZGC's mode when ZGC is selected** |
| "Since JDK 23, every Unsafe call triggers runtime warnings." | JDK 23 **deprecated the methods**; **JDK 24 JEP 498** added runtime warnings |
| "JDK 27's `--enable-preview` runs preview classes built on JDK 23." | Previews are release-locked; **recompile** |
| "Java 23 is non-LTS, so its knowledge has zero value." | Markdown Javadoc remains standard, and many JEPs stabilized in JDK 24/25 |
| "`java --source 23` equals `javac --release 23`." | The `java` source launcher and `javac` compiler have distinct options and roles |
| "Put all examples into one Java 23 file and run them together." | Separate examples by **version/API status**, especially evolving previews |
| "String Templates is a standard Java 23 feature." | The earlier preview was withdrawn; do not put `STR` examples in current code |

## 18. Version Verification Suite for Documentation and CI

To keep a course maintainable across new Java releases, design a **test matrix**:

| Test | JVM/compiler | Content | Expected outcome |
| --- | --- | --- | --- |
| T01 | JDK 23 | `javadoc -d docs LineItem.java` | Generates HTML from `///` without preview |
| T02 | JDK 23 | Compile `ModuleImport23` **without** preview | Compiler rejects preview syntax |
| T03 | JDK 23 | Compile `ModuleImport23` **with** preview | Compiles/runs, prints `[alpha, beta, gamma]` |
| T04 | JDK 24 | Standard `Window24` | Prints `[[1, 2], [3, 4], [5]]` |
| T05 | JDK 25 | Recompile `ModuleImport23` without preview | Succeeds via standard JEP 511 |
| T06 | JDK 25 | `ScopedTrace25` | Prints `trace-42` |
| T07 | JDK 25 | `Hello25.java` | Runs without preview |
| T08 | JDK 27 | Write and compile primitive patterns JEP 532 source | Requires preview flags, matching source version |
| T09 | JDK 27 | Build Structured Concurrency JEP 533 | Still preview; avoid unverified legacy snippets |
| T10 | JDK 27 | Check Vector API module | Still incubating; requires module per JDK policy |
| T11 | JDK 24+ | Runtime test invoking Unsafe memory access | Observe JEP 498 warnings/call sites |
| T12 | JDK 24+ | Select ZGC | Generational-only; avoid legacy non-gen options |
| T13 | Target JDK | `jdeps --jdk-internals` + `jdeprscan` | Inventory third-party dependencies |
| T14 | Target JDK | Startup + integration + performance | Verify behavioral compatibility |

**Why not run the test matrix only on JDK 27?** That checks modern applicability, yet **cannot verify** whether a "JDK 23 preview" claim used accurate 2024 syntax and flags. For historical verification, run **JDK 23 in an isolated lab**, never as a new production runtime.

### 18.1. Suggested Test Report Format

~~~text
Example: ModuleImport23
Claim: preview JDK 23, standard JDK 25+
Environment:
  JDK23: build/vendor = ...
  JDK25: build/vendor = ...
Files:
  ModuleImport23.java
Evidence:
  javac 23: preview required = yes
  javac 25: preview required = no
  output: [alpha, beta, gamma]
Migration:
  recompile from source on JDK25+
Result:
  pass / fail / skipped with reason
~~~

Never record `pass` if tests were not actually run. This lesson provides **commands and expected outputs**, whereas real QA requires the matching JDKs and a dedicated CI environment.

## 19. Practice Exercises and Review Questions

**Exercise 1 — Classification.** Among JDK 23's 12 JEPs, identify one standard JEP, one language preview, one library preview, one incubator, and one deprecation JEP. Explain why all of them appear in release notes.

**Exercise 2 — Markdown Javadoc.** Create `LineItem.java` using `///`, Markdown headings, a list, and `@param`. Run `javadoc` and inspect the generated HTML; try inserting a blank line **without `///`** to observe how the comment breaks.

**Exercise 3 — JDK 23 Preview.** Compile `ModuleImport23.java` once without preview and once with preview. Record the compiler diagnostics. Why does the code no longer need `--enable-preview` when recompiled with JDK 25?

**Exercise 4 — Comparing Preview vs. Final API.** Look up JEP 473 (JDK 23) and JEP 485 (JDK 24). Write `Window24.java` and explain why its version label must be JDK 24+.

**Exercise 5 — Scoped Values.** Run `ScopedTrace25.java` on JDK 25+ and describe when the binding exists. Should it replace user permission checks? Why or why not?

**Exercise 6 — Compact Source.** Run `Hello25.java` on JDK 25; change it to `IO.println` and explain why `IO` is no longer auto-static-imported as in earlier preview articles.

**Exercise 7 — JDK 27 Release.** Check release notes and classify **JEP 532**, **JEP 533**, and **JEP 537**. Write three accurate example labels `[CODE/DISCUSSION — JDK ...]`; do not label them "standard".

**Exercise 8 — ZGC.** A JDK 23 JVM options file has `-XX:+UseZGC` and `-XX:-ZGenerational`. What no longer works on JDK 24+? Test startup on the target runtime and fix the config per release notes.

**Exercise 9 — Unsafe.** Distinguish JEP 471 (JDK 23) from JEP 498 (JDK 24). Outline how to locate dependent libraries calling `Unsafe` via `jdeps` and runtime diagnostics.

**Exercise 10 — Writing Metadata.** For an example introducing the `ClassFile` API, fill in: `introduced_in`, `jdk_for_example`, `status_on_example_jdk`, `preview_flag_required`, and `migration`. Pick JDK 24+ as the standard target rather than borrowing JDK 23 preview.

**Exercise 11 — Upgrading.** A project builds for Java 21; a developer finds a JDK 25 module-import example and copies it into source targeting 21. Why doesn't `--enable-preview` help? Propose two options: raising the target per policy or keeping existing Java 21 standard imports.

**Exercise 12 — Documentation Review.** Flag which statements must be corrected: "Scoped Values were preview in Java 23", "Scoped Values remain preview in Java 27", "Javadoc Markdown has been standard since Java 23", "Structured Concurrency is standard in Java 27". Justify each finding with JEP/version details.

## 20. Official Sources by Milestone

1. [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/) and [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): 12 JEPs, Sep 17, 2024 GA date, and original status.
2. [Oracle — Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-23.html): overview of language, library, tools, deprecations, and runtime.
3. [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) and [Oracle JDK 23 Javadoc Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): `///` standard in JDK 23.
4. [OpenJDK JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476) and [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): preview JDK 23, final JDK 25.
5. [OpenJDK JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) and [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): preview JDK 23, final JDK 25.
6. [OpenJDK JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466) and [JEP 484 — Class-File API](https://openjdk.org/jeps/484): standard JDK 24.
7. [OpenJDK JEP 473 — Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) and [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): standard JDK 24.
8. [OpenJDK JEP 481 — Scoped Values (Third Preview)](https://openjdk.org/jeps/481) and [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): standard JDK 25.
9. [OpenJDK JEP 482 — Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) and [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): standard JDK 25.
10. [OpenJDK JEP 455 — Primitive Types in Patterns](https://openjdk.org/jeps/455) and [JEP 532 — Fifth Preview](https://openjdk.org/jeps/532): still preview in JDK 27.
11. [OpenJDK JEP 480 — Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480) and [JEP 533 — Seventh Preview](https://openjdk.org/jeps/533): still preview in JDK 27.
12. [OpenJDK JEP 469 — Vector API (Eighth Incubator)](https://openjdk.org/jeps/469) and [JEP 537 — Twelfth Incubator](https://openjdk.org/jeps/537): still incubator in JDK 27.
13. [OpenJDK JEP 471 — Deprecate Unsafe Memory-Access Methods for Removal](https://openjdk.org/jeps/471), [JEP 498 — Runtime Warnings](https://openjdk.org/jeps/498): verifying JDK 23 deprecation vs. JDK 24 warnings.
14. [OpenJDK JEP 474 — Generational ZGC by Default](https://openjdk.org/jeps/474), [JEP 490 — Remove Non-Generational ZGC](https://openjdk.org/jeps/490): collector flag history and upgrade path.
15. [Oracle — Significant Changes JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html), [JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): checking stabilized features and active previews/incubators.
16. [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html), [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): JEP status on current runtimes.
17. [Oracle — ScopedValue JDK 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): sample code using the current standard API.
18. [Oracle — JEP 12: Preview Features](https://openjdk.org/jeps/12) and [OpenJDK — JEP 11: Incubator Modules](https://openjdk.org/jeps/11): why release pins and mode-specific run commands are mandatory.

**Key takeaway:** **Java 23 is a knowledge milestone, not a universal version stamp for new examples.** **Markdown Javadoc has been standard since JDK 23**; **Class-File API and Stream Gatherers became standard in JDK 24**; **Module Imports, Compact Source Files, Flexible Constructor Bodies, and Scoped Values became standard in JDK 25**; while **Primitive Patterns and Structured Concurrency remain preview and the Vector API remains incubator in JDK 27**. Always document **version, status, compile/run commands, compatibility limits, and migration paths** right beside every example, and select a maintained runtime for deployments.
