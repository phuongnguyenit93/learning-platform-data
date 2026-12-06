# `retry` by failure type and retry count limits

This lesson belongs to the **Status and Controls** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

In CI/CD, a job sometimes fails due to transient issues such as a Runner losing connection, an API not responding, or a backing service not yet being ready. Re-running the job can help overcome temporary glitches. However, if a job fails due to a syntax error, failing tests, or misconfiguration, retrying usually repeats the same outcome and wastes pipeline time.

GitLab CI/CD provides the `retry` keyword to automatically re-run a job up to a limited count and for selected failure types. Designing retries requires answering three questions: how many times is the job allowed to retry, which failure causes qualify for a retry, and is the job's operation safe to execute multiple times?

## 1. How does `retry` work?

`retry` is a job-level attribute in `.gitlab-ci.yml`. When a job fails under a configured condition, GitLab creates a new execution attempt for that same job. The job runs again from the beginning using its original configuration; GitLab does not resume from the last failed command.

There are two basic ways to declare it:

```yaml
test_job:
  script:
    - ./scripts/test.sh
  retry: 2
```

Or use the map form to specify both count and conditions:

```yaml
test_job:
  script:
    - ./scripts/test.sh
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
```

`retry: 2` allows up to two retries after the initial attempt. Thus, the maximum total number of executions is three: one initial run and two retries. `max` accepts values from `0` to `2`; `0` means no retries.

| Configuration | Initial runs | Maximum retries | Maximum total executions |
| --- | ---: | ---: | ---: |
| `retry: 0` | 1 | 0 | 1 |
| `retry: 1` | 1 | 1 | 2 |
| `retry: 2` | 1 | 2 | 3 |

This limit prevents infinite job loops. Retrying does not guarantee the subsequent run will succeed; if all attempts fail, the job still fails and the pipeline reflects that status.

## 2. Choosing an appropriate retry count

Do not set `retry: 2` on every job by habit. The retry count should be based on the likelihood of transient failures, execution cost, and the impact of repeating the operation.

- **No retry (`0`):** suitable for steps with clear deterministic failures, operations unsafe to repeat, or jobs that must report errors immediately.
- **One retry (`1`):** suitable when transient glitches are rare and a single retry can resolve them.
- **Up to two retries (`2`):** can be suitable for flaky infrastructure errors, but only when the job can be safely re-run and the cost is not excessive.

For example, a job that only checks service health over HTTP can retry when the connection is interrupted. Conversely, a job that publishes a release to a repository should not automatically retry if the target system might create duplicate releases or overwrite data on each call.

Consider the job's runtime. A build job taking 20 minutes with two retries can consume up to 60 minutes of Runner time for a single change. If the error is a deterministic compilation error, that extra time adds no value.

## 3. Selecting failure types with `retry:when`

When using the map form, `retry:when` specifies the failure reasons eligible for retry. Common failure types include:

| Failure type | General meaning | When to consider retrying |
| --- | --- | --- |
| `runner_system_failure` | The Runner encountered a system error while executing the job | The Runner or execution environment experienced a transient issue |
| `stuck_or_timeout_failure` | The job got stuck or timed out per GitLab conditions | Timeout is likely due to transient infrastructure or service slowness |
| `api_failure` | Error when the job communicated with the GitLab API | API was temporarily unavailable |
| `script_failure` | The job script exited with an error status | Consider only if the script can fail due to an identified transient cause |
| `unknown_failure` | GitLab could not determine a specific cause | Use cautiously since the root cause is unclear |
| `always` | Allows retry for any failure type | Use only when there is a clear reason and the job is safe to re-run |

The list of supported failure reasons may vary by GitLab version. When targeting a specific failure type, check the documentation for your running GitLab version and verify that the value is accepted by CI Lint.

Example of retrying only on Runner or GitLab communication errors:

```yaml
build_app:
  stage: build
  script:
    - ./scripts/build.sh
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
      - api_failure
```

With this configuration, an error caused by the build script returning a non-zero exit code is not automatically retried simply because it is a `script_failure`; the job only retries for the listed reasons. This selective approach is useful for handling infrastructure glitches without repeating deterministic build failures.

### Why shouldn't you use `always` by default?

`always` causes every failure reason to trigger a retry, including test failures, syntax errors, or misconfigurations. If a test job consistently fails due to a broken assertion, GitLab will re-run the same test and may give the false impression that the error is merely intermittent.

Only use `always` when every execution is safe, the cost is acceptable, and the goal truly is to retry regardless of cause. For most pipelines, selecting specific failure categories is far more predictable.

## 4. Retrying by exit code with `retry:exit_codes`

Some scripts can return dedicated exit codes for transient errors. `retry:exit_codes` lets you configure GitLab to re-run the job when the script terminates with a specified exit code.

For example, establish a script convention returning `75` when encountering a retryable transient error:

```yaml
publish_metadata:
  stage: publish
  script:
    - ./scripts/publish-metadata.sh
  retry:
    max: 2
    exit_codes: 75
```

In this example, exit code `75` is a script convention indicating a temporary error. It is not a special exit code that GitLab automatically interprets as a network error; the script itself must classify the cause and return the appropriate code. Other exit codes will not trigger a retry under this configuration.

For publish jobs, only use a retry code when the script confirms the operation has not been applied and can be retried safely. If the request may have been processed by the repository while the response was lost, query the package state before resending to avoid creating or overwriting versions unintentionally.

You can use a list of exit codes if multiple transient error categories are defined. `exit_codes` must be a supported integer or list of integers. For example:

```yaml
retry:
  max: 2
  exit_codes: [75, 76]
```

Only include a code in the list if the script clearly defines its meaning and it genuinely represents a retryable error. Do not include generic codes like `1` if they are also used for syntax errors, test failures, or misconfigurations.

`retry:exit_codes` depends on the GitLab version. Check the minimum version supporting this attribute before adding it to templates shared across multiple instances.

## 5. Distinguishing infrastructure failures from script failures

Not every job failure shares the same root cause. Before choosing a retry policy, classify the issue:

| Symptom | Cause category | Appropriate handling |
| --- | --- | --- |
| Runner lost connection or executor failed | Runner infrastructure | Can apply limited retry with `runner_system_failure` |
| Job timed out due to temporarily slow service | Infrastructure or dependency | Investigate timeout; retry if recoverable and job is safe |
| GitLab API temporarily failed | GitLab communication | Can retry with `api_failure` or retry requests inside script |
| Compiler reports syntax error | Source code error | Fix the code; do not auto-retry |
| Unit test fails with consistent assertion | Logic error or test expectation | Fix code/test; do not auto-retry |
| Dependency does not exist or wrong version | Configuration error | Fix coordinates or configuration; retry will not help |
| Script returns error due to HTTP 429 or temporary rejection | Dependent application error | Classify HTTP codes clearly and use bounded retry/backoff |

`script_failure` is a broad category: GitLab knows the script failed, but cannot infer whether the failure is transient. Retrying all `script_failure` events can cause a deterministic logic error to be re-run multiple times. Use `exit_codes` or in-script handling when finer distinction is needed.

## 6. GitLab job retry vs. in-script retry

There are two common retry layers:

- **GitLab job retry:** re-runs the entire job from scratch according to `retry` in `.gitlab-ci.yml`.
- **In-script command retry:** retries only a specific operation, such as an HTTP request or service check command.

Example of a command retry with a bounded attempt count and wait interval:

```yaml
wait_for_api:
  stage: test
  script:
    - |
      attempt=1
      max_attempts=4
      while [ "$attempt" -le "$max_attempts" ]; do
        if ./scripts/check-api-readiness.sh; then
          echo "API is ready"
          exit 0
        fi

        if [ "$attempt" -eq "$max_attempts" ]; then
          echo "API not ready after $max_attempts attempts"
          exit 1
        fi

        delay=1
        step=1
        while [ "$step" -lt "$attempt" ]; do
          delay=$((delay * 2))
          step=$((step + 1))
        done
        echo "Attempt $attempt failed; waiting ${delay}s before retrying"
        sleep "$delay"
        attempt=$((attempt + 1))
      done
```

The script tries up to four times, with increasing wait times of 1, 2, and 4 seconds. This approach works well when only a readiness operation needs extra time. The `check-api-readiness.sh` function should return a retryable error code only for temporary unavailability; configuration or authentication errors should be reported separately and fail immediately.

Do not nest multiple retry layers without calculating total executions. If a script retries a request 4 times and GitLab retries the whole job 2 times, a single job can generate up to 12 request calls. Set limits at each layer and calculate the total impact on dependent systems.

## 7. Backoff and time limits

When multiple jobs simultaneously retry an overloaded service, immediate retries can increase load and prolong the outage. Backoff progressively increases the wait time between attempts.

A common strategy:

1. Try the first time.
2. If the error is determined to be transient, wait a short interval.
3. Increase the wait duration after each failure, e.g., 1, 2, 4, 8 seconds.
4. Stop on success or when reaching the attempt count or total time limit.
5. Log the attempt count and failure reason to aid diagnosis.

In environments with many concurrent jobs, add jitter (a small random delay) so jobs do not all send retry requests at the exact same moment. Backoff needs an upper cap so jobs do not drag on excessively.

GitLab's `retry` keyword controls the number of job re-runs and failure types; do not treat it as per-request backoff configuration. If you need to control intervals between requests, implement it in the script or client tool with explicit timeouts and limits.

## 8. Retry and job idempotency

Idempotency is the ability to execute the same operation multiple times without producing unintended side effects in the final state. This is an essential requirement before enabling retry for jobs with side effects.

Examples:

- **Generally safer:** running unit tests, checking formatting, building from the same commit, querying service status.
- **Requires careful verification:** uploading artifacts, creating package versions, sending notifications, creating issues, or provisioning temporary environments.
- **High risk if repeated:** processing payments, creating non-immutable release versions, running unprotected migrations, deleting data, or uncontrolled deployments.

Before retrying a job with side effects, determine:

- Whether the previous run might have completed the operation on the target system even though the Runner reported an error.
- Whether the target system supports an idempotency key or upsert operation.
- Whether state can be verified before executing again.
- Whether a unique version, commit SHA, or request ID can be used to prevent duplicates.
- Whether jobs need to be serialized with `resource_group` to avoid two simultaneous deployments.

Example deployment using `resource_group` to prevent multiple jobs from deploying to the same environment concurrently:

```yaml
deploy_staging:
  stage: deploy
  resource_group: staging
  script:
    - ./scripts/deploy.sh staging "$CI_COMMIT_SHA"
  retry:
    max: 1
    when:
      - runner_system_failure
```

`resource_group` serializes jobs sharing the same resource group; it does not by itself make the deployment operation idempotent. The deploy script still needs to handle the case where the previous run already updated the environment before the Runner lost connectivity and failed to record success.

## 9. Do not use retry to hide flaky tests or deterministic errors

A flaky test is a test that yields inconsistent results across runs with the same source code and nearly identical conditions. Retrying may turn a pipeline green on a subsequent attempt, yet does not fix what caused the test to be unstable.

If a test fails on the first run and passes on the second, treat that as a signal to investigate. Inspect logs, timing, shared data, race conditions, test ordering, and Runner resources. If the project allows retries to reduce temporary disruption, maintain metrics tracking retry rates and a backlog for fixing flaky tests.

Do not enable `retry: 2` on all test jobs and treat a green pipeline as proof of quality. A reliable gate must distinguish stable tests from tests that only succeeded after retrying a failure.

## 10. Comprehensive retry policy example for a pipeline

The example below applies different retry policies for testing, API-calling, and deployment jobs:

```yaml
stages:
  - test
  - verify
  - deploy

unit_tests:
  stage: test
  script:
    - ./scripts/unit-tests.sh
  retry: 0

check_registry:
  stage: verify
  script:
    - ./scripts/check-registry.sh
  retry:
    max: 2
    when:
      - api_failure
      - runner_system_failure

publish_metadata:
  stage: verify
  script:
    - ./scripts/publish-metadata.sh
  retry:
    max: 2
    exit_codes: 75

deploy_staging:
  stage: deploy
  resource_group: staging
  script:
    - ./scripts/deploy.sh staging "$CI_COMMIT_SHA"
  retry:
    max: 1
    when:
      - runner_system_failure
```

Explanation:

1. `unit_tests` does not retry because test failures generally require investigating the source code or tests.
2. `check_registry` retries up to twice when the GitLab API or Runner encounters eligible errors.
3. `publish_metadata` retries when the script returns code `75`, per the script's transient exit code convention.
4. `deploy_staging` retries only on Runner errors and is serialized by resource group. The deploy script must still handle partially deployed states.

The failure types and exit codes in the example must be verified against your GitLab version and actual implementation. Run CI Lint before applying the policy to your main pipeline.

## 11. Monitoring retry effectiveness

Retries are helpful for handling transient errors, yet a high retry rate can indicate infrastructure or job design issues. Monitor:

- Number of retried jobs by failure type.
- Ratio of jobs succeeding on the first attempt vs. after retry.
- Rate of jobs still failing after exhausting all retries.
- Extra pipeline duration added by retries.
- Jobs or Runners frequently encountering `runner_system_failure` or timeouts.
- Flaky test rate and number of tests retried.

If a job frequently requires retries to succeed, investigate the root cause. The Runner may lack resources, a test service may be unstable, timeouts may be too low, a dependency registry may be rate-limiting requests, or the script may handle network errors poorly.

## 12. Common mistakes when configuring retry

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Job still re-runs even though only Runner errors should retry | Using `retry: 2` or `when: always` | Use the `retry` map and list the exact failure types in `when` |
| Job does not retry when script returns an error code | `when` does not include `script_failure`, or exit code is not listed | Verify the failure reason and consider `retry:exit_codes` for specific transient codes |
| Job runs three times despite `retry: 2` | Confusing retry count with total runs | Remember there is one initial run plus up to two retries |
| Pipeline turns green after test fails on first run | Retry masks flaky tests | Track retry rates, preserve logs, and fix instability causes |
| Publish creates duplicate packages or releases | Job has side effects and is not idempotent | Use immutable versions, idempotency keys, and check state before publishing |
| Multiple jobs deploy to the same environment concurrently | Retry does not serialize deployments | Use `resource_group` and an idempotent deploy mechanism |
| Job runs for too long | Nested retries without proper timeout/backoff | Calculate total call counts, limit duration, and add capped backoff |
| CI Lint reports `retry` is invalid | Using a failure reason or `exit_codes` unsupported by the instance version | Check version-specific documentation and YAML syntax |

## 13. Self-check scenarios

**Scenario 1:** A job declares `retry: 2` and fails on the first run. What is the maximum number of times the job will execute?

**Answer:** At most three times: one initial run and two retries.

**Scenario 2:** A build job fails due to `runner_system_failure`, but should not retry on `script_failure`. Which configuration is appropriate?

**Answer:** Use the map form with `max: 2` and `when: [runner_system_failure]`. Do not include `script_failure` if script errors must be addressed immediately.

**Scenario 3:** A script returns code `75` only when the registry temporarily stops responding; code `1` is used for all configuration errors. How should retry be configured?

**Answer:** Use `retry: { max: 2, exit_codes: 75 }` to retry only the designated transient code. Code `1` will not be retried.

**Scenario 4:** A deploy job may have succeeded, yet the Runner lost connection before receiving the result. Why can retrying be dangerous?

**Answer:** The initial run may have already produced side effects in the target environment. Re-running could deploy twice, re-run migrations, or overwrite state. Verify state first, design idempotent operations, and serialize when needed.

**Scenario 5:** A unit test fails due to a wrong assertion on every run. Should it be retried twice?

**Answer:** No. This is a deterministic failure in code or tests; retrying merely repeats the same failure and consumes Runner capacity. Fix the root cause instead of automatically re-running.

## Conclusion

GitLab `retry` re-runs the entire job with a bounded count and selected failure conditions. Use `retry:when` to select infrastructure failure categories, `retry:exit_codes` when scripts distinguish transient error codes, and in-script retries when only a specific operation needs retrying with backoff. Always calculate total attempts, timeouts, and cost; in particular, verify idempotency before retrying publish or deploy jobs. Retries should reduce the impact of transient errors while keeping deterministic failures clearly visible in the pipeline.
