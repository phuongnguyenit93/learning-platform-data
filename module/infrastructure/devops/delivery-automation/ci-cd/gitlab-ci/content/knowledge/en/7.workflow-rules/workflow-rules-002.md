# Job `rules` Decides Whether to Include a Job in a Pipeline

In GitLab CI/CD, a pipeline can be triggered by many events: pushing a commit, creating a merge request, running on a schedule, calling the API, or launching manually. Not every job needs to appear in every type of pipeline. Job-level `rules` lets you determine whether a job is added to a pipeline based on the pipeline source, branch, tag, repository changes, or file existence.

This lesson belongs to the **workflow and rules** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides you through designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, deploying, managing artifacts, caching, secrets, merge requests, and release environments. Using job rules properly ensures a pipeline contains only the tasks relevant to each change while preserving necessary checks and approval gates.

## Objectives

After this lesson, you will be able to:

- Explain when GitLab evaluates `rules` and how rules determine whether a job appears in a pipeline.
- Use `if`, `changes`, and `exists` to describe conditions for adding a job.
- Combine multiple conditions within a rule and order rules by priority.
- Distinguish job-level `rules` from `workflow:rules` that control pipeline creation.
- Avoid common configuration mistakes such as non-matching rules, duplicate pipelines, or depending on variables only available after a job runs.

## 1. What Do Job Rules Decide?

GitLab evaluates `rules` when creating the pipeline, before runners begin executing jobs. For each job that defines `rules`, GitLab evaluates the rules from top to bottom. The first matching rule determines whether the job is added to the pipeline along with the attributes of that rule, such as `when` and `allow_failure`.

There are three common outcomes:

- A rule matches and does not set `when: never`: the job is added to the pipeline.
- The first matching rule sets `when: never`: the job is not added to the pipeline.
- No rule matches: the job is not added to the pipeline.

A job that is not added to the pipeline will not appear in the pipeline graph. This is a pipeline-creation-time decision, distinct from a job that was added to the pipeline and later skipped due to execution conditions or dependencies.

Simple example:

```yaml
unit_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

The `unit_tests` job is added to merge request pipelines or pipelines running on the default branch. If the pipeline is a push on a feature branch without a merge request, neither rule matches, so the job does not appear.

When a rule matches without declaring `when`, the default value is `on_success`. The job will be scheduled according to the pipeline order and status just like standard jobs.

## 2. Rule Structure and Evaluation Order

`rules` is a list. Each item describes a set of conditions and the attributes applied if those conditions match:

```yaml
job_name:
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
      allow_failure: false
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: on_success
    - when: never
```

GitLab evaluates the list from top to bottom and stops at the first matching rule. In the example, the job on the `main` branch is added as manual. If the branch condition does not match but the pipeline is a merge request, the job is added and runs automatically. If neither condition matches, the final rule excludes the job from the pipeline.

Attributes from multiple matching rules are not merged. GitLab uses only the first matching rule. Therefore, rule order can change the outcome. Put specific or high-priority conditions first, followed by general conditions and fallback rules.

### Combining Multiple Conditions

Within a single rule item, conditions declared together must all be true at the same time. Example:

```yaml
deploy_staging:
  stage: deploy
  script:
    - ./scripts/deploy-staging.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "develop"'
      changes:
        - "src/**/*"
        - "config/staging/**/*"
      when: on_success
    - when: never
```

The job is added only if the pipeline runs on the `develop` branch and files matching the declared paths have changed. The `if` and `changes` conditions in the same rule have an AND relationship.

If you want any one of several cases to be accepted, use multiple separate rules. For example, a check job added to either merge request pipelines or default branch pipelines:

```yaml
quality_check:
  script:
    - ./scripts/quality-check.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Separate rules are evaluated in order; as soon as one rule matches before the end of the list, the job is added. Think of this as an ordered selection, not a merge of attributes across all matching rules.

## 3. Using `if` with CI/CD Variables

`if` lets you check CI/CD variables that GitLab provides at pipeline creation time. You can compare strings, check whether a variable has a value, and combine logical expressions.

| Expression | Meaning |
| --- | --- |
| `$CI_COMMIT_BRANCH == "main"` | Pipeline is associated with the `main` branch |
| `$CI_COMMIT_TAG` | Pipeline was created for a tag |
| `$CI_PIPELINE_SOURCE == "merge_request_event"` | Pipeline originates from a merge request |
| `$CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH` | Current branch differs from the default branch |
| `$CI_COMMIT_BRANCH =~ /^release\/.+$/` | Branch name matches the `release/...` pattern |
| `$CI_COMMIT_BRANCH == "main" && $CI_PIPELINE_SOURCE == "push"` | Both a push and on the `main` branch |

Example running a packaging job only when pushing a version tag:

```yaml
package_release:
  stage: package
  script:
    - ./scripts/package-release.sh
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
    - when: never
```

The regex pattern here matches tags in the form `v1.2.3`. GitLab uses RE2-compatible regular expression syntax for the `=~` and `!~` operators; the regex must be enclosed in `/` delimiters. When a regular expression is not needed, the `==` comparison is usually easier to read and maintain.

Some commonly used `CI_PIPELINE_SOURCE` values:

| Value | Trigger source |
| --- | --- |
| `push` | Pushing a commit or tag to the repository |
| `merge_request_event` | Merge request event |
| `schedule` | Scheduled pipeline |
| `web` | User runs a pipeline from the GitLab UI |
| `api` | API call creating a pipeline |
| `trigger` | Trigger token creating a pipeline |
| `parent_pipeline` | Child pipeline created by a parent-child pipeline |
| `pipeline` | Multi-project pipeline triggered from another project |

Choose the pipeline source appropriate to the intent. For instance, a change-check job meant specifically for merge requests should check `CI_PIPELINE_SOURCE` rather than only checking the branch name.

## 4. Using `changes` to Run a Job Only When Relevant Files Change

`rules:changes` checks whether paths have changed compared to the comparison scope used by GitLab. This is useful for avoiding time-consuming jobs when a change is unrelated to the part of the application the job handles.

Example running frontend tests only when there are changes in the frontend directory:

```yaml
frontend_tests:
  stage: test
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "frontend/**/*"
        - "package-lock.json"
    - when: never
```

The job is added to the merge request pipeline only if the changes touch one of the listed paths. The `if` condition and the `changes` list in the same rule must both match.

### Pay Attention to the Comparison Scope of `changes`

The result of `changes` depends on the pipeline type and the base commit GitLab uses for comparison. In a merge request pipeline, GitLab compares against the merge request's target branch. In pipelines not tied to a push event, such as scheduled, manual, or tag pipelines, `changes` can evaluate to true because there is no standard push diff to compare against. For a new branch pipeline, the result can also evaluate to true because there is no previous commit on that branch to compare against.

If you need to compare against a fixed ref, you can use `compare_to`:

```yaml
docs_check:
  script:
    - ./scripts/check-docs.sh
  rules:
    - changes:
        compare_to: 'refs/heads/main'
        paths:
          - "docs/**/*"
```

In this example, GitLab compares changes against the `main` branch. Choose a ref suited to your team's branching workflow; if the repository uses a different default branch name, substitute the corresponding value. For merge request pipelines, consider comparing against the target branch so the condition accurately reflects the merge request's changes.

## 5. Using `exists` to Check for Files in the Repository

`rules:exists` lets you add a job when one or more paths exist in the repository. This is useful for monorepos or projects with multiple optional components.

Example adding a service build job only if the service directory contains a manifest:

```yaml
build_billing:
  stage: build
  script:
    - ./scripts/build-service.sh billing
  rules:
    - exists:
        - "services/billing/package.json"
    - when: never
```

If `services/billing/package.json` exists, the job is added to the pipeline. If it does not exist, the fallback rule excludes the job. You can use glob patterns to check multiple files across the repository structure; keep path patterns specific to avoid accidentally triggering too many jobs.

`exists` checks file presence within the repository/ref scope GitLab applies to the pipeline. It does not check whether a file was created by an earlier job. If you need to check an output produced by a job during pipeline execution, perform that check in the `script` of the dependent job and pass the file via artifacts.

## 6. `when` and `allow_failure` Attributes in a Rule

A matching rule can set `when` to define how the job is executed:

| `when` | Behavior |
| --- | --- |
| `on_success` | Runs when prior prerequisites succeed; this is the default if omitted |
| `manual` | Waits for a user to trigger manually |
| `always` | Runs regardless of the success/failure status of prior jobs, according to pipeline conditions |
| `never` | Does not add the job to the pipeline when this rule is the first match |

Example requiring an operator to confirm a production deployment:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy-production.sh
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
    - when: never
```

The job appears only on the default branch and requires manual triggering. `allow_failure: false` makes this manual step a blocking gate: the pipeline waits for a deployment decision rather than treating an unrun job as acceptable. With `when: manual` declared inside `rules`, `allow_failure` defaults to `false`; declaring it explicitly helps readers understand the intent. If you want a manual job not to block the pipeline, you can set `allow_failure: true`.

Do not configure a mandatory quality check as manual optional if the release process requires it to pass. Clearly distinguish whether a job is an approval gate or an optional action.

## 7. Practical Pattern: Selecting Jobs by Pipeline Type

A project might need to validate merge requests, run a full pipeline on the default branch, and package only when a tag is created. You can write:

```yaml
stages:
  - validate
  - test
  - package
  - deploy

lint:
  stage: validate
  script:
    - npm ci
    - npm run lint
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'

unit_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'

package_release:
  stage: package
  script:
    - npm ci
    - npm run build
    - ./scripts/package-release.sh
  artifacts:
    paths:
      - dist/
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
    - when: never

deploy_production:
  stage: deploy
  needs:
    - job: package_release
      artifacts: true
    - job: lint
      artifacts: false
    - job: unit_tests
      artifacts: false
  script:
    - ./scripts/deploy-production.sh
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
      when: manual
      allow_failure: false
    - when: never
```

In this example:

- `lint` and `unit_tests` are added to merge request pipelines, default branch pipelines, or version tag pipelines.
- `package_release` is added only for tags matching the version format.
- `deploy_production` appears only for matching tags and waits for manual approval.
- `needs` forces the deploy job to wait for the release package, lint, and unit tests, downloading artifacts only from `package_release`.

Conditions across different jobs are independent. Therefore, make sure the creation conditions for upstream and downstream jobs are compatible. If `deploy_production` is added while a required job in `needs` is not added, the pipeline can fail to be created because it references a non-existent job. In the example, `package_release`, `lint`, `unit_tests`, and `deploy_production` all have rules for the same version tag pattern, so the prerequisites are all present in a release pipeline.

## 8. Distinguishing Job `rules` from `workflow:rules`

Job-level `rules` decides whether a specific job is added to a pipeline. `workflow:rules` decides whether a pipeline is created in the first place.

| Configuration | Decision scope | Outcome when no rule matches |
| --- | --- | --- |
| `workflow:rules` | Entire pipeline | Pipeline is not created |
| Job-level `rules` | One job | Job is not added to the pipeline |

Example `workflow:rules` allowing only merge request pipelines, pushes on the default branch, or version tag pipelines:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
    - when: never
```

When workflow allows pipeline creation, each job continues to be evaluated according to its own `rules`. `workflow:rules` does not replace job-level `rules`; the two levels serve different purposes and can be used together.

### Avoiding Duplicate Pipelines for Pushes and Merge Requests

A push to a branch that has an open merge request can create both a branch pipeline and a merge request pipeline if the configuration does not control pipeline sources. This easily leads to running lint or tests twice. Decide which pipeline types the project needs and restrict them with appropriate `workflow:rules`. Then use job-level `rules` to select tasks inside the pipelines that are allowed to be created.

## 9. Common Limitations and Mistakes

### Rules Are Evaluated Before Jobs Run

`rules` cannot read values generated by an earlier job while the pipeline is executing. For example, a job that writes `VERSION=1.2.3` to a dotenv artifact cannot use that value to decide whether another job is added to the same pipeline, because the pipeline creation decision happens before the first job runs.

If you need decisions based on runtime results, create a check job and have the subsequent job depend on it via `needs` or an appropriate stage/artifact. The later job can read the file or dotenv variable and decide what action to take in `script`, though the job itself must already have been added to the pipeline from the start.

### Do Not Mix `rules` with `only`/`except`

`only` and `except` are the legacy mechanism for selecting pipelines/jobs. Do not combine them with `rules` in the same job because the two mechanisms have different evaluation rules and defaults, easily producing unpredictable behavior. When migrating, move all of a job's conditions to `rules` and verify all pipeline types that need to be supported.

### Common Scenarios

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Job does not appear in the pipeline graph | No rule matches or the first matching rule sets `when: never` | Check pipeline variables, trigger source, branch, tag, and rule order |
| Job runs in merge requests but not in branch pipelines | Condition only checks `merge_request_event` | Add a separate rule for branch pipelines if that is the desired behavior |
| Job runs even though unrelated directories changed | `changes` compares against an unexpected ref or the pipeline has no standard push diff | Use `compare_to` with an appropriate ref and check the pipeline type |
| Pipeline fails to create because `needs` points to a missing job | Rules of upstream and downstream jobs are incompatible | Align conditions or use `optional: true` if the job can legitimately be absent |
| Job runs twice for the same commit | Both a branch pipeline and a merge request pipeline are created | Design `workflow:rules` to control pipeline sources |
| Job is added but commands inside lack required data | Runtime condition confused with job-creation condition | Pass data via artifacts/dotenv and check inside `script` |

## 10. Verifying Rule Outcomes

When designing rules, test each pipeline type the project is expected to support:

1. Push a commit to a feature branch without a merge request.
2. Push a commit to a branch with an open merge request.
3. Create or update a merge request.
4. Push a version tag.
5. Run a scheduled or manual pipeline if the project uses those sources.
6. Modify files inside and outside the directories declared in `changes`.

For each case, record which jobs must appear, which jobs must be absent, and which jobs must wait for manual approval. Use CI Lint or the Pipeline Editor to validate configuration and expressions; then run actual pipelines to confirm behavior for each source. CI Lint helps validate configuration, but it does not replace testing real events and file changes.

## Completion Checklist

- [ ] Can explain that job-level `rules` decides whether a job is added before runners execute.
- [ ] Understand that the first matching rule determines the job's attributes.
- [ ] Use `if`, `changes`, and `exists` for their intended purposes.
- [ ] Combine AND conditions within a single rule and multiple cases via separate rules.
- [ ] Configure `when` and `allow_failure` appropriately for manual gates.
- [ ] Distinguish job-level `rules` from `workflow:rules`.
- [ ] Avoid using runtime data from a previous job to decide whether a job is created in the same pipeline.
- [ ] Test all pipeline types to avoid missing jobs or duplicate pipeline runs.

Once you understand how GitLab evaluates job rules, you can build pipelines tailored to each kind of change, cut unnecessary work, and still maintain all required checks, artifacts, and approvals before release.
