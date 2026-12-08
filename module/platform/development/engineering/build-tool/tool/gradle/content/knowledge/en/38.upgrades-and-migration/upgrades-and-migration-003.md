# Detecting Deprecations Before Upgrading Gradle

A build reporting **`BUILD SUCCESSFUL`** does not mean it is ready for the next Gradle version. Gradle typically **marks features/APIs as deprecated before removing them or changing their behavior**. On the current version, the build may still succeed; after upgrading the Gradle Wrapper, that same call can turn into a configuration, task execution, or plugin compilation failure. **Checking for deprecations before upgrading** turns a “cross-your-fingers” upgrade into an evidence-backed sequence of changes with clear owners and regression tests.

This lesson belongs to the **Upgrades and Migration** section of *Build Tool Gradle*. It focuses on Gradle's deprecation warning mechanism, collecting diagnostics with **`--warning-mode=all`, `--warning-mode=fail`, Problems Report, and Build Scan**, discovering warnings across all task paths rather than just `help`, determining whether warnings originate from your build logic or third-party plugins, planning fixes before bumping the Gradle Wrapper, and establishing a CI gate. It includes a **runnable Gradle Kotlin DSL + Java 17 + JUnit 5 example** demonstrating a real deprecated task scenario in Gradle 9.x, along with the corrected version, Bash/PowerShell commands, expected output, common pitfalls, and exercises.

**Version context:** official documentation at the time of writing (November 2026) highlights **Gradle 9.9.0**. Several deprecations in the 9.x line are documented to become errors or be removed in **Gradle 10**, while others are slated for **Gradle 11**. Never assume every deprecation is removed in the very next release. On real projects, always consult the *Upgrade Guide* for both your **running version** and **target version**, as well as JDK/plugin compatibility, before upgrading.

## 1. What Is Deprecation and Why Address It Early?

**Deprecation** is a notice that an API, syntax, task, behavior, or feature **is no longer recommended and is scheduled for change or removal**. It is an early signal, not necessarily an error in the running Gradle version.

Conceptual progression:

~~~text
Gradle version X:
  legacy behavior still runs
  => warning: feature deprecated
  => docs guide migration

Gradle version Y (in the future):
  behavior/API removed or changed
  => builds using legacy behavior may fail

Safe migration:
  detect warnings while still on X
  -> find owner and recommended replacement
  -> fix build logic/plugin
  -> test behavior on X
  -> only then test Wrapper upgrade to Y
~~~

Important distinctions:

| Concept | Example | Action Required |
| --- | --- | --- |
| Gradle deprecation | `buildNeeded` task is deprecated in Gradle 9.x | Check Gradle Upgrade Guide; adopt replacement task/workflow |
| Plugin deprecation | Third-party plugin calls a deprecated Gradle API | Upgrade plugin, check changelog; if in-house plugin, fix API call |
| Java `@Deprecated` | Java source uses a deprecated JDK API | Compiler `-Xlint:deprecation`; evaluate Java/JDK migration separately |
| Kotlin/Groovy compiler warning | Script/plugin compiles against a deprecated API | Update build-logic code to the modern API |
| Unwarned breaking change | Internal Gradle API changes, breaking plugin | Run compatibility smoke tests; deprecation audit cannot catch everything |
| Task validation problem | Task lacks `@Input`/`@OutputFile` or has implicit dependency | Fix task model; not every validation problem is a deprecation |
| Configuration Cache problem | Task action accesses `Project` model in wrong lifecycle phase | Fix build logic; some behaviors are simultaneously deprecated |

**A deprecation warning is not a “test failure” by default.** Tasks may finish and produce a valid JAR while printing “Deprecated Gradle features were used ...” at the end of the log. That is upgrade debt that must be recorded.

## 2. Three Primary Sources of Warnings in a Gradle Build

1. **Build scripts/settings/init scripts:** `build.gradle.kts`, `settings.gradle.kts`, `gradle.properties`, init scripts in `~/.gradle/init.d` or CI.
2. **Build logic/plugin code:** `buildSrc`, included build `build-logic`, precompiled convention plugins, Java/Kotlin/Groovy binary plugins, third-party Gradle plugins.
3. **Usage of a task/feature:** CLI invocations or task graphs selecting deprecated tasks/configurations, publication, composite builds, or Tooling API model resolution.

Why is a single `./gradlew help` run insufficient?
- It **mainly exercises settings/configuration** and may never select a deprecated task.
- A plugin may invoke a deprecated API only when `publish`, `test`, `check`, `distZip`, or a custom task executes.
- A deprecation may occur only when an IDE uses the Tooling API to sync the project model, not when CLI runs `help`.
- Release CI and local dev may use different init scripts, environment variables, project properties, or Gradle plugins.

Therefore you must **scan across actual execution paths**, aggregate the warnings and owners, and never treat a single command as proof that “the entire project has zero deprecations.”

## 3. `--warning-mode`: The Most Important Flag

The Gradle CLI provides `--warning-mode=<mode>` with four modes:

| Mode | Display Behavior | When to Use |
| --- | --- | --- |
| `summary` | Hides per-warning details, prints summary at end of build | Default for concise logs |
| `all` | Prints details for warnings Gradle reports via this mechanism | **Pre-upgrade audit/diagnosis** |
| `fail` | Prints warnings and **fails the build if any warning in this system occurs** | **Quality gate** after cleanup |
| `none` | Suppresses warnings and summary | Only rare cases; never use during audits |

This is **Gradle's** warning mode—it does not automatically turn arbitrary `logger.warn` calls from plugins, `javac` warnings, or shell command logs into gateable deprecations. Distinguish the underlying warning/reporting mechanisms.

Bash or PowerShell from the project root:

~~~bash
./gradlew help --warning-mode=all
./gradlew build --warning-mode=all
./gradlew test --warning-mode=fail
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat help --warning-mode=all
.\gradlew.bat build --warning-mode=all
.\gradlew.bat test --warning-mode=fail
~~~

Equivalent Gradle system property:

~~~bash
./gradlew help -Dorg.gradle.warning.mode=all
~~~

Or in `gradle.properties`:

~~~properties
org.gradle.warning.mode=all
~~~

**`org.gradle.warning.mode=all` configures the warning mode; it is not an `@Input` parameter for `JavaCompile` or Java tests.** For temporary per-invocation overrides, CLI `--warning-mode=all` is usually clearer than editing shared properties files.

### Should `warning.mode=fail` Always Be Enabled in the Project?

After cleaning up warnings and achieving a clean baseline, `--warning-mode=fail` makes a strong CI gate. However, if third-party plugins still emit warnings outside your team's control, turning `fail` on globally right away can block every PR. **Triage/fix/upgrade plugins first**, schedule remediation, and only then promote from monitor to gate.

Never use `--warning-mode=none` to “solve” deprecations: it only **hides the signal** without updating APIs or reducing Wrapper upgrade risk.

## 4. Console Summary and What It Really Means

With the default `summary`, you may see only a notice like:

~~~text
Deprecated Gradle features were used in this build,
making it incompatible with Gradle 10.
~~~

This is an **illustrative message format** for Gradle 9.x; wording, documentation links, and the target major version can vary by release. That summary does not tell you:
- Which file and line caused the warning.
- Whether it came from your own code or a third-party plugin.
- Whether the warning fired during configuration or execution.
- Which task must run to reproduce it.
- How many unique deprecation types occurred.

So the next step is always running **the same task invocation** with `--warning-mode=all` and opening the Problems Report rather than guessing from the summary.

**A successful build plus a deprecation summary means “the current build runs, but target major compatibility is unproven.”** Never turn it into a claim that “Gradle 10 is supported.”

## 5. Problems Report in Gradle 9.x

Gradle uses the Problems API to centralize diagnostics, including deprecations. When problems are reported, Gradle can generate a default HTML report at:

~~~text
build/reports/problems-report.html
~~~

This path is normally relative to the **root build**. For included builds, composite builds, or multi-root setups, check the link/path printed at the end of the build rather than assuming one folder holds all reports. If no problems are reported, the report might **not be generated**.

Usage:

~~~bash
./gradlew help --warning-mode=all --console=plain
./gradlew build --warning-mode=all --console=plain
~~~

Locate the `problems-report.html` link in the log and open it in a browser. Inside the report:
- Inspect the **problem group** (e.g., Gradle deprecations).
- Read the **contextual label**, severity, and documentation link.
- Check location/source lines where Gradle captured them.
- Group occurrences by kind rather than looking only at total count.
- Record which task/plugin triggered each one for triage.

Gradle provides `--problems-report` (enabled by default) and `--no-problems-report` to control HTML generation. **Do not pass `--no-problems-report` during a deprecation audit**, as you lose a valuable diagnostic source.

### Stacktrace / Source Location Limits

As of Gradle 9.9, when running `--warning-mode=all` or `--warning-mode=fail`, Gradle attempts to capture source locations for every problem; when a very high volume of problems occurs, it caps stack collection (for instance, a default threshold of 50, reducing trace depth beyond the threshold). Do not expect every occurrence to include a full stacktrace if thousands of warnings fire.

**Do not rely on an obscure internal flag to “force full stacktraces for every deprecation”** as CI policy. Stick to documented mechanisms: `--warning-mode=all`, Problems Report, and Build Scan when permitted.

## 6. Build Scan: A Complementary Audit Tool

The Gradle Upgrade Guide recommends running:

~~~bash
./gradlew help --scan
~~~

and inspecting the **Deprecations view** in the Build Scan if the build publishes scans. Build Scan can correlate deprecations with tasks, sources/plugins, and deeper invocation analytics than console logs.

**Notes:**
- `--scan` / Develocity configuration can **upload build metadata** to a scan service.
- Publishing, terms, and server targets depend on Gradle configuration and organizational policy.
- Never enable it on a public service for repositories with sensitive info without authorization.
- Scanning `help` still does not replace scanning other task paths.

If uploading scans is disallowed, **console `--warning-mode=all` + local HTML Problems Report** remains a valid workflow.

Official sources: [Gradle 9.x Upgrade Guide](https://docs.gradle.org/current/userguide/upgrading_version_9.html) and [Problems API](https://docs.gradle.org/current/userguide/reporting_problems.html).

## 7. Runnable Example: Java 17 + Gradle 9.x Detecting a Deprecated Task

Intentional scenario: a Java 17 project using the `application` plugin with a Java main class and real unit tests. We invoke **`buildNeeded`** to observe its deprecation in Gradle 9.x, then switch to `build` so we no longer depend on a task scheduled for removal in Gradle 10.

### 7.1. Directory Tree

~~~text
gradle-deprecation-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/upgrade/
    │   ├── Greeting.java
    │   └── Main.java
    └── test/java/demo/upgrade/
        └── GreetingTest.java
~~~

This example uses **Gradle 9.9.0** to demonstrate the specific warning; on Gradle 8.x or a future major 10+, do not expect that task/warning to behave identically. Prepare a valid Gradle Wrapper and JDK 17; Maven Central access is needed at least once to resolve JUnit dependencies.

### 7.2. `settings.gradle.kts` — Complete

~~~kotlin
rootProject.name = "gradle-deprecation-lab"
~~~

### 7.3. `build.gradle.kts` — Complete

~~~kotlin
plugins {
    application
}

group = "dev.learning"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass.set("demo.upgrade.Main")
}
~~~

Explanation:
- `application` applies the Java plugin, creating `run`, `test` (via Java plugin), `build`, and `buildNeeded` (a legacy task still present in the 9 line).
- The Java 17 **toolchain** determines the compiler/test JVM per Gradle Java plugin semantics. It does not require the Daemon JVM to be 17 if the Gradle version allows another JDK.
- JUnit BOM `5.11.4` aligns compatible versions; Jupiter + Platform Launcher enable Gradle's `Test` task to run JUnit 5.
- `tasks.test.useJUnitPlatform()` is essential when the test engine is Jupiter.
- This file **does not call any deprecated API itself**. The warning appears when **you select a deprecated task**, clearly illustrating the link between task coverage and warning discovery.

### 7.4. `src/main/java/demo/upgrade/Greeting.java`

~~~java
package demo.upgrade;

public final class Greeting {
    private Greeting() {
    }

    public static String say(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "name must not be blank"
            );
        }
        return "Hello, " + name + "!";
    }
}
~~~

### 7.5. `src/main/java/demo/upgrade/Main.java`

~~~java
package demo.upgrade;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.say("Gradle upgrade"));
    }
}
~~~

### 7.6. `src/test/java/demo/upgrade/GreetingTest.java`

~~~java
package demo.upgrade;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

public final class GreetingTest {
    @Test
    void formatsGreeting() {
        assertEquals(
            "Hello, Gradle upgrade!",
            Greeting.say("Gradle upgrade")
        );
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Greeting.say(" ")
        );
    }
}
~~~

These are complete Java source files. One unit test verifies the return value; the other checks invalid input. They use no deprecated JDK APIs, so warnings in this exercise focus on **Gradle task usage**.

### 7.7. Verifying the Healthy Build on the Current Version

Linux/macOS:

~~~bash
./gradlew --version
./gradlew clean build --warning-mode=all --console=plain
./gradlew run --quiet
~~~

PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat clean build --warning-mode=all --console=plain
.\gradlew.bat run --quiet
~~~

**Exact stdout printed by Java `Main.main()`**:

~~~text
Hello, Gradle upgrade!
~~~

Gradle `test` should run and PASS both tests when dependencies and toolchain are intact. Default test reports are typically at:

~~~text
build/reports/tests/test/index.html
build/test-results/test/TEST-demo.upgrade.GreetingTest.xml
~~~

Executed task counts, download progress, and file metadata depend on the environment and should not be treated as fixed stdout.

### 7.8. Intentionally Running a Deprecated Task

**Only when the Wrapper is a Gradle 9.x release containing this legacy task**, run:

~~~bash
./gradlew buildNeeded --warning-mode=all --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat buildNeeded --warning-mode=all --console=plain
~~~

Gradle 9.x marks usage of `buildNeeded`/`buildDependents` as deprecated. Per the Upgrade Guide, they **will be removed in Gradle 10**. With `--warning-mode=all`, expect a message **meaning** roughly:

~~~text
The buildNeeded task has been deprecated.
It will be removed in Gradle 10.
~~~

This is a **paraphrased summary of the content**, not a guaranteed byte-for-byte quote: Gradle may include a documentation link/location or slightly different wording across patch releases. The run can still report **BUILD SUCCESSFUL** on Gradle 9 because deprecated does not mean removed. If no warning appears in the demo, verify the Wrapper version, whether the task was actually selected, and the Problems Report.

### 7.9. Turning Warnings into a Quality Gate

~~~bash
./gradlew buildNeeded --warning-mode=fail --console=plain
~~~

On Gradle 9.x emitting the deprecated task warning, the invocation **will fail due to the warning-mode gate**, even though `JavaCompile`/JUnit work succeeded. Do not confuse this failure with a Java test assertion failure.

Then use the modern command suited to a single project:

~~~bash
./gradlew build --warning-mode=fail --console=plain
~~~

If no other warnings exist (from plugins, Gradle environment, JDK, or init scripts), this final command should report **BUILD SUCCESSFUL**. This demonstrates removing direct reliance on `buildNeeded` in the demo workflow. With multi-project dependencies, `buildNeeded` has broader semantics; Section 9 covers choosing goal-appropriate alternatives rather than **mechanically swapping it if downstream project tasks are needed**.

### 7.10. Second Run Check: “No Warnings” Is Different from “Tests Didn't Run”

After the first `build`, run:

~~~bash
./gradlew build --warning-mode=fail --console=plain
~~~

Many tasks may report `UP-TO-DATE`. That is normal and does not prove test code just re-executed. If auditing **warnings that only trigger inside task actions**, force execution with:

~~~bash
./gradlew build --warning-mode=all \
    --rerun-tasks --console=plain
~~~

`--rerun-tasks` makes the build slower and is meant for diagnosis on a branch or dedicated CI job. It **does not fix deprecated APIs** and does not replace scanning other task paths like publishing, codegen, or quality checks.

## 8. Why Can `help` Be “Clean” While `buildNeeded` Warns?

In the example:
- `./gradlew help --warning-mode=all`: configures the build without selecting deprecated task `buildNeeded`.
- `./gradlew build --warning-mode=all`: builds/tests/assembles using the modern lifecycle.
- `./gradlew buildNeeded --warning-mode=all`: exercises deprecated Gradle 9.x task usage.
- `./gradlew buildNeeded --warning-mode=fail`: fails when the warning is recorded.

This proves **coverage matters more than repeating the same task**. An audit calling only `help` can miss deprecations inside task actions, Gradle plugin hooks, or rarely invoked deprecated task names.

To audit a real repository, inventory the tasks actually used in the project:
- `help`/`tasks` to inspect configuration.
- `build`, `check`, `test`, and any additional test suites if present.
- `publishToMavenLocal` or safe publication tasks to uncover publishing API deprecations without accidentally publishing to production.
- `jar`/`distZip`/`bootJar`/`shadowJar` if those plugins/applications actually provide them.
- `buildEnvironment`/`dependencies` for resolution checks, though they do not replace a full build.
- `build-logic:build`/`buildSrc` outputs when composite/included builds exist.
- IDE sync if deprecations relate to Tooling API models.

**Do not blindly run guessed task names like `bootJar` or `integrationTest` in projects that do not apply those plugins**; if a task does not exist, that is a “Task not found” error, not a Gradle deprecation.

## 9. `buildNeeded`/`buildDependents`: Understand Behavior Before Replacing

Per the Gradle 9.x Upgrade Guide:
- `buildNeeded` used to build the current project plus all project dependencies it needs across the graph.
- `buildDependents` used to build the current project plus all projects that depend on it.
- Both legacy tasks are deprecated and slated for **removal in Gradle 10** because they conflict with certain build isolation/configuration strategies and are too rigid for real-world use cases.

For a **single project** like the demo, replacing `buildNeeded` with `build` usually matches intent.

For a **multi-project build**:

~~~text
root
  :api
  :service -> dependsOn :api
  :web -> dependsOn :service
~~~

If you want to:
- **Build/test a project and the project dependency artifacts it needs**: run `./gradlew :service:build`; Gradle automatically runs required producer tasks along the dependency graph.
- **Test all projects**: run `./gradlew test` from root if the task selector resolves `test` in the desired projects, or use an explicit lifecycle aggregate task.
- **Verify reverse upstream/downstream impact**: use CI affected-project analysis/impact graphs or an intentional task set rather than assuming `build` equals `buildDependents`.
- **Aggregate test results from project dependencies**: look at Test Report Aggregation when test aggregation is the actual goal.

**Do not claim there is a 1:1 replacement for `buildDependents`.** Gradle docs state there is no direct replacement; choose based on actual goals and verify the resulting task graph.

## 10. Real Deprecation Example: Replacing Build Cache Mutation via `StartParameter`

An anti-pattern in older Gradle build logic:

~~~kotlin
// Legacy settings.gradle.kts or init script — deprecated example.
// DO NOT paste into the Section 7 demo project.
gradle.startParameter.buildCacheEnabled = true
~~~

Per the Gradle 9.x Upgrade Guide, **enabling the Build Cache by mutating `StartParameter` from build logic** is deprecated and slated for removal in Gradle 10. Build logic is not the proper place to “force” CLI caching policy.

Alternative: in `gradle.properties` (only if the team wants caching enabled by default):

~~~properties
org.gradle.caching=true
~~~

Or for a single invocation:

~~~bash
./gradlew build --build-cache
./gradlew build --no-build-cache
~~~

**Explanation:** Build Cache enablement is an invocation or Gradle property choice, not a mutable `StartParameter` scripts should override. This is a **build logic/API** deprecation, not a Java application source issue.

Do not leave both the legacy and modern config in place and claim it is fixed; remove the `StartParameter` mutation or upgrade the library/plugin still executing it.

## 11. Deprecation Example: Dependency Notation via `Project` Object

A legacy pattern (illustrative Groovy DSL, **not** part of the runnable Java 17 project above):

~~~groovy
// build.gradle (legacy Groovy DSL)
def target = project(":library")

dependencies {
    implementation(target) // Deprecated: Project object as notation
}
~~~

Per the Gradle 9.x Upgrade Guide, passing a `Project` object directly as dependency notation is deprecated and will become an error in Gradle 10. The proper explicit dependency syntax is:

~~~kotlin
// build.gradle.kts in a project containing :library
dependencies {
    implementation(project(":library"))
}
~~~

This is a **Kotlin DSL snippet for a multi-project build**; it requires `include("library")` in settings and appropriate dependency configuration. The two styles look similar but differ:
- `project(":library")` inside `DependencyHandler`'s `dependencies` creates a **`ProjectDependency`** via the Gradle API.
- Passing an arbitrary `Project` instance variable as notation is the deprecated behavior.

**Do not fix it by switching to an absolute JAR file path.** That loses variant-aware dependency resolution and task producer metadata.

## 12. Deprecation Example: Parallel Model Building During IDE Sync

Gradle 9.x has a deprecation involving implicit coupling between:
- `org.gradle.parallel`: parallel task/project execution per Gradle semantics.
- `org.gradle.tooling.parallel`: parallel model building when requested by a Tooling API client (commonly IDE sync).

A legacy `gradle.properties`:

~~~properties
org.gradle.parallel=true
~~~

during certain IDE model-building invocations can trigger a deprecation when `org.gradle.tooling.parallel` **is not explicitly set**. The Gradle 9.x Upgrade Guide explains this implicit behavior will no longer be valid in Gradle 10.

If you want both enabled:

~~~properties
org.gradle.parallel=true
org.gradle.tooling.parallel=true
~~~

Or if you do not want parallel Tooling API models:

~~~properties
org.gradle.parallel=true
org.gradle.tooling.parallel=false
~~~

**These are two mutually exclusive alternatives—do not put two `tooling.parallel` values at once.** And do not assume `./gradlew help` always emits this warning; it is documented for **model building** via Tooling API clients. Therefore, test **IDE Gradle Sync** as well.

## 13. Deprecated APIs That Surface Only Inside Task Actions

Gradle 9.x docs list several Gradle model operations deprecated when called **while a task action executes**, such as:
- `Task.getDependsOn()` / `getTaskDependencies()` / `getMustRunAfter()` inside an action.
- `Task.getExtensions()` inside an action.
- Accessing injected `Project`/`Gradle` services inside an action.

These APIs may be valid during the configuration phase yet **violate execution-time isolation** and are expected to become errors in Gradle 10. With Configuration Cache enabled, some cases already surface as **Configuration Cache problems** instead of deprecation warnings.

Illustrative failing snippet:

~~~kotlin
tasks.register("legacyReport") {
    doLast {
        println("Depends on: " + taskDependencies
            .getDependencies(this).map { it.name })
    }
}
~~~

This snippet is **intentionally deprecated**—do not add it to the runnable `build.gradle.kts` from Section 7. It queries the task dependency model during execution.

The proper approach is configuring task input data before the task action, or using typed properties on a custom task:

~~~kotlin
abstract class ReportNames : DefaultTask() {
    @get:Input
    abstract val names: ListProperty<String>

    @TaskAction
    fun report() {
        println(names.get().joinToString(", "))
    }
}

tasks.register<ReportNames>("reportNames") {
    names.set(listOf("compileJava", "test"))
}
~~~

This is a **class + registration snippet** requiring imports for `DefaultTask`, `ListProperty`, `Input`, and `TaskAction` if placed in a standalone file. It **does not query live Gradle models inside the task action**, reading only modeled inputs. In a real project, `names` should be derived from the appropriate contract without confusing a string list with task dependency edges.

### Why Running with Configuration Cache Matters

Gradle is moving toward a model where task actions never touch live `Project`/`Gradle` models. Running:

~~~bash
./gradlew test --configuration-cache
./gradlew test --configuration-cache
~~~

helps uncover **configuration-cache incompatibilities**, though it **does not replace** `--warning-mode=all` for deprecation audits. An issue may appear as a Configuration Cache problem when CC is enabled, while appearing as a deprecation warning when CC is disabled.

For thorough diagnostics, an audit should test **both with and without Configuration Cache** across an appropriate scope.

## 14. A Registered Task Is Not Necessarily a Checked Task

Gradle uses **lazy task registration**. A plugin might register `publishArtifacts` without realizing or executing it when `help` runs. If a deprecated API lives inside plugin code that runs only when the task is realized or executed, auditing `help` will not trigger that code path.

Model:

~~~text
settings evaluation
   -> root/project configuration
      -> task registered lazily
         -> task realized/configured when needed
            -> task action runs if selected
               -> deprecated API may be called here
~~~

Thus, split the audit into layers:
1. **Configuration baseline:** `help`, plugin resolution, settings, root/build logic.
2. **Build/test:** `build`/`test`/`check`.
3. **Packaging/publishing:** tasks actually used by the project, in an environment that cannot accidentally publish to production.
4. **Additional plugins:** lint, codegen, documentation, Docker, native packaging, dependency analysis.
5. **Tooling clients:** IDE sync, composite builds, configuration cache.
6. **CI environment:** trusted env/properties/Java/OS matrix.

If a task has **side effects** (deploy, email, production publish, destructive DB operations), never run it against production just to catch warnings. Use staging/sandboxes, mock endpoints, or safely audit only configuration, noting uncovered execution paths.

## 15. Proper Gradle Wrapper Upgrade Workflow

**Do not change `distributionUrl` to a new major version as soon as the summary prints warnings.** Safe path:

~~~text
A. On the old version
   -> inventory warnings, plugins, tests, JDK compatibility

B. Fix source deprecations / upgrade third-party plugins
   -> re-verify on the current Gradle version

C. Test target Gradle on a dedicated branch
   -> wrapper upgrade, smoke, full suite, and CI

D. Finalize release
   -> commit Wrapper files, docs, CI pins, and rollback plan
~~~

With the Gradle 9.9.0 Wrapper in the example:

~~~bash
./gradlew :wrapper --gradle-version 9.9.0 \
    --distribution-type bin
./gradlew --version
~~~

**This command demonstrates standardizing on 9.9.0, not an unconditional mandate to upgrade every project to 9.9.0.** If coming from Gradle 8.x, read [Upgrading to Gradle 9.0.0](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html) first; several Gradle 8 APIs were removed and cannot run if you jump straight to 9.x.

Gradle Wrapper docs note running the `wrapper` task a **second time** after the Wrapper switches to the new distribution when you need to update wrapper scripts/JAR as well, not just properties. Pair with security review and `distributionSha256Sum` from the official checksum for the real distribution.

**Gradle 9.0+ uses `X.Y.Z` version format in Wrapper properties** (e.g., `9.9.0`); do not write just `9.9` or `9` in the URL expecting the Wrapper to resolve a patch.

For Gradle 10+ once released/trusted and chosen as a target, check the latest version guide before switching.

## 16. Prioritizing Deprecation Fixes by Impact

Not all warnings carry equal risk:

| Severity | Example | Action |
| --- | --- | --- |
| P0 — breaking in target major | Feature docs say “will be removed in Gradle 10,” target is 10 | Fix before upgrading |
| P1 — third-party plugin uses removed API | Critical CI plugin does not yet support new major | Upgrade plugin, find fork/migration plan |
| P1 — build logic corrupts output/graph | Implicit dependencies, cache-unsafe task APIs | Fix task model, add tests |
| P2 — deprecation in rarely run task | Publishing/report/plugin management | Assign owner and dedicated test scenario |
| P2 — removed in a further major | Docs say removed in Gradle 11, target is 10 | Lower priority, still schedule |
| P3 — cosmetic/formatting warning, non-breaking | Clear guidance, low impact | Clean up in a routine batch |

**Do not prioritize using only the word “Deprecated,”** because warnings have different due dates and target compatibility impacts. Record:
- Message and docs URL.
- “will be removed / will become an error in version X” if confirmed by docs.
- Affected task/run configuration.
- Owner/team/plugin version.
- Fix/migration ticket.
- Status and validation proof.

### Sample Inventory

| Column | Example |
| --- | --- |
| `Warning ID / label` | `Gradle > Deprecation > Task usage` |
| `Where detected` | `./gradlew buildNeeded --warning-mode=all` |
| `Source` | Built-in Gradle task; task selection |
| `Target breakage` | Removed in Gradle 10 per Upgrade Guide |
| `Fix` | Use `build`/adjust workflow to match business intent |
| `Owner` | Build/CI maintainers |
| `Regression tests` | `./gradlew build --warning-mode=fail` |
| `Status` | Open / Fixed / Verified |

This table is **illustrative**; do not treat a single ID string as the entire warning text. Gradle 9.9 changed the format of Problems API IDs (next section).

## 17. Gradle 9.9 Changes Problem Identification in the Problems API

Per the Gradle 9.x Upgrade Guide, Gradle 9.9 places deprecation warnings into a **predefined problem group**:

~~~text
Gradle > Deprecation > <kind of deprecation>
~~~

Instead of legacy `deprecation:<slug derived from message>`, IDs are now hierarchical, for example:

~~~text
Before:
deprecation:the-buildneeded-task-has-been-deprecated

After:
Gradle:Deprecation:Task usage
~~~

Details like task name or configuration are now carried in the **contextual label**, not necessarily inside the problem name/ID. This matters if a team:
- Uses Tooling API / Problems API to categorize warnings.
- Stores baselines keyed by old problem IDs.
- Has a log parser matching raw messages and assuming one ID = one occurrence.
- Counts deprecations by grepping a legacy format.

**Do not build a CI quality gate by counting new IDs as unique deprecations across tasks.** The same kind can occur in multiple task contexts; read the contextual label, documentation, and source.

For simplicity and lower coupling to formatting, use **`--warning-mode=fail`** on an invocation covering your task paths, alongside the Problems Report for triage. Build machine-readable Problems API aggregation only when the team genuinely needs long-term dashboards/ownership tracking.

## 18. Why “No Warnings” Still Does Not Prove an Upgrade Is Safe

A build completely clean under `--warning-mode=all` can still hit breaking changes on a major upgrade because:

1. A plugin calls **internal Gradle APIs** with no deprecation compatibility contract.
2. A plugin does not yet support the new embedded Kotlin/Groovy version.
3. The JVM running Gradle is missing or outside the supported range.
4. Kotlin DSL scripts fail to compile due to changed types/accessors/APIs.
5. Toolchains/annotation processors/plugins require a compatible JVM/ASM version.
6. Dependency resolution, variant attributes, or repository behavior changed.
7. Configuration Cache, Isolated Projects, or daemon JVM policies changed.
8. Native/Groovy/Android/Kotlin plugin matrices have independent requirements.
9. CI uses deprecated Gradle CLI options not exercised by the audit.
10. Publication/plugin marker artifacts may no longer have compatible metadata.

**A deprecation audit is one layer of risk reduction, not a compatibility certificate.** You still need build/test/integration tests on the target Gradle version and target JDKs.

## 19. Distinguishing Project Warnings from Third-Party Plugin Warnings

When a warning appears, ask 5 questions:

1. **When was it emitted?** Settings evaluation, project configuration, task realization, task execution, or IDE model import?
2. **Where did it originate?** `settings.gradle.kts`, `build.gradle.kts`, `buildSrc`, `build-logic`, plugin JAR, Gradle init scripts?
3. **Who owns the code?** Can the current team edit it, or must a plugin version be upgraded?
4. **According to docs, which version removes/breaks it?** Avoid guessing.
5. **Can it be reproduced with a single-task invocation?** If yes, create a regression test/smoke command.

For third-party plugins:

~~~text
warning stack / source:
  Gradle API (deprecated)
    <- third-party plugin class
       <- build.gradle.kts applying plugin
~~~

You can:
- Upgrade the plugin to a release whose publisher announces support for the target Gradle version.
- Read its changelog/release notes and compatibility matrix.
- If no fix exists, file an upstream issue with a minimal reproducer and Gradle version.
- Temporarily hold the old Wrapper version, use a staging branch, or replace the plugin if business permits.
- For internal plugins, fix `Plugin<Project>`/custom task types and write a TestKit regression test.

**Do not “fix” `build.gradle.kts` by removing `plugins { id(...) }` just to silence a warning** when the plugin performs mandatory build logic (codegen/testing/security).

## 20. Finding Warnings in Internal Build Logic: `buildSrc` and `build-logic`

Build logic can live in:
- `buildSrc`: automatically detected by Gradle and compiled onto the buildscript classpath.
- `build-logic`: an included build declared via `includeBuild` or `pluginManagement.includeBuild`.
- A custom plugin project published under a plugin ID/version.

If a warning stack points to a task type or plugin class, identify **which build compiles that code**. An included build has **its own settings, dependencies, and Gradle plugin versions**, so test its logic independently when needed.

Conceptual layout:

~~~text
main build
  settings.gradle.kts
  :app / :library

included build
  build-logic/settings.gradle.kts
  build-logic/build.gradle.kts
  convention plugins / task classes
~~~

When the main build invokes `./gradlew build`, only the plugins/tasks exercised can emit warnings. Build-logic tests/tasks not triggered by root `build` require a separate **`build-logic` verification job** targeting those task paths or running from the included build root.

**Do not hide internal Gradle API usage by adding `--warning-mode=none` inside `build-logic`:** incompatibilities will still surface when upgrading the Wrapper.

## 21. Does Configuration Cache Affect Deprecation Detection?

Yes. Some deprecated task/model accesses emit warnings **when Configuration Cache is disabled**, yet are reported by Gradle **as Configuration Cache problems** when CC is enabled. Additionally, when CC reuses configuration, configuration actions do not re-execute as on a cache miss.

Thus, an audit workflow can use two passes:

**Pass A — configuration/cache-disabled baseline**

~~~bash
./gradlew help --warning-mode=all \
    --no-configuration-cache --console=plain

./gradlew build --warning-mode=all \
    --no-configuration-cache --console=plain
~~~

**Pass B — Configuration Cache compatibility**

~~~bash
./gradlew help --configuration-cache \
    --warning-mode=all --console=plain

./gradlew build --configuration-cache \
    --warning-mode=all --console=plain
~~~

Run Pass B twice with the same tasks/inputs to verify reuse behavior (if the project supports it). If Pass B fails with Configuration Cache problems, Pass A passing is not sufficient. If Pass A emits a deprecation while Pass B reports a CC error for the same API call, that is **the same technical debt surfaced by two checks**.

### `--rerun-tasks` and `clean` Are Different

- `--rerun-tasks`: forces task actions to re-execute, useful when a deprecation lives inside an otherwise skipped action.
- `clean`: deletes outputs per Gradle's `clean` task, yet actions can still restore from the Build Cache; it does not guarantee every code path runs.
- `--no-build-cache`: disables output restoration, useful during diagnostics when verifying action execution; not a mandatory policy for detecting all deprecations.
- `--no-configuration-cache`: ensures the audit run executes configuration instead of reusing a cached configuration entry.

**Do not treat a long string of flags as a magic talisman.** Pick flags to control the specific caching/skipping mechanism you suspect is hiding a warning.

## 22. Java Compiler Warnings Are Not Gradle Deprecations

Java source can call a `@Deprecated` JDK API; `javac` can warn when lint is enabled, but **`--warning-mode=fail` is a Gradle mechanism** and does not guarantee every compiler warning fails `compileJava`.

Java example:

~~~java
package demo.legacy;

public final class LegacyApi {
    @Deprecated
    public static String oldName() {
        return "old";
    }

    public static String newName() {
        return "new";
    }
}
~~~

Another class calling `LegacyApi.oldName()` can trigger a `javac` deprecation note. To see details:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-Xlint:deprecation")
}
~~~

This is a **Gradle Kotlin DSL snippet** (requiring the Java plugin and appropriate imports or Kotlin DSL classpath). If compiler warnings should fail CI, configure compiler `-Werror` or appropriate lint tooling with an explicit scope; that is separate from Gradle's deprecation gate.

Maintain two separate audit tables:
- **Gradle deprecations:** risk when upgrading **Gradle**.
- **Java/JDK deprecated APIs:** risk when upgrading **JDK**.

A project may need to upgrade both Gradle and the JDK; do not lump every warning into one vague bucket.

## 23. Recommended Phased Audit Workflow

### Phase 0 — Lock Down Current Versions

~~~bash
./gradlew --version
./gradlew javaToolchains
~~~

Record Gradle version, Gradle Daemon JVM, project Java Toolchain, OS/runner, and plugin versions. For multi-root projects, record each build root and Wrapper.

### Phase 1 — Scan Configuration

~~~bash
./gradlew help --warning-mode=all \
    --no-configuration-cache --console=plain
~~~

Read console output and the HTML Problems Report; triage buildscript/settings/plugin warnings.

### Phase 2 — Scan Build/Test Paths

~~~bash
./gradlew build --warning-mode=all \
    --no-configuration-cache --console=plain
~~~

Depending on the project, include real Gradle tasks: `check`, `test`, `integrationTest`, `distZip`, plugin validation tasks, dependency reports, and docs/codegen/quality tasks.

### Phase 3 — Scan Skipped Actions

If you suspect warnings live inside task actions marked `UP-TO-DATE` or `FROM-CACHE`, audit a safe set of tasks with:

~~~bash
./gradlew build --warning-mode=all \
    --rerun-tasks --no-configuration-cache \
    --console=plain
~~~

Do not force production publish/deploy or side-effecting tasks to run for real using these flags.

### Phase 4 — Scan Model/IDE/CC

Run `--configuration-cache`, IDE Gradle Sync, and composite/included builds if present. Record issues specific to the Gradle Tooling API separately.

### Phase 5 — Classify and Fix

Group by source/owner, prioritize target-major deprecations, upgrade third-party plugins before writing local workarounds, and add tests.

### Phase 6 — Gate

~~~bash
./gradlew build --warning-mode=fail \
    --no-configuration-cache --console=plain
~~~

Remember the gate's scope is **only the task paths executed**. If the gate runs only `build` while release runs `publish`, the `publish` path is unguarded. Maintain an explicit task coverage list.

### Phase 7 — Test Target Wrapper

Upgrade the Wrapper on a dedicated branch, run tests/matrices, verify publication/CI/IDE, and roll back if needed. Merge only when the target Gradle actually passes; a warning-free current version **does not replace compatibility testing**.

## 24. CI Gate on GitHub Actions

For a Java 17 repository with a Gradle Wrapper at root, a dedicated workflow `.github/workflows/gradle-deprecations.yml` can look like:

~~~yaml
name: Gradle Deprecation Gate

on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  deprecations:
    runs-on: ubuntu-24.04
    timeout-minutes: 25

    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Set up Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - name: Setup Gradle
        uses: gradle/actions/setup-gradle@v6
        with:
          cache-provider: basic

      - name: Ensure wrapper is executable
        run: chmod +x ./gradlew

      - name: Gate deprecated API usage
        run: |
          ./gradlew help build \
            --warning-mode=fail \
            --no-configuration-cache \
            --console=plain

      - name: Upload Problems Report if present
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: gradle-problems
          path: build/reports/problems-report.html
          if-no-files-found: ignore
          retention-days: 7
~~~

**This is a complete workflow configuration for a Gradle Java 17 root project.** The task paths `help` and `build` exist in the Java plugin without assuming `publish`, `integrationTest`, or `bootJar`. Expand coverage as appropriate for real repositories. `--warning-mode=fail` catches only warnings Gradle records on these executed paths.

**When to enable?** After the team has triaged/cleaned existing warnings, since the gate fails if an active plugin emits a deprecation. Initially, swap `fail` for `all` to **monitor without blocking PRs**, archive the report, and file tickets. Once the baseline is clean, switch to `fail` and make the job a required GitHub status check.

**Specific note for the `buildNeeded` demo:** the workflow above **does not run `buildNeeded`**. Thus it could PASS even if another shell script still invokes `buildNeeded`. Include all actual CLI commands (developer/CI/release) in your inventory and retire legacy tasks; do not infer from a `help build` gate that no deprecated tasks are invoked elsewhere.

### Why CI Should Not Simply Grep for “deprecated”

Console wording and Problems API IDs can change across Gradle releases. Grepping `deprecated` can also match comments or compiler warnings, or miss warnings routed via problem reports. **`--warning-mode=fail` is Gradle's official gate behavior**; artifacts/logs support triage. Advanced triage dashboards can use the Problems API or Build Scan, provided you track schema/version changes.

### Token and Artifact Security

Read-only `permissions: contents: read` suffices to build and test. Auditing needs no registry or deployment credentials. For PRs from forks, never use `pull_request_target` to check out untrusted code and run Gradle with privileged secrets. The Problems Report may contain file paths, plugin identifiers, or internal error messages; do not expose uploaded artifacts more broadly than needed.

## 25. How Periodic Warning Monitoring Helps

In a multi-module monorepo or where third-party plugins update frequently:
- Adding a deprecation gate to pull requests prevents new code from introducing deprecated Gradle APIs.
- A scheduled or manual CI job can run **broader** coverage (integration, plugin compatibility) without slowing down every PR.
- When a new Gradle minor release lands, read the **Deprecations** section of its Upgrade Guide and compare against your inventory.
- When upgrading plugin versions, check which new warning counts/contexts appear and which ones disappear.
- For internal plugins, add Gradle TestKit matrix tests across current and migration-target versions.

When a CI job emits a deprecation warning, report **the task command, Wrapper version, relevant warning text, documentation link, and owner**; never send only a screenshot of the final terminal summary.

## 26. Third-Party Plugins and Gradle TestKit

If your organization develops a Gradle plugin, do not test only that it compiles against the current Gradle version. Use **Gradle TestKit** to run a consumer fixture build via `GradleRunner` across supported Gradle versions.

Test architecture pattern:

~~~text
plugin-project
  src/main/java/... Plugin implementation
  src/test/java/... TestKit functional tests
  test fixture build:
    settings.gradle.kts
    build.gradle.kts
    java source
  GradleRunner:
    withGradleVersion("<supported Gradle>")
    withPluginClasspath()
    withArguments("help", "--warning-mode=fail")
~~~

This is a **methodology diagram**, not standalone test code. `<supported Gradle>` is a placeholder to replace with real versions in CI, not an assumed version. A strong test fixture also invokes the plugin's **actual tasks** to trigger execution-time warnings and verify outputs.

For the plugin version matrix:
- Oldest supported Gradle.
- Current stable Gradle.
- Next candidate/RC if the organization has verified compatibility.
- Meaningful JDK runtime/toolchain matrix.

**Do not publish a plugin release claiming “Gradle 10 support” merely because TestKit passed on Gradle 9 with `--warning-mode=fail`.** Actually run against Gradle 10 once the target distribution exists and is selected.

## 27. Tasks That Cannot Be Executed During an Audit

A deprecation may reside in `publish`, `deploy`, `dropSchema`, or cloud provisioning tasks. Never run these against production solely to collect warnings. Instead:
- Inspect source/plugin implementations and the Upgrade Guide.
- Run against staging/mocked repositories, disposable databases, or sandbox credentials.
- If using `--dry-run`, remember it **does not run task actions**, so it misses execution-time deprecations.
- Use plugin functional tests or Gradle TestKit fixtures.
- Mark **uncovered** paths explicitly in the inventory/risk review.

An honest report might conclude: “`help` and `build` are warning-free; production `publish` code path was not executed due to side effects.” That is far more useful than a blanket claim of “zero deprecations” without sufficient evidence.

## 28. Common Pitfalls During Deprecation Audits

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Summary shown, but no location | Default `summary` mode | Re-run same command with `--warning-mode=all` |
| `help` has no warnings, `publish` does | Deferred task realization/action | Scan actual tasks in staging |
| `--warning-mode=none` yields clean log | Only suppresses warnings | Switch to `all`, fix root cause |
| `--warning-mode=fail` fails build while tests pass | Gate caught a deprecation | Read warning location; do not remove gate lightly |
| Console prints Problems Report link, file missing | Different build dir/root, or no report generated | Check log path, `--problems-report` |
| Problems Report source line points into plugin JAR | Third-party plugin uses deprecated API | Upgrade plugin / file upstream issue |
| Warning appears only during IntelliJ sync | Tooling API model building | Check IDE / `org.gradle.tooling.parallel` |
| Warning appears only when Configuration Cache is off | Task model API access deprecation | Audit with CC both on and off; fix task action |
| `--rerun-tasks` slows build down | Forces task actions to re-run | Use only when auditing execution deprecations |
| Wrapper upgrade fails without prior warning | Removed internal API / breaking change | Compatibility matrix, migration guide, plugin update |
| Global `gradle` passes, Wrapper fails | Two different Gradle versions | Always run `./gradlew` |
| “Java deprecated API” warning | Separate `javac`/JDK category | Use compiler lint / JDK migration separately |
| `-Dorg.gradle.warning.mode=all` ignored in IDE | IDE passes different flags/JVM than CLI | Inspect IDE Gradle runner settings/invocation |
| Report has many duplicates | One kind repeated across tasks/projects | Group by kind + contextual labels/owners |
| Upgraded plugin still warns | Transitive/included logic differs, version unchanged | Check dependency/plugin resolution, stack/scan |
| Edited `build.gradle.kts`, warning persists | Init script, `buildSrc`, included build, or plugin | Trace true source |
| Gradle 9 deprecation scheduled for removal in 11 | Removal dates vary | Check exact Upgrade Guide; do not misassign target |
| CI `buildNeeded` fails after Gradle upgrade | Task removed in target | Replace task workflow before upgrading |
| `help --warning-mode=fail` PASSES, CI release fails | Narrow audit coverage | Add publication/integration tests in safe staging |
| `--scan` has no link or is disallowed | Scan publication policy | Use local Problems Report / console |
| Cache skips task action | `UP-TO-DATE`/`FROM-CACHE` | Use `--rerun-tasks` for safe audits |
| Warning mode `fail` ignores plugin `logger.warn` | Not Gradle's deprecation mechanism | Inspect plugin tooling/logs separately |
| One deprecation ID represents many tasks | Gradle 9.9 hierarchical IDs | Read contextual labels; do not deduplicate blindly |

## 29. How to Record Audit Evidence

An upgrade report should capture:

~~~text
Gradle version: 9.9.0
Target version: 10.x (only if organization selected target)
JDK for daemon: 17/21 supported by wrapper
Java toolchain: 17
Tasks covered:
  help
  build
  <project-specific safe tasks>
Other paths:
  IDE Sync: covered / not covered
  release publish: staging only / not covered

Warnings:
  - kind + contextual label
  - location / plugin version
  - docs URL and planned removal version
  - owner / issue / fix PR

Result:
  compile/test pass?
  warnings zero in covered tasks?
  Problems Report artifact/log?
  Gradle target compatibility tested yet?
~~~

This is an **illustrative report format**, not a file automatically exported verbatim by Gradle. What matters most is **reproducibility**: any reader can see which commands, versions, and warning sources were checked.

If your team maintains a build dashboard, you can track “unique deprecation kinds” and “contexts needing fixes” over time, but do not assume raw warning message counts remain directly comparable across Gradle versions when Problems API grouping changes.

## 30. Pre-Upgrade Gradle Wrapper Checklist

- [ ] Recorded current version with `./gradlew --version`.
- [ ] Read the target's Upgrade Guide, **including every intermediate minor/major version**.
- [ ] Verified Gradle Daemon JVM and Java toolchain are within compatibility ranges.
- [ ] Verified plugin versions (Android, Kotlin, Spring, quality, publishing, codegen...) support target.
- [ ] Ran `help --warning-mode=all` to scan configuration.
- [ ] Ran `build`/`check`/`test` and actual project-specific tasks.
- [ ] Audited `build-logic`/`buildSrc`/included builds and plugin tests.
- [ ] Checked IDE sync when Tooling API behavior applies.
- [ ] Read Problems Report and classified contexts/source locations.
- [ ] Considered Build Scan if security/privacy policy permits.
- [ ] Did not treat `--warning-mode=none` as a fix.
- [ ] Did not rely on Gradle `logger.warn` alone as a deprecation gate.
- [ ] Assigned owner, target removal version, fix, and test for every warning.
- [ ] Replaced deprecated built-in tasks such as `buildNeeded` per business intent.
- [ ] Tested Configuration Cache / incremental / Build Cache behaviors separately.
- [ ] Confirmed no task actions access deprecated Gradle model APIs.
- [ ] Confirmed no `StartParameter` mutations alter invocation caching policy.
- [ ] Confirmed no incompatible third-party plugins lack a migration plan.
- [ ] Separated compile/JDK deprecations from Gradle API deprecations.
- [ ] Tested `--warning-mode=fail` across gated task paths.
- [ ] Equipped CI gate with reports/logs for traceability without hiding warnings behind flags.
- [ ] Tested side-effecting tasks safely in staging or documented coverage gaps.
- [ ] Upgraded the Wrapper only afterward in a dedicated branch.
- [ ] Updated and reviewed Wrapper scripts/JAR/properties properly.
- [ ] Executed full CI/test/publishing smoke tests on the target Gradle version.
- [ ] Prepared a rollback plan if the plugin ecosystem or CI environment falls short.

## 31. Self-Check Questions

**Q1.** Why can `BUILD SUCCESSFUL` still be risky before a major upgrade?

**A:** Deprecated APIs/features may still run in the current version yet be removed in the target version; success does not prove compatibility.

**Q2.** How do `summary` and `all` differ?

**A:** `summary` prints only a closing tally; `all` prints individual Gradle-reported warnings, helping pinpoint issues.

**Q3.** Does `--warning-mode=fail` fix deprecations?

**A:** No. It fails the invocation when Gradle emits warnings through its warning mechanism, making it suitable as a quality gate.

**Q4.** Why is one `./gradlew help --warning-mode=all` run not enough?

**A:** It does not run all task actions or selected paths, so it can miss warnings emitted only during packaging, publishing, or testing.

**Q5.** Where is the Problems Report normally located?

**A:** `build/reports/problems-report.html` for the root build when problems occur, or the specific path Gradle prints in the log.

**Q6.** Should `--scan` always be enabled on internal repos?

**A:** No. Build Scan has data publication/privacy implications; verify policy and publish only when permitted.

**Q7.** What is the status of `buildNeeded` in Gradle 9.x?

**A:** Deprecated and scheduled for removal in Gradle 10; choose `build`, project-specific tasks, or another mechanism matching your business need.

**Q8.** Does `buildDependents` have a direct replacement?

**A:** No, per the Upgrade Guide. Define an appropriate affected-project/testing strategy.

**Q9.** Is dependency notation using a `Project` object equivalent to `implementation(project(":lib"))`?

**A:** No: passing a `Project` object as notation is deprecated; `project(...)` on the dependency handler constructs a proper `ProjectDependency` via the API.

**Q10.** Why can setting `org.gradle.parallel=true` trigger a warning in the IDE when CLI `help` does not?

**A:** A deprecation related to `org.gradle.tooling.parallel` fires only when Tooling API parallel model building is triggered under those conditions; not every invocation triggers it.

**Q11.** Are Java compiler `@Deprecated` warnings fully gated by Gradle's warning mode?

**A:** Not guaranteed. Use `-Xlint:deprecation` and compiler policy when targeting Java/JDK API deprecations.

**Q12.** When a task action reads the Gradle `Project` model, how do CC on and CC off differ?

**A:** It may report a Configuration Cache problem when CC is enabled and a deprecation warning when CC is disabled; test both for full coverage.

**Q13.** Is `--dry-run` enough to catch execution-time warnings?

**A:** No. Dry run does not execute task actions, so it misses deprecations occurring only when actions run.

**Q14.** Why does being warning-free in Gradle 9 not guarantee Gradle 10 compatibility?

**A:** Breaking changes, plugin internal APIs, or JVM requirements may exist without emitting warnings on the tested code paths.

**Q15.** If a warning comes from a third-party plugin, what should you do?

**A:** Check the plugin version/changelog, upgrade to a target-supported release, report upstream, or craft a migration plan; do not silence warnings to bypass it.

**Q16.** Can one new deprecation ID in Gradle 9.9 cover multiple occurrences?

**A:** Yes. IDs are grouped by kind; the contextual label holds details like task/configuration names, so inspect contexts too.

**Q17.** When should CI switch from `--warning-mode=all` to `fail`?

**A:** After triaging/fixing baseline warnings with adequate coverage; `fail` is a gate, not an automated code fixer.

**Q18.** To detect deprecated APIs before upgrading, do you need `clean` on every run?

**A:** No. Use `clean`/rerun/cache flags purposefully; task execution coverage and proper task modeling matter more.

## 32. Official Documentation and Lookup Links

- [Gradle — Command-Line Interface: Showing or hiding warnings](https://docs.gradle.org/current/userguide/command_line_interface.html): `--warning-mode`, `summary/all/fail/none` modes, and `org.gradle.warning.mode`.
- [Gradle — Upgrading within Gradle 9.x](https://docs.gradle.org/current/userguide/upgrading_version_9.html): specific deprecations, removal plans, Build Scan/`help --warning-mode=all`, Gradle 9.9 Problems IDs.
- [Gradle — Upgrading to Gradle 9.0](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html): Gradle 8→9 breaking changes and removed APIs.
- [Gradle — Reporting Problems](https://docs.gradle.org/current/userguide/reporting_problems.html): Problems API, HTML report, source locations, and console rendering.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): upgrading the Wrapper, version pins, updating scripts/JAR.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): JVM Gradle runtime/toolchain compatibility.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): task model restrictions and configuration reuse.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task output reuse, cacheability, and controls.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): lazy task registration and realization.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `useJUnitPlatform`, test filtering, and reports.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java 17 compiler/test runtime selection.
- [Gradle — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html): plugin compatibility tests and `GradleRunner`.
- [GitHub Docs — Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): PR/push triggers, permissions, job status, artifacts.
- [Gradle Actions repository](https://github.com/gradle/actions): `setup-gradle`, Wrapper validation, and caching.
