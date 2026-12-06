# Preventing Duplicate Branch Pipelines and Merge Request Pipelines

When a branch already has an open merge request, each new commit push can cause GitLab to create two pipelines for the same change: a branch pipeline from the push event and a merge request pipeline for the merge request. If both run the same test suite, the team wastes runner capacity, loses time, and struggles to determine which result is the authoritative check gate before merging.

Pipeline creation can be controlled globally using `workflow: rules`. This lesson belongs to the **workflow and rules** chapter of the **Hands-on GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. Learners will identify why duplicate pipelines occur, use `CI_OPEN_MERGE_REQUESTS`, order rules by priority, preserve other pipeline sources, and verify results after configuration.

## 1. Why Do Two Pipelines Appear?

GitLab can create pipelines from multiple events. Two common sources in this scenario are:

- **Branch pipeline:** created when pushing to a branch. The `CI_PIPELINE_SOURCE` value is `push`.
- **Merge request pipeline:** created for a new merge request or when the source branch is updated. The `CI_PIPELINE_SOURCE` value is `merge_request_event`.

Suppose branch `feature/payment` is pushed for the first time and then a merge request is opened into `main`. While the merge request is open, the developer continues editing code and pushes new commits. If the configuration allows both pipeline types, GitLab can create:

1. A branch pipeline checking the commit pushed to `feature/payment`.
2. A merge request pipeline checking the changes in the merge request context.

Both pipelines may run identical lint, unit test, or dependency check jobs. These are duplicate pipelines in terms of verification purpose, even though each pipeline has its own source and context.

### Distinguishing the Two Pipelines

| Characteristic | Branch pipeline | Merge request pipeline |
|---|---|---|
| Common trigger event | Pushing a commit to a branch | Creating or updating a merge request |
| `CI_PIPELINE_SOURCE` | `push` | `merge_request_event` |
| Context | The pushed branch | The merge request and source/target branches |
| Common goal | Verify changes on the branch | Provide check results for review and merge decisions |

A detached merge request pipeline checks the contents of the source branch. If the project enables merged results pipelines, the checked content can be a temporary merge commit between the source branch and target branch. Either way, the pipeline source is still identified by `merge_request_event`.

## 2. workflow: rules Decides Whether a Pipeline Is Created

GitLab has two commonly used condition levels:

- `workflow: rules` decides **whether a pipeline is created**.
- `rules` inside a job decides **which jobs are included in a created pipeline**.

`workflow: rules` is evaluated before GitLab creates a pipeline and before evaluating individual job rules. GitLab evaluates rules from top to bottom; the first matching rule determines the behavior. If the matching rule has `when: never`, the pipeline is not created. If no rule matches, the pipeline is not created either.

For GitLab to create a merge request pipeline, the configuration in the root `.gitlab-ci.yml` file must have a rule matching `CI_PIPELINE_SOURCE == "merge_request_event"`, either directly in `workflow: rules` or in a job's `rules`. When using `workflow: rules`, place the merge request rule before the rule rejecting duplicate branch pipelines.

Therefore, when eliminating branch pipelines that duplicate merge request pipelines, handle it in `workflow: rules`. Excluding a few jobs at the job level does not stop GitLab from creating the branch pipeline; that pipeline still exists and can run other jobs.

## 3. Detecting Branches with Open Merge Requests via CI_OPEN_MERGE_REQUESTS

In branch pipelines, GitLab provides the `CI_OPEN_MERGE_REQUESTS` variable to indicate which open merge requests currently use the branch as their source branch. This variable contains a list of project paths and IIDs of up to four merge requests associated with the branch.

Some key variables:

| Variable | Meaning and usage |
|---|---|
| `CI_PIPELINE_SOURCE` | Identifies the pipeline trigger source, e.g., `push`, `merge_request_event`, `schedule`, `web`, `api` |
| `CI_COMMIT_BRANCH` | Name of the branch being built in a branch pipeline; absent in merge request pipelines and tag pipelines |
| `CI_COMMIT_TAG` | Name of the tag being built in a tag pipeline; absent in regular branch pipelines |
| `CI_OPEN_MERGE_REQUESTS` | List of open merge requests whose source branch is the current branch; commonly used to detect duplicate branch pipelines |
| `CI_MERGE_REQUEST_IID` | IID of the merge request in a merge request pipeline |

The condition commonly used to detect a duplicate branch pipeline is:

```yaml
'$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
```

This condition indicates the pipeline is tied to a branch and that branch has an open merge request. However, if the goal is solely to exclude push-triggered branch pipelines, check `CI_PIPELINE_SOURCE == "push"` as well. Scoping by source avoids accidentally blocking pipelines created by the API, triggers, or schedules simply because they also target a branch with an open merge request.

## 4. Configuring workflow to Keep Merge Request Pipelines and Drop Duplicate Branch Pipelines

The following pattern keeps merge request pipelines, drops push-triggered branch pipelines when the branch already has an open merge request, and still allows branch pipelines when no merge request exists:

```yaml
workflow:
  rules:
    # Always allow creating merge request pipelines.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Drop push-triggered branch pipelines if the branch already has an open merge request.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Allow pushes to branches without an open merge request.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Allow tag pushes.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

    # Allow scheduled pipelines and manually run pipelines from the UI.
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'

    # Allow other sources if the project uses them.
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'

    # Reject any sources not listed above.
    - when: never

stages:
  - verify

lint:
  stage: verify
  script:
    - echo "Lint source code"

unit_tests:
  stage: verify
  script:
    - echo "Run unit tests"
```

How GitLab evaluates the example above:

1. If the source is `merge_request_event`, the first rule matches and GitLab creates a merge request pipeline.
2. If the source is `push`, a branch name is present, and `CI_OPEN_MERGE_REQUESTS` is non-empty, the second rule matches with `when: never`; the branch pipeline is dropped.
3. If pushing to a branch without an open merge request, the third rule allows creating a branch pipeline.
4. If pushing a tag, the fourth rule allows creating a tag pipeline.
5. Schedule, web, API, trigger, and parent/child pipeline sources are created only if a corresponding allow rule exists.
6. Unlisted sources are rejected by the final rule.

Rules for `api`, `trigger`, `pipeline`, and `parent_pipeline` in the example only need to be kept if the project actually uses those sources. If the organization uses other sources, add explicit conditions for them. Do not add `when: always` as a final rule that unintentionally opens up all sources.

### Why Must the Condition Be Scoped by push?

You may encounter a pipeline created from the API or a trigger for a branch that has an open merge request. If the exclusion rule checks only `CI_COMMIT_BRANCH` and `CI_OPEN_MERGE_REQUESTS`, that pipeline could also be blocked even though it is not a duplicate push-triggered branch pipeline.

The condition:

```yaml
- if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
  when: never
```

only rejects pipelines whose source is push, that have a branch, and where that branch has an open merge request. Schedules or API calls are not excluded by this rule; they still need to match an allow rule further down.

## 5. Why Does Rule Order Matter?

GitLab stops at the first matching rule. Therefore, the rule for merge request pipelines must precede the rule excluding duplicate branch pipelines.

Correct example:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
```

If the branch-pipeline exclusion rule is written too broadly or placed before the merge request rule, the configuration can drop pipelines that need to be kept. In particular, do not use a generic condition like `$CI_COMMIT_BRANCH` with `when: never` without specifying the pipeline source, because branch pipelines are not always created by pushes.

Also distinguish rule order at the workflow level from rule order at the job level. Both use a first-match mechanism, but they have different effects:

- A workflow rule matching `when: never` prevents the entire pipeline from being created.
- A job rule matching `when: never` only excludes that job from the pipeline; other jobs can still run.

## 6. Combining workflow and Job-Level rules

Once workflow decides which pipeline sources are allowed, each job can still use `rules` to choose which pipeline types it serves.

For example, lint and unit tests run for both valid branch pipelines and merge request pipelines; the packaging job runs only on the default branch or tags:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never

stages:
  - verify
  - package

lint:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./ci/lint.sh

unit_tests:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./ci/test.sh

package_release:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - ./ci/package.sh
```

In the example, workflow ensures no push-triggered branch pipeline is created when the branch already has an open merge request. Both verification jobs run in merge request pipelines and allowed branch pipelines. The packaging job appears only on the default branch or tags.

Real-world configurations should be adjusted to the project's release strategy. If the packaging job needs to run in merge requests to validate test artifacts, add an appropriate rule. If the job has release permissions, add environment and access controls.

## 7. Scenarios to Watch Out For

### Newly Created Merge Request

When a developer pushes the first commit, a merge request may not exist yet at the moment GitLab creates the branch pipeline. At that point `CI_OPEN_MERGE_REQUESTS` has no value and the branch pipeline is still created. Once the merge request is opened, subsequent pushes can create only the merge request pipeline.

Workflow cannot retroactively delete a pipeline that was already created before the merge request existed. Therefore, seeing two pipelines initially can be normal behavior given the order of events.

### Branch with Multiple Open Merge Requests

One branch can be the source of multiple merge requests. `CI_OPEN_MERGE_REQUESTS` can contain multiple entries. The condition only needs to check that the variable has a value to determine that there is an open merge request; there is no need to compare against a specific IID.

### Scheduled or API Pipelines

A schedule running on a branch with an open merge request may still need to execute. If the exclusion rule checks only the branch and `CI_OPEN_MERGE_REQUESTS`, the schedule may be blocked unintentionally. Scope the deduplication rule with `CI_PIPELINE_SOURCE == "push"` and explicitly allow schedule/API sources if the project needs them.

### Tag Pipelines

Tag pipelines also have the `push` source, but `CI_COMMIT_TAG` has a value and `CI_COMMIT_BRANCH` does not. Therefore, the branch pipeline blocking condition in the example does not exclude tag pipelines. However, workflow must include a rule for tags if the project needs pipelines when pushing tags.

### Merge Requests from Forks

Merge requests from forks still use the `merge_request_event` source when pipelines run in the merge request context. Keeping merge request pipelines does not automatically grant access to the parent project's secrets. Continue enforcing runner policies, protected variables, and review of untrusted source code.

## 8. Verifying Configuration After Changes

After updating `workflow: rules`, verify the following cases on a test project or appropriate branch:

| Scenario | Expected outcome |
|---|---|
| Push to a branch without a merge request | Branch pipeline is created |
| Open a merge request from that branch | Merge request pipeline is created |
| Push a new commit while the merge request is open | Merge request pipeline is created; no duplicate push-triggered branch pipeline |
| Push a tag | Tag pipeline is created if workflow allows it |
| Schedule on a branch with a merge request | Still runs if schedule source is allowed |
| Trigger pipeline via API or trigger | Runs or is rejected strictly according to declared source policy |

Verification procedure:

1. Open **Build > Pipelines** and note the sources and pipeline types before editing the configuration.
2. Use CI Lint or the equivalent configuration validation tool in GitLab to catch syntax errors.
3. Push a commit to a branch without a merge request and confirm a branch pipeline is created.
4. Open a merge request from that branch and confirm a merge request pipeline appears.
5. Push another commit to the branch with the open merge request; check that only a merge request pipeline is created for that update.
6. Test tags or schedules if the project uses these sources to confirm workflow does not block them by mistake.
7. Inspect `CI_PIPELINE_SOURCE` in a diagnostic job log if results differ from expectations.

You can add a temporary diagnostic job:

```yaml
show_pipeline_source:
  stage: verify
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Branch: $CI_COMMIT_BRANCH"
    - echo "Tag: $CI_COMMIT_TAG"
    - echo "Open merge requests: $CI_OPEN_MERGE_REQUESTS"
```

This job lets you observe the variables across each pipeline type. Do not print secrets or sensitive environment variables to logs. After testing, you can remove the diagnostic job if the project does not need to keep it.

## 9. Common Mistakes When Preventing Duplicate Pipelines

- **Using only job-level `rules`.** Jobs may be excluded, yet the branch pipeline is still created, resulting in an empty pipeline or running other jobs.
- **Placing the `merge_request_event` rule after an overly broad rejection rule.** Merge request pipelines can be blocked before reaching the allow rule.
- **Not checking `CI_PIPELINE_SOURCE`.** The rule can block schedules, API calls, or triggers on a branch with an open merge request.
- **Forgetting to allow tag pipelines.** Tags have no `CI_COMMIT_BRANCH`; if workflow allows only branches and merge requests, tag pipelines may not be created.
- **Adding `when: always` at the end.** This rule can allow unexpected sources and reintroduce duplicate pipelines.
- **Expecting the first pipeline created before the merge request to be retroactively removed.** A pipeline created before the merge request was opened remains in place.
- **Not checking individual job rules.** Workflow may create a single pipeline correctly, yet required jobs do not appear because job-level rules do not match.

When troubleshooting, check in order: pipeline source, first matching workflow rule, job rules, and finally runner status. This distinguishes a pipeline-creation failure from a job-selection issue or a job waiting for a runner.

## 10. Conclusion

Both a branch pipeline and a merge request pipeline can be created when pushing to a branch with an open merge request. Use `workflow: rules` to allow `merge_request_event`, reject `push`-sourced branch pipelines when `CI_OPEN_MERGE_REQUESTS` is populated, and then allow the branch, tag, schedule, or API sources the project genuinely needs.

Scope deduplication rules by pipeline source, order rules using first-match semantics, and check job-level `rules` as well. A clear workflow saves runner capacity, avoids redundant test runs, and preserves valid pipelines for code review, schedules, and releases.
