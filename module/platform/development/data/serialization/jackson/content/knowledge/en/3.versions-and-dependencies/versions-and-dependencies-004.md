# The Role of BOMs and Dependency Management Tools

A Java application rarely uses just a single Jackson library. Depending on its needs, an application may require `jackson-databind`, `jackson-core`, `jackson-annotations`, a module supporting `java.time`, a YAML reading module, or other format modules. These libraries depend on one another and are generally released along the same version line.

If versions are declared separately for each library, the build configuration easily drifts: `jackson-databind` at one version, `jackson-core` at another, and the date/time module at a third. BOMs and dependency management tools centralize version policy so compatible components are selected consistently and builds remain reproducible.

## 1. What is a dependency and why does version management matter?

A dependency is a library or module that a project needs to compile, test, or run. Dependencies can be declared directly or pulled in indirectly by another dependency.

For example, when a project declares `jackson-databind`, the dependency graph may look conceptually like:

```text
Application
  |
  +-- jackson-databind
  |      +-- jackson-core
  |      +-- jackson-annotations
  |
  +-- jackson-datatype-jsr310
  |
  +-- jackson-dataformat-yaml
```

The edges in the graph represent dependency relationships; the diagram merely illustrates a group of libraries, not an exhaustive list or a guarantee of every dependency edge across all versions.

A dependency declared directly in the build file is a **direct dependency**. A dependency pulled in by another library is a **transitive dependency**. A project might not declare `jackson-core` directly yet still receive it because `jackson-databind` requires that library.

When multiple dependencies request different versions of the same artifact, the build tool must resolve the conflict. If each Jackson module is pinned independently, the graph can end up containing versions that were never tested together. The consequences can be class or method linkage errors at runtime, serialization/deserialization failures, or differing behavior between local development and CI.

## 2. What is a BOM?

BOM stands for **Bill of Materials**. In the Maven ecosystem, a BOM is typically a POM with `packaging` set to `pom`, centralizing compatible dependency version declarations inside a `dependencyManagement` section.

A BOM acts as a version alignment table for a group of libraries. For Jackson, the BOM can manage versions of `jackson-databind`, `jackson-core`, `jackson-annotations`, datatype modules, and dataformat modules belonging to the same release line.

A BOM primarily provides **version management metadata**. Importing a BOM by itself does not mean every library listed in the BOM automatically becomes a dependency on the application's classpath. The project must still declare the libraries it actually needs.

Distinguish two actions:

- **Dependency declaration:** states which libraries the project needs.
- **Dependency management:** states which version or version selection policy should apply when a library is used.

This is the most important distinction when reading a BOM configuration.

## 3. What does the Jackson BOM manage?

Jackson is divided into multiple artifacts. Some common artifacts:

| Artifact | Role |
|---|---|
| `jackson-annotations` | Annotations such as `@JsonProperty`, `@JsonIgnore`, `@JsonCreator` |
| `jackson-core` | Streaming foundation with JSON parser and generator |
| `jackson-databind` | Mapping between JSON and Java objects |
| `jackson-datatype-jsr310` | Support for date/time types in `java.time` |
| `jackson-dataformat-yaml` | Reading and writing YAML data through the Jackson ecosystem |

The artifacts above may live in different Maven groups yet still belong to the same Jackson ecosystem. Therefore, looking solely at `groupId` and assuming modules can take arbitrary versions is unsafe.

When using the Jackson BOM, a project selects a BOM version as a baseline. That BOM provides the corresponding versions for the artifacts it manages. As a result, when adding a new Jackson module, developers typically only need to declare the library coordinates without manually looking up and entering a separate version.

Versions shown in the examples below are for syntax illustration only. When applying them to a project, pick a Jackson version that is still supported and compatible with the application's Java baseline, Spring Boot version, and other libraries.

## 4. Managing dependencies with Maven

Maven separates the project's dependency declarations from version management in `dependencyManagement`.

### 4.1. Importing the Jackson BOM

Place the BOM inside `dependencyManagement` in `pom.xml`:

```xml
<properties>
    <!-- Illustrative version; replace with a version approved by the project. -->
    <jackson.version>2.17.2</jackson.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>${jackson.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Key elements to note:

- `groupId` and `artifactId` identify the BOM to import.
- `version` selects the version metadata set.
- `type` is `pom`, because a BOM is a metadata POM.
- `scope` is `import`, telling Maven to import the BOM's `dependencyManagement` entries into the current dependency management configuration.

`scope=import` is used for POM-type dependencies inside `dependencyManagement`; it is not a runtime or compile scope for an application library.

### 4.2. Declaring libraries the project actually uses

After importing the BOM, declare dependencies normally in the `dependencies` section:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
    </dependency>
</dependencies>
```

The dependencies do not need `<version>` because Maven pulls the managed versions from the BOM. The project still receives only the directly declared libraries along with their transitive dependencies; importing the BOM does not automatically add every Jackson module to the classpath.

If a dependency has a version specified directly in `dependencies`, that direct declaration can diverge from the policy the BOM provides. When the intent is to let the BOM manage versions, omit explicit versions from BOM-managed dependencies.

### 4.3. BOM and dependencyManagement in Maven

`dependencyManagement` can be written directly in a project's POM or receive rules from an imported BOM. It provides default management for dependencies when they appear in the dependency graph.

It does not replace `dependencies`:

```xml
<!-- Manages versions, does not automatically add libraries to the project. -->
<dependencyManagement>
    <dependencies>
        <!-- Dependency management rules go here. -->
    </dependencies>
</dependencyManagement>

<!-- Declares the libraries the project needs to use. -->
<dependencies>
    <!-- Actual dependencies go here. -->
</dependencies>
```

Maven can also use `dependencyManagement` to manage versions of transitive dependencies. Thus, a project can control the version of an artifact pulled in by another library without declaring that artifact as a direct dependency just to set its version.

When multiple BOMs manage the same artifact, or when a parent POM and child POM both declare policies for that artifact, inspect the order and precedence of Maven rules. Do not import multiple overlapping BOMs and assume the BOM with the higher version number always wins. Inspect the effective POM and dependency tree to see which version Maven actually applies.

## 5. Managing dependencies with Gradle

Gradle has a platform mechanism for consuming BOMs. A platform injects dependency constraints into a configuration's dependency resolution.

### 5.1. Using platform with the Jackson BOM

Example with Gradle Groovy DSL:

```groovy
dependencies {
    implementation platform('com.fasterxml.jackson:jackson-bom:2.17.2')

    implementation 'com.fasterxml.jackson.core:jackson-databind'
    implementation 'com.fasterxml.jackson.datatype:jackson-datatype-jsr310'
    implementation 'com.fasterxml.jackson.dataformat:jackson-dataformat-yaml'
}
```

The Kotlin DSL example has an equivalent syntax:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
}
```

`platform(...)` adds the BOM's constraints to the dependency graph. It does not automatically declare all Jackson modules as project dependencies. The `implementation` lines still express the libraries the application needs to use.

### 5.2. Platform and enforcedPlatform

Gradle provides two common ways to consume a platform:

- `platform(...)` introduces version constraints from the BOM into resolution. This is usually the right starting choice because it still allows Gradle to apply version resolution rules and other constraints in the graph.
- `enforcedPlatform(...)` enforces versions from the platform more strongly and can override other version requests. When published via a library's metadata, an enforced version policy can affect consumers of that library.

Do not choose `enforcedPlatform` just to "be sure every place uses the same version." It can impose decisions across the dependency graph of consuming modules. Use it only when the project genuinely requires strict version enforcement and its impact scope is understood.

If a single artifact needs tight constraints, Gradle also offers dependency constraints and rich version constraints such as `strictly`, `prefer`, or `reject`. However, for a suite of Jackson modules released together, managing them with a BOM expresses alignment intent much more clearly than placing manual constraints on each artifact.

## 6. Spring Boot BOM and Jackson BOM

In a Spring Boot application, Spring Boot's BOM typically already manages versions for many third-party libraries, including Jackson modules suited to the Spring Boot line in use.

For example, with Maven, a project may inherit from `spring-boot-starter-parent`, or import the `spring-boot-dependencies` BOM if not using a parent POM. With Gradle, a project can use the dependency management mechanism configured with Spring Boot or a native Gradle platform.

When the Spring Boot BOM already manages Jackson, it is usually unnecessary to import a separate Jackson BOM. Importing another BOM can create two policy sources both managing `jackson-core`, `jackson-databind`, or other modules. If Jackson must be upgraded beyond the version managed by Spring Boot, review Spring Boot's compatibility matrix and all Jackson modules, then configure an intentional override.

Maven example when not inheriting from the Spring Boot parent:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

With that in place, dependencies managed by the Spring Boot BOM can be declared without separate versions. The `${spring-boot.version}` value must be defined appropriately in the POM.

Gradle native platform example:

```groovy
dependencies {
    implementation platform("org.springframework.boot:spring-boot-dependencies:${springBootVersion}")
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

In a real project, follow one consistent dependency management mechanism already configured for Spring Boot. Do not add a second Jackson BOM merely to repeat versions that the Boot BOM already manages.

## 7. How does a BOM differ from a version catalog and a lockfile?

These three concepts often appear together yet solve different problems.

| Mechanism | Role | Automatically adds libraries to classpath? |
|---|---|---|
| BOM / platform | Provides version policy or constraints for a group of dependencies | No; the project still declares needed dependencies |
| Gradle version catalog | Defines aliases for coordinates, versions, and plugins to make build files cleaner and centralized | No; aliases are only used when declaring dependencies/plugins |
| Dependency lockfile | Records resolved versions so subsequent builds maintain stable results per lock | No; locks do not replace dependency declarations |

For example, a version catalog can define an alias `jackson-databind` so build files do not repeat coordinate strings. Yet an alias by itself is not a BOM and does not automatically align all transitive Jackson dependencies. You can define an alias for the BOM itself and pass that alias into `platform(...)`.

A lockfile also plays a distinct role: a BOM describes the desired version policy, whereas a lockfile records the result selected for a configuration or dependency graph. When updating a BOM, the lockfile may need a controlled update to reflect the new graph.

## 8. Why keep Jackson module versions synchronized?

Jackson modules cooperate via APIs and SPIs. `jackson-databind` uses the `jackson-core` foundation and metadata from `jackson-annotations`; modules like `jackson-datatype-jsr310` plug into Databind to supply serializers/deserializers for additional data types.

If modules do not belong to the same compatible version set, issues such as the following can arise:

- `NoSuchMethodError` or `NoClassDefFoundError` when runtime encounters an API missing from the actually loaded class version.
- Modules failing to register or behave as expected due to API/SPI differences.
- Serialization/deserialization results differing between developer machines, test environments, and production because the dependency graph resolves differently.
- Bugs appearing only in a rarely tested code path, making root cause analysis harder.

A BOM reduces version skew risk by supplying a version set intended to work together. A BOM does not guarantee that every version of every external library is compatible; the project must still pick a BOM compatible with Java, Spring Boot, and remaining dependencies.

## 9. Inspecting the dependency graph on conflicts

When encountering runtime errors or suspecting a Jackson module is being pulled in at the wrong version, inspect the dependency graph resolved by the build tool.

### 9.1. Maven

View Jackson dependencies in the graph:

```bash
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson
```

View the POM after Maven merges parent POMs, profiles, and dependency management:

```bash
./mvnw help:effective-pom
```

`dependency:tree` shows which branch a dependency comes from and which version was selected. `effective-pom` helps verify which BOM or parent POM supplies the management rules. When focus is needed, redirect effective POM output to a file and search for `jackson-databind`, `jackson-core`, or `jackson-bom`.

### 9.2. Gradle

View the runtime dependency graph:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Trace why Gradle selected a specific version:

```bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

`dependencyInsight` is helpful because it reveals version requests, constraints, and the selection reason. When an error appears only at compile or test time, inspect the corresponding configuration such as `compileClasspath` or `testRuntimeClasspath` instead of assuming `runtimeClasspath` represents all cases.

### 9.3. Conflict resolution workflow

When seeing out-of-sync Jackson module versions, proceed step by step:

1. Identify which module has a differing version and which configuration uses it.
2. Trace back the dependency pulling that version into the graph.
3. Check whether the project uses the Jackson BOM or Spring Boot BOM, and which rule is actually in effect.
4. Remove unnecessary per-dependency versions or fix the BOM/constraint policy at the proper management source.
5. Re-run the dependency report to confirm the graph selects the desired versions.
6. Run compilation and relevant tests to confirm the change does not break integrations.

Do not resolve conflicts by adding the same artifact dependency in multiple places with different versions. That approach makes configuration confusing and fails to address the root source of version conflict.

## 10. Common mistakes

### 10.1. Thinking importing a BOM adds all libraries

Importing a BOM only imports management policy. If code uses `JavaTimeModule`, the project still needs the `jackson-datatype-jsr310` dependency (directly or via another suitable dependency). Importing the BOM alone does not provide the `JavaTimeModule` class.

### 10.2. Setting individual versions per module despite using a BOM

Once a project selects a BOM as its management source, pinning an individual version on one module can introduce version skew. Override only with a clear technical reason and after verifying compatibility.

### 10.3. Importing multiple BOMs without checking precedence

An artifact can be managed by multiple BOMs. Do not infer the outcome solely from file order or visible version numbers. Use `effective-pom`, `dependency:tree`, or `dependencyInsight` to confirm the actual result.

### 10.4. Confusing a version catalog with dependency constraints

A version catalog helps name and centralize declarations. It does not replace a BOM or version resolution mechanism. When an entire artifact group and transitive dependencies need alignment, use an appropriate platform/BOM or constraints.

### 10.5. Using enforcedPlatform as a cure-all for every conflict

`enforcedPlatform` can enforce versions more broadly across the graph than expected, especially when metadata propagates to library consumers. Use it only when strict version enforcement is a genuine requirement; otherwise prefer `platform` and explicit constraint management.

## 11. Choosing the right management approach for the project

| Context | Appropriate approach |
|---|---|
| Java project directly using multiple Jackson modules | Import the Jackson BOM via Maven or Gradle platform |
| Spring Boot project using standard starters | Prefer the BOM/dependency management already provided by Spring Boot |
| Project needing to add a Jackson module while keeping the current version set | Declare the new module and let the existing BOM manage its version |
| Project needing to upgrade Jackson independently of Spring Boot's managed version | Verify compatibility, then apply an intentional override at a single centralized management source |
| Gradle build needing readable dependency aliases | Use a version catalog, optionally combined with a platform |
| CI requiring reproducible dependency graphs | Combine version policy with appropriate dependency locking |

When a project has multiple Gradle modules or multiple Maven child POMs, place the version policy at the appropriate shared management level so modules do not independently pick different Jackson sets. Child modules still declare the exact dependencies they use; the central configuration is responsible for version policy.

## 12. Key takeaways

A BOM is metadata describing a compatible set of dependency versions. Maven imports a BOM via `dependencyManagement` with `type=pom` and `scope=import`; Gradle consumes a BOM via `platform(...)` or `enforcedPlatform(...)`. Both tools still require the project to declare the libraries it actually needs.

With Jackson, a BOM keeps modules such as Databind, Core, Annotations, datatype, and dataformat under a single version policy. In Spring Boot applications, inspect Spring Boot's BOM first because it usually already manages Jackson. When conflicts occur, read the dependency graph and effective configuration to locate the true version source, then fix it at the management source rather than scattering piecemeal versions.
