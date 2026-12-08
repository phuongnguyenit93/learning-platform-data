# Optional Dependencies and Their Impact on Consuming Projects

A Java library can provide its core functionality without needing every auxiliary library. For example, a data-processing library might add optional integrations with Jackson for reading JSON, SLF4J for logging, or a driver for connecting to a specific system. Not every application using that library needs all of those integrations.

If every dependency were automatically propagated to every project using the library, the application's dependency graph could grow larger than necessary. Applications might have to download unused libraries, run into version conflicts, or inadvertently pull in components with distinct license and security requirements.

An **optional dependency** is a way to express a dependency needed only for part of the functionality or meant to be included only when the consumer actively chooses it. Exact declaration syntax and behavior differ between Maven and Gradle. You need to understand which dependencies are present in the project being developed, which are propagated to consumers, and which must be present when the application actually runs.

## 1. How Do a Library's Dependencies Affect Consumers?

Suppose there are three modules:

```text
application
    |
    v
reporting-library
    |
    +----> json-library
    |
    +----> cloud-storage-sdk
    |
    +----> logging-api
```

`application` uses `reporting-library`. This library provides basic report-exporting features while also supporting JSON and uploading reports to the cloud. An application that only exports plain-text reports may not need the cloud SDK. If all dependencies of `reporting-library` were automatically propagated down to consumers, the application could receive unused libraries.

Dependencies can affect consumers in several dimensions:

- **Compile classpath:** whether the consumer's compiler sees data types from the dependency.
- **Runtime classpath:** whether the dependency is placed into the application's execution environment.
- **Dependency graph:** whether transitive dependencies continue pulling other dependencies in.
- **Version resolution:** multiple modules may request different versions of the same library.
- **Size and resolution time:** more artifacts can increase download volume, caches, and build time.
- **Security and licensing:** extra dependencies introduce more components to track for vulnerabilities, patches, and usage terms.
- **Compatibility:** a library's public API may inadvertently make consumers depend on types from an auxiliary library.

Therefore, when designing dependencies for a shared library, distinguish required dependencies from dependencies serving only an add-on feature.

## 2. Optional Dependency Does Not Mean Unused Dependency

A common misconception is thinking that a dependency with an optional flag means the current project does not need that library. In Maven, this is not true.

When a dependency is marked optional in a library's POM:

1. The library itself can still use that dependency during compile or runtime according to the declared scope.
2. Maven does not automatically propagate that optional dependency into the dependency graph of projects using the library.
3. If a consumer wants to use the feature depending on the optional library, the consumer must declare the corresponding dependency explicitly.

Optional primarily controls **transitivity**. It does not automatically turn the dependency into lazy loading, does not check whether the feature is invoked, and does not guarantee the application can run when a class needed by the code is missing.

In Gradle, there is no universal `optional = true` attribute directly equivalent across all dependencies. Gradle uses configurations such as `api`, `implementation`, `compileOnly`, `runtimeOnly` and the variant/feature model to express which classpath provides a dependency and which features consumers select.

## 3. Maven: Declaring Optional Dependencies

In Maven, a dependency can be marked using the `<optional>true</optional>` element.

For example, `reporting-library` has an optional JSON feature:

```xml
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
    <optional>true</optional>
  </dependency>
</dependencies>
```

This dependency still belongs to `reporting-library`'s dependencies. The library's source code can import Jackson and compile the JSON integration. However, another project declaring only `reporting-library` will not automatically receive `jackson-databind` through a transitive relationship.

Consumer example:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>reporting-library</artifactId>
    <version>1.0.0</version>
  </dependency>
</dependencies>
```

The consumer above receives `reporting-library` along with its regular transitive dependencies, but does not automatically receive the Jackson dependency marked optional in the library's POM.

If the application needs to use the JSON feature, declare Jackson directly:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>reporting-library</artifactId>
    <version>1.0.0</version>
  </dependency>

  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
  </dependency>
</dependencies>
```

In doing so, the application actively opts into the dependency needed by the JSON feature.

### 3.1. Optional Affects Consumers, Not Removing the Dependency from the Original Project

Distinguish two dependency graphs:

```text
Dependency graph of reporting-library

reporting-library
    |
    +----> jackson-databind (optional in POM)
```

```text
Dependency graph of application declaring only reporting-library

application
    |
    v
reporting-library
```

When the consumer declares Jackson directly:

```text
application
    |
    +----> reporting-library
    |
    +----> jackson-databind
```

This is why the library can still compile the optional integration while consuming applications are not forced to download that auxiliary library.

### 3.2. Optional Is Independent of Scope

In Maven, scope determines which classpaths a dependency is used on and whether it propagates transitively. Optional is an additional attribute controlling whether the dependency propagates down to consumers.

Several common scopes:

| Scope | Current project's compile classpath | Current project's runtime classpath | Propagated transitively to consumers |
|---|---|---|---|
| `compile` | Yes | Yes | Yes, if not optional |
| `provided` | Yes | Not in regular runtime | Not propagated as a regular runtime dependency |
| `runtime` | Not needed for main source compile | Yes | Yes at runtime, if not optional |
| `test` | On test compile | On test runtime | No |
| `system` | Per declared system path | Per corresponding configuration | No; this scope should generally be avoided |

When marking a `compile` dependency as optional, the dependency can still participate in compile/runtime of the declaring project itself, yet is excluded from the consumer's transitive dependency graph. If a scope already does not propagate transitively, optional does not make it transitive.

Do not use `optional` to replace `provided`, `runtime`, or `test`. Choose scope based on when the dependency is needed, then use optional if you want to restrict propagation to consuming projects.

## 4. Impact on a Library's Public API

An optional dependency can appear in a public API. Example:

```java
package com.example.reporting;

import com.fasterxml.jackson.databind.JsonNode;

public class JsonReportReader {
    public JsonNode read(String json) {
        // Parse JSON with Jackson.
        return null;
    }
}
```

If `jackson-databind` is marked optional in the library's POM, consumers do not automatically receive Jackson. When a consumer wants to call `read(...)` or compile code working with `JsonNode`, it must declare Jackson directly so the compiler can resolve the `JsonNode` type.

This creates an important contract: **if types from an optional dependency appear in public API signatures, consumers using that API must supply the corresponding dependency**.

Another design is keeping the optional library's types inside the implementation and not letting them appear in the public API:

```java
package com.example.reporting;

public interface ReportExporter {
    byte[] export(String reportContent);
}
```

The implementation can use a JSON library or cloud SDK, while the public API does not force consumers to compile against those types. Nevertheless, if the implementation actually needs the library at runtime when the feature is invoked, the library must be present on the runtime classpath at that point. Not propagating the dependency transitively does not solve runtime requirements by itself.

For libraries with public APIs, consider:

- Using the library's own types for the public API whenever possible.
- Keeping adapters and optional integrations in separate packages/modules.
- Avoiding leaking types of optional dependencies into the main API if consumers do not need to know about them.
- Documenting additional dependencies consumers must declare when enabling a feature.

## 5. Gradle: Understand Configurations Before Calling a Dependency Optional

Gradle classifies dependencies through configurations. The Java plugin provides configurations such as `implementation`, `compileOnly`, `runtimeOnly`, `testImplementation`, and related configurations. The Java Library plugin adds `api` and `compileOnlyApi` to explicitly express public API dependencies.

Configurations are not different variants of an optional flag. Each configuration defines which classpath a dependency participates in and how it is published.

| Configuration | Current project's compile classpath | Current project's runtime classpath | Presence in consumer |
|---|---|---|---|
| `api` (Java Library plugin) | Yes | Yes | On consumer's appropriate compile and runtime classpaths |
| `implementation` | Yes | Yes | At consumer runtime; not exposed on consumer's compile classpath as an API dependency |
| `compileOnly` | Yes | No | Not propagated as a consumer runtime dependency |
| `compileOnlyApi` (Java Library plugin) | Yes | No | On consumer's compile classpath, not a runtime dependency |
| `runtimeOnly` | No | Yes | On consumer's runtime classpath |
| `testImplementation` | On test compile | On test runtime | Belongs only to current project's test source set |

Publication details depend on plugins and generated metadata. The table above describes the common Java/Java Library model.

### 5.1. `implementation` Is Not Optional

In a library using the Java Library plugin:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

`implementation` means the dependency is needed for the project's implementation. Consumers do not need this dependency on their compile classpath just to compile against the library's public API, yet the dependency is still needed at runtime if the library uses it. When published, implementation dependencies are normally represented so consumers receive them at runtime.

Thus, `implementation` hides the dependency from the consumer's compile API; it does not mean the dependency is not propagated to consumers.

### 5.2. `compileOnly` Is Also Not Equivalent to Maven Optional

Example:

```groovy
dependencies {
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'
}
```

`compileOnly` provides the dependency for the current project's compilation without placing it on the project's regular runtime classpath. It fits container-provided APIs or dependencies needed only for compilation.

`compileOnly` is not a "consumer can opt in" flag. If the consumer needs the dependency at runtime, the consumer must provide it itself. If the dependency appears in the public API and consumers need to compile against those types, `compileOnlyApi` may be more suitable in the Java Library plugin.

## 6. Gradle: How to Represent Optional Features

If a library has a genuine add-on feature, the Gradle Java Library plugin can use **feature variants**. A feature variant lets a library publish a separate capability along with its dependencies. Consumers can select that capability when they need the feature.

Example of a library supporting JSON via Gson:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.0.0'

java {
    registerFeature('gsonSupport') {
        usingSourceSet(sourceSets.create('gsonSupport'))
        capability('com.example', 'reporting-library-gson-support', '1.0.0')
    }
}

dependencies {
    gsonSupportImplementation 'com.google.code.gson:gson:2.11.0'
}

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
        }
    }
}
```

The `gsonSupport` feature creates a source set and associated configurations such as `gsonSupportImplementation`. The Gson dependency is attached to that feature rather than becoming a default implementation dependency of the main variant.

A Gradle consumer can request the capability:

```groovy
dependencies {
    implementation('com.example:reporting-library:1.0.0') {
        capabilities {
            requireCapability('com.example:reporting-library-gson-support')
        }
    }
}
```

When published, Gradle Module Metadata can describe feature variants and capabilities for Gradle consumers to select. Traditional Maven POMs do not fully represent this variant/capability model; Maven consumers typically need to declare additional dependencies following the library's documentation.

The capability name in the example is declared explicitly with `capability(...)`, giving consumers a stable identifier to request. The capability version needs to stay aligned with the publication version or the project's versioning policy.

### 6.1. Feature Variants and Source Sets

A feature variant can have its own source set. Example:

```text
src/
├── main/java/                 # Core API and implementation
└── gsonSupport/java/          # Adapter using Gson
```

Code in `gsonSupport` can contain the implementation depending on Gson. Consumers only request the feature when they want to use that adapter.

Feature variants are suitable when a library has a clearly identifiable add-on capability. If you only need a simple compile-only or runtime-only dependency, creating a feature variant is unnecessary.

### 6.2. Consumers Not Requesting the Feature

If a consumer declares only the main dependency without requesting the `gson-support` capability, Gradle selects the main variant based on matching attributes and does not automatically pick the feature variant as a required dependency. This saves consumers from downloading Gson if they do not use that feature.

If a consumer requests a feature whose version/capability is absent from the publication, Gradle may report an error unable to find a matching variant. Check published metadata and the capability requested by the consumer.

## 7. Runtime Optional: Handling Absent Dependencies

A library can design optional integrations using reflection or a provider mechanism so auxiliary components are loaded only when the feature is used. However, you must understand the limitations of this approach.

For example, core code does not directly reference types of the optional library in the public API:

```java
public final class OptionalJsonSupport {
    public boolean isAvailable() {
        try {
            Class.forName("com.google.gson.Gson");
            return true;
        } catch (ClassNotFoundException ex) {
            return false;
        }
    }
}
```

The snippet above checks only whether the caller's class loader can load the `Gson` class. It does not check that Gson's entire dependency tree is complete or that the feature can run successfully.

When actually using an optional library, handle missing dependencies with a clear message:

```java
public final class JsonExporter {
    public byte[] export(String value) {
        try {
            Class<?> gsonType = Class.forName("com.google.gson.Gson");
            Object gson = gsonType.getConstructor().newInstance();
            Object json = gsonType.getMethod("toJson", Object.class)
                .invoke(gson, value);
            return json.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8);
        } catch (ClassNotFoundException ex) {
            throw new IllegalStateException(
                "JSON support is not available. Add Gson to the runtime classpath.",
                ex
            );
        } catch (ReflectiveOperationException ex) {
            throw new IllegalStateException("Cannot initialize JSON support", ex);
        }
    }
}
```

This example illustrates reflection and reporting errors when a library is missing. In real applications, use tested adapters, handle exceptions properly, and consider `ServiceLoader` or modular integration instead of scattering reflection in many places.

Do not use reflection merely to hide a required dependency. If every execution path needs Gson, declare it as a required dependency. Optional is appropriate only when the application can genuinely operate validly without that feature.

## 8. `ServiceLoader` and Plugin Architecture

One way to structure optional integrations is defining an interface in a core module and letting adapter modules provide implementations.

```text
reporting-api
     ^
     |
     +---- reporting-json-adapter
     |          |
     |          +---- JSON library
     |
     +---- reporting-cloud-adapter
                |
                +---- Cloud SDK
```

Applications need only `reporting-api` for core functionality. To export JSON, they add `reporting-json-adapter`; to upload to the cloud, they add the corresponding adapter.

Core interface:

```java
public interface ReportWriter {
    String format();

    byte[] write(String report);
}
```

The JSON adapter implements this interface and declares a dependency on the JSON library in its own module. Implementations can be registered via `META-INF/services` and discovered with `ServiceLoader`:

```java
import java.util.ServiceLoader;

ServiceLoader<ReportWriter> writers = ServiceLoader.load(ReportWriter.class);

for (ReportWriter writer : writers) {
    System.out.println("Available format: " + writer.format());
}
```

If an adapter is not on the runtime classpath, the corresponding service does not appear in the results. The core module can still operate with default functionality.

This design is often cleaner than having one large library pull every SDK into all consumers. Each adapter has its own dependencies and version lifecycle; consumers actively pick the adapters they need.

## 9. Optional Dependencies and Version Conflicts

Optional dependencies can still cause conflicts when a consumer declares them directly or another dependency also requests the same library.

Example:

```text
application
   |
   +---- reporting-library
   |          |
   |          +---- jackson-databind (optional)
   |
   +---- analytics-library
              |
              +---- jackson-databind (required)
```

Because `analytics-library` requires Jackson, the consumer still has Jackson in its dependency graph even though `reporting-library` marked it optional. Optional is not a rule that strips a dependency from the entire graph in all cases; it only prevents the transitive path coming from that library's optional dependency.

If a consumer declares a different version, Maven/Gradle will apply its corresponding resolution mechanism. This can lead to:

- A version being selected other than the version the library was tested with.
- `NoSuchMethodError` or `NoClassDefFoundError` if the runtime classpath is incompatible.
- Different behavior between local and production if dependency resolution is uncontrolled.

Libraries should publish version ranges/constraints or dependency management suitable for the ecosystem, and test against supported versions. Consumers should inspect the dependency tree when conflicts occur.

With Maven:

```bash
mvn dependency:tree
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

These commands help identify which dependency pulls the library in and which version is selected.

## 10. Optional Dependencies and Public API Compatibility

A library should consider optional dependencies from the consumer API perspective, not only from the build perspective.

For example, if a public method returns `JsonNode`, a consumer wanting to compile code calling that method must have Jackson on its compile classpath. If the dependency is marked optional, the consumer must add the dependency itself. This needs to be clearly documented.

If a library changes a dependency from required to optional, some consumers may experience compile or runtime failures if they inadvertently relied on the transitive dependency previously always being present. This is a change that can affect compatibility even though the library's API itself did not change.

Conversely, changing an optional dependency to required can grow consumers' dependency graphs, potentially causing version conflicts or new license/security compliance obligations. Therefore, changing optionality should be reviewed as a distribution contract change.

When releasing a new version, check:

- Does the public API reference types from that dependency?
- Might existing consumers be relying on the transitive dependency?
- Does the feature actually work when the dependency is absent?
- Does runtime load optional classes only when needed?
- Does documentation state the dependencies consumers must declare when enabling the feature?
- Does the new version alter the dependency graph or variant selection?

## 11. Optional Dependencies in JPMS Modules

The Java Platform Module System (JPMS) has the `requires static` directive to express a module needed at compile time yet not required to be present at runtime in the same way as a regular `requires`.

Example in `module-info.java`:

```java
module com.example.reporting {
    requires java.logging;
    requires static com.fasterxml.jackson.databind;
}
```

`requires static` allows the module to compile when the dependency is present on the module path, yet that module is not forced to be resolved at runtime solely because of this directive. If code actually uses classes from that module when running, the module still needs to be present and resolved according to runtime configuration.

This directive belongs to Java's module system, not a direct replacement for Maven `<optional>true</optional>` or Gradle feature variants. Maven/Gradle still manage dependency resolution and publication metadata separately.

## 12. When Should You Use Optional Dependencies?

Optional fits when:

- A library has auxiliary integrations needed by only a subset of consumers.
- An adapter or plugin can be added when an application enables a feature.
- A dependency is needed only on an optional execution path and core still functions without it.
- You want to avoid automatically propagating a large dependency or one with special requirements to every consumer.
- The API and documentation clearly state which extra dependencies consumers must declare when using the feature.

Do not use optional when:

- Every primary execution path needs that dependency.
- The public API requires using types from the dependency without clear guidance for consumers.
- You merely want to hide a dependency from the compile classpath while still needing it at runtime; in that case pick the right configuration such as `implementation`, `compileOnly`, or `runtimeOnly` depending on the situation.
- Using optional to avoid declaring an accurate dependency graph.
- The feature cannot operate safely without the library, yet the code neither checks nor reports a clear error.

## 13. Guidance for Consumers Using Libraries with Optional Features

When integrating a library that has optional dependencies, consumers should:

1. Read the documentation to learn which features require additional artifacts.
2. Determine whether the dependency is needed at compile time or runtime.
3. Declare the dependency directly in the project if using that feature.
4. Check version compatibility with the main library.
5. Inspect the dependency tree to spot version conflicts or dependencies pulled in from other modules.
6. Test both with and without the optional dependency if the application supports both.
7. Ensure packaging/deployment puts the needed dependency on the runtime classpath.

Maven consumer example enabling JSON support:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>reporting-library</artifactId>
    <version>1.0.0</version>
  </dependency>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
  </dependency>
</dependencies>
```

Gradle consumer example using a published feature variant:

```groovy
dependencies {
    implementation('com.example:reporting-library:1.0.0') {
        capabilities {
            requireCapability('com.example:reporting-library-gson-support')
        }
    }
}
```

Consumers need to confirm the capability and metadata exist in the publication. If using Maven or a tool that does not understand Gradle Module Metadata, declare the auxiliary dependency according to the library's documentation.

## 14. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Library project compiles, yet consumer reports `package ... does not exist` | Optional dependency is not propagated down to consumer | Consumer declares the dependency directly if using that API/feature |
| Application compiles, yet runtime reports `ClassNotFoundException` | Optional dependency is missing on the runtime classpath | Add the runtime dependency or corresponding adapter |
| `NoClassDefFoundError` when invoking auxiliary feature | Code references optional class, yet runtime lacks the class or cannot load it | Inspect dependency tree, classpath, and feature initialization |
| Dependency still appears even though library marked it optional | Another module declares the same dependency as required or consumer declares it directly | Inspect the entire dependency graph and dependency propagation paths |
| `implementation` mistaken for optional | `implementation` only limits API compile exposure, does not remove dependency from consumer runtime | Choose an appropriate configuration or feature variant |
| `compileOnly` used for a library needed at runtime | Dependency exists only on the current project's compile classpath | Use `implementation`, `runtimeOnly`, or a feature variant as required |
| Consumer cannot find Gradle feature capability | Feature variant not published or consumer requested wrong capability | Check publication metadata and capability name/version |
| Maven consumer does not see Gradle feature variant | Maven POM does not fully express Gradle variants/capabilities | Declare auxiliary dependencies per Maven documentation |
| Switching a dependency to optional breaks existing consumers | Consumers previously relied on the transitive dependency | Treat this as a contract change, check compatibility, and communicate clearly |
| Optional dependency version conflicts with another module | Dependency added via another path or consumer selects incompatible version | Use dependency insight/tree and manage versions consistently |

## 15. Workflow for Designing and Verifying Optional Dependencies

When adding an optional dependency to a library, follow these steps:

1. **Identify the feature using the dependency:** is that feature genuinely separable from core functionality?
2. **Determine when the dependency is needed:** compile, runtime, or both?
3. **Check the public API:** do types from the dependency appear in public methods, fields, generic signatures, or annotations?
4. **Choose the appropriate mechanism:** Maven `<optional>true</optional>`, Gradle feature variant, or appropriate compile/runtime configuration.
5. **Design behavior when the dependency is absent:** skip the feature, do not register the adapter, or raise a clear error when the user invokes that feature.
6. **Publish and verify metadata:** confirm consumers receive the right required dependencies without receiving unnecessary auxiliary dependencies.
7. **Test consumers:** create a project using only core and a project enabling the optional feature.
8. **Inspect the dependency graph:** use Maven `dependency:tree` or Gradle `dependencies`/`dependencyInsight`.
9. **Document:** clearly list the artifacts and versions to add when enabling each feature.

## 16. Conclusion

Optional dependencies allow a library to provide extra features without forcing every consumer to receive all auxiliary dependencies. In Maven, `<optional>true</optional>` keeps the dependency in the declaring project while preventing automatic propagation down to consumers. Consumers wishing to use that feature must declare the dependency directly.

In Gradle, `api`, `implementation`, `compileOnly`, `compileOnlyApi`, and `runtimeOnly` control classpaths/publication for different purposes; they are not different names for an optional flag. For optional features with clear boundaries, feature variants and capabilities can publish separate functionality for Gradle consumers to request explicitly.

When designing, consider compile classpath, runtime classpath, public API, dependency graph, version conflicts, and publication metadata. A dependency should be optional only when core functionality genuinely works without it, and consumers have clear guidance to add the dependency when enabling the add-on feature.
