# Cache Cleanup Policies and Distinguishing Them from Deleting the Build Directory in Gradle

The `./gradlew clean` command is often run when a build fails or when verifying artifact reproducibility. However, `clean` **does not mean "delete all Gradle caches."** It acts on **build outputs** of the projects whose `clean` task is invoked, whereas dependency artifacts, the task output build cache, the configuration cache, Gradle distributions, transformed artifacts, and daemon logs each have **their own locations, purposes, retention policies, and handling procedures**.

A classic question: "I ran `./gradlew clean`, yet Gradle still reported `FROM-CACHE` — is Gradle broken?" **No.** `clean` deletes current outputs in `build/`; when the build cache is enabled, Gradle can still restore outputs matching the same task inputs from a cache stored elsewhere. That is precisely why we must separate **deleting outputs** from **cleaning caches**.

This Knowledge lesson, **"Cache cleanup policies and distinguishing them from deleting the build directory,"** in the **Cache layers** group under **Build Tool Gradle**, explains:

1. How `<project>/build/`, project `.gradle/`, `GRADLE_USER_HOME`, and the remote cache differ.
2. What `clean` actually deletes, and why it is not a global Gradle reset command.
3. How to distinguish **UP-TO-DATE**, **FROM-CACHE**, the **configuration cache**, the **dependency cache**, the **compiled script cache**, the **wrapper distribution cache**, the **transform cache**, and daemon state.
4. How Gradle automatically cleans up caches over time; default retention, init scripts, and `DEFAULT`, `ALWAYS`, `DISABLED` modes.
5. When to use `--refresh-dependencies`, `--rerun-tasks`, `--no-build-cache`, `--no-configuration-cache`, `--offline`, or `--stop` instead of deleting directories.
6. Safe cache cleanup workflows on laptops, monorepos, CI runners, and remote build caches.
7. A runnable Java 17 lab using Gradle 8.10.2, Groovy/Kotlin DSL, and `javac`/`java`, with exact stdout and guidance on reading task outcomes.

**Principle:** fix the **actual layer having the issue**, use the **least destructive intervention**, and be able to explain **what was deleted, what remains intact, and what will be regenerated**.

## 1. Overall model: outputs vs. caches

Three groups of data are easily confused:

- **Build-generated outputs:** compiled classes, JARs, test reports, generated sources, distributions... usually under `<project>/build/`.
- **Gradle state/caches:** data helping resolve dependencies, skip tasks, avoid reconfiguring the build, restore task outputs, and store toolchains/distributions... located in project `.gradle/` or Gradle User Home.
- **External build data:** source code, committed Gradle Wrapper files, external repositories, remote build caches, IDE caches, and CI service caches. Normal `clean` never deletes these.

Simplified diagram:

```mermaid
flowchart TD
    U["Source + build scripts"] --> G["Gradle configuration/task execution"]
    G --> O["<project>/build/: outputs"]
    G --> P["<root>/.gradle/: project-local state"]
    G --> H["Gradle User Home: shared caches + distributions"]
    G <--> R["Optional remote build cache"]
    C["./gradlew clean"] --> O
    A["Gradle cache retention policy"] --> H
    A --> P
    X["Manual recovery (last resort)"] --> P
    X --> H
```

The arrow `clean -> build/` does **not** imply `clean -> ~/.gradle/caches/` or `clean -> remote cache`.

### Same word "cache," different purposes

For example:

- Dependency cache avoids **re-downloading libraries**.
- Task output build cache avoids **re-executing a cacheable task** when inputs/implementation match.
- Configuration cache avoids **re-running full configuration** when configuration inputs are valid.
- Project-local incremental history lets Gradle evaluate **`UP-TO-DATE`** for the current workspace.
- The JVM daemon cuts startup overhead; it is not a folder for `clean` to delete.

There is no single "cache bucket" that `clean` can safely reset across all types.

## 2. Directory map: remember ownership levels

Suppose your project is `cache-cleanup-lab`:

```text
cache-cleanup-lab/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/main/java/...
├── build/                       # (A) project outputs
│   ├── classes/
│   ├── libs/
│   ├── reports/
│   └── tmp/
└── .gradle/                     # (B) project-local caches/state
    ├── <gradle-version>/
    └── configuration-cache/
```

In the user home, by default `~/.gradle/` on Linux/macOS and typically `%USERPROFILE%\.gradle\` on Windows:

```text
~/.gradle/                       # (C) Gradle User Home
├── caches/
│   ├── <gradle-version>/        # compiled scripts / version-specific
│   ├── modules-2/               # dependency artifacts + metadata
│   ├── build-cache-1/           # local task-output build cache
│   ├── transforms-*/            # artifact transforms
│   └── jars-*/                  # instrumented JAR caches
├── wrapper/dists/               # Gradle Wrapper distributions
├── daemon/<gradle-version>/     # registry + daemon log files
├── jdks/                        # provisioned JDKs if any
├── init.d/                      # init scripts, including cleanup settings if any
└── gradle.properties            # user-level settings, may contain secrets
```

Suffix names such as `modules-2`, `build-cache-1`, `jars-9`, and `transforms-3` are **illustrative format versions**, not a permanent stable contract for automation to hardcode forever. Gradle can change layouts in newer releases. Gradle User Home may also reside elsewhere than `~/.gradle` if `GRADLE_USER_HOME` or CLI home options are set; verify before diagnosing.

### Decision table by directory

| Location | Contents | Usually deleted by `clean`? | Regenerable if lost? |
| --- | --- | --- | --- |
| `<project>/build/` | JARs, classes, generated files, reports | **Yes**, if that project's `clean` task runs | Yes, by running corresponding tasks with inputs/tools available |
| `<root>/.gradle/<version>/` | Project-local task snapshots/state | **No** | Yes, though Gradle must reconfigure/recompute |
| `<root>/.gradle/configuration-cache/` | Serialized configuration model | **No** | Yes, Gradle reconfigures if cache is enabled |
| `GRADLE_USER_HOME/caches/modules-2/` | Downloaded dependencies + metadata | **No** | Yes, if repositories/network/sources remain reachable |
| `GRADLE_USER_HOME/caches/build-cache-1/` | Local build cache task outputs | **No** | Yes, though tasks may have to re-execute |
| `GRADLE_USER_HOME/caches/<version>/` | Script/JAR caches per Gradle version | **No** | Yes, though subsequent builds may be slower |
| `GRADLE_USER_HOME/wrapper/dists/` | Downloaded Wrapper distributions | **No** | Re-downloads if distribution URL is reachable |
| `GRADLE_USER_HOME/daemon/` | Daemon state/logs | **No** | New daemon/logs created when needed |
| Remote build cache | Task outputs on another server | **No** | Per server retention/policy; never delete casually |
| `src/`, `settings.gradle`, `gradlew` | Sources and build definitions | **No** | Cannot be treated as caches to delete |

**Critical warning:** deleting all of `~/.gradle` deletes more than caches. You can wipe out `gradle.properties`, init scripts, credentials, downloaded JDKs, Wrapper distributions, and debug logs. Never treat the entire Gradle User Home as a trash folder.

## 3. `clean` is a build task, not "clear all caches"

When applying plugins such as `java`, `java-library`, or `application` (via the `base`/lifecycle plugins), a project normally gets a `Delete`-type `clean` task bound to its current **build directory**.

For example:

```bash
./gradlew clean
```

means asking Gradle to execute the `clean` task(s) matching the task selector in the build/project context—not asking Gradle to delete every directory containing the word "cache." In multi-project builds, use **explicit task paths** to avoid mistakes:

```bash
./gradlew :app:clean
./gradlew :core:clean
```

`:app:clean` runs only the `clean` task of `:app`; when configured by convention, it deletes the app's `layout.buildDirectory`. In a single-root Java project, `:clean` deletes the root's build directory. With an unqualified `clean` on the CLI, Gradle can select matching tasks across subprojects depending on project context; use qualified paths for exact scoping.

**Not every project has a `clean` task by default.** A project without the Base/Java/Application plugin or an equivalent plugin may lack that task. Run:

```bash
./gradlew tasks --all
./gradlew :app:tasks --all
```

to see which tasks actually exist rather than claiming every Gradle project has `clean` as a plugin-independent built-in command.

### Build directories can be customized

In modern Gradle, output directories are represented by `layout.buildDirectory`. If a module customizes it:

```groovy
layout.buildDirectory = layout.projectDirectory.dir('out')
```

then a properly configured `clean` task can target **`out/`** rather than a folder named `build/`. This is an illustrative snippet, not a mandatory lab step.

**Important:** custom tasks writing files outside `layout.buildDirectory` or declared outputs may **not be cleaned** by the standard `clean` task. If a task writes to `generated/` at root or `../shared-output/`, design dedicated ownership and cleanup tasks instead of stretching `clean` to wipe arbitrary folders.

### What `clean` does NOT do

`clean` does not automatically:

- Delete downloaded dependency artifacts in User Home.
- Delete the local/remote task output build cache.
- Delete `.gradle/configuration-cache`.
- Delete Wrapper distributions.
- Delete provisioned JDK toolchains.
- Delete daemon logs.
- Force Gradle to refresh dependency resolution for all modules.
- Delete the Gradle installation, Maven cache, or IDE indexes.
- Re-download dependencies or wipe caches for all projects on the machine.

That is why `clean` is generally far **less destructive** than clearing caches.

## 4. Three commonly misunderstood task states

After running a Gradle task, you may see:

| Status | Simplified meaning | What data does it depend on? |
| --- | --- | --- |
| `UP-TO-DATE` | Existing task outputs match input/output snapshots; action needs no run | Workspace task history and outputs |
| `FROM-CACHE` | Matching task outputs fetched from build cache; action needs no run | Local/remote build cache and task cache key |
| Task actually executes | Gradle runs the action because no valid/reusable output exists | Sources/tools/plugins/configuration |
| `NO-SOURCE` | Source task is empty; Gradle has no work to do | Input source set |
| `SKIPPED` | Task skipped due to a condition or task logic | Task semantics |

**`FROM-CACHE` does not prove `clean` failed**. It proves the build cache still held matching artifacts after current outputs were deleted, which is the intended behavior.

### Relationship between clean and build cache

```text
Run 1: build --build-cache
  compileJava executes
  -> build/classes/java/main/... is created
  -> entry can be stored in local build cache

Run 2: build --build-cache
  inputs and outputs unchanged
  -> compileJava can be UP-TO-DATE

Run clean
  -> build/ is deleted
  -> build cache in user home remains

Run 3: build --build-cache
  outputs missing
  -> compileJava can be FROM-CACHE
  -> classes are restored without recompiling
```

`FROM-CACHE` might not appear if the task is not cacheable, caching is disabled, inputs/plugins/toolchain changed, the cache entry was evicted or corrupted, or the task was forced to execute. **Never hardcode a task outcome as a guaranteed rule across every machine.**

## 5. Dependency cache is not build cache

These two layers are frequently conflated.

**Dependency cache**:

- Stores artifacts and metadata of resolved external modules/Gradle plugins.
- Example location: `GRADLE_USER_HOME/caches/modules-2/`.
- Avoids re-downloading POMs/JARs and reprocessing repository metadata.
- Has TTL logic for dynamic versions and changing modules.
- Works even when you **do not enable the task output build cache**.
- `--refresh-dependencies` triggers rechecking dependency resolution, not a standard way to wipe all cached bytes.

**Task output build cache**:

- Stores outputs of cacheable tasks keyed by input/implementation fingerprints.
- Example local cache: `GRADLE_USER_HOME/caches/build-cache-1/`.
- On a match, Gradle can restore outputs instead of running the task action.
- Enabled via `--build-cache` or `org.gradle.caching=true`, provided environment/config do not disable it.
- Can have both a **local cache** and a **remote cache**.
- Not a store "holding all Maven dependencies" in place of the dependency cache.

### Fixing stale dependencies properly

If a dependency was republished or a dynamic version has not updated, start with:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew build --refresh-dependencies
```

`--refresh-dependencies` tells Gradle to **recheck** repositories/metadata and verify artifacts; it **does not necessarily re-download entire JARs** if checksums confirm existing files are unchanged. It is not equivalent to:

```text
deleting ~/.gradle/caches/modules-2
```

Manually deleting the cache can break offline builds and force massive re-downloads, when the true cause is repository ordering, metadata, a missing `changing` flag, or a dependency lockfile.

### Dynamic/changing TTL and retention are two separate policies

- **Resolution TTL**: how long Gradle can reuse resolved dynamic/changing version metadata before checking the server again. Current docs state about **24 hours** by default for dynamic/changing dependencies (customizable via API).
- **Retention of cached artifact files**: how long **unused** artifacts are kept before Gradle deletes them from disk. Current docs state **30 days** by default for downloaded resources.

An artifact not re-downloaded for 24 hours **is not deleted from disk after 24 hours**. Nor does "downloaded resources retention = 30 days" mean Gradle checks for new versions only every 30 days.

You can adjust TTL in a build script when truly needed, e.g.:

```groovy
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor 10, 'minutes'
    resolutionStrategy.cacheChangingModulesFor 4, 'hours'
}
```

This is **resolution TTL configuration**, **not** Gradle User Home cache cleanup retention. Do not drop TTL to 0 company-wide just to fix one stale artifact, as it increases repository traffic and hurts stability.

## 6. Configuration cache does not live in build/

The `Configuration cache` lets Gradle reuse build configuration across compatible runs. Project-local data typically lives under:

```text
<root>/.gradle/configuration-cache/
```

It **differs** from:

- `build/`: compiled classes/JARs.
- `~/.gradle/caches/build-cache-1/`: task output build cache.
- `.gradle/<gradle-version>/`: project-local incremental/task state.
- Dependency cache: downloaded module artifacts.

Enable once:

```bash
./gradlew build --configuration-cache
```

or declare intentionally in `gradle.properties`:

```properties
org.gradle.configuration-cache=true
```

**No need to delete the configuration cache just because you edited a build script.** Gradle tracks configuration inputs and automatically invalidates/rebuilds the cache entry if changes affect the model. If genuine cache state corruption is found, targeting `.gradle/configuration-cache` alone is far narrower than deleting `~/.gradle`.

`--no-configuration-cache` disables using the mechanism for that invocation; it **does not delete** stored entries. Likewise, `--no-build-cache` does not delete the local build cache.

### Minimal way to test configuration cache errors

```bash
./gradlew help --configuration-cache
./gradlew help --no-configuration-cache
```

Compare behavior with configuration cache enabled vs. disabled. If the build fails only when the cache is on, check the configuration cache report and plugin incompatibilities before manually deleting caches. Misconfigurations such as a task action accessing the `Project` model must be fixed with proper APIs, not worked around permanently by wiping caches every build.

## 7. Wrapper distributions and compiled scripts are also managed separately

The `Gradle Wrapper` lives in the repository under `gradle/wrapper/`, whereas the downloaded distribution used to execute Gradle normally sits at:

```text
GRADLE_USER_HOME/wrapper/dists/
```

These are two **different** things:

- Repo `gradle-wrapper.jar` and `gradle-wrapper.properties` are committed (build bootstrap).
- User Home `wrapper/dists` contains downloaded/unpacked Gradle zips/distributions.

`clean` deletes neither. Deleting the distribution cache can force the Wrapper to re-download the distribution, easily failing offline or when distribution servers are unavailable.

In addition, compiled Groovy/Kotlin DSL script caches and Gradle-generated JARs in `GRADLE_USER_HOME/caches/<version>/` may need to be rebuilt when switching Gradle versions. Deleting them costs build time without fixing broken build script logic.

**Never say "clear the Gradle cache" without naming the cache type and path.** A directory named `wrapper` in the repo is bootstrap code; `wrapper/dists` in User Home is the downloaded distribution.

## 8. Java 17 lab: proving clean differs from build cache

This is a **runnable lab** using Gradle 8.10.2, Java 17, and the core `application` plugin. It needs no external libraries so dependency downloads do not distract from the exercise.

### 8.1. File tree

```text
cache-cleanup-lab/
├── settings.gradle
├── build.gradle
├── gradle.properties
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
                └── cache/
                    └── Main.java
```

The Wrapper files must be **genuinely generated via the Gradle `wrapper` task** and committed; `gradle-wrapper.jar` is not a text file or empty placeholder you can create manually.

### 8.2. settings.gradle

```groovy
rootProject.name = 'cache-cleanup-lab'
```

### 8.3. build.gradle (Groovy DSL)

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

application {
    mainClass = 'demo.cache.Main'
}
```

The `application` plugin brings in Java lifecycle tasks and `run`; it also includes `clean` via Base plugin integration. Java toolchain 17 configures the compiler/launcher per the Gradle Java plugin. When running `javac`/`java` manually, the machine must have JDK 17 (or a target-compatible JDK).

### 8.4. gradle.properties

```properties
# Task output build cache enabled by default for this build.
org.gradle.caching=true

# Configuration cache is not required for the clean lab.
# org.gradle.configuration-cache=true
```

`org.gradle.caching=true` enables the build cache for invocations without an override. You can still pass `--no-build-cache` to diagnose a run. The commented configuration cache line **does not enable it**.

### 8.5. src/main/java/demo/cache/Main.java

```java
package demo.cache;

public final class Main {
    private Main() {
    }

    private record Greeting(String name) {
        String render() {
            return "Hello, " + name + "!";
        }
    }

    public static void main(String[] args) {
        System.out.println(new Greeting("Gradle").render());
        System.out.println("Cache lab: Java 17");
    }
}
```

Nested `record Greeting` requires Java 16+; the lab targets Java 17. There is no randomness, clock, network, or OS-specific output, so stdout from the program itself is deterministic.

### 8.6. Generating the Wrapper once

If creating a new project with a compatible Gradle installed:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

Afterward, use the committed Wrapper in the repo. Linux/macOS:

```bash
./gradlew --version
./gradlew build --build-cache --console=plain
./gradlew -q run
```

Stdout **printed by `demo.cache.Main`**, excluding Gradle logs:

```text
Hello, Gradle!
Cache lab: Java 17
```

`--version` and `build` also output logs/task statuses depending on Gradle, JDK, and cache state. Do not confuse `run`'s stdout with all Gradle console output.

### 8.7. PowerShell equivalent

```powershell
.\gradlew.bat --version
.\gradlew.bat build --build-cache --console=plain
.\gradlew.bat -q run
```

Stdout of the Java app:

```text
Hello, Gradle!
Cache lab: Java 17
```

### 8.8. Clean + cache test sequence

From the project root:

```bash
# First run: may compile and store task outputs in cache.
./gradlew build --build-cache --console=plain

# Next run: if inputs/outputs unchanged, compileJava can be UP-TO-DATE.
./gradlew build --build-cache --console=plain

# Delete project build outputs.
./gradlew clean --console=plain

# build/ was deleted; cache entry can still remain in User Home.
./gradlew build --build-cache --console=plain

# Java program runs once outputs are built or restored.
./gradlew -q run
```

Do not assume every task reports `FROM-CACHE`. Some lifecycle tasks have no actions, some are non-cacheable, and some have changed inputs. For `compileJava`, after `clean` it **can** report `FROM-CACHE` if a valid cache entry exists; this proves `clean` did not delete the build cache.

### 8.9. Control: build cache disabled for one invocation

```bash
./gradlew clean
./gradlew build --no-build-cache --console=plain
```

Even though `gradle.properties` enables caching, `--no-build-cache` for this run prevents Gradle from using the build cache. Tasks can re-run; the command **does not delete** previously stored cache entries. Subsequent builds can use caching again.

### 8.10. Control: rerun is not clean

```bash
./gradlew compileJava --rerun-tasks --console=plain
```

`--rerun-tasks` forces requested task(s) and dependencies to execute, bypassing up-to-date checks; **it does not delete all of `build/`**. Use this when you need re-execution for diagnosis without wiping other reports/artifacts.

To inspect behavior free of cache interference, add `--no-build-cache`:

```bash
./gradlew compileJava --rerun-tasks --no-build-cache --console=plain
```

Running this does not clean Gradle User Home. Task output build cache and dependency cache are two independent layers.

### 8.11. Verifying Java independently with javac/java

To confirm the Java program does not depend on Gradle caching:

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -encoding UTF-8 -d manual-classes \
    src/main/java/demo/cache/Main.java
java -cp manual-classes demo.cache.Main
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force manual-classes | Out-Null
javac --release 17 -encoding UTF-8 -d manual-classes src/main/java/demo/cache/Main.java
java -cp manual-classes demo.cache.Main
```

Exact stdout:

```text
Hello, Gradle!
Cache lab: Java 17
```

**Important distinction:** running `javac`/`java` directly does not read `build.gradle`, does not use Gradle's local/remote build cache, and puts class files into `manual-classes/`, outside the default build directory. Therefore, `./gradlew clean` **does not delete `manual-classes/`**. If you need to clean manual outputs, manage that directory yourself per your workflow rather than expecting Gradle to handle it.

### 8.12. Complete Kotlin DSL alternative

If using Kotlin DSL, replace `settings.gradle`/`build.gradle` with the two files below (Java source and `gradle.properties` remain unchanged).

`settings.gradle.kts`:

```kotlin
rootProject.name = "cache-cleanup-lab"
```

`build.gradle.kts`:

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

application {
    mainClass.set("demo.cache.Main")
}
```

Use the same Wrapper commands, `javac`/`java`, and stdout. Do not keep both DSL build scripts side by side expecting Gradle to merge their contents; stick to one DSL consistently per project.

### 8.13. Checking Java plugin output files

After a successful build, you typically see:

```text
build/classes/java/main/demo/cache/Main.class
build/classes/java/main/demo/cache/Main$Greeting.class
build/libs/cache-cleanup-lab.jar
```

Depending on version and tasks run, other files such as reports/tmp/distributions may or may not exist. With the Gradle Java plugin, `build` contains `jar`/`assemble`; artifact names may vary if the project customizes `archiveBaseName`/version.

`./gradlew clean` deletes the root's build directory. It **does not** delete `src/main/java`, `gradlew`, `gradle/wrapper/`, `gradle.properties`, or downloaded Gradle distributions in User Home.

## 9. Gradle's automatic cache cleanup policies over time

Per the **Gradle-managed Directories and Caches** guide in current Gradle docs, Gradle includes **automatic cleanup** for Gradle User Home and project-local caches. Manual full deletion is rarely needed.

Data is purged by **inactivity** and category, not "every `clean` clears caches."

### 9.1. Default retention

| Category | Default retention for unused entries | Example |
| --- | ---: | --- |
| Released wrapper versions/caches | **30 days** | Gradle release distributions and version-specific caches |
| Snapshot wrapper versions/caches | **7 days** | Gradle snapshot distributions |
| Downloaded resources | **30 days** | Dependency artifacts/metadata downloaded from repositories |
| Created resources | **7 days** | Artifact transforms/generated caches |
| Local build cache entries | **7 days** | Task output build cache |
| Daemon logs | **14 days** | Logs in `daemon/<version>/` |
| Project-local version-specific caches | Usually **7 days** unused | `.gradle/<version>/` |

These periods are **defaults described in current documentation**; check your exact Gradle release because older versions have different rules/APIs. Retention does not mean "files older than 7 days get deleted": Gradle checks **last access/usage marks** and eviction rules rather than raw creation dates.

### 9.2. When does cleanup run?

Per docs:

- Gradle checks/cleans periodically, by default **no more than once every 24 hours** for the respective categories.
- With the daemon, cleanup usually runs in the background when the daemon stops/shuts down, not necessarily synchronously inside a `clean` command.
- With `--no-daemon`, cleanup can run in the foreground after the build session.
- Cache entries still in use or needed by active Gradle versions can be retained.
- Gradle handles shared caches used by multiple versions according to compatibility rules.

So if you finish a build and still see an old cache file, that is **not enough proof that auto cleanup is broken**. Check retention category, last access, cleanup schedule, daemon state, and Gradle version.

### 9.3. Not all User Home folders share the same retention

Directories like `gradle.properties`, `init.d/`, and downloaded JDKs should never be treated like arbitrary dependency cache entries. Gradle User Home holds both **user configuration** and caches, so never write a cron job deleting everything matching "file older than 7 days."

## 10. Configuring retention via Gradle User Home init scripts

**Since Gradle 8.0+,** cache category retention can be configured via a dedicated API. This is a **Gradle User Home policy**, because it can serve multiple builds/repositories; **do not** drop the snippet below into `project/build.gradle` expecting it to govern global caches.

Pick **one** DSL compatible with your setup and place the file in `GRADLE_USER_HOME/init.d/`.

### 10.1. Groovy init script

Path:

```text
GRADLE_USER_HOME/init.d/cache-settings.init.gradle
```

Example content (illustrative policy, adjust to needs):

```groovy
beforeSettings { settings ->
    settings.caches {
        releasedWrappers.removeUnusedEntriesAfterDays = 45
        snapshotWrappers.removeUnusedEntriesAfterDays = 10
        downloadedResources.removeUnusedEntriesAfterDays = 45
        createdResources.removeUnusedEntriesAfterDays = 10
        buildCache.removeUnusedEntriesAfterDays = 5
        daemonLogs.removeUnusedEntriesAfterDays = 14
    }
}
```

Meaning:

- Keep unused released Gradle distributions/caches for **45 days**.
- Keep snapshot versions for **10 days**.
- Keep unused downloaded dependencies/resources for **45 days**.
- Clean created/transformed resources after **10 days** unused.
- Clean unused local build cache entries after **5 days**.
- Keep daemon logs for **14 days**.

These are **sample retention values**, not defaults. They intentionally differ from defaults so configuration changes are easy to spot. Do not blindly copy 45/5-day policies onto every CI runner without weighing download speeds, disk quotas, and build frequency.

### 10.2. Kotlin DSL init script

Equivalent path (use **instead of**, never alongside, the Groovy one):

```text
GRADLE_USER_HOME/init.d/cache-settings.init.gradle.kts
```

Content:

```kotlin
beforeSettings {
    caches {
        releasedWrappers.setRemoveUnusedEntriesAfterDays(45)
        snapshotWrappers.setRemoveUnusedEntriesAfterDays(10)
        downloadedResources.setRemoveUnusedEntriesAfterDays(45)
        createdResources.setRemoveUnusedEntriesAfterDays(10)
        buildCache.setRemoveUnusedEntriesAfterDays(5)
        daemonLogs.setRemoveUnusedEntriesAfterDays(14)
    }
}
```

Both snippets target Gradle versions supporting the cache retention DSL since Gradle 8.0. Method/property names differ by DSL, yet the categories and policies match. They **do not** create a `cleanCache` task.

### 10.3. Why configure in User Home instead of root settings?

One User Home can serve multiple builds. If each repository changed global retention in its own `settings.gradle`, repo A wanting 3 days and repo B wanting 90 days would fight over the same shared caches. Gradle places cache cleanup settings in **Gradle User Home init scripts** to avoid conflicting retention policies across projects.

In CI, if each job has its own `GRADLE_USER_HOME`, the init script can be provisioned by the image/runner bootstrap. However, do not mistakenly assume committing a script inside a repo root automatically executes it in User Home: an explicit installation step is required.

### 10.4. Compatibility when running multiple Gradle versions

Docs warn:

- Gradle **prior to 8.0** lacks the same cache retention DSL.
- Shared caches can be accessed by Gradle 7.x/8.x/9.x when sharing a User Home.
- If a newer version wants **longer** retention than an older Gradle's default, the older Gradle can still evict shared entries **sooner** than the newer policy intends.
- When divergent retention policies matter, consider **separating User Homes by Gradle version family** and avoiding uncontrolled sharing.

You can add version guards before applying Gradle 8+ init script APIs, as illustrated in Gradle docs. For a repo pinned to Wrapper 8.10.2, the config above works cleanly; on machines running both Gradle 7 and 9, verify exact init script compatibility.

## 11. Cleanup modes: DEFAULT, ALWAYS, DISABLED

Gradle provides cleanup execution modes:

| Mode | Meaning | When to use |
| --- | --- | --- |
| `Cleanup.DEFAULT` | Periodic cleanup, usually scheduled in background | Default choice for dev machines and stable CI |
| `Cleanup.ALWAYS` | Runs cleanup at the end of every build session | When cleanup must run before auditing/disk checkpoints |
| `Cleanup.DISABLED` | Disables automatic Gradle User Home cleanup | Ephemeral User Home or externally controlled cleanup policies |

A **separate** Kotlin DSL example illustrating mode selection:

```kotlin
beforeSettings {
    caches {
        cleanup = Cleanup.ALWAYS
    }
}
```

Place inside a User Home init script, **never** inside a module's `build.gradle.kts`.

**Do not assume `ALWAYS` means "delete all caches after every build."** It means **run cleanup per retention rules** after every build session, leaving recently used entries intact. This mode adds overhead and can slow down every build.

`DISABLED` deletes nothing; it **turns off automatic cache cleanup**, so caches can grow unbounded without another lifecycle mechanism. Use it on ephemeral CI only when the User Home is genuinely destroyed after the job or managed by external cleanup.

## 12. Local build cache and remote build cache have independent retention

Gradle build caches can include:

- **Local cache:** directory on the machine running Gradle, defaulting under User Home unless reconfigured.
- **Remote cache:** HTTP or other server storing task outputs shared across builders.

`clean` deletes neither. Gradle User Home init retention manages only local/home cache cleanup scopes; it **never sends purge requests to remote cache servers**.

### Placing the build cache in a custom directory

You can configure the local build cache in `settings.gradle`:

```groovy
buildCache {
    local {
        enabled = true
        directory = file('local-build-cache')
    }
}
```

This is an **alternative snippet explaining cache locations**, not a mandatory lab step. It places the local build cache at `local-build-cache/` relative to the settings file. When doing so:

- `clean` still targets project `build/`.
- The local cache sits outside `build/`, so `clean` leaves it intact.
- The local cache directory must be in `.gitignore` and have its disk usage managed per policy.
- Never share that directory with task-generated outputs.

Equivalent Kotlin DSL:

```kotlin
buildCache {
    local {
        isEnabled = true
        directory = file("local-build-cache")
    }
}
```

**Note:** if policies already come from other settings or init scripts, verify the effective configuration. Never scatter multiple uncontrolled `buildCache {}` blocks assuming the newest one wins.

### Remote caches should not grant push rights to every PR

In CI using a remote build cache, a sensible pattern is:

- Trusted main-branch CI **is allowed to push** verified outputs.
- Untrusted PRs or forked sources **only read** or disable caching, never pushing into shared trusted namespaces.
- The cache server enforces authentication, retention/quotas, auditing, and server-side deletion policies.
- Never cache outputs containing secrets, machine-specific absolute paths, or non-reproducible data.
- Never treat a cache hit as proof that the exact source/build was freshly tested.

Deleting local User Home does not delete remote entries. To investigate a suspect cached output, **temporarily disable remote/local caching on a verification build**, compare results, and only then purge specific keys/namespaces using server admin tools.

## 13. "Wanting to re-run a task" does not require `clean`

You usually have three distinct goals:

1. **Delete build outputs**: `./gradlew clean`.
2. **Force task execution**: `./gradlew test --rerun-tasks`.
3. **Skip loading outputs from build cache**: `./gradlew test --no-build-cache`.

These can be combined:

```bash
./gradlew test --rerun-tasks --no-build-cache --console=plain
```

This helps debug task execution bugs without touching global caches. If an app needs a clean JAR, you can run `./gradlew clean build --no-build-cache`, though it regenerates many outputs and takes longer.

**Never use `--rerun-tasks` as a cron job to "clean cache."** It forces tasks to re-run without freeing disk space or clearing the dependency cache.

### Temporarily disabling configuration cache for comparison

```bash
./gradlew help --no-configuration-cache
./gradlew help --configuration-cache
```

This separates configuration cache errors from normal build logic errors without deleting `.gradle` up front.

## 14. "Dependencies not updating" does not necessarily require deleting caches either

Try in escalating order:

1. Check resolved modules: `./gradlew dependencies --configuration runtimeClasspath`.
2. For conflicts, run `dependencyInsight` on the relevant configuration/dependency.
3. Check pinned versions, dependency constraints, lockfiles, and repository priority.
4. Run `--refresh-dependencies` once if stale metadata is suspected.
5. Verify changing modules/`SNAPSHOT`s are declared properly.
6. If offline work is needed, ensure artifacts remain cached; never wipe caches and then go offline.
7. Only with clear evidence of cache corruption should you perform targeted cleanup after stopping active processes.

`--offline` instructs Gradle **not to hit the network to resolve dependencies**; if required artifacts are missing from the local cache, the build fails. Use it to verify offline readiness, not to "clean caches."

### CLI command table: actual effects

| Command / flag | What does it do? | Does it delete disk caches? |
| --- | --- | --- |
| `./gradlew clean` | Deletes configured build outputs of `clean` tasks | Does not delete User Home caches |
| `--build-cache` | Enables task output caching | No |
| `--no-build-cache` | Disables build cache for the invocation | No |
| `--configuration-cache` | Enables configuration cache reuse | No |
| `--no-configuration-cache` | Disables configuration cache reuse for the invocation | No |
| `--refresh-dependencies` | Rechecks dependency resolution/metadata | Not a cache-wiping command |
| `--offline` | Forbids network access for dependency resolution | No |
| `--rerun-tasks` | Forces task actions to execute, skipping up-to-date checks | No |
| `./gradlew --stop` | Stops daemon(s) for that Gradle version | No |
| Deleting targeted project `.gradle/configuration-cache` | Discards that project's configuration cache | Yes, without touching global deps/build cache |

There is no universal built-in `./gradlew cleanCache` command meaning "delete all Gradle caches." A plugin might define a task with that name, yet its behavior depends on the plugin rather than Gradle defaults.

## 15. Diagnostic runbook: from least destructive to more invasive

### Case A — Stale compile outputs or errors from generated classes

1. Inspect the project's actual tasks and build directory.
2. Run the specific task with `--rerun-tasks --no-build-cache`.
3. If needed, run `./gradlew :module:clean :module:build`.
4. Do not delete `~/.gradle/caches/modules-2` when the bug is a generated class inside `module/build/`.

### Case B — Wrong external dependency artifact

1. Run `dependencies` and `dependencyInsight`.
2. Verify repository order, version constraints, and lockfiles.
3. Run `--refresh-dependencies`.
4. Verify the artifact still exists in the source repository.
5. Avoid deleting the dependency cache on offline CI machines without a re-download plan.

### Case C — Configuration cache fails after build script changes

1. Run with `--no-configuration-cache` to compare.
2. Read the configuration cache report.
3. Fix plugins/task actions using unsupported `Project` accesses.
4. Only with evidence of corrupted state should you touch **project-local `.gradle/configuration-cache`**, after stopping Gradle processes/IDE imports.

### Case D — Disk full due to Gradle User Home

1. Identify the **exact Gradle User Home** in use.
2. Audit disk usage by category instead of guessing.
3. Check default retention and your Gradle version's policies.
4. If cleanup has not run, consider appropriate init script/mode settings.
5. Weigh the cost of re-downloading dependencies/Wrapper distributions.
6. Delete only targeted stale cache directories when no builds are active.
7. Preserve sources/configs/credentials and artifacts required for offline/CI builds.

### Case E — Slow CI due to cache misses

1. Distinguish **task output cache misses** from **dependency download misses**.
2. Check toolchain/Gradle versions, task inputs, and path normalization.
3. Check cache server connectivity and read/push permissions.
4. Check cache key retention; premature eviction can slow CI down.
5. Never raise retention indefinitely under tight disk quotas; measure actual hit rates and sizes.

## 16. Non-destructive disk usage checks

These commands are **read-only** and delete nothing. From the project root on Linux/macOS:

```bash
pwd
./gradlew --version
du -sh build .gradle 2>/dev/null
du -sh "$HOME/.gradle/caches" "$HOME/.gradle/wrapper/dists" 2>/dev/null
df -h .
```

If `GRADLE_USER_HOME` is set, checking `"$HOME/.gradle"` **may not reflect where Gradle actually stores data**. Verify environment variables or Gradle invocation flags before inspecting paths. `du` can take a while across hundreds of thousands of files; avoid running it repeatedly inside short CI jobs.

In PowerShell, inspect the current directory and user home variables:

```powershell
Get-Location
$env:GRADLE_USER_HOME
$env:USERPROFILE
.\gradlew.bat --version
```

Measure each verified directory with:

```powershell
Get-ChildItem -LiteralPath '.gradle' -Recurse -File |
    Measure-Object -Property Length -Sum
```

This **only measures** byte counts of enumerated files, can take time, and does not automatically convert to GB. If a directory does not exist, PowerShell reports an error; do not treat that missing-path error as proof of cache trouble.

### Distinguishing a large cache from a corrupted cache

A multi-GB `modules-2` folder is normal when multiple Java/Android projects share thousands of artifacts. **Large size does not prove corruption**. Conversely, a tiny output file with a missing hidden input can still break builds.

Cleanup decisions should be driven by **disk pressure, last access, cache hit rates, offline needs, and correctness issues** rather than arbitrary size thresholds.

## 17. If manual deletion is unavoidable: target precisely

Safe sequence:

1. **Identify the exact target**: build outputs, configuration cache, task cache, dependency artifacts, or Wrapper distributions.
2. **Identify the exact scope**: one project, one version, a specific Gradle User Home, or a remote server.
3. **Stop active Gradle builds/IDE syncs** before touching shared caches.
4. Run `./gradlew --stop` for the corresponding Gradle version when needed; remember this does not automatically stop daemons of other versions.
5. **Inspect the absolute path** and verify it sits inside the expected workspace/User Home.
6. **Never delete scripts/credentials/Wrapper source files**; back up configs if recovery might touch them.
7. If CI/offline builds need artifacts, verify repository/network/cache restoration plans.
8. Prefer deleting **a single justified cache subtree** and re-running the build rather than wiping the entire Gradle User Home.
9. Log actions so cleanup consequences remain distinguishable from the original bug.

### Targeted configuration-cache reset (only when truly needed)

**Destructive cache command**—run only from a **verified project root** when no Gradle process is using it:

Linux/macOS:

```bash
pwd
# After verifying the project root and no active builds:
rm -rf -- .gradle/configuration-cache
```

Windows PowerShell:

```powershell
Get-Location
# After verifying the project root and no active builds:
Remove-Item -LiteralPath '.gradle\configuration-cache' -Recurse -Force
```

This example is **deliberately scoped to the project-local configuration cache**, not advice for indiscriminate deletion. It forces Gradle to reconfigure on the next run; it will not fix plugin incompatibilities or logic bugs in the build.

**Never turn this into** `rm -rf ~/.gradle` or wipe every `.gradle` without knowing contents and scope. On machines with multiple repositories, Gradle User Home also holds caches for unrelated projects.

### Why is there no "one-command wipe everything"?

No single set of folders fits every Gradle version, every CI runner, and every user. Commands like `rm -rf "$GRADLE_USER_HOME"` can delete `gradle.properties`/credentials/init scripts, wipe download caches/offline data, race with active daemons, and inflict heavy network/time costs on subsequent builds. A solid runbook targets **the right layer and the right incident**.

## 18. File locking, multi-process access, and concurrent CI

The Gradle dependency cache uses **file-based locking** to coordinate compatible processes. However, Gradle documentation notes that concurrent access requires processes to communicate via supported mechanisms; sharing a single cache volume across isolated containers may not guarantee this.

**Never delete caches while Gradle is using them**, even with scripts that "only delete old files":

- Can hit files Gradle is currently downloading, writing, or snapshotting.
- Can corrupt cache metadata/locks.
- Causes flaky task failures that are very hard to reproduce.
- Multiple CI workers sharing a volume can slow each other down or fail.
- One process deleting while another creates new entries can render retention policies meaningless.

Better CI practices:

- Use CI cache actions/volumes with clear ownership and concurrency policies.
- Avoid sharing a writable Gradle User Home across containers lacking Gradle-supported synchronization.
- When shared caching is needed, consider read-only dependency cache seeding per Gradle guidance or a remote build cache with proper server protocols.
- For remote build caches, enforce push/read controls and retention on the server.
- Never run manual cleanup while jobs sharing a volume are active.

## 19. CI policies: ephemeral vs. persistent runners differ

### Ephemeral runners

Runners destroyed after each job:

- Local caches disappear as soon as the runner terminates.
- Optimization usually relies on **restoring caches via a CI cache service** or a remote build cache.
- Running `clean` at the start of every job often brings zero benefit because a fresh checkout already has no build outputs.
- `Cleanup.DISABLED` makes sense **only when the entire User Home is truly ephemeral** and never persisted/shared across jobs.
- If a CI action restores `~/.gradle` from a tarball, clarify whether cache lifecycle is managed by CI or Gradle; an "ephemeral folder" inside a container may actually be persisted across runs by the CI cache service.

### Persistent runners

Long-lived build agent machines:

- A shared `GRADLE_USER_HOME` reduces dependency downloads.
- Automatic cache retention is usually valuable; never leave it disabled indefinitely with finite disk quotas.
- Use an init script with retention tuned to disk size and build throughput.
- Do not wipe User Home every night if every morning re-downloads gigabytes of artifacts.
- Monitor logs, quotas, cleanup metrics, and available disk space.
- On runners executing multiple Gradle versions, review cleanup compatibility caveats.

### CI with a remote cache

- Each runner's local cache can be small or ephemeral.
- The remote cache stores outputs for reuse across many jobs.
- Server retention/quotas/eviction are **independent** of local User Home cleanup.
- Running `clean` in a job does not force remote cache misses.
- Untrusted PRs need strict push policies to avoid polluting shared caches.
- Secrets do not belong in task output caches, even with an authenticated remote server.

## 20. Do not confuse `clean` with a "reproducible build"

A "clean" build and a "reproducible" build are not the same thing.

- **Clean build**: workspace build outputs are deleted and tasks run/regenerate or restore outputs.
- **Reproducible build**: identical inputs/toolchains produce consistent outputs in content, metadata, and bytes when properly configured.
- **Build cache reuse**: Gradle retrieves prior outputs matching a cache key; it relies on accurate task input/output modeling.
- **Hermetic/offline build**: independent of network state or uncontrolled external tools.
- **Dependency verification/locking**: controls artifacts and versions, not just cleaning caches.

You can run:

```bash
./gradlew clean build --no-build-cache
```

to remove task output build cache effects, yet if the project has external dependencies, Gradle can still **use previously downloaded dependency artifacts** and Gradle User Home script caches. Therefore, that command is not equivalent to a hermetic build in a brand-new sandbox.

To compare binary artifact bytes across builds, control Java toolchains, archive entry ordering/timestamps, environment, generated-source non-determinism, dependency versions, and task configuration. No single `clean` command guarantees all of that.

## 21. When should you use a separate Gradle User Home?

A dedicated User Home can be helpful when:

- Investigating cache corruption occurring on a single machine.
- Isolating from other projects' caches.
- Testing new retention/cleanup policies.
- Running CI with isolated permissions/quotas.
- Comparing build behavior in a "cold" cache environment.

You can point `GRADLE_USER_HOME` to a dedicated, controlled directory (potentially outside the source tree) and run the Wrapper. **Ensure this is a temporary experimental home**, not your real User Home holding credentials.

Keep in mind:

- The Wrapper may need to re-download the distribution.
- External dependencies/plugins may need to re-resolve.
- Auto-provisioned JDKs may need to be re-fetched.
- First builds can be slower without any source code bug.
- In CI, isolate cold-home experiments so they do not disrupt jobs using shared caches.

A clean Gradle User Home serves its purpose when **investigating** cache behavior. Never make cold builds your daily default without a clear correctness or security requirement.

## 22. Differences between Gradle caches and IDE caches

IntelliJ IDEA, Eclipse Buildship, and Android Studio maintain their own **IDE indexes, compiler daemons/caches, and workspace models**. An IDE import error is not necessarily Gradle cache corruption.

Common symptoms:

- Terminal `./gradlew build` succeeds while the IDE editor flags unresolved dependencies.
- Stale IDE sync after editing build scripts.
- IDE Java language level mismatches the toolchain.
- Separate IDE caches consume heavy disk space even after Gradle `clean` runs.

Workflow:

1. Run the Gradle Wrapper in a terminal to verify the real build.
2. Reload/Sync the Gradle project inside the IDE.
3. Compare Gradle JVM, Java toolchain, plugin versions, and dependencies.
4. If the IDE model/index is genuinely corrupted, use **the IDE's** invalidate/reimport action per IDE docs.
5. Never delete the global Gradle dependency cache as step one for an IDE-only display problem.

`clean` does not delete IntelliJ/Eclipse indexes; Gradle cache cleanup does not manage arbitrary IDE data either.

## 23. Anti-patterns in cache cleanup policies

| Anti-pattern | Harm | Alternative |
| --- | --- | --- |
| `rm -rf ~/.gradle` whenever a build fails | Loses caches, init scripts, user settings, downloads, credentials | Diagnose the right layer; targeted remediation. |
| `clean` before every `test` | Wastes compile time, loses `UP-TO-DATE` benefits | Clean only when baseline or stale outputs require it. |
| Deleting `modules-2` when `compileJava` has stale outputs | Targets wrong layer, forces dependency re-downloads | `:module:clean` or rerun the relevant task. |
| Deleting all of User Home on configuration cache errors | Destroys unrelated shared caches | Try `--no-configuration-cache` and targeted project cache if needed. |
| `--refresh-dependencies` on every build | Increases requests and network reliance | Use only when metadata/deps are stale. |
| `--rerun-tasks` to free disk space | Re-runs tasks without freeing disk space | Use properly scoped retention/disk policies. |
| `Cleanup.ALWAYS` with ultra-short retention on every job | Heavy overhead, lower cache hit rate | Tune based on workloads and metrics. |
| Disabling cleanup forever on persistent runners | Unbounded User Home growth | Enable `DEFAULT` with suitable retention. |
| Deleting `wrapper/dists` in offline CI | Leaves no Gradle distribution to run | Retain distribution or preload trusted artifacts. |
| Sharing writable cache across isolated containers | Unsupported locking/concurrency | Isolation, CI cache service, or remote cache. |
| Caching task outputs containing tokens/credentials | Secrets leak into local/remote caches | Never cache secrets; redesign outputs properly. |
| Granting remote cache push to all fork PRs | Cache poisoning/corruption risk | Only trusted CI pushes to trusted namespaces. |
| Relying on fixed cache format directory names | Gradle versions change layouts | Rely on docs/APIs and inspect actual directories. |
| Deleting caches while IDE/daemon is building | Race conditions/locking errors | Stop processes and coordinate CI maintenance. |
| Confusing `GRADLE_HOME` with `GRADLE_USER_HOME` | Deletes installation or inspects wrong path | Verify exact env vars and scopes. |
| Using `clean` to guarantee hermeticity | Dependencies/caches/env still influence builds | Pin deps/toolchains, use verification, isolated tests. |
| Setting retention purely by file age | Evicts active entries prematurely | Rely on Gradle's usage-based automatic cleanup. |

## 24. Quick decision workflow by symptom

### Symptom 1: "Ran clean yet still seeing FROM-CACHE"

This is **usually expected**. Check `--build-cache`/`org.gradle.caching` and task cacheability. If you need to force genuine recompilation, run the task with `--rerun-tasks --no-build-cache`.

### Symptom 2: "Deleted build/ yet Gradle still loads dependencies from cache"

Correct. Dependency artifacts reside in User Home, not under the build directory. To check for newer versions, use `--refresh-dependencies` rather than deleting everything.

### Symptom 3: "Running offline fails with missing dependency"

If required artifacts are not yet in the dependency cache, `--offline` fails. Do not delete caches; warm dependencies while online or provide a controlled repository mirror/offline artifact source.

### Symptom 4: "Gradle is using stale configuration"

Use `--no-configuration-cache` to compare and read the report. Deleting the project-local configuration cache is a targeted measure only when state is corrupted, not a fix for plugin API misuse.

### Symptom 5: "Runner disk is full; deleting build/ barely freed space"

Large usage may lie in User Home dependencies/transforms/Wrapper distributions or another remote/cache volume. Measure each category; enforce retention via a User Home init script instead of deleting blindly.

### Symptom 6: "Fresh CI restored cache and now fails only on that runner"

Inspect cache snapshot provenance, Gradle/Java/OS versions, concurrency, and restore scope. Compare against a runner with an isolated User Home before assuming source code or all caches are broken.

### Symptom 7: "After upgrading Gradle, there are two transforms-X folders"

Cache format versions can differ; Gradle keeps older formats and cleans them per inactivity policy. Two folders existing do not prove Gradle downloaded or compiled wrongly.

## 25. A sample policy for a Java project team

This is an **operational decision template**, not a one-size-fits-all default.

**Developer machines:**

- Keep default Gradle User Home with automatic `DEFAULT` cleanup.
- Avoid running `clean` before every build.
- Use `--refresh-dependencies` only with evidence of stale dependency metadata.
- Use `--rerun-tasks --no-build-cache` only when investigating task execution.
- If using a remote cache, restrict permissions and never cache secrets.
- Never clean caches while IDE/Gradle is running.

**Persistent CI agents:**

- Monitor size, disk utilization, and cache hit/miss rates.
- Configure retention via a User Home init script.
- Never share writable caches across isolated containers lacking lock support.
- Retain downloaded artifacts long enough when builds rely on slow networks.
- Ensure cleanup does not race with active jobs.
- Use a remote cache with separate quotas/expiry if appropriate.

**Ephemeral CI agents:**

- Use a clean workspace per job **without** wiping shared cache services.
- Scope User Home/caches to match the runner lifecycle.
- Never set `DISABLED` on caches that are actually persisted/shared without external retention.
- Restore caches keyed by Gradle/version/platform policy.
- Never let untrusted CI jobs push to trusted remote caches.

**Release/verification builds:**

- Pin Wrapper, toolchain, and dependency versions.
- Enable locking/verification when supply-chain security requires it.
- Compare artifact outputs rather than relying solely on "clean succeeded."
- When cold-cache testing is needed, use an isolated temporary Gradle User Home disposable after the experiment.
- Document whenever task output caching is disabled and why.

## 26. Self-check exercises and answers

**Question 1.** Does `./gradlew clean` delete `~/.gradle/caches/modules-2`?

**Answer:** No. It deletes build outputs for the corresponding project tasks; downloaded dependencies stay in User Home with their own cleanup.

**Question 2.** Why can `compileJava` still report `FROM-CACHE` after `clean`?

**Answer:** Outputs in `build/` are gone, yet the task output build cache still holds an entry for identical inputs/implementation, so Gradle restores class files.

**Question 3.** Where does `.gradle/configuration-cache` usually live?

**Answer:** Inside the root project, neither inside `build/` nor inside the local task output build cache in User Home.

**Question 4.** Does `org.gradle.caching=true` make Gradle automatically delete old dependencies?

**Answer:** No. It enables the task output build cache, separate from dependency cache cleanup.

**Question 5.** Does `--no-build-cache` delete old entries?

**Answer:** No. It only disables using the build cache for that invocation.

**Question 6.** Which command should you try when dependency metadata may be stale?

**Answer:** `./gradlew build --refresh-dependencies`, after checking repositories/versions/resolution.

**Question 7.** Does `--refresh-dependencies` re-download every JAR regardless of checksums?

**Answer:** Not necessarily. Gradle rechecks metadata/artifacts and can reuse files whose checksums did not change.

**Question 8.** Can `--offline` work when a required dependency has never been cached?

**Answer:** Usually no. If required cached modules/artifacts are missing, dependency resolution will fail.

**Question 9.** Is `--rerun-tasks` equivalent to deleting `build/`?

**Answer:** No. It forces task execution without deleting all previously generated outputs.

**Question 10.** Which flag enables the configuration cache?

**Answer:** `--configuration-cache`, or `org.gradle.configuration-cache=true` per policy. Disabling an invocation with `--no-configuration-cache` does not delete saved entries.

**Question 11.** What is the default retention for downloaded resources per current docs?

**Answer:** About **30 days unused**.

**Question 12.** What is the default retention for created resources and local build cache entries?

**Answer:** Usually **7 days unused**.

**Question 13.** What is the default retention for released wrapper caches and snapshot wrappers?

**Answer:** Released **30 days**, snapshot **7 days**.

**Question 14.** What is the default daemon logs retention?

**Answer:** **14 days** per current docs.

**Question 15.** Does cache cleanup run by default after every `clean`, or on a schedule?

**Answer:** Periodically, typically at most once every 24 hours depending on daemon/build sessions, not tied 1:1 to `clean`.

**Question 16.** Where should a file tuning Gradle User Home cache retention be placed?

**Answer:** `GRADLE_USER_HOME/init.d/cache-settings.init.gradle` or its `.gradle.kts` equivalent, using an API compatible with your Gradle version.

**Question 17.** Does `Cleanup.ALWAYS` mean deleting all cache entries at the end of every build?

**Answer:** No. It runs the cleanup pass according to retention rules every build session, rather than wiping recently used entries unconditionally.

**Question 18.** Why can `Cleanup.DISABLED` suit ephemeral CI yet be dangerous on persistent runners?

**Answer:** Ephemeral User Homes are destroyed with the runner lifecycle; persistent homes grow unbounded without alternative cleanup.

**Question 19.** Does `clean` wipe a remote build cache server?

**Answer:** No. Cache servers manage their own retention/eviction/admin APIs.

**Question 20.** Should remote cache push access be granted to every forked PR?

**Answer:** Not by default; untrusted inputs risk cache poisoning, so use read-only/isolated policies.

**Question 21.** If `.gradle/configuration-cache` is corrupted, must you delete all of `~/.gradle`?

**Answer:** No. Verify the error, disable the cache to compare, and touch only the targeted project-local cache when truly necessary.

**Question 22.** Does `clean` delete `manual-classes` from the lab's standalone `javac` command?

**Answer:** No. `manual-classes` was created outside the Gradle build directory and is managed by whoever ran the command.

**Question 23.** What is the stdout of the Java 17 program in the lab?

**Answer:**

```text
Hello, Gradle!
Cache lab: Java 17
```

**Question 24.** What conditions prevent a cacheable compile task from reporting `FROM-CACHE` even when caching is enabled?

**Answer:** Missing/expired cache entry, different inputs/toolchain/implementation, task not cacheable, or cache configuration/permissions disallowing reuse.

**Question 25.** When a build fails unexpectedly, should deleting all of `~/.gradle` be the first move?

**Answer:** No. Diagnose the right layer via task logs, dependency resolution, and caches/paths/versions, then apply the least destructive fix.

**Question 26.** Why should caches never be deleted while a Gradle daemon or CI job is running?

**Answer:** It can cause race conditions, locking errors, and corruption, deleting entries mid-read/write and triggering flaky failures.

**Question 27.** How do `GRADLE_USER_HOME` and `GRADLE_HOME` differ?

**Answer:** User Home holds user-level Gradle settings/caches/logs; Gradle Home is typically the Gradle installation directory. Never delete the wrong one.

**Question 28.** How do you check whether a `clean` task exists in a subproject?

**Answer:** `./gradlew :subproject:tasks --all` or Gradle task discovery; never assume every project has a `clean` task.

**Question 29.** To force the compiler to re-run without wiping disk caches, which command fits?

**Answer:** `./gradlew compileJava --rerun-tasks --no-build-cache` for projects with a `JavaCompile` task.

**Question 30.** One-sentence rule on cleaning Gradle caches?

**Answer:** **Clean only the right data category and scope according to usage policies, never equating cleaning build outputs with wiping caches.**

## 27. Official Gradle documentation

- [Gradle — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): User Home/project folder map, project-local/shared caches, auto cleanup defaults, retention init scripts, and cleanup modes.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): local/remote build cache, `org.gradle.caching`, cacheability, output reuse, and configuration.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): `modules-2`, `--offline`, `--refresh-dependencies`, dynamic/changing versions, and cache locks.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--build-cache`, `--no-build-cache`, `--configuration-cache`, `--rerun-tasks`, `--offline`.
- [Gradle — Gradle Command Line](https://docs.gradle.org/current/userguide/gradle_command_line.html): `clean` and lifecycle tasks.
- [Gradle — Best Practices for Performance](https://docs.gradle.org/current/userguide/best_practices_performance.html): enabling build cache and avoiding configuration/encoding pitfalls causing misses.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): purpose, storage, invalidation, and troubleshooting.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs, up-to-date snapshots, and work avoidance.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): `--stop`, daemon lifecycle/log cleanup, and JVM.
- [Gradle — The Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): Wrapper distribution vs. tracked wrapper sources.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java 17 compiler/launcher.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): multi-build scope and cache/build boundaries.
- [Gradle — Build Cache Performance](https://docs.gradle.org/current/userguide/build_cache_performance.html): evaluating cache hits/misses and controlled clean/rebuild testing.

**Key takeaways:** `./gradlew clean` deletes **build outputs** of the corresponding project tasks; it does not "reset" the dependency cache, configuration cache, local/remote task output caches, or Gradle Wrapper distributions. Gradle features **automatic cache cleanup by category and inactivity duration**, customizable via **Gradle User Home init scripts** since Gradle 8.0+. When errors occur, choose `--rerun-tasks`, `--refresh-dependencies`, `--no-build-cache`, `--no-configuration-cache`, or targeted cleanup on the **right layer** instead of deleting all of `~/.gradle`. In CI, balance disk usage, cold-build cost, security, and cache correctness; with Java 17, verify via the Wrapper, outputs, and task outcomes rather than trusting a "clean successful" message alone.
