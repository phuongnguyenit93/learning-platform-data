# Designing a Java Library with a Clear Public API and Test Publishing with Gradle

## 1. Comprehensive Practice: From API Design to a Consumable Artifact

This lesson belongs to the **Comprehensive Practice** group of the **Build Tool Gradle** topic. The goal is to complete a practical cycle: **design a Java 17 library with an easy-to-understand public API, separate implementation dependencies from the public contract, write unit tests, build JAR/sources/Javadoc, test-publish to a local Maven repository, and then consume the exact published artifact from an independent application**.

When a library passes `./gradlew :library:build`, that only proves it compiles and tests itself. It **does not prove** that the published artifact has the right coordinates, valid metadata, does not leak implementation dependencies onto the consumer's compile classpath, or that a consumer actually runs. Therefore, this lesson uses **a producer, a published Maven module, and a consumer reading the module from the repository** instead of the consumer depending directly on `project(":library")`.

After this lesson, you can:

1. Define a public API using a small interface, record, and factory, with documentation and an exception contract.
2. Keep the implementation class package-private, without exposing internal libraries in public signatures.
3. Use the `java-library` plugin with `api`, `implementation`, `compileOnlyApi`, `runtimeOnly`, and `testImplementation` with their proper semantics.
4. Configure a Java 17 toolchain/`options.release` to produce a consistent API for consumers.
5. Implement JUnit Jupiter tests to verify the public contract, edge cases, and Unicode.
6. Generate JAR, sources JAR, Javadoc JAR, and Gradle `maven-publish` from `components["java"]`.
7. Test-publish **to a filesystem Maven repository**, without needing credentials or touching `~/.m2`/Maven Central.
8. Use the `:consumer` app to resolve the artifact via Maven coordinates `dev.example:greeting-library:1.0.0`, instead of a project dependency.
9. Analyze POM runtime scope and Gradle Module Metadata variants `apiElements`/`runtimeElements`.
10. Use an independent Java 17 audit tool to verify JAR classes, sources/Javadoc artifacts, POM, and Module Metadata; run with `javac`/`java` and exact stdout.
11. Distinguish local publishing, Maven Local, remote staging, and production release; understand version immutability and supply-chain security.
12. Diagnose errors where the build passes but the consumer fails, incorrect API exposure, 401/403, checksums, stale metadata, and Javadoc/test failures.

**Key distinction:** `api` in Gradle is a **dependency configuration**. A “Public Java API” is the set of types/methods/constructors that consumers are permitted to use. They are related but not identical: a library can expose a public API consisting only of JDK types and **not need to declare any external `api` dependency**.

## 2. Designing the Public Contract Before Writing Gradle

Suppose the library provides a greeting. The consumer only needs to know:

~~~java
GreetingService service = GreetingServices.standard();
GreetingMessage result = service.greet("  Lan   Anh ");
System.out.println(result.text());
~~~

Contract:

- `GreetingService` is a **public interface**, allowing consumers to depend on an abstraction.
- `GreetingMessage` is a **public Java 17 record**, an immutable data type with accessor `text()`.
- `GreetingServices` is a **public factory**, providing the default implementation without requiring consumers to instantiate an internal class.
- `DefaultGreetingService` is a **package-private** class, inaccessible directly to consumers.
- `greet(String name)` normalizes whitespace; for null/blank names it throws `IllegalArgumentException`.
- Output for `"  Lan   Anh "` is exactly `"Xin chào, Lan Anh!"`.
- Consumers do not need to know that the library handles whitespace with `org.apache.commons:commons-lang3`.

A clean API avoids using internal dependency types in method signatures. For example, do not expose:

~~~java
// ANTI-PATTERN for illustration only, not part of the lab's runnable code:
public org.apache.commons.lang3.mutable.MutableInt greetInternal(
    String name
);
~~~

If `MutableInt` appears in a public/protected signature, the library has exposed Commons Lang types into its ABI, and consumers may need this library on their compile classpath. In that case `api("org.apache.commons:commons-lang3:...")` might be the right choice; however, it is better to design independent public domain types if external types are not truly required in the contract.

### 2.1. What should a good API state clearly?

- **Name and purpose:** `GreetingService.greet`, not `doWork`.
- **Input/output:** accepts String, returns GreetingMessage.
- **Null/empty policy:** null or blank is rejected with IllegalArgumentException.
- **Data transformation:** trim/normalize multiple spaces into a single space.
- **Encoding/language:** uses Java Unicode String; Java source files are UTF-8.
- **Thread-safety/state:** stateless implementation so each invocation stores no mutable shared state.
- **Versioning:** changing a public record component or method signature can be a breaking change.
- **Extension point:** public interface allows users to write their own implementations.
- **What is not guaranteed:** internal classes, third-party implementation library, classpath ordering.

### 2.2. API-level vs implementation-level compatibility

If `DefaultGreetingService` is swapped to another implementation while preserving the output/exception contract and public ABI, many consumers need no changes. If `GreetingMessage.text()` is removed or `GreetingService.greet` is changed to accept `List<String>`, that is a public API/ABI change; do not just run internal unit tests and release with the same version.

## 3. Gradle `java-library`: Dependency Separation

Apply:

~~~kotlin
plugins {
    `java-library`
}
~~~

This plugin extends the Java plugin and provides:

| Gradle configuration | Used for | On consumer's compile classpath? |
| --- | --- | --- |
| `api` | Libraries containing public types exposed in the library ABI | Yes, in the corresponding variant |
| `implementation` | Libraries only needed to compile/run internally | **No** on consumer compile classpath; present at consumer runtime |
| `compileOnlyApi` | Public API compile dependency without providing runtime | Present on compile side, runtime not guaranteed |
| `compileOnly` | Libraries only needed when compiling the library | Not propagated to runtime |
| `runtimeOnly` | Libraries needed at runtime, not needed at compile time | Absent at compile, present at runtime |
| `annotationProcessor` | Annotation processor when compiling the library | Not public/runtime API |
| `testImplementation` | JUnit/test helpers | Only for library tests |
| `testRuntimeOnly` | Test engine/launcher | Only for test runtime |

**Declarable** configurations like `api`/`implementation` are normally not resolved directly as file sets. Gradle creates **consumable variants** such as `apiElements` and `runtimeElements`, along with resolvable `compileClasspath`/`runtimeClasspath` for specific tasks.

In the lab:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

`StringUtils` is used inside the implementation. Consumers **must not rely on Commons Lang3 as an implicitly inherited compile-time API**. Yet consumer runtime must still receive Lang3 because `DefaultGreetingService` code calls it.

### 3.1. Why does `implementation` not mean “do not publish the dependency”?

`implementation` **is not removed from the runtime dependency graph**. A Gradle publication from the Java component places internal dependencies into the **runtime variant** of Gradle Module Metadata and usually into Maven POM `runtime` scope, so the Java consumer runtime receives the needed library.

The opposite is dangerous: if you only write `compileOnly("org.apache.commons:commons-lang3:3.17.0")`, the library may compile, but consumer runtime fails with `NoClassDefFoundError` because Commons Lang is excluded from the runtime graph.

### 3.2. When is `api` actually used?

If a public API is:

~~~java
// Explanatory snippet only, do not add to the lab:
public org.someapi.HttpResponse process(
    org.someapi.HttpRequest request
);
~~~

the consumer must have `HttpRequest`/`HttpResponse` to compile. When a dependency provides these types, use `api(...)` or an appropriate compile-exposure solution. **Prefer `implementation` when the public ABI contains no external types**, keeping the compile classpath minimal, avoiding accidental dependencies, and reducing recompilation.

## 4. Lab Architecture: Producer, Staging Repository, and Consumer

Diagram:

~~~text
              gradle-library-publication/
                     settings.gradle.kts
                            |
                +-----------+-----------+
                |                       |
                v                       v
             :library               :consumer
        plugin java-library      plugin application
        public Java API          Consumer Java Main
        package-private impl     consumer JUnit smoke test
        MavenPublication         dependency: Maven GAV
                |                       ^
                v                       |
    :library:publish...                  |
                |                       |
                v                       |
    build/local-staging-repository/ -----+
      dev/example/greeting-library/1.0.0/
         greeting-library-1.0.0.jar
         greeting-library-1.0.0.pom
         greeting-library-1.0.0.module
         greeting-library-1.0.0-sources.jar
         greeting-library-1.0.0-javadoc.jar
~~~

**Intentional design:** The consumer uses external Maven coordinates, **not** `implementation(project(":library"))`. Therefore, you must **publish first, run/test consumer second**. Gradle cannot automatically infer a task dependency from an external Maven dependency and automatically invoke producer `publish` within the same multi-project build.

### 4.1. Directory structure

~~~text
gradle-library-publication/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── library/
│   ├── build.gradle.kts
│   ├── src/main/java/dev/example/greetings/
│   │   ├── GreetingService.java
│   │   ├── GreetingMessage.java
│   │   ├── GreetingServices.java
│   │   └── DefaultGreetingService.java
│   └── src/test/java/dev/example/greetings/
│       └── GreetingServicesTest.java
├── consumer/
│   ├── build.gradle.kts
│   ├── src/main/java/dev/example/consumer/
│   │   └── Main.java
│   └── src/test/java/dev/example/consumer/
│       └── ConsumerSmokeTest.java
└── tools/
    └── PublicationAudit.java
~~~

Needed: **JDK 17**, a compatible Gradle Wrapper, and network/mirror access for Commons Lang3 + JUnit. If the project lacks a Wrapper, generate it using a trusted Gradle distribution matching the team's chosen version; commit `gradlew`, `gradlew.bat`, Wrapper JAR, and properties. The code below covers all required configuration and Java files, aside from the separately initialized Wrapper.

### 4.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "gradle-library-publication"
include(":library", ":consumer")
~~~

No root `build.gradle.kts` is needed, as each module defines its own plugins/repositories/toolchain. The Gradle root directory is where the **staging repository** lives under `build/`. Do not confuse it with `~/.m2/repository`.

## 5. `library/build.gradle.kts` — Complete Producer Configuration

~~~kotlin
import org.gradle.api.publish.maven.MavenPublication
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    `java-library`
    `maven-publish`
}

group = "dev.example"
version = "1.0.0"

base {
    archivesName.set("greeting-library")
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }

    withSourcesJar()
    withJavadocJar()
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")

    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
    reports.junitXml.required.set(true)
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            groupId = "dev.example"
            artifactId = "greeting-library"
            version = project.version.toString()

            pom {
                name.set("Greeting Library")
                description.set(
                    "Java 17 greeting API with a hidden Commons Lang implementation"
                )
            }
        }
    }

    repositories {
        maven {
            name = "localStaging"
            url = uri(
                rootProject.layout.projectDirectory
                    .dir("build/local-staging-repository").asFile
            )
        }
    }
}
~~~

Explanation of each part:

1. `java-library` creates the Java component/variants, JavaCompile, and JAR/Javadoc/test tasks.
2. `maven-publish` creates the infrastructure to publish `MavenPublication`.
3. `group`/`version` define identity; `base.archivesName` sets the JAR base name to match the artifact.
4. `withSourcesJar()` and `withJavadocJar()` register source/Javadoc variants to publish with the component.
5. Java 17 toolchain and `options.release.set(17)` maintain API/JDK compatibility.
6. `implementation(commons-lang3)` does not expose Lang3 to consumer compile.
7. JUnit Jupiter is in **test** scope, not published as a runtime dependency of the library.
8. `from(components["java"])` preserves Java library metadata: do not publish a “bare JAR” and lose dependency declarations.
9. Explicit publication identity `dev.example:greeting-library:1.0.0`, easy to audit.
10. The **file-based** Maven repository sits at project root `build/local-staging-repository`; it needs no username/password and sends zero bytes to Maven Central.

**Do not copy demo versions directly for production release:** Commons Lang3 3.17.0 and JUnit 5.11.4 are pinned to keep the example stable; production must follow catalog/locking/security policies. `mavenCentral()` is an example source; enterprises may use an approved mirror/proxy repository.

### 5.1. Why not configure `mavenLocal()` in the producer?

`publishToMavenLocal` is a different task provided by the Maven Publish plugin, usually writing to the user's Maven local repository. This lesson **intentionally uses a staging repository inside the project** to:

- Easily inspect exact artifacts/POM/module metadata.
- Avoid polluting the developer's `~/.m2/repository`.
- Prevent the consumer from accidentally picking up an older artifact with the same coordinates from another machine/build.
- Allow deleting the staging directory when needed without affecting Maven Local or a remote registry.
- Clearly show the repository URL and publish task.

## 6. Public API: Java 17 Types

### 6.1. `GreetingService.java` — public interface

File `library/src/main/java/dev/example/greetings/GreetingService.java`:

~~~java
package dev.example.greetings;

/**
 * Contract for producing a greeting from a human-readable name.
 */
public interface GreetingService {

    /**
     * Returns a greeting message for the given name.
     *
     * @param name a non-null, non-blank human-readable name
     * @return a structured greeting result
     * @throws IllegalArgumentException if name is null or blank
     */
    GreetingMessage greet(String name);
}
~~~

No `StringUtils` dependency in the signature. If the consumer only uses the interface and record, the compile-time contract is not tied to Commons Lang.

### 6.2. `GreetingMessage.java` — public immutable record

File `library/src/main/java/dev/example/greetings/GreetingMessage.java`:

~~~java
package dev.example.greetings;

import java.util.Objects;

/**
 * Immutable value object representing a fully formatted greeting.
 *
 * @param text non-null human-readable greeting text
 */
public record GreetingMessage(String text) {

    public GreetingMessage {
        Objects.requireNonNull(text, "text");
    }
}
~~~

A Java 17 `record` generates the `text()` accessor, `equals`, `hashCode`, and `toString` per record semantics. The compact constructor checks for null. Public record components become part of the ABI; changing component names/types can cause breaking changes for consumers.

### 6.3. `GreetingServices.java` — public factory

File `library/src/main/java/dev/example/greetings/GreetingServices.java`:

~~~java
package dev.example.greetings;

/**
 * Entry point for obtaining supported GreetingService implementations.
 */
public final class GreetingServices {

    private GreetingServices() {
    }

    /**
     * Creates a stateless default greeting service.
     *
     * @return a default GreetingService implementation
     */
    public static GreetingService standard() {
        return new DefaultGreetingService();
    }
}
~~~

The factory returns the interface, not the concrete implementation type. Consumers can write `GreetingServices.standard()` without knowing the internal name.

## 7. Private Implementation: `DefaultGreetingService.java`

File `library/src/main/java/dev/example/greetings/DefaultGreetingService.java`:

~~~java
package dev.example.greetings;

import org.apache.commons.lang3.StringUtils;

final class DefaultGreetingService implements GreetingService {

    @Override
    public GreetingMessage greet(String name) {
        if (StringUtils.isBlank(name)) {
            throw new IllegalArgumentException(
                    "name must not be blank"
            );
        }

        String normalized = StringUtils.normalizeSpace(name);
        return new GreetingMessage("Xin chào, " + normalized + "!");
    }
}
~~~

This class **has no `public` modifier**, so consumers in other packages cannot import or instantiate it via normal Java source. It sits in the same package as the factory so `GreetingServices` can invoke the package-private default constructor.

`StringUtils.isBlank` handles null/blank; `normalizeSpace` normalizes ASCII whitespace in the lab example. With `"  Lan    Anh  "`, the normalized value is `"Lan Anh"`. The public API surface still does not need to know which library handles whitespace.

### 7.1. Should a separate internal package be used?

You could put the implementation in `dev.example.greetings.internal`, but if the class is package-private, the factory in `dev.example.greetings` cannot directly instantiate it from another package. When designing package boundaries, weigh access modifiers, module boundaries, and DI mechanisms. In the lab, the implementation is kept package-private **right inside the API package** to demonstrate the class-hiding technique; this is not a mandate to put all implementations in the API package for every large library.

### 7.2. Internal-only dependency still means the binary needs it at runtime

The bytecode of `DefaultGreetingService` calls `StringUtils`. If the library JAR is shipped without the Commons Lang runtime dependency (or the application fails to resolve the Maven metadata properly), calling `greet` throws `NoClassDefFoundError: org/apache/commons/lang3/StringUtils`. This is why Gradle `implementation` must appear in the published runtime metadata.

## 8. Testing the Library Through Its Public API

File `library/src/test/java/dev/example/greetings/GreetingServicesTest.java`:

~~~java
package dev.example.greetings;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServicesTest {

    @Test
    void normalizesExtraSpaces() {
        GreetingMessage message = GreetingServices.standard()
                .greet("  Lan    Anh  ");

        assertEquals("Xin chào, Lan Anh!", message.text());
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> GreetingServices.standard().greet("   ")
        );
    }

    @Test
    void rejectsNullName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> GreetingServices.standard().greet(null)
        );
    }
}
~~~

**Three JUnit Jupiter test cases** are expected to PASS. The tests only invoke the `GreetingServices`/`GreetingService` public contract, without instantiating the implementation class directly. This makes the tests mirror how consumers use the library.

### 8.1. Running producer unit tests

Linux/macOS:

~~~bash
./gradlew :library:clean :library:test --console=plain
./gradlew :library:javadoc :library:jar --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :library:clean :library:test --console=plain
.\gradlew.bat :library:javadoc :library:jar --console=plain
~~~

Test XML report per Java plugin conventions:

~~~text
library/build/test-results/test/TEST-dev.example.greetings.GreetingServicesTest.xml
library/build/reports/tests/test/index.html
~~~

The build may print `BUILD SUCCESSFUL`, but CI should check the number of tests executed and failures/errors/skips, not just the exit code. A `Test` task can fail to discover tests if the source set or engine classpath is misconfigured; especially check custom Test tasks when upgrading major Gradle versions.

### 8.2. Testing behavior vs testing implementation detail

A test that only verifies `new DefaultGreetingService()` via package access does not prove the factory always returns a compatible service. Using the public entry point reduces coupling to the implementation. You can also add:
- Unicode/diacritics such as `"Đặng"` not losing accents.
- Control whitespace and multi-word input.
- Null/blank failure behavior.
- Thread-safety if the implementation holds state.
- Contract tests in the consumer module (included in this lesson).

## 9. The `:consumer` Module: Using Published Maven Coordinates

Do not declare `implementation(project(":library"))` in the consumer. File `consumer/build.gradle.kts`:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    application
}

repositories {
    maven {
        url = uri(
            rootProject.layout.projectDirectory
                .dir("build/local-staging-repository").asFile
        )
    }
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

dependencies {
    implementation("dev.example:greeting-library:1.0.0")

    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass.set("dev.example.consumer.Main")
}
~~~

Here, the consumer knows the **Maven coordinates and repository**, not the producer project path `:library`. This turns the lab into a genuine **publish-consume smoke test**.

### 9.1. `consumer/src/main/java/dev/example/consumer/Main.java`

~~~java
package dev.example.consumer;

import dev.example.greetings.GreetingMessage;
import dev.example.greetings.GreetingServices;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        GreetingMessage result = GreetingServices.standard()
                .greet("  Lan    Anh  ");

        System.out.println(result.text());
    }
}
~~~

Exact output printed by Java Main:

~~~text
Xin chào, Lan Anh!
~~~

Gradle may add task headers/timing; only the line above is stdout from the Java program.

### 9.2. `consumer/src/test/java/dev/example/consumer/ConsumerSmokeTest.java`

~~~java
package dev.example.consumer;

import dev.example.greetings.GreetingServices;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ConsumerSmokeTest {

    @Test
    void consumesPublishedPublicApi() {
        assertEquals(
                "Xin chào, Gradle!",
                GreetingServices.standard().greet("Gradle").text()
        );
    }
}
~~~

**One JUnit consumer test** proves the published dependency provides the public Java types and the runtime implementation works. The full lab has **3 producer tests + 1 consumer test**, not counting Javadoc/publishing tasks.

## 10. Running in Proper Order: Producer First, Consumer Second

### 10.1. Step 1 — build and test the library

Linux/macOS:

~~~bash
./gradlew --version
./gradlew projects --console=plain
./gradlew :library:clean :library:check --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects --console=plain
.\gradlew.bat :library:clean :library:check --console=plain
~~~

Verify that `projects` lists `:library` and `:consumer`, and `:library:test` has three passing tests. Use a trusted Gradle Wrapper and compatible JDK 17.

### 10.2. Step 2 — test-publish to the filesystem Maven repository

Linux/macOS:

~~~bash
./gradlew \
  :library:publishMavenJavaPublicationToLocalStagingRepository \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :library:publishMavenJavaPublicationToLocalStagingRepository --console=plain
~~~

The task name is generated from **publication name `mavenJava`** and **repository name `localStaging`**. If you rename them in the build script, the task name changes accordingly. You can verify via:

~~~bash
./gradlew :library:tasks --all --console=plain
~~~

**Do not run the consumer before the artifact exists**: the consumer uses an external Maven dependency and has no implicit task dependency on producer `publish`.

### 10.3. Step 3 — run the consumer via the published artifact

Linux/macOS:

~~~bash
./gradlew :consumer:run --console=plain
./gradlew :consumer:test --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :consumer:run --console=plain
.\gradlew.bat :consumer:test --console=plain
~~~

**Stdout of consumer Java Main:**

~~~text
Xin chào, Lan Anh!
~~~

`:consumer:test` has one JUnit test expected to pass. The first time these commands run, Gradle may download JUnit/Commons Lang from Maven Central or a mirror; this is normal.

### 10.4. Why run in two invocations?

Gradle resolution for `:consumer` requires the repository files to already exist. Do not invoke `:library:publish... :consumer:run` on **one command line** or run the two tasks in parallel expecting Gradle to automatically create a dependency edge from external Maven coordinates to the producer task. Two sequential invocations are easy to understand and mirror how real downstream consumers work.

## 11. Publication Output: Files You Should See

Under coordinates `dev.example:greeting-library:1.0.0`, Maven repository layout:

~~~text
build/local-staging-repository/
└── dev/example/greeting-library/1.0.0/
    ├── greeting-library-1.0.0.jar
    ├── greeting-library-1.0.0.pom
    ├── greeting-library-1.0.0.module
    ├── greeting-library-1.0.0-sources.jar
    └── greeting-library-1.0.0-javadoc.jar
~~~

Gradle may also generate checksum files/metadata beyond this minimal list. `.module` is **Gradle Module Metadata**, and `.pom` is the Maven POM. They do not completely replace each other.

### 11.1. What does the POM file provide?

- `groupId`, `artifactId`, `version`.
- Name/description defined via `pom { }`.
- Dependency `commons-lang3` published with **runtime** scope from `implementation`.
- The POM does not necessarily represent all Gradle rich version constraints/capabilities/variants.
- `testImplementation` JUnit is not published as a runtime dependency of the library.

### 11.2. What does Gradle Module Metadata provide?

Gradle `.module` metadata can represent:
- Java `apiElements` vs `runtimeElements`.
- Artifact attributes and compatibility (Java ecosystem usage, Java target).
- Sources/Javadoc variants.
- Dependency constraints/capabilities/rich metadata that POMs cannot fully express.

When a Gradle consumer accesses a repository with valid Gradle Module Metadata, it can use richer variant-aware resolution. Maven consumers typically use the POM, so a library published for both ecosystems must inspect **both the POM and `.module`**.

### 11.3. Why publish from `components["java"]`?

~~~kotlin
create<MavenPublication>("mavenJava") {
    from(components["java"])
}
~~~

is the proper way to publish a Java software component including artifacts + dependencies/variants metadata. If you only attach a JAR via `artifact(tasks.jar)` without publishing component metadata, consumers may **fail to receive required runtime dependencies**. Always use `from(components["java"])` unless you have a clear reason to craft a custom publication.

## 12. Inspecting `apiElements` and `runtimeElements` in the Consumer

After publishing, run:

~~~bash
./gradlew :consumer:dependencies \
  --configuration compileClasspath \
  --console=plain

./gradlew :consumer:dependencies \
  --configuration runtimeClasspath \
  --console=plain

./gradlew :consumer:dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
~~~

On Windows replace `./gradlew` with `.\gradlew.bat`. Goals:

- The consumer's `compileClasspath` includes `dev.example:greeting-library:1.0.0` but **does not directly inherit Commons Lang through the API variant**.
- `runtimeClasspath` includes the library and `org.apache.commons:commons-lang3:3.17.0` because the implementation needs Lang3.
- `dependencyInsight` shows the Commons Lang version and runtime resolution path.
- The library's test dependency JUnit is not pulled into consumer production runtime because it is test-only.

Detailed report output may vary by Gradle version; **do not hard-code the entire Gradle CLI output** as expected output because dependency graph symbols/sorting may differ.

### 12.1. An intentional compile-failure experiment

In a **test copy** of the consumer, if a user only declares the library GAV yet adds:

~~~java
// This is an intentionally WRONG example, do not add to the working Main code:
import org.apache.commons.lang3.StringUtils;
~~~

consumer Java compilation should not see Commons Lang just because the library uses it in `implementation`. If the consumer genuinely needs to use `StringUtils` directly, it must declare **a dependency of the consumer itself**, or the library must intentionally change its public contract. **Do not** switch the library's `implementation` to `api` just to turn consumer code that misuses internals green.

### 12.2. A runtime dependency is not a shaded JAR

`library/build/libs/greeting-library-1.0.0.jar` contains classes/resources created by the library, **without embedding Commons Lang bytecode**. The consumer's Gradle runtime classpath includes both the library JAR and the Commons Lang JAR based on metadata. A fat JAR or shading is a different strategy requiring dedicated tasks/plugins.

## 13. Java 17 Audit Tool: Verifying the Publication Independently

To audit the published artifact without depending on Gradle implementation details, create `tools/PublicationAudit.java`. The program uses **only the JDK 17 standard library**, checking:

1. The public API class files exist in the published JAR.
2. The Maven POM has the `commons-lang3` dependency in `runtime` scope.
3. Gradle Module Metadata contains both `apiElements` and `runtimeElements` variants.
4. The Sources JAR and Javadoc JAR are published.
5. If any condition is missing, throw an exception so the process exits nonzero.

### 13.1. `tools/PublicationAudit.java`

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Set;
import java.util.jar.JarFile;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

public final class PublicationAudit {

    private PublicationAudit() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: PublicationAudit <staging-repository-path>"
            );
        }

        Path folder = Path.of(args[0])
                .resolve("dev/example/greeting-library/1.0.0");

        Path jar = folder.resolve("greeting-library-1.0.0.jar");
        Path pom = folder.resolve("greeting-library-1.0.0.pom");
        Path module = folder.resolve("greeting-library-1.0.0.module");
        Path sources = folder.resolve(
                "greeting-library-1.0.0-sources.jar"
        );
        Path javadoc = folder.resolve(
                "greeting-library-1.0.0-javadoc.jar"
        );

        try (JarFile publishedJar = new JarFile(jar.toFile())) {
            Set<String> publicClasses = Set.of(
                    "dev/example/greetings/GreetingService.class",
                    "dev/example/greetings/GreetingMessage.class",
                    "dev/example/greetings/GreetingServices.class"
            );

            for (String entry : publicClasses) {
                require(
                        publishedJar.getJarEntry(entry) != null,
                        "Missing Java public API class: " + entry
                );
            }
        }
        System.out.println("PUBLIC_API_JAR_OK");

        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true
        );
        factory.setExpandEntityReferences(false);
        factory.setXIncludeAware(false);

        NodeList dependencies = factory.newDocumentBuilder()
                .parse(pom.toFile())
                .getElementsByTagName("dependency");

        boolean runtimeLang3 = false;

        for (int index = 0; index < dependencies.getLength(); index++) {
            Element dep = (Element) dependencies.item(index);

            String group = childText(dep, "groupId");
            String artifact = childText(dep, "artifactId");
            String scope = childText(dep, "scope");

            if ("org.apache.commons".equals(group)
                    && "commons-lang3".equals(artifact)
                    && "runtime".equals(scope)) {
                runtimeLang3 = true;
            }
        }

        require(
                runtimeLang3,
                "POM is missing commons-lang3 in runtime scope"
        );
        System.out.println("POM_RUNTIME_SCOPE_OK");

        String metadata = Files.readString(
                module, StandardCharsets.UTF_8
        );

        require(
                metadata.contains("apiElements")
                        && metadata.contains("runtimeElements"),
                "Gradle Module Metadata variants are missing"
        );
        System.out.println("MODULE_METADATA_OK");

        require(
                Files.isRegularFile(sources)
                        && Files.isRegularFile(javadoc),
                "Sources/Javadoc JAR is missing"
        );
        System.out.println("SOURCES_JAVADOC_OK");
    }

    private static String childText(
            Element parent, String tag
    ) {
        NodeList children = parent.getElementsByTagName(tag);
        if (children.getLength() == 0) {
            return "";
        }
        return children.item(0).getTextContent().trim();
    }

    private static void require(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
~~~

The XML parser features restrict DOCTYPE/external entity attacks, avoiding unchecked parsing of untrusted POMs. The program does not publish or delete files; it only reads the directory provided by the user.

### 13.2. Running the Java 17 audit with `javac`/`java`

Linux/macOS, at root:

~~~bash
mkdir -p audit-classes
javac -encoding UTF-8 --release 17 \
  -d audit-classes tools/PublicationAudit.java
java -cp audit-classes PublicationAudit \
  build/local-staging-repository
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force audit-classes | Out-Null
javac -encoding UTF-8 --release 17 -d audit-classes tools\PublicationAudit.java
java -cp audit-classes PublicationAudit build\local-staging-repository
~~~

**Exact stdout when all checks pass:**

~~~text
PUBLIC_API_JAR_OK
POM_RUNTIME_SCOPE_OK
MODULE_METADATA_OK
SOURCES_JAVADOC_OK
~~~

Prerequisites: the published repository exists and a Java 17 JDK is installed. If the POM runtime scope is wrong, `.module` was not published, or sources/Javadoc are missing, the program throws `IllegalStateException` or an I/O error and **does not** print all four lines. This is a good check to integrate into a CI artifact-validation gate.

### 13.3. What the audit does not check

The audit does not replace:
- JUnit producer/consumer behavior tests.
- Full API binary compatibility / semantic versioning gates.
- Dependency checksum/signature/provenance verification.
- SHA-256 reproducibility across two clean builds.
- Detailed Gradle variant attribute schemas.
- Consumer Maven/Gradle compatibility across multiple versions/JDKs.
- Quality/security audits of code inside the published JAR.
- Javadoc HTML content correctness and public API documentation review.

It is **a real contract smoke test** that is easy to extend in an organization.

## 14. Inspecting JAR, Javadoc, Manifest, and ABI with JDK Tools

After publishing:

~~~bash
jar tf library/build/libs/greeting-library-1.0.0.jar
jar tf library/build/libs/greeting-library-1.0.0-sources.jar
jar tf library/build/libs/greeting-library-1.0.0-javadoc.jar
~~~

Note that archive paths here are based on `base.archivesName = greeting-library` and `version = 1.0.0`. In other projects, filenames depend on conventions.

Expected public API entries in the main JAR:

~~~text
dev/example/greetings/GreetingService.class
dev/example/greetings/GreetingMessage.class
dev/example/greetings/GreetingServices.class
~~~

`DefaultGreetingService.class` may also be present in the JAR for runtime execution, **but it is not a public Java type** that consumers are encouraged to instantiate. `jar tf` does not prove access modifiers; use `javap`:

~~~bash
javap -public -classpath \
  library/build/libs/greeting-library-1.0.0.jar \
  dev.example.greetings.GreetingService
~~~

Purpose: view public methods/signatures in the binary API. To inspect class modifiers, you can use `javap -p` on a specific class. `javap` output has JDK-dependent headers/formatting, so no fabricated transcript is shown.

### 14.1. Sources and Javadoc JARs

The Sources JAR lets IDEs display and navigate source code instead of decompiled bytecode. The Javadoc JAR provides public API documentation. They are not required for the Java runtime, but are part of a professional library consumption experience.

`withSourcesJar()` and `withJavadocJar()` on the Java component automatically register variants that travel with the publication; do not manually create duplicate JARs with the same classifiers if they are already enabled.

### 14.2. Does the manifest need `Main-Class`?

**No.** A Java library does not need a `Main-Class` entry point. A library JAR is used via dependency/classpath. The consumer Application plugin knows `mainClass = dev.example.consumer.Main` and runs from the runtime classpath. Do not assume a library that “cannot be run with `java -jar`” was published incorrectly.

### 14.3. API/ABI compatibility

When upgrading from `1.0.0` to `1.1.0`, preserve public signatures for backward compatibility per your versioning policy. Changing Java `record GreetingMessage(String text)` to `record GreetingMessage(String value)` changes the `text()` accessor to `value()`, breaking source compatibility. Changing the return type of `GreetingService.greet(String)` or removing `GreetingServices.standard()` can break binary compatibility. API comparison / consumer tests are needed, not just package-level unit tests.

## 15. Distinguishing Source-Level API from Gradle API Variants

The Java public API consists of public types/binary method signatures. Gradle `apiElements` is a **consumable variant** containing the library artifact and dependency/API usage information. Any `public` type in the JAR **does not automatically make the libraries it imports an `api` dependency**: you must declare dependencies accurately.

Examples:

- `public GreetingMessage greet(String)`: only JDK + same-library classes. Commons Lang is used in the body: `implementation` is correct.
- `public org.vendor.Result greet(...)`: public signature requires Vendor Result: consider `api` per the Java Library plugin.
- An annotation type on the public ABI may need `api` or `compileOnlyApi` depending on the runtime presence contract.
- An annotation processor dependency is a build-time tool, usually `annotationProcessor`, not placed in `api`.
- Reflection/`ServiceLoader` runtime dependencies do not necessarily appear in compile signatures, typically `runtimeOnly`/`implementation`.

**Do not manually create `apiElements`/`runtimeElements` configurations** in an ordinary `java-library` build. The plugin already defines variants; advanced customization requires understanding Gradle variant attributes and capabilities.

## 16. POM and Gradle Module Metadata: Understanding Both

| Information | Maven POM | Gradle Module Metadata |
| --- | --- | --- |
| Coordinates | Yes | Yes |
| Maven dependency scopes | Yes (`compile`/`runtime`/`test`/...) | Represented as variants/dependencies |
| `apiElements`/`runtimeElements` attributes | Incomplete | Yes |
| Rich dependency constraints/capabilities | Limited | Richly expressive |
| Sources/Javadoc classifiers | Artifacts at same coordinates | Corresponding variants |
| Consumers | Maven and Gradle fallback | Gradle variant-aware metadata |
| Binary verification | Needs checksum/signing outside metadata | Also needs artifact byte verification |

When Gradle publishes to Maven, it can add a marker in the POM so Gradle consumers recognize `.module`. **Do not delete Gradle metadata to fix a build** without understanding why: deleting it can downgrade variant-aware Gradle consumers to POM-only semantics.

### 16.1. Gradle uses runtime scope for `implementation`

A `java-library` producer publishes `implementation("org.apache.commons:commons-lang3:3.17.0")` as a runtime requirement. Maven consumers using the POM will also see the runtime dependency. This is the benefit of `from(components["java"])` compared to manually publishing a JAR without component metadata.

### 16.2. Checking for dependency leakage

If Commons Lang appears on the consumer `compileClasspath` despite being `implementation`, investigate:
- Did the consumer declare Commons Lang directly?
- Does another dependency have an `api`/Maven compile dependency on Commons Lang?
- Was the consumer switched to the runtime variant or was the classpath manually edited by the IDE?
- Does the repository contain metadata from an older publish at the same coordinates?
- Does Gradle resolution have substitution/component metadata rules?

Do not conclude that Gradle `implementation` “is broken” before inspecting the entire dependency graph.

## 17. Testing a Real Consumer: Why Not Just Use a Project Dependency?

Producer tests can access library classes from local source output; however, a **published consumer** additionally exercises:
- Maven coordinates and repository URL.
- POM vs Gradle metadata.
- Actual public API class files inside the JAR.
- Properly declared transitive runtime dependencies.
- Java target compatibility and missing classes/resources.
- Artifact filenames/classifiers and checksum/integrity.

If the consumer uses `implementation(project(":library"))`, Gradle has project dependency metadata within the same build and **cannot test the actual POM/GAV**. Therefore both strategies have value:

- **Multi-project development:** use project dependencies so IDE/Gradle builds link naturally.
- **Publication smoke test:** use **binary Maven coordinates via a staging repo** to verify the actual published product.

In this lab, `:consumer` is a smoke test of the **published binary**, so a project dependency is not used.

### 17.1. Can the two stages be automated in CI?

Yes. A sensible CI pipeline:

~~~text
Stage 1:
  ./gradlew :library:clean :library:check
  ./gradlew :library:publishMavenJavaPublicationToLocalStagingRepository

Stage 2:
  ./gradlew :consumer:clean :consumer:test :consumer:run
  javac --release 17 ... tools/PublicationAudit.java
  java -cp audit-classes PublicationAudit build/local-staging-repository
~~~

If the two stages run on two ephemeral machines, **you must pass the staging repository artifacts** to Stage 2 or publish to a staging registry with proper permissions; local `build/` on runner A does not automatically exist on runner B. Mind artifact security, access scopes, and cleanup. Do not expose signing/publishing secrets to jobs running untrusted PR code.

## 18. API Documentation and Java 17 Design Choices

A public Java library needs a README/API docs explaining:
- Supported Java versions and module/GAV.
- Public entry points and how to obtain instances.
- Input/output and null/blank policy.
- Thread-safety and exceptions.
- Source/encoding and Unicode behavior.
- Compatibility guarantees and semantic versioning.
- Deprecation/migration policy.
- Supported platforms/JDKs/toolchains.
- Known limitations.

### 18.1. Why use a `record`?

The `GreetingMessage` record creates an immutable value object, though record components are stable API that require versioning consideration. If a library must support Java 8/11, a Java 17 record is unsuitable; you must use a regular class/value type and configure the toolchain/release accordingly. This lesson intentionally targets Java 17 and does not claim Java 8 compatibility.

### 18.2. Why use a factory returning an interface?

`GreetingServices.standard()` returning `GreetingService` lets you change the implementation class without changing consumer source code. It also facilitates dependency injection/extension in the future. However, public static factory methods are still public API: changing method names or return semantics can be a breaking change.

### 18.3. Principles to avoid accidental API surface

- Public types must have a clear reason to be used by consumers.
- Only use `public` when it is truly part of the contract.
- Do not expose Gradle/Commons Lang/JUnit classes in the API domain model unnecessarily.
- Do not publish source/generated internals as a supported API.
- Only expose exception subclasses when consumers need to catch and handle them.
- Javadoc must not contradict the runtime implementation.
- Test through public entry points, avoiding tight coupling to internals.

## 19. Versioning and Safe Test Publishing

In the lab:
- `groupId = dev.example`
- `artifactId = greeting-library`
- `version = 1.0.0`
- `repository = build/local-staging-repository`

These are **demo coordinates**, not an existing artifact on Maven Central. If you reuse version `1.0.0` after modifying the binary and republishing the same GAV to a shared remote repo, consumers may hit stale caches and integrity conflicts. For real releases, prefer **immutable versions** and controlled staging/version promotion.

### 19.1. Maven Local vs private staging vs production

| Publish destination | Scope | When to use? |
| --- | --- | --- |
| Project-local file Maven repo | Inside the lab build, no credentials | Learning and contract testing |
| `publishToMavenLocal` | User Maven local repository | Intentional local debugging; avoid polluting the environment |
| Private staging registry | Team/CI, credentialed | Candidate review and consumer integration |
| Production Maven registry/Central | Public/internal release | Trusted release automation with signing/policies only |

`publish` can run multiple publications/repositories; for the demo, run only the explicitly named task `publishMavenJavaPublicationToLocalStagingRepository`. Do not invoke `publish` and accidentally upload to configured remote repositories in a real project.

### 19.2. Credentials and secrets

When adding a remote repository, never commit username/password/token into source. Use the Gradle credentials API/properties/environment or CI secret store per policy. Example **illustrative snippet, not standalone runnable**:

~~~kotlin
// A remote Maven repository configured by an admin:
credentials {
    username = providers.gradleProperty("repoUser").orNull
    password = providers.gradleProperty("repoPassword").orNull
}
~~~

Never copy real secrets into READMEs or debug logs. If the source is an untrusted PR, never run a Gradle publish task with production tokens; Gradle build scripts/plugins can execute arbitrary code.

## 20. Java API Surface: Inspecting Code and Binaries

Distinguish:
- `public`: public methods/classes in source.
- `package-private`: no `public` modifier, accessible only within the same package at the Java language level.
- `protected`: can be part of an inheritance API.
- `private`: implementation detail.
- Java Module System `exports` if `module-info.java` exists: adds another layer of public package exposure.
- Published Gradle dependency variants: classpath/dependency metadata, not directly controlling Java access modifiers.

A class can reside in the JAR without being stable API. There is no Java module descriptor in the lab; if a project actually uses JPMS, design `module-info.java`/exports/requires alongside API dependencies. Do not add `module-info` solely to hide internal packages without a JPMS migration plan.

### 20.1. Compatibility when changing a method return type

If a consumer compiles against:

~~~java
GreetingMessage value = GreetingServices.standard().greet("Lan");
~~~

and a new release changes `greet` to return `String` directly, the consumer source/binary contract breaks. Do not merely bump a patch version assuming no impact. For API evolution, add a new method / deprecate the old one and maintain binary signatures for the committed compatibility window.

### 20.2. Nullability and checked exceptions

JDK 17 does not have a single standard set of nullability annotations across every ecosystem. The lab documents the contract in Javadoc and uses `IllegalArgumentException`. If a library adopts an annotation library on public types/methods, evaluate whether the annotation artifact needs `compileOnlyApi`/`api` based on consumer compilation and runtime retention policy. Do not arbitrarily expose an annotation processor in the published API runtime.

## 21. Troubleshooting Test Publishing

| Symptom | Likely cause | How to diagnose |
| --- | --- | --- |
| `Task ... not found` | Wrong publication/repo name | `:library:tasks --all` |
| `MavenPublication` unresolved | Missing `maven-publish` plugin/import | Check library script |
| `components["java"]` not found | Missing `java-library`/Java component | Apply the Java library plugin first |
| `:library:publish` passes but consumer gets 404 | Published to wrong repo/coordinates/path | Check Maven file path and consumer repo |
| Consumer fails `Could not find dev.example...` | Not published yet, wrong URL, or stale metadata | Publish first, compare coordinates |
| Consumer JAR import is red in IDE but CLI passes | IDE has not reimported Gradle model | Gradle sync/refresh |
| Consumer compile sees Commons Lang unexpectedly | Another direct/transitive API dependency | `compileClasspath` + `dependencyInsight` |
| Consumer runtime `NoClassDefFoundError: StringUtils` | Missing/wrong POM/module runtime deps | Audit POM runtime scope, Gradle metadata |
| `GreetingServices` missing from JAR | Wrong source set/package/path | `jar tf`, compile task |
| Javadoc task fails | Java doclint, invalid links, wrong JDK | Read task diagnostics, fix docs |
| Sources/Javadoc JAR missing | `withSourcesJar`/`withJavadocJar` not enabled | Check Java component variants |
| Audit POM scope fails | Published bare JAR or wrong `compileOnly` | `from(components["java"])`, `implementation` |
| `.module` missing | Metadata disabled or non-standard publication | Check Gradle publish config |
| JUnit tests do not run | Wrong engine/runtime/`useJUnitPlatform` | XML test count, dependency reports |
| Wrong JUnit Jupiter version | BOM/version constraints conflict | `dependencyInsight` testRuntimeClasspath |
| Java bytecode incompatible | Consumer JDK lower than target 17 | Choose supported Java target/toolchain |
| `java -jar greeting-library...` fails | Library has no Main-Class or runtime classpath | This is not a runnable executable JAR |
| GAV collides with old release in remote | Immutable version conflict/cache | Bump version, do not overwrite |
| 401 Unauthorized / 403 Forbidden | Wrong publish repo token/permissions | Credentials in secret store, permissions |
| TLS/PKIX when downloading dependencies | Proxy/certificates/repository trust | Fix CA/mirror, do not disable verification |
| Published sources missing files | Incorrect source set/JAR classifier | `jar tf` sources JAR |
| Artifact hash differs from previous build | JDK/toolchain/archive bytes changed | Compare compiler, entries, timestamps, manifests |

### 21.1. Quick investigation commands

~~~bash
./gradlew :library:tasks --all --console=plain
./gradlew :library:outgoingVariants --console=plain
./gradlew :library:dependencies --configuration runtimeClasspath --console=plain
./gradlew :consumer:dependencies --configuration compileClasspath --console=plain
./gradlew :consumer:dependencies --configuration runtimeClasspath --console=plain
./gradlew :consumer:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath --console=plain
./gradlew :library:publishMavenJavaPublicationToLocalStagingRepository --info --console=plain
~~~

`outgoingVariants` reports the outgoing variants Gradle will expose; output names/structure may vary by version. Use `--info` for diagnostics, but avoid sharing logs containing private credentials/URLs.

## 22. Maven Central and Remote Publishing: Do Not Confuse with Staging Tests

The goal of this lesson is **local test publishing**. To release to real Maven Central, beyond `maven-publish`, you need namespace/registry ownership, valid POM metadata, license/SCM/developer metadata per current rules, cryptographic signing/provenance, staged validation, and publishing authority. Requirements can change across Sonatype/Central Portal and organizations, so never claim a single `./gradlew publish` command handles a full release automatically.

**Do not assign a fake license name to unlicensed source.** The demo POM intentionally includes only name/description. When selecting a license for a real product, verify code ownership and legal policy before adding license metadata or publishing publicly.

### 22.1. Gradle Module Metadata and Maven consumers

If you have both Maven consumers (unaware of `.module`) and Gradle consumers (using richer metadata), test both to avoid optimizing for only one side. The Java Library plugin maps `api` to Maven compile scope and `implementation` to Maven runtime scope, though Gradle variants/capabilities can be richer than POMs. Do not assume Maven `optional` or `provided` maps trivially to every Gradle configuration.

## 23. CI Quality Gates for a Library

A candidate-publishing workflow can define gates:

~~~text
Untrusted pull request:
    Checkout -> Wrapper/JDK validation
      -> compileJava -> unit tests -> Javadoc
      -> publish to isolated scratch filesystem (no secrets)
      -> consumer smoke tests -> PublicationAudit
      -> report only; NEVER production publish

Trusted protected release:
    Source/commit approval
      -> dependency locks/verification
      -> unit + consumer tests
      -> API/ABI compatibility review
      -> artifact/Javadoc/sources/POM/metadata audit
      -> signing/SBOM/provenance
      -> staged remote publication
      -> release promotion
~~~

- Do not grant production publish tokens to PRs from forks.
- Do not use cached untrusted artifacts to sign a release.
- Use Gradle Wrapper version pinning/JDK toolchains and dependency verification where appropriate.
- Retain test XML and audit stdout as CI artifacts.
- Avoid blindly accepting checksum changes.
- Do not overwrite already-released versions; use new release coordinates/versions after review.

### 23.1. When running on ephemeral CI runners

The filesystem repository path `build/local-staging-repository` only exists in that job's workspace. If the publish job and consume job run on two different VMs, upload the repository directory as a **trusted ephemeral artifact** or publish to a staging registry, then fetch it in the next job. Do not assume two jobs share a filesystem unless CI is configured for it.

### 23.2. Automating task order

You can create a separate verification aggregate task once the project workflow is stable, but if the consumer depends on an external published artifact, you must model a **publisher task dependency** or use separate phases. Do not create cyclic Gradle task dependencies or rely on “CLI task order” between two tasks in one invocation to mask a missing artifact.

## 24. Reproducibility, Checksums, and Dependency Trust

Notes:
- `group:name:version` is a logical coordinate, not cryptographic proof.
- A file-based Maven repo can be modified if an actor has write permission; production registries should enforce an immutable release policy.
- Gradle dependency verification metadata can verify SHAs/signatures of external artifacts when configured.
- Dependency locking pins resolved versions, but does not replace artifact integrity verification.
- Publication JAR SHAs can change due to timestamps/ordering/toolchain/compiler/build-info, which does not mean the API changed.
- When byte-identical output is required, use reproducible archive settings, pin inputs/environment, and compare SHA-256 across two clean builds.

### 24.1. Viewing hashes on Linux/macOS

~~~bash
sha256sum \
  build/local-staging-repository/dev/example/greeting-library/1.0.0/greeting-library-1.0.0.jar
~~~

On macOS you can use `shasum -a 256`. PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 build\local-staging-repository\dev\example\greeting-library\1.0.0\greeting-library-1.0.0.jar
~~~

Do not invent an “expected” SHA in the README; the actual value depends on the built bytes. Only compare hashes when the environment/inputs are controlled.

### 24.2. API compatibility does not mean binary reproducibility

Two JARs with different hashes but identical public `GreetingService` binary signatures and passing contract tests may be equivalent at the behavioral/API level. Conversely, a JAR with the right name whose POM lacks runtime Commons Lang can break downstream consumers. **Verify both artifact bytes when needed and metadata/behavior**.

## 25. Extended Exercises with Guided Answers

**Exercise 1 — Add a new API operation.** Add `GreetingService.greetFormal(String name)` and implement it in `DefaultGreetingService`. Write Javadoc, unit + consumer tests. Consider binary compatibility: adding an abstract method to a public interface can break consumer classes that implement the interface themselves; sometimes a default method or a new interface is more appropriate.

**Exercise 2 — Swap the implementation library.** Replace `StringUtils.normalizeSpace` with Java standard library logic and remove the Commons Lang `implementation`. Run publish-consume-audit. Expect the public API and Java output to remain identical, while the POM runtime dependency graph changes intentionally; the POM audit must be updated **after approving** the design change, not silently bypassed.

**Exercise 3 — Test a wrong scope.** In a sandbox, change `implementation(commons-lang3)` to `compileOnly`. The library may compile; the consumer can fail at runtime. Explain that the Maven POM no longer provides the required runtime dependency.

**Exercise 4 — Test compile classpath leakage.** In the consumer, add `import StringUtils` without declaring Commons Lang directly. After publishing, consumer compilation should not inherit internals from the library's `apiElements`. When actual usage is needed, add the dependency directly to the consumer.

**Exercise 5 — Add an API type from an external dependency.** Design a public method using a third-party library type. Determine why `api` or `compileOnlyApi` is appropriate depending on the runtime contract. Read the Gradle Java Library docs before choosing.

**Exercise 6 — Inspect javadocJar/sourceJar.** Use `jar tf` to check the files. Try disabling `withSourcesJar` in a copy and run `PublicationAudit`; expect failure `Sources/Javadoc JAR is missing`.

**Exercise 7 — Test a wrong GAV.** In the consumer, change the version to `1.0.1` when the producer has only published `1.0.0`. Expect Gradle resolution to fail; this is a “missing artifact” error, not a Java source error.

**Exercise 8 — Create a real Maven consumer.** Use a Maven consumer test project pointing to the local staging repository and run compile/runtime. Verify that the Maven POM runtime scope still pulls Commons Lang. Do not rely on Gradle Module Metadata-only features for Maven consumers.

**Exercise 9 — Bump the Java major version.** Try compiling the library with `--release 21` in a sandbox and use a JDK 17 consumer. Expect incompatibility; do not treat a Java 17 library as compatible with Java 8/11/21 when the compile target changes without review.

**Exercise 10 — Publishing security.** Design a policy for PR/untrusted releases, credentials, checksums, GAV immutability, and provenance. Do not put secrets into the demo staging repository, so publishing only creates local files.

## 26. Review Questions

**1.** How does `java-library` differ from `java`? — It provides API/implementation dependency separation suited for Java libraries.

**2.** Why doesn't the library API need to contain Commons Lang types? — Because the public contract is modeled with a Java 17 interface/record; Lang3 is used only in the implementation.

**3.** Does `implementation` make a dependency private at runtime and unpublished? — No. It is excluded from the consumer compile classpath, but included in runtime metadata.

**4.** When is `api` used? — When consumers need the external type in the library's public ABI/contract.

**5.** How does `compileOnlyApi` differ from `api`? — It exposes a compile-time API dependency without automatically providing the runtime dependency.

**6.** Is `testImplementation` JUnit published for consumer production? — No, it serves the producer's test source set.

**7.** Why use `from(components["java"])`? — It publishes the Java component with dependencies/variants rather than a bare JAR lacking metadata.

**8.** Does `maven-publish` automatically upload to Maven Central? — No, you must configure repository/permissions/metadata/security; the lab only uses a file-based Maven repo.

**9.** Does the consumer lab use a project dependency or a published GAV? — Published GAV `dev.example:greeting-library:1.0.0`.

**10.** Why must publish run before the consumer? — Consumer resolution reads an external file-based Maven repo; Gradle does not infer the producer task automatically.

**11.** Which scope does the Maven POM assign to Commons Lang? — Runtime in the lab, because the producer declares `implementation`.

**12.** What is a `.module` file? — Gradle Module Metadata containing variants such as `apiElements`/`runtimeElements`.

**13.** What does `withSourcesJar` do? — Creates a sources artifact so consumer IDEs can view source code.

**14.** What does `withJavadocJar` do? — Creates a Javadoc artifact for API documentation.

**15.** Is `java -jar greeting-library-1.0.0.jar` the right way to run the library? — No, a library has no Main-Class or executable packaging.

**16.** Why is `DefaultGreetingService` package-private? — To keep the implementation class outside the public API at the Java language level.

**17.** What does the Java Main program print? — `Xin chào, Lan Anh!` followed by a newline.

**18.** How many JUnit tests are there? — Three producer tests; one consumer test.

**19.** What does `PublicationAudit` print when passing? — `PUBLIC_API_JAR_OK`, `POM_RUNTIME_SCOPE_OK`, `MODULE_METADATA_OK`, `SOURCES_JAVADOC_OK` on four lines.

**20.** Should version `1.0.0` be reused for a different binary in a release? — No; avoid stale caches and immutable registry conflicts.

**21.** Does dependency locking replace checksum verification? — No, it primarily pins selected versions.

**22.** Does a passing API source compile guarantee ABI compatibility? — Not yet; public signature checks and consumer compatibility tests are needed.

**23.** Are Gradle User Home and `~/.m2/repository` the same? — No, and the lab uses a separate project-local staging repo.

**24.** Can a CI job on runner B automatically see runner A's local repo? — No, you must transfer artifacts or use a shared staging registry.

**25.** If `NoClassDefFoundError` occurs for StringUtils, what should you check? — Library runtime dependency metadata, consumer `runtimeClasspath`, and repository artifacts.

## 27. Lab Completion Checklist

- [ ] Opened the right root containing `settings.gradle.kts` and the Gradle Wrapper.
- [ ] Java 17 JDK/toolchain detected, Gradle Daemon JVM compatible with Wrapper.
- [ ] Two subprojects `:library` and `:consumer` exist.
- [ ] Public `GreetingService`, `GreetingMessage`, `GreetingServices` have clear API/Javadoc.
- [ ] `DefaultGreetingService` is package-private; Commons Lang is in implementation only.
- [ ] `java-library` and `maven-publish` applied on the producer.
- [ ] `withSourcesJar` and `withJavadocJar` configured.
- [ ] Three JUnit producer tests pass; one consumer smoke test passes.
- [ ] Maven publication uses `from(components["java"])` and the right GAV.
- [ ] Staging repository lives in the root build directory, not sent to public registries.
- [ ] Local staging publish task runs successfully before the consumer.
- [ ] Published main JAR, POM, `.module`, sources JAR, and Javadoc JAR exist.
- [ ] Maven POM has Commons Lang as a runtime dependency.
- [ ] Gradle Module Metadata has `apiElements`/`runtimeElements`.
- [ ] Consumer `compileClasspath` does not depend on implementation Lang3 via library leakage.
- [ ] Consumer `runtimeClasspath` contains Commons Lang.
- [ ] Consumer Java stdout is exactly `Xin chào, Lan Anh!`.
- [ ] `PublicationAudit` Java 17 compiles/runs and prints all four PASS lines.
- [ ] No release credentials/secrets in source or staging cache.
- [ ] Only trusted release automation can publish remotely upon approval.
- [ ] Documented API/ABI stability/versioning policy before a real release.

## 28. Official References

1. Gradle — Java Library Plugin: https://docs.gradle.org/current/userguide/java_library_plugin.html
2. Gradle — Maven Publish Plugin: https://docs.gradle.org/current/userguide/publishing_maven.html
3. Gradle — Publishing Overview: https://docs.gradle.org/current/userguide/publishing_setup.html
4. Gradle — Gradle Module Metadata: https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html
5. Gradle — How to Publish to Maven Local: https://docs.gradle.org/current/userguide/publishing_maven.html#publishing_maven:install
6. Gradle — Source and Javadoc JARs: https://docs.gradle.org/current/userguide/java_plugin.html
7. Gradle — Testing in Java Projects: https://docs.gradle.org/current/userguide/java_testing.html
8. Gradle — Declaring Dependencies: https://docs.gradle.org/current/userguide/declaring_dependencies.html
9. Gradle — Variants and Attributes: https://docs.gradle.org/current/userguide/variant_attributes.html
10. Gradle — Variant-aware Resolution: https://docs.gradle.org/current/userguide/variant_aware_resolution.html
11. Gradle — Toolchains for JVM Projects: https://docs.gradle.org/current/userguide/toolchains.html
12. Gradle — Java Compatibility: https://docs.gradle.org/current/userguide/compatibility.html
13. Gradle — Maven Repositories: https://docs.gradle.org/current/userguide/declaring_repositories.html
14. Gradle — Dependency Locking: https://docs.gradle.org/current/userguide/dependency_locking.html
15. Gradle — Dependency Verification: https://docs.gradle.org/current/userguide/dependency_verification.html
16. Gradle — The Application Plugin: https://docs.gradle.org/current/userguide/application_plugin.html
17. Gradle — The Wrapper: https://docs.gradle.org/current/userguide/gradle_wrapper.html
18. Gradle — Best Practices for Securing Builds: https://docs.gradle.org/current/userguide/best_practices_security.html
19. Java SE 17 — Records: https://docs.oracle.com/en/java/javase/17/language/records.html
20. Java SE 17 — JAR File Format: https://docs.oracle.org/en/java/javase/17/docs/specs/jar/jar.html

**Version note:** Gradle `/current/` URLs reflect current docs, whereas a real project follows its **Gradle Wrapper version** and compatibility matrix. JUnit BOM 5.11.4, Commons Lang3 3.17.0, and GAV `dev.example:greeting-library:1.0.0` are **pinned demo choices**; for production use, check release/security/organization policies and legal permissions.

**Conclusion:** A properly designed and published Java library is more than a JAR file. It has a **stable public API, implementation dependencies that do not leak onto the consumer compile path, a clear test contract, a Java component publication complete with POM/Module Metadata/sources/Javadoc, and a real consumer proving the published binary works**. Test-publishing to a local repository first catches mistakes without putting release registries at risk.