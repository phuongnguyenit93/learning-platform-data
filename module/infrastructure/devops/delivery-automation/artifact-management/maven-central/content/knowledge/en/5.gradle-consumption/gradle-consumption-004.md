# Declaring dependencies and choosing the right `api` or `implementation` configuration

A Java application or JVM library can consume artifacts published on Maven Central using Gradle. However, **declaring the right library coordinates is only the first step**: we also need to decide whether that dependency belongs to `api` or `implementation`. This choice affects the classpath of the project under development, what other projects see when they depend on our library, and the metadata published for consumers.

Within the **Consuming with Gradle** section, this lesson focuses on the scenario of developing a **JVM library**: a library that exposes a public API while using third-party libraries for internal processing. This knowledge is essential when using and publishing libraries via Maven Central, where Gradle and Maven may both consume the same release.

After this lesson, you will be able to:

- Declare dependencies by `group:artifact:version` coordinates in Gradle Kotlin DSL and Groovy DSL.
- Distinguish `api` from `implementation` based on **public API contract** versus **implementation details**.
- Predict which libraries appear on the compile or runtime classpath of a consuming module.
- Use `java-library` and `maven-publish` to propagate dependency information accurately when publishing a JVM library.
- Inspect the dependency graph and resolve common configuration errors.

## 1. Dependencies in Gradle consist of coordinates and configurations

For libraries published to Maven Central, coordinates typically have three **GAV** parts:

| Component | Example | Role |
|---|---|---|
| Group | `org.apache.commons` | Namespace of the publisher |
| Artifact | `commons-lang3` | Artifact/library name |
| Version | `3.14.0` | Release version |

The full coordinates are `org.apache.commons:commons-lang3:3.14.0`. In Gradle Kotlin DSL (`build.gradle.kts`), the standard declaration is:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

The three parts of the `implementation(...)` line have different meanings:

1. `implementation` is a **dependency configuration** provided by the Java plugin.
2. The string `org.apache.commons:commons-lang3:3.14.0` identifies the **specific artifact** to download.
3. `mavenCentral()` declares the **repository for Gradle to query**, not part of the GAV.

Gradle can also use corporate repositories, Maven local, or mirrors configured in the project. Downloaded artifact files usually reside in the Gradle dependency cache; the cache location and layout are implementation details and should not be used as stable paths for referencing JARs manually.

### Kotlin DSL and Groovy DSL

The same dependency is written in two corresponding syntaxes:

| Gradle Kotlin DSL: `build.gradle.kts` | Gradle Groovy DSL: `build.gradle` |
|---|---|
| `implementation("org.apache.commons:commons-lang3:3.14.0")` | `implementation 'org.apache.commons:commons-lang3:3.14.0'` |
| `api("com.fasterxml.jackson.core:jackson-databind:2.17.2")` | `api 'com.fasterxml.jackson.core:jackson-databind:2.17.2'` |
| `mavenCentral()` | `mavenCentral()` |

The syntax differs, but the configuration intent is the same. You must use the proper syntax for your build file; do not mix Groovy expressions into a `.gradle.kts` file.

## 2. Why is `api` different from `implementation`?

Suppose there are three modules in a project:

```text
consumer (application)
   |
   +-- depends on document-parser (library we write)
                      |
                      +-- jackson-databind (types exposed in public API)
                      |
                      +-- commons-lang3 (used only in internal implementation)
```

The `document-parser` module has a public method returning `com.fasterxml.jackson.databind.JsonNode` from Jackson. The author of `consumer` needs to see the `JsonNode` type **at compile time** to call the method. By contrast, if `document-parser` only uses `StringUtils` from Commons Lang inside the method body, the source code of `consumer` does not need to know that detail.

Here is the core distinction:

- **`api`**: used for dependencies that the **library's public API** exposes to consumers. This configuration puts the dependency on the current module's compile classpath **and** exposes it to the compile classpath of consuming modules that depend on the library through the appropriate dependency propagation mechanism.
- **`implementation`**: used for dependencies serving **internal implementation**. The dependency is on the compile and runtime classpaths of the current module, but normally **is not leaked onto the compile classpath** of consuming modules. It still needs to be resolved for the consuming module's runtime if the library uses that dependency at execution time.

Both configurations can put the dependency on the library's runtime classpath. Therefore, **`implementation` does not mean the dependency is unneeded at runtime**, and **`api` does not mean the dependency's source code is packaged into the main JAR**.

### Comparison table

| Criterion | `api` | `implementation` |
|---|---|---|
Current library compiles against the dependency | Yes | Yes |
Current library uses the dependency at runtime | Yes, if needed at runtime | Yes, if needed at runtime |
Other modules depending on this library see the dependency on **compile classpath** | Yes | Normally no |
Other modules depending on this library have the dependency on **runtime classpath** | Yes | Yes |
When to choose | Types in public methods, public superclasses/interfaces, parameters, or API contracts requiring the dependency | Code inside method bodies, internal logging, parsers/utilities hidden behind an interface |
Design meaning | Part of the public contract with consumers | Implementation detail replaceable without changing the API |

When talking about “public API”, do not look only at `public` in method names. Examine parameter types, return types, public generic types, public superclasses/interfaces, and every part of the API surface that consumer code must compile against. If the public API does not expose types from a library, prefer `implementation` because it shrinks dependencies on the consumer's compile classpath and reduces impact when internal details change.

## 3. You must apply the `java-library` plugin to get `api`

In a normal Java project, the `java` plugin provides `implementation`, `compileOnly`, `runtimeOnly`, `testImplementation`, and other common configurations. The **`java-library` plugin extends the `java` plugin and adds `api`** to express the difference between library contracts and implementation details.

Example of a library module using Gradle Kotlin DSL:

```kotlin
plugins {
    `java-library`
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    implementation("org.apache.commons:commons-lang3:3.14.0")

    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

The coordinates `com.example` here are **illustrative for a learner-built module**, not an actual release on Maven Central. In a real published project, `group` must belong to a namespace you are authorized to use.

If using **Groovy DSL** (`build.gradle`), the equivalent is:

```groovy
plugins {
    id 'java-library'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    api 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    implementation 'org.apache.commons:commons-lang3:3.14.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

test {
    useJUnitPlatform()
}
```

If you declare `api(...)` in a module that only applies the `java` plugin, Gradle may report that the `api` method/configuration cannot be found. Enable the `java-library` plugin in the **library module exposing an API**, not in every application module that only consumes libraries.

## 4. Source code example: choosing `api` based on the public contract

Suppose the `document-parser` module provides a Java class:

```java
package com.example.parser;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.commons.lang3.StringUtils;

import java.io.IOException;

public final class DocumentParser {
    private final ObjectMapper mapper = new ObjectMapper();

    public JsonNode parse(String json) throws IOException {
        if (StringUtils.isBlank(json)) {
            throw new IllegalArgumentException("JSON content must not be empty");
        }
        return mapper.readTree(json);
    }
}
```

Analyzing each dependency:

| Library | Role in `DocumentParser` | Should declare as |
|---|---|---|
`jackson-databind` | `JsonNode` is the **return type of a public method**; consumers need this type to compile | `api` |
`commons-lang3` | `StringUtils.isBlank(...)` only appears inside the method body, not in the public contract | `implementation` |

The `consumer` module uses it:

```java
package com.example.consumer;

import com.example.parser.DocumentParser;
import com.fasterxml.jackson.databind.JsonNode;

public final class App {
    public static void main(String[] args) throws Exception {
        JsonNode data = new DocumentParser().parse("{\"name\":\"An\"}");
        System.out.println(data.path("name").asText());
    }
}
```

Because Jackson is declared `api` in `document-parser`, `consumer` can use the `JsonNode` type propagated to it during compilation. `consumer` does not need to declare Commons Lang directly just to call `DocumentParser.parse(...)`.

In a real application, if `consumer` **directly calls Jackson APIs beyond `document-parser`'s contract**, declaring Jackson directly in `consumer` remains a more explicit and maintainable way to express the dependency. Do not rely on transitive dependencies accidentally.

### Verifying in a multi-module project

Create the structure:

```text
gradle-dependency-demo/
├── settings.gradle.kts
├── document-parser/
│   ├── build.gradle.kts
│   └── src/main/java/com/example/parser/DocumentParser.java
└── consumer/
    ├── build.gradle.kts
    └── src/main/java/com/example/consumer/App.java
```

The `settings.gradle.kts` file:

```kotlin
rootProject.name = "gradle-dependency-demo"
include("document-parser", "consumer")
```

Set up `document-parser/build.gradle.kts` per the example in section 3; in `consumer/build.gradle.kts`:

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(project(":document-parser"))
}

application {
    mainClass = "com.example.consumer.App"
}
```

After placing the Java files in the proper locations, you can test with the Gradle Wrapper:

```sh
./gradlew :consumer:compileJava
./gradlew :consumer:run
```

On Windows, replace `./gradlew` with `gradlew.bat`. The purpose of the example is to explain dependency propagation; it assumes the project already has a compatible Gradle Wrapper, JDK, and Java setup.

To see the effect of the configuration choice, try changing **only** the Jackson declaration in `document-parser` from `api(...)` to `implementation(...)`, then recompile `consumer`. Because `App.java` needs `JsonNode` on the compile classpath, compiling `consumer` can fail with a missing type or inaccessible public type error. Switching back to `api(...)` accurately expresses the contract and restores type propagation to `consumer`.

Note: changing `api` to `implementation` might not cause an error if `consumer` also declares Jackson directly or receives Jackson through another dependency branch. When verifying, always inspect the **actual `compileClasspath`** instead of inferring solely from compilation success.

## 5. Which configurations appear on which classpath?

In the Gradle Java ecosystem, two classpaths are commonly inspected:

- `compileClasspath`: classes/APIs visible to the compiler when compiling main source code.
- `runtimeClasspath`: classes and resources required when executing main source code.

For a Java Library module, configurations can be understood through the following table:

| Declared configuration | Present when compiling current module | Present when running current module | Present on consumer's compile classpath | Purpose |
|---|---|---|---|---|
`api` | Yes | Yes | Yes | Dependency belongs to the public API contract |
`implementation` | Yes | Yes | No, via this dependency edge | Implementation detail |
`compileOnly` | Yes | Not added automatically | Not added automatically | Needed at compile time; another environment provides it at runtime |
`runtimeOnly` | No | Yes | No | Used only at runtime, such as a driver or backend |
`testImplementation` | Only for test compilation | Only during test execution | No | Testing library |

The table describes dependency propagation under the standard Java Library plugin configuration. The final classpath also depends on other dependencies, selected variants, version constraints, and project-specific Gradle configuration.

Example:

```kotlin
dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    implementation("org.apache.commons:commons-lang3:3.14.0")
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.13")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
```

This is an **example of independent configuration types**, not a requirement for every project to use all five. With `compileOnly`, you must be sure that the runtime environment or another dependency will provide the corresponding classes if the code actually needs them at runtime.

If a compile-time dependency's type still appears in the public API while the dependency is not needed at runtime, the `java-library` plugin provides the specialized `compileOnlyApi` configuration. Choose this configuration only when you clearly understand consumer and runtime requirements; for ordinary libraries, `api` and `implementation` are the two primary choices.

### Benefits for build speed and stability

When only internal code or an `implementation` dependency changes without altering the public API, Gradle can avoid recompiling some dependent modules if classpath analysis determines that the library's ABI is unchanged. This separation also reduces redundant libraries on the consumer's compile classpath.

Conversely, putting every dependency into `api` enlarges the public dependency surface, increasing the chance of affecting downstream modules when changing dependencies or versions. Therefore, **consider `implementation` by default and choose `api` only when consumers truly need types/APIs from that dependency**.

## 6. Consuming artifacts from Maven Central or from another module

Syntax for using a published library:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

In an application that only uses Commons Lang, `implementation` is the normal choice. An application does not publish a public API for other libraries to use, so there is no need to declare `api` just to call `StringUtils`.

If the `document-parser` library **has already been published** to an accessible Maven repository, `consumer` can replace the project dependency with a GAV dependency:

```kotlin
dependencies {
    implementation("com.example:document-parser:1.0.0")
}
```

These are **illustrative coordinates**, resolvable only if the artifact `com.example:document-parser:1.0.0` has actually been published to the corresponding repository. In a multi-module project within the same workspace, use `implementation(project(":document-parser"))` so Gradle links the source module directly.

When consuming a published artifact from Maven Central, Gradle typically downloads the POM, main JAR, and related metadata to resolve dependencies and select the right variant. `-sources.jar` and `-javadoc.jar` files are auxiliary artifacts for reading source/documentation; they do not replace the main JAR on the compile/runtime classpath.

## 7. Impact of `api` and `implementation` when publishing a library

If a module is only run locally, mistaking `api` for `implementation` may not show up immediately. When publishing `document-parser` to Maven Central, that choice becomes an important part of the metadata provided to consumers.

With the `java-library` plugin, add the `maven-publish` plugin to `plugins` in `document-parser/build.gradle.kts` (keeping the dependency configuration from section 3):

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

In a real build file, there is only **one** `plugins` block; the snippet above shows its contents after adding `maven-publish`. Gradle will create a Maven publication from the Java component, including dependency information belonging to the appropriate variants. To generate the POM without pushing artifacts to a remote repository yet:

```sh
./gradlew :document-parser:generatePomFileForMavenJavaPublication
```

You can inspect the generated POM at `document-parser/build/publications/mavenJava/pom-default.xml`. With the standard configuration of `java-library` and `maven-publish`:

- Dependencies declared `api` are described with Maven scope `compile`.
- Dependencies declared `implementation` are described with Maven scope `runtime`.

From there, a Maven application consuming the release can receive Jackson on its compile classpath and Commons Lang at runtime, matching the library's contract and implementation. Meanwhile, when a Gradle consumer uses a release that includes **Gradle Module Metadata**, Gradle can choose richer variants beyond the scope mapping in the Maven POM.

`java-library` and `maven-publish` only handle building the publication; **real** publishing to Maven Central also requires an owned namespace, complete POM metadata, sources/Javadoc JARs, artifact signatures, and tooling/CI to upload and validate the release according to the workflow used. Successfully generating a POM does not mean artifacts have been signed or published.

### Watch out for metadata after API changes

Suppose version `1.0.0` has `JsonNode` in a method signature and declares Jackson as `api`. If you change Jackson to `implementation` while **keeping the public signature using `JsonNode`**, Gradle/Maven consumers may fail to compile when declaring only your library's GAV. That is a dependency contract bug, even though `document-parser`'s own source code still compiles successfully.

If you genuinely want to hide Jackson, **redesign the public API** so it does not expose Jackson types externally, for example by returning a library-defined DTO or an appropriate standard Java type. Only after changing the API does moving Jackson to `implementation` accurately reflect the architecture.

## 8. Inspecting and troubleshooting Gradle dependencies

At the root of the multi-module project, run:

```sh
./gradlew :document-parser:dependencies --configuration compileClasspath
./gradlew :document-parser:dependencies --configuration runtimeClasspath
./gradlew :consumer:dependencies --configuration compileClasspath
./gradlew :consumer:dependencies --configuration runtimeClasspath
```

Compare the two classpaths of `consumer`. Assuming no other dependencies exist in the example:

- `jackson-databind` must appear on `consumer`'s compile classpath because it is declared `api` in `document-parser`.
- `commons-lang3` must not appear on `consumer`'s compile classpath from that dependency edge, but will be present on the runtime classpath so internal code in `document-parser` works.

If you want to find out why an artifact appears and which version was selected:

```sh
./gradlew :consumer:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew :consumer:dependencyInsight --dependency jackson-databind --configuration compileClasspath
```

The `dependencyInsight` command shows the dependency path and the version/variant selection rules involved. When Gradle cannot download an artifact, check `repositories`, GAV, network connectivity, proxy, cache, private repo authentication, and compatibility between library versions and Java/Gradle.

| Symptom | Common cause | How to fix |
|---|---|---|
`Could not find method api()` or `api` is not recognized | Module has not applied `java-library` | Add the `java-library` plugin in the library module |
Consumer fails to compile a public return type | Dependency containing the public type was declared `implementation` | Change to `api` or redesign so the type is not exposed |
`Could not find ...` when resolving dependency | Incorrect GAV, missing `mavenCentral()`, or repository lacks the artifact | Check coordinates, repositories, and published version |
`NoClassDefFoundError` at runtime | Runtime-needed dependency was declared `compileOnly` or packaging missed classpath | Use `implementation`/`runtimeOnly` appropriately and inspect the runtime classpath |
Actual version differs from expected | Transitive dependencies, constraints, BOM, or resolution rules | Run `dependencyInsight` on the relevant configuration |
`gradle` succeeds on one machine but fails on another | Different repositories, JDK, or Gradle versions | Check the Wrapper, toolchain, and consistently declared repositories |

Do not resolve conflicts by declaring every transitive library directly without understanding the root cause. Identify which branch pulls in the dependency and which version is selected before adding constraints, exclusions, or upgrades.

## 9. Self-check exercises

**Scenario 1.** The `report-kit` library has a public method `public List<Report> generate()`; `Report` is a class defined by `report-kit` itself. The library uses Commons Lang only to normalize strings inside the method body. Should `api` or `implementation` be used for Commons Lang?

**Answer:** `implementation`; consumers do not have to compile against Commons Lang types in the public API.

**Scenario 2.** `report-kit` changes its signature to `public com.fasterxml.jackson.databind.JsonNode export()`. What should `jackson-databind` be declared with?

**Answer:** `api`; `JsonNode` is a public type that consumer code needs to see in order to compile. If you want to use `implementation`, change the API design to hide the Jackson type.

**Scenario 3.** A library module has `plugins { java }` and `dependencies { api("group:artifact:1.0") }`, and Gradle reports it does not recognize `api`. Where should you fix it?

**Answer:** Apply the `java-library` plugin in that module. `api` is a configuration of Java Library, not a default configuration of the basic Java plugin.

**Scenario 4.** A JAR published with `maven-publish` has an `implementation` dependency on Commons Lang. Will a consuming Maven project automatically be able to use Commons Lang to compile code calling `StringUtils`?

**Answer:** You should not assume so. In standard Maven POM mapping, an `implementation` dependency is published with scope `runtime`, meaning it does not provide Commons Lang on the Maven consumer's compile classpath. If the consumer calls `StringUtils` directly, the consumer should declare Commons Lang directly.

## 10. Practical rule of thumb

When adding a dependency to a JVM library, read the **public API signatures** before deciding on the configuration. If consumers must see types from the dependency to compile, choose `api`. If the dependency only serves inside the module, choose `implementation`. Other cases such as libraries used only for testing, needed only at runtime, or provided by an external environment use `testImplementation`, `runtimeOnly`, or `compileOnly` as needed.

After deciding, **inspect `compileClasspath` and `runtimeClasspath` of a real consumer** and read the generated Maven POM/metadata before publishing. Doing so ensures the library is consumed consistently across Gradle and Maven, reducing the risk of missing dependencies or accidentally exposing implementation details in a Maven Central release.
