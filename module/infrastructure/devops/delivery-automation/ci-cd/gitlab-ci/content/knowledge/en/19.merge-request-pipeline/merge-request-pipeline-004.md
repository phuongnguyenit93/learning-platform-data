# Merged Results Pipelines and Merge Trains When Features Are Available

In GitLab CI/CD, a regular merge request pipeline tests the content of the source branch. It does not fully check the result when the source branch is merged with the target branch. When the target branch continues to change or multiple merge requests are submitted simultaneously, two changes may each pass isolated tests yet still cause failures when combined.

GitLab provides **merged results pipelines** to test a temporary merge commit between the source branch and the target branch. For projects with many merge requests waiting together, **merge trains** organize changes into a queue and test each merge request together with all changes preceding it. Both mechanisms help catch integration errors before changes enter the target branch.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, and rules to testing, packaging, and deploying. This lesson explains how both pipeline types work, the conditions required to enable them, how to identify them via CI/CD variables, how to organize jobs, and how to handle failures in a merge train pipeline.

## 1. What does a merge request pipeline test?

A merge request pipeline is a pipeline that runs for a merge request when the merge request is created, when new commits arrive on the source branch, or when a user manually re-runs the pipeline from the merge request.

By default, a merge request pipeline runs on the content of the **source branch**. It does not automatically include the latest content of the target branch in that test run.

For example:

- Target branch `main` currently has commit `T`.
- Source branch `feature/cart` has commit `S`.
- The merge request asks to merge `feature/cart` into `main`.

A regular merge request pipeline tests `S`. If `main` receives an additional commit `T2` after the source branch was created, the pipeline on the source branch does not automatically test the interaction between `S` and `T2`.

This is still useful for checking the merge request author's changes, but it is not enough to verify the post-merge outcome. That is the gap merged results pipelines and merge trains address.

## 2. Merged results pipelines create a temporary merge commit

A merged results pipeline is a type of merge request pipeline that runs on a **temporary merge commit**. GitLab creates this commit by combining the source branch and target branch contents at the time the pipeline is prepared.

The temporary commit:

- Includes changes from both the source branch and the target branch.
- Is not written to the source branch or the target branch.
- Is not a commit pushed by the merge request author.
- Can be viewed in the pipeline details to see the exact content tested.

Example:

~~~text
main:                 T1 --- T2
                              \
feature/cart:                  S1 --- S2

Merged result:                 M
                                = merge(T2, S2)
~~~

GitLab creates `M` so the pipeline tests the application after combining `main` and `feature/cart`. If tests fail because the two branches are incompatible, the team discovers the issue before the merge request is merged.

Merged results pipelines are especially useful when:

- The target branch changes frequently while a merge request is under review.
- Changes in different directories can affect one another.
- Integration testing is needed on the exact content expected to enter the target branch.
- The team wants to reduce issues appearing right after merging.

### When GitLab cannot create a merge commit

If changes on the source branch conflict with the target branch, GitLab cannot create a temporary merge commit. In that case, a merged results pipeline cannot run; GitLab runs a regular merge request pipeline instead.

Therefore, inspect the pipeline label and actual commit before concluding that a test run included the target branch. When conflicts exist, update the source branch, resolve conflicts, and run a new pipeline.

## 3. Merge trains test merge requests in a queue

A merged results pipeline tests one merge request together with the target branch. However, it does not account for other merge requests being merged around the same time.

For example, branch `main` is at commit `T`, and two merge requests A and B are both created from that state:

- Pipeline for A tests `T + A` and succeeds.
- Pipeline for B tests `T + B` and also succeeds.
- When both A and B are merged, the actual result is `T + A + B`.

Although both individual pipelines succeeded, the result `T + A + B` can still fail because A and B modify the same API, schema, or configuration. A standalone merged results pipeline does not catch all integration conflicts of this kind.

A **merge train** solves this by placing merge requests into a queue. Each merge request is tested with the target branch and all merge requests ahead of it in the queue.

Suppose the order in the train is A, B, C:

~~~text
Pipeline A:  main + A
Pipeline B:  main + A + B
Pipeline C:  main + A + B + C
~~~

Pipelines can run in parallel, but merging into the target branch still follows queue order. A merge request is merged only when its pipeline succeeds and all merge requests ahead of it have been merged.

### Merge train flow diagram

~~~mermaid
flowchart TD
  T["Target branch main"]
  A["Pipeline A: main + A"]
  B["Pipeline B: main + A + B"]
  C["Pipeline C: main + A + B + C"]
  M1["Merge A"]
  M2["Merge B"]
  M3["Merge C"]
  T --> A
  T --> B
  T --> C
  A --> M1
  B --> M2
  C --> M3
  M1 --> M2
  M2 --> M3
~~~

Merge trains suit projects with high merge frequency, where multiple merge requests are often ready simultaneously, or where the default branch must always stay in a passing test state.

## 4. Comparing the three pipeline types

| Characteristic | Merge request pipeline | Merged results pipeline | Merge train pipeline |
| --- | --- | --- | --- |
| Content tested | Source branch | Source branch combined with target branch | Target branch combined with the current merge request and preceding merge requests in the train |
| Commit running the pipeline | Commit on the source branch | Temporary merge commit | Temporary merge commit matching queue state |
| Checks integration with target branch | No | Yes | Yes |
| Checks interaction with other queued merge requests | No | No | Yes |
| Runs in a queue | No | No | Yes |
| Depends on advanced features | No | Yes | Yes |
| Event type label | `detached` | `merged_result` | `merge_train` |

You can remember the difference as follows:

- Merge request pipelines test source branch changes.
- Merged results pipelines test source branch changes combined with the target branch.
- Merge train pipelines test changes combined with the target branch and earlier queued changes in the train.

Both merged results pipelines and merge trains are types of merge request pipelines. They use a temporary commit mechanism, so scripts should not assume `CI_COMMIT_SHA` is always the latest commit on the source branch.

## 5. Availability conditions and permissions to enable features

According to current GitLab documentation:

| Feature | Tier | Platform |
| --- | --- | --- |
| Merge request pipelines | Free, Premium, Ultimate | GitLab.com, GitLab Self-Managed, GitLab Dedicated |
| Merged results pipelines | Premium, Ultimate | GitLab.com, GitLab Self-Managed, GitLab Dedicated |
| Merge trains | Premium, Ultimate | GitLab.com, GitLab Self-Managed, GitLab Dedicated |

For GitLab Self-Managed, administrators must ensure the installed version and license support the feature. Menu names or certain options may vary by version.

To enable merged results pipelines, the user needs Maintainer or Owner permissions. The repository must be hosted on GitLab and `.gitlab-ci.yml` must be configured to run merge request pipelines.

To enable merge trains, additional prerequisites apply:

- The project already has merged results pipelines enabled.
- Pipelines are configured for merge requests.
- The person enabling it has Maintainer permissions.
- The repository is a GitLab repository, not an external repository.

If a project does not have a supporting tier or version, you can still use regular merge request pipelines to check the source branch. Do not assume that merely adding YAML keywords can enable these two advanced features.

## 6. Configuring merge request pipelines in .gitlab-ci.yml

GitLab requires pipelines to identify merge request events using the condition `CI_PIPELINE_SOURCE == "merge_request_event"`.

You can place the condition in `workflow:rules` to control pipeline creation, or in individual job `rules`.

An important point: the condition enabling merge request pipelines must be declared directly in the root `.gitlab-ci.yml` file of the project. Declaring the rule only inside a file loaded via `include` or a component does not satisfy this requirement.

Example `workflow:rules` configuration:

~~~yaml
workflow:
  rules:
    # Allow pipelines dedicated to merge requests.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Avoid creating an extra branch pipeline when the branch already has a merge request.
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Still run branch pipelines when no merge request exists yet.
    - if: '$CI_COMMIT_BRANCH'

    # Allow pipelines for tags.
    - if: '$CI_COMMIT_TAG'

stages:
  - validate
  - test
  - package

validate:
  stage: validate
  script:
    - ./scripts/validate-config.sh

unit_tests:
  stage: test
  script:
    - ./scripts/run-unit-tests.sh
~~~

In the example:

- The first rule allows pipelines when GitLab creates a merge request event.
- The second rule excludes branch pipelines if the branch already has a merge request, avoiding running two pipelines for a single push.
- The third rule keeps branch pipelines for branches without a merge request.
- The final rule allows tag pipelines.

If the project has a different pipeline creation policy, adjust the workflow accordingly. What matters is that merge request events are allowed directly in the root file.

### Configuring individual jobs with rules

If you do not need to control the entire pipeline, you can specify which jobs run in merge request pipelines:

~~~yaml
lint:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/test.sh
~~~

When using `rules`, GitLab evaluates conditions in order from top to bottom and stops at the first matching rule. Avoid placing broad rules at the top if jobs need specific conditions afterward.

## 7. Identifying merged result and merge train with CI/CD variables

GitLab provides the `CI_MERGE_REQUEST_EVENT_TYPE` variable to identify the type of merge request pipeline.

| Value | Meaning |
| --- | --- |
| `detached` | Regular merge request pipeline running on the source branch. |
| `merged_result` | Merged results pipeline running on a temporary merge commit between the source branch and the target branch. |
| `merge_train` | Pipeline running for a merge request in a merge train. |

Some commonly used variables:

| Variable | Meaning |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Source that triggered the pipeline; for merge request pipelines, `merge_request_event`. |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Distinguishes `detached`, `merged_result`, and `merge_train`. |
| `CI_MERGE_REQUEST_IID` | Sequential merge request number within the project. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Source branch name. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Target branch name. |
| `CI_COMMIT_SHA` | Commit the pipeline is testing; in merged result and merge train, this is the temporary merge commit. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` | Latest SHA of the source branch in merged results pipelines. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` | Head SHA of the target branch in merged results pipelines. |

In regular merge request pipelines, `CI_COMMIT_BRANCH` has no value. Use `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` and `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` when you need both branch names.

Do not use `CI_COMMIT_SHA` to assume the pipeline is always running on a commit of the source branch. For merged results and merge trains, GitLab uses the SHA of the temporary merge commit. This is important when recording build metadata, generating artifacts, or sending details to external test systems.

You can print variables to observe the pipeline:

~~~yaml
inspect_merge_context:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "MR event type: $CI_MERGE_REQUEST_EVENT_TYPE"
    - echo "MR IID: $CI_MERGE_REQUEST_IID"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "Pipeline commit: $CI_COMMIT_SHA"
~~~

When inspecting logs, you can determine whether a job is testing the source branch or the merged result. Do not print the entire CI environment because it may expose tokens or sensitive variables.

## 8. Running jobs exclusively for merged results pipelines

Typically, lint and unit test jobs should run for every merge request pipeline. Some integration tests need to run specifically on the merged result to confirm changes work with the latest content of the target branch.

Example:

~~~yaml
stages:
  - validate
  - test
  - integration

lint_mr:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/lint.sh

unit_test_mr:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/unit-test.sh

integration_merged_result:
  stage: integration
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - echo "Testing source branch with target branch"
    - ./scripts/integration-test.sh
~~~

The `integration_merged_result` job is only added to the pipeline when the event type is `merged_result`. It does not run in detached pipelines or merge train pipelines.

If a job needs to run in both merged result and merge train, add two rules or use an appropriate conditional expression:

~~~yaml
integration_test:
  stage: integration
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merge_train"'
  script:
    - ./scripts/integration-test.sh
~~~

Do not add `when: always` at the end of a rule list without considering the possibility of the job being added to both branch pipelines and merge request pipelines. Creating two pipelines for the same push increases CI time and resource consumption.

## 9. Configuring jobs compatible with merge trains

Merge trains use the merge request pipeline configuration. Therefore, jobs that must be tested in the train must be allowed to run when:

```yaml
CI_PIPELINE_SOURCE == "merge_request_event"
```

If a job only allows `CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"`, that job will not run in a merge train. When you need to ensure both flows include integration tests, explicitly configure both event types.

Example:

~~~yaml
stages:
  - validate
  - test
  - integration

validate_mr:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/validate.sh

unit_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/unit-test.sh

combined_change_tests:
  stage: integration
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merge_train"'
  script:
    - echo "Testing combined changes"
    - ./scripts/integration-test.sh
~~~

With this configuration:

- Detached merge request pipelines run validate and unit tests.
- Merged results pipelines run validate, unit tests, and integration tests.
- Merge train pipelines also run all three job groups.

Jobs in the train must verify the integration result of all content GitLab combined into the temporary merge commit. If a script manually checks out the source branch again or changes `CI_COMMIT_SHA` to a different ref, the job may inadvertently skip the changes the train is testing.

## 10. Enabling merged results pipelines in a project

Users with Maintainer or Owner permissions can enable the feature in the GitLab UI:

1. Open the project.
2. Select **Settings > Merge requests**.
3. Locate the **Merge options** section.
4. Enable **Enable merged results pipelines**.
5. Save changes.

Before enabling, verify that `.gitlab-ci.yml` allows merge request pipelines. If you enable the feature while the YAML configuration does not create merge request pipelines, merge requests may become stuck in an unresolved state or pipelines may be dropped.

Once enabled, when a merge request has an appropriate pipeline, GitLab can create a merged results pipeline. In the pipeline list, this pipeline type displays the **merged results** label.

If the temporary merge commit cannot be created due to conflicts, GitLab runs a regular merge request pipeline instead. Check the pipeline label and event type before confirming that tests ran on the merged result.

## 11. Enabling merge trains and adding merge requests to the queue

Merge trains are only available when the project has a supporting tier and version. Users need Maintainer permissions to enable the feature and merge or push permissions on the target branch to add a merge request to the train.

Steps to enable:

1. Open the project.
2. Select **Settings > Merge requests**.
3. Under **Merge options**, ensure **Enable merged results pipelines** is enabled.
4. Enable **Enable merge trains**.
5. Save changes.

To add a merge request to the train:

- Open a ready merge request.
- Select **Merge** if no pipeline is currently running.
- Select **Set to auto-merge** if a pipeline is currently running.
- GitLab places the merge request into the queue and displays its position in the train.

When the first MR enters the train, the first pipeline is equivalent to a merged results pipeline: that MR's source branch is combined with the target branch. When the second MR enters the queue, its pipeline tests the target branch plus both the first MR and the second MR. Subsequent MRs follow the same cumulative rule.

GitLab can run the train's pipelines in parallel, but only merges in order. A passing pipeline for a later MR in the queue does not allow it to bypass an earlier MR.

## 12. What happens when a merge train pipeline fails?

Suppose the queue contains A, B, and C:

- Pipeline A tests `main + A`.
- Pipeline B tests `main + A + B`.
- Pipeline C tests `main + A + B + C`.

If pipeline B fails:

1. B is not merged and is removed from the train.
2. Pipeline A continues running.
3. Pipeline C was testing a combination including B and is no longer valid; GitLab cancels the old pipeline for C.
4. GitLab creates a new pipeline for C with the combination `main + A + C`.
5. If A succeeds and is merged, A's changes become part of the target branch; C continues being tested against the new state.

Old pipelines may be canceled because they test a commit combination that no longer exists in the current queue. This behavior is necessary so outdated test results are not used.

### Can a failed merge train pipeline be retried?

When a merge train pipeline fails and the merge request is removed from the train, the old pipeline itself cannot be retried. The old temporary merge result no longer represents the current queue.

You can:

- Fix the error and add the merge request back to the train so GitLab creates a new pipeline.
- Push a fix commit, then add the merge request back to the train.
- Configure `retry` for jobs prone to transient errors, such as network glitches or flaky test services. If a retry helps the job succeed before the entire pipeline fails, the merge request can stay in the train.

Do not use `retry` to mask reproducible logic or integration errors.

## 13. Distinguishing the commit under test from the source commit

A common point of confusion is the pipeline's SHA. In a detached merge request pipeline, `CI_COMMIT_SHA` is the commit on the source branch. In merged results and merge train pipelines, `CI_COMMIT_SHA` is the temporary merge commit.

The table below helps select the right value:

| Purpose | Variable to inspect |
| --- | --- |
| Identify the exact commit the job is running on | `CI_COMMIT_SHA` |
| Identify the source branch | `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` |
| Identify the target branch | `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` |
| Distinguish MR pipeline type | `CI_MERGE_REQUEST_EVENT_TYPE` |
| Get the source branch SHA in merged results pipelines | `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` |
| Get the target branch SHA in merged results pipelines | `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` |

If a job produces binaries or build metadata, clearly decide the intent:

- To record the exact tested content: record `CI_COMMIT_SHA`.
- To record the merge request's source commit: use the source branch SHA variable when available.
- To record the target branch: use the target branch name and target SHA when available.
- Do not treat the temporary merge commit as a commit pushed to a branch. GitLab creates it for integration testing.

In a merge train, the temporary merge commit may include multiple merge requests. Therefore, artifacts generated from the train must be treated as test outputs of the queued combination. Do not release them as a release binary for a single merge request without an appropriate source and version verification process.

## 14. Impact on rules:changes and compare_to

Jobs often use `rules:changes` to run only when a group of files changes. For merged results pipelines, note that GitLab tests a temporary merge commit containing changes from both the source branch and the target branch.

A configuration using `rules:changes:compare_to` against the target branch may also detect changes already present on the target branch. In that case, the job may run unexpectedly.

Example:

~~~yaml
frontend_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - 'frontend/**/*'
  script:
    - ./frontend/run-tests.sh
~~~

In a merged results pipeline, the temporary merge commit contains both source branch and target branch contents. When comparing against `main`, the rule may see changes from the target branch and trigger the job even when the merge request did not modify the frontend directory.

How to handle this:

- Omit `compare_to` if the default comparison already meets your needs.
- Use more specific path patterns.
- Test `rules:changes` behavior on both detached and merged results pipelines.
- Use Pipeline Editor or pipeline logs to confirm which rule matched.

Do not assume the list of detected files in a merged results pipeline consists solely of files modified by the merge request.

## 15. Test quality and security in merge request pipelines

Merged results and merge trains verify code combinations, but they do not replace code reviews, approvals, or access controls.

Principles to apply:

- **Do not grant production secrets to jobs testing untrusted code.** Source code in a merge request can alter scripts executed on the Runner.
- **Separate test pipelines from release pipelines.** A merge train pipeline checks compatibility of combined changes; it is not automatically a production release step.
- **Keep deployment jobs clearly conditioned.** Only allow deployment when the pipeline belongs to controlled refs, environments, and permissions.
- **Verify appropriate Runners.** Build/test jobs in merge requests should use least-privilege Runners and not contain shared credentials beyond their scope.
- **Do not rely on branch names to determine trustworthiness.** Use protected branches, protected variables, environment protection, and project permissions per policy.
- **Verify artifacts against the exact SHA.** If an artifact is passed to another job, metadata should record the tested commit and the pipeline type that created it.

For merge requests from forks, pipelines are created and run in the fork project by default, using the fork's CI/CD configuration, resources, and variables. Target project members can manually run a pipeline in the target project, but they must review the code and access permissions before allowing a fork pipeline to use sensitive parent project resources.

## 16. Combining pipelines with merge checks

If a project requires merge requests to have a successful pipeline, a Maintainer or Owner can enable **Pipelines must succeed** in the project's merge checks section.

This setting requires the pipeline to complete successfully before merging. If the latest pipeline fails or is canceled, the Merge or Set to auto-merge option may be unavailable.

When using merge trains, also verify:

- The merge request's pipeline has succeeded.
- The merge request remains mergeable.
- There are no conflicts with the target branch or preceding merge requests.
- Required jobs in the pipeline are not excluded by rules.
- If a required job is excluded from merged result or merge train due to event type, fix the rules before using pipeline results as a merge condition.

Do not let a critical test job run only in detached pipelines if the merge policy relies on merged result or merge train pipelines. Otherwise, the advanced pipeline could succeed while missing the integration checks the team expects.

## 17. Troubleshooting common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Merge request has no pipeline | `.gitlab-ci.yml` has no rule for `merge_request_event` | Add `workflow:rules` or job `rules` directly in the root file. |
| Merged results enabled, but MR is unresolved or pipeline dropped | Configuration does not create merge request pipelines | Check `CI_PIPELINE_SOURCE == "merge_request_event"` in the root file. |
| Pipeline labeled merge request instead of merged results | Feature not enabled, unavailable for tier/version, or GitLab cannot create temporary merge commit | Check project settings, license, and conflicts between the two branches. |
| Pipeline runs, but does not test target branch changes | Job ran on a detached MR pipeline | Enable merged results pipelines and verify event type is `merged_result`. |
| Integration job does not run in merge train | Rule only allows `merged_result` | Add a rule for `merge_train`. |
| `CI_COMMIT_SHA` differs from the source branch SHA | Job is running on the temporary merge commit | Use `CI_MERGE_REQUEST_EVENT_TYPE` and the source SHA variable when tracing. |
| `CI_COMMIT_BRANCH` is empty | Job is running in a merge request pipeline | Use `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` and `CI_MERGE_REQUEST_TARGET_BRANCH_NAME`. |
| `rules:changes` job runs unexpectedly | Temporary merge commit contains source and target changes; `compare_to` alters comparison scope | Remove `compare_to`, narrow path patterns, and test actual rule behavior. |
| Two pipelines run for a single push | Branch pipeline and merge request pipeline are both created | Use `workflow:rules` to exclude branch pipelines when the branch already has an MR. |
| Merge train pipeline fails and MR disappears from queue | GitLab automatically removes MRs with failed pipelines or unmergeable states | Read Activity/system notes, fix the error, and re-add the MR to the train. |
| Downstream MR pipeline is canceled | Train composition changed so the old pipeline no longer matches the combination | Wait for GitLab to create a new pipeline or re-add the MR in current order. |
| Cannot retry an old merge train pipeline | MR was removed from the train and the temporary merge result is stale | Re-add the MR to create a new pipeline; use `retry` for transient job failures before removal. |

When investigating a dropped merge train, open the merge request and inspect **Overview > Activity**. GitLab writes system notes explaining the reason, such as pipeline failure, merge conflicts, or inability to create a merge commit with preceding changes.

## 18. Merged results and merge train implementation checklist

- [ ] Confirmed GitLab tier and version support the feature.
- [ ] Root `.gitlab-ci.yml` has a rule for `CI_PIPELINE_SOURCE == "merge_request_event"`.
- [ ] Verified no duplicate branch pipelines are created alongside merge request pipelines.
- [ ] Enabled **Enable merged results pipelines** in Settings > Merge requests.
- [ ] Integration test jobs are configured to run with the appropriate event types.
- [ ] Inspected `CI_MERGE_REQUEST_EVENT_TYPE` in logs.
- [ ] Did not assume `CI_COMMIT_SHA` is always a commit on the source branch.
- [ ] Distinguished `detached`, `merged_result`, and `merge_train`.
- [ ] Verified `rules:changes` and `compare_to` behavior.
- [ ] Enabled merge trains only after merged results pipelines were working.
- [ ] Configured required jobs to run in both merged results and merge trains.
- [ ] Defined how to handle failures in a train pipeline.
- [ ] Audited Runner permissions and secrets for code from merge requests.
- [ ] Configured merge checks aligned with team policy.
- [ ] Tested multiple merge requests entering the train simultaneously to observe pipelines being recreated when the queue changes.

## 19. References

- [Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/) — temporary merge commits, enabling, and resolving conflicts.
- [Merge trains](https://docs.gitlab.com/ci/pipelines/merge_trains/) — merge queues, cumulative pipelines, merge conditions, pipeline cancellation, and troubleshooting.
- [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/) — configuration prerequisites, workflow rules, variables, and fork pipelines.
- [Types of pipelines](https://docs.gitlab.com/ci/pipelines/pipeline_types/) — distinguishing branch, merge request, merged results, and merge train pipelines.
- [Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — `CI_PIPELINE_SOURCE`, `CI_MERGE_REQUEST_EVENT_TYPE`, and merge-request-related variables.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — conditions for including jobs in a pipeline and rule evaluation order.
- [Auto-merge](https://docs.gitlab.com/user/project/merge_requests/auto_merge/) — requiring a successful pipeline before merging.
