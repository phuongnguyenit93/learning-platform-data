# GitLab Predefined Variables and Usage Contexts

When a pipeline runs, GitLab automatically provides many variables containing information about the commit, branch, tag, project, pipeline, job, runner, and deployment environment. These are called **predefined CI/CD variables**. They allow a single `.gitlab-ci.yml` file to work across multiple projects and pipeline types without having to redeclare information GitLab already knows.

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, learners use jobs, stages, rules, and runners to automate building, testing, packaging, and deployment. Knowing which variables exist at which time and in which pipeline types helps write accurate conditions, name artifacts consistently, distinguish merge requests from pushes, and avoid relying on variables that have not been created yet.

## 1. What are predefined variables?

Predefined variables are environment variables automatically created by GitLab for CI/CD. You can use them in `.gitlab-ci.yml` and job scripts without declaring them using the `variables` keyword.

For example:

```yaml
show_context:
  stage: test
  script:
    - 'printf "Project: %s\n" "$CI_PROJECT_PATH"'
    - 'printf "Commit: %s\n" "$CI_COMMIT_SHORT_SHA"'
    - 'printf "Pipeline: %s\n" "$CI_PIPELINE_IID"'
    - 'printf "Job: %s\n" "$CI_JOB_NAME"'
```

When the job runs, GitLab provides values matching the current project, commit, pipeline, and job. The same configuration can run across multiple branches or projects without manually replacing the project name or commit.

Predefined variables usually start with `CI_`; some use the `GITLAB_` prefix. Not every variable is present in every pipeline. A variable may appear only when:

- The pipeline runs from a specific source, such as a merge request, tag, or schedule.
- The job declares a keyword such as `environment`, `parallel`, or `image`.
- A Runner has picked up the job and started executing.
- The instance has a corresponding feature or integration enabled.

The official list is updated by GitLab per version. Use the [Predefined CI/CD variables reference](https://docs.gitlab.com/ci/variables/predefined_variables/) to check the description and availability conditions of each variable before depending on it.

## 2. Three availability stages of variables

GitLab divides predefined variables into three groups based on when their values become available. This is the most important point when using variables in `include`, `workflow`, `rules`, and scripts.

| Stage | When available | Where it can be used |
| --- | --- | --- |
| **Pre-pipeline** | Before GitLab creates the pipeline | Can be used in `include:rules`; can also be used in pipeline and job configuration where appropriate. |
| **Pipeline** | While GitLab is creating the pipeline | Can be used in job `rules` to decide which jobs are added to the pipeline. |
| **Job-only** | When the Runner picks up the job and starts running | Used in job scripts and corresponding execution contexts; cannot be used to decide `workflow`, `include`, or `rules`. |

### Pre-pipeline

Pre-pipeline variables are available before GitLab creates the pipeline. This is the only group that can be used in `include:rules` to select which configuration files to load.

Some examples:

- `CI_PIPELINE_SOURCE`: how the pipeline was triggered.
- `CI_COMMIT_BRANCH`: branch name in a branch pipeline.
- `CI_COMMIT_TAG`: tag name in a tag pipeline.
- `CI_DEFAULT_BRANCH`: default branch name.
- `CI_PROJECT_PATH`: project namespace and name.
- `CI_COMMIT_SHA`: commit being built.

For example, load the merge request configuration only when the pipeline is created from a merge request event:

```yaml
include:
  - local: "/ci/merge-request.yml"
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

GitLab needs to evaluate this condition before merging configurations, so any variable used here must be available from the pre-pipeline stage.

### Pipeline

Pipeline variables have values while GitLab is creating the pipeline. They can be used alongside pre-pipeline variables in job `rules` to decide whether a job appears.

For example:

```yaml
deploy_review:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "develop"'
      when: manual
  script:
    - ./scripts/deploy-review.sh
```

`CI_JOB_MANUAL` is a pipeline variable indicating that a job was started manually. If you want to create a manual job, configure `when: manual` in the rule as shown above; do not use `CI_JOB_MANUAL` to decide whether that job itself is added to the pipeline.

### Job-only

Job-only variables are only provided when the Runner picks up the job. They typically describe the specific execution or provide information needed by the script.

Examples:

- `CI_JOB_ID`: unique ID of the job.
- `CI_JOB_TOKEN`: authentication token valid while the job is running.
- `CI_JOB_URL`: URL of the job details page.
- `CI_PROJECT_DIR`: working directory containing the repository on the Runner.
- `CI_RUNNER_VERSION`: version of the Runner executing the job.
- `CI_RUNNER_ID`: ID of the Runner that picked up the job.

These variables cannot decide whether a job is added to the pipeline, because GitLab evaluates rules before the Runner starts running. For example, `CI_JOB_ID` cannot be used in `rules:if` to select a job.

### Why does distinguishing stages matter?

Suppose a team wants to load a Docker configuration only when a pipeline has a Dockerfile, and then run a build job. The file check must happen before the pipeline is created. A script running on the Runner cannot create a variable and then use that variable to change the outcome of `include:rules` or `rules` that have already been evaluated.

The workflow can be visualized as follows:

```mermaid
flowchart TD
  A["GitLab receives event"] --> B["Pre-pipeline variables"]
  B --> C["Evaluate workflow and include"]
  C --> D["Pipeline created"]
  D --> E["Pipeline variables and job rules"]
  E --> F["Runner picks up job"]
  F --> G["Job-only variables"]
  G --> H["before_script and script"]
```

## 3. Identifying pipeline sources with CI_PIPELINE_SOURCE

`CI_PIPELINE_SOURCE` indicates how the pipeline was created. It is a pre-pipeline variable and is commonly used in `workflow:rules`, `include:rules`, or `rules:if`.

Some common source values:

| Value | Context |
| --- | --- |
| `push` | Pushing commits to a branch or pushing a tag. |
| `merge_request_event` | Pipeline created or updated for a merge request; also used as the source for merged results pipelines and merge trains. |
| `schedule` | Pipeline run on a schedule. |
| `web` | User selects New pipeline in the GitLab UI. |
| `api` | Pipeline created via the Pipelines API. |
| `trigger` | Pipeline created using a trigger token. |
| `pipeline` | Multi-project pipeline triggered from another project. |
| `parent_pipeline` | Child pipeline triggered from a parent pipeline. |
| `chat` | Pipeline created using a GitLab ChatOps command. |
| `webide` | Pipeline created from the Web IDE. |
| `external` | Pipeline triggered by a CI service external to GitLab. |
| `external_pull_request_event` | External pull request pipeline, such as a pull request from GitHub. |

The source value is a string, so compare it explicitly:

```yaml
unit_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
  script:
    - ./scripts/test.sh
```

The job above is added to merge request pipelines or push pipelines. It is not automatically added to pipelines created from the Web UI, API, schedule, or trigger.

A common mistake is checking `CI_COMMIT_BRANCH` alone to conclude that a pipeline is a push pipeline. This variable can also exist in a scheduled pipeline running on a branch. If the requirement is to run only on a push event, combine both conditions:

```yaml
branch_push:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./scripts/verify.sh
```

Similarly, a schedule can be configured to run on a tag. If you only want to handle pushed tags, use both `CI_PIPELINE_SOURCE == "push"` and `CI_COMMIT_TAG`.

## 4. Commit, branch, and tag variables

Variables in this group help identify the source code that the pipeline is processing.

| Variable | Meaning and context |
| --- | --- |
| `CI_COMMIT_SHA` | Full SHA of the commit being built. |
| `CI_COMMIT_SHORT_SHA` | First eight characters of the commit SHA. |
| `CI_COMMIT_REF_NAME` | Name of the branch or tag being built. |
| `CI_COMMIT_REF_SLUG` | Ref name lowercased, with invalid characters replaced by hyphens and truncated to 63 bytes. |
| `CI_COMMIT_BRANCH` | Branch name in a branch pipeline; not present in merge request pipelines or tag pipelines. |
| `CI_COMMIT_TAG` | Tag name; only present in tag pipelines. |
| `CI_COMMIT_REF_PROTECTED` | `true` if the running ref is a protected branch or protected tag. |
| `CI_COMMIT_TITLE` | First line of the commit message. |
| `CI_COMMIT_MESSAGE` | Full commit message, which may be truncated according to instance configuration limits. |
| `CI_COMMIT_TIMESTAMP` | Commit timestamp in ISO 8601 format. |
| `CI_COMMIT_BEFORE_SHA` | Previous commit SHA in a push context; may be an all-zero SHA string in cases such as MRs, schedules, the first commit, or manually run pipelines. |

Do not use `CI_COMMIT_REF_NAME` to distinguish a branch from a tag because this variable can hold either name. Use `CI_COMMIT_BRANCH` or `CI_COMMIT_TAG` for clear identification.

For example:

```yaml
build_image:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA" .
```

`CI_COMMIT_REF_SLUG` is useful when constructing image names, cache keys, or URLs because branch names can contain slashes and invalid characters. However, slugs are truncated and can collide across different refs; if you need an exact commit identifier, combine it with `CI_COMMIT_SHORT_SHA` or the full SHA.

For tag pipelines, `CI_COMMIT_TAG` can be used as the release version:

```yaml
package_release:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
```

## 5. Project and GitLab instance variables

Project and server variables tell a job which repository it is running in and which GitLab instance it connects to.

| Variable | Meaning |
| --- | --- |
| `CI_PROJECT_ID` | Unique ID of the project on the GitLab instance. |
| `CI_PROJECT_NAME` | Project name. |
| `CI_PROJECT_PATH` | Namespace/group and project name, e.g. `group/app`. |
| `CI_PROJECT_PATH_SLUG` | Slugified project path, suitable for hostnames or domains. |
| `CI_PROJECT_NAMESPACE` | Namespace containing the project. |
| `CI_PROJECT_ROOT_NAMESPACE` | Root namespace of the project. |
| `CI_PROJECT_URL` | Project URL. |
| `CI_DEFAULT_BRANCH` | Default branch name. |
| `CI_PROJECT_DIR` | Job workspace path on the Runner; job-only. |
| `CI_SERVER_URL` | Base URL of the GitLab instance. |
| `CI_SERVER_VERSION` | GitLab server version. |
| `CI_API_V4_URL` | Base URL of the GitLab REST API v4. |

For example, the default branch can be used as a deployment condition:

```yaml
deploy_production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
  script:
    - ./scripts/deploy.sh production
```

Do not hardcode the branch name `main` if projects might use a different default branch name. `CI_DEFAULT_BRANCH` helps the configuration adapt to each project.

`CI_PROJECT_DIR` is a path on the Runner machine, available only when the job starts running. Use this variable in scripts to work with files:

```yaml
inspect_workspace:
  script:
    - 'printf "Workspace: %s\n" "$CI_PROJECT_DIR"'
    - 'find "$CI_PROJECT_DIR" -maxdepth 2 -type f'
```

Do not use `CI_PROJECT_DIR` in `workflow` or `rules` because it is a job-only variable.

## 6. Pipeline and job variables

Pipeline and job variables help link logs, artifacts, reports, and specific runs.

| Variable | Meaning and availability |
| --- | --- |
| `CI_PIPELINE_IID` | Pipeline sequence number within the project scope; pipeline variable. |
| `CI_PIPELINE_ID` | Unique pipeline ID across the GitLab instance; job-only. |
| `CI_PIPELINE_URL` | URL of the pipeline details page; job-only. |
| `CI_PIPELINE_SOURCE` | Pipeline creation source; pre-pipeline. |
| `CI_PIPELINE_NAME` | Pipeline name set via `workflow:name`; pre-pipeline. |
| `CI_JOB_NAME` | Job name; pipeline variable. |
| `CI_JOB_STAGE` | Job stage; pipeline variable. |
| `CI_JOB_ID` | Unique ID of the job; job-only. |
| `CI_JOB_STATUS` | Job status while Runner stages are executing; job-only. |
| `CI_JOB_TOKEN` | Authentication token valid for the duration of the job; job-only. |
| `CI_JOB_URL` | URL of the job details page; job-only. |
| `CI_JOB_TIMEOUT` | Job timeout duration in seconds; job-only. |

An easily confused distinction is between `CI_PIPELINE_IID` and `CI_PIPELINE_ID`. IID is unique only within a single project; ID is unique across the entire GitLab instance. When naming artifacts stored within a project, IID is usually easier to read; when linking across multiple projects, the instance-wide ID is more useful.

For example:

```yaml
package:
  stage: package
  script:
    - mkdir -p dist
    - ./scripts/package.sh
    - 'printf "pipeline=%s\njob=%s\n" "$CI_PIPELINE_IID" "$CI_JOB_ID" > dist/build-info.txt'
  artifacts:
    name: "build-$CI_PIPELINE_IID-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
```

Variables are used in scripts when the job runs; `artifacts:name` is expanded by the Runner according to its own mechanism. Not every job-only variable can be used in every keyword. If you need to put a variable into `artifacts:name`, `cache:key`, `image`, or `environment:name`, check the documentation for supported locations and variable expansion mechanisms.

## 7. Merge request variables

Variables with the `CI_MERGE_REQUEST_` prefix provide merge request information. They are only available in merge request pipelines when the merge request is open. They can be used in job scripts; variables classified as pre-pipeline can be used in `include:rules`.

Some common variables:

| Variable | Meaning |
| --- | --- |
| `CI_MERGE_REQUEST_IID` | Merge request number in the current project, also the number shown in the URL. |
| `CI_MERGE_REQUEST_ID` | Unique merge request ID across the instance. |
| `CI_MERGE_REQUEST_TITLE` | Merge request title. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Source branch name. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Target branch name. |
| `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` | Project containing the source branch. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_PROTECTED` | `true` if the target branch is protected. |
| `CI_MERGE_REQUEST_LABELS` | List of labels on the merge request, if any. |
| `CI_MERGE_REQUEST_DRAFT` | `true` if the merge request is in draft state. |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Event type: `detached`, `merged_result`, or `merge_train`. |

### Detached, merged results, and merge train

`CI_MERGE_REQUEST_EVENT_TYPE` indicates the type of merge request pipeline:

- **detached:** pipeline tests the commits on the source branch. This is the standard merge request pipeline type.
- **merged_result:** pipeline tests the temporary merge result between the source branch and target branch.
- **merge_train:** pipeline runs in a merge train to test commits in the expected merge order.

Some SHAs are conditional depending on the pipeline type. For example, `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` and `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` have values in merged results pipelines; in detached merge request pipelines, these variables may be empty. `CI_MERGE_REQUEST_DIFF_BASE_SHA` provides the base SHA of the diff and can be used to understand the scope of changes.

For example, running an extra test suite for merge requests:

```yaml
mr_checks:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - 'printf "MR: !%s\n" "$CI_MERGE_REQUEST_IID"'
    - 'printf "Source: %s\n" "$CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"'
    - 'printf "Target: %s\n" "$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"'
    - ./scripts/test.sh
```

In a merge request pipeline, `CI_COMMIT_BRANCH` is not present. Use `CI_MERGE_REQUEST_*` variables to obtain the source and target branches instead of relying on `CI_COMMIT_BRANCH`.

### Merge requests from forks

Pipelines running in a fork cannot access the parent project's CI/CD variables by default. However, if an authorized user runs a merge request pipeline from a fork in the parent project, the parent project's variables may be exposed to that pipeline. Therefore, review changes in `.gitlab-ci.yml` and scripts in a merge request before running a pipeline with access to secrets.

## 8. Runner and deployment environment variables

### Runner

Runner variables are only available once a job has been picked up by a Runner:

- `CI_RUNNER_ID`: Runner ID.
- `CI_RUNNER_DESCRIPTION`: Runner description.
- `CI_RUNNER_VERSION`: GitLab Runner version.
- `CI_RUNNER_TAGS`: list of Runner tags in JSON format.
- `CI_RUNNER_EXECUTABLE_ARCH`: OS and architecture of the Runner binary; may differ from the executor environment running the job.

You can log Runner information to assist diagnostics:

```yaml
runner_info:
  script:
    - 'printf "Runner ID: %s\n" "$CI_RUNNER_ID"'
    - 'printf "Runner version: %s\n" "$CI_RUNNER_VERSION"'
    - 'printf "Runner tags: %s\n" "$CI_RUNNER_TAGS"'
```

Do not infer the exact architecture of the container or target machine solely from `CI_RUNNER_EXECUTABLE_ARCH`; the variable describes the Runner binary and may differ from the executor.

### Environment

Environment variables are only available when the job declares the corresponding `environment` metadata:

- `CI_ENVIRONMENT_ID`: environment ID.
- `CI_ENVIRONMENT_NAME`: environment name.
- `CI_ENVIRONMENT_SLUG`: normalized name suitable for URLs, DNS, or Kubernetes labels; up to 24 characters.
- `CI_ENVIRONMENT_URL`: URL if the job declares `environment:url`.
- `CI_ENVIRONMENT_TIER`: environment tier such as development, testing, staging, or production.

For example:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging
  script:
    - ./scripts/deploy.sh "$CI_ENVIRONMENT_NAME"
    - 'printf "Environment URL: %s\n" "$CI_ENVIRONMENT_URL"'
```

If a job does not declare `environment:name`, the corresponding `CI_ENVIRONMENT_*` variables may not exist. Declare `environment` explicitly if the job performs a deployment and you want GitLab to track deployments.

## 9. Registry and authentication token variables

Some predefined variables contain authentication credentials. They must be treated as secrets, even though GitLab generates and provides them automatically to the job.

| Variable | Purpose |
| --- | --- |
| `CI_REGISTRY` | GitLab Container Registry address, if the registry is enabled. |
| `CI_REGISTRY_IMAGE` | Base image path of the project. |
| `CI_REGISTRY_USER` | Username used to push images to the project's registry. |
| `CI_REGISTRY_PASSWORD` | Password valid while the job is running; has the same value as `CI_JOB_TOKEN`. |
| `CI_JOB_TOKEN` | Temporary token to authenticate with certain GitLab APIs and resources. |
| `CI_DEPLOY_USER`, `CI_DEPLOY_PASSWORD` | Deploy Token credentials if configured on the project. |

Example of logging in to the registry:

```yaml
container_build:
  stage: build
  script:
    - 'printf "%s" "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin'
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA"
```

Use `--password-stdin` to avoid placing the password directly in command-line arguments. Never print tokens, passwords, or the full environment to logs via `echo`, `env`, `printenv`, or debug traces.

`CI_JOB_TOKEN` and `CI_REGISTRY_PASSWORD` are scoped to the job lifetime. Do not use them as long-lived credentials outside the pipeline. For long-term access, choose an appropriate token type or secrets manager and restrict permissions to the minimum required.

## 10. Using predefined variables in rules and workflow

Some variables are evaluated by GitLab before the Runner executes. You can check whether a variable is defined, empty, or matches a specific value:

```yaml
rules:
  - if: '$CI_COMMIT_TAG'
```

The condition above evaluates to true when `CI_COMMIT_TAG` has a value. You can check a specific value:

```yaml
rules:
  - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Check the pipeline source:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Check if a variable is undefined or null:

```yaml
rules:
  - if: '$OPTIONAL_FLAG == null'
```

Check if a variable is defined but empty:

```yaml
rules:
  - if: '$OPTIONAL_FLAG == ""'
```

Check if a variable has a non-empty value:

```yaml
rules:
  - if: '$OPTIONAL_FLAG'
```

Note that the strings `"false"` and `"0"` are still non-empty strings. If you need to check a text-based boolean value, compare it explicitly:

```yaml
rules:
  - if: '$RUN_DEPLOY == "true"'
```

Example using `workflow:rules` to restrict pipeline types:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never
```

This configuration allows merge request pipelines and pipelines triggered by pushes to branches/tags. Other sources such as web, API, and schedule are excluded. Only use this when it matches the project's desired policy.

Not every variable available in a script can be used in rules. In particular, variables created by scripts using `export` or dotenv reports cannot decide whether a job is added to a pipeline because rules are evaluated before jobs run.

## 11. Security and usage limits

Predefined variables provide metadata and tokens to jobs, but the existence of a variable does not mean every job should be allowed to read it.

- **Do not override predefined variables.** Use custom names such as `APP_ENV`, `DEPLOY_TARGET`, or `BUILD_CHANNEL` for project configuration. Overriding system variables can make pipeline conditions and behavior unpredictable.
- **Do not put secrets in YAML.** Variables declared in the repository can be viewed by anyone with read access to the source code. Use CI/CD variables in Settings or an external secrets manager for sensitive data.
- **Do not treat Masked as a security boundary.** Masking hides values in logs when they match the required format, but malicious scripts can still exfiltrate the values.
- **Protect secrets by ref.** Use Protected variables to restrict variables to protected branches/tags. Review policies when running merge request pipelines or merged results pipelines.
- **Review pipeline changes.** Changes to `.gitlab-ci.yml` can read and send variables to external services. Review pipeline code before running jobs that have access to secrets, especially for merge requests from forks.
- **Restrict token permissions.** `CI_JOB_TOKEN` works only with certain APIs/resources and is subject to project access controls/allowlists. Do not assume the token has the same permissions as a Personal Access Token.
- **Do not log the entire environment.** Avoid `env`, `printenv`, `set -x`, and commands that print tokens when debugging.

GitLab may change variable names, availability stages, or conditions across versions. When a new variable is introduced, check the Availability column and version notes in the official documentation; do not assume older instances already support that variable.

## 12. Comprehensive example: testing merge requests, building branches, and packaging tags

Suppose a team wants to use the same `.gitlab-ci.yml` to:

- Run tests for merge requests.
- Run lint and tests on branch pushes.
- Package an image on tag pushes.
- Name the image using the ref slug and short commit SHA.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never

stages:
  - verify
  - build
  - package

merge_request_tests:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/test.sh
    - 'printf "Merge request: !%s\n" "$CI_MERGE_REQUEST_IID"'

branch_checks:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh

build_image:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA" .

package_release:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
```

Expected results:

| Event | Primary identifying variables | Jobs added |
| --- | --- | --- |
| Push commit to branch | `CI_PIPELINE_SOURCE=push`, `CI_COMMIT_BRANCH` has a value | `branch_checks`, `build_image` |
| Push tag | `CI_PIPELINE_SOURCE=push`, `CI_COMMIT_TAG` has a value | `package_release` |
| Create/update merge request | `CI_PIPELINE_SOURCE=merge_request_event`, `CI_MERGE_REQUEST_IID` has a value | `merge_request_tests` |
| Run pipeline from UI | `CI_PIPELINE_SOURCE=web` | No pipeline created because workflow does not allow it |
| Schedule | `CI_PIPELINE_SOURCE=schedule` | No pipeline created because workflow does not allow it |

If a branch has an open merge request, GitLab may create both a branch pipeline and a merge request pipeline from the same push. Real-world configurations should decide whether to run both or use `workflow` to avoid duplicate pipelines. The example above illustrates how to distinguish contexts; add a deduplication policy if the project requires it.

## 13. Troubleshooting issues related to predefined variables

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Variable is empty inside job | Variable exists only in a specific pipeline type or requires a specific keyword | Check pipeline source, branch/tag/MR, and conditions like `environment:name`. |
| `rules:if` does not match | Using a job-only variable or comparing against the wrong value | Check Availability; replace with an appropriate pre-pipeline/pipeline variable. |
| `include:rules` does not work | Using a pipeline-stage or job-only variable | Use only pre-pipeline variables in `include:rules`. |
| Branch pipeline lacks `CI_COMMIT_BRANCH` | Pipeline is actually an MR or tag pipeline | Use `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` for MRs or `CI_COMMIT_TAG` for tags. |
| Tag schedule treated as tag push | Checking only `CI_COMMIT_TAG` | Combine with `CI_PIPELINE_SOURCE == "push"`. |
| `CI_ENVIRONMENT_*` is empty | Job does not declare `environment` or lacks a URL | Check `environment:name` and `environment:url`. |
| `CI_JOB_ID` cannot be used in rules | It is a job-only variable | Use only in scripts or appropriate job contexts. |
| Token lacks API access permissions | `CI_JOB_TOKEN` is restricted by permissions and allowlist | Check supported endpoints, initiator permissions, and the job token allowlist. |

When debugging, first print non-sensitive metadata such as pipeline source, branch/tag, SHA, project path, and job name. Avoid printing the entire environment because it may contain tokens or secrets.

## 14. Checklist for choosing the right predefined variable

- [ ] Identify the pipeline type: branch push, tag push, merge request, schedule, web, API, trigger, or downstream.
- [ ] Check whether the required variable is pre-pipeline, pipeline, or job-only.
- [ ] Use pre-pipeline variables for `include:rules`.
- [ ] Use only variables available before pipeline creation in `workflow` and job `rules`.
- [ ] Do not use job-only variables in `rules`, `workflow`, or `include`.
- [ ] Use `CI_COMMIT_BRANCH` for branches, `CI_COMMIT_TAG` for tags, and `CI_MERGE_REQUEST_*` for merge requests.
- [ ] Combine with `CI_PIPELINE_SOURCE` when distinguishing pushes from schedules or other sources.
- [ ] Use `CI_DEFAULT_BRANCH` instead of hardcoding the default branch name.
- [ ] Use `CI_COMMIT_REF_SLUG` and SHA to generate safe artifact/image names.
- [ ] Check conditions for `CI_ENVIRONMENT_*`, `CI_RUNNER_*`, and token variables.
- [ ] Do not override predefined variables, do not print secrets, and review CI/CD changes before running pipelines.
- [ ] Cross-check documentation matching the exact GitLab version in use.

## 15. References

- [Predefined CI/CD variables reference](https://docs.gitlab.com/ci/variables/predefined_variables/) — list of variables, availability stages, pipeline source variables, and merge request variables.
- [CI/CD variables](https://docs.gitlab.com/ci/variables/) — variable usage, security, protected variables, and `CI_JOB_TOKEN`.
- [Where variables can be used](https://docs.gitlab.com/ci/variables/where_variables_can_be_used/) — supported locations, expansion mechanisms, and expansion stages.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — using `CI_PIPELINE_SOURCE`, predefined variables, and job selection conditions.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — `.gitlab-ci.yml` syntax and keywords that use variables.
