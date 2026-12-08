# Declarable, Resolvable, and Consumable Configurations in Gradle's Dependency Model

## 1. Understanding "Configuration": It Is a Dependency Object, Not Just a Build Phase

In Gradle, the word **configuration** appears with two easily confused meanings:

- **Configuration phase**: a stage of the build lifecycle when Gradle evaluates build scripts, registers/configures tasks, and constructs the required build model.
- **Dependency configuration**: a **named object** belonging to a project's `ConfigurationContainer`, used to declare dependencies, select/read dependency resolution results, or expose a set of artifacts and metadata for others to use.

This lesson is about **dependency configurations**, not just explaining the configuration phase.

For example, when reading `build.gradle.kts`:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    api("org.example:public-api:1.0")
    implementation("org.example:internal-impl:1.0")
}
~~~

The two calls `api(...)` and `implementation(...)` add dependencies to **declarable configurations** provided by the `java-library` plugin. This is an **illustrative snippet**: the `org.example:...` coordinates are not claimed to be downloadable public artifacts.

Gradle **does not necessarily download JARs** when it encounters `implementation("...")`. Version selection, rule application, and dependency downloading occur when a **resolvable configuration** is actually asked to resolve. Meanwhile, how another project "sees" the library's JARs/dependencies via a project dependency belongs to **consumable configurations** and the variant model.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the three roles **declarable / resolvable / consumable** and their three controlling flags.
2. Recognize `implementation`, `api`, `compileClasspath`, `runtimeClasspath`, `apiElements`, and `runtimeElements`.
3. Explain the relationship between declaring dependencies, resolving a dependency graph, and selecting an outgoing variant of a library project.
4. Know when to use `extendsFrom`, when to create a custom configuration, and why not to resolve `implementation` directly.
5. Read `dependencies`, `dependencyInsight`, `resolvableConfigurations`, and `outgoingVariants` reports.
6. Understand how "exposing/consuming" a variant for another project differs from "publishing" an artifact to a Maven repository.

## 2. Why Does Gradle Need Three Separate Roles?

A build uses dependencies in two directions:

- **Incoming**: the current project needs to know which libraries participate in compile/runtime/test/tooling, and resolves them into concrete files.
- **Outgoing**: a library project exposes which artifacts, attributes, and dependency metadata other projects can consume.

A single configuration should not be used to "declare, resolve, and expose" everything at once. That becomes hard to control, especially when a library has multiple variants (API, runtime, test fixtures, platform, native targets, etc.).

Modern Gradle encourages **each configuration to hold one primary role**:

| Role | Term | Used for | Familiar Examples |
| --- | --- | --- | --- |
| **Declarable** | Declarable / dependency-scope | Where dependencies and constraints are added; describes requirements | `implementation`, `api`, `compileOnly`, `runtimeOnly` |
| **Resolvable** | Resolvable | Resolves requirements and attributes to select components/variants, producing a graph and file collection | `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath` |
| **Consumable** | Consumable | Exposes outgoing variants, artifacts, attributes, and dependency metadata to consumers | `apiElements`, `runtimeElements` |

Three `Configuration` flags describe capabilities:

- `isCanBeDeclared`: the configuration is used as a **dependency scope** for declarations.
- `isCanBeResolved`: the configuration can be **resolved** on the consumer side.
- `isCanBeConsumed`: the configuration can be **selected by other consumers** as an outgoing variant.

Property names and helper APIs for **declarable** exist in modern Gradle versions; if using a very old Gradle version, check the documentation for your exact Wrapper version because role models/DSLs and flags may differ. For new builds, prefer one primary role rather than relying on legacy configurations that allow multiple roles at once.

### 2.1. Typical Role Matrix

| Role | `canBeDeclared` | `canBeResolved` | `canBeConsumed` |
| --- | :---: | :---: | :---: |
| Dependency-scope / declarable | true | false | false |
| Resolvable | false | true | false |
| Consumable | false | false | true |

**Not every configuration in the real world fits exactly one row**: older plugins or configurations created with legacy APIs may still carry multiple roles. That explains some legacy projects, but it is **not a design pattern to imitate**.

These three flags do not indicate "how many libraries there are", "whether downloads happened", or "whether publishing succeeded." They determine **how the configuration is allowed to be used**.

## 3. Declarable: Where Dependency Requirements Are Recorded

A **declarable configuration** is where you place requirements such as:

- `group:module:version` module coordinates;
- project dependencies such as `project(":library")`;
- version constraints, platforms/BOMs, and relevant dependency attributes;
- dependencies inherited by other configurations through inheritance relationships.

Example **`build.gradle.kts`** for a project using the Java Library plugin:

~~~kotlin
plugins {
    id("java-library")
}

repositories {
    mavenCentral()
}

dependencies {
    api("org.apache.commons:commons-lang3:3.17.0")
    implementation("com.google.guava:guava:33.3.1-jre")
    compileOnly("org.jetbrains:annotations:26.0.1")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.16")
}
~~~

This example illustrates four scopes with distinct meanings using real dependency coordinates for clarity. A successful build requires repository connectivity, available versions, and environment compatibility; **do not use this example as a production version lock**.

- `api`: the dependency is part of the API that consumers must see when compiling against the library. It normally participates in both the library's compile/runtime and the consumer's compile view.
- `implementation`: the dependency is needed for the library's implementation; not automatically exposed on the consumer's **compile API**, though it may be a transitive runtime dependency.
- `compileOnly`: needed to compile the current project, not automatically carried into the published component's runtime in the standard way.
- `runtimeOnly`: needed at runtime, not needed on the compile classpath.

Declaring an `implementation(...)` line **does not guarantee** the JAR is downloaded immediately. Gradle flows declared dependencies into the appropriate resolvable configurations and performs resolution when needed (e.g., when `compileJava` or `test` requests a classpath).

### 3.1. Why Not Call `resolve()` on `implementation`?

The proper model is:

~~~text
dependencies { implementation("g:m:v") }
                  |
                  | Declare requirement
                  v
         implementation (declarable)
                  |
                  | extendsFrom / plugin-created wiring
                  v
     compileClasspath / runtimeClasspath
               (resolvable)
                  |
                  | Resolution
                  v
        Dependency graph + files
~~~

`implementation` is a **declarable configuration**, not a classpath designed to be resolved directly. If you attempt to call `configurations["implementation"].resolve()` in a modern Java project, Gradle reports that the configuration is not allowed to be resolved.

Instead, when you need a resolved classpath, use a configuration with the proper role: `compileClasspath`, `runtimeClasspath`, or a custom resolvable configuration you create. For built-in tasks, **letting the plugin wire the classpath via providers** is generally better than calling `resolve()` directly in the build script.

## 4. Resolvable: Turning Requirements into Components, Variants, and Files

A **resolvable configuration** is the starting point when Gradle needs dependency resolution results. Such a configuration combines:

- dependency requirements inherited or declared via the appropriate mechanism;
- **consumer** attributes (e.g., requesting Java API or Java runtime);
- constraints, exclusions, resolution rules, and relevant repositories;
- the result: a graph of components/variants, which can lead to downloaded artifact files.

With the Java plugin, two key configurations are:

| Configuration | Primarily used for | Characteristics |
| --- | --- | --- |
| `compileClasspath` | Compiling main Java source code | Selects variants matching Java API / compile usage |
| `runtimeClasspath` | Running the program or tests/runtime relying on main outputs | Selects variants matching Java runtime |
| `testCompileClasspath` | Compiling tests | Includes dependencies for tests |
| `testRuntimeClasspath` | Running tests | Combines code/test and appropriate runtime dependencies |

A build can have many other resolvable configurations: for code generators, annotation processors, integration test runtimes, inspection tools, or separate source sets.

### 4.1. Resolving Does Not Mean "Download Everything Immediately"

When resolution is needed, Gradle starts from dependency requirements, picks compatible versions, applies constraints and rules, assembles the graph, and selects variants based on attributes. Artifact lookup can use the cache; Gradle only accesses the repository when files are missing or fresh metadata is needed. Therefore:

- **Declaring** ≠ **resolving**.
- **Resolving** ≠ **re-downloading every file on every build**.
- **Resolving the graph** ≠ **executing a task**.
- A task can use a classpath from a resolvable configuration and still be `UP-TO-DATE`; they are separate mechanisms.

**Avoid eager-resolving** classpaths during Gradle's configuration phase just to "see what files there are." That can slow configuration, trigger premature network access, break builds when someone just runs `help`, and hurt Configuration Cache compatibility. Use dependency reports, provider-aware task APIs, and proper diagnostic tools instead.

## 5. Consumable: Exposing Outgoing Variants to Other Projects

A **consumable configuration** expresses "what this project offers for others to use":

- outgoing artifacts (e.g., JAR files);
- attributes describing variant traits (API/runtime, library/category, JVM version, and others where applicable);
- dependencies/constraints attached to the variant per the plugin model;
- capabilities and other metadata if configured.

With the `java-library` plugin, two familiar outgoing configurations are:

| Configuration | Role | Meaning to Consumers |
| --- | --- | --- |
| `apiElements` | Consumable | Represents the library's **API variant**, for consumers needing to compile against the library |
| `runtimeElements` | Consumable | Represents the library's **runtime variant**, including necessary runtime dependencies |

When project `:app` declares `implementation(project(":library"))` and needs to compile:

1. The consumer resolves `:app:compileClasspath` with attributes suited for Java API.
2. Gradle inspects the variants exposed by `:library`.
3. For compile API needs, Gradle normally selects `apiElements`.
4. When `:app:runtimeClasspath` is resolved, the consumer requests runtime usage and normally selects `runtimeElements`.
5. The selected variant's artifacts and dependencies participate in the classpath according to plugin rules.

Diagram:

~~~text
Producer :library                           Consumer :app
------------------                          ----------------------
apiElements   (consumable) <----- matches -- compileClasspath (resolvable)
runtimeElements(consumable) <----- matches -- runtimeClasspath (resolvable)
             |                                     ^
             +-- JAR + variant metadata             |
                                                   |
                              implementation(project(":library"))
                               (declarable dependency request)
~~~

**Important:** A consumer does not "resolve its own `apiElements`" to obtain a library. It resolves its **incoming** configuration, and Gradle finds the matching outgoing variant on the **producer**. `apiElements` and `runtimeElements` are not places for users to arbitrarily add dependencies.

### 5.1. Consumable Differs from Publishing to Maven

"Exposing/consuming" here means **exposing a variant for consumers to select**. It does **not automatically mean** uploading a JAR to Maven Central, Nexus, or Artifactory.

- A project dependency `project(":library")` can consume variants directly within the same build without prior publishing.
- Publishing to a Maven repository normally uses the `maven-publish` plugin, creating a publication from an appropriate software component and configuring the publish destination.
- During publishing, Gradle can represent variants in **Gradle Module Metadata**, whereas a Maven POM has a less granular scope model. Do not assume every consumable configuration becomes a separate Maven publication by default.

### 5.2. Example Snippet Publishing with `maven-publish`

In a library project with the `java-library` plugin applied, you can also apply `maven-publish` and declare a publication:

~~~kotlin
import org.gradle.api.publish.maven.MavenPublication

plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.training"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

This is an **illustrative build script** valid for the publishing model. Publishing to a real server requires adding repositories, authentication, and appropriate group/artifact/version policies; never put secrets in scripts. You can run `publishToMavenLocal` to test publishing to the local Maven repository when the environment is suitable. Do not confuse `from(components["java"])` with `CopySpec`'s `from`: they are completely different APIs.

## 6. A Runnable Java 17+ Project Showing All Three Roles Working Together

This example **requires no external dependency downloads**: a Java Library project provides a class, and a Java Application consumes it via a project dependency. A valid Gradle Wrapper and JDK 17+ compatible with your Gradle version are required.

### 6.1. Directory Structure

~~~text
gradle-configuration-roles/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── library/
│   ├── build.gradle.kts
│   └── src/main/java/demo/Greeter.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/Main.java
~~~

**`settings.gradle.kts`:**

~~~kotlin
rootProject.name = "gradle-configuration-roles"
include(":library", ":app")
~~~

**Root `build.gradle.kts`:** can be left empty for this example; no need to add `allprojects` or `subprojects`.

**`library/build.gradle.kts`:**

~~~kotlin
plugins {
    id("java-library")
}
~~~

**`app/build.gradle.kts`:**

~~~kotlin
plugins {
    application
}

dependencies {
    implementation(project(":library"))
}

application {
    mainClass.set("demo.Main")
}
~~~

**`library/src/main/java/demo/Greeter.java`:**

~~~java
package demo;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        return "Xin chao, " + name + "!";
    }
}
~~~

**`app/src/main/java/demo/Main.java`:**

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet("Gradle"));
    }
}
~~~

Both classes are Java 17+ compatible (and use no APIs outside the JDK). Create all files following the structure above, using a Gradle Wrapper from a new project or your existing environment.

### 6.2. Running

Linux/macOS:

~~~bash
./gradlew -q :app:run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q :app:run
~~~

Line printed by the Java application:

~~~text
Xin chao, Gradle!
~~~

`-q` reduces Gradle logs; environment or JVM warnings may still appear. The result above is the **application's stdout** in the example.

### 6.3. What Happens with the Three Roles?

1. `:app` **declares** `implementation(project(":library"))`; this is a dependency request.
2. When `:app:compileJava` needs a classpath, Gradle **resolves** `:app:compileClasspath`.
3. Because compilation needs the Java API, Gradle selects the matching outgoing **`apiElements`** exposed by `:library`.
4. When `:app:run` needs to execute the program, the Application plugin uses the runtime classpath; Gradle **resolves** `:app:runtimeClasspath` and selects the matching outgoing **`runtimeElements`** from `:library`.
5. Gradle ensures `:library`'s required output artifacts are built according to the task dependency graph before the consumer uses them. Calling `:app:run` therefore does not require running `:library:jar` manually.

**No Maven repository is needed** in this example: the dependency points to a project within the same multi-project build. This makes the example suitable for studying variant selection offline without internet access.

## 7. Observing Roles Using Gradle Reporting Tasks

From the section 6 example, run:

~~~bash
# Resolvable configurations of the app project
./gradlew :app:resolvableConfigurations --console=plain

# Outgoing variants of the library project
./gradlew :library:outgoingVariants --console=plain

# Dependency tree when app compiles
./gradlew :app:dependencies --configuration compileClasspath --console=plain

# Dependency tree when app runs
./gradlew :app:dependencies --configuration runtimeClasspath --console=plain

# Find the project library dependency in runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency library --console=plain
~~~

Reporting commands and output formats may vary across Gradle versions and plugins. If a reporting task is unsupported in your Gradle Wrapper version, check the docs for that version or use `dependencies` / `dependencyInsight` to diagnose instead of modifying build content.

You should observe:

- `:app:dependencies --configuration compileClasspath` shows the project dependency `project :library`.
- `:app:dependencies --configuration runtimeClasspath` also shows `project :library`.
- `:library:outgoingVariants` displays variants such as `apiElements` and `runtimeElements` along with their associated attributes and artifacts. This is the **producer side**.
- `:app:resolvableConfigurations` shows the configurations the consumer can resolve and the attributes they request.
- `dependencyInsight` shows paths, selected versions/variants, and reasons where supported by the report.

**Do not read the output and conclude** that `apiElements` and `runtimeElements` always contain the same dependencies. Depending on plugins and `api`/`implementation`/`runtimeOnly` declarations, metadata attached to the API variant and runtime variant can differ.

### 7.1. Printing Flags in a Script: For Learning Only, Not Permanent Build Logic

If using a modern Gradle version that supports `isCanBeDeclared`, you can **temporarily add** the following snippet to the end of `library/build.gradle.kts` to inspect the flags yourself:

~~~kotlin
listOf(
    "api",
    "implementation",
    "compileClasspath",
    "runtimeClasspath",
    "apiElements",
    "runtimeElements"
).forEach { configName ->
    val c = configurations.named(configName).get()
    println(
        c.name +
            ": declared=" + c.isCanBeDeclared +
            ", resolved=" + c.isCanBeResolved +
            ", consumed=" + c.isCanBeConsumed
    )
}
~~~

Then run `./gradlew -q :library:help --no-configuration-cache`. The corresponding configurations of the Java Library plugin in the modern role model typically yield:

~~~text
api: declared=true, resolved=false, consumed=false
implementation: declared=true, resolved=false, consumed=false
compileClasspath: declared=false, resolved=true, consumed=false
runtimeClasspath: declared=false, resolved=true, consumed=false
apiElements: declared=false, resolved=false, consumed=true
runtimeElements: declared=false, resolved=false, consumed=true
~~~

**Two important notes:** the lines above are only what `println` prints in the script, excluding Gradle output; the order follows the declared list. This block runs during the **configuration phase** to observe flags, and calling `named(...).get()` realizes the configurations. Therefore, **remove it after the experiment**; do not leave such logging and eager lookups in production builds. On older Gradle versions without `isCanBeDeclared`, use version-appropriate APIs/reports rather than copying the snippet verbatim.

## 8. `api` and `implementation`: How Do They Differ on the Consumer Side?

In `java-library`, two declaration scopes are frequently confused:

- `api`: the dependency is part of the public API needed by consumers at compile time.
- `implementation`: the dependency serves the library internally and is not meant to appear on the consumer's compile classpath just because the library depends on it.

Suppose `:library` has a public method returning a type from a third-party library. If `:app` code must import or call that method, the dependency containing that type should be considered for `api`. If the third-party library is only used inside private method bodies of `:library`, `implementation` is usually appropriate.

Illustrative scenario:

~~~text
:library
  public API signature -> uses ExternalType
  implementation detail -> uses InternalHelper

:app compileClasspath
  needs library API + API-visible dependencies
  should not require implementation-only libraries

:app runtimeClasspath
  may need runtime dependencies of library
  (including runtime dependencies arising from implementation)
~~~

This is a dependency-model principle, not a claim that `implementation` is always excluded from every graph. A dependency being present at **runtime** is different from it being exposed on the **compile API**.

When encountering `NoClassDefFoundError` at runtime or `cannot find symbol` at compile time, inspect the **right resolvable configuration** for that phase rather than randomly adding dependencies to every scope.

## 9. Creating Custom Declarable and Resolvable Configurations for Dedicated Tools

Although the Java plugin provides most common configurations, sometimes you need a separate classpath for a code generator, plugin tool, helper script, or custom source set. Do not treat the application's `implementation` as a catch-all bin for every build tool.

In modern Gradle with role-specific APIs, the pattern is typically:

1. Create a **dependency scope** configuration to hold the tool's requirements.
2. Create a **resolvable** configuration representing the classpath to resolve.
3. Connect the resolvable configuration to the declaration scope via `extendsFrom`.
4. Pass the file collection/provider to the task that needs it; do not resolve during script configuration.

### 9.1. Kotlin DSL Example Illustrating Clear Role Configurations

This is a **snippet for Gradle versions supporting `dependencyScope` and `resolvable`**. It declares a tool in an isolated scope; actually resolving it requires a real module and suitable repository.

~~~kotlin
val generatorDependencies = configurations.dependencyScope("generatorDependencies")

val generatorClasspath = configurations.resolvable("generatorClasspath") {
    extendsFrom(generatorDependencies.get())
}

repositories {
    mavenCentral()
}

dependencies {
    add("generatorDependencies", "org.example:code-generator:1.0")
}
~~~

The coordinates `org.example:code-generator:1.0` are an **illustrative placeholder**, not an artifact guaranteed to exist. Only attempt resolution after substituting a real dependency.

**Explanation:**

- `generatorDependencies`: where to add required dependencies; not used directly for `resolve()`.
- `generatorClasspath`: where Gradle resolves the inherited requirements, which can be wired into `JavaExec` or an appropriate custom task.
- `extendsFrom(generatorDependencies.get())` establishes dependency declaration inheritance; `get()` here retrieves the configuration object during configuration and **does not resolve artifacts** in the scope.
- `generatorClasspath` **does not automatically become a consumable variant** just by receiving dependencies from that scope.

In a real task, configure `classpath` using an appropriate provider/configuration and avoid reading `generatorClasspath.get().files` eagerly. If using `JavaExec` to run a tool's main class, you need the classpath API, main class, and appropriate dependencies; the snippet above only clarifies the **configuration model**, not a standalone runnable task.

### 9.2. When a Custom Consumable Variant Is Needed

For example, suppose a project wants another project to consume packaged documentation rather than a standard Java JAR. You can create a **consumable** configuration carrying the outgoing artifact of an archive task, with matching attributes and capability so consumers can select it. However, designing a proper custom variant also involves `Category`, `Usage`, `DocsType`, or custom attributes, artifact dependencies, compatibility/disambiguation rules, and publication metadata.

**Do not** use `configurations.create("docs")` and enable `canBeResolved`, `canBeConsumed`, and `canBeDeclared` all at once "just to be sure." Roles should be separated. When you only need to publish a standard JAR, **use `java-library` and `maven-publish`** instead of reinventing `apiElements`/`runtimeElements`.

### 9.3. Legacy API: Configurations Created with `creating`

Some older scripts use:

~~~kotlin
val legacyToolClasspath by configurations.creating {
    isCanBeResolved = true
    isCanBeConsumed = false
}
~~~

This pattern can appear in older documentation or legacy projects. In Gradle versions with a dedicated **declarable role**, you must also check `canBeDeclared` and legacy defaults; those two flags alone do not prove the configuration is a modern resolvable-only scope.

When writing new builds, prefer explicit role helpers such as `dependencyScope`, `resolvable`, and `consumable` if supported by your Gradle version, and avoid copying multi-role configurations from old articles.

## 10. What Does `extendsFrom` Propagate and Not Propagate?

`extendsFrom` creates dependency declaration inheritance from a parent configuration to a child. In the Java plugin, classpath configurations connect to declaration scopes in the way Gradle defines.

Conceptual example:

~~~text
generatorDependencies (declarable)
          |
          | extendsFrom
          v
generatorClasspath (resolvable)
          |
          v
Dependency resolution
~~~

What **is true**:

- A resolvable configuration can use inherited dependencies and constraints to build a graph.
- Multiple dependency scopes can be organized to share requirement sets across different classpaths when sensible.
- Inheritance **does not trigger resolution by itself**; a consumer/task/report must ask for the result.

What you **should not infer**:

- `extendsFrom` does not turn a declarable configuration into a resolvable one.
- `extendsFrom` does not automatically turn a child configuration into a consumable variant.
- `extendsFrom` does not mean all resolution properties/attributes, artifacts, and roles are copied identically by a single blanket rule.
- `extendsFrom` does not replace variant-aware matching between **consumer** and **producer**.
- Do not design inheritance cycles or use this relationship to mix every scope into every classpath.

If you need to understand why a module appears at runtime but not at compile time, inspect the declaration scopes and `extendsFrom` relationships of the relevant plugin/source set, then run a dependency report for the right configuration.

## 11. Variant-Aware Dependency Resolution: Attributes Drive Selection

Crucially, modern Gradle does not just "look for a JAR file with the same name." It inspects **what the consumer needs** and **which variants the producer offers**.

Common attributes in the Java ecosystem:

| Attribute / Concept | Role |
| --- | --- |
| `org.gradle.usage` | Distinguishes Java API vs. Java runtime needs |
| `org.gradle.category` | Categorizes library, platform, documentation, etc. |
| `org.gradle.libraryelements` | Library representation such as JAR or classes depending on plugin and environment |
| `org.gradle.jvm.version` | JVM/bytecode compatibility per variant metadata |
| `capability` | Identifies a capability provided by a component/variant |
| `artifact type` / transform | Can participate in selecting or transforming artifacts for consumption |

**Selection flow:**

~~~text
Consumer resolves runtimeClasspath
        |
        +-- Requested attributes (Java runtime, JVM constraints, ...)
        |
        v
Look at producer variants
   - apiElements:    API usage / metadata
   - runtimeElements: runtime usage / metadata
   - other variants:  plugin-defined
        |
        v
Compatibility + disambiguation rules
        |
        v
Selected variant(s) + graph + artifacts
~~~

If a producer exposes variants incompatible with the consumer, Gradle may report **No matching variant**. If multiple variants satisfy the request and Gradle cannot pick a unique winner, it may report **ambiguous variant selection**.

Do not work around this by setting `canBeConsumed = true` on an arbitrary configuration and hoping Gradle figures it out. Read the **requested attributes** and **provided attributes** along with compatibility/disambiguation rules; then fix the right producer or consumer, or use a plugin that provides the proper model.

## 12. What Questions Do Dependency Reports Answer?

### 12.1. `dependencies`: Which Graph Does a Configuration Contain?

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

Use when you want to know:

- which direct and transitive dependencies are present;
- why the runtime classpath differs from the compile classpath;
- how version conflicts show up in the graph;
- whether project dependencies participate.

A single report does not always tell the full story of **why a variant was selected**; when details are needed, use `dependencyInsight` or variant reports.

### 12.2. `dependencyInsight`: Why Was a Component/Version Selected?

~~~bash
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency library
~~~

In builds using external dependencies, `--dependency` can be a matching module name; the report helps show dependency paths, constraints/conflicts, and version selection reasons. Additional options like `--all-variants` may be needed depending on the Gradle version and resolution state.

### 12.3. `outgoingVariants`: What Does the Producer Expose?

~~~bash
./gradlew :library:outgoingVariants
~~~

Use to inspect outgoing variants/artifacts and attributes. This is a great starting point when investigating "consumer wants runtime but producer only has API" or custom variants missing expected attributes.

### 12.4. `resolvableConfigurations`: What Is the Consumer Requesting?

~~~bash
./gradlew :app:resolvableConfigurations
~~~

Use to inspect resolvable incoming configurations and their attributes (when reported by Gradle/plugins). Compare these against `outgoingVariants` to understand variant matching.

If the project is very large, narrow down to the necessary module and configuration; do not run `dependencies` across every configuration and assume every section is safe to share publicly. Dependency reports can reveal internal repository or module names.

## 13. Common Errors and Remediation

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `Resolving dependency configuration 'implementation' is not allowed` | `implementation` is declarable only, not resolvable | Use `compileClasspath`/`runtimeClasspath` or a custom resolvable configuration |
| `Dependencies can not be declared against ...` | Added a dependency to a configuration without the declarable role | Add to a proper dependency scope and wire via `extendsFrom` if needed |
| `No matching variant of project :library was found` | Attributes/usage/JVM constraints are incompatible with outgoing variants | Compare `resolvableConfigurations` and `outgoingVariants` |
| `Cannot choose between variants` | Multiple outgoing variants match without disambiguation | Add proper attributes/compatibility rules or adjust the plugin/model |
| Compilation succeeds, but runtime misses classes | Incorrect runtime scope or transitive dependencies | Inspect `runtimeClasspath`, `runtimeOnly`, and `runtimeElements` |
| App cannot compile a type from the library's API | Dependency used `implementation` in library while type is exposed in public signature | Consider `api` for dependencies truly part of the public API |
| Created a custom configuration, yet still cannot get files | Configuration is only declarable/consumable, not resolvable | Separate roles and create a resolvable scope |
| Artifact built, but consumer does not see it | Outgoing variant not exposed or task/artifact metadata unwired | Use the right plugin or configure a proper consumable variant |
| `publish` task does not exist or does not upload JAR | A consumable configuration does not create a publication by itself | Apply `maven-publish` and configure a publication/repository |
| `dependencyInsight` gives unexpected report | Wrong project/configuration or module pattern selected | Verify the right `:app` project and `compileClasspath`/`runtimeClasspath` |
| Configuration cache cannot be reused | Script eager-resolves or uses incompatible APIs | Avoid resolution in the configuration phase; use providers and reports |
| Dependency appears "twice" in the graph | Multiple declarations/`extendsFrom`/transitivity or multi-path reporting | Read the graph and selected versions before assuming a conflict |
| Copied old Gradle code with wrong role flags | Legacy APIs and defaults differ from the modern model | Check Wrapper version; use role-specific APIs where available |

### 13.1. Order for Debugging a Variant Error

1. Identify which configuration the **consumer** is resolving: `compileClasspath` or `runtimeClasspath`?
2. Run `resolvableConfigurations` or read the attributes shown in the error message.
3. Identify whether the **producer** is an in-build project or an external module.
4. Run `outgoingVariants` if the producer is an in-build project; for external modules, inspect the module's metadata.
5. Compare usage, category, JVM version/capability, and relevant attributes.
6. Check whether the plugin and source set actually supply the variant the consumer needs.
7. Fix only the scopes/attributes that are genuinely wrong; do not enable every flag to force resolution.
8. Re-run `dependencies` / `dependencyInsight` on the right configuration to confirm the selected graph is correct.

## 14. Misconceptions to Avoid

**Misconception 1 — "A configuration is a folder containing JARs."** False. It is part of the dependency model; a resolvable configuration can yield a graph and files, but a configuration itself is not just a directory.

**Misconception 2 — "Every configuration can be resolved."** False. `implementation` and `api` are normally for declaration; `runtimeElements` is for exposing outputs, not for asking the producer for `files`.

**Misconception 3 — "`canBeConsumed` means uploaded."** False. It lets a producer expose a variant for selection; publishing to an external repository is a separate step.

**Misconception 4 — "`api` and `implementation` do not affect consumers."** False. `api` is exposed on the consumer's compile API; `implementation` is not meant to expose compile details, yet still plays a role at runtime.

**Misconception 5 — "Declaring a dependency makes Gradle immediately download all JARs."** False. Dependency resolution and file downloads occur when needed, involving caching and metadata.

**Misconception 6 — "`extendsFrom` makes two configurations completely identical."** No. It inherits relevant dependency declarations and constraints per Gradle's mechanism; it does not change roles or guarantee identical attributes.

**Misconception 7 — "Enabling all three flags improves backward compatibility."** Legacy configurations might do that, but new designs should separate roles clearly to avoid ambiguity and unwanted interactions.

**Misconception 8 — "You must create custom configurations for every library."** No. The Java / Java Library plugins already provide standard scopes, classpaths, and variants; reuse them first.

## 15. Self-Check Exercises

**Exercise 1.** Is `dependencies { implementation("g:m:1") }` declaration or resolution?  
**Answer:** declaring a dependency request on a declarable scope; it does not mean the artifact has been downloaded.

**Exercise 2.** What is the primary role of `runtimeClasspath`?  
**Answer:** resolvable; used to determine dependencies/files for runtime.

**Exercise 3.** Is `runtimeElements` where an application adds its dependencies?  
**Answer:** no; it is normally a consumable outgoing variant of a producer.

**Exercise 4.** When `:app` compiles against `project(":library")`, which variant is typically chosen?  
**Answer:** a Java API variant such as `apiElements` from `:library`, when attributes match.

**Exercise 5.** When `:app` runs the application, which variant of `:library` is selected?  
**Answer:** a runtime variant such as `runtimeElements`, when the consumer resolves `runtimeClasspath`.

**Exercise 6.** Why shouldn't you call `configurations["implementation"].resolve()`?  
**Answer:** `implementation` is a declaration scope not designed for resolution; use an appropriate resolvable classpath instead.

**Exercise 7.** You have a tool dependency used only for code generation. Should you add it to the app's `implementation`?  
**Answer:** usually no; create a dedicated declarable scope and resolvable tooling classpath to prevent tool dependencies from leaking onto the app classpath.

**Exercise 8.** Which command shows which variants `library` exposes?  
**Answer:** `./gradlew :library:outgoingVariants`.

**Exercise 9.** You created `runtimeElements` but haven't applied `maven-publish`. Has the JAR been uploaded to Maven?  
**Answer:** no. Outgoing variants and publications are different concepts.

**Exercise 10.** Does `extendsFrom` automatically enable `canBeConsumed`?  
**Answer:** no; role flags and dependency declaration inheritance are separate configurations.

**Exercise 11.** An external library appears at runtime but is absent from the consumer's compile classpath. Is this definitely a bug?  
**Answer:** not necessarily. An `implementation` or `runtimeOnly` dependency may be needed at runtime without being part of the public compile API. Check which types the library's API actually uses.

**Exercise 12.** Should `dependencyInsight` be run against `implementation` or `runtimeClasspath` when debugging runtime issues?  
**Answer:** choose the resolvable `runtimeClasspath` of the right project.

## 16. Checklist When Designing Configurations

- [ ] Distinguish whether you are talking about a dependency configuration or the Gradle configuration phase.
- [ ] Identify the primary role of the configuration: declarable, resolvable, or consumable.
- [ ] Do not call resolve on a declaration-only configuration.
- [ ] Use `api`/`implementation`/`runtimeOnly` accurately with respect to consumers.
- [ ] Do not enable all three role flags to mask symptoms.
- [ ] If creating a custom classpath, create a declarable dependency scope and a resolvable classpath properly.
- [ ] Only use `extendsFrom` to inherit needed declarations; do not treat it as copying all properties.
- [ ] For a producer custom variant, declare attributes/artifacts/capabilities suited to consumers.
- [ ] Use `dependencies`/`dependencyInsight` to diagnose the graph and version selection.
- [ ] Use `outgoingVariants` and `resolvableConfigurations` to compare both ends of variant matching.
- [ ] Do not eager-resolve classpaths during the configuration phase just for logging/debugging.
- [ ] Distinguish outgoing variants from Maven publications; keep credentials out of source files.
- [ ] Check the Gradle Wrapper version before using newer role-specific APIs.

## 17. Official References

- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): configuration roles, declarable/resolvable/consumable, and declaration syntax.
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html): dependency requests and declaration scopes.
- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html): how Gradle constructs the graph and selects components.
- [Gradle — Variant-aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): attributes, producer variants, and matching.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` and outgoing variants for Java libraries.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, and relevant reports.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publishing software components/artifacts to a Maven repository.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): impact on the build model, configuration, and avoiding early resolution.

**Summary:** Three questions determine the role: **"What do I declare I need?" → declarable; "Which components/files do I need resolved?" → resolvable; "Which variant/artifact do I expose to other projects?" → consumable.** Understanding these three dimensions helps you read dependency graphs, choose `api`/`implementation` accurately, and fix variant errors instead of toggling flags at random.
