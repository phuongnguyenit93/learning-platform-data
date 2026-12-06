# Reading Pipeline Status, Job Status, and Execution Logs

This lesson belongs to the **First Pipeline** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. This module guides you through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`: organizing jobs and stages, controlling execution flow with rules, assigning work to runners, and then automating build, testing, packaging, and deployment. Along the way, learners need to know how to inspect artifacts, cache, secrets, merge requests, and release environments. This lesson focuses on how to observe a pipeline run to answer three questions: where is the pipeline, which job is doing the work, and what does the log tell us happened.

After this lesson, you can:

- Find the right pipeline by branch, commit, or merge request.
- Distinguish pipeline status from individual job statuses.
- Read the relationship between stages, jobs, and runners to understand execution order.
- Open logs, locate the failing step, and choose the next investigation action.
- Inspect artifacts and recognize `pending`, `skipped`, or `manual` situations.

## 1. How Do Pipelines, Stages, Jobs, and Runners Relate?

When GitLab receives an event matching the CI/CD configuration, such as a push or a merge request, GitLab creates a **pipeline**. A pipeline is a CI/CD execution run associated with a specific commit and trigger source. It brings together the **stages** and **jobs** to run for that execution.

- **Stage** divides the workflow into meaningful phases, such as `validate`, `test`, `package`, and `deploy`.
- **Job** is a specific unit of work, consisting of commands in `script` and related settings. For example, `unit_test` is a job in the `test` stage.
- **Runner** is the agent that picks up a job and executes it in a configured environment. The runner must match the job's tags and requirements.
- **Job log** (execution log, often called a trace) records what happened during a job run.

With the default stage-based organization, GitLab waits for jobs in the current stage to complete before moving to the next stage. Jobs within the same stage can run in parallel if suitable runners are available. If the configuration uses `needs`, GitLab can organize job-level dependency flows so a job starts earlier without waiting for the entire previous stage to finish. Therefore, when reading a pipeline, examine dependency relationships rather than inferring order solely from job names.

```mermaid
flowchart LR
    C[Commit or merge request] --> P[Pipeline]
    P --> V[Stage validate]
    V --> T[Stage test]
    T --> K[Stage package]
    K --> D[Stage deploy]
    V -. contains .-> J1[Job lint]
    T -. contains .-> J2[Job unit_test]
    K -. contains .-> J3[Job package]
    D -. contains .-> J4[Job deploy]
    J1 --> R[Runner executes job]
    J2 --> R
    J3 --> R
    J4 --> R
```

The diagram illustrates a simple stage-based flow. A real pipeline can have multiple jobs per stage, jobs running in parallel, or dependency branches created by `needs`.

## 2. Find and Identify the Right Pipeline

In the GitLab project UI, open **Build > Pipelines** (the menu name or location may vary slightly depending on the GitLab version and UI layout). This list shows the project's pipelines. Use branch or status filters when the list contains many runs.

Before opening a result, verify the following information:

| Information | What to check |
|---|---|
| Status | Did the pipeline succeed, fail, or is it running or waiting? |
| Branch or tag | Which branch or tag is the pipeline running on? |
| Commit | Which commit is the pipeline attached to? Match the short SHA with the change you are inspecting. |
| Trigger source | Did the pipeline come from a push, merge request, schedule, manual action, or another pipeline? |
| Start time and duration | When did the pipeline start and how long did it take? Is it unusual compared to previous runs? |
| Triggerer | Who or what agent initiated the run? This helps with traceability when needed. |

A branch can have multiple consecutive pipelines. Picking the latest pipeline is not always right: for instance, a merge request may have its own pipeline while the source branch also has a pipeline from a push. Check the commit SHA and trigger source to make sure you are looking at the right run.

When you open a pipeline, GitLab displays the stages along with the jobs belonging to each stage. Each job has its own status. Select a job name to open that job's details page and log. If the pipeline was created from a merge request, inspect the link to the merge request and associated commit to place the result in the right context.

## 3. Read Pipeline and Job Statuses

Pipeline status is the aggregate result of the run. Job status describes the state of a specific task. These two levels are related but not synonymous: one job can succeed while another job is still running or has failed.

Common statuses include:

| Status | How to interpret | What to check |
|---|---|---|
| `created` | The pipeline or job has been created but has not started executing yet. | Launch conditions and the next scheduling step. |
| `pending` | The job is waiting for a runner to pick it up. | Is a runner active, does it have matching tags, is it allowed to run on this branch or project, and does it have capacity? |
| `preparing` | The runner is preparing the execution environment. | Executor, image, or runner environment initialization time. This status may appear at the job level in the UI. |
| `waiting_for_resource` | The job is waiting for a locked resource, usually related to `resource_group`. | Whether another job is currently holding that resource. |
| `running` | The job or pipeline is currently executing. | Which job is running, whether the log continues updating, and how long the current step is taking. |
| `success` | Required jobs completed successfully. | Also check artifacts and the target environment if the goal is packaging or deployment. |
| `failed` | At least one required job failed. | Open the failed job and locate the first meaningful error in the log. |
| `canceled` | The run was canceled, by a user or an automated mechanism. | Identify who or what condition canceled the pipeline; check if any external side effects already occurred. |
| `skipped` | The task was not executed, usually due to configuration conditions or dependencies. | Check `rules`, branch conditions, pipeline source, and `needs` relationships. |
| `manual` | The task is waiting for an authorized user to trigger it manually. | Check the manual trigger button and `allow_failure` configuration. |
| `scheduled` | The pipeline is scheduled to run at a later time. | Check the schedule and expected execution time. |

Not every GitLab version or screen presents all statuses in the same place. Some statuses describe a job's preparation or resource-waiting steps; the overview screen may display only the pipeline's aggregate status.

### Aggregate status does not replace inspecting individual jobs

Suppose a pipeline has three stages: `validate`, `test`, and `package`. If the `lint` job succeeds but `unit_test` fails, the pipeline will fail even though one job succeeded. If `package` has not started, that is the consequence of the previous stage not completing under the dependency flow.

Some configurations allow a job to fail without failing the pipeline by using `allow_failure: true`. This is useful for optional checks or non-mandatory steps, but it means a pipeline status of `success` does not necessarily prove every job passed. Open the job list and check which jobs are marked to allow failure.

Jobs with `when: manual` also need to be read alongside `allow_failure`. An optional manual job may not have run while the pipeline is still considered successful. A required manual job can keep the pipeline waiting until it is run. When explicit behavior is needed, declare `allow_failure` explicitly instead of relying on defaults, as default values can vary depending on where `when: manual` is declared.

## 4. Read a Job's Details Page and Log

Select a job on the pipeline page to view its details. Depending on the GitLab version, this page typically shows the job name, stage, status, start and finish times, duration, executing runner, and links to the corresponding pipeline or commit.

The log lets you reconstruct the execution sequence. A job usually contains the following sections:

1. **Runner and executor preparation:** the runner picks up the job and prepares the environment or container image. Errors here usually involve the runner, image, registry access permissions, or execution environment.
2. **Fetching source code:** the runner fetches the source code for the commit the pipeline represents. If an error appears at this step, check repository access permissions, tokens, and connectivity.
3. **Restoring cache or downloading artifacts:** the job may fetch data saved from previous runs or download artifacts passed through the pipeline. Errors here usually relate to paths, access permissions, cache configuration, or missing artifacts.
4. **Running script:** commands in `before_script` and `script` are executed. This is where errors from build, test, packaging, or deployment commands typically appear.
5. **Uploading artifacts and saving cache:** the runner saves files declared in `artifacts` or `cache`. A job can finish its script and still report an error if the upload step fails.
6. **Cleanup:** the runner tears down the environment and reclaims resources after the job.

Log sections may be collapsible or color-coded to distinguish commands from outputs. Expand the relevant section, read chronologically, and pay attention to when commands start, command output, exit codes, and error messages. A final line like `Job failed` is usually just the summary; the root cause may lie many lines higher.

### How to find the root cause in logs

When a job fails, follow these steps in order:

1. Confirm the right job and commit. Read the stage name, runner, and duration to understand the scope of the issue.
2. Find the first error message that explains why the job stopped, such as command not found, test failure, permission denied, image pull failure, or timeout.
3. Read the lines immediately before and after the error. They usually show which command was running, what parameters were passed, and which steps had already completed.
4. Cross-reference the error with the job configuration in `.gitlab-ci.yml`: `script`, `rules`, `tags`, `timeout`, `artifacts`, `cache`, `needs`, and relevant variables.
5. Determine whether the error belongs to source code, pipeline configuration, the runner, an external service, or input data.
6. Only retry when there is reason to believe the error is transient and rerunning is safe. If the error comes from unfixed source code or configuration, retrying usually repeats the same result.

For example, a log might end with `ERROR: Job failed: exit code 1`. This line indicates that a process returned a non-zero exit code, without pointing to the cause. If a few lines earlier it reads `test_user_login ... FAILED`, inspect the test results and related changes. If the log indicates it could not pull a container image, check the registry, image name, access permissions, and runner connectivity instead of editing tests.

## 5. Example: Reading the Result of a Simple Pipeline

Consider the following illustrative configuration. The pipeline runs a code check, tests, artifact packaging, and then waits for a user to trigger staging deployment:

```yaml
stages:
  - validate
  - test
  - package
  - deploy

lint:
  stage: validate
  script:
    - echo "Checking source files"

unit_test:
  stage: test
  script:
    - echo "Running unit tests"

package_app:
  stage: package
  script:
    - mkdir -p dist
    - echo "sample package" > dist/build.txt
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

deploy_staging:
  stage: deploy
  script:
    - echo "Deploying to staging"
  environment:
    name: staging
  when: manual
  allow_failure: true
```

When opening the corresponding pipeline, read the results stage by stage:

- `lint` belongs to `validate`. If this job is pending, check the runner and tags before inspecting code-check content.
- `unit_test` runs only after the `validate` stage completes under the default stage configuration. If it fails, open the log to find the first failing test.
- `package_app` creates the `dist/` directory and declares it as an artifact. In the log, confirm the script finished and the artifact upload step succeeded. Then check the artifacts section on the job page to ensure the file was saved.
- `deploy_staging` is an optional manual job in this example because it has `allow_failure: true`. The pipeline can succeed even if this job has not been run. When deployment is needed, an authorized user selects the action to run the job and monitors the log of that deployment run.

The example uses `echo` commands to clarify the observation workflow; it does not represent an actual build or deployment process. In a real project, replace the illustrative commands with appropriate build, test, and deployment tools.

## 6. Distinguish Pipeline Errors, Job Errors, and Runner Issues

A pipeline failure can originate from several different layers. The table below helps choose a starting point when investigating:

| Symptom | Possibilities to check | Initial troubleshooting action |
|---|---|---|
| Job stays in `pending` for a long time | No matching runner, runner paused/offline, mismatched tags, runner not allowed on branch, or runner out of job capacity. | Check job tags, runner status and scope, permission to run on protected branches, and concurrency limits. |
| Job waiting in `waiting_for_resource` | A resource with the same `resource_group` is currently being used by another job. | Check which job is holding the resource and the order of deployment runs. |
| Job is `running` but log stops updating | A command is waiting, process is hung, external service connection is slow, or runner encountered an issue. | Check the last log line, duration, timeout, and dependent service status. |
| Job fails during preparation | Unable to pull image, unable to initialize executor, or runner cannot access required resources. | Read the runner preparation section; check the image, registry, permissions, and runner configuration. |
| Job fails in `script` | Command returned an error exit code, tests failed, missing dependencies, or wrong environment variables. | Identify the first failing command; reproduce in an equivalent environment and check job configuration. |
| Job succeeds but artifact is missing | `paths` does not match file location, upload step failed, or artifact expired. | Read the artifact upload section, check paths relative to the working directory, and check `expire_in`. |
| Job is `skipped` | `rules` did not match the pipeline source or branch, or dependency conditions prevented the job from running. | Verify `rules` conditions, `CI_*` variables, pipeline source, and `needs`. |
| Pipeline succeeds but deployment did not happen | Deployment job is manual or not included in that pipeline's execution flow. | Open the `deploy` stage, check the job status, and check manual conditions. |

In particular, **pending does not mean the script has an error**: the job has not even been executed by a runner yet. Conversely, a job staying `running` for a long time does not automatically prove the runner is broken; a command might be waiting on a service or a long-running task. Use the logs and runner details to tell them apart.

## 7. Inspect Artifacts, Cache, and Sensitive Information

Both artifacts and cache can appear in logs, but they serve two different purposes:

- **Artifacts** store job outputs for users to download, for other jobs to consume, or to retain results such as test reports and build packages. `artifacts:paths` specifies which files or directories to keep; `expire_in` sets the retention period if configured.
- **Cache** helps reuse data across runs, usually to reduce dependency download times. Cache may be shared across runners or separated by key and configured policy; do not use cache as guaranteed storage for a build's output.

When a job needs another job's output, verify that the artifact-producing job succeeded, the artifact paths are correct, and artifact downloading is configured appropriately. If the job succeeded but the file is missing, check the upload step in the log and verify the retention period. For cache, a cache miss is not necessarily an error: the job may just have to download dependencies again. Determine whether cache is a hard requirement for the task or purely a performance optimization.

Job logs can be viewed by users with appropriate project access. GitLab supports masking certain variables marked as masked, but logs should never be treated as a safe place to print secrets. Avoid using `echo` or debug commands to output tokens, passwords, private keys, or the entire environment. If you suspect a secret has appeared in a log, follow your project's secret revocation or rotation process and restrict log access according to internal policy.

## 8. Quick Pipeline Inspection Workflow

When you receive a notification that a pipeline failed or stalled, follow this sequence:

1. **Identify the run:** open the right project, branch, or merge request; match the commit SHA and trigger source.
2. **Read overall status:** determine whether the pipeline is pending, running, success, failed, canceled, or waiting for manual action.
3. **Isolate the job:** locate the failed, long-pending, or skipped job; note the stage and runner involved.
4. **Read the log:** find the last completed step and the first error explaining why it stopped; check exit codes and surrounding context.
5. **Cross-reference configuration:** review `rules`, `needs`, `tags`, `script`, `timeout`, artifacts, cache, and relevant environment variables.
6. **Verify output results:** inspect artifacts, test reports, or deployment environments if the pipeline reached those steps.
7. **Choose an action:** fix the root cause and trigger a new run, retry when the failure is transient and safe to rerun, or trigger a manual job when required by the workflow.

When reporting an incident to the team, provide the pipeline URL, branch, commit SHA, pipeline ID, job ID, status, runner, timestamp, and relevant log excerpt. Summarize the failing command or step and what you have already checked. Never include tokens, passwords, or secret values in incident reports.

## 9. Self-Check

**Scenario 1:** A pipeline is `pending` and has no execution log lines yet. What should you check first?

Answer: check whether a runner is available and matches the job, including tags, active status, permission to run on the branch or project, and capacity to accept more jobs. Because no runner has executed the job yet, reading `script` is not the first investigation step.

**Scenario 2:** The `lint` job succeeds, `unit_test` fails, and the pipeline reports `failed`. Why?

Answer: pipeline status aggregates job results. One passing job does not offset a failing required job. Open the `unit_test` log to find the failing test or command.

**Scenario 3:** The pipeline reports `success`, but the deployment job has status `manual`. Can that happen?

Answer: yes. If the manual job is optional, for instance configured with `allow_failure: true`, the pipeline can succeed even though the job has not run. Inspect the status and configuration of the deployment job before concluding the application was released.

**Scenario 4:** The build packaging job succeeds, yet no downloadable file is found. Where do you check?

Answer: inspect the artifact upload step in the log, match `artifacts:paths` against where the file was created, and check `expire_in`. A successful job script does not automatically guarantee the file was saved as an artifact.

By reading pipeline status, individual job statuses, and logs in the proper context, you can pinpoint where a run stopped, which layer needs investigation, and what outputs were generated. This provides the basis for systematically inspecting GitLab CI/CD pipelines before deciding to retry, adjust configuration, or proceed with a release.
