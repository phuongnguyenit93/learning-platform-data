# Verifying Metadata and Using a Consumer Project to Validate Artifacts in Gradle

## 1. Context and goal

A Java library may compile and publish successfully, yet downstream projects still cannot use it: wrong Maven coordinates, POM missing a transitive dependency, Gradle Module Metadata carrying an incompatible variant, a JAR lacking expected classes, or consumers resolving a stale cached release. Therefore, verifying **Artifact Publishing** does not stop at seeing `BUILD SUCCESSFUL` from the `publish` task.

Three layers must be verified:

1. **Actual artifacts:** JAR files, sources/Javadoc, bytecode, checksums.
2. **Metadata:** Maven POM, Gradle Module Metadata (`.module`), Maven repository layout, and versions.
3. **Consumer behavior:** an **independent** Gradle build resolving the module from the repository by `group:artifact:version`, compiling on Java 17, running tests, and using the right transitive dependencies.

This Knowledge lesson belongs to the **Artifact Publishing** group of **Build Tool Gradle**, using Gradle Kotlin DSL and Java 17. We create a producer library named `greeting-lib` and a standalone consumer application, publishing to a directory-based Maven repository. The producer uses Commons Lang solely in its implementation; the consumer does not declare Commons Lang directly, so runtime verification reveals whether transitive metadata was published accurately.

After studying this lesson, you will know how to:

- Configure `java-library` and `maven-publish` with `MavenPublication`.
- Use `from(components["java"])` to publish both the JAR and dependency information.
- Verify `groupId`, `artifactId`, `version`, JAR, POM, `.module`, and sources/Javadoc.
- Distinguish POM Maven scopes `compile`/`runtime` from Gradle variants `apiElements`/`runtimeElements`.
- Use `outgoingVariants`, `dependencies`, and `dependencyInsight` to investigate variant resolution.
- Write a standalone Gradle consumer fixture testing the public API and transitive runtime classpath.
- Diagnose errors caused by caches, Maven local, repository URLs, Java targets, and wrong variant attributes.
- Design a staging-repository quality gate prior to publishing an official artifact.

## 2. Which files does a publication contain?

With a Java component and the Maven Publish plugin, a library can produce:

| File | Meaning | Main check |
| --- | --- | --- |
| `greeting-lib-1.0.0.jar` | Binary artifact containing `.class` files | Public API classes/methods present |
| `greeting-lib-1.0.0.pom` | Maven metadata | Coordinates, dependencies, and scopes |
| `greeting-lib-1.0.0.module` | Gradle Module Metadata JSON | Variants, attributes, deps/capabilities |
| `greeting-lib-1.0.0-sources.jar` | Source attachment | `.java` files inside JAR |
| `greeting-lib-1.0.0-javadoc.jar` | Documentation attachment | HTML API docs |
| `.sha256`/`.sha512` sidecars | Artifact integrity data | Hashes match trusted source |
| `maven-metadata.xml` | Maven repository metadata | Versions/snapshots in repo |

**Do not confuse:** The POM describes a single Maven module, `.module` represents Gradle's variant-aware resolution model, and `maven-metadata.xml` is repository/version-listing metadata. They do not replace one another.

A Maven coordinate has three components:

~~~text
groupId    = dev.example
artifactId = greeting-lib
version    = 1.0.0

Gradle dependency notation:
dev.example:greeting-lib:1.0.0
~~~

The repository layout turns dots in the group into directory paths:

~~~text
repository/dev/example/greeting-lib/1.0.0/
    greeting-lib-1.0.0.jar
    greeting-lib-1.0.0.pom
    greeting-lib-1.0.0.module
    greeting-lib-1.0.0-sources.jar
    greeting-lib-1.0.0-javadoc.jar
~~~

Checksum files may appear next to each artifact. This file list illustrates the core of a publication, not a promise that every repository stores identical sidecars.

## 3. POM and Gradle Module Metadata differ

The Maven POM contains coordinates, dependencies, dependency scopes, and project fields:

~~~xml
<groupId>dev.example</groupId>
<artifactId>greeting-lib</artifactId>
<version>1.0.0</version>
~~~

Dependency metadata published from the Gradle Java Library plugin typically maps:

- Producer `api(...)` -> Maven `compile` scope.
- Producer `implementation(...)` -> Maven `runtime` scope.
- Producer `runtimeOnly(...)` -> Maven `runtime` scope.
- Producer `testImplementation(...)` -> not automatically a production transitive dependency.
- Special cases like `compileOnlyApi`, constraints, and feature variants require checking specific mappings.

Gradle Module Metadata (`.module`) is JSON containing component group/module/version and **variants**. Gradle can use:

- `apiElements`: for Java compile/API consumption.
- `runtimeElements`: for runtime consumption.
- Variants for sources/Javadoc if the component publishes them.
- Attributes such as `org.gradle.usage`, `org.gradle.category`, `org.gradle.libraryelements`, and `org.gradle.jvm.version`.
- Dependencies, dependency constraints, capabilities, or rich versions.

The POM cannot fully express every Gradle-specific feature. Therefore, if a library serves both Gradle and Maven, inspect both the POM **and** `.module`—even running two separate consumer fixtures when complex variant/capability semantics exist.

## 4. Designing the lab with two independent builds

We do not create a `root settings.gradle.kts` including both producer and consumer as subprojects. Structure:

~~~text
publishing-lab/
├── producer/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   ├── src/main/java/dev/example/greeting/Greeting.java
│   ├── gradlew, gradlew.bat
│   └── gradle/wrapper/...
├── consumer/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   ├── src/main/java/client/Main.java
│   ├── src/test/java/client/PublishedLibraryTest.java
│   ├── gradlew, gradlew.bat
│   └── gradle/wrapper/...
└── repository/        (created by producer publish)
~~~

Prerequisites: a valid Gradle Wrapper in each build, JDK 17 found by Gradle via toolchain or resolver, and a valid Maven Central/mirror to download Commons Lang and JUnit. If starting from empty directories, initialize the Wrapper through a trusted workflow first; never download an untrusted `gradle-wrapper.jar`.

Advantages of the `../repository` file repository:

- Isolated from `~/.m2/repository` (Maven local) which may hold artifacts from earlier publishes.
- Easy to inspect each POM/`.module`/JAR file directly.
- The consumer can be configured to use this repo exclusively for group `dev.example`.
- In CI, a clean temporary workspace/repo can test the exact candidate.

For a real release, replace the file repository with a managed **staging repository**, preserving the principle that the consumer reads only published artifacts.

## 5. Producer: complete Gradle Java Library

**producer/settings.gradle.kts**

~~~kotlin
rootProject.name = "producer"
~~~

**producer/build.gradle.kts**

~~~kotlin
import org.gradle.api.publish.maven.MavenPublication
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    `java-library`
    `maven-publish`
}

group = "dev.example"
version = "1.0.0"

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
    // Dependency used only inside method bodies.
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            // Publish the software component, not just a standalone JAR.
            from(components["java"])

            artifactId = "greeting-lib"

            pom {
                name.set("Greeting Library")
                description.set(
                    "Library for verifying Gradle publication metadata."
                )
            }
        }
    }

    repositories {
        maven {
            name = "lab"
            // Relative path producer/../repository
            url = uri("../repository")
        }
    }
}
~~~

Key decisions:

- `java-library` creates the Java software component with API/runtime variant separation.
- `maven-publish` creates tasks to generate POM/module files and publish.
- `group="dev.example"`, `artifactId="greeting-lib"`, `version="1.0.0"` form the actual Maven coordinates.
- `rootProject.name="producer"` **does not mean** `artifactId` is `producer`, because the publication overrides `artifactId`.
- `from(components["java"])` pulls artifacts and dependencies from the Java component. Attaching only `artifact(tasks.jar)` can leave the POM missing the dependency contract.
- `withSourcesJar()` and `withJavadocJar()` attach secondary artifacts; `-sources.jar`/`-javadoc.jar` do not replace the primary `.jar`.
- Java toolchain and `options.release.set(17)` specify the compiler/JVM target; a Java 11 consumer is not compatible by default.
- `implementation` keeps Commons Lang in runtime dependency metadata without leaking it into the compile API when the public signature does not use its types.

### 5.1. Producer Java 17 source

**producer/src/main/java/dev/example/greeting/Greeting.java**

~~~java
package dev.example.greeting;

import java.util.Objects;
import org.apache.commons.lang3.StringUtils;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        Objects.requireNonNull(name, "name");
        return "Xin chào, "
                + StringUtils.capitalize(name)
                + "!";
    }
}
~~~

Save the file in UTF-8. The public API accepts `String` and returns `String`; `StringUtils` appears **only in the implementation**, not in the public method signature. Therefore `implementation("commons-lang3")` is appropriate, while the consumer's runtime must have Commons Lang when calling `message()`.

In this lab the producer lacks separate unit tests; a real library should run producer tests before publishing. The consumer contract test in a later section directly exercises the published JAR.

## 6. Generating metadata and JAR at the producer

Inside `producer/`:

~~~bash
./gradlew clean build --console=plain
~~~

Then you can generate the two metadata files separately for inspection:

~~~bash
./gradlew \
  generatePomFileForMavenJavaPublication \
  generateMetadataFileForMavenJavaPublication \
  --console=plain
~~~

Task names are generated from the publication named `mavenJava`. The Gradle Maven Publish plugin typically stores outputs at:

~~~text
build/publications/mavenJava/
├── pom-default.xml
└── module.json
~~~

**These are only intermediate generated metadata**, not proof that the repository received them. Re-check the published files after running the publish task.

### 6.1. Viewing `outgoingVariants`

~~~bash
./gradlew outgoingVariants --console=plain
~~~

This task prints the producer's variants and attributes, such as `apiElements`, `runtimeElements`, `sourcesElements`, and `javadocElements`. It helps compare against `.module` in the repository when a consumer encounters **No matching variant**.

Do not assume `outgoingVariants` verifies a remote Maven repository; it is strictly a view of the producer component model in the current build.

### 6.2. Inspecting the producer JAR

~~~bash
jar tf build/libs/producer-1.0.0.jar
~~~

The local binary JAR name typically derives from project name `producer`, whereas the published primary artifact takes its name from `artifactId` (`greeting-lib`). If the producer customized `archiveFileName`, check the actual filename.

Expected in the file listing:

~~~text
dev/example/greeting/Greeting.class
~~~

## 7. Publishing to the Maven file repository

Inside `producer/`:

~~~bash
./gradlew publishMavenJavaPublicationToLabRepository \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat publishMavenJavaPublicationToLabRepository --console=plain
~~~

Because the publication is named `mavenJava` and the repo is named `lab`, Gradle generates this task automatically. The task targets **exclusively one publication and one repository**.

You can run:

~~~bash
./gradlew publish --console=plain
~~~

when there is only one repository. However, when real builds add multiple publishing repositories, `publish` is an aggregate task that can publish to multiple places. Therefore staging/CI should pick the explicit task to avoid accidentally publishing to production.

### 7.1. Inspecting files in the repository

From `producer/`:

~~~bash
find ../repository/dev/example/greeting-lib \
  -maxdepth 3 -type f -print

cat ../repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.pom

cat ../repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.module

jar tf ../repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.jar
~~~

PowerShell equivalent:

~~~powershell
Get-ChildItem ..\repository\dev\example\greeting-lib -Recurse -File

Get-Content ..\repository\dev\example\greeting-lib\1.0.0\greeting-lib-1.0.0.pom

Get-Content ..\repository\dev\example\greeting-lib\1.0.0\greeting-lib-1.0.0.module

jar tf ..\repository\dev\example\greeting-lib\1.0.0\greeting-lib-1.0.0.jar
~~~

The published repository files are what matter when evaluating a publication. Do not read only the intermediate POM under `build/publications` and assume the remote/local repository holds accurate metadata.

## 8. Reading the Maven POM after publishing

Inspect:

~~~text
repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.pom
~~~

Items to verify:

1. `<groupId>dev.example</groupId>`.
2. `<artifactId>greeting-lib</artifactId>`.
3. `<version>1.0.0</version>`.
4. Dependency `org.apache.commons:commons-lang3:3.14.0`.
5. Commons Lang has Maven `<scope>runtime</scope>` because the producer declared `implementation`.
6. No JUnit test libraries appear in production runtime dependencies.
7. POM fields required by the publishing repository (SCM, license, developers, description) are complete where needed.
8. Metadata redirection marker exists when Gradle generates `.module` and POM by convention.

**Illustrative POM excerpt**:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>greeting-lib</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>
</project>
~~~

This is **not a complete POM** to replace the Gradle-generated file: a real POM also includes XML namespaces, `pom.name`, `description`, comments, and other fields.

### 8.1. Why is Commons Lang in runtime scope?

The public API is:

~~~java
public static String message(String name)
~~~

The consumer compiler needs only `Greeting` and `String`, while `Greeting`'s method body calls `StringUtils` at runtime. The Java Library plugin understands `implementation` is an implementation detail; this is reflected in the Gradle runtime variant and Maven POM `runtime` scope.

If a public method accepts or returns a type from an external library, such as `Pair<String,String>`, the corresponding dependency may need to be declared `api` so consumer compilation sees that type. When changing the API, publish a **new version** and re-test consumer compilation.

### 8.2. A POM alone does not validate the JAR

A POM with accurate group/version/dependencies yet a primary JAR missing `Greeting.class` is still a broken publication. That is why after checking the POM you must still inspect the JAR and run consumer compile/test/runtime checks.

## 9. Reading Gradle Module Metadata `.module`

Open:

~~~text
repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.module
~~~

The JSON file has `component` and `variants`. Structural excerpt:

~~~json
{
  "formatVersion": "1.1",
  "component": {
    "group": "dev.example",
    "module": "greeting-lib",
    "version": "1.0.0"
  },
  "variants": [
    {
      "name": "apiElements",
      "attributes": {
        "org.gradle.usage": "java-api"
      }
    },
    {
      "name": "runtimeElements",
      "attributes": {
        "org.gradle.usage": "java-runtime"
      },
      "dependencies": [
        {
          "group": "org.apache.commons",
          "module": "commons-lang3",
          "version": {
            "requires": "3.14.0"
          }
        }
      ]
    }
  ]
}
~~~

This is merely a simplified outline for comprehension, **not full metadata JSON to overwrite into a repository**. Gradle also outputs `files`/URLs/hashes, capabilities, category, `libraryelements`, JVM target, sources/javadoc variants, and other fields depending on plugin/Gradle version.

Checklist:

- `component` matches the POM: `dev.example:greeting-lib:1.0.0`.
- `apiElements` has Java API attributes, selected by `compileClasspath`.
- `runtimeElements` has Java runtime attributes, propagating Commons Lang properly.
- `org.gradle.jvm.version` reflects Java 17.
- `files` shows the JAR published by the variant, without pointing to the wrong classifier.
- Additional variants/constraints/capabilities match if the project uses advanced configurations.

### 9.1. API variant and runtime variant

`apiElements` will **omit Commons Lang** because the producer used `implementation`, whereas `runtimeElements` includes it. This is exactly what the consumer will verify across its two configurations.

Never hand-edit `.module` to change runtime deps or the JVM target. The source of truth is the producer's dependency declarations and publishing component model; metadata must be regenerated by Gradle from source and released as a new version.

### 9.2. No matching variant

If Gradle reports `No matching variant of dev.example:greeting-lib:1.0.0 was found`, possible causes include the consumer requesting a different Java target/version, mismatched usage attributes, or the producer missing a variant. Read Gradle's message comparing requested vs. available variants, and compare `outgoingVariants` with the **published `.module`**.

Never change `org.gradle.jvm.version` from 17 to 11 just so a Java 11 consumer can resolve it: the actual binary still targets Java 17 and may throw `UnsupportedClassVersionError`.

## 10. Consumer: independent project resolving the Maven module

**consumer/settings.gradle.kts**

~~~kotlin
rootProject.name = "consumer"
~~~

**consumer/build.gradle.kts**

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
}

repositories {
    maven {
        url = uri("../repository")
        content {
            includeGroup("dev.example")
        }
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
    // Dependency on the publication, not a local source project.
    implementation("dev.example:greeting-lib:1.0.0")

    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

application {
    mainClass.set("client.Main")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Key points:

- `maven { url=uri("../repository") }` points to the exact published Maven repository.
- `content.includeGroup("dev.example")` restricts that repo to serving only the test group; Commons Lang/JUnit come from Maven Central.
- `implementation("dev.example:greeting-lib:1.0.0")` tests the module coordinates.
- The consumer **does not declare Commons Lang directly**: that tests transitive dependency resolution.
- The consumer's Java 17 toolchain matches the producer.
- `application` creates the `run` task, and `tasks.test` uses JUnit Platform.

### 10.1. Consumer Java app

**consumer/src/main/java/client/Main.java**

~~~java
package client;

import dev.example.greeting.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message("gradle"));
    }
}
~~~

### 10.2. JUnit contract test

**consumer/src/test/java/client/PublishedLibraryTest.java**

~~~java
package client;

import dev.example.greeting.Greeting;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PublishedLibraryTest {

    @Test
    void canRunPublishedLibrary() {
        assertEquals(
            "Xin chào, Gradle!",
            Greeting.message("gradle")
        );
    }
}
~~~

### 10.3. Running the consumer

Linux/macOS, from `consumer/`:

~~~bash
./gradlew clean test run --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean test run --console=plain
~~~

**Exact stdout from `client.Main`:**

~~~text
Xin chào, Gradle!
~~~

JUnit has one test method, expected to pass. Gradle will also emit task logs depending on version, console mode, and cache; there is no single fixed `BUILD SUCCESSFUL` or JUnit output line across every machine.

Consumer compilation passes if the primary JAR contains `Greeting`. Consumer tests and runtime also invoke `StringUtils`, verifying that Commons Lang was propagated via metadata.

## 11. Inspecting the dependency graph from the consumer

Inside `consumer/`:

~~~bash
./gradlew dependencies \
  --configuration compileClasspath \
  --console=plain

./gradlew dependencies \
  --configuration runtimeClasspath \
  --console=plain
~~~

### 11.1. Expected `compileClasspath`

~~~text
compileClasspath
\--- dev.example:greeting-lib:1.0.0
~~~

This is an illustrative excerpt. Commons Lang **does not need** to appear on the consumer's `compileClasspath` because the dependency is only `implementation` in the producer and the public signature exposes no Commons Lang types.

### 11.2. Expected `runtimeClasspath`

~~~text
runtimeClasspath
\--- dev.example:greeting-lib:1.0.0
     \--- org.apache.commons:commons-lang3:3.14.0
~~~

If the version is upgraded by other consumer constraints or conflict resolution, the actual version may differ; what must be verified is that Commons Lang is pulled into the runtime graph **from published metadata**.

### 11.3. `dependencyInsight`

~~~bash
./gradlew dependencyInsight \
  --dependency greeting-lib \
  --configuration runtimeClasspath \
  --console=plain

./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
~~~

`dependencyInsight` displays the selected module, version/selection reasons, and dependency path. This is the primary tool for investigating missing transitive dependencies or unexpected versions.

Do not look at the producer's `build.gradle.kts` and assume every consumer selects the exact same version in all circumstances. A consumer's BOM/platform, constraints, metadata rules, and locks can participate in resolution.

## 12. Inspecting the binary artifact with JDK tools

At `producer/` after publishing:

~~~bash
jar tf ../repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.jar
~~~

The listing must include:

~~~text
dev/example/greeting/Greeting.class
~~~

To inspect the public API:

~~~bash
javap \
  -classpath ../repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.jar \
  dev.example.greeting.Greeting
~~~

Expected method line in output:

~~~text
public static java.lang.String message(java.lang.String);
~~~

This is the **line to look for**, not the full stdout of `javap`, as other lines and formatting depend on the JDK.

For classes targeting Java 17, `javap -v` shows **major version 61**. Java 17 bytecode cannot run on a Java 11 JVM; a consumer targeting Java 11 may hit a variant mismatch or class version error.

### 12.1. Sources/Javadoc JARs

~~~bash
jar tf ../repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0-sources.jar

jar tf ../repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0-javadoc.jar
~~~

The sources JAR is expected to contain `dev/example/greeting/Greeting.java`. The Javadoc JAR contains HTML/API pages if the `javadoc` task completed. Do not confuse `sources.jar` and `javadoc.jar` with the executable binary JAR.

### 12.2. A Maven POM does not prove the JAR is right

A POM with valid metadata while the JAR lacks `Greeting.class` is still a broken publication. Inspect **the actual files** alongside consumer contract tests.

## 13. Three negative tests to prove the consumer uses the publication

Perform these in a copy of the lab; restore the consumer dependency afterward.

### 13.1. Wrong `artifactId`

Change the dependency to:

~~~kotlin
implementation("dev.example:producer:1.0.0")
~~~

Because the file repository has only `greeting-lib`, Gradle cannot find the module. This shows that project name and Maven `artifactId` are not always identical.

### 13.2. Unpublished version

~~~kotlin
implementation("dev.example:greeting-lib:1.0.1")
~~~

Because the repository has only `1.0.0`, the consumer cannot resolve it. This proves no hidden project dependency is supplying classes regardless of coordinates.

### 13.3. Adding the binary JAR as a file dependency

In an independent fixture:

~~~kotlin
dependencies {
    implementation(
        files("../repository/dev/example/greeting-lib/1.0.0/greeting-lib-1.0.0.jar")
    )
}
~~~

A direct file dependency does not read POM/`.module` to learn that Commons Lang is a transitive runtime dependency. Without Commons Lang from another source, consumer compilation can still pass, yet running fails with:

~~~text
java.lang.NoClassDefFoundError:
  org/apache/commons/lang3/StringUtils
~~~

This is the symptom **when transitive metadata is absent**, not expected stdout of the completed lab. It explains why inspecting only the JAR is insufficient.

## 14. Maven local, caching, and immutable versions

`publishToMavenLocal` can be useful for manual testing:

~~~bash
./gradlew publishToMavenLocal
~~~

The consumer then uses:

~~~kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
~~~

This is an **alternative configuration** to the lab's file repo—no need to use both together. Maven local normally resides at `~/.m2/repository` and may store artifacts with the same coordinates from prior attempts.

Misconceptions to avoid:

- `publish` **does not automatically run** `publishToMavenLocal`; they are separate tasks.
- `--refresh-dependencies` helps diagnose certain cache scenarios, yet **is not a release versioning strategy**.
- Overwriting the same `1.0.0` release with different bytes leaves consumers/caches with inconsistent results.
- In CI, use a dedicated candidate version and a clean staging repository.
- When tests pass, promote **the exact same bytes** to the release repository; if rebuilding after tests, re-verify.

Never push a developer's Maven local cache to CI or use it as the sole proof that a new release was published.

## 15. Versions, scopes, and Gradle metadata are part of the public API contract

Suppose a library has:

~~~kotlin
dependencies {
    api("org.example:public-types:1.0")
    implementation("org.example:internal-tool:2.0")
}
~~~

These are **hypothetical coordinates for explanation**, not dependencies to add to the lab.

`public-types` is exposed via the API, so consumer compilation needs it; the POM usually maps it to `compile` scope. `internal-tool` serves only method bodies, so consumer runtime needs it while compilation does not; the POM usually maps it to `runtime` scope.

If a public method signature exposes a class from `internal-tool` while the producer declares it `implementation`, consumer compilation can fail because that class is missing. The fix is changing the producer to `api`, **publishing a new version**, and re-testing the consumer. Never patch individual consumers by manually adding missing dependencies when the library's metadata contract is wrong.

### 15.1. `runtimeOnly`, `compileOnly`, `compileOnlyApi`

- `runtimeOnly`: dependency needed only at runtime.
- `compileOnly`: dependency needed to compile the producer, not automatically a runtime dep.
- `compileOnlyApi`: dependency needed to compile the consumer's public API, not needed at runtime under the Java Library model.

When using these dependency types, inspect both API/runtime variants and the Maven POM because mapping has limitations.

### 15.2. Version Mapping and BOMs

Gradle Maven Publish provides `versionMapping` when you want to record resolved versions in the POM instead of declared versions. If a producer uses dynamic selectors, BOMs/platforms, or strict constraints, a POM may not fully capture Gradle resolution differences.

Before a release:

1. Determine the exact versions downstream consumers should receive.
2. Read the published POM and `.module`, not just producer `dependencies`.
3. Run consumer `dependencies`/`dependencyInsight`.
4. Verify binary compatibility when bumping transitive versions.
5. Do not assume the producer's `gradle.lockfile` is published automatically as a lockfile for consumers.

Version Catalogs help declare versions and aliases, but **do not replace the Maven POM or Gradle Module Metadata**.

## 16. Maven Publish tasks and when to use them

| Task | Meaning |
| --- | --- |
| `generatePomFileForMavenJavaPublication` | Generates intermediate Maven POM |
| `generateMetadataFileForMavenJavaPublication` | Generates intermediate Gradle `.module` |
| `publishMavenJavaPublicationToLabRepository` | Sends publication `mavenJava` to repository `lab` |
| `publish` | Sends all publications to all configured repositories |
| `publishMavenJavaPublicationToMavenLocal` | Sends one publication to Maven local |
| `publishToMavenLocal` | Sends all Maven publications to Maven local |
| `jar`, `sourcesJar`, `javadocJar` | Builds artifacts of the Java component |

A task like `publishMavenJavaPublicationToLabRepository` exists only if the corresponding publication and repository names exist. If you rename `create<MavenPublication>("mavenJava")`, the task name changes too.

### 16.1. Do not use `--dry-run` to claim an upload happened

~~~bash
./gradlew publishMavenJavaPublicationToLabRepository --dry-run
~~~

The command only prints the task graph and **executes no publishing actions**. Run an actual publish and inspect the Maven repo.

### 16.2. When multiple repositories exist

If `publishing.repositories` has staging and production, `publish` can publish to both. Use explicit `publish...To...Repository` tasks and CI permissions to ensure only the release job uploads to production.

## 17. Common errors and how to investigate

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| No publish tasks exist | `maven-publish` not applied | Check plugins and `tasks --all` |
| `components["java"]` not found | No Java component | Use `java-library` or appropriate component plugin |
| Wrong publish task name | Publication/repo not named `mavenJava`/`lab` | Compare `publishing` DSL |
| Publish finishes yet repo has no POM | Wrong URL, repo policy, task only generated metadata | Read repo file tree |
| Consumer cannot find module | Wrong group/artifact/version, artifact not in repo | Compare coordinates and repository path |
| Consumer gets stale artifact | Maven local or Gradle/proxy cache | Unique version, clean staging |
| Consumer compiles yet fails at runtime | Missing runtime transitive dependency | Check POM scope, `.module`, `runtimeClasspath` |
| POM lacks Commons Lang | Manual JAR publish instead of component | Use `from(components["java"])` |
| POM leaks JUnit test libs | Wrong test dependency scope | Use `testImplementation`, `testRuntimeOnly` |
| `No matching variant` | Usage/JVM/category/capabilities mismatch | Inspect `.module`, `outgoingVariants`, consumer attributes |
| Java 11 hits class version error | Producer targets Java 17 | Check toolchain/release and `javap` |
| Maven consumer fails, Gradle passes | Variant semantics missing from POM | Inspect Maven POM and Maven fixture |
| Gradle consumer fails, Maven passes | Gradle-specific metadata mismatch | Inspect `.module` variants |
| Sources/Javadoc JAR missing | Jar tasks not enabled or task failed | Check `withSourcesJar`/`withJavadocJar` |
| 401/403 on remote upload | Wrong auth/permissions | Check CI credentials and URL |
| 409 Conflict | Repository forbids overwriting version | Bump version, do not overwrite |
| Run uses wrong artifact despite module on classpath | Composite build substitution | Remove `includeBuild` from consumer fixture |
| Test runs without seeing Commons Lang | Runtime classpath differs from assumed | Run `dependencyInsight`, actual `run` task |
| Javadoc generation fails | Doclint/JDK/source doc errors | Fix source/docs, re-run Javadoc |
| Artifact checksum differs | Binary/cache/proxy/rebuild changed | Compare trusted checksums, build reproducibility |
| `publish` succeeds yet consumer fails | Wrong POM/`.module`/JAR or stale repository | Inspect actual published files and consumer graph |

### 17.1. Failure handling workflow

1. Check producer `groupId`/`artifactId`/`version`.
2. Run `outgoingVariants` and inspect API/runtime variants.
3. Check generated outputs in `build/publications/mavenJava`.
4. Check the Maven repository **after publishing** for the right artifacts.
5. Read POM dependencies and `.module` attributes.
6. Run consumer `dependencies` for both configurations.
7. Run `dependencyInsight` for the module and transitive dependency.
8. Run consumer `clean test run`.
9. Fix the root cause in producer or consumer toolchain/repo, publish a new version, and re-test.

Do not strip dependencies, force versions, or hand-edit the POM just to turn CI green without identifying the root cause.

## 18. When should you test a separate Maven consumer?

A Gradle consumer can prefer `.module`, whereas Maven uses the POM. If a library is published for both tools, at minimum:

- Verify the published POM has accurate Maven `compile`/`runtime` scopes.
- Ensure public API types are supplied for Maven compile.
- Ensure runtime dependencies are present for Maven.
- If publishing feature variants/capabilities understood only by Gradle, document Maven limitations or supply appropriate artifacts.
- Run a Maven consumer fixture against staging coordinates when required by the product.

Passing a Gradle consumer test does not automatically guarantee a Maven consumer passes for complex variants. Conversely, passing a Maven consumer test does not prove Gradle variant resolution is right.

## 19. Multi-project: checking which modules are published

In a monorepo with `:core`, `:api`, and `:app`, each library may have its own publication. If `:api` uses `project(":core")`, Gradle publishes module dependency metadata using project publication coordinates when configured properly.

Questions to verify:

1. Do `:core` and `:api` publish to the same staging repo?
2. Are `:core`'s group/artifact/version accurate in `:api`'s POM?
3. Was `:core` published before the consumer resolves `:api`?
4. Does `:api`'s published `.module` list the right dependencies on API/runtime variants?
5. Is `:api`'s consumer accidentally using included-project substitution?

Do not confuse `:app:build` (which may use project dependencies) with proof that every module's POM was published. For each critical publishable module, run a corresponding published-artifact consumer smoke test.

## 20. Publication security and reproducibility

Publishing is part of the software supply chain:

- **Pin Gradle Wrapper/JDK/toolchain**, verifying build tool binary sources.
- Use HTTPS repositories and store credentials in a secret store; never put secrets in POM `description`, `url`, SCM fields, or logs.
- Protect release repositories with write permissions and an immutable version policy.
- Use checksums/signatures as required to verify artifact bytes/signing origin.
- Consider Gradle's Dependency Verification when consuming external dependencies.
- Run vulnerability scanning/SBOM generation for the module and its transitive graph.
- Do not treat matching checksums as proof of API compatibility or absence of CVEs.
- Promote **the exact tested bytes** from staging to release, or re-verify if forced to rebuild.
- Archive metadata/version/checksum/test reports as release evidence.

A `gradle.lockfile` in the producer locks dependency selection for that build, and **does not automatically become a lockfile enforced on every consumer**. Consumers resolve according to their own published metadata, repositories, platforms, constraints, and lock policies.

## 21. Recommended CI pipeline

A pipeline with these stages:

~~~text
Checkout producer source
          |
          v
Producer compile + unit tests
          |
          v
Generate JAR + POM + .module
          |
          v
Publish candidate to clean staging repository
          |
          v
Inspect POM/.module/JAR/sources/Javadoc/checksums
          |
          v
Independent consumer resolves coordinates
          |
          +-- compileClasspath -> apiElements
          +-- runtimeClasspath -> runtimeElements
          +-- JUnit contract test
          +-- run smoke test
          |
          v
Optional Maven consumer + security checks
          |
          v
Promote exact tested bytes
~~~

Shell script inside `publishing-lab/`:

~~~bash
set -e

cd producer
./gradlew clean build \
  publishMavenJavaPublicationToLabRepository \
  --console=plain

cd ../consumer
./gradlew clean test run --console=plain
./gradlew dependencies \
  --configuration runtimeClasspath \
  --console=plain
~~~

This is a **local file-repo CI lab**. Real CI may need job artifacts/staging URLs instead of sharing a filesystem, and must handle version uniqueness and credentials per policy.

**PASS criteria** go beyond `publish` succeeding:

1. Published POM, `.module`, and JAR all exist.
2. Module coordinates match the consumer declaration.
3. Primary JAR contains public API classes/methods.
4. API/runtime metadata dependencies/scopes are accurate.
5. Standalone consumer compiles and passes tests/run.
6. Java target is compatible.
7. No accidental use of `mavenLocal`, project dependencies, or composite substitution.
8. Release candidate is immutable and checksums comply with policy.

## 22. Self-check exercises and answers

**Q1.** Project named `producer`, `MavenPublication` `artifactId` `greeting-lib`. What does the consumer request?

**A:** `dev.example:greeting-lib:1.0.0`, not `dev.example:producer:1.0.0`.

**Q2.** Why is `from(components["java"])` important?

**A:** It captures Java artifacts and component dependency/variant metadata for the publication; uploading a bare JAR does not guarantee transitive metadata.

**Q3.** Consumer compiles yet fails at runtime missing `StringUtils`. What do you check first?

**A:** Published POM `<scope>runtime</scope>`, `.module` `runtimeElements`, and consumer `runtimeClasspath`; check repository/caches before hastily adding Commons Lang directly to the consumer.

**Q4.** How do Maven POM and Gradle `.module` differ?

**A:** POM models Maven dependencies/scopes; `.module` describes Gradle variants, attributes/capabilities, and rich constraints.

**Q5.** Does `publishToMavenLocal` run automatically when invoking `publish`?

**A:** No. They are separate aggregate tasks.

**Q6.** Producer `implementation` uses a type only inside a method body; must the consumer's `compileClasspath` include that dependency?

**A:** No. However, `runtimeClasspath` typically needs it when the method executes.

**Q7.** Does a consumer using `implementation(project(":producer"))` prove the published POM is right?

**A:** No. Project dependencies bypass the repository's POM/`.module`.

**Q8.** Does `publish --dry-run` upload artifacts?

**A:** No, it only previews the task graph.

**Q9.** Maven consumer passes yet Gradle reports `No matching variant`. What do you inspect?

**A:** `.module` variant attributes/capabilities/JVM target and the consumer's requested attributes.

**Q10.** Can you edit `org.gradle.jvm.version` in `.module` from 17 to 11 so Java 11 uses the JAR?

**A:** No. You must compile a Java 11-compatible binary or upgrade the consumer's JVM.

**Q11.** Does `sources.jar` replace the primary `jar` when running Java?

**A:** No. Sources contain `.java`; primary JAR contains `.class`.

**Q12.** Does the producer's `gradle.lockfile` lock the consumer?

**A:** No. Consumers use their own policies/metadata and lock states.

**Q13.** Why never overwrite release `1.0.0`?

**A:** Caches/proxies/consumers may retain different bytes under the same coordinates, breaking reproducibility and audit trails.

**Q14.** How do you verify a publication across both tools when supporting both Gradle and Maven?

**A:** Inspect POM/`.module` and run a Gradle consumer; add a Maven consumer fixture to test Maven scopes.

**Q15.** What do `jar tf` and `javap` help verify?

**A:** Confirming the JAR contains expected classes and public method/bytecode versions.

**Q16.** Does a passing consumer test prove the library has no security vulnerabilities?

**A:** No. Security scanning, dependency verification/signing, and additional quality gates are required.

## 23. Practical implementation checklist

1. Identify the module with `groupId`, `artifactId`, and `version`.
2. Use the Java Library component and Maven Publish plugin appropriately.
3. Classify `api`/`implementation`/`runtimeOnly` to match the API contract.
4. Generate JAR, POM, and Gradle Module Metadata.
5. Check `outgoingVariants` and Java target.
6. Publish to a clean staging/file Maven repository.
7. Read **published** POM, `.module`, JAR, and checksum files.
8. Verify Maven scopes and Gradle variant dependencies.
9. Verify sources/Javadoc if required by policy.
10. Standalone consumer uses only the repository + module coordinates.
11. Consumer `compileClasspath` and `runtimeClasspath` match expectations.
12. Consumer JUnit test and smoke run pass.
13. Test a Maven consumer if supporting the Maven ecosystem.
14. Do not bypass with composite substitution or stale Maven local caches.
15. Never overwrite release versions; use dedicated candidate versions.
16. Protect credentials, repository permissions, and signing.
17. Store release reports/checksums/evidence.
18. Promote the exact tested bytes.

**Remember:**

~~~text
PRODUCER Java Component
        |
        +-- apiElements
        +-- runtimeElements
        |
        v
MavenPublication from(components["java"])
        |
        v
Maven Repository
  JAR + POM + Gradle .module + sources/Javadoc
        |
        v
Standalone CONSUMER
  implementation("dev.example:greeting-lib:1.0.0")
        |
        +-- Compiles with API variant
        +-- Runtime has transitive implementation deps
        +-- JUnit contract test and smoke run
        |
        v
PASS -> Release gate / Promotion
FAIL -> Fix producer metadata, bump version, re-test
~~~

## 24. Official documentation

1. Gradle — Maven Publish Plugin: https://docs.gradle.org/current/userguide/publishing_maven.html
2. Gradle — Publishing Setup: https://docs.gradle.org/current/userguide/publishing_setup.html
3. Gradle — Publishing Overview: https://docs.gradle.org/current/userguide/publishing_overview.html
4. Gradle — Gradle Module Metadata: https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html
5. Gradle — Java Library Plugin: https://docs.gradle.org/current/userguide/java_library_plugin.html
6. Gradle — Dependency Configurations: https://docs.gradle.org/current/userguide/dependency_configurations.html
7. Gradle — Variant-Aware Resolution: https://docs.gradle.org/current/userguide/variant_aware_resolution.html
8. Gradle — Viewing and Debugging Dependencies: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
9. Gradle — Java Toolchains: https://docs.gradle.org/current/userguide/toolchains.html
10. Gradle — MavenPublication API: https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/MavenPublication.html
11. Apache Maven — POM Reference: https://maven.apache.org/pom.html
12. Apache Maven — Repository Layout: https://maven.apache.org/repositories/layout.html

**Note:** `current` pages reflect current Gradle documentation; when applying to a real project, check your specific Gradle Wrapper and JDK. Abbreviated XML POM and JSON `.module` snippets in this lesson illustrate how to read them and do not replace Gradle-generated output. What must be verified is **the publication actually present in the repository and genuinely consumed by a consumer**.
