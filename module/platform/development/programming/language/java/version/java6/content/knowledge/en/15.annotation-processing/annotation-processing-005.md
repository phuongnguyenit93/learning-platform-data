# RoundEnvironment and Processing Rounds in Java Annotation Processing

## 1. Objective: Understanding Why One Compilation Has Multiple Processing Rounds

Standard Java annotation processing (JSR 269) allows a tool to run **during compilation** to read a source code model, validate annotations, generate additional source or class files, and emit diagnostics. This differs fundamentally from JVM reflection after a program is already running.

A key question: if a processor generates a new Java file, that new file might itself contain annotations requiring further processing. Java solves this with a sequence of **processing rounds**. In each round, the compiler passes the processor a `RoundEnvironment` object describing the elements belonging to the current round and the processing state.

**The right mental model:**

~~~text
Initial input: Seed.java with @Generate(2)
             |
             v
Round 1: compiler passes Seed in RoundEnvironment
         processor generates Stage1.java with @Generate(1)
             |
             v
Round 2: compiler inspects newly generated Stage1.java
         processor generates Stage2.java with @Generate(0)
             |
             v
Round 3: compiler inspects Stage2.java
         processor creates no new files
             |
             v
Final round: processingOver() == true
             |
             v
javac completes compiling all eligible sources
             |
             v
.class files ready for the application to load and run
~~~

This lesson focuses on **`RoundEnvironment`, the round mechanism, and processor responsibilities**. All examples use the `javax.annotation.processing`, `javax.lang.model`, and `javax.tools` APIs **still supported in modern Java**; none rely on the obsolete standalone `apt` tool. Examples are compatible with **Java 17 and later**, with explicit processing activation so they work on JDK 23+ as well.

## 2. Objects Involved in an Annotation Processing Task

A processor typically extends `AbstractProcessor` and follows this lifecycle:

1. The compiler locates and instantiates the configured processor.
2. The compiler calls `init(ProcessingEnvironment)` **once** per instance; in `AbstractProcessor`, the environment is stored in `processingEnv`.
3. The compiler runs successive processing rounds, potentially calling `process(Set<? extends TypeElement>, RoundEnvironment)` multiple times on the **same processor instance**.
4. The processor queries `RoundEnvironment`, uses `Element`/`TypeMirror` to inspect the model, and may create files via `processingEnv.getFiler()`.
5. When no more inputs require processing in a subsequent round, the compiler invokes a **final round**; processing concludes.

| Concept / API | Primary Role |
| --- | --- |
| `Processor` / `AbstractProcessor` | Declares supported annotations and processes them across rounds |
| `ProcessingEnvironment` | Services shared across the compilation task: `Filer`, `Messager`, `Elements`, `Types`, options |
| `RoundEnvironment` | View **scoped to the current round**, not the entire project in every round |
| `Element`, `TypeElement` | Model of Java declarations; not an application instance or runtime `Class<?>` |
| `Filer` | Creates sources/classes/resources and coordinates with the compiler to feed new sources/classes into later rounds |
| `Messager` | Emits NOTE/WARNING/ERROR messages attached to element context |
| `@SupportedAnnotationTypes` | Declares the annotation types the processor supports |
| `@SupportedSourceVersion` or `getSupportedSourceVersion()` | Declares the language version supported by the processor |

`RoundEnvironment` **is not a global state holder**. Each `process` call receives information for the round currently being evaluated. Conversely, instance fields on the processor can retain data across rounds, since the same instance may be invoked repeatedly.

## 3. Four Key APIs of RoundEnvironment

`javax.annotation.processing.RoundEnvironment` provides:

| Method | Exact Meaning |
| --- | --- |
| `getRootElements()` | Returns the root elements **participating in the current round**, including top-level declarations of the relevant compilation units. These can be types, packages, or modules—not solely annotated classes. |
| `getElementsAnnotatedWith(SomeAnnotation.class)` | Returns elements within the **current round's scope** annotated with the queried annotation. May include fields, methods, constructors, parameters, or record components inside root types. |
| `processingOver()` | `true` when types generated in the current round **will not be evaluated in a subsequent processing round**; used to identify the final round. |
| `errorRaised()` | `true` if the **preceding processing round** raised an error; **not** an "any error in the current round" flag. |

### 3.1. getRootElements() Does Not Mean "Every Class in the Project"

In the first round, the root set typically contains the input declarations passed to the compiler task. When a processor generates new sources, the roots of the next round correspond to declarations generated in the previous round. A single root may contain many members and annotations.

In the hands-on example below: Phase B passes only `Seed.java` as source input, so `getRootElements()` successively contains `Seed`, `Stage1`, and `Stage2` across the three non-final rounds. If `Main.java` were also included in that same compile command, round 1 would include `Main` as well; never treat a single fixture's log as an invariant rule for every program.

**Do not use `getRootElements().isEmpty()` to infer the final round.** Completion status is explicitly communicated via `processingOver()`. A round may have no elements annotated with the annotations a processor cares about and the processor can still be invoked.

### 3.2. getElementsAnnotatedWith() Is Round-Scoped

With:

~~~java
for (Element element : round.getElementsAnnotatedWith(Generate.class)) {
    // Inspect elements annotated with @Generate in this round
}
~~~

this is an **illustrative snippet inside `process(...)`**, not a standalone program.

The result is not every class annotated in earlier rounds. Round 2 of the example sees the newly generated `Stage1`, rather than repeating `Seed` from Round 1. If you need to aggregate information across rounds, the processor must **accumulate the required state itself** and keep sufficient data for its output.

Two common overloads:

~~~java
round.getElementsAnnotatedWith(Generate.class);
round.getElementsAnnotatedWith(
        processingEnv.getElementUtils().getTypeElement("demo.Generate"));
~~~

These are **code excerpts**. The first overload takes a `Class<? extends Annotation>` for an annotation type known to the processor; the second takes a `TypeElement` from the compiler model. If a processor inspects annotation types dynamically or wants to avoid loading the annotation class itself, the `TypeElement`/`AnnotationMirror` approach is often preferable.

Modern releases also offer `getElementsAnnotatedWithAny(...)` to obtain the union across multiple annotation types. Do not interpret a set of roots as "every annotation across all dependencies"; `RoundEnvironment` scopes declarations to those **included in this round**.

### 3.3. processingOver() Signals the Final Round

Handle the final round before generating sources:

~~~java
if (round.processingOver()) {
    // Finalize statistics, checks, and emit diagnostics if needed.
    return true;
}
~~~

This is a **snippet inside a processor**. Types generated during the final round **have no subsequent processing round to inspect them**, so the safe design is to finish generating any sources that need further compilation or processing **before the final round**. If you need to write a final summary resource, you may do so in the final round as long as you obey `Filer` rules and do not expect the compiler to process annotations from that resource.

The "final round" is not simply a fixed number like 2 or 3. The number of rounds depends on inputs, active processors, and generated files.

### 3.4. errorRaised() Reports Errors from the *Previous* Round

By contract, `round.errorRaised()` returns `true` when **an error was raised in the previous round**. It is not guaranteed to return `true` immediately after the processor calls `Messager.printMessage(Diagnostic.Kind.ERROR, ...)` in the current round.

Diagnostic logic example:

~~~java
System.out.println("previous-round-error=" + round.errorRaised());
if (round.processingOver() && round.errorRaised()) {
    // Detected an error from an earlier round;
    // do not assume the build result is valid.
}
~~~

In our lab example there are no compile errors, so every round prints `errorPrevious=false`. Never rely on `errorRaised() == false` as a guarantee that the **entire compilation** will succeed; the compiler can still report other errors after processing finishes.

## 4. When Does a New Round Occur?

Under `Processor` and `Filer` semantics:

1. Initial task inputs are treated as the output of a hypothetical **"round 0"**; the first processing round receives them.
2. Processors may create Java sources via `Filer.createSourceFile(...)` or class files via `Filer.createClassFile(...)`.
3. Once the corresponding writer or output stream is **closed**, these new source/class files are examined by the tool in the next processing round.
4. Processors already invoked in an earlier round continue to be called in later rounds, including the **final round**, even if no matching annotation types remain in that round.
5. When no more new sources or classes need examination in another round, the tool runs the final round and concludes annotation processing; unless `-proc:only` is active, normal compilation continues to completion.

**Important:** `Filer.createResource(...)` creates auxiliary resources (text, JSON, service files, etc.) and does not add new sources or classes requiring another processing round. When you need continued annotation processing, generate **Java sources or classes** using the dedicated APIs rather than expecting a resource write to trigger a new round.

### 4.1. Files Must Be Closed Promptly

When creating a file:

~~~java
try (Writer w = processingEnv.getFiler()
        .createSourceFile("demo.GeneratedType", originatingElement)
        .openWriter()) {
    w.write("package demo; public final class GeneratedType {}");
}
~~~

This is an **illustrative snippet inside `process`**, where `originatingElement` is an `Element` obtained from the compiler. `try-with-resources` guarantees the writer is closed, signaling to the tool that the file is complete and eligible for the next round.

`originatingElement` does not automatically annotate the file; it supplies provenance metadata helpful to build systems and incremental processing. When a processor aggregates from multiple sources, multiple appropriate originating elements can be passed.

### 4.2. Each File Name Is Created Once per Processing Run

`Filer` forbids a processor from recreating a file with the same path or type within the same processing run. Calling `createSourceFile("demo.Stage1", ...)` a second time for the same name in the same run typically throws `FilerException`. This error can occur when:

- A processor re-processes an old element without tracking state;
- Two different processors attempt to create the same fully qualified type;
- Generated type names are not sufficiently unique;
- A processor tries to create a file colliding with an input compilation unit.

Do not "fix" this by catching `FilerException` and silently ignoring every case. Instead, generate deterministic names, track what has been created, and report errors explicitly. Running **a fresh build** over stale artifacts on disk is a separate issue: clean outputs or manage incremental builds properly so previous-generation sources/classes do not linger.

### 4.3. Avoid Infinite Generation Loops

If a processor continually emits a new class in every round bearing an annotation that triggers the processor again, the compiler will execute excessive rounds, risking resource exhaustion and build failures. Generator design must include a **termination condition**: bounding steps, marking items processed, or generating types without annotations that re-trigger the generator.

The example below uses `@Generate(2)`, decrementing to `1` and `0`. When the value reaches `0`, the processor emits no new file, making the subsequent round the final round.

## 5. Complete Hands-On Lab: Tracing Four Processing Rounds

The lab uses **4 source Java files** across two compilation phases and one execution phase (producing 2 additional generated Java files). It runs on **JDK 17+**, requiring no Maven, Gradle, or external libraries.

Structure:

~~~text
round-demo/
└── src/
    └── demo/
        ├── Generate.java
        ├── ChainProcessor.java
        ├── Seed.java
        └── Main.java
~~~

The four source files are listed below; `Stage1.java` and `Stage2.java` will later be generated by the compiler in `generated`, so **do not write them by hand**.

### 5.1. Defining the Compile-Time-Only Annotation

File `src/demo/Generate.java`:

~~~java
package demo;

import java.lang.annotation.*;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface Generate {
    int value();
}
~~~

`@Retention(SOURCE)` is sufficient for the processor to query the annotation during compilation, even though runtime Java reflection will not see it on `Seed.class`. `value()` specifies the remaining generation steps to ensure termination.

### 5.2. Processor Logging Each Round and Generating the Next Type

File `src/demo/ChainProcessor.java`:

~~~java
package demo;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import java.util.stream.Collectors;
import javax.annotation.processing.*;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.*;

@SupportedAnnotationTypes("demo.Generate")
public final class ChainProcessor extends AbstractProcessor {
    private int roundNumber;

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        roundNumber++;
        String roots = round.getRootElements().stream()
                .map(e -> e.getSimpleName().toString())
                .sorted()
                .collect(Collectors.joining(","));
        if (roots.isEmpty()) roots = "none";

        System.out.println("round=" + roundNumber
                + " over=" + round.processingOver()
                + " errorPrevious=" + round.errorRaised()
                + " roots=" + roots);

        if (round.processingOver()) return true;

        for (Element e : round.getElementsAnnotatedWith(Generate.class)) {
            if (!(e instanceof TypeElement)) continue;
            int remaining = e.getAnnotation(Generate.class).value();
            if (remaining <= 0) continue;

            String name = "Stage" + (3 - remaining);
            String fqcn = "demo." + name;
            try (Writer w = processingEnv.getFiler()
                    .createSourceFile(fqcn, e).openWriter()) {
                w.write("package demo;\n"
                        + "@Generate(" + (remaining - 1) + ")\n"
                        + "public final class " + name + " {}\n");
            } catch (IOException ex) {
                throw new IllegalStateException("Cannot generate " + fqcn, ex);
            }
            System.out.println("generated=" + name);
        }
        return true;
    }
}
~~~

**Explaining each key piece:**

- `@SupportedAnnotationTypes("demo.Generate")` informs the compiler which annotation type this processor handles. It **does not** activate the processor automatically; `javac` must still be configured explicitly.
- `getSupportedSourceVersion()` returns the version supported by the processor. The example uses `latestSupported()` from the standard API; the compile command specifies `--release 17` to keep source and bytecode output compatible with Java 17.
- `roundNumber` is a field on the **processor instance**, not on `RoundEnvironment`. Because the same instance is invoked across rounds, the counter increments from 1 to 4 during the lab.
- `getRootElements()` retrieves the roots of the current round. `sorted()` ensures deterministic log ordering when multiple roots exist; this fixture has a single root in each non-final round.
- `if (round.processingOver()) return true;` prevents the processor from attempting to create files in the final round.
- `getElementsAnnotatedWith(Generate.class)` selects annotated elements in the current round. `instanceof TypeElement` restricts generation to type declarations, matching `@Target(TYPE)`.
- `remaining = ...value()` reads the annotation value from the **compiler model**; it does not require loading `Seed` at runtime.
- `name = "Stage" + (3 - remaining)` constructs `Stage1` when `remaining=2` and `Stage2` when `remaining=1`. When `remaining=0`, that round does not invoke `Filer`.
- `createSourceFile(fqcn, e)` creates a new Java source, passing `e` as the originating element. The writer is closed immediately via `try-with-resources` so the generated source enters the next round.
- `return true` indicates the processor **claims the annotation types** being handled; it does **not** mean "compilation succeeded" or "all rounds are complete."

The lab intentionally prints to `System.out` to make rounds easy to observe. In production processors, use `processingEnv.getMessager()` for diagnostics with clear severity levels; never build CI checks that parse `System.out` debug lines as an immutable contract.

### 5.3. Sole Input to the Processor

File `src/demo/Seed.java`:

~~~java
package demo;

@Generate(2)
public final class Seed {}
~~~

`Seed` triggers the first generation step. The processor creates `Stage1` with `@Generate(1)`, then `Stage2` with `@Generate(0)`. Neither class needs to exist beforehand.

### 5.4. Application Executed After Compilation Finishes

File `src/demo/Main.java`:

~~~java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println("runtime=" + Stage2.class.getName());
    }
}
~~~

`Main` simply uses class `Stage2` after processing and compilation have produced `Stage2.class`. Running `Main` **does not invoke the processor again**; the compiler already generated and compiled the class beforehand.

## 6. Standard javac Commands and Verified Stdout

From the `round-demo` directory, create the two output directories.

On Linux/macOS (Bash):

~~~bash
mkdir -p out generated
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out, generated | Out-Null
~~~

### Phase A — Compile Annotation Type and Processor

~~~bash
javac -encoding UTF-8 --release 17 -proc:none -d out src/demo/Generate.java src/demo/ChainProcessor.java
~~~

`-proc:none` disables annotation processing during the bootstrap phase. This phase only creates `Generate.class` and `ChainProcessor.class` so the compiler can use them in the next step.

### Phase B — Explicitly Enable the Processor and Compile Seed

~~~bash
javac -encoding UTF-8 --release 17 -cp out -processorpath out -processor demo.ChainProcessor -s generated -d out src/demo/Seed.java
~~~

Options:

| Option | Effect |
| --- | --- |
| `--release 17` | Compile targeting Java 17 API/source/bytecode |
| `-cp out` | Allow the compiler to resolve the previously built `demo.Generate` annotation type |
| `-processorpath out` | Where `javac` looks for the processor itself and its dependencies |
| `-processor demo.ChainProcessor` | Select the specific processor and **enable annotation processing** |
| `-s generated` | Where `.java` files created by `Filer` are written |
| `-d out` | Where the compiler writes `.class` files |

No `META-INF/services/javax.annotation.processing.Processor` service descriptor is needed because the command names the processor directly with `-processor`. This explicit configuration also aligns with the `javac` default change introduced in JDK 23.

### Phase C — Compile Main and Run the Application

~~~bash
javac -encoding UTF-8 --release 17 -proc:none -cp out -d out src/demo/Main.java
java -cp out demo.Main
~~~

We use `-proc:none` in Phase C because we do not need to rerun the annotation processor when compiling `Main`. The `out` directory already contains `Stage2.class` from Phase B.

**Exact output of the Phase B and Phase C commands**, in order:

~~~text
round=1 over=false errorPrevious=false roots=Seed
generated=Stage1
round=2 over=false errorPrevious=false roots=Stage1
generated=Stage2
round=3 over=false errorPrevious=false roots=Stage2
round=4 over=true errorPrevious=false roots=none
runtime=demo.Stage2
~~~

This output was verified on **OpenJDK 24** with `--release 17`. When compiling this exact fixture with only this processor and no errors, the rounds progress as shown above.

After Phase B, the following files must exist:

~~~text
generated/demo/Stage1.java
generated/demo/Stage2.java
out/demo/Seed.class
out/demo/Stage1.class
out/demo/Stage2.class
~~~

The generated Java files essentially contain:

~~~java
// generated/demo/Stage1.java
package demo;
@Generate(1)
public final class Stage1 {}
~~~

~~~java
// generated/demo/Stage2.java
package demo;
@Generate(0)
public final class Stage2 {}
~~~

These two blocks illustrate **two distinct files** whose paths are noted in comments, not two public classes inside one source file.

## 7. Exact Breakdown of Each Round

| Round | `processingOver()` | `getRootElements()` | `getElementsAnnotatedWith(Generate.class)` | Action |
| --- | --- | --- | --- | --- |
| 1 | `false` | `Seed` | `Seed` with `@Generate(2)` | Generates `Stage1.java` containing `@Generate(1)` |
| 2 | `false` | `Stage1` | `Stage1` with `@Generate(1)` | Generates `Stage2.java` containing `@Generate(0)` |
| 3 | `false` | `Stage2` | `Stage2` with `@Generate(0)` | Generates no additional files |
| 4 — final | `true` | Empty (`none`) in this fixture | Empty | Generates no files; processing ends |

**Why does Round 3 still occur?** Because `Stage2.java` was created and closed in Round 2, so the compiler feeds it into Round 3 even though `@Generate(0)` does not trigger further generation.

**Why does Round 4 still occur?** After a round that generates no new sources or classes requiring processing, the compiler proceeds to the **final round** to conclude the processor lifecycle. Processors invoked in earlier rounds are still called in the final round. In the example, `processingOver() == true` is the authoritative signal; `roots=none` is merely a property of this fixture.

**Why is `errorPrevious=false` in all four rounds?** No processor emitted `ERROR` diagnostics in the fixture, so there were no prior-round errors to report. If a processor calls `Messager.printMessage(Diagnostic.Kind.ERROR, ...)` in a round, the error condition is reflected in the subsequent round via `errorRaised()`, and compilation fails.

**Why is the processor called in Round 4 when no `@Generate` remains?** Because the `Processor` contract requires that a processor asked to process in an earlier round continue to be invoked in subsequent rounds, including the final round. The `annotations` set passed to `process` may be empty; processors must never implicitly assume "no annotations means never invoked."

## 8. Differences Among Three Easily Confused Checks

| Check | Actual Meaning | Is It the Round Termination Signal? |
| --- | --- | --- |
| `annotations.isEmpty()` | In this `process` call, no annotation types were passed for the processor to handle/claim | **No** |
| `round.getElementsAnnotatedWith(Generate.class).isEmpty()` | No `@Generate`-annotated elements exist within the scope of the current round | **No** |
| `round.processingOver()` | Types created in this round will not be processed in any subsequent round; this is the final round | **Yes**, this is the official signal |

The third check is the one to use to gate final-round logic. The first two only describe data observed in a single invocation, not the progress of the compilation as a whole.

A processor may be called with an empty annotation set in the final round or in an intermediate round even when no elements carry supported annotations. To accurately detect relevant data across rounds, query `getElementsAnnotatedWith(...)` instead of treating `annotations.size()` as an "element count."

## 9. Cross-Round State and Safe Processor Design

### 9.1. Retaining Information Across Rounds

Because the same processor instance participates across rounds, you can store collected data in instance fields:

~~~java
// Part of a processor class, not a standalone program:
private final java.util.Set<String> seenTypes =
        new java.util.TreeSet<>();

@Override
public boolean process(Set<? extends TypeElement> annotations,
                       RoundEnvironment round) {
    if (!round.processingOver()) {
        for (Element e : round.getElementsAnnotatedWith(Generate.class)) {
            seenTypes.add(e.toString());
        }
    } else {
        processingEnv.getMessager().printMessage(
                javax.tools.Diagnostic.Kind.NOTE,
                "Observed types: " + seenTypes);
    }
    return true;
}
~~~

This snippet demonstrates **accumulating data and reporting results in the final round**, without code generation yet. `TreeSet` ensures deterministic output ordering if multiple `Element`s are discovered.

In production projects, store data **decoupled from lifecycle-sensitive objects** (for instance, type names or metadata keys) rather than attempting to reuse old `RoundEnvironment` or `Element` handles in contexts tools do not guarantee to support. If generating an aggregated file, design it carefully around final-round and incremental-processing rules.

### 9.2. Avoid Assuming Element Processing Order

`RoundEnvironment.getRootElements()` and `getElementsAnnotatedWith(...)` return **`Set`s**. When multiple elements appear in one round, do not rely on iteration order as a business contract. For reproducible code generation, sort by binary or qualified name as appropriate.

In the lab, we intentionally supply a single annotated root per round, and `roots` logging uses `sorted()` to avoid depending on `Set` order.

### 9.3. Avoid Depending on Another Processor's Execution Order

When multiple annotation processors participate in one compilation, they share the processing environment. Good design avoids assuming processor A finishes generating a file before processor B inspects it in the same round.

If processor B needs to react to sources generated by A, it can see the results in the **next round** after the file has been closed and ingested by the compiler. Processors should be independent, deterministic, and avoid colliding output names.

### 9.4. State Across Separate Builds Is a Different Matter

Fields like `roundNumber` and `seenTypes` live only for **one processor instance during a single processing task**. Never assume these fields persist across independent `javac` invocations. Conversely, generated files on disk can linger across builds; therefore, tests should use clean output directories, and build tools/incremental compilers must manage caches, dependencies, and stale output cleanup.

## 10. Reporting Errors at the Right Stage: Messager, errorRaised, and Compiler Result

When detecting invalid annotations, a processor should emit a **diagnostic** via `Messager`:

~~~java
// Snippet inside a processor; e is the Element to report against:
processingEnv.getMessager().printMessage(
        javax.tools.Diagnostic.Kind.ERROR,
        "@Generate value must be non-negative", e);
~~~

Using `Diagnostic.Kind.ERROR` attaches the error to the source element and causes the overall compilation to fail. Compared to `System.out.println`, diagnostics provide structured feedback to build tools and IDEs.

Three distinct aspects:

- `Messager.printMessage(ERROR, ...)` **detects and reports an error** in the current round.
- `RoundEnvironment.errorRaised()` **reports that the previous round had an error**; therefore, it cannot be checked immediately after a `printMessage(ERROR)` call in the same round.
- `JavaCompiler.CompilationTask.call()` or `javac`'s exit code reflects the **overall compilation outcome**. Returning `true` or `false` from `process(...)` only governs **claiming annotation types**, not build success.

**Best practice on error:** avoid generating further types once fatal invalid data is detected; emit contextual diagnostics and let the compiler finish its termination flow. Do not swallow exceptions and print "success" messages.

## 11. Notes on javac Configuration in Modern Java

Starting in **JDK 23**, `javac` no longer automatically runs annotation processors merely because they happen to sit on the classpath when no explicit processing configuration is present. Specify the processor/path or an option enabling processing:

- `-processor demo.ChainProcessor`: explicitly select the processor (used in the lab).
- `-processorpath out` or `--processor-path out`: configure the classpath processor search path.
- `--processor-module-path ...`: locate processors packaged as named modules.
- `-proc:full`: request annotation processing along with compilation.
- `-proc:only`: run processing only, without performing normal class compilation afterward.
- `-proc:none`: disable annotation processing.

If a project relies on the `META-INF/services/javax.annotation.processing.Processor` service descriptor for automatic discovery, that resource only handles **discovery**, not a guarantee that processing is enabled by default on JDK 23+. Configure build toolchains and processor dependencies explicitly to ensure rounds actually execute.

**In the lab,** Phase B specifies both `-processorpath out` and `-processor demo.ChainProcessor`, making behavior deterministic on modern JDKs. Phases A and C use `-proc:none` to avoid invoking processors unnecessarily.

You can add `-XprintRounds` and `-XprintProcessorInfo` while investigating `javac` behavior. These are **diagnostic `javac` flags**, not stable APIs for programmatic output parsing; do not write tests tightly coupled to internal compiler log formatting.

## 12. Testing Multiple Rounds and Common Pitfalls

### 12.1. Assertions Are More Valuable Than Inspecting Stdout Alone

For a lab aimed at testing, verify:

1. Phase A processor compilation **succeeds**.
2. Phase B runs with the processor explicitly enabled and **succeeds**.
3. `generated/demo/Stage1.java` and `generated/demo/Stage2.java` exist, bearing `@Generate(1)` and `@Generate(0)` respectively.
4. `out/demo/Stage1.class` and `out/demo/Stage2.class` exist.
5. The round sequence has `processingOver()` states `false, false, false, true` in this fixture.
6. Running `demo.Main` prints exactly `runtime=demo.Stage2`.
7. Changing `@Generate(2)` to `@Generate(0)` on a **clean output directory** generates neither `Stage1.java` nor `Stage2.java`, while processing still runs a final round.

These checks separate **annotation processing rounds** from **runtime loading** of `Main`. `Main` only demonstrates that the compiler-generated class can be used after the build; it does not trigger additional rounds.

### 12.2. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Processor prints no rounds | Annotation processing not enabled; wrong `-processor`, classpath, or processor path | Check the `javac` command; on JDK 23+ always configure explicitly |
| Processor sees only initial inputs | No new source/class generated or writer not closed | Use `Filer` properly; close writer/output stream before the round finishes |
| `getElementsAnnotatedWith` is empty | Annotation absent from declarations in this round | Verify annotation name, `@Target`, `@SupportedAnnotationTypes`, and roots |
| Processor generates too many rounds | New files still bear triggering annotations with no stopping condition | Bound generation steps, track state, avoid infinite generation loops |
| `FilerException` | Recreating duplicate file/type name within the same processing run | Design unique names and avoid regenerating in later rounds |
| `round.errorRaised()` is not `true` right after emitting ERROR | It reflects the error status of the **previous round** | Do not read it as the error state of the current round |
| Processor does not see `Stage1` in the same round it created it | New sources/classes are evaluated in the **next round** | Wait for the subsequent round; do not expect a just-created file to be a root of the current round |
| Resource file created but no new round occurs | `createResource` does not introduce resources as new sources/classes to process | To trigger a new round, use `createSourceFile`/`createClassFile` per contract |
| Generated code still appears after disabling processor | Stale output or incremental cache | Use clean test directories and check actual artifacts |
| No compilation failure despite processor returning `false` | `false` only means "do not claim annotation types" | Report errors via `Messager` when needed |

### 12.3. Do Not Mechanically Copy the Example into Production Build Systems

The lab builds a multi-round chain deliberately to illustrate the round mechanism; not every processor should generate files across multiple rounds. In practice, **generating all required output in the first round** is usually simpler when design permits.

Aggregating processors spanning multiple sources may need to wait for types created by other processors in subsequent rounds. In those cases, define clear rules for naming, originating elements, cross-round state, and non-overlapping outputs.

Moreover, a processor is **Java code executed during the build**. Enable only trusted processors, control processor/module paths, and never treat "compile time" as a security sandbox.

## 13. Self-Check Questions

**Question 1.** In the lab, why is `Stage1` not present in `getRootElements()` of Round 1?

**Answer:** `Stage1.java` is generated and closed by `Filer` **during** Round 1; the compiler supplies it as an input to **Round 2**.

**Question 2.** Does `getElementsAnnotatedWith(Generate.class)` automatically return both `Seed` and `Stage1` in Round 2?

**Answer:** No. The method queries annotated elements **within Round 2's scope**; in this fixture that is `Stage1`. If you need to remember `Seed`, the processor must store that data from the earlier round itself.

**Question 3.** If `getElementsAnnotatedWith(...)` returns empty in a round, can you conclude that round is the final round?

**Answer:** No. Use `processingOver()` to identify the final round; an empty annotation set only reflects the data present in that particular round.

**Question 4.** When a processor emits `Diagnostic.Kind.ERROR` in the current round, must `errorRaised()` reflect that error on the very next line of code?

**Answer:** No. By contract, `errorRaised()` describes the **previous round**. Reporting belongs to `Messager`; overall build success must be checked at the compiler level.

**Question 5.** Does returning `true` in the final round force the compiler build to succeed?

**Answer:** No. Returning `true` only claims annotation types. The compiler can still fail due to diagnostics, broken user sources, or broken generated code.

**Question 6.** If `process` creates a JSON resource via `Filer.createResource(...)`, is it guaranteed to trigger a new processing round?

**Answer:** No. Auxiliary resources are not processed as new sources or classes in annotation processing rounds.

**Question 7.** On JDK 23+, is placing `ChainProcessor.class` inside a dependency library enough for the processor to run automatically?

**Answer:** No. Explicit configuration for annotation processing is required, such as `-processor` and a processor path, or `-proc:full` paired with an appropriate discovery mechanism.

**Hands-on exercise:** Change `@Generate(2)` on `Seed` to `@Generate(3)` and update the naming logic to generate three stages sequentially in a general way. Before running, predict the number of non-final rounds and final rounds; then run on a clean output directory and verify the files, stdout, and termination condition. Do not simply increase the step count while leaving the original lab's hardcoded `3 - remaining` formula intact.

## 14. Currently Supported Official Documentation

- [Java SE 26 — RoundEnvironment](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): `processingOver`, `errorRaised`, `getRootElements`, `getElementsAnnotatedWith`.
- [Java SE 26 — Processor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Processor.html): round contract, processors invoked in subsequent rounds and the final round.
- [Java SE 26 — AbstractProcessor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): base class for implementing processors and lifecycle.
- [Java SE 26 — Filer](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Filer.html): file creation rules, subsequent rounds, originating elements, `FilerException`.
- [Java SE 26 — Messager](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Messager.html): compiler diagnostics.
- [Java SE 26 — javac](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): processor configuration and processing options.
- [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): default annotation processing change in `javac`.

**Remember:** `RoundEnvironment` answers **"which elements are being processed in this round, and is this the final round?"**. `Filer` determines which new sources or classes can appear in the next round; `processingOver()` is the termination signal; `errorRaised()` reports errors from the **previous round**. Designing a processor to match this lifecycle keeps generated code deterministic, testable, and compatible with modern JDKs.
