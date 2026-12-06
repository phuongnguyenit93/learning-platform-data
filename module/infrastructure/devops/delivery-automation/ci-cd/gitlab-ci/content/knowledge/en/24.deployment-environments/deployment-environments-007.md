# Preventing multiple pipelines from competing to deploy to the same environment

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. A project can have multiple pipelines running concurrently: developers push multiple commits, several merge requests are merged close together, or scheduled pipelines trigger deployments at the same time. If these jobs simultaneously update an environment such as staging or production, they can overwrite each other's state.

For example, the pipeline for commit A starts deploying to production but takes a long time. The pipeline for commit B is created later and deploys faster. If A finishes after B, the older version A can overwrite the newer version B. Concurrent deployments can also conflict while running migrations, updating services, changing configurations, or cleaning up resources.

This lesson explains how GitLab resource groups lock an environment during a deployment job, how to choose queue processing order, and how to prevent an older pipeline from deploying after a newer version has been released. After this lesson, learners can:

- Identify race conditions when multiple pipelines deploy to the same environment.
- Use `resource_group` to allow only one deployment job to run at a time.
- Choose resource group keys aligned with the actual environment or resource.
- Distinguish resource locking from `environment` tracking and job dependencies.
- Choose a process mode suited to deployment ordering requirements.
- Prevent older pipelines from deploying after a newer version has already been released.
- Hold the lock throughout downstream operations when using trigger jobs.
- Handle canceled deployment jobs, manual gates, and failures while holding a lock.

## 1. The problem when multiple pipelines deploy simultaneously

An environment is a shared resource. For example, `production` has one application cluster, one database, and one set of configurations. Multiple pipelines may simultaneously want to update these resources.

Without a coordination mechanism, several issues can occur:

- Two application versions are deployed overlapping each other.
- Migrations from a new version run while an older version is still updating the schema.
- A rollback job from an older pipeline overwrites a newer version.
- Two jobs modify the same ingress, service, config map, or environment variables concurrently.
- A review environment's deploy job and stop job run at the same time.
- A nightly deploy pipeline runs concurrently with a manual release pipeline.

This is a race condition: the final outcome depends on the order and timing in which competing operations finish. Pipeline creation order is not necessarily deployment completion order.

Example of a race:

```mermaid
sequenceDiagram
    participant A as Pipeline A (older commit)
    participant B as Pipeline B (newer commit)
    participant P as Production
    A->>P: Start deploy A
    B->>P: Start deploy B
    B-->>P: Finish deploy B
    A-->>P: Finish deploy A
    Note over P: Production ends up running older version A
```

An individual green pipeline does not guarantee the environment has the desired version if deployments can overlap.

## 2. Resource groups as mutually exclusive locks

GitLab provides `resource_group` to serialize jobs that use the same resource. Jobs sharing the same resource group key within the same project do not run concurrently. If one job holds the lock, other jobs using the same key must wait until the lock is released.

Example:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  script:
    - ./ci/deploy.sh production
```

When two pipelines create `deploy_production` at the same time, only one job can run at a time for the `production` resource group. The other job is queued and runs only after the previous job completes or releases the lock.

`resource_group` is a job-level locking mechanism. It does not lock the entire pipeline and does not automatically stop other pipelines. Jobs that do not declare the same resource group can still run in parallel.

## 3. Distinguishing resource_group from environment

`environment` and `resource_group` solve two different problems:

| Configuration | Purpose | Effect |
| --- | --- | --- |
| `environment` | Records which environment the job deploys to or stops. | GitLab tracks deployment history, URL, status, and stop actions. |
| `resource_group` | Coordinates concurrent access to a shared resource. | Only one job with the same key runs at a time in the project. |
| `needs` | Declares dependency relationships between jobs. | Determines when a job becomes eligible to start and whether it downloads artifacts. |
| `when: manual` | Requires a user to trigger the job. | Controls when a job starts, not whether the environment is locked. |

Declaring `environment: name: production` does not prevent two pipelines from deploying to production simultaneously. If mutual exclusion is needed, add `resource_group`.

Conversely, a resource group does not automatically create deployment records or show environment history. For actual deployment jobs, it is common to declare both:

```yaml
deploy_staging:
  stage: deploy
  resource_group: staging
  environment:
    name: staging
  script:
    - ./ci/deploy.sh staging
```

## 4. Choosing the right resource group key scope

A resource group key represents a resource that must not be updated concurrently. Choose keys based on actual resources, not just job names.

Example of static keys:

```yaml
deploy_staging:
  resource_group: staging
  script:
    - ./ci/deploy.sh staging

deploy_production:
  resource_group: production
  script:
    - ./ci/deploy.sh production
```

These two jobs can run in parallel because staging and production are two separate resources. If both used `resource_group: deployment`, they would block each other even though they deploy to different environments.

For multiple review environments, dynamic names can be used:

```yaml
deploy_review:
  stage: deploy
  environment:
    name: review/$CI_MERGE_REQUEST_IID
  resource_group: "review-$CI_MERGE_REQUEST_IID"
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
```

Each MR has its own resource group, so independent review apps can deploy in parallel. If all review apps share a single database or shared cluster namespace, locking only by MR IID may not be enough; lock by the shared resource or isolate resources per MR.

GitLab environment variables can be used to construct keys per environment:

```yaml
deploy_environment:
  stage: deploy
  environment:
    name: "$DEPLOY_ENV"
  resource_group: "deploy-$DEPLOY_ENV"
  script:
    - ./ci/deploy.sh "$DEPLOY_ENV"
```

The `DEPLOY_ENV` variable must be resolved before the job runs and should have controlled values. Do not use untrusted input to construct arbitrary resource keys or environment names without validation.

## 5. Scope of a resource group

Resource groups are managed within the scope of a single GitLab project. Jobs in the same project using the same key share the lock. Two different projects using the same `production` string do not automatically lock each other.

This matters when multiple repositories deploy to the same Kubernetes cluster or cloud account:

- If all deployments are orchestrated within a central project, that project's resource group can serialize jobs passing through the central project.
- If each project deploys directly to the same environment, identically named resource groups in separate projects do not protect the shared resource.
- Across multiple projects, use a shared deployment project, an external locking system, or an orchestration mechanism on the deployment platform.

A resource group is not a distributed lock shared across the entire GitLab instance. Design lock ownership so every deployment path to the same resource passes through a single coordinator.

## 6. Default queue ordering

When multiple jobs wait for a resource group, GitLab uses a process mode to pick the next job. The default process mode is `unordered`, meaning no order is guaranteed among waiting jobs.

Available modes:

| Process mode | How jobs are selected | When suitable |
| --- | --- | --- |
| `unordered` | No guaranteed ordering. | Independent jobs without release ordering requirements. |
| `oldest_first` | Prioritizes jobs from older pipelines first. | When deployments must happen in pipeline creation order. |
| `newest_first` | Prioritizes jobs from newer pipelines first. | When wanting to process the newest build first; requires handling older jobs still in the queue. |
| `newest_ready_first` | Prioritizes the newest job among those ready to run. | When wanting to prioritize newer builds while respecting pipeline dependencies. |

Process mode only controls the order in which jobs are pulled from the resource group queue. It does not replace `needs`, `rules`, release validity checks, or pipeline cancellation policies.

## 7. Choosing oldest_first when release ordering is required

`oldest_first` processes jobs in oldest-to-newest pipeline order. If pipelines are created in commit order, this ensures sequential deployment and prevents an older version from finishing after a newer version has already been deployed.

Example:

```text
Pipeline 120: deploy commit A (older)
Pipeline 121: deploy commit B (newer)
Pipeline 122: deploy commit C (newest)

Execution order with oldest_first:
120 -> 121 -> 122
```

This mode is suitable when every release must be deployed in order, such as when each version runs sequential migrations or when release policies prohibit skipping intermediate versions.

The downside is that a slow or blocked older pipeline can force newer deployments to wait for a long time. Account for required manual jobs, dependencies, and abandoned pipelines in the queue. Avoid `oldest_first` if the system only needs the final state to be the newest version and older deployments can be safely skipped.

## 8. Choosing newest_first or newest_ready_first

`newest_first` prioritizes jobs from newer pipelines. `newest_ready_first` also prioritizes newer pipelines, but considers only jobs that are already ready to run, avoiding having a newer job blocked by unfinished dependencies hold up other ready jobs.

Example:

```text
Pipeline 120: deploy commit A (older)
Pipeline 121: deploy commit B
Pipeline 122: deploy commit C (newest)

Priority order with newest_first:
122 -> 121 -> 120
```

Pay close attention to this point: `newest_first` and `newest_ready_first` only change processing order; they do not automatically delete older jobs. If all jobs still execute, an older job can run after the newer job and overwrite the release that just went out.

Therefore, if the goal is "deploy only the newest version", combine the queue mode with a stale deployment check. Older jobs should verify that their commit or release is still eligible for deployment before modifying the environment. If already outdated, the job can exit without performing the deploy.

Jobs running under `newest_first` must be designed to be idempotent: re-running the same release should not produce invalid state or duplicate resources. However, idempotency alone does not stop an older release from overwriting a newer release; a stale check is still necessary when skipping older versions is required.

## 9. Configuring process mode via API

`resource_group` is declared in `.gitlab-ci.yml`, whereas process mode is configured on the resource group via the GitLab API.

Example setting `production` to `oldest_first`:

```bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --data "process_mode=oldest_first" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production"
```

Valid values include:

```text
unordered
oldest_first
newest_first
newest_ready_first
```

To change the mode, the resource group must already exist. You can create it by running a first job declaring the corresponding key, then update the process mode via the API. The token must have appropriate permissions; do not commit tokens to the repository or print them to logs.

Document the chosen process mode in operational docs or infrastructure configuration. Someone reading `.gitlab-ci.yml` cannot tell the current mode simply by looking at the `resource_group` key.

## 10. Preventing older pipelines from deploying after newer ones

Resource groups ensure no two jobs with the same key run concurrently, but do not automatically determine which version is still valid. To prevent stale deployments, check the current commit before deploying.

Example job calling a verification script:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  interruptible: false
  script:
    - ./ci/assert-release-is-current.sh "$CI_COMMIT_SHA" "$CI_COMMIT_REF_NAME"
    - ./ci/deploy.sh production
```

`assert-release-is-current.sh` is a project-managed script. It can query the GitLab API or a release system to compare the job's commit against the commit/release permitted for deployment. If the job is outdated, the script should stop before changing the environment and log a clear reason.

A conceptual check:

```bash
candidate_sha="$1"
branch_name="$2"
current_sha="$(./ci/get-current-branch-sha.sh "$branch_name")"

if [ "$candidate_sha" != "$current_sha" ]; then
  echo "Skip stale deployment: $candidate_sha is no longer current"
  exit 0
fi
```

The example above assumes `get-current-branch-sha.sh` is implemented safely and returns the current SHA from a trusted source. If you need to ensure a release has been approved, check a release manifest or deployment authorization rather than comparing only the branch HEAD.

The job exits cleanly without deploying when outdated. If you need it clearly displayed as skipped, design a dedicated check job and control the deploy job with appropriate `rules`/`needs`; do not assume `exit 0` automatically produces a skipped status.

## 11. Canceling older pipelines and interruptible

GitLab can automatically cancel redundant pipelines when new commits arrive, depending on project settings and `workflow:auto_cancel`. This feature can shrink deployment queues, but you must distinguish jobs that have not started from jobs currently modifying an environment.

Principles:

- Test or build jobs can suit `interruptible: true` if they can be stopped safely.
- Jobs actively deploying to production should generally keep `interruptible: false` to avoid being aborted mid-way.
- If a deploy job is canceled while updating multiple resources, the environment may be left in a partial state.
- Resource groups are still required to prevent two deployments from running concurrently; auto-cancel does not replace locking.
- Waiting older deploy jobs can be canceled once confirmed no longer needed, while preserving an audit trail and avoiding accidentally canceling an approved release.

If the deployment system supports transactions or controlled rollouts, use those mechanisms to handle rollbacks and recovery when a job is interrupted. Do not treat GitLab canceling a job as an automatic application rollback.

## 12. Holding the lock throughout downstream deployments

If a deployment job merely invokes a child pipeline or multi-project pipeline and finishes immediately, the trigger job's resource group can be released before the downstream deployment completes. Another pipeline could then start deploying while the child pipeline is still updating the environment.

Example of a trigger job holding the lock until the child pipeline finishes:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  trigger:
    include:
      - local: '/ci/deploy-production.yml'
    strategy: mirror
```

`strategy: mirror` causes the trigger job to wait for and mirror the child pipeline's status. The trigger job's resource group is therefore held for the duration of the downstream pipeline run.

Avoid declaring the same `production` resource group on both a lock-holding trigger job and a deploy job inside the child pipeline. If both require the lock, the child job can get stuck waiting on the lock held by the parent trigger job, causing a deadlock. Pick a single layer of lock ownership:

- The parent trigger job holds the lock for the entire time the child pipeline performs the deployment; child jobs do not reuse the same key.
- Or the trigger job does not hold the lock and the child deploy job owns the lock; in that case, all deployment paths must pass through the child project/pipeline using the same coordination mechanism.

With multi-project pipelines, a resource group in the calling project and an identically named resource group in the target project are two separate locks. If multiple projects deploy to the same environment, use a shared orchestration project or an external distributed lock.

## 13. Locking both deploy and stop for the same environment

Review environments typically have a job to create the environment and a job to stop it. If deploy and stop run concurrently, the stop job can delete resources that were just deployed, or the deploy job can recreate resources while stop is cleaning up.

Use the same resource group key for operations that modify the same environment:

```yaml
deploy_review:
  stage: deploy
  resource_group: "review-$CI_MERGE_REQUEST_IID"
  environment:
    name: "review/$CI_MERGE_REQUEST_IID"
    on_stop: stop_review
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"

stop_review:
  stage: cleanup
  resource_group: "review-$CI_MERGE_REQUEST_IID"
  environment:
    name: "review/$CI_MERGE_REQUEST_IID"
    action: stop
  when: manual
  allow_failure: true
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
```

Because both jobs use the same key, they do not run concurrently. If the stop job is a mandatory step in the MR close workflow, configure manual/automatic behavior accordingly; the example above leaves stop as an optional manual action.

## 14. Staging and production pipeline example

The following pipeline allows staging and production to deploy independently, while each environment accepts only one deployment at a time:

```yaml
stages:
  - package
  - deploy

package_app:
  stage: package
  script:
    - ./ci/package.sh
  artifacts:
    paths:
      - dist/app.tar.gz
    expire_in: 14 days

deploy_staging:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
  resource_group: staging
  environment:
    name: staging
  interruptible: false
  script:
    - ./ci/deploy.sh staging dist/app.tar.gz

deploy_production:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
  resource_group: production
  environment:
    name: production
  interruptible: false
  when: manual
  allow_failure: false
  script:
    - ./ci/assert-release-is-current.sh "$CI_COMMIT_SHA" "$CI_COMMIT_REF_NAME"
    - ./ci/deploy.sh production dist/app.tar.gz
```

In the example:

- `package_app` produces a shared artifact for the environments.
- `deploy_staging` and `deploy_production` download the exact same build output.
- `resource_group: staging` serializes staging deployments.
- `resource_group: production` serializes production deployments.
- The two environments can deploy concurrently because they use different locks.
- Production is a mandatory manual gate and the job is not marked interruptible.
- The stale check script verifies the release before changing production.

In real projects, configure each resource group's process mode via the API and define release policies. If you simply want releases in pipeline order, `oldest_first` may fit. If you want to prioritize newer versions, choose `newest_ready_first` combined with a stale check so older jobs do not deploy after newer versions.

## 15. Monitoring resource group queues and status

When a deployment job is pending, the cause may be that no runner slot is available or that the resource group is held by another job. Distinguish the two waiting states:

- Runner queue: the job has not been picked up by a runner yet.
- Resource group queue: the job is eligible but waiting for the resource lock.

You can check:

- Which running job currently holds the resource group.
- Which other jobs are waiting on the same key.
- The resource group's process mode.
- The pipeline ID, commit SHA, and creation time of each job.
- The environment's deployment history.
- Job logs of the latest deployment and rollout results.

The predefined variable `CI_JOB_RESOURCE_GROUP` can help scripts or logs record the resource group key the job is using. Do not write secrets or sensitive data when adding diagnostic logs.

If a job waits too long, determine whether an older pipeline is blocked by a manual job, dependency, or lack of runner capacity. Do not delete the resource group or bulk-cancel jobs before understanding the impact on active releases.

## 16. Common issues and troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Two pipelines deploy to production together | Jobs do not declare the same `resource_group`. | Use a single shared key for all jobs updating production in the project. |
| Staging and production block each other | Same resource group used for two independent environments. | Separate keys per environment. |
| Older version overwrites newer version | Queue mode allows older job to run later or lacks a stale check. | Choose an appropriate process mode and skip outdated jobs. |
| Job pending even with free runner slots | Resource group is currently held by another job. | Check the job holding the lock and the queue for that key. |
| Downstream job runs concurrently with another pipeline | Trigger job does not wait for downstream or releases the lock too early. | Use `strategy: mirror` to hold the lock while the child runs. |
| Child pipeline deadlocks | Parent trigger and child deploy both require the same resource group. | Have only one layer own the lock or adjust orchestration design. |
| Review app deploy and stop conflict | Both jobs use different keys or one job lacks a lock. | Share the same key per review environment. |
| Identical resource group names across two projects do not lock each other | Resource groups are project-scoped. | Use a shared orchestration project or an external distributed lock. |
| Deploy job is canceled mid-way | Job is marked interruptible or pipeline auto-canceled. | Keep environment-updating steps non-interruptible and design recovery. |
| Queue keeps growing | Many pipelines, forgotten manual jobs, or slow deployments. | Check process mode, stale jobs, runners, and approval workflows. |

## 17. Principles for preventing competing deployments

- Identify actual shared resources: environments, clusters, namespaces, databases, or release slots.
- Use `resource_group` to serialize all jobs that can modify the same resource.
- Choose separate keys for staging, production, and each independent review environment.
- Remember that resource groups are shared only within the same project; multiple projects need a shared orchestrator or external lock.
- Choose `oldest_first` if releases must occur sequentially; choose `newest_ready_first` or `newest_first` when prioritizing newer builds alongside a stale check.
- Do not assume queue modes automatically eliminate older pipelines.
- Design idempotent deployments and verify that the release is still valid before updating the environment.
- Keep critical deployment jobs non-interruptible; have rollback/recovery procedures.
- Use `strategy: mirror` if a trigger job must hold the resource lock until downstream deployment completes.
- Avoid having parent and child wait on the same resource group and cause a deadlock.
- Share the same resource group between deploy and stop if both modify the same environment.
- Monitor queues, lock-holding jobs, and deployment history.

Resource groups allow pipelines to share an environment in a controlled order. When combining properly scoped locks, suitable process modes, stale version checks, and safe cancellation procedures, teams can prevent overlapping deployments and keep environments in a consistent state.

## References

- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: CI/CD YAML syntax — `resource_group`](https://docs.gitlab.com/ci/yaml/#resource_group)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: Pipeline schedules and auto-cancel behavior](https://docs.gitlab.com/ci/pipelines/)
