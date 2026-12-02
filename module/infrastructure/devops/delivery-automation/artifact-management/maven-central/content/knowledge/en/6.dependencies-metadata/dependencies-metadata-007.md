# Avoiding Putting Test-Only or Build-Only Dependencies into the User Contract

A JVM library after release to Maven Central is not just a `.jar` file. The release also includes **a POM and metadata describing other required libraries**. Maven, Gradle, and consumer build tools read this metadata to find dependencies to download. If scoped incorrectly, a testing library such as JUnit, a code generation tool, or a build plugin can be required for download in a user's project, even though production code does not use it at all.

For example: the team developing `com.example.libs:invoice-client:1.4.0` uses JUnit for testing, Jackson for data processing, and a plugin to sign artifacts before release. **Jackson can be a production dependency; JUnit and the signing plugin serve only building/releasing.** Each role must be clearly separated so that the POM, Gradle Module Metadata, and the consumer's dependency graph accurately reflect the library's runtime requirements.

This lesson belongs to the **Dependencies and Metadata** track of the workflow for publishing JVM libraries to Maven Central. The goal is to classify dependencies right from the build script, read the generated metadata, and verify with a fresh consumer project in CI.

## 1. What Is the "User Dependency Contract"?

For a released library, the dependency contract expresses what **consumers truly need** to compile, run, and integrate that library. It has two layers:

- **API contract:** types, classes, methods, and annotations appearing in the public interface. Consumers may need them on the **compile classpath**.
- **Runtime contract:** libraries that the release's bytecode needs when running, even if they are only used inside the implementation.

Alongside these are **internal development-process dependencies**: testing frameworks, test runners, code coverage, linters, formatters, annotation processors, Maven/Gradle plugins, and artifact signing or documentation generation tools. These components serve **the process of producing the JAR**, and do not automatically become user dependencies.

| Actual Role | Example | Where It Needs to Appear | Should Consumers Be Forced to Download It by Default? |
| --- | --- | --- | --- |
| Type used in public API | `com.fasterxml.jackson.databind.JsonNode` appearing in method signatures | Consumer's compile classpath | **Yes**, if the public API depends on that type |
| Library used by implementation at runtime | JSON processor called in internal code | Consumer's runtime classpath | **Yes**, unless shaded/guaranteed by another mechanism |
| Unit testing framework | JUnit Jupiter, Mockito | Library's test compile/runtime | **No** |
| Test runner/engine | JUnit Platform launcher, test runtime logging backend | Library's test runtime | **No** |
| Annotation processor | A processor running at compile time to generate code | Build's processor classpath | **No**, unless generated runtime code truly needs a separate dependency |
| Build/release tools | Maven Compiler Plugin, Gradle plugin, GPG signing plugin | Build logic/plugin classpath | **No** |
| API supplied by runtime environment | Servlet API in an application deployed into a servlet container | Library's compile, host-supplied at runtime | **Do not bundle via library**, yet must clearly document host requirements |

Notice the difference between **"present in the POM"** and **"pulled into the consumer's dependency graph."** For example, Maven can record a JUnit dependency with `<scope>test</scope>` in the published POM; that entry remains visible when opening the POM, yet is not a transitive dependency on the consuming application's classpath.

## 2. Maven: Scope Determines Propagation Capability

A Maven dependency declaration can have `scope`, `optional`, and other attributes. Scope tells Maven at which stage the artifact is used and how it traverses transitive dependency relationships.

| Maven Scope | Used When Building Library | Propagated to Consumer? | Appropriate Usage |
| --- | --- | --- | --- |
| `compile` (default) | Producer's compile, test, runtime | Usually a transitive dependency serving compile/runtime | Library actually needed to compile and run production code |
| `runtime` | Test/runtime, not on the producer's compile classpath | Present in consumer's runtime | Component only needed at runtime, not to compile the producer |
| `test` | Compiling/running producer's tests | **Not** transitive to consumers | JUnit, Mockito, AssertJ, test-only fixture sets |
| `provided` | Producer's compile/test; runtime environment is responsible for supplying it | **Not** transitive like a normal dependency | Servlet API, API supplied by application server/host |
| `system` | Depends on a fixed internal file path | Should not be used for library publishing | Avoid using as it is not reproducible on other machines |
| `import` | Used with POM in `dependencyManagement` | Not a regular runtime dependency | Importing a BOM for version management |

**Do not choose `test` or `runtime` just because you see "only used internally in code."** If `src/main/java` source code needs a library to compile, a Maven project usually needs it with `compile`, even if that library does not appear in the public API. Standard Maven POMs do not have a rich semantic `api`/`implementation` split like Gradle.

### POM Example: Production Dependency and Test Dependency

```xml
<dependencies>
  <!-- Production code needs this library -->
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
    <!-- compile is the default scope -->
  </dependency>

  <!-- Only for compiling/running the library's unit tests -->
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
  </dependency>

  <!-- Only serves mocking in tests -->
  <dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-core</artifactId>
    <version>5.14.2</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

The versions above are examples to illustrate structure; when implementing, choose versions suitable for your JDK and project policy. In this POM, Jackson is treated by Maven as a production code dependency; JUnit and Mockito remain dependencies of **testing the library**, and are not pulled into a user's project when that project declares `com.example.libs:invoice-client:1.4.0`.

A common mistake is forgetting `<scope>test</scope>`. Maven defaults to `compile`, and when the POM is published, the testing library can become an unnecessary transitive dependency.

### `provided` Does Not Mean "Not Needed at Runtime"

Suppose a library integrates with the Servlet API, while the servlet container supplies the actual API at runtime:

```xml
<dependency>
  <groupId>jakarta.servlet</groupId>
  <artifactId>jakarta.servlet-api</artifactId>
  <version>6.0.0</version>
  <scope>provided</scope>
</dependency>
```

`provided` requires the producer to have the API to compile, yet Maven does not automatically make it a normal transitive dependency for consumers. **The consuming system must run in an environment with a compatible API**. If no host actually provides it, users may encounter `ClassNotFoundException` or `NoClassDefFoundError` at runtime.

Therefore, do not use `provided` to hide a mandatory runtime dependency merely to make the POM look cleaner.

### `optional` Is Not a Shortcut for Mandatory Dependencies

```xml
<dependency>
  <groupId>com.example.integrations</groupId>
  <artifactId>optional-provider</artifactId>
  <version>1.2.0</version>
  <optional>true</optional>
</dependency>
```

In Maven, `optional=true` primarily prevents that dependency from being automatically transitively passed to consumers. This is suitable when the library has an **optional feature** and users only need to add the provider if enabling that feature. If the entire core API fails without the provider, declaring `optional` causes metadata to no longer accurately reflect the contract, pushing failures late into runtime.

## 3. Maven: Build Plugins Belong to a Separate Space

Maven plugins are declared in `<build><plugins>` or `<pluginManagement>`. They help compile, test, generate sources/Javadoc, sign artifacts, and deploy. These are **not** library dependencies for user applications to download and use.

Example test tool configuration:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.2</version>
    </plugin>
  </plugins>
</build>
```

This plugin participates in running tests when building **the library being published**. It does not become a transitive `<dependency>` of the consuming application. Dependencies that a plugin itself uses also belong to the plugin/build classpath scope.

Note: a consumer using the library via `<dependency>` does not execute the publisher's plugins merely because plugins are written in the POM. The **parent POM** mechanism is a different relationship: if a project intentionally declares a POM as `<parent>`, it can inherit build configuration according to Maven rules. Do not conflate parent relationships with dependency relationships.

### Annotation Processors Must Use the Right Path

Some code generation tools require an annotation processor during compilation. With Maven, processors can be configured separately in the Maven Compiler Plugin, depending on plugin/JDK version and the project's processor mechanism. Illustrative example:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <annotationProcessorPaths>
          <path>
            <groupId>com.example.tools</groupId>
            <artifactId>source-generator</artifactId>
            <version>1.0.0</version>
          </path>
        </annotationProcessorPaths>
      </configuration>
    </plugin>
  </plugins>
</build>
```

The GAV `com.example.tools:source-generator:1.0.0` in the example is hypothetical. A processor is used to **generate bytecode/source before packaging**, and does not itself become a runtime dependency of users. However, if the generated code references a runtime library, then **that runtime library must still be declared in the appropriate scope**. Inspect the build output, not just where the processor sits.

## 4. Gradle `java-library`: `api` and `implementation`

The Gradle `java-library` plugin helps describe the boundary between the API and implementation more clearly. This is a notable advantage when publishing a JVM library, because Gradle consumers can receive metadata distinguishing dependency variants.

| Gradle Configuration | On Producer's Compile? | What Does Consumer Need? | Usage |
| --- | --- | --- | --- |
| `api` | Yes | Consumer has the dependency on compile and runtime classpaths | Types/components belonging to the public API contract |
| `implementation` | Yes | Consumer needs the dependency at runtime; Gradle typically does not put it on consumer's compile classpath | Internally used libraries |
| `compileOnly` | Yes | By default not published as a runtime dependency | Host-supplied APIs, compile-only use |
| `runtimeOnly` | No | Consumer's runtime dependency | Drivers/providers needed at runtime |
| `testImplementation` | Present in producer's tests | Does not become a dependency of the published main component | Producer's unit/integration tests |
| `testRuntimeOnly` | Test runtime only | Does not become a dependency of the main component | Test engine/launcher, test-specific logging backend |
| `annotationProcessor` | Producer's processor classpath | Does not automatically become a consumer dependency | Compile-time code generation tools |

**Read `implementation` properly:** it **is not an "unpublished private dependency."** If the library's bytecode calls code from `implementation` at runtime, users need that dependency. Gradle publishes it in the runtime variant and, when generating a Maven POM from the Java component, typically maps it to `runtime` scope. Thus consumers still download the dependency at runtime.

Conversely, `testImplementation` and `testRuntimeOnly` belong to testing configurations; they are not attached to the main Java component when published normally.

### Gradle Kotlin DSL Example: Writing in the Right Place

```kotlin
// build.gradle.kts
plugins {
    `java-library`
    `maven-publish`
}

repositories {
    mavenCentral()
}

dependencies {
    // JsonNode appears in invoice-client's public API.
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")

    // Only used by internal code for string handling.
    implementation("org.apache.commons:commons-lang3:3.14.0")

    // Only used for building/running invoice-client's tests.
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.0")
}

tasks.test {
    useJUnitPlatform()
}

group = "com.example.libs"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "invoice-client"
        }
    }
}
```

In the `plugins` block above, the two identifiers `java-library` and `maven-publish` are **core plugins**. They run during the build, not as application dependencies. `maven-publish` uses `components["java"]` to create a Maven publication from the Java component, thereby reflecting the metadata of the configurations in `dependencies`.

An example public API could be:

```java
package com.example.libs;

import com.fasterxml.jackson.databind.JsonNode;

public interface InvoiceClient {
    JsonNode fetchInvoice(String invoiceId);
}
```

Because consumers need `JsonNode` to compile against this API, `jackson-databind` is declared as `api`. If Jackson types never appear in the public API and are only used inside the implementation, it can be switched to `implementation` to reduce the consumer's compile classpath. That is a decision grounded in actual source code/bytecode.

Instead, JUnit and the JUnit Platform launcher only support testing; do not put them into `api`, `implementation`, or `runtimeOnly` of the main component just to fix test execution errors.

## 5. Published Metadata: Maven POM and Gradle Module Metadata

Maven Central primarily serves artifacts by **GAV** coordinate (`groupId:artifactId:version`). Inside the same version path there may be:

```text
com/example/libs/invoice-client/1.4.0/
  invoice-client-1.4.0.pom
  invoice-client-1.4.0.jar
  invoice-client-1.4.0-sources.jar
  invoice-client-1.4.0-javadoc.jar
  invoice-client-1.4.0.module       # Present if Gradle publishes Gradle Module Metadata
```

These are illustrative filenames and do not claim the GAV exists on Maven Central. The POM and metadata must be published alongside the artifact per release workflow requirements. Beyond dependencies, there is also important information such as description, license, source repository, and developer info.

When creating a publication from `components["java"]`, Gradle can publish both **Maven POM** and **Gradle Module Metadata** (`.module`), unless disabled and provided publishing tools support it. The two formats have different levels of expressiveness:

| Producer Configuration in Gradle | Usually Maps to Maven POM | Variant in Gradle Module Metadata |
| --- | --- | --- |
| `api(...)` | `<scope>compile</scope>` | Compile and runtime matching the API |
| `implementation(...)` | `<scope>runtime</scope>` | Runtime variant, not forcing consumers to compile with internal dependencies |
| `runtimeOnly(...)` | `<scope>runtime</scope>` | Runtime variant |
| `testImplementation(...)` | Not exported as a dependency of the main Java component | Not part of main variants |
| `testRuntimeOnly(...)` | Not exported as a dependency of the main Java component | Not part of main variants |
| `annotationProcessor(...)` | Not a runtime dependency of the main component | Processor classpath serving the producer |

The table describes the typical Java component case with `maven-publish`; custom components, publishing plugins, or advanced variant configurations may yield different results. Therefore, **inspect the actual POM/metadata files** prepared for upload, rather than merely trusting that syntax in the build script is guaranteed sufficient.

With plain Maven, `<scope>test</scope>` may still be recorded in the published POM to describe how the author tested the library, yet Maven does not place those dependencies into the consumer's transitive graph. With a Gradle Java component, test dependencies usually do not appear in the main publication's POM at all. **Both approaches can meet the goal of not forcing users to download test libraries.**

### Test Fixtures Are an Intentional Exception

Some libraries intentionally publish **test fixtures** so other projects can reuse sample data builders or test utilities. When using Gradle's `java-test-fixtures` and publishing the related variants, test fixtures can have separate dependencies and artifacts for consumers that **explicitly request** that fixture.

This is an explicitly designed supplemental contract, distinct from accidentally pulling `testImplementation` into the main library release. If public fixtures are supported, document how consumers request that variant and inspect the separate metadata.

## 6. Cases That Easily Cause Confusion

### Case 1: Using `implementation` to Hide a Type in the Public API

```java
// Public API forces the consumer to understand the JsonNode type.
public JsonNode findInvoice(String id);
```

If Gradle declares Jackson under `implementation`, the producer may build successfully, yet a Gradle consumer may lack Jackson on the compile classpath when compiling code calling this public API. Either move Jackson to `api`, or redesign the public API so it does not leak types from external libraries (e.g., returning a DTO owned by the library itself).

### Case 2: Moving Every Dependency You "Don't Want Seen" to `compileOnly`

`compileOnly` is solely an assertion that the dependency is needed for compiling the producer and must not be automatically placed onto the runtime of the main publication. If runtime bytecode still calls classes from that dependency, consumers can encounter class-loading errors. Use it only when the runtime environment or consumer has an appropriate provision mechanism and that requirement is clearly documented.

### Case 3: Using a Logging Backend in a Public Library

A library usually needs a **logging API** such as `slf4j-api`, yet should not automatically lock every consumer to a specific **logging backend** just to run unit tests. You can choose:

```kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")

    // Backend only used when running the library's tests.
    testRuntimeOnly("ch.qos.logback:logback-classic:1.5.12")
}
```

When publishing the main component, `logback-classic` in `testRuntimeOnly` does not become a runtime dependency of consumers. Users pick the backend suited to their own application.

### Case 4: Mixing Test Dependencies with Plugin Dependencies

For example, a test reporting plugin has internal dependencies used to run the plugin. That is the plugin's classpath, distinct from the library's `testImplementation` and even more distinct from production code's `implementation`. When using Gradle `plugins { id("...") version "..." }`, plugins are resolved via plugin repository mechanisms and do not automatically enter the library's `apiElements`/`runtimeElements` variants.

### Case 5: Treating a BOM Like a Runtime JAR

A BOM manages versions; in Maven it is normally imported via `dependencyManagement` with `<type>pom</type>` and `<scope>import</scope>`. A BOM does not mean consumers need a runtime JAR named BOM. Gradle has an equivalent `platform(...)` mechanism for managing version constraints. Do not turn a version management dependency into a runtime implementation without reason.

## 7. Checking Metadata Before Signing and Releasing

When preparing to push a library to Maven Central, inspect **the output of the publishing process** instead of merely reading `pom.xml` or `build.gradle.kts`. Incorrect metadata will affect many consumers once the release is immutable.

### With Maven

```bash
# View the dependency graph of the author's project itself.
mvn dependency:tree

# View the effective POM configuration, including inheritance/parent/profiles.
mvn help:effective-pom

# Run full tests and packaging before inspecting artifacts.
mvn verify
```

In the producer's `dependency:tree`, JUnit and Mockito may appear because the producer **has tests**; that does not prove consumers will also pull them in. Open the POM prepared for publishing, check `scope`/`optional`, and create a clean consumer project to verify **the actual transitive graph**.

### With Gradle

```bash
# View the producer's test configuration (JUnit may be visible).
./gradlew dependencies --configuration testRuntimeClasspath

# View the main component's runtime (should not contain test-only libs).
./gradlew dependencies --configuration runtimeClasspath

# Inspect information about the project's outgoing variants.
./gradlew outgoingVariants

# Generate local POM and metadata for the mavenJava publication.
./gradlew generatePomFileForMavenJavaPublication
./gradlew generateMetadataFileForMavenJavaPublication

# Can test-publish to the local Maven repository for consumer testing.
./gradlew publishToMavenLocal
```

With the `mavenJava` publication, the generated POM file usually resides in the build directory, for example:

```text
build/publications/mavenJava/pom-default.xml
build/publications/mavenJava/module.json
```

Names, locations, or tasks may differ when publication names and plugins change. The generated files are **artifacts for content inspection**, whereas `publishToMavenLocal` only installs into the build machine's local Maven repo; it **does not** mean the library has been released to Central.

To test isolation of test dependencies, do not run the consumer solely on a machine that already holds the producer's artifacts. Test in a clean environment or a separate staging/accessible repository, so cache and `mavenLocal()` do not mask omissions.

## 8. Testing from a Clean Consumer

A hypothetical consumer has only the dependency:

```xml
<!-- pom.xml of another project, not the library's POM -->
<dependency>
  <groupId>com.example.libs</groupId>
  <artifactId>invoice-client</artifactId>
  <version>1.4.0</version>
</dependency>
```

or:

```kotlin
// consumer's build.gradle.kts
dependencies {
    implementation("com.example.libs:invoice-client:1.4.0")
}
```

Both examples use a hypothetical GAV; they only work after this artifact has been published to a repository the consumer can read. In an independent consumer project:

1. Configure Maven Central or a test repository containing the release; do not rely on a `mavenLocal()` that exists only on the author's laptop.
2. Verify the consumer **can compile** when calling the public API. If a type is missing on the compile classpath, an API dependency may have been misplaced into Gradle's `implementation`.
3. Print the **runtime** dependency graph. Mandatory dependencies must be present; JUnit/Mockito/test runners, annotation processors, and publishing plugins must not appear simply from consuming the library.
4. Run a simple consumer smoke test. If a runtime class is missing, review `runtimeOnly`, `implementation`, or `provided`/`compileOnly`.
5. Inspect the POM and (if present) `.module` from the exact published repository; compare against the intent declared in the build.

Reference commands in the consumer:

```bash
# Maven consumer: inspect runtime dependency tree.
mvn dependency:tree -Dscope=runtime

# Gradle consumer: inspect runtime and compile separately.
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration compileClasspath
```

A consumer may have **its own test dependencies**, or happen to use the same test library through another source. Therefore, if JUnit appears, trace **the path leading to the dependency** instead of immediately concluding that the release is pulling JUnit along. With Gradle, `dependencyInsight` helps find the source of a specific module; Maven's `dependency:tree` also has the `-Dincludes=...` filter.

## 9. Recommended CI/CD Workflow Before Uploading to Maven Central

```mermaid
flowchart TD
    A["Declare dependencies by role"] --> B["Build and run producer tests"]
    B --> C["Generate JAR, POM, and publication metadata"]
    C --> D{"Inspect POM / variants"}
    D -->|"Wrong scope or missing runtime"| A
    D -->|"Valid"| E["Clean consumer project: compile + smoke test"]
    E --> F{"Graph accurate, no test/build tools leaked?"}
    F -->|"Not yet"| A
    F -->|"Passed"| G["Package, sign, and publish to Maven Central"]
    G --> H["Verify artifact and dependencies from live repository"]
```

A short checklist that can be included in release reviews:

- Which dependencies appear in the **public API**? Gradle needs `api`; Maven needs a POM with sufficient dependencies for consumer compilation.
- Which dependencies are truly needed at **runtime**? Do not move them to test/provided/compileOnly just to hide them.
- Are JUnit, Mockito, AssertJ, test runners, or test loggers still in the consumer's runtime graph **because of this artifact**?
- Are annotation processors, Maven/Gradle plugins, and signing tools properly on the **build classpath**, not becoming application libraries?
- Did the POM and Gradle Module Metadata generate the right scopes/variants? Is any optional dependency declared mandatory or vice versa?
- Can a clean consumer build/run after fetching the GAV from a test repository or Maven Central?

These checks complement Central's general publishing requirements: valid namespace, POM metadata for project/license/SCM, source and documentation artifacts (where applicable), signatures, and release verification. Having the **right namespace and signed artifacts** does not automatically guarantee the **right dependency contract**.

## 10. Common Errors Table

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Maven consumer downloads JUnit/Mockito despite only calling library API | Forgot `<scope>test</scope>`, or another library pulls test framework into runtime | Inspect published POM, `dependency:tree`, and the dependency path leading to JUnit |
| Gradle consumer downloads test runner alongside library | Put runner into `implementation`/`runtimeOnly` of the main component | Move to `testRuntimeOnly` or corresponding test configuration |
| Consumer fails to compile with public API type | Gradle producer used `implementation` instead of `api` | Use `api` or design the API without depending on external types |
| Consumer misses a class from a supporting library at runtime | Mis-declared `compileOnly`/`provided` | Move mandatory dependency to runtime or document host contract clearly |
| A JAR serving only code generation appears in runtime POM | Annotation processor misplaced in project dependencies | Move to `annotationProcessor`/processor path or plugin classpath |
| Consumer is forced to use author's logging backend | Backend used for tests placed in main `runtimeOnly` | Move backend to `testRuntimeOnly`, let consumer choose |
| Producer tests pass, consumer CI fails | Only tested producer build, did not verify metadata and graph from clean consumer | Create a smoke project consuming the published artifact |
| `publishToMavenLocal` succeeds yet Central has no release | Confused local publish with Central publish | Use a valid Portal Publisher/CI workflow; verify the live release |

## 11. Scenario Exercises and Answers

**Scenario A.** A Gradle library uses Mockito in `src/test` and does not use Mockito in `src/main`. A developer puts `implementation("org.mockito:mockito-core:...")` because "tests compile." What is wrong and how should it be changed?

**Answer:** `implementation` belongs to the main component and is usually published for consumer runtime. It must be changed to `testImplementation` because Mockito serves only code in `src/test`. Re-check the main component's runtime classpath, generated POM, and clean consumer.

**Scenario B.** A Java library returns `JsonNode` in a public method. The Gradle producer uses `implementation("com.fasterxml.jackson.core:jackson-databind:...")`. The producer builds, yet a consumer cannot resolve `JsonNode`.

**Answer:** `JsonNode` is part of the public API; move Jackson to `api` of the `java-library` plugin, or replace with a public type defined by the library itself. Verify the consumer's compile classpath and published metadata.

**Scenario C.** A published Maven POM declares JUnit with `<scope>test</scope>`. A reviewer sees `junit-jupiter` in the POM file and concludes every consumer will download JUnit. Is that conclusion accurate?

**Answer:** No. `test` can appear in the producer's POM without propagating as a transitive dependency of consumers. Verify the consumer dependency tree; **presence in the POM** is not equivalent to **appearing on the runtime/compile classpath**.

**Scenario D.** A library integrates with a servlet container and therefore declares `jakarta.servlet-api` as `provided`. Someone else wants to use the library in a standalone application without a servlet container. What issue might they face?

**Answer:** The servlet API is assumed to be supplied by the host. A standalone application lacking a suitable API/implementation may fail at compile time or runtime. The development team must document host requirements clearly, split out an integration module, or adjust the design/dependency scope to match real usage.

**Scenario E.** CI built and signed the JAR and reported a successful Maven Central publish. The team did not inspect the POM and discovered consumers had to install one of the producer's annotation processors just to run.

**Answer:** Determine whether the processor is needed only at build time or whether generated code actually depends on a processor runtime. If it is a build tool, separate it from runtime dependencies in the POM; if bytecode needs a runtime library, declare that exact runtime library. Run clean consumer tests before releasing the next version.

## 12. References

- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scope, optional, and transitive dependencies.
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): checking the dependency tree.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`, `implementation` configurations, and library variants.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): roles of dependency configurations.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): creating Maven publications, POM, and metadata.
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): compile/runtime variant selection mechanism.
- [Maven Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): foundational requirements for public releases.

A release can contain the right code, the right signatures, and the right GAV coordinates yet still cause users trouble if metadata declares dependencies incorrectly. Classifying dependencies by **API, runtime, testing, and build**, inspecting the output POM/Gradle metadata, and then testing with a clean consumer is how you ensure users receive only the components the library truly needs.
