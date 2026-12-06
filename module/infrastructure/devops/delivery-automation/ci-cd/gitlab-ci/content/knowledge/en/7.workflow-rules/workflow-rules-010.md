# Distinguishing Current Rules from Legacy `only/except` Configuration

In GitLab CI/CD, each job can be restricted by branch, tag, merge request, event type, or changed files. Previously, `.gitlab-ci.yml` commonly used the two keywords `only` and `except` to describe these conditions. GitLab now marks `only/except` as legacy (deprecated) syntax and recommends using `rules` for new configurations.

`rules` lets you express conditions more flexibly, combine conditions with job behavior, and control evaluation order in a single unified list. When maintaining older repositories, learners still need to understand `only/except` to read existing pipelines accurately and migrate them to `rules` without inadvertently changing which pipeline types run.

## 1. What Are `only` and `except` Used For?

The two legacy keywords are declared inside a job:

- `only` defines the refs or conditions on which the job is allowed to run.
- `except` defines the refs or conditions on which the job must not run.

For example, a test job that runs only on the `main` branch and release branches, while excluding scheduled pipelines:

```yaml
unit_tests:
  stage: test
  script:
    - npm test
  only:
    - main
    - /^release\/.+$/
  except:
    - schedules
```

In the example, `only` is an allowlist. `except` excludes cases matching the denylist. If a ref satisfies `only` but the pipeline source is `schedules`, the job still does not run.

`only/except` are job-level conditions. They are not a pipeline-creation gate for the entire project. If the goal is to decide which events are allowed to create pipelines, use `workflow: rules` at the top level.

## 2. Common Condition Forms in Legacy Configurations

`only/except` can check refs, pipeline sources, variables, or file changes. Common forms include:

| Legacy form | Meaning | Modern equivalent |
|---|---|---|
| `only: [main]` | Run only on ref `main`. | `rules:if` checking the branch or ref matching the original intent. |
| `only: [branches]` | Select only branch refs. | `rules:if` checking branch variables and pipeline source per goal. |
| `only: [tags]` | Select only tag refs. | `rules:if` checking `CI_COMMIT_TAG`. |
| `only: [merge_requests]` | Run only in merge request pipelines. | `rules:if` checking `CI_PIPELINE_SOURCE`. |
| `only: [schedules]` | Run only in scheduled pipelines. | `rules:if` checking the `schedule` source. |
| `except: [schedules]` | Exclude scheduled pipelines. | Rule matching `schedule` with `when: never`. |
| `only:variables` | Run when variable expressions match. | `rules:if`. |
| `only:changes` | Run when specified files change. | `rules:changes`. |

Beyond branch and tag names, legacy syntax has special selectors such as `api`, `external`, `pipelines`, `pushes`, `triggers`, and `web`. When migrating, determine whether a selector describes a ref or a pipeline source so you pick the right corresponding variable; do not replace every selector with a generic branch condition.

### Regex in Refs

`only/except` can accept regular expressions to match ref names. Example:

```yaml
deploy_release:
  script:
    - ./ci/deploy.sh
  only:
    - /^release\/.+$/
```

In `rules`, you can express a ref condition using the `=~` regex operator:

```yaml
deploy_release:
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_COMMIT_REF_NAME =~ /^release\/.+$/'
```

`CI_COMMIT_REF_NAME` indicates the branch or tag ref name. If the legacy configuration targeted only branches, use `CI_COMMIT_BRANCH` to restrict strictly to branches; this variable is not set in merge request pipelines. If the job needs to run in an MR context, add a condition suited for MRs rather than assuming the branch variable always exists.

## 3. Default Behavior That Easily Causes Confusion

In legacy configurations, if a job declares neither `only` nor `except`, GitLab applies a default equivalent to:

```yaml
only:
  - branches
  - tags
except:
  - merge_requests
```

This means a legacy job does not automatically appear in merge request pipelines merely because it has no filter. This is a common reason teams see a job running on branch pushes but missing in MR pipelines.

When a job uses `rules`, handling differs: GitLab evaluates the rule list from top to bottom; if no rule matches, the job is not added to the pipeline. There is no implicit `rules` filter equivalent to the default `only: branches, tags` and `except: merge_requests`.

When migrating a legacy job without explicit selectors to `rules`, clearly decide whether the job should run on branches, tags, merge requests, or other sources. Do not copy a single condition blindly while forgetting the legacy configuration's default behavior.

## 4. How Modern `rules` Works

`rules` is a list of conditions placed in each job. GitLab evaluates them in order and uses the first matching rule. A rule can contain `if`, `changes`, `exists`, and job control attributes.

```yaml
unit_tests:
  stage: test
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
```

In the example:

1. Scheduled pipelines are excluded first.
2. The default branch is allowed to run the job.
3. Merge request pipelines are also allowed to run the job.
4. Remaining cases do not add the job to the pipeline.

Within a single rule, if there are multiple conditions such as `if` and `changes`, all of those conditions must match together. Across rules, GitLab evaluates sequentially and stops at the first match.

Commonly used attributes:

| Attribute | Role |
|---|---|
| `if` | Checks expressions involving variables, branches, tags, or pipeline sources. |
| `changes` | Checks modified file paths. |
| `exists` | Checks whether files or paths exist in the repository. |
| `when` | Selects how the job runs, such as `on_success`, `on_failure`, `always`, `manual`, `delayed`, or `never` in supported contexts. |
| `allow_failure` | Determines whether job failure is allowed without blocking the pipeline. |
| `variables` | Assigns variables to the job when the rule matches. |
| `needs` | Adjusts job dependencies when the rule matches. |

If no rule matches, the job is omitted from the pipeline. Therefore, an allowlist typically ends with `- when: never` to make it explicit that remaining cases are excluded.

## 5. Migrating from `only/except` to `rules`

A proper migration preserves the job's intended business logic. First, document which refs the job runs on, which pipeline sources are allowed, which conditions are excluded, and which default behaviors apply. Then translate each condition into rules.

### Running Only on the `main` Branch

Legacy configuration:

```yaml
deploy_main:
  script:
    - ./ci/deploy.sh
  only:
    - main
```

Configuration using `rules`:

```yaml
deploy_main:
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
```

This condition selects the `main` branch. If you only want push pipelines, add `CI_PIPELINE_SOURCE == "push"`; if you want to support web or scheduled pipelines on that branch, keep those sources in your policy.

### Running Only in Merge Request Pipelines

Legacy configuration:

```yaml
review_app:
  script:
    - ./ci/deploy-review.sh
  only:
    - merge_requests
```

Configuration using `rules`:

```yaml
review_app:
  script:
    - ./ci/deploy-review.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

The `merge_request_event` condition identifies MR pipelines. Do not replace it with `CI_COMMIT_BRANCH`, because that variable is not set in MR pipelines.

### Excluding Scheduled Pipelines

Legacy configuration:

```yaml
run_checks:
  script:
    - ./ci/check.sh
  only:
    - branches
    - tags
  except:
    - schedules
    - merge_requests
```

This legacy configuration allows branch and tag refs while excluding schedules and merge requests. An intent-equivalent `rules` configuration:

```yaml
run_checks:
  script:
    - ./ci/check.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH || $CI_COMMIT_TAG'
```

The first rule excludes schedules; the second rule selects branch and tag refs. MR pipelines do not match this branch/tag condition. If the legacy configuration had additional `only` or other conditions, convert them into explicit rules rather than using an overly broad allow rule.

### Combining `only` and `except`

Legacy configuration:

```yaml
unit_tests:
  script:
    - npm test
  only:
    - main
    - /^release\/.+$/
  except:
    - schedules
```

Configuration using `rules`:

```yaml
unit_tests:
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH == "main"'
    - if: '$CI_COMMIT_BRANCH =~ /^release\/.+$/'
    - when: never
```

Exclusion rules must come before broad allow rules. The example above assumes `main` and `release/*` are branch names, selecting those branches and excluding schedules. If the legacy configuration used ref regexes to match both branches and tags, use `CI_COMMIT_REF_NAME` instead of `CI_COMMIT_BRANCH`. If the project also needs tag or MR pipelines, add the corresponding conditions after confirming the desired policy.

### Migrating `only:variables` to `rules:if`

Legacy configuration:

```yaml
publish_preview:
  script:
    - ./ci/publish-preview.sh
  only:
    variables:
      - $PUBLISH_PREVIEW == "true"
```

Configuration using `rules`:

```yaml
publish_preview:
  script:
    - ./ci/publish-preview.sh
  rules:
    - if: '$PUBLISH_PREVIEW == "true"'
```

Variables must exist at the time GitLab evaluates rules. Variables created inside a job's `script` cannot be used to decide whether the job is added to the pipeline.

### Migrating `only:changes` to `rules:changes`

Legacy configuration:

```yaml
frontend_tests:
  script:
    - npm run test:frontend
  only:
    changes:
      - frontend/**/*
      - package.json
```

Configuration using `rules`:

```yaml
frontend_tests:
  script:
    - npm run test:frontend
  rules:
    - changes:
        - frontend/**/*
        - package.json
```

`rules:changes` depends on the diff comparison context. For pipelines not triggered by a push, such as scheduled, web, or certain tag pipelines, `changes` can evaluate to true because there is no standard push diff to compare against. When you need to compare against a specific ref, use `compare_to`:

```yaml
frontend_tests:
  script:
    - npm run test:frontend
  rules:
    - changes:
        paths:
          - frontend/**/*
          - package.json
        compare_to: 'refs/heads/main'
```

Choose `compare_to` according to your workflow's base branch. After migration, test with push, merge request, schedule, and tag events to confirm the result matches your goal.

## 6. Do Not Mix `only/except` with `rules` in the Same Job

Do not declare both `only/except` and `rules` in the same job. GitLab does not allow combining these two mechanisms in one job; convert all conditions for the job to a single consistent style.

Example to avoid:

```yaml
unit_tests:
  script:
    - npm test
  only:
    - main
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Choose one mechanism per job and migrate all of that job's conditions to `rules` when modernizing. During a phased migration across multiple jobs, avoid leaving some jobs on `only/except` while others use `rules` if they must coordinate within the same pipeline types. Different filtering models can give branch pipelines and merge request pipelines different sets of jobs, causing duplicate runs or missing checks.

## 7. Distinguishing Job Conditions from Pipeline-Creation Conditions

`only/except` and `rules` are job-level filters. `workflow:rules` operates at the pipeline level:

| Configuration | Scope | Question answered |
|---|---|---|
| `only/except` | One job, legacy syntax. | Is the job allowed to run under these legacy refs/conditions? |
| `rules` | One job, modern syntax. | Should the job be added to the pipeline and under what conditions does it run? |
| `workflow:rules` | Entire pipeline. | Should the current event be allowed to create a pipeline? |

Example:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

unit_tests:
  stage: test
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
```

Workflow allows pipeline creation from MRs or branch pushes. Then `unit_tests` is selected according to the job's own rules. If workflow rejects the event, job rules are not evaluated because the pipeline is never created.

## 8. Avoiding Duplicate Pipelines During Migration

A legacy configuration can unintentionally create both a branch pipeline and a merge request pipeline for the same change. When migrating to `rules`, review pipeline-level policy instead of mechanically converting each job one by one.

Example prioritizing MR pipelines when a branch already has an open merge request while keeping branch pipelines for branches without an MR:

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

The MR rule is evaluated first to allow MR pipelines. Branch pushes with an open MR are excluded from branch pipelines; branch pushes without an MR remain allowed. Tag pipelines are handled separately. This is a pipeline-level policy so it belongs in `workflow:rules`, not in per-job `only/except` trying to govern the whole project.

## 9. Workflow for Modernizing Legacy Configurations

When encountering a `.gitlab-ci.yml` using `only/except`, follow this sequence:

1. List every job using `only` or `except`.
2. Record the refs, pipeline sources, variables, and changed paths each job checks.
3. Determine whether the job relies on the default of `branches`, `tags`, and excluding `merge_requests`.
4. Write equivalent conditions using `rules:if`, `rules:changes`, or `rules:exists`.
5. Order rules from specific exclusion conditions to allow conditions; remember that the first matching rule decides the outcome.
6. If project-level pipeline control is needed, add or adjust `workflow:rules` separately.
7. Validate the configuration with CI Lint and test actual pipeline types.

A test matrix should cover the cases relevant to the project:

| Scenario | What to confirm |
|---|---|
| Regular branch push | Does the job appear on the right branches and under the right conditions? |
| Default branch push | Do build or deploy jobs follow policy? |
| Tag push | Are release jobs selected, and are branch test jobs kept from running by mistake? |
| Create/update merge request | Do the required jobs appear in the MR pipeline? |
| Schedule | Are periodic jobs allowed or excluded properly? |
| Run pipeline via UI/API | Are manual sources covered by policy? |
| File changes inside and outside scope | Does `changes` select jobs accurately? |

CI Lint checks syntax and expanded configuration, but it does not replace running tests for each pipeline source. An expression can be syntactically valid yet select the wrong jobs because a variable does not exist in that context or because rule ordering is wrong.

## 10. Common Misconceptions

- **Assuming `only/except` has been removed from GitLab**: this is legacy syntax marked deprecated; older repositories still contain it and must be read accurately.
- **Assuming `only` and `except` control the entire pipeline**: they filter individual jobs; `workflow:rules` decides whether an event creates a pipeline.
- **Forgetting the default exclusion of MRs**: unfiltered legacy jobs typically default to running on branches and tags, excluding merge request pipelines.
- **Converting `only: main` into a push-only condition without checking legacy sources**: this can inadvertently exclude web pipelines or other sources previously allowed on that ref.
- **Using `CI_COMMIT_BRANCH` to identify MRs**: this variable is not set in MR pipelines; use `CI_PIPELINE_SOURCE`.
- **Placing broad allow rules before exclusion rules**: broad rules can match first and prevent rules below from being evaluated.
- **Mixing `only/except` and `rules` in one job**: convert the entire job to one consistent mechanism.
- **Migrating `only:changes` without considering pipeline source**: `rules:changes` may need `compare_to` when there is no standard push diff.

## 11. Key Takeaways

`only/except` is the legacy way of filtering jobs by ref and condition; GitLab now recommends `rules`. When migrating, preserve the intended behavior for branches, tags, MRs, pipeline sources, variables, and changed files; in particular, check the legacy default that excludes merge request pipelines. `rules` evaluates from top to bottom and uses the first matching rule, while `workflow:rules` controls pipeline creation globally. Migrating with verification across each pipeline source keeps configurations maintainable and avoids unintended changes to testing, build, and release workflows.
