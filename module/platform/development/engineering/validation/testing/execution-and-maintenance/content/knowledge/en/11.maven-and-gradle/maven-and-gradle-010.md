# Capturing Exact Reproduction Commands for Failing Test Runs

When a test fails in CI or on a teammate's machine, the first investigation step is usually to re-run the test. However, a rerun is useful only if it reproduces the same conditions that triggered the original failure. Running the same test class under a different module, JDK, profile, environment variable, feature flag, dataset, or working directory can yield a different result and lead to wrong conclusions.

With Maven and Gradle, a test command depends on many factors: wrapper and build tool versions, goals or tasks, selected modules, test filters, profiles, project properties, JVM arguments, environment variables, and shell quoting behavior. Teams must therefore save the **complete execution command together with run context**, not just a test name or a terminal screenshot.

A good reproduction record tells someone else which directory to run from, which build to check out, which tool and arguments to pass, which preconditions are required, and where original results are stored. This lesson explains how to capture and store exact reproduction commands for failing runs, select the right tests in Maven/Gradle, preserve evidence, and distinguish a valid reproduction from a run under altered conditions.

After this lesson, learners can:

- Explain why a test name alone is insufficient to reproduce a run.
- Capture commands, working directories, wrappers, JDKs, modules, and relevant configurations.
- Re-run a single test or test group using Maven Surefire/Failsafe.
- Re-run a specific test or task using Gradle.
- Record profiles, properties, JVM arguments, and environment variables safely.
- Preserve logs, reports, builds, commits, and data from the initial failure.
- Handle differences across PowerShell, Command Prompt, Bash, and CI shells.
- Create run manifests so others can reproduce and trace results.
- Distinguish retries, reruns, and clean builds during failure investigation.

## 1. Why Capture the Exact Reproduction Command?

### 1.1. One Test Has Many Execution Conditions

A class or method name identifies only part of a run. For example, the same **OrderServiceTest.rejectsExpiredCoupon** test can behave differently depending on:

- JDK and JVM version.
- Maven/Gradle wrapper and plugins.
- Module or project selected in a multi-module build.
- Test engine and test library versions.
- Profiles, properties, and JVM arguments.
- Environment variables and secret references.
- Feature flags and effective configuration sets.
- Initial data, fixtures, and execution order.
- Working directory and shell.
- Whether caches, up-to-date tasks, or stale build outputs were used.

If a test fails on JDK 21 with the `test-staging` profile, re-running on JDK 17 with a `local` profile is not reproducing the same conditions. Passing in that subsequent run does not prove the original defect disappeared.

### 1.2. Distinguishing Commands, Context, and Evidence

A reproduction package needs at least three categories of information:

| Category | Contents | Question Answered |
|---|---|---|
| Execution command | Executable, arguments, task/goal, test selector | What exact command ran? |
| Context | Working directory, commit, JDK, wrapper, env, config, data | Under what conditions did the command run? |
| Evidence | Console logs, test reports, stack traces, artifacts, run ID | Where are initial results and failures stored? |

A command does not replace context. For instance, a Gradle test command does not show which JDK was used or which properties were applied. Context also does not replace evidence: a complete manifest without reports or logs makes it difficult to locate where the failure occurred.

### 1.3. Goal of the Reproduction Run

Before re-running, clarify the goal:

- **Exact reproduction:** attempt to recreate the same conditions to confirm the failure.
- **Isolation:** narrow scope to one test or small group to isolate the trigger.
- **Diagnostic variation:** intentionally change one condition such as JDK, profile, or dataset to test a hypothesis.
- **Regression verification:** re-run after fixing the bug to verify new behavior.

Explicitly record each run's goal. A diagnostic variation must never be logged as an exact reproduction because conditions changed.

## 2. Capturing Information Immediately When a Test Fails

The best evidence is captured at the moment CI or the runner detects a failure. Do not wait until the environment changes to reconstruct details.

### 2.1. Run Identification Metadata

Record:

- CI Run ID or local run identifier.
- Start/end timestamps and timezone.
- Repository, branch, commit SHA, and working tree state.
- Build number or release candidate.
- Module/project and test class/method.
- Test engine and JUnit/TestNG version if applicable.
- Runner/agent, operating system, and architecture.
- Attempt number if retried.
- Links to job, test reports, and artifacts.

Commit SHA matters more than branch name because branches continue moving after a run. If the working tree has uncommitted changes, record the relevant patch or file list per internal policy; never place secrets into artifacts.

### 2.2. Tooling and Runtime Details

With Maven, capture:

~~~bash
./mvnw --version
java -version
~~~

With Gradle, capture:

~~~bash
./gradlew --version
java -version
~~~

On Windows PowerShell:

~~~powershell
.\mvnw.cmd --version
java -version

.\gradlew.bat --version
java -version
~~~

Note whether a wrapper exists and was used or whether a globally installed Maven/Gradle was invoked. Wrappers are generally more reproducible because they pin the build tool version in the repository. However, JDK versions must still be recorded separately; wrappers do not automatically ensure every machine uses the same JDK.

### 2.3. Working Directory

Save the current working directory when running the command. Relative paths, config files, scripts, and test data may resolve relative to the working directory.

PowerShell example:

~~~powershell
Get-Location
~~~

Bash example:

~~~bash
pwd
~~~

In multi-module builds, record both the repository root and the selected module/project. Do not record only the build file name, since the same file name can appear in many directories.

### 2.4. Gathering Context Before Logs Expire

Pipelines may wipe workspaces after job completion or keep artifacts only briefly. Preserve reports, console logs, and metadata inside the job immediately. If reproduction is needed days later, you must know which commit, dataset version, and configuration can still be restored.

## 3. Identifying the Right Maven Wrapper, Goal, and Module

### 3.1. Prefer the Maven Wrapper

When a repository includes the Maven Wrapper, use the source-controlled script:

- Linux/macOS: **./mvnw**
- Windows: **mvnw.cmd** or **.\mvnw.cmd** in PowerShell.

The wrapper reads the Maven version from the repository and downloads the exact distribution if absent. Global **mvn** may run a different version than CI.

Check wrapper files:

~~~text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
~~~

Do not edit the wrapper or Maven version just to re-run a bug when the goal is exact reproduction. If you suspect the wrapper itself is the cause, create a separate diagnostic run and document the change.

### 3.2. Choosing the Right Maven Goal

Common goals:

| Goal | Purpose |
|---|---|
| test | Run unit tests in the Maven `test` phase |
| integration-test | Execute `integration-test` phase steps, typically via Failsafe |
| verify | Run checks through `verify`, including verifying integration test results |
| package | Build the artifact and run preceding phases |
| clean | Delete previous build outputs |

For integration tests configured with Maven Failsafe, typically run **verify** so post-integration result verification executes. Running **integration-test** alone can skip Failsafe's verification step.

Inspect the project's actual lifecycle and plugins. Do not assume every repository shares the same Surefire/Failsafe configuration.

### 3.3. Selecting a Module in Multi-Module Maven

If a failure occurs in one module, use **-pl** to select the project. Add **-am** to build required upstream dependency modules.

~~~bash
./mvnw -pl :orders-service -am test
~~~

On Windows:

~~~powershell
.\mvnw.cmd -pl :orders-service -am test
~~~

**-pl** takes a project selector, typically `:artifactId` or a module path. **-am** instructs Maven to build required upstream projects too. If CI ran only one module without building dependencies, adding **-am** changes scope and stops being an exact reproduction. Copy the exact selection flags from the original job.

### 3.4. Recording Profiles and Properties

Maven uses **-P** to activate profiles:

~~~bash
./mvnw -Ptest-staging test
~~~

Use **-D** to set user properties:

~~~bash
./mvnw -Dtest.profile=staging -Dfeature.checkoutV2=false test
~~~

Properties affect tests only if the POM, plugins, or application actually read and forward them to the right layer. Do not assume every **-Dname=value** automatically becomes a system property on the forked test JVM under every Surefire setup. Check plugin configurations such as **systemPropertyVariables**, **systemProperties**, or project-specific configuration mechanisms.

### 3.5. Saving Surefire Test Selectors

With Maven Surefire, **-Dtest** commonly filters classes or methods:

~~~bash
./mvnw -pl :orders-service -Dtest=OrderServiceTest test
~~~

Methods can be selected where supported by the plugin/provider:

~~~bash
./mvnw -pl :orders-service -Dtest=OrderServiceTest#rejectsExpiredCoupon test
~~~

Method filtering depends on Surefire version and test provider. With JUnit Jupiter, verify the active plugin/provider supports that selector. If the selector is ignored, do not silently drop the filter, run the entire suite, and report results as if only one method ran.

Save the actual number of discovered and executed tests to verify the selector matched the target.

### 3.6. Maven Failsafe for Integration Tests

Failsafe typically uses **-Dit.test** to select integration tests:

~~~bash
./mvnw -pl :orders-service -Dit.test=OrderApiIT verify
~~~

When selecting methods, syntax and support also depend on Failsafe/provider versions. Check reports and test counts rather than assuming the selector applied.

Do not use **-Dtest** instead of **-Dit.test** when integration tests are configured via Failsafe. Targeting the wrong plugin can result in zero tests running or running unit tests by mistake.

## 4. Identifying the Right Gradle Wrapper, Task, and Project

### 4.1. Prefer the Gradle Wrapper

When a repository includes the Gradle Wrapper, use:

- Linux/macOS: **./gradlew**
- Windows: **gradlew.bat** or **.\gradlew.bat** in PowerShell.

Check version:

~~~bash
./gradlew --version
~~~

~~~powershell
.\gradlew.bat --version
~~~

The wrapper pins the Gradle version in **gradle/wrapper/gradle-wrapper.properties**. Record both the Gradle version and the JVM used by the wrapper.

### 4.2. Identifying the Right Task

Common tasks:

| Task | Purpose |
|---|---|
| test | Run unit tests of the project |
| integrationTest | Integration test task if declared by the project |
| check | Run checks wired into the verification lifecycle |
| build | Build and run checks wired into `build` |
| clean | Delete build outputs |
| tasks | List runnable tasks |

`integrationTest` is not a built-in task in every project. It is typically created by a plugin or build script. Check actual tasks in the repository and the original CI command.

### 4.3. Selecting a Project in Multi-Project Gradle

Gradle uses project paths to specify a project:

~~~bash
./gradlew :orders-service:test
~~~

On Windows:

~~~powershell
.\gradlew.bat :orders-service:test
~~~

Project paths begin with **:** and can nest across levels, e.g., **:services:orders:test**. Do not replace it with root **test** if CI ran only one subproject.

### 4.4. Filtering Tests with `--tests`

The Gradle `Test` task supports filtering by class or method:

~~~bash
./gradlew :orders-service:test --tests 'com.example.orders.OrderServiceTest'
~~~

Selecting a single method:

~~~bash
./gradlew :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon'
~~~

Wildcards follow Gradle's filter rules:

~~~bash
./gradlew :orders-service:test --tests '*OrderServiceTest*'
~~~

Quote selectors so the shell does not interpret special characters. Afterward, check the test report to confirm the right test was selected. If zero tests match, handle it explicitly instead of treating an empty task as PASS.

### 4.5. Properties and JVM Arguments in Gradle

Gradle distinguishes several parameter types:

| Syntax | Purpose |
|---|---|
| `-Pname=value` | Project property, readable by build scripts |
| `-Dname=value` | System property of the Gradle process |
| `--tests ...` | Test filter for the `Test` task |
| `--args ...` | Arguments for application run tasks, not a general test selector |
| `-Dorg.gradle.jvmargs=...` | Configures the Gradle daemon JVM via the corresponding property |

A Gradle daemon system property is not automatically forwarded to forked test JVMs. When tests need system properties, the build script must configure **Test.systemProperty(...)** or **systemProperties** accordingly. Document whether each property targets Gradle, the test JVM, or the application under test.

Example using a project property:

~~~bash
./gradlew :orders-service:test -PtestProfile=staging
~~~

Use this command only if the project's build script or plugin reads **testProfile** and applies it to tests.

## 5. Recording the Full Command, Not Just the Test Selector

A reproduction command must preserve every component capable of affecting outcomes:

1. Executable or wrapper.
2. Build tool options.
3. Project/module selector.
4. Profiles and properties.
5. Test task/goal and test selector.
6. JVM arguments if any.
7. Required environment variables.
8. Working directory.
9. Shell and quoting style.

### 5.1. Complete Maven Command Example

~~~bash
./mvnw \
  -pl :orders-service \
  -Ptest-staging \
  -Dtest.profile=staging \
  -Dtest=OrderServiceTest#rejectsExpiredCoupon \
  -e \
  test
~~~

This is an illustrative example. Module names, profiles, and properties must come from the actual failing run. **-e** asks Maven to print full error details. Avoid enabling **-X** by default because debug output is massive and may expose sensitive plugin or environment settings.

### 5.2. Complete Gradle Command Example

~~~bash
./gradlew \
  :orders-service:test \
  --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' \
  -PtestProfile=staging \
  --stacktrace \
  --info
~~~

**--stacktrace** prints stack traces and **--info** raises log verbosity. Detailed logs may contain internal paths, account names, or config values; review and redact before sharing.

### 5.3. Preserving Argument Order and Quoting

Shells interpret quotes, spaces, wildcards, and special characters differently. The same command string can be parsed differently across PowerShell, Command Prompt, and Bash.

PowerShell example:

~~~powershell
.\gradlew.bat :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' --stacktrace
~~~

Bash example:

~~~bash
./gradlew :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' --stacktrace
~~~

Specify the shell and version when commands depend on quoting. For multi-line commands, store the exact executable form or CI script rather than reconstructing commands from console screenshots, which can drop quotes or flags.

### 5.4. Saving Commands as Scripts When Appropriate

When commands are long or require many environment variables, save a reproduction script inside investigation artifacts or an approved directory. The script should:

- Specify the working directory clearly.
- Check that the wrapper exists.
- Validate required environment variables without printing secrets.
- Preserve exact argument ordering.
- Log runtime versions.
- Propagate the build tool's exit code.
- Contain no literal credentials or tokens.

Do not alter repository scripts solely to investigate one bug without review. Store investigation scripts separately in run artifacts.

## 6. Capturing Relevant Environment and Configuration

### 6.1. Environment Variables

Record required environment variable names and non-sensitive values. For secrets, record only that the variable was provided, its source reference, or an allowed version ID; never record the value.

Manifest example:

~~~yaml
environment:
  APP_PROFILE: test-staging
  FEATURE_CHECKOUT_V2: "false"
  PAYMENT_SANDBOX_URL: "<configured; value omitted>"
  PAYMENT_API_TOKEN: "<provided by secret manager; value omitted>"
~~~

Never copy unfiltered output of **env**, **set**, or **Get-ChildItem Env:** into artifacts. Those commands can leak tokens, passwords, cookies, keys, or other sensitive data.

### 6.2. JVM and Test Runtime

Record:

- Java vendor and version.
- JVM arguments such as heap size, encoding, timezone, and system properties.
- Maven/Gradle daemon JVM if different from the test JVM.
- Fork count, parallelism, and worker settings.
- Test engine and dependency versions.
- Locale, timezone, and encoding if tests depend on them.

For example, a timezone-sensitive test may pass on a UTC machine yet fail in another timezone. Recording **java -version** alone is insufficient when the test JVM is configured separately in Surefire or the Gradle `Test` task.

### 6.3. Application Configuration and Feature Flags

Save the config set version, profile, flag snapshot, and sanitized effective values. If dynamic configuration changed during execution, record the timestamp and change event.

Do not assume a command-line property is the final value used by the application. Verify override precedence and effective configuration whenever they affect the failure.

### 6.4. Data and Fixtures

Record dataset IDs, fixture versions, seeds, or sanitized resource IDs. Never put production data or personal information into a run manifest.

If tests depend on database state, record migration/schema versions, seeding steps, and initial state. Running the same command against a database in a different state is not an equivalent reproduction.

## 7. Preserving Logs, Reports, and Exit Codes

### 7.1. Maven Reports

Common directories:

- Surefire: **target/surefire-reports/**
- Failsafe: **target/failsafe-reports/**

Names and paths can be customized in the POM. Archive XML reports, text reports, and relevant console output. XML helps CI parse test statuses; console logs supply build context.

### 7.2. Gradle Reports

Common default directories:

- Test results: **build/test-results/test/**
- HTML reports: **build/reports/tests/test/**

For subprojects, reports reside inside that subproject's build directory. Custom tasks can use different output paths. Archive XML and HTML reports alongside logs so others can inspect per-test status.

### 7.3. Exit Codes Do Not Replace Test Reports

A non-zero exit code usually signals build/task failure, yet does not indicate which test failed or how many were aborted/skipped. Conversely, a task can return exit code `0` when zero tests were selected, depending on configuration.

Always verify:

- Command exit code.
- Actual test count.
- Whether test reports were generated and complete.
- Whether any tests were omitted due to filters or conditions.
- Whether the build halted before reaching the test task.
- Whether report upload failed after tests finished.

### 7.4. Saving Logs in PowerShell

Command output can be saved into an approved artifact location:

~~~powershell
.\mvnw.cmd -pl :orders-service -Dtest=OrderServiceTest#rejectsExpiredCoupon test 2>&1 |
    Tee-Object -FilePath .\reproduction-maven.log
$buildExitCode = $LASTEXITCODE
"BUILD_EXIT_CODE=$buildExitCode"
~~~

With Gradle:

~~~powershell
.\gradlew.bat :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' --stacktrace 2>&1 |
    Tee-Object -FilePath .\reproduction-gradle.log
$buildExitCode = $LASTEXITCODE
"BUILD_EXIT_CODE=$buildExitCode"
~~~

In PowerShell, **$LASTEXITCODE** holds the exit code of the last native executable. Capture it immediately after the build tool pipeline and verify pipeline behavior in your PowerShell version. Do not run another command before reading it, or you may lose the exit code context.

## 8. Distinguishing Rerun, Retry, and Clean Build

These actions serve different purposes. Record explicitly which one was used, since each can alter reproduction conditions.

### 8.1. Rerunning a Test

A rerun executes a test or task again under the same conditions to see if the failure reoccurs. This is usually the first step after saving evidence from the failing run.

Use the right selector and verify test counts. Do not add **clean**, switch JDKs, or change properties in the first exact reproduction attempt if they were absent from the original command.

### 8.2. Automatic Retries

Retries re-run a test after failure according to plugin or framework policy. Retries help identify flaky tests, yet must never overwrite the first attempt's result.

With Maven Surefire, some versions support re-running failed tests via properties such as **rerunFailingTestsCount**. Exact property names and behavior depend on the Surefire version; verify your plugin configuration. With Gradle, retries usually come from plugins or custom build logic; do not assume every Gradle version includes built-in retries by default.

When enabling retries for diagnosis, preserve every attempt and the final outcome. If the first attempt fails and a later attempt passes, reports should indicate `pass-after-retry` or `flaky candidate` per team conventions.

### 8.3. Clean Build

**clean** deletes prior build outputs. It helps when stale artifacts or generated sources are suspected, yet can erase state needed to reproduce the bug.

Sound workflow:

1. Save logs, reports, build outputs, and metadata of the failing run.
2. Attempt exact reproduction without `clean`.
3. If results diverge or stale outputs are suspected, create a separate diagnostic run with `clean`.
4. Document that `clean` was added and compare results.

Never replace initial evidence with post-clean results.

### 8.4. Gradle Caching and Up-to-Date Tasks

Gradle can skip a task if judged `UP-TO-DATE` or restored from the build cache. This can mislead investigators into thinking tests re-ran when the task did not execute.

Useful options for diagnostic runs:

- **--rerun-tasks:** force selected tasks to re-execute.
- **--no-build-cache:** do not restore task outputs from the build cache.
- **--no-configuration-cache:** disable the configuration cache when investigating configuration caching issues.

Do not add these flags by default to exact reproductions. They alter build execution and must be logged as a diagnostic variation.

### 8.5. Maven Incremental State and Clean

Maven can also depend on outputs from prior phases or files inside **target**. If stale outputs are suspected, run once with **clean** after preserving initial evidence. Specify the exact goal, profile, and module, since **clean test** at a multi-module root can affect a wider scope than intended.

## 9. Reproducing a Maven Test End to End

Suppose CI reports that **OrderServiceTest.rejectsExpiredCoupon** failed in the **orders-service** module.

### 9.1. Collecting Initial Run Data

The manifest records:

~~~yaml
run_id: CI-ORDERS-1842
repository: learning-platform
commit: 7f3a2c1
branch: release/2026.12
working_directory: repository-root
build_tool: Maven Wrapper
maven_version: 3.9.x
java_version: 21
module: :orders-service
goal: test
profile: test-staging
test_selector: OrderServiceTest#rejectsExpiredCoupon
environment: staging-test
config_set: orders-staging-v4
attempt: 1
result: FAILED
report: orders-service/target/surefire-reports/
~~~

Versions in this example merely illustrate the format; actual runs must record exact values from logs and wrappers.

### 9.2. Reproduction Command

From repository root:

~~~powershell
.\mvnw.cmd -pl :orders-service -Ptest-staging -Dtest=OrderServiceTest#rejectsExpiredCoupon -e test
~~~

If CI used **-am**, properties, or other flags, keep them intact. Do not invent profiles just because their names look plausible.

### 9.3. Verifying Scope

After running, inspect Surefire reports to confirm the right class/method was selected. If the report has zero tests or more tests than expected, review selectors, plugins, and providers.

Save console logs, XML reports, exit code, and duration. Record reproduction outcome as:

- **Reproduced:** the same failure occurred under equivalent conditions.
- **Not reproduced:** tests ran, yet the failure did not occur.
- **Inconclusive:** unable to run the right test or conditions were incomplete.
- **Environment blocked:** dependencies or environment prevented test execution.

### 9.4. Diagnostic Variations

If exact reproduction does not reproduce the bug, run controlled variations:

- Compare CI and local JDKs.
- Compare profiles and effective properties.
- Verify fixture/data versions.
- Run the method repeatedly to evaluate stability.
- Try a clean build after archiving initial evidence.
- Check differences in parallelism or test order.

Each variation needs a new run ID or attempt and must document the exact factor changed.

## 10. Reproducing a Gradle Test End to End

Suppose CI reports that **com.example.orders.OrderServiceTest.rejectsExpiredCoupon** failed in project **orders-service**.

### 10.1. Collecting Initial Run Data

~~~yaml
run_id: CI-ORDERS-1843
repository: learning-platform
commit: 7f3a2c1
working_directory: repository-root
build_tool: Gradle Wrapper
gradle_version: 8.x
java_version: 21
project_path: :orders-service
task: test
test_selector: com.example.orders.OrderServiceTest.rejectsExpiredCoupon
project_property:
  testProfile: staging
environment: staging-test
config_set: orders-staging-v4
attempt: 1
result: FAILED
report: orders-service/build/reports/tests/test/
~~~

Versions and properties here are illustrative. Capture exact values from the real run.

### 10.2. Reproduction Command

PowerShell:

~~~powershell
.\gradlew.bat :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' -PtestProfile=staging --stacktrace
~~~

Bash:

~~~bash
./gradlew :orders-service:test \
  --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' \
  -PtestProfile=staging \
  --stacktrace
~~~

### 10.3. Verifying Scope and Reports

Verify `:orders-service:test` actually executed and the test report contains the right method. If the task was `UP-TO-DATE` or matched zero tests, the run did not achieve exact reproduction.

Archive XML test results, HTML reports, console logs, and exit code. Record which dependent tasks ran and whether the build cache was used.

### 10.4. Diagnosing Cache or Task State

If Gradle skipped running tests because the task was `UP-TO-DATE`, create a diagnostic run:

~~~bash
./gradlew :orders-service:test \
  --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' \
  --rerun-tasks \
  --no-build-cache \
  --stacktrace
~~~

Explicitly mark this as a diagnostic run forcing task execution. Do not replace exact reproduction results with this result because build state differed.

## 11. Storing Commands and Metadata as a Run Manifest

A manifest is a structured record of the command and execution conditions. It should be stored alongside logs and reports or linked via artifact references.

### 11.1. Recommended Fields

| Category | Fields |
|---|---|
| Identification | `run_id`, `attempt`, `timestamp`, `CI job` |
| Source | `repository`, `branch`, `commit`, `working tree state` |
| Toolchain | Maven/Gradle version, wrapper, JDK vendor/version |
| Execution | `executable`, `arguments`, `working directory`, `shell` |
| Selection | `module/project`, `goal/task`, `test selector`, `test count` |
| Configuration | `profiles`, `properties`, `JVM args`, `config set`, `feature flags` |
| Environment | `OS`, `architecture`, filtered environment variables |
| Data | `dataset/fixture version`, `seed reference`, filtered resource IDs |
| Result | `exit code`, `test statuses`, `duration` |
| Evidence | `console log`, `XML/HTML report`, `stack trace`, `artifact links` |
| Reproduction | `exact command`, `result reproduced/not reproduced`, `deviations` |

### 11.2. General Manifest Example

~~~yaml
run_id: CI-ORDERS-1842
attempt: 1
started_at: "2026-12-11T10:12:30+07:00"
source:
  repository: learning-platform
  commit: 7f3a2c1
  working_tree: clean
toolchain:
  build_tool: maven-wrapper
  build_tool_version: "3.9.x"
  java_vendor: "Temurin"
  java_version: "21"
execution:
  working_directory: repository-root
  shell: PowerShell
  command: >
    .\mvnw.cmd -pl :orders-service -Ptest-staging
    -Dtest=OrderServiceTest#rejectsExpiredCoupon -e test
  module: :orders-service
  goal: test
  test_selector: OrderServiceTest#rejectsExpiredCoupon
configuration:
  profile: test-staging
  config_set: orders-staging-v4
  feature_flags:
    checkout_v2: false
  secrets:
    payment_token: "<provided by secret manager; value omitted>"
result:
  status: FAILED
  exit_code: 1
  report: target/surefire-reports/
evidence:
  console_log: reproduction.log
  test_report: TEST-OrderServiceTest.xml
~~~

This illustrates the structure. Real manifests must record exact versions rather than leaving **3.9.x** or **8.x**. If a command includes secrets or sensitive values, replace them with variable names or safe references; store full executable details inside an access-controlled secret system if workflows truly require it.

### 11.3. Storing Both Raw and Structured Commands

Preserve both:

- **Raw command:** exact string executed by the shell, including quotes and line breaks if present.
- **Parsed metadata:** executable, arguments, project, task, selector, profile, and properties.

The raw command enables reproduction. Parsed metadata enables searching, comparison, and dashboards. Storing only a reformatted command string can break shell invocation reconstruction.

## 12. Security When Saving Commands and Logs

Build commands and logs can expose sensitive information via properties, URLs, headers, system properties, or debug output.

Principles:

- Never put passwords, tokens, private keys, or cookies directly in commands.
- Use a secret manager or role-scoped environment variables.
- Manifests should record only variable names, provisioned status, or secret version references.
- Review logs before attaching them to tickets or sharing outside the team.
- Do not enable broad debug mode without assessing data exposure risk.
- Restrict artifact read permissions and configure appropriate retention.
- Use synthetic or anonymized test data.
- When reproduction requires commands containing secrets, store them in access-controlled systems rather than Markdown, chat, or public issues.

Never pass **-Dpassword=...** or embed credentials in URLs. Those values can appear in process lists, shell history, logs, or build reports.

## 13. Causes of Inaccurate Reproduction Commands

| Mistake | Consequence | Remedy |
|---|---|---|
| Using global Maven/Gradle instead of wrapper | Runs a different build tool version | Use wrapper and record version |
| Running from wrong directory | Relative files or module resolution differ | Record and restore working directory |
| Selecting wrong module/project | Tests fail to run or run too broadly | Preserve `-pl` or Gradle project path |
| Using wrong goal/task | Runs unit tests instead of integration tests | Match Surefire/Failsafe or Gradle task |
| Omitting profiles/properties | Application uses different configuration | Record and pass matching profiles/properties |
| Non-matching filter | Zero tests execute | Check reports and test counts |
| Shell misparses quotes | Selector or argument splits improperly | Store shell and raw command |
| Different JDK | Changes runtime or compiler behavior | Record JDK for both build and test JVMs |
| Cache/up-to-date tasks | Tests did not actually re-run | Check task outcomes; log diagnostic flags |
| Adding `clean` arbitrarily | Destroys state needed to reproduce | Save evidence first; run `clean` separately |
| Retries overwrite first attempt | Loses flakiness signals or initial error | Save all attempts and statuses separately |
| Logs contain secrets | Leaks credentials | Redact logs and use secret references |

## 14. Failure Reproduction Workflow

Apply this workflow to both Maven and Gradle:

1. **Preserve initial evidence:** download console logs, reports, stack traces, artifacts, and metadata before workspace cleanup.
2. **Record source state:** repository, commit, branch, working tree, and build.
3. **Capture toolchain:** wrapper version, JDK, OS, shell, and test engine.
4. **Record command:** executable, arguments, goal/task, module/project, selector, profile, and properties.
5. **Record conditions:** working directory, environment, config set, feature flags, fixtures, and data version.
6. **Verify safety:** strip secrets and sensitive data from shared manifests/logs.
7. **Run exact reproduction:** keep restorable conditions unchanged without arbitrary variations.
8. **Verify tests actually ran:** check test counts, reports, exit code, and task status.
9. **Record outcome:** reproduced, not reproduced, inconclusive, or environment blocked.
10. **Diagnose under control:** vary one factor per separate run, logging deviations and attempts.
11. **Link to defect:** attach run ID, command reference, reports, and reproduction conditions to the defect.
12. **Archive and hand off:** ensure others have access to the manifest, scripts, and required artifacts.

## 15. Reproduction Record Review Checklist

### Commands and Scope

- [ ] Saved the exact raw command.
- [ ] Recorded working directory and shell.
- [ ] Used the proper wrapper or explicitly noted globally installed build tool.
- [ ] Recorded module/project, goal/task, and test selector.
- [ ] Verified selector actually ran the intended tests.
- [ ] Recorded profiles, properties, and JVM arguments.
- [ ] Distinguished build process properties from test JVM properties.

### Environment and Data

- [ ] Recorded JDK vendor/version and OS.
- [ ] Recorded build/commit and working tree state.
- [ ] Recorded config set, feature flags, and environment context.
- [ ] Recorded fixture/dataset version and initial data state.
- [ ] Secrets are referenced only, with values omitted.
- [ ] Logs and artifacts were reviewed for sensitive data.

### Results and Evidence

- [ ] Saved exit code and console log.
- [ ] Saved Surefire/Failsafe or Gradle test reports.
- [ ] Recorded test count and task outcome.
- [ ] Preserved status for each attempt.
- [ ] Explicitly marked exact reproduction vs. diagnostic variation.
- [ ] Linked run ID, defect, and evidence.
- [ ] Someone else can determine how to re-run without guessing parameters.

## 16. Operational Reproducibility Metrics

| Metric | Meaning | How to Use |
|---|---|---|
| Reproduction success rate | Share of failures reproducible under equivalent conditions | Assess information quality and environment stability |
| Time to reproduce | Time from defect receipt to reproduction | Spot gaps in commands, data, or environments |
| Manifest completeness | Share of runs having complete commands, toolchain, and context | Improve CI metadata collection |
| Missing report rate | Share of runs missing test reports or logs | Fix pipeline artifact retention |
| No-test selection rate | Share of filtered commands running zero tests | Check selectors and plugin versions |
| Retry rate | Share of tests requiring retries | Track flaky tests and runtime conditions |
| Environment mismatch rate | Share of reproductions differing from initial environment | Improve runner and toolchain standardization |
| Defects with reproduction command | Share of defects carrying usable commands and context | Improve handoff quality |

Do not treat reproduction success rate as the sole metric. Timing-dependent or distributed-state bugs may be hard to reproduce even with a complete manifest. Conversely, a test passing on rerun does not prove the original defect does not exist. Read metrics together with evidence and differences across runs.

## 17. Operational Principles to Remember

- Save the raw command alongside working directory, shell, and execution context.
- Use Maven/Gradle Wrappers to eliminate build tool version drift.
- Record JDK, module/project, goal/task, and test selector.
- Preserve profiles, properties, JVM arguments, environment variables, and effective configuration.
- Verify tests actually ran using reports and test counts.
- Archive logs, exit codes, reports, and every retry attempt.
- Do not add `clean`, cache bypasses, or retries to an exact reproduction if absent from the original run.
- Use separate diagnostic runs when varying one condition to test a hypothesis.
- Protect secrets and sensitive data across commands, manifests, and logs.
- Link command, run ID, build, fixtures, defect, and evidence.
- Explicitly record outcomes as reproduced, not reproduced, inconclusive, or environment blocked.

An exact reproduction command is an executable record with enough context to explain its result. When Maven/Gradle commands, toolchains, configurations, data, and evidence are saved together, teams can investigate failures systematically, separate product defects from environment drift, and hand off defects without reconstructing runs from memory.
