# Organizing a Version Strategy for Multi-Module Systems in Gradle

A single-module project usually has a few dozen dependencies, so writing versions directly in `build.gradle` remains relatively easy to follow. When a system grows to dozens of modules (`:core`, `:api`, `:data`, `:service`, `:web`, test modules, build-logic plugins), a “let each module declare its own version” strategy quickly causes trouble: two modules use two versions of the same library, a transitive dependency unexpectedly bumps a version, plugin versions drift away from libraries, and CI fails to resolve the same dependency graph as a developer's laptop.

A **version strategy for multi-module systems** is not merely moving every version string into an `ext` map. A sound design must answer distinct questions:

- **Where are declarations kept?** Use a **version catalog** (`gradle/libs.versions.toml`) to standardize library names, coordinates, and requested versions.
- **By what rules are versions resolved?** Use **platforms/BOMs** and **dependency constraints** to guide which versions are selected across the dependency graph, including transitive dependencies.
- **When is a single tested version required?** Use **dependency locking**, strict constraints, or controlled release policies.
- **Who governs plugins and repositories?** Use `pluginManagement`, plugin aliases, and `dependencyResolutionManagement.repositories` in their proper scopes.
- **How are versions upgraded safely?** Classify changes, inspect graphs, run multi-module tests, review lockfiles, and maintain rollback paths.

This lesson belongs to **Catalogs and platforms** in **Build Tool Gradle**. It walks from fundamentals to a hands-on **Gradle Wrapper + Java 17** lab featuring a three-module system with a **version catalog as the declaration source** and a **Java platform as the constraint source**. Groovy DSL examples serve as the main runnable version; Kotlin DSL and advanced scenarios are clearly separated.

## 1. First, Distinguish Five Mechanisms Often Lumped Together as “Version Management”

| Mechanism | Responsibility | Affects Dependency Resolution? | Enough on Its Own for Reproducible Builds? |
| --- | --- | --- | --- |
| **Version catalog** | Names aliases, centralizes coordinates and *requested* versions | Only when an alias is used in `dependencies`; the catalog itself does not force selected versions | **No**: conflict resolution can still select another version. |
| **Platform/BOM** | Publishes dependency constraints for a group of modules | **Yes**, once the platform enters the graph via `platform(...)` | Not completely if constraints are soft or artifacts can be republished. |
| **Rich version constraints** | Expresses `prefer`, `require`, `strictly`, `reject` | **Yes**; adjusts permitted/preferred versions | Bounds only part of the policy; does not lock the whole graph or artifact bytes. |
| **Dependency locking** | Saves resolved modules/versions per configuration | **Yes**, controls subsequent resolution results | Fixes versions, yet does not lock bytes of changing/SNAPSHOT artifacts. |
| **Dependency verification** | Verifies checksums/signatures of downloaded artifacts | Not a version-selection tool | Protects integrity against trusted metadata; does not replace locking. |

A key insight: **requested version** and **selected version** can differ.

```text
Module :app requests     com.example:client:1.0
  └── transitively asks  org.example:codec:2.5

Module :service requests org.example:codec:2.6

Gradle graph resolution may pick codec:2.6
(unless other constraints/rules prevent it)
```

Even if the catalog says `codec = "2.5"`, when `2.6` is requested in the same graph, the catalog **does not automatically win**. In that case, run `dependencyInsight`, decide the version policy, and add a platform/constraint if needed.

## 2. Three Governance Layers: Declaration Source, Graph Rules, Release State

A maintainable architecture separates three distinct layers:

```mermaid
flowchart TD
    A["Catalog: alias names + requested versions"] --> B["Module declarations"]
    P["Platform / BOM: constraints"] --> R["Gradle dependency resolution"]
    B --> R
    R --> L["Resolved graph per configuration"]
    L --> K["Dependency locking"]
    L --> V["Dependency verification"]
    K --> C["CI: testing and release"]
    V --> C
```

The **declaration layer** answers “which module needs which library?”. Aliases live in the version catalog; usage declarations live in each module's `dependencies`.

The **policy layer** answers “which versions should modules across the system use and which are acceptable?”. Policies live in a `java-platform` project, an external BOM, or a convention plugin with constraints.

The **outcome/release layer** answers “which exact versions and bytes did this build actually use?”. Lockfiles, verification metadata, CI evidence, and publishing workflows answer that question.

A common mistake is merging all three into an `ext.versions` file and assuming every module and transitive dependency is automatically locked. A version map is merely **data**; it has zero effect on the dependency graph until fed into appropriate Gradle APIs.

## 3. Version Catalog: A Shared Language Across Modules

Gradle auto-detects **`gradle/libs.versions.toml`** at the root of a build and exposes the **`libs`** accessor to projects in that build. You do not need to declare `versionCatalogs { create('libs') ... }` for that default file.

Example:

```toml
[versions]
commonsLang = "3.14.0"
guava = "33.2.1-jre"
junit = "5.10.2"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang" }
guava = { module = "com.google.guava:guava", version.ref = "guava" }
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }

[bundles]
core-utils = ["commons-lang3", "guava"]
```

Meaning:

- `[versions]`: logical names for version numbers. Multiple aliases can share one `version.ref` when modules must upgrade together.
- `[libraries]`: group/name and version selector. `junit-jupiter` omits a version because it expects constraints from the JUnit BOM.
- `[bundles]`: shorthand for a group of dependencies declared together. **A bundle is not a BOM** and carries no alignment rules.
- `[plugins]` (unused in this snippet): manages plugin IDs/versions separately for use via `alias(libs.plugins.xyz)` in appropriate build scripts.

In Groovy DSL:

```groovy
dependencies {
    implementation libs.commons.lang3
    implementation libs.guava
    testImplementation libs.junit.jupiter
}
```

In Kotlin DSL:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
    implementation(libs.guava)
    testImplementation(libs.junit.jupiter)
}
```

Alias `commons-lang3` splits in the generated accessor into `libs.commons.lang3`. For aliases with multiple separators, check IDE autocomplete or documentation for the exact generated accessor rather than blindly swapping `-` for `.`.

### 3.1. Catalogs Do Not Auto-Add Libraries to the Classpath

Having a `guava` entry in TOML **does not make every module depend on Guava**. Only modules declaring `implementation(libs.guava)`, `api(libs.guava)`, or an appropriate dependency API bring that module into their graph.

Likewise, having an alias in `[bundles]` does not add that bundle to all subprojects. When using:

```groovy
dependencies {
    implementation libs.bundles.core.utils
}
```

you add the bundle's dependencies to that specific configuration. Do not treat a bundle as a way to force all libraries inside it to share the same version number.

### 3.2. Requested Versions Are Not Hard Pins

```toml
[versions]
codec = "2.5.0"

[libraries]
codec = { module = "org.example:codec", version.ref = "codec" }
```

With the illustrative TOML snippet above, `implementation(libs.codec)` equals a **dependency request** for `codec:2.5.0`. Another transitive dependency can request `codec:2.6.0`; Gradle may select `2.6.0` if graph policies allow it.

When investigating a bug, do not stop at `2.5.0` in the catalog; inspect the **selected version**:

```bash
./gradlew :app:dependencyInsight \
  --dependency codec \
  --configuration runtimeClasspath
```

On Windows, run on one line or use your shell's line-continuation character; `\` here is simply Bash line continuation.

## 4. Java Platform: Where Graph-Wide Constraints Are Published

Gradle includes the core **`java-platform`** plugin. A project applying this plugin publishes a set of constraints rather than ordinary Java source code. Consumers import it with `platform(project(':versions-platform'))`.

**`versions-platform/build.gradle`:**

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api 'com.google.guava:guava:33.2.1-jre'
        api 'org.apache.commons:commons-lang3:3.14.0'
    }
}
```

**A consumer:**

```groovy
dependencies {
    implementation platform(project(':versions-platform'))
    implementation 'com.google.guava:guava'
}
```

Here, the consumer **omits Guava's version** because the platform provides the constraint. Remember:

1. **Constraints do not auto-add modules.** Merely importing the platform does not put Guava on the classpath if no dependency requests it.
2. **Regular constraints do not necessarily force an exact selected version.** When the graph contains higher requests, conflict resolution can pick another version.
3. **A platform is a component in the dependency graph:** constraints apply to both direct and matching transitive dependencies.
4. **A version catalog is just where declarations live**, while a platform is the actual policy consumed in the graph.

### 4.1. How to Avoid Declaring the Same Version in Two Places?

In the platform snippet above, versions were written inline while the catalog also held `guava = "33.2.1-jre"`. Maintaining both manually creates **two sources of truth**.

On Gradle versions supporting catalog provider notation inside constraints (such as Gradle 8.x), connect the platform to the aliases:

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api(libs.guava)
        api(libs.commons.lang3)
    }
}
```

Now the version only needs updating in `gradle/libs.versions.toml`; the platform draws dependency coordinates and requested versions from the same catalog. Consumers can use versioned aliases or versionless dependencies; the platform remains the component injecting constraints into the graph.

**Do not treat an alias as an object applied automatically to every graph:** `api(libs.guava)` takes effect only because it sits inside **`constraints` of an imported platform**.

### 4.2. `platform(...)` vs `enforcedPlatform(...)`

```groovy
dependencies {
    implementation platform(project(':versions-platform'))
}
```

Using a regular platform: constraints participate in conflict resolution and can be influenced by other requests/constraints.

```groovy
dependencies {
    implementation enforcedPlatform(project(':versions-platform'))
}
```

Using an enforced platform: applies **stronger version coercion**, capable of overriding other requests in the graph. If a published library depends on an enforced platform, it can impose coercive rules **onto downstream consumers**, hurting compatibility.

**Recommendation:** prefer `platform` and intentional constraints. Use `enforcedPlatform` only when you truly control the full graph, understand publishing effects, and want a tightly pinned version set. Never reach for it merely because two versions conflict before analyzing why.

## 5. External BOMs: Reusing Publisher-Maintained Version Sets

Many library suites publish **Maven BOMs**. For example, JUnit publishes a BOM for modules in the JUnit ecosystem.

Groovy DSL:

```groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
}
```

Kotlin DSL:

```kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}
```

Thanks to the BOM, `junit-jupiter` does not need a separate version. In a catalog, you can configure:

```toml
[versions]
junit = "5.10.2"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
```

And:

```groovy
dependencies {
    testImplementation platform(libs.junit.bom)
    testImplementation libs.junit.jupiter
}
```

This is a **configuration snippet**, not a full test project. Running JUnit 5 with the Java plugin also requires test classes and appropriate `tasks.withType(Test).configureEach { useJUnitPlatform() }`.

### When Should You Choose an Existing BOM?

- Multiple modules of an ecosystem (JUnit, Jackson, Spring) must be confirmed compatible by the publisher.
- You do not want to manually maintain dozens of interrelated sub-versions.
- The BOM is properly published and you trust its source, versions, and metadata.

**Do not build an internal platform just to copy every version already well-managed by an official BOM**, unless you need to layer corporate policy on top (shared bounds, allowed ranges, mandatory approved versions).

### How Do Gradle Platforms Differ From Maven BOMs?

| Criterion | Gradle `java-platform` | External Maven BOM |
| --- | --- | --- |
| Where managed | A project in the build or a published platform artifact | Publisher's BOM artifact in a Maven repository |
| Usage | `platform(project(':versions-platform'))` or module GAV | `platform('group:bom:version')` |
| Core contents | Dependency constraints, supporting rich constraints | Dependency management translated by Gradle into constraints |
| Gradle metadata model | Can publish rich metadata when published | Maven POM/BOM represents fewer Gradle features |
| When to use | Organizational/multi-module internal version rules | Aligning a library suite that ships an official BOM |

When a build uses **multiple BOMs/platforms**, constraints interact rather than following “the BOM declared last always wins”. Always verify selected versions with `dependencyInsight`.

## 6. Strategy for Multi-Module Systems: Defining Responsibility Boundaries

A common architecture:

```text
Root Gradle build
├── settings.gradle                # include modules, repos/policy
├── gradle/libs.versions.toml      # library / plugin aliases
├── versions-platform/             # dependency version policy
│   └── build.gradle
├── lib/                           # Java library with API
│   ├── build.gradle
│   └── src/main/java/...
├── app/                           # Java application using lib
│   ├── build.gradle
│   └── src/main/java/...
└── build-logic/                   # optional: custom convention plugins
```

We keep **three distinct sources** separate without mixing them:

- **Settings:** module list, repository policy, plugin lookup rules.
- **Catalog:** directory of names/coordinates and requested versions.
- **Platform:** constraint policy that actually participates in version selection.

Modules `lib` and `app` declare only **what they genuinely need**; no duplicate version copies sit in individual module scripts.

This structure scales from 2–3 modules to dozens of modules. For a few modules with very simple dependencies, you can start with a catalog alone before adding a separate platform; introduce the policy layer once graph management/alignment is actually needed.

## 7. Runnable Lab: Gradle Wrapper + Java 17 + Catalog + Platform

This is a **complete project**, unlike the earlier illustrative snippets. It shows the catalog defining Guava and Commons Lang, the platform turning them into constraints, `:lib` using Commons Lang, and `:app` using Guava and calling `:lib`.

Requirements:

- JDK 17 or Java 17 toolchain available to Gradle.
- Gradle Wrapper 8.10.2 (or compatible 8.x/9.x).
- Network access to fetch libraries from Maven Central on the first run, or a cache already containing those artifacts.
- No external plugins required: `java-library`, `application`, and `java-platform` are **core Gradle plugins**.

### 7.1. Creating the Directory Tree

```text
version-strategy-lab/
├── settings.gradle
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── versions-platform/
│   └── build.gradle
├── lib/
│   ├── build.gradle
│   └── src/main/java/example/lib/Text.java
└── app/
    ├── build.gradle
    └── src/main/java/example/app/Main.java
```

Wrapper files are real artifacts generated by Gradle; do not create an empty `gradle-wrapper.jar` manually. If a compatible Gradle is already installed locally, run in root:

```bash
gradle wrapper --gradle-version 8.10.2
```

Then use `./gradlew` (Linux/macOS) or `gradlew.bat` (Windows). On a team project that already has a Wrapper, do not change its version arbitrarily without running compatibility tests.

### 7.2. `settings.gradle`: Centralizing Modules and Repositories

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'version-strategy-lab'
include 'versions-platform', 'lib', 'app'
```

We choose `FAIL_ON_PROJECT_REPOS` because **every project shares Maven Central** here. Therefore **do not place `repositories { mavenCentral() }` blocks inside subproject `build.gradle` files**; doing so violates the policy, even when the URL matches.

`pluginManagement.repositories` governs only where Gradle looks for **plugins via `plugins {}`**. Core plugins in this lab ship with the Gradle distribution and need no Plugin Portal download. `dependencyResolutionManagement.repositories` is the repository for **application/library dependencies**.

### 7.3. `gradle/libs.versions.toml`: Single Source of Versions

```toml
[versions]
commonsLang = "3.14.0"
guava = "33.2.1-jre"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang" }
guava = { module = "com.google.guava:guava", version.ref = "guava" }
```

Gradle automatically generates `libs.commons.lang3` and `libs.guava`. No manual catalog declaration is needed in settings.

### 7.4. `versions-platform/build.gradle`: Constraint Set

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        // Both constraints pull versions from the catalog.
        api(libs.commons.lang3)
        api(libs.guava)
    }
}
```

`java-platform` publishes only **constraints**; it creates no Java classes and does not auto-add Commons or Guava to runtime when a consumer does not need them. `api` inside the platform exports constraints to consumers.

**Why not repeat fixed version strings here?** Because the aliases already carry versions. Upgrading Guava in TOML updates the platform's constraint automatically, avoiding two places to edit.

### 7.5. `lib/build.gradle`: Library Using Aligned Versions

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    // api so consumers of lib also receive platform constraints.
    api platform(project(':versions-platform'))

    // implementation since Commons Lang is used only internally.
    implementation libs.commons.lang3
}
```

`java-library` provides `api` and `implementation` configurations. `api platform(...)` makes the platform part of the dependency policy `:lib` exposes to its consumers; if the platform were purely internal, consider `implementation platform(...)` instead of `api`.

`implementation libs.commons.lang3` places Commons Lang on `:lib`'s compile/runtime classpaths without exposing Commons classes in `:lib`'s public API. Here, the public method only returns `String`, so `implementation` is appropriate.

### 7.6. `lib/src/main/java/example/lib/Text.java`

```java
package example.lib;

import org.apache.commons.lang3.StringUtils;

public final class Text {
    private Text() {
    }

    public static String greeting(String name) {
        return "Hello, " + StringUtils.capitalize(name) + "!";
    }
}
```

`Text.greeting("gradle")` returns `"Hello, Gradle!"`. The class compiles under Java 17 and invokes `StringUtils` from Commons Lang resolved through `:lib`'s dependency.

### 7.7. `app/build.gradle`: Application Depending on Library and Platform

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    // Explicit version policy on app's classpath.
    implementation platform(project(':versions-platform'))

    // Source dependency is a project in the same build.
    implementation project(':lib')

    // Requested version comes from catalog; platform supplies the constraint.
    implementation libs.guava
}

application {
    mainClass = 'example.app.Main'
}

// Used solely for the manual javac/java walkthrough in section 7.10.
tasks.register('exportRuntimeLibraries', Copy) {
    from(configurations.runtimeClasspath)
    into(layout.buildDirectory.dir('runtime-libraries'))
}
```

Why does `:app` also import the platform even though `:lib` already used `api platform`? Because having each consumer declare policy explicitly keeps intent clear and avoids hidden reliance on an intermediate project exporting constraints. Many systems use a convention plugin to add the platform across Java projects to avoid repetition; in this lab it is written explicitly for clarity.

### 7.8. `app/src/main/java/example/app/Main.java`

```java
package example.app;

import com.google.common.base.Joiner;
import example.lib.Text;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Text.greeting("gradle"));
        System.out.println(
            Joiner.on(" | ").join("catalog", "platform", "java17")
        );
    }
}
```

Here:

- `example.lib.Text` comes from project dependency `:lib`.
- `org.apache.commons.lang3.StringUtils` is used internally by `:lib`.
- `com.google.common.base.Joiner` comes from Guava declared by `:app`.
- Both library versions originate from the catalog and are modeled as platform constraints.

### 7.9. Running With Gradle

From the project root:

```bash
./gradlew -q :app:run
```

When environment/Gradle/JDK/repositories are satisfied, stdout **printed by the Java program** is:

```text
Hello, Gradle!
catalog | platform | java17
```

This is `Main.main`'s output, not full Gradle logs. `-q` reduces logging while still displaying errors if dependencies fail to resolve or the Java toolchain is missing.

Run graph checks:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency guava \
  --configuration runtimeClasspath
./gradlew :lib:dependencyInsight --dependency commons-lang3 \
  --configuration compileClasspath
```

With no unexpected conflicting requests in the lab graph, you expect Guava `33.2.1-jre` and Commons Lang `3.14.0`. Yet **never substitute expectation for inspection**: regular platform constraints still participate in conflict resolution, and transitive dependencies can alter outcomes.

### 7.10. Manually Compiling and Running Java 17 With `javac` and `java`

If you want to verify the Java code independently of the `run` task, first ask Gradle to resolve dependencies and copy runtime JARs:

```bash
./gradlew :app:exportRuntimeLibraries
```

The Copy task consumes `runtimeClasspath`, which includes `:lib`'s JAR, Guava, Commons Lang, and any other required runtime dependencies. It copies no Java sources and saves you from digging through Gradle's cache directories manually.

From root on Linux/macOS:

```bash
mkdir -p manual-classes
javac -cp "app/build/runtime-libraries/*" \
  -d manual-classes \
  lib/src/main/java/example/lib/Text.java \
  app/src/main/java/example/app/Main.java
java -cp "manual-classes:app/build/runtime-libraries/*" example.app.Main
```

Exact output:

```text
Hello, Gradle!
catalog | platform | java17
```

On Windows, use `gradlew.bat` and **`;`** between classpath entries:

```powershell
.\gradlew.bat :app:exportRuntimeLibraries
mkdir manual-classes
javac -cp "app/build/runtime-libraries/*" -d manual-classes lib/src/main/java/example/lib/Text.java app/src/main/java/example/app/Main.java
java -cp "manual-classes;app/build/runtime-libraries/*" example.app.Main
```

If `manual-classes` already exists, you do not need to recreate it; line-continuation syntax differs on other shells. **Never run `javac Main.java` without a classpath**, since `Main` requires both `Text` and `Joiner`.

## 8. Same Principles in Kotlin DSL

You can replace the Groovy scripts with equivalent `.kts` files. Java sources and TOML stay unchanged, though you must never place both `settings.gradle` and `settings.gradle.kts` in the same lab expecting both to run.

**`settings.gradle.kts`:**

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "version-strategy-lab"
include("versions-platform", "lib", "app")
```

**`versions-platform/build.gradle.kts`:**

```kotlin
plugins {
    `java-platform`
}

dependencies {
    constraints {
        api(libs.commons.lang3)
        api(libs.guava)
    }
}
```

**`lib/build.gradle.kts`:**

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    api(platform(project(":versions-platform")))
    implementation(libs.commons.lang3)
}
```

**`app/build.gradle.kts`:**

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(platform(project(":versions-platform")))
    implementation(project(":lib"))
    implementation(libs.guava)
}

application {
    mainClass.set("example.app.Main")
}
```

In the Kotlin version, you can add `tasks.register<Copy>("exportRuntimeLibraries") { from(configurations.runtimeClasspath); into(layout.buildDirectory.dir("runtime-libraries")) }` if you want to run the manual `javac` steps. Without that block, the `:app:exportRuntimeLibraries` task from the Groovy version **does not exist**.

The main differences are DSL syntax: `api(platform(...))`, `languageVersion.set(...)`, backticked plugin accessor `` `java-library` ``, and generic typed tasks. The model — **catalog supplies requests, platform supplies constraints, Gradle resolves the graph** — remains identical.

## 9. Distinguishing Library Versions, Plugin Versions, and Gradle Versions

A multi-module system has **at least three kinds of versions** that should never be conflated:

| Version | Example | Where Placed? | Impact |
| --- | --- | --- | --- |
| **Library dependency version** | `guava 33.2.1-jre` | `libs.versions.toml`, platform/BOM, constraints | Compile/runtime/test graph. |
| **Build plugin version** | Style checker, Kotlin/Android plugin | Catalog `[plugins]`, `pluginManagement.plugins`, plugin request | Project build logic. |
| **Gradle distribution version** | `8.10.2` in Wrapper | `gradle/wrapper/gradle-wrapper.properties` | Behavior/API of Gradle executing the build. |

Adding `gradle = "8.10.2"` to the catalog will never upgrade the Wrapper automatically. Update the Wrapper explicitly via official tooling, verify plugin compatibility, and commit Wrapper files.

### 9.1. Plugin Versions in the Catalog

An illustrative example **outside the lab**:

```toml
[versions]
spotless = "6.25.0"

[plugins]
spotless = { id = "com.diffplug.spotless", version.ref = "spotless" }
```

In a real module's `build.gradle`:

```groovy
plugins {
    alias(libs.plugins.spotless)
}
```

In Kotlin DSL:

```kotlin
plugins {
    alias(libs.plugins.spotless)
}
```

This example only shows syntax; it does not require adding Spotless to the lab or imply every plugin version works with every Gradle version. Declaring a plugin alias in the catalog **does not automatically apply the plugin**. A module needing the plugin must declare it in `plugins {}` or receive it from a convention plugin.

### 9.2. `pluginManagement` and Catalogs Coexist With Different Roles

`pluginManagement.repositories` in settings decides **where plugins are found**, whereas `[plugins]` in the catalog expresses **plugin request IDs/versions** for build scripts. Do not treat `dependencyResolutionManagement.repositories` as the place to resolve external plugins. Do not treat a plugin alias in TOML as equivalent to a repository.

A plugin may be requested by a convention plugin or internal plugin in an included build, in which case you must understand that build's own **plugin resolution scope**. Certain settings scripts execute before catalog accessors are available; therefore never assume `libs.plugins` works directly inside all settings/`pluginManagement` blocks.

## 10. `api`, `implementation`, `runtimeOnly`, and `testImplementation`: Shared Versions Do Not Mean Every Module Has the Same Dependencies

Across multiple Java modules, **declare dependencies only in modules that actually use them**. Version alignment means “if a library is requested in the graph, it follows the version policy”, not “every module must download that JAR”.

For example:

- `:lib` uses Commons Lang for string processing, yet its public API only returns `String`: use `implementation(libs.commons.lang3)`.
- `:app` directly uses Guava: use `implementation(libs.guava)`.
- A library exposing Guava types in its public API: may need `api(libs.guava)` if applying `java-library`, so consumers can compile method signatures.
- Libraries needed only at execution time: use `runtimeOnly`.
- Test libraries: use `testImplementation` or `testRuntimeOnly` as needed.

Do not try to save lines by putting dependencies in root:

```groovy
// Anti-pattern — never force a dependency onto every module.
subprojects {
    dependencies {
        implementation 'com.google.guava:guava:33.2.1-jre'
    }
}
```

Not every subproject even has an `implementation` configuration; platform modules differ from Java modules. Injecting dependencies wholesale from root forces unused dependencies onto modules, slows down builds, and bloats graphs.

**Distinguish “standardizing policy” from “standardizing usage”.** A convention plugin can ensure every Java project imports the platform; the dependency itself should still be added only where the module genuinely needs it.

## 11. Rich Version Constraints: When to Use `prefer`, `require`, `strictly`?

A standard platform contains constraints like `api 'module:1.2.3'`. Gradle also supports **rich versions** to express requirements more precisely.

Example **snippet** inside a `java-platform` project:

```groovy
dependencies {
    constraints {
        api('org.apache.commons:commons-lang3') {
            version {
                strictly '3.14.0'
            }
            because 'This version passed system API/ABI verification'
        }
    }
}
```

Replace the corresponding constraint in the platform; **do not add two conflicting constraints for the same module just to experiment** without understanding how they interact. `strictly` narrows version choices much more tightly, and if the graph requests an incompatible version the build will **fail** — which is often the intended behavior when a policy must not be violated.

General semantics:

| Mechanism | Usage Mindset |
| --- | --- |
| `prefer('1.2.3')` | Prefers this version when choices exist and no stronger requirement overrides it. |
| `require('1.2.3')` | Sets a version requirement stronger than `prefer`, though not an exact pin blocking all upgrades. |
| `strictly('1.2.3')` | Accepts only versions satisfying the strict constraint; can fail on irreconcilable conflicts. |
| `reject('1.2.4')` | Disallows a specific version per rich constraint rules. |

**Do not use `strictly` just to silence version conflict warnings.** Investigate why a transitive dependency requests another version; forcing an older version can cause `NoSuchMethodError`, while forcing a newer one can break compatibility.

### `enforcedPlatform` and `strictly` Are Not the Same Tool

- `strictly` expresses a constraint for one or more modules and can trigger conflict failures.
- `enforcedPlatform` coerces all versions provided by the platform across the graph with stronger transitive impact.
- Regular `platform` allows resolution to reconcile constraints per rules.

Prefer **evidence-based conflict resolution**: review APIs, changelogs, and integration tests. Never introduce a global `force` rule just to make a dependency graph look tidy.

## 12. Dependency Locking for Releases: Freezing Resolved Versions per Configuration

A catalog may declare `guava 33.2.1-jre` and a platform may constrain it, yet **the graph also contains transitive dependencies**. Locking records resolution outcomes so future builds do not silently pick different versions.

Example **snippet** added to a Java module to lock:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Kotlin DSL equivalent:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

`lockAllConfigurations()` activates locking for resolvable configurations of **the project applying that block**. Adding it to `:app` does not lock other projects automatically.

In multi-project builds, you can apply a similar block via a convention plugin to modules requiring locks, or add it explicitly per project. You do not need to lock `java-platform` like a Java runtime task if it lacks corresponding resolvable configurations.

### 12.1. Generating the Lockfile in the Right Place

With `:app` locking enabled, run:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath --write-locks
```

Gradle creates/updates lock state for **configurations actually resolved** during that invocation, typically at `app/gradle.lockfile`. Inspect the generated file and commit it to version control.

Running `./gradlew dependencies --write-locks` only on root does not guarantee lock states were written for every module: the `dependencies` task is project-scoped. To lock both `:lib` and `:app`, enable locking and resolve relevant configurations in each project.

### 12.2. Controlled Dependency Upgrades

When you need to update libraries:

1. Update the version in the catalog or the corresponding BOM/platform.
2. Run resolution and inspect selected versions.
3. With locking, update state via `--write-locks` or `--update-locks group:name` per team workflow.
4. Review the lockfile diff: both direct and transitive dependencies may change.
5. Run unit tests, integration tests, static analysis, and Java compatibility checks.
6. Merge only once the new graph is approved.

Example selective update in `:app`:

```bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --update-locks com.google.guava:guava
```

This is a controlled version bump; editing the catalog does not update every lockfile automatically. When Gradle reports a mismatch against old lock state, follow the formal update procedure rather than deleting lockfiles en masse as a reflex.

### 12.3. Do Not Use Locking to “Freeze” SNAPSHOTs

A module like `com.example:client:1.0-SNAPSHOT` can change its artifact while keeping the same logical version. A lockfile pins coordinates/versions yet **does not guarantee immutable artifact bytes**. Gradle warns about changing dependencies in lock state. For releases, prefer immutable artifacts; use dependency verification to add checksum/signature protection.

## 13. Dependency Verification Adds Trust, Not Version Selection

**Dependency verification** validates checksums or signatures of resolved artifacts against trusted metadata. When multiple modules fetch many transitive libraries, this detects unexpectedly altered artifacts or unreviewed changes.

Do not confuse them:

- **Catalog:** which version do we want to request?
- **Platform/constraints:** which versions are allowed/preferred in the graph?
- **Lockfile:** which modules/versions did the release build select?
- **Verification:** do the received artifacts match approved checksums/signatures?

A project can use all of them because they solve different problems. Verification metadata must be generated and reviewed from trusted sources; **never blindly approve a new checksum just because a build failed**. When updating a dependency, review both the version bump and verification metadata diff.

Also recognize scope: Gradle's verification checks do not replace verifying the Gradle Wrapper itself, repository credentials, or source code.

## 14. Version Catalogs and Platforms in Multi-Team Systems

A large system may divide responsibilities like:

```text
platform-team:
    manages catalog, dependency policy, Gradle Wrapper

feature-teams:
    declare dependencies for their own modules

security-team:
    tracks CVEs, validates upgrades, maintains policies

CI/release:
    verifies resolved graph, lock state, builds/tests, and artifacts
```

Each role does not have to be a separate person or team. The point is **clear ownership**:

- Who is authorized to bump Maven/JUnit/Spring/Android plugin versions?
- When transitive dependencies change, who reviews them?
- When two modules request conflicting versions, who owns updating the platform?
- Which repository hosts release artifacts, and are versions immutable?
- Which CI checks verify Java toolchains, compilation, and integration tests before merge?

Use dedicated PRs for dependency updates with clean diffs, changelogs, test reports, and rollback plans. Updating 30 unrelated libraries in a single PR makes root-causing regressions very difficult.

### 14.1. Group Versions by Upgrade Cadence, Not Just Language

Avoid declaring a single `javaLibsVersion` variable for Guava, Commons Lang, and JUnit merely because all three are Java libraries. They have independent lifecycles.

Group intentionally:

- Modules belonging to a platform/BOM with a unified upgrade policy.
- A plugin suite tightly coupled to the Gradle Wrapper.
- Internal artifacts released on the same release train.
- Unrelated libraries keep separate versions even if they sit together in `:app`.

The goal **is not to minimize the number of version keys at all costs**; the goal is for each key to represent a coherent upgrade decision.

### 14.2. Semantic Versioning Is a Signal, Not a Guarantee

If a dependency moves from `1.4.0` to `1.5.0`, SemVer calls that a minor bump. Yet a publisher might not adhere strictly to SemVer, might alter binary compatibility, or might raise the required JDK. Never auto-merge solely based on three digits.

A practical verification checklist covers Java toolchain, binary/API compatibility, transitive dependencies, annotation processor changes, security issues, and backward compatibility of data formats.

## 15. Managing Internal Modules: Project Dependencies Are Not Published GAVs

In the lab:

```groovy
dependencies {
    implementation project(':lib')
}
```

This is a **project dependency** within the same build. Gradle consumes `:lib`'s outgoing variants rather than downloading `demo:lib:1.0.0` from Maven Central. Even if `:lib` has `version='1.0.0'`, the project version does not trigger a remote repository download.

When publishing `:lib` under a GAV:

```text
com.example.platform:shared-lib:1.0.0
```

external consumers need a repository and a version selector or appropriate platform/BOM. This creates **two distinct contexts**:

1. **Monorepo/multi-project:** modules consume one another via `project(':name')`, where Gradle tracks source/build output relationships.
2. **Multi-repository/independent deployment:** services/libraries are published, and consumers declare external GAVs requiring clear version policies, metadata, and compatibility contracts.

Do not convert all project dependencies into GAV strings just to “standardize versions” when the team wants modules built together from source. Conversely, when many products consume published libraries, **publish a reusable platform/BOM or version policy** rather than relying only on a local TOML.

### 15.1. Aligning Versions of Modules Released on the Same Release Train

Suppose `core`, `api`, and `client` are three artifacts released together as `2.4.0`. You can:

- Set the version of **producer projects** from a single agreed release property.
- Publish an **internal platform/BOM** describing the aligned versions for external consumers.
- Set up CI to verify publishing the exact version, metadata, and integration tests.
- When supporting multiple major lines, maintain separate platforms/BOMs or documented compatibility policies.

Do not treat a root `allprojects { version = ... }` as an entire strategy. It helps assign a shared publication version, yet **does not align third-party transitive dependencies**.

## 16. Publishing a Platform to a Maven Repository

If an organization wants external builds to import the same version policy, it can publish the `java-platform` project as a Maven BOM.

**Additional configuration snippet** for the platform project (not a standalone `build.gradle` without constraints):

```groovy
plugins {
    id 'java-platform'
    id 'maven-publish'
}

group = 'com.example.build'
version = '1.0.0'

dependencies {
    constraints {
        api 'org.apache.commons:commons-lang3:3.14.0'
        api 'com.google.guava:guava:33.2.1-jre'
    }
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.javaPlatform
        }
    }
}
```

This is an **illustrative publishing example**. It omits repository endpoints, credentials, and real publish execution; configure `publishing.repositories` per policy with proper release permissions. `components.javaPlatform` tells Gradle to create the publication from the Java platform model.

External consumers can use:

```groovy
dependencies {
    implementation platform('com.example.build:versions-platform:1.0.0')
    implementation 'com.google.guava:guava'
}
```

This resolves only when the BOM/platform has actually been published under matching GAV coordinates and the consumer's repository hosts it. Distinguish **`publishing.repositories`** (upload destination) from **`dependencyResolutionManagement.repositories`** (download source).

### 16.1. When Is `javaPlatform { allowDependencies() }` Needed?

A Java platform normally declares **constraints** without depending on another platform. When an internal platform needs to **import/compose** another platform/BOM as a dependency, Gradle requires enabling dependency support on the platform:

```groovy
javaPlatform {
    allowDependencies()
}
```

You can then declare `api platform('org.junit:junit-bom:5.10.2')` inside the platform project using the proper API. **You do not need `allowDependencies()` simply to write `constraints { api(...) }`** as in the lab in section 7.

## 17. Multi-Project and Composite Builds: Catalogs Do Not Flow Across Build Boundaries

Inside a **multi-project build** sharing one `settings.gradle`, the default `libs` catalog is shared across subprojects.

However, **included builds** via `includeBuild('build-logic')`, `buildSrc`, and separate builds have **independent settings and catalog lifecycles**. Do not assume root's `gradle/libs.versions.toml` is auto-imported across those boundaries.

For example, if `build-logic` is a separate included build and you want to share the same TOML, in **`build-logic/settings.gradle`** you can declare:

```groovy
dependencyResolutionManagement {
    versionCatalogs {
        create('libs') {
            from(files('../gradle/libs.versions.toml'))
        }
    }
}
```

This **snippet** only makes sense when `../gradle/libs.versions.toml` exists in your directory layout. An included build is a separate build, not a regular subproject included via `include 'build-logic'`.

**Consideration:** not every application runtime version belongs in build logic. Build logic has its own toolchain/plugin dependencies and must match the Gradle/Java runtime executing the build. Sharing a catalog reduces duplication yet can accidentally couple unrelated dependency lifecycles.

### Convention Plugins Prevent Copying Policy Into Every Module

A convention plugin can:

- Apply `java-library` or `application` to matching modules.
- Configure Java toolchains, compiler flags, and test conventions.
- Automatically add a dependency on the shared version platform for Java projects.
- Configure dependency locking or verification workflows per organizational standards.

Each module then mainly declares **dependencies it actually uses**, instead of copying 20 lines of boilerplate. Keep convention plugins tested and avoid eager configuration lookups that slow down builds. You do not need a complex convention plugin for a three-module lab just to prove the principle.

## 18. Categorizing Updates: Which Versions Move at What Cadence?

A sustainable workflow groups dependency upgrades by risk:

| Change Type | Example | Typical Risk | Priority Verification |
| --- | --- | --- | --- |
| Security fix | Library has a confirmed vulnerability | High if delayed; upgrades can still introduce breaking changes | SCA/CVE review, integration/regression, runtime. |
| Patch release | `1.4.2` → `1.4.3` | Generally lower than major, never zero | Unit/integration, API/ABI smoke tests. |
| Minor release | `1.4` → `1.5` | Depends on publisher and SemVer discipline | Contract/integration tests, Java target. |
| Major release | `1.x` → `2.x` | Usually requires migration | Migration guide, compile/API, data formats, E2E. |
| Plugin/Gradle Wrapper | Newer Gradle/plugin release | Can affect the entire build | Configuration cache, task graph, CI build, Android/Kotlin compatibility. |
| Release train/BOM | Multiple modules from one ecosystem | Can impact many transitive dependencies | Graph diff, smoke/integration, variant matching. |

Never schedule a cron job that upgrades all major versions and auto-merges. Automation helps when opening PRs containing version diffs, changelogs, security context, and test results; merge decisions must reflect rollback readiness.

### 18.1. A Concrete “Version-Change Workflow”

Suppose you want to upgrade Guava in the lab from `33.2.1-jre` to a verified release:

1. Edit **one** `guava` value in `[versions]` in TOML.
2. `:versions-platform` picks up the new constraint via `api(libs.guava)`.
3. `:app` still uses `implementation(libs.guava)` with no coordinate edits.
4. Run `./gradlew :app:dependencyInsight --dependency guava --configuration runtimeClasspath`.
5. Compare transitive dependencies before and after; Guava may bump modules like `failureaccess`, annotations, etc.
6. Run `./gradlew :lib:build :app:build :app:run` and integration checks.
7. If dependencies are locked, update and review the lockfile for relevant configurations.
8. Commit TOML, lock state, verification metadata if used, and test evidence in the same PR.

This is a **controlled, reviewable change**, with no need to search/replace Guava versions across fifteen build files.

### 18.2. Avoiding Both Extremes

- **Floating everything with `+` or `latest.release`:** builds can resolve different versions when caches expire or CI sees newer repo metadata, hurting reproducibility.
- **Never upgrading any library for years:** accumulates security exposure and painful migration debt.

The healthy strategy is **intentional pinning, regular updates, and pre-merge testing**. Dedicated compatibility-monitoring pipelines may use dynamic selectors separately, yet should never replace approved release graphs.

## 19. Diagnosing Version Drift Across Modules With Gradle Tools

When `:app` runs cleanly while `:service` fails, first identify the **exact configuration involved**.

```bash
# Resolved graph of app runtime.
./gradlew :app:dependencies --configuration runtimeClasspath

# Inspect a specific library and selection rationale.
./gradlew :app:dependencyInsight \
  --dependency guava \
  --configuration runtimeClasspath

# Inspect compile graph of library.
./gradlew :lib:dependencies --configuration compileClasspath

# Check active Gradle configuration/version.
./gradlew --version
```

Read results layer by layer:

- `requested`: version from catalog/declaration/transitive dependency.
- `selected`: final version picked by Gradle in that configuration.
- `constraint`: influencing platform/BOM/rich constraint.
- `selection reason`: conflict resolution, constraint, forced version, lock state, or rule.
- `artifact`: actual resolved file; do not assume immutable bytes from version string alone.

Lines with `->` in reports show a requested version replaced by a selected version. Never look solely at the version catalog and claim a module runs the number written in TOML.

### 19.1. `No matching variant` Is Not Necessarily a Version Error

If a library targets Java 21 while the consumer requires Java 17, Gradle can fail with **no matching variant** due to `org.gradle.jvm.version` or other attributes, even when the platform requests the exact GAV.

Do not attempt to fix it by forcing a version while ignoring Java compatibility. Inspect actual JVM targets, producer metadata, and consumer-requested attributes. Version policy must go hand in hand with **compatibility policy**.

### 19.2. Missing Version Error for a Dependency

Example:

```text
Could not find org.apache.commons:commons-lang3:.
```

If a consumer writes `implementation 'org.apache.commons:commons-lang3'` yet **forgets to import the platform** or has no matching constraint in the graph, Gradle cannot determine which version to fetch. Add the platform to the relevant configuration or supply the version via a catalog alias; do not try to patch it with `mavenLocal()` or clearing caches.

### 19.3. Platform Has a Constraint Yet It Is Missing in App

Check:

1. Does the platform project apply `java-platform`?
2. Does `constraints { api(...) }` specify the exact `group:name`?
3. Does the consumer declare `implementation platform(project(':versions-platform'))` in the proper configuration?
4. Are you inspecting `testRuntimeClasspath` instead of `runtimeClasspath`, or vice versa?
5. Was the alias version actually updated in TOML?
6. Is another BOM/enforced platform interfering?
7. Is a stale lockfile active for the inspected configuration?
8. Did Gradle Module Metadata/variants change when the module was published?

Never see “the text in the platform file looks right” and assume the constraint entered the graph. The dependency **must actually be consumed**.

## 20. Common Mistakes in Multi-Module Version Strategies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing versions separately in each `build.gradle` | Drift when one module is missed during bumps. | Centralize coordinates/versions in a catalog. |
| Thinking a catalog “enforces” selected versions | Transitive conflicts can pick another version. | Use platforms/constraints and inspect graphs. |
| Thinking bundles act like BOMs | Bundles are just lists of added dependencies. | Use `platform(...)` to publish version constraints. |
| Creating a platform without importing it | Constraints never enter resolution. | Add `platform(project(...))` to proper modules/configurations. |
| Maintaining independent versions in both catalog and platform | Two sources of truth; bumps fall out of sync. | Reference catalog aliases in platform constraints or establish one policy source. |
| Using `enforcedPlatform` across every build | Can force versions against downstream needs, causing incompatibility. | Prefer `platform` unless verified coercion is required. |
| Putting all dependencies in root `subprojects` | Modules carry unused libs; configurations may not exist. | Let modules declare their own needs; share policy via convention plugins. |
| Failing to distinguish `api` and `implementation` | Leaks internal dependencies or misses types on consumer compile. | Choose configurations per API contract. |
| Using `latest.release` in release CI | Graph shifts with repo metadata/TTL. | Pin, lock, and review upgrades. |
| Mistaking version catalogs for lockfiles | Does not lock transitive dependencies. | Use dependency locking. |
| Thinking lockfiles lock SNAPSHOT bytes | Artifact can be republished under the same version. | Use immutable releases and verification. |
| Enabling locking only in root, expecting all subprojects locked | Subprojects still resolve unlocked. | Enable and resolve per project/configuration needing locks. |
| Adding `repositories` in modules when settings sets `FAIL_ON_PROJECT_REPOS` | Build fails even when repo URLs match. | Declare repositories in settings. |
| Merging plugin and library versions into one force rule | Different classpaths and lifecycles, hard to debug. | Manage plugin aliases, dependency policies, and Wrapper separately. |
| Expecting `buildSrc`/included builds to inherit root catalog | Separate build scopes. | Intentionally import/share the catalog. |
| One PR bumping dozens of unrelated libraries | Hard to isolate regressions/rollbacks. | Split updates by ecosystem and risk level. |

## 21. Self-Check Exercises With Answers

**Question 1.** `libs.versions.toml` specifies `guava=33.2.1-jre`. Does every module in the build automatically receive Guava as a dependency?

**Answer:** No. A catalog only declares aliases/versions; a module must declare the dependency in an appropriate configuration or pull it transitively.

**Question 2.** Alias `guava` requests `33.2.1-jre`, while a transitive dependency requests a newer release. Is Gradle guaranteed to always use the version in the catalog?

**Answer:** No. Catalogs do not override conflict resolution. Check `dependencyInsight` and platform/constraint policies.

**Question 3.** Does `constraints { api 'com.google.guava:guava:33.2.1-jre' }` inside a platform automatically add Guava to every consumer?

**Answer:** No. Constraints supply version policies when the module is requested; they do not add modules on their own.

**Question 4.** Why write `api(libs.guava)` in the platform instead of repeating manual versions?

**Answer:** To keep a single version source in the catalog and prevent drift between TOML and platform constraints.

**Question 5.** How does `implementation platform(project(':versions-platform'))` differ from `implementation project(':versions-platform')`?

**Answer:** `platform(...)` requests consuming the platform variant and applying constraints; an ordinary project dependency does not express that intent properly.

**Question 6.** When a consumer uses JUnit 5, can it import `platform('org.junit:junit-bom:5.10.2')` and omit the version on `junit-jupiter`?

**Answer:** Yes, provided a valid BOM supplies the matching constraint, repositories are reachable, and the consumer declares the JUnit dependency.

**Question 7.** Is `enforcedPlatform` the best default because it “forces matching versions”?

**Answer:** No. It carries strong coercive behavior that can affect downstream consumers; require a clear rationale and thorough testing.

**Question 8.** Does `dependencyLocking { lockAllConfigurations() }` inside `:app` automatically generate lockfiles for all modules?

**Answer:** No. Locking is scoped per project and resolved configurations; it must be enabled and resolved per module.

**Question 9.** Does a version catalog lock the entire dependency graph like a lockfile?

**Answer:** No. Catalogs hold requested coordinates/versions; lockfiles record selected versions of locked configurations/graphs.

**Question 10.** Why can you not reproduce exact bytes of a `1.0-SNAPSHOT` artifact using a lockfile alone?

**Answer:** Because different artifacts can be republished under the same logical version; use immutable releases and appropriate verification.

**Question 11.** When `:lib` returns `String` while using Commons Lang internally, should it use `api` or `implementation`?

**Answer:** `implementation`, because the library does not appear in public API types and is needed only internally at compile/run time.

**Question 12.** If a module's public API returns a type from Guava, is `implementation` always sufficient?

**Answer:** No. With `java-library`, `api(libs.guava)` may be required so consumers can compile against the public method signature.

**Question 13.** The root build has a catalog; will an included build `build-logic` automatically see `libs`?

**Answer:** No. Included builds have their own settings/catalogs; explicit import/sharing configuration is needed.

**Question 14.** Does `plugins { alias(libs.plugins.spotless) }` automatically upgrade the Gradle Wrapper?

**Answer:** No. Plugin aliases/versions and Gradle distribution versions are separate concerns.

**Question 15.** Some dependencies changed after bumping a BOM. Which commands should you run to inspect?

**Answer:** `dependencies` to view the graph and `dependencyInsight --dependency ... --configuration ...` to see requested/selected versions and reasons.

**Question 16.** Should Guava, JUnit, and Commons Lang share a single version variable merely because all are Java libraries?

**Answer:** No. Only share version variables when artifacts genuinely belong to the same release train or compatibility policy.

**Question 17.** The consumer uses Java 17 while a library requires Java 21. Will changing the platform version necessarily fix `No matching variant`?

**Answer:** No. Check actual JVM/bytecode metadata, pick a compatible library version, or adjust the runtime target.

**Question 18.** In the lab, why does `:app` use `implementation platform(project(':versions-platform'))` even though `:lib` already used `api platform`?

**Answer:** To keep app's policy explicit in its runtime graph without relying on an intermediate library exporting the platform; many projects apply this consistently via convention plugins.

**Question 19.** After editing a version in TOML, why can CI still fail due to lock state?

**Answer:** The lockfile retains previously selected versions; lock states for affected configurations must be intentionally updated, reviewed, and committed.

**Question 20.** An external library does not exist in Maven Central, yet has an alias in the catalog. Can Gradle download it?

**Answer:** No. Aliases do not replace repositories. You need a source hosting the real artifact and a matching repository policy.

## 22. Official Gradle Documentation

- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): structure of `libs.versions.toml`, aliases, bundles, plugin aliases, and build scopes.
- [Gradle — Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html): differences between catalogs and platforms and how to combine them.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): `java-platform`, BOMs, dependency constraints, `platform`, and `enforcedPlatform`.
- [Gradle — Rich Version Constraints](https://docs.gradle.org/current/userguide/rich_versions.html): `prefer`, `require`, `strictly`, `reject`.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): creating/updating lockfiles, configuration scopes, limitations with changing dependencies.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying checksums and signatures.
- [Gradle — Aligning Dependency Versions](https://docs.gradle.org/current/userguide/how_to_align_dependency_versions.html): alignment via published/virtual/custom platforms.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` and repository modes.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): distinguishing `api`/`implementation`, compile/runtime variants.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.

**Takeaway:** a **version catalog** helps modules **speak the same naming language and share a version declaration source**, a **platform/BOM** injects **constraints into the dependency graph** to govern selected versions, and **locking/verification/CI** help ship a verifiable set of dependencies. Organizing a solid version strategy means placing each responsibility in the right layer, avoiding version drift, and upgrading through tested workflows — not merely dumping version numbers into a single file.