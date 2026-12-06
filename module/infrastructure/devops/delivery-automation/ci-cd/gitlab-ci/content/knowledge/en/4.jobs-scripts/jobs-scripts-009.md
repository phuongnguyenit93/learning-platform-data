# Handling Cleanup When a Script Fails or a Job Is Canceled

This lesson belongs to the **Jobs and Scripts** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides you through designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

A CI job may create temporary resources such as containers, Kubernetes namespaces, test databases, build directories, or review environments. If a test command fails or a user cancels the job, these resources can persist, incurring costs, occupying resource names, or affecting subsequent runs. This lesson explains how to design cleanup steps that run after failures, how to handle job cancellations, and what limits to account for when a Runner stops abruptly.

## 1. Why Design Cleanup?

Imagine an integration test job that creates namespace `ci-4821`, deploys a test application into it, and runs tests. If tests fail, the Runner marks the job as failed. Subsequent commands in `script` may not execute, leaving the namespace and its resources on the cluster.

Incomplete cleanup can lead to:

- Temporary resources continuing to consume CPU, memory, storage, or cloud budget.
- Stale databases, containers, or namespaces causing new runs to use incorrect state.
- Secrets, temporary files, or test data persisting longer than necessary.
- Difficulty distinguishing active resources from orphaned ones.

A good strategy identifies which resources are created, who owns them, which commands delete them, and how to handle deletion failures. Associate resources with unique pipeline or job identifiers, such as `CI_PIPELINE_ID` and `CI_JOB_ID`, to avoid deleting another run's resources by mistake.

## 2. Using `after_script` for Cleanup After the Main Section Finishes

`after_script` is a list of commands that execute after `script`. It is suited for post-processing tasks such as collecting logs, deleting temporary directories, stopping test containers, or deleting a namespace created by the job. GitLab executes `after_script` after `script` finishes, even when the main section fails during normal execution.

Simple example:

```yaml
integration_test:
  stage: test
  script:
    - ./scripts/start-test-environment.sh
    - ./scripts/run-integration-tests.sh
  after_script:
    - ./scripts/stop-test-environment.sh
```

If `run-integration-tests.sh` returns a non-zero exit code, the job is marked failed. The Runner still runs `after_script` to invoke the test-environment teardown command, provided the job reaches post-processing and the Runner remains operational.

`after_script` has several important characteristics:

- It runs in a separate shell context. Shell variables created or `export`ed in `script`, shell functions, aliases, and current directory changes are not retained.
- It still operates on the job's workspace. Thus, you can write needed information to a file in `script` and read that file in `after_script`.
- It runs before the artifact and cache upload step. Reports generated in `after_script` can be saved if their paths are declared in `artifacts:paths`.
- Failures in `after_script` do not change the exit code of `script` and do not automatically transition a job to `failed`. It is a best-effort post-processing step, not the place for checks that decide release outcomes.

### Passing Cleanup Details via a File

Because `after_script` uses a separate shell context, the following snippet does not work as many newcomers expect:

```yaml
script:
  - TEST_NAMESPACE="ci-${CI_JOB_ID}"
  - kubectl create namespace "$TEST_NAMESPACE"
after_script:
  - kubectl delete namespace "$TEST_NAMESPACE"
```

The `TEST_NAMESPACE` variable is assigned in the `script` shell, so it is unavailable in the `after_script` shell. You can pass the information via a file in the workspace:

```yaml
integration_test:
  script:
    - mkdir -p .ci
    - printf 'ci-%s\n' "$CI_JOB_ID" > .ci/test-namespace
    - kubectl create namespace "ci-${CI_JOB_ID}"
    - kubectl apply -n "ci-${CI_JOB_ID}" -f deploy/test/
    - ./scripts/run-integration-tests.sh
  after_script:
    - |
      if [ -f .ci/test-namespace ]; then
        test_namespace="$(cat .ci/test-namespace)"
        echo "Cleaning up namespace ${test_namespace}"
        kubectl delete namespace "$test_namespace" --ignore-not-found=true --wait=true --timeout=60s
      fi
```

The job writes the namespace name to `.ci/test-namespace` before creating the resource. If namespace creation or tests fail, `after_script` can still read the file and attempt to delete the job's namespace. `--ignore-not-found=true` allows the delete command to rerun safely if the resource no longer exists. The job's image must have `kubectl`, cluster credentials, and permissions scoped strictly to resources managed by the job.

In real systems, verify that delete commands are safe and repeatable. Do not read resource names from untrusted content and pass them directly to delete commands; validate format and naming constraints tied to the project/job before executing.

## 3. Handling User-Initiated Job Cancellations

Job cancellation differs from a command in `script` returning an error. When a user clicks Cancel or calls the job cancellation API, GitLab instructs the Runner to stop the work. Post-processing behavior also depends on the GitLab version and when the job is canceled.

Starting in GitLab 17.0, `after_script` runs when a job is canceled while the `script` section is executing. This provides an opportunity to reclaim temporary resources after a user explicitly cancels a job. You can check the status in `after_script` using the predefined variable `CI_JOB_STATUS`:

```yaml
integration_test:
  script:
    - ./scripts/create-test-environment.sh
    - ./scripts/run-long-tests.sh
  after_script:
    - |
      echo "Job ended with status: ${CI_JOB_STATUS}"
      ./scripts/cleanup-test-environment.sh
```

When a job is canceled while `script` is running, `CI_JOB_STATUS` can report `canceled` during post-processing. If the job ended due to an error, the corresponding status is `failed`; if it completed normally, the status is `success`. Use this variable when choosing how to log or collect data based on outcome, while keeping resource reclamation commands safe across all statuses.

Do not treat `after_script` as an absolute guarantee that cleanup will always run. If a job is canceled before the Runner starts executing it, there is no job process to run hooks. If the Runner host is lost, the process is forcibly killed, or the execution environment is destroyed, post-processing commands may also fail to run to completion. On GitLab versions prior to 17.0, do not rely on `after_script` to handle jobs canceled while `script` is running.

## 4. Distinguishing Script Failures, Job Cancellations, and Timeouts

| Scenario | What Happens? | Appropriate Handling |
| --- | --- | --- |
| A command in `script` fails | Main section exits with an error; job usually transitions to `failed` | Put cleanup in `after_script`; use `trap` if immediate cleanup on shell exit is needed |
| User cancels a running job | Runner stops execution; GitLab 17.0+ runs `after_script` when canceled during `script` | Use `after_script` to attempt resource reclamation; check `CI_JOB_STATUS`; have an independent expiration mechanism |
| Job is canceled before Runner starts | No job process executes scripts | Do not rely on in-job hooks; use TTLs or external sweepers |
| Job hits timeout | Runner may run out of time before post-processing finishes | Reserve separate time for `after_script` using appropriate timeouts; use TTLs for remote resources |
| Runner or execution host is abruptly lost | No guarantee cleanup commands will run | Use leases/TTLs, independent scheduled reclamation, or a resource lifecycle controller |

### Reserving Time for Post-Processing

If the job's entire allotted duration expires, the Runner may have no time left to execute `after_script`. GitLab Runner supports setting separate limits for the script and after-script sections via `RUNNER_SCRIPT_TIMEOUT` and `RUNNER_AFTER_SCRIPT_TIMEOUT` (these timeout variables are supported starting in GitLab Runner 16.4). The overall job timeout must be large enough to accommodate both the main run and the post-processing window.

Example:

```yaml
integration_test:
  timeout: 50m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 40m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 5m
  script:
    - ./scripts/create-test-environment.sh
    - ./scripts/run-integration-tests.sh
  after_script:
    - ./scripts/cleanup-test-environment.sh
```

In this example, the job has a 50-minute total timeout; the `script` section is capped at 40 minutes, reserving up to 5 minutes for `after_script`. These numbers must align with the Runner's maximum timeout, project-level timeouts, and actual cleanup duration. Timeout configuration does not replace independent reclamation mechanisms if a Runner is lost.

## 5. Using `trap` for Immediate Cleanup on Shell Exit

In some cases, cleanup is needed immediately within the same shell context, especially when cleanup logic depends on variables or functions created in `script`. You can register a shell trap to invoke a function when the shell exits:

```yaml
integration_test:
  script:
    - |
      test_container="ci-${CI_JOB_ID}"

      cleanup() {
        echo "Stopping container ${test_container}"
        docker rm -f "$test_container" >/dev/null 2>&1 || true
      }

      trap cleanup EXIT

      docker run -d --name "$test_container" my-test-image:stable
      ./scripts/run-integration-tests.sh "$test_container"
```

`trap cleanup EXIT` invokes the function upon normal shell exit, including when a command causes the shell to exit with an error under the Runner's execution mode. Because the function runs in the same shell, it can access `test_container`. You can combine `trap` with `after_script`: `trap` handles normal shell exits, while `after_script` provides an additional post-processing layer running in a separate shell.

Traps do not protect against every scenario. If the process is forcibly killed, the Runner host loses power, or the container executor is destroyed, the shell has no opportunity to run traps. Delete commands should also include timeouts and tolerate resources already having been deleted. Never allow cleanup to hang indefinitely because it can consume the remaining job time.

## 6. Using a Cleanup Job and Expiration Mechanisms as an Extra Layer

For resources requiring dedicated tracking, you can create a cleanup job in a final stage and use `when: always` so it is still scheduled after an earlier job fails:

```yaml
stages:
  - test
  - cleanup

integration_test:
  stage: test
  script:
    - ./scripts/create-test-environment.sh
    - ./scripts/run-integration-tests.sh

cleanup_test_environment:
  stage: cleanup
  when: always
  script:
    - ./scripts/cleanup-test-environment.sh
```

A cleanup job displays resource reclamation results separately and makes permission scoping for cleanup actions easier. `when: always` allows the job to run even if a job in an earlier stage failed, though it does not guarantee the job will run if the entire pipeline is canceled, no Runner is available, or the cleanup job itself cannot be scheduled. If the cleanup job needs resource names created by the earlier job, pass them via a dotenv report artifact or artifact file and declare appropriate dependencies.

For cloud resources or temporary test environments, set an expiration deadline at creation time. Examples include a namespace labeled `expires-at`, a test database with a TTL, or a resource group managed by a periodic controller. Expiration mechanisms are a critical safeguard when jobs are killed, Runners disconnect, or cleanup fails.

## 7. Saving Diagnostic Evidence When a Job Fails

Cleaning up resources and saving failure evidence are two separate goals. Collect logs or reports before deleting the test environment. You can generate reports in `after_script` and declare artifacts with `when: always`:

```yaml
integration_test:
  script:
    - ./scripts/run-integration-tests.sh
  after_script:
    - mkdir -p reports
    - ./scripts/collect-test-diagnostics.sh > reports/diagnostics.txt || true
    - ./scripts/cleanup-test-environment.sh
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 7 days
```

`when: always` helps save artifacts even when `script` fails, provided the Runner reaches the upload step and upload conditions are met. Artifacts can hold sanitized logs, test reports, or diagnostic information. Never store tokens, private keys, passwords, personal data, or secret contents in artifacts. When a job is canceled or times out, uploads may still not complete; do not rely on artifacts as the sole backup for critical data.

## 8. Principles for Safe Cleanup Design

- **Idempotent:** running cleanup multiple times yields safe results. Deleting an already-absent resource must not break system state.
- **Narrow scope:** delete only resources whose identifiers belong to the current project, pipeline, or job. Avoid wildcards or broad deletions.
- **Bounded by timeout:** limit how long delete commands wait and log if the operation does not complete.
- **Independent of shell state:** use files, dotenv artifacts, or properly scoped CI variables to share details between jobs and hooks.
- **No secret exposure:** do not print credentials, do not store secrets in artifacts, and revoke temporary credentials after use.
- **Fallback mechanism:** attach TTLs or use external sweepers for resources that outlive the Runner lifecycle.
- **Observable:** record which resources were created, whether cleanup was attempted, and the final result so the team can investigate.

## 9. Self-Check Scenarios

**Scenario 1:** A test job fails on the second command in `script`. Does `after_script` get a chance to run?

**Answer:** Yes. When the Runner executes a job normally and `script` terminates with an error, GitLab still runs `after_script` before uploading artifacts/cache. This is the right place to attempt cleanup and log collection.

**Scenario 2:** `script` sets `TEMP_DB=ci-123` and then `after_script` runs a command to delete `$TEMP_DB`. Why might the command fail to delete the right database?

**Answer:** `after_script` runs in a separate shell context, so shell variables assigned in `script` are not retained. Save the database name to a file in the workspace, use available CI variables, or pass data via an appropriate artifact.

**Scenario 3:** A user cancels a running job on GitLab 17.0 or later. Can you rely on `after_script` to try deleting resources?

**Answer:** Yes. GitLab 17.0+ runs `after_script` when a job is canceled while `script` is running. However, this remains best-effort; abrupt Runner loss or cancellation before the job starts can prevent the hook from running.

**Scenario 4:** A cleanup command in `after_script` fails, but the preceding `script` succeeded. Does the job automatically transition to `failed`?

**Answer:** No. Errors in `after_script` do not change the exit code of `script`. If cleanup success must determine whether the pipeline passes or fails, move that operation into a dedicated job whose status is tracked, alongside an independent reclamation mechanism.

**Scenario 5:** A job hits its timeout before `after_script` has enough time to delete a temporary environment. What protective layers should be added?

**Answer:** Reserve post-processing time using `RUNNER_SCRIPT_TIMEOUT` and `RUNNER_AFTER_SCRIPT_TIMEOUT`, and set a TTL or independent cleanup schedule on remote resources so reclamation does not depend entirely on the Runner.

## Conclusion

`after_script` is a good starting point for cleanup after script failures and, starting in GitLab 17.0, after jobs are canceled while `script` is running. Its separate shell context requires passing needed details via files or appropriately scoped variables. Combining `trap`, cleanup jobs, diagnostic artifacts, and TTLs makes workflows more fault-tolerant. Because no hook is guaranteed to run if a Runner is lost or a process is forcibly killed, temporary resources should carry clear identifiers, use safe deletion commands, and have independent expiration mechanisms.
