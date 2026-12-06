# Distinguishing Source Branch Checks from Merged Result Checks

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module provides hands-on practice in designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

When a merge request (MR) is created, the team needs to know both whether the changes in the source branch work properly on their own and whether the entire codebase remains compatible when combined with the target branch. These two questions are not the same. A pipeline checking the source branch runs on a commit of the proposed branch; a pipeline checking the merged result runs on a temporary merge commit between the source branch and the target branch. If you only check the source branch, defects caused by changes on the target branch or integration conflicts may go undetected.

After this lesson, learners can distinguish detached merge request pipelines from merged results pipelines, select appropriate checks, identify pipeline types via predefined variables, organize jobs by objective, control artifacts for the right commit, and understand when a merge train is needed.

## 1. Two different testing questions

Suppose the source branch `feature/payment` was created from `main` a few days ago. Meanwhile, `main` kept receiving changes to APIs, database schemas, or shared libraries. A unit test running on `feature/payment` might pass because it only sees the source branch's code at pipeline runtime. However, when merged into `main`, the two sets of changes may be incompatible.

There are two questions to verify:

1. **Is the source branch valid?** Check the code the MR author just committed: linting, unit tests, static analysis, and checks that do not require the latest content of the target branch.
2. **Is the merged result valid?** Check the expected state of the code after combining the source branch with the target branch: compilation, integration tests, contract tests, or E2E tests that can detect interaction defects between both sides.

| Perspective | Source branch check | Merged result check |
| --- | --- | --- |
| Code checked | Source branch commit | Temporary merge commit between source and target |
| Primary question | Do the author's changes work in isolation? | Do the changes work when integrated with the current target? |
| Strength | Direct feedback on edited code; easy to trace the source commit | Catches compatibility issues, conflicts, and interaction changes with the target |
| Limitation | Does not fully verify newer changes on the target | Results depend on the target at merge commit creation time; adds cost for building integration environments |
| Suitable checks | Lint, unit tests, static analysis, formatting checks | Integration build, integration, contract, and E2E tests |

Both check types complement each other. A merged result pipeline still needs unit tests; a detached MR pipeline remains useful for quick feedback on the author's changes.

## 2. Detached merge request pipelines: checking the source branch

When an MR pipeline runs in detached mode, GitLab runs the pipeline on a commit of the source branch. The pipeline is created in the merge request context (`CI_PIPELINE_SOURCE=merge_request_event`), but the code tested is the source branch content, not a commit combined with the target.

Example:

```text
main:             A---B---C---D
                       \
feature/payment:        E---F

Detached MR pipeline checks F (source branch).
```

If `main` gets commit `D` after the feature branch diverged, a detached pipeline does not automatically check interaction with `D`. It still verifies the state of source branch `F` according to the pipeline created for the MR.

### When to use source branch checks?

- Linting, formatting, and static analysis on the changes.
- Fast-running unit tests with minimal environment dependencies.
- Type checking, commit conventions, file structure, and repository policies.
- Early feedback for the author as soon as new commits are pushed to the source branch.

These jobs can typically run on general-purpose runners and do not require access to production environments. Do not grant sensitive secrets to pipelines from forks or untrusted code just because a job needs to download dependencies.

## 3. Merged results pipelines: checking the temporary merge commit

A merged results pipeline uses a temporary merge commit created by GitLab from the MR's source branch and target branch. The pipeline runs on this merged result to check the expected code state if the MR were merged at that moment.

```text
main:                     A---B---C---D
                              \       \
feature/payment:               E---F---M*
                                      ^
                        temporary merge commit

Merged results pipeline checks M* (F combined with D).
```

`M*` is a temporary merge commit created by GitLab for the pipeline. It does not mean the MR has been merged into the target branch. When the target branch changes, the expected merged result also changes; a new pipeline must be created to verify the new state.

### When to use merged results?

- Building the entire application with the target's latest dependency and API versions.
- Integration tests when both source and target modify schemas or contracts.
- Compatibility checks across shared modules.
- E2E tests on an application built from the expected merged state.
- Mandatory quality gates before allowing a merge.

Merged results pipelines must be enabled in project settings with appropriate MR pipeline configuration. Availability also depends on GitLab edition/version and project pipeline prerequisites. If you do not see a merged result pipeline, check project settings, `.gitlab-ci.yml`, and the MR's mergeability status.

## 4. Identifying the pipeline type in `.gitlab-ci.yml`

All MR pipeline types have `CI_PIPELINE_SOURCE=merge_request_event`. You can use `CI_MERGE_REQUEST_EVENT_TYPE` to distinguish event types in GitLab versions supporting this variable:

| `CI_MERGE_REQUEST_EVENT_TYPE` value | Meaning |
| --- | --- |
| `detached` | Detached merge request pipeline checking the source branch |
| `merged_result` | Merged results pipeline checking the temporary merge commit |
| `merge_train` | Pipeline running for a merge train, checking the merged state in queue order |

Example creating dedicated jobs for each objective:

```yaml
stages:
  - source-check
  - integration-check

source-branch-checks:
  stage: source-check
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "detached"'
  script:
    - ./scripts/lint.sh
    - ./scripts/test-unit.sh

merged-result-checks:
  stage: integration-check
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - ./scripts/build.sh
    - ./scripts/test-integration.sh
```

The first job is added only to detached MR pipelines; the second job is added only to merged results pipelines. In real projects, ensure required jobs are present in the right pipeline types and not accidentally excluded by `workflow:rules`.

### Useful predefined variables

| Variable | Meaning and usage |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Pipeline creation source; MR pipelines have the value `merge_request_event` |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Type of MR pipeline such as `detached`, `merged_result`, or `merge_train` |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Source branch name of the MR |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Target branch name of the MR |
| `CI_MERGE_REQUEST_IID` | IID of the merge request within the project |
| `CI_MERGE_REQUEST_DIFF_BASE_SHA` | Base commit used to determine the MR diff |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` | SHA of the source branch in supported contexts; may be empty in detached MR pipelines |
| `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` | SHA of the target branch in supported contexts; may be empty in detached MR pipelines |
| `CI_COMMIT_SHA` | Commit the current pipeline is running on; for merged result, this is the temporary merge commit |

Do not assume every MR variable has a value in every pipeline type. In particular, source/target branch SHAs may only be provided in merged results pipelines depending on the GitLab version. When tracing is needed, log available non-sensitive metadata and check the pipeline type before using them.

A diagnostic job can safely print information:

```yaml
show-mr-context:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "MR event type: $CI_MERGE_REQUEST_EVENT_TYPE"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "Commit under test: $CI_COMMIT_SHA"
    - echo "Source SHA: ${CI_MERGE_REQUEST_SOURCE_BRANCH_SHA:-not-provided}"
    - echo "Target SHA: ${CI_MERGE_REQUEST_TARGET_BRANCH_SHA:-not-provided}"
```

Do not print the entire environment with `env` or `printenv`; jobs may receive CI/CD variables containing secrets.

## 5. Enabling and configuring merged results pipelines

For GitLab to create merged results pipelines, the project must enable the corresponding feature under merge request/pipeline settings depending on the GitLab version in use. `.gitlab-ci.yml` must also allow MR pipelines to be created, typically via `workflow:rules` or job `rules` with the condition `CI_PIPELINE_SOURCE == "merge_request_event"`.

Example workflow configuration allowing MR pipelines and branch pipelines when no MR is open:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
```

The first rule allows pipelines in the MR context. The second rule blocks push-triggered branch pipelines when the branch already has an open MR, avoiding two duplicate pipelines for the same push. The last rule still allows branch pipelines when no MR exists yet. Adjust the order and conditions according to project policy; if the project needs both branch pipelines and MR pipelines, clearly define each type's purpose.

### Merge conflicts

If GitLab cannot create a merged result because of unresolved conflicts, the merged results pipeline cannot test a valid merge commit. The author must update the source branch with the target and resolve the conflicts. A detached MR pipeline can still check the source branch alone, but it does not prove that the MR can merge or that the integrated result will pass.

Do not treat passing unit tests on the source branch as proof that the merged result has been tested. Check the pipeline status aligned with the project's merge policy.

## 6. Why source branch check results can differ from merged results

Several typical scenarios:

### Target branch changed an API

The source branch calls `calculateTotal()` using the old signature. Unit tests on the source branch pass because the source still has the old implementation. Meanwhile, the target branch changed the parameters or return type. A merged result pipeline builds and tests with both changes and can catch the compile error or integration failure.

### Both sides modified the same configuration

The source updated a dependency version, while the target also updated a plugin or runtime. Each branch may build on its own, but the combined result causes a configuration conflict or plugin incompatibility. Merged result tests the combined state.

### Schema and consumer changes

The source adds a new field to the application, while the target modifies a migration or schema. Integration tests on the merged result can catch consumers reading incorrect data or incompatible migrations.

### Tests existing on only one side

The source branch has new tests, while the target branch has other new tests or code. A detached pipeline only sees the source; the merged result includes both. Thus, the merged result is the right place to verify quality gates before merging.

## 7. Artifacts must belong to the exact code state being checked

Detached pipelines and merged results pipelines are two distinct pipelines with different running commits and job IDs. If a downstream job needs binaries from the merged result, retrieve artifacts from the build job in that same merged results pipeline. Do not retrieve artifacts from an earlier branch pipeline just because the filenames or branch names match.

Example:

```yaml
stages:
  - build
  - verify

build-merge-result:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - ./scripts/build.sh
    - printf '%s\n' "$CI_COMMIT_SHA" > dist/BUILD_COMMIT.txt
  artifacts:
    paths:
      - dist/
    expire_in: 2 days

verify-merge-result:
  stage: verify
  needs:
    - job: build-merge-result
      artifacts: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - test -f dist/BUILD_COMMIT.txt
    - test "$(cat dist/BUILD_COMMIT.txt)" = "$CI_COMMIT_SHA"
    - ./scripts/test-integration.sh dist/
```

`CI_COMMIT_SHA` in a merged results pipeline represents the merged commit under test. The metadata file helps the verify job confirm the artifact was built from that same commit. If using artifacts from another pipeline, explicitly match the pipeline ID, source commit, and pipeline type.

Artifacts from a detached pipeline can be useful for source review, but must not be used in place of merged result artifacts when the goal is releasing an integrated state. When deploying after merging, build or promote packages for the actual commit on the target branch and record traceability metadata.

## 8. Organizing quality gates across both pipeline types

A balanced design typically uses source checks for fast feedback and merged result checks for integration verification. For example:

| Job group | Detached source pipeline | Merged results pipeline |
| --- | --- | --- |
| Lint/format | Yes | Can be skipped if redundant execution is unnecessary |
| Unit tests | Yes, prioritize speed | Can be re-run if results depend on code combinations or a complete quality gate is required |
| Build | Can run a fast compile check | Should build the merged state before integration testing |
| Integration tests | Only when checking the source independently is beneficial | Should run when compatibility with the target must be confirmed |
| E2E tests | Usually unnecessary for every source push | Can run on a review environment from the merged result if cost permits |
| Publish release | Do not publish stable artifacts from an unmerged source branch | Usually waits for merge into a protected branch/tag and release quality gates |

There is no need to duplicate every job if the cost is high. You can use source pipelines for fast feedback and merged result pipelines for mandatory integration checks. What matters is that rules and required check statuses accurately reflect the goal; never allow an MR to merge just because one pipeline type did not run the merged result verification job.

### Combined quality gate example

```yaml
stages:
  - fast-check
  - integration

mr-source-fast-check:
  stage: fast-check
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "detached"'
  script:
    - ./scripts/lint.sh
    - ./scripts/test-unit.sh

mr-merged-integration:
  stage: integration
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - ./scripts/build.sh
    - ./scripts/test-integration.sh
    - ./scripts/test-contract.sh
```

If a project uses merged results as a mandatory condition, configure merge checks/approvals so an MR cannot merge when a merged result pipeline has not passed or does not exist as required. A job excluded by `rules` cannot act as a quality gate if the project does not require that pipeline type.

## 9. Merge trains: checking in the expected merge order

A merged results pipeline tests the source branch against the target branch at the time the merge result is created. However, in a team with multiple MRs waiting to merge, the target branch can change when another MR merges first. An MR passing against the current target may still conflict or fail when combined with MRs ahead of it in the queue.

Merge trains solve this problem by queuing MRs and creating pipelines on the expected merged results in order. A merge train pipeline can include changes from the MR under consideration along with the MRs ahead of it in the train. If an earlier MR fails or is removed from the queue, GitLab can recreate the merged state for the MRs behind it.

```mermaid
flowchart TD
    A[Target branch main] --> B[MR A]
    B --> C[Merge train pipeline A]
    C --> D[MR B combined after MR A]
    D --> E[Merge train pipeline B]
    E --> F[MR C combined after A and B]
    F --> G[Merge train pipeline C]
    G --> H{Pipeline passed?}
    H -- Yes --> I[Allow merge in order]
    H -- No --> J[Remove or update failed MR and recalculate train]
```

Merge trains fit repositories with many concurrent MRs that need to ensure the merge sequence keeps passing. They must be enabled and configured in the project, and pipelines must support the merge train event. Not every project needs merge trains: for small teams, merged results pipelines may already suffice.

## 10. Security when running MR pipelines

MR pipelines often execute code submitted by the change author, including `.gitlab-ci.yml` and scripts. For MRs from forks, the code may come from outside the project. Therefore:

- Do not grant production secrets to detached or merged result pipelines from untrusted code.
- Restrict privileged runners, Docker sockets, and internal network access in MR pipelines.
- Separate runners for untrusted MRs from deployment runners or runners with production access.
- Protect variables and environments; understand protected ref conditions and options for providing protected variables to MRs.
- Do not let MR pipelines publish stable packages or write to caches shared with protected pipelines.
- Inspect changes to `.gitlab-ci.yml`, includes, and scripts invoked by jobs as part of the review.

A merged results pipeline does not automatically make source code trustworthy. It only changes the commit content being checked. Runner permissions and secrets must still be restricted by MR source, ref, and project policy.

## 11. Diagnosing when a pipeline is the wrong type or checks the wrong content

| Symptom | Possible cause | Troubleshooting direction |
| --- | --- | --- |
| MR only has detached pipelines | Merged results is not enabled, project lacks prerequisites, or workflow/job rules disallow it | Check project settings, MR mergeability, and `CI_PIPELINE_SOURCE`/event type |
| No MR pipeline exists | `.gitlab-ci.yml` has no rule matching `merge_request_event` or workflow blocks the pipeline | Add the proper rule and check workflow rule order |
| Merged result job does not appear | Job rule only allows `detached`, or event type variable does not match | Check `CI_MERGE_REQUEST_EVENT_TYPE` in the pipeline |
| Merged result is not created | MR has conflicts or source/target state cannot be merged | Update the source branch and resolve conflicts |
| Source tests pass, but merged result fails | Target changes caused compatibility issues or integration conflicts | Read build/integration logs on the merge commit and fix the two-sided interaction |
| Artifact does not match the commit under test | Consumer downloaded artifact from a detached pipeline or another pipeline/ref | Use `needs` within the same merged result pipeline and verify SHA metadata |
| Old merged result pipeline still passes, but target changed | Target branch updated after merge commit creation | Re-run/wait for a new merged result pipeline and verify the latest status |
| Duplicate pipelines occur | Workflow allows both push and MR pipelines to run together | Design `workflow:rules` to specify which pipeline should run |
| Merge train pipeline does not appear | Merge trains not enabled, MR not in train, or rules disallow `merge_train` event type | Check train settings and job rules |

Verification workflow:

1. Open the pipeline attached to the MR and identify its source, event type, and commit SHA.
2. Check the source/target branches and when the target was last updated.
3. Confirm the project has merged results or merge trains enabled if that pipeline type is expected.
4. Inspect `workflow:rules` and job `rules` for matching pipeline types.
5. Verify artifacts are produced and downloaded within the same pipeline, not mistakenly pulled from a source pipeline.
6. If the target changed or the MR has conflicts, update the source and wait for a new pipeline.
7. Ensure merge checks require the proper quality gates before merging.

## 12. Merge request verification design checklist

- Identify which jobs check source branch code alone and which check the merged state.
- Use `CI_PIPELINE_SOURCE=merge_request_event` to identify MR pipelines.
- Use `CI_MERGE_REQUEST_EVENT_TYPE` when separating `detached`, `merged_result`, and `merge_train`.
- Run lint/unit tests early on the source branch for fast feedback.
- Run build/integration/contract or E2E tests on the merged result when target compatibility must be confirmed.
- Do not treat a passing detached pipeline as proof that the merged result passed.
- Use artifacts from the exact pipeline/commit under test; record SHA and pipeline ID metadata.
- Handle merge conflicts and target branch drift with a new pipeline.
- Configure merge checks to require the appropriate quality gates.
- Restrict secrets, runners, and publish permissions for MR pipelines, especially from forks.
- Consider merge trains when multiple MRs are merged concurrently.

Checking the source branch confirms the author's changes work in that branch's isolated state. Checking the merged result confirms those changes are compatible with the target branch at the expected point of integration. When pipelines clearly separate both goals, use the right artifacts, and apply appropriate quality gates, teams can catch defects early while protecting main branch quality.
