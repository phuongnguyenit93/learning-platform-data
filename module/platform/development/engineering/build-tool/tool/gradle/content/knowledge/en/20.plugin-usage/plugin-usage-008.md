# Unified Plugin Management via Settings and Version Catalog in Gradle

## 1. The Problem: Why Do Multi-Module Builds Easily Drift on Plugin Versions?

A Gradle multi-project build typically has subprojects such as `:app`, `:lib`, and `:integration-test`. Each module may declare Kotlin, Java, Android, formatter, code quality, publishing, or test tooling plugins. When every `build.gradle(.kts)` writes its own plugin IDs, versions, and repositories, the following problems easily emerge:

- `:app` uses a different version of plugin A than `:lib`; the build can fail with API or classloader errors when plugins of the same kind are loaded multiple times.
- A developer adds `mavenCentral()` to project repositories thinking it also helps Gradle find plugins in `plugins { }`.
- A plugin version is updated in one module, while other modules are not upgraded together, causing CI and local behavior to diverge.
- An internal plugin is only published to an enterprise Maven repository, yet `plugins { }` still looks in the Gradle Plugin Portal.
- A user calls `alias(libs.plugins.somePlugin)` in `settings.gradle.kts` and hits an error because version catalogs **cannot be used directly to declare settings plugins**.
- The root project declares a plugin with `apply false`, and someone assumes it has already been applied to all subprojects.
- The build uses both `pluginManagement.plugins` and a version catalog for the same plugin without a "single authoritative version source" policy.

Gradle has two complementary mechanisms:

1. **`pluginManagement { }` in `settings.gradle(.kts)`**: manages **where plugins are found**, **default versions when requests omit a version**, marker/implementation mapping rules, and plugin build logic.
2. **`gradle/libs.versions.toml`** (version catalog): manages **alias + plugin ID + version** reused inside `plugins { alias(libs.plugins...) }` of **project build scripts**.

This lesson builds a Gradle multi-project running on Java 17, applies the Spotless plugin uniformly across two projects through a single version catalog, and shows the alternative way using `pluginManagement.plugins`. You will learn to pick one consistent version source rather than duplicating configuration.

## 2. Overall Model and Responsibility Boundaries

```text
                   settings.gradle.kts
                          |
          +---------------+----------------+
          |                                |
 pluginManagement { }          dependencyResolutionManagement { }
          |                                |
 plugin repositories                    library repositories
 plugin default versions               version catalogs
 plugin resolution rules               repositoriesMode
          |                                |
          v                                v
       plugins { }                     dependencies { }
  in build.gradle.kts              in build.gradle.kts
          |                                |
          v                                v
   id(...) or alias(...)           implementation(libs.xxx)
          |                                |
          v                                v
  Gradle fetches and applies       Gradle resolves libraries
          plugin
```

**Three things never to confuse:**

| Component | Role | Examples | Does Not Handle |
| --- | --- | --- | --- |
| `pluginManagement.repositories` | Where Gradle looks for **plugin markers and implementations** for `plugins { }` | `gradlePluginPortal()`, internal Maven | Does not configure repositories for `implementation(...)` |
| `dependencyResolutionManagement.repositories` | Where Gradle looks for **project libraries/modules** | `mavenCentral()`, internal Maven | Does not replace plugin repositories |
| `gradle/libs.versions.toml`, `[plugins]` | Catalog of alias names → plugin ID/version | `spotless = { id = "...", version.ref = "spotless" }` | Does not download/apply plugins itself; does not enforce policy across modules alone |

Additionally, `buildscript.repositories` is for the **legacy buildscript classpath**. A build can have all three sets of repositories in different contexts; adding a dependency repository to settings does not mean the plugin portal is configured, and vice versa.

**Phase ordering:** Gradle processes settings earlier than project build scripts. `pluginManagement` must be the **first block** in `settings.gradle(.kts)`. This explains why it can govern plugin resolution for subprojects, while not being able to casually use accessors generated after settings/configuration proceeds.

## 3. Two Strategies for Unifying Plugin Versions

### Strategy A — Version Catalog as the Version Source for Project Plugins

In `gradle/libs.versions.toml`:

```toml
[versions]
spotless = "8.11.0"

[plugins]
spotless = { id = "com.diffplug.spotless", version.ref = "spotless" }
```

In each project's `build.gradle.kts`:

```kotlin
plugins {
    alias(libs.plugins.spotless)
}
```

Projects share the same accessors and requested version. `settings.gradle.kts` only needs to configure **plugin repositories**, without redeclaring the `spotless` version in `pluginManagement.plugins`.

Pros: clean TOML, easy to review version bumps, centralizes plugin and library lists, IDE supports type-safe accessors. Cons: aliases only work in **project build scripts** within the version catalog's scope, not directly in settings files or settings plugins. An included build or `buildSrc` is a separate build and needs its own catalog setup if reusing it.

### Strategy B — `pluginManagement.plugins` Supplies Default Versions

In `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
    plugins {
        id("com.diffplug.spotless") version "8.11.0"
    }
}
```

In each subproject's `build.gradle.kts`:

```kotlin
plugins {
    id("com.diffplug.spotless")
}
```

When a project requests a plugin ID **without specifying a version**, `pluginManagement.plugins` supplies the default version. Gradle does not apply the plugin to a project merely because you declared a default in settings; each project must still request/apply it.

Pros: configures versions early right in settings; can read versions from Gradle properties using settings mechanisms; needs no catalog plugin aliases. Cons: no type-safe catalog aliases, and developers can still declare explicit versions, creating multiple version sources to police.

**Do not mix both strategies for the same plugin without clear rules.** `alias(libs.plugins.spotless)` brings its version from TOML; defaults in `pluginManagement.plugins` apply to **unversioned requests**. They do not "two-way sync" automatically. Pick one clear version source per plugin category and review exceptions.

### 3.1. Choosing the Version from `gradle.properties`

A **standalone alternative** for Strategy B, when a team wants to vary a version via a Gradle property:

```properties
# gradle.properties at root:
spotlessPluginVersion=8.11.0
```

```kotlin
// settings.gradle.kts — complete pluginManagement block for option B.
pluginManagement {
    val spotlessVersion = providers.gradleProperty("spotlessPluginVersion").get()

    repositories {
        gradlePluginPortal()
    }
    plugins {
        id("com.diffplug.spotless") version spotlessVersion
    }
}
```

`pluginManagement.plugins` does not share the same syntax restrictions as `plugins { }` in projects. Thus settings can evaluate a version from a property and assign it as a plugin default. The value **must exist**; if `spotlessPluginVersion` is missing, `.get()` fails configuration early. This is an intentional choice, not an automatic way to pull `libs.versions.spotless` into settings.

## 4. Complete Demo: Multi-Project Java 17 and a Shared Plugin Catalog

We use **Spotless** ID `com.diffplug.spotless`, version `8.11.0` on the Gradle Plugin Portal, to illustrate a plugin **outside Gradle core**. The project has `:app` and `:lib`, each using the same `libs.plugins.spotless` alias. A small external Java library shows the catalog can manage dependencies as well.

**Requirements:**

- Gradle Wrapper recent enough for Spotless 8.x and compatible with the project's JDK; check Gradle/Spotless compatibility when creating real projects.
- JDK 17 available for Java toolchain 17; if missing, configure supported toolchain provisioning.
- Initial resolution requires access to the Gradle Plugin Portal and Maven Central or a mirror containing complete artifacts/metadata.

Use the Gradle Wrapper present in the repository, or temporarily install Gradle to run `gradle wrapper` once and commit all Wrapper files. Do not replace `./gradlew` with a global Gradle installation once a project pins the Wrapper.

### 4.1. Structure

```text
central-plugins-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── app/
│   ├── build.gradle.kts
│   └── src/main/java/example/app/Main.java
└── lib/
    ├── build.gradle.kts
    └── src/main/java/example/lib/Greeting.java
```

This is a **single Gradle multi-project build**. Do not create separate `settings.gradle.kts` files for `app` or `lib`. Root holds `gradle/libs.versions.toml`, which Gradle automatically imports as the `libs` catalog.

### 4.2. `settings.gradle.kts` — Two Separate Repository Domains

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

rootProject.name = "central-plugins-demo"
include(":app", ":lib")
```

**Explanation:**

- `pluginManagement` is the first block. `gradlePluginPortal()` serves Spotless **plugin ID → marker/implementation**.
- `dependencyResolutionManagement` serves application/library dependencies, not plugin markers.
- `RepositoriesMode.FAIL_ON_PROJECT_REPOS` causes Gradle to fail if build scripts/plugins try to declare unapproved project-level repositories. This **enforces** centralized repository policy; under the default `PREFER_PROJECT`, project repositories can take precedence.
- `include(":app", ":lib")` declares the two subprojects.
- The demo omits `pluginManagement.plugins` because the **plugin version comes from the catalog**; avoid duplicating `8.11.0`.

If an organization uses an internal mirror/plugin repository, `pluginManagement.repositories` can switch to approved URLs and credentials. **Only add a mirror if it actually stores plugin markers along with implementations/artifacts**; project `mavenCentral()` will not "rescue" failed plugin resolution.

### 4.3. `gradle/libs.versions.toml` — Source of Versions/Aliases

```toml
[versions]
spotless = "8.11.0"
commonsLang3 = "3.17.0"

[plugins]
spotless = { id = "com.diffplug.spotless", version.ref = "spotless" }

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang3" }
```

**Two different kinds of aliases:**

- `libs.plugins.spotless` is a **plugin alias**, used only in `plugins { alias(...) }` inside project build scripts. It carries the plugin ID and requested version `8.11.0`.
- `libs.commons.lang3` is a **library alias**, used in `dependencies { implementation(...) }`. Hyphens in alias `commons-lang3` generate a subgrouped accessor `commons.lang3`.

`libs.versions.toml` is automatically imported when placed at the exact path and filename inside root `gradle/`; **do not additionally declare** `versionCatalogs.create("libs").from(files("gradle/libs.versions.toml"))` for this default file. Only configure explicit imports if a catalog lives elsewhere or comes from a published artifact.

**Catalog versions are only requested versions.** They do not verify exact artifact bytes, automatically pin transitive dependencies, or mean dependency locking/verification is enabled.

### 4.4. Root `build.gradle.kts` — `apply false`

```kotlin
plugins {
    alias(libs.plugins.spotless) apply false
}
```

This line **registers/requests the plugin on the root plugin classpath without applying Spotless to the root project**. `apply false` is useful for multi-project builds sharing external plugins; root does not receive that plugin's tasks/model from an `apply false` request alone. Subprojects must still apply it themselves.

Importantly: root `apply false` is **optional** when subprojects already use the same catalog alias. It is not required for Gradle to read `libs.plugins.spotless` from `app` and `lib`. Avoid adding `apply false` to core plugins `java`/`application`, since core plugins are bundled and need no version pinning like external plugins.

### 4.5. `lib/build.gradle.kts`

```kotlin
plugins {
    `java-library`
    alias(libs.plugins.spotless)
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(libs.commons.lang3)
}

spotless {
    java {
        target("src/**/*.java")
        trimTrailingWhitespace()
        endWithNewline()
    }
}
```

`java-library` is a **Gradle core plugin**, so it needs no version catalog entry. `spotless` is an external plugin, **actually applied** in `:lib` via its alias.

`trimTrailingWhitespace()` and `endWithNewline()` are two illustrative formatting rules giving `spotlessCheck` something to verify; real projects can select a unified formatter tool per policy. `java.toolchain.languageVersion` selects Java 17 for compilation, without replacing the requirement that the JVM running Gradle be compatible with the Wrapper/Spotless.

### 4.6. `lib/src/main/java/example/lib/Greeting.java`

```java
package example.lib;

import org.apache.commons.lang3.StringUtils;

public final class Greeting {
    private Greeting() {}

    public static String message() {
        return StringUtils.capitalize("hello from centralized plugins");
    }
}
```

`Greeting` uses Commons Lang 3 declared via library alias `libs.commons.lang3`. The `capitalize` method capitalizes the first letter without depending on the shell's default locale in this example.

### 4.7. `app/build.gradle.kts`

```kotlin
plugins {
    application
    alias(libs.plugins.spotless)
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
    mainClass.set("example.app.Main")
}

spotless {
    java {
        target("src/**/*.java")
        trimTrailingWhitespace()
        endWithNewline()
    }
}
```

`:app` does not write Spotless's ID or version directly here. It receives the same plugin alias used in `:lib`. `application` is a Gradle core plugin creating the `run` task; `implementation(project(":lib"))` uses a project dependency, letting Gradle wire Java compilation and runtime classpaths via producer/consumer variants.

### 4.8. `app/src/main/java/example/app/Main.java`

```java
package example.app;

import example.lib.Greeting;

public final class Main {
    private Main() {}

    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
```

### 4.9. Running and Verifying

Linux/macOS:

```bash
./gradlew --version
./gradlew -q :app:run
./gradlew :app:spotlessCheck :lib:spotlessCheck
./gradlew :app:tasks --all
./gradlew :lib:tasks --all
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q :app:run
.\gradlew.bat :app:spotlessCheck :lib:spotlessCheck
.\gradlew.bat :app:tasks --all
.\gradlew.bat :lib:tasks --all
```

With exact source contents and resolved dependencies, the **Java program stdout** printed by `:app:run` is:

```text
Hello from centralized plugins
```

Gradle may print warnings or plugin/library download progress outside that line depending on console and environment. `spotlessCheck` in both projects checks the configured whitespace/newline rules. With the demo's Java files having valid trailing newlines, the tasks should succeed. If you intentionally add trailing spaces or remove a trailing newline, `spotlessCheck` will fail; run `./gradlew :app:spotlessApply :lib:spotlessApply` and re-check (on Windows, use the matching Wrapper script).

**How to confirm versions are centrally managed:** open only `gradle/libs.versions.toml` and see `spotless = "8.11.0"`. Subprojects contain no second version string. When updating per policy, change the catalog and run both Spotless tasks and Java build/test to catch incompatibilities.

**Runnability limits:** the demo requires Plugin Portal/Maven Central or an approved mirror, a compatible Gradle Wrapper/JDK, and the exact files listed. It is not a fully offline example before artifacts are cached.

## 5. Differences Between Version Catalog and `pluginManagement.plugins`

| Question | Version Catalog `[plugins]` | `pluginManagement.plugins` |
| --- | --- | --- |
| Where declared? | `gradle/libs.versions.toml` or another imported catalog | `settings.gradle(.kts)` |
| Primary effect | Provides plugin alias with ID and version for build scripts | Provides default version for plugin requests by ID |
| Syntax in subproject | `alias(libs.plugins.spotless)` | `id("com.diffplug.spotless")` |
| Auto-applies plugin? | **No** — requires project request | **No** — requires project request |
| Can select plugin repositories? | **No** | Yes, inside `pluginManagement.repositories` |
| Usable directly for settings plugins? | **No** | Settings `plugins { id(...) version ... }` uses its own mechanism |
| Automatically locks all transitive plugin deps? | No | No |
| Forces entire build to use one version regardless of other declarations? | No | No; only a default for unversioned requests |
| Unifies code/behavior across modules? | No, only version/ID aliases | No; convention plugins are needed to share logic |

In a project `build.gradle.kts`, if using a catalog alias while also writing:

```kotlin
plugins {
    alias(libs.plugins.spotless) version "8.11.0"
}
```

this **is not recommended**. The alias already carries the version; do not repeat the version inline. Keep pure `alias(libs.plugins.spotless)`, or use `id(...) version "..."` without a catalog — never mix them so readers remain clear on the authoritative source.

### 5.1. Core Plugins and Plugins Outside Gradle Core

`java`, `application`, `java-library`, and `maven-publish` are **core plugins** released with Gradle. They do not need to be fetched from the Plugin Portal and have no independent version to put in TOML. Do not declare:

```toml
# Discouraged: core plugins need no external version.
[plugins]
java = { id = "java", version = "8.11.0" }
```

That confuses the **Gradle distribution version** with a **plugin version**. For core plugins, pin the **Gradle Wrapper version** and use `plugins { java }` or `plugins { id("java") }`. For external plugins, pin versions via catalog or `pluginManagement`.

## 6. Alias Names, Accessors, and Valid TOML

Version Catalog structure:

```toml
[versions]
spotless = "8.11.0"
kotlin = "2.2.20"

[plugins]
spotless = { id = "com.diffplug.spotless", version.ref = "spotless" }
kotlin-jvm = { id = "org.jetbrains.kotlin.jvm", version.ref = "kotlin" }

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version = "3.17.0" }
```

In a project build script:

```kotlin
plugins {
    alias(libs.plugins.spotless)
    alias(libs.plugins.kotlin.jvm)
}
```

**This example only illustrates accessors**, and is not a replacement for the Java demo in Section 4. When adding the Kotlin JVM plugin to a real Java project, verify compatibility with the Gradle Wrapper, Java toolchain, and compiler settings; do not add a plugin merely to have an alias.

Aliases with `-` generate subgroup accessors; for example, `kotlin-jvm` → `libs.plugins.kotlin.jvm`. If multiple aliases create a clash between a group name and a leaf name (such as `foo` and `foo-bar`), Gradle can report a type-safe accessor collision. Use sufficiently distinct names or camelCase like `kotlinJvm` to produce `libs.plugins.kotlinJvm`.

Several reserved names and alias rules are enforced by Gradle. Do not arbitrarily name aliases `versions`, `plugins`, or `bundles` in ways that collide with reserved accessor names. If the build reports an invalid catalog alias, fix the TOML key — never edit Gradle-generated type-safe accessor files.

**Plugin version catalogs use required versions.** Do not rely on `strictly`, `prefer`, or `reject` on plugin aliases like rich version constraints for module libraries; Gradle has deprecated rich plugin version constraints.

## 7. An Important Trap: `libs.plugins` Cannot Be Used Directly in `settings.gradle.kts`

This is an official Gradle limitation: **plugins declared in a version catalog cannot be used as plugin aliases inside a settings file or settings plugin**.

**Invalid** example:

```kotlin
// settings.gradle.kts — INVALID:
plugins {
    alias(libs.plugins.spotless)
}
```

Two reasons:

1. The `libs` catalog acts as an accessor in project build scripts, and is not available in settings `plugins { }` at that phase and context.
2. Spotless is a **project plugin** in the demo, not a plugin designed to apply to the Settings object.

When you need an **actual settings plugin**, apply it by explicit ID + version inside settings `plugins { }`, with `pluginManagement.repositories` declaring the right plugin repository. **Syntax template** (do not apply Spotless to Settings):

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

// Below only illustrates settings plugin syntax.
// Plugin ID/version must be replaced with an organization's REAL settings plugin.
plugins {
    id("com.example.settings-policy") version "1.0.0"
}
```

The snippet above **will not run standalone** unless `com.example.settings-policy:1.0.0` is published with an implementation supporting `Plugin<Settings>`. Do not assume that because a project has a plugin alias, it works in Settings. If a plugin version must stay consistent between settings and project contexts, design a version source shareable across both phases (such as a Gradle property with update governance), or use a settings convention plugin that builds catalogs per policy.

Do not write `alias(libs.plugins...)` inside `pluginManagement.plugins { }`: catalogs are not designed as direct input to this block.

## 8. Plugin Marker Artifacts and Plugin Resolution Repositories

When a build script contains:

```kotlin
plugins {
    id("com.diffplug.spotless") version "8.11.0"
}
```

Gradle needs to find the **plugin marker artifact** to map the plugin ID/version to its implementation JAR. For plugin ID `com.diffplug.spotless`, the plugin marker normally looks like:

```text
group    = com.diffplug.spotless
name     = com.diffplug.spotless.gradle.plugin
version  = 8.11.0
```

The marker points to the implementation artifact and its dependencies. That is why an internal Maven repository that only mirrors the implementation JAR without mirroring the marker/related artifacts can cause `plugins { }` to report `Plugin ... was not found`, even if that implementation is in the local cache.

**Do not confuse Plugin Portal with Maven Central:**

```kotlin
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

- `gradlePluginPortal()` is the plugin resolution source for `plugins { }`.
- `mavenCentral()` is the project module source for `dependencies { implementation(...) }`.
- Many plugin implementations have dependencies hosted in other Maven repositories; when setting up a mirror, supply complete marker/implementation/transitive artifacts per plugin resolution settings.

### 8.1. Using a Private Repository

In `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.invalid/gradle-plugins")
        }
        gradlePluginPortal()
    }
}
```

`example.invalid` is a **non-existent illustrative address**. Gradle checks repositories according to policy/order; a real enterprise repository must configure valid URLs/credentials and proper plugin markers/implementations. If only internal plugins are allowed, omit the Portal per security policy; do not leave unintended public fallbacks.

Never embed tokens in source:

```kotlin
// Discouraged:
credentials {
    username = "developer"
    password = "secret-literal"
}
```

Instead use Gradle Providers/secret managers, CI credential systems, and least-privilege policies. For organizations requiring a single plugin mirror, declare it explicitly in settings/approved init scripts and test on a clean runner.

## 9. `pluginManagement.resolutionStrategy`: Mapping an ID to Another Module

When a custom plugin is published **without a marker** or needs its implementation redirected, Gradle lets you write a rule:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.invalid/gradle-plugins")
        }
    }
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "com.example.quality") {
                useModule("com.example.build:quality-plugin:1.3.0")
            }
        }
    }
}
```

This is a **mechanism template** and will not run because the example repository/plugin ID does not exist. `useModule(...)` directly specifies the plugin implementation coordinates instead of using the default marker. This rule must point to a real module containing the plugin descriptor, compatible Gradle API, classpath, and implementation dependencies.

Another rule can swap the requested version:

```kotlin
resolutionStrategy {
    eachPlugin {
        if (requested.id.id == "com.example.quality") {
            useVersion("1.3.0")
        }
    }
}
```

This is a **snippet placed inside `pluginManagement`**, not a free-standing `resolutionStrategy` block in root `build.gradle.kts`. It can assist version migration, though it is not required for catalogs. Use resolution rules for special mapping policies, not to silently override catalog versions without explanation.

**Security note:** rules can swap both the implementation module and the version of plugins requested by build scripts. Review them as code deciding which binaries execute during the configuration phase.

## 10. `apply false` and Applying in Subprojects

Root `build.gradle.kts`:

```kotlin
plugins {
    alias(libs.plugins.spotless) apply false
}
```

Subproject `app/build.gradle.kts`:

```kotlin
plugins {
    alias(libs.plugins.spotless)
}
```

Differences:

- **Root `apply false` request:** the plugin is resolved/placed on the appropriate buildscript classpath, **without applying to root**.
- **Subproject request without `apply false`:** the plugin is applied to that subproject; its tasks/extensions appear there.
- There is no guarantee that declaring `apply false` at root **automatically applies** the plugin to every subproject.
- Root may not need `apply false` at all if each subproject already requests the plugin properly via the catalog.
- `apply false` does not turn the root project into a "plugin repository", nor does it automatically change versions for isolated builds such as `buildSrc` or included builds.

**Why avoid `subprojects { apply(plugin = "...") }` as a default?** Imperative application from root increases cross-project configuration, hinders Kotlin DSL type-safe accessors, and limits Isolated Projects/configuration avoidance. Across many modules, let each module's `plugins` block or a convention plugin decide which plugins to apply. Not every module needs Spotless, Android, publishing, or the Kotlin compiler.

## 11. Convention Plugins: Sharing Behavior, Not Just Versions

A catalog only describes **coordinates**:

```text
Spotless plugin ID = com.diffplug.spotless
Requested version  = 8.11.0
```

It **does not automatically configure** `spotless { java { ... } }` identically across two modules. In the demo, we intentionally repeated a small block to illustrate responsibilities. Across many modules, use a **convention plugin** to manage:

- Which plugins are applied for a module type (Java library/application/Android).
- Java toolchain, test/report tasks, formatter conventions.
- Plugin extension defaults.
- Output paths, API/JVM compatibility, quality check workflows.

Common architecture:

```text
main-build/
├── settings.gradle.kts
├── gradle/libs.versions.toml
├── app/build.gradle.kts
├── lib/build.gradle.kts
└── build-logic/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/kotlin/
        └── company.java-library.gradle.kts
```

Main `settings.gradle.kts` can include:

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
    }
}
```

This is only an **architectural excerpt**, not a standalone demo: `build-logic` must have its build script and precompiled convention plugin properly declared before `plugins { id("company.java-library") }` works.

### 11.1. Limitations of Included Builds and `buildSrc`

`buildSrc` and an included `build-logic` build are **separate builds** and do not automatically inherit the main build's catalog. To share the catalog in `buildSrc`, import it inside `buildSrc/settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}
```

Similarly, a `build-logic/settings.gradle.kts` can import the file via the matching relative path. Avoid importing the same catalog twice into a build that already auto-loads it from the default path, and do not create cycles between included builds.

**With precompiled script plugins**, you cannot arbitrarily write `alias(libs.plugins.someExternalPlugin)` directly inside the plugin source file. The external plugin implementation must reside on the **build logic build's** classpath, while the plugin source applies it via `id("...")` when requirements are met. This differs from a regular project's `build.gradle.kts`.

**Recap:** sharing a catalog reduces duplicate coordinates, yet **each build still has its own lifecycle, plugin repositories, and resolution context**. One catalog does not merge all included builds into a single build.

## 12. Plugin Version Management Does Not Replace Security

Version catalogs and `pluginManagement` govern **IDs, versions, and repositories**, but do not automatically verify bytes or publisher identity.

Risks to manage:

1. **Plugin namespace/capability confusion:** a plugin ID similar to a real one could be published by someone else. Check the Plugin Portal page, owner, source, and release notes.
2. **Repository confusion:** if an internal plugin is queried on the public Plugin Portal, a colliding ID/artifact might resolve if policies are too loose.
3. **Mismatched or incomplete marker and implementation:** custom mirrors must provide complete metadata and dependencies, not only implementation JARs.
4. **Gradle Wrapper changes:** a plugin version may require newer Gradle/JDK APIs; a catalog pins the plugin without guaranteeing Wrapper compatibility.
5. **Leaked credentials:** avoid URLs with embedded tokens or secrets in TOML, build scripts, or logs.
6. **Supply chain:** plugins run in the configuration phase with build permissions; require trusted sources, code review, and dependency verification.

**Practical measures:**

- Pin the Gradle Wrapper and reviewed, fixed plugin versions.
- Use approved plugin repositories and filter internal groups where appropriate.
- Enable strict Gradle dependency verification with `verification-metadata.xml` for external dependencies/plugin artifacts resolved in scope.
- Keep credentials/keys out of the repository, stored in CI secret stores or secure user-home configuration.
- Upgrade plugins through tested PRs and review Git diffs of TOML, plugin configuration, and verification metadata.
- Never configure CI to run `--refresh-dependencies` and blindly accept new bytes on verification mismatch.

A version catalog is not a lockfile and does not automatically lock transitive dependencies of the plugin implementation itself. For builds needing reproducibility, govern the full resolution graph, artifacts, and repositories.

## 13. A Safe Plugin Version Upgrade Workflow

**Step 1 — Identify the version source.** If using a catalog, find the alias in `gradle/libs.versions.toml`. If using `pluginManagement.plugins`, inspect settings and `gradle.properties`. If both exist, document which is authoritative before upgrading.

**Step 2 — Verify the plugin version exists.** Read release notes, the Gradle Plugin Portal, and the compatibility matrix against the project's actual Gradle Wrapper/JDK/Android/Kotlin versions. Do not pick a version solely from IDE autocomplete.

**Step 3 — Update in a single place.** In the demo, change:

```toml
[versions]
spotless = "8.11.0"
```

to the organization-approved version (the value shown only marks where to edit, not a recommendation of an unverified version).

**Step 4 — Run verification:**

```bash
./gradlew :app:tasks --all
./gradlew :lib:tasks --all
./gradlew :app:spotlessCheck :lib:spotlessCheck
./gradlew :app:build :lib:build
./gradlew -q :app:run
```

**Step 5 — Inspect metadata and artifact changes.** If dependency verification/lockfiles report differences, review the source and checksums instead of disabling verification to bypass errors.

**Step 6 — Test on clean CI.** Verify repository access, Gradle Wrapper distribution, JDK toolchains, and caches on a fresh runner; running on a cached laptop does not prove reproducibility.

**Step 7 — Roll out.** Review the PR, changelog, breaking changes in plugin extension/task APIs, and monitor CI. If changes belong to a `build-logic` included build, upgrade and test that build separately per policy.

## 14. Common Errors and Resolutions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `Unresolved reference: libs` in settings | Version catalog aliases are unavailable in settings plugins blocks | Use explicit plugin ID/version for Settings plugins, not `alias(libs.plugins...)` |
| `Plugin ... was not found` | Plugin repo lacks marker/implementation or wrong ID/version | Check `pluginManagement.repositories`, Plugin Portal, and marker coordinates |
| `mavenCentral()` present, yet plugin not found | Project libraries use a separate set of repositories | Declare Plugin Portal/mirror in `pluginManagement.repositories` |
| Subproject lacks `spotlessCheck` task | Root only declared `apply false` or subproject did not apply | Put `alias(libs.plugins.spotless)` in the target subproject |
| Two modules run different formatter versions | Hardcoded plugin version in another module or separate included build | Unify catalog/policy and audit every separate build |
| `Plugin already on the classpath must not include a version` | Plugin already on buildscript classpath, yet requested with a version again | Inspect root `apply false`, legacy `buildscript`, `pluginManagement`, and plugin IDs |
| `Cannot access version catalog libs` in `buildSrc` | `buildSrc` does not automatically inherit main catalog | Import in `buildSrc/settings.gradle.kts` with the proper relative path |
| `alias(libs.plugins.x)` fails in precompiled script plugin | Plugin source lacks project-script accessor/apply semantics | Add external plugin marker/implementation dependency to build-logic classpath; apply ID |
| Gradle reports invalid TOML or alias clash | Invalid TOML syntax, reserved alias, subgroup collision | Fix `libs.versions.toml`; use distinct/camelCase aliases |
| Updated TOML yet plugin version did not change | Module does not use the alias, or settings default version is used elsewhere | Search all `plugins { }` and version sources; never assume aliases auto-apply |
| `FAIL_ON_PROJECT_REPOS` throws error | A project/plugin added a project repository | Move project dependency repos into settings, or review exceptions per policy |
| Plugin works on laptop, fails on CI | Different Wrapper/JDK/proxy/credentials/cached plugins | Pin Wrapper, check Plugin Portal/mirror, and clean CI |
| Plugin works, yet app dependencies fail to resolve | Only configured plugin repositories, missing project repositories | Add `dependencyResolutionManagement.repositories` |
| Dependency verification fails after plugin upgrade | New plugin marker/implementation/transitives lack checksums/keys | Review artifacts and update verification metadata; keep strict mode |
| Internal plugin has binary, no marker | Publisher did not generate marker artifact | Use `java-gradle-plugin` publishing or `resolutionStrategy.useModule(...)` as needed |
| Used `apply false` on core `java`/`application` | Unnecessary, can cause errors or confusing configuration | Apply core plugins directly in the modules needing them |
| Multiple settings/included builds use different catalogs | Version catalogs are scoped per build | Share catalogs intentionally and test each included build |
| `spotlessCheck` fails on trailing whitespace | Format policy caught a violation | Run `spotlessApply` if you want to reformat files, review diff, and re-check |

### 14.1. Short Debugging Procedure

1. Confirm Gradle Wrapper/JVM via `./gradlew --version`.
2. Confirm whether the plugin ID/version is external or core, and actually exists on the Plugin Portal or internal repository.
3. Open settings and verify **plugin repositories** are not confused with **dependency repositories**.
4. Inspect `gradle/libs.versions.toml` and whether project `plugins { }` blocks use the alias.
5. Run `./gradlew :module:tasks --all` to check if the plugin created the expected tasks.
6. If plugin not found, use `--info`/`--stacktrace` and check markers, credentials, mirrors, and firewalls.
7. If failing after a version bump, check compatibility, classpath conflicts, and verification metadata.
8. For custom build logic, inspect `buildSrc`/included build catalogs and repositories.
9. After fixing, re-run both a specific plugin task **and** module compile/test/runtime.

## 15. Acceptance Checklist for a Centralized Plugin Configuration

- [ ] `pluginManagement` is the first block in `settings.gradle(.kts)`.
- [ ] Plugin repositories are clearly declared with complete marker/implementation artifacts.
- [ ] Project library repositories live in `dependencyResolutionManagement.repositories` when using a centralized model.
- [ ] `repositoriesMode` is chosen intentionally (e.g., `FAIL_ON_PROJECT_REPOS` for organizations needing enforcement).
- [ ] External plugins have one authoritative version source: catalog `[plugins]` or settings `pluginManagement.plugins`.
- [ ] Hardcoded versions are not repeated in individual subprojects.
- [ ] Subprojects actually **apply** the plugins they need; `apply false` at root does not substitute for that.
- [ ] Core plugins are not assigned arbitrary external versions.
- [ ] `libs.plugins.*` is only used in valid project build scripts; no aliases inside settings plugins.
- [ ] Catalog TOML has clear aliases avoiding reserved accessors; `libs` is auto-imported at the right path.
- [ ] If `buildSrc` or an included build exists, its catalogs and plugin repositories are configured separately as needed.
- [ ] Shared plugin behavior uses convention plugins instead of excessive `subprojects { apply(...) }` or copy-pasted extension configs.
- [ ] Secrets are absent from TOML/build scripts; internal plugins have proper repository allowlists.
- [ ] Gradle Wrapper/JDK/plugin compatibility and verification metadata are checked.
- [ ] Plugin upgrades go through tested/rollback-ready PRs without auto-accepting new artifacts in CI.

## 16. Self-Check Exercises

1. **Why isn't `pluginManagement.repositories { gradlePluginPortal() }` enough to download `implementation("com.google.guava:guava:...")`?** Because project dependency repositories use a separate `dependencyResolutionManagement.repositories`/`repositories` block.
2. **Does adding `alias(libs.plugins.spotless) apply false` at root automatically apply Spotless to `:lib`?** No. `:lib` must request/apply it itself or use an appropriate convention plugin.
3. **Why is `alias(libs.plugins.spotless)` invalid in `settings.gradle.kts`?** Because Gradle does not allow using version-catalog plugin aliases directly inside settings files/settings plugins.
4. **When is `pluginManagement.plugins` used?** When a project requests a plugin by ID without specifying a version, settings supplies the default version.
5. **Does having `[plugins] spotless = ...` in TOML guarantee the plugin can be downloaded?** No; the corresponding plugin repository/marker/implementation and access rights must also be present.
6. **Why aren't `libs.plugins.spotless` and `libs.commons.lang3` interchangeable?** One is a plugin ID/version alias in `plugins`, while the other is a module library alias in `dependencies`.
7. **Does a version catalog automatically force every subproject to use Spotless?** No; it provides aliases, and each project decides whether to apply the plugin.
8. **Does an included build automatically see the root catalog?** No; it is a separate build and must configure its own catalog or import a shared source.
9. **Why is `apply false` usually unnecessary for core `java`?** Core plugins come with the Gradle distribution and need no version pinning/classpath resolution like external plugins.
10. **You get `Plugin ... was not found` while all library dependencies download fine: where should you look?** `pluginManagement.repositories`, plugin markers, and implementations — not just project Maven Central.
11. **Where is `resolutionStrategy.useModule(...)` useful, yet risky?** It can swap which binary plugin implementation gets loaded; it requires policy and code review.
12. **How do you ensure modules truly share the same formatter rules, not just the same version?** Use a shared convention plugin to apply and configure Spotless instead of relying on aliases alone.

## 17. Summary

- **Settings manages where plugins are found and how they are resolved**; `pluginManagement` must be at the top of settings.
- **Version catalogs manage plugin ID/version aliases** for `plugins { alias(libs.plugins...) }` in **project scripts**, and cannot be used directly in Settings plugins blocks.
- **`pluginManagement.plugins` provides default versions for unversioned requests**, serving as an alternative or controlled complement to catalogs.
- **Plugin repositories and library repositories are independent**; `gradlePluginPortal()` does not replace `mavenCentral()`.
- **`apply false` does not apply a plugin**, and root apply false does not auto-apply to subprojects.
- **`buildSrc` and included builds have their own catalog/repository contexts**; sharing catalogs requires explicit configuration.
- **Convention plugins share configuration and behavior**, whereas version catalogs only share coordinates.
- **Pin Wrapper + plugin versions, review metadata/keys, and run clean CI** for safe centralized operation.

## Official Documentation and Plugin Used in the Example

- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `plugins { }`, `pluginManagement`, plugin version defaults, markers, resolution rules, `apply false`.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): `libs.versions.toml`, plugin aliases, Settings limitations, `buildSrc`, included builds.
- [Gradle — Centralizing Repositories](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement`, `repositoriesMode`.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): Plugin Portal, internal repos, content filtering, and dependency confusion.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): separating repos in settings, avoiding duplicate config.
- [Gradle — Plugins: Introduction](https://docs.gradle.org/current/userguide/plugins.html): project/settings/init plugins and scopes.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): included builds/build logic.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying checksums and signatures of external artifacts.
- [Gradle Plugin Portal — Spotless 8.11.0](https://plugins.gradle.org/plugin/com.diffplug.spotless/8.11.0): plugin ID/version used in the demo.
