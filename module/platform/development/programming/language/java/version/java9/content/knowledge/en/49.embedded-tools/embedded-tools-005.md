# `ModuleElement` in the Java Language Element Model (Java 9+)

In embedded tools, annotation processors, source code analyzers, and Java architectural rule checkers, we often need to **inspect a module's structure at compile time**, rather than loading classes and inferring it at runtime. Starting in Java 9, the Java Platform Module System (JPMS) introduced `module-info.java` and the **`javax.lang.model.element.ModuleElement`** API to represent a module in the **language element model**.

`ModuleElement` resides in the JDK's standard **`java.compiler`** module, extending `Element` and `QualifiedNameable`. It lets you retrieve the module name, determine whether the module is unnamed or open, inspect the packages inside it, and in particular traverse `requires`, `exports`, `opens`, `uses`, and `provides` directives. Tools can query this model from `ProcessingEnvironment.getElementUtils()` during annotation processing, or from `JavacTask.getElements()` when embedding the `javac` compiler.

This lesson belongs to the **Embedded Tools** topic. The described APIs remain supported in modern Java; the examples use **Java 17+** and compile and run with no external libraries. They demonstrate two practical workflows: **an annotation processor observing a module while `javac` compiles**, and **a Java application embedding the compiler to analyze a module**.

## 1. Choosing the Right Model: `ModuleElement`, `Module`, and `ModuleDescriptor`

Three similarly named APIs solve different problems:

| Type | Package / Module | When Used | Key Information |
| --- | --- | --- | --- |
| `ModuleElement` | `javax.lang.model.element` / `java.compiler` | Compile time, annotation processing, language analysis tools | Module element, name, packages, and directives as structured elements |
| `Module` | `java.lang` / `java.base` | Runtime | Module a class belongs to, runtime readability/exports/opens |
| `ModuleDescriptor` | `java.lang.module` / `java.base` | Reading descriptor metadata at runtime or from module artifacts | Descriptor-level module description, sets of requires/exports/opens/uses/provides |

**Do not use `Class.getModule()` in place of `ModuleElement` inside an annotation processor.** `Class.getModule()` works on classes loaded by the JVM, whereas `ModuleElement` models program declarations seen by the compiler—including sources currently being compiled and modules resolvable from the compiler environment. Source analysis tools typically do not have loaded classes available for reflection.

Consider the same `module-info.java`:

```java
module com.example.widget {
    requires java.logging;
    exports com.example.widget.api;
    opens com.example.widget.impl;
    uses com.example.widget.api.Greeter;
    provides com.example.widget.api.Greeter
            with com.example.widget.impl.SimpleGreeter;
}
```

This file does not require reflection to inspect via `ModuleElement`. The compiler provides each directive as a typed object rather than forcing tools to parse `module-info.java` text with regular expressions.

## 2. Where Does `ModuleElement` Sit in the Language Model?

The `javax.lang.model` hierarchy models a **Java program at the language level**, not a list of runtime objects. Key interfaces include:

- `Element`: general program element such as a module, package, type, method, or field; exposes `getKind()`, `getSimpleName()`, `getEnclosedElements()`, and `accept(...)`.
- `ModuleElement`: an element with `ElementKind.MODULE`, comprising the module name, packages, and directives.
- `PackageElement`: a package within a module; `getEnclosedElements()` of a package yields top-level types belonging to that package.
- `TypeElement`: a declared type (class, interface, enum, record, etc.); do not assume every type is `CLASS`.
- `ExecutableElement` / `VariableElement`: methods, constructors, fields, parameters, etc.
- `TypeMirror`: represents a **type** in the compiler's type system. `ModuleElement.asType()` is a **pseudo-type**, not a Java type used to instantiate module objects.
- `Elements` in `javax.lang.model.util`: utility for querying names, owning modules of elements, packages, and types.

Common relationship diagram:

```text
ModuleElement: com.example.widget
    │
    ├── getEnclosedElements() ──> PackageElement: com.example.widget.api
    │                                  │
    │                                  └── TypeElement: Greeter, Main
    │
    ├── getEnclosedElements() ──> PackageElement: com.example.widget.impl
    │                                  │
    │                                  └── TypeElement: SimpleGreeter
    │
    └── getDirectives() ────────> Requires / Exports / Opens / Uses / Provides
```

**Key point:** a subpackage is not automatically a direct child element of its parent package as in directory-tree traversal. `ModuleElement.getEnclosedElements()` returns **the packages recognized by the model within that module**; `PackageElement.getEnclosedElements()` is what returns top-level types. To obtain a type's module, call `Elements.getModuleOf(typeElement)`; do not infer the module from a package prefix, because the same package name may appear across different module environments.

The elements exposed by the compiler depend on the **resolution context and what the compiler sees**. Do not treat the element list of a single compilation run as an absolute inventory of every class in every JAR or module on the machine.

## 3. Key Methods of `ModuleElement`

| API | Value / Meaning | Proper Interpretation |
| --- | --- | --- |
| `getKind()` | `ElementKind.MODULE` | Used to check element kind when traversing the language model |
| `getQualifiedName()` | Full `Name`, e.g., `com.example.widget` | Used for display and identification; empty name for the unnamed module |
| `getSimpleName()` | Trailing segment name, e.g., `widget` | Not a unique identifier; empty name for the unnamed module |
| `isUnnamed()` | `true` if representing an unnamed module | Distinguishes classpath code from named modules per tool configuration |
| `isOpen()` | `true` if the module is an `open module` | **Does not** mean “the module has an `opens p` directive” |
| `getEnclosedElements()` | `List<? extends Element>` of packages in the module | Filter by `ElementKind.PACKAGE` to obtain the package list |
| `getDirectives()` | List of `ModuleElement.Directive` | Reads module declarations in structured form, without text parsing |
| `getEnclosingElement()` | `null` | A module is a top-level element in the model |
| `asType()` | Pseudo-type of the module | Do not use as a `Class<?>` or an instantiable type |
| `accept(ElementVisitor, arg)` | Dispatches to the appropriate visitor for a module element | Useful when writing analyzers handling multiple `Element` kinds |

**Example of names:** `com.example.widget` has `getSimpleName() = "widget"`, not `"com.example.widget"`. `isOpen()` reflects only an **`open module ...`** declaration, so in the example above there is an `opens com.example.widget.impl;` directive, yet `isOpen()` remains `false`.

An **unnamed module** may be synthesized by the model from classpath code or an environment lacking explicit module declarations; when `isUnnamed() == true`, do not expect a `module-info.java` file or an ordinary qualified identifier.

An **automatic module** is a separate case: it **has a module name** even without an explicit `module-info.java`. Therefore, “no `module-info` file seen” is not enough to conclude a module is unnamed. The utility method `Elements.isAutomaticModule(module)` can help classify it on current JDKs; check against the actual provider/environment.

## 4. Obtaining `ModuleElement` Properly

### 4.1. Inside an Annotation Processor

In `AbstractProcessor.process(...)`, the compiler supplies `processingEnv`. You can look up a module by name:

```java
Elements elements = processingEnv.getElementUtils();
ModuleElement module = elements.getModuleElement("com.example.widget");

if (module != null) {
    System.out.println(module.getQualifiedName());
}
```

This is an **integration snippet**, not a standalone runnable program. It belongs inside an `AbstractProcessor` subclass initialized by `javac` with these imports:

```java
import javax.lang.model.element.ModuleElement;
import javax.lang.model.util.Elements;
```

Related utilities:

- `elements.getModuleElement("com.example.widget")`: retrieves the module with that name, or `null` if not found in the environment.
- `elements.getModuleOf(element)`: finds the module containing an `Element`, useful when an analyzer starts from a type or package without knowing the module upfront.
- `elements.getTypeElement(module, "com.example.widget.api.Greeter")`: looks up a type within a specific module context, avoiding ambiguity in multi-module environments.
- `elements.getPackageElement(module, "com.example.widget.api")`: retrieves a package within the given module.
- `elements.getAllModuleElements()`: retrieves modules currently known in the environment, **not** necessarily all modules on the system.

Handle `null` when a module or type is absent. For processors running across multiple processing rounds, emit summary reports only once if aggregating, and stop appropriately on `roundEnv.processingOver()`. Do not assume deterministic iteration order across modules when an API returns a collection without ordering guarantees.

### 4.2. Inside an Embedded `JavaCompiler` Tool

In a source analysis application using the JDK compiler, a common flow is:

```text
ToolProvider.getSystemJavaCompiler()
            │
            └── JavaCompiler.getTask(...)
                           │ (javac implementation)
                           ▼
                      JavacTask
                           │
                           ├── parse()
                           ├── analyze()
                           └── getElements()
                                 │
                                 └── getModuleElement("...")
```

`ToolProvider.getSystemJavaCompiler()` belongs to `java.compiler`. It can return `null` when a runtime image lacks a Java compiler, so run the examples with a **full JDK** rather than assuming every runtime includes a compiler.

`com.sun.source.util.JavacTask` is a **public API of the `jdk.compiler` module**, exposing `javac`-specific capabilities: `parse()`, `analyze()`, and `getElements()`. When analyzing through an embedded tool, configure source/module paths properly and complete the appropriate analysis step **before querying the element model**, avoiding errors from querying before the compiler builds its environment.

This is not a `javax.lang.model` interface replacing `javac`: `ModuleElement` is **model data**, whereas `JavacTask` is the **entry point driving and orchestrating the compiler**.

## 5. Modeling the 5 Directive Types: No Manual String Parsing Required

`ModuleElement.getDirectives()` returns `List<? extends ModuleElement.Directive>`. Each directive has `getKind()` and can be visited with `DirectiveVisitor`. With Java 17+, `switch (directive.getKind())` is also clean and safe when casting to the corresponding sub-interface.

| `DirectiveKind` | Syntax in `module-info` | Interface | Key Methods |
| --- | --- | --- | --- |
| `REQUIRES` | `requires m;`, `requires transitive m;`, `requires static m;` | `RequiresDirective` | `getDependency()` returning `ModuleElement`, `isTransitive()`, `isStatic()` |
| `EXPORTS` | `exports p;`, `exports p to m1,m2;` | `ExportsDirective` | `getPackage()`, `getTargetModules()` |
| `OPENS` | `opens p;`, `opens p to m1,m2;` | `OpensDirective` | `getPackage()`, `getTargetModules()` |
| `USES` | `uses p.Service;` | `UsesDirective` | `getService()` returning `TypeElement` |
| `PROVIDES` | `provides p.Service with p.Impl;` | `ProvidesDirective` | `getService()`, `getImplementations()` |

Several easily overlooked details:

1. `RequiresDirective.getDependency()` returns the **required module**, not a package name or `TypeElement`. `isStatic()` indicates a dependency required at compile time but optional at runtime—**not** the `static` modifier of a Java method.
2. `RequiresDirective.isTransitive()` relates to implied readability across modules. Do not confuse it with “exporting all packages” in the dependency module.
3. For `exports p;`/`opens p;` **without target modules**, `getTargetModules() == null`, meaning export/open scope is not restricted to an explicit list of module names. For `to m1,m2`, a list of target modules is returned; **never call `.size()` before checking for `null`**.
4. `ExportsDirective` represents access to public types under JPMS; `OpensDirective` represents **reflective access**, and does not make a package importable by external compile-time code like `exports` does.
5. `UsesDirective.getService()` returns the service type; `ProvidesDirective.getImplementations()` returns a list of **implementation types**, not service instances.
6. `module.getDirectives()` may include default/implicit directives represented by the language model. For example, verified on `javac 24`, `requires java.base` appears even when the source file omits that line. **Do not assume the API list length equals the number of directive lines in the source file.**
7. `DirectiveVisitor<R,P>` is ideal for analyzers that need to branch by kind across versions; `directive.accept(visitor, parameter)` dispatches to the matching branch. Do not treat `toString()` output as a canonical data format.

### 5.1. `exports` Is Not `opens`

`exports com.example.widget.api;` lets other modules **read and use** public types in package `api` according to module readability and Java access rules. `opens com.example.widget.impl;` grants reflective access to package `impl` under JPMS rules, yet **does not make `impl` a compile-time API**.

**Security note:** in the learning example below, `opens com.example.widget.impl;` is included solely so the processor can observe an `OpensDirective`. In production applications, `opens` only packages that genuinely require reflection, and prefer `opens ... to specific.module;` whenever possible. `ServiceLoader` **does not require opening the implementation package** just to use `provides ... with ...`. Avoid exposing internals unnecessarily.

## 6. Complete Example: Annotation Processor Reading `ModuleElement`

This example builds a named module `com.example.widget` containing all five directive types. We write `ModuleInspector` as a separate annotation processor on the **processor classpath**, then run `javac` to print the module model. Finally, we run the program using `ServiceLoader` to prove the module actually works.

Use this directory structure:

```text
module-element-demo/
├── processor/
│   └── ModuleInspector.java
└── src/
    └── com.example.widget/
        ├── module-info.java
        └── com/example/widget/
            ├── api/
            │   ├── Greeter.java
            │   └── Main.java
            └── impl/
                └── SimpleGreeter.java
```

### 6.1. Module Sources

File `src/com.example.widget/module-info.java`:

```java
module com.example.widget {
    requires java.logging;
    exports com.example.widget.api;
    opens com.example.widget.impl;
    uses com.example.widget.api.Greeter;
    provides com.example.widget.api.Greeter
            with com.example.widget.impl.SimpleGreeter;
}
```

Here:

- `requires java.logging` provides a `REQUIRES` directive to inspect; the demo program does not actually use logging, so **in production remove unnecessary dependencies**.
- `exports ...api` exports the API package to consumer modules.
- `opens ...impl` demonstrates `OPENS`, not a recommended security configuration for every service.
- `uses ...Greeter` enables the module to use `ServiceLoader` to discover the service.
- `provides ...Greeter with ...SimpleGreeter` registers the service implementation. `SimpleGreeter` resides in an unexported package, yet the module system's service mechanism exposes it via the descriptor.

File `src/com.example.widget/com/example/widget/api/Greeter.java`:

```java
package com.example.widget.api;

/** A small service contract. */
public interface Greeter {
    String greet(String name);
}
```

File `src/com.example.widget/com/example/widget/impl/SimpleGreeter.java`:

```java
package com.example.widget.impl;

import com.example.widget.api.Greeter;

/** Not exported to other modules. */
public final class SimpleGreeter implements Greeter {
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

File `src/com.example.widget/com/example/widget/api/Main.java`:

```java
package com.example.widget.api;

import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        Greeter service = ServiceLoader.load(Greeter.class).findFirst().orElseThrow();
        System.out.println(service.greet("Java"));
    }
}
```

This is a runnable program. It uses `ServiceLoader` to look up `Greeter` via the module descriptor; `SimpleGreeter` does not need to be exported to serve as a service provider.

### 6.2. Annotation Processor Observing the Module

File `processor/ModuleInspector.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.ModuleElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.util.Elements;

@SupportedAnnotationTypes("*")
public final class ModuleInspector extends AbstractProcessor {
    private boolean printed;

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (printed || round.processingOver()) {
            return false;
        }
        Elements elements = processingEnv.getElementUtils();
        ModuleElement module = elements.getModuleElement("com.example.widget");
        if (module == null) {
            return false;
        }
        printed = true;

        System.out.println("module=" + module.getQualifiedName());
        System.out.println("simple=" + module.getSimpleName());
        System.out.println("kind=" + module.getKind());
        System.out.println("open=" + module.isOpen());
        System.out.println("unnamed=" + module.isUnnamed());

        List<String> packages = module.getEnclosedElements().stream()
                .filter(e -> e.getKind() == ElementKind.PACKAGE)
                .map(Element::toString).sorted().toList();
        System.out.println("packages=" + String.join(",", packages));

        TypeElement greeter =
                elements.getTypeElement(module, "com.example.widget.api.Greeter");
        System.out.println("typeModule=" + elements.getModuleOf(greeter)
                .getQualifiedName());

        List<String> lines = new ArrayList<>();
        for (ModuleElement.Directive directive : module.getDirectives()) {
            switch (directive.getKind()) {
                case REQUIRES -> {
                    var d = (ModuleElement.RequiresDirective) directive;
                    lines.add("requires=" + d.getDependency().getQualifiedName()
                            + "(transitive=" + d.isTransitive()
                            + ",static=" + d.isStatic() + ")");
                }
                case EXPORTS -> {
                    var d = (ModuleElement.ExportsDirective) directive;
                    lines.add("exports=" + d.getPackage().getQualifiedName()
                            + (d.getTargetModules() == null ? "->ALL" : "->SPECIFIC"));
                }
                case OPENS -> {
                    var d = (ModuleElement.OpensDirective) directive;
                    lines.add("opens=" + d.getPackage().getQualifiedName()
                            + (d.getTargetModules() == null ? "->ALL" : "->SPECIFIC"));
                }
                case USES -> {
                    var d = (ModuleElement.UsesDirective) directive;
                    lines.add("uses=" + d.getService().getQualifiedName());
                }
                case PROVIDES -> {
                    var d = (ModuleElement.ProvidesDirective) directive;
                    String implementations = d.getImplementations().stream()
                            .map(x -> x.getQualifiedName().toString())
                            .collect(Collectors.joining(","));
                    lines.add("provides=" + d.getService().getQualifiedName()
                            + "->" + implementations);
                }
            }
        }
        Collections.sort(lines);
        lines.forEach(System.out::println);
        return false; // Do not claim ownership of other annotations.
    }
}
```

**Key points in the processor:**

1. `@SupportedAnnotationTypes("*")` lets the processor run in this example even when no domain annotations are present. In a real tool, declare only the annotations the processor needs to handle whenever possible.
2. `SourceVersion.latestSupported()` indicates the processor supports the running compiler's source version; in this Java 17+ example, switch expressions with `case ... ->` and `Stream.toList()` are supported.
3. `printed` prevents duplicate output across rounds; `round.processingOver()` indicates the final round. Returning `false` means the processor **does not claim** annotations to block other processors.
4. `Elements.getModuleElement(name)` retrieves the module from the compilation environment. Returning `null` means not found there—do not assume no other module exists on disk.
5. `getEnclosedElements()` filters for `ElementKind.PACKAGE` and sorts names for deterministic stdout in the example.
6. `getTypeElement(module, name)` followed by `getModuleOf(type)` demonstrates **identifying a type's owning module** via the environment rather than slicing string prefixes.
7. `Directive.getKind()` is a defined enum; casts to `RequiresDirective`, `ExportsDirective`, etc. are performed safely per kind.
8. `getTargetModules() == null` is handled explicitly for unqualified `exports` and `opens`. `"->ALL"`/`"->SPECIFIC"` are just labels printed by this example, **not standard JDK API output**.
9. The code sorts the directive lines before printing; the output is a **model dump**, not a verbatim reproduction of line order in `module-info.java`.
10. `System.out` is used here so learners can easily inspect stdout. In production processors, prefer `processingEnv.getMessager().printMessage(...)` with `Diagnostic.Kind.NOTE/WARNING/ERROR` to emit appropriate diagnostics and control build noise.

### 6.3. Compiling the Processor, Compiling the Module, and Running the Service

From the `module-element-demo` directory (containing `processor` and `src`), run these three commands:

```bash
javac -encoding UTF-8 -d build-processor processor/ModuleInspector.java
javac -encoding UTF-8 -processorpath build-processor -processor ModuleInspector -d out --module-source-path src --module com.example.widget
java --module-path out --module com.example.widget/com.example.widget.api.Main
```

Meaning of the options:

- `-d build-processor`: compiles the processor classes into a separate directory.
- `-processorpath build-processor`: tells `javac` to load the processor from the **annotation processor path**, rather than searching module sources.
- `-processor ModuleInspector`: explicitly specifies the processor to run, avoiding accidental reliance on autodiscovery.
- `-d out --module-source-path src --module com.example.widget`: compiles module sources from the `src/<module-name>/...` layout and outputs classes into `out`.
- `java --module-path out --module com.example.widget/com.example.widget.api.Main`: launches the main class in the newly compiled named module.

**Stdout of the second `javac` command, verified on JDK 24:**

```text
module=com.example.widget
simple=widget
kind=MODULE
open=false
unnamed=false
packages=com.example.widget.api,com.example.widget.impl
typeModule=com.example.widget
exports=com.example.widget.api->ALL
opens=com.example.widget.impl->ALL
provides=com.example.widget.api.Greeter->com.example.widget.impl.SimpleGreeter
requires=java.base(transitive=false,static=false)
requires=java.logging(transitive=false,static=false)
uses=com.example.widget.api.Greeter
```

**Stdout of the third `java` command:**

```text
Hello, Java!
```

The `requires=java.base(...)` line is worth noting: the source file only declared `requires java.logging`, yet `java.base` is **implicitly read by every named module** and may be included by the compiler in the language model's directive list. Tools that need to distinguish explicit source declarations from synthetic/mandated constructs must use appropriate compiler APIs/metadata; `getDirectives()` and `DirectiveKind` alone are not a syntax parser tracking source line origins.

`open=false` is completely valid despite having `opens ...impl`: only **`open module ...`** causes `isOpen()` to report an open module. Running the command proves `provides`/`uses` is not just metadata text: `ServiceLoader` located `SimpleGreeter` and produced the greeting.

This output was verified on JDK 24. How system modules are represented may vary by compiler/version, whereas the naming, kind, and API semantics remain unchanged because nothing depends on the order of `getDirectives()`.

## 7. Embedded Tool Example: Retrieving `ModuleElement` from `JavacTask`

When building an IDE plugin, source analyzer, or linter, you may not want to write an annotation processor. An application can invoke the JDK's Java compiler directly.

This example **reuses the four module source files from Section 6.1**, but invokes the compiler programmatically to inspect the model. Save **`EmbeddedModuleLookup.java`** directly inside `module-element-demo`:

```java
import com.sun.source.util.JavacTask;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import javax.lang.model.element.ModuleElement;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class EmbeddedModuleLookup {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler is required");
        }
        Files.createDirectories(Path.of("embedded-out"));
        try (StandardJavaFileManager files =
                compiler.getStandardFileManager(null, null, StandardCharsets.UTF_8)) {
            Iterable<? extends JavaFileObject> units = files.getJavaFileObjectsFromPaths(
                    List.of(
                        Path.of("src/com.example.widget/module-info.java"),
                        Path.of("src/com.example.widget/com/example/widget/api/Greeter.java"),
                        Path.of("src/com.example.widget/com/example/widget/api/Main.java"),
                        Path.of("src/com.example.widget/com/example/widget/impl/SimpleGreeter.java")
                    ));
            JavacTask task = (JavacTask) compiler.getTask(
                    null, files, null,
                    List.of("--module-source-path", "src", "-d", "embedded-out", "-proc:none"),
                    null, units);
            task.parse();
            task.analyze();
            ModuleElement module =
                    task.getElements().getModuleElement("com.example.widget");
            if (module == null) {
                throw new IllegalStateException("Module not found");
            }
            System.out.println("embeddedModule=" + module.getQualifiedName());
            System.out.println("embeddedKind=" + module.getKind());
            System.out.println("embeddedExports=" + module.getDirectives().stream()
                    .filter(d -> d.getKind()
                            == ModuleElement.DirectiveKind.EXPORTS)
                    .count());
        }
    }
}
```

Compile and run from the project directory:

```bash
javac -encoding UTF-8 EmbeddedModuleLookup.java
java EmbeddedModuleLookup
```

Exact stdout when running with the sample code on JDK 24:

```text
embeddedModule=com.example.widget
embeddedKind=MODULE
embeddedExports=1
```

Key takeaways from the example:

- `ToolProvider.getSystemJavaCompiler()` works only if the runtime provides a compiler. When building stripped runtime images, include the compiler module or run the tool on a full JDK.
- `JavaCompiler.getTask(...)` returns a `JavaCompiler.CompilationTask`; the code casts it to `JavacTask` because it uses **the JDK's `javac`**. With other compiler providers, avoid casting unless the implementation is known.
- `StandardJavaFileManager` manages source files and is closed via `try-with-resources`.
- `--module-source-path src` and `-d embedded-out` ensure the compiler has a valid modular source layout and output directory. **Omitting the output directory when compiling named modules can cause the task to fail**.
- `-proc:none` intentionally disables annotation processing during embedded analysis so unwanted processors do not run; Section 6 already demonstrated standalone processors.
- `task.parse(); task.analyze();` builds sufficient semantic context for `task.getElements().getModuleElement(...)` to locate the module. Merely creating the task without running the required phases leaves the model unpopulated.
- `module.getDirectives().stream().filter(...EXPORTS).count()` counts `exports` directives in the model, which differs from counting public classes.
- The code above **does not need to emit class files** to inspect the module: it uses the compiler as an analyzer. In production build/lint tools, collect diagnostics, control compiler options, and handle analysis errors explicitly.

Embedded tools can combine `JavacTask.getElements()` with `JavacTask.getTypes()` or the Tree API to verify links between `module-info.java` declarations, public APIs, and source references. Whether using a compiler task or a processor, **a `ModuleElement` is always valid only within the context of that language processing run**, not as a standalone object persisting indefinitely after the compiler finishes.

## 8. Extensions: Qualified `exports`/`opens`, `requires transitive`/`static`

The complete example used simple forms. Real-world tools also need to handle:

### 8.1. Qualified `exports` and Qualified `opens`

```java
module com.example.library {
    exports com.example.library.api;
    exports com.example.library.spi to com.example.plugin;
    opens com.example.library.model to com.example.framework;
}
```

This is an **illustrative descriptor snippet**, not a standalone compilable module because the `api`/`spi`/`model` packages and resolvable target modules must exist. Meaning:

- `exports ...api`: exports to all modules that can read this module; `ExportsDirective.getTargetModules() == null`.
- `exports ...spi to ...plugin`: exports package `spi` only to the listed target; `getTargetModules()` returns a list of targets.
- `opens ...model to ...framework`: permits deep reflection only for the specified target; `OpensDirective.getTargetModules()` returns a list of targets.
- Do not treat `exports` and `opens` as equivalent permissions: `exports` grants compile-time and normal public reflective access per Java rules, whereas `opens` grants deep reflective access.

### 8.2. `requires transitive` and `requires static`

```java
module com.example.library {
    requires transitive com.example.api;
    requires static com.example.annotations;
}
```

This is also an **illustrative snippet** without dependent sources and cannot run standalone. For `RequiresDirective`, inspect:

- `getDependency()` to get the target module's `ModuleElement`.
- `isTransitive()`: `true` when the requirement is transitive.
- `isStatic()`: `true` when the requirement is static.
- A directive may carry modifiers allowed by language rules, so never infer modifiers merely from module name strings.

When writing architectural rules, evaluate the **module readability graph**, unqualified/qualified exports, actual type accessibility, and dependency requirements. Counting `requires` alone is not enough to prove a public class is usable by consumers.

### 8.3. `ModuleElement` with Unnamed and Automatic Modules

In applications not yet organized into named modules (classpath), the compiler environment may produce an unnamed `ModuleElement`. It has `isUnnamed() == true` and an empty name. A JAR placed on the module path may become a named **automatic module** even without a written descriptor. These two cases have distinct semantics; analyzers must not apply “no `module-info` => unnamed” as a single blanket rule.

If enforcing a **mandatory `module-info`** rule, distinguish explicit named, automatic, and unnamed modules using the APIs/scope actually supported by the compiler. Do not reject an entire classpath library just because `getModuleElement("some.name") == null`; that module might simply not have been included in the analysis configuration.

## 9. Connecting `ModuleElement` to an Annotation Processor's Analysis Model

In an annotation processor architecture, inspecting elements at the right layer reduces bugs:

```text
RoundEnvironment.getRootElements()
             │
             ├── TypeElement / PackageElement / ModuleElement (depending on input)
             │
             ▼
ProcessingEnvironment.getElementUtils()
             │
             ├── getModuleElement("module.name")
             ├── getModuleOf(typeElement)
             ├── getTypeElement(module, "pkg.Type")
             └── getPackageElement(module, "pkg")
             │
             ▼
ModuleElement.getDirectives()
             │
             ├── RequiresDirective
             ├── ExportsDirective
             ├── OpensDirective
             ├── UsesDirective
             └── ProvidesDirective
```

**Writing a reliable analyzer:**

1. Look up target modules by name or via `getModuleOf(element)`; never synthesize module names from package names.
2. Check for `null`, `getKind() == MODULE`, and `isUnnamed()` before assuming `module-info.java` exists.
3. Traverse directives by kind/visitor; use typed getters to read module/package/type relationships.
4. For `exports` and `opens`, distinguish `getTargetModules() == null` from a restricted target list.
5. For `requires`, when enforcing architectural rules, distinguish `transitive`/`static` and implicit dependencies.
6. Clarify whether you are analyzing loaded sources, classpath, or module path. A module or type may not be **observable** in the environment and return `null`.
7. Distinguish compile-time check reports from claims about runtime classloading/reflection. Runtime JPMS also involves module layers, launch configurations, and advanced flags that can alter actual runtime access.
8. Do not retain `Element`/`TypeMirror` instances beyond the task lifecycle or assume object identity (`==`) across compiler invocations. The `Element` documentation recommends comparing with `equals()`, not `==`, to test element equality.

## 10. Common Mistakes

| Mistake | Why Is It Wrong? | Right Approach |
| --- | --- | --- |
| Using `Class.getModule()` in a processor to inspect source modules | Reflection only reflects loaded runtime classes | Use `Elements.getModuleElement()` |
| Using `getSimpleName()` as a unique key | Multiple modules may share the same final segment | Use `getQualifiedName()` |
| Not handling `null` from `getModuleElement(name)` | Compiler environment may not see the module | Check for `null` and verify source/module paths |
| Treating `getEnclosedElements()` as a list of all classes | Modules directly enclose packages in the language model | Retrieve `PackageElement`, then inspect its enclosed types |
| Treating `getDirectives()` as source lines | The model may include implicit directives; ordering is not a text-parse contract | Use `DirectiveKind`/typed APIs; use the Compiler Tree API for source positions |
| Calling `getTargetModules().size()` immediately | Returns `null` for unqualified exports/opens | Check for `null` first |
| Assuming `isOpen() == true` when a module only has `opens p` | `isOpen()` reflects `open module`, not individual `opens` directives | Check both `isOpen()` and `getDirectives()` |
| Mistaking `uses`/`provides` for instantiated services | The model returns `TypeElement` and descriptors, without instantiating services | Use `ServiceLoader` when runtime instances are actually needed |
| Counting `requires` and assuming it matches source line count | Implicit `java.base` may be present | Distinguish the semantic model from source syntax |
| Forgetting `-d` when compiling modular sources | Compiler may fail due to missing output directory | Specify an appropriate output directory |
| Forgetting `-processorpath`/`-processor` | Processor is not discovered or does not run | Compile the processor separately and specify it explicitly |
| Using a JRE/runtime image without a compiler | `ToolProvider.getSystemJavaCompiler()` may return `null` | Run on a JDK with a compiler or adjust the workflow |
| Calling `getTask()` and querying elements immediately | Compiler has not built the semantic environment yet | Invoke `parse()`/`analyze()` following the lifecycle |
| Opening `impl` thinking service providers need `opens` | Unnecessarily loosens reflective access | Only `opens` when genuinely needed, preferably qualified to specific targets |
| Assuming every processor round has the same root elements | Annotation processing runs multiple rounds as elements are generated | Manage processor state and handle rounds properly |
| Thinking `javax.lang.model` is an old API replaced by `jakarta.*` | This namespace is part of the current Java SE compiler API | Continue using `javax.lang.model` |
| Using `com.sun.tools.javac.*` classes to access private internals | Couples to unstable internals and hits module encapsulation barriers | Prefer public APIs `javax.lang.model` and `com.sun.source.util.JavacTask` |

**Version note:** the `ModuleElement` API was introduced with JPMS in Java 9 and remains in current Java SE/JDKs. However, the code examples use `switch ... ->` and `Stream.toList()`, requiring **Java 17+**. Avoid confusing the examples' syntax requirements with when the API itself was introduced.

## 11. Practice Exercises and Self-Check Questions

**Question 1:** A module declares `opens com.example.widget.impl;` without using `open module`. What does `isOpen()` return?  
**Answer:** `false`, because `isOpen()` identifies an `open module`, not the presence of an `opens` directive.

**Question 2:** How do you find the module containing the `TypeElement` for `com.example.widget.api.Greeter`?  
**Answer:** `elements.getModuleOf(greeterType)`. If you know the module in advance, you can call `elements.getTypeElement(module, qualifiedName)` first.

**Question 3:** Why can `getTargetModules()` on `ExportsDirective` return `null`?  
**Answer:** The descriptor uses the unqualified `exports pkg;` form without a `to m1,m2` restriction. `null` has a different meaning from an empty target list.

**Question 4:** A processor prints both `requires=java.base` and `requires=java.logging` even though the source only wrote `requires java.logging;`. Is the processor definitely buggy?  
**Answer:** No; the model may include the implicit `java.base` dependency. If you need exact source-level syntax, use the Compiler Tree API to compare declarations.

**Question 5:** Does `ProvidesDirective.getImplementations()` return instantiated objects or implementation types?  
**Answer:** It returns a list of `TypeElement`s for the implementation types, without creating instances. Runtime `ServiceLoader` is what discovers and instantiates providers via the service mechanism.

**Question 6:** In an embedded compiler application, why might `ToolProvider.getSystemJavaCompiler()` be `null`?  
**Answer:** The current runtime may omit the compiler provider; a JDK or runtime image containing the compiler tool is required.

**Question 7:** Write a rule that reports all exported packages.  
**Hint:** Iterate `module.getDirectives()`, filter for `DirectiveKind.EXPORTS`, cast to `ExportsDirective`, read `getPackage().getQualifiedName()`, and distinguish `null` vs. non-null target modules. No string parsing of `module-info.java` is needed.

**Question 8:** Can `ModuleElement` retrieve runtime history or live instances of a service?  
**Answer:** No. It describes language elements in the compiler environment. Use runtime APIs such as `ServiceLoader`, `ModuleLayer`, or reflection when working with loaded modules.

## Official, Currently Supported References

- [Java SE 25 — `javax.lang.model.element.ModuleElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/ModuleElement.html): module interface, getters, `DirectiveKind`, and nested interfaces.
- [Java SE 25 — `javax.lang.model.util.Elements`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/util/Elements.html): `getModuleElement`, `getModuleOf`, `getTypeElement(module, name)`, and element query APIs.
- [Java SE 25 — `ModuleElement.RequiresDirective`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/ModuleElement.RequiresDirective.html): `getDependency`, `isTransitive`, `isStatic`.
- [Java SE 26 — `ModuleElement.ExportsDirective`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/ModuleElement.ExportsDirective.html): `getPackage`, `getTargetModules`, and qualified export rules.
- [Java SE 25 — `ModuleElement.ProvidesDirective`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/ModuleElement.ProvidesDirective.html): service and implementation type list.
- [Java SE 25 — `com.sun.source.util.JavacTask`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html): `parse()`, `analyze()`, `getElements()` for embedding `javac`.
- [Java SE 25 — `javax.tools.ToolProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html): obtaining the system compiler and conditions where it may be unavailable.
- [Java Language Specification — Modules, §7.7](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): semantics of module declarations, dependencies, exports, opens, and services.

**Summary:** `ModuleElement` is **the compiler's view of a Java module**. Use `Elements` to locate modules and types, `ModuleElement` to read identity, packages, and directives, and the typed directive APIs to analyze structure. When embedding `javac` or writing annotation processors, configure the compilation environment properly, distinguish named, automatic, and unnamed modules, and never equate the compile-time model with `java.lang.Module` at runtime.