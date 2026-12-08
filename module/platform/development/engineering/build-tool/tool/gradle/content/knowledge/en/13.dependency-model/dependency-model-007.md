# Distinguishing Application, Plugin, and Build Script Dependencies in Gradle

## 1. Three Different Meanings of "Dependency"

In Gradle, a dependency can serve **production code**, **plugins that extend the build system**, or **the build script's own code**. All three can download JARs from a Maven repository, yet they **do not sit on the same classpath by default** and are not declared through the same API.

- **Application/project dependency**: libraries for Java/Kotlin source code to compile, test, or run. Usually declared in `dependencies { implementation ... }`, `api`, `runtimeOnly`, `testImplementation`.
- **Plugin dependency**: code applied to Gradle to create tasks, extensions, dependency configurations, packaging/publishing rules, etc. Modern declarations use `plugins { id '...' version '...' }`, resolved via plugin management.
- **Build script dependency**: libraries that Groovy/Kotlin build scripts use when Gradle **configures the build**. Using the legacy approach, declared in `buildscript { dependencies { classpath '...' } }`.

Look at three declarations:

~~~groovy
// Library for application code, when placed inside the project's dependencies {}:
implementation 'org.apache.commons:commons-lang3:3.17.0'

// Plugin so Gradle knows how to package/run the app, when placed inside plugins {}:
id 'application'

// Helper library for the build script, when placed inside buildscript.dependencies {}:
classpath 'org.yaml:snakeyaml:2.7'
~~~

These are **three separate snippets showing declaration locations**, not a single script where all three lines can be pasted into one block. Core point: `implementation` does not make Gradle apply a plugin; `plugins { }` does not automatically put plugin JARs into the app's runtime; `buildscript.classpath` does not allow Java source code to import the library.

This lesson belongs to the **Dependency Model** group in Gradle Build Tool. All examples use **Groovy DSL** (`build.gradle`, `settings.gradle`), with Java 17 for the application example. In real projects, check compatible versions of the Gradle Wrapper, JDK, plugins, and Maven artifacts.

## 2. Quick Comparison Table

| Criterion | Application | Plugin | Build Script |
| --- | --- | --- | --- |
| Who uses it? | Source code, tests, running program | Gradle and plugin code | Build script / build logic |
| How to declare | `dependencies { implementation 'g:a:v' }` | `plugins { id 'plugin.id' version 'v' }` | `buildscript { dependencies { classpath 'g:a:v' } }` |
| Identifier | Maven coordinates, project dependency, file | **Plugin ID** and version, marker/implementation | Maven coordinates or file on script classpath |
| Repository | `repositories` or `dependencyResolutionManagement.repositories` | `pluginManagement.repositories` (Plugin Portal by default) | `buildscript.repositories` |
| Lifecycle | Compile/test/run/package via tasks | Resolved and applied during build configuration | Classes loaded to compile/evaluate script |
| Outcome | `compileClasspath`, `runtimeClasspath`, test classpaths, variants | Tasks, extensions, configurations, build behavior | Classes importable/usable in `build.gradle` |
| Automatically becomes an app runtime lib? | Depends on configuration | No, unless the plugin explicitly adds a project dependency | No |
| Automatically applies a Gradle plugin? | No | Yes when applied | No; merely having classes on classpath does not apply it |

Conceptual diagram:

~~~text
                   Gradle build process
                          |
            +-------------+------------------+
            |                                |
       Plugin resolution                Build script classpath
       id + version                      buildscript.classpath
            |                                |
       plugin JARs                        helper/library JARs
            |                                |
      apply to Project                  run build.gradle logic
            |
            +--> add tasks/extensions/configurations
                         |
                         v
                Project dependency graph
                     implementation
                     api / runtimeOnly
                     testImplementation
                         |
             +-----------+-------------+
             |                         |
        compileClasspath         runtimeClasspath
             |                         |
           javac                  app/test process
~~~

The diagram does not claim three separate JVMs are spawned. Gradle has complex classloader and caching mechanisms; what must be ensured is the **right dependency source and right scope**. Do not rely on a class "happening to be visible" from another classloader as a build design.

## 3. Application Dependency: What Goes into Source Code?

Example of a Java application:

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

application {
    mainClass = 'demo.App'
}
~~~

The `plugins` section applies the Application plugin, bringing Java support and the `run` task. `dependencies` declares Commons Lang3 so Java sources like `App.java` can use `org.apache.commons.lang3.StringUtils`. `repositories` tells Gradle where to find **project libraries**, not necessarily plugins.

Plugins create **dependency configurations**. `implementation` is not standalone Groovy syntax: a plugin such as `java`, `java-library`, or `application` must create the corresponding configuration. If you omit the plugin, the build can fail with `Could not find method implementation()`.

### 3.1. Choosing Scopes by Compile, Runtime, Test, and API

| Configuration | Situation | Note |
| --- | --- | --- |
| `implementation` | Main code needs the library at compile time and runtime | Does not expose the library as an API dependency of a Java library |
| `api` | Public API of a Java library exposes types from the dependency | Provided by `java-library`; consumers may need it at compile time |
| `compileOnly` | API needed only to compile; runtime provided elsewhere | Does not automatically include the JAR in app runtime |
| `runtimeOnly` | Driver/implementation needed only at runtime | Not present on the main compile classpath |
| `testImplementation` | Dependencies for test code | Not shipped with the application artifact by default |
| `testRuntimeOnly` | Test engine or runtime-only test helpers | Only on appropriate test runtime |
| `annotationProcessor` | Annotation processor for the Java compiler | Separate processor path; not app runtime |

Do not guess scope merely from "this JAR is a dependency." If a Java library exposes a method whose parameter/return type comes from another library, `api` usually makes more sense than `implementation`; if it is an implementation detail, `implementation` is usually enough.

### 3.2. Declaration Buckets Differ from Resolved Configurations

`implementation` is where you **declare**, while `compileClasspath` and `runtimeClasspath` are configurations that Gradle **resolves** to execute tasks.

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.16'
}
~~~

In the Gradle Java ecosystem, Commons Lang enters both compile and runtime classpaths for main sources; SLF4J Simple from `runtimeOnly` is used at runtime and does not allow main Java sources to import a class present only in SLF4J Simple during compilation. Exact variants and transitive graphs depend on artifact metadata and plugins.

### 3.3. An Application Dependency Can Be Another Module

With `settings.gradle`:

~~~groovy
rootProject.name = 'store'
include 'app', 'library'
~~~

`app/build.gradle`:

~~~groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':library')
}
~~~

This is a dependency relationship **between two product modules**. It does not mean Gradle loads `library/build.gradle` as a plugin for `app` or automatically applies the same plugin to both modules.

If `:library` is published and its public API requires another dependency, the `java-library` plugin models `api`/`implementation` so consumers see the proper compile/runtime variants.

### 3.4. Transitive Dependencies and Version Conflicts

A library can depend on other libraries. Gradle resolves **transitive dependencies**, metadata/variants, version constraints, and conflicts **within the exact configuration**. Having a JAR in the disk cache does not mean that JAR belongs to `runtimeClasspath`.

Inspect with:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

These commands read the graph of the **selected project**. In a multi-project build, add the project path, e.g., `:app:dependencies` and `:app:dependencyInsight`. Do not use these reports to claim which JARs are on the plugin implementation classpath.

## 4. Plugin Dependency: "Which Build Capabilities Does Gradle Need?"

Plugins can add:

- Tasks such as `compileJava`, `test`, `run`, `jar`, `shadowJar`.
- DSL configuration extensions, e.g., `application { }` or `java { }`.
- Dependency configurations, task types, artifact transforms, publishing, and packaging behaviors.
- Logic that adds **project dependencies** if the plugin explicitly chooses to do so.

### 4.1. Core Plugins

~~~groovy
plugins {
    id 'java'
    id 'application'
}
~~~

`java` and `application` are **core plugins** shipped with the Gradle distribution. They do not take separate versions: the Gradle Wrapper version determines their implementation. Do not write `implementation 'gradle:java:...'` instead of applying a plugin.

### 4.2. External Plugins

Example of the GradleUp Shadow plugin, used to build fat JARs:

~~~groovy
plugins {
    id 'com.gradleup.shadow' version '9.6.1'
}
~~~

This is plugin DSL syntax with **plugin ID + plugin version**; `9.6.1` is a version published on the Plugin Portal, not guaranteed to work with every Wrapper. Check Gradle/JDK compatibility before using in a real project.

The plugin DSL does not require manually writing Maven coordinates for the implementation JAR. For plugins published in the standard way, Gradle uses a **plugin marker artifact** or resolution rules / included builds to locate the corresponding implementation. Consequently, **a Plugin ID does not necessarily match the Maven group or artifact name** of the JAR containing the plugin code.

### 4.3. `pluginManagement.repositories`

A `settings.gradle` file can declare:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = 'plugin-demo'
~~~

`pluginManagement` sits at the top of the settings script and configures repositories for the plugin DSL, versions, and resolution strategies when needed. The Plugin Portal is typically the default repository for plugin resolution, though internal plugins may require a private Maven repository and appropriate credentials.

The following in `build.gradle` **does not replace `pluginManagement`**:

~~~groovy
repositories {
    mavenCentral()
}
~~~

It serves project dependencies and does not automatically let Gradle find plugin markers in every repository.

### 4.4. Using the Same Plugin Across Multiple Modules with `apply false`

Root `build.gradle`:

~~~groovy
plugins {
    id 'com.gradleup.shadow' version '9.6.1' apply false
}
~~~

`app/build.gradle`:

~~~groovy
plugins {
    id 'application'
    id 'com.gradleup.shadow'
}
~~~

`apply false` states that the plugin is **not applied to the root project**, while still allowing it to be resolved and applied in modules that need it. This is a way to structure multi-project builds; it does not make the plugin an app runtime library.

Avoid forcing every plugin across `allprojects`/`subprojects` solely to share versions. For large module sets, convention plugins provide clearer separation of responsibilities.

### 4.5. Plugin Implementation Dependencies Are Not App Dependencies

A plugin may require its own JARs to perform its work. Those JARs belong to the **Gradle/plugin classpath**, and do not automatically appear on the application's `runtimeClasspath`. When a packaging plugin creates a fat JAR, it reads the project's dependency graph according to its own logic rather than "automatically bundling every JAR from the plugin classpath."

Valid exception: a plugin can **explicitly add project dependencies** to `implementation` or another configuration if that is part of the plugin's contract. Avoid claiming "a plugin can never affect app dependencies"; more accurately, **there is no automatic effect merely from downloading the plugin's implementation JARs**.

## 5. Build Script Dependency: "Which Classes Does `build.gradle` Itself Need?"

The legacy way to supply classes to a Groovy build script:

~~~groovy
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath 'org.yaml:snakeyaml:2.7'
    }
}

// Code inside build.gradle itself using the library above.
def document = new org.yaml.snakeyaml.Yaml()
    .load('label: gradle-script')

assert document.label == 'gradle-script'
~~~

- `buildscript.repositories` is the source for resolving the **build script classpath**.
- `buildscript.dependencies.classpath` places SnakeYAML classes into the **Gradle script compilation/evaluation** environment.
- `new org.yaml.snakeyaml.Yaml()` executes during the build's **configuration phase**.
- The project's Java source code **does not** receive SnakeYAML merely because the script uses it.

If `src/main/java/demo/App.java` also needs to import `org.yaml.snakeyaml.Yaml`, you must separately declare `implementation 'org.yaml:snakeyaml:2.7'` in the project's dependencies. Sharing the same JAR lets Gradle reuse its download cache, but does not merge the two scopes into one.

### 5.1. Buildscript Classpath Differs from `compileClasspath`

| Classpath | Who consumes it |
| --- | --- |
| `buildscript.dependencies.classpath` | Groovy/Kotlin code inside the build script |
| Plugin classpath | Gradle/plugin implementations configuring/executing the build |
| `compileClasspath` | Compiler compiling main Java sources |
| `runtimeClasspath` | JVM running the app and tasks using runtime files |
| `testCompileClasspath`/`testRuntimeClasspath` | Compiling/running tests |
| Annotation processor path | Processors run during Java compilation |

An error `"Could not resolve for configuration ':classpath'"` in `buildscript` is different from an error in `:app:runtimeClasspath`. Identify whether the error originates in `buildscript { }`, the plugin resolver, or a project configuration.

### 5.2. Legacy Plugin Application: Loading Classes Does Not Mean Applying

An older build may declare:

~~~groovy
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath 'com.gradleup.shadow:com.gradleup.shadow.gradle.plugin:9.6.1'
    }
}

apply plugin: 'com.gradleup.shadow'
~~~

The `classpath` line adds the plugin implementation/marker dependency to the buildscript environment, while `apply plugin:` is the step that actually **applies** the plugin to the project. This is the **legacy style**; normally prefer `plugins { id 'com.gradleup.shadow' version '9.6.1' }` when possible.

Do not declare a plugin version in `plugins { }` while simultaneously adding a different version of the same plugin in `buildscript.classpath` in one project without understanding classloader/version conflicts. Likewise, merely putting a Maven artifact into `implementation` does not invoke `apply plugin:`.

### 5.3. Script Plugins with `apply from:`

~~~groovy
// build.gradle — illustrative when the file actually exists:
apply from: "$rootDir/gradle/quality.gradle"
~~~

This loads a **script plugin** (a Gradle DSL file) against the target receiving the script, not a binary plugin declared from the Plugin Portal via a plugin ID. An ordinary script plugin does not support `plugins { }` the way a project build script does; required plugins should be declared in the main build or packaged as precompiled script plugins.

For logic repeated across many places, consider convention plugins and typed APIs rather than relying on execution order across legacy script plugins.

## 6. Three Places to Configure Repositories

Side by side:

~~~text
settings.gradle
    pluginManagement.repositories
        -> plugins { id + version }

    dependencyResolutionManagement.repositories
        -> project dependencies, if configured in settings

build.gradle
    repositories
        -> dependencies { implementation, runtimeOnly, ... }

    buildscript.repositories
        -> buildscript.dependencies { classpath ... }
~~~

Example of **centralized** repository management in settings:

~~~groovy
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

rootProject.name = 'central-repositories'
~~~

With `FAIL_ON_PROJECT_REPOS`, subprojects cannot declare separate `repositories { ... }` blocks: if they do, Gradle can report an error. Therefore, **do not combine this settings example with the `build.gradle` that has project `repositories` in the demo below** without adjustment. It represents a different strategy.

Key takeaways:

- `pluginManagement.repositories` resolves the plugin DSL, not app libraries.
- `dependencyResolutionManagement.repositories` resolves project dependencies when settings manages sources.
- `buildscript.repositories` resolves legacy libraries/plugins needed by the script.
- `GRADLE_USER_HOME/caches` may cache artifacts for multiple scopes, but a shared physical cache **does not mean a single classpath**.

In enterprise environments, each type may require a different Maven proxy/mirror with separate credentials/allowlist policies. Adding repositories haphazardly can change resolution sources and introduce supply-chain risks.

## 7. Complete Demo: All Three Kinds in One Java 17 Project

To see the difference, the demo project uses:

1. `application` **core plugin**.
2. Commons Lang3 **project `implementation` dependency** for a Java class.
3. SnakeYAML **buildscript `classpath` dependency** so `build.gradle` parses a YAML string.

Requires a project with a valid Gradle Wrapper, Java 17 detected (or provisioned via an appropriate toolchain resolver), and Maven Central access to download Commons Lang and SnakeYAML.

### 7.1. File Structure

~~~text
dependency-scopes-demo/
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
                └── App.java
~~~

The four Wrapper files are standard parts of a project with a configured Wrapper and must not be replaced by empty files.

### 7.2. `settings.gradle`

~~~groovy
rootProject.name = 'dependency-scopes-demo'
~~~

### 7.3. `build.gradle` — Complete File

~~~groovy
// Classpath for the Groovy build script itself.
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath 'org.yaml:snakeyaml:2.7'
    }
}

// Plugin providing the model/tasks to build a Java app.
plugins {
    id 'application'
}

// Repository for libraries used by the application.
repositories {
    mavenCentral()
}

// App source uses Commons Lang at compile time and runtime.
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

// Select the JDK for compatible Java tasks.
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.App'
}

// Only the build script uses SnakeYAML classes during configuration.
def parsed = new org.yaml.snakeyaml.Yaml()
    .load('label: build-script-only')
assert parsed.label == 'build-script-only'
~~~

**Block ordering:** when combining `buildscript { }` and `plugins { }` in the same Groovy build script, the `buildscript` block comes before `plugins`. `plugins` must sit at the top of the script per plugin DSL constraints, before regular logic like `repositories`, `dependencies`, and task declarations. Avoid inserting arbitrary code before `plugins`.

Here `assert` prints no output; it simply verifies that SnakeYAML is on the buildscript classpath. If you remove SnakeYAML's `classpath` line, Gradle cannot resolve the class needed by the script, even though Commons Lang remains declared for the app. Parsing YAML like this is for learning; in production, avoid long or complex configuration logic at top level just because Groovy code can run there.

### 7.4. `src/main/java/demo/App.java`

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String input = args.length == 0 ? "Gradle" : args[0];
        System.out.println("app.reverse=" + StringUtils.reverse(input));
    }
}
~~~

Public class `App` resides in `App.java` under package `demo`. It runs on Java 17 when the Commons Lang JAR is on the classpath. Running bare `javac App.java` without a classpath **fails to compile** because `StringUtils` is unknown; Gradle handles this via `implementation`.

### 7.5. Running and Stdout

Linux/macOS, from the root directory:

~~~bash
./gradlew -q run
./gradlew -q run --args='Hello'
~~~

Java program stdout, respectively:

~~~text
app.reverse=eldarG
~~~

and:

~~~text
app.reverse=olleH
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q run
.\gradlew.bat -q run --args="Hello"
~~~

`run` is a task provided by the `application` plugin; `--args` passes **application arguments** to `main(String[])`, distinct from `-P` project properties and JVM options such as `-Xmx`.

The lines above are `App.main`'s stdout. Gradle/JDK may still emit their own environment warnings. When the Wrapper or Maven repositories are not cached yet, the build may need network access, and `--offline` should not be expected to always succeed.

### 7.6. Comparing Graphs

~~~bash
# Dependencies for the Java app's runtime:
./gradlew dependencies --configuration runtimeClasspath

# Dependencies of the build script:
./gradlew buildEnvironment

# Analyze Commons Lang version in the runtime graph:
./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3

# View tasks created by plugins:
./gradlew tasks --all
~~~

Conceptually:

- `runtimeClasspath` contains Commons Lang3 for the Java app; **it does not automatically include SnakeYAML just because `build.gradle` uses it**.
- `buildEnvironment` shows the buildscript classpath's dependency graph; it is not the app's runtime report.
- `tasks` includes `run` thanks to the Application plugin.
- `dependencyInsight` helps find the resolution path and final version of a dependency **in the specified configuration**.

The plugin DSL uses its own resolution mechanism; do not assume every external plugin JAR appears in `buildEnvironment` the exact same way a direct `buildscript.classpath` dependency does.

### 7.7. Three Independent Failure Experiments

Perform only on a **copy of the demo**, changing one item at a time and then restoring:

1. Remove `implementation 'org.apache.commons:commons-lang3:3.17.0'`: `App.java` importing `StringUtils` will lack the class at compile time. Plugins and buildscript SnakeYAML can still resolve.
2. Remove `classpath 'org.yaml:snakeyaml:2.7'` while keeping `new org.yaml.snakeyaml.Yaml()`: the build script fails **right during configuration**, before app compile tasks.
3. Remove `id 'application'` and `application { }`: Gradle lacks the Application plugin's `run` task. Commons Lang does not create a task to run the app.

These three failures cannot be "fixed all at once" by adding every JAR to every block.

## 8. Plugin Aliases and Library Aliases in a Version Catalog

A Version Catalog can centralize declarations in `gradle/libs.versions.toml`:

~~~toml
[versions]
commons = "3.17.0"
shadow = "9.6.1"

[libraries]
commonsLang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commons" }

[plugins]
shadow = { id = "com.gradleup.shadow", version.ref = "shadow" }
~~~

Groovy `build.gradle`:

~~~groovy
plugins {
    id 'application'
    alias(libs.plugins.shadow)
}

repositories {
    mavenCentral()
}

dependencies {
    implementation libs.commonsLang3
}
~~~

- `libs.plugins.shadow` is a **plugin alias** used in `plugins`.
- `libs.commonsLang3` is a **library alias** used in `dependencies`.
- The catalog centralizes coordinates/versions, **without merging the two kinds onto the same classpath**.
- A catalog version does not necessarily force the final selected version when other constraints/resolution overrides apply.
- You cannot assume `libs.plugins.*` works for **settings plugins** by default, because catalog accessors are not available in every settings stage.
- `buildscript.classpath` remains a requirement for the **build script**; a library alias cannot be used as a plugin ID merely because it sits in the TOML file.

For many projects, the plugin DSL and catalogs reduce version duplication. For complex internal build logic, package it as convention plugins instead of growing `buildscript.classpath` across every module.

## 9. `buildSrc` and Included Build `build-logic` Have Their Own Graphs

Large builds can reuse logic via:

- `buildSrc`: a special build at the root that Gradle compiles automatically and places onto the main build's buildscript classpath.
- Included build `build-logic`: a standalone Gradle build producing convention/binary plugins, declared in `pluginManagement.includeBuild`.
- Plugins published to a repository: resolved by plugin ID/version like external plugins.

Sample layout:

~~~text
repo/
├── settings.gradle
├── build.gradle
├── app/build.gradle
└── build-logic/
    ├── settings.gradle
    ├── build.gradle
    └── src/main/groovy/
        └── company.java-conventions.gradle
~~~

Root `settings.gradle` can configure:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'example'
include 'app'
~~~

In `app/build.gradle`:

~~~groovy
plugins {
    id 'company.java-conventions'
}
~~~

This is an **illustrative model**, not standalone runnable as shown: the `build-logic` project needs a plugin such as `groovy-gradle-plugin` and proper source/metadata to produce that plugin ID. Main point: `implementation` **inside the `build-logic` build** serves **plugin/build logic code**; it does not mean `implementation` **inside `app`** serves app source/runtime.

For instance, if a convention plugin needs SnakeYAML to process build data, it declares SnakeYAML in **`build-logic`'s project dependencies**. If the Java app also needs SnakeYAML for business logic, the app must still declare its own dependency.

Do not turn an ordinary `:library` module into a plugin simply by writing `implementation project(':library')`. Plugins must be implemented, registered, and applied via plugin mechanisms.

## 10. Common Confusions

| Symptom | Scope to Inspect | Remedy |
| --- | --- | --- |
| Java compile reports `package ... does not exist` | Project `compileClasspath` | Add appropriate `implementation`/`api`/`compileOnly`, check repositories |
| App fails at runtime with `ClassNotFoundException`/`NoClassDefFoundError` | Project `runtimeClasspath` | Check runtime variants, misused `compileOnly`, transitive dependencies |
| `Could not find method implementation()` | Project plugins/configurations | Apply Java/Application/plugin that creates the configuration |
| `Could not find method api()` | Java library model | `api` requires `java-library` or an equivalent plugin |
| `Plugin [id: ...] was not found` | Plugin resolution | Plugin ID/version, marker, `pluginManagement.repositories`, included builds |
| Plugin is present, yet task does not exist | Plugin application/target | Verify it was applied to the right project and that the plugin creates that task |
| Script does not recognize `org.yaml.snakeyaml.Yaml` | Buildscript classpath | `buildscript.dependencies.classpath` and repository source |
| `Could not resolve ... for configuration ':classpath'` | Buildscript/related script classpath | Check the repository for that classpath; do not edit only app repositories |
| Added `buildscript.classpath`, yet plugin is not applied | Legacy plugin mechanism | Needs `apply plugin: 'id'` if using legacy plugin + classpath |
| Added plugin to `implementation`, yet `plugins { }` does not work | Wrong dependency kind | Use proper Plugin ID/version and plugin repository |
| Added `repositories { mavenCentral() }` yet plugin still fails to resolve | Plugin repo differs from app repo | Add it to `pluginManagement.repositories` |
| App depends on right library, but wrong version | Project conflict resolution | Run `dependencyInsight` on the right configuration/project |
| Plugin reports "already on classpath" or forbids version | Plugin classloader/version | Check root `apply false`, `buildSrc`/`build-logic`, duplicate version declarations |
| Cache has the JAR, yet offline build fails | Cache missing artifact for another scope | Check Wrapper, Plugin Portal, project dependencies, and buildscript graph |
| Multi-module app does not see library output | Project dependencies and variants | `implementation project(':library')`, settings `include`, library plugin |

Read error messages carefully to identify the **exact configuration and project**. Both may say "classpath", yet `buildscript`'s `:classpath` and `:app:runtimeClasspath` mean completely different things.

### 10.1. Diagnostic Command Set

~~~bash
./gradlew --version
./gradlew tasks --all
./gradlew buildEnvironment

./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3

# For the app module:
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency commons-lang3
~~~

`buildEnvironment` reports on buildscript dependencies, whereas `dependencies`/`dependencyInsight` target the selected project configuration. Plugins that create `compileClasspath`/`runtimeClasspath` must be applied before querying those configurations. For third-party plugins, you may also need plugin-specific reports or tasks.

Do not rush to run `--refresh-dependencies` or wipe `~/.gradle/caches` before knowing whether you are missing a **plugin ID**, a **script classpath** artifact, or an **app** library. Refreshing neither creates an undeclared dependency nor fixes wrong repositories or plugin IDs.

## 11. Repository Security, Versions, and Reproducibility

Because these dependency types use different repositories and resolution paths, reviews should consider:

1. **Pin plugin and library versions** matching the Gradle/Java compatibility matrix.
2. Prefer the **Gradle Wrapper** for CI and developer machines rather than arbitrary global Gradle installations.
3. Consider **dependency locking/verification**, checksums, or organizational policies when supply-chain integrity is needed.
4. Use only trusted repositories; restrict Maven mirrors/repositories per internal policy.
5. Never commit tokens/passwords in `settings.gradle` or `build.gradle`; pass them via secret stores, environment variables, or appropriate user-home configuration.
6. Do not assume that sharing a JAR in Gradle's cache means two classpaths share versions and behavior.
7. Plugins are code **running with the privileges of the build process**; review plugins as rigorously as application dependencies.
8. When third-party plugins automatically add libraries to a project, read the plugin documentation and check the actual scopes and versions added.

Security must be considered for both **build configuration** and **production code**, because plugins/script helpers execute during the build before application artifacts are produced.

## 12. Process for Choosing the Right Dependency Kind

Ask three questions:

1. **Does Java/Kotlin source or test code need the classes?** Choose a **project** dependency configuration such as `implementation`, `api`, `testImplementation`, or `runtimeOnly`.
2. **Do you want Gradle to gain new tasks, extensions, or build logic?** Choose a **plugin** via `plugins { id ... version ... }` or an internal convention plugin.
3. **Does `build.gradle` itself need to import/call a library?** That is a build-logic dependency; legacy scripts may use `buildscript.classpath`, while the long-term solution is usually a `build-logic` plugin.

Examples:

| Need | Correct Declaration |
| --- | --- |
| App uses `StringUtils` | `implementation 'org.apache.commons:commons-lang3:3.17.0'` |
| Gradle creates app run task | `plugins { id 'application' }` |
| Gradle builds a fat JAR | `plugins { id 'com.gradleup.shadow' version '9.6.1' }` |
| Script uses SnakeYAML during configuration | `buildscript { dependencies { classpath 'org.yaml:snakeyaml:2.7' } }` |
| Java source uses SnakeYAML at runtime | `implementation 'org.yaml:snakeyaml:2.7'` |
| Test code needs JUnit | Appropriate `testImplementation`/`testRuntimeOnly` |
| App needs module `:library` | `implementation project(':library')` |
| Convention plugin needs a helper library | `implementation` of the **`build-logic` project**, not added to app |
| Build uses an included internal plugin | `pluginManagement.includeBuild` and `plugins { id '...' }` |

## 13. Error-Driven Exercises

**Exercise 1.** Java `App.java` imports `StringUtils`, yet only `buildscript.classpath 'org.apache.commons:commons-lang3:3.17.0'` is present. Why can't the compiler find the class? Because the buildscript classpath is not the project compile classpath. Fix with `implementation` in the project.

**Exercise 2.** You add `implementation 'com.gradleup.shadow:...'` and run `shadowJar`, but the task does not exist. What is wrong? You added an **app library** instead of applying a plugin. Use `plugins { id 'com.gradleup.shadow' version '...' }` with a compatible version.

**Exercise 3.** `plugins { id 'application' }` is present, yet `build.gradle` calls `new org.yaml.snakeyaml.Yaml()` and fails with a missing class error. What is needed? If YAML is processed inside the script, it needs an appropriate `buildscript.classpath` or moving the logic into a plugin with its own dependency; app `implementation` does not supply classes to the script.

**Exercise 4.** The project resolves Commons Lang from Maven Central, yet an external plugin reports "not found." Where do you look? `pluginManagement.repositories` and plugin marker/resolution, not only project `repositories`.

**Exercise 5.** Run `./gradlew buildEnvironment` and `./gradlew dependencies --configuration runtimeClasspath` in the demo. Explain why SnakeYAML and Commons Lang are not expected to appear in the same report.

**Exercise 6.** `:app` uses `implementation project(':library')`. Does that apply `:library`'s plugins to `:app`? No. Project dependencies retrieve library outputs/variants, while plugins are applied per project.

**Exercise 7.** A version catalog has `[libraries]` and `[plugins]`. Try `implementation libs.commonsLang3` and `alias(libs.plugins.shadow)`; explain why sharing one catalog does not mean sharing the same resolution scope.

**Exercise 8.** Remove one of the demo's three parts at a time: the Application plugin, the Commons Lang app dependency, and the SnakeYAML buildscript dependency. Record the error in each case (task missing, Java compile class missing, build script configuration class missing). Restore files after testing; do not practice directly on production builds.

## 14. Checklist to Remember

1. A "dependency" is a relationship of **who needs which code**, not just the name of a JAR.
2. `implementation` and similar configurations belong to **project source/test/runtime**; an appropriate plugin must create them.
3. `plugins { }` uses a **Plugin ID** so Gradle resolves/applies build logic; plugin implementation JARs do not automatically become app runtime libraries.
4. `buildscript.classpath` provides classes to the **build script itself**; it is not equivalent to the app's `compileClasspath`.
5. Three repository sources are `pluginManagement.repositories`, project `repositories`/`dependencyResolutionManagement`, and `buildscript.repositories`.
6. Plugins can **explicitly modify project dependencies**, though merely loading the plugin classpath does not do so automatically.
7. `buildSrc` and `build-logic` are **separate builds** with their own dependency graphs.
8. Version Catalogs centralize coordinate/version declarations rather than erasing the boundary between `[plugins]` and `[libraries]`.
9. Use `buildEnvironment`, `dependencies`, and `dependencyInsight` on the right project/configuration to analyze errors.
10. Use the Wrapper, choose compatible plugin/library versions, protect credentials, and avoid untrusted repositories.

## Official References

- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html): project dependencies and Maven/project/file dependency kinds.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): `implementation`, `api`, `compileOnly`, `runtimeOnly`, and test classpaths.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `plugins { }`, `pluginManagement`, plugin markers, and legacy `buildscript.classpath`.
- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): plugin repositories vs. project repositories.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): `[libraries]`, `[plugins]`, and aliases.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): `buildSrc`, included `build-logic`, and convention plugins.
- [Gradle Plugin Portal — Shadow](https://plugins.gradle.org/plugin/com.gradleup.shadow): plugin ID/version and application instructions.
