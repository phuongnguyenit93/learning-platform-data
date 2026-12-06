# Reading Trace Logs to Find the First Failing Step

This lesson belongs to the **APIs and Observability** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches practical GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely.

When a job fails, the final line often only states that GitLab marked the job as failed, such as `Job failed: exit code 1`. The root cause is usually higher up: a command returned a non-zero exit code, a test failed, a dependency could not be downloaded, or the executor failed to create the environment. Reading trace logs methodically helps you locate the first step that prevented work from continuing, separate root errors from cascading messages, and fix the right thing.

This lesson explains how to open job traces from the UI and REST API, identify GitLab Runner phases, read commands and exit codes, investigate shell scripts and pipeline commands, distinguish `before_script`, `script`, `after_script`, retries, and parallel jobs, and protect sensitive data in logs.

## 1. What does a trace log record?

A trace log is the output stream GitLab stores for a job. It typically contains:

- Executor and environment preparation steps.
- Source code checkout and cache/artifact restoration.
- Commands from `before_script` and `script`.
- Output from compilers, test runners, package managers, and scripts.
- `after_script`, artifact/cache upload, and cleanup steps.
- Job completion status along with exit code or cancellation reason.

A trace is not always a complete record of all activity on the host. It does not automatically include all runner system logs, Docker/Kubernetes node logs, or cloud API audit logs. When the trace points to an executor failure, correlate with runner service logs or infrastructure systems if you have access.

```mermaid
flowchart TD
    A[Job picked up by runner] --> B[Prepare executor/environment]
    B --> C[Get sources and restore cache/artifact]
    C --> D[before_script]
    D --> E[script commands]
    E --> F{Command failed?}
    F -- Yes --> G[Job enters failure handling]
    F -- No --> H[after_script]
    G --> H
    H --> I[Upload artifact/cache and cleanup]
    I --> J[Runner reports result to GitLab]
```

The diagram shows a high-level flow. Specific phases can vary by executor, job type, declared caches/artifacts, and GitLab Runner version.

## 2. Opening trace logs from the GitLab UI

To find the failure for a specific run:

1. Open the project and go to **Build → Pipelines** or the corresponding CI/CD menu for your GitLab version.
2. Select the pipeline matching the branch/tag, commit SHA, and timestamp.
3. Open the job in `failed`, `canceled`, or `running` state that needs investigation.
4. Read the trace from the top to identify the phase; then focus on the log region around the first failing command.
5. Open the artifact, test report, or runner information tabs if available.
6. If the job was retried, confirm which attempt you are viewing.

Do not simply pick the last job in the pipeline. A downstream job may fail because an artifact from an earlier job does not exist; the root cause may be a build job that failed earlier. Follow the dependency graph and find the first job that broke the workflow.

### Confirming the right job and attempt

Before reading the log, note:

| Information | Why it is needed |
| --- | --- |
| Project ID/path | Avoid investigating the wrong repository |
| Pipeline ID and URL | Identify the exact execution |
| Ref and commit SHA | Identify the exact source code being checked |
| Pipeline source | Distinguish push, merge request, tag, schedule, API, or downstream |
| Job ID and job name | Open the trace and artifacts for the right job |
| Retry attempt | Retried jobs may have new IDs and separate logs |
| Runner/executor | Separate script errors from execution environment errors |

Two jobs with the same name in a matrix/parallel setup or two retry attempts do not necessarily share the same log. Use the job ID of the exact attempt when calling the API.

## 3. Identifying phases in a trace

GitLab Runner typically splits a trace into collapsible sections in the UI. Section names can vary by version and executor, but these groups are common:

| Phase/section | Typical content | Types of errors to look for |
| --- | --- | --- |
| Prepare executor | Initialize Shell/Docker/Kubernetes/VM executor | Runner offline, Docker daemon error, pod unschedulable, missing permissions |
| Prepare environment | Create workspace, container/pod, and environment variables | Image pull failure, out of disk space, mount error, or permission error |
| Get sources | Clone/fetch repository, checkout commit | Git authentication, shallow clone, DNS/TLS, missing ref |
| Restore cache | Download cache before running job | Cache backend error, permissions, corrupted archive |
| Download artifacts | Download artifacts from upstream jobs | Expired artifact, upstream producer failed, access permissions |
| Step script | Run `before_script` and `script` | Non-zero command exit code, test failure, missing dependency, misconfiguration |
| After script | Run `after_script` | Cleanup or diagnostic collection failure |
| Upload artifacts | Package and upload artifacts/reports | Wrong file path, file too large, object storage or upload permission error |
| Archive cache | Package and store cache | Disk/network/backend error |
| Cleanup | Remove workspace, file variables, and temporary resources | Permissions, open file handles, or executor cleanup failure |

Actual section names may appear as `prepare_executor`, `prepare_script`, `get_sources`, `restore_cache`, `download_artifacts`, `step_script`, `after_script`, `upload_artifacts_on_success`, `upload_artifacts_on_failure`, or `cleanup_file_variables`. Use them as hints to partition the log; do not assume every job contains all sections.

### Starting from the failing phase

- If the error occurs before `step_script`, check the runner/executor, network, checkout, cache, or upstream artifacts.
- If the error occurs inside `step_script`, find the first command returning a non-zero exit code and inspect tool output.
- If the error occurs in `after_script`, check whether it is a cleanup issue or the main cause; this phase's semantics differ from `script`.
- If the error occurs during artifact/cache upload, the script may have succeeded, yet the job failed to meet its output-saving requirements.
- If the error occurs during cleanup, check resources and the executor; do not rush to modify source code.

## 4. Finding the first failing step instead of stopping at the last error line

Abbreviated trace example:

```text
$ ./gradlew clean test
> Task :compileJava
> Task :test
OrderServiceTest > createsOrder() FAILED
    java.lang.AssertionError: expected: <201> but was: <500>

3 tests completed, 1 failed

FAILURE: Build failed with an exception.
* What went wrong:
Execution failed for task ':test'.
> There were failing tests. See the report at: ...

ERROR: Job failed: exit code 1
```

The line `Job failed: exit code 1` is the final outcome. `Execution failed for task ':test'` explains that the Gradle task failed. Evidence closer to the root cause is the `OrderServiceTest` assertion: the endpoint returned 500 instead of 201. The next step is to open the test report and test trace to see why the service returned 500.

### Rules for reading in order

1. Find the job termination message: exit code, timeout, canceled, or executor error.
2. Identify the phase containing the last meaningful error.
3. Scan upward for the first failing command or test within that phase.
4. Read the log lines immediately before that command for inputs, configuration, and setup steps.
5. Determine whether subsequent errors are consequences or independent errors.
6. Cross-check with test reports, artifacts, and runner logs if needed.

Here, "first error" means the first error that prevented the workflow from continuing as designed. Not every earliest `ERROR`, `WARNING`, or stack trace line is the root cause. An application may log a non-fatal warning and continue; a `grep` command may return 1 because no match was found by design; a script may catch and handle an error.

## 5. Distinguishing root errors from cascading errors

An initial error can trigger several downstream messages:

```text
Could not resolve dependency: com.example:shared-lib:2.1.0
Compilation failed because required classes are missing
Tests could not start
Artifact dist/app.jar not found
ERROR: Job failed: exit code 1
```

In this sequence, the dependency resolution error is likely the root cause. Compilation/test failures and the missing artifact are consequences of the build producing no output. Fixing the artifact path first will not resolve the missing dependency.

### How to recognize cascading errors

- Multiple later errors refer to the same missing file, class, package, or service that was never created.
- Subsequent steps report "not found", "connection refused", or "no such file" after an earlier setup step failed.
- A downstream job fails because an upstream artifact does not exist.
- The end of the log has a generic message while the specific error appeared earlier.
- One test failure causes many subsequent tests to fail due to a shared fixture or unstarted service.

### When there are multiple independent errors

Not every log has a single root cause. For example, linting might flag formatting issues in one file while an integration test fails to connect to a database. Separate error branches by job/phase and record each independent cause. Fixing the first error and re-running may reveal the next one; that does not mean the initial diagnosis was wrong.

## 6. Reading exit codes and shell behavior

GitLab marks a job according to the results of its script and execution phases. An exit code of `0` usually denotes command success; a non-zero code denotes failure by command convention. However, scripts can explicitly catch errors, ignore them, or alter exit code propagation.

Example:

```bash
./scripts/build.sh
echo "Build command returned: $?"
```

`$?` is the exit code of the most recent command. If you run another command before reading `$?`, the value changes. Therefore, if you need to record the exit code, capture it immediately after the command.

### `set -e` and cases where the shell continues running

A script may use:

```bash
set -euo pipefail
```

- `-e`: tells the shell to exit when a command fails in contexts where errexit rules apply.
- `-u`: treats unset variables as errors during expansion.
- `pipefail`: returns a non-zero exit code if any command in a pipeline fails, rather than using only the last command's exit code.

`set -e` has context-dependent exceptions, such as commands inside `if` conditions, parts of `&&`/`||`, or certain pipeline/function constructs. Therefore, do not assume every non-zero command automatically aborts the script. Read the control flow and verify whether the script handles errors.

### `|| true` and `allow_failure`

```bash
grep -q "optional-feature" config.txt || true
```

Here, `grep` returns 1 if the string is not found, and `|| true` turns the entire expression into success. This may be intentional if the string is optional, or it can hide real errors if overused.

`allow_failure: true` is a job-level configuration: the job can end with a `failed` status while the overall pipeline is still treated as successful under GitLab rules. It does not change the shell exit code and does not suppress the log.

### Pipeline commands and `pipefail`

When using pipes:

```bash
curl --fail --silent --show-error "$URL" | tar -xz -C dist
```

Without `pipefail`, the shell may observe only `tar`'s exit code; if `curl` fails while `tar` returns 0 on empty input or another path, the download failure can be masked. Use:

```bash
set -o pipefail
curl --fail --silent --show-error "$URL" | tar -xz -C dist
```

`curl --fail` also ensures HTTP 4xx/5xx responses fail the command rather than passing an error response body downstream as a successful download.

## 7. Explicitly logging steps and exit codes in scripts

When a script runs multiple commands, step-labeled logs make pinpointing failures much faster. Bash example:

```bash
#!/usr/bin/env bash
set -euo pipefail

run_step() {
  local step_name="$1"
  shift

  printf '\n==> START: %s\n' "$step_name"
  if "$@"; then
    printf '<== PASS: %s\n' "$step_name"
  else
    local rc=$?
    printf '<== FAIL: %s (exit=%s)\n' "$step_name" "$rc" >&2
    return "$rc"
  fi
}

run_step "install dependencies" ./scripts/install-dependencies.sh
run_step "compile application" ./scripts/compile.sh
run_step "run unit tests" ./scripts/test-unit.sh
run_step "package release" ./scripts/package.sh
```

When a step fails, the log clearly records the step name and exit code; `run_step` returns the error code so the job stops before the next step. Do not pass secrets as arguments to `run_step` if they could appear in logs or process listings.

### Avoid overusing `set -x`

`set -x` prints commands after the shell expands variables. If commands contain tokens, passwords, URLs with credentials, or sensitive content, the trace can expose secrets. Prefer logging step names, error codes, and filtered details. Enable xtrace only within a narrow scope, on non-sensitive data, and after reviewing who has access to logs.

## 8. Reading `before_script`, `script`, and `after_script`

In a GitLab CI job:

- `before_script` runs preparation commands before `script`.
- `script` contains the main work of the job.
- `after_script` runs cleanup or diagnostic collection after the script phase.

`before_script` and `script` are concatenated to run in the same shell context, so shell variables or directory changes made in `before_script` persist into `script`. This does not apply to `after_script`, which runs in a separate shell context.

Example:

```yaml
integration-tests:
  stage: test
  before_script:
    - ./scripts/start-test-dependencies.sh
    - ./scripts/wait-for-services.sh
  script:
    - ./scripts/run-integration-tests.sh
  after_script:
    - ./scripts/collect-test-diagnostics.sh
    - ./scripts/stop-test-dependencies.sh
```

When the trace fails in `wait-for-services.sh`, the main tests may not have started yet. Do not adjust test assertions if a service dependency is not ready. If `run-integration-tests.sh` fails, inspect the test logs. If errors appear only in `after_script`, determine whether cleanup failed and which phase determined the job status.

### `after_script` uses a separate shell context

`after_script` executes in a separate shell context with the working directory reset according to Runner rules; shell variables created in `script` do not carry over into `after_script`. To share data, use files in the workspace or appropriate CI/CD variables.

Errors in `after_script` do not alter `script`'s exit code and do not turn an already successful job into failed. However, the log will still record cleanup errors. Therefore, distinguish:

- `script` failure: direct cause that failed the job by command exit code.
- `after_script` failure: cleanup/diagnostics did not complete; may require investigation even though job status did not change.
- Artifact upload failure: the job can fail during upload even when the main script succeeded.

### Cleanup when a job is canceled or times out

Do not assume `after_script` runs in every situation. The runner/host may be killed, lose connectivity, or run out of time for cleanup. Temporary resources should have TTLs, names tagged with pipeline/job IDs, and idempotent deletion so they can be cleaned up even when jobs do not finish normally.

## 9. Locating errors by phase and message type

| Trace symptom | Area to inspect | Diagnostic questions |
| --- | --- | --- |
| `Preparing the "docker" executor` then fails | Prepare executor | Is the Docker daemon running? Does the runner have permissions? |
| `Pulling docker image` then fails | Image pull | Do the image/tag exist? Are registry credentials and network working? |
| `Getting source from Git repository` then fails | Get sources | Issues with token/SSH key, ref, DNS/TLS, or clone depth? |
| `Restoring cache` then fails | Cache | Are the backend, permissions, archive, and disk healthy? |
| `Downloading artifacts` then fails | Artifact download | Does the upstream job have artifacts? Have they expired? |
| `$ ./gradlew test` then task failed | Script/test | Which test failed first? Is there a report or stack trace? |
| `command not found` | Script environment | Does the image include the binary? Is `PATH` correct? |
| `Permission denied` | Filesystem/process | Runner user, executable bit, mounts, or file permissions? |
| `Connection refused`/timeout | Service/network | Is the service ready? Are hostname, port, and network right? |
| `Uploading artifacts` then fails | Artifact upload | File path, size, expiry, credentials, or storage backend? |
| `Job failed: exit code 1` | Final result | Find the earlier command/phase that returned a non-zero exit code |

### Artifact upload failing after tests pass

Example:

```text
$ ./scripts/test.sh
All tests passed

Uploading artifacts...
WARNING: reports/junit.xml: no matching files
ERROR: No files to upload
ERROR: Job failed: exit code 1
```

In this case, tests passed, yet the job could not save the configured report. Check the working directory, artifact path, whether the file was generated, and whether the glob matches. Do not edit tests just because the overall job failed.

## 10. Reading test reports to find the first failing test

The trace usually shows that the test runner failed, while the test report reveals the exact test name, suite, and assertion failure. If a job exports JUnit:

```yaml
unit-tests:
  stage: test
  script:
    - ./gradlew test
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml
    paths:
      - build/reports/tests/
```

`when: always` instructs GitLab to upload artifacts regardless of job success or failure (subject to lifecycle/timeout limits and runner capability). The report path must match the actual working directory.

When tests fail:

1. Check the trace to identify which test task ran and its exit code.
2. Open the test report to find the first suite/test with a failure.
3. Read the full assertion message and stack trace.
4. Inspect test setup/fixtures/service dependencies before modifying production code.
5. Compare with a successful run or re-run the specific test on the same commit.

A test report may contain multiple independent failures. Prioritize the first failure by execution order or dependency, while still recording other independent failures.

## 11. Fetching traces with the REST API v4

The GitLab REST API provides an endpoint to download a job's trace:

```http
GET /projects/:id/jobs/:job_id/trace
```

On GitLab.com, the base URL is typically `https://gitlab.com/api/v4`; for self-managed, replace with your instance domain. Use the project ID or URL-encoded project path and the job ID of the exact attempt.

Example:

```bash
export GITLAB_URL="https://gitlab.example.com"
export PROJECT_ID="12345"
export JOB_ID="98765"
export GITLAB_READ_API_TOKEN="<token-read-api>"

curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/trace" \
  --output job-trace.log
```

The trace endpoint returns raw plain text, not JSON. Do not pipe this response into `jq`. If the job is still running, the trace may contain only output written up to the query time; query again later if you need newer lines.

### Finding error indicators in a trace file

```bash
grep -n -E 'ERROR|FAILED|FATAL|exit code|command not found|Permission denied|Connection refused' job-trace.log
```

This command lists line numbers with notable keywords, but does not automatically determine the root cause. An `ERROR` line might be a handled warning; an error without these keywords could be missed. After finding candidate lines, inspect the surrounding context with `sed`:

```bash
sed -n '120,190p' job-trace.log
```

Do not grab only lines containing `ERROR` and discard surrounding context; root-cause clues often lie in the preceding command or inputs printed right before the failure.

### What permissions are required to fetch traces via the API?

The token needs permission to read jobs/pipelines and the project under GitLab's access rules. Use a read-only token with the minimal scope required for the endpoint. `CI_JOB_TOKEN` supports only specific endpoints and project access; do not assume it can read all job traces across all projects. Never place tokens in URL query strings or logs.

## 12. ANSI colors and section markers in raw traces

Traces in the UI display colors and collapsible sections. When downloading raw traces via the API, the data may contain ANSI escape sequences or Runner-generated section markers.

Example of ANSI codes that can look like strange characters in logs:

```text
\x1b[31mERROR\x1b[0m: compilation failed
```

These are terminal color codes, not part of the error content. When processing logs with scripts, you may want to strip ANSI escape sequences before searching or reporting. Keep the raw copy if needed for auditing; create a separate normalized copy for analysis.

Section markers may look like `section_start`/`section_end` with timestamps and section names. They tell the UI which regions can collapse. Do not treat markers as command errors. When analyzing with tools, parse markers to group logs by phase while preserving original commands and output.

## 13. Reading traces across retries, parallel jobs, and child pipelines

### Retries

Retries create a new attempt. When a job fails initially and then succeeds on retry:

- The first attempt may remain visible in history.
- The retry attempt's job ID may differ.
- Traces and artifacts are bound to each specific attempt.
- The overall pipeline reflects status according to GitLab's current execution/logic.

When reporting failures, state clearly which attempt failed and which succeeded. Sending only the last attempt's trace may hide the original failure; sending only the first attempt may mislead readers into thinking the job is still failing.

### Parallel and `parallel:matrix`

Each instance of a parallel/matrix job can run on different runners, variables, and inputs. Do not merge instance logs into one stream and assume the first error line explains all instances. Record the job ID, instance name, and matrix variables to compare failing cases against passing ones.

### Child and multi-project pipelines

A parent pipeline may fail at a trigger/bridge job because a downstream pipeline failed. Open the downstream pipeline and locate the actual failing job. Record the parent pipeline ID, child pipeline ID, and job ID so others can trace the entire path.

## 14. Runner/executor logs when the trace is not enough

If the trace stops during environment preparation or reports only a generic error, inspect runner/host logs according to operational permissions:

| Executor | Additional log sources | Example issues |
| --- | --- | --- |
| Shell | GitLab Runner service log, system journal | User permissions, shell path, host dependencies |
| Docker | Runner log, Docker daemon log, container events | Image pull, daemon, mounts, disk, privileged settings |
| Kubernetes | Runner log, pod events, container logs, node events | Pod pending, quota, RBAC, image pull, OOMKilled |
| Autoscaler/VM | Runner manager, cloud control plane, instance bootstrap logs | IAM, quota, machine startup, networking, and cleanup |

Example on Linux systemd:

```bash
sudo journalctl -u gitlab-runner --since "30 minutes ago" --no-pager
```

Without access to the runner host, do not guess from the trace alone. Document the job ID, pipeline ID, timestamp, and failing phase so a runner administrator can correlate logs. Redact tokens, URLs containing credentials, and internal details before sharing infrastructure logs.

## 15. Enabling debug traces under strict control

When normal logs lack sufficient detail, GitLab supports debug tracing via `CI_DEBUG_TRACE` in certain runner/GitLab configurations:

```yaml
diagnostic-job:
  stage: test
  variables:
    CI_DEBUG_TRACE: "true"
  script:
    - ./scripts/reproduce-failure.sh
```

Debug traces log far more shell detail, including commands after variable expansion. This can expose tokens, passwords, URLs with credentials, or sensitive data even when variables are marked masked. Never enable debug traces for pipelines from untrusted forks/MRs or jobs holding production secrets.

Enable it only when:

- You have appropriate log access and a clear diagnostic reason.
- The job runs on a trusted ref/project with secrets removed or replaced by test credentials.
- The scope is kept minimal, ideally a single job/run.
- Investigators know the log will be verbose and restrict who can view it.
- You turn it off immediately after gathering enough data.
- You inspect and redact the log before sharing, and rotate credentials if any exposure is suspected.

If the issue lies in the runner's executor or network, job-level debug traces may still be insufficient; runner/service logs will be needed through administrative channels.

## 16. Common errors and how to locate the first step

| Symptom | First step to inspect | Possible causes |
| --- | --- | --- |
| `command not found` | First command that could not locate the binary | CI image lacks tool, wrong `PATH`, or dependency not installed |
| `Permission denied` | Denied command/file operation | Executable bit, user, mount, or filesystem permissions |
| HTTP 401/403 | First request to registry/API | Wrong token, expired token, or missing scope/role |
| HTTP 404 downloading dependency | First URL/package path not found | Repository URL, package version, or access permissions |
| DNS lookup failed | First request needing hostname resolution | DNS resolver, network policy, or wrong hostname |
| Connection refused | First call to a service | Service not ready, wrong port, or process not running |
| Out of memory/OOMKilled | Build/test phase with peak memory usage | Runner/container memory limit too low or workload too large |
| No space left on device | First failing file write | Workspace/cache/log full or disk quota exceeded |
| Test assertion failed | First test with expected/actual mismatch | Regression, fixture, or test environment issue |
| Artifact path mismatch | Upload artifacts phase | Wrong working directory or glob pattern |
| Job timeout | Command running at the timeout moment | Deadlock, network wait, slow test, or timeout set too low |
| Runner system failure | Executor/prepare/cleanup phase | Runner host, executor, container, or cluster error |

### Sample analysis workflow

Suppose a trace shows:

```text
$ ./scripts/start-db.sh
Database container started

$ ./scripts/wait-db.sh
Waiting for database...
ERROR: database did not become ready within 30 seconds

$ ./scripts/run-integration-tests.sh
ERROR: cannot connect to database at db:5432
```

The first meaningful error is that the database did not become ready within the wait window. The integration test connection error is a consequence. Investigation steps:

1. Inspect the database container/service logs.
2. Check health checks, credentials, and initialization.
3. Verify the service alias `db` and port 5432 in the job network.
4. Check the timeout/startup duration.
5. Run tests only after the health check confirms the service is ready.

Do not immediately increase the timeout if the database is crashing due to misconfiguration; find out why the service failed to become ready.

## 17. Checklist for reading trace logs

- Confirm the exact project, pipeline ID, ref, commit SHA, and pipeline source.
- Confirm the job ID and retry attempt being investigated.
- Read phases/sections to see whether the failure is in executor, sources, cache, artifacts, script, or cleanup.
- Locate the first command returning a non-zero exit code.
- Read context before/after the command rather than searching only for `ERROR`.
- Distinguish root errors from cascading errors and independent failures.
- Check `set -e`, `pipefail`, `|| true`, shell conditionals, and error-handling logic.
- Distinguish `before_script`, `script`, `after_script`, and artifact uploads.
- Open test reports/artifacts to pinpoint the failing test or file.
- For retries/parallel/child pipelines, record the exact job ID and pipeline ID.
- When traces are insufficient, request runner/executor logs from authorized personnel.
- Enable `CI_DEBUG_TRACE` only under strict control and disable it after investigation.
- Redact tokens, secrets, credentialed URLs, and sensitive data before sharing.
- Document the root cause, supporting evidence, fix steps, and rerun outcome.

Reading trace logs effectively means following the execution flow from phase to command and isolating the first error that prevented the pipeline from continuing. By separating root errors from cascading messages, understanding exit codes and shell behavior, and cross-checking test reports or runner logs when needed, teams can fix the actual cause instead of treating symptoms at the end of a job.
