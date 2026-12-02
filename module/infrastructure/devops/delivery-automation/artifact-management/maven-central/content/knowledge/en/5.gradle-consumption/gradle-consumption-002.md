# Distinguishing library resolution from Gradle plugin resolution

In a JVM project using Gradle, both application libraries and build plugins can be packaged as artifacts and stored in a Maven repository. However, Gradle **resolves plugins** and **resolves project libraries** through two different configuration mechanisms. Therefore, adding `mavenCentral()` in one place does not necessarily fix artifact download errors in the other.

For example, a project declares `implementation("org.apache.commons:commons-lang3:3.14.0")` and applies the plugin `id("com.github.ben-manes.versions") version "0.51.0"`. The `commons-lang3` library serves application code; the `versions` plugin extends Gradle to check dependency versions. They have different identifiers, loading times, and resolution sources.

The goal of this lesson is to choose the right repository for each type, understand the plugin marker mechanism, centralize configuration in `settings.gradle.kts`, and diagnose errors on a local machine or CI.

## 1. Two types of dependencies in the same build

**Libraries (project dependencies)** are source code or runtime components required by the program. For example:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
```

These dependencies are attached to configurations such as `implementation`, `api`, `runtimeOnly`, or `testImplementation`. Gradle resolves them against repositories declared for **project dependency resolution**. A Maven artifact typically carries `group:artifact:version` coordinates, POM/module metadata, and a JAR file.

**Gradle plugins** add logic to the build process itself: creating tasks, configuring compilers, publishing artifacts, checking quality, or performing other actions. For example:

```kotlin
plugins {
    id("java-library")
    id("com.github.ben-manes.versions") version "0.51.0"
}
```

`java-library` is a **core plugin** provided by Gradle; it does not need to download an external plugin from Maven Central or the Gradle Plugin Portal. By contrast, `com.github.ben-manes.versions` is an external plugin; Gradle must locate the software implementing the plugin in the **plugin repositories** permitted by the build.

Key point: both mechanisms can read Maven repository-formatted data, but they **do not share a repository list by default**.

## 2. Comparison table of resolution locations

| Characteristic | Project libraries | Plugins in `plugins {}` |
| --- | --- | --- |
| Typical syntax | `implementation("group:artifact:version")` | `id("plugin.id") version "x.y.z"` |
| Centralized repository configuration | `dependencyResolutionManagement { repositories { ... } }` | `pluginManagement { repositories { ... } }` |
| Recommended configuration location | `settings.gradle.kts` | `settings.gradle.kts`, near the top of the file |
| Common sources | Maven Central, internal Maven, Ivy repository | Gradle Plugin Portal, Maven repo containing plugin marker/implementation |
| When used | When Gradle resolves project configurations | When Gradle processes plugin requests and configures the build |
| Basic identifier key | GAV: `group:artifact:version` | Plugin ID + version; potentially via a plugin marker |
| On download failure | “Could not find/resolve …” in a dependency configuration | “Plugin [id: …] was not found …” |
| Can it come from cache? | Yes, if the required data and metadata are already present | Yes, if the plugin marker/implementation and required dependencies are already present |

Besides `plugins {}`, there is also the legacy `buildscript { dependencies { classpath(...) } }` mechanism with its own set of repositories. This mechanism will be distinguished in a later section.

## 3. `dependencyResolutionManagement.repositories`: where to find libraries

In modern Gradle, repositories for libraries should be placed in **settings** so that modules follow the same policy:

```kotlin
// settings.gradle.kts
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}
```

This configuration states that dependencies declared in a project's `dependencies {}` will be searched via Maven Central. The `FAIL_ON_PROJECT_REPOS` mode requires projects not to declare additional project-level repositories on their own; if a plugin or build script adds `repositories { ... }` against policy, Gradle can fail to avoid inconsistent download sources. When more flexibility is needed, Gradle offers other `RepositoriesMode` options such as `PREFER_SETTINGS`.

For projects using legacy configuration, library repositories can also be declared directly in `build.gradle.kts`:

```kotlin
// build.gradle.kts — project-level configuration style
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

The snippet above works only if the build does not enforce a settings policy prohibiting project-level repositories. A `mavenCentral()` placed here **does not turn Maven Central into a plugin repository** for the `plugins {}` block.

### Maven Central and internal artifacts

For public dependencies, `mavenCentral()` is usually the right choice. For libraries not published to Central, you must declare the corporate repository containing that GAV:

```kotlin
// Inside dependencyResolutionManagement.repositories
maven {
    url = uri("https://repo.example.org/repository/maven-releases/")
    content {
        includeGroup("com.example.internal")
    }
}
mavenCentral()
```

The URL `repo.example.org` is illustrative only. The `content` filter restricts which artifact groups are queried at a repository, clarifying sources and reducing the risk of picking the wrong artifact. If you need to force a group to come **only** from a specific repository, consider the `exclusiveContent` mechanism. Having valid GAV coordinates for an artifact does not mean it is present on Maven Central.

## 4. `pluginManagement.repositories`: where to find plugins

Plugins declared with `plugins {}` must be resolved by Gradle **before** applying that plugin's logic to the project. Therefore, repositories for plugins are set up in `settings.gradle.kts`:

```kotlin
// settings.gradle.kts — the pluginManagement block is the first block
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

`gradlePluginPortal()` declares the Gradle Plugin Portal, the common place to find community-published plugins. Additional Maven repositories can be useful when plugin markers or implementation artifacts reside on Maven Central. Gradle searches across configured repositories and resolution conditions; ordering, metadata, and caching can affect actual results.

If you **do not declare** a `pluginManagement.repositories` list, Gradle uses the Gradle Plugin Portal as the default plugin repository for the `plugins {}` mechanism (aside from cases like core plugins or plugins supplied via an included build). Once you **explicitly declare** repositories in `pluginManagement`, that list becomes the effective configuration: if you want to access the Plugin Portal, add `gradlePluginPortal()`.

The Maven repository address of the Plugin Portal typically looks like:

```text
https://plugins.gradle.org/m2/
```

This is the endpoint serving artifact/plugin metadata to Gradle, **different from** the website [https://plugins.gradle.org/](https://plugins.gradle.org/) used for browsing plugins in a web browser. Declaring `gradlePluginPortal()` ensures Gradle uses the proper endpoint rather than manually using the HTML page URL.

### What is a plugin marker?

An external plugin request such as:

```kotlin
plugins {
    id("com.github.ben-manes.versions") version "0.51.0"
}
```

is typically resolved via a **plugin marker artifact**. By convention, the marker has coordinates:

```text
<plugin-id>:<plugin-id>.gradle.plugin:<version>
```

For example, the plugin ID above corresponds to a marker of the form:

```text
com.github.ben-manes.versions:
com.github.ben-manes.versions.gradle.plugin:
0.51.0
```

The marker metadata points to the plugin **implementation** module. Gradle must also download this module and its dependencies. Consequently, a plugin can fail if the marker is missing, the implementation is unreachable, or a transitive dependency is absent from the repositories used during resolution.

**Publishing a plugin JAR to Maven Central is not necessarily enough to use it directly via `plugins { id(...) version ... }`.** The repository must contain the appropriate metadata/plugin marker, or the build must have a mapping from the plugin ID to the implementation module. Conversely, having a plugin artifact on the Gradle Plugin Portal does not automatically make it an application library dependency if it has not been declared properly.

## 5. Complete example: two resolution sources in one project

This example clearly separates the two repository groups and can serve as a starting point for a Gradle Kotlin DSL project. Choose plugin versions compatible with your project's Gradle/JDK versions in practice.

```kotlin
// settings.gradle.kts
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "jvm-central-consumer"
```

```kotlin
// build.gradle.kts
plugins {
    id("java-library") // Core plugin: provided built-in by Gradle
    id("com.github.ben-manes.versions") version "0.51.0"
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}
```

In this example:

1. When processing `plugins {}`, Gradle needs to locate the external plugin `com.github.ben-manes.versions` through `pluginManagement.repositories`. The `java-library` plugin comes bundled with Gradle.
2. When the project needs libraries for `compileClasspath` or `testRuntimeClasspath`, Gradle looks up `commons-lang3` and JUnit through `dependencyResolutionManagement.repositories`.
3. Both mechanisms may download artifacts and cache them in Gradle user home (typically `~/.gradle/caches/`). **Caching does not alter the repository source and policy of each mechanism**.

If you remove `gradlePluginPortal()` and leave only `mavenCentral()` in `pluginManagement`, some plugins may fail to resolve if their markers only exist on the Plugin Portal. Conversely, having only `gradlePluginPortal()` does not guarantee that all application dependencies will resolve from Maven Central.

## 6. Resolution flow: same artifact format, different starting points

```mermaid
flowchart TD
  S["settings.gradle.kts"] --> PM["pluginManagement.repositories"]
  S --> DM["dependencyResolutionManagement.repositories"]
  B["build.gradle.kts"] --> P["plugins: id + version"]
  B --> D["dependencies: group:artifact:version"]
  P --> PM
  D --> DM
  PM --> M["Plugin marker (plugin ID → implementation)"]
  M --> I["Plugin implementation JAR + dependencies"]
  DM --> A["POM/module metadata + library JAR"]
  I --> C["Local Gradle cache"]
  A --> C
```

The diagram above illustrates the case where an external plugin is published via a plugin marker. Core plugins do not require an external repository; plugins supplied from `includeBuild` have an additional internal resolution path. For project dependencies, `project(":module")` also does not require Maven Central.

Both flows can point to the same corporate repository manager server, but that **does not merge** the meaning of the two configuration blocks.

## 7. Corporate projects: using separate proxies/mirrors for each type

In CI/CD environments with Internet restrictions, enterprises often deploy an internal repository manager (Nexus Repository, Artifactory, or equivalent). Two access endpoints might be:

- `https://repo.example.org/repository/gradle-plugins/`: a proxy or group containing plugin markers, implementations, and required dependencies.
- `https://repo.example.org/repository/maven-public/`: a group containing a Maven Central proxy and internal artifacts for project dependencies.

The configuration may look like this:

```kotlin
// settings.gradle.kts
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        maven {
            name = "companyPluginRepository"
            url = uri("https://repo.example.org/repository/gradle-plugins/")
            credentials {
                username = providers.environmentVariable("REPO_USER").orNull
                password = providers.environmentVariable("REPO_TOKEN").orNull
            }
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "companyMavenGroup"
            url = uri("https://repo.example.org/repository/maven-public/")
            credentials {
                username = providers.environmentVariable("REPO_USER").orNull
                password = providers.environmentVariable("REPO_TOKEN").orNull
            }
        }
    }
}
```

In the example, only internal endpoints are declared. Administrators must configure the **correct upstreams**: the plugin repository needs plugin markers, plugin implementations, and plugin dependencies; the library repository needs the artifacts used by the application. Simply creating internal URLs without configuring upstream content is not enough.

If a company uses a single group URL that serves both needs, the same URL can be declared in **both blocks**. The repository concepts remain separate at the Gradle configuration level, even though the physical infrastructure may be shared.

Do not commit hardcoded usernames/passwords/tokens to VCS. In CI, environment variables are supplied from a secret store with least-privilege permissions; if a repository allows anonymous reads, credential configuration may not be necessary.

### When using a Gradle Plugin Portal proxy

An organization's plugin proxy must be able to serve marker metadata and dependent plugin modules. Some plugins have implementations or dependencies on Maven Central or other repositories. You must verify the concrete source mapping instead of assuming that proxying a single hostname is sufficient.

For supply chain control requirements, govern internal publishing permissions, restrict source repositories by group where possible, lock versions, and verify artifacts in a clean environment. Cache can help speed, but it does not prove artifact provenance by itself.

## 8. Distinguishing `plugins {}`, `buildscript {}`, and version catalogs

The following table helps avoid confusing mechanisms that look similar:

| Syntax | Purpose | Effective repository |
| --- | --- | --- |
| `plugins { id("...") version "..." }` | Apply a plugin by plugin ID | `pluginManagement.repositories`, or special plugin sources like an included build |
| `dependencies { implementation("g:a:v") }` | Add an application dependency | `dependencyResolutionManagement.repositories` or project `repositories` per policy |
| `buildscript { dependencies { classpath("g:a:v") } }` | Add JARs to the build script classpath using the legacy style | `buildscript.repositories` |
| `alias(libs.plugins.somePlugin)` | Read plugin ID/version from a version catalog | Still plugin resolution; does not turn into a library |
| `implementation(libs.someLibrary)` | Read GAV/version from a version catalog | Still dependency resolution |

Example of using a plugin through the legacy `buildscript` mechanism:

```kotlin
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("com.example.build:custom-gradle-plugin:1.2.3")
    }
}

apply(plugin = "com.example.custom")
```

The coordinates and plugin ID above are illustrative only. With this approach, `buildscript.repositories` decides where to fetch JARs placed on the script classpath; `pluginManagement.repositories` does not automatically replace it. For plugins supporting `plugins {}`, the newer approach is usually easier to centralize and manage.

**Version catalogs** also only change where IDs and versions are stored: the alias `libs.plugins.versions` still goes through plugin resolution; the alias `libs.commons.lang3` still goes through project dependency resolution. Do not read an alias name and infer the repository.

Some independent build parts such as `buildSrc` or an included build used to create internal plugins may have **their own settings/repositories**. If part of a build still fails when the main project has repositories configured, check the build scope that owns it.

## 9. Real-world errors and identifying the right place to fix

| Message or symptom | Related component | What to check |
| --- | --- | --- |
| `Plugin [id: '…', version: '…'] was not found` | Plugin resolution | `pluginManagement.repositories`, plugin ID/version, marker metadata, Plugin Portal/proxy, included builds |
| Could not find `group:artifact:version` for `compileClasspath` | Dependency resolution | `dependencyResolutionManagement.repositories`, GAV, artifact on Maven Central/internal repo |
| `mavenCentral()` is in `repositories {}` but plugin still fails | Plugin resolution | Check plugin repositories, not only project repositories |
| `gradlePluginPortal()` is configured but internal library still fails | Dependency resolution | Add the internal library repository to dependency repositories |
| `401 Unauthorized` or `403 Forbidden` on repository URL | Access permissions | Check CI credentials/secrets, repository read permissions, and the called endpoint |
| `Could not resolve plugin artifact` after finding marker | Plugin implementation/dependencies | Inspect the module the marker points to and which repositories can serve it |
| Gradle reports a repository was declared in a project while settings forbid it | Repository policy | Check `FAIL_ON_PROJECT_REPOS` and where a plugin/script added a repository |
| Machine A builds, clean CI runner fails | Cached sources or inconsistent repositories | Check `settings.gradle.kts`, runner network/secrets, Gradle version, and cache |
| Offline build fails | Missing metadata/artifacts in cache | Run online against valid sources to download completely before going offline |

### Useful diagnostic commands

```bash
# Confirm the Gradle version in use via the project wrapper
./gradlew --version

# View dependencies of a configuration
./gradlew dependencies --configuration compileClasspath

# View how a specific dependency is selected
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration compileClasspath

# Re-run with more detailed logging when checking accessed repositories
./gradlew help --info

# Use only cached data, without fetching from remote repositories
./gradlew help --offline
```

These commands use Linux/macOS shell syntax. On Windows, you can use `gradlew.bat` instead of `./gradlew`. `--info` is useful for identifying failed requests, though if using `--debug` in CI, control logs to avoid exposing sensitive information. `--offline` only works if Gradle already has all required data for the relevant plugins and dependencies.

**Note:** `--refresh-dependencies` asks Gradle to check and refresh dependency metadata/artifacts as appropriate, but it cannot fix a non-existent GAV, a missing plugin marker, or wrong credentials. Do not delete the entire `~/.gradle/caches` directory as a first step before knowing whether the error belongs to a plugin or a dependency.

## 10. Practice scenarios with answers

**Scenario A.** A project has:

```kotlin
// build.gradle.kts
plugins {
    id("com.github.ben-manes.versions") version "0.51.0"
}

repositories {
    mavenCentral()
}
```

Even though Maven Central downloads libraries normally, applying the plugin still fails. Where should you check first?

**Answer:** Check `pluginManagement.repositories` in `settings.gradle.kts` (and the default Plugin Portal source if not overridden), the plugin ID/version, and access to the plugin marker/implementation. `repositories { mavenCentral() }` in the project only controls project libraries, not where to search for plugins in `plugins {}`.

**Scenario B.** The company wants all application dependencies to go through `https://repo.example.org/repository/maven-public/`, while plugins must go through `https://repo.example.org/repository/gradle-plugins/`. Where should these two URLs be placed?

**Answer:** The plugin URL in `pluginManagement.repositories`; the dependency URL in `dependencyResolutionManagement.repositories` of `settings.gradle.kts`. `FAIL_ON_PROJECT_REPOS` can be used to prevent projects from adding other repositories. Ensure internal proxies are fully configured and CI has read permissions.

**Scenario C.** A learner switches from `plugins { id("custom.plugin") version "1.2.3" }` to an alias in `libs.versions.toml`. Does the plugin repository need to be moved into `dependencyResolutionManagement`?

**Answer:** No. A plugin alias is still a plugin request; its repository belongs in `pluginManagement`. The version catalog manages names/versions and does not change the resolution mechanism.

**Scenario D.** A team published a plugin JAR to Maven Central under GAV `com.example.build:my-plugin:1.0.0`. Another project calls `id("com.example.my-plugin") version "1.0.0"`, but Gradle reports the plugin cannot be found.

**Answer:** Check whether the plugin repository has a marker for that ID/version, whether it points to the right implementation module, and whether that repository is in `pluginManagement.repositories`. If the plugin has not published a marker, a standard marker can be added or `pluginManagement.resolutionStrategy` can be configured to map the plugin ID to the implementation module when appropriate. Having the JAR on Maven Central by GAV is not enough to guarantee `plugins {}` finds the plugin.

**Scenario E.** CI already cached the Maven Central proxy for libraries, but the build still fails at the plugin application stage. Can you conclude the cache is corrupted?

**Answer:** Not yet. First determine whether the failing request is for a plugin marker or plugin implementation, and inspect `pluginManagement` and the separate plugin proxy source. The application dependency cache can be completely normal while the plugin repository is missing content.

## 11. References

- [Gradle User Manual — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): principles for choosing dependency and plugin sources.
- [Gradle User Manual — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): configuring repositories in `settings.gradle.kts`.
- [Gradle User Manual — Plugins](https://docs.gradle.org/current/userguide/plugins.html): applying plugins and the plugin resolution mechanism.
- [Gradle User Manual — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): managing dependency/plugin aliases.
- [Gradle Plugin Portal](https://plugins.gradle.org/): discovering Gradle plugins.
- [Maven Central](https://central.sonatype.com/): searching public JVM artifacts and libraries.

When encountering an “artifact not found” error in Gradle, look at **where the request is declared** first: `plugins {}` requires checking `pluginManagement.repositories`, while `implementation(...)` requires checking `dependencyResolutionManagement.repositories`. The fact that both sides can download JARs from Maven repositories does not make them a single mechanism. Distinguishing them clearly from the start keeps builds consistent across developer machines, CI, and the environment distributing libraries to Maven Central.
