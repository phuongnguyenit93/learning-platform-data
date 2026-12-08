# Annotation Processors and Configuring Annotation Processing Paths in Maven

## 1. What is annotation processing and when does it run?

**Annotation processing** is the mechanism by which the Java compiler invokes **annotation processors** during compilation. A processor inspects program structure through the Java compiler API, finds elements annotated with specific annotations, and can **generate source code**, **generate resources**, **validate constraints**, or emit compilation errors.

For example, upon encountering `@GenerateNote` on a class, a processor can generate a new Java class `AppNote`. Within the same compilation run, `javac` compiles the newly generated class as well. Tools such as **MapStruct**, JPA static metamodel generators, and boilerplate-generating libraries leverage annotation processing in various ways.

Keep these terms distinct:

- **Annotation**: metadata attached to a class, method, field, etc. (such as `@Override`, `@Deprecated`, or a custom project annotation).
- **Annotation processor**: code that **executes at compile time** to process annotations. An annotation by itself does not guarantee a processor exists.
- **Generated source**: `.java` files produced by a processor, typically under `target/generated-sources/annotations`.
- **Generated class**: `.class` files compiled from regular Java sources or generated sources.
- **Runtime reflection**: code inspecting annotations while the program executes; distinct from compile-time annotation processing.

Not every annotation involves an annotation processor. For instance, `@Override` is checked directly by Java compiler semantics and requires no processor JAR. **`RetentionPolicy.SOURCE`**, **`CLASS`**, or **`RUNTIME`** describe how long an annotation is retained; they are not switches that trigger a Maven processor.

Annotation processing affects build correctness: without the processor, the compiler cannot see generated classes and reports **cannot find symbol**, or code compiles without required validation/generators. Therefore, configure transparently **which processors may run** and **where processors are located**.

## 2. How the mechanism flows from Maven to javac

For a Maven Java project with `packaging=jar`, the default lifecycle normally invokes `maven-compiler-plugin:compile` in `compile` and `maven-compiler-plugin:testCompile` in `test-compile`. Compiler Plugin prepares source roots, classpath, compiler options, and, when configured, paths for annotation processors.

Diagram:

~~~text
pom.xml / parent POM / active profiles
    |
    | Maven Compiler Plugin (compile goal)
    v
[Compiler configuration]
    |
    +-- main sources: src/main/java
    |
    +-- compile classpath: types/dependencies referenced by code
    |
    +-- processor path: JARs containing annotation processors
    |                    plus transitive dependencies of the processor
    |
    +-- processor selection: processor class names to invoke
    |
    +-- processor options: -Akey=value
    v
[javac annotation processing rounds]
    |
    +-- reads annotations / Element / TypeMirror
    +-- generates .java or resources via Filer
    +-- may discover new sources and run another round
    v
[Compile Java sources + generated sources]
    |
    +-- target/classes/*.class
    +-- target/generated-sources/annotations/*.java
    v
[package/test/runtime per lifecycle]
~~~

**Annotation processors are build-time code.** A normal processor does not need to be packaged onto the application's runtime classpath merely because it ran during compilation.

### 2.1. Annotation processing runs in multiple rounds

The `javax.annotation.processing` API lets processors inspect elements of a **round** via `RoundEnvironment`. Processors can create new sources; `javac` processes those generated sources in a subsequent round. When no new sources remain, a final round reports `processingOver()`.

This explains why:

- One processor can generate files that another processor processes in the next round.
- A processor must avoid regenerating the same file name across multiple rounds; `Filer` may throw `FilerException`.
- A well-designed processor handles **side effects** carefully and stays idempotent when sources haven't changed across rounds.
- Generated files must declare valid package/class names and write to the proper output locations.

### 2.2. Two distinct goals: validating annotations vs. generating code

Some processors only check rules and call `Messager.printMessage(ERROR, ...)` to fail compilation. Others generate `JavaFileObject` sources via `Filer.createSourceFile(...)`, or generate resources via `createResource(...)`.

**Not every processor generates Java sources**, and not every annotation library ships a processor. When troubleshooting, verify **what files your tool is actually expected to produce**.

## 3. Compile classpath vs. annotation processor path

This is the most critical boundary of this topic.

| Path | Used by? | Contains? |
| --- | --- | --- |
| **Compile classpath** | Compiler resolving Java types referenced by sources | API classes, annotations, application libraries |
| **Annotation processor path** | Compiler locating and loading processor code | Processor implementations and their dependencies |
| **Module path** | Java compiler/module system for modular code | JPMS modules |
| **Processor module path** | `javac` locating modular processors if configured | Processor modules; distinct from compile module path |
| **Runtime classpath** | JVM executing the app after building | Application code and runtime dependencies; typically excludes processors |

If the application writes:

~~~java
import com.example.apt.GenerateNote;

@GenerateNote
public final class App {
}
~~~

then the compiler must **see the `GenerateNote` annotation class** on the compile classpath or appropriate module path. **Placing a processor only in `annotationProcessorPaths` does not make the annotation API appear on the source compile classpath** if that API is absent where needed.

Conversely, if a project merely declares a processor as a compile dependency without explicit processor path/selection configuration, whether the processor is discovered and executed depends on the **`javac` version, service registration, and compiler options**. Starting in JDK 23, `javac` no longer scans the classpath to run processors by default without explicit annotation-processing configuration.

### Three cases to remember

**Case A — Only need the annotation API:** declare the artifact containing annotation types in `<dependencies>` with the appropriate scope.

**Case B — Need to run a processor implementation:** place the implementation and its dependencies on the **processor path**; list the selected processors explicitly whenever possible.

**Case C — Need both:** the annotation API and the processor JAR are typically **two separate artifacts** in real projects. For instance, MapStruct provides one artifact for API annotations and another for the processor. The hands-on lab below **combines both into one JAR to keep the demo compact**, declaring it in both places for two distinct purposes.

## 4. Configuring Maven Compiler Plugin 3.x: annotationProcessorPaths

With **Maven 3** and **maven-compiler-plugin 3.x**, the typical configuration is:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
        <annotationProcessorPaths>
            <path>
                <groupId>org.example</groupId>
                <artifactId>example-processor</artifactId>
                <version>1.2.3</version>
            </path>
        </annotationProcessorPaths>
    </configuration>
</plugin>
~~~

This is a **plugin fragment** placed inside `<build><plugins>...` of a POM, not a standalone POM; `org.example:example-processor:1.2.3` are illustrative coordinates.

**Exact semantics:**

- `<annotationProcessorPaths>` constructs a **processor classpath** from Maven artifact coordinates.
- Each `<path>` defines `groupId`/`artifactId`/`version` and optional `classifier`/`type`.
- Compiler Plugin resolves **transitive dependencies** of the processor path (following version rules and exclusions).
- When `annotationProcessorPaths` is configured, the compiler searches **only those processor path entries** for processors instead of scanning all compile dependencies.
- The processor JAR must be resolvable from a local or remote repository.
- Plugin 3.x does not use `<type>classpath-processor</type>`, which is the replacement mechanism in Compiler Plugin 4.x under Maven 4.

**Benefit:** separates build tooling from application dependencies and restricts which JARs can supply processors. If the application never references processor APIs at runtime, keep the processor implementation out of runtime dependencies.

## 5. annotationProcessors: naming the exact implementations allowed to run

`annotationProcessorPaths` specifies **where** to look for processors; `<annotationProcessors>` specifies **which processor classes** to run.

~~~xml
<configuration>
    <annotationProcessorPaths>
        <path>
            <groupId>org.example</groupId>
            <artifactId>example-processor</artifactId>
            <version>1.2.3</version>
        </path>
    </annotationProcessorPaths>
    <annotationProcessors>
        <annotationProcessor>org.example.processor.ExampleProcessor</annotationProcessor>
    </annotationProcessors>
</configuration>
~~~

These two elements are **complementary**:

- `annotationProcessorPaths`: provides JARs/dependencies so the class loader can locate implementations.
- `annotationProcessors`: names fully qualified class names, corresponding to `javac -processor`.
- Each processor class must implement `javax.annotation.processing.Processor`, typically by extending `AbstractProcessor`.
- If the class name is wrong or absent from the processor path, the compiler reports **Annotation processor ... not found**.
- When an explicit list is passed via `-processor`, `javac` **does not rely on service-based automatic discovery** to pick implementations.
- Explicit listing prevents unintended processors inside other JARs from running.

### Service-based discovery

A processor JAR can also advertise a service provider file:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

containing the fully qualified class name, e.g.:

~~~text
org.example.processor.ExampleProcessor
~~~

`javac` can use service registration when auto-discovery is enabled and the processor path is set properly. **Having a service file alone does not guarantee the processor runs on JDK 23+** if the compiler invocation lacks an explicit annotation processing option.

In a project **compiling its own processor**, a service file can cause errors if the compiler tries to load the processor before its classes/JAR are built. That is one reason the lab uses **explicit `annotationProcessors`**, allowing the processor module in the example to omit service registration.

## 6. -proc:none, -proc:only, and -proc:full

`javac` supports an annotation processing policy. Maven Compiler Plugin exposes `<proc>`, which maps to `-proc:`:

| Value | Meaning | When to use |
| --- | --- | --- |
| **none** | Compiles Java **without** running annotation processors | Modules needing no processors; compiling a processor implementation itself |
| **only** | Runs annotation processing **without** regular class compilation | Specialized workflows separating generation/validation from compilation |
| **full** | Runs annotation processing **and** compilation | Workflows requiring both generation and compilation |

Example:

~~~xml
<configuration>
    <proc>none</proc>
</configuration>
~~~

**JDK version note:** starting in **JDK 23**, `javac` **no longer automatically enables annotation processing merely because a processor happens to sit on the compile classpath**. Explicit configuration such as `-processor`, processor path/module path, or an appropriate `-proc` value is required. On JDK 17, classpath processor discovery without explicit flags could happen, yet you should not rely on implicit scanning.

The `-proc:full` option arrived later than early JDK 17 releases; it was backported to newer JDK 17 updates (such as 17.0.11). **Do not blindly copy `<proc>full</proc>` into a project targeting older JDK 17 installations without checking**, as older compilers may reject that value. The Java 17 demo in this lesson uses **explicit `annotationProcessors`** and omits `<proc>full</proc>`.

**Security:** setting `proc=full` or `only` without controlling which processors run can execute processors found on the classpath. Processors are code executing with full build privileges. Therefore, Maven documentation recommends **explicitly listing expected processors** or using typed processor dependencies in supporting ecosystems.

### -proc:only is not how you build a full Java app

With `<proc>only</proc>`, the tool may emit Java sources **without compiling all `.class` files** for the application. Do not run `mvn package` with `proc=only` expecting a runnable JAR unless a separate compilation step is carefully configured. For most applications, running annotation processing alongside normal compilation is simpler.

## 7. Compiler options -A: passing parameters to an annotation processor

`javac` supports options formatted as:

~~~text
-Akey=value
~~~

The processor reads them with:

~~~java
processingEnv.getOptions().get("key");
~~~

In Maven Compiler Plugin 3.x:

~~~xml
<compilerArgs>
    <arg>-Anote.message=READY</arg>
</compilerArgs>
~~~

This is a **compiler argument**, not a Maven user property or Java runtime system property. Likewise:

- `-Anote.message=READY` → processor reads `processingEnv.getOptions()`.
- `mvn -Dnote.message=READY ...` → Maven user property; **does not automatically become a `-A` option** unless mapped in the POM.
- `-Dnote.message=READY` in `MAVEN_OPTS` → JVM system property for Maven's own process.
- Surefire's `argLine` → test JVM arguments, **not `javac` processor options**.

Well-behaved processors declare supported options via `@SupportedOptions` or by overriding `getSupportedOptions()`, validate values, and emit clear diagnostics on invalid inputs. Never pass secrets via `-A`, since compiler logs, generated sources, or packaged artifacts may expose them.

Example mapping a Maven property to a processor option if CLI control is genuinely desired:

~~~xml
<properties>
    <note.message>READY</note.message>
</properties>
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <compilerArgs>
                    <arg>-Anote.message=${note.message}</arg>
                </compilerArgs>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This is a **POM fragment** that must be combined with a real processor path/selection and main POM. Maven then interpolates `mvn -Dnote.message=CI ...` into `-Anote.message=CI`. **Not every `-D` property is automatically forwarded as `-A` to `javac`.**

## 8. generatedSourcesDirectory and class output

Maven Compiler Plugin 3.x has a `<generatedSourcesDirectory>` parameter. Its default is typically:

~~~text
target/generated-sources/annotations
~~~

This is where **Java sources produced by annotation processors** are written. Compiled `.class` files normally land in:

~~~text
target/classes
~~~

Example:

~~~text
target/
├── generated-sources/
│   └── annotations/
│       └── com/example/app/AppNote.java
└── classes/
    └── com/example/app/
        ├── App.class
        └── AppNote.class
~~~

The generated source directory is **not a developer-managed source tree**. Never manually edit `target/generated-sources/annotations` and commit it; subsequent `clean` or compile runs will overwrite or delete it.

If you need to customize the output location:

~~~xml
<configuration>
    <generatedSourcesDirectory>${project.build.directory}/generated-sources/annotations</generatedSourcesDirectory>
</configuration>
~~~

This illustrates the default value and is not mandatory to declare. Compiler Plugin passes this generated-sources path during annotation processing so `javac` compiles generated Java sources in the appropriate round. **Normally you do not need `build-helper:add-source` for the default `javac` annotation-processing output.** For code generators running in another plugin prior to `compile`, source root registration works differently—consult that generator's documentation.

Distinguish **generated `.java` files**, **compiled `.class` files**, and **resources** generated via `Filer`. `generatedSourcesDirectory` controls generated Java source output; do not misuse it as a dumping ground for arbitrary project files.

## 9. Complete Java 17 demo: a processor JAR and a consuming application

This lab creates **two independent Maven projects** to avoid self-compilation loops on the processor and avoid reactor ordering assumptions when the processor JAR has not yet been built.

- **Project `note-processor`**: defines `@GenerateNote` and `NoteProcessor` at version `1.0.0`, then installs into the local Maven repository via `mvn install`.
- **Project `note-consumer`**: declares `note-processor` in `provided` scope on the compile classpath for the annotation API, **and** lists the same artifact in `<annotationProcessorPaths>` so the compiler executes the processor. This artifact overlap is **intentional because the demo merges API + processor into one JAR**, not a mandatory architecture.
- The processor finds `@GenerateNote` on class `App`, reads `-Anote.message=READY`, and generates Java source `AppNote.java`.
- `App` calls `AppNote.message()` and prints `Generated: READY`.

In production systems, the annotation API and processor implementation should usually be split into **two artifacts**. The application then depends on the annotation API at compile time, while the processor implementation sits strictly on the processor path.

### 9.1. Structure of the two projects

~~~text
apt-workshop/
├── note-processor/
│   ├── pom.xml
│   └── src/main/java/com/example/apt/
│       ├── GenerateNote.java
│       └── NoteProcessor.java
└── note-consumer/
    ├── pom.xml
    └── src/main/java/com/example/app/
        └── App.java
~~~

Note that these folders are **two independent Maven projects**. There is no parent `pom.xml` in `apt-workshop/`; run Maven commands inside each project's own directory.

### 9.2. note-processor/pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.apt</groupId>
    <artifactId>note-processor</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <proc>none</proc>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Reading this POM:**

- `release=17` compiles the processor for Java 17.
- `<proc>none</proc>` ensures **when building the processor project itself**, the compiler does not try to run annotation processors inside that project.
- No external Java dependencies: `javax.annotation.processing`, `javax.lang.model`, and `javax.tools` are built-in JDK compiler APIs.
- **No service registration file** is included in the demo: the consumer selects the processor by fully qualified class name.
- After `mvn install`, the local Maven repository contains `com.example.apt:note-processor:1.0.0`.

### 9.3. Annotation: GenerateNote.java

Create **note-processor/src/main/java/com/example/apt/GenerateNote.java**:

~~~java
package com.example.apt;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateNote {
}
~~~

`@Target(TYPE)` restricts the annotation to types; the sample processor below only accepts classes. `RetentionPolicy.SOURCE` suffices because the processor reads it at compile time; runtime reflection does not need it.

### 9.4. Processor: NoteProcessor.java

Create **note-processor/src/main/java/com/example/apt/NoteProcessor.java**:

~~~java
package com.example.apt;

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
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("com.example.apt.GenerateNote")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
@SupportedOptions("note.message")
public final class NoteProcessor extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return true;
        }

        String message =
                processingEnv.getOptions().getOrDefault("note.message", "READY");

        if (!message.matches("[A-Za-z0-9_]+")) {
            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "note.message must contain only letters, numbers or _");
            return true;
        }

        for (Element element :
                roundEnv.getElementsAnnotatedWith(GenerateNote.class)) {

            if (element.getKind() != ElementKind.CLASS) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateNote must be placed on a class",
                        element);
                continue;
            }

            TypeElement target = (TypeElement) element;

            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(target).getQualifiedName().toString();
            String generatedName = target.getSimpleName() + "Note";
            String qualifiedName = pkg.isEmpty()
                    ? generatedName
                    : pkg + "." + generatedName;

            try {
                JavaFileObject source = processingEnv.getFiler()
                        .createSourceFile(qualifiedName, target);

                try (Writer writer = source.openWriter()) {
                    if (!pkg.isEmpty()) {
                        writer.write("package " + pkg + ";\n\n");
                    }
                    writer.write("public final class "
                            + generatedName + " {\n");
                    writer.write("  private " + generatedName + "() {}\n");
                    writer.write("  public static String message() {\n");
                    writer.write("    return \"Generated: "
                            + message + "\";\n");
                    writer.write("  }\n");
                    writer.write("}\n");
                }
            } catch (IOException ex) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Cannot generate " + qualifiedName
                                + ": " + ex.getMessage(),
                        element);
            }
        }
        return true;
    }
}
~~~

**API explanation:**

- `@SupportedAnnotationTypes` specifies which annotation types the processor handles.
- `@SupportedSourceVersion` declares the Java source version supported by the processor.
- `@SupportedOptions` informs the compiler which `-A` options the processor recognizes.
- `RoundEnvironment.getElementsAnnotatedWith(...)` retrieves annotated elements in the current round.
- `ElementKind.CLASS` rejects non-class targets.
- `Filer.createSourceFile` creates a new Java source file linked to its originating element.
- `Messager.printMessage(ERROR, ...)` reports a compiler error on invalid input.
- `processingOver()` avoids regenerating files on the final round.
- `note.message` is restricted to `[A-Za-z0-9_]+` to prevent injecting unescaped characters into the generated Java string literal. In a real processor accepting arbitrary strings, properly escape Java literals rather than concatenating directly.

This is a **minimal compilable implementation**, not a production code generator. Real-world projects need duplicate filename handling, incremental compilation support, thorough option validation, source version handling, and stricter multi-round logic.

### 9.5. Build and install the processor

On Linux/macOS, from `apt-workshop`:

~~~bash
cd note-processor
mvn -B clean install
cd ..
~~~

In Windows PowerShell, the same `cd` and `mvn` commands work; `-B` enables batch mode without affecting annotation processing logic.

After `install`, the default local Maven repository contains:

~~~text
~/.m2/repository/com/example/apt/note-processor/1.0.0/
  note-processor-1.0.0.pom
  note-processor-1.0.0.jar
~~~

If using a custom local repository, the actual path differs. **Do not proceed to the consumer until the processor installs successfully**; otherwise, the consumer cannot resolve the demo's artifact.

### 9.6. note-consumer/pom.xml

Create **note-consumer/pom.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.app</groupId>
    <artifactId>note-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.example.apt</groupId>
            <artifactId>note-processor</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>

                    <annotationProcessorPaths>
                        <path>
                            <groupId>com.example.apt</groupId>
                            <artifactId>note-processor</artifactId>
                            <version>1.0.0</version>
                        </path>
                    </annotationProcessorPaths>

                    <annotationProcessors>
                        <annotationProcessor>com.example.apt.NoteProcessor</annotationProcessor>
                    </annotationProcessors>

                    <compilerArgs>
                        <arg>-Anote.message=READY</arg>
                    </compilerArgs>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Why declare `note-processor` in two places?**

- In `<dependencies>` with `provided` scope, this JAR **supplies the `@GenerateNote` annotation class so `App` compiles**. Since the annotation has `SOURCE` retention, the demo does not need the processor JAR at runtime.
- In `<annotationProcessorPaths>`, the same JAR supplies the **processor implementation** for the compiler to run during compilation. This is a build-tool path, not a runtime dependency.
- `<annotationProcessors>` explicitly names `com.example.apt.NoteProcessor` rather than relying on service discovery or implicit classpath scanning.
- `<compilerArgs>` passes `-Anote.message=READY`, read via `processingEnv.getOptions()`.
- `<release>17</release>` sets the Java release; it **does not automatically enable** annotation processors.
- `<proc>full</proc>` is omitted to avoid requiring newer JDK 17 updates; explicit processor selection already triggers annotation processing.

**Better production practice:** create a separate annotation API artifact (containing `@GenerateNote`) and a separate processor artifact (containing `NoteProcessor`); the consumer places the API in compile dependencies and the processor implementation **only on the processor path**, rather than putting the implementation on the compile classpath like this combined demo.

### 9.7. Source class using the generated class

Create **note-consumer/src/main/java/com/example/app/App.java**:

~~~java
package com.example.app;

import com.example.apt.GenerateNote;

@GenerateNote
public final class App {

    private App() {
    }

    public static void main(String[] args) {
        System.out.println(AppNote.message());
    }
}
~~~

`AppNote` **does not exist in the source tree** initially. That is intentional: the processor generates that class during compilation. If the processor fails to run, the compiler reports that `AppNote` cannot be found.

### 9.8. Run the consumer and inspect generated files

From `apt-workshop` after installing the processor:

~~~bash
cd note-consumer
mvn -B clean package
java -cp target/classes com.example.app.App
~~~

**Exact stdout of the final Java command** when the build succeeds:

~~~text
Generated: READY
~~~

The generated source directory should contain:

~~~text
target/generated-sources/annotations/com/example/app/AppNote.java
~~~

With generated Java code equivalent to:

~~~java
package com.example.app;

public final class AppNote {
    private AppNote() {}

    public static String message() {
        return "Generated: READY";
    }
}
~~~

In `target/classes/`, you should see:

~~~text
com/example/app/App.class
com/example/app/AppNote.class
~~~

You can inspect the JAR contents:

~~~bash
jar tf target/note-consumer-1.0.0.jar
~~~

The JAR will contain `com/example/app/App.class` and `com/example/app/AppNote.class` under normal packaging. `jar tf` prints additional entries as well; the list above is not the complete stdout.

The demo POM does not set `Main-Class` in the manifest, so `java -cp target/classes com.example.app.App` is the cleanest way to run it. Since the generated class only uses standard Java and the annotation has `SOURCE` retention, running from the main JAR:

~~~bash
java -cp target/note-consumer-1.0.0.jar com.example.app.App
~~~

is also expected to print `Generated: READY`. The demo does not need the processor JAR at runtime.

### 9.9. Experiment: remove the processor path to observe the error

Perform this only on **a copy of the demo project**. If you remove both `<annotationProcessorPaths>` and `<annotationProcessors>` and ensure annotation processing does not auto-run from the classpath (e.g., via `<proc>none</proc>`), the build will not generate `AppNote`. Since source code still calls `AppNote.message()`, the compiler will report an error such as:

~~~text
cannot find symbol
  symbol:   variable AppNote
  location: class com.example.app.App
~~~

Diagnostic wording varies by JDK and Compiler Plugin; this is an **illustrative error pattern**, not fixed stdout. On JDK 23+, failing to enable annotation processing is a common cause when migrating projects that previously relied on implicit classpath scanning.

To fix, restore the processor path, processor class selection, and option from Section 9.6, then run:

~~~bash
mvn -B clean package
~~~

Using `clean` prevents stale generated sources or classes in `target/` from masking the issue.

## 10. Real-world example: separating annotation API and processor implementation

With popular code-generation libraries, the clean separation of responsibilities is:

~~~text
compile classpath:
  annotation API types imported by Java sources

processor path:
  processor implementation + its dependencies

runtime classpath:
  libraries actually required when the application executes
~~~

MapStruct example (POM fragments showing placement, **not a standalone runnable example**; pick consistent versions for your project):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct</artifactId>
        <version>1.6.3</version>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <annotationProcessorPaths>
                    <path>
                        <groupId>org.mapstruct</groupId>
                        <artifactId>mapstruct-processor</artifactId>
                        <version>1.6.3</version>
                    </path>
                </annotationProcessorPaths>
                <annotationProcessors>
                    <annotationProcessor>org.mapstruct.ap.MappingProcessor</annotationProcessor>
                </annotationProcessors>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

These are **two POM fragments** that must be merged into a valid `<project>` structure; do not run the XML snippet as a standalone file. The example illustrates splitting **`mapstruct` API vs. `mapstruct-processor` build tool**, omitting specific mapper interfaces or business logic.

For Lombok, JPA metamodel generators, and similar tools, the path separation principle still matters, yet module-access flags, version compatibility, and processing options can differ. **Do not copy a MapStruct configuration verbatim for another processor** without consulting its official guide.

## 11. Maven 4 and Maven Compiler Plugin 4.x: processor dependency types

This is an important change between the two generations:

### Maven 3 + Compiler Plugin 3.x

Typically uses:

~~~xml
<annotationProcessorPaths>
    <path>
        <groupId>com.example.apt</groupId>
        <artifactId>note-processor</artifactId>
        <version>1.0.0</version>
    </path>
</annotationProcessorPaths>
~~~

### Maven 4 + Compiler Plugin 4.x

Compiler Plugin 4.x versions support declaring processors as **dependencies with specialized types**:

~~~xml
<dependency>
    <groupId>com.example.apt</groupId>
    <artifactId>note-processor</artifactId>
    <version>1.0.0</version>
    <type>classpath-processor</type>
</dependency>
~~~

Types documented for Maven 4:

| Type | Meaning |
| --- | --- |
| **processor** | Processor dependency; plugin attempts to determine classpath vs. module path |
| **classpath-processor** | Pins processor on the **processor classpath** |
| **modular-processor** | Pins processor on the **processor module path** |

**Recommendation:** when you know whether a processor belongs on the classpath or module path, declare the explicit type rather than `processor` and heuristics. For classpath-based processors like the demo, `classpath-processor` is clearer.

`annotationProcessorPaths` in Compiler Plugin 4.x is marked **deprecated**, slated for removal in a future release; replace it with typed processor dependencies when running the Maven 4 + Compiler Plugin 4.x combination. **Do not put `classpath-processor` into Maven 3 / Compiler Plugin 3.x expecting the same behavior.**

When upgrading from Maven 3 to 4, verify:

1. Maven Core and Compiler Plugin versions support typed processor dependencies.
2. Annotation APIs remain on the compile path when sources import them.
3. Processor implementations are declared on the right processor path or module path.
4. The active JDK's annotation processing policy.
5. Compiler/test executions and generated sources produce the same outputs as before.
6. Other plugins understand the new artifact types; do not assume every plugin supports them yet.

## 12. JPMS: processor classpath is not the processor module path

If a project has `module-info.java`, certain dependencies go on the **module path**. Annotation processors can also be placed on the **processor module path** when designed as Java modules.

Distinguish:

- `javac -classpath`: types for application compilation.
- `javac --module-path`: modules for code being compiled.
- `javac -processorpath` or `--processor-path`: classpath for locating/loading processors.
- `javac --processor-module-path`: module path for locating/loading modular processors.

Do not pick `modular-processor` merely because the **application** uses `module-info.java`: the processor JAR itself must support module-path registration. Conversely, a non-modular processor often works cleanly on the processor classpath even when the application is modular.

Some frameworks relying on compiler internals or reflection may require flags matching JDK/module access rules. **Do not widen module access arbitrarily with `--add-opens`** just to hide version incompatibilities; check the JDK, processor version, and official guides first.

## 13. annotationProcessorPathsUseDepMgmt and transitive processor dependencies

Maven Compiler Plugin 3.13.0 supports:

~~~xml
<annotationProcessorPathsUseDepMgmt>true</annotationProcessorPathsUseDepMgmt>
~~~

This flag **affects how `dependencyManagement` is applied to transitive dependencies** of `annotationProcessorPaths`. It **is not an on/off switch for all `dependencyManagement`**, and does not place annotation processors onto the compile classpath.

Distinguish two cases:

1. **Top-level processor path versions** can be pulled from `dependencyManagement` where supported by the configuration/plugin; this manages the version of the listed artifact itself.
2. **Transitive dependencies of the processor** may follow different management resolution; `annotationProcessorPathsUseDepMgmt` in Compiler Plugin 3.x controls that behavior.

If a processor throws `ClassNotFoundException` or `NoSuchMethodError`, the root cause may be a **version conflict inside the processor path**, not in the application's compile dependency tree. Inspect resolved processor artifacts and plugin configuration rather than assuming `mvn dependency:tree` of the application classpath validates processor dependencies.

Compiler Plugin 3.x also allows **exclusions** on path entries in supported versions (e.g., 3.13.0 supports them). Only exclude transitive dependencies with concrete evidence of a conflict; excluding a required processor library will break the build.

## 14. Main compile and test compile may need different processors

With `packaging=jar`:

- The **compile** phase runs `compiler:compile` on `src/main/java`.
- The **test-compile** phase runs `compiler:testCompile` on `src/test/java` with a separate test classpath and output.

Plugin-level `<configuration>` applies across multiple Maven Compiler Plugin goals. If a processor should only run for main sources or only for test sources, configure it on the appropriate **execution ID**:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <executions>
        <execution>
            <id>default-compile</id>
            <configuration>
                <annotationProcessors>
                    <annotationProcessor>com.example.apt.NoteProcessor</annotationProcessor>
                </annotationProcessors>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example.apt</groupId>
                        <artifactId>note-processor</artifactId>
                        <version>1.0.0</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **plugin fragment** illustrating how to configure the implied `default-compile` execution instead of adding a new execution that compiles twice. Configure `default-testCompile` separately if test sources need a different processor.

Do not add a new `compiler:compile` execution just to pass `annotationProcessorPaths`: `jar` packaging already binds the default compile goal. Having two compiler executions in the same phase can run the processor twice or emit duplicate file errors.

## 15. Java source generation vs. other code-generation mechanisms

Annotation processing is only one form of code generation. Do not confuse it with:

- **OpenAPI/Protobuf/ANTLR plugins**: typically generate Java from external schemas, bound to phases like `generate-sources`; not necessarily JSR 269 annotation processing.
- **Java annotation processors**: run inside `javac` compilation via the annotation model API, typically outputting generated sources to `target/generated-sources/annotations`.
- **Runtime proxies/code generation**: happen when the application runs, not while Maven compiles annotations.
- **Bytecode instrumentation**: tools modifying `.class` bytes via a Java agent or another build plugin without necessarily emitting Java source.
- **Javadoc tags/doclets**: process documentation, not `javax.annotation.processing.Processor`.

If a build combines multiple generators, define the **producer/consumer order** clearly. A schema generator must create `.java` files **before `compile`**; an annotation processor can emit Java files **during compile rounds**.

## 16. Incremental builds, clean builds, and stale generated sources

Generated code can linger in `target/` from an earlier build. A risky scenario:

1. A build runs the processor successfully and generates `AppNote.java`.
2. A developer accidentally disables annotation processing.
3. `target/classes/AppNote.class` remains from the old build.
4. A non-clean `mvn compile` may appear to succeed even though the new processor setup is broken.

Therefore, when investigating processors, run:

~~~bash
mvn -B clean compile
~~~

and inspect **newly generated sources**, compiler logs, and actual `.class` outputs. **A clean build is the right check to catch stale generated outputs hiding a broken configuration.**

Maven Compiler Plugin supports `incrementalCompilation`, yet annotation processors can generate files from multiple source/classpath elements or project-wide metadata. Do not assume every processor handles incremental compilation accurately. Build tools and IDEs also maintain separate annotation-processing settings, so IDE behavior may diverge from the Maven CLI.

If generated code starts failing after upgrading a processor version, run a clean build in a deterministic environment rather than editing generated files under `target` and committing them.

## 17. Security: processors are executable code during builds

An annotation processor loaded and executed by the compiler can:

- Read source code and the compiler model.
- Create or modify generated files via APIs or other OS-permitted operations.
- Interact with the filesystem and network under the build environment's privileges if implemented to do so.
- Access environment variables or CI credentials accessible to the build process.

Accordingly:

1. **Only use vetted processors**, pin versions, and verify artifact provenance.
2. Prefer listing `<annotationProcessors>` explicitly or using typed processor dependencies where supported.
3. Never leave implicit discovery enabled across arbitrary JARs unintentionally.
4. Do not expose production secrets/credentials to build jobs that do not need them.
5. Do not mix processor implementations into runtime dependencies without a clear reason.
6. Never execute untrusted processor JARs inside CI runners with publishing privileges.
7. Audit transitive dependencies on the processor path, not just application dependencies.
8. Follow processor changelogs when upgrading Java/JDK versions.
9. Handle build logs carefully: compiler args and diagnostics can leak sensitive information.
10. On JDK 23+, treat explicit configuration as a safeguard against accidental auto-execution, **not a guarantee that every declared processor is safe**.

## 18. Common errors when configuring annotation processing

| Symptom | Likely cause | Check / fix |
| --- | --- | --- |
| `cannot find symbol: AppNote` | Processor did not run, failed to emit source, or stale sources | `mvn clean compile`, check processor config and generated sources |
| `Annotation processor ... not found` | Wrong FQCN, or JAR missing from processor path | Verify `<annotationProcessors>` and artifact coordinates |
| `package com.example.apt does not exist` | Annotation API missing on compile classpath | Add appropriate API dependency; processor path does not replace compile path |
| Processor JAR is a dependency, yet JDK 23+ skips running it | Relied on implicit classpath scanning | Declare processors/path explicitly |
| `-proc:full` rejected by `javac` | Older JDK update or different toolchain | Do not force `-proc:full` when explicit processor selection works; check `javac -version` |
| `Attempt to recreate a file for type ...` | Processor creates the same file across multiple rounds/passes | Check `processingOver`, `Filer`, and generated file naming |
| Build passes locally, missing generated class in clean CI | IDE uses its own annotation processing, CLI POM lacks config | Inspect Maven Compiler Plugin effective POM |
| Processor writes file, yet compiler still cannot find class | Wrong package/class name, invalid generated code, or wrong output path | Inspect generated source and compiler diagnostics |
| `NoClassDefFoundError` inside processor | Missing transitive processor dependency | Check `annotationProcessorPaths` and dependency management |
| Processor version conflicts with JDK | Uses incompatible compiler internals | Upgrade processor per publisher's release notes |
| Duplicate generated file error | Two processors emit the same class or duplicate compile execution | Review processors and default/custom executions |
| Source annotation recognized, zero output | Processor doesn't claim annotation FQCN, or option validation failed | Check `@SupportedAnnotationTypes` and `Messager` output |
| `Unrecognized processor option` warning | `-Akey` unsupported by processor | Check `@SupportedOptions` and spelling |
| Test codegen does not run | Only configured main compile, or test processor path differs | Check `default-testCompile` and test classpath |
| Works locally, fails in CI | Processor not installed/published, wrong repository permissions | Verify GAV, local vs. remote repository, credentials |
| `module-info.java` causes processor not found | Confused processor path with module path | Check `classpath-processor` / `modular-processor` per setup |
| Generated files accidentally committed | Confused `src` with `target` | Remove build outputs from Git; regenerate in CI |
| Passed `-D` instead of `-A` and option had no effect | Maven property not mapped into `compilerArgs` | Explicitly add `<arg>-Akey=${property}</arg>` |

Read the root error instead of deleting caches or adding random flags. Most annotation processor errors originate inside the compiler JVM, yet Maven Compiler Plugin surfaces them under the `compile` phase.

## 19. Layered diagnostic workflow

**Step 1 — Verify the toolchain**

~~~bash
mvn -version
javac -version
~~~

`mvn -version` reports the JDK running Maven; `javac -version` in a shell reports the shell's default compiler. If Maven uses **toolchains** or Compiler Plugin specifies a separate `executable`, those two numbers may not match the actual compiler. Check the effective compiler configuration.

**Step 2 — Inspect the effective POM**

~~~bash
mvn help:effective-pom
mvn help:active-profiles
~~~

Verify the Compiler Plugin version, `annotationProcessorPaths`, `annotationProcessors`, `proc`, `compilerArgs`, active profiles, and parent inheritance. Watch both `<pluginManagement>` and active `<plugins>`; an execution from a parent or profile can invoke processors in other phases too.

**Step 3 — Clean compile to rule out stale sources**

~~~bash
mvn -B clean compile
~~~

If it fails, identify whether the failure is **finding the annotation type**, **finding the processor implementation**, **executing the processor**, or **compiling generated code**.

**Step 4 — Inspect generated sources and outputs**

In the project, inspect:

~~~text
target/generated-sources/annotations/
target/classes/
~~~

If a processor only validates and does not emit Java files, an empty generated-sources folder does not prove the processor failed to run; inspect diagnostics.

**Step 5 — Enable diagnostics selectively**

To trace processor rounds, `javac` provides flags such as:

~~~text
-XprintRounds
-XprintProcessorInfo
~~~

You can place them inside Compiler Plugin `<compilerArgs>` in a test build. The logs can be verbose and should not remain permanently in production configuration.

~~~xml
<compilerArgs>
    <arg>-XprintRounds</arg>
    <arg>-XprintProcessorInfo</arg>
</compilerArgs>
~~~

This is a configuration snippet; when integrating it, preserve existing `<compilerArgs>` like `-Anote.message=READY`. Do not overwrite unrelated `compilerArgs` just to add debugging flags.

**Step 6 — Audit security and dependency resolution**

Never download processors from untrusted sources; check GAVs, transitive processor libraries, repositories/mirrors, and release policies. If the issue only affects test compilation, inspect `compiler:testCompile` separately.

## 20. Self-check questions

**Question 1.** A project imports `@Mapper` yet only adds `mapstruct-processor` to `annotationProcessorPaths`. Will Java compilation definitely find `@Mapper`?

**Answer:** Not necessarily. The annotation API must be on the compile classpath/module path; the processor path is where implementations are resolved.

**Question 2.** On JDK 23+, if you merely add a processor JAR to compile dependencies without configuring annotation processing, will the compiler automatically run it?

**Answer:** No. Starting in JDK 23, annotation processing must be explicitly requested; do not rely on implicit classpath scanning.

**Question 3.** Do `annotationProcessorPaths` and `annotationProcessors` do the same thing?

**Answer:** No. One specifies **where processor code resides**; the other specifies **which processor classes are invoked**.

**Question 4.** Does `<proc>only</proc>` produce full `.class` output for an application?

**Answer:** No. It only runs annotation processing without performing full class compilation.

**Question 5.** Where do generated Java sources normally reside?

**Answer:** With default Maven Compiler Plugin 3.x configuration, typically `target/generated-sources/annotations`; compiled class files go to `target/classes`.

**Question 6.** Why does a processor JAR sometimes need to appear on both the compile classpath and the processor path?

**Answer:** In a combined demo bundling both annotation types and processor implementation in one JAR, the compile path supplies annotation types to source code while the processor path supplies the implementation for `javac` to run. Better architecture splits them into two separate artifacts.

**Question 7.** Does a processor read `-Akey` via Java's `System.getProperty` instead of `processingEnv.getOptions()`?

**Answer:** They are not equivalent. `-Akey=value` passes compiler processor options, which are read via `processingEnv.getOptions()`.

**Question 8.** Which typed processor dependencies are available in Maven 4 + Compiler Plugin 4.x?

**Answer:** `processor`, `classpath-processor`, and `modular-processor`; when the path type is known, declare it explicitly.

**Question 9.** If `AppNote.class` exists from a previous build, does that prove the annotation processor ran after editing the POM?

**Answer:** No. Run `mvn clean compile` and verify fresh generated sources and diagnostics.

**Question 10.** Does an annotation processor merely generate Java code without executing arbitrary code?

**Answer:** False. A processor is **code executed inside the compiler build process**; it can read and write files with the process's permissions, so provenance and versions must be controlled.

## 21. Checklist for safe and stable processor configuration

1. Document explicit Java/JDK and Maven Compiler Plugin versions.
2. Identify the annotation APIs imported by Java sources and place them on the compile path.
3. Identify the processor implementation JAR and its transitive dependencies separately.
4. With Maven 3 + Compiler Plugin 3.x, use `annotationProcessorPaths` for the processor path.
5. Declare `annotationProcessors` whenever possible to run only intended implementations.
6. With Maven 4 + Compiler Plugin 4.x, consider typed processor dependencies instead of legacy 3.x configuration.
7. Never rely on implicit processor discovery on JDK 23+.
8. Do not set `<proc>full</proc>` just because it sounds like a default; check JDK support and security implications.
9. Pass processor options via `-Akey=value`; if sourced from Maven properties, map them explicitly.
10. Keep generated files under `target/` and avoid committing regenerable output.
11. If processors must run during test compilation, configure the implied test execution properly.
12. Do not add redundant compiler executions that run processors twice.
13. Verify both generated Java sources **and** `.class` outputs, not just `BUILD SUCCESS`.
14. Use clean builds in CI to prevent stale generated outputs.
15. Pin plugin, processor, and dependency versions; test upgrades whenever changing JDKs or frameworks.
16. Never run untrusted processors in CI jobs that have access to secrets or publishing credentials.
17. When using JPMS, distinguish processor classpath from processor module path.
18. Inspect diagnostics, Maven effective POM, and Java compiler options before adding workarounds.

## References

- [Apache Maven Compiler Plugin 3.13.0 — compile goal parameters](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.13.0/compile-mojo.html)
- [Apache Maven Compiler Plugin — Annotation Processors, Maven 3 and Maven 4](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html)
- [Apache Maven — What's New in Maven 4: Processor Types](https://maven.apache.org/whatsnewinmaven4.html)
- [OpenJDK — javac Command Documentation](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html)
- [Inside Java — JDK 23 Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/)
- [Java Platform — javax.annotation.processing API](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/package-summary.html)
- [Java Platform — javax.lang.model API](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/package-summary.html)
