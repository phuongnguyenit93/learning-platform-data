# Feature Variants and Publishing Optional Features in Gradle

## 1. The Problem: A Library Has Multiple Features, Yet Not Everyone Needs All of Them

Suppose you develop a Java library named `library` containing a core API and an optional `jsonSupport` extension. Application A only needs the core API; Application B wants to enable JSON support along with its own dependencies. If you lump every class and dependency into `main`, users who do not need JSON still pull in all the extra libraries. If you split everything completely into many independent modules, builds and publishing sometimes become more complex than necessary.

**Gradle feature variants** solve this case: a single **Java library component** can publish **multiple feature variants** with dedicated source sets, artifacts, dependency graphs, and **capabilities**. Consumers request the feature by capability to pull only the parts they need.

Lesson objectives:

- Understand **component**, **variant**, **attribute**, **capability**, and how a feature variant differs from a Maven optional dependency.
- Create a feature using `java { registerFeature("jsonSupport") { usingSourceSet(...) } }` in `build.gradle.kts`.
- Use configurations like `jsonSupportApi`, `jsonSupportImplementation`, and `jsonSupportRuntimeOnly` properly.
- Let consumers select both the **main library** and the **optional feature** via `requireCapability(...)`.
- Distinguish a runtime-only feature from a feature whose API is imported directly in consumer source code.
- Publish with `maven-publish`/`ivy-publish`, understanding why **Gradle Module Metadata (`.module`)** preserves the full feature model while **Maven POM** represents only part of it.
- Inspect variants/capabilities/artifacts and troubleshoot `No matching variant`, missing capabilities, capability conflicts, missing feature JARs, and transitive dependencies.
- Design reproducible optional features and test them both within the same build and from external consumer builds.

Examples use **Gradle Kotlin DSL**, JDK 17+, and Gradle Wrapper. To remain independent of the internet, the primary example uses **standard Java with no external libraries downloaded**; a separate example shows how to attach Jackson when real JSON serialization is needed.

## 2. Five Core Concepts

| Concept | Example | Meaning |
| --- | --- | --- |
| **Component** | `org.example:library:1.0` | A library/software unit identified as a module or project component. |
| **Variant** | `apiElements`, `runtimeElements`, `jsonSupportApiElements`, `jsonSupportRuntimeElements` | A way a component provides API/runtime/artifacts/dependencies for different consumption needs. |
| **Attribute** | `org.gradle.usage=java-api` or `java-runtime` | Characteristic helping Gradle match a variant to a consumer. |
| **Capability** | `org.example:library-json-support:1.0` | Functionality/feature provided by a variant; consumers can request a specific capability. |
| **Artifact** | Main JAR, feature JAR with classifier | Physical file delivered by Gradle after variant selection. |

A feature is not merely a JAR with a classifier. **A feature variant encompasses the requested capability, dependency graph, attributes, and artifact.** If you merely attach `artifact(extraJar)` to a Maven publication, Gradle may publish that file **without feature metadata** for consumers to select properly by capability.

API and runtime variants of a feature also differ from **two versions of a library**: `jsonSupportApiElements` and `jsonSupportRuntimeElements` represent different usage contexts of the **same feature**, not two independent versions.

### Two questions Gradle must answer

1. **Which feature does the consumer need?** Capability clarifies that: default main or `library-json-support`.
2. **How does the consumer need to use that feature?** Attributes such as `java-api`/`java-runtime` choose the right API or runtime variant.

Capabilities **do not replace** attributes; attributes **do not automatically mean** "enable the JSON feature." Both mechanisms collaborate in variant-aware dependency resolution.

## 3. Default Capability and Feature Capability

Every Gradle module/component normally has a **default capability** matching its main GAV coordinates:

~~~text
Main component:
  group    = org.example
  module   = library
  version  = 1.0

Main capability:
  org.example:library:1.0
~~~

When declaring:

~~~kotlin
java {
    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
    }
}
~~~

Gradle by convention generates a capability for the feature:

~~~text
Feature name:       jsonSupport
Kebab-case name:    json-support
Feature capability: org.example:library-json-support:1.0
~~~

**Conditions for this example:** the producing project must have `group = "org.example"`, `version = "1.0"`, and project name `library`. If the project name, group, version, or explicit capability changes, the coordinates change accordingly.

Gradle forms the default capability name for a feature as **group : project/module-name + "-" + kebab-case-feature-name : version**. Do not confuse `jsonSupport` in the source set name with `json-support` in the capability name.

Consumers can request:

~~~kotlin
implementation(project(":library")) {
    capabilities {
        requireCapability("org.example:library-json-support")
    }
}
~~~

Here `requireCapability` accepts `group:name` notation without a version; Gradle matches the corresponding capability from the selected producer. This is a stable API suitable for training examples. Newer Gradle versions also offer `requireFeature("jsonSupport")` on the capabilities handler, though it is marked **incubating** in Gradle documentation, so this lesson uses `requireCapability` for compatibility and explicit name control.

## 4. Registering a Feature with the Java Library Plugin

Feature variants via `java.registerFeature` are **supported by the Java plugins**; do not assume the exact same API applies to native/Android or custom plugins. Common configuration:

~~~kotlin
plugins {
    `java-library`
}

group = "org.example"
version = "1.0"

java {
    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
    }
}
~~~

Above, `java-library` must be wrapped in **Kotlin backticks**. The plugin provides the `java` extension. `registerFeature` adds the new feature to the Java component model. `usingSourceSet` associates a **dedicated source set** for the feature's code and resources.

### Why is a separate source set needed?

A source set defines source files, resources, compile classpath, runtime classpath, and associated tasks. By default:

~~~text
src/main/java/                 core code
src/main/resources/            core resources

src/jsonSupport/java/          optional code
src/jsonSupport/resources/     optional resources
~~~

These are the **default paths tied to a source set named `jsonSupport`**. You can configure custom directories via `sourceSets { ... }` if needed, but keep main and feature separated when starting out.

Gradle automatically creates additional configurations for the feature, such as:

| Configuration | Role |
| --- | --- |
| `jsonSupportApi` | Libraries used in the feature's public API. |
| `jsonSupportImplementation` | Libraries serving only internal implementation details of the feature. |
| `jsonSupportCompileOnly` | Needed only when compiling the feature; not exposed automatically at runtime. |
| `jsonSupportRuntimeOnly` | Needed only at runtime for the feature. |
| `jsonSupportApiElements` | Outgoing API variant for consumers compiling against the feature. |
| `jsonSupportRuntimeElements` | Outgoing runtime variant for consumers executing the feature. |

Do not put all feature dependencies into **main**'s `implementation` if you want the feature to remain truly optional. If a JSON library is only needed for `jsonSupport`, declare it in `jsonSupportImplementation`/`jsonSupportApi`. Example with Jackson:

~~~kotlin
dependencies {
    "jsonSupportImplementation"(
        "com.fasterxml.jackson.core:jackson-databind:2.17.2"
    )
}
~~~

This is a **configuration snippet using an external dependency**, not part of the offline example below. Choose a Jackson version matching your JDK and update policy; the example does not assert `2.17.2` is the latest version. If the feature's public API exposes Jackson types, consider `jsonSupportApi` instead of `jsonSupportImplementation`, because consumers will need those types on their compile classpath.

### Do not use the `main` source set as a feature

Some older setups tried:

~~~kotlin
java {
    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets["main"])
    }
}
~~~

This is an **anti-pattern**. Gradle documentation advises **not using the `main` source set when registering a feature**, as that behavior is slated for deprecation in future releases. It also blurs the boundary between core and optional code and produces confusing published JARs. Use a dedicated source set or split into an independent module.

## 5. Complete Example: One Java Library and One Consumer Application

This lab **needs no external downloads**. We create:

- `:library` containing core API `CoreApi` and optional feature class `JsonFeature` in a separate source set.
- `:app` always using the main library, and **optionally** adding the runtime feature via `requireCapability`.
- App detects the feature using reflection so the program **still compiles when the feature is absent**. Reflection is used in this demo only to demonstrate runtime opt-in; production code should use clean interfaces/service providers or compile-time feature APIs when required.

### 5.1. Directory layout

~~~text
feature-variant-lab/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── library/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/example/library/CoreApi.java
│       └── jsonSupport/java/example/library/json/JsonFeature.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/example/app/App.java
~~~

Java files must keep their exact packages and paths. The Gradle Wrapper must work with JDK 17 or higher; if your current Gradle/JDK does not support this setup, check the Gradle compatibility matrix.

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "feature-variant-lab"

include("library", "app")
~~~

### 5.2. Producer: `library/build.gradle.kts`

This is the **complete file** for the library, including the publishing section used in section 10:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "org.example"
version = "1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }

    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "demo"
            url = uri(layout.buildDirectory.dir("published-repo"))
        }
    }
}
~~~

Why:

1. `java-library` creates the Java component model along with API/runtime variants.
2. `group`, `version`, and project name `library` determine the main GAV and convention-based feature capability.
3. `registerFeature("jsonSupport")` creates the extra source set and feature variants when `usingSourceSet` is declared.
4. Gradle creates the feature's `Jar` task and includes the feature artifact in the Java component publication (per the Java Library plugin).
5. `maven-publish` with `from(components["java"])` creates a publication from the **Java component**. This preserves the variant model properly compared to manually publishing an extra JAR with `artifact(...)`.
6. Repository `demo` points to `library/build/published-repo` for testing—it is **not** a shared central repository or Maven Central.

No `repositories { mavenCentral() }` is needed in the library for this example because there are no external dependencies. If you add Jackson under `jsonSupportImplementation`, add an appropriate dependency repository for resolving libraries during the build.

### 5.3. Main library source

`library/src/main/java/example/library/CoreApi.java`:

~~~java
package example.library;

public final class CoreApi {
    private CoreApi() {
    }

    public static String status() {
        return "core-ready";
    }
}
~~~

`CoreApi` is completely independent of JSON code. Consumers requesting only the main capability receive this core API.

### 5.4. Optional feature source

`library/src/jsonSupport/java/example/library/json/JsonFeature.java`:

~~~java
package example.library.json;

public final class JsonFeature {
    private JsonFeature() {
    }

    public static String status() {
        return "json-ready";
    }
}
~~~

In this example, `JsonFeature` uses pure JDK to demonstrate independent distribution; it is **not a real JSON serializer**. For real JSON handling, pull a tested library (like Jackson) via `jsonSupportImplementation` and place corresponding code in this source set.

A separate feature source set may have a different compile classpath from `main`. **Do not assume `main` classes are automatically on every custom source set's compile classpath**; this demo keeps `JsonFeature` independent of `CoreApi`. If a feature needs to import classes from `main`, configure classpath/dependencies between source sets or design source ownership properly.

### 5.5. Consumer: `app/build.gradle.kts`

This is a **complete standalone file**. The main library is always used; the feature is added as an optional runtime dependency:

~~~kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("example.app.App")
}

dependencies {
    // Main capability of :library.
    implementation(project(":library"))

    // Optional feature capability of the same :library.
    runtimeOnly(project(":library")) {
        capabilities {
            requireCapability("org.example:library-json-support")
        }
    }
}
~~~

Because main and feature provide **different capabilities**, the consumer can request both from the same component using **two dependency declarations**. `runtimeOnly` fits because `App` does not import `JsonFeature` at compile time; it only checks whether the feature is present at runtime.

**Do not delete the main dependency thinking the feature replaces the whole main library:** here `App` imports `CoreApi`, so the main dependency must stay. Depending on how a feature is designed, it may have its own dependencies; never assume every feature artifact bundles all main classes.

### 5.6. Consumer Java source

`app/src/main/java/example/app/App.java`:

~~~java
package example.app;

import example.library.CoreApi;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws Exception {
        System.out.println("MAIN=" + CoreApi.status());

        try {
            Class<?> feature = Class.forName(
                "example.library.json.JsonFeature"
            );

            Object result = feature.getMethod("status").invoke(null);
            System.out.println("FEATURE=" + result);
        } catch (ClassNotFoundException ignored) {
            System.out.println("FEATURE=absent");
        }
    }
}
~~~

This code uses Java Reflection to **avoid importing `JsonFeature` at compile time**. It prints the main status, then attempts to find the feature class at runtime. If absent, it prints absent; if present and the method runs, it prints the returned value.

In real applications, avoid using reflection as a "plugin mechanism" at scale: consider `ServiceLoader`, stable API interfaces, DI, or a clear integration module. The demo merely proves the runtime classpath difference when a consumer requests the capability.

### 5.7. Running with the feature enabled

From the root, with `runtimeOnly(project(":library")) { capabilities { ... } }` intact:

~~~bash
./gradlew --version
./gradlew -q :app:run
~~~

Stdout **printed by `main`** is:

~~~text
MAIN=core-ready
FEATURE=json-ready
~~~

Gradle output outside `main`'s stdout can vary by version/toolchain/daemon; the two lines above are the Java logic output when the build succeeds.

### 5.8. Running with the feature disabled

To verify opt-in, **just for this test** temporarily remove this **entire block** from `app/build.gradle.kts`:

~~~kotlin
runtimeOnly(project(":library")) {
    capabilities {
        requireCapability("org.example:library-json-support")
    }
}
~~~

Keep `implementation(project(":library"))`. Re-run:

~~~bash
./gradlew -q :app:run
~~~

Stdout of `main`:

~~~text
MAIN=core-ready
FEATURE=absent
~~~

This proves the main consumer **does not pull in the feature at runtime** unless it requests the capability. The Java code was written to tolerate absence; if it directly imported/accessed `JsonFeature` at compile time, removing the feature dependency would cause **compilation to fail**, not print absent.

**Do not try to put both the "enabled" and "disabled" snippets into the same script:** they represent two different configuration states to test.

## 6. When a Consumer Needs to Compile Directly Against the Feature's API

If the consumer wants to use:

~~~java
import example.library.json.JsonFeature;
~~~

then `JsonFeature` must be on **`compileClasspath`**, not just `runtimeClasspath`. In that case, use:

~~~kotlin
dependencies {
    implementation(project(":library"))

    implementation(project(":library")) {
        capabilities {
            requireCapability("org.example:library-json-support")
        }
    }
}
~~~

This is an **alternative to the `dependencies` block in section 5.5**; do not add identical feature declarations to both `implementation` and `runtimeOnly` simultaneously unless deliberate.

With that configuration, Java code can call:

~~~java
System.out.println(JsonFeature.status());
~~~

Placed in a Java class with the corresponding import and `main` method, stdout is `json-ready`. This is an **illustrative snippet**, not a replacement for the full `App.java` in section 5.6.

**Distinguish:** `implementation(feature)` is needed when compiled code references the feature API; `runtimeOnly(feature)` is needed when the feature is loaded/used only at runtime (plugins/service providers/reflection). If the feature has external API dependencies, declare them in `jsonSupportApi` so consumer compilation receives those dependency types; if used only internally, `jsonSupportImplementation` is more appropriate.

## 7. Feature Dependencies Must Be Declared on the Right Scope

Example producer with a feature named `jsonSupport`:

~~~kotlin
dependencies {
    // Example when actually adding a JSON library (requires mavenCentral or another repo).
    "jsonSupportImplementation"(
        "com.fasterxml.jackson.core:jackson-databind:2.17.2"
    )
}
~~~

This is a **separate build script snippet**, not part of the offline demo. When consumers do not request the feature, Jackson **is not pulled in** by the main capability. When consumers request the feature at runtime, the runtime variant's dependencies are included in the graph so the feature can run.

Scope choices:

| Scope | When to use? | What does the consumer receive? |
| --- | --- | --- |
| `jsonSupportApi` | Public methods/fields of the feature expose types from the dependency. | Dependency may be needed on compile classpath when consumer selects feature API. |
| `jsonSupportImplementation` | JSON engine used only inside the feature implementation. | Joins the feature's runtime graph; not automatically exposed on consumer's compile API. |
| `jsonSupportRuntimeOnly` | Provider/engine loaded only at runtime. | Selected when consumer takes the feature's runtime variant. |
| `jsonSupportCompileOnly` | Classes needed only to compile the feature; runtime supplied elsewhere. | Not automatically added to consumer runtime; requires clear contract. |

Example configuration with separate API and implementation dependencies (**illustrative** coordinates; use only if the library/version actually exists in a repository):

~~~kotlin
dependencies {
    "jsonSupportApi"("com.fasterxml.jackson.core:jackson-core:2.17.2")
    "jsonSupportImplementation"(
        "com.fasterxml.jackson.core:jackson-databind:2.17.2"
    )
}
~~~

Do not move these lines into **main**'s `api`/`implementation` just to silence unresolved compiler errors: doing so destroys the JSON feature's optionality. Fix the feature source set and dependency scope properly instead.

**Note:** when exposing public types from main in the feature API or vice versa, design clear source/classpath boundaries and avoid circular dependencies between the feature and main. Feature variants do not turn poorly structured Java code into clean modularity on their own.

## 8. Feature Artifacts and Outgoing Variants

When calling `registerFeature("jsonSupport")`, the Java plugins automatically create feature-related tasks and configurations, giving Gradle outgoing variants such as:

~~~text
Main:
  apiElements
  runtimeElements
  -> capability org.example:library:1.0

Feature:
  jsonSupportApiElements
  jsonSupportRuntimeElements
  -> capability org.example:library-json-support:1.0
~~~

This is a **conceptual model**, not full `outgoingVariants` output. A feature typically gets its own JAR with a **classifier derived from the feature name**; exact filenames can be influenced by base name, version, and plugin conventions/settings.

Inspect the producer:

~~~bash
./gradlew :library:outgoingVariants
./gradlew :library:outgoingVariants --all
./gradlew :library:tasks --all
./gradlew :library:assemble
~~~

The `outgoingVariants` task shows which capabilities, attributes, and artifacts each variant provides. In modern Gradle, `--all` also displays legacy or attributeless configurations that may be hidden in the default report. You do not need to dump the entire graph just to inspect the feature; look for entries starting with `jsonSupport`.

To inspect a specific variant if your Gradle version supports it:

~~~bash
./gradlew :library:outgoingVariants --variant jsonSupportRuntimeElements
~~~

You should see the feature capability and corresponding artifact path, not merely a JAR attached to a publication "out of context."

### API vs. runtime variant

A Java consumer selects `java-api` on `compileClasspath` and `java-runtime` on `runtimeClasspath`. When it requests capability `library-json-support`, Gradle picks the **feature** variant matching the resolving configuration's attributes. Do not force users to hardcode `jsonSupportRuntimeElements` as a string arbitrarily: letting Gradle match by attributes and capabilities reduces coupling to producer internals.

### Do not publish an "extra JAR" without a feature model

Doing only:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            // artifact(someJar) only attaches an extra file; it does not create
            // a feature capability or dependency metadata for that file.
        }
    }
}
~~~

is a **contrasting snippet**. `artifact(...)` alone provides no outgoing feature API/runtime variants, dependency graph, or capability. If the goal is an optional capability that Gradle consumers can request, use `registerFeature` and publish `components["java"]`.

## 9. Custom Capabilities and Exclusivity Rules

Gradle allows customizing capabilities via:

~~~kotlin
java {
    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
        capability("org.example", "library-json-support", "1.0")
    }
}
~~~

This is an **alternative to the feature declaration in section 5**; do not register the same name twice. Calling `capability(group, name, version)` **replaces the default capability generated by `registerFeature`**, so you must declare it again if you still want the convention-based capability.

For example, to add **an extra capability** while **keeping the convention capability**:

~~~kotlin
java {
    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
        capability("org.example", "library-json-support", "1.0")
        capability("org.example", "json-writer", "1.0")
    }
}
~~~

If you omit the `library-json-support` line, consumers calling `requireCapability("org.example:library-json-support")` will fail to find that capability. Do not invent new capability names and forget to update all consumers.

### Capabilities as a guard against two incompatible implementations

Suppose a library has two mutually exclusive features: `mysqlSupport` and `postgresSupport`. Each feature has its own capability for consumers to request, **and** both declare a shared capability `org.example:library-db-driver:1.0`. If both are pulled into the same graph, Gradle reports a **capability conflict** because two distinct feature variants both claim to provide an exclusive ability.

**Illustrative producer pattern**, assuming corresponding source sets exist:

~~~kotlin
java {
    registerFeature("mysqlSupport") {
        usingSourceSet(sourceSets.create("mysqlSupport"))
        capability("org.example", "library-mysql-support", "1.0")
        capability("org.example", "library-db-driver", "1.0")
    }
    registerFeature("postgresSupport") {
        usingSourceSet(sourceSets.create("postgresSupport"))
        capability("org.example", "library-postgres-support", "1.0")
        capability("org.example", "library-db-driver", "1.0")
    }
}
~~~

This is an **illustrative design**, not a complete file with DB code. Because `capability(...)` replaces the default, we declare both the specific capability **and** the shared capability. Consumers requesting both hit a conflict instead of silently loading two competing DB drivers. When an application needs one implementation, choose one feature clearly; do not add a resolution rule to "smooth over" the conflict without confirming actual business requirements.

**Distinguish two different things:** main `apiElements` and main `runtimeElements` share a capability because they represent **different usages**, so in any single configuration Gradle selects the valid variant via attributes. Two features providing **the same exclusive capability** represent true competition. Do not manufacture capability conflicts for packages an application legitimately needs together.

## 10. Publishing Features with `maven-publish`

The `library/build.gradle.kts` example in section 5 already contained:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "org.example"
version = "1.0"

java {
    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "demo"
            url = uri(layout.buildDirectory.dir("published-repo"))
        }
    }
}
~~~

This is an **alternative minimal publishing configuration** focused solely on publishing (section 5 also includes toolchain config); avoid pasting both blocks into the same file.

With `maven-publish` (or `ivy-publish`), Gradle can publish additional feature variants of the Java component. In a Maven repository, the publication can contain:

- The library's main JAR.
- The JAR corresponding to `jsonSupport` (usually with a classifier).
- Maven POM for the main module.
- **Gradle Module Metadata** (`.module`) describing variants, capabilities, dependencies, and artifact mapping.

Run:

~~~bash
./gradlew :library:generatePomFileForMavenJavaPublication
./gradlew :library:generateMetadataFileForMavenJavaPublication
./gradlew :library:publishMavenJavaPublicationToDemoRepository
~~~

The last task name is derived from publication `mavenJava` and repository `demo`; check `./gradlew :library:tasks --all` if your project uses different names. The repository in this lab lives under `library/build/published-repo` and is wiped by `clean`; it is a test location, **not a stable release repository**.

Example layout in a Maven repository (exact classifier/paths determined by Gradle):

~~~text
library/build/published-repo/
└── org/example/library/1.0/
    ├── library-1.0.jar
    ├── library-1.0.pom
    ├── library-1.0.module
    └── library-1.0-<feature-classifier>.jar
~~~

**Note:** in this diagram, the angle-bracketed part of the filename is an **explanatory placeholder**, not a literal artifact name to copy into a build. Check actual files after publishing or inspect `outgoingVariants`.

### Why `from(components["java"])`?

That is how you publish the **software component** configured by the Java Library plugin, including feature variants. If you publish an arbitrary file using `artifact(...)` without the Java component, the publication can lack metadata telling which variants provide which capabilities and which dependencies belong only to the feature, leaving consumers unable to select the feature through Gradle's model.

### Feature Sources/Javadoc

If you want to publish separate sources and documentation for the feature:

~~~kotlin
java {
    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
        withSourcesJar()
        withJavadocJar()
    }
}
~~~

This is an **alternative to the `registerFeature` block**; do not register the feature twice. Gradle adds the corresponding source and Javadoc artifacts/variants per the Java feature API. Do not mistake a `sources` classifier for a binary feature JAR; they serve different purposes.

## 11. Gradle Module Metadata vs. Maven POM and Ivy Metadata

This is an especially important part of **"publishing optional features."**

### With Gradle Module Metadata

Gradle `.module` files can describe feature variants **completely**:

- Main capability vs. `jsonSupport` capability.
- API/runtime attributes and artifacts for each feature.
- Feature dependencies separated from main dependencies.
- Rich constraints/variants/capabilities supplied by the publisher.
- Gradle consumers can use `requireCapability(...)` to pull only the extension.

When `maven-publish` creates a standard Gradle publication, `.module` is published alongside the POM. Gradle consumers read this metadata to reconstruct the full variant-aware graph.

### With Maven POM

Maven POM **has no native concept equivalent to Gradle feature variants/capabilities**. When Gradle maps the publication:

- Feature artifacts are uploaded as **artifacts with classifiers**.
- Feature dependencies can be represented as **Maven optional dependencies**.
- The POM does not express capabilities or full API/runtime feature variants. Maven consumers cannot write `requireCapability`; they must configure classifiers and dependencies using Maven conventions to use the optional part.

Because Maven optional dependencies do not propagate transitively to downstream consumers, seeing `<optional>true</optional>` alone does not guarantee a Maven consumer receives the right feature binary and all of its runtime dependencies. **Do not promise identical behavior between Gradle and Maven when available metadata differs.**

### With Ivy metadata

Ivy has configurations and can represent some feature setups as secondary configurations. However, Ivy metadata **does not fully preserve Gradle capabilities**; consumers must select the corresponding configuration rather than using Gradle capabilities as shown above. Some dependency mappings may be lost or non-equivalent during publishing. Verify with real consumers.

| Information | Gradle `.module` | Maven `pom.xml` | Ivy `ivy.xml` |
| --- | --- | --- | --- |
| Main artifact | Yes | Yes | Yes |
| Feature artifact | Yes, attached to variant | Can upload with classifier | Can upload |
| Feature dependency graph | Preserved per variant | Mapped to optional dependencies; variant semantics lost | Mapped via configurations; not fully equivalent |
| Feature's own capability | **Yes** | **No** | **No** |
| Consumer selects feature via `requireCapability` | **Yes**, with proper metadata | Not from POM alone | Not like Gradle metadata |
| Rich version/attribute semantics | Richer support | Limited/lossy | Limited/lossy |

**Do not disable Gradle Module Metadata just to silence compatibility warnings.** Those warnings often signal that Maven/Ivy cannot represent certain features or constraints. If you genuinely must support Maven consumers, document classifiers and dependencies explicitly and run integration tests with a Maven consumer instead of ignoring warnings.

## 12. External Consumers: Require Real Published Metadata

A multi-project Gradle build using `implementation(project(":library"))` can consume features without **publishing artifacts first**. Gradle sees the producer's Java component model directly.

However, if the consumer is a **separate Gradle project**, the producer must publish metadata and artifacts to a repository accessible by the consumer.

Below is a **`build.gradle.kts` snippet for a separate consumer**, assuming `org.example:library:1.0` was properly published and the repository URL points to a location containing both `.pom`/`.module` and JARs:

~~~kotlin
plugins {
    application
}

repositories {
    maven {
        url = uri("/absolute/path/to/published-repo")
    }
}

dependencies {
    implementation("org.example:library:1.0")

    runtimeOnly("org.example:library:1.0") {
        capabilities {
            requireCapability("org.example:library-json-support")
        }
    }
}
~~~

The absolute path is a **placeholder to replace with the actual published repository path**. This snippet is not yet a runnable standalone file because `application.mainClass`, sources, and the real path are missing; it accurately demonstrates consuming a Gradle-published feature. Do not treat local `library/build/published-repo` as a permanent CI source: it is only for demos, as `clean` wipes it.

When a consumer uses a POM-only repository **without Gradle Module Metadata**, it may **fail to find the capability** the producer published in the original build. Check that the `.module` file exists, the POM carries its metadata marker, and classifier artifacts and dependency rules are present.

### A rigorous verification check

1. In the producer build, run `publish...Repository`.
2. Inspect the repository directory for main JAR, feature JAR, `.pom`, and `.module`.
3. Create an **independent** consumer project that does not use `project(":library")`.
4. Declare module `org.example:library:1.0` from the published repository.
5. When requesting only main, feature classes must not appear merely because the POM/metadata mentions the feature.
6. When requesting `library-json-support`, the runtime classpath must contain the feature artifact and its own dependencies.
7. Verify compile/runtime behavior instead of inferring correctness from a publish task returning `BUILD SUCCESSFUL`.

## 13. What If You Do Not Want to Publish a Feature?

`FeatureSpec` has the `disablePublication()` API. Use it when a feature should work within the build without **exposing that feature to external repositories**.

**Illustrative config snippet**, replacing the feature declaration:

~~~kotlin
java {
    registerFeature("internalDiagnostics") {
        usingSourceSet(sourceSets.create("internalDiagnostics"))
        disablePublication()
    }
}
~~~

With this setting, the feature still exists in the project's model for other projects **within the same build** to consume when appropriate, yet Gradle **does not publish the feature variant to external repositories**. Thus external Gradle consumers **cannot expect** that capability/artifact from the published module.

**Do not confuse** `disablePublication()` with simply not running `publish`: the former is a publication policy on the feature; the latter simply means the publish task hasn't been executed. Neither should it be confused with "hiding source code" in Git; source still exists in the repo and internal artifacts may still be built.

If you want to publish main and some features while skipping specific secondary variants (e.g., separate sources/Javadoc), `AdhocComponentWithVariants.withVariantsFromConfiguration(...).skip()` exists for advanced scenarios; avoid using it carelessly if it makes producer and consumer inconsistent. For straightforward needs, `disablePublication` states the intent more clearly.

## 14. How Do Optional Features Differ from Maven Optional Dependencies?

**Maven `<optional>true</optional>`** primarily states that a dependency should not propagate transitively across a consumer's graph. It does not tell consumers **which feature needs that dependency**, nor does it isolate dedicated classes/artifacts and separate API/runtime variants.

**Gradle feature variants** model this accurately:

~~~text
Main library:
  capability org.example:library:1.0
  API/core classes
  main dependencies

Optional jsonSupport:
  capability org.example:library-json-support:1.0
  separate Java source set + feature JAR
  optional feature dependencies (e.g. Jackson)
  API/runtime variants

Consumer:
  require main only  -> core classes
  require main + json capability -> core + feature and its deps
~~~

Through capabilities, a Gradle consumer can explicitly state "I need JSON support." If a publisher merely added Jackson to `main` via `runtimeOnly`, **every runtime consumer of main would receive Jackson**, defeating optionality. If a publisher merely added Jackson as optional in a Maven POM without a feature variant / extra artifact model, Gradle consumers could not automatically tell which capability to select.

### When to choose a separate module instead of a feature variant

Feature variants work well when small extensions are tightly coupled to the main library, share the same version/publication lifecycle, and Gradle consumers are the primary audience.

Consider a **separate module** (e.g., `library-core` and `library-json`) if:

- The feature has a different release/version lifecycle from main.
- Users are a mix of Maven and Gradle needing simple POM compatibility.
- The feature has a very large dependency graph needing independent building, publishing, and testing.
- You need a standalone artifact understood across most ecosystems without relying on Gradle `.module`.
- Multiple products merely share a common API rather than truly being features of a single component.

Gradle feature variants do not mean every plugin feature should be stuffed into one Maven artifact; design for real-world consumption.

## 15. Reading the Dependency Graph and Fixing Variant Errors

Commands to remember:

~~~bash
# Producer: outgoing variant names, capabilities, attributes, artifacts
./gradlew :library:outgoingVariants --all

# Consumer: dependencies at compile/runtime
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath

# Investigate why library was selected at runtime
./gradlew :app:dependencyInsight --dependency library --configuration runtimeClasspath

# List available build and publish tasks
./gradlew :library:tasks --all

# Build everything, including library and app projects
./gradlew build
~~~

For multi-variant situations, `dependencyInsight --all-variants` can display candidate variants and selection reasons in supported Gradle versions; `resolvableConfigurations` helps inspect the consumer's classpath attributes.

~~~bash
./gradlew :app:dependencyInsight --dependency library --configuration runtimeClasspath --all-variants
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath
~~~

**Diagnostic order:**
1. Does `:library:outgoingVariants` show `jsonSupportRuntimeElements` and the expected capability?
2. Are group/name/version of the capability accurate? `jsonSupport` turns into `json-support`.
3. Does app declare both dependencies for main and feature? Does `runtimeOnly` feed `runtimeClasspath`?
4. Do variants carry compatible attributes for `java-api`/`java-runtime`/JVM target? Otherwise Gradle may report `No matching variant`.
5. For external consumers, does the repository serve `.module`? A standalone POM drops capabilities.
6. If the feature class is present yet Jackson (or another feature dependency) is missing, inspect `jsonSupportRuntimeElements`/`jsonSupportImplementation` rather than hurriedly pulling Jackson into `main`.
7. On capability conflicts, locate the two providers of the shared capability and decide whether the consumer wants one or both.
8. Once fixed, test **actual artifacts**, class loading, and runtime behavior—do not stop at seeing `BUILD SUCCESSFUL`.

## 16. Common Errors Table

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Could not find ... capability library-json-support` | Wrong capability name, feature not registered, custom capability dropped default, or missing `.module`. | Check `outgoingVariants` and metadata; fix `requireCapability` / feature name. |
| `No matching variant` | Consumer attributes do not match Java API/runtime/JVM target/feature. | Check outgoing/resolvable variants, Java toolchain, and consumer requests. |
| `JsonFeature` present at compile, missing at runtime | Mistakenly used `compileOnly` or runtime variant wasn't requested. | Use `implementation(feature)` if importing API; `runtimeOnly(feature)` if runtime-only; keep main dependency. |
| Feature pulled into app even when unwanted | Feature dependencies put in main `implementation`/`runtimeOnly`, or build logic auto-requires feature. | Move dependencies to `jsonSupportImplementation`/`jsonSupportRuntimeOnly` and opt in only when needed. |
| Consumer requests only main, yet source imports `JsonFeature` | Feature is not on compileClasspath. | Switch to `implementation(project(":library")) { capabilities { ... } }`. |
| App uses `runtimeOnly(feature)` while Java imports feature directly | Scope does not provide feature API at compile time. | Use `implementation(feature)` or remove compile-time import. |
| Kotlin DSL `Unresolved reference: jsonSupportImplementation` | Generated accessor unavailable or created too late. | Use `"jsonSupportImplementation"("g:n:v")` or `add("jsonSupportImplementation", "...")`. |
| `Could not resolve all ... capability conflict` | Two variants/modules both supply an exclusive capability. | Pick one feature as needed or redesign capabilities; do not disable conflict checks blindly. |
| Feature JAR published, yet consumers cannot select it | Attached only via `artifact(extraJar)` or missing `.module`/feature metadata. | Publish `from(components["java"])` with feature variants; verify metadata. |
| Maven consumer lacks optional feature dependencies | Maven POM does not express full Gradle feature model; optional is non-transitive. | Document classifier/dependencies for Maven or split into a separate module. |
| `JsonFeature` missing from JAR | Source placed in wrong source set path or feature task not run. | Check `src/jsonSupport/java`, `tasks --all`, and feature JAR output. |
| Runtime classpath missing external library of feature | Dependency placed in wrong main/feature bucket or `compileOnly`. | Use `jsonSupportImplementation`/`jsonSupportRuntimeOnly` appropriately. |
| External consumer behaves differently from `project(":library")` | Publication missing feature metadata, POM-only, or repo missing `.module`. | Test standalone consumer with published Gradle Module Metadata. |
| `disablePublication` set and feature missing from Maven repo | Feature intentionally excluded from publication. | Remove `disablePublication` if public contract requires the feature. |
| `usingSourceSet(sourceSets["main"])` mixes code | Using main source set for a feature violates recommendation. | Separate source sets and define distinct dependencies/outputs. |
| Consumer mixes mismatched main/feature versions | Module coordinates and capability/version hardcoded inconsistently. | Standardize group/name/version conventions or align versions; inspect graph. |

## 17. Minimum Verification Checklist Before Publishing

A test checklist to catch issues before the library leaves for external environments:

### Producer tests

- [ ] `:library:compileJava` succeeds for main.
- [ ] Java compilation task for source set `jsonSupport` succeeds.
- [ ] `:library:outgoingVariants` displays main and feature capabilities accurately.
- [ ] Feature artifact holds its own classes without relying on classes accidentally landing in the main JAR.
- [ ] Optional dependencies reside in feature buckets, not main `implementation` when unnecessary.
- [ ] If features are mutually exclusive, shared capabilities are declared consistently across variants.

### Consumer tests

- [ ] Main-only consumer runs without the feature and does not pull feature dependencies accidentally.
- [ ] Consumer with `runtimeOnly` feature runs with optional runtime behavior.
- [ ] Consumer importing the feature API compiles when using `implementation` on the feature.
- [ ] Feature-specific dependencies resolve when the feature is selected.
- [ ] Disabling the feature does not break the main library via reverse dependencies on the feature.
- [ ] `compileClasspath`/`runtimeClasspath` and selected variants match the contract.

### Publication tests

- [ ] `maven-publish`/`ivy-publish` configured properly; publication uses the Java component.
- [ ] `.module`, POM, feature artifacts, and checksums generated and verified.
- [ ] An **external-build** Gradle consumer can select the feature by capability.
- [ ] If supporting Maven/Ivy consumers, separate instructions and real dependency/classifier tests exist.
- [ ] Metadata compatibility warnings are not silenced without understanding what is lost.
- [ ] `disablePublication` is not left on any feature meant to be public.
- [ ] Repository, artifact coordinates, and versions follow CI/release policy.

## 18. Self-Check Questions

1. **Is a feature variant just a JAR classifier?** No. It comprises a capability, attributes, dependencies, and corresponding artifacts.
2. **Which capability does `jsonSupport` generate under `org.example:library:1.0`?** By convention, `org.example:library-json-support:1.0`.
3. **Why is `registerFeature(...)` needed on the Java Library plugin?** So Gradle creates outgoing feature variants and a model consumers can select.
4. **Does a consumer needing only main get the JSON feature by default?** No, provided the producer keeps boundaries clean and the consumer does not request the feature capability.
5. **Can main and feature be consumed together?** Yes, when they supply distinct capabilities and the consumer declares both dependencies.
6. **Does `runtimeOnly(feature)` let Java source import feature classes?** No. Compile-time imports require the feature on `compileClasspath`, such as via `implementation(feature)`.
7. **If a feature uses Jackson only internally, where should the dependency go?** Usually `jsonSupportImplementation`, not main `implementation`.
8. **What does `requireCapability` select?** It requests a variant's capability; consumer attributes still decide the appropriate API/runtime variant.
9. **If custom `capability(...)` is called, does Gradle automatically keep the default feature capability?** Not automatically; re-declare it if you want to keep it.
10. **Can two features declaring capability `library-db-driver` coexist on the classpath?** Gradle reports a conflict; this is how mutual exclusion is modeled.
11. **Why doesn't Maven POM retain the full feature model?** Maven has no native Gradle capabilities/variants; Gradle maps dependencies to optional and artifacts via classifiers.
12. **What is needed so an external-build Gradle consumer sees full features?** A module published with Gradle Module Metadata and the corresponding artifacts.
13. **Does `disablePublication()` make the feature vanish inside the same build?** Not necessarily; it mainly disables external feature publication.
14. **Which command shows which capabilities/attributes/artifacts a producer publishes?** `./gradlew :library:outgoingVariants`.
15. **Where can a `No matching variant` error come from?** Incompatible capabilities/attributes/JVM targets or missing metadata; inspect outgoing and resolvable reports.
16. **Should `sourceSets["main"]` be used as a feature source set?** No, Gradle recommends using a separate source set.
17. **If users primarily use Maven, when should you consider a separate module?** When you need to support the feature as an independent artifact/module with clear POM metadata.

## 19. Final Practical Checklist

- [ ] Feature represents a genuinely optional capability, not an arbitrary label for the same main API.
- [ ] Producer uses a Java plugin supporting `registerFeature` and a separate source set.
- [ ] Group, version, and project/module name are established before standardizing capabilities.
- [ ] Feature dependencies sit in the proper `featureNameApi`/`featureNameImplementation`/`featureNameRuntimeOnly`.
- [ ] Consumer selects main separately and requests the feature capability when needed.
- [ ] Distinguish `implementation` for feature API vs. `runtimeOnly` for feature runtime.
- [ ] If defining custom capabilities, check that the replaced default capability is re-added if needed.
- [ ] Do not assign a shared capability to features meant to coexist simultaneously.
- [ ] Publication uses the Java component; `.module` and feature artifacts are verified.
- [ ] Maven/Ivy consumers are tested separately since metadata translation can lose information.
- [ ] `outgoingVariants`, `dependencies`, and `dependencyInsight` are used for diagnosis instead of guessing JAR names.
- [ ] Tests cover main-only, feature opt-in, feature API compilation, and external consumption.
- [ ] Avoid hardcoding inconsistent versions or feature capabilities between modules and consumers.
- [ ] Maintain reproducibility via Gradle Wrapper, pinned dependencies, and CI checks.

## Official References

- [Gradle — How to Create Feature Variants for a Library](https://docs.gradle.org/current/userguide/how_to_create_feature_variants_of_a_library.html): `registerFeature`, `usingSourceSet`, naming conventions, capabilities, feature dependency scopes, publishing/consuming, and mutual exclusion.
- [Gradle — Capabilities](https://docs.gradle.org/current/userguide/component_capabilities.html): meaning of capabilities and conflict resolution.
- [Gradle — Variant-Aware Dependency Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): API/runtime attributes, `outgoingVariants`, and diagnostics.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): capability/feature mapping to Maven POM, Ivy, and compatibility warnings.
- [Gradle — Publishing Setup](https://docs.gradle.org/current/userguide/publishing_setup.html): publishing with `from(components["java"])` and repositories.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, metadata, and publish tasks.
- [Gradle Java API — FeatureSpec](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/FeatureSpec.html): `usingSourceSet`, `capability`, `disablePublication`, `withSourcesJar`, `withJavadocJar`.
- [Gradle Java API — ModuleDependencyCapabilitiesHandler](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/ModuleDependencyCapabilitiesHandler.html): `requireCapability` and `requireFeature`.
- [Gradle — Viewing/Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, `--all-variants`.
- [Gradle — Migrating from Maven](https://docs.gradle.org/current/userguide/migrating_from_maven.html): optional dependencies and feature variants.
