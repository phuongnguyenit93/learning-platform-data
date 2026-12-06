# Combining if, changes, and exists to Limit Execution Scope

In a repository with multiple components, not every change needs to run every job. A documentation edit may not require building the backend; a change in the frontend directory may not require running database tests. If every push triggers the entire pipeline, feedback time increases, runners are consumed by unrelated work, and teams struggle to tell which jobs are actually necessary.

GitLab CI/CD provides conditions in `rules` to select jobs based on pipeline context and repository contents. `if` checks pipeline expressions or variables; `changes` checks which paths have changed; `exists` checks whether a path exists in the repository. By combining conditions within the same rule, teams can restrict jobs to the right event type, the right modified code area, and the right component present in the project.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`. It focuses on combining `if`, `changes`, and `exists`, understanding AND/OR rules and evaluation order, choosing the right comparison ref, and applying these patterns to monorepo pipelines.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the roles of `if`, `changes`, and `exists` in `rules`.
- Distinguish AND conditions within a single rule from OR conditions across multiple rules.
- Determine how GitLab selects changed files to evaluate `changes`.
- Use `compare_to` when comparing against a specific ref.
- Combine pipeline source conditions, changed paths, and component file existence.
- Avoid common mistakes that cause jobs to run too often, not run at all, or run in the wrong context.

## Three Condition Types in rules

`rules` is a list of rules evaluated by GitLab in order from top to bottom. Each rule can contain one or more conditions. If a rule matches, GitLab applies that rule's attributes to the job; subsequent rules are not evaluated. If no rule matches, the job is not added to the pipeline.

### if — Checking Context and Expressions

`if` evaluates an expression based on CI/CD variables. Expressions typically compare pipeline source, branch, tag, merge request, or custom variables.

~~~yaml
lint:
  stage: test
  script:
    - ./scripts/lint.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
~~~

In the example, the job is added only to merge request pipelines. Commonly used operators in expressions:

- `==` and `!=` to compare values.
- `&&` and `||` to combine conditions.
- `!` to negate expressions.
- `=~` and `!~` to test regular expressions.
- Parentheses to clarify how expressions are grouped.

Example condition for the default branch or a release tag:

~~~yaml
rules:
  - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH || $CI_COMMIT_TAG'
~~~

Conditions must use the right variables for the pipeline type being run. For instance, `CI_COMMIT_BRANCH` is not set in tag pipelines or merge request pipelines; when distinguishing event sources, combine `CI_PIPELINE_SOURCE` with the corresponding ref variable.

### changes — Checking Modified Paths

`changes` matches when at least one specified path changed within the comparison scope used by GitLab. This condition is commonly used to run jobs for the affected area of code.

~~~yaml
frontend_test:
  stage: test
  script:
    - npm --prefix frontend test
  rules:
    - changes:
        - frontend/**/*
    - when: never
~~~

The job above is selected when there are changes in `frontend`. The `**/*` pattern covers files across nested subdirectories underneath. Paths in `changes` are relative to the repository root.

Multiple paths can be declared. Only one path needs to match a change for the `changes` condition to be satisfied:

~~~yaml
rules:
  - changes:
      - frontend/**/*
      - shared/ui/**/*
~~~

This works well when the frontend depends on a shared UI library. If changes occur in `shared/ui`, the frontend job also needs to run.

### exists — Checking Whether Paths Exist

`exists` matches when a specified path exists in the repository at the ref GitLab uses to evaluate the configuration. This condition is useful when a job only makes sense for a component or tool present in the project.

~~~yaml
backend_test:
  stage: test
  script:
    - ./scripts/backend-test.sh
  rules:
    - exists:
        - backend/package.json
    - when: never
~~~

The job is selected only when `backend/package.json` exists. You can check multiple paths or use globs:

~~~yaml
rules:
  - exists:
      - backend/package.json
      - backend/pytest.ini
~~~

Within an `exists` list, only one path needs to exist for the condition to match. `exists` checks repository contents at pipeline creation time; it does not check files generated in the Runner's workspace, artifacts from earlier jobs, or files downloaded while the pipeline is running.

## Combining Conditions: AND Within One Rule, OR Across Rules

This is the most important rule when combining `if`, `changes`, and `exists`:

- Multiple conditions placed inside the same rule must all be true at the same time. Think of this as AND.
- Multiple rules in the list are alternatives. Only one rule needs to match; think of this as ordered OR.
- GitLab stops at the first matching rule and applies that rule's attributes.

Example of a backend job that runs only when the pipeline comes from a merge request, there are changes in the backend or shared library, and the repository contains the backend manifest:

~~~yaml
backend_test:
  stage: test
  script:
    - ./scripts/backend-test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - backend/**/*
          - shared/**/*
      exists:
        - backend/package.json
    - when: never
~~~

The first rule matches only when all three conditions are met:

1. The pipeline is a merge request pipeline.
2. At least one file in `backend` or `shared` changed within the comparison scope.
3. `backend/package.json` exists in the repository.

If only documentation changed, the job does not run. If changes are in `backend` but the backend manifest does not exist, the job does not run either. If the pipeline is a schedule or a branch push, the first rule does not match because the `if` condition is false.

If you want to run the job in two different situations, write two separate rules. For example, run when a merge request modifies the backend, or run on a schedule even with no changes:

~~~yaml
backend_check:
  stage: test
  script:
    - ./scripts/backend-test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - backend/**/*
      exists:
        - backend/package.json
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      exists:
        - backend/package.json
    - when: never
~~~

The two rules are two OR branches. The first rule simultaneously requires a merge request, backend changes, and the manifest to exist. The second rule requires a schedule and the manifest to exist; it does not require file changes.

## Understanding the Comparison Scope of changes

`changes` does not just ask whether a file exists; it needs a baseline to determine what counts as changed. The default baseline depends on the pipeline type.

| Pipeline context | Typical comparison behavior |
|---|---|
| Merge request pipeline | Compares source branch changes against the merge request's target branch |
| Push-created branch pipeline | Compares against the previous commit on the branch |
| Pipelines without a push event as a baseline, such as schedule or UI-triggered pipelines | `changes` may match unexpectedly because there is no default push diff to compare against |

Therefore, a job using `changes` may run properly when a merge request is updated yet always run in a schedule. When a pipeline lacks a push event, consider `compare_to` to choose a baseline ref.

Example comparing the current branch with the default branch:

~~~yaml
dependency_audit:
  stage: test
  script:
    - ./scripts/audit-dependencies.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - package-lock.json
          - services/**/package-lock.json
    - when: never
~~~

In the example, the job is selected for a schedule only when there are changes relative to `refs/heads/main` in one of the listed paths. The comparison ref must exist and suit the pipeline's purpose. If the project's default branch is not `main`, replace it with the right ref.

When using `compare_to`, consider new branches without a common commit or cases where the chosen ref does not exist. Validate the configuration and test against real refs to be sure the diff scope behaves as intended.

## Using Globs to Narrow File Scope

`changes` and `exists` support glob patterns, covering multiple files without listing every name. Common patterns:

| Pattern | Intended use |
|---|---|
| `backend/*` | Matching entries directly under the backend directory |
| `backend/**/*` | Files and subdirectories across multiple levels under backend |
| `**/*.go` | Go files anywhere in the repository |
| `services/*/package.json` | Manifests one level directly under services |
| `docs/**/*.md` | Markdown files in the docs directory tree |

Choose patterns specific enough to avoid running jobs out of scope. An overly broad pattern like `**/*` matches nearly every change; an overly narrow pattern can miss configuration files in subdirectories or shared files.

Path names and letter casing must match the repository consistently. When changing directory structures, update the corresponding patterns and re-verify with CI Lint or pipeline simulation.

## Monorepo Example: Running Jobs by Component

Suppose a repository has the following structure:

~~~text
.
├── frontend/
│   ├── package.json
│   └── src/
├── backend/
│   ├── package.json
│   └── src/
├── shared/
│   └── contracts/
├── docs/
└── .gitlab-ci.yml
~~~

The team wants to run frontend tests when frontend or shared contracts change, and backend tests when backend or shared contracts change. Both jobs are only appropriate if the corresponding manifest exists.

~~~yaml
stages:
  - test

frontend_test:
  stage: test
  script:
    - npm --prefix frontend ci
    - npm --prefix frontend test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" || ($CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH)'
      changes:
        paths:
          - frontend/**/*
          - shared/contracts/**/*
      exists:
        - frontend/package.json
    - when: never

backend_test:
  stage: test
  script:
    - npm --prefix backend ci
    - npm --prefix backend test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" || ($CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH)'
      changes:
        paths:
          - backend/**/*
          - shared/contracts/**/*
      exists:
        - backend/package.json
    - when: never
~~~

Expected outcomes:

| Change | frontend_test | backend_test |
|---|---|---|
| Edit only `frontend/src/app.js` | Runs if frontend manifest exists | Does not run |
| Edit only `backend/src/api.js` | Does not run | Runs if backend manifest exists |
| Edit `shared/contracts/schema.json` | Runs if frontend manifest exists | Runs if backend manifest exists |
| Edit only `docs/guide.md` | Does not run | Does not run |
| Delete `backend/package.json` in merge request | Unaffected | Does not run because `exists` does not match |

The example limits jobs to `push` and `merge_request_event`. If the team wants to run on a schedule, add a separate rule or adjust the `if` condition and select an appropriate `compare_to` for `changes`. Relying solely on `changes` in a schedule can cause the job to run even without a push diff.

## Combining Conditions with workflow:rules

Job-level `rules` decides which jobs are added to a pipeline. `workflow:rules` decides whether the pipeline is created at all. If `workflow:rules` excludes an event, job rules cannot make the pipeline appear.

You can use source conditions at the workflow level to exclude unnecessary pipelines, then use `if`, `changes`, and `exists` in each job to limit work. Example:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

stages:
  - test

backend_test:
  stage: test
  script:
    - ./scripts/backend-test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" || ($CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH)'
      changes:
        paths:
          - backend/**/*
      exists:
        - backend/package.json
    - when: never
~~~

Workflow allows merge request pipelines and branch push pipelines. Then, the backend job appears only when the source matches, backend has changes, and the backend manifest exists. Other jobs in the pipeline can have their own sets of conditions.

You do not need to repeat every workflow condition in every job if the pipeline already restricts sources appropriately. However, a job with specific requirements on source, changes, or existing files still needs to declare its corresponding conditions to avoid running in the wrong context.

## Rule Ordering and Rule Attributes

GitLab evaluates rules from top to bottom and stops at the first matching rule. Therefore, exclusion conditions should be placed before broader conditions. For instance, if a general rule matching every push is placed before a tag-specific rule, the specific rule may never be evaluated.

`when` determines how a job is scheduled when a rule matches, such as `on_success`, `manual`, or `never`. `allow_failure` can allow the pipeline to continue when an optional job fails. These attributes belong to the specific rule that matched.

A pattern ending with `when: never` makes it explicit that the job does not run when none of the preceding conditions apply:

~~~yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    changes:
      paths:
        - app/**/*
  - when: never
~~~

Here, the first rule requires both a merge request source and changes in app. If either condition is not met, the first rule does not match and the final rule excludes the job from the pipeline.

## Common Mistakes and Fixes

### Placing Conditions in Separate Rules While Expecting All to Be True

If `if`, `changes`, and `exists` are placed in three separate rules, GitLab treats them as alternatives. Only one rule needs to match for the job to be added to the pipeline. If all three conditions are required together, put them in the same rule.

### Misunderstanding a paths List as Requiring All Paths to Match

Within a `changes` or `exists` block, the path list is a set of alternatives: at least one matching path satisfies the condition. If multiple specific files must all exist together, use explicitly designed rules or script checks; do not assume an `exists` list is an AND operation.

### changes Always Matches in Schedules

Scheduled pipelines do not have a default push diff like branch pipelines. If you need to compare changes, use `compare_to` with an existing, appropriate ref, or design rules according to the schedule's purpose.

### Using exists to Check Files Generated Inside a Job

`exists` is evaluated when GitLab creates the pipeline, before the Runner executes jobs. It cannot check files created by `script`, artifacts, or prior build steps. If you need to verify generated files, check them in the script or use appropriate artifact/`needs` relationships.

### Glob Patterns Too Broad or Too Narrow

Overly broad patterns cause jobs to run on unrelated changes; overly narrow patterns miss files. Test with representative paths, including root-level files, subdirectories, and shared configurations.

### Job Does Not Run Even Though Files Changed

Check in order: does the pipeline source match `if`, is the `changes` comparison ref right, are paths relative to the repository root, does the manifest exist in the evaluated ref, and did an earlier rule already match with different attributes?

### Job Runs in Unwanted Pipelines

Check sources without push events, default `changes` behavior, overly broad `if` expressions, and rule order. If the pipeline should not be created from that source at all, restrict it with `workflow:rules`; if only one job is unsuitable, restrict it in the job's `rules`.

## Design and Verification Workflow

When you need to limit a job by changed contents, follow these steps:

1. Identify the component or task the job serves.
2. Select the appropriate pipeline sources using `if` to avoid running the job in unnecessary contexts.
3. List all paths affecting the job, including shared libraries or configurations.
4. Use `changes` to select the job when at least one path in the list changes.
5. Use `exists` if the job makes sense only when the corresponding manifest, configuration, or component exists in the repository.
6. Place conditions that must hold simultaneously in the same rule; use multiple rules when describing alternative cases.
7. Check the comparison baseline of `changes`, especially for schedule, web, API, tag, or new branches; use `compare_to` when needed.
8. Review rule order and `when`, `allow_failure` attributes.
9. Run CI Lint or pipeline simulation, then test representative cases: with changes, without changes, with manifest, missing manifest, and each pipeline source.

A simple test scenario matrix helps avoid testing only the happy path:

| Source | Relevant files changed? | Manifest exists? | Expected outcome |
|---|---|---|---|
| Merge request | Yes | Yes | Job is added |
| Merge request | No | Yes | Job is skipped |
| Merge request | Yes | No | Job is skipped |
| Schedule | No push diff | Yes | Depends on `compare_to` and source rule |
| Tag push | Yes | Yes | Runs only if `if` allows tags |

## Key Takeaways

- `if` checks context or expressions; `changes` checks diffs against a baseline; `exists` checks whether paths exist in the repository.
- Multiple conditions within the same rule must all be true; multiple rules are alternatives evaluated in order.
- A path list in `changes` or `exists` matches when at least one item matches.
- `changes` depends on the pipeline source and comparison ref. For sources without a default push diff, consider `compare_to`.
- `exists` is evaluated at pipeline creation time, not against files generated by jobs.
- Combining `if`, `changes`, and `exists` scopes jobs by source, changed content, and repository structure.
- Always test both matching and non-matching cases with CI Lint or actual pipelines.

## Self-Check Questions

1. When placing `if`, `changes`, and `exists` in the same rule, how does GitLab combine the conditions?
2. A job has two rules: the first has only `changes`, and the second has only `exists`. What happens if only one of the two conditions matches?
3. Why can `rules:changes` match unexpectedly in a scheduled pipeline, and when should `compare_to` be used?
4. Can `rules:exists` check a file created by an earlier build job? Explain.
5. In a monorepo, propose conditions to run backend tests only when the backend has changes, the pipeline comes from a merge request, and the backend manifest exists.
