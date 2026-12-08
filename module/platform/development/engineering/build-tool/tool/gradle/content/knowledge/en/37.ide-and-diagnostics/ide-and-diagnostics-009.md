# Collecting Minimal Reproducible Examples and Sufficient Logs to Report Gradle Errors

## 1. Purpose: Help Others Reproduce and Fix the Bug, Not Just Send Screenshots

When Gradle reports **BUILD FAILED**, an IDE fails to sync a project, dependency resolution fails, or a test fails only on CI, saying "it doesn't run for me" is rarely enough for someone else to find the cause. Conversely, sending an entire repository, the **.gradle/** folder, full **--debug** logs, and environment variables creates massive noise and can leak credentials or personal data.

An effective bug report answers four questions:

1. **What exact steps trigger the failure?** Can someone copy the command and run it on a clean checkout?
2. **What was expected?** How should the task or IDE behave?
3. **What actually happened?** What are the first error message, failing task, and observed symptoms?
4. **What minimal conditions cause the error to appear?** Gradle Wrapper, JDK, configuration, dependencies, source, OS, and relevant flags.

This lesson belongs to **Gradle Build Tool**, group **IDE and Diagnostics**, covering **"Collecting minimal reproducible examples and sufficient logs to report errors"**.

The best output is a **minimal reproducible example (MRE)** paired with a **focused evidence bundle**, not the largest log file possible.

After this lesson, you will be able to:

- Distinguish IDE import/sync errors from builds executed via the Gradle Wrapper.
- Classify errors across initialization, configuration, dependency resolution, task execution, and test failures.
- Collect Gradle/JVM/toolchain/OS info without leaking unnecessary paths, usernames, or secrets.
- Escalate logging step-by-step: failure summary → **--stacktrace** → **--info** → specialized diagnostics.
- Reduce a multi-project build to one project, one task, one dependency, or one test that still reproduces the bug.
- Know which pieces must remain for an authentic reproduction: Wrapper, settings, plugin versions, repositories, minimal sources/fixtures.
- Demonstrate deterministic reproducibility, record trial counts, and distinguish flaky issues.
- Design a Java 17 + JUnit 5 project with a toggleable failure that passes when un-triggered.
- Submit bug reports with steps, expected/actual, environment, log excerpts, and ruled-out scope—without sending the whole workspace.
- Preserve exit codes when capturing logs; avoid false-green CI runs.
- Understand **--no-daemon**, **--no-build-cache**, **--no-configuration-cache**, **--offline**, **--refresh-dependencies**, and **--rerun-tasks** as experimental variables, not universal fixes.
- Use Build Scan/Develocity responsibly when data-sharing policies permit.
- Write clear, verifiable, updatable issue reports or internal tickets.

## 2. Three Components of a Quality Bug Report

A good bug report always includes:

**A. Reproduction:** The smallest code, configuration, and command that still triggers the failure. For example, one **build.gradle**, one **settings.gradle**, one Java source file, and one test class.

**B. Observation:** Targeted log excerpts, meaningful error messages/stack traces, task outcomes, versions, and environment details. If an IDE screenshot is needed, crop only the error region—never the whole desktop or account lists.

**C. Hypotheses and Verification:** Experiments attempted, changing one factor at a time. For instance, "fails with the Wrapper on both CLI and IDE" is far more valuable than "cleared cache and it still failed" because it narrows the scope.

### 2.1. Minimal Does Not Mean Missing Crucial Facts

A reproducer containing only a Java class when the original bug depends on a Gradle plugin or dependency variant **will not reproduce**. Minimal means **the smallest setup that preserves the failure signature and triggering conditions**.

### 2.2. Sufficient Logs Do Not Mean Hiding the Cause

A single "BUILD FAILED" line is too little. A multi-hundred-megabyte debug log is usually too much. Depending on the failure, keep the failure report, **What went wrong**, **Where**, **Try**, the relevant **Caused by** chain, task name, and surrounding lines. When redacting, mark **[REDACTED]** explicitly rather than silently deleting lines and breaking stack trace structure.

### 2.3. Share Only Information You Are Authorized to Share

MREs are usually safe when built with synthetic data. For internal work, never post private source code, internal artifact URLs, Build Scan links, or credential-bearing logs to public issue trackers. Use the appropriate channel and share only what policy allows.

## 3. First Step: Classify the Symptom

| Symptom | Suspected Stage | First Data to Collect |
| --- | --- | --- |
| Cannot execute `./gradlew` | Wrapper/shell/JVM | OS, file permissions, Wrapper script, error message |
| Invalid `JAVA_HOME` | JVM launching Gradle | `./gradlew --version`, redacted Java/JDK path |
| IDE sync fails while CLI `help` runs | Tooling API/IDE/Gradle JVM/import | IDE/version, Gradle JVM, sync action, relevant IDE log excerpt |
| `./gradlew help` also fails | Settings, plugins, build configuration | Failure summary, stacktrace, minimal settings/build logic |
| `help` passes yet `compileJava` fails | Execution, compiler/dependencies | Task, JDK toolchain, minimal source, compiler diagnostics |
| Could not resolve dependency | Repositories/metadata/auth/variants | Coordinates, repositories, controlled `--info`, network/proxy |
| Tests fail only on CI | Test runtime/environment | Test class/method, JUnit failure, JDK/OS/locale/timezone, CI config |
| Task skips even when inputs change | `UP-TO-DATE`/cache/input model | Task outcome, `--info`, declared inputs/outputs |
| Build fails only with `--parallel` | Concurrency/shared mutable state | Task graph, `max-workers`, isolation test |
| Build fails only with configuration cache enabled | Configuration-cache compatibility | On/off comparison, problems report |
| Gradle Daemon "disappeared" | Process crash/OOM/native/JVM | Gradle daemon log excerpt, memory/container limits |
| Wrapper fails to download distribution | Network/proxy/TLS/checksum | Redacted Wrapper properties, network error, trusted CA |
| Error appeared after plugin/Gradle upgrade | Compatibility/regression | Last-known-good and first-bad versions |

The first step is **naming the error accurately**. A failing JUnit assertion does not prove Gradle is broken; it may be an application or test bug. An IDE sync issue is not necessarily a `compileJava` bug either.

## 4. Read the Failure Report Before Adding More Logs

Gradle normally prints a failure report at the end of the log. Per Gradle documentation:

- **Where**: build script file and line number when determinable.
- **What went wrong**: primary error or chain of causes.
- **Try**: actionable suggestions.
- **Exception is**: stack trace details when **--stacktrace** is enabled.

**Illustrative** example, not a measured run:

~~~text
> Task :test FAILED

FAILURE: Build failed with an exception.

* What went wrong:
Execution failed for task ':test'.
> There were failing tests. See the report at:
  build/reports/tests/test/index.html

BUILD FAILED
~~~

Before enabling DEBUG, check which task **:test** is, the specific test failure in the XML/report, and whether a single test method can be isolated.

### 4.1. From Overview to Root Cause

Gradle's error message may just be a wrapper:

~~~text
Execution failed for task ':compileJava'.
> Compilation failed; see the compiler error output for details.
~~~

The more useful excerpt might be:

~~~text
error: cannot find symbol
  symbol: class MissingType
~~~

Do not send only the first two lines if the real error sits in the compiler diagnostic above them.

### 4.2. Do Not Clip Important Context

When excerpting logs, keep several lines before and after the cause, along with the task name and Gradle version. Do not alter paths or rename classes in ways that prevent developers from cross-referencing; if you must obscure a private path, use a consistent marker like **/REDACTED_WORKSPACE/** and explicitly note what was redacted.

## 5. Logging Ladder: Escalate Only as Needed

Start low and increase verbosity only when evidence is genuinely missing.

| Level | Command/Flag | When to Use | Risk / Noise |
| --- | --- | --- | --- |
| **0: failure report** | `./gradlew task --console=plain` | Most clear-cut errors | May omit nested causes |
| **1: stacktrace** | `--stacktrace` | Need error origin and cause chain | Paths/class names may be private |
| **2: info** | `--info` | Plugin/dependency/task inputs/daemon need detail | Larger logs, sensitive URLs/metadata |
| **3: specific diagnostic** | `--dependency-insight`, `--profile`, `--tests` | Already narrowed to one area | Applies only to specific error types |
| **4: Build Scan** | `--scan` | Need task timeline, environment, dependency views | Sends data to a server/service |
| **5: debug** | `--debug` | Rare bugs needing controlled deep investigation | Very large, may expose secrets |
| **JVM debugger/JFR** | `org.gradle.debug` / Java Flight Recorder | Code paths/GC/native issues | Requires access, adds overhead, do not publish casually |

Example:

~~~bash
./gradlew test --console=plain
./gradlew test --console=plain --stacktrace
./gradlew test --console=plain --info --stacktrace
~~~

**Do not blindly combine every flag on the first run.** A reproducer with fewer variables is easier to read. Provide the basic failing command, then add one targeted diagnostic command.

### 5.1. `--console=plain`

Keeps output stable without dynamic console progress redraws; convenient for excerpting logs and comparing across systems. This is **not a security flag** and does not change the underlying cause.

### 5.2. `--stacktrace`

Reveals the exception chain and code location for exceptions. It does not guarantee inclusion of compiler diagnostics or test assertion details. If Gradle fails to fetch a dependency artifact due to TLS, keep the network/repository error lines, not just 500 stack frames.

### 5.3. `--info`

Commonly used to check why a task was `UP-TO-DATE` or not, dependency lookups, configuration, test process launch, and compiler options. When sharing logs, excerpt the relevant task/error section; store full logs **only in authorized locations** if requested by the handler.

### 5.4. `--debug`

Can disclose sensitive data per Gradle's own warnings. Never run with real publishing credentials on untrusted CI or upload debug logs publicly. If required, run in a sanitized test environment with restricted access and retention, and redact before sharing.

### 5.5. `--scan`

Build Scans capture failure stacktraces, console logs, task outcomes, dependencies/versions, and environment; on public services, anyone with the link may be able to view it per service terms. **Publish only when organization policy permits**, data has been reviewed, and proper access controls are in place. Never rely on an unguessable scan URL as sufficient data protection.

## 6. Record the Exact Command Line

A bug report should include the full command, including task path, project directory, and impactful flags.

Write:

~~~bash
./gradlew :app:test \
  --tests 'demo.repro.ReproTest' \
  --console=plain \
  --stacktrace
~~~

Note: the command above selects a test by class name, assuming a real project with module **:app** and class **demo.repro.ReproTest**. The root-level lab (later section) uses **:test**, with no `:app`.

Never write just "clicked the green Gradle test button in the IDE". That button may use the IDE's JUnit runner rather than the Gradle `Test` task.

### 6.1. When Using a Windows Shell

PowerShell running the Wrapper:

~~~powershell
.\gradlew.bat test --console=plain --stacktrace
~~~

Linux/macOS:

~~~bash
./gradlew test --console=plain --stacktrace
~~~

Do not paste Linux **./** syntax into `cmd.exe` and conclude Windows doesn't support Gradle. Conversely, bare **gradle** may invoke a globally installed Gradle rather than the repo's Wrapper.

### 6.2. Always Use the Wrapper in Reproducers

**gradlew** and **gradle/wrapper/gradle-wrapper.properties** pin the project's Gradle distribution. When submitting a reproducer, commit **gradlew**, **gradlew.bat**, the Wrapper JAR, and properties (where allowed). Never silently swap the Wrapper version to "fix" a bug report without noting it, as that alters the very component under reproduction.

### 6.3. Distinguish Root and Subproject Tasks

Multi-project:

~~~text
:api:compileJava
:app:test
:build-logic:check
~~~

The task path is critical evidence. Running **test** from root may schedule a different set of tasks than **:app:test**. When shrinking an MRE, preserve the exact path until you prove the bug still reproduces in a single project.

## 7. Collect Minimal Environment Details

On the failing machine:

~~~bash
./gradlew --version
~~~

Usually prints Gradle version, JVM running Gradle, OS, and related info. **Include only the fields actually needed**, for example:

~~~text
Gradle Wrapper: 9.x (fill exact printed number)
Gradle JVM: JDK 17, vendor per --version
Java toolchain: 17
OS: Linux x86_64 / Windows x64 / macOS ARM64
IDE: IntelliJ IDEA, Buildship/Eclipse, or VS Code; include version
Task: :test
Command: ./gradlew test -PreproFail=true --console=plain
~~~

The lines above are an **information template**, not asserting the reader's exact Gradle version. Run **./gradlew --version** to collect real values.

### 7.1. Typically Needed vs. Typically Unneeded Values

Keep:
- Gradle Wrapper version.
- JVM running Gradle and compile/test JDK toolchain.
- OS/architecture when platform-dependent.
- Relevant plugin and dependency versions.
- Task path and invocation flags.
- Last-known-good / first-bad version if known.
- Proxy/repository category on resolution errors, **without** token-bearing URLs.

Restrict / share only intentionally:
- Real usernames and absolute user home paths.
- Machine hostnames and internal IPs.
- Full environment dumps.
- Access tokens, passwords, cookies, signing keys.
- Private URLs, CI runner IDs, unnecessary proprietary source names.
- Raw database fixtures and production log bundles.
- Full lists of all installed applications/processes.

### 7.2. `JAVA_HOME` and Toolchain Are Two Different Things

Gradle can run on one JDK while **java.toolchain** picks the compiler/JVM for the project. IDEs also maintain their own **Project SDK**, **Gradle JVM**, and test runner.

Groovy DSL example:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

ensures the toolchain requests Java 17; it does not assert that the Gradle Daemon runs on that same JDK. For **`UnsupportedClassVersionError`**, **release target**, or **toolchain download** errors, specify which JVM is actually active at each step.

### 7.3. Gradle Version Compatibility

Do not swap JDKs or Wrapper versions randomly. Record versions before experimenting. When isolating a compatibility regression, change one variable at a time and run the same task. Gradle 9.x requires an appropriate JDK to run Gradle; check the Gradle compatibility matrix for your exact Wrapper release.

## 8. Distinguishing IDE Errors from Gradle CLI Errors

One of the highest-value diagnostic steps:

~~~bash
./gradlew help --console=plain
./gradlew test --console=plain
~~~

Compare against **IDE sync/import**, **IDE Run Test**, and **IDE delegated Gradle task**.

| CLI Result | IDE Result | Investigation Direction |
| --- | --- | --- |
| `help` fails | IDE sync fails | Settings/plugins/build configuration |
| `help` passes, `test` fails | IDE test fails | Gradle task, tests/dependencies |
| `help` passes, `test` passes | IDE sync fails | IDE import, Tooling API, Gradle JVM, plugin compatibility |
| CLI `test` passes | IDE native JUnit test fails | IDE runner classpath, SDK, working dir |
| CLI `test` fails | IDE test passes | Task args/env/classpath or runner differences |
| CLI fails only with `--configuration-cache` | IDE sync normal | Configuration-cache behavior; do not blame IDE |
| IDE fails on one machine only | CI/CLI passes | Local JDK, plugins, proxy, IDE settings, permissions |

### 8.1. IntelliJ IDEA

Useful items to check:

- IDE and Gradle plugin versions.
- Gradle tool window: **Sync All Gradle Projects** if linked.
- Gradle JVM selected in Gradle settings.
- Project SDK and language level.
- Build/run delegated to Gradle vs. IDE compiler/runner.
- Run Configuration: Gradle task, args, working directory, environment variables.
- Exact **error section** from the IDE log rather than exporting the entire workspace/system diagnostics prematurely.

UI labels vary across IDE versions. Use equivalent actions rather than relying rigidly on exact button text.

### 8.2. Eclipse/Buildship

Use **Gradle > Refresh Gradle Project** (depending on Buildship/Eclipse version), and record the Gradle JVM and Gradle distribution settings. Compare **Tooling API import** against **./gradlew help**: CLI `help` passing while Buildship sync fails is useful triage evidence and does not prove a compiler bug.

### 8.3. VS Code or Other Editors

Record extension/version, Java runtime configuration, how the project imports Gradle, and the exact command invoked by the extension. Create a CLI reproduction first when possible to avoid editor-plugin dependencies if the failure occurs in both.

### 8.4. Configuration Cache and IDE Sync

Per Gradle docs, IDE project import/sync does not use the configuration cache the same way task execution does. Therefore, disabling configuration cache when an IDE sync fails may not target the right issue. Compare IDE-delegated Gradle tasks separately from model import operations.

## 9. Classifying Failure Stage via the `help` Command

~~~bash
./gradlew help --console=plain
~~~

If **help** fails, Gradle can error out before compiling or testing any application source. Inspect:

- `settings.gradle`/`settings.gradle.kts`.
- `pluginManagement` and `dependencyResolutionManagement`.
- Plugin resolution.
- `build.gradle`/`build.gradle.kts`.
- `buildSrc`, included builds, and init scripts.
- Configuration-time code and Provider APIs.
- IDE Tooling API model evaluation if the failure occurs only in the IDE.

If **help** passes yet **compileJava** fails:

~~~bash
./gradlew compileJava --console=plain --stacktrace
~~~

then the error likely lies in task execution, compilation, toolchain, or dependencies. **Passing `help` does not prove the configuration model is identical across every invocation**, yet it is a very effective isolation step.

### 9.1. If `compileJava` Passes and `test` Fails

~~~bash
./gradlew test --console=plain --stacktrace
~~~

Inspect the **Test task**, JUnit engine, test classpath, Java toolchain, test reports, working directory, environment inputs, and assertions.

### 9.2. If It Fails Only During `publish`

Never put production deploy keys into an MRE. Set up a local/mocked repository endpoint or test publisher with dummy credentials and demonstrate the bug without touching live services. Never run real publish tasks just to reproduce an issue in a public repo.

## 10. Principles for Shrinking an MRE

Start from the real failure, remove pieces incrementally, **and re-run after each change**.

Keep:

- Settings script needed for project/plugin management.
- Minimal build script.
- Gradle Wrapper scripts/JAR/properties.
- One minimal source or test file.
- Plugin/dependency versions if they trigger the failure.
- Reproducing command line.
- Synthetic fixtures and README instructions.

Remove once proven irrelevant:

- Modules uninvolved in the failure.
- Unrelated tasks such as publishing/coverage/deployment.
- Unneeded source files and resources.
- Extra repositories.
- Unrelated tooling integrations.
- Third-party plugins uninvolved in reproduction.
- IDE settings if the bug reproduces cleanly via CLI.
- Real sample data and secrets.

**Risk while shrinking:** accidentally removing the triggering condition. If the bug involves variant-aware dependency resolution, you cannot strip the dependency configuration and drop in a hardcoded JAR. If the bug involves an included build, keep a minimal included build.

### 10.1. Experimental Reduction Method

Suggested workflow:

1. Copy into a **separate reproducer repository**, keeping the production repo intact.
2. Run the baseline and record the failure signature.
3. Remove roughly half of suspected modules/plugins.
4. Re-run the exact command.
5. If the failure persists, keep the smaller copy; if it disappears, restore that group.
6. Repeat until every remaining piece has a reason to be there.
7. Cross-check the test result against the original environment.
8. Run from a clean checkout to catch missing files or hidden local state.

This is **delta debugging**. Crucially, do not **change the nature of the failure** while reducing: a brand-new `NullPointerException` from deleting a required config does not prove the original bug remains.

### 10.2. Keep a Reduction Log Table

| Step | Change | Failure Signature Present? | Conclusion |
| --- | --- | --- | --- |
| 0 | Original project | Yes | Baseline |
| 1 | Remove `docs` module | Yes | `docs` unneeded |
| 2 | Remove publishing plugin | Yes | Publishing unneeded |
| 3 | Remove Kotlin plugin | No | Need plugin or interaction source |
| 4 | Restore minimal Kotlin plugin | Yes | Plugin is required |
| 5 | Remove extra resources | Yes | MRE ready |

This table is a **hypothetical illustration**, not an actual run log.

## 11. Java 17 MRE: Creating a Toggleable Test Failure

Let's build a small Gradle project requiring no secrets or external services. It has:

- A Java 17 class **App** returning a deterministic result.
- A JUnit 5 test verifying application logic.
- A JUnit 5 test that fails only when **-PreproFail=true** is set.
- A failure marker **DEMO_EXPECTED_FAILURE** containing no sensitive data.
- **Test.systemProperty** configuration forwarding the Gradle flag into the test JVM.
- Wrapper and commands so others can reproduce independently of any IDE.

**The goal is demonstrating the bug-reporting workflow.** When the test is deliberately made to fail, Gradle is working properly: never file this intentional test failure as a Gradle defect.

### 11.1. Directory Tree

~~~text
gradle-minimal-repro/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/repro/App.java
    └── test/java/demo/repro/ReproTest.java
~~~

If no Wrapper exists yet, generate one with a trusted Gradle CLI:

~~~bash
gradle wrapper
~~~

Ensure the Wrapper version supports JDK 17, then commit all Wrapper scripts, JAR, and properties. Never use a wrapper JAR downloaded from an unknown link. In real bug reports, include the **exact version number** from `./gradlew --version`.

### 11.2. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-minimal-repro'
~~~

### 11.3. `build.gradle`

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

application {
    mainClass = 'demo.repro.App'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    systemProperty 'repro.fail',
            providers.gradleProperty('reproFail')
                    .getOrElse('false')

    testLogging {
        events 'failed', 'skipped'
        showStandardStreams = false
        exceptionFormat =
            org.gradle.api.tasks.testing.logging
                .TestExceptionFormat.SHORT
    }
}
~~~

**Explanation:**

- **application** applies the Java plugin and provides the `run` task.
- **java.toolchain 17** selects Java 17 JDK for compilation/tests.
- **options.release=17** pins the Java 17 API/classfile target.
- JUnit Jupiter and JUnit Platform Launcher power the Gradle `Test` task.
- **providers.gradleProperty('reproFail')** reads the user-supplied flag, defaulting to `false`.
- **systemProperty 'repro.fail'** passes the flag into the forked Test JVM.
- **testLogging** prints only test failures/skips and keeps test stdout off.
- Reads no environment secrets; needs no production database, API, or private repository.

The **-PreproFail** flag is a test-safe value, not a credential. Never pass real passwords through CLI project properties and copy them into bug reports.

### 11.4. `src/main/java/demo/repro/App.java`

~~~java
package demo.repro;

public final class App {
    private App() {
    }

    public static String message() {
        return "REPRO_OK:17";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

**Exact stdout of Java Main:**

~~~text
REPRO_OK:17
~~~

### 11.5. `src/test/java/demo/repro/ReproTest.java`

~~~java
package demo.repro;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class ReproTest {

    @Test
    void applicationOutputIsStable() {
        assertEquals("REPRO_OK:17", App.message());
    }

    @Test
    void intentionalFailureOnlyWhenRequested() {
        boolean trigger = Boolean.parseBoolean(
                System.getProperty("repro.fail", "false"));

        assertFalse(trigger, "DEMO_EXPECTED_FAILURE");
    }
}
~~~

There are **two test methods**:

- **applicationOutputIsStable**: always passes while `App` keeps its source unchanged.
- **intentionalFailureOnlyWhenRequested**: passes when `repro.fail=false`, fails when `repro.fail=true` with marker **DEMO_EXPECTED_FAILURE**.

This setup lets you replay the failure without modifying source files. All data in the lab is completely synthetic and contains no secrets.

## 12. Run the Passing Baseline Before Triggering Failure

Linux/macOS:

~~~bash
./gradlew clean test --console=plain
./gradlew -q run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean test --console=plain
.\gradlew.bat -q run
~~~

Expected conditions:

- **:compileJava** and **:compileTestJava** succeed.
- **:test** passes both test methods.
- Process ends with **BUILD SUCCESSFUL**.
- Java Main prints **REPRO_OK:17**.

Direct commands to verify Java without Gradle:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
  -d out src/main/java/demo/repro/App.java
java -cp out demo.repro.App
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\repro\App.java
java -cp out demo.repro.App
~~~

Exact stdout:

~~~text
REPRO_OK:17
~~~

**Limits of the `javac` check:** it proves only that the Java main class runs; it does not validate the Gradle `Test` task, JUnit dependencies, plugin resolution, or the Gradle Wrapper.

## 13. Producing a Reproducible Failure

Run:

~~~bash
./gradlew test \
  -PreproFail=true \
  --console=plain \
  --stacktrace
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat test -PreproFail=true --console=plain --stacktrace
~~~

**Expected result:**

- `:test` **FAILED**.
- One JUnit assertion failure on method **intentionalFailureOnlyWhenRequested**.
- Failure message contains marker **DEMO_EXPECTED_FAILURE**.
- Build ends with **BUILD FAILED** and a non-zero exit code.
- The first test still passes while the second test fails.

The console lines below are **illustrative**, not promising exact ordering or formatting across all Gradle versions:

~~~text
> Task :test FAILED
ReproTest > intentionalFailureOnlyWhenRequested() FAILED
    org.opentest4j.AssertionFailedError: DEMO_EXPECTED_FAILURE

FAILURE: Build failed with an exception.
* What went wrong:
Execution failed for task ':test'.
BUILD FAILED
~~~

**This is not a Gradle bug.** It is a test designed to fail on that input. In real bug reports, replace the marker and failure trigger with your actual failure mechanism while preserving the minimalist reproducer style.

### 13.1. Why Is This Command More Reliable Than "Clicking Test"?

- The Wrapper pins the Gradle version.
- The CLI flag controls state explicitly.
- Test class and method have stable names.
- No hidden environment variables required.
- No dependence on production source code.
- The same command runs on CI, Linux/macOS, and Windows with clear shell syntax differences.
- The expected failure signature carries an easy-to-match marker.

### 13.2. Performing the Reverse Verification

~~~bash
./gradlew test \
  -PreproFail=false \
  --console=plain
~~~

This time **BUILD SUCCESSFUL** is expected as both tests pass. If toggling the flag still fails, investigate the environment/test runner rather than filing an issue claiming "fully controlled reproduction" before verifying.

### 13.3. When the Test Failure Does Not Appear

Possible causes:

- `test` task reported `NO-SOURCE` or the JUnit engine did not discover tests.
- Executed the IDE's native JUnit runner instead of the Gradle `Test` task, omitting `systemProperty`.
- Wrong `build.gradle` or not in the project root.
- Wrong flag name (**-PreproFail** vs. **-DreproFail**).
- Test configuration overridden.
- JUnit source failed to compile due to missing `testRuntimeClasspath`.
- Build already failed earlier during dependency resolution before reaching tests.

Inspect task outcomes instead of concluding the bug "vanished".

## 14. Gathering Minimal Evidence for the Lab

A reasonable evidence bundle:

~~~text
Version:
  ./gradlew --version

Reproducer:
  settings.gradle
  build.gradle
  src/main/java/demo/repro/App.java
  src/test/java/demo/repro/ReproTest.java
  Gradle Wrapper files

Command:
  ./gradlew test -PreproFail=true --console=plain --stacktrace

Expected:
  Two tests pass when -PreproFail=false.
  When true: one intentionally failing test, marker DEMO_EXPECTED_FAILURE.

Actual:
  :test FAILED, JUnit AssertionFailedError:
  DEMO_EXPECTED_FAILURE.

Environment:
  Gradle Wrapper version, JDK Gradle JVM, toolchain 17, OS.
~~~

Once you have an MRE, the recipient **does not need 20 screenshots** or all of `~/.gradle`. Share a small archive of the source if the repo contains no private data, or paste the files as code blocks in an internal ticket.

### 14.1. Capturing Logs Properly Without Losing the Exit Code

On Linux/macOS you can redirect stdout+stderr to a file:

~~~bash
./gradlew test \
  -PreproFail=true \
  --console=plain \
  --stacktrace \
  > repro.log 2>&1

result=$?
tail -n 100 repro.log
exit "$result"
~~~

This script avoids **set -e**, allowing it to capture the exit code and exit with that exact code. Never use **|| true** to hide failures, and never treat the log file existing as test success.

To write a file while still viewing the console live, you can use **tee** with shell pipefail, noting POSIX shells and Bash handle pipeline exit statuses differently. The example above prioritizes clarity and cross-shell compatibility.

PowerShell:

~~~powershell
& .\gradlew.bat test -PreproFail=true --console=plain --stacktrace *> repro.log
$code = $LASTEXITCODE
Get-Content repro.log -Tail 100
exit $code
~~~

The **tail/Get-Content** step applies only to synthetic MREs. For logs from real systems, **scan and redact before distributing or printing** lines that could hold credentials. `repro.log` must also have proper permissions and retention.

### 14.2. Excerpt Only the Relevant Parts

Example excerpt for a real report:

~~~text
Command: ./gradlew test -PreproFail=true --console=plain
Outcome: > Task :test FAILED
Test: demo.repro.ReproTest.intentionalFailureOnlyWhenRequested
Cause: org.opentest4j.AssertionFailedError: DEMO_EXPECTED_FAILURE
Exit: non-zero
~~~

This is enough for someone else to re-run the lab. When a full stacktrace is needed, attach a reviewed copy via appropriately restricted permissions rather than pasting everything into a public ticket.

## 15. Finding the Smallest Failing Test

If a suite is huge yet one test fails, run that class or method alone.

Assuming the lab sources:

~~~bash
./gradlew test \
  --tests 'demo.repro.ReproTest.intentionalFailureOnlyWhenRequested' \
  -PreproFail=true \
  --console=plain \
  --stacktrace
~~~

If the failure still reproduces, the reproducer may need just one test method and minimal dependencies.

### 15.1. Watch Out for Order-Dependent Failures

Some flaky bugs appear only when running **the full suite** due to shared mutable state, static caches, fixed TCP ports, or databases. Running a single method makes the error disappear. In that case, do not force the MRE down to one test; keep **the smallest group of tests** that still triggers the interaction.

### 15.2. Watch Out for JVM Fork-Dependent Failures

**maxParallelForks** and **forkEvery** affect concurrency and isolation in the `Test` task. If the failure occurs only when two classes execute in parallel, preserve that configuration in the MRE and note CPU/worker limits. Changing `maxParallelForks=1` to "fix" it can mask a race condition.

## 16. Minimizing Dependency Resolution Failures

If the failure happens before tests run, shift focus from test code to **coordinates, repositories, and version resolution**.

Collect:

- Requested dependency coordinate and version constraint.
- Failing configuration: `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, `annotationProcessor`.
- Repository type, ordering, and sanitized URL.
- Proxy/TLS/auth method by category, without sending credentials.
- Online/offline state.
- Gradle Wrapper version and flags.
- Exact 401/403/404/PKIX error or variant mismatch.

Useful commands:

~~~bash
./gradlew dependencies \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

and for a real module:

~~~bash
./gradlew dependencyInsight \
  --dependency junit-jupiter-api \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

These commands apply to the **root single-project lab**. In a multi-project build, prefix the project task path such as **:app:dependencies** and **:app:dependencyInsight**.

### 16.1. `dependencies` Does Not Always Download Every JAR

The dependency graph report may resolve only metadata. Artifact download errors can surface only when **compileJava** or **test** actually needs the JAR file. Never substitute a passing graph report for a failing download and claim the issue is resolved.

### 16.2. `--offline` Is a Conditional Experiment

~~~bash
./gradlew test --offline --console=plain
~~~

If dependencies are missing from the cache, an offline failure is **expected behavior**, not proof of the original root cause. If offline passes while online fails due to a repository timeout, that is a helpful clue, though metadata and cache still need checking.

### 16.3. `--refresh-dependencies` Is Not a Cache-Wipe Command

~~~bash
./gradlew test \
  --refresh-dependencies \
  --console=plain
~~~

Gradle checks metadata/checksums and reuses cached artifacts if unchanged. Explicitly note if you enabled this flag due to suspected stale metadata; avoid enabling it by default in every reproducer, as it alters resolution behavior and adds network traffic.

### 16.4. Avoid Exposing Private Repository Credentials

A 401 error should be described like:

~~~text
Repository: internal Maven proxy (hostname redacted)
Requested: org.example:artifact:1.2.3
HTTP status: 401
Authentication type: token
Credential value: REDACTED
~~~

If sources are private and coordinates are confidential, use an internal support channel or spin up a dummy dependency on an authorized sandbox server. Never leak private artifact coordinates in public issues.

## 17. Configuration Cache Errors: Reproduce via A/B Testing

Configuration cache reuses state from the configuration phase. It is distinct from the task output build cache.

When an error occurs only when enabled:

~~~bash
./gradlew help --configuration-cache --console=plain
./gradlew help --no-configuration-cache --console=plain
~~~

If only **--configuration-cache** fails, include both outcomes and the Gradle configuration cache problems report if generated. Never wipe all of `~/.gradle` to make the error disappear temporarily.

### 17.1. Saving Configuration-Cache Problems Reports Selectively

Gradle generates configuration cache reports in **build/reports/configuration-cache/** or paths printed in the console, depending on version. Attach the relevant report after review; never upload raw files from `.gradle/configuration-cache/` since that is internal state and can contain environment details.

### 17.2. IDE Sync and Configuration Cache

IDE import/sync and Gradle task execution use different mechanisms. Per Gradle docs, IDE sync does not use the configuration cache the same way task execution does; therefore, "sync fails while `--no-configuration-cache` helps the `test` task" does not prove configuration cache caused the sync failure.

### 17.3. Do Not Abuse Warning Mode

**--configuration-cache-problems=warn** must not be left enabled permanently to validate broken configuration. When reporting a bug, preserve the original failure mode; only test warn mode intentionally when investigating compatibility, and note that it changed the condition.

## 18. Build Cache / Up-to-Date Errors: When to Use `--rerun-tasks`?

If someone reports "I edited the source yet the task didn't run", inspect its status first:

~~~bash
./gradlew compileJava --info --console=plain
~~~

- **UP-TO-DATE**: Gradle sees current inputs/outputs are valid.
- **FROM-CACHE**: output restored from the task output build cache.
- Task runs with no suffix: may still use incremental compilation internally.
- **NO-SOURCE/SKIPPED**: check source sets and skip conditions.

Diagnostic command to force the action:

~~~bash
./gradlew compileJava \
  --rerun-tasks \
  --no-build-cache \
  --console=plain
~~~

**Do not reach for these flags first if the original bug is a broken incremental build.** They hide task avoidance state. Capture two sets of evidence:

1. The original command with `--info` showing Gradle skipping/caching.
2. A separate forced-execution command checking whether the bug depends on incremental/caching mechanisms.

### 18.1. Avoid Uncontrolled Deletion of Outputs and Caches

`clean` can erase evidence of bugs that appear only during incremental builds. Deleting **~/.gradle/caches/** can trigger thousands of dependency re-downloads, disrupt other projects, and mask bugs. Test with a **dedicated Gradle User Home** or workspace/repo clone instead of wiping shared data.

## 19. Daemon and JVM Errors

An error such as:

~~~text
Gradle build daemon disappeared unexpectedly
~~~

requires different evidence than a JUnit assertion:

- Gradle Wrapper version.
- Java runtime running Gradle.
- Memory flags: **org.gradle.jvmargs** (redacted if sensitive).
- Container/cgroup memory limits.
- OOM killer events and native crash logs if any.
- Daemon log excerpt immediately preceding the crash.
- OS/architecture.
- Concurrency level, task count / JVM test workers.

Gradle Daemon logs typically live under **GRADLE_USER_HOME/daemon/<version>/**. Never upload the entire Gradle User Home as it can contain credentials, caches, and private metadata.

### 19.1. `--no-daemon` Is a Test, Not a Universal Fix

~~~bash
./gradlew help --no-daemon --console=plain
~~~

This asks Gradle not to reuse a persistent Daemon normally. Under certain JVM configurations, Gradle may still spawn a **single-use daemon** to execute the build; do not describe it as "zero background JVM processes".

If the error occurs only with a persistent Daemon, examine JDK/JVM args, init scripts, and cross-invocation state. Do not force `--no-daemon` on every developer build without accounting for the performance cost.

### 19.2. `--stop` Affects More Than One Task

~~~bash
./gradlew --stop
~~~

Stops Gradle daemons for that Gradle version/user home; it can disrupt other builds running under the same user. Run only with clear reason, ideally in a managed workspace/agent; do not make `--stop` the opening step of every reproducer.

### 19.3. JVM Debugging

Gradle supports debugging build logic via **-Dorg.gradle.debug=true**. Opening a debugger port or waiting to attach alters timing and introduces security exposure; use only on trusted machines and never expose debug ports publicly. Omit this flag from an MRE if short logs suffice to reproduce.

## 20. Failures Occurring Only on CI or Only on One Machine

Build a controlled comparison table:

| Attribute | Local | CI | Significance |
| --- | --- | --- | --- |
| Wrapper version | Per `--version` | Per `--version` | Must match when comparing the same build |
| JVM running Gradle | JDK vendor/version | JDK vendor/version | Can differ even when toolchain is 17 |
| Java toolchain | 17 | 17 | Check path / JDK provisioning |
| OS/architecture | Windows x64 | Linux x64 | File separators/case/permissions differ |
| Locale/timezone | Record if relevant | Record if relevant | Date/formatting tests easily flake |
| Gradle args | IDE/run config | CI workflow args | `--parallel`/cache/offline differ |
| Cache state | Warm | Cold/remote cache | Not a correctness bug by itself |
| Network/proxy | Direct | Proxy/mirror | TLS/repository issues |
| Filesystem | NTFS | ext4/overlayfs | Case sensitivity/permissions |
| Env variables | Local | CI secret store | Never dump raw values |

There is no need to collect the whole environment; record only **differences relevant to your hypothesis**.

### 20.1. When the Bug Does Not Happen on a Developer Machine

- Run the same Wrapper.
- Run the exact task and flags from CI.
- Match the JDK/OS (via container if permitted).
- Record timezone/locale when tests depend on them.
- Try fixed inputs/fixtures, clocks, and random seeds.
- Check filesystem case sensitivity.
- Test managed clean dependencies/workspaces.
- Inspect test worker parallelism and resource limits.

### 20.2. Reproducers Should Not Need Real Secrets

If a CI bug appears only with a real secret/token, use a mock server, fake credentials, and synthetic response bodies to preserve the failure mode. If a bug strictly requires real credentials that cannot be mocked, report internally through an authorized channel rather than posting a public MRE.

## 21. Bug Disappears After "Clearing Cache": Not Yet Conclusive

The command:

~~~bash
./gradlew clean
~~~

deletes outputs managed by the `clean` task, **without deleting the local build cache or downloaded dependency cache by default**. If the failure vanishes, ask:

- Was the bug caused by stale generated output?
- Is the input/output model broken?
- Was a Build Cache entry defective?
- Was the IDE import model stale?
- Was dependency metadata refreshed?
- Did daemon/process state change?
- Does a task run only when its output does not exist?

Never close a ticket as "corrupt cache" solely because `clean` helped.

### 21.1. Optimizing Diagnostic Experiments

| Experiment | What It Tests | What It Does Not Prove |
| --- | --- | --- |
| `clean test` | Fresh workspace outputs | Dependency cache was cleared |
| `--no-build-cache` | Skips restoring task outputs | Task action definitely ran if `UP-TO-DATE` |
| `--rerun-tasks` | Bypasses up-to-date task avoidance | Build cache was deleted from disk |
| `--no-configuration-cache` | Does not reuse config state | IDE sync has no state |
| `--offline` | Disables network resolution | Cached dependencies match expected versions |
| `--refresh-dependencies` | Checks dependency freshness | Every artifact re-downloaded |
| `--no-daemon` | Skips persistent daemon reuse | Zero JVM processes spawned |
| `--max-workers=1` | Reduces concurrency | Bug is definitely a race condition |
| `--no-parallel` | Disables parallel project execution | All Test workers run serially if `maxParallelForks>1` |

Each flag is an **experimental variable**. Never paste a CLI line with 12 flags without explaining what each one changed.

## 22. Logs and Sensitive Data: Principles of Minimal Collection

Common leak sources:

- Environment variable dumps and Java system properties.
- Repository URLs containing user/password/query tokens.
- HTTP authorization headers.
- CI mask placeholders and decoded logs.
- Stack traces containing absolute home paths.
- Test assertion messages holding emails, payloads, or API tokens.
- JUnit XML, HTML, and Build Scans.
- Daemon logs, configuration caches, and ZIP artifacts.
- Plugin-specific debug reports.

### 22.1. Never Print a Secret Just to Check If It Exists

Do not write:

~~~groovy
// ANTI-PATTERN: never run with real credentials.
logger.lifecycle(System.getenv('PRIVATE_TOKEN'))
~~~

Check only presence/absence when genuinely needed, keeping in mind even configured-status can be metadata. Never pass tokens via CLI **-Ppassword=...** and paste that command into an issue report.

### 22.2. Redact Systematically

Before sharing logs:

1. Create a **copy** of the log; never alter original evidence when preservation is needed.
2. Identify credentials, PII, private URLs, local usernames, and business-sensitive names.
3. Replace them with consistent markers: **[REDACTED_TOKEN]**, **[REDACTED_HOST]**, **[REDACTED_USER]**.
4. Keep message categories, HTTP statuses, task paths, and source locations intact for investigation.
5. Check encoded and multiline forms, not just plain single-line string replacement.
6. Re-read the final copy; ensure "redaction" did not accidentally create phantom causes.
7. Share via authorized channels with limited retention.

### 22.3. Why Shouldn't Build Scans Be Made Public Automatically?

Gradle docs warn that scans contain console logs, error traces, test results, and environment data. On link-shared scan services, anyone holding the link can view that data. Organizations need policies; if unsure, attaching safe excerpts and a small reproduction is enough to open an issue.

### 22.4. If a Token Has Already Been Exposed

Do not merely delete the log. Notify your security team, revoke/rotate credentials per policy, restrict access to scans/artifacts, audit CI/backup copies, fix the leak source, and test again with a synthetic canary. Any publicly exposed credential must be assumed compromised.

## 23. Keep Reproducers Runnable from a Clean Checkout

A solid MRE check:

1. Copy into a **separate directory** with no build outputs.
2. Include only necessary sources, configs, and Wrapper.
3. Exclude **.gradle/**, **build/**, **.idea/**, or hidden local JARs unless those artifacts themselves are the bug condition.
4. Document JDK requirements and commands.
5. Run the exact documented commands.
6. Confirm the exact same failure signature.
7. Have a teammate or clean CI sandbox run it without private credentials.
8. If a public Maven artifact is needed, pin the version and verify its source.
9. Document required environment concisely.
10. If it fails to reproduce, explain what is missing instead of claiming it is ready.

### 23.1. `.gitignore` for an MRE

~~~gitignore
.gradle/
build/
out/
.idea/
*.iml
repro.log
*.hprof
hs_err_pid*.log
~~~

Do not commit generated outputs, cached credential files, heap dumps, or raw logs. If the bug occurs only with a generated file present, produce it via a deterministic script or sample task and document the inputs rather than committing random cache blobs.

### 23.2. A Good README Beats a Huge Undocumented Archive

At the MRE root, add:

~~~markdown
# Minimal Gradle reproducer

Requirements:
- JDK 17 available
- Compatible Gradle Wrapper included

Steps:
1. Run ./gradlew test -PreproFail=false --console=plain
2. Expect BUILD SUCCESSFUL
3. Run ./gradlew test -PreproFail=true --console=plain
4. Expect :test FAILED with DEMO_EXPECTED_FAILURE

Actual environment:
- Fill using sanitized ./gradlew --version output

No private data, credentials or external services required.
~~~

On Windows use **.\gradlew.bat**. In real bug reports, replace the intentional test failure with the minimized original bug.

## 24. Diagnosing Errors in Plugins / Gradle Build Logic

If the error appears right when applying a plugin:

- Keep the exact plugin ID and version.
- Keep minimal `pluginManagement` repositories if needed.
- For binary plugins in `buildSrc`/included builds, keep minimal implementation sources.
- For convention plugins, keep script/plugin files minimal rather than swapping in another plugin that alters the classpath.
- Run **./gradlew help --stacktrace** to reproduce the configuration phase.
- Compare the same Wrapper against the last-known-good plugin version.
- Check the Gradle compatibility matrix and API deprecations.
- If filing against Gradle core, attempt to reproduce without community plugins; if impossible, note the plugin dependency explicitly.

### 24.1. A Plugin Version Bump Can Be a Regression

Run an A/B test:

~~~text
A: plugin version X -> pass
B: plugin version Y -> fail
Everything else: same
~~~

This is an experiment pattern, not real version numbers. Do not blame Gradle core when only a community plugin version changed.

### 24.2. Do Not Disable Validation Just to Pass the Build

If Gradle reports missing task property annotations or configuration-cache violations, preserve the accurate warnings/errors and model inputs/outputs properly. Do not use **doNotTrackState** or warn mode as a "fix" without understanding correctness impacts.

## 25. OS-Specific Failures

### 25.1. Case Sensitivity

Windows and macOS filesystems may be case-insensitive, while Linux is typically case-sensitive. If source imports **`Demo.App`** while the file sits at **`demo/App.java`**, the error may surface only on Linux CI. Reproducers must preserve exact path and package casing and note filesystem behavior.

### 25.2. Executable Permission

On Linux/macOS:

~~~bash
chmod +x gradlew
./gradlew --version
~~~

If the repo committed wrong permissions, fixing the executable bit is an intentional change—note it in the bug report. On Windows, use **gradlew.bat** rather than forcing `chmod`.

### 25.3. Paths, Quoting, and Encoding

- Quote paths containing spaces.
- Never hardcode **C:\Users\...** into cross-platform builds.
- Prefer Gradle **file(...)** and **layout.projectDirectory** over manual string path concatenation.
- Use UTF-8 for Java text files.
- Tests should not assume LF vs. CRLF line endings unless normalized.
- If the bug triggers only on Unicode filenames or accented paths, use a **synthetic Unicode fixture** without real user names.

## 26. Failures Masked by Task Cache / Up-to-Date

A bug report for a custom task:

~~~text
Expected: output changes when input changes
Actual: task is UP-TO-DATE with stale output
~~~

Must include:

- Task type / custom action.
- `@Input`/`@InputFile`/`@OutputFile` annotations or `TaskInputs` DSL.
- Files/scalar values affecting output.
- Two-invocation sequence from input A → input B.
- `--info` logs showing task decision.
- Secret-free contents or checksums of outputs.
- Gradle Wrapper version.

Do not pass **--rerun-tasks** alone in the MRE, as it hides the bug. Include both the normal command and the forced-execution command to demonstrate the contrast.

### 26.1. When a Task Is `FROM-CACHE`

`FROM-CACHE` means outputs were restored from the build cache without running `TaskAction`. If the bug occurs only on cache hits, preserve **--build-cache** and safe steps to populate the cache entry; otherwise, recipients will not observe the failure.

### 26.2. When a Task Has No Sources

A `Test` task reporting **NO-SOURCE** does not prove tests pass. If a user reports the test runner found zero tests, keep the `sourceSets`/`Test` task configuration and a minimal test class.

## 27. Flaky Failures vs. Deterministic Reproducers

An error occurring once in 100 runs requires more evidence than a consistent failure.

Record:

- Total trials and failure count.
- Seed or randomized order if applicable.
- `maxParallelForks`/`forkEvery`/Gradle `max-workers`.
- CI resource limits, timezone, and locale.
- Shared databases, ports, or temp directories.
- Timestamp (in UTC) of failures, omitting unnecessary user metadata.
- Relevant log excerpts matching the failure signature.
- Reproducible test sources and fixtures.

Never write "reproduces 100%" after only two runs.

### 27.1. Do Not Force Artificial Determinism

If setting `testForks=1` makes a race vanish, report that as a finding—do not call it "fixed" if production runs with `testForks=4`. For flaky bugs, the smallest reproducer may require two concurrent tasks or a multi-iteration loop.

### 27.2. Describing Probability

Illustrative example:

~~~text
Runs: 30
Failures: 6
Observed failure rate: 20%
Environment: Linux x64, 4 workers
Signature: resource already in use
~~~

These are **hypothetical numbers**, not measured lab results.

## 28. Structuring a Bug Report in an Issue / Ticket

A practical template:

~~~markdown
# Gradle issue: [short symptom description]

## Summary
One sentence describing the failure and triggering conditions.

## Environment
- Gradle Wrapper: [exact number]
- Gradle JVM: [vendor/version]
- Java toolchain: [version]
- OS/architecture: [enough to reproduce]
- IDE/version: [only if relevant]
- Plugin/dependency versions: [relevant ones]

## Reproduction
Link/source of sanitized MRE.
1. Run ...
2. Run ...
3. Observe ...

## Expected
Describe expected behavior.

## Actual
Task outcome, exception class/message, and failure signature.

## Minimal log excerpt
Only needed lines, preserving task path and root cause.

## Isolation attempts
- With / without IDE
- With / without configuration cache
- Other one-variable tests (if performed)

## Frequency
N attempts, M failures.

## Privacy and attachments
No secrets/PII; attached files reviewed.
~~~

This is a **copyable document template**, not a file required in user repos. Replace bracketed placeholders with authorized real data—never leave placeholders in an active issue.

### 28.1. Good Issue Titles

Poor: **Gradle broken**.

Better: **Gradle Test task fails during JUnit Platform execution on JDK 17 when X is enabled**.

Even better once verified: **Custom Test task loses JVM system property when configuration cache is enabled**. State causes as facts only after proving them with an MRE; while suspecting, say "appears to" or lead with the symptom.

### 28.2. Keep Expected and Actual Separate

Expected should not say "build should succeed" if the lab task is designed to fail. For real bug reports, state the contract clearly: "the test task is configured with `systemProperty reprodFlag=true`, and the test JVM should read that value" or "`compileJava` must recompile when an input file changes".

## 29. Right-Sizing Artifacts: Keep What Matches the Error Type

| Error Type | Artifacts to Send | Unneeded by Default |
| --- | --- | --- |
| Compiler | Small Java source, `build.gradle`, compiler diagnostic | Full JUnit HTML |
| JUnit failure | One test class, test config, failure XML excerpt | Full test suite archive |
| Dependency resolution | Coordinates, repo types/order, resolution cause | Cache directories holding all JARs |
| IDE sync | Sanitized IDE version/settings + sync error + CLI comparison | Project-wide screenshots |
| Configuration cache | Relevant problems report + minimal plugin/task logic | All of `.gradle/configuration-cache` |
| Daemon crash | Tail of daemon log + JDK/memory limits | Full Gradle User Home |
| Wrong `UP-TO-DATE` | Two-run sequence, declared inputs/outputs, `--info` | `--rerun-tasks`-only log |
| Performance regression | Same workload/version, profile/timings, repeat count | One random run |
| Build Scan failure | Scan link if approved, relevant error sections | Public scan of a private repo |
| CI-only failure | Workflow task command, runner/JDK/OS, sanitized failure | Secrets, full env dump |

Match collected artifacts to the failure instead of attaching everything "just in case".

## 30. Common Mistakes When Creating MREs

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending only a `BUILD FAILED` screenshot | Missing command and root cause | Send Gradle failure report + command |
| Omitting Wrapper version | Others run a different Gradle | Include Wrapper and `--version` |
| Mixing up Project SDK and Gradle JVM | Wrong JDK conclusions | Record each JVM explicitly |
| Sending full `--debug` logs | Noise and data exposure risk | Start with `--stacktrace`/`--info` |
| Over-redacting | Root cause becomes unreadable | Use consistent markers, keep categories |
| Not redacting private URLs | Leaks server/tokens | Sanitize before sharing |
| Dropping the offending plugin | Reproducer stops failing | Shrink step by step, keep signature |
| Running only with pre-existing `build/` | Hidden workspace state | Test on a fresh checkout |
| Copying `~/.gradle` into archive | Bloat/caches/secrets leaked | Send only sources + Wrapper |
| Changing 5 flags at once | Cannot tell which caused the change | A/B test one variable at a time |
| Using `--refresh-dependencies` by default | Alters network behavior | Use only for resolution issues |
| Using `--rerun-tasks` for up-to-date bugs | Masks the bug | Keep the original command first |
| Using `--offline` on an empty cache | Triggers a different error | Note cache state |
| Running only inside the IDE | Unclear if Gradle or IDE bug | Try Wrapper CLI |
| Disabling parallelism to "fix" races | Masks the real race | Preserve original concurrency in MRE |
| Ignoring test counts | `NO-SOURCE`/`SKIPPED` treated as pass | Check JUnit XML/results |
| Losing exit codes with `tee`/redirection | False-green CI | Capture status and exit with it |
| Pasting unrelated stack frames | Cause gets lost | Excerpt the cause chain |
| Sending full JUnit reports containing PII | Leaks test data | Synthetic fixtures, sanitize |
| Publishing unapproved Build Scans | Exposes internal info externally | Request approval or use local logs |
| Deleting original logs during incidents | Loses forensic evidence | Quarantine per runbook |
| Omitting frequency on flaky bugs | Recipient fails to reproduce | N trials / M failures |
| MRE URLs needing real tokens | Not self-contained | Mock/synthetic dependency |
| Not re-running MRE after shrinking | Bug may have disappeared | Re-run every step and on clean checkout |
| OS-incompatible shell commands | Recipient cannot execute | Provide Bash/PowerShell equivalents |
| Sending links accessible only to creator | Maintainer cannot open | Use appropriate sharing permissions |

## 31. Practice Exercises

### Exercise 1 — Basic Reproducer

Create all four source/config files of the lab using Java 17 and the Gradle Wrapper. Run the passing baseline, then enable **`-PreproFail=true`**. Record task name, test method, failure marker, and exit code.

### Exercise 2 — Trimming Logs

Run with `--console=plain`, `--stacktrace`, then `--info`. Pick the shortest excerpt proving the test marker and task failure. Explain why `--debug` is unnecessary.

### Exercise 3 — Comparing IDE and CLI

Import the lab in your IDE. Run `:test` via the Gradle task, then run the native JUnit runner. Check whether **`repro.fail`** reaches the test JVM; explain any difference.

### Exercise 4 — Changing Gradle JVM

Record `--version` of the Wrapper and the Java toolchain. If the IDE uses a different JDK, align the Gradle JVM and repeat without editing Java sources in the same step.

### Exercise 5 — Packaging the MRE

Create a copied folder containing only `settings.gradle`, `build.gradle`, `src/**`, and Wrapper scripts/JAR/properties. Run from the new path without `build/` or `.gradle`.

### Exercise 6 — Test Filter

Use **`--tests`** to run only `intentionalFailureOnlyWhenRequested`. Verify the failing test produces the same marker.

### Exercise 7 — Configuration Cache A/B

Run the same command with `--configuration-cache` and `--no-configuration-cache`. Record real outputs; do not blame configuration cache if both fail due to the intentionally failing test.

### Exercise 8 — Cache Behavior

Try `--no-build-cache` and `--rerun-tasks` in the lab. Distinguish intentional test failure from task outcomes and caching; never use them to mask an incremental build bug outside the lab.

### Exercise 9 — Dependency Error vs. Test Error

In a test branch, change the JUnit version to a nonexistent coordinate. Observe the failure shift from **`:test FAILED`** to **dependency resolution FAILED**. Restore the real dependency and note the difference.

### Exercise 10 — Redaction

Take a mock log containing a username, fake token, and internal hostname. Produce a sanitized version keeping HTTP status, task path, and cause intact without exposing values.

### Exercise 11 — PowerShell Capture

Run the intentional failure via `.\gradlew.bat`, redirect `*> repro.log`, capture `$LASTEXITCODE`, and exit with that code. Why shouldn't you use a command that always exits 0?

### Exercise 12 — IDE Sync

`./gradlew help` succeeds, yet suppose IDE sync fails. List three IDE details to collect and why compiler logs are not necessarily needed.

### Exercise 13 — Plugin Interaction

In a safe test project, add plugins and remove them incrementally. Each step, record whether the failure signature persists. When a plugin is necessary, keep its version in the MRE.

### Exercise 14 — Flaky Tests

Suppose tests fail 4/20 times with `maxParallelForks=4` yet pass 20/20 with `forks=1`. Draft an issue report stating the concurrency hypothesis without claiming the root cause is already proven.

### Exercise 15 — Confidential Repro

Design a synthetic fixture for a bug triggered by Unicode payloads and long paths without placing customer data into a public issue.

### Exercise 16 — Daemon Failure

Suppose the Gradle Daemon is OOM-killed on CI. Choose which log excerpts and memory/JVM data to collect and which data must stay out of public issues.

### Exercise 17 — Documentation Quality

Hand the MRE to a teammate with only JDK 17 and the Wrapper, without verbal instructions. If they get stuck, document the missing step and update the README.

## 32. Self-Check Questions

1. What is an MRE and what is its most important criterion?
2. Does "minimal" mean keeping only a single Java file?
3. Why must the Gradle Wrapper be preserved in an MRE?
4. What does `./gradlew --version` prove?
5. Why record Java toolchain and Gradle JVM separately?
6. Why is `./gradlew help` a useful configuration-phase check?
7. What does CLI `help` passing while IDE sync fails suggest?
8. How do `--stacktrace` and `--info` answer two different questions?
9. Why not start with `--debug`?
10. Is `--console=plain` a security option?
11. When is a Build Scan useful yet not authorized for publishing?
12. Why shouldn't you send all of `~/.gradle`?
13. Why should redaction be consistent?
14. When removing a module, what must be re-verified?
15. When an error occurs only with an included build, can you omit the included build from the MRE?
16. Which command enables the intentional test failure in the lab?
17. Which command runs the passing baseline tests?
18. How many JUnit test methods does the lab have?
19. What is the expected failure marker?
20. Should you file the intentional JUnit failure as a Gradle bug?
21. Which commands run the Java App independently of Gradle?
22. What is the exact stdout of the App?
23. What does `--tests` help isolate?
24. Does `--no-build-cache` always force the task action to run?
25. Which bugs can `--rerun-tasks` mask?
26. What does `--offline` failing on an empty dependency cache mean?
27. Does `--refresh-dependencies` re-download every JAR?
28. How does configuration cache differ from task output build cache?
29. Does `--no-daemon` guarantee zero single-use daemons?
30. When should you avoid stopping daemons on a shared machine?
31. Why do CI-only bugs need OS/locale/CPU constraints recorded?
32. Is a 4/20 failure deterministic?
33. Why use synthetic credentials in MREs?
34. Why can't a scan URL replace access control?
35. Once a secret appears in a log, what action matters more than just deleting the file?
36. When redirecting logs, how do you preserve the exact exit code?
37. What are the essential sections of an issue report?
38. Does a `NO-SOURCE` task prove tests pass?
39. Why does changing multiple flags at once ruin an experiment?
40. What defines a reproduction good enough for a maintainer to act on?

**Suggested Answers:** (1) smallest example still reproducing the bug; (2) no, retain triggering conditions; (3) pins the Gradle distribution; (4) Gradle runtime/JVM/OS; (5) they can differ; (6) isolates configuration; (7) IDE/Tooling API/import; (8) cause chain vs. execution diagnostics; (9) noise and secret leak risk; (10) no; (11) when servers/policies aren't approved; (12) holds caches/logs/credentials; (13) preserves structure; (14) same failure signature; (15) no, if it's a required condition; (16) `-PreproFail=true`; (17) `./gradlew test -PreproFail=false`; (18) two; (19) `DEMO_EXPECTED_FAILURE`; (20) no; (21) `javac --release 17`, `java -cp`; (22) `REPRO_OK:17`; (23) one class/method; (24) no, `UP-TO-DATE` still applies; (25) incremental/up-to-date bugs; (26) artifact not cached yet, normal; (27) no; (28) config reuse vs. task outputs; (29) no; (30) when it disrupts other builds; (31) environments differ; (32) no; (33) avoids leaking real credentials; (34) needs proper access control; (35) revoke/rotate; (36) capture status and exit with that code; (37) command, environment, expected, actual, MRE, log excerpt; (38) no; (39) fails to isolate the cause; (40) someone else runs it from a clean checkout and hits the same error.

## 33. Pre-Issue Submission Checklist

- [ ] Clearly stated the topic: IDE sync, compiler, dependency, test, daemon, cache, or configuration.
- [ ] Included the exact command using the Gradle Wrapper, not just global Gradle.
- [ ] Distinguished expected and actual clearly.
- [ ] Provided a reproducible failure signature for the relevant task/class/method.
- [ ] Recorded trial count / frequency if flaky.
- [ ] MRE is genuinely small without stripping triggering conditions.
- [ ] Reproducer runs from a fresh checkout/folder with no hidden local state.
- [ ] Includes `settings.gradle`, `build.gradle`, minimal source/test, and Wrapper.
- [ ] Contains no production credentials, confidential sources, or policy-restricted customer PII.
- [ ] Included Gradle Wrapper version and Gradle runtime JVM.
- [ ] Included Java toolchain version when Java compilation/testing is involved.
- [ ] Included OS/architecture and IDE version where relevant.
- [ ] Distinguished Gradle CLI tasks from IDE sync / IDE-native runners.
- [ ] Tried `./gradlew help` to classify configuration issues where appropriate.
- [ ] Read the failure report before cranking up logging.
- [ ] Used `--stacktrace`/`--info` only when adding necessary evidence.
- [ ] Did not run `--debug` or `--scan` without approval.
- [ ] Did not attach full environment dumps or Gradle User Home.
- [ ] Reviewed/redacted logs, preserving root cause and task path.
- [ ] Checked JUnit XML/HTML if attached.
- [ ] Did not delete original evidence during incident/forensic work.
- [ ] Did not stack multiple flags together distorting reproduction conditions.
- [ ] Recorded cache/offline/daemon tests as experimental variables.
- [ ] Did not use `--rerun-tasks` to hide `UP-TO-DATE` issues.
- [ ] Did not use `clean` or cache deletion as "proof of fix".
- [ ] Checked test counts and failures, avoiding `NO-SOURCE` confusion.
- [ ] Provided a copy-pasteable command the recipient can run directly.
- [ ] Included a brief README stating prerequisites, steps, and output signature.
- [ ] Chose a sharing channel for repo/logs/scans aligned with data classification.
- [ ] Documented negative/elimination tests without overclaiming.
- [ ] Tagged or contacted the owner/maintainer of the relevant component.

## 34. Official Documentation

- [Gradle — Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html)
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html)
- [Gradle — Logging and Output](https://docs.gradle.org/current/userguide/logging.html)
- [Gradle — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Gradle — JVM Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html)
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Enable Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_enabling.html)
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — Troubleshooting Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html)
- [Gradle — Build Scans](https://docs.gradle.org/current/userguide/build_scans.html)
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html)
- [Gradle — Problems API](https://docs.gradle.org/current/userguide/reporting_problems.html)

**Conclusion:** A valuable Gradle bug report is not measured by log line count. It needs **the smallest reproducer that still fails**, **the exact command**, **a failure signature pointing to the cause**, **relevant Gradle/JDK/IDE environment details**, **sensitive-data-reviewed log excerpts**, and **single-variable isolation checks**. Classify the failure first, test with the Wrapper CLI, step up logging as needed, re-verify after each reduction step, and preserve real exit codes. When a maintainer can run the reproducer from a clean checkout and observe the exact failure without needing your secrets or local machine history, the bug report has achieved its goal.