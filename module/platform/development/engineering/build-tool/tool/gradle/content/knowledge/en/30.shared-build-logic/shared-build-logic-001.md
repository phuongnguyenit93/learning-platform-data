# Identifying Repeated Configuration and Choosing the Right Reuse Level in Gradle

In a multi-module Java project, you often see similar `build.gradle` or `build.gradle.kts` snippets: every library selects Java 17, uses UTF-8, configures `JavaCompile`, runs JUnit 5, shares quality-check plugins, and sets a few JAR conventions. When a project is still small, copying a configuration snippet can help you experiment quickly. As the number of modules grows, having the same rule in five or ten places easily leads to **configuration drift**: one place gets updated while another is missed, and modules end up with inconsistent versions or behavior.

However, **not every identical line needs to be abstracted**. An `application`, a public `java-library`, and a code-generation tool may require different Java policies. If you cram everything into a giant `subprojects {}` block or an "everything" plugin, changing a shared rule can unintentionally affect dozens of modules.

This Knowledge article belongs to the **Shared Build Logic** group in **Gradle Build Tool**, with the topic **"Identifying Repeated Configuration and Choosing the Right Reuse Level"**. The focus is not just knowing how to write a convention plugin, but **identifying the right kind of duplication, choosing a proportional level of reuse, verifying its effectiveness, and keeping clear ownership boundaries**.

You will learn to:

1. Distinguish **syntactically similar configuration** from **truly shared technical rules**.
2. Identify repetition in toolchains, compilers, testing, repositories, plugin versions, dependencies, publications, generated tasks, and CI.
3. Choose among **no abstraction**, local configuration, **version catalog**, `apply from`, `buildSrc`, **included build `build-logic`**, **precompiled convention plugin**, and **binary plugin**.
4. Understand why Gradle recommends avoiding overusing **`allprojects {}` / `subprojects {}` / `afterEvaluate {}`** for cross-project configuration.
5. Complete a full Java 17 lab: extract shared configuration from two library modules into a **Groovy precompiled convention plugin** in an included build while keeping the application configuration separate.
6. Compare with Kotlin DSL, and understand the Provider API, lazy configuration, configuration cache, isolated projects, and the limits of reuse.
7. Have checklists for decision-making, migration, and diagnosing errors when a build logic refactor fails.

**Key takeaway:** reuse at **the right level of a policy** — not at the level of "two code snippets look alike." A convention plugin is valuable when it describes a clear **project role**, is applied explicitly, and can be tested independently.

## 1. Seeing the real problem: syntactic repetition or policy repetition?

Suppose two Java libraries both have:

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}
```

This is a sign of **a shared Java policy**: library modules must be compiled with Java 17, with UTF-8 source encoding and a Java 17 API/bytecode target. If the team decides to move to Java 21, **both** will likely need to be updated. From there, you can consider extracting this into `company.java-library-conventions`.

However, if two modules both have:

```groovy
dependencies {
    implementation 'org.example:some-library:1.2.3'
}
```

then you need to ask: **do both modules use the same library for the same functional reason**, or do they just happen to need that library? If the library is an actual product dependency, forcing it onto every library module via a convention plugin can create coupling and unnecessarily bloat artifacts. **A duplicated dependency declaration alone is not enough to conclude that it must be a shared convention.**

### Three forms of repetition to distinguish

| Form | Sign | How to handle |
| --- | --- | --- |
| **Policy repetition** | Multiple modules enforce the same Java 17, encoding, test runner/quality gates | Convention plugin per project role. |
| **Version data repetition** | Same declarations of JUnit/Guava/SLF4J versions in multiple places | Version catalog, BOM/platform, or targeted dependency constraints. |
| **Accidental repetition** | Two modules share a few lines due to temporary requirements but can change independently | Keep configuration local; avoid premature abstraction. |

A fourth form is **process repetition**: multiple modules define tasks to transform files, generate code, sign artifacts, or invoke external tools. If a task has complex inputs/outputs/behavior, a plain convention plugin may not be enough; you may need a **typed custom task + binary plugin** to ensure correctness, cacheability, and testability.

### Do not judge by line count alone

A three-line snippet like `test { useJUnitPlatform() }` can be a more important shared policy than a 60-line block that only serves a single module type. The decisive signals are:

- **Same reason to change?**
- **Same owner/approver?**
- **Same scope of projects where it applies?**
- **Same release lifecycle?**
- **Must a change be synchronized everywhere?**

That is how you avoid superficial abstraction.

## 2. Inventory configuration layers before refactoring

A build logic audit should classify configuration by function, not just search for identical text.

| Configuration type | Example | Where it should be reused |
| --- | --- | --- |
| **Gradle distribution** | Wrapper version | `gradle-wrapper.properties`, not copying the `gradle` command into each module. |
| **Project graph** | `include ':core', ':app'` | `settings.gradle(.kts)`, not a convention plugin on each Project. |
| **Plugin resolution** | Repositories/plugin IDs | `pluginManagement {}`, plugin aliases, or plugin management policy. |
| **External repositories** | Maven Central/corporate mirror | `dependencyResolutionManagement {}` in settings, following repository mode. |
| **Dependency versions** | JUnit 5, Jackson, Guava | Version catalog, BOM, or platform/constraints. |
| **Compiler/build policy** | Java 17 toolchain, UTF-8, `--release` | Convention plugin, categorized by library/application. |
| **Testing policy** | JUnit Platform, test logging, JVM args | Convention plugin by test suite/project role. |
| **Quality policy** | Checkstyle, Spotless, Jacoco | Convention plugin or dedicated plugin, applied selectively. |
| **Packaging policy** | Jar manifest, reproducible archives | Convention plugin for the corresponding packaging modules. |
| **Module-specific deps** | JDBC driver, HTTP client for one module | Keep in the module's build script. |
| **Custom task logic** | Source/resource generation, schema validation | Typed task; plugin if needed across multiple modules. |
| **Organization-wide behavior** | Internal plugin used across multiple repositories | Binary/published plugin with versioning and tests. |

**Note:** A version catalog helps **standardize names and version declarations**, but **does not force every module to use a dependency** or automatically apply `JavaCompile` options. Conversely, a convention plugin can **apply behavior** to modules that use it, rather than just declaring data. The two tools do not replace each other.

## 3. Questions to identify "true duplication"

Before creating shared build logic, answer:

1. **Across how many modules is it repeated?** Two is a signal, not an absolute threshold. A policy about to apply to ten modules is also worth extracting early.
2. **Is there a shared semantic contract?** "Every Java library compiles with Java 17" is clearer than "every directory whose name starts with `api`."
3. **Must changes happen together?** If one module needs Java 21 while the other must stay on Java 17, identical syntax today does not necessarily mean a shared policy.
4. **What is the scope of application?** Whole build, libraries, applications, generated tools, publishable artifacts, or just one feature?
5. **Is ownership clear?** Does the build platform team have authority to change shared rules while module owners remain responsible for module-specific dependencies?
6. **Does the configuration depend on other plugin types?** For example, the `test` task only exists when the Java plugin is applied; the convention must manage the plugin relationship.
7. **What customization is needed?** Does a policy have 1–2 reasonable parameters, or will it grow into 30 hard-to-understand flags?
8. **Are there side effects when applied?** Does it automatically add dependencies, open network connections, create tasks, or alter archives?
9. **Can it be tested independently?** Using Gradle TestKit or a fixture project to verify the plugin.
10. **Does usage extend beyond a single build?** If across multiple repositories, clear versioning/publishing is needed.
11. **Does it affect performance?** Eager task creation, cross-project configuration, or classpath invalidation?
12. **Does the configuration use Providers and stay compatible with the configuration cache?**
13. **Does it behave differently between CI and IDEs?** An abstraction that only works on one machine is not a solution.
14. **What supporting metadata is needed?** Repository policy belongs in settings, not hidden in a convention that lacks the right lifecycle scope.
15. **If the policy changes, who reviews the migration?** A shared line has a larger blast radius than a local line.

The most important question is **"if one rule changes, must it change everywhere?"**. Answering *yes* suggests a shared abstraction; *no* suggests local configuration or splitting into small capabilities.

## 4. Decision table: which reuse level to choose?

| Situation | Usually suitable option | Why | What not to do |
| --- | --- | --- | --- |
| One module has a custom compiler flag | Keep in `module/build.gradle` | Local policy, clear ownership | Create a plugin for a single line. |
| Two similar snippets with different lifecycles | Keep separate or small helper | Avoid false coupling | Force them to share one large plugin. |
| Same library version used across modules | `libs.versions.toml` version catalog | Single name/version declaration | Automatically add that dependency to every module. |
| Multiple libraries need the same BOM/constraints | Java platform/BOM, dependency constraints | Governs dependency graph | Use a convention plugin in place of platform semantics. |
| Several modules share compilation/test policy | **Precompiled convention plugin** | Reusable behavior, explicit application | `subprojects {}` applied to everything. |
| Two legacy build scripts share a temporary snippet | Applied script `apply from` (conditionally) | Lightweight migration, minimal setup | Treat it as a long-term architecture for a large system. |
| New build with a few experimental conventions | `buildSrc` may suffice | Quick setup, automatic script/plugin classpath | Ignore invalidation/classloader tradeoffs. |
| Monorepo with many modules/teams | Included `build-logic` + convention plugins | Clear build logic boundary, easy to test | Configure all children from root with `allprojects`. |
| Plugin with complex task types/extensions | **Binary plugin** + typed tasks | Strong API, good testing/publishing | Hide all logic inside long closures. |
| Multiple repositories share one policy | Published versioned plugin / platform | Versioning, compatibility, governance | Copy script files manually. |
| Settings-level repositories/plugin resolution | `settings.gradle(.kts)` / Settings plugin | Proper lifecycle and scope | Apply a `Project` plugin expecting to change settings that already ran. |

Do not read the table as a ladder where "higher is always better." **The right abstraction level** is where there is less code **and** readers still understand what happens in a module; not the level with the most layers.

## 5. Measurable signs of repeated configuration

When reviewing a multi-project Gradle repo, look for:

- Many `build.gradle(.kts)` files with the same `java { toolchain { ... } }`.
- Repeated identical `tasks.withType(JavaCompile).configureEach`.
- Identical `Test.useJUnitPlatform()` and test logging configurations copied many times.
- Versions of a dependency/plugin copied to multiple places with inconsistent values.
- Many `plugins { id 'checkstyle' }` blocks accompanied by the same rules file and task wiring.
- One module has a test coverage threshold while another forgot it.
- `tasks.register('generateSomething', Exec)` across modules with different names but the same behavior/argument contract.
- Many scripts using `System.getenv`, `new File`, and build time directly during configuration instead of Gradle Provider APIs.
- Root `subprojects {}` branching on `project.name` to apply individual rules.
- Multiple modules having to be edited simultaneously whenever Java version/JUnit/quality policy changes.

### Not everything needs a plugin, though

For example, if two modules both use:

```groovy
dependencies {
    implementation 'com.example:request-model:1.0.0'
}
```

If that is a **module-specific business dependency**, the module should declare the dependency itself and only put the alias/version into the catalog. A convention plugin should describe **build behavior**, not turn every project into "import all company libraries."

A bad smell is a convention plugin named **`common`** that applies 20 plugins and 30 dependencies while no one can say "common for which role." Meaningful names like `acme.java-library-conventions`, `acme.java-application-conventions`, `acme.integration-tests`, and `acme.publishing` are better because their boundaries are clear.

## 6. Starting point: local build scripts are not always wrong

When you only have one module:

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}
```

This configuration is clear and readable. Creating a `build-logic` included build, plugin DSL, TestKit, and release process just for **one module** can make onboarding harder.

You should **keep it local** when:

- Technical conditions are a genuine exception.
- Experiments need rapid iteration and no policy has formed yet.
- One module uses a different Java version from the rest.
- There are very few lines and editors do not have to touch multiple places.
- The logic truly has no second consumer.
- Differences between modules are likely larger than similarities.

You can extract **a local function/helper** when multiple tasks within **the same project** share the same path computation or string formatting; you should still use appropriate Gradle Provider/File APIs and declare inputs/outputs. Do not rush to move a local helper into a shared plugin when it has no other consumers.

## 7. Version catalog: sharing coordinates and versions without applying behavior

Example `gradle/libs.versions.toml`:

```toml
[versions]
junit = "5.10.2"
guava = "33.2.1-jre"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
junit-launcher = { module = "org.junit.platform:junit-platform-launcher", version = "1.10.2" }
guava = { module = "com.google.guava:guava", version.ref = "guava" }

[plugins]
spotless = { id = "com.diffplug.spotless", version = "6.25.0" }
```

This is an **illustrative snippet for aliases/versions**, not part of the zero-external-dependency Java lab below. Versions are pinned to explain the syntax; before real-world use, check compatibility and your organization's update/security policies.

In a Groovy module script:

```groovy
dependencies {
    testImplementation libs.junit.jupiter
    testRuntimeOnly libs.junit.launcher
}
```

In Kotlin DSL:

```kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}
```

A version catalog:

- Helps **reference the same module/version** through a stable alias.
- Can contain aliases for plugins.
- **Does not automatically inject** dependencies into every project.
- **Does not automatically apply** `useJUnitPlatform()`, Java toolchain, or code quality tasks.
- Is not a mechanism to **strictly force the selected version** when Gradle encounters a conflict; for tight dependency governance you may need platforms, locking/constraints/verification.
- Does not guarantee that the root build's catalog is automatically visible inside a `build-logic` included build: that is an independent build with its own settings/catalog scope.

If the problem is really only **the same version copied in ten places**, a version catalog may suffice; if alongside the version there is also behavior like `useJUnitPlatform()` that must always be enabled, consider **catalog + convention plugin** or an appropriately structured policy.

## 8. Applied script: lightweight option with limitations

An older reuse mechanism:

```groovy
// gradle/java-compile.gradle
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}
```

Groovy DSL modules with the Java plugin:

```groovy
plugins {
    id 'java-library'
}

apply from: rootProject.file('gradle/java-compile.gradle')
```

**This is an illustrative snippet**; `gradle/java-compile.gradle` must exist and the module must already have `JavaCompile` tasks. `apply from` lets you share configuration quickly without setting up a plugin build.

Pros:

- Minimal setup files, easy to migrate from copy/paste in legacy projects.
- Usable when there are a few simple scripts and there is no time to migrate yet.
- Can serve as a temporary transition step.

Cons:

- Applied scripts do not provide the same **plugin ID/capability/typed API** experience as precompiled/binary plugins.
- Harder to manage and test as the script grows, with many implicit assumptions.
- Plugin DSL, lifecycle, accessors, and IDE support are limited compared to convention plugins.
- Consumers may need to understand the application order of plugins and scripts.
- Easily turns into one huge file with logic branching on all project names.

Modern Gradle documentation favors **convention plugins** for shared build behavior, especially in larger repos. **Do not rewrite a complex plugin into an applied script** just to avoid creating `build-logic`.

## 9. Why `allprojects {}` and `subprojects {}` are usually not a good solution

A common legacy pattern at the root:

```groovy
subprojects {
    apply plugin: 'java-library'

    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
        options.release = 17
    }
}
```

This snippet can work in many Gradle versions, but it has drawbacks:

1. **Cross-project configuration:** the root Project directly mutates child Projects.
2. **Implicit behavior:** opening `api/build.gradle` does not immediately reveal that the Java plugin was applied from the root.
3. **Wrong role application:** an application or packaging-only project may unnecessarily have `java-library` applied.
4. **Configuration ordering:** renaming/moving a project or adding a plugin can break assumptions about evaluation order.
5. **Performance:** cross-project configuration can limit caching/parallelization/isolated projects.
6. **Debugging:** a task/plugin error appears in a child project while the root cause sits in a distant root block.
7. **Ownership:** a change at the root has a large blast radius and is hard to review per module scope.

Gradle recommends using convention plugins to describe behavior and **applying them explicitly in the projects that need them**. That creates better project isolation and makes build scripts easier to understand.

### Why shouldn't `afterEvaluate {}` be the default tool?

```groovy
subprojects {
    afterEvaluate {
        // depending on whether a project/plugin has appeared...
    }
}
```

This is an illustrative anti-pattern: deferred mutation of project configuration based on evaluation timing. It makes reasoning and configuration caching harder, especially when one plugin waits for events from another plugin.

Replace it with:

- `plugins { id 'acme.java-library-conventions' }` in appropriate modules.
- `pluginManager.withPlugin('java') { ... }` when a plugin needs to react when the Java plugin is applied.
- `tasks.withType(JavaCompile).configureEach { ... }` to configure tasks lazily.
- **Gradle Property/Provider API** for lazily computed values and declared inputs.
- Convention plugin composition to split capabilities by role.

That does not mean every existing `subprojects {}` must be deleted immediately; when migrating, you need to know which modules it configures and verify no policy is lost. However, **do not choose root cross-project blocks as the default architecture for new build logic**.

## 10. `buildSrc` or included build `build-logic`?

Gradle has two common ways to place reusable logic inside a repository.

| Criterion | `buildSrc` | Included build `build-logic` |
| --- | --- | --- |
| How it joins the main build | Gradle auto-detects it at the root | Root settings declares `includeBuild('build-logic')` or inside `pluginManagement`. |
| Has its own settings/build scripts? | A special build; can have its own config files | An explicit independent Gradle build. |
| Build logic on classpath | BuildSrc outputs are automatically added to main build scripts | Plugins/artifacts are resolved via the included build. |
| Getting started | Convenient for prototypes | Slightly more setup, clear boundaries. |
| Invalidation | Changing `buildSrc` can affect most of the main build's classpath/configuration | Isolation per logic project/plugin offers opportunities to reduce invalidation. |
| Reuse outside repository | Harder if only implicit buildSrc | Easier to transition to publishing plugins/artifacts. |
| Recommendation for large monorepos | Not the default preference | **Currently recommended by Gradle in most cases.** |

**Important note:** do not treat `buildSrc` as "deprecated" or "unable to run on Gradle 9." It remains a supported feature and is useful for small prototypes. The reasons for choosing `build-logic` are modularization, testability, clear boundaries, and performance in large repos — not because `buildSrc` is syntactically wrong.

One caveat when there are too many convention plugins: different combinations of plugins can lead to different **script classpaths**, incurring overhead or Build Services issues; therefore, avoid arbitrarily creating hundreds of tiny plugins. Pick capability sizes so their application is clear without generating too many unnecessary combinations.

### Included builds have independent catalogs/repositories

If the root has `gradle/libs.versions.toml`, `build-logic` does not automatically have all `libs` aliases like the main build. When reuse is needed, you must declare the catalog in **build-logic/settings.gradle(.kts)** or explicitly manage versions differently. External plugin dependencies also require repositories/classpath of **build-logic**, not just the root project's repositories.

## 11. Convention plugin: reusing behavior by project role

A **convention plugin** is a plugin containing conventions chosen by the team. It can:

- Apply core/community plugins.
- Set default Java toolchain, compiler/test/packaging behavior.
- Configure tasks by type or by name via lazy APIs.
- Define extensions/typed inputs for controlled customization by project consumers.
- Organize shared dependencies **if that is a genuine policy**.
- Apply another convention plugin to compose capabilities.

Example names by role:

```text
acme.java-library-conventions
acme.java-application-conventions
acme.integration-tests
acme.quality-gates
acme.publishing
```

A module can use:

```groovy
plugins {
    id 'acme.java-library-conventions'
}
```

Instead of having to know four boilerplate blocks for compiler/test/packaging, the module declares: **"I am a Java library following the team's conventions."** It still declares its own specific dependencies and behavior.

### Precompiled script or binary plugin?

- **Precompiled script plugin**: a `.gradle` or `.gradle.kts` file in `src/main/groovy` or `src/main/kotlin` of the plugin build. Gradle compiles it into a plugin; the ID is typically derived from the filename. Suitable for relatively simple **convention configurations**.
- **Binary plugin**: a class implementing `Plugin<Project>` (Java/Groovy/Kotlin), using typed tasks, extensions, and services. Suitable for **complex logic**, long-lived APIs, extensive testing, and publishing across multiple repositories.
- They can be **combined**: a precompiled convention plugin applies a binary plugin and sets defaults for its types.

**Do not choose a binary plugin just to share three lines of JavaCompile options.** Nor should you stuff a complex custom code generator into a 500-line precompiled script when you need Task properties, work avoidance, and functional tests.

## 12. Complete lab: extracting Java library policy into included `build-logic`

We build a Gradle **8.10.2 + Java 17** project consisting of:

- `:core`: Java library containing a `record Greeting`.
- `:format`: Java library using `:core` to format a message.
- `:app`: Java application using `:format` and printing to stdout.
- `build-logic`: **independent included build** defining `acme.java-library-conventions` via a **Groovy precompiled script plugin**.
- `:core` and `:format` apply the same convention plugin.
- `:app` **does not use the java-library convention**, because an application has a different role; it uses the Application plugin and its own Java 17 configuration. If multiple applications appear, that would be the signal to create an application convention.

Why is this an example of **choosing the right reuse level** rather than just "moving code around"? Because we deliberately **scope** the policy to modules that share the same semantic role.

### 12.1. Lab prerequisites

- Gradle Wrapper **8.10.2**, fully committed (`gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, `gradle/wrapper/gradle-wrapper.properties`).
- JDK 17 discovered by Gradle or a Java 17 toolchain provisioned by a valid resolver.
- No third-party application libraries required; only Gradle core plugins `java-library`, `application`, and `groovy-gradle-plugin` for build logic.
- If Gradle/plugin resolution must access a repository, the environment needs network access or a valid cache. The lab does not require Maven Central access for app code.
- Run from the root containing `settings.gradle`.

### 12.2. Directory tree

```text
reuse-level-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/groovy/
│       └── acme.java-library-conventions.gradle
├── core/
│   ├── build.gradle
│   └── src/main/java/demo/core/Greeting.java
├── format/
│   ├── build.gradle
│   └── src/main/java/demo/format/Formatter.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
```

**All files in the tree are real files to create**; specifically, the Wrapper must be generated via Gradle's `wrapper` task — do not create a dummy `gradle-wrapper.jar`. `build-logic` is **an independent Gradle build**, and must not be declared with `include ':build-logic'` as an ordinary subproject.

### 12.3. Root `settings.gradle`

```groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'reuse-level-lab'

include ':core', ':format', ':app'
```

`pluginManagement { includeBuild('build-logic') }` allows Gradle to resolve **plugin IDs** built inside the included build when modules use `plugins {}`.

`include ':core', ':format', ':app'` registers three ordinary subprojects. They are product/source projects, while `build-logic` has its own settings. Do not mix `include ':build-logic'` into that list.

### 12.4. Root `build.gradle`

```groovy
// Root only contains the build-level entry point.
// Do not apply java-library to every subproject from here.
```

The root script does not need `subprojects {}`, `allprojects {}`, or eager task configuration. Each module applies plugins according to its role.

### 12.5. `build-logic/settings.gradle`

```groovy
rootProject.name = 'build-logic'
```

The included build has its own name/identity. Root settings does not automatically replace `build-logic/settings.gradle`.

### 12.6. `build-logic/build.gradle`

```groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
}
```

`groovy-gradle-plugin` is the plugin supporting **Groovy precompiled script plugins** development. It handles compiling scripts in `src/main/groovy` into plugins with appropriate IDs. `gradlePluginPortal()` provides a resolution source if build logic later has external dependencies/plugin requirements; the lab does not declare a specific third-party library.

**Do not confuse `groovy-gradle-plugin` with the `groovy` plugin used to compile applications written in Groovy.** This plugin is for **plugin development** in the included build.

### 12.7. `build-logic/src/main/groovy/acme.java-library-conventions.gradle`

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

tasks.register('printJavaPolicy') {
    group = 'verification'
    description = 'Print the shared Java compilation policy'

    doLast {
        println 'java-policy=17;encoding=UTF-8'
    }
}
```

This is the **complete convention plugin** for the lab. A file named `acme.java-library-conventions.gradle` is converted by Gradle into a plugin with ID **`acme.java-library-conventions`** (without declaring a Groovy package). The script does:

1. Apply `java-library` to the consumer project.
2. Select Java **17** toolchain.
3. Set JavaCompile source encoding to `UTF-8`.
4. Set Java `--release 17` to constrain the language/API/bytecode target.
5. Register a small task `printJavaPolicy` to demonstrate that the plugin was applied and the textual policy is published.

**The `printJavaPolicy` task only prints a constant string**, so it **does not by itself prove the compiler actually ran with Java 17**. Verify in practice with `compileJava`, `javaToolchains`, and `javap -verbose` later on. Using `tasks.register` and `configureEach` avoids unnecessary eager task realization.

**Do not add product dependencies into the lab's convention plugin**, because `:core` and `:format` share the library role, but their business dependencies are not necessarily the same.

### 12.8. `core/build.gradle`

```groovy
plugins {
    id 'acme.java-library-conventions'
}
```

Only **the project role declaration** remains. No repeated Java toolchain/encoding/release block.

### 12.9. `core/src/main/java/demo/core/Greeting.java`

```java
package demo.core;

public record Greeting(String name) {
    public String render() {
        return "Hello, " + name + "!";
    }
}
```

This is Java 17 source using `record`; via the compiler/toolchain policy, `:core` produces class `demo.core.Greeting`.

### 12.10. `format/build.gradle`

```groovy
plugins {
    id 'acme.java-library-conventions'
}

dependencies {
    implementation project(':core')
}
```

**Important point:** the convention plugin shares the **Java compilation policy**, whereas the `implementation project(':core')` dependency is **a decision specific to the format module**. If you put that project dependency into the shared convention, `:core` could accidentally depend on itself or every library would gain an unwanted dependency.

### 12.11. `format/src/main/java/demo/format/Formatter.java`

```java
package demo.format;

import demo.core.Greeting;
import java.util.Locale;

public final class Formatter {
    private Formatter() {
    }

    public static String uppercase(String name) {
        String value = new Greeting(name).render();
        return value.toUpperCase(Locale.ROOT);
    }
}
```

`Locale.ROOT` makes uppercasing independent of the OS default locale. The public method only returns `String`; therefore `:format` can keep `:core` in `implementation` instead of forcing `api` for the `Greeting` type in a public signature.

### 12.12. `app/build.gradle`

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

dependencies {
    implementation project(':format')
}

application {
    mainClass = 'demo.app.Main'
}
```

Why is the app's Java 17 configuration **still partially duplicated**? That is an intentional decision:

- `:app` is an **application**, not a Java library.
- Applying `acme.java-library-conventions` to the app could give it the wrong role/semantics.
- The lab only has **one app**, so keeping the Java policy local illustrates where not to abstract prematurely.
- If multiple apps appear with the same rules, split out **`acme.java-base`** for compiler policy and `acme.java-application-conventions` for application behavior, or create the corresponding role-specific convention.

This is a case where "a little duplication is still reasonable." The goal is not to reach **zero repeated lines** at all costs, but to keep technical boundaries clear.

### 12.13. `app/src/main/java/demo/app/Main.java`

```java
package demo.app;

import demo.format.Formatter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Formatter.uppercase("Gradle"));
        System.out.println("Modules=core,format,app");
    }
}
```

`Main` has no idea where `build-logic` lives. Compiler and runtime classpaths are organized by Gradle based on project dependencies: app → format → core.

### 12.14. Generating the Gradle Wrapper

If a new project does not have a Wrapper yet and a compatible Gradle version is installed on the machine:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

**Commit all four Wrapper files**, including `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, and `gradle-wrapper.properties`. Those files allow local/CI runs to use the **pinned Gradle distribution** without installing Gradle system-wide every time.

This is the **Wrapper initialization step**, not a command to rerun before every build. If the repository already has a Wrapper, use the committed version per team policy.

### 12.15. Running the lab and verifying results

Linux/macOS:

```bash
./gradlew --version
./gradlew projects
./gradlew :core:compileJava :format:compileJava :app:classes
./gradlew -q :core:printJavaPolicy
./gradlew -q :format:printJavaPolicy
./gradlew -q :app:run
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :core:compileJava :format:compileJava :app:classes
.\gradlew.bat -q :core:printJavaPolicy
.\gradlew.bat -q :format:printJavaPolicy
.\gradlew.bat -q :app:run
```

Stdout of **`:core:printJavaPolicy`**:

```text
java-policy=17;encoding=UTF-8
```

Stdout of **`:format:printJavaPolicy`**:

```text
java-policy=17;encoding=UTF-8
```

Exact stdout **printed by Java `Main.main`** when running **`:app:run`**:

```text
HELLO, GRADLE!
Modules=core,format,app
```

This is the application's stdout. Gradle may still print `BUILD SUCCESSFUL`, task statuses, or Gradle/plugin warnings when running other commands; do not hard-code them as they depend on version/cache.

Check the modules in `./gradlew projects`: root, `:core`, `:format`, `:app` appear in the project graph. `build-logic` **is not an ordinary subproject `:build-logic`**, but an included build providing plugins via plugin resolution.

### 12.16. Standalone compilation/execution with `javac` and `java`

Because the lab's Java source has no external libraries, you can also compile all three files with JDK 17 in the terminal to distinguish **Java language behavior** from **Gradle plugin policy**.

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -encoding UTF-8 -d manual-classes \
    core/src/main/java/demo/core/Greeting.java \
    format/src/main/java/demo/format/Formatter.java \
    app/src/main/java/demo/app/Main.java
java -cp manual-classes demo.app.Main
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force manual-classes | Out-Null
javac --release 17 -encoding UTF-8 -d manual-classes core/src/main/java/demo/core/Greeting.java format/src/main/java/demo/format/Formatter.java app/src/main/java/demo/app/Main.java
java -cp manual-classes demo.app.Main
```

Stdout:

```text
HELLO, GRADLE!
Modules=core,format,app
```

**Limitation of this manual test:** `javac` does not read `build-logic`, `settings.gradle`, or the convention plugin. It only confirms that the Java classes can compile/run with the provided classpath. To prove that the convention plugin was applied properly to the **Gradle build**, you must run `:core:compileJava`, `:format:compileJava`, and/or inspect compiler options/the task model.

### 12.17. Inspecting the bytecode target

After `./gradlew :core:compileJava`, use `javap` from a compatible JDK:

```bash
javap -verbose core/build/classes/java/main/demo/core/Greeting.class
```

Look for:

```text
major version: 61
```

Class file major version **61** corresponds to Java 17. It confirms that Java compiler output matches the target, rather than merely trusting the `printJavaPolicy` task printing a string.

**Do not confuse `--release 17` with the Gradle daemon necessarily running on JDK 17.** The Gradle JVM and the Java toolchain are two separate responsibilities; for JavaCompile, the toolchain determines which compiler is selected according to the configuration.

## 13. Lessons from the lab: role-bounded abstraction

In the initial state, `:core` and `:format` both had the same:

```groovy
plugins { id 'java-library' }

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}
```

After extraction:

```groovy
plugins {
    id 'acme.java-library-conventions'
}
```

This is a good refactor because:

- **Both modules share the same role** as Java libraries.
- **Same compiler policy** that needs to change together.
- **Module-specific dependencies** remain in each module.
- **Consumer plugin ID** clearly states the behavior that will be applied.
- **No cross-project configuration** from root.
- The convention plugin can be tested with fixture builds.
- When adding library module `:analytics`, applying the same plugin ID automatically grants the policy.

Yet the app still has some similar configuration. That **does not make the refactor a failure**, because ideal reusable plugins must reflect **conceptual boundaries**, not just measure lines removed.

### When there are multiple applications

You can extract a base convention plugin setting the Java compiler policy, then compose:

```text
acme.java-base
├── Java 17 toolchain
└── UTF-8 / --release 17

acme.java-library-conventions
├── apply acme.java-base
└── apply java-library

acme.java-application-conventions
├── apply acme.java-base
└── apply application
```

This is an **architecture diagram**, not additional plugin files already created in the lab. When there are enough consumers, you need to define these plugins concretely, apply the right logic, and test the composition. Avoid splitting into too many tiny plugins just for a single flag.

## 14. Kotlin DSL: the same way to choose reuse levels

With Kotlin DSL, use a **precompiled script convention plugin** in `build-logic/src/main/kotlin`, supported by the `kotlin-dsl` plugin. To convert **the entire lab to Kotlin DSL**, replace the corresponding Groovy files while keeping the Java source unchanged.

### 14.1. Root `settings.gradle.kts`

```kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "reuse-level-lab"
include(":core", ":format", ":app")
```

### 14.2. `build-logic/settings.gradle.kts`

```kotlin
rootProject.name = "build-logic"
```

### 14.3. `build-logic/build.gradle.kts`

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
```

### 14.4. `build-logic/src/main/kotlin/acme.java-library-conventions.gradle.kts`

```kotlin
plugins {
    `java-library`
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

tasks.register("printJavaPolicy") {
    group = "verification"
    description = "Print the shared Java compilation policy"

    doLast {
        println("java-policy=17;encoding=UTF-8")
    }
}
```

The filename yields plugin ID `acme.java-library-conventions` per precompiled script plugin conventions. There is no need to write a Kotlin `class AcmePlugin` for an example that only configures defaults.

### 14.5. `core/build.gradle.kts`

```kotlin
plugins {
    id("acme.java-library-conventions")
}
```

### 14.6. `format/build.gradle.kts`

```kotlin
plugins {
    id("acme.java-library-conventions")
}

dependencies {
    implementation(project(":core"))
}
```

### 14.7. `app/build.gradle.kts`

```kotlin
plugins {
    application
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
    implementation(project(":format"))
}

application {
    mainClass.set("demo.app.Main")
}
```

Root `build.gradle.kts` can contain just comments. The Java sources `Greeting.java`, `Formatter.java`, and `Main.java` do not change. Running `./gradlew -q :app:run` still expects:

```text
HELLO, GRADLE!
Modules=core,format,app
```

**Do not keep both `build.gradle` and `build.gradle.kts` in the same project hoping Gradle will "combine" the logic.** Choose one DSL clearly. Switching Groovy → Kotlin may require changing Property API syntax, plugins blocks, type-safe accessors, and dependencies; that is orthogonal to choosing the reuse level.

### Warning about catalogs in precompiled plugins

The root's `libs` alias is not always available inside the plugin sources of an included build. If you put `libs.junit.jupiter` into a precompiled plugin, declare the catalog in **build-logic**'s settings or use a suitable version-management mechanism. For external plugins in a precompiled plugin, `build-logic` needs to add the plugin artifact to its **implementation classpath**, and the plugin script applies the plugin by ID without a `version` inside the precompiled script's `plugins {}`.

## 15. Binary plugin: when reusable logic has become an API

Suppose multiple modules need a generator:

- Takes a JSON schema file via `@InputFile`.
- Takes an output directory `@OutputDirectory`.
- Uses the Worker API or ExecOperations to generate code.
- Takes configuration parameters via an extension with `Property<T>`.
- Has testing, incremental build, and configuration cache requirements.
- Is shared across multiple builds and repositories.

A precompiled script with only a few `tasks.register` closures can become hard to maintain. At that point, consider a **binary plugin** with a `Plugin<Project>` class, custom task types, and a typed extension.

Minimal Java API example of the plugin mechanism:

```java
package demo.buildlogic;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class GreetingPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getTasks().register("greetBuild", task ->
            task.doLast(action ->
                System.out.println("build-policy=hello"))
        );
    }
}
```

**This is a Java snippet, not a standalone runnable plugin.** To use it, you need a plugin development project (`java-gradle-plugin`), the Gradle API classpath, plugin ID registration via `gradlePlugin { plugins { ... } }`, and build/test/publish setup. It is not part of the `build-logic` lab in section 12.

If a plugin needs to provide typed task outputs, production code must go further than the snippet: define a `DefaultTask` subclass, `@Input`, `@InputFile`, `@OutputFile`, lazy `Property`/`Provider` wiring, and task actions that do not access the mutable Project model at the wrong time.

**Do not choose a binary plugin just because a script has many lines.** Choose it when the behavior genuinely requires an API/typed abstractions/test coverage/publishing.

## 16. Laying out responsibilities: one convention plugin should not do everything

An evolvable convention logic architecture:

```text
build-logic/
└── convention plugins
    ├── acme.java-base
    ├── acme.java-library
    ├── acme.java-application
    ├── acme.test-junit
    ├── acme.quality
    └── acme.publish-library
```

However, that is only a **design pattern**. In a repo with 3 modules, creating six plugins right away can be over-engineering.

### How to determine boundaries

**Java base** — can be shared:
- Toolchain version, compiler encoding/`--release`.
- Compiler warnings per policy, shared test defaults when appropriate.
- Reproducible archives if all archive consumers share the policy.

**Java library** — for libraries:
- `java-library` plugin.
- `api` vs `implementation` discipline.
- Publishing convention only if the module is published.

**Java application** — for applications:
- `application` plugin, main class conventions.
- Distribution/start scripts/runtime flags.
- Do not automatically apply `maven-publish` if the app is only run.

**Quality** — applied by role:
- Checkstyle/Spotless tasks.
- Rule files and quality gates.
- Do not force a generator module with no Java sources to run a Java source analyzer.

**Publishing** — controlled permissions:
- Maven repositories/credentials.
- Signing/version policy.
- Do not enable publishing for every internal module.

The important point is that a plugin **is applied where the lifecycle/contract is shared**, rather than having each plugin represent a single individual property.

## 17. "Convention" vs "strictly mandatory policy"

A convention can define a default:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

It provides a default policy, but does not automatically guarantee that every consumer **cannot override** the version after the plugin is applied. If the organization requires strict **enforcement**, you need:

- Governance and tests that detect invalid overrides.
- Distinguishing `convention(...)`, `set(...)`, `finalizeValue()`, and `disallowChanges()` per property/API when designing typed extensions.
- Building a validation task/contract with clear error messages.
- Not locking down every setting when projects need approved exceptions.

**Do not treat configuration inside a convention plugin as an immutable security control.** Module build scripts can still adjust certain properties or apply other plugins; policy compliance requirements need specific verification mechanisms.

### How should exceptions be designed?

Suppose one module needs Java 21 while most modules use Java 17. Options:

1. Keep that module in a different convention role.
2. Allow a typed extension with a validated Java policy version.
3. Design a separate `acme.java-21-tool` plugin if there are multiple consumers.
4. Accept a local override with rationale, comments, and tests, if policy allows.

**Do not add 15 `skipX`, `useY`, `onlyZ` flags to a shared plugin** just so every project type can use it. That is usually a sign the abstraction has outgrown its natural boundary.

## 18. Settings-level policy should not be hidden in a Project plugin

Some configurations have a different scope:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
```

This is **settings scope**. It governs plugin resolution and external repository policy for the build. A `Plugin<Project>` convention plugin is applied after settings decides the project graph and plugin resolution, so it is not the right place to mix in all settings-level rules.

If a repo has many subprojects, centralizing repositories should be handled in settings with `RepositoriesMode` policies when appropriate; do not use:

```groovy
allprojects {
    repositories {
        mavenCentral()
    }
}
```

as the sole solution just because it looks concise. Settings-based policy clarifies resolution sources and reduces the risk of individual modules adding hard-to-audit repositories.

### Settings convention plugins also have tradeoffs

Gradle supports Settings plugins, but they must be available at the right time to apply to `Settings`; `pluginManagement.includeBuild` can be used to resolve a Settings plugin from an included build. For large systems, a **separate minimal settings-plugin build** can reduce impact on build cache/performance compared to mixing all Project plugin logic into the Settings classpath.

Do not create a Settings plugin just to set a `rootProject.name`. The goal is **proper lifecycle scope**, not turning every settings line into a plugin.

## 19. Lazy configuration, Provider API, and task graph

A shared plugin can touch dozens of modules. Therefore, configuration performance matters:

**Do:**

```groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

```groovy
tasks.register('verifyRules') {
    group = 'verification'
    doLast {
        println 'verified-policy=defined'
    }
}
```

These snippets use `configureEach` and `register` to avoid realizing all tasks prematurely.

**Be careful with:**

```groovy
tasks.all { task ->
    // Can configure many unnecessary tasks.
}
```

```groovy
tasks.create('eagerTask') {
    // Creates task eagerly, not the default choice.
}
```

Not every `tasks.all` call is always wrong, but in large convention plugins, prefer lazy registration/configuration.

### Provider/property instead of reading too early

When a task consumes a path or option computed from build properties, prefer `Provider`, `RegularFileProperty`, `DirectoryProperty`, `Property<T>`, and task inputs/outputs. Do not read environment variables at the top level of a build script and stuff them into mutable global state when APIs exist for lazy input tracking.

Conceptual example:

```groovy
def labelProvider = providers.gradleProperty('buildLabel')
    .orElse('local')
```

This is a **Provider**, not a full task yet. A custom typed task can accept `labelProvider` via `Property<String>` and declare `@Input`. If you just call `.get()` at configuration time and print it with `println`, you lose the benefits of lazy/provider input modeling.

### Configuration cache

A widely applied plugin can impact all modules if it:

- Accesses the mutable `Project` model inside task actions inappropriately.
- Invokes processes/network during the configuration phase.
- Captures `Project`, `Configuration`, or unsupported objects in task closures.
- Reads files/env without declaring them as task inputs or configuration inputs.
- Relies on `afterEvaluate` and cross-project configuration ordering.
- Creates tasks without declaring outputs while assuming they are cacheable.

When migrating, test with:

```bash
./gradlew :core:build :format:build --configuration-cache
```

Read actual warnings/errors instead of rushing to disable configuration cache repo-wide. A shared plugin should be **compatible with Gradle optimizations**, not slow down builds just to remove a few dozen lines of boilerplate.

### Isolated projects

Gradle provides project configuration isolation mechanisms to support performance/parallelization. Root `subprojects {}` and configuring other Projects are common obstacles. A convention plugin **applied within the project being configured** reduces cross-project coupling and fits better with newer guidance.

Do not claim that moving every line from root into a plugin automatically makes it "isolated-projects compatible"; the plugin must still avoid cross-project access and use Gradle APIs at the right phase.

## 20. Testing policy with Gradle TestKit and fixture projects

A trustworthy convention plugin should have tests for **behavior**, not just contain constants.

Questions you can verify:

1. Does applying `acme.java-library-conventions` create `compileJava` and `jar`?
2. Does JavaCompile have `options.release=17` and UTF-8?
3. Is Java toolchain 17 selected?
4. Does `printJavaPolicy` print the exact defined line?
5. Are modules that do not apply the plugin left untouched?
6. Does the plugin run with configuration cache per policy?
7. Does building via the Wrapper on a clean checkout require user-specific `init.gradle` or mavenLocal?
8. When upgrading the Gradle version, do plugin APIs and DSL remain compatible?
9. When a project is an `application`, is `java-library` mistakenly applied?
10. When a shared plugin has external dependencies, do build-logic repositories/catalogs resolve properly?

**Gradle TestKit** lets you run Gradle builds of fixtures inside tests, checking task outcomes/stdout/errors. This is an architectural recommendation; the current lab does not include a test project for build-logic because its main goal is **choosing the reuse level**, not teaching the entire test infrastructure.

A practical smoke test in the repo is:

```bash
./gradlew clean :core:compileJava :format:compileJava :app:run
```

Then you can use `javap` to confirm the Java 17 target and compare the app's stdout. For CI, add `test` tasks when the project has real tests, archive reports, and do not rely solely on a task printing a policy string.

## 21. Migration plan without breaking the build

Do not convert 30 modules to a convention plugin in one giant PR without a baseline. An incremental plan:

### Phase A — define scope

1. List modules by **role**: Java library, app, integration test, plugin, packaging-only.
2. Note all shared configurations that share the same meaning.
3. Separate versions/dependencies from task/plugin behavior.
4. Find genuine differences; clarify exceptions.
5. Identify owners and review policy for shared build logic.

### Phase B — select a pilot

1. Pick two small, similar libraries.
2. Record baselines for `./gradlew :module:build`, tests, and artifacts.
3. Create included `build-logic`.
4. Create one clearly named convention plugin.
5. Apply it to the two modules; keep module-specific dependencies local.
6. Check task graph, compiler options, tests, and outputs.

### Phase C — controlled rollout

1. Migrate module groups of the same role gradually, not everything unconditionally.
2. In each PR, compare before/after behavior and verify on a clean build.
3. If many overrides arise, revisit the plugin boundary instead of endlessly adding flags.
4. Put JUnit/catalog/publishing rules in the appropriate layers.
5. Add tests for build-logic and measure configuration time.

### Phase D — stabilize

1. Document plugin IDs and assumptions.
2. Document where to change Java/toolchain/dependency resolution policies.
3. Check configuration cache and Gradle version compatibility.
4. Avoid leaving both root `subprojects {}` and convention plugins accidentally applying the same rule twice.
5. Keep the plugin API simple, with clear ownership and a changelog when needed.

**Do not simultaneously change** the Java version, Gradle Wrapper version, dependency versions, and build logic structure if the PR's goal is solely to remove repeated configuration. Changing too many variables makes regressions hard to pinpoint.

## 22. Easy-to-miss pitfalls: situations and fixes

| Symptom | Cause | How to fix |
| --- | --- | --- |
| A library still uses Java 11 after "sharing" policy | Module did not apply the convention plugin or has an override | Check the module's own `plugins {}` and actual compiler options. |
| App suddenly has Java library tasks | Root `subprojects {}` applies `java-library` wholesale | Switch to role-specific plugins applied explicitly. |
| `Plugin [id: 'acme.java-library-conventions'] was not found` | Root settings has not included build-logic for plugin resolution, or plugin filename/scope is wrong | Check `pluginManagement.includeBuild`, `groovy-gradle-plugin`, and files under `src/main/groovy`. |
| `build-logic` cannot see `libs` alias | Included build has its own catalog/settings | Declare/import catalog in build-logic or use an explicit dependency version policy. |
| Plugin used by only one module is very complex | Premature abstraction | Consider moving back to a local task/script until the contract stabilizes. |
| All modules get JUnit/runtime deps added | Convention plugin shoves business/test deps into every consumer | Choose a test-role plugin or let modules declare them. |
| Script plugin using `plugins {}` fails to run as expected | Limitations of applied scripts and plugin DSL | Convert to an appropriate precompiled convention plugin. |
| Plugin called before the plugin it depends on | Assumption about plugin application order | Have the convention apply needed plugins or use `pluginManager.withPlugin`. |
| Build only works with `afterEvaluate` | Deferred mutation and lifecycle assumptions | Use lazy task/provider/configuration conventions. |
| `subprojects {}` modifies all projects, hard for IDE to trace | Implicit cross-project behavior | Apply convention plugins per module. |
| `buildSrc` change invalidates configuration of many modules | Shared build logic classpath | Consider moving to included `build-logic` to modularize. |
| Configuration cache fails after refactor | Shared plugin accesses Project model in task action | Write typed tasks, Providers, and properly scoped injected services. |
| Root version catalog pinned version, but selected version differs | Version catalog does not enforce all resolution conflicts | Use constraints/platform/locking/verification if governance is needed. |
| Binary plugin shared across two repos without versioning | Copy/pasting plugin source with unmanaged releases | Publish versioned artifacts/plugins and test compatibility. |
| One build-logic change breaks many modules | Large shared plugin blast radius, lacking tests | Fixture tests, pilot migration, PR reviews by owners. |
| `:app:run` fails because `Formatter` class is missing | Module-specific project dependency not declared | Keep `implementation project(':format')` in the app build script. |
| Core Java record fails to compile with Gradle | Toolchain 17 missing, plugin not applied, or different compiler flag | Check `javaToolchains`, plugin application, `javap`, and Gradle logs. |
| CI downloads different plugins than local machine | Inconsistent plugin resolution/catalog/repositories/Wrapper | Pin Wrapper/plugin versions and repository policy. |
| Build is slower after "cleaning up duplication" | Eager tasks, plugin classpath, or too many conventions | Measure configuration time, use `register`/`configureEach`, simplify plugin graph. |

## 23. Typical anti-patterns

### 23.1. "One common plugin for every module"

```groovy
subprojects {
    apply plugin: 'java-library'
    apply plugin: 'maven-publish'
    // and dozens of other dependencies/tasks...
}
```

Problem: makes no distinction between library/application/tool/packaging, accidentally enables publishing, pulls every dependency into every project, and hurts isolation.

**Alternative:** role-specific convention plugins; app, library, and publishing are chosen independently as needed. Multiple plugins can be applied together in projects that genuinely need them.

### 23.2. "Every dependency in the catalog is a policy"

```toml
[libraries]
http = { module = "example:http", version = "1.0" }
```

An alias is only a **reference name**. It does not mean every module must use the `http` library. Inspect the actual dependency graph.

### 23.3. "Stuff exceptions into the convention so everyone shares it"

```text
commonConvention:
  useJava17=true
  skipTest=false
  skipCoverage=true
  isAndroid=false
  isServer=true
  useLegacyCompiler=false
  enablePublishSometimes=true
  ...
```

This is an **anti-pattern illustration**, not valid DSL. When the number of flags grows rapidly, the plugin has become an abstraction without a semantic boundary. Split by roles/capabilities or keep exceptions local.

### 23.4. "Replacing `dependsOn` with configuration order"

If a task needs the output of another task, it is not enough for it to be "declared later" in the script. Shared plugins need **wiring via task dependencies and Provider outputs**, not reliance on line ordering in `build.gradle`. Especially with code generation, wrong task wiring can make a build succeed only when stale outputs remain on disk.

### 23.5. "Running a process at configuration time to check a tool"

If a convention plugin calls `git --version` or downloads a file right when applied, **every module applying the plugin** can trigger side effects even when just running `help`. Move this into a typed task/`ExecOperations` action or use Provider APIs and lifecycle-appropriate validation.

## 24. Rules for coordinating catalog, platform, and convention plugins

The three tools have distinct roles:

- **Version catalog**: defines **aliases** and **requested versions** used in dependency/plugin declarations.
- **Java platform/BOM/constraints**: models **version alignment/constraints in the dependency graph**.
- **Convention plugin**: applies **build behavior/configuration** to a Project.

Architecture example:

```text
settings.gradle
  ├── pluginManagement / dependencyResolutionManagement
  └── include builds/projects

gradle/libs.versions.toml
  └── aliases + versions for dependencies/plugins

build-logic/
  └── acme.java-library-conventions
       ├── apply java-library
       ├── compiler/toolchain/test policies
       └── optional quality conventions

core/build.gradle
  ├── apply acme.java-library-conventions
  └── domain-specific dependencies
```

Not every case needs all three. A project using only core Java with no external deps like the lab may **not need a catalog/platform**. Do not build unnecessary version governance infrastructure just to check off every concept.

## 25. Costs of reuse: blast radius, versioning, and debugging

Extracting shared logic reduces the number of places to edit, in exchange for:

1. **Increased blast radius:** changing a plugin can affect every consuming module.
2. **Classpath/build-logic compilation:** shared code must be compiled/resolved before consumer builds.
3. **Upgrade compatibility:** Gradle/Kotlin DSL/Groovy APIs can change across versions.
4. **Testing responsibility:** shared rules need fixture/functional tests rather than trusting a single module.
5. **Longer debugging path:** when `:format:compileJava` fails, the cause may be in `build-logic` rather than `format/build.gradle`.
6. **Transparent ownership needed:** who approves changes to Java version/quality policies?
7. **Potentially complex plugin graph:** excessive convention composition obscures behavior.
8. **Too coarse granularity:** a "mega-plugin" bundles unrelated behaviors.
9. **Publishing/versioning:** if shared across multiple repositories, versions and compatibility must be explicit.
10. **Security:** build-logic can execute code on developer machines and CI; review plugins/dependencies like production code.

**Measure effectiveness properly** by reduced configuration errors, time to add a new module, build script readability, build performance, testability, and controlled policy changes — not merely by lines deleted.

## 26. Review template for a refactor proposal

When a teammate proposes "pulling all repeated configuration into a plugin," reviewers can use this template:

```text
Policy name:         Java library compilation
Current consumers:   :core, :format, :shared
Expected consumers:  New java-library modules
Shared rules:        Java 17 / UTF-8 / --release 17
Module-owned rules:  implementation dependencies, publishing
Owner:               Build/platform team
Chosen abstraction:  acme.java-library-conventions
Location:            build-logic included build
Rejected options:    subprojects {} / apply from
Customizability:     Java 21 exceptions via different role / review
Verification:        Gradle tasks + javap + clean CI
Risk:                Plugin changes affect all library consumers
Rollback:            Restore local configuration in pilot modules
```

This is a **review checklist template**, not an executable Gradle file. Its value is making rationale and blast radius explicit before editing the repository.

### Completion checklist

- Categorized module roles.
- Confirmed repetition is a **semantic policy**, not accidental copy-paste.
- Chose the right scope: Settings/catalog/Project convention/custom task.
- Piloted with a few modules first.
- Kept project-specific dependencies in modules.
- Verified compiler/runtime/test behavior, not just a task printing a string.
- Tested clean Wrapper build/CI and configuration cache when needed.
- Checked `build-logic` plugin resolution/catalog scope.
- Avoided eager/cross-project mutation.
- Documented plugin ID, ownership, and exceptions.

## 27. Self-check exercises with answers

**Question 1.** Two `build.gradle` files both use Java 17. Must you create a convention plugin right away?

**Answer:** No. Determine whether the two modules share the same **policy and change lifecycle** or are only temporarily identical. A module moving to Java 21 in the future might be better kept separate.

**Question 2.** Multiple modules use the same JUnit version. Is a version catalog enough to share `useJUnitPlatform()`?

**Answer:** No. A catalog manages aliases/versions; Test task behavior needs separate configuration or a convention plugin.

**Question 3.** When is `subprojects {}` a worse solution than a convention plugin?

**Answer:** When the root configures cross-project, making implicit behavior hard to see, applying to the wrong project roles, and hindering isolation/configuration performance.

**Question 4.** Why is `acme.java-library-conventions` clearer than `common`?

**Answer:** The name states the capability and consumer role; `common` easily turns into a dumping ground for unrelated policies.

**Question 5.** Is `buildSrc` removed/deprecated?

**Answer:** No. It is still supported; included `build-logic` is generally recommended for large monorepos because isolation, lifecycle, and testing/reuse are clearer.

**Question 6.** In the lab, why does `:app` not apply `acme.java-library-conventions`?

**Answer:** The app uses the Application plugin and has a different role; applying a library convention just to delete a few more repeated lines is abstracting across the wrong boundary.

**Question 7.** Which file declares the included build providing the convention plugin?

**Answer:** Root `settings.gradle` with `pluginManagement { includeBuild('build-logic') }`.

**Question 8.** Where is the Groovy precompiled plugin file `acme.java-library-conventions.gradle` placed?

**Answer:** `build-logic/src/main/groovy/acme.java-library-conventions.gradle`.

**Question 9.** What is the plugin ID of that file?

**Answer:** `acme.java-library-conventions`.

**Question 10.** What is the stdout of `:core:printJavaPolicy` in the lab?

**Answer:**

```text
java-policy=17;encoding=UTF-8
```

**Question 11.** Does that line by itself prove compiled bytecode is Java 17?

**Answer:** No. It is a constant string; you need actual compilation and can use `javap` to check major version 61.

**Question 12.** What is the expected stdout of Java `:app:run`?

**Answer:**

```text
HELLO, GRADLE!
Modules=core,format,app
```

**Question 13.** Why does `implementation project(':core')` stay in `format/build.gradle`?

**Answer:** It is a feature dependency of `format`, not a policy for every Java library.

**Question 14.** When a plugin needs `@InputFile`/`@OutputDirectory`, Worker API, and a typed extension, which option is more reasonable?

**Answer:** A binary plugin/typed custom task with clear APIs and tests, which can be configured by a convention plugin.

**Question 15.** Does an included build automatically see the root's version catalog?

**Answer:** Not by default. `build-logic` has its own settings/catalog scope; reuse must be configured intentionally.

**Question 16.** Is `apply from` always wrong?

**Answer:** No. It can be useful for small scripts/legacy migration; convention plugins are generally better suited for long-term shared policies.

**Question 17.** When should you create `acme.java-application-conventions`?

**Answer:** When multiple application modules share stable behavior and a common policy owner; not just because the lab has one app.

**Question 18.** What is the risk of changing a shared plugin?

**Answer:** Blast radius to all consumers, requiring tests/gradual migration and owner review.

**Question 19.** What should task registration in a convention use instead of eager `tasks.create`?

**Answer:** `tasks.register`, combined with `tasks.withType(...).configureEach` for shared task policies.

**Question 20.** Should settings-level Maven repository policy be stuffed into a Project convention plugin?

**Answer:** Usually no; use `dependencyResolutionManagement` in settings for the proper scope.

**Question 21.** What does a `--configuration-cache` build failure after a plugin refactor demonstrate?

**Answer:** The plugin may be using incompatible APIs/captures/configuration; read the error and fix it rather than disabling the cache by default.

**Question 22.** Why not apply `maven-publish` to every project via root `subprojects`?

**Answer:** Not every module publishes artifacts; misapplying it can create unnecessary tasks/config and publishing permissions.

**Question 23.** Does a version catalog force every selected dependency version to exactly match what was requested?

**Answer:** Not guaranteed automatically. Gradle dependency graph resolution and constraints/locking/verification must be understood separately.

**Question 24.** Does running the lab manually with `javac` prove the Gradle convention plugin was resolved properly?

**Answer:** No. `javac` does not read Gradle build scripts; you must run Wrapper tasks to verify plugin resolution/configuration.

**Question 25.** What is the most important criterion for choosing an abstraction?

**Answer:** Consumers share **a semantic contract and a reason to change simultaneously**; avoid abstracting just because text looks alike.

## 28. Official references

- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): convention plugins, preferring `build-logic` included build, limits of `buildSrc`, and project roles.
- [Gradle — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): configuring shared build logic with convention plugins, avoiding root cross-project configuration.
- [Gradle — Precompiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html): Groovy/Kotlin script plugins, plugin IDs from filenames, external plugin classpath.
- [Gradle — Sharing Build Logic using buildSrc](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): how `buildSrc` works, precompiled conventions, and consumer modules.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): `includeBuild`, independent settings/repositories, and task/build boundaries.
- [Gradle — General Best Practices](https://docs.gradle.org/current/userguide/best_practices_general.html): not assuming plugin application order and avoiding overusing `allprojects`/`subprojects`/`afterEvaluate`.
- [Gradle — Isolated Projects](https://docs.gradle.org/current/userguide/isolated_projects.html): impact of cross-project configuration and guidance on using conventions.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): aliases, versions, separate catalogs, and version management.
- [Gradle — Implementing Gradle Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): choosing among applied scripts, precompiled scripts, and binary plugins.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `configureEach`, and configuration performance.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): inputs/configuration requirements for shared logic.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): JavaCompile, Java 17 toolchain.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` and project dependencies.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): Java app `run`, mainClass, distribution.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning the Gradle distribution for local/CI.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): functional tests for Gradle plugins.

**Conclusion:** identify repeated configuration by **meaning and reason to change**, not by the number of matching lines. Choose **local configuration** for exceptions and small projects, **version catalog/platform** for dependency data/governance, **convention plugins** for repeated project behavior with clear boundaries, **binary plugins** for complex logic with APIs/typed tasks, and **included `build-logic`** for large-scale shared build logic. Keep Settings-level policies in Settings; avoid applying everything to every project via `subprojects {}`. Most importantly, verify **real behavior** via the Wrapper, Java 17 compilation, tasks, tests, and CI — not just by counting deleted configuration lines.