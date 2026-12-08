# Exit Codes, Failure Statuses, and Stopping the Execution Chain

When a build command finishes, the runner typically looks at the final line to see whether it succeeded or failed. However, to understand exactly what happened, you need to distinguish three concepts: **process exit code**, **individual task status**, and **how failures propagate through the workflow**.

One task can fail while some other independent tasks still execute. A task can also be skipped without being an error. A Gradle command can return a non-zero exit code even after completing several units of work in the task graph. Conversely, a verification step can be configured not to fail the build even when issues are detected. Without distinguishing these cases, operators easily misread CI results, overlook failures, or stop a pipeline at the wrong time.

## 1. What Is a Process Exit Code?

When a program terminates, the operating system provides the calling process with an integer value called an **exit code** or **exit status**. This value signals to a shell, script, or calling program whether the process that just ran completed in a way the program considers successful.

The common convention on Unix-like operating systems and in many command-line tools is:

- `0`: the process reports success.
- Non-zero: the process reports an error or a special status requiring caller handling.

Do not assume every non-zero code has the same meaning. A tool might use `1` for general errors, `2` for invalid arguments, or custom codes to express domain outcomes. Read the contract of the tool being invoked if you need to distinguish individual codes.

For example, when running the Gradle Wrapper:

```bash
./gradlew build
```

If the build completes successfully, the Gradle process usually returns code `0`. If a task fails and the build is reported as failed, the Gradle process returns a non-zero code. CI relies on this exit code to decide whether the current step passed.

The key point is that the exit code belongs to the **entire invoked process**. It is not a code for a single task, nor does it fully describe all tasks that ran. To know which tasks succeeded, were skipped, or failed, inspect task outcomes and Gradle logs.

## 2. How Shells Use Exit Codes

The shell uses the exit status of the previous command to decide whether to continue a command chain. In Bash, the `$?` variable holds the exit code of the command that just ran:

```bash
./gradlew test
test_status=$?

if [ "$test_status" -eq 0 ]; then
    echo "Tests passed"
else
    echo "Tests failed with exit code $test_status"
    exit "$test_status"
fi
```

You can use `&&` to run the next command only after the previous command succeeds:

```bash
./gradlew test && ./gradlew bootJar
```

If `test` returns a non-zero code, the shell does not run `bootJar` in the chain above. This is how commands are chained conditionally on success.

Conversely, the `;` operator only separates commands; it does not require the previous command to succeed:

```bash
./gradlew test; ./gradlew bootJar
```

Written this way, the shell still invokes `bootJar` after `test` finishes, even if tests failed. The final exit code of the chain will normally be the code of the last command, so a failure in the first command can be masked unless the script saves and checks its exit code separately.

In PowerShell, after running a native program such as `gradlew.bat`, you can read the exit code via `$LASTEXITCODE`:

```powershell
./gradlew.bat test
$testStatus = $LASTEXITCODE

if ($testStatus -ne 0) {
    throw "Gradle test failed with exit code $testStatus"
}

./gradlew.bat bootJar
if ($LASTEXITCODE -ne 0) {
    throw "Gradle bootJar failed with exit code $LASTEXITCODE"
}
```

`$?` in PowerShell reflects the success status of the last statement as PowerShell evaluates it; `$LASTEXITCODE` holds the integer exit code from the most recent native program. When checking the exact result of a Gradle process, read `$LASTEXITCODE` immediately after that command, before invoking another native program.

## 3. Gradle Exit Codes and Task Statuses

Gradle executes a build through multiple tasks. Each task can have its own outcome, while the Gradle process returns a single final exit code for the entire build invocation.

Example:

```text
> Task :compileJava
> Task :processResources
> Task :classes
> Task :compileTestJava
> Task :test FAILED
> Task :jar

BUILD FAILED
```

This is an illustrative log format showing that a build may execute some tasks before or independently of a failing task. When the build fails, the Gradle process returns a non-zero code even though several tasks completed.

Common statuses in Gradle logs include:

| Displayed status | Meaning |
|---|---|
| `SUCCESS` or task completes without error label | The task executed and completed successfully |
| `UP-TO-DATE` | Inputs and outputs tracked by Gradle remain valid; the task does not need to re-run actions |
| `FROM-CACHE` | Outputs were restored from the build cache instead of executing actions |
| `NO-SOURCE` | No matching sources for the task to process |
| `SKIPPED` | The task was skipped due to a condition or skip configuration |
| `FAILED` | The task failed and Gradle recorded an error |

Statuses like `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED` do not equate to failure. They are often valid outcomes of a build. Read the context and reason a task was skipped rather than simply searching for the keyword `SKIPPED` and concluding the build failed.

An `UP-TO-DATE` task does not mean output data was forgotten either. It means Gradle determined declared inputs/outputs did not need re-execution under the task's checking mechanism. If a task has under-declared inputs, an `UP-TO-DATE` result can still mask a build design bug; therefore, accurate input/output declarations are essential.

## 4. How Failures Propagate in the Task Graph

Suppose `packageApp` needs the output of `compileJava`, and `publishApp` needs the artifact produced by `packageApp`:

```mermaid
flowchart TD
    A[compileJava] --> B[packageApp]
    B --> C[publishApp]
    A --> D[runIndependentReport]
```

If `compileJava` fails, `packageApp` cannot proceed because its required inputs were not validly produced. The `publishApp` task cannot run either because it depends on `packageApp`. The `runIndependentReport` branch does not depend on compilation outputs and may still run depending on Gradle's execution policy and graph.

The principles are:

- Tasks depending on a failed task cannot execute normally in the graph; Gradle skips or does not execute them because their prerequisites did not complete.
- Independent tasks that do not need outputs from the failed task can proceed.
- The final build invocation is still marked failed if a failed task was not handled in a way that lets the build succeed.
- Finalizer tasks can be scheduled to run after the finalized task, even when that task fails.

Therefore, one failing task does not necessarily mean every process in the graph is immediately aborted. What matters is the dependency relationship: any task needing the failed task's result cannot continue along that path.

## 5. Default Behavior and the `--continue` Option

When a task fails, Gradle by default stops branches depending on the failed result and may continue tasks independent of that branch. The `--continue` option tells Gradle to continue executing independent tasks in the graph after encountering a failure, instead of stopping early under default behavior.

```bash
./gradlew build --continue
```

Example graph:

```mermaid
flowchart TD
    A[compileMain] --> B[testUnit]
    A --> C[packageJar]
    D[generateDocs] --> E[checkDocs]
    B --> F[verifyRelease]
    C --> F
    E --> F
```

Suppose `testUnit` fails:

- `verifyRelease` cannot complete because it depends on `testUnit`.
- `packageJar` may still execute if it does not depend on outputs produced by `testUnit`.
- The independent `generateDocs` and `checkDocs` documentation branch can continue.
- The build still fails because `testUnit` failed.

`--continue` is useful when you want to collect multiple failures in a single run, such as running multiple independent test suites or checking multiple modules. It does not turn a failure into a success, nor does it allow dependent tasks to use outputs that were not validly generated.

Choose the appropriate policy:

- For fast development loops, stopping early can keep feedback short and focused.
- For CI running multiple independent checks, `--continue` can provide a more complete report in one run.
- For release or deployment steps, ensure all mandatory conditions pass before moving forward.

Do not use `--continue` as a way to ignore failures. After Gradle finishes collecting results, the pipeline must still read the final exit code and decide whether to allow subsequent steps.

## 6. How Dependencies and Ordering Affect Failures

To understand stopping the execution chain, remember the difference between dependency and ordering:

| Relationship | Pulls task into graph? | When the earlier task fails |
|---|---|---|
| `dependsOn` | Yes | Dependent task cannot run normally because prerequisite failed |
| `mustRunAfter` | No | Only orders tasks if both are already in the graph; does not create a dependency |
| `shouldRunAfter` | No | Only an ordering hint; does not pull task into graph |
| `finalizedBy` | Yes, as a finalizer | Finalizer is scheduled after the finalized task, even when that task fails |

Example:

```groovy
tasks.named('integrationTest') {
    finalizedBy(tasks.named('stopTestEnvironment'))
}
```

If `integrationTest` fails, `stopTestEnvironment` still needs to run to clean up the temporary test environment. If only `mustRunAfter` were used to place `stopTestEnvironment` after `integrationTest`, the cleanup task would not be brought into the graph automatically when invoking only `integrationTest`.

For a publish task, the proper relationship is usually depending on artifact-producing and verification tasks. Do not use only `mustRunAfter` with a test task if publishing genuinely requires tests to pass. An ordering relationship does not guarantee the earlier task succeeded; it only orders two tasks if both are requested together.

## 7. Finalizers and Cleanup Work on Failure

Some tasks open resources or create temporary state: starting a database container, launching a test server, creating temporary directories, or provisioning an environment. If the main task fails, cleanup still needs to occur.

Gradle supports `finalizedBy` to declare a finalizer task:

```groovy
tasks.register('startTestEnvironment') {
    doLast {
        println 'Starting temporary test environment'
    }
}

tasks.register('runIntegrationChecks') {
    dependsOn(tasks.named('startTestEnvironment'))
    doLast {
        println 'Running integration checks'
        // Check work may fail.
    }
}

tasks.register('stopTestEnvironment') {
    doLast {
        println 'Stopping temporary test environment'
    }
}

tasks.named('runIntegrationChecks') {
    finalizedBy(tasks.named('stopTestEnvironment'))
}
```

This example only illustrates task relationships. In a real project, start/stop tasks need to invoke appropriate environment management APIs or tools and handle cases where the environment did not finish starting cleanly.

A finalizer is not a mechanism to turn a failed build into a successful one. If the main task fails, the build still fails even if the finalizer cleans up successfully. If the finalizer also fails, Gradle can report an additional cleanup failure. Therefore, inspect both the main failure and any finalizer failures in reports.

## 8. Is Skipping a Task a Failure?

Not every task needs to run in every build. Gradle supports several ways to skip tasks conditionally.

Example `onlyIf`:

```groovy
tasks.register('publishPreview') {
    onlyIf {
        providers.gradleProperty('publishPreview').orNull == 'true'
    }

    doLast {
        println 'Publishing preview artifact'
    }
}
```

The task only executes its actions when the condition is true. If the condition is false, the task is skipped; skipping itself does not mean the build failed.

Some common cases:

- **No sources:** the task has no matching source files to process (`NO-SOURCE`).
- **Outputs still valid:** the task does not need to re-run (`UP-TO-DATE`).
- **Outputs in cache:** Gradle restores outputs (`FROM-CACHE`).
- **Condition not met:** the task is skipped (`SKIPPED`).
- **Task disabled:** the task is not executed per configuration.

When reading reports, look up the skip reason if it matters to the workflow. If a publish task is skipped because the publish flag was not enabled, that may be intended behavior. If a mandatory file-generating task is skipped due to a misconfigured condition, the workflow may fail to produce expected outputs even though the build did not report an error.

Therefore, a pipeline must distinguish **a task did not fail** from **business conditions were satisfied**. For example, a skipped security check task is not a passing check. If that check is mandatory, the pipeline must confirm the task actually ran or explicitly record the exemption reason.

## 9. Handling Exit Codes from External Programs

Gradle tasks can invoke external programs such as Docker, Git, a script, or a verification tool. The child process's exit code can determine whether the Gradle task succeeds or fails.

With an `Exec` task, Gradle treats a non-zero exit code as an execution error by default and fails the task. You can use `ignoreExitValue = true` when you want to read the exit code yourself and decide how to handle it:

```groovy
tasks.register('runExternalCheck', Exec) {
    commandLine 'some-check-tool', '--report', 'build/reports/check.json'
    ignoreExitValue = true

    doLast {
        int code = executionResult.get().exitValue
        if (code != 0) {
            throw new GradleException("External check failed with exit code ${code}")
        }
    }
}
```

This example lets the task read the exit code and explicitly throw a `GradleException` to mark failure. If a tool uses non-zero codes to indicate non-fatal outcomes, the build can classify them according to the tool's contract. Do this explicitly, with logging and clear acceptance criteria.

Do not set `ignoreExitValue = true` and then ignore the exit code. Without checking `executionResult`, the task can complete as if everything were fine even though the child process reported an error. That loses failure signals needed by CI.

If invoking processes from a shell script, also preserve the child process's exit code. The following example stops the chain when the check fails:

```bash
some-check-tool --report build/reports/check.json
check_status=$?

if [ "$check_status" -ne 0 ]; then
    echo "External check failed: $check_status"
    exit "$check_status"
fi

./gradlew bootJar
```

If the tool returns a non-zero exit code yet the script still returns `0` at the end, the CI system may mistakenly treat the whole step as successful. Always propagate errors or map exit codes according to a clearly defined rule.

## 10. Test Failures and Fail-Fast Policies

The `test` task normally marks the build as failed if any tests fail. However, configuration options affect how long testing continues and whether results fail the build.

### Stopping early within a test task

With Gradle's `Test` task, the `failFast` property can request stopping further test execution within the same task after encountering the first failure:

```groovy
tasks.named('test') {
    failFast = true
}
```

This governs how the test task processes its own test suite. It differs from `--continue`, which concerns whether Gradle continues other independent tasks in the task graph after a task fails.

### Not failing the build when tests fail

The `Test` task has an `ignoreFailures` property. If set to `true`, the task does not fail the build solely because tests failed:

```groovy
tasks.named('test') {
    ignoreFailures = true
}
```

This is a choice with major impact on quality gates. Test reports can still record failed tests, yet the task does not propagate the error in the default way to fail the build. If using this option, another step must read the report and enforce an explicit policy. Do not enable it just to keep the pipeline green.

A safe principle is that mandatory tests must have their results verified. If tests did not run, were skipped, or failed yet were ignored, the pipeline should not automatically treat that as proof of passing quality.

## 11. How CI/CD Uses Failure Outcomes

In CI/CD, each step is usually executed by a runner or shell. If a step runs Gradle and Gradle returns a non-zero code, the CI system normally marks the step as failed. Subsequent steps may be skipped according to the CI platform's default conditions.

Conceptual pipeline example:

```mermaid
flowchart TD
    A[Compile and test] -->|Exit code 0| B[Package artifact]
    A -->|Exit code non-zero| X[Mark pipeline failed]
    B -->|Success| C[Verify artifact]
    B -->|Failure| X
    C -->|Pass| D[Publish release]
    C -->|Fail| X
    D -->|Success| E[Deploy]
    D -->|Failure| X
```

Example shell script for a simple pipeline:

```bash
set -e

./gradlew clean test
./gradlew bootJar
./gradlew verifyDistribution
```

In Bash, `set -e` tells the shell to exit when a simple command fails in many ordinary contexts. However, `set -e` rules have exceptions involving `if`, `while`, `&&`, `||`, pipelines, and command substitution. For critical scripts, understand the exact shell semantics or check exit codes explicitly rather than relying on `set -e` as an absolute error-catching mechanism.

In GitHub Actions or similar CI platforms, a command step normally fails automatically when the process returns a non-zero code. If a step uses `continue-on-error` or an always-running condition like `always()`, the pipeline can continue after an error. These features should be used for clear purposes, such as uploading logs or reports after test failures; release and deployment steps still need proper success conditions.

## 12. Diagnosing When Execution Stops or Continues Incorrectly

When a build or pipeline behaves unexpectedly, identify which layer decided to stop:

1. **Child program:** did an external tool return a non-zero exit code?
2. **Gradle task:** which task was recorded as `FAILED`, and which exception or log explains the error?
3. **Task graph:** does the next task depend on the failing task, or does it only have an ordering relationship?
4. **Skip configuration:** is the task affected by `onlyIf`, `enabled`, `ignoreFailures`, or another condition?
5. **Finalizer:** was a cleanup task scheduled and did it complete?
6. **Shell/CI:** was the exit code preserved, forwarded, or accidentally overwritten by a subsequent command?

Some typical scenarios:

| Symptom | Possible cause | How to check |
|---|---|---|
| Gradle reports `BUILD FAILED` yet some tasks finished | One task failed after other tasks completed | Inspect the task list and failure details |
| Dependent task did not run after error | Prerequisite failed | Check `dependsOn` edges in the graph |
| Independent task did not run after error | Execution policy/graph or task condition prevented it from running | Try `--continue` to collect independent results and inspect logs |
| Script continues after failing Gradle command | Used `;`, ignored exit code, or continue configuration | Check `$?`, `$LASTEXITCODE`, shell/CI conditions |
| Build is green despite failing tests | `ignoreFailures`, `continue-on-error`, or bypassed gate | Check Test configuration and pipeline conditions |
| Cleanup task did not run | Finalizer not declared or not in the graph | Check `finalizedBy` and task logs |
| Build fails again after main error already occurred | Finalizer or result-collection step also failed | Read the entire failure report, not only the first error |

When running Gradle, helpful options include:

```bash
./gradlew build --info
./gradlew build --stacktrace
./gradlew build --continue
./gradlew build --dry-run
```

- `--info` provides additional execution information.
- `--stacktrace` displays the stack trace to find technical causes.
- `--continue` allows continuing independent tasks after a task fails.
- `--dry-run` displays the planned task graph without executing actions.

`--dry-run` cannot confirm whether tasks succeed when actually run. `--continue` does not fix root causes either. They are tools for observing and collecting results.

## 13. Designing an Appropriate Failure Policy

A good build pipeline clearly classifies mandatory work and supporting work.

**Mandatory steps** typically include compilation, required tests, artifact verification, security checks, and configuration verification. If these steps fail, you should not proceed to publish or deploy that version.

**Supporting steps** may include generating secondary reports, collecting logs, sending notifications, or cleaning up resources. Some steps should continue even when tests fail to provide diagnostic information. For these steps, you can use `--continue`, finalizers, or CI conditions to ensure they run at the right time.

When designing, answer the questions:

- Which tasks are mandatory gates for release?
- Which tasks can run independently to collect additional results?
- Which tasks need a finalizer to release resources?
- Which tasks are allowed to be skipped, and are skip conditions logged?
- Are any tasks ignoring failures via `ignoreFailures` or shell scripts?
- Does the pipeline preserve the final exit code of critical commands?
- Does the deploy step depend on artifact verification results and the selected version?

Do not turn every error into a non-fatal warning just to get the pipeline to finish. Nor should you halt every supporting task the moment one test fails if the team needs complete reports or must clean up the environment. Model continuation conditions according to the meaning of each task.

## 14. Key Takeaways

Exit codes are process-level signals; task outcomes are work-unit-level results; the task graph determines which unit of work depends on which. When a task fails, tasks needing its results cannot proceed normally, while independent tasks can continue according to Gradle's policy. `--continue` helps collect more results yet does not make the build succeed. `finalizedBy` helps perform cleanup after a task, even when the main task fails.

At the shell and CI level, check and propagate exit codes accurately. At the Gradle level, distinguish failed tasks from tasks that were skipped, up-to-date, or restored from cache. Combining these layers gives a build pipeline that reports errors honestly, halts release steps when mandatory conditions fail, and still completes supporting diagnostic or cleanup work.
