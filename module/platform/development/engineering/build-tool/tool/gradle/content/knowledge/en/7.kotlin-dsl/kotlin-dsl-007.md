# Distinguishing `plugins`, `buildscript`, and Script Body Scopes in Gradle Kotlin DSL

## 1. Why Are These Three Scopes Easily Confused?

A `build.gradle.kts` file looks like a single unified Kotlin program, yet Gradle processes parts of it at **different times and in different contexts**. Specifically, three scopes are often confused:

1. **`plugins { ... }`** — declares the Gradle plugins to **resolve and apply** to the target being configured (usually `Project`).
2. **`buildscript { ... }`** — configures the **classpath of the build script itself**, including repositories and library/plugin implementations that the build script code wants to use. This is a legacy mechanism for plugins and is occasionally still needed for special helper libraries.
3. **Script body** — Kotlin DSL statements configuring `Project`: `repositories`, `dependencies`, `java`, `tasks`, `group`, `version`, and custom logic. It runs during the **configuration phase**, rather than being the application's Java/Kotlin code.

The decisive distinction: **the classpath containing code to run the Gradle build** is not **the classpath containing libraries to compile/run the application**. Adding a JAR to `buildscript.dependencies.classpath` does not automatically give the application that JAR; adding a JAR to `implementation` likewise does not allow the build script to import that JAR's classes during configuration.

The goal of this lesson is to understand **what goes where, when it runs, who sees it, and how to verify it**, rather than merely memorizing block syntax.

## 2. Phase and Scope Diagram

```text
settings.gradle.kts  (Settings)
  |
  +-- pluginManagement { repositories / plugin versions }
  |       used to resolve plugins declared via plugins {}
  |
  +-- dependencyResolutionManagement { repositories }
  |       can manage repositories for project dependencies
  |
  +-- include("app"), rootProject.name = ...
          |
          v
build.gradle.kts  (Project)
  |
  +-- buildscript { repositories / dependencies.classpath }
  |       prepares the classpath used to compile/run the script
  |
  +-- plugins { id(...) version ... }
  |       asks Gradle to resolve/apply plugins before the body
  |       -> plugins contribute extensions/configurations/tasks
  |       -> Kotlin DSL generates available type-safe accessors
  |
  +-- script body:
          group = ...
          repositories { ... }
          dependencies { implementation(...) }
          java { ... }
          tasks.register(...) { ... }
          |
          v
      Task graph -> task actions during execution
```

The diagram shows **logical relationships**. Gradle compiles Kotlin DSL in steps designed so plugins in `plugins` can shape the set of accessors available to the script body; do not interpret each line in the diagram as a separate process/JVM. File-level ordering has rules:

- `import` statements can go at the top of the file as in regular Kotlin.
- If `buildscript { ... }` is needed, this block is placed **before `plugins { ... }`**.
- `plugins { ... }` must be at the **top level and before normal logic** in a project build script. Do not wrap it in `if`, `forEach`, or `subprojects { ... }`.
- Only after that do `group`, `version`, `repositories`, `dependencies`, `tasks`, and other configuration calls appear.
- In `settings.gradle.kts`, `pluginManagement { ... }` must be placed at the top of the script according to settings rules.

You cannot create a `val pluginVersion = ...` variable in the script body and pass it back up into `plugins` because the body is evaluated **after plugins have been decided**. The Plugin DSL requires static/Gradle-supported syntax; catalog aliases and certain ways of reading Gradle properties are structured exceptions, not permission to run arbitrary Kotlin inside `plugins`.

## 3. Direct Comparison

| Criterion | `plugins { }` | `buildscript { }` | `build.gradle.kts` Body |
| --- | --- | --- | --- |
| Target object/DSL | `PluginDependenciesSpec` | `ScriptHandler` / script classpath | Primarily `Project` plus plugin APIs/extensions |
| Purpose | Declare IDs, versions, apply plugins | Place libraries or plugin implementations onto the **script's** classpath | Configure project, app dependencies, tasks, extensions |
| Related repository | `pluginManagement.repositories` in settings (defaults to Gradle Plugin Portal if uncustomized) | `buildscript.repositories` in the script | Project `repositories` or `dependencyResolutionManagement.repositories` in settings |
| Typical dependencies | `id("...") version "..."`, `alias(...)` | `classpath("group:module:version")` | `implementation(...)`, `testImplementation(...)`, `api(...)` depending on plugin |
| Timing | Resolved/applied early by Gradle before the script body | Prepares the script's classpath | Runs at configuration; task actions run only at execution |
| Generates type-safe accessors? | Yes, for the model contributed by plugins applied early enough | Not merely because a JAR is on the script classpath | Late-created model elements typically do not generate accessors in the same script |
| Memorable takeaway | **Declare plugins** | **Libraries for build code** | **Configure project and tasks** |

**Same function name, different receiver:** `repositories { mavenCentral() }` inside `buildscript` is not the same as `repositories { mavenCentral() }` at the project level. Likewise, `dependencies { classpath(...) }` inside `buildscript` and project `dependencies { implementation(...) }` go into **two separate dependency sets**.

## 4. `plugins { }` — Declaring Plugins Before Configuring the Project

### 4.1. Built-In Gradle Plugins

```kotlin
// build.gradle.kts
plugins {
    id("java")
}
```

The `java` plugin ships with Gradle, so it needs no version and does not download an implementation from the Plugin Portal. It creates tasks such as `compileJava` and `test`, configurations such as `implementation` and `testImplementation`, and the `java` extension. Because the plugin was applied in `plugins`, the body can write:

```kotlin
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

This is **a complete `build.gradle.kts` file** for a minimal Java project. `java { ... }` and `implementation(...)` are typed accessors provided thanks to the `java` plugin. A file without Java sources can still run `help`/`tasks`; to actually compile Java, place sources in `src/main/java` with an appropriate JDK/toolchain.

### 4.2. External Gradle Plugins

Community plugins are typically identified by **ID and version**:

```kotlin
// Illustrative configuration snippet in build.gradle.kts
plugins {
    id("com.github.ben-manes.versions") version "0.51.0"
}
```

Gradle locates plugins via its **plugin resolution** system, typically through plugin markers and repositories declared in `pluginManagement`; it does not fetch plugins simply because the project has `repositories { mavenCentral() }`. Version `0.51.0` here is just a fixed example illustrating syntax; in real usage, check compatibility with your Gradle Wrapper and Java version.

**Limitation note:** do not place loops, conditionals, or arbitrary function calls inside `plugins`. Certain Gradle-supported constructs, such as `id("...") version "..." apply false` or `alias(libs.plugins.someAlias)`, still belong to the static Plugin DSL mechanism. Do not treat `plugins` as a regular Kotlin block.

### 4.3. `apply false` in Multi-Project Builds

Suppose the root project needs to **supply the plugin version**, yet only subproject `app` actually applies the plugin:

```kotlin
// Root build.gradle.kts
plugins {
    id("com.github.ben-manes.versions") version "0.51.0" apply false
}
```

```kotlin
// app/build.gradle.kts
plugins {
    id("com.github.ben-manes.versions")
}
```

`apply false` declares/adds the plugin to the build's classpath management **without applying it to the declaring project**. Subprojects can then apply it by ID without repeating the version, once the plugin is available in the build in this structure. Plugins are not automatically applied to every subproject just because root declared them.

For **core plugins**, you do not need `id("java") apply false` at root for subprojects to use them: Gradle already ships with the `java` plugin. Each project declares `plugins { id("java") }` when needed.

### 4.4. Version Catalogs Are Only a Way to Name Plugin Requests

If `gradle/libs.versions.toml` defines:

```toml
[versions]
versions-plugin = "0.51.0"

[plugins]
versions = { id = "com.github.ben-manes.versions", version.ref = "versions-plugin" }
```

Then the project can write:

```kotlin
plugins {
    alias(libs.plugins.versions)
}
```

`alias(...)` still belongs to the **`plugins` scope** and still resolves/applies a Gradle plugin. It is **not** a dependency declaration like `implementation(libs...)`. The type-safe accessor `libs.plugins.versions` only exists when the `libs` catalog is configured and the corresponding alias is valid; alias names in TOML are not Kotlin classes that exist automatically in every build.

## 5. `buildscript { }` — Classpath for the Build Script

Use `buildscript` when **the Gradle configuration code itself** needs a library, or must load a plugin implementation via the legacy mechanism. Standalone example independent of any Java application:

```kotlin
// build.gradle.kts — separate example, requires Maven Central connectivity the first time
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("org.apache.commons:commons-lang3:3.14.0")
    }
}

plugins {
    id("base")
}

println(
    "Script helper: " +
        org.apache.commons.lang3.StringUtils.reverse("Gradle")
)
```

**How to run** (with a Gradle Wrapper in the directory):

```bash
./gradlew -q help
```

Excerpt of stdout produced by the `println` line in the script:

```text
Script helper: eldarG
```

The `help` command also prints Gradle's help text; the block above **only extracts the line printed by the build script**, not the entire stdout. When the project is configured, `buildscript` puts the `commons-lang3` JAR onto the script classpath so Kotlin DSL compiles and recognizes `StringUtils` in the body. `plugins { id("base") }` still applies the core plugin via its own mechanism; `commons-lang3` is not required by the `base` plugin.

**Example limitation:** `commons-lang3` is on the **script classpath**. If you want application code to use `org.apache.commons.lang3.StringUtils`, the project still needs an appropriate dependency, such as `implementation("org.apache.commons:commons-lang3:3.14.0")` after applying the `java` plugin. Adding to `classpath` does not create `implementation` or copy the JAR into build artifacts.

### 5.1. Using `buildscript` to Load Legacy Plugins

An older pattern still seen in repositories:

```kotlin
// build.gradle.kts — legacy mechanism, community plugin example
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath("com.github.ben-manes:gradle-versions-plugin:0.51.0")
    }
}

apply(plugin = "com.github.ben-manes.versions")
```

Here, the **Maven module/JAR** on the classpath and the **plugin ID** passed to `apply` are two different identifiers. Do not confuse `classpath("com.github...:gradle-versions-plugin:...")` with `id("com.github.ben-manes.versions") version ...`. Best practice is to prefer the `plugins` DSL when plugins support plugin markers and the plugin resolution environment allows it; `buildscript` is mainly for maintaining legacy code or specialized integrations.

### 5.2. `buildscript.repositories` and Project `repositories` Do Not Replace Each Other

```kotlin
buildscript {
    repositories {
        mavenCentral() // Finds JARs for the script classpath
    }
    dependencies {
        classpath("org.apache.commons:commons-lang3:3.14.0")
    }
}

plugins {
    id("java")
}

repositories {
    mavenCentral() // Finds libraries for application/project dependencies
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

The same artifact is declared **twice into two configurations serving different purposes** to illustrate the separation. In a real project, only declare it where needed, avoiding placing application libraries onto the script classpath when the build script does not use them.

A common misconception: having `buildscript.repositories { mavenCentral() }` and believing `implementation("...")` will also resolve. Incorrect: it must use **project repositories** or the `dependencyResolutionManagement.repositories` policy. Conversely, having `repositories { mavenCentral() }` at the project level does not let `buildscript.classpath` locate script libraries.

## 6. `build.gradle.kts` Script Body — Project Configuration

After `plugins`, Kotlin DSL code executes during the **configuration phase** to prepare the build model. Common blocks include:

| Syntax | Actual Effect |
| --- | --- |
| `group = "com.example"`, `version = "1.0"` | Artifact/project identification metadata |
| `repositories { mavenCentral() }` | Where project dependencies resolve, unless overridden/restricted by settings policy |
| `dependencies { implementation(...) }` | Attaches libraries to configurations provided by plugins |
| `java { toolchain { ... } }` | Configures the extension provided by the Java plugin |
| `tasks.register("name") { ... }` | Registers a task using lazy configuration |
| `tasks.named("test") { ... }` | Configures an already-registered task without forcing immediate realization |
| `plugins.withId("java") { ... }` | Inside the body, this is a **`PluginContainer` callback**, different from the `plugins { ... }` DSL at the top of the file |
| `apply(plugin = "...")` | Legacy plugin application during script body execution, with accessor limitations |

When the body runs, **task actions** inside `doLast { ... }` have not yet executed, unless the task is actually in the task graph and runs after configuration. Conversely, a top-level `println("Configuring")` may print during configuration and **will not reprint when the configuration cache is reused**.

Example distinguishing the two timings:

```kotlin
// build.gradle.kts
plugins {
    id("base")
}

println("[configuration] configuring the project")

tasks.register("helloScope") {
    group = "learning"
    doLast {
        println("[execution] helloScope task ran")
    }
}
```

```bash
./gradlew -q helloScope
```

When configuration actually runs, relevant stdout is:

```text
[configuration] configuring the project
[execution] helloScope task ran
```

On a **configuration cache hit**, Gradle may skip re-evaluating the script: the `[configuration]` line disappears, while the task action still runs if the task is selected. Do not place work that must happen on **every build** inside a `println`/side effect in the configuration body.

## 7. Example A — Complete Kotlin DSL Project Using `plugins` Appropriately

This is a **self-runnable** example on a Gradle build with a Wrapper and compatible JDK, requiring no plugins external to Gradle. Create the structure:

```text
scope-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── app/
│   └── build.gradle.kts
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
```

`settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "scope-demo"
include("app")
```

Root `build.gradle.kts`:

```kotlin
plugins {
    id("base")
}
```

`app/build.gradle.kts`:

```kotlin
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    id("java")
}

// This is the script body of Project :app.
group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.register("identifyScope") {
    group = "learning"
    description = "Verify task registered by the script body"
    doLast {
        println("App project body task")
    }
}
```

**Explanation in exact order:**

1. `settings.gradle.kts` places `pluginManagement` at the top to manage where **external plugins** are resolved. `java` and `base` are core plugins, so the example does not need to download them from the Plugin Portal.
2. Root applies `base` to root **and does not automatically apply `java` to app**.
3. `app` applies `java` in `plugins`, so `java { }` and `implementation(...)` in the body have valid accessors.
4. `repositories { mavenCentral() }` in `app` is the repository for `implementation`, not for `plugins`.
5. `identifyScope` is registered in `:app`'s body; the `doLast` action runs only when that task is invoked. Because it declares no output artifacts, the demo task only prints to stdout and cannot serve as an example of build-cache outputs.

Run from root (Linux/macOS):

```bash
./gradlew :app:tasks --all
./gradlew -q :app:identifyScope
```

In PowerShell:

```powershell
.\gradlew.bat :app:tasks --all
.\gradlew.bat -q :app:identifyScope
```

**Task stdout in the second command**:

```text
App project body task
```

To inspect application dependencies (requires network/cache when actually resolving artifacts):

```bash
./gradlew :app:dependencies --configuration compileClasspath
```

This command reports the dependency graph relevant to project `:app`, not the entire build script classpath.

## 8. Example B — Why `apply(plugin = "...")` Causes Missing Type-Safe Accessors

The following two files both apply the Java plugin, differing in **when it is applied**.

**Recommended way — plugin applied early:**

```kotlin
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    id("java")
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

**Legacy way — plugin applied in the script body:**

```kotlin
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.jvm.toolchain.JavaLanguageVersion

apply(plugin = "java")

extensions.configure<JavaPluginExtension> {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    add("implementation", "org.apache.commons:commons-lang3:3.14.0")
}
```

Each block is an **alternative `build.gradle.kts`**; do not paste both into one file. In the legacy example, the Java plugin can still be applied successfully, yet Kotlin DSL **does not generate `java { ... }` or `implementation("...")` accessors from a plugin applied in the body of that same script**. Thus the code calls APIs by type/name: `extensions.configure<JavaPluginExtension> { ... }` and `dependencies.add("implementation", ...)`. If a task needs configuring, `tasks.named("compileJava") { ... }` or appropriate typed task APIs can be used as well.

This behavior stems from Gradle taking a **model snapshot to generate type-safe accessors right after the `plugins` block**, before evaluating the script body. It also affects extensions/configurations **created late in the body itself**, script plugins via `apply(from = ...)`, and certain cross-project configurations. You cannot fix it by moving `apply(plugin = "java")` earlier in the body and expecting the Kotlin compiler to regenerate accessors.

**Common pitfall:**

```kotlin
// Does not work as expected: no Java accessors from apply in the body.
apply(plugin = "java")

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Kotlin DSL may report `Unresolved reference: implementation`. Move the plugin declaration into `plugins` or use `add("implementation", ...)` as shown above.

## 9. Routing Repositories to the Right Scope

In a Gradle build, at least **three resolution paths** must be distinguished:

| What are you resolving? | Where do repositories go? | Example |
| --- | --- | --- |
| **Plugins via `plugins`** | `pluginManagement.repositories` in `settings.gradle.kts`; defaults to Gradle Plugin Portal if uncustomized | `gradlePluginPortal()`, internal plugin Maven repo |
| **Libraries/plugin implementations for scripts via `buildscript`** | `buildscript.repositories` in `build.gradle.kts` or corresponding init logic | `mavenCentral()` or internal repo |
| **Application/module libraries** | Project `repositories` or `dependencyResolutionManagement.repositories` in settings per policy | `mavenCentral()`, internal artifact repository |

Example settings centralizing policy for application dependencies:

```kotlin
// settings.gradle.kts
import org.gradle.api.initialization.resolve.RepositoriesMode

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

rootProject.name = "centralized-repositories"
```

With `FAIL_ON_PROJECT_REPOS`, projects **must not declare their own `repositories { ... }`**. When using this pattern, do not copy `repositories { mavenCentral() }` from Example A into `build.gradle.kts`; rely on `dependencyResolutionManagement.repositories` instead. This settings sample illustrates an **alternative configuration** to project-level repositories in Section 7, not something to mix into the same build.

**Diagnostic scenario:** if `Plugin [id: '...'] was not found`, check the `plugins` request, plugin ID/version, and `pluginManagement`. If `Could not resolve ...` in `buildscript classpath`, check `buildscript.repositories` and artifact coordinates. If `implementation` fails to resolve, check project/settings repositories and dependency coordinates. Adding `mavenCentral()` into the wrong block will not solve the actual issue.

## 10. Different Script Scopes by File and Project

`settings.gradle.kts` does not share the same receiver as `build.gradle.kts`:

- In **settings**: the main object is `Settings`; `pluginManagement`, `dependencyResolutionManagement`, `rootProject.name`, and `include("app")` control build setup. `plugins { ... }` in settings, if used, applies **settings plugins**, not project plugins automatically.
- In a **project build script**: the main object is `Project`; `plugins` applies plugins to that project, and then the body configures repositories, dependencies, extensions, and tasks of that project.
- In an **init script**: context and timing differ; do not use `plugins { ... }` with the restricted project build script syntax.
- In **precompiled script plugins** and **binary plugins**: APIs follow their own rules. As project logic grows, migrate repeated `apply(from = ...)` snippets into appropriate convention plugins instead of duplicating build scripts across modules.

A project `:app` having `plugins { id("java") }` **does not imply** project `:lib` also has the Java plugin. Root configuring a plugin with `apply false` likewise **does not** make the Java extension appear at root. On `Unresolved reference: java`, check **which file you are editing, the target project, and whether the plugin was applied early enough**.

Within a Kotlin DSL build, `val`s at the **top level of a build script** are local variables of that configuration script, not variables automatically accessible in subproject build scripts. For shared values, use `gradle.properties`, version catalogs, extensions/convention plugins, or appropriate Gradle Providers; do not rely on top-level variables from another file.

## 11. Distinguishing Three Types of "Dependencies"

### 11.1. `plugins { id(...) }` — Plugin Request

```kotlin
plugins {
    id("java")
}
```

This is a **Gradle plugin**, not a dependency imported by the Java compiler into the application. The plugin adds build rules, tasks, extensions, and configurations.

### 11.2. `buildscript { dependencies { classpath(...) } }` — Script Classpath

```kotlin
buildscript {
    repositories { mavenCentral() }
    dependencies {
        classpath("org.apache.commons:commons-lang3:3.14.0")
    }
}
```

JARs serving code **inside Gradle scripts** and plugin implementation classes loaded to configure the build. This can make configuration heavier; limit it to cases where it is truly needed.

### 11.3. `dependencies { implementation(...) }` — Application Classpath

```kotlin
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
```

These two libraries are declared in dependency configurations of the **Java project**. `testImplementation` is used to compile/run tests as defined by the Gradle Java plugin; `implementation` is used for compile/runtime in the Java model. They **do not become available as imports for Kotlin code in the build script**, unless provided to the script itself via a separate mechanism.

If using the `java-library` plugin, the `api` configuration is also available; if a project does not apply a plugin creating `implementation`/`testImplementation`, those names do not exist automatically. Verify the right plugin and project before adding dependencies.

## 12. How to Verify in Real Gradle Builds

After modifying `plugins`, `buildscript`, or the Kotlin DSL body, run the corresponding checks:

```bash
# 1. Did Gradle read/compile the script and apply plugins?
./gradlew help

# 2. Did plugins create the right tasks?
./gradlew :app:tasks --all

# 3. Application dependencies in a Java project:
./gradlew :app:dependencies --configuration compileClasspath

# 4. Build script classpath in the corresponding project:
./gradlew :app:buildEnvironment

# 5. Configuration warnings and configuration reusability:
./gradlew help --warning-mode all
./gradlew help --configuration-cache
./gradlew help --configuration-cache
```

The example commands above assume a build with project `:app` as in Section 7. For a single-project build, omit `:app:`. `buildEnvironment` displays the **script classpath** to inspect `buildscript.dependencies.classpath`; `dependencies --configuration compileClasspath` displays a **project configuration**, not the same graph. If `--configuration-cache` cannot be reused, check the reason Gradle reports in the log/report; plugin or script errors still need fixing in the right scope.

On Windows PowerShell change `./gradlew` to `.\gradlew.bat`; on Command Prompt use `gradlew.bat`. Always prefer the project's Wrapper and a Java version supported by the project.

**Output observation:** `./gradlew -q :app:identifyScope` from Example A must print `App project body task` from the task action; `./gradlew :app:buildEnvironment` can show many dependency lines depending on Gradle and plugin versions, so do not assume fixed output.

## 13. Common Errors and Root Causes

| Error/Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `only buildscript {}, pluginManagement {} and other plugins {} script blocks are allowed before plugins {}` or similar ordering error | Normal logic (`val`, `repositories`, `tasks`) placed before `plugins` | Move `plugins` after `buildscript` (if any) and before all project configuration; note `import` remains valid |
| `Unresolved reference: implementation` | Java plugin not applied, or Java applied via `apply(plugin = ...)` in body so no accessor exists | Use `plugins { id("java") }`, or `dependencies.add("implementation", ...)` if legacy apply is forced |
| `Unresolved reference: java` | Java extension lacks a type-safe accessor in the script | Check `java` plugin in `plugins`; with legacy apply use `extensions.configure<JavaPluginExtension>` |
| `Plugin [id: '...'] was not found` | Wrong ID/version/repository for Plugin DSL | Check `pluginManagement.repositories`, ID, version, marker, and repo access |
| Plugin is on `buildscript.classpath` yet tasks were not created | Only added library to classpath, did not apply plugin | Use `plugins` DSL or `apply(plugin = "id")` with the right mechanism/version |
| Could not resolve `classpath(...)` | `buildscript.repositories` lacks the right repo or wrong JAR coordinates | Fix `buildscript.repositories`/artifact, not project `repositories` out of habit |
| Could not resolve `implementation(...)` | Missing project repository or incompatible settings policy | Check `repositories`/`dependencyResolutionManagement` and dependency coordinates |
| `FAIL_ON_PROJECT_REPOS` error | Settings forbids project-level repo declarations, yet body has `repositories` | Put repositories in settings per policy, remove invalid repo blocks in projects |
| `plugins { ... }` fails inside `if` | Plugin DSL has top-level syntax restrictions | Use static plugin declarations; for customization use settings plugin management or convention plugins |
| `libs.plugins.someAlias` does not exist | Missing version catalog or alias has another name | Check `gradle/libs.versions.toml` and Gradle-generated accessor name |
| Root has plugin yet subproject lacks extension | `apply false` only declares it, or plugin applied only to root | Apply the plugin in the target project's build script |
| Script logic runs during `help` yet not on cache hit | Configuration was cached, body not re-evaluated | Move work that must run every time into task actions with declared inputs/outputs |
| Build works locally yet fails on network in CI | Plugin Portal, Maven Central, or private repo unreachable | Check URLs, certs/proxies/credentials per environment; do not hardcode secrets in scripts |

## 14. Rules for Choosing Where to Place Logic

When adding a new configuration, ask these questions in order:

1. **Is this a Gradle plugin?** If yes and the plugin supports the Plugin DSL, put it in `plugins { id(...) version ... }`, managing repositories/versions via `pluginManagement` or a version catalog.
2. **Is this a JAR solely for build script logic?** If yes, consider `buildscript.dependencies.classpath`, though first check if a convention plugin or built-in Gradle APIs can handle it.
3. **Is this an application/test library?** Put it in `dependencies { implementation(...) / testImplementation(...) }` and ensure project/settings repositories are right.
4. **Is this configuring a task/extension?** Put it in the build script body, preferring `tasks.register`, `tasks.named`, `configureEach`, and the Provider API over eager creation/resolution.
5. **Does it need to apply across multiple modules?** Use a convention plugin applied by each project, or `apply false` paired with subproject declarations; do not expect root variables/scripts to control every project automatically.
6. **Did you change a plugin ID/version/repository?** Verify plugin resolution first, since task execution and project repositories cannot fix plugin resolution errors that occur earlier.
7. **Does it involve sensitive data?** Never print tokens/passwords from scripts, and never embed credentials in repo URLs; prefer Gradle Providers and CI secret management.

## 15. Key Knowledge to Remember

- `plugins { }` = **requests Gradle to apply plugins**, allowing them to create tasks/extensions/configurations early enough for Kotlin DSL to generate type-safe accessors.
- `buildscript { }` = **separate classpath for build-script execution code**, containing `repositories` and `dependencies.classpath`; this is not where application libraries are declared.
- **`build.gradle.kts` body** = configures `Project` using available APIs/extensions; task actions inside `doLast` run when tasks execute, unlike script evaluation.
- **Ordering:** `import` → `buildscript` (if needed) → `plugins` → script body; `pluginManagement` at the top of `settings.gradle.kts`.
- **Three repository scopes:** `pluginManagement.repositories` for Plugin DSL, `buildscript.repositories` for script classpath, project/settings `repositories` for application dependencies.
- `apply(plugin = "...")` in the script body **does not generate type-safe accessors in that same script**; when legacy apply is necessary, use `extensions.configure<Type>`, `dependencies.add(...)`, and name/type task APIs.
- If editing one block leaves the error unresolved, first determine whether Gradle is resolving a **plugin**, the **script classpath**, or a **project dependency**.

## Official Documentation

- [Gradle Kotlin DSL Primer — scripts and type-safe accessors](https://docs.gradle.org/current/userguide/kotlin_dsl.html)
- [Gradle Working with Plugins — plugins DSL, buildscript, apply false, pluginManagement](https://docs.gradle.org/current/userguide/plugins_intermediate.html)
- [Gradle PluginDependenciesSpec — syntax constraints and block ordering](https://docs.gradle.org/current/javadoc/org/gradle/plugin/use/PluginDependenciesSpec.html)
- [Gradle Declaring Repositories Basics — plugin repositories and project repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html)
- [Gradle Declaring Dependencies — project dependency configurations](https://docs.gradle.org/current/userguide/declaring_dependencies.html)
- [Gradle Configuration Cache — difference between configuration and execution](https://docs.gradle.org/current/userguide/configuration_cache.html)
