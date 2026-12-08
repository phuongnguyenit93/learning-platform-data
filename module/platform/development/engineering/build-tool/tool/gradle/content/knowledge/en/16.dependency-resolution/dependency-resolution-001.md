# The Dependency Resolution Process in Gradle: From Declaration to Component, Variant, and Artifact

## 1. Lesson Objectives

When you write a line like:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

you have **not yet** specified a specific JAR file. You are declaring a **dependency request** on a configuration. From that request, Gradle needs to determine the component version, transitive dependencies, the appropriate usage (variant), and finally the actual input files (artifacts) for the compiler or runtime.

To understand this properly, distinguish the following concepts:

- **Dependency declaration / dependency request:** a request requiring a module/project and its accompanying conditions (version, constraint, attributes, capability, exclusions...).
- **Module:** a unit identified by `group:name` in a Maven/Ivy repository; a module can have many versions.
- **Component:** a specific version of a module, such as `org.apache.commons:commons-lang3:3.17.0`; a component can also be a project component in a multi-project/composite build.
- **Variant:** a way in which a component can be consumed, for example Java API for compilation, Java runtime for execution, platform, debug/release, source/javadoc, or OS target. A variant has **attributes**, and may have its own **capabilities**, dependencies, and artifacts.
- **Artifact:** a concrete file such as a JAR, AAR, ZIP, classes directory, metadata output, or a transformed artifact.
- **Configuration:** the Gradle model that defines where dependencies are declared, where a consumer requests a set of files, or where a producer publishes variants.
- **Resolution result:** the outcome in which Gradle selects components/variants and subsequently the required artifacts; it is not synonymous with the literal strings declared in `dependencies`.

**Verification goal:** Be able to explain why for the same `project(':engine')`, `compileClasspath` can select `apiElements` while `runtimeClasspath` selects `runtimeElements`, and why two configurations can yield **different sets of files as well as different sets of transitive dependencies**.

This lesson uses Gradle **Groovy DSL** (`settings.gradle`, `build.gradle`), Java 17+ examples, and the Gradle Wrapper. On Linux/macOS run `./gradlew`; on Windows PowerShell use `.\gradlew.bat`. Library versions in the examples are for illustration only and do not imply the latest version.

## 2. The Big Picture: Two Main Resolution Phases

According to Gradle's official model, dependency resolution consists of two major groups of work:

1. **Graph resolution:** builds the graph from dependency requests, reads metadata, resolves versions/components, selects compatible variants by attributes, and traverses the dependencies of those variants.
2. **Artifact resolution:** from the selected components/variants, selects the right artifact set and retrieves the files actually needed by the consuming task; sometimes Gradle uses **artifact transforms** to produce the requested artifact format.

~~~text
build.gradle / settings.gradle / plugin
          |
          v
dependencies { implementation 'g:n:v' }
          |
          v
Resolvable configuration
(compileClasspath / runtimeClasspath / testRuntimeClasspath / ...)
          |
          v
GRAPH RESOLUTION
  + repository + module metadata
  + component/version selection, constraints, conflicts
  + variant selection: attributes, capabilities
  + transitive dependencies of each variant
          |
          v
Resolved component + selected variants graph
          |
          v
ARTIFACT RESOLUTION
  + select artifact set matching requested attributes
  + run transform chain if needed and registered
  + download/read cached artifacts or retrieve project outputs
          |
          v
FileCollection / ArtifactCollection
          |
          +--> JavaCompile
          +--> Test / JavaExec
          +--> Jar, Copy, analysis tool, custom task...
~~~

Key points to note:
- **Selecting a component is not selecting a file.** Gradle can know the component/version and graph without having downloaded all JARs yet.
- **Variant selection is part of graph resolution.** Artifact resolution can select the appropriate **artifact set / secondary variants** on an already selected node.
- **The same module/version** can provide different artifact and dependency sets for different needs.
- **Resolution can be lazy.** Declaring a dependency does not necessarily trigger network calls immediately; resolution occurs when a resolvable configuration is consumed (for example, when the compiler needs the classpath).
- **Each resolvable configuration is its own context.** `compileClasspath` and `runtimeClasspath` can resolve to different graphs; you should not assume a single dependency graph is used for every task.

## 3. Configuration: Declaring, Requesting, and Publishing Variants

Before discussing components, you need to know that **configurations have three roles**:

| Role | Meaning | Java Example |
| --- | --- | --- |
| **Declarable (dependency scope)** | Where you **declare** dependencies/constraints | `api`, `implementation`, `compileOnly`, `runtimeOnly`, `testImplementation` |
| **Resolvable (consumer)** | Where Gradle **resolves** requests into a graph and files; carries requested attributes | `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, `testRuntimeClasspath` |
| **Consumable (producer)** | Where a project **provides** variants to another project/consumer | `apiElements`, `runtimeElements` |

In modern Gradle, each configuration should have **one primary role**. The related flags are `canBeDeclared`, `canBeResolved`, and `canBeConsumed`. Gradle already provides appropriate configurations via the Java/Java Library plugins; do not manually set flags on standard configurations if you do not yet understand the model.

### 3.1. `implementation` Is Not `compileClasspath`

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'org.apache.commons:commons-lang3:3.17.0'
    implementation 'org.slf4j:slf4j-api:2.0.13'
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.13'
}
~~~

This is a **snippet** that requires `repositories { mavenCentral() }` to resolve external dependencies and a build with the appropriate Java plugin.

- `api` and `implementation` are **declaration sites** for dependencies.
- `compileClasspath` can request both `api` and `implementation` of the project itself to **compile** the project's code.
- `runtimeClasspath` needs dependencies used at runtime, including `runtimeOnly`.
- When **another project consumes** this library, `apiElements` exposes the API dependencies needed for consumer compilation, while `runtimeElements` exposes the dependencies needed for consumer runtime.
- A dependency in a library's `implementation` **does not leak** onto a consumer's compile classpath as API, but it is used when the consumer runs and therefore appears in the runtime graph when appropriate.

**Do not run `configurations.implementation.resolve()` just because you declared dependencies there.** `implementation` has the declarable role; inspect `compileClasspath` or `runtimeClasspath` instead.

### 3.2. Important Relationship Model

~~~text
Producer (:engine, java-library)
    api ----------------------+
    implementation ---------+ |
    runtimeOnly -----------+| |
                           || |
    apiElements <----------+? |  only propagates api dependencies to consumer compile
    runtimeElements <--------+--+  propagates runtime-required deps to consumer runtime

Consumer (:app)
    implementation project(':engine')
          |
          +--> compileClasspath: requests java-api
          |        -> selects :engine apiElements
          |
          +--> runtimeClasspath: requests java-runtime
                   -> selects :engine runtimeElements
~~~

The diagram shows the **general rule**, not Gradle's exact internal logs; variants also have other attributes/artifact sets and dependencies determined by plugins. To understand actual behavior, observe the **requested attributes** from the consumer and the **offered attributes** from the producer.

## 4. From Dependency Declaration to Module/Project Request

In Groovy DSL, many types of dependencies are all **requests**:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    implementation project(':engine')
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
~~~

- **External module dependency:** `group:name:version` is looked up across repositories and metadata. A module may lack sufficient metadata or artifacts, causing resolution to fail.
- **Project dependency:** `project(':engine')` requests an output provided by another project in the build; Gradle must select a **variant** from that project's consumable configurations.
- **Platform/BOM dependency:** specifies constraints or alignment rather than necessarily providing a JAR; usually written as `implementation platform('g:bom:v')`.
- **File dependency:** references files directly, such as `implementation files('libs/local.jar')`; this has less metadata and does not automatically know transitive dependencies like module metadata. Avoid treating it as fully equivalent to an external module.
- **Constraint:** affects version selection of a module appearing in the graph, but does not always pull the module into the graph on its own like a regular dependency.

### 4.1. Module vs. Component

| Name | Example | What It Tells You |
| --- | --- | --- |
| Module | `org.slf4j:slf4j-api` | Library by group/name, version not yet determined |
| Dependency selector | `org.slf4j:slf4j-api:2.0.13` | Version requested on a graph edge |
| Selected component | `org.slf4j:slf4j-api:2.0.17` | Final version selected by Gradle after evaluating requests and rules (illustrative example) |
| Selected variant | `runtimeElements` or variant inferred from metadata | Part of the component that satisfies consumer needs |
| Resolved artifact | `slf4j-api-2.0.17.jar` | An actual file used after artifact resolution |

Do not take the illustrative version numbers in the table as the default outcome for any build. Gradle can only select a version that exists/is permitted according to repository metadata, version constraints, resolution strategy, and graph state. Reporting commands will show the **actual selected version**.

### 4.2. One Dependency Can Create Multiple Graph Edges

Suppose:
~~~text
:app
  ├── org.example:feature-a:1.0 -> org.example:shared:1.2
  └── org.example:feature-b:1.0 -> org.example:shared:1.4
~~~

The same module `org.example:shared` is requested at two versions. Gradle resolves the **version conflict** according to version selection rules; for ordinary version requests with no special constraints, it usually picks the higher compatible version. However, rich versions, `strictly`, constraints, platforms, rejection/force/rules, and module availability can alter the result or cause resolution to **fail**.

When Gradle selects a version, the graph may show edges redirected as `1.2 -> 1.4`. **Do not assume each edge represents a separate JAR.** A graph usually unifies the selected component per module within a resolution context, though there are separate variant/capability mechanisms that need to be observed thoroughly.

## 5. Metadata: The Source of Information for Building Components and Variants

Gradle needs metadata to know what dependencies, variants, attributes, and artifacts a component has.

| Metadata | Where Commonly Found | Descriptive Capability |
| --- | --- | --- |
| **Gradle Module Metadata** (`.module`) | Published modules/projects with Gradle metadata | Variants, attributes, capabilities, dependencies/constraints, per-variant artifacts |
| **Maven POM** (`.pom`) | Maven repositories | Dependencies with Maven scopes, optional/exclusions, parent/BOM; **does not fully represent Gradle variants** |
| **Ivy descriptor** (`ivy.xml`) | Ivy repositories | Configurations, artifacts/dependencies per the Ivy model |
| **Artifact-only metadata** | Repos or file sources lacking descriptors | Less information, harder to infer full transitive graph and variants |

When detailed metadata is available, Gradle uses it to determine **which variants are actually available**. For a traditional POM, Gradle can **infer synthetic compile/runtime variants** from Maven scopes; this does not mean the POM published full `apiElements`/`runtimeElements` like GMM.

### 5.1. What Does Component Structure Mean?

~~~text
Component: group:name:version
    |
    +-- Variant A: apiElements
    |      attributes: usage=java-api, category=library, ...
    |      dependencies: api dependencies
    |      artifacts: may be JAR/classes or corresponding artifact set
    |
    +-- Variant B: runtimeElements
           attributes: usage=java-runtime, category=library, ...
           dependencies: required api + implementation + runtimeOnly
           artifacts: JAR or other artifact sets
~~~

A variant can **have zero, one, or many artifacts** and **have zero or many dependencies**. For example, a platform variant usually provides constraints rather than an ordinary binary JAR. So never assume “1 component = 1 variant = 1 JAR”.

### 5.2. Repository Selection and “Where It Came From”

For a fixed module/version, Gradle inspects eligible repositories in **declaration order and content filters**, looks up metadata, and chooses the module source. Once a module's metadata is found in a repository, Gradle maintains source consistency for that module's artifacts; it does not arbitrarily fetch the JAR for the same component from a different repository just because the later repository has the file.

For a **dynamic version** such as `1.+` or `latest.release`, Gradle may need to aggregate version metadata from multiple repositories to find a version that satisfies the condition. This mechanism differs from when you request a specific version.

**Two easily confused caches:**
- **Dependency cache**: metadata, downloaded artifacts, and repository/version information that speed up resolution and support `--offline`.
- **Build cache**: outputs of cacheable **task executions**, such as compilation results. The dependency cache is not the place where all custom task outputs are stored directly.

A repository missing the module/version, missing metadata, incorrect credentials, or repository content filters excluding the group can all cause resolution to fail **before** the compiler runs.

## 6. Graph Resolution in Detail: What Does Gradle Do Before Obtaining Files?

A reasonable mental model according to Gradle logic:

1. A task needs `:app:compileClasspath` or `:app:runtimeClasspath`.
2. Gradle collects the **root dependencies** and requested **attributes** of that resolvable configuration.
3. For an external module, Gradle determines version/component candidates via repository metadata; for a project dependency, it locates the project component in the build.
4. Gradle evaluates **version conflicts**, constraints, rejects, capabilities/conflicts, and relevant rules.
5. For the selected component, it inspects the variants published by metadata/producer and selects a variant **compatible** with the consumer.
6. It adds the selected variant's dependencies to the graph and continues processing them (which may include modules already seen from another branch).
7. Once those edges and corresponding selections are resolved, it has a **resolved graph**; artifact download/selection is the next step when files are needed.

Because each variant has its own dependency set, variant selection **changes the transitive edges themselves**. This is why `:app:compileClasspath` of a Java library consumer does not necessarily see all the dependencies that `:app:runtimeClasspath` sees.

### 6.1. Version Conflict vs. Capability Conflict

- **Version conflict**: two edges request different versions of the **same module** (`g:n`); Gradle needs a suitable version selection per constraints/rules.
- **Capability conflict**: multiple components/variants provide the **same capability**. This could be two different implementations of the same API; Gradle needs to decide on one valid provider or report an error if there is not enough information to choose.

Do not equate capability with group/name. A capability has its own identity declared by the producer or via metadata/rules. The fact that two JARs happen to contain the same Java package **does not mean Gradle automatically detects a capability conflict** if they do not declare the corresponding capability.

### 6.2. Mechanisms That Influence Version Selection

| Mechanism | Role in the Graph |
| --- | --- |
| `constraints` | Introduces version requirements/conditions into the graph for a module when that module participates |
| `platform(...)` / BOM | Applies the set of constraints/alignment published by the platform |
| `strictly(...)` | Sets a stricter version requirement, which can cause a conflict leading to an error |
| `prefer(...)` / `require(...)` | Expresses version intent using the rich version DSL |
| `reject(...)` | Excludes disallowed versions |
| Dependency locking | Records and enforces resolved versions, enabling reproducible builds |
| Dependency substitution | Replaces a selector with another project/module according to rules (if used) |
| Component metadata rules | Adds/modifies component metadata, variants, and capabilities per policy |

**Do not use `force` as a cure-all for every conflict.** A conflict may reflect incompatible APIs or missing metadata; a forced version does not automatically make Java binary compatibility right.

## 7. Variant-Aware Resolution: Selecting by Attributes, Not Task Names

Imagine producer `:engine` has two variants:

~~~text
apiElements:
  org.gradle.usage = java-api
  org.gradle.category = library
  org.gradle.jvm.version = 17
  artifacts: API-facing output

runtimeElements:
  org.gradle.usage = java-runtime
  org.gradle.category = library
  org.gradle.jvm.version = 17
  artifacts: runtime-facing output
~~~

The real attribute set may also include `org.gradle.libraryelements`, `org.gradle.dependency.bundling`, target environment, or plugin-defined attributes. The example above only illustrates the meaning of the main attributes.

Consumer `compileClasspath` typically requests `Usage = java-api`; `runtimeClasspath` typically requests `Usage = java-runtime`. Gradle evaluates **candidate variants with compatible attributes**, then applies **disambiguation** rules if multiple compatible candidates exist.

### 7.1. Core JVM Attributes Table

| Attribute | Example Values | What It Represents |
| --- | --- | --- |
| `org.gradle.usage` | `java-api`, `java-runtime` | Whether compile API or runtime is needed |
| `org.gradle.category` | `library`, `platform`, `documentation` | Component/variant category |
| `org.gradle.jvm.version` | `8`, `11`, `17` | Corresponding JVM target/compatibility level |
| `org.gradle.libraryelements` | `jar`, `classes`, `resources` | Form of the library/secondary artifact |
| `org.gradle.dependency.bundling` | `external`, `embedded`, `shadowed` | Whether dependencies are external or bundled into the artifact |
| Other plugin attributes | Android build type/flavor, native OS/architecture | Specialized build context |

### 7.2. Compatible Does Not Necessarily Mean Identical

A producer generating Java 8 target bytecode can generally be consumed by a Java 17 consumer under the appropriate JVM compatibility rules. Conversely, a consumer requesting Java 11 cannot automatically use a library that only has a Java 17 target variant.

The process can include:
1. **Compatibility rules** filter out variants that cannot be consumed.
2. **Disambiguation rules** pick the best candidate when multiple variants remain.
3. If no suitable candidate exists, Gradle reports **No matching variant**.
4. If compatible candidates cannot be distinguished, it may report **ambiguous variants**.

Do not “fix” errors by blindly changing `implementation` to `api`; compare the attributes requested by the consumer with the attributes published by the producer. Commands like `outgoingVariants` and `dependencyInsight --all-variants` help you observe them.

### 7.3. Distinguishing Feature Variants from Source Sets or Classifiers

Feature variants/variants can have their **own capabilities**, their own dependencies, and their own artifacts. Publishing a classifier such as `sources` or `javadoc` does not automatically create an equivalent full variant-aware model. Gradle Module Metadata allows a producer to publish far more information than a plain Maven POM.

In Android and Kotlin Multiplatform, the same principles of attributes/capabilities apply, though the variant set is usually larger (build type, flavor, target, native architecture). Do not take the Java `apiElements`/`runtimeElements` example and conclude that every plugin has only those two variants.

## 8. Artifact Resolution: From Resolved Variants to Files

After the graph has selected components and variants, the consumer actually needs **files** for a task.

For example:
- `JavaCompile` needs the compile classpath as appropriate class directories/JARs.
- `Test` or `JavaExec` needs the runtime classpath.
- IDEs/documentation tools may want sources/Javadoc artifacts.
- Android tooling needs AAR/classes/resources/native libs depending on attributes.
- A plugin may request an artifact transformed into another format.

### 8.1. Variant Selection vs. Artifact-Set Selection

A selected variant can expose **multiple artifact forms** (secondary variants/artifact sets). For instance, the selected Java API variant of a producer project can provide a **classes directory** instead of a JAR when Gradle/plugin/consumer selects that consumption mode; at runtime it may take a JAR or another output depending on the mechanism and request.

Therefore, saying “`compileClasspath` selects `apiElements`” **does not guarantee** that the compile file set always contains a specific `engine.jar` file. You must inspect actual artifact selection.

### 8.2. Artifact Transforms

If an artifact set does not satisfy the attributes the consumer wants, Gradle can look for a **registered artifact transform chain** to produce the target format.

~~~text
Selected component / selected variant
        |
        v
Available artifact: foo.jar
        |
        | registered transform matching attributes
        v
Derived artifact: transformed/foo-processed.jar
        |
        v
Consumer task receives derived artifact
~~~

**Do not misunderstand a transform as a re-selector of versions/components.** Transforms generally operate at the **artifact** layer after graph resolution has decided the nodes. They do not invent new transitive dependencies or change module versions on your behalf.

If no suitable artifact set exists and no valid transform chain is available, artifact resolution can fail. A custom transform must also declare its inputs/outputs and attributes accurately so Gradle knows how to use and cache it properly.

### 8.3. Key APIs When Inspecting Programmatically

| API | Role |
| --- | --- |
| `Configuration.getIncoming().getResolutionResult()` | Accesses the resolved graph/components/variants; does not require downloading artifacts to obtain the graph |
| `ResolvedComponentResult` | Information about a selected component and graph relationships |
| `ResolvedVariantResult` | Information about a selected variant and its attributes |
| `ArtifactView` | Customizes artifact selection; can supply requested attributes/lenient/filter |
| `ArtifactCollection` | Metadata/objects of the resolved artifacts |
| `FileCollection` | Actual input files for a task, carrying dependency metadata/wiring depending on the source |

Older APIs such as `ResolvedConfiguration`/`ResolvedArtifact` are in maintenance mode; in new build logic, prefer `ResolutionResult`, `ArtifactView`, and appropriate Provider/FileCollection APIs.

**An important lifecycle note:** Do not eagerly resolve every configuration in top-level `build.gradle` just to `println`. Doing so can trigger premature network I/O, lock in the dependency graph too early, slow down the build, and cause safety errors when one project resolves another project's configuration. Use the built-in CLI report tasks or properly wired task/plugin code instead.

## 9. Complete Lab: Four Java 17 Projects Without a Maven Repository

This example uses **project dependencies** to observe the variant graph without downloading external libraries. The modules:

- `:contract` — defines the `Greeting` API.
- `:support` — internal implementation detail `Formatter`.
- `:engine` — Java library; exposes `contract` via `api`, hides `support` behind `implementation`.
- `:app` — Java application; only declares `implementation project(':engine')` directly.

The exact set of files produced by different projects may vary by task/Gradle version (classes dirs or JARs). This lab focuses on the **graph and variants**, without assuming every compile classpath contains JARs.

### 9.1. Full Structure

~~~text
resolution-lab/
├── settings.gradle
├── contract/
│   ├── build.gradle
│   └── src/main/java/demo/contract/Greeting.java
├── support/
│   ├── build.gradle
│   └── src/main/java/demo/support/Formatter.java
├── engine/
│   ├── build.gradle
│   └── src/main/java/demo/engine/Greeter.java
├── app/
│   ├── build.gradle
│   └── src/main/java/demo/app/App.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

**`settings.gradle`:**

~~~groovy
rootProject.name = 'resolution-lab'
include 'contract', 'support', 'engine', 'app'
~~~

Assume a JDK 17-compatible Gradle Wrapper and a JDK 17 discoverable by Gradle toolchain discovery; if you do not have a Wrapper yet, use an installed Gradle to run `gradle wrapper` once and keep the Wrapper files in the repository.

### 9.2. Producer API: `:contract`

**`contract/build.gradle`:**

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

**`contract/src/main/java/demo/contract/Greeting.java`:**

~~~java
package demo.contract;

public interface Greeting {
    String message();
}
~~~

`:contract` has Java library variants such as `apiElements`/`runtimeElements` for other projects to consume. Because the `Greeting` interface is public API, making it visible to consumers at compile time makes sense.

### 9.3. Implementation Helper Module: `:support`

**`support/build.gradle`:**

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

**`support/src/main/java/demo/support/Formatter.java`:**

~~~java
package demo.support;

public final class Formatter {
    private Formatter() {
    }

    public static String greeting(String name) {
        return "Hello " + name;
    }
}
~~~

`Formatter` is a helper class for `:engine`. In this example, the engine's public API **does not** use `Formatter` in any method signature; therefore, it does not need to leak onto `:app`'s compile classpath.

### 9.4. Library Using Both `api` and `implementation`: `:engine`

**`engine/build.gradle`:**

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    api project(':contract')
    implementation project(':support')
}
~~~

**`engine/src/main/java/demo/engine/Greeter.java`:**

~~~java
package demo.engine;

import demo.contract.Greeting;
import demo.support.Formatter;

public final class Greeter implements Greeting {
    @Override
    public String message() {
        return Formatter.greeting("Gradle");
    }
}
~~~

Reasons for the dependency declarations:
- `Greeting` appears in the **public API** of `Greeter`, because it is the interface that `Greeter` implements. Consumer projects need `:contract` when compiling against the `Greeting` type; that is an `api` dependency.
- `Formatter` is only used **inside the method body** of `Greeter`. Consumers do not need to compile directly against `Formatter`; `:support` is an `implementation` dependency.
- The application's runtime needs `Formatter` so that `Greeter.message()` executes successfully. Thus `:support` belongs in the runtime graph when a consumer runs the engine.

### 9.5. Consumer: `:app`

**`app/build.gradle`:**

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':engine')
}

application {
    mainClass = 'demo.app.App'
}
~~~

**`app/src/main/java/demo/app/App.java`:**

~~~java
package demo.app;

import demo.contract.Greeting;
import demo.engine.Greeter;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        Greeting greeting = new Greeter();
        System.out.println(greeting.message());
    }
}
~~~

`app` does not declare direct dependencies on `contract` or `support`. What ends up on the classpath depends on the selected variant of `:engine` and its transitive dependencies.

### 9.6. Running the Application

From the root directory:

~~~bash
./gradlew :app:run --quiet
~~~

**Exact stdout from the Java application:**

~~~text
Hello Gradle
~~~

The line above is printed by `App.main`. If Gradle downloads a JDK toolchain or outputs other environment logs, there may be messages outside the program's stdout; in this example there are no external plugins and no external dependencies declared.

If `:app:compileJava` cannot find `Greeting`, check `api project(':contract')` in engine and the source path/package. If runtime reports missing `Formatter`, check `implementation project(':support')` in engine and app's `runtimeClasspath`.

## 10. Observing the Graph and Selected Variants of the Example

The following commands only use reporting tasks provided by Gradle/Java plugins; there is no need to write intrusive custom model-debugging tasks.

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath

./gradlew :engine:outgoingVariants
./gradlew :engine:outgoingVariants --variant apiElements
./gradlew :engine:outgoingVariants --variant runtimeElements

./gradlew :app:resolvableConfigurations
./gradlew :app:dependencyInsight --configuration compileClasspath --dependency engine --all-variants
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency engine --all-variants
~~~

### 10.1. Predicting the Two Graphs

**Logical `:app:compileClasspath` graph (simplified diagram, not verbatim log):**

~~~text
:app:compileClasspath  [consumer usage=java-api]
    |
    +-- project :engine  [selected apiElements]
             |
             +-- project :contract  [api dependency]
             
There is no project :support on app's compile classpath.
~~~

**Logical `:app:runtimeClasspath` graph:**

~~~text
:app:runtimeClasspath  [consumer usage=java-runtime]
    |
    +-- project :engine  [selected runtimeElements]
             |
             +-- project :contract   [api dependency, also needed at runtime]
             |
             +-- project :support    [implementation dependency, needed at runtime]
~~~

Actual Gradle reports may add configuration names, deduplication markers, variant details, or task outputs; the key things to verify are:
1. App's `compileClasspath` **has `contract`** but **does not have `support`** due to the engine's `api`/`implementation` separation.
2. App's `runtimeClasspath` **has both `contract` and `support`**.
3. Engine provides variants with matching requested/offered attributes for both contexts.
4. `:app:run` succeeds because runtime has all required implementation dependencies.

### 10.2. `outgoingVariants` and `resolvableConfigurations` Inspect Both Ends of the Contract

- `:engine:outgoingVariants` is the **producer** perspective: which variants `:engine` is ready to provide, along with their attributes, capabilities, and artifacts.
- `:app:resolvableConfigurations` is the **consumer** perspective: which configurations are allowed to be resolved, requested attributes, and dependency scope sources.
- `dependencyInsight --all-variants` helps compare the selected variant against other variants when the command/Gradle version supports the full report.

This approach is more effective than just reading `dependencies` and jumping to conclusions about what file types the selected artifacts are. Graph CLI commands typically show dependency edges, while `outgoingVariants` adds information about producer variants/artifacts.

### 10.3. Trying to Change `api` to `implementation`

In `engine/build.gradle`, temporarily change:

~~~groovy
dependencies {
    implementation project(':contract')
    implementation project(':support')
}
~~~

Then run:

~~~bash
./gradlew :app:compileJava
~~~

**Mechanically expected outcome:** `:app` still uses the types `Greeting` and `Greeter`, but `Greeting` is no longer exposed by engine as an API dependency. Therefore, the consumer compile classpath **no longer has `contract`** via the engine dependency path; compilation can fail because `demo.contract.Greeting` cannot be found. This illustrates why a public API type must be exported with `api`. Restore `api project(':contract')` so the lab runs successfully.

Note: the exact javac error message and file/line depend on the Java version and how it reports a missing supertype, so do not assume a verbatim fixed error string.

## 11. Extension: Same Mechanism with an External Maven Module

The four-project example above isolates variant decisions **without network access**. For a real Maven module, add a **repository** and an external dependency to app.

**Only the addition to `app/build.gradle`:**

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation project(':engine')
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

Here:
- Gradle will look up metadata for the module `org.apache.commons:commons-lang3` from Maven Central when the corresponding configuration is resolved.
- Component version `3.17.0` is requested; Gradle could select a different version if there were conflicts/rules, though the lab project has no such constraints.
- The POM/GMM (if published by the module) describes dependencies/variants or lets Gradle infer compile/runtime variants; do not assume “the dependency line selects the JAR file directly”.
- App's `compileClasspath`/`runtimeClasspath` can select different variants or inferred variants according to usage.
- `:app:run` still prints `Hello Gradle` because `App` does not use Commons Lang; the JAR is declared to study metadata/resolution, and unused dependencies should not be kept in real projects.

Run:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
./gradlew :app:compileJava --info
~~~

**Warning:** Network access or an existing cache is needed to download the external dependency. The actual JAR file, download process, and logs may vary by Gradle version, repository metadata, and cache state. Do not treat `dependencies` as a command guaranteed to download every artifact; it primarily requests the graph/report.

### 11.1. Project Component vs. External Module Component

| Criterion | `project(':engine')` | `org.apache.commons:commons-lang3:3.17.0` |
| --- | --- | --- |
| Identity | Project path/component identifier | Selected group/name/version |
| Metadata | Variant model created by the project's plugins | GMM/POM/Ivy metadata from a repository |
| Artifact source | Task outputs of the project in the build | Repository, dependency cache, and/or transform |
| Transitive dependencies | `api`/`implementation`/`runtimeOnly` per chosen variant | Dependencies published/inferred per selected variant/metadata |
| Common errors | No matching variant, wrong plugin, wrong JVM target | Could not find module, credential/repo issue, conflict, missing artifact |

The same “graph/variant/artifact pipeline” applies to both, though the metadata source and where files come from differ.

## 12. Surprising Variant Matching Cases

### 12.1. Incompatible JVM Target

A library project publishes a variant targeting Java 17, while the consumer requests target Java 11:

~~~text
Consumer request: org.gradle.jvm.version = 11
Producer offers:  org.gradle.jvm.version = 17
~~~

Under JVM compatibility rules, a lower consumer target cannot automatically use a higher producer target. Gradle may report `No matching variant` before the Java compiler ever receives a classpath.

**How to check:** inspect `java.toolchain`/target compatibility of both projects, the configuration's requested attributes, and `outgoingVariants` on the producer. Do not arbitrarily change `sourceCompatibility` just to silence the error if the bytecode/API truly requires Java 17.

### 12.2. Wrong Category

A consumer requests a platform variant (`org.gradle.category=platform`), while the producer only provides a library binary variant. Gradle may fail to find a matching variant. Distinguish:

~~~groovy
dependencies {
    implementation 'com.example:library:1.0'
    implementation platform('com.example:platform-bom:1.0')
}
~~~

This is an **illustrative snippet** using hypothetical coordinates: `platform(...)` expresses the intent to consume **platform constraints**, not a library JAR. The configuration requires an existing repository/module to run.

### 12.3. Capability Conflict

Two modules may declare the same capability `com.example:logging-provider`. If the graph simultaneously requires both implementations and no rules resolve the choice, Gradle may report a conflict. You must choose one implementation or configure appropriate capability resolution; you cannot fix it by randomly deleting a JAR from `runtimeClasspath` after the graph has resolved.

### 12.4. Ambiguous Variants

A plugin defines two consumable configurations with the same attributes and no disambiguation rules. A consumer may receive an error stating it cannot select a single variant. **Different variant names alone are not enough** to decide. You must expose distinct attributes/capabilities and only those variants meaningful to consumers.

### 12.5. Missing Artifact Transform

The consumer requests an artifact type different from what the producer has available, and no transform is registered to go from source to target. In that case, artifact selection can fail **after** the component/variant has already been selected. Do not confuse this message with “module not found on Maven Central”.

## 13. Diagnostic Sequence When Gradle Does Not Resolve the Expected Classpath

### 13.1. Useful Commands

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency engine --all-variants
./gradlew :engine:outgoingVariants
./gradlew :app:resolvableConfigurations
./gradlew :app:compileJava --info
./gradlew :app:run --info
~~~

If dealing with external dependencies:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath --offline
./gradlew :app:dependencies --configuration runtimeClasspath --refresh-dependencies
~~~

- `--offline` only uses cached metadata/artifacts that Gradle can access; if required data is missing, the command can fail. It **does not** skip dependency resolution.
- `--refresh-dependencies` asks Gradle to revalidate resolution/metadata state according to Gradle rules; it does not disable constraints, does not unlock exclusive repository policies, and does not necessarily re-download unchanged bytes.
- `--info` provides additional resolution/task explanations; use `--debug` with care because logs may contain internal URLs or sensitive data.
- `dependencyInsight` only reports on **one dependency in one configuration**; inspect the right scope rather than checking `compileClasspath` and assuming `runtimeClasspath`.
- `outgoingVariants` inspects the producer; it does not by itself guarantee that an arbitrary consumer can consume that variant.

### 13.2. Symptom-to-Failure-Phase Table

| Symptom | Phase to Investigate First | Check |
| --- | --- | --- |
| `Could not find g:n:v` | Repository/metadata lookup | Coordinates, repositories, content filters, credentials, metadata source |
| Selected version differs from declared version | Graph/version selection | `dependencyInsight`, constraints, platforms, conflicts, locking |
| `No matching variant` | Graph/variant selection | Consumer attributes vs. producer attributes, JVM version, category, usage |
| `Cannot choose between variants` | Graph/variant disambiguation | Two variants with ambiguous attributes/capabilities |
| Capability conflict | Graph/component implementation selection | Components declaring the same capability and resolution rules |
| Graph is right but JAR/classes missing | Artifact selection / task input wiring | Selected variant, artifacts, artifact transforms, publication |
| `compileClasspath` lacks another library's `implementation` dependency | **May be expected behavior** | Distinguish producer `api` vs. `implementation` |
| `runtimeClasspath` has more modules than compile classpath | **May be expected behavior** | `runtimeElements` and runtime-only dependencies |
| `NoClassDefFoundError` at runtime | Runtime graph or packaging | `runtimeClasspath`, `runtimeOnly`, missing library, shadow/classloader |
| Metadata has module but artifact download fails | Artifact resolution/repository | Repository source, artifact existence, checksum, cache |
| Build passes locally but CI misses dependency | Repository/cache/toolchain | `mavenLocal`, offline mode, credentials, platform compatibility |

### 13.3. “Debug in Order,” Don't Change 5 Things at Once

1. **Identify the failing consumer configuration**: `compileClasspath`, `testRuntimeClasspath`, Android `debugRuntimeClasspath`...
2. **Check the declaration**: module/project selector, version, `api`/`implementation`/`runtimeOnly`, constraints.
3. **If external module:** check repository, metadata, and selected version.
4. **If variant error:** use `outgoingVariants` on the producer and attribute reports on the consumer.
5. **If artifact error:** verify whether the graph already selected the component/variant, what file types the task wants, and whether an artifact set/transform exists.
6. **If runtime error:** inspect the runtime graph/packaging; do not only look at compile.
7. **Check `dependencyInsight`** for versions/conflicts and try building in a clean environment/locked dependencies when reproducibility is needed.
8. **Fix the right layer.** Do not rush to disable transitive dependencies, force versions, add `mavenLocal()`, delete caches, or switch plugins just to make the error temporarily disappear.

## 14. Reproducibility and Security of Resolution

When a team uses CI or publishes libraries, a “build works on my laptop” is not enough. Resolution needs to be consistent:

- **Version locking:** locks selected versions of dynamic/transitive dependencies according to build policy.
- **Dependency verification:** verifies hashes/signatures of downloaded artifacts/metadata via Gradle-supported mechanisms; a trusted repository does not mean every artifact is automatically safe.
- **Repository control:** manages allowed sources via settings, content filters, and exclusive content where appropriate to avoid dependency confusion.
- **Gradle Module Metadata:** publishes rich variant/capability information when consumers need to distinguish API/runtime or targets.
- **Do not overuse dynamic versions** like `1.+` or `latest.release` in release builds without locking.
- **Do not arbitrarily use `mavenLocal()` in CI** because modules can vary between machines.
- **Do not treat artifact classifiers as sufficient** to represent a variant model.
- **Read the graph via APIs/report tasks** instead of hardcoding paths inside `~/.gradle/caches`.

Even with a build cache, Gradle still needs to determine the right input dependency graph and artifacts to compute task inputs. Artifacts downloaded from the dependency cache and outputs retrieved from the task build cache are **two different mechanisms**.

## 15. Exercises with Answers

### Exercise 1 — Identifying the Layer

What is `implementation 'g:n:1.0'`: a component, a variant, or an artifact?

**Answer:** It is a **dependency request** declared on a configuration. Only after resolution do you have the selected component/version, selected variant, and corresponding artifact files.

### Exercise 2 — Classifying Configurations

In a Java library, what roles do `implementation`, `compileClasspath`, and `runtimeElements` play?

**Answer:** `implementation` is a declarable dependency scope; `compileClasspath` is a resolvable consumer configuration; `runtimeElements` is a consumable producer variant.

### Exercise 3 — API vs. Implementation

In `:engine`, `api project(':contract')` and `implementation project(':support')`. Project `:app` only declares `implementation project(':engine')`. Which of the two transitive projects are on `:app:compileClasspath`?

**Answer:** `:contract` appears because engine declares it as an API dependency; `:support` is **not** needed on app's compile classpath. App's runtime classpath has both since engine needs support at runtime.

### Exercise 4 — Variant Selection

Why does compiling app with the same `:engine` component typically use `apiElements`, while app runtime typically uses `runtimeElements`?

**Answer:** The two **resolvable configurations** request different usage attributes, so Gradle selects compatible producer variants. Each variant exposes different dependencies/artifact sets.

### Exercise 5 — Metadata

Does a Maven POM always accurately describe Gradle variants, capabilities, and attributes?

**Answer:** No. A Maven POM represents the Maven dependency model; Gradle can infer compile/runtime variants. GMM (`.module`) describes variant-aware metadata in much richer detail.

### Exercise 6 — Component vs. Artifact

Gradle correctly selects `org.example:tool:2.0`, yet the task reports it cannot find the input file. Is that contradictory?

**Answer:** No. Component selection belongs to graph resolution, while artifact selection/download/transform belongs to artifact resolution. A valid graph does not guarantee the desired file is available.

### Exercise 7 — Version Conflict

Module A requests `common:1.2`, module B requests `common:1.4`. Does Gradle necessarily download two separate JARs?

**Answer:** No. Gradle resolves version conflicts per graph/configuration, typically selecting one suitable version instead of downloading one JAR per edge. Constraints/strict/force can alter the outcome or cause an error.

### Exercise 8 — JVM Target

App requires Java 11, while the library only publishes a Java 17 variant. Where can this fail?

**Answer:** Variant compatibility during graph resolution. The app's compiler does not necessarily have to run to surface this error; check `outgoingVariants` and requested JVM attributes.

### Exercise 9 — Artifact Transform

A component has a JAR, the consumer needs a processed artifact type, and Gradle has a registered transform. What happens?

**Answer:** After selecting the graph/variant, Gradle can select a transform chain to convert the available artifact into the form the consumer needs. The transform does not re-decide the version/component.

### Exercise 10 — Hands-On

1. Run the project in Section 9 and predict stdout.
2. Run `:app:dependencies` for compile and runtime, and draw both graphs.
3. Run `:engine:outgoingVariants` to identify API/runtime variants.
4. Change `api project(':contract')` to `implementation`, observe the app compile error, and explain it.
5. Restore `api` and run the app again.
6. Add an external module from Maven Central to `:app` and use `dependencyInsight` to inspect the version/selection.

**You have mastered this lesson** when you can consistently answer four questions: **(1) what was declared, (2) which component was selected and why, (3) which variant was selected by attributes/capabilities, and (4) which final artifact files the consumer receives?**

## 16. Official Documentation

- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution_basics.html): overview of graph resolution and artifact resolution.
- [Gradle — Graph Resolution](https://docs.gradle.org/current/userguide/graph_resolution.html): component selection, metadata, variant selection, conflicts, and graph traversal.
- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): compatibility, disambiguation, attributes, and variant diagnostics.
- [Gradle — Artifact Resolution](https://docs.gradle.org/current/userguide/artifact_resolution.html): artifact sets, files, and APIs.
- [Gradle — Artifact Views](https://docs.gradle.org/current/userguide/artifact_views.html): advanced artifact selection and alternative variants.
- [Gradle — Artifact Transforms](https://docs.gradle.org/current/userguide/artifact_transforms.html): transforming artifact formats by attributes.
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): declarable/resolvable/consumable roles.
- [Gradle — Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, Ivy, and Gradle Module Metadata.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, and flags.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`, `implementation`, and API/runtime variants.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking selected dependency versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying dependency integrity/provenance.
