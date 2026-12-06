# Project, runner, and per-job timeouts

A GitLab CI/CD pipeline can include a test job taking a few minutes, a build job lasting hours, and a deployment job needing its own time window. If every job shares the same limit, a short job can tie up a runner for too long when it fails, while a long job may be stopped before finishing. GitLab lets you set timeouts at multiple levels to balance execution time, runner resources, and the requirements of each job.

This lesson belongs to the **Status and Controls** chapter of the **Hands-on GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. You will configure default project timeouts, runner maximum limits, and per-job timeouts; understand how these limits interact; reserve time for `after_script`, artifacts, and cache; and diagnose jobs that time out, stay pending too long, or produce no log output.

## 1. What is a timeout and why are multiple levels needed?

A timeout is the time limit GitLab allows a job to continue executing. When a job exceeds its effective limit, GitLab marks the job as failed and stops execution via the timeout mechanism.

A pipeline can contain tasks with very different durations:

- Linting and formatting checks usually finish quickly.
- Unit tests may run longer when the test suite is large.
- Image builds, compilation, or integration tests can require significant time.
- Deployments or migrations need a limit long enough to finish, yet still must have a cutoff if the system hangs.

GitLab provides three primary timeout levels:

| Level | Configuration | Role |
|---|---|---|
| Project | Settings → CI/CD → General pipelines → Timeout | Default value for jobs in the project |
| Runner | Maximum job timeout | Ceiling duration the runner accepts for a job |
| Job | `timeout` in `.gitlab-ci.yml` | Overrides the project timeout for a specific job |

In addition to those three levels, GitLab Runner can separately limit the execution time of `script`, `after_script`, executor preparation, or fetching source code. These per-phase limits control individual parts of job execution; they do not increase the overall timeout ceiling.

## 2. Project timeout

The project timeout is the default value applied to jobs if a job does not declare its own timeout. A user with the Owner role on the project can configure it at:

1. Open the project in GitLab.
2. Select **Settings → CI/CD**.
3. Expand **General pipelines**.
4. Locate the **Timeout** field.
5. Enter the number of minutes or a human-readable duration, then save changes.

According to current GitLab documentation, the default value is **60 minutes**. The project timeout must be **10 minutes or more** and less than **one month**. Jobs exceeding this duration are marked failed.

For example, suppose a project sets the timeout to 45 minutes:

```text
Project timeout = 45 minutes
```

If the `lint`, `unit_tests`, and `package` jobs do not declare a timeout, each uses 45 minutes as its default limit. The `integration_tests` job can declare its own timeout to be allowed to run longer.

```yaml
stages:
  - verify
  - test
  - package

lint:
  stage: verify
  image: node:22-alpine
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm test

integration_tests:
  stage: test
  image: node:22-alpine
  timeout: 90 minutes
  script:
    - npm ci
    - npm run test:integration
```

In the example, `lint` and `unit_tests` use the 45-minute project timeout. `integration_tests` requests 90 minutes per job configuration, provided the selected runner permits that duration.

The project timeout is the project default, not a hard maximum imposed on every job. A job's `timeout` keyword can override the project value. The runner's maximum ceiling still applies.

## 3. Runner maximum job timeout

A runner can be configured with a maximum limit so that projects cannot use the runner for jobs exceeding the runner's policy. GitLab calls this limit **Maximum job timeout**.

Examples:

| Runner maximum job timeout | Project timeout | Allowed job execution time |
|---:|---:|---:|
| 24 hours | 2 hours | 2 hours |
| Not configured | 2 hours | 2 hours |
| 30 minutes | 2 hours | 30 minutes |

If the runner has a maximum timeout lower than the job's effective timeout, the runner timeout applies. A job cannot run longer than the ceiling accepted by the runner.

### Configuring maximum job timeout

The configuration location depends on the runner type:

| Runner type | Configuration path | Required permission |
|---|---|---|
| Instance runner on Self-Managed | Admin → CI/CD → Runners → Edit runner | Administrator |
| Group runner | Group → Build → Runners → Edit runner | Group Owner |
| Project runner | Project → Settings → CI/CD → Runners → Edit runner | Project Owner |

The **Maximum job timeout** field accepts values in seconds with a minimum of 600 seconds (10 minutes). For a project runner, if no maximum timeout is set, the project timeout is used.

This runner property can also be updated via the Runners API using the `maximum_timeout` field of the `PUT /runners/:id` endpoint. The value is passed in seconds:

```bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ADMIN_TOKEN" \
  --url "https://gitlab.example.com/api/v4/runners/123" \
  --form "maximum_timeout=10800"
```

The example sets `maximum_timeout=10800`, equivalent to 3 hours. The token in the example is an environment variable; never hardcode real tokens directly into scripts or repositories.

`maximum_timeout` is a runner property managed via the GitLab UI/API. Do not confuse it with per-phase timeout options in GitLab Runner's `config.toml` file.

With GitLab.com hosted instance runners, users cannot override the maximum timeout of GitLab-hosted runners; use project-defined timeouts within the limits provided by the service. With GitLab Self-Managed, administrators can manage limits on instance runners.

## 4. Per-job timeout

The `timeout` keyword lets you set a dedicated duration for a job in `.gitlab-ci.yml`. Values can be written in natural language or shorthand:

```yaml
compile:
  stage: build
  timeout: 2 hours
  script:
    - ./gradlew assemble

unit_tests:
  stage: test
  timeout: 35 minutes
  script:
    - ./gradlew test

publish:
  stage: deploy
  timeout: 20 minutes
  script:
    - ./scripts/publish.sh
```

The following formats are equivalent:

| Syntax | Duration |
|---|---:|
| `3600 seconds` | 1 hour |
| `60 minutes` | 1 hour |
| `one hour` | 1 hour |
| `2 hours 30 minutes` | 2 hours 30 minutes |
| `2h 30m` | 2 hours 30 minutes |

Choose durations based on the characteristics of the work:

- Lint jobs should have a short limit since normal runtime is very low.
- Unit tests should be based on suite duration and run-to-run variance.
- Builds or integration tests may require longer timeouts.
- Deployments and migrations need clear limits so jobs do not hang indefinitely.

Do not set very long timeouts on every job just to avoid timeout errors. A hung job can hold a runner slot, consume CPU/memory, and delay other pipelines. Measure actual runtimes, identify causes of slowness, and set a reasonable buffer.

## 5. How do the three timeout levels interact?

Think of the project timeout as the default, the job timeout as an override, and the runner maximum timeout as the ceiling applied to the job.

The effective duration can be modeled as:

\[
T_{\text{effective}} =
\min(T_{\text{job-or-project}}, T_{\text{runner-max}})
\]

Where:

- `T_job-or-project` is the job's timeout if declared; otherwise, the project timeout is used.
- `T_runner-max` is the runner's maximum job timeout if configured.
- If the runner does not set a separate maximum timeout, the runner limit does not reduce the project/job timeout.

Examples:

| Project timeout | Job timeout | Runner maximum | Result |
|---:|---:|---:|---:|
| 60 minutes | Not declared | 120 minutes | 60 minutes |
| 60 minutes | 90 minutes | 120 minutes | 90 minutes |
| 60 minutes | 90 minutes | 45 minutes | 45 minutes |
| 60 minutes | 30 minutes | 45 minutes | 30 minutes |
| 2 hours | 3 hours | Not configured | 3 hours |

The third example shows a job requesting 90 minutes while the runner permits at most 45 minutes. The job is capped at 45 minutes. The last example shows that a job can set a longer duration than the project timeout if the runner does not have a lower ceiling.

```mermaid
flowchart TD
    A[Job is created] --> B{Does job declare timeout?}
    B -- Yes --> C[Use job timeout]
    B -- No --> D[Use project timeout]
    C --> E{Does runner have maximum timeout?}
    D --> E
    E -- No --> F[Apply job/project timeout]
    E -- Yes --> G{Is runner maximum lower?}
    G -- Yes --> H[Apply runner maximum]
    G -- No --> F
    F --> I[Execute job until finished or timed out]
    H --> I
```

Before increasing a job's timeout, check which runners can be assigned to the job. If multiple runners can pick up the job, ensure those runners have compatible maximum timeout policies. A valid job configuration may still not run for the full requested duration if the selected runner has a lower ceiling.

## 6. Script and after_script timeouts

A job's overall timeout can be partitioned to limit the main command runtime while still reserving time for cleanup, report generation, or artifact uploads.

GitLab Runner supports two variables:

- `RUNNER_SCRIPT_TIMEOUT`: limits execution time for the `script` section.
- `RUNNER_AFTER_SCRIPT_TIMEOUT`: limits execution time for the `after_script` section; defaults to 5 minutes.

Both variables use Go duration format, such as `40s`, `1h20m`, or `2h`. Their values must be smaller than the job's overall timeout. For `after_script` to complete, the combined duration of `script` and `after_script` must not exceed the job timeout.

Example job with a total limit of one hour:

```yaml
build_with_cleanup:
  stage: build
  image: alpine:3.21
  timeout: 1h
  variables:
    RUNNER_SCRIPT_TIMEOUT: 50m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 5m
  script:
    - ./scripts/build.sh
  after_script:
    - ./scripts/collect-diagnostics.sh
    - ./scripts/cleanup.sh
  artifacts:
    when: on_failure
    paths:
      - build/logs/
      - diagnostics/
    expire_in: 1 week
```

In the example:

1. The `script` section is allowed to run for at most 50 minutes.
2. If `script` hits the 50-minute limit, it is stopped and the job is considered failed.
3. `after_script` has up to 5 minutes to collect information and clean up.
4. The remaining time in the job timeout is reserved for final steps such as uploading cache and artifacts.

Duration settings must leave enough time for uploads. If `RUNNER_SCRIPT_TIMEOUT` plus `RUNNER_AFTER_SCRIPT_TIMEOUT` equals the exact job timeout, no buffer remains for final steps. Leave a reasonable margin for artifacts/cache, especially when report files are large or connectivity to GitLab is unstable.

If the job exhausts its entire timeout before `after_script` starts, `after_script` does not run by default. Therefore, capping the script earlier than the overall timeout is a useful way to ensure cleanup gets a chance to execute.

## 7. Runner preparation phase timeouts

A job does more than run scripts. The Runner must also prepare the environment and fetch source code before running your commands.

In recent GitLab Runner versions, administrators can set separate limits for two phases:

| Setting in `config.toml` | Phase | Introduced in |
|---|---|---|
| `prepare_timeout` | Initializing executor and setting up shell environment | GitLab Runner 19.0 |
| `get_sources_timeout` | Cloning/fetching repository and submodules | GitLab Runner 19.1 |

Example:

```toml
[[runners]]
  name = "ci-runner"
  executor = "docker"
  prepare_timeout = "5m"
  get_sources_timeout = "10m"
```

`prepare_timeout` is useful when creating containers, pods, or execution environments tends to hang. `get_sources_timeout` is useful when cloning/fetching is slow due to network issues, large repositories, or unresponsive submodules.

If these values are unset, set to 0, or greater than the job timeout, the Runner uses the job timeout as the limit for the corresponding phase. Per-phase timeouts do not add on top of the overall timeout; they only cause a phase to fail earlier when exceeded.

These are GitLab Runner settings managed by administrators. `.gitlab-ci.yml` authors cannot change `prepare_timeout` or `get_sources_timeout` via the job-level `timeout` keyword.

## 8. Pending timeouts and jobs with no log output

Not every job timeout occurs while running a script. Two situations should be distinguished:

**Job pending too long:** The job has been created but not yet picked up by a runner. GitLab may drop a pending job after 24 hours of inactivity. Common causes are offline runners, no runner matching the tags, paused runners, or exhausted runner capacity.

**Running job with no log output:** Under current GitLab configuration, a job producing no output for one hour may be dropped regardless of its overall timeout. A long-running command that logs nothing can hit this limit even when the project timeout is set to many hours.

When a task needs to run for a long time, have the script emit meaningful progress, such as the current processing stage, items completed, or polling status from an external system. Avoid printing sensitive data or generating meaningless log spam just to keep the job alive.

These two limits do not replace the project timeout, runner maximum timeout, or job timeout. They handle abandoned queues and jobs with no observable activity.

## 9. Example timeout design for a complete pipeline

Suppose a project has a pipeline with lint, test, image build, and deploy. The project timeout is set to 60 minutes; the build runner has a 3-hour maximum timeout; the deploy runner has a 45-minute maximum timeout.

```yaml
stages:
  - verify
  - test
  - package
  - deploy

lint:
  stage: verify
  image: node:22-alpine
  timeout: 10m
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: test
  image: node:22-alpine
  timeout: 40m
  script:
    - npm ci
    - npm test

build_image:
  stage: package
  image: docker:27.5.1-cli
  tags:
    - long-build
  timeout: 2h
  variables:
    RUNNER_SCRIPT_TIMEOUT: 1h 45m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 5m
  script:
    - ./scripts/build-image.sh
  after_script:
    - ./scripts/save-build-diagnostics.sh
  artifacts:
    when: on_failure
    paths:
      - build/logs/
    expire_in: 1 week

deploy_staging:
  stage: deploy
  image: alpine:3.21
  tags:
    - deploy
  timeout: 30m
  script:
    - ./scripts/deploy-staging.sh
```

Result:

| Job | Job/project timeout | Runner maximum | Effective timeout |
|---|---:|---:|---:|
| `lint` | 10 minutes | No separate limit | 10 minutes |
| `unit_tests` | 40 minutes | No separate limit | 40 minutes |
| `build_image` | 2 hours | 3 hours | 2 hours |
| `deploy_staging` | 30 minutes | 45 minutes | 30 minutes |

If the build runner only had a 90-minute maximum timeout, `build_image` would be capped at 90 minutes even though the YAML requested 2 hours. If the deploy job omitted `timeout`, it would use the 60-minute project timeout, yet the deploy runner only permits up to 45 minutes, making the effective duration 45 minutes.

This configuration shows how to tailor limits to the job type. The lint job finishes fast, unit tests have buffer room, builds are granted longer duration, and deployment matches the deployment runner's limits.

## 10. How to choose reasonable timeouts

A good timeout should be based on operational data rather than an arbitrary number.

Recommended workflow:

1. **Measure normal runtime.** Collect job durations across multiple runs, including peak load days.
2. **Identify variance.** Check cold builds, cache misses, dependency downloads, or integration test runs.
3. **Add a buffer.** Choose a timeout higher than typical duration, sufficient to absorb predictable variance.
4. **Identify runner limits.** Check which runners can pick up the job and each runner's maximum timeout.
5. **Reserve post-processing time.** Leave time for `after_script`, artifact uploads, caching, and logging.
6. **Monitor jobs frequently hitting limits.** Investigate causes of slowness instead of repeatedly raising timeouts.
7. **Review periodically.** Adjust as the codebase, test suite, or runner resources change.

Do not use long timeouts to mask deadlocks, infinite retries, unresponsive networks, or unbounded wait commands. External service calls should also have tool-level timeouts so scripts can handle errors before GitLab kills the job.

## 11. Diagnosing common timeout errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Job always stops after 60 minutes | Project timeout is still at default value | Check Settings → CI/CD → General pipelines |
| Job has `timeout: 2h` but stops after 45 minutes | Runner maximum timeout is 45 minutes | Check Maximum job timeout on the runner that ran the job |
| YAML requests longer than project timeout but job cuts short | Runner has a lower ceiling or job picked up a different runner | Check runner tags, assigned runner, and maximum timeout |
| Job stays pending and is dropped | Runner offline, mismatched tags, or out of capacity | Check runner status, tags, concurrency, and queue |
| Job stops despite plenty of timeout remaining | No log output for one hour | Check hanging commands and progress output |
| Artifacts not uploaded after timeout | Job ran out of total timeout before upload step | Reduce `RUNNER_SCRIPT_TIMEOUT` and leave margin at the end |
| `after_script` did not run | Overall job timeout hit before `after_script` started | Set appropriate `RUNNER_SCRIPT_TIMEOUT` and `RUNNER_AFTER_SCRIPT_TIMEOUT` |
| Repository clone fails as too slow | Source fetch phase exhausted timeout | Check network, submodules, Git depth, and `get_sources_timeout` |
| Runner fails to initialize environment in time | Executor/pod/container setup took too long | Check runner logs and `prepare_timeout` |
| Job frequently barely hits timeout | Timeout too tight or task genuinely degraded | Compare durations, cache hits, runner load, and step logs |

When investigating, inspect when the job transitioned to running, the last log lines, which runner picked up the job, and which steps were executing. Clearly distinguish whether the job hit a server timeout, runner maximum timeout, script timeout, or no-output limit. Increase timeouts only when the job duration is justified and project/runner limits are aligned accordingly.

## 12. Hands-on exercise: configuring and testing timeouts

Perform this in a test project or on a separate branch. Do not modify production runner timeouts without administrator approval.

**Step 1 — Record current configuration.**

Open Settings → CI/CD → General pipelines and note the project timeout. Check runners eligible to pick up jobs, their tags, and maximum job timeouts.

**Step 2 — Test the project timeout.**

Create a job without `timeout` and run a short command. Change the project timeout in the test project and observe the new default value.

**Step 3 — Test per-job timeout.**

Create two jobs, one omitting `timeout` and one with `timeout: 15m`. Compare their limits when the project timeout is set lower.

**Step 4 — Test runner maximum timeout.**

On a test runner, set the maximum timeout lower than the job timeout. Run a long job and verify that the runner maximum acts as the effective ceiling. Then remove the maximum timeout to observe the job using the project/job timeout.

**Step 5 — Test script timeout.**

Create a job with `timeout: 10m`, `RUNNER_SCRIPT_TIMEOUT: 5m`, and `RUNNER_AFTER_SCRIPT_TIMEOUT: 2m`. Use a bounded wait command in the test environment, then observe how `after_script` is executed.

**Step 6 — Verify artifacts after script timeout.**

Create a log file before the script ends. Set `artifacts:when: on_failure` and verify the artifact is uploaded when the job fails due to script timeout, assuming upload time remains.

**Step 7 — Distinguish pending from running timeout.**

Create a job with a tag matching no runner to observe the pending state. Compare that state with a job picked up by a runner that exceeds its runtime limit.

**Step 8 — Write a timeout policy for the project.**

Propose a default project timeout, runner maximum timeout, and timeouts for lint, test, build, and deploy. Explain the buffer reserved for cleanup and artifacts.

Upon completion, you should be able to explain:

1. How does the project timeout differ from the runner maximum timeout?
2. Under what circumstances can a job-level timeout be longer than the project timeout?
3. If a job timeout is longer than the runner's maximum timeout, what is the effective limit?
4. Why should `script` be capped earlier than the overall timeout?
5. What is the role of `RUNNER_AFTER_SCRIPT_TIMEOUT`?
6. How do a long-pending job and a running job without log output differ?
7. When are `prepare_timeout` or `get_sources_timeout` needed?
8. Why shouldn't you increase timeouts merely to mask a hung job?

## 13. Design principles

Use the project timeout as a sensible default for most jobs. Set runner maximum timeouts to protect resources and enforce runner policies. Use job-level timeouts for jobs needing distinct durations, while ensuring eligible runners have compatible ceilings.

For long jobs, cap `script` before the overall timeout so time remains for `after_script`, artifact uploads, and caching. Monitor log output, queues, executor preparation time, and source fetching time to pinpoint bottlenecks. Timeouts should be deliberate operational boundaries tied to job type and real pipeline data.

## 14. Conclusion

GitLab has three main timeout levels: the project provides the default, a job can override it per task, and the runner sets a maximum job timeout as a ceiling. A job's effective duration is the smaller of the job/project timeout and the runner limit if configured.

`RUNNER_SCRIPT_TIMEOUT` and `RUNNER_AFTER_SCRIPT_TIMEOUT` control durations of individual script sections, helping preserve time for cleanup and artifact uploads. `prepare_timeout` and `get_sources_timeout` control preparation/source-fetch phases on supported Runner versions. Understanding these layers lets jobs run long enough when necessary, stop promptly when hung, and avoid over-consuming runner capacity.

## References

- [GitLab Docs: Customize pipeline configuration — Set a limit for how long jobs can run](https://docs.gitlab.com/ci/pipelines/settings/#set-a-limit-for-how-long-jobs-can-run)
- [GitLab Docs: Configuring runners — Maximum job timeout and script timeouts](https://docs.gitlab.com/ci/runners/configure_runners/)
- [GitLab Docs: CI/CD YAML syntax reference — timeout](https://docs.gitlab.com/ci/yaml/#timeout)
- [GitLab Docs: Runners API](https://docs.gitlab.com/api/runners/)
- [GitLab Runner Docs: Advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
