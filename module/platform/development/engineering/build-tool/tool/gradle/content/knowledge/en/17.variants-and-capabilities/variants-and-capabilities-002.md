# Consumable Configuration and Resolvable Configuration in Gradle

## 1. Ask the Right Question: Does the Project Need to "Receive" or "Provide" Artifacts?

A Gradle `Configuration` is not simply a list of JARs. It is part of the **dependency and variant management model**, telling Gradle:

- **Which dependencies** does the project want to use?
- **How to resolve dependencies into concrete files/artifacts** for compile, runtime, or a task?
- **Which artifacts/variants to publish** so other projects can select them when depending on this project?

The two roles in the title are:

- **Resolvable configuration**: the *consumer* side; Gradle is allowed to **resolve** the dependency graph into a set of files/artifacts matching the consumer's requirements.
- **Consumable configuration**: the *producer* side; the project **publishes a variant**, typically with artifacts, metadata, dependencies, attributes, and capabilities, for other projects to select.

In modern Gradle there is also an essential third role:

- **Declarable configuration** (*dependency scope*): a **bucket for declaring dependencies** that does not itself directly resolve or publish variants. Examples include `implementation`, `api` (with `java-library`), and `testImplementation`.

**The right mental model:** **declarable → resolvable → consumable variant of the target project/module**. The consumer selects a variant offered by the producer based on attributes/capabilities, rather than necessarily matching by identical *configuration names*.

For example, `:app` declares `implementation(project(":lib"))`: Gradle uses `:app`'s `compileClasspath` or `runtimeClasspath` to resolve. On `:lib`, the `java-library` plugin can publish `apiElements` and `runtimeElements`. Gradle selects the appropriate variant via attributes without requiring `:app` to call `configurations.getByName("runtimeElements").resolve()` on the other project.

## 2. Three Configuration Roles and Their Corresponding Flags

Core properties of `Configuration`:

- `canBeDeclared`: can it be used as a place to **declare dependencies**?
- `canBeResolved`: can it **resolve a dependency graph** into files/artifacts?
- `canBeConsumed`: can it be **published/consumed by other projects** as an outgoing variant?

| Role | `canBeDeclared` | `canBeResolved` | `canBeConsumed` | Example |
| --- | --- | --- | --- | --- |
| Declarable / dependency scope | `true` | `false` | `false` | `implementation`, `testImplementation` |
| Resolvable / consumer | `false` | `true` | `false` | `compileClasspath`, `runtimeClasspath` |
| Consumable / producer | `false` | `false` | `true` | `apiElements`, `runtimeElements` |
| Legacy mixed roles | Multiple flags may be `true` | Multiple flags may be `true` | Multiple flags may be `true` | Avoid this pattern in new designs |

Older Gradle mechanisms allowed multi-role configurations, but **today's best practice is one clear role per configuration**. This prevents resolving in the wrong place, accidentally exposing internal classpaths, or creating ambiguous variants.

### Reading syntax in Groovy and Kotlin

**Kotlin DSL — properties on an existing Configuration:**

```kotlin
configurations.named("runtimeClasspath") {
    // Kotlin DSL property backed by Java boolean getters:
    isCanBeResolved = true
    isCanBeConsumed = false
    isCanBeDeclared = false
}
```

**Groovy DSL — same meaning:**

```groovy
configurations.named('runtimeClasspath') {
    canBeResolved = true
    canBeConsumed = false
    canBeDeclared = false
}
```

These snippets **only illustrate property names** of a configuration whose role is already established. **You do not need and should not modify the flags of configurations created by the Java plugin** in normal builds. Use the corresponding factory APIs when creating new configurations yourself.

Some APIs/flags have changed across Gradle versions; check your project's **Gradle Wrapper** version when using newer syntax.

## 3. A Configuration Is Not a Repository, Task, or the Artifact Itself

| Object | Role |
| --- | --- |
| `Configuration` | Groups dependencies/attributes/variants and defines whether the role is declaring, resolving, or publishing. |
| `Dependency` | A relationship stating "I need this module/project/file", e.g., `project(":lib")` or `org.example:tool:1.0`. |
| `Repository` | Source where Gradle finds metadata and files of external modules, e.g., Maven Central. |
| `Task` | Performs work such as compiling, packaging a JAR, or generating a ZIP. |
| `Outgoing artifact` | File provided by a producer alongside a consumable variant. |
| `Attribute` | Property describing a variant's need/capability, such as `org.gradle.usage=java-runtime`. |
| `Capability` | Functional/component identity provided by a variant, used to select features or resolve competing providers. |

A **resolvable configuration** does not itself download files until an operation requiring resolution occurs. A **consumable configuration** does not mean Gradle immediately uploads a JAR to Maven: it only publishes an outgoing variant to the dependency resolution system; **publishing to an external repository** requires appropriate publishing plugins and configuration.

## 4. Using the Java Plugin to See the Three Roles in Practice

The `java-library` plugin creates a fairly complete model out of the box, so most Java projects **do not need to manually create** `apiElements`, `runtimeElements`, or `compileClasspath`.

| Java / Java Library Configuration | Role | Main meaning |
| --- | --- | --- |
| `api` (java-library) | Declarable | Libraries needed for the public API exposed to consumers when appropriate. |
| `implementation` | Declarable | Libraries used in internal implementation. |
| `runtimeOnly` | Declarable | Dependencies needed only at runtime. |
| `testImplementation` | Declarable | Dependencies for test code. |
| `compileClasspath` | Resolvable | Set of artifacts Gradle needs for Java compilation. |
| `runtimeClasspath` | Resolvable | Set of artifacts needed at runtime. |
| `testCompileClasspath` | Resolvable | Test compile classpath. |
| `testRuntimeClasspath` | Resolvable | Test runtime classpath. |
| `apiElements` (java-library) | Consumable | API variant that consumers can use to compile against. |
| `runtimeElements` | Consumable | Runtime variant that consumers can use at execution time. |

Do not think "`runtimeElements` contains every file the project itself uses at runtime." It is an **outgoing variant** belonging to the producer project. The project that needs to run code uses **its own** `runtimeClasspath` to resolve dependencies and receive compatible variants from producers.

### 4.1. Visualizing both sides

```text
Project :app (consumer)                     Project :lib (producer)
┌─────────────────────────┐                ┌──────────────────────────┐
│ dependencies            │                │ dependencies             │
│ implementation(:lib)    │                │ api, implementation      │
│     [declarable]        │                │      [declarable]        │
│           │             │                │            │             │
│  compileClasspath      │  --select----> │ apiElements              │
│     [resolvable]        │   attributes   │      [consumable]        │
│           │             │                │                          │
│   Java compiler        │                │ runtimeElements          │
│                        │  --select----> │      [consumable]        │
│  runtimeClasspath      │   attributes   │                          │
│     [resolvable]        │                │ outputs of :lib          │
└─────────────────────────┘                └──────────────────────────┘
```

This is an explanatory model. In real Gradle builds there can be **secondary variants** such as a classes directory instead of a JAR, additional plugin-created variants, and multiple metadata/attribute matching steps. Do not assert that every compile always requires producing `lib.jar`.

## 5. How Does a Resolvable Configuration Select a Consumable Variant?

Gradle applies **variant-aware dependency resolution**. A *consumer* has requested attributes, while each *producer variant* publishes a set of attributes/capabilities. Gradle finds **compatible** variants and then applies selection/disambiguation rules when multiple candidates exist.

Common JVM ecosystem attributes:

| Attribute | Example values | Meaning |
| --- | --- | --- |
| `org.gradle.usage` | `java-api`, `java-runtime` | Whether the consumer needs the API for compile or runtime. |
| `org.gradle.category` | `library`, `documentation`, `platform` | Component category. |
| `org.gradle.libraryelements` | `jar`, `classes` | Form of the library artifact. |
| `org.gradle.dependency.bundling` | `external`, `embedded` | How dependencies are packaged/used. |
| `org.gradle.jvm.version` | `17` | Java compatibility level of the variant. |
| Custom attribute | `com.example.artifact.kind=report` | Distinguishes specialized artifacts defined by a team. |

**Two common misconceptions to avoid:**

1. **Configuration names are not the primary matching rule.** `runtimeClasspath` on the consumer does not match "by name" with `runtimeElements`. Gradle selects by attributes/capabilities and ecosystem rules.
2. **Attribute matching is not just exact string equality.** Some attributes have compatibility and preference rules, such as `Usage` semantics in the Java ecosystem. For a custom String attribute without defined rules, a different value is treated as incompatible; to allow fallbacks, declare appropriate rules.

With a module offering `apiElements` and `runtimeElements`, compilation typically requests `java-api` while runtime requests `java-runtime`. Gradle uses producer metadata and consumer requirements to choose.

### 5.1. Capability differs from attribute

Attributes describe *variant characteristics*, whereas capabilities express the *feature/functionality provided*. A module usually has a default capability based on group/name/version. A variant can also declare additional capabilities to represent features or prevent two competing implementations from being selected simultaneously.

**Not every consumable configuration automatically gets an independent capability.** Variants of the same component typically share the default capability. If multiple outgoing variants share identical attributes and capabilities, Gradle may be unable to distinguish them. Design distinct variants with meaningful attributes, or separate capabilities when the functionality truly differs.

## 6. Creating Role-Specific Configurations with Factory APIs

In recent Gradle versions, `ConfigurationContainer` provides role-specific factories:

- `configurations.dependencyScope("...")` creates a **declarable** configuration.
- `configurations.resolvable("...")` creates a **resolvable** configuration.
- `configurations.consumable("...")` creates a **consumable** configuration.

These factories are documented by Gradle as **incubating APIs** at the time of writing, so check your Wrapper version before using them in builds/plugins that need to support multiple versions.

**Kotlin DSL — illustrating a custom set of configurations:**

```kotlin
val reportDependencies =
    configurations.dependencyScope("reportDependencies")

val reportFiles = configurations.resolvable("reportFiles") {
    extendsFrom(reportDependencies.get())
}

configurations.consumable("reportElements")
```

**Groovy DSL:**

```groovy
def reportDependencies =
    configurations.dependencyScope('reportDependencies')

def reportFiles = configurations.resolvable('reportFiles') {
    extendsFrom(reportDependencies.get())
}

configurations.consumable('reportElements')
```

Here all three names belong to the current project and **only express roles**; they are not yet enough for a file-sharing workflow to operate. A resolvable configuration needs appropriate dependencies/attributes; a consumable configuration needs **attributes and outgoing artifacts**. The hands-on section below adds all remaining parts.

### 6.1. Why use extendsFrom?

`extendsFrom` makes one configuration **inherit dependency declarations** and some information from the extended configuration. In the example:

```text
reportDependencies (declarable)
       |
       | extendsFrom — read from reportFiles's perspective
       v
reportFiles (resolvable)
       |
       +-- resolve into artifacts/files
```

`extendsFrom` does not merge the two configurations into **the same object**, nor does it **automatically copy requested attributes** of the consumer. Neither does it replace publishing artifacts on the producer. You must define responsibilities and constraints clearly on each side.

A common mistake is calling `reportDependencies.resolve()`: it is a declarable configuration without the resolve role. Use the resolvable configuration `reportFiles` after it has inherited the dependency declarations.

### 6.2. Using older APIs when compatibility is needed

For Gradle versions without role-based factories, you can register a configuration and **explicitly set its flags**, for example:

**Kotlin:**

```kotlin
val reportFiles = configurations.register("reportFiles") {
    isCanBeResolved = true
    isCanBeConsumed = false
    isCanBeDeclared = false
}
```

**Groovy:**

```groovy
def reportFiles = configurations.register('reportFiles') {
    canBeResolved = true
    canBeConsumed = false
    canBeDeclared = false
}
```

These snippets only **define the role** and are not enough to resolve a project dependency. You must configure dependencies, attributes, and producer variants as shown in the next sections.

**Do not call `configurations.create("runtimeElements")` when the `java-library` plugin has already created a configuration with that name.** Do not register duplicates; use `configurations.named("runtimeElements")` to configure it further if truly needed.

## 7. First Complete Example: Java 17 Library and Application

This example demonstrates standard configurations created automatically by Gradle. It runs using core plugins without Maven Central or external dependencies.

### 7.1. Structure

```text
java-variants-lab/
├── settings.gradle.kts
├── lib/
│   ├── build.gradle.kts
│   └── src/main/java/demo/Greeter.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/Main.java
```

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "java-variants-lab"
include(":lib", ":app")
```

**`lib/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

**`lib/src/main/java/demo/Greeter.java`:**

```java
package demo;

public final class Greeter {
    private Greeter() {
    }

    public static String greeting() {
        return "Hello from lib";
    }
}
```

**`app/build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    implementation(project(":lib"))
}
```

**`app/src/main/java/demo/Main.java`:**

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greeting());
    }
}
```

### 7.2. Run and verify

Use the project's Gradle Wrapper and a compatible Java 17 JDK/toolchain. If a new project has no Wrapper yet but Gradle is installed, run `gradle wrapper` at the root once to generate the Wrapper.

```bash
./gradlew :lib:outgoingVariants --variant apiElements
./gradlew :lib:outgoingVariants --variant runtimeElements
./gradlew :app:resolvableConfigurations --configuration compileClasspath
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew -q :app:run
```

On Windows, use `gradlew.bat`. For `:app:run`, **the Java program's stdout** is:

```text
Hello from lib
```

### 7.3. What does each command prove?

- `:lib:outgoingVariants --variant apiElements` shows the **API variant** provided by `:lib`, including attributes like `org.gradle.usage=java-api`, capabilities, and artifacts.
- `:lib:outgoingVariants --variant runtimeElements` shows the producer's **runtime variant**. Attributes typically include `java-runtime` and JVM compatibility level.
- `:app:resolvableConfigurations --configuration compileClasspath` shows the app's **resolvable configuration** and requested attributes.
- `:app:resolvableConfigurations --configuration runtimeClasspath` does the same for runtime.
- `:app:dependencies --configuration runtimeClasspath` shows the dependency graph, where `:lib` is a project dependency.
- `:app:run` executes the application; Gradle selects the appropriate artifact/variant and ensures required producer tasks run.

**There is no need to invoke `:lib:jar` directly from the app's build script**: the project dependency and variant model let Gradle wire the appropriate producer tasks. In some cases compilation may consume the **classes directory secondary variant** instead of the JAR; this does not change `apiElements`'s role as an outgoing variant.

### 7.4. Equivalent Groovy DSL version

Replace the settings file with `settings.gradle`:

```groovy
rootProject.name = 'java-variants-lab'
include 'lib', 'app'
```

Replace `lib/build.gradle.kts` with `lib/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Replace `app/build.gradle.kts` with `app/build.gradle`:

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

dependencies {
    implementation project(':lib')
}
```

The two Java files **stay unchanged**. Use only one Gradle DSL flavor per build script in the exercise; do not mix Groovy and Kotlin `plugins` blocks in the same file.

## 8. Second Complete Example: Custom Consumable ZIP → Resolvable Configuration

This section shows how to **create your own** artifact variant instead of using the built-in Java plugin model.

The exercise has two projects:

- `:producer` provides a ZIP file containing `report.txt` on the **consumable configuration** `reportElements`.
- `:consumer` declares a project dependency in the **declarable** `reportDependencies`, then resolves it via the **resolvable** `reportFiles` and reads the ZIP.

To select the right variant, both producer and consumer use a custom attribute `com.example.artifact.kind` with value `report`. Since the demo producer has only one consumable configuration, matching rules are straightforward. This is a hands-on example on modern Gradle supporting the `dependencyScope`, `resolvable`, and `consumable` factories.

### 8.1. Structure and source files

```text
roles-lab/
├── settings.gradle.kts
├── producer/
│   ├── build.gradle.kts
│   └── report.txt
└── consumer/
    └── build.gradle.kts
```

`producer/report.txt` contains a single line:

```text
REPORT_OK
```

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "roles-lab"
include(":producer", ":consumer")
```

### 8.2. Producer Kotlin DSL — register task and publish variant

`producer/build.gradle.kts`:

```kotlin
import org.gradle.api.attributes.Attribute
import org.gradle.api.tasks.bundling.Zip

val reportKind =
    Attribute.of("com.example.artifact.kind", String::class.java)

// Task creating a ZIP from report.txt belonging to the producer project itself.
val reportBundle = tasks.register<Zip>("reportBundle") {
    archiveFileName.set("report.zip")
    destinationDirectory.set(layout.buildDirectory.dir("bundles"))
    from(layout.projectDirectory.file("report.txt"))
}

// Outgoing variant for other projects to consume.
configurations.consumable("reportElements") {
    attributes {
        attribute(reportKind, "report")
    }
}

// Attach the Zip task's artifact to the consumable configuration.
artifacts {
    add("reportElements", reportBundle)
}
```

**Explanation:**

1. `reportBundle` is a `TaskProvider<Zip>`. It produces `build/bundles/report.zip` when requested.
2. `configurations.consumable("reportElements")` publishes a variant, not used to resolve files in the producer itself.
3. `attribute(reportKind, "report")` indicates the variant represents artifact kind `report`.
4. `artifacts.add("reportElements", reportBundle)` attaches the Zip task output to the outgoing variant so Gradle knows which task produces the artifact when a consumer needs it. This is not a command to publish to Maven Central.
5. Because `java-library` is not applied in this demo producer project, it does not generate extra Java variants like `apiElements` and `runtimeElements` that could obscure the exercise.

### 8.3. Consumer Kotlin DSL — declare and resolve

`consumer/build.gradle.kts`:

```kotlin
import org.gradle.api.attributes.Attribute
import java.util.zip.ZipFile

val reportKind =
    Attribute.of("com.example.artifact.kind", String::class.java)

// Place solely for declaring dependencies.
val reportDependencies =
    configurations.dependencyScope("reportDependencies")

// Place that actually resolves dependencies into files.
val reportFiles = configurations.resolvable("reportFiles") {
    extendsFrom(reportDependencies.get())

    attributes {
        attribute(reportKind, "report")
    }
}

// Project dependency goes into the dependency scope; do not add directly
// to the producer's outgoing configuration.
dependencies {
    add("reportDependencies", project(":producer"))
}

// Read the ZIP only at execution time after Gradle resolves artifacts.
tasks.register("showReport") {
    val incoming = reportFiles.get()
    inputs.files(incoming)

    doLast {
        val archive = incoming.singleFile
        ZipFile(archive).use { zip ->
            val entry = zip.getEntry("report.txt")
                ?: error("Missing report.txt")
            val content = zip.getInputStream(entry)
                .bufferedReader(Charsets.UTF_8)
                .use { it.readText().trim() }

            println("Report: $content")
        }
    }
}
```

**Explanation:**

1. `reportDependencies` acts as **declarable**: collects the `:producer` project dependency.
2. `reportFiles` acts as **resolvable**; `extendsFrom(reportDependencies.get())` causes it to receive dependency declarations from the bucket.
3. `reportFiles` requests attribute `com.example.artifact.kind=report`. Gradle selects the `:producer` outgoing variant with a matching attribute.
4. `inputs.files(incoming)` declares task input files and preserves dependency tracking tied to the outgoing artifact. Gradle recognizes that `:producer:reportBundle` must run before the consumer reads the ZIP.
5. `ZipFile` is a JDK API. The execution block reads `report.txt` from the ZIP and prints its content without needing any Java libraries downloaded from the network.

**Note on configuration cache:** the example uses a simple `doLast` to illustrate the flow, rather than a standardized custom task type for production builds. For large builds requiring strict configuration cache and build cache compatibility, create a task class with `@InputFile`, `RegularFileProperty`, and `@TaskAction`, then wire inputs from the producer's outputs/providers.

### 8.4. Run and output

From `roles-lab` with the Wrapper:

```bash
./gradlew :producer:outgoingVariants --variant reportElements
./gradlew :consumer:resolvableConfigurations --configuration reportFiles
./gradlew :consumer:dependencies --configuration reportFiles
./gradlew -q :consumer:showReport
```

Stdout from the `showReport` action:

```text
Report: REPORT_OK
```

The artifact is written to `producer/build/bundles/report.zip` by default. A consumer **does not need to hardcode that path** in its build script: it requests project `:producer` and variant `report`; Gradle uses the producer's artifact metadata.

You can inspect the ZIP contents with an external unzip program if desired, though the lesson does not depend on the OS having an `unzip` command.

### 8.5. Equivalent Groovy DSL

Use **`settings.gradle`** (replacing Kotlin settings):

```groovy
rootProject.name = 'roles-lab'
include 'producer', 'consumer'
```

**`producer/build.gradle`:**

```groovy
import org.gradle.api.attributes.Attribute
import org.gradle.api.tasks.bundling.Zip

def reportKind = Attribute.of('com.example.artifact.kind', String)

def reportBundle = tasks.register('reportBundle', Zip) {
    archiveFileName.set('report.zip')
    destinationDirectory.set(layout.buildDirectory.dir('bundles'))
    from(layout.projectDirectory.file('report.txt'))
}

configurations.consumable('reportElements') {
    attributes {
        attribute(reportKind, 'report')
    }
}

artifacts {
    add('reportElements', reportBundle)
}
```

**`consumer/build.gradle`:**

```groovy
import org.gradle.api.attributes.Attribute
import java.util.zip.ZipFile

def reportKind = Attribute.of('com.example.artifact.kind', String)

def reportDependencies =
    configurations.dependencyScope('reportDependencies')

def reportFiles = configurations.resolvable('reportFiles') {
    extendsFrom(reportDependencies.get())
    attributes {
        attribute(reportKind, 'report')
    }
}

dependencies {
    add('reportDependencies', project(':producer'))
}

tasks.register('showReport') {
    def incoming = reportFiles.get()
    inputs.files(incoming)

    doLast {
        def zip = new ZipFile(incoming.singleFile)
        try {
            def entry = zip.getEntry('report.txt')
            if (entry == null) {
                throw new GradleException('Missing report.txt')
            }
            def content = zip.getInputStream(entry)
                .getText('UTF-8').trim()
            println "Report: $content"
        } finally {
            zip.close()
        }
    }
}
```

`report.txt` remains unchanged. The Groovy task output is also `Report: REPORT_OK`. Use **one** pair of settings/build scripts matching your chosen DSL to avoid conflicts during practice.

## 9. A Producer Can Publish Multiple Variants

In a Java library, `apiElements` and `runtimeElements` are built-in examples of multiple variants of the same component. A custom project can also provide:

- A ZIP containing raw reports.
- A ZIP of normalized reports.
- A JAR targeting Java 17 runtime.
- A variant with an additional feature and separate capability.

Each consumable configuration should be designed with **meaningfully distinct attributes**, and where appropriate **capabilities**, so consumers can select the right product. Do not register two consumable variants with the exact same attribute set and capability without a way to distinguish them; Gradle can report errors or ambiguous matching.

**Do not fall into thinking "adding a configuration = adding a discoverable variant."** Without attached artifacts or proper metadata/attributes, consumers may have no useful artifact to retrieve or may fail to find a matching variant.

### 9.1. Experiment by changing an attribute to observe the error

In `roles-lab`, if you change only the consumer:

```kotlin
// In consumer/reportFiles attributes (replacing "report"):
attribute(reportKind, "something-else")
```

while the producer still publishes `"report"`, resolving `reportFiles` will fail to find an outgoing variant matching the custom attribute as expected. You will see a message like **No matching variant of project :producer** or a description of incompatible attributes. This is an error experiment, **not a valid configuration**. Change it back to `"report"` after observing.

### 9.2. Do not use targetConfiguration as a default design

Older builds sometimes tried forcing the consumer to select a configuration by name, such as setting a dependency's target configuration. That goes against variant-aware matching and easily loses compatibility rules and metadata. For custom artifacts, prefer declaring meaningful attributes/capabilities on both sides rather than forcing consumers to know internal configuration names.

## 10. Consumable Does Not Mean "Loadable Like a FileCollection"

A common mistake is trying to obtain the project's own artifacts by calling `files` or `resolve` on a consumable configuration:

```kotlin
// Code illustrating a role error; do not run:
val outgoing = configurations.named("reportElements").get()
val files = outgoing.resolve() // reportElements is not resolvable
```

`reportElements` exists to publish artifacts; to inspect it, use `outgoingVariants` or `outgoing.artifacts`. If a task in the same project needs the generated file, usually pass the **producer task's output property / TaskProvider** instead of forcing a consumable configuration to resolve itself.

Conversely:

```kotlin
// Code illustrating a role error; do not run:
val incoming = configurations.named("reportFiles").get()
incoming.outgoing.artifact("output.zip") // Do not use a resolvable config as an outgoing variant.
```

`reportFiles` exists to receive a dependency graph and resolve it. If you want to provide an output to other projects, create **a separate consumable configuration**.

## 11. Declarable Should Not Be Resolved Directly Either

Java example:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

Here `implementation` is solely a declaration bucket. If you try calling:

```kotlin
// Incorrect approach; only illustrates the error:
val files = configurations.getByName("implementation").resolve()
```

Gradle will reject it because `implementation` is designed to be **non-resolvable**. To get a classpath, inspect the project's `compileClasspath` or `runtimeClasspath`. That `implementation` is not resolvable **does not mean** the Java plugin "ignores the dependency": the resolvable configurations already extend it via `extendsFrom` to collect dependencies.

`dependencies { implementation(...) }` and `configurations { implementation { ... } }` also mean different things: one **declares dependencies** into the configuration, while the other **configures the Configuration object itself**.

## 12. Resolution Timing and Performance Impact

When build scripts execute during the configuration phase, avoid **resolving an entire classpath eagerly** just to check a filename:

```kotlin
// Not recommended at top level of a build script:
val jars = configurations.getByName("runtimeClasspath").files
```

Accessing `.files` can trigger dependency resolution right during configuration. This forces Gradle to download metadata/artifacts prematurely, increases configuration time, and can break configuration cache compatibility.

Better practices:

- Keep `TaskProvider` and `Configuration`/`FileCollection` as configuration values passed to tasks.
- Declare inputs/outputs accurately; Gradle resolves when the task actually needs them.
- For production custom tasks, use `ConfigurableFileCollection`, `@Classpath` or `@InputFiles`, and provider/task wiring instead of `.files` at script level.
- Avoid `configurations.all { ... }` just to apply uniform changes; use `configurations.configureEach { ... }` or `configurations.named("...")`.
- Avoid overusing `getByName` to force realization of every configuration when registering a configuration action suffices.

**Distinguish two levels of laziness:** *configuration realization* creates/configures the Configuration object; *dependency resolution* computes the graph and reads metadata, often involving network calls and artifact downloads. A `Configuration` that has been realized has not necessarily resolved its dependencies.

## 13. Repositories and the Dependency Graph: What Is Needed and What Is Not?

A resolvable configuration can contain:

- External module dependencies like `"org.apache.commons:commons-lang3:3.17.0"`, which require an appropriate repository.
- Project dependencies like `project(":producer")`, which use that project's outgoing variants.
- Local file dependencies, using FileCollection, which do not go through a Maven repository in the sense of module resolution.

**A project's consumable configuration does not itself require a Maven repository for another project in the same build to select its variant.** In `roles-lab`, both the project dependency and the ZIP are in the local build; no `mavenCentral()` is needed.

Conversely, if you declare an external module in a declarable scope, a resolvable configuration extending that scope will require a module repository when Gradle performs resolution. **Plugin repositories** serve a different purpose and do not automatically supply repositories for external module dependencies.

## 14. Diagnostic Tools for Configurations and Variants

Useful reporting tasks in Gradle:

```bash
# List variants published by the producer project:
./gradlew :producer:outgoingVariants
./gradlew :producer:outgoingVariants --variant reportElements

# List resolvable configurations on the consumer:
./gradlew :consumer:resolvableConfigurations
./gradlew :consumer:resolvableConfigurations --configuration reportFiles

# Dependency graph on a resolvable configuration:
./gradlew :consumer:dependencies --configuration reportFiles

# For Java app/lib:
./gradlew :lib:outgoingVariants --variant apiElements
./gradlew :lib:outgoingVariants --variant runtimeElements
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
```

Run the commands matching the **corresponding exercise**: `producer/consumer` belong to `roles-lab`; `lib/app` belong to `java-variants-lab`. All four projects do not need to exist together in one build.

### 14.1. Reading outgoingVariants output

The report can show:

- **Variant name**: e.g., `runtimeElements` or `reportElements`.
- **Capabilities**: default capability and any additional capabilities.
- **Attributes**: requirements satisfied by the variant, such as `org.gradle.usage`.
- **Artifacts**: JAR/ZIP or published output paths.
- **Secondary variants**: auxiliary artifact forms Gradle can also select.

If a custom configuration has no attributes, Gradle may mark it as unsuitable for variant-aware selection. Declare at least one meaningful attribute instead of relying on legacy selection "by name."

### 14.2. Reading resolvableConfigurations output

The report can show:

- Name of the resolvable configuration (`compileClasspath`, `reportFiles`, etc.).
- Attributes requested by the consumer.
- Parent/inherited configurations (`extendsFrom`).
- Description or related variant selection details.

Do not expect identical fixed stdout across reporting commands: formatting depends on Gradle and plugin versions. Only **the actual run outputs of the two Java/ZIP examples** are given verbatim in their respective sections.

### 14.3. Using dependencyInsight on conflicts

For a Java build with external modules:

```bash
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

This command is only useful when project `:app` actually has module `commons-lang3` in the inspected configuration; in the small Java exercise in section 7 (which only has project dependency `:lib`), the command will not find that dependency. In real projects, substitute the module name being investigated.

## 15. Common Configuration Design Mistakes

| Symptom | Common cause | How to check and fix |
| --- | --- | --- |
| `Resolving dependency configuration 'implementation' is not allowed` | Tried to resolve a declarable configuration. | Use `compileClasspath`/`runtimeClasspath` or create a resolvable configuration with `extendsFrom`. |
| `Resolving dependency configuration 'reportElements' is not allowed` | Tried to resolve a consumable configuration. | This is an outgoing variant; use `outgoingVariants` to inspect it, and a resolvable config on the consumer. |
| Consumer reports **No matching variant** | Incompatible attributes/capabilities, or no consumable variant/suitable artifact. | Compare producer `outgoingVariants` with consumer `resolvableConfigurations`. |
| **Cannot choose between variants** | Multiple variants match without a distinguishing criterion. | Add meaningful attributes/capabilities; avoid duplicate variants. |
| Consumer sees variant but gets no file | Forgot `artifacts.add(...)` or misconfigured artifact provider. | Check the Artifacts section in `outgoingVariants` and producer task outputs. |
| Consumer task reads ZIP before it is created | Wired file path manually without task dependency. | Publish artifact from TaskProvider or wire output Provider, and declare task input. |
| `Could not find ...` external module | Missing repository/module/version or network error. | Check `repositories`, coordinates, `dependencies`, and credentials. |
| `No matching variant ... JVM version` | Producer builds a Java target incompatible with the consumer's JVM. | Adjust Java toolchain/target per policy or select a compatible variant. |
| Calling `dependencyScope(...)` causes syntax error | Gradle Wrapper too old to support the factory. | Check version and use `configurations.register` + appropriate flags if needed. |
| `Cannot add a configuration with name ...` | Name collides with a configuration created by a plugin. | Use `configurations.named(...)` for existing configurations; do not create twice. |
| `implementation(project(":lib"))` compiles fail to find class | Wrong project path/Java source, incompatible variant, or wrong dependency scope. | Check settings, `:lib:outgoingVariants`, compileClasspath, and source paths. |
| Build is slow due to downloading artifacts at configuration | Accessing `.files`/`resolve()` too early. | Switch to lazy task inputs/Providers and avoid eager resolution. |

## 16. Workflow for Designing a Custom Variant Properly

1. **Identify the artifact the producer creates:** JAR, ZIP, JSON report, schema, or what resource?
2. **Register the producer task** with `tasks.register` and clearly managed outputs.
3. **Create a consumable configuration** using `configurations.consumable("...")`, choosing attributes/capabilities that accurately represent the artifact.
4. **Attach the outgoing artifact** via a task provider or properly modeled output to preserve task dependency tracking.
5. **On the consumer, create a declarable scope** via `configurations.dependencyScope("...")`; declare dependencies with `add("scopeName", project(":producer"))` or the appropriate API.
6. **Create a resolvable configuration** via `configurations.resolvable("...")`, calling `extendsFrom` on the declarable scope and configuring compatible attributes.
7. **Pass the configuration as a task input**; avoid resolving files at configuration time unless truly necessary.
8. **Run the reports** `outgoingVariants`, `resolvableConfigurations`, and `dependencies`, then execute the actual task.
9. **Run a negative test** by changing an attribute to observe the matching failure, then revert it.
10. **Verify production build requirements:** build/configuration cache, published metadata, credentials, variant compatibility tests, Java version, and organizational policy.

## 17. Quick Summary

| Question | Answer |
| --- | --- |
| Want to **declare** a library dependency? | Declarable/dependency scope, e.g., `implementation`. |
| Want to **obtain a classpath/artifact set**? | Resolvable configuration, e.g., `runtimeClasspath`. |
| Want to **let other projects consume an artifact**? | Consumable configuration, e.g., `runtimeElements` or custom `reportElements`. |
| Do "matching names" make Gradle select the right artifact? | No. Variant-aware selection relies primarily on attributes/capabilities/rules, not just names. |
| Does `extendsFrom` create artifacts? | No. It forwards dependency declarations; artifacts are supplied by producers. |
| Does `consumable` automatically upload artifacts to Maven? | No. Publishing to external repositories is a separate process. |
| Should the same configuration both resolve and be consumed? | Not in new designs; keep roles cleanly separated. |
| How to inspect? | `outgoingVariants`, `resolvableConfigurations`, `dependencies`, and running the actual tasks. |

**Core takeaway:** `consumable` belongs to the **variant-providing** side, `resolvable` belongs to the **selecting and artifact-fetching** side, and `declarable` belongs to **collecting dependency requests**. When the three roles are cleanly separated and attributes are designed clearly, Gradle can choose the right product across projects, wire producer/consumer tasks, and explain variant errors with built-in reports.

### Official Gradle Documentation

- [Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html) — three roles, flags, and `dependencyScope`/`resolvable`/`consumable` APIs.
- [Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html) — matching, compatibility, and viewing variants.
- [Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html) — standard attributes and custom schemas.
- [How to Share Artifacts Between Projects](https://docs.gradle.org/current/userguide/how_to_share_outputs_between_projects.html) — producer/consumer, outgoing artifacts, attributes, and project dependencies.
- [Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html) — designing configurations with attributes and avoiding mixed roles.
- [Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — `api`/`implementation`, `apiElements`/`runtimeElements` in the JVM.
