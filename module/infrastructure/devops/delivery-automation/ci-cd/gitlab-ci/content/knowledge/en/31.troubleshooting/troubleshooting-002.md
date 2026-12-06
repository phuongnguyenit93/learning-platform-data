# Pipeline Not Created or Jobs Excluded Due to workflow and rules

In GitLab CI/CD, a push may fail to create a pipeline, or a pipeline may appear but miss certain jobs. These two symptoms are commonly related to `workflow:rules` and `rules` configuration. To find the exact cause, first determine whether GitLab stopped at the pipeline creation step or at the job selection step.

`workflow:rules` decides whether a pipeline is created. Once the pipeline is accepted, each job's `rules` decide whether that job is included in the pipeline. Both types of conditions are evaluated when GitLab creates the pipeline, before the runner executes any scripts. Therefore, a job cannot generate a dotenv variable and use that variable to decide whether itself or another job is added to the pipeline.

## 1. Distinguishing Pipeline Not Created from Job Not Added

The configuration processing flow can be visualized in the following steps:

```mermaid
flowchart TD
    A[GitLab receives event or pipeline creation request] --> B[Read and merge CI/CD configuration]
    B --> C{Does workflow:rules allow it?}
    C -->|No matching rule or when: never| D[Pipeline not created]
    C -->|Allowed by matching rule| E[Evaluate each job's rules]
    E --> F{First matching rule?}
    F -->|No matching rule| G[Exclude job from pipeline]
    F -->|Matches with when: never| G
    F -->|Matches and added| H[Job appears in pipeline]
    H --> I[Runner executes job by stage and needs]
```

| Observed symptom | Layer to check first | Diagnostic question |
|---|---|---|
| Push or tag creation produces no new pipeline | `workflow:rules`, event, and ref | Does any pipeline-level rule match this event source? |
| Merge request has no pipeline | `workflow:rules` and conditions enabling MR pipelines | Does the root `.gitlab-ci.yml` have a rule matching `merge_request_event`? |
| Pipeline exists but is missing a job | Job's `rules` | Which rule matches first, or why does no rule match? |
| Job is present but waiting manually | `when: manual`, `allow_failure` | Is this intentional configured behavior? |
| Pipeline reports needed job does not exist | `needs` combined with `rules` | Could the referenced job be excluded in this same pipeline type? |
| Two pipelines run for the same push | `workflow:rules` and overly broad job rules | Are both branch pipeline and merge request pipeline allowed? |

Do not start by editing a job's script when the job has not appeared yet. Scripts only run after GitLab has created the pipeline and selected the job. Identify the right decision layer before changing conditions.

## 2. Understanding Pipeline Sources and Variables Used in Conditions

`CI_PIPELINE_SOURCE` indicates which event requested pipeline creation. A rule comparing the wrong value for this variable can exclude a pipeline or job even when the branch and commit are valid.

| Common value | Meaning | Situation to check |
|---|---|---|
| `push` | Pipeline created by a Git push, including pushes to branches and tags | Distinguish branches from tags using `CI_COMMIT_BRANCH` and `CI_COMMIT_TAG` |
| `merge_request_event` | Merge request pipeline, including supported MR pipeline types | Check rules enabling MR pipelines in the root configuration |
| `schedule` | Pipeline triggered by a schedule | Check whether rules accidentally allow only `push` |
| `web` | User selected New pipeline in the GitLab UI | Check whether rules allow manual runs from the UI |
| `api` | Pipeline created via the Pipelines API | Check whether rules allow the API source |
| `trigger` | Pipeline created using a trigger token | Do not confuse with ordinary downstream pipelines |
| `pipeline` | Multi-project pipeline triggered from another project | Check conditions intended for downstream pipelines |
| `parent_pipeline` | Child pipeline triggered by a parent pipeline | Use this source in the child pipeline configuration |
| `external_pull_request_event` | Pull request event from a supported external platform | Check if the project integrates GitHub pull requests |

Several related variables are commonly used alongside `CI_PIPELINE_SOURCE`:

- `CI_COMMIT_BRANCH` holds the branch name in branch pipelines and schedules running on a branch. This variable is absent in merge request pipelines or tag pipelines, so a condition checking only `CI_COMMIT_BRANCH` will not include those two pipeline types.
- `CI_COMMIT_TAG` holds the tag name in tag pipelines. Use this variable to identify pipelines running on a tag.
- `CI_DEFAULT_BRANCH` is the project's default branch name. Comparing against this variable avoids hardcoding `main` or `master` when configurations are shared across projects.
- `CI_OPEN_MERGE_REQUESTS` contains information about open merge requests associated with the current branch. It is commonly used to switch from branch pipelines to merge request pipelines and avoid running both for the same push.
- `CI_COMMIT_REF_PROTECTED` indicates whether the current ref is protected. You can combine this variable with a tag or branch to restrict release jobs.
- `CI_MERGE_REQUEST_ID` helps identify a merge request context. In a child pipeline, `CI_PIPELINE_SOURCE` is `parent_pipeline`; do not expect it to retain the parent pipeline's `merge_request_event` value.

Read the actual source and ref values in the pipeline details page or safe diagnostic logs. Do not infer the source merely because a user just pushed a commit: a pipeline may be created by a schedule, API, trigger, or another pipeline.

## 3. How GitLab Evaluates `workflow:rules`

`workflow` is a pipeline-level configuration and is evaluated before jobs. When `workflow:rules` is present, GitLab evaluates the rule list from top to bottom. The first matching rule determines the outcome. If no rule matches, the pipeline is not created. If the matching rule specifies `when: never`, the pipeline is also blocked.

In `workflow:rules`, `when` should only be used with `always` or `never`. Job-specific attributes like `needs`, `allow_failure`, and `start_in` have no effect at the workflow level; do not place them here to control dependencies or job execution behavior.

The following example allows merge request pipelines, branch pushes without an open merge request, tag pushes, and scheduled pipelines:

```yaml
workflow:
  rules:
    # Always allow merge request pipelines.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # When branch already has an MR, skip push branch pipeline to avoid duplicates.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Allow pushes to branches without an open MR.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Allow pipelines created by tag pushes.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

    # Allow scheduled pipelines.
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

    # Unlisted sources will not create pipelines.
    - when: never
```

This is an explicit allowlist policy. If a team needs to create pipelines via the UI, API, trigger token, multi-project pipeline, or child pipeline, add rules for the corresponding sources. For example:

```yaml
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
```

Place these allow rules before the final `when: never` rule. Add only the sources the release process actually uses; an overly broad allowlist can create unexpected pipelines.

### 3.1. Why rule order matters

GitLab stops at the first matching rule. Place specific exclusion conditions before broad allow conditions. For example, if `if: '$CI_COMMIT_BRANCH'` comes before the rule blocking branches with open merge requests, the branch pipeline is already allowed and the blocking rule below is never evaluated.

```yaml
workflow:
  rules:
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_OPEN_MERGE_REQUESTS'
      when: never
```

In this misordered example, the first rule matches a branch push with an open merge request. GitLab stops immediately there, so the `when: never` rule is not applied. Reorder them like the workflow example in the previous section.

### 3.2. Enabling merge request pipelines in the right place

For GitLab to create merge request pipelines, the project's `.gitlab-ci.yml` file must have a job rule or workflow rule matching `CI_PIPELINE_SOURCE == "merge_request_event"`. Place this condition directly in the root configuration file. A rule that appears only inside an `include`d file does not satisfy the requirement to enable merge request pipelines.

Minimal example:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
```

In a real configuration, combine this example with the project's pipeline source policy. If you only allow MRs and branches as above, tags, schedules, API, or triggers may not run.

## 4. How GitLab Evaluates Job `rules`

Job-level `rules` determine whether a job is added to the pipeline. GitLab evaluates each rule in order and stops at the first match. If no rule matches, the job is excluded from the pipeline. If the first matching rule sets `when: never`, the job is also excluded even if a later rule would allow it.

For example, the following test job runs in merge request pipelines and on the default branch:

```yaml
unit_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
```

The first two rules are two independent allow cases. The final rule excludes remaining sources or refs. When changing conditions, verify that each desired pipeline type has at least one allow rule.

### 4.1. Conditions within a single rule vs. multiple rules

`if`, `changes`, and `exists` conditions placed together in one rule are combined with AND: all must be true for the rule to match. Multiple separate rules are evaluated in order; each rule can represent a different allow case.

```yaml
frontend_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    # Requires both MR pipeline and changes under frontend.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "frontend/**/*"

    # Or push to the default branch.
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

    - when: never
```

In this example, a merge request modifying only documentation outside `frontend/` will not create `frontend_tests`. A push to the default branch still adds the job under the second rule regardless of changed files. If you want the file condition to apply to both cases, place `changes` in each corresponding rule.

### 4.2. Common `if` expressions

```yaml
rules:
  - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  - if: '$CI_COMMIT_BRANCH =~ /^release-/'
  - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Common comparison operators:

- `==` and `!=` compare strings, case-sensitively.
- `=~` and `!~` evaluate regular expressions. With `rules:if`, regular expressions use RE2 syntax and are enclosed in `/` delimiters.
- `&&` represents AND; `||` represents OR. Parentheses can be used to clarify evaluation order.
- `if: '$VARIABLE'` checks that the variable is set and non-empty.
- `if: '$VARIABLE == null'` checks that the variable is undefined; `if: '$VARIABLE == ""'` checks for an empty value.

Keep the variable on the left side when comparing to a string, e.g., `$CI_COMMIT_BRANCH == "main"`. Wrap expressions in YAML single quotes when they contain colons, special characters, or nested quotes to avoid YAML parsing errors.

### 4.3. Manual execution conditions

`when: manual` means the job is added to the pipeline and waits for a user to trigger it. This is not a case of the job being excluded. When `when: manual` is set inside a rule, `allow_failure` defaults to `false`, causing the pipeline to wait for the manual job. Set the value explicitly to show intent.

```yaml
deploy_production:
  stage: deploy
  script:
    - ./deploy.sh production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
```

This job only appears as manual for protected tags. If you want the pipeline to proceed when users skip the job, you can set `allow_failure: true`; consider the impact on pipeline success status.

## 5. Checking `rules:changes` and `rules:exists`

These two conditions are frequently misunderstood because they depend on the ref and pipeline type.

### 5.1. `rules:changes`

`rules:changes` adds a job when at least one path in the list changed. How GitLab determines changes depends on the pipeline type:

- For merge request pipelines, GitLab compares changes against the merge request's target branch.
- For push branch pipelines, GitLab compares against the previous commit on the branch.
- For pipelines not tied to a Git push event such as schedule, tag, or manually run pipelines, `rules:changes` without `compare_to` can evaluate to true. Pipelines on a new branch can also evaluate to true.

Example building an image only when Docker files change in a merge request or branch push:

```yaml
build_container:
  stage: build
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - Dockerfile
        - "docker/**/*"
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - Dockerfile
        - "docker/**/*"
    - when: never
```

If a job runs on a schedule but should only run when the branch differs from a baseline branch, specify the comparison ref using `compare_to`:

```yaml
scheduled_change_scan:
  stage: test
  script:
    - ./scripts/scan-changes.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - "**/*"
    - when: never
```

`compare_to` must be combined with `paths`. You can use a branch name, tag, or full ref like `refs/heads/main`. If the default branch is not `main`, use the project's actual branch name or a supported variable. With merged results pipelines, the comparison ref may include a temporary merge commit; results may therefore differ from expectations. Test with the actual pipeline type before broad adoption.

Globs like `"**/*"` starting with `*` must be quoted so YAML does not misinterpret them as aliases. Use `directory/**/*` when matching files inside subdirectories as well.

### 5.2. `rules:exists`

`rules:exists` checks whether a file or path exists in the repository at the evaluated ref. It is useful when a job applies only to components with a specific structure or manifest.

```yaml
deploy_service:
  stage: deploy
  script:
    - ./deploy-service.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      exists:
        - services/catalog/deploy.yaml
    - when: never
```

In this example, the job is added only when the pipeline runs on the default branch and `services/catalog/deploy.yaml` exists. `exists` does not check artifacts created by another job because rules are evaluated before jobs run. With `include` from another project or ref, pay attention to the repository context GitLab uses to search for files; an included file's context may differ from the project running the pipeline.

## 6. Avoiding Duplicate Pipelines Between Branches and Merge Requests

When a branch has an open merge request, a single push can simultaneously trigger a branch pipeline and a merge request pipeline. If both are allowed, GitLab can consume runner capacity twice for the same change.

A common policy is:

1. When the event is `merge_request_event`, create a merge request pipeline.
2. When the event is `push` and the branch has an open merge request, skip the branch pipeline.
3. When the event is `push` and the branch has no open merge request, create a branch pipeline.
4. Separately allow tags, schedules, and other sources the project needs.

Core example:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
```

The `CI_PIPELINE_SOURCE == "push"` condition in the blocking rule prevents accidentally blocking schedules or API-triggered pipelines on branches with open merge requests. If the team wants those sources to run, add rules for them before the final rule.

Avoid placing a trailing `- when: always` rule in a job as a catch-all before having a clear workflow policy. Such a broad rule can add the job to both branch pipelines and merge request pipelines. When restricting pipeline sources, declare `workflow:rules` at the pipeline level and specific conditions on each job.

## 7. Common Configuration Mistakes

| Mistake | Why it causes the symptom | How to fix |
|---|---|---|
| Only having rules for `push`, while looking at an MR pipeline | MR pipelines have `CI_PIPELINE_SOURCE=merge_request_event` | Add MR rules in the root configuration and on jobs that should run in MRs |
| Checking only `CI_COMMIT_BRANCH` when running on tags | Tag pipelines do not have `CI_COMMIT_BRANCH` | Check `CI_COMMIT_TAG` or `CI_PIPELINE_SOURCE == "push"` depending on the goal |
| `when: never` rule placed after a broad rule that already matched | GitLab stops at the first matching rule | Place specific exclusion conditions before broad allow conditions |
| No matching rule for the desired pipeline type | No rule matches, so the job is excluded | Add conditions for the actual source and ref |
| Using a dotenv variable in `rules:if` | The variable only exists after a job creates the dotenv artifact | Use predefined/project/group variables available at pipeline creation, or move decisions into `script` |
| Using `changes` in a schedule without `compare_to` | No push diff to compare against; condition may always be true | Add `compare_to` and `paths`, or restrict the job by pipeline source |
| Using `exists` to check an artifact | Artifacts have not been created when GitLab evaluates rules | Check files in the repository or use dependencies/scripts to check artifacts later |
| Downstream job `needs` a job that can be excluded | Referenced job does not exist in the current pipeline | Align rules or use `needs:optional` when the dependency is truly optional |
| Mixing `only/except` with `rules` | The two mechanisms have different default behaviors | Standardize the pipeline on `rules` and review jobs without explicit conditions |
| Using `when: manual` and thinking the job disappeared | The job is in the pipeline waiting for manual action | Expand the job in the pipeline and check manual status plus `allow_failure` |
| Adding MR conditions only inside an included file | Included config does not satisfy the requirement to enable MR pipelines | Put at least one rule matching `merge_request_event` directly in root `.gitlab-ci.yml` |

### 7.1. Job referenced in `needs` may not exist

If a job has `needs` referencing another job, and the referenced job is excluded by `rules`, GitLab may report a configuration error because the dependency does not exist in the pipeline. When the dependency is optional by design, use `optional: true`:

```yaml
publish_docs:
  stage: deploy
  needs:
    - job: build_docs
      optional: true
  script:
    - ./publish-docs.sh
```

Only use `optional: true` when `publish_docs` can still run properly without `build_docs`. If the input data is required, fix the rules so both jobs always appear together in the necessary pipeline types. `optional` does not recreate an excluded job and does not replace proper dependency design.

### 7.2. Do not mix `only/except` and `rules`

`only` and `except` are legacy configuration syntax. Jobs without declared conditions have different defaults than jobs using `rules`; mixing both styles in the same pipeline can produce branch pipelines and merge request pipelines with inconsistent job sets. When maintaining configurations, migrate related jobs to `rules` in a controlled way, then verify which pipeline sources need support.

## 8. Step-by-Step Diagnostic Workflow

Follow these steps in order to isolate the cause without changing multiple conditions at once.

### Step 1: Confirm whether the pipeline was created

Open Build > Pipelines and verify whether a new pipeline exists for the commit or ref under check. If there is no pipeline, check `workflow:rules`, the triggering event, and the project's CI/CD configuration settings first. If the pipeline exists, move on to inspecting jobs.

### Step 2: Record the actual source and ref

Record the branch or tag, commit, pipeline type, and merge request status. Cross-check against `CI_PIPELINE_SOURCE`, `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_OPEN_MERGE_REQUESTS`, and `CI_DEFAULT_BRANCH`. Distinguish branch pushes from tag pushes; both can have `CI_PIPELINE_SOURCE=push`.

### Step 3: Read `workflow` from top to bottom

Mark each rule in order: does the condition match the current source/ref, which rule matches first, and does that rule have `when: never`? If no rule matches, verify whether the policy intentionally rejects that source. If a new source is needed, add a rule for it before the final blocking rule.

### Step 4: Inspect the merged configuration

If the project uses `include`, `extends`, YAML anchors, or `!reference`, open Pipeline Editor and view Full configuration to see the final configuration GitLab evaluates. Check whether included files change `workflow`, job names, or inherited rules. A job may receive rules from an extended configuration, so reading only the initial YAML snippet may be insufficient.

### Step 5: Evaluate the missing job's `rules`

For each job, note the first matching rule. Check `if`, `changes`, `exists`, `when`, and attributes attached to that rule. Confirm whether the job can appear in the running pipeline type or only in MRs, the default branch, tags, or schedules. If no rule matches, the job being excluded is the exact result of the configuration.

### Step 6: Check file conditions and dependencies

For `changes`, identify whether GitLab compares against the target branch, previous commit, or the ref in `compare_to`. For `exists`, confirm the file resides in the right repository/ref and is not an artifact. For `needs`, verify the upstream job also appears in the current pipeline; add `optional: true` only when upstream can legitimately be absent.

### Step 7: Validate and test with the right event type

In the project, open Build > Pipeline editor. The Validate tab checks syntax and included configurations; Full configuration helps inspect the merged configuration. CI Lint can simulate pipeline creation to uncover logic issues such as `rules` and `needs`. CI Lint's default simulation runs as a Git push event on the default branch, so you still need to test merge requests, tags, schedules, web, API, or child pipelines separately if the project uses those sources.

After fixing, change only one group of conditions at a time. Trigger a test pipeline on the right ref and event source, then compare the created job set against the target. A syntactically valid configuration can still fail to create pipelines for the desired event source.

## 9. Safe Diagnostic Job

When a pipeline is created but the context is hard to determine, you can temporarily add a job that prints only non-sensitive variables. This job cannot diagnose cases where `workflow` blocks the entire pipeline, because in that case it is not created either.

```yaml
show_pipeline_context:
  stage: .pre
  script:
    - printf 'source=%s\n' "$CI_PIPELINE_SOURCE"
    - printf 'branch=%s\n' "${CI_COMMIT_BRANCH:-<none>}"
    - printf 'tag=%s\n' "${CI_COMMIT_TAG:-<none>}"
    - printf 'default_branch=%s\n' "$CI_DEFAULT_BRANCH"
    - printf 'open_merge_requests=%s\n' "${CI_OPEN_MERGE_REQUESTS:-<none>}"
  rules:
    - when: always
```

Add the diagnostic job only as long as needed and remove it after identifying the cause. Never print the entire environment, tokens, passwords, protected variable contents, or authentication headers into logs. If you need to verify a custom variable, print only a non-sensitive value and verify it is provided at pipeline creation time.

## 10. Practical Scenarios

### Scenario A: Pushing to a branch with an MR without running two pipelines

**Symptom:** Every push to a branch with an open merge request shows both a branch pipeline and a merge request pipeline on the Pipelines page.

**Analysis:** Both `push` and `merge_request_event` sources are allowed by the workflow. Jobs with broad rules like `- when: always` can also appear in both pipelines.

**Resolution:** Allow `merge_request_event`, then block `push` branch pipelines when `CI_OPEN_MERGE_REQUESTS` is non-empty. Keep the rule for branch pushes without an MR and add separate rules for tags/schedules if needed. Ensure the blocking rule includes `CI_PIPELINE_SOURCE == "push"` so it does not affect API or scheduled pipelines.

### Scenario B: Pipeline runs but frontend test job disappears

**Symptom:** A merge request only modifies backend files; the `frontend_tests` job does not appear.

**Analysis:** The job has an `if` condition for MRs and `changes` watching only `frontend/**/*`. Both conditions are in the same rule, so both must be true.

**Resolution:** If the goal is to run frontend tests only when frontend changes, this is the right behavior. If the team wants frontend tests on every MR, remove `changes` or add a separate MR rule without `changes`. Do not modify `workflow:rules`, since the pipeline was already created.

### Scenario C: Job using `changes` always runs in schedules

**Symptom:** A Docker check job runs every night even with no new commits to Docker files.

**Analysis:** Schedules do not have a Git push event to compute a default diff, so `rules:changes` without `compare_to` can evaluate to true.

**Resolution:** Add `compare_to` pointing to an appropriate ref and declare `paths`, or use a change-check mechanism in `script` after the job runs. Test with an actual schedule and watch out for merged results pipeline behavior.

### Scenario D: Merge request has no pipeline despite MR rule in included file

**Symptom:** An included file contains a job with `rules: if: '$CI_PIPELINE_SOURCE == "merge_request_event"'`, yet merge requests get no pipeline.

**Analysis:** The condition enabling merge request pipelines must appear directly in the root `.gitlab-ci.yml`. Rules inside included configuration alone do not satisfy this requirement.

**Resolution:** Add a `workflow:rules` or job `rules` entry matching `merge_request_event` directly to the root file. Then verify no earlier workflow rule blocks MR pipelines.

## 11. Self-Check Exercise

A project wants the following behaviors:

1. Merge request pipelines run when a merge request is created or updated.
2. Branch pipelines run when pushing to a branch with no open merge request.
3. Once a branch has a merge request, new pushes create only a merge request pipeline.
4. Tag pipelines run to validate releases.
5. Scheduled pipelines still run, even when the branch has a merge request.
6. The `build_container` job appears only when `Dockerfile` or the `docker/` directory changes on push or in a merge request.

**Task:** Write `workflow:rules` to satisfy the first five behaviors, then write `rules` for `build_container`. Verify that the rule blocking branch pipelines applies only to the `push` source; verify that the build job has separate rules for `merge_request_event` and `push`; add `when: never` at the end of the list to exclude remaining cases.

**Self-assessment prompts:**

- For a push to a branch without an MR, which rule allows the pipeline?
- For a push to a branch with an MR, which rule matches first and what is the result?
- For a `schedule` pipeline on a branch with an MR, why does the push-blocking rule not apply?
- For a tag, which variable has a value while `CI_COMMIT_BRANCH` has none?
- If `Dockerfile` did not change in an MR, which condition causes `build_container` to be excluded?

## 12. Troubleshooting Checklist

- [ ] Confirmed whether the pipeline was created or not.
- [ ] Recorded `CI_PIPELINE_SOURCE` and the running branch/tag.
- [ ] Checked `workflow:rules` from top to bottom and identified the first matching rule.
- [ ] Checked conditions enabling MR pipelines in the root `.gitlab-ci.yml`.
- [ ] Inspected the full configuration after merging `include`, `extends`, and `!reference`.
- [ ] Identified the first matching rule for the missing job, or confirmed no rule matched.
- [ ] Checked `changes`, `exists`, `when: manual`, and `needs` dependencies.
- [ ] Checked for the risk of running duplicate branch and merge request pipelines.
- [ ] Validated configuration with CI Lint/Pipeline Editor and tested the right event sources to support.
- [ ] Removed temporary diagnostic jobs and ensured logs contain no secrets.

## References

- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — evaluation order, `if`, `changes`, `exists` conditions, pipeline sources, and avoiding duplicate pipelines.
- [GitLab Docs: workflow keyword](https://docs.gitlab.com/ci/yaml/workflow/) — controlling pipeline creation and switching between branch pipelines and merge request pipelines.
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — syntax for `rules`, `rules:changes`, `compare_to`, `needs`, and CI/CD configuration.
- [GitLab Docs: Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/) — requirements for enabling MR pipelines in the root `.gitlab-ci.yml`.
- [GitLab Docs: Validate GitLab CI/CD configuration](https://docs.gitlab.com/ci/yaml/lint/) — syntax validation and pipeline creation simulation with CI Lint.
- [GitLab Docs: Pipeline editor](https://docs.gitlab.com/ci/pipeline_editor/) — viewing full merged configuration after includes, visualizing, and validating pipelines.
- [GitLab Docs: Debugging CI/CD pipelines](https://docs.gitlab.com/ci/debugging/) — common reasons pipelines or jobs fail to run as expected.
