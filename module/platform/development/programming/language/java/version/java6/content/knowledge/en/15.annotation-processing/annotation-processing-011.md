# Annotation Processing: Generated File Collisions, the Final Round, and Output Reproducibility

## Objectives

When using an annotation processor to generate code during compilation, the program must obey two contracts: **`Filer` allows creating each file/type only once per processing run**, and **sources requiring compilation must be generated before the final round**. For builds to be trustworthy, outputs must also remain consistent when recompiling identical inputs.

This lesson enables you to:

1. Understand **`FilerException`**: causes of duplicate generated type/path names, including collisions within a processor, between processors, and with initial inputs.
2. Determine what is valid inside **`RoundEnvironment.processingOver() == true`** and distinguish the meaning of **`errorRaised()`**.
3. Design per-element generated sources alongside an **aggregated resource in the final round**.
4. Make outputs **deterministic**: stable names, sorted data, no timestamps/UUIDs, and no iteration-order dependence.
5. Perform **two independent clean builds** and compare file bytes via SHA-256.
6. Diagnose compiler diagnostics, stale generated files, and incremental-build issues.

The APIs in **javax.annotation.processing**, **javax.lang.model**, and **javax.tools** remain supported in modern Java. Examples target **JDK 17+** without relying on implicit mechanisms or obsolete tools.

## 1. What Happens in a Single Processing Run?

A processor may be invoked by the compiler across multiple **rounds**. New sources generated in one round can become inputs to the next:

~~~text
Initial inputs: Alpha.java, Beta.java, Main.java
                 │
                 ▼
             Round 1
             ├── creates AlphaCard.java
             └── creates BetaCard.java
                 │
                 ▼
             Round 2
             └── inspects newly generated sources, creates no more sources
                 │
                 ▼
             Final round
             └── processingOver() == true
                 └── creates card-names.txt resource (does not need compiling)
                 │
                 ▼
       Compiler produces .class files
~~~

Three output kinds to distinguish:

| Output | Example | When Created? |
| --- | --- | --- |
| **Generated Java source** | **demo.app.AlphaCard** → **AlphaCard.java** | A non-final round so the compiler can analyze and compile it |
| **Generated resource** | **META-INF/demo/card-names.txt** | Can be aggregated in the final round if it does not need to be compiled as a compilation unit |
| **Generated class file** | **AlphaCard.class** | Normally compiled by `javac` from generated source; processors rarely need to emit class files directly |

**There is no rule** stating that every `SOURCE` produces one `CLASS` or that each annotated element may produce only one output. Output naming and ownership must be designed explicitly.

## 2. Filer: Create Once, Do Not Overwrite Arbitrarily

**processingEnv.getFiler()** provides:

| Method | Effect |
| --- | --- |
| **createSourceFile(qualifiedName, origins...)** | Creates Java source for a qualified type name |
| **createClassFile(qualifiedName, origins...)** | Creates a class file when the processor genuinely writes valid bytecode |
| **createResource(location, packageName, relativeName, origins...)** | Creates a resource file at a specified location and path |
| **getResource(location, packageName, relativeName)** | Accesses a resource through the file manager |

Example:

~~~java
// Illustrative snippet inside AbstractProcessor, not standalone.
JavaFileObject generated = processingEnv.getFiler()
        .createSourceFile("demo.app.AlphaCard", originatingType);
try (Writer writer = generated.openWriter()) {
    writer.write("package demo.app;\npublic class AlphaCard {}\n");
}
~~~

The compiler/file manager decides the physical directory based on configuration such as **-s build/generated**. The argument **demo.app.AlphaCard** is a type name, **not** a path to a `.java` file.

### 2.1. What Does FilerException Mean?

**javax.annotation.processing.FilerException** is a subclass of **IOException** indicating a file creation operation violated `Filer`'s contract. Typical cases:

- The same processor calls **createSourceFile("demo.app.AlphaCard")** twice within **one processing run**.
- Two processors both attempt to create **demo.app.AlphaCard** in one compilation.
- A processor tries to create a source or class file matching an **initial input** passed to the compiler (treated as **round 0**).
- A processor attempts to create both a source file and a class file for the same type name against `Filer` rules.
- Two **createResource** calls use the same location, package, and relative path.
- An invalid qualified name or path is passed.

**Important:** An output file remaining on disk from an earlier build does not automatically make recreating it in a new build throw `FilerException`. `Filer` allows the first creation within a **new processing run** to manage/replace previous output per contract; what is forbidden is creating the **same file again within the same run**, or colliding with initial inputs or illegal identifiers.

### 2.2. Mistake: Creating Fixed Output Inside a Loop

**Design error** example:

~~~java
// Snippet illustrating a logic bug; not a standalone compilable program.
for (Element element : round.getElementsAnnotatedWith(GenerateCard.class)) {
    processingEnv.getFiler().createSourceFile("demo.app.SharedCard", element);
}
~~~

With both `Alpha` and `Beta`, both ask `Filer` to create **SharedCard**. The second call collides. "Intended contents are identical" does not make the second creation legal.

Another mistake is calling `createSourceFile` once **per round**, including the final round, using the same name. Because a processor can be called multiple times, code must check **round.processingOver()** and track generated names.

### 2.3. Ownership Strategy

To avoid collisions:

1. Compute a **deterministic** generated qualified name from the source package and type name.
2. Maintain a **`Set<String>`** per processor instance to prevent requesting the same generated name twice.
3. Pass the **originating `Element`** to `Filer` whenever applicable.
4. When catching `FilerException`, emit **`Diagnostic.Kind.ERROR`** attached to the source element and output name.
5. If two processors genuinely claim ownership of the same artifact, fix the registration/ownership design; never swallow the error and never randomize names to dodge collisions.

An internal `Set` **does not replace** `Filer`'s checks: collisions with other processors or initial inputs can still happen.

## 3. The Final Round: processingOver() and errorRaised()

**RoundEnvironment** informs the processor of the current round's context:

| API | Interpretation |
| --- | --- |
| **processingOver()** | True if types created in the current round will not undergo another annotation processing round |
| **errorRaised()** | True if an error was raised in the **previous round**, not a summary of all errors across the compilation |
| **getElementsAnnotatedWith(...)** | Retrieves declarations matching the annotation in the current round |
| **getRootElements()** | Retrieves root elements of the current round |

For a processor invoked in an earlier round, the compiler may continue calling it in later rounds and the final round even when **annotations** is empty. Never assume every **process(...)** call receives new elements.

### 3.1. Can Source Generated in the Final Round Be Used Directly?

Do not rely on generating a Java source **in the final round** and having original sources reference that type. The final round offers no subsequent processing round for that generated type, and the compilation pipeline does not guarantee using it as a timely generated source.

**Rule:** When the compiler must compile and type-check a new source in the same task, generate it in a **non-final round**. Reserve the final round for finalization that requires no further Java compilation units, such as summary metadata resources.

Proper lifecycle example:

~~~java
// Illustrative snippet; generatePerType and writeIndex are application helpers.
@Override
public boolean process(Set<? extends TypeElement> annotations,
                       RoundEnvironment round) {
    if (round.processingOver()) {
        if (!round.errorRaised()) {
            writeIndex();
        }
        return true;
    }

    for (Element type : round.getElementsAnnotatedWith(GenerateCard.class)) {
        generatePerType(type);
    }
    return true;
}
~~~

**errorRaised()** reflects errors raised in the previous round. It is useful for skipping summary metadata generation when processing already encountered prior errors, but it is **not** proof that the final compiler build succeeded. To decide whether to publish artifacts, rely on **javac's exit code** or **CompilationTask.call()** and all diagnostics.

### 3.2. Collecting Across Rounds

A processor can accumulate data in instance fields and consume it in the final round:

~~~java
// Illustrative snippet.
private final SortedSet<String> processedNames = new TreeSet<>();
private boolean indexWritten;

@Override
public boolean process(Set<? extends TypeElement> a, RoundEnvironment round) {
    if (round.processingOver()) {
        if (!indexWritten && !processedNames.isEmpty() && !round.errorRaised()) {
            // Write one resource from sorted processedNames.
            // Only after successful write: indexWritten = true.
        }
        return true;
    }

    // Collect names of annotated elements in this round.
    return true;
}
~~~

In the final round, **processingOver() == true**. Using a **SortedSet** prevents output from depending on the iteration order of element `Set`s returned by the compiler. Never use static global state: each new build must start with fresh state.

## 4. Reproducibility: The Proper Definition

A processor is **deterministic** when identical sources, dependencies, processor version, and relevant toolchain options produce identical generated artifact contents.

~~~text
Sources + annotations + dependencies + processor version
       + compiler options + relevant environment
                             │
                             ▼
                  Deterministic generated files
~~~

Factors that commonly break reproducibility:

| Cause | Impact | Mitigation |
| --- | --- | --- |
| Iterating **`HashSet`/`HashMap`** directly to output | Line order may vary | Sort by qualified name before writing |
| **`Instant.now()`**, timestamps, random numbers, UUIDs | Output differs even when source is unchanged | Never embed random or time-varying data in generated content |
| Absolute workspace paths | Builds on different machines emit different text | Use relative names or stable identifiers |
| Default charset or locale formatting | Contents/hashes differ across OSes | Explicitly specify UTF-8 and deterministic formatting |
| Generated class names depending on element order | Code structure changes | Derive names from source package + qualified/simple name |
| Execution order of multiple processors | Output depends on unguaranteed scheduling | Separate ownership; avoid order dependence |
| Static state persisting from prior compilation | Resources retain stale data | Keep state scoped to the processor instance / single compilation |
| Stale files in build directory | False compile success due to leftover generated types | Run clean builds or manage incremental outputs properly |
| Unclosed `Writer`/`OutputStream` | Truncated output files | Use `try-with-resources` and check I/O errors |

**Reproducible generated sources/resources** do not automatically guarantee identical **`.class`** bytes across different JDK versions or flag sets. When testing reproducibility, state clearly what level you compare: generated text, resource bytes, class files, or packaged artifacts.

## 5. Runnable Java 17+ Example: Sources in Non-Final Rounds and Resource in Final Round

The example uses five hand-written source files. Two classes, **Alpha** and **Beta**, bear the annotation; the processor generates **AlphaCard.java** and **BetaCard.java** in the first round. When the final round arrives, it writes **META-INF/demo/card-names.txt** containing both annotated type names in deterministic order. `Main` calls the generated classes and reads the resource.

### 5.1. Structure

~~~text
annotation-conflicts/
└── src/
    └── demo/
        ├── annotations/GenerateCard.java
        ├── processor/CardProcessor.java
        └── app/
            ├── Alpha.java
            ├── Beta.java
            └── Main.java
~~~

### 5.2. Annotation: src/demo/annotations/GenerateCard.java

~~~java
package demo.annotations;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateCard {}
~~~

**RetentionPolicy.SOURCE** is appropriate because the annotation is read by the processor at compile time and does not need to be retained at runtime.

### 5.3. Processor: src/demo/processor/CardProcessor.java

~~~java
package demo.processor;

import demo.annotations.GenerateCard;
import java.io.IOException;
import java.io.Writer;
import java.util.HashSet;
import java.util.Set;
import java.util.SortedSet;
import java.util.TreeSet;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.FilerException;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedOptions;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.NestingKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.FileObject;
import javax.tools.JavaFileObject;
import javax.tools.StandardLocation;

@SupportedAnnotationTypes("demo.annotations.GenerateCard")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
@SupportedOptions("demo.forceCollision")
public final class CardProcessor extends AbstractProcessor {
    private final Set<String> generated = new HashSet<>();
    private final SortedSet<String> annotatedNames = new TreeSet<>();
    private boolean indexCreated;

    public CardProcessor() {}

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (round.processingOver()) {
            if (!round.errorRaised() && !indexCreated && !annotatedNames.isEmpty()) {
                try {
                    FileObject file = processingEnv.getFiler().createResource(
                            StandardLocation.CLASS_OUTPUT, "",
                            "META-INF/demo/card-names.txt");
                    try (Writer writer = file.openWriter()) {
                        for (String name : annotatedNames) {
                            writer.write(name);
                            writer.write("\n");
                        }
                    }
                    indexCreated = true;
                } catch (IOException e) {
                    error("Cannot write card index: " + e.getMessage(), null);
                }
            }
            return true;
        }

        for (Element element : round.getElementsAnnotatedWith(GenerateCard.class)) {
            if (element.getKind() != ElementKind.CLASS
                    || ((TypeElement) element).getNestingKind()
                    != NestingKind.TOP_LEVEL) {
                error("@GenerateCard requires a top-level class", element);
                continue;
            }
            TypeElement type = (TypeElement) element;
            String simple = type.getSimpleName().toString();
            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();
            String generatedSimple = simple + "Card";
            String generatedName = pkg.isEmpty()
                    ? generatedSimple : pkg + "." + generatedSimple;

            if (!generated.add(generatedName)) {
                error("Duplicate generated type: " + generatedName, element);
                continue;
            }
            try {
                JavaFileObject source =
                        processingEnv.getFiler().createSourceFile(generatedName, type);
                try (Writer writer = source.openWriter()) {
                    if (!pkg.isEmpty()) {
                        writer.write("package " + pkg + ";\n\n");
                    }
                    writer.write("public final class " + generatedSimple + " {\n");
                    writer.write("    private " + generatedSimple + "() {}\n");
                    writer.write("    public static String message() {\n");
                    writer.write("        return \"card:" + simple + "\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }
                annotatedNames.add(type.getQualifiedName().toString());

                if ("true".equals(processingEnv.getOptions()
                        .get("demo.forceCollision"))) {
                    try {
                        processingEnv.getFiler().createSourceFile(generatedName, type);
                        error("Expected collision was not detected", element);
                    } catch (FilerException expected) {
                        error("Duplicate generated type: " + generatedName, element);
                    }
                }
            } catch (FilerException e) {
                error("Filer collision for " + generatedName + ": "
                        + e.getMessage(), element);
            } catch (IOException e) {
                error("Cannot generate " + generatedName + ": "
                        + e.getMessage(), element);
            }
        }
        return true;
    }

    private void error(String message, Element element) {
        if (element == null) {
            processingEnv.getMessager().printMessage(Diagnostic.Kind.ERROR, message);
        } else {
            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR, message, element);
        }
    }
}
~~~

**Rationale behind the design choices:**

- **generated** is a per-processor-instance `Set` of output names, preventing duplicates directly in code. **Filer** still catches collisions with outputs from other processors.
- **annotatedNames** is a **TreeSet**: names are sorted before writing the resource.
- **processingOver()** separates per-type source creation from resource aggregation.
- **indexCreated** prevents creating the resource more than once; the flag is set only after the `Writer` finishes.
- **errorRaised()** avoids creating the resource when a prior round already raised an error; it does not replace `javac`'s exit code.
- **@SupportedOptions("demo.forceCollision")** enables a **negative test** that intentionally calls `Filer` a second time. Never enable this option in successful or production builds.
- The generator embeds the class simple name into a Java string literal. For inputs `Alpha`/`Beta` this is tested; a generator accepting arbitrary inputs must escape Java string literals, validate names, and bound input/output sizes.

### 5.4. Two Input Types

**src/demo/app/Alpha.java**

~~~java
package demo.app;

import demo.annotations.GenerateCard;

@GenerateCard
public final class Alpha {}
~~~

**src/demo/app/Beta.java**

~~~java
package demo.app;

import demo.annotations.GenerateCard;

@GenerateCard
public final class Beta {}
~~~

One generated source per annotated top-level class; generated names stay distinct via **OriginalSimpleName + "Card"**:

~~~text
demo.app.Alpha → demo.app.AlphaCard
demo.app.Beta  → demo.app.BetaCard
~~~

### 5.5. Consumer: src/demo/app/Main.java

~~~java
package demo.app;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Main {
    public static void main(String[] args) throws Exception {
        System.out.println(AlphaCard.message());
        System.out.println(BetaCard.message());

        try (InputStream in = Main.class.getClassLoader().getResourceAsStream(
                "META-INF/demo/card-names.txt")) {
            if (in == null) {
                throw new IllegalStateException("Index resource is missing");
            }
            System.out.print(
                    new String(in.readAllBytes(), StandardCharsets.UTF_8));
        }
    }
}
~~~

`Main` references **AlphaCard** and **BetaCard** before those sources exist on disk. The compiler resolves them because the processor generates the sources during an appropriate round. Without running the processor on a clean build, those two classes are never created.

### 5.6. Build and Run Commands on Bash/Linux/macOS

Run inside **annotation-conflicts**:

~~~bash
mkdir -p build/processor build/one/classes build/one/generated

javac -encoding UTF-8 --release 17 \
  -d build/processor \
  src/demo/annotations/GenerateCard.java \
  src/demo/processor/CardProcessor.java

javac -encoding UTF-8 --release 17 \
  -cp build/processor \
  -processorpath build/processor \
  -processor demo.processor.CardProcessor \
  -s build/one/generated \
  -d build/one/classes \
  src/demo/app/Alpha.java \
  src/demo/app/Beta.java \
  src/demo/app/Main.java

java -cp "build/one/classes:build/processor" demo.app.Main
~~~

**Exact stdout of the `java` command:**

~~~text
card:Alpha
card:Beta
demo.app.Alpha
demo.app.Beta
~~~

On Windows PowerShell, create directories with **New-Item -ItemType Directory -Force**, write each `javac` command on one line or use PowerShell's line-continuation syntax, and replace **:** with **;** in the runtime classpath:

~~~powershell
New-Item -ItemType Directory -Force build/processor,build/one/classes,build/one/generated | Out-Null
javac -encoding UTF-8 --release 17 -d build/processor src/demo/annotations/GenerateCard.java src/demo/processor/CardProcessor.java
javac -encoding UTF-8 --release 17 -cp build/processor -processorpath build/processor -processor demo.processor.CardProcessor -s build/one/generated -d build/one/classes src/demo/app/Alpha.java src/demo/app/Beta.java src/demo/app/Main.java
java -cp "build/one/classes;build/processor" demo.app.Main
~~~

Stdout remains the exact four lines above. **javac** normally prints nothing on successful compilation.

### 5.7. Key Outputs

~~~text
build/
├── processor/
│   └── demo/
│       ├── annotations/GenerateCard.class
│       └── processor/CardProcessor.class
└── one/
    ├── generated/
    │   └── demo/app/
    │       ├── AlphaCard.java
    │       └── BetaCard.java
    └── classes/
        ├── demo/app/
        │   ├── Alpha.class
        │   ├── Beta.class
        │   ├── Main.class
        │   ├── AlphaCard.class
        │   └── BetaCard.class
        └── META-INF/demo/card-names.txt
~~~

**-s** receives Java sources generated by the processor, while **-d** receives class files and resources under **CLASS_OUTPUT**. **-processorpath** lets `javac` execute the processor, whereas **-cp** lets application sources resolve the annotation type. They do not substitute for one another by default.

Resource **card-names.txt** has the exact content below, each name terminated by a newline:

~~~text
demo.app.Alpha
demo.app.Beta
~~~

**Actual verification:** OpenJDK 24.0.2 with **--release 17** produced both `.java` files, both generated `.class` files, and the manifest; the program printed the exact four stdout lines.

## 6. Observing Rounds and the Final Round

Recompile with **-XprintRounds** (optionally using a separate output directory to avoid stale files):

~~~bash
javac -encoding UTF-8 --release 17 \
  -XprintRounds \
  -cp build/processor \
  -processorpath build/processor \
  -processor demo.processor.CardProcessor \
  -s build/one/generated \
  -d build/one/classes \
  src/demo/app/Alpha.java \
  src/demo/app/Beta.java \
  src/demo/app/Main.java
~~~

On OpenJDK 24, the round diagnostics for this example are:

~~~text
Round 1:
    input files: {demo.app.Alpha, demo.app.Beta, demo.app.Main}
    annotations: [demo.annotations.GenerateCard]
    last round: false
Round 2:
    input files: {demo.app.AlphaCard, demo.app.BetaCard}
    annotations: []
    last round: false
Round 3:
    input files: {}
    annotations: []
    last round: true
~~~

This is `javac` diagnostic output, **not `Main` stdout**; indentation, ordering, and round count can vary with different inputs or JDKs. Never write processor logic assuming "there is always a Round 3".

In **Round 1**, the processor sees the annotation and generates two sources. **Round 2** creates no new sources. **Round 3** has **processingOver() == true**, and the processor writes the summary resource without generating new Java sources.

## 7. Negative Test: Filer Collision Must Fail the Build

The processor's **-Ademo.forceCollision=true** flag exists solely for this test. It attempts to create the same **generated qualified name** a second time within the active processing run, then emits **Diagnostic.Kind.ERROR** when `Filer` rejects it.

Create separate output directories:

~~~bash
mkdir -p build/conflict/classes build/conflict/generated

javac -encoding UTF-8 --release 17 \
  -Ademo.forceCollision=true \
  -cp build/processor \
  -processorpath build/processor \
  -processor demo.processor.CardProcessor \
  -s build/conflict/generated \
  -d build/conflict/classes \
  src/demo/app/Alpha.java \
  src/demo/app/Beta.java \
  src/demo/app/Main.java
~~~

In PowerShell, enclose **"-Ademo.forceCollision=true"** in quotes so it is passed intact to `javac`.

**Expected:** `javac` exits with a non-zero exit code. Diagnostics contain a message such as:

~~~text
Duplicate generated type: demo.app.AlphaCard
~~~

A similar error may appear for **BetaCard**; line numbers and formatting depend on the JDK, so do not perform exact matches on the entire stderr stream. A separate Java 17+ test verified on OpenJDK 24 that attempting to create the same source qualified name a second time throws **FilerException** and causes `javac` to exit with code 1 when the processor emits `ERROR`.

**Never publish artifacts from a failed build:** partial `.java` outputs may already have been written before the error was reported.

Distinguish:

- **Recreating the same file in the same processing run:** `Filer` error.
- **Creating an output colliding with an initial source input:** `Filer` error or duplicate-type compiler error.
- **An independent clean build regenerating the same output:** allowed by contract when ownership and inputs are valid.

Never "fix" collisions by giving generated sources random names; that breaks reproducibility instead of fixing the design.

## 8. Verifying Reproducibility: Two Clean Builds

Above, outputs went into **build/one**. Compile a second time into a fresh directory with identical processor, sources, dependencies, JDK, and options:

~~~bash
mkdir -p build/two/classes build/two/generated

javac -encoding UTF-8 --release 17 \
  -cp build/processor \
  -processorpath build/processor \
  -processor demo.processor.CardProcessor \
  -s build/two/generated \
  -d build/two/classes \
  src/demo/app/Alpha.java \
  src/demo/app/Beta.java \
  src/demo/app/Main.java
~~~

On Bash/Linux/macOS, compare the exact files generated by the processor:

~~~bash
cmp build/one/generated/demo/app/AlphaCard.java \
    build/two/generated/demo/app/AlphaCard.java

cmp build/one/generated/demo/app/BetaCard.java \
    build/two/generated/demo/app/BetaCard.java

cmp build/one/classes/META-INF/demo/card-names.txt \
    build/two/classes/META-INF/demo/card-names.txt
~~~

**Expected:** the **cmp** commands print nothing and return exit code 0. On Windows, run **Get-FileHash -Algorithm SHA256** on each pair of files and compare their **Hash** property.

In tests on OpenJDK 24.0.2, both generated `.java` files and the summary resource had **identical SHA-256 hashes across two independent builds**, without relying on the compiler's `Set` ordering.

For stricter CI verification:

1. Compare both the **set of output paths** and file contents, not just a single file.
2. Test changing an annotation input or adding/removing a type and verify the resource updates accordingly.
3. Run clean builds into separate output roots so stale `.class`/`.java` files cannot mask failures.
4. Compare under the same toolchain and compiler options; if multiple JDKs are supported, define expectations per toolchain.
5. Exclude timestamps and workspace paths from outputs.
6. Never assume `.class` files are byte-for-byte identical across different JDKs solely because generated `.java` sources match.

## 9. When Inputs Arrive Across Multiple Rounds or Multiple Processors

This example processes each annotated type independently, so generated sources can be created as soon as elements are seen. The **aggregating resource** is written at the end once all names have been collected.

However, suppose processor A generates sources containing annotations consumed by processor B in a subsequent round. Then:

- If B generates **one separate source per seen type**, each non-final round can still produce the required outputs.
- If B wants to generate **a single Java registry class listing all final annotated types**, it cannot simply wait for the final round and expect that class to be usable in the same compilation. The final round is too late for another processing round.
- Viable options include designing a contract where a **specific non-final round has complete data** if the pipeline guarantees it, splitting into **two compilation stages**, or writing an aggregated resource at the end of processing.
- Never treat execution order among multiple processors as a language guarantee; define ownership and dependencies explicitly.
- When using incremental builds, distinguish **isolating** generated artifacts (depending on a single source) from **aggregating** ones (depending on multiple sources). Originating elements are valuable, though they do not by themselves guarantee every build tool classifies or cleans outputs properly.

## 10. Common Errors to Diagnose

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| **FilerException: Attempt to recreate a file for type ...** | Creating the same type/path twice or colliding with an input | Inspect qualified names, `createSourceFile`/`createResource` calls, rounds, and other processors |
| Processor does not run | Missing explicit activation or wrong processor path | Check **-processor**, **-processorpath**, **@SupportedAnnotationTypes**, **-XprintRounds** |
| Generated source exists but fails to compile | Generated too late, **-proc:only** active, or invalid source | Final round check, diagnostics, **-s**, **-d** |
| Manifest resource missing | No annotated input, error in final round, or wrong location | Check **processingOver()**, **errorRaised()**, **CLASS_OUTPUT** |
| Manifest still lists deleted class | Build reused stale output or incremental tracking missed it | Clean build, output ownership, and cleanup |
| Generated text changes across builds | `Set` iteration, timestamps, randomness, charset, locale | Sort outputs, hash files, remove environment-dependent data |
| Duplicate output only in CI | Multiple processors/JARs differ from local setup | Compare processor list, module/classpath, and build profiles |
| **errorRaised()==false** yet `javac` fails | Only reflects errors from the previous round, not the whole task | Check compiler exit code and all diagnostics |
| **ClassNotFoundException** at runtime | Runtime classpath differs from compile classpath | Check compiled `.class` files and **java -cp** |
| Duplicate error appears after a rebuild | Source input now has the same name as generated type, or build misconfigured | Check initial inputs, build outputs, and compiler paths |

A systematic diagnostic workflow: read the first error, identify the **qualified generated name**, enable **-XprintRounds** (and **-XprintProcessorInfo** if needed), locate every call generating that output, verify initial inputs do not collide, then clean build and confirm `javac` succeeds.

Error-reporting pattern inside a processor:

~~~java
// Illustrative snippet: generatedName and element must be provided.
try {
    processingEnv.getFiler().createSourceFile(generatedName, element);
} catch (FilerException collision) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR,
            "Generated type collision: " + generatedName
                    + " (" + collision.getMessage() + ")",
            element);
} catch (IOException failure) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR,
            "Cannot generate " + generatedName + ": " + failure.getMessage(),
            element);
}
~~~

This is only an exception-handling snippet, **not a standalone program**: actual code must write content to the `JavaFileObject` and close the `Writer`.

## 11. Current Compiler Tooling and Security

In this example, the processor is selected **explicitly** via **-processor demo.processor.CardProcessor**. **-processorpath** loads the processor and its execution dependencies; **-cp** lets the compiler resolve the annotation type and application classes; **-s** and **-d** are separate output roots.

Currently supported options include: **-processor**, **-processorpath**, **--processor-path**, **--processor-module-path**, **-proc:full**, **-proc:only**, **-proc:none**, **-XprintRounds**, and **-XprintProcessorInfo**. On modern JDKs, never rely on a processor JAR happening to sit on the classpath to trigger annotation processing automatically. When using standard service discovery, package **META-INF/services/javax.annotation.processing.Processor** and configure processor discovery explicitly.

A processor is **executable code in the build environment**. It can access resources permitted to the `javac`/build tool process. Therefore, vet processor dependency sources, CI permissions, network access, sensitive info in diagnostics, and resource limits. **`FilerException` is not a security mechanism**.

## 12. Exercises and Checklist

### Practice Exercises

1. Create class **Gamma** annotated with **@GenerateCard**; rerun and verify **GammaCard.java** and that the manifest lists Alpha, Beta, and Gamma in sorted order.
2. Modify the naming logic so both Alpha and Beta try to generate **demo.app.SharedCard**. Observe `FilerException` and explain how to design proper ownership.
3. Try creating Java source inside **processingOver()==true**, observe compiler diagnostics, and explain why original sources must not depend on a type generated there.
4. Remove **TreeSet** and write in `HashSet` iteration order. Compare across multiple builds and explain why order is not guaranteed even if some runs happen to match.
5. Remove the annotation from Alpha, run a clean build, and verify Alpha is gone from the resource; compare against a build where generated outputs were not cleaned.
6. Write automated tests covering: standard clean build succeeds, intentional collision build fails, and two clean builds produce identical generated file sets and hashes.

### Pre-Release Processor Checklist

- [ ] Every generated type/path has a single owner and deterministic name.
- [ ] The same file is never created twice within one processing run.
- [ ] Compiler input sources/classes are never overwritten.
- [ ] Sources needing compilation are generated in non-final rounds.
- [ ] Final round is used only for finalization requiring no further source processing.
- [ ] Understand that **errorRaised()** reports prior-round errors, not overall compilation status.
- [ ] Resources are written sorted, free of unnecessary timestamps, randomness, or machine paths.
- [ ] Catch **FilerException** and emit `ERROR` with output name and source `Element`.
- [ ] Close all `Writer`/`OutputStream` handles; never ignore `IOException`.
- [ ] Test adding/removing annotated inputs, checking for stale outputs and incremental behavior.
- [ ] Test two clean builds with the same toolchain, comparing file sets and byte hashes.
- [ ] Govern processor path, JDK/version, options, and execution permissions.

## Conclusion

A reliable processor coordinates three rules:

**`Filer` creates each output once per processing run → generate Java sources early in non-final rounds → produce deterministic output names and ordering, verified across independent clean builds.**

**FilerException** signals an ownership or file-identity flaw; **processingOver()** identifies the final round; **errorRaised()** reports errors from a prior round. When testing, verify compiler diagnostics and `javac`/`CompilationTask` outcomes rather than inferring success from the presence of an output file.

**Official JDK References:**

- [Filer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Filer.html)
- [FilerException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/FilerException.html)
- [RoundEnvironment — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html)
- [Processor — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [javac — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
