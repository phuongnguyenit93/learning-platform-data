# Verifying Compiler and IDE Annotation Recognition

When declaring metadata for an application module, distinguish three things: whether the Java compiler accepts the annotation, whether Spring Modulith can read the metadata from bytecode, and whether the IDE updates the module model to assist developers. These three are related, but they are not the same mechanism.

A common point of confusion is that `@PackageInfo` is not placed directly before the `package` statement. This annotation has `@Target(TYPE)` and `@Retention(RUNTIME)`: it marks a class as an alternative to Java's `package-info.java`. Therefore, the compiler only accepts it on a type. This lesson explains how to write it properly, how to verify each layer, and how to handle cases where the IDE has not yet picked up the metadata.

## Objectives

After this lesson, you will be able to:

- Distinguish Java compiler annotation checks from Spring Modulith architecture verification.
- Read `@Target` and `@Retention` to know where an annotation may be placed and how long it is retained.
- Use `@PackageInfo` on a metadata type as an alternative to `package-info.java`.
- Choose the appropriate way to declare package metadata for Java and languages that do not support `package-info.java`.
- Verify that metadata appears in bytecode and is read by Spring Modulith.
- Refresh the module model in IntelliJ IDEA or Spring Tools when metadata has not updated yet.
- Classify compiler errors, dependency configuration errors, architecture verification errors, and IDE cache issues.

## Three Layers of Annotation Recognition

When you add an annotation to source code, the result is checked across the following layers:

| Layer | Component | Question to Answer |
|---|---|---|
| Source and compile | Java compiler | Does the annotation exist on the compile classpath, have the right target, and have valid attribute values? |
| Bytecode and model | Spring Modulith | Is the metadata retained in the class file and read into `ApplicationModules`? |
| Developer experience | IDE or language server | Has the IDE loaded the right dependencies, build output, and latest module model? |

```mermaid
flowchart TD
    Source[Source: package-info.java or ModuleMetadata.java]
    Compiler[Java compiler checks annotation]
    Bytecode[package-info.class or ModuleMetadata.class]
    Modulith[Spring Modulith reads metadata]
    IDE[IDE updates module model and inspections]
    Source --> Compiler --> Bytecode --> Modulith --> IDE
```

If the compiler reports an error, fix the source or classpath first. If compilation succeeds but Spring Modulith does not see the metadata, check bytecode and scan scope. If the Spring Modulith model is correct while the IDE still displays stale state, refresh the project or IDE metadata.

## Reading `@Target` and `@Retention`

Java annotations have metadata describing where they may be used and how long they are kept. Two meta-annotations you should regularly check are:

- `@Target`: restricts where the annotation can be placed, such as `TYPE`, `PACKAGE`, `METHOD`, or `FIELD`.
- `@Retention`: specifies whether the annotation is kept only in source, in bytecode, or readable at runtime.

Spring Modulith declares `@PackageInfo` with:

```java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface PackageInfo {}
```

This has two consequences:

1. `@PackageInfo` must be attached to a type such as a class or interface. It cannot be attached directly to a package declaration.
2. The annotation is retained in bytecode and can be read via reflection or analysis tools at runtime.

If you place `@PackageInfo` before the `package` line, the compiler will report an error because `TYPE` does not include `PACKAGE`. This is an annotation target error, not a Spring Modulith configuration error.

## Two Ways to Declare Package Metadata

### Using `package-info.java`

Java supports `package-info.java` for placing Javadoc and annotations targeting `PACKAGE` at the package level. This is the natural approach when a project is written in Java:

```java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Order Management"
)
package com.acme.orders;
```

A named interface can be declared similarly:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.orders.spi;
```

In this approach, the annotation is placed directly on the package declaration. There is no need to add `@PackageInfo` to a Java `package-info.java` file just to mark the package.

### Using a Type as an Alternative to `package-info.java`

`@PackageInfo` lets you mark a type as an alternative metadata source instead of `package-info.java`. This is useful in Kotlin or in situations where metadata cannot be declared via Java's package-info mechanism.

For example, module metadata placed on a class in the base package:

```java
package com.acme.orders;

import org.springframework.modulith.ApplicationModule;
import org.springframework.modulith.PackageInfo;

@PackageInfo
@ApplicationModule(
    id = "orders",
    displayName = "Order Management"
)
class ModuleMetadata {}
```

Spring Modulith treats a type annotated with `@PackageInfo` as an alternative source when looking up annotations for the package containing that type. `@PackageInfo` does not create an application module on its own; the `@ApplicationModule` metadata is what describes the module in this example.

For a named interface, you can use a metadata type inside the package to be exposed:

```java
package com.acme.orders.spi;

import org.springframework.modulith.NamedInterface;
import org.springframework.modulith.PackageInfo;

@PackageInfo
@NamedInterface("spi")
class SpiMetadata {}
```

`@PackageInfo` tells Spring Modulith to consider this type when looking up package metadata. `@NamedInterface("spi")` defines the package as an exposed API named `spi`.

The two declaration styles have equivalent intent at the package metadata level, though their syntax and annotation placement differ. Choose the approach that fits the project's language and conventions; avoid declaring two conflicting metadata sources for the same package.

## Checking Whether the Java Compiler Recognizes the Annotation

The compiler must be able to find the annotation type on the compile classpath. In Spring Modulith, the `@PackageInfo` annotation belongs to the `spring-modulith-core` artifact and has been available since Spring Modulith 1.2.

Gradle example:

```groovy
dependencies {
    implementation("org.springframework.modulith:spring-modulith-core")
}
```

Maven example:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-core</artifactId>
</dependency>
```

In a Spring Boot project using the Spring Modulith BOM or dependency management, let the dependency version be managed centrally according to the project version. If `ApplicationModules` is only used in tests, that dependency can be declared in test scope according to project configuration; however, for production source code using `@PackageInfo`, the artifact containing the annotation must be on the compile classpath of that source set.

A minimal metadata class example:

```java
package com.acme.orders;

import org.springframework.modulith.PackageInfo;

@PackageInfo
class ModuleMetadata {}
```

During compilation, the compiler checks:

- Whether the `org.springframework.modulith.PackageInfo` import resolves.
- Whether the annotation is used on a type matching its target.
- Whether the Java syntax and attribute values are valid.

The compiler does not automatically verify that `orders` has sound business boundaries, that named interfaces are used properly, or that other modules are not accessing internal implementations illegally. That is the responsibility of Spring Modulith architecture verification.

## Checking Whether Bytecode Retained the Metadata

Because `@PackageInfo` uses `RetentionPolicy.RUNTIME`, the annotation must be present in the `.class` file after compilation. For the metadata class above, check the corresponding output, for example:

```text
build/classes/java/main/com/acme/orders/ModuleMetadata.class
```

For `package-info.java`, the compiled file typically looks like:

```text
build/classes/java/main/com/acme/orders/package-info.class
```

You can use `javap` to view annotations written into bytecode:

```bash
javap -v build/classes/java/main/com/acme/orders/ModuleMetadata.class
```

In the output, look for `org.springframework.modulith.PackageInfo` under runtime-visible annotations. If the annotation is missing from the class file, check the source set, compiler output, and build configuration.

Note: `package-info.class` and `ModuleMetadata.class` are two different bytecode forms. When using a substitute class, inspect the actual metadata class rather than looking only for `package-info.class`.

## Checking Whether Spring Modulith Reads the Metadata

After compiling, build the module model from the right application class:

```java
var modules = ApplicationModules.of(Application.class);
modules.forEach(System.out::println);
```

The output lets you inspect each module's base package, logical name, Spring beans, and visibility. If metadata was used to declare `@ApplicationModule`, confirm the module appears with the expected name and configuration. If metadata exposes a named interface, confirm types in that package are included in the module's API.

Keep architecture tests in the project:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`verify()` checks module and dependency rules against the constructed model. It provides stronger architectural evidence than the compiler merely accepting the annotation, though it does not replace inspecting the actual metadata when troubleshooting is needed.

## How Does the IDE Recognize Metadata?

IDEs typically combine source analysis, the dependency model, bytecode, and plugins or language servers to provide Spring Modulith support. Therefore, a successful compiler build is an important prerequisite, but does not guarantee that every IDE view updates immediately.

### IntelliJ IDEA

IntelliJ IDEA supports Spring Modulith through the Spring Modulith plugin. The plugin provides logical structure, a module view, inspections, and quick-fixes to identify dependencies entering a module's internals.

A few things to keep in mind:

- Check that the Spring Modulith plugin is enabled in Settings → Plugins.
- Ensure the project has properly imported the Maven or Gradle model and includes the `spring-modulith-core` dependency.
- Use the Project or Structure view to inspect the module list, identifiers, allowed dependencies, and named interfaces.
- Inspections may underline a boundary-violating reference. An IDE warning does not mean the Java compiler will reject compilation.
- Architecture verification still needs to run through Spring Modulith tests. Starting in Spring Modulith 2.0, strict runtime verification can be enabled via `spring.modulith.runtime.verification-enabled=true` when the application uses the `spring-modulith-runtime` artifact.

If source code changed but the module view has not updated, reload the Maven/Gradle project, rebuild the project, and wait for the IDE to finish indexing. Then reopen the module view or rerun inspections.

### Spring Tools in Eclipse or VS Code

Spring Tools builds module metadata from compiled classes. The tooling uses `ApplicationModulesExporter` with the project's classpath to obtain the same module arrangement that Spring Modulith uses.

This means:

- The project needs to be built so `.class` files exist.
- Changes to `package-info.java` require regenerating `package-info.class` before tooling sees the new metadata.
- Spring Tools watches the output folder and updates metadata in the background when class files change.
- If the model appears empty or stale, rebuild the project and trigger a Modulith metadata refresh if needed.

In Eclipse, you can use **Spring → Refresh Modulith Metadata** from the project or build file. In VS Code, verify that the Java project is imported and built completely; if tracking is disabled, re-enable the setting according to the Spring Tools documentation.

## Compiler and IDE Can Produce Different Results

| Scenario | Compiler | Spring Modulith Test | IDE |
|---|---|---|---|
| Missing dependency containing `@PackageInfo` | Reports annotation type not found | Cannot run if source fails to compile | May highlight the import in red or report missing dependency |
| Placing `@PackageInfo` on package declaration | Reports invalid annotation target | Does not reach verification step | Usually displays target error directly in the editor |
| Placing annotation on valid target but invalid module dependency | Compilation may succeed | `verify()` reports architectural violation | Inspection may warn about invalid reference |
| Bytecode is fresh but IDE uses stale cache | Compilation succeeds | Tests running on fresh class output see metadata | View may not update until refreshed |
| IDE warns while build/tests pass | Compilation may still succeed | Result depends on tests and runtime verification | Inspection is providing an independent warning |

The key point is not to use a single signal to conclude all three layers are correct. The compiler validates syntax and target; Spring Modulith validates the architectural model; the IDE assists with early detection and navigation during development.

## Diagnostic Workflow When the IDE Does Not Recognize Annotations

Proceed in order to pinpoint the exact layer where the problem occurs:

1. **Check the import.** Ensure the annotation comes from `org.springframework.modulith.PackageInfo`, not a project-defined class with the same name.
2. **Check the dependency.** Confirm `spring-modulith-core` is on the compile classpath of the source set containing the metadata and that the version supports the annotation.
3. **Check the target.** `@PackageInfo` must be placed on a class or type; do not place it directly on a package declaration.
4. **Build the project.** Confirm the compiler produces the class file for `ModuleMetadata` or `package-info.java`.
5. **Inspect bytecode.** Use `javap -v` or an equivalent tool to confirm the runtime-visible annotation.
6. **Inspect the model.** Use `ApplicationModules.of(Application.class)` to check whether Spring Modulith picks up the metadata.
7. **Refresh the IDE.** Reload the build model, rebuild, and refresh Modulith metadata or indexing.
8. **Run architecture tests.** Confirm that modules, named interfaces, and dependency rules are actually valid.

If compilation succeeds yet `ApplicationModules` does not see the metadata, check whether the metadata class's package matches the intended package and whether that package falls within the module scan scope. If the model is right while the IDE is wrong, focus on class outputs and IDE caches.

## Common Mistakes

| Mistake | Symptom | Resolution |
|---|---|---|
| Placing `@PackageInfo` before `package` | Compiler reports annotation is not applicable to package | Place the annotation on a metadata class |
| Missing `spring-modulith-core` on the compile classpath | `PackageInfo` import does not resolve | Add the proper dependency and reload the build model |
| Using a Spring Modulith version before 1.2 | Annotation not found in the artifact | Use a supported version or native package-info approach |
| Waiting for IDE update without building | Module view is empty or stale | Build to generate class files, then refresh metadata |
| Mistaking an IDE warning for a compiler error | Editor shows an error while build may still succeed | Run the compiler and Modulith tests to classify |
| Annotation compiles but is in the wrong package | Spring Modulith does not attach metadata to the intended module | Check the package declaration and metadata class location |
| Looking only for `package-info.class` when using a substitute class | File not found even though metadata is in `ModuleMetadata.class` | Inspect the exact class file annotated with `@PackageInfo` |

## Self-Assessment Exercise

A team writes Kotlin and needs to declare `allowedDependencies = "orders :: spi"` for the `shipping` module. The team creates a `ModuleMetadata` class, but the compiler reports an error importing `PackageInfo`; after adding the dependency, compilation succeeds, yet IntelliJ still displays the old module view.

Answer the following:

1. Why does Kotlin use a metadata type instead of `package-info.java`?
2. What `@Target` and `@Retention` does `@PackageInfo` have, and how does that affect where it is declared?
3. Which annotations does `ModuleMetadata` need to declare `shipping`'s dependency?
4. Why does successful compilation not yet prove the `orders :: spi` dependency is valid?
5. What will you do so IntelliJ updates the module view and to verify the architecture?

One way to declare metadata for the consuming module is:

```kotlin
package com.acme.shipping

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(allowedDependencies = ["orders :: spi"])
class ModuleMetadata
```

After compiling, verify the metadata class has the annotation in bytecode, reload the project, and rebuild so the IDE updates the model. Finally, run `ApplicationModules.of(Application.class).verify()` in an architecture test. If the `orders` module has not exposed the `spi` named interface, the test will catch the invalid dependency even though the compiler accepted the annotation.

## Conclusion

The Java compiler, Spring Modulith, and the IDE inspect metadata at different layers. `@PackageInfo` is an annotation with target `TYPE` and retention `RUNTIME`, used to mark a type as an alternative to `package-info.java`; do not place it directly on a package declaration. Verify dependencies and targets at compile time, inspect bytecode and the module model after building, and refresh the IDE if views have not updated. Checking layer by layer helps pinpoint the real root cause rather than confusing editor warnings with architectural errors.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `PackageInfo`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/PackageInfo.html)
- [IntelliJ IDEA Documentation — Spring Modulith](https://www.jetbrains.com/help/idea/spring-modulith.html)
- [Spring Tools — Spring Modulith Support](https://github.com/spring-projects/spring-tools/wiki/Spring-Modulith-Support)
- [Java Language Specification — Annotations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-9.html#jls-9.6)
