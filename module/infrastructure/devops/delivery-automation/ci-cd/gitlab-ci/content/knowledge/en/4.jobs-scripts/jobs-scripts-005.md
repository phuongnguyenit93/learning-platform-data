# Command Chains, Shell Pipelines, and the Risk of Masking Errors

In a GitLab CI/CD job, the runner executes shell commands declared in `script` and preparation sections such as `before_script`. Each command can return an exit status indicating its result. GitLab relies on the execution outcome to determine whether the job succeeds or fails.

A common bug occurs when a critical command fails yet the job still finishes with exit code `0`. This can happen when multiple commands are joined with `;`, when the last command overwrites the previous command's status, or when a shell pipeline returns only the status of the final program. Logs may still contain error messages, while the pipeline displays as passing. Understanding how the shell propagates exit codes helps you design reliable jobs and avoid releasing untested software.

## 1. How Does a Job Execute a Command Sequence?

A job typically declares commands in `script`:

```yaml
unit_tests:
  stage: verify
  script:
    - npm ci
    - npm test
```

The runner prepares the environment, executes the commands in order, and sends logs and status back to GitLab. `before_script` typically contains shared preparation steps; `script` contains the main work. In the job configuration, these two sections are executed as the job's script. If a test command returns a non-zero exit code, the job must be marked failed so the pipeline can halt or handle it according to configured policies.

Multiple commands can be written in one YAML element using the literal block scalar `|`:

```yaml
build_app:
  stage: build
  script:
    - |
      echo "Prepare build"
      npm ci
      npm run build
```

The `|` indicator preserves command lines within a multi-line block. This is still a script block processed by the shell; therefore, shell rules for operators, exit codes, and pipelines still apply.

`after_script` is typically used to collect logs, clean up, or perform post-processing tasks. This section runs in a separate shell context and does not share shell variables or the current working directory changed in `script`. Errors in `after_script` do not change the job's success/failure status. Consequently, do not put mandatory checks that determine release quality in `after_script`.

## 2. Exit Status

Most command-line programs return an integer when they finish:

- `0`: the command completed successfully.
- Non-zero: the command reports an error or a special condition.

Example:

```bash
mkdir -p build
test -f package.json
npm test
```

If `package.json` does not exist, `test -f` returns a non-zero code. When writing scripts, preserving the exit code of meaningful steps is critical. If one command fails and a succeeding command runs afterward, the final exit code may no longer reflect the original error.

Check the exit code immediately after a command:

```bash
npm test
test_status=$?

if [ "$test_status" -ne 0 ]; then
  echo "Unit tests failed with exit code $test_status" >&2
  exit "$test_status"
fi
```

`$?` holds the exit code of the most recently executed command. You must save its value right after the command being checked; running another command before reading `$?` overwrites it.

## 3. Command-Chaining Operators and How They Affect Errors

Shells provide several operators to control execution order and conditions.

| Syntax | Behavior | Impact on Errors |
|---|---|---|
| `cmd1; cmd2` | Runs `cmd1`, then always runs `cmd2`. | The chain's exit code is typically `cmd2`'s code; `cmd1` errors can be masked. |
| `cmd1 && cmd2` | Runs `cmd2` only if `cmd1` succeeds. | If `cmd1` fails, the chain stops there and preserves the failure status. |
| `cmd1 || cmd2` | Runs `cmd2` only if `cmd1` fails. | Often used for error handling; if `cmd2` succeeds, the final status can be success. |
| `! cmd` | Negates the command's success/failure status. | Useful when testing negative conditions; note that the exit code is inverted. |
| `cmd1 \| cmd2` | Pipes stdout of `cmd1` to stdin of `cmd2`. | By default, pipeline status comes from the last command; earlier failures can be masked. |

### Using `;` When Running All Commands

The following example risks masking an error:

```bash
npm test; echo "Tests finished"
```

If `npm test` fails but `echo` succeeds, the exit code of the sequence is `0`. A failing test step can be mistaken for a success if the script relies solely on the final status.

If a subsequent step should run only when the previous step succeeds, use `&&`:

```bash
npm test && npm run build
```

If you want to run multiple independent commands while still stopping on error, use explicit error control or an appropriate shell mode rather than joining with `;` and checking only the final result.

### Using `||` to Handle Expected Situations

Example checking whether a cache file exists:

```bash
test -f .cache/dependencies.tar || echo "Cache file not found; continue with fresh install"
npm ci
```

Here, a missing cache file is an acceptable condition. However, do not use `|| true` indiscriminately:

```bash
npm test || true
```

This converts even genuine test failures into a success status at the shell level. Only ignore an error when it is expected, justified, and accompanied by clear log output for operators.

## 4. Shell Pipelines and Errors Masked by the Last Command

A shell pipeline connects multiple programs using `|`. Output from the program on the left is passed to input of the program on the right:

```bash
cat application.log | grep "ERROR" | sort
```

In Bash and many Unix-style shells, the default exit status of a pipeline is the exit status of the last command. For example:

```bash
false | tee command.log
```

`false` always returns a non-zero code, whereas `tee` can write the file successfully and return `0`. In that case, the shell can report the pipeline as successful even though the first program failed.

A similar situation occurs when logging test output:

```bash
npm test 2>&1 | tee reports/test.log
```

`tee` lets you display output while saving logs. However, if the shell takes only `tee`'s exit code, failures from `npm test` can disappear from the job status. Logs may clearly state that tests failed while GitLab displays the job as passed.

```mermaid
flowchart LR
    A["npm test<br/>Exit 1"] --> B["tee test.log<br/>Exit 0"]
    B --> C["Default pipeline status<br/>Exit 0"]
```

A succeeding final command can mask a test command failure when `pipefail` is not enabled.

## 5. Using `pipefail` to Preserve Errors in Pipelines

In Bash, `set -o pipefail` changes how pipeline status is calculated. When `pipefail` is enabled, a pipeline returns non-zero if any command in the pipeline fails; the status is taken from the rightmost failing command. If all commands succeed, the pipeline returns `0`.

Example:

```bash
set -o pipefail
npm test 2>&1 | tee reports/test.log
```

If `npm test` fails and `tee` succeeds, the pipeline still returns a failure status. This is an essential technique for capturing logs without masking errors from the program producing the logs.

You can combine it with `set -e` in Bash to halt the script when an unhandled command returns non-zero:

```bash
set -e -o pipefail
mkdir -p reports
npm test 2>&1 | tee reports/test.log
echo "Tests passed"
```

If the test pipeline fails, the shell stops before the `echo` line under normal execution flow. `set -e` has contextual exceptions, such as commands used as conditions in `if`, `while`, or in conditional positions of `&&`/`||`. Therefore, do not treat `set -e` as a catch-all detector across every shell construct; for critical error-handling branches, check and handle exit codes explicitly.

`pipefail` is a feature of Bash and certain other shells, not present in all minimal POSIX shells. For example, a `sh` shell backed by `dash` may not support `set -o pipefail`. Verify which shell the runner uses before adding this option to a script. If a job runs on Windows PowerShell, you must use PowerShell and native program exit code checks rather than Bash syntax.

## 6. Safer GitLab CI Example When Recording Logs

The following example assumes a Linux runner using Bash. The job creates a reports directory, runs tests, writes output to a file, and saves artifacts even when tests fail:

```yaml
unit_tests:
  stage: verify
  script:
    - |
      set -e -o pipefail
      mkdir -p reports
      npm test 2>&1 | tee reports/test.log
  artifacts:
    when: always
    paths:
      - reports/test.log
    expire_in: 1 week
```

In this example:

1. `set -e -o pipefail` enables exit on standard errors and preserves errors from any component in a Bash pipeline.
2. `mkdir -p reports` prepares the log directory; if this fails, the script stops.
3. `npm test 2>&1` merges stderr into stdout so both streams reach `tee`.
4. `tee reports/test.log` prints logs in the job UI and writes a copy to a file.
5. `artifacts: when: always` instructs GitLab to store the log when the job fails, helping the team inspect the cause without immediately rerunning.

If the runner does not use Bash, choose a compatible shell or convert the logic to the syntax of the active shell. Do not copy `set -o pipefail` into PowerShell or a shell that does not support it.

### When Intentional Error Handling Is Needed

Sometimes you need to print a message or collect data after a command fails. You can use `if` to handle it explicitly:

```bash
set -o pipefail
mkdir -p reports

if npm test 2>&1 | tee reports/test.log; then
  echo "Unit tests passed"
else
  test_status=$?
  echo "Unit tests failed with exit code $test_status" >&2
  exit "$test_status"
fi
```

Thanks to `pipefail`, the `if` condition receives a failure status if `npm test` fails even if `tee` writes the log successfully. The `else` branch saves the pipeline error code, prints a message to stderr, and returns the error code to GitLab.

If you need to distinguish the exact exit code of each component in a Bash pipeline, you can read the `PIPESTATUS` array immediately after the pipeline:

```bash
npm test 2>&1 | tee reports/test.log
statuses=("${PIPESTATUS[@]}")
test_status=${statuses[0]}
tee_status=${statuses[1]}

if [ "$test_status" -ne 0 ]; then
  exit "$test_status"
fi

if [ "$tee_status" -ne 0 ]; then
  echo "Could not write test log" >&2
  exit "$tee_status"
fi
```

`PIPESTATUS` is a Bash-specific feature. You must copy the array immediately after the pipeline because any subsequent command can overwrite its contents.

## 7. Distinguishing Shell Errors from GitLab Policies

Two layers determine a job's outcome:

- **Shell exit status** indicates whether the executed commands succeeded. Scripts should return non-zero when mandatory work fails.
- **GitLab configuration** decides how GitLab reacts to a job's status—such as whether the job is allowed to fail, retried, or run manually.

Example of `allow_failure: true`:

```yaml
security_scan:
  stage: verify
  script:
    - ./run-security-scan.sh
  allow_failure: true
```

The job can still display as failed, yet GitLab allows the pipeline to continue and does not treat that failure as blocking the whole pipeline under the `allow_failure` policy. This is an intentional workflow-level decision. It differs from `|| true`, which causes the shell itself to report success even when the command actually failed.

Only enable `allow_failure` for work that truly does not block a release, such as an experimental check or an informational warning step. Never use it to mask failures in builds, mandatory tests, package signing, or deployments.

`retry` can ask GitLab to rerun a job under certain conditions, but it does not fix the underlying cause of failure. If a job frequently fails due to test commands or shell pipelines returning wrong codes, fix the root cause rather than just increasing retry counts.

## 8. Common Error-Masking Scenarios

| Pattern | Risk | Solution |
|---|---|---|
| `npm test; echo done` | `echo` returns `0` and masks the test failure. | Use `npm test && echo done` or explicitly check exit codes. |
| `npm test \| tee test.log` | By default, Bash can pick up `tee`'s status. | Enable `set -o pipefail` before the pipeline. |
| `build.sh \| grep warning` | `grep` can succeed even if `build.sh` fails. | Use `pipefail` and evaluate the no-warning case separately. |
| `deploy.sh || true` | Every deployment failure is turned into success at the shell level. | Handle only expected error codes and fail on all others. |
| Placing mandatory checks in `after_script` | Errors in `after_script` do not fail the job. | Put checks in `script`; use `after_script` for cleanup and log collection. |
| Using `set -o pipefail` in an unsupported shell | The script can fail right at the shell setup line. | Verify the runner's shell or use syntax compatible with the environment. |

### Pipelines Containing `grep`

The `grep` command normally returns code `1` when no matching lines are found. This can be a normal outcome or an error depending on the job's purpose:

```bash
if grep -q "WARN" application.log; then
  echo "Warnings found; review the report"
else
  echo "No warning found"
fi
```

Placing the command in `if` makes it explicit that finding no match is a handled outcome branch. If `grep` is used in a longer pipeline, consider both the exit codes of other commands and the meaning of having no matches.

## 9. Notes When the Runner Uses PowerShell

On Windows, GitLab Runner can execute jobs using PowerShell or PowerShell Core. Bash variables and options such as `$?`, `set -e`, and `pipefail` do not have the same meaning in PowerShell.

For native programs such as `npm`, check `$LASTEXITCODE` immediately after invoking the program:

```yaml
windows_tests:
  stage: verify
  script:
    - |
      npm test
      $testExitCode = $LASTEXITCODE
      if ($testExitCode -ne 0) {
        Write-Error "Unit tests failed with exit code $testExitCode"
        exit $testExitCode
      }
```

`$ErrorActionPreference = 'Stop'` can turn certain non-terminating cmdlet errors into terminating errors, but it does not replace checking `$LASTEXITCODE` for native programs. When using `Tee-Object` or PowerShell pipelines, verify how your PowerShell and runner versions propagate native program exit codes; do not assume Bash behavior applies automatically.

## 10. How to Investigate When a Job Passes Despite Errors in Logs

When logs show error messages yet GitLab displays the job as passed, trace these steps:

1. Identify the exact command emitting the error message and its exit code.
2. Check whether that command is inside a shell pipeline (`|`) or a `;`-separated chain.
3. Check whether the last command of the chain or pipeline can return `0` after an earlier command failed.
4. Check whether `|| true`, `!`, `allow_failure`, or a conditional branch alters how errors are interpreted.
5. Verify whether the runner's shell is Bash, sh, or PowerShell and apply the matching exit code checking mechanism.
6. Fix the script to return the appropriate error code, rerun the pipeline, and verify the job transitions to `failed` when intentionally triggering a test failure.

For example, you can temporarily replace a test command with `false` on a test branch to verify the job no longer reports success when the first component of the pipeline fails. Use this check only in an appropriate environment; never leave simulated failures in a production release workflow.

## 11. Key Takeaways

Exit codes are the signal that tells GitLab whether a job completed properly. When chaining commands with `;`, an earlier command's status can be masked by a later command; when using shell pipelines, the default status can reflect only the final command. Use `&&` for steps that depend on prior success, use `||` intentionally, enable `pipefail` when running Bash pipelines, and check exit codes according to the runner's shell. When saving logs, pair `tee` with error preservation and appropriate artifact configuration so you both capture troubleshooting information and preserve accurate job status.
