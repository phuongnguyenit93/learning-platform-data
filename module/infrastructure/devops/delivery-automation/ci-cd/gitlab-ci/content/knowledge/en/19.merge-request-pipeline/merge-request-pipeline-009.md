# Handling Target Branch Updates, Stale Pipelines, and Outdated Statuses

## Objectives

After this lesson, you can determine which commit a merge request pipeline is checking and whether that status is still valid for the current changes. You will learn what happens when the source branch or target branch changes, how to regenerate check results on the latest content, and how to use merged results pipelines or merge trains to reduce integration risk.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. A merge request is an object that changes over time: new commits can be pushed to the source branch, the target branch can receive commits from other merge requests, and the pipeline configuration itself can change. A previously successful pipeline only proves the content that specific pipeline ran against; you must confirm it still matches the current merge request state.

## Why can an old pipeline status become outdated?

A pipeline is tied to a specific revision and context. When the source branch or target branch changes, the content needing verification may differ from what the earlier pipeline verified.

For example:

1. Merge request `feature/search` is opened from the source branch into `main`.
2. A pipeline runs on commit `A` of the source branch and succeeds.
3. A developer pushes commit `B` to `feature/search`, further modifying the search logic.
4. Commit `A`'s pipeline remains a passing record in history, but it has not checked commit `B`.

Similarly, if `main` receives new commits from another merge request, test results that only ran on an older source branch do not prove that the current source branch combines safely with the new `main`.

Therefore, when reading a pipeline status, always cross-check:

- Which merge request the pipeline belongs to.
- Which commit SHA the pipeline checked.
- Which commit the source branch currently points to.
- Whether the target branch has changed since the pipeline ran.
- Whether the pipeline is a detached MR pipeline, merged results pipeline, or merge train pipeline.
- Whether all required jobs actually ran and succeeded in the pipeline corresponding to the current state.

## What does a detached merge request pipeline check?

A regular merge request pipeline, also called a detached merge request pipeline, runs on the contents of the source branch. It checks changes in the merge request within the source branch context and does not automatically create a commit combining the source branch with the latest version of the target branch.

For example, source branch `feature/search` has commit `A`, and target branch `main` has commit `M1`. A detached pipeline checks the source branch at `A`. If `main` advances to `M2`, the old pipeline still only checked `A`; it does not automatically become a test result for `A` combined with `M2`.

```mermaid
flowchart TD
    A[Source branch: commit A] --> B[Detached MR pipeline]
    C[Target branch: commit M1] --> B
    B --> D[Checks source branch]
    C --> E[Target branch advances to M2]
    D --> F[Old pipeline stays tied to commit A]
    E --> G[Integration state must be re-checked]
```

Detached pipelines are useful for verifying changes proposed by contributors. However, if the target branch changes, a mechanism is needed to check the latest integration result before merging.

## What happens when the source branch changes?

When a developer pushes a new commit to the source branch, GitLab can create a new pipeline according to the merge request configuration. The new pipeline is tied to the new commit and is the result to evaluate for the updated content.

The old commit's pipeline can remain in history. It has traceability value, but does not prove the new commit passed checks. If the old pipeline is still running, it may also continue consuming runner capacity for a superseded revision.

Procedure when the source branch is updated:

1. Confirm the push finished and the source branch points to the new commit.
2. Confirm GitLab created a pipeline for the merge request after that push.
3. Verify the new pipeline's commit SHA matches the expected source revision.
4. Confirm all required jobs ran and were not skipped or marked optional unintentionally.
5. Use only the new pipeline's results when evaluating the current merge request.

If no new pipeline appears, check `workflow:rules`, job `rules`, pipeline creation status, and runner permissions. Do not use a green status from an old pipeline as evidence in place of a pipeline for the new commit.

### Avoiding duplicate pipelines when a branch has a merge request

A single push can create both a branch pipeline and a merge request pipeline if `workflow:rules` does not control the sources. This increases runner load and creates confusion when two pipelines have different job sets or contexts.

The following pattern prioritizes creating MR pipelines when a branch has an open merge request and avoids duplicate branch push pipelines for the same branch:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - test

unit_tests:
  stage: test
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - npm test
```

This is a common pattern for branch and merge request pipelines. If the project needs scheduled, tag, web, or API pipelines, add corresponding rules and verify those sources are still allowed to create pipelines.

## What happens when the target branch changes?

When the target branch receives new commits, a previously run detached MR pipeline has not tested the newly combined content. Looking only at the old pipeline status risks missing conflicts or integration failures that appear when merging the source branch into the latest target branch.

Two approaches are commonly used:

- **Update the source branch:** merge or rebase the latest target branch into the source branch, then push to create a new pipeline on the updated source revision.
- **Use merged results pipelines:** let GitLab create a temporary merge commit between the source branch and target branch and run the pipeline on the merged result.

For branches with a linear history or policies requiring rebasing, follow the team's branch-update workflow. If using merge commits, ensure repository policy permits it and re-verify the merged contents.

## What content does a merged results pipeline check?

A merged results pipeline runs on a temporary merge commit created by GitLab from the source branch and the current target branch. It helps catch errors that only appear when the two branches are combined, such as an API change on the target branch making new code in the source branch incompatible.

```mermaid
flowchart TD
    A[Source branch: commit A] --> C[GitLab creates temporary merge commit]
    B[Target branch: commit M2] --> C
    C --> D[Merged results pipeline]
    D --> E{Required checks succeeded?}
    E -->|No| F[Investigate integration failure]
    E -->|Yes| G[Pipeline condition met for tested state]
```

When merged results pipelines are enabled with an appropriate configuration, GitLab creates a pipeline for the combined result when the source or target branch is updated. This pipeline differs from a detached pipeline; the commit a job sees may be the temporary merge commit rather than the pure source branch SHA.

In MR jobs, you can log the context for investigation:

```yaml
show_mr_context:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Pipeline commit: $CI_COMMIT_SHA"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "MR event type: $CI_MERGE_REQUEST_EVENT_TYPE"
```

In MR pipelines, `CI_MERGE_REQUEST_EVENT_TYPE` can help distinguish `detached`, `merged_result`, and `merge_train` when those pipeline types are used. Use this variable alongside the commit SHA and merge request details to determine exactly what content was checked.

Do not assume `CI_COMMIT_SHA` in a merged results pipeline is the source branch SHA. It may be the SHA of the temporary merge commit. Inspect the source branch, target branch, and event type together when verifying results.

## Merge trains keep check results aligned with merge order

Even when a merged results pipeline succeeds, the target branch can keep changing before the merge request is merged. If multiple merge requests are waiting for the same branch, each individual merge request may pass while their combination in merge order introduces conflicts.

Merge trains solve this by placing merge requests into a queue and running pipelines on the expected integration results in order. A pipeline for a merge request in the train can include changes queued ahead of it.

Merge trains are useful when:

- Multiple merge requests are frequently merged into the same target branch.
- The team wants to test the combined state with earlier queued merge requests.
- Frequent target branch updates quickly make check results stale.
- The project needs to reduce the risk of a merge request breaking the main branch pipeline right after merging.

Merge trains must be enabled and configured in the project, along with prerequisites such as merged results pipelines and merge checks. If the target branch changes or an earlier merge request is removed from the train, GitLab can recreate train pipelines for the updated state.

## Old pipelines, retries, and re-runs

Distinguish these three actions:

| Action | Meaning | Does it test the new target branch? |
| --- | --- | --- |
| Retry a job in an old pipeline | Re-runs a job belonging to the old pipeline and revision. | Does not automatically update against the target branch. |
| Run pipeline again on the same source commit | Creates a new run for the selected revision. | Does not automatically combine the new target branch if it is still a detached pipeline. |
| Update source branch or use merged results/merge train | Creates a new check context matching the current source/target state. | Yes, if the pipeline runs on the merged result or on a source updated with the target. |

Retrying an old job can be helpful when a runner hits a transient failure, but it does not turn an old pipeline into a check for a new commit or a new target branch. If the merge request context has changed, a new pipeline on the corresponding content is required.

### Auto-cancel redundant pipelines

GitLab can be configured to automatically cancel older pipelines when a newer pipeline starts on the same ref. This mechanism saves runner resources when developers push repeatedly, but does not replace determining which pipeline matches the current merge request state.

You can mark test jobs as safe to cancel when a pipeline becomes redundant:

```yaml
unit_tests:
  stage: test
  interruptible: true
  script:
    - npm ci
    - npm test
```

Only mark `interruptible: true` on jobs that are safe to stop mid-execution. Do not arbitrarily apply it to jobs with side effects such as deployments, package publishing, or migrations. Auto-cancel behavior depends on project settings and pipeline cancellation modes; check your GitLab instance's actual configuration.

An older pipeline being canceled does not prove the new pipeline succeeded. Merge checks still require a passing status from a pipeline matching the current changes.

## Keeping merge checks tied to the latest state

In your GitLab project, enable the **Pipelines must succeed** merge check to require a successful pipeline before merging. Then ensure the pipeline actually checks the latest content:

- `workflow:rules` allows creating MR pipelines.
- Required jobs appear in the corresponding pipeline and have `allow_failure: false`.
- Tests and scripts return accurate exit codes; do not use `|| true` to mask errors.
- If checking combined content with a new target branch is needed, enable merged results pipelines or enforce a source branch update workflow.
- For continuous merge flows, consider merge trains.
- Confirm the latest pipeline attached to the merge request succeeded; do not rely on a green pipeline from an old commit.

Projects can also enable **Reset approvals on push** or an equivalent policy to require re-review when the source branch receives new commits. This configuration prevents approvals from remaining valid after reviewed content has changed. Behavior and exact option names depend on the GitLab version and project policy.

## Checking whether a pipeline is still valid

When reviewing a merge request, use this checklist:

1. **Source revision:** did the pipeline check the latest commit of the source branch?
2. **Target revision:** has the target branch received new commits since the pipeline ran?
3. **Pipeline type:** is this a detached, merged result, or merge train pipeline?
4. **Required jobs:** did all mandatory checks appear and succeed?
5. **Pipeline status:** is a newer pipeline running, failed, or canceled?
6. **Merge requirements:** are `Pipelines must succeed`, approvals, and protected branch rules still satisfied?
7. **Artifacts:** do artifacts being deployed come from a verified pipeline for the right revision?

For deploy jobs, do not download a generic artifact from an old pipeline or a branch artifact of unclear revision. Tie artifacts to a verified pipeline/job and commit; record checksums or digests when release artifact traceability is needed.

## Diagnosing common cases

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| MR still shows a green pipeline, yet the source branch just got a new commit | The green pipeline belongs to the previous commit or a new pipeline was not created. | Compare the source branch SHA against the pipeline SHA; check `workflow:rules` and trigger a pipeline for the new commit. |
| Target branch advanced, yet the pipeline remains green | A detached pipeline checks only the source branch, not the new merge result. | Update the source branch or enable merged results pipelines / merge trains. |
| New pipeline is skipped | `workflow:rules` or job `rules` do not match the MR source. | Check `CI_PIPELINE_SOURCE`, event type, and rules of each required job. |
| Old pipeline keeps running after pushing a new commit | Auto-cancel is not enabled, jobs are not interruptible, or cancellation policy does not apply. | Check auto-cancel redundant pipelines settings and evaluate which jobs are safe to interrupt. |
| Retried job, yet merge check status did not update for the new state | Retry belongs to an old pipeline/revision. | Create a new pipeline matching the current source/target state. |
| Merged results pipeline does not appear | Feature is not enabled, source/target cannot form a merge result, or pipeline configuration disallows it. | Check project settings, branch mergeability, and pipeline creation errors. |
| Merge train stops or creates a new pipeline | Target branch or preceding merge requests changed. | Check train status and inspect the pipeline tied to the current queue position. |
| Approvals remain intact after source branch changes | Project has not enabled reset approvals on push or approval policy does not require resetting. | Check merge request approval settings and request re-review when needed. |

When investigating, do not look solely at green/red colors. Cross-check SHA, source/target branches, event type, and pipeline creation time to understand exactly which state was verified.

## Hands-on exercise

1. Create a merge request from `feature/search` into `main` and confirm a detached MR pipeline is created.
2. Record `CI_COMMIT_SHA`, source branch, target branch, and `CI_MERGE_REQUEST_EVENT_TYPE` from the job log.
3. Push a new commit to the source branch; confirm a new pipeline appears and the previous pipeline still represents only the old commit.
4. Update the target branch in a test environment; observe that a detached pipeline does not automatically check the new merged content.
5. Enable merged results pipelines if your GitLab instance supports it; confirm the new pipeline runs on the merged result and the event type reflects the right pipeline type.
6. Enable `Pipelines must succeed`; make a required job fail and confirm merging is blocked.
7. If the project uses merge trains, add two test merge requests to the train and observe pipelines being created in integration order.
8. Try retrying a job from an old pipeline and explain why that action does not update the tested target branch or commit.

Upon completion, you can identify which pipeline remains valid for the current merge request state. Cross-checking commits, target branches, and pipeline types helps teams avoid relying on stale results, while using merged results pipelines or merge trains to verify the content that will actually enter the target branch.
