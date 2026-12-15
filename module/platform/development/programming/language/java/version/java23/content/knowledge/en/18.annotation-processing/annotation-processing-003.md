# Selecting a specific processor and processor path

`javac` supports annotation processing directly during compilation. When you need to run a specific processor, you must determine two independent things: **which processor is run** and **where javac finds the processor along with its dependencies**. JDK 27 provides three primary options:

- `-processor`: specifies the class names implementing `javax.annotation.processing.Processor`.
- `--processor-path`: specifies the class path containing the processor and its non-modular dependency libraries.
- `--processor-module-path`: specifies the module path containing processors packaged as named modules.

Starting in **JDK 23**, `javac` no longer automatically runs annotation processors merely because a processor is found on the class path. Explicit annotation processing configuration is required. This is an important security change because a processor is Java code executed directly inside the compiler process. This article uses `javac` syntax and behavior on JDK 27; it does not rely on the implicit behavior of older JDKs.

## 1. Distinguishing processor, processor path, and module path

An annotation processor is a class implementing `Processor` (usually extending `AbstractProcessor`). The processor runs in the **runtime environment of javac** to analyze elements of the source code being compiled and can generate new source files, class files, or resources.

There are three concepts to keep separate:

| Concept | Question to answer | Example |
|---|---|---|
| Processor name | Which implementation class needs to run? | `com.acme.codegen.EntityProcessor` |
| Processor path | Where are processor classes and dependencies located? | `build/processor-libs/` |
| Processor module path | Where are named modules providing processors located? | `build/processor-modules/` |

Selection diagram:

~~~mermaid
flowchart TD
    A["Select annotation processor"] --> B{"How is the processor packaged?"}
    B -->|"Non-modular JAR/classes"| C["--processor-path"]
    B -->|"Named module"| D["--processor-module-path"]
    C --> E{"Which processor to run?"}
    D --> E
    E -->|"Specify explicitly"| F["-processor FQCN"]
    E -->|"Discover via service metadata"| G["Service discovery"]
    F --> H["Annotation processing"]
    G --> H
~~~

Do not confuse `--processor-path` with `--class-path` or `--module-path`:

- `--class-path` / `-cp` primarily provides classes and dependencies of the **application source code being compiled**. If no processor path is specified, javac also looks for processors on this class path.
- `--processor-path` provides classes and dependencies of the **processor running inside the compiler**.
- `--module-path` provides modules of the **application source code being compiled**.
- `--processor-module-path` provides named modules of the **processor running inside the compiler**.

When a processor needs dependency libraries, place those libraries on the appropriate processor path or processor module path. A processor's dependencies do not automatically become dependencies of the application source code.

## 2. Specifying a processor with `-processor`

Syntax:

~~~shell
javac -processor class1[,class2,class3...] source-files
~~~

The value is the **fully qualified class name** of the processor implementation class, which is case-sensitive. Multiple classes can be specified separated by commas:

~~~shell
javac -processor com.acme.codegen.EntityProcessor,com.acme.codegen.MapperProcessor src/main/java/com/acme/App.java
~~~

When `-processor` is present, javac skips choosing processors via default discovery and runs only the named processors. Depending on where the processor is placed:

- If using a class-based processor path, javac loads the class by the specified name from the processor class loader.
- If using a processor module path, javac locates service providers in the configured modules and selects the provider whose implementation class name matches the specified name.

For example, with a processor module path, `-processor` still takes `com.acme.codegen.EntityProcessor`; it **does not take a module name** such as `com.acme.processor`. The module name identifies the module on the module path and declares the service provider in `module-info.java`.

### Processor name and module name are different

Suppose a processor has:

- Module name: `com.acme.processor`.
- Processor class: `com.acme.codegen.EntityProcessor`.

Correct configuration when using the module path:

~~~shell
javac --processor-module-path build/processor-modules ^
      -processor com.acme.codegen.EntityProcessor ^
      -d build/classes src/main/java/com/acme/App.java
~~~

Do not write:

~~~shell
javac --processor-module-path build/processor-modules ^
      -processor com.acme.processor ^
      -d build/classes src/main/java/com/acme/App.java
~~~

This command is wrong because `com.acme.processor` is a module name, not an implementation class name. There is also no `module-name/class-name` syntax for the value of `-processor`.

If multiple modules on the processor module path provide processor classes with the same fully qualified class name, selection via `-processor` does not provide a separate module filter. Design processors with unique implementation class names to avoid ambiguity.

## 3. Using `--processor-path` for processors on the class path

Use `--processor-path` when the processor is packaged as classes/JARs on a class path, not as a named module.

Standard syntax:

~~~shell
javac --processor-path path source-files
~~~

The single-dash alias is still supported:

~~~shell
javac -processorpath path source-files
~~~

Prefer the long form `--processor-path` in new configurations to clearly distinguish it from other class path options.

Example:

~~~shell
javac --processor-path "tools/entity-processor.jar;tools/processor-runtime.jar" ^
      -processor com.acme.codegen.EntityProcessor ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

In this Windows Command Prompt example:

- `tools/entity-processor.jar` contains the processor class.
- `tools/processor-runtime.jar` contains dependencies the processor needs at runtime.
- `-processor com.acme.codegen.EntityProcessor` selects the exact processor.
- `-d build/classes` is where the compiler places generated class files.

On Windows, elements in a path list are separated by semicolons `;`. On Linux and macOS, use colons `:`. Paths containing spaces must be quoted according to the shell in use.

### When `--processor-path` is not specified

If `--processor-path` is absent **and `--processor-module-path` is also not configured**, javac searches for processors on the user class path. The user class path is the value of `--class-path` / `-cp`, the `CLASSPATH` environment variable, or the current directory if unconfigured.

That means an application dependency added to `-cp` can simultaneously become a processor discovery source if annotation processing is requested. For controllable builds, separate the processor and its dependencies onto a dedicated processor path:

~~~shell
javac --class-path "lib/application-api.jar" ^
      --processor-path "tools/entity-processor.jar;tools/processor-runtime.jar" ^
      -processor com.acme.codegen.EntityProcessor ^
      -d build/classes src/main/java/com/acme/App.java
~~~

Here the class path serves the types referenced by `App.java`; the processor path serves the runtime of `EntityProcessor`.

### Discovery on the class path

If `-processor` is not specified, javac can automatically discover processors via the service provider configuration file:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

This file resides inside the processor JAR or the root directory of the class path and contains the fully qualified name of each implementation class, one name per line:

~~~text
com.acme.codegen.EntityProcessor
com.acme.codegen.MapperProcessor
~~~

When using service discovery, you do not need to list each class with `-processor`; javac loads the providers declared on the processor path. If you want to run only a subset, use `-processor` to explicitly name the implementation classes to run.

If a processor is explicitly selected with `-processor` on the class path, javac loads the class by name from the processor class loader; the service file is not needed solely to locate the named class. However, if you want to support automatic discovery, the JAR must still package the service file in the proper location.

## 4. Using `--processor-module-path` for named modules

If the processor and its dependencies are packaged as named modules, use:

~~~shell
javac --processor-module-path path source-files
~~~

This path can contain modular JARs or directories of compiled modules. The processor module must declare the service provider in `module-info.java`.

Example structure:

~~~text
processor-src/
└── com.acme.processor/
    ├── module-info.java
    └── com/
        └── acme/
            └── codegen/
                └── EntityProcessor.java
~~~

`module-info.java`:

~~~java
module com.acme.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
        with com.acme.codegen.EntityProcessor;
}
~~~

`EntityProcessor.java` is a public implementation class with a public no-argument constructor so tools can instantiate it:

~~~java
package com.acme.codegen;

import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.TypeElement;
import java.util.Set;

public final class EntityProcessor extends AbstractProcessor {

    public EntityProcessor() {
    }

    @Override
    public Set<String> getSupportedAnnotationTypes() {
        return Set.of("com.acme.annotation.Entity");
    }

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {
        // Analyze elements and generate sources/resources if needed.
        return true;
    }
}
~~~

Compile the processor module using the module source path structure:

~~~shell
javac --module-source-path processor-src ^
      -d build/processor-modules ^
      -m com.acme.processor
~~~

Then use the module path when compiling the application:

~~~shell
javac --processor-module-path build/processor-modules ^
      -processor com.acme.codegen.EntityProcessor ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

The module name `com.acme.processor` comes from the module declaration and is located in `build/processor-modules`. The name after `-processor` remains `com.acme.codegen.EntityProcessor`.

### Discovery on the module path

With named modules, the service provider is declared with the directive:

~~~java
provides javax.annotation.processing.Processor
    with com.acme.codegen.EntityProcessor;
~~~

Javac uses service loading on the processor module path to find implementations of `javax.annotation.processing.Processor`. Therefore:

- The module must be placed on `--processor-module-path`.
- The module descriptor must declare `provides` for the service `javax.annotation.processing.Processor`.
- The processor class must satisfy the `Processor` contract, including a public no-argument constructor.
- Dependency modules that the processor needs at runtime must also be present on the corresponding module path.

Do not use `META-INF/services/javax.annotation.processing.Processor` as the primary configuration for a named module that has an explicit module descriptor. For named modules, use `provides ... with ...` in `module-info.java`.

## 5. How do `-processor` and processor discovery work together?

There are two strategies:

| Strategy | Option | How processors are chosen |
|---|---|---|
| Explicit selection | `-processor A,B` | Runs the named implementation classes |
| Service discovery | Omit `-processor`; configure path | Finds registered service providers on the path |

With a class path, service discovery reads `META-INF/services/javax.annotation.processing.Processor`. With a module path, service discovery relies on the module descriptor's `provides` directive.

When using `-processor` together with `--processor-module-path`, javac still searches for service providers on the module path and then filters by implementation class name. Therefore, the `provides` directive in the module descriptor still needs to be present.

### Processor name differs from the annotations the processor supports

There are two kinds of names that are frequently confused:

1. **Processor implementation name:** the class name passed to `-processor`, for example `com.acme.codegen.EntityProcessor`.
2. **Supported annotation type name:** the annotation interface name that the processor declares in `@SupportedAnnotationTypes` or `getSupportedAnnotationTypes()`, for example `com.acme.annotation.Entity`.

In a modular environment, a supported annotation type can be written with a module prefix to distinguish annotations with the same name located in different modules:

~~~java
@SupportedAnnotationTypes({
    "com.acme.model/com.acme.annotation.Entity"
})
~~~

The module prefix in a supported annotation type string has the form `module.name/fully.qualified.Annotation`. This is how a processor restricts the annotations it handles; it is not syntax for selecting a processor module in `-processor`.

## 6. Annotation processing behavior starting in JDK 23

Before JDK 23, javac could automatically scan the class path and run discovered processors even when the user did not pass any annotation processing options. Starting in JDK 23, that implicit behavior was disabled.

On JDK 27, annotation processing is requested when at least one explicit configuration is present, such as:

- `-processor`.
- `--processor-path`.
- `--processor-module-path`.
- `-proc:full`.
- `-proc:only`.

Without such configuration, annotation processing does not run automatically. `-proc:none` actively disables annotation processing even when processors are present on the path.

### `-proc` values

| Option | Behavior |
|---|---|
| `-proc:none` | Normal compilation, do not run processors |
| `-proc:only` | Run annotation processing only, do not subsequently compile original and generated sources |
| `-proc:full` | Run annotation processing and then compile original and generated sources |

If `-processor`, `--processor-path`, or `--processor-module-path` is present, javac already has an explicit configuration to run annotation processing and proceeds with full compilation unless `-proc:only` is chosen. `-proc:full` can be used to make the intent explicit in build scripts.

Example running only the processor to inspect source generation:

~~~shell
javac --processor-path tools/entity-processor.jar ^
      -processor com.acme.codegen.EntityProcessor ^
      -proc:only ^
      -s build/generated-sources ^
      src/main/java/com/acme/App.java
~~~

Example running the processor and compiling the result:

~~~shell
javac --processor-path tools/entity-processor.jar ^
      -processor com.acme.codegen.EntityProcessor ^
      -proc:full ^
      -s build/generated-sources ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

Do not rely on JDK 21/22 defaults or legacy examples to assume annotation processing will run automatically on JDK 27. Explicit processor configuration makes builds reproducible and reduces the risk of unintended processor execution.

## 7. Passing custom options to a processor

The `-A` option passes a key/value pair to the annotation processor. Javac does not interpret the contents of this option; the processor reads it via `ProcessingEnvironment.getOptions()`.

Example:

~~~shell
javac --processor-path tools/entity-processor.jar ^
      -processor com.acme.codegen.EntityProcessor ^
      -Aentity.package=com.acme.generated ^
      -Aentity.nullability=explicit ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

The processor reads the value:

~~~java
String packageName = processingEnv.getOptions()
        .getOrDefault("entity.package", "generated");
~~~

A processor should declare the keys it supports via `getSupportedOptions()` or `@SupportedOptions`. Option names must be dot-separated sequences of identifiers, for example `entity.package`.

Do not confuse `-A` with compiler options. `-A` is for processors; options such as `-d`, `-s`, `--class-path`, and `--module-path` are handled by javac.

## 8. Runtime environment and compilation environment

An annotation processor executes in javac's runtime environment, but analyzes sources/types in the compilation environment. These two environments are related but not identical.

| Component | Used for |
|---|---|
| Processor path / processor module path | Classes and dependencies that the processor needs in order to run |
| Class path / module path | Types and libraries that the source being compiled needs to reference |
| `-J<option>` | Passes an option to the JVM running javac, not for selecting processors |

For example, if a processor uses the `processor-runtime.jar` library, that library must be on the processor path. If the application source also references an `application-api.jar` library, that library must be on the compilation class path or module path.

If a processor needs extra configuration for the JVM running javac, runtime options can be passed with the `-J` prefix. Do not use `-J` in place of `--processor-path` or `--processor-module-path`.

## 9. Workflow for selecting processors in a project

You can use the following sequence to configure a clear build:

1. **Identify the artifact:** is the processor classes/JAR on the class path or a named module?
2. **Identify the implementation class:** record the fully qualified class name implementing `Processor`.
3. **List runtime dependencies:** ensure every library the processor needs is on the corresponding processor path.
4. **Choose the discovery mechanism:** use `-processor` if you want to run an exact set of classes; use service discovery if you want to run registered providers.
5. **Check metadata:** class path requires a service file for discovery; named modules require `provides javax.annotation.processing.Processor with ...`.
6. **Enable processing explicitly:** use one of the processor/path options or `-proc:full`/`-proc:only`.
7. **Choose outputs:** use `-s` for generated sources and `-d` for class files.
8. **Place application dependencies on the compilation path:** the processor path does not replace the source's class path/module path.
9. **Verify a clean build:** delete old outputs, rerun the compiler, and confirm the processor is invoked intentionally and accurately.

Recommended classpath configuration example when you only want to run one processor:

~~~shell
javac --class-path "lib/application-api.jar" ^
      --processor-path "tools/entity-processor.jar;tools/processor-runtime.jar" ^
      -processor com.acme.codegen.EntityProcessor ^
      -proc:full ^
      -Aentity.package=com.acme.generated ^
      -s build/generated-sources ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

Module path configuration example:

~~~shell
javac --module-path build/application-modules ^
      --processor-module-path build/processor-modules ^
      -processor com.acme.codegen.EntityProcessor ^
      -proc:full ^
      -s build/generated-sources ^
      -d build/classes ^
      --module-source-path app-src ^
      -m com.acme.app
~~~

The second example assumes `app-src/com.acme.app/` contains the sources of the application module `com.acme.app`, the processor modules have declared `provides` for the proper service, and the processor's dependencies are already on the processor module path. The `--module-path` is the application's module dependencies; `--processor-module-path` is the modules running inside the compiler.

## 10. Common configuration errors

- **Using a module name after `-processor`:** the option requires an implementation class name, not a module name.
- **Using `--module-path` to locate processors:** use `--processor-module-path` for processor modules.
- **Placing a processor on the class path but forgetting the service file:** service discovery cannot locate providers if `META-INF/services/javax.annotation.processing.Processor` is missing. If selected explicitly via `-processor`, the class must be loadable from the processor class loader.
- **Packaging a named module without `provides`:** the service loader has no provider to discover.
- **Only adding the processor JAR to `-cp` and expecting it to run automatically on JDK 27:** starting in JDK 23, explicit annotation processing configuration is required.
- **Missing processor dependencies:** the compiler may find the implementation class but fail during instantiation or execution due to missing runtime libraries.
- **Confusing the processor path with the compilation path:** processor dependencies and application dependencies belong to two different environments.
- **Using `-proc:none` while expecting processors to run:** this option actively disables annotation processing.
- **Using `-proc:only` while expecting application class files:** this mode only processes annotations and does not perform the subsequent compile step.
- **Misusing a module prefix in `@SupportedAnnotationTypes`:** the module prefix restricts annotation types; it does not select a processor implementation.

## 11. Checklist for reviewing javac configuration

- [ ] Determine whether the processor is classes/JAR on the class path or a named module.
- [ ] Write the exact fully qualified implementation class name for `-processor`.
- [ ] Use `--processor-path` for classpath processors and non-modular dependencies.
- [ ] Use `--processor-module-path` for named processor modules.
- [ ] For classpath discovery, check `META-INF/services/javax.annotation.processing.Processor`.
- [ ] For module discovery, check the `provides javax.annotation.processing.Processor with ...` directive.
- [ ] Explicitly choose an explicit processor list or service discovery.
- [ ] Include explicit annotation processing configuration on JDK 23 and later.
- [ ] Choose the right `-proc:full`, `-proc:only`, or `-proc:none` option.
- [ ] Place application dependencies on the class path/module path and processor dependencies on the corresponding processor path/module path.
- [ ] Verify `-A` options and `-s`/`-d` outputs.
- [ ] Do not rely on pre-JDK 23 implicit discovery behavior.

## References

- [The javac Command — Java SE 27, Standard Options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [The javac Command — Java SE 27, Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Processor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [AbstractProcessor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html)
- [ProcessingEnvironment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html)
- [JDK 23 Release Notes — Annotation processing in javac disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [Inside.java — JDK 23 changes default annotation processing policy](https://inside.java/2024/06/18/quality-outreach-heads-up/)
- [JDK Compiler source — JavacProcessingEnvironment](https://github.com/openjdk/jdk/blob/master/src/jdk.compiler/share/classes/com/sun/tools/javac/processing/JavacProcessingEnvironment.java)
