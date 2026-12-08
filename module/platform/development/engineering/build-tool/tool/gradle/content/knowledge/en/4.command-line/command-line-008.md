# Using offline, refresh-dependencies, and rerun-tasks in the Right Situations

**Topic:** Gradle Build Tool  
**Group:** Command Line

## Learning Objectives

After this lesson, you will be able to:

1. Explain accurately the differences among Gradle's three options **--offline**, **--refresh-dependencies**, and **--rerun-tasks**.
2. Identify whether an issue occurs during **dependency resolution** or **task execution**, instead of adding flags by guesswork.
3. Choose the right command when offline, when dependency metadata is stale, when a SNAPSHOT changes, or when a task reports UP-TO-DATE yet needs to re-run.
4. Practice on a Java 17 project with unit tests and a custom task; observe EXECUTED, UP-TO-DATE, FROM-CACHE, and NO-SOURCE statuses.
5. Know each flag's limits with respect to the build cache, Gradle Wrapper, plugins, network-accessing tasks, CI, and build reproducibility.

**Key principle:** All three flags control **a single Gradle invocation**. They do not replace fixing broken dependencies, declaring task inputs/outputs, configuring repositories, or setting up the environment properly.

## 1. Start with Two Questions: Dependency or Task?

During a build, Gradle performs related activities with distinct mechanisms:

- **Dependency resolution:** determines module versions and fetches metadata/artifacts for libraries or plugins needed by the build. For example, resolving JUnit from Maven Central.
- **Task execution:** runs work such as compileJava, test, jar, or custom tasks. Gradle can skip a task's action when outputs remain valid or retrieve outputs from the build cache.

For any symptom, ask:

- **Missing or suspecting the wrong library version?** Look at the dependency cache, repositories, versions, and online/offline mode.
- **Libraries are fine, yet a piece of work needs to run again?** Look at task inputs/outputs, task status, and --rerun-tasks.

This perspective separates the different caches:

| Data / Cache Type | Purpose | Related Flag(s) |
|---|---|---|
| **Dependency cache** in Gradle User Home | Stores metadata, version-selection results, and downloaded library artifacts | --offline and --refresh-dependencies |
| **Task outputs** in build/ | Holds classes, reports, JARs, and task-generated files | --rerun-tasks affects task execution decisions; clean can delete outputs |
| **Build cache** (local/remote if enabled) | Reuses eligible task outputs when inputs match | --rerun-tasks bypasses retrieving task outputs from cache when forcing execution |
| **Configuration cache** (if enabled and compatible) | Reuses build configuration phase state | Not the primary target of the three flags in this lesson |
| **Gradle distribution used by Wrapper** | Contains the Gradle version selected by the project | Wrapper may need to download before Gradle processes flags |

**Avoid confusion:** The dependency cache holds libraries; the build cache holds task outputs. Deleting build/ does not delete libraries in Gradle User Home. A cached dependency does not guarantee compileJava or test will be skipped; conversely, an UP-TO-DATE task does not mean the dependency cache was refreshed.

## 2. --offline: Use Cached Dependencies Without Network Resolution

### 2.1. Mechanism

When **--offline** is added, Gradle resolves dependencies using data already in the local cache and does not access remote repositories over the network to look up or download new modules. Cached metadata for dynamic versions or changing dependencies can be reused even if it would normally be due for revalidation.

Examples on Linux/macOS:

~~~bash
./gradlew test --offline
./gradlew build --offline
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat test --offline
.\gradlew.bat build --offline
~~~

In the examples, use the **Gradle Wrapper** committed to the project for a consistent Gradle version. `./gradlew` invokes the script on Linux/macOS; on Windows use `.\gradlew.bat`.

If a required dependency has never been fully resolved/downloaded into the active cache, an offline build **fails**. Gradle cannot fabricate a missing library or guess repository contents. Therefore, --offline does not mean "every build always succeeds without internet".

### 2.2. Appropriate Scenarios

- You are on a flight or on a weak connection, the project previously built successfully, and all needed dependencies are present.
- You want to run tests or try a code branch without remote repositories changing dependency resolution results.
- A CI system uses a pre-warmed cache and **intentionally** runs without querying repositories; the pipeline must ensure the cache contents match.

Prepare while online: run the exact tasks you will need offline so Gradle downloads both the metadata **and artifacts** required. Simply running the dependencies task to inspect the dependency tree does not guarantee every JAR needed for compilation/testing is cached. Plugins from the plugin portal, build logic components, and other dependencies must also be present.

### 2.3. Frequently Overlooked Limitations

1. **The Wrapper may need network access before Gradle starts.** If the Gradle distribution declared in gradle/wrapper/gradle-wrapper.properties is not yet on the machine, the gradlew script may need to download it. Gradle's --offline flag does not prevent or replace Wrapper bootstrapping.
2. **Custom tasks can make network calls on their own.** --offline primarily controls Gradle dependency resolution; it is not a firewall rule for every plugin, shell command, API call, or program executed by a task. A task downloading a file over HTTP can still attempt network calls if its code does not honor offline mode.
3. **The JDK/toolchain must be available.** If the build requires JDK 17 and the machine lacks it, automatic toolchain downloading depends on resolver setup and environment. Prepare the JDK before working offline.
4. **Caches are context-dependent.** Another machine, a different Gradle User Home, different repositories, or another Gradle version may lack required cache entries even if another setup built fine.
5. **No verification of latest dependencies.** While offline, Gradle does not check remote updates; with dynamic/changing dependencies, the cached copy may be stale.

**Do not use --offline to fix repository errors or wrong dependency coordinates.** If online resolution fails due to an incorrect group/artifact/version, switching offline only swaps the data source and may mask the real issue with stale cache entries.

## 3. --refresh-dependencies: Re-Verify Dependency State

### 3.1. Mechanism

The **--refresh-dependencies** option (short form **-U**) instructs Gradle to re-run dependency resolution, bypassing the corresponding cache validation windows and verifying needed information from configured repositories:

~~~bash
./gradlew test --refresh-dependencies
./gradlew dependencies --configuration testRuntimeClasspath --refresh-dependencies
~~~

When applicable, Gradle checks metadata, version listings, checksums, and artifacts. **This does not mean every JAR is unconditionally re-downloaded regardless of changes.** Gradle can query remotely and reuse local artifacts whose checksums match; actual network traffic and re-downloaded files depend on the repository and what changed.

You can use -U equivalently:

~~~bash
./gradlew test -U
~~~

### 3.2. When Should You Use It?

- You suspect a **dynamic version** dependency, e.g. 1.+, is returning stale results due to metadata caching.
- A **changing** module (e.g. a properly republished SNAPSHOT) changed in the repository, yet Gradle is still using cached data.
- A repository was misconfigured or missing metadata and has now been fixed, and you need to re-verify current state.
- Dependency resolution seems to diverge between machines/CI and you have already checked repositories, versions, and configurations.

By default, Gradle caches dynamic version and changing module resolutions for a period—typically **24 hours** for each—and builds can override that duration. --refresh-dependencies is a **single-run** option when you genuinely need immediate revalidation, not a substitute for a stable versioning strategy.

### 3.3. What --refresh-dependencies Does NOT Do

- Does not delete build/ like the clean task.
- Does not force compileJava/test to re-run if inputs and outputs did not change. If after re-resolving dependencies the artifacts are identical, tasks can remain UP-TO-DATE.
- Does not fix wrong group/artifact/version coordinates, unregistered repositories, authentication failures, proxy issues, TLS certificates, or access permissions.
- Does not guarantee selecting a newer version if you declared a fixed version and its artifact has not changed.
- Should not be combined with --offline expecting to both forbid networking and fetch fresh remote data; those two goals contradict each other. When refreshing from repositories, run online.

**Good reason to use it:** you just confirmed a repository published a new SNAPSHOT and want to pick it up immediately. **Wrong reason:** tests did not run because they were UP-TO-DATE; in that case, look at --rerun-tasks.

### 3.4. Reproducibility Note

Dynamic and changing dependencies raise the risk that the same commit resolves different artifacts at different times. In CI and releases, prefer explicit versions, dependency locking/verification where appropriate, and disciplined repository governance. Refreshing only helps Gradle re-check data; it does not make an inherently mutable dependency immutable.

## 4. --rerun-tasks: Re-Run Task Actions Even When Outputs Exist

### 4.1. Mechanism

When **--rerun-tasks** is added, Gradle forces execution of tasks in the execution graph, bypassing UP-TO-DATE checks and retrieving task outputs from the **build cache** for those tasks:

~~~bash
./gradlew test --rerun-tasks
./gradlew :app:test --rerun-tasks
./gradlew build --rerun-tasks
~~~

This flag affects **the requested tasks and their dependencies in the execution graph**; it does not mean every task in every project runs. For instance, requesting test causes required compilation steps in the graph to re-execute even if previously UP-TO-DATE, whereas an unrelated deployment task will not run automatically.

Compared to:

~~~bash
./gradlew clean test
~~~

**--rerun-tasks does not delete the entire build/ directory** beforehand. Both aim to re-run build steps, yet they clearly differ in preserving existing output files; clean can delete additional artifacts and affect other tasks. Do not treat the two commands as strictly equivalent.

### 4.2. When Should You Use It?

- You need to verify that a test actually runs and produces stable results without pulling outputs from cache.
- Investigating a flaky task or suspecting incorrect input/output declarations.
- Wanting a real task execution pass to inspect logs, run a profiler, or reproduce a failure that only happens inside the action.
- After updating tooling or environment, wanting to re-run the entire relevant task chain without deleting artifacts via clean.

**Note:** This is a diagnostic measure. If a task reads an undeclared input file causing Gradle to falsely mark it UP-TO-DATE, fixing the input/output model is the long-term solution. Using --rerun-tasks routinely only masks the bug and slows builds.

### 4.3. What --rerun-tasks Does NOT Do

- Does not tell Gradle to download fresh metadata or dependencies from repositories. It still uses the dependency cache under normal rules.
- Does not enable network access if --offline is also set.
- Does not run tasks outside the graph, ignore build failures, or force actions on tasks with no sources or disabled conditions. **NO-SOURCE**, **SKIPPED**, and onlyIf conditions still apply.
- Does not fix broken code/tests or make JUnit tests appear when a project has no tests or test setup.
- Is not equivalent to wiping Gradle User Home caches.

If the problem is "**using an old JAR**", check dependency resolution and consider --refresh-dependencies; if "**tests are UP-TO-DATE and I need them to run again**", consider --rerun-tasks.

## 5. Choosing Flags by Symptom

| Real-World Situation | Suggested Command | Why? | Additional Checks |
|---|---|---|---|
| No internet; previous build already downloaded dependencies | ./gradlew test --offline | Uses existing dependency cache only | Are Wrapper distribution, JDK, plugins, and all artifacts cached? |
| Offline; dependencies were never downloaded | No command can guarantee success | Cache lacks required modules | Connect online to download first or use a pre-populated repo/cache |
| SNAPSHOT on repository just updated; want to check immediately | ./gradlew test --refresh-dependencies | Re-resolves dependency status | Is the changing dependency marked properly? |
| Dynamic 1.+ version not picking up a recently published release | ./gradlew dependencies --refresh-dependencies | Refreshes version-selection metadata | Should you pin/lock versions instead of dynamic ranges? |
| `test` task is UP-TO-DATE but you need to see it re-run | ./gradlew test --rerun-tasks | Bypasses UP-TO-DATE and build cache for executed tasks | Do tests actually exist, configured and not skipped? |
| `compileJava` is UP-TO-DATE despite external input changing | Run --rerun-tasks to diagnose; then fix task inputs | Rerun confirms the symptom; fix config for permanence | Are declared inputs/outputs complete? |
| Just changed a dependency yet `test` stayed UP-TO-DATE | First inspect which dependency actually resolved | Artifact may be unchanged or task unaffected | dependencies, dependencyInsight, --info |
| Need to verify both fresh dependency metadata and real task execution | ./gradlew test --refresh-dependencies --rerun-tasks | Two flags control two separate aspects | Combine only when both needs are justified |
| Want to delete build outputs before rebuilding | ./gradlew clean build | clean deletes outputs managed by the clean task | Not equivalent to clearing dependency cache |
| "Could not resolve" error due to wrong repo/credentials | Fix configuration and permissions first | Flags cannot fix invalid settings | Repositories, proxy, TLS, tokens, and logs |

**Troubleshooting sequence:** read the error message → identify dependency layer vs. task layer → apply **one** flag matching the cause → observe output → fix the root configuration if needed. Do not add all three flags to default CI commands.

## 6. Practice: Java 17 + JUnit 5 + a Task with Output

The following example is designed to observe **both mechanisms**: dependency resolution (JUnit 5) and task execution decisions (writeReport, compileJava, test). The project uses Groovy DSL, Java 17 toolchain, and a properly declared output file.

### 6.1. Setup

You need a suitable JDK to run Gradle, JDK 17 discoverable by toolchains, and a compatible Gradle version. The first run requires network access if the Gradle distribution or JUnit is not cached yet. The example assumes the project already has a Wrapper; if not, run **gradle wrapper** once with an installed Gradle, then use ./gradlew (Linux/macOS) or .\gradlew.bat (Windows).

Structure:

~~~text
gradle-flags-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/Hello.java
    └── test/java/demo/HelloTest.java
~~~

If the Wrapper is not generated yet, you only need settings.gradle, build.gradle, and src/ initially; the Wrapper files will be created afterwards.

**settings.gradle**

~~~groovy
rootProject.name = 'gradle-flags-lab'
~~~

**build.gradle**

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

tasks.named('test') {
    useJUnitPlatform()
}

// Explicit input and output for a task that can become UP-TO-DATE.
def messageProvider = providers.gradleProperty('reportMessage')
    .orElse('Hello Gradle')
def reportFile = layout.buildDirectory.file('reports/flag-demo.txt')

tasks.register('writeReport') {
    inputs.property('reportMessage', messageProvider)
    outputs.file(reportFile)

    doLast {
        def output = reportFile.get().asFile
        output.parentFile.mkdirs()
        output.setText(messageProvider.get() + "\n", 'UTF-8')
        println('Generated: ' + messageProvider.get())
    }
}
~~~

**src/main/java/demo/Hello.java**

~~~java
package demo;

public final class Hello {
    private Hello() {
    }

    public static String message() {
        return "Hello Java 17";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

**src/test/java/demo/HelloTest.java**

~~~java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class HelloTest {
    @Test
    void messageIsStable() {
        assertEquals("Hello Java 17", Hello.message());
    }
}
~~~

**Explanation:** The java plugin provides compileJava, compileTestJava, and test. JUnit is declared for tests and fetched from Maven Central during resolution. The Java toolchain selects JDK 17 for Java tasks managed by the plugin. The writeReport task has an input property and an output file, so it can be marked UP-TO-DATE on subsequent runs if nothing changes. It does not depend on JUnit, so it can be used independently to observe task execution.

### 6.2. Observing When a Task Does and Does Not Re-Run

Run:

~~~bash
./gradlew writeReport --console=plain
./gradlew writeReport --console=plain
./gradlew writeReport --rerun-tasks --console=plain
./gradlew writeReport -PreportMessage="New content" --console=plain
~~~

On the first run, **the line printed by the writeReport action** is:

~~~text
Generated: Hello Gradle
~~~

On the second run, if the output file is intact and no input changed, Gradle typically reports:

~~~text
> Task :writeReport UP-TO-DATE
~~~

When running with --rerun-tasks, the task re-executes its action, producing:

~~~text
Generated: Hello Gradle
~~~

On the last run with -PreportMessage, because the reportMessage input changed, the action runs **without needing** --rerun-tasks:

~~~text
Generated: New content
~~~

The corresponding build/reports/flag-demo.txt file contains a single message line ending with a newline. Other Gradle log lines (elapsed time, task count) are not fixed and are not shown as verbatim stdout.

Takeaway: explicit inputs and outputs let Gradle decide accurately when to re-run; --rerun-tasks simply forces execution for one specific run.

### 6.3. Observing the Dependency Cache with JUnit Tests

First time **while online**:

~~~bash
./gradlew test --console=plain
~~~

With suitable JDK, repository, and network, Gradle downloads and resolves the needed JUnit artifacts, compiles code, and runs tests. **When tests pass, JUnit does not print "test passed" from test code by default**; monitor task status and the test report in build/reports/tests/test/.

Immediately afterwards, try:

~~~bash
./gradlew test --offline --console=plain
~~~

When required dependencies are already in the cache of **that same Gradle User Home**, the offline command can succeed without querying Maven Central. The test task may be UP-TO-DATE; succeeding offline here proves the build can use local dependencies, **not that tests re-executed**.

If you want to **both skip network resolution and force tests to execute again**, run:

~~~bash
./gradlew test --offline --rerun-tasks --console=plain
~~~

The two flags do not conflict: offline governs dependency usage, while rerun-tasks governs task actions. Neither guarantees that custom tasks or plugins will not make network calls of their own.

### 6.4. Observing refresh-dependencies

After the initial online build, run:

~~~bash
./gradlew test --refresh-dependencies --info --console=plain
~~~

Inspect the dependency resolution logs: Gradle can re-check metadata and artifacts in the repository. Because the JUnit versions in the example are pinned and unchanged, refreshing may **not re-download JARs** and the test task can still be UP-TO-DATE. That is expected, not a broken flag.

You can inspect dependency configurations via:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
~~~

These two commands help analyze **which versions were selected and why**; they do not completely substitute for running the test task when priming all artifacts needed for offline use. Using --refresh-dependencies with dependencies refreshes resolution without running tests.

### 6.5. Running the Java Application Separately

Once Java has compiled:

~~~bash
./gradlew classes
java -cp build/classes/java/main demo.Hello
~~~

**The exact output of the Java class** (excluding Gradle logs) is:

~~~text
Hello Java 17
~~~

This confirms that the Java 17 code runs independently of JUnit resolution for test tasks. On Windows, you can likewise run the class from build/classes/java/main with the OS-appropriate classpath.

## 7. Diagnosing with Task Statuses and Logs

Common statuses:

| Status | Basic Meaning | Accurate Interpretation |
|---|---|---|
| **UP-TO-DATE** | Gradle determined inputs/outputs match and no re-execution is needed | Not an error; use --rerun-tasks when forcing execution |
| **FROM-CACHE** | Outputs were retrieved from an eligible build cache | Does not mean dependencies were freshly downloaded from a repo |
| **NO-SOURCE** | Task has no source inputs to process | --rerun-tasks will not conjure missing sources or tests |
| **SKIPPED** | Task was skipped per applicable condition/logic | Check enabled, onlyIf, and task configuration |
| **FAILED** | Task/step failed | Read logs for cause; could be code, dependency, or environment |
| **EXECUTED** (typically shown by a task line with no skip/cache suffix) | Task action actually executed | Does not imply all dependencies were freshly checked |

Useful commands:

~~~bash
./gradlew test --info --console=plain
./gradlew test --stacktrace --console=plain
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew help --task test
~~~

- **--info** adds detail on why tasks ran or were skipped and related activity.
- **--stacktrace** is useful for Gradle/plugin error stack traces; test assertion failures still require reading test reports.
- **dependencies** prints the dependency tree of the target configuration.
- **help --task** shows the task and its supported options.

In multi-project builds, specify the project explicitly to avoid looking at the wrong scope:

~~~bash
./gradlew :service:test --offline
./gradlew :service:dependencies --configuration testRuntimeClasspath --refresh-dependencies
./gradlew :service:test --rerun-tasks
~~~

Commands with :service: are valid only when the project actually has a subproject named service and the corresponding task.

## 8. Common Errors: Identifying Causes and Actions

### 8.1. "Could not resolve" with --offline

**Symptom:** Gradle reports a missing module, metadata, or artifact in the offline cache.

**Possible causes:** Never ran a task needing that artifact while online; newer dependency version; switched Gradle User Home, machine, repository, or plugin; JDK/Wrapper not prepared yet.

**Resolution:** While online, verify repositories and versions and run the needed tasks to download everything; use the right Gradle User Home; then retry offline. Do not try fixing with --rerun-tasks, since that flag only controls task execution.

### 8.2. Same Version Yet Artifact Was Republished

**Symptom:** The repository contains an updated artifact, but the local environment keeps using the old one.

**Resolution:** Verify publishing practices and changing-module policy. For SNAPSHOTs/dynamic versions, use --refresh-dependencies to check updates. For immutable release versions, **do not republish under the same coordinates/version**; publishing a new version is much more reliable. Do not assume refresh automatically fixes broken publishing workflows.

### 8.3. Tests Did Not Run Because UP-TO-DATE

**Symptom:** The test task is UP-TO-DATE, and you want logs from a fresh execution.

**Resolution:** Try --rerun-tasks. If tests report NO-SOURCE, check src/test/java, plugins, and test framework setup. If tests are SKIPPED, inspect task configuration, enabled/onlyIf, and filters. --refresh-dependencies is not a command to force tests to re-run.

### 8.4. Rerun Slows Builds or Errors Persist

**Cause:** Many dependent tasks re-execute, including compilation steps, unable to leverage UP-TO-DATE or build cache normally. If the error is broken code or bad dependencies, re-running still fails.

**Resolution:** Rerun only for diagnostics; fix task inputs/outputs, plugins, or code/tests properly. Do not add --rerun-tasks by default to every pipeline, as it hurts performance and hides improper task configuration.

### 8.5. Refresh Did Not Cause Tests to Re-Run

**Cause:** Metadata was re-checked, yet the resolved artifacts and task inputs did not change. Keeping UP-TO-DATE is therefore still valid.

**Resolution:** If the goal is to re-run tests, consider --rerun-tasks. If the goal is to pick up a different dependency, inspect the dependency tree, version constraints, repositories, and publishing state.

### 8.6. Offline Still Produces Network Activity Elsewhere

**Cause:** Wrapper bootstrapping a distribution, toolchain provisioning a JDK, or a plugin/task/Java process making its own network call outside Gradle dependency resolution.

**Resolution:** Identify which component initiated the request; pre-stage tools and dependencies; configure tasks/plugins to honor offline mode if they support it. Do not treat --offline as an OS-level network blocker.

### 8.7. "Fixing" Every Error with clean, refresh, and rerun Together

**Consequence:** Wastes network and CPU, alters multiple variables at once, obscures the root cause, and discards cache benefits.

**Resolution:** Reproduce with a minimal command, add only the one relevant flag, observe changes, and fix the underlying cause. Combine flags only when two independent needs are verified.

## 9. Applying in CI and Team Workflows

1. **Prefer the Wrapper** and consistent plugin/dependency versions. The Wrapper standardizes Gradle, though it does not freeze every dependency or JDK by itself.
2. **Normally run builds/tests without any of the three flags.** Let Gradle decide what can be skipped, and let the dependency cache reduce network load.
3. **Separate cache strategies.** The dependency cache supports resolution, while the build cache supports task outputs; each has distinct retention and security rules.
4. **Enable --offline conditionally**, only when caches are proactively populated and no remote repositories are needed. An empty cache on a fresh CI runner cannot populate itself offline.
5. **Use --refresh-dependencies selectively** to investigate potentially stale metadata/artifacts; if a pipeline routinely needs refresh to work, fix versioning, repositories, locking, and publishing policies.
6. **Use --rerun-tasks selectively** when real task execution is needed for diagnosis; do not treat it as a substitute for declared inputs/outputs or use it on every CI run.
7. **Keep evidence:** save the exact command, Gradle/JDK versions, task names, dependency coordinates, error messages, and secret-scrubbed logs. This clarifies whether an issue stems from dependency freshness or task-skipping logic.

Example evidence-based decision flow:

~~~text
Tests fail because an artifact cannot be found?
  -> Verify repository + version; when online, consider --refresh-dependencies.

No network and cache is already populated?
  -> Use --offline; if it fails, identify missing dependencies/plugins/toolchain.

Tests are UP-TO-DATE yet must run again?
  -> Use --rerun-tasks for the relevant task.

Need to verify both fresh dependencies and real task execution?
  -> Combine --refresh-dependencies --rerun-tasks while online.

Task gives wrong output due to undeclared inputs?
  -> Fix task inputs/outputs; do not mask the bug long-term with flags.
~~~

## 10. Knowledge Check

**Question 1.** You are preparing a demo for a flight and already ran tests successfully online beforehand. Which flag do you choose, and what components must already be present?

**Question 2.** Module my-lib:1.0-SNAPSHOT was just updated on the repository; your project still uses the old copy. Which flag should you try? Why does it not force re-downloading every JAR?

**Question 3.** The test task prints UP-TO-DATE, yet you want fresh output from a real run. Which flag do you choose? Does it force re-downloading JUnit?

**Question 4.** After running --refresh-dependencies, test is still UP-TO-DATE. Did Gradle do something wrong?

**Question 5.** A task downloads resources over HTTP using custom code. Does --offline guarantee the request is blocked? Why?

**Question 6.** When does combining --offline and --rerun-tasks make sense? When does combining --refresh-dependencies and --rerun-tasks make sense?

**Suggested Answers:**

1. --offline; ensure the Wrapper distribution, JDK/toolchain, plugins, dependency metadata, and required artifacts are present; custom tasks may require separate verification.
2. --refresh-dependencies; Gradle re-validates resolution/metadata and downloads new artifacts only when actually needed.
3. --rerun-tasks; that flag does not refresh dependencies by default.
4. No; refresh handles dependencies, whereas UP-TO-DATE is a task execution decision and may still be valid.
5. No; custom HTTP code inside a task does not necessarily respect Gradle's offline mode.
6. Offline + rerun when re-running against cached artifacts; refresh + rerun when verifying both fresh dependencies **and** forced task execution in one online run.

## Official References

- [Gradle User Manual — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): descriptions of the three flags, task graph, and forcing task execution.
- [Gradle User Manual — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): metadata/artifact caching, offline mode, dynamic/changing dependencies, and refresh.
- [Gradle User Manual — Understanding Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): task inputs/outputs, UP-TO-DATE, and build cache.
- [Gradle User Manual — Adopting the Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_adoption.html): distinguishing the effect of --rerun-tasks when task actions must execute.
- [Gradle User Manual — The Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): how the Wrapper selects and downloads the Gradle distribution.
- [Gradle User Manual — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): managing dependency versions for improved reproducibility.

**Key takeaway:** **--offline** uses the dependency cache instead of updating from repositories; **--refresh-dependencies** re-verifies dependency resolution against repositories; **--rerun-tasks** forces tasks in the graph to re-execute, bypassing UP-TO-DATE and task output caching. Choose flags based on **verified symptoms**, then fix the underlying build cause if needed.