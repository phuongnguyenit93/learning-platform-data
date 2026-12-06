# Controlled Retries Without Masking Real Failures

## Objectives

After this lesson, you can configure GitLab CI/CD to automatically retry jobs on transient infrastructure errors, cap retry attempts, and preserve clear failure signals when source code or tests genuinely fail. You will learn how to distinguish runner errors from script errors, evaluate operation safety before retrying, and investigate flaky tests.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing pipelines with `.gitlab-ci.yml` from jobs, stages, and runners to building, testing, packaging, and deploying. Retries help pipelines recover from transient disruptions, but applying them broadly to all failures can turn a pipeline green even while unstable bugs remain in the application or tests.

## What Problems Do Retries Solve?

A job can fail for many reasons:

- The runner is interrupted or hits a system failure.
- Connectivity to a dependency or registry is temporarily unavailable.
- A build command, script, or test uncovers a real defect.
- A test depends on execution order, timing, or shared state and passes inconsistently.
- A job exceeds its allowed timeout due to heavy workload or performance regressions.

These causes should not be handled identically. Retries are most effective when a failure is likely to clear after a brief pause and re-running the operation is safe. If an assertion fails due to wrong output, re-running the exact same assertion will not fix the root cause.

## Configuring Selective Retries

GitLab supports job-level `retry`. You can cap retry attempts with `max` and restrict eligible error types with `when`.

The following example retries only on runner system failures or matching stuck/timeout failures:

```yaml
stages:
  - test

integration_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
  script:
    - mvn --batch-mode verify
```

In this example:

- `max: 2` allows up to two retries after the initial attempt, meaning at most three executions total.
- `runner_system_failure` applies when the runner encounters a system-level error.
- `stuck_or_timeout_failure` applies when the job gets stuck or times out under that failure category.
- Normal errors where the script returns a non-zero exit code are excluded, so the job will not automatically retry under this configuration.

Explicitly specifying `when` makes the policy easier to review than retrying every error category. Exact failure reason names and coverage depend on your GitLab version; validate the configuration using your instance's CI Lint tool.

## Distinguishing Infrastructure Failures from Execution Failures

GitLab classifies failure causes to decide whether to retry. Common categories include:

| Failure Reason | Example | Appropriate Action |
| --- | --- | --- |
| `runner_system_failure` | The runner or execution environment hits a system error. | Can retry within limits if the operation is safe; also investigate runner health. |
| `stuck_or_timeout_failure` | The job is stuck or exceeds timeout as classified by GitLab. | Retry only if likely transient; if recurring, inspect resources and timeout limits. |
| `script_failure` | A command exits non-zero, an assertion fails, or a script detects an error. | Read logs and fix the root cause; do not auto-retry to mask errors. |
| `api_failure` or GitLab service errors | API communication fails in a matching category. | Consider bounded retries if supported by your GitLab version and the operation is safe to repeat. |

Not every network error is categorized identically. For instance, a `curl` command exiting non-zero is typically recorded by the shell as `script_failure`, even if the underlying issue was a transient connection drop. If you want to retry that specific command, implement bounded command-level retries with clear limits and conditions, and still exit with an error if attempts are exhausted.

## Job-Level Retries vs. In-Script Retries

GitLab's `retry` applies to the entire job based on failure reason. Sometimes you only want to retry a specific operation, such as downloading a package index from a registry. You can use a loop inside the script:

```yaml
download_dependencies:
  stage: test
  script:
    - |
      attempt=1
      max_attempts=3
      until curl --fail --silent --show-error https://packages.example.com/index.json -o package-index.json; do
        if [ "$attempt" -ge "$max_attempts" ]; then
          echo "Package download failed after ${attempt} attempts" >&2
          exit 1
        fi
        echo "Temporary download error; retry ${attempt}/${max_attempts}"
        attempt=$((attempt + 1))
        sleep 3
      done
    - test -s package-index.json
```

This snippet retries only the file download, capped at three total attempts. If all attempts fail, it exits non-zero so the job still fails. Use `curl --fail` so HTTP 4xx/5xx responses are not mistaken for successful downloads merely because the server returned a body.

In-script retries need bounded wait times, backoff pauses, and enough logging to investigate. For write operations or API calls with side effects, verify whether the server already processed the request before sending it again.

Avoid nesting multiple retry layers without calculating total attempts. For example, a job retrying twice around a script looping five times can trigger up to fifteen calls against a service, amplifying load or repeating side effects.

## Verifying Idempotency Before Retrying

Idempotent means repeating the same operation multiple times leaves the system in the same intended state without unintended side effects. This is an essential precondition before automatically retrying partially executed operations.

Examples:

| Operation | Risk When Retrying | Safer Design |
| --- | --- | --- |
| Downloading dependencies or reading metadata | Usually minimal side effects, though can consume resources or hit rate limits. | Use timeouts, bounded retries, and backoff. |
| Building artifacts in the job workspace | Could overwrite old files or reuse partial outputs. | Clean or create a fresh workspace/output path per run; never reuse broken files. |
| Creating database fixtures | Could insert duplicate records or leave schemas half-migrated. | Use transactions, pipeline-scoped identifiers, and controlled cleanup. |
| Publishing packages | Could publish multiple times or overwrite versions. | Use immutable versions, check whether the package already exists, and design deterministic publish steps. |
| Deploying applications | Could deploy repeatedly, run migrations twice, or shift traffic multiple times. | Use idempotent deployments, locks/concurrency controls, and pre-flight state checks before proceeding. |

If the runner disconnects after a server receives a deploy command but before the job gets the response, a retry may issue the command a second time. Before enabling retries on deploy jobs, ensure deployments are safe to repeat or check existing state to see how far the previous attempt progressed.

## Never Use Retries to Mask Flaky Tests

A flaky test has identical source code and inputs yet produces varying outcomes across runs. Common causes include:

- Dependence on timing, timezones, or the system clock.
- Shared databases, files, or resources across parallel tests.
- Race conditions, unsynchronized threads, or arbitrary `sleep` waits.
- Reliance on unstable external services, networks, or test data.
- Missing post-test cleanup or execution-order dependencies.

If you retry every `script_failure`, a test can fail on the first run, pass on the second, and turn the pipeline green. That result destroys signal about test suite reliability. Instead of treating retries as a fix, record which tests flake, their frequency, environment, and cause; then fix synchronization, isolation, data, or dependencies.

If the organization needs to temporarily monitor an unstable test without blocking everyone, use a quarantine mechanism or separate classification with an owner, remediation deadline, and clear reporting. Never silently ignore failures or make retries the sole gate for accepting quality.

## Inspecting Outcomes Across Attempts

When a job is retried, examine both the initial failure and the subsequent re-run. A final passing attempt does not mean the initial run had no underlying error.

When investigating, record:

- Failure reason for each attempt.
- Runner, executor, image, and timestamps.
- Logs from both the first attempt and later attempts.
- Whether the job caused side effects before failing.
- Total extra duration introduced by retries.
- How often the same error appears in other pipelines.

In GitLab, open the retried job from pipeline details and inspect the trace for each execution attempt as supported by your version's UI. Compare timestamps, runners, and error messages to determine whether the error recurs on the same environment or happens sporadically.

Retries increase wait times and runner load. If multiple jobs simultaneously retry an overloaded service, they can prolong an outage. Keep retry counts low, space script retries sensibly, and monitor retry rates over time.

## Example Testing Pipeline with Controlled Retries

```yaml
stages:
  - test
  - package

unit_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
  script:
    - mvn --batch-mode test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml

package_app:
  stage: package
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode package -DskipTests
  artifacts:
    paths:
      - target/*.jar
```

In this example, `unit_tests` retries only when the runner hits the selected infrastructure failure categories. If Maven tests return `script_failure` due to failed assertions, the job fails so the team addresses it. JUnit reports are declared so GitLab collects test outcomes even when tests fail and the job proceeds to upload artifacts.

The `package_app` job sits in a later stage and runs only when pipeline conditions permit and the `test` stage completes successfully. If unit tests remain failed after the allowed retries, the package job normally does not run. Do not add `allow_failure: true` just to let the pipeline proceed when testing is a mandatory quality gate.

## Triage and Retry Decisions

| Situation | Decision | Rationale |
| --- | --- | --- |
| Runner fails once with a system error; next run succeeds normally | Keep bounded retry and monitor runner health. | Failure is likely transient infrastructure. |
| Test assertion fails consistently | Do not auto-retry. | This is a functional or test bug requiring investigation. |
| Test passes intermittently | Do not use retries to turn the pipeline green; open a flaky test investigation. | Unstable results indicate a quality issue. |
| Read-only API temporarily unavailable | Retry read command with timeout and backoff. | Read operations are generally safer to repeat than writes. |
| Unclear whether a previous publish/deploy finished | Do not retry before verifying state and idempotency. | Risks creating duplicate side effects. |
| Job times out repeatedly | Investigate performance, concurrency, resources, and timeouts. | Increasing retries does not solve slow execution. |

## Hands-On Exercise

1. Create a Maven test job with `retry: max: 2` limited to `runner_system_failure` and `stuck_or_timeout_failure`.
2. Run a test with a failing assertion; confirm the job does not auto-retry under that policy and remains failed.
3. In a sandbox environment, simulate an eligible infrastructure error and observe the retry count and per-attempt logs.
4. Implement a metadata download command with in-script retries capped at three attempts, exiting non-zero if it still fails.
5. Audit a write or deploy operation before enabling retries; identify how to guarantee idempotency or check state before the next attempt.
6. Run the same test suite multiple times to uncover flaky tests; document the test, reproduction conditions, and fix instead of ignoring failures.
7. Compare total pipeline duration and retry counts before and after applying the policy.

Upon completion, you can use retries to recover from transient infrastructure failures while keeping application and test errors visible. A solid policy uses finite attempt limits, explicit failure classification, idempotent operations, and sufficient logging for root-cause investigation.
