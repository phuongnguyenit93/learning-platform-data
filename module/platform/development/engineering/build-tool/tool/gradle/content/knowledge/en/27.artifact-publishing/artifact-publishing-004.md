# Gradle Module Metadata and Variant Information When Publishing Artifacts

## 1. Publishing an artifact means publishing a contract for consumers

When a Java library is released under the coordinates `group:artifact:version`, users need more information than just the JAR name. They need to know which libraries belong on the **compile classpath**, which are needed at **runtime**, which JDK baseline is supported, which sources/Javadoc artifacts exist, whether there are optional features, and which version constraints must be considered.

**Gradle Module Metadata (GMM)** is a metadata format designed by Gradle to express that information. The file typically has the `.module` extension, stored as JSON in the repository alongside the Maven POM and JARs.

The **Maven POM** remains an important contract for Maven consumers, but the Maven scope model cannot fully describe Gradle variants, attributes, capabilities, and many forms of rich version constraints. When publishing with modern Gradle, publishers typically keep **both POM and GMM**.

```text
Java Library project
    |
    +-- java software component
    |     |
    |     +-- apiElements        usage=java-api
    |     +-- runtimeElements    usage=java-runtime
    |     +-- sourcesElements    documentation=sources (if enabled)
    |     +-- javadocElements    documentation=javadoc (if enabled)
    |
    v
maven-publish / MavenPublication
    |
    +-- library-1.0.0.jar
    +-- library-1.0.0.pom
    +-- library-1.0.0.module
    +-- library-1.0.0-sources.jar (if enabled)
    +-- library-1.0.0-javadoc.jar (if enabled)
    |
    v
Maven-compatible repository
    |
    +-- Gradle consumer: selects variant by attributes
    +-- Maven consumer: reads POM and dependency scopes
```

The goal of this lesson is to understand **the metadata that is actually published**, why API/runtime variants have different dependencies, how Gradle selects a variant, and how to verify a library after publishing. The hands-on section includes two Java 17 projects, publishing to an **isolated Maven repository inside the build directory**, and having a consumer read the metadata back via Maven coordinates. No public publishing account is needed.

## 2. Distinguishing component, publication, variant, and artifact

| Term | Role | Example |
| --- | --- | --- |
| Software component | The software model to publish, usually provided by a plugin | `components["java"]` |
| Variant | One way of consuming the component, with its own attributes/dependencies/files | `apiElements`, `runtimeElements` |
| Attributes | Characteristics used to match producer and consumer | `org.gradle.usage=java-api` |
| Capability | Identifier of a feature/capability provided by a variant | Default module capability, or custom capability |
| Artifact | Specific file downloaded | `variant-lib-1.0.0.jar` |
| Publication | Configuration for publishing a component/artifacts/metadata under coordinates | `MavenPublication("mavenJava")` |
| Repository | Storage for artifacts and metadata | Maven local, Nexus, Artifactory, file-based Maven repository |
| Consumer configuration | Where the consumer requests dependencies with specific attributes | `compileClasspath`, `runtimeClasspath` |

A JAR file only contains bytecode/resources; it **does not automatically tell Gradle which dependencies belong to the API** or the JVM baseline of all variants. Components and publications connect the information in the Gradle model to the files to be published.

### 2.1. `from(components["java"])` vs. `artifact(...)`

In a Java library with `maven-publish`:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

This is how to publish the **Java component**. Gradle pulls the artifacts, dependency variants, and metadata from the model provided by the Java plugin.

If you only attach a file manually:

```kotlin
publishing {
    publications {
        create<MavenPublication>("manual") {
            artifact(tasks.named("jar"))
        }
    }
}
```

then the file can be published, but it **will not automatically have complete variant/dependency metadata** like a publication derived from `components["java"]`. The `manual` snippet only illustrates the mechanism; do not add it alongside `mavenJava` in the main lab.

### 2.2. A variant is not another repository or another module version

One module `dev.learning:variant-lib:1.0.0` can have multiple variants while sharing the same coordinates. Gradle selects the consumption mode matching the usage/attributes; there is no need to publish each variant under a new `group:artifact:version`. One variant can point to the same JAR with different dependencies, or point to a different artifact if designed that way by the publisher.

Names like `apiElements` are mainly useful for debugging; **variant matching uses attributes and capabilities**, not merely comparing variant names.

## 3. What information does GMM contain?

The `.module` file generated by Gradle typically describes:

- Module identity `group`, `module`, `version`.
- Metadata format version and build tool creator information.
- Published variants.
- Attributes of each variant, such as usage/category/JVM version.
- Artifacts/files, names, and checksum/size if present.
- Variant-specific dependencies and version requirements.
- Dependency constraints, rich versions, and capabilities when declared.
- Documentation/feature variants and related metadata.

A **structural excerpt for comprehension** (not verbatim from a Gradle-generated file and incomplete for publishing by itself):

```json
{
  "formatVersion": "1.1",
  "component": {
    "group": "dev.learning",
    "module": "variant-lib",
    "version": "1.0.0"
  },
  "variants": [
    {
      "name": "apiElements",
      "attributes": {
        "org.gradle.usage": "java-api",
        "org.gradle.jvm.version": 17
      }
    },
    {
      "name": "runtimeElements",
      "attributes": {
        "org.gradle.usage": "java-runtime",
        "org.gradle.jvm.version": 17
      }
    }
  ]
}
```

The actual file contains other fields, especially `files` and `dependencies`; field ordering, hashes, and attributes depend on the model/plugin/version. **Do not hand-write metadata JSON from this abbreviated example.** Use Gradle tasks to generate GMM and read the real output.

### 3.1. GMM is not a version catalog

`gradle/libs.versions.toml` helps a build declare **aliases and version requests**. GMM describes **a module already published by a producer**.

A consumer can declare:

```kotlin
dependencies {
    implementation("dev.learning:variant-lib:1.0.0")
}
```

or declare the same coordinates via a catalog alias. Either way, the resolver still looks up metadata in the repository and selects the matching variant. Changing an alias does not change the attributes of the published library.

### 3.2. GMM is not dependency locking

A consumer's `gradle.lockfile` records the **resolved module versions** for configurations with locking enabled. A producer's `.module` file describes variants/requirements, rather than freezing the version graph of every consumer. A single GMM can be consumed by multiple applications with different version constraints and lock states.

## 4. Comparing Gradle Module Metadata and Maven POM

| Topic | Gradle `.module` | Maven `.pom` |
| --- | --- | --- |
| Format | JSON following the Gradle model | XML following Maven |
| Coordinates | Yes | Yes |
| API/runtime dependency information | Per variant | Via Maven dependency scopes |
| Variant attributes | **Yes** | No full equivalent model |
| JVM target attribute | Can be published | Not as a Gradle attribute |
| Feature variants | Expressible | Limited |
| Rich version constraints/capabilities | Expressed more richly | Cannot transfer full semantics |
| Sources/Javadoc | Can be documentation variants | Typically uses artifact classifiers |
| Gradle consumer | Preferred when marker/repository allow | Can be used with inferred variants |
| Traditional Maven consumer | Not the primary format | **Primary format** |

**Do not confuse "POM loses some information" with "POM is unusable".** For a basic Java library, Maven scopes can express standard dependencies adequately. However, when the variant model becomes richer, GMM becomes critical for Gradle consumers.

### 4.1. Mapping API/runtime to Maven scopes

In the Java Library plugin:

```kotlin
dependencies {
    api("org.apache.commons:commons-lang3:3.14.0")
    implementation("com.google.guava:guava:33.3.0-jre")
}
```

Typically:

- `api` is mapped to Maven **compile scope**.
- `implementation` is mapped to Maven **runtime scope**.
- In GMM, `apiElements` and `runtimeElements` have distinct dependency sets.

If the library publishes custom variants or rich constraints, the Maven POM may not represent the same level of detail. Gradle may warn about parts that cannot be fully translated to Maven scopes; do not suppress those warnings without evaluating Maven consumers.

### 4.2. Metadata marker in the POM

The POM of a module published alongside GMM typically contains a comment marker including:

```text
published-with-gradle-metadata
```

The marker helps Gradle consumers recognize that a matching `.module` metadata file exists. Repositories or proxies can cause issues if they **keep only the POM/JAR while stripping `.module`** or altering the marker.

Under typical Gradle repository configuration, if the POM points to Gradle metadata, Gradle prefers reading GMM. Maven consumers continue to rely on the Maven POM.

## 5. Which variants does a Java Library have?

In Kotlin DSL, the Java Library plugin is applied as:

```kotlin
plugins {
    `java-library`
}
```

This snippet uses backticks from Kotlin DSL syntax for `java-library` (rendered as inline/code Markdown). Gradle creates a Java component with these standard outgoing variants:

- **`apiElements`:** variant for compile/API usage.
- **`runtimeElements`:** variant for runtime usage.
- **`sourcesElements`:** documentation variant when `withSourcesJar()` is enabled.
- **`javadocElements`:** documentation variant when `withJavadocJar()` is enabled.

Additional plugins can create extra feature variants or other attributes.

### 5.1. Compile variant and runtime variant

`apiElements` typically carries the usage:

```text
org.gradle.usage = java-api
```

`runtimeElements` typically carries the usage:

```text
org.gradle.usage = java-runtime
```

If the producer's public API uses the `Pair` type from commons-lang3, `apiElements` must express the commons-lang3 dependency so the consumer's compiler can see that type.

If the producer uses Guava only inside a method implementation, `runtimeElements` must express Guava so the application runs properly; Guava does not need to be placed on the consumer's compile classpath.

### 5.2. Sources and Javadoc are documentation artifacts

To enable producer documentation artifacts:

```kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
```

After publishing, `variant-lib-1.0.0-sources.jar` and `variant-lib-1.0.0-javadoc.jar` can appear. They are useful for IDEs/tooling; **they are not runtime JARs for running `Main.main`**.

A module can publish sources/Javadoc as classifier artifacts for Maven and as documentation variants via GMM, whereas the Maven POM does not have the same selection mechanism via `org.gradle.docstype`.

## 6. How Gradle selects the right variant

The consumer configuration expresses **requested attributes**, while the producer publishes **variants with attributes**. Gradle applies compatibility/disambiguation rules to locate a variant, and only then selects the corresponding artifacts/files.

```text
Consumer compileClasspath
  usage = java-api
  category = library
  Compatible JVM baseline
           |
           v
Producer GMM
  apiElements
  runtimeElements
  sourcesElements
  javadocElements
           |
           v
Variant-aware matching
           |
           v
Select artifacts + dependencies of the variant
```

Common JVM attributes:

| Attribute | Example value | Role |
| --- | --- | --- |
| `org.gradle.usage` | `java-api`, `java-runtime` | Compile or runtime level |
| `org.gradle.category` | `library`, `platform`, `documentation` | Variant category |
| `org.gradle.libraryelements` | `jar`, `classes` | Library form |
| `org.gradle.dependency.bundling` | `external`, `embedded` | External dependencies vs. bundled in artifact |
| `org.gradle.jvm.version` | `17` | JVM compatibility published by producer |
| `org.gradle.docstype` | `sources`, `javadoc` | Documentation type |

Not every variant has every attribute. Inspect the **actual** attributes rather than guessing fixed values across all Gradle releases.

### 6.1. Java version mismatch

If a producer publishes `org.gradle.jvm.version=17` while a consumer targets Java 11 compilation, Gradle may report:

```text
No matching variant of ... was found
```

The error usually explains that producer variants require JVM 17 while the consumer needs Java 11. This is better than downloading a Java 17 bytecode JAR and only hitting `UnsupportedClassVersionError` at runtime.

**Do not fix this by changing the metadata to JVM 11 when the actual bytecode is Java 17.** Compile the producer with the appropriate Java baseline, manage third-party dependencies, or upgrade the consumer's runtime.

### 6.2. Multiple indistinguishable variants

An error such as:

```text
Cannot choose between the following variants ...
```

can occur when a producer has multiple compatible variants without enough attributes/capabilities to disambiguate them, or when consumer requests are too vague. Inspect attributes on both sides. **Renaming `apiElements` to another name does not fix the matching algorithm.**

## 7. Complete lab: publishing a Java 17 library to a private Maven repository

The project has two subprojects:

- `:variant-lib`: Java library with an API dependency on commons-lang3 and an implementation dependency on Guava.
- `:consumer`: Java application using coordinates `dev.learning:variant-lib:1.0.0` through the Maven repository at `build/lab-repo`, **without using `project(":variant-lib")`**.

This experiment tests the behavior of **published metadata** just as when an application consumes an external library.

### 7.1. Directory tree

```text
module-metadata-lab/
├── settings.gradle.kts
├── variant-lib/
│   ├── build.gradle.kts
│   └── src/main/java/demo/library/GreetingLibrary.java
├── consumer/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/app/Main.java
│       └── test/java/demo/app/MainTest.java
└── build/
    └── lab-repo/   (created by Gradle when publishing)
```

Do not commit `build/lab-repo` to Git. You need a Gradle Wrapper version compatible with Java 17, a JDK 17/toolchain recognized by Gradle, and Maven Central or a dependency cache to download commons-lang3/Guava/JUnit.

### 7.2. File `settings.gradle.kts`

```kotlin
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri(rootDir.resolve("build/lab-repo"))
        }
        mavenCentral()
    }
}

rootProject.name = "module-metadata-lab"
include("variant-lib", "consumer")
```

The first repository is a file-based Maven repository in the root build directory. `mavenCentral()` supplies external dependencies. Initially `build/lab-repo` does not exist; you must publish the producer before running the consumer.

### 7.3. File `variant-lib/build.gradle.kts`

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "dev.learning"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("org.apache.commons:commons-lang3:3.14.0")
    implementation("com.google.guava:guava:33.3.0-jre")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Variant Metadata Demo")
                description.set("Java library with API and runtime dependencies")
            }
        }
    }

    repositories {
        maven {
            name = "LocalLab"
            url = rootProject.layout.buildDirectory.dir("lab-repo")
                .get().asFile.toURI()
        }
    }
}
```

Key takeaways:

- `` `java-library` `` and `` `maven-publish` `` are hyphenated plugin accessors; in Kotlin DSL use **backticks** (not single quotes).
- `group + project name + version` yields `dev.learning:variant-lib:1.0.0`.
- `from(components["java"])` uses the **Java software component**, rather than attaching only a raw JAR and dropping metadata.
- `withSourcesJar` and `withJavadocJar` add documentation artifacts.
- API dependency commons-lang3 is exposed to consumer compilation; Guava is an implementation dependency for runtime.
- `LocalLab` is the repository name so Gradle generates a specifically named publish task.
- `rootProject.layout.buildDirectory.dir("lab-repo")` places output in the root project without touching the user's Maven local.

When `from(components["java"])` is already used, do not add `artifact(tasks.jar)` "just to be sure the JAR is there"; doing so can cause duplicate artifact errors.

### 7.4. Producer Java source

**`variant-lib/src/main/java/demo/library/GreetingLibrary.java`:**

```java
package demo.library;

import com.google.common.base.CharMatcher;
import org.apache.commons.lang3.tuple.Pair;

public final class GreetingLibrary {
    private GreetingLibrary() {
    }

    public static Pair<String, String> greetingParts(String name) {
        String cleanName = CharMatcher.whitespace().trimFrom(name);
        return Pair.of("Hello", cleanName);
    }
}
```

The public method returns `Pair<String,String>` from commons-lang3, so commons-lang3 is an API dependency. Guava `CharMatcher` is used only inside the implementation.

### 7.5. File `consumer/build.gradle.kts`

```kotlin
plugins {
    application
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    implementation("dev.learning:variant-lib:1.0.0")

    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

application {
    mainClass.set("demo.app.Main")
}

tasks.test {
    useJUnitPlatform()
}
```

Notice the consumer declares the **external coordinates** `dev.learning:variant-lib:1.0.0`. Do not replace this with `implementation(project(":variant-lib"))`, because the purpose of the example is to test the **published** GMM/POM files.

### 7.6. Consumer Java source and JUnit test

**`consumer/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

import demo.library.GreetingLibrary;
import org.apache.commons.lang3.tuple.Pair;

public final class Main {
    private Main() {
    }

    public static String message(String input) {
        Pair<String, String> parts = GreetingLibrary.greetingParts(input);
        return parts.getLeft() + ", " + parts.getRight() + "!";
    }

    public static void main(String[] args) {
        System.out.println(message("  gradle  "));
    }
}
```

The consumer directly imports `Pair` in Java source without re-declaring commons-lang3 in the consumer build script. This tests that **the producer's API dependency is published and placed on the consumer's compile classpath**.

**`consumer/src/test/java/demo/app/MainTest.java`:**

```java
package demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class MainTest {
    @Test
    void formatsGreeting() {
        assertEquals("Hello, gradle!", Main.message("  gradle  "));
    }
}
```

### 7.7. Creating the Wrapper if needed

If the repo already has `gradlew`, use the Wrapper. For a brand-new directory without a Wrapper, use a compatible installed Gradle distribution to run once:

```bash
gradle wrapper
```

No Maven Central account or credentials are needed for this lesson; the producer only writes to a file-based Maven repository inside `build/`.

### 7.8. Publish first, then consume

Linux/macOS:

```bash
./gradlew :variant-lib:publishMavenJavaPublicationToLocalLabRepository --console=plain
./gradlew :consumer:run --quiet
./gradlew :consumer:test --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat :variant-lib:publishMavenJavaPublicationToLocalLabRepository --console=plain
.\gradlew.bat :consumer:run --quiet
.\gradlew.bat :consumer:test --console=plain
```

**Stdout printed by `demo.app.Main`:**

```text
Hello, gradle!
```

The `test` task should run the JUnit 5 test `formatsGreeting` with no assertion failures. The overall Gradle log will not necessarily be a single line, especially when downloading JARs for the first time.

If you run `:consumer:run` **before** publishing, the consumer may report that `dev.learning:variant-lib:1.0.0` could not be found. This is expected behavior because `implementation("...")` is an external dependency; Gradle does not automatically know to run `:variant-lib`'s publish task.

### 7.9. Be careful with `clean`

The test repository is stored under root `build/lab-repo`. Running `./gradlew clean` at the root may delete this directory. Always re-publish before running the consumer.

A clear workflow:

```bash
./gradlew clean
./gradlew :variant-lib:publishMavenJavaPublicationToLocalLabRepository
./gradlew :consumer:test :consumer:run
```

Avoid using `publishToMavenLocal` in the lab if you do not want to write to `~/.m2/repository`. An isolated repository under `build/` can be deleted and rebuilt without affecting the shared local Maven cache.

## 8. Where are publication files generated?

The `maven-publish` tasks generate intermediate metadata, typically at:

```text
variant-lib/build/publications/mavenJava/
├── module.json
└── pom-default.xml
```

After publishing, the local repository contains a path like:

```text
build/lab-repo/dev/learning/variant-lib/1.0.0/
├── variant-lib-1.0.0.jar
├── variant-lib-1.0.0.pom
├── variant-lib-1.0.0.module
├── variant-lib-1.0.0-sources.jar
└── variant-lib-1.0.0-javadoc.jar
```

This lists the **primary artifacts** of the lab. The repository may also contain checksums, metadata files, or other sidecars depending on Gradle/registry.

### 8.1. Generating metadata separately before publishing

```bash
./gradlew :variant-lib:generateMetadataFileForMavenJavaPublication
./gradlew :variant-lib:generatePomFileForMavenJavaPublication
```

These commands allow inspecting JSON/POM outputs before uploading to a remote repository. They **do not automatically publish** the producer to Maven Central or any remote repo.

### 8.2. Reading the actual JSON and POM

Linux/macOS:

```bash
cat variant-lib/build/publications/mavenJava/module.json
cat variant-lib/build/publications/mavenJava/pom-default.xml
```

Windows PowerShell:

```powershell
Get-Content variant-lib\build\publications\mavenJava\module.json
Get-Content variant-lib\build\publications\mavenJava\pom-default.xml
```

In the JSON, look for:

1. Coordinates `dev.learning:variant-lib:1.0.0`.
2. `apiElements` with usage `java-api`.
3. `runtimeElements` with usage `java-runtime`.
4. JVM version attributes compatible with Java 17.
5. Commons-lang3 under API dependencies.
6. Guava under runtime dependencies.
7. Sources/Javadoc variants if enabled.
8. Artifact `files`, names, and metadata actually generated by Gradle.

In the POM, verify the corresponding dependency scopes.

### 8.3. Excerpt of dependencies in the Maven POM

The XML snippet below is a **dependency section excerpt** corresponding to the lab, not a standalone POM file:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
        <scope>compile</scope>
    </dependency>
    <dependency>
        <groupId>com.google.guava</groupId>
        <artifactId>guava</artifactId>
        <version>33.3.0-jre</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Maven scopes still work for Maven consumers, but do not express all Gradle attributes or feature variants accurately.

### 8.4. Do not guess the `.module` file just by looking at the POM

The POM may contain compile/runtime dependencies without `org.gradle.jvm.version`, capabilities, or the full variant model. When you need to be certain the producer published Java 17 API/runtime variants, read the **actual `.module`** and test consumer resolution.

## 9. Commands to inspect producer and consumer variants

### 9.1. Producer outgoing variants

```bash
./gradlew :variant-lib:outgoingVariants --console=plain
```

This command is useful to inspect outgoing configurations with attributes/artifacts. It shows the producer model before publishing, but does not prove the repository received the exact `.module` file. **Verify both the producer model and the published files.**

### 9.2. Consumer compile/runtime graphs

```bash
./gradlew :consumer:dependencies --configuration compileClasspath
./gradlew :consumer:dependencies --configuration runtimeClasspath
./gradlew :consumer:dependencyInsight --dependency variant-lib --configuration runtimeClasspath
./gradlew :consumer:dependencyInsight --dependency guava --configuration runtimeClasspath
```

In the lab's minimal consumer:

- The compile classpath must contain `variant-lib` and commons-lang3 to import `Pair`.
- The runtime classpath needs `variant-lib`, commons-lang3, Guava, and Guava's required transitive dependencies.
- If Guava appears on the compile classpath, check whether another dependency or the consumer directly requested it; do not jump to blaming GMM immediately.

An additional Gradle task:

```bash
./gradlew :consumer:resolvableConfigurations --console=plain
```

can help observe consumer-side attributes/configurations in Gradle releases supporting this task.

### 9.3. `dependencyInsight` does not replace `outgoingVariants`

`outgoingVariants` answers: **which variants can the producer provide?**

`dependencies`/`dependencyInsight` answers: **which graph/versions did the consumer resolve in a specific configuration?**

To diagnose a variant mismatch, read both the producer's offerings and the consumer's requirements; looking at only one side lacks context.

## 10. Experiment using Maven POM only

Gradle can use the Maven POM to infer variants when not consuming GMM. To illustrate, in **a copy of the lab**, replace the local Maven repository in `settings.gradle.kts` with:

```kotlin
maven {
    url = uri(rootDir.resolve("build/lab-repo"))
    metadataSources {
        mavenPom()
        ignoreGradleMetadataRedirection()
    }
}
```

Place this inside `dependencyResolutionManagement.repositories`; **do not** paste a second Maven block with the same URL to avoid ambiguous behavior. `mavenPom()` enables the POM as a metadata source; `ignoreGradleMetadataRedirection()` prevents the marker from redirecting to GMM.

When running the consumer with a basic Java library, the result may look **very similar** to reading GMM because the Maven POM already has compile/runtime scopes. However, with feature variants, capabilities, JVM attributes, and rich constraints, GMM preserves semantics that a POM cannot convey.

**Forcing POM-only to bypass metadata errors in production is not recommended.** Fix the publication/repository properly; use this experiment solely to understand the difference.

## 11. Feature variants and capabilities

A library can provide optional functionality via **feature variants** or multiple implementations. Capabilities let Gradle recognize that a certain kind of functionality can be provided by one or more providers; in appropriate scenarios, capability conflicts can block two incompatible providers from appearing together in the graph.

Example scenarios:

- Standard library API.
- Optional JDBC support with different dependencies.
- A default implementation and an optimized implementation chosen by attributes/capabilities.
- Old/new modules that changed coordinates yet contain the same classes, requiring conflict detection.

Maven POMs do not fully describe capability semantics or many feature variants. A separate classifier JAR **does not automatically become a Gradle feature variant with the right attributes**. If optional features need selection via variant-aware resolution, you must carefully design the outgoing configuration, attributes, capability, and mapping.

### 11.1. Do not treat variant name as the selection key

Two variants with different names yet indistinguishable sets of attributes/capabilities can cause ambiguity. Conversely, a variant not named `apiElements` can still satisfy a `java-api` consumer if its attributes match.

When debugging, look for **requested attributes** and **producer attributes** in the error message rather than just renaming `runtimeElements` to avoid collisions.

## 12. Customizing variants when publishing

Gradle provides the `AdhocComponentWithVariants` API to add/adjust variants of a compatible component.

For example, to **omit the sources variant** in another project while still publishing Java API/runtime:

```kotlin
import org.gradle.api.component.AdhocComponentWithVariants

plugins {
    `java-library`
    `maven-publish`
}

java {
    withSourcesJar()
    withJavadocJar()
}

val javaComponent = components["java"] as AdhocComponentWithVariants

javaComponent.withVariantsFromConfiguration(
    configurations["sourcesElements"]
) {
    skip()
}
```

This is a **customization option**, not something to add to the section 7 lab. It assumes the Java component exists and a complete publication is configured. With `skip()`, sources variant information is excluded from the publication; IDEs/consumers needing sources may be affected.

Related APIs:

- `addVariantsFromConfiguration(...)`: adds an outgoing variant from a configuration.
- `withVariantsFromConfiguration(...)`: customizes a variant already added to the component.
- `mapToMavenScope("compile")`/`mapToMavenScope("runtime")`: maps dependency semantics to Maven scopes when needed.
- `mapToOptional()`: maps to Maven optional semantics.
- `skip()`: omits the variant from publication.

**Do not use these APIs as a default band-aid.** A wrong mapping can leave Maven consumers missing runtime dependencies or create subtle differences between Maven and Gradle.

### 12.1. Adding files manually does not create full metadata

If you simply add:

```kotlin
// Illustrative snippet; meaningful only when the documentation file actually exists.
artifact(file("docs/manual.pdf"))
```

to a publication, the file can be uploaded, but it will not automatically acquire variant attributes/dependencies like a software component Gradle can select by usage. For supplemental artifacts, a manual classifier can make sense; for features with their own dependencies, designing software component/variants is more appropriate.

## 13. Java Platform published via a different component

A Java platform is a different kind of component from a Java library. A `java-platform` project publishes constraints for consumers to import the platform:

```kotlin
plugins {
    `java-platform`
    `maven-publish`
}

group = "dev.learning"
version = "1.0.0"

dependencies {
    constraints {
        api("org.apache.commons:commons-lang3:3.14.0")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenPlatform") {
            from(components["javaPlatform"])
        }
    }
}
```

This is a **separate platform project**—do not paste it into the lab's `variant-lib`. Notice the `javaPlatform` component instead of `java`. A platform publishes version constraints, not a JAR containing `GreetingLibrary`.

When consuming a Maven BOM or a Gradle Java Platform, GMM and POM can describe constraints at different semantic levels. Do not treat `javaPlatform` and `java` components as interchangeable names.

## 14. Rich version constraints and version mapping

Gradle dependency constraints can use:

- `strictly("...")`: strict version constraint.
- `prefer("...")`: preferred version.
- `reject("...")`: unacceptable versions.
- Dependency constraints do not necessarily add a dependency to the graph on their own.
- Different variants can express different dependencies and constraints.

GMM preserves more of these semantics than a Maven POM. Translation to a POM is **lossy** in several cases; review warnings and test a Maven consumer if your product supports Maven.

### 14.1. Publish declared or resolved dependency versions?

Maven Publish supports version mapping, such as this snippet placed inside `MavenPublication`:

```kotlin
versionMapping {
    usage("java-api") {
        fromResolutionOf("runtimeClasspath")
    }
    usage("java-runtime") {
        fromResolutionResult()
    }
}
```

This is an **optional configuration** depending on release strategy, not something to add to every publication. It affects how Gradle writes dependency versions into published metadata/POM where applicable. If the project uses dependency locking and wants to publish tested versions, understand the resolution graph and lock state before configuring it.

Do not arbitrarily edit `.module` or `pom-default.xml` after generation to force versions; update the build model, republish under a controlled version, and test the consumer.

## 15. Important publishing tasks

With publication `mavenJava` and repository `LocalLab`:

| Task | Function |
| --- | --- |
| `generateMetadataFileForMavenJavaPublication` | Generates `module.json` |
| `generatePomFileForMavenJavaPublication` | Generates `pom-default.xml` |
| `publishMavenJavaPublicationToLocalLabRepository` | Publishes to `build/lab-repo` |
| `publishMavenJavaPublicationToMavenLocal` | Publishes to the user's local Maven repository |
| `publishToMavenLocal` | Aggregate publish of publications to Maven local |
| `publish` | Aggregate publish to configured repositories |
| `jar` | Builds the main JAR |
| `sourcesJar` | Builds the source artifact |
| `javadocJar` | Builds the Javadoc artifact |
| `outgoingVariants` | Inspects variants from the producer model |

`publish` **does not automatically mean publishing to Maven Central**. It only uses the repositories declared in `publishing.repositories`. In the lab, that is an internal file repository; there is no public upload.

### 15.1. A publish task is not a quality gate by itself

`:variant-lib:build` typically performs build/verification; `publish...` performs publication. A publication task does not by default guarantee that all unit/integration tests, compatibility checks, and security reviews have passed.

In CI, design:

```text
Producer unit tests + static checks
         |
         v
Generate POM + GMM
         |
         v
Validate coordinates/variants/dependencies
         |
         v
Publish staging repository
         |
         v
Consumer integration test from staging
         |
         v
Promote immutable release
```

Do not upload artifacts to a production repository without testing the exact **published artifacts and metadata**.

## 16. Common errors and how to handle them

| Symptom | Typical cause | How to investigate/fix |
| --- | --- | --- |
| `Could not find dev.learning:variant-lib:1.0.0` | Not published, wrong URL/coordinates, or root build/repo was cleaned | Publish first, check Maven repository path |
| JAR/POM present but `.module` missing | Publication did not come from component, metadata omitted, or repo blocks extension | Check `generateMetadataFile...` and repository |
| POM has marker but Gradle does not read GMM | Proxy 403/404, `.module` file blocked, or `metadataSources` config | Check marker, repo server, and `metadataSources` |
| Gradle reads only POM despite valid GMM | Marker missing or POM-only configured | Check repository metadata configuration |
| `No matching variant` | Consumer and producer have incompatible attributes | Inspect usage/category/JVM version on both sides |
| `Cannot choose between variants` | Ambiguous attributes/capabilities | Inspect outgoing variants and consumer requirements |
| Consumer compile missing `Pair` | Commons-lang3 declared `implementation` despite public API needing it | Move to `api` and publish a new version |
| Consumer runtime missing Guava `CharMatcher` | Guava dependency missing from runtime graph | Check `implementation`, `runtimeElements` |
| `UnsupportedClassVersionError` | Incompatible bytecode/JVM baseline | Fix compiler target or runtime, test thoroughly |
| Sources/Javadoc missing | `withSourcesJar`/`withJavadocJar` not enabled or variant skipped | Check publication and actual artifacts |
| Maven consumer differs from Gradle consumer | Maven POM has fewer semantics than GMM | Check scopes, optional dependencies, feature design |
| `components["java"]` missing | Java/Java Library plugin not applied | Check `plugins` and right project |
| `components["javaPlatform"]` missing | `java-platform` not applied | Use the right component type |
| `publishMavenJavaPublicationToLocalLabRepository` missing | Different publication/repository name or plugin | Run `tasks --all` on the producer |
| POM reports warnings when publishing variants | Semantics cannot transfer fully to Maven | Review warnings, do not merely suppress |
| Local consumer passes but CI fails | CI hasn't published or different repository path | Publish -> consume in the right order |
| Repository cache serves stale version | Overwrote same coordinates, proxy caching | Release a new version, check repository |
| Gradle project dependency test passes but published consumer fails | Publication differs from project outgoing model | Test consumer through the repository |
| Library JAR has wrong dependency at runtime | Artifact/POM/GMM inconsistent | Check `.module` + POM + `runtimeClasspath` |
| `clean` removes test repo | Repo is under root `build/` | Re-publish before running consumer |

### 16.1. Diagnostic commands in exact order

```bash
./gradlew :variant-lib:tasks --all
./gradlew :variant-lib:outgoingVariants
./gradlew :variant-lib:generateMetadataFileForMavenJavaPublication
./gradlew :variant-lib:generatePomFileForMavenJavaPublication
./gradlew :variant-lib:publishMavenJavaPublicationToLocalLabRepository
./gradlew :consumer:dependencies --configuration compileClasspath
./gradlew :consumer:dependencies --configuration runtimeClasspath
./gradlew :consumer:dependencyInsight --dependency guava --configuration runtimeClasspath
./gradlew :consumer:test :consumer:run --console=plain
```

Inspect **metadata in the published repository**, not just the `outgoingVariants` task. If the producer generated valid JSON yet the remote repository is missing the file, the issue lies in publishing/proxying rather than the Java source itself.

## 17. Ensuring publication reliability and immutability

A trustworthy release additionally requires:

1. **Clear coordinates:** group/module/version follow naming conventions and never overwrite prior releases.
2. **Artifact integrity:** checksums and signatures/verification per policy.
3. **Accurate metadata:** POM and GMM reflect actual dependencies, variants, and compatibility.
4. **Source/Javadoc:** artifacts contain proper contents if promised.
5. **Dependency versions:** tested and governed by a policy for dynamic/rich versions.
6. **JVM compatibility:** metadata targets match bytecode, APIs, and runtime dependencies.
7. **Producer tests:** compile/test/static checks on supported toolchains.
8. **Consumer tests:** compile/run against the **published** artifact.
9. **Repository policy:** restricted publish permissions, preventing version overwrites and token leaks in logs.
10. **Release immutability:** never publish different bytes under the same release coordinates.

GMM containing checksum/file metadata does not replace dependency verification or verified signatures. Valid POM XML does not prove Java API compatibility. Reliability requires combining model metadata, artifact bytes, repository controls, and consumer tests.

### 17.1. Never patch an old release in place

If you publish `1.0.0` and then discover `api`/`implementation` was wrong, editing the JSON/POM/JAR and re-uploading over the same coordinates can leave caches and consumers with mismatched metadata versions. In production, you generally must publish a **new version** after fixing and testing, following release policy.

The lab uses a temporary repository under `build/` for learning. Do not carry the habit of overwriting in the lab into Maven Central or shared artifact repositories.

### 17.2. Securing credentials and metadata

Do not put passwords/tokens into POM `description`, generated resources, or Gradle metadata. Repository credentials for publishing must be supplied via an appropriate secret management/credentials mechanism with least privilege. Never print `System.getenv()` or a `gradle.properties` containing real credentials into debug reports.

## 18. Pull Request review checklist for publishing changes

Before merging changes involving `maven-publish`, answer:

1. Which software component is being published: `java`, `javaPlatform`, or a custom component?
2. Are the publication name and repository name appropriate?
3. Did `groupId`/`artifactId`/`version` change unintentionally?
4. Was an API dependency accidentally moved to `implementation`?
5. Are runtime dependencies completely published?
6. Does the `.module` file still contain the right variants/attributes?
7. Does the Maven POM still have the right scopes and marker?
8. Does the Java baseline in metadata match the actual bytecode?
9. Are documentation variants published as promised?
10. Are any extra artifacts attached "out of context" that consumers cannot select?
11. If feature variants exist, have capabilities/matching rules been tested?
12. Are there warnings from Maven mapping losing semantics?
13. Does a Gradle consumer reading from the published repository compile/run/test successfully?
14. If Maven consumers are supported, has Maven POM behavior been tested?
15. Have repository permissions, provenance, and version immutability been reviewed?

**A QA-passing publish must be judged from the consumer's perspective**, not merely by the exit code of the `publish` task.

## 19. Practice exercises

**Exercise A — locating metadata.** Set up the section 7 lab and publish the producer. Locate `variant-lib-1.0.0.pom`, `variant-lib-1.0.0.module`, and the JARs. Explain why a JAR alone cannot convey the variant contract.

**Exercise B — reading outgoing variants.** Run `:variant-lib:outgoingVariants`. Note `apiElements`, `runtimeElements`, `sourcesElements`, and `javadocElements`. Which attributes express usage, category, and JVM baseline?

**Exercise C — consumer via Maven repository.** Run `:consumer:run` after publishing and confirm stdout `Hello, gradle!`. Why is `implementation("dev.learning:variant-lib:1.0.0")` different from testing via `project(":variant-lib")`?

**Exercise D — API and implementation.** Inspect the consumer's `compileClasspath`/`runtimeClasspath`. Where do commons-lang3 and Guava appear? Relate this to `Pair` in the public signature and `CharMatcher` in the implementation.

**Exercise E — mispublishing an API dependency.** In a copy, change commons-lang3 from `api` to `implementation`, publish a new version, and try compiling the consumer. Why does a public signature using `Pair` cause the consumer to miss the type?

**Exercise F — inspecting the POM.** Read `pom-default.xml` and find compile/runtime scopes and the Gradle metadata marker. Which variant details cannot be fully expressed via the POM?

**Exercise G — POM-only experiment.** Configure the local repository with `mavenPom(); ignoreGradleMetadataRedirection()`. Compare the graph with the GMM run. Why can a simple Java library still run similarly?

**Exercise H — JVM version mismatch.** Switch the consumer to a Java 11 baseline while keeping the producer at Java 17. Observe the variant mismatch, then explain the real fix without falsifying attributes.

**Exercise I — sources variant.** Remove `withSourcesJar()` in a new experimental producer version. Publish and check which files/metadata disappear. How are IDEs needing source attachments affected?

**Exercise J — platform.** Create a `java-platform` project publishing a commons-lang3 constraint. Why must the publication use `components["javaPlatform"]` instead of `components["java"]`?

**Exercise K — custom capability.** Design a scenario where two providers publish the same capability. Explain how Gradle resolves the conflict under the capability model and why Maven POMs do not fully preserve this.

**Exercise L — CI gate.** Build a workflow: unit tests -> generate POM/GMM -> validate metadata -> publish staging -> run consumer test -> promotion. Which failure cases must the gate block?

**Exercise M — immutable version.** If `1.0.0` metadata is wrong, why publish a new version instead of overwriting `1.0.0`'s POM/`.module` on a shared repository?

### Self-check questions

1. What is GMM, and what is its typical file extension?
2. Where is the `.module` file generated in a Gradle publication?
3. How do GMM and Maven POM differ in their variant models?
4. How does `SoftwareComponent` differ from `Artifact`?
5. Why is `from(components["java"])` better than just attaching a JAR?
6. Which dependencies differ between `apiElements` and `runtimeElements`?
7. Why should a library returning `Pair` in its public API declare commons-lang3 via `api`?
8. When does a consumer need Guava if it is an `implementation` dependency?
9. What does `org.gradle.usage=java-api` tell the resolver?
10. How does `org.gradle.jvm.version=17` affect a Java 11 consumer?
11. Is variant name the sole criterion Gradle uses for selection?
12. Does `withSourcesJar()` turn sources into runtime dependencies?
13. What role does the Maven POM marker `published-with-gradle-metadata` play?
14. Why can losing the `.module` file in a repository proxy change consumer behavior?
15. When must Gradle infer variants from the Maven POM?
16. What can capabilities express that Maven scopes cannot express fully?
17. How does `components["javaPlatform"]` differ from `components["java"]`?
18. Must `versionMapping` be enabled by default for every Java library?
19. Which command inspects a producer's outgoing variants?
20. Which commands inspect the consumer's compile/runtime dependency graphs?
21. Why is `publishToMavenLocal` different from publishing to `build/lab-repo`?
22. Why is a published consumer test more important than merely running the producer's `build`?
23. When metadata/POM is inconsistent, what parts must maintainers check?
24. Why can republishing under the same coordinates cause cache/reproducibility errors?
25. Does GMM replace artifact checksum/signature verification?

**Official documentation:**
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html)
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html)
- [Gradle — Customizing Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html)
- [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html)

**Remember:** **The JAR carries executable code, the POM carries the Maven contract, and `.module` carries a richer variant-aware contract.** Publish from the proper component, declare `api`/`implementation` according to the actual public API and runtime, inspect the `.module`/POM files in the repository, and verify with a **consumer reading the published artifact**. Accurate metadata is part of release quality, not an afterthought once building the JAR succeeds.
