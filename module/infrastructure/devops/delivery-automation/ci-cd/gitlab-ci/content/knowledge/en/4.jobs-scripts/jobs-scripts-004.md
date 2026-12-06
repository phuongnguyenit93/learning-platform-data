# Command Exit Codes and Failing Jobs for the Right Reason

In GitLab CI/CD, the runner determines a job's execution result based on the script's exit status and how the job configuration handles that result. A test command that detects failures must propagate a failing exit code back to the job; conversely, a search command that finds no matches or an optional step may return a non-zero code without necessarily representing a failure of the entire task. Understanding exit codes ensures pipelines faithfully reflect build, test, and packaging quality.

This lesson belongs to the **Jobs and Scripts** chapter of the **Hands-on GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. Learners will explore exit code conventions, how shells propagate command statuses, cases where failures are masked, how to check and forward error codes, and how to apply these practices to GitLab CI/CD jobs.

## 1. What Does an Exit Code Indicate?

Every process typically returns an integer upon termination called an exit status or exit code. By common Unix shell convention:

- `0`: the command completed successfully.
- Non-zero: the command reports that an error occurred or that the condition checked by the command was not met.

Non-zero codes do not carry the exact same meaning across all programs. Some commands use different values to denote distinct situations. Therefore, when handling errors, you must understand the contract of the command being invoked rather than assuming every non-zero code is a critical failure.

Example with the `test` command:

```sh
test -f package.json
echo $?
```

If `package.json` exists and is a regular file, `test` returns `0`; if the condition is false, it returns a non-zero code. The special variable `$?` holds the exit code of the most recently executed command. Because `echo` is also a command, read `$?` immediately after the command being checked:

```sh
test -f package.json
status=$?
echo "Exit code of test: $status"
```

The `exit` command terminates a shell script and returns the specified code to the calling process:

```sh
#!/usr/bin/env bash

echo "Starting check"
exit 0
```

If the script terminates with `exit 1`, the invoking shell receives code `1`. In GitLab CI/CD, a failing exit code from a script normally transitions the job to `failed`, unless the job configuration allows failure or implements another handling mechanism.

### Common Exit Codes

| Code | Common Meaning | How to Interpret |
|---|---|---|
| `0` | Success | The requested condition or operation completed |
| `1` | General error or unmet condition | Read the program's output message to determine the cause |
| `2` | Typically misuse or argument syntax error | Check parameters, depending on the program |
| `126` | Command found but not executable | Check execute permissions or file format |
| `127` | Command not found | Check command name, PATH, and tools in the image |

These are common conventions, not a mandatory standard table for every program. The specific tool's documentation is always the authoritative reference for interpreting exit codes.

## 2. How GitLab Runner Uses Script Exit Codes

In `.gitlab-ci.yml`, the `script` section declares the commands the runner must execute. When the script finishes, the runner receives the status from the shell and reports the job result back to GitLab.

Simple example:

```yaml
stages:
  - verify

check_files:
  stage: verify
  script:
    - echo "Checking input files"
    - test -f package.json
    - echo "Found package.json"
```

If `package.json` exists, `test` returns `0` and the script completes successfully. If the file does not exist, `test` returns a non-zero code. In a CI execution environment, the runner normally runs scripts with a stop-on-failure mechanism; the job will be marked failed. How the runner generates scripts and shell options can vary by executor and configuration, so do not rely on implicit assumptions about the shell when writing critical logic.

A script can also control its return code explicitly. The following example finishes successfully only when both steps complete:

```sh
#!/usr/bin/env bash
set -e

./ci/install-dependencies.sh
./ci/run-tests.sh
echo "Steps completed"
```

In Bash, `set -e` instructs the shell to exit when a simple command returns a non-zero code in most cases. However, `set -e` has exceptions in contexts such as `if` conditions, certain `&&` or `||` expressions, and pipeline components depending on configuration. Therefore, `set -e` is no substitute for understanding exit codes and testing expected scenarios.

If using Bash-specific syntax such as `set -o pipefail`, ensure the job runs with Bash. Not every shell supported by the runner includes all of these options.

## 3. How Can Errors Be Masked?

A CI/CD pipeline can report success even though an important command failed if a script accidentally ignores or overwrites the exit code. The following scenarios are very common.

### A Subsequent Command Overwrites the Previous Exit Code

Consider a shell script without stop-on-error enabled:

```sh
./ci/run-tests.sh
echo "Finished running"
```

If `run-tests.sh` returns `1`, the subsequent `echo` command can still succeed and return `0`. The script's final exit code is then the exit code of `echo`, causing the caller to receive a success result.

This can be handled by stopping immediately when a command fails:

```sh
set -e
./ci/run-tests.sh
echo "Finished running"
```

Or by explicitly checking and forwarding the error code:

```sh
./ci/run-tests.sh
status=$?

if [ "$status" -ne 0 ]; then
  echo "Tests failed with code $status" >&2
  exit "$status"
fi

echo "Tests passed"
```

The second approach is useful when you need to log a message or perform custom cleanup before returning the error.

### A Command Pipeline May Keep Only the Last Command's Code

In Bash, if `pipefail` is not enabled, the exit code of a command pipeline defaults to the exit code of the last command. For example:

```sh
curl -fsS "$ARCHIVE_URL" | tar -xz
```

If `curl` fails while `tar` exits with `0` in some circumstance, the shell can report success for the entire pipeline. The download failure is then masked.

In Bash, you can enable `pipefail` so a command pipeline returns non-zero whenever any component fails:

```bash
set -o pipefail
curl -fsS "$ARCHIVE_URL" | tar -xz
```

When combining stop-on-error with checking for unset variables, Bash scripts commonly use:

```bash
set -euo pipefail
```

Where:

- `-e`: exits when a command fails in applicable contexts.
- `-u`: raises an error when referencing an unset variable.
- `-o pipefail`: detects failures across components of a command pipeline.

This setting is for Bash; invoke the script with Bash and test against the actual image. When using another shell, choose error-handling mechanisms compatible with that shell.

### Using `|| true` to Mask All Errors

A pattern that can cause errors to be ignored:

```sh
./ci/run-tests.sh || true
```

The `||` operator runs the right-hand command when the left-hand command returns non-zero. `true` always returns `0`, so the entire expression can succeed even when tests fail.

Only use this pattern if failure of the command is truly expected and does not affect the job's success criteria. If tests are mandatory, never add `|| true` to force a pipeline green. Handle expected exceptions specifically instead of ignoring all errors.

## 4. Handling Commands That Return Non-Zero Without Requiring a Stop

Not every command returning non-zero means the job should fail. Some tools use exit codes to represent valid operational outcomes.

For example, `grep` typically returns:

- `0` if matching content is found.
- `1` if no matching content is found.
- `2` if an error occurs while reading or processing data.

Suppose a job needs to verify that a configuration file does not contain the string `DEBUG`. Finding no match is the desired outcome; however, a file read error must still fail the job.

```bash
config_file="config/app.conf"

if grep -q "DEBUG" "$config_file"; then
  echo "Failed: configuration still contains DEBUG" >&2
  exit 1
else
  grep_status=$?

  if [ "$grep_status" -eq 1 ]; then
    echo "Passed: DEBUG not found"
  else
    echo "Unable to read or check $config_file" >&2
    exit "$grep_status"
  fi
fi
```

`grep` is placed inside the `if` condition, allowing its exit code to be inspected without `set -e` terminating the script prematurely. In the `else` branch, `$?` must be saved immediately so no other command overwrites its value.

Another example is checking whether a file exists:

```sh
if [ -f dist/app.zip ]; then
  echo "Artifact created"
else
  echo "Missing artifact dist/app.zip" >&2
  exit 1
fi
```

Here, a missing file is a genuine failure of the packaging step, so the script explicitly exits with a failure code. Choose exit codes and messages that help log readers understand which condition failed.

## 5. Writing Scripts with Explicit Error Control

A good CI script communicates what it is doing, stops at any mandatory step that fails, and returns the error code to the runner. It can be structured around three principles:

1. Return exit code `0` when all mandatory conditions pass.
2. When a mandatory condition fails, print a message to standard error (`>&2`) and exit with a non-zero code.
3. When a command may return non-zero as a normal result, handle each code according to the command's contract.

Example artifact verification script:

```bash
#!/usr/bin/env bash
set -euo pipefail

artifact="dist/application.zip"

echo "Step 1: verify output directory"
if [ ! -d "dist" ]; then
  echo "Error: dist directory does not exist" >&2
  exit 1
fi

echo "Step 2: verify packaged file"
if [ ! -s "$artifact" ]; then
  echo "Error: artifact does not exist or is empty: $artifact" >&2
  exit 1
fi

echo "Passed: artifact is ready"
exit 0
```

This script uses `set -euo pipefail` in Bash, checks the output directory and file, writes errors to standard error, and returns a failing exit code when conditions are not met. The final `exit 0` is optional because if the script ends after a successful `echo`, the final exit code is already `0`; however, writing it explicitly can help newcomers see the exit criteria clearly.

Integrating the script into the pipeline:

```yaml
stages:
  - verify

verify_package:
  stage: verify
  image: bash:5.2
  script:
    - bash ./ci/verify-package.sh
```

The selected image must include Bash and the tools the script uses. If a job uses a minimal image without Bash, invoking the script will fail because the interpreter is missing. In that case, choose an appropriate image or write the script for the available shell without Bash-specific syntax.

## 6. Preserving the Root Cause When Calling Subprograms

When invoking another script or program, the job should preserve that program's exit code. If an extra message needs to be logged, save the code immediately after the command finishes.

```bash
if ./ci/run-integration-tests.sh; then
  echo "Integration tests passed"
else
  status=$?
  echo "Integration tests failed (exit code: $status)" >&2
  exit "$status"
fi
```

In this example, if the test program returns code `7`, the parent script also returns code `7`. This preserves the test tool's signal in logs and monitoring systems.

If only a generic job failure is required, you can standardize on `exit 1`; however, preserving the original code is often helpful when a program uses distinct codes to describe root causes. Do not run logging or notification commands before saving `$?`, as they will overwrite that value.

For background commands, the launch command's exit code usually indicates only that the process was spawned, not that the background task succeeded. If the background process's outcome is mandatory, the script must wait for completion and check its return code, for example using `wait` in Bash.

## 7. Combining Error Handling with GitLab CI/CD Configuration

The exit code is a signal from the script; GitLab attributes determine how the job and pipeline act on that signal. Separate the responsibilities clearly:

- The script is responsible for detecting conditions and returning the appropriate exit code.
- The Runner executes the script and reports the job status.
- The job configuration determines whether a failure is allowed and under what conditions the pipeline can proceed to subsequent jobs.

Example:

```yaml
stages:
  - verify
  - package

unit_tests:
  stage: verify
  image: bash:5.2
  script:
    - bash ./ci/run-tests.sh

package:
  stage: package
  script:
    - ./ci/package.sh
```

If `run-tests.sh` returns a non-zero code, the `unit_tests` job fails. Because it is a mandatory job by default, the pipeline does not proceed to the `package` stage under normal stage flow.

If a job is genuinely optional, you can configure `allow_failure: true`. The job can still display as failed, but the failure is permitted when GitLab computes the overall pipeline status. This attribute does not alter the exit code and does not make the script succeed; it only changes the impact of the job's failure on the pipeline. Never use `allow_failure` to mask failures in mandatory tests, security checks, or release artifact verification.

A step that handles errors to collect logs must still return the final result aligned with its criteria. Example:

```bash
if ./ci/run-tests.sh; then
  echo "Test pass"
else
  status=$?
  echo "Saving diagnostics before returning error" >&2
  ./ci/collect-diagnostics.sh || echo "Failed to collect diagnostics" >&2
  exit "$status"
fi
```

In this example, a failure in the diagnostics collection step is noted as a secondary error; the original test exit code is preserved. If diagnostics collection is a mandatory requirement of the job, design explicit logic to reflect both outcomes rather than ignoring the secondary failure.

## 8. Hands-on Exercise: Finding and Fixing Masked Errors

Perform this exercise on a test branch or sandbox project. Do not use these scripts in production deployment jobs.

**Step 1 — Create a failing script.**

Create `ci/run-check.sh`:

```sh
#!/usr/bin/env bash

echo "Starting check"
exit 1
```

**Step 2 — Observe a masked error.**

Create a temporary wrapper script:

```sh
#!/usr/bin/env bash

./ci/run-check.sh
echo "Completion notice"
```

Run the wrapper and observe its final exit code. In a shell without stop-on-error enabled, a succeeding `echo` command can cause the wrapper to return `0` even though the preceding check returned `1`.

**Step 3 — Fix the wrapper.**

Use either approach:

```bash
#!/usr/bin/env bash
set -e

./ci/run-check.sh
echo "Completion notice"
```

Or preserve the exit code:

```bash
#!/usr/bin/env bash

./ci/run-check.sh
status=$?

if [ "$status" -ne 0 ]; then
  echo "Check step failed with code $status" >&2
  exit "$status"
fi

echo "Completion notice"
```

Run it again and verify that the wrapper returns a non-zero code.

**Step 4 — Test failures inside a command pipeline.**

Use Bash to compare:

```bash
set +e
set +o pipefail
false | true
status=$?
echo "Code without pipefail: $status"

set -o pipefail
false | true
status=$?
echo "Code with pipefail: $status"
```

The first time, the command pipeline returns `true`'s exit code, which is `0`. After enabling `pipefail`, the command pipeline returns a failing exit code because `false` failed.

**Step 5 — Handle exit codes with special meanings.**

Use `grep -q` to check whether a string appears. Test all three cases: found, not found, and unreadable file. Check the exit codes and ensure only the expected outcome is treated as a success.

**Step 6 — Integrate the check into a GitLab job.**

Invoke the script from `.gitlab-ci.yml`, run the pipeline on a test branch, read the logs, and verify that the job fails when a mandatory condition is unmet. Then fix the cause, rerun, and verify that the job passes.

Upon completion, learners should be able to explain:

1. What do exit code `0` and non-zero exit codes indicate?
2. Why can a final command mask an earlier command's error code?
3. How does `pipefail` change the result of a command pipeline in Bash?
4. Why is `grep` returning code `1` not always an error requiring termination?
5. How can a parent script preserve the original exit code when invoking a subprogram?

## 9. Common Design Mistakes

- **Always ending a script with a succeeding command after checks.** The trailing command can mask an earlier error code if the script does not halt or save the code.
- **Using `|| true` on test commands.** The job can pass even when tests failed.
- **Not enabling `pipefail` in Bash when checking an entire command pipeline.** An error in an earlier command can be hidden by the success code of the last command.
- **Treating every non-zero code as a critical error.** Some tools use exit codes to report normal outcomes, such as `grep` finding no matches.
- **Printing logs before saving `$?`.** Logging commands overwrite the most recent exit code; save it to a variable immediately after the command being checked.
- **Using Bash syntax in a different shell.** A job can fail due to options or syntax unsupported by the shell.
- **Allowing failures to turn a pipeline green.** `allow_failure` can let a pipeline succeed despite a failed job; use it only for genuinely optional steps.

When a job fails, locate the first command returning a non-zero code related to mandatory criteria. Check whether that code was handled or overwritten, then check the final status sent by the runner to GitLab. This helps pinpoint the real cause instead of looking only at the last line of the log.

## 10. Conclusion

Exit codes form the contract between commands, shell scripts, and GitLab Runner. Code `0` typically signals success; non-zero codes signal errors or specific program-defined outcomes. A job accurately reflects reality only when scripts preserve the status of mandatory steps, handle expected non-zero exit codes explicitly, and avoid accidentally masking failures via trailing commands or `|| true`.

When writing jobs, check the actual conditions that must hold, save and forward exit codes during error handling, use `pipefail` where appropriate in Bash, and inspect logs to pinpoint failing commands. Clearly designed scripts enable GitLab CI/CD pipelines to report accurate root causes, aid troubleshooting, and safeguard software quality before packaging or release.
