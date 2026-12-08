# Distinguishing Catalogs, Platforms, Dependency Locking, and Convention Plugins in Gradle

## 1. Four Tools That Do Not Replace One Another

A Java project using Gradle may have dozens of modules, hundreds of dependencies, multiple CI environments, and standardized compilation/testing rules. In that setting, four tools are often mentioned side by side:

- **Version catalog:** defines **names/aliases** for libraries, plugins, and version requests so projects declare them consistently.
- **Dependency platform:** provides **version constraints** for modules entering resolution, helping consumers align on compatible choices.
- **Dependency locking:** records **the versions actually resolved** in locked configurations so subsequent builds have a reproducible baseline.
- **Convention plugin:** packages **shared Gradle configuration logic** such as a Java 17 toolchain, compiler options, test frameworks, or applying other plugins.

Four corresponding questions:

1. By what name should I declare `commons-lang3`, `junit-jupiter`, or a plugin so it is easy to manage? → **Catalog**.
2. When dependencies request different versions, which constraints does the team want to apply? → **Platform**.
3. Which versions did Gradle select today, and how will CI keep that graph tomorrow? → **Locking**.
4. How do all Java projects compile with JDK 17 and run tests via JUnit Platform? → **Convention plugin**.

```text
gradle/libs.versions.toml
         |
         v
implementation(libs.commons.lang3)    (version request / alias)
         |
         +--- platform(project(":platform"))
         |           |
         |           +--- version constraints
         |
         +--- id("java17-conventions")
         |           |
         |           +--- Java toolchain, test, compiler task rules
         |
         v
Gradle dependency resolution
         |
         +--- metadata + constraints + variants + conflicts
         |
         v
resolved dependency graph
         |
         +--- dependency locking -> gradle.lockfile
         |
         v
compileJava / test / run
```

**Do not misunderstand:** a catalog does not turn every version into a “hard lock”; a platform does not download every library mentioned in its constraints; a lockfile does not prove an artifact is secure; a convention plugin cannot manage versions unless its author explicitly writes that logic.

## 2. Comparison Table: Purpose, Scope, Limitations

| Criterion | Version Catalog | Dependency Platform | Dependency Locking | Convention Plugin |
| --- | --- | --- | --- | --- |
| Primary question | Which alias is used for a dependency/plugin? | Which version constraints participate in resolution? | Which resolved versions are preserved? | Which shared build rules are applied? |
| Typical configuration | `gradle/libs.versions.toml` | `java-platform` plugin, Maven BOM | `dependencyLocking`, `gradle.lockfile` | Precompiled script/binary plugin |
| Primary output | Typed accessors and dependency requests | Version constraint metadata | Lock state of the resolved graph | Configured plugins, tasks, extensions/configurations |
| Version in file is absolute? | No | Not for regular platform constraints | Records resolved version for verification | Not a standalone version mechanism |
| Auto-adds libraries to classpath? | No | No; consumer must still request the module | No | Only if the plugin actively declares dependencies |
| Auto-sets Java toolchain/test framework? | No | No | No | Possible |
| Default scope | Build using that catalog | Consumers importing the platform | Configurations with locking enabled and resolved | Projects applying the plugin |
| Tied to Maven repositories? | Aliases do not replace repositories | Platform can be a project or published module | Locks do not replace repositories/caches | Plugin can configure repositories if needed |
| Aids CI reproducibility? | Standardizes declarations | Aligns constraints | Preserves selected results | Standardizes build logic |
| Replaces dependency verification? | No | No | No | No |

Remember in one sentence: **catalogs name; platforms constrain; locking preserves results; convention plugins standardize how builds run**.

## 3. Version Catalog: Names, Modules, Versions, and Bundles

Gradle usually auto-detects `gradle/libs.versions.toml` and generates the default catalog named `libs` for projects in the main build. Example:

```toml
[versions]
junit = "5.10.2"
junit-platform = "1.10.2"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version = "3.14.0" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
junit-platform-launcher = { module = "org.junit.platform:junit-platform-launcher", version.ref = "junit-platform" }

[bundles]
junit-testing = ["junit-jupiter", "junit-platform-launcher"]
```

Kotlin DSL in a Java project:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.platform.launcher)
}
```

TOML has three library-related layers:

- **`[versions]`**: version labels reused via `version.ref`.
- **`[libraries]`**: aliases mapped to module coordinates and optionally versions.
- **`[bundles]`**: groups multiple library aliases under one shared name.

Catalogs also have `[plugins]` to declare plugin aliases, for instance:

```toml
[plugins]
spotless = { id = "com.diffplug.spotless", version = "6.25.0" }
```

And a project with a suitable plugin/repository can use:

```kotlin
plugins {
    alias(libs.plugins.spotless)
}
```

The Spotless snippet is a **separate illustration**, not a required part of the Java 17 project in the hands-on section. Plugin aliases do not create plugin repositories; external plugins must be resolvable via proper `pluginManagement.repositories` configuration.

### 3.1. A Catalog Only Creates Requests, Not Locked Resolved Versions

Example alias:

```toml
[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version = "3.12.0" }
```

and the project declares `implementation(libs.commons.lang3)`. Gradle receives a version request for `3.12.0`. If the graph also requests `3.14.0` or has a matching platform constraint, conflict resolution can select `3.14.0`.

Therefore **requested version differs from resolved version**. A catalog does not stop transitive dependencies from introducing other version requests into the graph, does not automatically apply `strictly`, and does not replace dependency locking.

Verification command in an appropriate Java project:

```bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

In a multi-project build, target the right project:

```bash
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

Read the output to see requested and selected versions rather than looking only at TOML.

### 3.2. Aliases Can Omit Versions

When a version is managed by a platform, the alias only needs the module:

```toml
[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3" }
```

Kotlin DSL remains:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

However, the build must have a **proper source of version information** from a platform, constraint, or another request in the graph. Without any version source, resolving the module will fail. Leaving an alias versionless is a **design choice**, not inherently right or wrong.

### 3.3. An Alias Is Not the Real Coordinate

If you rename `commons-lang3` to `text-utils` in TOML and use `libs.text.utils`, the library still has coordinates `org.apache.commons:commons-lang3`. Renaming an alias changes neither Java packages, published JAR names, nor the dependency graph if the underlying module/version stay the same.

### 3.4. Catalogs in Included Builds

When using `includeBuild("build-logic")`, `build-logic` is an **independent build with its own settings**. Do not assume the main build's `libs` accessor automatically appears inside the included build. If `build-logic` needs a catalog, you must actively define/import it in the included build's settings or design an appropriate way to pass data.

In the main example, the convention plugin will **not use `libs`**, avoiding any dependency on the root catalog inside `build-logic`.

## 4. Dependency Platform: A Set of Version Constraints

A platform differs from a catalog because it participates in **Gradle version resolution**. There are two common forms:

- **Local Java platform project** applying the `java-platform` plugin and publishing constraints.
- **External BOM/platform** published to a Maven repository and imported via `platform("group:artifact:version")`.

A platform is not a list of dependencies the app is guaranteed to include. It provides constraints when those modules are requested in the graph.

### 4.1. Local `java-platform`

In project `:platform`, `platform/build.gradle.kts`:

```kotlin
plugins {
    id("java-platform")
}

dependencies {
    constraints {
        api("org.apache.commons:commons-lang3:3.14.0")
    }
}
```

Consumer:

```kotlin
dependencies {
    implementation(platform(project(":platform")))
    implementation("org.apache.commons:commons-lang3")
}
```

Constraints from `:platform` participate in resolution for the consuming project. The line `implementation("org.apache.commons:commons-lang3")` remains essential: a platform **does not auto-add all modules it mentions**.

If the app uses a versionless catalog alias, you can write:

```kotlin
dependencies {
    implementation(platform(project(":platform")))
    implementation(libs.commons.lang3)
}
```

That combination is used in the hands-on project.

### 4.2. Regular Platforms Do Not Force Versions Absolutely

Suppose a platform has a constraint for version `3.14.0`, and another project or dependency requests a different version. Gradle evaluates all version selectors, constraints, attributes, and conflict resolution rules to choose the outcome.

Avoid memorizing “platform always wins” or “catalog always wins” as rules. A **regular platform** injects appropriate constraints/recommendations into resolution, not a command overriding all other version requirements.

Stronger version constraints exist:

```kotlin
dependencies {
    constraints {
        api("org.apache.commons:commons-lang3") {
            version {
                strictly("3.14.0")
            }
        }
    }
}
```

This is an **alternative** to a simple platform constraint, not code you must always add. Strict versions can cause resolution failures when incompatible with the rest of the graph.

### 4.3. `platform` and `enforcedPlatform`

| Syntax | Meaning | Caution |
| --- | --- | --- |
| `platform(project(":platform"))` | Imports constraints of a local platform | Outcome still participates in general version resolution |
| `platform("group:bom:version")` | Imports a published BOM or platform | Requires matching repository and BOM |
| `enforcedPlatform(...)` | Imports constraints with stronger coercive semantics | Can force transitive consumers; be especially careful in published libraries |

Using `enforcedPlatform` carelessly to “fix all version conflicts” can force other consumers onto unsuitable versions. For Java libraries, regular platforms and clearly designed constraints are usually healthier choices.

### 4.4. Maven BOM

For example, a project can import a published BOM:

```kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.3.4"))
}
```

This only illustrates importing a BOM; the Java 17 project in section 7 **does not need Spring Boot**. A BOM describes dependency version management; it neither dumps every listed dependency onto the classpath nor applies the Spring Boot plugin.

## 5. Dependency Locking: Saving the Resolved Graph in a Controlled Way

Catalogs and platforms primarily supply **inputs to resolution**. Locking saves the **module versions chosen by Gradle** in managed configurations.

In `app/build.gradle.kts`:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

This enables locking mode; it **does not generate a full lockfile immediately**. You must resolve target configurations with lock writing enabled:

```bash
./gradlew :app:test :app:run --write-locks
```

With the common Gradle layout, this creates/updates:

```text
app/gradle.lockfile
```

The lockfile stores resolved version metadata for the configurations included in the write pass. Depending on the graph, it can list transitive dependencies as well, not only the app's direct declarations.

Model:

```text
Catalog alias / version request
             + Platform constraints
             + Transitive metadata
             + Resolution rules
                        |
                        v
               resolved dependencies
                        |
               --write-locks
                        v
                gradle.lockfile
                        |
             Next build run
                        |
                        v
        verify resolution against lock state
```

### 5.1. Locking Does Not Replace Catalogs or Platforms

- Catalogs make declarations easy to read and write consistently.
- Platforms give meaningful constraints to version resolution.
- Lockfiles preserve the **selected outcome** produced by those mechanisms.

You can use locking without a catalog, or catalogs/platforms without locking. However, for reproducible CI builds, lockfiles tracked in version control provide significant added value.

### 5.2. Per-Configuration Locking

`lockAllConfigurations()` enables the broad policy across the project's configurations. However, an unresolved configuration **does not gain lock entries** merely from calling that method. To target a single configuration:

```kotlin
configurations.named("runtimeClasspath") {
    resolutionStrategy.activateDependencyLocking()
}
```

This snippet belongs inside a project with the Java plugin or a plugin creating `runtimeClasspath`. Do not paste multiple locking strategies together without a clear goal.

An application has `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, and `testRuntimeClasspath`; their dependency graphs can differ. Generating locks requires resolving all configurations your organization intends to manage.

### 5.3. Updating Locks When Upgrading Versions

Safe workflow:

1. Update the version catalog, platform constraints, or dependency declarations per reviewed changes.
2. Run tasks or resolve configurations needing updates with `--write-locks`.
3. Inspect the `gradle.lockfile` diff.
4. Run appropriate compile/test/integration tests.
5. Commit the version policy change and lockfile together.

Example:

```bash
./gradlew :app:test :app:run --write-locks
```

When selectively updating a subset of dependencies after policy changes, Gradle also provides `--update-locks`:

```bash
./gradlew :app:test --update-locks org.apache.commons:commons-lang3
```

This command does not magically swap every constraint to the latest release; it updates locks for the specified module within the running resolution scope. If a platform still prohibits a newer version, `--update-locks` does not bypass that policy.

### 5.4. Lockfiles Do Not Store Artifact Checksums

Lock state primarily records **module versions** and their configuration mappings; it does not ensure a JAR has identical bytes if a repository replaces an artifact in place. To verify checksums/signatures and integrity, use **dependency verification** alongside repository policies.

Lockfiles also do not lock all plugin versions as a complete plugin management solution. Plugin aliases, `pluginManagement`, and plugin repositories are separate pieces that must be managed properly.

## 6. Convention Plugin: Packaging Shared Build Configuration

A convention plugin is a team-authored plugin allowing multiple projects to apply one shared set of conventions, such as:

- Applying `java` or `java-library` by role.
- Configuring a Java 17 toolchain.
- Setting UTF-8 encoding on `JavaCompile` tasks.
- Configuring `Test` to use JUnit Platform.
- Enabling compiler warnings/test logging/quality plugins if needed.
- Optionally declaring dependencies, platforms, or enabling locking when the team chooses.

The last point is crucial: a convention plugin **can** configure platforms/locking, yet it does **not** do so automatically just because it is called a convention plugin.

### 6.1. Why Use a Plugin Instead of Copying Code?

If 30 projects all repeat:

```kotlin
java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

tasks.withType<org.gradle.api.tasks.compile.JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

upgrading from Java 17 to a newer release could require editing dozens of scripts. Extracting shared logic into a convention plugin gives conventions one owner, reduces copy-paste, and simplifies testing.

### 6.2. Build Logic Approaches

| Solution | Suitable When |
| --- | --- |
| Precompiled script plugin in included build `build-logic` | Want structured DSL conventions reusable across many projects |
| Binary plugin written in Java/Kotlin/Groovy | Logic is complex or requires thorough unit testing |
| `buildSrc` | Small build placing shared logic directly, accepting `buildSrc` lifecycle traits |
| `subprojects { ... }` in root | Simple setup; scales poorly and couples projects together |

In the hands-on project, we use a **precompiled Kotlin DSL script plugin** inside an included build named `build-logic`. This is a common multi-project pattern that requires no public plugin publishing.

## 7. Complete Sample Project: All Four Mechanisms With Java 17

The following example shows all four components **working together**. It consists of two main projects `:platform`, `:app`, and an included build `build-logic`:

```text
dependency-policy-demo/
├── settings.gradle.kts
├── gradle/
│   └── libs.versions.toml
├── platform/
│   └── build.gradle.kts
├── app/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/Main.java
│       └── test/java/demo/MainTest.java
└── build-logic/
    ├── build.gradle.kts
    └── src/main/kotlin/java17-conventions.gradle.kts
```

Use a modern Gradle version compatible with JDK 17 and have JDK 17 available or a proper toolchain provisioning setup. First-time library resolution requires internet access and Maven Central (or a pre-populated cache/proxy). No Android SDK is needed.

### 7.1. Settings

**File `settings.gradle.kts`:**

```kotlin
pluginManagement {
    includeBuild("build-logic")
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "dependency-policy-demo"
include("platform", "app")
```

`pluginManagement.includeBuild` lets the main build discover plugins provided by `build-logic`. `dependencyResolutionManagement.repositories` supplies Maven Central for app dependencies. `include("platform", "app")` registers the main build's two subprojects; `build-logic` is not a `:build-logic` subproject of the main build, but a **separate included build**.

### 7.2. Catalog

**File `gradle/libs.versions.toml`:**

```toml
[versions]
junit = "5.10.2"
junit-platform = "1.10.2"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
junit-platform-launcher = { module = "org.junit.platform:junit-platform-launcher", version.ref = "junit-platform" }
```

The `commons-lang3` alias **omits** a version: the platform supplies the constraint for this module. Both JUnit 5 libraries have version requests in the catalog. No external plugin aliases need to be downloaded.

### 7.3. Platform

**File `platform/build.gradle.kts`:**

```kotlin
plugins {
    id("java-platform")
}

dependencies {
    constraints {
        api("org.apache.commons:commons-lang3:3.14.0")
    }
}
```

`java-platform` designates the project as a container of dependency constraints. No `src/main/java` or Java class is needed in `:platform`. Constraint `3.14.0` does not give every consumer `commons-lang3` automatically; app must import the platform and request the module.

### 7.4. Included Build Providing the Convention Plugin

**File `build-logic/build.gradle.kts`:**

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
```

In this snippet, the `kotlin-dsl` token must be wrapped in backticks per Kotlin DSL syntax; the rendered code fence above contains `plugins { `kotlin-dsl` }` with backticks. This built-in `kotlin-dsl` plugin compiles precompiled script plugins.

**File `build-logic/src/main/kotlin/java17-conventions.gradle.kts`:**

```kotlin
plugins {
    java
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

tasks.withType<org.gradle.api.tasks.compile.JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.withType<org.gradle.api.tasks.testing.Test>().configureEach {
    useJUnitPlatform()
}
```

The filename `java17-conventions.gradle.kts` produces plugin ID `java17-conventions`. The plugin applies `java`, sets Java 17, encoding, and configures `Test`. It **does not** automatically add JUnit Jupiter to test dependencies and **does not** create a lockfile on its own.

In a build with a suitable JDK, Gradle compiles the precompiled script plugin to apply to app. If external plugins are needed inside `build-logic`, configure repositories and dependencies for the included build; the root catalog is not available there by default.

### 7.5. App: Wiring All Four Components Together

**File `app/build.gradle.kts`:**

```kotlin
plugins {
    application
    id("java17-conventions")
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    implementation(platform(project(":platform")))
    implementation(libs.commons.lang3)

    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.platform.launcher)
}

dependencyLocking {
    lockAllConfigurations()
}
```

Breakdown of each part:

1. **Convention plugin:** `id("java17-conventions")` applies Java 17, UTF-8, and JUnit Platform policies.
2. **Platform:** `platform(project(":platform"))` injects the `commons-lang3` version constraint into the graph.
3. **Catalog:** `libs.commons.lang3`, `libs.junit.jupiter`, `libs.junit.platform.launcher` generate the respective dependency requests.
4. **Locking:** `lockAllConfigurations()` enables resolved-version locking policy for managed configurations when resolved.

`application` provides the `run` task and suitable Java capabilities; the convention plugin also applying `java` does not create two separate applications.

### 7.6. Java 17 Program

**File `app/src/main/java/demo/Main.java`:**

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String input = "hello from gradle";
        System.out.println(StringUtils.capitalize(input));
    }
}
```

`StringUtils.capitalize` capitalizes only the first character, not every word.

**File `app/src/test/java/demo/MainTest.java`:**

```java
package demo;

import org.apache.commons.lang3.StringUtils;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class MainTest {
    @Test
    void capitalizesFirstCharacter() {
        assertEquals("Hello", StringUtils.capitalize("hello"));
    }
}
```

This is a JUnit Jupiter test. The convention plugin selects JUnit Platform; dependency `junit-jupiter` supplies the appropriate JUnit API/engine, and `junit-platform-launcher` is declared for test runtime.

### 7.7. Build Commands and Output

If the repo already has a Gradle Wrapper, use it. For a brand-new folder without a Wrapper, the machine needs a compatible preinstalled Gradle to run once:

```bash
gradle wrapper
```

On Linux/macOS:

```bash
./gradlew :app:run --quiet
./gradlew :app:test --console=plain
```

On Windows PowerShell:

```powershell
.\gradlew.bat :app:run --quiet
.\gradlew.bat :app:test --console=plain
```

When dependencies and toolchains are properly supplied, stdout **printed by Main** is:

```text
Hello from gradle
```

This is not a promise that all Gradle output is one line; the first run may emit download/environment messages. Verify JUnit execution via `:app:test` status and the report:

```text
app/build/reports/tests/test/index.html
```

XML test results typically sit under `app/build/test-results/test`. When tests report `NO-SOURCE` or `SKIPPED`, do not claim tests executed successfully.

### 7.8. Writing the Dependency Lockfile

With `dependencyLocking` enabled, run:

```bash
./gradlew :app:test :app:run --write-locks
```

After resolution, Gradle normally creates/updates:

```text
app/gradle.lockfile
```

Lock state may include transitive dependencies and multiple resolved configurations. Never hand-write a lockfile based solely on the two dependency lines in app.

Run normally again:

```bash
./gradlew :app:test :app:run
```

In CI and Git workflows, commit the lockfile alongside the catalog/platform/build scripts to control selected versions. For other projects, each project's lockfile must be managed individually; do not assume app's lockfile locks graphs across all projects.

## 8. Verifying Each Tool's Role via Experiments

### 8.1. Renaming an Alias in the Catalog

In TOML, rename alias `commons-lang3` to `text-utils`, keeping `module` unchanged and still versionless. In app, change:

```kotlin
implementation(libs.commons.lang3)
```

to:

```kotlin
implementation(libs.text.utils)
```

Since the module remains `commons-lang3` and the platform is unchanged, the resolved dependency stays the same. Alias names are an **interface for build scripts**, not the Maven artifact's identity.

### 8.2. Removing the Platform While Keeping a Versionless Alias

In a copy, remove:

```kotlin
implementation(platform(project(":platform")))
```

while keeping `implementation(libs.commons.lang3)`. Now the module has neither a catalog-declared version nor a platform constraint. Without another version source in the graph, Gradle lacks enough information to pick a module version and resolution fails.

This experiment shows the catalog only names the dependency, whereas the platform can be the **primary source of version policy**. Restore the platform after testing.

### 8.3. Making the Catalog Request a Version Different From the Platform

Change the TOML alias to:

```toml
[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version = "3.12.0" }
```

keeping the platform constraint at `3.14.0`. Without an existing lock overriding it or other constraints, Gradle normally selects `3.14.0` via version conflict resolution. Verify instead of guessing:

```bash
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

This result proves **a version in a catalog is a request**, with no guarantee it will be the final selected version. When a lockfile already exists, follow the lock-update process rather than drawing inaccurate conclusions from this experiment.

### 8.4. Updating a Platform Constraint While a Lockfile Exists

Suppose the organization validates a newer compatible `commons-lang3` version and changes constraint `3.14.0` in `:platform`. Do not expect the lockfile to update automatically on a regular build. A valid workflow is:

```bash
./gradlew :app:test :app:run --write-locks
```

Then inspect the lockfile diff, re-run without `--write-locks`, and review the outcome. To selectively update one module, consider `--update-locks`. This highlights the difference: **a platform is policy; locking is resolved state**.

### 8.5. Removing the Convention Plugin

Temporarily remove `id("java17-conventions")` in app while keeping `application`. Java tasks still exist via the application plugin, yet Java 17 toolchain, UTF-8 encoding, and `useJUnitPlatform()` **provided by the convention plugin** are no longer configured per lab conventions.

Behavior depends on the active JDK and remaining Gradle setup. Never assume simply having a JUnit Jupiter dependency makes every `test` task automatically run JUnit Platform. Restore the plugin before running official tests again.

### 8.6. Unwritten Lock vs Written Lock

`lockAllConfigurations()` is not yet a concrete list of versions. Only after running `--write-locks` and having a reviewed lockfile does the build have an enforced lock state. Locking does not replace choosing proper dependencies upfront; it preserves the chosen result.

## 9. DependencyInsight, Outgoing Variants, and Inspecting Graphs

Useful commands in this example:

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew :platform:outgoingVariants
./gradlew javaToolchains
```

Meaning:

- `dependencies`: inspects the resolved graph for the **exact configuration**.
- `dependencyInsight`: reveals why a version was chosen, where requests originated, and whether platforms/constraints participated.
- `outgoingVariants`: shows variants exposed by the platform project per its plugin/model.
- `javaToolchains`: lists toolchains discovered by Gradle, useful when Java 17 is unavailable.

Do not blame dependency version errors on Java toolchains or vice versa. Both issues can appear in the same build and must be checked separately.

## 10. Platforms, Locking, and Security/Compliance

Platforms and locking help version consistency, yet they do not complete the entire trust chain:

- **Repository policy:** do modules come from approved sources?
- **Dependency verification:** do artifact checksums/signatures match?
- **License/security review:** is the library permitted and vetted for risks?
- **Dependency locking:** are resolved versions consistent across builds?
- **Platform constraints:** do modules obey shared version policies?

If an artifact is republished under the same `group:artifact:version` with modified contents, version locking **does not verify byte contents**. If CI lacks repository access/credentials, even a valid lockfile cannot fetch artifacts. When using an internal Maven repository, maintain least-privilege access and keep tokens out of build scripts.

Regular releases need a workflow for dependency updates, tests, CVE/license checks, and lockfile reviews. Locks should neither be bypassed on failure nor frozen forever without updates.

## 11. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Unresolved reference: libs` | Catalog not loaded, wrong build scope, included build lacks catalog | Check `gradle/libs.versions.toml` and settings |
| Alias not recognized by IDE | Wrong alias name or model not synced | Inspect TOML, reload Gradle model |
| Library declared in TOML yet app misses classes | Alias not used in dependencies | Add to `implementation`/proper configuration |
| Resolved version differs from catalog | Constraints/graph/lock govern selection | Run `dependencyInsight` |
| Imported platform yet classpath has no libraries | Platform does not auto-add dependencies | Declare direct/transitive modules properly |
| `java-platform` lacks `constraints.api` | Missing plugin or wrong configuration | Use `plugins { id("java-platform") }` |
| Enforced platform breaks consumers | Overly aggressive version coercion | Revisit regular platform and constraints |
| Upgraded platform yet build fails on lock | Lock state not updated for new graph | Review and run `--write-locks` |
| Lockfile missing expected dependency | Corresponding configuration not resolved/locked | Run resolution task on that configuration |
| Offline build fails despite lock | Artifacts/metadata missing from cache | Check repository/cache/`--offline` |
| `java17-conventions` not found | Missing `includeBuild("build-logic")` or wrong plugin ID/filename | Check settings/file paths |
| `build-logic` cannot see `libs` | Independent included build; catalog not auto-shared | Explicitly configure catalog for included build if needed |
| JUnit 5 tests do not run | Missing dependencies or `useJUnitPlatform()` | Check plugin and `Test` task config |
| Java compiles with version other than 17 | Convention plugin not applied or toolchain missing | Run `javaToolchains` and `compileJava --info` |
| CI fetches different artifact than laptop with same versions | Differing repos, checksums, JDK, or environment | Govern verification, Wrapper, toolchains, CI |
| Build shows `UP-TO-DATE` without caching output | Up-to-date checks and build cache are separate mechanisms | Distinguish `UP-TO-DATE` from `FROM-CACHE` |

### Short Debugging Workflow

1. **Locate the real module:** which `group:artifact` does the TOML alias map to?
2. **Locate version sources:** catalog, platform, constraint, direct dependency, or transitive?
3. **Check configuration:** `compileClasspath` or `runtimeClasspath`? Was the platform imported?
4. **Check lock state:** was the lockfile created/committed/updated?
5. **Run `dependencyInsight`** and read the selected version.
6. **For Java/toolchain errors,** check the convention plugin and JDK instead of blindly changing dependencies.
7. **For artifact download errors,** check Maven repositories, network, credentials, and verification.
8. **Run real tests,** not just dependency graph inspections.

## 12. Responsibility Boundaries in an Organization

A maintainable division of ownership:

| Ownership Area | What Should Be Managed |
| --- | --- |
| `gradle/libs.versions.toml` | Alias names, module coordinates, appropriate version requests |
| `:platform` | Constraints for libraries needing alignment |
| `app/gradle.lockfile` | Resolved versions of app per locking configuration |
| `build-logic` | Java toolchains, test framework config, convention tasks/plugins |
| `settings.gradle.kts` | Project includes, plugin builds, repository policies |
| `gradle/wrapper` | Gradle distribution for the team/CI |
| Dependency verification metadata | Artifact integrity if the project uses verification |

Small projects do not necessarily need every single area. Yet as builds grow across modules, separating responsibilities lets you answer “where did this version come from?” and “where did this JUnit config come from?” without reading every build script.

**Tip:** if a convention plugin wants to automatically add a platform dependency, make that explicit in the plugin or create a dedicated dependency-policy plugin. Never silently force every module—including platform projects or non-Java modules—into unsuitable configurations.

## 13. Applied Exercises

**Exercise A — Matching tools to functions.** Given four needs: naming libraries, aligning constraints, preserving resolved versions, and configuring Java 17/JUnit, choose the right tool for each and explain why they do not replace one another.

**Exercise B — Running the sample project.** Create the files from section 7, run `:app:run` and `:app:test`, and verify stdout `Hello from gradle` along with test reports. Where does the Java 17 toolchain come from? Where does the `commons-lang3` version come from?

**Exercise C — Renaming an alias.** Rename `commons-lang3` to `text-utils` in the catalog, update the accessor in app, then run `dependencyInsight`. Why did the underlying module stay unchanged?

**Exercise D — Removing the platform.** Keep the versionless `commons-lang3` alias while removing the platform import from app. Predict the resolution outcome and reason. Restore afterward.

**Exercise E — Platform and catalog conflict.** Add version request `3.12.0` to the catalog alias in a copy while keeping platform constraint `3.14.0`. Inspect `dependencyInsight`. When a lockfile already exists, what must be done before concluding which version is selected?

**Exercise F — Creating a lockfile.** Run `:app:test :app:run --write-locks`, open `app/gradle.lockfile`, and inspect module versions and configurations. Run normally again. Why should this file be committed in a CI workflow?

**Exercise G — Upgrading version policy.** Change the platform constraint to a team-verified compatible version. Update the lock per workflow and inspect the diff. Why does a lockfile not automatically “follow” every platform change without an explicit update step?

**Exercise H — Removing the convention plugin.** In a copy of app, remove plugin `java17-conventions` and observe differences in Java toolchain and the `test` task. Try running tests, then restore the plugin. Which parts belong to the convention plugin and which to JUnit dependencies?

**Exercise I — Comparing caches.** After creating a lockfile, run `--offline` on a machine with a warm cache versus a clean environment. Explain why having a lockfile alone does not guarantee an offline build succeeds.

**Exercise J — Multi-application architecture.** Design a build with a shared `:platform`, catalog aliases, role-based convention plugins, and per-app lockfiles. Outline how the team reviews platform and lockfile changes without creating hidden coupling.

### Self-Check Questions

1. Does a version catalog automatically place libraries onto the classpath?
2. Is a version written in TOML guaranteed to be the final resolved version?
3. Does a platform constraint automatically download every dependency it mentions?
4. How do `platform(...)` and `enforcedPlatform(...)` differ?
5. How does `strictly(...)` differ from a regular version constraint?
6. Does `lockAllConfigurations()` create a lockfile if no configurations have been resolved yet?
7. Which flag is commonly used to write lock state?
8. Why must lockfiles be reviewed on every dependency upgrade?
9. Does a lockfile verify artifact checksums?
10. Does a convention plugin automatically manage all versions?
11. Why does `build-logic` not automatically see the main build's `libs` catalog?
12. Which file produces precompiled plugin ID `java17-conventions`?
13. How do `useJUnitPlatform()` and `testImplementation(libs.junit.jupiter)` solve two different tasks?
14. Can you use a catalog without a platform?
15. Can you use a platform without a catalog?
16. Why does CI need Wrapper, toolchains, repositories, and lock state rather than just a catalog?
17. When `dependencyInsight` shows a version different from TOML, which version sources should you check?
18. How do `--offline` and `--write-locks` affect two different parts of the build?
19. When is a convention plugin preferable to copying a `subprojects` block?
20. Which experiment demonstrates that platforms and convention plugins serve different roles?

**Takeaway:** **Version catalogs** clarify names and create dependency requests; **platforms** supply constraints to pick compatible versions; **dependency locking** preserves the graph's resolved versions; **convention plugins** reuse Gradle configuration logic. Combine them with clear boundaries and verify via `dependencyInsight`, lockfiles, Java compilation, and real tests to achieve maintainable and reliable builds.