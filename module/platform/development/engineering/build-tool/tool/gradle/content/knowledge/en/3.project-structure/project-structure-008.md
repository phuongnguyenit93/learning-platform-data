# Reading an Existing Gradle Project by Following Configuration File Order

## Lesson Objectives

When taking over an unfamiliar Gradle repository, you need to determine: **which projects/modules it comprises, which Gradle and JDK versions it uses, where plugins and dependencies are declared, what each module does, which tasks build/test/run it, and which settings may differ between a local machine and CI**.

This lesson presents a **practical reading order for learners**. It is not strictly the order in which Gradle executes each script. The main examples use **Kotlin DSL** (`.gradle.kts` extension); projects using **Groovy DSL** (`.gradle` extension) express the same concepts with different syntax. The goal is to **accurately understand an existing build** before modifying or upgrading it.

After this lesson, you will be able to map out the root project, subprojects, and included builds; trace Java, plugin, and dependency configurations; spot shared build logic; and verify your conclusions with appropriate Gradle commands.

## 1. Overview: Recommended Reading Order

Example project layout:

~~~text
sample-repo/
├── README.md
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── libs.versions.toml
├── gradle.properties
├── settings.gradle.kts
├── build.gradle.kts
├── app/
│   ├── build.gradle.kts
│   └── src/main/java/...
├── core/
│   ├── build.gradle.kts
│   └── src/main/java/...
├── build-logic/                # Optional: shared build conventions
│   ├── settings.gradle.kts
│   └── build.gradle.kts
└── .github/workflows/          # Optional: CI
~~~

This is an illustrative tree only. Single-project builds, multi-module builds, composite builds, Android, or Spring Boot builds can differ considerably.

| Order | File to Read | Questions to Answer |
| --- | --- | --- |
| 0 | `README` and root directory | Where is the repository root, and where is the Gradle build root? |
| 1 | **`gradlew`**, **`gradlew.bat`**, **`gradle/wrapper/gradle-wrapper.properties`** | Which Gradle version is the project expected to use? |
| 2 | **`settings.gradle(.kts)`** | What is the root name, and which projects and included builds exist? Where are plugin/dependency repositories? |
| 3 | **`gradle.properties`** and Java/daemon configs | Which environment options affect the build? |
| 4 | **`gradle/libs.versions.toml`** and other catalogs | Where are library and plugin versions managed? |
| 5 | Root **`build.gradle(.kts)`** | Is there shared logic, plugins, group/version, or root tasks? |
| 6 | Each project's **`build.gradle(.kts)`** | Which module is runnable, which is a library, and what are the dependency relationships? |
| 7 | **`buildSrc/`**, **`build-logic/`**, **`apply(from = ...)`** scripts | Which Gradle logic has been extracted out of the main build scripts? |
| 8 | Lockfiles, verification metadata, CI, and init scripts | How are versions locked, verified, and built on CI? |
| 9 | **`projects`**, **`tasks`**, **`dependencies`**, **`help`** commands | Does the actual build model match your deductions? |

**Safety and accuracy note:** Gradle files are executable code. With an untrusted repository, **read statically first** before running the Wrapper or any task. Commands like **`projects`**, **`help`**, or **`tasks`** still execute plugins and configuration logic. Do not edit files or run **`build`** just to "test it out" before understanding the build's side effects.

## 2. Step 0 — Locate the Build Root and Project Scope

First observe **`settings.gradle(.kts)`**, **`build.gradle(.kts)`**, Wrapper scripts, and where sources reside.

- **Root build** is usually the directory containing settings and the Wrapper.
- **Root project** is the top-level project of the build; usually in the same directory as settings.
- **Subproject** is declared via **`include(...)`** in settings; e.g., paths **`:app`**, **`:core`**.
- **Included build** is declared via **`includeBuild(...)`**; it is an **independent build** wired into a composite build, not a regular subproject.
- One repository can contain **multiple independent builds**; do not equate the Git root with every Gradle root.
- A single-project build may **lack a `settings.gradle(.kts)`**; Gradle supports this.

Do not deduce modules solely from folder names. Settings can remap a project to another physical directory via **`project(":name").projectDir`**. If a repository contains multiple settings files, identify the one matching the root actually targeted by Gradle/CI commands.

## 3. Step 1 — Read the Gradle Wrapper to Identify the Build Tool Runner

The four standard files:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

Example in **`gradle/wrapper/gradle-wrapper.properties`**:

~~~properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
~~~

**How to read it:**

- **`distributionUrl`** points to the **Gradle 9.9.0** distribution in this example; take the real version from the repository you are inspecting. Do not treat the illustrative version here as an upgrade instruction.
- **`-bin.zip`** is the distribution for running builds; **`-all.zip`** also includes documentation and sources.
- **`distributionSha256Sum`** (if declared) verifies the distribution checksum.
- **`GRADLE_USER_HOME`**, **`distributionPath`**, and **`zipStorePath`** tell you where distributions are cached.
- **`gradlew`** (Linux/macOS) or **`gradlew.bat`** (Windows) invokes the Wrapper JAR, downloads Gradle if necessary, and runs the exact configured version. Projects with a Wrapper generally do not require a global Gradle installation.

For trusted repositories, after reading and understanding the setup, you can verify:

~~~bash
# Linux/macOS, at the build root
./gradlew --version
~~~

~~~powershell
# Windows PowerShell, at the build root
.\gradlew.bat --version
~~~

The first run may need network access to download the distribution. Plain **`gradle --version`** (without the Wrapper) only reflects whichever Gradle is on `PATH`, which may differ from the project's version. **Do not modify the Wrapper** before understanding project and plugin compatibility requirements.

## 4. Step 2 — Read `settings.gradle(.kts)`: Map of the Build Structure

Gradle evaluates settings during the **initialization** phase, before configuring projects. In multi-module projects, this file tells you **which `build.gradle` files to read next**.

Kotlin DSL example:

~~~kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = "shop"
include(":core", ":app")

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

Reading each part:

1. **`pluginManagement { repositories { ... } }`**: where to locate plugins requested via the `plugins` DSL. This block has a special placement rule in settings: it must appear before regular statements.
2. **`rootProject.name`**: root name shown in project reports.
3. **`include(":core", ":app")`**: project paths **`:core`** and **`:app`**. The **`:`** belongs to Gradle's identifier syntax, not Java package paths.
4. **`dependencyResolutionManagement { repositories { ... } }`**: repositories for resolving project dependencies. A **`repositoriesMode`** policy (if set) may forbid modules from declaring extra repositories.
5. **`includeBuild("build-logic")`** (if present): an independent build providing composite builds or convention plugins.
6. **`project(":core").projectDir = file("modules/core")`** (if present): `:core`'s build files live in **`modules/core`**, not necessarily a `core` directory.
7. **`versionCatalogs`** (if present): defines names and sources of shared catalogs.

Same root and subproject concept in Groovy DSL:

~~~groovy
// settings.gradle
rootProject.name = 'shop'
include 'core', 'app'
~~~

**Distinguishing repositories:**

| Location | Primary Scope |
| --- | --- |
| **`pluginManagement.repositories`** in settings | Resolving plugins for the `plugins` DSL |
| **`dependencyResolutionManagement.repositories`** in settings | Resolving project dependencies |
| **`repositories`** in a build script | That project's dependencies, if allowed by settings policy |
| **`buildscript.repositories`** | Dependencies on the legacy `buildscript` classpath |
| Repository in an included build | Belongs to that independent build; not automatically shared with the root build |

Consequently, if a plugin fails to download, check **`pluginManagement`**; if an application dependency fails, check **`dependencyResolutionManagement`/`repositories`** and dependency declarations. Do not assume every repository serves both roles.

Result of this step is a simple map:

~~~text
Build: shop
├── Project :core
└── Project :app
Included builds: none in this example
Plugin repositories: Gradle Plugin Portal, Maven Central
Dependency repositories: Maven Central
~~~

## 5. Step 3 — Read `gradle.properties` and Identify the JVM

**`gradle.properties`** holds **`key=value`** entries. Example:

~~~properties
org.gradle.jvmargs=-Xmx1g -Dfile.encoding=UTF-8
org.gradle.parallel=true
org.gradle.caching=true
~~~

- **`org.gradle.jvmargs`**: JVM flags for the Gradle daemon, not default JVM flags for your application.
- **`org.gradle.parallel`**: enables parallel task execution across projects when eligible.
- **`org.gradle.caching`**: enables the build cache, though it does not make every task cacheable.
- **`org.gradle.configuration-cache`** if present: enables reusing configuration state; distinct from the build cache.
- **`org.gradle.java.home`** if present: one mechanism for choosing the JVM that runs Gradle.
- Custom property names (such as **`deployEnv=dev`**) matter only if a script or plugin explicitly reads them. Search for where they are used.

**Property values may also come from outside Git**: files in **`GRADLE_USER_HOME`**, CLI flags **`-P`** / **`-D`**, environment variables, or init scripts. When two machines produce different results, inspect these sources. Never put passwords or tokens into articles or shared logs.

**Three distinct Java questions:**

| Question | Where to Check |
| --- | --- |
| Which JVM **runs Gradle** | `JAVA_HOME`, IDE Gradle JVM setting, **`org.gradle.java.home`**, Daemon JVM criteria, and **`./gradlew --version`** |
| Which JDK **compiles/runs tests** | **`java.toolchain`**, `JavaCompile`/`Test` tasks, or relevant plugins |
| Which Java version **the bytecode targets** | **`options.release`**, **`sourceCompatibility`/`targetCompatibility`**, Kotlin `jvmTarget`, or equivalent settings |

If **`gradle/gradle-daemon-jvm.properties`** exists, inspect it because modern Gradle can use JVM criteria to select the daemon. Do not infer the Java target solely from **`java -version`** on your machine.

**Do not confuse three storage locations:**

- **`<Project root>/.gradle/`**: local build metadata/cache.
- **`~/.gradle/`** (`GRADLE_USER_HOME`): dependency caches, Wrapper distributions, init scripts, and user settings.
- **`<Project/module>/build/`**: build outputs, usually regenerated; not primary configuration source.

## 6. Step 4 — Locate Version Catalogs, Lockfiles, and Version Policies

Many projects keep dependency/plugin aliases in **`gradle/libs.versions.toml`**. Example:

~~~toml
# gradle/libs.versions.toml
[versions]
junit = "5.11.4"
slf4j = "2.0.16"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }

[plugins]
spotless = { id = "com.diffplug.spotless", version = "6.25.0" }
~~~

When a module has:

~~~kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
    implementation(libs.slf4j.api)
}
~~~

trace **`alias → module coordinate → version.ref → declared version`**. Versions in this example illustrate syntax only.

Key points:

- Alias **`slf4j-api`** in TOML typically generates the **`libs.slf4j.api`** accessor.
- The catalog **does not add dependencies automatically**; a module must still declare **`implementation(...)`** or the appropriate configuration.
- The version declared in TOML is **not necessarily the final resolved version** if platforms/BOMs, constraints, or conflict resolution apply. Use **`dependencies`/`dependencyInsight`** tasks to check the actual resolved result.
- Plugin versions may live in the catalog, **`pluginManagement`**, the **`plugins`** block, or convention plugins. Do not conclude from a single file alone.
- A catalog does not have to be named **`libs`**; it may also come from another TOML file or an external build.
- **`gradle.lockfile`** / dependency lockfiles lock resolved versions; **`gradle/verification-metadata.xml`** supports artifact/dependency verification. Understand their roles before deleting or regenerating them without knowing team policy.

## 7. Step 5 — Read `build.gradle(.kts)` at the Root

The root build script can contain plugins, group/version, repositories, shared tasks, artifact publishing, or policies applied to child projects. For each block, ask: **does it affect the root, a single module, all projects, or subprojects?**

Example:

~~~kotlin
// build.gradle.kts at the root
allprojects {
    group = "com.example"
    version = "1.0.0"
}
~~~

**`allprojects`** applies within the current build, covering root and subprojects; it does not automatically apply to an independent **included build**. **`subprojects`** applies to subprojects, excluding the root.

Read by category:

1. **`plugins { ... }`**: applied plugins; **`apply false`** (when used validly for external plugins) declares a plugin without applying it to the current project.
2. **`group`**, **`version`**, **`description`**: project/artifact metadata.
3. **`allprojects`/`subprojects`** and conditional blocks: conventions and inherited scopes.
4. **`repositories`**, **`dependencies`**, **`configurations`**: resolution mechanisms and dependency setup.
5. **`tasks.register`**, **`tasks.named`**, **`publishing`**, **`test`**, **`jar`**: custom tasks and build behavior.
6. **`apply(from = "...")`** / **`apply(plugin = "...")`**: pointers to other scripts or plugins.

Not every root project contains Java code. Some repositories use the root purely to coordinate multiple modules; in such cases, **`./gradlew :app:build`** is clearer than assuming root **`build`** builds the application.

## 8. Step 6 — Read Each Module's `build.gradle(.kts)`

Following the **`include(...)`** list in settings, open the **exact build script** for each project. For each module, answer:

**What kind of module is it?** Plugins like **`java`**, **`java-library`**, **`application`**, **`org.springframework.boot`**, **`war`**, **`maven-publish`**, Kotlin/Android plugins, or convention plugins indicate purpose, though you should inspect the full configuration.

**Which Java version does it use?** Check **`java.toolchain`**, **`options.release`**, source sets, Kotlin JVM target, and task configurations.

**What does it depend on?** Familiar configurations include:

| Configuration | Typical Meaning |
| --- | --- |
| **`implementation(...)`** | Dependency for the module's internal compile and runtime |
| **`api(...)`** | Java library dependency exposed in the public API to consumers |
| **`compileOnly(...)`** | Needed at compile time, not included at runtime by default |
| **`runtimeOnly(...)`** | Needed at runtime only |
| **`testImplementation(...)`** | Dependency used for tests |
| **`project(":core")`** | Dependency on project **`:core`** within the same build |
| **`platform(...)`** | Imports version constraints from a platform/BOM |

**Which tasks does the module have?** Plugins register tasks automatically: **`application`** typically adds **`run`**, **`java`** adds **`compileJava`**, **`test`**, **`jar`**, and other plugins add their own. Do not assume "no tasks exist" simply because the script has no **`tasks.register`** calls.

### 8.1. Complete Example: Tracing a Two-Module Java Project

Suppose the repository has this layout:

~~~text
readable-build/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── core/
│   ├── build.gradle.kts
│   └── src/main/java/com/example/core/Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/com/example/app/Main.java
~~~

**`settings.gradle.kts`**:

~~~kotlin
rootProject.name = "readable-build"
include(":core", ":app")

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

Root **`build.gradle.kts`**:

~~~kotlin
allprojects {
    group = "com.example"
    version = "1.0.0"
}
~~~

**`core/build.gradle.kts`**:

~~~kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

**`app/build.gradle.kts`**:

~~~kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("com.example.app.Main")
}

dependencies {
    implementation(project(":core"))
}
~~~

**`core/src/main/java/com/example/core/Greeting.java`**:

~~~java
package com.example.core;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello, Gradle!";
    }
}
~~~

**`app/src/main/java/com/example/app/Main.java`**:

~~~java
package com.example.app;

import com.example.core.Greeting;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
~~~

**Interpretation following the exact reading order:**

1. **Wrapper** specifies the Gradle version (inspect the actual properties file; version omitted in the tree above).
2. **`settings.gradle.kts`** declares root **`readable-build`**, two projects **`:core`** and **`:app`**, and Maven Central for dependencies if needed.
3. Root **`build.gradle.kts`** assigns **`group`/`version`** metadata to all projects.
4. **`:core`** applies **`java-library`** to produce a Java library and configures toolchain 17.
5. **`:app`** applies **`application`**, sets main class to **`com.example.app.Main`**, uses toolchain 17, and depends on **`project(":core")`**.
6. Java source **`Main`** calls **`Greeting.message()`** from **`:core`**, making the project dependency meaningful.
7. Running **`:app:run`** will pull in tasks required to prepare its classpath, including outputs of **`:core`**.

With a valid Wrapper and JDK 17 available (or toolchain resolution configured), from the root you can run:

~~~bash
# Linux/macOS
./gradlew projects
./gradlew :app:tasks
./gradlew :app:run
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat projects
.\gradlew.bat :app:tasks
.\gradlew.bat :app:run
~~~

**Application `stdout`** from **`:app:run`**:

~~~text
Hello, Gradle!
~~~

Gradle also prints task logs and build messages; the stdout snippet shows only the line printed by **`Main`**. These Java classes compile on Java 17+; the example is runnable when paired with valid Wrapper files, a matching JDK/toolchain, and the file contents above. No external libraries are used, so Maven Central access is not required to compile the sample Java code.

The dependency relationship discovered can be drawn as:

~~~text
:app ------> :core
  |            |
application  java-library
Main         Greeting
~~~

The arrow direction shows **`:app` needs `:core`**. Nothing implies a reverse dependency.

### 8.2. If the Scripts Use Groovy DSL

Equivalent configuration may look like this:

~~~groovy
// app/build.gradle
plugins {
    id 'application'
}
application {
    mainClass = 'com.example.app.Main'
}
dependencies {
    implementation project(':core')
}
~~~

Syntax like **`id("...")`**, **`project(":core")`**, and **`mainClass.set(...)`** in Kotlin differs from Groovy string quotes and property assignment, yet represents the exact same Gradle model. When reading a project, focus on understanding **Gradle and plugin API semantics** rather than memorizing a single syntax form.

## 9. Step 7 — Trace Extracted Build Logic

A **`build.gradle(.kts)`** file can be very short because logic has been moved to shared plugins. When you see **`id("company.java-conventions")`** or an internal plugin alias, locate where that plugin is defined.

### 9.1. `buildSrc`

The **`buildSrc/`** directory (if present) is built automatically by Gradle using its dedicated build-logic mechanism, typically containing Kotlin/Groovy/Java plugin sources. Read **`buildSrc/build.gradle(.kts)`**, followed by plugin sources under **`buildSrc/src/main/`**. Code here can provide tasks and conventions to all modules applying them.

### 9.2. Included Builds and Convention Plugins

Example settings:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "shop"
include(":app", ":core")
~~~

**`build-logic/`** is an included build providing plugins or build logic; it has **its own settings/build scripts and projects**. If **`app/build.gradle.kts`** only contains:

~~~kotlin
plugins {
    id("company.java-application")
}
~~~

you cannot deduce the Java version, repositories, test tasks, or publishing settings from this snippet alone. Find **`company.java-application`** inside **`build-logic`**, inspect which plugins it applies, and see which properties it configures. Never assume an internal plugin behaves identically to the default **`application`** plugin.

### 9.3. Applied Scripts and External Plugins

When you encounter **`apply(from = "gradle/common.gradle.kts")`**, read the referenced file at the path Gradle resolves. For plugins from the Gradle Plugin Portal or Maven repositories, consult the plugin's documentation and inspect its module configuration; knowing a plugin ID alone is not enough to infer its full behavior, especially when behavior varies by version.

**Analysis principle:** read both where a **plugin is applied** and where the **plugin's logic is defined**; note what is explicit configuration versus convention or plugin defaults.

## 10. Step 8 — Read Files Affecting Reproducibility and CI Environments

Once the core build is mapped, inspect supplementary files **if present in the repository**:

- **`gradle.lockfile`** or dependency lockfiles: locked dependency versions.
- **`gradle/verification-metadata.xml`**: artifact verification rules (checksums/signatures depending on setup).
- **`gradle/gradle-daemon-jvm.properties`**: daemon JVM criteria when used by the project.
- **`.github/workflows/*.yml`**, **`.gitlab-ci.yml`**, **`Jenkinsfile`**: JDK versions, Wrapper commands, profiles/flags, and CI build/test steps.
- **`gradle.properties`** in relevant modules/builds if read by active mechanisms; check the exact property scope instead of guessing.
- **`GRADLE_USER_HOME/init.gradle(.kts)`** or **`init.d/`** on the machine, and init scripts passed via **`-I`**: can inject repositories, listeners, or policies. Since these usually live **outside Git**, distinguish them from committed sources.
- Publishing, signing, and credentials setups: note their locations and variable sources without copying secret values.

**Between CI and local**, check whether both truly run the same Wrapper, same JDK/toolchain, same build flags, same repositories/proxies, and same credentials. Do not blame differences on "Gradle cache bugs" before checking configuration.

## 11. Step 9 — Verify with Targeted Commands

Once you understand and trust the build scripts, run the Wrapper from the root. These commands do not modify sources, **but they do execute Gradle configuration logic and may download dependencies**.

| Command | What It Helps Answer |
| --- | --- |
| **`./gradlew --version`** | Gradle and JVM used by the Wrapper |
| **`./gradlew projects`** | List of projects visible to Gradle |
| **`./gradlew tasks`** | Common tasks of the default project |
| **`./gradlew :app:tasks --all`** | Tasks of **`:app`**, including less common ones |
| **`./gradlew :app:dependencies --configuration runtimeClasspath`** | Resolved dependency graph for **`:app`**'s `runtimeClasspath` |
| **`./gradlew :app:dependencyInsight --dependency core --configuration runtimeClasspath`** | Why a dependency matching **`core`** is present/selected in that configuration |
| **`./gradlew :app:properties`** | Effective properties of the project; **be cautious with sensitive data when sharing logs** |
| **`./gradlew :app:run --dry-run`** | Planned task graph for **`:app:run`** when supported, without executing task actions |
| **`./gradlew help`** | Confirms the build passes configuration and runs the `help` task |

On Windows PowerShell, replace **`./gradlew`** with **`.\gradlew.bat`**. When reporting dependencies, select a **configuration that actually exists** in the project; **`runtimeClasspath`** is standard for Java/application builds, though not every plugin creates it.

**`--dry-run` is not a sandbox**: Gradle still runs initialization and configuration, where plugins and init scripts can have side effects. **`--offline`** avoids network repository access during resolution, though it fails if required Gradle distributions or dependencies are missing from cache. Avoid running **`--scan`** carelessly on private projects because it can upload build data to an external service.

### 11.1. Proving a Deduction

Suppose you suspect **`:app`** depends on **`:core`**:

1. In **`settings.gradle.kts`**, confirm both **`:app`** and **`:core`** are included.
2. In **`app/build.gradle.kts`**, find **`implementation(project(":core"))`** or equivalent logic.
3. If a convention plugin is used, check whether it modifies dependencies or configurations.
4. Run **`./gradlew :app:dependencies --configuration runtimeClasspath`** on a trusted build.
5. Locate **`project :core`** in the report and verify the finding. If missing, check the right configuration, conditional dependency logic, and resolution rules rather than guessing.

### 11.2. Quick Analysis Checklist for a Real Repository

Jot down a brief technical summary after reading:

~~~text
ROOT BUILD           = ...
WRAPPER VERSION      = ...
SETTINGS DSL         = Groovy / Kotlin
PROJECT PATHS        = :app, :core, ...
INCLUDED BUILDS      = ...
PLUGIN REPOSITORIES  = ...
DEPENDENCY REPOS     = ...
VERSION CATALOG      = ...
ROOT BUILD RULES     = ...
MODULE :app          = plugins, Java toolchain, mainClass, dependencies, tasks
MODULE :core         = plugins, Java toolchain, public API, dependencies
SHARED BUILD LOGIC   = buildSrc / build-logic / scripts / none
LOCK / VERIFICATION  = ...
CI BUILD COMMAND     = ...
UNRESOLVED QUESTIONS = ...
~~~

This is an **analysis note template**, not a required Gradle file. Fill it with observed facts; mark items as **unverified** if evidence is insufficient. Never guess plugins, repositories, or versions hidden behind environment configuration.

## 12. Common Reading Misconceptions

| Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| "Folder name equals Gradle module name" | **`include(...)`** can declare different project paths, and **`projectDir`** can remap locations | Read **settings** before opening child build scripts |
| "A `build-logic` folder means subproject `:build-logic`" | **`includeBuild`** creates an independent included build | Distinguish **`include`** from **`includeBuild`** |
| "`gradle --version` shows the repo's Gradle version" | That may be a global Gradle on `PATH` | Inspect the Wrapper and run **`./gradlew --version`** |
| "All dependency repos are inside `build.gradle`" | They can be centralized in **settings** or injected by convention/enterprise init scripts | Check settings, modules, and environment |
| "No version next to a dependency means unpinned version" | Version catalogs, platforms/BOMs, constraints, and lockfiles may govern versions | Trace aliases and inspect the resolved graph |
| "Task not written in script means task does not exist" | Plugins create tasks, or tasks are registered lazily | Inspect plugins and run **`tasks --all`** |
| "Every project compiles with the JDK on `PATH`" | Java Toolchains can select a different JDK | Check toolchain, `options.release`, and Gradle JVM |
| "Root `build.gradle` applies to included builds" | Included builds have independent configs and projects | Read the included build's own settings and build scripts |
| "Deleting `.gradle`/`build` reveals configuration sources" | Those are mostly caches and outputs, not build source | Start from settings, scripts, properties, and catalogs |
| "`--dry-run` executes zero code" | Gradle still runs initialization and configuration | Run only builds assessed as trustworthy |
| "Reading one build file suffices to understand the project" | Logic may reside in convention plugins, `buildSrc`, and init scripts | Trace plugins, applied scripts, and environment config |

## 13. Self-Check Exercises

**Scenario A:** Settings has **`include(":service")`** yet there is no **`service/`** directory. What should you inspect? — Look for **`project(":service").projectDir`** or path-mapping logic; only if absent should you consider a missing module or file. Do not create empty folders blindly.

**Scenario B:** **`app/build.gradle.kts`** only has **`plugins { id("company.application") }`**, yet a **`run`** task exists. Why? — The internal plugin likely applies **`application`** and configures tasks; locate its definition in **`buildSrc`**, **`build-logic`**, or the corresponding plugin artifact.

**Scenario C:** TOML declares **`slf4j=2.0.16`**, yet the runtime dependency report shows another version. Is that a contradiction? — Not necessarily: check constraints, platforms, conflict resolution, and **`dependencyInsight`** output.

**Scenario D:** CI passes while your local machine reports a JDK error. In what order do you inspect? — Wrapper Gradle version; JVM running Gradle and Daemon JVM; Java toolchain and **`options.release`**; CI config, external env/`gradle.properties`, and availability of the requested JDK.

**Scenario E:** Root build does not apply the Java plugin, yet **`:app:run`** works. Is anything unusual? — No. **`:app`** applies the application plugin at the module level or through a convention plugin; the root does not have to be an application.

## Official References

- [Gradle — Settings File Basics](https://docs.gradle.org/current/userguide/settings_file_basics.html): root, project paths, and `include`.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): Wrapper files and distributions.
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization, configuration, execution.
- [Gradle — Anatomy of a Gradle Build](https://docs.gradle.org/current/userguide/gradle_directories.html): roles of files and directories.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): multi-project model.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): library/plugin aliases and TOML.
- [Gradle — Organizing Build Logic](https://docs.gradle.org/current/userguide/organizing_build_logic.html): conventions and shared plugins.
- [Gradle — Initialization Scripts](https://docs.gradle.org/current/userguide/init_scripts.html): configuration outside the repository.

**Practice habit to remember:** move from **root + Wrapper → settings → properties/catalog → root build → each module → shared build logic → locks/CI → verification via tasks**. Back every conclusion with the **exact file or command** providing evidence; that way you understand unfamiliar Gradle projects systematically rather than guessing from folder names or your machine's installed Gradle version.