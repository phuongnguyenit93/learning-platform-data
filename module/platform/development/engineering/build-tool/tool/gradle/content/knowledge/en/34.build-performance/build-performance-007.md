# Identifying Build Logic, Script Compilation, and buildSrc Bottlenecks in Gradle

## 1. The Problem: Why Is the Build Still Slow When Tasks Are Fast?

Running `./gradlew :app:classes` may compile only a handful of Java classes—or every task may even report `UP-TO-DATE`—yet the developer still waits several seconds for a result. `javac` or JUnit is not always the culprit: time can go into **Gradle startup**, evaluating `settings.gradle(.kts)`, building and loading **build logic**, **compiling Gradle scripts**, applying plugins, configuring projects, and resolving dependencies prematurely.

This lesson focuses on three distinct cost sources that are frequently lumped together:

1. **Build logic** — Java/Kotlin/Groovy code in scripts, custom tasks, convention/binary plugins, init scripts, and included builds.
2. **Script compilation** — translating `*.gradle.kts` or `*.gradle` into executable/cached scripts; Kotlin DSL is particularly notable on cold builds and when script classpaths change.
3. **`buildSrc`** — a special Gradle build compiled ahead of project build scripts and placed onto those scripts' classpaths; modifying it can trigger broad cache invalidation.

The goal is not “turning off plugins” or “switching Kotlin to Groovy” on a hunch, but gathering **measurable evidence**, isolating the cause, tuning one variable at a time, and preserving build correctness.

### 1.1. Questions to answer

- Is time spent in **startup**, **settings/buildSrc**, **loading/configuration**, or **task execution**?
- Are Kotlin/Groovy build scripts **recompiling**, or just executing configuration logic?
- Does a small change in `buildSrc` break cache reuse across many scripts?
- Are plugins being applied to modules that do not need them?
- Is there eager task realization, filesystem scanning, network calls, or dependency resolution during configuration?
- Is Configuration Cache missing because `buildSrc`/environment/configuration inputs changed?
- Would moving convention plugins into an included `build-logic` build narrow the invalidation scope?
- After optimizing, do **p50/p90 wall-clock** and task outcomes improve across comparable repeated runs?

### 1.2. Never judge from a single run

The first build on a fresh checkout often includes Gradle distribution downloads, dependency/plugin resolution, Kotlin DSL script compilation, `buildSrc` compilation, and daemon warm-up. Subsequent runs reuse caches. Comparing “first run before optimization” with “fifth run after optimization” is **methodologically invalid**.

## 2. Lifecycle Diagram and Where Bottlenecks Sit

An execution can be understood as:

```text
./gradlew :app:classes
      |
      v
Wrapper / Gradle distribution / JVM / Daemon startup
      |
      v
Initialization & Settings scripts
      |
      +--> pluginManagement / included plugin builds
      |
      +--> Gradle automatic buildSrc detection and preparation
      |       compile Kotlin/Groovy/Java build logic when needed
      |
      v
Project build-script classpath construction
      |
      +--> script compilation/cache lookup
      +--> plugins applied and project configuration
      +--> task registration / dependency graph configuration
      |
      v
Task graph calculation
      |
      v
Task execution or avoidance
      +--> UP-TO-DATE / FROM-CACHE / NO-SOURCE
      +--> compileJava / test / resources / packaging
      |
      v
Report, logs and optional cache entry
```

This is a **conceptual model**, not a strict ordering guarantee for every internal operation across every Gradle version. Composite builds and plugins resolved in `pluginManagement` have earlier lifecycles, and the Configuration Cache can skip large portions of configuration when a valid entry exists.

### 2.1. Timing categories in a profile

| Category in Gradle profile | What to check |
| --- | --- |
| **Startup** | Wrapper download, JVM/daemon startup, init scripts, filesystem/OS pressure. |
| **Settings and buildSrc** | Settings evaluation; configuring/compiling `buildSrc`; plugin builds requiring preparation. |
| **Loading projects** | Number of projects, included builds, project discovery. |
| **Configuring projects** | Script compilation/evaluation, plugin application, eager tasks, dependency resolution, filesystem/network reads. |
| **Task execution** | Java/Kotlin compilation, tests, copying, packaging, custom task actions, cache misses. |

**Important:** `buildSrc:compileKotlin` is a task inside the **build logic build**, not `:app:compileJava` of your application. If the profile shows `buildSrc` taking significant time, do not rush to tweak compiler flags on production Java modules.

## 3. Four Sources of Evidence Before Optimizing

### 3.1. Built-in HTML profile: --profile

At the root containing the Gradle Wrapper:

```bash
./gradlew help --profile
./gradlew :app:classes --profile
```

Gradle generates an HTML profile in:

```text
build/reports/profile/
  profile-<timestamp>.html
```

The filename contains a timestamp and exact layout can vary slightly across Gradle versions. Open the HTML file printed at the end of the command and inspect startup, Settings/`buildSrc`, project loading, configuration, and task execution times.

**Limitation:** The profile report is free and convenient, yet it does not show every script compilation step, classloader detail, or method-level CPU cost like a deep profiler. It points to **slow regions**, not necessarily the exact slowest line of Kotlin DSL.

### 3.2. Build Scan / Develocity

```bash
./gradlew help --scan
./gradlew :app:classes --scan
```

When Build Scan support is compatible with your Gradle distribution/plugin and publishing conditions are met, Build Scan reveals the performance timeline, plugin/script applications, configuration breakdown, dependency resolution, task outcomes, Build Cache, and machine/JVM environment.

**Security:** `--scan` can **publish build data to an external or enterprise server**, including project metadata, environment details, and dependencies. Use it only after reviewing privacy policies, consent/configuration, and organizational data rules; for sensitive projects, prefer local HTML `--profile` or an approved Develocity instance.

If a scan shows many modules slowing down on plugin application or configuration-time dependency resolution, you have direct grounds to inspect specific plugins/conventions/Settings code. Never mistake the sum of task execution times for total wall-clock time.

### 3.3. Console diagnostics: --info, --debug, and --stacktrace

```bash
./gradlew help --info
./gradlew :app:classes --info
./gradlew -p buildSrc tasks --all
```

`--info` reveals Kotlin script compilation/cache reuse, plugin resolution, whether `buildSrc` tasks ran or skipped, and why tasks were not `UP-TO-DATE`. Exact log strings **vary across Gradle versions**; never write parsers tied to a single message string.

`--debug` produces massive logs that can contain paths, URLs, and sensitive data; enable it only locally when `--info` is insufficient, never as a CI default. `--stacktrace` helps diagnose **failures**, not CPU profiling.

### 3.4. Gradle Profiler and JVM profilers

Gradle Profiler runs multi-iteration benchmarks with warm-ups and scenarios such as editing a source file or changing an ABI between builds. For plugin/apply or Kotlin script compilation issues hard to pinpoint from profile reports, pair it with **Java Flight Recorder, async-profiler, JProfiler, or YourKit** if authorized.

JVM profiling distinguishes CPU-bound work (type-safe accessor generation, reflection, plugin algorithms) from blocking I/O (filesystem, HTTP repositories). **Do not assume “the Kotlin compiler is slow” just because JVM CPU is high**; check call stacks, profile phases, and a controlled experiment.

## 4. Measurement Method: Hold Conditions Comparable

A reliable measurement set must record:

| Variable | What to fix or record |
| --- | --- |
| Git source | Full commit SHA and working tree status. |
| Gradle | Wrapper distribution version, unchanged between compared samples. |
| Java | Daemon JVM, Java toolchains, vendor/version. |
| Tasks | Exact CLI tasks and flags, e.g., `help` vs. `:app:classes`. |
| Daemon | Cold/warm status, heap, parallel workers. |
| Dependencies | Repositories/versions; whether initial network fetch already occurred. |
| Caches | Kotlin/Groovy scripts, Configuration Cache, task Build Cache, dependency cache. |
| OS/hardware | CPU, disk, RAM, antivirus, container resource limits. |
| Project state | Project count, generated sources, identical inputs. |
| Metrics | Wall-clock time, configuration fraction, cache hit/miss, p50/p90. |

### 4.1. Measure two workflows, not just a single clean build

**Configuration-focused** (lightweight task):

```bash
./gradlew help --no-configuration-cache --profile
./gradlew help --no-configuration-cache --profile
```

**Developer iteration**:

```bash
./gradlew :app:classes --no-configuration-cache --profile
./gradlew :app:classes --no-configuration-cache --profile
```

Running the same command twice back-to-back lets you observe warm-up and cache reuse. Each HTML profile file gets its own timestamp. If Build Cache is enabled, task outcomes may change; record them rather than ignoring them.

**Configuration Cache**:

```bash
./gradlew help --configuration-cache --profile
./gradlew help --configuration-cache --profile
```

If build logic meets requirements, the first run typically stores an entry and the second reuses it. Read the console message/scan to distinguish `Configuration cache entry stored` from `reused`; do not treat fast `:help` execution alone as sufficient proof.

### 4.2. Cold vs. warm: clear definitions

- **Cold daemon:** fresh Gradle JVM; can still reuse dependency/script/build caches on disk.
- **Cold script cache:** Gradle has no compiled script/accessor matching the classpath/inputs.
- **Cold dependency cache:** libraries/plugins have not been downloaded/resolved yet.
- **Cold buildSrc outputs:** build logic classes have not been built/cached yet.
- **Warm steady state:** identical source, Gradle daemon/caches ready; no unexpected network fetches.
- **Change scenario:** controlled edit to one script/convention/class followed by re-execution.

`./gradlew --stop` stops matching Gradle daemons so the next startup costs more, yet **it does not delete compiled Kotlin scripts or dependencies**. Never call a post-`--stop` run “completely cold”.

**Never delete `~/.gradle` to simulate a cold benchmark**: besides script caches, it holds distributions, dependency metadata, local build cache, and data shared across other projects.

### 4.3. Repeat runs and avoid fabricated data

An example of **synthetic numbers for learning analysis**, not measurements from your repository:

| Scenario | Run 1 | Run 2 | Run 3 | Run 4 | Run 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline warm (`ms`) | 1210 | 1180 | 1260 | 1220 | 1190 |
| After refactor (`ms`) | 740 | 730 | 765 | 750 | 745 |

Baseline median is `1210 ms`; post-refactor median is `745 ms`. Relative median reduction is roughly `38.4%`. This is **arithmetic on illustrative data**; never report it as a real Gradle benchmark.

In real measurements, use multiple warm-ups, medians, spread, and CPU/disk utilization. If an improvement is smaller than run-to-run noise, you have no basis for claiming a win.

## 5. Java 17 Program to Compute Median from Sample Timings

This is a standalone Java program for analyzing wall-clock timings already gathered from profiles/CI. It runs without Gradle; code and output are deterministic.

Create **`PerfSummary.java`**:

```java
import java.util.Arrays;
import java.util.Locale;

public final class PerfSummary {
    private PerfSummary() {
    }

    static long median(long[] samples) {
        if (samples.length == 0) {
            throw new IllegalArgumentException("No samples");
        }
        long[] sorted = samples.clone();
        Arrays.sort(sorted);
        int middle = sorted.length / 2;
        if ((sorted.length & 1) == 1) {
            return sorted[middle];
        }
        return (sorted[middle - 1] + sorted[middle]) / 2;
    }

    public static void main(String[] args) {
        // Synthetic measurements, NOT production benchmarks.
        long[] before = {1210, 1180, 1260, 1220, 1190};
        long[] after = {740, 730, 765, 750, 745};

        long b = median(before);
        long a = median(after);
        double saved = 100.0 * (b - a) / b;

        System.out.println("baseline.median=" + b + " ms");
        System.out.println("optimized.median=" + a + " ms");
        System.out.printf(
            Locale.ROOT,
            "median.saving=%.1f%%%n",
            saved
        );
    }
}
```

Run with Java 17+:

```bash
javac --release 17 PerfSummary.java
java PerfSummary
```

Exact stdout:

```text
baseline.median=1210 ms
optimized.median=745 ms
median.saving=38.4%
```

With an even sample count, integer division in `median` truncates `.5`; for precise reporting, use `double` or dedicated statistics. The lab uses **5 samples**, so this issue does not arise.

Do not inject `System.currentTimeMillis()` timers into build-script task actions: instrumenting build logic alters what you are trying to measure. Use external profilers/CI logs or a separate measurement wrapper instead.

## 6. What Cost Is Script Compilation in Gradle?

### 6.1. Both Groovy DSL and Kotlin DSL are code

- **Groovy DSL**: `settings.gradle`, `build.gradle`, `*.gradle`. Gradle compiles and caches Groovy scripts.
- **Kotlin DSL**: `settings.gradle.kts`, `build.gradle.kts`, `*.gradle.kts`. Gradle compiles Kotlin scripts and generates **type-safe accessors** for model/plugin APIs.
- Both execute code during the configuration lifecycle; even a short `build.gradle.kts` can invoke a heavy plugin.
- Both benefit from script compilation caching; altering script classpaths or model definitions can invalidate that cache.

Per the official Kotlin DSL Primer, Kotlin DSL can be slower than Groovy DSL on **first use** (clean checkouts, ephemeral CI) due to Kotlin script compilation. A change in `buildSrc` can also invalidate build-script caches. However, **warm builds** cache differently, and you cannot conclude “Kotlin is always slower than Groovy” from a single cold run.

### 6.2. Type-safe accessors and the plugins block

Kotlin DSL frequently uses:

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

`java { ... }` is a typed accessor contributed by plugins and the model. These accessors are regenerated/recompiled when the script classpath or required model elements change. When plugin declarations/dependencies change frequently, first-run compilation cost stands out more than on cached scripts.

In Groovy:

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

These are **two different build script languages**, yet both configure the same Java plugin and toolchain. Do not paste `id 'java-library'` syntax into a `.gradle.kts` file and mistake a script compile error for a performance issue.

### 6.3. Script compilation vs. script evaluation

Two steps commonly confused:

| Step | Meaning | Typical symptom |
| --- | --- | --- |
| **Script compilation** | Compiling `build.gradle.kts`/`build.gradle` into cacheable executable code. | Prominent on cold builds or classpath changes. |
| **Script evaluation** | Executing the script to apply plugins, register/configure tasks, or eagerly resolve dependencies. | Slow **every time configuration runs**, even when script compilation is cached. |
| **Precompiled script plugin compilation** | Building `*.gradle.kts` under `buildSrc/src/main/kotlin` or an included build. | `compileKotlin` / plugin preprocessing tasks inside the build logic build. |
| **Main source compilation** | `:app:compileJava` or `:lib:compileKotlin` compiling application/library code. | Task execution, not script compilation. |

If `--profile` reports slow configuration **even when warm** while `--info` confirms scripts were reused, the bottleneck is likely **plugin application or eager work**, not the Kotlin DSL compiler.

### 6.4. Cache directories: know what they are, never edit by hand

Gradle stores version-specific script caches inside Gradle User Home. In current versions, internal directories include:

```text
~/.gradle/caches/<gradle-version>/kotlin-dsl/
~/.gradle/caches/<gradle-version>/scripts/
```

`kotlin-dsl` holds compiled Kotlin scripts/accessors and `scripts` holds compiled Groovy scripts. **Never manually delete or modify these files to “optimize”**: Gradle manages caches automatically, and internal layouts change across versions.

## 7. buildSrc: Why Can a Small Change Have Such a Broad Impact?

`buildSrc` is a special build at the **root of the main build**, automatically detected by Gradle:

```text
my-repo/
├── settings.gradle.kts
├── build.gradle.kts
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/kotlin/java-conventions.gradle.kts
├── lib/build.gradle.kts
└── app/build.gradle.kts
```

When `buildSrc` contains Kotlin/Java/Groovy code, Gradle prepares/compiles outputs from this special build and puts them onto the **classpath of all project build scripts**. Because this classpath is shared broadly, changing implementations or dependencies inside `buildSrc` can invalidate **script compilation and configuration caches** across many projects, even projects that do not directly call the modified helper.

Do not think of `buildSrc` as a regular `include(":buildSrc")` subproject, nor assume `buildSrc`'s JAR gets bundled into your application's runtime JAR.

### 7.1. Three separate cost categories from buildSrc

1. **BuildSrc build cost:** Gradle configures `buildSrc`, runs `compileJava`/`compileKotlin`/precompiled plugin tasks, and resolves its dependencies.
2. **Classpath impact:** compiled outputs and dependencies of `buildSrc` enter the main scripts' classpath, potentially invalidating compiled scripts/caches when modified.
3. **Configuration impact:** conventions/plugins execute when applied to modules; if they do eager work, warm configuration stays slow.

Optimizing item 1 alone by shaving `JavaCompile` time **does not automatically solve** items 2 and 3. If `buildSrc` compiles `UP-TO-DATE` yet plugins still scan file trees and resolve configurations every run, you must optimize **when work is performed**.

### 7.2. Do not blame Kotlin for every buildSrc delay

`buildSrc` can be slow because of:
- Plugin dependencies resolving through slow repositories.
- Frequent changes to `buildSrc` sources/classpath.
- Many precompiled script plugins, generated accessors, and Kotlin compilation.
- Custom tasks/plugins doing filesystem/network work during configuration.
- Dependency conflicts and classloader overhead.
- Java/Kotlin compiler daemon startup/caching state.
- Root build having many project scripts needing re-evaluation after a `buildSrc` edit.

Inspect profile phases, task lists, and cache diagnostics before picking a fix. The culprit might be a Maven proxy/mirror or JDK memory, not the number of Kotlin lines.

## 8. Gradle Java 17 Experiment: buildSrc Convention Plugin and Multi-Project

The lab is intentionally compact yet complete enough to:
1. Run a stable build.
2. Observe initial and warm **buildSrc compilation / Gradle script compilation**.
3. Edit a convention plugin to observe invalidation.
4. Migrate to an included `build-logic` build and re-measure under identical conditions.

### 8.1. Directory tree

```text
gradle-perf-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/
│       ├── java/example/build/
│       │   ├── BuildLabel.java
│       │   └── PrintLabelTask.java
│       └── kotlin/
│           └── java-conventions.gradle.kts
├── lib/
│   ├── build.gradle.kts
│   └── src/main/java/example/lib/Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/example/app/Main.java
```

Requirements: a Gradle Wrapper supporting Java 17 and a JDK 17 toolchain. If no Wrapper exists yet, use a compatible Gradle installation to run `gradle wrapper`, commit `gradlew`/`gradlew.bat` and `gradle/wrapper/*`, and use the Wrapper consistently. Never change Gradle versions between profiling runs.

**`settings.gradle.kts`**:

```kotlin
rootProject.name = "gradle-perf-lab"
include(":lib", ":app")
```

**Root `build.gradle.kts`:** can be empty; conventions are applied directly in modules. Use explicit per-module plugins instead of an unnecessary root `subprojects { apply(...) }`.

### 8.2. buildSrc/build.gradle.kts

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    mavenCentral()
}
```

`kotlin-dsl` enables Kotlin-based build logic, Kotlin sources, and precompiled script plugins. `buildSrc` receives appropriate Gradle API/tooling dependencies via the plugin. Although the lab requires no external libraries beyond `kotlin-dsl`'s Kotlin toolchain, Maven Central is needed to resolve compiler/plugin dependencies when caches are cold.

**Do not add `includeBuild("buildSrc")`**: Gradle detects the special root folder automatically.

### 8.3. Java 17 helper inside buildSrc

**`buildSrc/src/main/java/example/build/BuildLabel.java`:**

```java
package example.build;

import java.util.Locale;
import java.util.Objects;

public final class BuildLabel {
    private BuildLabel() {
    }

    public static String label(String module) {
        String normalized = Objects.requireNonNull(module)
            .strip()
            .toUpperCase(Locale.ROOT);
        return normalized + ":JAVA17";
    }

    public static void main(String[] args) {
        System.out.println(label(" app "));
    }
}
```

This Java 17 code uses only the Java standard library and can be compiled/run **outside Gradle**:

```bash
mkdir -p manual-build
javac --release 17 -d manual-build \
  buildSrc/src/main/java/example/build/BuildLabel.java
java -cp manual-build example.build.BuildLabel
```

**Exact stdout:**

```text
APP:JAVA17
```

Running `javac` proves the Java helper compiles, **not that Gradle compiled the precompiled plugin**. Next is the task type using Gradle's API to execute inside the `buildSrc` context.

### 8.4. Custom task type using the Property API

**`buildSrc/src/main/java/example/build/PrintLabelTask.java`:**

```java
package example.build;

import org.gradle.api.DefaultTask;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.TaskAction;

public abstract class PrintLabelTask extends DefaultTask {
    @Input
    public abstract Property<String> getLabel();

    @TaskAction
    public void printLabel() {
        System.out.println("BUILD_LABEL=" + getLabel().get());
    }
}
```

This is a **Gradle task type**, requiring the Gradle API classpath from the build-logic build. It uses `@Input Property<String>` to declare task state, and the task action reads only that property. Because it declares no outputs, this task is not meant to demonstrate `FROM-CACHE`; it exists to contrast **configuration vs. execution** and avoid capturing `Project` inside task actions.

### 8.5. Precompiled script plugin

**`buildSrc/src/main/kotlin/java-conventions.gradle.kts`:**

```kotlin
import example.build.BuildLabel
import example.build.PrintLabelTask

plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.register<PrintLabelTask>("showConvention") {
    label.set(BuildLabel.label(project.name))
}
```

`buildSrc` with `kotlin-dsl` compiles `java-conventions.gradle.kts` into plugin ID **`java-conventions`**. The convention applies `java-library` and the Java 17 toolchain. `tasks.register` avoids eager realization; the label value is computed cheaply when the task is configured, while `@TaskAction` holds no `Project` reference.

**Note:** Even when the plugin simply calls `BuildLabel.label(project.name)`, editing the helper implementation still changes `buildSrc`'s compiled classpath—which is precisely the invalidation scenario we want to observe. In production, prefer `Provider`/`Property` whenever data originates from mutable properties or files.

### 8.6. Library module

**`lib/build.gradle.kts`:**

```kotlin
plugins {
    id("java-conventions")
}
```

**`lib/src/main/java/example/lib/Greeting.java`:**

```java
package example.lib;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Hello, " + name.strip() + "!";
    }
}
```

### 8.7. Application module

**`app/build.gradle.kts`:**

```kotlin
plugins {
    id("application")
    id("java-conventions")
}

dependencies {
    implementation(project(":lib"))
}

application {
    mainClass.set("example.app.Main")
}
```

**`app/src/main/java/example/app/Main.java`:**

```java
package example.app;

import example.lib.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message(" Gradle "));
        System.out.println("JAVA=" + Runtime.version().feature());
    }
}
```

Under Gradle Java toolchain 17, `:app:run` uses a Java 17 launcher and prints:

```text
Hello, Gradle!
JAVA=17
```

`Runtime.version().feature()` returns the major Java version of the JVM executing the app; if invoked manually with a `java` binary on PATH different from the toolchain, the `JAVA=` line will reflect that JVM instead of 17.

### 8.8. Running and verifying the lab

```bash
./gradlew --version
./gradlew -q javaToolchains

./gradlew :app:classes
./gradlew -q :app:showConvention
./gradlew -q :app:run
```

Stdout of `:app:showConvention` alone:

```text
BUILD_LABEL=APP:JAVA17
```

Stdout of `:app:run` alone:

```text
Hello, Gradle!
JAVA=17
```

`:app:classes` prints task logs that vary by cache/JDK/Gradle version, so do not hardcode its full console output. Do not run `java -jar app/build/libs/...jar` since the JAR has no executable main manifest; the `application` plugin provides `run` to execute the main class on the classpath.

### 8.9. Compiling/running production Java sources standalone

The production Java 17 code has no Gradle API dependencies and can run directly on JDK 17:

```bash
mkdir -p manual-app
javac --release 17 -d manual-app \
  lib/src/main/java/example/lib/Greeting.java \
  app/src/main/java/example/app/Main.java
java -cp manual-app example.app.Main
```

When `java` in the shell is JDK 17:

```text
Hello, Gradle!
JAVA=17
```

This manual command **never compiles `buildSrc` or Gradle scripts**, making it useful for illustrating the boundary between application source compilation and Gradle build-logic overhead. If manual `javac` is fast while the Gradle build is slow, inspect profile phases rather than assuming Gradle has a bug.

## 9. Profiling Sequence on Demo A: Knowing What You Measure

### 9.1. Step 1 — cold/warm baseline with help

```bash
./gradlew help --no-configuration-cache --profile
./gradlew help --no-configuration-cache --profile
```

The first run may compile `buildSrc` scripts and resolve Kotlin/compiler dependencies. The second typically reuses `buildSrc` outputs and compiled scripts when nothing changed. Open both HTML profiles and compare `Settings and buildSrc`, `Configuring projects`, and total time.

### 9.2. Step 2 — inspecting buildSrc as its own build

```bash
./gradlew -p buildSrc tasks --all
./gradlew -p buildSrc build --info
```

Exact task names (`compileKotlin`/`compileJava`/precompiled script tasks) depend on plugins and Gradle version; use `tasks --all` to see the real list rather than assuming every Gradle release uses identical names.

`buildSrc build` runs tests if `check`/tests exist; this lab defines no test sources. `UP-TO-DATE` tasks inside `buildSrc` do not prove the main build's configuration was reused, as they operate at different layers.

### 9.3. Step 3 — verifying real task execution

```bash
./gradlew :app:classes --no-configuration-cache --profile
./gradlew :app:classes --no-configuration-cache --profile
```

If `:app:compileJava` is `UP-TO-DATE` yet the whole build stays slow, overhead sits in Settings/`buildSrc`/project configuration. If the profile is dominated by `Task execution` with `JavaCompile` actually running, you have a compile/task issue—do not immediately blame build scripts.

### 9.4. Step 4 — enabling Configuration Cache to compare

```bash
./gradlew :app:classes --configuration-cache --profile
./gradlew :app:classes --configuration-cache --profile
```

A valid entry skips most configuration on the second run. If the second run reconfigures anyway, check Gradle's reported reason (changed input, problems, Gradle version, environment) before changing scripts. **Enabling Configuration Cache can expose incompatibilities in older plugins**; do not override `--configuration-cache-problems=fail` just to force a pass.

### 9.5. Step 5 — changing a single buildSrc file

Make a commit/backup in your lab; edit a **harmless output value** in `BuildLabel.java`—for example, changing the display suffix from `:JAVA17` to `:JDK17`—then re-run the same `help`, `:app:classes`, profile, and cache-reuse checks.

Such an edit can cause:
- `buildSrc` `compileJava` to re-execute.
- The main project's build-script classpath to change.
- Kotlin DSL script compilation/cache entries to invalidate.
- The Configuration Cache entry not to be reused.
- Production `:app:compileJava` to stay `UP-TO-DATE` because application sources and dependencies did not change.

**Do not change plugin versions, Gradle Wrapper, JDK, or other scripts during the same measurement.** Changing multiple variables prevents isolating the cause.

### 9.6. Step 6 — returning to baseline and measuring migration

When comparing against included `build-logic`, keep Java sources, plugin behavior, CLI tasks, Java/Gradle versions, and hardware identical. Run multiple warm iterations plus a controlled convention-logic edit scenario. Never substitute the synthetic numbers in `PerfSummary.java` for real benchmarks.

## 10. Groovy DSL Equivalent for Demo A

You can implement **the same structure** using Groovy scripts/precompiled plugins while keeping `Greeting.java`, `Main.java`, and both `buildSrc` Java helpers identical.

**`settings.gradle`**:

```groovy
rootProject.name = 'gradle-perf-lab'
include 'lib', 'app'
```

**`buildSrc/build.gradle`**:

```groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    mavenCentral()
}
```

**`buildSrc/src/main/groovy/java-conventions.gradle`**:

```groovy
import example.build.BuildLabel
import example.build.PrintLabelTask

plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.register('showConvention', PrintLabelTask) {
    label.set(BuildLabel.label(project.name))
}
```

**`lib/build.gradle`**:

```groovy
plugins {
    id 'java-conventions'
}
```

**`app/build.gradle`**:

```groovy
plugins {
    id 'application'
    id 'java-conventions'
}

dependencies {
    implementation project(':lib')
}

application {
    mainClass = 'example.app.Main'
}
```

`groovy-gradle-plugin` builds precompiled Groovy script plugins located under `src/main/groovy/java-conventions.gradle`. Do not put a `.gradle.kts` file in the Groovy plugin source set and expect the same plugin ID.

Running `./gradlew -q :app:showConvention` and `-q :app:run` still prints:

```text
BUILD_LABEL=APP:JAVA17
```

and:

```text
Hello, Gradle!
JAVA=17
```

To compare cold Groovy vs. Kotlin performance, publish two equivalent builds matching in plugins, tasks, and inputs; **do not merely rename file extensions** and declare Groovy faster, as `groovy-gradle-plugin` and `kotlin-dsl` differ in compilation behavior and warm caching.

## 11. Anti-Patterns That Slow Down Configuration

### 11.1. Eager task creation and realization

**Avoid** when declaring tasks for potential future use:

```kotlin
// build.gradle.kts — conceptual example.
tasks.create("generateReport") {
    group = "verification"
    doLast { println("report") }
}
```

`tasks.create` eagerly creates and configures the task during configuration. In a project with thousands of tasks, creating every task unconditionally adds avoidable cost.

**Use** task configuration avoidance instead:

```kotlin
tasks.register("generateReport") {
    group = "verification"
    doLast { println("report") }
}
```

`tasks.register` returns a `TaskProvider`, allowing lazy configuration. Do not immediately undermine it by calling `tasks.named("generateReport").get()` during configuration.

When configuring tasks by type:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

This snippet applies to projects with the Java plugin and JUnit Platform dependencies. `configureEach` avoids eagerly realizing every task compared to `all { ... }` patterns; the test task itself still executes when in the task graph.

### 11.2. Filesystem scans during project configuration

**Avoid**:

```kotlin
// Executes during configuration, even for ./gradlew help.
val allJavaFiles = fileTree("src/main/java").files
println("JAVA_SOURCE_COUNT=" + allJavaFiles.size)
```

This traverses the file tree during configuration. Across many modules or cold disks, it burns I/O, adds configuration inputs, and hurts Configuration Cache reuse.

**Better** when the real goal is copying inputs:

```kotlin
tasks.register<Copy>("copyJavaSources") {
    from(layout.projectDirectory.dir("src/main/java"))
    into(layout.buildDirectory.dir("copied-sources"))
}
```

Gradle defers file resolution until task execution. Only when `copyJavaSources` is requested is the source tree processed; `./gradlew help` no longer scans Java sources just to print a count. Note this changes behavior from always printing a count to copying files only when requested; if counting is truly required, move it into a dedicated task with declared file inputs.

### 11.3. Dependency resolution during configuration

**Avoid**:

```kotlin
// Resolves the classpath even when no compile/test task runs.
val jars = configurations.getByName("compileClasspath").files
println("JARS=" + jars.size)
```

Every configuration pass resolves dependencies, potentially touching repository metadata, locks, or mirrors—slowing down even `help`.

**Model deferred inputs** on tasks that actually need them:

```kotlin
val compileClasspath = configurations.named("compileClasspath")

tasks.register<Copy>("stageDependencies") {
    from(compileClasspath)
    into(layout.buildDirectory.dir("staged-dependencies"))
}
```

This example assumes a project with the Java plugin and `compileClasspath`. `from` accepts a `Provider`/`Configuration` without touching `.files` during configuration. If a custom task must inspect resolved JARs, declare a file-collection task input and process it inside the task action.

### 11.4. Network/API calls in Plugin.apply

**Avoid**:

```java
// Anti-pattern illustration, not a complete class.
public void apply(Project project) {
    // Calling HTTP directly here can block configuration on every plugin apply.
}
```

`Plugin.apply` runs during configuration. Never perform synchronous network requests, secret reads, shell commands, large directory scans, or huge file parsing inside it.

**Instead**, register a typed task with `Provider` inputs, perform remote calls (when legitimately required) during task execution with timeouts/retries/security controls, and disable caching if external side effects exist. Lazy task registration cannot help if `Plugin.apply` itself still runs heavy work eagerly.

### 11.5. Applying plugins more broadly than needed

`subprojects { apply(plugin = "some-heavy-plugin") }` forces plugin configuration cost on every module even when only a few modules use that capability. Prefer explicit convention plugins applied only where needed. For third-party plugins, inspect the plugin apply timeline in Build Scan; do not label a plugin “heavy” if it is applied once with negligible cost.

### 11.6. Heavy dynamic Groovy logic in large plugins

Groovy DSL scripts are concise, yet **complex plugin implementations** can benefit from statically compiled Java/Kotlin classes or Groovy `@CompileStatic` when dynamic dispatch isn't needed. That does not mean Groovy DSL is an anti-pattern. Rewriting all scripts solely on suspicion without profiling is unfounded.

## 12. buildSrc vs. Included build-logic: Reasons and Trade-Offs

Current Gradle Best Practices generally prefer an **included `build-logic` build** over `buildSrc` for reusable conventions/plugins in large repositories. The primary reason in this context is **classpath and invalidation scope**.

### 12.1. Impact model

**buildSrc**:

```text
buildSrc compile output + its dependencies
               |
               +--> common project build-script classpath
                         |
          +--------------+---------------+
          |              |               |
         :app           :lib             :tools
      script/cache    script/cache     script/cache
```

**included build**:

```text
build-logic plugins
   |
   +--> java-conventions applied in :app, :lib
   |
   +--> publishing-conventions applied only in :lib
   |
   +--> android-conventions applied only in :mobile
```

A change in `buildSrc` can broadly invalidate script and classloader caches. With an included build split cleanly and plugins applied selectively, Gradle can avoid invalidating projects that do not use the modified plugin.

**However:** this is not a blanket promise of “X% speedup upon migrating”. Included builds carry their own configuration/compile overhead, distinct plugin classpaths when modules apply different plugin combinations, and for small, stable repositories `buildSrc` can remain simpler. Measure empirically before and after.

### 12.2. Decision table

| Criterion | `buildSrc` | Included `build-logic` |
| --- | --- | --- |
| Discovery mechanism | Auto-detected when folder sits at root. | Explicit `includeBuild`/`pluginManagement.includeBuild`. |
| Class availability | Placed on every project build-script classpath. | Plugin classes on the classpath only where resolved/applied. |
| Change scope | Can invalidate many scripts/configuration caches. | Can be scoped to plugin/subproject dependencies. |
| Setup cost | Low; convenient for small utilities/prototypes. | Needs its own Settings file and plugin resolution config. |
| Modularizing build logic | Possible, though shared classpath remains broad. | Easy to split plugins into independent subprojects. |
| Settings plugins | Do not assume `buildSrc` is available early for Settings. | Can be included separately in `pluginManagement`. |
| Testing | `./gradlew -p buildSrc check` when tests exist. | `./gradlew -p build-logic check` or corresponding tasks. |
| Sharing across repos | Not directly publishable. | Can publish and reuse plugin artifacts. |

## 13. Migrating the Lab from buildSrc to build-logic

Keep **application/library Java sources**, convention plugin behavior, and tasks unchanged. Relocate the build logic sources:

```text
gradle-perf-lab/
├── settings.gradle.kts
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/
│       ├── java/example/build/
│       │   ├── BuildLabel.java
│       │   └── PrintLabelTask.java
│       └── kotlin/java-conventions.gradle.kts
├── lib/
│   ├── build.gradle.kts
│   └── src/main/java/example/lib/Greeting.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/example/app/Main.java
```

**Root `settings.gradle.kts`:**

```kotlin
pluginManagement {
    includeBuild("build-logic")

    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = "gradle-perf-lab"
include(":lib", ":app")
```

**`build-logic/settings.gradle.kts`:**

```kotlin
rootProject.name = "build-logic"
```

**`build-logic/build.gradle.kts`:**

```kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    mavenCentral()
}
```

**`build-logic/src/main/kotlin/java-conventions.gradle.kts`:** keep the exact plugin script from section 8.5.

**`app/build.gradle.kts` and `lib/build.gradle.kts`:** keep `plugins { id("java-conventions") }` and application/project dependencies unchanged.

Keep `BuildLabel.java` and `PrintLabelTask.java` in `build-logic/src/main/java` so the plugin compiles with its helpers. **This is a new included build, not a `:build-logic` subproject of root.** Declaring `pluginManagement { includeBuild("build-logic") }` makes the plugin ID available early to `plugins {}` in root modules.

### 13.1. A key difference to test during migration

Before migrating, project scripts could write `import example.build.BuildLabel` directly because `buildSrc` classes sat on every script classpath. After moving into an included build, those classes **no longer appear automatically** in every script; only resolved plugin classpaths apply. Expose behavior via convention plugins, extensions, or task types rather than relying on direct `buildSrc` imports.

In our lab, root and module scripts **have no direct imports of `BuildLabel`**, making migration straightforward. In real repositories with hundreds of direct imports, refactoring them is a major part of the migration.

### 13.2. Running a controlled comparison

After migrating, run the exact same workflows:

```bash
./gradlew help --no-configuration-cache --profile
./gradlew help --no-configuration-cache --profile

./gradlew :app:classes --configuration-cache --profile
./gradlew :app:classes --configuration-cache --profile
```

Then edit a small helper or convention plugin just like before. Save report paths, Gradle version, recompiled scripts, and cache reuse logs. **Do not treat the initial transition run (building new files for the first time) as a steady-state benchmark.**

### 13.3. Settings plugin caveat

Gradle Best Practices note an extra nuance: if `build-logic` contains **Settings plugins**, it must be included early in `pluginManagement`, which can affect caching scope. Large systems often isolate a minimal **included build for Settings logic** separate from project convention plugins to curb overhead. Our lab only uses a project convention plugin, so this special case does not apply.

## 14. Groovy DSL for the Included Build Migration

For a Groovy-based Gradle build, root **`settings.gradle`**:

```groovy
pluginManagement {
    includeBuild('build-logic')

    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = 'gradle-perf-lab'
include 'lib', 'app'
```

**`build-logic/build.gradle`**:

```groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    mavenCentral()
}
```

**`build-logic/src/main/groovy/java-conventions.gradle`**: keep the Groovy convention plugin from section 10. Place Java helpers/task types under `build-logic/src/main/java`.

Application and library Java sources stay untouched; `:app:showConvention` still outputs `BUILD_LABEL=APP:JAVA17` and `:app:run` still prints `Hello, Gradle!` and `JAVA=17` under the Java 17 toolchain.

## 15. Why Enabling Configuration Cache Doesn't Automatically Fix Bad Build Logic

`--configuration-cache` saves the task graph/configuration state so future runs can skip configuration. That helps significantly even with unoptimized configuration code, yet:

- The cache entry is keyed on build configuration inputs (Settings, scripts, `buildSrc` code, included builds, files/env values).
- Modifying `buildSrc` or build scripts invalidates the entry, forcing the configuration phase to run again.
- Plugins and task actions must satisfy serialization, `Project`-reference, and external-input requirements.
- Network calls and side effects remain correctness and reproducibility hazards.
- Ephemeral CI agents may not reuse a local Configuration Cache like a developer workstation without a supported caching strategy.

**Do not hide errors from the Configuration Cache by ignoring inputs.** If a configuration-time file changes on every commit, design the task to read it **lazily** when needed, or wire it through a task input `Provider`.

### 15.1. Configuration-time file read vs. Provider

**Eager**:

```kotlin
// Build script reads the file during configuration even if no task needs it.
val policyText = file("policy.txt").readText()
```

**Deferred**:

```kotlin
val policy = providers.fileContents(
    layout.projectDirectory.file("policy.txt")
).asText
```

The `Provider` can be wired to a task's `@Input Property<String>`. Calling `policy.get()` immediately at the top level of the script reads it at configuration time again—losing the deferral benefit.

Gradle instrumentation tracks many configuration-time reads, so you should not claim every `file.readText()` causes a stale cache. Still, eager reads add overhead and make changes to that file invalidate the cache entry; a deferred `Provider` narrows the blast radius.

### 15.2. Task actions should not capture Project

**Avoid**:

```kotlin
tasks.register("badAction") {
    doLast {
        println(project.name) // Task action accesses Project at execution time.
    }
}
```

Inside a task action, `Project` is a build-model object incompatible with Configuration Cache serialization and isolated execution contracts. Pass data through typed `@Input Property` fields instead. `PrintLabelTask.java` in our lab demonstrates this: `project.name` is resolved during configuration, and `@TaskAction` reads only `getLabel().get()`.

## 16. Build Cache vs. Configuration Cache vs. Script Cache

| Cache type | Purpose | What happens when `buildSrc` is edited? |
| --- | --- | --- |
| **Script compilation cache** | Reuses compiled Kotlin/Groovy build scripts and accessors. | Classpath/script changes can require recompilation. |
| **Configuration Cache** | Reuses project/task graph configuration. | `buildSrc` sources/outputs are configuration inputs and can invalidate entries. |
| **Task Build Cache** | Reuses cacheable task outputs when input keys match. | Task implementation classpath may change; app `JavaCompile` does not necessarily invalidate. |
| **Dependency cache** | Reuses downloaded JARs/POMs/metadata. | Re-resolves only per metadata policy or dependency changes. |
| **Incremental compilation** | Compiles affected portions of build logic or app code. | ABI vs. implementation-only changes behave differently per compiler. |
| **Daemon** | Reuses Gradle JVM/classloading/JIT. | Restarting the daemon does not wipe script caches. |

`:app:compileJava UP-TO-DATE` does not prove Configuration Cache reuse. `Configuration cache entry reused` does not prove app `JavaCompile` hit `FROM-CACHE`. **Always name the exact cache layer** when diagnosing issues.

## 17. Symptom → Investigation Area Matrix

| Measured symptom | Likely slow area | Next test to run |
| --- | --- | --- |
| Fresh checkout very slow, second run fast | Gradle Wrapper/deps, Kotlin/Groovy script compilation, `buildSrc` compile. | Warm up identical tasks, inspect profile/`--info`, avoid changing multiple inputs. |
| `help` slow even when tasks are up-to-date | Settings/`buildSrc`/configuration, plugin apply. | `help --profile` and Build Scan configuration breakdown. |
| Every `buildSrc` edit recompiles many scripts | Shared script classpath/caches invalidated. | Edit only `buildSrc`, compare cache logs, test included build migration. |
| `:app:compileJava` re-runs constantly | Sources/generated code/toolchain/task inputs or Build Cache key. | `--info`, task outputs, input fingerprints. |
| `buildSrc:compileKotlin` slow when cold | Precompiled plugin/script Kotlin compilation, dependencies. | `-p buildSrc build --info`, compiler profiling, dependency resolution. |
| `buildSrc` `UP-TO-DATE` yet Configuring projects high | Plugin `apply`, eager tasks, file/network I/O. | Build Scan plugin applications, remove eager work. |
| Build Scan shows high “Dependency resolution during configuration” | Early `configurations.*.files`/`resolvedConfiguration` calls. | Search build logic and convert to deferred task inputs. |
| Configuration Cache always misses | Dynamic env/file/Settings/`buildSrc` inputs, incompatible plugins. | Read Gradle invalidation reasons and requirements report. |
| Warm daemon fast yet fresh CI runner slow | Unpersisted disk caches/Gradle dist/plugins. | Review CI cache policy, separate setup time, measure isolated stages. |
| Migrating to included build showed no gain | Overly broad convention plugin, shifting plugin combinations/classpaths, eager tasks remain. | Re-profile and narrow plugin scopes appropriately. |
| Java app runs fast outside Gradle, slow inside Gradle | Startup/config/script/plugin overhead or extra Gradle tasks. | Compare standalone run vs. full build profile. |
| High CPU in Kotlin compiler process | Script/precompiled plugin compilation or `buildSrc` sources. | JFR/Gradle Profiler, check `buildSrc` changes. |
| Low CPU yet high wall-clock | Blocking I/O, network, file locks, daemon startup. | Build Scan stages, network/mirror/antivirus checks. |
| Memory/GC spikes during configuration | Plugin object graphs, eager task realization, heap pressure. | JVM profiler/JFR and reduce eager configuration. |

## 18. Layer-by-Layer Debug Checklist

### 18.1. Startup

- [ ] Was the Gradle Wrapper downloaded before measuring steady state?
- [ ] Is Daemon warm/cold state clearly recorded?
- [ ] Do user/CI init scripts perform I/O or network calls?
- [ ] Are JDK and JVM options identical across compared runs?
- [ ] Are disk/antivirus/container CPU quotas throttling execution?

### 18.2. Script compilation

- [ ] Is this a first-time compilation of `build.gradle.kts`/`settings.gradle.kts`?
- [ ] Did script classpaths or plugin versions change between runs?
- [ ] Are Kotlin DSL type-safe accessors regenerating due to model/classpath changes?
- [ ] Did `buildSrc` code/metadata change even though app sources did not?
- [ ] Do `--info`/profile/JVM profiler outputs support the hypothesis?

### 18.3. buildSrc

- [ ] Do you treat `buildSrc` as a special root build rather than a regular subproject?
- [ ] Are build-logic compile tasks actually executing or `UP-TO-DATE`?
- [ ] Are `buildSrc` repositories/plugins fetching dependencies over the network?
- [ ] Are helpers separated into properly scoped convention plugins?
- [ ] Are direct helper imports in project scripts inflating classpath coupling?
- [ ] Did you test included `build-logic` on a separate branch/fixture against the same baseline?

### 18.4. Configuration

- [ ] Are plugins applied only where needed?
- [ ] Are `tasks.register`/`configureEach` used instead of eager `create`/`all` where appropriate?
- [ ] Is configuration free of dependency resolution?
- [ ] Is `Plugin.apply` free of broad file scans and network calls?
- [ ] Do task actions consume typed `Property`/`Provider` inputs?
- [ ] Is Configuration Cache usable/reusable without becoming stale?

### 18.5. Task execution

- [ ] Is real time actually in `compileJava`, `test`, code generation, or packaging?
- [ ] Are task inputs/outputs declared completely for `UP-TO-DATE`/`FROM-CACHE`?
- [ ] Are parallel workers matched to the hardware?
- [ ] Are you avoiding optimizing script compilation when tests/network are the bottleneck?

## 19. Common Errors and Remedies

| Error / observation | Possible cause | Remediation |
| --- | --- | --- |
| `Plugin [id: 'java-conventions'] was not found` | Plugin file in wrong source set, missing `kotlin-dsl`/`groovy-gradle-plugin`, or included build not registered. | Check `src/main/kotlin/*.gradle.kts`/`src/main/groovy/*.gradle` and root Settings. |
| `Unresolved reference: java` in plugin script | Java plugin not applied in `plugins {}` / missing type-safe accessors. | Apply `java-library`, then configure `JavaExtension`. |
| `NoSuchMethodError` applying plugin | Gradle/plugin/`buildSrc` classpath version conflict. | Check compatibility before wiping caches. |
| `compileKotlin` unexpectedly slow | Kotlin compiler dependencies, K2 compatibility, cold daemon, large plugin sources. | Profile `buildSrc` separately, verify Gradle/Kotlin versions. |
| Editing `buildSrc` causes project cache misses | Shared script classpath changed. | Confirm with controlled edit + profile; split into included build if beneficial. |
| `--configuration-cache` fails | Plugin/tasks capture `Project` or use unsupported configuration ops. | Use `Provider`/`Property`; read CC report. |
| `Configuration cache entry cannot be reused` | New/changed inputs (env, file, `buildSrc`, properties, settings). | Inspect invalidation reason; never fake-ignore inputs. |
| `tasks.register` used yet tasks remain eager | Code calls `get()`, `tasks.all`, or plugin mutates eagerly. | Use `TaskProvider`/`configureEach`; measure task realization. |
| `--profile` doesn't show slow method | HTML report stops at phase/task granularity. | Use Build Scan / Gradle Profiler / JFR. |
| Build Scan failed to generate | Policy/consent, plugin setup, or network failure. | Use `--profile` offline; never force build-data uploads. |
| `:app:run` fails with Java class version error | Gradle/JDK toolchain/runtime mismatch. | Check `./gradlew --version`, `javaToolchains`, JDK compatibility matrix. |
| `java -jar` reports no main manifest | App JAR lacks an executable `Main-Class` manifest attribute. | Use `./gradlew :app:run` or pass explicit classpath. |
| Manually deleted script cache slowed builds | Cold Kotlin/Groovy script compilation triggered. | Let Gradle manage caches; warm up again. |
| Plugin apply time is tiny yet build is slow | Task execution, startup, or dependency resolution dominates. | Separate phases and re-measure before refactoring. |
| CI 1 fast, CI 2 slow | Differing runner CPU/disk, Gradle User Home, dependencies, or daemon. | Record environment and standardize caching policy. |
| Included build plugin fails to resolve | Missing `pluginManagement.includeBuild` or wrong plugin ID. | Configure Settings and plugin source properly. |
| Project script import of `BuildLabel` breaks after migration | Included plugin does not expose internal classes globally to scripts. | Expose functionality via plugin/extension APIs. |
| `--scan` sent unwanted data | Scan published to external server. | Switch to an approved server or `--profile`. |
| Groovy/Kotlin cold benchmarks diverge | Differing script compilation, plugin builds, and caches. | Measure warm/steady-state on identical tasks with full metadata. |

## 20. Quick Investigation Command Suite

```bash
# 1. Environment:
./gradlew --version
./gradlew -q javaToolchains

# 2. Profile configuration overhead:
./gradlew help --no-configuration-cache --profile
./gradlew help --no-configuration-cache --profile

# 3. Profile actual developer workflow:
./gradlew :app:classes --profile

# 4. Build logic standalone:
./gradlew -p buildSrc tasks --all
./gradlew -p buildSrc build --info

# 5. Inspect plugin/script/dependency logs:
./gradlew help --info

# 6. Cache reuse:
./gradlew :app:classes --configuration-cache
./gradlew :app:classes --configuration-cache

# 7. Optional external/enterprise scan (after privacy approval):
./gradlew help --scan
```

Once migrated away from `buildSrc`, the two `-p buildSrc` commands no longer apply; run `./gradlew -p build-logic tasks --all` and `build` (or equivalent tasks). All examples assume a working Gradle Wrapper and compatible JDK/plugin dependencies.

## 21. Decision Quick-Reference Table

| If you observe | Try first |
| --- | --- |
| High startup | Warm daemon, Gradle/JVM compatibility, init scripts, disk/network. |
| Settings/`buildSrc` high on first run | Warm caches, profile `buildSrc` compilation and plugin dependencies. |
| Settings/`buildSrc` high every run | Check custom Settings logic, `buildSrc` edits, dependency resolution. |
| Repeated Kotlin script compilation | Audit classpaths/scripts/accessors/`buildSrc` invalidation. |
| High project configuration | Plugin applications, eager tasks, network/I/O, premature dependency resolution. |
| High app source compilation | Java compiler / incremental compilation / task cache; don't over-optimize scripts. |
| Cache entry not reused | Inspect Configuration Cache miss reasons; don't disable input tracking. |
| `buildSrc` invalidates broadly | Test included `build-logic`, scope conventions per module, re-measure. |
| Groovy/Kotlin scripts suspected slow | Controlled warm/cold benchmark; don't act on bias. |
| Performance regression after plugin upgrade | Bisect plugin versions with Gradle/JDK/inputs pinned. |
| CI differs from local developer machine | Compare Gradle User Home/caches, daemon, network, runner resources. |
| Build Scan security concerns | Publish only after approval or use local HTML profile. |

## 22. Sustainable Optimization Principles

1. **Profile first**—do not overhaul the Gradle Wrapper or plugin ecosystem before capturing a baseline.
2. **Measure the right workflow**: a fast `help` does not guarantee fast `check`; a single `clean build` does not reflect developer iteration.
3. **Control warm/cold states**, JDK, daemon, dependencies, and caches; collect multiple samples.
4. **Identify the phase** before diving into source code so you optimize the right place.
5. **Favor declarative, lazy configuration**: `tasks.register`, `configureEach`, Providers, and typed task properties.
6. **Never resolve dependencies or scan filesystems early** when no task needs them.
7. **Apply plugins only where genuinely needed**, encapsulating clearly scoped conventions.
8. **Separate build logic from application code**; never let `buildSrc` runtime dependencies leak into the app.
9. **Evaluate `buildSrc` classpath coupling** and test included `build-logic` when invalidation is measurable.
10. **Leverage the Configuration Cache** once plugins/tasks meet requirements, without disabling correctness checks.
11. **Preserve script caches** for warm builds; never wipe all of Gradle User Home over a single warning.
12. **Respect Build Scan security**, auditing all published data.
13. **Prove gains afterward**: identical tasks, environment, and behavior, with p50/p90 improved beyond noise.
14. **If it doesn't help, roll back**; cleaner architecture without speedups may still aid maintainability, but keep the justifications distinct.

## 23. Knowledge Self-Check

1. **`:app:compileJava` is `UP-TO-DATE`, yet the overall build is slow—where is the time?** — Potentially startup, Settings, `buildSrc`, or project configuration, not `JavaCompile`.
2. **Does `--profile` pinpoint individual slow methods in Kotlin DSL?** — No, it mainly breaks down phases/tasks; deeper scans/profilers are needed.
3. **How do script compilation and script evaluation differ?** — Compilation turns scripts into cacheable code; evaluation runs that code to configure the project.
4. **Is `buildSrc` a `:buildSrc` subproject?** — No, it is a special Gradle build at the root.
5. **Can editing a `buildSrc` class invalidate scripts that don't use the helper directly?** — Yes, via the shared script classpath.
6. **Does editing `buildSrc` guarantee all production Java tasks re-run?** — No; task up-to-date and build cache logic are independent.
7. **Why is a cold Kotlin build slower than a warm one on the same source?** — First run pays for script/accessor compilation, plugin/dependency resolution, and JVM warm-up.
8. **Why can `tasks.create` cause slowdowns?** — It eagerly creates and configures tasks even when unused.
9. **Why is top-level `configurations.compileClasspath.files` dangerous?** — It forces dependency resolution during configuration, even for `help`.
10. **Does enabling Configuration Cache automatically fix slow build logic?** — No, entries can miss or plugins may be incompatible; expensive configuration still warrants cleanup.
11. **What changes when migrating `buildSrc` -> `build-logic`?** — Explicit `includeBuild` in Settings and replacing direct helper imports/classpath assumptions.
12. **Which metrics should you report?** — Total wall-clock, phase breakdown, repeated p50/p90, cache reuse, and Gradle/JDK/environment details.
13. **If script compilation is slow, should you delete `~/.gradle/caches`?** — No; deleting caches forces cold recompilation and drops cached dependencies.
14. **Should you publish `--scan` on internal source code?** — Only after verifying data-sharing policies and target endpoints.

**Conclusion:** Finding Gradle build bottlenecks is an exercise in **measuring causes across the lifecycle**, not blindly optimizing whichever task looks biggest. Separate first-time script compilation, repeated script evaluation/configuration, and `buildSrc` compilation/classpath invalidation. Use `--profile` to isolate the phase, Build Scan/Gradle Profiler to dig deeper, and `--info` to spot recompilations and cache reuse. Optimize via lazy task configuration, the Provider API, targeted plugin application, and included `build-logic` where beneficial; then run multi-iteration benchmarks, preserve Java build semantics, and verify real improvements.

### Official Documentation and Reference Tools

- [Gradle — Improve the Performance of Gradle Builds](https://docs.gradle.org/current/userguide/performance.html): baselines, profiling, task/configuration performance, lazy configuration.
- [Gradle — Build Scan and Profile Reports](https://docs.gradle.org/current/userguide/inspect.html): `--scan`, `--profile`, phases, settings/`buildSrc`, and Gradle Profiler.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): `build-logic` included build vs. `buildSrc`, classpath invalidation.
- [Gradle — Kotlin DSL Primer](https://docs.gradle.org/current/userguide/kotlin_dsl.html): compiled scripts, accessors, first-use overhead, and IDE synchronization.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration inputs, `buildSrc`/included builds, reuse.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): `Provider`/`Property` APIs, task action serialization.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `named`, `configureEach`.
- [Gradle — Sharing Build Logic using buildSrc](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): `buildSrc` detection and script classpath.
- [Gradle — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): precompiled script conventions.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): plugin-producing included builds.
- [Gradle — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): version-specific script caches.
- [Gradle Profiler](https://github.com/gradle/gradle-profiler): repeatable benchmarks and change scenarios.
