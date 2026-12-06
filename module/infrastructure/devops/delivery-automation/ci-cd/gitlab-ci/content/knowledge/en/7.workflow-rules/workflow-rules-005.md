# rules:changes and Change Comparison Scope

## Objectives

After this lesson, you will be able to use `rules:changes` to include a job in a pipeline only when relevant files have changed. You will identify what baseline GitLab compares changes against in each pipeline type, when to set `compare_to`, and how to avoid unexpected job runs.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`. In repositories with multiple components, `rules:changes` helps run tests, builds, or packaging only for the affected parts, reducing pipeline duration and runner usage.

## What Does `rules:changes` Check?

`rules:changes` checks whether any path in a list has changed within the comparison scope used by GitLab. If at least one path matches, the `changes` condition evaluates to true. If no path matches, the rule does not match.

For example, an API test job only needs to run when the API code or shared library changes:

```yaml
api_tests:
  stage: test
  rules:
    - changes:
        - services/api/**/*
        - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

In the list above, paths are combined with OR logic: a single matching path makes `changes` true. `when: never` acts as the final rule to exclude the job if there are no relevant changes. Rules are evaluated in order; GitLab uses the first matching rule.

This minimal example needs source restrictions if the job could also appear in scheduled, manual, or tag pipelines. In contexts without a default push diff, `changes` can evaluate to true even if no relevant files recently changed. Later sections show how to use `if` and `compare_to` to handle those cases.

Paths are relative to the repository root. Some common patterns:

| Pattern | Match scope |
| --- | --- |
| `README.md` | README file at the root directory. |
| `services/api/*` | Direct entries inside `services/api/`. |
| `services/api/**/*` | Files inside `services/api/` and its subdirectories. |
| `*.md` | Markdown files at the root directory. |
| `**/*.md` | Markdown files across nested directories. |

You can combine `if` and `changes` within the same rule. In that case, every condition in the rule must be true. The following example runs the job only if the pipeline is a merge request and there are changes in the API:

```yaml
api_mr_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

Here, `if` and `changes` are combined with AND. A merge request that does not modify the paths above will not add the `api_mr_tests` job to the pipeline, even though the pipeline source condition is true.

## What Baseline Does GitLab Compare Changes Against?

The most important point when using `rules:changes` is understanding the default diff scope. The baseline depends on the pipeline type:

| Pipeline type | Default comparison scope for `changes` |
| --- | --- |
| Merge request pipeline | Compares source branch changes against the merge request's target branch. |
| Push-triggered branch pipeline | Compares the current commit with the previous commit on the branch. |
| New branch pipeline | No previous commit on the branch to compare against; `changes` evaluates to true by default. |
| Pipelines not tied to a push event such as schedule, web, API, or tag | No corresponding default push diff; `changes` evaluates to true by default. |

```mermaid
flowchart TD
    A[GitLab evaluates rules:changes] --> B{Pipeline type?}
    B -->|Merge request| C[Diff source branch against target branch]
    B -->|Push on existing branch| D[Diff current commit against previous commit]
    B -->|New branch or no push diff| E[Evaluate changes as true]
    C --> F[Match paths]
    D --> F
    E --> G[Job may be added to pipeline]
    F --> H{Any path matches?}
    H -->|Yes| G
    H -->|No| I[Rule does not match]
```

Therefore, the same `changes` declaration can produce different results across merge requests, branch pushes, and schedules. If you check only filenames while ignoring the comparison baseline, a job can run in pipelines without relevant changes.

### Merge Request Pipeline

In a merge request pipeline, GitLab checks changes between the source branch and target branch by default. This is usually the right behavior when you want to test the changes the merge request introduces into the target branch.

For example, a merge request from `feature/api-pagination` into `main` adds the API test job only if the merge request diff includes files in `services/api/` or `libs/shared/`:

```yaml
api_mr_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

There is no need to declare `compare_to` in this standard case if you want to use the merge request's target branch as the default baseline.

### Push-Triggered Branch Pipeline

In a pipeline created after a push to an existing branch, GitLab compares the new commit with the previous commit on the same branch. The job is added only if a path in the list changed in that push.

```yaml
api_branch_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - services/api/**/*
        - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

This rule has one case to watch out for: a new branch pipeline has no prior commit on the branch to use as a baseline. In that case, `changes` evaluates to true by default and the job can run even if the first commit does not modify any of the listed paths.

## Using `compare_to` to Choose the Comparison Baseline

The `compare_to` attribute lets you specify the ref to use as the comparison baseline instead of the default. The ref can be a branch, tag, or commit SHA. When using `compare_to`, GitLab checks changes between the ref running the pipeline and the specified ref.

Full syntax:

```yaml
rules:
  - changes:
      compare_to: 'refs/heads/main'
      paths:
        - services/api/**/*
        - libs/shared/**/*
```

For example, a pipeline running on the `feature/api-v2` branch needs to check whether the branch currently has any API changes compared to `main`. You can use:

```yaml
feature_api_checks:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/api/**/*
          - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

With this configuration, the job is added only when the pipeline is a push on a non-default branch and the diff between the current branch and `main` contains matching files. If the branch has no changes in that scope relative to `main`, the job is skipped.

`compare_to` is also useful for scheduled or manually run pipelines. For example, a schedule configured to run on the `nightly` branch wants to check whether this branch has API-related changes compared to `main`:

```yaml
nightly_api_audit:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/api/**/*
          - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm run audit
```

The schedule must target the `nightly` branch in this example. If the schedule runs directly on `main` and also compares against `refs/heads/main`, the two refs can point to the same content, resulting in no changes to match. Choose a baseline that reflects the exact question the job needs to answer.

### When Should You Set `compare_to`?

- Use the default in merge requests when checking the difference between the source branch and target branch.
- Use the default in existing branch pushes when running jobs based on files changed in the new commit.
- Use `compare_to` for new branches if you do not want `changes` to automatically be true simply because there is no prior commit.
- Use `compare_to` for scheduled, web, API, or other pipelines without a default push diff when comparing against a specific baseline.
- Use `compare_to` in a monorepo when you want to know which components a branch still differs on relative to a baseline, rather than checking only the latest pushed commit.

Choose a clear and stable baseline. If the baseline ref is deleted or does not exist in the project, the comparison may not behave as expected.

## `changes` Scope and `rules` Order

`rules` are evaluated by GitLab from top to bottom. The first rule whose conditions are all satisfied determines whether the job is added to the pipeline along with its `when` attribute and related settings. Therefore, rule order can change the outcome.

The following example allows the job to run in a merge request if the API changed, or in a branch push if the API changed; other sources are excluded:

```yaml
api_checks:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - services/api/**/*
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - services/api/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

Within each rule, `if` and `changes` must both be true. Across rules, selection is ordered: once one rule matches, GitLab stops evaluating subsequent rules.

For a monorepo, list both the component directly and the shared libraries the job depends on. For example, changes in `libs/shared/` can affect the API, web, and worker; if you omit the shared library from the list, test jobs can be skipped even though their code is affected.

GitLab limits the number of patterns in a single `rules:changes` section to 50. Path matching also has a check limit to protect performance; when the number of checks exceeds the 50,000 threshold, glob patterns are treated as matching. With very large diffs, do not rely on globs for an exact filter.

## `rules:changes` Decides the Job, `workflow:rules` Decides the Pipeline

`rules:changes` inside a job decides whether that job is added to the pipeline. `workflow:rules` is evaluated at the pipeline level, deciding whether GitLab creates a pipeline for the current trigger source.

For example, if `workflow:rules` excludes `merge_request_event`, a job with `rules:changes` for merge requests still cannot appear because the merge request pipeline is never created. When investigating a missing job, check both pipeline-creation conditions and job conditions.

## Diagnosing Common Cases

| Symptom | Possible cause | How to check or resolve |
| --- | --- | --- |
| Job runs in schedules even though no relevant files changed | Schedules have no default push diff, so `changes` evaluates to true. | Set `compare_to` with a branch, tag, or SHA as an appropriate baseline. |
| Job runs on the first push to a new branch | New branch has no previous commit to compare against. | Use `compare_to` if you want to compare the new branch against the default branch. |
| Job does not run in a merge request | Source-target diff does not include declared paths, or `if`/`workflow:rules` does not match. | Check target branch, paths, and rule conditions. |
| Job does not run even though code was modified | Path glob does not cover the file, shared library was omitted, or baseline is wrong. | Verify paths from repository root and the ref in `compare_to`. |
| Job runs for more components than expected | Pattern is too broad or comparison scope contains many changes. | Narrow paths and redefine the baseline. |
| No pipeline visible or many jobs skipped | Pipeline-level and job-level conditions are excluding the current source. | Check `workflow:rules`, then check each job's `rules`. |

When debugging, record four pieces of information: `CI_PIPELINE_SOURCE`, the branch or tag being run, the baseline used for comparison, and the list of paths that actually changed. These four items help pinpoint whether the issue lies in the pipeline source, diff scope, or path pattern.

## Practice Exercise

1. Create two directories `services/api/` and `services/web/`, each containing a README file or test source code.
2. Create two jobs `api_tests` and `web_tests`; use `rules:changes` so each job runs only when its corresponding directory changes.
3. Create a merge request from a test branch into `main`; edit only one component and observe which job is added to the pipeline.
4. Push a second commit to the branch; confirm the default comparison scope checks only the new commit's changes against the previous commit.
5. Create a new branch and observe default `changes`; then add `compare_to: 'refs/heads/main'` to control the baseline.
6. Create a schedule on the test branch and add `compare_to`; confirm the job runs only when the diff against the baseline includes matching paths.
7. Modify a file in `libs/shared/` and add this path to dependent jobs to verify the impact of shared code.

Once completed, you can design job run conditions based on the exact scope of changes. Choosing the right baseline is just as important as writing globs: a correct pattern comparing against the wrong ref can still produce redundant pipeline runs or miss essential tests.
