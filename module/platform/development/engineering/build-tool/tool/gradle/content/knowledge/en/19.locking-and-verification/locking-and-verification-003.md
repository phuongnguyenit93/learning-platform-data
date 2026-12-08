# Creating, Updating, and Verifying Dependency Lockfiles in Gradle

In a Java project, the same dependency line can produce different versions over time. For example, `implementation("org.apache.commons:commons-lang3:3.+")` requests **a compatible version from the 3.x branch**, without specifying a fixed version. When a Maven repository publishes a new version, a build on another machine or on CI can resolve a different module version, even when source code and build scripts have not changed.

**Dependency locking** is Gradle's mechanism for saving **the versions actually resolved** into a `gradle.lockfile` file and using that state to check and constrain subsequent resolutions. This lets you keep the dependency graph stable in daily work while **updating intentionally** when you want to upgrade versions.

This lesson belongs to the **Locking and Verification** section of Gradle Build Tool. It guides you from principles to practice: enabling locking, creating lockfiles, reading their contents, updating all or selectively, verifying state, organizing lockfiles in multi-project builds, using `DEFAULT`/`STRICT`/`LENIENT`, distinguishing version locking from checksum verification, handling common errors, and integrating checks into Git/CI.

> **Core principle:** A lockfile records **dependency versions after Gradle resolution**; it does not record JAR byte hashes, does not replace dependency declarations, and does not guarantee an artifact at the same coordinates is safe. To verify artifact integrity, you also need **dependency verification**.

## 1. What problem does dependency locking solve?

Suppose `build.gradle.kts` has:

```kotlin
dependencies {
    implementation("com.example:client:1.+")
}
```

This is **illustrative notation**, not requiring the `com.example:client` artifact to exist. If two resolution times see different versions:

```text
Day A:
  requested: com.example:client:1.+
  resolved:  com.example:client:1.4

Day B:
  requested: com.example:client:1.+
  resolved:  com.example:client:1.5
```

The build can behave differently even without source edits. Not only direct dependencies change: **transitive dependencies** can also be upgraded by conflict resolution, platform constraints, or publishers updating metadata.

Once locking is activated and proper state is created, Gradle writes the **selected** version to the lockfile. In later resolutions, that version is constrained and will not drift to a new release merely because it matches a dynamic version selector.

### Does locking mean the entire build is "frozen"?

No. A lockfile does not automatically fix:

- JDK/toolchain, Gradle Wrapper version, OS, compiler flags, and build environment.
- Contents of an artifact that **changes while keeping the same version** (especially changing or `-SNAPSHOT` dependencies).
- Files built by another project, local file dependencies, or source dependencies handled by separate mechanisms.
- Gradle plugins and the buildscript classpath **if the relevant configurations have not been locked separately**.
- Configurations that do not have locking enabled or were never resolved when writing locks.

Therefore, combine lockfiles with the Gradle Wrapper, source control, dependency verification, appropriate toolchain versions, and CI tests when high reproducibility is required.

## 2. Distinguishing declared version, resolved version, and locked version

| Concept | Example | Meaning |
| --- | --- | --- |
| **Declared/requested** | `3.+`, `[3.16,4.0)`, `3.16.0` | Constraint requested by the build author in DSL/metadata |
| **Resolved/selected** | `3.17.0` | Version Gradle actually selected for a configuration |
| **Locked** | `org.apache.commons:commons-lang3:3.17.0` | Version saved in lock state and used to check later resolutions |
| **Artifact checksum** | SHA-256 of the JAR | **Byte-content** fingerprint, managed by dependency verification, not dependency locking |

Declaring `implementation("g:a:1.0")` **does not guarantee the resolved version is always 1.0**; other dependencies or constraints can cause Gradle to pick 1.2.0 if rules allow. A lockfile records the **selected** version, rather than blindly copying the version number in the build script.

Gradle uses lock state as a **strict version constraint** during resolution: if the build declares a new version incompatible with the locked version, resolution fails and requires an intentional lock-state update.

### `version catalog` differs from `gradle.lockfile`

In `gradle/libs.versions.toml`, you might write:

```toml
[versions]
commonsLang = "3.16.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang" }
```

A Version Catalog helps **centralize version declarations**, but does not store every transitive module chosen by Gradle for each resolved configuration. The lockfile is the **post-resolution** lock state. The two mechanisms complement rather than replace each other.

Similarly, a BOM/platform or dependency constraints can bound or align versions; they do not automatically create a lockfile unless you enable locking and write lock state.

## 3. Enabling dependency locking in the right place

Gradle enables locking per **configuration**, because each configuration is a dependency graph that can be resolved independently. For a Java project, you typically care about `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, `testRuntimeClasspath`, `annotationProcessor`, `testAnnotationProcessor`, etc.

### Approach A: enable for all project configurations

In `build.gradle.kts`:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

This is concise for a project needing to save dependency state for **resolvable** configurations. When a configuration is merely a declarable dependency bucket and cannot be resolved, activating locking on it produces no actual lock state.

**Important note:** `lockAllConfigurations()` on a project **does not automatically lock `buildscript` configurations**. Nor is it **a command that automatically resolves every configuration**: the lockfile only records configurations resolved during a specific execution.

### Approach B: lock only targeted configurations

Example for a project with the Java plugin applied:

```kotlin
configurations.named("compileClasspath") {
    resolutionStrategy.activateDependencyLocking()
}

configurations.named("runtimeClasspath") {
    resolutionStrategy.activateDependencyLocking()
}
```

If you only enable these two configurations, do not assume test classpaths or annotation processor dependencies are locked as well. Selective locking is useful when you clearly know which CI workflows resolve which configurations and want to narrow the scope of change.

### Disabling locking for one configuration

When a build has enabled broad locking yet one configuration does not need locking:

```kotlin
configurations.named("someResolvableConfiguration") {
    resolutionStrategy.deactivateDependencyLocking()
}
```

This is a **fragment**, used only when a configuration with that name has already been created and you have a valid reason to skip locking. Avoid disabling production `runtimeClasspath` just so a failing build can run: that hides drift that needs inspection.

## 4. Runnable example: Java 17 application with a lockfile

To see the full **create -> verify -> update** lifecycle, use a standalone Java project, an external dependency available on Maven Central, and the Gradle Wrapper. The example uses a **fixed initial version**; locking is still useful because it records the resolved graph and helps control changes. Dynamic version selectors are discussed later.

### 4.1. Directory structure

```text
dependency-locking-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/...
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
```

A valid Gradle Wrapper, a JDK compatible with the Gradle version in use, and an available Java 17 toolchain (or environment-configured provisioning) are required. Internet access or an appropriate Gradle cache is needed to download Commons Lang from Maven Central.

### 4.2. The `settings.gradle.kts` file

```kotlin
rootProject.name = "dependency-locking-demo"
```

### 4.3. Complete `build.gradle.kts` file

```kotlin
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
    mainClass.set("demo.Main")
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.16.0")
}

dependencyLocking {
    lockAllConfigurations()
}
```

Explanation:

- `application` applies the Java plugin, adding the `run` task and required configurations.
- `mavenCentral()` is where Gradle looks up external dependencies.
- Java toolchain selects the JDK used for Java tasks per the build configuration.
- `implementation(...)` places Commons Lang on the appropriate compile/runtime classpaths.
- `lockAllConfigurations()` activates locking on project configurations, **without resolving them by itself**.
- Without `gradle.lockfile`, you must perform the lock-creation step; in default mode, missing state does not automatically create a lock without a write operation.

### 4.4. The `src/main/java/demo/Main.java` file

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    public static void main(String[] args) {
        String text = StringUtils.capitalize("gradle");
        System.out.println("Hello " + text);
    }
}
```

`StringUtils.capitalize("gradle")` returns `"Gradle"`. The program needs no `test` dependency or annotation processor, so the example focuses on a single external module.

### 4.5. Initial verification commands

Linux/macOS:

```bash
./gradlew --version
./gradlew run --quiet
```

PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat run --quiet
```

When the build is valid, **stdout produced by Java Main** is:

```text
Hello Gradle
```

`run` uses the dependencies resolved for the application runtime. There may be separate Gradle console output or environment warnings; the two words `Hello Gradle` are the result to verify from the Java source.

Running `run` the first time when **no lockfile exists yet** in `DEFAULT` mode does not mean locks were written. You must use the `--write-locks` step to generate state.

## 5. Creating `gradle.lockfile` for the first time with `--write-locks`

From the example project root:

```bash
./gradlew dependencies --write-locks --console=plain
```

On Windows:

```powershell
.\gradlew.bat dependencies --write-locks --console=plain
```

The `dependencies` task is a **dependency graph report**, not a compile task; combined with `--write-locks`, it forces resolution of eligible configurations and lets Gradle write the lock state of the resolved configurations.

After the command succeeds, expect the file:

```text
dependency-locking-demo/
├── build.gradle.kts
├── settings.gradle.kts
├── gradle.lockfile
└── src/...
```

In an example with only one external module, an **illustrative snippet** of `gradle.lockfile` might look like:

```properties
# This is a Gradle generated file for dependency locking.
# Manual edits can break the build and are not advised.
# This file is expected to be part of source control.
org.apache.commons:commons-lang3:3.16.0=compileClasspath,runtimeClasspath,testCompileClasspath,testRuntimeClasspath
empty=annotationProcessor,testAnnotationProcessor
```

**Do not treat this block as a line-for-line guaranteed lockfile** for every Gradle/Java plugin version. The list of recorded configurations and the `empty` line depend on the configurations actually resolved and enabled for locking; entry/configuration ordering is sorted by Gradle for clean diffs. Read **the actual file generated by Gradle** in your project.

### How to read each line

A line of the form:

```text
group:artifact:version=configuration1,configuration2
```

means artifact `group:artifact:version` is present in the **resolved graph** of the listed configurations. A line `empty=annotationProcessor,testAnnotationProcessor` states those configurations were recorded as **having no external modules** in that resolution.

Do not manually edit `empty=` to force a configuration to look "valid," nor manually type module versions into the lockfile. **Gradle is what generates and updates lock state.**

### What to check if no lockfile appears?

- Was `dependencyLocking { lockAllConfigurations() }` applied to the right **project**?
- Did the task you ran actually resolve a **locked** configuration?
- Which project root are you in? In a multi-project build, the lockfile may be in a **subproject directory**.
- Did the command fail during resolution? Gradle **does not write lock state if the build fails**.
- Use `dependencies --configuration runtimeClasspath --write-locks` to inspect a single configuration when needed, but remember that **does not lock all other configurations**.

**What not to do:** create an empty `gradle.lockfile` manually and treat it as locked. The file has specific format and semantics and must be produced through resolution.

## 6. `--write-locks` only saves configurations that were resolved

This is a very common trap. `--write-locks` **does not turn every dependency declaration into an entry** if the configuration was not resolved during that run.

For example:

```bash
./gradlew compileJava --write-locks
```

This command may write lock state for **`compileClasspath`** and other configurations Gradle actually needed, yet **does not guarantee `runtimeClasspath`, `testRuntimeClasspath`, or `annotationProcessor` of other source sets were resolved**.

Similarly:

```bash
./gradlew dependencies --configuration runtimeClasspath --write-locks
```

only proactively inspects/resolves `runtimeClasspath`; if you later enable `STRICT` for test configurations without generating their corresponding state, the build can fail when tests need to resolve an unlocked configuration.

### Recommended approach for a Java project

```bash
./gradlew dependencies --write-locks
```

When using the Java plugin and normal Gradle CLI, the `dependencies` task inspects many **resolvable configurations** in that project. However, do not infer from the task name that **every** custom configuration/variant created by internal plugins is always resolved. For special configurations, specify them explicitly:

```bash
./gradlew dependencies --configuration someConfiguration --write-locks
```

**Note:** `someConfiguration` is only a placeholder; replace it with an actual resolvable configuration.

### Avoid blindly resolving every configuration

Some ecosystems have configurations valid only on a particular OS, CPU architecture, or environment with specific toolchains. Forcing resolution of every configuration can trigger unrelated errors. Pick the configurations **actually used in build/CI** and design an appropriate locking workflow.

If a custom task is needed to resolve multiple configurations, Gradle documentation shows a `resolveAndLockAll` example; consider Configuration Cache compatibility since accessing `configurations` directly from a task action is incompatible with the isolated task actions model. In most Java projects, the `dependencies` report and real tasks suffice.

## 7. Checking `gradle.lockfile` with Git right after creation

With a Git repository:

```bash
git status --short
git diff -- gradle.lockfile
```

When the file is **not yet tracked by Git**, `git diff -- gradle.lockfile` may **display no content** even though the file exists. `git status --short` shows it as a new file `?? gradle.lockfile`. After inspecting its content and deciding to commit:

```bash
git add gradle.lockfile
git diff --cached -- gradle.lockfile
```

Run `git commit` according to your team's workflow; this is guidance, and the lesson does not auto-commit.

**The lockfile should be committed to source control.** If it only exists on a developer's machine and not on CI, you lack a shared baseline to validate dependencies. Do not add `gradle.lockfile` to `.gitignore` out of a habit of ignoring anything containing the word "lock."

Do not commit unrelated files via `git add .` when a repository contains secrets or unreviewed artifacts. For the demo, `git add gradle.lockfile` is clearly scoped.

## 8. Running a build with existing lock state: what is checked?

After creating the lockfile, run:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean run
```

In `DEFAULT` lock mode, when Gradle resolves a configuration **that already has lock state**, it applies the locked versions and checks consistency:

1. Locked modules/versions must match the corresponding resolved graph.
2. A missing locked module or incompatible version causes a resolution error.
3. The resolved graph must not contain extra external dependencies outside the corresponding lock state.
4. If a declared version is **incompatible** with the locked version, dependency constraints can conflict.

Thus, a build succeeding for a locked configuration proves **that configuration's resolution complied with the lock state**. It **does not prove** that configurations not resolved during that build were checked.

### Example comparing declared and locked version

Suppose the lockfile holds:

```text
org.apache.commons:commons-lang3:3.16.0=...
```

You change the DSL to:

```kotlin
implementation("org.apache.commons:commons-lang3:3.17.0")
```

Without **updating the lockfile**. Under default Gradle locking, locked `3.16.0` acts as a strict constraint; directly declaring `3.17.0` requests a newer version, causing a resolution conflict. That is a **protective mechanism**, not Gradle "forgetting to download the new version."

Fix it properly with a reviewed lock update, not by deleting the lockfile or disabling locking to bypass the error.

An opposite case worth remembering: if the direct declaration asks for `3.16.0` while the lockfile contains `3.17.0`, Gradle may keep `3.17.0` because the lockfile's constraint still satisfies the lower version request. This is why you must check the **resolved version**, not just glance at `implementation("...")`.

## 9. Updating the entire lock state with `--write-locks`

When you intentionally want to solve resolution according to current rules (e.g., after changing dependency declarations, raising constraints, or wanting to select a newer version for a dynamic selector), use:

```bash
./gradlew dependencies --write-locks
```

**Effect:** configurations actually resolved write their new lock state. For those resolved configurations, old lock state may be updated/replaced.

**Do not confuse with a read-only check command.** `--write-locks` is an operation **that can write repository files**. If you only need to verify build/CI, do not pass this flag.

For major changes, the workflow should be:

1. Edit `build.gradle.kts` or `libs.versions.toml`/dependency constraints as intended.
2. Run `./gradlew dependencies --write-locks` on the relevant project.
3. Inspect `git diff` to see which versions changed and which transitive dependencies were added/removed.
4. Run compile, tests, runtime smoke tests, and security/licensing checks if required.
5. Commit **both the declaration change and the lockfile** in a pull request explaining the upgrade.

**Do not run `--write-locks` routinely on every CI build.** Doing so can overwrite the baseline instead of checking for drift and turn an unapproved dependency update into the "newly accepted result."

## 10. **Selective** updates with `--update-locks`

Gradle has a CLI flag:

```bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
```

`--update-locks` takes a list of **`group:name`**, not `group:name:version`; multiple modules can be separated by commas. It **implicitly includes writing lock state** like `--write-locks`, while using existing locks to **hold other modules** at their locked versions, except for modules permitted to update and changes forced by resolution rules.

Example upgrading Commons Lang in the demo:

**Step A — edit the declaration:**

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

**Step B — target the module update:**

```bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
```

**Step C — verify:**

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean run
```

**Step D — review the lockfile:**

```bash
git diff -- build.gradle.kts gradle.lockfile
```

In the example, the lock entry for Commons Lang should move from `3.16.0` to `3.17.0` in the correspondingly resolved/updated configurations. For other dependencies, Gradle tries to preserve old locks, though **transitive modules can still be affected** if resolution constraints require it — there is no promise that strictly one line will change in every graph.

### Multiple modules in one command

```bash
./gradlew dependencies --update-locks org.slf4j:slf4j-api,org.apache.commons:commons-lang3
```

Wildcard patterns Gradle allows when updating:

```text
org.apache.commons:*
*:guava
org.springframework.spring*:spring*
```

Use wildcards when you genuinely want a **group** of modules allowed to update; for small maintenance PRs, picking specific `group:name` makes diffs easier to review.

### Why can `--update-locks` still fail?

- The targeted module does not appear in the graph of the resolving configuration; the command has nothing to upgrade for that configuration.
- Build declarations or constraints **do not permit** the new version.
- The repository lacks the corresponding artifact/metadata.
- A capability conflict, variant mismatch, or dependency verification failure still exists.
- A related module is locked at an incompatible version and resolution rules cannot satisfy all constraints.

Therefore, selective update **is not a command to force any dependency to an arbitrary version**. It only permits Gradle to re-solve under current rules within the update scope.

## 11. Demo workflow: "old lock causes failure, passes after update"

Once `gradle.lockfile` stores `3.16.0`:

1. Change the version in `build.gradle.kts` from `3.16.0` to `3.17.0`.
2. Run `./gradlew dependencies --configuration runtimeClasspath` **without** `--write-locks`/`--update-locks`. Expect Gradle to report a conflict between the new version and the old lock in the inspected configuration.
3. Run `./gradlew dependencies --update-locks org.apache.commons:commons-lang3`. Because the `dependencies` task can resolve multiple configurations in **the current project**, Gradle updates the corresponding lock entries.
4. Re-run `./gradlew dependencies --configuration compileClasspath` and `--configuration runtimeClasspath` without update flags.
5. Run `./gradlew clean run --quiet`; the program still prints `Hello Gradle`.
6. Review `git diff -- build.gradle.kts gradle.lockfile` and commit both changes together.

What is verified: **before updating, the build is blocked when the declared version is no longer compatible with the lock; after a valid update, the resolved version and lock state match**. Do not rely on exact error text since detailed messages can vary across Gradle versions.

Do not test conflicts with a nonexistent module/coordinates not published in repositories, as the error could be **artifact not found** rather than a locking conflict.

## 12. `DEFAULT`, `STRICT`, and `LENIENT` modes

Gradle provides `LockMode`. These modes differ in how they handle missing lock state or dependency graph changes.

| LockMode | When lock state exists | When a locked configuration has no state | Suitable for |
| --- | --- | --- | --- |
| `DEFAULT` | Pins versions and checks graph matches lock state | Does not require state to exist for every configuration | Normal workflow after creating the lockfile |
| `STRICT` | Keeps checks like DEFAULT | **Fails resolution** if a locked configuration lacks state | CI/repositories requiring every locked configuration to have a baseline |
| `LENIENT` | Keeps dynamic versions within lock scope while allowing more flexible graph changes | Does not have the same enforcement level as STRICT | Intentional experiments/nightlies; should not be the default for releases |

Per Gradle documentation, `LENIENT` can allow **adding/removing dependencies** and changing transitive versions in situations where `DEFAULT` would fail; it **does not** provide the strictness of `STRICT`.

### Declaring the mode in Kotlin DSL

Example addition to `build.gradle.kts`:

```kotlin
import org.gradle.api.artifacts.dsl.LockMode

// ... plugins/repositories/dependencies in the rest of the file.

dependencyLocking {
    lockAllConfigurations()
    lockMode.set(LockMode.STRICT)
}
```

`LockMode` belongs to `org.gradle.api.artifacts.dsl`. When using the snippet in a file, place `import` at the **top of the file**, before `plugins`. Modern Kotlin DSL can use assignment syntax `lockMode = LockMode.STRICT` for Gradle `Property`; `.set(...)` is explicit about types.

**Safe rollout order:** enable locking, **generate complete lock state**, commit the file, and only then use `STRICT` to enforce across every configuration needing verification. If you enable `STRICT` immediately yet running `dependencies` fails to resolve a configuration needing locking or the file is missing, that resolution will fail — as `STRICT` intends.

### Do not use `LENIENT` to "fix errors"

If a dependency upgrade makes `DEFAULT` fail, the normal fix is **reviewing the change and updating the lockfile**. Switching `lockMode` to `LENIENT` can permit the very drift you intended to lock against.

Similarly, `STRICT` does not make locked configurations **automatically resolve**. It only requires lock state to exist **when a configuration with locking enabled is resolved**.

## 13. Multi-project: each module has its own lockfile

Consider:

```text
repo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.lockfile              # If root has locked/resolved dependencies
├── api/
│   ├── build.gradle.kts
│   └── gradle.lockfile          # State of :api
└── app/
    ├── build.gradle.kts
    └── gradle.lockfile          # State of :app
```

Gradle defaults to **one `gradle.lockfile` per project/subproject**, rather than a single file for the entire repository. If `:app` depends on `:api`, each project can have different resolvable configurations and external transitive dependencies, so their lock states differ too.

A subproject `build.gradle.kts`:

```kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

dependencyLocking {
    lockAllConfigurations()
}
```

This is an **illustrative fragment**; subprojects are not required to use `java-library`. The key point is applying locking to **the right project** whose configurations need locking.

### Warning: root `dependencies` does not cover every subproject

```bash
./gradlew dependencies --write-locks
```

typically runs the `dependencies` task of the **root project**, and does not automatically run reports for all subprojects. In a multi-module repository, to create/update lock state for both `:api` and `:app`, request them explicitly:

```bash
./gradlew :api:dependencies :app:dependencies --write-locks
```

Or run them sequentially:

```bash
./gradlew :api:dependencies --write-locks
./gradlew :app:dependencies --write-locks
```

Use absolute paths `:api:dependencies` rather than relying on working-directory task selector behavior.

When upgrading a dependency only in `:app`, you can choose:

```bash
./gradlew :app:dependencies --update-locks org.apache.commons:commons-lang3
```

However, if `:api` also resolves that dependency and needs its lock state updated, you must intentionally resolve/write `:api`. A lockfile in `:app` does not modify `:api`'s lockfile.

### Included builds, `buildSrc`, and build logic

Composite builds/included builds and `buildSrc` can have their **own project/configuration structures**. Do not assume the root build's lockfile automatically manages every external dependency of build logic; identify which build actually resolves which classpath and apply locking appropriately within that build.

In particular, `plugins { ... }` and buildscript classpaths have separate resolution mechanisms from main source set dependencies. If the goal is locking plugins/build logic, consult Gradle's plugin management and buildscript locking sections rather than only enabling `lockAllConfigurations()` on `:app`.

## 14. Locking the buildscript classpath separately

Some legacy/convention build scripts use:

```kotlin
buildscript {
    repositories {
        mavenCentral()
    }

    dependencies {
        classpath("com.example:legacy-build-plugin:1.0")
    }

    configurations.classpath {
        resolutionStrategy.activateDependencyLocking()
    }
}
```

This is an **illustrative fragment**: `com.example:legacy-build-plugin:1.0` is not a verified existing artifact; use only with compatible real plugins. The point is that `buildscript.configurations.classpath` needs locking enabled **separately** if you want to lock the classpath of the build script itself.

The corresponding lockfile is normally named:

```text
buildscript-gradle.lockfile
```

Distinct from normal project dependency state:

```text
gradle.lockfile
```

When writing buildscript lock state, you must trigger resolution of the buildscript configuration with `--write-locks`; a command targeting source dependencies will not necessarily resolve/write all plugin-resolution routes.

**Limitation:** locking project configurations does not mean all plugin versions in `plugins { }` are locked like the main dependency graph. Pin plugin versions in `settings.gradle.kts`/version catalogs and check appropriate plugin verification/metadata mechanisms.

## 15. File format: what does each entry say?

A modern Gradle lockfile looks like:

```text
# This is a Gradle generated file for dependency locking.
# Manual edits can break the build and are not advised.
# This file is expected to be part of source control.
com.google.guava:guava:33.2.1-jre=compileClasspath,runtimeClasspath
org.apache.commons:commons-lang3:3.17.0=compileClasspath,runtimeClasspath
empty=annotationProcessor
```

This is a **format example**, not output from the demo project since the demo does not use Guava. The lines are not Gradle DSL statements; they are **lock data**:

- `com.google.guava:guava:33.2.1-jre`: module and selected version.
- `=compileClasspath,runtimeClasspath`: configurations containing that module in lock state.
- `empty=annotationProcessor`: a configuration recorded as having no external modules.
- The header notes this file is Gradle-generated and expected in source control.

The lockfile generally sorts dependencies and configurations alphabetically so diffs are easy to review. **Do not manually change the format, delete `empty` lines, or edit versions by hand.** Manual edits can cause the lockfile to mismatch the resolution graph and produce unpredictable errors.

### Legacy lockfiles to watch for when upgrading Gradle

Very old Gradle versions stored **one file per locked configuration** under `gradle/dependency-locks/`. Gradle 6.4+ uses the **one lockfile per project** format, while still supporting reading the old format during transition.

According to Gradle 9.x upgrade guides, reading **legacy dependency lock files** is deprecated and **Gradle 10 will not read them**. When maintaining older repositories, use `--write-locks`/`--update-locks` to migrate gradually to the new format; make sure to resolve **all configurations** needing migration, not just one incidental task.

Do not delete old lockfiles before generating and verifying the new file for all important configurations.

## 16. Custom lockfile locations: when should you actually do it?

Defaulting to `gradle.lockfile` at the root **of each project** makes it obvious where to look. Gradle lets you configure the lockfile location when there is a valid reason, such as builds with multiple Scala binary versions needing distinct dependency sets.

Illustrative additional snippet:

```kotlin
val binaryFlavor = "standard"

dependencyLocking {
    lockFile = file("locking/gradle-$binaryFlavor.lockfile")
}
```

In real usage, each project/buildscript needs its own lockfile to avoid overwriting each other's state. Do not vary the path by timestamp or random data: that breaks stability and makes it hard for CI to know which file should be committed.

Build profiles with separate lock states must be defined clearly. A single `gradle.lockfile` only represents the recorded configurations and resolution inputs; if the same project changes dependencies based on `-Penv=prod`/OS/feature flags, design locking so incompatible environments do not accidentally overwrite one another.

## 17. `ignoredDependencies`: flexible, yet affects reproducibility

Gradle lets you exclude certain dependencies from lock state:

```kotlin
dependencyLocking {
    lockAllConfigurations()
    ignoredDependencies.add("com.example.internal:*")
}
```

This is a **hypothetical policy example**. Modules matching this pattern are not recorded/checked in lock state, although their transitive dependencies may still be recorded unless ignored separately.

Things to understand:

- Patterns use `group:name`; wildcards can appear at the end of group/name.
- `*:*` is not an accepted syntax to disable all locking.
- Ignored dependencies apply within the project scope to configurations with locking enabled.
- Ignoring a dependency does not mean ignoring its transitive dependencies.
- Reproducibility decreases if an unlocked dependency has a dynamic version.

If your goal is consistent release builds, **avoid ignoring core dependencies**. Do not use `ignoredDependencies` as a quick hack to make a conflicting line disappear; explain the impact and request review.

## 18. Dependency locking differs from Dependency Verification

These two concepts often appear together, yet **answer different questions**:

| Mechanism | Question answered | Common file |
| --- | --- | --- |
| Dependency locking | **Which module versions are permitted to resolve?** | `gradle.lockfile` in each project |
| Dependency verification | **Do downloaded artifacts/metadata match trusted checksums/signatures?** | `gradle/verification-metadata.xml` |
| Version catalog | **How are version declarations/aliases grouped?** | `gradle/libs.versions.toml` |
| Gradle Wrapper | **Which Gradle distribution/version is run?** | `gradle/wrapper/gradle-wrapper.properties` |
| Dependency cache | **Which artifacts/metadata have been downloaded on this machine?** | Gradle user home cache, does not replace lockfile |

Suppose a module is republished with **the same coordinates and version, yet different bytes**. Dependency locking can still be satisfied because the module version has not changed. **Dependency verification** is the layer protecting checksums/signatures when properly configured.

To bootstrap dependency verification metadata, Gradle provides a command like:

```bash
./gradlew --write-verification-metadata sha256 dependencies
```

It creates/updates `gradle/verification-metadata.xml` when artifacts/metadata are resolved through Gradle. **Inspect that file carefully before committing:** initial checksum bootstrapping **trusts the artifacts currently in the repository**, so if an artifact was already replaced with a malicious version, auto-recording checksums does not make it trustworthy.

**Do not confuse CLI flags:**

- `--write-locks`: writes resolved module versions into `gradle.lockfile`.
- `--update-locks g:a`: selectively updates specific modules in locks.
- `--write-verification-metadata sha256`: writes artifact/metadata checksums for verification.

A repository can use **both locking and verification** for stronger protection; both files must be reviewed through an appropriate process.

## 19. Dynamic versions and changing dependencies: an important warning

Dynamic selector example:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.+")
}
```

Once a lockfile exists, this dynamic selector is bound to the selected version in the lock state within locked configurations. To upgrade intentionally, run `--update-locks org.apache.commons:commons-lang3` or full `--write-locks`, then review.

For a `1.0-SNAPSHOT` dependency or one marked `changing`, a publisher can alter **artifact content** while keeping group/name/version. A lockfile only locks **coordinates/version**, not the byte contents of a changing module. Gradle docs warn when writing lock state containing changing dependencies because reproducibility is not guaranteed.

**Recommendations:**

1. For production releases, prefer explicit versions and avoid changing modules unless truly necessary.
2. If dynamic versions are needed for experiments, lock them in CI/release workflows and update via separate PRs.
3. Use dependency verification and repository policies when integrity/supply-chain safety is needed.
4. Do not assume `--refresh-dependencies` automatically updates the lockfile. This flag **refreshes dependency metadata/cache state**, not write locks; when a lock is valid, it still constrains version selection.
5. `--offline` does not make an artifact missing from the local Gradle cache available; locking versions and caching downloaded artifacts are two separate matters.

## 20. How to verify lockfiles in CI

CI's goal is to **detect drift**, not silently generate new locks. A simple Java pipeline can run:

```bash
./gradlew dependencies --console=plain
./gradlew clean test --console=plain
./gradlew run --quiet
```

These commands assume the demo project uses the Application plugin and has `Main`. `dependencies` proactively checks the dependency graphs of the current project; compile/test/run check actual behavior. **Do not add `--write-locks` to these steps**, as doing so allows CI to overwrite lock state and mask drift.

To be stricter, after locking all needed configurations and putting the file into Git, enable:

```kotlin
import org.gradle.api.artifacts.dsl.LockMode

dependencyLocking {
    lockAllConfigurations()
    lockMode.set(LockMode.STRICT)
}
```

Remember to place `import` at the top of the file, not between plugins. `STRICT` helps CI fail when a configuration with locking enabled lacks lock state.

### Checking Git tracks the lockfile in the repo

```bash
git status --short
git ls-files gradle.lockfile
```

In a multi-project build, subproject lockfiles can be listed using Git file-listing patterns or commands depending on repository structure. What needs confirmation is that **the right lockfiles are committed**, not merely present in the local workspace.

`git diff --exit-code -- gradle.lockfile` can be useful to verify that a step **not permitted to write files** did not modify a tracked file. However, it **does not replace dependency graph verification**, and does not catch newly untracked files. The proper check for compliance is **Gradle resolution with locking enabled**, not just inspecting Git diffs.

### Multi-project CI

Instead of running only root:

```bash
./gradlew :api:dependencies :app:dependencies --console=plain
./gradlew :api:build :app:build --console=plain
```

Only an example if subprojects `:api` and `:app` exist and have those tasks. For repositories with many plugins/custom source sets, select tasks that resolve all important release/test configurations. If CI never resolves a configuration, it cannot verify that configuration's lock state by incidentally running other tasks.

## 21. Standard PR review workflow for dependency upgrades

A good dependency-upgrade pull request should cover:

1. **Reason for update:** security fix, bug fix, compatibility, or intentional feature upgrade.
2. **DSL/catalog changes:** new direct versions declared.
3. **Update command used:** `--update-locks g:a` when selective or `--write-locks` for broad updates.
4. **Lockfile diff:** which modules changed versions, appeared, or disappeared; did any transitive modules change unexpectedly?
5. **Project/configuration scope:** root, `:app`, `:lib`, test, `annotationProcessor`, buildscript if relevant.
6. **Compatibility:** compile/test/runtime checks on the target JDK and Gradle Wrapper.
7. **Safety:** dependency verification, artifact origin, licensing/vulnerability review when policy requires.
8. **No out-of-scope changes:** other lockfiles not modified accidentally; no unreviewed sources/artifacts/secrets in the commit.

Important principle: **"The lockfile changed because I ran a build" is not a sufficient reason to accept a dependency upgrade.** You must explain why the new selected versions are intentional.

An easy-to-review maintenance habit is **one small upgrade group per PR**, avoiding mixing Gradle Wrapper/JDK/plugin/JUnit upgrades and dozens of transitive versions when unnecessary. For urgent security updates, selective updates with proper tests can reduce risk.

## 22. Common error messages

| Symptom | Possible cause | How to inspect and resolve |
| --- | --- | --- |
| `Cannot find a version of ...` after changing declared version | Lock state still constrains an incompatible old version | Check `dependencyInsight`, then intentionally update locks |
| Missing lock state reported in `STRICT` mode | Resolving configuration lacks lock state | Run `dependencies --write-locks`/relevant task to create state, review, and commit |
| Resolved graph contains new dependency outside lock | Build script/plugin/metadata added a dependency; lockfile not updated | Identify new source, update with review rather than disabling locking |
| Lockfile still has module absent from resolution | Dependency removed/excluded or graph changed | Run lock update with proper scope and review diff; do not hand-delete |
| `--write-locks` creates no file | No locked resolvable configuration was resolved, or command failed | Check plugins, configurations, command scope, and errors |
| `--write-locks` writes root but not subproject | Only ran root `dependencies` | Run specific `:subproject:dependencies --write-locks` |
| After selective update, other versions also changed | Transitive constraints/version conflicts forced related changes | Check `dependencyInsight` and diff; test compatibility |
| `--update-locks g:a` changed nothing | Version declaration/constraints disallow new version, or configuration lacks module | Check module and resolved graph; pick the right configuration |
| `--refresh-dependencies` does not upgrade locked version | Cache refresh does not change lock state | Use `--update-locks`/`--write-locks` if you want to upgrade |
| CI passes despite missing lockfile for one config | `DEFAULT` does not fail if config lacks state, or CI never resolved config | Use `STRICT` after creating complete locks and test right configurations |
| SNAPSHOT has different bytes despite unchanged version | Locking does not lock bytes | Avoid changing deps for releases; use verification |
| Dependency verification fails while lockfile still matches | Artifact checksum/signature mismatches metadata | Investigate artifact source; do not disable verification lightly |
| Offline build cannot fetch locked dependency | Artifact missing from local cache | Populate cache or resolve online against valid repository |
| Legacy `gradle/dependency-locks/` warns when upgrading to Gradle 9 | Old lock format is deprecated | Migrate to per-project `gradle.lockfile`, resolving completely |
| `implementation` locked, yet buildscript plugin changes version | Project locking does not cover buildscript/plugin management by default | Lock/pin plugin versions separately via proper Gradle mechanisms |
| Project dependency has no GAV line in lock like external module | Locking models resolved external modules per configuration | Inspect Gradle project dependencies and actually resolved external transitives |
| Version Catalog changed, yet lockfile did not | Configuration not resolved or locked version still satisfies constraint | Inspect selected versions and tasks executed |
| `empty=...` mistaken for junk | This is lock state for a configuration with no modules | Do not delete manually; let Gradle manage it |

**Do not guess the cause from a single truncated error line.** Use `dependencies --configuration ...`, `dependencyInsight`, `--info` logs, or `--stacktrace` when needed. When errors involve verification, consult the separate verification report.

## 23. Distinguishing commonly misused commands

| Command | What it does | Actively writes lockfile? |
| --- | --- | --- |
| `./gradlew dependencies` | Displays graphs and checks existing locks for resolved configurations | **No**, without write flags |
| `./gradlew dependencies --write-locks` | Resolves and creates/updates lock state | **Yes** |
| `./gradlew dependencies --update-locks g:a` | Allows updating selected modules, writing new state | **Yes**, implies write locks |
| `./gradlew compileJava` | Compiles Java source, resolving needed compile dependencies | **No**, without write flags |
| `./gradlew test` | Compiles/runs tests and resolves related dependencies | **No**, without write flags |
| `./gradlew dependencies --refresh-dependencies` | Refreshes resolution/cache metadata when needed | **No**, does not update lock state |
| `./gradlew dependencies --offline` | Uses existing cache metadata/artifacts | **No**, and can fail if cache is missing items |
| `./gradlew dependencies --write-verification-metadata sha256` | Generates checksum metadata to verify artifacts | **Not** writing dependency lockfile |

Note: `--write-locks` and `--update-locks` are **Gradle CLI options**, not Gradle task names. Do not try writing `tasks.register("writeLocks")` just to have a command like that; the CLI itself already provides the official mechanism.

## 24. Practice exercises

### Exercise 1: Predicting the lockfile

In a Java project with `implementation("org.apache.commons:commons-lang3:3.16.0")`, activate `lockAllConfigurations()` and run:

```bash
./gradlew dependencies --write-locks
```

**Question:** Which file should appear and be committed?

**Answer:** `gradle.lockfile` in the **current project** directory. It lists the resolved Commons Lang version and corresponding configurations; it may contain `empty=...` for empty configurations.

### Exercise 2: Raising declared version without updating lock

Keeping Commons Lang 3.16.0 locked, change the declaration to 3.17.0 and run:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

**Answer:** When the new declared version is incompatible with the locked constraint, Gradle reports a resolution conflict. This is expected behavior helping catch unapproved upgrades.

### Exercise 3: Selective update

Which command allows Commons Lang to upgrade while keeping other modules in lock state if resolution rules allow?

```bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
```

**Answer:** The command above uses `group:name` and implicitly writes the new lock state. You must still review transitive changes and verify all relevant project configurations.

### Exercise 4: Root and subprojects

`:api` and `:app` have locking enabled. Does running `./gradlew dependencies --write-locks` at the root guarantee creating both subproject lockfiles?

**Answer:** No. You must request the subproject tasks, for example:

```bash
./gradlew :api:dependencies :app:dependencies --write-locks
```

### Exercise 5: STRICT vs DEFAULT

A configuration has locking enabled yet lacks lock state. When resolved, which mode is designed to fail for missing state?

**Answer:** `LockMode.STRICT`. `DEFAULT` does not require every locked configuration to have state, yet still uses/checks state once present.

### Exercise 6: Library republished at the same version

A JAR changes bytes while group/name/version remain unchanged. Does the lockfile automatically report a checksum error?

**Answer:** No. Locking focuses on module versions, whereas checksums/signatures belong to **Dependency Verification**.

### Exercise 7: Why not rewrite locks on CI every time?

**Answer:** Because CI should validate the **committed baseline**. Running `--write-locks` automatically on every build could silently accept a new graph instead of failing and requiring review.

### Exercise 8: Reading `empty=` lines

Does `empty=annotationProcessor` mean annotation processing is disabled?

**Answer:** No. It states that configuration **was resolved when writing locks and had no module dependencies**. Compiler/task annotation processing can still be affected by other factors; `empty` is not an option disabling a compiler feature.

### Exercise 9: Dynamic version with a lock

Build script declares `3.+`, lock selected `3.17.0`. Repository publishes `3.18.0`. Does Gradle automatically upgrade in a normal build?

**Answer:** Not for a validly locked configuration: lock state constrains the resolved version. To upgrade, you must intentionally update the lock.

### Exercise 10: Lock on one configuration

`runtimeClasspath` is locked; `testRuntimeClasspath` was never resolved. Running `./gradlew run` passes. Can you assert tests also use valid lock state?

**Answer:** No. You must resolve/test the test configurations themselves, and use `STRICT` if you want to enforce state for every locked configuration.

## 25. Final checklist

- [ ] Clearly identify which projects/configurations need locking.
- [ ] Enabled `lockAllConfigurations()` or `activateDependencyLocking()` in the right projects.
- [ ] Generated lock state with `--write-locks` alongside the tasks/configurations actually needing resolution.
- [ ] Verified `gradle.lockfile` in the right project/subproject directories.
- [ ] Reviewed contents: module versions, `empty=`, and transitive changes.
- [ ] Committed lockfiles together with the source declarations used to produce them.
- [ ] CI runs Gradle **without write flags** to detect drift.
- [ ] Considered `LockMode.STRICT` after establishing a full baseline.
- [ ] Upgrades use `--update-locks group:name` or `--write-locks` with clear review.
- [ ] No manual lockfile edits, and cache refresh is not treated as an update.
- [ ] Locking is not used to pretend dependency bytes or safety are verified.
- [ ] If using multi-project/buildscript/included builds, also audited **those separate lockfiles/configurations**.
- [ ] Verified compile, test, and runtime behavior after dependency upgrades.
- [ ] If upgrading to Gradle 9.x/10, reviewed the status of **legacy lockfiles** and migration plans.

## Official documentation

- [Gradle — Locking Versions / Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): enabling locking, creating/updating `gradle.lockfile`, lock modes, selective updates, limitations.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--write-locks`, `--update-locks`, `--refresh-dependencies`, `--offline`.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): declarable/resolvable/consumable roles and configuration origins.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, selected versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums, signatures, `gradle/verification-metadata.xml`, and risks of bootstrapping from untrusted sources.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): dynamic/changing dependencies, caching, and refresh.
- [Gradle — Upgrading Within Gradle 9.x](https://docs.gradle.org/current/userguide/upgrading_version_9.html): deprecation status of legacy dependency lock files.
- [Gradle — LockMode API](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/dsl/LockMode.html): `DEFAULT`, `STRICT`, `LENIENT`.
