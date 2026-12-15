# Verifying generated code, processing rounds, and processor errors

> Updated 2026-11-29 for the JDK 27 APIs and `javac`. Annotation Processing has been a stable API since Java 6, not preview or incubator. Important change to remember when using modern JDKs: starting in JDK 23, `javac` does not automatically scan the classpath to run every annotation processor without a configuration explicitly requesting processing.

An annotation processor reads annotations and the language model of source code, and can then create source files, class files, or resources. `javac` organizes this work into multiple *processing rounds*. Whenever a processor creates a source file and closes the writer, the compiler can feed that source into the next round. Processing rounds end when no new source files remain; the processor is then called one final time to finish its work.

For a processor to behave reliably, three issues must be controlled: where files are generated and whether their names collide; which round the processor is called in and whether it depends on other processors; and whether error messages point to the right locations and fail the build when needed.

## 1. Lifecycle of an annotation processing run

A compilation with annotation processing starts with the input source files and class files. These can be viewed as the output of a virtual *round 0*. A processor is instantiated once for that run, then invoked in the appropriate rounds.

```text
Input sources/classes (virtual round 0)
              |
              v
       Processing round 1
              |
              +-- Processor reads annotations
              +-- Filer creates source/class/resource
              +-- Close Writer or OutputStream
              |
              v
  New sources/classes are fed into the next round
              |
              v
       Processing round 2
              |
              +-- Processor can read newly generated code
              +-- Can continue generating other sources/classes
              |
              v
       ... repeat until no new sources remain ...
              |
              v
       Final round (processingOver = true)
              |
              +-- Processor completes aggregation tasks
              +-- No subsequent round
              |
              v
       javac compiles original sources and generated sources
```

Key points:

- `Processor.init(...)`, `getSupportedAnnotationTypes()`, `getSupportedOptions()`, and `getSupportedSourceVersion()` are called once during a processor run.
- The same processor object is reused across multiple rounds; the compiler does not create a new processor instance for each round.
- A processor invoked in an earlier round can continue to be invoked in later rounds, even when the set of annotations passed in is empty.
- `RoundEnvironment.getRootElements()` returns the root elements of the current round; typically top-level types, though they can also be packages or modules.
- `RoundEnvironment.processingOver()` indicates whether the current round is the final round.
- `RoundEnvironment.errorRaised()` indicates whether an error was raised in the previous round.

A processor should handle an empty annotation set cleanly. Do not assume `process(...)` is called only when at least one annotation of interest to the processor is present.

## 2. Filer manages generated sources, classes, and resources

`ProcessingEnvironment.getFiler()` returns `Filer`, the standard interface for processors to create files. Do not use `File`, `Files.writeString(...)`, or manually assemble build directory paths to write sources to the filesystem. When `Filer` is used, the compiler knows which files were created by the processor and can feed sources/classes into the appropriate rounds.

`Filer` distinguishes three kinds of outputs:

| Output type | API | Purpose |
| --- | --- | --- |
| Java source | `createSourceFile(...)` | Generate a class, interface, record, or `package-info.java` |
| Class file | `createClassFile(...)` | Generate `.class` bytecode directly |
| Auxiliary resource | `createResource(...)` | Generate metadata, configuration files, registries, or accompanying resources |

Two common output locations managed by the compiler:

- `SOURCE_OUTPUT`: directory for generated sources, typically configured with `javac -s`.
- `CLASS_OUTPUT`: directory for classes/resources, typically configured with `javac -d`.

These two locations may be identical or different depending on the tool and configuration. Do not assume their physical paths are always the same across IDEs, Maven, Gradle, and direct `javac` invocations.

### Creating source files

`createSourceFile(...)` accepts the canonical/fully qualified name of the type to declare. For example, `demo.CustomerGreeting` creates the source for type `demo.CustomerGreeting`. Originating `Element` arguments can be passed so build tools know which compilation unit the file was generated from.

```java
JavaFileObject source = processingEnv.getFiler().createSourceFile(
        "demo.CustomerGreeting",
        customerElement);

try (Writer writer = source.openWriter()) {
    writer.write("package demo;\n\n");
    writer.write("public final class CustomerGreeting {}\n");
}
```

Closing the `Writer` is critical. Source/class files created by `Filer` are fed into processing in the next round only after the `Writer` or `OutputStream` has been closed. If the writer is left open or forgotten, the compiler cannot yet read the complete file for the next round.

### Creating resources

Resources are not Java sources and therefore do not automatically trigger an additional processing round. Use `createResource(...)` to write metadata or configuration files to the appropriate output location:

```java
FileObject resource = processingEnv.getFiler().createResource(
        StandardLocation.CLASS_OUTPUT,
        "",
        "META-INF/greetings/demo/Customer.txt",
        customerElement);

try (Writer writer = new OutputStreamWriter(
        resource.openOutputStream(), StandardCharsets.UTF_8)) {
    writer.write("demo.CustomerGreeting\n");
}
```

`moduleAndPkg` is the module/package used to determine the resource location; an empty string is used when no package needs to be specified. `relativeName` must be a valid relative path and must not contain `.` or `..` segments. In multi-module builds, pay attention to the target module and output location configuration; if the compiler cannot infer an appropriate module, `Filer` may throw `FilerException`.

### Passing originating elements

The `originatingElements` arguments are hints to build tools about the origin of an output. They have compilation-unit granularity, typically classes/interfaces, packages, or modules; not individual methods or fields.

```java
JavaFileObject generated = filer.createSourceFile(
        "demo.CustomerGreeting",
        customerType);
```

In this example, `customerType` indicates that the generated source was caused by the `Customer` type. Build tools that support incremental processing can use this information to determine which outputs need to be regenerated or deleted when inputs change. Tools without incremental processing support may ignore this information; passing originating elements does not automatically make a processor an isolating or aggregating processor under any build tool's specific conventions.

## 3. Example processor generating a source and a resource

The following example illustrates a processor that accepts `@GenerateGreeting` and generates a new class along with a corresponding resource. The example handles only top-level types so output names are predictable and do not collide across nested types with the same simple name.

Input annotation:

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateGreeting {}
```

Processor:

```java
package demo;

import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.TreeSet;

import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.FilerException;
import javax.annotation.processing.Messager;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.NestingKind;
import javax.lang.model.element.PackageElement;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.FileObject;
import javax.tools.JavaFileObject;
import javax.tools.StandardLocation;

@SupportedAnnotationTypes("demo.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_27)
public final class GreetingProcessor extends AbstractProcessor {
    private final Set<String> generatedTypes = new TreeSet<>();

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        Messager messager = processingEnv.getMessager();

        if (roundEnv.processingOver()) {
            messager.printMessage(Diagnostic.Kind.NOTE,
                    "GreetingProcessor completed.");
            return false;
        }

        if (roundEnv.errorRaised()) {
            return false;
        }

        TypeElement marker = processingEnv.getElementUtils()
                .getTypeElement("demo.GenerateGreeting");
        if (marker == null) {
            return false;
        }

        for (Element element : roundEnv.getElementsAnnotatedWith(marker)) {
            if (!(element instanceof TypeElement type)) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "@GenerateGreeting applies only to types.", element);
                continue;
            }

            if (type.getNestingKind() != NestingKind.TOP_LEVEL) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "This example only supports top-level types.", type);
                continue;
            }

            PackageElement packageElement =
                    processingEnv.getElementUtils().getPackageOf(type);
            String packageName = packageElement.isUnnamed()
                    ? ""
                    : packageElement.getQualifiedName().toString();

            String generatedSimpleName = type.getSimpleName() + "Greeting";
            String generatedName = packageName.isEmpty()
                    ? generatedSimpleName
                    : packageName + "." + generatedSimpleName;

            if (!generatedTypes.add(generatedName)) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "Processor attempted to create duplicate output: " + generatedName,
                        type);
                continue;
            }

            try {
                JavaFileObject source = processingEnv.getFiler()
                        .createSourceFile(generatedName, type);

                try (Writer writer = new OutputStreamWriter(
                        source.openOutputStream(), StandardCharsets.UTF_8)) {
                    if (!packageName.isEmpty()) {
                        writer.write("package " + packageName + ";\n\n");
                    }
                    writer.write("public final class " + generatedSimpleName + " {\n");
                    writer.write("    private " + generatedSimpleName + "() {}\n");
                    writer.write("    public static String sourceType() {\n");
                    writer.write("        return \"" + type.getQualifiedName() + "\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }

                String resourceName = "META-INF/greetings/"
                        + generatedName.replace('.', '/') + ".txt";
                FileObject resource = processingEnv.getFiler().createResource(
                        StandardLocation.CLASS_OUTPUT,
                        "",
                        resourceName,
                        type);

                try (Writer writer = new OutputStreamWriter(
                        resource.openOutputStream(), StandardCharsets.UTF_8)) {
                    writer.write(generatedName);
                    writer.write("\n");
                }
            } catch (FilerException e) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "Unable to create duplicate or invalid output: "
                                + e.getMessage(),
                        type);
            } catch (IOException e) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "Unable to write generated code: " + e.getMessage(),
                        type);
            }
        }

        return true;
    }
}
```

The processor keeps a `TreeSet` to track generated type names in the current run. `TreeSet` also preserves a deterministic order if output names need to be aggregated later. `Filer` remains the final safeguard against creating duplicate files; the set in the processor simply helps catch duplicates caused by the processor's own logic early.

In this example:

- `createSourceFile(...)` creates `CustomerGreeting.java` in `SOURCE_OUTPUT`.
- `createResource(...)` creates the corresponding resource under `CLASS_OUTPUT/META-INF/greetings/...`.
- Writers are closed using try-with-resources so the compiler can pick up the source in the next round.
- `originatingElements` passes `type` so build tools can track input/output relationships.
- `FilerException` is caught separately because it represents an output design error; `IOException` handles other file write failures.
- `processingOver()` is used only to finalize/log; it does not attempt to generate additional sources expecting a nonexistent next round.

## 4. Why does FilerException occur?

`FilerException` is a specialized `IOException` indicating that a file creation operation violates the `Filer` contract. Common causes:

| Cause | Example | How to handle |
| --- | --- | --- |
| The same pathname is created multiple times in one run | Two elements both request generating `demo.CustomerGreeting` | Use unique output names; check the set of already-generated names; define which processor owns that type |
| Two processors generate the same type | Processors A and B both create `demo.CustomerGreeting` | Agree on an output namespace/contract or let only one processor own the type |
| Attempting to generate a type matching an initial input | Input source already has `demo.CustomerGreeting`, and the processor creates that name again | Rename the output or use a subclass/decorator design instead of overwriting an existing class |
| Creating both a source and class file for the same type/package | `createSourceFile` and `createClassFile` with the same name | Pick only one output form for that type |
| Invalid type, package, or module name | Non-canonical name or target module cannot be inferred | Use a valid fully qualified name and configure module/output locations explicitly |
| Writing a resource to a duplicate path | Two calls to `createResource` with the same pathname | Create a single aggregated resource or use distinct resource names |

During a single annotation processing run, a given pathname may be created only once. If a file already exists prior to the first `create...` call, its old content may be overwritten to create the new output; subsequent creations of the same pathname in the same run will throw `FilerException`. Therefore, the generated output directory should be managed by the build and cleaned properly. Do not write generated sources directly into `src/main/java` or developer-managed source directories.

Initial input sources/classes are considered to have been created in virtual round 0. A processor must not use `Filer` to recreate a source/class colliding with one of those inputs. If you want to extend an existing class, consider generating a subclass, factory, adapter, or decorator; annotation processing is not a mechanism for arbitrarily overwriting an existing source class.

### Do not bypass Filer to modify files outside the compiler mechanism

Do not construct a `Path` to `build/generated/...` and write files using `Files.writeString`. Doing so bypasses the compiler's input/output registration, provides no originating elements, and can prevent round processing or incremental builds from recognizing the new files. Use `Filer` for every source/class/resource produced by annotation processing.

## 5. Using Messager to report errors at the right location

`ProcessingEnvironment.getMessager()` returns `Messager`. This is the standard API for processors to emit errors, warnings, mandatory warnings, and notes to the compiler/IDE. Do not use `System.out.println` or `System.err.println` as the primary diagnostic channel because tools may surface diagnostics in an IDE, build server, or another UI rather than a console.

Common diagnostic kinds:

| `Diagnostic.Kind` | Meaning |
| --- | --- |
| `ERROR` | Error; marks the compilation as having errors |
| `WARNING` | Warning that may be handled by lint settings |
| `MANDATORY_WARNING` | Mandatory warning that is always reported |
| `NOTE` | Informational message for the user |
| `OTHER` | Other kind of message |

Messages can be attached to an `Element` so the IDE/compiler locates the declaration. If the error lies on a specific annotation value, use the overload taking `AnnotationMirror` and `AnnotationValue`:

```java
processingEnv.getMessager().printMessage(
        Diagnostic.Kind.ERROR,
        "timeout must be greater than 0",
        element,
        annotationMirror,
        timeoutValue);
```

Location hints may be unavailable or approximate depending on the compiler/tool. Even so, attaching diagnostics to an element/annotation is still more useful than a message with no location.

### Validation errors should be diagnostics, not exceptions

If a user writes an invalid annotation, the processor should report a clear error and continue processing the remainder if possible:

```java
if (timeout <= 0) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR,
            "timeout must be greater than 0; current value is " + timeout,
            element);
    continue;
}
```

`Messager` with `ERROR` causes compilation to fail. In the next round, `RoundEnvironment.errorRaised()` indicates that an error occurred in the previous round. The processor can stop generating further sources to avoid producing code based on invalid input.

Only allow an unhandled exception to escape `process(...)` when it is genuinely unrecoverable or cannot be reported meaningfully. Under the `Processor` contract, an uncaught exception may cause the tool to halt other active processors. For ordinary validation errors, use `Messager`.

## 6. Handling processing rounds properly

A safe control pattern for `process(...)` usually checks two states first:

```java
@Override
public boolean process(
        Set<? extends TypeElement> annotations,
        RoundEnvironment roundEnv) {

    if (roundEnv.processingOver()) {
        // Summarize only; do not create sources expecting a subsequent round.
        return false;
    }

    if (roundEnv.errorRaised()) {
        // Previous round raised an error; avoid generating further code from invalid input.
        return false;
    }

    // Process annotations and root elements of the current round.
    return true;
}
```

`processingOver()` and `errorRaised()` are not the same:

- `processingOver() == true`: there is no next round. This is the right place to write a final summary/aggregated resource if needed.
- `errorRaised() == true`: the previous round had an error. The current round may still run, but the processor should consider not generating further output from invalid data.

Do not create new sources in the final round expecting the compiler to process those sources in another round. If you need to generate sources, do so before `processingOver()` becomes `true`.

### Creating a source file is the condition for opening a next round

Source/class files created by `Filer` are examined by the compiler in the next round after the writer/output stream closes. Auxiliary resources are not compilation units and therefore do not automatically trigger a new round.

If a processor creates a source containing annotations of interest to another processor, that processor can receive the source in the next round. If the generated source contains no annotations supported by any processor, it is still compiled by the compiler at the end of the process, but does not necessarily trigger an additional processing round.

## 7. Processor claiming and ordering among multiple processors

`process(...)` returns a `boolean` to inform the tool whether the processor claims the passed set of annotations:

- `true`: the annotations in the set are considered handled by this processor; the tool does not continue asking other processors for those claimed annotations in that round.
- `false`: the annotations remain unclaimed and may be processed by other processors.

If a processor only performs supplementary validation without owning annotation handling, it should usually return `false`. If a processor is actually responsible for handling the annotation and does not want another processor to handle the same annotation, return `true`.

Processors supporting the wildcard `"*"` must be especially careful: if they return `true`, they claim every annotation, even when the annotation set is empty. A universal processor performing only extra validation should return `false` so it does not prevent other processors from running.

### Do not build dependencies on execution order

The tool determines which processors are invoked based on present annotations, the annotation types each processor supports, and claim results. `-processor` specifies the list of processors to run, but that list should not be treated as a dependency graph guaranteeing that processor A always sees processor B's output in the same round.

Safe rules:

- Each processor should process its inputs independently and produce consistent output.
- Do not rely on another processor having already written a resource or source in the same round.
- If processor A generates source for processor B, close the source and let it be processed in the next round.
- If two processors are tightly coupled or require a mandatory order, split into two explicit compilation/stage steps or merge the logic into one processor.
- Do not let two processors own the same output path or fully qualified type name.

The JDK API recommends that processors be independent, consistent, commutative with respect to input order, and not dependent on the presence of output from another processor. These properties help processors work reliably across tools and build systems.

## 8. Declaring the source version supported by a processor

`@SupportedSourceVersion` or `Processor.getSupportedSourceVersion()` declares the latest language version the processor understands. On JDK 27, `SourceVersion.RELEASE_27` can be used if the processor genuinely supports Java 27 language constructs.

```java
@SupportedSourceVersion(SourceVersion.RELEASE_27)
public final class GreetingProcessor extends AbstractProcessor {
    // ...
}
```

If a processor only understands Java 21 syntax, declare `RELEASE_21` rather than mechanically advertising Java 27 support. The compiler may warn when the source version being compiled is newer than the version the processor supports.

`SourceVersion.latestSupported()` returns the latest source version fully supported by the current runtime. It can be used when a processor is designed to track the source version of the executing JDK, but it should not be used to mask that the processor does not yet understand new syntax or language rules.

An important distinction:

- `Processor.getSupportedSourceVersion()` is the language capability the processor claims to support.
- `ProcessingEnvironment.getSourceVersion()` is the source version used by the current compilation; generated sources/classes must conform to this version.
- `javac --release 21` on JDK 27 still runs the processor on the JDK 27 runtime, yet generated sources must be compatible with Java 21 if the processor reads `getSourceVersion()` and emits code matching the compilation environment.

For example, if a project sets `--release 21`, do not generate record patterns or APIs introduced in Java 27 expecting the compiler to accept them. A processor should generate code according to the compilation's source level, not just the JDK running the processor.

## 9. Current javac configuration and explicit processor selection

Starting in JDK 23, `javac` no longer automatically scans the classpath to run every annotation processor when the user has not requested annotation processing. Processing must be configured explicitly. This is a security and build-determinism change, not a preview API.

Key options in JDK 27:

| Option | Purpose |
| --- | --- |
| `-processor A,B` | Specify processor names to run; skip default service discovery |
| `--processor-path` | Classpath path containing processors and their dependencies |
| `--processor-module-path` | Module path used to locate modular processors |
| `-proc:none` | Disable annotation processing |
| `-proc:only` | Run annotation processing only, without compiling sources afterward |
| `-proc:full` | Run annotation processing and then compile original and generated sources |
| `-s <dir>` | Specify directory for generated sources |
| `-d <dir>` | Specify class output directory; resources are usually placed here |
| `-XprintRounds` | Print information about processing rounds |
| `-XprintProcessorInfo` | Print processors and the annotations they are asked to process |
| `-Xlint:processing` | Enable warnings related to annotation processing |

If only `--processor-path` is passed, `javac` locates processors registered via `META-INF/services/javax.annotation.processing.Processor` on that path. This restricts the search scope, not an allowlist of a single processor. When you want to limit execution to exact processors, use `-processor` to name the class names explicitly.

For modular processors, use `--processor-module-path`. Do not mistakenly place processor runtime dependencies onto the application source's `--class-path`; the compiler separates the compilation environment from the runtime environment used to run processors.

### Compile example with explicit processor

Suppose the processor and annotation are packaged in `build\greeting-processor.jar`, application sources reside in `src\app`, running on Windows with JDK 27:

```powershell
javac --release 27 `
  -encoding UTF-8 `
  --class-path build\greeting-processor.jar `
  --processor-path build\greeting-processor.jar `
  -processor demo.GreetingProcessor `
  -proc:full `
  -s build\generated-sources `
  -d build\classes `
  -XprintRounds `
  -XprintProcessorInfo `
  -Xlint:processing `
  src\app\demo\Customer.java
```

This command selects the specific processor, generates sources into `build\generated-sources`, classes/resources into `build\classes`, and prints round and processor logs. In a real project, the processor path must also contain the processor's runtime dependencies. For modular processors, replace `--processor-path` with `--processor-module-path` according to module packaging.

If using service discovery, the processor JAR needs `META-INF/services/javax.annotation.processing.Processor` listing processor names, one class name per line. In that case you can configure `--processor-path` without `-processor`; however, note that every registered and discovered processor on the path can run if matching annotations appear.

## 10. Separating code generation and compilation to inspect outputs

`-proc:only` is useful when you want to see what a processor generates before compiling:

```powershell
javac --release 27 `
  -encoding UTF-8 `
  --class-path build\greeting-processor.jar `
  --processor-path build\greeting-processor.jar `
  -processor demo.GreetingProcessor `
  -proc:only `
  -s build\generated-sources `
  -d build\classes `
  -XprintRounds `
  -XprintProcessorInfo `
  src\app\demo\Customer.java
```

After this step, inspect the generated sources/resources. `-proc:only` does not perform the final compilation step for all original and generated sources. To verify the generated source is valid, run a separate compile step with `-proc:none`, passing both original sources and generated sources as inputs. Or use `-proc:full` from the start so javac compiles both automatically.

Separate compile example after generated sources already exist:

```powershell
javac --release 27 `
  -encoding UTF-8 `
  -proc:none `
  -d build\classes `
  src\app\demo\Customer.java `
  build\generated-sources\demo\CustomerGreeting.java
```

`-proc:none` in this step prevents the processor from running again when the goal is only to verify compilability of the generated source. In projects with many generated sources, the build tool should pass all generated source outputs to compilation input rather than listing a single example file.

## 11. Verifying reproducible outputs

A good processor should produce the same output from the same inputs, processor artifact, options, and source version. The JDK `Processor` contract also recommends consistency: processing the same inputs yields the same outputs.

Procedure for checking reproducibility:

1. **Fix the environment:** record JDK 27 vendor/build, `--release`, encoding, processor JAR, and dependency versions.
2. **Clean outputs:** create two independent build directories, e.g., `build\run-a` and `build\run-b`; do not reuse generated sources from a previous run.
3. **Keep inputs identical:** use the same source tree, data, processor options, and configuration file ordering.
4. **Run generation twice:** each run writes sources/resources to its own output directory.
5. **Compare the file trees:** compare relative paths, file counts, and content checksums; ignore filesystem metadata such as modified time unless it is part of business output.
6. **Compile outputs:** compile generated sources alongside original sources, then run tests to check behavior.
7. **Test incremental builds:** modify/delete inputs, run an incremental build, and compare the result against a clean build to catch stale uncleaned outputs or missing dependencies.
8. **Test error cases:** include fixtures for invalid annotations, duplicate output names, unsupported source versions, and unresolvable modules.

### Common causes of nondeterministic output

- Iterating over a `Set` or `Map` and writing output without sorting.
- Generating filenames or contents based on timestamps, random UUIDs, absolute paths, usernames, or hostnames.
- Using the OS default charset instead of UTF-8.
- Using OS-dependent line separators inside content that tests compare byte-for-byte.
- Depending on the execution order of other processors or service provider discovery order.
- Using global/static data that persists across processor runs.
- Omitting originating elements, making it difficult for incremental build tools to determine dependencies.
- Retaining stale generated output between runs and accidentally compiling files that are no longer generated.

Inside a processor, sort elements by qualified name before emitting aggregated outputs; use `TreeMap`/`TreeSet` when stable ordering is required; specify encoding and newlines explicitly; and do not embed build-machine info in sources/resources unless required by the product.

## 12. Testing diagnostics and processor errors

Do not test only successful builds. Also test how the processor fails:

| Test case | Expected result |
| --- | --- |
| Valid annotation | Source/resource with expected name and deterministic content; compiles cleanly |
| Annotation with invalid value | `Messager` reports `ERROR` attached to the element/value; javac returns a non-zero exit code |
| Two inputs produce the same FQCN | Processor detects collision or reports `FilerException` clearly; does not silently overwrite |
| Processor duplicates a file in the same run | `FilerException` is turned into a contextual diagnostic |
| Processor receives source generated in a later round | Processor sees new root elements in the next round if annotations match |
| Final round | `processingOver()` is true; does not try to generate sources needing a subsequent round |
| Previous round had errors | `errorRaised()` is true in the next round; processor does not emit more code from invalid input |
| Source version newer than processor supports | Compiler warns/processor handles according to declared support policy |
| Annotation processing not enabled | Processor does not run; compiles normally if source does not depend on generated types |
| Clean build and incremental build | Same set of outputs and contents given the current inputs |

For diagnostics, assert the kind (`ERROR`, `WARNING`), core message content, attached file/element, and compiler exit code. Avoid comparing entire raw diagnostic strings verbatim if toolchains may add different prefixes or location formatting.

## 13. Common design mistakes

- **Generating outputs without deterministic names:** same input yet class names vary by iteration order or timestamp.
- **Regenerating the same file in every round:** processor does not distinguish already-processed inputs, causing `FilerException`.
- **Creating sources in the final round:** sources have no subsequent round to be processed by other processors.
- **Writing files directly into the source tree:** compiler does not manage outputs and incremental builds struggle to clean them.
- **Omitting originating elements:** reduces a build tool's ability to determine input/output relationships.
- **Returning `true` improperly:** inadvertently claims annotations so other processors cannot process them.
- **Using wildcard `"*"` and claiming everything:** blocks other validation processors from receiving annotations.
- **Throwing exceptions for ordinary annotation errors:** diagnostics lack source locations and may abort other processors.
- **Declaring a source version too high or too low:** compiler emits unnecessary warnings or the processor claims to support syntax it does not understand.
- **Depending on processor ordering:** builds running under different tools or classpaths may yield different results.
- **Not testing generated sources like normal sources:** the processor succeeds yet generated source has syntax errors, wrong types, or missing dependencies.

## 14. Status and default changes across versions

The Annotation Processing API has been stable since Java 6. The `Processor`, `AbstractProcessor`, `Filer`, `Messager`, `RoundEnvironment`, `ProcessingEnvironment`, and `SourceVersion` interfaces in JDK 27 are not preview or incubator.

Notable operational change:

| Version | `javac` behavior |
| --- | --- |
| JDK 22 and earlier | By default could scan the classpath and run discovered processors unless disabled with `-proc:none` |
| JDK 23 and later | Annotation processing requires explicit configuration or request; otherwise processors do not run by default |
| JDK 27 | Use `-processor`, `--processor-path`, `--processor-module-path`, `-proc:only`, `-proc:full` for explicit control |

The default change starting in JDK 23 prevents builds from accidentally executing processors pulled onto the classpath by unexpected dependencies. A processor is Java code running inside the compiler process, so treat processor JARs as executable build components: pin versions, verify provenance, and enable only processors the project intentionally uses.

Do not confuse `-proc:full` with an allowlist. `-proc:full` requests running annotation processing and compilation; without specifying exact processors, the compiler can use service discovery on the processor path. To strictly restrict processors, use `-processor` with approved class names.

## References

- [Oracle Java SE 27 — Processor](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [Oracle Java SE 27 — Filer](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Filer.html)
- [Oracle Java SE 27 — FilerException](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/FilerException.html)
- [Oracle Java SE 27 — Messager](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Messager.html)
- [Oracle Java SE 27 — RoundEnvironment](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html)
- [Oracle Java SE 27 — ProcessingEnvironment](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html)
- [Oracle Java SE 27 — SourceVersion](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/SourceVersion.html)
- [Oracle JDK 27 — The `javac` Command, Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Oracle JDK 23 Release Notes — Annotation processing in `javac` disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [Inside Java — JDK 23 changes the default annotation processing policy](https://inside.java/2024/06/18/quality-heads-up/)
