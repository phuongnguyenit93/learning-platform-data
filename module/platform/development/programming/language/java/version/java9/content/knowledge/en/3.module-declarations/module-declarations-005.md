# Annotations Applied to Module Declarations

Annotations on module declarations are metadata attached directly to a module declared in `module-info.java`. Java has supported this annotation target since Java 9 via `ElementType.MODULE`. The feature remains available in modern JDKs and is useful when describing a module for annotation processors, build tools, architecture verification tools, or runtime code that needs to read metadata.

The important point is that annotations only provide information for tools or programs that actively read them. Annotations do not alter the module graph, do not automatically add dependencies, and do not open packages for reflection. Those behaviors are still declared using JPMS directives.

## 1. Syntactic placement of annotations

A module is declared in `module-info.java`. Annotations are placed immediately before the `module` keyword or before the `open module` keyword pair:

~~~java
@com.example.ModuleMetadata(owner = "platform-team")
module com.example.orders {
    requires java.logging;
    exports com.example.orders.api;
}
~~~

With an open module:

~~~java
@com.example.ModuleMetadata(owner = "platform-team")
open module com.example.legacyadapter {
    requires java.sql;
}
~~~

Both are annotations on a module declaration. The `open` keyword remains a JPMS modifier; the annotation does not create that open state.

An annotation type intended to apply only to modules should declare:

~~~java
@Target(ElementType.MODULE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ModuleMetadata {
    String owner();
}
~~~

`ElementType.MODULE` was added in Java 9. If an annotation type whose `@Target` does not allow `MODULE` is placed on a module declaration, the compiler reports an error. Declaring the target explicitly helps restrict usage and clarifies the annotation's meaning for readers.

Annotation element values must be valid constant expressions according to Java annotation rules, such as primitives, Strings, enum constants, class literals, nested annotations, or arrays of valid values. You cannot pass an object instantiated at runtime, read an environment variable directly, or call a method to compute a value.

## 2. Retention determines where the annotation remains

`@Retention` determines up to which stage an annotation is retained. This rule applies to module annotations just as it does to annotations on classes, methods, or fields.

| Retention | After compilation | Readable via reflection at runtime |
|---|---|---|
| `SOURCE` | Not stored in the class file | No |
| `CLASS` | Stored in the class file; this is the default if `@Retention` is omitted | No |
| `RUNTIME` | Stored in the class file | Yes |

Choose retention according to where it is needed:

- Choose `SOURCE` when the annotation only serves compile-time checking or code generation and does not need to be kept in the artifact.
- Choose `CLASS` when bytecode-reading tools need metadata after compilation but the application does not need runtime reflection.
- Choose `RUNTIME` when the program needs to query module metadata at runtime.

Annotation processors running during compilation can read annotations from the source model; `RUNTIME` retention is not required just for a processor to see the annotation. Conversely, if a program calls `Module.getAnnotation(...)`, the annotation must have `RUNTIME` retention.

## 3. Reading annotations with an annotation processor

In the Java Compiler API, a module declaration is represented by `ModuleElement` in the `javax.lang.model.element` package. An annotation processor can identify a module via `ElementKind.MODULE`, then read annotation mirrors and the module's directives.

The example below illustrates processing logic inside an annotation processor's `process` method; it is not a standalone program:

~~~java
TypeElement marker = processingEnv.getElementUtils()
        .getTypeElement("com.example.ModuleMetadata");

if (marker != null) {
    for (Element element : roundEnv.getElementsAnnotatedWith(marker)) {
        if (element.getKind() == ElementKind.MODULE) {
            ModuleElement module = (ModuleElement) element;
            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.NOTE,
                    "Processing module: " + module.getQualifiedName(),
                    module);
        }
    }
}
~~~

The processor must be registered and configured in the compilation pipeline like any other annotation processor. When processing a module declaration, you can use `ModuleElement.getQualifiedName()` to get the module name, `getDirectives()` to inspect directives, and `getAnnotationMirrors()` to read declared metadata.

This approach is useful when a team wants to enforce architectural rules automatically, such as verifying every product module declares an owner, checking that module names follow conventions, or generating module documentation from metadata. Annotations do not invoke processors on their own; the build must configure the processor and the team must write the corresponding processing logic.

## 4. Reading annotations at runtime with the Module API

Since Java 9, `java.lang.Module` implements `java.lang.reflect.AnnotatedElement`. Therefore, runtime code can obtain the module of a class and read annotations with `RUNTIME` retention:

~~~java
Module module = SomeService.class.getModule();
ModuleMetadata metadata = module.getAnnotation(ModuleMetadata.class);
~~~

Commonly used methods include:

- `getAnnotation(Class<T>)`: retrieves the specified annotation, or returns `null` if no matching annotation is present.
- `getAnnotations()`: retrieves runtime annotations present on the module.
- `getDeclaredAnnotations()`: retrieves annotations declared directly on the module.

Check for `null` before using the result. If the annotation type resides in another module, the module containing the reading code must be able to read that module and access the package containing the annotation type. In the example below, the annotation type is in the same module as the class reading it, so no extra dependency is needed.

Note: `Class.getAnnotations()` returns annotations on the class, not annotations on the module containing the class. To read module metadata, query `SomeService.class.getModule()` and invoke the API on the `Module` object.

## 5. Annotations do not replace JPMS directives

Annotations and module directives serve two different purposes:

| Component | Role |
|---|---|
| Annotation on module | Metadata actively read by processors, build tools, or applications |
| `requires` | Declares dependencies and module readability relationships |
| `exports` | Allows other modules to access public types in the exported package |
| `opens` | Permits deep reflective access to the opened package according to the declared scope |
| `open module` | Opens all packages of the module for deep reflection |
| `uses` / `provides` | Declares Java Service Provider consumption and implementations |

For example, a custom `@OpenModule` annotation does not turn a module into an open module. If all packages need to be opened, the `open module` keywords must be used. If only one package needs to be opened to a specific framework module, use the `opens package.name to framework.module;` directive.

Similarly, an annotation named `@Requires` does not add a dependency to the module graph. Dependencies must be declared with the `requires` directive in `module-info.java`. JPMS only applies valid directives of the module descriptor; it does not infer behavior from arbitrary annotation names or contents.

## 6. Complete example: attaching metadata and reading it at runtime

This example creates a module with an annotation describing the owning team and purpose. The annotation uses `RUNTIME` retention so the program can read it when running.

Directory structure:

~~~text
src/
  module-info.java
  demo/
    ModuleMetadata.java
    Main.java
~~~

**File `src/demo/ModuleMetadata.java`:**

~~~java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.MODULE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ModuleMetadata {
    String owner();
    String purpose();
}
~~~

**File `src/module-info.java`:**

~~~java
@demo.ModuleMetadata(
        owner = "platform-team",
        purpose = "Attach metadata to the module descriptor"
)
module demo.module {
    exports demo;
}
~~~

**File `src/demo/Main.java`:**

~~~java
package demo;

public class Main {
    public static void main(String[] args) {
        Module module = Main.class.getModule();
        ModuleMetadata metadata = module.getAnnotation(ModuleMetadata.class);

        if (metadata == null) {
            throw new IllegalStateException("Module metadata is missing");
        }

        System.out.println("Module: " + module.getName());
        System.out.println("Owner: " + metadata.owner());
        System.out.println("Purpose: " + metadata.purpose());
    }
}
~~~

Compile with JDK 17 or later. Create the output directory if it does not already exist, then run from the project root directory:

~~~bash
mkdir out
javac --release 17 -d out src/module-info.java src/demo/ModuleMetadata.java src/demo/Main.java
java --module-path out -m demo.module/demo.Main
~~~

If the `out` directory already exists, it can be reused. Program output:

~~~text
Module: demo.module
Owner: platform-team
Purpose: Attach metadata to the module descriptor
~~~

In this example, `Main.class.getModule()` returns the module containing class `Main`. `Module.getAnnotation(ModuleMetadata.class)` reads the metadata retained via `RetentionPolicy.RUNTIME`. If `@Retention(RetentionPolicy.RUNTIME)` is omitted, the default retention is `CLASS`; the program cannot read the annotation via reflection and the check throws an error.

## 7. Design and maintenance considerations

- **Use annotations with a clear purpose.** Only create module annotations when a processor, build tool, documentation tool, or runtime code actually consumes that metadata. Annotations without a consumer only make descriptors harder to read.
- **Choose retention based on need.** Do not default to `RUNTIME` for every annotation. Metadata only used at compile time should consider `SOURCE`; metadata intended for bytecode tooling can use `CLASS`.
- **Keep annotation types stable.** If multiple modules share an annotation, place it in a small, versioned metadata library with a clear API. When renaming packages or elements, inspect dependent modules and processors.
- **Configure the toolchain to the proper version.** Module declarations and `ElementType.MODULE` require Java 9 or later. The build must use an appropriate JDK; these sources cannot be compiled with `--release 8`.
- **Do not store secrets or environment configuration.** Annotation values are packaged in the artifact and can be read from bytecode or at runtime. Store only non-sensitive metadata that is stable per build.
- **Do not use annotations as security boundaries.** Module readability, package exports, and reflection opening must be enforced with JPMS and appropriate runtime configurations.
- **Verify the actual module at runtime.** Code on the classpath belongs to the unnamed module; module annotations must be declared on a named module with `module-info.java`.
- **Test processors as part of the build.** Test modules without annotations, annotations with invalid values, invalid module names, and multiple modules processed together. For reflection, test missing annotations or annotation types unavailable at runtime.

## 8. Common errors

| Error | Cause | Resolution |
|---|---|---|
| Compiler rejects annotation on module | Annotation type does not allow `ElementType.MODULE` or toolchain is too old | Add `@Target(ElementType.MODULE)` and compile with JDK 9+ |
| `getAnnotation` returns `null` | Annotation does not have `RUNTIME` retention, or annotation is not declared on the queried module | Check `@Retention`, `module-info.java`, and the class used to retrieve the module |
| Processor does not see module annotation | Processor is not configured, does not support the annotation, or only handles other element kinds | Check processor configuration, `ElementKind.MODULE`, and `ModuleElement` |
| Package is still not open for reflection | Confusing annotation metadata with `opens` or `open module` directives | Declare the proper directive in `module-info.java` |
| Annotation type cannot be loaded at runtime | Reading module lacks a dependency or the package containing the annotation type is inaccessible | Ensure the annotation type is present and the reading module can read/access it |
| Metadata contains stale values after config changes | Annotations are compiled into the artifact at build time | Rebuild the artifact with new metadata; do not treat annotations as runtime configuration |

## 9. Adoption checklist

- [ ] Annotation type has `@Target(ElementType.MODULE)`.
- [ ] `@Retention` matches where the metadata is used.
- [ ] Annotation is placed before `module` or `open module` in the right `module-info.java`.
- [ ] Build toolchain and annotation processors support Java 9+.
- [ ] Processors or runtime code have a concrete consumer for the metadata.
- [ ] If using reflection, the annotation has `RUNTIME` retention and the annotation type is available at runtime.
- [ ] Dependency, export, and reflection requirements are still declared via module directives.
- [ ] Metadata contains no secrets or environment-varying data.

## 10. References

- [Java Language Specification — Module Declarations (JLS §7.7)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7)
- [Java SE API — ElementType.MODULE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html)
- [Java SE API — Retention and RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html)
- [Java SE API — java.lang.Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html)
- [Java SE API — ModuleElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/ModuleElement.html)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)
