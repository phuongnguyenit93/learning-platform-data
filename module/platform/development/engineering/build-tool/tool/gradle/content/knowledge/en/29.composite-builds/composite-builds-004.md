# Consuming a Library from Local Source Instead of a Published Artifact with Gradle Composite Builds

## 1. The Problem: Editing a Library and Testing an App Without Repeated Publishing

Suppose a Java application uses an internal library published to a Maven repository:

```kotlin
dependencies {
    implementation("dev.learning:greeter-lib:1.0.0")
}
```

Normally, Gradle searches for module `dev.learning:greeter-lib:1.0.0` in configured repositories, downloads the POM/Gradle Module Metadata and JAR, and puts the selected artifact on the classpath.

When you need to quickly edit `greeter-lib` code and test the application with unpublished changes, a manual workflow might look like:

```text
Edit greeter-lib source
    ↓
Compile + publish to Maven local / staging repo
    ↓
Check repository/cache/version
    ↓
Re-run demo-app
    ↓
Edit more → repeat publish
```

This approach is time-consuming, risks picking up stale cached artifacts, and can overwrite the same published coordinates.

**Gradle Composite Builds** solve this case by **combining multiple independent builds** and applying **dependency substitution**: replacing a Maven-coordinate module dependency with the corresponding project in an **included build**. As a result, the application can keep:

```kotlin
implementation("dev.learning:greeter-lib:1.0.0")
```

yet when composite mode is enabled, Gradle builds `greeter-lib` from local source and uses that project output in place of the repository JAR. There is no need to republish after every edit.

**Key takeaway:** Composite builds change **how Gradle resolves dependencies in the running build**; they do not edit dependency declarations in source, do not modify the bytes of the published artifact, and do not automatically publish local source to a repository.

### 1.1. Before and After Model

```text
WITHOUT composite:

demo-app
  implementation("dev.learning:greeter-lib:1.0.0")
                          |
                          v
                  Maven repository
                          |
                          v
                  greeter-lib-1.0.0.jar
                          |
                          v
                compileClasspath/runtimeClasspath


WITH composite:

demo-app/settings.gradle.kts
  includeBuild("../greeter-lib")
                          |
                          v
    Dependency substitution group:name
                          |
                          v
demo-app: implementation("dev.learning:greeter-lib:1.0.0")
                          |
                          v
              project source of greeter-lib
                          |
                          v
                  compileJava / jar
                          |
                          v
                compileClasspath/runtimeClasspath
```

In both branches, consumer Java code imports the same class and calls the same API. The difference is the **producer of the dependency**: a repository artifact versus project output from local source.

## 2. What Is a Composite Build?

A **Gradle build** has its own `settings.gradle(.kts)`, a root project, and potentially multiple subprojects.

A **composite build** connects a main build with one or more **included builds**. Those builds retain their own identity and configuration:

- Each build has its own `settings.gradle(.kts)`.
- Each build can have its own `build.gradle(.kts)`, source sets, versions, repositories, and plugins.
- An included build **is not turned into a subproject** of the main build.
- Gradle can run required tasks of the included build via the dependency graph.
- Gradle can substitute a module dependency with a matching project in the included build.
- The main build does not have to replace `implementation("group:artifact:version")` with `project(":lib")`.

Configuration in the main build's settings:

```kotlin
includeBuild("../greeter-lib")
```

The path is the path to the **included build directory**, typically relative to the location of the main build's settings file. The target directory must be a valid Gradle build with properly configured projects.

### 2.1. Distinguishing Three Commonly Confused Relationships

| Characteristic | Multi-project build | Composite build | Module artifact from repository |
| --- | --- | --- | --- |
| Root settings | One settings manages subprojects | Multiple builds, each with its own settings | Consumer only needs to know repositories |
| Linking projects | `include(":lib")` | `includeBuild("../lib")` | No source build included |
| Consumer dependency | Usually `implementation(project(":lib"))` | Can keep `implementation("g:a:v")` | `implementation("g:a:v")` |
| Source producer | Same build | Separate included build | No source needed on consumer machine |
| Must publish before use? | No | No, when substitution succeeds | Yes, or artifact already in repository/cache |
| Effect on repository | Does not auto-publish | Does not auto-publish | Downloads metadata/artifact |
| Use when | One unified multi-module repository | Integrating independent builds, debugging local libraries | Consuming official releases |

**Do not equate `include(":lib")` and `includeBuild("../lib")`.** `include` registers a subproject within one build; `includeBuild` registers an entire independent Gradle build.

### 2.2. A Composite Build Is Not a Git Submodule

Git submodules/worktrees/monorepos are **ways to store source**. Composite builds are **how Gradle connects builds and resolves dependencies**. You can place an included build in a sibling directory, another Git worktree, or a separate repository checkout. A Git submodule does not automatically trigger Gradle substitution; you still need proper `includeBuild` configuration.

### 2.3. A Composite Build Is Not Maven Local

`mavenLocal()` lets Gradle read artifacts published to the local Maven directory, typically under the user's home directory. To test new code that way, you must republish the JAR/metadata whenever source changes.

A composite build consumes **local project task outputs** directly when selected, and Gradle can recompile edited source via the task graph. It avoids the manual publish loop for every edit, but it **does not prove the published artifact will have identical metadata**.

## 3. Mechanism for Substituting a Module Dependency with a Project

In the simple case, Gradle can automatically recognize mappings for projects in an included build using:

```text
module group + module name
      ⇅
project.group + project.name
```

For example:

```text
Dependency request in application:
  dev.learning:greeter-lib:1.0.0

Project in included build:
  group        = "dev.learning"
  project.name = "greeter-lib"

Result:
  module dev.learning:greeter-lib is substituted with project greeter-lib
```

Both **group** and **project name** must match for automatic substitution to engage. The request's version is not used as a guarantee that the local project has content equivalent to the release of that version number. Selecting the local project can apply to module requests with different versions; therefore, be careful with compatibility and testing.

### 3.1. Substitution Occurs During Resolution

When Gradle resolves a consumer configuration, it must:

1. Identify module dependency requests.
2. Consult substitution rules, if any.
3. Select a dependency target: external module or project.
4. Perform variant-aware resolution from the selected project/module.
5. Build task dependencies needed to supply project outputs.
6. Place the matching artifacts/outputs onto the classpath.

When substitution succeeds, Gradle automatically adds the required tasks of the included build to the consumer's graph, such as `compileJava`/`jar` of the library. Do not write a custom shell task to publish a JAR and copy the file into `lib` when using standard project substitution.

### 3.2. Automatic Substitution vs. Explicit Substitution

**Automatic substitution** fits when the module's published coordinates match `project.group` and `project.name` in the included build.

**Explicit substitution** is useful when an artifact is published with a custom `artifactId` or when module coordinates differ from the project name. For example:

```kotlin
includeBuild("../greeter-lib") {
    dependencySubstitution {
        substitute(module("dev.learning:greeter-api"))
            .using(project(":"))
    }
}
```

The snippet above lives in the consumer's `settings.gradle.kts`. It instructs any dependency with module identity `dev.learning:greeter-api` to use the **root project** (`project(":")`) of included build `../greeter-lib`. The `:` in `project(":")` is the **project path inside the included build**, not the consumer's root project.

Do not paste this explicit rule into the lab if the consumer uses `dev.learning:greeter-lib`; automatic substitution already handles it. This is an **alternative** when the Maven module name differs from the project name.

### 3.3. Version Should Not Be Treated as Proof of Equivalence

Suppose the consumer requests:

```text
dev.learning:greeter-lib:1.0.0
```

while the local checkout already contains changes preparing for `2.0.0`. The composite build can still substitute the module by group/name. Consequences:

- Passing local tests **does not prove** the released 1.0.0 API has the same capability.
- Breaking changes in local source can be masked if developers only run one mode.
- A consumer requesting 1.0.0 can run against a local project carrying `project.version=2.0.0` when substitution applies.
- When disabling composite, the consumer reverts to the repository artifact; behavior may differ.

Thus, test **both local source mode and published artifact mode** before shipping a release.

## 4. Complete Example: Two Gradle Builds Using Java 17

The lab creates a library and an application in two independent builds. We will:

1. Publish the initial library version to a Maven repository **isolated inside the lab directory**.
2. Run the application using the published artifact to obtain a baseline control.
3. Edit the library source locally **without republishing**.
4. Enable `includeBuild` via a Gradle property and run the application.
5. Observe the output change immediately to reflect local source.
6. Turn off composite and confirm the application goes back to the old artifact.

This setup is **actually runnable**; no Maven Central access or credentials are needed because it uses only built-in Gradle plugins and the Java standard library. A compatible Gradle and available JDK 17/toolchain are required.

### 4.1. Directory Tree

```text
composite-lab/
├── greeter-lib/               (independent library build)
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       └── main/
│           └── java/
│               └── dev/
│                   └── learning/
│                       └── Greeter.java
├── demo-app/                  (independent application build)
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       └── main/
│           └── java/
│               └── demo/
│                   └── Main.java
└── published-repo/            (created after publishing the library)
```

Both `greeter-lib` and `demo-app` have their own `settings.gradle.kts`. **Do not create a settings file in `composite-lab` to include them as subprojects**; the lab teaches the difference of composite builds.

### 4.2. Settings for the Library

**File `greeter-lib/settings.gradle.kts`:**

```kotlin
rootProject.name = "greeter-lib"
```

The root project name is `greeter-lib`. This is key for automatic substitution when the app requests module `dev.learning:greeter-lib`.

### 4.3. Build Script for the Library

**File `greeter-lib/build.gradle.kts`:**

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "dev.learning"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "Lab"
            url = uri("../published-repo")
        }
    }
}
```

Explanation:

- `java-library` creates the Java software component and outgoing API/runtime variants.
- `maven-publish` can publish the component as a Maven POM and Gradle Module Metadata.
- `group="dev.learning"` and root name `greeter-lib` form identity `dev.learning:greeter-lib`.
- `version="1.0.0"` is the version of the published artifact.
- `url = uri("../published-repo")` places a file-based Maven repository alongside both builds inside the lab directory.
- `mavenLocal()` is avoided so `~/.m2/repository` and other projects' local Maven caches are unaffected.
- ``java-library`` and ``maven-publish`` use backticks in Kotlin DSL because the plugin accessor names contain hyphens.

This lab **does not need to manually attach a JAR** via `artifact(tasks.jar)` because `from(components["java"])` already carries the component artifacts.

### 4.4. Library Java Code, Published Version

**File `greeter-lib/src/main/java/dev/learning/Greeter.java`:**

```java
package dev.learning;

public final class Greeter {
    private Greeter() {
    }

    public static String greeting(String name) {
        return "Published artifact: " + name.strip();
    }
}
```

Java `String.strip()` was introduced in Java 11 and works with the Java 17 toolchain. The code is simple so that at runtime you can immediately tell whether the app used the **published version** or **local source**.

### 4.5. Settings for the Application with Composite Toggle

**File `demo-app/settings.gradle.kts`:**

```kotlin
rootProject.name = "demo-app"

val useLocalLib = providers.gradleProperty("useLocalLib")
    .map { it.equals("true", ignoreCase = true) }
    .getOrElse(false)

if (useLocalLib) {
    includeBuild("../greeter-lib")
}
```

Meaning:

- By default without `-PuseLocalLib=true`, the build only uses `demo-app`'s repositories.
- When `-PuseLocalLib=true` is enabled, Gradle includes `../greeter-lib`.
- Since the producer has `group=dev.learning` and `project.name=greeter-lib`, automatic dependency substitution can replace the module of the same name.
- The build does not require editing `dependencies` or committing fixed local paths into published sources.

In real repositories, avoid committing a hardcoded path that only works on one machine. In the lab, two sibling directories are created consistently as instructed; organizational environments can use a validated local property or Gradle CLI composite option with a standard checkout layout.

### 4.6. Build Script for the Application

**File `demo-app/build.gradle.kts`:**

```kotlin
plugins {
    application
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    maven {
        url = uri("../published-repo")
    }
}

dependencies {
    implementation("dev.learning:greeter-lib:1.0.0")
}

application {
    mainClass.set("demo.Main")
}
```

**Keep `implementation("dev.learning:greeter-lib:1.0.0")` unchanged across all experiments.** The lesson is about changing the **resolution source**, not the dependency name.

The file-based repository holds the published baseline for control and still works when composite mode is off. Do not use a real JAR from another organization or nonexistent Maven coordinates.

### 4.7. Application Code

**File `demo-app/src/main/java/demo/Main.java`:**

```java
package demo;

import dev.learning.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greeting("  Gradle  "));
    }
}
```

`String.strip()` in the producer trims leading/trailing whitespace. Using the initial library version, the program prints:

```text
Published artifact: Gradle
```

The application does not know at compile time whether it gets the library from a Maven repository or a local project; Gradle resolution and the classpath decide that.

### 4.8. Preparing the Gradle Wrapper for Two Independent Builds

If each build already has a compatible Gradle Wrapper, use the existing Wrapper. For two fresh directories without wrappers, the machine needs a compatible preinstalled Gradle to generate them once per build.

Linux/macOS:

```bash
cd composite-lab/greeter-lib
gradle wrapper
cd ../demo-app
gradle wrapper
```

Windows PowerShell with Gradle on PATH:

```powershell
Set-Location composite-lab\greeter-lib
gradle.bat wrapper
Set-Location ..\demo-app
gradle.bat wrapper
```

These commands assume you start from the **parent directory of `composite-lab`**. If you are already inside `composite-lab`, use `cd greeter-lib` instead of `cd composite-lab/greeter-lib`.

JDK 17 must be detectable by Gradle as a toolchain. Gradle does not guarantee downloading a JDK unless a proper resolver is configured. Check `./gradlew javaToolchains` if needed.

## 5. Lab Phase 1: Publish and Consume the Artifact

From `composite-lab/greeter-lib`, run:

```bash
./gradlew publishMavenJavaPublicationToLabRepository --console=plain
```

PowerShell:

```powershell
.\gradlew.bat publishMavenJavaPublicationToLabRepository --console=plain
```

Per the build script, Gradle creates the repository under:

```text
composite-lab/published-repo/dev/learning/greeter-lib/1.0.0/
├── greeter-lib-1.0.0.jar
├── greeter-lib-1.0.0.pom
└── greeter-lib-1.0.0.module
```

In addition to the three main files, the repository may contain checksum sidecars or Maven metadata. The publication task name is derived from publication `mavenJava` and repository `Lab`.

**Important:** the repository holds the version of the library containing `"Published artifact: "` at publish time. We will edit the source afterward **without republishing**, to observe the difference.

### 5.1. Running the Application with Composite Off

From `composite-lab/demo-app`:

```bash
./gradlew --quiet run
```

PowerShell:

```powershell
.\gradlew.bat --quiet run
```

**Stdout printed by Java Main:**

```text
Published artifact: Gradle
```

In this mode, the app's settings does not call `includeBuild` because `useLocalLib` is absent or not `true`. Gradle fetches `dev.learning:greeter-lib:1.0.0` from repository `../published-repo`.

### 5.2. Inspecting the Graph in Published Mode

```bash
./gradlew dependencies --configuration runtimeClasspath --console=plain
./gradlew dependencyInsight --dependency greeter-lib --configuration runtimeClasspath
```

Depending on Gradle version, the output shows external module `dev.learning:greeter-lib:1.0.0`. We do not need to memorize the entire dependency tree verbatim: what matters is that the module comes from the repository and is **not** substituted with a local project.

If the module cannot be found, check the `published-repo` path, group/name/version coordinates, whether the publish task succeeded, and whether the repository has the JAR/POM. Do not fix it by adding another library to `implementation`.

## 6. Lab Phase 2: Edit Source Without Publishing

Open **`greeter-lib/src/main/java/dev/learning/Greeter.java`** and change only the returned string prefix.

**Complete file after editing:**

```java
package dev.learning;

public final class Greeter {
    private Greeter() {
    }

    public static String greeting(String name) {
        return "Local source: " + name.strip();
    }
}
```

Do not change package, class name, method signature, group, project name, or version. **Do not run `publish` after this edit**.

At this point:

- Local library source returns `Local source: Gradle`.
- The published artifact in `published-repo` still contains `Published artifact: Gradle`.
- The dependency in `demo-app/build.gradle.kts` still declares `dev.learning:greeter-lib:1.0.0`.
- The application does not see the edited source unless composite mode is turned on.

This is the ideal control state for observing substitution.

### 6.1. Enable Composite and Run the Application

From `composite-lab/demo-app`:

```bash
./gradlew -PuseLocalLib=true --quiet run
```

PowerShell:

```powershell
.\gradlew.bat -PuseLocalLib=true --quiet run
```

**Exact stdout printed by `Main.main`:**

```text
Local source: Gradle
```

No publish command was run in this step. Gradle automatically consumes the included build's source/project outputs thanks to automatic substitution.

If the first run needs the JDK 17 compiler or the Gradle wrapper has not been downloaded yet, the environment may need network/toolchain preparation; that does not change the principle of the example.

### 6.2. Inspecting the Substituted Dependency

Run:

```bash
./gradlew -PuseLocalLib=true dependencyInsight \
    --dependency greeter-lib \
    --configuration runtimeClasspath
```

If your shell does not support backslash line continuation, run on one line:

```bash
./gradlew -PuseLocalLib=true dependencyInsight --dependency greeter-lib --configuration runtimeClasspath
```

PowerShell:

```powershell
.\gradlew.bat -PuseLocalLib=true dependencyInsight --dependency greeter-lib --configuration runtimeClasspath
```

The output typically indicates that module `dev.learning:greeter-lib:1.0.0` was selected via a **project in the included build**, e.g. a line referencing `project :greeter-lib` or a dependency substitution reason. Exact wording varies across Gradle releases and report formats.

Do not treat `dependencyInsight` as the sole piece of evidence: combined with the changed stdout, not having republished, and verifying the published artifact remains untouched, it clearly proves which code source was used.

### 6.3. Turn Composite Off and Re-Run

From `demo-app`:

```bash
./gradlew --quiet run
```

Expected stdout:

```text
Published artifact: Gradle
```

No need to revert the local source. When the property is absent, settings does not include the library build; Gradle consumes the published artifact in the repository, where the old logic still lives.

**Experimental conclusion:**

| Mode | Current Source in `greeter-lib` | Published JAR | Stdout |
| --- | --- | --- | --- |
| Before edit, no composite | `Published artifact:` | `Published artifact:` | `Published artifact: Gradle` |
| After edit, with composite | `Local source:` | `Published artifact:` | `Local source: Gradle` |
| After edit, composite off | `Local source:` | `Published artifact:` | `Published artifact: Gradle` |

There is no need to manually wipe Gradle caches to switch between the two modes. Task inputs and the dependency graph reflect the module/project selection; if custom tasks lack input tracking, that is a separate configuration bug to investigate.

## 7. When Automatic Substitution Does Not Match: Explicit Mapping

Suppose a library publishes an artifact with Maven name `greeter-api` while its source project name is `greeter-lib`.

Consumer request:

```kotlin
dependencies {
    implementation("dev.learning:greeter-api:1.0.0")
}
```

Included build has:

```text
project.group = dev.learning
project.name  = greeter-lib
```

Automatic substitution based on project `group:name` will not find **`dev.learning:greeter-api`**. In that case, in the **consumer's settings**:

```kotlin
rootProject.name = "demo-app"

includeBuild("../greeter-lib") {
    dependencySubstitution {
        substitute(module("dev.learning:greeter-api"))
            .using(project(":"))
    }
}
```

This is an **alternative** to the settings configuration in section 4.5, not two settings blocks to paste side-by-side. It instructs any request matching module `dev.learning:greeter-api` to be replaced with the root project of the included build.

If the included build is multi-project, you can map to a subproject:

```kotlin
includeBuild("../library-repo") {
    dependencySubstitution {
        substitute(module("dev.learning:greeter-api"))
            .using(project(":api"))
    }
}
```

The path `:api` here belongs to **included build `library-repo`**, not the consumer. This illustrative snippet requires subproject `:api` to actually exist.

### 7.1. Why Can `artifactId` Differ from `project.name`?

A build may publish:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "greeter-api"
        }
    }
}
```

while `project.name` remains `greeter-lib`. Gradle automatic substitution relies on **project** identity and does not necessarily inspect every publication customization to infer published coordinates.

Therefore, a project publishing multiple artifacts or configuring a custom artifactId needs proper explicit mapping. Do not try to “tweak” consumer dependency versions to fix a group/name mismatch.

### 7.2. Explicit Rules Do Not Automatically Verify Equivalence

You can map `dev.learning:greeter-api` to any project via configuration, yet you should only do so if that project truly provides equivalent API/ABI and runtime behavior expected by the consumer.

If mapped to another project containing the wrong classes, Gradle may resolve successfully while Java compilation still reports missing classes/methods or runtime fails. **A syntactically valid substitution rule does not prove the source being used is the right library.**

## 8. Distinguishing Local Source Substitution from Project Dependencies

There are two ways a consumer uses source from a Gradle project:

**Approach A — multi-project dependency:**

```kotlin
dependencies {
    implementation(project(":greeter-lib"))
}
```

This fits when `greeter-lib` is a **subproject of the same build** and is registered in settings via `include(":greeter-lib")`.

**Approach B — composite build substitution:**

```kotlin
dependencies {
    implementation("dev.learning:greeter-lib:1.0.0")
}
```

with:

```kotlin
includeBuild("../greeter-lib")
```

in the main build's settings. The consumer keeps the **module dependency**, while Gradle uses the local project via substitution.

Both can build local source, yet their structure, publishing behavior, and build independence differ:

| Criterion | Multi-project | Composite |
| --- | --- | --- |
| Settings config | One shared build | Independent builds with includeBuild |
| Declared dependency form | `project(":lib")` | `"group:artifact:version"` |
| Source repository independence | Low or tied to monorepo layout | Can maintain separate repositories/checkouts |
| Using published artifact when toggled off | Must change dependency declaration/logic | Can disable includeBuild while keeping dependency |
| Reusing build logic | Shared conventions/central settings by design | Included build maintains its own build logic |
| Primary purpose | Structuring one build with multiple modules | Integrating/overriding modules across builds |

Composite is not “always better in every case.” If all modules already live in the same repository and share a release lifecycle and settings, multi-project can be simpler. When two projects have independent release cycles, composite is a very useful tool for simultaneous development.

## 9. Included Builds Still Have Separate Settings, Repositories, and Build Logic

One of the biggest differences is **isolation** between builds.

For example, the consumer using `repositories { mavenCentral() }` does not automatically let the included build resolve its plugins/dependencies. The included build retains its own `settings.gradle.kts`/`build.gradle.kts` and the repositories it configures itself.

In the lab, the included build has no third-party dependencies so it does not need Maven Central. Real projects, however, may have:

- Separate build plugin repositories (`pluginManagement`).
- Separate dependency repositories, such as Maven Central or an internal repository.
- Separate version catalogs and dependency locking.
- Separate toolchains/JDK requirements.
- Separate CI/testing conventions.
- Separate Java/Android/Kotlin plugin versions.
- Separate Gradle tasks and artifact publishing rules.

**Do not treat `includeBuild` as an operation that merges all Gradle scripts into a single project.**

### 9.1. Gradle Version, Plugin Version, and JDK Changes Must Still Be Compatible

A composite build runs inside a single Gradle invocation, so in practice you must ensure the plugin APIs, selected Gradle wrapper, and JDK/toolchain requirements of both builds can work together.

If the consumer Wrapper uses a Gradle version incompatible with a plugin in the included build, having the source locally will not fix the error. Check:

```bash
./gradlew --version
./gradlew javaToolchains
./gradlew -PuseLocalLib=true help --stacktrace
```

Run these commands inside `demo-app` to inspect the consumer invocation. If the library has a different Wrapper, Gradle composite **does not spin up a separate Gradle daemon/Wrapper per included build** like two completely separate commands. Test both standalone builds and the composite.

### 9.2. Plugin Resolution Differs from Library Substitution

`includeBuild("../greeter-lib")` in settings to consume **library source** differs from including a **plugin-producing build** via:

```kotlin
pluginManagement {
    includeBuild("../build-logic")
}
```

The `pluginManagement` mechanism handles plugin resolution for settings/plugins DSL. It does not mean replacing arbitrary application Maven dependencies with build-logic plugins.

If you are debugging `Plugin ... was not found`, check plugin IDs, pluginManagement, and build-logic rather than assuming adding `includeBuild` at the bottom of settings fixes every plugin error.

## 10. Task Graph and Build Outputs in a Composite

When substitution is active, Gradle recognizes that consumer compilation needs outputs of the included library. It wires dependencies to tasks producing the required artifacts/classes per the variant model. In the lab:

```text
:demo-app:run
    |
    v
:demo-app:classes
    |
    v
:demo-app:compileJava
    |
    v
included greeter-lib project outputs
    |
    v
:greeter-lib:compileJava / :greeter-lib:jar (depending on variant)
```

The diagram illustrates the relationship, not the exact output of every Gradle version/variant; Gradle may select classes or JAR artifacts differently depending on requirements/attributes.

Preview the task graph without executing:

```bash
./gradlew -PuseLocalLib=true run --dry-run --console=plain
```

`--dry-run` is helpful to see which included-build tasks will be added. It does not compile or execute anything and **does not prove the application runs**. Always follow up by running `run` as in section 6.1.

### 10.1. Running Included Build Tasks Directly

With included build root name `greeter-lib`, you can invoke its tasks from the composite root using the proper task path:

```bash
./gradlew -PuseLocalLib=true :greeter-lib:tasks --all
```

Or run directly inside `greeter-lib` using the library's own Wrapper:

```bash
./gradlew tasks --all
./gradlew build
```

When using paths in a composite build, verify the included build name in logs and choose distinct root project names to avoid identity collisions.

### 10.2. Build Outputs Are Not Copied into the Maven Repository

After editing source and running in composite mode, the included project's build outputs appear in `greeter-lib/build/` (or a customized build directory). **`published-repo` still holds the previously published artifact**.

Composite is a dependency resolution and task execution mechanism, not a pipeline to publish or rewrite artifacts in a repository. Keeping the repository untouched is important to verify in the example, avoiding the misconception that “Gradle updated the old artifact.”

## 11. Limitations of Source Substitution Compared to Real Artifacts

This is the area most likely to create false confidence when developing a library.

### 11.1. Published Metadata Can Differ from Project Outgoing Variants

When Gradle publishes a module, the publication can:

- Change `artifactId`, group, or version.
- Map API/runtime dependencies into a Maven POM.
- Add or remove variants/capabilities.
- Produce source/Javadoc JARs.
- Add classifiers or special artifacts.
- Customize Gradle Module Metadata, constraints, or version mappings.
- Apply relocation/signing/provenance policies.

A composite build primarily uses the **outgoing project variants** of the included build for substitution. It does not necessarily emulate every detail of the uploaded **POM/`.module`**. If the producer publishes custom artifacts/variants, local composite mode may **not accurately reflect how a consumer behaves with the real release**.

Therefore, test **both modes**:

1. Composite source mode for fast edit/debug cycles.
2. Published artifact mode from a staging/official repository to verify metadata and packaging.

### 11.2. Version Alignment Can Be Masked

A local library may be a snapshot preparing a new version while the app still requests `1.0.0`. Substitution lets the app run against new code without altering the dependency declaration.

Advantage: testing changes before release.

Risk: passing locally does not prove the published `1.0.0` artifact works the same way. Once composite is turned off, old bugs may resurface.

Clearly document in PRs/CI that source-mode tests are only half of verification. When making breaking API changes, update versions/contracts properly and test the consumer against the newly published artifact.

### 11.3. Not a Complete Replacement for Artifact Integrity Checks

Source mode can run without signatures/metadata/repositories. Artifact mode is needed to check:

- Which classes/resources are inside the packaged JAR.
- Whether the Maven POM and Gradle Module Metadata are accurate.
- Whether the repository uploaded all files.
- Checksums/signatures or dependency verification per policy.
- Whether the consumer selects the intended Java variant/runtime classpath.
- Whether the artifact is reproducible or immutable.

Composites are great for development, but they are not a full release supply-chain check.

## 12. Dependency Substitution and Version Conflicts

Distinguish these concepts:

- **Dependency substitution**: replacing a dependency request with another project/module before or during resolution via rules.
- **Dependency conflict resolution**: deciding which version wins when a graph contains multiple requests/constraints.
- **Dependency locking**: recording resolved versions to prevent unintended drift.
- **Dependency constraints/platform/BOM**: injecting version/compatibility requirements into the graph.

A composite substitution can turn a matching module request into a project dependency, yet that does not mean a lockfile certifies the local project matches the locked version.

### 12.1. When the Consumer Locks Version 1.0.0

If the consumer lockfile records module `dev.learning:greeter-lib:1.0.0`, enabling composite can turn the dependency target into a project. Resolution/locking behavior varies by configuration and Gradle version; do not expect lockfiles to track every local source commit.

To see what was selected, run `dependencies`/`dependencyInsight` in each mode. To reproduce source mode exactly, you need the **commit hash of the included build**, not just the module version string.

### 12.2. Published Mode Must Still Pin Sensible Versions

Do not switch the dependency to a dynamic version like `dev.learning:greeter-lib:+` just to test local source. Doing so can cause published mode to pull an unintended release.

In real projects, manage versions clearly and never publish different bytes under the same release coordinates. Composites help test unpublished code—they are not an excuse to abandon library version management.

## 13. Debugging When Substitution Does Not Happen

Common failures and troubleshooting steps:

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| App still prints `Published artifact: Gradle` with `useLocalLib` enabled | Settings did not include build or local source was not edited | Check `-PuseLocalLib=true`, settings, and the exact source file |
| Gradle reports included build path does not exist | Wrong path `../greeter-lib` | Place sibling directories per lab layout |
| `Could not find dev.learning:greeter-lib:1.0.0` despite includeBuild | Group/project name differs from coordinates or settings condition off | Verify identity; use explicit mapping if needed |
| `No matching variant` | Java usage/category/JVM attributes incompatible | Inspect producer `outgoingVariants` and consumer requirements |
| Class `dev.learning.Greeter` not found | Source path/package/class mismatch or variant missing JAR | Check source, compiler task, and outputs |
| Gradle runs producer project yet app uses old code | Different configuration resolved or test runs in published mode | Inspect actual graph, `--info` logs |
| App only fails when composite is off | Published artifact/metadata outdated or old version buggy | Publish new version to staging and test artifact |
| App only fails when composite is on | Local source fails to compile or breaks API compatibility | Run producer tests and composite consumer tests |
| Published artifactId differs from project name | Automatic mapping does not match | Use explicit `dependencySubstitution` |
| Two included builds supply the same module | Duplicate or ambiguous identity/rules | Clarify owner, fix mapping/checkout |
| Incompatible compiler JDK | Included build has different toolchain/plugin requirements | Check `--version` and `javaToolchains` |
| Incompatible Gradle plugin | Both builds use plugin APIs incompatible with the invocation Gradle | Compare plugin/Gradle versions |
| Gradle has offline cache yet fails in published mode | Artifact not published to local file repo or coordinates wrong | Check repository and metadata |
| Maven local has stale JAR causing unpredictable behavior | Dependency pulled from `mavenLocal` before remote repo | Avoid indiscriminate Maven local; prefer isolated lab repo |
| Missing `run` task when invoked from library root | Library uses `java-library`, does not apply Application plugin | Run `run` in `demo-app` |
| Missing `publish` task in app | App does not apply `maven-publish` | Run publishing task in the library |
| `project(":lib")` does not exist in app | Confusing composite with multi-project | Use module notation and `includeBuild` |

### 13.1. Step-by-Step Debug Checklist

1. In `demo-app`, run `./gradlew --version` to verify a valid Gradle invocation.
2. Check `demo-app/settings.gradle.kts` to see if `includeBuild` is conditionally enabled.
3. Check the library build for `group=dev.learning` and root name `greeter-lib`.
4. Confirm the app still declares `implementation("dev.learning:greeter-lib:1.0.0")`.
5. Run `./gradlew -PuseLocalLib=true dependencies --configuration runtimeClasspath`.
6. Run `dependencyInsight` for `greeter-lib`.
7. If coordinates do not match, add an explicit substitution rule with the right project path.
8. If variant mismatch occurs, check producer `outgoingVariants` and Java toolchains/attributes.
9. Run the app in both source mode and published mode and compare stdout.
10. If errors only occur in CI/release, publish a staging artifact and test the consumer from a real repository.

## 14. Useful Inspection Commands

Inside `demo-app`:

```bash
# Gradle and JVM invocation:
./gradlew --version

# Without composite:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency greeter-lib --configuration runtimeClasspath

# With composite:
./gradlew -PuseLocalLib=true dependencies --configuration runtimeClasspath
./gradlew -PuseLocalLib=true dependencyInsight --dependency greeter-lib --configuration runtimeClasspath

# Preview task graph without executing:
./gradlew -PuseLocalLib=true run --dry-run --console=plain

# Execute and inspect detailed output:
./gradlew -PuseLocalLib=true run --info --console=plain
```

Inside `greeter-lib`:

```bash
# Library outgoing variants:
./gradlew outgoingVariants --console=plain

# Standalone library build:
./gradlew build --console=plain

# Metadata for publishing:
./gradlew generateMetadataFileForMavenJavaPublication
./gradlew generatePomFileForMavenJavaPublication

# Lab publication task:
./gradlew publishMavenJavaPublicationToLabRepository
```

`outgoingVariants` reveals the producer project's outgoing configurations/attributes. `dependencies` and `dependencyInsight` show how the consumer resolved a specific configuration. Checking both sides diagnoses issues far better than reading only the final error log.

### 14.1. Do Not Use `--refresh-dependencies` as a Cure-All

`--refresh-dependencies` tells Gradle to recheck dependency metadata/caches per its caching rules. It does not fix:

- Wrong group/project name.
- `includeBuild` pointing to the wrong directory.
- A project lacking a compatible outgoing variant.
- Plugin API/JDK incompatibilities.
- Public Java API breaking changes.
- Incorrect published artifact metadata.

If the app is in source mode, wiping all of `~/.gradle/caches` is rarely the right first step. Read the dependency graph and task graph first.

## 15. Designing Developer Workflows Without Mode Confusion

A recommended workflow:

**Normal mode — published artifact**

```bash
./gradlew check
./gradlew run
```

**Integrated development mode — local source**

```bash
./gradlew -PuseLocalLib=true check
./gradlew -PuseLocalLib=true run
```

In this minimal example without test sources, `check` only runs existing verification tasks and `test` may report `NO-SOURCE`. Real projects need solid unit/integration tests for quality gates to matter.

### 15.1. Pros and Cons of Toggling via a Gradle Property

Advantages:

- No editing of `dependencies` files when switching modes.
- Local toggling via command line or developer Gradle properties.
- Dependency declarations always reflect the published coordinates the app intends to consume.
- Easy to write two comparative CI jobs.

Cautions:

- CI must not accidentally enable source mode when intending to test the release artifact.
- The property might be left in a user's `gradle.properties`, making a developer forget local substitution is active.
- Conditions/paths for included builds must be explicit; missing checkouts will fail when enabled.
- **Never replace published-artifact tests with source tests alone.**
- When using configuration cache, verify toggling modes triggers proper reconfiguration/resolution per the property; avoid reading environment outside the Provider API ambiguously.

Within a team, you can create a clearly named script alias like `runWithLocalLib` to avoid mistyping properties. However, scripts should never obscure which mode is active in logs/CI.

### 15.2. Do Not Enable Composite by Switching to Dynamic Versions

Replacing `implementation("dev.learning:greeter-lib:1.0.0")` with `implementation("dev.learning:greeter-lib:+")` when local source changes is an antipattern. Composites do not require it, and in published mode it can pull unexpected artifacts.

Keep module coordinates clear; use substitution to choose between source and repository. If the local API is genuinely breaking, bump the version and test a corresponding published candidate in the release workflow.

## 16. CI and Releases: Keep Two Verification Loops Separate

Composites are ideal for PRs co-developing app + library, yet they are not complete proof that an artifact can be consumed from a Maven repository.

A CI workflow can have two branches:

```text
Branch: development
    |
    +-- Java library unit tests
    |
    +-- Composite consumer tests
    |      includeBuild("../greeter-lib")
    |      dependency substitution
    |      source changes → consumer code
    |
    v
Catch API/logic errors before publishing


Branch: release / artifact validation
    |
    +-- Build + quality checks for library
    |
    +-- Publish to staging Maven repository
    |      POM + .module + JAR
    |
    +-- Consumer tests from staging Maven coordinates
    |      DO NOT include local source build
    |
    +-- Verify JVM baseline/metadata/checksums
    |
    v
Allow release promotion
```

**Composite source mode:** checks whether the sources of both builds work together.

**Published artifact mode:** checks the artifact, POM/GMM, runtime dependencies, repository, versions, and how external consumers actually resolve it.

If a publication has a custom artifactId, feature variants, or special POM mapping, **published consumer tests are even more critical** because composites may not simulate all uploaded metadata.

### 16.1. Never Overwrite Maven Releases

When a library needs a fix, do not republish different bytes under the same `1.0.0` release coordinates in a production repository. Proxies/caches/lockfiles may keep different results, leaving users with the same version number yet different contents.

For local testing, source substitution does not touch remote artifacts. For new releases, manage new versions per policy. The lab's file-based Maven repo is purely illustrative and differs from production artifact repositories that enforce immutability.

### 16.2. Avoid Over-Scoped Source Substitution

In large systems, the same module may be consumed by many modules. `includeBuild` can cause matching dependency requests to be substituted across many configurations. While useful for debugging, it can alter more classpaths than intended.

Inspect `dependencyInsight`/`dependencies` on all meaningful configurations (`compileClasspath`, `runtimeClasspath`, test classpaths, custom configurations). Do not assume only a single `implementation` line is affected.

## 17. Cases Requiring Custom Configuration

### 17.1. Included Build with Multiple Subprojects

Suppose:

```text
library-repo/
├── settings.gradle.kts
├── api/
│   └── build.gradle.kts
└── runtime/
    └── build.gradle.kts
```

Projects inside the included build can be automatically substituted if group and project name match. When artifact names are customized, map explicitly:

```kotlin
includeBuild("../library-repo") {
    dependencySubstitution {
        substitute(module("dev.learning:api-client"))
            .using(project(":api"))

        substitute(module("dev.learning:runtime-client"))
            .using(project(":runtime"))
    }
}
```

Do not use `project(":api")` if the included build has no `:api` subproject. The path is a project path within the **included build**.

### 17.2. Local Library with Additional Feature Variants

If the producer publishes a feature variant relying on custom capabilities/attributes, verify whether that variant is available and selected properly under composite mode. With libraries using special classifier artifacts or non-standard publications, automatic substitution may not match published metadata.

Do not conclude “composite build succeeded, therefore all external repository consumers will succeed.” Test published mode with the exact artifact and metadata.

### 17.3. Two Included Builds with Colliding Identities

If two builds share the same root name, or both advertise module identity `dev.learning:greeter-lib`, Gradle may report build name conflicts or ambiguous resolution depending on layout.

Design:

- Unique root build names in the composite.
- One clear owner/source per module identity.
- Explicit mapping when coordinates cannot be inferred.
- Never arbitrarily include multiple checkouts of the same module.

### 17.4. Local Library Requiring a Different JDK

Suppose the app targets Java 17 while the included build has toolchain 21. If the app must run on Java 17, consuming Java 21 library bytecode can cause variant mismatches or runtime failures. Composites do not downgrade a library's bytecode/API.

Check toolchains and Java target attributes in **both** producer and consumer; a local project on a Java 21 development branch is not necessarily equivalent to a Java 17 release.

### 17.5. IDE Importing Multiple Builds

An IDE with Gradle integration usually recognizes composite project models and source attachments, enabling breakpoints in local library source. Behavior depends on IDE/Gradle plugin versions. If CLI source mode works yet the IDE still opens a cached binary library, refresh/sync the Gradle model, check the Gradle arguments/properties the IDE passes, and do not assume the IDE has the same `useLocalLib` enabled as your terminal.

## 18. Practical Pitfalls When Using Local Source Instead of Artifacts

| Issue | What to Distinguish | Remedy |
| --- | --- | --- |
| Source mode still uses published artifact | IncludeBuild not active or mapping didn't match | Check settings/property/group:name, dependencyInsight |
| Artifact not found when source mode is off | Not published or wrong repo URL | Publish library to file repo, verify POM/JAR |
| App compiles yet fails at runtime | Incompatible local API/implementation/dependencies | Check runtimeClasspath, producer Java tests |
| Only source mode passes, published mode fails | Artifact lacks fix or publication is broken | Publish new version to staging and test consumer |
| Included build fails to compile | Source is in an invalid state | Run library build/tests standalone |
| `No matching variant` | Incompatible JVM baseline or attributes | Compare outgoingVariants and consumer attributes |
| Automatic substitution ignores custom artifactId | Project name differs from Maven artifactId | Explicit `dependencySubstitution` |
| Dynamic version gets swapped with non-release source | Identity-based substitution does not prove version parity | Pin versions, check commit/source/API |
| Local repo holds many test versions | Cache/repo contains stale artifacts | Use isolated repo, immutable test versions |
| CI lacks sibling directory | IncludeBuild activates on property yet checkout is missing | Check out both builds or disable mode as intended |
| IDE still debugs JAR | IDE Gradle model/properties differ from terminal | Refresh Gradle project and configure IDE properties |
| App task graph skips producer task | Dependency not resolved via included build or task UP-TO-DATE | Check graph and runtimeClasspath |
| Maven POM differs from composite project variants | Publication customization is not emulated | Run consumer test on staging repository |
| Source mode uses newer Java than production | Included build uses newer toolchain/target | Configure Java baseline, runtime tests |
| Plugin error in included build | Separate settings/plugins incompatible with invocation Gradle | Read plugin errors in included build and Gradle version |
| Changing group/name as a “fix” breaks publication | Project identity affected module coordinates | Use explicit rule if public coordinates differ |
| Gradle uses cache and misses code edit | Wrong task inputs/custom outputs or wrong build run | Verify source path, run --info, clean target build if needed |
| Running `publish` expecting composite to update | Publishing and substitution are separate actions | Drop publish from local loop, inspect module/project resolution |
| Consumer tests only run inside library repo | Fails to test actual published dependency graph | Test app in both modes |

## 19. Checklist for Adopting Composite Builds in Real Projects

Before choosing a composite build for a local library, answer:

1. Which module coordinates does the app consume?
2. What are the `group` and `name` of the included project?
3. Does automatic substitution match, or is explicit mapping required?
4. At what path does the source checkout reside on every developer/CI machine?
5. Are the Gradle Wrapper, plugins, and JDK requirements compatible?
6. Does the library build and pass tests standalone?
7. Does the consumer preserve its module dependency notation?
8. In source mode, does `dependencyInsight` show the right project substitution?
9. Are outputs from edited local source actually being consumed?
10. Is there any risk of bypassing custom published variants/metadata?
11. Does the consumer Java version match the producer's outgoing variant?
12. Is there a quick way to disable composite and revert to the published artifact?
13. Does CI separate source integration tests from published artifact tests?
14. Are published versions controlled and immutable after release?
15. Do we need to record the source commit hash to reproduce bugs in local mode?

Do not enable composite by default in release environments if release criteria require verifying the published artifact. Source mode serves the **development loop**; published mode serves the **release contract and reproducibility**.

## 20. Hands-On Exercises

**Exercise A — build the two-build lab.** Create `greeter-lib` and `demo-app` per section 4. Publish the first release, run the app with composite off, and observe stdout `Published artifact: Gradle`.

**Exercise B — edit source without publishing.** Change the library to `Local source: ` without republishing. Run the app with `-PuseLocalLib=true`; verify stdout `Local source: Gradle`.

**Exercise C — turn composite off.** Without editing library code, run the app without the property; explain why stdout reverts to `Published artifact: Gradle`.

**Exercise D — inspect dependency graphs.** Compare `dependencyInsight`/`dependencies --configuration runtimeClasspath` across both modes. Spot external module resolution vs. project substitution.

**Exercise E — rename project.** In a copy of `greeter-lib`, rename the root project to `local-greeter` while keeping the app's Maven coordinates. Why does automatic `group:name` mapping stop matching? Try adding explicit substitution targeting the project.

**Exercise F — custom artifactId.** Suppose the library's publication sets `artifactId="greeter-api"` while its project name stays `greeter-lib`. Write an explicit rule so consumer requests for `dev.learning:greeter-api` are replaced by the included root project.

**Exercise G — separating two builds.** Explain why `include(":greeter-lib")` in app settings is not equivalent to `includeBuild("../greeter-lib")` when the library has its own settings.

**Exercise H — Java compatibility error.** Edit the included library to require Java 21 APIs/bytecode while the consumer targets Java 17. Predict variant matching/runtime outcomes, and explain how to preserve the baseline.

**Exercise I — published metadata.** Add source/Javadoc variants or custom artifact metadata to the producer. Compare source mode results against a consumer reading the real POM/`.module` after publishing. What does composite fail to guarantee emulating?

**Exercise J — CI modes.** Design two jobs: one using includeBuild to test co-developed changes, and one publishing a candidate version to a staging Maven repository then testing the app without including source. Why are both needed?

**Exercise K — source commit hash.** If local tests pass with `greeter-lib` at an unpublished commit, what information (commits, Gradle, JDK, dependency graph) must be recorded to reproduce the build?

**Exercise L — avoiding Maven local.** Explain why `mavenLocal()` can cause developers to receive stale JARs. How do composites and the isolated file repository in the lab solve that problem?

### Self-Check Questions

1. How does a composite build differ from a multi-project build?
2. In which file is `includeBuild("../greeter-lib")` declared?
3. Why can `implementation("dev.learning:greeter-lib:1.0.0")` stay unchanged when consuming local source?
4. Which parts of module/project identity does automatic substitution use?
5. Why does the requested version not guarantee local source matches the release?
6. When is explicit `dependencySubstitution` required?
7. Which project does `project(":")` refer to inside an included build's rule?
8. Does an included build automatically inherit the consumer's settings/repositories?
9. Why did we publish the artifact once before running the control mode in the lab?
10. Does source mode automatically write updated bytes into `published-repo`?
11. Which command checks whether a module dependency was substituted?
12. Does `--dry-run` prove tasks actually compiled and ran?
13. How is `outgoingVariants` useful for the producer?
14. Why does testing via `project(...)` not fully replace testing artifacts via a repository?
15. How can Gradle Module Metadata/POM differ from the local outgoing project model?
16. Can a Java 17 app consume a local library that only emits Java 21 bytecode?
17. When composite is enabled, how can Gradle schedule tasks of the included build?
18. Does a Git submodule automatically create Gradle dependency substitution?
19. When published mode fails while source mode passes, what should you inspect?
20. Why should CI include both source integration and published artifact validation?
21. Should you republish different bytes under the same coordinates to a production repository?
22. Does composite replace Maven repositories for dependencies that are not substituted?
23. If project name differs from Maven artifactId, should you alter public coordinates or use intentional mapping?
24. When the IDE misses local source, which properties/configurations should you compare?
25. Why does a locally passing pull request not yet prove the release artifact is ready?

**Official Documentation:**
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html)
- [Gradle — Dependency Substitution](https://docs.gradle.org/current/userguide/resolution_rules.html)
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)

**Takeaway:** To use **local source instead of a published artifact**, composite builds use `includeBuild` and dependency substitution to map a `group:artifact` module to a project in an included build. The consumer keeps its dependency notation unchanged; Gradle runs the required tasks of the local library **without republishing on every edit**. However, source mode does not guarantee full equivalence with the published release; always test against the **actual POM/GMM/JAR** in repository consumer mode before releasing.
