# Keeping Dependency Information Aligned with the Library's API and Runtime Needs

## 1. Why Is Dependency Metadata Part of Library Quality?

When a JVM library is released to Maven Central, users typically add only a single **GAV** coordinate (`groupId:artifactId:version`) to Maven or Gradle. The build tool then reads the artifact's metadata to download the additional libraries it needs. If the metadata is wrong, consumers can run into two opposite situations:

- **Missing dependency declarations:** the application compiles, yet hitting a certain execution path triggers `NoClassDefFoundError`, `ClassNotFoundException`, or a provider-loading error.
- **Excess or mis-scoped declarations:** consumers receive unnecessary libraries, increasing version conflict risk, bloating the classpath, and forcing management of more components.

A JAR that runs fine on the publisher's machine is not guaranteed to work when downloaded from Maven Central. Development machines often already have dependencies supplied by the build project, tests, IDE, or local runtime environment; consumers only see what is published via the **POM**, **Gradle Module Metadata** (if present), and the library's usage contract.

This lesson belongs to the **Dependencies and Metadata** chapter of the module on publishing JVM libraries to Maven Central. The focus is keeping metadata aligned with the **public API**, **implementation code**, **runtime needs**, and **Maven/Gradle integration**, while verifying results in a CI/CD pipeline before publishing a release.

Objectives after this lesson:

1. Distinguish dependencies needed for **compiling code that calls the library** from dependencies only needed when **running the library**.
2. Choose `api`, `implementation`, `runtimeOnly`, and `compileOnly` in Gradle based on actual usage.
3. Understand what `compile`, `runtime`, `provided`, `test`, and `optional` represent in a Maven POM.
4. Inspect the published POM and metadata, and verify the actual dependency graph in an independent consumer project.

## 2. Classifying Dependencies by Responsibility

Do not decide scope solely based on "whether the library imports this class." Consider **API boundaries** and **when the consumer needs the dependency**.

| Requirement Group | Signal | Example | What Must Be Ensured |
| --- | --- | --- | --- |
| **Public API** | External types appear in public method signatures, superclasses, interfaces, or contracts the consumer must compile against | Public method returning `com.fasterxml.jackson.databind.ObjectMapper` | The consumer must have the corresponding dependency on the compile classpath. |
| **Implementation detail** | The library uses another API internally, without exposing those types through its public contract | Internally calling `org.slf4j.Logger` for logging | The publisher needs that library at compile time; the consumer usually needs it at runtime, but does not need it exposed on the consumer's compile API. |
| **Runtime only** | Code does not link directly at compile time, yet loads via runtime mechanisms such as service providers, drivers, or configurable modules | JDBC driver discovered via `DriverManager` | Must be on the runtime classpath if that feature is truly mandatory. |
| **Compile only, host-supplied at runtime** | Library compiles against an API provided by the server/framework at deployment | Servlet API in a compatible container | Do not force consumers to download an environment-mismatched implementation; documentation must state host requirements clearly. |
| **Test only** | Used for writing and running tests; not part of using the main artifact | JUnit, AssertJ, test containers | Do not push test tools into the consumer's runtime dependencies. |
| **Optional feature** | Only needed when the consumer actively uses an integration branch | Connector dedicated to a specific service | Document the extra dependency and compatible version; avoid forcing every consumer to pull it in. |

Important distinction: "must be present at runtime" does not necessarily mean "must be present to compile consumer code." Conversely, a type appearing in the public API may be required for the consumer to compile even if they have not invoked that method at runtime.

### Example: Public API and Implementation

Suppose the library `com.example:report-core:1.3.0` has an interface:

```java
package com.example.report;

import com.fasterxml.jackson.databind.ObjectMapper;

public interface ReportFormatter {
    ObjectMapper objectMapper();
    String format(String input);
}
```

Because `ObjectMapper` appears in the public signature, users of `ReportFormatter` need to know this type at compile time. The `jackson-databind` dependency belongs to the library's **API contract**.

An implementation may use SLF4J:

```java
package com.example.report;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class DefaultReportFormatter {
    private static final Logger LOG =
        LoggerFactory.getLogger(DefaultReportFormatter.class);

    String format(String input) {
        LOG.debug("Formatting a report");
        return input.trim();
    }
}
```

`Logger` and `LoggerFactory` appear only inside the internal implementation class. If the public API does not expose these types, consumers do not need them to compile code calling the library's API. However, when the class runs and calls SLF4J, `slf4j-api` still needs to be resolved on the runtime classpath.

The Java snippets above illustrate **dependency boundaries**, not a complete project. The two classes do not need to be combined into a compilable implementation just to understand dependency scope selection rules.

## 3. Mapping Dependency Needs to Gradle

### 3.1. Choosing the Right Configuration with `java-library`

For a Java library built with Gradle, the `java-library` plugin separates API and implementation boundaries:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.3.0"

repositories {
    mavenCentral()
}

dependencies {
    // ObjectMapper appears in the public API
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")

    // Used only for internal logging inside the library
    implementation("org.slf4j:slf4j-api:2.0.16")

    // Used only in tests
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "report-core"
        }
    }
}
```

This is an illustrative configuration for a hypothetical `com.example` library; to submit to real Maven Central, the publisher must add mandatory POM metadata, sources/Javadoc, signing mechanism, namespace rights, and publishing configuration suitable for the Central Portal. The publish command should not run before those prerequisites are met.

Main configurations:

| Gradle Configuration | On the Library's Own Compile Classpath? | Usually on Consumer's Compile Classpath? | Usually on Consumer's Runtime Classpath? |
| --- | --- | --- | --- |
| `api` | Yes | Yes | Yes |
| `implementation` | Yes | No, unless the consumer has another request for it | Yes |
| `runtimeOnly` | No | No | Yes |
| `compileOnly` | Yes | No | No |
| `testImplementation` | Only for tests per test configuration | No | No |

The table describes the typical behavior of the `java-library` plugin, assuming metadata is published and the consumer resolves properly. Actual classpaths also depend on variants, constraints, exclusions, and resolution rules. For instance, a consumer might use `slf4j-api` directly even if the publisher only declared it in `implementation`.

**Do not choose `implementation` for a type required in a public signature just to reduce exposed dependencies.** If the consumer compiles against an API containing an external type that is missing from the compile classpath, compilation can fail.

### 3.2. How Do `runtimeOnly` and `compileOnly` Differ?

A JDBC driver can be discovered by provider name or the `ServiceLoader`/JDBC mechanism at runtime, without importing driver implementation classes at compile time. In an **application** designed to run only with H2, the following configuration may make sense:

```kotlin
dependencies {
    runtimeOnly("com.h2database:h2:2.3.232")
}
```

If writing a **library usable with multiple database management systems**, one should usually not force every consumer to download H2. Instead, the library can describe the JDBC requirement while the consumer application chooses the appropriate driver itself.

`compileOnly` is for APIs needed to compile yet not automatically placed into runtime via project metadata. Use it only when there is evidence that the host or consumer supplies a compatible component at runtime. If you guess wrong, the library will work in the IDE yet fail in the deployment environment.

For `java-library`, Gradle also supports `compileOnlyApi` in supported versions: used when a dependency is needed to **compile the consumer's API** yet is not placed on the consumer's runtime classpath. This is a specialized case requiring careful inspection of metadata/variants and the environment providing the dependency; do not use it in place of `api` merely to keep a JAR out of runtime.

### 3.3. What Will the Gradle-Generated POM Describe?

When using `maven-publish` with `from(components["java"])`, Gradle can generate a POM representing the component. With the `java-library` plugin, the common mapping is:

| Declaration in Gradle | Scope Published in Typical Maven POM |
| --- | --- |
| `api` | `compile` |
| `implementation` | `runtime` |
| `runtimeOnly` | `runtime` |
| `testImplementation` | Not included in runtime dependencies of the main release |
| `compileOnly` | Typically not included in the Java component's POM |

This mapping explains why a **Gradle publisher** can compile internal code with `implementation` yet publish that dependency under `runtime` scope for Maven consumers. This is not advice to edit the POM manually: configure Gradle according to the API's reality, then **inspect the actually generated POM**.

Gradle can also publish **Gradle Module Metadata** (`.module`), describing variants, dependency constraints, and variant selection information more precisely for Gradle consumers. Maven consumers primarily read the POM and do not fully understand Gradle-specific metadata features.

## 4. With Maven, Choose Scope According to the Maven Model

In a project using Maven directly, `<dependencies>` in `pom.xml` declares dependencies that Maven uses for compiling, testing, and packaging, while also affecting consumers when the POM is published.

| Maven Scope / Attribute | Usage in Publisher Project | Meaning for Consumers |
| --- | --- | --- |
| `compile` (default) | Present on standard compile/test/runtime classpaths | Can be transitively propagated to the consumer's compile and runtime classpaths |
| `runtime` | Primarily needed at runtime/test; not on the module's own compile classpath | Transitively propagated to runtime; does not force consumers to have it on compile classpath solely from this scope |
| `provided` | Usable during compile/test; expected to be supplied by runtime environment | Not transitively propagated as a regular dependency; consumer/host must supply when needed |
| `test` | Only for the module's test code | Not transitively propagated to consumers |
| `system` | Uses a specific local path | Unsuitable for publicly distributed libraries; must be avoided |
| `<optional>true</optional>` | Publisher can still use the declared dependency | Consumers do not automatically receive it transitively; must declare directly if needed |

In plain Maven, the `compile` scope is used for dependencies referenced by **the library's** source code during compilation, even if it is an implementation detail. The Maven POM does not have an exact `api`/`implementation` split like Gradle's `java-library` plugin. Therefore, do not change a dependency needed for Maven compilation to `runtime` and expect Maven to somehow infer that the library code needs it at compile time.

Abbreviated Maven POM example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.3.0</version>

  <dependencies>
    <!-- ObjectMapper class appears in the library's API -->
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.17.2</version>
    </dependency>

    <!-- Library code calls Logger/LoggerFactory during compilation -->
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
    </dependency>

    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.0</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
</project>
```

This POM is only enough to **explain dependency scopes**; to actually publish on Maven Central, project metadata, license info, SCM, developers, accompanying artifacts, and signatures meeting the publishing workflow are needed.

### `provided` Scope Does Not Mean "I Don't Want to Bundle the Dependency"

For example, an extension library for a servlet container uses the Jakarta Servlet API. Since the container supplies the Servlet API at deployment, the extension's POM can declare:

```xml
<dependency>
  <groupId>jakarta.servlet</groupId>
  <artifactId>jakarta.servlet-api</artifactId>
  <version>6.0.0</version>
  <scope>provided</scope>
</dependency>
```

This requires the actual host to be compatible with the compiled API. If a consumer deploys into an older host, having the scope set to `provided` does not automatically resolve version conflicts.

### Optional Dependencies and Managed Dependencies

An adapter used only when consumers enable the integration can be declared:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-s3-adapter</artifactId>
  <version>1.3.0</version>
  <optional>true</optional>
</dependency>
```

The `com.example` coordinate is only a hypothetical example. With `optional=true`, consumers do not automatically receive `report-s3-adapter` via transitive dependencies of `report-core`. Usage documentation must instruct consumers to add the dependency and select a compatible version when that feature is needed.

`<dependencyManagement>` solves a different problem: **specifying versions or default configurations**, without itself adding dependencies to the classpath. A BOM imported via `type=pom` and `scope=import` in `dependencyManagement` can coordinate versions for an entire group of libraries. When publishing, check the *effective POM* and the parents/BOMs that consumers must resolve.

## 5. Published Metadata Is the Contract Between Publisher and Consumer

When release `com.example:report-core:1.3.0` is published, consumers use this GAV to find the POM, main artifact, and related metadata. An internal build configuration is the **input**, whereas the POM and metadata in the repository are the **output that consumers see**.

```mermaid
flowchart LR
    A["Library code and public API"] --> B["Classify api / implementation / runtime"]
    B --> C["Build, test, and generate metadata"]
    C --> D["Published POM / .module / JAR"]
    D --> E["Maven or Gradle consumer"]
    E --> F["Actual dependency graph and classpath"]
    F --> G["Integration testing"]
    G -. "Report metadata error" .-> B
```

A downloadable artifact whose POM lacks a required dependency can break library consumption. Conversely, a POM declaring an unnecessary extra dependency can shift transitive versions and create conflicts.

### Why Might Maven and Gradle Consumers See Things Differently?

For the same JVM release:

- Maven consumers read the POM and apply Maven's dependency scopes and mediation rules.
- Gradle consumers can read the POM or choose Gradle Module Metadata when this metadata is published and supported. Gradle applies its own variant selection, dependency constraints, and conflict resolution rules.
- Version selection and conflict resolution rules between the two tools are not completely identical. Verify both if the project targets both Maven and Gradle.

In particular, a dependency declared in the publisher's `libs.versions.toml` version catalog is an **internal declaration management** tool; it does not mean the entire catalog automatically becomes consumable metadata on Maven Central. Users only see information published under the release coordinate and corresponding metadata.

### Controlling Versions and Compatibility

Publishers must declare **tested versions** matching the actual API. Points to review:

1. A type from an external dependency appears in the public API: consumers need a version containing that exact type/method.
2. Internal code calls a newer dependency API, yet published metadata allows an overly old version: consumers may hit `NoSuchMethodError` at runtime.
3. Upgrading a dependency with major API changes: test compatibility with users, not just publisher code.
4. Dependencies with mandatory constraints or BOMs: inspect the final consumer result and avoid assuming every build tool resolves identically.

Accurate dependency declarations **reduce** conflict risk; they do not replace binary compatibility testing, security audits, or artifact signature verification.

## 6. Common Errors When Metadata Mismatches

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Consumer fails to compile due to a missing type in the public API | Publisher placed a dependency needed for the API in `implementation` or failed to publish the right dependency | Inspect public signatures, POM/`.module`, and consumer's `compileClasspath`; consider switching to `api`. |
| Running app reports `NoClassDefFoundError` | Runtime dependency forgotten, mis-scoped, or excluded | Inspect `runtimeClasspath`, published POM, and runtime logs; add proper metadata in a new release. |
| Running app reports `NoSuchMethodError` | Runtime version incompatible with the version used for compilation | Compare selected vs. requested versions, check dependency tree/`Insight`, and run compatibility tests. |
| Consumer pulls in an entire test framework | Test dependency mistakenly declared as `api`, `implementation`, or `compile` | Move to `testImplementation` or Maven `test`; check the published POM. |
| Consumer receives an unwanted JDBC driver / SLF4J provider | Publisher imposed an implementation that only the application should choose | Switch to an optional integration or let the application choose the provider; document the contract clearly. |
| Library uses host API yet runtime lacks it | Used `compileOnly`/`provided` without the host supplying it | Verify host specification, API version, and deployment workflow. |
| Maven consumer fails while Gradle consumer succeeds | POM lacks dependency/version or divergence between POM and Gradle Module Metadata | Read the published POM, compare Maven/Gradle reports and relevant variants. |
| CI build passes yet a fresh project cannot download dependent artifacts | Local cache or internal repository masked faulty metadata | Test consuming the release from an independent environment; verify GAV and actual endpoints. |

Do not fix every error by adding dependencies to the consumer one missing-class message at a time. If a missing dependency stems from the publisher's POM, **the next release must fix the root metadata** so all consumers benefit.

## 7. How to Verify Before Publishing to Maven Central

### 7.1. Reading the Generated Metadata

With Gradle, if publication `mavenJava` is declared:

```bash
# Generate the POM for the publication without sending artifacts to a remote repository
./gradlew generatePomFileForMavenJavaPublication

# Publish artifacts and metadata into the local Maven repository for testing
./gradlew publishToMavenLocal
```

After generating the POM, you can open the file at the typical path:

```text
build/publications/mavenJava/pom-default.xml
```

Cross-check each dependency against the source code architecture: which are API, which serve only implementation, and which are needed at runtime. Inspect the actual output, as plugins, variants, customizations, or Gradle versions can affect generated content.

With Maven:

```bash
# View the effective POM configuration (including parent, properties, dependencyManagement)
mvn help:effective-pom

# Inspect dependencies of the publisher project
mvn dependency:tree

# Build and test-install artifacts into the local repository
mvn clean install
```

`mvn install` and `publishToMavenLocal` only put artifacts into the local Maven repository; they **do not publish to Maven Central**.

### 7.2. Testing from an Independent Consumer Project

To detect missing dependencies hidden by the publisher's cache, create a minimal project declaring only **the coordinate of the built library**, without copying implementation dependencies into the consumer's build file. Then:

1. Compile a snippet using the public API. If a type in the public signature is missing, review `api`/`compile`.
2. Execute a real code path exercising the implementation. If classes are missing, check runtime dependencies.
3. Run tests with both Maven and Gradle if the library commits to supporting both consumer groups.
4. If the test uses a local repository, record this explicitly as **local metadata verification**. After publishing, repeat using the real GAV on the public repository to confirm the final distribution path.

Maven consumer example:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>report-core</artifactId>
    <version>1.3.0</version>
  </dependency>
</dependencies>
```

Gradle consumer example:

```kotlin
repositories {
    mavenLocal() // Only use when testing publishToMavenLocal builds
    mavenCentral()
}

dependencies {
    implementation("com.example:report-core:1.3.0")
}
```

The `com.example` coordinates in the examples are hypothetical. When testing a release on Maven Central, configure repository sources matching the test target; a matching build in `mavenLocal()` can shadow the actual release on Central.

To observe the graph:

```bash
# In the Maven consumer project
mvn dependency:tree

# In the Gradle consumer project
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

On Windows, use `gradlew.bat` for Gradle Wrapper commands. In projects using other plugins, configuration names may vary. With Maven, the Maven Dependency Plugin must be available to execute the `dependency:tree` goal.

### 7.3. Integrating into CI/CD

A library release pipeline should include checkpoints:

| Stage | Dependency and Metadata Check |
| --- | --- |
| Build | Compile/test with declared dependencies; control JDK and repositories. |
| Generate publication | Check GAV, POM, Gradle metadata if present, scope, optional/exclusions, parent/BOM. |
| Consumer testing | Create separate Maven/Gradle projects; test compiling the API and running paths using runtime dependencies. |
| Signing and release preparation | Ensure artifacts, POM, sources/Javadoc, and signatures match the same version per Maven Central workflow. |
| Post-publish | Download the published GAV from Maven Central, inspect the live POM, and repeat consumer testing. |

Once a release has been published on Maven Central, do not assume the POM at the same GAV can be edited. If incorrect metadata is discovered, assess the impact, notify consumers, and **release a new bug-fix version** following the proper workflow.

## 8. Practice Exercises

### Exercise 1 — Classifying by API and Runtime

You publish `com.example:image-service:1.0.0` with the following requirements:

1. The public API accepts Jackson's `ObjectMapper` object.
2. Implementation code uses SLF4J for logging, with no SLF4J types in the API.
3. Unit tests use JUnit 5.
4. An adapter for storing images to a cloud provider is only used when the consumer enables the feature.
5. An API supplied by the host at runtime, which the publisher only needs for compilation.

Choose the appropriate Gradle configuration for each dependency; if the project builds with Maven, state the appropriate scope or `optional` setting and the limitations of the Maven model. Explain why a general-purpose library should not force consumers to use a specific SLF4J provider.

### Exercise 2 — Reading the POM Generated from Gradle

From the `build.gradle.kts` example in section 3:

1. Run `./gradlew generatePomFileForMavenJavaPublication`.
2. Open `build/publications/mavenJava/pom-default.xml` and locate `jackson-databind` and `slf4j-api`.
3. Note the `scope` of both dependencies in the POM and explain how it relates to `api`/`implementation`.
4. Check whether JUnit appears as a dependency of the main artifact.
5. State what could change if the publisher uses custom variant metadata or publishes something different from `components["java"]`.

There is no need to upload artifacts to a real repository to complete this exercise.

### Exercise 3 — Finding a Release Bug

A consumer adds `com.example:report-core:1.3.0`. Code compiles normally, yet calling the `generate()` method throws `NoClassDefFoundError: com/example/report/engine/Engine`. The published POM has no dependency on `report-engine`, even though the publisher's build had this JAR available on the test classpath.

Answer: does the error happen at compile time or runtime? Which metadata must be inspected? How should the publisher fix the dependency configuration if `Engine` is a mandatory runtime component? After fixing, how should the new release be verified from a consumer environment?

### Self-Check Questions

1. When a type from another library appears in the public API, why might `implementation` be inappropriate?
2. On which classpaths do `runtimeOnly` and `compileOnly` differ?
3. Why might a POM generated by Gradle `java-library` put `implementation` under `runtime` scope, while a plain Maven project usually needs `compile` to build code referencing the dependency?
4. Does `optional=true` automatically install the dependency for every consumer?
5. Does `dependencyManagement` itself add dependencies to the classpath?
6. When a Gradle consumer works yet a Maven consumer fails, which metadata types should be compared?
7. What in a pipeline better proves that a release's dependency metadata accurately reflects the real API and runtime needs?

Keeping dependency information accurate means **every library is published with the constraints consumers truly need to compile, run, and integrate**. That is part of the publisher's responsibility when putting JVM libraries on Maven Central, and the basis for consumers to verify releases proactively and reproducibly.
