# Annotation Processors and Module Elements (Java 9+)

## Objectives

**Annotation processing** allows Java compiler tools to inspect declarations, read annotations, report errors/warnings, and generate source code or resources **directly during compilation**. Since Java 9, the language model has been extended to understand the Java Platform Module System (JPMS): a module becomes a **program element** with metadata, annotations, and directives such as `requires`, `exports`, `opens`, `uses`, and `provides`.

This lesson guides you through using **currently supported** APIs in `java.compiler`: `javax.annotation.processing`, `javax.lang.model`, and `javax.tools`. Examples run on Java 17 and above, while also explaining a key change introduced in JDK 23: **annotation processing must be configured explicitly**.

After this lesson, you will be able to:

- Understand the lifecycle of `Processor`, `ProcessingEnvironment`, and `RoundEnvironment`, and run processors via `javac` or the embedded compiler API.
- Distinguish `ModuleElement` (compile-time module model) from `java.lang.Module` (runtime module).
- Read module names, module annotations, directives, and the module owning a `TypeElement`.
- Configure the processor path properly when compiling modules; avoid confusing `--module-path` with `--processor-module-path`.
- Verify a standalone annotation processor example, know when `ModuleElement` may not exist, and handle multiple processing rounds.
- Use `Filer` safely in multi-module environments without overwriting inputs or creating duplicate files.

## 1. When Does an Annotation Processor Run?

Simplified flow:

```text
.java / module-info.java / package-info.java
                |
                v
     javac parses declarations
                |
                v
 Processor is initialized (init)
                |
                v
   process(round 1), Element model
                |
         generate sources if needed
                |
                v
   process(round 2, ...) [possibly]
                |
                v
       final round: processingOver=true
                |
                v
       javac continues compilation
       (unless -proc:only is used)
```

A processor operates on the **declaration model** provided by the compiler: `TypeElement`, `ExecutableElement`, `VariableElement`, `PackageElement`, `ModuleElement`, `AnnotationMirror`, and `TypeMirror`. This is a compile-time model; **you do not need to load application classes via reflection**.

| Component | Purpose |
| --- | --- |
| `Processor` | Processor interface; typical implementations extend `AbstractProcessor` |
| `ProcessingEnvironment` | Provides `Elements`, `Types`, `Filer`, `Messager`, and processor options |
| `RoundEnvironment` | Reports root elements/annotations present in the current round, error status, and final round |
| `Elements` | Finds modules, packages, types, annotation values, and relationships between elements |
| `Types` | Checks types, assignability, subtypes, and manipulates `TypeMirror` |
| `Filer` | Creates new source, class, or resource files in compiler-managed output locations |
| `Messager` | Emits NOTE/WARNING/ERROR diagnostics attached to elements when appropriate |
| `SourceVersion` | Compatibility with supported Java language versions |

Important distinction: an annotation processor is typically compiled and executed **in the tooling environment**, not inside the application module being compiled. It has its own dependencies and processor path.

### 1.1. Processing Rounds

`AbstractProcessor.process(Set<? extends TypeElement>, RoundEnvironment)` may be invoked multiple times:

1. The compiler discovers and initializes the processor once per compilation run.
2. Each round provides root elements and the set of annotation types relevant to that round.
3. If the processor generates sources/classes via `Filer`, the compiler may start a subsequent round to process the newly generated files.
4. Finally, the processor is called with `roundEnv.processingOver() == true`. In the final round, do not generate new sources expecting another round.
5. Returning `true` from `process(...)` means the processor **claims** the annotation types it was asked to handle; `false` means it does not claim them. This boolean does not indicate compilation success or failure.

In code-generating processors, track already-generated files so `Filer.createSourceFile` is not called twice for the same file. In metadata-only inspection processors, use a flag such as `emitted` to avoid emitting duplicate messages across rounds.

## 2. `ModuleElement`: A Module Is Also a Program Element

Java 9 added `javax.lang.model.element.ModuleElement`, representing a **module** in the declaration model. Modules may originate from `module-info.java`, an automatic module model, or an unnamed module (depending on the environment).

| API | Meaning |
| --- | --- |
| `module.getKind()` | `ElementKind.MODULE` |
| `module.getQualifiedName()` | Full name of a named module, e.g., `demo.module` |
| `module.getSimpleName()` | Simple name of the module in the element model |
| `module.isUnnamed()` | Whether it is an unnamed module |
| `module.isOpen()` | Whether it is an `open module` |
| `module.getDirectives()` | Modeled module directives |
| `module.getEnclosedElements()` | Packages contained in the module |
| `module.getEnclosingElement()` | Returns `null`: a module is not enclosed by another element |
| `module.getAnnotationMirrors()` | Annotations present on the module declaration, if any |
| `module.asType()` | Pseudo-type representing the module in the type model; not a runtime class |

Point to distinguish: `module.getEnclosedElements()` returns **packages**, not a direct flat list of all classes inside the module. To look up a specific type, use `Elements.getTypeElement(module, qualifiedTypeName)`.

### 2.1. Obtaining `ModuleElement` via `Elements`

Inside a processor with `processingEnv`:

```java
Elements elements = processingEnv.getElementUtils();

ModuleElement module = elements.getModuleElement("demo.module");
if (module == null) {
    // Module is not present in the current processing environment.
    return false;
}

TypeElement service =
        elements.getTypeElement(module, "demo.api.Greeter");
if (service != null) {
    ModuleElement owner = elements.getModuleOf(service);
    // owner is the module of demo.api.Greeter.
}
```

This is a **code snippet inside `process`**, requiring imports for `javax.lang.model.util.Elements` and `javax.lang.model.element.*`; it is not a standalone Java program.

Key module-aware methods on `Elements` (since Java 9):

- `getModuleElement(CharSequence name)`: finds a module by name; empty string represents the unnamed module; may return `null`.
- `getAllModuleElements()`: returns the set of modules **known in the current processing environment**; not always every module on disk.
- `getModuleOf(Element element)`: returns the module owning an element; may return `null` in a non-modular environment.
- `getTypeElement(ModuleElement module, CharSequence name)`: finds a type within the specified module, avoiding ambiguity when multiple modules share class names.
- `getPackageElement(ModuleElement module, CharSequence name)`: finds a package within the specified module.
- `isAutomaticModule(ModuleElement module)`: checks for an automatic module via the model utility.

Always check for `null` instead of assuming every processor runs in a named module context. When compiling classpath code, the model may use an unnamed module; when configured for a source version without modules, some module-aware APIs do not apply.

### 2.2. `ModuleElement` vs. `java.lang.Module`

| `javax.lang.model.element.ModuleElement` | `java.lang.Module` |
| --- | --- |
| Exists in compiler/annotation processing API (`java.compiler`) | Exists in runtime API (`java.base`) |
| Models declarations and directives being processed by the compiler | Describes a module already defined in the JVM/module layer |
| Uses `getDirectives`, `getAnnotationMirrors`, `Elements.getModuleOf` | Uses `Class.getModule`, `Module.getName`, `Module.canRead`, etc. |
| Can represent a module whose `.class` files do not exist yet | Bound to a module present at runtime |
| Does not require loading source classes into the JVM | Is a runtime object capable of checking readability, exports, opens |

**Do not use reflection to read application classes currently being compiled** inside a processor; those sources may not have `.class` files yet or a different version may exist on the processor classpath.

## 3. Directives in `module-info.java`

Example module declaration:

```java
module inventory.core {
    requires java.logging;
    requires transitive java.sql;
    exports inventory.api;
    opens inventory.model to inventory.mapper;
    uses inventory.spi.Codec;
    provides inventory.spi.Codec with inventory.impl.JsonCodec;
}
```

This is a **syntax illustration**, not a standalone compilable module because the referenced packages/types/modules must exist. A `ModuleElement` provides `ModuleElement.Directive` instances with `getKind()`:

| DirectiveKind | Source Form | API for Details |
| --- | --- | --- |
| `REQUIRES` | `requires M;`, `requires transitive M;`, `requires static M;` | `RequiresDirective.getDependency()`, `isTransitive()`, `isStatic()` |
| `EXPORTS` | `exports p;` or `exports p to m;` | `ExportsDirective.getPackage()`, `getTargetModules()` |
| `OPENS` | `opens p;` or `opens p to m;` | `OpensDirective.getPackage()`, `getTargetModules()` |
| `USES` | `uses p.Service;` | `UsesDirective.getService()` |
| `PROVIDES` | `provides p.Service with p.Impl;` | `ProvidesDirective.getService()`, `getImplementations()` |

For example:

```java
for (ModuleElement.Directive directive : module.getDirectives()) {
    switch (directive.getKind()) {
        case REQUIRES -> {
            var req = (ModuleElement.RequiresDirective) directive;
            System.out.println(req.getDependency().getQualifiedName());
        }
        case EXPORTS -> {
            var exp = (ModuleElement.ExportsDirective) directive;
            System.out.println(exp.getPackage().getQualifiedName());
        }
        default -> { /* Other directives handled as needed. */ }
    }
}
```

This snippet assumes `module` is an existing `ModuleElement`. `getTargetModules() == null` for an **unqualified** export/open; when a target list is present, it is a qualified export/open. Directives may include compiler-synthesized information (such as an implicit required dependency), so do not assume the count or list always matches the exact lines written by the author. `Elements.getOrigin(module, directive)` helps distinguish origin when supported by the environment, though compiled class files may not retain enough metadata to determine every directive's explicitness.

Directives belong to a **module declaration**, not an annotation type. Use the annotation model APIs to read module annotations, and `getDirectives()` to read `requires`/`exports`.

## 4. Annotations Applied to a Module Declaration

Java 9 added `ElementType.MODULE` for annotation declarations. Example:

```java
package demo.api;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.MODULE)
@Retention(RetentionPolicy.CLASS)
public @interface ModuleLabel {
    String value();
}
```

This annotation can be placed at the top of `module-info.java`:

```java
@demo.api.ModuleLabel("core")
module demo.module {
    exports demo.api;
    uses demo.api.Greeter;
    provides demo.api.Greeter with demo.impl.GreeterImpl;
}
```

`@Target(ElementType.MODULE)` means this annotation can be applied to a **module declaration**, not to arbitrary classes inside the module. `RetentionPolicy.CLASS` retains the annotation in the compiled class file, while processors read annotations directly from the compiler model; runtime retention is not required.

Inside a processor, `module.getAnnotationMirrors()` returns the modeled `AnnotationMirror` instances. To identify a specific annotation, compare the qualified name of `AnnotationMirror.getAnnotationType().asElement()` or look up its `TypeElement`; use `Elements.getElementValuesWithDefaults(...)` to read values including defaults. Avoid calling `module.getAnnotation(ModuleLabel.class)` if the application's annotation type is not on the processor's classpath.

`RoundEnvironment.getRootElements()` can include `ModuleElement` when the compiler processes `module-info.java`, alongside `TypeElement` and `PackageElement`. Do not assume root elements **always contain only classes** or always contain **every module** visible on the module path.

## 5. Complete Java 17+ Example: Annotation Processor Reading Module Information

This example was executed with `javac` on OpenJDK 24 with `--release 17`. It keeps the **processor separate from the module sources**: the processor is compiled onto the tool's processor path, while `demo.module` is the input module being compiled. The processor reads the module name, annotations, `exports`, `uses`, `provides`, and the module owning `Greeter`.

File layout before running:

```text
module-audit/
├── tools/
│   └── demo/tools/ModuleAuditProcessor.java
├── src/
│   └── demo.module/
│       ├── module-info.java
│       ├── demo/api/ModuleLabel.java
│       ├── demo/api/Greeter.java
│       └── demo/impl/GreeterImpl.java
└── out/
    ├── processor/
    └── modules/
```

### 5.1. Module Annotation — `src/demo.module/demo/api/ModuleLabel.java`

```java
package demo.api;

import java.lang.annotation.Target;
import java.lang.annotation.Retention;
import java.lang.annotation.ElementType;
import java.lang.annotation.RetentionPolicy;

@Target(ElementType.MODULE)
@Retention(RetentionPolicy.CLASS)
public @interface ModuleLabel {
    String value();
}
```

### 5.2. API/Service — `src/demo.module/demo/api/Greeter.java`

```java
package demo.api;

public interface Greeter {
    String hello();
}
```

### 5.3. Service Implementation — `src/demo.module/demo/impl/GreeterImpl.java`

```java
package demo.impl;

public final class GreeterImpl implements demo.api.Greeter {
    @Override
    public String hello() {
        return "Hello";
    }
}
```

### 5.4. Module Declaration — `src/demo.module/module-info.java`

```java
@demo.api.ModuleLabel("core")
module demo.module {
    exports demo.api;
    uses demo.api.Greeter;
    provides demo.api.Greeter with demo.impl.GreeterImpl;
}
```

### 5.5. Processor — `tools/demo/tools/ModuleAuditProcessor.java`

```java
package demo.tools;

import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.ModuleElement;
import javax.lang.model.element.TypeElement;

@SupportedAnnotationTypes("*")
public final class ModuleAuditProcessor extends AbstractProcessor {
    private boolean emitted;

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment round) {

        if (round.processingOver() || emitted) {
            return false;
        }

        ModuleElement module = processingEnv.getElementUtils()
                .getModuleElement("demo.module");
        if (module == null) {
            return false;
        }
        emitted = true;

        System.out.println("module=" + module.getQualifiedName());
        System.out.println("kind=" + module.getKind());
        System.out.println("unnamed=" + module.isUnnamed());
        System.out.println("annotations="
                + module.getAnnotationMirrors().size());

        for (ModuleElement.Directive directive : module.getDirectives()) {
            switch (directive.getKind()) {
                case EXPORTS -> System.out.println("exports=" +
                        ((ModuleElement.ExportsDirective) directive)
                                .getPackage().getQualifiedName());

                case USES -> System.out.println("uses=" +
                        ((ModuleElement.UsesDirective) directive)
                                .getService().getQualifiedName());

                case PROVIDES -> System.out.println("provides=" +
                        ((ModuleElement.ProvidesDirective) directive)
                                .getService().getQualifiedName());

                default -> { }
            }
        }

        TypeElement type = processingEnv.getElementUtils()
                .getTypeElement(module, "demo.api.Greeter");
        if (type != null) {
            System.out.println("type-module="
                    + processingEnv.getElementUtils()
                            .getModuleOf(type).getQualifiedName());
        }
        return false;
    }
}
```

**Why is this code correct for a module-aware processor?**

- `@SupportedAnnotationTypes("*")` lets the processor receive all annotation types within the tool's scope. In production tools, prefer listing specific annotation types whenever possible to minimize unintended interactions.
- `getSupportedSourceVersion()` returns `SourceVersion.latestSupported()` so the example does not warn about a hardcoded `@SupportedSourceVersion(RELEASE_9)` on newer JDKs. This is a choice for a general API-reading example; production processors should test and declare the source versions they genuinely support.
- `round.processingOver()` and the `emitted` flag prevent duplicate output in the final or subsequent rounds.
- `getModuleElement("demo.module")` looks up the module **within the compilation environment**. `getTypeElement(module, "...")` looks up the type inside that exact module.
- `getDirectives()` may include `requires java.base` or other compiler-modeled directives; the example prints only the three selected directives for clarity.
- `getAnnotationMirrors()` counts annotations present on the module declaration; the value `1` here comes from `@ModuleLabel("core")`.

### 5.6. Compiling and Running the Processor

Open a terminal in `module-audit`. Ensure `out/processor` and `out/modules` exist beforehand. On Bash:

```sh
mkdir -p out/processor out/modules
```

On PowerShell, the equivalent command is `New-Item -ItemType Directory -Force -Path out/processor,out/modules`.

Compile the processor:

```sh
javac --release 17 -d out/processor tools/demo/tools/ModuleAuditProcessor.java
```

Run annotation processing on the module:

```sh
javac --release 17 -proc:only --module-source-path src -processorpath out/processor -processor demo.tools.ModuleAuditProcessor -d out/modules -m demo.module
```

Exact output verified on OpenJDK 24:

```text
module=demo.module
kind=MODULE
unnamed=false
annotations=1
exports=demo.api
uses=demo.api.Greeter
provides=demo.api.Greeter
type-module=demo.module
```

`-proc:only` tells `javac` to run processors but **skip compiling application class files**. Use it for learning, verification, or standalone code-generation passes. To compile the module into class files, run a normal compilation command with explicit processor configuration (or compile separately after generating required sources). For example:

```sh
javac --release 17 --module-source-path src -d out/modules -m demo.module
```

In this third command, there is no `-processor` and no processing requested; it simply compiles the sources into `out/modules`. To verify annotation processing in real builds, configure processors explicitly instead of relying on automatic classpath discovery.

**Note on stdout:** this example intentionally uses `System.out.println` so the output is easy to compare. Production processors should use `processingEnv.getMessager().printMessage(Diagnostic.Kind.NOTE/WARNING/ERROR, ...)` so the compiler/build tool manages diagnostics and element associations. Diagnostic prefixes and ordering depend on the compiler/build tool.

## 6. Explicitly Enabling Processors on Modern JDKs

An important change: **starting with JDK 23, `javac` no longer runs annotation processors by default merely because a processor is found on the classpath without explicit processing options**. This reduces accidental execution of code bundled inside build dependencies.

Current options:

| `javac` Option | Purpose |
| --- | --- |
| `-processor demo.tools.ModuleAuditProcessor` | Explicitly selects the processor class to run |
| `-processorpath path` or `--processor-path path` | Classpath containing processors and their dependencies |
| `--processor-module-path path` | Module path used to discover processors packaged as named modules |
| `-proc:only` | Runs processing only, without continuing to compilation |
| `-proc:none` | Disables annotation processing |
| `-proc:full` | Runs both processing and compilation (on JDKs supporting this option) |
| `-XprintRounds` / `-XprintProcessorInfo` | Prints round and processor details, useful for debugging |

The example command uses both `-processorpath` and `-processor`, so it **does not depend on implicit discovery** and works on both JDK 17 and newer JDKs.

**Classpath processors vs. named-module processors:**

- Processor on classpath: compile into a separate JAR/directory, provide `META-INF/services/javax.annotation.processing.Processor` if using service discovery, or specify it explicitly via `-processor` as in the example.
- Processor as a **named module**: the processor module needs `requires java.compiler;` and `provides javax.annotation.processing.Processor with your.ProcessorClass;`, and must be placed on `--processor-module-path` for modular discovery.
- `--module-path` is primarily for **module dependencies of the sources being compiled**; it does not replace `--processor-module-path` or `-processorpath`. Meanwhile, `--module-source-path` organizes the **sources** of the modules being compiled.
- Build tools such as Gradle, Maven, and IDEs have their own annotation processor configurations. Ensure the processor path is declared explicitly for the compilation task, especially after upgrading JDKs.

Do not add untrusted processor JARs to the processor path: annotation processors execute Java code at build time with the privileges of the build process. Use vetted dependencies, pin versions, and run builds in appropriately constrained environments.

## 7. Retrieving Modules and Annotations in Multi-Module Compilation

In multi-module compilation, multiple modules may contain packages or types with identical names; therefore:

```java
ModuleElement one =
        processingEnv.getElementUtils().getModuleElement("billing.api");
ModuleElement two =
        processingEnv.getElementUtils().getModuleElement("reporting.api");

TypeElement typeInBilling = one == null ? null
        : processingEnv.getElementUtils()
                .getTypeElement(one, "example.api.Result");

TypeElement typeInReporting = two == null ? null
        : processingEnv.getElementUtils()
                .getTypeElement(two, "example.api.Result");
```

This is an **illustrative code snippet**, assuming those module/type names exist in the compilation environment. `getTypeElement(module, name)` pinpoints a type within a specific module; `Elements.getTypeElement(name)` without a module may be ambiguous and return `null`.

When receiving elements from `round.getRootElements()` or `round.getElementsAnnotatedWith(type)`, check `element.getKind() == ElementKind.MODULE` before casting to `ModuleElement`. Module annotations live in `module-info.java` and may appear as root elements, whereas some modules are only reachable via `getModuleElement`.

When inspecting `requires`, `exports`, and `opens`, distinguish the **compile-time directive model** from what the JVM actually allows to be read or opened at runtime. `exports` governs access to public types; `opens` governs deep reflection. Looking only at `getDirectives()` during compilation does not reveal runtime flags such as `--add-opens`.

## 8. Generating Source Files in the Right Module with `Filer`

`ProcessingEnvironment.getFiler()` allows a processor to create compiler-managed source, class, or resource files. In a modular environment, `Filer.createSourceFile` supports a **module-name prefix followed by `/`**:

```java
JavaFileObject generated = processingEnv.getFiler()
        .createSourceFile(
                "demo.module/demo.generated.Generated",
                module);

try (Writer out = generated.openWriter()) {
    out.write("""
            package demo.generated;
            public final class Generated {
                public static String value() { return "generated"; }
            }
            """);
}
```

This is an **illustrative snippet added to a processor**, requiring imports for `javax.tools.JavaFileObject` and `java.io.Writer`, along with the resolved `module` (`ModuleElement`). It is **not part of `ModuleAuditProcessor` executed in Section 5** and therefore does not appear in the main example's output.

Explanation:

1. `"demo.module/demo.generated.Generated"` explicitly targets module `demo.module` and class `demo.generated.Generated`. Without a module prefix, if the compiler cannot uniquely infer the target module, `Filer` may throw `FilerException`.
2. The `module` argument serves as the **originating element**, helping build tooling associate generated sources with the input unit. Pass appropriate originating elements for classes/packages as well.
3. A file with a given path can be created **only once per processing run**. Attempting to recreate it in a later round throws `FilerException`. Do not create a file with the same name as an existing input source, and never attempt to overwrite `module-info.java`.
4. Contents written via `Filer` become input for the next round once the writer/stream is closed. `-proc:only` does not compile final classes; proper compilation is needed to run generated classes.
5. In multi-module processing, specify the module prefix explicitly or verify module inference. Generating sources into the unnamed package inside a named module is invalid.

For resources, `Filer.createResource(location, moduleAndPkg, relativeName, ...)` also supports a module prefix in the `moduleAndPkg` parameter, such as `"demo.module/demo.generated"`. That differs from embedding the module name in a source file's name.

## 9. When Should You Use the Embedded Compiler API?

The **embedded tools** topic also applies when a Java application invokes the compiler directly instead of launching the `javac` binary. Current standard API:

```java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();

try (StandardJavaFileManager manager =
        compiler.getStandardFileManager(null, null, null)) {

    // files is an Iterable<? extends JavaFileObject> containing input sources.
    JavaCompiler.CompilationTask task = compiler.getTask(
            null, manager, null,
            java.util.List.of("--release", "17", "-proc:only"),
            null, files);

    task.setProcessors(java.util.List.of(new ModuleAuditProcessor()));
    boolean ok = task.call();
}
```

This is an **illustrative snippet**, not a standalone program: `files` must be constructed from `manager.getJavaFileObjectsFromPaths(...)` or `SimpleJavaFileObject`, alongside imports for `javax.tools.*` and the processor class. When compiling named module sources, the task must be given an appropriate **module-aware file manager/configuration**, such as `--module-source-path` and module output. In production integration code, check for `compiler == null` (which occurs when the runtime lacks a system compiler), and call `task.setProcessors(...)` **before** `task.call()`.

Advantages: an application can use a single `JavaCompiler`, supply specific processors, collect diagnostics via `DiagnosticCollector`, and manage sources/outputs in a controlled manner without spawning an external process. However, processors still execute build-time code; isolate inputs/runtimes and enforce appropriate permissions.

**Limitation:** `javax.lang.model` models Java declarations. If a task requires analyzing method bodies, control flow, or statement/expression syntax, use the compiler Tree/AST API (`com.sun.source.*` exported by `jdk.compiler`), rather than trying to infer those details from `TypeElement` or `ModuleElement`.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Processor does not run on newer JDKs | Processing not configured explicitly; default changed in JDK 23 | Pass `-processor` with a processor path or equivalent build tool setting |
| `ClassNotFoundException` when running processor | Processor/dependency missing from processor path | Check `-processorpath`/`--processor-module-path` and class name |
| `getModuleElement(...) == null` | Wrong name, module absent from compilation environment, or non-modular environment | Verify module source path, module name, current round, and inputs |
| Casting a root element to `TypeElement` fails | Root element is a `ModuleElement` or `PackageElement` | Check `getKind()` before casting |
| Type not found | Same class name exists across modules or module not yet visible | Use `getTypeElement(module, qualifiedName)` and check for `null` |
| Processor emits duplicate output | `process` is invoked across multiple rounds | Check `processingOver()` and track already-processed sources |
| `FilerException: Attempt to recreate a file` | Creating the same file multiple times or colliding with input source | Ensure each file name is generated only once per compiler run |
| Ambiguous target module for generated source | Multi-module compilation cannot infer destination | Add `module/name` prefix in `createSourceFile` |
| Processor generates file but no `.class` appears | Compilation uses `-proc:only` or lacks subsequent compile pass | Compile generated sources after processing |
| `@Target(MODULE)` annotation not recognized | Annotation or module source missing from compilation | Check `module-info.java`, source path, target, and annotation name |
| Named-module project has processor placed on module path by mistake | Mixed processor path with application module dependencies | Separate processor classpath/module path from application module path |

## 11. Self-Check Questions

1. Why is `ModuleElement` in `java.compiler` while `java.lang.Module` is in `java.base`? When is each used?
2. Inside a processor, how do you tell whether a root element is a module rather than a class? Why is `RoundEnvironment.getRootElements()` not guaranteed to contain all modules?
3. If two modules declare types with the same qualified name, how do you retrieve the `TypeElement` belonging to the desired module?
4. What information do `RequiresDirective` and `ExportsDirective` provide? What does `getTargetModules() == null` mean on an unqualified export?
5. After upgrading to JDK 23+, the compiler finds a processor JAR on the classpath but does not run it. What needs to be configured?
6. Why is `Filer.createSourceFile("demo.module/demo.generated.Generated", module)` preferable to an unprefixed name in multi-module environments?
7. Why can a metadata-reading processor still run under `-proc:only` when the application has no `.class` files yet?
8. Why does `process(...) == false` not necessarily mean the processor failed? What is the standard way to report compiler errors?

## 12. Practical Checklist

- [ ] Stick to public `javax.annotation.processing` / `javax.lang.model` / `javax.tools` APIs and a tested source version.
- [ ] Ensure processors are invoked explicitly on your target JDK/build tool.
- [ ] Separate the processor path from the application's module path, and configure file/module sources and output properly.
- [ ] Read `ModuleElement` via the proper APIs; handle `null`, unnamed/automatic modules, and other root element kinds.
- [ ] Use `getDirectives()` to iterate `requires/exports/opens/uses/provides` by `DirectiveKind`.
- [ ] For types/packages, prefer overloads taking `ModuleElement` in multi-module environments.
- [ ] When generating sources, create each file once, use module prefixes/originating elements properly, and handle rounds cleanly.
- [ ] Use `Messager` for diagnostics; test processors against a standalone modular source fixture.
- [ ] After JDK upgrades, re-run processor tests and review `javac` changes affecting annotation processing.

## Official Documentation

- [Java SE 25 — ModuleElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/ModuleElement.html)
- [Java SE 25 — Elements (module-aware APIs)](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/util/Elements.html)
- [Java SE 25 — javax.annotation.processing.Processor](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [Java SE 25 — RoundEnvironment](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html)
- [Java SE 25 — Filer](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/Filer.html)
- [OpenJDK javac tool guide](https://github.com/openjdk/jdk/blob/master/src/jdk.compiler/share/man/javac.md)
- [JDK 23 Release Notes — annotation processing disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)

When deploying on a different JDK or build tool, consult the documentation for the **exact compiler version in use**, especially options enabling processors and module support. Do not carry over old JDK processor-discovery defaults into modern build pipelines.