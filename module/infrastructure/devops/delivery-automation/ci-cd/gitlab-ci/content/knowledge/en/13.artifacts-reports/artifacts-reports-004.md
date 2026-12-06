# `artifacts:when` on job success or failure

In module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, learners practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. A job can succeed or fail, yet in both cases the development team may need to retain logs, test reports, or diagnostic files for investigation. GitLab provides `artifacts:when` to choose when a job's file artifacts are uploaded.

This lesson explains the three values `on_success`, `on_failure`, and `always`, how they interact with job outcomes, and how to combine them with `after_script`, report artifacts, and cleanup jobs. After this lesson, learners can:

- Choose the right `artifacts:when` value based on data retention goals.
- Distinguish artifact upload conditions from job execution conditions.
- Save logs or diagnostic files when a job fails.
- Understand why report artifacts are uploaded regardless of job outcome.
- Combine `after_script` with artifacts to collect data after failures.
- Recognize limitations when a job times out or is canceled.
- Manage appropriate artifact retention durations and access permissions.

## 1. Why choose when to upload artifacts?

An artifact is a file or directory created by a job and sent to GitLab after the job finishes. Artifacts can be build packages, logs, test files, coverage reports, or diagnostic data. Normally, GitLab only uploads artifacts declared with `artifacts:paths` when the job succeeds.

The default rule works well for outputs that only make sense when the task completes, such as release packages. However, when a job fails, the team may need logs to find the root cause. Conversely, some files should only be saved on error to avoid creating too many unnecessary artifacts.

`artifacts:when` lets you choose when file artifacts are uploaded:

- `on_success`: upload when the job succeeds; this is the default.
- `on_failure`: upload when the job fails.
- `always`: upload regardless of job outcome, except when the job times out.

For example, official build packages typically use the default `on_success`, while test logs may use `always` so the team has data even when tests fail.

## 2. Three values of `artifacts:when`

| Value | When are artifacts uploaded? | Suitable use case |
| --- | --- | --- |
| `on_success` | Only when the job succeeds. | Build packages, binaries, `dist/` directories, or files only useful when the creation step finishes. |
| `on_failure` | When the job fails. | Error logs, diagnostic dumps, or debug data only needed when errors occur. |
| `always` | When the job succeeds or fails; upload is not guaranteed if the job times out. | Logs and investigation data needed for both passing and failing runs. |

Default declaration example:

```yaml
build:
  stage: package
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Because `when` is omitted, GitLab uses `on_success`. If `npm run build` fails, the `dist/` artifact is not uploaded under this configuration. If the build succeeds, the `dist/` directory is retained for one week.

## 3. Saving logs only when a job fails

For diagnostic logs only needed when a build fails, use `on_failure`:

```yaml
build:
  stage: package
  image: node:22-alpine
  script:
    - mkdir -p diagnostics
    - npm ci
    - npm run build > diagnostics/build.log 2>&1
  artifacts:
    when: on_failure
    paths:
      - diagnostics/build.log
    expire_in: 7 days
```

If the build command returns a non-zero exit code, the job fails and GitLab uploads `diagnostics/build.log`. If the job succeeds, the log file is not uploaded under the `on_failure` configuration.

Note: the file must be created before the job ends. If the job fails during `npm ci`, before the build command creates `build.log`, GitLab cannot upload a file that does not exist yet. If logs from multiple steps are needed, redirect each step's output to its own file or use an orchestrating script that creates the log from the start.

`on_failure` is useful when logs are large or only valuable on failure. However, if the team wants to compare logs between passing and failing runs, consider `always`.

## 4. Saving logs on both passing and failing runs

Set `when: always` when the team needs to retain logs for every run:

```yaml
unit_test:
  stage: test
  image: node:22-alpine
  script:
    - mkdir -p reports
    - npm ci
    - npm test > reports/test.log 2>&1
  artifacts:
    when: always
    paths:
      - reports/test.log
    expire_in: 1 week
```

If the tests fail, the job still gets a failed status, but GitLab attempts to upload `reports/test.log`. If the tests pass, the log is also uploaded for comparison and auditing. `artifacts:when: always` only changes the artifact upload condition; it does not make `npm test` continue running after an error and does not turn a failed job into a successful one.

Do not use `always` mechanically for every directory. Logs may contain internal paths, user information, command lines, or sensitive data. Select `paths` accurately, set an appropriate retention period, and restrict artifact access permissions.

## 5. Distinguishing `artifacts:when` from `artifacts:reports`

`artifacts:paths` saves files for download or passing to other jobs. `artifacts:reports` declares report formats for GitLab to parse and display results, such as JUnit test reports, coverage, code quality, or security reports.

Artifacts declared with `artifacts:reports` are uploaded regardless of whether the job succeeds or fails. `artifacts:when` does not alter this behavior. If you need to browse or download the report file directly as a regular file, add its path to `artifacts:paths`.

When declaring the same file in both `reports` and `paths`, GitLab stores the report artifact and the regular file artifact separately; the data may be stored twice. Only add `paths` when users genuinely need to browse or download the report file as a regular file.

Example test job producing both a JUnit report and a log:

```yaml
unit_test:
  stage: test
  image: node:22-alpine
  script:
    - mkdir -p reports
    - npm ci
    - ./scripts/run-tests.sh --junit reports/junit.xml > reports/test.log 2>&1
  artifacts:
    when: always
    expire_in: 1 week
    paths:
      - reports/test.log
      - reports/junit.xml
    reports:
      junit: reports/junit.xml
```

In this example:

- `reports:junit` sends the test report to GitLab to display results.
- `paths` allows users to browse or download the log and XML file as regular artifacts.
- `when: always` ensures files in `paths` are uploaded whether the job passes or fails, provided the job finishes in an upload-capable state.
- The JUnit report is uploaded regardless of job outcome per the dedicated behavior of `artifacts:reports`.

A report can only be parsed if the file is actually created and in a valid format. If the test runner stops before writing the XML, GitLab cannot display test results even with the report configuration present.

For certain security reports, distinguish between uploading the file and GitLab ingesting the findings. An artifact may be uploaded when a job fails, but some finding types are only ingested when the report-producing job succeeds. Therefore, seeing a report file does not automatically mean all findings have been ingested into the security dashboard.

## 6. Distinguishing `artifacts:when` from job-level `when`

The two configurations have similar names but control two different things:

| Setting | What does it control? | Example |
| --- | --- | --- |
| `artifacts:when` | Condition for uploading artifacts produced by the job. | Upload logs when the job fails. |
| Job-level `when` | Condition for running the job in the pipeline. | Run a cleanup job when an earlier stage fails. |

Example of `when: on_failure` at the job level:

```yaml
stages:
  - test
  - cleanup

unit_test:
  stage: test
  script:
    - npm test

cleanup_after_failure:
  stage: cleanup
  when: on_failure
  script:
    - ./scripts/cleanup-test-environment.sh
```

`cleanup_after_failure` is a separate job. GitLab runs this job when a job in an earlier stage fails according to pipeline evaluation rules. That setting does not determine whether `unit_test` artifacts are uploaded.

Conversely, setting `artifacts:when: on_failure` inside `unit_test` runs the job under normal conditions; only the artifact upload changes according to that job's outcome.

When evaluating a downstream job's `when: on_failure`, remember that an upstream job with `allow_failure: true` is considered successful for pipeline flow. Therefore, a downstream job with `when: on_failure` may not run when the earlier job fails only as an allowed failure.

## 7. Collecting data with `after_script`

`after_script` runs after `script` and before the artifact upload operation. Thus, it can create or update files listed in `artifacts:paths`, even when commands in `script` have failed.

```yaml
integration_test:
  stage: test
  script:
    - mkdir -p diagnostics
    - ./scripts/run-integration-tests.sh
  after_script:
    - echo "Job status: $CI_JOB_STATUS" > diagnostics/job-status.txt
    - ./scripts/collect-test-diagnostics.sh diagnostics/ || true
  artifacts:
    when: always
    paths:
      - diagnostics/
    expire_in: 7 days
```

In this example, if tests fail, `after_script` can still collect status and diagnostic data. GitLab uploads the `diagnostics/` directory after `after_script` finishes.

Key points to remember:

- `after_script` runs in a separate shell context; shell variables created in `script` do not persist automatically in `after_script`.
- Files created or modified in `after_script` can still be included in artifacts because this step runs before upload.
- Errors in `after_script` do not alter the exit code of the `script` section; if `script` succeeded, an `after_script` error does not make the job fail.
- Timed-out jobs typically do not run `after_script` by default. You can configure separate timeouts for `script` and `after_script` to reserve time for collection, but total duration must stay within the job limit.

Do not place the sole critical cleanup operation inside `after_script` if execution must be guaranteed even when the runner disconnects or the job times out. For shared resources or temporary environments, consider a dedicated cleanup job and an expiration mechanism on the target system.

## 8. Limitations when a job times out or is canceled

`artifacts:when: always` means uploading artifacts regardless of job outcome, but GitLab cannot guarantee uploads if a job times out. When a runner stops abruptly, a machine loses power, a process is killed, or the connection drops before the upload step, files may not be sent to GitLab.

When diagnostic data is needed for timeout scenarios:

- Set the job timeout long enough for the script and collection step to finish.
- If using `after_script`, configure dedicated durations for script and after_script according to the GitLab/Runner documentation in use.
- Write logs periodically to files instead of buffering them only in memory until the end of the job.
- For long-running systems, send logs to an external logging system whose storage is independent of the job lifecycle.
- Design cleanup in the target environment with a TTL or auto-expiration mechanism in case the cleanup job fails to run.

Job cancellation and timeouts are operational situations different from normal command errors. When a job is canceled, the runner may still be able to execute `after_script` if the job had already started and cancellation allows completion, but artifact upload should not be treated as guaranteed. Inspect the job status and runner logs when investigating these cases.

## 9. Artifact retention duration and access permissions

Artifacts can contain source code, logs, test data, or environment details. Choosing `when` should go hand in hand with retention policies:

```yaml
diagnostics:
  stage: test
  script:
    - ./scripts/check-system.sh > diagnostics.log 2>&1
  artifacts:
    when: on_failure
    paths:
      - diagnostics.log
    expire_in: 3 days
```

`expire_in` sets the retention duration after the artifact is uploaded. If artifacts need to exist longer than the pipeline, pick an appropriate duration or store release packages in a package/container registry. Job artifacts should not be used as long-term storage for release binaries.

Control who can download artifacts by configuring artifact access permissions suited to your GitLab version and project policy. In particular, artifacts generated from untrusted merge request pipelines should not contain secrets or internal data. Marking a CI/CD variable as `masked` does not automatically protect its value if a script intentionally writes it into an artifact file.

## 10. Comprehensive example: saving logs on failure and cleaning up the environment

The following pipeline runs tests, saves logs whether passing or failing, and performs cleanup in a separate job:

```yaml
stages:
  - test
  - cleanup

integration_test:
  stage: test
  image: node:22-alpine
  script:
    - mkdir -p reports
    - npm ci
    - ./scripts/integration-test.sh > reports/integration.log 2>&1
  after_script:
    - echo "Final status: $CI_JOB_STATUS" > reports/job-status.txt
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 7 days

cleanup_test_environment:
  stage: cleanup
  when: always
  script:
    - ./scripts/cleanup-test-environment.sh
```

Execution flow:

1. `integration_test` creates the report directory and runs tests.
2. If tests fail, the job is marked failed, but `after_script` still gets a chance to record the status.
3. `artifacts:when: always` requests uploading the reports directory whether the job passes or fails, provided the job does not time out and the runner can reach the upload step.
4. `cleanup_test_environment` is a separate job with `when: always`, so it runs regardless of the test stage job outcome per pipeline rules.

The cleanup job needs permissions and a mechanism to accurately identify resources belonging to the current pipeline. If cleanup fails or the runner is lost, the target environment should have a TTL so temporary resources do not persist indefinitely.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Job fails without log artifacts | `when` is still `on_success`, or the file was not created. | Use `on_failure`/`always` as appropriate and verify the file exists before the job finishes. |
| Job succeeds without artifacts | `on_failure` is set. | Switch to `on_success` or `always` if passing runs also need to be saved. |
| Timed-out job has no artifacts | Upload did not complete due to timeout. | Adjust timeout, collect logs periodically, or ship logs to an external system. |
| JUnit report still uploaded on job failure | This is the default behavior of `artifacts:reports`. | Inspect the report file and job status; `artifacts:when` does not control report artifacts. |
| File created by `after_script` is missing | Wrong artifact path or `after_script` did not execute. | Check working directory, `paths`, logs, and timeout/cancel state. |
| Cleanup job does not run | Job-level `when` is overridden by `rules`, stage, or other conditions. | Check the final job configuration and `rules` conditions. |
| Artifact contains data that should not be shared | `paths` is too broad or logs print secrets. | Narrow paths, mask/redact sensitive data, and restrict download permissions. |
| Artifacts consume excessive storage | Using `always` for large files or overly long retention. | Save only necessary files, set `expire_in`, and use a registry for release packages. |

When investigating, check in order: what status the job ended with; what `artifacts:when` is set to; whether the file was created; whether the path matches `paths`; whether `after_script` ran; and whether the runner had enough time to finish the upload.

## 12. Principles for choosing `artifacts:when`

- Use the default `on_success` for build packages that are only valid when the job succeeds.
- Use `on_failure` for logs or diagnostic data only needed when the job fails.
- Use `always` when files must be saved for both passing and failing runs, while accepting timeout limitations.
- Remember that `artifacts:reports` are uploaded regardless of job outcome; `artifacts:when` does not change this behavior.
- Distinguish `artifacts:when` from job-level `when`: one controls uploads, the other controls job scheduling.
- Use `after_script` to collect files before the upload step; do not treat it as guaranteed when a job times out or the runner stops abruptly.
- Set `expire_in`, restrict `paths`, and configure artifact access permissions appropriate to the data.
- Do not put secrets into logs, reports, or artifacts.

`artifacts:when` helps teams proactively retain the right data according to execution outcomes. When understanding the differences among regular artifacts, report artifacts, `after_script`, and job execution conditions, developers can preserve sufficient evidence to investigate failures while controlling CI/CD data storage and access permissions.

## References

- [GitLab CI/CD YAML syntax reference — `artifacts:when`](https://docs.gitlab.com/ci/yaml/)
- [GitLab job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/)
- [GitLab unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
