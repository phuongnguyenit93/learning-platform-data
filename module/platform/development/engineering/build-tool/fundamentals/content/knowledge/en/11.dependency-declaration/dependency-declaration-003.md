# Why You Should Directly Declare Libraries Used by Source Code

A Java project typically uses many external libraries. Some libraries are declared directly in the build file, while others appear on the classpath because another library depends on them. The second case is called a **transitive dependency**.

A common issue occurs when project source code imports and directly calls classes from library A, yet the build file does not declare A. The program still compiles because library B happens to pull A onto the classpath. Later, when B changes or drops A from its dependencies, the project may no longer compile.

Therefore, an important principle is: **if a module's source code directly uses a library, that module should declare the library as a direct dependency**, even when the library is currently brought onto the classpath through another dependency.

This lesson explains direct and transitive dependencies, why direct declaration matters, how to do it in Maven and Gradle, how to choose the right scope, and how to inspect the dependency graph.

## 1. Direct Dependencies and Transitive Dependencies

### 1.1. What Is a Direct Dependency?

A direct dependency is a library that a project actively declares in its build configuration because the project's own source code or functionality needs it.

For example, the source code contains:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class JsonReader {
    private final ObjectMapper mapper = new ObjectMapper();
}
```

This module uses the Jackson Databind API. Therefore, Jackson Databind is a direct dependency of the module and needs to be declared in the build file.

### 1.2. What Is a Transitive Dependency?

A transitive dependency is a library brought into the dependency graph through another dependency.

Example:

```mermaid
flowchart LR
    A["Application"] --> B["library-client"]
    B --> C["jackson-databind"]
    C --> D["jackson-core"]
```

The application declares library-client. Library-client depends on jackson-databind, and jackson-databind depends on jackson-core. Consequently, both jackson-databind and jackson-core can appear on the application's classpath through transitive relationships.

If the application source code directly calls ObjectMapper from jackson-databind, then jackson-databind is a direct dependency according to the application's usage, even if the build file currently declares only library-client.

### 1.3. Comparing the Two Dependency Types

| Characteristic | Direct dependency | Transitive dependency |
|---|---|---|
| Who declares it? | The module itself that uses the library | Another dependency declares it |
| Reason for appearing | The module's source code or API needs the library | Needed for another dependency to work |
| Level of control | The module directly controls usage and declaration | Depends on the parent library's configuration |
| Risk when parent library changes | Lower if the dependency is already declared directly | May disappear or change version when the parent library changes |
| Role in dependency graph | Edge originating directly from the project | Lies on a path through another dependency |

A library can be both a transitive dependency on one branch and directly declared by the project. In that case it has multiple paths in the graph, and the build tool still resolves the dependency according to its rules and version configuration.

## 2. Why Not Rely on Transitive Dependencies When Source Code Uses Them Directly?

### 2.1. Avoiding Implicit Reliance on Another Library's Internal Structure

Suppose the application only declares library-client, yet the source code imports ObjectMapper. Currently library-client pulls in jackson-databind, so the compiler finds the class.

Later, library-client might:

- Drop Jackson because it no longer needs JSON processing.
- Switch to a different JSON library.
- Change the dependency's version or scope.
- Make Jackson an optional dependency.
- Split JSON functionality out to another module.

If the application does not declare Jackson directly, the build can fail even though the application's source code has not changed at all.

This is a form of implicit dependency: the module uses a library without expressing it in its own configuration.

### 2.2. Build Files Accurately Reflect Source Code Needs

A build file is also documentation describing dependency architecture. When a reader sees that a module declares Jackson Databind, they know the source code may depend on Jackson's API.

If the dependency appears only transitively, a reader has to trace through multiple layers of dependencies to understand why that library is present.

Direct declaration helps:

- Show which libraries are part of the module's design.
- Make it easy to locate where to upgrade or replace a library.
- Make new dependencies easy to review in code reviews.
- Reduce reliance on implementation details of other libraries.

### 2.3. Preventing Compilation Errors When Parent Dependencies Change

Consider the initial dependency graph:

```mermaid
flowchart TD
    A["Application"] --> B["library-client"]
    B --> C["jackson-databind"]
    A -. "Source imports ObjectMapper" .-> C
```

The application uses ObjectMapper but only declares library-client. When library-client drops Jackson, the edge from B to C disappears:

```mermaid
flowchart TD
    A["Application"] --> B["library-client"]
    C["jackson-databind"]:::missing
    A -. "Source still imports ObjectMapper" .-> C
    classDef missing stroke-dasharray: 5 5
```

The compiler may report that the package or class cannot be found. If the application declares Jackson directly, the graph clearly expresses both needs:

```mermaid
flowchart TD
    A["Application"] --> B["library-client"]
    A --> C["jackson-databind"]
```

When library-client changes its internal dependencies, the application still explicitly declares the library its own source code needs.

### 2.4. Deliberate Version Control

When a dependency comes only from a parent library, the actual version can be affected by other dependencies in the graph and the build tool's mediation or resolution rules.

Direct declaration helps the project express its desired version or constraint more clearly. However, merely adding a direct dependency does not mean it always wins every version resolution rule. Maven and Gradle have their own conflict handling; you need to inspect the dependency tree or dependency insight to know the final version.

### 2.5. Supporting Dependency Auditing and Maintenance

Direct declarations help the team identify the libraries a module actively uses. This is helpful when:

- Auditing dependencies before a release.
- Evaluating libraries that need upgrades.
- Reviewing software licenses.
- Analyzing security vulnerabilities.
- Finding libraries that are no longer used.

However, direct declarations do not replace checking transitive dependencies. A vulnerability can reside in a library that the project does not directly declare. Therefore, you must examine the entire dependency graph during security audits.

## 3. Concrete Example: An Application Using Jackson Through Another Library

Suppose a project has two dependencies:

- library-client provides APIs to call a service.
- library-client currently depends on jackson-databind to process JSON.

Application source code:

```java
package com.example.app;

import com.fasterxml.jackson.databind.ObjectMapper;

public class Main {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        String json = mapper.writeValueAsString(
            java.util.Map.of("name", "Linh")
        );

        System.out.println(json);
    }
}
```

If the build file only declares library-client, the program may compile right now because Jackson is pulled in via the dependency graph.

However, doing so makes the application rely on a dependency that library-client can change. Since the application directly imports ObjectMapper, it should declare jackson-databind directly.

This does not mean declaring every transitive dependency. Only libraries whose APIs are directly used by the module's own source code or API should be treated as direct dependencies of the module.

## 4. Declaring Direct Dependencies in Maven

Maven declares direct dependencies in the dependencies section of the POM.

Example:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>sample-app</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>library-client</artifactId>
            <version>2.0.0</version>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
        </dependency>
    </dependencies>
</project>
```

In this example:

- library-client is a direct dependency because the application uses its API.
- jackson-databind is also a direct dependency because the application source code imports ObjectMapper.
- jackson-core and jackson-annotations may be pulled in via jackson-databind if they are dependencies of the selected version.

You do not need to redeclare jackson-core just because it appears in the dependency tree. Only declare jackson-core directly if the module's source code also directly uses that library's API.

### 4.1. Dependencies and dependencyManagement Are Different

Maven has two sections that are often confused:

- **dependencies** declares the libraries the project actually uses.
- **dependencyManagement** manages default versions or configurations for dependencies when those dependencies are declared in the project or child modules.

Example:

```xml
<project>
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>2.18.3</version>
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
    </dependencies>
</project>
```

A BOM helps manage versions consistently for dependencies within the same ecosystem. However, the dependencyManagement section does not automatically add every library to the classpath. The project still has to declare jackson-databind in dependencies because the source code uses it.

### 4.2. Choosing the Appropriate Maven Scope

Not every direct dependency belongs to the same scope.

| Scope | When to use? | On main source compile classpath? | On regular runtime classpath? |
|---|---|---:|---:|
| compile | Default; main code needs the library at compile time | Yes | Yes |
| provided | Code needs the API at compile time, but the runtime environment provides it | Yes | Not on the regular runtime classpath |
| runtime | Needed at runtime, but main code does not need the API to compile | No | Yes |
| test | Used only in test code and test execution | No | Only in tests |

Example:

```xml
<dependencies>
    <!-- Main code imports ObjectMapper -->
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.18.3</version>
    </dependency>

    <!-- Only tests use JUnit -->
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If test code imports JUnit, the JUnit dependency needs to be declared with test scope. You should not make JUnit a compile/runtime dependency of the application just because tests need it.

### 4.3. Optional Dependencies and Exclusions

Maven allows dependencies to be marked optional. When a parent library declares an optional dependency, that dependency is not automatically propagated to consuming projects in the usual way. If a consuming project's source code directly uses that optional library, the project must declare the dependency directly.

Maven also supports exclusions to remove an unwanted transitive dependency from a specific dependency branch. Exclusions are useful when resolving conflicts or removing unnecessary libraries, but you should not exclude a library that the module's own source code still uses.

## 5. Declaring Direct Dependencies in Gradle

In Gradle, dependencies are declared by configuration in the build script.

Groovy DSL example:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.example:library-client:2.0.0'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.18.3'
}
```

Kotlin DSL example:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:library-client:2.0.0")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.3")
}
```

Both examples explicitly declare library-client and jackson-databind as dependencies of the project. The source code's use of Jackson no longer depends on whether library-client continues to pull Jackson in.

### 5.1. Common Configurations

Gradle has multiple configurations to indicate how a dependency is used.

| Configuration | Purpose |
|---|---|
| implementation | Dependency needed to compile and run the module |
| api | Dependency exposed through the library's API, typically used with the Java Library Plugin |
| compileOnly | Needed at compile time but not included on the runtime classpath |
| runtimeOnly | Needed only at runtime |
| testImplementation | Needed to compile and run tests |
| testRuntimeOnly | Needed only at test runtime |
| annotationProcessor | Processor executed during compilation |

Example:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    // The library's public API uses this type.
    api 'org.example:public-api-types:1.0.0'

    // Dependency used internally in the implementation.
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.18.3'

    // Annotations needed only at compile time.
    compileOnly 'org.example:compile-annotations:1.0.0'

    // Driver needed only at runtime.
    runtimeOnly 'org.example:database-driver:1.0.0'

    // Test framework.
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
```

Choose the configuration based on how the module uses the library:

- If main code imports classes from the dependency to compile, the dependency must be on the module's compile classpath.
- If the dependency is only needed at runtime through dynamic loading or runtime configuration, you can use runtimeOnly.
- If the dependency is used only by tests, use testImplementation or testRuntimeOnly.
- If the module is a library and types from the dependency appear in the public API, consider api instead of implementation.

### 5.2. Difference Between api and implementation

Suppose a library module has a public method:

```java
public com.fasterxml.jackson.databind.JsonNode parse(String json) {
    // ...
}
```

The JsonNode type appears in the public API signature. Projects using the library may need Jackson on their compile classpath to compile code calling this API. With the Gradle Java Library Plugin, the dependency may need to be declared using api.

If the library only uses ObjectMapper internally and only returns data types defined by the library itself, the dependency can be implementation. In that case, the dependency is still present when the library runs, but is not exposed as part of the consumer's compile API.

This does not change the principle of direct declaration: the library module needs to declare Jackson because its own source code uses Jackson. The api or implementation configuration determines the degree to which the dependency is exposed to consumers.

## 6. Direct Dependencies Do Not Mean Redeclaring Everything

A common misconception is seeing a dependency in the tree and then adding all transitive dependencies to the build file. That produces long, hard-to-maintain configurations and can cause the project to take direct ownership of libraries it does not directly use.

The appropriate rule is:

- Directly declare libraries that main source code imports or whose APIs it calls.
- Directly declare libraries used by test code in test scope.
- Declare libraries needed at runtime if the application or environment requires them, even if source code does not import them directly.
- Let the build tool resolve transitive dependencies of other libraries.
- Only promote a transitive dependency to a direct dependency when the module genuinely needs to use it.

For example, if an application only uses library-client and does not import any Jackson classes, the application does not need to declare Jackson just because library-client uses Jackson internally.

Conversely, if the application imports ObjectMapper, Jackson Databind is a direct dependency of the application.

## 7. What Happens When Dependency Versions Conflict?

A dependency can be requested at multiple versions through different branches.

Example:

```mermaid
flowchart TD
    A["Application"] --> B["library-A"]
    A --> C["library-B"]
    B --> D["common-lib 1.4"]
    C --> E["common-lib 2.0"]
```

Both library-A and library-B need common-lib but request different versions. The build tool must choose one version or report a conflict according to resolution rules and configuration.

Declaring common-lib directly can express the version the project wants to use, but you should not assume every tool applies the same precedence rules.

### 7.1. Maven Dependency Mediation

Maven uses dependency mediation rules to choose a version when the same artifact appears multiple times in the dependency tree. The nearest definition rule is typically applied; if paths have equal depth, declaration order can affect the choice.

You can inspect the dependency tree with:

```bash
./mvnw dependency:tree
```

Filter for a specific dependency:

```bash
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

If consistent version management across multiple modules is needed, a Maven BOM and dependencyManagement can help centralize the version policy.

### 7.2. Gradle Dependency Resolution

Gradle builds the dependency graph and applies resolution rules, constraints, platforms, or resolution strategies to pick a version. You should not guess the outcome solely from the order of lines in the dependencies block.

View the dependency graph:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

View why a dependency was chosen:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

The dependencyInsight output tells you which branch the dependency came from, which version was selected, and the reason for resolution.

## 8. BOMs, Version Catalogs, and Dependency Constraints

When a project has many related dependencies, repeating versions across multiple modules can lead to version drift.

Maven BOMs and Gradle platforms help centralize version management. Gradle version catalogs help assign aliases to dependency coordinates. These mechanisms help manage versions, but they do not eliminate the need to declare dependencies that a module directly uses.

Gradle version catalog example:

```toml
[versions]
jackson = "2.18.3"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
```

Then the module still needs to declare the alias:

```kotlin
dependencies {
    implementation(libs.jackson.databind)
}
```

The catalog only provides reusable dependency names and details. If the module's source code uses Jackson, the dependency still must appear in the module's configuration.

Similarly, dependencyManagement in Maven can manage versions, but it does not automatically add libraries into dependencies.

## 9. How to Find Which Dependencies Are Being Used

When unsure whether a library is direct or transitive, check two aspects:

1. Does the source code import or call APIs from that library?
2. Which branch in the dependency graph brings the library in?

You can search for imports in source code using your IDE or repository search tools. Then inspect the dependency tree.

### 9.1. With Maven

```bash
./mvnw dependency:tree
```

Filter by groupId and artifactId:

```bash
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

The Maven Help Plugin can also assist with viewing the effective POM, though dependency:tree is usually the direct starting point for understanding a library's path.

### 9.2. With Gradle

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Find why a dependency appears:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration compileClasspath
```

For test-only dependencies, inspect testCompileClasspath or testRuntimeClasspath accordingly.

### 9.3. How to Read the Output

A dependency tree can look like this:

```text
com.example:sample-app
+--- com.example:library-client:2.0.0
|    \--- com.fasterxml.jackson.core:jackson-databind:2.18.3
|         +--- com.fasterxml.jackson.core:jackson-core:2.18.3
|         \--- com.fasterxml.jackson.core:jackson-annotations:2.18.3
\--- com.fasterxml.jackson.core:jackson-databind:2.18.3
```

In this example, Jackson Databind both appears via library-client and is directly declared by the project. This can happen and does not mean two identical JARs have to be loaded twice. The build tool resolves the dependency graph and selects the artifact according to its rules.

## 10. Direct Dependencies in Libraries and Public APIs

When developing a Java library, pay attention to whether a dependency appears in the public API.

For example, the library provides:

```java
public class JsonService {
    public com.fasterxml.jackson.databind.JsonNode parse(String input) {
        // Parse JSON and return a JsonNode.
        return null;
    }
}
```

Users of the library need to know the JsonNode type to call the method and handle the result. This dependency is part of the public API.

In Gradle with the Java Library Plugin, you can declare the dependency with api if consumers need it on their compile classpath.

If the library only uses Jackson internally:

```java
public class JsonService {
    public String normalize(String input) {
        // Use Jackson internally and return a String.
        return input;
    }
}
```

then the dependency can be declared with implementation. Consumers do not need to know the library uses Jackson internally if the public API does not expose Jackson types.

With Maven, dependency scope and transitivity rules differ from Gradle's api/implementation. You need to choose the appropriate scope and consider how dependencies propagate to consumers.

## 11. Test Dependencies Also Need to Be Declared Directly

If test code imports JUnit, Mockito, or AssertJ, the module should declare those libraries in its own test scope/configuration.

Do not rely on another framework happening to pull JUnit in.

Gradle example:

```groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testImplementation 'org.assertj:assertj-core:3.27.3'
}
```

Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If a module has multiple test source sets or separate integration tests, declare dependencies in the corresponding configurations. Each source set should clearly express which libraries it needs for compiling and running its tests.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Source code imports a class, yet the build file does not declare the library | The library is pulled in through another dependency | Directly declare the library used by the source code |
| Build fails after upgrading a parent dependency | The parent dependency dropped or changed the scope of the transitive library | Directly declare the needed library in the module |
| Compiles on one machine, fails on another | Dependency graph differs due to versions, profiles, or configuration | Inspect the dependency tree and effective configuration |
| Dependency appears multiple times in the tree | Multiple branches request the same artifact | Use dependency insight/tree to see the selected version |
| JAR compiles but fails at runtime | Dependency needed at runtime is missing or has the wrong scope | Inspect the runtime classpath and choose the right scope |
| Tests cannot find the framework | Test dependency is not declared properly | Declare it in test scope/configuration |
| Consumer fails to compile when using a library's API | Dependency containing public API types is not propagated to the consumer's compile classpath | With Gradle Java Library, consider api; with Maven, check scope and dependency propagation |
| Build file contains too many dependencies | Declaring every transitive dependency even though source code does not use them | Only declare direct dependencies the module genuinely needs |
| Library version is not as expected | A conflict or constraint/BOM affects resolution | Inspect the dependency tree or dependencyInsight |

## 13. Practical Principles

### Declare Libraries According to How Source Code Uses Them

If a module imports classes or calls APIs of a library, declare that library directly. Do not rely on another dependency pulling it in.

### Choose Scope Based on When It Is Used

Main code needs dependencies at compile or runtime; test code needs dependencies in test configurations; libraries needed only at runtime can use runtimeOnly or runtime scope depending on the tool.

### Avoid Over-Declaring

There is no need to put all transitive dependencies into the build file. Let the build tool manage internal libraries required by other dependencies.

### Centralize Version Management

Use a Maven BOM, dependencyManagement, a Gradle platform, a version catalog, or dependency constraints to avoid version drift across modules.

### Review the Dependency Graph When Upgrading

When upgrading a library, check the dependency tree, selected versions, changes in transitive dependencies, and test results.

### Distinguish Implementation Dependencies from API Dependencies

If building a library, determine whether a dependency appears in public API signatures. How the dependency is declared affects the classpath consumers receive.

### Track Both Direct and Transitive Dependencies

Direct dependencies make a module's needs clear, but security vulnerabilities or license issues can still reside in transitive dependencies. Audits need to examine the entire graph.

## 14. Key Takeaways

- A direct dependency is a library a module actively declares because its source code or API requires it.
- A transitive dependency is brought into the graph through another dependency.
- If source code directly imports or uses a library, declare that library directly even if it currently appears transitively.
- Do not redeclare every transitive dependency; only declare libraries the module actually uses.
- Maven declares dependencies in dependencies; dependencyManagement manages versions without automatically adding libraries to the project.
- Gradle uses configurations such as implementation, api, compileOnly, runtimeOnly, and testImplementation.
- With the Gradle Java Library Plugin, api is appropriate when the dependency appears in public APIs consumers need to compile against; implementation is appropriate for internal dependencies.
- Maven and Gradle have different version resolution rules; use dependency tree or dependencyInsight to verify results.
- BOMs, platforms, and version catalogs help manage versions but do not replace declaring direct dependencies.
- Test dependencies need to be declared in test scope/configuration.
- Both transitive and direct dependencies must be checked when assessing security and licenses.

## 15. Self-Check

1. How does a direct dependency differ from a transitive dependency?
2. Why does importing ObjectMapper while only declaring library-client create an implicit dependency?
3. What can happen when library-client removes jackson-databind from its dependencies?
4. Why is it unnecessary to declare every transitive dependency in the build file?
5. How does Maven's dependencies differ from dependencyManagement?
6. How does Gradle's implementation differ from api when building a library?
7. When should you use testImplementation or Maven test scope?
8. How can you inspect which branch brings a dependency into the graph?
9. Why does declaring a direct dependency not guarantee its version always wins every conflict?
10. If a dependency appears in a library's public API, what should you consider when declaring the dependency?

When you can identify which libraries your source code uses directly, distinguish them from transitive dependencies, and pick the right scope in Maven or Gradle, you have mastered an essential principle for keeping dependency graphs clear, stable, and maintainable.
