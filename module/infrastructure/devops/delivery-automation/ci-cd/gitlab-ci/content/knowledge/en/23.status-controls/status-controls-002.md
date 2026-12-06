# Manual jobs and the difference between optional and blocking steps

In GitLab CI/CD, some operations should not start automatically as soon as the pipeline reaches the corresponding stage. For example, a team may want a tester to explicitly trigger a smoke test on a preview environment, or require someone with release permissions to confirm before deploying to production. GitLab supports manual jobs via `when: manual`; a user starts the job from the UI using the Play action when ready.

A manual job can be either an **optional step** or a **blocking step**. This difference is controlled by `allow_failure`. An optional job lets the pipeline continue even if it has not been run. A blocking job keeps the pipeline in a blocked state until someone runs it and the job completes. Choosing the wrong mode can cause a release pipeline to stall unexpectedly or bypass an important approval step.

## 1. Creating a manual job with `when: manual`

A manual job is declared with `when: manual`:

```yaml
deploy_preview:
  stage: deploy
  script:
    - ./ci/deploy-preview.sh
  when: manual
```

GitLab creates the job in a state waiting for manual action. A user with appropriate permissions opens the pipeline and selects Play to start it. The job does not run automatically just because preceding jobs succeeded.

Manual jobs are commonly used for:

- Deploying to a preview or demo environment on request.
- Running resource-intensive smoke tests or regression checks.
- Creating a release when ready.
- Deploying to production after a review or approval step.
- Performing operational tasks whose timing requires human control.

`when: manual` only controls how the job is started. It does not itself verify whether the person clicking Play is a designated approver; execution permissions also depend on project permissions, protected environments, and related configuration.

## 2. `allow_failure` decides whether a job blocks the pipeline

The `allow_failure` attribute specifies whether a job failure causes the pipeline to fail. For manual jobs, it also determines whether the pipeline must wait for someone to run the job or can continue without it.

| Configuration | Meaning | Pipeline behavior |
|---|---|---|
| `when: manual` and `allow_failure: true` | Optional manual job. | The pipeline can continue and complete even if the job has not been run. If the job is run and fails, that failure does not fail the pipeline. |
| `when: manual` and `allow_failure: false` | Blocking manual job. | The pipeline stays in a blocked state waiting for someone to run the job; a job failure fails the pipeline. |

`allow_failure` is the key distinction. Do not assume that every job with a Play button automatically blocks the pipeline.

## 3. Optional manual jobs

An optional manual job is suitable when an operation is useful but not required for the pipeline to be considered successful.

```yaml
smoke_test_preview:
  stage: verify
  image: alpine:3.20
  script:
    - ./ci/smoke-test-preview.sh
  when: manual
  allow_failure: true
```

In this example:

- The pipeline creates the `smoke_test_preview` job but does not run it automatically.
- Users can click Play to run the smoke test when needed.
- If no one runs the job, the pipeline can still proceed through later stages and finish successfully.
- If the job is run and fails, the pipeline is still not marked failed because `allow_failure: true`.

Suitable use cases:

- Manual checks on a preview environment after the build completes.
- Generating secondary reports for the team's reference.
- Running an extra time-consuming test suite that is not a mandatory merge condition.
- Spinning up a demo environment on demand.

Do not use an optional job for a step that produces a required artifact needed by a later job. If the job is not run, the output may not exist. A downstream job must either include logic to handle the missing artifact, or the artifact-producing step should be designed as an automatic/mandatory job.

## 4. Blocking manual jobs

A blocking manual job is suitable when a decision or action must complete before the pipeline moves forward.

```yaml
deploy_production:
  stage: deploy
  image: alpine:3.20
  environment:
    name: production
    url: https://app.example.com
  when: manual
  allow_failure: false
  script:
    - ./ci/deploy-production.sh
```

With this configuration:

- The pipeline pauses at the `deploy_production` job after previous jobs finish.
- The pipeline status is blocked until an authorized user clicks Play.
- Once the job succeeds, the pipeline can proceed and complete.
- If the job fails, the pipeline transitions to failed.

Suitable use cases:

- Production deployments that require a responsible person to explicitly initiate them.
- Releasing a package or image after review.
- Running migrations whose timing must be controlled.
- A mandatory confirmation step before an operation that affects a live system.

A blocking step makes it clear that the pipeline has not finished the release workflow. Anyone viewing the pipeline can tell it is waiting for action rather than mistaking it for completed.

## 5. State diagram for optional and blocking jobs

```mermaid
flowchart TD
    A["Automatic jobs complete"] --> B{"Manual job has allow_failure?"}
    B -->|"true"| C["Optional job: waiting for Play"]
    C --> D["Pipeline continues"]
    D --> E["Pipeline can succeed even if job has not run"]
    B -->|"false"| F["Blocking job: Pipeline Blocked"]
    F --> G{"Authorized user clicks Play?"}
    G -->|"Not yet"| F
    G -->|"Yes"| H["Job runs"]
    H --> I{"Result?"}
    I -->|"Success"| J["Pipeline continues"]
    I -->|"Failure"| K["Pipeline Failed"]
```

The diagram illustrates the basic behavior. Real pipelines are also affected by other jobs, `rules`, `needs`, cancel state, and success/failure conditions.

## 6. Common pitfall: different `allow_failure` defaults

GitLab applies different defaults depending on how the manual job is declared:

| Declaration style | Default `allow_failure` |
|---|---|
| `when: manual` at job level, outside `rules` | `true` — optional manual job. |
| `when: manual` inside a matched `rules` entry | `false` — blocking manual job. |

This difference very commonly causes bugs when migrating a job from job-level configuration to `rules`.

Example of a manual job outside `rules`:

```yaml
review_preview:
  stage: verify
  script:
    - ./ci/review-preview.sh
  when: manual
```

This job is optional by default because `allow_failure` defaults to `true`.

Example of a manual job selected by `rules`:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./ci/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
```

When the first rule matches, the manual job defaults to a blocking step because `manual` is declared inside `rules`. If you want this job to be optional, you must set `allow_failure: true` in the corresponding rule. If you want to guarantee blocking behavior, declare `allow_failure: false` explicitly.

## 7. Setting `allow_failure` inside `rules`

A rule can define `when` and `allow_failure` right where the condition is selected. The value on the matched rule takes precedence for that match.

Optional manual job when running on the default branch:

```yaml
publish_preview:
  stage: deploy
  script:
    - ./ci/publish-preview.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: true
    - when: never
```

Blocking manual job when running on a Git tag:

```yaml
publish_release:
  stage: release
  script:
    - ./ci/publish-release.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
      allow_failure: false
    - when: never
```

When using `rules`, place `allow_failure` next to `when: manual` in the rule so readers see the intent clearly. This avoids relying on the differing defaults between job-level manual and rules-level manual.

## 8. Combining manual jobs with `needs`

`needs` allows a job to depend directly on another job instead of waiting for the entire previous stage. When a manual job is a dependency, determine whether it is required to produce output for downstream jobs.

Example of a deploy job depending on a manual approval step:

```yaml
stages:
  - build
  - approval
  - deploy

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

approve_release:
  stage: approval
  when: manual
  allow_failure: false
  script:
    - echo "Release approval recorded"

deploy_app:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: approve_release
      artifacts: false
  script:
    - ./ci/deploy.sh dist/app.tar.gz
```

The `deploy_app` job requires artifacts from `build_app` and waits for `approve_release` to finish. Because the manual job is blocking, the pipeline cannot pass the approval step until someone runs the job.

If a manual job is optional yet a downstream job needs an artifact it creates, that design carries risk: the downstream job may lack the required file when the manual job has not been run. Either move mandatory artifact creation into an automatic job, or have the downstream job check for the artifact's presence and explicitly handle the missing case.

`needs:optional: true` has a different purpose: it allows the pipeline to be created when a referenced job might not exist due to `rules` or pipeline configuration. It does not replace `allow_failure` and does not turn a blocking manual job into an optional one.

## 9. Manual jobs are not equivalent to role-based approval

A job with a Play button only indicates that manual intervention is required. If every Developer has permission to run the job, that job does not by itself create an approval workflow restricted to Release Managers.

For production, combine it with:

- Protected environments to restrict who is allowed to deploy.
- Protected branches/tags to restrict the source code eligible for release.
- Protected CI/CD variables or credentials issued only to the appropriate environment.
- Deployment approvals if supported by your workflow and GitLab tier.
- Audit/deployment history to record who deployed and which version.
- `resource_group` to serialize jobs deploying to the same environment.

Example production environment declaration:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
    url: https://app.example.com
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Beyond YAML, mark the `production` environment as protected in GitLab and configure which groups or users are allowed to deploy. `resource_group` only prevents deployment jobs in the same group from running concurrently; it does not determine who has permission to click Play.

## 10. Manual jobs in a release pipeline

A release pipeline can automatically build, test, and publish a candidate, then wait for an authorized person to deploy to production:

```yaml
stages:
  - verify
  - package
  - staging
  - production

unit_tests:
  stage: verify
  script:
    - ./ci/test.sh

build_release:
  stage: package
  script:
    - ./ci/build-release.sh
  artifacts:
    paths:
      - dist/
    expire_in: 14 days

deploy_staging:
  stage: staging
  needs:
    - job: build_release
      artifacts: true
  environment:
    name: staging
  script:
    - ./ci/deploy.sh staging dist/

deploy_production:
  stage: production
  needs:
    - job: build_release
      artifacts: true
    - job: deploy_staging
      artifacts: false
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy.sh production dist/
```

In this flow, production deploy is a blocking step. The pipeline is not considered complete until an authorized person starts it and the deployment job succeeds. Staging must complete before production is allowed to run due to the `needs` relationship.

The `dist/` artifact needs an expiration long enough to cover the review and approval wait time. For releases that must be retained long-term or rolled back, use a package/container registry with stable versions or digests rather than relying on artifacts that can expire.

## 11. What happens when a manual job fails?

The outcome depends on `allow_failure`:

- With `allow_failure: true`, the job failure is treated as allowed. The pipeline can still succeed, while the UI may show the failed job with a warning status.
- With `allow_failure: false`, the job failure fails the pipeline. Dependent jobs or subsequent stages do not continue under the normal success flow.

If the job has run and failed, an authorized user can use Retry after resolving the cause. Retry differs from Play: Play starts a manual job that has not run yet; Retry re-runs a job that has already finished.

Do not set `allow_failure: true` just to keep the pipeline green when a deployment or migration operation fails. Doing so can hide the fact that the system was not properly updated.

## 12. Manual jobs and other control mechanisms

| Mechanism | Purpose | Is it a manual approval? |
|---|---|---|
| `when: manual` | Waits for a user to actively run the job. | Does not itself create approval permissions. |
| `allow_failure` | Determines whether a job failure fails the pipeline; for manual jobs, determines whether it blocks the pipeline. | No. |
| `rules` | Selects jobs and attributes based on pipeline source/ref/variables/changes. | No. |
| `needs` | Declares dependencies and orchestrates jobs. | No. |
| Protected environment | Restricts who is allowed to deploy to an environment. | Can be part of a deployment control workflow. |
| Deployment approvals | Requires deployment approval per configured policy. | Yes, if the feature is supported and configured. |
| `resource_group` | Serializes jobs operating on the same resource. | No. |

Distinguishing these mechanisms helps the pipeline express three things accurately: when a job appears, who can run it, and whether the pipeline can proceed while the job has not run.

## 13. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Pipeline is blocked even though manual job was thought to be optional | `when: manual` was declared in `rules`, where `allow_failure` defaults to false. | Set `allow_failure: true` directly inside the matching rule. |
| Pipeline continues even though production job has not run | Manual job outside `rules` defaults to `allow_failure: true`, or a rule sets true. | Explicitly set `allow_failure: false` for the production step. |
| Job does not appear in the pipeline | No rule matched or the final rule is `when: never`. | Check `CI_PIPELINE_SOURCE`, ref, and rule order. |
| No one can click Play | User lacks permission to run the job or the environment is protected. | Check project permissions, protected environments, and allowed deploy roles. |
| Downstream job is missing an artifact | Artifact is generated by an optional manual job that has not run. | Move artifact generation to an automatic/mandatory job or handle the missing case. |
| Pipeline still runs two deployments concurrently | Jobs do not share the same `resource_group` or use different resource group names. | Use the same resource group for jobs updating the same environment. |
| Manual job fails but pipeline stays green | `allow_failure: true`. | Switch to false if failures must block the workflow. |
| Pipeline waits a long time in blocked state | A mandatory manual job has not been run yet. | Clarify who is responsible and establish a process for handling waiting jobs. |

## 14. Manual job design checklist

- Determine whether the operation is optional or mandatory.
- Explicitly declare `allow_failure` on manual jobs.
- When using `rules`, place `allow_failure` directly in the rule that has `when: manual`.
- Do not make downstream jobs depend on artifacts from an optional job without a fallback plan.
- Use protected environments for production operations that require restricting who can execute them.
- Restrict release sources with protected branches/tags and appropriate rules.
- Use `resource_group` when multiple jobs can update the same environment.
- Set artifact expiration long enough to cover action/approval wait times.
- Distinguish Play (starting a manual job) from Retry (re-running a finished job).
- Monitor blocked jobs and clearly define who owns triggering them.

## 15. Key Takeaways

`when: manual` creates a job waiting for a user to explicitly run it; `allow_failure` decides whether that job blocks the pipeline. A manual job outside `rules` defaults to optional (`allow_failure: true`), whereas a manual job selected inside `rules` defaults to blocking (`allow_failure: false`). Set values explicitly to avoid unintentionally blocking the pipeline or bypassing a mandatory release step. For production, combine manual jobs with protected environments, protected refs, appropriate credentials, and deployment approvals if available. A manual job controls execution timing; approval permissions and deployment permissions must be configured separately.
