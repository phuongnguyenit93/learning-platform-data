# Managing Lockfiles in Git and Handling Intentional Dependency Changes in Gradle

## 1. Why is a dependency lockfile needed?

When a project declares:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.+'
}
~~~

`3.+` is only a **dynamic version requirement**, not a fixed version. Gradle looks for a matching version in the repository and can pick a new version when metadata changes. Even with a direct dependency pinned to a version, a transitive module, platform/BOM, or resolution rule can still change the resolution result.

**Dependency locking** is Gradle's mechanism for recording **the module versions selected in each configuration** and using that result to constrain subsequent resolutions. The file holding that state is called a **lockfile**. When committed to Git, the lockfile shows the whole team and CI which set of versions was reviewed and approved.

This lesson belongs to the **Locking and Verification** section of Gradle Build Tool, focusing on:

1. Creating and reading `gradle.lockfile`; understanding lockfile, configuration, and project scopes.
2. Putting the lockfile into **Git**, reviewing diffs in pull requests, and avoiding accidental ignores.
3. Upgrading dependencies **intentionally** with `--update-locks` or `--write-locks`.
4. Understanding why editing `build.gradle` without updating the lockfile causes Gradle to report a version conflict.
5. Resolving transitive dependency changes, merge conflicts, multi-project setups, and CI errors.
6. Distinguishing **dependency locking**, dependency verification, version catalogs, the dependency cache, and other Gradle caches.

Examples use **Groovy DSL** (`build.gradle`, `settings.gradle`) and Java 17; running them requires a valid Gradle Wrapper, JDK 17 detected by Gradle (or a configured toolchain resolver), and Maven Central access if the artifacts are not yet cached.

### 1.1. Three states to distinguish

| Component | What does it store? | Question answered |
| --- | --- | --- |
| Dependency declaration | `implementation 'g:a:1.2'`, version aliases, constraints | What does the **build request**? |
| Resolved dependency graph | Direct/transitive modules, versions, variants of a configuration | What did **Gradle actually select**? |
| Dependency lock state | List of `group:name:version` per locked configuration | Which **version must stay stable** in future builds? |

For example, `build.gradle` requests `g:a:1.+`, while `gradle.lockfile` records `g:a:1.4`. A newly published `1.5` appearing in the repository is not automatically used in a locked build. The team must decide to **upgrade intentionally**, write the new lock state, and review it.

Locking does not replace dependency declarations: if no direct/transitive dependency needs module X, merely adding a line for X to the lockfile **does not turn X into an application dependency**.

### 1.2. The goal is controlling change, not blocking upgrades

When a security bug is found, a new API is needed, or a library must be updated to support a new JDK, maintainers should upgrade the version. The lockfile makes that change **visible in the Git diff** and forces build logic and lock state to stay in sync, rather than drifting silently due to repository metadata.

What a lockfile does not solve is **JAR byte integrity**. If the same version is republished with different contents, version locking will not detect the changed bytes. That case requires adding **dependency verification** (checksums/signatures) and an immutable artifact publishing process.

## 2. Visualizing the locking workflow

~~~text
build.gradle / libs.versions.toml / constraints
                 |
                 v
          Resolve dependency graph
        + repository metadata / variants
        + transitive dependencies / rules
                 |
                 v
        Selected versions per configuration
                 |
       +---------+-----------+
       |                     |
   --write-locks        Normal build
   --update-locks       reads existing lock state
       |                     |
       v                     v
   gradle.lockfile      Strict constraints and validation
       |                     |
       v                     v
    Git diff/PR          Graph matches or fails
       |
       v
  Code review, tests, merge
~~~

Explanation:

- **`--write-locks`**: saves state for locked configurations **resolved during the invocation**.
- **`--update-locks group:name`**: selectively updates the specified module, while other locked modules continue acting as constraints per Gradle's rules.
- **Normal build**: reads the existing lockfile and applies locked versions as **strict version constraints**, while validating the graph matches.
- **Git**: stores declarations and lockfiles in the same commit so changes can be reviewed, rolled back, and bisected.

Important note: **enabling locking does not make Gradle automatically resolve every configuration**. A task that does not need `testRuntimeClasspath` might never touch that configuration. For a configuration's state to be created/verified, an invocation must actually resolve it.

## 3. Enabling dependency locking on the right configurations

### 3.1. Selective locking

In a project with the Java plugin applied:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

configurations {
    compileClasspath {
        resolutionStrategy.activateDependencyLocking()
    }
    runtimeClasspath {
        resolutionStrategy.activateDependencyLocking()
    }
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

`compileClasspath` and `runtimeClasspath` are **resolvable configurations** in the Java ecosystem. These two configurations are locked; `testRuntimeClasspath` or `annotationProcessor` are not necessarily locked since they are not listed in the snippet above.

`implementation` and `testImplementation` are normally **dependency declaration buckets**, not graphs resolved directly. Therefore, do not call `./gradlew dependencies --configuration implementation` expecting an accurate report of the Java compiler's classpath.

### 3.2. Enabling locking for all project configurations

A more common approach:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

Gradle enables locking for project configurations; state is actually written when a **resolvable configuration** is resolved. `lockAllConfigurations()` does not force every task to run and **does not automatically lock the buildscript classpath**.

This is usually a good choice for a small Java project. For large projects with native/Android/Kotlin Multiplatform variants, selecting specific configurations and execution environments may be needed for reasonable coverage.

### 3.3. Buildscript classpath is a separate scope

If `build.gradle` has dependencies for the script itself:

~~~groovy
buildscript {
    configurations.classpath {
        resolutionStrategy.activateDependencyLocking()
    }

    repositories {
        mavenCentral()
    }

    dependencies {
        classpath 'org.yaml:snakeyaml:2.7'
    }
}
~~~

that is a **buildscript dependency**, not an application `implementation`. When locking is enabled for the buildscript classpath, Gradle uses the **`buildscript-gradle.lockfile`** file. Conversely, a standard `gradle.lockfile` records **project dependency configurations**.

The Plugin DSL (`plugins { id '...' version '...' }`), `buildSrc`, and included build `build-logic` have their own resolution graphs/scopes. **Do not claim `root/gradle.lockfile` locks all Gradle plugins, buildscript libraries, and the Wrapper distribution.**

## 4. Creating initial lock state with `--write-locks`

After enabling locking, run Gradle to resolve the chosen configurations:

~~~bash
./gradlew dependencies --write-locks
~~~

Per the Gradle User Manual, invoking `dependencies` on the current project resolves **resolvable configurations** with locking enabled and creates/updates their lock state. To target a single configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath --write-locks
~~~

If the invocation only resolves `runtimeClasspath`, do not infer that `compileClasspath`, `testRuntimeClasspath`, and all other variants also received new state.

If the build fails, do not consider the state persisted. Inspect the actual resolution/task error and re-run **after fixing the root cause**; do not create an empty file manually.

### 4.1. `gradle.lockfile` format

In modern Gradle, the project lockfile is named **`gradle.lockfile`** in the **root directory of the project/subproject**. An example strictly for learning how to read the format:

~~~text
# This is a Gradle generated file for dependency locking.
# Manual edits can break the build and are not advised.
# This file is expected to be part of source control.
org.apache.commons:commons-lang3:3.17.0=compileClasspath,runtimeClasspath,testCompileClasspath,testRuntimeClasspath
empty=annotationProcessor
~~~

Interpretation:

- `org.apache.commons:commons-lang3:3.17.0`: selected module `group:name:version`.
- After `=`: configurations containing this module in lock state.
- `empty=annotationProcessor`: a configuration whose state was recorded as having **no modules to lock**.
- Gradle typically sorts entries/configurations for readable diffs.
- Actual content depends on plugins, source sets, configurations, and resolved graphs; **do not use this example as a lockfile to paste manually**.

A lockfile can record both direct modules and transitive modules. If a project uses a BOM/platform or constraints, the selected graph may contain more modules than lines in `dependencies { }`.

### 4.2. Files typically committed

| File | Purpose | Commit to Git? |
| --- | --- | --- |
| `gradle.lockfile` | State for project dependencies | **Yes** |
| `app/gradle.lockfile` | State for subproject `:app` | **Yes** |
| `library/gradle.lockfile` | State for subproject `:library` | **Yes** |
| `buildscript-gradle.lockfile` | Buildscript state if buildscript locking is enabled | **Yes** |
| `gradle/verification-metadata.xml` | Hash/signature verification policy if present | **Yes, though distinct from lockfile** |
| `gradle/libs.versions.toml` | Version catalog | **Yes** |
| `gradle/wrapper/gradle-wrapper.properties` | Gradle Wrapper distribution configuration | **Yes** |
| `.gradle/` | Project-local Gradle caches | **No** |
| `build/` | Generated task outputs | **No** |
| `~/.gradle/caches` | User-home caches | **No** |

A lockfile is a **source-significant generated file**. Do not ignore it simply because Gradle generated it. Conversely, do not commit `.gradle/` cache directories or `build/` outputs, as those belong to a specific machine/build invocation.

## 5. Git workflow: committing the lockfile with dependency declarations

An initial cycle:

~~~bash
./gradlew dependencies --write-locks
git status --short
git add build.gradle gradle.lockfile
git commit -m "Enable Gradle dependency locking"
~~~

These are **illustrative commands for a valid Git repository**, not an automatic action inside the lesson. Check `git status` before `git add`; real projects may also need `settings.gradle`, `gradle/libs.versions.toml`, or submodule files.

### 5.1. `.gitignore`: do not confuse `.gradle/` with `gradle/`

Example:

~~~gitignore
.gradle/
**/build/

# Do not ignore gradle.lockfile or buildscript-gradle.lockfile.
~~~

`.gradle/` starts with a dot: project-level Gradle cache/state. `gradle/` without a dot typically contains the **Wrapper**, version catalog, and verification metadata. **Do not ignore the entire `gradle/` directory** if it holds files requiring version control.

If a repository has a pattern like `*.lockfile` or `**/gradle.lockfile`, update the ignore rules or add exact exceptions so lockfiles are tracked by Git.

When `git status --short` shows a new file as `?? gradle.lockfile` yet `git diff -- gradle.lockfile` displays nothing: that is normal because the file is **untracked**. Open the file in an editor/`cat`, or use `git add -N gradle.lockfile` to view a working-tree diff of the new file before staging it for real.

### 5.2. Reviewing diffs rather than blindly committing everything

For a dependency upgrade:

~~~bash
git status --short
git diff -- build.gradle gradle.lockfile
git diff -- gradle/libs.versions.toml app/gradle.lockfile
~~~

Do not expect a PR to only modify `gradle.lockfile`. When the dependency model changes, declarations (`build.gradle`/catalog/platform/constraints) should be reviewed alongside the selected graph.

A good pull request answers:

1. Why is it being updated? Security, bugfix, API, JDK, performance, compatibility?
2. Which direct modules changed version?
3. Which transitive modules appeared, disappeared, or changed version?
4. Which configurations are affected: compile, runtime, test, annotation processing?
5. Is the plugin/buildscript graph affected?
6. Were tests run, and on which Gradle Wrapper/JDK?
7. Are there verification metadata or repository policy changes needing review?

If upgrading one library changes hundreds of lines in the lockfile, do not automatically assume it is a bug, yet you must **explain why** — platform/BOM, metadata, multiple configurations, or whole-graph updates.

### 5.3. Do not edit lockfiles with find-and-replace

Suppose you want to upgrade `org.apache.commons:commons-lang3:3.17.0` to `3.18.0`. Merely changing the string in `gradle.lockfile` manually **does not guarantee**:

- The build script/Version Catalog agrees with the new version.
- All affected configurations are updated.
- Transitive dependencies/constraints remain compatible.
- The graph does not gain new modules.
- All subproject lockfiles match resolved variants.

The Gradle User Manual also advises against manually editing files generated by locking. **Update declarations, use Gradle to regenerate, then review the Git diff.**

## 6. Complete Gradle Groovy DSL and Java 17 demo

This example uses the **Application plugin** and **Apache Commons Lang3**. Start with version `3.17.0`, then intentionally upgrade to `3.18.0` — both artifacts exist on Maven Central. The Java code uses `StringUtils.reverse` for deterministic output.

### 6.1. Directory structure

~~~text
locking-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── demo/
                └── LockDemo.java
~~~

The four Wrapper files must be properly generated, not empty placeholders. The example requires a JDK 17 toolchain, a compatible Gradle Wrapper, and Maven Central access on the initial download.

### 6.2. `settings.gradle`

~~~groovy
rootProject.name = 'locking-demo'
~~~

### 6.3. `build.gradle` — initial version

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.LockDemo'
}

dependencyLocking {
    lockAllConfigurations()
}
~~~

Here:

- `application` is a core Gradle plugin, creating the `run` task along with Java tasks.
- `implementation` is a project dependency for the Java application, not a Gradle plugin dependency.
- `java.toolchain` selects JDK 17 for supported Java tasks, without automatically determining the Gradle Daemon JVM.
- `lockAllConfigurations()` enables locking for project configurations; a resolving command must still run to create state.

### 6.4. `src/main/java/demo/LockDemo.java`

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class LockDemo {
    private LockDemo() {
    }

    public static void main(String[] args) {
        String input = args.length == 0 ? "Gradle" : args[0];
        System.out.println("reverse=" + StringUtils.reverse(input));
    }
}
~~~

This is a Java 17 program that compiles when Commons Lang is on the classpath. The filename must be `LockDemo.java` inside the `demo` package directory.

### 6.5. Running the app and verifying stdout

On Linux/macOS:

~~~bash
./gradlew -q run
./gradlew -q run --args='Lock'
~~~

Stdout of Java main for the first command:

~~~text
reverse=eldarG
~~~

And the second command:

~~~text
reverse=kcoL
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat -q run
.\gradlew.bat -q run --args="Lock"
~~~

The two outputs above are **the lines printed by the program**, not the full Gradle log. `--args` passes application arguments to Java `main`, distinct from JVM flags.

If you already have the real Commons Lang JAR at a path, you can run Java standalone:

~~~bash
# Linux/macOS: LANG_JAR is the path to commons-lang3-3.17.0.jar.
javac -cp "$LANG_JAR" -d out src/main/java/demo/LockDemo.java
java -cp "out:$LANG_JAR" demo.LockDemo
~~~

The output is also `reverse=eldarG`. This command **only works when `LANG_JAR` points to a real file**; on Windows the classpath separator is `;`. Using the Gradle Wrapper is simpler because it manages the classpath automatically.

### 6.6. Generating the lockfile and reading results

~~~bash
./gradlew dependencies --write-locks
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

The first command creates or updates `gradle.lockfile` for resolved configurations. In the demo, you will see `org.apache.commons:commons-lang3:3.17.0` recorded with its corresponding configurations. Do not assert that every Gradle version/plugin prints the exact same list, as source sets/configurations can vary.

After reviewing the file:

~~~bash
git status --short
git add build.gradle settings.gradle gradle.lockfile src/main/java/demo/LockDemo.java
git commit -m "Lock Commons Lang version for Java application"
~~~

If practicing in a folder without a Git repository, skip the commit step. **Generate state first, validate and review first, and only then commit.**

### 6.7. Normal build using locked state

~~~bash
./gradlew clean build
./gradlew -q run
~~~

Without `--write-locks`. Gradle reads the saved state when resolving locked configurations. `clean` removes task outputs and **does not delete the lockfile**. When the build succeeds, Java main's output remains `reverse=eldarG`.

## 7. Intentional dependency upgrade 3.17.0 -> 3.18.0

On a practice branch, edit `build.gradle` to:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.18.0'
}
~~~

This Commons Lang3 version is available on Maven Central. Do not edit `gradle.lockfile` manually.

### 7.1. Why does Gradle report a conflict before updating the lock?

The old lockfile pins `commons-lang3:3.17.0`. The new build script requests `3.18.0`. Gradle applies locked versions as **strict constraints** during resolution. The direct dependency request `3.18.0` is incompatible with the lock still enforcing `3.17.0`, so resolving `compileClasspath` or `runtimeClasspath` can fail.

This is the right signal: **declaration and lock state are out of sync**, not a sign that you must wipe caches.

### 7.2. Selective update: `--update-locks`

~~~bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
~~~

The `--update-locks` flag takes one or more `group:name` entries, lifting the old lock constraint for the specified module during resolution and updating state. **It already implies `--write-locks`**, so no extra flag is needed.

If you only want to update the runtime config:

~~~bash
./gradlew dependencies --configuration runtimeClasspath --update-locks org.apache.commons:commons-lang3
~~~

However, this command **does not guarantee `compileClasspath` and test configurations were also updated**. For the demo, use the first command without limiting configurations so the report resolves all relevant configurations of the current project.

Next:

~~~bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew clean build
git diff -- build.gradle gradle.lockfile
~~~

Verify the selected version moved from `3.17.0` to `3.18.0` in the expected configurations; also inspect any affected transitive dependencies.

### 7.3. Full state update: `--write-locks`

~~~bash
./gradlew dependencies --write-locks
~~~

This command regenerates state for resolved configurations, suitable for bootstrapping, upgrading a platform/BOM, or changing a multi-module graph. It can make the Git diff **larger** by adding/removing modules or updating selected versions of dynamic dependencies.

Comparison:

| Scenario | Typically appropriate option |
| --- | --- |
| Initializing the lockfile for the first time | `--write-locks` |
| Upgrading only 1–2 reviewed modules | `--update-locks group:name` |
| Upgrading a whole BOM or related dependency group | `--write-locks` after reviewing scope |
| Merging two branches with graph changes | Controlled regeneration, possibly `--write-locks` |
| Only revalidating metadata/artifact cache | `--refresh-dependencies` — **does not replace updating locks** |
| Only re-running tasks that were `UP-TO-DATE` | `--rerun-tasks` — **distinct from dependency locking** |

### 7.4. Verifying the program after upgrading

~~~bash
./gradlew clean build
./gradlew -q run
./gradlew -q run --args='Lock'
~~~

The two `run` invocations continue producing stdout:

~~~text
reverse=eldarG
reverse=kcoL
~~~

These are **two output lines combined for reference**, not one command printing both lines at once. Although the method used in the demo did not change behavior, in a real project you must run compile, unit/integration tests, and check changelogs/security implications before merging.

## 8. Updating one module can still affect the transitive graph

An HTTP client or logging framework upgrade often alters the transitive graph:

~~~text
Before upgrade:
  application -> http-client 1.0 -> codec 1.2

After upgrade:
  application -> http-client 2.0 -> codec 1.4
                           -> new-transport 2.0
~~~

Even if you only allow updating `http-client`, Gradle can:

1. Keep locked transitive versions when constraints remain compatible.
2. Allow version changes on other modules required by version constraints/rules.
3. Report a conflict if the new graph cannot satisfy the remaining strict locks.
4. Add or remove transitive modules in lock state when they are the valid resolution outcome.

Therefore, **`--update-locks` does not promise the Git diff will have strictly one changed line**. Gradle documentation explicitly notes that versions of other modules may change if resolution rules require it.

### 8.1. Updating several modules at once

~~~bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3,org.slf4j:slf4j-api
~~~

Commas separate `group:name`. Both modules do not need to exist in the demo; this is a syntax example for real builds.

Wildcards are valid, though you must understand their scope:

~~~bash
./gradlew dependencies --update-locks 'org.apache.commons:*'
./gradlew dependencies --update-locks '*:guava'
~~~

- `org.apache.commons:*`: modules belonging to that group.
- `*:guava`: modules named `guava` regardless of group.
- Broad wildcards can unlock more than originally intended. Prefer specific `group:name`.

In multi-module projects, add exact task paths `:app:dependencies` and `:library:dependencies` for proper scope instead of only running root.

### 8.2. Explaining why a transitive version changed

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

`dependencies` helps view the graph and dependency paths; `dependencyInsight` shows the selected version and reasons/constraints. For another module, replace `commons-lang3` with the exact `group:name` or module name to investigate.

Do not ignore a new dependency just because it is transitive: that version still affects runtime, vulnerabilities, and license compliance.

## 9. How does Gradle enforce locked state?

When locking is enabled and corresponding state exists, Gradle uses locked versions as **`strictly` constraints** on modules. Key distinctions to remember:

- **Transitive dependency:** when the graph contains the module, the lock constrains its selected version.
- **Direct dependency:** a version declaration is normally interpreted as `require`. If a direct declaration bumps to a version higher than the recorded strict lock, resolution conflicts.
- **Dependency set:** lock state is also compared against the resolved module list. A module added/removed relative to state can trigger validation errors in default lock mode.
- **Missing lock state:** behavior depends on lock mode; do not assume every configuration has lock lines merely from calling `lockAllConfigurations()`.

Example table:

| Build change | Likely outcome | How to fix |
| --- | --- | --- |
| Direct dependency asks for newer version than locked version | Version conflict | Update state intentionally |
| Added direct/transitive module | New dependency outside lock | Regenerate relevant configs, review |
| Removed module present in lock | Lock entry missing from resolved graph | Regenerate state, check dependency paths |
| Changed BOM/platform | Multiple versions or modules change | Review BOM scope, tests, and lockfile |
| Dynamic version gets a new release | Graph keeps using locked version | Working as intended; update when approved |
| Repository no longer has locked artifact | Resolution fails | Investigate repository; do not hand-edit lock |
| New configuration lacks lock state | May fail under `STRICT` | Write state for config or adjust scope |

### 9.1. Lock modes: DEFAULT, STRICT, LENIENT

In `build.gradle`, after establishing a complete baseline, you can choose:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
~~~

| Mode | Meaning |
| --- | --- |
| **DEFAULT** | Checks graph and locked versions against existing state |
| **STRICT** | Like DEFAULT, plus **fails if a locked configuration lacks lock state** |
| **LENIENT** | Still pins dynamic versions while relaxing graph-change checks, such as added/removed modules or transitive drift |

`LENIENT` is useful for experiments but weakens enforcement for release CI. If CI should catch configurations forgotten from locking, **`STRICT` after a full bootstrap** is usually better.

### 9.2. Changing modules/SNAPSHOTs are unsuitable for reproducible locking

If a dependency is `com.example:client:1.0-SNAPSHOT`, the same coordinates can be republished with different bytes. A lockfile only stores `group:name:version`, without pinning contents. Gradle warns when persisting lock state containing changing modules. For release pipelines, prefer **immutable** artifact versions, combining locking and verification. For integration snapshots, understand the limitations and repository/TTL policies.

## 10. Multi-project builds and per-module files

Example:

~~~text
root/
├── settings.gradle
├── build.gradle
├── app/
│   ├── build.gradle
│   └── gradle.lockfile
├── library/
│   ├── build.gradle
│   └── gradle.lockfile
└── gradle/
    └── wrapper/
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'multi-demo'
include 'app', 'library'
~~~

`app/build.gradle` can declare:

~~~groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':library')
}

dependencyLocking {
    lockAllConfigurations()
}
~~~

This is an **excerpt of project `:app`**, not a complete multi-project demo, because `:library` also needs its plugins/variants, structure, and dependencies properly configured.

**Key points:**

1. Each Gradle project has its own graph/configurations. `app/gradle.lockfile` is not replaced by `root/gradle.lockfile`.
2. A root command such as `./gradlew dependencies --write-locks` does not automatically create state for all subprojects.
3. To resolve locked modules:

~~~bash
./gradlew :app:dependencies :library:dependencies --write-locks
~~~

4. If a plugin creates variants/extra configurations only when specialized tasks run, plan invocations to cover them.
5. In CI, check the right target modules and configurations; a root report does not reflect every runtime graph.

### 10.1. Included builds and build logic

`buildSrc` or an included build `build-logic` can declare external libraries **to build Gradle plugins/conventions**, yet those are a separate build graph from the application's `runtimeClasspath`. Do not assume `root/gradle.lockfile` automatically locks every plugin/build-logic classpath. If needed, manage locking/verification inside each build and check how they resolve.

### 10.2. Separate buildscript lock

If you enable `buildscript.configurations.classpath.resolutionStrategy.activateDependencyLocking()`, Gradle writes state to **`buildscript-gradle.lockfile`**. This is not proof that every plugin ID in `plugins {}` is locked; the plugins DSL uses separate plugin resolution. During review, distinguish project dependencies, buildscript classpath, and plugin dependencies.

## 11. Git merge conflicts in lockfiles

Two branches editing `gradle.lockfile` simultaneously is normal. Do not resolve it by arbitrarily keeping all of `ours` or `theirs`.

### 11.1. Why manual text merging is dangerous

A lockfile encodes **modules and configuration lists**. Mechanically combining two branches can:

- Introduce two incompatible versions of the same module into state.
- Drop a transitive module just added by one branch.
- Retain a module the build model removed.
- Record state under the wrong configuration or scope.
- Break CI or, under `LENIENT`, stop protecting the graph as intended.

### 11.2. Safe conflict-resolution workflow

1. Merge/rebase **`build.gradle`, `settings.gradle`, version catalog, and platform constraints** first, deciding which dependency changes to keep.
2. If the lockfile has conflict markers, temporarily put it into valid textual state so Gradle can run; **do not treat that interim file as reviewed state**.
3. Regenerate lock state on the merged model:

~~~bash
# Single-project:
./gradlew dependencies --write-locks

# Multi-project, only when these modules exist:
./gradlew :app:dependencies :library:dependencies --write-locks
~~~

4. Review `git diff` and run `dependencyInsight` on key modules.
5. Run tests, check CI, and confirm no `<<<<<<<`/`=======`/`>>>>>>>` markers remain.
6. Commit the Gradle-regenerated and reviewed lockfile.

If running a full `--write-locks` creates an unexpectedly huge diff, inspect dynamic versions, repositories, BOMs, or constraints altered by the merge. Selective updates may be considered once a valid baseline exists, but **never rewrite the selected graph by hand**.

## 12. CI: lockfiles must be verified, not automatically replaced

In a normal pull request, CI should use the Wrapper and **not pass `--write-locks` during validation**:

~~~bash
./gradlew --version
./gradlew clean build
~~~

This is how CI verifies whether the build model and **committed lock state** remain consistent, provided relevant tasks/configurations are resolved. To catch configurations lacking lock state, `LockMode.STRICT` can be applied once the entire baseline has been generated.

**Not recommended as default validation:**

~~~bash
./gradlew clean build --write-locks
~~~

Reason: CI could overwrite lock state before verifying whether the state committed in the PR is valid, making silent updates hard to catch. If version-bumping automation exists, it should open a **separate PR with declaration + lockfile diffs**, run tests, and require review.

### 12.1. Coverage in CI

`build` does not always resolve every custom configuration. A project with `integrationTestRuntimeClasspath`, Android flavors, or custom toolchains may need additional tasks. CI must exercise the configurations/variants that actually matter. Under `STRICT`, an unlocked-state configuration can fail the job, revealing missing baselines, so prepare state for valid targets beforehand.

### 12.2. Reviewing dependency diffs alongside tests

Checklist for upgrade PRs:

- Update declarations or version catalogs in the right scope.
- Generate/update the lockfile with Gradle, never by hand.
- Inspect added/removed modules and old/new selected versions.
- Check `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, or corresponding variants.
- Run unit/integration/smoke tests and security policy checks.
- Read changelogs/migration guides and check API/binary compatibility.
- Commit the right files; keep caches, logs, and secrets out of Git.
- Ensure CI does not rewrite state outside pull requests.

## 13. Lockfile vs dependency verification, caches, and catalogs

| Mechanism | What is protected | Files/flags |
| --- | --- | --- |
| **Dependency locking** | Selected module versions per configuration | `gradle.lockfile`, `--write-locks`, `--update-locks` |
| **Dependency verification** | Byte integrity/identity via trusted checksums/signatures | `gradle/verification-metadata.xml`, `--write-verification-metadata sha256` |
| **Version Catalog** | Centralized aliases and requested versions | `gradle/libs.versions.toml` |
| **Dependency cache** | Saved and reused metadata/artifact files | `GRADLE_USER_HOME/caches/modules-2`, `--offline`, `--refresh-dependencies` |
| **Build Cache** | Reuse outputs of cacheable tasks | `--build-cache` and build cache config |
| **Configuration Cache** | Reuse task graph/configuration state | `--configuration-cache` |

### 13.1. Verification complements locking

To bootstrap checksums:

~~~bash
./gradlew --write-verification-metadata sha256
~~~

This is a **separate workflow** creating or updating `gradle/verification-metadata.xml`. It is not equivalent to `--write-locks`. Auto-generated metadata must be reviewed: the tool can record checksums of artifacts currently in repositories, yet **cannot automatically know whether those sources are trustworthy**.

For instance, suppose a JAR stays at version `3.17.0` yet is republished with different bytes. The lockfile still retains the old version string; **verification** detects checksum/signature mismatches against trusted values. Conversely, verification having valid hashes for multiple artifacts does not prevent a dynamic selector from changing selected versions without locking.

### 13.2. Refresh does not update locks

`--refresh-dependencies` forces Gradle to recheck dependency cache/repository metadata, yet **does not drop locked version constraints** or automatically generate a new lockfile.

Comparison:

~~~bash
# Update selected versions in lock state:
./gradlew dependencies --update-locks org.apache.commons:commons-lang3

# Recheck metadata cache while still respecting the lockfile:
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath

# Force tasks to re-run; does not mean updating locks:
./gradlew --rerun-tasks build
~~~

`clean` only clears build outputs per task plugins; `--offline` only uses the existing dependency cache for resolution and does not substitute for downloading artifact bytes. **Having a lockfile does not mean a build can run completely offline with an empty cache.**

## 14. Common errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Raised direct version and hit conflict | New declaration with stale lock | Use `--update-locks` on the right module/configurations |
| Added dependency causes lock mismatch | New graph has module outside state | Regenerate state, inspect transitive dependencies |
| Removed dependency still has lock entry | Old state not yet updated | Run `--write-locks` for relevant configs |
| Missing `gradle.lockfile` | Locking not enabled, not resolved, or build failed | Verify scope and `dependencies --write-locks` command |
| Root lockfile exists, subproject missing | Lockfiles live per project | Invoke `:app:dependencies --write-locks` |
| New file does not appear in `git diff` | File is untracked | Check `git status`/open file or `git add -N` |
| Lockfile is ignored | `*.lockfile` or overly broad ignore | Fix `.gitignore` and track lockfiles |
| `STRICT` fails on new configuration | No initial lock state yet | Resolve/write state, review variants |
| `--update-locks` changed other modules | Graph/rules/constraints depend on each other | Use `dependencyInsight` and review diff |
| Full `--write-locks` creates large diff | Many configs/dynamic/BOM changes | Check scope; consider selective update |
| Merge conflict in lockfile | Two branches updated graphs differently | Merge build model first, regenerate via Gradle |
| Only `--refresh-dependencies` leaves version unchanged | Lock still pins old version | Use lock update once new version is approved |
| Cache has JAR yet offline fails | Missing metadata/plugins/toolchain/Wrapper | Prefetch for the exact invocation |
| SNAPSHOT changes bytes while lock stays unchanged | Lock does not pin artifact bytes | Avoid changing modules in releases; use immutable versions and verification |
| `buildEnvironment` differs from app lock | Buildscript classpath differs from project | Check `buildscript-gradle.lockfile` if locking enabled |
| CI build green despite PR missing lock update | CI ran `--write-locks` before validating | Remove flag from validation, check Git diff |
| Module forced or constrained unexpectedly | Version rules intervene in resolution | Read `dependencyInsight`, check platform/constraints |
| Lockfile contains `empty=...` | Config has no modules | This can be valid state; do not delete manually |
| Repository lacks locked artifact | Artifact deleted, wrong repo/auth | Fix source/repo policy; do not change lock arbitrarily |

### 14.1. Diagnostic sequence

~~~text
Version/state error in which configuration?
                  |
                  v
Which declaration just changed (build.gradle/catalog/BOM)?
                  |
                  v
What selected version does the project lockfile record?
                  |
                  v
Are there new direct/transitive modules, constraints, or variants?
                  |
                  v
Choose an intentional update:
--update-locks group:name or --write-locks
                  |
                  v
Resolve the right configuration and read dependencyInsight
                  |
                  v
Review Git diff + run tests
                  |
                  v
Commit/PR/CI
~~~

Do not start by wiping `~/.gradle/caches` or manually editing the lockfile. Most errors here stem from a difference between the **desired model** and **committed resolved state**, not a corrupted cache.

## 15. Advanced needs

### 15.1. Allowing a group of modules to update freely

Gradle supports ignoring selected dependencies during locking:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
    ignoredDependencies.add('com.example.internal:*')
}
~~~

This is an **exception that reduces reproducibility**. Ignored modules are not validated/written like other modules; their transitive dependencies **are not automatically all ignored**. Only use when the team has a clear policy, and never use `*:*` to disable all locking.

### 15.2. Separating lockfiles intentionally by context

Gradle allows customizing the lockfile path:

~~~groovy
// Standalone example for a specialized project with multiple lock states.
def target = 'scala-2.12'

dependencyLocking {
    lockFile = file(projectDir.toString() + '/locking/gradle-' + target + '.lockfile')
}
~~~

This is a **custom `lockFile` location snippet**, not required for the Java demo. When using multiple lockfiles, commit all supported states, ensure CI picks the right file per target configuration, and never use uncontrolled environment variables to generate "one lockfile per machine."

### 15.3. Migrating legacy lockfiles

Older Gradle builds once had lockfiles **per configuration**. When upgrading Gradle and writing state with modern mechanisms, Gradle can transition to one **`gradle.lockfile` per project** and clean up migrated legacy files. Review coverage before deleting old files, run tests/CI on the target Wrapper, and commit migration as an explicit change.

### 15.4. Opting one configuration out of locking

You can omit `activateDependencyLocking()` on that configuration, or use `deactivateDependencyLocking()` when overriding a broad policy. Old state can be cleaned by Gradle when a `--write-locks` run resolves the relevant configuration. Do not drop locking across the whole build just because one special configuration does not fit.

## 16. Practice exercises with answers

### Exercise A — dynamic version and lock

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.+'
}
~~~

Illustrative lock state has `org.apache.commons:commons-lang3:3.17.0=runtimeClasspath`. Release `3.18.0` appears; will the build automatically select 3.18.0? **Not if lock state is active**, because the selected version is locked. Upgrading requires a Gradle command and review.

### Exercise B — why root `dependencies --write-locks` is insufficient

Multi-project root runs `./gradlew dependencies --write-locks`, yet `app/gradle.lockfile` is missing. **Reason:** the root task does not automatically resolve all subprojects. Enable locking in `:app` and run `:app:dependencies --write-locks` or a task that actually resolves that configuration.

### Exercise C — updating only one module

~~~bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
~~~

This flag implies write locks. Why must other modules still be reviewed? **The transitive graph can change** per the new version's resolution rules.

### Exercise D — Git diff on a new file

`gradle.lockfile` was just generated, yet `git diff -- gradle.lockfile` displays nothing. **Reason:** the file is untracked. Check `git status --short`, open the file, or use `git add -N gradle.lockfile` to view the diff before committing.

### Exercise E — can `3.17.0` be edited to `3.18.0` in a text editor?

Textually possible, yet **not recommended**: lock state is a resolution result that can span multiple configurations and transitive modules. Update declarations and run `--update-locks`/`--write-locks` so Gradle generates valid state.

### Exercise F — does a lockfile prevent tampered JARs?

No. Version locking preserves module coordinates; **dependency verification** checks trusted checksums/signatures. Combine both mechanisms with immutable repository artifacts for reproducibility and security.

### Exercise G — should CI always run `--write-locks`?

No, because validation would overwrite state instead of checking committed state. CI should normally run builds/tests **without lock-writing flags**; a separate update pipeline can open PRs for review.

### Exercise H — merge conflict

Two branches both modified `gradle.lockfile`. The right approach is merging declarations/constraints first, regenerating state with Gradle, reviewing the entire diff, checking `dependencyInsight`, and running tests. Do not randomly pick `ours`/`theirs` for the whole file.

### Exercise I — STRICT missing state

A plugin adds `integrationTestRuntimeClasspath` without lock state; `STRICT` fails. Decide whether this config must be locked and generate state if so. Do not switch the whole project to `LENIENT` just to silence the error.

## 17. Pre-merge pull request checklist

1. Is there a **reason** for upgrading the dependency and has the target version been reviewed?
2. Were declarations in `build.gradle`/catalog/BOM/constraints updated accurately?
3. Was state generated with `--update-locks` when selective or `--write-locks` when a full update was needed?
4. Were **`gradle.lockfile` and any subproject/buildscript lockfiles** inspected?
5. Were added/removed/version-changed transitive modules inspected individually?
6. Were `dependencies`/`dependencyInsight` run on the right project/configuration?
7. Were ABI/API compatibility, release notes, and security policies checked for the new version?
8. Did compile, unit tests, and integration/smoke tasks pass on the target Wrapper/JDK?
9. If using dependency verification, were `verification-metadata.xml` and checksums reviewed?
10. Is the lockfile **tracked in Git**, unignored, and free of conflict markers?
11. Does CI validate **committed state**, rather than auto-writing state before checking?
12. Does the PR clearly state **old -> new module, reason, scope, and verification results**?

## Official references

- [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): locking config, file format, `--write-locks`, `--update-locks`, modes, transitives, and migration.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): flags related to dependency locks.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): declarable/resolvable/consumable roles.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`/`dependencyInsight` and selected versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums, signatures, `verification-metadata.xml`.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): dynamic/changing versions and `--refresh-dependencies`.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): aliases and requested versions.
- [Maven Central — Commons Lang 3.18.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.18.0): artifact used for the version-upgrade example.
