# Diagnosing Plugin Not Found, Classpath Conflicts, and Version Mismatches in Gradle

## 1. Why Do Plugin Errors Often Appear Before Java Compilation Even Starts?

A plugin is a component that extends **the Gradle build itself**: it can create tasks, configurations, extensions, and project processing rules. Before executing `compileJava` or `test`, Gradle must evaluate settings/build scripts, **resolve plugin requests**, place plugin code onto the appropriate classpath, and **apply the plugins**.

Therefore, an error in the `plugins { ... }` block can cause the build to fail even when running `./gradlew help`, despite completely valid Java code.

Three categories of errors to distinguish:

1. **Plugin not found (not found / unknown plugin):** Gradle cannot identify the plugin ID/version or cannot download the plugin marker/implementation from configured sources.
2. **Plugin classpath conflict:** the plugin has already been brought onto the classpath via another path, yet the build requests an incompatible version or Gradle cannot verify the existing version; conflicts may also occur among libraries used by plugins.
3. **Version/compatibility mismatch:** the plugin exists and downloads, yet the plugin version, Gradle Wrapper version, JVM running Gradle, plugin API, or runtime environment are incompatible.

These errors **do not mean** an application Java dependency is missing. Adding `implementation("...")` to the app's dependencies will not fix Gradle's failure to load a plugin declared in `plugins`.

Diagnostic model:

```text
settings.gradle(.kts)
    |
    +--> pluginManagement.repositories / resolutionStrategy / includeBuild
    |
    v
plugins { id("...") version "..." }
    |
    +-- 1. Are the plugin ID and source recognized?
    |       No -> plugin not found / missing version / marker error
    |
    +-- 2. Can the artifact and classpath be resolved?
    |       No -> network, credentials, artifact, version conflict error
    |
    +-- 3. Can the plugin be applied to the right target?
    |       No -> Gradle API/JVM/extension/plugin type compatibility error
    |
    v
Project model: tasks, configurations, extensions
    |
    v
compileJava / test / run / other tasks
```

This diagram describes a diagnostic approach; not every Gradle version prints these exact log lines. In practice, read the **first meaningful error**, the `What went wrong` section, and `Caused by` in the stacktrace.

## 2. Distinguishing Gradle Plugins from Java Libraries

| Characteristic | Plugin Used in Build | Application Library |
| --- | --- | --- |
| Purpose | Extends Gradle build logic | Provides classes/APIs for Java code |
| Examples | `application`, `java-library`, `io.github.ben-manes.versions` | `org.apache.commons:commons-lang3:3.14.0` |
| Modern declaration | `plugins { id("...") version "..." }` | `dependencies { implementation("...") }` |
| Typical sources | `pluginManagement.repositories` and included plugin builds | `dependencyResolutionManagement.repositories` or `repositories` |
| When failures occur | During settings/build configuration, before tasks | When configuration needing the dependency resolves or tasks run |
| Version syntax | Plugin ID + version (for external plugins needing a version) | Group + artifact + version or version constraint |
| Use `dependencyInsight`? | Not the primary tool for resolving plugin requests | Very useful for the app's dependency graph |
| Use `buildEnvironment`? | Inspects the buildscript classpath, especially with legacy plugin application | Does not replace `dependencies --configuration ...` |

These two statements are different:

```kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.67.0"
}
```

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

The first block requests a **plugin to run the build**. The second block requests a **library on the Java classpath**. They may use completely different repositories.

### 2.1. Core Plugins Do Not Need Downloading from the Plugin Portal

Built-in Gradle plugins such as `java`, `java-library`, `application`, and `base` can be applied directly:

```kotlin
plugins {
    application
}
```

Or:

```kotlin
plugins {
    id("java")
}
```

**Do not attach arbitrary versions to core plugins.** For example, `id("java") version "1.0"` is semantically invalid: core plugins ship with the Gradle distribution and do not have independent versions on the Plugin Portal.

If `application { ... }` or `implementation(...)` reports missing, confirm the project applied the plugin that creates the corresponding extension/configuration instead of hastily adding Maven repositories.

## 3. Plugin ID, Version, Marker Artifact, and Implementation Artifact

In the `plugins` DSL:

```kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.67.0"
}
```

Gradle receives a **plugin ID** and **plugin version**, rather than the Maven coordinates of the executable JAR directly. For external plugins published via standard conventions, it looks up a **plugin marker artifact**. By Maven convention, the marker has the form:

```text
group    = <plugin-id>
artifact = <plugin-id>.gradle.plugin
version  = <plugin-version>
```

For the example above:

```text
io.github.ben-manes.versions:
io.github.ben-manes.versions.gradle.plugin:
0.67.0
```

The marker is normally metadata/POM pointing to the plugin's implementation artifact and its accompanying dependencies; **the marker is not necessarily the JAR containing the plugin classes**.

Practical points:

- A plugin repository must serve **both the marker and the implementation artifact**, or the build must supply an appropriate mapping via `pluginManagement.resolutionStrategy`.
- A Maven repository holding only the implementation JAR **without a matching marker for the plugin ID/version** can cause `plugins` to report the plugin as not found.
- If the marker is found yet the implementation artifact/transitive dependencies are missing or fail to download, the error occurs during classpath resolution.
- A Java package name and a Maven group looking similar **does not mean** they share the exact same coordinates.

Do not blindly guess Maven coordinates from a plugin ID and add `implementation(...)` to the application. Those are two separate classpaths serving two different purposes.

### 3.1. Valid Plugin Request, Missing Marker

Suppose a company repository publishes the plugin implementation `com.acme.gradle:build-rules-plugin:1.2.3`, but has not published a marker for ID `com.acme.build.rules`. A **controlled** solution is mapping the plugin ID to the artifact:

```kotlin
// settings.gradle.kts: standalone example; URL/coordinates are hypothetical.
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
        gradlePluginPortal()
    }
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "com.acme.build.rules") {
                useModule("com.acme.gradle:build-rules-plugin:1.2.3")
            }
        }
    }
}
```

The snippet above **will not run standalone if the hypothetical repository does not exist**. It illustrates where to fix missing markers; the target artifact must still contain a valid plugin descriptor/implementation, the server must grant access, and the plugin must be compatible with your Gradle version.

Do not treat `useModule` as "bypassing security": it only changes the ID-to-artifact mapping rule, without verifying that artifact contents are trustworthy.

## 4. Two Repository Sets Commonly Confused

Gradle separates **plugin resolution** from **application dependency resolution**.

**Purpose-built `settings.gradle.kts`:**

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

rootProject.name = "plugin-diagnostic-lab"
include("app")
```

- `pluginManagement.repositories`: where Gradle finds external plugins for the `plugins` block. Plugin Portal is a common source; Google Maven or internal repositories can be added if plugins require them.
- `dependencyResolutionManagement.repositories`: where Gradle finds ordinary project dependencies, such as commons-lang3.
- `publishing.repositories`: where artifacts are **pushed** during publishing; does not become a plugin repository for downloading dependencies.
- `buildscript.repositories`: repository for the buildscript classpath under legacy plugin application; differs from the modern `plugins` flow.

**Very common mistake:** adding `mavenCentral()` into `app/build.gradle.kts` `repositories` and expecting a `Plugin not found` error to disappear. If the plugin is resolved via `plugins`, check `pluginManagement` and marker/implementation artifacts.

### 4.1. Is the Gradle Plugin Portal the Same as Maven Central?

No. The Plugin Portal is a service/repository serving plugin markers and related artifacts. Maven Central is a popular repository for JVM libraries. Even for a single plugin, the implementation artifact may reside elsewhere than the marker, so resolution may require multiple appropriate repositories.

When Android plugins require Google Maven, a common configuration in Android builds is:

```kotlin
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
```

This is an **illustrative configuration for Android builds**, not required for the pure Java project in Section 9. Only add repositories you actually trust/need and comply with organizational policy.

### 4.2. Repository Ordering and Policy Matter

When multiple plugin repositories are declared, order, reachability, and markers/implementations determine resolution. Do not put an unfamiliar repository at the top just to "see if the error goes away"; Gradle plugins execute code with build permissions, so plugin sources must be carefully vetted.

For internal repositories, verify:

1. Repository URL, HTTPS/TLS, and proxy settings.
2. Read permissions for both marker artifacts and implementation artifacts.
3. If the repo is a proxy, upstream Gradle Plugin Portal/Maven must be configured properly.
4. Marker publication policies when authoring plugins with `java-gradle-plugin`.
5. Authentication via secrets/CI environment, never committing tokens to Git.

## 5. Plugin "not found" Errors: Classify Before Fixing

Common messages (wording can vary by Gradle version):

```text
Plugin [id: 'com.example.missing', version: '1.0.0']
was not found in any of the following sources
```

Or:

```text
Plugin [id: 'io.github.ben-manes.versions']
was not found ...
Plugin Repositories (plugin dependency must include a version number...)
```

Possible causes differ:

| Cause | Symptom | Resolution |
| --- | --- | --- |
| Typo in plugin ID | Plugin Portal or plugin docs show a different ID | Verify exact ID and plugin namespace |
| Omitted external plugin version | ID request lacks a version and has no default in `pluginManagement`/classpath | Declare the version once in the proper place |
| Version not published | Plugin ID is right, yet marker/version not found | Choose a real, published, compatible version |
| Wrong plugin repository | Only Maven Central is in project repositories | Fix `pluginManagement.repositories` |
| Repo lacks plugin marker | Implementation JAR exists, missing ID/version marker | Publish marker or add valid `useModule` mapping |
| Plugin lives in un-included build | Convention plugin ID not recognized | Add `pluginManagement.includeBuild("build-logic")` in settings |
| Proxy/TLS/401/403 error | Cannot fetch metadata/artifacts | Check network, certificates, and permissions |
| Using `--offline` with empty cache | Gradle lacks complete marker/implementation in cache | Run online legitimately or populate cache |
| Wrong plugin context | Settings plugin applied to project or vice versa | Use matching target/settings/project |

**Inspection order:** read plugin ID + version in the message → verify whether the ID/version actually exists → check actual plugin repositories → check network/credentials/cache → only then suspect a bug in plugin code.

### 5.1. Where Can a Plugin Version Come From?

For external plugins, the version can be placed on the request itself:

```kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.67.0"
}
```

Or set as a default in `pluginManagement`:

```kotlin
// settings.gradle.kts: alternative configuration to the above.
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
    plugins {
        id("io.github.ben-manes.versions") version "0.67.0"
    }
}
```

Once a default is declared in `pluginManagement`, the project can request the ID without a version:

```kotlin
plugins {
    id("io.github.ben-manes.versions")
}
```

These are **two different alternatives**, not three snippets to paste simultaneously. Choose one owner for the version so one module does not ask for `0.67.0` while another asks for `0.65.0`.

### 5.2. Aliases in Version Catalogs Also Create Plugin Requests

TOML:

```toml
[plugins]
versions = { id = "io.github.ben-manes.versions", version = "0.67.0" }
```

In a project:

```kotlin
plugins {
    alias(libs.plugins.versions)
}
```

Catalogs keep names/versions consistent, yet **do not download plugins themselves** and do not replace plugin repository configuration. On error, inspect the **actual ID/version the alias points to**, not just the `versions` alias name.

## 6. Plugin Classpath Conflicts: "already on the classpath with a different version"

A classic error when multiple modules or build logic try to declare separate plugin versions:

```text
The request for this plugin could not be satisfied because
the plugin is already on the classpath with a different version
```

The message may state the existing version, or in another situation:

```text
The plugin is already on the classpath with an unknown version,
so compatibility cannot be checked
```

Neither form means the Java application has two versions of commons-lang3. This is an issue with plugins loaded onto the **build/plugin classpath**, before constructing the Java app's runtime classpath.

### 6.1. Scenario Where Root Declared a Version

**Root `build.gradle.kts`:**

```kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.67.0" apply false
}
```

**Child `app/build.gradle.kts` — intentionally wrong example:**

```kotlin
plugins {
    application
    id("io.github.ben-manes.versions") version "0.65.0"
}
```

Root already placed plugin version `0.67.0` onto the shared classpath via `apply false`, yet child asks for version `0.65.0`. Gradle rejects it during plugin request resolution because **the plugin is already on the classpath with a different version**.

**Child `app/build.gradle.kts` — proper approach:**

```kotlin
plugins {
    application
    id("io.github.ben-manes.versions")
}
```

The version is owned at root; the child only requests **applying the existing plugin**, without asking for another version. `apply false` means root did not apply the plugin to root itself, not that the plugin was removed from the classpath.

**Do not keep both child snippets at the same time.** This is an intentional experiment: try the wrong version in a copy of the project, observe the error, then switch to the correct one.

### 6.2. Why Is "unknown version" Harder to Troubleshoot?

A plugin may already be on the classpath due to:

- legacy `buildscript.dependencies.classpath`;
- another plugin/convention plugin bringing the plugin code onto the classpath;
- build logic or included build configuration;
- settings/plugins loading the plugin from another path;
- multiple sources loading the same implementation without version metadata Gradle can verify.

If `plugins { id("...") version "..." }` is subsequently used, Gradle cannot confirm which version is already on the classpath, so it rejects the versioned request.

**Troubleshooting workflow:** locate **where the plugin was loaded first** → unify the version in one place → where re-applied, use an **unversioned** request if the classpath already supplies the right plugin → remove duplicate loading paths or intentionally isolate build classpaths.

Do not rush to "fix" it by introducing a third version. If you do not know which plugin created the classpath, read the root build, settings, convention plugins, and legacy buildscripts before changing versions.

### 6.3. Distinguishing Plugin Conflicts from Java App Dependencies

`dependencies { implementation("com.foo:lib:1.0") }` contributes to the **application code's** compile/runtime classpath. `buildscript { dependencies { classpath("...") } }` contributes to the **build logic execution classpath**. The two streams do not substitute for one another.

Therefore:

- `plugin already on classpath` errors: check plugin DSL, `pluginManagement`, `buildscript`, and convention/`build-logic`.
- Java `NoClassDefFoundError` during `:app:run`: check `runtimeClasspath` and app packaging.
- Plugin `NoSuchMethodError` while **applying a plugin**: check Gradle/plugin APIs and libraries used by the plugin; do not only inspect app Java dependencies.

## 7. Plugin Classpath and Legacy `buildscript` Application

Before the modern `plugins` DSL, plugins were loaded as buildscript dependencies and applied via `apply`. Standalone example **not to be combined with the `plugins` example for the same plugin ID**:

```kotlin
// build.gradle.kts: legacy style, only use if required by the project.
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath("io.github.ben-manes:gradle-versions-plugin:0.67.0")
    }
}

apply(plugin = "io.github.ben-manes.versions")
```

This creates a separate classpath for build logic. If you both add the artifact here and request the same plugin with a version in `plugins`, it can cause a conflict or an "unknown version" error, depending on loading paths.

**Recommendation:** for new builds, prefer `plugins` and manage versions/repositories in `pluginManagement` or a version catalog. Only retain `buildscript` if compatibility with legacy plugins/structures or a specific technical reason demands it.

Command to inspect the buildscript classpath:

```bash
./gradlew :app:buildEnvironment
```

For plugins using `plugins`, `buildEnvironment` output can also help observe artifacts on the classpath in some setups, though it is **not the sole or always complete command** for explaining plugin resolution. Combine it with `--info`, settings/build scripts, and stacktraces.

## 8. Version Mismatches: Distinguishing Four Compatibility Layers

"Wrong plugin version" is not a single failure mode.

| Layer | Problem | Common Symptom |
| --- | --- | --- |
| Plugin ID/version publication | Requested version has not been released | `Plugin ... was not found`, missing marker/version |
| Plugin ↔ Gradle API | Plugin uses API absent in current Gradle Wrapper | Error applying plugin, `NoSuchMethodError`, incompatibility message |
| Plugin ↔ JVM running Gradle | Plugin classes compiled for newer Java than runtime JVM | `UnsupportedClassVersionError` / class file major version |
| Plugin ↔ plugin dependencies | Two plugins pull incompatible build-logic library versions | `ClassNotFoundException`, `NoSuchMethodError`, linkage errors |
| Plugin ↔ target type | Settings plugin applied to project or vice versa | "must be applied in the settings script" or apply error |
| Plugin ↔ project DSL/model | Plugin applies, yet expected extension/task is missing | `Unresolved reference`, unknown extension/task, misconfiguration |

### 8.1. Gradle Wrapper Differs from Java Toolchain

Two concepts:

- **JVM running Gradle:** the Java runtime launching the Gradle daemon and running build logic/plugins.
- **Java toolchain:** the JDK selected to compile/test/run Java code for configured tasks.

Example:

```kotlin
java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
```

This setting chooses Java 17 **for Java tasks**; it does not ensure plugins run on Java 17 if the Gradle daemon itself uses a different JVM. If a plugin requires a minimum JVM, check the JVM running Gradle.

Commands:

```bash
./gradlew --version
java -version
```

`./gradlew --version` is the key source showing the **Gradle version, active JVM, and reported launcher/daemon environment**. `java -version` in the terminal shows the Java on PATH, though an IDE or Gradle daemon may use a different JDK. Do not infer Gradle's JVM from `java -version` alone.

### 8.2. Class File Major Version

If the log shows:

```text
UnsupportedClassVersionError
Unsupported class file major version ...
```

the JVM running Gradle cannot read bytecode compiled into the plugin or one of its dependencies. For instance, class file major version `61` is Java 17; major version `65` is Java 21. This is a clue to compare Java versions, not something fixed by changing the application's `sourceCompatibility`.

Resolution: check the plugin's minimum Java requirement and the Gradle↔JDK matrix; upgrade the **JVM running Gradle** or pick a compatible plugin/Gradle version per project policy. Do not blindly upgrade Gradle/JDK on CI without testing the build first.

### 8.3. Plugin Uses a Newer Gradle API Than the Wrapper

A validly published plugin can download cleanly yet fail on apply because it uses an API added in a newer Gradle version. Symptoms can be `NoSuchMethodError`, `NoClassDefFoundError`, or an explicit minimum Gradle version message.

That is **not a repository error**. Adding `gradlePluginPortal()` again or passing `--refresh-dependencies` will not conjure an API missing from your current Wrapper.

**Cross-check three sources:** the repo's Gradle Wrapper version, the plugin's release notes/compatibility matrix, and the JDK running Gradle. Then select a tested compatible version pair.

### 8.4. Do Not Assume "Latest" Is Always Right

A newer plugin may require a newer Gradle/JVM or change plugin IDs, APIs, or task names. Before upgrading a version:

1. Read release notes and minimum Gradle/JDK requirements.
2. Check if the ID was renamed or deprecated.
3. Upgrade the Gradle Wrapper deliberately according to the compatibility matrix.
4. Test the build and tasks on a separate branch.
5. Run tests and CI matching the production environment.
6. Review plugin dependencies and permissions if a plugin adds repositories.

Do not use dynamic versions like `latest.release` for a critical build plugin just to avoid maintenance updates. Plugins are executable code inside your build with deep impact on tooling.

## 9. Runnable Java 17 Project: Verifying Successful Plugin Resolution

The following example uses Gradle Kotlin DSL and **two plugins**:

- `application`: core plugin bundled with Gradle, needing no external version.
- `io.github.ben-manes.versions` version `0.67.0`: external plugin published on the Gradle Plugin Portal, providing the `dependencyUpdates` task.

The second plugin is simply an **example plugin with a concrete ID/version**, not mandatory for all Java apps. At the time of writing, this version exists on the Plugin Portal; when reusing, check compatibility with your active Gradle Wrapper.

### 9.1. Directory Tree

```text
plugin-diagnostic-lab/
├── settings.gradle.kts
├── app/
│   ├── build.gradle.kts
│   └── src/
│       └── main/
│           └── java/
│               └── demo/
│                   └── Main.java
└── gradle/wrapper/...  (generated when Wrapper is present)
```

**File `settings.gradle.kts`:**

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

rootProject.name = "plugin-diagnostic-lab"
include("app")
```

**File `app/build.gradle.kts`:**

```kotlin
plugins {
    application
    id("io.github.ben-manes.versions") version "0.67.0"
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

**File `app/src/main/java/demo/Main.java`:**

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String text = StringUtils.capitalize("plugin diagnosis works");
        System.out.println(text);
    }
}
```

### 9.2. Checking Execution Prerequisites

You need a matching Gradle Wrapper, JDK/toolchain 17, and Internet access if the plugin/artifact is not yet cached. In a new directory without a Wrapper, a compatible local Gradle installation can generate the Wrapper initially:

```bash
gradle wrapper
```

If the pre-installed Gradle is too old to apply the plugin before generating the Wrapper, generate the Wrapper from a minimal compatible setup or upgrade the installed Gradle before adding external plugins. Do not run `gradle wrapper` in an endless loop with the same incompatible version combination.

Run on Linux/macOS:

```bash
./gradlew --version
./gradlew :app:tasks --all
./gradlew :app:run --quiet
```

On Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat :app:tasks --all
.\gradlew.bat :app:run --quiet
```

Stdout printed by the Java program if the build succeeds:

```text
Plugin diagnosis works
```

`StringUtils.capitalize` only capitalizes the first character of the string, so output is **not** `Plugin Diagnosis Works`. `--quiet` reduces Gradle logs, though the environment may still emit messages outside app stdout.

In `:app:tasks --all`, you can find the `dependencyUpdates` task provided by the external plugin. The `run` task comes from `application`. Optionally run:

```bash
./gradlew :app:dependencyUpdates --console=plain
```

`dependencyUpdates` reports depend on versions available in repositories and metadata at runtime, and **have no fixed stdout** to memorize. The presence of the task proves the plugin was applied and exposed its task; it does not mean every app dependency needs upgrading.

### 9.3. Three Independent Verification Layers

| Check | What It Proves |
| --- | --- |
| `./gradlew --version` | Actual Wrapper/Gradle/JVM in use |
| `:app:tasks --all` shows `dependencyUpdates` | External plugin was loaded and applied to `:app` |
| `:app:tasks --all` shows `run` | Core application plugin was applied |
| `:app:run` prints `Plugin diagnosis works` | Java code compiled, commons-lang3 resolved, and runtime works |
| `:app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath` | Selected Java library version in the runtime graph |
| `:app:buildEnvironment` | A view of the buildscript classpath, useful for investigating plugin loading |

If `dependencyUpdates` exists while `:app:run` fails due to missing commons-lang3, plugin resolution **succeeded**, and the issue lies in project dependency repositories or Java runtime. Do not conflate the two error types.

## 10. Three Intentional Fault Experiments — Change One Factor at a Time

The examples below use a **copy** of the Section 9 project. These "wrong" snippets **are not configurations to keep long-term**. Observe the log each time, then restore the working setup before moving to the next experiment.

### 10.1. Experiment 1: Wrong Plugin ID

Replace in `app/build.gradle.kts`:

```kotlin
plugins {
    application
    id("com.example.plugin-does-not-exist") version "1.0.0"
}
```

The hypothetical plugin is unpublished; Gradle attempts resolution against configured sources and is expected to fail with **plugin not found** without reaching `Main.main`.

Check: is the ID spelled right, is the plugin actually published, which repository hosts the marker, and do network/credentials work? **Do not "fix" this by adding a JAR to `implementation`**.

Restore `id("io.github.ben-manes.versions") version "0.67.0"` afterward.

### 10.2. Experiment 2: Missing External Plugin Version

Replace with:

```kotlin
plugins {
    application
    id("io.github.ben-manes.versions")
}
```

In this **sample project with no default version or root-loaded plugin**, Gradle reports a plugin repository request missing a version or plugin not found. **Do not overgeneralize that external plugins must always write versions in child projects:** when a default version is set in `pluginManagement` or the plugin is loaded via root/`apply false`, child projects **can and should** write only the ID.

Restore the inline version, or switch to one of the centralized version ownership strategies in Section 11.

### 10.3. Experiment 3: Unpublished Plugin Version

Replace with:

```kotlin
plugins {
    application
    id("io.github.ben-manes.versions") version "0.0.0-not-published"
}
```

Gradle may find the right ID/repository yet find no marker/artifact for this version. It reports a resolution error, usually close to `Plugin ... was not found`.

The fix is choosing a version that **actually exists**, while verifying Gradle/JVM compatibility. If the repository is unreachable, choosing the right version alone is still not enough.

## 11. Root vs. Child Version Conflict Experiment

Change the **version management of the sample project** as follows; this is an **alternative approach**, not to be combined simultaneously with child inline versions from Section 9.

**Root `build.gradle.kts`:**

```kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.67.0" apply false
}
```

**Child `app/build.gradle.kts` — correct `plugins` section:**

```kotlin
plugins {
    application
    id("io.github.ben-manes.versions")
}
```

Keep the rest of `app/build.gradle.kts` (toolchain, application, dependencies) identical to Section 9. When root owns the version, child only needs the ID. This is a common structure in multi-project builds.

**Child — intentionally wrong config to observe conflict:**

```kotlin
plugins {
    application
    id("io.github.ben-manes.versions") version "0.65.0"
}
```

Now root already placed version `0.67.0` onto the classpath, yet child requests `0.65.0`. Gradle normally reports the plugin is already on the classpath with a **different version**, before running Java.

**Fix:** return to the **unversioned** child block, or remove the root apply-false strategy and choose another consistent version declaration strategy. Do not specify two versions at once and assume Gradle will perform version conflict resolution like it does for application dependencies.

### 11.1. Alternative: Using a Version Catalog

Create `gradle/libs.versions.toml`:

```toml
[plugins]
versions = { id = "io.github.ben-manes.versions", version = "0.67.0" }
```

In the project, use:

```kotlin
plugins {
    application
    alias(libs.plugins.versions)
}
```

This is an option **replacing** `id(...) version ...` in child. If root apply-false or a settings plugin already loaded the same plugin, check whether the alias introduces a version into the request again; in setups prone to plugin classpath/version conflicts, the **unversioned** ID syntax is often clearer at re-application sites.

Catalogs do not turn plugin IDs into Maven aliases and do not supply plugin markers; repositories are still handled by `pluginManagement`.

## 12. Convention Plugin or Included Build Reports "not found"

A company may write a custom `acme.java-conventions` plugin inside an included build named `build-logic`. When a project writes:

```kotlin
plugins {
    id("acme.java-conventions")
}
```

and Gradle reports it not found, **do not assume this plugin lives on the Plugin Portal**. It may only exist in repository sources.

**`settings.gradle.kts` may need:**

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
    }
}
```

A precompiled script plugin `build-logic/src/main/kotlin/acme.java-conventions.gradle.kts` supplies the corresponding ID once `build-logic` applies the appropriate plugin development configuration, such as `kotlin-dsl`. This is a **structural illustration**, not a complete runnable included build.

Checklist:

1. Does the `build-logic` path exist and is it included properly?
2. Does `build-logic` have valid settings/build.gradle files and can it build?
3. Does the plugin ID match the precompiled script filename or an ID registered in `gradlePlugin { plugins { ... } }`?
4. Is the plugin a project plugin or settings plugin? Is it applied to the right target?
5. Does `build-logic` have compatible plugin dependencies/Gradle version?
6. Does the log say "plugin not found" or "build-logic compilation failed"? Those are two different errors.

If compiling `build-logic` reports a Kotlin compilation error, fix the sources/plugin dependencies inside `build-logic`; adding Plugin Portal to the app project will not fix broken Kotlin code.

## 13. Looking in the Right Place for Classloader or Plugin Dependency Errors

A Java/Kotlin plugin may use its own internal libraries. Those implementation dependencies live on the **plugin's classpath**, not the application's runtime classpath.

Symptoms can include:

```text
java.lang.NoSuchMethodError: ...
java.lang.NoClassDefFoundError: ...
java.lang.ClassCastException: ...
java.util.ServiceConfigurationError: ...
```

Not all such errors come from version conflicts; they can also stem from plugin bugs, Java binary incompatibilities, or misconfiguration. Diagnose by:

1. Reading the stacktrace to identify **which plugin** owns the class and whether failure happened during configuration or task execution.
2. Checking requested plugin versions, versions already on the classpath, and versions brought in by convention plugins.
3. Checking legacy `buildscript` blocks and `build-logic` plugin dependencies.
4. Comparing against the Gradle Wrapper and JVM versions.
5. Testing a plugin release confirmed compatible by the publisher in a controlled environment.
6. Keeping changes small, adjusting one loading path/version at a time.

**Do not rush to add app `implementation("...")`** to patch a missing class while Gradle is applying a plugin. App libraries do not normally sit on a plugin's buildscript classpath.

### 13.1. Plugin `NoSuchMethodError` vs. Java App `NoSuchMethodError`

| When Error Occurs | Where to Look First |
| --- | --- |
| Evaluating `settings.gradle.kts` | Settings plugins/`pluginManagement` and Gradle API |
| Evaluating `build.gradle.kts` | Project plugins/classpath/extensions, Gradle version |
| Inside a task provided by a plugin | Implementation dependencies/plugin version, task inputs, Gradle API |
| Running app `java`/`run` | Java `runtimeClasspath`, versions, and packaged JAR |

Read the stacktrace to see **which call and which class** raised the error. The same exception class name is not enough to conclude it is a "plugin classpath conflict".

## 14. Diagnostic Tools in the Right Order

On Linux/macOS:

```bash
./gradlew --version
./gradlew help --stacktrace --info --console=plain
./gradlew :app:tasks --all
./gradlew :app:buildEnvironment
./gradlew :app:dependencies --configuration runtimeClasspath
```

On Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat help --stacktrace --info --console=plain
.\gradlew.bat :app:tasks --all
.\gradlew.bat :app:buildEnvironment
.\gradlew.bat :app:dependencies --configuration runtimeClasspath
```

**Reading results according to their purpose:**

- `--version`: reveals the actual Gradle Wrapper/JVM.
- `help --stacktrace --info`: runs a minimal task while still executing build configuration, surfacing plugin errors early.
- `:app:tasks --all`: after a plugin applies, verifies its created tasks appear in the target project.
- `:app:buildEnvironment`: inspects the buildscript classpath, particularly valuable for legacy `buildscript` and certain plugin loading paths.
- `:app:dependencies --configuration runtimeClasspath`: **Java app dependencies**, not a tool for inspecting all plugin markers.
- `dependencyInsight`: used for modules in the app's compile/runtime graph, **not the primary tool for plugin-not-found errors**.

### 14.1. Use `--debug` When Needed, While Protecting Secrets

`--debug` can be huge and contain details about URLs, requests, environment, classloaders, or caches. Only use it when `--info`/`--stacktrace` are insufficient, and **redact tokens, usernames, and private URLs if needed before sharing logs with others**.

Never assume debug logs are safe to paste publicly. With internal plugin repositories, endpoint metadata and error responses can be sensitive.

### 14.2. Checking Offline/Cache Within Scope

```bash
./gradlew :app:help --offline --console=plain
./gradlew :app:help --refresh-dependencies --info --console=plain
```

- `--offline`: skips remote repos; if markers/implementations/plugin dependencies are missing from cache, the build fails. It **does not fall back to `mavenLocal()` automatically**.
- `--refresh-dependencies`: re-checks dependency metadata/cache per Gradle rules; it does not fix wrong plugin IDs, unpublished versions, 403 repositories, or JVM-incompatible plugins.
- `clean`: clears project outputs, and is not a mechanism to wipe the entire plugin cache or fix classloader conflicts.

Do not delete `~/.gradle/caches` as your first step. Deleting caches can break offline runs on CI/laptops without fixing the root cause.

## 15. Decision Checklist: Which Step Failed?

```text
./gradlew help FAILS
          |
          v
A. "Plugin ... was not found"?
    | Yes -> check ID, version, pluginManagement.repositories,
    |        marker/implementation, credentials, network, offline.
    |
    | No
    v
B. "already on the classpath"?
    | Yes -> find where plugin was loaded, root/settings versions,
    |        buildscript/build-logic, drop duplicate version in child.
    |
    | No
    v
C. Error while applying plugin?
    | Yes -> check plugin↔Gradle API, JVM, plugin target,
    |        stacktrace, and plugin implementation dependencies.
    |
    | No
    v
D. Fails only in Java/test/run tasks?
    | Yes -> check project dependencies/classpath/task-specific config;
    |        not necessarily plugin resolution.
    |
    v
Verify after fix:
  help -> tasks -> compile/test/run -> CI
```

The decision tree narrows down the area, not a substitute for reading the full error. Sometimes a network error surfaces right under a plugin-not-found message; sometimes the deeper root cause is an auth failure or missing implementation artifact. Analyze `Caused by` instead of copying only the first line.

## 16. Common Error Matrix and Fixes

| Symptom | Possible Issue | Appropriate Action |
| --- | --- | --- |
| `Plugin ... was not found` | Wrong ID/version/repository/marker | Check Portal or internal repo; inspect `pluginManagement` |
| `plugin dependency must include a version number` | External plugin request lacks version | Declare version once or set default in `pluginManagement` |
| `already on the classpath with a different version` | Root loaded X, child requests Y | Remove version in child or unify version owner |
| `already on the classpath with an unknown version` | Plugin loaded via source without verifiable version metadata | Check `buildscript`/convention/settings classpaths; avoid second versioned request |
| `UnsupportedClassVersionError` | JVM running Gradle is older than plugin bytecode | Check Java runtime, Gradle, and plugin's minimum Java |
| `NoSuchMethodError` on plugin apply | Plugin uses incompatible Gradle API or transitive dependency | Inspect stacktrace, plugin release notes, wrapper |
| Plugin ID right, yet expected task missing | Plugin applied to wrong project/target or task was renamed | Run `:project:tasks --all`, check docs for exact version |
| `Unresolved reference` to plugin extension | Plugin not applied or wrong Kotlin DSL scope | Check `plugins` and accessor/model |
| Task reported not found at root | Plugin only applied in `:app` | Run `:app:taskName` instead of `:taskName` |
| `401 Unauthorized` / `403 Forbidden` | Internal repo requires auth/permissions | Supply proper secrets/permissions; never hardcode tokens |
| TLS/PKIX/SSL handshake | Certificate/proxy/JDK truststore issue | Check network, certificates, and Gradle's JDK |
| `Could not resolve plugin artifact` | Marker exists, yet implementation/transitive dependency failed | Check artifact, marker POM, proxy/upstream |
| Works online, fails offline | Incomplete plugin/dependency cache | Run valid online build with proper cache |
| IDE Sync fails, CLI Wrapper works | IDE uses different Gradle JVM/version or settings | Compare Gradle JVM, Wrapper, and environment |
| Plugin upgraded and build broke | Newer plugin changed API/minimum Gradle/JDK | Read release notes, roll back to known good version |
| Android plugin not found | Missing `google()`/version/AGP compatibility | Configure `pluginManagement` properly and check AGP matrix |
| Convention plugin not found | Missing `includeBuild`, wrong ID, or `build-logic` fails to compile | Check settings and precompiled plugin |
| Errors on `implementation(...)`/`application { ... }` | Plugin creating configuration/extension not applied | Add appropriate core plugin; do not add random repos |
| `NoClassDefFoundError` only in `:app:run` | Missing app runtime library | Inspect `runtimeClasspath` instead of plugin markers |

## 17. Practical Troubleshooting Workflow for Development Teams

A short workflow usable in PRs:

**Step 1 — Preserve evidence.** Save Gradle Wrapper version, JVM, plugin ID/version, failing command, and the `Caused by` portion of the stacktrace. Do not clear caches or bump multiple versions before reading the message.

**Step 2 — Place the error in the right phase.** Plugin resolution, plugin application, script compilation, task configuration, or task execution? If `help` fails too, the error likely precedes Java logic.

**Step 3 — Inspect plugin sources.** `pluginManagement` in settings; plugin ID/version; marker; implementation; internal plugin/included build if any. If the server returns 403, verify permissions before editing code.

**Step 4 — Identify the version owner.** Is the version set in child, root `apply false`, `pluginManagement.plugins`, version catalog, or legacy `buildscript`? Avoid loading the same plugin via two paths with two versions.

**Step 5 — Check compatibility matrices.** Gradle Wrapper, Java running Gradle, plugin minimum requirements, and plugin dependencies. Java toolchain 17 in the app does not replace the JVM running Gradle.

**Step 6 — Fix one cause.** For example, fix a typoed plugin ID, add the right repo, remove the version in child, upgrade Wrapper deliberately, or fix `includeBuild`. Do not add three repositories and upgrade every plugin simultaneously without knowing which change helps.

**Step 7 — Verify from simple to full.** Run `help`, `tasks --all`, then `compileJava`/`test`/`run`. For plugins providing dedicated tasks, run that exact task in the target project.

**Step 8 — CI/IDE.** If CLI works while CI/IDE fails, compare Wrapper, Gradle JVM, environment variables, proxy/credentials, and policies. Ensure the fix does not rely solely on a local cache or personal `mavenLocal()`.

### 17.1. Do Not Accidentally Lower Security for a Quick Fix

Plugins can run code during the build, reading files and environment variables under process permissions. When a plugin repository fails, **never**:

- Add insecure HTTP URLs just to bypass TLS errors.
- Hardcode tokens/passwords into build scripts or commit `gradle.properties` containing secrets.
- Download an unverified JAR and load it via `buildscript.classpath`.
- Disable certificate verification without investigating CA/proxy configuration properly.
- Use an unverified dynamic version in CI just because a fixed version failed to resolve.

Prefer organization-approved repositories, authentication, and least privilege; review plugin upgrades as build logic changes capable of impacting the whole project.

## 18. Hands-On Exercises

**Exercise A — Identify repository flows.** From settings in Section 9, indicate where external plugins are fetched and where commons-lang3 is fetched. If you remove `gradlePluginPortal()` while keeping `mavenCentral()` in `dependencyResolutionManagement`, why can the plugin fail even when Maven Central works?

**Exercise B — Wrong plugin ID.** Try `com.example.plugin-does-not-exist` in Section 10.1 and read `What went wrong`. Is the error in plugin resolution or Java compilation? Restore the exact ID/version.

**Exercise C — Missing version.** Remove the external plugin's version when the project has no default/root classpath. Observe the error, then put the version in `pluginManagement.plugins` instead of child and retry.

**Exercise D — Classpath conflict.** Switch the project to root `apply false` from Section 11, try requesting version `0.65.0` in child, read the error, and fix with an unversioned ID. Why does `apply false` still affect the classpath?

**Exercise E — Java vs. plugin classpath.** Remove `implementation("org.apache.commons:commons-lang3:3.14.0")` from app while keeping the plugin. Observe the difference between a compile error missing `StringUtils` and a plugin-not-found error.

**Exercise F — JVM vs. toolchain.** Use `./gradlew --version` and `java -version` to record the actual Java runtime. Explain why `toolchain.languageVersion.set(JavaLanguageVersion.of(17))` does not prove plugins are running on Java 17.

**Exercise G — Incompatible plugin version.** On a test branch, choose a plugin/Gradle version pair documented as incompatible, observe the apply failure message, and restore the good version. Do not downgrade the JVM to an insecure environment or break the main project.

**Exercise H — Convention plugin.** Describe an included build providing `acme.java-conventions`. If Gradle cannot find it, how should you check `includeBuild`, the plugin ID, and `build-logic` compilation?

**Exercise I — Offline.** After resolving plugins and dependencies online, run `--offline`. If it fails in a fresh environment, explain why lockfiles or the Gradle Wrapper do not automatically bundle plugin artifacts.

**Exercise J — Logs and security.** Suppose a private plugin repo returns `401 Unauthorized`. Propose how to verify tokens/permissions without printing secrets to logs; explain why adding a public plugin repository is not the right answer for an internal plugin.

### Self-Check Questions

1. How does a Gradle plugin differ from an application Java dependency?
2. Is a plugin marker artifact the plugin's executable JAR?
3. How are Maven marker coordinates derived from a plugin ID/version?
4. Which repository serves `plugins`, and which serves `implementation`?
5. When can an external plugin be declared without a version in a project?
6. Does `apply false` mean the plugin is not on the classpath?
7. Why can a child requesting version `0.65.0` conflict with root's `0.67.0`?
8. What evidence distinguishes "unknown version" from "different version"?
9. How does `buildscript.dependencies.classpath` differ from `implementation`?
10. When do you use `pluginManagement.resolutionStrategy.useModule`?
11. Why doesn't Java toolchain 17 guarantee the JVM running Gradle is Java 17?
12. What does `NoSuchMethodError` during plugin apply suggest checking?
13. Is `dependencyInsight` the main command to look up plugin markers?
14. What can `:app:tasks --all` prove after a plugin applies successfully?
15. Why can a plugin be not found when project dependency repositories are valid?
16. Can a settings plugin be arbitrarily applied inside `app/build.gradle.kts`?
17. Does `--refresh-dependencies` fix a typoed plugin ID or an incompatible API?
18. Why verify across CLI, IDE, and CI after fixing a plugin issue?
19. Why shouldn't you disable TLS verification or add unknown repositories for a quick fix?
20. If an error happens before `compileJava`, which phase should you diagnose first?

**Official reference documentation:** [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html), [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html), [Gradle Plugin Portal](https://plugins.gradle.org/), [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html).

**Remember:** When Gradle reports a plugin error, first **identify the failing phase**. "Not found" usually points to ID/version/marker/repository; "already on classpath" suggests the plugin is already loaded with a version declaration issue; apply/runtime plugin errors suggest incompatible Gradle API/JVM/plugin dependencies. Use the proper plugin configuration location, own versions in one place, read stacktraces, and compare Wrapper/JVM versions before changing things; never confuse the plugin classpath with the Java app classpath.
