# `includeBuild` in Settings and Included Builds: Gradle Composite Builds

## 1. What Problem Do Composite Builds Solve?

Suppose a Java application depends on an internal library `com.acme.learning:message-lib:1.0.0`. In a conventional workflow, the library team must **build and publish** the JAR to a Maven repository (or Maven Local), and only then can the application fetch the published version. When modifying both the application and the library simultaneously, the repeated publish–consume cycle slows development and makes it easy to accidentally test stale artifacts.

**Composite builds** allow Gradle to combine **multiple otherwise independent Gradle builds** into **a single build tree**. The main build declares in `settings.gradle.kts`:

~~~kotlin
includeBuild("library-kit")
~~~

When a project in the included build has a `group` and `name` matching an external module dependency in the consuming build, Gradle can **substitute that module dependency with the source project**, automatically wiring the tasks needed to produce the artifact. As a result, code changes in the library can be consumed by the application on the very next build **without publishing a JAR first**.

Key points to remember:

- `include("app")` adds a **subproject** to **the same Gradle build**.
- `includeBuild("library-kit")` adds **another Gradle build** to the composite. That build has its **own** Settings, project hierarchy, repositories, plugins, and properties.
- `implementation(project(":shared"))` is used when `:shared` is a subproject **in the same build**.
- `implementation("com.acme.learning:message-lib:1.0.0")` remains the right notation when the module comes from an **included build**; Gradle can automatically substitute it with the local project having matching coordinates.
- `pluginManagement { includeBuild("build-logic") }` is an important use case when the included build **provides Gradle plugins**, especially settings plugins or convention plugins that must resolve early.

Composite builds are useful for library–consumer co-development, organizing a monorepo into independent builds, and sharing build logic. However, they do **not** mean every task in included builds runs automatically when you invoke `./gradlew build` from the root, nor are root configurations inherited by child builds.

This lesson uses **Gradle Kotlin DSL** and **Java 17**. The full primary example includes a Java application, an included library, and JUnit tests. The build-logic plugin section is a **separate architectural alternative**, placed apart to avoid mixing the two goals.

## 2. Build, Project, Subproject, Included Build, and Build Tree

Commonly confused terms:

| Term | Definition | Example |
| --- | --- | --- |
| Root build | The build whose Gradle Wrapper is invoked as the entry point. | The `consumer-app/` directory. |
| Root project | The top-level project of a build, with project path `:` inside that build. | `consumer-app` root. |
| Subproject | A project declared via `include(...)` within **the same Settings**. | `:app`. |
| Included build | Another build attached via `includeBuild(...)`, with its own Settings. | `library-kit/`. |
| Composite build | A build tree consisting of the root build and included builds. | Consumer + library. |
| Build-tree path | A path prefixed with **build identity** to identify tasks/projects across the whole tree. | Typically `:library-kit:jar`. |
| Dependency substitution | Replacing an external module request with a local project dependency. | Module `message-lib` → included build project. |
| Plugin build | An included build that supplies Gradle plugins for use in build scripts. | `build-logic`. |

A diagram:

~~~text
Composite build tree
|
+-- Root build: consumer-app/
|    |-- settings.gradle.kts
|    |-- root project ":"
|    +-- subproject ":app"
|
+-- Included build: library-kit/
     |-- settings.gradle.kts (separate)
     |-- root project ":" INSIDE library-kit
     +-- build.gradle.kts of library-kit
~~~

Each build has a root project path `:` **scoped to its own build**. For the Gradle CLI to tell them apart, the build tree uses build identities/paths; thus a task at the root of an included build can be invoked from the root build as `:library-kit:jar`, whereas the `IncludedBuild.task(":jar")` API uses the task path **internal to the included build**.

**Do not reference** a project in an included build via `project(":library-kit")` from the root build unless you declared `library-kit` as a true subproject of the root (which is a different structure). This is the most common mistake when learning composite builds.

## 3. How Does `include(...)` Differ from `includeBuild(...)`?

### 3.1. Multi-Project Build

~~~kotlin
// settings.gradle.kts
rootProject.name = "shop"

include("app", "shared")
~~~

In this case:

- `:app` and `:shared` belong to the same Settings/root build.
- The app can use `implementation(project(":shared"))`.
- `./gradlew :shared:build` invokes the shared subproject.
- Subprojects are subject to shared/root build logic according to the plugins and configurations applied.
- `./gradlew build` from the root typically selects matching `build` tasks across the subproject tree via task-selector semantics.

### 3.2. Composite Build

~~~kotlin
// settings.gradle.kts
rootProject.name = "shop"

include("app")
includeBuild("shared-library")
~~~

In this case:

- `:app` is a subproject of the root build.
- `shared-library` is **an independent build**, not a `:shared-library` subproject in the root.
- The included build can have its own `settings.gradle.kts`, multiple subprojects, version catalog, and repository configuration.
- The app references that library via module coordinates, and composite dependency substitution selects local source if it matches.
- Tasks of the included build are invoked using a build-tree path or `gradle.includedBuild(...).task(...)`.

| Question | `include("shared")` | `includeBuild("shared")` |
| --- | --- | --- |
| What does it add? | A project belonging to the root build. | An independent build. |
| Separate Settings required? | No; uses root Settings. | Should have its own Settings to run standalone and define project names. |
| Dependency in app | `project(":shared")`. | Substituted module GAV, e.g. `"com.acme:shared:1.0"`. |
| Scope of project path `:` | Root project of the same build. | Each build has its own root project. |
| Auto-share root repos/properties? | Can be shared if root configures subprojects. | **No** by default; each build is separate. |
| Can it be built independently? | Subproject is tied to root Settings. | Included build can run on its own with an appropriate Wrapper/Gradle. |
| Can it swap unpublished library? | No publish needed since it is a project dependency. | No publish needed thanks to composite substitution. |
| Task path via CLI | `:shared:jar`. | Often `:shared:jar` **under build identity** if no collision, but semantics belong to included build. |

The last row must be understood via **build-tree naming**: an included build named `shared` and a root subproject with the same name will suffer a namespace collision; Gradle requires non-overlapping build-tree paths. Do not use two constructs with the same path and expect Gradle to guess.

## 4. Complete Lab: Java 17 App Consuming a Library from an Included Build

Goal: the main build `consumer-app` has subproject `:app`; the library source lives in included build `library-kit`. When the app declares `implementation("com.acme.learning:message-lib:1.0.0")`, Gradle uses the local `library-kit` source instead of downloading a `message-lib` JAR from a repository.

### 4.1. File Structure

~~~text
consumer-app/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── app/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/app/Main.java
│       └── test/java/demo/app/MainTest.java
└── library-kit/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/
        ├── main/java/demo/lib/Messages.java
        └── test/java/demo/lib/MessagesTest.java
~~~

**Prerequisites:** A working Gradle Wrapper at the root, an appropriate JDK 17 found or provisioned, and Maven Central reachable to download JUnit on the first test run. If you only run `:app:run`, production code uses no third-party libraries; the local included library is built from source. No need to publish `message-lib` to Maven Local.

### 4.2. Root `consumer-app/settings.gradle.kts`

~~~kotlin
rootProject.name = "consumer-app"

include("app")

// Relative path to the root directory of another build.
includeBuild("library-kit")
~~~

Read carefully:
- `include("app")` creates root-build subproject `:app`.
- `includeBuild("library-kit")` attaches the **entire build** located in directory `library-kit` into the build tree.
- The path `"library-kit"` is resolved **relative to the Settings directory** of `consumer-app`.
- `library-kit/settings.gradle.kts` is an independent Settings file; it is not replaced by the root Settings.
- Do not declare `include("library-kit")` in the root build: that is a different subproject structure.
- Do not write `project(":library-kit")` in app dependencies: an included build is not a root subproject.

### 4.3. Root `consumer-app/build.gradle.kts`

~~~kotlin
plugins {
    base
}

// An optional root aggregator for both test suites.
tasks.register("verifyComposite") {
    group = "verification"
    description = "Tests app and the independently included library"

    dependsOn(":app:test")
    dependsOn(gradle.includedBuild("library-kit").task(":test"))
}
~~~

The root applies the **Base plugin** to get lifecycle tasks like `build`, `check`, and `clean`. `verifyComposite` is an **explicitly registered** custom task; it does not appear automatically when calling `includeBuild`.

Key points:
- `gradle.includedBuild("library-kit")` returns the **IncludedBuild API**.
- `.task(":test")` references the `test` task on the **root project inside** `library-kit`.
- `dependsOn(":app:test")` uses the task path of project `:app` in the root build.
- Both tasks are added to the graph when invoking `./gradlew :verifyComposite`.
- Without registering an aggregator, `./gradlew :build` at the root does not automatically require all of `library-kit:build`.

### 4.4. `consumer-app/app/build.gradle.kts`

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.Main")
}

dependencies {
    // Still use external module coordinates just as if the library were published.
    implementation("com.acme.learning:message-lib:1.0.0")

    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Here, module version `1.0.0` keeps the dependency declaration clear and aligned with a published release example. **Automatic composite substitution relies primarily on `group:name` of the included project**, not on proving the requested version equals `project.version`. Other version requests for the same `group:name` can also be substituted with local source. Therefore, **do not treat composite substitution as an exact published-artifact version check**; this is explained in detail later.

`mavenCentral()` serves the JUnit dependencies and also allows fallback module resolution if includeBuild is removed; in this lab `message-lib` **does not need** to exist on Maven Central because the local included build replaces it.

### 4.5. `consumer-app/app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.lib.Messages;

public final class Main {
    private Main() {
    }

    public static String message() {
        return "COMPOSITE_OK=" + Messages.text();
    }

    public static void main(String[] args) {
        System.out.println(message());
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

If the module dependency fails to resolve, the Java compiler reports that `demo.lib.Messages` cannot be found. This provides a clear test that the app genuinely consumes the included library class rather than printing hard-coded text.

### 4.6. `consumer-app/app/src/test/java/demo/app/MainTest.java`

~~~java
package demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {
    @Test
    void usesLocalLibraryThroughComposite() {
        assertEquals(
            "COMPOSITE_OK=hello from local source",
            Main.message()
        );
    }
}
~~~

### 4.7. Included `library-kit/settings.gradle.kts`

~~~kotlin
rootProject.name = "message-lib"
~~~

This is the **separate Settings** of the included build. The name `message-lib` is the **project name** of the root project in that build; it differs from the directory name `library-kit`, which is typically used as the build identity/path when included.

This naming separation is intentional:
- External module name used for auto-substitution: `message-lib`.
- Included build directory/identity is typically `library-kit`.
- Task path inside the included build remains `:jar`/`:test`.
- Composite CLI path is typically `:library-kit:jar`/`:library-kit:test`, subject to configured build name and no collisions.

### 4.8. Included `library-kit/build.gradle.kts`

~~~kotlin
plugins {
    `java-library`
}

group = "com.acme.learning"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

With Settings from section 4.7:
- `project.group` = `com.acme.learning`.
- `project.name` = `message-lib`.
- By default, Gradle determines that the included build can supply module `com.acme.learning:message-lib`.
- The app dependency `com.acme.learning:message-lib:1.0.0` has a **matching group:name**, so it is substituted with the source project.
- The library build has its own `repositories { mavenCentral() }`. Root/app repository settings are **not automatically inherited** into the included build.
- The library build **can be opened and run standalone** if a compatible Gradle and JDK 17 are available.

### 4.9. `library-kit/src/main/java/demo/lib/Messages.java`

~~~java
package demo.lib;

public final class Messages {
    private Messages() {
    }

    public static String text() {
        return "hello from local source";
    }
}
~~~

### 4.10. `library-kit/src/test/java/demo/lib/MessagesTest.java`

~~~java
package demo.lib;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MessagesTest {
    @Test
    void returnsMessage() {
        assertEquals("hello from local source", Messages.text());
    }
}
~~~

### 4.11. Running Verification in the Composite

From the root directory `consumer-app`:

~~~bash
./gradlew --version
./gradlew projects

# Inspect dependency resolution: local included project is substituted in.
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency message-lib

# Run the program in app (without publishing the library).
./gradlew -q :app:run --args="alpha beta"

# Run each project/build and the aggregator.
./gradlew :app:test
./gradlew :library-kit:test
./gradlew :verifyComposite

# Preview the actual task graph before running.
./gradlew :app:run --dry-run
./gradlew :verifyComposite --dry-run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :app:dependencies --configuration runtimeClasspath
.\gradlew.bat -q :app:run --args="alpha beta"
.\gradlew.bat :app:test
.\gradlew.bat :library-kit:test
.\gradlew.bat :verifyComposite
~~~

**Stdout printed by `Main.main`, exactly two lines:**

~~~text
COMPOSITE_OK=hello from local source
ARG_COUNT=2
~~~

The dependency substitution line in `:app:dependencies` conveys `com.acme.learning:message-lib:1.0.0 → project ...`, but the **exact formatting and displayed build-tree paths vary by Gradle version**; do not treat one fixed transcript line as the only valid output. What matters is that Gradle selects the **local included project** instead of using a published JAR.

`:app:run` may trigger compile/archive tasks in `library-kit` because the app needs the library artifact. However, it **does not automatically run all of `library-kit:test`**: tests belong to a separate lifecycle. `:verifyComposite` was created to explicitly request both test suites.

### 4.12. Verifying Java 17 Independently of Gradle

If you want to isolate Java syntax errors from Gradle composite errors, from the root on Linux/macOS:

~~~bash
mkdir -p build/manual/lib build/manual/app

javac -encoding UTF-8 -d build/manual/lib \
    library-kit/src/main/java/demo/lib/Messages.java

javac -encoding UTF-8 -cp build/manual/lib \
    -d build/manual/app \
    app/src/main/java/demo/app/Main.java

java -cp build/manual/lib:build/manual/app demo.app.Main alpha beta
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual/lib | Out-Null
New-Item -ItemType Directory -Force build/manual/app | Out-Null

javac -encoding UTF-8 -d build/manual/lib library-kit/src/main/java/demo/lib/Messages.java
javac -encoding UTF-8 -cp build/manual/lib -d build/manual/app app/src/main/java/demo/app/Main.java

java -cp "build/manual/lib;build/manual/app" demo.app.Main alpha beta
~~~

Both approaches print the exact same two Java lines shown above. **The `:` in a Java classpath on Linux/macOS is a path separator, not a Gradle project path**; Windows uses `;`. Manual compilation **only verifies Java code and classpath**, not that Gradle substitution is configured properly. To verify the composite mechanism, use `:app:dependencies` and run Gradle.

## 5. An Included Build Is Independent and Does Not Share Settings

Each included build can have:

~~~text
library-kit/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── gradle/libs.versions.toml
└── src/...
~~~

This independence has several consequences:

- **Repositories:** `repositories` and `pluginManagement.repositories` of the main build do not automatically become repositories of the included build.
- **Plugins:** applying a plugin in the root build does not mean the included build also applies that plugin.
- **Version catalog:** `libs` of the main build is not automatically available in the other build.
- **`buildSrc`:** buildSrc of one build is not automatically buildSrc of another build.
- **Gradle properties:** user-defined properties written in the root build's `gradle.properties` **do not automatically appear** in the included build. Properties passed via CLI `-P...` and system properties `-D...` can enter the invocation according to Gradle's rules.
- **Runtime Gradle properties:** certain `org.gradle.*` properties for the entire invocation runtime/features are read from the root build and apply invocation-wide; do not assume copies in included-build `gradle.properties` take effect.
- **Build lifecycle:** root `:build` does not automatically execute every included build's `:build`.
- **Toolchain/JDK:** an included build can declare its own Java toolchain; the Gradle Wrapper running the composite determines the Gradle runtime version for that invocation.
- **Task paths:** when invoking from the root build, distinguish the build-tree prefix from task paths internal to a build.

For example, the root build has `gradle.properties`:

~~~properties
teamFeatureFlag=enabled
~~~

Do not expect `providers.gradleProperty("teamFeatureFlag")` inside the included build to read this value by default unless passed through a supported mechanism. You can supply it via CLI:

~~~bash
./gradlew -PteamFeatureFlag=enabled :library-kit:help
~~~

or put the property in `library-kit/gradle.properties` so that build can run standalone, depending on your contract. Never copy secrets from root into an included build via logging or hard-coded build scripts; use CI secrets/environment when needed.

## 6. How Does Gradle Identify Build Identity and Task Paths?

An included build has a **build identity** that distinguishes it across the build tree. It is usually derived from the included build's directory name. In the lab, the directory is `library-kit` and the root project inside is named `message-lib`.

Examples from root:

~~~bash
./gradlew :app:compileJava
./gradlew :library-kit:compileJava
./gradlew :library-kit:test
./gradlew :library-kit:jar
~~~

Task `:library-kit:test` is a **task in the root project of the included build**, not a `:library-kit` subproject of consumer-app. When an included build has subprojects, the task path extends like:

~~~text
:library-kit:core:test
~~~

where `core` is a subproject inside `library-kit`.

When using the included build API in root `build.gradle.kts`:

~~~kotlin
tasks.register("runLibraryTests") {
    dependsOn(
        gradle.includedBuild("library-kit").task(":test")
    )
}
~~~

`task(":test")` is the project-root task path **inside** library-kit, not the global path `:library-kit:test`.

### Renaming the Build to Avoid Collisions

Gradle requires **unique build paths**, and an included build path must not overlap an existing root project path. If directory `tools` collides with root subproject `:tools`, you can rename the included build identity in Settings:

~~~kotlin
includeBuild("tools") {
    name = "tools-source"
}
~~~

This is an **alternative way to set the included build's name**; do not use it alongside another `includeBuild("tools")` pointing to the same path. Then use the assigned build name with `gradle.includedBuild("tools-source")` and the corresponding build-tree task path.

Do not resolve namespace collisions by randomly renaming Java packages or Maven groups: the collision is in the **Gradle build-tree path**, not in Java packages.

### Nested Composite Builds

An included build can include another build. Modern Gradle **flattens** composite structures in the build tree: included builds are treated under the same parent in terms of identity/graph, rather than always creating deeply nested hierarchies for each include. Avoid guessing task paths from filesystem directory depth; use `projects`/task reports and `gradle.includedBuild(...)` with the actual build identity.

## 7. Automatic Dependency Substitution: Group and Name

Gradle inspects projects in included builds and creates default substitution rules based on the pair:

~~~text
project.group : project.name
~~~

In the lab:

~~~text
Library project group = com.acme.learning
Library project name  = message-lib

External request = com.acme.learning:message-lib:1.0.0
                         |          |
                         +----------+  match group:name
                                    |
                 substitute → included project source
~~~

Version `1.0.0` in the app dependency is useful when not running a composite, but **default substitution relies on group/name rather than matching a published module by requested version**. Therefore, a project requesting `com.acme.learning:message-lib:0.9.0` can still be substituted with local source at project version 1.0.0.

**Consequence:** if you are testing the **exact binary published at version 0.9.0**, do not use default composite substitution and claim the result is the 0.9.0 binary. You are testing **current local source**. To compare against the published version, use a build/configuration without substitution or configure disabling substitution for a verification configuration (section 11).

### When Substitution Does Not Trigger Automatically

- The included project does not set `group`; the default group may be `undefined`.
- `rootProject.name` or `project.name` does not match the published artifact ID.
- The library publishes with an `artifactId` different from the project name.
- There are multiple publications for one project and module coordinates do not reflect default project identity.
- Custom variants/publication metadata differ from the project's `default` configuration.
- The included build is not actually included in the running build or the included path does not exist.
- The dependency belongs to a module with a different group/name; sharing only version or Java package is insufficient.

**Pitfall to avoid:** renaming the `library-kit` directory does not automatically change `rootProject.name = "message-lib"` or `project.group`. Build identity and module coordinates are **two separate naming systems**.

## 8. Explicit Dependency Substitution When Module Names Do Not Match

Sometimes a local library has project name `message-lib` while the published Maven module is named `legacy-messages`. Gradle auto-substitution does not automatically know that alias.

In `consumer-app/settings.gradle.kts`, you can write:

~~~kotlin
rootProject.name = "consumer-app"
include("app")

includeBuild("library-kit") {
    dependencySubstitution {
        substitute(
            module("com.acme.learning:legacy-messages")
        ).using(
            project(":")
        )
    }
}
~~~

**This is a replacement Settings file** for section 4.2; do not add a second `includeBuild("library-kit")`. Inside the block:
- `module("com.acme.learning:legacy-messages")` specifies the external module coordinate to replace.
- `project(":")` is the **root project of the included build library-kit**, not the root project of consumer-app.
- `using(project(":"))` binds the external module to the local project.
- If the included build contains subproject `:core`, use `project(":core")` within the included build's scope.

The app can declare:

~~~kotlin
dependencies {
    implementation("com.acme.learning:legacy-messages:1.0.0")
}
~~~

and Gradle uses project `library-kit` according to the rule. This is an **illustrative alternative**; do not paste it into the original lab if the app still uses `message-lib` and needs no alias.

### Version and Explicit Substitution

Explicit module substitution as shown above typically operates on module group:name; it **does not enforce matching the exact version by default**. If testing policy requires version-specific substitution, build appropriate rules/conditions via resolution strategy and test the graph rather than assuming Gradle compares versions automatically.

### Where Do Rules Apply?

Substitutions declared in one composite **do not automatically propagate across all builds**. When running `library-kit` by itself, library-kit's own Settings has no knowledge of the alias rule declared by the consumer unless that build configures the corresponding rule itself. Prefer aligning `group`/`project.name` with publication coordinates whenever possible, as auto-substitution leads to fewer surprises.

## 9. Multi-Project Included Builds: One Build Can Have Multiple Modules

`includeBuild` adds an **entire build**, not just a root project. Example layout:

~~~text
consumer-app/
├── settings.gradle.kts
└── utility-build/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── text-utils/build.gradle.kts
    └── number-utils/build.gradle.kts
~~~

Included Settings:

~~~kotlin
rootProject.name = "utility-build"
include("text-utils", "number-utils")
~~~

The build can configure group in each subproject:

~~~kotlin
// utility-build/text-utils/build.gradle.kts
plugins {
    `java-library`
}

group = "com.acme.utils"
version = "1.0.0"
~~~

and similarly for `number-utils`.

Consumer dependencies:

~~~kotlin
dependencies {
    implementation("com.acme.utils:text-utils:1.0.0")
    implementation("com.acme.utils:number-utils:1.0.0")
}
~~~

If both included projects have matching group/name, Gradle can substitute each module individually. Run tasks from the composite root:

~~~bash
./gradlew :utility-build:text-utils:jar
./gradlew :utility-build:number-utils:build
~~~

**These snippets are configuration fragments**, not a complete runnable Java lab: they require source files, JDK, and appropriate plugin settings. The goal is to illustrate how `includeBuild` provides multiple projects and how task paths add a build prefix.

However, **do not** use:

~~~kotlin
// Antipattern: the included project does not belong to the root project hierarchy.
dependencies {
    implementation(project(":utility-build:text-utils"))
}
~~~

This project path syntax does not reference an included build. Use external module coordinates and Gradle substitution.

## 10. Invoking Tasks in an Included Build via CLI and IncludedBuild API

There are two cases:

### 10.1. Direct Invocation from Terminal

~~~bash
./gradlew :library-kit:jar
./gradlew :library-kit:test
./gradlew :library-kit:build
~~~

These paths use the lab's `library-kit` build identity. When an included build is a multi-project build with `:core`, the full task path can be `:library-kit:core:jar`.

**Do not assume** `./gradlew build` from the consumer root automatically runs every `build` task of all included builds. The task selector `build` operates within the root build's project hierarchy; included builds are triggered when dependency substitution/task dependencies require them. To test both app and library, invoke explicit tasks or use the root aggregator `verifyComposite`.

### 10.2. Root Task Depending on an Included Build Task

~~~kotlin
tasks.register("runLibraryJar") {
    dependsOn(
        gradle.includedBuild("library-kit").task(":jar")
    )
}
~~~

This is a fragment for the root project. Run:

~~~bash
./gradlew :runLibraryJar
~~~

Gradle adds the included build's JAR task to the graph. `gradle.includedBuild("library-kit")` is useful because it depends on the exact **build identity**, while `task(":jar")` has path semantics **internal to the included build**.

### 10.3. What to Avoid: Accessing Project Instances Directly Across Build Boundaries

Do not use `project(":library-kit")` or Kotlin APIs as if an included build shares `Project` instances with the root build. Gradle composites enforce isolation and provide the dedicated `IncludedBuild` API. Cross-build task dependencies use `gradle.includedBuild(...).task(...)`; cross-build library dependencies use module notation and substitution. Do not attempt to grab a subproject object and mutate tasks/extensions of an included build from the root.

## 11. What If You Need the Published Binary Instead of Local Source?

Suppose you want two kinds of checks:
1. App linked with local `message-lib` source via composite.
2. A regression test comparing the **published artifact** `message-lib:1.0.0` from a repository.

In a composite, substitution rules can apply broadly and **override module resolution**, even when the requested version is a published one. Gradle lets you disable global composite substitutions **on a specific configuration**.

Example **illustrative Kotlin DSL fragment** in a Java project:

~~~kotlin
val publishedRuntimeClasspath by configurations.creating {
    isCanBeConsumed = false
    isCanBeResolved = true

    extendsFrom(configurations.runtimeClasspath.get())

    resolutionStrategy.useGlobalDependencySubstitutionRules = false

    attributes.attribute(
        Usage.USAGE_ATTRIBUTE,
        objects.named(Usage.JAVA_RUNTIME)
    )
}
~~~

You must import `org.gradle.api.attributes.Usage` in the build script (or use the fully qualified type). This configuration is designed to try resolving the binary from repositories without altering global `runtimeClasspath`. **Whether it succeeds depends on the published module truly existing, having adequate repositories, and matching attributes/variants.** In the lab, `message-lib` has not been published, so when disabling substitution you should **expect resolution to fail** if no corresponding artifact exists in a repository.

Do not run `--offline` and conclude the published artifact exists just because the cache happens to hold a copy; check files/checksums/module metadata and CI repository provenance when regression accuracy matters.

## 12. Cases Where Composite Substitution Differs from Actual Publication

According to Gradle documentation, included project dependency substitution has important limitations when published metadata/artifacts differ from the project's `default` configuration.

Risk examples:

- The project customizes the POM/Ivy descriptor with logic outside the source project's variants.
- A project produces multiple publications with different `artifactId`/variants.
- There are `sources`, `javadoc`, custom classifiers, or capabilities not accurately modeled in the project default.
- Published Gradle Module Metadata contains special variants/capabilities that the local default configuration does not reflect.
- Published POM uses altered dependencies or custom rewrites.
- The library uses packaging/metadata not matching the Gradle project's default output.

In these cases, a composite build **may not faithfully reproduce the dependency resolution behavior of the published artifact**, even when explicit substitution points to the right project.

Safe workflow:
1. Test local source rapidly with composite during development.
2. Have a job that tests the **actual published artifact** from a repository or controlled Maven Local.
3. Inspect POM/Gradle Module Metadata, variants, classifiers, and transitive dependencies.
4. When multiple publications exist, determine how each published coordinate maps and whether the default project configuration is compatible.
5. Do not assume successful local compilation proves 100% published consumer compatibility.

### Performance and Configuration-on-Demand

Gradle needs to know which module coordinates an included build provides. With auto-substitution, Gradle may have to configure many projects in an included build to discover group/name. When an included build has very many projects, this becomes a performance factor. Explicit substitution rules can reduce discovery in certain modes, at the cost of managing mappings and risking missed modules. Measure configuration time and check your Gradle version rather than adding arbitrary optimizations.

## 13. Second Mechanism: `pluginManagement { includeBuild("build-logic") }`

Another application of composite builds is supplying **Gradle binary/convention plugins** to build scripts. This section is an **independent alternative**, not replacing the library dependency logic in the lab.

### 13.1. Why Does a Plugin Build Differ from a Library Build?

Java library:
- Consumer code has `implementation("group:module:version")`.
- Gradle composite replaces the module dependency with local project source.

Gradle plugin:
- Build script has `plugins { id("company.java-conventions") }`.
- The plugin must be on the **plugin resolution classpath** **before** the project body is configured.
- For project/settings plugins, Gradle docs prefer including the plugin-producing build via `pluginManagement.includeBuild` so the Plugins DSL resolves cleanly.
- Do not just write `implementation(project(":build-logic"))`: it does not apply a Gradle plugin and build-logic is not a subproject.

### 13.2. Structure of build-logic

~~~text
team-build/
├── settings.gradle.kts
├── core/
│   ├── build.gradle.kts
│   └── src/main/java/demo/core/Feature.java
└── build-logic/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/kotlin/company.java-conventions.gradle.kts
~~~

Root `team-build/settings.gradle.kts`:

~~~kotlin
pluginManagement {
    // Must be processed early, before project Plugins DSL.
    includeBuild("build-logic")

    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "team-build"
include("core")
~~~

Included `build-logic/settings.gradle.kts`:

~~~kotlin
rootProject.name = "build-logic"
~~~

Included `build-logic/build.gradle.kts`:

~~~kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
~~~

Precompiled script convention plugin `build-logic/src/main/kotlin/company.java-conventions.gradle.kts`:

~~~kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

Consumer `core/build.gradle.kts`:

~~~kotlin
plugins {
    id("company.java-conventions")
}
~~~

This is a **complete set of files to understand plugin resolution**; to actually run `core:compileJava`, you need to add a Java class and a compatible Gradle Wrapper/JDK. Do not mix root code from the `message-lib` app lab into this model. Hyphenated core plugins `java-library` and `kotlin-dsl` use Kotlin backtick identifiers inside the `plugins` block.

### 13.3. Role of Each Layer

- `pluginManagement { includeBuild("build-logic") }`: informs Gradle of the **plugin implementation source** before processing project `plugins`.
- `build-logic`: standalone Gradle build packaging precompiled script plugins.
- `company.java-conventions.gradle.kts`: filename generates plugin ID `company.java-conventions` by precompiled script plugin convention.
- `core/build.gradle.kts` applies the plugin by ID; no need to publish the convention plugin to the Plugin Portal.
- `java-library` is the core plugin applied by the convention plugin, giving `core` Java source sets/tasks.
- `java.toolchain` inside the convention plugin configures Java 17 for projects applying the plugin.

**Distinction:** `pluginManagement.includeBuild(...)` resolves the **plugins DSL**; top-level `includeBuild(...)` is common for **library module dependency substitution**. Gradle docs allow plugins to be provided via included builds through several mechanisms, but for settings plugins and unpublished plugins in `plugins { }`, **putting the include inside `pluginManagement` is the clear, reliable choice**.

### 13.4. What Special Requirement Applies to Settings Plugins?

When a plugin must be applied **directly inside `settings.gradle.kts`**, Gradle needs to find it before evaluating the Settings plugins block. Pattern:

~~~kotlin
pluginManagement {
    includeBuild("my-settings-plugin")
}

plugins {
    id("my-settings-plugin")
}

rootProject.name = "team-build"
~~~

This is an **illustrative Settings snippet**, usable only if included build `my-settings-plugin` provides that plugin ID and an implementation targeting `Settings`. Do not apply a project-only Java plugin to Settings and expect `compileJava`.

## 14. Composite via CLI `--include-build` Instead of Settings

Besides fixed declarations in Settings, Gradle supports creating a temporary composite at invocation time:

~~~bash
./gradlew --include-build library-kit :app:run --args="alpha beta"
~~~

**This is an alternative approach:** remove `includeBuild("library-kit")` from main Settings before running this command to observe the difference. It is useful when testing a local checkout of a library during development without committing Settings changes.

Things to remember:

- `--include-build` turns the root invocation into a composite and enables corresponding module substitution.
- The included build directory must still exist and have valid Settings/build files.
- It does not guarantee plugin resolution via `plugins { }` for unpublished plugins as reliably as `pluginManagement.includeBuild`; prefer the Settings approach for build logic.
- Reproducible CI builds should usually commit `includeBuild(...)` or use clear scripts/policies rather than implicitly relying on a flag a developer might forget.
- To resolve the dependency from a **published binary** in CI, omit `--include-build` or configure a published-only configuration.

### Co-Development with an External Repository

For example:

~~~text
workspace/
├── consumer-app/
│   └── settings.gradle.kts
└── message-lib-source/
    └── settings.gradle.kts
~~~

In `consumer-app/settings.gradle.kts`:

~~~kotlin
rootProject.name = "consumer-app"
include("app")
includeBuild("../message-lib-source")
~~~

Relative paths start from the **directory containing the main Settings file**, regardless of the current terminal location. Absolute paths work, but **you should not hard-code** personal paths like `C:\Users\...` into a repository because CI and other developers use different machines.

## 15. Versions, Wrapper, Task Graph, and IDE in a Composite

### 15.1. Which Build's Gradle Wrapper Is Used?

When standing at the composite root and running `./gradlew`, **the root's Wrapper launches the Gradle invocation**. An included build can have its own Wrapper for standalone runs, but that does not mean the root invocation switches Gradle runtimes mid-task-graph to match the included build's Wrapper.

If individual builds target different Gradle versions, verify plugin/API compatibility when running them together in a composite. Avoid treating “the included build has a different `gradle-wrapper.properties`” as a mechanism that completely isolates Gradle runtimes.

### 15.2. Task Dependencies Can Cross Build Boundaries

When the app uses a local library variant, Gradle automatically pulls in artifact-producing tasks of the included project. You **do not** need to write:

~~~kotlin
// Not needed to wire the library onto the app compile classpath.
tasks.named("compileJava") {
    dependsOn(gradle.includedBuild("library-kit").task(":build"))
}
~~~

This is an **antipattern**: it forces the entire library build/test before compiling the app without replacing the module dependency declaration. Keep:

~~~kotlin
dependencies {
    implementation("com.acme.learning:message-lib:1.0.0")
}
~~~

and let Gradle's variant-aware dependency resolution wire the necessary producers. For independent task orchestration, use `IncludedBuild.task(...)` like `verifyComposite` in the lab.

### 15.3. IDE and Workspace

Gradle IDE integrations typically recognize included builds, create source project mappings, and support stepping into code across consumer and library. However, results depend on the IDE/Gradle version and import settings.

If the IDE still points to the published JAR instead of local source:
1. Check whether the Settings used by the IDE contains `includeBuild(...)`.
2. Refresh/reimport the Gradle project with the right Wrapper.
3. Check `:app:dependencies --configuration runtimeClasspath` for substitution.
4. Ensure group/name match and the included build applies the Java plugin properly.
5. If the IDE cached an old model, refresh the project model; avoid immediately wiping all caches.

### 15.4. `--dry-run` and Logs

~~~bash
./gradlew :app:run --dry-run
./gradlew :app:compileJava --info
./gradlew :library-kit:tasks --all
./gradlew :verifyComposite --dry-run
~~~

`--dry-run` prints the planned task graph without compiling or running code. `--info` increases resolution/execution detail; do not hard-match log wording as it varies across Gradle versions.

Individual tasks may be marked `UP-TO-DATE`/`FROM-CACHE`, so a successful app run will not always show fresh compile task actions. When testing source changes, use `--rerun-tasks` deliberately if needed and inspect metadata rather than assuming an absent compile line means substitution failed.

## 16. Unique Identities: Project Paths and Build Paths Are Separate Namespaces

Gradle composites require every project to have a unique identifier across the build tree. Watch out for two conditions:

1. Included builds must not share the **same build path/identity**.
2. An included build path must not collide with a project path already existing in the root build.

For example, if root Settings already has:

~~~kotlin
include("tools")
~~~

and you add:

~~~kotlin
includeBuild("tools")
~~~

pointing to the same directory or a different build with the same path, it can cause collisions or an invalid structure. Do not expect Gradle to merge the two entities. If needed, rename the included build path:

~~~kotlin
includeBuild("shared-build-tools") {
    name = "team-tools-build"
}
~~~

With nested composites, an included build can itself contain other included builds; Gradle generally flattens the build tree, so names must be unique across the whole tree, not only among direct siblings.

### Build Name Is Not Maven Artifact ID

Setting `name = "team-tools-build"` clarifies task paths/IncludedBuild APIs, **without changing `group`/`project.name`** of the library or changing the module coordinates used by composite auto-substitution.

## 17. Avoiding Conflicts When Multiple Gradle Processes Run One Included Build

A composite build lets multiple roots share the same local included build. However, when **multiple independent Gradle invocations** concurrently include the same build directory, contention over caches/build outputs/locks can occur, especially on shared filesystems. Gradle documents limitations regarding project locks across concurrent composites.

Ways to mitigate risk:

- Each CI job uses an isolated checkout/workspace.
- Avoid letting two builds write to the same included build output directory whenever possible.
- Use standard Gradle caches rather than ambiguously sharing `build/` files via symlinks.
- If sharing a checkout is unavoidable, coordinate schedules/locks at the CI level.
- Do not override `buildDirectory` of included projects to a shared global path with root projects.
- For build logic, prefer included build convention plugins over copying code into multiple root scripts and concurrently editing the same source.

Do not assume that because a composite runs in one Gradle invocation, **every** separate invocation from an IDE or another terminal is automatically serialized like the same invocation.

## 18. Troubleshooting: `includeBuild` Has No Effect

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Project with path ':library-kit' could not be found` | Using `project(":library-kit")` as a subproject. | Use external module GAV + composite substitution. |
| App still downloads published JAR | group/name mismatch, included build not included in active Settings. | Check `library-kit/build.gradle.kts`, rootProject.name, and `:app:dependencies`. |
| `includeBuild("...")` cannot find build | Relative path not resolved from Settings directory. | Fix relative path or ensure checkout is in the expected location. |
| Gradle fails because included project directory is missing | Build path/settings/project directories do not exist. | Create real directories; check Gradle 9 strict validation. |
| Module name `legacy-messages` does not match project `message-lib` | Auto-substitution uses group:name. | Align publication name or use explicit substitution. |
| Root `repositories` are present, but library tests fail to resolve JUnit | Included build does not inherit root repos. | Add repositories in the included build or via a common convention plugin. |
| Root `gradle.properties` has a flag, but included build cannot read it | User-defined properties are not auto-shared. | Use CLI `-P` or define the property inside the included build. |
| `:library-kit:jar` reports “task not found” | Different build identity/path, Jar plugin not applied, or task missing. | Check `projects`, build name, `:library-kit:tasks --all`. |
| `:app:run` compiles, yet `:library-kit:test` fails | App consumption only triggers artifact producers, not library tests. | Explicitly invoke library tests or a root aggregator. |
| `./gradlew build` does not run all included build tests | Included builds are not subprojects. | Run `:verifyComposite` or included build task paths. |
| CLI `--include-build` runs, yet project `plugins` cannot find unpublished plugin | Plugins DSL resolves early; CLI injection is not always equivalent to pluginManagement. | Put `pluginManagement { includeBuild("build-logic") }` in Settings. |
| Included build in pluginManagement, yet app `implementation` fails to resolve library | Plugin build and library substitution are different use cases; coordinates/source mismatch. | Use top-level includeBuild for libraries or configure appropriate substitution. |
| `Unknown plugin id` for convention plugin | Filename/ID mismatch, build-logic plugin setup incomplete. | Check `build-logic`, `kotlin-dsl`, source filename, and Settings pluginManagement. |
| Composite module version differs from request, yet still substitutes | Default auto-substitution matches group:name without pinning requested version. | Test published binary separately if version-specific behavior is needed. |
| Published variant works, yet local substitution fails | Default project configuration differs from published POM/Gradle Module Metadata. | Inspect variants/publications; run published artifact integration test. |
| Two included builds share the same path | Duplicate build identity or collision with root subproject path. | Rename included build `name` or adjust layout. |
| Parallel CI composite hits file lock error | Multiple invocations simultaneously include the same build directory. | Isolate workspaces, limit concurrency. |
| `--offline` fails when running tests | JUnit/plugins/toolchain not cached locally. | Pre-populate caches or allow repository access on first run. |
| Java `Messages` not found in app | Substitution failed or dependency notation wrong. | Check `:app:dependencies` and `:app:compileJava --info`. |
| Included build wrapper differs from root so compilation fails | Runtime Gradle version is chosen by the root invocation. | Use compatible Gradle API/plugins/JDK across the composite invocation. |

### Minimal Debugging Workflow

1. Read root `settings.gradle.kts`: is `includeBuild("library-kit")` in place?
2. Read included `settings.gradle.kts`: is `rootProject.name` `message-lib` or something else?
3. Read included `build.gradle.kts`: are `group = "com.acme.learning"` and the Java plugin applied?
4. Check app dependency: is it `com.acme.learning:message-lib:1.0.0`?
5. Run `./gradlew projects` to inspect build tree/project structure.
6. Run `./gradlew :app:dependencies --configuration runtimeClasspath` and `dependencyInsight` to inspect the selected component/substitution.
7. Run `./gradlew :app:compileJava --info` to verify source artifact producers and compiler.
8. Run `./gradlew :app:run --args="alpha beta"` to check Java stdout.
9. Run `./gradlew :library-kit:test` to separate library test failures from app tests.
10. If it is a plugin build, verify `pluginManagement.includeBuild` and plugin ID files.
11. To compare with a published release, disable substitution on a dedicated verification configuration or run the consumer without including source.
12. If the error only happens in CI, compare checkout paths, Wrapper/JDK, repository access, permissions, and task graph.

## 19. Recommended CI Workflows

There are distinct needs; do not try to satisfy all of them with a single command:

| Need | Command/Pattern | Expected Outcome |
| --- | --- | --- |
| Co-developing app and local library source | `./gradlew :app:run` in composite. | App uses library source without publishing. |
| Building app with library producers | `./gradlew :app:build`. | App tests/build plus required library producers. |
| Testing all related projects | `./gradlew :verifyComposite`. | Root aggregator requires app tests + included library tests. |
| Testing only the included library | `./gradlew :library-kit:test`. | Library tests run independently within included build. |
| Verifying published module binary | Consumer without included source or with substitution disabled. | Resolves artifact from repository, tests published metadata. |
| Verifying internal plugins | `pluginManagement.includeBuild("build-logic")` + apply ID. | Consumer build script uses local convention plugin. |
| Inspecting the graph | `./gradlew :app:run --dry-run`. | Previews tasks without executing. |
| Inspecting version selection | `dependencyInsight` + configs. | Confirms local project vs. published module. |

**CI composite is not always sufficient** for every release: when testing a module published to a Maven repository, composite substitution can hide publication bugs. Use a separate job to test real published artifacts.

## 20. Checklist for Learning and Reviewing a Composite Build

- [ ] Understand `includeBuild(...)` adds a build, not a subproject.
- [ ] Use `project(":x")` only for projects belonging to the same root build.
- [ ] Use external module notation for libraries from included builds.
- [ ] Verify `group` and `project.name` of the included project match the module coordinate.
- [ ] Know that auto-substitution relies on group/name without gating on requested version.
- [ ] Relative paths in `includeBuild` resolve from the Settings directory.
- [ ] Included build has valid `settings.gradle.kts`, project directories, and plugins.
- [ ] Do not assume root repositories/version catalog/buildSrc are shared with included builds.
- [ ] Distinguish build identity `library-kit` from module name `message-lib`.
- [ ] Use `gradle.includedBuild(name).task(":task")` for cross-build task dependencies.
- [ ] Use full task paths to avoid invoking the wrong build.
- [ ] Do not assume `./gradlew build` builds/tests all included builds.
- [ ] Inspect `:app:dependencies`/`dependencyInsight` to confirm substitution.
- [ ] Configure explicit substitution when publication artifactId differs from project name.
- [ ] Understand composite project default variants can differ from published metadata.
- [ ] Have a published-artifact verification job if consumers must be proven compatible.
- [ ] Use `pluginManagement.includeBuild` to resolve local Gradle plugin builds.
- [ ] Do not confuse Settings plugin targets with Java project plugins.
- [ ] When changing a build name, preserve unique build-tree paths and update task references.
- [ ] Run concurrent CI jobs with isolated workspaces/outputs.
- [ ] Pin Gradle Wrapper/JDK/plugin versions and verify cross-build compatibility.
- [ ] Never write secrets into sample build scripts/logs or public repositories.
- [ ] Provide standalone commands for included builds and aggregated commands where policy requires.

## 21. Self-Check Questions

1. **Does `includeBuild("library-kit")` create project `:library-kit` in the root build?** No, it adds an independent build to the composite.
2. **Is `include("app")` the same as `includeBuild("app")`?** No; the former adds a subproject, the latter adds a build.
3. **Does an included build have its own Settings?** It can and usually should, to run standalone and configure its own project hierarchy.
4. **How should the app declare a dependency on a local included library?** Using published-module notation `group:module:version` so the composite substitutes it.
5. **Is `implementation(project(":library-kit"))` valid when library-kit is only attached via includeBuild?** No.
6. **Which properties does default auto-substitution rely on?** `project.group` and `project.name`.
7. **Can requesting module version 0.9 still substitute an included project at version 1.0?** Yes, because matching is by group:name.
8. **Must build name `library-kit` match module `message-lib`?** No.
9. **How do you invoke root task `test` in library-kit from the root CLI?** Typically `./gradlew :library-kit:test` when the build identity is library-kit.
10. **What API references an included task?** `gradle.includedBuild("library-kit").task(":test")`.
11. **Does `./gradlew build` automatically select `library-kit:build`?** Not merely because of `includeBuild`; relevant producer tasks are pulled in only when required by dependencies/task graph.
12. **How do you ensure both app and included library are tested?** Invoke both task paths or create a root aggregator like `verifyComposite`.
13. **Do root `repositories`/`libs` automatically apply to an included build?** No.
14. **Do root user `gradle.properties` automatically appear in an included build?** No; understand property propagation/CLI or declare them separately.
15. **What is top-level `includeBuild` used for?** Typically composing library/source builds and substitution.
16. **What is `pluginManagement.includeBuild` used for?** Bringing a plugin-producing build into Plugins DSL resolution early.
17. **What if published artifactId differs from included project name?** Use explicit dependency substitution or align group/name.
18. **Does explicit substitution propagate into the child build when run standalone?** No.
19. **Does a composite build prove published POM/variants are valid?** No; run published artifact tests when metadata differs.
20. **What is needed when removing `includeBuild` to test against a published library?** An actual published module in a configured repository and matching dependency coordinates.
21. **What is CLI `--include-build` useful for?** Temporarily composing a source build without committing Settings changes.
22. **Why avoid hard-coded absolute includeBuild paths?** Developer/CI machines differ in layout, reducing reproducibility.
23. **What does Gradle do when two included builds share an identity?** Reports a namespace conflict; you must change the build path/name.
24. **Can an included build contain multiple subprojects?** Yes, all can provide their own module coordinates.
25. **When a composite root runs, does Gradle switch to library-kit's own Wrapper?** Not automatically; the root invocation selects the Gradle runtime.
26. **What does the lab's Java code print when calling the app with two args?** `COMPOSITE_OK=hello from local source` followed by `ARG_COUNT=2`.
27. **Does compiling with javac prove Gradle substitution is right?** No; you need the Gradle dependency report.
28. **When should you use `dependencyInsight`?** When you need to explain which module was selected and why.
29. **Is it completely safe to run included builds concurrently from two CI jobs in the same directory?** Do not assume so; isolate workspaces.
30. **When choose multi-project over composite?** When modules in the same build need to share Settings/project hierarchy and dependencies use `project(":x")`; composite is for builds with independent lifecycles/configuration.

## 22. Official Documentation and References

- [Gradle — Composite Builds (Included Builds)](https://docs.gradle.org/current/userguide/composite_builds.html): `includeBuild` in Settings/CLI, build isolation, task addressing, automatic/explicit substitution, plugin builds, limitations.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): project hierarchy, `include`, and project paths.
- [Gradle — Declaring Dependencies Between Subprojects](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): `project(":shared")` within the same build, Java dependencies/variants.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): included `build-logic`, precompiled script/convention plugins.
- [Gradle — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): how to define convention plugins.
- [Gradle — Settings DSL](https://docs.gradle.org/current/dsl/org.gradle.api.initialization.Settings.html): `includeBuild(...)` and `include(...)`.
- [Gradle — IncludedBuild API](https://docs.gradle.org/current/javadoc/org/gradle/api/initialization/IncludedBuild.html): referencing tasks in included builds.
- [Gradle — Dependency Substitution](https://docs.gradle.org/current/userguide/resolution_rules.html): module/project substitution and resolution rules.
- [Gradle — Understanding Variant Selection](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): why local project variants can differ from published metadata.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): task paths, `--include-build`, `--dry-run`, and `--info`.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): Java source sets, outgoing variants, and library dependencies.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `mainClass`, and `--args`.
