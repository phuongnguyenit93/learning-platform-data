# Distinguishing retrying a job from creating a new pipeline after configuration changes

When a job fails, GitLab lets you retry that job. When the **.gitlab-ci.yml** file or an included file changes, you may need to create a new pipeline so GitLab reads the updated configuration. These two actions look similar in the UI, yet produce different outcomes: retrying a job creates a new job instance inside the existing pipeline; creating a new pipeline parses the configuration anew and re-evaluates the set of jobs for the new run.

Understanding this difference prevents situations where you edit YAML yet jobs keep running the old configuration, or where you create multiple pipelines and accidentally deploy the same version repeatedly. This lesson shows how to choose the right action, explains exceptions with trigger jobs and manual jobs, and shows how to verify which configuration a pipeline is using.

## 1. GitLab freezes configuration at pipeline creation

When a pipeline is created, GitLab reads the CI/CD configuration at the selected ref and commit, processes included files, and applies workflow rules, job rules, variables, and merge rules. From that result, GitLab constructs the pipeline graph containing jobs and dependencies.

~~~text
Create pipeline
    |
    v
Read .gitlab-ci.yml and included files
    |
    v
Merge config, evaluate workflow:rules and rules
    |
    v
Build pipeline graph and jobs
    |
    +--> Run jobs
    |
    +--> Retry job: create a new job instance in the existing pipeline
    |
    +--> Create new pipeline: re-read and re-evaluate configuration
~~~

A pipeline stores the configuration resolved at creation time. When you modify configuration files afterward, jobs in the old pipeline do not automatically pick up the new configuration. This applies both to the main file and to files loaded via **include**.

Example:

1. Commit A has the **unit_tests** job running the old test command.
2. Pipeline 100 is created from commit A; GitLab stores the configuration of that run.
3. Commit B modifies the test command, adds a **security_scan** job, and updates an included file.
4. If you retry **unit_tests** in pipeline 100, the job still uses pipeline 100's configuration.
5. If you create a new pipeline from the branch pointing to commit B, GitLab reads the new configuration and can also create the **security_scan** job.

## 2. Distinguishing three commonly confused actions

| Action | What is recreated? | Configuration used | When to choose |
|---|---|---|---|
| Retry a single job | A new job instance with a new job ID. | Original pipeline configuration. | Job failed due to a transient issue or one step needs re-running. |
| Retry all failed/canceled jobs | Failed or canceled jobs are retried. | Original pipeline configuration. | Want to re-run unsuccessful steps within the same pipeline. |
| Create a new pipeline | A new pipeline with a new pipeline ID and graph. | Configuration at the selected ref/commit at creation time. | Edited YAML, includes, rules, workflow, or need an independent run. |

Retrying does not rebuild the entire pipeline graph. Already-successful jobs do not re-run when you choose to retry failed or canceled jobs. Retried jobs receive new IDs and can produce new artifacts.

Creating a new pipeline re-evaluates configuration and job-creation conditions. New jobs may appear, old jobs may no longer be created, and dependency order may change according to the current configuration.

## 3. Retrying a job in an existing pipeline

You can retry a finished job regardless of whether its final status was success, failed, or canceled, as long as the job has not been archived and the operator has appropriate permissions. GitLab requires the Developer, Maintainer, or Owner role to retry jobs.

When retrying a regular job:

- GitLab creates a new job instance with a new job ID.
- The job runs again with the same parameters and variables as the initial run.
- The job remains in the old pipeline, keeping that pipeline's ID, ref, and commit SHA.
- If the job produces artifacts, the new run generates and stores new artifacts.
- The user performing the retry becomes the user associated with the new job instance.
- Subsequent jobs that were previously skipped may be attributed to the user who initiated the retry when they run next.

### Retrying in the UI

1. Open the project and go to **Build > Pipelines**.
2. Open the pipeline containing the job to re-run.
3. In the pipeline graph, select **Run again** next to the job.
4. Open the new job instance to inspect logs, status, and artifacts.

You can also retry from the job log page or from a merge request's Pipelines tab. If multiple jobs failed or were canceled, use **Retry all failed or canceled jobs** to retry that group of jobs.

### Retrying via the Jobs API

Endpoint to retry a single job:

~~~text
POST /api/v4/projects/:id/jobs/:job_id/retry
~~~

Example:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/retry"
~~~

The API creates a new job instance. It does not create a new pipeline and does not reload the old pipeline's included files. If the goal is to apply updated configuration, use the create-pipeline endpoint instead of retrying a regular job.

## 4. Retrying all failed or canceled jobs

On the Build > Pipelines page, GitLab offers **Retry all failed or canceled jobs**. This action is useful when multiple jobs in a pipeline failed due to the same transient outage, such as a Runner interruption or an unavailable test service.

This action:

- Retries failed or canceled jobs in the selected pipeline.
- Keeps the pipeline ID and that pipeline's frozen configuration.
- Does not recreate jobs excluded by rules when the pipeline was created.
- Does not automatically add new jobs declared in a later YAML version.
- Does not re-run jobs that already succeeded just because you retried the failed group.

For example, pipeline 200 was created before the team added the **license_scan** job. Later, two test jobs failed and you updated YAML to add **license_scan**. Retrying all failed/canceled jobs on pipeline 200 only re-runs the failed jobs; **license_scan** does not appear in pipeline 200. Create a new pipeline from the updated configuration to include that job.

## 5. Creating a new pipeline to load current configuration

When you need to test changes to CI configuration, create a new pipeline on the appropriate ref. GitLab will read the configuration at the ref's current commit, reload included files, and evaluate pipeline creation conditions.

In the UI:

1. Commit configuration changes to the target branch or tag.
2. Open **Build > Pipelines**.
3. Select **New pipeline**.
4. Choose the correct branch or tag.
5. Enter pipeline variables or inputs if required by the configuration.
6. Create the pipeline and inspect the new graph.

Creating a new pipeline produces a new pipeline ID. If the branch has newer commits, the pipeline runs against the branch's latest commit at creation time. If you want to test a specific configuration version, use a branch or tag pointing to that commit and verify the SHA shown in the pipeline.

### Creating a new pipeline via the Pipelines API

Endpoint to create a pipeline:

~~~text
POST /api/v4/projects/:id/pipeline
~~~

Example creating a pipeline for the `main` branch:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --form "ref=main" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline"
~~~

The Pipelines API also supports passing variables or inputs. For inputs, the project must declare the corresponding schema:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"inputs":{"environment":"staging","run_smoke_tests":true}}' \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline?ref=main"
~~~

The API creates a new pipeline rather than retrying jobs from an old pipeline. Pipelines API inputs are officially supported starting in GitLab 18.1; check your instance version if compatibility with older GitLab releases is required.

## 6. How are included files reprocessed?

GitLab processes includes at pipeline creation time. Behavior differs between retrying a job and creating a new pipeline:

| Change | Retrying a regular job | Creating a new pipeline |
|---|---|---|
| Editing `.gitlab-ci.yml` in another commit | Does not pick up new configuration. | Reads the file at the selected ref's commit. |
| Editing an `include:local` file in the repository | Does not re-read. | Reads the file in the selected commit. |
| Editing an `include:project` file on a moving ref | Does not re-read. | Reloads the file per the declared include ref. |
| Editing an `include:remote` file | Does not re-read. | Reloads subject to remote include caching rules if enabled. |
| Changing `rules` or `workflow:rules` | Does not re-evaluate. | Re-evaluates when creating the new pipeline. |

By default, GitLab does not reload included files when retrying a job. When creating a new pipeline, includes are reloaded. However, **include:remote** may serve cached content until TTL expiration if remote include caching is enabled. If using **include:integrity**, GitLab checks integrity on every pipeline run even when content is cached.

For **include:project**, pin the ref to a managed branch/tag or commit rather than relying on a freely changing branch. For critical release configurations, fixed tags or commits help pinpoint the exact template version used.

## 7. Important exception: retrying a trigger job

A trigger job is a job that creates a downstream pipeline using **trigger:project** or **trigger:include**. When you retry a trigger job, GitLab creates a new downstream pipeline.

This is an exception compared to retrying a regular job:

- The retried trigger job still belongs to the old parent pipeline.
- A new downstream pipeline is created at retry time.
- The downstream pipeline uses the configuration present at retry time, which may differ from the previous run's downstream configuration.
- The new downstream pipeline is associated with the user who initiated the retry.

Example:

~~~text
Time T1
  Parent pipeline 300
    trigger_deploy
      -> Child pipeline 410 uses deploy.yml version A

Later deploy.yml is updated to version B

Time T2
  Retry trigger_deploy in parent pipeline 300
    -> Child pipeline 411 uses deploy.yml version B
~~~

Parent pipeline 300 still keeps the configuration resolved when it was created. Retrying the bridge job only creates a new downstream pipeline; it does not change the entire parent graph.

This is helpful when a child pipeline fails due to a configuration error in a downstream project and you have already fixed the child file. You can retry the trigger job to spawn a new child using the current configuration. Before doing so, verify the branch/ref the trigger job points to and confirm the updated configuration is committed in the right place.

Retrying a regular test job in the parent does not create a new child pipeline and does not reload parent configuration. Verify the job type before selecting Run again.

## 8. Manual jobs, manual variables, and job inputs

Manual jobs have an additional distinction: users can enter custom variables when running the job. When retrying a manual job, you can reuse the entered values or choose **Retry job with modified values** to change them.

Manually entered values can override variables of the same name declared in CI/CD settings or YAML. GitLab expands overridden variables and does not apply masking to values entered this way. Users with permission to view and retry the manual job can also see previously entered variables. Therefore, never enter passwords, tokens, or secrets into manual job forms.

For typed parameters needing validation, use **job inputs** if supported by your GitLab version. Inputs help constrain values such as environment, version, or replica count. They are better suited than free-form variables for manual operations requiring bounded choices.

Job inputs were introduced in GitLab 18.10 and require GitLab Runner 18.9 or later. They support **string**, **number**, **boolean**, or **array** types; each input must have a default value and can declare **options** or **regex** to validate values.

Example declaring a manual job with inputs:

~~~yaml
deploy_staging:
  when: manual
  inputs:
    target_env:
      default: staging
      options: [staging, production]
    replicas:
      type: number
      default: 3
  script:
    - ./deploy.sh
~~~

Job inputs are not environment variables. Reference them using job input expression syntax in supported keywords; do not read them using shell variable syntax like **$TARGET_ENV**. When retrying, users can keep previous values or select **Retry job with modified values** to enter new values validated by GitLab.

### Distinguishing parameter changes from configuration changes

| What you want to change | How to handle |
|---|---|
| Re-run the same job with the same values | Retry job. |
| Re-run a manual job with different entered values | Retry manual job with modified values or job inputs. |
| Change `script`, `image`, `stage`, or `rules` | Commit updated configuration and create a new pipeline. |
| Change included files | Create a new pipeline to reload includes. |
| Change input defaults or schema | Create a new pipeline to use the current schema. |

A manual job can be optional or blocking. If the job is a mandatory approval step, check the pipeline's blocked status and user permissions before retrying or creating another pipeline.

The Jobs API supports passing **job_inputs** when retrying a job starting in GitLab 18.10:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"job_inputs":{"environment":"production","replicas":10}}' \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/retry"
~~~

The retry API still creates a new job instance inside the existing pipeline; **job_inputs** only changes the parameters of the retried job, without reloading pipeline configuration.

## 9. Retrying a job does not guarantee identical external inputs

GitLab preserves pipeline configuration and regular job parameters/variables on retry. However, a job may depend on external resources that change over time:

- A Docker image tag like **latest** may point to a different image.
- A package repository may publish a newer version if dependencies are not locked.
- APIs, databases, or test services may change data.
- A secret manager may issue a new secret version when the job re-runs.
- Upstream job artifacts may have expired or been regenerated.

If reproducibility is required, pin images by digest or immutable version, commit lockfiles, record artifact versions, and retain release input metadata. Retrying with the same configuration does not mean external environments are immutable.

A retry can also produce new artifacts. If a deploy job consumes artifacts from an upstream job, verify which job was retried and which artifact is being used. Never assume artifacts from a previous run remain untouched after retrying a job.

## 10. Workflow for choosing an action after configuration changes

Follow this workflow to avoid retrying the wrong pipeline:

1. **Identify the failure.** If the failure was caused by a transient Runner, network, or service issue, consider retrying the job.
2. **Check for configuration changes.** Inspect commits to `.gitlab-ci.yml`, included files, rules, variables, and job inputs.
3. **Identify the job type.** Regular jobs, manual jobs, and trigger/bridge jobs behave differently on retry.
4. **Verify ref and commit.** Confirm which SHA the old pipeline uses and which ref holds the configuration change.
5. **Select the action.** Retry job for the same configuration; create a new pipeline for new configuration; retry a trigger job when a new downstream pipeline is needed.
6. **Check permissions and side effects.** Especially for deploy, publish, migration, or `resource_group` jobs.
7. **Verify the outcome.** Compare pipeline ID, job ID, commit SHA, status, and graph afterward.

### Decision examples

| Scenario | Recommended action | Reason |
|---|---|---|
| Test failed due to Runner disconnect, YAML unchanged | Retry job | Need to re-run the failed step in the same pipeline. |
| Updated test command in `.gitlab-ci.yml` | Create a new pipeline | Job retry still uses the old configuration. |
| Added a `security_scan` job to rules | Create a new pipeline | Old pipeline does not automatically add new jobs. |
| `include:project` file was updated on the target ref | Create a new pipeline | Includes are reloaded on pipeline creation. |
| Child pipeline failed and child file was fixed | Retry trigger job | Creates a new child pipeline with current downstream configuration. |
| Manual deploy needs a different entered environment | Retry manual job with modified values or job inputs | Job parameters change without altering graph configuration. |
| Want to re-run all failed tests after an infrastructure outage | Retry all failed/canceled jobs | Preserves the original pipeline graph and configuration. |
| Want to test the whole pipeline with updated rules | Create a new pipeline | GitLab must re-evaluate conditions and build a new graph. |

## 11. Verifying pipelines and jobs after re-running

To confirm the action created the intended type of run, check:

| Field | Used to verify |
|---|---|
| Pipeline ID | Distinguishes the old pipeline from a new pipeline. |
| Job ID | Identifies job instances before and after retry. |
| Commit SHA | Confirms source code and configuration bound to the pipeline. |
| Ref | Confirms the selected branch or tag. |
| Pipeline source | Identifies push, web, API, schedule, trigger, or downstream pipeline. |
| Created at | Shows when the pipeline and job were created. |
| Job graph | Shows which jobs are present, skipped, or no longer created. |
| Include reference | Identifies the ref/commit of templates loaded at pipeline creation. |

On the pipeline page, open job details to inspect logs and metadata. If you created a new pipeline, confirm the pipeline ID changed and the commit SHA is right. If you retried a regular job, confirm the pipeline ID stayed the same while the job ID is new. If you retried a trigger job, confirm a new downstream pipeline ID appeared in the parent graph.

CI Lint validates the current configuration before creating a new pipeline. It does not alter the stored configuration of an existing pipeline and does not prove that a retried job is using updated YAML.

## 12. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Edited YAML yet retried job still runs old command | Job belongs to a pipeline created before the configuration changed. | Create a new pipeline from the ref containing the updated configuration. |
| New job does not appear after Retry all failed/canceled | Retry only re-runs failed jobs without re-evaluating the pipeline graph. | Create a new pipeline so GitLab applies current rules and job definitions. |
| Updated include file is not picked up | Job retry does not reload includes. | Create a new pipeline; check remote include cache if using `include:remote`. |
| Retrying trigger job creates another child pipeline | Expected behavior for trigger jobs. | Verify the new child pipeline ID, ref, and downstream config at retry time. |
| New pipeline still uses unexpected config | Pipeline was created from a different ref or include points to an older ref. | Check commit SHA, include ref, and template version. |
| Retried job runs yet artifacts differ | Job generated new artifacts or external inputs changed. | Pin dependencies/images and inspect run artifacts and metadata. |
| Retried manual job uses unexpected values | User selected modified values or entered override variables. | Check value history, use validated inputs, and never enter secrets manually. |
| API retry returns an error | Wrong job ID, archived job, or token lacks permission. | Check project ID, job ID, archive status, and Developer/Maintainer/Owner role. |
| New pipeline runs twice for one commit | Both push pipeline and MR pipeline created due to workflow/rules. | Inspect `workflow:rules` and conditions preventing duplicate pipelines. |
| Repeated deploys mutate the environment | Retry or new pipeline runs a non-idempotent deploy job. | Use environment protection, `resource_group`, freshness checks, and repeatable deploy scripts. |

## 13. Hands-on exercise

Create a test repository with two configuration versions:

**Version A**

~~~yaml
stages:
  - test

unit_tests:
  stage: test
  script:
    - echo "Configuration A"
~~~

**Version B**

~~~yaml
stages:
  - test

unit_tests:
  stage: test
  script:
    - echo "Configuration B"

security_scan:
  stage: test
  script:
    - echo "New security scan job"
~~~

Steps:

1. Commit Version A and create pipeline P1.
2. Retry the **unit_tests** job in P1; confirm the log still displays **Configuration A**, the pipeline ID is unchanged, and the job ID is new.
3. Commit Version B and create pipeline P2; confirm P2 includes **security_scan** and logs **Configuration B**.
4. In P1, retry all failed/canceled jobs (you can include a deliberately failing test job in the test environment); confirm P1 does not automatically add **security_scan**.
5. Create an included file in the project or a second test project. Create a pipeline, modify the included file, then retry a job; confirm regular jobs do not reload includes.
6. Create a new pipeline and confirm includes reload per the current ref.
7. Create a parent pipeline with a trigger job invoking a child pipeline. Run it once, update the child file, then retry the trigger job and confirm the new child pipeline uses the current configuration.
8. Create a manual job with a staging/production environment input; run and retry it with another valid input, observing job history.
9. Record pipeline ID, job ID, commit SHA, ref, configuration, artifacts, and initiator for each operation.

Do not use real production deployment jobs in this exercise. If you need to test deployment behavior, use a script that only prints the target environment.

## 14. Self-check

- [ ] I can explain why GitLab freezes configuration at pipeline creation time.
- [ ] I can distinguish retrying one job, retrying all failed/canceled jobs, and creating a new pipeline.
- [ ] I know retrying a regular job preserves pipeline ID and creates a new job ID.
- [ ] I know retrying a regular job does not reload included files.
- [ ] I know creating a new pipeline re-evaluates configuration and rules.
- [ ] I understand retrying a trigger job creates a new downstream pipeline with configuration at retry time.
- [ ] I know manual jobs can be retried with modified values and understand the risks of unmasked variables.
- [ ] I know when to use job inputs instead of manually entered variables.
- [ ] I know how to use the Jobs API to retry a job and the Pipelines API to create a new pipeline.
- [ ] I verify commit SHA, ref, pipeline ID, job ID, and pipeline graph after actions.
- [ ] I consider that artifacts, dependencies, images, and external resources can change between retries.
- [ ] I protect deployment jobs from unintended repeated execution during retries or new pipelines.

## References

- [GitLab Docs: CI/CD Jobs — Retry jobs](https://docs.gitlab.com/ci/jobs/#retry-jobs)
- [GitLab Docs: A CI/CD job does not use newer configuration when run again](https://docs.gitlab.com/ci/jobs/job_troubleshooting/)
- [GitLab Docs: CI/CD YAML syntax reference — include](https://docs.gitlab.com/ci/yaml/#include)
- [GitLab Docs: Jobs API — Retry a job](https://docs.gitlab.com/api/jobs/#retry-a-job)
- [GitLab Docs: Pipelines API — Create a new pipeline](https://docs.gitlab.com/api/pipelines/#create-a-new-pipeline)
- [GitLab Docs: Job inputs](https://docs.gitlab.com/ci/jobs/job_inputs/)
- [GitLab Docs: Control how jobs run](https://docs.gitlab.com/ci/jobs/job_control/)
