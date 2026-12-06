# Preventing an Old Pipeline from Overwriting a Newly Deployed Version

In CI/CD, multiple pipelines can run concurrently when a team pushes commits frequently. An older pipeline may build slowly while a newer pipeline finishes quickly and deploys first. If the older job then proceeds to deploy afterward, the newly released version gets overwritten by older source code. This is a race condition in the release process.

GitLab provides coordination mechanisms to reduce this risk: **Prevent outdated deployment jobs** blocks stale deployment jobs, **resource groups** serialize deployments to the same environment, **process modes** control the order jobs are picked from the queue, and **auto-cancel redundant pipelines** stops older cancellable work. Pipelines should also deploy immutable artifacts per commit and include a version freshness check right before updating the environment.

This lesson belongs to the **Releases and Rollbacks** chapter of the **Practicing GitLab CI/CD Pipeline Design with `.gitlab-ci.yml`** module. Learners will analyze scenarios where an old pipeline overwrites a new version, configure protection mechanisms in the right order, choose a process mode, distinguish pipeline cancellation from blocking outdated deployments, design intentional rollbacks, and diagnose jobs marked outdated or waiting on resources.

## 1. Why Can an Old Pipeline Overwrite a New Version?

Each commit push can trigger a new pipeline in GitLab. Different pipelines run independently, and jobs in the same stage can run in parallel. Build, test, and runner queue durations do not necessarily match commit order.

Suppose there are two commits on the default branch:

- Commit `A` is pushed first and creates Pipeline A.
- Newer Commit `B` is pushed later and creates Pipeline B.
- Pipeline A takes 12 minutes to build its image.
- Pipeline B takes 3 minutes to build its image.

Without controls, Pipeline B may deploy first. Pipeline A then finishes building and deploys the older image to the same environment. As a result, production ends up running version A even though commit B is newer.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant PA as Pipeline A (older commit)
    participant PB as Pipeline B (newer commit)
    participant Prod as Production

    Dev->>PA: Push commit A
    Dev->>PB: Push commit B
    PA->>PA: Slow build
    PB->>PB: Fast build
    PB->>Prod: Deploy commit B
    PA->>Prod: Deploy commit A
    Note over Prod: Old version overwrites new version
```

The problem is not parallel builds. Running builds and tests in parallel usually shortens feedback loops. The risk arises when multiple deployment jobs can mutate the same environment without ordering or freshness rules.

The goals of a safe design are:

1. Only one deployment job operates on the same resource at a time.
2. An older job cannot start after a newer deployment has been recorded.
3. Redundant pipelines are cancelled when a new commit arrives, provided those jobs can be safely cancelled.
4. Deploy jobs always use the exact artifact/image bound to their pipeline's commit.
5. Rollback is an intentional action with clear history and auditability.

## 2. Distinguishing Protection Mechanisms

No single keyword solves every scenario. GitLab's mechanisms serve different roles:

| Mechanism | Function | Limitation |
|---|---|---|
| Prevent outdated deployment jobs | Blocks an older deployment job once a newer deployment job has started | Does not itself serialize concurrently running jobs |
| `resource_group` | Holds a lock so only one job uses a deployment resource at a time | By default does not guarantee newer jobs run before older jobs |
| Resource group process mode | Selects the order jobs are dequeued | `newest_first` and `newest_ready_first` require idempotent jobs |
| `workflow:auto_cancel:on_new_commit` | Cancels old pipelines when a new pipeline starts on the same ref | Cancels only jobs/pipelines still eligible for cancellation |
| `interruptible` | Marks whether a job may be cancelled when its pipeline becomes redundant | Active deployments should usually not be cancelled mid-flight |
| Freshness check in deploy script/platform | Verifies whether the version is allowed to update the environment | Requires implementing logic in the target system or deploy script |

These mechanisms can be combined as follows:

- Use `interruptible: true` for builds and tests that can safely re-run.
- Use `interruptible: false` for deployments to avoid cancelling while mutating an environment.
- Use `resource_group` to serialize deployments to the same environment.
- Enable Prevent outdated deployment jobs so older jobs cannot run after newer ones.
- Choose `newest_ready_first` if you want to prioritize the newest ready deploy job.
- Use immutable artifacts/images and check versions in the deployment system for defense in depth.

## 3. Enabling Prevent Outdated Deployment Jobs

This is the most direct mechanism to stop an older deployment job from overwriting a newer deployment. Once a newer deployment job has started, GitLab can refuse to run an older deployment job.

Enable the setting in the project:

1. Open the project in GitLab.
2. Go to **Settings → CI/CD**.
3. Expand **General pipelines**.
4. Enable **Prevent outdated deployment jobs**.
5. Check **Allow job retries for rollback deployments** according to your project's rollback policy.
6. Click **Save changes**.

When an older deployment job is blocked, GitLab marks it as `failed outdated deployment job`. On the job page, a message similar to this may appear:

```text
The deployment job is older than the latest deployment, and therefore failed.
```

If the old job is a manual deployment, the **Run** button may be disabled with a notice that the job is outdated and cannot run.

### How Does GitLab Determine Job Age?

An important detail: deployment job age is determined by **when the job starts**, not merely by commit SHA or commit order.

This can cause surprises with manual deployments:

- Pipeline A is created from an older commit.
- Pipeline B is created later from a newer commit.
- Both have manual deployment jobs.
- A user clicks Run on Pipeline A's job after Pipeline B was created.
- Job A may become the newer deployment job by start time; Job B may then be marked outdated even though commit B is newer.

Therefore, do not use old manual jobs as a casual way to re-release versions. When a rollback is needed, create an explicit new pipeline on the previous stable commit following the rollback process. Operators should inspect the commit, artifact, and deployment history before clicking Run.

### Where This Feature Does Not Replace Resource Groups

Prevent outdated deployment jobs protects deployment ordering and recency, but it is not an exclusive lock on the target system. If two deployment jobs start nearly simultaneously, they can still collide without a serialization mechanism.

Combine it with `resource_group` so two deployment scripts never write to production at the same time.

## 4. Using `resource_group` to Serialize Deployments

By default, GitLab allows pipelines to run concurrently. If two pipelines deploy to production simultaneously, two scripts can modify infrastructure or the application at once. `resource_group` creates a resource lock so jobs sharing that lock wait for each other.

Example:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh
  environment:
    name: production
  resource_group: production
```

Every job using `resource_group: production` in the project shares the same resource group. While one job holds the lock, other jobs wait in the **Waiting for resource** state until the lock is released.

This helps:

- Prevent two deployment jobs from running in parallel against the same environment.
- Allow builds and tests to keep running concurrently.
- Reduce the risk of two scripts modifying the same deployment target.
- Separate locks cleanly per environment, such as `staging`, `production`, or `production-eu`.

### `resource_group` Does Not Automatically Guarantee the Latest Version

The default process mode is `unordered`. GitLab picks ready jobs in no guaranteed order. For example:

1. Pipeline A has an old deploy job.
2. Pipeline B has a new deploy job.
3. Both wait on the `production` lock.
4. B may be picked before A.
5. After B finishes, A can still be picked if nothing prevents old deployments.

Thus, `resource_group` guarantees non-concurrent deployments; it does not itself eliminate outdated deployments. To ensure the final version is the desired one, combine it with Prevent outdated deployment jobs and choose an appropriate process mode.

## 5. Choosing a Resource Group Process Mode

GitLab supports four process modes for resource groups:

| Process Mode | How Jobs Are Picked | When Appropriate |
|---|---|---|
| `unordered` | Runs any ready job; no ordering guarantee | Order does not matter |
| `oldest_first` | Prioritizes smaller pipeline IDs first | Need sequential processing in pipeline order |
| `newest_first` | Prioritizes larger pipeline IDs first | Want to prioritize newer pipelines; jobs must be idempotent |
| `newest_ready_first` | Prioritizes the newest job among those waiting for the resource | Want to prioritize the newest ready release without waiting on newer pipelines still building; jobs must be idempotent |

`newest_first` picks by descending pipeline ID across the queue; `newest_ready_first` also prefers higher pipeline IDs, but considers only jobs that are ready and waiting for the resource. Both modes work well when deployment jobs can be repeated without unintended side effects. An idempotent job means running the same version multiple times leaves the system in the same target state.

For example, deploying an image tagged by commit SHA or applying declarative desired-state manifests is easier to make idempotent than scripts performing additive operations like inserting rows, incrementing counters, or running non-repeatable migrations.

### Changing Process Mode via API

Process mode is updated via the Resource Groups API rather than declared directly in `.gitlab-ci.yml`.

Example setting `newest_ready_first` for the `production` resource group:

```bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data "process_mode=newest_ready_first" \
  --url "https://gitlab.example.com/api/v4/projects/PROJECT_ID/resource_groups/production"
```

Valid values are:

- `unordered`
- `oldest_first`
- `newest_first`
- `newest_ready_first`

In the example, `PROJECT_ID` is the project ID or URL-encoded path accepted by the API. The token must have permission to update resource groups and be supplied via a secure environment variable.

### Which Mode Should You Choose?

- If the system must deploy every version in order, use `oldest_first`.
- If only the latest state needs to be deployed and deployments are idempotent, consider `newest_ready_first`.
- If you want the newest job across the whole queue, `newest_first` can work, but assess delays from newer pipelines and ensure idempotence.
- If order does not matter, keep `unordered` and enable Prevent outdated deployment jobs to drop stale jobs.

In continuous deployment, `newest_ready_first` is often a good fit when pipeline build/test durations vary. It prioritizes the newest ready job without letting a newer pipeline still in build block an already-qualified deployment.

## 6. Cancelling Redundant Pipelines with `workflow:auto_cancel`

When a new commit lands on the same branch, older pipelines may no longer need to finish. GitLab supports Auto-cancel redundant pipelines, configurable in `.gitlab-ci.yml`:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - test
  - package
  - deploy

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh
  interruptible: true

build_image:
  stage: package
  script:
    - ./scripts/build-and-push.sh "$CI_COMMIT_SHA"
  interruptible: true

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh "$CI_COMMIT_SHA"
  environment:
    name: production
  resource_group: production
  interruptible: false
```

Modes of `workflow:auto_cancel:on_new_commit`:

| Value | Behavior |
|---|---|
| `conservative` | Cancels the pipeline only if no `interruptible: false` job has started; this is the default behavior |
| `interruptible` | Cancels only jobs with `interruptible: true` |
| `none` | Does not automatically cancel jobs on new commits |

With `on_new_commit: interruptible`, builds and tests in an older pipeline can be cancelled when a new pipeline arrives, while a deployment declared `interruptible: false` finishes if it has already started.

Do not set `interruptible: true` on a deployment job that is mutating an environment. Cancelling a job mid-update can leave the system in an inconsistent partial state. Design deploy scripts with proper checks, retries, and recovery; mark a job interruptible only when stopping at any moment is safe.

### Auto-Cancel Does Not Replace Outdated Deployment Protection

An old pipeline may have already passed all interruptible jobs, or its deployment job may have started and cannot be cancelled. In that case, auto-cancel cannot guarantee removing the old job. Prevent outdated deployment jobs and resource groups remain necessary to protect the deploy step.

Also, `interruptible` takes effect only when auto-cancel is enabled. Re-running the same commit is not the same as a pipeline superseded by a new commit; this keyword does not automatically cancel jobs simply because a user created a new pipeline for the same SHA.

## 7. Combining Mechanisms in One Pipeline

A production deployment pipeline can be structured as follows:

1. When a new pipeline arrives, cancel older builds/tests that can safely be stopped.
2. Build creates an artifact or container image tied to the commit SHA.
3. The deployment job uses only the artifact/image from its own pipeline.
4. The deploy job cannot be cancelled mid-execution.
5. `resource_group` holds the production lock throughout deployment.
6. Prevent outdated deployment jobs blocks old jobs once a newer deployment has started.
7. Process mode prioritizes the newest ready job if deployments are idempotent.

Example:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - test
  - package
  - deploy

unit_tests:
  stage: test
  image: alpine:3.21
  script:
    - ./scripts/test.sh
  interruptible: true

build_image:
  stage: package
  image: docker:27.5.1-cli
  script:
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
  interruptible: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - build_image
  resource_group: production
  interruptible: false
  environment:
    name: production
    url: https://app.example.com
  script:
    - ./scripts/deploy-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
```

This example illustrates the structure. Runners need appropriate tools and credentials to build/push images; the deploy job needs access to the built commit's artifact/image.

Crucially, deployments do not use a movable tag like `latest` as the sole identifier. If Pipeline A and Pipeline B both push `latest`, A's deploy job could pull B's image or vice versa depending on timing. Use unique tags per commit SHA and never reuse them; if the registry supports it, enable immutable tags or deploy by image digest so content cannot be replaced.

Remember to enable **Prevent outdated deployment jobs** under Settings → CI/CD → General pipelines. Having `resource_group` and `workflow:auto_cancel` in YAML does not automatically enable that project setting.

## 8. Checking Freshness Directly in the Deployment System

GitLab's mechanisms protect the job queue and deployment history. For critical production systems, add a check on the deployment platform side to prevent an old client from overwriting newer state.

One design stores the currently deployed version alongside a monotonic release order, such as a deployment sequence or verified commit ancestry. The deploy script validates the intended version before mutating state:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: deploy-image.sh IMAGE_REF" >&2
  exit 2
fi

TARGET_ENV="production"
IMAGE_REF="$1"
RELEASE_SHA="$CI_COMMIT_SHA"

CURRENT_SHA="$(./ops/get-deployed-sha "$TARGET_ENV")"

if ./ops/is-stale-release "$RELEASE_SHA" "$CURRENT_SHA"; then
  echo "Refusing stale deployment: $RELEASE_SHA"
  exit 1
fi

./ops/deploy-immutable-image "$TARGET_ENV" "$IMAGE_REF"
./ops/record-deployed-sha "$TARGET_ENV" "$RELEASE_SHA"
```

This is an illustrative example; the `ops/*` commands represent a hypothetical deployment platform interface. A real implementation must:

- Define how valid version comparisons work: commit ancestry, release sequence, or revision from a release system.
- Read and update state using atomic/compare-and-swap operations so two jobs cannot pass the check concurrently.
- Record the exact deployed image digest or artifact ID.
- Allow intentional rollbacks via a dedicated permission or workflow rather than arbitrarily bypassing freshness checks.
- Log the rejection reason so operators can distinguish a stale deployment from a normal deploy error.

Never compare SHA strings lexicographically; SHAs do not represent chronological order. If using commit ancestry, handle merge commits and release branches according to repository conventions. If multiple branches deploy to the same environment, use a shared release sequence or lock at the target system.

## 9. Rolling Back Properly When a New Deployment Fails

Prevent outdated deployment jobs can block old deployments, yet rollback remains a legitimate need. When a new version causes errors, the team may need to return production to a previous stable commit.

Do not handle rollbacks by arbitrarily re-running an old job. Instead, create a new pipeline on the stable commit you want to revert to:

1. Identify the currently running deployment and its commit/image digest.
2. Select a previously tested stable commit.
3. Trigger a new pipeline on that commit.
4. Run tests and any required artifact generation steps.
5. Run the rollback deployment job to production following the approval process.
6. Check health checks and confirm deployment history records a new deployment pointing to the old commit.
7. Document the rollback reason and link the incident/change record.

GitLab records a rollback as a new deployment with its own job ID pointing to the reverted commit. The job script must perform the deploy action; GitLab does not automatically recreate all artifacts from earlier jobs. If the pipeline has steps generating plans, packages, or migration artifacts, re-run the necessary steps before deploying.

Under Settings → CI/CD → General pipelines there is an option **Allow job retries for rollback deployments**. This option is enabled by default to permit retrying jobs for rollback purposes. For sensitive projects, you can disable it to restrict rollback job retries. Regardless of that setting, an intentional rollback process should create a new pipeline from the prior commit rather than relying on retrying an old job.

### Do Not Confuse Retry with Rollback

| Action | Purpose | When to Use |
|---|---|---|
| Retry job | Re-run the same job in the same pipeline | Transient failures, runner/network glitches where re-running is safe |
| Redeploy | Deploy the selected version again to the environment | Re-applying the same release after fixing infrastructure |
| Rollback | Create a new deployment pointing to a previous stable version | New version has bugs and reverting to an older release is needed |
| New pipeline on previous commit | Start a fresh release workflow from a prior source revision | Clean way to test, produce artifacts, and roll back with clear history |

If the rollback requires compatible data or database schemas, have a separate migration plan. Not every database change can be reversed merely by redeploying an old image.

## 10. Monitoring Deployment History and Verifying Versions

GitLab stores deployment history for each environment. After every deployment, operators should verify:

- Which commit SHA the environment is running.
- Which image digest or artifact ID was used.
- Which pipeline the deployment job belongs to.
- Start and completion times.
- Deployment status.
- Whether any deployment was marked `failed outdated deployment job`.
- Whether any rollback or redeploy occurred recently.

You can view this under **Operate → Environments → production**. The environment page shows the current deployment and release history. For automated monitoring, use the Deployments API to query deployments by environment, status, and timestamp.

Example querying recent successful production deployments:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --url "https://gitlab.example.com/api/v4/projects/PROJECT_ID/deployments?environment=production&status=success&order_by=finished_at&sort=desc"
```

The API returns deployment records; monitoring tools can match the SHA/deployment ID against the application's release metadata. Never hardcode real tokens in scripts or print them to logs.

## 11. Common Errors and Handling

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Old version overwrites new version | Prevent outdated deployment jobs not enabled or deploys not serialized | Check project settings and `resource_group` |
| Old job fails immediately with outdated label | GitLab blocked the stale deployment job | Verify the latest deployment and decide whether rollback is needed |
| Deploy job waits in `Waiting for resource` | Another job holds the resource group | Inspect the job holding the lock and upcoming jobs |
| Newer job is not picked first | Process mode is `unordered` or `oldest_first` | Check process mode via the Resource Groups API |
| Old pipeline still runs builds/tests | Auto-cancel not enabled or job is not interruptible | Check project settings, `workflow:auto_cancel`, and job `interruptible` |
| Deployment cancelled mid-flight | Deploy job marked interruptible or cancelled manually | Set `interruptible: false`; check recovery mechanisms |
| Newer commit's job marked outdated | Older manual deployment job was started after the newer job | Check job start times, not just commit SHA |
| Rollback button hidden or disabled | Prevent outdated deployment jobs blocks old rollbacks | Use a new pipeline on the prior stable commit and check rollback retry option |
| Pipeline deploys the wrong image | Used movable tag like `latest` instead of commit SHA/digest | Check image references in jobs and the registry |
| Child pipeline holds lock causing deadlock | Parent/child pipelines both need the resource group while parent holds lock waiting on child | Put `resource_group` on the parent's trigger job and configure downstream wait strategy appropriately |
| Multiple projects deploy to one target | Per-project resource group locks do not create a cross-project lock | Use a coordinating deployment project or lock at the target system |

When a job is in `Waiting for resource`, it is not always an error. If the resource is held by a `running` or `pending` job, the queue is working normally. With `oldest_first` or `newest_first`, a job may remain in `created` state because an earlier job in the pipeline has not completed yet. Check the job holding the resource, queued jobs, and upstream stages before cancelling manually.

With parent-child pipelines, avoid having a parent hold a `resource_group` while waiting on a child pipeline that also requires the same lock. Place the lock on the parent's trigger job and let the downstream pipeline complete before releasing the lock.

## 12. Practice Exercise: Simulating Two Pipelines Competing to Deploy

Perform this in a test project and a staging environment. Do not simulate this by intentionally deploying an old image to production.

**Step 1 — Create two versions.**

Create commit A and commit B on a test branch. Each commit writes a distinct version marker so you can identify which version was deployed.

**Step 2 — Create build jobs with different durations.**

Configure Pipeline A to build slower than Pipeline B. Push the two commits close together so both pipelines run concurrently.

**Step 3 — Observe without protections enabled.**

Use the staging environment and a mock deploy script. Observe the completion order of build/deploy; note the case where the newer pipeline deploys first and the older pipeline finishes afterward.

**Step 4 — Enable Prevent outdated deployment jobs.**

Go to Settings → CI/CD → General pipelines and enable Prevent outdated deployment jobs. Re-run the race scenario. Confirm the older job can be marked `failed outdated deployment job`.

**Step 5 — Add `resource_group`.**

Add `resource_group: staging` to the deployment job. Re-run two pipelines and observe the second job waiting for the resource. Confirm the two deployments do not run concurrently.

**Step 6 — Try process modes.**

Use the Resource Groups API to test `oldest_first`, `newest_first`, and `newest_ready_first`. Observe job ordering in the queue. Test newest modes only with an idempotent deploy script.

**Step 7 — Try auto-cancel.**

Enable `workflow:auto_cancel:on_new_commit: interruptible`. Mark builds/tests `interruptible: true` and deploy `interruptible: false`. Push a new commit while an old build is running and observe which jobs get cancelled.

**Step 8 — Verify immutable artifacts.**

Update the deploy script to use image tags by `$CI_COMMIT_SHA`. Confirm Pipeline A can deploy only image A and Pipeline B can deploy only image B.

**Step 9 — Practice an intentional rollback.**

Create a new pipeline from commit A after B has deployed successfully. Run the rollback workflow on staging and verify deployment history records a new deployment pointing to commit A.

**Step 10 — Document the policy.**

Propose settings for project options, resource group process mode, auto-cancel, interruptible, and rollback. Explain why each mechanism is needed and when to disable it.

Upon completion, learners should be able to explain:

1. Why can an older pipeline finish after a newer pipeline even though the older commit was pushed first?
2. How does Prevent outdated deployment jobs differ from `resource_group`?
3. Why does `resource_group` with `unordered` not guarantee the latest version deploys last?
4. How do `newest_first` and `newest_ready_first` differ in picking jobs?
5. Why should deployment jobs usually have `interruptible: false`?
6. What factor does Prevent outdated deployment jobs use to determine job age?
7. Why should a rollback be a new pipeline on a previous stable commit?
8. Why is an image tag based on commit SHA safer than the `latest` tag?
9. When is an additional freshness check needed in the deployment system?
10. Why do multiple projects deploying to a shared target need an additional coordination mechanism?

## 13. Design Principles

Let builds and tests run in parallel, but serialize operations that mutate an environment. Enable Prevent outdated deployment jobs on projects using continuous deployment; attach the same `resource_group` to every job that can update the same target; select a process mode matching release policy and ensure deployments are idempotent if prioritizing newer versions.

Use auto-cancel to save runner capacity on older work that can safely be stopped. Keep deployment jobs non-interruptible while mutating an environment. Use immutable artifacts/images by commit SHA or digest, check versions before updating state, and maintain deployment history.

Treat rollbacks as intentional new releases. Create a new pipeline from a previous stable commit, regenerate required artifacts, deploy, and verify state. Do not use arbitrary retries to bypass version protections.

## 14. Conclusion

An older pipeline can overwrite a newer version if deploy jobs run concurrently or are dequeued in an unsuitable order. GitLab helps control this with Prevent outdated deployment jobs, `resource_group`, process modes, and auto-cancel redundant pipelines.

These mechanisms complement one another: resource groups prevent concurrent deploys, process modes select job ordering, outdated deployment protection blocks stale jobs, and auto-cancel stops redundant work that is safe to cancel. Using immutable artifacts and target-side freshness checks ensures the right version is released. When a rollback is needed, creating a new pipeline on a previous stable commit keeps rollback history clear and auditable.

## References

- [GitLab Docs: Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: Customize pipeline configuration](https://docs.gitlab.com/ci/pipelines/settings/)
- [GitLab Docs: CI/CD YAML syntax reference — workflow:auto_cancel and interruptible](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Deployments and rollback](https://docs.gitlab.com/ci/environments/deployments/)
- [GitLab Docs: Resource Groups API](https://docs.gitlab.com/api/resource_groups/)
- [GitLab Docs: Projects API](https://docs.gitlab.com/api/projects/)
