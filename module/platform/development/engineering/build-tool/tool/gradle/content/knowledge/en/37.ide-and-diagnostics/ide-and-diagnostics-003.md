# Gradle Sync, Dependency Downloading, and Distinguishing Them from Task Execution

## 1. Three Operations That Look Similar but Serve Different Purposes

A Java 17 project is opened in IntelliJ IDEA or Android Studio. The IDE displays **Syncing Gradle project**, followed by **Downloading dependencies**, and then reports **Gradle sync finished**. A developer assumes the program has already been built and tested, yet when clicking **Run**, Gradle proceeds to execute `compileJava`, `classes`, `run`, or download additional JARs.

This can be completely normal. Three activities must be distinguished:

1. **IDE Gradle sync / reload / import**: The IDE asks Gradle for a project model so it can display modules, source roots, classpaths, language levels, tasks, project dependencies, and other information the IDE needs.
2. **Dependency resolution / downloading**: Gradle selects modules/versions/variants, reads metadata, and may download POMs, Gradle Module Metadata, JARs, sources/Javadoc, toolchains, or plugins. This **can happen during sync**, or later when a task is requested.
3. **Gradle task execution**: Gradle builds the task graph and runs requested tasks such as `compileJava`, `test`, `jar`, `run`, or an IDE-specific preparation task.

A successful sync **does not prove the application compiled cleanly, tests passed, or a JAR was created**. Conversely, a Gradle CLI command might resolve dependencies and complete compilation while the IDE still displays import errors due to mismatched model settings or IDE Gradle JVM.

This lesson belongs to the **IDE and Diagnostics** section of the **Gradle Build Tool** module, focusing on the practical question: **is it syncing, downloading dependencies, or executing tasks — how do you tell, and how do you troubleshoot at the right layer?**

### 1.1. Learning Outcomes

After this lesson, you will be able to:

- Explain the role of the **Gradle Tooling API** and how IDEs synchronize the Gradle project model.
- Distinguish **initialization, configuration, and execution** from IDE import phases and network downloads.
- Understand why downloading dependencies **does not mean** `compileJava`/`test` has run.
- Know that **some import processes may request tasks**, such as code-generation/preparation tasks or IDE/plugin-specific work.
- Understand repository scopes: `pluginManagement.repositories`, `dependencyResolutionManagement.repositories`, project `repositories`, and legacy `buildscript.repositories`.
- Distinguish downloading the Gradle Wrapper distribution, plugins, library artifacts, dependency metadata, `-sources.jar`, `-javadoc.jar`, and Java toolchains.
- Use `--offline`, `--refresh-dependencies`, `--info`, `dependencies`, and `dependencyInsight` accurately.
- Know when `--rerun-tasks`, `--no-build-cache`, `--stop`, or deleting IDE caches **will not solve** dependency resolution errors.
- Diagnose plugin not found, could not resolve, missing variant, proxy/TLS/authentication, Gradle JVM/toolchain mismatch, and model import failures.
- Build a runnable Gradle Java 17 project with an external Maven dependency to verify the difference between sync, resolution, task actions, and the main method.
- Distinguish **IDE Build/Run** delegated to Gradle from the **IDE native compiler/test runner**.
- Design a checklist to reduce risks when syncing multi-project builds and switching between local and CI environments.

## 2. Three-Layer Model: IDE, Gradle, and Repository

A simplified diagram:

~~~text
IntelliJ IDEA / Android Studio
  |
  | Sync / Reload project
  v
Gradle Tooling API client
  |
  | queries model (projects, source sets, classpath, tasks...)
  v
Gradle build engine / Daemon
  |
  +--> Initialization:
  |      settings.gradle.kts, include projects
  |
  +--> Configuration:
  |      build.gradle.kts, apply plugins, register tasks
  |
  +--> Model query:
  |      resolve configurations needed by IDE
  |      construct model of source roots, modules, dependencies
  |
  +--> May request tasks before/with model query
  |      depending on IDE, plugins, and import mechanism
  |
  +--> Repository resolution (if needed):
         plugin marker / POM / .module / JAR / sources / Javadoc
           |
           v
         Gradle dependency caches
~~~

When a developer selects **Run Gradle task**, the IDE can also use the Tooling API, but this time the request targets **task execution**. The Tooling API supports both **querying models** and **running builds**; therefore, you cannot deduce "Tooling API = no tasks executed".

### 2.1. What Is IDE Sync?

In a Gradle-linked project, sync typically aims to:

1. Read the list of root and subprojects.
2. Identify source sets (e.g., `src/main/java`, `src/test/java`).
3. Retrieve dependencies to build editor classpaths and task classpaths.
4. Retrieve Java language level / toolchain metadata.
5. Retrieve generated source roots, resources, tasks, and project relationships.
6. Update the project/module representation inside the IDE.
7. Enable code completion, class imports, navigation, and inspections.
8. Populate Gradle tasks in the Gradle tool window.

The button name varies by IDE/version: **Sync Gradle Project**, **Reload All Gradle Projects**, **Load Gradle Changes**, or in Android Studio typically **Sync Project with Gradle Files**.

### 2.2. What Is Dependency Resolution?

In Gradle, `dependencies { implementation("group:module:version") }` **declares a requirement**; it does not necessarily download the JAR at declaration time. When a configuration such as `compileClasspath` or `runtimeClasspath` is **resolved**, Gradle:

- Selects appropriate repositories.
- Locates module metadata (Maven POM or Gradle Module Metadata).
- Resolves the transitive graph and version/variant constraints.
- Picks the required artifacts by attributes.
- Downloads missing metadata/artifacts into the cache, if network access is permitted.
- Reuses the Gradle User Home dependency cache on subsequent runs.

The IDE may request resolved compile/test classpaths during import. Thus **sync can download library JARs without running `compileJava`**.

### 2.3. What Is Task Execution?

A Gradle task contains actions to carry out concrete work, for example:

~~~text
:compileJava  -> invokes the Java compiler when needed
:test         -> executes JUnit/TestNG tests
:jar          -> produces the project JAR
:run          -> runs the Java main class
:dependencies -> generates a dependency report
:help         -> prints Gradle help
~~~

A subtle point: `./gradlew dependencies` **does execute a reporting task**, while also potentially resolving the dependency graph. It **does not** compile the application. So do not equate "a task executed" with "code was built".

### 2.4. One IDE Action Can Do All Three

The Tooling API allows the IDE to query a model and, when requested, schedule preparatory tasks. For instance, source generation may need to run so the IDE can recognize generated source roots. Some plugins intentionally resolve dependencies or perform I/O during **configuration**, making sync logs resemble task execution. Inspect **task paths/outcomes and stacktraces** rather than only looking at a progress bar labeled "Sync".

## 3. Relationship to Gradle's Three Lifecycle Phases

Gradle typically progresses through:

| Phase | What Gradle Does | Can Sync Encounter It? |
| --- | --- | --- |
| **Initialization** | Locates settings/root project, includes projects | Yes |
| **Configuration** | Evaluates build scripts, applies plugins, creates/configures task model | Yes |
| **Execution** | Executes scheduled task actions | Possibly, depending on the invocation |
| **Model query** | Tooling API reads/maps the model needed by the IDE | Core focus of sync |
| **Dependency resolution** | Resolves classpaths, plugin dependencies, artifacts when requested | Can appear across multiple stages |

**Model query** and **dependency resolution** are not official "fourth and fifth phases" of the Gradle build lifecycle; the table indicates activities commonly seen **alongside** the three standard phases.

### 3.1. Initialization Can Fail Before Any Task Is Seen

Example:

~~~kotlin
// settings.gradle.kts
rootProject.name = "sync-demo"
include(":api", ":app")
~~~

If an included project path is wrong or a settings plugin cannot be resolved, sync can fail early. Running `:app:compileJava` will also fail when Gradle cannot initialize the build.

### 3.2. Configuration Can Have Side Effects

An anti-pattern:

~~~kotlin
// Should not be used in a real build
println("Configuring project: " + project.path)
~~~

This line can run when the IDE queries the model **before any task actions execute**. If a build script writes:

~~~kotlin
val data = java.net.URL("https://example.org/data").readText()
~~~

at top-level configuration, sync can even make network requests **unrelated to dependency repositories**. That is why build logic should avoid network/disk side effects during configuration and rely on the Provider API and lazy tasks.

The two snippets above are **illustrative anti-patterns**, not part of the runnable lab project later in this lesson.

### 3.3. Task Registration Differs from Task Execution

~~~kotlin
tasks.register("greet") {
    doLast {
        println("TASK_ACTION_EXECUTED=YES")
    }
}
~~~

When Gradle evaluates the script, the `greet` task is **registered**. `doLast` runs only if the task is placed in the task graph and Gradle executes it. Sync can display the `greet` task in the IDE without `TASK_ACTION_EXECUTED=YES` ever appearing.

### 3.4. Watch Out for the Configuration Cache

If `org.gradle.configuration-cache=true` and a cache entry is reused, Gradle may skip configuration on subsequent invocations. Not seeing a configuration `println` **does not prove sync did not run**, nor does it prove a task executed. For experiments observing configuration, use a controlled `--no-configuration-cache` invocation.

## 4. Why Does Sync Often Trigger Downloads?

### 4.1. The IDE Needs External Libraries to Support the Editor

To know where `org.apache.commons.lang3.StringUtils` lives, the IDE needs compiled library artifacts or a valid classpath model. When a project declares a Maven dependency that is not yet cached, Gradle may contact Maven Central during IDE sync.

Similarly, if a Kotlin or Android plugin supplies a model requiring additional components, Gradle can resolve them during import.

### 4.2. Download Timing Is Not Fixed

A declared dependency may be resolved:

- When Gradle applies a plugin/script and the plugin eagerly resolves a configuration.
- When the Tooling API/IDE requests a model containing resolved classpaths.
- When `:dependencies`/`:dependencyInsight` produces a report.
- When `:compileJava` needs JARs on the compile classpath.
- When `:test`/`:run` needs runtime artifacts.
- When the IDE requests **sources/Javadoc** downloads.
- When an artifact transform or source generator requests artifacts.

Thus "the first sync downloads, the second sync does not" may simply be due to a warm cache, not because Gradle stopped managing dependencies.

### 4.3. Downloading **Metadata** Differs from Downloading **JARs**

A Maven module may consist of:

~~~text
group: org.apache.commons
name: commons-lang3
version: 3.17.0

Metadata:
  commons-lang3-3.17.0.pom
  Gradle Module Metadata if published by the repo
Artifact:
  commons-lang3-3.17.0.jar
Optional editor artifacts:
  commons-lang3-3.17.0-sources.jar
  commons-lang3-3.17.0-javadoc.jar
~~~

Gradle can read metadata to construct the dependency graph without needing to download the JAR payload yet. Running `dependencies --configuration runtimeClasspath` does not guarantee all JARs of the configuration have been materialized. The `compileJava` task or a model needing file paths can trigger downloading them.

### 4.4. Plugin JARs Differ from Application Library JARs

A Gradle plugin such as `com.example.tooling` may be resolved when the build script applies the plugin during **configuration**, prior to `compileJava`. A library `implementation("org.apache.commons:commons-lang3:3.17.0")` belongs to the project's dependency graph.

A plugin can execute code during the configuration phase, create tasks/DSL extensions, and add dependencies. Do not edit project `repositories { mavenCentral() }` when the real error is a missing plugin marker in `pluginManagement.repositories`.

### 4.5. Sources and Javadoc for the IDE

IDEs have options to download source attachments and documentation. Having `-sources.jar` or `-javadoc.jar` in the cache helps the IDE navigate source code instead of decompiled classes; it **does not mean Gradle has compiled the application**.

Some libraries do not publish source or Javadoc artifacts; missing sources may affect only in-IDE reading, not compilation. Inspect the severity (error vs. warning) and task statuses before treating it as a build failure.

## 5. Distinguishing Five Common Download Categories

| Category | Triggers | Typical Cache/Path | Where to Look on Failure |
| --- | --- | --- | --- |
| **Gradle distribution** | Wrapper needs an uninstalled version | `~/.gradle/wrapper/dists/` | `gradle-wrapper.properties`, distribution URL, TLS/proxy |
| **Gradle plugin** | `plugins { id(...) version ... }` | Gradle dependency caches | `pluginManagement.repositories`, plugin marker |
| **Project dependency** | Compile/runtime/test classpath resolution | `~/.gradle/caches/modules-2/` | `dependencyResolutionManagement` or project repositories |
| **IDE sources/Javadoc** | Attach sources/docs request | Gradle/IDE artifact caches | Source artifact availability, IDE setting |
| **Java toolchain** | JDK 17/21 launcher/compiler requested | Toolchain provisioning locations | JDK installation, toolchain resolver, Gradle JVM requirements |

The path `~/.gradle` is the default Gradle User Home on Unix-like OSes; it changes when `GRADLE_USER_HOME` is configured and on Windows. Do not assume all downloads are stored inside project `build/`.

### 5.1. Wrapper Download

If the project has:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.0-bin.zip
~~~

in `gradle/wrapper/gradle-wrapper.properties`, the Wrapper may download the **Gradle distribution ZIP**. This is not a `group:module:version` library dependency and cannot be fixed with `--refresh-dependencies`.

The URL/version above is only an **example of a valid distribution**; real projects should pin a tested Gradle Wrapper version and protect checksums where appropriate.

### 5.2. Plugin Resolution

If a build script has:

~~~kotlin
plugins {
    id("org.example.some-plugin") version "1.2.3"
}
~~~

and the plugin repository does not have this ID/version, you may see "Plugin ... was not found". This snippet **illustrates a fake ID**, not a runnable dependency. When reading the error, check the plugin ID/marker, repository URL, and plugin version — do not edit Java source imports.

### 5.3. Project Dependency Resolution

Real example:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

Gradle fetches the external module from the declared Maven repository. If metadata is found but no variant matches the requested attributes (JVM target, usage, capabilities, etc.), you may see **No matching variant** instead of a pure HTTP/download error.

### 5.4. Java Toolchain Auto-Provisioning

If a project requires a Java 17 toolchain while the machine only has JDK 21, Gradle can look for a Java 17 installation or provision one via a configured toolchain resolver. `No matching toolchains found` is not by default a Maven library error.

### 5.5. Maven Central Is Not Where the Gradle Wrapper Fetches Its ZIP

Wrapper distribution downloads use the Wrapper's distribution URL; Maven Central resolves libraries. Corporate proxy/firewall settings may apply similarly at the network layer, but **repository configuration and caches are separate layers**.

## 6. Repositories: Placing Them in the Right Scope

Gradle has multiple repository scopes; confusing them is a very common reason sync fails even when network connectivity is healthy.

### 6.1. Repository for Plugins

In `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}
~~~

This is where Gradle looks for plugins declared via `plugins { id("...") version "..." }` under the plugin resolution mechanism. Core plugins like `id("java")` or `id("application")` are bundled with the Gradle distribution and do not require downloading external plugin markers over the network.

### 6.2. Repository for Libraries

Also in `settings.gradle.kts`:

~~~kotlin
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

This declares Maven Central for **project dependencies**; it does not automatically resolve external Gradle plugins if the plugin repository is not configured properly.

### 6.3. Placing Project Repositories in the Build Script

If repositories are not centralized in settings:

~~~kotlin
repositories {
    mavenCentral()
}
~~~

in `build.gradle.kts` is standard. Do not put the same repository in multiple scopes thinking Gradle will resolve faster. In organizations enforcing `RepositoriesMode.FAIL_ON_PROJECT_REPOS`, adding project repositories triggers a failure **by policy**.

### 6.4. Centralizing with FAIL_ON_PROJECT_REPOS

A commonly used settings configuration:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(
        RepositoriesMode.FAIL_ON_PROJECT_REPOS
    )
    repositories {
        mavenCentral()
    }
}
~~~

If a subproject or plugin subsequently adds `repositories { ... }`, the build will fail with a message about the repositories mode. This is not Maven Central being down; policy forbids project-level repository additions. The settings file in the lab in Section 9 follows this same principle.

### 6.5. `buildscript.repositories` Is a Different Mechanism

Legacy plugin/dependency classpath:

~~~kotlin
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath("org.example:legacy-build-plugin:1.0.0")
    }
}
~~~

is a **non-runnable** snippet because the GAV is illustrative. It configures the classpath for running legacy build scripts; it does not replace `pluginManagement.repositories` or project `implementation` repositories.

### 6.6. Repository Order and Content Filters

If two repositories contain the same module GAV with different artifacts, order, repository identity, and cache behavior matter. Gradle uses repository metadata caching and **repository stickiness**: an artifact already resolved from repo A will not automatically switch to repo B in every situation. For corporate repositories, use content filtering / exclusive content and clear artifact publishing policies to prevent dependency confusion.

Do not put `mavenLocal()` at the top of every project just for "fast sync": local Maven may hold snapshot or test artifacts different from production CI and cause hard-to-reproduce bugs.

## 7. Dependency Cache: Why Are Subsequent Runs Faster with Fewer Downloads?

Gradle caches metadata and artifacts in Gradle User Home, typically:

~~~text
~/.gradle/
├── caches/
│   ├── modules-2/
│   │   ├── files-2.1/
│   │   └── metadata-*/
│   └── (other Gradle caches)
├── daemon/
└── wrapper/dists/
~~~

This is a **high-level descriptive tree**, not an immutable layout across all Gradle versions. Project `.gradle/`, `build/`, and IDE `.idea/` are separate locations.

### 7.1. Why Cache Does Not Mean "Never Touches the Network"

Gradle caching has rules for:

- Fixed versions (e.g., `3.17.0`).
- Dynamic versions (e.g., `1.+`).
- Changing versions/artifacts (e.g., some Maven `-SNAPSHOT`s).
- Repository metadata.
- Missing-module / negative lookups.
- Checksums / artifact identities.

Gradle can revalidate metadata based on TTL or `--refresh-dependencies`. If a recent sync already downloaded everything, a second sync performs less network traffic, yet changing versions, repositories, or configuration will still trigger requests.

### 7.2. Default TTL for Dynamic/Changing Modules

Per Gradle dependency caching docs, **dynamic versions and changing modules** are cached by default for roughly 24 hours. Shorter refresh intervals can be tuned via resolution strategy.

Example:

~~~kotlin
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor(10, "minutes")
    resolutionStrategy.cacheChangingModulesFor(4, "hours")
}
~~~

This is an **optional configuration fragment**, not part of the runnable lab project. Short TTLs increase repository/network requests; for CI and releases, prefer fixed versions and dependency locks rather than dynamic versions hoping to "always stay fresh".

### 7.3. `--offline`

The command:

~~~bash
./gradlew compileJava --offline
~~~

tells Gradle to use cached dependencies and avoid querying remote repositories for dependency resolution. If a required module or JAR is absent from the corresponding cache, the build fails.

**Important:** `--offline` does not mean "ignore dependencies" or "synthesize artifacts"; nor does it allow a brand-new project without cached buildscripts, plugins, or toolchains to suddenly compile.

### 7.4. `--refresh-dependencies`

The command:

~~~bash
./gradlew compileJava --refresh-dependencies
~~~

forces Gradle to re-evaluate and revalidate dependency resolution state against repositories. **It does not force re-downloading every JAR byte-for-byte** if server checksums and metadata show the artifacts are unchanged. So do not judge whether the option "worked" by counting HTTP downloads.

### 7.5. Should `--offline` and `--refresh-dependencies` Be Combined?

Generally they should not be combined as a "sync fix recipe": `--offline` forbids remote lookups, while `--refresh-dependencies` aims to revalidate with repositories. Choose **one goal**: offline reproducibility or online refresh/diagnostics.

### 7.6. Do Not Delete `~/.gradle` as Your First Fix

Deleting Gradle User Home wipes dependency caches, Wrapper distributions, daemon state, and can affect user-local properties. It does not fix wrong credentials or repository URLs, can make sync slow, and destroys diagnostic evidence.

Better: read the root cause, try a targeted `--refresh-dependencies` when metadata is suspected stale, check Gradle repo URLs, proxy/TLS, and the exact requested dependency.

## 8. Sync Does Not Equal Build; Build Does Not Equal Sync

### 8.1. Behavior Comparison Table

| Activity | Configures Project? | May Download Dependencies? | Executes Task Actions? | Produces App JAR / Test Results by Default? |
| --- | --- | --- | --- | --- |
| IDE **Sync / Reload** | Yes | Yes | Possibly if requested by IDE/plugin | Not by default |
| `./gradlew help` | Yes | Possibly (plugins/buildscript) | Yes, task `help` | No |
| `./gradlew tasks` | Yes | Possibly | Yes, reporting task `tasks` | No |
| `./gradlew dependencies` | Yes | Yes, graph resolution | Yes, reporting task `dependencies` | No |
| `./gradlew compileJava` | Yes | Yes, compile classpath | Yes, compiler task when needed | Classes; does not create JAR/tests by default |
| `./gradlew test` | Yes | Yes, test runtime | Yes (compile/test graph) | Test results; may also build classes/JAR per graph |
| `./gradlew jar` | Yes | Yes, when compile needed | Yes | JAR on success |
| `./gradlew run` | Yes | Yes, runtime classpath | Yes, `JavaExec` | Runs app, does not verify tests pass |
| IDE **Build Project** | Depends on delegate settings | Depends | IDE compiler or Gradle tasks | Depends on IDE/delegation |

The word **"Possibly"** is deliberate. Tooling API sync can query a model without scheduling user tasks, yet an IDE or tooling plugin may schedule tasks before or alongside the model query. Do not treat "sync never runs tasks" as an absolute rule.

### 8.2. Gradle `help` Still Executes a Task

When you run:

~~~bash
./gradlew help
~~~

Gradle executes the `help` task. It is suitable for checking Gradle project initialization and configuration **without compiling the application**, though it is not "zero tasks".

### 8.3. Dry Run Does Not Mean Zero Dependency Resolution

~~~bash
./gradlew build --dry-run
~~~

Gradle constructs the task graph and skips task actions of the requested tasks. It still initializes and configures; plugins or build logic can still resolve dependencies during configuration. Dry-run shows **which tasks would run**, does not replace IDE model import, and does not prove the build or tests pass.

### 8.4. UP-TO-DATE / FROM-CACHE Is Still Task Graph Execution

If `compileJava` shows:

~~~text
> Task :compileJava UP-TO-DATE
~~~

Gradle evaluated the task in the execution graph and did not need to run the compiler action. If it shows:

~~~text
> Task :compileJava FROM-CACHE
~~~

Gradle restored outputs from the Build Cache. Both cases differ from IDE sync merely importing the model without requesting the compile task.

### 8.5. What Does Task Execution Look Like in IDE Logs?

Look for indicators such as:

~~~text
> Task :compileJava
> Task :test
> Task :generateSources
> Task :run
~~~

These are example task paths. An IDE action can produce similar task logs if it invokes the Tooling API to run them. If you only see metadata downloads or Gradle model setup, do not assume `:test` ran.

## 9. Runnable Java 17 Lab: Deliberately Producing Three Distinct Signals

This project demonstrates:

1. An **external Maven dependency** that can be resolved/downloaded during IDE sync.
2. A **configuration marker** message that prints only when `-PtraceConfiguration=true` is enabled (to observe configuration).
3. A **task-action marker** message that appears only when the explicit `probeTaskExecution` task runs.
4. An **application stdout** line that appears only when `run` invokes the Java main method.
5. A JDK-only probe to test `javac/java` independently.

The project includes a JUnit Jupiter test to show that successful sync **does not mean tests passed**.

### 9.1. Directory Structure

~~~text
sync-or-build-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    ├── main/
    │   └── java/
    │       └── dev/example/sync/
    │           ├── App.java
    │           └── StandaloneProbe.java
    └── test/
        └── java/
            └── dev/example/sync/AppTest.java
~~~

Requirements: JDK 17, a Gradle version supporting Java 17, and Maven Central reachable on the first run or dependencies already cached. Because this new project does not yet include a Wrapper, examples use `gradle` on `PATH`; for team/CI usage, generate and commit a Wrapper at an organization-tested version.

### 9.2. Complete `settings.gradle.kts`

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(
        RepositoriesMode.FAIL_ON_PROJECT_REPOS
    )
    repositories {
        mavenCentral()
    }
}

rootProject.name = "sync-or-build-lab"
~~~

- `pluginManagement`: scope for **non-core plugins** (the lab uses only the core Application plugin).
- `dependencyResolutionManagement.repositories`: scope for Apache Commons Lang and JUnit.
- `FAIL_ON_PROJECT_REPOS`: settings is the repository source of truth; the project does not add `repositories { }`.
- `rootProject.name`: IDE model name and project name.
- No hardcoded JDK URLs or credentials.

`RepositoriesMode` is a Gradle Kotlin DSL type available in settings scripts of modern Gradle versions supporting centralized repositories.

### 9.3. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("application")
}

group = "dev.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")

    testImplementation(
        platform("org.junit:junit-bom:5.11.4")
    )
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly(
        "org.junit.platform:junit-platform-launcher"
    )
}

application {
    mainClass.set("dev.example.sync.App")
}

tasks.test {
    useJUnitPlatform()
}

if (
    providers.gradleProperty("traceConfiguration").orNull == "true"
) {
    logger.lifecycle("CONFIGURATION_MARKER=YES")
}

tasks.register("probeTaskExecution") {
    group = "verification"
    description = "Prints a marker when this task action runs"
    doLast {
        println("TASK_ACTION_MARKER=YES")
    }
}
~~~

Explanation:

- `application` is a Gradle **core plugin**, so no plugin marker download from the Plugin Portal is needed.
- `java.toolchain=17` selects the compiler/launcher for project tasks; the Gradle daemon JVM can be a different JDK as long as the Gradle version supports it.
- `options.release=17` restricts the Java language/API target and bytecode.
- `implementation` declares **Commons Lang 3.17.0**, a real Maven Central artifact used in `App.java`.
- JUnit dependencies serve `test`; not all of them are necessarily downloaded at declaration time.
- `application.mainClass` defines the Java main invoked by `run`.
- `traceConfiguration` is an **opt-in marker**. When the property is enabled and Gradle actually evaluates the build script, the logger prints one line. Do not treat this as production logging practice; it is solely a learning probe.
- `tasks.register` does not run the task action; `doLast` prints only when `probeTaskExecution` is requested.
- No top-level network I/O or eager `configurations...resolve()` calls.

### 9.4. `src/main/java/dev/example/sync/App.java`

~~~java
package dev.example.sync;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String formatted(String text) {
        return "SYNC_DEMO=" +
                StringUtils.upperCase(text, Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(formatted("gradle sync"));
    }
}
~~~

`StringUtils.upperCase(String, Locale)` comes from Commons Lang. This is the **proof point requiring the external dependency artifact** to compile `App.java`. The Java standard library alone does not include `org.apache.commons.lang3.StringUtils`.

### 9.5. `src/main/java/dev/example/sync/StandaloneProbe.java`

~~~java
package dev.example.sync;

public final class StandaloneProbe {
    private StandaloneProbe() {
    }

    public static void main(String[] args) {
        System.out.println("STANDALONE_JAVA_MAIN=YES");
    }
}
~~~

This is a Java 17-compatible JDK-only program. It helps compare **running `javac/java` directly** against Gradle sync without manually locating JAR paths in the Gradle cache.

### 9.6. `src/test/java/dev/example/sync/AppTest.java`

~~~java
package dev.example.sync;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class AppTest {
    @Test
    void formatsLabelUsingExternalLibrary() {
        assertEquals(
                "SYNC_DEMO=GRADLE SYNC",
                App.formatted("gradle sync")
        );
    }
}
~~~

This test only runs when `test` is requested via CLI/IDE Gradle delegation or an action that actually schedules it. Simply opening or syncing the project does not verify the test passes.

### 9.7. Command A: Querying Only Basic Gradle Model / Task List

~~~bash
gradle help --console=plain
gradle tasks --all --console=plain
~~~

The first command runs the `help` task; the second runs the `tasks` reporting task. Neither requests `compileJava`/`run`. Gradle may still resolve **buildscript/plugin** dependencies required for configuration. Since the lab uses the core `application` plugin, no external binary Gradle plugin download is needed.

### 9.8. Command B: Observing Configuration Without Running App

~~~bash
gradle -PtraceConfiguration=true help \
    --no-configuration-cache --console=plain
~~~

On Windows PowerShell, enter on one line:

~~~powershell
gradle -PtraceConfiguration=true help --no-configuration-cache --console=plain
~~~

When `build.gradle.kts` is evaluated with the property enabled, the log prints:

~~~text
CONFIGURATION_MARKER=YES
~~~

This signals that configuration code ran. The `help` task also runs to display help. Neither `TASK_ACTION_MARKER=YES` nor `SYNC_DEMO=GRADLE SYNC` appears because neither the custom task nor the application was requested.

### 9.9. Command C: Requesting Only the Dependency Report

~~~bash
gradle dependencies --configuration compileClasspath \
    --console=plain
~~~

This runs the `dependencies` **report task**, resolving the dependency graph of `compileClasspath`. You will see `org.apache.commons:commons-lang3:3.17.0` when resolution succeeds.

**Do not conclude with certainty that the entire Commons Lang JAR was downloaded** solely from the dependency tree; depending on how the report/model query behaves, needing the artifact bytes may happen afterward.

### 9.10. Command D: Actually Compiling Java

~~~bash
gradle compileJava --console=plain
~~~

On the first compile, Gradle needs the Commons Lang JAR on the compile classpath so `javac` can resolve `StringUtils`. If not yet cached, this clearly triggers fetching the artifact from Maven Central. On subsequent runs without source changes, `compileJava` may report `UP-TO-DATE` or `FROM-CACHE` depending on state.

Check output:

~~~text
build/classes/java/main/dev/example/sync/App.class
build/classes/java/main/dev/example/sync/StandaloneProbe.class
~~~

`.class` files appear only after successful compilation, not as guaranteed proof of an IDE sync.

### 9.11. Command E: Running the Explicit Task Action

~~~bash
gradle probeTaskExecution --quiet
~~~

**Exact stdout** of the task, with `traceConfiguration` unset:

~~~text
TASK_ACTION_MARKER=YES
~~~

Neither `App.java` nor JUnit tests are requested. If IDE sync does not run this task, you will not see this marker; however, that **does not prove IDE sync ran no other tasks**.

### 9.12. Command F: Running the Java Application

~~~bash
gradle run --quiet
~~~

**Exact stdout** of the lab's Java main:

~~~text
SYNC_DEMO=GRADLE SYNC
~~~

This runs the `run` task and whatever dependencies are needed so the application has compiled classes and its runtime classpath. Java main **does not run automatically just because Gradle sync succeeded**.

### 9.13. Command G: Running JUnit

~~~bash
gradle test --console=plain
~~~

When JUnit dependencies are available, `test` executes the test runner and test methods, producing results/reports under `build/test-results/test` and `build/reports/tests/test` per conventions. Tests do not run when only `dependencies --configuration compileClasspath` is requested.

### 9.14. Command H: Building the JAR

~~~bash
gradle jar --console=plain
~~~

Produces the project JAR, for example:

~~~text
build/libs/sync-or-build-lab-1.0.0.jar
~~~

The JAR built by core Java/Application plugins typically **does not embed the external Commons Lang runtime JAR**. When run via `gradle run`, Gradle places the dependency on the runtime classpath. Do not run `java -jar build/libs/...jar` and conclude sync is broken if no Main-Class or fat-JAR dependencies were configured.

### 9.15. Command I: Without Gradle — Standalone `javac`/`java`

From `sync-or-build-lab`, Linux/macOS:

~~~bash
mkdir -p manual-out
javac --release 17 -d manual-out \
    src/main/java/dev/example/sync/StandaloneProbe.java
java -cp manual-out dev.example.sync.StandaloneProbe
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force manual-out | Out-Null
javac --release 17 -d manual-out src\main\java\dev\example\sync\StandaloneProbe.java
java -cp manual-out dev.example.sync.StandaloneProbe
~~~

**Exact stdout**:

~~~text
STANDALONE_JAVA_MAIN=YES
~~~

This example only compiles and runs the JDK-only `StandaloneProbe.java`; it **does not** validate Gradle sync, dependency resolution, or JUnit. If you manually run `javac App.java` without passing the Commons Lang JAR via `--class-path`, the compiler will report a missing package — that is a missing external classpath in the manual `javac` command, not proof that Gradle resolved wrongly.

## 10. Bringing the Lab into IntelliJ IDEA / Android Studio

### 10.1. Importing the Project

1. Open the IDE and choose to open the `sync-or-build-lab` directory.
2. The IDE detects `settings.gradle.kts` and `build.gradle.kts` as a Gradle build.
3. Choose the appropriate Gradle distribution: prefer the **Wrapper** if the repository commits one, instead of an arbitrary IDE-bundled Gradle version.
4. Choose a **Gradle JVM** (a JDK supported by the Gradle Wrapper/version).
5. Trigger **Sync / Reload Gradle Project**.
6. Open the Gradle/Build tool window and inspect the source sets, external libraries, and tasks.

Because the lab uses a Maven Central dependency, the first import may download Commons Lang and JUnit metadata or JARs. Enabling offline mode before caching can cause it to fail.

### 10.2. What to Look For After Sync

The IDE typically shows:

~~~text
Modules / source roots:
  src/main/java
  src/test/java

External libraries:
  Commons Lang 3.17.0
  JUnit Jupiter/Platform dependencies

Gradle tool window:
  application/run
  build/compileJava
  verification/test
  verification/probeTaskExecution
  help/tasks
  help/dependencies
~~~

This is an **illustration of task/IDE presentation groups**, not a fixed UI tree across all IDEs and versions. The Gradle IDE model may display tasks under different categories.

### 10.3. Does Clicking Sync Run `App.main`?

In the default lab, the goal of sync is model import, so there is **no reason for `App.main` to run**. When the IDE has no special task hooks configured, you will not see `SYNC_DEMO=GRADLE SYNC` in the sync output.

However, IDEs and plugins can be configured with **Tasks Activation / After Sync** or custom model builders to run preparatory tasks. Always inspect **Gradle Build output / task paths** rather than claiming sync never runs any tasks.

### 10.4. Is Build/Run Delegated to Gradle or Handled by the IDE?

In IntelliJ IDEA, settings are typically under:

~~~text
Settings / Preferences
  -> Build, Execution, Deployment
  -> Build Tools
  -> Gradle
~~~

Here you will find options such as **Build and run using: Gradle / IntelliJ IDEA** and **Run tests using: Gradle / IntelliJ IDEA** (labels vary by IDE release).

- If **Gradle** is selected, Build/Run/Test can invoke Gradle tasks.
- If **IntelliJ IDEA** is selected, the IDE compiler/runner can execute code without invoking the corresponding Gradle tasks.
- If you run a **Gradle task run configuration** from the tool window, that is an explicit Gradle task request.
- Do not take classes compiled by the IDE as proof that the Gradle `:compileJava` task ran.

### 10.5. Sync/Reimport Can Trigger Automatically When Files Change

The IDE can reload automatically when build scripts or settings change, according to **Auto-Reload / Sync after changes** settings. Do not confuse auto-sync after editing `build.gradle.kts` with auto-build after editing `App.java`; they respond to different kinds of changes.

### 10.6. After Sync Task Hooks

IntelliJ IDEA has a **Tasks Activation** feature to run Gradle tasks at points like Before Build or After Sync. When enabled, a sync can trigger task execution configured by the developer or team. With Android, Kotlin, or code-generation plugins, preparatory tasks can also be requested by model import.

Therefore, diagnostics must check the IDE's task activation list and logs before asking "Why did clicking Sync run `:generate...`?".

## 11. IntelliJ Gradle JVM Differs from the Project Java Toolchain

These two configurations are related yet distinct:

| Setting | Effect |
| --- | --- |
| **Gradle JVM** in IDE | JVM running the Gradle build engine/daemon |
| **Gradle Wrapper version** | Gradle distribution used |
| **Java toolchain** in `build.gradle.kts` | JDK for `javac`, tests, and tools per tasks |
| `JavaCompile.options.release` | Java language/API/bytecode target |
| IDE **Project SDK** | JDK for the editor and IDE native build/runner per settings |
| IDE **language level** | Syntax and inspections in the editor |

Valid example:

~~~text
IDE Gradle JVM: JDK 21
Gradle Wrapper: version supporting Java 21
Project toolchain: JDK 17
Java bytecode target: 17
IDE Project SDK: JDK 17
~~~

Changing the Gradle JVM can start a new daemon and trigger an IDE re-sync, without necessarily changing the compiled target. Changing Project SDK does not modify `java.toolchain` in the Gradle build; on reimport, the Gradle model can continue dictating module SDK and language-level settings.

### 11.1. Unsupported Gradle JVM Error

If the Gradle Wrapper does not support the JVM chosen in the IDE, sync can fail before resolving application dependencies. Check the Gradle [compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html) for your exact version. Do not try to fix this by editing `implementation("...")` or deleting the Gradle dependency cache.

### 11.2. Toolchain Provisioning Differs from Dependency Resolution

If Java toolchain 17 does not exist, Gradle may report no matching toolchain found. In environments with a configured toolchain resolver, Gradle can download the JDK. This is not downloading Maven Commons Lang; inspect JDK installations, toolchain settings, and Gradle JVM criteria.

### 11.3. Terminal vs. IDE Can Use Different Gradle User Homes

If the IDE uses a different `GRADLE_USER_HOME` or Gradle user home path than the terminal, one side may have the Maven cache while the other does not. When terminal `./gradlew compileJava --offline` passes yet IDE Offline Work fails, compare Gradle User Home, JDK/Wrapper, and repository settings before blaming an IDE bug.

## 12. Dependency Graphs and Configurations

### 12.1. `implementation` Is Not Directly a Resolvable Classpath

With Java plugins:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

`implementation` is typically a **declarable dependency bucket**, not a configuration to resolve directly. Gradle provides resolvable configurations such as `compileClasspath` and `runtimeClasspath`.

### 12.2. `compileClasspath` vs. `runtimeClasspath`

- `compileClasspath`: dependencies needed to compile main sources.
- `runtimeClasspath`: dependencies needed to run the application.
- `testCompileClasspath`: dependencies needed to compile test sources.
- `testRuntimeClasspath`: dependencies needed to run tests.

These configurations can have different versions, variants, and dependencies. The IDE model may resolve more than one configuration to provide editor support for tests.

### 12.3. Inspecting a Configuration's Graph

~~~bash
gradle dependencies --configuration compileClasspath
gradle dependencies --configuration runtimeClasspath
gradle dependencies --configuration testRuntimeClasspath
~~~

Each command runs the **`dependencies` reporting task** and prints the tree for that configuration. When a library does not appear on `compileClasspath` yet appears on `runtimeClasspath`, check `runtimeOnly` vs. `implementation` instead of manually adding the JAR in the IDE.

### 12.4. Why Was a Particular Version Selected?

~~~bash
gradle dependencyInsight \
    --dependency commons-lang3 \
    --configuration runtimeClasspath
~~~

`dependencyInsight` shows the dependency selection path and reasons where Gradle supports it. Specify the right configuration; an artifact conflict in `testRuntimeClasspath` may not show up if you only inspect `compileClasspath`.

### 12.5. The `dependencies` Task Is Not the Same as Downloading JARs

`dependencies` typically inspects module metadata/graphs, whereas `compileJava` needs the actual compiled JAR bytes. Thus:

~~~text
gradle dependencies --configuration compileClasspath
      -> usually enough to see the version graph
gradle compileJava
      -> needs Java classes on the compile classpath
~~~

**Note:** depending on plugins, models, and attributes, a reporting task can also trigger artifact resolution; do not treat "metadata only" as an absolute rule. Conversely, Gradle can serve JARs from cache without making network requests even when `compileJava` runs.

### 12.6. Dependency Constraints and Locking

If a team uses version catalogs, platforms/BOMs, dependency constraints, or dependency locking, the version displayed by the IDE is the **resolved version**, not necessarily the literal version written next to the dependency declaration. Before concluding the IDE picked the "wrong version", run `dependencyInsight` and check locks/constraints.

## 13. Offline Mode and Refresh Dependencies in the IDE

### 13.1. IDE Offline Work

IntelliJ and Android Studio typically offer an **Offline Work** toggle in Gradle settings or the tool window (UI varies by version). Semantically, it instructs Gradle to operate offline during resolution.

If a required plugin, BOM, JAR, or metadata is missing from the Gradle User Home cache, sync can fail. Switch back online and sync when permitted—**do not** drop in dummy JARs to silence the IDE error.

### 13.2. CLI `--offline`

~~~bash
gradle compileJava --offline
~~~

Used to test whether the build works using the existing cache. Passing means all dependencies needed by that invocation resolved offline. It **does not** prove a fresh build with an empty Gradle User Home will work offline.

### 13.3. `--refresh-dependencies`

~~~bash
gradle compileJava --refresh-dependencies
~~~

Used when dependency metadata or dynamic/changing artifacts are suspected stale. Gradle revalidates against repositories; **it does not necessarily re-download every JAR if checksums are unchanged**. If the environment is in Offline Work mode, you may need to go online before refreshing.

### 13.4. IDE Actions and CLI Flags Are Separate Paths

Some IDEs have a reload/refresh project button and a separate refresh dependencies option. **Reload project** primarily re-imports the model; it is not necessarily equivalent to CLI `--refresh-dependencies`. When you must be sure dependencies are refreshed, run the CLI command with the explicit flag or verify the exact IDE Gradle options.

### 13.5. `--rerun-tasks` Does Not Fix the Dependency Graph

~~~bash
gradle test --rerun-tasks
~~~

forces task actions to re-execute regardless of up-to-date state, yet does not "update resolved dependency versions to newer releases" the way `--refresh-dependencies` does. If repository metadata is wrong or a version is missing, rerunning tasks will still fail.

### 13.6. `--no-build-cache` Does Not Disable the Dependency Cache

~~~bash
gradle build --no-build-cache
~~~

disables the **task output cache** for that invocation, not the Gradle external module dependency cache. To diagnose remote dependency issues, check `--offline`/`--refresh-dependencies` and repositories, not merely disabling the Build Cache.

### 13.7. `--stop` Is Not Refresh Dependencies Either

~~~bash
gradle --stop
~~~

stops Daemons of the same Gradle version to reset process state; it **does not clear the Maven dependency metadata or JAR cache**. If plugin or dependency resolution still fails, address the repo, JDK, network, or cache at the proper layer.

## 14. Reading Sync Errors by Where They Occur

### 14.1. "Plugin [id: ...] was not found"

If the error is:

~~~text
Plugin [id: 'com.example.tool', version: '1.0.0'] was not found
~~~

this is an example log with a fake plugin ID. Check:

1. Does the plugin ID/version exist?
2. Does `pluginManagement.repositories` point to the right plugin repository?
3. Has the plugin marker/POM been published?
4. Is the IDE/Gradle in offline mode?
5. Are repository authentication, proxy, and TLS working?
6. Does the Wrapper version support the plugin?
7. Is the plugin namespace blocked by repository content filtering?

Do not edit `dependencyResolutionManagement.repositories` expecting a plugin marker to appear when the scope is wrong.

### 14.2. "Could not resolve ..."

Example:

~~~text
Could not resolve org.apache.commons:commons-lang3:3.17.0
~~~

Check the Maven Central repo URL, requested GAV/version, Gradle offline state, credentials/proxy/DNS/TLS, repository policies, and metadata. If the dependency exists on Maven Central yet the build uses an exclusive corporate repository, check whether the corporate mirror has synced that artifact.

### 14.3. "No matching variant ..."

This is usually an **attribute/variant compatibility problem**, not an "incomplete JAR download". Check requested configuration, usage, JVM target, capabilities, Gradle Module Metadata, and publisher variants. `--refresh-dependencies` will not make an incompatible producer variant compatible.

### 14.4. "Unsupported class file major version"

Inspect the Gradle JVM, plugin bytecode, Kotlin DSL compiler/plugin compatibility, Java toolchain target, and Gradle Wrapper. Do not assume `java { toolchain=17 }` forces the Gradle engine to run on JDK 17.

### 14.5. "PKIX path building failed" or TLS

An error like:

~~~text
javax.net.ssl.SSLHandshakeException
~~~

can be caused by the certificate chain, corporate TLS inspection/proxy, or JDK truststore. Check URLs, SSL interception policies, and the exact JVM truststore. **Do not** disable certificate validation or add `allowInsecureProtocol` indiscriminately just to "fix sync".

### 14.6. 401/403

The repository may require credentials or lack sufficient permissions. Distinguish:

- **401 Unauthorized**: missing or invalid token/credentials.
- **403 Forbidden**: identity denied permission or blocked by repository policy.
- **404 Not Found**: module/artifact/path does not exist at that endpoint; servers may also mask permission errors as 404.
- **429 Too Many Requests**: rate limit; needs retry/backoff/mirror policy.
- **Timeout/DNS**: network/proxy/firewall/service health.

Never print passwords into debug logs. Use Gradle credential providers, environment variables, or Gradle User Home per team policy.

### 14.7. Sync Succeeds but IDE Imports Are Still Red

Possible reasons:

- IDE index has not finished updating.
- Module/source root mapping is wrong.
- Test vs. main source sets are misidentified.
- IDE native compiler classpath differs from the Gradle classpath.
- SDK/language-level mismatch.
- Generated source roots are not yet registered/updated.
- The IDE is holding a stale model or unlinked Gradle project.
- The dependency version does not actually contain the expected class.

Use `gradle compileJava` to separate Gradle compilation from IDE indexing/UI. If CLI compile passes while the IDE is red, inspect IDE Gradle model/index logs; do not start by deleting `~/.gradle`.

### 14.8. Sync Fails but CLI Build Passes

Compare:

- IDE Gradle JVM vs. terminal `JAVA_HOME`.
- Wrapper vs. IDE-local Gradle distribution.
- Different Gradle User Home paths.
- IDE Offline Work.
- IDE-specific model or initialization scripts.
- Plugin compatibility with Tooling API model builders.
- After Sync task hooks.
- Proxy environment variables and credentials.
- IDE version or Gradle integration bugs.

If environments match precisely and the CLI passes while sync fails, the issue may lie in the IDE Tooling API/model integration rather than Java sources.

### 14.9. "Could not resolve all files for configuration ..."

Read the **configuration name** in the error, such as `:compileClasspath` or `:testRuntimeClasspath`. If `testRuntimeClasspath` is missing the JUnit launcher, main source compilation may still pass. Do not conclude the whole project cannot compile based on a test configuration error.

### 14.10. Gradle Sync Hangs for a Long Time

Possible causes:

- Repository timeout or slow metadata requests.
- Plugin/buildscript dependency resolution.
- Daemon JVM startup, GC, or memory pressure.
- Large IDE Tooling API model import.
- Build script network I/O or eager dependency resolution.
- Included builds / composite builds.
- Artifact transforms or source generation tasks.
- IDE indexing after the Gradle model sync completes.

Check CPU/network processes, the Build/Sync tool window, daemon logs, Gradle `--info`, and task paths to pinpoint **which layer is active**, rather than killing the daemon right away.

## 15. Five-Minute Diagnostic Procedure

When someone says "Gradle sync is stuck loading":

### Step 1 — Record the Exact Action

- Is it **Open/Reload Gradle Project**?
- Is it **Build Project**?
- Is it **Run a Gradle task**?
- Or is the IDE merely **Indexing**?

Capture the **error message/task path** and the IDE build window, not just a spinning progress indicator.

### Step 2 — Check Toolchain and Wrapper

~~~bash
gradle --version
java -version
~~~

If the project has a Wrapper, prefer:

~~~bash
./gradlew --version
~~~

Compare with the Gradle JVM and Wrapper settings in the IDE. If versions mismatch, note the difference before debugging dependencies.

### Step 3 — Check Basic Gradle Configuration

~~~bash
./gradlew help --stacktrace --console=plain
~~~

This tests initialization and configuration (via the `help` reporting task), **without guaranteeing compile/test**. If it fails at `settings.gradle.kts` or plugin application, resolve that first.

### Step 4 — Inspect the Failing Configuration's Dependency Graph

~~~bash
./gradlew dependencies \
    --configuration compileClasspath \
    --console=plain
~~~

If the failure is in test runtime, switch to `--configuration testRuntimeClasspath`. Avoid dumping every configuration unnecessarily.

### Step 5 — Determine Version Selection

~~~bash
./gradlew dependencyInsight \
    --dependency commons-lang3 \
    --configuration runtimeClasspath \
    --console=plain
~~~

Use the real module and configuration; this diagnoses module dependencies, not plugin marker lookups.

### Step 6 — Try the Minimal Task

~~~bash
./gradlew compileJava --stacktrace --console=plain
~~~

If compilation passes while IDE sync fails, focus on the IDE model, SDK, and Tooling API rather than Java source code.

### Step 7 — Increase Verbosity Selectively

~~~bash
./gradlew help --info --stacktrace --console=plain
~~~

`--debug` can expose extensive network and auth details in logs; only use it if policy allows and you know how to scrub output.

### Step 8 — Try Online Refresh When Stale Metadata Is Suspected

~~~bash
./gradlew compileJava --refresh-dependencies
~~~

Only do this when the cause fits (changing/dynamic/stale metadata). If the error is 401 or a missing repository, refreshing will not fix it.

### Step 9 — Compare IDE Settings with CLI

Check:

- Gradle JVM.
- Distribution/Wrapper.
- Offline Work.
- Gradle User Home.
- Auto Reload / Tasks Activation.
- Proxy / IDE HTTP settings.
- IDE Build/Run delegation.

### Step 10 — Check Actual Outputs

Check `build/classes/java/main`, `build/test-results/test`, `build/libs`, and Gradle task logs. If only sync ran without requesting compile/test, these directories may not exist yet — **that is not an error**.

## 16. Multi-Project Builds: Sync Typically Imports the Entire Model

A settings file:

~~~kotlin
rootProject.name = "multi-lab"
include(":api", ":app", ":integration")
~~~

The IDE's Gradle tool window generally imports the whole project graph, not just the module open in the editor. When running:

~~~bash
./gradlew :app:compileJava
~~~

Gradle executes the tasks required for `:app` and its dependencies. When running:

~~~bash
./gradlew :api:dependencies \
    --configuration runtimeClasspath
~~~

Gradle resolves the dependency graph specifically for `:api`.

### 16.1. Importing the Whole Graph ≠ Building All Modules

The IDE needs to know about modules to set up navigation and source roots. It may resolve models across many modules, yet it does not compile and test every project by default.

### 16.2. Why Can Multi-Project Sync Be Slow?

- Many build scripts, plugins, or included builds.
- Eager configuration causing network or disk I/O.
- IDE needing multiple source sets or configuration variants.
- Composite build substitution.
- Generated sources and task-based model preparation.
- Downloading sources/Javadoc for many dependencies.
- Kotlin DSL script classpath and indexing.

Remedies include lazy task configuration, configuration cache where compatible, repository caching, and trimming model work — not merely increasing heap size or deleting caches.

### 16.3. Do Not Edit `.idea` to Replace Gradle Source of Truth

The IDE persists the imported model in local workspace files, while build scripts and settings remain the primary source for a Gradle-linked project. If you add a dependency only via IDE Project Structure and then re-sync, Gradle import can overwrite the IDE-only change. Declare `dependencies` and repositories in Gradle source files.

## 17. Build Script Plugins, Kotlin DSL, and IDE Indexing

### 17.1. Why Does Kotlin DSL Sync Download Extra Items?

With `build.gradle.kts`, the IDE needs support for Kotlin DSL type-safe accessors and the script classpath. Sync may:

- Resolve plugins and buildscript dependencies.
- Compile/evaluate Kotlin build scripts.
- Construct the Gradle model.
- Update editor resolution and DSL completion.

This is **build logic and tooling work**, not necessarily compiling application `src/main/java`.

### 17.2. IDE Indexing Is a Separate Activity

After Gradle model import reports success, the IDE may still index JARs and source files and construct its symbol database. IDE progress saying "Indexing..." does not mean Gradle is running `compileJava`. If the Gradle Sync log shows done while the editor is still loading symbols, check IDE indexing status and library attachments.

### 17.3. Plugin Code Can Slow Down Sync

A custom Gradle plugin might look like:

~~~kotlin
class ExamplePlugin : Plugin<Project> {
    override fun apply(project: Project) {
        // Runs when the plugin is applied to the project
    }
}
~~~

This is an **illustrative snippet** requiring appropriate imports and build logic if compiled. `apply(project)` executes during configuration, meaning sync can execute that code. If a plugin makes network requests or resolves configurations eagerly inside `apply`, sync slows down.

Keep plugin configuration lazy, avoid arbitrary `configuration.resolve()` during plugin application, and defer expensive work to task actions with declared inputs and outputs.

### 17.4. KSP/KAPT/Android/Code Generation

Some plugins and IDE integrations require generated sources and may request specialized tasks during sync. Read the actual task names (such as `generate...` or `prepare...`); do not assume all background Gradle activity is a bug, though you should verify it is necessary, cacheable, and free of unintended side effects.

## 18. Gradle Daemon, Caches, and IDE Model Cache

Frequently confused caches:

| Cache/Process | Purpose | Example |
| --- | --- | --- |
| Gradle **Daemon JVM** | Reuses JVM, JIT, and loaded classes | `gradle --status` |
| Gradle **dependency cache** | Metadata and JARs of external modules | `~/.gradle/caches/modules-2` |
| Gradle **Build Cache** | Outputs of cacheable tasks | `org.gradle.caching=true` |
| **Configuration Cache** | Reuses configuration and task graph | `--configuration-cache` |
| **IDE indexes/model** | Code insight, navigation, imported project state | IDE-managed files/caches |
| Gradle **Wrapper cache** | Gradle distributions | `~/.gradle/wrapper/dists` |

### 18.1. Why Doesn't `--stop` Re-Download Dependencies?

`gradle --stop` only stops daemon processes of the matching Gradle version; it does not delete artifact caches. A subsequent sync may start a new daemon while reusing cached JARs.

### 18.2. Why Doesn't `--refresh-dependencies` Run Tests?

`--refresh-dependencies` affects only resolution state during that invocation. If the command is:

~~~bash
gradle help --refresh-dependencies
~~~

Gradle runs the `help` task (and plugin/model resolution if needed) and **does not automatically run `test`**.

### 18.3. Why Doesn't Deleting `.idea` Fix a Gradle Repository?

`.idea` holds IDE data; Gradle dependency repositories and caches belong to Gradle configuration. If a repository URL is wrong or a JAR does not exist, invalidating IDE caches will not create the artifact. Touch IDE caches only after proving the model/index is stale and understanding the impact.

### 18.4. Why Doesn't Deleting Project `build/` Re-Download Everything?

`build/` stores build outputs and reports; external dependency JAR caches typically live in Gradle User Home. `gradle clean` removes build outputs, yet Gradle can still use cached external libraries on the next build.

## 19. Reproducing Offline Work Errors Safely

The lab uses Maven Central. To study behavior without breaking your local environment:

1. Run `gradle compileJava` online so the cache can be populated.
2. Run `gradle compileJava --offline`.
3. If it passes, remember: that only proves **the required dependencies existed in the cache used by that invocation**.
4. Do not delete `~/.gradle` to simulate an error: that destroys user-wide data.
5. To test a genuinely cold cache, use an isolated, intentional **temporary `GRADLE_USER_HOME`** and a test workspace; clean up that temporary path afterward if appropriate.

### 19.1. Illustrative Command with a Separate Gradle User Home

Linux/macOS:

~~~bash
GRADLE_USER_HOME="$PWD/.gradle-lab-home" \
    gradle --offline compileJava
~~~

With a fresh Gradle User Home, offline compilation may fail due to missing cached artifacts, Gradle toolchains, or plugins. With a globally installed Gradle, the command proceeds up to the dependency step if the distribution and JDK are already present. **Do not assume a guaranteed outcome** if the environment already holds artifacts or the home is not truly empty.

PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = (Join-Path (Get-Location) ".gradle-lab-home")
try {
    gradle --offline compileJava
}
finally {
    Remove-Item Env:GRADLE_USER_HOME -ErrorAction SilentlyContinue
}
~~~

These snippets explain **cache isolation**, without requiring deletion of the cache folder afterward. With the Wrapper, a new Gradle User Home also needs to obtain the Gradle distribution; `--offline` governs dependency resolution, so do not assume the Wrapper distribution already exists in a brand-new home.

## 20. When Does Sync Actually Need Tasks?

### 20.1. IDE Model Builders Can Request Preparatory Tasks

The Tooling API supports **build actions** and `forTasks(...)` for cases where an IDE wants tasks to run before retrieving the model. Per current Gradle Tooling API documentation, if `forTasks(...)` is not called (or passed null), the model action can skip task execution; if tasks are scheduled, they execute as part of the invocation.

This explains why many IDE/plugin syncs only import the model, while certain imports execute tasks such as codegen or preparing test fixtures.

### 20.2. Not Every Task Is Compile or Test

An import might run a diagnostic or source-generation task without running `:test`, `:jar`, or `:run`. When investigating, observe **task paths and outcomes** rather than merely counting tasks.

### 20.3. Configuration Side Effects Differ from Task Actions

A plugin can download resources right inside `apply(Project)` without creating a task entry. That is **configuration-time I/O**; even without seeing `> Task ...` lines, sync can consume substantial network and CPU. Well-designed plugins minimize side effects and prefer lazy resolution.

### 20.4. Configuring Tasks Activation / After Sync Intentionally

If a team configures the IDE to run `generateApi` automatically after sync, document clearly:

- Which task runs.
- Why it is needed before the editor uses generated files.
- Output directories.
- Whether it is cacheable/up-to-date.
- Whether it requires network access or credentials.
- Whether task failure fails the import.
- Whether it causes side effects or starts a server/background process.

Do not leave developers thinking sync is read-only if the IDE setup intentionally runs tasks that modify the filesystem.

## 21. A Test Matrix to Distinguish Causes

| Experiment | Expected Signal | What Must Not Be Inferred |
| --- | --- | --- |
| IDE sync lab | Modules/classpaths/tasks appear | Tests passed |
| `gradle help` | Help task runs, config may be evaluated | Application compiled |
| `gradle dependencies --configuration compileClasspath` | Commons Lang graph resolved | JAR bytes definitely downloaded |
| `gradle compileJava` | `App.class` created/updated when needed | Main method executed |
| `gradle probeTaskExecution --quiet` | `TASK_ACTION_MARKER=YES` | App main/tests ran |
| `gradle run --quiet` | `SYNC_DEMO=GRADLE SYNC` | Tests passed |
| `gradle test` | JUnit report generated when tests run | IDE model refreshed |
| `gradle jar` | Project JAR created | External deps bundled inside JAR |
| `gradle --offline compileJava` | Uses cached artifacts or fails | A fresh environment will pass offline |
| `gradle --refresh-dependencies compileJava` | Revalidates dependency state | Re-downloaded every JAR's bytes |

### 21.1. Negative Control: Sync Alone Does Not Produce `App.class`

On a **newly created project that has never been compiled**, after sync you can verify that `build/classes/java/main/dev/example/sync/App.class` does not yet exist. That is normal. However, **if the file already existed from a prior build**, you cannot infer sync just compiled it. Check timestamps, task logs, and run a controlled test from a clean workspace to verify.

### 21.2. Positive Control: Task Marker

`TASK_ACTION_MARKER=YES` is printed by `probeTaskExecution.doLast`, proving **that specific task** ran its action. It says nothing about other tasks whether IDE sync prints the marker or not.

### 21.3. Positive Control: Application Marker

`SYNC_DEMO=GRADLE SYNC` is printed by `App.main`, so this marker appears only when the JVM invokes the lab's main method, not when merely reading the Gradle model.

## 22. How Does CI/CD Relate to IDE Sync?

CI usually runs Gradle tasks directly:

~~~bash
./gradlew clean test assemble
~~~

It does not need IDE model import to compile or test. Therefore:

- **CI green, IDE sync red**: suspect IDE Tooling API, IDE Gradle JVM, or model/index differences.
- **IDE sync green, CI red**: suspect compilation/test/packaging, CI OS/JDK/credentials, or configuration missing in CI.
- **Both red with the same resolution error**: suspect shared Gradle settings, dependencies, or network.
- **Only `compileClasspath` passes, `testRuntimeClasspath` fails**: suspect test dependencies, engine, or variants.
- **IDE auto-downloads sources, CI does not**: likely just editor source-attachment behavior.

### 22.1. Using the Gradle Wrapper as the Source of Truth

Both IDE and CI should use the same Wrapper when possible. Do not replace a CI dependency cache by committing `~/.gradle` or hardcoding local Maven jars. Pin dependencies and repository policies in the repository.

### 22.2. Dependency Locking and Verification

For CI and release reproducibility, consider Gradle dependency locking, verification metadata/checksums, and repository filtering. This ensures consistent resolved versions and artifacts rather than forcing every developer to pass `--refresh-dependencies` on every sync.

### 22.3. Do Not Leak Secrets in Logs or Sync Diagnostics

`--info`/`--debug` can cause logs to contain repo URLs, environment metadata, or sensitive headers in some scenarios. Do not post full Gradle or IDE logs publicly without review. Use credential providers, user-home `gradle.properties`, or environment variables per policy—never hardcode credentials in `settings.gradle.kts`.

## 23. Groovy DSL Equivalent of the Lab

If the project uses `settings.gradle` and `build.gradle`, use **one alternative configuration**, not both Groovy and Kotlin DSL side by side in the same module.

### 23.1. `settings.gradle`

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(
        RepositoriesMode.FAIL_ON_PROJECT_REPOS
    )
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'sync-or-build-lab'
~~~

### 23.2. `build.gradle`

~~~groovy
plugins {
    id 'application'
}

group = 'dev.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application {
    mainClass = 'dev.example.sync.App'
}

tasks.named('test') {
    useJUnitPlatform()
}

if (providers.gradleProperty('traceConfiguration').orNull == 'true') {
    logger.lifecycle('CONFIGURATION_MARKER=YES')
}

tasks.register('probeTaskExecution') {
    group = 'verification'
    doLast {
        println 'TASK_ACTION_MARKER=YES'
    }
}
~~~

Keep the three Java source files and Gradle commands unchanged. Groovy DSL differs in declaration syntax, yet sync, dependency resolution, and task execution share **the same semantics**. When a Gradle project is opened in an IDE, the IDE detects the DSL from the filenames.

## 24. Common Mistakes and Fixes

### Mistake 1 — "Sync done means the JAR is built"

False. Sync primarily imports the model.

**Fix:** run `jar`/`assemble` explicitly and check `build/libs`.

### Mistake 2 — "Sync shows downloads, so compilation is running"

False. The IDE can resolve classpaths without executing the compiler task.

**Fix:** look for the `:compileJava` task path and compiled classfile outputs.

### Mistake 3 — "Sync never runs tasks"

Too absolute. The IDE/Tooling API/plugins can schedule preparatory tasks.

**Fix:** inspect Build/Sync logs and Tasks Activation.

### Mistake 4 — "Dependency is declared, so the JAR must exist locally"

Declarations can be lazy; artifacts download when resolution requests bytes.

**Fix:** invoke `compileJava` or the appropriate resolvable config and inspect results.

### Mistake 5 — Editing project repositories for a plugin not found error

The plugins DSL requires the right plugin resolution scope.

**Fix:** check `pluginManagement.repositories` and plugin marker/ID/version.

### Mistake 6 — Editing `pluginManagement` for a missing library

Project `implementation` uses project dependency repositories.

**Fix:** check `dependencyResolutionManagement.repositories` or project `repositories`.

### Mistake 7 — IDE Offline Work enabled with an incomplete cache

Gradle will not access remote repositories for missing artifacts.

**Fix:** go online, re-sync when permitted, and test offline only after warming the cache.

### Mistake 8 — Assuming `--refresh-dependencies` always re-downloads every JAR

Gradle uses revalidation/checksums to avoid downloading unchanged artifacts.

**Fix:** read logs and metadata state rather than measuring by number of JAR downloads.

### Mistake 9 — Deleting `~/.gradle` to fix every error

Loses caches/distributions and does not repair repo or JDK configuration.

**Fix:** gather root-cause diagnostics and apply targeted remediation.

### Mistake 10 — Using `--rerun-tasks` alone for stale dependencies

Rerunning task actions is not equivalent to refreshing module metadata.

**Fix:** decide whether you need dependency refresh or rebuilding task outputs.

### Mistake 11 — Using `--no-build-cache` to test offline behavior

The Build Cache is separate from the dependency cache.

**Fix:** use `--offline` to test dependency resolution behavior.

### Mistake 12 — Looking only at the IDE Project SDK

Gradle JVM and toolchain can differ.

**Fix:** compare Gradle JVM, Wrapper, and `java.toolchain` separately.

### Mistake 13 — IDE build passes, Gradle build fails

The IDE native compiler can differ from Gradle tasks.

**Fix:** delegate Build/Run/Test to Gradle or run CLI tasks explicitly to compare.

### Mistake 14 — Gradle CLI passes, IDE imports are red

The IDE model or index may be stale.

**Fix:** reload the linked project and inspect index/source sets and IDE logs before deleting Gradle caches.

### Mistake 15 — No `TEST-*.xml` after sync

Sync does not run tests by default.

**Fix:** run `test` and inspect the Gradle test report.

### Mistake 16 — Treating "No matching variant" as a timeout

Variant attributes are incompatible, not necessarily a network issue.

**Fix:** inspect requested usage, JVM attributes, and publisher metadata.

### Mistake 17 — Assuming missing `sources.jar` failed compilation

Source attachments serve IDE navigation.

**Fix:** distinguish warnings/source-download messages from the `compileJava` result.

### Mistake 18 — Trying a Maven version upgrade for HTTP 401/403

This is typically an authentication or permission issue.

**Fix:** check credentials, CI scope, and Repo URL without printing secrets.

### Mistake 19 — Disabling TLS validation to sync through a proxy

Creates supply-chain risk.

**Fix:** configure proxy, truststore, and certificates per policy.

### Mistake 20 — Increasing Gradle Daemon Xmx to solve slow repositories

The bottleneck may be network I/O.

**Fix:** measure timing, HTTP metadata requests, and memory/GC separately.

### Mistake 21 — Slow repos due to dynamic versions

Short TTLs or dynamic `1.+` can cause frequent remote checks.

**Fix:** pin fixed versions/locks and use intentional TTLs.

### Mistake 22 — `mavenLocal()` shadowing CI dependencies

Local artifacts can differ from the central registry.

**Fix:** remove `mavenLocal()` by default or scope it tightly per workflow.

### Mistake 23 — Mistaking `FAIL_ON_PROJECT_REPOS` for a network failure

Settings policy forbids project-level repositories.

**Fix:** centralize repositories properly and check the `repositoriesMode` line.

### Mistake 24 — Running `dependencies` report on the wrong configuration

`testRuntimeClasspath` differs from `compileClasspath`.

**Fix:** read the configuration named in the error and target that configuration.

### Mistake 25 — Using `--dry-run` to claim tests pass

Dry-run does not execute test task actions.

**Fix:** run `test` for real and check the report.

### Mistake 26 — Not comparing IDE vs. terminal Gradle User Home

The two environments can have different caches, JDKs, and configs.

**Fix:** check Gradle settings, IDE gradle user home, and shell environment.

### Mistake 27 — Blaming Maven Central for a Gradle Wrapper download failure

They are two distinct download mechanisms.

**Fix:** check `gradle-wrapper.properties` distribution URL and proxy/TLS.

### Mistake 28 — Slow sync due to build script making HTTP calls during configuration

Not repository dependency resolution.

**Fix:** eliminate eager network I/O; defer work into tasks with declared inputs/outputs.

### Mistake 29 — Generated sources exist after a task yet the IDE misses them

The project model is unaware of output/generated source roots.

**Fix:** use proper Gradle Provider/task output wiring and IDE plugin integration rather than copying generated files manually.

### Mistake 30 — Manually adding classpath JARs in IDE Project Structure

Gradle reload can overwrite IDE-only dependencies.

**Fix:** declare them in the Gradle source of truth.

### Mistake 31 — Mistaking full multi-project sync for building all modules

Importing the entire model does not mean compiling/testing everything.

**Fix:** inspect executed task paths and output artifacts.

### Mistake 32 — Changing library version while the IDE still shows old code

Could be Gradle cache, stale IDE index/model, or version selection via constraints.

**Fix:** run `dependencyInsight`, reload the project, refresh dependencies if warranted, and check the actual resolved artifact.

## 25. Self-Check Exercises with Answers

### Exercise 1 — Sync succeeded, no `App.class` yet

**Question:** Is that an error?

**Answer:** No. Sync does not compile sources by default; run `compileJava` to produce classfiles.

### Exercise 2 — Commons Lang downloaded during sync

**Question:** Does that mean `main` executed?

**Answer:** No. The IDE can resolve compile/runtime classpaths without running `run`.

### Exercise 3 — Does the Tooling API only query models?

**Question:** Can it schedule tasks?

**Answer:** Yes. The Tooling API supports both model queries and task execution, and build actions can request preparatory tasks.

### Exercise 4 — Plugin not found

**Question:** Which repositories should you check?

**Answer:** `pluginManagement.repositories`.

### Exercise 5 — Missing `implementation` dependency

**Question:** Which repositories should you check?

**Answer:** Project dependency repositories from `dependencyResolutionManagement` or project `repositories` depending on policy.

### Exercise 6 — First-time offline compile

**Question:** What if Maven artifacts are not cached?

**Answer:** It will fail because Gradle cannot access the network to download the missing dependency.

### Exercise 7 — Refresh Dependencies

**Question:** Does it always re-download JAR bytes?

**Answer:** No. Gradle revalidates and can use checksums and HTTP cache semantics to avoid downloading unchanged bytes.

### Exercise 8 — Running tasks differs from sync

**Question:** Which command runs the app main in the lab?

**Answer:**

~~~bash
gradle run --quiet
~~~

Stdout:

~~~text
SYNC_DEMO=GRADLE SYNC
~~~

### Exercise 9 — Task action marker

**Question:** Which command reveals the marker?

**Answer:**

~~~bash
gradle probeTaskExecution --quiet
~~~

Stdout:

~~~text
TASK_ACTION_MARKER=YES
~~~

### Exercise 10 — Configuration marker

**Question:** Which property is used?

**Answer:** `-PtraceConfiguration=true`, e.g., `gradle -PtraceConfiguration=true help --no-configuration-cache`.

### Exercise 11 — Without Gradle

**Question:** What does `StandaloneProbe` print?

**Answer:**

~~~text
STANDALONE_JAVA_MAIN=YES
~~~

when compiled and run via `javac --release 17` and `java -cp manual-out dev.example.sync.StandaloneProbe`.

### Exercise 12 — `dependencies` report

**Question:** Is it an executed Gradle task?

**Answer:** Yes, `dependencies` is a reporting task. It does not compile the application by default.

### Exercise 13 — IDE Build Project

**Question:** Does it always invoke Gradle `:build`?

**Answer:** No. It depends on IDE build delegation settings; the IDE native compiler may be used.

### Exercise 14 — `No matching variant` error

**Question:** Will `--refresh-dependencies` fix it automatically?

**Answer:** No, if producer and consumer variants are genuinely incompatible; attributes, versions, or variants must be fixed.

### Exercise 15 — Dynamic version

**Question:** Is `1.+` more likely to cause metadata refreshes than a fixed version?

**Answer:** Yes, depending on TTL and repository state; pin/lock versions for reproducibility.

### Exercise 16 — Configuration Cache

**Question:** Does not seeing the configuration marker prove sync didn't run?

**Answer:** No. The Configuration Cache may reuse the model, or the marker may be disabled/filtered; inspect the proper logs.

### Exercise 17 — Syncing a single module

**Question:** Does the IDE typically import one module or the whole linked Gradle project?

**Answer:** IntelliJ IDEA typically reloads the entire linked project graph, including modules and dependencies, without compiling every module by default.

### Exercise 18 — Java toolchain

**Question:** Does `java.toolchain=17` force the IDE Gradle Daemon to run on JDK 17?

**Answer:** No. Gradle JVM and project toolchain are separate settings.

### Exercise 19 — `testRuntimeClasspath`

**Question:** Why can main compilation pass while test resolution fails?

**Answer:** Test runtime has different dependencies/variants, such as a missing JUnit engine or launcher.

### Exercise 20 — `--stop`

**Question:** Does stopping the Daemon clear the Maven dependency cache?

**Answer:** No.

### Exercise 21 — `--no-build-cache`

**Question:** Does it disable the Gradle external module cache?

**Answer:** No; it disables the task output Build Cache.

### Exercise 22 — `sources.jar`

**Question:** Does failing to download a source attachment necessarily fail Java compilation?

**Answer:** No, if the binary artifact is already available and the IDE only lacks sources for navigation.

### Exercise 23 — HTTP 401

**Question:** Should you try editing Java source files first?

**Answer:** No. Verify repository credentials/authorization and Gradle proxy settings.

### Exercise 24 — Lab JAR

**Question:** Can you run the project JAR with `java -jar` by default?

**Answer:** Do not assume so; it usually lacks a Main-Class and embedded external dependencies. `gradle run` sets up the proper runtime classpath.

### Exercise 25 — IDE index still running after sync

**Question:** Does that mean a Gradle task is still executing?

**Answer:** Not necessarily. IDE indexing is a separate step and can continue after Tooling API model import finishes.

## 26. Checklist for Reviewers and Support Engineers

| Question | Passing Condition |
| --- | --- |
| Operation type | Distinguishes Sync/Reload, Build, Run, Test, and Indexing |
| Gradle distribution | IDE/CLI/CI use a consistent Wrapper version where appropriate |
| Gradle JVM | IDE JVM running Gradle is supported and not confused with Java toolchain |
| Repositories | Plugin and project dependency scopes declared accurately |
| Dependency coordinates | Valid GAV/version, no arbitrary dynamic versions |
| Resolution | Inspects the proper compile/runtime/test configuration |
| Plugin downloads | Valid plugin marker/repository/version |
| Library downloads | Metadata/JAR and Maven Central/corporate repo functioning |
| Offline | Offline Work/`--offline` used only when cache is populated |
| Refresh | `--refresh-dependencies` used with valid cause; does not assume full re-download |
| Task execution | Verified via task paths/outcomes, not progress spinners |
| IDE delegation | Knows whether Build/Run/Test uses Gradle or IDE compiler |
| Model import | Understands Tooling API can query models and run preparatory tasks |
| Test correctness | Has `test` execution/report; passing sync does not replace passing tests |
| IDE indexes | Source roots/libraries/index match the Gradle model |
| Multi-project | Project graph, included builds, and configurations properly distinguished |
| Performance | Avoids eager plugin resolution / network I/O in configuration |
| Caches | Distinguishes dependency/Build/Configuration/IDE/Wrapper caches |
| Security | No logged/uploaded secrets; checks repository TLS and trust |
| Troubleshooting | Captures error message, config name, Gradle/JDK versions, minimal repro |
| CI parity | CLI tasks can build independently of IDE model import |

**Conclusion:** **Gradle sync** is primarily the operation where **the IDE imports/synchronizes the project model via the Tooling API**; **dependency resolution** is Gradle selecting versions/variants and fetching metadata/artifacts when needed; and **task execution** is Gradle executing the actions of requested tasks. All three activities can occur within a single invocation, yet they are not synonymous. Sync can download libraries without compiling; some IDE/plugin imports also trigger preparatory tasks. To diagnose accurately, determine **which operation was requested, which configuration was resolved, which task path executed, which Gradle JVM/repository was used, and which output artifacts were actually produced** before adjusting the corresponding layer.

## 27. Official References

- [Gradle — Tooling API](https://docs.gradle.org/current/userguide/tooling_api.html) — model queries, task execution, build actions/`forTasks`, and IDE integration.
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html) — initialization, configuration, and task execution.
- [Gradle — Dependency Management Basics](https://docs.gradle.org/current/userguide/dependency_management_basics.html) — declarations, configurations, and resolution.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — Gradle User Home cache, offline mode, refresh-dependencies, changing/dynamic TTL, and repository stickiness.
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_adv.html) — plugin vs. project repositories.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html) — `dependencyResolutionManagement`/`repositoriesMode`/credential safety.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — `dependencies` and `dependencyInsight`.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html) — `--offline`, `--refresh-dependencies`, `--dry-run`, `--rerun-tasks`, and `--info`.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — project compilation toolchain vs. Gradle runtime JVM.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — JDK/Gradle release compatibility.
- [Gradle — Best Practices for Performance](https://docs.gradle.org/current/userguide/performance.html) — configuration/cache/task graph performance.
- [IntelliJ IDEA — Gradle projects](https://www.jetbrains.com/help/idea/work-with-gradle-projects.html) — link/reload Gradle project, synchronize modules/dependencies.
- [IntelliJ IDEA — Build tool window](https://www.jetbrains.com/help/idea/build-sync-tool-window.html) — Sync tab vs. Build Output.
- [IntelliJ IDEA — Gradle tasks](https://www.jetbrains.com/help/idea/work-with-gradle-tasks.html) — Gradle tool window, Tasks Activation, and Before Build/After Sync hooks.
- [IntelliJ IDEA — Gradle build and run](https://www.jetbrains.com/help/idea/gradle.html) — Gradle JVM, build/run delegation, IDE Gradle settings.
- [Maven Central — Apache Commons Lang 3.17.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.17.0) — library dependency used in the Java 17 lab.