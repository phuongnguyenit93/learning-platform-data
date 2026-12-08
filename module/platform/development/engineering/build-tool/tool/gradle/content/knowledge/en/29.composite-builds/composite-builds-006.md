# Plugin Development Builds and `includeBuild` in `pluginManagement`

## 1. The Problem: Writing and Consuming a Gradle Plugin in the Same Workspace

Suppose an organization develops an **internal Gradle plugin** to register tasks, configure compilers, or apply conventions across multiple Java projects. While iterating on the plugin, the cycle “edit code → build JAR → publish to repository → bump version in app → test” slows down the feedback loop and makes it easy to pick up a stale binary.

**Gradle Composite Builds** let you consume a **plugin development build** (e.g., directory `plugin-build/` or `build-logic/`) directly from a consumer build:

```groovy
// Consumer settings.gradle
pluginManagement {
    includeBuild('plugin-build')
}
```

At that point, an independent build supplies **plugin IDs**, and projects in the consumer simply request the right ID:

```groovy
// Consumer app/build.gradle
plugins {
    id 'com.example.trace'
}
```

There is no need to publish the plugin to the Gradle Plugin Portal or a Maven repository before testing. When source code in the plugin build changes, Gradle can recompile the plugin build and the consumer picks up the local result via standard task inputs/caching.

**Core focus of this lesson:** `pluginManagement { includeBuild(...) }` differs from regular `includeBuild(...)` in **when the plugin provider is registered**. It is especially necessary so a **Settings plugin** can be used **directly inside `settings.gradle`**, because Gradle must resolve settings `plugins { }` before evaluating the rest of the settings script body.

After this lesson, you will know how to:

1. Distinguish project, subproject, included build, plugin build, and plugin ID.
2. Compare `include`, top-level `includeBuild`, `pluginManagement.includeBuild`, and CLI `--include-build`.
3. Create a Java 17+ plugin development build with `java-gradle-plugin`, registering both a **Project plugin** and a **Settings plugin** in the same build.
4. Apply both plugins via `plugins { }` from their proper scopes, run tasks/plugins, and run a Java application with deterministic stdout.
5. Understand plugin resolution vs. dependency substitution, as well as repository, version catalog, and property boundaries across builds.
6. Test plugins with **Gradle TestKit**, `GradleRunner`, and `validatePlugins`.
7. Recognize the option of **precompiled convention plugins** in `build-logic` instead of Java binary plugins.
8. Troubleshoot errors involving plugin IDs, `implementationClass`, plugin timing, build-tree paths, Gradle/JDK compatibility, and CI.

Examples use **Gradle Groovy DSL**, Java 17+, a modern Gradle Wrapper, and self-contained source code. Java code in the primary lab uses only the Java standard library and Gradle APIs bundled with the plugin development plugin. The TestKit section adds JUnit 5.11.4 from Maven Central.

## 2. Multi-Project and Composite Build Structures Are Not the Same

A **multi-project build** consists of a root project and subprojects sharing one Settings instance:

```groovy
rootProject.name = 'consumer'
include 'app'
```

Here, project paths are `:` and `:app`. When you use `project(':app')`, you refer to a project **inside the consumer build**.

A **composite build** combines multiple Gradle builds. Each included build has its own `settings.gradle`, project hierarchy, source sets, Gradle build script, dependencies, and repository policy:

```text
consumer/                        main/including build
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── app/
│   ├── build.gradle              consumer subproject :app
│   └── src/main/java/...
└── plugin-build/                 separate included build
    ├── settings.gradle
    ├── build.gradle
    └── src/main/java/...
```

Inclusion does not automatically turn `plugin-build` into a subproject. You cannot call `project(':plugin-build')` from the consumer unless you **actually** include it via `include('plugin-build')` — which this lab **does not do**.

In a composite, a task of the included build can be invoked using a build-tree path like `:plugin-build:validatePlugins`. That is a **task path**, not evidence that the included build is a child Project of the consumer.

### 2.1. Comparison Table of Four Mechanisms

| Syntax | Effect | Key Scope |
| --- | --- | --- |
| `include 'app'` | Adds subproject `:app`. | **One build**, shared settings/project tree. |
| `includeBuild('../shared-lib')` | Adds another library build to composite. | Separate build; typically for external dependency substitution. |
| `pluginManagement { includeBuild('plugin-build') }` | Registers a **plugin provider** from an included build. | Before settings plugin resolution; can provide Settings/Project plugins. |
| `gradle --include-build ../other-build` | Combines a build from the command line per invocation. | Works for composite/libraries; not as reliable as settings for unpublished plugins in `plugins { }`. |

`includeBuild` points to the **root directory of a Gradle build**, typically where `settings.gradle` lives. Relative paths are resolved from the directory containing the settings script, not an arbitrary current working directory of a plugin implementation.

### 2.2. A Plugin Build Is an Independent Build, Not a Module Dependency

Antipattern in `app/build.gradle`:

```groovy
// WRONG for this lab: plugin-build is not a subproject.
dependencies {
    implementation project(':plugin-build')
}
```

`implementation` is a **dependency bucket** for the application's compile/runtime code; it is not responsible for loading `Plugin<Project>` into Gradle. The right approach is declaring the plugin **inside `plugins { }`** using the ID exposed by the plugin development build.

If an included build is genuinely a library, dependency substitution has different rules; we contrast them in section 10.

## 3. Why Place `includeBuild` Inside `pluginManagement`?

Gradle processes the settings file very early to determine build structure and plugin resolution. In Groovy DSL, the recommended structure is:

```groovy
pluginManagement {
    includeBuild('plugin-build')
    repositories {
        gradlePluginPortal()
    }
}

plugins {
    id 'com.example.settings-info'
}

rootProject.name = 'consumer'
include 'app'
```

Logical sequence:

1. Gradle learns `pluginManagement` and its plugin repositories/plugin builds.
2. Gradle processes the `plugins { }` block for **Settings**.
3. The Settings plugin, if found, is applied to the `Settings` object.
4. The remainder of `settings.gradle` declares the root project, includes subprojects, and configures build structure.
5. Gradle evaluates project build scripts and resolves project plugin requests.

**Putting a top-level `includeBuild('plugin-build')` below settings `plugins { }` is too late to supply a Settings plugin for that block.** That is the specific reason `pluginManagement.includeBuild` exists with its own semantics.

Per Gradle Composite Builds documentation:

- Plugins used in `build.gradle` can be supplied by an included build. Registering it in `pluginManagement` gives the plugins DSL a clear local source.
- For **Settings plugins**, including the plugin development build **inside `pluginManagement`** is required so the resolver knows about it early.
- `--include-build` from the CLI should not replace this mechanism when you need `plugins { }` to reliably resolve unpublished plugins.

### 3.1. Project Plugins and Settings Plugins Have Different Targets

| Plugin Type | Java Interface | Where Applied |
| --- | --- | --- |
| Project plugin | `Plugin<Project>` | Target project's `build.gradle`. |
| Settings plugin | `Plugin<Settings>` | Build's `settings.gradle`. |
| Init plugin | `Plugin<Gradle>` | Init scripts / Gradle lifecycle. |

A `Plugin<Project>` receives a Project in `apply` and can register tasks on that project. It does not become a Settings plugin merely by moving `id 'some.plugin'` into the settings script. The proper target type must be chosen when designing the plugin.

### 3.2. Plugin Repositories Are Not Project Repositories

```groovy
pluginManagement {
    includeBuild('plugin-build')
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

These are the consumer's **plugin resolution repositories**. They do not automatically supply external Java libraries to `app` or JUnit dependencies to plugin-build. To resolve `implementation 'group:artifact:version'`, configure **project dependency repositories** via `repositories { }` or `dependencyResolutionManagement`.

**A plugin ID** such as `com.example.trace` is not a module coordinate `com.example:trace:1.0.0`. Plugin requests are fulfilled by included plugin builds or published marker artifacts; normal dependencies use group/name/version and variant attributes.

## 4. Creating a Plugin Development Build with `java-gradle-plugin`

Gradle includes the core plugin `java-gradle-plugin` to support **plugin authoring**:

```groovy
plugins {
    id 'java-gradle-plugin'
}
```

It supplies the Gradle API for Java/Groovy/Kotlin plugin code, generates **plugin descriptors**, and supports validation and TestKit. It differs from `java` or `application`, which are meant for production applications.

### 4.1. Why Are Plugin ID and `implementationClass` Needed?

A plugin development build typically declares:

```groovy
gradlePlugin {
    plugins {
        tracePlugin {
            id = 'com.example.trace'
            implementationClass = 'example.buildlogic.TracePlugin'
        }
    }
}
```

`tracePlugin` is the declaration name in Groovy DSL. The **actual plugin ID** is `com.example.trace`, requested by consumers in `plugins { }`. `implementationClass` is the fully qualified name of the Java class implementing `Plugin<Project>`.

Plugin descriptors inside the JAR (e.g. `META-INF/gradle-plugins/com.example.trace.properties`) map the ID to the implementation class. Gradle's `java-gradle-plugin` generates these descriptors automatically from `gradlePlugin.plugins`; you do not write properties files manually in the lab.

A single **plugin-build can register multiple plugin IDs**, including both Project and Settings types, as shown below.

### 4.2. Tasks Supporting Plugin Development

| Task | Purpose |
| --- | --- |
| `compileJava` | Compiles plugin implementation classes. |
| `pluginDescriptors` | Generates metadata mapping plugin ID → implementationClass. |
| `jar` | Packages plugin implementation and descriptors into a plugin JAR. |
| `validatePlugins` | Checks plugin tasks/transform types against validation rules, especially task property annotations. |
| `pluginUnderTestMetadata` | Generates classpath metadata for TestKit functional tests. |
| `test` | Runs unit/functional tests of the plugin build if a test framework is configured. |

`validatePlugins` **does not** execute every use case of a plugin; a plugin can pass validation while still registering tasks with buggy logic. TestKit is the proper place to execute build fixtures and assert real behavior.

## 5. Lab: An Included Plugin Build Providing Project + Settings Plugins

The complete sample project below uses **Java 17+** and Gradle **Groovy DSL**. The plugin build contains **two Java classes**, and the consumer contains a Java application. Once every file is created at its proper path/package, it runs with a compatible Gradle Wrapper/JDK without publishing the plugin.

**Expected outcomes:**

- Command `:app:pluginStatus` prints `plugin-status=loaded`.
- Command `:app:run` prints `Hello, composite!`.
- Command `:app:run --args="Team"` prints `Hello, Team!`.
- The Settings plugin sets an extra property that consumer settings verifies immediately after `plugins { }`.

### 5.1. Directory Tree

```text
consumer/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── app/
│   ├── build.gradle
│   └── src/main/java/example/app/Main.java
└── plugin-build/
    ├── settings.gradle
    ├── build.gradle
    └── src/main/java/example/buildlogic/
        ├── TracePlugin.java
        └── SettingsInfoPlugin.java
```

The Wrapper is generated via `gradle wrapper` or `gradle init` using a compatible Gradle version; it does not appear automatically just from creating build files. Gradle 9 requires at least Java 17 as the JVM running Gradle. Plugin code is compiled with `options.release = 17` in the lab.

### 5.2. File `consumer/settings.gradle`

```groovy
pluginManagement {
    includeBuild('plugin-build')
    repositories {
        gradlePluginPortal()
    }
}

plugins {
    id 'com.example.settings-info'
}

rootProject.name = 'consumer'
include 'app'

// Verify the local Settings plugin was applied.
assert extensions.extraProperties.get('pluginOrigin') ==
    'included-build'
```

Observe carefully:

- `pluginManagement` is at the **top of the file**, before settings `plugins { }`.
- `com.example.settings-info` is the **Settings plugin ID** registered by plugin-build; there is no `version '1.0.0'` in the request because the consumer uses a local plugin provider.
- `include 'app'` creates project `:app`; there is no `include 'plugin-build'`.
- `assert` confirms the plugin ran and set `pluginOrigin`. If the plugin implementation/version/path is wrong, the build fails during initialization/configuration rather than continuing into the app as if nothing happened.
- `gradlePluginPortal()` (the DSL method here is `gradlePluginPortal()`) handles external plugin resolution when needed. The lab plugin comes from the included build, not the Portal.

### 5.3. File `consumer/build.gradle`

```groovy
// Root project only manages structure; does not apply Java.
```

The file can contain just a comment; the root does not have to be a Java project. Do not apply `java` to the root merely because `:app` uses Java.

### 5.4. File `plugin-build/settings.gradle`

```groovy
rootProject.name = 'plugin-build'
```

This is the included build's own Settings. It maintains its own repositories/plugin policies and properties as the project grows; it does not automatically inherit `consumer/settings.gradle`.

### 5.5. File `plugin-build/build.gradle`

```groovy
plugins {
    id 'java-gradle-plugin'
}

group = 'example.buildlogic'
version = '1.0.0'

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

gradlePlugin {
    plugins {
        tracePlugin {
            id = 'com.example.trace'
            implementationClass =
                'example.buildlogic.TracePlugin'
        }

        settingsInfoPlugin {
            id = 'com.example.settings-info'
            implementationClass =
                'example.buildlogic.SettingsInfoPlugin'
        }
    }
}
```

**Meaning:**

1. `java-gradle-plugin` is a core Gradle plugin supporting plugin code compilation, descriptors, and TestKit.
2. `group/version` are artifact metadata in the included build and **do not** rename the plugin ID; consumers still request `com.example.trace`.
3. `options.release=17` targets Java 17 class bytecode without provisioning JDK 17 itself; the compiler and JVM running Gradle must be compatible.
4. `gradlePlugin.plugins` registers **two independent IDs** and two implementations. Declaration names like `tracePlugin` are neither class names nor requested IDs.
5. `implementationClass` must match the Java package/class; typos in casing or path cause Gradle to fail loading the class or throw `ClassNotFoundException`.
6. No `repositories { }` is needed in the baseline because the plugin only uses bundled Gradle APIs. When adding JUnit for testing or external plugin libraries, `plugin-build` needs its own repository.

### 5.6. Java Project Plugin: `TracePlugin.java`

**Path:** `plugin-build/src/main/java/example/buildlogic/TracePlugin.java`.

```java
package example.buildlogic;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class TracePlugin implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getTasks().register("pluginStatus", task -> {
            task.setGroup("verification");
            task.setDescription(
                    "Prints a marker from the included plugin build.");
            task.doLast(ignored ->
                    System.out.println("plugin-status=loaded"));
        });
    }
}
```

**Mechanism:**

- `Plugin<Project>` allows Gradle to apply the implementation to `:app`.
- `project.getTasks().register` registers a task **lazily**; avoid calling `create` eagerly.
- Task `pluginStatus` belongs to `:app` because the consumer requests the plugin in `app/build.gradle`.
- `setGroup("verification")` makes the task visible under `:app:tasks`.
- `doLast` prints a deterministic marker; the lambda does not capture `Project` inside the task action.
- The plugin **does not auto-apply to all consumer subprojects**; any project wanting the task must request/apply the plugin.

Plugin code **runs in the Gradle build environment**; it is not a class imported into `Main.java` of the app.

### 5.7. Java Settings Plugin: `SettingsInfoPlugin.java`

**Path:** `plugin-build/src/main/java/example/buildlogic/SettingsInfoPlugin.java`.

```java
package example.buildlogic;

import org.gradle.api.Plugin;
import org.gradle.api.initialization.Settings;

public final class SettingsInfoPlugin implements Plugin<Settings> {
    @Override
    public void apply(Settings settings) {
        settings.getExtensions()
                .getExtraProperties()
                .set("pluginOrigin", "included-build");
    }
}
```

The plugin:

- Implements `Plugin<Settings>`, not a Project plugin.
- Applies when consumer settings evaluates `plugins { id 'com.example.settings-info' }`.
- Sets extra property `pluginOrigin` on **Settings**, not on a subproject.
- Prints nothing to stdout, keeping `:app:pluginStatus` output clean.
- In real applications, a Settings plugin can manage plugin/repository policies, catalogs, settings extensions, and lifecycle callbacks; design it to avoid unsafe cross-Project model mutation.

If you put this ID into `app/build.gradle` attempting to apply it as a Project plugin, the target type is wrong. The plugin target type must match the **context where it is applied**.

### 5.8. File `consumer/app/build.gradle`

```groovy
plugins {
    id 'application'
    id 'com.example.trace'
}

application {
    mainClass = 'example.app.Main'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

`application` is a Gradle core plugin creating JavaCompile and the `run` task. `com.example.trace` is resolved from the included plugin build via settings pluginManagement, then registers `pluginStatus` on the app project itself. There is no `implementation project(':plugin-build')` or manual JAR copying.

### 5.9. Java Application: `Main.java`

**Path:** `consumer/app/src/main/java/example/app/Main.java`.

```java
package example.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String who = args.length == 0 ? "composite" : args[0];
        System.out.println("Hello, " + who + "!");
    }
}
```

This is a complete Java 17+ source file with a valid main method and no dependency on Gradle plugin code.

### 5.10. Running from `consumer` on Linux/macOS

```bash
./gradlew --version
./gradlew :app:tasks --all --console=plain
./gradlew -q :app:pluginStatus
./gradlew -q :app:run
./gradlew -q :app:run --args="Team"
./gradlew :plugin-build:validatePlugins --console=plain
```

**Stdout from task `pluginStatus` (one command):**

```text
plugin-status=loaded
```

**Java stdout from `:app:run` with no args (another command):**

```text
Hello, composite!
```

**Java stdout from `:app:run --args="Team"` (third command):**

```text
Hello, Team!
```

The three blocks above are outputs of **three independent commands**, not a single command printing all three. Gradle may emit additional messages for the daemon, task outcomes, build cache, and warnings. `-q` suppresses Gradle logging without altering the strings printed by the task/app.

Command `:plugin-build:validatePlugins` invokes a task in the **included build** using its build-tree task path. The validation task normally prints no Java application markers; rely on its exit code and build report rather than guessing stdout.

### 5.11. Running on Windows PowerShell

```powershell
.\gradlew.bat --version
.\gradlew.bat :app:tasks --all --console=plain
.\gradlew.bat -q :app:pluginStatus
.\gradlew.bat -q :app:run
.\gradlew.bat -q :app:run --args="Team"
.\gradlew.bat :plugin-build:validatePlugins --console=plain
```

Windows uses `gradlew.bat`. Gradle project/task paths and plugin IDs still use `:` or dots as shown; **do not** convert them to path separator `\`.

### 5.12. Testing a Live Plugin Source Edit

In `TracePlugin.java`, change:

```java
System.out.println("plugin-status=loaded");
```

to:

```java
System.out.println("plugin-status=updated");
```

Save the source and re-run:

```bash
./gradlew -q :app:pluginStatus
```

When the plugin build rebuilds/reuses properly, the task prints `plugin-status=updated`. No version bump in `app/build.gradle` or Maven publish is needed because the consumer uses the local included plugin provider.

**Note:** Gradle's cache reuses old outputs when inputs are unchanged; when you edit source, JavaCompile normally detects the modified file. If you still see the old marker, verify the right checkout/file, task path, source code, and build logs before wiping caches.

## 6. Lifecycle of Plugin Resolution in a Composite

```text
Consumer settings.gradle
    |
    v
pluginManagement.includeBuild('plugin-build')
    |
    +-- registers included plugin provider
    +-- plugin-build compiles/resolves when needed
    |
    v
Consumer settings plugins {}
    |
    +-- com.example.settings-info
    +-- apply SettingsInfoPlugin to Settings
    +-- set pluginOrigin = included-build
    |
    v
rootProject.name = 'consumer'; include 'app'
    |
    v
Consumer app/build.gradle
    |
    +-- apply core plugin application
    +-- apply included plugin com.example.trace
    +-- TracePlugin.apply(Project :app)
    +-- register :app:pluginStatus
    |
    v
Task execution
    |
    +-- :app:pluginStatus
          |
          v
    plugin-status=loaded
```

This is a **logical diagram**, not a byte-for-byte log transcript. Gradle can reuse plugin outputs/classes and configuration cache appropriately without rebuilding plugin-build unnecessarily.

### 6.1. Plugin Provider vs. Application Dependency

When the consumer writes:

```groovy
plugins {
    id 'com.example.trace'
}
```

Gradle resolves the plugin implementation and applies it to the build model. The plugin code **does not** become an `implementation` library on the Java app's runtime classpath. If the application wants to call a shared Java API from an included library build, design a separate **module dependency** using coordinates and substitution.

### 6.2. Project Build Files Do Not Inherit Build-Logic Configuration

An included build is an independent Gradle build. It can be built/tested standalone via `gradle -p plugin-build ...` or its own Gradle Wrapper if provided. However, it does not automatically inherit `repositories`, `libs.versions.toml`, `group`, or `gradle.properties` from the consumer.

For instance, the consumer having `mavenCentral()` in `app/build.gradle` does not enable plugin-build to download JUnit dependencies for tests. Plugin-build must declare repositories for itself.

### 6.3. Included Build Task Paths

From the consumer root, you can invoke:

```bash
./gradlew :plugin-build:compileJava
./gradlew :plugin-build:pluginDescriptors
./gradlew :plugin-build:validatePlugins
```

The name `plugin-build` in the task path is the **included build identity**. It does not allow calling `project(':plugin-build')` via the Project API.

To add an aggregate task on the consumer root:

```groovy
// consumer/build.gradle; optional addition not needed for the basic lab.
tasks.register('checkLocalPlugin') {
    dependsOn gradle.includedBuild('plugin-build')
            .task(':validatePlugins')
}
```

This is the dedicated Gradle API for an **included build task reference**. It creates an explicit task dependency; it is **not** required just for `plugins { }` to resolve the local plugin.

## 7. Precompiled Convention Plugins in `build-logic`: An Alternative

If the goal is standardizing `java`, `test`, repositories, or Java release across multiple modules, **precompiled script convention plugins** usually require less boilerplate than binary Java plugins.

**The approach below replaces the `plugin-build` lab**; do not paste settings/scripts from the two labs on top of each other.

### 7.1. Structure

```text
consumer/
├── settings.gradle
├── app/build.gradle
├── app/src/main/java/example/app/Main.java
└── build-logic/
    ├── settings.gradle
    ├── build.gradle
    └── src/main/groovy/
        └── java-conventions.gradle
```

### 7.2. Consumer `settings.gradle` in the Convention Alternative

```groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'consumer'
include 'app'
```

There is no longer `plugins { id 'com.example.settings-info' }` because this alternative only defines a Project convention plugin.

### 7.3. `build-logic/settings.gradle`

```groovy
rootProject.name = 'build-logic'
```

### 7.4. `build-logic/build.gradle`

```groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
```

`groovy-gradle-plugin` supports compiling **precompiled Groovy script plugins**. If the convention only applies core Gradle plugins, external dependency artifacts aren't needed yet, though repositories become useful once third-party plugins are introduced.

### 7.5. `build-logic/src/main/groovy/java-conventions.gradle`

```groovy
plugins {
    id 'java'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

From filename `java-conventions.gradle`, Gradle derives plugin ID **`java-conventions`**. For Groovy precompiled scripts, do not add a package declaration inside the file to form the ID like a Java class. A script `company-policy.settings.gradle` gets **Settings plugin scope** via the `.settings.gradle` suffix; `java-conventions.gradle` is a **Project plugin**.

### 7.6. `app/build.gradle` with the Convention

```groovy
plugins {
    id 'application'
    id 'java-conventions'
}

application {
    mainClass = 'example.app.Main'
}
```

Keeping `Main.java` from section 5.9, `./gradlew -q :app:run` prints `Hello, composite!`. No self-authored Java `Plugin<Project>` is required just to apply a few Java conventions.

### 7.7. Why Does Gradle Recommend `build-logic` Over Root Injection?

Instead of:

```groovy
// Antipattern in root build.gradle for large projects.
subprojects {
    apply plugin: 'java'
    tasks.withType(JavaCompile).configureEach {
        options.release = 17
    }
}
```

Let each subproject explicitly request `java-conventions`. Android/Docs/Platform modules that do not need Java can omit the convention. Build logic can be compiled/tested separately, reused across builds, reduces coupling, and makes Isolated Projects easier to adopt.

### 7.8. Settings Plugins in a Precompiled Script Build

When a Settings convention plugin is needed, use the `.settings.gradle` filename suffix in `src/main/groovy`, e.g. `security-policy.settings.gradle`. Consumers must register the build logic in **`pluginManagement.includeBuild`** before requesting `id 'security-policy'` in settings `plugins { }`.

Gradle gives a practical warning: a large included build-logic that must compile early to supply a Settings plugin can affect build configuration/caching performance. In large codebases, consider separating a small `settings-plugins` build from `build-logic` housing dozens of Project plugins.

## 8. Functional Testing with Gradle TestKit

Testing a plugin inside a real consumer catches issues, yet a plugin should also have **functional tests** spinning up build fixtures. Gradle **TestKit** provides `GradleRunner` to execute a Gradle build in a temporary directory, apply the plugin via `plugins { }`, and assert on outputs.

This section **extends the `plugin-build` Java lab from section 5**, and does not apply to the convention alternative in section 7.

### 8.1. Adding JUnit Dependencies to `plugin-build/build.gradle`

Append to the end of the file:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

**Rationale:**

- `java-gradle-plugin` automatically wires Gradle TestKit into test configurations by convention. Usually you **do not** need to add `testImplementation gradleTestKit()`; in custom builds, check the test classpath.
- JUnit Jupiter `5.11.4` provides `@Test` and the test engine; the BOM aligns JUnit module versions.
- `junit-platform-launcher` is included at test runtime for modern Gradle/JUnit Platform.
- `useJUnitPlatform()` enables the JUnit Platform runner for Gradle's Test task.
- `mavenCentral()` is the repository of **`plugin-build`**, not a repository inside the consumer.

### 8.2. Runnable Java Functional Test

Create `plugin-build/src/test/java/example/buildlogic/TracePluginFunctionalTest.java`:

```java
package example.buildlogic;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertTrue;

class TracePluginFunctionalTest {

    @TempDir
    Path testProjectDir;

    @Test
    void pluginRegistersExpectedTask() throws IOException {
        Files.writeString(
                testProjectDir.resolve("settings.gradle"),
                "rootProject.name = 'test-fixture'\n");

        Files.writeString(
                testProjectDir.resolve("build.gradle"),
                "plugins { id 'com.example.trace' }\n");

        BuildResult result = GradleRunner.create()
                .withProjectDir(testProjectDir.toFile())
                .withArguments("pluginStatus", "--stacktrace")
                .withPluginClasspath()
                .build();

        assertTrue(result.getOutput()
                .contains("plugin-status=loaded"));
    }
}
```

**Check carefully:**

1. `@TempDir` creates a temporary directory for the fixture without modifying the real consumer project.
2. `Files.writeString` is a Java 11+ API, supported on Java 17.
3. The two strings create `settings.gradle` and `build.gradle` for the fixture build; `\n` in Java strings emits a real newline.
4. The fixture requests exact plugin ID `com.example.trace` in `plugins { }`.
5. `GradleRunner.withPluginClasspath()` injects the classpath of the plugin under test. `java-gradle-plugin` generates this metadata, so there is no need to publish the plugin or call `includeBuild('plugin-build')` inside the fixture.
6. `BuildResult.getOutput()` holds the fixture build output; the assertion checks for the task marker.
7. This is a **functional test for the Project plugin**. To test a Settings plugin, the fixture must request it inside the settings plugins block and provide proper plugin resolution/classpath; do not treat testing the Project plugin as proof the Settings plugin was tested.

### 8.3. Running Tests/Validation from Consumer

```bash
./gradlew :plugin-build:test --console=plain
./gradlew :plugin-build:validatePlugins --console=plain
```

Windows:

```powershell
.\gradlew.bat :plugin-build:test --console=plain
.\gradlew.bat :plugin-build:validatePlugins --console=plain
```

With proper environment/plugin metadata/JUnit setup, **one TestKit functional test runs and passes**. Do not guess the exact line count of the Gradle test task stdout; in the test, the assertion verifies that fixture output **contains** `plugin-status=loaded`.

`validatePlugins` checks public task properties/annotations, transform contracts, and relevant plugin metadata rules; it **does not** test application logic end-to-end. A sound plugin pipeline runs both TestKit tests and validation.

### 8.4. TestKit with Different Gradle Versions

`GradleRunner` supports `withGradleVersion`. Example **fragment** when `testProjectDir` is already created and the fixture is written:

```java
GradleRunner.create()
        .withProjectDir(testProjectDir.toFile())
        .withGradleVersion("9.0")
        .withArguments("pluginStatus")
        .withPluginClasspath()
        .build();
```

This is not a standalone Java class, just an API illustration. Do not put a nonexistent `9.x` version string into code; use an actual Gradle version supported by your organization. TestKit may download the Gradle distribution if uncached. The Java runtime executing the test runner must be compatible with both the target Gradle version and the plugin bytecode under test.

## 9. Included Plugin Builds, Plugin Markers, and Publishing Later

### 9.1. Why Did the Lab Need No Version in the Consumer `plugins` Block?

```groovy
plugins {
    id 'com.example.trace'
}
```

In the lab, the plugin ID was registered in the included build via `gradlePlugin.plugins`, and the local plugin provider was registered via `pluginManagement.includeBuild`. The consumer does not have to publish a version to the Plugin Portal before requesting it.

Once a plugin is published, the Gradle Plugins DSL usually specifies ID and version:

```groovy
// ILLUSTRATIVE workflow for a published plugin, not the local lab.
plugins {
    id 'com.example.trace' version '1.0.0'
}
```

For a published plugin to resolve, you must publish the implementation artifact **and plugin marker metadata** per plugin publishing/Maven rules, along with configuring proper repositories and credentials. Do not assume `./gradlew :plugin-build:jar` means the plugin is published.

### 9.2. Plugin Marker vs. Implementation JAR

When resolving a published plugin from a plugin repository, Gradle searches for a marker artifact matching:

```text
com.example.trace:com.example.trace.gradle.plugin:<version>
```

The marker maps ID/version to the implementation JAR. When using a local included plugin build, however, Gradle obtains the plugin provider directly from plugin-build descriptors/metadata without requiring an external published marker.

Do not confuse the marker artifact with the `gradlePlugin.plugins.tracePlugin` declaration name: consumers only care about plugin ID `com.example.trace`.

### 9.3. When Should You Publish Instead of Including a Local Build?

Consider publishing when:

- Multiple repositories/teams need a stable released plugin.
- Consumer CI does not want to check out/compile plugin source.
- The organization requires signed/approved binaries, provenance, dependency locking, and release history.
- You want plugin versions independent of application versions.
- Plugin consumers live outside the workspace or outside the organization.

**Two separate workflows:** local development favors includeBuild; release consumption favors controlled published plugin versions. Avoid ambiguity (“I have local source, yet the build still uses a published release”) by inspecting settings plugin providers and actual plugin IDs.

## 10. `includeBuild` for a Library vs. a Plugin Provider

An included build can supply a **library module** via dependency substitution:

```groovy
rootProject.name = 'consumer'
include 'app'
includeBuild('../shared-library')
```

If the included library build declares `group='org.example'` and `name='shared-library'`, a consumer project can request the dependency:

```groovy
// app/build.gradle fragment; requires the Java plugin.
dependencies {
    implementation 'org.example:shared-library:1.0.0'
}
```

Gradle can substitute the external dependency with the corresponding project output from the included build when module coordinates match. This is **library dependency substitution** based on module coordinates, unlike how `plugins { id 'com.example.trace' }` loads plugin classes.

| Characteristic | Included library build | Included plugin build |
| --- | --- | --- |
| Consumer request | `implementation 'group:name:version'` | `plugins { id 'some.id' }` |
| Primary identifier | Module coordinates, variants. | Plugin ID and plugin implementation metadata. |
| Appropriate include | Top-level `includeBuild`. | `pluginManagement { includeBuild(...) }`. |
| Purpose | Use local library source instead of binary dependency. | Load local plugin source instead of published plugin. |
| Settings plugin | Not the default target. | Can supply it when included early in pluginManagement. |

**Nuance:** Gradle also allows top-level `includeBuild` to contribute Project plugins in many cases; do not claim it “never” works for plugins. However, for Settings plugins, the **proper and reliable** way is `pluginManagement.includeBuild` so it is registered before settings `plugins { }`.

## 11. Practical Limitations of Composite Plugin Builds

### 11.1. Configuration Isolation Between Builds

An included build does not automatically share repositories, plugin management, or version catalogs with the consumer. It has its own `settings.gradle` and `gradle.properties`. Project-defined properties from the consumer root `gradle.properties` are not automatically present in the included build, while CLI `-P` and `-D` follow invocation-level rules.

Thus, even if the consumer has:

```groovy
repositories {
    mavenCentral()
}
```

plugin-build can still fail to resolve JUnit if it hasn't declared repositories itself. Fix **`plugin-build/build.gradle`**, rather than adding random project repositories in the app.

### 11.2. Build Tree Identity and Namespace Conflicts

Composites require unique build paths. If the consumer has subproject `:plugin-build` while also having an included build named `plugin-build`, a namespace collision occurs. Choose unambiguous build names like `build-logic` or `settings-plugins`, or adjust the included build name via supported APIs when necessary.

### 11.3. Do Not Cross-Configure Projects of an Included Build

`project(':plugin-build')` **cannot** locate the included build from the consumer. To link a task, use:

```groovy
// Consumer root build.gradle, optional fragment.
tasks.register('checkPlugin') {
    dependsOn gradle.includedBuild('plugin-build')
            .task(':validatePlugins')
}
```

`gradle.includedBuild('plugin-build').task(':validatePlugins')` creates a supported task reference, not a Project object. This fragment is **not** required for plugin resolution to work: whenever the consumer needs plugin code, Gradle builds the required plugin artifacts automatically.

### 11.4. Gradle's Java/JVM vs. the Application's Java Target

A plugin binary executes **inside Gradle**. If a plugin is compiled to Java 21 bytecode while the Gradle Daemon JVM is Java 17, loading the plugin can throw `UnsupportedClassVersionError` as soon as settings or project plugins are applied. That is a **build-logic runtime** failure, not `Main.java`.

The lab sets `options.release=17` in both plugin-build and app, using a JDK compiler supporting `--release 17`. Yet setting Java release alone does not ensure the JDK exists; to require a specific toolchain major version, configure Java toolchains and an appropriate resolver.

### 11.5. Do Not Assume Offline Will Always Work

Even with local plugin source, plugin-build may still need to download JUnit, Groovy/Kotlin toolchains, or external library dependencies. The Wrapper may need to download the Gradle distribution on first run. `--offline` will not conjure uncached artifacts out of thin air. Distinguish plugin source resolution errors from third-party dependency download errors.

### 11.6. Controlling Concurrent CI Builds

Plugin-build is orchestrated within the composite invocation, yet it retains its own output directories/caches. Multiple concurrent Gradle invocations on **the same checkout/plugin-build directory** can collide on the same outputs, and composite build docs note limitations around concurrent shared builds. Use isolated workspaces per CI job or proper cache policies.

### 11.7. Settings Plugins Run Early and Have Broad Privileges

Included plugin source is **executable code** running during Gradle initialization/configuration, sometimes before the Java application ever builds. Never include untrusted plugin code on a runner holding signing keys/publishing tokens; verify Git commits, plugin dependencies, HTTPS repositories, credentials, and audit permissions.

A buggy Settings plugin can **fail the entire Gradle invocation before any application task starts**. If an error occurs during settings evaluation, check the plugin build before editing the Application plugin or Java sources.

### 11.8. `buildSrc`, `build-logic`, and Settings Plugin Builds

`buildSrc` is automatically recognized by Gradle and suits quick starts. An explicit `build-logic` included build establishes clearer boundaries, can be tested/versioned/published independently, and usually suits large multi-project builds. However, needing a Settings plugin early in pluginManagement can force `build-logic` to compile right at initialization; in large codebases, split out a **minimal settings plugin build** to reduce overhead.

## 12. Error-Based Troubleshooting Guide

| Message / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Plugin [id: 'com.example.trace'] was not found` | Wrong plugin ID, included plugin build unregistered, or bad plugin descriptors. | Check `pluginManagement.includeBuild`, `gradlePlugin.plugins.id`, implementationClass. |
| Settings plugin fails to resolve | Plugin build only included top-level after settings `plugins { }`. | Move include into `pluginManagement` at the top of settings. |
| `ClassNotFoundException` / implementation class missing | Wrong Java package, filename, class name, or compile failure. | Compare `implementationClass` against actual `package`/class; inspect descriptors. |
| `UnsupportedClassVersionError` | Plugin bytecode target newer than Gradle Daemon JVM. | Check `./gradlew --version`, compiler, plugin-build release/toolchain. |
| `:app:pluginStatus` missing | App did not apply `com.example.trace` or task renamed. | Check `app/build.gradle`, run `:app:tasks --all`. |
| Settings assert on `pluginOrigin` fails | Settings plugin not applied or wrong logic. | Check `SettingsInfoPlugin` and settings `plugins { }`. |
| `project(':plugin-build')` fails | Included build is not a subproject. | Use plugin ID or `gradle.includedBuild('plugin-build').task(...)`. |
| Plugin ID found yet wrong target | Applying `Plugin<Settings>` in app or Project plugin in settings. | Fix plugin scope or where it is requested. |
| `No such property 'implementation'` | App/module did not apply a Java plugin to create the bucket. | Apply the right plugin; do not use plugin-build as a module dependency. |
| TestKit cannot find plugin | Fixture lacks `plugins { }`, lacks `withPluginClasspath()`, or bad classpath metadata. | Check fixture, java-gradle-plugin, and TestKit setup. |
| TestKit cannot download dependencies | plugin-build lacks Maven Central or network is blocked. | Add `repositories { mavenCentral() }` inside plugin-build. |
| `validatePlugins` PASSES yet task behaves wrongly | Validation is not full logic testing. | Write TestKit functional tests with assertions. |
| `java-conventions` not found | Build-logic not included; wrong filename/source root or missing `groovy-gradle-plugin`. | Check `src/main/groovy/java-conventions.gradle`, settings includeBuild. |
| Build-logic cannot see `libs` catalog | Included build has separate settings. | Explicitly import catalog inside included build settings. |
| Consumer resolves plugin from Portal instead of local | Wrong ID/provider or settings include; published plugin exists with same ID. | Check plugin request, pluginManagement, and build logs rather than guessing from version. |
| Plugin compiles locally yet fails in CI | Different Gradle/JDK version, missing checkout, different network/caches. | Use Wrapper, verify plugin-build checkout, pin toolchain and repos. |
| `--offline` fails even with local plugin source | Wrapper/JUnit/third-party deps uncached. | Preseed/pin dependencies or allow controlled online build. |
| Included build name conflict | Build path collides with project path or another included build. | Rename namespace/directory or configure build identity. |
| Two CI jobs share checkout and corrupt outputs | Concurrency on shared build directory. | Use isolated workspaces. |

### 12.1. Practical Debugging Sequence

1. Run `./gradlew --version` to verify the Gradle JVM launches cleanly.
2. Check `consumer/settings.gradle`: is `pluginManagement.includeBuild` at the top with the right relative directory?
3. Check `plugin-build/settings.gradle`/`build.gradle`, plugin ID, `implementationClass`, and core `java-gradle-plugin`.
4. Run `./gradlew :plugin-build:classes` and `:plugin-build:pluginDescriptors` to verify the plugin build compiles.
5. Run `:plugin-build:validatePlugins` to check metadata and Gradle task property rules.
6. Check `app/build.gradle` requests `com.example.trace`, then run `:app:tasks --all`.
7. Run `:app:pluginStatus --info --stacktrace` when hunting execution exceptions.
8. Run `:plugin-build:test` to verify plugin behavior via TestKit and inspect reports.
9. Compare local vs. CI: Wrapper, JDK, Git checkout of included build, network/repositories, caches, permissions.
10. Fix the right phase: Settings plugin resolution differs from Project plugin configuration, which differs from task execution; never treat wiping all of Gradle User Home as a default fix.

## 13. Examples of Enterprise-Appropriate Design Decisions

### 13.1. Small Team, Plugins Only Apply a Few Conventions

Use `build-logic` with a precompiled script plugin `java-conventions.gradle`, applied explicitly by each module. Do not build a complex Java binary plugin just to set `options.release = 17` or `testLogging`.

### 13.2. Plugins Needing Custom Task Types, Extensions, Public APIs

Use `java-gradle-plugin` (Java/Groovy/Kotlin), design typed tasks with `@Input`/`@Output` annotations, Gradle Providers, and lazy task registration. Write TestKit functional tests and run `validatePlugins`.

### 13.3. Organizations with Multiple Settings Plugins

If a Settings plugin is applied while settings scripts evaluate, place the plugin build in `pluginManagement.includeBuild`. If build logic grows large, split out a small `settings-plugins` build to avoid compiling dozens of plugins just to apply initial policies.

### 13.4. Plugins Shared Across Independent Repositories

During plugin development, consumers use a local included build. For releases, publish verified plugin binaries/markers, pin versions in consumers, remove temporary local overrides, and follow release promotion/trust policies.

### 13.5. CI Requiring Clear Provenance

Release builds should record the Git commit of plugin-build, Gradle Wrapper version, JDK version, plugin IDs, source/build artifact hashes, and TestKit/`validatePlugins` results. Never assume local plugin source is trustworthy merely because it bypassed the Plugin Portal.

## 14. Practice Exercises

**Exercise 1 — Distinguishing builds:** Why is `plugin-build` not `:plugin-build`? Because `includeBuild` attaches a separate build rather than creating a consumer subproject.

**Exercise 2 — Settings plugin timing:** If you remove `pluginManagement.includeBuild` and place `includeBuild` after settings `plugins { }`, why does `com.example.settings-info` fail to resolve? Because the provider was not registered before the plugin request.

**Exercise 3 — Plugin ID:** In `gradlePlugin.plugins.tracePlugin`, what is the plugin ID? `com.example.trace`, not `tracePlugin` or `TracePlugin.java`.

**Exercise 4 — Two scopes:** Why does `SettingsInfoPlugin` not create `:app:pluginStatus`? It is a `Plugin<Settings>`, whereas the task is registered by a `Plugin<Project>`.

**Exercise 5 — CLI:** Run `./gradlew -q :app:pluginStatus`. Expect `plugin-status=loaded`. Edit the plugin source marker to `updated`, re-run, and explain local provider rebuilding.

**Exercise 6 — Java app:** Run `./gradlew -q :app:run --args="Team"`. The Java app prints `Hello, Team!`; the plugin project is not the main application.

**Exercise 7 — TestKit:** Why does `withPluginClasspath()` let the fixture request the local plugin without publishing? Because `java-gradle-plugin` supplies the plugin-under-test classpath to the runner.

**Exercise 8 — validatePlugins:** Does `validatePlugins` verify the runtime output of every plugin task? No; it validates plugin/task API properties and validation rules, so functional tests are still required.

**Exercise 9 — Precompiled scripts:** Where does plugin ID `java-conventions` come from? From `java-conventions.gradle` in the proper source root alongside `groovy-gradle-plugin`.

**Exercise 10 — Settings suffix:** Which suffix do precompiled Settings plugins use? `.settings.gradle` in Groovy DSL, not a standard `.gradle` Project plugin.

**Exercise 11 — Repositories:** The consumer declared Plugin Portal and Maven Central, so why did plugin-build fail to resolve JUnit? Because an included build has its own repositories.

**Exercise 12 — Library substitution:** Is `implementation 'org.example:shared-library:1.0.0'` with a top-level library includeBuild a plugin request? No; that is external dependency substitution.

**Exercise 13 — Build tree task:** Write a consumer task depending on `:plugin-build:validatePlugins` via the Gradle API. Hint: `gradle.includedBuild('plugin-build').task(':validatePlugins')`.

**Exercise 14 — Gradle JVM:** App source targets Java 17 while the plugin was compiled for Java 21; Gradle Daemon runs on Java 17. What error can appear when loading the plugin? `UnsupportedClassVersionError`, before the app even compiles.

**Exercise 15 — CI:** Design a pipeline checking out plugin-build, pinning Wrapper/JDK, running `:plugin-build:validatePlugins`, `:plugin-build:test`, `:app:pluginStatus`, `:app:run`, and archiving test reports/source revisions.

### Quick Quiz

1. **Must you publish a plugin before using an included plugin build?** No.
2. **Does `includeBuild` create a child project?** No.
3. **Where should a Settings plugin build be included?** Inside `pluginManagement`.
4. **Can one plugin build expose multiple IDs?** Yes.
5. **Which interface does a Project plugin implement?** `Plugin<Project>`.
6. **Which interface does a Settings plugin implement?** `Plugin<Settings>`.
7. **Does `java-gradle-plugin` generate plugin descriptors?** Yes.
8. **Which class does Gradle TestKit use to run fixtures?** `GradleRunner`.
9. **Should CLI `--include-build` replace settings `pluginManagement`?** Not for unpublished plugins in the plugins DSL.
10. **Are `pluginManagement.repositories` app dependency repositories?** No.
11. **Does an included build inherit the root `libs` catalog?** No.
12. **Is `buildSrc` automatically discovered by Gradle?** Yes.
13. **Which core plugin do precompiled Groovy script plugins use?** `groovy-gradle-plugin`.
14. **Where must a Project convention plugin be applied?** In each project that wants the conventions.
15. **Can `validatePlugins` replace TestKit?** No.
16. **Can an included plugin build contain a Settings plugin?** Yes, when included early enough.
17. **Is the plugin implementation class automatically added to the app runtime classpath?** No.
18. **Must the plugin build target a JDK compatible with the JVM running Gradle?** Yes.
19. **Does a local workflow require checking out the plugin build's source?** Yes.
20. **Should unreviewed plugin code be included in CI holding secrets?** No.

## 15. Official Sources

- **Gradle — Composite Builds (Included Builds):** plugin builds in `pluginManagement`, Settings/Project plugin handling, build boundaries, task references, library substitutions, and limitations: https://docs.gradle.org/current/userguide/composite_builds.html
- **Gradle — Plugin Management:** plugin requests and plugin repositories: https://docs.gradle.org/current/userguide/plugins_intermediate.html
- **Gradle — Plugins:** `java-gradle-plugin`, `gradlePlugin`, scopes: https://docs.gradle.org/current/userguide/plugins.html
- **Gradle — Gradle Plugin Development Plugin:** pluginDescriptors, pluginUnderTestMetadata, validatePlugins: https://docs.gradle.org/current/userguide/java_gradle_plugin.html
- **Gradle — Testing Build Logic with TestKit:** `GradleRunner`, `withPluginClasspath`, functional testing: https://docs.gradle.org/current/userguide/test_kit.html
- **Gradle — Testing Plugins:** manual testing via included plugin build: https://docs.gradle.org/current/userguide/testing_gradle_plugins.html
- **Gradle — Precompiled Script Plugins:** `groovy-gradle-plugin`, plugin ID, Settings plugin filename suffix: https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html
- **Gradle — Convention Plugins:** shared build logic with convention plugins instead of root injection: https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html
- **Gradle — Best Practices for Structuring Builds:** included `build-logic` and optimizing Settings plugins: https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html
- **Gradle — Build Lifecycle:** initialization, settings pluginManagement, Settings plugin requests, and project configuration: https://docs.gradle.org/current/userguide/build_lifecycle.html
- **Gradle API — PluginManagementSpec.includeBuild:** official support for included builds supplying Settings/Project plugins: https://docs.gradle.org/current/javadoc/org/gradle/plugin/management/PluginManagementSpec.html

**Conclusion:** A **plugin development build** is an independent Gradle build containing plugin code and descriptors, not a subproject of the consumer. Declaring **`pluginManagement { includeBuild('plugin-build') }`** allows Gradle to resolve plugin IDs from local source **before evaluating Settings plugins**, while also supplying Project plugins in `build.gradle` without publishing artifacts. Choose `java-gradle-plugin` for binary plugins and TestKit for testing; choose `groovy-gradle-plugin` with precompiled convention scripts when merely sharing build conventions. Never confuse plugin IDs with module coordinates, target scopes with classpaths, or included builds with subprojects.
