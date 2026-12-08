# Adding External Libraries and Explaining the Dependency Graph

A Java application typically uses published libraries rather than implementing every feature from scratch. Libraries can support JSON processing, HTTP calls, logging, database access, testing, or working with dates and times. When adding a library, the build tool must know where the artifact resides, which version is selected, what components need to be downloaded, and which other libraries are pulled in along with it.

Those relationships form the **dependency graph**. Understanding the graph helps answer practical questions: Why does the build download a JAR I did not declare? When two libraries require different versions, which one does the build choose? Why does compilation succeed while runtime reports missing classes? How do we find the path causing a dependency to appear?

This lesson explains how to add external libraries with Gradle and Maven, read dependency coordinates, distinguish direct and transitive dependencies, understand scopes/configurations, inspect the graph, handle version conflicts, and verify that the build uses the right libraries.

## 1. What Is an External Library?

An external library is packaged and published code intended for use by other projects, typically in the form of a JAR in the Java ecosystem.

For example, a library might provide:

- APIs for processing JSON or XML.
- An HTTP client for calling services.
- A logging framework.
- A JDBC driver for connecting to a database.
- Utilities for collections, date/time, or validation.
- An application framework.
- Testing tools.
- Annotation processors or compiler extensions.

Instead of writing a JSON converter yourself, a project can use Jackson. Instead of building an HTTP client from scratch, a project can use a library suited to the framework in use.

Libraries are usually downloaded from repositories such as Maven Central or internal repositories. Gradle and Maven read metadata to locate artifacts, determine transitive dependencies, and download the necessary files.

## 2. Dependency Coordinates: Identifying the Right Library

In the Maven ecosystem, an artifact is usually identified by these components:

- **groupId**: namespace or publishing organization.
- **artifactId**: artifact name.
- **version**: specific version.
- **type/extension**: file type, usually JAR or POM.
- **classifier**: additional variant if applicable, such as `sources` or `javadoc`.

Example coordinates:

```text
com.fasterxml.jackson.core:jackson-databind:2.17.2
```

| Component | Value |
|---|---|
| groupId | com.fasterxml.jackson.core |
| artifactId | jackson-databind |
| version | 2.17.2 |
| common type | jar |

Coordinates are commonly written as `groupId:artifactId:version`. Do not rely solely on library names. Many artifacts have similar names, share the same name under a different group, or are published by different organizations. When adding a dependency, verify the coordinates from official documentation or a trusted repository.

### A Repository Is Where Artifacts Are Stored

A repository is a server or service storing metadata and artifacts. Examples:

- Maven Central.
- Gradle Plugin Portal for Gradle plugins.
- A company's private repository.
- A repository managed by a framework or vendor.

Declaring a dependency and declaring a repository are two separate things. The dependency states which artifact the project needs; the repository tells the build tool where to find the artifact.

Gradle example:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

Maven example:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
```

For Maven Central, Maven can typically locate artifacts without declaring a separate repository in the POM. Gradle requires repositories to be configured in build/settings files according to project policy.

## 3. Direct Dependencies and Transitive Dependencies

A **direct dependency** is a library explicitly declared by the project in its build file.

A **transitive dependency** is a library pulled in because another dependency requires it.

Example:

```text
Application
  |
  +-- jackson-databind
  |      |
  |      +-- jackson-core
  |      |
  |      +-- jackson-annotations
  |
  +-- slf4j-api
```

In the diagram:

- The application declares `jackson-databind` directly.
- `jackson-core` and `jackson-annotations` are pulled in indirectly per Jackson's metadata.
- `slf4j-api` is another direct dependency.

When Gradle or Maven resolves dependencies, they build the graph from direct declarations and each artifact's metadata. A single library can appear through multiple different paths.

### Why Do You Need to Know Transitive Dependencies?

If a build downloads a JAR the team does not remember adding, it may be a transitive dependency. If a library appears via two paths with two requested versions, the build tool must apply version selection rules. If a parent dependency is removed, dependencies pulled in solely via that path may disappear.

Do not directly declare a library just because you see it in the graph without understanding its purpose. However, if the project's source code directly imports that library's API, declare it as a direct dependency instead of relying on another dependency accidentally pulling it in.

## 4. What Does the Dependency Graph Represent?

The dependency graph represents modules and the dependency relationships between them. Each node is a module/artifact; each edge indicates that one module requires another.

Example:

```text
:shop-app
  |
  +-- jackson-databind:2.17.2
  |       |
  |       +-- jackson-core
  |       |
  |       +-- jackson-annotations
  |
  +-- httpclient5
          |
          +-- httpcore5
          |
          +-- slf4j-api
```

This is an illustrative graph, not the output of a specific build. Actual metadata and selected versions depend on artifact versions, repositories, and resolution rules.

An edge can carry information such as:

- Which module requested the dependency.
- The requested version.
- The scope or configuration to which the dependency belongs.
- The selected version after conflict resolution.
- Constraints or platforms affecting the result.
- Whether the dependency was excluded or substituted.

The graph is not just a list of JARs. It explains why a module appears and which path brought it onto the classpath.

The same library can be a direct dependency in project A but a transitive dependency in project B. The classification depends on the position being examined in the graph.

## 5. Adding Libraries with Gradle Groovy DSL

In Gradle, dependencies are commonly declared in the `dependencies` block of `build.gradle`.

Example:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

After adding, run:

```bash
./gradlew compileJava
```

Gradle resolves the compile classpath and downloads the required artifacts if not already cached.

To run tests:

```bash
./gradlew test
```

Gradle also resolves dependencies belonging to the test classpath according to the corresponding configuration.

Once the dependency is added and the classpath is configured, source code can import the library's API:

```java
import org.apache.commons.lang3.StringUtils;

public class NameFormatter {
    public String normalize(String name) {
        return StringUtils.trimToEmpty(name);
    }
}
```

If the dependency is on the right compile classpath, the compiler can find the `StringUtils` class. If mistakenly declared in a configuration meant only for runtime or tests, compilation may report missing package/class errors.

## 6. Adding Libraries with Gradle Kotlin DSL

If the project uses `build.gradle.kts`, the corresponding syntax is:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

Use syntax matching the project's DSL. Do not mechanically mix Groovy syntax into Kotlin DSL.

- `build.gradle` typically uses Groovy DSL.
- `build.gradle.kts` uses Kotlin DSL.
- `settings.gradle` or `settings.gradle.kts` configures the build and repositories in the corresponding scope.

Dependency coordinates may be identical, but how they are expressed in the build script differs.

## 7. Using Gradle Version Catalog

Version Catalog centralizes aliases and versions in `gradle/libs.versions.toml`. This is useful when multiple modules use the same libraries.

Example:

```toml
[versions]
commonsLang = "3.17.0"

[libraries]
commons-lang3 = {
    module = "org.apache.commons:commons-lang3",
    version.ref = "commonsLang"
}
```

In `build.gradle`:

```groovy
dependencies {
    implementation libs.commons.lang3
}
```

In `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

Gradle generates accessors from aliases. IDEs can support autocomplete.

Version Catalog only centralizes alias and version declarations. It does not automatically add all libraries to the classpath. Modules must still declare dependencies inside `dependencies`. A catalog also does not lock all transitive dependencies; if resolution results need pinning, use dependency locking or an appropriate management mechanism.

## 8. Adding Libraries with Maven

Maven declares dependencies in the `dependencies` section of `pom.xml`.

Example:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>shop-app</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</project>
```

When running:

```bash
mvn compile
```

Maven resolves dependencies needed for the compile lifecycle and places artifacts onto the compile classpath.

Run tests:

```bash
mvn test
```

Maven additionally resolves `test`-scoped dependencies and plugins required for the lifecycle.

Maven also supports `type`, `classifier`, `scope`, `optional`, and `exclusions`. Not every dependency needs only the three fields `groupId`, `artifactId`, and `version`.

## 9. Gradle Configurations and Maven Scopes

Gradle and Maven classify dependencies by intended usage, though their models are not completely identical.

### Common Gradle Configurations

| Configuration | Purpose |
|---|---|
| implementation | Dependency used for compile/runtime implementation of the module |
| api | Dependency exposed on the library's compile API when using the java-library plugin |
| compileOnly | Needed at compile time but excluded from runtime classpath |
| runtimeOnly | Needed only when running the application |
| testImplementation | Dependency used to compile and run tests |
| testRuntimeOnly | Needed only when running tests |
| annotationProcessor | Processor used during compilation |
| testAnnotationProcessor | Processor used when compiling tests |

Example:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    compileOnly 'org.projectlombok:lombok:1.18.34'
    annotationProcessor 'org.projectlombok:lombok:1.18.34'

    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.3'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}
```

Exact configurations depend on the applied plugins. With the Java plugin and `java-library` plugin, common configurations are pre-created.

### Common Maven Scopes

| Scope | Main Source Compile | Application Runtime | Test | Propagated to Consumers |
|---|---:|---:|---:|---|
| compile | Yes | Yes | Yes | Yes |
| provided | Yes | Not on normal runtime classpath | Yes | Not propagated like normal compile dependencies |
| runtime | No | Yes | Yes | Yes per scope rules |
| test | No | No | Yes | No |
| system | Yes | Not via repository resolution | Yes | Not propagated like normal dependencies |
| import | Used in dependencyManagement with type pom | Not a regular dependency scope | Depends on version management | Imports dependency management |

Maven scopes determine which classpaths/lifecycles a dependency is used in and how it propagates to consumers. Check specific Maven rules when combining scopes across multiple levels.

### Choosing the Right Scope/Configuration

- Libraries imported by main source code: Gradle `implementation` or `api` depending on public API; Maven `compile`.
- JUnit used only in tests: Gradle `testImplementation`; Maven `test`.
- JDBC driver needed only at runtime: Gradle `runtimeOnly`; Maven `runtime`.
- Annotation processors: Gradle `annotationProcessor` or `testAnnotationProcessor` depending on source set.
- APIs exposed by a library in public signatures: Gradle `api` with the `java-library` plugin if consumers need that dependency on the compile classpath.

Choosing the wrong scope can cause compile or runtime errors even when the dependency has been declared.

## 10. When to Use api vs. implementation in Gradle?

For applications, `implementation` is usually the right choice for the module's internal libraries. For libraries used by consumers, distinguish whether a dependency belongs to the public API or implementation details.

Example library module with a public API:

```java
import com.google.common.collect.ImmutableList;

public class ProductCatalog {
    public ImmutableList<String> productNames() {
        return ImmutableList.of("Book", "Pen");
    }
}
```

The `ImmutableList` type appears in a public method signature. Consumers compiling code that uses this API need to see Guava on their compile classpath. In the `java-library` plugin, you can declare:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'com.google.guava:guava:33.3.1-jre'
}
```

If Guava is only used inside the implementation and does not appear in the public API, `implementation` can be used:

```groovy
dependencies {
    implementation 'com.google.guava:guava:33.3.1-jre'
}
```

`implementation` avoids unnecessarily exposing compile dependencies to consumers. This reduces classpath size and limits API coupling between modules.

Do not use `api` just so consumers can see everything. Determine which types truly belong to the public API.

## 11. How Do Transitive Dependencies Work?

Suppose a project declares library A:

```text
application
  |
  +-- library-A:1.0
         |
         +-- library-B:2.0
         |
         +-- library-C:3.1
                |
                +-- library-D:1.5
```

The build tool reads A's metadata and learns A requires B and C. C's metadata in turn requires D. The graph expands until all required dependencies are resolved.

The application does not necessarily have to declare B, C, and D if it only uses A's API. However, if application source code directly imports B, B should be declared directly to accurately reflect the source code's dependencies.

### Transitive Dependencies Can Be Excluded

If a dependency pulls in an unnecessary module or causes a conflict, exclusions can be used. However, removing a dependency is only safe when you know that module is unnecessary at runtime or provided by another means.

Gradle:

```groovy
dependencies {
    implementation('com.example:legacy-client:1.4.0') {
        exclude group: 'commons-logging', module: 'commons-logging'
    }
}
```

Maven:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>1.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>commons-logging</groupId>
            <artifactId>commons-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

An exclusion is attached to a dependency edge/path. If the same module is still pulled in via another path, it can continue appearing in the graph.

## 12. A Dependency Can Be Requested via Multiple Paths

Example:

```text
app
  |
  +-- library-A:1.0
  |      |
  |      +-- common-utils:1.4
  |
  +-- library-B:2.0
         |
         +-- common-utils:2.1
```

Both A and B require `common-utils`, but in different versions. The build tool must pick one version or report a conflict depending on rules and configuration.

Distinguish between:

- Requested version: the version requested by a dependency.
- Selected version: the final version chosen by the build tool after resolution.
- Constraint: a version limit or suggestion.
- Platform/BOM: a centrally managed set of versions.
- Lock state: recorded versions for reuse.

A good graph report shows both the request paths and the final selected version.

## 13. How Does Gradle Handle Version Conflicts?

Gradle builds the graph and applies conflict resolution. When the same module is requested via multiple paths, Gradle usually chooses the higher version by default rules. However, constraints, platforms, rich versions, resolution rules, or dependency substitutions can affect the outcome.

Example:

```groovy
dependencies {
    implementation 'com.example:common-utils:1.4'
    implementation 'com.example:report-client:2.0'
}
```

Suppose `report-client` also requests `common-utils:2.1`. Gradle can select `common-utils:2.1` under default rules if no other constraints apply.

Do not assume the selected version based solely on the first declared line. Use `dependencyInsight` to see why.

### Constraints

Constraints can be added to guide resolution:

```groovy
dependencies {
    implementation 'com.example:report-client:2.0'

    constraints {
        implementation('com.example:common-utils:2.1') {
            because 'Keep version compatible with tested consumers'
        }
    }
}
```

A constraint affects the version when the module is brought into the graph; it does not add the module itself like a regular dependency.

### Platform/BOM

If multiple artifacts belong to the same library suite, a platform/BOM helps align versions:

```groovy
dependencies {
    implementation platform('com.fasterxml.jackson:jackson-bom:2.17.2')
    implementation 'com.fasterxml.jackson.core:jackson-databind'
    implementation 'com.fasterxml.jackson.datatype:jackson-datatype-jsr310'
}
```

The BOM manages Jackson module versions. Dependencies still need to be declared to be added to the classpath.

Do not use `force` as the default fix. Forcing a version can break compatibility assumptions of other dependencies. Before using it, check the graph, release notes, and tests. Prefer platforms, constraints, or upgrading parent dependencies to compatible version sets.

## 14. How Does Maven Handle Version Conflicts?

Maven uses dependency mediation rules. When the same artifact appears on multiple paths with different versions, Maven typically picks the version nearest to the project in the dependency tree (nearest definition). If two versions are at the same depth, declaration order can decide the choice.

Example:

```text
app
  |
  +-- library-A:1.0
  |      |
  |      +-- common-utils:1.4
  |
  +-- library-B:2.0
         |
         +-- common-utils:2.1
```

If two paths have equal depth, dependency declaration order can affect the selected version. Therefore, do not rely on implicit ordering to manage versions.

### dependencyManagement

Maven can manage versions centrally:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>common-utils</artifactId>
            <version>2.1</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`dependencyManagement` manages the version/scope when the corresponding dependency is declared; it does not automatically add every artifact to the classpath.

If the dependency needs to be added, still declare it in `dependencies`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>common-utils</artifactId>
    </dependency>
</dependencies>
```

### BOM Import

Maven can import a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.17.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Jackson dependencies can then omit declaring a separate version if the BOM manages those artifacts.

## 15. Exclusions and Optional Dependencies in Maven

Maven supports exclusions on a dependency:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>1.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>commons-logging</groupId>
            <artifactId>commons-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

An exclusion removes the artifact from that dependency's transitive path. If the artifact is requested through another dependency, it can still appear.

A dependency declared as `optional` in Maven does not automatically propagate like a normal dependency to consumers. Consumers must declare it themselves if they want to use it.

Example in a library:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>optional-integration</artifactId>
    <version>1.2.0</version>
    <optional>true</optional>
</dependency>
```

`optional` fits integration features that not every consumer needs. Do not use `optional` to hide a mandatory runtime dependency; if the implementation always needs that library, consumers may lack classes at runtime.

## 16. Reading the Dependency Graph in Gradle

Basic command:

```bash
./gradlew dependencies
```

This command displays the dependency report for the current project's configurations.

In a multi-project build, a project can be specified:

```bash
./gradlew :app:dependencies
```

Specify a configuration:

```bash
./gradlew :app:dependencies --configuration compileClasspath
```

Some useful configurations:

- compileClasspath.
- runtimeClasspath.
- testCompileClasspath.
- testRuntimeClasspath.
- annotationProcessor.

Configuration names may differ if the project uses custom plugins or source sets.

Illustrative output example:

```text
compileClasspath
+--- org.apache.commons:commons-lang3:3.17.0
+--- com.fasterxml.jackson.core:jackson-databind:2.17.2
|    +--- com.fasterxml.jackson.core:jackson-annotations:2.17.2
|    \--- com.fasterxml.jackson.core:jackson-core:2.17.2
\--- org.slf4j:slf4j-api:2.0.16
```

Common symbols:

- `+---` indicates a dependency branch.
- `|` shows a branch continuing on subsequent lines.
- `\---` indicates the last branch at the displayed level.
- Versions may include selection or conflict information in actual output.

Read from the root configuration down to child dependencies. If an artifact appears multiple times, check the version and selection reason.

## 17. Gradle dependencyInsight: Finding Why a Library Appears

When investigating a specific module:

```bash
./gradlew :app:dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

This command focuses on the queried module and reports:

- Dependency paths requesting the module.
- Requested versions.
- Selected version.
- Influencing constraints or rules.
- Why Gradle selected the final version.

It can be used for `compileClasspath` or `runtimeClasspath` depending on the error under investigation.

- Compile reports a missing method: inspect `compileClasspath` and the selected version.
- Runtime reports `NoSuchMethodError`: inspect `runtimeClasspath` and check the actual version.
- A dependency appears unexpectedly: check the paths pulling it in.

`dependencyInsight` is a resolution explanation tool, not an automatic dependency fixer.

## 18. Reading the Dependency Graph in Maven

Basic command:

```bash
mvn dependency:tree
```

More details can be viewed:

```bash
mvn dependency:tree -Dverbose
```

To filter by artifact:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

You can filter by scope or package group depending on the parameters of the dependency plugin in use.

Example output:

```text
com.example:shop-app:jar:1.0.0
+- org.apache.commons:commons-lang3:jar:3.17.0:compile
\- com.example:report-client:jar:2.0.0:compile
   \- com.example:common-utils:jar:2.1:compile
```

The output shows the root project, direct dependencies, and transitive dependencies. With `-Dverbose`, Maven can show dependencies omitted due to conflicts or mediation rules.

### Viewing the Effective POM

```bash
mvn help:effective-pom
```

The effective POM shows the result after Maven applies the parent POM, properties, profiles, and dependency/plugin management. When versions are managed in the parent, a module's POM file may not directly show the final version.

The dependency tree shows the resolved graph; the effective POM helps understand the merged Maven configuration.

## 19. Distinguishing the Compile Graph and Runtime Graph

An application can use different dependencies at compile time versus runtime.

```text
Compile classpath
  +-- application API
  +-- annotation/API types
  +-- compile-time library

Runtime classpath
  +-- application runtime library
  +-- JDBC driver
  +-- logging implementation
  +-- runtime transitive dependency
```

A library might not be needed at compile time but needed at runtime. Conversely, an annotation processor or compile-only API might not be needed at runtime.

### Compile Errors and Runtime Errors Differ

- `package does not exist`: the dependency may be missing from the compile classpath.
- `cannot find symbol`: the class/method does not exist in the compiled version or the import is wrong.
- `ClassNotFoundException`: the class could not be found when requested by a classloader.
- `NoClassDefFoundError`: a needed class could not be loaded during runtime/linking.
- `NoSuchMethodError`: code was compiled against a different API version than what is present at runtime.
- `NoSuchFieldError`: similar, but related to a field.

Do not add arbitrary JARs just to make errors go away. Identify which artifact owns the class and inspect the relevant classpath graph.

## 20. Why Does the IDE Still Report Errors After Adding a Library?

Several possible causes:

- The dependency was added to the build file, but the IDE has not synced/reimported the project.
- Editing the wrong build file or module.
- Declaring the wrong configuration/scope.
- Repository unreachable.
- Coordinates or version do not exist.
- Dependency resolution failed.
- IDE uses a different JDK or project model.
- Source code imports a class from a different artifact than the one added.

How to handle:

1. Read the full Gradle/Maven error.
2. Run the compile task or Maven compile to verify via the build tool.
3. View the dependency report of the exact module/configuration.
4. Check repositories and coordinates.
5. Sync/reimport the IDE after the build file is valid.

If the command-line build passes while the IDE errors, focus on IDE project sync, JDK, and module imports. If the command-line build also fails, investigate the build file or repository first.

## 21. Adding Dependencies to the Right Module in a Multi-Module Build

Suppose the project has:

```text
shop/
  settings.gradle
  app/
    build.gradle
  domain/
    build.gradle
  persistence/
    build.gradle
```

If sources in `persistence` import a JDBC driver or ORM API, the dependency should be declared in the `persistence` module. If `app` directly imports a JSON library, the dependency should reside in `app`, unless provided through another module's API by explicit design.

Root settings:

```groovy
rootProject.name = 'shop'
include 'app', 'domain', 'persistence'
```

In `persistence/build.gradle`:

```groovy
dependencies {
    implementation 'org.postgresql:postgresql:42.7.4'
}
```

In `app/build.gradle`:

```groovy
dependencies {
    implementation project(':domain')
    implementation project(':persistence')
}
```

Do not add all dependencies to the root project just for convenience. The root typically manages plugins, versions, or conventions; the module containing the code that uses the library is the right place to declare the dependency.

## 22. Project Dependencies vs. External Dependencies

Two common dependency types:

**External dependency** is an artifact downloaded from a repository:

```groovy
implementation 'org.apache.commons:commons-lang3:3.17.0'
```

**Project dependency** is a relationship between projects within the same Gradle build:

```groovy
implementation project(':domain')
```

In a Maven reactor, a module can depend on another module using the corresponding `groupId`/`artifactId`/`version` coordinates, and the reactor orders the build according to that relationship.

When inspecting the graph, distinguish internal modules from external artifacts. Internal modules can introduce additional external dependencies of their own, expanding the overall graph.

## 23. Using a Maven BOM to Manage a Group of Libraries

A BOM (Bill of Materials) is a POM that acts as version management for a group of related dependencies. It commonly prevents each module from using incompatible versions.

Maven example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.17.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
```

A BOM provides version management. It does not automatically add all modules to the project. Only dependencies declared in `dependencies` are added to the graph.

A BOM is useful when multiple artifacts belong to the same framework/library family, a vendor publishes a compatible version set, or multiple modules need matching versions. Do not import multiple BOMs with conflicting versions without understanding `dependencyManagement` precedence.

## 24. Gradle Platforms and BOMs

Gradle can import a Maven BOM via `platform`:

```groovy
dependencies {
    implementation platform('com.fasterxml.jackson:jackson-bom:2.17.2')

    implementation 'com.fasterxml.jackson.core:jackson-databind'
    implementation 'com.fasterxml.jackson.datatype:jackson-datatype-jsr310'
}
```

`enforcedPlatform` can be used when wanting to enforce managed versions more strongly in the graph, but caution is needed because it can override consumer version choices.

Normally, `platform` is the right choice for sharing constraints while still allowing resolution to apply general rules. Use `enforcedPlatform` only when policy strictly requires modules to follow the specified versions.

## 25. Gradle Constraints and Rich Versions

A dependency constraint can describe a desired version or restriction for a module:

```groovy
dependencies {
    constraints {
        implementation('com.example:common-utils') {
            version {
                strictly '2.1.0'
            }
            because 'Keep version compatible with tested consumers'
        }
    }
}
```

Rich version concepts can include:

- `require`: requires a version or range.
- `strictly`: strict limit, preventing resolution from exceeding the condition.
- `prefer`: prefers a version if other conditions allow.
- `reject`: rejects an unacceptable version or range.

Exact syntax differs between Groovy and Kotlin DSL. Check the Gradle version and corresponding documentation.

Constraints influence resolution when the module appears in the graph. They do not automatically add the module to the graph like a normal dependency.

## 26. Checking Unused or Misused Dependencies

Declaring too many dependencies can bloat the build, increase the security surface area, and hurt maintainability. However, do not delete a dependency just because a single source search finds no import: a library may be used via reflection, service loader, annotation processor, or runtime configuration.

Some tools supporting dependency analysis:

- Gradle dependency report and `dependencyInsight`.
- Maven `dependency:tree`.
- Maven `dependency:analyze`.
- IDE dependency analyzers.
- Static analysis or software composition analysis tools.

Maven:

```bash
mvn dependency:analyze
```

This command helps find dependencies declared but not directly used according to the plugin's bytecode/source analysis. Results may have false positives/false negatives with reflection, generated code, or framework conventions.

Use the report as a signal for review, not to automatically delete dependencies without checking runtime behavior.

## 27. Workflow for Resolving Version Conflict Errors

When seeing two versions of the same module:

1. Identify the conflicting module.
2. Use Gradle `dependencyInsight` or Maven `dependency:tree` to find all request paths.
3. Identify which dependencies are pulling the old/new versions.
4. Check release notes and compatibility of the involved libraries.
5. Prefer upgrading parent dependencies to compatible versions if available.
6. If needed, use a BOM, constraint, or `dependencyManagement` to align.
7. Only use exclusions when knowing the excluded dependency is no longer needed or is replaced.
8. Run compile, unit tests, and relevant integration tests.
9. Inspect `runtimeClasspath` and packaged artifacts.
10. Document the reason for the version choice so the team understands the decision.

A higher version is not always compatible. Major releases may have breaking changes. A lower version might be what the framework requires or has been tested against. Balance compatibility, security, and support policies.

## 28. Common Errors When Adding Dependencies

| Error | Possible Cause | How to Check |
|---|---|---|
| Could not find artifact | Wrong coordinates/version or missing from repository | Verify coordinates and repositories |
| Could not resolve dependency | Network, proxy, auth, or metadata conflict | Read resolution error, check repository |
| Package does not exist | Dependency not on compile classpath | Check configuration/scope |
| NoClassDefFoundError | Runtime classpath missing artifact/class | Inspect runtime dependency graph |
| NoSuchMethodError | Compile and runtime versions incompatible | Compare compile/runtime graphs |
| Duplicate classes | Multiple artifacts contain duplicate classes | Inspect dependency tree and packaging |
| Unsupported class file version | JDK/runtime does not support the bytecode | Check Java version/toolchain |
| Version conflict | Multiple paths request different versions | `dependencyInsight` or `dependency:tree` |
| IDE does not recognize library | Not synced or wrong module imported | Reimport project, run CLI build |
| Build passes locally, fails in CI | Different caches, repositories, JDKs, or secrets | Compare environments and logs |

## 29. Practical Example: Adding a JSON Library with Gradle

Suppose the application needs Jackson for JSON conversion.

### Step 1: Identify the Artifact

Choose the primary artifact needed and verify coordinates from an official source:

```text
com.fasterxml.jackson.core:jackson-databind
```

Choose a version compatible with the JDK and the remaining Jackson modules.

### Step 2: Declare Repository and Dependency

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

### Step 3: Compile and Inspect the Graph

```bash
./gradlew compileJava
./gradlew dependencies --configuration compileClasspath
```

The graph will show `jackson-databind` and its transitive dependencies per the resolved metadata/versions.

### Step 4: Use the API

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class JsonWriter {
    private final ObjectMapper mapper = new ObjectMapper();

    public String toJson(Object value) throws Exception {
        return mapper.writeValueAsString(value);
    }
}
```

### Step 5: Check Runtime

If the application runs via a main class or integration test, confirm `runtimeClasspath` has sufficient artifacts. Compilation passing does not prove the runtime classpath is complete.

## 30. Practical Example: Adding a JSON Library with Maven

In `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>
</dependencies>
```

Compile:

```bash
mvn compile
```

Inspect graph:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core
```

Maven will show the direct Jackson dependency and related artifacts pulled in. If the project uses a BOM, the version can be managed in `dependencyManagement` rather than declared on the dependency.

## 31. Practical Example: Handling Overlapping Library Versions

Suppose the graph shows:

```text
application
  +-- report-client:2.0
  |      +-- common-utils:1.4
  |
  +-- storage-client:3.0
         +-- common-utils:2.1
```

The application may resolve `common-utils` to a version per build tool rules. Before forcing a version, you need to know whether `report-client` is compatible with 2.1.

Workflow:

1. Use `dependencyInsight`/`dependency:tree` to confirm the graph paths.
2. Check release notes of `report-client` and `common-utils`.
3. Look for a newer `report-client` version supporting `common-utils` 2.1.
4. If available, upgrade `report-client` and test.
5. If unavailable, evaluate constraints/exclusions or alternative solutions.
6. Run integration tests for features using both report and storage.

Do not just force `common-utils` to 2.1 and treat a passing build as sufficient. It may compile yet have incompatible runtime behavior.

## 32. The Dependency Graph Changes by Configuration

A module does not have a single graph. Gradle has multiple configurations; Maven has scopes and profiles. The same dependency can appear on the compile classpath but not at runtime, or appear only during testing.

Example:

```text
compileClasspath
  +-- commons-lang3
  +-- jackson-databind

runtimeClasspath
  +-- commons-lang3
  +-- jackson-databind
  +-- jdbc-driver
  +-- logging-implementation

testRuntimeClasspath
  +-- compile/runtime dependencies
  +-- junit
  +-- test-engine
```

When investigating, look at the right configuration:

- Compile error: `compileClasspath`.
- Application startup error: `runtimeClasspath`.
- Test compile error: `testCompileClasspath`.
- Test runtime error: `testRuntimeClasspath`.
- Annotation processing error: `annotationProcessor` or `testAnnotationProcessor`.

Do not use the graph of one configuration to draw conclusions about another configuration.

## 33. Dependency Resolution and Packaged Artifacts

A dependency can be used at compile time without being packaged into the application's standard JAR. JARs produced by the Java plugin normally contain the project's classes/resources, while dependencies are supplied via the runtime classpath.

If creating a fat JAR or executable archive is needed, a packaging plugin can bundle dependencies into the artifact. Inspect plugin configuration and archive contents.

Some questions to verify:

- Is the dependency included in the runtime classpath?
- Does the released artifact contain dependencies or declare dependency metadata?
- Does the container image copy the right runtime dependencies?
- Does the service use the launcher-provided classpath?
- Are there duplicate resources or service descriptors?

Successful compilation does not mean the deployment artifact contains all required runtime dependencies.

You can list JAR contents:

```bash
jar tf build/libs/shop-app.jar
```

With Maven:

```bash
jar tf target/shop-app-1.0.0.jar
```

This command shows archive contents, though standard JARs do not contain dependencies unless a plugin creates a fat JAR or executable archive. Check the archive type and packaging plugin.

## 34. Dependency Verification and Trusted Sources

When adding a new library, beyond coordinates and version, examine the publishing source.

- Choose repositories approved by the project.
- Verify group/artifact/version.
- Read release notes and compatibility.
- Review transitive dependencies.
- Check security advisories.
- Use checksum/signature verification per policy.
- Update lockfiles if the project enables dependency locking.
- Review graph diffs before merging.

With Gradle, dependency verification metadata can store checksums or trusted keys. With Maven, repository checksum policies and signature verification workflows can be configured additionally.

Do not generate checksum metadata and automatically trust every downloaded artifact if the origin has not been verified.

## 35. Do Not Rely on Accidental Transitive Dependencies

Suppose the application uses `library-A` and `library-A` pulls in `library-B`. Application source code starts importing `library-B`'s classes directly.

Even though the current build compiles successfully, not declaring `B` directly creates a hidden dependency: if `A` changes its metadata or stops pulling `B`, the application may fail to compile.

When source code uses a library's API, declare that library directly in the proper module and scope. This makes the graph accurately reflect the source code's true dependencies.

For library modules, distinguish public API dependencies from implementation details. If types from `B` appear in public signatures, consumers may need `B` on the compile classpath; in Gradle `java-library`, consider `api` instead of `implementation`.

## 36. The Dependency Graph Is Not Just a Compile Graph

Build tools can manage many different types of dependencies:

- Compile dependencies.
- Runtime dependencies.
- Test dependencies.
- Annotation processors.
- Plugin/build logic dependencies.
- Project dependencies.
- Platforms/BOMs and constraints.
- Toolchains or compiler dependencies.
- Dependencies for code generation.

When investigating, know which graph you are inspecting. A plugin does not necessarily appear in the application's `runtimeClasspath`. An annotation processor can be resolved in a separate configuration and run at compile time.

Do not confuse plugin dependencies with dependencies imported by the application in source code.

## 37. Workflow for Adding a New Library

A practical workflow:

1. **Identify the need.** Which feature needs the library? Does an existing project library already satisfy it?
2. **Choose publisher and artifact.** Verify `groupId`/`artifactId` or package coordinates.
3. **Choose version.** Check JDK, framework, release notes, support, and security advisories.
4. **Choose repository.** Use organization-approved sources; do not add unknown repositories just to fetch an artifact.
5. **Choose module.** Declare in the module whose source code directly uses it.
6. **Choose scope/configuration.** Compile, runtime, test, annotation processor, or API exposure.
7. **Declare dependency.** Use Gradle DSL/version catalog or Maven POM/BOM.
8. **Resolve and compile.** Run the appropriate task to verify coordinates and classpath.
9. **Read the dependency graph.** Inspect transitive dependencies and selected versions.
10. **Handle conflicts.** Use BOMs, constraints, `dependencyManagement`, or justified exclusions.
11. **Run tests.** Confirm behavior and runtime.
12. **Review changes.** Inspect build file diffs, lockfiles, and dependency graph diffs.
13. **Document the decision.** State the reason for adding the dependency and scope of use.

## 38. Commands to Remember

| Purpose | Gradle | Maven |
|---|---|---|
| Build/compile | ./gradlew compileJava | mvn compile |
| Run tests | ./gradlew test | mvn test |
| View dependency graph | ./gradlew dependencies | mvn dependency:tree |
| View specific module graph | ./gradlew :app:dependencies | mvn -pl app dependency:tree |
| View a single dependency | ./gradlew dependencyInsight --dependency name --configuration runtimeClasspath | mvn dependency:tree -Dincludes=group:artifact |
| View effective POM | No direct equivalent; inspect Gradle model/reports | mvn help:effective-pom |
| View runtime graph | ./gradlew dependencies --configuration runtimeClasspath | mvn dependency:tree -Dscope=runtime |
| Update lock state | ./gradlew build --write-locks | Manage versions via BOM/dependencyManagement and suitable tools |

Project names, configurations, and plugins may vary by build structure. With Gradle multi-project builds, use project paths like `:app`. With Maven reactor, use `-pl` to select modules.

## 39. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Adding one dependency downloads only one JAR | An artifact can pull in many transitive dependencies. |
| A dependency appearing in the graph is a direct dependency | It may be pulled in through multiple transitive paths. |
| The version in the build file is always the final version | Conflict resolution, constraints, BOMs, and dependency management can change the selected version. |
| Version Catalog automatically adds libraries to classpath | The catalog only provides aliases/versions; modules still declare dependencies. |
| Maven dependencyManagement automatically adds dependencies | It manages version/scope when a dependency is declared; it does not add every artifact automatically. |
| Gradle implementation is always enough for any library API | If dependency types appear in the public API, consumer compile classpath may need `api` with the `java-library` plugin. |
| Passing compile proves runtime has enough dependencies | `runtimeClasspath` and artifact packaging must be checked separately. |
| An exclusion removes the module from all graph paths | Exclusions attach to one path; the dependency can still be pulled in via another path. |
| Higher version is always better | It may have breaking changes or be incompatible with parent dependencies. |
| IDE error means the dependency does not exist | The IDE may not have synced, or it may have the wrong module or JDK. |
| Can rely on transitive dependencies to import APIs directly | Declare a direct dependency when source code directly uses that library. |
| dependency:tree and Gradle dependencies only list downloaded files | They represent relationships, scopes/configurations, and graph resolution info. |

## 40. Checklist When Adding a Library

Before finalizing the change, check:

- Are the group/artifact/version coordinates correct?
- Are the publishing source and repository trustworthy?
- Is the version compatible with the JDK/framework?
- Is the dependency declared in the right module?
- Is the scope/configuration right for the intended purpose?
- Is the library needed at compile, runtime, test, or annotation processing?
- Does source code import APIs of a transitive dependency without declaring it directly?
- Which artifacts does the dependency graph pull in?
- Are any version conflicts or constraints taking effect?
- Does a BOM/platform need to manage the version set?
- Is an exclusion genuinely safe?
- Does the runtime graph have enough dependencies?
- Does the packaged artifact contain/provide the right libraries?
- Do tests verify behavior?
- Do lockfiles/verification metadata need updating?
- Does the review explain why the dependency was added and its graph impact?

## 41. Principles to Apply in Practice

Adding a library is not just adding a line of coordinates. The build tool resolves metadata, expands transitive dependencies, applies scopes/configurations, and chooses the final version according to its rules. Therefore, you need to understand direct dependencies, transitive dependencies, and the graph of the specific classpath in use.

In Gradle, use `implementation`/`api`, `runtimeOnly`, `testImplementation`, `annotationProcessor`, and Version Catalogs according to purpose. In Maven, use `dependencies`, scopes, `dependencyManagement`, BOMs, and exclusions appropriately. After adding a library, run compile/tests, inspect the graph using `dependencies` or `dependency:tree`, use `dependencyInsight` when needing to find version selection reasons, and check the runtime classpath when running the application.

Directly declare libraries that source code actually uses; manage versions centrally when multiple modules need the same library suite; resolve conflicts based on the graph and compatibility rather than arbitrarily forcing versions. A clear dependency graph makes the build easy to explain, easy to upgrade, and easy to diagnose when compile or runtime errors occur.
