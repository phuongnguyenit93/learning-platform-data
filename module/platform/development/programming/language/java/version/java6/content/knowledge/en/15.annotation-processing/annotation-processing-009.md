# Annotation Processing: Registering Processors and Enabling Explicit Processing in Modern Builds

## 1. Problem to Solve

Annotation processing is `javac`'s capability allowing an **annotation processor** to inspect source structure, report errors or warnings, and generate additional source files, class files, or resources during **compilation**. Java provides standard APIs used in Java 17+ such as `javax.annotation.processing.Processor`, `AbstractProcessor`, `RoundEnvironment`, `ProcessingEnvironment`, `javax.lang.model`, and `Filer`.

For example, a library defines `@GenerateGreeting`, and its processor locates annotated classes and creates `GeneratedGreeting`. The build task then compiles the processor-generated class as well. To make this work reliably on modern toolchains, you must understand two **distinct** steps:

1. **Registration / location:** `javac` or the build tool knows which processor implementations exist and where to find them (processor path, service file, module descriptor, or explicit list).
2. **Activation / selection:** the build configuration **explicitly requests** the processor to run during compilation and restricts which processors are permitted.

**Important change starting in JDK 23:** When no annotation-processing-related option is specified, `javac` **no longer automatically discovers and executes processors sitting incidentally on the classpath**. To run a processor, you must pass an option such as `-processor`, `--processor-path`, `--processor-module-path`, or `-proc:full` / `-proc:only`. This is current policy intended to prevent accidental code execution from dependencies. Do not design new builds around the legacy assumption that "putting a JAR on the classpath makes the processor run automatically."

One security note: a processor is **executable code run during the build**, capable of using the compiler process's file and network permissions. Therefore, only load trusted processors, pin versions, and restrict the processor path.

## 2. Three Processor Registration Mechanisms to Distinguish

### 2.1. Direct Specification via `-processor`

~~~bash
javac --release 17 \
  --class-path build/greeting-processor.jar \
  --processor-path build/greeting-processor.jar \
  -processor demo.GreetingProcessor \
  -d build/app-classes \
  app-src/demo/App.java
~~~

This is an **example command** assuming the files from the complete example in Section 5 have been created.

- `-processor demo.GreetingProcessor`: specifies the **fully qualified class name** of the processor to execute; pass a comma-separated list for multiple processors.
- `--processor-path build/greeting-processor.jar`: tells `javac` where to **load the processor implementation** (and its required dependencies).
- `--class-path build/greeting-processor.jar`: tells the application source where to find annotation `demo.GenerateGreeting` in this example. Both classpaths have **distinct roles**, even though this simple example packs both annotation and processor in one JAR.
- `--release 17` and `-d`: select the target Java version and class output directory; they do not toggle annotation processing.

When `-processor` is supplied, `javac` selects **only the named classes** rather than scanning all service descriptors to discover processors. This is the cleanest approach when you need strict control over the processor list.

### 2.2. Registration via `META-INF/services`

For processors packaged on the **classpath / processor path**, the service provider file must sit at the exact path inside the JAR:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

The UTF-8 file contains **one fully qualified processor class name per line**; for example:

~~~text
demo.GreetingProcessor
~~~

`javac` uses service discovery to locate processors when annotation processing is requested and the build does **not** specify an explicit list via `-processor`. This file must reside inside the **processor JAR**, not randomly in application source directories hoping `javac` finds it.

Example explicitly activating discovery:

~~~bash
javac --release 17 \
  --class-path build/greeting-processor.jar \
  --processor-path build/greeting-processor.jar \
  -proc:full \
  -d build/app-by-service \
  app-src/demo/App.java
~~~

`--processor-path` both restricts the search location and counts as a processing configuration option; `-proc:full` explicitly states the intent to **process annotations and compile**. Both flags are not always required simultaneously to enable processing, yet combining them makes intent explicit while learning and testing. **Listing a path alone does not select a specific processor:** within that processor path, any processor with a matching descriptor can be discovered. Include only vetted dependencies on that path.

**Bootstrap trap:** When compiling the source of `GreetingProcessor` itself for the first time, do not place the service descriptor on the processor compilation classpath before the processor class exists. Compile the processor class **first**, then add the descriptor to the class output directory and package the JAR. Otherwise you may encounter an error such as "Bad service configuration file ... Provider ... not found".

### 2.3. JPMS: `module-info.java` for a Named Processor Module

For an **explicit named module** providing a processor, declare the service via `provides ... with ...`:

~~~java
module demo.greeting.processor {
    requires java.compiler;
    provides javax.annotation.processing.Processor
        with demo.GreetingProcessor;
}
~~~

This is an **illustrative `module-info.java` snippet**, not a complete modular project. The module must contain `demo.GreetingProcessor` conforming to the processor contract. If the annotation API resides in the same module for consumers to use, consider exporting the annotation package or separating the annotation API into its own module.

Builds use `--processor-module-path` to specify the module path containing processors. This is separate from `--processor-path`; do not treat classpath service files as a requirement for named modules. For module providers, JPMS uses `provides`. Never replace `provides javax.annotation.processing.Processor` with `uses`: `uses` belongs to a module **consuming a service**, whereas `provides` belongs to a module supplying an implementation.

## 3. Enabling and Disabling Processing Under Current javac Policy

| Option | Behavior to Remember |
| --- | --- |
| `-proc:none` | Disable annotation processing; perform normal source compilation only |
| `-proc:only` | Run annotation processing, **skipping** normal class compilation after processing rounds |
| `-proc:full` | Run annotation processing **and** compilation; activates processing explicitly even without other processor flags |
| `-processor a.b.One,a.b.Two` | Select processors by name; avoids open-ended service discovery |
| `--processor-path PATH` | Set a separate classpath for locating processors; also counts as requesting processing |
| `--processor-module-path PATH` | Set module path for locating processors in named modules |
| `-Akey=value` | Pass option to processors; read via `processingEnv.getOptions()` |
| `--class-path PATH` | Application compile dependencies; **should not** be relied upon for discovering processors from incidental dependencies |

**JDK 23+ rule:** Without any enabling option, the default is effectively `-proc:none`. Prior to JDK 23, implicit discovery of processors on the classpath could happen silently; that is no longer a valid assumption for modern builds. `-proc:full` was introduced in JDK 21 and backported to supported JDK 17 updates, yet you should use a managed toolchain rather than assuming every old JDK 17 patch supports it.

Do not assume `-proc:full` means "run all processors safely." It only requests processing; without an explicit processor list or restricted path, `javac` may discover processors from a broad classpath unexpectedly. **Safer option:** declare explicit processors and a dedicated processor path, letting your build tool manage dependencies.

### When Using the `JavaCompiler` API Instead of CLI

Applications invoking the Java Compiler API follow the same `javac` processor rules. A clean pattern is creating a `CompilationTask` and supplying trusted processor instances directly **before** `call()`:

~~~java
JavaCompiler.CompilationTask task = compiler.getTask(
        null, fileManager, diagnostics, options, null, sourceFiles);
task.setProcessors(List.of(new GreetingProcessor()));
Boolean success = task.call();
~~~

This is a **snippet inside a method with variables and imports already declared**, not a standalone runnable file. `task.setProcessors(...)` lets the API supply processor instances directly instead of relying on service discovery. Processor classes and dependencies must still be loaded from trusted locations; each `CompilationTask` runs **once**. Never call `setProcessors` after `call` has started. For typical builds, letting Maven or Gradle configure the processor path is usually easier to govern and reproduce.

## 4. Contract of a Valid Processor

In modern Java implementations, a processor typically extends `AbstractProcessor`, declares supported annotations and source version, and implements `process(...)`.

- `@SupportedAnnotationTypes`: annotation name patterns handled by the processor, such as `"demo.GenerateGreeting"`. Processors can use `"*"` to inspect all annotations, though only when genuinely required.
- `@SupportedSourceVersion(SourceVersion.RELEASE_17)`: declares the syntax source level supported by the processor. When upgrading the Java source level, update this metadata or override `getSupportedSourceVersion()` appropriately to avoid unnecessary warnings.
- `process(Set<? extends TypeElement>, RoundEnvironment)`: invoked across **multiple rounds**. The processor inspects known elements and may create new sources/assets via `Filer`. New files enter the subsequent round.
- `RoundEnvironment.processingOver()`: signals that no normal discovery rounds remain; avoid creating files improperly at that stage. Never assume `process` runs only once.
- Returning `true` means the processor **claims** the handled annotations; `false` lets other processors continue handling them. This boolean does not signify compilation success.
- `Filer.createSourceFile(...)` and `JavaFileObject.openWriter()`: standard way to create new source files. Creating the same file name multiple times in one compilation typically throws `FilerException`.
- `Messager.printMessage(Diagnostic.Kind.ERROR, ...)`: reports structured errors rather than printing to console; errors fail the compilation task.
- Classpath service providers must be instantiable by `javac` via a **public no-arg constructor**. Processor classes are normally `public` and non-abstract.

Processors **execute at build time**; never put arbitrary external code on the processor path merely because it happens to be an application dependency.

## 5. Runnable Example on Java 17+: From Processor to Auto-Generated Output

The example contains an annotation `@GenerateGreeting`, a processor `GreetingProcessor`, and an application `App`. When the processor runs, it generates `demo.GeneratedGreeting`. `App` calls a method on the newly generated class within the same compilation invocation.

Directory structure:

~~~text
greeting-demo/
├── processor-src/
│   └── demo/
│       ├── GenerateGreeting.java
│       └── GreetingProcessor.java
└── app-src/
    └── demo/
        └── App.java
~~~

The `build/` directory and service descriptor are created by the commands below. Real projects often separate the annotation API and processor implementation into two artifacts, but this example bundles them into one JAR for easy execution without external repositories.

### 5.1. Annotation `processor-src/demo/GenerateGreeting.java`

~~~java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateGreeting {}
~~~

`RetentionPolicy.SOURCE` means the annotation is used only by source/processors and does not need to be retained in runtime bytecode.

### 5.2. Processor `processor-src/demo/GreetingProcessor.java`

~~~java
package demo;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GreetingProcessor extends AbstractProcessor {
    private boolean generated;

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (!generated && !round.processingOver()
                && !round.getElementsAnnotatedWith(GenerateGreeting.class).isEmpty()) {
            generated = true;
            try {
                JavaFileObject file = processingEnv.getFiler()
                        .createSourceFile("demo.GeneratedGreeting");
                try (Writer writer = file.openWriter()) {
                    writer.write("package demo; public final class GeneratedGreeting {"
                            + " public static String text() { return \"generated\"; } }");
                }
            } catch (IOException e) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR, e.getMessage());
            }
        }
        return true;
    }
}
~~~

Explanation:

- `@SupportedAnnotationTypes` matches the annotation in application source.
- `round.getElementsAnnotatedWith(GenerateGreeting.class)` determines whether any class bears the annotation in the current round.
- `generated` prevents rewriting `demo.GeneratedGreeting` in subsequent rounds. In real processors handling **multiple** classes or generated files, manage output names, originating elements, and per-compilation state carefully.
- `processingEnv.getFiler().createSourceFile(...)` hands the new source file to the compiler, **instead of writing files manually via `Files.writeString` outside the build output**.
- `Diagnostic.Kind.ERROR` reports failures if file creation fails, ensuring the build fails explicitly.

### 5.3. Application `app-src/demo/App.java`

~~~java
package demo;

@GenerateGreeting
public final class App {
    public static void main(String[] args) {
        System.out.println(GeneratedGreeting.text());
    }
}
~~~

`GeneratedGreeting` **does not exist in the initial source**. It is only created when the processor runs; thus, disabling processing or omitting the processor path causes compilation to fail due to the missing generated class.

### 5.4. Packaging the Processor and Registering the Service Descriptor

Run these commands in `greeting-demo` using a **Bash/POSIX shell** and JDK 17+. On PowerShell/Windows, create the directories/files with equivalent PowerShell commands and run the same `javac`/`jar` commands; use `;` instead of `:` as the classpath separator when running `java`.

~~~bash
mkdir -p build/processor-classes
javac --release 17 \
  -d build/processor-classes \
  processor-src/demo/GenerateGreeting.java \
  processor-src/demo/GreetingProcessor.java

mkdir -p build/processor-classes/META-INF/services
printf '%s\n' 'demo.GreetingProcessor' \
  > build/processor-classes/META-INF/services/javax.annotation.processing.Processor

jar --create --file build/greeting-processor.jar \
  -C build/processor-classes .
~~~

**Why this order?** First compile `GreetingProcessor` itself; next place the service descriptor listing its name into the output; finally package the JAR. This prevents `javac` from trying to look up a processor that has not yet been compiled during bootstrapping.

After this step, the JAR contains `demo/GenerateGreeting.class`, `demo/GreetingProcessor.class`, and the exact `META-INF/services/javax.annotation.processing.Processor` file.

### 5.5. Option A — Requesting a Specific Processor with `-processor`

~~~bash
mkdir -p build/app-classes

javac --release 17 \
  --class-path build/greeting-processor.jar \
  --processor-path build/greeting-processor.jar \
  -processor demo.GreetingProcessor \
  -d build/app-classes \
  app-src/demo/App.java

java -cp build/app-classes:build/greeting-processor.jar demo.App
~~~

Exact stdout:

~~~text
generated
~~~

On Windows, the run command becomes `java -cp "build/app-classes;build/greeting-processor.jar" demo.App`. With `-processor demo.GreetingProcessor`, `javac` selects the processor by its specified name; the service descriptor may exist in the JAR, yet **it is not why the processor was selected** in Option A.

### 5.6. Option B — Discovering via `META-INF/services`, Explicitly Enabled

~~~bash
mkdir -p build/app-by-service

javac --release 17 \
  --class-path build/greeting-processor.jar \
  --processor-path build/greeting-processor.jar \
  -proc:full \
  -d build/app-by-service \
  app-src/demo/App.java

java -cp build/app-by-service:build/greeting-processor.jar demo.App
~~~

Stdout is also:

~~~text
generated
~~~

This time `-processor` is omitted. `javac` inspects the processor path, reads the service descriptor, and instantiates `GreetingProcessor`. `-proc:full` explicitly requests annotation processing alongside compilation. Both Options A and B were verified on **OpenJDK 24 with `--release 17`**.

**Configuration-error experiment:** On JDK 23+, if you place the JAR only on `--class-path` without any processing-enabling option after clearing old outputs, the compiler will not generate `GeneratedGreeting`. The typical result is a `cannot find symbol` diagnostic for `GeneratedGreeting`. Never hardcode the full error text since wording can vary across versions, locales, and compilers.

## 6. Configuring Maven Correctly per Plugin Generation

In real builds, Maven or Gradle manages artifacts and processor paths. You must match the **correct Maven Compiler Plugin generation**; do not apply Maven 4 configuration directly to Maven 3 or vice versa.

### 6.1. Maven 3 + Maven Compiler Plugin 3.x

With Maven 3, use `annotationProcessorPaths` to separate processors from the application classpath. The `pom.xml` snippet below illustrates an **internally published artifact** at coordinates `demo:greeting-processor:1.0.0`; it is not an artifact on Maven Central:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.14.1</version>
      <configuration>
        <release>17</release>
        <annotationProcessorPaths>
          <path>
            <groupId>demo</groupId>
            <artifactId>greeting-processor</artifactId>
            <version>1.0.0</version>
          </path>
        </annotationProcessorPaths>
        <annotationProcessors>
          <annotationProcessor>demo.GreetingProcessor</annotationProcessor>
        </annotationProcessors>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

This is a **configuration snippet** that belongs inside a complete project POM, with the real processor artifact installed/published and the **annotation API** dependency declared for application sources when needed. `annotationProcessorPaths` remains **the valid pattern for plugin 3.x**—do not treat it as obsolete just because Maven 4 introduces a new mechanism. `annotationProcessors` restricts which processor classes are invoked, preventing discovery of unrelated implementations in the dependency graph.

### 6.2. Maven 4 + Maven Compiler Plugin 4.x

With Maven 4 and plugin 4.x, official documentation recommends dedicated processor dependency `type`s such as `classpath-processor` or `modular-processor`. Example for a **non-modular** processor:

~~~xml
<dependencies>
  <dependency>
    <groupId>demo</groupId>
    <artifactId>greeting-processor</artifactId>
    <version>1.0.0</version>
    <type>classpath-processor</type>
  </dependency>
</dependencies>
~~~

The coordinates `demo:greeting-processor:1.0.0` are **merely an example internal artifact**, not implying availability in public repositories. This snippet belongs in a Maven 4 project with Compiler Plugin 4.x configured appropriately. For named processor modules, use `modular-processor` and a `module-info.java` containing `provides`.

Do not carry `annotationProcessorPaths` from plugin 3.x into plugin 4.x as a long-term pattern: plugin 4.x documentation has **deprecated** that approach in favor of processor dependency types. Also do not rely solely on `<proc>full</proc>`: doing so can trigger discovery of processors incidentally present on the classpath. Declare approved **processor dependencies** and configure paths explicitly.

## 7. Gradle: Use `annotationProcessor` Instead of Relying on Compile Classpath

In Gradle's Java plugin, `annotationProcessor` is the dedicated dependency configuration for a source set's processor path; placing a dependency in `implementation` or `compileOnly` alone **does not** execute it as a processor. Gradle separates the processor path from the compile classpath for reproducible and controlled builds.

Example in **`build.gradle.kts`** for a Gradle multi-project application, assuming a `:processor` project builds a JAR similar to Section 5:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    compileOnly(project(":processor"))
    annotationProcessor(project(":processor"))
}
~~~

Here `compileOnly` exposes `demo.GenerateGreeting` to the consumer, while `annotationProcessor` puts the implementation and descriptor onto the processor path. Because the demo packs both annotation API and processor into one JAR, the same project appears in both scopes. Production architectures typically split them into:

- An **annotation API** module containing only annotations, placed on the compile classpath (`compileOnly` or `implementation` depending on runtime retention/contract).
- A **processor** module containing the implementation and service registration, placed in `annotationProcessor`.
- If test sources use the processor, configure `testAnnotationProcessor` separately; never assume main's `annotationProcessor` applies automatically to test compilation.

When a processor provides a valid service descriptor, Gradle places the processor dependency on the annotation processor path; you can add `-processor` compiler args if you want to restrict execution further. Never add `-proc:full` to scan the entire compile classpath as a workaround.

If a processor supports Gradle incremental annotation processing, it must declare and obey Gradle's incremental contracts (isolating/aggregating, originating elements, `Filer`, etc.). **Successfully registering a processor does not automatically make it incremental.**

## 8. Output Placement, Build Verification, and Troubleshooting

### Generated Source and Class Output

Processors use `Filer` to create sources; the compiler processes new files across **annotation processing rounds**. `javac -s path` specifies where **generated source files** are written, while `-d path` specifies where compiled classes go. Build tools typically manage both directories, so never write files directly outside build-tool-tracked outputs.

Verification example:

~~~bash
mkdir -p build/generated-sources build/classes

javac --release 17 \
  --class-path build/greeting-processor.jar \
  --processor-path build/greeting-processor.jar \
  -processor demo.GreetingProcessor \
  -s build/generated-sources \
  -d build/classes \
  app-src/demo/App.java
~~~

After successful compilation, verify generated source `build/generated-sources/demo/GeneratedGreeting.java` and class `build/classes/demo/GeneratedGreeting.class`. This is the result for this specific example, not a guarantee that every processor outputs the same path or name.

### When the Processor Does Not Run

Common symptoms: source referencing an expected generated type fails with "cannot find symbol", or generated source files do not appear after a **clean build**.

Troubleshooting checklist:

1. Are the compiler JDK and `--release` target established? With `@SupportedSourceVersion(RELEASE_17)`, compile targeting source level 17 as shown.
2. Does the build **explicitly request processing** (`-processor`, `--processor-path`, `--processor-module-path`, `-proc:full`, or the build tool's processor configuration)?
3. Is the processor artifact on the **processor path**, or only on the compile/runtime classpath?
4. For classpath discovery: does the JAR contain `META-INF/services/javax.annotation.processing.Processor` with the exact implementation class name?
5. For named modules: does `module-info.java` declare `provides javax.annotation.processing.Processor with ...` and sit on the processor module path?
6. Is the processor class `public`, instantiable, matching the annotation type, and declaring a compatible source version?
7. Was the processor disabled by `-proc:none`, or excluded by `-processor` naming another implementation?
8. Is there a wrong package, binary name, source output path, duplicate file creation, or `FilerException`?
9. Could stale build/IDE caches be showing old generated output? Verify with a clean build and real compiler arguments rather than trusting IDE caches.
10. Are the processor and its transitive dependencies trusted, version-pinned, and compatible with the active JDK?

You can use `javac` diagnostic flags such as `-XprintRounds` and `-XprintProcessorInfo` when investigating processor selection and rounds; treat this logging output as diagnostic aid rather than a stable API for unit-test string matching across JDKs.

### When the Processor Emits Errors

A processor can emit `Diagnostic.Kind.ERROR` via `Messager`. `CompilationTask.call()` then fails; on the CLI, `javac` exits non-zero. Distinguish source/processor errors from processor path issues or service provider loading failures. Because processors execute during the build, exceptions or filesystem issues may not look like ordinary Java syntax errors.

## 9. Security and Reproducibility

- **Processors are executable build-time code.** Never load untrusted processors inside a JVM holding sensitive credentials under the assumption that project application code "hasn't run yet."
- **Separate the processor path from compile/runtime classpaths.** Restrict permitted implementations, pin versions, and audit transitive dependencies instead of performing broad discovery over a large classpath.
- **Never forward untrusted external compiler options verbatim.** Flags like `-processor`, `--processor-path`, and `-Xplugin` cause `javac` to load and run arbitrary code.
- **Configure processing intentionally.** Never pass `-proc:full` alone merely to recreate legacy JDK implicit classpath scanning in new builds.
- **Publish outputs only when the entire build succeeds.** On processing failure, generated or class directories may contain partial or stale artifacts; use clean/isolated outputs and handle failed artifacts properly.
- **Keep processors deterministic whenever possible.** Write outputs via `Filer`, avoid environment- or time-dependent values, and declare inputs accurately if the build tool relies on them for safe caching and incremental builds.

Annotation processing is not a sandbox: if you must build untrusted code or run external processors, isolate the worker/process using OS permissions, resource limits, and filesystem/network restrictions.

## 10. Self-Check

1. **On JDK 23+, if source contains an annotation but no processor flags are passed, does `javac` automatically run a processor from the classpath?** Not by default; processing must be enabled explicitly.
2. **Where does the service descriptor go?** Inside the processor JAR at `META-INF/services/javax.annotation.processing.Processor`, one fully qualified processor class name per line.
3. **What is the difference between `-processor` and service discovery?** `-processor` names exact processors to run; service discovery locates implementations registered on the processor search path.
4. **How does `-proc:only` differ from `-proc:full`?** Processing only vs. processing plus compilation.
5. **Why did the demo put the same JAR on both `--class-path` and `--processor-path`?** It bundled the annotation API and implementation together; production builds should separate the two artifacts as needed.
6. **In Maven 4 plugin 4.x, should you prefer `annotationProcessorPaths` or processor dependency types?** Prefer `classpath-processor`/`modular-processor` per plugin 4.x documentation; 3.x configuration remains valid for Maven 3.
7. **In Gradle, does declaring `implementation(project(":processor"))` alone run the processor?** No; configure `annotationProcessor` separately.
8. **How many rounds can a processor run?** Multiple rounds; generated sources can trigger subsequent rounds. Never assume `process` runs only once.
9. **Should you allow processors to be discovered from any classpath entry by merely adding `-proc:full`?** No; allow only approved dependencies/paths and vetted processors.
10. **Can a service descriptor be replaced by JPMS `provides`?** Yes, for explicit named processor modules, paired with the processor module path and appropriate descriptor.

## 11. Current References

- [OpenJDK — current javac documentation](https://github.com/openjdk/jdk/blob/master/src/jdk.compiler/share/man/javac.md): annotation processing, `-processor`, `--processor-path`, `--processor-module-path`, `-proc`.
- [Inside Java — JDK 23 default annotation processing policy change](https://inside.java/2024/06/18/quality-heads-up/): rationale and migration path to opt-in.
- [Java SE 25 — Processor](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/Processor.html), [AbstractProcessor](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html), [Filer](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/Filer.html): implementation contract, rounds, file creation.
- [Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): Maven 3 and Maven 4 configuration.
- [Maven Compiler Plugin 3.x — compile goal](https://maven.apache.org/plugins/maven-compiler-plugin-3.14.1/compile-mojo.html): `annotationProcessorPaths` and `annotationProcessors` for plugin 3.x.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `annotationProcessor` dependency configuration and incremental processing.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): separating compile classpath and processor path.

**Remember:** "**Registration**" determines which implementations can be located; "**enabling processing**" determines whether and how the compiler runs processors; and "**restricting the processor path and list**" determines whether your build stays under control. On JDK 23+, configure explicitly and consistently across CLI, Maven, and Gradle rather than relying on legacy implicit discovery.
