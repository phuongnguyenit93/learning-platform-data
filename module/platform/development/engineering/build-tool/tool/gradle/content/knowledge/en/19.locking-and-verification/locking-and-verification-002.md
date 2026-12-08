# Dependency Locking and Configuration Scope to Lock

**Topic:** Gradle Build Tool  
**Knowledge Area:** Locking and Verification

## Learning Objectives

After this lesson, you will be able to:

1. Explain how **dependency locking** pins **the module versions actually resolved**, including transitive dependencies, so subsequent builds do not silently change the dependency graph.
2. Distinguish **declarable configurations** (`implementation`, `testImplementation`), **resolvable configurations** (`compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`), and **variants for consumers**.
3. Choose the locking scope: **selected key configurations** or `lockAllConfigurations()`, understanding that locking in one project does not automatically activate it across all subprojects.
4. Generate `gradle.lockfile` using `--write-locks`, read the file format, and recognize that the command only writes lock state for configurations that are **actually resolved**.
5. Compare `LockMode.DEFAULT`, `LockMode.STRICT`, and `LockMode.LENIENT`, and understand when a build should fail due to missing lock state or unexpected dependency graph changes.
6. Update locks properly using `--update-locks group:name`, understand the limits of selective updates, and review lockfile changes before committing.
7. Run a **Gradle Groovy DSL + Java 17** project, generate locks for `compileClasspath`/`runtimeClasspath`, verify the Java output, and test changing a version to see why locking is valuable.
8. Distinguish version locking from **version catalogs**, **constraints/strictly**, `resolutionStrategy.force`, **build cache**, **dependency verification**, and local JAR usage.
9. Design a sensible locking scope for **multi-project builds, CI, tests, annotation processors, and buildscript/plugin classpaths**, avoiding the misconception that everything is locked just because one lockfile exists.

**Key takeaway up front:** Dependency locking is a policy **per resolvable configuration within each project**, not a single switch guaranteeing every dependency across the entire repository is fixed. A lockfile records **selected module versions**; it does not guarantee artifact bytes, does not automatically download missing libraries, and does not replace compatibility testing.

## 1. Why is dependency locking needed?

A library declared with a **dynamic version**:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.+'
}
~~~

can resolve to the latest available 3.x version according to the repositories, metadata, and Gradle rules at execution time. This week's build might choose one version, and next week's a newer one. The code has not changed, yet the library or dependency graph has, causing:

- **Non-reproducibility:** Developers and CI receive different module versions.
- **Unexpected bugs:** A new version changes behavior/APIs.
- **Harder investigation:** The difference does not appear in the source code Git diff.
- **Unclear coverage:** A transitive version changes even though the direct dependency stays the same.

**Dependency locking** saves the versions chosen during a resolution pass and uses that lock state to validate subsequent resolutions. For graphs/module requirements compatible with the lock state, Gradle continues using the locked version even when a repository has a newer version matching a dynamic selector.

Locking does not require dependencies to use dynamic versions. Even when direct dependencies use fixed versions, **transitive versions, constraints, and the overall graph** can still change; the lockfile is a record of resolved state for review.

### 1.1. How it works

~~~text
build.gradle:
    implementation 'group:module:3.+'
               |
               v
runtimeClasspath / compileClasspath is resolved
               |
       +-------+--------+
       |                |
  No lock yet       Lock exists
       |                |
  --write-locks      Gradle applies locked versions
       |            and checks resolved graph
       v                |
gradle.lockfile     +---+-------------------+
is generated        |                       |
                Matches lock            Mismatches lock
                    |                       |
                  PASS              DEFAULT/STRICT can FAIL
~~~

**Important:** Locking applies to **dependency resolution**; it does not make `compileJava` or `run` tasks "immutable" in every respect. Task outputs, JDK, plugins, environment, repositories, and artifact bytes must also be controlled if a fully reproducible build is desired.

## 2. Which configurations should be locked?

Gradle creates multiple **Configurations** with different roles:

| Role | Examples | Should you actively resolve and lock here? |
|---|---|---|
| **Declarable / dependency scope** | `implementation`, `api`, `compileOnly`, `runtimeOnly`, `testImplementation` | No: these are typically declaration buckets, not the final graph for the compiler/JVM |
| **Resolvable** | `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, `testRuntimeClasspath` | Yes: the graph actually resolved for compiler/test/JVM |
| **Consumable / outgoing** | `apiElements`, `runtimeElements` of `java-library` | Not resolved directly like a consumer classpath; locking acts on the resolved graph |

You can call `activateDependencyLocking()` on a non-resolvable configuration, but it **has no useful lock state**: Gradle documentation confirms only configurations that **can be resolved** get lock state attached.

Therefore, start by identifying which tasks use which classpaths, and lock the appropriate resolvable configurations.

### 2.1. Locking compileClasspath and runtimeClasspath individually

In the `build.gradle` of a project using the Java plugin:

~~~groovy
configurations.named('compileClasspath') {
    resolutionStrategy.activateDependencyLocking()
}

configurations.named('runtimeClasspath') {
    resolutionStrategy.activateDependencyLocking()
}
~~~

Meaning:

- **compileClasspath**: module versions used to compile main source code.
- **runtimeClasspath**: module versions used when running the app or a `JavaExec` task taking the runtime classpath.
- **testCompileClasspath** and **testRuntimeClasspath**: not locked by these two blocks.
- **annotationProcessor**: not locked unless configured additionally.
- Rules in this project **do not automatically propagate to other subprojects**.

This approach fits when a lesson or project **intentionally locks the two main code classpaths** first and expands gradually as needed.

### 2.2. Locking all configurations of a project

Gradle provides a simple DSL:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

It enables locking for **project configurations**, including those added by plugins, though **only resolvable configurations get lock state** when resolved. The method name `lockAllConfigurations` does not mean Gradle will automatically resolve every graph immediately.

**Important limitations:**
- Applies to **the project whose `build.gradle` contains this snippet**.
- **Does not automatically include the buildscript classpath**; configure separately if you want to lock it.
- **Does not automatically apply across all subprojects** merely by placing it in the root `build.gradle`.
- Does not guarantee all configurations will be written to the lockfile in a single `build` run; only graphs actually resolved in that run are written.
- Can cover test/tool configurations you are not ready to manage yet, so review the scope.

### 2.3. Scoping by source set and task

| What you want to control | Configurations to consider |
|---|---|
| Compiling main Java | `compileClasspath` |
| Running the main application | `runtimeClasspath` |
| Compiling tests | `testCompileClasspath` |
| Running tests | `testRuntimeClasspath` |
| Annotation processing | `annotationProcessor`, `testAnnotationProcessor` if present |
| Test fixtures from `java-test-fixtures` plugin | Resolvable classpaths/variants related to fixtures |
| Code generation tools / plugin-defined tool classpaths | Resolvable configuration used by the plugin |
| Android/Kotlin/Scala/custom JVM plugins | Exact classpath/variant names per plugin, without assuming Java Plugin names |

A Java program run via the `run` task and a test suite can have **different dependency graphs**; locking `runtimeClasspath` does not mean `testRuntimeClasspath` is protected. If a runtime issue only occurs during tests, you need to lock/inspect the test graph.

### 2.4. Multi-project build: each project has its own scope and lockfile

Example:

~~~text
my-product/
├── settings.gradle
├── build.gradle
├── gradle.lockfile           # only if root has locked configurations
├── core/
│   ├── build.gradle
│   └── gradle.lockfile       # lock state of project :core
└── app/
    ├── build.gradle
    └── gradle.lockfile       # lock state of project :app
~~~

Each project has its own `Configuration` objects. When `:app:runtimeClasspath` contains a `project(':core')` dependency, the graph `:app` resolves may include external modules transitively from `:core`. App's lock state records versions present in the **app runtime graph**; that **does not automatically lock `:core:compileClasspath`** when core is compiled separately.

**Common mistake:** Root `build.gradle` has `lockAllConfigurations()` and the team assumes every subproject is locked. In reality, root only configures **the root project**. Locking logic must be applied to the subprojects that need it, ideally via a **convention plugin** explicitly applied by those projects.

## 3. Scope of dependencyLocking and the lockfile

### 3.1. One gradle.lockfile per project

In modern Gradle versions, lock state is stored by default at:

~~~text
<project-directory>/gradle.lockfile
~~~

Examples:

~~~text
app/gradle.lockfile
core/gradle.lockfile
~~~

For a separately locked **buildscript classpath**, the default filename is:

~~~text
buildscript-gradle.lockfile
~~~

This file is a **generated record** and should be committed to Git. You should not manually edit the text to force a version without performing controlled resolution, because manual edits easily break the mapping between a module and the configurations using it.

### 3.2. Example structure

Suppose a project locks only `compileClasspath` and `runtimeClasspath`, both resolving Commons Lang 3.14.0; the lockfile might contain:

~~~properties
# This is a Gradle generated file for dependency locking.
# Manual edits can break the build and are not advised.
# This file is expected to be part of source control.
org.apache.commons:commons-lang3:3.14.0=compileClasspath,runtimeClasspath
~~~

This is an **illustration of the key lines**, not a guarantee that files generated by every Gradle version have those exact comments/line ordering.

Primary syntax:

~~~text
group:artifact:resolvedVersion=configuration1,configuration2
~~~

- A module can appear in **multiple configurations**.
- Module and configuration names in the file are sorted for readable diffs.
- `empty=...` lines can record configurations that are locked yet resolved to no external modules.
- The file mainly records **resolved external module coordinates**. Project dependencies and file dependencies do not themselves have a module version to appear in `group:artifact:version` format, though **transitive external dependencies** brought in through a project dependency can still be recorded in the consumer's graph.

### 3.3. Lockfile is not the Gradle cache

**gradle.lockfile**: a version-state record inside the project, meant for version control.

**Gradle User Home/caches**: where Gradle stores downloaded metadata/artifacts. The cache can be populated or missing items without changing the lockfile. The lockfile requires specific versions; if a JAR is absent from the cache and you run `--offline`, Gradle can still fail.

**build/**: project compilation/task outputs, normally deleted by `clean`. Running `clean` **does not delete** a committed lockfile or change versions on its own.

### 3.4. Custom lockfile

Gradle supports configuring the lockfile path via `dependencyLocking`:

~~~groovy
dependencyLocking {
    lockFile = file("$projectDir/locking/gradle-main.lockfile")
}
~~~

This is an option to **change the name/location**, not a requirement. If applied in a multi-project build, you must ensure **each project has its own file**; do not let multiple subprojects read/write a shared file path assuming their states will merge automatically.

For most Java projects, keeping the **default `gradle.lockfile`** is simpler, easier to recognize, and better supported by Gradle tooling than customizing without a specific reason.

## 4. Enabling locking and creating initial lock state

### 4.1. Selective enablement

Example `app/build.gradle`:

~~~groovy
plugins {
    id 'application'
}

configurations.named('compileClasspath') {
    resolutionStrategy.activateDependencyLocking()
}

configurations.named('runtimeClasspath') {
    resolutionStrategy.activateDependencyLocking()
}
~~~

This is only an illustrative snippet for the locking portion; the complete project with repository, dependency, and Java source is in section 6.

Enabling locking does not write the file immediately. You must **resolve the enabled configurations** in an invocation with `--write-locks`.

### 4.2. Command to create the lockfile

~~~bash
./gradlew dependencies --write-locks
~~~

Gradle writes lock state for **resolvable configurations with locking enabled that were resolved during that run**. According to current documentation, the `dependencies` task normally resolves the resolvable configurations of **the project where the task runs**, making it a convenient bootstrap method.

**Multi-project warning:** Running `./gradlew dependencies --write-locks` at the root does not automatically mean all subprojects were resolved. To lock `:app` and `:core`, run the `dependencies` task by path:

~~~bash
./gradlew :app:dependencies :core:dependencies --write-locks
~~~

Only select projects that actually exist and have locking enabled. You can also resolve a single classpath specifically if you want a tight scope:

~~~bash
./gradlew :app:dependencies --configuration compileClasspath --write-locks
./gradlew :app:dependencies --configuration runtimeClasspath --write-locks
~~~

With a command specifying **one configuration**, only the lock state of the resolved configuration is written; it does not prove other configurations are covered.

### 4.3. Writing a task to resolve all configurations

For builds with special configurations, if you want to proactively resolve every resolvable configuration in a project, Gradle documentation illustrates a task like:

~~~groovy
tasks.register('resolveAndLockAll') {
    notCompatibleWithConfigurationCache(
        'Filter and resolve configurations in task action'
    )

    doFirst {
        if (!gradle.startParameter.writeDependencyLocks) {
            throw new GradleException(
                'Run with --write-locks to write lock state'
            )
        }
    }

    doLast {
        configurations.matching {
            it.canBeResolved
        }.each {
            it.resolve()
        }
    }
}
~~~

This is an **additional snippet** for `build.gradle` (requires `GradleException`, which is in the Gradle API). Run:

~~~bash
./gradlew resolveAndLockAll --write-locks
~~~

However, do not use this blindly: some configurations depend on OS, toolchain, credentials, or native/Android environments that cannot be resolved on every machine. The task is marked incompatible with the configuration cache in this illustration. Filter the right configs, or prefer `dependencies --write-locks` if it already meets your needs.

### 4.4. Locks are not written if the build fails

Gradle does not write a new lock state if the build fails, avoiding saving an unverified state. To check why a file did not appear, verify **whether the task actually resolved a configuration with locking enabled** and whether the build finished successfully, rather than creating `gradle.lockfile` manually.

## 5. Three lock modes: DEFAULT, STRICT, and LENIENT

Gradle provides `LockMode` options:

| Mode | When lock state exists | When a locked configuration lacks lock state | When the graph changes unexpectedly |
|---|---|---|---|
| **DEFAULT** | Checks versions/modules against lock state | Does not automatically fail merely for missing state | Mismatch with existing state -> resolution fails |
| **STRICT** | Like DEFAULT | **Fails** when resolving a locked config lacking state | Mismatch -> fails |
| **LENIENT** | Uses state to anchor dynamic versions; flexible with other changes | Does not enforce full policy like STRICT | Can accept added/removed modules or version changes in many cases |

**Do not confuse:**
- `DEFAULT` still **checks strictly** against **existing** state; the name "default" does not mean ignoring mismatches.
- `STRICT` adds the check that **lock state must exist** when a locked configuration is resolved.
- `LENIENT` is not a suitable choice to claim CI fully controls the dependency graph; it can let through changes that `DEFAULT` would block.

### 5.1. Configuring STRICT after establishing a baseline

~~~groovy
import org.gradle.api.artifacts.dsl.LockMode

dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
~~~

If you enable `STRICT` **before creating the initial lock state**, a normal build can fail because configurations do not yet have lock state. An easy learning workflow:

1. Enable locking with `DEFAULT`.
2. Resolve and write states via `--write-locks`.
3. Inspect the file and commit.
4. Then enable `STRICT` in projects/CI that need to guarantee no locked configuration is missed.

**You can run `--write-locks` to bootstrap or update state**, but do not use this flag in regular CI builds, because it allows rewriting the lockfile instead of merely validating the committed state.

### 5.2. Configuring LENIENT

~~~groovy
import org.gradle.api.artifacts.dsl.LockMode

dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.LENIENT
}
~~~

`LENIENT` can still anchor dynamic versions while permitting dependency graph changes that `DEFAULT`/`STRICT` would catch. It is useful when exploring dependency changes, but should not be promoted as giving reproducibility guarantees equivalent to `STRICT`.

**Advice:** Stable release targets normally suit `DEFAULT` or `STRICT` after a complete baseline; `LENIENT` is meant for testing/exploratory workflows whose risks are understood.

## 6. Complete practice: Gradle + Java 17

In this lab, we use the external dependency **Commons Lang 3.14.0**, lock both `compileClasspath` and `runtimeClasspath`, and then **intentionally change the requirement to a newer version** to observe a lock mismatch.

### 6.1. Project structure

~~~text
dependency-locking-lab/
├── settings.gradle
├── build.gradle
├── gradlew                    # present when using Wrapper
├── gradlew.bat
├── gradle/wrapper/...         # present when using Wrapper
├── gradle.lockfile            # generated by Gradle after --write-locks
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
~~~

**Requirements:**
- JDK 17 or a provisioned Java 17 toolchain.
- Gradle supporting toolchain 17; using a Gradle Wrapper committed to the repository is recommended.
- Access to Maven Central for the first dependency resolution.

If there is no Wrapper yet, create the source/config files first, run `gradle wrapper` from the root using an installed Gradle, and then use `./gradlew` on Unix or `.\gradlew.bat` on Windows.

### 6.2. settings.gradle

~~~groovy
rootProject.name = 'dependency-locking-lab'
~~~

### 6.3. Complete build.gradle

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'demo.Main'
}

dependencies {
    // Version used to create the initial lock state.
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}

// Lock only the two main resolvable classpaths.
configurations.named('compileClasspath') {
    resolutionStrategy.activateDependencyLocking()
}

configurations.named('runtimeClasspath') {
    resolutionStrategy.activateDependencyLocking()
}
~~~

Here we deliberately **do not use `lockAllConfigurations`** to clearly see the difference between "locked main classpaths" and "locked all configurations." Test or `annotationProcessor` configurations do not have locking enabled in this lab.

### 6.4. Java source

**src/main/java/demo/Main.java**

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                "message=" + StringUtils.capitalize("gradle")
        );
    }
}
~~~

This is valid Java 17; it uses `StringUtils.capitalize(String)` from Commons Lang.

### 6.5. Creating the lockfile

Linux/macOS:

~~~bash
./gradlew dependencies --write-locks
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --write-locks
~~~

The command resolves the configurations of **the current project** handled by the `dependencies` task, including `compileClasspath`/`runtimeClasspath` with locking enabled. Upon successful completion, Gradle creates `gradle.lockfile` at the project root. An expected key line:

~~~properties
org.apache.commons:commons-lang3:3.14.0=compileClasspath,runtimeClasspath
~~~

The actual file may also have comments or entries depending on the Gradle version and other resolved configurations; do not assert it contains strictly one line.

**Note:** If a project adds test dependencies or annotation processors but the lab does not enable locking for those configurations, they are not written as lock state merely because the `dependencies` task displays them.

### 6.6. Running the Java app and verifying output

~~~bash
./gradlew -q run
~~~

Stdout line printed by `Main.main`:

~~~text
message=Gradle
~~~

Gradle and download messages depend on the environment, so they are not part of fixed expected stdout.

Once lock state exists, a normal `run` resolves Commons Lang 3.14.0 from cache/repository. It also checks the locked configurations used. **You do not need `--write-locks` for normal builds.**

### 6.7. Reading resolved classpaths

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

The goal is to see **selected version 3.14.0** and cross-check it with `gradle.lockfile`. `dependencyInsight` explains why the module was selected, including when locking constraints or other transitive requirements are present.

You can save the report output before changing versions to compare later. Do not use `build.gradle` alone as proof of the selected version in graphs with constraints/conflicts.

### 6.8. Experiment A: change the requirement to a new version WITHOUT updating the lock

Temporarily change the `dependencies` block to:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

**Do not run `--write-locks`.** Now the direct request asks for 3.17.0, while the old lock state pins 3.14.0. Under modern Gradle mechanics, lock state is applied as strict constraints; the direct requirement 3.17.0 is incompatible with strict 3.14.0. When resolving `compileClasspath`/`runtimeClasspath`, the build will **fail** rather than silently using 3.17.0.

Try:

~~~bash
./gradlew compileJava
~~~

The error may mention incompatible version constraints/lock state, with exact wording varying by Gradle version. Do not hardcode a fixed stack trace; the important point is that **a lock mismatch is detected**.

### 6.9. Experiment B: intentionally updating lock state

After deciding to upgrade to 3.17.0 and accepting test results, run:

~~~bash
./gradlew dependencies --write-locks
~~~

Gradle rewrites state for the resolved configurations. The module line after a successful upgrade:

~~~properties
org.apache.commons:commons-lang3:3.17.0=compileClasspath,runtimeClasspath
~~~

Then:

~~~bash
./gradlew -q run
~~~

Stdout remains:

~~~text
message=Gradle
~~~

Because `StringUtils.capitalize` exists in both versions. However, **identical output is not enough to prove all application features are compatible**; you must run tests and review the dependency graph.

**Proper review workflow:** Inspect the Git diff of `gradle.lockfile`, verify only the expected modules/configurations changed, check related dependencies/constraints, run tests, and commit `build.gradle` + `gradle.lockfile` together.

### 6.10. Experiment C: enabling STRICT after baseline

Once complete lock state exists for the two main classpaths, add:

~~~groovy
import org.gradle.api.artifacts.dsl.LockMode

dependencyLocking {
    lockMode = LockMode.STRICT
}
~~~

This snippet **supplements** the `build.gradle` that already has the two `activateDependencyLocking` blocks. `STRICT` fails the build if it needs to resolve a configuration with locking enabled that lacks lock state; with the two configurations already having state, a valid build proceeds.

If you later enable locking for `testRuntimeClasspath` without generating lock state for it, when the `testRuntimeClasspath` graph is resolved, `STRICT` can report a missing lock. Generate/review/commit the state rather than disabling `STRICT` to hide the error.

### 6.11. Experiment D: locking testRuntimeClasspath as well

Add:

~~~groovy
configurations.named('testRuntimeClasspath') {
    resolutionStrategy.activateDependencyLocking()
}
~~~

Then:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath --write-locks
~~~

Gradle creates or updates lock state for `testRuntimeClasspath` when the graph is resolved. If other configurations exist, continue locking intentionally and generating state for them. **Just because main's `runtimeClasspath` is locked does not mean test runtime is locked.**

If `testRuntimeClasspath` contains no external modules, the lockfile may record it in an `empty=...` line. An `empty` line is not an error; it indicates the configuration was accounted for but had no external modules to list.

## 7. --write-locks vs --update-locks: do not confuse them

### 7.1. --write-locks

~~~bash
./gradlew dependencies --write-locks
~~~

Meaning: for resolved configurations with locking enabled, **write the lock state** of the resolution result. If the file already exists, entries may be updated as needed. Side effect: an intentional create/update operation, not a flag to use on every CI build run.

**Review tip:** Check the Git diff before committing. Changing one direct dependency can cause multiple transitive dependencies to change versions; that is not automatically a bug, but you must understand why.

### 7.2. --update-locks for specific modules

~~~bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
~~~

Per Gradle documentation:

- The flag syntax accepts **`group:name`**; if multiple modules are given, separate them with commas.
- **`--update-locks` implies `--write-locks`**, so you do not need to pass both.
- Existing lock state is still used to hold modules **not in the update list** while solving the graph.
- The target module can be upgraded/downgraded according to current dependency declarations, version selectors, and resolution rules.
- Some other modules **may still change** when dependency relationships require it, because the graph must remain consistent. Thus selective update does not guarantee a single-line Git diff.

Example updating two modules:

~~~bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3,org.slf4j:slf4j-api
~~~

You can also specify wildcards supported by Gradle, such as `org.apache.commons:*` for all modules in a group. Do not use wildcards indiscriminately in CI if the goal is updating a single library.

### 7.3. --update-locks does not request a new version on its own

Suppose `build.gradle` requires exact Commons Lang 3.14.0 and the graph has no reason to pick 3.17.0. Running:

~~~bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
~~~

**does not automatically mean** the module becomes 3.17.0. To upgrade, you must change dependency declarations/constraints/version catalog or appropriate rules, or be using a dynamic selector with a qualifying new version.

**Summary:** `--update-locks` allows the target module's state to change during resolution; it is not a standalone "upgrade to latest" command.

### 7.4. Safe update workflow

1. Find the modules you want to change with `dependencyInsight`.
2. Identify direct vs transitive requests, compatibility, and security info.
3. Update version declarations/constraints or decide on the new version range.
4. Run on the right project(s) with `--update-locks group:name`.
5. Inspect `git diff` and all changed modules/configurations.
6. Run required builds/tests/integration tests.
7. Commit code/config changes and the lockfile in the same change set.
8. CI runs **without `--write-locks`/`--update-locks`** to verify the committed state.

## 8. Locking scenarios by scope

### 8.1. Standalone Java application

**Minimum:** Lock `compileClasspath` and `runtimeClasspath`; if tests exist, lock `testCompileClasspath`/`testRuntimeClasspath`. If the project has annotation processors or tool configurations affecting code generation, consider locking those graphs too.

**Practical preference:** Depending on CI strictness, use `lockAllConfigurations()` after inventorying plugins/configurations and then bootstrap lock states. You can enable `STRICT` to catch newly introduced unlocked configs.

### 8.2. Java library to be published

**Unlike an application:** A library needs to ensure published versions are resolved appropriately by consumers. Locking holds **the local build's resolution**, while **published POM/Gradle Module Metadata** describe the dependencies/constraints consumers will receive. If a library uses dynamic versions and wants to publish resolved versions, configure **publishing resolved versions** and inspect the metadata.

Do not assume "a committed lockfile" means external consumers automatically inherit that lock. Consumers do not pick up a library repository's `gradle.lockfile` as their own lock state by default.

### 8.3. Multi-project build

Use a convention plugin to apply the same policy across desired projects. For projects `:core` and `:app`:

~~~text
root/
├── core/gradle.lockfile
└── app/gradle.lockfile
~~~

Create/update state with scoped tasks:

~~~bash
./gradlew :core:dependencies :app:dependencies --write-locks
~~~

Ensure the build code/convention plugin has **enabled locking in each project**. Running the root `dependencies` task does not automatically lock subprojects if they were not resolved.

**Scenario:** `:core` compile locked one version of module X, while `:app` runtime resolves a different transitive graph. App still has **its own lock state** and can select a different version of X if app's declarations/constraints differ. Check **both graphs** if this is a shared API/ABI library.

### 8.4. Test-only dependencies

A JUnit framework or mocking library belongs only to `testImplementation`/`testRuntimeOnly`. If you only lock main `compileClasspath`/`runtimeClasspath`, test dependencies **can continue to change**.

To keep test CI stable, lock `testCompileClasspath`/`testRuntimeClasspath` and update states after adding/upgrading test libraries. Test fixtures create separate configs; check the corresponding plugin documentation.

### 8.5. Annotation processors and code generators

Annotation processors affect **generated source code**. Leaving `annotationProcessor` unlocked while locking `compileClasspath` can let processor versions change and generate different output even though library sources did not change.

For projects using Lombok, MapStruct, Dagger, or custom processors/generators, identify the **resolvable processor/tool classpath** and lock it if needed. Do not assume libraries in `annotationProcessor` are automatically protected because `implementation` is locked.

### 8.6. Buildscript classpath

Locking with:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

**does not automatically lock the buildscript classpath**.

For legacy buildscript dependencies:

~~~groovy
buildscript {
    configurations.classpath {
        resolutionStrategy.activateDependencyLocking()
    }
}
~~~

When state is written, the default buildscript lockfile is `buildscript-gradle.lockfile`. This is a standalone example; if `buildscript` has real repositories/dependencies, corresponding configurations are needed.

**Caution:** Modern `plugins` DSL, `pluginManagement`, the Gradle Wrapper distribution, `buildSrc`, and included builds have their own lifecycles/mechanisms. Do not claim a single root `gradle.lockfile` locks all plugin code and toolchains; check each resolvable build/plugin classpath and its corresponding locking mechanism.

### 8.7. Source dependencies, changing modules, and file dependencies

- **Source dependencies:** Gradle documentation states dependency locking currently does not apply to source dependencies.
- **Changing modules** (e.g., `-SNAPSHOT` republished under the same coordinates): locking **locks the version**, not the JAR contents; Gradle also warns when writing lock state containing changing dependencies. For reproducibility, avoid changing modules in release pipelines or add appropriate policies.
- **File dependencies:** A JAR via `files('libs/vendor.jar')` has no `group:name:version` to lock like an external module. To reproduce that binary, verify/pin checksums and ensure the file comes from the right source and is present in CI.
- **Project dependencies:** Locking a consumer's dependency graph can record external modules coming transitively from a project dependency, but `project(':lib')` itself is not an external versioned module to be recorded the same way.

## 9. Locking, force, constraints, and verification: do not mix roles

| Mechanism | Primary purpose | Cannot do by itself |
|---|---|---|
| **Dependency locking** | Pin resolved module versions and check graphs per configuration | Does not verify bytes/artifacts; does not automatically lock every config |
| **Version catalog** | Centralize requested module versions and aliases | Does not by default force the final selected graph |
| **Dependency constraint/strictly** | Express version requirements in the dependency graph | Does not record the entire resolved graph unless locked |
| **ResolutionStrategy.force** | Force a module version in a configuration's graph | Does not add dependencies, nor publish locks to consumers |
| **Dependency verification** | Verify metadata/artifact checksums/signatures | Does not select/lock dependency versions |
| **Build cache** | Reuse task outputs | Does not decide module versions |
| **Gradle Wrapper** | Choose the Gradle distribution/version running the build | Does not lock Java dependency versions |
| **Java toolchain** | Choose the JDK for eligible compile/test/tool tasks | Does not lock the dependency graph |

### 9.1. Why is locking versions not enough for security?

Two different artifacts with the same version coordinates might be republished (changing module), or a repository source might be compromised. The lockfile still records the same `group:name:version`, yet **the contents can differ**.

Dependency verification uses metadata/checksums/signatures to check artifacts. A reproducible build also needs control of JDK/Gradle versions, inputs, environment, plugins, and packaging.

### 9.2. How is lock state applied during resolution?

Modern Gradle applies locked versions as **`strictly` constraints** when a configuration has locked state. It does not merely "read version text and download the exact JAR" ignoring other requirements.

- For **transitive dependencies**, locked `strictly` constraints usually hold the locked version against other version requests within resolution rules.
- For **direct dependencies**, a dependency declaration normally creates a version requirement (`require`) that must be compatible with the locked `strictly` constraint.
- If a direct request is raised to a new version **higher** than the locked version such that both requirements cannot be satisfied simultaneously, Gradle **fails** so you update the lock state intentionally.
- Custom `resolutionStrategy.force` or rules can override `strictly` and yield different graph/lock validation results under interaction rules; therefore avoid mixing `force`/locks indiscriminately.

Do not interpret "having a lockfile means every other version gets silently downgraded." Locking is also a mechanism for detecting **changed version requirements**.

## 10. Troubleshooting errors when using dependency locking

### Error 1: Have lockAllConfigurations but see no gradle.lockfile

**Possibilities:** `--write-locks` has not been run yet; the current project did not resolve a locked configuration; the build failed before writing; or you are looking at the root while the state was created in a subproject.

**Resolution:** Run the right project and resolvable configuration with `--write-locks`, check that the task succeeded; look for the file in **the corresponding project directory**, rather than checking another filename without knowing the build configuration.

### Error 2: Added a dependency and the build reports lock mismatch

**Cause:** The resolved graph contains a new module that does not match committed state; `DEFAULT`/`STRICT` checks existing state.

**Resolution:** Review the new dependency and transitives, run `--write-locks` or `--update-locks` as appropriate, inspect the diff, and commit the new state. Do not delete the lockfile to "let the build proceed" when policy requires locking.

### Error 3: Enabled STRICT and the build reports missing state

**Cause:** A locked configuration lacks an entry in lock state, perhaps because you never resolved it when writing locks.

**Resolution:** Use `dependencies --write-locks` on the right project/configuration; if some configs cannot be resolved in the current environment, design an appropriate bootstrap workflow or deactivate locking for configs not needing locking per policy.

### Error 4: Locked main, yet tests still download another version

**Cause:** `testCompileClasspath`/`testRuntimeClasspath` are separate configurations with locking not enabled or state not generated.

**Resolution:** Lock/resolve test configs, generate lock states, and inspect their graphs. If a test plugin has special source sets, look up the exact classpath it uses.

### Error 5: CI has the lockfile, yet dependencies are missing from cache

**Cause:** Lock state pins versions, not the presence of artifacts in Gradle User Home. With `--offline` and an empty cache, Gradle still fails.

**Resolution:** Provide proper repositories/network/caches; do not drop locks simply because a fresh machine has not downloaded artifacts yet.

### Error 6: --update-locks does not upgrade the version

**Cause:** Dependencies/constraints still ask for the old version, the selector does not allow the new version, or another rule/lock still restricts selection.

**Resolution:** Update declarations/version catalogs/constraints appropriately and then run `--update-locks group:name`; inspect `dependencyInsight` and the lockfile diff.

### Error 7: --update-locks changes many modules unexpectedly

**Cause:** The graph needed to upgrade transitives to stay consistent with the target module; selective update does not promise a single-module diff.

**Resolution:** Review the entire diff, check `dependencyInsight` and compatibility tests. If the change is too large, break the upgrade into smaller steps.

### Error 8: A root Gradle lockfile does not protect subprojects

**Cause:** Each project has its own configurations and lock state. Only root had locking enabled or only `root:dependencies` was resolved.

**Resolution:** Apply a convention plugin or configuration in each subproject needing locking, and run `:subproject:dependencies --write-locks` for each project.

### Error 9: Lockfile is unchanged, yet a -SNAPSHOT artifact changes content

**Cause:** Version locking does not lock bytes of a changing module; the same version can have different content.

**Resolution:** Avoid changing versions when reproducibility is needed, use dependency verification when appropriate, and enforce immutable release artifacts.

### Error 10: Consumers of a published library do not receive the lockfile

**Cause:** A producer's lockfile is local build state, not automatically published as a dependency graph lock for consumers.

**Resolution:** Check publication metadata and mechanisms for publishing resolved versions if needed; consumers manage their own lockfiles.

### Error 11: Manually edited lockfile causes errors

**Cause:** Module versions/config names/`empty` entries no longer reflect the graph solved by Gradle.

**Resolution:** Restore from Git or run a controlled lock-writing workflow; review the diff and avoid manual edits to bypass incompatibilities.

### Error 12: Locking all makes a custom configuration unresolvable

**Cause:** The configuration may depend on platform/toolchain/credentials or a plugin only resolvable in a specific environment.

**Resolution:** Group configurations by environment, lock selectively, or use a resolve task with appropriate filtering. Do not claim broad coverage when no lock state was generated.

### Error 13: Confusing lock with --refresh-dependencies

**Cause:** `--refresh-dependencies` checks dependency metadata/artifact cache state; it is not a command to create lock state or unlock the graph.

**Resolution:** Use `--write-locks`/`--update-locks` when intentionally updating locks; use refresh only when suspecting metadata cache issues.

### Error 14: Trying to manage plugin versions via the app runtime lock

**Cause:** The plugin resolution classpath is not the app's Java `runtimeClasspath`.

**Resolution:** Manage plugin versions in `pluginManagement`/version catalogs (`[plugins]`), lock the buildscript classpath when appropriate, and verify the Gradle Wrapper separately.

### Error 15: A dependencies report passes, yet another task fails STRICT

**Cause:** The report did not resolve another configuration that had locking enabled; the new task resolved the config lacking state.

**Resolution:** Identify the configuration in the error, generate state for the right project/config, or check why it was missed during bootstrap. Do not treat one `dependencies` report at root as proof the entire build is locked.

## 11. Recommended CI and team collaboration workflow

### 11.1. In a dependency upgrade pull request

1. Developer updates the dependency declaration/constraint/version catalog.
2. Runs `--update-locks` for intended modules or `--write-locks` per policy.
3. Verifies the lockfile is updated **in the right project and configurations**.
4. Runs Gradle `dependencies`/`dependencyInsight` to understand the actual graph.
5. Runs unit/integration tests with the appropriate JDK/Gradle version.
6. Reviews unexpected transitive changes in the diff.
7. Commits source and `gradle.lockfile` in the same PR.
8. CI checks out in a clean environment and **builds normally, without `--write-locks`**.
9. CI fails if lock state mismatches or a configuration lacks state under `STRICT`.
10. For security-critical artifacts, add **dependency verification**.

### 11.2. Choosing DEFAULT or STRICT?

- **DEFAULT** fits when rolling out locking incrementally: checks generated states without yet requiring every enabled configuration to have state.
- **STRICT** fits once coverage/baseline is clear: detects a project/config with locking enabled that is missing lock state.
- **LENIENT** is for intentional exploration/updates; do not equate it with full CI enforcement.

Not every repository needs to adopt the exact same mode immediately. The choice should come from **configuration coverage, CI policy, and ability to maintain lock states**.

## 12. Self-check checklist before concluding "dependencies are locked"

| Question | Required evidence |
|---|---|
| Which projects have locking enabled? | `build.gradle` or convention plugin applied to the right projects |
| Which configurations are actually locked? | `activateDependencyLocking` or `lockAllConfigurations` in the right place |
| Are the configurations resolvable? | Check configuration roles and resolving tasks |
| Has lock state been generated? | `gradle.lockfile` in the right project |
| Which configurations does the lockfile contain? | Look at names after `=` and `empty=` lines |
| Were compile and runtime checked separately? | `dependencies`/`dependencyInsight` for each classpath |
| Are test/annotationProcessor locked? | State for test/processor configs when needed |
| Does a multi-project build have all needed lockfiles? | Check each project with its own graph |
| Does CI avoid writing locks automatically? | Normal builds without `--write-locks` |
| Is lock state committed? | Git diff/review and version control |
| Do module versions change only upon review? | Lock-update PRs with clear purpose |
| Are artifact bytes verified? | Dependency verification/checksum mechanism |
| Do `-SNAPSHOT`/changing artifacts exist? | Check changing dependencies and policy |
| Are Java/Gradle/plugin versions managed separately? | Wrapper, toolchains, and plugin versions |
| Does a published library include consumer-needed info? | Check published Gradle Module Metadata/POM |

## 13. Self-assessment exercises

**Exercise 1.** A project has `implementation 'org.apache.commons:commons-lang3:3.+'` and locks only `runtimeClasspath`. Is `compileJava` guaranteed to use the exact version in the runtime lock?

**Exercise 2.** Why is calling `activateDependencyLocking()` on `implementation` (declarable) not equivalent to locking `compileClasspath`/`runtimeClasspath`?

**Exercise 3.** When wanting to lock both main compile and run without locking tests, which blocks should be used?

**Exercise 4.** Does running `./gradlew dependencies --write-locks` from the root of a multi-project build guarantee creating `core/gradle.lockfile` and `app/gradle.lockfile`? Why?

**Exercise 5.** Lock state has Commons Lang 3.14.0; code directly raises the requirement to 3.17.0 without updating the lock. What can `DEFAULT` do?

**Exercise 6.** What is the most important condition differentiating `STRICT` from `DEFAULT`?

**Exercise 7.** Does `LENIENT` mean every dependency graph change is strictly blocked like `STRICT`?

**Exercise 8.** To update only the `org.apache.commons:commons-lang3` module in the lockfile, what form does the CLI flag take? Is `--write-locks` needed alongside it?

**Exercise 9.** Does `--update-locks group:name` when dependency declarations still request the old version guarantee an upgrade?

**Exercise 10.** Why does a selective update sometimes cause other transitive modules to change versions too?

**Exercise 11.** Module `:app` locks `runtimeClasspath` which contains a transitive library from `:core`. Does this automatically lock `:core:compileClasspath`?

**Exercise 12.** A file `libs/vendor.jar` is included via `files(...)`. Does the lockfile automatically hash and lock the JAR's bytes?

**Exercise 13.** To stabilize the test runtime with JUnit and mocking libraries, which configurations need attention?

**Exercise 14.** Why can `--offline` fail even when `gradle.lockfile` exists and is valid?

**Exercise 15.** A buildscript plugin dependency needs separate locking; what is the default filename?

**Exercise 16.** Why does publishing a library not automatically turn the producer's lockfile into a lockfile for consumers?

**Exercise 17.** When using `-SNAPSHOT`/changing versions, can we say dependency locking guarantees artifact bytes do not change?

**Exercise 18.** You want CI builds not to allow a newly locked configuration to lack state. Which mode do you pick after bootstrapping?

### Suggested answers

1. **No**. `compileClasspath` is a separate graph; lock/inspect it if compile reproducibility is required.
2. `implementation` is a declaration bucket; lock state only attaches usefully to resolvable configurations.
3. Enable `activateDependencyLocking()` on **`compileClasspath` and `runtimeClasspath`**.
4. **No**. The root `dependencies` task does not automatically resolve every subproject; run scoped tasks and enable locking in each project.
5. The graph can **fail** because the new direct request is incompatible with the old locked `strictly` version.
6. **`STRICT` fails when a locked configuration lacks lock state**, in addition to the checks already in `DEFAULT`.
7. **No**. `LENIENT` can allow adding/removing modules and changing versions in cases that `DEFAULT`/`STRICT` block.
8. **`--update-locks org.apache.commons:commons-lang3`**; this flag implies `--write-locks`.
9. **No**. Resolution must have a requirement/constraint/version selector permitting the new version.
10. Because graph resolution needs a compatible set of dependencies, updating one module can pull along other modules.
11. **No**. Each project/configuration has its own scope and lock state.
12. **No**. A file dependency has no external module version to lock; a separate mechanism is needed to ensure binary/file integrity.
13. **`testRuntimeClasspath`** (and `testCompileClasspath` to stabilize test compilation).
14. The lockfile pins versions, yet the cache might not contain the artifact; offline cannot download missing files.
15. **`buildscript-gradle.lockfile`**.
16. Lock state is project build state; consumers resolve dependencies using the library's metadata/publication and their own policies.
17. **No**. Version locking is insufficient to lock the bytes of a changing artifact.
18. **`LockMode.STRICT`** after generating and reviewing the baseline.

## Official documentation

- [Gradle User Manual — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): scope per configuration, `lockAllConfigurations`, `--write-locks`, `--update-locks`, lock modes, lockfile format, limitations.
- [Gradle JavaDoc — LockMode](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/dsl/LockMode.html): `DEFAULT`, `STRICT`, `LENIENT`.
- [Gradle DSL — DependencyLockingHandler](https://docs.gradle.org/current/dsl/org.gradle.api.artifacts.dsl.DependencyLockingHandler.html): `lockAllConfigurations`, `lockFile`, `lockMode`, and `ignoredDependencies`.
- [Gradle User Manual — Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): declarable, resolvable, and consumable.
- [Gradle User Manual — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.
- [Gradle User Manual — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--write-locks`, `--update-locks`, `--offline`, `--refresh-dependencies`.
- [Gradle User Manual — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying artifacts/metadata and distinguishing locking from verification.
- [Gradle User Manual — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): rich versions and constraints during resolution.
- [Gradle User Manual — Publishing Resolved Versions](https://docs.gradle.org/current/userguide/publishing_maven.html): library metadata/publication and consumer responsibilities.

**Remember:** Dependency locking **records and checks resolved versions** for **configurations with locking enabled within each project**. Enable the right scope, generate lock states with `--write-locks`, update purposefully with `--update-locks`, commit lockfiles, and use `DEFAULT`/`STRICT` per CI policy. Do not treat a lockfile as a copy of the dependency cache, proof of safe artifact bytes, or a promise that all subprojects/plugins/test configurations were automatically locked.
