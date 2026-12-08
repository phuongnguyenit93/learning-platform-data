# Avoiding `clean` or Wiping All Caches as the Default Fix in Gradle

## 1. The Problem: Why Is "Clear the Cache and It Works" Usually a Misdiagnosis?

A Gradle error just appeared in IntelliJ IDEA or the terminal. A learner's reflex might be to run:

~~~bash
./gradlew clean build
~~~

or delete `build/`, `.gradle/`, or even all of `~/.gradle`. Afterward the build passes, yet nobody can explain why. This approach **is not an engineering fix** if the real bug is a custom task missing an input declaration, a wrong Gradle JVM, missing repository permissions, a stale IDE model, or a plugin reading untracked state.

Under **IDE and Diagnostics** for **Gradle Build Tool**, the topic is **"Avoiding `clean` or wiping all caches as the default fix"**. The goal is not to ban `clean`; the goal is to use it **at the right time, with the right scope, and with a testable hypothesis**.

Harmful effects of habitually deleting everything:

- **Destroys evidence:** error output files, task history, Configuration Cache problems reports, logs, and comparable outputs vanish.
- **Wastes time:** wiping outputs forces compilers/tests to re-run or restore; wiping the dependency cache forces re-downloading JARs, plugins, and metadata.
- **Masks input-tracking bugs:** a task writing stale output because it forgot `@InputFile` may pass right after `clean` yet break again on the very next incremental build.
- **Does not fix root causes:** `clean` cannot make a nonexistent Java class valid, fix a repository `403`, or repair a broken TLS certificate.
- **Introduces new failures:** deleting Wrapper distributions and caches leaves offline environments missing dependencies and hurts CI/developer reproducibility.
- **Increases security risk:** `GRADLE_USER_HOME` can contain init scripts, daemon logs, metadata, and sensitive user settings; blanket deletion can impact multiple projects.
- **Conflates IDE with Gradle:** an editor showing red due to SDK/index/sync issues differs from `compileJava` genuinely failing.

**Principle:** *Reproduce → classify → gather evidence → toggle/force a single mechanism to test → fix the root cause → re-verify incremental behavior*. `clean` or targeted invalidation is only a step taken after knowing which question it answers.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish build outputs, project-local Gradle state, dependency cache, Build Cache, Configuration Cache, Gradle Wrapper, Daemon, and IDE indexes.
2. Read `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`, and `FAILED` accurately.
3. Use `--info`, `--stacktrace`, `--rerun-tasks`, `--no-build-cache`, `--no-configuration-cache`, `--refresh-dependencies`, `--offline`, and `--stop` to test specific hypotheses.
4. Distinguish a dependency resolution failure from stale task outputs or a broken IDE project import.
5. Understand why `clean build --build-cache` can still pull outputs from the Build Cache.
6. Write tasks with explicit inputs/outputs and test input changes **without running `clean`**.
7. Run a complete Java 17 + Gradle Groovy DSL + JUnit Jupiter example, including `javac`, `java`, and exact stdout.
8. Design a targeted recovery runbook that leaves unrelated caches untouched.
9. Know when a clean build in a trusted environment is required for reproducibility or release artifacts.
10. Use Gradle TestKit and CI to catch incremental bugs instead of telling everyone to wipe caches.

## 2. Before Deleting, Know Where Gradle Stores Data

Many separate mechanisms are casually called "cache", yet they serve completely different purposes.

| Component | Typical Location | Purpose | What Happens If Deleted |
| --- | --- | --- | --- |
| Build outputs | `<project>/build/` in root/subprojects | Classes, JARs, test reports, generated resources | Outputs lost; tasks re-run or restore from Build Cache |
| Project-local Gradle state | `<root>/.gradle/` | Configuration Cache, execution history, VFS/bookkeeping per version | Loses some incremental/config state |
| Configuration Cache | `<root>/.gradle/configuration-cache/` | Configured task graph and state | Reconfigures next time; does not delete dependencies |
| Dependency cache | `<GRADLE_USER_HOME>/caches/modules-2/` | JARs, POMs, dependency metadata/repository resolution | Re-downloads/re-resolves; `--offline` may fail |
| Local Build Cache | Typically `<GRADLE_USER_HOME>/caches/build-cache-1/` | Task output cache entries | Cache miss; task must run or fetch remote |
| Artifact transform cache | Transform directories in Gradle User Home | Cached transformed artifacts | Recomputes transforms |
| Wrapper distributions | `<GRADLE_USER_HOME>/wrapper/dists/` | Downloaded Gradle distributions | Wrapper may have to re-download distribution |
| Gradle Daemon | Process + logs in `<GRADLE_USER_HOME>/daemon/<version>/` | JVM build engine, diagnostic logs | Stopping/deleting can lose state/logs |
| IDE indexes/model | IDE user data, project metadata | Code indexes, classpath/source roots/import model | Affects IDE only; not the Gradle Build Cache |
| Remote Build Cache | Organization-managed server | Task outputs shared across machines | Not deleted by local `clean` |
| Published Maven repository | Artifact registry | Released JAR/POM | Not a Gradle build cache |

Default `GRADLE_USER_HOME` is typically `~/.gradle` on Linux/macOS and the corresponding path in the user home on Windows. It **can be customized** via environment or CLI, especially in CI. Never guess paths and run bulk deletions.

### 2.1. What Does `clean` Delete?

When Java/Application/Base plugins provide a `clean` task, it is usually a `Delete` task removing the **defined build directory** of that project.

~~~bash
./gradlew clean
~~~

does **not** automatically delete:

- `GRADLE_USER_HOME` or dependency metadata/artifacts.
- Local or remote Build Cache entries.
- The Gradle Wrapper distribution.
- IDE indexes.
- All daemon logs.
- Files written outside locations managed by `clean`.

In a multi-project build, scope depends on task selection. When you only need to clean outputs of `:app` (if that task exists), run:

~~~bash
./gradlew :app:clean
~~~

**Not identical:** `clean` removes workspace outputs, yet `./gradlew clean assemble --build-cache` can still report `FROM-CACHE` for `compileJava`. That means outputs were restored from the Build Cache rather than the compiler action actually re-running.

### 2.2. Deleting Project `.gradle` Is Not Deleting `~/.gradle`

Project-local `.gradle/configuration-cache` stores configuration state for that specific build. Gradle User Home contains repository resolution caches, Build Cache entries, wrapper dists, daemon logs, and user configuration.

If you suspect **a corrupt Configuration Cache entry**, deleting the entire Gradle User Home changes countless unrelated things. On Maven `401`, deleting `modules-2` will not fix server credentials either. Know which layer failed.

### 2.3. Do Not Delete Before Gathering Evidence

Before altering file state:

1. Record the exact Gradle command and verbatim error.
2. Record `./gradlew --version` and the build task path.
3. Save `--stacktrace`/`--info` logs or the Configuration Cache HTML problems report.
4. Record Java toolchain, Gradle JVM, OS, plugin versions, and commit.
5. Identify which path/cache entry shows abnormal evidence.
6. Check whether any Gradle/IDE process is still writing there.
7. Back up or plan rollback for the smallest directory to change.
8. State the expected outcome of the test beforehand.

**If you cannot explain "why deleting this path might help", do not delete it yet.**

## 3. Understanding Task Outcomes So Optimizations Aren't Mistaken for Errors

| Task Outcome | Gradle Meaning | Appropriate Action |
| --- | --- | --- |
| `UP-TO-DATE` | Inputs/outputs unchanged vs. local history | Normal if artifacts are valid |
| `FROM-CACHE` | Output restored from local/remote Build Cache | Check correctness and trust if suspect |
| `NO-SOURCE` | No matching source files | Inspect source sets if unexpected |
| `SKIPPED` | Task skipped by condition, e.g., `onlyIf` | Inspect conditions / test filters |
| `FAILED` | Error occurred inside task | Gather stacktrace / root cause |
| No label | Task action generally ran | Do not jump to performance conclusions |
| `BUILD SUCCESSFUL` | Invocation returned no error | Does not prove outputs are right if input tracking is incomplete |

Example:

~~~text
> Task :compileJava UP-TO-DATE
> Task :processResources NO-SOURCE
> Task :test UP-TO-DATE
BUILD SUCCESSFUL
~~~

shows no reason whatsoever to run `clean`. `UP-TO-DATE` is an essential optimization when task inputs and outputs are properly declared.

### 3.1. Different Caching Mechanisms

**Task up-to-date:** compares inputs/outputs and workspace execution history, typically skipping the action.

**Build Cache:** retrieves outputs of cacheable tasks by cache key from local or remote cache. `FROM-CACHE` does not mean outputs are automatically trusted.

**Configuration Cache:** stores the configured task graph to skip the configuration phase; tasks still compile/test when inputs change.

**Dependency cache:** stores downloaded dependencies/metadata for resolution. Does not determine whether a JUnit test passes.

For instance, a `Configuration Cache hit` and `:compileJava` re-executing can happen together when a source file changes; that is expected behavior. A `Could not resolve` dependency error is never fixed by blindly wiping the Configuration Cache.

### 3.2. A Passing Clean Build Can Still Hide a Task Bug

Suppose a task generates `build/generated/report.txt` from `templates/report.txt`, without declaring the template as an input:

~~~text
Template A -> task runs -> report A
Template B -> task UP-TO-DATE since declared inputs unchanged -> report A (wrong)
clean      -> output deleted -> task runs -> report B (temporarily right)
Template C -> task UP-TO-DATE again -> report B (wrong)
~~~

Simply telling the team to run `clean` whenever reports look stale leaves the task broken on every incremental build. The real fix is declaring `@InputFile`/`inputs.file` and task outputs.

## 4. Scoped Diagnostic Command Set

### 4.1. First Step: Reproduce the Smallest Task

If the error is in `:app:test`:

~~~bash
./gradlew :app:test --console=plain --stacktrace --info
~~~

If in `:core:compileJava`:

~~~bash
./gradlew :core:compileJava --stacktrace --info
~~~

`--console=plain` stabilizes logs; `--stacktrace` provides the exception chain; `--info` explains why tasks ran or hit cache. If there is only a single root project (like the demo in Section 10), use `./gradlew test` instead of `:app:test`.

**Do not run a full `clean build` to hunt a compiler error in one known task** unless you have a specific reason.

### 4.2. Flags and Their Exact Purposes

| Command/Flag | What to Inspect | What It Does Not Solve |
| --- | --- | --- |
| `./gradlew --version` | Wrapper Gradle/JVM version | Does not fix JDK automatically |
| `--stacktrace` | Where Java/Gradle exception originates | Does not alter caches |
| `--info` | Why tasks ran, dependency/cache details | Does not delete outputs |
| `--warning-mode all` | Deprecations affecting plugins | Does not fix API usage |
| `--debug` | Deep logs when genuinely needed | Very large; may expose sensitive data |
| `--rerun-tasks` | Forces selected tasks and prerequisites to execute | Does not wipe all outputs first |
| `--no-build-cache` | Disables Build Cache load/store for this invocation | Does not disable up-to-date checks |
| `--no-configuration-cache` | Temporarily avoids reusing Configuration Cache | Does not disable Build Cache |
| `--refresh-dependencies` | Revalidates dependency resolution/cache metadata | Does not force downloading every JAR |
| `--offline` | Uses only modules in dependency cache | Does not download missing artifacts |
| `--status` | Checks Gradle Daemon status | Does not delete data |
| `--stop` | Stops daemons of the active Gradle version | Does not fix broken code |
| `--dry-run` | Previews task plan without running actions | Does not run JUnit/compiler |
| `:app:clean` | Deletes `clean`-managed outputs of that module | Does not clear remote caches |
| `--no-daemon` | Avoids reusing long-lived daemon when possible | May still spawn single-use daemon |
| `--scan` | Timeline/build data via authorized service | Requires data-policy check |

Per Gradle Configuration Cache Adoption docs, `--rerun-tasks` bypasses up-to-date checks **and Build Cache restoration** for executed tasks; this exposes task actions hidden by `UP-TO-DATE`/`FROM-CACHE`. Do not confuse it with `clean`.

### 4.3. Change One Variable at a Time

A purposeful sequence when suspecting wrong outputs:

~~~bash
./gradlew :app:compileJava --info
./gradlew :app:compileJava --no-build-cache --info
./gradlew :app:compileJava --rerun-tasks --info
~~~

Comparing outcomes classifies the fault:
- `--no-build-cache` may still show `UP-TO-DATE`: local history rather than Build Cache.
- `--rerun-tasks` runs the compiler for real: lets you compare outputs.
- If output is still wrong on rerun, look at source/dependencies/toolchain/task implementation.
- If only cache restoration gave bad output, inspect task input tracking and cache producer/entry.

**Do not combine all flags at once on the first test**, or you lose the ability to tell which layer caused the difference.

### 4.4. Logs Can Contain Sensitive Data

`--debug` and certain build scans can print repository URLs, environment/config values, or internal paths. Redact credentials before sharing. Never upload build scans to external services unless policy allows.

---

## 5. Dependency Issues: Use Refresh, Never Delete `modules-2`

### 5.1. Symptoms and Common Causes

~~~text
Could not resolve all files for configuration
Could not find group:library:version
Received status code 401
Received status code 403
PKIX path building failed
Read timed out
Could not resolve plugin
~~~

Common causes are nonexistent GAV, wrong repository, credentials/permissions, TLS/truststore, proxy, network, dynamic/changing version metadata, or separate plugin repositories.

### 5.2. Inspecting the Dependency Graph

~~~bash
./gradlew :app:dependencies \
    --configuration runtimeClasspath
~~~

To see why a module/version was chosen:

~~~bash
./gradlew :app:dependencyInsight \
    --dependency guava \
    --configuration runtimeClasspath
~~~

`guava` is only an example name; replace it with your real module. On compilation failures, inspect `compileClasspath` instead of only `runtimeClasspath`. A dependency missing because it was declared `testImplementation` instead of `implementation` will not be fixed by wiping caches.

### 5.3. What Does `--refresh-dependencies` Do?

~~~bash
./gradlew :app:dependencies --refresh-dependencies
~~~

Gradle revalidates dependency resolution, module metadata, and artifacts against repositories. It can use HTTP HEAD/checksums to avoid re-downloading unchanged JARs; **it does not mean "force redownload everything"**. For dynamic versions or changing modules like `SNAPSHOT`s, it helps clear stale metadata after repository/publishing changes.

It does not fix:
- Wrong group/name/version.
- Repositories returning 401/403 due to missing permissions.
- Wrong TLS certificates or blocked proxy connections.
- Unpublished artifacts.
- Dependency locks pinning an unwanted version.

Do not pass `--refresh-dependencies` on every CI or IDE run. It adds network lookups and slows workflows without necessarily solving anything.

### 5.4. `--offline` Does Not Prove Cache Corruption

~~~bash
./gradlew :app:test --offline
~~~

Gradle uses only cached dependencies. If a module was never downloaded or the required version is absent from cache, the build fails by design. An offline failure does not mean "delete Gradle User Home"; on the contrary, wiping `modules-2` makes offline builds fail worse.

### 5.5. When Should You Touch an Artifact Cache Entry?

If there is concrete evidence that a specific JAR/ZIP/metadata file is corrupt (checksum/CRC mismatch or truncated download not self-healed by Gradle):

1. Identify the exact GAV, repository, and artifact.
2. Gather logs and checksum evidence.
3. Verify the trusted repository still serves the artifact.
4. Stop writer processes.
5. Invalidate **only that verified entry/path** if Gradle cannot revalidate itself.
6. Re-run the minimal task and verify checksum/contents.

Never wipe all of `~/.gradle/caches/modules-2` just for a `403` or nonexistent module.

---

## 6. Stale Generated Output: Fix the Task Input/Output Model

### 6.1. An Anti-Pattern Masked by `clean`

~~~groovy
// WRONG SNIPPET: for recognizing the bug only, do not use in real builds.
tasks.register('badReport') {
    outputs.file(layout.buildDirectory.file('report.txt'))

    doLast {
        def text = new File('templates/input.txt').getText('UTF-8')
        def region = System.getenv('REPORT_REGION') ?: 'local'
        def output = layout.buildDirectory.file('report.txt').get().asFile
        output.parentFile.mkdirs()
        output.setText(text + region, 'UTF-8')
    }
}
~~~

This snippet is wrong because the task action reads a file and environment variable affecting output without declaring `@InputFile`/`@Input`; the closure also risks capturing Gradle `Project`/script state at execution time, breaking Configuration Cache compatibility. Gradle knows only the output, not everything that alters it.

`clean` deletes the output and makes the task re-run, yet **the missing input declaration bug remains**.

### 6.2. Proper Design Using a Typed Gradle Task

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

abstract class RenderReportTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getTemplateFile()

    @Input
    abstract Property<String> getRegion()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void render() {
        def input = templateFile.get().asFile.toPath()
        def output = reportFile.get().asFile.toPath()

        String contents = Files.readString(input, StandardCharsets.UTF_8)
        String result = contents + region.get() + '\n'

        Files.createDirectories(output.parent)
        Files.writeString(output, result, StandardCharsets.UTF_8)
    }
}

tasks.register('renderReport', RenderReportTask) {
    templateFile.set(
        layout.projectDirectory.file('templates/input.txt')
    )
    region.set(
        providers.environmentVariable('REPORT_REGION')
            .orElse('local')
    )
    reportFile.set(
        layout.buildDirectory.file('reports/report.txt')
    )
}
~~~

**This is an illustrative custom task snippet** requiring `templates/input.txt` and placement in a Groovy Gradle plugin/build script with appropriate imports; it is not mandatory for the main Java demo in Section 10.

When the template file or `REPORT_REGION` changes, Gradle detects the updated input snapshot; the task action reads only typed inputs and writes the declared output, never accessing `project` from `@TaskAction`.

### 6.3. Do Not Slap `@CacheableTask` On Immediately

A custom task does not become Build Cache safe merely by having inputs and outputs. Add `@CacheableTask` only after verifying complete input/output modeling, deterministic outputs, proper path normalization/relocatability, and absence of side effects. A flawed input model causes cache hits to distribute wrong outputs across developers and CI.

### 6.4. Real Regression Tests Must Run Without `clean`

1. Run the task once → verify accurate output.
2. Re-run with unchanged inputs → typically `UP-TO-DATE`.
3. Modify the template file → output must update properly.
4. Change `REPORT_REGION` → output must update properly.
5. Run with `--rerun-tasks` → same inputs must produce identical output bytes.
6. Test Configuration Cache twice if the task/plugin intends to support it.
7. If sharing remote cache, test relocatability in a different workspace path.

If you run `clean` before every test, you fail to verify input-tracking regressions.

---

## 7. Configuration Cache: Read the Report Instead of Deleting State

### 7.1. Code Bugs, Not Cache File Bugs

Example Gradle error:

~~~text
1 problem was found storing the configuration cache
invocation of 'Task.project' at execution time is unsupported
~~~

Open the **Configuration Cache HTML problems report** linked in the console. Likely causes include a task action accessing `Project`, a closure capturing the build script, a non-serializable object, or a configuration input changing every run.

Try:

~~~bash
./gradlew :app:test --configuration-cache --stacktrace
./gradlew :app:test --no-configuration-cache --stacktrace
~~~

If it fails only with Configuration Cache enabled, investigate plugin/task code. `--no-configuration-cache` is only an **isolation check**, not a logic fix. If the build also enables Isolated Projects (which requires Configuration Cache), adjust Isolated Projects settings for the test rather than passing contradictory flags.

### 7.2. Configuration Cache Misses Are Not Automatically Errors

Gradle must reconfigure whenever build scripts, plugins, or tracked configuration inputs (files, env vars, system properties) change. A log like:

~~~text
Calculating task graph as configuration cache cannot be reused
because system property 'someDestination' has changed
~~~

can be completely valid invalidation. If an input changes every run because a script reads PIDs or timestamps, switch to lazy `Provider`s or avoid eager configuration reads where appropriate. Deleting `.gradle/configuration-cache` only forces a miss on the next run without fixing the volatile input.

### 7.3. Test Twice to Prove Real Configuration Cache Compatibility

~~~bash
./gradlew test --configuration-cache --info
./gradlew test --configuration-cache --info
~~~

The first run stores; the second reuses when state/inputs are unchanged. Gradle TestKit docs recommend running at least twice: some bugs surface only during **deserialization/reuse**, not during initial store.

### 7.4. When Is Targeted Invalidation Reasonable?

Gradle 9.9 docs place Configuration Cache state at:

~~~text
<build-root>/.gradle/configuration-cache/
~~~

If there is evidence of corrupted state or a mis-stored entry not invalidating as expected:

- Gather the stacktrace and report first.
- Try `--no-configuration-cache` to confirm.
- Check build logic/plugin/Wrapper versions and fix API bugs if present.
- Stop Gradle/IDE writers.
- Back up/rename **only** `.gradle/configuration-cache` if testing a clean configuration run.
- Do not delete the entire Gradle User Home.
- Re-run a small task and verify fresh store/reuse; if the error returns, the root cause isn't fixed.

A *conditional* targeted invalidation in PowerShell at the project root:

~~~powershell
$cache = Join-Path (Get-Location) '.gradle\configuration-cache'
if (Test-Path -LiteralPath $cache) {
    Rename-Item -LiteralPath $cache -NewName 'configuration-cache.saved'
}
~~~

Run only after verifying the right root, confirming no writers are active, and ensuring no backup of that name exists (do not overwrite). Renaming preserves evidence rather than blindly deleting. On POSIX, use an equivalent rename after verifying the path. Do not run this while still diagnosing an obvious plugin code bug.

---

## 8. Build Cache: `--no-build-cache` Differs from `--rerun-tasks`

### 8.1. When Outputs from the Build Cache Are Suspect

~~~bash
./gradlew :app:compileJava --no-build-cache --info
~~~

This flag disables Build Cache load/store for that invocation, **while local up-to-date checks remain active**. Thus `:compileJava UP-TO-DATE` can still appear.

To force the compiler action to run for real:

~~~bash
./gradlew :app:compileJava --rerun-tasks --info
~~~

This forces selected tasks and prerequisites to execute without deleting generated outputs beforehand.

Compare:

- Real compiler execution still fails → inspect source, toolchain, or dependencies.
- Real compiler succeeds while cache restoration produces wrong results → inspect cache keys, producer trust, and missing inputs.
- Stale output with `UP-TO-DATE` → inspect input/output contract and local history.
- Cache miss with accurate output → performance issue, not a correctness failure.

### 8.2. `clean build --build-cache` Does Not Guarantee a Pure Rebuild

~~~bash
./gradlew clean assemble --build-cache
~~~

can restore `JavaCompile` outputs via the Build Cache. That is documented behavior. If security or release policy requires artifacts built from a trusted pristine environment, use a fresh runner with `--no-build-cache` per policy; do not treat `clean` in a reused workspace as supply-chain integrity proof.

### 8.3. Cache Poisoning and Wrong Results

A Gradle remote Build Cache accepts outputs from other producers. If a cache entry is suspected tampered, wiping `build/` is insufficient; the remote cache still holds the entry. Rebuild in a cache-off fresh trusted environment, notify remote cache admins, lock down read/write ACLs, and quarantine the suspect namespace. `FROM-CACHE` is a reuse status, **not a cryptographic signature proving who produced the output**.

### 8.4. Disabling Caching Doesn't Mean Debugging Faster

If tasks miss cache frequently, read `--info` or Build Cache Debugging docs to check inputs, implementation, and path sensitivity. Dynamic inputs, absolute paths, OS line endings, compiler versions, or `buildSrc` edits change cache keys. Never delete caches to "improve hit rate"; deleting lowers hit rates.

---

## 9. IDE and Daemon Issues: Fix at the Right Layer

### 9.1. IDE Editor Is Red While Gradle CLI Is Green

Suppose IntelliJ IDEA highlights imports in red, yet:

~~~bash
./gradlew :app:compileJava --info
~~~

passes. Suspect:

- IDE using a different Gradle distribution than the Wrapper.
- Mismatched Gradle JVM, Java toolchain, Project SDK, or language level.
- IDE hasn't synced source sets, dependencies, or generated sources.
- Stale IDE cache/index.
- Misconfigured IDE/Gradle integration plugin or annotation processing.

**Reasonable order:** check Gradle Wrapper/JVM → run real Gradle CLI compile → Gradle tool window **Sync All Gradle Projects** in IntelliJ → read Sync logs → inspect source roots/SDK → consider IDE-specific index invalidation **only with evidence**, rather than wiping Gradle caches blindly.

In Eclipse Buildship, use `Gradle > Refresh Gradle Project` or refresh from the Gradle Tasks view. Never delete `.project`/`.classpath` or `.idea` before knowing which files belong to your team's VCS IDE configuration.

### 9.2. Gradle JVM Differs from Java Toolchain

Groovy DSL:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

instructs Java tasks to use a JDK 17 toolchain. It does not guarantee the IDE Project SDK is 17 or the Gradle Daemon JVM is JDK 17. Check:

- `./gradlew --version`: Gradle version and Gradle's JVM.
- IDE Settings → Gradle JVM/distribution.
- `JAVA_HOME` in shell/CI.
- Project SDK / language level.
- `java.toolchain` in build scripts.

`clean` will never make an older JDK support newer Java APIs.

### 9.3. Daemon Issues Are Not Build Cache Issues

Diagnose:

~~~bash
./gradlew --status
./gradlew --version
~~~

If a build fails due to daemon connection errors, memory leaks, stale long-lived processes, or locks, you can use:

~~~bash
./gradlew --stop
~~~

Per Gradle docs, this stops daemons belonging to the **same Gradle version** as the wrapper invocation. It **does not delete dependency caches or build outputs**, though it can affect other active builds of that version; use only when appropriate.

### 9.4. `--no-daemon` Is a Separate Experiment

~~~bash
./gradlew test --no-daemon --info
~~~

may still spawn a single-use Daemon depending on JVM arguments; it does not mean Gradle always runs strictly inside the client process. If a build passes without daemon reuse, investigate Gradle JVM, `org.gradle.jvmargs`, toolchains, IDE settings, and plugins retaining state. Do not run `--no-daemon` on every dev build to avoid fixing configuration.

### 9.5. File Locks, Disk Full, Permissions

Errors like:

~~~text
Permission denied
No space left on device
Access is denied
Failed to move temporary workspace
Cannot delete file because it is in use
~~~

require checking lock-holding processes, disk/inodes/quotas, filesystem ownership, antivirus, path lengths, and case sensitivity. If `clean` fails to delete because an IDE/test process holds a JAR open, wiping all of Gradle User Home certainly will not fix it.

---

## 10. Complete Demo: Java 17 + Gradle Groovy DSL + JUnit Jupiter

The goal of this demo is **proving Gradle detects input changes without `clean`**. It is a single-module project so syntax and outputs are straightforward to reproduce.

### 10.1. Structure

~~~text
diagnostic-gradle-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/
    │   ├── Greeting.java
    │   └── Main.java
    └── test/java/demo/
        └── GreetingTest.java
~~~

The **Gradle Wrapper** must be validly generated from a trusted Gradle distribution; never mock `gradle-wrapper.jar` with an empty file. Requires JDK 17 toolchain and JUnit dependencies from Maven Central on the first uncached run.

### 10.2. `settings.gradle`

~~~groovy
rootProject.name = 'diagnostic-gradle-lab'
~~~

### 10.3. `build.gradle`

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
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

The `application` plugin applies the Java plugin and provides `run`, `compileJava`, and `test`. JUnit Jupiter dependencies serve tests; `useJUnitPlatform()` does not download JUnit on its own.

### 10.4. `src/main/java/demo/Greeting.java`

~~~java
package demo;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String rawName) {
        String name = rawName == null ? "" : rawName.strip();
        if (name.isEmpty()) {
            name = "bạn";
        }
        return "Xin chào, " + name + "!";
    }
}
~~~

### 10.5. `src/main/java/demo/Main.java`

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Gradle" : args[0];
        System.out.println(Greeting.message(name));
    }
}
~~~

### 10.6. `src/test/java/demo/GreetingTest.java`

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void greetsName() {
        assertEquals("Xin chào, Linh!", Greeting.message("Linh"));
    }

    @Test
    void trimsWhitespace() {
        assertEquals("Xin chào, Mai!", Greeting.message(" Mai "));
    }

    @Test
    void usesFallbackForBlank() {
        assertEquals("Xin chào, bạn!", Greeting.message("   "));
    }

    @Test
    void usesFallbackForNull() {
        assertEquals("Xin chào, bạn!", Greeting.message(null));
    }
}
~~~

Four JUnit 5 tests; Java production code uses only the standard library.

### 10.7. First Run and Re-Run Without `clean`

~~~bash
./gradlew compileJava --info
./gradlew test --info
./gradlew -q run
./gradlew -q run --args="Linh"
~~~

Java application stdout for `run` with no args:

~~~text
Xin chào, Gradle!
~~~

For arg `Linh`:

~~~text
Xin chào, Linh!
~~~

Task logs vary by cache state and Gradle version; the Java stdout is the exact expected text.

Run:

~~~bash
./gradlew test --info
./gradlew test --info
~~~

with unchanged inputs/outputs typically yields `UP-TO-DATE` for tasks with outputs. No `clean` needed. If not, inspect `--info` to see which input changed; Gradle may have other conditions, so skipping is never promised unconditionally.

### 10.8. Forcing Tests to Re-Run Without Deleting Outputs

~~~bash
./gradlew test --rerun-tasks --info
~~~

`test` and its prerequisites re-execute via rerun mechanics; this is not "wipe all caches". It verifies assertions actually pass when the action runs, rather than relying on work avoidance.

### 10.9. Deliberate Source Change

In `Greeting.java`, temporarily change:

~~~java
return "Xin chào, " + name + "!";
~~~

to:

~~~java
return "Chào, " + name + "!";
~~~

Run:

~~~bash
./gradlew test --info
~~~

The tests expect `Xin chào`, so they **must fail** on assertion mismatch (assuming no other environment errors). Editing the source causes `JavaCompile`/`Test` to detect the change **without needing `clean`**.

Run:

~~~bash
./gradlew -q run --args="Linh"
~~~

Java stdout is now:

~~~text
Chào, Linh!
~~~

Restore the original Java line and run `./gradlew test`; tests pass again. That proves input tracking works when editing code.

### 10.10. Checking the Same Source with Standalone `javac`/`java`

From root on Linux/macOS:

~~~bash
mkdir -p manual-classes
javac -encoding UTF-8 -d manual-classes \
    src/main/java/demo/Greeting.java \
    src/main/java/demo/Main.java
java -cp manual-classes demo.Main Linh
~~~

After restoring the original source, exact stdout:

~~~text
Xin chào, Linh!
~~~

On PowerShell, use `New-Item -ItemType Directory -Force manual-classes` and format `javac` on one line or with proper line continuation. `javac`/`java` do not use Gradle caches; they verify only Java code and **do not verify Gradle task input tracking**.

### 10.11. Testing the Two Cache Flags Separately

~~~bash
./gradlew test --no-build-cache --info
./gradlew test --no-configuration-cache --info
~~~

The first command can still report `UP-TO-DATE`; the second can still restore task outputs from the Build Cache if enabled separately. To ensure actions actually execute, use `--rerun-tasks`. Never assume "disable cache" is a single catch-all command for every layer.

### 10.12. Testing Configuration Cache Twice

~~~bash
./gradlew test --configuration-cache --info
./gradlew test --configuration-cache --info
~~~

If build logic and inputs permit, the second run reuses configuration. If it fails on task closure serialization, read the HTML problems report instead of wiping Gradle User Home.

### 10.13. One `clean` Run Strictly as an Illustration

~~~bash
./gradlew compileJava --build-cache --info
./gradlew clean compileJava --build-cache --info
~~~

`compileJava` is a built-in cacheable task; the second run **can** report `FROM-CACHE` if a valid cache entry exists. Otherwise Gradle runs the Java compiler. `clean` removes outputs only; it does not evict entries from local or remote Build Caches.

### 10.14. Revalidating Dependencies Only When Actually Needed

~~~bash
./gradlew test --refresh-dependencies --info
~~~

For a fixed JUnit version on Maven Central, Gradle can revalidate without re-downloading the JAR if unchanged. This flag is unnecessary on every test run or IDE sync.

### 10.15. Windows PowerShell

~~~powershell
.\gradlew.bat --version
.\gradlew.bat test --info --stacktrace
.\gradlew.bat test --rerun-tasks --info
.\gradlew.bat test --no-build-cache --info
.\gradlew.bat test --no-configuration-cache --info
.\gradlew.bat -q run --args="Linh"
~~~

Expected stdout of the Java application on the last command:

~~~text
Xin chào, Linh!
~~~

Never recursively delete user directories on Windows just to fix file locks or IDE indexes.

---

## 11. Bonus Exercise: Custom Task Proving Scalar Input Changes

Append this snippet to the end of the demo's `build.gradle` to observe how changing a task input updates outputs without deleting `build/`:

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class WriteBannerTask extends DefaultTask {
    @Input
    abstract Property<String> getBanner()

    @OutputFile
    abstract RegularFileProperty getDestination()

    @TaskAction
    void writeBanner() {
        def path = destination.get().asFile.toPath()
        Files.createDirectories(path.parent)
        Files.writeString(
            path,
            banner.get() + '\n',
            StandardCharsets.UTF_8
        )
    }
}

tasks.register('writeBanner', WriteBannerTask) {
    banner.set(
        providers.gradleProperty('bannerText')
            .orElse('Xin chào')
    )
    destination.set(
        layout.buildDirectory.file('generated/banner.txt')
    )
}
~~~

Commands:

~~~bash
./gradlew writeBanner --info
./gradlew writeBanner --info
./gradlew writeBanner -PbannerText=Hello --info
~~~

After the third command, `build/generated/banner.txt` contains:

~~~text
Hello
~~~

with a trailing LF. Because the task declares `@Input Property<String>` and `@OutputFile`, Gradle has the model needed to detect that `bannerText` changed. This task illustrates up-to-date checks; **it is not marked `@CacheableTask`**. Sharing Build Cache outputs requires verifying all inputs/outputs, deterministic behavior, relocatable paths, and explicit opt-in on the task type.

### 11.1. When to Use `@InputFile`?

If a task depends on the contents of a template file, do not declare just the path under `@Input Property<String>`; if the file contents change while the path stays the same, the scalar input won't change. Use:

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
abstract RegularFileProperty getTemplateFile()
~~~

This is an **excerpt from a custom task class** requiring full imports and task declarations as in Section 6.2. `PathSensitivity.RELATIVE` fits when relative file locations/contents matter and supports cache relocatability. Never use `@Internal` to hide a value that actually changes output.

### 11.2. Why Isn't `outputs.upToDateWhen { false }` a Default Fix?

It stops the task from ever being marked up-to-date, yet fails to declare missing inputs, does not guarantee remote Build Cache correctness, and degrades performance. If a task has significant side effects or untrackable outputs, making it non-cacheable can be right. For generators and compilers, fixing input/output modeling is the real solution.

---

## 12. TestKit and CI: Proving `clean` Is Unnecessary

A shared team plugin or custom task should have **Gradle TestKit functional tests**. The crucial check is not "first build after deleting everything passes", but:

1. First run creates accurate output.
2. Second run unchanged: `UP-TO-DATE` where appropriate.
3. Modify an input file: task reacts, updated output is accurate.
4. Change scalar input/env: updated output is accurate.
5. Delete only the task's output: task regenerates/restores it.
6. Run `--no-build-cache` and `--build-cache`: identical inputs yield identical output bytes.
7. Run `--configuration-cache` twice: zero serialization problems.
8. In a different workspace path, outputs remain accurate if designed relocatable.
9. Do not place `clean` before every assertion, as that skips testing incremental behavior.

### 12.1. Sample Java TestKit Helper

This is an illustrative helper for a **plugin development project** declaring `gradleTestKit()` and JUnit 5; compiling/running requires a real fixture build and plugin-under-test classpath. Do not drop it into the demo Java app as a standalone test.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.io.File;
import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;
import org.gradle.testkit.runner.TaskOutcome;

class UpToDateCheck {
    static BuildResult run(File projectDir) {
        return GradleRunner.create()
            .withProjectDir(projectDir)
            .withArguments("writeBanner", "--stacktrace")
            .withPluginClasspath()
            .build();
    }

    static void assertSecondRunUpToDate(File projectDir) {
        BuildResult first = run(projectDir);
        assertNotNull(first.task(":writeBanner"));

        BuildResult second = run(projectDir);
        assertEquals(
            TaskOutcome.UP_TO_DATE,
            second.task(":writeBanner").getOutcome()
        );
    }
}
~~~

TestKit `TaskOutcome` is far better than parsing console text alone. Still, **asserting output contents after an input changes** remains essential: a task with a missing input declaration can falsely report `UP-TO-DATE`. For plugin projects supporting Configuration Cache, add a test running the same invocation twice to verify store and reuse.

### 12.2. CI Should Not "Clean Everything" on Every Job

- Developer feedback CI can safely use Build Cache, up-to-date checks, and Configuration Cache per contract.
- For PRs and untrusted forks, protect remote cache write permissions and secrets.
- Include regression tests checking no-clean input changes.
- Keep a separate fresh-workspace check to verify reproducibility.
- Release artifact pipelines can mandate trusted ephemeral runners and `--no-build-cache` per security policy.
- Storage cleanup belongs to retention/quota policies, not wiping `~/.gradle` whenever a job fails.

**An always-clean CI hides incremental bugs** that developers hit every day. Separate correctness verification from release artifact generation instead of using `clean` as a blanket fix.

---

## 13. When Is `clean` or Targeted Cache Invalidation Reasonable?

### 13.1. Legitimate Reasons for `clean`

- Comparing **clean vs. incremental** to isolate a bug.
- A stale compiled resource or output in a **specific module** has been confirmed.
- Needing a fresh output folder for packaging or an experiment.
- Benchmarking cold build performance separately.
- Trusted release builds requiring a clean/fresh workspace for provenance.
- Task implementation changed its output layout and needs orphaned unmanaged files cleared.

Narrow test:

~~~bash
./gradlew :app:clean :app:test
~~~

only when those tasks exist and the scope matches your hypothesis. With Build Cache enabled, tasks after `clean` may still restore outputs rather than executing.

### 13.2. Scenarios That Are Not Reasons for `clean`

- Dependency repository returning `401/403`.
- Wrong Java import or missing API.
- JUnit assertions failing due to business logic changes.
- Incompatible Gradle Daemon JVM.
- IDE hasn't synced the model/SDK.
- Configuration Cache report showing `Project` access inside `@TaskAction`.
- Missing `@InputFile` declaration on a task.
- Many `UP-TO-DATE` tasks and passing build.
- Suspected poisoned remote Build Cache.
- Network timeouts or wrong proxy settings.

These errors must be fixed at their **root source**.

### 13.3. Conditions for Invalidating a Small Cache

- Concrete evidence of specific state corruption or broken serialization.
- Already ran diagnostic flags to isolate the cache layer.
- Preserved logs, reports, and metadata worth keeping.
- Confirmed the right directory, owner, and permission level.
- No active Gradle or IDE writers running.
- Prepared a backup/rollback path.
- Invalidated **only the affected scope**.
- Re-tested both the initial build and no-clean input-change behavior afterward.

Never treat the following line as standard practice:

~~~text
rm -rf ~/.gradle
~~~

That line is an **anti-pattern** that destroys multiple cache layers, user settings/logs, and offline artifacts. Never apply it to a shared Gradle User Home or machines without administrative control.

---

## 14. Quick Symptom Lookup Table

| Symptom | Check First | Real Fix |
| --- | --- | --- |
| `cannot find symbol` | `compileJava --stacktrace`, imports, `compileClasspath` | Source/API/dependency/toolchain |
| `package ... does not exist` | Dependency configurations | Declare dependency in proper scope |
| `Could not resolve` | Repository, GAV, network, credentials | Fix resolution; refresh if metadata is stale |
| Maven `401/403` | Auth/ACL | Grant proper permissions; do not delete `modules-2` |
| `PKIX path building failed` | TLS cert / JDK truststore | Fix truststore |
| Unexpected `NO-SOURCE` | Source sets / source dirs | Fix source layout/plugin |
| Unexpected `SKIPPED` | `onlyIf` / task conditions | Fix conditions |
| `UP-TO-DATE` with stale output | Task input contract | Complete `@Input`/`@InputFile` |
| `FROM-CACHE` with suspect output | Producer/trust/input model | Cache-off/rerun, investigate cache |
| Config Cache problems | HTML report, task action/closure | Fix unsupported API |
| Config Cache misses every invocation | Volatile config input | Lazy `Provider`/tracked inputs |
| IDE red, CLI passes | Gradle JVM/SDK/sync model | Sync/IDE configuration |
| Daemon refuses connection | `--status`, JVM, logs | `--stop` when appropriate, fix root cause |
| Disk full / file lock | OS storage/processes | Targeted cleanup, stop offending process |
| `--offline` missing module | Dependency cache lacks artifact | Resolve online from trusted repository |
| `clean build` passes, incremental fails | Hidden input/state | No-clean regression tests |
| Wrapper fails to download | URL/TLS/proxy | Fix Wrapper/network |
| Incompatible plugin | Gradle/plugin versions | Controlled upgrade/downgrade, read release notes |
| Remote cache risk | Backend ACL/provenance | Quarantine, rebuild in trusted runner |

## 15. Exercises and Answers

### Exercise 1 — Does `clean` delete the dependency cache?

**No by default.** `clean` removes only task-managed outputs, typically the build directory; the dependency cache lives in Gradle User Home.

### Exercise 2 — Can `clean assemble --build-cache` show `FROM-CACHE`?

**Yes.** Build outputs were deleted, yet Build Cache entries still exist. This is expected behavior.

### Exercise 3 — Does `--no-build-cache` guarantee the task action runs?

**No.** The task can still report `UP-TO-DATE` from local workspace history. Use `--rerun-tasks` when you need the action to run.

### Exercise 4 — Does `--refresh-dependencies` re-download every JAR?

**No.** Gradle revalidates modules/artifacts and skips re-downloading if still valid. It is not a bulk cache-wipe command.

### Exercise 5 — Is `--offline` failing because JUnit isn't downloaded yet cache corruption?

**No.** Missing cached modules are expected failures in offline mode. Deleting the dependency cache makes offline mode worse.

### Exercise 6 — `UP-TO-DATE` yet generated file is stale after editing a template?

**Suspect a missing task input.** Add `@InputFile`/`inputs.file` and test no-clean input changes. Never require `clean` every time.

### Exercise 7 — IDE editor is red while Gradle compile passes—what next?

Check IDE Gradle distribution, Gradle JVM, Project SDK/source roots, and Sync All Gradle Projects; do not delete `~/.gradle` first.

### Exercise 8 — Does `--stop` delete caches?

**No.** It stops Gradle daemons of the matching version. Useful when process/JVM state is suspect.

### Exercise 9 — Is a Configuration Cache miss after editing `build.gradle` an error?

**No.** Build logic is a configuration input; reconfiguring after script changes is normal.

### Exercise 10 — When is deleting `.gradle/configuration-cache` justified?

When concrete evidence shows corrupt state after checking the report and testing `--no-configuration-cache`; stop writers first, back up, and touch only that path.

### Exercise 11 — Why is deleting `~/.gradle` risky?

It can wipe downloaded libraries, Wrapper distributions, Build Cache, daemon logs, and user settings, breaking offline builds and erasing evidence.

### Exercise 12 — Does running `java -cp ...` test Gradle caches?

**No.** It tests only the compiled Java program without invoking Gradle tasks or caching. Use Gradle CLI/TestKit to test build behavior.

### Exercise 13 — Is a TestKit test that only runs after `clean` sufficient?

**No.** It needs an unchanged second run, an input-change run, and output assertions **without `clean`** to catch incremental-tracking bugs.

### Exercise 14 — Why isn't `--debug` the default?

Logs are huge, noisy, and can expose sensitive data. Start with `--info --stacktrace`.

### Exercise 15 — Does `NO-SOURCE` mean delete outputs so sources appear?

**No.** It means the task found no source files; inspect source sets and paths.

### Exercise 16 — Compiler changes output on rerun yet keeps stale output when `UP-TO-DATE`?

Check for missing task inputs, toolchain state, or outputs overwritten by another task. Do not treat `--rerun-tasks` as a permanent fix.

### Exercise 17 — Same source produces different Java output on Windows vs. Linux?

Likely encoding, line endings, locale, timezone, or Java/tool versions. Declare inputs or normalize output formats before using remote caches.

### Exercise 18 — If a remote cache entry is untrusted, is `clean` enough?

**No.** The remote cache can serve the entry again after `clean`. Disable reuse, verify in a trusted workspace, and fix server ACLs/provenance.

### Exercise 19 — Why separate project `.gradle` from Gradle User Home?

Because project-local Configuration Cache and User Home dependency artifacts/settings/Wrapper caches serve different scopes. Deleting the wrong one breaks other environments.

### Exercise 20 — When does `clean` provide real value?

When verifying specific stale outputs, comparing clean vs. incremental correctness, benchmarking cold builds, or producing trusted release artifacts per policy. It is a targeted experiment.

## 16. Checklist Before Recommending Cache Deletion

1. Identified the exact task path and real error?
2. Used `./gradlew --version` instead of guessing Gradle on `PATH`?
3. Captured `--stacktrace --info` and original logs?
4. Separated IDE-only issues from Gradle CLI failures?
5. Checked Gradle JVM, toolchain, SDK, and environment?
6. Understood the task outcome before intervening?
7. For dependency errors, checked GAV, configuration, repository, permissions, and TLS?
8. Verified `--refresh-dependencies` is needed for truly stale metadata?
9. Confirmed `--offline` has all required dependencies cached?
10. For wrong outputs, declared complete inputs and outputs?
11. Used `--rerun-tasks` to test actual task execution?
12. Understood `--no-build-cache` does not disable up-to-date checks?
13. Read the Configuration Cache problems report when relevant?
14. Tested `--no-configuration-cache` in the right case?
15. Distinguished project-local `.gradle` from Gradle User Home?
16. Checked for Gradle Daemon, file lock, permission, or disk issues?
17. When using `--stop`, considered impacts on other daemons?
18. Documented the hypothesis and expected result of each experiment?
19. If using `clean`, scoped it to only the needed module/task?
20. Preserved logs and abnormal outputs before deleting anything?
21. Verified permissions and backups before targeted invalidation?
22. Avoided `rm -rf ~/.gradle` as a default fix?
23. Tested a non-clean build after fixing inputs?
24. Added a Gradle TestKit regression test for custom tasks?
25. Kept CI caching safe with a clean release policy?
26. Can explain the **root cause** instead of merely saying "clean fixed it"?

## 17. Official Gradle Documentation

- [Gradle — Troubleshooting](https://docs.gradle.org/current/userguide/troubleshooting.html): logs, daemon failures, IDE refresh, build error workflow.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--rerun-tasks`, `--offline`, `--refresh-dependencies`, task selection, `clean`.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs, up-to-date checks, and correctness.
- [Gradle — Incremental Builds and Caching](https://docs.gradle.org/current/userguide/gradle_optimizations.html): `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, and `SKIPPED`.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): local/remote task output caches and `FROM-CACHE` after `clean`.
- [Gradle — Build Cache Debugging](https://docs.gradle.org/current/userguide/build_cache_debugging.html): missing/extraneous inputs, cache misses, and repeatability.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): offline mode, dynamic/changing modules, `--refresh-dependencies`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration reuse, invalidation semantics.
- [Gradle — Enabling Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_enabling.html): `--no-configuration-cache` and project-local Configuration Cache location.
- [Gradle — Configuration Cache Debugging](https://docs.gradle.org/current/userguide/configuration_cache_debugging.html): HTML problems report and TestKit two-run verification.
- [Gradle — Configuration Cache Adoption](https://docs.gradle.org/current/userguide/configuration_cache_adoption.html): `--rerun-tasks` to reveal execution-time errors.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): `--status`, `--stop`, JVM mismatches, and daemon logs.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Gradle JVM / Java compilation toolchain.
- [Gradle — Testing Build Logic with TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner` and `TaskOutcome`.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning distribution and JDK compatibility.

**Conclusion:** Gradle optimizes builds by **not redoing work that isn't needed**. A trustworthy build must be accurate on incremental builds and cache hits, not only after wiping outputs. Gather evidence, pick the right isolation tool, fix inputs/models/IDE/environment, and run `clean` or targeted invalidation only when backed by a testable hypothesis.