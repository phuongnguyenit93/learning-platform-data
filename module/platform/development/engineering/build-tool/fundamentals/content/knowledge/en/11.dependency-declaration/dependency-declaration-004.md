# Dependency Scope or Configuration by Usage Need

When declaring a dependency in Gradle, you need to choose a configuration that accurately reflects how the project uses that component. A library might be needed to compile main source code, needed only when running the application, used only in tests, or required to appear in the public API of another library. Choosing the right configuration helps Gradle construct appropriate classpaths, expose the right dependencies to consuming projects, and avoid bringing unnecessary libraries into the runtime environment.

In Gradle, names like `implementation`, `api`, `compileOnly`, and `runtimeOnly` are **dependency configurations**. They represent the scope of usage and how a dependency participates in classpaths or variants. You should not pick a configuration merely by habit; start with these questions: which source set uses the dependency, is it needed at compile time or runtime, and is it part of the API visible to consumers?

## 1. Configurations Determine Where Dependencies Are Used

Basic declaration example:

~~~groovy
dependencies {
    implementation 'org.example:core-library:1.0'
    runtimeOnly 'org.example:database-driver:1.0'
    testImplementation 'org.example:test-support:1.0'
}
~~~

The three dependencies above have different purposes:

- `core-library` is needed for the project's main source code and runtime.
- `database-driver` is needed only when running the application.
- `test-support` serves only compiling and running tests.

Gradle uses configurations to construct the dependency graph and corresponding classpaths. When a compilation task needs the compile classpath, Gradle resolves the configuration designated for compilation. When a task running the application or tests needs the runtime classpath, Gradle resolves the configuration designated for runtime.

You can visualize it as:

~~~text
dependencies {}
      |
      v
Dependency configurations
      |
      +--------------------------+
      |                          |
      v                          v
compileClasspath           runtimeClasspath
      |                          |
      v                          v
Java compiler              Application / test runtime
~~~

A configuration is an object in the Gradle model. It can contain directly declared dependencies, inherit dependencies from other configurations, have attributes for variant selection, and play a role in providing or consuming components.

## 2. Start from the Dependency Usage Need

Before choosing a configuration, determine four factors:

1. **Which source set uses the library?** Main source code, test source code, or a separate source set?
2. **At which stage is it needed?** Compilation, running the application, running tests, or annotation processing?
3. **Does it appear in the public API?** Do consumers of the library need that dependency on their compile classpath?
4. **Who supplies the dependency at runtime?** Does the project package the library itself, or does the deployment environment already provide it?

Guidance table:

| Need | Commonly Used Configuration |
|---|---|
| Main source code uses the library at compile time and the application needs it at runtime | `implementation` |
| Library exposed through the API of a Java library | `api` |
| Only needed for compilation; runtime is supplied by another environment | `compileOnly` |
| Only needed when running the application | `runtimeOnly` |
| Used only in test source code | `testImplementation` |
| Only needed when compiling test source code | `testCompileOnly` |
| Only needed when running tests | `testRuntimeOnly` |
| Annotation processing tool at compile time | `annotationProcessor` or `testAnnotationProcessor` |
| Dependency used only in the consumer's compile API but not needed at runtime | `compileOnlyApi` in the Java Library plugin |

The specific configurations available depend on applied plugins. The Java plugin provides the core configurations for a Java application; the Java Library plugin adds configurations related to a library's public API.

## 3. implementation: Internal Dependency of the Project

`implementation` is the common choice for dependencies that main source code needs to compile and the application needs on the runtime classpath.

Example:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.example:validation-library:1.0'
}
~~~

The project can import classes from the validation library in `src/main/java`. That dependency appears on the project's own compile classpath and the application's runtime classpath.

For a typical Java application, most direct libraries used by the application's source code should start in `implementation`.

### Why Is implementation Usually a Good Default?

In a library consumed by other projects, `implementation` indicates that the dependency serves how the library performs its work internally. Consumers do not need to see that dependency on their compile API just because the library uses it internally.

For example, a library has an internal class that uses a JSON parser to read configuration files, while public methods only accept and return types defined by the library itself. Consumers do not need to import the JSON parser's types to call the public API. The JSON parser dependency can stay in `implementation`.

This way of declaring helps limit the consumer's compile classpath and reduces accidentally exposing dependencies as part of the API.

### implementation Does Not Mean the Dependency Is Not Used at Runtime

A common confusion is thinking `implementation` is only for compile time. In fact, an `implementation` dependency participates in the project's compile classpath and the corresponding runtime variant/classpath. It is not exposed on the consumer's compile API like an `api` dependency, yet it can still be needed when a consumer runs the library.

Therefore, if project code calls a library at runtime, you should not switch it to `compileOnly` just to reduce the number of downloaded dependencies.

## 4. api: Dependency Exposed Through a Library's API

`api` is provided by the Java Library plugin. It is meant for dependencies whose types or components appear in the library's public API and that consumers need when compiling source code that uses the library.

Apply the plugin:

~~~groovy
plugins {
    id 'java-library'
}
~~~

Declare the API dependency:

~~~groovy
dependencies {
    api 'org.example:public-model:1.0'
    implementation 'org.example:internal-engine:1.0'
}
~~~

Suppose the library provides:

~~~java
package org.example.catalog;

import org.example.model.Product;

public interface CatalogService {
    Product findById(String id);
}
~~~

If `Product` comes from the `public-model` dependency, this type appears in the public signature of `CatalogService`. Consumers need to know the `Product` type when compiling source code that calls `findById`. Therefore, the corresponding dependency should be declared using `api`.

Conversely, if `internal-engine` is used only inside the implementation and does not appear in public signatures, `implementation` is more appropriate.

### Places That Can Make a Dependency Become Part of the API

A dependency usually needs to be declared with `api` if its types appear in:

- The return type of a public/protected method.
- A parameter of a public/protected method or constructor.
- A public field or property.
- A superclass or interface that consumers need to see.
- A generic signature or nested type in the public API.
- An annotation or other public type that consumers need to compile/interpret the API.

You should not turn every dependency into `api` just because it is imported in a public class. What matters is whether consumers need that dependency to compile and use the API.

### api and implementation in the Dependency Graph

With the Java Library plugin, an `api` dependency is published in the library's API variant so consumers can use it at compile time. An `implementation` dependency is not placed on the consumer's compile API, but still belongs to the runtime variant so the library works when running.

~~~text
Java Library
    |
    +-- api: public-model
    |       |
    |       +--> Consumer compile classpath
    |       +--> Runtime variant
    |
    +-- implementation: internal-engine
            |
            +--> Library compile classpath
            +--> Runtime variant
            +--> Not exposed on consumer compile API
~~~

If an application is purely a final consumer, you usually do not need to apply the Java Library plugin just to declare `api`. Using `implementation` for the application's direct dependencies is standard practice.

## 5. compileOnly: Needed Only on the Compile Classpath

`compileOnly` is for dependencies that source code needs in order to compile, but that are not placed on the project's regular runtime classpath.

Example:

~~~groovy
dependencies {
    compileOnly 'org.example:provided-api:1.0'
}
~~~

A common use case is an API supplied by the deployment environment. For example, a servlet container can provide the Servlet API when the application runs; the project needs that API to compile controllers/filters without wanting to package another copy of the API into the artifact.

`compileOnly` can also suit annotations or APIs needed only during compilation, depending on how tools process them.

### What to Check Before Using compileOnly

The critical question is: **who will provide that class when the application runs?**

If the library is absent from the runtime classpath or deployment environment, the application may encounter errors such as `ClassNotFoundException` or `NoClassDefFoundError` when execution paths require that class.

Therefore, `compileOnly` is appropriate only when there is a clear runtime provider or the class is genuinely not needed at runtime.

### compileOnly Does Not Replace annotationProcessor

An annotation processor library must be executed by the compiler during compilation. Declaring it only with `compileOnly` does not mean the compiler will automatically run the processor. With the Java plugin, you need to use the `annotationProcessor` configuration for processors of the main source set.

Example with Lombok:

~~~groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.0'
    annotationProcessor 'org.projectlombok:lombok:1.0'
}
~~~

The illustrative version needs to be replaced with an actual version compatible with the project. The two declarations serve two roles: the annotations may be needed on the compile classpath for source code to recognize them; the processor is provided to the compiler to perform annotation processing.

## 6. runtimeOnly: Needed Only When Running the Application

`runtimeOnly` is for dependencies that are not needed to compile source code, but must be present when the application runs.

A classic example is a JDBC driver:

~~~groovy
dependencies {
    runtimeOnly 'org.example:database-driver:1.0'
}
~~~

Source code may use only the standard JDBC API, while the driver is loaded at runtime according to connection configuration. The compiler does not need the driver to compile source code using standard JDBC interfaces.

Several other examples:

- A JDBC driver selected through runtime configuration.
- A logging implementation/provider when the logging API is compiled separately.
- Libraries loaded dynamically via reflection or service loading.
- Additional modules needed only in a specific execution mode.

### runtimeOnly Is Not on the Compile Classpath

If source code directly imports classes from a dependency, `runtimeOnly` will not work because the compiler does not see that dependency on the compile classpath.

If the code needs the class at both compile time and runtime, use `implementation` or `api` depending on whether the dependency belongs to the library's public API.

## 7. Configurations for Testing

The Java plugin separates test source dependencies from main source dependencies. This prevents test-only libraries from being included in the application artifact.

### testImplementation

`testImplementation` is for dependencies that tests need when compiling and running.

~~~groovy
dependencies {
    testImplementation 'org.example:test-fixtures:1.0'
}
~~~

Examples: JUnit Jupiter API, Mockito, or test data generation libraries. These dependencies are used by the test source set and typically do not belong in the main application's runtime.

In the Java plugin, `testImplementation` inherits dependencies from `implementation`, because tests usually need both main code and the dependencies used by main code.

### testCompileOnly

`testCompileOnly` is for dependencies needed only when compiling tests. Examples might be annotations or APIs provided at runtime by the test environment.

If tests actually require that class when running, you must ensure test runtime has the corresponding dependency via an appropriate configuration.

### testRuntimeOnly

`testRuntimeOnly` is for dependencies needed only when running tests.

For instance, a test framework may need a launcher at runtime, or tests may use a database driver only during execution.

~~~groovy
dependencies {
    testRuntimeOnly 'org.example:test-launcher:1.0'
}
~~~

### Test Annotation Processor

If the test source set uses its own annotation processor, you can declare it in `testAnnotationProcessor`.

General example:

~~~groovy
dependencies {
    testAnnotationProcessor 'org.example:test-processor:1.0'
}
~~~

### Test Dependency Comparison Table

| Configuration | Compile tests | Run tests | Main application runtime |
|---|---:|---:|---:|
| `testImplementation` | Yes | Yes | No |
| `testCompileOnly` | Yes | Not from this configuration | No |
| `testRuntimeOnly` | No | Yes | No |
| `testAnnotationProcessor` | Processor used when compiling tests | Not a test runtime dependency | No |

Test configurations have inheritance relationships with main configurations defined by the Java plugin. Therefore, tests generally see the main dependencies needed to compile and run tests. That does not mean test-only dependencies automatically enter the application runtime.

## 8. annotationProcessor: Tools Running During Compilation

An annotation processor is a tool executed by the Java compiler to read annotations and potentially generate additional source code or resources during compilation.

The Java plugin provides the `annotationProcessor` configuration for the main source set. For tests, use `testAnnotationProcessor`.

Example:

~~~groovy
dependencies {
    compileOnly 'org.example:code-annotations:1.0'
    annotationProcessor 'org.example:code-processor:1.0'
}
~~~

Distinguish the following:

- The annotation library may be needed for source code to compile.
- The annotation processor is the component executed by the compiler.
- Generated source code can become inputs for subsequent compilation tasks.
- The processor is not automatically a runtime dependency of the application.

You should not place a processor in `implementation` merely because it is involved in compilation. Doing so can put build tools onto the runtime classpath even though the application does not need them.

Some frameworks bundle annotations and processors in the same artifact, while others split them into separate artifacts. Read the library's documentation to know whether to declare one or multiple dependencies.

## 9. compileOnlyApi: Exposed Only to the Consumer's Compile API

The Java Library plugin provides `compileOnlyApi` for dependencies needed on the library's own compile classpath and the consumer's compile API, but not needed in the runtime variant.

For example, a library has a public API referencing an annotation type or compile-time type that the runtime environment does not need:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    compileOnlyApi 'org.example:compile-time-contract:1.0'
}
~~~

This configuration is used less often than `api` and `implementation`. Choose it only when you have confirmed the dependency must be visible when consumers compile, while not being a runtime dependency of the library.

If consumers need that dependency to run, `compileOnlyApi` does not satisfy runtime requirements. When unsure, check API signatures, consumer classpaths, and the library's publication metadata.

## 10. Configurations Are More Than Scope Names

In Gradle, a configuration is an object that can participate in multiple roles. To understand where dependencies are declared and how they are used, distinguish three common roles:

| Role | Meaning | Example |
|---|---|---|
| Declarable | Where dependencies or constraints are declared | `implementation`, `api`, `runtimeOnly` |
| Resolvable | Configuration resolved into a dependency graph/classpath | `compileClasspath`, `runtimeClasspath` |
| Consumable | Configuration providing variants/artifacts to other projects | `apiElements`, `runtimeElements` |

Plugins typically create separate configurations for each role. This separation lets build scripts declare needs, tasks resolve classpaths, and other projects consume variants according to purpose.

### Declarable Configurations

`implementation`, `api`, and `runtimeOnly` are examples of configurations where users typically declare dependencies inside the `dependencies` block.

~~~groovy
dependencies {
    implementation 'org.example:core:1.0'
}
~~~

This is where you describe which dependencies the project needs and what role each dependency plays.

### Resolvable Configurations

`compileClasspath` and `runtimeClasspath` are configurations resolved by Gradle to build a set of dependencies for a purpose.

- `compileClasspath` contains dependencies needed by the source set's compiler.
- `runtimeClasspath` contains dependencies needed when running the source set.

Normally, you do not declare dependencies directly into a resolvable configuration as if it were a declaration bucket. Declare them in the appropriate purpose configuration such as `implementation` or `runtimeOnly` so classpath configurations inherit and resolve according to the plugin model.

### Consumable Configurations

With the Java Library plugin, configurations such as `apiElements` and `runtimeElements` represent variants that other projects can consume. They carry attributes and artifacts tailored to compile or runtime purposes.

Consumers do not necessarily download the exact same set of dependencies for every purpose. Gradle can select the API variant when the consumer needs a compile classpath and the runtime variant when the consumer needs a runtime classpath.

## 11. Inheritance Relationships Between Configurations

A configuration can inherit dependencies from another configuration via `extendsFrom` relationships. The Java plugin sets up relationships so tests and runtime receive the dependencies they need.

Simplified model:

~~~text
implementation
      |
      +--------------------+
      |                    |
      v                    v
compileClasspath     runtimeClasspath

testImplementation
      |
      +---- inherits implementation dependencies
      |
      v
testCompileClasspath / testRuntimeClasspath
~~~

This is a high-level diagram; exact relationships also include configurations such as `compileOnly`, `runtimeOnly`, and other variants.

When creating a custom configuration, understand which dependencies it inherits and where it is resolved. If you accidentally inherit an overly broad configuration, tasks may receive more dependencies than needed. If you fail to inherit properly, tasks may lack libraries even though the dependencies are declared elsewhere.

### extendsFrom in Custom Configurations

For example, a custom check tool needs to share dependencies from another configuration:

~~~groovy
configurations {
    customTool
}

configurations.customTool.extendsFrom(configurations.implementation)
~~~

This only illustrates the inheritance API. In real design, consider whether you truly want the custom tool to receive all application dependencies or whether it should have its own separate configuration containing only the tool's libraries. Do not use broad inheritance just to work around a missing classpath error.

## 12. How Does Dependency Scope Affect Consumers?

The difference between `api` and `implementation` stands out clearly when a project is a library used by another project.

Suppose there are two projects:

~~~text
:catalog-library
       |
       | consumed by
       v
:catalog-app
~~~

`catalog-library` has dependencies `public-model` and `internal-engine`.

If `public-model` appears in the public API, declare it with `api`. If `internal-engine` is used only in the implementation, declare it with `implementation`.

When `catalog-app` compiles:

- It needs to see `public-model` to compile source code using the catalog library's API.
- It does not need to see `internal-engine` on its compile classpath just because the catalog library uses an internal engine.

When `catalog-app` runs, the catalog library's runtime variant must still supply the dependencies needed for the library to function.

This matters for modularity: the consumer's compile API should contain only the dependencies the consumer genuinely needs to see. Exposing too many dependencies makes internal implementation changes in the library easily affect the compile graphs of other projects.

### Two-Project Example

Library:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'org.example:public-model:1.0'
    implementation 'org.example:internal-engine:1.0'
}
~~~

Application:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation project(':catalog-library')
}
~~~

The application consumes the library via a project dependency. Gradle uses the library's metadata and variants to construct the corresponding compile/runtime classpaths.

If the library's public API changes and removes `public-model` from public signatures, that dependency can be moved from `api` to `implementation` if still needed internally. This is a change to the contract the library exposes to consumers.

## 13. Dependency Configurations and Variant Selection

A dependency module can provide multiple variants. For example, the same module may have variants for compile and runtime, or variants for different JVM platforms/versions.

Gradle uses metadata and attributes to select the variant matching the configuration being resolved. Commonly involved attributes include:

- Usage: whether the component is for compile or runtime.
- Category: library, platform, or documentation.
- Library elements: artifact form, such as JAR.
- Target JVM version: the JVM version the variant targets.
- Attributes added by plugins or platforms.

Thus, a configuration does not only determine which dependencies are visible; it also contributes to deciding **which variant** of a dependency is selected.

If Gradle reports an error failing to find a matching variant, inspect the attributes of the consumer configuration and the attributes of the variants provided by the producer. Switching from `implementation` to `runtimeOnly` by guesswork can mask the real problem.

## 14. Platforms and Dependency Constraints

Configurations can also accept platforms/BOMs or dependency constraints for unified version management. This is a way to manage versions; it does not replace choosing a scope according to usage need.

Example:

~~~groovy
dependencies {
    implementation platform('org.example:example-bom:1.0')
    implementation 'org.example:module-a'
    implementation 'org.example:module-b'
}
~~~

The platform supplies constraints so Gradle selects matching versions for related modules. Module dependencies still need to be declared in configurations matching how the project uses them.

A version catalog such as `gradle/libs.versions.toml` can define aliases and centralize versions:

~~~toml
[versions]
example = "1.0"

[libraries]
core = { module = "org.example:core", version.ref = "example" }
~~~

The build script can use that alias:

~~~groovy
dependencies {
    implementation libs.core
}
~~~

A version catalog makes coordinates/versions readable and consistent; the `implementation` configuration still determines the dependency's usage scope. Changing an alias does not automatically turn a runtime dependency into compile-only or API.

## 15. External Dependencies, Project Dependencies, and File Dependencies

A configuration is chosen based on usage purpose regardless of whether the dependency comes from a repository or another project. Nevertheless, the dependency source can affect metadata and variant selection capabilities.

### External Module Dependency

Declared using module coordinates:

~~~groovy
dependencies {
    implementation 'org.example:core-library:1.0'
}
~~~

Gradle locates metadata and artifacts in configured repositories, then resolves the dependency graph.

### Project Dependency

Used when one project needs another project in the same build:

~~~groovy
dependencies {
    implementation project(':shared-library')
}
~~~

Gradle can use the variants of the referenced project. With Java Library, consumers receive the appropriate API/runtime variant rather than looking only at a JAR file lacking metadata.

### File Dependency

Used when needing to reference a file directly:

~~~groovy
dependencies {
    implementation files('libs/vendor-tool.jar')
}
~~~

File dependencies typically do not carry full module metadata like dependencies distributed via repositories. Gradle cannot fully infer transitive dependencies from a JAR file alone. If long-term dependency management is needed, repository modules or project dependencies usually provide better information.

Whether it is an external module, project, or file dependency, you still need to place it in the appropriate configuration: compile/runtime/test/API.

## 16. Complete Example for a Java Library

Suppose a project builds a Java library that has a public API, uses an internal JSON parser, uses an annotation processor, and tests with JUnit.

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    // Public API exposes types from this module.
    api 'org.example:public-model:1.0'

    // Used internally by the library implementation.
    implementation 'org.example:json-engine:1.0'

    // Available for compilation, supplied by the runtime environment.
    compileOnly 'org.example:provided-api:1.0'

    // Annotation processor executed by the compiler.
    annotationProcessor 'org.example:code-processor:1.0'

    // Test-only libraries.
    testImplementation 'org.example:test-framework:1.0'
    testRuntimeOnly 'org.example:test-launcher:1.0'
}
~~~

You can read each declaration by its need:

| Dependency | Configuration | Reason |
|---|---|---|
| public-model | `api` | Types of the dependency appear in the public API |
| json-engine | `implementation` | Used only inside the library |
| provided-api | `compileOnly` | Needed at compile time; runtime supplied by the environment |
| code-processor | `annotationProcessor` | Compiler needs to execute the processor |
| test-framework | `testImplementation` | Tests need it at compile and runtime |
| test-launcher | `testRuntimeOnly` | Needed only when running tests |

If the project is a final application rather than a library, you normally will not need `api` for direct dependencies. Most application dependencies can use `implementation`, while drivers or providers needed only at runtime use `runtimeOnly`.

## 17. How to Verify Dependencies Are in the Right Configuration

Do not just look at the `dependencies` block and conclude the classpath is right. Inspect the reports that Gradle resolves.

### Inspecting the Compile Classpath

~~~shell
./gradlew :app:dependencies --configuration compileClasspath
~~~

This command displays the dependency graph of the compile classpath in project `app`.

### Inspecting the Runtime Classpath

~~~shell
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

Comparing the two reports helps identify which dependencies exist only at compile time, which appear at runtime, and which are pulled in transitively.

### Inspecting Why a Dependency Was Selected

~~~shell
./gradlew :app:dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

Replace the dependency name and configuration according to the project being investigated. The report shows which branch the dependency came from, which version was selected, and related resolution reasons.

### Checking Test Configurations

~~~shell
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

This command helps determine which test libraries and main dependencies appear on the test runtime classpath.

These reports reflect only the project and configuration resolved in that run. For multi-module projects, specify the project path; the same configuration name can exist in multiple projects with different contents.

## 18. Common Configuration Selection Mistakes

| Declaration Mistake | Possible Consequence | Resolution |
|---|---|---|
| Using `compileOnly` for a library needed at runtime | Missing class when running | Switch to `implementation` or ensure the runtime environment provides it |
| Using `runtimeOnly` for classes imported directly | Compiler cannot find class | Use `implementation` or `api` depending on role |
| Using `implementation` for types appearing in a library's public API | Consumers may fail to compile when using the API | Use `api` if consumers need that dependency to compile |
| Using `api` for every dependency | Consumer's compile API expands unnecessarily | Keep internal dependencies in `implementation` |
| Declaring an annotation processor with compileOnly | Processor is not executed properly by the compiler | Use `annotationProcessor` or the corresponding configuration |
| Putting test libraries into `implementation` | Test dependencies may leak into production runtime | Use `testImplementation` |
| Adding dependencies directly to resolvable configurations arbitrarily | Dependency structure does not match plugin role expectations | Declare in configurations intended for dependencies |
| Using file dependencies for libraries with many transitive dependencies | Missing metadata and transitive dependencies | Prefer repository modules or project dependencies |
| Assuming version catalogs determine scope | Dependencies can still end up on the wrong classpath | Choose the configuration in the dependencies block |

## 19. Workflow for Choosing a Configuration by Need

When adding a new dependency, you can follow this workflow:

1. **Identify the source set**: main source code, tests, or a custom source set?
2. **Identify compile/runtime**: does the code import classes directly? Does runtime need that library?
3. **Identify API visibility**: if it is a library, do consumers need the dependency on their compile classpath to use the public API?
4. **Identify who provides runtime**: does the project package the library or does the container/deployment environment provide it?
5. **Identify the tool type**: is this a runtime library, an annotation processor, or a build-only tool?
6. **Choose the configuration**: implementation, api, compileOnly, runtimeOnly, or the corresponding test/processor configuration.
7. **Resolve and verify**: inspect compileClasspath, runtimeClasspath, or testRuntimeClasspath to confirm the result.

You can use a short decision table:

| Question | If yes | If no |
|---|---|---|
| Does main source code import or need the dependency to compile? | Consider `implementation`, `api`, or `compileOnly` | Consider `runtimeOnly` if needed only at runtime |
| Is the dependency needed in the application runtime? | Choose a configuration with runtime participation | `compileOnly` if compile-only |
| Does the dependency appear in the library's public API? | `api` | `implementation` if used internally |
| Is the dependency used only for tests? | `testImplementation` / `testCompileOnly` / `testRuntimeOnly` | Main source set configuration |
| Is this an annotation processor? | `annotationProcessor` or `testAnnotationProcessor` | Configuration matching how code uses it |

A proper configuration must describe the actual need of the dependency, not merely make the current build stop failing. When chosen properly, the project's compile classpath has the necessary types, runtime has the exact libraries required, consumers see only the API dependencies meant to be exposed, and test/build libraries do not accidentally end up in the final product.
