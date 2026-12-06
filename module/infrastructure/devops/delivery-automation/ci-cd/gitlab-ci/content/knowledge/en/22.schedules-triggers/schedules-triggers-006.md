# Distinguishing Between Creating a New Pipeline and Retrying an Existing Job

In GitLab CI/CD, **creating a new pipeline** and **retrying a job** are two distinct operations. Creating a new pipeline starts a fresh CI/CD orchestration run for a branch or tag; GitLab loads the configuration at creation time, re-evaluates workflows and rules, and creates the matching jobs. Retrying a job creates a new job instance within an existing pipeline, preserving the original pipeline context and previously resolved configuration.

Properly distinguishing these two operations avoids re-running an entire build when only one job hits a transient error, while also avoiding retries when you need to apply new changes in `.gitlab-ci.yml`, input variables, or the source commit.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners design pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. This lesson explains the pipeline and job lifecycle, how to create new pipelines via the UI, schedules, triggers, and API, how to retry a job, how to identify runs using CI/CD variables, and how to choose the right operation.

## 1. Distinguishing a pipeline and a job

A **pipeline** is an orchestration run of a set of jobs defined by CI/CD configuration at a specific ref and commit. A pipeline holds information about the project, source, ref, SHA, status, and created jobs.

A **job** is a unit of work within a pipeline. A job has its own script, stage, runner requirements, variables, artifacts, and execution status. A pipeline can have multiple jobs running sequentially or in parallel.

Example:

~~~yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./gradlew assemble

unit_tests:
  stage: test
  script:
    - ./gradlew test

package_app:
  stage: package
  script:
    - ./gradlew jar
  artifacts:
    paths:
      - build/libs/
~~~

When a commit is pushed to a branch and creates a pipeline:

1. GitLab loads and resolves the CI/CD configuration.
2. GitLab evaluates `workflow:rules` to decide whether to create the pipeline.
3. GitLab evaluates each job's `rules` to decide which jobs are added to the pipeline.
4. Jobs are placed into the graph according to stages and `needs`.
5. Runners execute each job when eligible.

A pipeline has its own ID, e.g., `CI_PIPELINE_ID=8124`. Each job instance also has its own ID, e.g., `CI_JOB_ID=44120`.

## 2. What does creating a new pipeline mean?

Creating a new pipeline produces a new pipeline record. The pipeline gets a new pipeline ID, configuration is resolved at creation time, and jobs are determined anew based on the ref, commit, source, inputs, and variables of the new run.

A new pipeline can be created by:

- Pushing a commit to a branch or tag.
- Creating a merge request or updating the source branch of a merge request.
- Selecting **Build > Pipelines > New pipeline** in the GitLab UI.
- A pipeline schedule reaching its run time or being run manually from the schedule.
- A trigger token or the Pipelines API.
- A parent pipeline triggering a child pipeline.
- Other events supported by GitLab.

When creating a new pipeline, GitLab re-evaluates the configuration. Thus, a new pipeline can have different job counts, rules, images, scripts, or stages than an old pipeline if configuration or inputs changed.

Example: an old pipeline was created when `.gitlab-ci.yml` had only three jobs. Later, the team adds a security scan job and pushes the config change. If a new pipeline is created on the commit containing the change, the security scan job can appear. Retrying a job in the old pipeline still uses the configuration that pipeline resolved when it was created.

## 3. What does retrying a job mean?

Retrying a job creates a **new job instance** for the same job already present in the pipeline. Per GitLab documentation, a retry can be performed after a job finishes, regardless of whether its final status is failed, success, or canceled, as long as the job is not archived and the user has appropriate permissions.

When retrying a job:

- The new job instance gets a new `CI_JOB_ID`.
- The job still belongs to the same pipeline, so `CI_PIPELINE_ID` remains unchanged.
- The job runs with the same parameters and variables as the previous run.
- The commit SHA, ref, and pipeline configuration remain those of the original pipeline context.
- If the job produces artifacts, new artifacts are generated and stored.
- The retry attempt is attributed to the user who initiated the retry.

Example:

~~~text
Pipeline #8124
  Ref: main
  SHA: a1b2c3d4
  Config: .gitlab-ci.yml resolved when the pipeline was created

  build_app       job #44120  success
  unit_tests      job #44121  failed
  package_app     job #44122  skipped

Retry unit_tests:

Pipeline #8124  (still the same pipeline)
  build_app       job #44120  success
  unit_tests      job #44890  new retry instance
  package_app     follows current pipeline state and conditions
~~~

The retried job gets a new ID, but does not create a new pipeline ID. This is the easiest indicator to check when comparing pipeline history.

## 4. Comparing creating a new pipeline and retrying a job

| Criterion | Creating a new pipeline | Retrying a job |
| --- | --- | --- |
| Pipeline ID | New | Unchanged |
| Job ID | New job instances created per configuration | The retried job gets a new job ID |
| Ref and commit SHA | Follows selected ref and commit state at creation | Preserves the ref and SHA of the original pipeline |
| YAML configuration | Re-resolved at pipeline creation time | Uses the already-resolved config of the original pipeline |
| Workflow and job rules | Re-evaluated | Does not recreate the pipeline to re-evaluate all workflow/rules |
| Variables and inputs | New values can be provided per pipeline creation method | Uses the job's original parameters and variables |
| Previously succeeded jobs | Can be created and run again if rules allow | Do not re-run automatically when only another job is retried |
| Best suited when | You need to re-run the entire workflow with new config or inputs | One job hit a transient error or needs an intentional re-execution |

Note one exception: retrying a **trigger job** can create a new downstream pipeline. This case is explained separately in section 10.

~~~mermaid
flowchart TD
  A[Push, schedule, UI, API, or trigger] --> B[Create new pipeline ID]
  B --> C[Resolve config and evaluate rules]
  C --> D[Create jobs per pipeline graph]
  D --> E[Job finishes]
  E --> F[Retry job in existing pipeline]
  F --> G[Create new job ID]
  G --> H[Keep old pipeline ID, SHA, and config]
  E --> I[Choose to create a new pipeline]
  I --> J[New pipeline ID, re-resolve config and rules]
~~~

## 5. Identifying pipelines and jobs using CI/CD variables

The following variables are useful when reading logs and tracing runs:

| Variable | Scope | Meaning |
| --- | --- | --- |
| `CI_PIPELINE_ID` | Pipeline | Unique ID of the pipeline within the GitLab instance. |
| `CI_PIPELINE_IID` | Pipeline | Sequential pipeline number within the project. |
| `CI_PIPELINE_SOURCE` | Pipeline | Event that created the pipeline, e.g., `push`, `web`, `schedule`, `api`, or `trigger`. |
| `CI_COMMIT_SHA` | Pipeline | Commit SHA being tested by the pipeline. |
| `CI_COMMIT_REF_NAME` | Pipeline | Branch or tag name of the pipeline. |
| `CI_JOB_ID` | Job | ID of the current job instance. |
| `CI_JOB_NAME` | Job | Name of the current job. |
| `CI_JOB_RETRY_COUNT` | Job | Number of times the job has been retried in the pipeline; available from GitLab 19.3. |
| `CI_JOB_URL` | Job | URL of the current job instance. |
| `CI_PIPELINE_URL` | Pipeline | URL of the current pipeline. |

`CI_JOB_RETRY_COUNT` has the value `0` on the first run and increments on each retry. This variable was introduced in GitLab 19.3; if a project uses an older GitLab version, do not rely on it in scripts.

Example logging execution context:

~~~yaml
show_execution_context:
  stage: validate
  script:
    - echo "Pipeline ID: $CI_PIPELINE_ID"
    - echo "Pipeline IID: $CI_PIPELINE_IID"
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Commit: $CI_COMMIT_SHA"
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Job ID: $CI_JOB_ID"
    - echo "Job name: $CI_JOB_NAME"
    - echo "Retry count: ${CI_JOB_RETRY_COUNT:-not-available}"
    - echo "Pipeline URL: $CI_PIPELINE_URL"
    - echo "Job URL: $CI_JOB_URL"
~~~

When comparing two runs:

- Same `CI_PIPELINE_ID`, different `CI_JOB_ID`: typically a job retry within the same pipeline.
- Different `CI_PIPELINE_ID`: two separate pipelines.
- Different `CI_COMMIT_SHA`: the new pipeline is testing a different commit.
- Same SHA but different pipeline ID: a new pipeline was created for the same commit, possibly with different config or variables.

When retrying a regular job, `CI_PIPELINE_SOURCE` also retains the original pipeline's value. For example, retrying a job in a scheduled pipeline still has source `schedule`; retrying a job in a UI-created pipeline still has source `web`.

Do not print the entire environment with `env` or `printenv` in CI logs because doing so can expose tokens and secrets.

## 6. Creating a new pipeline from the GitLab UI

To create a new pipeline manually:

1. Open the project.
2. Select **Build > Pipelines**.
3. Select **New pipeline**.
4. Select a branch or tag in the **Run for branch name or tag** field.
5. If the pipeline defines inputs, enter the required values.
6. If the project allows pipeline variables, enter any needed values.
7. Select **New pipeline** to create the pipeline.

A pipeline created this way has `CI_PIPELINE_SOURCE=web`.

Starting in GitLab 17.7, the UI label changed from **Run pipeline** to **New pipeline**. Pipeline inputs became widely supported in GitLab 18.1. Inputs are typed and can declare defaults, options, or validation; they are usually the better choice when providing structured parameters to a pipeline.

Example declaring inputs:

~~~yaml
spec:
  inputs:
    deploy_environment:
      description: "Deployment environment"
      options:
        - staging
        - production
      default: staging
---
deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh "$[[ inputs.deploy_environment ]]"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
      when: manual
~~~

This example demonstrates receiving an input; real production policies must add protected environments, approvals, and appropriate deploy permissions. Never put tokens or passwords into inputs or variables that may appear in logs.

When creating a new pipeline, GitLab resolves the current configuration at the selected commit. If the branch has new commits, the pipeline runs on the new SHA. If the branch has not changed, the new pipeline uses the same SHA as the previous pipeline while still receiving a new pipeline ID.

## 7. Creating a new pipeline via schedule, trigger, or API

All of these trigger methods create a new pipeline rather than retrying an existing job.

| Creation method | `CI_PIPELINE_SOURCE` | Characteristics |
| --- | --- | --- |
| Push branch/tag | `push` | Creates a pipeline from a Git push event. |
| New pipeline in UI | `web` | User selects branch/tag and inputs or variables. |
| Pipeline schedule | `schedule` | Each schedule execution creates a new pipeline on the configured ref. |
| Pipelines API | `api` | Creates a new pipeline via the pipeline creation endpoint. |
| Trigger token | `trigger` | Creates a new pipeline using a trigger token. |
| Child pipeline | `parent_pipeline` | Child pipeline created by a parent's trigger job. |

### Creating a new pipeline via the Pipelines API

Pipeline creation endpoint:

~~~text
POST /projects/:id/pipeline
~~~

Example using an access token stored in an environment variable:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --form "ref=main" \
  --form "variables[DEPLOY_ENV]=staging" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/pipeline"
~~~

The command creates a new pipeline on ref `main`. GitLab returns a new pipeline record. `CI_PIPELINE_SOURCE` in the new pipeline is `api`.

In automated systems, tokens must be stored in protected CI/CD variables or a secret manager. Never write tokens directly into repositories or command logs.

### Creating a pipeline with a trigger token

~~~bash
curl --request POST \
  --form "token=$PIPELINE_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "variables[DEPLOY_ENV]=staging" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/trigger/pipeline"
~~~

A pipeline created with a trigger token has `CI_PIPELINE_SOURCE=trigger`. It is a new pipeline with a new ID, not a retry of a job in a previous pipeline.

### Pipeline schedule

A schedule creates a new pipeline on every scheduled run. If an operator clicks Run on the schedule immediately, GitLab also creates a new pipeline with source `schedule`. A schedule can pass its own variables, so the pipeline may receive different values than a push pipeline or manually created pipeline.

If you want to re-run just one job in a pipeline created by a schedule, open that pipeline and retry the job. There is no need to run the schedule again if the goal is only to re-execute that job.

## 8. Retrying a job from the GitLab UI

A finished job can be retried from several places:

- The pipeline graph on the pipeline page.
- The job details page.
- The Pipelines tab of a merge request.

On the job, select **Run again** or the retry icon. GitLab creates a new job instance with the same parameters and variables as the previous run.

Typical requirements:

- The user has the Developer, Maintainer, or Owner role in the project.
- The job is not archived.
- The job has finished and is retryable.

A succeeded job can also be re-run individually. This is useful when you intentionally want to repeat an action, such as regenerating a report or redeploying to staging. However, inspect side effects before retrying a deploy or publish job.

If a pipeline has multiple failed or canceled jobs, GitLab offers **Retry all failed or canceled jobs**. This action retries only failed/canceled jobs; it does not automatically re-run succeeded jobs.

### Distinguishing Playing a manual job from retrying a job

A job declared with `when: manual` is already added to the pipeline graph and waits for a user to start it. Select **Play** or **Run** to execute that manual job. This action does not create a new pipeline; the job still belongs to the existing pipeline.

After the manual job finishes, selecting **Run again** is a retry: GitLab creates a new job instance in the same pipeline. The `CI_JOB_MANUAL` variable indicates whether the current job was started manually. If the job has inputs and your GitLab version supports it, you can use **Retry job with modified values** to change inputs for the retry; a standard retry keeps the old inputs.

## 9. Automatic retries with the `retry` keyword

The `retry` keyword in `.gitlab-ci.yml` configures how many times GitLab automatically retries a job when it fails. This mechanism differs from a user selecting Run again in the UI.

Simple example:

~~~yaml
download_dependencies:
  stage: prepare
  script:
    - ./scripts/download-dependencies.sh
  retry: 2
~~~

The job can be retried up to two times after the initial run until it succeeds or exhausts retries. If omitted, the default is `retry: 0`.

When retry is enabled without restricting `when`, GitLab retries all failure types by default. For test or deploy jobs, restrict failure types to avoid repeating logic errors or side effects.

You can restrict retries to Runner failures:

~~~yaml
integration_tests:
  stage: test
  script:
    - ./scripts/run-integration-tests.sh
  retry:
    max: 2
    when:
      - runner_system_failure
      - runner_external_dependency_failure
      - runner_interrupted
~~~

Automatically retry only likely transient failures, such as Runner interruptions or external dependency connectivity issues. Assertion errors, compilation errors, or configuration errors generally require fixing the root cause rather than retrying repeatedly.

With `retry: 2`, there are at most three executions including the initial run. `max` can be `0`, `1`, or `2`. Check your GitLab version when using newer failure types added in recent releases.

### When should you avoid automatic retries?

Do not automatically retry jobs whose scripts have non-idempotent side effects, such as:

- Creating a release or publishing a package under a fixed version name.
- Running database migrations or creating test data that is not cleaned up.
- Deploying to production.
- Sending emails, webhooks, or notifications that could trigger duplicate actions.
- Provisioning billable cloud resources.

If an operation might be repeated, make the script idempotent, use immutable versions, check existing state before creating resources, or control concurrency with `resource_group`.

## 10. Special case: retrying a trigger job

A trigger job uses the `trigger` keyword to create a downstream pipeline. When you retry a trigger job, GitLab **creates a new downstream pipeline**. The new downstream pipeline resolves its configuration at the moment the trigger job is retried; this configuration may differ from the previous downstream pipeline if the YAML file or included files changed.

Example:

~~~yaml
run_service_pipeline:
  stage: test
  trigger:
    include:
      - local: '/services/api/.gitlab-ci.yml'
    strategy: mirror
~~~

Suppose the trigger job originally created child pipeline #920. Later, `services/api/.gitlab-ci.yml` is updated. When you select Run again on the trigger job, GitLab creates a new child pipeline and can pick up the latest configuration at retry time.

Distinguishing three operations:

| Action | Result |
| --- | --- |
| Retry a regular job inside a child pipeline | Creates a new job instance inside the existing child pipeline. |
| Retry a trigger job in the parent | Creates a new downstream pipeline. |
| Create a new parent pipeline | Creates a new parent pipeline, then triggers downstream pipelines under the new config. |

If only one job in a child pipeline failed, retry that job inside the child pipeline. If you want to recreate the entire child pipeline, retry the corresponding trigger job. If you want to re-evaluate the entire parent workflow, create a new parent pipeline.

## 11. How is pipeline configuration preserved on retry?

GitLab fetches and resolves pipeline configuration only when the pipeline is created. Included files and merged configuration become that pipeline's resolved configuration.

Therefore:

- Retrying a regular job uses the same resolved configuration.
- Retrying a regular job does not apply new changes in `.gitlab-ci.yml`.
- Modifying an included file does not automatically update an existing pipeline's configuration.
- To use new configuration, create a new pipeline on the ref containing the change.
- Retrying a trigger job is an exception because a new downstream pipeline is created and resolves its configuration at the time the trigger is retried.

Example:

1. Commit A creates pipeline #8124 with job `unit_tests`.
2. The team edits `.gitlab-ci.yml` in commit B, adding job `security_scan`.
3. Retry `unit_tests` in pipeline #8124.
4. The retried job still uses pipeline #8124's config; `security_scan` does not appear in the old pipeline.
5. Create a new pipeline on commit B.
6. The new pipeline resolves the configuration with `security_scan` and creates jobs per rules.

This is one of the most important reasons to distinguish retrying a job from creating a new pipeline.

## 12. Impact on artifacts and dependent jobs

When retrying a job that produces artifacts, GitLab generates and stores new artifacts for the retried job instance. The retried job has a different job ID, so check the new job page and the artifacts attached to that run.

Points to watch for:

- If a build job is retried, the new binary may differ from the first run if external dependencies or the build environment are not pinned.
- Downstream jobs may have already run or been skipped; retrying an upstream job does not automatically re-run the entire pipeline.
- If downstream jobs need the newly generated artifacts, check dependencies and download artifacts from the right job instance.
- If you want to rebuild and retest the entire chain on the same commit, creating a new pipeline is usually easier to trace.
- If a retried job writes to external storage under the same name, the new output may overwrite old data at the destination; use versions or commit SHAs to differentiate.

For critical artifacts, record metadata such as commit SHA, pipeline ID, job ID, and version. Do not assume two builds of the same commit always produce bit-for-bit identical binaries unless dependencies, timestamps, and toolchains are pinned.

## 13. Impact on variables, execution permissions, and history

Retrying a job uses the original job's parameters and variables. Thus, if the first run used `DEPLOY_ENV=staging`, retrying the job continues to use that value; you cannot change initial pipeline variables through a standard retry.

If you need new input values:

- Create a new pipeline and provide new inputs on the New pipeline page.
- For jobs with job inputs on supported GitLab versions, use **Retry job with modified values** if you want to retry the job with edited inputs.
- When using variables, understand precedence and project permissions for passing pipeline variables.

The user who retries a job becomes the initiator of the new job instance. This matters for audit logs and downstream jobs that enforce permissions.

For bulk retries via the Pipelines API, the pipeline retry endpoint retries only failed or canceled jobs. If no jobs are in those two states, the endpoint has no effect. It does not create a new pipeline ID.

## 14. API: retrying a job and retrying failed jobs in a pipeline

GitLab provides APIs to automate retries.

### Retrying failed or canceled jobs in a pipeline

Endpoint:

~~~text
POST /projects/:id/pipelines/:pipeline_id/retry
~~~

This call instructs GitLab to retry failed or canceled jobs in the specified pipeline. It does not create a new pipeline. If the pipeline has no failed or canceled jobs, the request does nothing.

Example:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/pipelines/$PIPELINE_ID/retry"
~~~

### Creating a new pipeline via the API

Endpoint:

~~~text
POST /projects/:id/pipeline
~~~

Example:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --form "ref=main" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/pipeline"
~~~

This request creates a new pipeline for ref `main`, with a new pipeline ID and source `api`.

Do not confuse the pipeline retry endpoint with the pipeline creation endpoint. One retries failed/canceled jobs in an existing pipeline; the other creates a new pipeline record.

For a specific job, the GitLab Jobs API provides an endpoint to retry a job by job ID. Use that endpoint when you only want to retry one specific job; use the pipeline retry endpoint when you want to retry all failed/canceled jobs in a pipeline.

Endpoint to retry a specific job:

~~~text
POST /projects/:id/jobs/:job_id/retry
~~~

Example:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/jobs/$JOB_ID/retry"
~~~

## 15. Choosing the right operation by scenario

| Scenario | Recommended action | Reason |
| --- | --- | --- |
| Test job failed because a dependent service was temporarily unreachable | Retry job | Keeps the pipeline and commit intact and re-runs only the affected job. |
| Build job failed due to Runner interruption | Retry job or configure appropriate `retry:when` | Infrastructure errors may clear on a retry. |
| `.gitlab-ci.yml` changed | Create new pipeline | Retrying a job does not load the new configuration. |
| Want to run the latest state of a branch | Create new pipeline on the branch | Retries preserve the old pipeline's SHA. |
| Need to run with different variables or inputs | Create new pipeline | Retrying a job uses its original parameters and variables. |
| Multiple jobs failed/canceled due to a shared infra outage | Retry all failed or canceled jobs | Re-runs failed jobs within the same pipeline. |
| Only one job in a child pipeline failed | Retry job inside the child pipeline | No need to recreate the entire child pipeline. |
| Need to recreate a child pipeline from current configuration | Retry the trigger job | Retrying a trigger job creates a new downstream pipeline. |
| Need to re-run the entire workflow from scratch | Create new pipeline | Generates a new pipeline graph and re-evaluates rules. |
| Deploy job succeeded, but an intentional redeploy is needed | Retry job or manual job per process | Verify idempotency and auditing before executing. |

## 16. Practical example: handling test failures and config changes

Suppose an initial pipeline has the following jobs:

~~~yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - ./gradlew assemble
  artifacts:
    paths:
      - build/libs/

unit_tests:
  stage: test
  script:
    - ./gradlew test

deploy_staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
  script:
    - ./scripts/deploy-staging.sh
~~~

### Case A: `unit_tests` fails due to a transient test service issue

- Open the existing pipeline.
- Open the `unit_tests` job.
- Inspect logs showing a test-service connection error rather than a code bug.
- Select Run again.
- The new job gets a new job ID while staying in the old pipeline with the same commit SHA.

If the failure recurs, fix the test service root cause or configure conditional retries for transient error types. Do not keep retrying when tests report assertion failures.

### Case B: the team adds a `security_scan` job to YAML

- Commit the `.gitlab-ci.yml` change.
- Create a new pipeline on the branch containing the commit.
- GitLab resolves the new configuration and evaluates rules.
- The new pipeline gets a new pipeline ID and can create the `security_scan` job.

Retrying `unit_tests` in the old pipeline cannot make `security_scan` appear.

### Case C: wanting to change deploy environment from staging to production

If the job reads the environment from an input or pipeline variable, a normal job retry preserves the original value. Use the new-pipeline workflow with the appropriate input, or a manual job if supported job inputs apply. Production requires protected environments and approvals; never change values by editing scripts ad hoc during a retry.

## 17. Risks when retrying jobs with side effects

Retrying a job is not always harmless. Some commands may have already completed part of their work before the job failed. When retried, commands can run again and cause duplicate effects.

Examples:

- A package upload job pushed the file to the registry, then failed when sending the final notification.
- A deploy job updated part of the resources before losing connectivity.
- A migration job applied several database changes before timing out.
- A webhook job sent the request successfully but never received the response.

Before retrying:

1. Read the log down to the final line to determine what actions already occurred.
2. Check the state of the target system.
3. Confirm the script is safe to re-run.
4. Use idempotency keys, immutable versions, or state checks before creating resources if needed.
5. For deployments, consider `resource_group` to avoid two deployments to the same environment running concurrently.
6. Record who retried, the pipeline ID, job ID, and reason.

Do not retry a production job just because the Run again button is visible. Confirm the action aligns with the target system's state and release procedures.

## 18. Troubleshooting common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Retried job still runs the old script | Pipeline preserves the config resolved at creation | Create a new pipeline on the ref containing the new config. |
| Retried job does not see new variables | Retries keep original variables and parameters | Create a new pipeline or use modified job inputs if supported. |
| Pipeline ID does not change after retry | This is a job retry inside the existing pipeline | Check the new job ID and retry count. |
| Job ID changed while SHA stayed the same | Job retry creates a new instance in the same pipeline | This is normal behavior. |
| Retry all failed/canceled does nothing | There are no failed or canceled jobs | Open the pipeline graph and inspect job statuses. |
| Retried job runs but downstream still does not run | Retrying a job does not re-trigger the entire pipeline graph | Retry necessary downstream jobs or create a new pipeline to re-run the whole chain. |
| Artifacts differ from previous run | Retry creates new artifacts; environment or dependencies may have changed | Inspect the new job instance's artifacts, metadata, and checksum. |
| Retrying a trigger job creates another child pipeline | This is special behavior of trigger jobs | Inspect the new downstream pipeline and the config resolved at retry time. |
| Cannot retry job | Insufficient permissions or job is archived | Check project role and job archive status. |
| Job auto-retries too often | `retry` does not restrict appropriate failure types | Limit `retry:max` and `retry:when` to transient failures. |
| Retried deploy causes duplicate side effects | Script is not idempotent or target received the prior command | Check state, use idempotency, and configure `resource_group`. |

## 19. Checklist before creating a new pipeline or retrying a job

- [ ] Determine whether the goal is to re-run one job or re-run the entire workflow.
- [ ] Check the pipeline ID, ref, commit SHA, and pipeline source.
- [ ] Check the job ID, final status, and error logs.
- [ ] Confirm that retrying a job will reuse original variables and parameters.
- [ ] Confirm that retrying a job will reuse previously resolved pipeline configuration.
- [ ] Create a new pipeline if new YAML, includes, rules, or inputs must take effect.
- [ ] Use Retry all failed or canceled jobs only when you want to re-run jobs in those two states.
- [ ] Check for trigger jobs, because retrying a trigger job creates a new downstream pipeline.
- [ ] Inspect artifacts of the retried job and verify metadata/checksums if artifacts are critical.
- [ ] Confirm scripts are safe to repeat and will not cause duplicate side effects.
- [ ] Use bounded automatic retries for transient infrastructure errors.
- [ ] Do not print secrets or the entire CI environment to logs.
- [ ] Record the operator performing the retry and the reason in operational procedures.

## 20. References

- [CI/CD Jobs](https://docs.gitlab.com/ci/jobs/) — retrying jobs, required permissions, new job IDs, variables, and artifacts.
- [CI/CD Pipelines](https://docs.gitlab.com/ci/pipelines/) — creating a new pipeline from the GitLab UI.
- [Pipelines API](https://docs.gitlab.com/api/pipelines/) — endpoints to create a new pipeline and retry failed/canceled jobs in a pipeline.
- [Jobs API](https://docs.gitlab.com/api/jobs/) — job operations and retrying by job ID.
- [Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — pipeline ID, job ID, pipeline source, and retry count.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — `retry` keyword and failure types.
- [CI/CD variables](https://docs.gitlab.com/ci/variables/) — variables at pipeline creation and precedence.
- [Troubleshooting jobs](https://docs.gitlab.com/ci/jobs/job_troubleshooting/) — resolved pipeline config and why retries do not pick up new YAML.
- [Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/) — retrying trigger jobs and recreating downstream pipelines.
