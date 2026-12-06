# Merge Request Pipelines and Their Characteristic Variables

Merge request pipelines allow teams to verify changes directly within the review workflow before merging code into the target branch. When a new commit is pushed to the source branch of a merge request, GitLab can create a dedicated pipeline for that merge request. This pipeline carries the context of the merge request, providing information about the source branch, target branch, and merge request so jobs can run the appropriate checks.

This lesson belongs to the **Pipeline Sources** chapter of the **Hands-on GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. Learners will identify the `merge_request_event` source, configure `rules` and `workflow: rules`, use merge-request-specific variables, distinguish merge request pipelines from branch pipelines and merged results pipelines, and understand the protection requirements when handling merge requests from forks.

## 1. What is a merge request pipeline?

A merge request pipeline is a pipeline created to verify proposed changes in a merge request. GitLab can create this pipeline when:

- A new merge request is created from a source branch that already has commits.
- A new commit is pushed to the source branch of an open merge request.
- A user selects **Run pipeline** in the **Pipelines** tab of the merge request.

The pipeline appears with a `merge request` label in the pipeline list. It helps reviewers see build, test, and verification results directly associated with the proposed changes.

The pipeline source is represented by the `CI_PIPELINE_SOURCE` variable. For a merge request pipeline, the value is:

```text
merge_request_event
```

This is a key distinction from branch pipelines created by pushes, which have `CI_PIPELINE_SOURCE` equal to `push`. A single push to a source branch that has an open merge request can trigger both a branch pipeline and a merge request pipeline if the configuration allows both. Therefore, the team must proactively define which pipeline type should run.

## 2. Configuring GitLab to create merge request pipelines

To trigger merge request pipelines, the root `.gitlab-ci.yml` file of the project must have job `rules` or `workflow: rules` matching the condition:

```yaml
$CI_PIPELINE_SOURCE == "merge_request_event"
```

There are two common approaches.

### Approach 1: Using job-level rules

Each job that needs to run in a merge request pipeline declares its own condition:

```yaml
stages:
  - verify

lint_mr:
  stage: verify
  image: alpine:3.20
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Check formatting for merge request"

unit_tests_mr:
  stage: verify
  image: alpine:3.20
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run unit tests for merge request"
```

GitLab evaluates `rules` at pipeline creation time, from top to bottom. When a rule matches, the job is included in or excluded from the pipeline depending on that rule's configuration. If no rule matches, the job is not added to the pipeline.

This approach works well when a project has multiple pipeline types and each job has a different run schedule. For example, merge request verification jobs run only in merge request pipelines, while release build jobs run only on the default branch or tags.

### Approach 2: Using workflow: rules

If you want to restrict the entire pipeline to be created only for merge requests, you can use `workflow: rules`:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stages:
  - verify

mr_validation:
  stage: verify
  script:
    - echo "Verify changes in merge request"
```

`workflow: rules` is evaluated before GitLab creates the pipeline and before evaluating individual jobs. If no rule matches, the pipeline is not created. When the rule above matches, GitLab creates a merge request pipeline and eligible jobs are included.

You must place the rule recognizing `merge_request_event` directly in the root `.gitlab-ci.yml`. Declaring that rule solely inside an `include`d file does not satisfy GitLab's configuration requirement to enable merge request pipelines.

### Which approach to choose?

| Requirement | Appropriate approach |
|---|---|
| Only certain jobs run in merge request pipelines | Job-level `rules` |
| The entire pipeline is dedicated to merge requests | `workflow: rules` |
| Both branch pipelines and merge request pipelines exist | `workflow: rules` to separate sources, then per-job `rules` |
| A job runs only when relevant files change in a merge request | Combine `rules:if` with `rules:changes` |

## 3. Using merge-request-specific variables

GitLab provides predefined variables specifically for merge request pipelines. These variables help scripts identify the merge request and access related metadata without making API calls.

Commonly used variables:

| Variable | Meaning |
|---|---|
| `CI_PIPELINE_SOURCE` | Pipeline source; has the value `merge_request_event` |
| `CI_MERGE_REQUEST_IID` | Internal ID of the merge request within the project |
| `CI_MERGE_REQUEST_ID` | Unique ID of the merge request across the GitLab instance |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Source branch name |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Target branch name |
| `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` | Path of the project containing the source branch |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Type of merge request pipeline: `detached`, `merged_result`, or `merge_train` |
| `CI_MERGE_REQUEST_TITLE` | Merge request title |
| `CI_MERGE_REQUEST_DRAFT` | Indicates whether the merge request is in draft state, on GitLab versions supporting this variable |

Example printing context information:

```yaml
mr_context:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Merge request: !$CI_MERGE_REQUEST_IID"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "Pipeline type: $CI_MERGE_REQUEST_EVENT_TYPE"
```

These specific variables are available only in the corresponding merge request pipeline context. Do not assume they are always populated in branch pipelines, scheduled pipelines, or pipelines created via the API.

A common mistake is using `CI_COMMIT_BRANCH` to get the source branch in a merge request pipeline. The `CI_COMMIT_BRANCH` variable is not available in merge request pipelines. Use `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` and `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` when you need the two branch names.

Additionally, `CI_COMMIT_SHA` indicates the commit the pipeline is running on. In a detached merge request pipeline, that is the source branch commit. For merged results pipelines or merge train pipelines, the commit being run may be a temporary merged commit. Do not infer the pipeline type solely from branch names; check `CI_MERGE_REQUEST_EVENT_TYPE`.

## 4. Distinguishing branch pipelines, merge request pipelines, and merged results pipelines

These pipeline types answer different verification questions.

| Pipeline type | Common source | Content verified |
|---|---|---|
| Branch pipeline | Push commit to branch; `CI_PIPELINE_SOURCE=push` | Commit content of the pushed branch |
| Detached merge request pipeline | Create or update merge request; `CI_PIPELINE_SOURCE=merge_request_event` | Source branch content, without combining target branch content |
| Merged results pipeline | Merge request with merged results enabled | Temporary merged commit between source branch and target branch |
| Merge train pipeline | Merge request queued in a merge train | Integration result in merge train order |

### Detached merge request pipeline

A standard merge request pipeline runs on the content of the source branch and ignores the target branch content. Thus, the pipeline confirms that the current changes on the source branch can build and pass tests on their own in that context.

Suppose the `feature/payment` source branch was created from `main`. Later, `main` receives new commits. A detached pipeline still checks only the merge request's source branch content, so it may miss integration conflicts or failures caused by recent changes on `main`.

### Merged results pipeline

A merged results pipeline tests a temporary merged commit combining the source branch and the target branch. This commit does not exist directly on either branch, but is created by GitLab to verify the expected merge outcome.

This helps catch integration errors before merging, such as when source branch changes work in isolation but are incompatible with an updated API or structure on the target branch. If the two branches have conflicts that cannot be automatically merged, GitLab cannot create a merged result and may fall back to running a standard merge request pipeline.

Merged results pipelines must be enabled in the project's merge request settings and depend on the GitLab tier in use.

### Merge train pipeline

Merge trains allow queuing multiple merge requests for merging. GitLab verifies the integration result in the expected order, including earlier queued changes. The goal is to reduce the risk of a merge request passing its own checks but breaking the target branch when merged after other changes.

The `CI_MERGE_REQUEST_EVENT_TYPE` variable helps identify the context: `detached`, `merged_result`, or `merge_train`. When designing jobs, determine whether checks need to run on the source branch alone or on the integrated result with the target branch.

## 5. Running jobs only when a merge request changes relevant files

A large project may contain multiple codebases. Not every change needs to run every test suite. You can combine `rules:if` and `rules:changes` to restrict a job by pipeline type and modified files.

Example:

```yaml
frontend_tests:
  stage: verify
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "frontend/**/*"
        - "package.json"
        - "package-lock.json"
  script:
    - cd frontend
    - npm ci
    - npm test
```

In this example, both conditions must match: the pipeline must be a merge request pipeline and the changes must touch one of the declared paths. For merge request pipelines, `rules:changes` compares changes against the merge request's target branch.

This saves runner capacity for unaffected components. However, you must accurately identify dependency boundaries. For example, if a shared file in `shared/` affects the frontend, add that path to the list. Missing a dependent file can cause the job not to run even when changes affect test results.

## 6. Avoiding creating two pipelines for the same push

When a branch has an open merge request, a push can create both a branch pipeline and a merge request pipeline. If both run the same test jobs, the team wastes runner resources and has difficulty determining which pipeline is the primary result for review.

You can use `workflow: rules` to switch from branch pipelines to merge request pipelines when a branch has an open merge request:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - verify

verify:
  stage: verify
  script:
    - echo "Verify changes"
```

What this configuration means:

1. If GitLab is creating a merge request pipeline, allow the pipeline to run.
2. If creating a branch pipeline for a branch with an open merge request, do not create the branch pipeline.
3. If it is a branch pipeline and no merge request is open, allow the pipeline to run.

The example above only covers branch and merge request pipelines. If the project requires pipelines for tags, schedules, or other sources, add the corresponding rules before applying.

On the very first push used to create a merge request, a branch pipeline may still appear because the pipeline was initiated before the merge request existed. Subsequent pushes can switch to merge request pipelines according to the configured workflow.

Avoid adding a trailing `when: always` rule indiscriminately. Such a catch-all rule can cause both a branch pipeline and a merge request pipeline to run for a single push. Explicitly list allowed pipeline sources and use `workflow: rules` to control creation at the pipeline level.

## 7. Merge requests from forks and protecting secrets

A fork is a copy of a repository residing in another project, commonly used when external contributors propose changes. Merge requests from forks have different access boundaries than merge requests within the same project.

By default, the pipeline for a merge request from a fork is created and run in the fork project. The pipeline uses:

- The `.gitlab-ci.yml` file from the source branch in the fork.
- The runners, resources, and CI/CD settings of the fork project.
- The CI/CD variables belonging to the fork project.

Pipelines in a fork do not automatically have access to the parent project's CI/CD variables.

A member with appropriate permissions in the parent project can manually run a fork merge request pipeline in the parent project. In that case, the pipeline runs in the parent project while using the CI/CD configuration from the fork's source branch; it can use the parent project's resources, runners, settings, and CI/CD variables based on the triggering user's permissions.

This is a situation that requires careful inspection. Code in a merge request from a fork could contain malicious scripts designed to read or exfiltrate secrets. Before running a fork's pipeline in the parent project, reviewers need to inspect changes to `.gitlab-ci.yml`, invoked scripts, dependencies, build configurations, and any files that may be executed in jobs. Do not trigger a pipeline with sensitive permissions and secrets merely for a quick check.

GitLab also enforces specific conditions for protected variables and protected runners in merge request pipelines. Access to protected resources is granted only when conditions are met such as both the source and target branches being protected, the triggering user having push or merge access to the target branch, and both branches belonging to the same project. Merge requests from forks do not meet this same-project condition.

Operational principles:

- Store tokens, passwords, and private keys in properly managed CI/CD variables; never write secrets directly into `.gitlab-ci.yml`.
- Grant secrets only to the jobs and environments that truly need them.
- Never allow jobs that test untrusted code to have production deployment permissions.
- Prefer running fork pipelines in the fork project to preserve resource boundaries.
- If running in the parent project is necessary, review the merge request's configuration and scripts before confirming the run.
- Use protected variables, protected runners, and protected environments in accordance with project policy.

## 8. Designing a pre-merge review pipeline

A merge request pipeline typically focuses on verifying changes and providing feedback to reviewers. Jobs can be organized along the following flow:

```mermaid
flowchart TD
    A[Push commit to source branch] --> B[Merge request created or updated]
    B --> C[GitLab evaluates workflow and rules]
    C --> D{Source is merge_request_event?}
    D -- No --> E[Do not create MR pipeline]
    D -- Yes --> F[Create merge request pipeline]
    F --> G[Lint and configuration checks]
    F --> H[Unit tests]
    F --> I[Security and dependency checks]
    G --> J[Aggregate status]
    H --> J
    I --> J
    J --> K[Results displayed in merge request]
    K --> L[Review and merge decision]
```

Basic review pipeline example:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stages:
  - verify
  - test

lint:
  stage: verify
  image: alpine:3.20
  script:
    - echo "Check structure and formatting"

unit_tests:
  stage: test
  image: alpine:3.20
  script:
    - echo "Run unit tests"

dependency_review:
  stage: verify
  image: alpine:3.20
  script:
    - echo "Check dependencies"
```

This is an illustrative example of job organization. In a real project, replace the `echo` commands with the application's actual lint, test, and dependency-checking tools. Required verification jobs should fail the pipeline when issues are detected. Production deployment steps are typically separated from merge request pipelines and run only after the code is merged or through appropriate release conditions.

## 9. Hands-on exercise: creating and observing a merge request pipeline

Perform these steps in a test project or repository where you have permission to create branches and merge requests.

**Step 1 — Create a source branch.**

Create a branch `feature/mr-validation`, edit a file in the repository, and push the commit to GitLab.

**Step 2 — Create a merge request.**

Open a merge request from `feature/mr-validation` into a target branch, such as `main`. Confirm that the project has configuration matching `merge_request_event` directly in `.gitlab-ci.yml`.

**Step 3 — Observe the pipeline.**

Open the **Pipelines** tab of the merge request. Confirm that the pipeline is labeled as a merge request pipeline and that jobs with matching rules are included in the pipeline.

**Step 4 — Check context variables.**

Open the log for the `mr_context` job from section 3. Compare the IID, source branch, target branch, and pipeline type against the information displayed on the merge request.

**Step 5 — Push an additional commit.**

Edit another file, commit, and push to the source branch. Observe GitLab creating a new pipeline for the merge request. Check whether a duplicate branch pipeline is created.

**Step 6 — Test file-change conditions.**

Add `rules:changes` to a job. Run a pipeline with changes in the declared path, then test changing a file in a different path. Compare which jobs appear.

**Step 7 — Analyze what content is tested.**

Determine whether the pipeline is detached or merged result. If the project supports merged results pipelines, compare the tested commit with the source branch commit and the temporary merged result.

Upon completion, learners should be able to explain:

1. Which value of `CI_PIPELINE_SOURCE` identifies a merge request pipeline?
2. Why must the rule be declared directly in the root `.gitlab-ci.yml`?
3. How does a detached pipeline differ from a merged results pipeline in terms of the commit content tested?
4. Which variables are used to get the source branch name and target branch name?
5. Why can pushing to a branch with an open merge request create two pipelines?
6. Why must configuration and scripts be reviewed before running a fork's pipeline in the parent project?

## 10. Conclusion

Merge request pipelines use the `merge_request_event` source to verify changes within the review workflow. GitLab requires a matching rule in the root `.gitlab-ci.yml` to create this pipeline. The `CI_MERGE_REQUEST_*` variables provide information about the merge request, source branch, target branch, and event type, helping jobs run the right suite of checks.

Detached pipelines verify the source branch content; merged results pipelines verify a temporary merged commit with the target branch. When designing pipelines, clearly separate review, test, and release jobs, avoid creating duplicate pipelines, and carefully control access to secrets and runners when handling merge requests from forks. Proper configuration helps teams detect errors early and make merge decisions based on reliable check results.

## References

- [GitLab Docs: Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)
- [GitLab Docs: Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/)
- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: workflow keyword](https://docs.gitlab.com/ci/yaml/workflow/)
- [GitLab Docs: CI/CD variables and fork projects](https://docs.gitlab.com/ci/variables/)
