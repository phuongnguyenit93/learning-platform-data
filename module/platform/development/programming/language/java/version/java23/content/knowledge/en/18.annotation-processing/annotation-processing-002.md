# Distinguishing runtime annotations from annotation processors

Java annotations can serve two very different points in time. A runtime annotation is retained so the application can read it via Reflection while running. An annotation processor is a program invoked by the compiler at compile time to inspect declarations, report errors, or generate additional sources/resources. Both mechanisms can use the same annotation, but they are not the same feature and do not replace each other.

To choose the right mechanism, separate two questions:

1. **How long is the annotation retained?** `RetentionPolicy` determines whether an annotation exists only in source, is recorded in the class file, or is retained for Reflection to read at runtime.
2. **Who processes the annotation and when?** Reflection is called by the application at runtime; an annotation processor is called by `javac` during compile-time processing rounds.

The APIs in this article are standard JDK 27 APIs. `java.lang.annotation` and Reflection belong to Java SE; `javax.annotation.processing` and `javax.lang.model` belong to the `java.compiler` module. Annotation processing is not preview and does not require `--enable-preview`.

## 1. Retention policy: SOURCE, CLASS, and RUNTIME

`@Retention` is a meta-annotation used to choose the annotation storage policy. Java has three `RetentionPolicy` values:

| Policy | After compilation | Runtime Reflection | Usable at compile time |
| --- | --- | --- | --- |
| `SOURCE` | The compiler discards the annotation from the binary class file | Cannot be read via Reflection | A processor can read the annotation on sources being compiled |
| `CLASS` | The annotation is recorded in the class file | The JVM is not required to retain it for Reflection; normal Reflection APIs do not return this annotation | A processor can read the annotation in source or input class files that store the annotation |
| `RUNTIME` | The annotation is recorded in the class file and retained for runtime | Can be read via Reflection | A processor can also process it at compile time |

If `@Retention` is omitted, the default policy is **`CLASS`**. This is an easy point to confuse: an annotation without `@Retention(RUNTIME)` does not mean the compiler strips it from the class file.

Example of three annotations:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
@interface SourceTag {}

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
@interface ClassTag {}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface RuntimeTag {}

@SourceTag
@ClassTag
@RuntimeTag
class SampleService {}
```

After compilation:

- `SourceTag` is not recorded in the binary class file.
- `ClassTag` is recorded in the class file but is not exposed by Java Reflection at runtime.
- `RuntimeTag` is recorded in the class file and can be read via Reflection.

You can inspect the metadata section with the command:

```bash
javap -v SampleService.class
```

Typically `javap -v` displays `RUNTIME` annotations under `RuntimeVisibleAnnotations` and `CLASS` annotations under `RuntimeInvisibleAnnotations`. The name `RuntimeInvisibleAnnotations` is the attribute name in the class file; it does not mean the annotation was deleted from the file. `SOURCE` annotations do not appear in those attributes.

## 2. Reading runtime annotations via Reflection

Reflection works with metadata that the JVM retains at runtime. To access annotations with APIs such as `getAnnotation`, `getDeclaredAnnotation`, or `getAnnotationsByType`, the annotation must have `RetentionPolicy.RUNTIME`.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface RuntimeLabel {
    String value();
}

@RuntimeLabel("payment-service")
class PaymentService {
    @RuntimeLabel("charge")
    public void charge() {
        System.out.println("Charging payment");
    }
}

public class ReadRuntimeAnnotation {
    public static void main(String[] args) throws ReflectiveOperationException {
        Class<PaymentService> type = PaymentService.class;

        RuntimeLabel typeLabel = type.getDeclaredAnnotation(RuntimeLabel.class);
        System.out.println(typeLabel.value());

        Method charge = type.getDeclaredMethod("charge");
        RuntimeLabel methodLabel = charge.getAnnotation(RuntimeLabel.class);
        System.out.println(methodLabel.value());
    }
}
```

Output:

```text
payment-service
charge
```

Some commonly used Reflection methods:

| API | Meaning |
| --- | --- |
| `getAnnotation(A.class)` | Gets the annotation of type `A` if present according to the element's rules; for class annotations, `@Inherited` may apply |
| `getDeclaredAnnotation(A.class)` | Gets only the annotation declared directly on that element |
| `getAnnotations()` | Gets the annotations present according to the element's rules |
| `getDeclaredAnnotations()` | Gets the annotations declared directly |
| `getAnnotationsByType(A.class)` | Gets annotations of type `A`, including repeatable annotations contained in a container |

`@Inherited` affects only annotations declared on a class and lookup on subclasses. It does not cause annotations on methods, fields, or interfaces to be automatically inherited. If you need an annotation declared directly on a method, use `getDeclaredAnnotation` on `Method`.

Reflection is suitable when an application needs to decide behavior at runtime—for example, a framework reading `@Route`, `@Transactional`, `@JsonProperty`, or configuration annotations to build routers, proxies, or serializers. The annotation must have `RUNTIME` retention, and the code must invoke Reflection or the framework must perform that lookup. Merely adding `@Retention(RUNTIME)` does not automatically give an annotation behavior.

### Why can't SOURCE and CLASS be read via Reflection?

The following check finds only `RuntimeTag`:

```java
System.out.println(SampleService.class.isAnnotationPresent(SourceTag.class));
System.out.println(SampleService.class.isAnnotationPresent(ClassTag.class));
System.out.println(SampleService.class.isAnnotationPresent(RuntimeTag.class));
```

Output:

```text
false
false
true
```

`CLASS` is still useful when metadata needs to exist in the artifact for bytecode tools, compilers, or class-file analyzers to read later, without needing runtime application access. `SOURCE` is suited for directives meaningful only in source/compile time, such as markers for processors or code generation checks.

## 3. What is an annotation processor?

An annotation processor is a component that runs inside the compiler process. For `javac`, the standard APIs reside in:

- `javax.annotation.processing`: `Processor`, `AbstractProcessor`, `ProcessingEnvironment`, `RoundEnvironment`, `Filer`, `Messager`.
- `javax.lang.model`: the model of declarations, types, and annotations in the program being compiled.
- `javax.lang.model.element`: `Element`, `TypeElement`, `ExecutableElement`, `VariableElement`, and other language elements.
- `javax.lang.model.type` and `javax.lang.model.util`: type model and utilities for analyzing types/elements.

A processor does not wait for the application to start. The compiler instantiates the processor, calls `init(...)`, supplies `ProcessingEnvironment`, and then calls `process(...)` across processing rounds. A processor can:

- Inspect annotations and declaration structure, reporting errors or warnings via `Messager`.
- Generate new source files using `Filer.createSourceFile(...)` for the compiler to process in the next round.
- Generate class files or resources using the corresponding methods of `Filer`.
- Read the declaration and type model via `Element`, `TypeMirror`, `Elements`, and `Types`.

A processor is not a runtime Reflection mechanism. It operates on the program model in the compilation environment, before the application runs. `javac` also does not require an annotation to have `RUNTIME` retention for a processor to handle annotations on sources being compiled.

## 4. How does retention policy affect a processor?

Retention and annotation processing are two independent axes:

| Situation | Can a processor read it? | Can runtime Reflection read it? |
| --- | --- | --- |
| `SOURCE` on source being compiled | Yes | No |
| `SOURCE` only referenced in an already-compiled class file | No, because the annotation was stripped from the binary | No |
| `CLASS` on source being compiled or an input class file containing the annotation | Yes | No via normal Java Reflection |
| `RUNTIME` on source being compiled or an input class file containing the annotation | Yes | Yes |

Processors are commonly used to handle annotations in source files. When the compiler receives class files as input, a processor can also observe `CLASS` or `RUNTIME` annotations stored in the class file. `SOURCE` annotations cannot be recovered from an already-compiled class file because they are not written to the binary.

Therefore:

- A `SOURCE` annotation can still trigger code generation at compile time.
- A `CLASS` annotation can serve build tools or bytecode analyzers without needing runtime Reflection.
- A `RUNTIME` annotation can serve both a compile-time processor and a runtime framework.
- A `RUNTIME` annotation does not automatically have a processor; the compiler only runs processors when configured and matching processors are found.

## 5. The annotation processing lifecycle of `javac`

Annotation processing occurs in multiple *rounds*:

1. **Initialization:** the compiler locates configured processors, instantiates each via its no-argument constructor, and calls `init(ProcessingEnvironment)` once.
2. **Configuration lookup:** the compiler retrieves the supported annotation types, supported processor options, and supported source version.
3. **First round:** `RoundEnvironment` provides the initial root elements and the annotations present on those elements.
4. **Processing:** the compiler calls `process(annotations, roundEnv)`. The processor can inspect elements, report diagnostics, and create new sources/resources using `Filer`.
5. **Subsequent rounds:** if a processor creates new sources, the compiler reads those sources and continues processing. Processors that were previously invoked continue to be called in subsequent rounds.
6. **Final round:** when no new sources remain, the compiler calls the processor one last time with `roundEnv.processingOver() == true` so the processor can finalize its work.
7. **Compilation:** unless `-proc:only` is used, the compiler compiles the original sources along with the generated sources.

A single processor instance is reused across rounds within a single compiler invocation; a new instance is not created for each round. Hence, necessary state can be kept between rounds in processor fields, though you should avoid assuming any execution order or dependency between different processors.

### Meaning of the return value of `process`

`process(...)` returns a `boolean`:

- `true`: the processor claims the passed annotation interfaces; other processors will not be asked to process those annotation interfaces in this round.
- `false`: the processor does not claim them; other processors may still be asked to process them.

Do not return `true` arbitrarily if the processor is only observing or performing additional checks. For a processor dedicated to handling its own annotations and generating corresponding code, returning `true` is usually appropriate.

## 6. Minimal processor example: generating a class from a SOURCE annotation

This example uses an annotation `@GenerateInfo` with `SOURCE` retention. When the compiler encounters an annotated class, the processor generates an additional class `<ClassName>Generated` with a method returning the source type name.

### 6.1. Define the annotation

File `src/processor/demo/GenerateInfo.java`:

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface GenerateInfo {}
```

The annotation only needs to exist in source for the processor to recognize it; the application's class files do not need to store this annotation.

### 6.2. Write the processor

File `src/processor/demo/GenerateInfoProcessor.java`:

```java
package demo;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.PackageElement;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.GenerateInfo")
public final class GenerateInfoProcessor extends AbstractProcessor {
    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return true;
        }

        for (Element element : roundEnv.getElementsAnnotatedWith(GenerateInfo.class)) {
            if (!(element instanceof TypeElement type)) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateInfo applies only to types",
                        element);
                continue;
            }

            PackageElement packageElement =
                    processingEnv.getElementUtils().getPackageOf(type);
            String packageName = packageElement.isUnnamed()
                    ? ""
                    : packageElement.getQualifiedName().toString();

            String generatedSimpleName = type.getSimpleName() + "Generated";
            String generatedQualifiedName = packageName.isEmpty()
                    ? generatedSimpleName
                    : packageName + "." + generatedSimpleName;

            try {
                JavaFileObject sourceFile = processingEnv.getFiler()
                        .createSourceFile(generatedQualifiedName, type);

                try (Writer writer = sourceFile.openWriter()) {
                    if (!packageName.isEmpty()) {
                        writer.write("package " + packageName + ";\n\n");
                    }

                    writer.write("public final class " + generatedSimpleName + " {\n");
                    writer.write("    public static String sourceType() {\n");
                    writer.write("        return \"" + type.getQualifiedName() + "\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }
            } catch (IOException ex) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Unable to generate " + generatedQualifiedName
                                + ": " + ex.getMessage(),
                        element);
            }
        }

        return true;
    }
}
```

Key components:

- `@SupportedAnnotationTypes` declares the annotations the processor handles.
- `getSupportedSourceVersion()` declares the source version supported by the processor; `latestSupported()` follows the running JDK.
- `RoundEnvironment` finds elements annotated with `@GenerateInfo` in the current round.
- `ProcessingEnvironment.getElementUtils()` reads package and type names from the language model.
- `Filer.createSourceFile()` creates a new source file and associates the generated file with the originating element.
- `Messager` emits errors attached to an element so the compiler displays the appropriate location.

### 6.3. Using the annotation in an application

File `src/app/demo/OrderService.java`:

```java
package demo;

@GenerateInfo
public class OrderService {
    public static void main(String[] args) {
        System.out.println(OrderServiceGenerated.sourceType());
    }
}
```

The processor generates source equivalent to:

```java
package demo;

public final class OrderServiceGenerated {
    public static String sourceType() {
        return "demo.OrderService";
    }
}
```

The file is generated at compile time; developers do not have to write `OrderServiceGenerated.java` manually.

### 6.4. Compiling and running on JDK 27

Create the output directories first, then compile the annotation and processor separately. Use `-proc:none` in this step so no other unintended processors run while building the processor:

```powershell
New-Item -ItemType Directory -Force build\processor-classes, build\classes, build\generated | Out-Null

javac -proc:none -d build\processor-classes `
  src\processor\demo\GenerateInfo.java `
  src\processor\demo\GenerateInfoProcessor.java
```

Next, compile the application and specify the processor to run:

```powershell
javac `
  -classpath build\processor-classes `
  --processor-path build\processor-classes `
  -processor demo.GenerateInfoProcessor `
  -s build\generated `
  -d build\classes `
  src\app\demo\OrderService.java
```

Where:

- `-classpath` allows the application source to see the `GenerateInfo` annotation type.
- `--processor-path` points to the location containing the processor and its dependencies.
- `-processor` specifies the exact processor allowed to run.
- `-s` is the directory for source files generated by the processor.
- `-d` is the directory for compiled class files, including generated classes.

Run the application:

```powershell
java -cp build\classes demo.OrderService
```

Output:

```text
demo.OrderService
```

`--enable-preview` is not needed. The `GenerateInfo` annotation has `SOURCE` retention, so there is no need to include that annotation on the application's runtime classpath.

## 7. Important change starting in JDK 23: annotation processing must be explicitly configured

Before JDK 23, `javac` could automatically locate processors on the classpath and run annotation processing even when the user did not configure it explicitly. Starting in **JDK 23**, this default behavior changed: merely having a processor on the classpath is no longer sufficient to automatically trigger annotation processing.

JDK 27 requires explicit configuration, for example:

| Option | Effect |
| --- | --- |
| `-processor A,B` | Explicitly specifies processors to run; bypasses default discovery |
| `--processor-path path` | Specifies the path to search for processors on a classpath-style path; processors can be discovered via a service provider file |
| `--processor-module-path path` | Specifies the module path used to locate modular processors |
| `-proc:full` | Enables annotation processing and compilation in the same `javac` invocation |
| `-proc:only` | Runs only annotation processing without compiling sources afterward |
| `-proc:none` | Disables annotation processing |

The example in the previous section used `--processor-path` and `-processor`, so the processor was explicitly specified. If you want to rely on service discovery, package the following file in the processor JAR:

```text
META-INF/services/javax.annotation.processing.Processor
```

The file contents are the fully qualified names of processors, one class per line:

```text
demo.GenerateInfoProcessor
```

Then configure `--processor-path` so `javac` finds that JAR. If `-proc:full` is used, the compiler performs processing alongside compilation and discovers processors on the configured processor path.

The change starting in JDK 23 prevents a library incidentally sitting on the classpath from silently running a processor during the build. This is also why trusted processors should be specified explicitly instead of scanning a wide classpath containing unrelated plugins. With build tools, declare annotation processors in the dedicated processor configuration of Maven/Gradle rather than just adding them as ordinary runtime dependencies.

## 8. When to use runtime Reflection, and when to use a processor?

| Need | Suitable mechanism | Typical retention |
| --- | --- | --- |
| Framework reads routes, transactions, or serialization while the application runs | Reflection or runtime framework | `RUNTIME` |
| Generate adapter, builder, mapper, or metadata source code at compile time | Annotation processor | Usually `SOURCE`; can be `CLASS`/`RUNTIME` if needed in the binary |
| Validate declaration rules and report errors immediately at compile time | Annotation processor | `SOURCE` or a retention matching the input type |
| Bytecode tool reads markers after compilation without the application needing to read them | Class-file/bytecode tool | `CLASS` |
| Same annotation used both to generate code and to configure runtime | Processor and Reflection | `RUNTIME` |
| Annotation only for documentation, needing neither runtime code nor a processor | Appropriate compiler/documentation tool | Depends on the tool; do not default to `RUNTIME` |

You do not need to pick a single mechanism for the entire project. For example, `@Entity` can be used by a processor to generate a metamodel at compile time and read by an ORM framework via Reflection at runtime; if both are needed, the annotation must have `RUNTIME` retention and the build must explicitly configure the processor.

## 9. Things to avoid

- **Do not use `RUNTIME` just because an annotation is read by a processor.** Processors can read `SOURCE` annotations on sources being compiled; choose retention based on the need to store metadata after compilation.
- **Do not assume `CLASS` means `SOURCE`.** `CLASS` is stored in the class file; `SOURCE` is stripped from the binary.
- **Do not assume `RUNTIME` automatically runs a processor.** A processor still needs to be configured and discovered by `javac`.
- **Do not rely on the legacy pre-JDK 23 classpath auto-scanning mechanism.** Specify the processor/path or configure `-proc` appropriately.
- **Do not use internal `javac` APIs.** Use `javax.annotation.processing` and `javax.lang.model`; avoid depending on internal packages like `com.sun.tools.javac.*` because they are not stable Java SE APIs.
- **Do not directly modify input sources inside a processor.** Use `Filer` to create new sources/resources; the compiler manages subsequent rounds.
- **Do not generate the same file repeatedly across rounds.** Track already-processed elements if the processor could encounter the same input again; `Filer` will throw an error if you attempt to recreate an existing file.
- **Do not claim annotations outside the processor's responsibility.** Return `false` if only observing so other processors can continue processing them.

## 10. API status and references

| Component | Status on JDK 27 |
| --- | --- |
| `RetentionPolicy`, `@Retention`, Reflection annotation APIs | Stable Java SE APIs |
| `javax.annotation.processing` | Standard API in module `java.compiler` |
| `javax.lang.model` | Standard API in module `java.compiler` |
| `AbstractProcessor`, `Filer`, `Messager`, `RoundEnvironment` | Standard APIs for annotation processing |
| JDK 23+ javac processor discovery | Requires explicit configuration; does not auto-enable merely because a processor is on the classpath |

- [RetentionPolicy — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) — meaning of `SOURCE`, `CLASS`, `RUNTIME`, and the `CLASS` default.
- [Retention — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/Retention.html) — meta-annotation specifying the retention policy.
- [AnnotatedElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AnnotatedElement.html) — API for reading annotations via Reflection.
- [Processor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html) — processor lifecycle and round processing protocol.
- [AbstractProcessor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html) — base class for implementing processors.
- [RoundEnvironment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html) — root elements, round state, and querying annotations.
- [Filer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Filer.html) — creating source, class, and resource files.
- [Messager — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Messager.html) — reporting diagnostics from a processor.
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — processor configuration, `-proc`, processor path, module path, and processing rounds.
- [JDK 23 Release Notes: Annotation processing in javac disabled by default](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) — default behavior change starting in JDK 23.
- [Quality Outreach Heads-up — JDK 23 annotation processing policy](https://inside.java/2024/06/18/quality-heads-up/) — explains the rationale and how to transition to explicit configuration.

Decide retention based on where the metadata is needed, then decide on a processor based on the work that must be completed before running the application. Reflection requires annotations to be kept at `RUNTIME`; annotation processors need to be configured with the compiler and can work with `SOURCE`, `CLASS`, or `RUNTIME` annotations depending on the input type. Both mechanisms can coexist in a project, but they must be designed and configured separately.
