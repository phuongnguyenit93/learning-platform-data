# Special Stages `.pre`, `.post`, and Their Scope of Use

In GitLab CI/CD, `stages` defines the order of pipeline phases. Beyond custom stages defined by a development team such as `verify`, `build`, `package`, and `deploy`, GitLab also provides two special stages: **`.pre`** and **`.post`**. `.pre` is for jobs that need to run at the beginning of the pipeline; `.post` is for jobs that need to run at the end of the pipeline.

These two stages are useful when you need to validate inputs before main steps, prepare shared metadata, aggregate reports, or clean up resources after the workflow. They remain normal GitLab jobs: they have their own `script`, runner, logs, artifacts, variables, rules, and status. Understanding their execution timing and dependency relationships helps use them properly, especially when a pipeline has failing jobs or needs to collect diagnostic data.

## 1. Position of `.pre` and `.post` in a Pipeline

GitLab always provides `.pre` and `.post`; you do not need to declare these two names in the `stages` list. Jobs in `.pre` run before regular stages. Jobs in `.post` run after regular stages.

```mermaid
flowchart LR
    PRE[".pre<br/>Check and prepare"] --> VERIFY["verify<br/>Lint and test"]
    VERIFY --> BUILD["build<br/>Compile"]
    BUILD --> DEPLOY["deploy<br/>Release"]
    DEPLOY --> POST[".post<br/>Report and clean up"]
```

Example declaring regular stages:

```yaml
stages:
  - verify
  - build
  - deploy

preflight:
  stage: .pre
  script:
    - echo "Check pipeline inputs"

lint:
  stage: verify
  script:
    - npm run lint

build_app:
  stage: build
  script:
    - npm run build

publish_summary:
  stage: .post
  script:
    - echo "Collect pipeline summary"
```

In this example, `preflight` runs before `lint`; `publish_summary` runs in the final phase after regular stages. The two names `.pre` and `.post` do not appear in the `stages` list because GitLab provides them automatically.

If `stages` is omitted, GitLab uses the default stages `build`, `test`, and `deploy`; `.pre` and `.post` are still available. If a custom `stages` list is declared, `.pre` still comes before and `.post` still comes after the list of regular stages.

A pipeline consisting solely of jobs in `.pre` and/or `.post`, with no jobs in any regular stage, will not run. A pipeline must have at least one job in a regular stage to form an execution flow.

## 2. The `.pre` Stage: Checking and Preparing Before Main Work

`.pre` is the starting stage of a pipeline. Jobs in this stage suit operations that can execute independently before starting build, test, or deployment.

Common scenarios include:

- Checking required input variables, branch names, or commit metadata.
- Verifying configuration files, manifests, or required tool versions.
- Generating release metadata such as version, commit label, or build information.
- Generating a dotenv file to pass non-sensitive variables to jobs in later stages.
- Running a preflight check on environment conditions required by the pipeline.

Input validation example:

```yaml
preflight:
  stage: .pre
  script:
    - test -f package.json
    - test -f package-lock.json
    - echo "Required project files are present"
```

If a check command fails, the `preflight` job fails. Jobs in regular stages using the default `when: on_success` behavior are skipped. A `.post` job configured with `when: always` can still run to collect diagnostics. This fits truly mandatory prerequisites.

### Generating Shared Metadata with a dotenv Artifact

A `.pre` job can generate simple information and export it to a dotenv file. GitLab parses this file and supplies the variables to eligible jobs in subsequent stages:

```yaml
prepare_version:
  stage: .pre
  script:
    - VERSION="build-${CI_COMMIT_SHORT_SHA}"
    - printf 'APP_VERSION=%s\n' "$VERSION" > build.env
  artifacts:
    reports:
      dotenv: build.env

build_app:
  stage: build
  script:
    - echo "Building version $APP_VERSION"
    - npm run build
```

In this example, `prepare_version` creates the `APP_VERSION` variable from the commit hash. `build_app` can use this variable when running in a later stage. A dotenv file is not a place for secrets; put only non-sensitive values that conform to GitLab's dotenv formatting rules into it.

### Limitations to Remember with `.pre`

Jobs in `.pre` can run in parallel when suitable runners are available. Do not assume a job declared earlier in YAML will finish before a job declared later. If two tasks have an actual dependency, express it with `needs` and appropriate artifact settings, or organize them in a single job in an explicit order.

`.pre` does not create a shared shell across the entire pipeline. Each job has its own environment and execution process; shell variables, current working directory, or background processes from a `.pre` job do not automatically persist in subsequent jobs. To pass data, use artifacts, dotenv reports, caches, or an appropriate external storage system.

## 3. The `.post` Stage: Aggregating and Cleaning Up at the End of a Pipeline

`.post` is the final stage of a pipeline, suited for post-processing tasks after regular stages:

- Aggregating statuses, reports, or result metadata.
- Collecting diagnostic files and logs that need to be retained.
- Cleaning up preview environments or temporary resources created during the pipeline.
- Recording completion details of a build or release workflow.

Example generating a final pipeline report:

```yaml
collect_pipeline_report:
  stage: .post
  when: always
  script:
    - echo "Pipeline $CI_PIPELINE_ID finished"
    - echo "Commit $CI_COMMIT_SHORT_SHA"
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week
```

`when: always` instructs the job to run whether jobs in previous stages succeeded or failed, provided the pipeline is still executing and the job can be scheduled. This is useful for reporting or collecting diagnostics after failures. Without `when: always`, jobs typically default to `on_success` and may be skipped when an earlier job fails.

`artifacts: when: always` has a distinct meaning: GitLab attempts to save this job's artifacts whether its script succeeds or fails. It does not replace `when: always` at the job level. If you want a `.post` job to run after a prior stage fails, configure the job's run condition; if you want output files of the `.post` job saved even when its script errors, also configure `artifacts: when: always`.

### Cleaning Up Temporary Resources

Suppose a pipeline creates a preview environment for a merge request. You can declare a cleanup job in `.post`:

```yaml
cleanup_preview:
  stage: .post
  when: always
  script:
    - ./ci/cleanup-preview.sh "$CI_COMMIT_REF_SLUG"
```

The cleanup script must handle cases where the resource was never created, was already deleted, or is no longer accessible. If the cleanup command fails, the job can also fail; explicitly decide whether that should affect pipeline status. For best-effort cleanup tasks, you can use `allow_failure: true` while still logging so operators know the action did not complete.

`when: always` does not guarantee cleanup in every scenario. When a pipeline is canceled, a runner disconnects, or the job cannot be scheduled, the `.post` job may not execute. Long-lived resources should also have automatic expiration or periodic cleanup mechanisms in the underlying infrastructure.

## 4. Behavior When an Earlier Job Fails

By default, GitLab jobs have `when: on_success`. A job runs only when required jobs in earlier stages succeed. This also affects `.post`:

```yaml
stages:
  - verify
  - build

unit_tests:
  stage: verify
  script:
    - npm test

build_app:
  stage: build
  script:
    - npm run build

final_report:
  stage: .post
  script:
    - echo "Write final report"
```

If `unit_tests` fails, `build_app` is skipped by default and `final_report` may also be skipped because it uses `on_success`. To make the report still run after a failure, write:

```yaml
final_report:
  stage: .post
  when: always
  script:
    - echo "Write final report, including failed jobs"
```

`when: always` allows the job to run regardless of prior job statuses, yet the script still needs to check whether input data exists. For example, if `build_app` was skipped, the build artifact file may not exist; the reporting job must handle that case without mistaking it for an unexpected error.

## 5. Relationship Between `.pre`, `.post`, and `needs`

Without `needs` relationships, a pipeline primarily follows stage order: `.pre`, regular stages in declared order, then `.post`. `needs` creates a direct dependency graph and lets a job start as soon as specified jobs complete, instead of waiting for the entire previous stage.

Example:

```yaml
stages:
  - verify
  - build
  - deploy

lint:
  stage: verify
  script:
    - npm run lint

unit_tests:
  stage: verify
  script:
    - npm test

build_app:
  stage: build
  needs:
    - job: lint
  script:
    - npm run build

final_report:
  stage: .post
  when: always
  needs:
    - job: lint
    - job: unit_tests
    - job: build_app
  script:
    - echo "Summarize all required jobs"
```

In this example, `build_app` declares a dependency only on `lint`, so it does not need to wait for `unit_tests` to finish before starting. This illustrates how a job can run early when its dependencies are met. In a real release pipeline, if building must wait for tests to pass, add `unit_tests` to `build_app`'s `needs`. `final_report` declares the jobs to aggregate so the report's data sources are explicit. When designing a `.post` job, check the `needs` graph: if it depends only on one completed job, the job might not wait for tasks outside its dependency list. If the goal is to summarize the entire pipeline, represent all relevant dependencies or use default stage ordering without unintended shortcuts.

In particular, `needs: []` allows a job to start as soon as the pipeline is created, regardless of regular stages. Do not put this configuration on a `.post` job if the job's goal is to wait until the end of the pipeline. `needs` also affects artifact downloads: with `needs`, only artifacts from properly declared jobs are downloaded according to the dependency configuration.

## 6. Distinguishing Special Stages from Job Hooks

`.pre`, `.post`, `before_script`, and `after_script` all relate to execution timing, yet their scopes differ:

| Component | Scope | Timing | Suitable Purpose |
|---|---|---|---|
| `.pre` | Whole pipeline; a stage containing independent jobs. | Before regular stages. | Check conditions and prepare pipeline-wide initial data. |
| `.post` | Whole pipeline; a stage containing independent jobs. | After regular stages. | Reporting, collecting results, and cleanup at the end of the pipeline. |
| `before_script` | Single job. | Before that job's own `script`. | Prepare tools, log into services, or set up the job's environment. |
| `after_script` | Single job. | After that job's own `script`. | Local cleanup or collecting the job's logs. |

A `.pre` job does not configure the shell or directory for other jobs. If multiple jobs need to install dependencies, use `default: before_script` or an appropriate cache mechanism instead of creating a `.pre` job solely to run `npm ci` and expecting later jobs to share `node_modules`.

Likewise, `.post` is a separate job with its own runner, execution time, logs, and status. `after_script` is post-processing within a single job's lifecycle; it runs in a separate shell context and errors there do not change the job's status. Choose `.post` when you need a pipeline-level summary task; choose `after_script` when you need an action tied to a specific job.

## 7. Combining `rules` with Special Stages

`.pre` and `.post` only determine position within a pipeline. They do not decide whether a pipeline is created, nor do they automatically restrict jobs by branch or pipeline type. You can use `rules` to choose when a special-stage job appears.

Example creating a metadata check job only for merge requests:

```yaml
check_mr_metadata:
  stage: .pre
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
  script:
    - ./ci/check-mr-metadata.sh
```

Example creating a release report only on the default branch:

```yaml
release_summary:
  stage: .post
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: always
    - when: never
  script:
    - ./ci/create-release-summary.sh
```

`workflow: rules` controls pipeline creation at the pipeline level. `rules` in the two examples control adding individual jobs to the pipeline. If `workflow` does not allow the current event to create a pipeline, the `.pre` job never gets a chance to run either.

## 8. When to Use and When Not to Use?

| Requirement | Appropriate Organization | Reason |
|---|---|---|
| Check required files before building | Job in `.pre` | Detects missing conditions right at the start of the pipeline. |
| Generate version or metadata for later stages | Job in `.pre` with dotenv artifact | Passes values explicitly via GitLab's artifact mechanism. |
| Run lint and tests | Regular stage such as `verify` | Core workflow tasks, not pipeline-wide preparation. |
| Collect reports even when tests fail | Job in `.post` with `when: always` and matching artifacts | Helps preserve diagnostic info when the pipeline fails. |
| Clean up temporary resources after pipeline | Job in `.post` | Has its own status, logs, and permissions for cleanup actions. |
| Install dependencies before each job | `default: before_script` or cache | Each job has its own environment; `.pre` does not share a running filesystem. |
| Clean up after a specific job | `after_script` | Tied to that specific job's lifecycle. |

Do not put every preparation task into `.pre` or every final operation into `.post`. If a task belongs to a specific job, keeping it inside that job makes data relationships and responsibilities clearer. Use special stages when the task truly applies at the pipeline level.

## 9. Common Misconceptions

- **Thinking `.pre` and `.post` must be declared in `stages`**: GitLab provides these two stages automatically.
- **Thinking `.pre` runs before the pipeline is created**: `workflow` decides whether the pipeline is created; `.pre` runs after the pipeline exists.
- **Thinking `.pre` jobs run sequentially in file order**: jobs in the same stage can run in parallel; declare dependencies if an ordering relationship exists.
- **Thinking `.pre` shares shell variables or working files with later jobs**: each job has its own environment; pass data via artifacts, dotenv, or appropriate storage mechanisms.
- **Thinking `.post` always runs by default on error**: the default `on_success` can cause the job to be skipped; use `when: always` when post-failure handling is needed.
- **Confusing `artifacts: when: always` with job-level `when: always`**: one setting controls saving artifacts; the other controls whether the job runs after a failure.
- **Thinking `.post` guarantees cleanup when a pipeline is canceled**: pipeline cancellation or unavailable runners can prevent the job from running; temporary resources should have fallback expiration mechanisms.
- **Putting `needs: []` on a pipeline-end summary job**: the job may start right when the pipeline begins, no longer waiting for previous stages.

## 10. Key Takeaways

`.pre` and `.post` are two built-in special stages provided by GitLab. Use `.pre` for pipeline-level checks and preparation; use `.post` for reporting, collecting diagnostics, and cleanup after regular stages. Jobs in both stages still have their own runners, scripts, and statuses. Use artifacts or dotenv to pass data between jobs, set `when: always` when `.post` needs to run after failures, and review `needs` to ensure the dependency graph reflects the intended timing. Distinguishing them from `before_script` and `after_script` keeps pipeline configurations clear and reliable to operate.
