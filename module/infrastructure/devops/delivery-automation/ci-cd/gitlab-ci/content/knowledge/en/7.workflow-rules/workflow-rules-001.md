# `workflow:rules` Decides Whether to Create a Pipeline

In GitLab CI/CD, an event such as pushing a commit, creating a merge request, or hitting a scheduled time can request GitLab to create a pipeline. The top-level `workflow` keyword in `.gitlab-ci.yml` lets you control which events are allowed to create a pipeline. The `workflow: rules` section evaluates the event context and decides whether a pipeline is created.

This is the pipeline-wide decision layer. It helps teams restrict pipelines by branch, tag, merge request, or trigger source; avoid running unnecessary pipelines; and prevent creating both a branch pipeline and a merge request pipeline for the same change. To configure it accurately, you need to understand `CI_PIPELINE_SOURCE`, rule evaluation order, and the difference between conditions for creating a pipeline and conditions for including a job in a pipeline.

## 1. Where Does `workflow` Sit in the Configuration?

`workflow` is a top-level keyword in `.gitlab-ci.yml`, at the same level as `stages`, `variables`, and job definitions. Configurations commonly use `workflow: rules`:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
```

This example allows a pipeline when the event is a merge request or when there is a push to the default branch. All other cases do not create a pipeline because the final rule has `when: never`.

`workflow:rules` is evaluated before GitLab creates a pipeline and before evaluating each job's `rules`. If the workflow rejects the event, GitLab does not create a pipeline for that event; jobs have no chance to run. If the workflow allows pipeline creation, GitLab proceeds to evaluate the jobs and determine which jobs are added to the pipeline.

```mermaid
flowchart TD
    A["Event: push, merge request, schedule..."] --> B["GitLab determines context and pipeline variables"]
    B --> C["Evaluate workflow:rules from top to bottom"]
    C -->|No matching rule or when: never| D["Do not create pipeline"]
    C -->|First matching rule allows| E["Create pipeline"]
    E --> F["Evaluate rules of each job"]
    F --> G["Schedule selected jobs"]
```

## 2. How GitLab Evaluates `workflow:rules`

GitLab reads rules in order from top to bottom. **The first matching rule determines the outcome**; GitLab does not continue evaluating the rules below once a matching rule is found.

| Component | Meaning |
|---|---|
| `if` | Expression condition, typically checking predefined variables such as pipeline source, branch, or tag. |
| `when: always` | Allows creating the pipeline when this rule matches. This is the default behavior of a workflow rule if `when` is omitted. |
| `when: never` | Does not create a pipeline when this rule matches. |
| `variables` | Sets default variables for the pipeline when the rule matches; a job can override a variable of the same name at the job level. |

Example:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
      when: always
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: always
    - when: never
```

The order has a clear meaning: tags are evaluated first, followed by the default branch, and all remaining cases are rejected. If you reverse the order or add a broad rule at the top of the list, that broad rule may match first and prevent more specific rules below it from ever being evaluated.

If no rule matches, GitLab does not create a pipeline. Therefore, when you want an explicit allowlist policy, end the list with `- when: never`. If you want to allow other events, there must be a matching rule before the final rule.

At the `workflow:rules` level, the supported `when` values are `always` and `never`. Values such as `manual` or `on_failure` belong to job execution control and are not used to decide pipeline creation.

## 3. Identifying the Pipeline Source with `CI_PIPELINE_SOURCE`

The predefined variable `CI_PIPELINE_SOURCE` indicates where the pipeline was initiated from. This is usually the first variable to check when writing `workflow:rules`.

| `CI_PIPELINE_SOURCE` value | Trigger source | Example |
|---|---|---|
| `push` | Push a commit to a branch or tag. | A developer pushes a commit to `feature/login` or creates tag `v1.2.0`. |
| `merge_request_event` | Merge request event. | Create or update a merge request and run a merge request pipeline. |
| `schedule` | Pipeline schedule. | A pipeline runs nightly to check dependencies. |
| `web` | A user runs a pipeline from the GitLab UI. | Select Run pipeline on the CI/CD page. |
| `api` | Pipelines API call. | An external system requests pipeline creation via the API. |
| `trigger` | Trigger token. | Another system triggers the pipeline using a trigger token. |
| `pipeline` | Multi-project downstream pipeline. | A pipeline in another project triggers a pipeline in this project. |
| `parent_pipeline` | Child pipeline. | A trigger job creates a child pipeline in the same project. |
| `external_pull_request_event` | Integrated external pull request event. | A pull request from an external platform outside GitLab. |

Several other sources can appear in specialized flows. When you need to control a specific pipeline type, verify the actual `CI_PIPELINE_SOURCE` value in the GitLab context in use.

`push` covers both branch pushes and tag pushes. You can distinguish between the two cases using additional variables:

- `CI_COMMIT_BRANCH` has a value in branch pipelines; this variable is not set in merge request pipelines.
- `CI_COMMIT_TAG` has a value in tag pipelines.
- `CI_DEFAULT_BRANCH` indicates the project's default branch name.
- `CI_MERGE_REQUEST_IID` and `CI_MERGE_REQUEST_*` variables provide merge request information in MR pipeline contexts.
- `CI_OPEN_MERGE_REQUESTS` indicates open merge requests associated with the branch in supported branch pipeline contexts.

Example allowing pipelines only from pushes to the default branch:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
```

Example allowing pipelines only from schedules:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never
```

## 4. Writing Conditional Expressions in `if`

An `if` expression compares variables and values to determine whether a rule matches. Commonly used operators:

| Operator | Meaning | Example |
|---|---|---|
| `==` | Equal to. | `$CI_PIPELINE_SOURCE == "push"` |
| `!=` | Not equal to. | `$CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH` |
| `&&` | Logical AND. | `$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` |
| `||` | Logical OR. | `$CI_COMMIT_TAG || $CI_COMMIT_BRANCH` |
| `=~` | Matches regular expression. | `$CI_COMMIT_BRANCH =~ /^release\/.+/` |
| `!~` | Does not match regular expression. | `$CI_COMMIT_BRANCH !~ /^draft\/.+/` |

You can combine conditions with parentheses to clarify evaluation order:

```yaml
workflow:
  rules:
    - if: '($CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH) || $CI_COMMIT_TAG'
    - when: never
```

In YAML, wrap the `if` expression in quotes so characters like `:`, `#`, `&`, or control characters are not interpreted as YAML syntax by the parser. Double quotes inside the expression can still be used around string literals.

Not all variables are available when the workflow is evaluated. `workflow:rules` runs before jobs are scheduled, so it cannot rely on job-only variables such as `CI_JOB_ID`, `CI_JOB_STATUS`, or variables created inside `script`. Use pre-pipeline or pipeline-level variables appropriate for the context.

## 5. Example: Allowing Branches, Tags, and Merge Requests

A common policy is to run pipelines for:

- Merge requests to verify changes before merging.
- Branch pushes to validate ongoing development.
- Tag pushes to prepare releases.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

The first rule allows MR pipelines. The second rule allows tag pipelines. The third rule allows branch pipelines. Sources such as schedule, web, API, or trigger tokens are rejected because no rule matches them.

If the project also needs scheduled pipelines or manually triggered pipelines from users, add separate rules before `when: never`:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - when: never
```

The allowlist should reflect the project's actual operational policy. Do not add every source just to make the pipeline "always run", because different sources can have different purposes, permissions, and inputs.

## 6. Avoiding Duplicate Branch and Merge Request Pipelines

When a branch has an open merge request, a single push can cause GitLab to create both a branch pipeline and a merge request pipeline if the configuration allows both. This causes duplicate test runs, wastes runner capacity, and makes results harder to track.

You can prioritize MR pipelines when a branch already has an open merge request while still allowing branch pipelines when no MR exists:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

Rule order is critical:

1. MR pipelines are allowed first.
2. Tag pipelines are allowed separately.
3. Branch pushes with an open merge request are rejected, preventing a branch pipeline that duplicates the MR pipeline.
4. Branch pushes without an MR are allowed.
5. Other sources are rejected.

The `CI_PIPELINE_SOURCE == "push"` condition in the rejection rule scopes its impact to push pipelines. If a schedule, API, or trigger pipeline runs on a branch with an open MR, those sources are not rejected by this rule and are still evaluated against their respective allow rules if present.

For this model to work as intended, the project must have job configurations suited for merge request pipelines. `workflow:rules` only allows or rejects the pipeline as a whole; jobs must be configured to appear in MR pipelines when `CI_PIPELINE_SOURCE == "merge_request_event"`.

## 7. Distinguishing `workflow:rules` from Job `rules`

Both rule types share similar syntax, but they answer two different questions:

| Criterion | `workflow:rules` | `job.rules` |
|---|---|---|
| Scope | Entire pipeline. | A specific job. |
| Timing | Before the pipeline is created. | After workflow allows the pipeline, when GitLab determines the jobs. |
| Question | Should this event create a pipeline? | Should this job appear and run in the pipeline? |
| `when` | `always` or `never`. | Can use job behaviors such as `on_success`, `on_failure`, `always`, `manual`, and `delayed` as supported by the job. |
| No matching rule | Pipeline is not created. | Job is not added to the pipeline. |

Example combining both levels:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

stages:
  - verify
  - deploy

unit_tests:
  stage: verify
  script:
    - npm test

deploy_production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Workflow allows creating pipelines from MRs or branch pushes. Then, `unit_tests` appears according to the job's default configuration; `deploy_production` only appears as a manual job on the default branch. A pipeline can exist without the deploy job if the job's conditions do not match.

## 8. Common Limitations and Mistakes

### Broad Rule Placed Before a Specific Rule

The following example makes the second rule ineffective for branch pipelines:

```yaml
workflow:
  rules:
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
```

The first rule already matches every branch pipeline, so the rule specific to the default branch is never evaluated. Always place specific conditions before broad ones.

### Using the Wrong Variable for the Context

`CI_COMMIT_BRANCH` is not set in MR pipelines. If you want to identify an MR, use `CI_PIPELINE_SOURCE == "merge_request_event"` or the appropriate `CI_MERGE_REQUEST_*` variables.

### Assuming `workflow` Decides Which Jobs Run

Workflow only decides whether a pipeline is created. To make a job run only on a specific tag or branch, use `rules` inside that job itself.

### Forgetting Pipeline Sources Outside the Allowlist

A configuration that only allows `push` will block schedules, Run pipeline from the UI, API calls, and trigger tokens. When a pipeline "does not run", check the trigger source and whether the final rule is rejecting it.

### Using Job-Only Variables

Do not use variables like `CI_JOB_ID` or variables created by scripts in `workflow:rules`, because they do not exist yet at pipeline creation time.

### Not Checking Merge Request Pipelines

Allowing `merge_request_event` in workflow is not enough to guarantee every desired job appears in the MR pipeline. Check each job's `rules` configuration and verify that the project is running the expected pipeline type.

## 9. How to Troubleshoot When a Pipeline Is Not Created

When a push or merge request creation does not produce a pipeline, check in the following order:

1. Identify the actual event: branch push, tag push, MR, schedule, web, API, or trigger.
2. Check the value of `CI_PIPELINE_SOURCE` and context variables such as `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_DEFAULT_BRANCH`, or `CI_OPEN_MERGE_REQUESTS`.
3. Read `workflow:rules` from top to bottom and find the first matching rule.
4. Check whether the matching rule has `when: never`.
5. If no rule matches, confirm whether the final rule is rejecting that event.
6. If the pipeline is created but missing jobs, move on to checking the `rules` of the corresponding jobs.
7. Use CI Lint in GitLab to validate syntax and inspect the configuration expanded from included files.

CI Lint helps catch syntax and configuration errors, but it does not replace verifying the actual context of each pipeline source. An expression can be syntactically valid yet never match the event the team intends to allow.

## 10. Key Takeaways

`workflow:rules` is the decision gate at the pipeline level: GitLab evaluates rules from top to bottom and uses the first matching rule to decide whether to create or reject the pipeline. Use `CI_PIPELINE_SOURCE` together with branch, tag, and merge request variables to clearly describe allowed sources; place specific rules before broad ones; and append `when: never` at the end of the list when using an allowlist. Once the pipeline is created, each job's `rules` further decides which jobs appear. Distinguishing these two levels helps control CI execution costs, avoid duplicate pipelines, and keep testing, build, and release flows aligned with project policy.
