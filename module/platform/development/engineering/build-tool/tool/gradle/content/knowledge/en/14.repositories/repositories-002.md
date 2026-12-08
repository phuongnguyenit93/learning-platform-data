# Configuring `repositories` and `pluginManagement.repositories` in Gradle

When declaring a Java library with `implementation 'com.google.guava:guava:33.2.1-jre'`, Gradle needs a **library repository** to locate metadata and the JAR. When applying an external plugin with `plugins { id 'com.gradleup.shadow' version '8.3.4' }`, Gradle needs a **plugin resolution repository**. Both actions are casually called "finding dependencies", yet they are performed using **two different repository scopes**. Simply adding `mavenCentral()` to `repositories {}` does not mean plugins will be searched there; simply adding `gradlePluginPortal()` to `pluginManagement.repositories {}` does not provide a repository for the application's `implementation` dependencies either.

This lesson belongs to Gradle's **Repositories** group, focusing on:

1. Distinguishing `repositories {}` in `build.gradle(.kts)`, `dependencyResolutionManagement.repositories {}` in settings, and `pluginManagement.repositories {}`.
2. Understanding how Gradle looks up plugins by plugin ID/version, plugin marker artifacts, default plugin sources, and configuring private repositories.
3. Knowing the impact of repository order, repository modes, multi-project setups, and repositories dedicated only to buildscript/publishing.
4. Configuring Maven Central, Gradle Plugin Portal, Google Maven, Maven/Ivy, or internal repositories; using credentials and safe filters.
5. Running a Java 17 project with an **external plugin** and an **external library dependency** to observe the two scopes operating independently.
6. Diagnosing "Plugin not found", "Could not find dependency", 401/403 status codes, and configuration errors caused by `FAIL_ON_PROJECT_REPOS`.

The examples use the Gradle Wrapper. Groovy DSL syntax (`settings.gradle`, `build.gradle`) is shown first; Kotlin DSL (`.kts`) equivalents are presented separately. When a project uses a fixed Gradle version, check the documentation matching the Wrapper version via `./gradlew --version`.

## 1. What Is a Repository? Why Must It Be Declared?

A **repository (artifact repository)** is where Gradle looks for module metadata and files: JAR, AAR, POM, Ivy descriptor, plugin marker, or plugin implementation. When declaring:

```groovy
dependencies {
    implementation 'com.google.guava:guava:33.2.1-jre'
}
```

the snippet above describes the **module coordinates** `group:name:version`, without specifying where to download them. Repositories provide the locations where Gradle looks up that module:

```groovy
repositories {
    mavenCentral()
}
```

Gradle **does not automatically add a project dependency repository** for every project. Without an appropriate repository, `implementation` may be declared successfully at configuration time but fail when the dependency configuration is resolved, such as when running `compileJava`.

Common repository types:

| Declaration | When to Use | Notes |
| --- | --- | --- |
| `mavenCentral()` | Java/JVM libraries published to Maven Central | Does not replace all plugin repositories. |
| `gradlePluginPortal()` | Plugins published on the Gradle Plugin Portal | Usually placed in `pluginManagement.repositories`. |
| `google()` | Android Gradle Plugin and Android/Google libraries published on Google Maven | Often paired with Maven Central, in **both plugin and library scopes** when needed. |
| `maven { url = uri('https://...') }` | Custom/internal Maven repositories, corporate mirrors | Requires control over URL, credentials, and content filtering. |
| `ivy { ... }` | Repositories using Ivy layout/metadata | Must understand pattern routing and module metadata. |
| `mavenLocal()` | Testing artifacts published to Maven Local | Unsuitable for reproducible builds; may accidentally pick up stale artifacts from a personal machine. |
| `flatDir { dirs 'libs' }` | Legacy cases with local JAR files | Lacks metadata/transitive dependencies; should not be the primary choice for dependency management. |

**A repository is a source for downloading/reading artifacts, not a place to declare module coordinates.** Module coordinates belong in `dependencies {}`; repository lists belong in the `repositories {}` block appropriate for that dependency type.

## 2. The Three Most Important Repository Scopes

```mermaid
flowchart TD
    S["settings.gradle(.kts)"] --> PM["pluginManagement.repositories"]
    S --> DRM["dependencyResolutionManagement.repositories"]
    B["build.gradle(.kts)"] --> P["plugins { id + version }"]
    B --> D["dependencies { implementation(...) }"]
    PM --> P
    DRM --> D
    PR["Project repositories { ... }"] --> D
    PM -. "Does not automatically provide repos for implementation" .-> D
```

Read the diagram by **role**, rather than treating a single arrow as a complete description of internal evaluation order:

- **`pluginManagement.repositories`**: used to resolve plugin requests via `plugins {}` in settings/build scripts. Typically external plugins have an ID/version and go through a marker artifact.
- **`dependencyResolutionManagement.repositories`**: declares **repositories for project dependencies** in settings, allowing centralized governance across multi-project builds.
- **Project `repositories {}`**: also a repository for **project dependencies**. Precedence relative to settings depends on `repositoriesMode`.
- **`buildscript.repositories {}`**: yet another scope: resolves artifacts on the **build script's own classpath**, commonly seen with legacy plugin syntax.
- **`publishing.repositories {}`**: where artifacts are **uploaded** when publishing; not a default source for downloading dependencies.

### Comparison Table

| Where Declared | Primary Effect | Do Not Infer |
| --- | --- | --- |
| `settings.gradle(.kts) -> pluginManagement { repositories { ... } }` | Plugin resolution for `plugins {}` | Does not automatically grant Maven Central to `implementation`. |
| `settings.gradle(.kts) -> dependencyResolutionManagement { repositories { ... } }` | Project-level dependency resolution | Does not automatically replace plugin repositories for `plugins {}`. |
| `build.gradle(.kts) -> repositories { ... }` | Dependency resolution for the corresponding project | Not the primary place to find external plugins for `plugins {}`. |
| `build.gradle(.kts) -> buildscript { repositories { ... } }` | Buildscript classpath dependencies | Not equivalent to `implementation` repositories and does not replace `pluginManagement`. |
| `publishing { repositories { ... } }` | Upload destination when publishing | Not a repository list for resolving application dependencies. |

**Rule of thumb:** before fixing an error, determine whether Gradle is missing a **plugin**, a **library**, a **buildscript classpath** entry, or a **publishing destination**.

## 3. `repositories {}` in `build.gradle`: Repository for Project Libraries

Single-project Groovy DSL pattern:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.google.guava:guava:33.2.1-jre'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}
```

Here:

1. The `java` plugin is a **core plugin** bundled with Gradle, so it does not need to be downloaded from the Gradle Plugin Portal.
2. `repositories { mavenCentral() }` applies to project libraries like Guava and JUnit.
3. Declaring `implementation` / `testImplementation` does not immediately download JARs while authoring the script; Gradle resolves them when the relevant configuration/task needs the classpath.
4. If you use `application`, `java-library`, or Kotlin JVM plugins, configuration names may vary depending on the applied plugin.

Kotlin DSL equivalent:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.google.guava:guava:33.2.1-jre")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
```

`mavenCentral()` is an API that creates a repository with a well-known address; by itself, it **does not declare** Guava or JUnit. Similarly, `dependencies {}` does not replace choosing a source.

### When Should You Avoid Declaring `repositories` in Each Project?

In a multi-project build, if each module writes its own:

```groovy
repositories {
    mavenCentral()
}
```

you can easily run into:

- Duplicated configuration across dozens of files.
- One module accidentally adding an unapproved repository.
- Different repository orders across modules.
- Difficulty controlling whether an internal artifact could be fetched from a public repository.
- Difficulty ensuring CI and local machines use the exact same repository policy.

The current Gradle solution is **centralized declaration** using `dependencyResolutionManagement` in settings, paired with an appropriate `repositoriesMode`.

## 4. `pluginManagement.repositories {}`: Repository for the Plugins DSL

Place `pluginManagement` **at the top of `settings.gradle` or `settings.gradle.kts`**, before `rootProject.name`, `include`, `dependencyResolutionManagement`, and other configuration logic. That is where Gradle needs to read early to know **how to locate plugins**.

**`settings.gradle` — Groovy DSL:**

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'plugin-demo'
```

**`settings.gradle.kts` — Kotlin DSL:**

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "plugin-demo"
```

Then in `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'com.gradleup.shadow' version '8.3.4'
}
```

Explanation:

- `java` is a core plugin, provided by the Gradle distribution.
- `com.gradleup.shadow` is an external plugin that Gradle must look up by ID/version; version `8.3.4` is published on the Plugin Portal.
- `pluginManagement.repositories` determines the list of repositories searched for external plugins.
- This does not mean every `implementation 'group:artifact:version'` will be searched on the Plugin Portal; to resolve application dependencies, you still need project/dependency-management repositories.
- With the plugins DSL, `pluginManagement` defaults to the **Gradle Plugin Portal** if you do not specify a repository list. Once you **explicitly specify** a list, if you want to keep the Portal, you **must declare `gradlePluginPortal()` explicitly**.

A common configuration when an organization has a private plugin repository:

```groovy
pluginManagement {
    repositories {
        maven {
            url = uri('https://plugins.example.invalid/maven')
        }
        gradlePluginPortal()
    }
}
```

This is an **illustrative example**; the `.invalid` URL is not an active repository. Gradle will try the custom repository first in declaration order and only fall back to the Plugin Portal when the earlier repository does not provide the matching module/metadata. Do not copy illustrative URLs into real projects; replace them with endpoints authorized by your organization.

### `pluginManagement` Configures Plugin Resolution, Not Plugin Application

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}
```

**Does not automatically apply Shadow, Spring Boot, Kotlin, or any other plugin.** A project must declare the appropriate plugins in `plugins {}` or use an appropriate application mechanism; `pluginManagement.repositories` only specifies **how to find requested plugins**.

## 5. Why Do External Plugins Need a "Plugin Marker Artifact"?

The plugins DSL accepts requests of the form:

```groovy
plugins {
    id 'com.gradleup.shadow' version '8.3.4'
}
```

The request above specifies a **plugin ID + version**, not the implementation JAR coordinates. Gradle needs a way to map from the ID/version to the module containing the plugin implementation. For standard published plugins, it looks for a **plugin marker artifact**, typically with the coordinates:

```text
<plugin-id>:<plugin-id>.gradle.plugin:<version>
```

For the example:

```text
com.gradleup.shadow:com.gradleup.shadow.gradle.plugin:8.3.4
```

The marker points to the implementation module; Gradle then downloads the plugin and its required dependencies from the configured repositories. The Gradle Plugin Development Plugin (`java-gradle-plugin`) and plugin publishing typically handle generating the marker during standard plugin publishing.

Therefore, a Maven repository containing an implementation JAR **may not work with `plugins { id ... }`** if it lacks the corresponding marker or a special resolution rule.

### When a Private Repository Lacks a Plugin Marker

In settings, you can configure a **plugin resolution strategy** to override the default mapping:

```groovy
// settings.gradle — illustrative; internal artifact must actually exist.
pluginManagement {
    repositories {
        maven {
            url = uri('https://plugins.example.invalid/maven')
        }
        gradlePluginPortal()
    }
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == 'com.example.build-quality') {
                useModule('com.example.build:quality-plugin:1.2.0')
            }
        }
    }
}
```

This is an **illustrative configuration snippet**; `com.example.build:quality-plugin:1.2.0` and the `.invalid` URL are not real artifacts. If your organization publishes the implementation without publishing a marker, `useModule` tells Gradle which implementation module to use for that plugin ID. You must ensure the artifact contains the plugin class registered under that exact ID and exists in the plugin repository.

**Do not use `resolutionStrategy.eachPlugin` as an arbitrary workaround** whenever a plugin is missing: first verify the exact plugin ID/version, whether the repository has a marker, access permissions, and how the plugin was published.

## 6. Centralizing Plugin Versions in `pluginManagement.plugins {}`

Besides repositories, `pluginManagement` also supports declaring default versions for plugins within the same build:

**`settings.gradle`:**

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }

    plugins {
        id 'com.gradleup.shadow' version '8.3.4'
    }
}
```

**`build.gradle`:**

```groovy
plugins {
    id 'java'
    id 'com.gradleup.shadow'
}
```

When versions are managed in settings, projects can request a plugin by ID without repeating the version. You still must declare the plugin in the project to apply it. If the build uses a version catalog for plugin aliases, understand that it is a **mechanism for organizing plugin versions/requests**, distinct from the repository list; plugin aliases must still be resolved through the corresponding plugin repository system.

Distinguish between:

- `pluginManagement.plugins`: **default versions** for plugin requests.
- `pluginManagement.repositories`: **where to download plugins**.
- `plugins {}` in a project: **the plugins actually requested/applied**.
- `dependencies {}`: **libraries for source/tasks**, not used to directly apply plugins.

If multiple modules share Shadow, Spring Boot, or a code quality plugin, managing versions in one place helps prevent version drift across modules. You should still know which version a module gets if it specifies an explicit version or receives a plugin through another mechanism.

## 7. Settings-Level Dependency Repositories: `dependencyResolutionManagement`

This is often confused with `pluginManagement`:

```groovy
// settings.gradle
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

rootProject.name = 'centralized-repos'
```

Two **parallel** blocks:

1. `pluginManagement.repositories` locates external plugins requested by `plugins {}`.
2. `dependencyResolutionManagement.repositories` provides repositories for `dependencies { implementation ... }` across projects.

A project can omit `repositories {}` in `build.gradle` and still resolve Guava when settings provides `mavenCentral()`.

### `repositoriesMode`: Who Decides a Project's Repositories?

Gradle has three modes (applying to **project dependency repositories**, not `pluginManagement.repositories`):

| Mode | Effect When a Project or Plugin Declares a Repository | When Appropriate |
| --- | --- | --- |
| `RepositoriesMode.PREFER_PROJECT` | **Default:** project-declared repositories take precedence over the settings list; may cause settings repositories to be ignored for that project. | Projects where modules need to choose their own repos, or gradual migration. |
| `RepositoriesMode.PREFER_SETTINGS` | Settings repositories take precedence; repositories declared by a project/plugin are ignored and Gradle emits a warning. | Want centralized policy without immediately breaking the build with an error. |
| `RepositoriesMode.FAIL_ON_PROJECT_REPOS` | If a project or plugin declares a project-level repository, the build **fails with an error**. | CI/enterprises requiring only approved repositories from settings. |

Groovy DSL configuration:

```groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}
```

Kotlin DSL:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

**Practical consequence:** if settings sets `FAIL_ON_PROJECT_REPOS`, do not also add:

```groovy
// build.gradle — will conflict with FAIL_ON_PROJECT_REPOS
repositories {
    mavenCentral()
}
```

Even if it is the **same `mavenCentral()`**, an error can still occur because the mode forbids **project-level declarations**, not just different URLs. If a plugin adds a repository on its own, this mode can also fail the build; in that case, adjust the plugin configuration or revise the policy in a controlled way.

`pluginManagement.repositories` **does not have a comparable `repositoriesMode`**. Plugin repositories for the plugins DSL are decided in settings, not by individual subprojects adding `plugins.repositories`.

## 8. Repository Order and Artifact Selection Rules

Suppose a project has two repositories:

```groovy
repositories {
    maven {
        url = uri('https://repo.example.invalid/releases')
    }
    mavenCentral()
}
```

This example explains ordering; internal URLs should be replaced with real endpoints if used in a project.

Gradle **inspects repositories in declared order** when searching for a module/metadata. If a module has metadata in one repository, Gradle generally continues fetching the module's artifacts from **that same repository**, rather than automatically mixing a POM from repo A with a JAR of the same coordinates from repo B. This is commonly referred to as **repository stickiness**.

Consequences:

- The first repository can dominate overlapping coordinates when it contains matching metadata.
- If the first repository returns metadata for a module but is missing the JAR, Gradle may fail at that repository instead of silently pulling the JAR from a later repository.
- A mirror serving stale data can cause different results across environments despite the same version.
- Placing `mavenLocal()` first can cause one machine to pick up a locally published artifact while CI uses the artifact on Maven Central.
- The **plugin** repository list has its own ordering; do not use `pluginManagement.repositories` order to infer resolution order for `implementation`.

The right mental model is: **order matters within each repository set**, but **there is no single shared precedence list** spanning `pluginManagement`, project repositories, and `buildscript.repositories`.

### Why Shouldn't You Add 10 Repositories "Just to Be Safe"?

Every added repository can:

- Increase network requests, latency, and dependency resolution risk.
- Cause conflicts when modules share the same coordinates across multiple locations.
- Expose additional unvetted supply-chain sources.
- Make 401/403 errors harder to diagnose when a private repository is queried unnecessarily.
- Trigger scenarios where metadata comes from one repository while the artifact is expected in another.

Only declare the repositories genuinely needed, following organizational policy and clear artifact scoping.

## 9. Complete Runnable Example: One External Plugin + One External Library

This example deliberately uses **two different repositories** to demonstrate that plugins and libraries have independent resolution lifecycles.

Prerequisites:

- JDK 17 and Gradle Wrapper 8.10.2 (or a Gradle version compatible with Java 17 and Shadow 8.3.4).
- Network access to **Gradle Plugin Portal** and **Maven Central**, unless the artifacts are already cached.
- Java 17 toolchain installed or available to Gradle.
- Create the following files.

```text
repositories-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
```

If the machine only has a system-wide Gradle installation, you can run `gradle wrapper --gradle-version 8.10.2` in the project root once to generate the Wrapper; commit the Wrapper files to version control. From then on, use `./gradlew` on Linux/macOS, or `gradlew.bat` on Windows. Do not swap Wrapper files to a random version when your team has pinned a version.

**`settings.gradle`:**

```groovy
// Plugin repositories: resolves external plugins in plugins {}.
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

// Project dependency repositories: resolves implementation/testImplementation.
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'repositories-lab'
```

**`build.gradle`:**

```groovy
plugins {
    id 'application'                          // Core Gradle plugin
    id 'com.gradleup.shadow' version '8.3.4'  // External plugin
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

// Do not add repositories here:
// settings.gradle uses FAIL_ON_PROJECT_REPOS.
dependencies {
    implementation 'com.google.guava:guava:33.2.1-jre'
}
```

**`src/main/java/demo/Main.java`:**

```java
package demo;

import com.google.common.base.Joiner;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String joined = Joiner.on(", ").join("plugin", "library");
        System.out.println("Repositories: " + joined);
    }
}
```

**Run from root:**

```bash
./gradlew --version
./gradlew -q run
```

When Gradle successfully downloads the plugin and dependency and runs with Java 17, the stdout line **printed by the Java application** is:

```text
Repositories: plugin, library
```

Path breakdown:

1. Gradle reads `settings.gradle`, configuring `pluginManagement.repositories` before resolving external plugins.
2. `com.gradleup.shadow:8.3.4` is located via **Gradle Plugin Portal** (using the plugin marker and implementation module).
3. `application` is a core plugin and needs no marker lookup on the Portal.
4. Gradle sees `dependencyResolutionManagement.repositories` using **Maven Central** for library dependencies.
5. `com.google.guava:guava:33.2.1-jre` and any required dependencies are resolved for the Java classpath.
6. The `run` task from the Application plugin runs `demo.Main`; `Joiner` comes from Guava.
7. The Shadow plugin provides additional packaging tasks, though **merely applying the plugin does not run the fat JAR task**.

You can inspect further:

```bash
./gradlew tasks --all
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency guava --configuration runtimeClasspath
./gradlew shadowJar
```

`dependencies` / `dependencyInsight` show the **project dependency graph**, not a complete list of plugin implementations downloaded by Gradle. `shadowJar` (provided by the Shadow plugin) is an example of a task that only exists after the external plugin is applied; you do not need to invoke it to prove Guava was resolved for `run`. Actual Shadow artifact names/paths depend on project configuration.

### Why Is This Example a Good Demonstration?

- If you **remove `mavenCentral()` from `dependencyResolutionManagement.repositories`** without another suitable library repository, the Shadow plugin may still resolve, but Guava will fail when Gradle needs the runtime/compile classpath.
- If you **omit `gradlePluginPortal()` from the declared plugin repositories** and have no alternative repository containing the Shadow plugin, applying Shadow will fail before any Java task runs; the project's Maven Central cannot rescue the plugin request.
- If you **add `repositories { mavenCentral() }` to `build.gradle`** with `FAIL_ON_PROJECT_REPOS` in settings, Gradle can report an error **even though the URL matches**.
- If you **remove the external plugin** from `plugins {}` while keeping `application`, the app can still run with Maven Central because the core plugin and Guava suffice for the example; at that point you are **no longer testing the plugin repository**.

Experiments with changes should only be run in the lab project; do not modify shared repositories without checking impact.

## 10. Kotlin DSL Equivalent of the Lab Project

If using `.kts`, **replace** the Groovy files in Section 9; do not keep both sets expecting them to merge.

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

rootProject.name = "repositories-lab"
```

**`build.gradle.kts`:**

```kotlin
plugins {
    application
    id("com.gradleup.shadow") version "8.3.4"
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

// Project dependencies still use the repositories in settings.
dependencies {
    implementation("com.google.guava:guava:33.2.1-jre")
}
```

The Java source `Main.java` remains unchanged. In a compatible environment, `./gradlew -q run` still prints `Repositories: plugin, library`.

Do not confuse:

- `id '...'` is **Groovy DSL**; `id("...")` is **Kotlin DSL**.
- `repositoriesMode = ...` is Groovy syntax; `repositoriesMode.set(...)` is Kotlin.
- `mainClass = 'demo.Main'` in Groovy DSL and `mainClass.set("demo.Main")` in Kotlin DSL both configure the application main class.
- Repository behavior **does not change** simply by switching DSLs.

## 11. Multi-Project: One Settings File Serving Multiple Projects

Example:

```text
team-build/
├── settings.gradle
├── build.gradle
├── core/build.gradle
└── app/build.gradle
```

**`settings.gradle`:**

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

rootProject.name = 'team-build'
include 'core', 'app'
```

Modules can declare:

```groovy
// core/build.gradle — illustrative snippet
plugins {
    id 'java-library'
}

dependencies {
    api 'com.google.guava:guava:33.2.1-jre'
}
```

```groovy
// app/build.gradle — illustrative snippet
plugins {
    id 'application'
}

dependencies {
    implementation project(':core')
}
```

Neither module file **needs to repeat `repositories {}`**. Maven Central is provided centrally; the core `java-library` and `application` plugins come from Gradle.

Note: the `app/build.gradle` snippet above has not declared `mainClass` or Java sources, so it is **not yet a complete runnable application**; it only illustrates repository policy and project dependencies. `implementation project(':core')` is a **project dependency**, not a module that needs to be downloaded from Maven Central; only external libraries like Guava require an external repository.

When adding an external plugin to `app`, the `pluginManagement.repositories` in **the build's settings** will be used. For an **included build** or another standalone build, each build has its own settings/repository rules unless an external sharing mechanism is used.

## 12. Android and the Google Repository: Declaring Both Scopes Properly

With the Android Gradle Plugin, many projects use:

```groovy
// settings.gradle — repository template, not yet sufficient to build Android.
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = 'android-example'
```

Here:

- `google()` in `pluginManagement.repositories` lets Gradle find required plugins/markers/modules from Google Maven, such as the Android Gradle Plugin.
- `google()` in `dependencyResolutionManagement.repositories` serves **Android/Google libraries** for the project.
- `mavenCentral()` serves many public Java/JVM libraries.
- `gradlePluginPortal()` serves many community plugins.
- Order and list contents should follow the **guidelines of the plugin/framework in use**, organizational mirror policy, and supply-chain model.

**Do not assume adding `google()` to only one block covers all Android plugins and libraries.** The two repository sets serve two different roles. This template only configures repositories; actually building Android also requires the right Android plugin version, SDK, and other settings.

## 13. Internal Maven Repositories: URLs, Authentication, and Not Exposing Passwords

An enterprise may have a private repository for internal build plugins and another for internal libraries. In that case, declare each in **the right scope**.

Illustrative **`settings.gradle`** example:

```groovy
pluginManagement {
    repositories {
        maven {
            name = 'companyPlugins'
            url = uri('https://repo.example.invalid/gradle-plugins')
            credentials(PasswordCredentials)
            content {
                includeGroup 'com.example.build'
            }
        }
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        maven {
            name = 'companyLibraries'
            url = uri('https://repo.example.invalid/maven-releases')
            credentials(PasswordCredentials)
            content {
                includeGroup 'com.example.lib'
            }
        }
        mavenCentral()
    }
}
```

This is an **enterprise simulation template**; the two `.invalid` URLs do not work and both groups are hypothetical. It illustrates:

- Plugins in group `com.example.build` are looked up via **companyPlugins** (or other plugin repositories per policy).
- Libraries in group `com.example.lib` are looked up via **companyLibraries**.
- Each Maven repository has a distinct name for managing credentials.
- `content { includeGroup ... }` reduces unnecessary queries for modules to a repository. **Content filters generally do not guarantee exclusivity**: to forbid internal modules from being resolved from public repositories, see `exclusiveContent`.
- Repositories configured in `pluginManagement` do not "carry over" into `dependencyResolutionManagement` or vice versa.

### How Can Gradle Receive Credentials?

With a named repository and `credentials(PasswordCredentials)`, Gradle supports resolving credentials by repository name via corresponding Gradle properties, such as:

```text
companyPluginsUsername
companyPluginsPassword
companyLibrariesUsername
companyLibrariesPassword
```

Store real values in your **CI secrets mechanism** or a protected User Home `gradle.properties` file; **never commit tokens/passwords** to the repository. Never put secrets in sample articles, logs, screenshots, or `./gradlew properties` output. Using automatic property keys derived from the repository name must match the credential type and the Gradle version in use.

Another approach is using the Provider API:

```groovy
// Maven repository snippet with credentials.
// repoUser and repoPassword must be placed in a secure source.
maven {
    url = uri('https://repo.example.invalid/maven')
    credentials {
        username = providers.gradleProperty('repoUser').orNull
        password = providers.gradleProperty('repoPassword').orNull
    }
}
```

This is a **snippet**, not a full settings file, and the URL does not exist. If credentials are not provided, Gradle may fail or the server may return 401. Do not "fix" it by hardcoding passwords.

**Prefer HTTPS.** Modern Gradle versions reject insecure HTTP by default unless explicitly opted in; insecure HTTP is not the approach to use with repository credentials.

## 14. Repository Filters and `exclusiveContent`: Preventing Accidental Artifact Resolution

Sometimes an internal module named `com.example.lib:payment-sdk` exists in the organization's repository, while an artifact with the same coordinates might be uploaded to a public repository. Simply placing the private repo first in the list may **not be enough for security policy** if metadata is absent or mirrors change.

Gradle supports filtering artifact scope using `content` and configuring **exclusive content** to specify that a set of modules can only come from a designated source.

**Illustrative settings example:**

```groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'internalArtifacts'
                    url = uri('https://repo.example.invalid/internal')
                    credentials(PasswordCredentials)
                }
            }
            filter {
                includeGroup 'com.example.internal'
            }
        }

        mavenCentral()
    }
}
```

This rule states that modules in the **`com.example.internal`** group are resolved **exclusively from `internalArtifacts`**, without falling back to Maven Central. If the internal repo is missing a required artifact, the build failing is the intended policy behavior: do not automatically "rescue" it from a public repository.

Distinguish:

- `content { includeGroup 'com.example.internal' }` on a repository: only says this repository is interested in that group.
- `exclusiveContent`: enforces the rule that **modules in that group must not be searched in other repositories** within the configuration scope.

For groups with subgroups like `com.example.internal.tools`, consider `includeGroupAndSubgroups` according to your Gradle API version, rather than assuming `includeGroup` automatically matches every branch.

Advanced note: `exclusiveContent` in `pluginManagement` has a special interaction with adding repositories to `buildscript.repositories`; Gradle documentation warns that this can prevent the build from adding buildscript repositories. Use it only after understanding all plugin/buildscript classpath sources in the project.

## 15. `buildscript.repositories {}`: Legacy Case, Not Project Repositories

Before the plugins DSL became standard, external plugins were commonly added to the buildscript classpath and applied via `apply plugin`.

Example of **legacy syntax**—do not use simultaneously with the same plugin in `plugins {}`:

```groovy
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath 'com.gradleup.shadow:com.gradleup.shadow.gradle.plugin:8.3.4'
    }
}

apply plugin: 'com.gradleup.shadow'
```

Here:

- `buildscript.repositories` resolves **dependencies for the build script's classpath**.
- `buildscript.dependencies.classpath` specifies the module loaded onto that classpath.
- `apply plugin:` applies the plugin from that classpath.
- This is **not** the `plugins { id ... version ... }` mechanism that uses `pluginManagement.repositories`.
- Project-level `repositories {}` remains the separate repository list for `implementation`.
- `dependencyResolutionManagement.repositories` in settings still controls project dependency repositories per the selected mode; it does not automatically become the buildscript classpath repo.

**Recommendation:** prefer `plugins {}` and `pluginManagement.repositories` for modern plugins. When legacy syntax must be kept for older plugins, keep the two systems separate so you do not try to "fix Plugin Portal errors" in the wrong place.

## 16. `publishing.repositories {}` and Dependency Download Repositories Are Opposite Directions

When developing an internal library, you may need to **publish** it to a Maven repository:

```groovy
// Snippet — requires the maven-publish plugin and appropriate publications.
publishing {
    repositories {
        maven {
            url = uri(layout.buildDirectory.dir('local-maven-repo'))
        }
    }
}
```

This is an **artifact write destination**, not a repository Gradle automatically uses to find Guava or plugins for this build. For a **consumer** to read the published artifact, the consumer must declare the corresponding repository in `dependencyResolutionManagement.repositories` or project `repositories` depending on policy.

Do not edit `publishing.repositories` when the error is `Could not find com.example:my-lib:1.0` in a compiling project. You need to inspect the consumer's **resolution** configuration, artifact coordinates, and published metadata.

## 17. Using Plugins Developed Inside the Build: `includeBuild`

Not every plugin needs to be downloaded from a remote repository. If a project has dedicated build logic containing **properly declared plugins**, settings can include it in plugin resolution:

```groovy
// settings.gradle — snippet; requires a valid build-logic build.
pluginManagement {
    includeBuild('build-logic')

    repositories {
        gradlePluginPortal()
    }
}
```

Gradle can resolve plugins exposed by the `build-logic` included build without publishing markers to a public Maven repository, provided `build-logic` is properly configured to supply plugins.

**Do not confuse `includeBuild('build-logic')` with `include 'build-logic'`:** the former creates a composite/included build that provides build logic, while the latter declares a regular subproject. The two models have different scopes and lifecycles.

Configuring `pluginManagement.includeBuild` does not automatically supply Guava/JUnit to the project; project dependencies are still resolved by settings/project repositories.

## 18. Diagnosing "Plugin not found" in a Logical Order

Suppose the error looks like:

```text
Plugin [id: 'com.example.quality', version: '1.2.0'] was not found ...
```

First classify it: this is a **plugin resolution** error, not a Java source error or a Maven Central issue for `implementation`.

Check:

1. **Is the plugin ID correct?** A Gradle plugin ID differs from a JAR artifact name; for example, Shadow currently uses `com.gradleup.shadow`—do not mechanically guess from a Maven module name.
2. **Does the plugin version exist?** Check documentation or the Plugin Portal; do not arbitrarily add `latest.release` to mask the error.
3. **Is `pluginManagement.repositories` properly placed at the top of settings?** If custom repositories are listed, did you still declare `gradlePluginPortal()` if needed?
4. **Is the plugin hosted in another repository?** An internal plugin might live in a private Maven/Ivy repository or be supplied by an included build.
5. **Does the repository have the marker artifact?** If the marker is missing, configure `resolutionStrategy.eachPlugin { useModule(...) }` only when you know the actual implementation module.
6. **Do network and credentials work?** 401/403 indicates authentication/authorization issues, not proof that the plugin ID is wrong.
7. **Is there a mirror, proxy, firewall, or `--offline` policy?** Gradle may be unable to reach the repository even though coordinates are valid.
8. **Is the plugin compatible with the Gradle/JDK version in use?** An error where a plugin downloads but fails during application is a version/compatibility issue, different from "not found".

Useful commands:

```bash
./gradlew --version
./gradlew help --info
./gradlew help --stacktrace
./gradlew help --refresh-dependencies
```

`--info` helps observe the resolution process, `--stacktrace` points to the error path, and `--refresh-dependencies` asks Gradle to re-verify dependency/metadata state instead of relying solely on the current cache. **Do not overuse** `--refresh-dependencies` in CI unnecessarily; it will not fix wrong coordinates, repositories, or credentials.

If in the lab project from Section 9 you remove `gradlePluginPortal()` and leave the plugin repository list empty or lacking Shadow, Gradle will fail before running `Main.java`. That case is fixed in **`pluginManagement.repositories`**, not by adding Maven Central to `build.gradle`.

## 19. Diagnosing "Could not find group:name:version"

Example error:

```text
Could not find com.google.guava:guava:33.2.1-jre.
```

First check whether it comes from **project dependency resolution** (such as compile/runtime classpath) or from a plugin/buildscript classpath. If it is a project dependency:

1. Verify the `group:name:version` coordinates are right; do not confuse a plugin ID with a library GAV.
2. If using `dependencyResolutionManagement`, check **settings.repositories** and `repositoriesMode`.
3. If using project `repositories {}`, check whether it is permitted under the active mode.
4. Verify Maven Central/Google/private repo actually hosts the artifact; not every module exists in every repository.
5. With multiple repositories, check ordering and missing metadata/artifacts in earlier repositories.
6. If using `content` or `exclusiveContent`, confirm the filter allows that group/module in the intended repository.
7. Check credentials (401/403), DNS, proxy, SSL certificates, `--offline`, and cache.
8. If a module only fails in CI, inspect env vars, User Home, init scripts, and proxies/mirrors; do not assume personal laptops and CI runners share the same repo policy.

In a Java/JVM project:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency guava --configuration runtimeClasspath
```

These commands show the graph/resolution state for a specific configuration, **they do not fix** a missing repository. If Gradle cannot resolve, these commands themselves may fail and indicate the affected module/repository.

### Error and Remediation Table

| Symptom | Scope to Check | Action |
| --- | --- | --- |
| `Plugin ... was not found` | `pluginManagement.repositories`, marker, plugin ID/version | Add the right plugin repository, fix ID/version, marker, or justified resolution rule. |
| `Could not find ...` in `compileClasspath` | Project repositories / `dependencyResolutionManagement` | Add the right library source and verify group/version. |
| `RepositoriesMode.FAIL_ON_PROJECT_REPOS` reports error | Project/plugin declaring repo against policy | Remove/move repo declaration to settings or intentionally fix plugin/policy. |
| `401 Unauthorized` | Credentials for the corresponding repository | Check token/user/password, repo name, secret injection; never print secrets. |
| `403 Forbidden` | Repository access permissions, URL, group/path | Confirm permissions and repository endpoint; distinct from missing artifact. |
| `Could not GET... PKIX path building failed` | TLS/truststore/certificate | Inspect proxy/corporate certificates; do not disable TLS checks as a workaround. |
| Gradle uses a stale artifact from another repo | Order, cache, repo stickiness, `mavenLocal` | Check source and metadata; clean up configuration rather than blindly wiping cache. |
| `mavenCentral()` declared, yet external plugin fails | Repository placed in wrong scope | Check `pluginManagement.repositories`, not just project repositories. |
| `buildscript classpath` missing artifact | `buildscript.repositories` | Check the dedicated buildscript repository and legacy apply mechanism. |
| Publish succeeds, but consumer cannot read it | `publishing.repositories` differs from consumer resolution | Check consumer repositories, coordinates/module metadata, and read permissions. |

## 20. Mistakes That Make Builds Non-Reproducible or Insecure

### Mistake 1 — Only Adding `gradlePluginPortal()` in Project Repositories

```groovy
repositories {
    gradlePluginPortal()
}
```

This is a **project dependencies** repository; it is not the `pluginManagement` configuration for the plugins DSL. It also does not clearly express why Java libraries should come from the Plugin Portal instead of Maven Central. Place repositories in their proper scope.

### Mistake 2 — Only Adding `mavenCentral()` in `pluginManagement.repositories`

```groovy
pluginManagement {
    repositories {
        mavenCentral()
    }
}
```

This points the **plugin repository** to Maven Central; it does **not** set Maven Central for `implementation`. External plugins on the Plugin Portal may also not be found if Maven Central lacks the necessary markers. If you want both, declare them in both namespaces.

### Mistake 3 — Assuming Settings Always Overrides the Project

When `dependencyResolutionManagement.repositories` exists without setting a mode, **the default is `PREFER_PROJECT`**. A module adding its own repository can cause settings repositories to be bypassed unexpectedly. If enforcement is required, use `FAIL_ON_PROJECT_REPOS` deliberately and audit plugins across the build.

### Mistake 4 — Adding `mavenLocal()` So Everything "Works on My Machine"

Local artifacts may be outdated versions or have contents that differ from true releases. CI usually lacks that local artifact, so failures return. For shared builds, rely on managed sources with trustworthy versions/metadata; `mavenLocal()` should only be used for controlled development workflows.

### Mistake 5 — Putting Credentials Directly in `settings.gradle`

```groovy
// Do not use this approach: illustrative anti-pattern.
credentials {
    username = 'actual-user'
    password = 'plaintext-password'
}
```

Do not commit plaintext passwords. Use Gradle properties in a secure location or CI secrets; do not log Provider values containing tokens. If a repository requires HTTPS, do not downgrade the protocol to "bypass" TLS errors.

### Mistake 6 — Overlapping Modules in Private/Public Repos Without Clear Rules

Simply placing the internal repo first is not a guarantee that the internal repo is the **sole source** for a module. Use `exclusiveContent` when supply-chain constraints or audit requirements apply.

### Mistake 7 — Confusing Plugins with Java Source Dependencies

```groovy
plugins {
    id 'java'
}
dependencies {
    implementation 'com.google.guava:guava:33.2.1-jre'
}
```

Guava is added to the Java classpath under the `implementation` configuration. It does not provide Gradle tasks like a plugin. Conversely, Shadow is a build plugin, not a library that Java source code imports directly to use `Joiner`.

### Mistake 8 — Relying on Cache to Mask a Missing Repository

A command may succeed when files are already in the Gradle dependency cache and fail on clean CI. Verify in a clean environment when needed, especially before releases. **Do not wipe the entire cache as a knee-jerk reaction**; identify the exact missing repository, version, marker, and source.

### Mistake 9 — Using `--offline` and Concluding the Server Lacks the Artifact

`--offline` forbids Gradle from accessing the network to resolve new artifacts. If a version is not cached, the command may fail even though the server has the artifact. Separate **offline/cache** issues from **coordinate/repository** issues by testing with network access and proper permissions.

### Mistake 10 — Editing `publishing.repositories` to Fix a Compiler Dependency Error

These are two opposite data directions: publishing is for **writing**, while project repositories are for **reading**. Check which task/plugin the error message points to and fix the right place.

## 21. Workflow for Rolling Out a Repository Policy for a Team Project

A practical strategy:

1. **Inventory all artifact sources actually used**: Maven Central, Google Maven, Gradle Plugin Portal, internal repos, and mirrors.
2. **Separate the plugin and library layers**: declare `pluginManagement.repositories` for plugins, `dependencyResolutionManagement.repositories` for project dependencies.
3. **Place `pluginManagement` at the top of settings**: ensure it takes effect during plugin resolution.
4. **Choose `repositoriesMode` intentionally**: `PREFER_PROJECT` during transition, `PREFER_SETTINGS` to warn/ignore project repos, or `FAIL_ON_PROJECT_REPOS` to enforce uniformity.
5. **Set appropriate order and filters**: query internal repos only for appropriate module groups; use `exclusiveContent` if fallback to public repos must be forbidden.
6. **Protect credentials**: never store secrets in the repo; use a CI secret store or securely managed Gradle User Home.
7. **Lock critical versions**: use version catalogs / `pluginManagement.plugins` / dependency constraints or locking as appropriate; avoid `+` or dynamic releases in environments requiring reproducibility.
8. **Test on a clean build**: run `./gradlew help` to test plugins, `./gradlew compileJava` or `./gradlew test` for libraries, and `./gradlew dependencies` for the dependency graph.
9. **Run on CI with the official repository configuration**: verify proxies/mirrors/CA certificates before rolling out policy changes.
10. **Document decisions**: why each repository was chosen, its role, and where credentials are managed, so newcomers do not add unapproved repos just because a build failed once.

An appropriate policy should be **easy to audit, have fewer sources, have no hidden differences between modules, and not depend on local files on one developer's machine**.

## 22. Self-Check Exercises with Answers

**Q1.** `plugins { id 'com.gradleup.shadow' version '8.3.4' }` cannot find the plugin. Is simply adding `mavenCentral()` to `build.gradle -> repositories` enough?

**Answer:** No. For the plugins DSL, check `pluginManagement.repositories` in settings, plugin ID/version, marker/implementation, and plugin repository access permissions.

**Q2.** `implementation 'com.google.guava:guava:33.2.1-jre'` fails to resolve. Is simply adding `gradlePluginPortal()` in `pluginManagement` enough?

**Answer:** No. Project dependencies require a repository from Project `repositories` or `dependencyResolutionManagement.repositories`, such as Maven Central.

**Q3.** With `repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS`, can a module add `repositories { mavenCentral() }` even though settings already has the exact same Maven Central?

**Answer:** No. The policy forbids project-level repository declarations, even when the URL matches; keep the declaration in settings.

**Q4.** Does the core Gradle `java` plugin need to download a plugin marker from the Plugin Portal?

**Answer:** No. Core plugins are provided within the Gradle distribution.

**Q5.** The plugins DSL uses plugin ID/version. If a private Maven repo only contains the implementation JAR without a plugin marker, what should you check?

**Answer:** Check the marker publishing process. If custom mapping is required, consider `pluginManagement.resolutionStrategy.eachPlugin { useModule(...) }` and verify the implementation module actually contains that plugin ID.

**Q6.** Settings has `dependencyResolutionManagement.repositories { mavenCentral() }` without a mode configured. Can a project adding its own repository override the settings list?

**Answer:** Yes. The default is `PREFER_PROJECT`; set an explicit mode if you want to enforce the policy.

**Q7.** Which repository is used for libraries on the **legacy buildscript** classpath when configuring `buildscript { dependencies { classpath(...) } }`?

**Answer:** `buildscript.repositories`, not automatically `pluginManagement.repositories` or project `repositories`.

**Q8.** Does repository order in `pluginManagement` automatically decide which repository supplies `implementation`?

**Answer:** No. Plugins and project libraries have separate repository sets; order applies within each set.

**Q9.** Why can metadata in an earlier repository prevent Gradle from downloading the artifact of the same coordinates from a later repository?

**Answer:** Gradle maintains consistency between a module's metadata and artifact source (repository stickiness), so it does not arbitrarily mix files from different repositories once a module has been bound to a source.

**Q10.** To guarantee `com.example.internal` is only fetched from an internal repository and never falls back to Maven Central, is `content { includeGroup ... }` alone sufficient?

**Answer:** Not necessarily. `exclusiveContent` is the stronger option to constrain modules in a group to resolve only from designated repositories.

**Q11.** Can `publishing.repositories` fix `Could not find ...` in a consumer project?

**Answer:** Not directly. Publishing is an upload destination; the consumer needs to configure a repository to read the same published artifact coordinates.

**Q12.** Why can a build succeed on a personal machine but fail on clean CI even with identical settings?

**Answer:** Differences in cache, `mavenLocal()`, mirrors/proxies, credentials, env vars, and access permissions; verify the actual cause rather than assuming the fault lies in the plugin ID.

**Q13.** A build has `pluginManagement.repositories { mavenCentral(); gradlePluginPortal() }`. Does that guarantee the first plugin is always fetched from Maven Central?

**Answer:** No. Gradle searches in order, but the module/marker must actually exist in that repository; otherwise, Gradle checks the next source per resolution/cache policy.

**Q14.** Which block helps change the default version of a plugin across multiple modules without editing every file?

**Answer:** `pluginManagement.plugins` in settings, or another centralized version management mechanism like a version catalog. This is a version policy, independent of the repository list.

**Q15.** In the runnable Java 17 example in Section 9, where does the Shadow plugin come from and where does Guava come from?

**Answer:** The Shadow plugin is resolved via Gradle Plugin Portal in `pluginManagement.repositories`; Guava is resolved via Maven Central in `dependencyResolutionManagement.repositories`.

## 23. References

- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): differences between plugin repositories and project dependency repositories.
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): Maven Central, Google Maven, Maven/Ivy, and custom repositories.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `pluginManagement`, `plugins {}`, plugin markers, version management, `resolutionStrategy.eachPlugin`.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement`, `PREFER_PROJECT`, `PREFER_SETTINGS`, `FAIL_ON_PROJECT_REPOS`.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): content filters, `exclusiveContent`, security recommendations, and internal repository policies.
- [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): authentication, credentials, HTTP(S), and related Gradle properties.
- [Gradle Plugin Portal — Shadow 8.3.4](https://plugins.gradle.org/plugin/com.gradleup.shadow/8.3.4): public plugin ID/version used in the practical example.
- [Gradle — Dependency Management Basics](https://docs.gradle.org/current/userguide/dependency_management_basics.html): declaring and diagnosing project dependencies.

**Key takeaway:** `pluginManagement.repositories` answers **"Where does Gradle download plugins in `plugins {}` from?"**; `dependencyResolutionManagement.repositories` or project `repositories {}` answers **"Where does Gradle download libraries in `dependencies {}` from?"**. `buildscript.repositories` serves the legacy buildscript classpath, while `publishing.repositories` is the artifact publishing destination. Properly distinguishing **repository scope, lookup order, and access policies** is the key to reproducible, easy-to-debug, and secure Gradle builds.
