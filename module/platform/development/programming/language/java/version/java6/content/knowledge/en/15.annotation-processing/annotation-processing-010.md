# javac: -processor, -processorpath, -proc, and -A in Annotation Processing

## 1. Objective and Context

**Annotation processing (JSR 269)** enables the Java compiler to run **annotation processors** at compile time to inspect source code, emit diagnostics, and generate additional source, class, or resource files. The `javac` options in the title determine **which processors run, where processors are loaded from, whether processing or compilation runs, and what custom settings are passed to processors**.

Four option groups to distinguish:

| Option | Question It Answers | Example |
| --- | --- | --- |
| `-processor` | **Which processor(s) should run?** | `-processor demo.GenProcessor` |
| `-processorpath` or `--processor-path` | **Where are processor implementations and dependencies loaded from?** | `-processorpath build/proc` |
| `-proc:none` / `-proc:only` / `-proc:full` | **Should annotation processing and/or compilation run?** | `-proc:only` |
| `-Akey[=value]` | **What custom options are passed to processors?** | `-Ademo.prefix=Hola` |

Learning outcomes: after this lesson, you will be able to configure annotation processing explicitly on **JDK 23+**, build and wire a JSR 269 processor using current APIs, verify the effect of each `-proc` mode, read `-A` values via `ProcessingEnvironment.getOptions()`, and debug cases where a processor fails to run or misbehaves.

This lesson uses **JDK 17+** for Java code (built with `--release 17`) and was verified in practice with `javac 24`. It uses standard APIs in `javax.annotation.processing`, `javax.lang.model`, and `javax.tools`; despite the `javax` prefix, these **remain current Java SE APIs**, not migrated to `jakarta.annotation.processing`.

### Important Change Starting in JDK 23

**Starting in JDK 23, `javac` does not automatically run an annotation processor merely because it happens to sit on the classpath without explicit processor configuration.** You must explicitly request or configure annotation processing—for instance, using `-processor`, `--processor-path`, `--processor-module-path`, `-proc:only`, or `-proc:full`.

Consequently, a build that happened to execute processors implicitly on older JDKs may stop generating code when moved to JDK 23+. This is an intentional safety behavior, not a bug in `@interface`.

> Currently valid note: `-processorpath` remains a supported alias in `javac` documentation; `--processor-path` is the longer, more explicit form. `-proc:full` is present in modern JDKs and was backported to corresponding maintenance updates of some older JDK lines. The main example does not rely on features newer than Java 17 because it specifies `-processor` explicitly.

## 2. How Is a Processor Launched?

```text
                      javac [options] input.java
                                  |
                  +---------------+----------------+
                  |                                |
            App classpath                    Processor path
           (-cp / --class-path)     (-processorpath / --processor-path)
                  |                                |
         annotation API, dependencies     Processor + build-time deps
                  |                                |
                  +---------------+----------------+
                                  |
                  Select processor / enable processing
                     -processor or discovery
                     -proc:{none,only,full}
                                  |
                                  v
                        Processor.init(...)
                                  |
                       ProcessingEnvironment
                      .getOptions()  <-- -Akey=value
                                  |
                                  v
                      Processor.process(...)
                         /              \
                Messager ERROR         Filer generates Java source
                         \              /
                          compilation task
                                  |
                         -s generated-src
                         -d compiled-classes
```

**Four independent roles:**

1. `-cp` / `--class-path` makes the annotation API or imported libraries visible to **application code being compiled**.
2. `-processorpath` / `--processor-path` lets **`javac`** locate and load **processor implementations** and their dependencies. It is a build-time execution path.
3. `-processor` names exact processor classes, bypassing default service discovery.
4. `-A` feeds configuration entries into `processingEnv.getOptions()` for the processor to read and act upon.

In practice, you normally need **both the classpath and the processor path**. If the application imports `demo.Gen` while `demo.Gen` is only on the processor path, application code will still fail with "package does not exist". Conversely, if a processor only sits on the application classpath without enabling processing under current policy, it will not necessarily run.

## 3. `-processor`: Selecting Which Processor Runs

Syntax:

```text
-processor class1[,class2,class3...]
```

Example:

```bash
-processor demo.GenProcessor
```

`demo.GenProcessor` is the **fully qualified Java class name** implementing `javax.annotation.processing.Processor` (typically extending `AbstractProcessor`). To run multiple processors, pass a comma-separated list such as `-processor com.acme.Checker,com.acme.Generator` without arbitrary spaces inside the list.

When `-processor` is specified:

- `javac` uses the **specified list of names** rather than relying on scanning `META-INF/services` to discover processors.
- Each processor must still be a compiled class that the compiler can **load** along with its dependencies from an appropriate path.
- Each processor declares which annotations it handles via `@SupportedAnnotationTypes` or `getSupportedAnnotationTypes()`.
- `-processor` does not compile an implementation from uncompiled source on the fly; **build the processor first** before using it to compile an application project.
- If the processor name is misspelled, missing from the search path, or fails to load, the compiler emits an error rather than silently ignoring it.

`-processor` is especially suitable when you need **reproducible builds and strict control over which processors are allowed to run**. Automatic discovery requires service provider registration or a JPMS provider declaration, plus enabled annotation processing.

### When Multiple Processors Are Needed

`-processor p.A,p.B` tells the compiler which processors to run; however, never treat the **invocation order of `process(...)`** as a business contract. Annotation processing spans multiple rounds, and processors can claim annotation types. When multiple processors inspect an annotation, understand `process(...)`'s `true`/`false` claiming return value and generated-file ownership.

## 4. `-processorpath` and `--processor-path`: Locating Implementations

Equivalent syntax per current `javac` documentation:

```text
-processorpath path
--processor-path path
```

Example:

```bash
-processorpath build/proc
```

Here `path` is a list of directories/JARs containing **processor classes** and libraries they require. The separator for multiple entries depends on the platform:

| Platform | Path Separator | Example |
| --- | --- | --- |
| Linux/macOS | `:` | `--processor-path "build/proc:libs/helper.jar"` |
| Windows | `;` | `--processor-path "build/proc;libs/helper.jar"` |

On Windows PowerShell, quote the string if it contains spaces or semicolons so the shell does not misinterpret it. Ensure paths are accurate and that files/JARs and processor dependencies actually exist.

**When no processor path is set**, `javac` documentation states the **user classpath** is searched for processors. However, that only defines **where to look**—it does not enable processing automatically under JDK 23+'s default policy.

**When a dedicated processor path is set**, do not assume libraries appearing only on `-cp` are visible to the processor; place dependencies loaded by the processor onto the processor path as well. This keeps compile-time plugins from accidentally coupling to application libraries.

### Difference from `-cp`

```bash
-cp build/proc
-processorpath build/proc
```

Both flags share the same directory string in this learning example, yet serve **different responsibilities**: `-cp` exposes `demo.Gen` to application sources; `-processorpath` exposes `demo.GenProcessor` to `javac`. In larger projects, they are separate artifacts: `annotations-api.jar` on the application compile classpath and `annotation-processor.jar` plus its dependencies on the processor path.

### Processors as Java Modules (JPMS)

If a processor is packaged as a **named module**, use `--processor-module-path` and declare the service provider using `provides javax.annotation.processing.Processor with ...` in the processor module's `module-info.java`. Do not confuse the processor module path with the application's `--module-path`.

## 5. `-proc:none`, `-proc:only`, `-proc:full`: Processing Modes

Syntax:

```text
-proc:none
-proc:only
-proc:full
```

| Mode | Do annotation processors run? | Does the compiler run normal class compilation afterward? | Use Case |
| --- | --- | --- | --- |
| `-proc:none` | **No** | **Yes** | Compile code without processors; investigate processing issues or reduce execution surface. |
| `-proc:only` | **Yes**, if selected/found | **No** | Run validators or inspect generated sources without normal class compilation. |
| `-proc:full` | **Yes**, if selected/found | **Yes** | Run annotation processing and fully compile original and generated sources. |

**Important:** `-proc:only` does not mean **no processor can emit a `.class` file**. A processor can still emit class files directly via `Filer.createClassFile(...)`. It means the compiler skips the **normal class compilation step after annotation processing**. In Section 7's example, the processor emits only Java source, so `-proc:only` produces no compiled `GreeterGenerated.class`.

`-proc:none` does not strip annotations from source code. `@Gen` is still parsed as a normal annotation type; only **processor execution is skipped**, so `GreeterGenerated` is not created. If `Main` references `GreeterGenerated`, a `-proc:none` build fails with "cannot find symbol" unless that class already exists on the compile classpath or in input sources.

### When `-proc` Is Omitted

On current JDK 23+ releases, if you have **explicitly configured processing** via `-processor` or `--processor-path`, `javac` performs processing and full compilation even without `-proc:full`. Without any processing configuration, processing does not run automatically merely because a processor sits on the classpath.

Note that `-Akey=value` only passes options to processors; **do not treat `-A` alone as a reliable switch to enable processing**. When a build requires a processor, always specify `-processor` or processor path/discovery and explicit policy.

### `-proc:full` and Compatibility

`-proc:full` was introduced in modern JDK branches and backported to maintenance updates such as OpenJDK/Oracle JDK **17.0.11**. On very old JDK 17 builds lacking this option, upgrade the JDK or specify `-processor` explicitly as in the main demo. There is no need to fall back to legacy implicit discovery workflows.

## 6. `-Akey[=value]`: Passing Custom Options to Processors

Syntax:

```text
-Akey
-Akey=value
```

Example:

```bash
-Ademo.prefix=Hola
```

`javac` **does not interpret the domain meaning** of `demo.prefix`; it passes the option into `ProcessingEnvironment.getOptions()`:

```java
Map<String, String> opts = processingEnv.getOptions();
String prefix = opts.get("demo.prefix"); // e.g., "Hola"
```

This snippet belongs inside a processor, not a standalone program. With `-Ademo.prefix=Hola`, the map contains `"demo.prefix" -> "Hola"`. With `-Ademo.prefix` **without `=value`**, the API states the mapped value is **`null`**. If the key was omitted, `opts.containsKey("demo.prefix")` returns `false`; distinguish "key omitted" from "key present with `null` value".

`key` must follow the valid format: **one or more dot-separated Java identifiers**. Best practice is to use namespaced keys like `demo.prefix` or `org.example.generateMode` to avoid collisions. Do not insert spaces between `-A`, the key, and `=value`.

### Declaring Supported Options

Extend `AbstractProcessor` and annotate:

```java
@SupportedOptions("demo.prefix")
public final class GenProcessor extends AbstractProcessor {
    // ...
}
```

Or override `getSupportedOptions()` when a dynamic list is needed. `javac` may warn about `-A` options not claimed by any processor; treat that warning as a signal to check for typos or misconfiguration.

`@SupportedOptions` **does not validate option values automatically**. The processor must validate whether `prefix` is safe for code generation. Section 7's example allows only ASCII letters so it can embed a valid Java string literal without a complex character escaper; if digits or quotes are passed, the processor emits `Diagnostic.Kind.ERROR`.

### Windows PowerShell 5.1: Remember to Quote `-A`

In PowerShell commands, write:

```powershell
javac ... '-Ademo.prefix=Hola' ...
```

The single quotes are stripped by the shell before passing the intact argument to `javac`. Writing `-Ademo.prefix=Hola` unquoted in certain PowerShell 5.1 contexts can cause the shell to split the argument into an invalid flag. In Bash/Zsh, `-Ademo.prefix=Hola` works directly when the value contains no special shell characters.

For values containing spaces or characters needing escaping, quote according to **your shell**. For example, for value `Hello World`:

```bash
javac '-Ademo.prefix=Hello World' ...
```

This illustrates **option-passing syntax**, not a valid input for Section 7's example processor (which deliberately permits only spaceless ASCII letters). Also never pass secrets via `-A`, since command lines and build logs expose them.

## 7. Standalone Demo: Exercising `-processor`, `-processorpath`, `-proc`, and `-A`

The demo creates annotation `@Gen`, processor `GenProcessor`, and application `Greeter`. The processor reads `-Ademo.prefix=Hola` and generates `demo.GreeterGenerated`, returning `"Hola Greeter"`. It rejects `-Ademo.prefix=123` with a compiler error.

### 7.1. File Layout

```text
processor-options-demo/
├── src/
│   └── demo/
│       ├── Gen.java
│       └── GenProcessor.java
├── app/
│   └── demo/
│       ├── Greeter.java
│       └── Main.java
└── build/                   # Created while running the tests
    ├── proc/                # annotation API and processor classes
    ├── full/                # compiled application classes
    ├── gen/                 # sources generated by processor
    ├── only/                # class output for -proc:only
    ├── onlygen/             # sources generated by -proc:only
    └── none/                # compiled classes for -proc:none
```

### 7.2. `src/demo/Gen.java`

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface Gen {}
```

`RetentionPolicy.SOURCE` is sufficient for the compiler to see the annotation; the processor does not need the annotation retained in compiled bytecode. `Gen` is metadata API; it does not generate `GreeterGenerated` on its own.

### 7.3. `src/demo/GenProcessor.java`

```java
package demo;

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
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.Gen")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
@SupportedOptions("demo.prefix")
public final class GenProcessor extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment round) {

        if (round.processingOver()) {
            return true;
        }

        String prefix = processingEnv.getOptions()
                .getOrDefault("demo.prefix", "Hi");

        for (Element element :
                round.getElementsAnnotatedWith(Gen.class)) {

            // Demo constraint so generated source always has a valid Java literal.
            if (!prefix.matches("[A-Za-z]+")) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "demo.prefix must contain only ASCII letters",
                        element);
                continue;
            }

            String binaryName = "demo."
                    + element.getSimpleName() + "Generated";

            try {
                JavaFileObject output = processingEnv.getFiler()
                        .createSourceFile(binaryName, element);

                try (Writer writer = output.openWriter()) {
                    writer.write(
                            "package demo; public final class "
                                    + element.getSimpleName()
                                    + "Generated { public static String "
                                    + "message() { return \""
                                    + prefix + " "
                                    + element.getSimpleName()
                                    + "\"; } }");
                }
            } catch (IOException e) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        e.getMessage(), element);
            }
        }
        return true;
    }
}
```

**Design choices:**

- `@SupportedAnnotationTypes("demo.Gen")` declares the handled annotation.
- `@SupportedSourceVersion(SourceVersion.RELEASE_17)` matches `--release 17` in the commands.
- `@SupportedOptions("demo.prefix")` publishes support for `-Ademo.prefix=...`.
- `processingEnv.getOptions()` reads compiler-passed options rather than reading environment variables or command lines inside the processor.
- `@SupportedOptions` does not replace value validation. `matches("[A-Za-z]+")` rejects `123`, empty strings, quotes, or whitespace so string concatenation produces **valid Java code** in the demo.
- `Filer.createSourceFile` creates the new source file, passing `element` as the originating element.
- `try-with-resources` closes the writer so the compiler processes the generated file in subsequent rounds.
- Returning `true` claims the annotation types; it does not mean compilation succeeded if an `ERROR` diagnostic was emitted.

**Example limitations:** assumes annotated classes live in package `demo`, simple class names do not collide with other generated classes, and prefixes are ASCII Latin letters. Real code generators should resolve packages via `Elements.getPackageOf`, enforce collision-free binary naming, and use a full Java string literal encoder for arbitrary inputs. This example focuses on **`javac` option policy**, not building a general code-generation framework.

### 7.4. `app/demo/Greeter.java`

```java
package demo;

@Gen
public final class Greeter {}
```

### 7.5. `app/demo/Main.java`

```java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println(GreeterGenerated.message());
    }
}
```

Initially there is **no** `GreeterGenerated.java` in the application tree. It appears only when the processor actually executes.

### 7.6. Command to Build the Processor First

**Linux/macOS:**

```bash
mkdir -p build/proc build/full build/gen build/only build/onlygen build/none
javac --release 17 -d build/proc \
  src/demo/Gen.java src/demo/GenProcessor.java
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force build/proc,build/full,build/gen,build/only,build/onlygen,build/none | Out-Null
javac --release 17 -d build/proc src/demo/Gen.java src/demo/GenProcessor.java
```

The processor must **be compiled first** because `javac` needs to load `demo.GenProcessor` to process annotations in the next step. Here `build/proc` holds both `Gen.class` and `GenProcessor.class`; larger projects should separate the annotation API JAR from the processor JAR for clean dependencies.

### 7.7. Test 1 — `-processor` + `-processorpath` + `-A`

**Linux/macOS:**

```bash
javac --release 17 \
  -cp build/proc \
  -processorpath build/proc \
  -processor demo.GenProcessor \
  -Ademo.prefix=Hola \
  -s build/gen -d build/full \
  app/demo/Greeter.java app/demo/Main.java

java -cp build/full demo.Main
```

**Windows PowerShell:**

```powershell
javac --release 17 -cp build/proc -processorpath build/proc -processor demo.GenProcessor '-Ademo.prefix=Hola' -s build/gen -d build/full app/demo/Greeter.java app/demo/Main.java
java -cp build/full demo.Main
```

**Exact application stdout:**

```text
Hola Greeter
```

After a successful run, two representative files exist:

```text
build/gen/demo/GreeterGenerated.java
build/full/demo/GreeterGenerated.class
```

`-A` sets the prefix, `-processor` selects the implementation, `-processorpath` tells the compiler where to find the implementation, `-s` sets generated source output, and `-d` sets compiled class output. `-proc:full` is unnecessary in this test because `-processor` already requests processing explicitly.

### 7.8. Test 2 — `-proc:only`: Generate Source Without Normal Class Compilation

**Linux/macOS:**

```bash
javac --release 17 \
  -cp build/proc \
  --processor-path build/proc \
  -processor demo.GenProcessor \
  -proc:only \
  -Ademo.prefix=Only \
  -s build/onlygen -d build/only \
  app/demo/Greeter.java
```

**Windows PowerShell:**

```powershell
javac --release 17 -cp build/proc --processor-path build/proc -processor demo.GenProcessor -proc:only '-Ademo.prefix=Only' -s build/onlygen -d build/only app/demo/Greeter.java
```

**Observed in this fixture:**

| Path | Result |
| --- | --- |
| `build/onlygen/demo/GreeterGenerated.java` | **Present**: processor still generates source. |
| `build/only/demo/GreeterGenerated.class` | **Absent**: `javac` skips the normal class compilation step after processing. |

This confirms the distinction between **a processor creating a source file** and **the compiler translating sources into classes**. `--processor-path` is an equivalent alias of `-processorpath`, not a different mechanism.

When you only want to run annotation checks or emit generated sources without producing final classes, `-proc:only` is the appropriate mode. Do not use it and expect `java -cp build/only demo.Main` to work when classes were never compiled.

### 7.9. Test 3 — `-proc:none`: Compile Original Sources Without Generating Helper Classes

**Linux/macOS:**

```bash
javac --release 17 -cp build/proc -proc:none \
  -d build/none app/demo/Greeter.java
```

**Windows PowerShell:**

```powershell
javac --release 17 -cp build/proc -proc:none -d build/none app/demo/Greeter.java
```

**Observation:**

| Path | Result |
| --- | --- |
| `build/none/demo/Greeter.class` | **Present**: original source is compiled. |
| `build/none/demo/GreeterGenerated.class` | **Absent**: processor does not run. |

Only `Greeter.java` is compiled here. Including `Main.java` in this `-proc:none` command would reference the ungenerated `GreeterGenerated`, causing compilation to fail due to a missing symbol. That is the normal consequence of disabling the processor, **not `-proc:none` breaking the annotation type**.

### 7.10. Test 4 — Invalid `-A`: Processor Emits ERROR and Build Fails

**Linux/macOS:**

```bash
mkdir -p build/bad
javac --release 17 -cp build/proc \
  -processorpath build/proc \
  -processor demo.GenProcessor \
  -Ademo.prefix=123 \
  -d build/bad app/demo/Greeter.java
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force build/bad | Out-Null
javac --release 17 -cp build/proc -processorpath build/proc -processor demo.GenProcessor '-Ademo.prefix=123' -d build/bad app/demo/Greeter.java
$LASTEXITCODE
```

**Expected outcome:** `javac` exits non-zero, emitting a diagnostic containing:

```text
error: demo.prefix must contain only ASCII letters
```

The fixture on OpenJDK 24 reported `1 error` and exit code `1`. Printed paths and lines in stderr vary by project location and compiler version; good tests assert the error and build failure rather than matching full path strings verbatim.

**Correct deduction:** the compiler **did invoke** the processor and **did pass** `-A` successfully; the failure came from the processor's domain rule, not from `javac` inherently thinking `123` is invalid.

## 8. `-proc:full` and Discovery via `META-INF/services`

The commands above select the processor via `-processor` and therefore need no service registration. To allow a processor library to be **discovered via `ServiceLoader`**, package the resource:

```text
META-INF/services/javax.annotation.processing.Processor
```

Contents:

```text
demo.GenProcessor
```

Place this resource in the JAR or directory on the **processor path** alongside the implementation bytecode. Then you can invoke it like this (illustrative snippet assuming registration is present and the processor/dependencies are visible):

```bash
javac --release 17 -cp build/proc \
  --processor-path build/proc \
  -proc:full \
  -Ademo.prefix=Hola \
  -s build/gen -d build/full \
  app/demo/Greeter.java app/demo/Main.java
```

`-proc:full` requests processing and compilation. `--processor-path` specifies where to search, while `META-INF/services` supplies class names for discovery. Without a registration resource and without `-processor`, having the processor class in a directory is **not enough** for `javac` to know it is a processor to run.

For JPMS processor modules, services can be declared in `module-info.java` and searched via `--processor-module-path`. Do not mix them up with application classpath/module paths.

**Note on enabling processors:** putting a JAR on the application classpath alone is **insufficient** under JDK 23+ policy without an explicit processing configuration/enabling option. Specifying `--processor-path`, `-processor`, `-proc:full`, or `-proc:only` communicates explicit processing intent to `javac`.

## 9. Connecting via the JavaCompiler API Instead of External Commands

In a Java application invoking `javax.tools.JavaCompiler` directly, compiler options can be passed to `JavaCompiler.getTask(...)`:

```java
List<String> options = List.of(
        "--release", "17",
        "--processor-path", "build/proc",
        "-processor", "demo.GenProcessor",
        "-Ademo.prefix=Hola",
        "-s", "build/gen",
        "-d", "build/full"
);

JavaCompiler.CompilationTask task = compiler.getTask(
        null, manager, diagnostics, options,
        null, compilationUnits);

boolean ok = Boolean.TRUE.equals(task.call());
```

This is an **illustrative snippet**, not standalone; `compiler`, `manager`, `diagnostics`, and `compilationUnits` must be initialized via the Compiler API. Some programs configure processors directly via `task.setProcessors(...)` instead of `-processor`, though you should not mix both mechanisms arbitrarily on one task without understanding ownership.

In Java code, pass `"-Ademo.prefix=Hola"` as a single `String` element; PowerShell-style quoting is not needed. Never join all flags into a space-delimited `String` and pass it as **one** `List` element: the Compiler API expects a **list of option tokens**.

If using `StandardJavaFileManager` to configure classpaths and output locations, avoid setting conflicting options for the same location. Treat processor selection and paths as traceable build configuration.

## 10. Operational Distinctions to Remember

### 10.1. `-processor` vs. `-processorpath`

- `-processor demo.GenProcessor`: **name of the implementation** to execute.
- `-processorpath build/proc`: **where `javac` looks for the implementation**.
- `-cp build/proc`: **where application code sees the annotation API**.

Specifying a class name without matching bytecode on an appropriate path fails. Conversely, having bytecode on the path without proper selection or discovery will not generate source either.

### 10.2. `-A` vs. `-D`, `-J`, and Environment Variables

`-Akey=value` is dedicated to **annotation processors** via `ProcessingEnvironment.getOptions()`.

`-J-Dprop=value` configures the JVM running `javac`, has different semantics, and **does not turn into `-A`**. Environment variables are likewise not placed into `getOptions()` by JSR 269 by default.

If a processor needs options for package, prefix, output strategy, or validation mode, define public `-A` keys and document them. Avoid reading JVM system properties or environment variables for critical settings when reproducible builds are the goal.

### 10.3. Undeclared Supported Options

If `-Ademo.praefix=Hola` is passed when the processor only declares `@SupportedOptions("demo.prefix")`, `javac` may warn about an option unclaimed by any processor. That is a **diagnostic clue**, not a Java syntax error.

Processors should validate required values and give helpful error messages. When `-Werror` is active, warnings can also fail the build; establish an intentional warning policy.

### 10.4. `-Akey`, `-Akey=`, and Absent Keys

`processingEnv.getOptions()` returns a map:

- Key **omitted**: `containsKey(key) == false`.
- `-Akey` **without a value**: per `ProcessingEnvironment`, the map holds the key mapped to **`null`**.
- `-Akey=value`: the map holds the key with the corresponding value.

Do not call `getOrDefault(key, default)` assuming it returns `default` when the key is **present with a `null` value**. To support valueless flags, use `containsKey`; if a non-empty value is required, check `value == null || value.isBlank()` and emit a diagnostic.

The demo processor uses `getOrDefault("demo.prefix", "Hi")` because it wants a default when the key **is absent**, while a `null` value is rejected by validation; this is intentional.

### 10.5. Generated Source Not Compiled to Class

Possible causes: `-proc:only`; the processor did not run; the processor emitted invalid source; or compilation failed after processing. To diagnose:

1. Check `-processor` or `META-INF/services` and the processor path.
2. Check whether `-proc:none` or `-proc:only` is active.
3. Check `-s` and `-d`; they are **two separate output directories**.
4. Inspect `javac` diagnostics and exit code.
5. Enable `-XprintProcessorInfo` and `-XprintRounds` to inspect processors and rounds in your `javac`.

Never treat "a `.java` file was created" as proof that **the whole compilation succeeded**; outputs can be written before another error fails compilation.

### 10.6. Processors Are Code Running During the Build

A processor is a Java class loaded and executed by `javac`, not harmless annotation metadata. It can access resources according to the build process's privileges. In CI, pin dependency versions, control the processor path, avoid untrusted processors, and apply appropriate isolation. `-proc:none` disables processors, though if the build needs generated classes you must supply an alternative build step or enable trusted processors properly.

## 11. Configuration Reference Table by Goal

| Goal | Primary Configuration | Notes |
| --- | --- | --- |
| Run one specific processor | `-processor p.MyProcessor` and matching path | No service registration needed. |
| Let `javac` find processors in a JAR | `--processor-path processor.jar` and service registration | On JDK 23+, still requires explicit processing configuration/activation. |
| Use a modular processor | `--processor-module-path modules` | JPMS provider registration differs from classpath SPI. |
| Validate or generate source only | `-proc:only` with processor selection/discovery | Skips normal class compilation step. |
| Compile without running processors | `-proc:none` | Sources depending on generated classes will need prebuilt artifacts. |
| Run full processing and compilation | `-proc:full` or explicit processor configuration per current `javac` | Differs from implicit discovery prior to JDK 23. |
| Pass parameters to a processor | `-Akey=value`, `@SupportedOptions`, and `getOptions()` | Processor must validate values itself. |
| Change generated Java output directory | `-s directory` | Separate from `-d` for class files. |
| Target Java 17 | `--release 17` | Verify the processor supports the corresponding source version. |

## 12. QA Checklist When Adding an Annotation Processor to a Project

1. **Processor artifact:** implementation is compiled, loadable, has its dependencies, and uses the `javax.annotation.processing` namespace.
2. **Annotation API:** application sources can import annotations on their classpath/module path.
3. **Registration:** if using `-processor`, exact class name; if using discovery, valid service file or JPMS provider.
4. **Activation:** on JDK 23+, processor path, `-processor`, or `-proc:full`/`only` is explicitly configured; do not rely solely on implicit classpath scanning.
5. **Mode:** not accidentally passing `-proc:none` or `-proc:only` when compiled generated classes are needed.
6. **Custom options:** all `-A` keys are valid, declared as supported by the processor, validated, with clear default/required behavior.
7. **Filesystem:** `-s` and `-d` point to writable build locations with cleanup for stale generated files.
8. **Target:** `--release` matches the API/syntax emitted by the processor; supported source version aligns.
9. **Diagnostics:** assert `ERROR`/`WARNING` and exit codes rather than only eyeballing logs; negative cases must fail as designed.
10. **Repeatability:** build in a clean workspace, pin dependencies, and inspect generated files and actual outputs.

## 13. Self-Check Questions

**1. With `-processorpath build/proc`, if the processor lacks service registration and `-processor` is omitted, does `javac` know which class to run?**  
No, not by default. The path only specifies where to search; discovery requires proper provider registration. You can pass `-processor demo.GenProcessor` to bypass discovery.

**2. Does `-proc:none` strip annotations from source code?**  
No. It only disables annotation processing; the compiler still compiles valid sources containing annotation types.

**3. Does `-proc:only` always produce `.class` files?**  
There is no normal class compilation step after processing; a processor can create class files itself via `Filer`, but in an example that only generates sources, `GreeterGenerated.class` is not created.

**4. Must `-proc:full` be passed alongside `-processor` to enable a processor on JDK 23+?**  
Not required: `-processor` already counts as explicit processing configuration; `-proc:full` explicitly names processing + compilation mode.

**5. Is `-Ademo.prefix=Hola` interpreted by `javac` as a Java source option or by the processor?**  
`javac` passes the key/value into `ProcessingEnvironment.getOptions()`; the processor decides whether `Hola` is valid.

**6. Why should you use `@SupportedOptions("demo.prefix")`?**  
To declare the option supported by the processor; helps tools diagnose unrecognized options.

**7. On Windows, how are multiple processor JARs in `-processorpath` separated?**  
By `;`, so quote the full path string in PowerShell. Linux/macOS use `:`.

**8. If `-Aflag` has no equals sign, what does `getOptions().get("flag")` return?**  
`null` per `ProcessingEnvironment`; to distinguish a missing key, use `containsKey`.

**9. Does using `build/proc` for both `-cp` and `-processorpath` in the demo mean the two flags are equivalent?**  
No. `-cp` exposes annotation types to application sources; the processor path lets `javac` load the processor implementation.

**10. If a processor emits `ERROR` yet `process(...)` returns `true`, does the build still succeed?**  
No. Returning `true` only claims annotation types; `Messager.ERROR` fails compilation.

## Maintained Official Documentation

- [Oracle Java SE 26 — `javac` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): current syntax for `-processor`, `--processor-path`/`-processorpath`, `-proc`, `-A`, `-s`, `-d`, and `--release`.
- [Oracle Java SE 26 — `ProcessingEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html): `getOptions()`, `null`-value behavior, `Filer`, `Messager`.
- [Oracle Java SE 26 — `Processor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Processor.html) and [`AbstractProcessor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): declaring options and processing contract.
- [Oracle Java SE 26 — `SupportedOptions`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/SupportedOptions.html): metadata for processor-specific option names.
- [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): default annotation processing policy change starting in JDK 23.
- [Inside Java/OpenJDK — JDK 23 annotation processing policy](https://inside.java/2024/06/18/quality-heads-up/): meaning of `-proc:full` and compatibility backports in maintenance JDK releases.

**Conclusion:** `-processor` chooses **what runs**, `-processorpath`/`--processor-path` specifies **where to find it**, `-proc` controls **whether processing and subsequent compilation occur**, and `-A` supplies **data to the processor**. Understanding these four roles alongside JDK 23's explicit-processing policy makes compile-time code generation and validation systems more reliable, debuggable, and secure.
