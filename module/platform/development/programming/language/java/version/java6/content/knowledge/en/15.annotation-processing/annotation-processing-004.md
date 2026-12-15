# Annotation Processing: Declaring Supported Annotation Types, Options, and Source Version

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **annotations used by source code** (such as `@Marked`) from **metadata on an annotation processor** (such as `@SupportedAnnotationTypes`, `@SupportedOptions`, and `@SupportedSourceVersion`).
- Correctly declare the annotation types a processor handles, the `-Akey=value` options it accepts, and the maximum Java language version it supports.
- Understand how `AbstractProcessor` uses those three metadata annotations to implement `getSupportedAnnotationTypes()`, `getSupportedOptions()`, and `getSupportedSourceVersion()`.
- Read options via `ProcessingEnvironment.getOptions()`, distinguish an option **without a value** from an omitted option, and handle invalid inputs properly.
- Write, compile, and run a processor on JDK 17+, specifying the processor **explicitly** so it behaves consistently across modern JDKs, including JDK 23+.
- Recognize the differences among `SourceVersion.RELEASE_17`, `SourceVersion.latestSupported()`, `processingEnv.getSourceVersion()`, and `javac --release 17`.

**Scope:** This lesson belongs to Java *Annotation processing*. The `javax.annotation.processing`, `javax.lang.model`, and `javax.tools` APIs and the processor registration approaches covered here **remain supported in modern Java**. Do not rely on `javac` automatically scanning processors on the classpath as an outdated default assumption.

## 1. Context: A Processor Declares "What Do I Handle?"

Annotation processing is the mechanism that enables compiler tools to discover and run annotation processors over the **source code model**. A processor can check conditions, emit diagnostics, or generate additional Java sources or resources, typically while `javac` is compiling.

There are two distinct groups of annotations:

1. **Annotations in the program being compiled**, such as `@Marked` on class `Example`. They represent metadata supplied by the source author.
2. **Annotations declaring a processor's capabilities**, such as `@SupportedAnnotationTypes("demo.Marked")`. They are placed on the subclass extending `AbstractProcessor` and inform the processing tool which annotations the processor handles, which options it accepts, and which source version it supports.

```text
Source code being compiled:
   @demo.Marked class Example {}
              |
              v
         javac / JSR 269
              |
              +--> select processor via -processor / processor path configuration
              |
              +--> query processor:
              |       getSupportedAnnotationTypes()
              |       getSupportedOptions()
              |       getSupportedSourceVersion()
              |
              v
     MarkedProcessor.process(...)
              |
              +--> getElementsAnnotatedWith(...)
              +--> processingEnv.getOptions()
              +--> Messager / Filer
```

These three pieces of **supported metadata** are part of the `Processor` contract, not "comments" for IDE display. If declared improperly, a processor may never be invoked, may trigger version warnings, or may fail to receive expected options.

**Primary goal of this lesson:** declare all three metadata items properly, observe them being read via APIs, and verify that the processor actually executes.

## 2. The Three Standard Metadata Annotations

| Annotation placed on processor class | Declared data | Corresponding API reader |
| --- | --- | --- |
| `@SupportedAnnotationTypes({...})` | Fully qualified names of annotation types the processor supports | `getSupportedAnnotationTypes()` → `Set<String>` |
| `@SupportedOptions({...})` | Names of supported processor options | `getSupportedOptions()` → `Set<String>` |
| `@SupportedSourceVersion(SourceVersion.RELEASE_17)` | **Highest source version** the processor claims it can handle | `getSupportedSourceVersion()` → `SourceVersion` |

These annotations belong to the `javax.annotation.processing` package. `SourceVersion` resides in `javax.lang.model`.

All three metadata annotations are intended to be placed on the **processor class**. For a processor extending `AbstractProcessor`, the default getter implementations read these very annotations. If you write a direct implementation of `Processor` instead, you must implement the getters yourself according to the contract.

A concise example:

```java
@SupportedAnnotationTypes("demo.Marked")
@SupportedOptions({"demo.mode", "demo.audit"})
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class MarkedProcessor extends AbstractProcessor {
    // process(...) is implemented in the full runnable example below.
}
```

This is **only an illustration of the declarations**, not a complete program; the full program with all imports, `process(...)`, and compile commands is in Section 6.

### What Is Supported Metadata?

- **Supported annotation types**: *which* annotations the processor cares about.
- **Supported options**: *which* configuration options passed via `javac` the processor understands.
- **Supported source version**: up to *which* Java language version the processor commits to understanding the source model.

They do not replace `@Target`/`@Retention` on domain annotations, do not automatically activate a processor that was not configured with the compiler tool, and do not guarantee the processor's own logic is bug-free.

## 3. Declaring Supported Annotation Types

Common syntax:

```java
@SupportedAnnotationTypes("demo.Marked")
```

`"demo.Marked"` is the **canonical name string** of the annotation interface being processed, not `Marked.class` and not the processor class name. In the example, source code uses `@demo.Marked` or `import demo.Marked; @Marked`.

Other valid patterns under the `Processor` contract:

| String | Meaning |
| --- | --- |
| `"demo.Marked"` | Only this specific annotation type. |
| `"demo.*"` | Any annotation interface whose canonical name starts with `demo.`. |
| `"*"` | All annotation types, including cases where the annotation set is empty. |
| `"my.module/demo.Marked"` | Only the specific annotation in named module `my.module` when the environment supports modules. |

**Do not overuse `"*"`** "just to be safe." The processor will receive unrelated cases, potentially increasing overhead and affecting how other processors are called if it claims annotations indiscriminately. For targeted tasks, list fully qualified type names, expandable with multiple strings:

```java
@SupportedAnnotationTypes({
    "demo.Marked",
    "demo.AnotherMarker"
})
```

If an annotation type does not match the supported list, the processor may not be invoked for that type. With `AbstractProcessor`, omitting `@SupportedAnnotationTypes` causes the default getter to return an empty set—not a promise to "support everything."

**Key distinction to remember:** `@SupportedAnnotationTypes` goes **on the processor**. The handled annotation, such as `@Marked`, may independently declare `@Target(ElementType.TYPE)` and `@Retention(RetentionPolicy.SOURCE)`. Those are different metadata with a different purpose.

## 4. Declaring Supported Options and Passing `-A`

A processor can allow users to configure behavior—for instance, enabling validation mode and audit logging:

```java
@SupportedOptions({"demo.mode", "demo.audit"})
```

The names declared here are **bare keys**, without the `-A` prefix and without the `=value` suffix.

With `javac`, you can pass:

```text
-Ademo.mode=strict
-Ademo.audit
```

Inside the processor, read them with:

```java
String mode = processingEnv.getOptions()
        .getOrDefault("demo.mode", "normal");

boolean audit = processingEnv.getOptions()
        .containsKey("demo.audit");
```

Per the API contract, `processingEnv.getOptions()` returns a `Map<String, String>`. For an option passed **with a key but no value** (such as `-Ademo.audit`), the mapped value may be `null`; therefore, `containsKey("demo.audit")` is what reliably answers whether the flag is enabled. Checking only `get("demo.audit") != null` can lead to the wrong conclusion.

| Case | `containsKey("demo.mode")` | `get("demo.mode")` |
| --- | --- | --- |
| Option omitted | `false` | `null` |
| `-Ademo.mode=strict` | `true` | `"strict"` |
| `-Ademo.mode` | `true` | `null` |
| `-Ademo.mode=` | `true` | Usually empty string, depending on tool/implementation |

**Declaring a supported option does not automatically validate its value.** If `demo.mode` only accepts `strict` or `normal`, the processor must validate it explicitly and emit `Diagnostic.Kind.ERROR` for unsupported values. An unrecognized option name may cause `javac` to emit an "unrecognized processor option" warning, but you should not treat that warning as a substitute for domain validation.

According to `Processor.getSupportedOptions()`, each option name must be a dot-separated sequence of valid identifiers. `demo.mode` is valid; a hyphenated name like `demo-mode` does not conform to this format.

## 5. Declaring the Supported Source Version

Example pinned to Java 17:

```java
@SupportedSourceVersion(SourceVersion.RELEASE_17)
```

This means the processor declares its **highest supported source version** is Java 17. It does not mean "minimum Java version required to run the processor," and it does not replace compiler options.

Three concepts that are easily confused:

| Value | Question Answered |
| --- | --- |
| `processor.getSupportedSourceVersion()` | *Up to which Java language level* does this processor claim to handle? |
| `processingEnv.getSourceVersion()` | *Which source version* is the current annotation processing run configured for? |
| `SourceVersion.latestSupported()` | *Which source version* does the current runtime/model API fully support? |

If you run `javac --release 17 ...` on JDK 24, a processor declaring `RELEASE_17` and the compiler targeting Java 17 source are consistent. `RELEASE_17` does not automatically update to the host JDK version.

If the build changes to `--release 21` while the processor still declares `RELEASE_17`, `javac` may emit a **warning that the processor supports a source version lower than the source being compiled**. This is a prompt to verify compatibility, not a reason to suppress all warnings.

### Fixed Version vs. Dynamic Version Selection

**Fixed approach:**

```java
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class MarkedProcessor extends AbstractProcessor {
    // ...
}
```

Advantage: the contract is explicit and the compiler warns when the application raises its source level before the processor is certified compatible. Drawback: when upgrading the Java target, the team must test the processor and update its metadata accordingly.

**Dynamic approach** (when the processor genuinely supports the source model provided by the current JDK):

```java
@Override
public SourceVersion getSupportedSourceVersion() {
    return SourceVersion.latestSupported();
}
```

This is an **alternative snippet**—do not place it alongside `@SupportedSourceVersion(RELEASE_17)` expecting the annotation to take precedence; the overridden getter supplies the actual returned value. `latestSupported()` returns the version fully supported by the execution environment, which does not automatically mean your processor understands every new language construct. **Only use the dynamic approach if the processor logic is designed and tested for newer Java releases.**

To inspect the source level of the current processing run:

```java
SourceVersion currentSource = processingEnv.getSourceVersion();
```

Only call this after the processor has been initialized by the tool via `init(...)`, because `processingEnv` is set by `AbstractProcessor`. Reading `processingEnv` inside the constructor violates the lifecycle.

**Specifically:** `--release 17` is a compiler option for compiling the *target sources* as Java 17. `@SupportedSourceVersion(RELEASE_17)` is metadata of the *processor*. Aligning both keeps the demo free of unnecessary version warnings; do not conflate them.

## 6. Complete Runnable Java 17+ Example: Annotation, Processor, Options, and Metadata Inspection

We will build an example containing:

- `demo.Marked`: the annotation used in source code.
- `demo.Example`: a class annotated with `@Marked`.
- `demo.processor.MarkedProcessor`: an annotation processor accepting annotation type `demo.Marked`, two options `demo.mode` and `demo.audit`, and source version `RELEASE_17`.
- `demo.processor.MetadataCheck`: a Java program that directly reads the three getters to prove the metadata.
- The processor creates a verification file `processor-proof.txt` via `Filer`, recording which class was processed and whether the options were received.

### 6.1. Project Structure

```text
annotation-demo/
├── processor/
│   └── demo/
│       └── processor/
│           ├── MarkedProcessor.java
│           └── MetadataCheck.java
├── src/
│   └── demo/
│       ├── Marked.java
│       └── Example.java
└── out/
    ├── processor/      (created during build)
    └── classes/        (created during build)
```

Save each file matching its exact package and public class name. Initially `out` may not exist; create the two output directories using the commands below.

### 6.2. Source Annotation: `src/demo/Marked.java`

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface Marked {}
```

`@Target(ElementType.TYPE)` restricts where this annotation can be applied to appropriate type declarations, such as classes. `@Retention(RetentionPolicy.SOURCE)` indicates the annotation is used for compile-time checks/processing and does not need to be retained in bytecode for runtime reflection.

**This is not `@SupportedAnnotationTypes`**: `@Marked` goes on user declarations; `@SupportedAnnotationTypes` goes on the processor and tells `javac` that the processor handles `@Marked`.

### 6.3. Code Using the Annotation: `src/demo/Example.java`

```java
package demo;

@Marked
public class Example {}
```

`Example` bears one annotation. When `javac` receives this source with the processor configured, `MarkedProcessor` finds `Example` via `roundEnv.getElementsAnnotatedWith(...)`.

### 6.4. Full Processor: `processor/demo/processor/MarkedProcessor.java`

```java
package demo.processor;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedOptions;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.FileObject;
import javax.tools.StandardLocation;

@SupportedAnnotationTypes("demo.Marked")
@SupportedOptions({"demo.mode", "demo.audit"})
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class MarkedProcessor extends AbstractProcessor {
    private boolean generated;

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {
        if (roundEnv.processingOver() || generated) {
            return true;
        }

        String mode = processingEnv.getOptions()
                .getOrDefault("demo.mode", "normal");
        boolean audit = processingEnv.getOptions().containsKey("demo.audit");

        for (TypeElement annotation : annotations) {
            for (Element element : roundEnv.getElementsAnnotatedWith(annotation)) {
                try {
                    FileObject report = processingEnv.getFiler().createResource(
                            StandardLocation.CLASS_OUTPUT, "",
                            "processor-proof.txt", element);
                    try (Writer writer = report.openWriter()) {
                        writer.write("type=" + element.getSimpleName() + "\n");
                        writer.write("mode=" + mode + "\n");
                        writer.write("audit=" + audit + "\n");
                    }
                    generated = true;
                } catch (IOException e) {
                    processingEnv.getMessager().printMessage(
                            Diagnostic.Kind.ERROR,
                            "Could not write processor report: " + e.getMessage(),
                            element);
                }
            }
        }
        return true;
    }
}
```

Key lines explained:

1. The three `@Supported...` annotations publish the processor's **supported metadata**.
2. The class extends `AbstractProcessor` to use the default getters and `processingEnv`.
3. `process(...)` receives the set of annotation `TypeElement`s the compiler delivers for the round and a `RoundEnvironment` containing matching elements.
4. `roundEnv.processingOver()` indicates the final round; the demo creates no extra resources in the final round.
5. `getOptions()` reads both options. `demo.audit` is detected via `containsKey`, so it works even when passed as a valueless flag.
6. `getElementsAnnotatedWith(annotation)` retrieves declarations bearing the annotation; in the demo this is `Example`.
7. `Filer.createResource(StandardLocation.CLASS_OUTPUT, ...)` writes a **report** file to the compiler's class output. This serves as proof that the processor ran, not a mandatory behavior for every annotation processor.
8. `Messager.printMessage(ERROR, ...)` converts resource-writing failures into compilation diagnostics instead of swallowing exceptions.
9. `return true` informs the infrastructure that the processor **claims** the annotation types received in this round; it does not by itself cause other processors to run or ignore compile errors.

**Intentional limitation of this example:** there is only one `@Marked` class. `processor-proof.txt` is created **once** for demonstration purposes. When building a processor supporting dozens of elements, aggregate data and emit the file once, keeping in mind that `Filer` forbids recreating the same file within one processing run. `generated` prevents recreation in a later round; production applications must also avoid duplicate writes across multiple elements in the **same round**.

### 6.5. Program Reading Metadata: `processor/demo/processor/MetadataCheck.java`

```java
package demo.processor;

import java.util.TreeSet;

public final class MetadataCheck {
    public static void main(String[] args) {
        var processor = new MarkedProcessor();
        System.out.println("annotations=" +
                processor.getSupportedAnnotationTypes());
        System.out.println("options=" +
                new TreeSet<>(processor.getSupportedOptions()));
        System.out.println("source=" +
                processor.getSupportedSourceVersion());
    }
}
```

This program **only reads metadata**; it does not perform annotation processing itself. Instantiating `MarkedProcessor` directly is valid for calling these three getters here; `process(...)` requires `javac` to initialize the processor via `init(...)` and supply rounds.

`TreeSet` sorts option names for deterministic output, since `Set` does not generally guarantee iteration order.

### 6.6. Building and Running on Windows PowerShell

From the `annotation-demo` root directory, run:

```powershell
New-Item -ItemType Directory -Force out\processor, out\classes | Out-Null

javac --release 17 -d out\processor processor\demo\processor\MarkedProcessor.java processor\demo\processor\MetadataCheck.java
java -cp out\processor demo.processor.MetadataCheck

javac --release 17 -processorpath out\processor -processor demo.processor.MarkedProcessor '-Ademo.mode=strict' '-Ademo.audit' -d out\classes src\demo\Marked.java src\demo\Example.java

Get-Content out\classes\processor-proof.txt
Test-Path out\classes\demo\Example.class
```

**PowerShell note:** Arguments starting with `-A` are enclosed in single quotes such as `'-Ademo.mode=strict'` so they are passed as **a single intact argument** to `javac`. In some PowerShell/Windows native command invocations, omitting quotes can split the argument unexpectedly.

### 6.7. Equivalent Commands on Linux/macOS

```bash
mkdir -p out/processor out/classes

javac --release 17 -d out/processor \
  processor/demo/processor/MarkedProcessor.java \
  processor/demo/processor/MetadataCheck.java

java -cp out/processor demo.processor.MetadataCheck

javac --release 17 \
  -processorpath out/processor \
  -processor demo.processor.MarkedProcessor \
  -Ademo.mode=strict -Ademo.audit \
  -d out/classes \
  src/demo/Marked.java src/demo/Example.java

cat out/classes/processor-proof.txt
test -f out/classes/demo/Example.class && echo class.exists=true
```

Both command sequences **explicitly name the processor**. `-processorpath out/processor` holds `MarkedProcessor.class`; `-processor demo.processor.MarkedProcessor` selects that exact processor. Because it is explicitly configured, the example does not depend on whether `javac` automatically scans processors on the classpath.

### 6.8. Output Verified with JDK 24

The three lines from `MetadataCheck`:

```text
annotations=[demo.Marked]
options=[demo.audit, demo.mode]
source=RELEASE_17
```

Contents of `out/classes/processor-proof.txt`:

```text
type=Example
mode=strict
audit=true
```

The class existence check returns `True` in PowerShell or `class.exists=true` in the `bash` command above.

These outputs confirm that **all three metadata components** are read properly and that the processor **actually executed**. `Example.class` is produced because the command performs annotation processing **and compilation**—not `-proc:only`.

No arbitrary compiler warnings or line/column positions are used to predict stdout. `MetadataCheck` output, the resource name, and the content written by the processor are verified directly; the documentation does not rely on compiler warning wording that may vary across JDK versions.

## 7. How javac Discovers and Activates Processors in Modern Java

Starting in JDK 23, `javac` **does not automatically run annotation processors simply because they happen to be present on the classpath** without explicit activation configuration. The old behavior could easily cause unintended builds; with modern toolchains, select processors and processor paths explicitly.

Options to know:

| `javac` Option | Effect |
| --- | --- |
| `-processor demo.processor.MarkedProcessor` | Directly select the processor to run. |
| `-processorpath out/processor` / `--processor-path out/processor` | Specify where to locate processors in classpath mode. |
| `--processor-module-path <path>` | Specify where to locate processors in module mode when using JPMS appropriately. |
| `-proc:only` | Run annotation processing only, without performing the subsequent class compilation phase. |
| `-proc:full` | Perform annotation processing and compilation. |
| `-proc:none` | Do not run annotation processing. |
| `-Akey=value` / `-Aflag` | Pass processor-specific options. |

In the example, specifying `-processor` is an explicit configuration telling `javac` which processor must run, including on JDK 23+. `-proc:full` is also an explicit choice when you want processing and compilation, yet **you should not enable broad discovery indiscriminately** when an application must strictly control which processors are permitted to execute. With untrusted sources or dependencies, processor execution privileges should be tightly governed.

**Distinguishing capability from discovery:**

- `@SupportedAnnotationTypes` **does not register** a processor with the compiler.
- `-processor ...` selects a concrete processor; that processor declares which annotation types it handles.
- When processor names are not explicitly listed, the tool may discover processors via a properly configured service provider mechanism, such as `META-INF/services/javax.annotation.processing.Processor` on the processor path. This remains a supported mechanism, though modern builds should explicitly configure processor paths or approved processor lists.
- `@SupportedOptions` only declares options accepted by the processor; it does not enable annotation processing.

When building Maven/Gradle projects, use the build tool's dedicated annotation processor configuration so the processor classpath stays separate from runtime dependencies when appropriate. Do not assume every build plugin/version scans processors identically.

## 8. Valued Options, Flag Options, and Error Handling

A processor accepting options should generally follow three rules:

1. **Exact, namespaced names**, such as `demo.mode` instead of `mode` to prevent collisions.
2. **Accepted values and defaults**, such as `normal` or `strict`.
3. **Invalid option handling**, such as emitting `Diagnostic.Kind.ERROR` to stop the compiler rather than silently falling back on an unknown value.

Snippet to add inside `process(...)` to validate `demo.mode`:

```java
String mode = processingEnv.getOptions()
        .getOrDefault("demo.mode", "normal");

if (!"normal".equals(mode) && !"strict".equals(mode)) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR,
            "demo.mode must be normal or strict");
    return true;
}
```

This is an **optional extension snippet**, not a standalone runnable class. Add it if you truly need to constrain the option; do not assemble a new program from this snippet alone.

For `-Ademo.audit`, the proper way to check **whether the flag was passed** is:

```java
boolean auditEnabled =
        processingEnv.getOptions().containsKey("demo.audit");
```

If you only call `get("demo.audit")`, you will receive `null` both when the key is absent and when the key is passed without a value.

Also do not assume every `javac` option is a processor option. For example, `--release 17` and `-d out/classes` are **compiler options**; they are not keys in `getOptions()`. Only processor-specific options passed via `-A` or the equivalent API appear in that map.

## 9. Source Version: Java Upgrade Policy and Compatibility Testing

### 9.1. Why Declare a Specific Version in Long-Lived Libraries?

A processor may inspect `TypeElement`, `ExecutableElement`, `AnnotationMirror`, type hierarchies, record components, or newer Java constructs. If a processor has only been tested against Java 17, declaring `RELEASE_17` makes that boundary explicit.

When an application upgrades its compiler/source target to Java 21, 24, or 27, you should:

- Run integration tests with the new source level you actually need to support.
- Verify how annotations on new language constructs are handled where relevant.
- Update `@SupportedSourceVersion` **after verifying** processor compatibility, or override the getter with a controlled strategy.
- Distinguish the JDK **running the processor** from the source/bytecode level **the compiler targets for the application**.

### 9.2. `SourceVersion.latestSupported()` Is Not an Automatic Guarantee

`SourceVersion.latestSupported()` is a current API returning the source version fully supported by the execution environment. Overriding the getter to return it is valid **when the processor genuinely handles newer language models correctly**.

If a processor relies on specific AST patterns or assumes Java 17 syntax, always returning `latestSupported()` can **suppress compatibility warnings**. Do not use it merely to "silence warnings." Conversely, a processor that inspects annotations on types using very stable standard APIs may suit a broader support strategy—but still requires testing.

### 9.3. Why Is `processingEnv.getSourceVersion()` Different?

`@SupportedSourceVersion` is the **processor's declared capability**. `processingEnv.getSourceVersion()` is the **configured source version of the current compilation run**. A processor can compare the two to select processing branches, emit warnings, or verify minimum source version requirements for features.

In named modules, annotation processing classes live in the standard `java.compiler` module. If a processor is packaged as a named module, its service provider and module path configuration differ from the classpath example, but the three metadata getters on `Processor` carry the same semantics.

## 10. Rounds, Claiming, and Processor Lifecycle

The compiler may invoke `process(...)` over **multiple rounds** if new source files are generated. Keep in mind:

- The processor is instantiated and initialized (`init(ProcessingEnvironment)`), and its three supported metadata getters are queried by the processing infrastructure; a new instance is not created for each `process(...)` call.
- `roundEnv.getElementsAnnotatedWith(...)` supplies elements relevant to annotations in the current round.
- `roundEnv.processingOver()` indicates the final round; normally no new sources or files should be created in this round.
- Returning `true` indicates the processor **claims** the annotation types it handled in the round; `false` leaves them unclaimed so other processors may still process them.
- `Filer` enforces unique file creation; do not call `createResource(...)` multiple times for the same file within one run.

The demo has one `@Marked` class and one report; it is not an aggregating multi-annotation framework. When scaling up, store appropriate state across rounds, collect elements to process, and write resources or generated sources once at the appropriate lifecycle point.

Do not use `process(...)` to execute arbitrary application runtime logic. This is **compile time**; it can slow down builds and create files that build tools must manage.

## 11. Common Mistakes and How to Fix Them

| Symptom | Typical Cause | Resolution |
| --- | --- | --- |
| Processor is not invoked | Processor not selected/discovered or wrong processor path. | Pass `-processor <fqcn>` and `-processorpath <path>`, verifying processor `.class` files exist. |
| `process(...)` does not receive `@Marked` | Wrong name in `@SupportedAnnotationTypes`, e.g., `"Marked"` when the type is `demo.Marked`. | Use the canonical annotation name with the exact package. |
| `demo.mode` is not received | Forgot `-A` or typo in key. | Pass `-Ademo.mode=strict`, declare `@SupportedOptions("demo.mode")`, and read `getOptions()`. |
| Flag `-Ademo.audit` treated as disabled | `get("demo.audit")` returns `null` even when the key is passed without a value. | Use `containsKey("demo.audit")`. |
| `javac` warns about unrecognized processor option | Key not declared as supported by any processor, or misspelled. | Check the list in `@SupportedOptions`. |
| `javac` warns about low supported source version | Processor declares `RELEASE_17` while compiler processes a newer source version. | Test and then update the supported version; do not blindly suppress warnings. |
| `processor-proof.txt` is missing | Processor did not run, found no annotations, or lacked permissions/valid output location. | Check `-processor`, supported types, `-d`, and diagnostics. |
| Report exists but `Example.class` is missing | Compilation used `-proc:only` or failed in another compilation phase. | Run processing + compilation; inspect exit status and diagnostics; do not expect `.class` after `-proc:only`. |
| `FilerException` or duplicate resource error | Created the same file name multiple times across elements or rounds. | Aggregate data and create the resource once. |
| `processingEnv` is uninitialized | Accessed in constructor or `process` called manually before `init`. | Let the compiler manage the lifecycle or explicitly call `init` in an appropriate test harness. |

## 12. Production Project Checklist

1. **Identify annotation types:** exact package and canonical name of annotations the processor will handle.
2. **Place `@SupportedAnnotationTypes` on the processor**, not confusing it with `@Target`/`@Retention` on domain annotations.
3. **Declare `@SupportedOptions` accurately**, keys only; document how to pass `-Akey=value` or `-Aflag`, and validate meaningful values.
4. **Declare only versions actually tested** via `@SupportedSourceVersion` or a deliberate `getSupportedSourceVersion()` override.
5. **Select processors explicitly:** configure `-processor` / processor path or appropriate build tool configuration rather than relying on implicit discovery.
6. **Distinguish `--release` from supported source version:** one is the compiler's target; the other is the processor's declared capability.
7. **Test metadata and behavior:** invoke getters directly and compile annotated sources, verifying outputs and diagnostics.
8. **Manage rounds and file generation:** avoid writing the same resource multiple times.
9. **Package in the right scope:** keep processors in compiler-only dependencies, out of the application's runtime classpath when unnecessary.
10. **Security:** annotation processors are Java code **that executes during the build**. Only allow trusted processors; isolate builds with untrusted code or dependencies when security policies require it.

## 13. Self-Check Questions

**Question 1.** Should `@SupportedAnnotationTypes("demo.Marked")` be placed on `demo.Marked` or on the `MarkedProcessor` class?

**Answer:** On `MarkedProcessor`. `demo.Marked` is the annotation used in source code; `@SupportedAnnotationTypes` metadata declares which types the processor handles.

**Question 2.** A processor declares `@SupportedOptions("demo.mode")`. What should be passed to `javac` to enable strict mode?

**Answer:** `-Ademo.mode=strict`. Inside the processor, read `processingEnv.getOptions().get("demo.mode")` and validate the value. Do not include the `-A` prefix in `@SupportedOptions`.

**Question 3.** Why doesn't `getOptions().get("demo.audit") == null` prove the flag was not passed?

**Answer:** An option can be passed with a key only (`-Ademo.audit`), yielding a `null` value. Use `containsKey(...)` to distinguish an absent key from a present key with no value.

**Question 4.** Does `@SupportedSourceVersion(RELEASE_17)` mean the processor can only run on JDK 17?

**Answer:** No. It states that the **highest source version the processor claims to support** is Java 17, not a minimum/maximum JVM requirement for running it. The processor can run on JDK 24 while processing `--release 17` sources.

**Question 5.** On modern JDKs, is copying a processor onto the classpath enough for it to run automatically?

**Answer:** No. Starting in JDK 23, explicit annotation processing configuration is required. For example, pass `-processor demo.processor.MarkedProcessor` and `-processorpath out/processor`.

**Question 6.** Why shouldn't `SourceVersion.latestSupported()` be used merely to "silence warnings"?

**Answer:** It reflects the capabilities of the execution environment, not proof that your processor is compatible with every new Java feature. Declare only versions that have been designed for and tested.

**Question 7.** If `-proc:only` is used and `Example.class` is not generated, does that mean the processor failed to run?

**Answer:** No. `-proc:only` intentionally skips normal class compilation. Check diagnostics or reports produced by the processor, and use `-proc:full` or explicit compilation configuration when `.class` files are needed.

## Currently Applicable Official Reference Documentation

- [Java SE 27 — `Processor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html): contract for supported annotation types/options/source version, `init`, and rounds.
- [Java SE 26 — `AbstractProcessor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): default implementation of the three getters based on `@Supported...`.
- [Java SE 26 — `SupportedAnnotationTypes`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/SupportedAnnotationTypes.html): metadata annotation syntax.
- [Java SE 26 — `SupportedOptions`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/SupportedOptions.html): declaring processor-specific options.
- [Java SE 26 — `SupportedSourceVersion`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/SupportedSourceVersion.html): declaring maximum source level.
- [Java SE 27 — `SourceVersion`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/SourceVersion.html): `RELEASE_17`, `latest()`, and `latestSupported()`.
- [Oracle JDK 23 Release Notes — annotation processing activation change](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): requirement for explicit configuration starting in JDK 23.

**Remember:** `@SupportedAnnotationTypes` answers *which annotations*, `@SupportedOptions` answers *which options*, and `@SupportedSourceVersion` answers *up to which Java source version*. Declare them on the processor, verify via `AbstractProcessor` getters, test behavior against annotated sources, and always configure processors explicitly on modern JDKs.
