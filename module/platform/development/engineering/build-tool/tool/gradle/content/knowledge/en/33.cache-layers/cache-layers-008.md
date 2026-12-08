# Diagnosing Cache Misses, Incorrect Cache Hits, and Scoped Cache Disabling in Gradle

## 1. Goal and right mindset when handling caches

When a Gradle build is slow or produces wrong results, a common reflex is to run `clean`, `--refresh-dependencies`, delete `~/.gradle/caches`, and conclude "cache bug." This usually destroys diagnostic evidence, makes builds slower, and fails to fix the **root cause**: an undeclared input, a non-deterministic task, a volatile environment attribute, or a different cache layer than the one you suspect.

This lesson focuses on three situations:

1. **Unexpected cache misses:** a task that should reuse outputs instead re-runs or fails to find a matching entry.
2. **Incorrect cache hits / wrong stale results:** Gradle reports `UP-TO-DATE` or `FROM-CACHE`, yet artifact contents do not reflect real changes.
3. **Should not cache or needs scoped temporary disabling:** a task depends on time, network, external state, has side effects, or uses a plugin incompatible with Configuration Cache.

You will learn how to:
- Distinguish **up-to-date checks**, **Build Cache**, **Configuration Cache**, **dependency cache**, and related optimizations.
- Interpret `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`, and `EXECUTED` rather than calling everything "cache."
- Run a controlled diagnostic workflow before touching cache directories.
- Use `--info`, `--console=plain`, `-Dorg.gradle.caching.debug=true`, Gradle/Develocity Build Scans, and Configuration Cache reports to locate changed inputs or implementations.
- Understand cache keys based on task implementation, input values/file fingerprints, and output property names; understand `@PathSensitive`/`@Classpath`.
- Create a custom **Java 17** `@CacheableTask` with properly declared inputs/outputs; demonstrate `EXECUTED -> UP-TO-DATE -> FROM-CACHE`.
- Use `--no-build-cache`, `--no-configuration-cache`, `--rerun-tasks`, `--rerun`, `outputs.doNotCacheIf`, and `notCompatibleWithConfigurationCache` for the right needs.
- Distinguish refreshing **dependency resolution** from disabling **task output caching**.
- Handle remote/shared cache risks and preserve evidence in CI.

This lesson uses **Gradle Kotlin DSL** and **Java 17**, referencing official Gradle documentation. Linux/macOS commands use `./gradlew`; Windows PowerShell uses `.\gradlew.bat`. Examples stating task statuses describe **expected results in a clean, stable environment**, not guaranteeing identical console lines across every Gradle release.

## 2. Cache layers: same word "cache," different jobs

| Layer / mechanism | What does it store or track? | Signal | Disabling / diagnostics |
| --- | --- | --- | --- |
| **Up-to-date checks** (incremental build) | Task input and output fingerprints from the prior build in the workspace. | `UP-TO-DATE` | `--rerun-tasks` or `--rerun` to force execution; inspect declared inputs/outputs. |
| **Build Cache** | Outputs of cacheable tasks and cacheable artifact transforms, local or remote, by cache key. | `FROM-CACHE` | `--no-build-cache`; `outputs.doNotCacheIf` for a specific task. |
| **Configuration Cache** | Configuration state, task graph, and task configuration state for an invocation. | `Reusing configuration cache.` | `--no-configuration-cache`, compatibility report, and `notCompatibleWithConfigurationCache`. |
| **Dependency Cache** | Module metadata, artifact downloads, dynamic/changing version resolution in Gradle User Home. | May avoid network downloads. | `--refresh-dependencies`, `--offline`, `dependencyInsight`; TTL for dynamic/changing. |
| **Compiler incremental state** | State for incremental compilation managed by Gradle/compiler plugins. | Compiles only what is needed. | Analyze `JavaCompile`/Kotlin compile logs and incremental compiler options; distinct from Build Cache. |
| **File-system watching / VFS** | In-memory filesystem state reducing Gradle snapshotting work. | No separate `FROM-CACHE` label. | Check file watching if file changes go undetected; do not confuse with dependency cache. |
| **Gradle Daemon** | JVM process running Gradle, keeping JIT/in-memory state. | Daemon reused. | `./gradlew --stop` stops the daemon; does **not** delete Build Cache/dependency cache. |

**Three non-equivalent outcomes:**

- `UP-TO-DATE`: workspace task outputs are still considered valid from tracked inputs/outputs; no need to fetch from Build Cache.
- `FROM-CACHE`: Gradle restores task outputs from Build Cache instead of executing the task action.
- `Reusing configuration cache.`: Gradle skips build reconfiguration; **says nothing about** whether task outputs are up-to-date or from-cache.

An invocation can **reuse Configuration Cache** yet still **execute** `JavaCompile`; or it can re-run configuration yet still get `FROM-CACHE` for `JavaCompile`. Therefore, identify the right **cache layer** before investigating.

### 2.1. Default behavior

Per current Gradle CLI documentation:
- Up-to-date/incremental builds are enabled by default, not an optional toggle like Build Cache.
- `--build-cache` and `--no-build-cache` enable/disable Build Cache per invocation; Build Cache defaults to **off** unless `org.gradle.caching=true` is set.
- `--configuration-cache` and `--no-configuration-cache` enable/disable Configuration Cache; defaults to **off** unless `org.gradle.configuration-cache=true` is set.
- Organization plugins/builds may already set these properties in `gradle.properties`, so never assume "current default" matches your local setup.

Example `gradle.properties`:

~~~properties
org.gradle.caching=true
org.gradle.configuration-cache=true
~~~

This is an **optional configuration snippet**, not required for the lab. CLI flags override it for a single diagnostic run.

## 3. Reading each task's outcome properly

Suppose `:app:compileJava` outputs class files.

| Outcome / display | Common meaning | Is it a cache hit? |
| --- | --- | --- |
| `> Task :app:compileJava`, no suffix | Task action executed, possibly incrementally inside. | Not an output cache hit. |
| `> Task :app:compileJava UP-TO-DATE` | Inputs/outputs unchanged from the previous run in the workspace. | Not `FROM-CACHE`. |
| `> Task :app:compileJava FROM-CACHE` | Task outputs restored from Build Cache. | **Yes**, a build cache hit. |
| `> Task :app:compileJava NO-SOURCE` | Task had no input sources to process. | Not a build cache hit. |
| `> Task :foo SKIPPED` | Skip condition such as `onlyIf`; task action did not run. | Not a build cache hit. |
| `> Task :foo FAILED` | Task failed. | Not a cache success. |
| Missing from output | Task may not be in the graph; CLI/quiet filtering. | Insufficient evidence. |

A task that declares no outputs or only produces side effects may **execute every time**. That does not mean "Gradle caching is broken"; the task may not be eligible for up-to-date checks or should not be cached.

### 3.1. An executed task can still be "incremental"

`JavaCompile` can execute its action yet compile only changed classes. "Executed" does not mean "clean-compiled every source" nor indicate Build Cache failure. To see compilation scope, inspect `--info`/compiler logs and Java incremental compilation docs.

### 3.2. Outputs exist yet the task still runs

Common causes:
- Input property/hash differs.
- Task implementation or action classpath differs.
- Outputs were deleted, modified, or incompletely tracked by Gradle.
- Task lacks stable outputs or has caching/up-to-date logic disabled.
- Task is non-cacheable or task validation reported a problem.
- An input is a generated file with fluctuating timestamps/bytes.
- Gradle/plugin/`buildSrc`/JDK changed, altering the cache key.

**Do not treat "output file exists on disk" as proof a task must be `UP-TO-DATE`**. Gradle also checks fingerprints, implementation, and the output model.

## 4. Controlled diagnostic workflow: start from the lowest layer

Goal: change **one variable at a time** and save commands/outputs. Baseline pattern:

~~~bash
# Identify toolchain/runtime and task list.
./gradlew --version
./gradlew help --task compileJava

# Start with both Build Cache and Configuration Cache off for the invocation.
./gradlew :app:assemble --no-build-cache --no-configuration-cache --info --console=plain

# Without changing sources, run again to test UP-TO-DATE.
./gradlew :app:assemble --no-build-cache --no-configuration-cache --info --console=plain
~~~

This is a **sample for a project with `:app:assemble`**, not the single-project lab in section 8. If a build has no `:app` subproject, use the full task path of an actual task (e.g., `:renderGreeting`).

**Next step**, once incremental checks work:

~~~bash
# Enable Build Cache alone; keep Configuration Cache off.
./gradlew :app:assemble --build-cache --no-configuration-cache --info --console=plain

# Clean workspace outputs, then test restoration from Build Cache.
./gradlew :app:clean :app:assemble --build-cache --no-configuration-cache --info --console=plain
~~~

`clean` deletes task build outputs for the project; it **does not** delete cache entries in Gradle User Home. If a cacheable task was stored and its cache key did not change, `FROM-CACHE` can appear after `clean`. If a task is not cacheable, not seeing `FROM-CACHE` is normal.

### 4.1. Priority order for diagnosis

1. Do you have the right task path and Gradle Wrapper?
2. Is the task actually in the graph, or was it skipped?
3. If the task re-runs when inputs did not change, check incremental up-to-date **without Build Cache** first.
4. If up-to-date works, enable Build Cache and test **clean + cache restore**.
5. On a miss, compare cache keys, task/action implementations, input hashes, and outputs.
6. On a hit with wrong artifacts, suspect **undeclared inputs, non-determinism, or stale external state**; prove it by changing an input Gradle fails to notice.
7. If the issue is "Gradle reconfigures everything," inspect **Configuration Cache** rather than fixing `JavaCompile` output caching.
8. If the bug is stale downloaded dependencies, inspect the dependency cache and repository metadata instead of deleting build caches.

### 4.2. Avoid destroying evidence

Do not delete `~/.gradle/caches` before collecting:
- Both commands with their exact flags.
- Gradle/JDK/plugin versions.
- Task paths, outcomes, and durations.
- `--info` output or Build Scan comparisons.
- Output hashes if wrong results are suspected.
- Input file checksums or commit/source diffs.
- Build Cache key diagnostics if needed.

Wiping everything at the start erases the cache keys and fingerprints behind the hit/miss, making the bug harder to reproduce later.

## 5. What makes up a Build Cache key?

Each cacheable task is assigned a **cache key** by Gradle from everything affecting its output:

~~~text
Task action/type implementation + classloader classpath
     + output property names
     + input property names and values
     + input file fingerprints/normalization
     + required task/plugin/build logic identity
                    |
                    v
              Build Cache key
                    |
          +---------+---------+
          |                   |
     key exists          key missing
          |                   |
      FROM-CACHE            execute
                          (may store)
~~~

Per Gradle Build Cache docs:
- Task path is **not** an input to the Build Cache key. Two tasks at different paths can share outputs when implementations, inputs, and output contracts match.
- Task implementation/actions (class names/classpath) affect the key; changing `buildSrc`, plugins, Gradle version, or adding `doFirst`/`doLast` can change the key.
- Files declared with `@InputFiles`/`@InputFile` usually need appropriate path normalization for **relocatable** caching across workspaces.
- Output property names are in the key; renaming a property even with the same output path causes a miss.
- Untracked output-affecting inputs **do not** enter the key, risking **false hits**.
- Redundant inputs that do not affect outputs still enter the key, causing unnecessary misses.

### 5.1. Debugging cache keys with Gradle logs

~~~bash
./gradlew :app:compileJava \
  --build-cache \
  --no-configuration-cache \
  -Dorg.gradle.caching.debug=true \
  --info --console=plain
~~~

Concise single-line PowerShell:

~~~powershell
.\gradlew.bat :app:compileJava --build-cache --no-configuration-cache -Dorg.gradle.caching.debug=true --info --console=plain
~~~

Logs typically show the cache key, input property fingerprints, output names, and implementation fingerprints. You must **compare two invocations with differing outcomes**, rather than seeing two different keys and shouting "Gradle bug."

### 5.2. How to find useful differences

Comparing keys/hashes from runs A and B:

1. Compare implementation types and action implementation classpaths. If different, look for Gradle version/plugin/`buildSrc`/build-logic changes.
2. Compare output property names. Did a task plugin change its output model?
3. Compare scalar input hashes: flags, locale, target JDK, generator options, versions, declared environment variables.
4. Compare input file fingerprints, path sensitivity, and file contents.
5. If still unexplained, check artifact transforms, upstream generated outputs, classpath ordering, and normalization rules.
6. With Build Scan/Develocity comparisons, inspect task fingerprints; avoid publishing scans containing secrets/tokens or sensitive paths to unauthorized services.

A downstream task can miss because an upstream code generator emitted a different file due to a timestamp. Focus on the **first task** in the chain with an unexpected output or cache key, rather than patching cascading tasks.

## 6. Common causes of cache misses

### 6.1. Unstable inputs

Example:

~~~kotlin
tasks.jar {
    manifest {
        attributes(
            "Build-Time" to System.currentTimeMillis().toString()
        )
    }
}
~~~

This is an **anti-pattern snippet**: the build timestamp changes on every invocation, altering input/manifest bytes and causing misses or non-deterministic outputs. For reproducible JARs, omit timestamps or use managed metadata such as fixed release versions/commits.

Similarly:
- Random UUIDs inside generated files.
- Absolute temp paths containing process IDs.
- Undeclared random test order/seeds.
- Host-specific usernames/home paths.
- Mismatched JDK vendors/versions across machines.
- Source generators reading undeclared files or volatile HTTP responses.

### 6.2. Inappropriate path sensitivity

A task reading `config/greeting.txt` using an absolute path fingerprint gets different cache keys across checkouts:

~~~text
/home/dev-a/repo/config/greeting.txt
/agent/work/42/repo/config/greeting.txt
~~~

even when bytes are identical. For input files relative to project sources, usually use:

~~~java
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
public abstract RegularFileProperty getInputFile();
~~~

Requires Gradle API imports, with the getter inside a custom Gradle task type. **Do not use `PathSensitivity.NONE` carelessly** if output depends on filename/path: dropping the path from the key can cause false cache hits.

### 6.3. Differing Java classpaths and compilers

`JavaCompile` depends on Java sources, compiler/toolchain, compile classpath, annotation processors/options, and other implementation inputs. Changing a dependency version or generated classpath can trigger misses.

For Java builds:
- Use explicitly versioned Java toolchains.
- Pin Gradle Wrapper and plugin versions.
- Control annotation processors.
- Keep volatile/random artifacts out of compile classpaths.
- Inspect dependency graphs with `dependencies`/`dependencyInsight` instead of guessing from filenames.
- Never "fix" misses by excluding required dependencies from the classpath.

### 6.4. Overly broad inputs in tasks

A test task may accidentally drag entire test report directories into its classpath or `@InputFiles`, causing unrelated file changes to trigger re-runs. Fix by **narrowing** inputs down to the files that actually affect logic without omitting genuine inputs.

### 6.5. Output overlap and undeclared files

Two tasks both writing into `build/generated` while only one declares that output directory can cause:
- Gradle detecting overlapping outputs and disabling certain optimizations.
- The second task overwriting or picking up the first task's files by mistake.
- Cache restoration copying outputs mixed with foreign files.
- Non-reproducible builds under parallel execution/CI.

Give **each task unique output files/directories**, such as:

~~~text
build/generated/api-contract/
build/generated/feature-flags/
build/reports/quality/
~~~

and wire producer–consumer relationships via `TaskProvider` output properties instead of hardcoding shared paths. Ideally, each task owns a dedicated output path.

## 7. False cache hits are more dangerous than cache misses

A cache miss is a performance issue. **A false cache hit is a correctness bug**: Gradle skips the action or restores an old artifact even though a factor that genuinely affects the output changed.

For example, a code generator has:

~~~java
String suffix = System.getenv("REPORT_SUFFIX");
String result = inputText + suffix;
~~~

yet the task declares only `inputText`, omitting `REPORT_SUFFIX`. When the env var changes from `A` to `B`:
- If workspace outputs still look up-to-date, `UP-TO-DATE` can keep output A.
- After `clean`, the Build Cache key is unchanged, so `FROM-CACHE` can restore output A.
- Disabling Build Cache **is not enough** if up-to-date checks still lack the input.
- The cache storage is almost certainly not "corrupt"; the task **declared the wrong contract**.

### 7.1. Fixing with tracked inputs

In the custom Java Gradle task:

~~~java
@Input
public abstract Property<String> getSuffix();
~~~

In the Kotlin DSL consumer:

~~~kotlin
tasks.named<MyReportTask>("report") {
    suffix.set(
        providers.environmentVariable("REPORT_SUFFIX")
            .orElse("")
    )
}
~~~

This is a **code snippet** assuming `MyReportTask` is defined and actually uses `getSuffix().get()` to generate output. `providers.environmentVariable(...)` wraps the env var into a `Provider`; once wired into `@Input`, Gradle fingerprints the value for the task.

Simply setting an environment variable on the CLI **without** declaring it as a task input does not make up-to-date/cache keys change.

### 7.2. Non-deterministic outputs

A task can declare every input accurately yet still produce different bytes for identical inputs due to:
- Embedding the current time.
- Iterating `HashMap`/filesystems in unstable order.
- Unseeded random numbers.
- Live service responses.
- Non-deterministic concurrency order.
- JAR/ZIP timestamps/paths/permissions.
- Generated metadata containing absolute working directories.

If outputs cannot be made deterministic, the task **must not publish results to a shared Build Cache**. Disable caching locally with targeted scope or make outputs deterministic; if up-to-date cannot be trusted either, adjust up-to-date checks accordingly.

### 7.3. Verifying accuracy instead of trusting task outcomes

A procedure:

1. Run once with `--no-build-cache --no-configuration-cache --rerun-tasks`.
2. Record SHA-256/contents of the baseline output.
3. Change **one genuinely influential input** (e.g., an env var).
4. Re-run normally and verify whether Gradle invalidates the output.
5. Clean outputs, enable Build Cache, and run again.
6. Compare artifact bytes/checksums against expected output for the new input.
7. If outputs are wrong, add missing input tracking or disable caching for the task until fixed.

Relying solely on `BUILD SUCCESSFUL` does not prove artifacts are right: Gradle only trusts the input/output metadata supplied by plugins and tasks.

## 8. Complete Java 17 lab: a cacheable custom task

This lab provides a **cacheable task with complete inputs/outputs** to distinguish outcomes. The custom task type is written in Java 17 inside `buildSrc`; the root Gradle project registers it using Kotlin DSL. A small Java 17 program reads the artifact to verify bytes.

### 8.1. Directory structure

~~~text
cache-diagnostics-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── config/greeting.txt
├── src/main/java/demo/ReadReport.java
└── buildSrc/
    ├── build.gradle.kts
    └── src/main/java/demo/build/GreetingReportTask.java
~~~

Gradle treats `buildSrc` as an implicit separate build and places its classes onto the classpath of root build scripts. No `include("buildSrc")` or `includeBuild("buildSrc")` is needed in Settings for this example.

**Prerequisites:** A generated Gradle Wrapper and JDK 17 installed/provisioned. The custom task needs no external Maven dependencies; `gradleApi()` from the Gradle distribution supplies task annotations/classes. If no Wrapper exists yet, generate one using an installed Gradle or `gradle init`/`wrapper` per official docs before starting the lab.

### 8.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "cache-diagnostics-lab"
~~~

### 8.3. `buildSrc/build.gradle.kts`

~~~kotlin
plugins {
    `java-library`
}

dependencies {
    implementation(gradleApi())
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

`buildSrc` compiles the Java task type. This is **build logic** code: compiled classes are not bundled into the external application's JAR. `gradleApi()` provides `DefaultTask`, `Property`, `@CacheableTask`, and related APIs.

### 8.4. `buildSrc/src/main/java/demo/build/GreetingReportTask.java`

~~~java
package demo.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.api.DefaultTask;
import org.gradle.api.GradleException;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.InputFile;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class GreetingReportTask extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    public abstract RegularFileProperty getSourceFile();

    @Input
    public abstract Property<String> getTag();

    @OutputFile
    public abstract RegularFileProperty getReportFile();

    @TaskAction
    public void generate() {
        Path source = getSourceFile().get().getAsFile().toPath();
        Path target = getReportFile().get().getAsFile().toPath();

        try {
            String text = Files.readString(
                source, StandardCharsets.UTF_8
            ).strip();

            String report =
                "TAG=" + getTag().get() + "\n"
                + "TEXT=" + text + "\n";

            Files.createDirectories(target.getParent());
            Files.writeString(
                target, report, StandardCharsets.UTF_8
            );
        } catch (IOException cause) {
            throw new GradleException(
                "Cannot generate greeting report for " + getPath()
                + ". Check input file and output permissions.",
                cause
            );
        }
    }
}
~~~

**Why is this task safe to cache within this scope?**

- `@CacheableTask` enables task output caching when the whole task/model satisfies Gradle rules.
- `@InputFile` marks the **source content** as an input.
- `@PathSensitive(RELATIVE)` prevents arbitrary absolute checkout paths from causing misses across workspaces.
- `@Input` marks `tag`, which affects report bytes.
- `@OutputFile` declares the exact generated file so Gradle can track/store/restore it.
- Output uses fixed `\n` newlines rather than `System.lineSeparator()`, preventing byte differences across OSes.
- `UTF-8` is explicitly specified.
- No clock, randomness, network, or undeclared secrets are read.
- Task action reads only `Property`/file paths, never calling `getProject()`.
- `Files.createDirectories(...)` runs during execution on the task's owned output path, avoiding configuration-time side effects.

**Note:** Java `String.strip()` removes leading/trailing whitespace; that is **this lab's transformation logic**. If whitespace must be preserved, drop `strip()` and update expected stdout/tests accordingly. Changing the output algorithm inside the custom task implementation alters Gradle's implementation metadata fingerprint.

### 8.5. Root `build.gradle.kts`

~~~kotlin
import demo.build.GreetingReportTask

plugins {
    base
}

tasks.register<GreetingReportTask>("renderGreeting") {
    group = "verification"
    description = "Generates a reproducible greeting report"

    sourceFile.set(
        layout.projectDirectory.file("config/greeting.txt")
    )

    tag.set(
        providers.gradleProperty("reportTag")
            .orElse("LAB")
    )

    reportFile.set(
        layout.buildDirectory.file("reports/greeting.txt")
    )
}
~~~

`tag` uses a `Provider` of project property `reportTag`, so changing `-PreportTag=...` changes the declared input and produces a different cache key. The output path is fixed and owned exclusively by this task. Root `base` provides `clean` to delete project `build/` **without deleting Gradle User Home caches**.

### 8.6. `config/greeting.txt`

~~~text
Hello cache
~~~

The file may end with a newline. `strip()` ensures the report matches expectations.

### 8.7. Java 17 consumer `src/main/java/demo/ReadReport.java`

~~~java
package demo;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadReport {
    private ReadReport() {
    }

    public static void main(String[] args) throws Exception {
        Path report = Path.of(
            args.length > 0
                ? args[0]
                : "build/reports/greeting.txt"
        );

        System.out.print(
            Files.readString(report, StandardCharsets.UTF_8)
        );
    }
}
~~~

The program reads **the file generated by the Gradle task**. It does not depend directly on Gradle APIs. If the report task has not generated the file yet, Java throws `NoSuchFileException`; that is expected when the artifact is missing, not a reason to disable Build Cache.

### 8.8. Running four rounds and observing outcomes

From root on Linux/macOS:

~~~bash
# 1. Create output from scratch without using either Gradle cache.
./gradlew clean renderGreeting \
  --no-build-cache --no-configuration-cache \
  --console=plain

# 2. Change nothing: up-to-date check usually skips the action.
./gradlew renderGreeting \
  --no-build-cache --no-configuration-cache \
  --console=plain

# 3. Clean outputs, then enable Build Cache to create/cache the artifact.
./gradlew clean renderGreeting \
  --build-cache --no-configuration-cache \
  --console=plain

# 4. Clean outputs again and test restoring the artifact from Build Cache.
./gradlew clean renderGreeting \
  --build-cache --no-configuration-cache \
  --console=plain
~~~

The `\` character is Linux/macOS shell line continuation; **do not use it verbatim in PowerShell**. On Windows PowerShell use:

~~~powershell
.\gradlew.bat clean renderGreeting --no-build-cache --no-configuration-cache --console=plain
.\gradlew.bat renderGreeting --no-build-cache --no-configuration-cache --console=plain
.\gradlew.bat clean renderGreeting --build-cache --no-configuration-cache --console=plain
.\gradlew.bat clean renderGreeting --build-cache --no-configuration-cache --console=plain
~~~

**Typical expectations, assuming a fresh local cache and unchanged inputs:**

| Round | Task `:renderGreeting` | Reason |
| --- | --- | --- |
| 1 | Executes, no `FROM-CACHE` suffix. | No output yet; Build Cache off. |
| 2 | `UP-TO-DATE`. | Same workspace, same inputs/outputs. |
| 3 | Executes and can store into Build Cache. | `clean` deleted output; round 1 did not populate cache. |
| 4 | `FROM-CACHE`. | Output stored in round 3; key unchanged. |

This is a **diagnostic model**, not an immutable transcript. If the machine already had a cache entry for the exact same task implementation/inputs from a previous run, **round 3** can already report `FROM-CACHE`. Gradle's `buildSrc` compilation/tasks have their own outcomes, separate from `renderGreeting` in the table.

**Avoid accidentally changing results:** do not edit `buildSrc`/Gradle Wrapper/`build.gradle.kts` between rounds, change `reportTag`, switch Java compilers, pass `--rerun-tasks`, or edit the greeting file while testing identical inputs.

### 8.9. Checking exact output bytes with `javac`/`java`

Linux/macOS:

~~~bash
mkdir -p build/manual-classes
javac -encoding UTF-8 -d build/manual-classes \
  src/main/java/demo/ReadReport.java

java -cp build/manual-classes \
  demo.ReadReport build/reports/greeting.txt
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual-classes | Out-Null
javac -encoding UTF-8 -d build/manual-classes src/main/java/demo/ReadReport.java
java -cp build/manual-classes demo.ReadReport build/reports/greeting.txt
~~~

**Exact two-line stdout from Java main:**

~~~text
TAG=LAB
TEXT=Hello cache
~~~

The program prints the file with its trailing newline; it prints no Gradle logs. Both the Java source and task code use Java 17 APIs, yet **you can only verify the build-logic task actually works** via the Gradle Wrapper in a proper JDK environment, whereas `javac` on `ReadReport` verifies only the file reader.

### 8.10. Changing an input and proving invalidation

On Linux/macOS, change `config/greeting.txt` to:

~~~text
Hello changed
~~~

Then:

~~~bash
./gradlew renderGreeting --build-cache --no-configuration-cache
java -cp build/manual-classes demo.ReadReport build/reports/greeting.txt
~~~

Expected Java stdout:

~~~text
TAG=LAB
TEXT=Hello changed
~~~

Because input file bytes changed, `:renderGreeting` cannot reuse `Hello cache`'s output. On a cache already holding an entry for the new inputs, the task can report `FROM-CACHE` with the new output; what matters is that **the artifact matches current inputs**, not being forced to see `EXECUTED`.

You can also change the input value with `-P`:

~~~bash
./gradlew renderGreeting -PreportTag=CI \
  --build-cache --no-configuration-cache
~~~

While the file still contains `Hello changed`, output becomes:

~~~text
TAG=CI
TEXT=Hello changed
~~~

`tag` is `@Input`, so Gradle knows to invalidate/match the corresponding cache key. The result may execute or hit an existing entry created earlier with that exact tag.

## 9. Diagnosing cache misses in custom tasks

The lab has `@CacheableTask`, yet seemingly harmless changes can still cause misses:
- Modifying `buildSrc/GreetingReportTask.java` changes the action classpath/fingerprint.
- Adding a `doLast { ... }` to a cacheable task changes the action implementation.
- Changing `tag`/`reportTag`.
- Changing `config/greeting.txt` bytes.
- Renaming the `getReportFile` output property or adding another input.
- Moving the source input to another path when path normalization/relative filename differs.
- Switching compiler/Gradle version or library plugin implementation.

### Inspecting keys and fingerprints of the task itself

~~~bash
./gradlew renderGreeting --build-cache \
  --no-configuration-cache \
  -Dorg.gradle.caching.debug=true \
  --info --console=plain
~~~

Re-run with `-PreportTag=CI` and compare input values. You do not need to delete the cache to see keys. Log outputs may expose paths/configs: review before pasting into public tickets.

### Cache miss because the underlying task is ineligible

`@CacheableTask` is only an opt-in. Gradle can still disable caching if:
- Task outputs are not properly declared.
- Gradle cannot fingerprint the task implementation.
- Overlapping outputs exist.
- Task type/plugin declares caching disabled.
- An `outputs.doNotCacheIf` predicate returns `true`.
- Caching is disabled build-wide with `--no-build-cache`.
- Validation problems block task optimizations.

If a custom task **lacks** `@CacheableTask`, it does not become cacheable merely from having `@OutputFile`. `outputs.cacheIf(...)` can opt in conditionally, yet do so only when confident the task is deterministic/relocatable and tests verify proper reuse.

## 10. How to disable Build Cache with the right scope

### 10.1. For a single run: `--no-build-cache`

~~~bash
./gradlew :app:compileJava --no-build-cache
~~~

Useful when comparing compilation without restoring outputs from cache. **Can still be `UP-TO-DATE`** if existing workspace outputs are valid, because this flag disables Build Cache rather than up-to-date checking.

To force real execution:

~~~bash
./gradlew :app:compileJava \
  --no-build-cache --rerun-tasks
~~~

`--rerun-tasks` bypasses up-to-date checks and Build Cache reuse for tasks in the invocation; it can force prerequisite tasks to re-run and take considerable time. It **does not disable Configuration Cache**: add `--no-configuration-cache` if you also need to test the configuration path.

### 10.2. Forcing **one specific task** to re-run with `--rerun`

Current Gradle provides the built-in `--rerun` task option:

~~~bash
./gradlew :app:test --rerun
~~~

Use when you want to re-execute a specific task without forcing all prerequisite tasks like `--rerun-tasks`. Use only with tasks/plugins/Gradle versions supporting this built-in option; check `./gradlew help --task test` if unsure.

This is a **diagnostic** tool, not meant as a CI default on every task without real need.

### 10.3. Conditionally disabling task output caching: `doNotCacheIf`

In the **section 8 lab**, you can add to root `build.gradle.kts`:

~~~kotlin
tasks.named<GreetingReportTask>("renderGreeting") {
    outputs.doNotCacheIf(
        "Temporary investigation of external state"
    ) {
        true
    }
}
~~~

This only **prevents task output caching for the chosen task** when the predicate is `true`. It does not disable Build Cache for the entire build, delete old entries, affect the dependency cache, or disable Configuration Cache.

**Important:** `doNotCacheIf` affects only **Build Cache**, so the task can still be `UP-TO-DATE` and skip actions. If an input is untracked and artifacts are stale, adding `doNotCacheIf` alone **is not enough**.

When investigating a task relying on unmodeled external state, you can add:

~~~kotlin
tasks.named<GreetingReportTask>("renderGreeting") {
    outputs.doNotCacheIf("External state is not yet modeled") {
        true
    }

    outputs.upToDateWhen {
        false
    }
}
~~~

This is a **temporary configuration**, not a recommended cache policy for the deterministic lab task. `upToDateWhen { false }` forces up-to-date checks to return `false`; combined with `doNotCacheIf`, the task action must execute whenever selected (barring skip conditions). The permanent fix is **declaring all inputs and removing both workarounds**.

### 10.4. `cacheIf` is not magic

`outputs.cacheIf("reason") { predicate }` can enable caching on a task type lacking `@CacheableTask` when the predicate is true. However:
- Never use it on download/deploy/email tasks just because they "take a long time."
- You must verify input/output contracts, determinism, relocatability, and side effects.
- A predicate returning `true` does not make a network service's output deterministic.
- Gradle may still refuse caching due to other constraints/validations.

For custom tasks you write, prefer explicit `@CacheableTask` when caching is safe, or `@DisableCachingByDefault(because = "...")` to document why caching is off by default. `@DisableCachingByDefault` is not a cache-deletion command; runtime build logic can override it under specific conditions.

## 11. When you **should disable caching** instead of chasing 100% hits

| Situation | Why shouldn't outputs be cached? | Solution |
| --- | --- | --- |
| Production deploy, sending email, publishing artifacts | External side effects lie outside file outputs. | Do not cache publish actions; task must run on explicit invocation. |
| Database migrations, HTTP service updates | External state mutates outside Gradle. | Control idempotence/transactions; never treat cache hits as proof the server updated. |
| Tests hitting live APIs with changing data | Output depends on unmodeled time/network. | Separate integration tests; run deliberately; never share-cache results as deterministic. |
| Generators using timestamps/randomness | Identical inputs produce different bytes. | Remove non-determinism or disable caching/up-to-date when unavoidable. |
| Very fast file copy/sync tasks | Cache download/store can cost more than running. | Do not opt in to caching merely because outputs exist. |
| Tasks with secrets not safely fingerprintable | Cache keys/results can leak data or be cross-user unsafe. | Design secret handling/partition caches; never push sensitive outputs remotely. |
| Third-party plugin declares incomplete inputs/outputs | False cache hits. | Scoped `doNotCacheIf` temporarily, file upstream issue, add contract tests. |
| Task currently incompatible with Configuration Cache | Task state fails to serialize/reuse safely. | Temporary `notCompatibleWithConfigurationCache(reason)`; fix task API later. |

Clearly separate **Build Cache** from **up-to-date checks**: a side-effect publish task with a log output file should not be skipped just because the log file did not change. When designing such tasks, omit `@CacheableTask`, avoid fake marker files pretending to represent published state, and use semantics that execute when requested (proper task type and up-to-date policy).

**Never** use `-x test` or `onlyIf { false }` to deal with cache misses: that **skips the task**, which is completely different from running it without reusing outputs. In CI where tests must execute, unconditional skipping creates false positives.

## 12. Disabling Configuration Cache and marking incompatible tasks

### 12.1. One invocation

~~~bash
./gradlew :app:build --no-configuration-cache
~~~

Forces Gradle to reconfigure the build without disabling Build Cache; `:app:compileJava` can still be `FROM-CACHE` when `--build-cache`/`org.gradle.caching=true` is enabled.

You can isolate each layer:

~~~bash
./gradlew :app:build \
  --no-configuration-cache --build-cache
~~~

allows reusing task outputs without reusing configuration state.

Conversely:

~~~bash
./gradlew :app:build \
  --configuration-cache --no-build-cache
~~~

allows reusing configuration while task output Build Cache is disabled. **The two cache layers are independent.**

### 12.2. Diagnosing Configuration Cache misses

~~~bash
./gradlew :app:build --configuration-cache --info
./gradlew :app:build --configuration-cache --info
~~~

If the second run does not print `Reusing configuration cache.`, read the `configuration cache cannot be reused because ...` message and the linked HTML report. Possible causes:
- Build scripts/settings/init scripts/plugin classpaths changed.
- A system property/environment variable read at configuration time changes every run.
- Different CLI task selection.
- Project dependency graph or build logic changed.
- A task holds a non-serializable object or reads `Project` inside `@TaskAction`.
- Build logic intentionally depends on timestamps/dynamic external state during configuration.
- Cache entry was legitimately invalidated when configuration inputs changed.

Do not panic on a "configuration cache miss" and disable `--build-cache`, as it is unrelated.

### 12.3. Reports and temporary warnings

~~~bash
./gradlew :app:build \
  --configuration-cache \
  --configuration-cache-problems=warn
~~~

Warning mode should only be used **during investigation/migration**, never as a permanent ignore flag. Gradle may store entries despite problems, leading to reusing incomplete state and hard-to-spot broken builds. In CI validation, keep the default `problems=fail`.

### 12.4. Task-level Configuration Cache opt-out

In a project with an incompatible legacy task:

~~~kotlin
tasks.named("legacyGenerate") {
    notCompatibleWithConfigurationCache(
        "Reads Project model during task execution"
    )
}
~~~

This is an **illustrative build script snippet**, assuming task `legacyGenerate` exists. Per Gradle docs, when an incompatible task is selected and runs, problems from that task do not necessarily fail the whole build; **the invocation's Configuration Cache entry is discarded** to avoid reusing unsafe state. Other tasks still execute, yet no entry can be kept/reused for graphs containing that incompatible task.

**Do not confuse** `notCompatibleWithConfigurationCache` with `outputs.doNotCacheIf`:
- The former governs **configuration state serialization/reuse**.
- The latter governs **task output caching**.
- If a task fails due to an untracked output-affecting input, `notCompatibleWithConfigurationCache` **does not** fix Build Cache correctness.

### 12.5. Must verify twice

A task may pass when Configuration Cache only **stores**, yet fail on **reuse**. Therefore, functional tests must run the exact task set **twice** with `--configuration-cache` and confirm the second run reuses cleanly with accurate results; to ensure task actions really execute during verification, run with `--rerun-tasks` on the first run per Gradle's guidance.

## 13. Dependency Cache: when stale artifacts/versions fail to update

The Gradle dependency cache resides primarily in Gradle User Home, e.g.:

~~~text
~/.gradle/caches/modules-2
~~~

It stores downloaded artifacts/module metadata and certain dependency resolution results. It **differs** from task output Build Cache: deleting `build/` does not delete the dependency cache.

### 13.1. Typical cases

- Maven SNAPSHOT or a dependency marked `changing` changed bytes while keeping the same version.
- Dynamic version `1.+` has a newer release, yet cached resolution has not hit its TTL.
- Inconsistent repository metadata/artifacts across mirrors/repositories.
- Artifact coordinates were republished against best practices.
- `--offline` uses cached modules without querying servers.

Per current Gradle docs, dynamic/changing modules default to a **24-hour** cache TTL. That is not a rule forcing fixed-version release artifacts to re-download every 24 hours.

### 13.2. `--refresh-dependencies`

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --refresh-dependencies
~~~

Depending on the target:
- Gradle revalidates dependency resolution metadata, dynamic/changing versions, and artifact freshness against configured repositories.
- It may use HTTP HEAD/metadata/checksums to **avoid re-downloading bytes when artifacts are unchanged**.
- It **does not** clean Build Cache or Configuration Cache.
- It **does not** replace dependency locking/verification.
- It should not be enabled on every CI build due to network overhead and masking upstream publishing issues.

To shorten TTL on a configuration when needed, e.g.:

~~~kotlin
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor(
        10, "minutes"
    )
    resolutionStrategy.cacheChangingModulesFor(
        4, "hours"
    )
}
~~~

This is an **optional configuration snippet**. Short TTLs increase network calls without guaranteeing proper repository publishing or artifact integrity. For reproducible builds, prefer fixed versions, dependency locking, and verification.

### 13.3. `--offline` is not a refresh

~~~bash
./gradlew :app:build --offline
~~~

When offline, Gradle uses only dependencies already in cache and fails if required artifacts/metadata are missing. It **does not** check remotes for newer versions. If someone says "I added `--offline` yet dependencies are still old," that is expected.

### 13.4. Diagnostic commands

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath

./gradlew :app:dependencyInsight \
  --configuration runtimeClasspath \
  --dependency some-library

./gradlew :app:build --refresh-dependencies --info
~~~

If CI gets the wrong dependency version, inspect `dependencyInsight` and repository metadata before touching `~/.gradle/caches/modules-2`. Never wipe the global dependency cache over a `JavaCompile` task cache miss without related evidence.

## 14. Remote Build Cache: miss from missing entry or unusable cache?

Local Build Cache and remote Build Cache share the same cache keys, while remote adds factors:
- Network permissions/credentials.
- Server reachability/timeouts.
- Cache read/write policy (CI push, dev pull).
- Incompatible cache namespaces/tenants.
- Server-side retention/pruning.
- Artifact size/bandwidth and cost-effectiveness of hits.
- Remote cache trust/security, integrity, and provenance.

A remote miss may simply mean **nobody pushed that key yet**, not a Gradle bug. Before requesting "clear the remote cache":
1. Is Gradle Build Cache enabled?
2. Are local/remote caches enabled for the right build invocation?
3. Does the consumer have read access and CI have push access?
4. Do producer and consumer cache keys match?
5. Did `buildSrc`/plugins/JDK/source normalization change?
6. Was the entry evicted by retention?
7. Do Build Cache logs show network/auth/timeout errors?
8. Does the artifact hold sensitive data or non-deterministic outputs?

### 14.1. CI pushes, developers pull

Common policy:
- CI on trusted/tested branches can push to the remote cache.
- Developer builds usually **pull**, not push to shared caches.
- Pull requests from untrusted sources should have remote write restricted to prevent poisoning.
- Remote caches hold task outputs: protect access permissions and keep secrets out of artifacts.

Conceptual Settings Kotlin DSL example:

~~~kotlin
import org.gradle.caching.http.HttpBuildCache

buildCache {
    local {
        isEnabled = true
    }

    remote<HttpBuildCache> {
        url = uri(
            providers.gradleProperty("remoteCacheUrl").get()
        )
        isPush = providers.environmentVariable("CI_TRUSTED")
            .map { it == "true" }
            .orElse(false)
            .get()
    }
}
~~~

**This configuration snippet works only when `remoteCacheUrl` and a valid server are supplied.** `remoteCacheUrl`/`CI_TRUSTED` are illustrative conventions; they do not exist automatically. Credentials/certificates/HTTPS/trust must be configured per Gradle HTTP Build Cache docs and organizational policy. Never use `http://` for unprotected shared caches, and never hardcode passwords/tokens. `isPush=false` disables only **remote writes**; reads from remote/local still work when enabled.

### 14.2. When cache poisoning is suspected

If a `FROM-CACHE` output is wrong despite matching cache keys:
1. Immediately stop **pushing** suspected results to remote.
2. Collect cache keys and producer build/Gradle/JDK/plugin IDs (without leaking secrets).
3. Run a control build with `--no-build-cache --rerun-tasks` from identical sources/inputs.
4. Compare output hashes/contents.
5. Search for missed inputs, non-determinism, and task implementation differences first.
6. If evidence points to server-side corruption, contact cache admins to quarantine/invalidate **only the relevant entry or namespace**, without wiping the entire organization's caches.
7. After fixing, add cache correctness tests, tighten remote write permissions, and test cross-machine.

**Never** treat a remote cache as trusted storage for secret files; data governance and access control matter just as much as performance.

## 15. Cases that look like "cache bugs" yet are actually expected behavior

| Observation | Likely valid explanation |
| --- | --- |
| Running `./gradlew build` twice yields `UP-TO-DATE` | Up-to-date checks worked; Build Cache was not needed. |
| `./gradlew clean build` still gets `FROM-CACHE` | `clean` deletes workspace outputs; cache entries remain. |
| `--no-build-cache` yet task is `UP-TO-DATE` | Disabling Build Cache does not disable incremental checks. |
| `--no-configuration-cache` yet `FROM-CACHE` | Two independent caches. |
| `--configuration-cache` succeeded, yet next run reconfigures | A configuration input changed or an incompatibility existed; read reason. |
| `--rerun-tasks` makes builds slower | Forces actions to execute, bypassing optimizations intentionally. |
| `Copy` task always executes / never `FROM-CACHE` | Task may lack caching payoff, and built-in `Copy` is not cached by default. |
| `test` skips in a project missing sources/tests | `NO-SOURCE` is expected. |
| `test` skips due to `onlyIf` | `SKIPPED` differs from `UP-TO-DATE`. |
| `dependencyInsight` shows fixed version unchanged | Dependency graph/version lock unchanged, not a stale task cache. |
| `--offline` keeps using an old module | Offline uses only local cache. |
| Different task outputs despite matching cache key | Likely undeclared input or non-determinism — **serious correctness bug**. |
| Changing checkout path causes misses | `ABSOLUTE` path sensitivity or build logic/env input changed. |
| Plugin upgrade causes widespread misses | Implementation/classloader fingerprint changed legitimately. |

## 16. Why should cache directories not be deleted indiscriminately?

Typical directories:

~~~text
<project>/.gradle/
    configuration-cache/
    internal state per Gradle version

<project>/build/
    classes/
    reports/
    generated/
    task-produced outputs

<Gradle User Home>/caches/
    modules-2/  (dependencies/artifacts)
    build-cache-*/ (configured local task outputs)
    metadata and other internal caches
~~~

**Deleting each directory has different effects:**
- `./gradlew clean`: deletes build outputs of projects with a `clean` task; does not delete Gradle User Home dependencies/build cache.
- Deleting `.gradle/configuration-cache` (only when needed): discards persisted configuration state for that build.
- Deleting a local task-output Build Cache entry: loses `FROM-CACHE` for that entry without fixing undeclared inputs.
- Deleting `modules-2`: forces Gradle to re-resolve/re-download many dependencies and can break offline builds.
- `./gradlew --stop`: stops the daemon; deletes no caches.
- `--refresh-dependencies`: revalidates dependency metadata/artifacts; does not mean "force re-download everything."
- `--rerun-tasks`: forces tasks to execute without deleting cache directories.

If you truly must delete a cache:
1. Identify the exact layer and directory.
2. Ensure no concurrent Gradle process is writing to that directory.
3. Have a backup/provenance record and save errors/logs first.
4. Perform deletion strictly within verified workspace/Gradle User Home paths you control.
5. Delete the **narrowest scope possible**; never delete global caches shared across CI jobs.
6. Retry with fixed flags and test output correctness.
7. If the error recurs, fix task inputs/outputs/configuration instead of repeating deletions.

For current Configuration Cache, Gradle docs note manual invalidation by deleting `.gradle/configuration-cache` in the root build when an untracked input fails to invalidate automatically. **Never** use this trick to cover up a plugin that needs Configuration Cache compatibility fixes.

## 17. CI: leveraging caches while still testing accurately

A practical strategy:
- Developer loop: Build Cache on, Configuration Cache on once build logic is compatible; let Gradle optimize.
- CI build verification: validate source/test outputs without deleting caches arbitrarily.
- Nightly or regression: periodically run a build **without Build Cache** and force critical tasks, comparing artifacts.
- Remote cache: trusted CI push only, developer/PR pull; control write permissions and retention.
- Integration tests against external services: isolate tasks/metadata; avoid caching or revalidate per policy.
- Publish/deploy builds: never treat `FROM-CACHE` on compile/test as proof that server deployment happened.
- Upgrading Gradle/plugins/JDK: expect legitimate misses from implementation fingerprints; re-measure hit rates after warmup.

### A quick CI diagnostic checklist

~~~bash
# Check exact toolchain/build.
./gradlew --version

# 1. Control: disable output/configuration caches and force task actions.
./gradlew :app:build \
  --no-build-cache --no-configuration-cache \
  --rerun-tasks --info --console=plain

# 2. Warm cache: enable Build Cache, keep configuration isolated.
./gradlew :app:build \
  --build-cache --no-configuration-cache \
  --info --console=plain

# 3. Re-test output reuse after clean.
./gradlew :app:clean :app:build \
  --build-cache --no-configuration-cache \
  --info --console=plain

# 4. Test config-cache store then reuse.
./gradlew :app:build --configuration-cache
./gradlew :app:build --configuration-cache
~~~

This is a **playbook for an `:app` project with `build`/`clean` tasks**. Run only where appropriate in CI (it may take minutes or hours depending on project size); it is not an automatic step for every developer build. If external side effects exist, avoid re-running publish/deploy tasks inside uncontrolled pipelines.

**Order matters:** do not run `clean` every time when measuring `UP-TO-DATE`. Use `clean` deliberately when measuring **Build Cache restoration**.

## 18. Testing cache correctness with Gradle TestKit

When you own a custom plugin/task, add functional tests instead of eyeballing logs once.

Test cases to include:
1. Run task the first time; inspect report bytes.
2. Re-run with unchanged inputs: `TaskOutcome.UP_TO_DATE` when the task has proper outputs.
3. Clean and enable Build Cache: `TaskOutcome.FROM_CACHE` when cache is warm.
4. Change `@Input` value: output updates accurately; no stale result reused.
5. Change `@InputFile` bytes: output updates.
6. Run in a **different workspace** with identical relative inputs; verify relocatable cache key and bytes.
7. Add an env var **declared as input**: changing env invalidates.
8. Simulate an undeclared env var: tests should catch wrong reuse before fixing code.
9. Test Configuration Cache twice: first stores, second reuses.
10. Test across the supported Gradle/JDK/plugin version matrix; cache correctness cannot be verified on a single machine alone.

A Java TestKit fixture can check outcomes:

~~~java
BuildResult result = GradleRunner.create()
    .withProjectDir(projectDir.toFile())
    .withArguments(
        "renderGreeting",
        "--build-cache",
        "--no-configuration-cache"
    )
    .build();

TaskOutcome outcome = result.task(":renderGreeting")
    .getOutcome();
~~~

This is a **Java snippet** needing `GradleRunner`, `BuildResult`, `TaskOutcome` imports, fixture files, and JUnit assertions; not a complete test class. For task outcomes, assert `UP_TO_DATE`/`FROM_CACHE` conditionally when setup created the expected cache entry, never expecting `FROM-CACHE` on a cold first run.

### Configuration Cache test

~~~java
GradleRunner.create()
    .withProjectDir(projectDir.toFile())
    .withArguments("renderGreeting", "--configuration-cache")
    .build();

BuildResult second = GradleRunner.create()
    .withProjectDir(projectDir.toFile())
    .withArguments("renderGreeting", "--configuration-cache")
    .build();

assertTrue(
    second.getOutput().contains("Reusing configuration cache.")
);
~~~

This is also a **JUnit TestKit snippet**, assuming `assertTrue` is imported and the fixture is stable. "First run `BUILD SUCCESSFUL`" alone does not prove Configuration Cache reuse. In some cases, run the first pass with `--rerun-tasks` so task actions actually execute and surface configuration-cache violations.

## 19. Decision table: what to disable first?

| Symptom | Check first | Temporary scoped disable | Permanent fix |
| --- | --- | --- | --- |
| `FROM-CACHE` task output is wrong | Artifact hashes, declared inputs/outputs, task implementation. | `--no-build-cache` and `--rerun-tasks` for diagnosis. | Declare missed inputs, ensure deterministic outputs, add tests. |
| Task always misses despite identical source | `org.gradle.caching.debug`, fingerprints, paths. | No need to disable; compare keys. | Remove volatile inputs; fix normalization. |
| Task is `UP-TO-DATE` yet output is wrong | Missing inputs, output ownership, external state. | `--rerun`/`--rerun-tasks`; temporary task `upToDateWhen { false }`. | Proper input/output tracking. |
| Task inherently shouldn't cache (deploy) | Side effects and task type. | `outputs.doNotCacheIf` when needed. | Do not opt in to caching; always-execute/idempotent semantics. |
| Config phase wrongly reused | Untracked config inputs, serialized state. | `--no-configuration-cache`. | Provider APIs; fix CC incompatibilities. |
| A legacy CC-incompatible task | HTML config-cache report. | `notCompatibleWithConfigurationCache(reason)` on task. | Refactor task to serialize/reuse safely. |
| Stale SNAPSHOT/dynamic dependencies | `dependencies`/`dependencyInsight` and TTL/repositories. | `--refresh-dependencies` for one invocation. | Dependency locking/verification; avoid mutable releases. |
| Remote cache misses on CI | Key diff, push/read permissions, retention. | Local-only diagnostic or no remote push. | Configure cache server/policy; stabilize inputs. |
| Cross-machine misses | Absolute paths, toolchains/platforms, file permissions. | No-cache comparison. | Relative path sensitivity, reproducible outputs. |
| Suspected corrupted local config entry | Configuration report/integrity check. | Disable CC for invocation; delete only targeted entry if needed. | Fix serialization/untracked inputs. |

**General rule:** disabling caches is a **problem-isolation experiment or a policy for non-deterministic tasks**, never a substitute for fixing input/output contracts.

## 20. Quick troubleshooting

| Signal | Common cause | Next step |
| --- | --- | --- |
| `--no-build-cache` yet still `UP-TO-DATE` | Up-to-date checks remain active. | Use `--rerun-tasks` if action must execute. |
| `clean` yet `FROM-CACHE` | Build Cache has an entry. | Expected; to test execution use `--no-build-cache`. |
| `--configuration-cache` yet compile still runs | Config Cache does not cache task outputs. | Check `:compileJava` inputs/Build Cache separately. |
| Config Cache does not reuse | Configuration inputs changed or task incompatible. | Read reason/HTML report; do not delete immediately. |
| `Copy` task never `FROM-CACHE` | Not all tasks are cacheable by default. | Do not force caching if unbeneficial/non-deterministic. |
| Generated file contains timestamp | Non-repeatable input/output. | Remove timestamp or scope-disable cache/up-to-date. |
| `buildSrc` change causes widespread misses | Task/action implementation classpath changed. | Expected; re-measure after warmup. |
| Switching workspace causes misses | `ABSOLUTE` path sensitivity. | `@PathSensitive(RELATIVE)` when semantics allow. |
| `FROM-CACHE` serves old report | Missing declared input, shared output collision, bad entry. | No-cache control run, compare artifacts, fix task model. |
| `--refresh-dependencies` skips re-downloading JAR | Gradle revalidated; artifact unchanged. | Expected; verify repo metadata/checksums. |
| `--offline` uses old version | Dependency cache only. | Drop offline; refresh if needed. |
| Result still wrong with Build Cache off | Up-to-date bug or action logic bug. | Rerun action with CC off and inspect. |
| TestKit passes first run, fails on second CC run | Cache entry serialization/reuse incompatibility. | Two-run CC tests; fix task state. |
| Remote cache restores wrong artifact | Producer input contract/non-determinism/poisoning. | Quarantine key/push; compare against trusted no-cache build. |
| Deleting all caches "fixes" temporarily | Masks symptoms, destroys evidence. | Collect key/input diffs; add regression tests. |
| `--stop` does not fix cache miss | Daemon is not Build Cache. | Identify the right cache layer. |

## 21. Cache review checklist for a custom Gradle task

- [ ] Task produces real outputs and declares them with `@OutputFile`/`@OutputDirectory`.
- [ ] Every factor affecting outputs is declared via `@Input`/`@InputFile(s)`/`@Classpath`/`@Nested` matching semantics.
- [ ] `@Internal` is never used to hide real inputs.
- [ ] Files have appropriate `@PathSensitive` without dropping semantically critical path details.
- [ ] Running twice with identical inputs produces identical output bytes.
- [ ] No uncontrolled clocks/randomness/host-specific paths embedded in outputs.
- [ ] No shared output paths across tasks.
- [ ] Build task logic does not vary arbitrarily across machines/CI agents.
- [ ] `@CacheableTask` is used only when outputs are safe to store/restore.
- [ ] Cache entry creation and restoration after `clean` tested.
- [ ] SHA-256/artifact contents compared between cache-hit and no-cache executions.
- [ ] Regression tests exist for external input changes.
- [ ] Side-effect tasks like publish/deploy are never skipped by output caching.
- [ ] Temporary disabling uses task-scoped `doNotCacheIf`, not indefinite build-wide disabling.
- [ ] If always-execute is desired, up-to-date checks and skip rules are accounted for.
- [ ] `--refresh-dependencies` is never used to cure task output cache misses.
- [ ] Configuration Cache tested for both store **and reuse**.
- [ ] `configuration-cache-problems=warn` is never persisted in CI without a remediation plan.
- [ ] Secrets never enter shared cache artifacts or logs.
- [ ] Only trusted CI pushes remotely; untrusted builds never push.
- [ ] When investigating misses, logs/cache keys are preserved before cleaning directories.
- [ ] Gradle Wrapper/JDK/plugin versions follow policy and upgrades are tested.

## 22. Self-check questions

1. **Does `UP-TO-DATE` prove a Build Cache hit?** No, it is a workspace up-to-date check.
2. **How does `FROM-CACHE` differ?** Outputs are restored from Build Cache instead of running the task action.
3. **What does `Reusing configuration cache.` tell you?** Build configuration/task graph state was skipped/reused; it says nothing about task outputs being cached.
4. **Does `--no-build-cache` disable up-to-date checks?** No.
5. **Does `--no-configuration-cache` block `FROM-CACHE`?** No.
6. **When is `--rerun-tasks` used?** To force selected tasks and prerequisites to execute for comparing action paths.
7. **How does `--rerun` differ from `--rerun-tasks`?** Targets a specific task without forcing all prerequisites.
8. **What helps identify why a task cache key differs?** `-Dorg.gradle.caching.debug=true` and comparing fingerprints/Build Scans.
9. **Is task path an input to the Build Cache key?** No; equivalent task implementations/inputs can share results.
10. **Can changing `buildSrc` cause cache misses?** Yes, because the task/action implementation fingerprint changes.
11. **What symptom can a missing input cause?** False `UP-TO-DATE`/`FROM-CACHE` despite an external value change.
12. **What do redundant inputs cause?** Unnecessary misses whenever that input changes.
13. **Why use `@PathSensitive(RELATIVE)`?** Keeps cache keys stable across absolute checkout paths when relative path semantics apply.
14. **Does `@CacheableTask` guarantee a task will be cached?** No; validation, predicates, and output conditions also apply.
15. **Does `outputs.doNotCacheIf` disable up-to-date checks?** No.
16. **To force a task to always run when external state is untracked, what must be handled?** Both Build Cache and up-to-date checks; ideally model the state properly.
17. **Why should deploy tasks never treat cached task outputs as proof of deployment?** Remote side effects lie outside file output snapshots.
18. **Which cache layer does `notCompatibleWithConfigurationCache` disable?** Configuration Cache for graphs containing incompatible tasks.
19. **Is `configuration-cache-problems=warn` suitable as a permanent setting?** No; it risks reusing broken state.
20. **Does `--refresh-dependencies` force re-downloading all JARs?** No; Gradle revalidates and optimizes when artifacts are unchanged.
21. **What does `--offline` do?** Uses only the local dependency cache without querying remote repositories.
22. **What is the default TTL for dynamic/changing versions per docs?** 24 hours, customizable per configuration.
23. **Does `clean` delete Gradle User Home caches?** No.
24. **Does `--stop` delete the Build Cache?** No, it stops the daemon.
25. **Should global caches be deleted before saving logs/cache keys?** No.
26. **Why can a Build Cache hit be wrong even when storage is uncorrupted?** Undeclared task inputs, non-deterministic outputs, or output overlap.
27. **Who should push to the remote cache?** Trusted CI per permission/namespace policy.
28. **What is needed to prove cache relocatability?** Identical logical inputs in two workspaces at different paths, comparing outputs and cache reuse.
29. **Is testing Configuration Cache once enough?** No; test both store and reuse.
30. **In the lab, what does changing `-PreportTag=CI` affect?** Changes the declared `@Input`, invalidates/matches a different cache key, and updates the `TAG` line in the report.

## 23. Official Gradle documentation

- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task cacheability, `@CacheableTask`, local/remote Build Cache, cache conditions.
- [Gradle — Debugging and Diagnosing Build Cache Misses](https://docs.gradle.org/current/userguide/build_cache_debugging.html): control experiments, `org.gradle.caching.debug`, key/input hash comparisons, cascading misses.
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): cache keys, repeatable outputs, stable inputs, why some tasks should not cache.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): up-to-date checks, declared inputs/outputs, path normalization, task validation, and output ownership.
- [Gradle — Common Caching Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html): non-deterministic generators, untracked environment, custom/third-party task pitfalls.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): distinct from Build Cache, task graph reuse.
- [Gradle — Debugging the Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_debugging.html): reason reporting, HTML reports, `notCompatibleWithConfigurationCache`, Problems warnings, and integrity checks.
- [Gradle — Enabling the Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_enabling.html): `--configuration-cache`/`--no-configuration-cache` and invalidation.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): `--offline`, `--refresh-dependencies`, dynamic/changing TTL.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--build-cache`, `--rerun-tasks`, `--rerun`, `--no-configuration-cache`.
- [Gradle — TaskOutputs.doNotCacheIf](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.tasks/-task-outputs/do-not-cache-if.html): conditional disabling of task output caching.
- [Gradle — TaskOutputs.cacheIf](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.api.tasks/-task-outputs/cache-if.html): opt-in caching predicate and cache conditions.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): unique outputs, task input model, safe incremental builds.
- [Gradle — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html): functional tests for Gradle task/cache correctness.
