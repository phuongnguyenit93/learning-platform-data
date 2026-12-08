# Comparing `buildSrc`, `build-logic`, and Published Plugins in Gradle

When a repository has multiple Gradle subprojects, you often need to share conventions: Java version, compiler flags, how tests run, publishing policies, static analysis, dependency sources, or company-specific tasks. Rewriting that configuration inside each `build.gradle.kts` easily causes drift; using `allprojects { ... }` to "configure on behalf of" every project can create coupling, break project boundaries, and hinder configuration caching.

Gradle has three common organization approaches that are often compared:

1. **`buildSrc`**: a special build auto-detected by Gradle, built automatically, whose classes/plugins are placed onto the main build's classpath.
2. **`build-logic`**: a conventional name for an **included build** containing convention/binary plugins declared by the main build via `includeBuild` or `pluginManagement { includeBuild(...) }`.
3. **Published plugin**: a plugin packaged and uploaded to the Gradle Plugin Portal or a Maven-compatible repository, applied by consumers using **plugin ID + version + repository**.

Clarify upfront: **"published plugin" does not mean "binary plugin"; "convention plugin" does not mean "`buildSrc`."** These are two orthogonal classification axes:

- **Implementation style**: precompiled script plugin `*.gradle.kts`, Java/Kotlin/Groovy binary plugin implementing `Plugin<Project>`, or legacy script plugin.
- **Distribution mechanism**: inside `buildSrc`, inside an included build `build-logic`, or published as a versioned plugin artifact.

The very same convention plugin can start in `buildSrc`, move to `build-logic`, and later be packaged for sharing across multiple repositories. This article belongs to the **Shared Build Logic** section of *Gradle Build Tool*: it covers mechanics, selection criteria, **Java 17 + Gradle Kotlin DSL** examples, publishing/applying real plugins, migration, performance, security, testing, and troubleshooting.

## 1. Why separate build logic?

Suppose there are three subprojects:

~~~text
company-app/
├── settings.gradle.kts
├── api/build.gradle.kts
├── domain/build.gradle.kts
└── storage/build.gradle.kts
~~~

If all three must use Java 17 and UTF-8, the repeated approach:

~~~kotlin
// Every build.gradle.kts contains this same block:
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

works, yet whenever the company changes versions/toolchains or adds a linter, you must hunt down and edit every file. If one project misses the update, build results diverge.

A **convention plugin** lets consumers write just:

~~~kotlin
plugins {
    id("java-library-conventions")
}
~~~

and keeps the Java 17/UTF-8 configuration in a single place. That is the **intent** of build logic: reusing configuration policy, not reusing business Java code shipped in the application.

### Build logic vs application code

| Source code | When does it run? | What APIs does it depend on? |
| --- | --- | --- |
| Application's `src/main/java` | When compiling/testing/running the app | JDK + runtime libraries |
| `build.gradle.kts` | Gradle configuration phase | Gradle DSL + plugin APIs |
| Plugin in `buildSrc` | Built beforehand and applied when Gradle configures | Gradle API/Kotlin DSL/plugin dependencies |
| Plugin in `build-logic` | Resolved/built by Gradle via included build | Gradle plugin APIs, independent build graph |
| Published Gradle plugin JAR | Resolved by ID/version and executed in the build | Gradle API + plugin implementation dependencies |

**The Java toolchain compiling the application** is not automatically the JDK running Gradle or the JDK compiling plugins; keep track of those boundaries when upgrading Gradle or the JDK.

## 2. Quick comparison table

| Criterion | `buildSrc` | Included build `build-logic` | Published plugin |
| --- | --- | --- | --- |
| Declaration | Special `buildSrc` directory at build root | `includeBuild("build-logic")` or `pluginManagement { includeBuild("build-logic") }` | `plugins { id("...") version "..." }` |
| Independent build? | Managed by Gradle as a special separate build | Has the included build's own settings/dependencies/tasks | Plugin producer is an independent build; consumer uses versioned artifact |
| Must publish before main build uses? | No | No | Yes, unless co-developing via included-build substitution |
| Discovery | **Automatic** | **Explicit** in settings | Plugin repositories + marker/resolution strategy |
| Typical scope | One main build and its subprojects | One workspace/monorepo, multiple linked builds | Multiple independent repositories/teams/products |
| Classpath | Build logic added broadly to the main build's classpath | Plugin artifacts resolved from the included build | Plugin artifacts resolved from repositories and cached |
| Changing logic | Can affect/invalidate most of the build configuration | Can isolate impact better per project/plugin | Consumers stay on old version until upgraded or resolution changes |
| Independent versioning | Typically tied to main build's source revision | Typically tied to workspace revision | Clear SemVer/release metadata; consumers can pin versions |
| Publishing secrets management | Not needed | Not needed | May require publishing credentials and signing/approvals |
| Initial complexity | Low | Medium | Higher |
| Best suited for | Prototypes, small builds, internal helpers | **Default recommendation** for shared logic in large builds | Stable plugins shared across multiple builds/repos |

Per [Gradle Best Practices](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html), teams should generally prefer an **included build for build logic** rather than accumulating everything in `buildSrc`: boundaries are clearer and invalidation scope can be smaller on changes. However, that **does not mean "`buildSrc` is always wrong"**: small builds can still use it reasonably.

## 3. Standard definitions: convention, precompiled script, binary, published

### Convention plugin is a **role**

A convention plugin applies organizational defaults: applying `java-library`, setting Java toolchain, compiler flags, test policies, publishing conventions, etc. It **can be written as a script or a class**.

### Precompiled script plugin is an **implementation style**

File:

~~~text
src/main/kotlin/java-library-conventions.gradle.kts
~~~

is compiled by Gradle into a plugin and assigned a plugin ID from the filename: `java-library-conventions`. You do not have to write a class `implements Plugin<Project>`. It can reside in `buildSrc` or `build-logic`; if configured with proper publications, it can also be **published**.

### Binary plugin is **another implementation style**

A Java/Kotlin/Groovy class implementing the plugin API:

~~~java
package demo.build;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class MyPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getPluginManager().apply("java-library");
    }
}
~~~

This is a **complete class snippet**, yet for Gradle to use it by plugin ID it needs a plugin declaration/descriptor via `java-gradle-plugin` or an equivalent packaging mechanism. Binary plugins can live **right inside `build-logic`**, without needing a public release first.

### Published plugin is a **distribution mechanism**

A published plugin is uploaded to a repository with a version and appropriate plugin marker so consumers resolve it via `plugins { ... }`. A published plugin can be a **binary plugin** or a **precompiled script plugin** packaged as an artifact.

Therefore, **do not ask "should we use precompiled or `build-logic`?"** as if they are mutually exclusive choices: the common pattern is a **precompiled convention plugin inside an included build named `build-logic`**.

## 4. How `buildSrc` works

If the root build contains the special directory:

~~~text
my-project/
├── settings.gradle.kts
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/kotlin/...
└── app/build.gradle.kts
~~~

Gradle auto-detects `buildSrc`, builds the code inside, and puts the outputs onto the classpath used by the main build's build scripts. No `include("buildSrc")` or `includeBuild("buildSrc")` is needed in settings.

What can go in `buildSrc`:

- Kotlin/Java/Groovy helpers for build scripts.
- Custom task classes.
- Precompiled script convention plugins.
- Binary plugins and plugin implementation dependencies.
- Extensions for shared configuration.

The main issue in multi-project repositories is **classpath/invalidation scope**: because `buildSrc` automatically sits on the build's shared classpath, a change here can force **many or all build scripts to be reconfigured**, reducing incremental configuration and caching benefits. Per Gradle Best Practices, the blast radius is usually wider than an included build with isolated plugin subprojects.

**Do not claim every `buildSrc` edit forces every `JavaCompile` task to re-execute.** Needing to update build scripts does not automatically make all task outputs out-of-date. Distinguish **configuration invalidation**, **task up-to-date checks**, and **build cache hits**.

## 5. How included build `build-logic` works

A typical included build:

~~~text
my-project/
├── settings.gradle.kts
├── app/build.gradle.kts
└── build-logic/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/kotlin/java-library-conventions.gradle.kts
~~~

Main settings explicitly declares:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "my-project"
include("app")
~~~

Unlike `buildSrc`, this directory **has no special name to Gradle**; you can name it differently, place it outside the main project, or split it into multiple included builds. What matters is having **its own settings** and being explicitly included.

### Why use `pluginManagement { includeBuild(...) }`?

When build logic supplies plugins for subprojects to use in `plugins { id("...") }`, declaring the included plugin build **early in `pluginManagement` scope** makes it explicit how Gradle finds the plugin IDs. It is especially useful when providing settings plugins or early plugin resolution.

Another configuration sometimes seen in Gradle docs:

~~~kotlin
includeBuild("build-logic")
~~~

is also composite-build inclusion and can support plugin resolution/dependency substitution in appropriate contexts. However, when the primary purpose is local plugins used in the `plugins` DSL, the learning example below chooses `pluginManagement { includeBuild(...) }` to highlight **plugin resolution**.

### Included builds have their own configuration environment

`build-logic` has:

- Its own `settings.gradle.kts`.
- Its own `build.gradle.kts`.
- `repositories` to resolve libraries/plugin dependencies needed by build logic itself.
- Its own Version Catalog unless importing a TOML from elsewhere.
- Tasks to compile, test plugins, and package outputs.

Do not assume main-build `repositories { mavenCentral() }`, `libs.versions.toml`, `pluginManagement.repositories`, or `gradle.properties` are automatically "merged" into the included build. Gradle Composite Builds have isolation boundaries; put each setting in the right scope.

## 6. Runnable example: convention plugin in `build-logic`, Java 17 app

The complete example has a main build with two subprojects `:library` and `:app`. Separate build logic provides convention plugin `java-library-conventions`: applying the Java Library plugin, selecting Java 17 and UTF-8. `:library` applies this plugin. `:app` uses the built-in Application plugin, depends on `project(":library")`, and prints one line. No third-party application dependencies are used.

### 6.1. Directory tree

~~~text
build-logic-demo/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       └── java-library-conventions.gradle.kts
├── library/
│   ├── build.gradle.kts
│   └── src/main/java/demo/library/Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
~~~

To run: use a valid Gradle Wrapper, a Gradle version compatible with JDK/toolchain Java 17, and accessible Maven/plugin repositories or cached dependencies. The `kotlin-dsl` plugin may need to resolve compiler/tooling dependencies on the first run; do not treat the example as "strictly offline" on an empty cache.

### 6.2. Main `settings.gradle.kts`

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "build-logic-demo"

include("library", "app")
~~~

`pluginManagement` sits **at the top of the settings file**, matching the order Gradle requires for plugin resolution. `build-logic` is an **included build**, not added via `include("build-logic")` as a Java subproject.

### 6.3. `build-logic/settings.gradle.kts`

~~~kotlin
rootProject.name = "build-logic"
~~~

This is the settings file of **the included build itself**. It must not include the main build back to avoid unnecessary circular topology.

### 6.4. `build-logic/build.gradle.kts`

~~~kotlin
plugins {
    id("kotlin-dsl")
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

`kotlin-dsl` is the Gradle Kotlin DSL Plugin supplied by Gradle matching the Gradle Wrapper version, compiling precompiled script plugins and providing type-safe accessors. **Do not manually add an arbitrary `org.jetbrains.kotlin.jvm` version** to replace `kotlin-dsl` here: the Kotlin DSL plugin already manages Kotlin compatibility with the Gradle distribution.

`repositories` here serves **the `build-logic` build**. It does not automatically set repositories for `:library`/`:app`.

### 6.5. `build-logic/src/main/kotlin/java-library-conventions.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

This is the **complete precompiled script plugin**. The plugin ID is derived from the filename: `java-library-conventions`, not `build-logic`.

Explanation:

1. Gradle compiles the script plugin into a plugin implementation before use.
2. `id("java-library")` applies the core Java Library plugin to projects **receiving the convention**.
3. `java.toolchain...` sets the Java 17 compiler/toolchain for applicable Java tasks.
4. `tasks.withType<JavaCompile>().configureEach` configures UTF-8 encoding lazily for `JavaCompile` tasks.
5. There is no external plugin dependency, so `dependencies.implementation("plugin artifact")` is not needed in `build-logic`.

**This precompiled script plugin is not applied automatically to all subprojects.** Only projects with `plugins { id("java-library-conventions") }` receive the configuration. That is a benefit of explicit opt-in.

### 6.6. `library/build.gradle.kts`

~~~kotlin
plugins {
    id("java-library-conventions")
}
~~~

`library` no longer needs to repeat Java 17, UTF-8, and the Java Library plugin in its own file. If `library` has specialized dependencies or publishing settings, they stay declared here or in appropriate convention plugins.

### 6.7. `library/src/main/java/demo/library/Greeting.java`

~~~java
package demo.library;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

This Java 17 code requires no third-party libraries. No static mutable state or network calls; output is deterministic.

### 6.8. `app/build.gradle.kts`

~~~kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":library"))
}

application {
    mainClass.set("demo.app.Main")
}
~~~

`application` is a core Gradle plugin; it also applies the Java plugin and creates the `run` task. In the demo, `app` **does not apply the library convention plugin** because `app` needs the Application plugin, whereas that convention is designed for Java libraries. If `app` should also share Java 17/UTF-8 policy from one place, create another plugin `java-application-conventions` or a base plugin `java-base-conventions` applied by both.

### 6.9. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.library.Greeting;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.message("Gradle"));
    }
}
~~~

### 6.10. Run commands and stdout

Linux/macOS, from the main build root:

~~~bash
./gradlew :app:run --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --quiet
~~~

**Stdout of Java Main**:

~~~text
Hello, Gradle!
~~~

This is the exact string from the Java code. Gradle may print warnings or console messages outside the application depending on version and environment. On a first run, downloading Gradle Kotlin DSL compiler/tooling artifacts and the Java toolchain may require network/cache access.

Verify tasks:

~~~bash
./gradlew :library:compileJava
./gradlew :app:compileJava
./gradlew :library:tasks --all
./gradlew tasks --all
~~~

Build logic is an included build. Gradle automatically builds the plugin when a consumer project uses the plugin ID; you **do not need to manually invoke `:build-logic:jar` first and patch classpaths**.

### 6.11. Confirming it is not a Java application dependency

A convention plugin affects **Gradle configuration**. It does **not** turn the `build-logic` JAR into:

~~~kotlin
implementation("company:build-logic:...")
~~~

inside the application's `runtimeClasspath`. When the application runs, Java sources only need `:library` and its runtime dependencies. That is the **build-time code vs application runtime code** boundary.

## 7. Moving the same plugin to `buildSrc`: what differs?

To compare on the same problem, create **a copy** of the section 6 project. Do not keep two plugins with the same ID in both `buildSrc` and `build-logic` of the same build simultaneously, as that causes conflicts or ambiguity about which plugin implementation is applied.

Variant structure:

~~~text
buildsrc-demo/
├── settings.gradle.kts
├── gradlew
├── gradle/wrapper/...
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       └── java-library-conventions.gradle.kts
├── library/
│   ├── build.gradle.kts
│   └── src/main/java/demo/library/Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
~~~

### 7.1. Main settings does not need `includeBuild("buildSrc")`

~~~kotlin
rootProject.name = "buildsrc-demo"
include("library", "app")
~~~

Gradle auto-detects `buildSrc` at the build root if it is a valid build. **Do not write `include("buildSrc")`**; doing so turns `buildSrc` into an ordinary project in the main build instead of triggering its special mechanism.

### 7.2. `buildSrc/build.gradle.kts`

~~~kotlin
plugins {
    id("kotlin-dsl")
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

### 7.3. `buildSrc/src/main/kotlin/java-library-conventions.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

### 7.4. Library and app code

Keep `library/build.gradle.kts` and the Java sources from section 6 unchanged. `app` still uses `application` and `implementation(project(":library"))`. Gradle automatically builds the plugin from `buildSrc`, and `:library` can apply:

~~~kotlin
plugins {
    id("java-library-conventions")
}
~~~

Run:

~~~bash
./gradlew :app:run --quiet
~~~

Java stdout remains:

~~~text
Hello, Gradle!
~~~

**The convention plugin's functionality is unchanged; discovery and classpath mechanics change**:

- `buildSrc`: auto-detected, broad classpath across the main build.
- `build-logic`: explicitly included in main settings, plugin resolution from the included build, better isolation boundaries.

### 7.5. How Gradle views internal plugin versions

With `buildSrc` and `build-logic`, consumers normally apply the plugin ID **without a version**:

~~~kotlin
plugins {
    id("java-library-conventions")
}
~~~

Because the plugin implementation resides in **the source checkout being built**, not a released version fetched from the Plugin Portal. You manage changes via workspace Git commits/branches, Gradle task inputs/cache, and convention code review.

Do not add `version "1.0.0"` to a `buildSrc` plugin just because published plugins have versions. There is no matching published marker module carrying `1.0.0` unless you actually build a publication/resolution workflow.

## 8. Published plugin: source in a separate build, consumer uses ID + version

When multiple independent repositories need the same Gradle policy, copying `build-logic` into every repo can drift. A **published plugin** helps govern:

- A stable plugin ID, such as `org.example.java-conventions`.
- A plugin implementation artifact plus its transitive dependencies.
- Versions `1.0.0`, `1.1.0`... following a release lifecycle.
- Plugin marker metadata so `plugins { id(...) version ... }` locates the implementation.
- Publish/consume permissions via the Gradle Plugin Portal or a Maven-compatible registry.

A published plugin **does not have to be a Java binary plugin**. To make the plugin marker and `java-gradle-plugin` clear, the example below uses a **Java binary plugin**. Precompiled script plugins can also be published when plugin publications are configured properly.

## 9. Complete example: Java binary plugin published to a file Maven repository

The example uses two **separate Gradle builds**, one plugin producer and one consumer. No public Plugin Portal account is needed since it publishes to a file-backed Maven repository. After publishing, the consumer uses the `plugins` DSL with ID + version, without `includeBuild` or `buildSrc`.

### 9.1. Directory tree

~~~text
published-plugin-demo/
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── plugin-project/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/java/org/example/build/JavaConventionsPlugin.java
└── plugin-consumer/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/demo/consumer/Main.java
~~~

The root directory only holds the Wrapper to invoke both builds via `-p`; each subdirectory has its own settings. In two real repositories, each would have its own Gradle Wrapper or Gradle installation. This is a local workspace demo without plugin secrets/signing.

### 9.2. `plugin-project/settings.gradle.kts`

~~~kotlin
rootProject.name = "published-conventions-plugin"
~~~

The project name `published-conventions-plugin` can become part of the `artifactId` of **the plugin implementation module**. Do not confuse it with the **plugin ID** consumers apply.

### 9.3. `plugin-project/build.gradle.kts` — complete file

~~~kotlin
plugins {
    id("java-gradle-plugin")
    id("maven-publish")
}

group = "org.example.build"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

gradlePlugin {
    plugins {
        create("javaConventions") {
            id = "org.example.java-conventions"
            implementationClass =
                "org.example.build.JavaConventionsPlugin"
        }
    }
}

publishing {
    repositories {
        maven {
            name = "demoLocal"
            url = uri(layout.buildDirectory.dir("local-repo"))
        }
    }
}
~~~

Explanation:

1. `java-gradle-plugin` supports Gradle plugin development, the Java Library component, Gradle API dependency, and plugin descriptor generation.
2. `maven-publish` enables Maven publications for the plugin implementation and plugin marker.
3. `group`, project name, and `version` form the identity of the implementation artifact.
4. `gradlePlugin.plugins.create("javaConventions")` registers a plugin ID.
5. `implementationClass` is the fully qualified name of the Java class implementing `Plugin<Project>`.
6. `publishing.repositories` points to the file repository `plugin-project/build/local-repo`, needing no credentials.
7. With both plugins combined, Gradle automatically configures the **`pluginMaven` publication and plugin marker publication** per `java-gradle-plugin` conventions, unless auto-publishing is disabled.

**You do not need to manually create `MavenPublication("pluginMaven")` and the marker POM** in this basic example. To see the actual task names, run `./gradlew tasks --all` or check the task report in `plugin-project`.

### 9.4. `JavaConventionsPlugin.java` — complete file

~~~java
package org.example.build;

import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.plugins.JavaPluginExtension;
import org.gradle.api.tasks.compile.JavaCompile;
import org.gradle.jvm.toolchain.JavaLanguageVersion;

public final class JavaConventionsPlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getPluginManager().apply("java-library");

        project.getExtensions().configure(
            JavaPluginExtension.class,
            extension -> extension.getToolchain()
                .getLanguageVersion()
                .set(JavaLanguageVersion.of(17))
        );

        project.getTasks().withType(JavaCompile.class)
            .configureEach(task ->
                task.getOptions().setEncoding("UTF-8")
            );
    }
}
~~~

This is a **complete Java class** using the Gradle API, compiled with the Java 17 toolchain per the build script. It has no `main(String[])` because Gradle invokes `apply(Project)` when a consumer applies the plugin.

Behavior mirrors the precompiled script plugin:

- Applies `java-library` to the consumer.
- Sets Java toolchain version 17.
- Sets UTF-8 for `JavaCompile` tasks.

**Do not use `project.afterEvaluate` to change the Java toolchain or task options unless genuinely necessary.** Configuring extensions directly and using `configureEach` is much easier to maintain and fits lazy task configuration.

### 9.5. Publish the plugin and marker artifacts

From the `published-plugin-demo` workspace:

~~~bash
./gradlew -p plugin-project clean publish --console=plain
~~~

Windows:

~~~powershell
.\gradlew.bat -p plugin-project clean publish --console=plain
~~~

Upon success, the file Maven repository under:

~~~text
plugin-project/build/local-repo/
~~~

will contain at least two module groups:

~~~text
Plugin implementation (example):
  org/example/build/published-conventions-plugin/1.0.0/...

Plugin marker (plugin ID mapped to marker coordinates):
  org/example/java-conventions/
    org.example.java-conventions.gradle.plugin/
      1.0.0/...
~~~

**The tree above illustrates the layout**, not a byte-for-byte file listing. Plugin marker coordinates are derived from **the full plugin ID**: for ID `org.example.java-conventions`, the marker group is `org.example.java-conventions` and the marker artifact is `org.example.java-conventions.gradle.plugin`. Dots in the group become Maven path directories; in the tree above, `org/example/java-conventions` is how the group maps to Maven paths.

The marker POM points to the implementation artifact. Consumers write `plugins { id("org.example.java-conventions") version "1.0.0" }` so Gradle finds the marker and downloads the implementation without consumers needing to know the main plugin JAR coordinates.

To publish to the real Gradle Plugin Portal, use the Plugin Portal publishing plugin/workflow, account/API credentials, and validation/approval steps per current policy. Running `maven-publish` to a file repository **does not** publish to the public Plugin Portal.

### 9.6. Consumer `plugin-consumer/settings.gradle.kts`

~~~kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("../plugin-project/build/local-repo")
        }
        gradlePluginPortal()
    }
}

rootProject.name = "published-plugin-consumer"
~~~

`pluginManagement.repositories` is where Gradle searches for **plugin markers**. It is not `repositories` for resolving `implementation`/`testImplementation` dependencies of the Java application.

The path `../plugin-project/build/local-repo` is relative to the consumer build's settings directory; the producer must be published **before** the consumer resolves the plugin. Plugin Portal serves as a fallback for public third-party plugins if needed, while the custom demo plugin resides in the file Maven repo.

### 9.7. Consumer `plugin-consumer/build.gradle.kts`

~~~kotlin
plugins {
    id("org.example.java-conventions") version "1.0.0"
}
~~~

Do not declare `java-library` or the toolchain in the consumer: the published plugin applies `java-library` and Java 17. This is a **complete** file for the demo. If the consumer has dependencies or business-specific tasks, add them after the `plugins` block as needed.

### 9.8. Consumer Java class

`plugin-consumer/src/main/java/demo/consumer/Main.java`:

~~~java
package demo.consumer;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Published plugin configured Java 17");
    }
}
~~~

### 9.9. Compile the consumer and run Java

From the workspace root:

~~~bash
./gradlew -p plugin-consumer compileJava --console=plain
java -cp plugin-consumer/build/classes/java/main demo.consumer.Main
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -p plugin-consumer compileJava --console=plain
java -cp plugin-consumer/build/classes/java/main demo.consumer.Main
~~~

**Exact stdout of Java Main**:

~~~text
Published plugin configured Java 17
~~~

`java-library` does not create a `run` task, as that is the job of the `application` plugin. Hence the example compiles with `compileJava` and invokes `java -cp` manually to run `Main`; do not mistakenly call `./gradlew run` when the consumer only has the Java Library plugin.

To inspect the toolchain version:

~~~bash
./gradlew -p plugin-consumer javaToolchains
./gradlew -p plugin-consumer tasks --all
~~~

`javaToolchains` is a useful Gradle report task, though the actual list of JDKs depends on the machine and Gradle configuration. Do not guarantee a JDK outside the requested toolchain will be found if developers have not installed/provisioned it.

### 9.10. Trying a plugin version bump

If the producer bumps:

~~~kotlin
version = "1.1.0"
~~~

and republishes, the consumer **does not automatically switch to the new version** while it still declares:

~~~kotlin
id("org.example.java-conventions") version "1.0.0"
~~~

You must update the consumer plugin version (or version catalog/`pluginManagement` policy) and test it. This is the advantage of a **released/pinned plugin**: multiple repositories do not silently change build behavior every time a build-logic source file is edited.

## 10. Plugin marker artifacts: why publishing only a JAR is not enough

Gradle's `plugins` DSL normally resolves **plugin ID + version** through a marker module. For example:

~~~kotlin
plugins {
    id("org.example.java-conventions") version "1.0.0"
}
~~~

Plugin marker coordinates by convention:

~~~text
org.example.java-conventions:
org.example.java-conventions.gradle.plugin:
1.0.0
~~~

The marker POM points to the **implementation module**, which holds the Java classes and `META-INF/gradle-plugins/org.example.java-conventions.properties` containing `implementation-class`.

`java-gradle-plugin` generates the descriptor automatically; when paired with `maven-publish`, Gradle generates the corresponding marker publication. If you manually upload only the JAR produced by `jar` without a marker, the `plugins` DSL can report `Plugin ... was not found` even though the implementation JAR exists on the server.

Options when a plugin marker is missing:

1. Generate the marker properly using plugin development/publishing tooling — the recommended path.
2. Or in the consumer's `pluginManagement.resolutionStrategy.eachPlugin`, map the plugin ID to the implementation Maven module via `useModule(...)` when legacy publication compatibility requires it.
3. Or use `buildscript.dependencies.classpath` + `apply(plugin = "...")`, though that is a legacy path with weaker versioning and separation than the `plugins` DSL.

**Do not confuse:** plugin ID `org.example.java-conventions`, Java package `org.example.build`, and Maven implementation module `org.example.build:published-conventions-plugin:1.0.0` are three separate identifiers.

## 11. One plugin can be distributed in three ways

Same Java 17/UTF-8 policy:

~~~text
Same behavior:
  apply java-library
  java toolchain = 17
  JavaCompile encoding = UTF-8

Approach 1: buildSrc
  source: buildSrc/src/main/kotlin/...gradle.kts
  availability: automatic buildscript classpath
  consumer: plugins { id("java-library-conventions") }

Approach 2: build-logic
  source: build-logic/src/main/kotlin/...gradle.kts
  settings: pluginManagement { includeBuild("build-logic") }
  consumer: plugins { id("java-library-conventions") }

Approach 3: published
  source: plugin project binary/precompiled source
  distribution: plugin marker + implementation artifact
  settings: pluginManagement.repositories
  consumer: plugins { id("org.example.java-conventions") version "1.0.0" }
~~~

You can develop a binary plugin **right inside `build-logic`** before publishing. You can publish a **precompiled script plugin** from a plugin project so consumers use a versioned ID. "Written in Java or Kotlin DSL" is an implementation style question; "automatic or versioned repository" is a distribution architecture question.

## 12. Classloaders, dependency visibility, and version collisions

### `buildSrc` is placed on a broad buildscript classpath

This makes importing helper types into build scripts convenient:

~~~kotlin
// Example if buildSrc defines class demo.build.VersionPolicy:
val policy = demo.build.VersionPolicy()
~~~

This is an **illustrative snippet**; `VersionPolicy` is not in the demo. Yet alongside that convenience comes a constraint: `buildSrc` dependencies can affect the classloader/buildscript environment; Gradle docs note classloader differences compared to included builds.

### Included builds have explicit boundaries

Consumers apply a plugin ID built inside the included build. The build-logic project manages its own implementation dependencies. This isolation clarifies "which team owns which plugin's classpath" while reducing the risk of all build logic becoming a global implicit classpath.

### Published plugins are versioned build inputs

Consumer declares:

~~~kotlin
plugins {
    id("org.example.java-conventions") version "1.0.0"
}
~~~

Gradle resolves markers/implementations from plugin repositories. When multiple plugin versions or external plugins bring transitive dependencies, manage version/classloader conflicts just like other plugin dependencies.

**Never mix a plugin already present on the `buildSrc` classpath with a plugin of the same ID specifying a repository version in the `plugins` block**, because Gradle may report the plugin is already on the classpath or fail to verify version compatibility. During migrations, keep a single source per plugin ID at any time.

## 13. Build logic repositories vs app dependency repositories

Three easily confused locations:

~~~kotlin
// Main settings.gradle.kts:
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}
~~~

serves **plugin resolution in the main build**. Meanwhile:

~~~kotlin
// build-logic/build.gradle.kts:
repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

serves **dependencies that `build-logic` needs to compile or execute**. And:

~~~kotlin
// app/build.gradle.kts:
repositories {
    mavenCentral()
}
~~~

serves **Java application/library dependencies**.

These three scopes do not automatically merge. If a custom plugin applies an external Gradle plugin (for formatting/codegen, etc.), the included build needs the **external plugin's artifact on the plugin implementation classpath** per precompiled script plugin docs; do not just put the ID in the convention plugin and expect main-build repositories to handle everything.

### Precompiled script plugin applying an external plugin

Dependency layout:

~~~text
build-logic/build.gradle.kts:
  dependencies {
      implementation("publisher:external-gradle-plugin-artifact:version")
  }

build-logic/src/main/kotlin/org-conventions.gradle.kts:
  plugins {
      id("external.plugin.id")
  }
~~~

This is a **conceptual template**; real publisher/external plugin artifact coordinates must come from the real plugin's docs, not copy-pasted literally. In a precompiled script plugin, the external plugin's version is normally managed in the **`build-logic` implementation dependency**, rather than placing `version "..."` directly inside the precompiled script's `plugins` block like a regular consumer build.

## 14. Version Catalogs and settings isolation

If the main build has:

~~~text
gradle/libs.versions.toml
~~~

Gradle automatically imports that catalog for **the main build**. However, `buildSrc` and `build-logic` are separate builds and **do not automatically inherit the catalog** just because they sit in the same filesystem folder.

You can explicitly import it in `build-logic/settings.gradle.kts`:

~~~kotlin
rootProject.name = "build-logic"

dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}
~~~

This is an **extension snippet** for demos that already have `gradle/libs.versions.toml`. If that TOML file does not exist, do not use this snippet because settings evaluation will fail. The runnable demo in section 6 does not require a version catalog.

Similarly in `buildSrc/settings.gradle.kts`:

~~~kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}
~~~

Do not call `from` multiple times on the same catalog expecting it to merge multiple TOMLs, as Gradle only allows one import source per `from(...)` builder on a single catalog. At scale, you can publish a company-wide version catalog or establish a clear source of truth.

**A version catalog does not enforce policy by itself.** It manages aliases and requested versions, while convention plugins decide **configuration and behavior**: applying plugins, compiler flags, test/release standards. Use them as complements, not full replacements for one another.

## 15. Performance: `buildSrc` vs `build-logic` vs published plugins

Costs must be examined separately for **cold starts**, **build logic changes**, and **impact on other projects**.

| Scenario | `buildSrc` | `build-logic` | Published plugin |
| --- | --- | --- | --- |
| First run with empty cache | Compiles `buildSrc` | Compiles included plugin build | Downloads markers/JARs and deps if uncached |
| Nothing changed, warm cache | Can reuse compiled outputs | Can reuse compiled outputs | Reuses resolved plugin modules/cache |
| Editing an internal helper/plugin | Can invalidate many/all main build scripts | Usually narrower scope per consuming plugins/subprojects | Consumers stay on pinned old version |
| Multi-repository reuse | Copy code or embed `buildSrc` in each repo | Include shared local build/repo checkout | Pin a shared versioned artifact |
| Policy rollback | Git revert/edit source | Git revert/include different revision | Pin back to previous plugin version |
| Testing new source immediately | Yes | Yes | Must publish local/staging or use composite substitution during dev |

**Never claim a published plugin always runs faster than `build-logic`**: downloading dependencies/cold caches, plugin implementation complexity, Gradle configuration strategy, and CI networking all play a role. An included build may add setup/compilation overhead; once stable and warm-cached, differences depend on the real workload.

Gradle officially emphasizes:
- `buildSrc` is handy for prototyping, yet has classloader/invalidation drawbacks.
- Included builds isolate build logic and can reduce task/config invalidations when only one plugin subproject changes.
- Convention plugins eliminate cross-project `allprojects`/`subprojects` configuration, aligning better with lazy configuration and configuration cache.

### How to measure

Run comparable commands on the same Wrapper/JDK/workspace:

~~~bash
./gradlew help --configuration-cache
./gradlew help --configuration-cache
./gradlew :app:build --configuration-cache
~~~

Before and after a small plugin edit, observe:
- Was the Configuration Cache stored/reused/invalidated?
- Impact on subprojects **that do not apply the plugin**?
- Were build-logic compilation tasks `UP-TO-DATE`/`FROM-CACHE`?
- Total build wall-clock/CI cost?
- Any Configuration Cache/isolated projects errors from code using `project.subprojects` or task actions?

Exact flags and messages depend on Gradle version. **Do not keep running `clean` when measuring incremental benefits**, as that turns it into a completely different experiment.

## 16. Avoid `subprojects { ... }` as a "replacement" for convention plugins

An older pattern:

~~~kotlin
// Root build.gradle.kts, anti-pattern excerpt:
subprojects {
    apply(plugin = "java-library")

    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }
}
~~~

It may work in small builds, yet the root build is **controlling other projects' configurations**. That complicates ownership, IDE modeling, parallel project configuration, and Gradle features like isolated projects.

Clearer approach:

~~~kotlin
// library/build.gradle.kts:
plugins {
    id("java-library-conventions")
}
~~~

Root does not need to know how many `JavaCompile` tasks `library` has. `library` explicitly applies the plugin, and the plugin applies conventions to **the current project**, minimizing cross-project model access.

A convention plugin **should not automatically read or mutate `rootProject.subprojects`** without a genuine requirement; otherwise it merely moves the anti-pattern from the root build into a plugin without improving the architecture.

## 17. Convention plugins should not lock down every choice

A good convention sets defaults that projects can customize when needed — for instance, configuring the Java toolchain via the Gradle `Property` API.

In a precompiled plugin:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

this is the plugin's **default configuration behavior**. Consumers can follow an override workflow for the toolchain before task configuration is finalized. Do not unconditionally force `finalizeValue()` on every property or layer `afterEvaluate` blocks just to stop teams from adjusting settings.

When a policy must be mandatory (e.g., releases must use an approved JDK), separate:
- **Convention**: developer defaults.
- **Validation**: checking for non-compliance and failing with clear messages.
- **Enforcement**: restricting overrides where organizationally approved.

Do not rely on "sharing `buildSrc`" to guarantee every subproject complies; only projects applying the convention plugin by the right ID and executing the corresponding task graph receive its rules.

## 18. Developing a published plugin without republishing on every edit

When a plugin is published to a repository yet you need to test a quick fix before release, you can use a **composite build** in the consumer to substitute the local plugin build inside `pluginManagement`:

~~~kotlin
// Consumer settings.gradle.kts, local co-development snippet:
pluginManagement {
    includeBuild("../plugin-project")

    repositories {
        gradlePluginPortal()
    }
}
~~~

The consumer can then apply the local plugin ID, typically without needing a released version in the `plugins` block depending on setup/resolution strategy. Keep configuration consistent and avoid simultaneously requesting a published marker version and expecting local substitution to win without verifying.

**Separate two testing modes:**

1. Local plugin development: resolve source from the included build for fast iteration.
2. Published-plugin acceptance: **remove local `includeBuild`**, resolve from file/staging/production repository by ID + pinned version, and verify the published marker/JAR.

Testing only with local composite substitution does not prove an independent Maven consumer can find the plugin marker artifact. Conversely, testing only published artifacts is slow for verifying unreleased edits.

## 19. Plugin IDs, versions, and compatibility policies

An organization might name plugins:

~~~text
com.company.java-library-conventions
com.company.java-application-conventions
com.company.publication-conventions
~~~

Principles:
- Stable IDs with an organizational namespace to prevent conflicts.
- One plugin plays one clear role and may apply base plugins.
- Avoid a "mega-conventions" plugin bundling publishing, Docker, Spring, Android, and codegen for every project unnecessarily.
- Pin external plugin versions and test compatibility with supported Gradle Wrapper versions.
- Compiling a plugin with Java 17 does not guarantee compatibility with every Gradle release: Gradle APIs, the Kotlin DSL plugin version, task APIs, and deprecations also evolve.
- On breaking changes to public extensions/task names/behavior, follow a major-version or plugin-ID migration policy.
- Maintain automated tests across multiple Gradle/JDK combinations if the plugin serves multiple repositories.

**Do not use dynamic plugin versions** just to "always get the latest" in production CI. A plugin upgrade can alter compiler flags or dependency resolution and break builds even when Java code has not changed.

### Plugin markers / version catalogs

Consumers can manage plugin versions via plugin aliases in `gradle/libs.versions.toml` (when a catalog exists):

~~~toml
[versions]
companyPlugin = "1.0.0"

[plugins]
companyJavaConventions = {
    id = "org.example.java-conventions",
    version.ref = "companyPlugin"
}
~~~

The TOML example above is a **configuration snippet**; when using a real version catalog, ensure valid TOML syntax. Consumer:

~~~kotlin
plugins {
    alias(libs.plugins.companyJavaConventions)
}
~~~

**The alias only declares the ID/version**; the plugin artifact still must resolve from `pluginManagement.repositories` or a Gradle-configured source. Version catalogs do not publish plugins by themselves.

## 20. Plugin testing: running `help` alone is not enough

Build logic contains code that executes during builds. A single change can:
- Fail to create `JavaCompile` tasks properly.
- Misconfigure Java toolchain, artifact classifiers, or the JUnit engine.
- Read system properties or the `Project` model inside a task action and break Configuration Cache.
- Register tasks prematurely or resolve configurations during the configuration phase.
- Apply plugins or configure tasks on the root instead of the current project.
- Break on a newer Gradle Wrapper despite compiling cleanly in Java.

Test across multiple layers:

### Layer A — compilation / plugin descriptors

~~~bash
./gradlew -p plugin-project build
./gradlew -p plugin-project validatePlugins
~~~

`java-gradle-plugin` provides `validatePlugins` to check task/transform property annotations and plugin metadata against Gradle APIs. `build` ensures the plugin Java code compiles and plugin tests run if configured.

### Layer B — functional tests with Gradle TestKit

Gradle provides `GradleRunner` to execute a small Gradle build inside tests, apply the plugin, and assert task outcomes/console output. With `java-gradle-plugin`, TestKit dependencies/classpath integration are built in.

Conceptual test snippet:

~~~java
// Functional test snippet inside a Java plugin project.
// Requires JUnit 5, @TempDir, and Gradle TestKit test setup.
GradleRunner.create()
    .withProjectDir(testProjectDir.toFile())
    .withArguments("help", "--stacktrace")
    .withPluginClasspath()
    .build();
~~~

This **is not a standalone Java test file**, since `testProjectDir` and fixture build files are not declared. It only illustrates the TestKit API; write real tests for behavior, including Java toolchain, UTF-8, and custom tasks.

### Layer C — consumer smoke tests

The section 6/9 examples verify:
- `:library` applies the convention and compiles `Greeting.java`.
- `:app` consumes the library and prints `Hello, Gradle!`.
- The published binary plugin consumer resolves ID + version from the Maven marker and compiles Java.
- Run the same tests with Configuration Cache and at least one organization-supported Gradle version.

### Layer D — published artifact integrity

Inspect the plugin marker POM, plugin implementation JAR/class descriptors, transitive dependencies, repository credentials, and signatures/checksums when needed, then run a consumer **without `buildSrc` or local `includeBuild`**.

## 21. Migrating from `buildSrc` to `build-logic`

If a large repository has substantial code in `buildSrc`, migrate incrementally instead of rewriting everything at once:

1. **Inventory** classes, precompiled script plugins, custom task types, and external plugin dependencies in `buildSrc`.
2. **Group by responsibility**, e.g., `java-conventions`, `quality-conventions`, `publishing-conventions`; do not dump all logic into one huge file.
3. Create a separate build `build-logic/settings.gradle.kts` and `build-logic/build.gradle.kts`, applying `kotlin-dsl` or `java-gradle-plugin` per implementation style.
4. Move precompiled scripts into `build-logic/src/main/kotlin` and Kotlin/Java task classes into the matching source set.
5. Configure repositories and plugin implementation dependencies **inside `build-logic`**, since it does not inherit main-build config.
6. If a shared catalog is needed, explicitly import it in `build-logic/settings.gradle.kts`.
7. In main settings, add `pluginManagement { includeBuild("build-logic") }`.
8. In each subproject, apply plugin IDs; prefer **explicit opt-in** over root `subprojects` cross-configuration.
9. Run Gradle compile/test, and compare task graphs, compiler flags, JDKs, generated outputs, and reports before/after.
10. Delete/empty old `buildSrc` once all imports/IDs are migrated to avoid **two competing plugin sources for the same ID**.
11. Check Configuration Cache, IDE Gradle sync, and cold/warm build times.
12. Commit the migration with internal release notes so teams know the plugin IDs and ownership.

**You may temporarily keep a small `buildSrc` for prototyping or staged migration**, while avoiding dependency cycles: `build-logic` must compile on its own and never reverse-depend on main-build application projects.

### Helper imports behave differently from plugin IDs

If `buildSrc` had:

~~~kotlin
// Used directly in build.gradle.kts:
import com.company.build.MyUtility
~~~

moving that class into an included build **does not automatically keep that import on every buildscript classpath**. You must:
- Put that logic into a convention/binary plugin providing behavior,
- or explicitly add the appropriate plugin/artifact classpath,
- or extract the utility package into a module depended on by the build-logic project.

This is a fundamental difference between `buildSrc`'s implicit classpath and an included build's plugin isolation. Simply moving the directory and adding `includeBuild` can make scripts fail to compile even though the class code did not change.

## 22. When should `build-logic` be promoted to a published plugin?

Consider publishing when:

- Multiple codebases with independent Git repositories want the same policy.
- You want clear plugin release lifecycles, pinned versions, and easy rollbacks.
- The plugin's public extensions/tasks API is relatively stable.
- The team can maintain TestKit suites, compatibility matrices, documentation, and a release process.
- You want role separation for `build-logic` owners, CI publish permissions, and repository signatures/dependency verification.
- The plugin must run in environments unable to include a shared source checkout.

**Do not rush to publish** if policies change daily, there is only one monorepo, and build logic is closely co-developed with application sources. In that case, `build-logic` may suffice without artifact version management overhead.

### A controlled progression

~~~text
Starting out:
  buildSrc prototype

Maturing:
  included build-logic
    - convention plugins
    - tests
    - independent dependencies

Cross-repository sharing:
  published plugin artifact
    - stable plugin ID
    - semantic version
    - plugin marker
    - repository and credentials
    - backward compatibility policy
~~~

This is a **possible progression**, not a rule that every project must pass through all three stages. A team can start directly with `build-logic` or a published plugin depending on scale.

## 23. Common errors and fixes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Plugin [id: 'java-library-conventions'] was not found` | Forgot `pluginManagement.includeBuild` or wrong plugin file/ID | Check main settings and `*.gradle.kts` filenames |
| `Unresolved reference: java` in precompiled script | Java/Java Library plugin not applied or type-safe accessors missing | Apply `id("java-library")` in the script plugin and check the Kotlin DSL plugin |
| `buildSrc` plugin not found | Wrong directory level, `buildSrc` build failing, or ID mismatch | Place `buildSrc` directly at root with a valid `build.gradle.kts` |
| `java-gradle-plugin` binary plugin reports missing implementation class | `gradlePlugin.implementationClass` differs from actual FQCN | Check package/classfile and plugin descriptor |
| Published `plugins` DSL cannot find ID | Missing marker artifact or wrong `pluginManagement.repositories` | Use `java-gradle-plugin` + `maven-publish` and verify the marker POM |
| Plugin JAR exists, yet `Plugin not found` | Uploaded only implementation JAR without marker | Publish marker or use `resolutionStrategy.useModule` |
| Plugin applied, yet `JavaCompile` unchanged | Plugin did not apply `java-library` or configured wrong project/task | Inspect plugin code, `tasks --all`, and toolchains |
| Consumer stays on 1.0 despite publishing 1.1 | Plugin version pinned | Bump `plugins` version or version catalog |
| Plugin build cannot see `libs` catalog | `build-logic`/`buildSrc` does not inherit main catalog | Import catalog in build-logic settings |
| External plugin ID in precompiled script fails to resolve | Missing external plugin implementation artifact in `build-logic` | Add the right plugin implementation dependency |
| Gradle warns of mismatched Kotlin DSL plugin version | Explicitly pinned Kotlin DSL plugin version incompatible with Wrapper | Use `id("kotlin-dsl")` provided by Gradle |
| Editing one `buildSrc` file forces many scripts to reconfigure | Implicit broad classpath/invalidation | Extract convention plugins to an included build and measure |
| Plugin in `build-logic` fails when main repo is offline | `build-logic` needs to resolve compiler/dependencies | Check local Gradle cache/repositories |
| App `run` task missing in published plugin demo | Plugin only applies `java-library` | Use `compileJava` + `java -cp` or apply `application` when needed |
| Consumer reads source via `implementation(project(":build-logic"))` | Confused build-time plugin with runtime library | Apply plugin by ID; never treat it as a Java app dependency |
| `build-logic` cannot see main-build repositories | Included builds are isolated | Configure repositories inside `build-logic` |
| Plugin ID collision between `buildSrc` and included build | Two competing implementations | Keep only one source per plugin ID during migration |
| Main Gradle Wrapper upgrade breaks plugin | Gradle API/Kotlin DSL compatibility change | Test plugin across supported Gradle versions |
| `subprojects` mutation triggers warnings or fails isolation | Cross-project configuration | Switch to per-project opt-in convention plugins |
| CI plugin publish fails with 401/403 | Wrong upload credentials/permissions | Secret store, repository-specific permissions |
| Local consumer PASSES while published plugin FAILS | Untested marker/dependency metadata | Smoke-test using repository artifact without `includeBuild` |
| Configuration Cache fails in custom plugin | Reading `Project`/Gradle model inside task action or eager resolution | Use task inputs/Providers and lazy config |
| Java 17 app compiles with wrong JDK | Toolchain not installed or plugin not applied | Check `javaToolchains`, plugin ID, and `JavaCompile` options |

## 24. Question-driven diagnostic workflow

**Question 1 — Where does the plugin come from?** Identify whether it is `buildSrc`, `pluginManagement.includeBuild`, top-level `includeBuild`, or a published repository. Do not debug plugin markers when the plugin actually lives in `buildSrc`.

**Question 2 — Is the ID right?** For precompiled script `java-library-conventions.gradle.kts`, the ID is `java-library-conventions` when there is no package prefix. For binary plugins, the ID is `gradlePlugin.plugins...id`, not necessarily matching the Java class name.

**Question 3 — Is the plugin classpath missing something?** Precompiled scripts using external plugins must have the implementation artifact on `build-logic`/`buildSrc`'s own classpath. Published plugins must upload both markers and implementation artifact dependencies.

**Question 4 — Which projects actually apply the plugin?** Only `plugins { id("...") }` in that project applies the convention. Root settings including `build-logic` does not automatically apply conventions everywhere.

**Question 5 — Which repository belongs to build logic?** Main-build repositories and `pluginManagement` repositories serve different roles. Included builds have their own settings. Consumers of published plugins need `pluginManagement.repositories`.

**Question 6 — Is the right version being used?** For local sources, the Git revision decides. For published plugins, `version "x.y.z"` determines the request; dependency caches and repository order can affect mutable versions.

**Question 7 — Are build-time and runtime dependencies confused?** A plugin JAR does not need to sit on a Java application's `runtimeClasspath` merely because it configures `JavaCompile` tasks.

**Question 8 — Were cold vs warm caches compared?** Never draw performance conclusions from a single invocation; observe configuration cache and task reruns.

## 25. Practical decision guide

| Situation | Preference | Rationale |
| --- | --- | --- |
| Single project learning Gradle, one short helper | `buildSrc` or direct script if tiny | Minimal setup, easy to experiment |
| Monorepo with many Java subprojects | `build-logic` + convention plugins | Clear boundaries, explicit opt-in, good change isolation |
| Project with Java/Android/Kotlin and complex conventions | Multiple small plugins in `build-logic` | Avoids mega-plugins, easy testing/ownership |
| Multiple independent repos needing a stable Java build policy | Versioned published plugin | Cross-repo reuse, pinned versions, rollbacks |
| Testing a plugin patch before releasing | `pluginManagement.includeBuild` co-development | Uses local source without publishing every edit |
| Verifying the published plugin as consumers really get it | Published artifact from staging/file/remote repo | Verifies plugin marker, POM, and dependencies |
| Sharing only version numbers | Version Catalog | No plugin needed when there is no behavior/task config |
| Sharing complex task types with inputs/outputs | Binary plugin + custom task classes | Better API/type safety and testing than a long script |
| Multiple builds sharing a plugin without a registry | Included build source checkout (if workflow allows) | Local configuration stays version-controlled |
| Organization requiring supply-chain controls/approvals | Private-registry published plugin + signing/verification | Centralized lifecycle governance and upload permissions |

**Default recommendation for growing multi-project Gradle builds:** precompiled convention plugins inside a `build-logic` included build. Use `buildSrc` when simplicity outweighs isolation; publish only when cross-repository independence and versioning bring clear value.

## 26. Self-check exercises

**Question 1.** How do `buildSrc` and `build-logic` differ in discovery?

**Answer:** Gradle auto-detects `buildSrc` at the root. `build-logic` is an included build that must be declared via `includeBuild`/`pluginManagement.includeBuild` in settings.

**Question 2.** Must a "convention plugin" be a `.gradle.kts` file?

**Answer:** No. It is a general role; it can be implemented as a precompiled script or a binary plugin.

**Question 3.** Must a published plugin be written as a Java class?

**Answer:** No. A published plugin can be either a precompiled script or a binary plugin packaged and published with proper metadata.

**Question 4.** Does changing one file in `buildSrc` guarantee every `compileJava` task will re-run?

**Answer:** Not necessarily. Build configuration may be broadly invalidated, yet task outputs/up-to-date checks/build cache must be evaluated separately.

**Question 5.** Is `include("build-logic")` equivalent to `pluginManagement { includeBuild("build-logic") }`?

**Answer:** No. `include` adds a main-build subproject, whereas `includeBuild` adds an independent build. `pluginManagement` directs early plugin resolution.

**Question 6.** What plugin ID will `java-library-conventions.gradle.kts` with no package have?

**Answer:** `java-library-conventions`.

**Question 7.** Can a plugin in `build-logic` be applied via `implementation(project(":build-logic"))` in a Java app?

**Answer:** Not for that purpose. Plugins belong to build time; apply the plugin ID in the `plugins` block.

**Question 8.** What does a published plugin with ID `org.example.java-conventions` and version `1.0.0` need for the `plugins` DSL to find it?

**Answer:** A plugin marker artifact pointing to the implementation JAR and an appropriate `pluginManagement.repositories` entry; the plugin API descriptor/class must exist.

**Question 9.** Why does the published binary plugin demo lack a `run` task?

**Answer:** The plugin applies `java-library`, not `application`. It has `compileJava`; running requires the Application plugin or invoking `java -cp` after compilation.

**Question 10.** The main build has `gradle/libs.versions.toml`. Can `build-logic` automatically use `libs`?

**Answer:** Not by default. Included builds have independent settings and need their own catalog import or dependency declarations.

**Question 11.** In a precompiled script, is writing `id("external.plugin")` alone sufficient for an external plugin?

**Answer:** Not necessarily. The external plugin's implementation artifact must be added to `build-logic`'s dependency classpath per the plugin's docs.

**Question 12.** With a published plugin, does a consumer pinned to `1.0` automatically pick up behavior from a newly published `1.1`?

**Answer:** No, if the version is pinned to `1.0`. You must bump the requested version and test.

**Question 13.** Why doesn't a local composite plugin test prove a published plugin works?

**Answer:** Local inclusion can bypass plugin marker/repository resolution; an independent consumer fetching the real released artifact is needed.

**Question 14.** Why is root `subprojects { ... }` not a great solution for large conventions?

**Answer:** It configures cross-project, increasing coupling and hindering isolated/lazy configuration. Convention plugins let each project explicitly opt in.

**Question 15.** Is a plugin JAR executed at build/compile time a runtime dependency of the Java application?

**Answer:** No. It configures the build; only genuine app/library dependencies belong on the application's `runtimeClasspath`.

## 27. Application and review checklist

- [ ] Distinguished implementation style (precompiled/binary) from distribution (`buildSrc`/included/published).
- [ ] Multi-subproject builds favor convention plugins over copy-paste or `subprojects` mutation.
- [ ] `buildSrc` sits directly at root, without `include("buildSrc")`.
- [ ] `build-logic` is explicitly included with its own settings/repositories.
- [ ] `pluginManagement { includeBuild(...) }` placed in the right scope/order when early plugin resolution is needed.
- [ ] Precompiled script plugin filename/ID is accurate; Gradle Kotlin DSL plugin matches the Wrapper.
- [ ] Core/third-party plugins and dependencies are declared on the right plugin classpath.
- [ ] Conventions applied only to projects that need them, never forced on all root/subprojects.
- [ ] Java toolchain, compiler encoding, and tests/publishing policies verified.
- [ ] `build-logic` version catalog imported explicitly when needed, not assumed inherited from root.
- [ ] Published plugins have stable ID + version, plugin marker, and implementation artifact.
- [ ] Consumer `pluginManagement.repositories` points to the real registry.
- [ ] CI pins plugin versions rather than using dynamic releases in production.
- [ ] Never store plaintext publishing credentials/signing keys in Git.
- [ ] Published plugins verified with an independent consumer, not solely local includes.
- [ ] Verified Configuration Cache, lazy task registration, and build performance.
- [ ] Plugin changes include tests, changelogs/migration notes, and a version compatibility policy.
- [ ] During migrations, never keep two implementations for the same plugin ID.
- [ ] Never treat build-time plugin JARs as Java application dependencies.
- [ ] Have a rollback plan when a new plugin release causes issues.

## 28. Official documentation

- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): why included build `build-logic` and convention plugins are preferred over `buildSrc` in large projects.
- [Gradle — Sharing Build Logic Using buildSrc](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): `buildSrc` mechanics and convention plugins.
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds_intermediate.html): included `build-logic`, build boundaries, and modules.
- [Gradle — Precompiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html): filename → plugin ID, Kotlin DSL implementation, external plugin classpath.
- [Gradle — Precompiled Script Plugins Advanced](https://docs.gradle.org/current/userguide/pre_compiled_script_plugin_advanced.html): `buildSrc`/composite placement, plugin development, publishing.
- [Gradle — Introduction to Plugins](https://docs.gradle.org/current/userguide/plugins.html): core, local/community plugins; script/precompiled/binary plugin distinctions.
- [Gradle — Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): `java-gradle-plugin`, plugin descriptors, `gradlePlugin`, TestKit, and marker Maven publications.
- [Gradle — Preparing to Publish Plugins](https://docs.gradle.org/current/userguide/preparing_to_publish.html): plugin implementation/marker artifacts, local repository testing, publishing.
- [Gradle — Publishing to Gradle Plugin Portal](https://docs.gradle.org/current/userguide/publishing_gradle_plugins.html): plugin publication validation, credentials, approvals, and Portal.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): importing catalogs into `buildSrc`/included builds, scope differences.
- [Gradle — Gradle Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html): Kotlin DSL plugin, Gradle compatibility, and compiler integrations.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): included build isolation, dependency substitution, and task graphs.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration reuse and restrictions when plugins read the build model inside task actions.
- [Gradle — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html): functional testing for Gradle plugins via `GradleRunner`.