# Git Variables and References in the Merge Request Context

A merge request pipeline runs to verify a change before merging it into the target branch. In this context, GitLab provides variables describing the merge request, source branch, target branch, source project, and pipeline type. Git also provides references dedicated to merge requests. Understanding these values correctly helps jobs pick the right commit to build, compare the exact changed code, apply `rules` accurately, and avoid confusing a fork's source code with the target repository.

This lesson belongs to the **Merge request pipeline** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on predefined variables and Git refs when a pipeline is triggered by a merge request.

## Objectives

After this lesson, you can:

- Identify a pipeline triggered by a merge request via `CI_PIPELINE_SOURCE`.
- Distinguish variables describing the source branch, target branch, source project, and target project.
- Understand the difference between detached merge request pipelines and merged results pipelines.
- Choose the right commit SHA and ref when comparing changes.
- Use `CI_MERGE_REQUEST_IID`, `CI_MERGE_REQUEST_REF_PATH`, and related variables.
- Write `rules` based on the pipeline source and target branch.
- Avoid errors caused by shallow clones, branch names containing `/`, forks, and variables absent in the current pipeline type.

## 1. What context does a merge request pipeline run in?

A merge request (MR) proposes merging changes from a **source branch** into a **target branch**. For example, branch `feature/payment-retry` of project `team/api` is proposed to merge into `main`. GitLab can create a dedicated pipeline for the MR to run tests, linting, scans, and required checks before merging.

In this pipeline, there are two sides to distinguish:

- **Source:** the project and branch containing the proposed changes.
- **Target:** the project and branch receiving the changes after merging.

For MRs from a fork, the source project may differ from the target project. For internal MRs, both projects are usually the same, while the source and target branches differ.

GitLab identifies the pipeline source via predefined variables:

```yaml
merge_request_checks:
  stage: test
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "MR IID: $CI_MERGE_REQUEST_IID"
    - echo "Source: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`CI_PIPELINE_SOURCE` has the value `merge_request_event` in a merge request pipeline. Use this condition to identify the pipeline type rather than guessing from branch names or commit messages.

## 2. Commonly used merge request variables

GitLab provides many predefined variables specific to merge requests. The variables below are most useful when writing conditions, naming artifacts, or identifying source and target.

| Variable | Meaning | Example or note |
| --- | --- | --- |
| `CI_PIPELINE_SOURCE` | Source that triggered the pipeline | `merge_request_event` in an MR pipeline |
| `CI_MERGE_REQUEST_IID` | Sequential MR number within the project | Example `42`; suitable for naming MR-scoped jobs/artifacts |
| `CI_MERGE_REQUEST_ID` | Unique ID of the MR across the GitLab instance | Distinct from the project-scoped IID |
| `CI_MERGE_REQUEST_TITLE` | Title of the MR | Should not be used as an identifier key because titles can change |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Source branch name | Example `feature/payment-retry` |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Target branch name | Example `main` |
| `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` | Path of the project containing the source branch | May be a fork project |
| `CI_MERGE_REQUEST_TARGET_PROJECT_PATH` | Path of the target project | Project receiving the changes |
| `CI_MERGE_REQUEST_REF_PATH` | Git ref dedicated to the MR | Example `refs/merge-requests/42/head` |
| `CI_MERGE_REQUEST_DIFF_BASE_SHA` | Base commit for calculating the MR diff | Used to compare changes; ensure the commit exists in the local clone |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Type of MR pipeline | `detached`, `merged_result`, or `merge_train` |

Some SHA variables appear conditionally:

| Variable | Meaning and scope |
| --- | --- |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` | SHA of the source branch; provided in merged results pipelines, may be empty in detached MR pipelines |
| `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` | SHA of the target branch; provided in merged results pipelines, may be empty in detached MR pipelines |

Not every MR variable is present in every pipeline type or every GitLab version. Check the predefined variables documentation for your instance version and verify values in actual pipeline runs. Do not use a potentially empty variable as the sole condition deciding whether a mandatory security job runs.

## 3. Distinguishing Git commit and branch variables

Several familiar predefined variables behave differently in MR pipelines:

| Variable | Meaning | Note in MR pipelines |
| --- | --- | --- |
| `CI_COMMIT_SHA` | Commit the pipeline is building | Detached MRs usually build the source commit; merged results pipelines build the temporary merged commit |
| `CI_COMMIT_REF_NAME` | Name of the ref being built | Not the clearest way to distinguish source and target |
| `CI_COMMIT_REF_SLUG` | Normalized ref name for certain naming purposes | Can be used as a suffix, but does not replace IID for identifying an MR |
| `CI_COMMIT_BRANCH` | Branch name in branch pipelines | Not set in merge request pipelines |
| `CI_COMMIT_TAG` | Tag name in tag pipelines | Not used to identify MRs |
| `CI_COMMIT_BEFORE_SHA` | Previous SHA before changes in some pipeline types | Usually an all-zero SHA in MR pipelines; do not use as the diff base for MRs |
| `CI_DEFAULT_BRANCH` | Name of the project's default branch | Used to compare with target branch when gating MRs into the default branch |

A common mistake is writing:

```yaml
rules:
  - if: '$CI_COMMIT_BRANCH == "main"'
```

This condition does not identify the MR's target branch because `CI_COMMIT_BRANCH` is absent in MR pipelines. Use:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_TARGET_BRANCH_NAME == $CI_DEFAULT_BRANCH'
```

The condition above selects MR pipelines targeting the default branch. If you need to check the source branch, use `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`.

## 4. Detached pipelines and merged results pipelines

GitLab can run MR pipelines in different ways. You need to know the pipeline type to understand which commit `CI_COMMIT_SHA` represents.

### Detached merge request pipeline

A detached MR pipeline checks the commit on the source branch independently of the target branch's latest state. The pipeline runs on the source branch contents; new changes added to the target branch afterward are not automatically included in that run.

Example:

```text
main:       A --- B --- C
                   \
feature:             D --- E
```

A detached pipeline typically checks commit `E` on the source branch. If `main` receives a new commit `C` after the feature branch branched off, the pipeline does not necessarily test the merged result with `C`.

### Merged results pipeline

A merged results pipeline checks a temporary merge commit combining the source branch with the current target branch. GitLab creates this merged result for verification before performing the actual merge.

```text
main:       A --- B --- C ---------\
                   \                 M  (temporary merge result)
feature:             D --- E -------/
```

In this pipeline type, `CI_COMMIT_SHA` is the temporary merged result commit. The variables `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` and `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` help identify the SHAs of both sides when provided.

Merged results pipelines help catch errors that only appear when source and target are combined, such as logic conflicts or post-merge test failures. However, this is still a simulated result at the time the pipeline was created; the target branch may continue changing.

### Merge train pipeline

A merge train queues MRs in the expected merge order and checks the merged results in that sequence. This helps detect changes that only fail when multiple MRs are merged consecutively. `CI_MERGE_REQUEST_EVENT_TYPE` can have the value `merge_train` when the pipeline runs in a merge train.

| Pipeline type | Content checked | When appropriate |
| --- | --- | --- |
| Detached | Source branch commit | Fast checks on changes made by a contributor |
| Merged result | Temporary merge commit between source and target | Checking compatibility with the current target |
| Merge train | Merged result in the order of MRs in the queue | Teams with many concurrent MRs needing fewer integration failures |

## 5. Writing `rules` for the merge request context

`rules` allow creating jobs only when the pipeline meets specified conditions. For MRs, combine `CI_PIPELINE_SOURCE` with variables describing target/source to control check scope.

Job running for all MRs:

```yaml
lint_merge_request:
  stage: test
  script:
    - ./ci/lint.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Job running only when the MR targets the default branch:

```yaml
security_for_default_branch:
  stage: security
  script:
    - ./ci/security-scan.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_TARGET_BRANCH_NAME == $CI_DEFAULT_BRANCH'
```

Job running only when the source branch has the prefix `release/`:

```yaml
validate_release_source:
  stage: test
  script:
    - ./ci/validate-release-branch.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME =~ /^release\//'
```

Branch names can contain `/`, hyphens, or other characters. Use dedicated variables for source/target branches and write intentional regular expressions. Do not interpolate branch names directly into shell commands without proper quoting.

## 6. Enabling merge request pipelines and avoiding duplicate pipelines

A project can create a branch pipeline on push and an MR pipeline when a merge request is open. If the configuration is unclear, the same commit may trigger both pipelines, wasting runner resources and causing confusion when viewing statuses.

Example `workflow:rules` to prioritize MR pipelines and skip branch push pipelines when the branch already has an open MR:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
```

This rule set allows MR pipelines; skips push-triggered branch pipelines if the branch already has an MR; and allows branch pipelines when no MR exists yet. This pattern does not create tag pipelines. If the project needs pipelines for release tags, add a separate tag condition and ensure corresponding quality/security gates still run.

To trigger MR pipelines, the root `.gitlab-ci.yml` configuration must have at least one job `rules` or `workflow:rules` matching `CI_PIPELINE_SOURCE == "merge_request_event"`. This enabling rule must be declared directly in the root `.gitlab-ci.yml` file, not solely inside an included file. Remaining jobs can still be organized in separate included files. Verify the merged configuration using CI Lint/Pipeline Editor and test creating an actual MR pipeline.

Do not use `workflow:rules` to exclude all non-push pipeline sources if the organization needs scheduled, triggered, API, parent/child, or tag pipelines. List the supported pipeline sources and test each type.

## 7. Using IID and project path to identify an MR

`CI_MERGE_REQUEST_IID` is the sequential MR number within a project. For example, MR `42` in project `team/api` has IID `42`. Another project can also have MR IID `42`, so IID is unique only within a project's scope.

When you need to identify an MR across multiple projects, combine the IID with the project path or use the unique ID:

```yaml
mr_metadata:
  stage: prepare
  script:
    - echo "MR: $CI_MERGE_REQUEST_TARGET_PROJECT_PATH!$CI_MERGE_REQUEST_IID"
    - echo "Source project: $CI_MERGE_REQUEST_SOURCE_PROJECT_PATH"
```

Example using IID to name artifacts:

```yaml
review_build:
  stage: build
  script:
    - ./ci/build-review.sh
  artifacts:
    name: "review-mr-$CI_MERGE_REQUEST_IID-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Do not use the MR title as a key because titles can change and may contain characters unsuitable for filenames. If an artifact must distinguish source forks, add a normalized project path or an appropriate ID.

## 8. Source project and target project when an MR comes from a fork

For an MR from a fork, these two variables identify where the code lives:

- `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH`: the fork project submitting changes.
- `CI_MERGE_REQUEST_TARGET_PROJECT_PATH`: the project receiving changes.

Example:

```text
Source project: contributor/api-fork
Source branch: feature/new-endpoint
Target project: platform/api
Target branch: main
```

Do not assume the source project always equals the target project. This affects repository access permissions, Git refs, artifacts, runners, and secrets.

Code in an MR from a fork must be treated as untrusted. Regular fork pipelines do not receive the target project's secrets by default. However, if an authorized user actively runs a fork pipeline in the target project's context, the fork code may execute with the permissions and variables granted to that pipeline. Verify your GitLab instance's exact behavior and settings before allowing this.

Do not grant deployment tokens, cloud credentials, or production network access to test jobs solely because an MR originates from an internal project. Runners for MRs should have least-privilege access and be separated from release runners.

## 9. Git refs for merge requests

GitLab creates special refs to reference MR commits. The `CI_MERGE_REQUEST_REF_PATH` variable provides the MR's ref path, typically formatted as:

```text
refs/merge-requests/42/head
```

This ref represents the source commit of the MR in the repository hosting that ref. You can use the ref to fetch the commit when advanced Git operations are needed:

```yaml
inspect_mr_ref:
  stage: prepare
  variables:
    GIT_DEPTH: "0"
  script:
    - git fetch origin "$CI_MERGE_REQUEST_REF_PATH"
    - git show --no-patch --oneline FETCH_HEAD
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`origin` must point to a repository where the runner has permission to read that ref. For MRs from forks, the ref may reside in a different project; do not assume the source branch ref exists in the target repository or vice versa. If fetching fails, check the project remote and access permissions instead of replacing the ref with a guessed branch name.

Do not confuse MR refs with regular branch refs:

| Ref | Meaning |
| --- | --- |
| `refs/heads/main` | The `main` branch in the repository |
| `refs/heads/feature/payment-retry` | Regular source branch |
| `refs/merge-requests/42/head` | Ref for the source commit of MR IID 42 |
| `refs/merge-requests/42/merge` | Temporary merge result ref if a merged results pipeline is created and this ref is available |

The `/merge` ref does not always exist. It depends on GitLab creating a merged results pipeline and the state of the MR/target. When you need to check the commit the job is building, prefer the current pipeline's predefined variables and verify that the ref was actually fetched.

## 10. Choosing the right SHA when computing a diff

To determine changed files in an MR, distinguish three commits:

- **Source SHA:** tip commit of the source branch.
- **Target SHA:** tip commit of the target branch at pipeline creation time.
- **Diff base SHA:** common base commit for comparing source against target.

GitLab provides `CI_MERGE_REQUEST_DIFF_BASE_SHA` for MR pipelines. In merged results pipelines, `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` and `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` can provide the individual SHAs of both sides. For detached MR pipelines, `CI_COMMIT_SHA` is typically the source commit being checked.

Conceptual example of computing changed files:

```sh
SOURCE_SHA="${CI_MERGE_REQUEST_SOURCE_BRANCH_SHA:-$CI_COMMIT_SHA}"
BASE_SHA="$CI_MERGE_REQUEST_DIFF_BASE_SHA"

if [ -z "$BASE_SHA" ] || ! git cat-file -e "${BASE_SHA}^{commit}" 2>/dev/null; then
  echo "Diff base is not available in the local clone" >&2
  exit 1
fi

git diff --name-only "$BASE_SHA" "$SOURCE_SHA"
```

The script above uses the source branch SHA when provided by GitLab; otherwise, it falls back to the current commit, which fits detached MR pipelines. If the diff base is not in the clone, you must fetch additional history/refs as needed before comparing. Do not substitute `CI_COMMIT_BEFORE_SHA` because it is usually all zeros in MR pipelines.

### Shallow clones may lack commits needed for comparison

Runners often use shallow clones with `GIT_DEPTH` to reduce fetch times. If the diff base or target commit falls outside the fetched depth, commands like `git diff`, `git merge-base`, or `git cat-file` may fail.

When full history is needed for diff analysis, you can set:

```yaml
diff_check:
  variables:
    GIT_DEPTH: "0"
  script:
    - git log --oneline -20
    - ./ci/check-mr-diff.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`GIT_DEPTH: "0"` requests an unlimited depth clone according to shallow clone settings. This increases the data fetched; only enable it for jobs that need full history. Another option is fetching the target branch or needed SHA, though you must verify the remote and access permissions.

## 11. Using MR variables for targeted change checks

A pipeline can run certain jobs only when an MR targets a specific branch or modifies a specific part of the repository.

Example running integration tests only when the MR targets `main`:

```yaml
integration_tests:
  stage: test
  script:
    - ./ci/integration-tests.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_TARGET_BRANCH_NAME == "main"'
```

Example using `rules:changes` for a code area:

```yaml
api_tests:
  stage: test
  script:
    - ./ci/test-api.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - services/api/**/*
        - libs/contracts/**/*
```

In MR pipelines, `rules:changes` is evaluated against the MR's changes. However, if a job is also used in non-push/non-MR pipelines, consider `compare_to` or appropriate pipeline source conditions because `changes` can be evaluated differently depending on the pipeline source.

Do not use `rules:changes` to skip mandatory security or quality checks if changes to config files, dependencies, or scripts could affect the entire system. Include foundational files such as `.gitlab-ci.yml`, lockfiles, and shared libraries in the watched paths list.

## 12. MR variables and caches/artifacts

MR pipelines commonly run across many branches and projects, so cache keys and artifact names must be specific enough to prevent mixing data.

Example caching dependencies by project, MR, and lockfile:

```yaml
mr_tests:
  cache:
    key:
      prefix: "mr-$CI_MERGE_REQUEST_IID-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

The example illustrates isolating caches per MR. In projects with many forks, if cache storage is broadly shared, add appropriate project/trust boundaries and never let caches from untrusted code affect release jobs. Keys are only an identification mechanism; they do not replace access controls and runner isolation.

Artifacts can use the IID so reviewers can download the right build for an MR:

```yaml
review_package:
  script:
    - ./ci/package-review.sh
  artifacts:
    name: "mr-$CI_MERGE_REQUEST_IID-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Do not put secrets into caches or artifacts. Artifacts from MRs should only be used within appropriate trust boundaries; release jobs should not blindly trust artifacts built by pipelines from forks or unreviewed code.

## 13. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| MR job does not run | `rules` does not match `CI_PIPELINE_SOURCE` or root config has not enabled MR pipelines | Check workflow/job rules and CI Lint |
| Target branch condition is always false | Using `CI_COMMIT_BRANCH` instead of MR variables | Use `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` |
| Source SHA/target SHA missing | Job is running in a detached MR pipeline or variables are only available in merged results | Use `CI_COMMIT_SHA` when appropriate and check `CI_MERGE_REQUEST_EVENT_TYPE` |
| Diff reports base commit not found | Shallow clone does not contain the diff base | Increase `GIT_DEPTH` or fetch needed history/refs |
| Fetching MR ref fails | Ref is not in the current remote or runner lacks permissions | Check source/target project, remote, and `CI_MERGE_REQUEST_REF_PATH` |
| MR from fork cannot read source project | Runner/project token lacks permission into the fork | Use appropriate read permissions or run on the source project per policy |
| Pipeline runs twice for one push | Both branch pipeline and MR pipeline are created | Use `workflow:rules` to prevent duplicate pipelines per policy |
| Caches across MRs get mixed | Cache key is too generic or shared across trust boundaries | Separate keys/pools and check protected cache policy |
| Job runs when no MR exists | Rule only checks branch name without checking pipeline source | Add condition `CI_PIPELINE_SOURCE == "merge_request_event"` |

## 14. Process for checking variables and Git refs in an MR pipeline

When a job behaves unexpectedly in an MR pipeline, check in order:

1. Confirm the pipeline source using `CI_PIPELINE_SOURCE`.
2. Identify the MR pipeline type via `CI_MERGE_REQUEST_EVENT_TYPE`.
3. Print non-sensitive metadata: IID, source/target branches, and source/target project paths.
4. Check `CI_COMMIT_SHA`, `CI_MERGE_REQUEST_DIFF_BASE_SHA`, and source/target SHAs if available.
5. Inspect the checked-out ref and `CI_MERGE_REQUEST_REF_PATH`.
6. Verify whether the shallow clone has enough commits for diff/merge-base.
7. View merged YAML and rules to confirm the job is created in the right pipeline.
8. Check runners, fork project read permissions, and secrets policies.

Print only non-sensitive metadata in logs. Do not use `env` or `printenv` to dump all environment variables because jobs may receive tokens and credentials.

## Completion checklist

- [ ] Identify MR pipelines via `CI_PIPELINE_SOURCE=merge_request_event`.
- [ ] Distinguish source branch/project from target branch/project.
- [ ] Know that `CI_MERGE_REQUEST_IID` differs from `CI_MERGE_REQUEST_ID`.
- [ ] Distinguish detached, merged result, and merge train pipelines.
- [ ] Do not use `CI_COMMIT_BRANCH` to identify the target branch in an MR pipeline.
- [ ] Know when source/target branch SHAs may not be provided.
- [ ] Use `CI_MERGE_REQUEST_REF_PATH` with the right repository and access permissions.
- [ ] Understand the impact of shallow clones on the diff base and Git history.
- [ ] Write `rules` based on pipeline source and MR metadata.
- [ ] Isolate caches, artifacts, and secrets by project/trust boundary.

By selecting the right variables and Git refs for each merge request pipeline type, you can accurately verify proposed changes, handle MRs from forks safely, and build jobs that run only in the exact context required.
