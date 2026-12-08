# Direct Dependencies and Transitive Dependencies

A Java application typically declares a number of libraries for direct use, such as logging libraries, JSON libraries, or a framework. However, each of those libraries may require additional libraries in order to work. The build tool must resolve this entire network to construct an appropriate classpath for compiling, testing, and running the application.

Two important concepts when reading a dependency graph are **direct dependencies** and **transitive dependencies**. Distinguishing between them helps us know which libraries the project actively requests, which libraries are pulled in through another library, why a particular version appears, and where a dependency should be declared or excluded.

## 1. What Is a Direct Dependency?

A direct dependency is a component explicitly declared by the project in its build configuration. The project needs that component to use its API, perform a task, or run a feature.

For example, an application uses SLF4J for logging and Jackson for reading JSON. With the Gradle Groovy DSL:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.13'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

The two lines in the `dependencies` block are two direct dependencies of the project. They are identified by `group:artifact:version` coordinates:

- `org.slf4j` is the group, `slf4j-api` is the artifact, `2.0.13` is the version.
- `com.fasterxml.jackson.core` is the group, `jackson-databind` is the artifact, `2.17.2` is the version.

The project directly uses the APIs of these two libraries, so it actively declares them. The build tool uses that declaration to locate the artifacts in the repository and resolve other required components.

A direct dependency can be a Maven/Ivy library, another project in the same Gradle build, a platform/BOM, a file dependency, or a component provided by a plugin. In this lesson, the examples primarily use external libraries distributed through repositories.

## 2. What Is a Transitive Dependency?

A library may require other libraries to perform its functionality. When the library's metadata declares those components, the build tool can continue resolving them. Dependencies brought into the graph through another dependency are called **transitive dependencies**.

Illustrative example:

```text
Application
├── Jackson Databind                 (direct)
│   ├── Jackson Core                  (transitive)
│   └── Jackson Annotations           (transitive)
└── Spring Web                       (direct)
    ├── Spring Core                  (transitive)
    ├── Spring Beans                  (transitive)
    └── Logging API                   (transitive)
```

The application only declares `jackson-databind` and `spring-web`, but the resolved dependency graph can include additional modules that those two libraries need. The project does not have to list every transitive dependency itself just so the build tool can download them.

The diagram above only illustrates relationships. The actual dependency graph depends on versions, published metadata, the configuration being evaluated, and resolution rules. A transitive dependency may be excluded, have its version replaced, or not appear in a given classpath.

### 2.1. Why Are Transitive Dependencies Useful?

Without transitive dependencies, a consumer of a library would have to know all the underlying libraries it needs and declare each component individually. This creates several problems:

- Consumers would have to understand the internal implementation details of the library.
- Whenever a library adds or changes an underlying dependency, every project using it might have to update its declarations.
- Projects could miss a declaration or declare the wrong version of a component the library needs.
- Build scripts would become long and repeat many declarations that are not the direct responsibility of the application.

Dependency metadata allows library authors to publish the required components. The build tool reads the metadata and builds the appropriate graph for each configuration.

### 2.2. A Dependency Graph Is a Network, Not Just a List

A library can be requested by multiple direct dependencies. For example:

```text
Application
├── Library A
│   └── Common X 1.2
└── Library B
    └── Common X 1.5
```

Here, `Common X` is requested through two paths and with two different versions. The build tool needs to resolve the conflict to determine the final version in the configuration being resolved.

Therefore, when looking at a dependency graph, you should distinguish between:

- **Dependency declaration:** what the project or plugin declares directly.
- **Resolved dependency graph:** all components and versions selected after applying metadata, constraints, exclusions, and resolution rules.

These two sets are not necessarily identical. A declared dependency might not appear in the final graph if it is excluded or substituted according to configuration rules. A library not directly declared by the project may still appear because another dependency requires it.

## 3. How Gradle Manages Direct and Transitive Dependencies

### 3.1. Declaring Direct Dependencies

In Gradle, dependencies are declared in the `dependencies` block. The configuration determines which scope a dependency belongs to.

```groovy
dependencies {
    // Used in the application's main source code and runtime
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'

    // Needed only for compiling and running tests
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.3'
}
```

`implementation` and `testImplementation` are two configurations provided by the Java plugin. When a task needs the corresponding compile classpath or runtime classpath, Gradle resolves the dependency graph for that configuration.

You should not treat the dependency graph as a single graph that applies to every activity. A project has different configurations such as `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, and `testRuntimeClasspath`. A library may appear in the runtime classpath without appearing in the compile classpath, or only exist in the test classpath.

### 3.2. Direct Dependencies on Another Module in the Same Build

In a multi-module build, a project can declare a project dependency:

```groovy
dependencies {
    implementation project(':domain')
}
```

This is a direct dependency of the declaring module. Gradle uses the metadata of the `:domain` project and the dependencies that project exposes to resolve the graph. The project dependency relationship also helps Gradle order tasks so that the required outputs of the depended-on project are ready.

### 3.3. Transitive Dependencies in Gradle

Gradle enables transitive dependencies by default. When resolving a configuration, Gradle reads module metadata to find other dependencies that those modules require.

For example:

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

`jackson-databind` can bring related Jackson modules into the graph. The exact set of modules depends on the metadata of the selected version. You do not need to add those modules to `dependencies` if the application source code does not directly use their APIs and has no special configuration requirements.

### 3.4. `api` and `implementation` in Gradle Libraries

With the `java-library` plugin, the two configurations `api` and `implementation` carry important meaning when a project is used as a library:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'com.google.guava:guava:33.2.1-jre'
    implementation 'org.slf4j:slf4j-api:2.0.13'
}
```

- `api`: the dependency is part of the public API that consumers need to see on their compile classpath when using the library.
- `implementation`: the dependency serves the internal implementation of the library; consumers may still need it at runtime according to metadata, but do not necessarily need to see it on their compile classpath.

For example, if a public method of the library accepts or returns Guava's `ImmutableList` type, consumers need to see Guava to compile code using that API. In that case, `api` may be appropriate. If SLF4J is only used inside the library's classes, `implementation` is usually more suitable.

Choosing `api` or `implementation` affects how dependencies are exposed to consuming projects. Using `api` too broadly exposes internal details and can cause consumers to receive unnecessary compile dependencies. Using `implementation` for types that appear in the public API can prevent consumers from compiling.

`api` is not a default configuration of the `java` plugin; it is provided by `java-library`. For a typical Java application, `implementation` is usually the direct choice.

## 4. How Maven Manages Direct and Transitive Dependencies

### 4.1. Declaring Direct Dependencies in the POM

Maven declares dependencies in the `<dependencies>` section of `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>
</dependencies>
```

This is a direct dependency of the project. Maven reads the artifact's metadata to find transitive dependencies and applies scope and version management rules.

### 4.2. Scope Affects Dependency Transitivity

Maven uses scope to determine at which stage a dependency is used and whether it is propagated to consuming projects.

| Scope | Primary purpose | Typical transitivity |
|---|---|---|
| `compile` | Compilation and runtime; default scope if omitted | Can propagate to consumers |
| `runtime` | Needed at runtime, not needed on the main compile classpath | Can propagate at runtime |
| `provided` | Runtime environment is expected to provide the dependency, e.g., Servlet API in a container | Not propagated in the usual way |
| `test` | Used only to compile and run tests of the current project | Not propagated to consumers |
| `system` | Uses a JAR at a specific local path | Not propagated; discouraged because it is machine-dependent |
| `import` | Imports dependency management from a BOM inside `dependencyManagement` | Used for version management, not a normal classpath dependency |

Example test dependency:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.3</version>
    <scope>test</scope>
</dependency>
```

JUnit is used to compile and run the project's tests and does not become a regular runtime dependency of the application when the project is used by consumers.

### 4.3. Transitive Dependencies in Maven

For dependencies with an appropriate scope such as `compile` or `runtime`, Maven can bring transitive dependencies onto the classpath according to scope propagation rules. For example, if project A depends on B, and B depends on C with compile scope, C can be propagated to A.

```text
Project A
└── B (compile)
    └── C (compile)
```

However, not every scope propagates. `test` and `provided` dependencies of B are not propagated to A as regular compile dependencies. Therefore, when a dependency does or does not appear on a Maven classpath, you must examine both the path and the scope of each edge in the graph.

## 5. Why You Should Not Rely on Transitive Dependencies for APIs You Use Directly

Suppose the application source code directly calls a class from the `jackson-core` library, but the build script only declares `jackson-databind` because that library currently pulls `jackson-core` into the graph.

```java
import com.fasterxml.jackson.core.JsonFactory;

public class JsonReaderFactory {
    public JsonFactory create() {
        return new JsonFactory();
    }
}
```

If the project directly uses the `JsonFactory` API, it should declare the dependency providing that API directly. If it relies only on the transitive dependency, another version of `jackson-databind` could change its metadata or stop pulling in `jackson-core` in the same way. When that happens, the application source code may fail to compile even though the application still directly uses the library's API.

Direct declaration helps:

- Make explicit which APIs the project depends on.
- Make the build script accurately reflect the needs of the source code.
- Reduce implicit reliance on how another library packages its metadata.
- Help dependency analysis tools and maintainers understand the project's intent.
- Enable deliberate version management and direct library upgrades.

The practical rule is: **if the project's source code or build logic directly uses a library, declare that library directly in the appropriate configuration.** You do not need to redeclare every transitive dependency that the project does not directly use.

## 6. Version Conflicts in the Dependency Graph

### 6.1. Why Do Conflicts Occur?

Two direct dependencies may require two different versions of the same module:

```text
Application
├── Library A
│   └── Common X 1.4
└── Library B
    └── Common X 2.1
```

A project might also directly declare `Common X 1.8`, while a transitive dependency requires `Common X 2.1`. The build tool needs to pick one version or report an error depending on the configured resolution rules.

The selected version does not automatically mean every library is compatible with it. If A only works with X 1.x's API but the graph selects X 2.x which has breaking changes, the application may fail at runtime even though dependency resolution succeeded.

### 6.2. Gradle's Default Rule

In typical cases, Gradle resolves version conflicts for the same module by selecting the higher version according to Gradle's version ordering rules. This is the default behavior, though resolution strategies, version constraints, platforms, rich versions, or dependency substitutions can alter the outcome.

You can use a dependency constraint to influence the selected version without directly adding a dependency to the graph:

```groovy
dependencies {
    implementation 'com.example:library-a:1.0.0'

    constraints {
        implementation('com.example:common-x:2.1.0') {
            because 'Keep the application on the compatible Common X release'
        }
    }
}
```

A constraint helps manage the version when the module is requested in the graph; the constraint itself does not necessarily cause the module to appear if no dependency requests it.

For projects that need to align multiple versions, you can use a platform/BOM. You can enable failing on conflicts to force the team to address them explicitly:

```groovy
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
```

You should not mechanically add this rule to every legacy build because the existing graph may contain conflicts the team has already accepted. Understand the graph first and set a resolution policy appropriate for the project.

### 6.3. Maven's Default Rule

Maven typically uses the **nearest definition** rule: the dependency at the shallower depth from the current project is usually selected. If two versions are at the same depth, the dependency declared earlier may take precedence according to the order in the POM.

For example:

```text
Project
├── A
│   └── Common X 1.4       (depth 2)
└── B
    └── Common X 2.1       (depth 2)
```

Two versions are at the same depth. The declaration order of the direct dependencies can determine which version wins. If the project directly declares `Common X 2.0`, that dependency is at depth 1 and usually wins over transitive requests at depth 2.

Maven allows using `dependencyManagement` to manage the version of a dependency when it appears in the graph. It is important to distinguish `dependencyManagement` from `dependencies`:

- `<dependencies>` declares the actual dependencies of the project.
- `<dependencyManagement>` manages the default version, scope, or configuration for a dependency when it is declared or inherited within the appropriate scope; it does not automatically add all dependencies to the classpath.

For example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>common-x</artifactId>
            <version>2.1.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

When a direct or transitive dependency requests `com.example:common-x` without a version decided at a higher-priority location, dependency management can supply the managed version.

## 7. Platforms and BOMs for Managing Multiple Related Dependencies

A framework often releases multiple modules that need to be version-compatible with each other. If each module's version is declared independently, a project may accidentally mix incompatible versions.

### 7.1. BOM in Maven

A BOM (Bill of Materials) is a POM that centrally manages the versions of a group of dependencies. A project can import a BOM into `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.3.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
```

The BOM supplies managed versions for the starter and related dependencies. The project still must declare the starter in `<dependencies>` to use it. Importing a BOM does not automatically put every module in the BOM onto the classpath.

### 7.2. Platforms in Gradle

Gradle can consume a Maven BOM via a platform:

```groovy
dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.3.5')
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

The platform brings the dependency constraints from the BOM into resolution. `platform(...)` is a version management mechanism; the starter is still the actual dependency requested by the project.

Gradle also supports `enforcedPlatform`, which applies stronger constraints and can force versions onto consumed dependencies. It should only be used when you understand the impact on consumers and the entire graph, because an enforced version can override choices that a consuming project wants.

## 8. Excluding Transitive Dependencies

Sometimes a transitive dependency is unnecessary, causes a conflict, or needs to be replaced by another implementation. Both Gradle and Maven support exclusions, but they must be used carefully.

### 8.1. Exclude in Gradle

You can exclude a module along a specific dependency path:

```groovy
dependencies {
    implementation('com.example:legacy-client:1.5.0') {
        exclude group: 'commons-logging', module: 'commons-logging'
    }
}
```

This declaration excludes `commons-logging` from the graph passing through the `legacy-client` dependency. If another dependency path still requests the same module, that module can still appear in the graph.

You can use exclusions on a broader configuration, but a broad scope increases the risk of removing a library needed by another component. Limit the exclusion to the problematic dependency path whenever possible.

### 8.2. Exclude in Maven

Maven declares exclusions inside a dependency:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>1.5.0</version>
    <exclusions>
        <exclusion>
            <groupId>commons-logging</groupId>
            <artifactId>commons-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

The exclusion applies to the dependency branch where it is declared. If another branch still brings the same artifact into the graph, the artifact can still be resolved through that branch.

### 8.3. Before Excluding, Understand Who Needs the Library

Do not exclude a dependency merely because you see it is not imported directly in the source code. A library might need that dependency at runtime through reflection, a service loader, or runtime configuration.

Before excluding, determine:

- Which dependency brings the module into the graph.
- Whether the module is used at compile, runtime, or test time.
- Whether the parent library actually supports running without the excluded dependency.
- Whether there is an alternative implementation or a compatible dependency version.
- Whether integration tests and runtime execution paths still work.

An exclusion only changes the graph; it does not automatically fix source code or runtime configuration that requires the removed class.

## 9. Optional and Non-Transitive Dependencies

A library may support optional features that require other libraries. The library author can mark a dependency as optional in Maven metadata so that consumers do not automatically receive it as a transitive dependency.

For example, a library supports integration with multiple databases, but an application only uses one type. The author can publish drivers or integration modules as optional dependencies, requiring the application to choose and declare the ones it needs.

In Maven, a dependency can be declared as:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>database-integration</artifactId>
    <version>1.2.0</version>
    <optional>true</optional>
</dependency>
```

An optional dependency is still a dependency of the project that publishes it, but it is not automatically propagated to consumers as a regular transitive dependency. A consumer that needs that feature must declare it directly.

Gradle does not have an equivalent `optional` flag used in the same way across all cases. When publishing a library, you should design appropriate configurations/variants and metadata to express which dependencies belong to the API, runtime, or optional features. You should not mechanically translate Maven optional metadata into a global exclusion.

## 10. How to Inspect the Dependency Graph and Find Dependency Sources

Reading the dependency graph is an essential skill when a build involves many libraries. Instead of adding or removing dependencies by guesswork, trace the path that brought the module into the graph.

### 10.1. Gradle: dependencies

The following command displays the project's dependency graph:

```bash
./gradlew dependencies
```

You can specify a configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

Symbols in the output help identify transitive dependencies, selected versions, or branches that were omitted or substituted. The exact format may differ between Gradle versions.

### 10.2. Gradle: dependencyInsight

When you want to know why a module appears and which version was selected:

```bash
./gradlew dependencyInsight \
    --dependency jackson-core \
    --configuration runtimeClasspath
```

`dependencyInsight` helps inspect version requests, dependency paths, and the reasons a version was chosen in that configuration. This is often a more useful command than just looking at an artifact list when investigating conflicts.

### 10.3. Maven: dependency:tree

The Maven Dependency Plugin provides the `tree` goal:

```bash
./mvnw dependency:tree
```

You can filter by artifact:

```bash
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-core
```

The dependency tree shows direct dependencies and transitive branches. The output also displays scopes and nodes omitted due to conflicts or resolution rules.

## 11. Keeping the Dependency Graph Stable

A dependency graph can change when metadata, versions, or repositories change. For builds that need reproducibility, the team should manage versions and verify the graph intentionally.

### 11.1. Declare Explicit Versions

Direct dependencies should have explicit versions or be managed through a platform/BOM, version catalog, or dependency management. Avoid dynamic versions if the build needs to produce the same set of artifacts across runs.

### 11.2. Use Dependency Locking When Appropriate

Gradle dependency locking records the resolved versions for locked configurations. This helps subsequent builds use the same versions instead of changing when new metadata appears in a repository.

Dependency locking does not replace dependency declarations or platforms. It records resolution results to increase reproducibility. When intentionally upgrading versions, you need to update the lock state following the project's process and review the changes.

### 11.3. Verify Artifacts

Gradle dependency verification can check checksums or signatures of downloaded artifacts. This mechanism helps detect artifacts that were unexpectedly altered or do not match trusted data.

Locking and verification solve two different problems:

- Locking controls which versions are selected.
- Verification checks the integrity/authenticity of downloaded artifacts.

### 11.4. Do Not Declare a Dependency Just Because It Happens to Be Present

If the source code directly uses a library's API, declare that library directly. If the project does not use the API and the dependency is only needed because another library requires it, let that library's metadata describe the transitive relationship.

This makes dependency declarations accurately reflect the project's responsibilities and reduces the risk of build breakage when an intermediate library changes.

## 12. Practical Example: Finding a Conflicting Transitive Dependency

Suppose an application has the following Gradle configuration:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.example:report-client:1.0.0'
    implementation 'com.example:search-client:2.0.0'
}
```

Suppose both clients request different versions of a module `com.example:common-json`. The build succeeds, but at runtime the application fails due to an incompatible API.

Investigation workflow:

1. Identify the failing configuration, such as `runtimeClasspath`.
2. Run `./gradlew dependencies --configuration runtimeClasspath` to inspect the graph.
3. Run `dependencyInsight` on `common-json` to inspect paths and version requests.
4. Check the release notes or compatibility of both clients with the selected `common-json` version.
5. Choose a fix: upgrade one client, use a platform/constraint, replace a library, or exclude a branch if that dependency is genuinely not needed.
6. Re-run tests and verify runtime execution paths that use the relevant APIs.

You should not immediately exclude `common-json` just to make the build pass. If one client needs that module, removing it can shift the error from dependency resolution to `ClassNotFoundException` or `NoClassDefFoundError` at runtime.

## 13. Principles for Choosing Direct and Transitive Dependencies

- **Directly declare APIs the project uses.** Do not rely on another library happening to pull that API into the graph.
- **Do not repeat every transitive dependency.** Let library metadata describe the dependencies it requires.
- **Choose the right configuration or scope.** Compile, runtime, and test have different classpaths.
- **Use `api` intentionally for libraries exposing APIs.** With `java-library`, only expose dependencies that consumers genuinely need to see when compiling against the API.
- **Inspect the graph before resolving conflicts.** Identify the module, versions, and paths bringing it into the graph.
- **Use a BOM/platform or constraints to manage related versions.** Do not patch individual transitive dependencies in isolation when they belong to the same version set.
- **Exclude narrowly.** Confirm the removed library is no longer needed for compile, runtime, or test.
- **Understand optional dependencies.** Do not assume every dependency of a library is automatically propagated to consumers.
- **Lock and verify dependencies when reproducible builds are needed.** Review graph changes when updating lock state or versions.
- **Test runtime, not just compile.** A transitive dependency may only be needed when the application runs.

## 14. Practice Exercise

A project directly declares `library-a` and `library-b`. The dependency graph shows:

```text
Application
├── library-a:1.0
│   ├── common-util:1.2
│   └── json-core:2.0
└── library-b:3.0
    ├── common-util:1.5
    └── http-client:4.1
```

Analyze the following:

1. Which dependencies are direct dependencies of Application?
2. Which dependencies are transitive?
3. Why does `common-util` have two version requests?
4. What does the build tool need to do to produce a runtime classpath with one selected version for `common-util`?
5. If Application's source code directly imports a class from `http-client`, should `http-client` be declared directly? Why?
6. If you want to exclude `json-core`, what do you need to verify before adding the exclusion?
7. In Gradle, which command shows the selected version of `common-util` and the reason for selection?
8. In Maven, which goal shows the dependency tree?

You can verify this yourself by creating a small project with two libraries sharing a common dependency, then running `./gradlew dependencies` and `./gradlew dependencyInsight`. With Maven, use `./mvnw dependency:tree`. Observe how the graph displays paths, version requests, scopes, and the final version.

When reading a dependency graph, always determine which modules the project directly requests, which modules are pulled in through metadata, and which components the current configuration requires. This distinction helps build scripts accurately express the application's needs, resolve version conflicts with evidence, and avoid implicit reliance on the implementation of other libraries.
