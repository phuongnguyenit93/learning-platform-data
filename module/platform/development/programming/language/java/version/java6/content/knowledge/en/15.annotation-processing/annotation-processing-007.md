# Messager and Source-Element-Attached Diagnostics in Annotation Processing (Java 17+)

## 1. What Problem Does Messager Solve?

In **Java Annotation Processing**, a processor inspects source code through the `Element` and `AnnotationMirror` model. When an annotation is invalid, merely calling `System.out.println(...)` or throwing a generic exception makes it hard for developers to know **which file, line, annotation, or value** is wrong. The official reporting mechanism is **`javax.annotation.processing.Messager`**.

`Messager` lets a processor emit **errors**, **warnings**, **mandatory warnings**, or **notes** in a structured form that compiler tools and IDEs can consume. More importantly, a processor can pass **`Element`, `AnnotationMirror`, and `AnnotationValue`** as *source location hints*, attaching the diagnostic to the specific declaration, annotation, or annotation member.

Example declaration:

```java
@Label("  ")
class Sample {}
```

If `@Label.value()` must not be blank, a good processor points directly to the string literal `"  "`, rather than vaguely reporting "config is invalid".

**Key takeaway:** `Messager` is part of the **Annotation Processing API still supported in Java 17+**. The processor obtains it from `ProcessingEnvironment.getMessager()` and calls it inside `process(...)`. Messages may be printed by `javac`, underlined in an IDE, or collected via `DiagnosticListener` through the Java Compiler API.

Objectives:
1. Distinguish `Messager` from `System.out`, exceptions, and `DiagnosticCollector`.
2. Understand the four `printMessage(...)` overloads and location precision.
3. Distinguish `Diagnostic.Kind` severities and the impact of `ERROR`.
4. Obtain valid `Element`, `AnnotationMirror`, and `AnnotationValue` references to report errors accurately.
5. Run a Java 17+ example with a **warning on the class declaration** and an **error on the annotation value**.
6. Integrate the processor into Gradle/Maven and test diagnostics reliably.

## 2. Where Does Messager Sit in the javac Pipeline?

```text
                Java Source
                    |
             JavaCompiler / javac
                    |
                Processor
        (AbstractProcessor.process)
                    |
         ProcessingEnvironment
               /         \
    ElementUtils/Types   Messager
              |             |
          Element           +-- NOTE / WARNING / ERROR
          AnnotationMirror       |
          AnnotationValue        +-- source hint location:
                                  element / annotation / value
                                        |
                                 DiagnosticListener
                                  / DiagnosticCollector
                                        |
                            IDE, console, build log, CI
```

Types to know:

| API | Role |
| --- | --- |
| `AbstractProcessor` or `Processor` | Extension point for processing annotations across compiler **rounds**. |
| `ProcessingEnvironment` | Provides processor tools, including `getMessager()`, `getElementUtils()`, `getTypeUtils()`, and `getFiler()`. |
| `Messager` | Emits errors, warnings, or notes, optionally attached to a *source position hint*. |
| `Element` | Model of a declaration such as a class, method, field, or parameter. |
| `AnnotationMirror` | Model of an annotation applied to an element. |
| `AnnotationValue` | Model of an annotation member's value. |
| `Diagnostic.Kind` | Severity levels: `ERROR`, `WARNING`, `MANDATORY_WARNING`, `NOTE`, `OTHER`. |
| `DiagnosticCollector` | **Compiler-caller-side** utility collecting diagnostics from a compilation task. |

Inside a processor:

```java
Messager messager = processingEnv.getMessager();
messager.printMessage(
        Diagnostic.Kind.ERROR,
        "The annotated declaration is invalid",
        element);
```

This is a **snippet**, not a standalone program: `element` must be an `Element` obtained from the current compiler round. `processingEnv` is managed by `AbstractProcessor` after the processor is initialized via `init(...)`; you never instantiate `Messager` manually.

A compilation caller using the Java Compiler API can pass a `DiagnosticCollector<JavaFileObject>` to `JavaCompiler.getTask(...)`. When the processor invokes `Messager.printMessage(...)`, the diagnostic becomes part of the compiler output; there is no guarantee that the text must go directly to `System.err`.

## 3. Four printMessage Overloads: Choosing Location Granularity

Java SE 17 and newer Java releases provide these four overloads:

| Overload | Location Hint | When to Choose |
| --- | --- | --- |
| `printMessage(kind, msg)` | Not attached to a specific declaration | General processor errors/warnings or global configuration issues. |
| `printMessage(kind, msg, element)` | Declaration of `Element` | Invalid class, method, field name, or element structure. |
| `printMessage(kind, msg, element, annotationMirror)` | Annotation on the element | Invalid annotation usage or conflict between annotations. |
| `printMessage(kind, msg, element, annotationMirror, annotationValue)` | Specific value inside the annotation | Invalid string, number, enum, or class value on an annotation member. |

Actual signatures:

```java
void printMessage(Diagnostic.Kind kind, CharSequence msg);

void printMessage(Diagnostic.Kind kind, CharSequence msg,
                  Element e);

void printMessage(Diagnostic.Kind kind, CharSequence msg,
                  Element e, AnnotationMirror a);

void printMessage(Diagnostic.Kind kind, CharSequence msg,
                  Element e, AnnotationMirror a, AnnotationValue v);
```

The four lines above are **API declarations**, not methods to write yourself in the same class.

**Important constraints:**
- `e` must describe the element genuinely associated with the error.
- `a` must be an annotation mirror applied to `e` itself.
- `v` must be a value belonging to annotation `a`, not an arbitrary `String` object or fabricated value.
- These objects should come from the **active compiler model being processed**. Never retain and reuse `Element`/`AnnotationMirror` handles from another compilation task.

Precision is a **location hint**, not an absolute coordinate guarantee. Per the API, tools may fail to locate the position or provide an approximate location, particularly for elements from compiled class files, synthesized annotations, defaulted values absent from source, or across different compilers/IDEs.

Example of reporting the same error at each level:

```java
messager.printMessage(
        Diagnostic.Kind.ERROR, "Invalid label");

messager.printMessage(
        Diagnostic.Kind.ERROR, "Invalid label", element);

messager.printMessage(
        Diagnostic.Kind.ERROR, "Invalid label", element, mirror);

messager.printMessage(
        Diagnostic.Kind.ERROR, "Invalid label", element, mirror, value);
```

This is an **illustrative snippet**: `messager`, `element`, `mirror`, and `value` must come from the processor and refer to the same valid element–annotation–value relationship. Whenever possible, prefer the **most specific overload matching the issue**, giving IDEs and compilers maximum information to pinpoint the source location.

## 4. Diagnostic.Kind: Message Severities and Impact

| Kind | Meaning | Appropriate Usage |
| --- | --- | --- |
| `ERROR` | Compilation error emitted by the processor. | Annotation violates a mandatory constraint; compilation must fail. |
| `WARNING` | Standard warning; compilation can proceed. | Questionable pattern or discouraged configuration not yet fatal. |
| `MANDATORY_WARNING` | Warning that the tool is required to report per diagnostic contract. | Issue flagged as mandatory warning per tool rules. Do not use as a substitute for `ERROR`. |
| `NOTE` | Informational note. | Brief helpful debug info; avoid excessive output. |
| `OTHER` | Message outside the four groups above. | Rarely useful for domain validation; prefer explicit kinds. |

Principles:
- Calling `messager.printMessage(Diagnostic.Kind.ERROR, "...", e)` **marks a compiler error**, eliminating the need to throw an exception to halt the processor. The processor can continue safely to report additional useful errors in the same pass.
- A warning **does not fail compilation by default**, though build flags like `-Werror` can promote warnings to errors.
- Errors may be rendered visually by an IDE or captured programmatically; do not gauge success by searching console output for the string "error".
- `NOTE` messages should not leak secrets or sensitive user source data. Build logs are often retained in CI.
- There is no rule requiring a single diagnostic per logical error, though you should **avoid repeating** the same message across rounds.

## 5. Obtaining Element, AnnotationMirror, and AnnotationValue Properly

Typically, `process(...)` receives a set of annotation `TypeElement`s to process along with `RoundEnvironment`. Relevant elements can be retrieved with:

```java
for (TypeElement annotation : annotations) {
    for (Element element :
            roundEnv.getElementsAnnotatedWith(annotation)) {
        // element is a declaration bearing that annotation
    }
}
```

This snippet belongs inside `process(...)`. Do not use runtime reflection such as `Class.getAnnotation(...)` to inspect source code: annotation processors operate on the **compile-time model**, including classes that do not yet have bytecode.

To locate a specific annotation on an element:

```java
for (AnnotationMirror mirror : element.getAnnotationMirrors()) {
    if (!mirror.getAnnotationType().asElement()
            .equals(annotation)) {
        continue;
    }
    // mirror matches the TypeElement of the annotation being processed
}
```

This is also a snippet, where `annotation` is the annotation's `TypeElement` and `element` is a declaration in the current compiler round.

To retrieve values written explicitly in the annotation:

```java
for (var entry : mirror.getElementValues().entrySet()) {
    if (entry.getKey().getSimpleName().contentEquals("value")) {
        AnnotationValue value = entry.getValue();
        Object raw = value.getValue();
        // Validate raw according to the expected type of the annotation member.
    }
}
```

`getElementValues()` returns only values **explicitly written** in the annotation. If you also want default values applied, call `processingEnv.getElementUtils().getElementValuesWithDefaults(mirror)` to get the complete logical map. However, default values **do not appear at the annotation use site in source**, so you cannot expect a diagnostic to point to a non-existent literal. When a default value causes an error, attach the hint to the annotation or element.

**Do not cast every `AnnotationValue` to `String`.** A value may be a primitive, `String`, enum constant, `TypeMirror`, nested annotation, or list of values (array). Handle it according to the annotation member's contract—for example, using `instanceof String` when the member is declared as `String value()`.

## 6. Runnable Java 17+ Program: Diagnostics Pointing to Class and Literal

This example fits in a **single file**, `MessagerDemo.java`. It:
1. Creates an in-memory Java source containing `@Label("  ")` and class `Sample`.
2. Uses `JavaCompiler` to invoke the annotation processor directly via `task.setProcessors(...)`.
3. Emits a `WARNING` attached to the class `Element`, and an `ERROR` attached to the `AnnotationValue`.
4. Uses `DiagnosticCollector` to capture diagnostics and prints their kind, line number, and message.

This approach **does not depend on implicit processor discovery** and works on JDK 17+. It passes `--release 17` and `-proc:only` to run annotation processing without emitting `.class` files for the sample source.

### 6.1. Complete Source Code: MessagerDemo.java

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.Messager;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.AnnotationMirror;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class MessagerDemo {

    @SupportedAnnotationTypes("demo.Label")
    @SupportedSourceVersion(SourceVersion.RELEASE_17)
    public static final class CheckProcessor extends AbstractProcessor {
        @Override
        public boolean process(
                Set<? extends TypeElement> annotations,
                RoundEnvironment round) {

            if (round.processingOver()) {
                return true;
            }

            Messager messager = processingEnv.getMessager();

            for (TypeElement annotation : annotations) {
                for (Element element :
                        round.getElementsAnnotatedWith(annotation)) {

                    // Warning attached to the Sample class declaration.
                    messager.printMessage(
                            Diagnostic.Kind.WARNING,
                            "checking " + element.getSimpleName(),
                            element);

                    for (AnnotationMirror mirror :
                            element.getAnnotationMirrors()) {
                        if (!mirror.getAnnotationType()
                                .asElement().equals(annotation)) {
                            continue;
                        }

                        for (var entry :
                                mirror.getElementValues().entrySet()) {

                            if (entry.getKey().getSimpleName()
                                    .contentEquals("value")
                                    && entry.getValue().getValue()
                                            instanceof String value
                                    && value.isBlank()) {

                                // Error attached to the "  " literal in @Label.
                                messager.printMessage(
                                        Diagnostic.Kind.ERROR,
                                        "label must not be blank",
                                        element, mirror, entry.getValue());
                            }
                        }
                    }
                }
            }
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "A JDK with jdk.compiler is required");
        }

        String code = """
                package demo;
                @interface Label { String value(); }
                @Label("  ")
                class Sample {}
                """;

        JavaFileObject source = new SimpleJavaFileObject(
                URI.create("string:///demo/Sample.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(
                    boolean ignoreEncodingErrors) {
                return code;
            }
        };

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager manager =
                     compiler.getStandardFileManager(
                             diagnostics, Locale.ROOT,
                             StandardCharsets.UTF_8)) {

            JavaCompiler.CompilationTask task = compiler.getTask(
                    null,
                    manager,
                    diagnostics,
                    List.of("--release", "17", "-proc:only"),
                    null,
                    List.of(source));

            // Explicitly provide the processor rather than relying on auto-discovery.
            task.setProcessors(List.of(new CheckProcessor()));

            boolean compiled = Boolean.TRUE.equals(task.call());
            System.out.println("success=" + compiled);

            for (var diagnostic : diagnostics.getDiagnostics()) {
                if (diagnostic.getKind() == Diagnostic.Kind.WARNING
                        || diagnostic.getKind()
                                == Diagnostic.Kind.ERROR) {
                    System.out.println(
                            diagnostic.getKind()
                            + " line=" + diagnostic.getLineNumber()
                            + " message="
                            + diagnostic.getMessage(Locale.ROOT));
                }
            }
        }
    }
}
```

### 6.2. Compilation, Execution, and Stdout

From the directory containing `MessagerDemo.java`, using **JDK 17 or newer**:

```bash
javac MessagerDemo.java
java MessagerDemo
```

With the verified `javac`/JDK, exact stdout is:

```text
success=false
WARNING line=4 message=checking Sample
ERROR line=3 message=label must not be blank
```

**Why line 4 and line 3?**
- The `code` string creates a source file where line 1 is `package demo;`, line 2 is `@interface Label`, line 3 is `@Label("  ")`, and line 4 is `class Sample {}`.
- The overload taking `Element` attaches the warning to the `Sample` declaration on **line 4**.
- The overload taking `Element, AnnotationMirror, AnnotationValue` attaches the error to the **annotation value on line 3**.
- `success=false` is expected because the processor emitted `Diagnostic.Kind.ERROR`, not because of invalid Java syntax.
- `-proc:only` runs the processor without generating class output for `demo.Sample`. If you omit this flag and use full compilation, diagnostics are still reported, and the task fails whenever `ERROR` is emitted.

Exact messages, locations, and diagnostic ordering may differ across compilers or IDEs, especially for generated sources or unavailable positions. The output above is fixed for the **tested `javac`** on this exact source; production applications should not perform verbatim string or line-number comparisons without controlling the compiler and source.

### 6.3. Experimenting with Code Changes

To observe the **error-free** case, change the annotation line in the source string from:

```java
@Label("  ")
```

to:

```java
@Label("valid")
```

These two snippets represent the **source inside the text block**, not standalone programs. When rerun:
- The processor still emits the example `WARNING` (because the warning call is unconditional for annotated classes).
- There is no `"label must not be blank"` `ERROR`.
- `task.call()` returns `true` in a valid compiler environment, even with `-proc:only`.

In real processors, emit `WARNING` only when an actual issue exists and avoid unconditionally warning on every element as the demo does.

## 7. Pinpointing Diagnostics on Annotations and Annotation Values

Suppose an annotation has two members:

```java
@interface Route {
    String path();
    String method() default "GET";
}

@Route(path = "", method = "POST")
class Resource {}
```

When validating that `path` is non-empty, locate the `AnnotationMirror` for `Route` and the `AnnotationValue` for `path`, then use the five-argument overload:

```java
messager.printMessage(
        Diagnostic.Kind.ERROR,
        "path must not be blank",
        resourceElement,
        routeMirror,
        pathAnnotationValue);
```

This is an **illustrative snippet**, not standalone: `resourceElement`, `routeMirror`, and `pathAnnotationValue` come from the current compilation task's model. Do not attach every error only to the class when you can pinpoint the offending annotation member.

If `method` uses its default `"GET"` and the author writes only `@Route(path="/x")`:
- `routeMirror.getElementValues()` **does not contain** an entry for `method` because it was not explicitly written.
- `Elements.getElementValuesWithDefaults(routeMirror)` returns the logical value `"GET"`.
- If that default causes an error, there is no `method = "GET"` literal on `Resource` to point to; attach the hint to the annotation or class and state the cause clearly in the message.

For repeatable annotations, elements may appear wrapped in a container annotation; the processor must handle the container and its model structure accordingly. Never assume `getAnnotationMirrors()` always presents repeated annotations in a single uniform shape across all cases.

## 8. Structuring an Annotation Processor in Practice

In practice, a processor is usually packaged in its own JAR:

```text
app/
  src/main/java/...
checks-api/
  src/main/java/demo/validation/Label.java
checks-processor/
  src/main/java/demo/validation/LabelProcessor.java
  src/main/resources/META-INF/services/
    javax.annotation.processing.Processor
```

**Important design points:**
1. **Annotation API** and **processor implementation** have distinct roles. Application code needs the annotation on its compile classpath; the processor runs inside the build tool's environment.
2. Register the processor via `META-INF/services/javax.annotation.processing.Processor` containing the **fully qualified processor class name** per standard SPI, or specify the processor explicitly via `-processor`/`CompilationTask.setProcessors`. When using named modules, declare `provides javax.annotation.processing.Processor with ...` per JPMS.
3. Builds should configure a separate **processor path/processor module path**; avoid leaking processors onto the runtime artifact.
4. In Gradle, use the `annotationProcessor` configuration; in Maven, configure processors according to your compiler plugin version rather than relying on arbitrary processors on the application classpath.
5. On modern JDKs, especially JDK 23 and later, **configure annotation processing explicitly** rather than relying on implicit processor discovery. To disable processing altogether, pass `-proc:none`.

Example dependency block in **Gradle Groovy DSL**, assuming projects are declared properly:

```groovy
dependencies {
    compileOnly project(':checks-api')
    annotationProcessor project(':checks-processor')
}
```

This is a **build.gradle snippet**, not Java code. When an annotation is needed at runtime, choose a dependency scope matching `@Retention` and runtime architecture; `compileOnly` is only an example for compile-time annotations. If the processor itself depends on the annotation API, the processor must declare and package that dependency on Gradle's **processor classpath**.

With **Maven**, configure annotation processors and their paths explicitly according to your Maven Compiler Plugin version, while ensuring the annotation API is present on the compile classpath. Verify with real build commands and processor logs: never assume that merely adding a processor JAR to `<dependencies>` guarantees execution.

## 9. When to Use Messager vs. Exceptions or Logging

| Need | Appropriate Tool | Reason |
| --- | --- | --- |
| User wrote an invalid annotation | `Messager.printMessage(ERROR, ..., element, mirror, value)` | This is an error in **consumer Java source**; point directly to what needs fixing. |
| Warn about a suboptimal field/method | `Messager.printMessage(WARNING, ..., element)` | IDEs can attach the warning to the declaration. |
| General info on processor configuration | `Messager.printMessage(NOTE, ...)` | Can appear in compiler/IDE output without tying to source. |
| Processor hits an unrecoverable environment failure | Exception with root-cause info; optionally an appropriate diagnostic | Not every failure stems from a user annotation error. |
| Performance tracing or internal telemetry | Build environment logger (used sparingly) | Logging is no substitute for source-attached diagnostics. |
| Caller of `JavaCompiler` wants to collect errors | `DiagnosticListener` or `DiagnosticCollector` | Outside the processor, receives structured kind, file, line, and message. |

Avoid overusing `System.out.println` inside a processor: stdout may not be routed as errors by IDEs, lacks source locations, is hard to parse reliably, and clutters logs. Also avoid throwing `IllegalArgumentException` for every developer declaration mistake: exceptions abort the processor without accurate source hints and prevent reporting subsequent errors.

## 10. Multi-Round Annotation Processing

A processor may be invoked multiple times within one compilation task. When a processor generates new sources via `Filer`, the compiler opens additional rounds; at the end, a final round runs with `roundEnv.processingOver() == true`.

Therefore:
- For element-attached diagnostics, inspect and report only for relevant elements in the current round.
- Do not hold references to `Element` or `AnnotationMirror` across separate compilation tasks; they belong to a single compiler environment.
- Pay attention to whether each round delivers new or previously seen elements to avoid emitting duplicate messages for the same condition.
- In the final round, avoid creating new sources as processing ends; summarize only truly needed diagnostics.
- `roundEnv.errorRaised()` tells you whether an error was raised in a previous round; a processor can skip emitting further generated artifacts once compilation is already invalid.
- The boolean return value of `process(...)` indicates whether the processor **claims** the processed annotations, not compilation success. **`return true` does not replace `Messager(ERROR, ...)`**, and `return false` does not fail compilation by itself.

Reference snippet:

```java
@Override
public boolean process(
        Set<? extends TypeElement> annotations,
        RoundEnvironment roundEnv) {

    if (roundEnv.processingOver()) {
        return true;
    }

    // Validate current round's annotated elements.
    // Use processingEnv.getMessager().printMessage(...) as needed.
    return true;
}
```

This is a snippet of an `AbstractProcessor` subclass configured with matching annotation types. The comment marks where validation logic belongs; it is not a complete processor.

## 11. Testing Diagnostics Properly

Merely invoking `javac` and grepping for the word "error" is insufficient for compiler integration tests. Verify using `JavaCompiler` and `DiagnosticCollector` (or an established compile-testing library if your project already uses one) based on structured fields:

```java
boolean hasExpectedError = diagnostics.getDiagnostics()
        .stream()
        .anyMatch(d ->
                d.getKind() == Diagnostic.Kind.ERROR
                && d.getMessage(Locale.ROOT)
                        .contains("label must not be blank"));
```

This is a **snippet** assuming `diagnostics` is already populated in a test. Also assert `task.call() == false` for validation errors. When you control both the exact source string and the compiler, you can inspect `getLineNumber()`, `getColumnNumber()`, and `getSource()`; however, never assume every compiler/IDE returns identical positions or message formatting.

A solid test suite should cover:
- **Valid annotation**: no `ERROR` diagnostics and compilation succeeds.
- **Invalid literal**: `ERROR` with the expected text, ideally attached to the offending member's `AnnotationValue`.
- **Invalid element declaration**: warning/error attached to the `Element`.
- **Default value**: error clearly described even when no literal exists in source.
- **Multiple errors in one file**: processor does not abort on the first error and avoids unexpected duplicate diagnostics.
- **Multiple rounds**: avoids duplicate reports or generating sources after the final round.
- **Compiler/build integration**: processor actually runs on the target Java toolchain, including across different processor path setups.

You can test with **`-Werror`** to ensure CI rejects warnings, though do not apply it mechanically: a demo like `MessagerDemo` intentionally emits a warning, so enabling `-Werror` changes its compilation outcome. Align on your project's warning policy.

## 12. Common Pitfalls Analysis

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Processor runs but emits only unlocated messages | Called `printMessage(kind, msg)` without `Element` | Pass the appropriate `Element` or annotation/value. |
| Error points to class instead of annotation literal | Used 3-argument overload even though `AnnotationValue` is available | Extract `AnnotationMirror` and member value; use the most specific overload. |
| 5-argument overload still yields approximate position | No exact source mapping, element came from a class file, or defaulted value | Accept API limitations and state full context in the message. |
| `getElementValues()` omits defaulted members | API returns only explicitly written members | Use `getElementValuesWithDefaults(...)` when defaults matter. |
| Processor never executes | Missing processor path/module path, service provider, or explicit processor flag | Pass `-processor` or `task.setProcessors`; configure Gradle/Maven explicitly. |
| `ERROR` fails the build | Expected behavior when a mandatory validation constraint is violated | Fix the annotation in user code; do not suppress the error. |
| Warning turns into a build failure | Build enables `-Werror` | Fix the warning or adjust policy; never swallow diagnostics. |
| Same error reported multiple times | Logic runs across rounds or loops redundantly | Scope checks per round/element; track already-reported cases if needed. |
| Processor throws "class not found" for uncompiled source | Used reflection instead of the annotation model API | Use `TypeElement`/`TypeMirror` and `Elements`/`Types` from the compile environment. |
| `System.out` shows in terminal but IDE shows no marker | Not a compiler diagnostic | Switch to `Messager`. |
| Test fails because message/line varies across JDKs | Overly rigid `javac` output string matching | Assert `Kind` and processor-controlled text; pin compiler if testing exact positions. |

## 13. Keeping Processors Safe and Effective

1. **Validate the model, not string-parsed ASTs:** use `Element`/`AnnotationMirror`/`AnnotationValue` instead of regex scanning source files.
2. **Keep messages concise and actionable:** state the violated rule, annotation/member name, and how to fix it when possible—e.g., `"@Label.value must be nonblank"`.
3. **Never expose sensitive data:** if an annotation holds secrets, avoid echoing raw literals into `Messager` since compiler/CI logs persist.
4. **Choose the right severity:** `ERROR` for mandatory constraints; `WARNING` for non-fatal issues; `NOTE` for essential informational output.
5. **Validate source location hints:** only pass mirrors/values belonging to the element being processed; never assume line/column numbers are always available.
6. **Do not abuse exceptions for user errors:** use `Messager` so compilers and IDEs get accurate source attachments.
7. **Configure processors explicitly in builds:** package the processor JAR and processor path properly; test on the real compiler instead of relying on uncontrolled discovery.
8. **Design for multiple rounds:** avoid duplicate reports, do not retain model references beyond the compilation task, and respect `processingOver()` and `errorRaised()`.
9. **Never treat annotation processors as sandboxed:** processors are Java code executing inside the compiler/build process with the process's file/network privileges; use only trusted processors.
10. **Maintain version compatibility:** declare `@SupportedSourceVersion` matching your compiler target. Processors compiled on newer JDKs must be tested on the project's actual toolchain.

## 14. Review Questions

**Question 1.** What is the difference between `printMessage(ERROR, "bad")` and `printMessage(ERROR, "bad", element)`?

**Answer:** Both emit errors, but the overload taking `Element` provides a hint to attach the error to the related source declaration.

**Question 2.** To highlight the literal inside `@Label("  ")`, which overload should you call?

**Answer:** `printMessage(kind, msg, element, annotationMirror, annotationValue)` using the value belonging to that exact element's annotation mirror.

**Question 3.** Does `getElementValues()` return members using default values that were omitted in source?

**Answer:** No. To obtain logical values including defaults, use `Elements.getElementValuesWithDefaults(...)`; since defaults lack a literal at the use site, the location hint may be less specific.

**Question 4.** Why does the demo print `success=false` even though `Sample` has no Java syntax errors?

**Answer:** The processor intentionally emitted `Diagnostic.Kind.ERROR` because the label value contained only whitespace; the compiler marks the compilation as failed.

**Question 5.** Does returning `false` from `process(...)` signal a validation error?

**Answer:** No. That boolean states whether the processor claims the annotations; to report validation errors, use `Messager`.

**Question 6.** Is `System.err.println("error")` inside a processor equivalent to `Messager.ERROR`?

**Answer:** No. Plain text printing does not produce a compiler diagnostic with a `Kind` or source location for IDEs or test harnesses.

## 15. Official Documentation

- [Java SE 17 — Messager](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/Messager.html): four overloads and location-hint rules.
- [Java SE 17 — ProcessingEnvironment](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html): how processors obtain `Messager`, `Filer`, `Elements`, and `Types`.
- [Java SE 17 — AbstractProcessor](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): processor implementation.
- [Java SE 17 — RoundEnvironment](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): rounds and accessing element annotations.
- [Java SE 17 — AnnotationMirror](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/element/AnnotationMirror.html): `getElementValues()` and working with the annotation model.
- [Java SE 17 — Diagnostic](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/Diagnostic.html): `Kind`, locations, and messages.
- [JDK 25 — javac tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-processor`, `--processor-path`, `-proc:only`, and modern processing configuration.
