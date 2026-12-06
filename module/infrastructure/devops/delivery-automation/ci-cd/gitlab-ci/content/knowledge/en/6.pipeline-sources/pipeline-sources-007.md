# Distinguishing Branch Pipelines, Merge Request Pipelines, and Post-Merge Pipelines

This lesson belongs to the **Pipeline Sources** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate safe software delivery workflows.

In GitLab, pipelines can be created by many events: pushing source code, creating or updating a merge request, schedules, manual triggers, API calls, or trigger tokens. Understanding pipeline creation sources helps configure the right jobs to run at each stage, avoid running duplicate tests, and ensure changes are verified both before merging and after reaching the target branch.

This lesson focuses on three common cases in branch-based development workflows: branch pipelines, merge request pipelines, and pipelines created after merging into the target branch.

## 1. Branch pipelines: verifying changes on branch push

A branch pipeline is a pipeline that runs on a branch when an appropriate event occurs, typically pushing a commit to the branch. For pipelines created by pushes, the predefined variable `CI_PIPELINE_SOURCE` has the value `push`; `CI_COMMIT_BRANCH` holds the pushed branch name.

For example, a developer creates a `feature/login` branch, pushes a commit to GitLab, and the pipeline runs linting, unit tests, or a build for early feedback on that change.

```yaml
branch_checks:
  stage: test
  script:
    - npm ci
    - npm run lint
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
```

The condition above selects pipelines whose source is a push and that have a branch name. It also matches pushes to the default branch. If you want to limit it to development branches other than the default branch, you can add a condition:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
```

Branch pipelines are useful when a team wants to verify commits immediately after pushing, even before opening a merge request. They are also the pipeline type that commonly runs on the target branch after a merge request is merged.

Note that "branch pipeline" describes a pipeline running against a branch ref; not every pipeline with a branch ref necessarily has source `push`. Pipelines run by schedules, API calls, or manual actions can also target a branch, but `CI_PIPELINE_SOURCE` reflects the actual creation source such as `schedule`, `api`, or `web`.

## 2. Merge request pipelines: verifying changes in a merge request

A merge request pipeline is created when a merge request is opened or updated, provided the `.gitlab-ci.yml` configuration permits this pipeline type. In that pipeline, `CI_PIPELINE_SOURCE` has the value `merge_request_event`.

Merge request pipelines help teams automatically run checks tied to the merge request: unit tests, linting, security checks, quality analysis, or steps needed for reviewers to evaluate changes. Results appear directly in the merge request so the team knows whether the current commit passes the required conditions.

Example of a job running only in merge request pipelines:

```yaml
mr_checks:
  stage: test
  script:
    - npm ci
    - npm run lint
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

For GitLab to create merge request pipelines, the configuration must include at least one job with a rule matching `CI_PIPELINE_SOURCE == "merge_request_event"`, or use an equivalent supported mechanism. Simply adding a job name or setting stage `test` does not automatically enable merge request pipelines.

In a merge request pipeline, several variables have specific meanings:

| Variable | Meaning |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Has the value `merge_request_event`. |
| `CI_MERGE_REQUEST_IID` | Internal ID of the merge request within the project. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Source branch name of the merge request. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Target branch name into which the merge request aims to merge. |
| `CI_COMMIT_BRANCH` | Not provided in merge request pipelines; do not use this variable to determine the source branch in this pipeline type. |

Therefore, when writing rules or scripts for merge request pipelines, use the appropriate `CI_MERGE_REQUEST_*` variables to read source and target branch information. Do not rely on `CI_COMMIT_BRANCH` as you would when handling branch push pipelines.

### Which commit does a merge request pipeline check?

A standard merge request pipeline (detached merge request pipeline) runs on the contents of the source branch. The pipeline verifies the proposed commit, though it does not necessarily verify the merged result with the latest state of the target branch.

If the project enables *merged results pipelines*, GitLab creates a temporary merged commit between the source branch and target branch and runs the pipeline on that result. The goal is to catch integration errors that may appear when the two branches are combined. This is still a form of merge request pipeline; it runs while the merge request is open and is not synonymous with an actual post-merge pipeline.

## 3. Post-merge pipelines: verifying changes on the target branch

When a merge request is merged, the new content is incorporated into the target branch, typically `main` or `master`. The update on the target branch generates a push event, and GitLab can start a branch pipeline for that new commit.

For a pipeline created by a push to the default branch:

- `CI_PIPELINE_SOURCE` has the value `push`.
- `CI_COMMIT_BRANCH` is the default branch name, e.g., `main`.
- `CI_MERGE_REQUEST_IID` is not the variable used to identify this pipeline as in a merge request pipeline.

Post-merge pipelines typically perform verification steps on the merged state: building release artifacts, running integration tests on the target branch, deploying to staging, or preparing a release. Example:

```yaml
build_default_branch:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 14 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_staging_after_merge:
  stage: deploy
  needs:
    - job: build_default_branch
      artifacts: true
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

These jobs run on pushes to the default branch. When the default branch is updated via a merge request, that pipeline is a post-merge pipeline. However, the same condition also matches if someone pushes directly to the default branch. GitLab does not provide a separate `CI_PIPELINE_SOURCE` value named `after_merge`; if you want to ensure the default branch only receives changes via merge requests, use protected branches and appropriate merge policies.

Post-merge pipelines serve a distinct role even when a merge request pipeline is already green. The target branch state can change during review; other changes may also have been merged. Running checks on the actual commit in the target branch verifies the exact state that downstream teams and release processes will consume.

## 4. Comparing the three pipeline types

| Aspect | Branch pipeline | Merge request pipeline | Post-merge pipeline |
| --- | --- | --- | --- |
| Common event | Push to branch | Open or update merge request | Merge updates target branch and generates a push event |
| `CI_PIPELINE_SOURCE` | `push` if created by push | `merge_request_event` | `push` |
| Ref/content checked | Commit on the pushed branch | Source branch commit; or temporary merged commit if using merged results pipelines | New commit on the target branch |
| Branch identification variable | `CI_COMMIT_BRANCH` | `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`, `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | `CI_COMMIT_BRANCH` |
| Purpose | Fast feedback for commits on a branch | Verify changes before merging | Verify state after changes enter the target branch |
| Common tasks | Lint, unit tests, test builds | Tests, quality checks, security, review | Artifact builds, integration tests, staging deployment, release |

The diagram below illustrates a common workflow:

```mermaid
flowchart TD
    A[Push commit to feature branch] --> B[Branch pipeline]
    B --> C[Open or update merge request]
    C --> D[Merge request pipeline]
    D --> E{Checks pass?}
    E -- No --> F[Fix code and push new commit]
    F --> B
    E -- Yes --> G[Review and merge into main]
    G --> H[Push pipeline on main]
    H --> I[Build artifacts and integration tests]
    I --> J[Deploy to staging or next release step]
```

The diagram shows that a change can go through multiple pipelines at different points in time. Teams need to clearly decide which checks should run in each pipeline type to balance feedback speed and reliability.

## 5. Configuring workflow to select pipeline sources and avoid duplication

If `.gitlab-ci.yml` permits both branch pipelines and merge request pipelines, pushing to a branch that already has an open merge request can create two pipelines: one from the push and one from the merge request event. This can cause the same test suite to run twice, consume runner capacity, and make it unclear which result is the primary gate for merging.

GitLab provides the `CI_OPEN_MERGE_REQUESTS` variable to identify open merge requests associated with a branch within a branch pipeline. You can use `workflow: rules` to prefer merge request pipelines and skip branch push pipelines when the branch already has an open merge request:

```yaml
workflow:
  rules:
    # Always allow pipelines created from merge requests.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Skip pipelines from pushes to branches that already have an open merge request.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Allow push pipelines on branches without an open merge request.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Do not create pipelines for sources not allowed above.
    - when: never
```

Result of this configuration:

- Push to a branch with no open merge request: GitLab creates a branch pipeline.
- Open a merge request or push new commits to a branch with an open merge request: GitLab creates a merge request pipeline; the corresponding branch push pipeline is skipped.
- Merge into the default branch: a push pipeline on the default branch is created, provided that branch is not excluded by another condition.
- Pipeline source not covered by the allow rules: GitLab does not create a pipeline.

`workflow: rules` determines whether a pipeline is created. Per-job `rules` determine which jobs appear in a created pipeline. These two layers answer different questions; even a job with a matching rule cannot run if the workflow has excluded the entire pipeline.

## 6. Example combining all three pipeline types in one `.gitlab-ci.yml`

The following example runs checks suited to the pipeline source and builds/deploys to staging only on pushes to the default branch. The `workflow: rules` from the previous section is used to avoid duplicate branch pipelines when a merge request is open.

```yaml
stages:
  - validate
  - build
  - deploy

mr_validation:
  stage: validate
  script:
    - npm ci
    - npm run lint
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

branch_validation:
  stage: validate
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

build_default:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 14 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_staging:
  stage: deploy
  needs:
    - job: build_default
      artifacts: true
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

When reading the example, trace each job's conditions:

1. `mr_validation` appears only in merge request pipelines. It runs linting and tests before reviewers approve the change.
2. `branch_validation` appears in branch push pipelines. With the deduplication workflow above, this job runs for branches without an open merge request.
3. `build_default` runs only on pushes to the default branch. After merging, the pipeline on the default branch creates the `dist/` directory and saves artifacts.
4. `deploy_staging` receives artifacts from `build_default` and deploys the default branch build to staging.

In this example, `branch_validation` can also appear in push pipelines on the default branch because its rule only checks the push source and the presence of `CI_COMMIT_BRANCH`. That can be useful to re-verify the commit after merging. If you want to avoid running tests twice in the default branch pipeline, restrict the job to non-default branches using `CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH`, or adjust the jobs to share an appropriate test suite.

## 7. Common configuration mistakes

**Using `CI_COMMIT_BRANCH` in merge request pipelines.** This variable is not provided in that pipeline type. Use `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` and `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` when you need branch names.

**Assuming merge requests automatically create merge request pipelines.** There must be a matching rule for `merge_request_event` or an equivalent configuration. Check `workflow: rules` and job `rules`.

**Creating both branch pipelines and merge request pipelines unintentionally.** Pushing to a branch with an open MR can create two pipelines if the configuration allows both. Use `CI_OPEN_MERGE_REQUESTS` in `workflow: rules` if you want to prioritize MR pipelines.

**Treating post-merge pipelines as a separate source.** After merging, GitLab normally creates a push pipeline on the target branch. The identifying condition is `CI_PIPELINE_SOURCE == "push"` and `CI_COMMIT_BRANCH` equal to the target branch, usually `CI_DEFAULT_BRANCH`.

**Confusing merged results pipelines with post-merge pipelines.** Merged results pipelines check a temporary merged commit while the MR is still open; post-merge pipelines run on the commit already merged into the target branch.

**Using `when: always` instead of `workflow: rules`.** `when: always` on a job determines whether the job runs regardless of earlier job statuses; it does not decide which sources may create pipelines. Select pipeline sources at the workflow level, then select jobs at the job level.

**Not verifying configuration in CI Lint and the pipeline UI.** YAML may be syntactically valid while rules do not match as expected. Check the `CI_PIPELINE_SOURCE` value, related variables, and the actual list of jobs in each pipeline type.

## 8. Self-check scenarios

**Scenario 1:** A developer pushes a commit to `feature/cart` before opening a merge request. The pipeline has `CI_PIPELINE_SOURCE=push` and `CI_COMMIT_BRANCH=feature/cart`. Which type of pipeline is this?

**Answer:** This is a branch pipeline created by pushing to the `feature/cart` branch.

**Scenario 2:** A merge request is created from `feature/cart` into `main`. A job with condition `if: '$CI_PIPELINE_SOURCE == "merge_request_event"'` is added to the pipeline. Which type of pipeline is this, and which variable should be used to get the source branch name?

**Answer:** This is a merge request pipeline. Use `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` to get the source branch name; `CI_COMMIT_BRANCH` is not available in this pipeline type.

**Scenario 3:** The merge request is merged into `main`, and GitLab runs a pipeline with `CI_PIPELINE_SOURCE=push` and `CI_COMMIT_BRANCH=main`. Which type of pipeline is this?

**Answer:** This is a push branch pipeline on the target branch after merging. GitLab does not have a dedicated `CI_PIPELINE_SOURCE` named `after_merge`.

**Scenario 4:** A push to a branch with an open merge request creates both a branch pipeline and a merge request pipeline. What should be done to avoid duplicate runs if the team wants to keep only the MR pipeline?

**Answer:** Use `CI_OPEN_MERGE_REQUESTS` in `workflow: rules` to skip branch pipelines from pushes when the branch has an open merge request, while keeping the rule for `merge_request_event`.

**Scenario 5:** The team enables merged results pipelines. Does this pipeline run before the actual merge or after the merge?

**Answer:** It runs while the merge request is still open on a temporary merged commit between the source branch and target branch. A post-merge pipeline is a push pipeline on the target branch after the changes have been merged.

## Conclusion

Branch pipelines provide feedback on branch commits, merge request pipelines verify changes during review, and post-merge pipelines verify commits after they enter the target branch. Distinguish them using `CI_PIPELINE_SOURCE` and the appropriate ref variables, configure `workflow: rules` to control pipeline creation, and use per-job `rules` to select which jobs run. This layered approach ensures pipelines accurately reflect the change lifecycle, reduces duplicate runs, and ensures the post-merge state is also verified.
