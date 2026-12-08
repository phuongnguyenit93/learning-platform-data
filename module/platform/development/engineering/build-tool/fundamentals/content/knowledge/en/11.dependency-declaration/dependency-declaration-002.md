# External Dependencies, Inter-Module Dependencies, and Local JAR Files

A Java application rarely consists only of classes written by the development team itself. Projects routinely use external libraries such as Spring, Jackson, or JUnit; split source code into multiple modules such as `app`, `domain`, and `infrastructure`; and occasionally have to integrate a library provided only as a JAR file. All three kinds of inputs can appear on the classpath, yet the build tool manages them in different ways.

When declaring dependencies, you need to determine where a library comes from, which version is used, which module needs it, and whether it is needed at compile time, application runtime, or testing. Proper declarations make builds reproducible on other machines, keep versions consistent, and prevent a module from accidentally depending on a library it did not declare.

## 1. What Is a Dependency?

A dependency is a component that part of a project needs to use in order to do its work. In Java, a dependency is usually one or more classes provided through a JAR library or another module.

For example, the following class uses Jackson's `ObjectMapper`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class JsonReader {
    private final ObjectMapper mapper = new ObjectMapper();
}
```

The `import` statement helps the compiler recognize the class name in source code. It does not download Jackson, nor does it add the library to the classpath. The build tool must declare the dependency so it can locate the `ObjectMapper` class at compile time and when the application runs.

Similarly, if module `app` uses the `OrderService` class provided by module `domain`, `app` must declare a dependency on `domain`. Having two directories inside the same repository does not automatically create that relationship.

## 2. Three Common Sources of Dependencies

| Dependency Type | Provider Source | How It Is Identified | Example |
|---|---|---|---|
| External dependency | Artifact repository such as Maven Central or an internal repository | Group, artifact, version coordinates | `org.springframework:spring-context:6.1.14` |
| Inter-module/project dependency | Another project in the same build or reactor | Project identifier or module coordinates | Gradle `project(':domain')`; Maven `com.example:domain:1.0.0` |
| Local JAR | A file on the filesystem | Path to the `.jar` file | `libs/vendor-sdk.jar` |

All three dependency types can be used together within one module. For example, module `app` depends on module `domain`, uses Spring libraries from a repository, and integrates a legacy SDK available only as a JAR file.

```text
                       External repository
                      (Spring, Jackson, JUnit)
                               |
                               v
Module app --------------> Module domain
    |
    +--------------------> libs/vendor-sdk.jar
```

Importantly, the build tool needs to know the source and identity of each dependency in order to resolve it, determine its version, and place the right files on the corresponding classpath.

## 3. External Dependencies: Artifact Coordinates and Repositories

External libraries are typically distributed as artifacts with coordinates. In Maven, the common notation is:

```text
groupId:artifactId:version
```

Example:

```text
com.fasterxml.jackson.core:jackson-databind:2.17.2
```

The three parts mean:

- `groupId`: the group or organization publishing the artifact, typically reflecting the provider's namespace.
- `artifactId`: the name of the specific artifact.
- `version`: the version to use.

A repository is where artifacts are stored and distributed. The build tool uses coordinates to look up metadata and required files in configured repositories. A repository can be a public service such as Maven Central, an organization's repository, or a separately managed filesystem repository.

### Declaring Repositories in Gradle

In Gradle, repositories are typically declared at the settings or build level according to project policy. A simple example in `build.gradle`:

```groovy
repositories {
    mavenCentral()
}
```

Declaring a repository tells Gradle where it can search for artifacts. It does not automatically add any libraries to the project. To use a library, you must declare a dependency separately.

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

Gradle reads the coordinates, finds the artifact's metadata in the repository, and resolves related dependencies. Afterward, the required files are placed onto the classpath of the corresponding configuration.

In multi-project builds, an organization can centralize repositories in `settings.gradle` using `dependencyResolutionManagement`. That way, repository policy is managed in one place instead of letting each module declare repositories arbitrarily. The exact configuration depends on the repository's conventions.

### Declaring Repositories and Dependencies Are Two Separate Tasks

The following two blocks have different responsibilities:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

`repositories` defines where to search. `dependencies` defines which artifacts the module needs. Declaring only a repository does not cause a library to appear on the classpath; declaring only a dependency without an appropriate repository can prevent Gradle from finding the artifact.

## 4. External Dependencies in Maven

Maven uses `pom.xml` to declare dependencies and repositories. Example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>order-app</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
    </dependencies>
</project>
```

Maven looks up artifacts by coordinates in the configured repositories, including the default repository and additional project or environment repositories. Repository details are usually managed in the POM or `settings.xml` depending on organizational scope and policy.

For typical projects, you should declare dependencies using stable coordinates and explicitly managed versions. You should not put repository authentication credentials into a POM committed publicly; sensitive information should be managed via the build environment's settings/credential mechanisms.

## 5. Transitive Dependencies

A library may need other libraries to work. Example:

```text
application
    |
    v
library-A
    |
    +----> library-B
    |
    +----> library-C
```

If the application module declares `library-A`, the build tool can automatically resolve `library-B` and `library-C` based on `library-A`'s dependency metadata. Dependencies pulled in this way are called *transitive dependencies*.

Metadata is usually stored in an artifact's POM or Gradle Module Metadata. Metadata describes other dependencies, version constraints, variants, and related information. Therefore, an external dependency retrieved from a repository generally provides the build tool with much more information than a standalone JAR file.

Not every transitive dependency always keeps the exact version requested by the original library. Build tools have version conflict resolution mechanisms and may choose a version according to their rules. For that reason, when compatibility errors occur, you should inspect the actual dependency graph instead of reading only a single direct declaration line.

## 6. Inter-Module Dependencies in Gradle

In a multi-project build, modules are usually declared in `settings.gradle`:

```groovy
rootProject.name = 'commerce'
include 'app', 'domain', 'infrastructure'
```

The directory structure might look like this:

```text
commerce/
├── settings.gradle
├── app/
│   └── build.gradle
├── domain/
│   └── build.gradle
└── infrastructure/
    └── build.gradle
```

If `app` uses classes provided by `domain`, declare a project dependency in `app/build.gradle`:

```groovy
dependencies {
    implementation project(':domain')
}
```

`project(':domain')` references the project with path `:domain` in the same Gradle build. Gradle can establish task relationships between the two projects, resolve the internal artifact, and place `domain`'s required outputs onto `app`'s classpath.

When `app` depends on `domain`, the build tool knows `domain` is part of the current build. It does not need to download a `domain` JAR from a remote repository when the dependency is properly declared as a project dependency.

### Project Dependencies Differ from Java Imports

Suppose `domain` has the class:

```java
package com.example.domain;

public class Order {
    private final String id;

    public Order(String id) {
        this.id = id;
    }

    public String getId() {
        return id;
    }
}
```

In `app`, we can write:

```java
import com.example.domain.Order;

public class OrderController {
    public String getOrderId(Order order) {
        return order.getId();
    }
}
```

The `import` statement only uses the class name in source code. To compile, Gradle still needs `app` to have a dependency on `domain`. If you omit the project dependency, the compiler may report a missing package or symbol even though `Order.java` sits in the repository.

### Inter-Module Dependencies Do Not Mean Every Module Depends on Every Other

You should declare relationships in the actual direction of usage. If `app` needs `domain`, declare `app -> domain`. If `domain` does not use `app`, do not create a reverse dependency. A cycle such as `app -> domain -> app` is usually a sign of poorly designed module boundaries and can cause difficulties in compilation, testing, and reuse.

## 7. `implementation` and `api` in Gradle

When using the Java plugin, dependencies are typically declared through configurations such as `implementation`, `compileOnly`, `runtimeOnly`, and `testImplementation`. If you use the `java-library` plugin, there is an additional `api` configuration to represent dependencies exposed in the library's API.

### `implementation`

```groovy
dependencies {
    implementation project(':domain')
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

`implementation` indicates a dependency needed for the module's implementation. For a library module, this dependency is not published as part of the compile API for consumers through the `java-library` model.

For example, if `OrderService` uses Jackson internally to read JSON but its public methods do not require Jackson types, the Jackson library should generally be `implementation`.

### `api`

`api` belongs to the `java-library` plugin:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'com.google.guava:guava:33.3.1-jre'
}
```

Use `api` when data types or public API signatures of the module depend on types from that library and consumers need the dependency on their compile classpath to compile code using the API.

For example, if a library exposes the method:

```java
public ImmutableList<String> names() {
    // ...
}
```

and `ImmutableList` belongs to Guava, the Guava dependency may need to be declared as `api` so consumers can compile when using that public signature.

You should not use `api` for every dependency. Exposing too many dependencies tightly couples the module's API to external libraries and causes consumers to receive more compile dependencies than necessary.

### `compileOnly`, `runtimeOnly`, and Test Dependencies

| Configuration | On main compile classpath | On main runtime classpath | Purpose |
|---|---:|---:|---|
| `implementation` | Yes | Yes | Libraries used in main source code |
| `api` (`java-library`) | Yes and visible to consumers via API | Yes | Dependencies belonging to the public API |
| `compileOnly` | Yes | Not by default | APIs needed at compile time but supplied by the runtime environment |
| `runtimeOnly` | No | Yes | Components needed only at runtime |
| `testImplementation` | Not in main compile; in test compile | In test runtime | Libraries used by test code |
| `testRuntimeOnly` | No | In test runtime | Components needed only when running tests |

Example:

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    runtimeOnly 'org.postgresql:postgresql:42.7.4'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.3'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.3'
}
```

The versions in the example only illustrate declaration syntax. In a real project, you need to choose versions compatible with Java, your frameworks, and the project's dependency management policy.

Choose the configuration according to where the dependency is actually used. If you mistakenly declare `runtimeOnly` for a library that source code directly imports, compilation will fail. If you declare everything with `implementation`, the build might still run, but the compile/runtime classpaths become wider than necessary and the dependency intent is unclear.

## 8. Inter-Module Dependencies in Maven

Maven typically represents modules using `groupId`, `artifactId`, `version` coordinates. A multi-module project can have a root POM declaring the member modules:

```xml
<packaging>pom</packaging>

<modules>
    <module>domain</module>
    <module>app</module>
</modules>
```

`domain`'s POM can declare:

```xml
<groupId>com.example</groupId>
<artifactId>domain</artifactId>
<version>1.0.0</version>
```

`app`'s POM declares a dependency on `domain` using the corresponding coordinates:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>domain</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

When running Maven from the reactor root that declares both modules, Maven can order the build according to dependency relationships and use module artifacts produced within the same reactor. If you run `app` on its own while `domain` is not in the reactor or not yet installed in the local repository, Maven may fail to resolve the dependency.

### `dependencyManagement` Does Not Automatically Add Dependencies

In the root POM, `dependencyManagement` can manage shared versions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A child module still has to declare the dependency in its `<dependencies>` section if it actually uses Jackson. `dependencyManagement` supplies management information such as default version and scope; it does not automatically place the artifact on every module's classpath.

## 9. Dependency Scopes in Maven

Maven uses `scope` to describe at which stage a dependency is used. Common scopes:

| Scope | Compile classpath | Test classpath | Runtime classpath | Meaning |
|---|---|---|---|---|
| `compile` | Yes | Yes | Yes | Default, used for most application libraries |
| `provided` | Yes | Yes | Not in the normal application runtime | Provided by the deployment environment, e.g., Servlet API on a compatible container |
| `runtime` | Not in main compile | Yes | Yes | Needed only at runtime, e.g., JDBC driver |
| `test` | No | Yes | In test runtime | Used only for testing |
| `system` | Yes | Yes | Not in normal runtime | Uses a local file path, tied to the machine; generally best avoided |
| `import` | No | No | No | Used only to import a BOM inside `dependencyManagement` of a POM-packaged project |

Example:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.3</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.4</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Choose the scope based on the library's role. JUnit serves only testing so it uses `test`; a JDBC driver is typically loaded when the application runs, so it can use `runtime` if the source code does not directly reference driver classes.

## 10. What Is a Local JAR File?

A local JAR file is a Java library stored directly on the project's or build machine's filesystem, rather than being resolved by coordinates from a repository.

Example:

```text
my-app/
├── build.gradle
└── libs/
    └── vendor-sdk.jar
```

A JAR can contain compiled Java classes, resources, and metadata such as `META-INF/MANIFEST.MF`. When the JAR is placed on the classpath, the compiler and JVM can find the classes packaged inside it.

### Declaring File Dependencies in Gradle

For a specific JAR:

```groovy
dependencies {
    implementation files('libs/vendor-sdk.jar')
}
```

For multiple JARs in a directory:

```groovy
dependencies {
    implementation fileTree(dir: 'libs', include: ['*.jar'])
}
```

`files(...)` creates a file dependency from specific paths. `fileTree(...)` creates a file collection from files matching a pattern. These files can be placed on the classpath of the selected configuration.

Relative paths are typically resolved from the build script's project directory. You must ensure the file exists in the repository or is provided through a clear process on every build machine.

### Declaring Local JARs in Maven

Maven can reference a JAR using `system` scope and `systemPath`, though this approach is generally discouraged:

```xml
<dependency>
    <groupId>com.vendor</groupId>
    <artifactId>vendor-sdk</artifactId>
    <version>1.0</version>
    <scope>system</scope>
    <systemPath>${project.basedir}/libs/vendor-sdk.jar</systemPath>
</dependency>
```

`systemPath` ties the dependency to a specific filesystem location. It does not behave like a regular repository artifact, is hard to share across machines, and can cause issues when publishing metadata for consumers. If it is needed long-term or shared by multiple modules, you should install/publish the JAR to an internal repository with stable coordinates.

Another approach is installing the JAR into the local Maven repository with `install:install-file` for local development. However, installing on one machine does not guarantee CI or another team member's machine has that artifact. A centrally managed internal repository is usually more suitable for dependencies used across a team.

## 11. Important Limitations of Local JARs

A standalone JAR file typically contains only bytecode and resources. It does not necessarily provide metadata describing other libraries it requires.

Suppose:

```text
application
    |
    v
vendor-sdk.jar
    |
    +---- needs library-x.jar
    |
    +---- needs library-y.jar
```

If you only declare:

```groovy
dependencies {
    implementation files('libs/vendor-sdk.jar')
}
```

Gradle knows the path to `vendor-sdk.jar`, but has no POM or Gradle Module Metadata to automatically locate `library-x.jar` and `library-y.jar`. The developer must supply the additional dependencies manually:

```groovy
dependencies {
    implementation files('libs/vendor-sdk.jar')
    implementation 'com.example:library-x:2.0.0'
    implementation 'com.example:library-y:3.1.0'
}
```

This is a major difference between file dependencies and module dependencies retrieved from a repository. Repository artifacts typically carry metadata so the build tool can resolve transitive dependencies; local JAR files do not inherently carry that information.

A JAR may contain a manifest or its own metadata, but you should not assume the build tool will understand all its dependencies the way it does when reading a POM or Gradle Module Metadata. Check how the vendor distributes the library.

## 12. Comparing the Three Declaration Methods in Gradle

| Declaration Method | Example | Has module identity | Has transitive dependency metadata |
|---|---|---:|---:|
| External module | `implementation 'g:a:1.0'` | Yes | Yes, if the repository provides metadata |
| Project dependency | `implementation project(':domain')` | Yes, as a project in the build | Yes, via the project model and exposed/declared dependencies |
| File dependency | `implementation files('libs/a.jar')` | Primarily a file path | No inherent module metadata like a repository artifact |

A project dependency also lets Gradle connect the task graph and use the build outputs of the internal module. A file dependency only points to an existing file; Gradle does not know which source project produced it or which task needs to run to update it.

If a JAR is actually produced by a module in the same build, prefer a project dependency instead of referencing a JAR path under `build/libs`. A project dependency preserves relationships between projects in the build model and helps avoid relying on stale artifacts left on disk.

## 13. Version Conflicts and How to Inspect the Dependency Graph

An application can receive the same library through multiple dependency paths:

```text
app
 |\
 | +--> library-A --> jackson-core 2.15
 |
 +-----> library-B --> jackson-core 2.17
```

The build tool must select an appropriate version for the dependency graph. The result may differ from expectations if you only look at direct dependency lines.

### Inspecting in Gradle

You can use `dependencies` to view the dependency tree:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
```

On Windows:

```powershell
.\gradlew.bat :app:dependencies --configuration runtimeClasspath
```

To explain why a dependency was chosen:

```bash
./gradlew :app:dependencyInsight --dependency jackson-core --configuration runtimeClasspath
```

`dependencies` shows the configuration's dependency tree; `dependencyInsight` focuses on a single module and the reason its version was selected. Configuration names can vary depending on plugins and project types.

### Inspecting in Maven

```bash
mvn dependency:tree
```

This command displays the Maven project's dependency tree. You can use a filter such as `-Dincludes=groupId:artifactId` to focus on a specific dependency.

When a conflict occurs, identify which dependency pulls the version in, which scope is in use, and whether centralized version management is needed via constraints, a platform/BOM, or `dependencyManagement`.

## 14. Managing Dependency Versions Consistently

You should not let each module arbitrarily pick its own version of a shared library. When multiple modules need the same library, there should be a version management policy.

### Gradle Version Catalog

Gradle supports version catalogs in `gradle/libs.versions.toml`. Example:

```toml
[versions]
jackson = "2.17.2"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
```

Modules can use the alias:

```groovy
dependencies {
    implementation libs.jackson.databind
}
```

A version catalog keeps dependency names and versions in one place, reduces coordinate typos, and makes configurations more consistent across modules. It does not automatically add libraries to every module; each module that uses one still needs to declare the dependency.

### Maven BOM and dependencyManagement

Maven can import a BOM (*Bill of Materials*) to manage versions for a group of dependencies:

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
```

Once versions are managed, modules can declare dependencies without repeating the version if those dependencies are covered by the corresponding BOM or `dependencyManagement`.

Centralized version management enables deliberate upgrades. However, you still need to check compatibility across modules, frameworks, and Java versions before changing a version.

## 15. Choosing the Right Dependency Type

You can use the following questions to choose how to declare a dependency:

**Is the library published independently with artifact coordinates?** Use an external module dependency from a repository. This fits both public libraries and published internal libraries.

**Does the source code belong to another project in the same Gradle build?** Use a project dependency. This preserves relationships between projects and lets Gradle manage the task graph.

**Does the source code belong to a Maven module in the same reactor?** Declare the dependency using module coordinates and ensure the module is included in the reactor build.

**Do you only have a JAR file with no metadata?** You can use a file dependency in Gradle or an appropriate temporary Maven mechanism, while explicitly declaring any dependencies the JAR requires. If the library is used widely, publish it to an internal repository.

**Is the JAR built by another project in the same build?** Prefer a project dependency instead of referencing the output JAR file with a hardcoded path.

## 16. Common Errors

| Error | Common Cause | Resolution |
|---|---|---|
| `package ... does not exist` | Missing dependency on compile classpath or wrong version | Check dependency declaration and configuration/scope |
| `ClassNotFoundException` at runtime | Library present at compile time but missing at runtime | Check `runtimeClasspath` or runtime scope |
| `NoClassDefFoundError` | Missing class at runtime, missing transitive dependency, or incompatible version | Inspect dependency tree and artifact metadata |
| Internal module not found | Project not included or module coordinates mismatch | Check `settings.gradle`/Maven reactor and project coordinates |
| Local JAR compiles but fails at runtime | JAR requires additional libraries that the build did not resolve automatically | Add the transitive dependencies or publish the JAR with metadata |
| Builds locally on developer machine, fails on CI | JAR exists only on local machine or repositories/credentials differ | Put artifact in a shared repository or ensure the file is versioned and available |
| Two modules use different versions | Versions declared scattered across modules or transitive dependency conflict | Use a catalog, platform/BOM, or dependency management and inspect the graph |
| Using `compileOnly` for a library needed at runtime | Wrong configuration chosen | Choose `implementation` or `runtimeOnly` depending on usage |
| Using `api` for an internal dependency not exposed in the API | Unnecessarily exposing dependency | Switch to `implementation` when appropriate |

## 17. End-to-End Example: A Three-Module Application

Suppose an e-commerce application is split into three modules:

```text
commerce/
├── settings.gradle
├── app/
│   └── build.gradle
├── domain/
│   └── build.gradle
└── infrastructure/
    ├── build.gradle
    └── libs/
        └── legacy-payment-sdk.jar
```

`settings.gradle`:

```groovy
rootProject.name = 'commerce'
include 'app', 'domain', 'infrastructure'
```

`domain/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.3'
}
```

`infrastructure/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation project(':domain')
    implementation files('libs/legacy-payment-sdk.jar')
}
```

`app/build.gradle`:

```groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':domain')
    implementation project(':infrastructure')
}
```

In this example:

- `domain` uses Jackson from an external repository.
- `infrastructure` depends on `domain` and a local JAR.
- `app` depends on two internal projects.
- Inter-project dependencies are managed by Gradle within the same build.
- `legacy-payment-sdk.jar` is a file dependency; if it requires other libraries, the team must declare them separately or move the SDK into a repository with metadata.

Relationship diagram:

```text
app
 |\
 | +----> infrastructure ----> legacy-payment-sdk.jar
 |                |
 +----------------+
                  |
                  v
                domain ----> Jackson (repository)
```

In practice, avoid unnecessary duplicate declarations and only make `app` directly depend on `domain` if `app`'s source code actually uses `domain`'s API. Transitive dependencies might cause `domain` to appear on the classpath through `infrastructure`, yet a direct declaration is still sometimes necessary to accurately express the usage relationship and avoid relying on an intermediate module's implementation details.

## 18. Diagnostic Workflow When Dependencies Fail to Resolve

When the build reports a missing dependency or the application lacks a class at runtime, determine what kind of error it is:

1. **Identify the dependency source.** Is it a repository artifact, an internal project, or a local JAR file?
2. **Check the identity.** Are the group/artifact/version coordinates, project path, or file path correct?
3. **Check repositories.** Are repositories declared at the right scope? Does the artifact exist and does the build environment have access permissions?
4. **Check configuration/scope.** Is the dependency present on the required compile, runtime, or test classpath?
5. **Check transitive dependencies.** Does the artifact have metadata? Does a local JAR require additional libraries?
6. **Inspect the dependency graph.** Which version was selected and which dependency pulled it in?
7. **Compare environments.** Do the local machine and CI share the same repositories, credentials, JAR files, and version catalog/POM?

With Gradle, start with `dependencies` or `dependencyInsight`. With Maven, use `dependency:tree`. These commands move you from guesswork to evidence about the actual dependency graph.

## 19. Principles to Follow When Declaring Dependencies

- Use explicit coordinates and versions for external dependencies.
- Declare repositories at a scope managed consistently by the project.
- Use project dependencies for modules belonging to the same build instead of pointing to old built JARs.
- Choose configurations/scopes according to where the library is actually used.
- Only use `api` when the dependency is part of the public compile API.
- Understand that local JAR files do not automatically provide transitive dependency metadata like repository artifacts.
- Avoid depending on JARs that exist only on a single team member's machine.
- Manage shared versions using a version catalog, platform/BOM, or `dependencyManagement` when appropriate.
- Inspect the dependency graph when conflicts or runtime errors occur.
- Do not use Java `import` statements as a substitute for build tool dependency declarations.

By clearly distinguishing external artifacts, internal projects, and local JARs, your build script accurately reflects the origins of libraries. The build tool can resolve dependencies, construct classpaths, and order work according to actual relationships, while the development team can control versions and reproduce the build environment across machines.
