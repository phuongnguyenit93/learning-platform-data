# Reading Exit Codes Instead of Relying Only on the BUILD SUCCESS Line

When running Maven in a terminal or CI/CD pipeline, many people glance at `[INFO] BUILD SUCCESS` at the end of the log and conclude everything succeeded. That summary line is helpful for human readers, but **programs and the operating system communicate using exit codes (exit statuses)**. Shells, scripts, and CI runners inspect the status of the executed process to decide whether to continue, stop, or fail.

**Standard rule:** exit code `0` means the process reported success; **a non-zero code** means the process reported an error or terminated abnormally. In a typical Maven build, `BUILD SUCCESS` normally pairs with `0`, while `BUILD FAILURE` pairs with a non-zero code. However, the two signals can diverge when wrapper scripts, pipelines, or error-ignoring options like `--fail-never` are involved.

This lesson shows how to read exit codes accurately in Bash (Linux/macOS), Windows PowerShell, and CMD; handle piped logging with `tee`; distinguish Maven's exit status from script/CI statuses; and verify that a "successful command" actually met test or release criteria.

## 1. Distinguishing Logs, Exit Codes, and Business Outcomes

A Maven run produces at least two forms of output:

```text
       mvn -B clean verify
                |
          Maven process
            /         \
           /           \
      stdout/stderr   exit code
        (text)        (number)
           |             |
     logs, error     shell / CI reads status
     causes, timings to decide next steps
```

| Source | Example | Meaning |
| --- | --- | --- |
| Maven log | `[INFO] BUILD SUCCESS` | Maven printed a human-readable build summary. |
| Maven log | `[INFO] BUILD FAILURE` | Maven printed a failure summary; check detailed logs. |
| Exit code | `0` | The invoked process returned success per convention. |
| Exit code | `1` or another non-zero code | The invoked process reported failure; do not assume all failures return `1`. |
| Test plugin reports | `target/surefire-reports` | Evidence of executed, failed, or skipped tests when the corresponding plugin ran. |
| Artifacts | `target/*.jar` or other outputs | Evidence of packaged output; does not by itself prove all release criteria passed. |

A typical log summary looks like:

```text
[INFO] ------------------------------------------------------------------------
[INFO] BUILD SUCCESS
[INFO] ------------------------------------------------------------------------
```

This is an **illustrative log sample**, not the complete or fixed stdout of a Maven run. Content, timings, colors, and surrounding lines vary by Maven version, plugins, and environment.

When automating builds, separate three questions:

1. **What did the Maven process report?** Read the exit code of `mvn` or `mvnw`.
2. **What did Maven actually execute?** Inspect targets/phases, logs, and plugin configurations.
3. **Did the work meet requirements?** Check executed test counts, artifacts, checksums, upload steps, or required pipeline gates.

The exit code is the primary signal for control flow, though it is only meaningful within the scope of what the command was configured to do.

## 2. Why Shouldn't You Just Search for BUILD SUCCESS?

Suppose a script checks only the log text:

```bash
mvn clean verify > build.log 2>&1
grep -q 'BUILD SUCCESS' build.log
```

This is a poor way to report Maven's status to CI: at the end of the script, the exit code becomes **`grep`'s status**. Several pitfalls can mislead string checks:

- The log was **appended** across runs and contains `BUILD SUCCESS` from an earlier run or another command.
- A plugin, script, or subprocess prints `BUILD SUCCESS` as ordinary text output.
- Maven finishes, yet a **later step** (copying files, building an image, signing artifacts, uploading) fails. Maven's log still shows `BUILD SUCCESS`, yet the overall job failed.
- A script runs Maven, then runs `echo`, and exits with `echo`'s `0` status, masking Maven's failure.
- A pipeline like `mvn ... | tee build.log` returns `tee`'s status instead of Maven's.
- Maven received `-fn` / `--fail-never` and deliberately returned success despite build errors it was told to ignore.

Therefore, **never replace exit-code checks with log string matching**. Capture the exact process exit code; use logs to explain causes, then verify required deliverables.

## 3. Reading Maven's Exit Code in Bash (Linux/macOS)

### 3.1. `$?` Must Be Read Immediately After the Command

In Bash, `$?` holds the exit code of the most recently completed foreground command or pipeline. Example:

```bash
mvn -B -ntp clean verify
maven_status=$?

printf 'Maven exit code: %s\n' "$maven_status"
```

`-B` (batch mode) suits non-interactive tasks; `-ntp` (no transfer progress) trims dependency download progress logs on supported Maven versions. `clean verify` clears old outputs and runs up to the `verify` lifecycle phase.

**Order matters.** In this snippet:

```bash
mvn -B -ntp clean verify
echo 'Maven command finished'
maven_status=$?
```

`maven_status` receives the exit code of `echo`, usually `0`, **not Maven's status**. Never run another command before saving `$?`.

To exit a script with Maven's exact status:

```bash
#!/usr/bin/env bash

mvn -B -ntp clean verify
maven_status=$?

printf 'Maven returned: %s\n' "$maven_status"
exit "$maven_status"
```

This example assumes the script **does not have `set -e` active**. If `set -e` is active, Bash may exit immediately when Maven fails before reaching the variable assignment. When error handling is needed before exiting, use an `if` block.

### 3.2. Using `if` to Check and Preserve the Original Code

```bash
#!/usr/bin/env bash

if mvn -B -ntp clean verify; then
    printf '%s\n' 'Maven returned 0'
else
    maven_status=$?
    printf 'Maven failed, exit code=%s\n' "$maven_status" >&2
    exit "$maven_status"
fi
```

The Maven command serves as the condition of `if`. When it returns `0`, the `then` branch runs; when non-zero, the `else` branch runs, where `$?` still holds the failing command's exit code. This pattern also works cleanly with `set -e`, since commands inside an `if` condition are exempt from immediate exit on error.

Another trap is writing:

```bash
if ! mvn -B -ntp verify; then
    printf 'Code: %s\n' "$?"
fi
```

The `!` operator **negates the status**. When Maven returns non-zero, `! mvn ...` succeeds and `$?` inside `then` is normally `0`. To keep Maven's original exit code, use `if mvn ...; then ... else maven_status=$?; fi`.

### 3.3. Exact Demonstration of the Difference

The commands below **do not run Maven**; they intentionally print text and return an explicit exit code to illustrate the two independent channels.

```bash
(
    printf '%s\n' 'BUILD SUCCESS'
    exit 7
)
printf 'Exit code: %s\n' "$?"
```

**Exact stdout:**

```text
BUILD SUCCESS
Exit code: 7
```

Conversely:

```bash
(
    printf '%s\n' 'BUILD FAILURE'
    exit 0
)
printf 'Exit code: %s\n' "$?"
```

**Exact stdout:**

```text
BUILD FAILURE
Exit code: 0
```

In both examples, the subshell explicitly picks the return status; printed text does not alter that code. The same holds when a script prints a success message even though a command inside it failed.

## 4. Saving Logs to a File While Preserving Exit Status

### 4.1. Redirecting `stdout` and `stderr`

```bash
mvn -B -ntp clean verify > build.log 2>&1
maven_status=$?

tail -n 30 build.log
printf 'Maven exit code: %s\n' "$maven_status"
exit "$maven_status"
```

`> build.log` creates or overwrites the log; `2>&1` merges stderr into the same file. `maven_status` is captured **before `tail`**, so the final status still reflects Maven. That matters because `tail` succeeding does not mean Maven succeeded.

To keep stdout and stderr separate, redirect them to two files, still capturing status immediately after Maven. In CI, remember that files written on a runner do not automatically persist as long-term artifacts unless explicitly uploaded.

### 4.2. Be Careful with `tee` and Pipelines

A convenient command is:

```bash
mvn -B -ntp clean verify 2>&1 | tee build.log
```

It displays logs on screen and saves them to a file. However, **by default Bash uses the exit code of the last command in the pipeline**, which is `tee`. If Maven fails while `tee` writes the file successfully, `$?` for the pipeline is `0`.

In Bash, enable `pipefail`:

```bash
#!/usr/bin/env bash

set -o pipefail

mvn -B -ntp clean verify 2>&1 | tee build.log
pipeline_status=$?

printf 'Pipeline exit code: %s\n' "$pipeline_status"
exit "$pipeline_status"
```

With `pipefail` enabled, a pipeline returns `0` only if **every command in the pipeline succeeds**. Otherwise, it returns the exit code of the rightmost failing command. That prevents a successful `tee` from masking a Maven failure.

Distinguish two needs:

- Want the runner to **fail if either Maven or log writing fails**: `pipefail` is the right fit.
- Want **Maven's status and `tee`'s status separately**: use Bash's `PIPESTATUS` array.

The example below assumes `set -e` is off so execution continues after a failing pipeline:

```bash
mvn -B -ntp clean verify 2>&1 | tee build.log
statuses=("${PIPESTATUS[@]}")

maven_status="${statuses[0]}"
tee_status="${statuses[1]}"

printf 'Maven=%s, tee=%s\n' "$maven_status" "$tee_status"

if (( maven_status != 0 || tee_status != 0 )); then
    exit 1
fi
```

Immediately after the pipeline, `PIPESTATUS[0]` holds Maven's status and `PIPESTATUS[1]` holds `tee`'s status. **Capture the entire array right after the pipeline**; any subsequent command will overwrite it. `PIPESTATUS` is a Bash feature and is not available with the same syntax in POSIX `sh`.

### 4.3. `set -e` and `pipefail` Do Not Replace Each Other

`set -e` usually stops Bash when a command fails, with exceptions for `if`/`while` conditions, `&&`/`||` lists, pipelines, and certain function contexts. For pipelines, without `pipefail`, `set -e` only sees `tee`'s `0` status.

A common Bash CI script pattern:

```bash
#!/usr/bin/env bash
set -e
set -o pipefail

mvn -B -ntp clean verify 2>&1 | tee build.log
printf '%s\n' 'Maven verify completed.'
```

If Maven returns non-zero, the pipeline also returns non-zero and the script exits before the final `printf`. If you need cleanup or log collection after a failure, use `if` and store the status explicitly instead of relying solely on `set -e`.

### 4.4. Expressions That Accidentally Mask Errors

```bash
mvn -B -ntp verify || true
```

`true` always succeeds, so the expression returns `0` even when Maven fails. Use this only when **ignoring errors** is explicitly intended.

```bash
mvn -B -ntp verify
echo 'Build completed'
```

Without checking status in between, the script's final exit code is `echo`'s status. In wrapper scripts, save Maven's status and `exit` with it or stop immediately on error.

## 5. Windows PowerShell: Use `$LASTEXITCODE`

In PowerShell, native executables and scripts like `mvn.cmd` or `mvnw.cmd` report their exit code via the automatic variable **`$LASTEXITCODE`**.

Example `verify.ps1` in a project directory with Maven Wrapper:

```powershell
& .\mvnw.cmd -B -ntp clean verify
$mavenCode = $LASTEXITCODE

Write-Host "Maven exit code: $mavenCode"

if ($mavenCode -ne 0) {
    Write-Host "Maven failed."
    exit $mavenCode
}

Write-Host "Maven succeeded."
exit 0
```

`&` is the call operator; `.\mvnw.cmd` is the Windows Wrapper script. If Maven is installed on `PATH`, `mvn.cmd` can be called instead.

**Do not confuse `$?` with `$LASTEXITCODE`:**

- `$?` in PowerShell is a Boolean indicating whether the last PowerShell command was considered successful.
- `$LASTEXITCODE` is the integer exit code from the last native program executed. Save it to `$mavenCode` immediately after the Maven command.

PowerShell versions differ in how native failures interact with PowerShell error records. Do not assume `try/catch` catches every case where Maven returns non-zero. Checking `$LASTEXITCODE -ne 0` is direct, clear, and propagates the exact code via `exit`.

The snippet uses `exit` for a **script**. Typing `exit` directly in an interactive PowerShell session closes the shell window; during manual checks, simply print the variable.

## 6. Windows CMD / Batch Files: Use `%ERRORLEVEL%`

In Windows Command Prompt, the exit code of the last executed program is normally read via `%ERRORLEVEL%`. For a `verify.cmd` file:

```bat
@echo off
call mvnw.cmd -B -ntp clean verify
set "mavenCode=%ERRORLEVEL%"

echo Maven exit code: %mavenCode%
exit /b %mavenCode%
```

- `call` invokes `mvnw.cmd` and returns control to the caller script afterward.
- `set "mavenCode=%ERRORLEVEL%"` saves the result right after Maven.
- `exit /b %mavenCode%` exits the batch script and returns the exact status to the caller.

A common conditional check:

```bat
call mvnw.cmd -B -ntp clean verify
if errorlevel 1 (
    echo Maven reported a positive nonzero exit code.
    exit /b 1
)
```

**`if errorlevel N` means "exit code greater than or equal to N"**, not strictly equal to N. `if errorlevel 1` catches typical positive error codes; to handle **any non-zero code** including unusual cases, store `%ERRORLEVEL%`, compare its value, and propagate it as in the first example.

In CMD, `%var%` variables are expanded when a parenthesized block is parsed. Assigning and reading a variable inside the same compound block can yield stale values. The example above intentionally assigns outside the conditional block for predictability.

## 7. Maven Wrapper: Same Principle, Different Launcher

Maven can be launched via locally installed `mvn`/`mvn.cmd` or project-bundled Maven Wrapper (`./mvnw`, `.\mvnw.cmd`).

Linux/macOS:

```bash
./mvnw -B -ntp clean verify
maven_status=$?
printf 'Wrapper exit code: %s\n' "$maven_status"
```

Windows PowerShell:

```powershell
& .\mvnw.cmd -B -ntp clean verify
$mavenCode = $LASTEXITCODE
Write-Host "Wrapper exit code: $mavenCode"
```

Wrapper picks the Maven distribution configured by the project, keeping versions consistent between developer machines and CI. It **does not exempt** you from checking the result. If Wrapper fails to download Maven, Java is incompatible, or the launcher script errors out, you still rely on the exit code returned by the Wrapper process.

If a script invokes Wrapper and then runs additional steps, the script's final status is the **script's own exit code**, not automatically Maven's. Propagate Maven's exit code or combine step statuses explicitly.

## 8. Maven Can Intentionally Return 0 Despite Build Errors: `-fn`

Several Maven flags control how a multi-module reactor handles failures:

| Flag | Behavior | Impact to Remember |
| --- | --- | --- |
| `-ff` / `--fail-fast` | Stop at the first failing project; the standard default. | Build error causes the entire invocation to fail. |
| `-fae` / `--fail-at-end` | Continue unaffected modules, then report failure at the end. | Useful to collect multiple errors while still failing the build. |
| `-fn` / `--fail-never` | Ignore project failure statuses per reactor mode. | **Can print `BUILD FAILURE` while returning exit code `0`.** |

Example:

```bash
mvn -fn clean verify
```

When a module or test fails while `--fail-never` is active, the log can print `BUILD FAILURE` while the process exits with `0`. This is **requested by the flag**, not a Bash bug. Never use `-fn` on quality gates where CI must receive a non-zero exit code on broken builds.

If you want Maven to try building as many modules as possible before failing:

```bash
mvn -fae clean verify
```

`--fail-at-end` surfaces more errors and still returns a failing exit code at the end.

If you see `BUILD FAILURE` yet the shell receives `0`, check for `-fn` on the command line, in `MAVEN_ARGS`, `.mvn/maven.config`, IDE settings, or wrapper scripts. If `-fn` is not set yet `0` is still returned, check for `|| true`, unguarded pipelines, or wrapper scripts dropping the exit code.

**Note:** `--fail-never` controls how Maven handles project build failures in that mode; it does not guarantee that launcher startup failures, permission errors, or OS-level crashes will return `0`.

## 9. Exit Code 0 Does Not Prove Tests Ran

Even when the log says `BUILD SUCCESS` and the exit code is `0`, you still must know **what Maven was asked to do**.

Example:

```bash
mvn -B -ntp -DskipTests package
```

`-DskipTests` causes common Maven testing plugins to **skip test execution**. The command can still finish with `0` if remaining steps succeed. Another option, `-Dmaven.test.skip=true`, skips even compiling tests for supporting plugins.

Some test plugins also support ignoring test failures via options like `testFailureIgnore`. Therefore, "the Maven command succeeded" may not equal "all tests passed the quality gate".

When CI's goal is to certify source code is release-ready:

1. Run the approved phase, profile, and options, such as `clean verify`.
2. Avoid `-fn` or failure-ignoring settings on mandatory steps.
3. Read the Maven/Wrapper exit code properly.
4. Check test reports and executed test counts when required, such as `target/surefire-reports` or `target/failsafe-reports` when those plugins ran.
5. Verify artifacts and post-build steps if required by the pipeline.

**Exit code answers "did the command report success?".** Checking tests and artifacts answers "did that command and configuration satisfy quality requirements?".

## 10. CI/CD: Ensuring Runners Receive the True Status

A CI runner normally treats a step as failed when the shell returns a non-zero exit code. Avoid scripts that end with a succeeding command after Maven failed.

### 10.1. A Simple GitHub Actions Step

This **illustrative step** sits inside `jobs.<job_id>.steps` in a workflow, assuming the runner already has a compatible JDK and Maven:

```yaml
- name: Maven verify
  shell: bash
  run: |
    mvn -B -ntp clean verify
```

When Maven returns non-zero without error suppression, the step is marked failed. If the project uses Wrapper, replace `mvn` with `./mvnw`.

If saving logs via `tee`:

```yaml
- name: Maven verify with log
  shell: bash
  run: |
    set -o pipefail
    mvn -B -ntp clean verify 2>&1 | tee maven.log
```

Without `pipefail`, a successful `tee` can hide a Maven failure. A log file written in the runner workspace needs an explicit artifact/log upload step to persist after the job finishes.

### 10.2. Cleanup or Collecting Reports After Maven Fails

Sometimes CI must collect logs after a failed build. Bash pattern:

```bash
#!/usr/bin/env bash

if mvn -B -ntp clean verify; then
    maven_status=0
else
    maven_status=$?
fi

# Collect reports/logs via appropriate CI steps.
# Do not overwrite maven_status with cleanup command status.

exit "$maven_status"
```

The script saves Maven's code before running cleanup, then returns it to the runner. If cleanup steps can also critically fail, the pipeline must combine statuses according to its policy.

### 10.3. Maven's Success Is Not the Entire Job's Success

Consider a workflow with build, artifact checks, and upload:

```text
Maven verify -> verify artifact -> sign/package -> upload
      0               0                0          nonzero
                       |
                  Maven succeeded
              yet the whole pipeline failed
```

When Maven returns `0` but upload fails, **the job must fail** if upload is mandatory. Never use a `BUILD SUCCESS` line mid-log to declare the entire workflow green.

Conversely, if Maven fails, the script should stop or return non-zero even if log printing or cleanup succeeds. `continue-on-error` or "allow failure" should only be used when the workflow intentionally permits that step to fail.

## 11. Interpreting Exit Codes in Real Scenarios

| Received Exit Code | Log Output | What to Check |
| --- | --- | --- |
| `0` | `BUILD SUCCESS` | Command/phase, test plugins, artifacts, release criteria. |
| Non-zero | `BUILD FAILURE` | Dependency, compiler, test, plugin, config, or environment errors in log. |
| Non-zero | Shows `BUILD SUCCESS` | Another process failed, wrapper/`tee`/subsequent step failed, or stale/unrelated log. |
| `0` | Shows `BUILD FAILURE` | `-fn`, `|| true`, `continue-on-error`, or script failed to propagate status. |
| `0` | No summary visible | Output redirected, command didn't run the expected build, plugin altered output, or ran another task. |
| Non-zero | No summary visible | Maven/JVM failed to start, process was killed, or script failed before Maven printed a summary. |

Never assume every Maven failure returns `1`. While `1` is common, launchers, scripts, the OS, or wrappers can return other values. Checking **`== 0` or `!= 0`** is the standard control-flow check.

On Unix systems, codes like `130`, `137`, and `143` sometimes relate to process termination signals, though you must examine the shell/container and actual logs before concluding; a bare exit code alone does not prove a Java compile error.

## 12. Investigation Workflow When CI Is Green Yet the Build Looks Suspect

**Step 1. Inspect the exact command invoked.** Verify `mvn` vs. `mvnw`, selected POM, phases, profiles, `-fn`, `-DskipTests`, and ignore-failure flags. Settings may come from scripts, `MAVEN_ARGS`, `.mvn/maven.config`, or CI config.

**Step 2. Identify which shell or runner receives the exit code.** If CI invokes `./build.sh`, it gets the script's exit code; check whether the script preserves Maven's status.

**Step 3. Save the exit code right after Maven.** Bash uses `$?`, PowerShell uses `$LASTEXITCODE`, CMD uses `%ERRORLEVEL%`. Avoid intermediate commands before saving.

**Step 4. Inspect pipelines and conditionals.** With `tee`, enable `pipefail` or read `PIPESTATUS` in Bash. Look for `|| true`, `-fn`, and trailing `echo` statements.

**Step 5. Read the log from that exact run.** Look for the real Maven/plugin failure; avoid mistaking an earlier build's log or a subprocess's output.

**Step 6. Verify expected outputs.** If tests are required, check test reports; if a JAR and publish are required, check the artifact and upload status. Maven's status only reflects what Maven was configured to run.

**Step 7. Reproduce under controlled conditions.** Use the same Maven/Wrapper version, JDK, POM, command, and profiles. Capture both the log and exit code together as linked evidence from the same run.

## 13. Common Mistakes

1. **Grepping for "BUILD SUCCESS" instead of checking the exit code.** Log strings do not replace process status.
2. **Reading `$?` after `echo` or `tail`.** That reads the exit status of the other command instead.
3. **Using `if ! mvn` and reading `$?` for Maven's code.** Negation inverts the status.
4. **Using `mvn | tee` without `pipefail`.** `tee` can mask a Maven failure.
5. **Assuming `set -e` handles every pipeline.** It has exceptions and does not replace `pipefail`.
6. **Mistaking PowerShell's `$?` for an integer exit code.** Use `$LASTEXITCODE` for native processes.
7. **Forgetting `call` before `mvnw.cmd` in a batch file.** Control may not return to the caller script to check status.
8. **Using `-fn` in a mandatory verification gate.** Maven can exit `0` even when reporting build failures.
9. **Seeing exit `0` and assuming tests ran.** Skip flags and plugin settings can bypass tests.
10. **Checking only Maven and ignoring subsequent steps.** Failed artifact publishing or deployment still fails the workflow.
11. **Hardcoding Maven's error code as `1`.** Specific non-zero codes depend on command and environment.
12. **Ending a script with an always-succeeding command.** The script's final exit code stops reflecting Maven unless status is explicitly returned.

## 14. Self-Check Exercises

**Question 1.** In Bash, `mvn clean verify | tee build.log` sees Maven fail while `tee` succeeds. Without `pipefail`, what is `$?` usually?

**Answer:** Usually `0`, because it is the exit code of the last command in the pipeline (`tee`). To let CI detect Maven failures, enable `set -o pipefail` or capture `PIPESTATUS[0]` right after the pipeline.

**Question 2.** Maven prints `BUILD FAILURE` yet returns `0`. The command includes `-fn`. Is Maven necessarily malfunctioning?

**Answer:** No. `--fail-never` intentionally ignores project build failures. To make CI fail, remove `-fn`; you can use `-fae` if you need to collect errors across multiple modules while still failing at the end.

**Question 3.** In PowerShell, you need the numeric exit code of `.\mvnw.cmd verify`. Do you read `$?` or `$LASTEXITCODE`?

**Answer:** Use `$LASTEXITCODE` and save it immediately to a variable, such as `$mavenCode = $LASTEXITCODE`.

**Question 4.** `mvn -DskipTests package` returns `0`. Can you conclude all tests passed?

**Answer:** No. That command may have skipped test execution. Check configuration, test reports, and required quality criteria.

**Question 5.** A script runs Maven, then `echo "Done"`, without returning Maven's status. Why might CI stay green when Maven fails?

**Answer:** The script's final exit status is that of the last command, `echo`. Save Maven's status and return it with `exit "$maven_status"`, or use `if` to stop on failure.

**Question 6.** Maven reports `BUILD SUCCESS` and status `0`, yet the JAR upload step fails. How should the job be treated?

**Answer:** If upload is a required step, the entire job must fail. Maven's success only confirms the Maven step completed as configured.

## Official References

- [Apache Maven – CLI Options Reference](https://maven.apache.org/ref/current/maven-embedder/cli.html): `-B`, `-ntp`, `-ff`, `-fae`, `-fn`, and failure-handling options.
- [Apache Maven – Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): roles of `compile`, `test`, `package`, `verify`.
- [Apache Maven – Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor and handling multi-module failures.
- [GNU Bash Manual – Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html): pipeline exit status and `pipefail`.
- [GNU Bash Manual – Bash Variables](https://www.gnu.org/software/bash/manual/html_node/Bash-Variables.html): `PIPESTATUS` array.
- [Microsoft Learn – PowerShell automatic variables](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$LASTEXITCODE` and `$?`.
- [Microsoft Learn – CMD if](https://learn.microsoft.com/windows-server/administration/windows-commands/if): `if errorlevel N` condition.
- [GitHub Docs – Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): running shell commands in CI.
