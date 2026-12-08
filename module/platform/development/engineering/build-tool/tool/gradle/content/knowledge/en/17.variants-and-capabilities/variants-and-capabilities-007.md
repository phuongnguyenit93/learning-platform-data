# Reading `outgoingVariants` and `resolvableConfigurations` Reports in Gradle

## 1. Lesson Objectives

Gradle does not simply pick "one JAR file by name." With modern dependencies, Gradle selects a **variant** of a component based on what the consumer side requests and what the producer side publishes. When project `:app` depends on project `:lib`, `:app` may need the API form to **compile** and the runtime form to **run**. Project `:lib` can publish distinct variants for those needs.

Two very helpful reporting tasks are:

- **`outgoingVariants`:** Viewed from the **producer** — which variants does this project **provide**, with what capabilities, attributes, and artifacts?
- **`resolvableConfigurations`:** Viewed from the **consumer** — which **resolvable** configurations does this project have, which **attributes** do they request, and which configurations do they inherit from?

Placing these two reports side by side answers questions like: "Why did Gradle choose `apiElements` at compile time, yet `runtimeElements` at runtime?" or "Why did a project dependency fail with *No matching variant* / *Cannot choose between variants*?".

By the end of this lesson, you will be able to:

1. Run both reports on the right project/subproject using the Gradle Wrapper.
2. Explain the `Variant`, `Configuration`, `Capabilities`, `Attributes`, `Artifacts`, `Secondary Variants`, and `Extended Configurations` sections.
3. Understand common attribute pairs such as `org.gradle.usage=java-api`/`java-runtime`, `org.gradle.libraryelements=jar`/`classes`, and `org.gradle.jvm.version`.
4. Use `--variant`, `--configuration`, `--all`, and `--recursive` with the right report.
5. Distinguish a variant that can be **published** from a configuration that can be **resolved**.
6. Recognize that configuration names are **not the variant selection algorithm**; Gradle primarily relies on attributes, capabilities, and compatibility rules.
7. Run a Java 17 example with `:lib` and `:app`, inspect reliable output, and cross-reference both reports.
8. Combine `dependencyInsight` and `dependencies` to diagnose the actual selection after the two reports show offerings and requests.

> **Scope:** This lesson explains how to **read and use both reports** in Gradle without requiring you to write custom variant selection algorithms or publish a Maven plugin. Examples focus on Java 17 and Kotlin DSL, with a Groovy DSL comparison section.

## 2. Foundational Model: Producer, Consumer, Variant

A component (module/project) can provide multiple variants. Each variant describes one way of using the component and can carry different artifacts and dependencies.

~~~text
                  PROJECT :lib (PRODUCER)
          +--------------------------------------+
          | apiElements       runtimeElements    |
          | usage=java-api     usage=java-runtime|
          | artifact=JAR      artifact=JAR       |
          | attributes, capabilities, deps       |
          +------------------+-------------------+
                             |
                variant-aware resolution
                             |
          +------------------+-------------------+
          | PROJECT :app (CONSUMER)              |
          | compileClasspath   runtimeClasspath  |
          | wants java-api     wants java-runtime|
          +--------------------------------------+
~~~

Core terms:

| Term | How to understand it |
| --- | --- |
| **Producer** | Project/module **publishing** something for others to use, e.g., `:lib` |
| **Consumer** | Project/configuration **requesting** a dependency, e.g., `:app:compileClasspath` |
| **Component** | Entity capable of containing multiple variants, e.g., project `:lib` or module `group:name:version` |
| **Variant** | One option for using a component, with attributes, capabilities, artifacts, and dependencies |
| **Attribute** | Key–value pair expressing a property/requirement, e.g., `org.gradle.usage=java-api` |
| **Capability** | Ability provided by a component/variant; helps determine alternatives or conflicts |
| **Artifact** | Output file/directory provided by a variant, e.g., a JAR or classes directory |
| **Configuration** | Gradle unit managing dependency declarations, resolution, or variants, depending on role |

**Important:** `apiElements` and `runtimeElements` are typical variant/configuration names from the Java Library plugin. These names mainly help reading and debugging. **The variant name itself is not the selection condition.** Gradle compares requested attributes against offered attributes, applying compatibility/disambiguation rules and related policies.

### 2.1. API and runtime do not necessarily share the same dependencies

In a Java library, dependencies declared in `api` are typically needed for consumers' compile API; dependencies placed only in `implementation` are internal compile details of the library and appear in the runtime variant.

Syntax illustration (placeholder coordinates, **do not run directly**):

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    api("example:public-api:1.0")
    implementation("example:internal-engine:1.0")
}
~~~

Compile and runtime consumers can receive different graphs and artifacts. Never infer from `:lib` producing a single JAR that its API and runtime dependencies must be identical.

## 3. First, Distinguish the Three Configuration Roles

Modern Gradle recommends separating three responsibilities:

| Role | Signature flag | Purpose |
| --- | --- | --- |
| **Declarable / dependency scope** | `canBeDeclared=true` | Place to **declare** dependencies, such as `implementation`, `api`, `runtimeOnly` |
| **Resolvable** | `canBeResolved=true` | Place to **resolve** a graph to obtain dependencies/artifacts, such as `compileClasspath`, `runtimeClasspath` |
| **Consumable** | `canBeConsumed=true` | Place to **publish** a variant for other projects/modules, such as `apiElements`, `runtimeElements` |

These flags are properties of each configuration; in the recommended model, a configuration should have a single clear role. Legacy configurations may combine roles and appear differently in reports, especially with `--all`.

In the Java plugin:

~~~text
DECLARE:              RESOLVE:                 PUBLISH:
implementation -----> compileClasspath         apiElements
runtimeOnly --------> runtimeClasspath         runtimeElements
compileOnly --------> compileClasspath         (created by Java Library plugin)
~~~

The arrows merely illustrate sources of dependency declarations; `compileClasspath` actually extends `compileOnly` and `implementation`, while `runtimeClasspath` extends `runtimeOnly` and `implementation`. `extendsFrom` reuses dependency-related declarations—it **does not turn a declarable scope into a resolvable one** and does not copy attributes automatically.

Common beginner mistakes:

- `implementation` is not a task name and is not where you call `.files` to resolve.
- `compileClasspath` is a consumer's *resolvable configuration*, not a published JAR variant.
- `apiElements` is a producer's *consumable configuration/variant*; do not try to resolve it like a regular classpath.
- `outgoingVariants` is **not** used to print the full resolved dependency tree.
- `resolvableConfigurations` does **not** by itself prove which final module version was selected.

## 4. What Report Is `outgoingVariants`?

`outgoingVariants` is a reporting task showing which **variants a project can offer to consumers for selection**. With `java-library`, you usually see `apiElements` and `runtimeElements`; depending on plugins and Gradle version, `mainSourceElements` or other variants may also appear.

Basic command from the root of a build containing project `:lib`:

~~~bash
./gradlew :lib:outgoingVariants
~~~

Windows:

~~~bat
gradlew.bat :lib:outgoingVariants
~~~

If using an installed Gradle instead of the Wrapper:

~~~bash
gradle :lib:outgoingVariants
~~~

**Note:** `:lib:outgoingVariants` runs the report on **project `:lib`**, not the root project or consumer `:app`. If the project has only one module, run `gradle outgoingVariants` directly at the root.

### 4.1. Typical structure

Shortened example output for a Java library:

~~~text
--------------------------------------------------
Variant apiElements
--------------------------------------------------
API elements for the 'main' feature.

Capabilities
    - demo.report:lib:1.0 (default capability)

Attributes
    - org.gradle.category            = library
    - org.gradle.dependency.bundling = external
    - org.gradle.jvm.version         = 17
    - org.gradle.libraryelements     = jar
    - org.gradle.usage               = java-api

Artifacts
    - build/libs/lib-1.0.jar (artifactType = jar)

--------------------------------------------------
Variant runtimeElements
--------------------------------------------------
Runtime elements for the 'main' feature.

Capabilities
    - demo.report:lib:1.0 (default capability)

Attributes
    - org.gradle.category            = library
    - org.gradle.dependency.bundling = external
    - org.gradle.jvm.version         = 17
    - org.gradle.libraryelements     = jar
    - org.gradle.usage               = java-runtime

Artifacts
    - build/libs/lib-1.0.jar (artifactType = jar)
~~~

This is a **shortened illustrative excerpt**, not a verbatim stdout guarantee: project names, group/version, JVM target, paths, and variants depend on configuration, plugins, and Gradle version. In the runnable example in section 10, we will use `group="demo.report"`, `version="1.0"`, and Java 17 for easy comparison.

### 4.2. The `Variant apiElements` section

Meaning: the producer has a variant intended for **API**. Consumers compiling Java code normally request `org.gradle.usage=java-api`. Variants with a matching Usage are considered by Gradle for the compile graph.

**Do not misunderstand:** the name `apiElements` is a helpful label for reports; the real reason it matches is the compatible set of attributes, **not** Gradle comparing strings `"apiElements"` against `"compileClasspath"`.

### 4.3. The `Variant runtimeElements` section

Meaning: the producer publishes a variant for **runtime**. Consumers resolving `runtimeClasspath` usually request `org.gradle.usage=java-runtime`; Gradle selects the variant matching that requirement.

Both variants may list the same JAR artifact while **dependencies passed to consumers** or variant metadata differ. Two `Artifacts` lines pointing to the same file **do not** mean the api and runtime variants are identical.

### 4.4. Capabilities

Example:

~~~text
Capabilities
    - demo.report:lib:1.0 (default capability)
~~~

The default capability typically carries the component's `group:name:version` coordinates. With a library configured as `group="demo.report"`, project name `lib`, and version `1.0`, the result is `demo.report:lib:1.0`.

A capability is not a JAR file, a Java class, or the `canBeConsumed` property. It describes the **ability/feature** a variant provides. If multiple components/variants supply the **same capability** incompatibly in one graph, Gradle reports a conflict and requires intentional selection.

A variant can also expose custom capabilities defined by plugins or build logic. `outgoingVariants` shows what **capabilities the producer advertises** instead of guessing from artifact names.

### 4.5. Attributes

Example:

~~~text
Attributes
    - org.gradle.category            = library
    - org.gradle.dependency.bundling = external
    - org.gradle.jvm.version         = 17
    - org.gradle.libraryelements     = jar
    - org.gradle.usage               = java-api
~~~

Read each line as:

- `org.gradle.category=library`: variant is a library, distinct from documentation or verification forms.
- `org.gradle.dependency.bundling=external`: describes how the variant packages dependencies; it does not mean the JAR embeds all dependencies inside itself.
- `org.gradle.jvm.version=17`: JVM target / minimum compatible version published by the producer; compare against the consumer's JVM requirement.
- `org.gradle.libraryelements=jar`: primary variant/artifact uses JAR form.
- `org.gradle.usage=java-api`: variant is intended for Java API usage.
- `org.gradle.usage=java-runtime` on `runtimeElements`: variant is intended for execution.

Attributes are variant selection metadata, **not proof** that Java sources have actually been compiled successfully. A report can list expected artifacts before the `jar` task has ever run.

### 4.6. Artifacts

~~~text
Artifacts
    - build/libs/lib-1.0.jar (artifactType = jar)
~~~

This is the artifact the producer publishes for the variant. The report lists the expected path/artifact; **it does not necessarily build the JAR just by running the report**. To verify the artifact exists and is readable, run the `jar`/`build` task or a consuming task and inspect the file.

## 5. Secondary Variants — A Very Easy Section to Misread

In the Java plugin, alongside a primary variant like `apiElements`, the report can show:

~~~text
Secondary Variants (*)

    --------------------------------------------------
    Secondary Variant classes
    --------------------------------------------------
    Directories containing compiled class files for main.

    Attributes
        - org.gradle.category            = library
        - org.gradle.libraryelements     = classes
        - org.gradle.usage               = java-api

    Artifacts
        - build/classes/java/main (artifactType = java-classes-directory)
~~~

This is a **shortened excerpt**: the real report may print more attributes. Secondary variants or *secondary artifact sets* provide alternative **artifact forms** for an already-selected variant. For instance, a consumer needing class files can consume `build/classes/java/main` instead of waiting for and reading a JAR.

**Two steps to distinguish:**

1. **Dependency graph variant selection:** picks the suitable API/runtime component based on requirements; the primary variant's dependencies participate in the graph.
2. **Artifact selection:** picks the right artifact set (JAR, classes directory, resources directory, etc.), possibly via secondary variants or artifact transforms.

A secondary variant **does not create a separate dependency graph** like a primary variant. So do not conclude "the producer has a `classes` secondary variant, so there must be an extra module dependency named classes."

You may also see a `resources` secondary variant on `runtimeElements`, pointing to `build/resources/main`. This lets Gradle supply resource directories directly when appropriate.

### 5.1. The `(*)` marker in `Secondary Variants (*)`

The asterisk in this heading belongs to the report's secondary variants annotation—it is **not** the `(*)` marker used in `gradle dependencies` to mark deduplicated dependency subtrees. Different reports use different annotation conventions; always read headings and context.

### 5.2. A common point of confusion: producer jar vs. consumer classes

`outgoingVariants` might show for `apiElements`:

~~~text
org.gradle.libraryelements = jar
~~~

while `resolvableConfigurations --configuration compileClasspath` shows:

~~~text
org.gradle.libraryelements = classes
~~~

That **is not automatically a variant mismatch error**. Gradle has compatibility rules and an artifact selection step; the Java plugin can use the secondary `classes` artifact set for faster compilation. Inspect `dependencyInsight` and the compile task itself rather than jumping to "jar and classes differ, so it must be No matching variant."

## 6. CLI Options for `outgoingVariants`

| Command | Result |
| --- | --- |
| `./gradlew :lib:outgoingVariants` | Lists outgoing variants reported by default |
| `./gradlew :lib:outgoingVariants --variant apiElements` | Shows only the `apiElements` variant |
| `./gradlew :lib:outgoingVariants --variant runtimeElements` | Shows only the `runtimeElements` variant |
| `./gradlew :lib:outgoingVariants --all` | Includes legacy/deprecated/attributeless configurations |
| `./gradlew :lib:outgoingVariants --no-all` | Excludes `--all` additions from the report |

Examples:

~~~bash
./gradlew :lib:outgoingVariants --variant apiElements
./gradlew :lib:outgoingVariants --variant runtimeElements
./gradlew :lib:outgoingVariants --all
~~~

**Note:** `--variant` selects a **variant to display**; it does not force consumers to actually resolve that variant. To inspect actual variant selection, check consumer requirements, attributes, and `dependencyInsight`.

### 6.1. When to use `--all`?

In modern Gradle versions, especially following changes in the Gradle 9.x line, the default report may hide configurations **without attributes**, because they cannot participate in variant-aware selection. `--all` reveals legacy/deprecated entries and marks attributeless entries with `(n)`.

If a custom configuration you just created **does not appear**, do not immediately assume no plugin created it. Run:

~~~bash
./gradlew :lib:outgoingVariants --all
~~~

Then look for an entry marked `(n)`. However, appearing under `--all` **does not guarantee** it can be selected by variant-aware dependency resolution. An attributeless entry is usually not a proper public variant; confirm its role and attributes before trying to use it.

### 6.2. Other markers

- `(n)`: entry has no attributes and cannot be selected via normal variant-aware matching.
- `(i)`: depending on Gradle version, can mark an incubating entry/feature.
- Legacy/deprecated entries can be revealed with `--all`.
- `Secondary Variants (*)` is a group of auxiliary artifact variants, not a set of new tasks.

Do not treat markers as errors if there is no error message. Read the descriptions, attributes, capabilities, and artifact paths.

## 7. What Report Is `resolvableConfigurations`?

`resolvableConfigurations` displays the **configurations a project can resolve** to obtain dependencies. Whereas `outgoingVariants` answers "what can I provide?", this report answers "what do I request when resolving?".

With the Java/Application plugin, common names are:

- `compileClasspath` — dependencies resolved to compile main Java code.
- `runtimeClasspath` — dependencies resolved when running the application.
- `testCompileClasspath` — compiling tests.
- `testRuntimeClasspath` — running tests.
- `annotationProcessor` — dedicated classpath for annotation processors.
- Custom configurations created by plugins or project scripts.

From the multi-project build root:

~~~bash
./gradlew :app:resolvableConfigurations
~~~

This command inspects **consumer `:app`**. If you run `:lib:resolvableConfigurations`, you are viewing **what `:lib` needs when consuming dependencies**, not the variants `:lib` publishes to the app.

### 7.1. Example report entry

~~~text
--------------------------------------------------
Configuration compileClasspath
--------------------------------------------------
Description = Compile classpath for source set 'main'.

Attributes
    - org.gradle.category            = library
    - org.gradle.dependency.bundling = external
    - org.gradle.jvm.environment     = standard-jvm
    - org.gradle.jvm.version         = 17
    - org.gradle.libraryelements     = classes
    - org.gradle.usage               = java-api

Extended Configurations
    - compileOnly
    - implementation
~~~

This is a **shortened illustrative excerpt** matching the Java 17 toolchain in this lesson's example; line order and exact attributes are not guaranteed identical across all Gradle/plugin versions.

Meaning:

- `Configuration compileClasspath` is a **resolvable configuration**.
- `Description` is the description configured by the plugin.
- `Attributes` express compile-time needs: Java API, JVM version, and suitable library elements.
- `Extended Configurations` lists the **dependency scopes this configuration inherits from** via `extendsFrom`.

**Note:** `compileOnly` and `implementation` under `Extended Configurations` are dependency declaration scopes. They are **not** two built projects, two separate artifacts, or already-selected variants.

### 7.2. Runtime classpath

~~~text
--------------------------------------------------
Configuration runtimeClasspath
--------------------------------------------------
Description = Runtime classpath of source set 'main'.

Attributes
    - org.gradle.category            = library
    - org.gradle.dependency.bundling = external
    - org.gradle.jvm.environment     = standard-jvm
    - org.gradle.jvm.version         = 17
    - org.gradle.libraryelements     = jar
    - org.gradle.usage               = java-runtime

Extended Configurations
    - implementation
    - runtimeOnly
~~~

Visible differences compared to `compileClasspath`:

- `org.gradle.usage=java-runtime` instead of `java-api`.
- `org.gradle.libraryelements=jar` instead of `classes` (depending on plugin/Gradle).
- Extends `runtimeOnly` instead of `compileOnly`.

Thus a single direct project dependency `implementation(project(":lib"))` resolves to **different variants** at compile time and runtime. The consumer does not need two separate project dependencies just to "ask for lib API and then lib runtime."

### 7.3. What does Extended Configurations mean?

Relationship:

~~~text
compileOnly       implementation
     \             /
      \           /
       compileClasspath

runtimeOnly       implementation
     \             /
      \           /
       runtimeClasspath
~~~

The arrows mean `compileClasspath.extendsFrom(compileOnly, implementation)` and `runtimeClasspath.extendsFrom(runtimeOnly, implementation)` at the model level. Because of this, dependency declarations in `implementation` enter both graphs, while `compileOnly` and `runtimeOnly` apply only to their respective scopes.

**`extendsFrom` does not copy attributes automatically.** A resolvable configuration maintains its own attributes for selecting variants. Never read `Extended Configurations` as a list of inherited attributes.

### 7.4. Compatibility and disambiguation rules

The report may include a summary of attributes affected by **compatibility rules** or **disambiguation rules**. Meaning:

- **Compatibility rule** decides whether two different attribute values can be considered compatible.
- **Disambiguation rule** helps Gradle choose among remaining compatible candidates.
- Some rules come from the Java ecosystem/plugins, and others are defined by custom plugins or build logic.

You do not need to memorize the exact algorithm to get started. When you see Java target 17 vs. consumer target 11, check **JVM compatibility**; when two similar variants both satisfy requirements, inspect distinguishing rules and attributes.

## 8. CLI Options for `resolvableConfigurations`

| Command | Meaning |
| --- | --- |
| `./gradlew :app:resolvableConfigurations` | View default resolvable configurations |
| `./gradlew :app:resolvableConfigurations --configuration compileClasspath` | View only `compileClasspath` |
| `./gradlew :app:resolvableConfigurations --configuration runtimeClasspath` | View only `runtimeClasspath` |
| `./gradlew :app:resolvableConfigurations --recursive` | Show transitively inherited ancestor configurations too |
| `./gradlew :app:resolvableConfigurations --no-recursive` | Do not expand transitive `extendsFrom` relationships |
| `./gradlew :app:resolvableConfigurations --all` | Include legacy/deprecated/attributeless entries |
| `./gradlew :app:resolvableConfigurations --no-all` | Restrict to the default reported set |

Practice commands:

~~~bash
./gradlew :app:resolvableConfigurations --configuration compileClasspath
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath --recursive
./gradlew :app:resolvableConfigurations --all
~~~

**Differences from `outgoingVariants`:**

- `--configuration` filters a **consumer configuration** in `resolvableConfigurations`.
- `--variant` filters a **producer variant** in `outgoingVariants`.
- `--recursive` relates to **Extended Configurations** in `resolvableConfigurations`, not an option needed for `outgoingVariants`.
- `--all` expands **report output**; it **does not** request "download all dependencies."

If an expected configuration does not appear in the report, check whether the plugin creates it and try `--all` if you suspect it lacks attributes or is a legacy scope. Never arbitrarily create a configuration named `compileClasspath` when the Java plugin already manages it.

### 8.1. Attributeless entries

Under newer Gradle reporting behavior, attributeless entries can be hidden by default and appear with marker `(n)` when `--all` is passed. Do not assume that hiding it means "Gradle does not know this configuration exists"; it may simply not participate in variant-aware selection.

A custom configuration can still hold dependencies, yet safely selecting the right producer variant normally requires proper **consumer attributes**. Especially with multi-variant project dependencies, an under-specified custom resolvable configuration can cause ambiguity.

## 9. Placing Both Reports Side by Side: Matching Requirements and Offerings

The most effective approach is **inspecting a producer project and a consumer project in the same build**.

| What you want to know | Producer `:lib` | Consumer `:app` |
| --- | --- | --- |
| Reporting task | `:lib:outgoingVariants` | `:app:resolvableConfigurations` |
| What to inspect | `apiElements`, `runtimeElements` | `compileClasspath`, `runtimeClasspath` |
| Usage for compile | `java-api` | `java-api` |
| Usage for runtime | `java-runtime` | `java-runtime` |
| Common category | `library` | `library` |
| JVM version | Producer's target JVM | Consumer's requested JVM |
| Capability | Published module/capability | Capability requested via dependency/selection |
| Artifacts | JAR, classes/resources artifact sets | Format needed by consumer, selected on resolution |
| Extended Configurations | Not the focus of `outgoingVariants` | `compileOnly`/`implementation`, `runtimeOnly`/`implementation` |

Using a minimal "comparison table":

~~~text
:app compileClasspath: org.gradle.usage = java-api
    :lib apiElements: org.gradle.usage = java-api
    => matching candidate for compile graph

:app runtimeClasspath: org.gradle.usage = java-runtime
    :lib runtimeElements: org.gradle.usage = java-runtime
    => matching candidate for runtime graph
~~~

This is a **conceptual model**. Gradle also considers category, JVM compatibility, library elements, capabilities, and other rules/attributes. Never compare only usage and declare a guaranteed match across every plugin ecosystem.

### 9.1. Must attributes on both sides match literally?

**Not necessarily.** Rules allow compatible values that are not character-for-character identical. For instance, a Java consumer can ask for a classes directory while the producer primarily builds a JAR and exposes a secondary `classes` artifact set, so artifact selection still succeeds.

However, some differences are genuinely incompatible:

~~~text
Consumer :app:runtimeClasspath requires running on Java 11.
Producer :lib:runtimeElements requires JVM target 17.
~~~

In that case, if no Java 11-compatible producer variant exists, Gradle reports **No matching variant** for the project dependency—Java 17 class files cannot be assumed to run on JVM 11.

### 9.2. Different variant names do not automatically cause errors

Suppose a custom plugin names a variant `optimizedRuntime`, while its attributes still match the consumer's runtime requirements. Gradle does not require the name `runtimeElements` to match. Conversely, a variant **named** `runtimeElements` lacking the right attributes may not get selected.

**Rule of thumb:** verify **attributes and capabilities**, do not "fix errors" by renaming configurations to look alike.

## 10. Complete Java 17 Project with Producer and Consumer

This example is **runnable** with JDK 17 and a compatible Gradle version (project Wrapper preferred). No external dependency downloads are needed because `:app` only depends on `:lib`. Both use Gradle Kotlin DSL.

### 10.1. Directory layout

~~~text
variant-report-lab/
├── settings.gradle.kts
├── lib/
│   ├── build.gradle.kts
│   └── src/
│       └── main/
│           └── java/
│               └── demo/
│                   └── lib/
│                       └── Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/
        └── main/
            └── java/
                └── demo/
                    └── app/
                        └── Main.java
~~~

No root `build.gradle.kts` is needed for this simple example; Gradle settings define the root and two subprojects. You can add an empty root build script if your organization requires one, though it is unnecessary to run the lesson.

### 10.2. settings.gradle.kts

~~~kotlin
rootProject.name = "variant-report-lab"

include(":lib", ":app")
~~~

`:lib` and `:app` are project paths, not variant names.

### 10.3. lib/build.gradle.kts

~~~kotlin
plugins {
    id("java-library")
}

group = "demo.report"
version = "1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

Explanation:

- `java-library` applies Java support and publishes API/runtime variants for consumers.
- `group`, project name `lib`, and `version` produce the default capability `demo.report:lib:1.0`.
- Java 17 toolchain causes the JVM target to be published in JVM attributes appropriate for this build.
- No external repositories or modules are needed because only internal Java sources are built.
- Reporting tasks are built into Gradle; **you do not write `tasks.register("outgoingVariants")` yourself**.

### 10.4. lib/src/main/java/demo/lib/Greeting.java

~~~java
package demo.lib;

public final class Greeting {
    private Greeting() {
    }

    public static String sayHello() {
        return "Hello from library";
    }
}
~~~

Valid Java 17 code. Public API `sayHello()` returns a string; this is the class the consumer uses at compile time and runtime.

### 10.5. app/build.gradle.kts

~~~kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":lib"))
}

application {
    mainClass.set("demo.app.Main")
}
~~~

Meaning:

- `application` creates the `run` task along with Java compile/run configurations.
- `implementation(project(":lib"))` declares a **project dependency**; Gradle selects `:lib`'s variant based on `:app`'s requirements.
- `mainClass` must match the fully qualified name of `Main.java` below.
- Do not write `implementation(project(":lib", configuration = "apiElements"))`. Explicitly picking a variant by name bypasses normal variant-aware matching and is not the default choice.

### 10.6. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.lib.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.sayHello());
    }
}
~~~

### 10.7. Verify Java 17 runtime

From the `variant-report-lab` root:

~~~bash
gradle --quiet :app:run
~~~

Exact stdout emitted by the Java program:

~~~text
Hello from library
~~~

Gradle automatically sets up the dependencies needed to compile the library's Java sources before the app uses them. `implementation(project(":lib"))` supplies the project dependency; you do not manually copy JARs into the app directory.

If you have created the Wrapper, use:

~~~bash
# macOS/Linux
./gradlew --quiet :app:run

# Windows PowerShell/cmd
gradlew.bat --quiet :app:run
~~~

Do not assume a Wrapper already exists in a fresh project. If none is present yet, use a compatible installed Gradle and optionally generate a Wrapper via `gradle wrapper` to share the Gradle version.

### 10.8. Step 1: inspect producer :lib

~~~bash
gradle :lib:outgoingVariants
gradle :lib:outgoingVariants --variant apiElements
gradle :lib:outgoingVariants --variant runtimeElements
~~~

Look for two blocks:

~~~text
Variant apiElements
  Capabilities
    - demo.report:lib:1.0 (default capability)
  Attributes
    - org.gradle.usage = java-api
    - org.gradle.jvm.version = 17
  Artifacts
    - build/libs/lib-1.0.jar

Variant runtimeElements
  Capabilities
    - demo.report:lib:1.0 (default capability)
  Attributes
    - org.gradle.usage = java-runtime
    - org.gradle.jvm.version = 17
  Artifacts
    - build/libs/lib-1.0.jar
~~~

The excerpt above **intentionally omits other lines** like category, bundling, and library elements to focus on Usage/JVM/capability. The real report may also show `Secondary Variants`, `mainSourceElements`, or other markers.

### 10.9. Step 2: inspect consumer :app

~~~bash
gradle :app:resolvableConfigurations --configuration compileClasspath
gradle :app:resolvableConfigurations --configuration runtimeClasspath
~~~

Read the two expected sections:

~~~text
Configuration compileClasspath
  Attributes
    - org.gradle.usage = java-api
    - org.gradle.jvm.version = 17
  Extended Configurations
    - compileOnly
    - implementation

Configuration runtimeClasspath
  Attributes
    - org.gradle.usage = java-runtime
    - org.gradle.jvm.version = 17
  Extended Configurations
    - implementation
    - runtimeOnly
~~~

This is a **summary of the results**, not verbatim stdout. From it, you can explain:

- When `:app:compileJava` needs `:lib`, consumer `compileClasspath` wants Java API.
- When `:app:run` needs `:lib`, consumer `runtimeClasspath` wants Java runtime.
- Producer provides two distinct variants; Gradle has enough information to choose for each context.
- The dependency declaration in `app/build.gradle.kts` remains a **single line** `implementation(project(":lib"))`.

### 10.10. Step 3: use dependencyInsight to verify the selected variant

~~~bash
gradle :app:dependencyInsight --dependency lib --configuration compileClasspath
gradle :app:dependencyInsight --dependency lib --configuration runtimeClasspath
~~~

Depending on Gradle version, the report lists the **selected variant** and a requested/provided attributes table. For a project dependency, the displayed name may be `project :lib` rather than a Maven module coordinate. Read the **variant name**, attribute table, and selection reasons to confirm they align with the explanation above.

To also see candidate variants where Gradle supports it:

~~~bash
gradle :app:dependencyInsight --dependency lib --configuration compileClasspath --all-variants
~~~

`--all-variants` displays more variant info when supported and when the configuration was not already resolved earlier in the same build; it is an analysis aid, **not a replacement** for the two primary reports.

### 10.11. Step 4: inspect the dependency tree

~~~bash
gradle :app:dependencies --configuration compileClasspath
gradle :app:dependencies --configuration runtimeClasspath
~~~

For a project without external dependencies, these reports mainly show `project :lib` and its graph. They answer **"which dependencies were resolved?"**, whereas `outgoingVariants` and `resolvableConfigurations` answer **"what does the producer offer and what does the consumer request?"**.

### 10.12. Verifying Java code separately with javac/java

To verify just the Java sources without Gradle:

~~~bash
# macOS/Linux
mkdir -p out-lib out-app
javac -d out-lib lib/src/main/java/demo/lib/Greeting.java
javac -cp out-lib -d out-app app/src/main/java/demo/app/Main.java
java -cp out-lib:out-app demo.app.Main
~~~

Stdout:

~~~text
Hello from library
~~~

On Windows PowerShell/cmd:

~~~bat
mkdir out-lib
mkdir out-app
javac -d out-lib lib\src\main\java\demo\lib\Greeting.java
javac -cp out-lib -d out-app app\src\main\java\demo\app\Main.java
java -cp "out-lib;out-app" demo.app.Main
~~~

If the directories already exist, `mkdir` may report that they exist; skip creation and reuse the output directories. Classpath separator `:` applies to Unix, `;` to Windows.

**Verification limit:** direct `javac`/`java` only verifies the Java sources. It **does not prove Gradle selected `apiElements` or `runtimeElements`**. To inspect variant selection, use the reports and an actual Gradle build.

## 11. Groovy DSL: Still Reading the Same Two Reports

If a project uses `build.gradle` instead of `build.gradle.kts`, reporting task names stay identical.

Equivalent `lib/build.gradle`:

~~~groovy
plugins {
    id 'java-library'
}

group = 'demo.report'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Equivalent `app/build.gradle`:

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
    implementation project(':lib')
}

application {
    mainClass = 'demo.app.Main'
}
~~~

These two snippets are **alternatives** to the Kotlin build scripts in section 10; do not place both script styles in the same project simultaneously without understanding script precedence. Equivalent `settings.gradle`:

~~~groovy
rootProject.name = 'variant-report-lab'
include ':lib', ':app'
~~~

Java classes `Greeting.java` and `Main.java` remain unchanged. Commands stay:

~~~bash
gradle :lib:outgoingVariants
gradle :app:resolvableConfigurations --configuration compileClasspath
gradle --quiet :app:run
~~~

The Kotlin/Groovy difference is solely the **declaration DSL**. Attributes, capabilities, variants, and report tasks remain backed by the same Gradle model.

## 12. Reading Capabilities to Understand Implementation Conflicts

A capability describes an ability provided by a variant, not a task or class name. For example, `demo.report:lib:1.0` is a default capability. Plugins can publish custom capabilities for features.

Conceptual scenario:

~~~text
Project :app
  +-- library-A provides capability com.example:json-engine
  +-- library-B provides capability com.example:json-engine
~~~

If two implementations provide the same competing capability, Gradle reports a conflict when both appear and requires an explicit rule/selection. **Do not fix it by renaming the variant**; names are not the fix. Inspect producer capabilities, the dependency graph, and application requirements, then select the appropriate implementation.

In `outgoingVariants`, look under `Capabilities` to confirm the actual capabilities. In `resolvableConfigurations`, there is not necessarily a dedicated "Selected capabilities" section for every dependency; that report focuses on **consumer configurations and attributes**. To see how a specific dependency was selected or conflicted, use `dependencyInsight` alongside the graph.

### 12.1. Default capability vs. custom capability

- Default capability is typically formed from `group:name:version`.
- Custom capabilities are defined by build logic/plugins to represent specific functionality.
- A producer variant can publish more than one capability depending on configuration.
- Read the exact capability coordinates to see which implementations advertise the same capability.
- Two differently named modules **can still conflict** if they provide the same capability.
- Avoid blanket `exclude` when the issue is a capability conflict; instead, specify the intended provider.

## 13. Reading Java Version Compatibility

A common cause of `No matching variant` is an incompatible JVM target.

Suppose:

~~~text
:app consumer compileClasspath:
  org.gradle.usage = java-api
  org.gradle.jvm.version = 11

:lib producer apiElements:
  org.gradle.usage = java-api
  org.gradle.jvm.version = 17
~~~

If only the Java 17 producer exists, a consumer wanting a library runnable on Java 11 **cannot safely use** Java 17 class files. Gradle rejects the variant because classes compiled for 17 are incompatible with JVM 11.

When encountering a similar error:

1. Run `:lib:outgoingVariants --variant apiElements` to check the producer's JVM target.
2. Run `:app:resolvableConfigurations --configuration compileClasspath` to check the consumer's requested JVM.
3. Compare `org.gradle.jvm.version`, `org.gradle.usage`, category, and library elements.
4. Check each project's actual Java toolchain / `sourceCompatibility` / `targetCompatibility` / `release`.
5. Pick an appropriate toolchain/target or supply a compatible variant rather than disabling variant checks.
6. Re-run compile/test/runtime after fixing.

### 13.1. A toolchain does not force external dependencies to match its version

Configuring:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

requests Java 17 tools for the project's tasks. It **does not** convert a JAR compiled for Java 21 into a Java 17 JAR. If an external dependency only ships Java 21 bytecode, a Java 17 consumer can be blocked during variant selection or fail class loading depending on metadata and artifact types.

Additionally, Gradle has its own JDK requirement **to run Gradle itself**. The project's toolchain and the JVM launching Gradle are two separate things to verify.

## 14. `No matching variant` and `Cannot choose between variants`

### 14.1. No matching variant

This happens when **no producer variant is compatible** with the consumer's request. Example:

~~~text
Consumer requests:
  org.gradle.usage = java-api
  org.gradle.jvm.version = 11

Producer offers only:
  org.gradle.usage = java-runtime
  org.gradle.jvm.version = 17
~~~

No candidate matches compile API + JVM 11. Reports to inspect:

~~~bash
gradle :lib:outgoingVariants --all
gradle :app:resolvableConfigurations --configuration compileClasspath
~~~

Check that the producer has a consumable variant with proper attributes and artifacts, the consumer has valid requests, the right plugins are applied, and the JVM target is compatible.

### 14.2. Cannot choose between variants / Ambiguous variants

If **multiple** variants have compatible attributes and capabilities yet Gradle lacks enough information to pick one, the build fails with ambiguity.

Conceptual example:

~~~text
Consumer asks: org.gradle.usage = java-runtime
Producer offers:
    runtimeStandard: usage=java-runtime, flavor=standard
    runtimeOptimized: usage=java-runtime, flavor=optimized
Consumer does not specify flavor and no rule can disambiguate.
~~~

Identify the **distinguishing attribute**, compatibility/disambiguation rules, and the consumer's goal. Do not work around this by deleting a variant carelessly or adding `dependsOn` between tasks.

### 14.3. Duplicated outgoing variants

If a producer publishes multiple consumable configurations sharing the **exact same attributes and capabilities**, Gradle may emit errors or warnings about indistinguishable variants. Gradle may still let `outgoingVariants` display them leniently so you can pinpoint the conflicting setup.

Inspect:

- Names of the similar variants.
- Where actual attributes and capabilities overlap or differ.
- Which plugin created them.
- Whether an internal-only configuration was mistakenly marked `canBeConsumed`.
- Whether an unnecessary variant should be removed from publishing or given a genuinely meaningful distinguishing attribute.

Never assign fake attributes just to "trick" variant selection. Attributes must express real artifact characteristics.

## 15. Avoid Misinterpreting the Reports

### Misconception 1: "outgoingVariants printed the JAR, so the file must already exist"

Not necessarily. The report lists **published/expected** artifacts. To confirm the JAR exists, run `:lib:jar` or `:lib:build` and check `lib/build/libs`.

### Misconception 2: "resolvableConfigurations lists compileClasspath, so the compiler already ran"

No. It describes resolvable configurations and their attributes; `compileJava` runs only when scheduled and executed.

### Misconception 3: "compileClasspath shows classes while apiElements shows jar: misconfiguration"

Not necessarily. The secondary `classes` artifact set and compatibility/artifact selection make both statements true together.

### Misconception 4: "Only identical names match"

No. Variant matching relies primarily on attributes and capabilities. Variant names are helpful labels for debugging.

### Misconception 5: "api and implementation are outgoing variants"

In the Java Library plugin, `api` and `implementation` are primarily **dependency declaration scopes**; `apiElements` and `runtimeElements` are the typical outgoing variants.

### Misconception 6: "--all means build using all variants"

No. `--all` only expands **report output**. It does not force consumers to resolve every variant or download every artifact.

### Misconception 7: "--variant runtimeElements forces app to use runtimeElements"

No. `--variant` only filters output of the `outgoingVariants` task. Consumer selection still occurs according to dependency requirements.

### Misconception 8: "resolvableConfigurations tells me which module/version was chosen"

It shows **configurations and attributes**, not the full resolved dependency graph. Use `dependencies` and `dependencyInsight` for modules, versions, and paths.

### Misconception 9: "Capabilities are file names"

A capability is a functional/identity property of a component variant, not an artifact file. A default capability like `group:name:version` may look like module coordinates, yet plays a specific role in resolution.

### Misconception 10: "Once a project has variants, other projects see them automatically"

The producer must publish appropriate consumable variants; the consumer must declare a dependency and compatible requirements. Having outgoing variants does not automatically add a project dependency to `:app`.

## 16. When Reports Do Not Appear or Look Different from Examples

Common causes:

- `java-library` not applied: projects using other plugins may publish different variants.
- Task run at **root** instead of `:lib`.
- No `compileClasspath` because the project has no Java/JVM plugin applied.
- Using an older Gradle version without `resolvableConfigurations` (this task was introduced in Gradle 7.5).
- A custom configuration has no attributes and is **hidden by default** in newer Gradle; pass `--all`.
- Missing group/version changing the default capability or JAR path.
- JVM target is not 17 due to different toolchain/compatibility settings.
- External plugins adding extra variants, artifact sets, or capabilities.
- Current Gradle version formats reports differently from older documentation or examples.
- Build script error during configuration phase preventing the report from running.
- Custom configurations created with incorrect `canBeResolved`/`canBeConsumed` roles.
- An entry is a **legacy configuration**, shown only when `--all` is passed.

Troubleshooting order:

1. Check `gradle --version` and `gradle tasks --all` on the project.
2. Verify applied plugins.
3. Run `:lib:outgoingVariants --all` and `:app:resolvableConfigurations --all`.
4. Filter to the relevant variant/configuration instead of reading overly long output.
5. Compare attributes and capabilities.
6. If resolution still fails, run `dependencyInsight` and `dependencies` on the appropriate classpath.
7. Run `:app:compileJava` or `:app:run` to verify end-to-end.

Do not arbitrarily modify configuration roles or attributes just because a report snippet looks slightly different from an example; identify version/plugin differences first.

## 17. Practice Reading Reports by Scenario

### Scenario A: App compiles fine, fails at runtime

`:app:compileClasspath` has `java-api`; `:app:runtimeClasspath` has `java-runtime`. Producer `:lib` has two variants with different dependency sets.

Steps:

1. Run `:lib:outgoingVariants --variant apiElements` and `--variant runtimeElements`.
2. Run `:app:resolvableConfigurations --configuration compileClasspath` and `runtimeClasspath`.
3. Compare Usage, JVM, Category, artifacts, and capabilities.
4. Run `:app:dependencies --configuration runtimeClasspath` to inspect the runtime module graph.
5. Run `:app:run` or production-like tests to uncover missing classes or modules.

Never assume "if compile passes, runtime must be right" when the graphs and variants can differ.

### Scenario B: Unexpected dependency version chosen

The two primary reports show requested and offered variants, but **do not** explain why module version 1.5 was chosen over 1.2. Run:

~~~bash
gradle :app:dependencyInsight --dependency module-name --configuration runtimeClasspath
~~~

In a real build, replace `module-name` with the actual module in the graph. The insight report explains conflict resolution, constraints, and selection reasons. Do not confuse a **version resolution** problem with a **variant selection** problem.

### Scenario C: Library has a secondary classes variant

Producer `apiElements` publishes main JAR artifact and secondary classes directory. Consumer `compileClasspath` asks for `libraryelements=classes`.

This can be normal **artifact selection**. If compilation succeeds, do not force the consumer back to JAR just to make the two attribute tables look identical.

### Scenario D: Custom variant does not appear

Run `outgoingVariants --all`; if it appears with `(n)`, check whether it has necessary attributes and the consumable role. A configuration that is only declarable is not a variant to be published.

### Scenario E: Two libraries share the same capability

Run `outgoingVariants` on each producer and compare `Capabilities`. If the same capability enters the consumer's graph and Gradle reports a conflict, decide which implementation is truly intended and configure capability selection appropriately. Do not try fixing it by tweaking `mainClass` or task order.

## 18. 10-Step Reading and Diagnostic Workflow

1. **Identify producer and consumer.** Usually the producer is a library and the consumer is an application or another library depending on it.
2. **Use the exact task and project path.** `:lib:outgoingVariants`, `:app:resolvableConfigurations`.
3. **Inspect producer variants.** Look for API/runtime, features, and verification variants.
4. **Read Capabilities.** What are the default/custom capability names, and do they collide with other implementations?
5. **Read producer Attributes.** Usage, Category, LibraryElements, JVM, bundling, and plugin-specific attributes.
6. **Read Artifacts.** Does the producer publish a JAR, classes directory, resources, or a custom artifact?
7. **Inspect consumer configurations.** `compileClasspath`/`runtimeClasspath` or the specific configuration of the failing task.
8. **Read consumer Attributes and Extended Configurations.** What does it request, and which scopes supply declarations?
9. **Compare and verify the outcome.** Use `dependencyInsight` to inspect the actual selected variant, `dependencies` for the module graph, and run compile/run/tests.
10. **Apply only evidence-backed edits.** Adjust plugins, JVM toolchains, dependency declarations, capabilities, or attributes as genuinely needed without breaking the rest of the project.

Quick-reference commands:

~~~bash
./gradlew :lib:outgoingVariants
./gradlew :lib:outgoingVariants --variant apiElements
./gradlew :lib:outgoingVariants --variant runtimeElements
./gradlew :lib:outgoingVariants --all

./gradlew :app:resolvableConfigurations
./gradlew :app:resolvableConfigurations --configuration compileClasspath
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath
./gradlew :app:resolvableConfigurations --configuration runtimeClasspath --recursive
./gradlew :app:resolvableConfigurations --all

./gradlew :app:dependencyInsight --dependency lib --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew --quiet :app:run
~~~

These are **read/report/run** commands; reporting tasks do not modify source code or `build.gradle.kts` files. Still, running Gradle executes configuration, accesses caches, or runs tasks needed by commands/plugins—do not equate "report" with a guarantee of zero plugin side effects.

## 19. Self-Check Exercises with Answers

### Exercise 1. Choose the right report

You want to know which JAR/capabilities/attributes `:lib` publishes for `:app` to consume. Which command do you run?

**Answer:**

~~~bash
gradle :lib:outgoingVariants
~~~

Reason: this is the **producer report**. `:app:resolvableConfigurations` describes the app's requirements, not the lib's offerings.

### Exercise 2. View only compile classpath

To read the requirements of `:app:compileClasspath`:

~~~bash
gradle :app:resolvableConfigurations --configuration compileClasspath
~~~

**Answer:** Correct. The report shows compile classpath attributes and Extended Configurations; it does not list the full resolved module graph.

### Exercise 3. Which variant matches java-api?

Producer provides:

~~~text
apiElements: org.gradle.usage=java-api
runtimeElements: org.gradle.usage=java-runtime
~~~

Consumer wants `java-api`. Which variant is the most suitable candidate in the basic Java model?

**Answer:** `apiElements`, assuming other attributes and capabilities are also compatible. The variant name is not the sole reason; usage and attributes/rules decide.

### Exercise 4. Existence vs. execution

`outgoingVariants` prints:

~~~text
Artifacts
  - build/libs/lib-1.0.jar
~~~

Does this prove the file currently exists on disk?

**Answer:** No. This is the **published** artifact declaration. Run `:lib:jar` or a consuming build task and check the output directory to confirm file existence.

### Exercise 5. Classes vs. JAR

Producer `apiElements` says `org.gradle.libraryelements=jar`, while consumer `compileClasspath` says `classes`. Is this definitely an error?

**Answer:** No. The Java ecosystem uses compatibility/artifact selection and the secondary `classes` variant. Check `Secondary Variants`, `dependencyInsight`, and actual compilation.

### Exercise 6. Extended Configurations

The `compileClasspath` report prints:

~~~text
Extended Configurations
  - compileOnly
  - implementation
~~~

Does that mean the app selected variants from two producers named `compileOnly` and `implementation`?

**Answer:** No. Those are **dependency declaration scopes** inherited by `compileClasspath`, not names of selected producer variants.

### Exercise 7. What more does `--all` reveal?

A custom outgoing configuration lacks attributes and does not appear in modern Gradle's default report. Which command checks it?

**Answer:**

~~~bash
gradle :lib:outgoingVariants --all
~~~

If the entry appears marked `(n)`, it lacks attributes and cannot participate in standard variant-aware selection; merely "appearing in the report" does not make it a usable outgoing variant.

### Exercise 8. JVM mismatch

`:app` requires JVM 11, while `:lib` provides only a Java 17 variant. Why can `No matching variant` occur?

**Answer:** Java 17 class files are incompatible with JVM 11. Inspect `org.gradle.jvm.version` in both reports and fix the target/toolchain or provide a compatible variant.

### Exercise 9. Capability conflict

Two modules A and B both publish capability `com.example:engine` and both enter the consumer graph. What should you inspect?

**Answer:** Compare `Capabilities` in `outgoingVariants` of A and B, inspect the consumer's dependency report, and choose an implementation via proper capability selection. Do not merely rename JARs or tasks.

### Exercise 10. Different variant names

Producer has variant `fastRuntime` with usage `java-runtime`; consumer `runtimeClasspath` requests `java-runtime`. Can they match?

**Answer:** Yes, if other attributes, capabilities, and rules align. Gradle does not require the name to be `runtimeElements`.

### Exercise 11. Knowing the selected version

Two different versions of the same module appear in the dependency graph. Is either of the two main reports enough to know for sure which final version was chosen?

**Answer:** No. Use `gradle :app:dependencyInsight --dependency module-name --configuration runtimeClasspath` or `gradle :app:dependencies --configuration runtimeClasspath`.

### Exercise 12. Running Java 17

In the section 10 project, `Greeting.sayHello()` returns `Hello from library` and `Main` prints that value. What will `gradle --quiet :app:run` print?

**Answer:**

~~~text
Hello from library
~~~

If the project fails to compile, check source paths/packages, plugins, JDK/toolchain, and the project dependency before blaming variant errors.

## 20. Cheat Sheet

| What you want to know | Command / where to look |
| --- | --- |
| Which variants does project `:lib` provide? | `gradle :lib:outgoingVariants` |
| Capabilities of `apiElements`? | `gradle :lib:outgoingVariants --variant apiElements` |
| Attributes/artifacts of `runtimeElements`? | `gradle :lib:outgoingVariants --variant runtimeElements` |
| Legacy/attributeless outgoing entries? | `gradle :lib:outgoingVariants --all` |
| Which resolvable configurations does `:app` have? | `gradle :app:resolvableConfigurations` |
| Which attributes does compile consumer request? | `gradle :app:resolvableConfigurations --configuration compileClasspath` |
| Which attributes does runtime consumer request? | `gradle :app:resolvableConfigurations --configuration runtimeClasspath` |
| View transitive extended configurations too? | `gradle :app:resolvableConfigurations --recursive` |
| Legacy/attributeless resolvable entries? | `gradle :app:resolvableConfigurations --all` |
| Which module/variant was ultimately chosen? | `gradle :app:dependencyInsight --dependency lib --configuration compileClasspath` |
| Full resolved dependency graph? | `gradle :app:dependencies --configuration runtimeClasspath` |
| Test the real Java application? | `gradle --quiet :app:run` |

**Conclusion:** Use `outgoingVariants` to inspect **what the producer offers** (variants, capabilities, attributes, artifacts). Use `resolvableConfigurations` to inspect **what the consumer requests** (resolvable configurations, attributes, hierarchy). Place both reports side by side to understand *why a variant can be compatible*, then use `dependencyInsight`/`dependencies` plus an actual compile/run/test to verify the **real selection**. Never guess from configuration names or a single JAR path.

## Official Gradle Documentation

- [Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html) — how variants are selected, **Visualizing Variant Information**, `outgoingVariants`, and `resolvableConfigurations`.
- [Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html) — common attributes and consumer/producer matching.
- [Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html) — declarable/resolvable/consumable roles and configuration inheritance.
- [Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — `api`/`implementation`, `apiElements`/`runtimeElements`.
- [Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — `dependencies` and `dependencyInsight`, including `--all-variants`.
- [Upgrading within Gradle 9.x](https://docs.gradle.org/current/userguide/upgrading_version_9.html) — default hiding of attributeless configurations in reports in newer Gradle 9.x releases.
