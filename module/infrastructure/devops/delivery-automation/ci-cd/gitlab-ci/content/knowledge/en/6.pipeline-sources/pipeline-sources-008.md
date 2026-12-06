# Analyzing Incoming Events Before Deciding to Create a Pipeline

GitLab CI/CD can create pipelines after many types of events: a developer pushing a commit, opening a merge request, creating a tag, a scheduled run time arriving, or calling a pipeline via the API. Each event carries a different context. Checking only the branch name or using a single generic condition for every case can cause a project to create duplicate pipelines, miss verification steps, or inadvertently allow a deployment workflow to run in an inappropriate context.

Before GitLab creates a pipeline, the configuration can analyze the incoming event and decide whether a pipeline should be created. Afterward, each job's rules decide which jobs are included in the created pipeline. These two layers of decision-making help teams coordinate pipelines according to the exact intent of the event.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with .gitlab-ci.yml. Learners will identify pipeline sources, read key context variables, design `workflow:rules` and job `rules`, and prevent duplicate pipeline creation or deployments in the wrong context.

## Learning objectives

After this lesson, learners can:

- Explain the meaning of `CI_PIPELINE_SOURCE` and common pipeline sources.
- Distinguish branch push, tag push, merge request, schedule, and manual run events.
- Use context variables such as `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_MERGE_REQUEST_IID`, and `CI_OPEN_MERGE_REQUESTS` within their proper scopes.
- Distinguish the role of `workflow:rules` from job-level `rules`.
- Design pipeline creation conditions and job selection based on event type.
- Detect and mitigate the risk of simultaneously creating branch pipelines and merge request pipelines.

## Incoming events determine pipeline context

A pipeline is not defined solely by commit content. GitLab also needs to know which event requested the workflow run. For example:

- A commit is pushed to a branch so the team can verify changes.
- A tag is pushed to mark a release version.
- A merge request is opened or updated to verify changes before merging.
- A schedule triggers periodic work, such as dependency checks or report generation.
- A user clicks Run pipeline in the UI, calls the API, or uses a trigger token to request a run.
- Another pipeline invokes a downstream or child pipeline.

The event source affects which predefined variables GitLab provides, which rules match, and which jobs make sense for that run. Therefore, before writing conditions, clearly identify what purpose the pipeline serves and where it is triggered from.

## Identifying the source with CI_PIPELINE_SOURCE

`CI_PIPELINE_SOURCE` is a predefined variable indicating the source that created the pipeline. Common values include:

| Value | Typical context | Example purpose |
|---|---|---|
| `push` | Push commit to a branch or push a tag | Verify source code after repository updates |
| `merge_request_event` | Events related to a merge request | Verify changes before merging |
| `schedule` | Pipeline triggered on a schedule | Dependency scanning or periodic reporting |
| `web` | User runs pipeline from the GitLab UI | On-demand manual runs |
| `api` | Create pipeline via Pipelines API | External system integration |
| `trigger` | Triggered via pipeline trigger token | Another system requests a pipeline |
| `pipeline` | Multi-project pipeline invokes a pipeline in another project | Coordination across multiple repositories |
| `parent_pipeline` | Parent pipeline invokes a child pipeline | Split a pipeline into smaller parts |
| `external_pull_request_event` | Supported external pull request event integration | Verify changes from an external source control system |

GitLab may add pipeline sources for other features and integrations. The list of available values depends on the version and enabled features; when designing conditions for a specialized source, consult the GitLab documentation corresponding to your system version.

Important distinctions:

- `push` covers both branch pushes and tag pushes. You must also inspect branch or tag variables to know the ref type.
- `web` is the source of a pipeline created from the Run pipeline action in the UI. It differs from a manual job inside an already existing pipeline.
- `trigger` is a pipeline created with a trigger token; `api` is a pipeline created via the API. These two sources should not be treated as the same type merely because both originate from automated systems.
- `pipeline` generally represents a downstream pipeline invoked from another project; `parent_pipeline` represents a child pipeline invoked from a parent pipeline within a parent-child structure.

## Reading context variables accurately

`CI_PIPELINE_SOURCE` indicates the event source. Other variables describe the ref and related context.

| Variable | Meaning | Usage notes |
|---|---|---|
| `CI_COMMIT_BRANCH` | Branch name of a branch pipeline | Present in branch pipelines; not set for tag pipelines and merge request pipelines |
| `CI_COMMIT_TAG` | Tag name that triggered the pipeline | Present in tag pipelines; used to distinguish tag-based releases |
| `CI_COMMIT_REF_NAME` | Running ref name | Can be a branch or a tag; do not use alone if you need to tell the two apart |
| `CI_MERGE_REQUEST_IID` | IID of the merge request | Present in merge request pipelines |
| `CI_OPEN_MERGE_REQUESTS` | List of open merge requests associated with the branch in supported contexts | Commonly used to avoid running branch pipelines and merge request pipelines concurrently |
| `CI_COMMIT_SHORT_SHA` | Shortened commit SHA | Useful for logging and version traceability |

Do not assume every variable exists in every pipeline type. For example, a condition relying solely on `CI_COMMIT_BRANCH` will not match tag pipelines or merge request pipelines. If you need to handle multiple contexts, combine `CI_PIPELINE_SOURCE` with the corresponding ref variable.

## Two decision layers: workflow and job rules

GitLab provides two key places to decide which work runs.

### workflow:rules — should the pipeline be created?

`workflow:rules` is evaluated before GitLab creates jobs. It decides whether a pipeline is created in the current context. If no rule matches, the pipeline is not created.

Example:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
~~~

In this configuration, GitLab allows merge request pipelines and branch push pipelines. Other sources, including tag pushes, schedules, or Run pipeline actions, are excluded by the final rule. This is an intentional policy in the example; if a project needs tags, schedules, or manual runs, conditions for those sources must be added.

`workflow:rules` is suitable for setting pipeline-wide policies, such as creating pipelines only for merge requests, main branches, or release tags.

### rules — which jobs are added to the pipeline?

Job-level `rules` are evaluated after the pipeline is permitted to be created. They decide whether a job is added to the pipeline and certain execution properties of the job, such as `when`, `allow_failure`, or job-specific variables.

Example:

~~~yaml
unit_test:
  stage: test
  script:
    - ./scripts/unit-test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy-production.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
      when: manual
    - when: never
~~~

`unit_test` is added to merge request or branch push pipelines. `deploy_production` appears only in pipelines created by tag pushes and requires manual action to run. A manual job still belongs to an already created pipeline; it is not a new pipeline source.

In both `workflow:rules` and job `rules`, rules are evaluated in order from top to bottom. The first matching rule determines the outcome; subsequent rules are not evaluated further. Therefore, rule ordering can change pipeline behavior.

## Analyzing common pipeline sources

### Branch push

When a commit is pushed to a branch, `CI_PIPELINE_SOURCE` is typically `push` and `CI_COMMIT_BRANCH` contains the branch name. This is an appropriate context for running linting, unit tests, builds, and fast checks.

Example running checks only on branches:

~~~yaml
branch_checks:
  stage: test
  script:
    - ./scripts/check.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
~~~

If the branch already has an open merge request, GitLab can create both a branch pipeline and a merge request pipeline, depending on the active rules. The team must explicitly choose whether to run one or both types to avoid wasting Runner capacity and creating confusing check statuses.

### Tag push

Tag pushes also typically have source `push`, but `CI_COMMIT_TAG` is set and `CI_COMMIT_BRANCH` is not set. Tags are commonly used to identify versions to package or release.

Example:

~~~yaml
release_package:
  stage: package
  script:
    - ./scripts/package-release.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
~~~

Do not use `CI_PIPELINE_SOURCE == "push"` alone to gate production deployments, because that condition also matches branch pushes. Check `CI_COMMIT_TAG` as well, and combine with protected tags or deployment permissions aligned with your release policy.

### Merge request

Merge request pipelines have `CI_PIPELINE_SOURCE` set to `merge_request_event`. GitLab provides merge request variables to configure checks by IID, source branch, or target branch. This is the right context for testing, code analysis, and pre-merge feedback.

Example:

~~~yaml
mr_validation:
  stage: test
  script:
    - ./scripts/validate-change.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
~~~

Merge request pipelines typically run with the source branch's contents in the merge request context. Teams should decide what must be verified before merging and ensure jobs are not granted unnecessary secrets or deployment permissions for untrusted code.

### Schedule

Pipeline schedules are created according to schedules configured in GitLab. The source is typically `schedule`; the pipeline runs against the ref specified in the schedule. For example, a team can run nightly dependency scans or generate weekly reports.

~~~yaml
dependency_audit:
  stage: test
  script:
    - ./scripts/audit-dependencies.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never
~~~

A scheduled run does not necessarily represent newly pushed changes. When using `rules:changes` in a scheduled pipeline or a source without a push event to compare against, the file-change condition may evaluate to true unexpectedly. If comparison with a specific ref is required, consider `compare_to` and verify behavior for your GitLab version.

### Running from the UI, API, or trigger token

Users can create pipelines from the GitLab UI; the source is `web`. External systems can create pipelines via the API (`api`) or a trigger token (`trigger`). These sources are useful when you need to re-run workflows on demand or integrate with orchestration systems.

Do not confuse the Run pipeline action with a manual job. Run pipeline creates a new pipeline; a manual job is simply a job waiting for a user to click run inside an already existing pipeline.

Example allowing pipelines started manually from the UI:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - when: never
~~~

If pipelines are created via the API or trigger tokens, add dedicated conditions and control who can invoke them, which refs are permitted, and which variables can be passed in. Do not use a broad rule that allows every source if the project only needs a few integrations.

### Parent-child and multi-project pipelines

Pipelines can be split into child pipelines or orchestrated across other projects. For child pipelines, the source is typically `parent_pipeline`; for multi-project downstream pipelines, the source is typically `pipeline`.

This matters when configuring downstream jobs. If you only allow `push` or `merge_request_event`, jobs in child pipelines or downstream projects may not be created. Check the actual source and design dedicated conditions for pipeline invocation relationships.

## Avoiding duplicate branch pipelines and merge request pipelines

A common situation is when a team wants:

- Merge request pipelines once a branch has an open merge request.
- Branch pipelines for branches that do not yet have an open merge request.

If jobs have rules for both branches and merge requests without a pipeline-level policy, a single push can create both pipelines. As a result, checks run twice, consume resources, and make status tracking on the merge request harder.

You can use `workflow:rules` to prefer merge request pipelines and skip branch push pipelines when the branch already has an open merge request:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
~~~

Order matters:

1. If the event is a merge request, allow creating the merge request pipeline.
2. If it is a push to a branch and the branch has an open merge request, do not create a branch pipeline.
3. If it is a push to a branch without an open merge request, allow the branch pipeline.
4. Other sources are excluded in the sample policy.

If a project needs tag, schedule, web, API, or downstream pipelines, add the corresponding conditions before the final rule. This example limits the policy to two pipeline types to illustrate deduplication; do not copy it verbatim if your project needs other sources.

## Combined example: deciding pipelines by event source

The following example allows merge request pipelines, branch push pipelines when no merge request is open, tag pipelines, and schedules. Validation jobs run in merge requests, branches, and schedules; the release packaging job runs only when a tag is present.

~~~yaml
stages:
  - test
  - package

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

validate:
  stage: test
  script:
    - ./scripts/validate.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

package_release:
  stage: package
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
~~~

Result analysis:

| Event | Pipeline created? | Expected jobs |
|---|---|---|
| Push to branch with no merge request | Yes | `validate` |
| Push to branch with an open merge request | Branch pipeline not created per sample policy | Merge request pipeline handled by its own event |
| Open or update merge request | Yes | `validate` |
| Tag push | Yes | `package_release` |
| Schedule | Yes | `validate` |
| Run pipeline from UI | No | Excluded by final rule |

This example only illustrates incoming event conditions. The `./scripts/...` commands must exist in the repository with an appropriate execution environment. If the project wants to run checks on tags, allow manual pipelines, or integrate downstream pipelines, both `workflow` and job `rules` must be updated accordingly.

## Process for analyzing events before writing rules

When designing a new pipeline or investigating a missing pipeline, proceed in order:

1. **Identify who or what triggers it:** push, merge request, tag, schedule, UI action, API, trigger token, or another pipeline.
2. **Read the source:** check `CI_PIPELINE_SOURCE` to distinguish event types.
3. **Identify the ref:** check branch, tag, and merge request variables available in that context.
4. **Set pipeline-wide policy:** use `workflow:rules` to allow or deny pipeline creation.
5. **Select jobs:** use per-job `rules` to include only appropriate jobs.
6. **Check rule ordering:** the first matching rule decides the outcome; place exclusions before broad conditions.
7. **Check for duplicate pipeline risk:** check whether a branch has an open merge request and decide which pipeline to keep.
8. **Simulate and test run:** validate configuration with CI Lint or pipeline simulation tools if available, then create pipelines in representative contexts and inspect actual jobs.

When investigating, record `CI_PIPELINE_SOURCE`, the ref name, and pipeline type in a safe log. These details help the team reproduce conditions without printing secrets or all environment variables.

## Common mistakes

### Checking only CI_PIPELINE_SOURCE equal to push

`push` covers both branches and tags. If a deployment job should run only on tag releases, add a `CI_COMMIT_TAG` condition. If a job should run only for branches, check `CI_COMMIT_BRANCH`.

### Using CI_COMMIT_BRANCH for merge request pipelines

`CI_COMMIT_BRANCH` is not set in merge request pipelines. Use `CI_PIPELINE_SOURCE == "merge_request_event"` and the appropriate merge request variables when you need the source or target of a change.

### Placing broad conditions before specific conditions

Because GitLab uses the first matching rule, a broad condition like `if: '$CI_COMMIT_BRANCH'` can catch cases the author intended to handle separately. Place exclusions and specific conditions before general conditions.

### Confusing manual jobs with web-sourced pipelines

`when: manual` creates a job awaiting action in the current pipeline. It does not change `CI_PIPELINE_SOURCE` and does not create a new pipeline. When a user needs to start a new pipeline from the UI, that is the `web` source.

### Pipeline does not appear because workflow does not match

Job rules cannot create a pipeline if `workflow:rules` has already excluded the event. When a pipeline is missing from the list, check the workflow policy first; when the pipeline exists but jobs are missing, check the job rules.

### Using rules:changes in sources without a push diff

For schedules, tags, or certain pipeline sources without a push event to compare against, `rules:changes` can evaluate to true unexpectedly. Combine with source conditions, use `compare_to` when comparing against a specific ref is needed, and verify behavior on your project's GitLab version.

## Key takeaways

- `CI_PIPELINE_SOURCE` indicates the event that created the pipeline; `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, and merge request variables describe additional context.
- `push` can be either a branch push or a tag push; you must check ref variables to distinguish them.
- `workflow:rules` decides whether a pipeline is created; job-level `rules` decides which jobs are added to the pipeline.
- Rules are evaluated in order and the first matching rule decides the outcome.
- Branch pipelines and merge request pipelines can run as duplicates without an appropriate coordination policy.
- Manual jobs are not a new pipeline source; pipelines run from the UI have source `web`.
- Verify the actual source and ref before permitting release jobs or exposing secrets.

## Self-check questions

1. A pipeline has `CI_PIPELINE_SOURCE=push`. Which variable do you need to check to know whether it is a branch push or a tag push?
2. At which stage are `workflow:rules` and job `rules` evaluated, and what does each decide?
3. Why can a branch with an open merge request create both a branch pipeline and a merge request pipeline?
4. A production deploy job must run only on tag pushes. Write a `rules` condition to restrict the job to that context.
5. When a scheduled pipeline has no new code changes, why can `rules:changes` produce a different result than a push pipeline?
