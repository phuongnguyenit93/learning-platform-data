# Exchanging Artifacts via Configurations and Variants in a Gradle Multi-Project Build

In a Gradle **multi-project build**, project `:producer` may create a JAR, ZIP, report, schema-generated data, or a configuration file that `:consumer` needs to use. The easiest idea that comes to mind is having the consumer read `../producer/build/...` directly or call `dependsOn(":producer:someTask")`. Yet doing so couples both projects to **task names, internal output layouts, and build ordering**. Whenever the producer renames a task or output, the consumer breaks; when Configuration Cache or parallel builds are enabled, accessing another project's `Project`/tasks also increases the risk of unsafe cross-project access.

Gradle provides a better mechanism: **the producer publishes artifacts via a consumable configuration (outgoing variant); the consumer declares a project dependency and resolves via a resolvable configuration (incoming variant request)**. Gradle picks a compatible artifact based on **attributes**, while automatically wiring the output-producing task.

This Knowledge lesson belongs to the **Multi-Project Builds** section of *Build Tool Gradle*. You will distinguish the three configuration roles, artifacts, and variants; understand attribute matching, compatibility/disambiguation, capabilities, and Java API/runtime variants; practice with **a producer offering two ZIP variants (`debug`/`release`) and a Java 17 consumer reading the selected variant**; explore automatic task dependencies, lazy resolution, Gradle CLI diagnostics, using Gradle Module Metadata when publishing outside the build, and anti-patterns to avoid.

## 1. The Problem: Needing Another Project's Output Without Reaching into `build/`

Suppose:

~~~text
multi-project/
├── settings.gradle.kts
├── producer/
│   └── build.gradle.kts
└── consumer/
    └── build.gradle.kts
~~~

Producer has a task creating a ZIP:

~~~text
producer/build/bundles/shared-bundle-debug.zip
~~~

Consumer needs the ZIP to run a verification step. The **wrong approach**:

~~~kotlin
// Architecturally wrong example; do not copy into a build.
tasks.register<Copy>("receiveBundle") {
    from("../producer/build/bundles/shared-bundle-debug.zip")
    into(layout.buildDirectory.dir("received"))
}
~~~

Reasons:

1. The path to another project's output is hardcoded.
2. Gradle cannot infer **which task produces that file** from a plain path string.
3. Running `./gradlew :consumer:receiveBundle` on a clean checkout fails because the producer file does not exist yet.
4. Consumer must know how producer picks archive names, version/classifier, layout, and task internals.
5. When producer switches from a ZIP to a JAR or introduces `debug`/`release` variants, consumer is forced to rewrite its own code.
6. With complex outputs, authors often add manual `dependsOn(":producer:makeDebugBundle")`, creating tight coupling between subprojects.

**Recommended design:** producer publishes an **artifact contract** consisting of attributes and a task-generated file; consumer requests that contract through a dependency. Task names and output paths stay encapsulated inside the producer.

## 2. Read the Diagram Before Looking at the DSL

~~~text
                  :producer
      tasks.register<Zip>("makeDebugBundle")
                       |
                       v
            outgoing artifact: ZIP
                       |
       consumable config: debugBundleElements
       attributes: demo.bundle.mode = debug
                       |
                       | project(":producer")
                       |
                  :consumer
       dependencyScope: bundleDependencies
                       |
                       v
       resolvable config: selectedBundle
       attributes: demo.bundle.mode = debug
                       |
                       v
        variant-aware dependency resolution
                       |
                       v
                selected ZIP files
                       |
                       v
         Sync task: copy into build/received
                       |
                       v
            Java 17 program reads ZIP
~~~

Changing the consumer request to `demo.bundle.mode = release` selects the **release variant**, without changing any producer task name in consumer code.

**The two sides of configurations are asymmetric:** the producer states “which variants do I *provide*?”; the consumer states “which kind of variant do I *need*?”. Gradle matches them.

## 3. Configurations Have Three Roles, Not One “Catch-All” Bucket

Modern Gradle distinguishes:

| Role | Gradle API | Semantic Flags | Standard Examples |
| --- | --- | --- | --- |
| **Declarable / dependency scope** | `configurations.dependencyScope("...")` | `canBeDeclared=true`; not resolvable/consumable | `implementation`, `api`, `testImplementation` |
| **Resolvable / incoming** | `configurations.resolvable("...")` | `canBeResolved=true`; not declarable/consumable | `compileClasspath`, `runtimeClasspath` |
| **Consumable / outgoing** | `configurations.consumable("...")` | `canBeConsumed=true`; not declarable/resolvable | `apiElements`, `runtimeElements` |

The three factories `dependencyScope`, `resolvable`, and `consumable` are documented in current Gradle as **incubating APIs**. On current Gradle 9.x they clearly express intent; when working with an older Wrapper, verify against the actual Gradle API version.

A configuration **should have exactly one role**. For configurations created manually via the legacy API, specify the flags explicitly:

~~~kotlin
// Equivalent legacy fragment; unnecessary when using the factories above.
val outgoing = configurations.create("outgoingExample") {
    isCanBeResolved = false
    isCanBeConsumed = true
    isCanBeDeclared = false
}
~~~

Never create a configuration with all three flags set to `true` and simultaneously call `dependencies.add(...)`, `resolve()`, and `artifacts.add(...)` as in old tutorials: Gradle is phasing out ambiguous configuration roles.

### Comparing how the Java plugin layers configurations

~~~text
implementation    (declarable)
      |
      +--> compileClasspath   (resolvable)
      |
      +--> runtimeClasspath   (resolvable)
                    |
                    v
apiElements / runtimeElements  (consumable variants)
~~~

Conceptual diagram: the Java / Java Library plugins have finer inheritance and variant metadata details, yet the core principle is **`implementation` declares dependencies; `compileClasspath` resolves; `runtimeElements` provides**.

You **should not manually recreate `implementation`, `compileClasspath`, or `apiElements`** when the Java plugin already creates them. Only build custom configurations when an artifact/usage genuinely differs from what the plugin provides.

## 4. Artifacts vs. Configurations vs. Variants

**Artifact:** a file or directory produced by a task and tracked by Gradle, such as:

~~~text
build/bundles/shared-bundle-debug.zip
build/libs/producer.jar
build/reports/schema-report.json
~~~

**Configuration:** a container having a role, dependencies, artifacts, attributes, and related metadata. A **consumable configuration** can expose an **outgoing variant** of a project.

**Variant:** a specific selection of a component with **attributes, artifacts, dependencies, and capabilities**. For instance, the producer has:

~~~text
Variant A: bundle mode debug
    attributes: demo.bundle.mode = debug
    artifact: shared-bundle-debug.zip

Variant B: bundle mode release
    attributes: demo.bundle.mode = release
    artifact: shared-bundle-release.zip
~~~

Consumer requests `demo.bundle.mode=release` and Gradle selects B when matching rules permit. **The name of the variant/configuration** such as `debugBundleElements` is a producer detail; the **attribute** is the contract the consumer uses to request what it needs.

For Java libraries, `apiElements` and `runtimeElements` are built-in variants provided by the plugin. For a custom ZIP, you publish your own custom variant.

## 5. When Does Attribute Matching Happen?

When consumer resolves `selectedBundle`:

1. Gradle reads declared dependencies, such as `project(":producer")`.
2. Identifies the **consumable variants** offered by the producer.
3. Matches **consumer attributes** against the attributes of each producer variant.
4. Eliminates incompatible variants; if multiple valid variants match, applies disambiguation rules to pick one.
5. Selects the variant's artifacts and dependency graph.
6. When a task requests that file collection, Gradle executes the producer task first to build the artifacts.

Example:

| Consumer Request | Producer Debug Variant | Producer Release Variant | Result |
| --- | --- | --- | --- |
| `mode=debug` | `mode=debug` | `mode=release` | Selects debug |
| `mode=release` | `mode=debug` | `mode=release` | Selects release |
| `mode=staging` | `mode=debug` | `mode=release` | No compatible variant unless a compatibility rule is defined |
| No mode attribute set | Two variants with different modes | Both may be candidates | Ambiguous; must declare intent or disambiguation strategy |

**Attributes are not just display labels.** They have names and data types. Two attributes with the same name but incompatible types (`String` vs. `Named`, for example) can cause matching failures or metadata errors. For custom attributes, producer and consumer must agree on **name, type, and meaning**.

## 6. Standard and Custom Attributes

Gradle provides widely used standard attributes:

| Attribute | Example Values | Role |
| --- | --- | --- |
| `Usage.USAGE_ATTRIBUTE` | `java-api`, `java-runtime` | Whether artifact is for compile API or runtime execution |
| `Category.CATEGORY_ATTRIBUTE` | `library`, `documentation`, `platform` | Component category |
| `LibraryElements.LIBRARY_ELEMENTS_ATTRIBUTE` | `jar`, `classes`, `resources` | Packaging format of a Java library |
| `Bundling.BUNDLING_ATTRIBUTE` | `external`, `embedded`, `shadowed` | How dependencies are bundled |
| `TargetJvmVersion.TARGET_JVM_VERSION_ATTRIBUTE` | `17` | JVM compatibility used by the Gradle Java ecosystem |
| Custom `demo.bundle.mode` | `debug`, `release` | Custom meaning of the ZIP contract in this example |

Use standard attributes when their semantics fit. For instance, a library runtime JAR uses `Usage.JAVA_RUNTIME` and `LibraryElements.JAR`. For a ZIP containing a data mode file, do not attach `java-runtime` just because the project uses Java 17: it is **not a Java runtime library**.

In the example, we use a custom attribute:

~~~kotlin
import org.gradle.api.attributes.Attribute

val bundleModeAttribute =
    Attribute.of("demo.bundle.mode", String::class.java)
~~~

This is a **declaration fragment** that must be used consistently by both producer and consumer. In real projects, namespace the name under your organization to avoid collisions with other plugins.

## 7. Complete Example: `debug`/`release` ZIP Variants Selected by Consumer Property

### 7.1. Requirements

- Gradle Wrapper running a **Gradle 9.x version supporting `consumable` / `resolvable` / `dependencyScope`**.
- JDK 17 available as the Java toolchain; the JDK running Gradle must be compatible with the Wrapper.
- No Maven Central, external Gradle plugins, or third-party libraries needed for the demo.
- A shell capable of running `./gradlew` or `gradlew.bat`.

This lesson deliberately builds ZIPs from **data files** rather than JARs from Java bytecode, keeping the focus on **cross-project artifact sharing**. The consumer includes a Java 17 program using `java.util.zip.ZipFile` to read the exact ZIP selected by Gradle.

### 7.2. Directory tree

~~~text
variant-sharing-demo/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── producer/
│   ├── build.gradle.kts
│   └── src/bundles/
│       ├── debug/channel.txt
│       └── release/channel.txt
└── consumer/
    ├── build.gradle.kts
    └── src/main/java/demo/consumer/InspectBundle.java
~~~

Having no root `build.gradle.kts` is valid: settings declares the two subprojects, and each project has its own script. **Do not manually create output files in `producer/build/`**; the `Zip` task handles that.

### 7.3. Root `settings.gradle.kts`

~~~kotlin
rootProject.name = "variant-sharing-demo"

include("producer", "consumer")
~~~

Gradle then recognizes project paths `:producer` and `:consumer`.

### 7.4. Producer data sources

Create file:

~~~text
producer/src/bundles/debug/channel.txt
~~~

with content (one line, optional trailing newline):

~~~text
debug
~~~

Create file:

~~~text
producer/src/bundles/release/channel.txt
~~~

with content:

~~~text
release
~~~

`channel.txt` is packaged into the ZIP at path `payload/channel.txt`. Both variants share the same **file layout**, yet carry **different values**; thus the consumer can verify the selected variant by reading the extracted entry from the ZIP stream.

### 7.5. Producer `build.gradle.kts` — complete file

~~~kotlin
import org.gradle.api.attributes.Attribute

val bundleModeAttribute =
    Attribute.of("demo.bundle.mode", String::class.java)

// Create two ZIP artifacts from two datasets.
val debugZip = tasks.register<Zip>("makeDebugBundle") {
    archiveBaseName.set("shared-bundle")
    archiveVersion.set("")
    archiveClassifier.set("debug")
    destinationDirectory.set(layout.buildDirectory.dir("bundles"))

    from("src/bundles/debug") {
        into("payload")
    }
}

val releaseZip = tasks.register<Zip>("makeReleaseBundle") {
    archiveBaseName.set("shared-bundle")
    archiveVersion.set("")
    archiveClassifier.set("release")
    destinationDirectory.set(layout.buildDirectory.dir("bundles"))

    from("src/bundles/release") {
        into("payload")
    }
}

// Use the same attribute schema for both outgoing variants.
dependencies {
    attributesSchema {
        attribute(bundleModeAttribute)
    }
}

// Consumable role only; not resolved inside producer.
configurations.consumable("debugBundleElements") {
    attributes {
        attribute(bundleModeAttribute, "debug")
    }
}

configurations.consumable("releaseBundleElements") {
    attributes {
        attribute(bundleModeAttribute, "release")
    }
}

// TaskProvider<Zip> attached as artifact:
// Gradle preserves the builtBy link to the ZIP-producing task.
artifacts {
    add("debugBundleElements", debugZip)
    add("releaseBundleElements", releaseZip)
}
~~~

This is a **complete producer Gradle Kotlin DSL build file** for Gradle 9.x. No `java` plugin is needed in producer since producer has no Java sources: `Zip` is a built-in Gradle task type. If a producer later builds a JAR from Java sources, apply the Java plugin and use `tasks.register<Jar>` / `from(sourceSets.main.get().output)` as appropriate.

**What does each part do?**

1. `Attribute.of("demo.bundle.mode", String::class.java)` defines the name and type of the variant key.
2. `makeDebugBundle` generates `build/bundles/shared-bundle-debug.zip`.
3. `makeReleaseBundle` generates `build/bundles/shared-bundle-release.zip`.
4. `archiveVersion.set("")` omits the version suffix so archive names stay stable and readable in the demo.
5. `dependencies.attributesSchema.attribute(...)` registers the custom attribute in the project.
6. `configurations.consumable(...)` creates two outgoing configurations, each carrying a distinct attribute value.
7. `artifacts.add(..., debugZip/releaseZip)` attaches a **TaskProvider** as the artifact: Gradle knows which task creates the file, not merely a string path.

**Do not add `dependsOn(":producer:makeDebugBundle")` in the consumer.** The artifact contract already gives Gradle the metadata to wire the producer task when resolving the artifact.

### 7.6. Consumer `build.gradle.kts` — complete file

~~~kotlin
import org.gradle.api.attributes.Attribute

plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.consumer.InspectBundle")
}

val bundleModeAttribute =
    Attribute.of("demo.bundle.mode", String::class.java)

// -PbundleMode=release selects release; defaults to debug.
val requestedMode = providers.gradleProperty("bundleMode").orElse("debug")

dependencies {
    attributesSchema {
        attribute(bundleModeAttribute)
    }
}

// 1) Bucket solely for declaring the project dependency.
val bundleDependencies =
    configurations.dependencyScope("bundleDependencies")

// 2) Configuration used to resolve the selected artifact.
val selectedBundle = configurations.resolvable("selectedBundle") {
    extendsFrom(bundleDependencies.get())

    attributes {
        attribute(bundleModeAttribute, requestedMode.get())
    }
}

dependencies {
    add("bundleDependencies", project(":producer"))
}

// Sync always keeps the destination matching the current artifact set.
// Switching debug -> release cleans out the old ZIP in received.
val receiveBundle = tasks.register<Sync>("receiveBundle") {
    from(selectedBundle)
    into(layout.buildDirectory.dir("received"))
}

// Java application reads the ZIP at consumer/build/received.
tasks.named<JavaExec>("run") {
    dependsOn(receiveBundle)
}
~~~

This is a **complete consumer Gradle Kotlin DSL build file**. The `application` plugin provides Java source compilation, the `run` task, and the `mainClass` extension. No external repository is needed because consumer declares only a **project dependency** on `:producer`.

**Splitting the two consumer configurations is intentional:**

- `bundleDependencies` (`dependencyScope`): holds only the `project(":producer")` declaration.
- `selectedBundle` (`resolvable`): inherits dependencies from the bucket and carries the `demo.bundle.mode` attribute.
- `from(selectedBundle)` in `Sync`: Gradle resolves the variant and fetches the file(s) when the task needs them.

Even though `selectedBundle` is declared **resolvable**, do not add dependencies directly to it: keeping **declaration separate** from resolution keeps configuration roles clean and aligned with modern Gradle.

**Why use `Sync` instead of `Copy`?** If you run debug and then release, `Copy` into the same directory can leave both ZIPs behind; the demo program expects the `received` directory to contain strictly **one** selected artifact. `Sync` updates the destination to match the input files, removing any files no longer in the input set.

### 7.7. Java 17 program in consumer

Create `consumer/src/main/java/demo/consumer/InspectBundle.java`:

~~~java
package demo.consumer;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.stream.Stream;

public final class InspectBundle {
    private InspectBundle() {
    }

    public static void main(String[] args) throws Exception {
        Path received = Path.of("build", "received");

        List<Path> zipFiles;
        try (Stream<Path> files = Files.list(received)) {
            zipFiles = files
                .filter(file -> file.getFileName().toString().endsWith(".zip"))
                .sorted()
                .toList();
        }

        if (zipFiles.size() != 1) {
            throw new IllegalStateException(
                "Expected exactly one ZIP, got " + zipFiles.size()
            );
        }

        try (ZipFile zip = new ZipFile(zipFiles.get(0).toFile())) {
            ZipEntry entry = zip.getEntry("payload/channel.txt");
            if (entry == null) {
                throw new IllegalStateException(
                    "Missing payload/channel.txt"
                );
            }

            try (InputStream input = zip.getInputStream(entry)) {
                String channel = new String(
                    input.readAllBytes(),
                    StandardCharsets.UTF_8
                ).strip();

                System.out.println("Selected variant: " + channel);
            }
        }
    }
}
~~~

**This Java code runs standalone** given Java 17 and a ZIP containing `payload/channel.txt` under `build/received`. `Files.list` + `Stream.toList()` are supported in Java 17. `ZipFile` reads ZIPs via the standard JDK without third-party libraries.

The `application` plugin runs `JavaExec` with the default working directory set to the **consumer project directory**, matching `Path.of("build", "received")`. If invoked directly from an IDE or Java CLI with a different working directory, set the proper current directory or pass the path via an argument.

### 7.8. Running the debug variant — without manually building the producer

From root, Linux/macOS:

~~~bash
./gradlew :consumer:run --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :consumer:run --quiet
~~~

**Exact stdout printed by Java Main**:

~~~text
Selected variant: debug
~~~

Gradle may print additional logs/warnings depending on version, while the line above is the `System.out.println` output. Gradle will:

1. Configure both subprojects.
2. Consumer requests `demo.bundle.mode=debug`.
3. Resolver selects producer's `debugBundleElements`.
4. From artifact `debugZip`, Gradle knows `:producer:makeDebugBundle` is needed.
5. `:consumer:receiveBundle` fetches the ZIP via `selectedBundle` and syncs it to `consumer/build/received`.
6. `:consumer:run` executes the Java 17 program and reads `payload/channel.txt`.

No line in consumer directly reads `producer/build/bundles/...` or calls a producer task by name.

### 7.9. Running the release variant from the same consumer

~~~bash
./gradlew :consumer:run -PbundleMode=release --quiet
~~~

Windows:

~~~powershell
.\gradlew.bat :consumer:run -PbundleMode=release --quiet
~~~

**Java stdout**:

~~~text
Selected variant: release
~~~

`-PbundleMode=release` is a Gradle **project property**; consumer reads it via `providers.gradleProperty("bundleMode")`. Gradle switches the request from `debug` to `release`, matches the new outgoing variant, and `Sync` removes the leftover debug ZIP.

You can compare:

~~~text
Debug selected:
consumer/build/received/shared-bundle-debug.zip

Release selected:
consumer/build/received/shared-bundle-release.zip
~~~

These two filenames show the **expected layout after each Sync**, not two files coexisting after the release run. Gradle does not need to copy both artifacts into consumer in one invocation.

### 7.10. Intentional error test: no matching variant

~~~bash
./gradlew :consumer:receiveBundle -PbundleMode=staging
~~~

Producer provides only `debug` and `release`. Therefore, when consumer requests `staging`, Gradle reports **no matching variant found** (diagnostic formatting may vary by Gradle version). Never silently produce a default ZIP in this case: requesting an unprovided contract is an architectural/declaration error.

If you want `staging` to fall back to `debug`, design a **compatibility rule** or normalize the request prior to resolution and document the behavior explicitly; **never fall back via a string path** to whatever file happens to exist.

## 8. Verifying the Variant Model with the Gradle CLI

From root:

~~~bash
./gradlew :producer:outgoingVariants --all
./gradlew :consumer:resolvableConfigurations --configuration selectedBundle
./gradlew :consumer:dependencies --configuration selectedBundle
./gradlew :consumer:receiveBundle --dry-run
~~~

Expected **semantic** results, without promising a byte-for-byte log format:

| Command | What You Verify |
| --- | --- |
| `:producer:outgoingVariants --all` | Both `debugBundleElements` / `releaseBundleElements` variants, attributes, and ZIP artifacts |
| `:consumer:resolvableConfigurations --configuration selectedBundle` | Consumer configuration has the resolvable role and requested attribute |
| `:consumer:dependencies --configuration selectedBundle` | Project dependency `:producer` in the graph |
| `:consumer:receiveBundle --dry-run` | Task graph includes the producer ZIP task and consumer `Sync` task |
| `:consumer:dependencyInsight --configuration selectedBundle --dependency producer` | Selection/resolution path when the tool can select the dependency for inspection |

**`--dry-run` neither builds ZIPs nor copies files**: it only observes scheduling. When output files do not exist yet, run the real task to verify artifact contents and Java stdout.

### Reading outgoing variants vs. incoming configurations

Producer:

~~~text
outgoingVariants -> what do I provide?
  debugBundleElements: demo.bundle.mode=debug -> ZIP
  releaseBundleElements: demo.bundle.mode=release -> ZIP
~~~

Consumer:

~~~text
resolvableConfigurations -> what do I request?
  selectedBundle: demo.bundle.mode=release
~~~

When someone encounters `No matching variant`, **compare these two reports** instead of looking only at task names or `implementation` dependencies.

## 9. Artifact Dependencies Handle Ordering Automatically

In the producer demo:

~~~kotlin
val debugZip = tasks.register<Zip>("makeDebugBundle") {
    // ZIP output...
}

artifacts {
    add("debugBundleElements", debugZip)
}
~~~

Crucially, `debugZip` is a **`TaskProvider<Zip>`**, not a string `"/producer/build/bundles/file.zip"`. When a task output is published as an artifact, Gradle retains the metadata knowing **which task builds the artifact**.

Consumer:

~~~kotlin
val receiveBundle = tasks.register<Sync>("receiveBundle") {
    from(selectedBundle)
    into(layout.buildDirectory.dir("received"))
}
~~~

`selectedBundle` is a Gradle configuration holding the dependency on producer. Passed as a file collection input to `Sync`, Gradle pulls the artifact-producing task into the graph. Therefore, you do not need:

~~~kotlin
// Avoid in consumer:
dependsOn(":producer:makeDebugBundle")
~~~

This differs from `tasks.named<JavaExec>("run") { dependsOn(receiveBundle) }` in the demo: that is a **within-project dependency** between the Java runtime task and the ZIP-receiving step, needed because the Java application reads a path on disk at runtime; without wiring `run` to `receiveBundle`, Gradle cannot infer from Java source code alone that the ZIP must be synced before running.

**Distinction:** cross-project task wiring should arise from artifact dependencies; within-project task wiring can still be necessary when a task does not take an output `Provider`/`FileCollection` directly.

## 10. Lazy Configuration and When Artifacts Actually Resolve

APIs:

~~~kotlin
tasks.register<Zip>("makeDebugBundle") { ... }
configurations.consumable("debugBundleElements") { ... }
configurations.dependencyScope("bundleDependencies")
configurations.resolvable("selectedBundle") { ... }
~~~

all support a declarative/lazy model better than calling `tasks.getByName` or `configurations["..."].files` directly during the configuration phase.

**Do not eagerly resolve a configuration in a build script to print file paths:**

~~~kotlin
// Anti-pattern:
val filesNow = configurations["selectedBundle"].files
println(filesNow)
~~~

This triggers resolution prematurely during configuration, hurts Configuration Cache and parallel configuration, and can cause unsafe access across projects.

Pass the configuration/`FileCollection` as a task input:

~~~kotlin
tasks.register<Sync>("receiveBundle") {
    from(selectedBundle)
    into(layout.buildDirectory.dir("received"))
}
~~~

Or in a custom task type, model an `@InputFiles` / `ConfigurableFileCollection` property and read files when the task action runs; never inspect producer metadata or file outputs inside the consumer's configuration script.

### The “safe across projects” issue

Gradle warns about unsafe cross-project configuration resolution if a consumer reaches into `project(":producer").configurations...` and resolves it directly from the consumer's build script or task. A **project dependency** is the safer API because Gradle manages the graph and access boundaries.

Never write:

~~~kotlin
// Anti-pattern; avoid in consumer:
val producerFiles =
    project(":producer").configurations["debugBundleElements"].files
~~~

In modern multi-project builds, this can error/deprecate and breaks encapsulation: the consumer is reaching into **the producer's internal project model** instead of declaring a dependency.

## 11. Why “Name-Only” Configuration Selection Is Not Enough

Legacy code sometimes writes:

~~~kotlin
// Legacy approach; DO NOT use for new builds.
dependencies {
    add(
        "bundleDependencies",
        project(
            mapOf(
                "path" to ":producer",
                "configuration" to "debugBundleElements"
            )
        )
    )
}
~~~

The idea is having the consumer point directly to the producer's configuration name. This **exposes internal configuration names**, limits the producer's ability to evolve, and bypasses variant-aware selection. Gradle recommends **preferring attributes** for consumable/resolvable configurations; direct selection by configuration name has been removed in several Maven/Ivy resolution paths and is not the direction for new project dependencies.

Also **do not create an unattributed consumable configuration** hoping Gradle will pick it just because “the producer has only one variant”. Per Gradle Best Practices, omitting attributes makes dependency resolution fragile and can cause no-variant errors.

In the demo, `demo.bundle.mode` lets Gradle match **intent** rather than an implementation name.

## 12. Compatibility and Disambiguation: When Are Rules Needed?

An attribute matching engine has two key rule types:

- **Compatibility:** consumer requests value A, producer offers B—is B acceptable?
- **Disambiguation:** if multiple producer variants **are all compatible**, which one should be picked?

For example, with Java target versions, Gradle has built-in rules so a Java 17 consumer will not pick an incompatible variant compiled for a higher Java version. With custom `demo.bundle.mode`, the demo keeps **exact** matching: `debug != release`. This is the clearest and safest approach for artifacts with distinct contents.

If a requirement arises:

~~~text
consumer asks: staging
producer offers: debug, release
policy: staging may use debug but must never silently use release
~~~

that is a **business rule** requiring explicit design. Two options exist:

1. Normalize project property `bundleMode=staging` to `debug` **before creating the requested attribute**, documenting the behavior clearly.
2. Implement a custom `AttributeCompatibilityRule<T>` and, if multiple candidates apply, `AttributeDisambiguationRule<T>` to enforce the policy.

Never add a compatibility rule just to mask typos like `-PbundleMode=relase`. Clear default failures catch misconfigurations faster.

### Note on custom attribute types

~~~kotlin
Attribute.of("demo.bundle.mode", String::class.java)
~~~

and:

~~~kotlin
Attribute.of("demo.bundle.mode", SomeNamedType::class.java)
~~~

do **not share the same schema** despite having the same name. When publishing artifacts to a repository with Gradle Module Metadata, custom attribute values/types must be compatible with the consumer build tool ecosystem. For simple intra-multi-project cases, `String` suffices to illustrate the mechanics.

## 13. Java Library: Variant Sharing Works Out of the Box Without Custom ZIPs

With project `:library`:

~~~kotlin
plugins {
    id("java-library")
}
~~~

Gradle automatically provides outgoing variants:

~~~text
apiElements
    org.gradle.usage = java-api
    ...
runtimeElements
    org.gradle.usage = java-runtime
    ...
~~~

Consumer:

~~~kotlin
plugins {
    id("application")
}

dependencies {
    implementation(project(":library"))
}
~~~

This is the **standard project dependency** model. Gradle's Java plugins set up compile/runtime configurations, usages, attributes, and the task graph:

- Consumer's `compileJava` needs the Java API-compatible variant of the library.
- `run` / `runtimeClasspath` needs the runtime-compatible variant of the library.
- If the library adds external runtime dependencies, the runtime variant publishes them properly.

**Not every project dependency requires creating `consumable`/`resolvable` manually.** When you just need JARs/classes of a Java library, use standard conventions. Build custom variants only for artifacts with distinct semantics (data ZIPs, instrumented JARs, generated schemas, test fixtures, docs, platform-specific resources).

## 14. How Do Feature Variants and Capabilities Differ from Custom ZIP Variants?

The Java Library plugin supports **feature variants** so a library can offer optional functionality. For example:

~~~kotlin
plugins {
    id("java-library")
}

java {
    registerFeature("jsonSupport") {
        usingSourceSet(sourceSets.create("jsonSupport"))
    }
}
~~~

This is a **build script fragment**: source set and feature are declared, while actual code requires adding `src/jsonSupport/java` and appropriate dependencies. Gradle creates variants like `jsonSupportApiElements` and `jsonSupportRuntimeElements` with a distinct **capability**.

A consumer can request the capability:

~~~kotlin
dependencies {
    runtimeOnly(project(":library")) {
        capabilities {
            requireCapability("org.example:library-json-support")
        }
    }
}
~~~

Here the capability coordinate is **illustrative only**; it must match the project's actual `group`, module name, `version`, and feature configuration. For default features, Gradle typically uses the main module name plus a kebab-case suffix of the feature name.

**Distinction:**

| Mechanism | Purpose |
| --- | --- |
| Custom `debug`/`release` ZIP variants | Select **one artifact kind** via `demo.bundle.mode` attribute |
| Java `apiElements`/`runtimeElements` | Select compile vs. runtime variant of the same Java library |
| Java feature variant | Request an **optional feature** of the same library, usually via capability |
| Artifact transform | Transform an artifact from one kind to another by attributes (e.g., JAR → processed JAR) |
| Classifier dependency | Request a file with a fixed classifier; less semantic than variant-aware matching |

**Capability** is not synonymous with attribute. Capability expresses “what functionality this module/feature provides” and can detect conflicts between implementations; attribute expresses **characteristics** of a variant desired by the consumer. A dependency may need both.

### Publishing feature variants

When using `maven-publish` with `from(components["java"])`, Gradle Module Metadata preserves feature variants and capabilities far better than Maven POMs. Maven-only consumers receive “lossier” metadata, so check compatibility when publishing libraries outside a multi-project build.

## 15. Artifact Transforms and `ArtifactView`: When Are They Needed?

Another use case: the producer only supplies a normal JAR, while the consumer needs an **instrumented JAR** or an extracted ZIP following specific rules. Options:

- Have the producer create a new outgoing variant and register the task artifact, as in the demo.
- Or use an **artifact transform** so Gradle converts inputs with attribute A into outputs with attribute B, with transform caching/incremental semantics.
- Consumers can use an **`ArtifactView`** to request/filter artifacts by additional attributes without forcing all dependencies into the same shape.

**When to use a producer variant?** When the producer owns and knows how to construct the specialized artifact, such as the `debug`/`release` ZIPs built by the producer itself.

**When to use a transform?** When the transformation is general-purpose across many dependencies—for example, normalizing JARs or converting artifacts based on input type. An artifact transform must be registered with `from`/`to` attributes and a valid Gradle API action implementation; it is **not** a drop-in replacement for every custom task.

An `ArtifactView` lets you select/filter artifact files by attributes or component filters, though you still need to understand its parent resolvable configuration and Gradle variant matching. Never solve a missing-artifact error by calling `zipTree` directly on a producer path.

## 16. Task Outputs, the Gradle Dependency Graph, and Caching

A consumed artifact has two essential layers:

1. **Identity / variant contract**: Gradle knows what kind of artifact the consumer wants.
2. **Task provenance**: Gradle knows which task creates the file.

In the demo, the `Zip` task has `src/bundles/debug` or `src/bundles/release` as inputs and a task-managed archive output. `artifacts.add("...", taskProvider)` binds the output to the consumable variant. `Sync.from(selectedBundle)` consumes a file collection that retains dependency provenance.

Benefits:

- No hardcoding cross-project task names.
- Running the consumer task builds the producer artifact just in time.
- Gradle determines task ordering from the dependency graph.
- Up-to-date checks via task inputs/outputs skip unnecessary reruns.
- Switching attributes `debug → release` redirects the dependency graph to the new producer task.
- Can improve Configuration Cache and parallelism compared to reading another project's model inside task actions.

**Do not assume every custom task is automatically cacheable just because it has outputs.** Task type, inputs/outputs, determinism, and Gradle Build Cache settings govern cacheability. `Zip`/`Sync` have standard tracking semantics; custom tasks using `doLast` with implicit paths may need `@InputFiles`/`@OutputFile` annotations for Gradle to track them properly.

### Risk of accessing artifacts too early

If during configuration time you call `selectedBundle.get().files` and inspect that file via Java File APIs before the producer task runs, the file may not exist yet or Gradle will resolve the dependency graph prematurely. Pass `Provider`/`FileCollection` into tasks and process files during task execution.

## 17. When Sharing a Directory Instead of a ZIP

A codegen task might create:

~~~text
producer/build/generated/schema/
    schema.json
    manifest.txt
~~~

You can expose a directory on a consumable configuration via an artifact with `builtBy` or a valid Gradle task output provider. The consumer should request the artifact using attributes describing a **directory type** and pass it into `Copy`/`Sync`/custom task inputs.

Questions to settle:

- Is the artifact contract a **directory** or an archive file?
- Are there multiple files inside the directory, and must relative paths be preserved?
- Are generated files deterministic and confined to the output root?
- Has the directory-producing task declared its outputs explicitly?
- Does the consumer need Gradle to build the artifact **even without Java source code**, like a reporting task?

For a runnable lesson, a ZIP is a clearer, more stable artifact format for illustrating file exchange. Do not manually copy directories from another project via `file("../producer/build/generated")` and `dependsOn`.

## 18. Configuration Inheritance via `extendsFrom`

In the consumer, the demo uses:

~~~kotlin
val bundleDependencies =
    configurations.dependencyScope("bundleDependencies")

val selectedBundle = configurations.resolvable("selectedBundle") {
    extendsFrom(bundleDependencies.get())
}
~~~

`extendsFrom` means `selectedBundle` inherits dependency declarations, constraints, exclude rules, and matching artifacts/capabilities from the bucket. It **does not** alter configuration role flags and **does not inherit attributes**.

When adding:

~~~kotlin
dependencies {
    add("bundleDependencies", project(":producer"))
}
~~~

the dependency sits in the declarable bucket, while consumer resolution happens through `selectedBundle`. There is no need to declare the same dependency again on `selectedBundle`.

**Only `extendsFrom` configurations within the same project.** Never attempt `extendsFrom(project(":producer").configurations["..."])`. To exchange artifacts across projects, use a **project dependency**, not cross-project configuration inheritance.

## 19. Attribute Contracts Are the Public Interface of Build Logic

A custom attribute such as:

~~~text
demo.bundle.mode
  type: java.lang.String
  allowed: debug | release
~~~

is an **artifact consumption contract**. If a team silently renames `debug` to `development`, consumers expecting the old attribute will fail. Best practices:

- Namespace names stably to avoid collisions with Gradle or third-party plugin attributes.
- Document allowed value sets, data types, artifact semantics, and compatibility rules.
- Keep variants semantically distinct; do not reuse `release` to mean whichever ZIP happens to be handy.
- When deprecating a variant, provide a controlled migration path or compatibility rule.
- Separate user-facing input (`-PbundleMode`) from the attribute contract via normalization/validation when appropriate.
- When multiple projects share the contract, place attribute definitions in a **convention plugin** or shared build-logic library instead of copy-pasting strings everywhere.

**Note:** the example defines `Attribute.of` twice—in producer and consumer—so the lesson runs standalone with just two scripts. In a large monorepo, share it via a plugin/build-logic API to prevent typos or type mismatches.

## 20. Diagnosis: `No matching variant`

A familiar error:

~~~text
No matching variant of project :producer was found.
The consumer was configured to find ...
~~~

This is an **illustrative message format**, not a verbatim guarantee of Gradle's log output. When encountering it, check:

1. Does the producer have a consumable configuration?
2. Is an artifact attached to that configuration?
3. Which attributes does producer publish? Run `:producer:outgoingVariants --all`.
4. Which attributes does consumer request? Run `:consumer:resolvableConfigurations --configuration selectedBundle`.
5. Do attribute keys have the **exact same name and type** on producer and consumer?
6. Are values like `debug` and `release` spelled identically, including case?
7. Is consumer requesting Java runtime usage when producer only publishes a ZIP data variant?
8. Are multiple variants compatible, leaving the resolver unable to disambiguate?
9. Is a wrong capability requested or conflicting with another dependency?
10. For external modules, does the Gradle Module Metadata/POM actually publish that variant?

Do not hack around attribute mismatches by arbitrarily picking `targetConfiguration` or hardcoding output paths without understanding why matching failed.

## 21. Diagnosis: Artifact Not Built Before the Consumer Task

If the consumer reports a missing file that the producer was supposed to build:

- Was a **task provider** or output provider with `builtBy` attached to the outgoing artifact?
- Did someone accidentally write `artifacts.add("debugBundleElements", file("build/bundles/..."))` instead of publishing a task output, leaving Gradle unaware of the producing task?
- Does `Sync.from(selectedBundle)` use the configuration directly, or just a string path?
- Does the producer ZIP task have proper inputs and output directory?
- Was the task `SKIPPED`/`NO-SOURCE` because its source directory was empty or mispathed?
- Was `receiveBundle` invoked directly, or did `run` lack a dependency on `receiveBundle`?
- Were filename classifiers/versions changed while the consumer still expects a hardcoded name?

In the demo, the producer `Zip` task explicitly sets `archiveBaseName`, `archiveVersion=""`, `archiveClassifier`, and `destinationDirectory`; consumer never cares about the filename because Gradle resolves the artifact. The Java demo locates the ZIP by listing the directory after `Sync` and asserting exactly one file exists.

## 22. Diagnosis: Having a Configuration Yet Being Unable to Resolve It

A configuration named `bundleDependencies` is a **declarable bucket** and cannot be passed as a resolvable file collection input to a task. A configuration named `debugBundleElements` is **consumable outgoing** and must not be resolved directly by the consumer inside the producer.

To retrieve artifacts, the consumer needs a **resolvable configuration**:

~~~kotlin
val selectedBundle = configurations.resolvable("selectedBundle") {
    extendsFrom(bundleDependencies.get())
    attributes {
        attribute(bundleModeAttribute, requestedMode.get())
    }
}
~~~

Separating the three roles prevents Gradle errors like:

~~~text
Resolving dependency configuration 'implementation' is not allowed.
~~~

or warnings about resolving a configuration not meant for resolution. The line above is an **illustrative error message**, not output produced by the demo.

## 23. Do Not Confuse Variants with Gradle Project Selection

A multi-project build might have:

~~~text
:library
:service
:ui
~~~

Those are **project paths**. Each project can offer multiple **variants**:

~~~text
:library
    apiElements
    runtimeElements
    debugInstrumentedElements (if custom-defined)
~~~

A consumer dependency:

~~~kotlin
implementation(project(":library"))
~~~

selects the **project component**; Gradle still has to select the **appropriate variant** from that project using consumer attributes. The command:

~~~bash
./gradlew :library:outgoingVariants
~~~

reveals the choices. `project(":library")` does not mean “grab an arbitrary JAR from `build/libs/`”, nor does it always force Gradle to select `runtimeElements` in every context.

## 24. Artifact Exchange vs. Maven Publish

The demo exchanges ZIPs **within the same multi-project build**:

~~~text
project dependency -> consumer resolves producer outgoing variant
~~~

No Maven repository, GAV coordinates, or `maven-publish` is needed. Gradle sees both producer and consumer inside the same settings build and selects variants directly.

If projects in **other repositories/builds** must consume the artifact, publish the module via an appropriate repository/metadata format:

- `maven-publish` can publish `SoftwareComponent`/JAR variants when modeled in a publication.
- Gradle Module Metadata preserves variants and capabilities better than Maven POMs.
- An **ad-hoc consumable configuration** does not automatically become a Maven-published variant just by existing in a project. It must be integrated into a publishable `SoftwareComponent` or custom publication/artifact logic.
- For Java feature variants, the Gradle Java plugin supports registering features and publishing them via `components["java"]` with the publishing plugin.

Do not claim “creating `configurations.consumable` makes Maven Central see the ZIP”. **Intra-build** and **cross-build via repositories** are two distinct distribution mechanisms.

## 25. API Selection Guide by Goal

| Need | Preferred Mechanism |
| --- | --- |
| Java project `:app` uses code from `:library` | `implementation(project(":library"))`, Java plugin variants |
| Consumer needs a special ZIP/report/codegen artifact from producer | Custom consumable variant + resolvable configuration + attributes |
| Multiple `debug`/`release` ZIPs | Two variants with `demo.bundle.mode` attributes |
| Multiple projects share attribute definitions | Convention plugin / shared build logic |
| Java library has optional features | `java.registerFeature` + capabilities/feature variants |
| File can be derived from a common artifact via transformation | Artifact transform |
| Consumer only needs to copy input artifacts | `Copy`/`Sync` from a resolved configuration, never hardcoded paths |
| Consumer runs an app relying on copied files | Same-project task dependency between `run` and `receiveBundle` |
| Public release packaging for external builds | Publishing plugin + publishable component + metadata |
| Inspect what producer exposes | `outgoingVariants` |
| Inspect what consumer requests | `resolvableConfigurations` |
| Inspect dependency graph | `dependencies` and `dependencyInsight` |

## 26. Exercises and Self-Check Questions

**Q1.** Which three roles do `implementation`, `runtimeClasspath`, and `runtimeElements` correspond to?

**Answer:** Declarable, resolvable, and consumable. The Java plugin manages them; never resolve `implementation` directly.

**Q2.** Why is `from("../producer/build/output.zip")` in a consumer an anti-pattern?

**Answer:** It hardcodes the producer's layout, loses task dependency provenance, and creates coupling; clean builds can fail with missing files.

**Q3.** Producer has variants `mode=debug` and `mode=release`. Consumer requests `mode=debug`; how does Gradle choose?

**Answer:** The resolver matches attributes and selects the compatible debug outgoing variant without relying on producer task names.

**Q4.** Why is `artifacts.add("debugBundleElements", debugZip)` better than adding a filename string?

**Answer:** `debugZip` is a `TaskProvider`, allowing Gradle to link the output file to the producing task and build an accurate dependency graph.

**Q5.** Should `selectedBundle` be configured with both `canBeResolved=true` and `canBeConsumed=true` for convenience?

**Answer:** No. Modern configurations should each have one clear role. Producer is consumable, consumer is resolvable; dependency declarations sit in a separate bucket.

**Q6.** If you run `release` after `debug` using `Copy`, what can happen?

**Answer:** The stale debug ZIP can remain in the destination folder. `Sync` keeps the destination matching only the currently selected artifacts.

**Q7.** Does `extendsFrom` inherit attributes from the parent configuration?

**Answer:** No. It propagates dependency declarations/constraints and related metadata, but not attributes or role flags.

**Q8.** Can a consumer fetch a producer's configuration via `project(":producer").configurations[...]` and resolve it in a task action?

**Answer:** No. That is unsafe cross-project access according to Gradle; use a project dependency and the consumer's own resolver.

**Q9.** Do the `debug` and `release` ZIPs need to be published to a Maven repo in the demo?

**Answer:** No. This is cross-project artifact exchange inside the same build; consumer uses `project(":producer")` directly.

**Q10.** To expose feature variants to external consumers, is creating a `consumable` configuration alone enough?

**Answer:** No. You must integrate the variant into a publishable component and publish proper metadata; Gradle Module Metadata captures richer details than Maven POMs.

**Q11.** When `mode=staging` has no producer variant, should you fall back to the release ZIP path to avoid errors?

**Answer:** No. Either fail loudly or define a documented, tested compatibility/normalization policy.

**Q12.** Do `maxParallelForks` or `--parallel` replace variant matching?

**Answer:** No. Those control task/test scheduling and parallelism, whereas variant matching selects **the artifact matching the contract**.

**Q13.** How does a feature variant's capability differ from an attribute?

**Answer:** A capability expresses what functionality a component provides and detects conflicts/optional features; an attribute describes characteristics of a variant to match consumer requests.

**Q14.** If a consumer needs `:library`'s `runtimeElements`, should it specify that name directly?

**Answer:** Normally no. The Java plugin already configures `runtimeClasspath` attributes; use a project dependency and let Gradle pick the variant automatically.

## 27. Checklist for Reviewing a Cross-Project Artifact Contract

- [ ] Producer and consumer belong to the same settings build; `include("producer", "consumer")` is valid.
- [ ] Producer has an artifact-creating task with explicitly modeled inputs/outputs.
- [ ] Outgoing artifacts are attached to a consumable configuration via a task/output provider carrying provenance.
- [ ] Consumable configurations are never used to resolve dependencies.
- [ ] Dependency declarations stay in a declarable bucket; resolution happens in a resolvable config.
- [ ] Attributes share identical names/types and valid values across producer and consumer.
- [ ] No hardcoded `../producer/build/...` paths in the consumer.
- [ ] Never grab another project's `Project.configurations` to resolve manually.
- [ ] Never call `dependsOn` on a producer task when an artifact dependency suffices.
- [ ] Consumer tasks take `FileCollection`/`Provider` so Gradle preserves the task graph.
- [ ] When switching variants into the same output directory, use `Sync` or clean explicitly.
- [ ] Diagnostics via `outgoingVariants`, `resolvableConfigurations`, and dependency graphs are verified.
- [ ] Negative tests exist for missing or incompatible variants.
- [ ] Never attach Java usage/category attributes to a non-Java-library ZIP.
- [ ] Understand when to use standard Java components vs. custom variants.
- [ ] Distinguish project dependencies from publishing Maven/Gradle metadata.
- [ ] Run clean builds and consumer tests with at least two attribute values.

## 28. Official Documentation

- [Gradle — How to Share Artifacts Between Projects](https://docs.gradle.org/current/userguide/how_to_share_outputs_between_projects.html): producer consumable variants, consumer declarable/resolvable configurations, attributes, task output artifacts.
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): three roles (`declarable`/`resolvable`/`consumable`), factory APIs, `extendsFrom`, and unsafe resolution.
- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): variant-aware resolution, compatibility/disambiguation, and diagnostics.
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html): standard/custom attributes, compatibility rules, matching.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): always publish attributes, avoid naming configurations directly and unsafe patterns.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): `project(":...")` dependencies and task ordering.
- [Gradle — Creating Feature Variants](https://docs.gradle.org/current/userguide/how_to_create_feature_variants_of_a_library.html): Java feature variants, capabilities, and metadata publishing.
- [Gradle — Artifact Resolution](https://docs.gradle.org/current/userguide/artifact_resolution.html): resolvable configurations, artifacts, and Gradle APIs.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): metadata for variants/capabilities when publishing artifacts outside the build.