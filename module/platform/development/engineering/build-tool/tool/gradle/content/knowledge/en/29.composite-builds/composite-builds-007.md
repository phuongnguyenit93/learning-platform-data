# Separate Scopes of Settings, Properties, Catalogs, and Repositories Across Builds in Gradle Composite Builds

## 1. A Composite Build Consists of Independent Builds, Not One Giant Multi-Project

A **Gradle composite build** is a build that includes one or more **included builds**. Each included build can have its own `settings.gradle.kts`, `build.gradle.kts`, `gradle/` directory, `gradle.properties`, plugins, repositories, source sets, projects, and task graph. The root build can integrate outputs of included builds via dependency substitution or task references.

The single most important point of this lesson:

> **Included builds are configured independently.** Having build A call `includeBuild("B")` **does not** cause B to implicitly inherit settings, repositories, plugin management, version catalogs, or user-defined project properties declared only in A's `gradle.properties` file.

On the other hand, a composite build still shares certain **invocation-wide context**: the running Gradle Wrapper/version, command-line `-P` and `-D` flags, environment variables, Gradle User Home, certain runtime properties, and cache infrastructure. Isolating **build configuration** does not equate to an absolute container sandbox or process isolation.

### Why Understand This Boundary?

A developer might encounter:

- The app uses `libs.junit.jupiter` fine, yet included `build-logic` reports `Unresolved reference: libs` or missing aliases.
- Root declares `mavenCentral()`; the included library fails to resolve dependencies because it lacks its own repository.
- Root `gradle.properties` contains `apiVersion=1.2`; the included build reads that project property as `null`.
- Root `pluginManagement.repositories` has an internal plugin registry; the included build still reports `Plugin was not found`.
- Consumer requests `com.acme:library:1.0`, yet Gradle picks up the project in the included build instead of the JAR in the Maven repository.
- Running a build standalone PASSES, yet including it in a composite gives different results due to `-P`, system properties, Gradle runtime flags, JDK, or substitutions.
- Someone mistakenly writes `project(":library")` to reference a module belonging to an included build and gets `UnknownProjectException`.

This lesson builds **two real, runnable Java 17 Gradle builds** to observe each build's settings/properties/catalog/repositories, then explains how to share configuration **explicitly** and how to diagnose issues.

## 2. Comparing Multi-Project Builds with Composite Builds

| Aspect | Multi-project | Composite build |
| --- | --- | --- |
| Adding a component to the build | `include(":lib")` | `includeBuild("lib-build")` |
| What is added | A subproject inside the same build | An **independent build**, which may have multiple subprojects |
| Settings | Same settings hierarchy | Each build has its own settings |
| Project path dependency | `implementation(project(":lib"))` | **Do not use** `project(":included-build:lib")` across builds |
| Dependency between two builds | Concept of “two builds” does not apply under one root | External coordinates + dependency substitution |
| Default catalog | Shared within one build (per its settings) | **Each build has its own catalog** |
| Plugin/repository policy | Configured for projects of the same build | **Not automatically propagated** to included builds |
| `gradle.properties` at root | Belongs to that build's root | Root file does not auto-propagate user properties to included build |
| Task from another build | No included-build API needed | `gradle.includedBuild("name").task(":task")` or CLI qualified path |
| Use when | Modules coordinate as a single build | Multiple builds want to retain independent development capability |

### 2.1. `include` and `includeBuild` Do Not Replace Each Other

~~~kotlin
// Same build, project hierarchy of current settings:
include(":app", ":domain")

// An entire separate Gradle build:
includeBuild("shared-lib")
~~~

`include(":domain")` allows another module in the **same build** to declare `implementation(project(":domain"))`.

`includeBuild("shared-lib")` brings in a separate build with its own root project and settings. Consumers declare dependency coordinates matching the group/name of the artifact provided by the included build. Gradle can substitute the external dependency with the local project per established rules.

### 2.2. Project Paths Do Not Cross Build Boundaries

**Wrong:**

~~~kotlin
dependencies {
    implementation(project(":shared-lib"))
}
~~~

if `shared-lib` only exists via `includeBuild("shared-lib")` and is not a subproject `include`d in the current settings.

**Right under the composite model:**

~~~kotlin
dependencies {
    implementation("org.example.training:shared-messages:1.0.0")
}
~~~

When the included build has a project with `group=org.example.training` and `name=shared-messages`, Gradle can replace this external dependency with the local project of the included build. This differs from a Maven repository requiring a published JAR. Details of how substitution works and its limitations appear below.

## 3. Scope Matrix: What Is Shared and What Is Not?

| Item | Root build → included build? | Important Notes |
| --- | --- | --- |
| Root `settings.gradle.kts` | **No** | Included build evaluates its own settings |
| Root `pluginManagement { repositories }` | **No** | Included build must have its own plugin resolution policy |
| Root `dependencyResolutionManagement.repositories` | **No** | Repositories of included build must be declared in that build |
| Root `repositories` in build scripts | **No** | Does not grant default repositories to included build |
| Root `repositoriesMode` | **No** | Policies apply within the respective build's settings |
| Root `gradle/libs.versions.toml` | **Not automatically** | `libs` catalog is generated from **each build's** own TOML |
| Root version catalog declared in settings | **Not automatically** | Included build must intentionally import/publish the shared catalog |
| Root `gradle.properties` with user-defined keys | **No** | Included build uses its own root file or other sources |
| Included build `gradle.properties` with user-defined keys | **Does not flow back** | Root does not automatically see included build's project properties |
| CLI `-Pkey=value` | **Yes, within composite invocation** | Project properties passed on command line can reach all builds |
| CLI `-Dkey=value` | **Yes, system property** | Shared JVM system property, not a Gradle project property |
| Environment variables | **Usually yes**, per process environment | Not a settings inheritance mechanism; protect secrets |
| Gradle User Home | **Shared within invocation** | Caches, global properties/init scripts can affect multiple builds |
| Gradle runtime property `org.gradle.*` | **Usually invocation-wide** | Per composite docs, runtime flags are only read from root build during composite runs |
| Source code and JAR outputs | **Not accessible via project path** | Requires dependency substitution, task ref, or artifact model |
| Task graph orchestration | **Can be coordinated** | Tasks of included builds can run to produce dependency artifacts |
| Build Cache | **Does not mean config sharing** | Global cache may be shared, yet Gradle still hashes input fingerprints |

**Rule of thumb:** if it is a **configuration file of a build**, assume it **belongs only to that build**, unless documentation specifies an explicit sharing mechanism. If it is the **invocation/runtime environment**, check the actual scope of the command line, Gradle runtime, and Gradle User Home.

## 4. Complete Demo: Two Builds Running Together While Keeping Separate Settings

The demo consists of:

- **Root build `app-host`:** a Java CLI using the Application plugin, configuring its own repositories/catalog/properties.
- **Included build `shared-lib`:** an independent Java library build with project name `shared-messages`, having its own catalog, repositories, and properties.
- **Composite link:** root calls `includeBuild("shared-lib")` and declares a dependency via coordinates `org.example.training:shared-messages:1.0.0`.

We can observe three things:

1. The app runs with a Java class compiled by the included build without publishing a JAR.
2. `showScope` in each build prints **different** property values from their separate `gradle.properties` files.
3. Alias `libs.junit.jupiter` in each build can resolve to **different versions** because catalogs do not auto-sync.

### 4.1. Environment Requirements

- JDK **17+** or a Java 17 toolchain detectable/provisioned by Gradle per configuration.
- A valid generated Gradle Wrapper compatible with the JDK and plugins used.
- Reachable Maven Central / approved mirror if running the JUnit tests in the demo.
- No database, container, cloud credentials, or third-party runtime dependencies needed to run Java Main.
- Run commands from root `composite-lab`, unless instructions switch directories to test the included build standalone.

**The Wrapper consists of real files** including scripts and `gradle-wrapper.jar`/`gradle-wrapper.properties`; you cannot substitute empty files with the same names.

### 4.2. Directory Tree

~~~text
composite-lab/
├── settings.gradle.kts                  # ROOT BUILD settings
├── build.gradle.kts                     # app-host root project
├── gradle.properties                    # root build project properties
├── gradle/
│   ├── libs.versions.toml               # root catalog
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── src/
│   ├── main/java/training/app/Main.java
│   └── test/java/training/app/MainTest.java
└── shared-lib/
    ├── settings.gradle.kts              # INCLUDED BUILD settings
    ├── build.gradle.kts                 # shared-messages project
    ├── gradle.properties                # included build properties
    ├── gradle/
    │   └── libs.versions.toml           # included catalog
    └── src/
        ├── main/java/training/lib/Greeting.java
        └── test/java/training/lib/GreetingTest.java
~~~

**Note:** `shared-lib` has its own settings file, making it a separate build even though it resides inside the root directory. It is not added via `include(":shared-lib")` as a subproject. When running independently, you can enter `shared-lib` and invoke a compatible Gradle Wrapper.

## 5. Root `settings.gradle.kts`

~~~kotlin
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

rootProject.name = "app-host"

includeBuild("shared-lib")
~~~

Explanation:

- `pluginManagement.repositories` picks where to resolve **plugin requests** of the root build.
- `dependencyResolutionManagement.repositories` picks where to resolve **library dependencies** of the root build.
- `repositoriesMode = FAIL_ON_PROJECT_REPOS` forbids the root project from declaring dependency repositories in build scripts; this is transparent and easy to audit.
- `rootProject.name = "app-host"` sets the root project name of the current build.
- `includeBuild("shared-lib")` includes the **build in directory `shared-lib`**. It does not turn `shared-lib` into a subproject of app-host.
- The relative path in `includeBuild` resolves from the directory containing the settings file, not from an arbitrary Java application workingDir.
- These settings **are not automatically applied** to `shared-lib/settings.gradle.kts`.

You can replace Maven Central / Plugin Portal with organization-approved repositories. Repository URLs and credentials must be configured in the **right build** per security policy.

## 6. `shared-lib/settings.gradle.kts` Is Independent

~~~kotlin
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

rootProject.name = "shared-messages"
~~~

**There is no `includeBuild` inside the included build**, since the demo only needs two builds. The included project is named `shared-messages` while its directory is named `shared-lib`. The two names serve different purposes:

- Directory/build path `shared-lib` helps reference the included build's tasks inside the composite.
- `rootProject.name = "shared-messages"` defines the **project name** used alongside `group` for default dependency substitution.
- The root application `app-host` has no automatic right to interfere with the included build's `rootProject.name`.

Although the two settings files look similar, they are **two separate configurations**. If root removes `mavenCentral()` while included keeps it, included can still resolve its dependencies. If included removes `mavenCentral()` while root keeps it, included's test dependencies will fail because it does not inherit root's repositories.

### 6.1. Why Repeat Repositories?

Not because Gradle demands copy/pasting every file, but because **each build has its own repository policy**. When multiple builds share corporate policies, distribute policy via controlled settings plugins/init policies, or declare them explicitly in each settings file. Never assume root settings “encompasses” all included builds.

### 6.2. Why Does `pluginManagement` Differ from `dependencyResolutionManagement`?

A plugin like `com.example.build-policy` in `plugins { ... }` is resolved via plugin repositories. A library like `org.junit.jupiter:junit-jupiter` in `dependencies { ... }` is resolved via dependency repositories.

Declaring `mavenCentral()` inside `dependencyResolutionManagement` does not automatically resolve plugin requests. Conversely, `gradlePluginPortal()` inside `pluginManagement` does not replace dependency repositories. Configure both blocks clearly in **each build's** settings.

## 7. Each Build Has Its Own Version Catalog

Gradle automatically loads `gradle/libs.versions.toml` in the **root directory of each build**, generating the `libs` accessor for build scripts belonging to that build.

**Root file `composite-lab/gradle/libs.versions.toml`:**

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
junit-launcher = { module = "org.junit.platform:junit-platform-launcher", version = "1.11.4" }
~~~

**Included file `composite-lab/shared-lib/gradle/libs.versions.toml`:**

~~~toml
[versions]
junit = "5.10.2"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
junit-launcher = { module = "org.junit.platform:junit-platform-launcher", version = "1.10.2" }
~~~

Both builds define aliases `libs.junit.jupiter` and `libs.junit.launcher`, yet with **different values/versions**. This is intentional in the demo to show independent catalogs:

| Build | Accessor | Contents |
| --- | --- | --- |
| app-host | `libs.junit.jupiter` | `org.junit.jupiter:junit-jupiter:5.11.4` |
| shared-messages | `libs.junit.jupiter` | `org.junit.jupiter:junit-jupiter:5.10.2` |
| app-host | `libs.junit.launcher` | `org.junit.platform:junit-platform-launcher:1.11.4` |
| shared-messages | `libs.junit.launcher` | `org.junit.platform:junit-platform-launcher:1.10.2` |

These are **two separate catalogs**, not two scopes of a single catalog. Editing a version in the root TOML **does not** change the included TOML; Gradle does not copy aliases automatically into included builds.

### 7.1. A Version Catalog Is Dependency Notation, Not a Version Lock

The alias `libs.junit.jupiter` centralizes version declarations **within one build**, yet a catalog itself is not dependency locking or an enforced platform. When multiple dependency constraints/version conflicts exist, the resolved version still depends on Gradle resolution rules. Do not infer the entire runtime graph solely from an alias; use `dependencies`/`dependencyInsight`, lockfiles, and verification metadata as needed.

### 7.2. Catalog Aliases Do Not Flow Through Java Dependency Substitution

The root app uses `libs.junit.jupiter` for its **own test dependency**. When depending on the included project, the app uses coordinates `org.example.training:shared-messages:1.0.0`; the included library uses its own catalog for **its own tests**. The root catalog is not “injected” into the included build simply because the consumer app depends on the library.

## 8. Each Build Has Its Own User-Defined Properties

**Root `composite-lab/gradle.properties`:**

~~~properties
scopeMessage=ROOT_FILE
~~~

**Included `composite-lab/shared-lib/gradle.properties`:**

~~~properties
scopeMessage=INCLUDED_FILE
~~~

`scopeMessage` is an illustrative **user-defined Gradle project property**. Without CLI or Gradle User Home overrides, app-host reads `ROOT_FILE`, while included shared-messages reads `INCLUDED_FILE`.

This is the key takeaway for `gradle.properties` in composites: **the including build's root file does not automatically pass custom project properties into the included build**. Nor does the included file pass values back up to the root.

### 8.1. A Very Common Mistake

Root has:

~~~properties
serviceEndpoint=https://example.invalid
~~~

A developer in the included build writes:

~~~kotlin
val endpoint = providers.gradleProperty("serviceEndpoint")
~~~

expecting to receive the root's value. Under composite isolation, custom properties in root `gradle.properties` are not automatically inherited. To pass that property, use an explicit mechanism: define it inside the included build, pass CLI `-P` (same invocation), use an environment variable/credentials provider, or apply an appropriate convention/settings plugin.

**Never** copy secrets/credentials into source-controlled `gradle.properties` just to “share” them. For repository credentials, use a secret manager, CI environment, or properly permissioned Gradle User Home credentials with log redaction.

## 9. Root `build.gradle.kts`: App and Scope Diagnostic Task

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
}

group = "org.example.training"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

dependencies {
    implementation("org.example.training:shared-messages:1.0.0")

    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass.set("training.app.Main")
}

// Read the ROOT build property during configuration phase,
// storing as a String to avoid accessing Project inside the task action.
val rootScopeMessage =
    providers.gradleProperty("scopeMessage").getOrElse("<unset>")

tasks.register("showScope") {
    group = "help"
    description = "Print the property seen by app-host"

    doLast {
        println("app-host scopeMessage=" + rootScopeMessage)
    }
}
~~~

**Explanation:**

- `application` creates Java/application tasks like `run` and `test` (via the Java plugin).
- `implementation("org.example.training:shared-messages:1.0.0")` is **external dependency notation**, substituted by Gradle composite substitution with the included project.
- `testImplementation(libs.junit.jupiter)` comes from the **root** catalog, version 5.11.4.
- `testRuntimeOnly(libs.junit.launcher)` gets the launcher from the root catalog.
- Java toolchain and `options.release` select a Java 17 compile target.
- `showScope` captures `scopeMessage` from the root project at configuration time and prints the string. It does not read the shared-lib file or invoke a shell to fetch a root property.
- No `repositories` block is declared here: root settings set `FAIL_ON_PROJECT_REPOS` and declared the repo under `dependencyResolutionManagement`.

Running `./gradlew run` automatically compiles the required included library via project dependency substitution. Developers do not need to run Maven publish or copy JARs manually.

## 10. Included `shared-lib/build.gradle.kts`: Independent Library

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    `java-library`
}

group = "org.example.training"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

dependencies {
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.test {
    useJUnitPlatform()
}

val includedScopeMessage =
    providers.gradleProperty("scopeMessage").getOrElse("<unset>")

tasks.register("showScope") {
    group = "help"
    description = "Print the property seen by shared-messages"

    doLast {
        println("shared-messages scopeMessage=" + includedScopeMessage)
    }
}
~~~

Key observations:

- `group="org.example.training"` and `rootProject.name="shared-messages"` establish the group:name provided by the included build.
- `version="1.0.0"` is the library version; default composite substitution matches primarily by **group:name**, so verify compatibility if callers request a different version.
- `java-library` fits because this is a reusable Java library with no main method.
- `libs.junit.jupiter` here resolves from the **included catalog 5.10.2**, not the root catalog.
- `providers.gradleProperty("scopeMessage")` reads properties within the included build's scope and eligible shared property sources, without automatically reading root `gradle.properties`.
- Included settings declared its own Maven Central/plugin repositories.
- Task `showScope` here is independent of root's `showScope`, even though they share a task name.

## 11. Runnable Java 17 Source Code

**Included file `shared-lib/src/main/java/training/lib/Greeting.java`:**

~~~java
package training.lib;

public final class Greeting {
    private Greeting() {
    }

    public static String messageFor(String name) {
        return "Hello, " + name + " from composite!";
    }
}
~~~

**Root file `src/main/java/training/app/Main.java`:**

~~~java
package training.app;

import training.lib.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Gradle";
        System.out.println(Greeting.messageFor(name));
    }
}
~~~

The application class uses only the included library's public API. The library knows nothing about the app.

### 11.1. Running from the Composite Root

Linux/macOS:

~~~bash
./gradlew -q run --args="Ada"
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q run --args="Ada"
~~~

**Exact stdout line from Java Main:**

~~~text
Hello, Ada from composite!
~~~

With no arguments:

~~~bash
./gradlew -q run
~~~

**Line from Java Main:**

~~~text
Hello, Gradle from composite!
~~~

Gradle `-q` suppresses build logging, though depending on environment/JDK there may still be warnings. The two outputs above show solely the Java Main stdout.

### 11.2. Diagnostic Commands for Build Configuration

~~~bash
./gradlew showScope
./gradlew :shared-lib:showScope
~~~

Two key lines printed by the tasks:

~~~text
app-host scopeMessage=ROOT_FILE
shared-messages scopeMessage=INCLUDED_FILE
~~~

These are outputs **across two separate invocations**, not the entire Gradle console log. Build path `shared-lib` derives from the included build's directory name per the demo structure. In a large composite with custom build paths, use the exact active included build path.

### 11.3. Invoking Both Tasks in a Single Invocation

~~~bash
./gradlew showScope :shared-lib:showScope --console=plain
~~~

Key output:

~~~text
app-host scopeMessage=ROOT_FILE
shared-messages scopeMessage=INCLUDED_FILE
~~~

Task/log ordering can vary in a complex graph; what matters is that **the two project properties remain separate**.

### 11.4. Explicit Override via CLI `-P`

~~~bash
./gradlew -PscopeMessage=CLI_VALUE \
    showScope :shared-lib:showScope
~~~

In PowerShell, you can run it on one line:

~~~powershell
.\gradlew.bat -PscopeMessage=CLI_VALUE showScope :shared-lib:showScope
~~~

Values printed by both tasks:

~~~text
app-host scopeMessage=CLI_VALUE
shared-messages scopeMessage=CLI_VALUE
~~~

**Why?** Gradle CLI project properties propagate across the composite invocation, unlike a custom key inside the root `gradle.properties` file. Do not extrapolate that the root file was copied; the source is the **command-line argument**. Also never pass `-Ppassword=...` in CI logs or shell history to distribute secrets.

## 12. Adding Tests to Prove Each Catalog Serves Its Own Build

Both tests are optional for `run`, yet they verify Maven dependency resolution and catalog scopes.

**Root `src/test/java/training/app/MainTest.java`:**

~~~java
package training.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import training.lib.Greeting;

class MainTest {
    @Test
    void usesIncludedLibrary() {
        assertEquals(
            "Hello, Ada from composite!",
            Greeting.messageFor("Ada")
        );
    }
}
~~~

**Included `shared-lib/src/test/java/training/lib/GreetingTest.java`:**

~~~java
package training.lib;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void createsMessage() {
        assertEquals(
            "Hello, Gradle from composite!",
            Greeting.messageFor("Gradle")
        );
    }
}
~~~

Commands:

~~~bash
./gradlew test
./gradlew :shared-lib:test
~~~

- `./gradlew test` runs the **test task of root app-host**; it does not mean it automatically runs tests of every included build.
- `./gradlew :shared-lib:test` runs the **test task of the included build**.
- The root Test task resolves `libs.junit.jupiter` from the root catalog (5.11.4).
- The included Test task resolves the alias from the included catalog (5.10.2).
- Gradle may need to download dependencies/JUnit runtime from Maven Central or a private mirror configured in each settings file.
- There is no fixed stdout from the test methods since they only assert; Gradle console may show UP-TO-DATE or BUILD SUCCESSFUL depending on the run.
- If JUnit tests report `NO-SOURCE`, check file paths/class/method annotations rather than treating the result as passing test coverage.

### 12.1. Inspecting the Different Graphs

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew :shared-lib:dependencies --configuration testRuntimeClasspath
~~~

In root, observe JUnit 5.11.4; in the included build, observe 5.10.2. Actual graphs can include transitive modules/BOM platform constraints and formatting differences by Gradle version. Never assume the same catalog alias in two builds resolves to the same version.

## 13. Compiling Java Directly with `javac`/`java`: Explaining the Boundary

To check the Java sources without connecting Gradle or Maven:

Linux/macOS, from `composite-lab`:

~~~bash
mkdir -p out/lib out/app

javac --release 17 -encoding UTF-8 \
    -d out/lib \
    shared-lib/src/main/java/training/lib/Greeting.java

javac --release 17 -encoding UTF-8 \
    -cp out/lib \
    -d out/app \
    src/main/java/training/app/Main.java

java -cp out/app:out/lib training.app.Main Ada
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out\lib,out\app | Out-Null

javac --release 17 -encoding UTF-8 -d out\lib shared-lib\src\main\java\training\lib\Greeting.java

javac --release 17 -encoding UTF-8 -cp out\lib -d out\app src\main\java\training\app\Main.java

java -cp "out\app;out\lib" training.app.Main Ada
~~~

**Exact stdout:**

~~~text
Hello, Ada from composite!
~~~

This execution **does not test Gradle composite substitution**, catalogs, repositories, or properties. It proves the Java code and compile/runtime classpath are valid when assembled correctly. Gradle automates those compilation/dependency steps through its dependency graph.

## 14. Why Does Default Dependency Substitution Work?

In the root build:

~~~kotlin
dependencies {
    implementation("org.example.training:shared-messages:1.0.0")
}
~~~

In the included build:

~~~kotlin
group = "org.example.training"
version = "1.0.0"
~~~

and `shared-lib/settings.gradle.kts` sets:

~~~kotlin
rootProject.name = "shared-messages"
~~~

Under the default composite mechanism, Gradle configures the included build, identifies the group:name provided by the project, and replaces an external dependency matching **group:name** with a dependency on the local project. You do not need to publish `shared-messages-1.0.0.jar` to Maven Central for this example.

### 14.1. A Very Easily Misunderstood Point: Requested Version

Default substitution relies primarily on **group:name** of the included project. Thus, even if the consumer requests a version different from the local version, Gradle **can still substitute** the local project depending on rules. Never treat the requested version in dependency notation as a safeguard pinning a registry binary while composite mode is active.

If your goal is testing against the **published binary**, manage substitution scopes or run the consumer in an environment that **does not include** that build. Do not edit the version in `implementation("g:a:v")` expecting Gradle to reject local source automatically.

### 14.2. When Default Coordinates Do Not Match

You can configure explicit substitution in root settings:

~~~kotlin
includeBuild("shared-lib") {
    dependencySubstitution {
        substitute(module("org.example.training:message-api"))
            .using(project(":"))
    }
}
~~~

**This is a replacement snippet** for the `includeBuild("shared-lib")` line in the demo; do not paste it in addition to another includeBuild pointing to the same path. It maps external coordinate `org.example.training:message-api` to root project `:` of the included build. The consumer must then request alias coordinate `org.example.training:message-api:someVersion`.

In the original demo where group/name match, explicit substitution is **not needed**. When using custom publications, classifiers, capabilities, or tailored variants, carefully review composite substitution limitations — a project's default configuration does not always match published Maven POM/module metadata.

### 14.3. Do Not Declare Cross-Build Project Dependencies

Do not use:

~~~kotlin
dependencies {
    implementation(project(":shared-lib"))
    implementation(project(":shared-lib:shared-messages"))
}
~~~

Unless those paths actually exist as **subprojects of the same root build** (which is not the case in the demo), they are invalid. An included build has an **independent project hierarchy**.

## 15. Cross-Build Task Orchestration: Which API Works?

If you want a root task to run a task in an included build without a Java artifact dependency, use the Gradle included-build task reference:

~~~kotlin
tasks.register("checkIncludedBuild") {
    group = "verification"
    dependsOn(
        gradle.includedBuild("shared-lib").task(":test")
    )
}
~~~

Add this snippet to **root `build.gradle.kts`**. When invoking:

~~~bash
./gradlew checkIncludedBuild
~~~

Gradle adds task `:test` of the included build into the graph. This is **different** from assuming root `test` automatically runs all test suites across included builds.

From the CLI you can also invoke:

~~~bash
./gradlew :shared-lib:test
./gradlew :shared-lib:showScope
~~~

**Distinguish clearly:**

- `gradle.includedBuild("shared-lib").task(":test")` is a **task reference** for orchestration.
- `implementation("org.example.training:shared-messages:1.0.0")` is a **dependency declaration** for classpaths/artifacts.
- `project(":test")` is not an API to reference an included task.
- When a build has subprojects, the task path inside the included build is `:subproject:task` per its internal hierarchy.

### 15.1. Do Not Wire Every Lifecycle Task Automatically

An explicit `checkIncludedBuild` is helpful in CI, yet do not attach all included tasks to root `build` if unnecessary. Doing so slows the root build and undermines the included build's ability to evolve independently. Define quality gates by architecture: app tests, library tests, contract tests, packaging, and deploy have different scopes.

## 16. Repositories Belong to Each Build's Settings

Three commonly confused repository groups:

1. **Plugin repositories:** serve `plugins { id(...) version(...) }`.
2. **Dependency repositories:** serve libraries like JUnit, Guava, HTTP clients.
3. **Publishing repositories:** upload targets for Maven artifacts, distinct from resolution sources.

### 16.1. Plugin Repositories

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}
~~~

This block in **root settings** does not configure the Plugin Portal for included settings. If the included build needs a plugin from an internal plugin registry, it must have the right resolution policy in its own settings or use a shared settings plugin/convention scoped appropriately.

### 16.2. Dependency Repositories

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
~~~

This block only governs repositories of the **build owning that settings file**. If an included build lacks a repository for its dependencies, root's `mavenCentral()` cannot “rescue” it.

Besides `FAIL_ON_PROJECT_REPOS`, there are `PREFER_SETTINGS` and `PREFER_PROJECT` with different precedence rules. For transparent/strictly auditable policies, `FAIL_ON_PROJECT_REPOS` is appropriate, provided **each build** configures its repositories in settings.

### 16.3. Publishing Does Not Automatically Share Credentials

If an included library has a `publish` task, publishing repositories/credentials are configured by the **included build**. Root having Maven publish credentials does not automatically pass them as project-local properties simply because the build is included.

To share repository credentials safely across an organization, use **approved credential providers / CI secrets / settings plugins** or appropriate invocation-wide mechanisms with least privilege. Never hardcode tokens in TOML, build scripts, or logs.

### 16.4. Why Do Plugin Resolution and Dependency Resolution Fail Differently?

| Symptom | Common Cause |
| --- | --- |
| `Plugin ... was not found` | `pluginManagement.repositories` lacks plugin marker/repository |
| `Could not resolve ...` in `testRuntimeClasspath` | Dependency repository lacks module/metadata |
| `401 Unauthorized` | Missing/expired/under-privileged credentials |
| `PKIX path building failed` | TLS CA/certificate/trust chain |
| `Could not find org...` only in included build | Included build's repository policy does not match root |
| `Cannot add a repository ... FAIL_ON_PROJECT_REPOS` | Repo added at project level violates that build's settings policy |

Do not try to “fix” a Plugin Portal error by adding `mavenCentral()` inside `dependencies`, or vice versa. Check the **configuration phase** and the exact configuration/URL being resolved.

## 17. How to Share a Version Catalog Intentionally

To reuse a single TOML across multiple builds, Gradle supports importing via `versionCatalogs.create(...).from(files(...))`. However, it must be configured **per build**—there is no automatic inheritance.

Example monorepo with a shared catalog at root:

~~~text
composite-lab/
├── gradle/libs.versions.toml
└── shared-lib/
    └── settings.gradle.kts
~~~

Assuming you **removed the separate `shared-lib/gradle/libs.versions.toml` file** to avoid auto-creating a colliding `libs` catalog, in `shared-lib/settings.gradle.kts` you can add inside `dependencyResolutionManagement`:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}
~~~

**This is an ALTERNATIVE** to the demo's included settings/catalog setup; do not use it simultaneously with a local `shared-lib/gradle/libs.versions.toml` that auto-imports under the same name. `from(files(...))` must point to **a single valid TOML file**.

Now the included build consumes the **explicitly imported root TOML contents**. This is intentional sharing via file path, **not** automatic catalog transfer by composite builds.

### 17.1. Different Catalog Name to Avoid Collisions

If you want to keep a separate `libs` catalog for the included build, import the shared catalog under a different name such as `sharedLibs`, then access `sharedLibs.xxx` in build scripts. Managing multiple catalogs adds responsibility for alias naming and version convergence; use it only where a real boundary exists.

### 17.2. Separately Published Catalogs

When builds live in separate repositories, hardcoding `../gradle/libs.versions.toml` can prevent the included build from running standalone. Gradle supports publishing catalogs via the `version-catalog` plugin as Maven/Ivy artifacts, or using a settings plugin to declare shared policies. Pick the solution matching your independence and ownership needs.

### 17.3. Special Note on `build-logic`/`buildSrc`

`build-logic` and `buildSrc` are builds with their own resolution environments; do not assume they see root's `libs` accessor by default. You can explicitly import root's TOML in build-logic's settings or publish a shared catalog. For convention plugins, plugin dependency versions often differ from application library aliases.

### 17.4. A Catalog Has No Arbitrary TOML Include

Gradle TOML version catalogs have no in-file `include` mechanism to import another catalog. `from(...)` can only be called **once** per catalog import. Do not combine multiple TOML files into the same `libs` expecting Gradle to merge them. To override/extend, use VersionCatalogBuilder APIs or an explicit policy.

## 18. `gradle.properties`: Distinguishing Custom Project Properties from Gradle Runtime Flags

For composite builds, Gradle docs distinguish two classes:

**Class A — Custom/user-defined project properties:**

~~~properties
scopeMessage=ROOT_FILE
businessRegion=local
~~~

When placed in **root project gradle.properties**, these keys do not automatically flow into included builds. Included builds can define their own values.

**Class B — Gradle runtime properties:**

~~~properties
org.gradle.configuration-cache=true
org.gradle.parallel=true
org.gradle.jvmargs=-Xmx2g
~~~

In a **composite invocation**, these runtime properties are read from the **root build** to govern the entire invocation; per Gradle composite documentation, equivalent declarations in an included build's `gradle.properties` **do not control an invocation started from root**.

Do not infer “each included build gets its own Gradle Daemon/JVM cache” merely because settings are separate. Each included build has project/settings configuration isolation, while CLI and Gradle runtime context still have shared mechanisms.

### 18.1. What Happens When Running an Included Build Standalone?

If you change your working directory into `shared-lib` and run a Gradle invocation using `shared-lib/settings.gradle.kts` as its root settings, then **`shared-lib` becomes the root build of that new invocation**. Any `org.gradle.*` runtime properties in `shared-lib/gradle.properties` then apply under normal rules for that root build. Thus the same file can be ignored as “included runtime config” when called from an outer composite root yet take effect when run standalone.

### 18.2. CLI `-P` / `-D` Differ from Build-Local Properties Files

Running:

~~~bash
./gradlew -PscopeMessage=CLI_VALUE showScope :shared-lib:showScope
~~~

provides an invocation-level project property; both builds can read this value. Meanwhile `-DmyKey=value` sets a **Java system property** on the Gradle process, read via `providers.systemProperty("myKey")` or equivalent APIs; it does not automatically become `providers.gradleProperty("myKey")`.

**Do not confuse:**

- `providers.gradleProperty("scopeMessage")`: Gradle project property.
- `providers.systemProperty("scopeMessage")`: Java system property.
- `providers.environmentVariable("SCOPE_MESSAGE")`: environment variable.
- `applicationDefaultJvmArgs`: JVM arguments for the **Java application**, not a project property of the included build.

### 18.3. Property Precedence Has Multiple Sources

Gradle pulls project properties from CLI, `gradle.properties` files in eligible scopes, Gradle User Home, or `ORG_GRADLE_PROJECT_...` environment variables according to precedence rules. When observing an unexpected value, do not inspect just one file and jump to conclusions. Check CLI/system/env/global sources and the priority policy of your Gradle version.

In the demo, no matching key is placed in Gradle User Home and no `-P` flag is passed unless performing the override experiment, so `ROOT_FILE`/`INCLUDED_FILE` results are deterministic.

## 19. Gradle User Home and Environment: Not a Separate Sandbox

Gradle User Home defaults to `~/.gradle` (on Windows typically under the user profile). The `GRADLE_USER_HOME` environment variable can relocate it. It stores data such as:

- Gradle distributions / Wrapper cache.
- Dependency cache, metadata, transformed artifacts.
- Gradle Daemon state/logs.
- Global `gradle.properties`.
- Global init scripts and downloaded toolchains (per configuration).
- Gradle cache directories serving invocations.

When root and included builds run **in the same invocation and Gradle User Home**, they share caches and can be affected by global properties/init scripts. Yet individual settings/plugin/catalog files still remain separate.

### 19.1. Using a Clean Environment for Testing

Linux/macOS:

~~~bash
GRADLE_USER_HOME="$PWD/.gradle-test-home" ./gradlew test
~~~

Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = (Join-Path (Get-Location) ".gradle-test-home")
.\gradlew.bat test
~~~

This is an **optional experiment** using an isolated Gradle User Home, which will cause Gradle to re-download dependencies/JDK/Wrapper. The `.gradle-test-home` directory lives inside the workspace, should be gitignored, and can be deleted cleanly after the experiment. Never wipe someone else's entire `~/.gradle`.

### 19.2. Shared Environment Does Not Mean Credentials Should Be Shared

A CI runner might expose `REGISTRY_TOKEN` to both root and included builds via the environment. That does not mean every task should be allowed to upload/publish. Scope secrets to match repository/task ownership with least privilege, and never log tokens.

### 19.3. Init Scripts Are an Exception to Watch For

Gradle init scripts from the invocation or Gradle User Home can configure one or more builds via hooks. Therefore, if repository behavior changes unexpectedly, check init scripts and corporate Gradle distributions, not just settings. This is an **explicit sharing mechanism**, not root settings being inherited.

## 20. Plugin Resolution and `build-logic`: A Special Case

Composite builds often use `build-logic` to share convention plugins—for instance toolchains, compiler flags, and test policies. However, a **plugin build also has its own settings/catalog/repositories**.

Example layout:

~~~text
composite-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── build-logic/
    ├── settings.gradle.kts
    └── build.gradle.kts
~~~

To consume plugins supplied by an included build via `plugins { ... }`, root settings can configure:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
    }
}
~~~

This is an **alternative snippet**, not directly applicable to the demo unless `build-logic` has real projects/plugins. It illustrates including a build into the plugin resolution context. `build-logic` must configure its own dependencies/plugins and expose valid plugin IDs.

If a **settings plugin** must be applied inside settings `plugins { id("...") }`, `includeBuild` inside `pluginManagement` is essential. Even for plugins used in project build scripts, configure plugin resolution in settings rather than expecting CLI `--include-build` to reliably resolve unpublished plugins via the `plugins` DSL.

### 20.1. `pluginManagement` Does Not Auto-Propagate to Included Consumers

If root calls `pluginManagement.includeBuild("build-logic")`, included build `shared-lib` does not automatically see root's plugin IDs or repositories in its own settings namespace. Every build needing plugins must have an **explicit resolution strategy**, via plugin repositories or an appropriate included plugin build (taking care to avoid duplicate included-build paths/cycles). Test the build standalone instead of assuming root policies apply.

### 20.2. Convention Plugins Do Not Break Isolation

Convention plugins reuse **build logic** (e.g., Java toolchains, test policies, repository setup via settings plugins), yet each build **opts in explicitly** per contract. They do not turn root settings into the included build's settings. That is why recommended `build-logic` differs from hacking `subprojects { ... }` from the root.

## 21. Sharing Repository/Security Policies Without Losing Scope Clarity

Large organizations do not want to maintain 20 copies of repository URLs across 20 builds. Options include:

1. **Published settings plugin:** each build applies the same settings plugin to configure `pluginManagement`/`dependencyResolutionManagement` via supported APIs.
2. **Convention build logic:** shares project task/dependency configuration; note that repository setup in settings requires a plugin/hook in the right lifecycle phase.
3. **Organization/CI init scripts:** sets policies and credentials per machine/CI; requires controlling script origin and permissions.
4. **Repository mirrors/Artifactory/Nexus:** all builds point to standard endpoints, though endpoints must still be configured in build scope.
5. **Published version catalogs:** syncs aliases/versions via a shared artifact, without implying repositories are auto-configured.
6. **Gradle User Home credentials:** avoids committing secrets to repositories, while respecting access policies.

### 21.1. Prioritize Least Privilege

For internal repositories:

- Use read-only credentials for dependency resolution.
- Do not grant publishing credentials to every developer or all included builds.
- Never print tokens in `println`/`--info` logs.
- Use secure credential APIs/provider patterns and CI secret storage.
- Allow only trusted repository endpoints with checksum/dependency verification where needed.
- Treat root and included builds sharing Gradle User Home as a **shared trust context**, not a security isolation boundary.

### 21.2. `FAIL_ON_PROJECT_REPOS` Per Build

An included build can have:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
~~~

which blocks project-level repositories **inside that included build**. Root having the same mode does not lock down the included build. To enforce it across company builds, each build must receive the settings policy through a controlled mechanism.

## 22. Comparison Scenario: Root Has Repo, Included Build Does Not

Suppose root settings has:

~~~kotlin
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

while included settings only has:

~~~kotlin
rootProject.name = "shared-messages"
~~~

When included test `testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")` needs resolution and the included project **has not** configured repositories elsewhere, Gradle can fail with **no repositories are defined** or fail to find the artifact. Root's Maven Central **is not automatically inherited**.

Proper fix: declare repositories for the **included build** through valid settings/project configuration per policy. Do not add `mavenCentral()` to root again or run `publish` on the local library to mask a missing repository.

### 22.1. Same for Settings `pluginManagement`

If the included build uses an external plugin:

~~~kotlin
plugins {
    id("com.example.special") version "1.2.3"
}
~~~

that plugin must exist and the included build must have a valid plugin resolution path. The snippet above **only illustrates ID/version** and does not claim this plugin exists. Root `pluginManagement.repositories` will not resolve plugins for the included build.

### 22.2. Repository Names Do Not Define Build Boundaries

Two builds may both use Maven Central while still having **two separate repository declarations**. Conversely, an included build may use an internal mirror while root uses a public repository per policy, provided dependency substitution and compatibility hold. Independent configuration enables standalone execution while demanding consistent governance where security policies apply.

## 23. Comparison Scenario: Catalog Exists Yet `libs` Accessor Is Missing

`Unresolved reference: libs` in an included build can stem from:

- Missing `shared-lib/gradle/libs.versions.toml` and no catalog declared in included settings.
- Placing the TOML file at root mistakenly assuming it is inherited.
- Creating the catalog under name `sharedLibs` while code references `libs`.
- Alias mismatch: `junit-jupiter` → `libs.junit.jupiter`, not `libs.junitJupiter` in standard Gradle mappings.
- Kotlin DSL accessors failing to generate due to settings/schema errors.
- `build-logic`/`buildSrc` using separate settings.
- Invalid TOML syntax or `from(files(...))` pointing to the wrong file.
- Colliding `libs` name between auto-import and manual import.

### 23.1. Troubleshooting in Order

1. Start at the root of the **failing build** and identify which settings file it reads.
2. Check **that build's** `gradle/libs.versions.toml`.
3. If using import, check the relative path from the settings file and ensure `from` points to a single TOML.
4. Check catalog names/aliases against Gradle documentation.
5. Run a simple task in the included build to confirm settings parse cleanly.
6. To share versions, choose explicit import or a published catalog.
7. Never blindly copy root's entire `build.gradle.kts` into the included build as a workaround.

### 23.2. Catalogs Are Not Merged During Composite Execution

Root `libs.junit.jupiter` 5.11.4 and included `libs.junit.jupiter` 5.10.2 can coexist because each build's Kotlin DSL compiles against its own settings. However, when the app's **runtime dependency graph** combines multiple libraries, Gradle resolution can still pick a single version across the graph per constraints. Independent catalogs do not guarantee completely isolated runtime classpaths inside **one consumer JVM process**.

## 24. Running an Included Build Standalone

Included builds are designed to be developed and tested on their own. From the demo root on Linux/macOS:

~~~bash
cd shared-lib
../gradlew test
../gradlew showScope
~~~

On Windows PowerShell:

~~~powershell
Push-Location shared-lib
..\gradlew.bat test
..\gradlew.bat showScope
Pop-Location
~~~

The Gradle invocation treats the included directory as the root build. Because a Wrapper script can be called from a parent directory while Gradle selects the project from the current working directory, this example uses the **root wrapper distribution** to execute the included settings. If an organization equips included builds with their own Wrappers, use the included build's Wrapper per policy.

Property task output without overrides:

~~~text
shared-messages scopeMessage=INCLUDED_FILE
~~~

**Important difference:** if the included build defines `org.gradle.*` runtime properties, when run standalone they take effect because the included build is now the root of the invocation. When invoked from an outer composite root, the outer root's runtime flags govern the invocation.

### 24.1. Ensure Included Builds Do Not Secretly Depend on Parent Checkouts

A genuinely independent library should:

- Have settings, plugins, and repositories sufficient to build standalone.
- Never hardcode `../app-host/build` paths.
- Never read root `gradle.properties` unless explicitly passed.
- Avoid requiring root's TOML if the goal is eventually splitting into separate repositories.
- Maintain its own contract/coordinates and tests.
- Separate secrets/repository policies along trust boundaries.
- Be tested standalone in CI, not only alongside a composite consumer.

There is a trade-off: sharing via relative TOML/paths in a monorepo reduces duplication but can hinder standalone checkout. If release independence is the goal, prefer published shared catalogs/plugins over cross-repo file paths.

## 25. Diagnosing Substituted Dependencies and Versions

From the composite root, run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
    --configuration runtimeClasspath \
    --dependency shared-messages
~~~

You expect `org.example.training:shared-messages:1.0.0` to resolve to the **included build's project**, rather than downloading a JAR from Maven Central. Gradle reports may display substitution reasons/project identifiers differently by version; never rely on an exact string across every Gradle release.

To inspect the included build separately:

~~~bash
./gradlew :shared-lib:dependencies --configuration testRuntimeClasspath
./gradlew :shared-lib:outgoingVariants
~~~

Available tasks/reports depend on plugins and Gradle version; in the demo `java-library` exposes standard variants like `apiElements` and `runtimeElements`.

### 25.1. Limitations of Dependency Substitution

- Default substitution uses project group/name; published module metadata can differ from project default variants.
- Custom publications/POMs, capabilities, classifiers, or plugin-specific variants may need explicit mapping or compatibility checks.
- When consumers require the real binary publication, composite substitution must be disabled/scoped on specific configurations via Gradle APIs.
- Task outputs of the included build are built per Gradle's model when needed by the consumer; it is not an implicit `mavenLocal()`.
- Never let local composite success completely replace published binary/metadata checks in release CI.

### 25.2. Inspecting Version Catalogs Is Not Inspecting Substitution

Root's `dependencies --configuration testRuntimeClasspath` shows the JUnit version from the root catalog; the included report shows the included catalog. Checking library dependency substitution, however, requires inspecting `runtimeClasspath`/`compileClasspath` of the **consumer declaring external coordinates**. These two checks have independent goals.

## 26. Debugging Matrix: Symptoms, Causes, and Fixes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Root builds, included build fails to find dependency | Repositories not inherited | Add repos in included settings per policy |
| Included `plugins` resolution FAILS | Root pluginManagement does not carry over | Configure included build's pluginManagement |
| `libs` unrecognized in build-logic | Root catalog not inherited | Import TOML or published catalog in build-logic settings |
| `libs.junit.jupiter` resolves to different version | Two independent catalogs | Compare each build's TOML or share explicitly |
| Included project property evaluates to null | Root gradle.properties file does not propagate | Declare locally or pass via CLI/system/env provider |
| `-P` overrides both builds | CLI flags are invocation-wide | Decide whether you want local-only or shared properties |
| Included runtime flag ignored in composite | Runtime properties read from outer root | Place invocation-wide policy in root build |
| Included standalone behavior differs from composite | Root of invocation changed | Compare CLI, Gradle User Home, root runtime properties |
| `project(":shared-lib")` throws UnknownProject | Included build is not a subproject | Use external coordinates/substitution |
| App still downloads published JAR | group/name mismatch or build not actually included | Check settings, group/name, and dependencyInsight |
| Version changed yet included project still used | Default substitution matches group/name | Scope/disable substitution or test binary separately |
| Two builds have colliding names/paths | Non-unique included build path | Set `name` in includeBuild or rename directory |
| Plugin 401/403 error | Bad credentials/plugin repository policy | Check secret source and exact repository scope |
| PKIX/TLS only in included build | Included build uses different mirror/trust chain | Check exact URL and truststore |
| Build Cache works across builds yet catalogs aren't shared | Cache is shared, settings are separate | Distinguish filesystem/global caches from build configuration |
| Root `test` passes yet included tests didn't run | Root test does not schedule included tests | Invoke included task or explicit CI check task |
| `FAIL_ON_PROJECT_REPOS` fails in only one build | Repository rule applies per settings file | Move repo to settings or fix plugin adding repo |
| Included build breaks after copying its folder | Relies on relative root TOML/paths | Package/publish shared config or fix standalone settings |
| CI build differs from local | Gradle User Home, -P, env, JDK, repo/proxy | Compare all invocation-level inputs and build-local settings |

### 26.1. Ordered Troubleshooting Steps

1. **Identify which build fails:** root, included `shared-lib`, or `build-logic`?
2. **Identify the resolution kind:** plugin ID, library dependency, version catalog alias, project property, or runtime flag?
3. Inspect `settings.gradle.kts` of the **failing build**, not just root settings.
4. Inspect `gradle/libs.versions.toml` of the failing build.
5. For properties, distinguish Gradle project, Java system, environment, and `org.gradle.*` runtime flags.
6. For dependencies, verify `group:name` and the composite substitution report.
7. For repositories, verify URLs, `pluginManagement`, `dependencyResolutionManagement`, credentials, and mode.
8. Run the included build standalone to separate isolation bugs from composite invocation issues.
9. If standalone differs, compare CLI `-P`/`-D`, Gradle User Home, root runtime properties, and toolchains.
10. Fix the right scope instead of blindly copying/overwriting build scripts to silence one error.

## 27. Security and Governance When Sharing Configuration

Configuration isolation is an architectural strength, yet it also introduces **policy drift** risk: root uses a curated repository while an included build hits an unapproved public repository; root pins JDK 17 while included runs JDK 21; root enables dependency verification while included skips it.

A governance checklist should include:

- Each build has clear ownership of settings, repository policies, and catalogs.
- Shared policies are distributed via reviewed settings/convention plugins.
- Repository URLs/credentials come from secure sources; never commit passwords.
- Version catalogs are pinned/published with clear update workflows.
- Plugins pin versions with integrity/compatibility checks where appropriate.
- Gradle Wrapper/distribution checksums are verified.
- CI runs tests for both root consumer and included library where release gates require it.
- Build-local project properties are not abused to store secrets.
- Global Gradle User Home is treated as a shared trust resource, not a security sandbox.
- Published artifact metadata is tested separately when production consumes Maven/OCI binaries.
- Dependency substitution has clear boundaries when testing source vs. binary.
- Arbitrary init scripts from untrusted sources are prohibited.
- When including multiple builds, avoid duplicate build identifiers and concurrent build races.
- Smoke-test included builds standalone to preserve independent development.

**Special security note:** Even though root `gradle.properties` does not pass custom keys to included builds, environment variables and system properties can still be shared. Never treat composite isolation as a mechanism to hide secrets between two untrusted codebases. Never execute an untrusted included build alongside production credentials in the same privileged Gradle invocation.

## 28. Practice Exercises and Answers

**Exercise 1.** Root settings has `includeBuild("shared-lib")`. Does root `pluginManagement.repositories` automatically apply to included settings?  
**Answer:** No. An included build has its own settings/plugin repositories.

**Exercise 2.** Root has `dependencyResolutionManagement.repositories { mavenCentral() }`. Included tests fail to resolve JUnit due to missing repos. Where should you fix it?  
**Answer:** In the included build's repository configuration, following the included build's policy.

**Exercise 3.** Both root and included have `gradle/libs.versions.toml`. Do they share one `libs` catalog?  
**Answer:** No; each build generates a catalog from its own file.

**Exercise 4.** Root catalog has JUnit 5.11.4, included has 5.10.2. Which version does `libs.junit.jupiter` select in the included build?  
**Answer:** 5.10.2 per included's TOML, unless other resolution constraints affect the resolved version.

**Exercise 5.** Root `gradle.properties` has `scopeMessage=ROOT_FILE`, included has `INCLUDED_FILE`. Calling both `showScope` tasks with no overrides prints what?  
**Answer:** Root prints `ROOT_FILE`, included prints `INCLUDED_FILE`.

**Exercise 6.** Adding `-PscopeMessage=CLI_VALUE` to the composite invocation produces what values?  
**Answer:** Both see `CLI_VALUE` in the demo.

**Exercise 7.** Does `-DscopeMessage=SYS` automatically become `providers.gradleProperty("scopeMessage")`?  
**Answer:** No, that is a Java system property; use `providers.systemProperty` to read from that source.

**Exercise 8.** Included `gradle.properties` sets `org.gradle.parallel=true`; when invoked from an outer root, is this runtime flag guaranteed to apply?  
**Answer:** No. Per composite docs, runtime flags in an included file do not govern an outer invocation.

**Exercise 9.** Why can an included build behave differently standalone vs. in a composite?  
**Answer:** When standalone it is the root of the invocation, so runtime flags, CLI args, Gradle User Home, and paths can differ.

**Exercise 10.** Can you reference the included library via `implementation(project(":shared-lib"))`?  
**Answer:** Not in the demo, because the included build is not a subproject of the root build.

**Exercise 11.** How do you consume the demo library in root dependencies?  
**Answer:** `implementation("org.example.training:shared-messages:1.0.0")` alongside the matching `includeBuild`.

**Exercise 12.** What does default substitution match on?  
**Answer:** Project group and project name inside the included build.

**Exercise 13.** If the consumer changes the requested version, does that guarantee Gradle reverts to the published JAR?  
**Answer:** No, default composite substitution can still pick the local project by group:name.

**Exercise 14.** What Java line does `./gradlew -q run --args="Ada"` print in the demo?  
**Answer:** `Hello, Ada from composite!`.

**Exercise 15.** Does `java -cp out/app:out/lib training.app.Main Ada` verify Gradle composite substitution?  
**Answer:** No; that is a direct javac/java classpath check.

**Exercise 16.** Does running root `./gradlew test` automatically run the included test suite?  
**Answer:** Not by default. Use `./gradlew :shared-lib:test` or an explicit orchestration task.

**Exercise 17.** Which API lets root run included `:test` via a task reference?  
**Answer:** `gradle.includedBuild("shared-lib").task(":test")`.

**Exercise 18.** An included build lacks a catalog TOML and wants to reuse root's catalog: what should it do?  
**Answer:** Import via `versionCatalogs.create("libs") { from(files("../gradle/libs.versions.toml")) }` or use a shared published catalog.

**Exercise 19.** If an included build already auto-imports a local `libs`, should you create an additional manual catalog also named `libs`?  
**Answer:** No; that causes a name collision. Remove the local catalog when importing an alternative, or use a different name.

**Exercise 20.** Can you call `from(...)` twice to merge two TOMLs into one catalog?  
**Answer:** No; each catalog accepts only one `from` import per the documented API.

**Exercise 21.** Do `pluginManagement` and `dependencyResolutionManagement` have the same responsibility?  
**Answer:** No; they handle plugin resolution and library dependency resolution, respectively.

**Exercise 22.** Root enables `FAIL_ON_PROJECT_REPOS`, included does not. Does root's policy forbid `repositories` in the included build script?  
**Answer:** No; it must be enforced in the included build's settings.

**Exercise 23.** Does two builds sharing Gradle User Home mean root's TOML/catalog is shared?  
**Answer:** No; caches/global settings can be shared, yet build-local catalogs/settings remain separate.

**Exercise 24.** Composite uses local library source without publishing, yet production consumes a published Maven binary. What must be verified before release?  
**Answer:** Published metadata/variants/coordinates and binary consumer tests, not only local substitution.

**Exercise 25.** Included build fails to resolve a plugin from an internal registry while root succeeds. What do you check first?  
**Answer:** Included settings' `pluginManagement.repositories` and scoped credentials.

**Exercise 26.** Does a corporate settings plugin applied across multiple builds merge their settings files into one?  
**Answer:** No; it is a mechanism to **apply shared logic**, while each build keeps its own settings.

**Exercise 27.** Why should you avoid passing secrets in `-Ppassword=...` in CI?  
**Answer:** CLI args can leak in logs, process listings, and shell history, and propagate across the invocation; use secure secret providers.

**Exercise 28.** When the library renames its project from `shared-messages` to `message-kit`, the root dependency stops substituting. What should you inspect?  
**Answer:** group/name matching or explicit `dependencySubstitution` mapping, not task ordering.

**Exercise 29.** Which commands inspect JUnit versions in root and included builds?  
**Answer:** `./gradlew dependencies --configuration testRuntimeClasspath` and `./gradlew :shared-lib:dependencies --configuration testRuntimeClasspath`.

**Exercise 30.** Why should composite isolation not be treated as a sandbox for untrusted code?  
**Answer:** CLI/system/env/Gradle User Home and host/process privileges can be shared; isolation applies only to the build configuration model.

## 29. Safe Composite Build Adoption Checklist

- [ ] Distinguished `include(...)` from `includeBuild(...)`?
- [ ] Both root and included have independent `settings.gradle.kts`?
- [ ] Included build still builds standalone when needed?
- [ ] Build paths and project names have no collisions?
- [ ] Not using `project(":included-build")` across build boundaries?
- [ ] Verified external group:name and substitution behavior?
- [ ] Checked that requested version does not pin the published binary while composite is active?
- [ ] Each build has appropriate plugin repositories?
- [ ] Each build has appropriate dependency repositories?
- [ ] `repositoriesMode` enforced individually per organization policy?
- [ ] Publishing credentials not mistakenly assumed from root settings?
- [ ] Root catalog and included catalog kept distinct?
- [ ] If sharing a catalog, import/publishing is configured explicitly?
- [ ] No duplicate `libs` catalog name between auto and manual creation?
- [ ] No invalid TOML `include` or multiple `from` calls?
- [ ] User-defined project properties in root `gradle.properties` not assumed inherited?
- [ ] CLI `-P` vs. system `-D` clearly distinguished?
- [ ] Runtime `org.gradle.*` properties in composites understood as governed by the outer invocation?
- [ ] Gradle User Home/global properties/init scripts recognized as shared context?
- [ ] Java Toolchains and Wrapper compatible across builds?
- [ ] Root `test` and included `test` executed per CI requirements?
- [ ] `dependencies`/`dependencyInsight` clearly distinguish root vs. included?
- [ ] `build-logic` convention plugins have their own settings/catalog/repository resolution?
- [ ] Dependency publication metadata tested when consuming real binaries?
- [ ] Secrets injected safely, never printed to logs or TOML?
- [ ] Standalone portability considered when referencing relative shared files?
- [ ] Not assuming included builds auto-inherit enterprise security policies?
- [ ] Tested in a clean workspace/CI environment with proper catalogs/repos?

## 30. Official Documentation

- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): included build concepts, scope isolation, `gradle.properties`, task references, dependency substitution, plugin resolution, and limitations.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): auto-import `libs.versions.toml`, `from(files(...))`, publishing catalogs, and import limitations.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): `RepositoriesMode.FAIL_ON_PROJECT_REPOS` and plugin repository policies.
- [Gradle — Centralizing Repositories](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` and repository policies.
- [Gradle — Plugin Management](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `pluginManagement.repositories`, plugin marker resolution, and plugin versions.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): convention plugins, `build-logic` composite build, and project boundaries.
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html): multi-project structure and how included builds are composed.
- [Gradle — Declaring Dependencies Between Subprojects](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): internal project dependencies vs. cross-build substitution.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): Gradle project properties, CLI `-P`, system `-D`, and property precedence.
- [Gradle — Anatomy of a Gradle Build](https://docs.gradle.org/current/userguide/gradle_directories.html): Gradle User Home, caches, global config, and layout.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `java-library`, API/runtime variants, and publication.
- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html): consumer/producer variants and graph semantics.
- [Gradle — Dependency Inspection](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.

**Conclusion:** In a Gradle Composite Build, **each included build is an independent build** with its own `settings`, repositories, pluginManagement, catalog, and user-defined `gradle.properties`. `includeBuild` **connects dependency/task graphs** rather than merging configuration files. Invocation-wide values such as `-P`, `-D`, environment variables, Gradle User Home, and root Gradle runtime settings are **exceptions that must be distinguished**. To share catalogs/policies, import or publish them intentionally; to consume an included build's Java library, use external coordinates and dependency substitution rather than cross-build project paths. When debugging, always ask first: **which build failed, which setting category is involved, and which scope supplied the data?**
