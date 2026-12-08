# Automatic Dependency Substitution and Explicit Configuration Cases in Gradle Composite Builds

## 1. Goal: Developing a Library Locally Without Requiring the Consumer to Publish First

You are developing a Java application that depends on a Maven library:

```kotlin
dependencies {
    implementation("org.example.math:number-utils:1.0.0")
}
```

Normally, Gradle looks up that module in Maven/Ivy repositories and downloads the published artifacts. However, suppose you just modified the source of `number-utils` on your machine and want to run `app` with the updated library **immediately**, without running `publishToMavenLocal` and refreshing dependencies every time.

**Composite builds** solve this scenario using `includeBuild(...)`. One Gradle build can **include another independent Gradle build**; Gradle automatically replaces a matching module dependency with a **project component of the included build** and builds outputs from local source. This mechanism is called **dependency substitution**.

This lesson focuses on two questions:

1. **When is Gradle substitution completely automatic?** When the module coordinates requested by the consumer match `group:name` of a project in the included build.
2. **When must `dependencySubstitution` be explicitly configured?** When group/name do not match the published module coordinates, the project lacks the right group, the artifact name was changed on publish, there are multiple publications, or you need fine-grained control over which module maps to which project.

After this lesson, you will be able to:

- Distinguish `include(...)` (multi-project) from `includeBuild(...)` (composite).
- Understand the **`project.group` + `project.name`** matching algorithm and how it differs from Maven `artifactId`.
- Build a complete **Java 17, Gradle Kotlin DSL, zero-Maven-publication** demo to see automatic substitution in action.
- Convert the demo to explicit mapping using `includeBuild { dependencySubstitution { substitute(module(...)).using(project(...)) } }`.
- Understand why a consumer-requested version does not need to equal `project.version` yet still picks up local code.
- Verify behavior using `dependencies`, `dependencyInsight`, the Gradle task graph, and application stdout.
- Know how to intentionally **disable global substitutions for a specific configuration** to compare published artifacts with local source.
- Recognize the limitations of default configurations, custom publications, variants/capabilities, multiple included builds, and CI.
- Avoid `UnknownProjectException`, missing group, naming mismatches, rules failing to apply in other builds, and confusing plugin resolution with dependency substitution.

**Key takeaway:** `includeBuild` does not “copy code” into a subproject. It **keeps two Gradle builds independent**, then wires dependency resolution and the tasks needed to build artifacts across those builds.

## 2. Core Concept: An Included Build Is a Build, Not a Subproject

Compare the two structures:

```text
MULTI-PROJECT BUILD
root/settings.gradle.kts
    include(":app", ":lib")
root/app/build.gradle.kts
root/lib/build.gradle.kts

    :app can use implementation(project(":lib"))


COMPOSITE BUILD
workspace/
    consumer-app/settings.gradle.kts
    consumer-app/build.gradle.kts
    number-utils/settings.gradle.kts
    number-utils/build.gradle.kts

consumer-app/settings.gradle.kts:
    includeBuild("../number-utils")

    consumer-app requests "org.example.math:number-utils:1.0.0"
    Gradle automatically finds the matching project in the included build
```

**Multi-project:** subprojects share **a single settings/build hierarchy**. `project(":lib")` is a valid reference when `:lib` has been `include`d in that same settings file.

**Composite:** each included build has its own **settings, project graph, repositories, plugin versions, lifecycle, and logic**. You cannot write `implementation(project(":number-utils"))` in the consumer to point to the **root project of an included build**, because it does not exist in the consumer's project hierarchy.

Gradle supports two forms of `includeBuild`:

```kotlin
// settings.gradle.kts
includeBuild("../number-utils")
```

or temporarily via CLI:

```bash
./gradlew run --include-build ../number-utils
```

Both can trigger corresponding substitutions when eligible. For long-term projects, declaring it in **settings** is generally clearer and more reproducible because all developers and CI share the same graph.

A composite can contain multiple included builds. Included builds are configured independently: they **do not automatically inherit** repositories, custom `gradle.properties`, plugins, or version catalogs from the consumer. When a child build has external dependencies, the child build itself needs its own repositories/toolchains.

## 3. How Does Automatic Dependency Substitution Work?

According to Gradle Composite Builds documentation, Gradle inspects projects in an included build and builds a default mapping based on:

```text
external module selector:  project.group : project.name
                              |               |
                              v               v
org.example.math:number-utils  ->  included build project ":"
```

In other words, the default algorithm is:

```text
for a project P in an included build:
    module identity = P.group + ":" + P.name
    substitute module dependencies matching group/name
    with project component P
```

**Three things to distinguish clearly:**

- `project.group` is the group configured in `build.gradle(.kts)` or conventions.
- `project.name` is the project name from settings. For a single-project included build, it is typically `rootProject.name`; for a multi-project included build, it is each subproject's name.
- `project.version` is not part of the default lookup key for substitution matching. Gradle can replace a consumer-requested module version with a **local project** carrying a different version.

For example:

```kotlin
// number-utils/build.gradle.kts
group = "org.example.math"
version = "1.1.0-SNAPSHOT"
```

```kotlin
// number-utils/settings.gradle.kts
rootProject.name = "number-utils"
```

The consumer requests:

```kotlin
dependencies {
    implementation("org.example.math:number-utils:1.0.0")
}
```

Gradle sees that `group:name` matches, so it resolves the dependency to the local project (when the build is included), without needing to download `1.0.0` from Maven.

**This is both a benefit and a risk:** the composite build may be running with the newest local code, **not the binary of the published version**. If you need to test the actually released binary, use the substitution-disabling configuration in section 9 or run a standalone build without including the local build.

### 3.1. Substitution Does Not Rewrite Version Strings in Files

`implementation("org.example.math:number-utils:1.0.0")` remains untouched in the build script. Gradle swaps the **selected component during dependency resolution**. You do not need to edit the dependency line to `project(":number-utils")` or change the version to `1.1.0-SNAPSHOT` for local development.

Implications to understand:

1. The classpath uses outputs/variants of the local project instead of a JAR from a remote repository.
2. Gradle builds the required outputs from the included build for consumption, wiring task dependencies as appropriate.
3. The declared module version no longer proves the classpath uses that exact release.
4. The local project may contain uncommitted code; execution results do not equal release reproducibility.
5. Gradle **does not automatically publish the local project to Maven**; substitution occurs through the Gradle dependency graph.
6. Artifacts and metadata of the local project must satisfy the consumer's variant/capability requirements.

### 3.2. Does It Apply to Transitive Dependencies?

An external library pulled in **transitively** can be replaced by a local project if the selector matches and rules apply within the consumer graph. However, **substitution configurations defined in one build do not implicitly become rules in another independent build**.

Gradle documentation distinguishes two things:

- **Dependencies within a graph where rules apply:** the selected module can be direct or transitive and match the selector.
- **Rules across builds:** explicit substitutions **do not automatically propagate/cascade** into every other included build when run standalone. A separate included build must have its own configuration if it needs that mapping in its standalone context.

Do not confuse `transitive dependency` with `transitivity of substitution configuration across builds`.

## 4. Standalone Demo: Two Gradle Builds and Automatic Substitution

This is a **Java 17 + Gradle Kotlin DSL** example with **two completely independent builds**:

- `number-utils`: a Java library with properly declared group/name.
- `consumer-app`: a Java application requesting the library's Maven coordinates, yet pointing to local source via `includeBuild`.

The demo requires no prior Maven artifact deployment and no third-party Java library downloads. Core Gradle plugins are built into the distribution; it requires a Gradle Wrapper and JDK 17 installed or appropriately provisioned.

### 4.1. File Structure

```text
composite-playground/
├── consumer-app/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   ├── gradlew
│   ├── gradlew.bat
│   ├── gradle/wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── src/main/java/example/app/App.java
└── number-utils/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/example/numbers/Numbers.java
```

You run Gradle commands **from `consumer-app/`**, where the Wrapper lives. If creating a fresh sandbox without a Wrapper, use a preinstalled Gradle once to generate it via `gradle wrapper`, then use the Wrapper. Choose a Gradle version supporting JDK 17 and Java toolchains; do not fabricate a dummy `gradle-wrapper.jar`.

### 4.2. Included Build: `number-utils/settings.gradle.kts`

```kotlin
rootProject.name = "number-utils"
```

This name is crucial: it is the `project.name` of the root project in the included build. Gradle treats this project as the provider for module `org.example.math:number-utils` once `group` is configured.

### 4.3. Included Build: `number-utils/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

group = "org.example.math"
version = "1.1.0-SNAPSHOT"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

**Explanation:**

- `java-library` creates Java compilation and consumable variants usable via dependency substitution.
- `group = "org.example.math"` is the group in the **module identity**.
- `rootProject.name = "number-utils"` supplies the module name for auto-substitution.
- `version = "1.1.0-SNAPSHOT"` indicates the local project's version, though it does not require the consumer to request that exact version to match.
- Java toolchain 17 guarantees an appropriate compiler; the JVM running the Gradle Daemon may be a different JDK within Gradle's compatibility matrix.
- `maven-publish` is not required for composite substitution to work. Publishing is a separate workflow.

### 4.4. Included Build: `Numbers.java`

Create `number-utils/src/main/java/example/numbers/Numbers.java`:

```java
package example.numbers;

public final class Numbers {
    private Numbers() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static String origin() {
        return "LOCAL_SOURCE";
    }
}
```

`Math.addExact` is a standard Java API with no external dependencies. `origin()` lets us observe definitively that the app is executing the local implementation in the demo rather than a published module with the same public API.

### 4.5. Consumer Build: `consumer-app/settings.gradle.kts`

```kotlin
rootProject.name = "consumer-app"

includeBuild("../number-utils")
```

Gradle interprets `../number-utils` **relative to the directory containing the settings file**. It must point to the root directory containing `number-utils/settings.gradle.kts`.

This is the entire configuration needed for **auto substitution**: no `dependencySubstitution` block is required because `group:name` matches.

### 4.6. Consumer Build: `consumer-app/build.gradle.kts`

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // Version intentionally DIFFERS from local project version.
    // No Maven repository and no published 99.99.99 exist.
    implementation("org.example.math:number-utils:99.99.99")
}

application {
    mainClass.set("example.app.App")
}
```

One intentional point: the dependency requests `99.99.99`, while local `number-utils.version` is `1.1.0-SNAPSHOT`. Because `includeBuild` is present and `group:name` matches, Gradle replaces the module with the **local project**. If includeBuild is removed, since the demo declares no Maven repository and no `99.99.99` is published, resolution will fail. That demonstrates the app works due to substitution rather than downloading over the network.

This is a **semantics demo**, not a recommendation to use `99.99.99` in a real product. In production, dependency versions should be meaningful; composite builds only swap in source during local/CI co-development.

### 4.7. Consumer Source: `App.java`

Create `consumer-app/src/main/java/example/app/App.java`:

```java
package example.app;

import example.numbers.Numbers;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("ORIGIN=" + Numbers.origin());
        System.out.println("SUM=" + Numbers.add(2, 3));
    }
}
```

### 4.8. Running the Demo

Inside `composite-playground/consumer-app`, Linux/macOS:

```bash
./gradlew --version
./gradlew -q run
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency number-utils --configuration runtimeClasspath
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q run
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency number-utils --configuration runtimeClasspath
```

**Exact stdout produced by `App.main`:**

```text
ORIGIN=LOCAL_SOURCE
SUM=5
```

Gradle may print additional task information, warnings, or dependency reports when running the other commands. The line `ORIGIN=LOCAL_SOURCE` verifies that code from `Numbers` is used, in a demo setup where no external dependency provides that implementation.

**When viewing `dependencies`/`dependencyInsight`:** you will see a request like `org.example.math:number-utils:99.99.99` resolved to the project component of included build `number-utils`. The exact arrow syntax and build-tree path formatting can vary across Gradle versions; **do not treat an illustrative transcript as a fixed format**. What needs verification is that the selected component belongs to a **project/included build**, not an external module JAR.

### 4.9. Task Execution and Output in the Included Build

`./gradlew -q run` requires classes for `App`; when Gradle picks up the local project dependency, it also builds the classes/variant of `number-utils` via the task graph. In the included build, outputs typically reside at:

```text
number-utils/build/classes/java/main/example/numbers/Numbers.class
```

Consumer outputs typically reside at:

```text
consumer-app/build/classes/java/main/example/app/App.class
```

You can invoke a specific included-build task using its build-tree path, usually:

```bash
./gradlew :number-utils:compileJava
```

The actual namespace should be checked if a composite has collisions or was renamed with `includeBuild { name = ... }`. In the demo, the included build root is named `number-utils`, so the path above works as expected.

### 4.10. Experiment: Removing Substitution

To understand the difference, **on a test copy** you can remove `includeBuild("../number-utils")` from consumer settings and run:

```bash
./gradlew -q run
```

Expect Gradle to fail to resolve `org.example.math:number-utils:99.99.99` due to having no repository/artifact. This is **an experimental settings edit**, not a mandatory baseline step. Restore `includeBuild` to return to the working demo.

**Do not use `publishToMavenLocal` to “fix” this demo**; the goal is to verify source substitution **without publishing**.

## 5. When Auto Substitution Does Not Occur: Categories of Causes

Auto mapping relies strictly on **`project.group:project.name`** of each project in an included build. Thus, the following cases warrant investigation:

| Case | Example | Why doesn't automatic matching work? |
| --- | --- | --- |
| `group` left at default | local `undefined:number-utils` | Consumer requests `org.example.math:number-utils` |
| `project.name` differs from Maven artifactId | project name `number-utils`, published artifactId `arithmetic-core` | By default Gradle only sees `group:number-utils` |
| Published `groupId` differs from `project.group` | publication groupId `com.vendor` | Auto rule does not treat custom GAV as the default identity |
| Publication `artifactId` differs from name | `artifactId="math-api"` | Published coordinates differ from `project.group:project.name` |
| Multiple publications from one project | `math-api`, `math-extensions` | One default project identity cannot fully represent multiple publications |
| Published configuration is not default | only publishes custom artifact/variant | Local project target does not match published consumer contract |
| Custom POM/Gradle metadata | relocation, extra capability, custom POM deps | Substituted project does not match actual artifact metadata |
| Wrong included project path | target root `":"` vs `":core"` | Explicit rule maps the wrong project to build |
| Confusing `include` with `includeBuild` | `include(":number-utils")` in consumer | Gradle tries to find a subproject in the same build rather than including an independent build |
| Running inside child build standalone | substitution only declared in consumer settings | Child build does not automatically know rules declared by consumer |
| Build outside composite graph | forgot `includeBuild` or wrong directory | Gradle does not inspect local project |
| Plugin ID requested | `plugins { id("...") }` | Plugin resolution and module dependency substitution are different mechanisms |

### 5.1. Signs of an Artifact Name Mismatch

Suppose an included project has:

```kotlin
// build.gradle.kts
group = "org.example.math"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            artifactId = "arithmetic-api"
            from(components["java"])
        }
    }
}
```

This is an **illustrative publication snippet**, not a standalone build script: it requires `java`/`java-library` and `maven-publish`, importing `MavenPublication`, and a repository if actually publishing.

The published GAV may be `org.example.math:arithmetic-api:1.0.0`. Yet the project is still named `number-utils`, so **auto mapping is `org.example.math:number-utils`**. If a consumer requests `arithmetic-api` and should receive local `number-utils` code, declare explicit substitution in the **including build**.

## 6. Cases Requiring Explicit `dependencySubstitution`

### 6.1. Official Syntax in `settings.gradle.kts`

```kotlin
includeBuild("../number-utils") {
    dependencySubstitution {
        substitute(module("com.vendor:arithmetic-api")).using(project(":"))
    }
}
```

Here:

- `includeBuild("../number-utils")` selects the **included build**.
- `dependencySubstitution` is the block configuring rules for that included build.
- `module("com.vendor:arithmetic-api")` is the **external module selector** to replace.
- `using(project(":"))` points to the **root project of that included build**, not the consumer root project.
- The rule takes effect within the composite defined by the consumer settings; it does not modify `number-utils` settings.
- With a versionless selector, the rule applies to requests with matching group:name across rule-matching versions; in the demo we deliberately use a version-agnostic mapping.

**Contrast with dependency substitution in a project build script:**

```kotlin
// Used in build.gradle.kts of A SINGLE multi-project build,
// not a replacement for referencing projects in an included build.
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute(module("org.tools:util")).using(project(":util"))
    }
}
```

In the second example, `project(":util")` is only valid if `:util` has been `include`d in **the same build**. It cannot “jump” across a build boundary to an included build's project merely by sharing a name. Use `includeBuild { dependencySubstitution { ... } }` when the target project lives in a separate build.

### 6.2. Converting the Automatic Demo to Explicit, Step by Step

Keep the exact same **two builds** and Java sources `Numbers.java`/`App.java` from section 4. Edit only two files:

**Step A — replace the contents of `consumer-app/settings.gradle.kts`:**

```kotlin
rootProject.name = "consumer-app"

includeBuild("../number-utils") {
    dependencySubstitution {
        substitute(module("com.vendor:arithmetic-api")).using(project(":"))
    }
}
```

**Step B — replace `dependencies` in `consumer-app/build.gradle.kts`:**

```kotlin
dependencies {
    // GAV intentionally DIFFERS from local project group/name.
    implementation("com.vendor:arithmetic-api:2.0.0")
}
```

The rest of `consumer-app/build.gradle.kts` still uses `application`, Java toolchain 17, and `mainClass="example.app.App"` as in section 4.

**Step C — rerun:**

```bash
./gradlew -q run
./gradlew dependencyInsight --dependency arithmetic-api --configuration runtimeClasspath
```

**The Java program's stdout remains:**

```text
ORIGIN=LOCAL_SOURCE
SUM=5
```

Because `com.vendor:arithmetic-api` has been explicitly mapped to project `":"` of the `number-utils` build. Without the explicit rule in this version, auto mapping `org.example.math:number-utils` does nothing for the `com.vendor:arithmetic-api` dependency.

**Do not paste both** `includeBuild("../number-utils")` and a second includeBuild for the same directory in the same settings: **replace the old block** with the new one. Likewise keep only one matching `implementation(...)` dependency when demonstrating clearly.

### 6.3. Groovy DSL Equivalent

For `settings.gradle` (Groovy DSL):

```groovy
rootProject.name = 'consumer-app'

includeBuild('../number-utils') {
    dependencySubstitution {
        substitute module('com.vendor:arithmetic-api') using project(':')
    }
}
```

For `build.gradle` in the consumer:

```groovy
dependencies {
    implementation 'com.vendor:arithmetic-api:2.0.0'
}
```

This snippet only **illustrates the part to replace** when the project already has Java/application plugins. Do not switch from Kotlin to Groovy DSL by adding `build.gradle` alongside `build.gradle.kts` without knowing which file Gradle reads.

## 7. Multi-Project Included Builds: Each Module Must Map to the Right Project Path

A composite can include **an entire multi-project build**, not just a single root Java library:

```text
workspace/
├── consumer-app/
│   └── settings.gradle.kts
└── library-suite/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── core/build.gradle.kts
    └── formats/build.gradle.kts
```

In `library-suite/settings.gradle.kts`:

```kotlin
rootProject.name = "library-suite"
include(":core", ":formats")
```

Suppose `:core` and `:formats` are both Java library projects whose published Maven coordinates differ from their project names:

- `com.vendor:arithmetic-api` → `:core`.
- `com.vendor:text-formats` → `:formats`.

In **consumer-app/settings.gradle.kts**:

```kotlin
rootProject.name = "consumer-app"

includeBuild("../library-suite") {
    dependencySubstitution {
        substitute(module("com.vendor:arithmetic-api"))
            .using(project(":core"))
        substitute(module("com.vendor:text-formats"))
            .using(project(":formats"))
    }
}
```

This is **an architectural sketch**, not a full runnable setup because `library-suite/core` and `formats` need actual sources, groups, plugins, and variants. The core point: `project(":core")` and **`project(":formats")`** here are resolved **within included build `library-suite`**, not in the consumer.

If you prefer automatic substitution instead of explicit, set each included project's group/name to match its published coordinates:

```kotlin
// library-suite/core/build.gradle.kts
plugins { `java-library` }
group = "com.vendor"
```

However, since the project name is currently `core`, auto mapping is still `com.vendor:core`, **not `com.vendor:arithmetic-api`**. To alias under a different name without adding rules, you can adjust project names in settings if architecturally appropriate; otherwise keep explicit mappings.

### 7.1. Multiple Publications from the Same Project

A project sometimes publishes:

```text
com.vendor:arithmetic-api
com.vendor:arithmetic-compat
```

In a composite, one project can be targeted by multiple module selectors:

```kotlin
includeBuild("../number-utils") {
    dependencySubstitution {
        substitute(module("com.vendor:arithmetic-api")).using(project(":"))
        substitute(module("com.vendor:arithmetic-compat")).using(project(":"))
    }
}
```

**Do not rush to use this in production.** If the two publications differ in JAR/classifier/POM/dependencies/capabilities, a single default project target **may not faithfully represent both**. Explicit substitution solves **identity mapping**; it does not turn one Java project into two published variants with identical binary semantics.

Design separate projects/variants properly or test the **published binaries** independently if publications differ in content. Gradle docs explicitly warn that cases where published metadata differs from the project's default configuration can cause composite behavior to diverge from remote resolution.

## 8. Missing `group`: Why Does `undefined:...` Appear?

If the included build only has:

```kotlin
plugins {
    java
}
```

and `settings.gradle.kts`:

```kotlin
rootProject.name = "number-utils"
```

then `project.group` may default to `undefined`. Auto identity becomes `undefined:number-utils`, failing to match a consumer requesting `org.example.math:number-utils`.

**Two ways to fix:**

**Approach A — preferred if you own the build:** configure the proper group in the included build:

```kotlin
group = "org.example.math"
```

Then auto substitution works for matching group/name even when the build is used in other composites; less custom config and easier to understand.

**Approach B — when you cannot modify the build:** declare an explicit mapping in consumer settings:

```kotlin
includeBuild("../number-utils") {
    dependencySubstitution {
        substitute(module("org.example.math:number-utils")).using(project(":"))
    }
}
```

This makes sense when testing an unpublished fork/library or needing a temporary mapping. However, those rules belong only to the current consumer's composite; anyone building `number-utils` standalone **does not automatically gain** a group for publishing or resolving dependencies.

**Do not change `group` just to match a temporary dependency alias** if doing so alters the real GAV of a library published to other consumers. Keep **published identity** intentionally separate from **temporary local mapping**.

## 9. Using the Published Binary Instead of Local Source: Disabling Global Substitution for One Configuration

Composites are great for co-development, yet sometimes you want to compare **local source** against the **published artifact**.

For example:

- `runtimeClasspath` should use local `number-utils` so you run the app with the latest changes.
- Another `publishedRuntimeClasspath` should resolve exact version `1.0.0` from Maven to compare ABI/class files or test compatibility.

According to Gradle, you can disable **global dependency substitution rules** on **a specific configuration**:

```kotlin
// In consumer build.gradle.kts.
// Requires a repository containing published 1.0.0 for this configuration to actually resolve.
import org.gradle.api.attributes.Usage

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
```

**The snippet above is an optional extension**, not self-sufficient from scratch if you have not declared Java/application plugins, repositories, and a published module. Once a Maven repository contains the dependency, you can inspect:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration publishedRuntimeClasspath
./gradlew dependencyInsight --dependency number-utils \
  --configuration publishedRuntimeClasspath
```

On `runtimeClasspath`, local included build substitution remains active. On `publishedRuntimeClasspath`, global substitution is turned off so Gradle can resolve the published artifact by module coordinates from the configured repository.

**Do not misunderstand:** `useGlobalDependencySubstitutionRules = false` is a setting **for a single configuration**; it does not remove the included build from the composite, does not alter project-wide `dependencies`, and does not block every explicit rule written elsewhere in all contexts. Always check the actually resolved dependency graph.

**Important for the section 4 demo:** the dependency version was deliberately set to `99.99.99` and the project **has no Maven repository**. Thus the published configuration **will fail to resolve** until you use an actually published version (e.g., `1.0.0`) and declare a Maven repository containing that module. That is expected behavior, not a bug in the substitution-disabling option.

### 9.1. When You Need to Test the Exact Release

A simpler alternative to creating a dedicated configuration is running **a clean CI job that does not declare the included build** (or an independent consumer build using only Maven repositories). In that setup:

1. The consumer requests the exact release GAV.
2. The Maven repository manager serves the real POM/Gradle Module Metadata and JAR.
3. Dependency verification/locking can audit exact bytes and versions.
4. Tests run against the **released artifact**, with no hidden local source substitution.
5. Results catch discrepancies between project default variants and published metadata.

This lesson wants you to remember both test modes: **local source integration** and **published binary compatibility**. One does not replace the other.

## 10. Automatic vs. Explicit: Design Decision Order

When a consumer depends on a local included project, ask in order:

1. **Does the included build have a valid `settings.gradle(.kts)`?** Does `includeBuild` point to the right directory?
2. **Does the target project have group/name matching the external GAV?** If yes, try auto substitution first.
3. **Does the requested version differ from the local version?** That normally **does not prevent** auto mapping by group/name.
4. **Was the artifact name customized on publish?** If published artifactId differs from project name, explicit mapping is needed.
5. **Are there multiple publications or non-default variants?** Explicit mapping may only solve identity without guaranteeing behavior.
6. **Are there multiple projects in the included build?** Map to the exact `project(":path")` inside the included build.
7. **Does the consumer need the Maven-published artifact?** Use a configuration disabling global rules or a separate non-composite build.
8. **Does the build need to run standalone?** Ensure the included build has its own repositories/Gradle properties/toolchains; do not assume composite settings leak into it.
9. **Is it a Gradle plugin rather than a Java library?** Check `pluginManagement.includeBuild`/plugin resolution instead of only dependency substitution.
10. **Is there a risk of namespace collision?** Keep build-tree paths unique and check included build names.

### 10.1. Quick Decision Table

| Scenario | Mechanism to Use | Reason |
| --- | --- | --- |
| Included project `group:name` matches module GAV | `includeBuild("../lib")` | Auto substitution is sufficient |
| Project lacks a group | Set proper group, or explicit substitute | Avoid `undefined:name` identity |
| Published `artifactId` differs from project name | `includeBuild { dependencySubstitution { ... } }` | Default mapping does not know published alias |
| Maven publication changes groupId separately | Explicit substitute or align group | GAV differs from default |
| Multi-project included build | Auto for projects with matching group/name; explicit for aliases | Target `project(":sub")` |
| Multiple publications from one project | Consider splitting projects/variants; explicit map where appropriate | Default project target has limits |
| Comparing published JAR and local classes | `useGlobalDependencySubstitutionRules=false` on dedicated config | Prevent global rule from replacing GAV |
| Running an included task that isn't a dependency | `gradle.includedBuild("...").task(":task")` | Task reference differs from project dependency |
| Using a Gradle plugin from a local build | `pluginManagement { includeBuild("build-logic") }` | Plugin marker/ID resolution |
| Temporarily testing a local fork | `--include-build ../fork` or includeBuild in settings | No need to publish fork |
| Standalone release build | Remove composite dependency override, resolve real Maven GAV | Verify published artifact |

## 11. How Does Composite Substitution Differ from `resolutionStrategy.dependencySubstitution`?

You may encounter similarly named APIs in **two places**.

### 11.1. includeBuild Level (Settings) — Target in Another Build

```kotlin
// consumer/settings.gradle.kts
includeBuild("../number-utils") {
    dependencySubstitution {
        substitute(module("com.vendor:arithmetic-api")).using(project(":"))
    }
}
```

This sets rules for an **included build**. `project(":")` is interpreted in the **context of the included build**.

### 11.2. Configuration Level (Project Build Script) — Target in Same Build

```kotlin
// Inside a multi-project build that has include(":app", ":util").
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute(module("com.vendor:util"))
            .using(project(":util"))
            .because("Use an unpublished local util project")
    }
}
```

This is a rule **within configurations of the current build**. `project(":util")` must exist in the current project hierarchy. It **does not automatically include** an external build or swap in a project path outside settings.

### 11.3. Can a Project Dependency Be Swapped for a Module?

Within a multi-project build, Gradle also supports:

```kotlin
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute(project(":util"))
            .using(module("com.vendor:util:1.3.0"))
    }
}
```

This is a **different pattern**, used when a project in the same build is replaced by a remote binary for speed or comparison. A real module version and appropriate repository must exist. Do not use this to “disable” included-build global substitution if the goal is merely to verify a published artifact: for that, typically use `useGlobalDependencySubstitutionRules=false` per configuration.

## 12. Do Not Use `project(":included-build")` Across Build Boundaries

A common antipattern:

```kotlin
// consumer-app/build.gradle.kts
dependencies {
    // WRONG if number-utils is the root project of an included build,
    // not a subproject of consumer-app:
    implementation(project(":number-utils"))
}
```

Gradle may report `UnknownProjectException` or `Project with path ... could not be found`. This error is **not fixed** by renaming the artifact file or changing the project version.

Right replacement:

```kotlin
dependencies {
    implementation("org.example.math:number-utils:1.0.0")
}
```

and:

```kotlin
// consumer-app/settings.gradle.kts
includeBuild("../number-utils")
```

Gradle then maps automatically if group/name match. Otherwise, declare explicit substitution inside `includeBuild` as in section 6.

**Why did Gradle design it this way?** An included build is an **independent build** with its own settings graph. Module coordinates are the contract builds use to reference one another, just as external consumers request artifacts from a Maven repository.

## 13. Included Builds Do Not Implicitly Share Configuration

For example, if the consumer has:

```kotlin
// consumer-app/build.gradle.kts
repositories {
    mavenCentral()
}
```

that does not mean build `number-utils` automatically receives `mavenCentral()`. If `number-utils` has external dependencies, repositories must be declared **inside that build itself** or via a supported shared configuration mechanism.

Similarly:

- Consumer's `gradle/libs.versions.toml` does not generate `libs` accessors inside the included build.
- Consumer root's `gradle.properties` containing user-defined properties does not automatically become properties inside the included build.
- Consumer's `pluginManagement.repositories` does not configure plugin repositories for all included builds.
- `java.toolchain=17` in the consumer does not force the library build's compiler to use 17.
- Merely sharing a parent filesystem directory does not merge two builds into a multi-project build.
- Build logic plugins in `build-logic` must be set up per included-build/plugin-management semantics.

**How to manage:** each build should be able to run `./gradlew build` on its own or via the workspace/CI's compatible Wrapper; define shared conventions/versions intentionally. For credentials, use CI secret injection/environment or user-home config per policy rather than copying tokens across Gradle files.

### 13.1. Command to Check an Included Build Independently

From `composite-playground/number-utils`, you can use a separately prepared compatible Gradle Wrapper or invoke it from the consumer:

```bash
cd ../consumer-app
./gradlew :number-utils:build
```

The task path in this example uses build-tree name `number-utils`. It lets you run an included build's task from the composite root; it **does not mean `number-utils` is a subproject**. If the child build has its own Wrapper, you can also run `cd ../number-utils && ./gradlew build` to verify isolation.

### 13.2. Build Tree Paths Must Be Unique

When multiple included builds have the same directory name or collide with a root subproject path, Gradle can report a collision. You can rename the build identity on inclusion:

```kotlin
includeBuild("../number-utils") {
    name = "local-number-utils"
}
```

This is **an alternative** to the demo's auto include if you actually need to avoid a namespace clash. It changes the **build-tree path for invoking tasks**; it does not change Java `project.group` or Maven `artifactId`, and does not fix wrong group/name.

To match modules, you must still ensure `project.group:project.name` or explicit mapping.

## 14. Plugin Build Logic: Do Not Confuse Plugin Resolution with Library Substitution

Composite builds are also frequently used to develop Gradle plugins/convention plugins, for example:

```text
my-app/
├── settings.gradle.kts
├── build.gradle.kts
└── build-logic/
    ├── settings.gradle.kts
    └── build.gradle.kts
```

If you want a **settings plugin** or Gradle plugin used in `plugins { }`, Gradle instructs:

```kotlin
// settings.gradle.kts
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
    }
}
```

Then an application project can do:

```kotlin
plugins {
    id("company.java-conventions")
}
```

This is an **architectural pattern**, not runnable as-is because you must still define a Gradle plugin with ID `company.java-conventions` inside `build-logic` and set up its plugin declaration properly.

**The differences:**

- `implementation("org.example.math:number-utils:...")` requires **module dependency substitution**.
- `plugins { id("company.java-conventions") }` requires **plugin resolution**, potentially via `pluginManagement.includeBuild`.
- Top-level `includeBuild("build-logic")` in settings is often used for project build logic; for settings plugins you must use `pluginManagement.includeBuild`.
- Do not assume a build included to resolve a Gradle plugin is also a Java library dependency visible to `implementation(...)` by plugin ID.
- Do not use `project(":build-logic")` to apply a plugin across builds.

This lesson prioritizes **module substitution** for Java libraries. Plugin resolution should follow the proper Gradle plugin development workflow.

## 15. Case Study: Fork of a Published Library with Incompatible Coordinates

Suppose your company uses:

```text
com.partner:validation-core:3.2.0
```

You clone a source fork into a Gradle build:

```text
../validation-fork/
  settings.gradle.kts  -> rootProject.name = "validation-fork"
  build.gradle.kts     -> group = "com.myteam"
```

Auto identity becomes `com.myteam:validation-fork`, which does not match the original Maven GAV. Yet you want to test the app against the patched source **without editing dependencies** across dozens of modules.

In consumer settings:

```kotlin
includeBuild("../validation-fork") {
    dependencySubstitution {
        substitute(module("com.partner:validation-core"))
            .using(project(":"))
    }
}
```

Keep the dependency untouched in consumer projects:

```kotlin
dependencies {
    implementation("com.partner:validation-core:3.2.0")
}
```

If the fork still exposes a compatible Java-consumable project variant, Gradle selects the patched local source. Every project in the **composite context** requesting the matching module can be affected — making this a powerful mechanism whose scope should be reviewed carefully.

**Important:** do not commit local absolute paths or fork mappings into production release settings when meant only for personal testing. Use a reproducible checkout layout or enable mappings via a clear branch/dev-only policy. Release CI must test the actual published binary when the goal is reproducing the Maven artifact.

### 15.1. “Changing the Dependency Version to the Fork Version” Is Not Enough

If the consumer changes to:

```kotlin
implementation("com.partner:validation-core:3.2.1-SNAPSHOT")
```

while the fork still has `group=com.myteam` and `name=validation-fork`, **auto substitution does not occur**. A new version does not make group/name match. You must align the included project's identity or add explicit mapping.

### 15.2. Verifying Whether the Fork Is Actually Running

You can:

- Run `dependencyInsight` on the module to see the selected project.
- Add a unit test for the fixed bug that only passes on the fork.
- Verify via an API or observable behavior change rather than leaving arbitrary “print fork” code in production.
- Check the task graph to confirm the included build's compile task runs.
- Run tests against the **published module without substitution** as a control; if results are identical, check whether the test case actually exercises the patched code path.

Never conclude solely from `BUILD SUCCESSFUL`, as the fork module might not have been selected or the app might not have executed the code path under test.

## 16. Composite Substitution and Version Catalogs / Dependency Locking

### 16.1. A Version Catalog Alias Is Still Just a Module Selector

In `gradle/libs.versions.toml`:

```toml
[versions]
numberUtils = "1.0.0"

[libraries]
number-utils = {
    module = "org.example.math:number-utils",
    version.ref = "numberUtils"
}
```

In Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation(libs.number.utils)
}
```

**TOML note:** if you format an inline table across multiple lines, TOML syntax rules apply (TOML 1.0 inline tables must be single-line). For actual use in a real build, write it on one line:

```toml
[libraries]
number-utils = { module = "org.example.math:number-utils", version.ref = "numberUtils" }
```

Version catalogs keep aliases and requested coordinates consistent, yet **they do not prevent substitution**. An alias is still an external module dependency; when group/name match an included project, Gradle can swap the component for local source.

### 16.2. Is Dependency Locking Enough to Block Substitution?

Dependency locking pins selected **external module versions** per configuration. Composite substitution replaces an external module selection with a **project component**. Thus lock state must not be treated as proof you are running the exact published binary; inspect the resolved graph and ensure CI does not include local builds when verifying releases.

Do not arbitrarily edit lockfiles to “fix” composite mismatches; first determine whether you are consuming a local project or an external module.

### 16.3. Dependency Verification

Gradle dependency verification uses checksum/PGP metadata to check artifacts **downloaded from repositories**. Building a local project from source is not the same as downloading a reviewed/checksummed binary JAR from Maven. Substitution can switch the executed code source without going through those same external artifact checks.

To stay safe:

1. Only include trusted source builds.
2. Review forks/commits and Gradle scripts/plugins of included builds.
3. Run tests on both composite **and** published release binaries.
4. Use dependency verification for external artifacts when appropriate.
5. Pin Gradle Wrapper/toolchains and CI environments.

## 17. Important Limitation: Publication Metadata and Project Default Configuration Can Differ

Gradle documentation notes that a **substituted project dependency** targets the **default configuration** of the target project under the composite model; if published artifacts/dependencies/capabilities differ from default contents, the two resolution paths can yield different results.

Examples:

- `maven-publish` customizes POM dependencies differently from actual project dependencies.
- A publication adds a special artifact that the project's default target does not carry.
- One project has multiple publications with different coordinates/capabilities.
- The published module only exports a custom variant or custom classifier.
- `.module` metadata declares a capability/feature variant missing on the project target.
- A publishing plugin performs relocation or customizes POM dependency scopes.
- The released JAR is shaded/relocated while the local Java project output is unshaded.

**Explicit substitution only fixes module identity**; it does not automatically copy Maven POM, Gradle Module Metadata, or custom publication semantics onto the project. This can cause:

- Consumer compiles against local project yet the release JAR has a different ABI.
- Local compilation succeeds yet the published binary lacks a class or has different dependencies.
- A capability/variant requested on the published module is not supplied by the local project.
- Local tests are green yet the dependency graph in a clean release CI differs.

**How to handle:** ensure Java components/variants are truly compatible, not just group/name; test `publishToMavenLocal`/file-based repository and run an independent consumer; if parity with the release binary is strictly needed, disable substitution for the relevant configuration/job.

### 17.1. Why Custom `archiveBaseName` Also Matters

If the Java JAR is named `arithmetic-api-1.0.0.jar` while the project name is `number-utils`, default mapping cannot be inferred from the filename. Depending on the build, archive naming can tie into publication artifact coordinates. Gradle documentation lists customized archive names and publication name mismatches as cases that may need explicit substitutions.

However, changing `archiveBaseName` **does not automatically change `project.name`**. Inspect `MavenPublication.groupId/artifactId` and `project.group/name`, not just filenames in `build/libs`.

## 18. Composite Builds Do Not Automatically Create One Shared “Super-Project”

A composite root can have multiple builds:

```text
workspace/
├── root/settings.gradle.kts
├── api/settings.gradle.kts
├── core/settings.gradle.kts
└── app/settings.gradle.kts
```

You can include the builds:

```kotlin
rootProject.name = "composite-root"

includeBuild("../api")
includeBuild("../core")
includeBuild("../app")
```

This is a **layout template**; adjust relative paths based on where `root/settings.gradle.kts` resides. Builds retain their own settings/repositories/properties and tasks.

You cannot treat project `api` in an included build as `project(":api")` of the root. To reference a task in an included build, use:

```kotlin
tasks.register("verifyApi") {
    dependsOn(gradle.includedBuild("api").task(":check"))
}
```

This is a **cross-build task dependency**, not module substitution. It specifies which task runs, without adding `api` to the application's `runtimeClasspath`. To consume a Java API, you must have `implementation("group:name:version")` and appropriate mapping/variants.

### 18.1. Included Build Names and Namespace Collisions

Gradle requires unique build-tree project identities. Two included builds with the same build path or colliding with a root project path can fail. In settings, you can set:

```kotlin
includeBuild("../api") {
    name = "local-api-source"
}
```

This is a build-tree path alias for the included build, **not** an automatic Maven module alias. In large composites, choose clear names and inspect `./gradlew projects`/task graphs rather than altering group/module identity just to dodge collisions.

### 18.2. Self-Inclusion of the Main Build

By default, Gradle creates auto substitutions for **included builds**, without automatically treating the main build as an included build exposing all its projects to other included builds. Per Gradle docs, you can use **self-inclusion**:

```kotlin
// Main build settings.gradle.kts, when genuinely needed:
includeBuild(".")
```

Then the main build can participate in substitution identity via its own projects' group/name. This is an **advanced feature** that can cause ambiguity if names overlap. Do not add `includeBuild(".")` to the automatic demo in section 4; the consumer does not need self-inclusion to see `number-utils`.

## 19. Performance and Configuration-on-Demand

To build auto substitution rules, Gradle must determine the group/name of projects in included builds. With a multi-module included build, Gradle may have to **configure all projects** to discover them. With explicit rules, Gradle can know mappings without inspecting every project upfront.

Per Gradle documentation, with **Configuration-on-Demand** (a feature with limitations to consider):

- Default substitutions require Gradle to inspect projects to discover coordinates, often causing high configuration cost.
- Explicit substitutions can reduce unnecessary configuration, but you **must declare every mapping you intend to use** in that context.
- Unmapped projects may be treated as external dependencies when relying on this mode.
- This is not a reason to enable Configuration-on-Demand by default for all projects; interaction with composites and correctness must be tested.

A trade-off table:

| Pattern | Configuration Cost | Risk |
| --- | --- | --- |
| Single included build with 1–2 projects, auto match | Usually simple | Easy to miss name/group mismatch |
| Included build with dozens of modules, auto discovery | May configure many projects | Startup/configuration time |
| Explicit mappings for needed modules | Can reduce discovery cost | Easy to miss mappings when new modules are added |
| Composite with multiple fork aliases | Mappings require careful review | Accidentally substituting the wrong module on classpath |
| Composite with overlapping publication variants | Not just performance | Semantic mismatch between local and published |

Optimize based on **measured Gradle build performance/profiling** and dependency graph results. Do not tweak rules purely to shave configuration time if it causes CI to silently resolve external artifacts instead of local source.

## 20. Common Errors and Remedies

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Consumer still downloads Maven JAR instead of local | `group:name` mismatch or build not included | Inspect project.group/name, includeBuild path, dependencyInsight |
| `Could not find org.example.math:number-utils:...` | No matching substitution and module absent from repository | Fix group/name or explicit mapping; check source path |
| `UnknownProjectException` at `project(":number-utils")` | Using an included build project path in consumer | Use module notation + includeBuild |
| `Project with path ':' not found` in explicit mapping | Target included project path wrong or build lacks root Java component | Check `includeBuild { project(":") }` and included settings |
| `No matching variant of project ... was found` | Local project does not provide the Java variant consumer requests | Apply Java Library/Java plugin; check attributes/capabilities |
| Local module group is `undefined` | Forgot to configure `group` | Set proper group or explicit mapping |
| Version changed yet local project still selected | Auto substitution matches group/name, ignores version | Expected behavior; disable substitution if binary is needed |
| Changed `artifactId` in `maven-publish`, auto doesn't run | Project name differs from published artifactId | Explicit module→project mapping |
| Multiple publications, app gets wrong variant | Single default project target doesn't mimic publication metadata | Adjust variants, split projects, or test published binary |
| Substitution config only in consumer, standalone included tests fail | Rules do not auto-propagate across builds | Configure each needed build or align group/name |
| Included build lacks Maven Central | Repositories not implicitly shared | Declare inside the included build |
| Included build cannot find `libs.xxx` catalog | Consumer's catalog not auto-inherited | Import/define catalog specifically for included build |
| `implementation(project(":lib"))` fails when lib is included build | Invalid cross-build project notation | Use GAV + includeBuild |
| `plugins { id("company.foo") }` not found | Plugin resolution differs from module substitution | `pluginManagement { includeBuild("build-logic") }` for local plugin build |
| `dependencyInsight` does not show expected module GAV | Conflict/other mapping/variant or wrong query | Check full `dependencies` and exact configuration |
| Local `runtimeClasspath`, `publishedRuntimeClasspath` fails | No real Maven repository/version, global rules disabled | Provide repository + valid published GAV |
| `run` passes in composite, release CI fails | Local source differs from released JAR/POM | Test external consumer without includeBuild |
| Build-tree path collision | Two builds/projects share namespace | `includeBuild { name = ... }` or change project layout |
| `--include-build` works on CLI but IDE is inconsistent | CLI flag is not in checked-in settings | Put includeBuild in settings when a stable setup is needed |
| Slow compilation with many included projects | Auto discovery/configuration overhead | Profile; use explicit mappings when beneficial |
| Task re-executes even though source didn't change | Different cache/inputs/tasks or build contexts | Check Gradle task outcomes, build cache, configuration cache |
| Checksum verification silent for local source | No external artifact downloaded due to substitution | Review source/build logic, check published artifact separately |

### 20.1. Six-Step Debugging Process

1. **Verify build tree:** consumer settings has `includeBuild("../number-utils")`, path exists, included settings valid.
2. **Check mapping identity:** target's `project.group` and `project.name` vs. consumer-requested Maven GAV.
3. **Check selected component:** run `./gradlew dependencies --configuration runtimeClasspath` and `dependencyInsight`.
4. **Check compilation/task graph:** run `./gradlew run --info` or `./gradlew :number-utils:compileJava` to see if local build tasks execute.
5. **If explicit:** verify `module("group:name")` and `using(project(":path"))` inside the right `includeBuild`; target path belongs to the included build.
6. **If published metadata differs:** disable global rules on a dedicated configuration or run a clean external consumer, comparing ABI/classpath/artifacts.

Do not rely solely on `--refresh-dependencies` to fix a **group/name mapping** bug. Refreshing repository metadata does not help Gradle recognize a local project with the wrong identity.

## 21. CI and Releases: When to Enable/Disable Composite?

### 21.1. Co-Development CI

A CI job integrating multiple repositories can:

```text
Checkout consumer-app and number-utils in sibling workspace layout
      |
Use compatible Gradle Wrapper/Java 17
      |
consumer-app/settings.gradle.kts includeBuild("../number-utils")
      |
Gradle resolves org.example.math:number-utils -> local project
      |
Compile/test application and library outputs
      |
Report dependency graph + tests without publishing local JAR
```

**Benefit:** tests latest code across two repositories together, catching breaking API changes before publication.

**What to record:** commit SHAs of **both** builds. If you only record the consumer SHA while the included build pulls a moving branch HEAD, CI results cannot be reliably reproduced.

### 21.2. Release/Consumer Compatibility CI

Another job should:

1. Build/publish the candidate artifact to a sandbox Maven repository or an approved release staging repository.
2. Run an **independent consumer**, without including the source build for that module.
3. Resolve the exact GAV/version from the repository.
4. Apply dependency verification/locking per policy.
5. Run tests/compatibility checks against the actual binary/metadata.
6. Verify artifact bytes, POM, Gradle Module Metadata, and transitive deps.
7. Promote/publish the release only after full checks and approval.

This prevents the “composite passed so the Maven artifact must be fine” trap when custom publications and default project variants diverge.

### 21.3. Do Not Let Local Substitution Sneak into Production

- Do not leave `includeBuild("../my-personal-fork")` hardcoded in production settings if the path is personal to a developer's machine.
- Do not use absolute paths like `C:\Users\someone\workspace\...` or `/Users/someone/...` in the repository.
- If opt-in local forks are needed, use a Gradle property/environment variable under clear policy, validate paths, and review CI.
- Release pipelines should track artifact provenance and check actual selected components.
- If direct CLI `--include-build` is used for dev, document that it alters dependency resolution at runtime.
- Do not replace composite binary verification with `publishToMavenLocal` that bypasses production metadata checks.

## 22. Additional Hands-On Exercises

### Exercise 1 — Edit Source to See Local Substitution

From the baseline demo, change:

```java
public static String origin() {
    return "LOCAL_PATCH";
}
```

Run `./gradlew -q run` in the consumer. Expected:

```text
ORIGIN=LOCAL_PATCH
SUM=5
```

No Maven JAR publish needed. This is direct proof that changed local code is consumed via the composite.

### Exercise 2 — Break Group Intentionally

Change `number-utils`:

```kotlin
group = "org.different"
```

Consumer still requests `org.example.math:number-utils:99.99.99`. Without explicit mapping or a repository, resolution fails. Restore `group` or declare the right explicit substitute. Do not alter version to fix a group mismatch.

### Exercise 3 — Change Published artifactId While Keeping Project Name

Use `maven-publish` to publish `org.example.math:arithmetic-api` from a project still named `number-utils`. Consumer requests `arithmetic-api`. Observe auto substitution failing to recognize that alias; add an explicit rule pointing to `project(":")`. Distinguish publication coordinates from project identity.

### Exercise 4 — Test the Published Binary

Publish or make available `org.example.math:number-utils:1.0.0` in a Maven repository, then create `publishedRuntimeClasspath` with global rules disabled as in section 9. Run `dependencies` on both configurations; confirm one resolves to the local project and the other to the external module. Do not use fake version `99.99.99` when testing published artifacts.

### Exercise 5 — Multi-Project Mapping

Create an included build with subprojects `:core` and `:formats`. Set explicit rules targeting both project paths. Add unit tests for both APIs in the consumer. Inspect `dependencyInsight` and tasks in the included builds. Do not use `project(":core")` directly in consumer dependencies when `core` is not in the consumer build.

## 23. Self-Check Questions

1. **How do `include` and `includeBuild` differ?** `include` creates subprojects in the same build; `includeBuild` adds an independent build to the composite.
2. **What information does auto substitution rely on?** `project.group:project.name` of projects in the included build.
3. **Must local version `1.1.0-SNAPSHOT` equal consumer request `1.0.0`?** Not required for auto mapping by group/name.
4. **When does `MavenPublication.artifactId` require explicit mapping?** When the published artifactId does not equal `project.name`.
5. **What is the auto identity if group is unset?** Typically `undefined:project-name`, failing to match the expected GAV.
6. **Why is `implementation(project(":number-utils"))` wrong for an included build?** Project paths do not cross build boundaries; use a module dependency plus substitution.
7. **Which root does `substitute(module("com.vendor:arithmetic-api")).using(project(":"))` target?** The root project **of the included build** inside that settings block.
8. **Do you need to publish to Maven local before auto substitution?** No.
9. **Do explicit substitutions apply automatically when the child build runs standalone?** No; rules declared in a composite context do not auto-propagate to other builds.
10. **Where do you disable global substitution while keeping local substitution for another runtimeClasspath?** On `resolutionStrategy.useGlobalDependencySubstitutionRules=false` of a separate configuration.
11. **Does disabling substitution make Gradle automatically download binary `99.99.99`?** Only if that real module/version exists in a configured repository.
12. **If one project publishes two different JARs, is explicitly mapping both GAVs to one project enough?** Not necessarily; the default target may not match each publication's metadata/artifacts.
13. **Does a child build automatically inherit the consumer's repositories?** No; each build configures independently.
14. **What is `pluginManagement.includeBuild` used for?** Resolving Gradle plugins supplied by a local plugin build.
15. **What does `dependencyInsight` confirm?** Whether a module selector resolved to a project component or an external artifact in a given configuration.
16. **Why must published binaries be tested separately?** Because local project variants/classpaths can differ from published POM/module metadata and packaged artifacts.
17. **When is `includeBuild(".")` used?** When you want the main build itself to participate in substitution identity like an included build; unnecessary in standard demos.
18. **Can multiple included builds share the same build path?** No; composites require unique identities.
19. **Is using configuration-on-demand with auto discovery always faster than explicit rules?** No; auto discovery may need to configure many projects.
20. **If local build code is edited yet the app prints old results, what should you check first?** Selected component in `dependencyInsight`, task outcomes, classpath, code path, and includeBuild/group/name.

## 24. Checklist Before Merging Composite Configuration

- [ ] `includeBuild` points to the exact **root directory of the included build**, not a subproject folder without settings.
- [ ] Know the exact module coordinates the consumer requests.
- [ ] `project.group` and `project.name` of the included project match when using auto substitution.
- [ ] If publication groupId/artifactId differs from default identity, proper explicit mapping is written.
- [ ] If there are multiple included subprojects, `project(":path")` targets the right path in the included build.
- [ ] Do not use `implementation(project(":external-build"))` across build boundaries.
- [ ] Do not expect a requested Maven version to have to match the local project version for substitution to occur.
- [ ] Verify with `dependencyInsight` that the local project is selected during co-development.
- [ ] Have separate tests/CI using the **published binary** when release metadata matters.
- [ ] External repositories and toolchains of each included build are configured independently.
- [ ] For build logic/plugins, handle `pluginManagement.includeBuild` appropriately.
- [ ] With multiple publications/custom capabilities/variants, assess whether the default project target is equivalent to the published module.
- [ ] Do not use `--refresh-dependencies` in place of fixing group/name mapping.
- [ ] Ensure build-tree paths are unique to avoid collisions.
- [ ] If using Configuration-on-Demand, evaluate auto-discovery cost and mapping coverage.
- [ ] Record commit SHAs of all included source builds in CI.
- [ ] Never commit personal absolute paths or untrusted local forks into release settings.
- [ ] Have compatible Gradle Wrapper/JDK and test in a clean environment.
- [ ] When disabling substitutions to compare artifacts, only disable on the intended configuration/job.
- [ ] Do not treat a single `BUILD SUCCESSFUL` in composite as proof of full Maven publication parity.

## 25. Key Takeaways

- **Composite builds consist of independent Gradle builds**. `includeBuild` differs from `include`, and `project()` does not cross build boundaries.
- **Auto substitution relies on project `group:name`**, does not automatically read custom GAVs in `maven-publish`, and does not require the consumer version to match `project.version`.
- **When group/name diverge, use explicit mapping** inside `includeBuild { dependencySubstitution { substitute(module("g:a")).using(project(":path")) } }`.
- **JAR filename, archiveBaseName, Maven artifactId, and project.name do not have to be identical values**.
- **Rules do not propagate automatically across all build contexts**, and included builds do not inherit consumer repositories/version catalogs/Gradle properties.
- **Local project substitution does not guarantee equivalence to published artifacts** if publications/variants/POM/capabilities differ from the default configuration.
- **`useGlobalDependencySubstitutionRules=false`** on a dedicated configuration allows checking external binaries without removing the entire composite.
- **`dependencyInsight` + task graph + integration tests** are the toolkit for verifying real substitution.
- **CI needs both source integration tests and Maven publication tests** when releasing artifacts.
- **Plugin resolution is a separate mechanism**: `pluginManagement.includeBuild` for Gradle plugins.

## Official Documentation

- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): `includeBuild`, automatic substitutions via `group:name`, explicit mappings, self-inclusion, disabling substitutions, publication limitations, build-tree paths.
- [Gradle — Dependency Resolution Rules](https://docs.gradle.org/current/userguide/dependency_management.html): `resolutionStrategy.dependencySubstitution` in configurations, module→project and project→module.
- [Gradle — ConfigurableIncludedBuild.dependencySubstitution API](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.initialization/-configurable-included-build/dependency-substitution.html): Kotlin DSL API for included build substitutions.
- [Gradle — Settings.includeBuild API](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.initialization/-settings/include-build.html): included build root directory and configuration action.
- [Gradle — Structuring and Organizing Gradle Projects](https://docs.gradle.org/current/userguide/organizing_build_logic.html): multi-project vs. composite and build logic separation.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): GAV, custom artifactId, POM/Gradle Module Metadata, publications.
- [Gradle — Viewing/Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependency report/`dependencyInsight`.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): Java variants, consumable configurations, and binary API/runtime dependencies.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): included build logic, isolation, buildSrc differences.
