# Avoiding Self-Trigger Loops and Duplicate Pipelines

## Objectives

After this lesson, you will be able to design pipelines with triggers and automation without causing infinite self-trigger loops or creating multiple pipelines for the same change. You will learn how to identify pipeline sources, restrict pipeline creation using `workflow:rules`, constrain jobs that call APIs or downstream pipelines, and distinguish loop-prevention mechanisms from job serialization mechanisms.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. A pipeline can create commits, call trigger tokens, launch downstream projects, or call the GitLab API. If the new pipeline runs the same automation and repeats that action, a small change can produce an unstoppable chain of pipelines. A single push can also create both a branch pipeline and a merge request pipeline if the configuration does not control sources.

## Two problems to distinguish

A **self-trigger loop** occurs when pipeline A creates an event that causes pipeline A to run again, or two pipelines trigger each other back and forth. For example, a job updates a version file and pushes a commit; the new commit creates a pipeline; that pipeline updates the file and pushes again.

**Duplicate pipelines** occur when the same change spawns multiple unnecessary pipelines. For example, pushing to a branch with an open merge request creates both a branch pipeline and a merge request pipeline, both running the same test suite.

```mermaid
flowchart TD
    A[Pipeline A] --> B[Job creates commit or trigger]
    B --> C[Push or downstream event]
    C --> D[Pipeline A runs again]
    D --> B
    E[Single push] --> F[Branch pipeline]
    E --> G[Merge request pipeline]
```

Loops must be blocked via source conditions and bounded automation design. Duplicate pipelines must be handled with rules selecting one pipeline type appropriate for the context. `resource_group` only serializes jobs sharing a resource; it does not prevent pipelines from being created.

## Identifying pipeline sources

GitLab provides the predefined variable `CI_PIPELINE_SOURCE` to indicate how a pipeline was created. Common values:

| Value | Pipeline creation source |
| --- | --- |
| `push` | Pushing a commit or tag to the repository. |
| `merge_request_event` | A merge request event. |
| `schedule` | A pipeline schedule. |
| `web` | A user running a pipeline from the UI. |
| `api` | A pipeline created via the Pipelines API. |
| `trigger` | A trigger token calling the pipeline trigger API. |
| `pipeline` | A multi-project downstream pipeline. |
| `parent_pipeline` | A child pipeline created from a parent pipeline. |

Source values help configure jobs to run only in the right context. For example, a release job can run only on pushes to the default branch; merge request tests can run only on `merge_request_event`; periodic sync jobs can run only from `schedule`.

Do not infer pipeline source solely from branch names or commit messages. Use `CI_PIPELINE_SOURCE` to distinguish events, then combine it with branch, tag, permission, and other conditions.

## Controlling pipelines right at `workflow:rules`

`workflow:rules` decides whether a pipeline is created at all. This is the right layer to define which pipeline sources a project accepts and to eliminate duplicate cases.

The example below prefers merge request pipelines; if a branch already has an open merge request, it suppresses the push-created branch pipeline, while still allowing branch push pipelines when no merge request exists and allowing schedules:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

stages:
  - test

unit_tests:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm test
```

In this example:

- Merge request pipelines are created when the source is `merge_request_event`.
- Branch push pipelines are skipped if `CI_OPEN_MERGE_REQUESTS` indicates the branch has an open merge request.
- Branch push pipelines are still created when no merge request is open.
- Schedules are still permitted to run.
- Other sources are rejected by the final rule.

This is a sample policy, not a one-size-fits-all configuration. If your project needs tag, API, trigger token, multi-project, or child pipelines, add explicit rules for each required source. Also check pipeline schedules on branches with open merge requests to ensure push conditions do not accidentally block schedules.

`workflow:rules` controls pipeline creation. Job-level `rules` control which jobs are added to an already-created pipeline. Both layers must stay consistent: allowing MR sources in workflow while leaving all required jobs restricted to `push` can result in MR pipelines missing required checks.

## Constraining jobs that commit or push back to the repository

Automation often needs to write results back to the repository, such as bumping versions, generating changelogs, or syncing generated files. If the commit created by the job triggers the same pipeline that ran that job, the automation can loop.

Before creating a commit, check that:

- The job runs only on permitted branches/refs, usually the default branch or a dedicated automation branch.
- Commits are created only when content actually changes; avoid empty commits or unnecessary timestamp updates.
- Only the exact files automation is permitted to modify are staged.
- There is a convention to recognize bot-created commits and a clear policy for pipelines triggered by those commits.
- If the commit needs a follow-up pipeline, restrict which jobs run in that follow-up pipeline so the commit-creation step itself does not repeat.

Example job updating metadata only when source files change and running only on the default branch:

```yaml
update_generated_metadata:
  stage: prepare
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      changes:
        paths:
          - "specs/**/*"
          - "tools/metadata-generator/**/*"
    - when: never
  script:
    - ./ci/update-metadata.sh
    - git diff --quiet -- generated/metadata.json || ./ci/commit-generated-metadata.sh
```

The `changes` condition reduces how often the job runs when relevant inputs are untouched. The script should ensure it creates a commit only if the output file differs from the repository. However, if the created commit also modifies paths under `specs/` or `tools/metadata-generator/`, the job can still re-run; add an automation commit marker or separate generation from verification.

## Choosing how to handle automation commits

There are several ways to control pipelines after automation pushes a commit. Choose based on whether that commit still needs testing.

### Approach 1: Let the automation commit's pipeline run, but skip the commit-creating job

This is usually best when a commit of generated files still needs linting, testing, or verification in a new pipeline. You can put a stable marker in the commit message and let the commit-creating job run only when that marker is absent:

```yaml
update_generated_metadata:
  stage: prepare
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_MESSAGE !~ /\[automation-generated\]/'
      changes:
        paths:
          - "specs/**/*"
          - "tools/metadata-generator/**/*"
    - when: never
  script:
    - ./ci/update-metadata.sh
    - git diff --quiet -- generated/metadata.json || ./ci/commit-generated-metadata.sh
```

The commit script must add the `[automation-generated]` marker to the message. The pipeline triggered by that commit still runs other verification jobs, while the metadata update job does not repeat. The marker is strictly a job-routing signal; never use commit messages as an authorization mechanism.

### Approach 2: Use skip CI for commits that do not need a pipeline

GitLab supports the `[skip ci]` or `[ci skip]` directive in commit messages to skip creating a pipeline for that commit. The `ci.skip` push option can also skip push-created branch pipelines.

Example commit message:

```text
chore: update generated metadata [skip ci]
```

This fits when the commit contains only outputs already verified by the current pipeline and needs no new pipeline. However, it also skips checks on the new commit. Moreover, the `ci.skip` push option skips branch pipelines, not merge request pipelines. Skip CI is therefore not a substitute for `workflow:rules` or loop-safe design.

Never use `[skip ci]` to hide failures or bypass required checks. If a commit touches source code, dependencies, scripts, or configuration that could affect builds/deploys, let a pipeline verify that commit.

### Approach 3: Use `CI_JOB_TOKEN` to push where supported

GitLab offers an option allowing job tokens to push to repositories in supported versions. When a push is authenticated with `CI_JOB_TOKEN` under this mechanism, GitLab does not create a new pipeline for that push. Availability and permissions depend on GitLab version, project settings, and job token permissions; verify on your instance.

Do not assume every token type behaves the same way. Pushing with a personal access token, project access token, or deploy key can trigger pipelines like a normal push. Check the token type, settings, and actual pipeline source before choosing a solution.

A job token has narrower scope and shorter lifetime than long-lived tokens, though you must still restrict permissions and protect logs. If a push does not create a new pipeline under this mechanism, the current pipeline must still validate the content before committing; a second pipeline will not automatically test the new commit.

## Avoiding loops across projects or trigger APIs

Loops can also happen across multiple projects:

1. Project A's pipeline triggers project B.
2. Project B's pipeline triggers project A.
3. Each run continues invoking the other project.

The solution is to define a clear dependency direction and allow triggers only in that direction. For example, an application project calls a deployment project, while the deployment project never calls back into the application project within the same flow.

With multi-project pipelines, you can declare a trigger job and restrict its source:

```yaml
trigger_deployment_project:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  trigger:
    project: platform/deployment
    branch: main
```

The downstream multi-project pipeline is created with source `pipeline`. In the downstream project, explicitly define which jobs are allowed to run for that source. Never let downstream unconditionally trigger upstream back.

If using a trigger token via the API, keep the token in a CI/CD variable or secret manager, expose it only to jobs that need it, and never print it to logs. Restrict target projects/refs using an allowlist; never accept arbitrary project paths or refs from external input.

Example calling the trigger API with a token stored in `DOWNSTREAM_TRIGGER_TOKEN`:

```sh
curl --fail --request POST \
  --form "token=${DOWNSTREAM_TRIGGER_TOKEN}" \
  --form "ref=main" \
  --form "variables[UPSTREAM_PROJECT]=${CI_PROJECT_PATH}" \
  --form "variables[UPSTREAM_SHA]=${CI_COMMIT_SHA}" \
  "${CI_API_V4_URL}/projects/${DOWNSTREAM_PROJECT_ID}/trigger/pipeline"
```

`DOWNSTREAM_PROJECT_ID` should be a managed configuration value, not an arbitrary project ID supplied by a user. If using caller-provided variables, check them against an allowlist before calling the API. `UPSTREAM_PROJECT` and `UPSTREAM_SHA` help downstream trace provenance, but they do not by themselves authenticate permissions or verify product integrity.

## Distinguishing child pipelines and multi-project pipelines

GitLab uses different sources for the two pipeline types:

| Type | Source in created pipeline | Purpose |
| --- | --- | --- |
| Child pipeline | `parent_pipeline` | Split configuration or workloads within the same project and parent pipeline. |
| Multi-project pipeline | `pipeline` | Orchestrate a pipeline in another project. |
| Trigger token API | `trigger` | A system or script calls the trigger endpoint with a trigger token. |
| Pipelines API | `api` | Create a pipeline via the API with appropriate API access rights. |

When writing `workflow:rules` in a downstream project or child configuration, account for the exact `CI_PIPELINE_SOURCE`. Rules permitting only `push` can cause downstream pipelines to be created with no eligible jobs.

Example downstream job that runs only when invoked from another project:

```yaml
deploy_from_upstream:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - when: never
  script:
    - ./ci/deploy.sh
```

If the project also needs manual or scheduled deploys, add the corresponding sources and explicit permission checks. Never open up every source just to fix skipped jobs.

## Preventing duplicate calls on retries or closely timed events

Jobs can be retried manually, pipelines can be re-run, and webhooks/APIs can deliver the same request multiple times. If each invocation creates a downstream pipeline or runs a deployment, the system can produce duplicate side effects.

Design operations to be idempotent:

- Define a business key from project, commit SHA, environment, and operation type.
- Before creating a release or deploying, check current state to see if the operation already completed.
- Use immutable versions or release IDs so the same version cannot be published with different contents.
- Use locks or serialization mechanisms for operations targeting the same environment.
- Record the request source and upstream pipeline ID for traceability.
- When a target API supports idempotency keys, pass the same key across retries of the same request.

Do not assume GitLab automatically deduplicates identical trigger requests. If the same API request is sent twice, two separate pipelines may be created. Deduplication must live in your orchestration design or the target system.

## Using `resource_group` for its intended purpose

`resource_group` ensures jobs sharing the same resource name do not run concurrently. It fits preventing two jobs from deploying to production or updating a shared resource simultaneously:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  script:
    - ./ci/deploy.sh production
```

If two pipelines both include this job, GitLab queues the jobs via the resource group to prevent concurrent execution. However, both pipelines still exist; once the earlier job finishes, the next job can proceed. `resource_group` does not deduplicate pipelines and does not stop trigger jobs from creating new pipelines.

To avoid an older deployment overwriting a newer one, combine revision/version checks before deploying, cancellation policies, or release state checks. Serialization alone solves only concurrent contention.

## Reducing duplicate pipelines from pushes and merge requests

A branch with an open merge request can create both a branch pipeline and a merge request pipeline if configuration permits both. When both run the same test suite, runners are consumed twice and status checks become confusing.

The `workflow:rules` pattern shown earlier selects the MR pipeline when an MR is open and suppresses the push-created branch pipeline for that branch. When applying it, verify that:

- Required test jobs include a rule for `merge_request_event`.
- Pipeline schedules remain allowed if needed by the project.
- Tag pipelines, API, trigger, and multi-project pipelines are added explicitly where needed.
- No legacy job rules leave a created pipeline source missing required jobs.
- Merge checks evaluate the pipeline attached to the merge request.

Do not try to solve duplicate pipelines by removing required jobs or setting `allow_failure: true`. Pick one pipeline type as the primary verification source and ensure it covers all required checks.

## Auto-cancel is not a loop-prevention mechanism

Depending on project settings, GitLab can auto-cancel older pipelines when a newer pipeline is created on the same ref. This reduces load when developers push repeatedly, but it does not stop a pipeline from creating commits, calling APIs, or triggering downstream loops.

Jobs safe to stop mid-execution can declare `interruptible: true`. Avoid enabling it on jobs with side effects that cannot be interrupted safely, such as deploys, publishes, or migrations without recovery mechanisms.

Auto-cancel reduces redundant work once a newer pipeline appears; it does not prevent new pipelines from being created and does not guarantee a trigger chain terminates.

## Diagnosing looping or duplicate pipelines

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| Every pipeline creates another new pipeline | A commit-pushing or API-calling job runs again in the newly created pipeline. | Inspect trigger jobs, `CI_PIPELINE_SOURCE`, commit markers, and branch/path conditions. |
| Two projects trigger each other | Both upstream and downstream have unconditional trigger jobs. | Establish a single orchestration direction and restrict source and target ref. |
| One push creates two pipelines | Both branch pipelines and MR pipelines are permitted. | Use `workflow:rules` to prefer MR pipelines when an MR is open. |
| Pipeline schedule does not run | Rules allow only `push` or deduplication rules accidentally block schedules. | Add an explicit rule for `schedule` and verify schedule configuration. |
| Downstream pipeline created with no jobs | `workflow:rules` or job `rules` disallow `pipeline`, `trigger`, or `parent_pipeline`. | Identify the downstream type and add the proper source condition. |
| Retry causes duplicate deploy or publish | Operation has non-idempotent side effects. | Use immutable release IDs, state checks, and resource locks. |
| `resource_group` still produces multiple pipelines | Resource groups only serialize jobs. | Add pipeline creation/deduplication controls at the orchestration layer. |
| Bot commits are not tested | Using `[skip ci]` or the skip-pipeline push option. | Remove skip if commits need validation; use a marker to skip only the commit-creating job. |

When investigating, correlate pipeline ID, parent/upstream pipeline ID, project, ref, commit SHA, `CI_PIPELINE_SOURCE`, and the job that issued the API call or push. This timeline reveals which event spawned the next pipeline.

## Hands-on exercise

1. Create a branch with an open merge request; configure workflow to run only the MR pipeline for that branch and verify no duplicate branch push pipeline is created.
2. Add a schedule rule and confirm schedules still create pipelines as expected.
3. Create a job that updates a generated file; run it twice and verify the second run creates no commit when contents are unchanged.
4. Add a commit marker for automation; verify the bot commit's pipeline still runs tests without re-running the commit-creating job.
5. Create a downstream project trigger; restrict the trigger to the default branch and verify downstream does not call back upstream.
6. Send the same trigger request twice; observe two pipelines and design an idempotency check in the downstream operation.
7. Add `resource_group` to a test deploy job; confirm two deployments do not run concurrently while both jobs can still be queued.
8. Compare `[skip ci]` behavior with skipping only the automation job; identify which cases still require pipeline validation.

Once complete, you can control pipeline creation sources, constrain trigger jobs, and design automation that is safe to run repeatedly. Combining `workflow:rules`, job conditions, idempotency, and clear access permissions prevents infinite self-trigger loops and cuts unnecessary duplicate runs.
