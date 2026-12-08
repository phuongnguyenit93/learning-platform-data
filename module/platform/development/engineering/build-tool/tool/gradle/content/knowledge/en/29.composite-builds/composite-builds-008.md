# Avoiding Inclusion Loops, Coordinate Collisions, and Task Scope Confusion in Gradle Composite Builds

A **Composite Build** lets one Gradle build include other Gradle builds via `includeBuild(...)`, while each build retains its own `settings.gradle.kts`, set of projects, configurations, repositories, and other settings. It is a great technique for co-developing an application and a library **without publishing the library to a Maven repository first**, or for isolating build logic into an independent build.

Three common categories of issues:

1. **Inclusion loops and dependency/task cycles**: the same build included along multiple paths, two builds including each other, or modules/subtasks depending back on themselves. Never equate a “cycle in the inclusion graph” with a “forbidden task dependency cycle.”
2. **Identity collisions**: two included builds sharing the same **build-tree path**, a build path overlapping a project path in the main build, or two projects advertising the same Maven module `group:name`, making substitution unpredictable.
3. **Task scope confusion**: thinking `includeBuild` creates a subproject reachable via `project(":other")`; expecting `./gradlew build` at the composite root to run `build` in **every** included build; or confusing `:app:run` with `:included-build:app:run`.

This lesson belongs to the **Composite build** section of *Build Tool Gradle*. After finishing, you will distinguish root build, included build, subproject, build-tree path, dependency substitution, and task path; run a **Java 17 + Gradle Kotlin DSL** example with an app and library in **two separate builds**; configure `includeBuild` cleanly, control coordinates, diagnose conflicts, understand nested/self-inclusion, and apply a CI checklist.

## 1. Where Do Multi-Project Builds Differ from Composite Builds?

### Multi-Project: One Settings, Multiple Subprojects

~~~text
monolith/
├── settings.gradle.kts
├── app/build.gradle.kts
└── library/build.gradle.kts
~~~

~~~kotlin
// monolith/settings.gradle.kts
rootProject.name = "monolith"
include("app", "library")
~~~

`:app` and `:library` are two projects within **the same Gradle build**. `:app` can declare:

~~~kotlin
dependencies {
    implementation(project(":library"))
}
~~~

Tasks are invoked by project path:

~~~bash
./gradlew :library:build
./gradlew :app:run
~~~

### Composite: Multiple Builds with Separate Settings

~~~text
workspace/
├── settings.gradle.kts
├── app/build.gradle.kts
└── libraries/
    └── number-utils/
        ├── settings.gradle.kts
        ├── build.gradle.kts
        └── src/main/java/...
~~~

Root settings:

~~~kotlin
rootProject.name = "workspace"
include("app")
includeBuild("libraries/number-utils")
~~~

Here:

- `:app` is a **subproject of the main build**.
- `libraries/number-utils` is an **included build**, not a subproject.
- The included build has its own root project, repositories, plugins, properties, and tasks.
- `project(":number-utils")` in a root build script **cannot** find a project from the included build; that is not an internal project path of the main build.
- To consume the library inside the included build, consumers declare external module coordinates such as `implementation("org.demo:number-utils:1.0.0")`; Gradle can automatically **substitute module → local project**.

**First rule:** `include("x")` adds a **subproject**, whereas `includeBuild("x")` adds an **independent build**. The two APIs are not interchangeable just because both point to folders.

## 2. What Types of Paths Exist in a Composite Build?

Distinguish four identifiers:

| Type | Example | What is it for? |
| --- | --- | --- |
| File system location | `libraries/number-utils` | Directory containing `settings.gradle.kts` of the included build |
| Included build name/build path | `number-utils` / `:number-utils` | Build identifier in the **build tree**, usually derived from directory name |
| Project path **inside included build** | `:`, `:core`, `:api` | Targets a project within that build, relative to the included build's root |
| Maven module coordinates | `org.demo:number-utils:1.0.0` | External module name that Gradle can substitute with a local project |

There is also the **task path**:

~~~text
Main build subproject task:
    :app:run

Root task inside an included build named number-utils:
    :number-utils:build

Subproject task inside an included build named number-utils:
    :number-utils:core:test
~~~

In `gradle.includedBuild("number-utils").task(":core:test")`:

- `number-utils` is the **included build name**.
- `:core:test` is the **task path relative to the root of that included build**.
- Together they form build-tree task path `:number-utils:core:test`.

**Do not automatically assume directory `libraries/number-utils` becomes project path `:libraries:number-utils` in the root build**. An included build's default build path comes from the directory name containing the build, not the verbatim relative filesystem path.

## 3. How Does a Composite Build Form from Settings?

Two common ways to add a build:

~~~kotlin
// settings.gradle.kts
includeBuild("../shared-library")
~~~

or:

~~~bash
./gradlew --include-build ../shared-library :app:run
~~~

- `includeBuild` in settings is the **long-term/version-controlled** approach alongside the repo.
- CLI `--include-build` fits **temporary** co-development without modifying settings.
- Relative include paths in settings resolve from the **directory containing the settings file**.
- The target should be the **root directory of a Gradle build**, i.e., having a valid `settings.gradle.kts` or `settings.gradle`.
- Avoid absolute machine-specific paths like `C:\Users\...` or `/home/user/...` in settings because CI and teammates have different paths.

`--include-build` makes the invoked build participate in a composite, enabling automatic dependency substitution per Gradle rules. For **included builds providing plugins** used in `plugins { }`, putting `includeBuild` in the appropriate place in settings is far more reliable than depending solely on the CLI.

## 4. Complete Example: One Main Build and One Included Library Build (Java 17)

This example is minimal yet **complete with sources and Gradle scripts**:

- Main build has `:app`, the `application` plugin, and Java `Main`.
- Included build `number-utils` has Java library `NumberUtils`.
- Consumer declares **Maven-style coordinates** instead of `project(...)`.
- Gradle composite substitutes the dependency with the local project without publishing to Maven Central.
- Runs included build tasks directly from the composite root.
- Includes a root aggregator task to contrast **task dependency** and **dependency substitution**.

### 4.1. File Layout

~~~text
composite-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── app/
│   ├── build.gradle.kts
│   └── src/main/java/demo/app/Main.java
└── libraries/
    └── number-utils/
        ├── settings.gradle.kts
        ├── build.gradle.kts
        └── src/main/java/demo/numbers/NumberUtils.java
~~~

Requirements: a Gradle Wrapper compatible with Java 17 toolchains; JDK 17 installed or toolchain provisioning configured. The project needs no dependencies from Maven Central. Do not write a Gradle Wrapper JAR by hand; if no Wrapper exists yet, generate it using a compatible Gradle installation and commit standard wrapper files.

### 4.2. Root `composite-demo/settings.gradle.kts`

~~~kotlin
rootProject.name = "composite-demo"

// A subproject inside the main build.
include("app")

// ANOTHER Gradle build with its own settings.
includeBuild("libraries/number-utils")
~~~

In this directory tree, `libraries/number-utils` actually exists with its own settings. The default included build name is `number-utils`, which does not collide with main build `composite-demo` or root subproject `app`.

### 4.3. Root `composite-demo/build.gradle.kts`

~~~kotlin
// Aggregator task existing ONLY in the main build root.
tasks.register("checkIncludedLibrary") {
    dependsOn(gradle.includedBuild("number-utils").task(":check"))
}
~~~

This is the complete root build script for the demo. It registers a root task requesting `check` from the root project inside the included build. This differs from `:app` declaring a library dependency.

**`gradle.includedBuild("number-utils")` returns an IncludedBuild**, not a `Project`. `task(":check")` creates a task reference to the included build's task, avoiding `project(":number-utils").tasks...`.

Even if you omit root `build.gradle.kts` completely, the composite still includes the library and runs the app. The root aggregator is optional to demonstrate invoking tasks across build boundaries.

### 4.4. Included `libraries/number-utils/settings.gradle.kts`

~~~kotlin
rootProject.name = "number-utils"
~~~

The included build's root project name becomes the **project name** combined with `group` for default substitution coordinates. Do not add `includeBuild("../..")` pointing back to the main build; the demo needs no cyclic inclusion.

### 4.5. Included `libraries/number-utils/build.gradle.kts`

~~~kotlin
plugins {
    id("java-library")
}

group = "org.demo"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

This is the complete file. The `java-library` plugin supplies the JAR/component, and `group` plus project name yield **`org.demo:number-utils`** for automatic substitution. `version` sets the local library's module version, yet **it is not a requested-version check key** for composite substitution.

### 4.6. Included Java Source

`libraries/number-utils/src/main/java/demo/numbers/NumberUtils.java`:

~~~java
package demo.numbers;

public final class NumberUtils {
    private NumberUtils() {
    }

    public static int answer() {
        return 42;
    }
}
~~~

Java 17 needs no external dependencies to compile. `answer()` always returns `42`, making stdout in the lesson deterministic.

### 4.7. Main `app/build.gradle.kts`

~~~kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // External module notation, not project(":number-utils").
    // The composite root substitutes it with the project in the included build.
    implementation("org.demo:number-utils:1.0.0")
}

application {
    mainClass.set("demo.app.Main")
}
~~~

The consumer **needs no Maven repository** because the dependency has a local provider in the composite and no external transitive dependencies. If you remove `includeBuild("libraries/number-utils")` from root settings while keeping this dependency, Gradle will need a repository providing that GAV (otherwise resolution fails). That is a **change in dependency resolution source**, not Java source code.

### 4.8. Main `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.numbers.NumberUtils;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Answer: " + NumberUtils.answer());
    }
}
~~~

### 4.9. Commands and Output

Linux/macOS, from `composite-demo` root:

~~~bash
./gradlew :app:run --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --quiet
~~~

**Stdout printed by Java Main**:

~~~text
Answer: 42
~~~

Gradle may print extra logs alongside Java stdout depending on environment/flags. How Gradle processes this:

1. Root settings includes project `app` and build `number-utils`.
2. Consumer declared `org.demo:number-utils:1.0.0`.
3. Included build has root project `group=org.demo`, `name=number-utils`.
4. Auto substitution turns the external module request into a project dependency on the included build.
5. Included library tasks compile/package outputs required for consumer compilation/runtime.
6. Java app runs and prints `Answer: 42`.

If `NumberUtils.answer()` changes from 42 to 43, re-running from the composite root consumes the modified **local source** without waiting for a new JAR publish.

### 4.10. Running Tasks Directly in the Included Build

~~~bash
./gradlew :number-utils:build
./gradlew :number-utils:check
./gradlew checkIncludedLibrary
~~~

These three commands mean different things:

- `:number-utils:build`: runs lifecycle `build` on the root project inside included build `number-utils`.
- `:number-utils:check`: runs `check` on the root project inside the included build.
- `checkIncludedLibrary`: runs the root aggregator we created, which depends on included `:check`.

`:number-utils:build` **is not** task `:app:build` and does not belong to a `:number-utils` subproject in the main build. If an included build had subproject `:core`, the build-tree task path would be `:number-utils:core:build`.

### 4.11. Verifying Substitution

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencyInsight \
    --configuration runtimeClasspath \
    --dependency number-utils
~~~

On Windows PowerShell, run each command on one line without Bash `\` line continuation.

Expect the dependency report to show GAV `org.demo:number-utils:1.0.0` **substituted by the project** of the included build. Exact wording may include `by composite build`, `project :number-utils`, or other notation depending on Gradle version/report format. **Do not compare the entire report byte-for-byte.**

To preview the task graph:

~~~bash
./gradlew :app:run --dry-run
~~~

`--dry-run` **does not compile or run Java**, yet lets you inspect selected tasks, including included build tasks needed to produce artifacts.

## 5. “Inclusion Loops” and “Dependency Cycles” Are Not the Same Thing

This is the most important section of the lesson. Three distinct graphs exist:

| Graph | Nodes/Edges | Example |
| --- | --- | --- |
| **Inclusion graph** | Build A includes Build B | `A/settings.gradle.kts` calls `includeBuild("../B")` |
| **Dependency graph** | Module/project A needs module B | `implementation("org.demo:b:1.0")` |
| **Task execution graph** | Task A must run after task B due to dependency | `:app:compileJava` needs artifact produced by `:lib:jar` |

They **are related**, yet must not be conflated.

### 5.1. Inclusion Loop A → B → A: Is It Automatically a Task Cycle?

No. According to the Gradle Tooling API, the inclusion graph **can contain cycles**, and Gradle has a documented **self-inclusion** use case. Therefore, the claim “Gradle always rejects any `includeBuild` pointing back to the current build” is **incorrect**.

However, designing A to include B and B to include A without clear justification still causes problems:

- Hard to tell which build owns substitution definitions.
- Nested includes flatten into one composite build tree.
- Build-tree path/name collisions after flattening.
- Readers mistakenly think B became a subproject of A or vice versa.
- Unintended substitutions during dependency resolution across multiple builds.
- Actual task execution cycles when modules/tasks reference back and forth.

**Architectural recommendation:** in an integrated workspace, have **one aggregator/main settings** include independent builds in one clear direction. Only use cyclic/self-inclusion when you understand the exact mechanics and have tests verifying it.

### 5.2. Redundant Inclusion Example to Avoid

~~~text
workspace/
├── settings.gradle.kts     A includes B
├── B/
│   └── settings.gradle.kts B includes A
└── ...
~~~

Illustrative *anti-recommended* example:

~~~kotlin
// A/settings.gradle.kts
includeBuild("B")
~~~

~~~kotlin
// A/B/settings.gradle.kts
includeBuild("..")
~~~

Do not add this pattern just to make both builds “see” each other. One build does not inherit the other's configurations simply by mutual inclusion. Clearly define **dependency direction**, group/name, and namespaces.

Easier-to-maintain design:

~~~kotlin
// A/settings.gradle.kts
includeBuild("B")
~~~

and inside B, do not include A unless there is an independent, tested, and documented use case.

### 5.3. Dependency Cycles Are a Different Error

Suppose:

~~~text
org.demo:alpha -> requires org.demo:beta
org.demo:beta  -> requires org.demo:alpha
~~~

If composite substitution resolves both to local project components, the compiler/task graph will form a cycle like:

~~~text
:alpha:compileJava
    requires :beta Java output
        requires :beta:compileJava
            requires :alpha Java output
                -> cycle
~~~

That is a **compilation dependency cycle**, and Gradle will report a circular task dependency or dependency resolution failure. The real fix is **breaking the module contract cycle**, not changing include order, raising `--max-workers`, or adding `mustRunAfter`.

Example restructuring:

~~~text
Before:
  :alpha depends on :beta
  :beta depends on :alpha

After:
  :contracts   <- holds only APIs/interfaces/data contracts
  :alpha       -> depends on :contracts
  :beta        -> depends on :contracts
  :app         -> composes :alpha and :beta
~~~

When two components must call each other at runtime, use interfaces/ports + dependency inversion or event callbacks. What matters is that module compile dependencies form a **DAG** rather than a cycle.

### 5.4. Task Cycles Are Not Fixed by `--dry-run`

`--dry-run` still requires Gradle to construct the task graph. If the graph has a cycle, dry-run does not bypass cycle detection; it only skips executing task actions. Do not use `-x task` as a long-term architectural fix: it hides important tasks without eliminating the underlying dependency cycle.

## 6. Special Case: `includeBuild(".")` Is Valid Self-Inclusion

Gradle documentation notes that the **main build does not register module substitutions for its own projects by default** in the same way included builds do. When other builds need to see the main build as a module provider based on `group:name`, a supported technique exists:

~~~kotlin
// Main build settings.gradle.kts, illustrative example.
includeBuild(".")
~~~

This is **intentional self-inclusion**, not an accidental task cycle. It **does not** mean you should add `includeBuild(".")` to every composite build, nor does it turn projects into new subprojects.

The distinction:

- `includeBuild(".")`: special technique to register the main build for module-identity dependency substitution.
- `A includes B, B includes A`: multi-build inclusion topology prone to coupling or namespace collisions if unmanaged.
- `A depends on B, B depends on A`: **dependency/task cycle** that causes real failures.

Use self-inclusion only with a clear module substitution requirement and verify behavior with your project's Gradle Wrapper version. Do not treat “including back to itself” as universally invalid, yet do not turn it into an unconditional habit.

## 7. Nested Composites Are Flattened: A → B → C Does Not Create Infinite “Subbuild Namespaces”

Suppose:

~~~text
aggregator A
   includes B
      B includes C
~~~

Modern Gradle **flattens** nested composite structures: C joins the same build tree alongside B and A. There is no `:B:C:task` path solely because C was included by B.

Typically, when included builds are named `B` and `C`:

~~~text
:B:build
:C:build
~~~

rather than:

~~~text
:B:C:build  (does not automatically arise from include nesting)
~~~

This is an **illustrative model**; exact task paths depend on build names, project paths, and actual root/subproject tasks. `:B:C:build` only makes sense if **inside build B** there is genuinely a subproject `:C`, not because B includes build C.

**Consequence:** if A includes B, B includes C, and A also includes C along another path, treat it as a **build-tree topology requiring uniqueness checks**, rather than assuming C is a “private child” of B in an isolated namespace.

### About Build-Name Uniqueness

Every included build must have a **unique build path** across the entire build tree. Build paths must also not collide with any **project path** in the main build. If directory names/paths collide, use:

~~~kotlin
includeBuild("libs/core") {
    name = "core-lib-build"
}
~~~

Setting `core-lib-build` here changes the **build identity/path** of the included build inside the composite; it **does not change Maven `group:name`** of the project or fix consumer dependencies.

## 8. Build-Tree Path Collisions: Same Directory Name Despite Different Contents

Example:

~~~text
workspace/
├── settings.gradle.kts
├── libraries-v1/
│   └── utils/settings.gradle.kts
└── libraries-v2/
    └── utils/settings.gradle.kts
~~~

Settings:

~~~kotlin
rootProject.name = "workspace"

includeBuild("libraries-v1/utils")
includeBuild("libraries-v2/utils")
~~~

Each included build defaults to a build path derived from directory name `utils`. Sharing the **same build path `:utils`**, Gradle reports a namespace collision. Two different folders **do not guarantee different build-tree path names**.

Fixing the **build path collision**:

~~~kotlin
rootProject.name = "workspace"

includeBuild("libraries-v1/utils") {
    name = "utils-v1-build"
}

includeBuild("libraries-v2/utils") {
    name = "utils-v2-build"
}
~~~

Now the corresponding task paths become:

~~~text
:utils-v1-build:build
:utils-v2-build:build
~~~

**However**, this only fixes the **build-tree path collision**. If both included builds expose **the exact same Maven coordinates** `org.demo:utils`, auto substitution will still be ambiguous/conflicting over module identity. **Changing `name` of an included build does not change `project.name` or `project.group`.**

### Colliding with a Main Build Subproject Path

Main settings:

~~~kotlin
include("tools")
includeBuild("external/tools")
~~~

This creates both project path `:tools` and included build path `:tools`. That is a **namespace overlap**, not solved by adding a project dependency. Fix:

~~~kotlin
include("tools")
includeBuild("external/tools") {
    name = "external-tools-build"
}
~~~

Give included builds names distinct from root project/subproject paths across the entire build tree.

## 9. Duplicate `group:name` Coordinates: A Different Collision from Build-Tree Paths

Automatic substitution in composites is keyed by **`project.group` and `project.name`**, without requiring `project.version` to equal the consumer's requested version.

Example:

~~~text
Included build A:
    project.group = "org.demo"
    project.name  = "string-kit"
    project.version = "1.1.0"

Included build B:
    project.group = "org.demo"
    project.name  = "string-kit"
    project.version = "2.0.0"

Consumer:
    implementation("org.demo:string-kit:1.5.0")
~~~

Both builds can have different build-tree paths while both claiming **`org.demo:string-kit`**. This is a **module identity collision for substitution**, not a build path collision.

Consequence: the resolver has no unique provider representing “which local source is `string-kit`”; exact behavior can be a conflict/error or unintended selection depending on topology/rules/Gradle version. **Never rely on include order to pick a local provider.** Risk is especially high if one is the production library and the other is only a prototype.

Safe practices:

1. **Have at most one local provider per Maven module identity** in an active composite, unless you intentionally build and test a custom resolution policy.
2. If they are truly two **different modules**, assign distinct groups/names or rename `rootProject.name`/`project.name` properly.
3. If they are two versions of **the same library**, include only one checkout per invocation; do not treat `project.version` as an auto-substitution selector between two builds sharing group/name.
4. If the publisher's artifactId differs from project.name, add matching **explicit dependency substitution** (section 11) rather than arbitrarily renaming build paths.
5. Always run `dependencyInsight` to see which project actually substituted the dependency.

### Can the GAV Version Select Local Checkout A vs. B?

**No** under default auto-substitution matching. Gradle docs describe the key as `group:name`. Thus `implementation("org.demo:string-kit:1.1.0")` **does not promise** Gradle picks the checkout with `version="1.1.0"` if multiple providers are included. To compare a released version against local source, manage a single provider or disable substitution on the test configuration.

## 10. Forgetting `group` Causes Failed Substitution

A new project has:

~~~kotlin
plugins {
    id("java-library")
}
~~~

but omits `group`. Gradle's default group may be `unspecified` or something other than the desired module group; Gradle docs illustrate the default group as `undefined` in an example. What matters **is not the exact default string**, but **never expecting a library to supply `org.demo:number-utils` without configuring an explicit group**.

In the included build:

~~~kotlin
group = "org.demo"
version = "1.0.0"
~~~

and in settings:

~~~kotlin
rootProject.name = "number-utils"
~~~

enable auto substitution to map `org.demo:number-utils`.

When including a **multi-project build**, every subproject has its own `project.group` and `project.name`. Inspect each project: setting `group` on the root does not automatically set every subproject's group depending on script layout. Never assume one `group = "org.demo"` at the root guarantees uniform groups across all subprojects in every setup.

## 11. Published `artifactId` Differs from `project.name`: Explicit Substitution

Suppose an included build has:

~~~kotlin
// Included build settings.gradle.kts
rootProject.name = "legacy-utility"
~~~

~~~kotlin
// Included build build.gradle.kts
plugins {
    id("java-library")
    id("maven-publish")
}

group = "org.sample"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            artifactId = "number-utils"
            from(components["java"])
        }
    }
}
~~~

When published, Maven coordinates are `org.sample:number-utils:1.0.0`, yet **default composite substitution** based on project `group:name` looks for `org.sample:legacy-utility`. Therefore, consumer dependency `org.sample:number-utils:1.0.0` will not be substituted automatically.

Fix in the **including build's settings**:

~~~kotlin
// Main settings.gradle.kts (illustrative snippet).
includeBuild("../legacy-utility") {
    dependencySubstitution {
        substitute(module("org.sample:number-utils"))
            .using(project(":"))
    }
}
~~~

`project(":")` **here refers to the root project of the included build whose substitution is being configured**, not the main build's root project. If the library lives in subproject `:api` of the included build, use `project(":api")`.

**Never write `project(":legacy-utility")` in the consumer build script** treating it as a project dependency: an included build is not a subproject of the main build.

### Why Might Explicit Substitution Behave Differently from the Published Module?

Composite project substitution replaces an external module with the local project's **default/outgoing component model**. If the Maven publication is heavily customized—altered POM dependencies, multiple publications, custom classifiers, feature variants present only in published metadata—the local project variant may differ from the real published artifact. Gradle docs highlight this limitation. Always test the consumer against **real published artifacts** in CI/release, not just via composite mode.

## 12. Substitution Rules Do Not Propagate Across Every Build Boundary

Suppose A includes B with:

~~~kotlin
// A/settings.gradle.kts
includeBuild("../B") {
    dependencySubstitution {
        substitute(module("org.demo:shared"))
            .using(project(":"))
    }
}
~~~

That explicit rule is scoped to the build where it is declared. Per Gradle docs, **substitutions are not “transitive” across builds** in the sense of carrying explicit mappings into B as a global configuration when B runs standalone.

As a result:

- When running from A, resolution can select local project B per A's mapping.
- When running `./gradlew` **inside B's directory alone**, B has no knowledge of the rule declared in A.
- When another build C includes B, C needs its own settings/selection context or matching `group:name` auto mapping.

**Preferred solution:** align `project.group` + `project.name` with published module coordinates so auto substitution works naturally, minimizing divergent explicit overrides across roots. Declare explicit rules in an aggregator only when truly needed and test each invocation context.

## 13. Keeping Published Binaries Alongside Local Source Without Mixing Them

At the composite root, dependency `org.demo:number-utils:1.0.0` is substituted with the local project by default, even if a Maven repository also holds an artifact with those coordinates. To **compare the published JAR against local source**, disable global composite substitution on the configuration used to resolve the published binary:

~~~kotlin
// Optional snippet inside a project with the Java plugin.
// Not applicable to demos lacking a published remote repository.
val publishedRuntimeClasspath =
    configurations.create("publishedRuntimeClasspath") {
        isCanBeConsumed = false
        isCanBeResolved = true

        extendsFrom(configurations.runtimeClasspath.get())

        resolutionStrategy.useGlobalDependencySubstitutionRules = false

        attributes {
            attribute(
                Usage.USAGE_ATTRIBUTE,
                objects.named(Usage.JAVA_RUNTIME)
            )
        }
    }
~~~

This snippet requires importing Gradle API `Usage`:

~~~kotlin
import org.gradle.api.attributes.Usage
~~~

And the **consumer must have a real repository containing the published artifact**. `useGlobalDependencySubstitutionRules=false` only alters resolution rules for this configuration; **it does not create artifacts in a Maven repository**, nor should it be applied unconditionally to the application's entire `runtimeClasspath` while co-developing local code.

Note: custom configurations may require additional attributes depending on use case, and may not replicate every aspect of `runtimeClasspath`. Verify via `dependencyInsight` and artifact inspection.

## 14. Task Scope: Does `./gradlew build` Run All Included Builds?

**Not by default**. In a multi-project build, unqualified task selector `build` at the root matches `build` tasks across root/subprojects of the main build. However, **included builds are separate builds**, not subprojects created by `includeBuild`.

When running:

~~~bash
./gradlew build
~~~

Gradle executes tasks in the included library **only if a main-build task needs a dependency artifact from it**. There is no rule that “all `build` tasks across all included builds will run.” If you need to check/test all included builds, invoke them explicitly or create a root aggregator.

For example:

~~~bash
./gradlew :number-utils:build
./gradlew :app:build
~~~

Each targets a different task. Meanwhile:

~~~bash
./gradlew :app:run
~~~

runs the Java app and only the included-build tasks **required for the dependency artifact**, without automatically running `:number-utils:check` or unit tests of the included library just because it was included.

### Root Aggregator Task

In the composite root:

~~~kotlin
tasks.register("verifyWholeWorkspace") {
    dependsOn(
        gradle.includedBuild("number-utils").task(":check"),
        ":app:check"
    )
}
~~~

This is an **additive/alternative snippet** for the demo's root build script. `:app:check` belongs to the main build; `gradle.includedBuild("number-utils").task(":check")` belongs to the included build.

~~~bash
./gradlew verifyWholeWorkspace
~~~

explicitly expresses verifying **both app and included library** in one task. Do not assume `check` at the composite root does this without explicit wiring.

## 15. CLI Tasks: Included Builds and Subprojects Are Invoked Differently

| Intent | Invocation |
| --- | --- |
| Run main build `:app:run` | `./gradlew :app:run` |
| Run root project `build` of included build number-utils | `./gradlew :number-utils:build` |
| Run `:core:test` inside included build number-utils (if it has subproject core) | `./gradlew :number-utils:core:test` |
| Run root aggregator invoking included task | `./gradlew checkIncludedLibrary` |
| Run included build alone from its directory | `cd libraries/number-utils`, then `./gradlew build` if it has its own Wrapper, or use a compatible Gradle installation |
| Temporarily include a build via CLI | `./gradlew --include-build ../library :app:run` if paths/contexts fit |

**Task paths with a leading `:` typically address from the build-tree root**. With multiple builds, fully qualified paths prevent task-name ambiguity.

### Task Reference API

~~~kotlin
tasks.register("allIncludedChecks") {
    dependsOn(
        gradle.includedBuild("number-utils").task(":check")
    )
}
~~~

`gradle.includedBuild("number-utils")` requires the exact active **included build name**. If settings changed to:

~~~kotlin
includeBuild("libraries/number-utils") {
    name = "local-number-utils"
}
~~~

then the matching API reference is:

~~~kotlin
gradle.includedBuild("local-number-utils").task(":check")
~~~

**Changing the build name changes build-tree task paths and IncludedBuild lookups**, without changing Maven module identity.

## 16. `project(":included:subproject")` Cannot Reach Included Projects

A common mistake:

~~~kotlin
// In the main build:
dependencies {
    implementation(project(":number-utils"))
}
~~~

If `number-utils` is an **included build** rather than a main subproject, Gradle reports `UnknownProjectException` or project path not found. It is not that Gradle failed to “see the folder”; it is the **wrong type of reference**.

Right way:

~~~kotlin
dependencies {
    implementation("org.demo:number-utils:1.0.0")
}
~~~

with included library `group="org.demo"`, `rootProject.name="number-utils"`, and proper includeBuild. Gradle automatically converts it into a local project dependency during resolution when GAV matches.

A **task** can be referenced via `gradle.includedBuild(...).task(...)`. A **module dependency** requires `group:name:version` notation or explicit substitution policy. The two reference types do not substitute for one another.

## 17. Build Tree Uniqueness vs. Coordinate Uniqueness: Two Completely Different Axes

| Scenario | Conflict Type | Fix With |
| --- | --- | --- |
| Two included builds share build path `:utils` | **Build-tree path collision** | `includeBuild(path) { name="..." }` |
| Included build path `:tools` overlaps main subproject `:tools` | **Namespace overlap** | Rename included build path or project path |
| Two projects in two builds share `org.demo:utils` | **Module substitution identity collision** | Unique group/name or include only one provider |
| Consumer GAV `org.demo:utils`, included project group `unspecified` | **Mismatched coordinates** | Set proper group/name or explicit substitution |
| Published artifactId differs from project name | **Published vs. local identity mismatch** | Explicit `dependencySubstitution` |
| Task `:utils:build` targets wrong project due to scope confusion | **Task path ambiguity** | Use fully qualified build-tree path; inspect projects/tasks |
| A depends on B, B depends on A | **Module/task dependency cycle** | Break cycle via shared contracts or dependency inversion |
| A includes B, B includes A | **Cyclic/hard-to-manage inclusion topology** | Centralize includes in an aggregator; do not claim it's always banned |

**Never apply one fix blindly to all naming errors.** Changing `includeBuild { name = ... }` fixes build path collisions, yet **does not fix `group:name`**. Changing Maven publication `artifactId` fixes release identity, yet **does not change the auto substitution key**. Replacing `project(":x")` with `implementation("g:x:v")` crosses the build boundary properly, yet still requires valid provider coordinates.

## 18. Inspecting Project/Group/Name in an Included Build

Run at the composite root:

~~~bash
./gradlew projects
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencyInsight --configuration runtimeClasspath --dependency number-utils
./gradlew :number-utils:tasks --all
~~~

To inspect the included root's group/name metadata, you can add a diagnostic task **inside the included build**:

~~~kotlin
// Snippet placed inside libraries/number-utils/build.gradle.kts.
tasks.register("showModuleIdentity") {
    val moduleGroup = project.group.toString()
    val moduleName = project.name
    val moduleVersion = project.version.toString()

    doLast {
        println(
            "module=" + moduleGroup + ":" +
            moduleName + ":" + moduleVersion
        )
    }
}
~~~

After adding the snippet:

~~~bash
./gradlew :number-utils:showModuleIdentity --quiet
~~~

Demo stdout:

~~~text
module=org.demo:number-utils:1.0.0
~~~

This snippet **captures identity values at configuration time**, passing only captured primitive strings into `doLast`. This is an optional diagnostic task, not needed to run the main demo. With strict Configuration Cache, avoid reading the `project` model inside task actions; capturing values into strings before the action demonstrates a safer pattern.

From `:app`, `dependencyInsight` checks the **selected component** (local project vs. external module) far better than looking at JAR filenames in `build/libs`.

## 19. Do Not Mix Repositories, Properties, and Settings Across Builds

Each included build is **configuration-isolated**. Therefore:

- `repositories { ... }` in the main build does not automatically appear in included builds.
- Root `pluginManagement.repositories` does not act as a global block for all included builds.
- `libs.versions.toml` of the main build does not automatically apply to included builds.
- User-defined Gradle properties in root `gradle.properties` are not automatically present in included build settings, per Gradle docs.
- CLI `-Pname=value` and system properties have separate invocation propagation mechanisms; do not confuse them with build-local properties files.
- Gradle runtime properties like `org.gradle.configuration-cache` follow separate rules, generally read from the root build for the whole invocation.

**Including is not merging settings.** When an included library runs standalone, it needs its own plugins/repositories/toolchains to build itself. If a build only works when included by a root providing global configuration, it is not truly independent as composites intend.

### Sensible Ways to Share Build Logic

An included build `build-logic` often houses **convention plugins** applying code style, Java toolchains, repository policies, etc. When plugins are needed in `plugins { }`, Gradle supports including the plugin build via `pluginManagement { includeBuild(...) }` for that use case.

For example:

~~~kotlin
// Main build settings.gradle.kts:
pluginManagement {
    includeBuild("build-logic")
}

plugins {
    // Settings plugin if provided by build-logic, depending on project.
}
~~~

This fragment only shows where to include the plugin build; lacking plugin implementations, it is not a standalone runnable demo. Never repeat `includeBuild("build-logic")` inside `build-logic/settings.gradle.kts` trying to make the plugin build see itself.

## 20. Plugin Build Inclusion and Library Build Inclusion Have Different Purposes

Two scenarios:

1. **Local library co-development:** `includeBuild("../number-utils")` in main settings, consumer uses `implementation("org.demo:number-utils:1.0.0")` and Gradle module substitution.
2. **Local Gradle plugin resolution:** `pluginManagement { includeBuild("build-logic") }` for plugin IDs defined in the included plugin build.

When a plugin is applied in the **settings file itself**, including the plugin build inside `pluginManagement` before `plugins` is the standard approach. Passing `--include-build` on the CLI for an unpublished plugin does not always work reliably with modern `plugins { }` syntax.

**Avoid plugin dependency cycles:** a build logic plugin must not require another plugin whose own build depends back on the original build logic. That is a **bootstrap/dependency cycle**, distinct from root settings accidentally including a folder twice. Break it using a small foundational build-logic layer, a published bootstrap plugin version, or extracting shared interfaces into an uncoupled module.

## 21. Parallel Gradle Invocations Using the Same Included Directory

Gradle docs note a limitation: **multiple composite builds running in separate Gradle invocations while including the same build directory can conflict**, because there is no guarantee of shared project locks across separate invocations of a shared included build.

Example parallel CI runs:

~~~text
Job A: workspace-A/settings.gradle.kts includeBuild("../shared-number-utils")
Job B: workspace-B/settings.gradle.kts includeBuild("../shared-number-utils")
~~~

If both jobs share the **exact same filesystem checkout** of `shared-number-utils` and its `build/` output directory, one can delete/overwrite outputs while the other is compiling. `--parallel` inside one Gradle invocation **does not** solve cross-invocation synchronization.

Strategies:

- Give each CI job its **own checkout/work directory**.
- Never let multiple invocations run `clean`/`build` concurrently against the same included build directory.
- If forced to share one checkout, enforce CI/orchestration-level serialization/locking.
- Distinguish Gradle Build Cache (sharing precomputed cached artifacts safely) from multiple jobs concurrently writing directly to **the same build output directory**; those are two different problems.

## 22. How to Investigate a Real “Circular Dependency” Error

Reported error may look like:

~~~text
Circular dependency between the following tasks:
    :alpha:compileJava
    ...
    :beta:compileJava
    ...
~~~

This is an **illustrative template**, not output from a full demo. When encountered, trace from the task graph back to the dependency graph:

1. Identify the **first repeated task** in the cycle report.
2. Identify which **build** each task belongs to from its qualified path.
3. Determine which dependency pulls the other build/project's output into compile/runtime.
4. Use `dependencies` and `dependencyInsight` on the resolved configuration.
5. Check auto substitution: which modules were replaced by local projects?
6. If two builds include each other, **do not assume the include loop itself is the culprit**; inspect the actual module/task edges forming the cycle.
7. Fix dependency direction/API contracts; never use `mustRunAfter` in place of `dependsOn` when task B supplies mandatory inputs to A.
8. Re-run the smallest failing task and then the composite root integration test.

A dependency cycle usually requires **extracting interfaces/contracts**, introducing service boundaries, or fixing layer architecture. Renaming an included build path only changes task path names without breaking bytecode compilation cycles.

## 23. How to Investigate a Naming Collision Error

If Gradle reports an included build/path collision:

~~~text
Two included builds named utils
or included build :tools collides with project path :tools
~~~

These are **illustrative situations**, not exact error message wording. Process:

1. List all `includeBuild(...)` calls across **participating settings files** (read the actual project sources).
2. Note default build paths from **directory names**, not full relative paths.
3. Note main build project paths from `include(...)`.
4. Compare all build-tree paths after accounting for nested includes (since they flatten).
5. Assign unique included build names via `includeBuild(path) { name = "..." }` where appropriate.
6. Run `./gradlew projects` or qualified `help` tasks to verify clear identities.
7. Then **separately check `group:name`** so you do not confuse a build path fix with a module substitution fix.

If dependency substitution selects the wrong provider:

1. Run `:app:dependencyInsight` to confirm the actually selected component.
2. Check `group`/`name` of all projects across included builds.
3. Are there duplicate `group:name` claims? If so, include only the desired provider.
4. Does a Maven published artifactId differ from `project.name`? If so, add explicit substitution mapping.
5. Do you actually need the published binary instead of local source? Disable composite substitution for the **target comparison configuration** rather than blindly tearing down builds.

## 24. CLI Task Name Selectors: Do Not Infer Scope from Bare Names

In a multi-project build, running:

~~~bash
./gradlew test
~~~

from root can select `test` tasks in matching subprojects within the **main build hierarchy**. However, included builds **do not become root subprojects** of the main build. Therefore, never assume bare `test` automatically runs tests across all included builds.

To target explicitly:

~~~bash
./gradlew :app:test
./gradlew :number-utils:test
~~~

Or:

~~~bash
./gradlew :number-utils:check
~~~

If an included build has root project `number-utils` and subproject `:math`:

~~~bash
./gradlew :number-utils:math:test
~~~

**Do not rely on shorthand/abbreviations** in CI, as adding new tasks/builds later can make them ambiguous. Use fully qualified build-tree task paths so logs and release pipelines stay clear.

### When the Root Has No `build` Task

In the demo, root `build.gradle.kts` only registers `checkIncludedLibrary`; it does not apply the Java plugin at root. Calling bare `./gradlew build` may run `build` on `:app` in the main build via task selector, yet there is no root `:build` unless root applies a plugin registering that lifecycle task. Never falsely assume root `:build` always exists.

## 25. When Dependency Substitution Changes the Effective Version Used

Suppose the consumer has:

~~~kotlin
dependencies {
    implementation("org.demo:number-utils:9.9.9")
}
~~~

Included local library:

~~~kotlin
group = "org.demo"
version = "1.0.0"
~~~

**Default composite substitution** matches by `group:name`, without comparing versions as a constraint on selecting local checkouts. Thus the local project can be selected **even when the consumer requests a vastly different version**.

This helps when testing an unpublished fix, yet is dangerous if release CI needs to test an exact published artifact version. Controls:

- Separate **co-development composite tests** from **published artifact compatibility tests**.
- Use dependency reports to spot substitutions.
- For published smoke tests, run a build **without including** the local provider or disable substitution on the test configuration.
- When pinning published versions, use dependency locking/verification per project policy and test against a real registry.
- Never report “verified external version 9.9.9” when the build actually resolved local version 1.0.0.

## 26. Using `--include-build` Temporarily Without Creating Unnecessary Inclusion Loops

When the main repository does not want to commit a long-term include relationship:

~~~bash
./gradlew --include-build ../number-utils :app:run
~~~

This works when `../number-utils` is a valid Gradle build checkout and the main build declares matching GAV dependencies. It avoids touching main settings for a quick experiment.

Keep in mind:

- If main settings **already includes that build**, `--include-build` is redundant.
- CLI inclusion does not fix group/name mismatches.
- If two local checkouts share coordinates, never include both just to “try versions.”
- For plugin resolution via modern `plugins { }`, prefer proper settings/pluginManagement inclusion.
- In CI, use explicit settings topology rather than ad-hoc CLI flags that hurt reproducibility.

## 27. Antipatterns to Recognize

| Antipattern | Why Wrong or Risky | Replace With |
| --- | --- | --- |
| `include("number-utils")` when intending to include an independent Gradle build | Mixes a subproject with a build having separate settings | `includeBuild("libraries/number-utils")` |
| `project(":number-utils")` from app to reference an included library | Included build is outside main build's project hierarchy | `implementation("group:name:version")` + substitution |
| `implementation("group:name:version")` while forgetting group/name in included build | Auto substitution fails to match | Set `group` and `rootProject.name`/`project.name` or explicit mapping |
| Two included builds sharing directory name `utils` | Build-tree path conflict | Assign unique `includeBuild { name = ... }` |
| Renaming build path thinking it fixes duplicate GAV | Two separate namespaces | Set unique group/name or include only one provider |
| A includes B and B includes A unconditionally | Hard-to-manage topology, prone to collisions/implicit substitution | Aggregator root including builds in clear direction |
| Treating every inclusion cycle as a task cycle | Incorrect Gradle semantics; self-include is supported | Inspect graphs separately; read task cycle report |
| Running `./gradlew build` expecting all included builds to `build` | Root task selector does not traverse all builds | Explicit qualified tasks or aggregator |
| Treating `:app:run` and `:included:app:run` as identical | Tasks belong to different builds | Fully qualified build-tree paths |
| `dependsOn(project(":included").tasks...)` | Improper cross-build Project access | `gradle.includedBuild("...").task(":...")` |
| Creating a circular task dependency across included builds | Task graph has no valid topological order | Break architecture/API contract cycle |
| Using `mustRunAfter` to “fix” a data dependency cycle | Ordering rule does not supply data or pull tasks | Keep true dependencies and refactor |
| Assuming root `gradle.properties` merges into included builds | Included build properties/configs are isolated | CLI properties, environment, or convention plugins |
| Testing published artifact while composite substitution is still active | Actually running against local project | Disable substitution on test config or build |
| Two CI jobs writing to the same included build output | Race across Gradle invocations | Isolated workspaces or CI-level locking |

## 28. Self-Check Exercises

**Q1.** How do `include("lib")` and `includeBuild("lib")` differ?

**A:** `include` adds a subproject into the project hierarchy **of the same build**; `includeBuild` adds a **separate build** with independent settings and projects.

**Q2.** An included build has group `org.demo` and rootProject.name `number-utils`. Which notation should the app use?

**A:** `implementation("org.demo:number-utils:1.0.0")` or the contract-appropriate version. Never use `project(":number-utils")` if it is not a main subproject.

**Q3.** Consumer requests version 2.0, local included build has version 1.0. Does auto substitution require equal versions?

**A:** No under default `group:name` matching. Inspect dependency reports to avoid thinking published 2.0 was downloaded.

**Q4.** Two included builds end with directory name `utils` under different paths; why is that still dangerous?

**A:** Default included build paths derive from directory names, so both can become `:utils` and cause a build-tree path collision. Assign unique included build names.

**Q5.** Does `includeBuild("...") { name="utils-v2" }` solve having two libraries both claiming `org.demo:utils`?

**A:** No. Renaming the build path does not change Maven `group:name`. Resolve provider identity/substitution separately.

**Q6.** If A includes B and B includes A, does Gradle always report a task cycle?

**A:** No. Inclusion graphs and task dependency graphs differ, and Gradle supports certain cyclic/self-inclusion cases. Only true dependency/task cycles require refactoring edges.

**Q7.** Is `includeBuild(".")` always wrong?

**A:** No. Gradle documents self-inclusion so the main build can participate in substitution. Use it only with a clear purpose.

**Q8.** A includes B, B includes C. Is C's task invoked via `:B:C:build` or `:C:build`?

**A:** Nested composites are flattened; if C is a **separate included build named C**, the build-tree path is typically `:C:build`. `:B:C:build` only applies if B actually has subproject `:C`.

**Q9.** Does `./gradlew build` automatically build/test all included builds?

**A:** No. Included build tasks run when dependencies need them or when explicitly invoked via qualified paths/aggregators.

**Q10.** Which syntax creates a task dependency on `:check` of included build `number-utils`?

**A:** `dependsOn(gradle.includedBuild("number-utils").task(":check"))` on a main-build task.

**Q11.** Why does `project(":number-utils")` from the main build not reach the root project of an included build?

**A:** Each build has an independent project hierarchy. An included build is not a root subproject; use external coordinates for module dependencies or IncludedBuild task references for task dependencies.

**Q12.** When published artifactId differs from `project.name`, does auto substitution infer the artifactId?

**A:** Not by default. Use `includeBuild(path) { dependencySubstitution { substitute(module("g:a")).using(project(":")) } }` pointing to the target project.

**Q13.** Why keep co-development tests and published-binary tests separate?

**A:** Composites can swap a Maven dependency for a local project regardless of version, tricking you into thinking you tested the published artifact when you actually tested local source.

**Q14.** Can two CI jobs including the same filesystem checkout conflict?

**A:** Yes. Gradle docs warn there is no guaranteed shared included-build project lock across invocations. Use isolated workspaces or CI-level locking.

**Q15.** Root settings includes a library via `includeBuild`, while root `build.gradle.kts` has no Java plugin. Is `:build` guaranteed to exist?

**A:** No. The task selector `build` can run subprojects that have that task, but root `:build` only exists if a plugin/task is registered on root.

## 29. Real-World Troubleshooting Workflows

### Case A — Gradle Reports Duplicate Build Path

1. Identify all included build directory names across settings in the composite tree.
2. Compute build-tree paths after flattening nested builds.
3. Compare against main root/subproject paths.
4. Assign unique `includeBuild { name = ... }`.
5. Rerun `projects`/qualified tasks.
6. Afterward inspect `group:name` separately, since fixing build paths does not resolve substitution identity collisions.

### Case B — Local Library Is Not Substituted

1. Verify the included build has valid settings.
2. Check `group` and `project.name`.
3. Compare against consumer GAV.
4. Run `dependencyInsight` to inspect the selected component.
5. If published artifactId differs from project name, add explicit substitution.
6. Verify variant metadata/default component compatibility with the published artifact.

### Case C — Circular Task Dependency

1. Read the task list in the error to pinpoint the exact cycle.
2. Trace dependency edges through Java compile classpaths/task inputs.
3. Check whether composite substitution pulled modules into the graph as expected.
4. Do not blindly blame an `includeBuild` loop.
5. Break the cycle with a common API/contracts module or refactored layer direction.
6. Rerun the specific task, then the integration build.

### Case D — Task Does Not Run as Expected

1. Distinguish whether the task belongs to the main build or an included build.
2. Use fully qualified paths.
3. If multiple included-build checks are needed, create an aggregator using `gradle.includedBuild(...).task(...)`.
4. Use `--dry-run` to inspect the graph, without treating it as proof tests ran.
5. Avoid `--parallel`/`-x` as “fixes” for task selection bugs.

### Case E — CI Picks Up the Wrong Version

1. Run `dependencyInsight` to verify the substitution reason.
2. Check for duplicate local providers.
3. Separate published smoke tests from composite tests.
4. Use a real repository and disable substitution on verification configurations when needed.
5. Lock verified versions/metadata per release policy.

## 30. Pre-Merge Checklist for Composite Build Changes

- [ ] Distinguished `include` subprojects from `includeBuild` independent builds.
- [ ] Every included build has clear settings file / root project identity.
- [ ] No unconditional cyclic includes; topology kept minimal and documented.
- [ ] Inclusion graph not confused with dependency/task graph.
- [ ] Build-tree paths of included builds unique after nested flattening.
- [ ] No included build path collides with a main subproject path.
- [ ] Every local provider has a unique intended `group:name`.
- [ ] Not relying on `version` to choose between two local checkouts sharing group/name.
- [ ] Explicit substitution accurate wherever published artifactId differs from `project.name`.
- [ ] Included builds do not need to read Project models from the main build to work.
- [ ] Main build never references `project(":included")` across build boundaries.
- [ ] CI task paths fully qualified, not assuming bare `build` triggers all included builds.
- [ ] Cross-build task dependencies use `gradle.includedBuild(name).task(path)`.
- [ ] Main and included builds have properly scoped repositories/plugin management/properties.
- [ ] Consumer test verifies auto substitution consumes local source accurately.
- [ ] Published-binary test guards against version illusions from substitution.
- [ ] No concurrent CI jobs writing to the same included build output directory.
- [ ] Using a supported Gradle Wrapper version, verified before upgrading.
- [ ] Ran `dependencies`/`dependencyInsight` on the right configuration.
- [ ] Ran tests of each included build if release policy requires.
- [ ] Not using `mustRunAfter` or `-x` to hide dependency cycles.

## 31. Official Gradle Documentation

- [Gradle — Composite Builds (Included Builds)](https://docs.gradle.org/current/userguide/composite_builds.html): `includeBuild`, nested builds, task paths, substitutions, self-include, uniqueness requirements, limitations, and composite isolation.
- [Gradle — Structuring and Organizing Gradle Projects](https://docs.gradle.org/current/userguide/organizing_gradle_projects.html): distinguishing multi-project and composite builds.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds_intermediate.html): project paths and task selectors.
- [Gradle — Using Resolution Rules](https://docs.gradle.org/current/userguide/dependency_management.html): module/project substitution and dependency graphs.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`.
- [Gradle — Dependency Graph Resolution](https://docs.gradle.org/current/userguide/dependency_graph_resolution.html): dependency graphs, conflicts, artifact selection.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): convention plugin build logic and project structuring.
- [Gradle — IncludedBuild API](https://docs.gradle.org/current/javadoc/org/gradle/api/initialization/IncludedBuild.html): `getName()` and `task(String)`.
- [Gradle Tooling API — GradleBuild.getIncludedBuilds](https://docs.gradle.org/current/javadoc/org/gradle/tooling/model/gradle/GradleBuild.html): inclusion graph can contain cycles; not automatically identical to task cycles.
