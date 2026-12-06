# Limiting Parallelism to Avoid Overloading Target Systems

GitLab CI/CD lets multiple pipelines and jobs run concurrently. While this speeds up builds and tests, it can overload target systems when multiple jobs simultaneously update the same cluster, database, staging environment, registry, or rate-limited API. Two concurrent deployments can overwrite each other's state; simultaneous migrations can lock tables; a heavy load test can exceed external service quotas.

To control this, distinguish three layers of concurrency: how many jobs are created in a pipeline, how many jobs a Runner executes simultaneously, and how many operations are allowed against a target system. GitLab offers different mechanisms for each layer. `parallel` and `parallel:matrix` spawn multiple jobs; Runner `concurrent` and `limit` cap execution capacity; `resource_group` serializes jobs accessing a shared resource within a project.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners design pipelines with `.gitlab-ci.yml` from jobs, stages, and rules through building, testing, packaging, and deploying. This lesson focuses on limiting parallelism so target systems have enough time and capacity to process operations while independent work continues running concurrently.

## 1. Why Limit Parallelism?

Suppose a team has three pipelines created close together, each with a production deploy job. Without a locking mechanism, all three jobs could update the same cluster at once.

~~~text
Pipeline A: build -> test -> deploy production ───────┐
Pipeline B: build -> test -> deploy production ────┐  │
Pipeline C: build -> test -> deploy production ─┐  │  │
                                                ▼  ▼  ▼
                                          Production cluster
                                          3 concurrent deploys
~~~

Common scenarios:

- **Concurrent deployments:** multiple jobs modifying the same deployment, service, or infrastructure state.
- **Database migrations:** two migrations or maintenance tasks simultaneously locking tables, altering schemas, or updating data.
- **Integration testing:** multiple test suites calling the same sandbox or connection-limited API.
- **Cloud provisioning:** concurrent jobs creating VMs, clusters, load balancers, or billable resources.
- **Shared hardware devices:** multiple jobs flashing firmware or testing the same physical device.
- **API quotas:** multiple jobs calling the same API, exceeding request limits or triggering HTTP 429 errors.
- **Registry and package services:** multiple jobs pushing to or cleaning up the same repository under rate policies.

Not every job needs to run sequentially. Builds, lints, and unit tests are typically independent and should stay parallel. Restrict only jobs or steps that contend over a shared target resource.

## 2. Three Layers of Concurrency in GitLab CI/CD

| Layer | Primary mechanism | What does it limit? | Scope |
| --- | --- | --- | --- |
| Job creation | `parallel`, `parallel:matrix` | Number of job instances created from one job definition | One pipeline |
| Job execution | Runner `concurrent`, `limit` | Number of jobs a Runner executes simultaneously | One Runner process or one runner entry |
| Target resource access | `resource_group` | Number of jobs holding the same resource lock | Pipelines within the same project |

These three layers do not substitute for one another:

- `parallel:matrix` can spawn 20 jobs, which does not mean all 20 start immediately.
- A Runner can execute 20 jobs concurrently, which does not mean a database can survive 20 simultaneous migrations.
- `resource_group` can serialize production deploy jobs while builds and tests continue running concurrently.

Start by identifying limits on the target system. If a database allows only one schema migration at a time, put a shared resource lock on migrations. If an API accepts at most 10 concurrent requests, limit request concurrency inside the script or via a rate limiter; locking one job does not automatically limit threads spawned inside that job.

## 3. Distinguishing `stage`, `needs`, and `resource_group`

Three mechanisms are frequently confused:

- **Stage:** controls ordering across groups of jobs within one pipeline. Jobs in a later stage generally wait for the prior stage to complete.
- **`needs`:** creates a dependency graph so a job starts once its direct dependencies finish without waiting for the entire prior stage.
- **`resource_group`:** serializes jobs sharing the same resource key across multiple pipelines in the same project.

For instance, two pipelines can finish their test stages together and both instantiate deploy jobs. Stages and `needs` do not stop those two deploy jobs from running concurrently; a resource group provides the shared resource lock.

~~~mermaid
flowchart TD
  A["Pipeline A: build/test"] --> B["deploy A"]
  C["Pipeline B: build/test"] --> D["deploy B"]
  B --> L["resource_group: production"]
  D --> L
  L --> E["Only one deploy holds the lock at a time"]
  E --> F["Production cluster"]
~~~

Use stages and `needs` to optimize dependencies within a pipeline. Use resource groups to control contention across pipelines.

## 4. Using `resource_group` to Serialize Jobs

The `resource_group` keyword defines a logical lock group that jobs sharing the same name must acquire one at a time. While one job holds the lock, other jobs with the same resource group wait until the lock is released. The keyword itself does not create or provision cloud resources; it only coordinates when jobs are permitted to run.

Distinguish `environment` from `resource_group`: `environment` tracks deployment targets, deployment history, and URLs; `resource_group` enforces the concurrency lock. Declaring `environment: production` without `resource_group` does not prevent two pipelines from deploying to production concurrently.

Minimal example:

~~~yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - ./scripts/build.sh

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
  resource_group: production
~~~

If multiple pipelines instantiate `deploy_production`, only one job holds the `production` resource group at a time. Build and test jobs that do not use this lock can still run concurrently.

A resource group acts as mutual exclusion, similar to a single-slot semaphore. A job may declare only one resource group. When the job finishes or is canceled, the lock is released so the next job can run.

## 5. Choosing Locks Based on the Actual Shared Resource

The resource group name should represent the resource that jobs actually contend over. Not every job or branch needs its own separate lock.

Examples:

| Target resource | Suggested lock | Why |
| --- | --- | --- |
| Shared production cluster | `production-cluster` | All deployments to the cluster must run sequentially |
| Production database schema | `production-db-migration` | Migrations must never overlap |
| Shared staging environment | `staging` | All pipelines targeting the same staging must wait for each other |
| Hardware device #1 | `device-01` | One device can only be controlled by one job at a time |
| Shared API sandbox | `sandbox-api` | Integration tests share quota and environment state |

If you set `resource_group: "$CI_COMMIT_REF_SLUG"`, each branch gets a different lock. That fails to protect a shared staging environment because two branches use two different locks and can still deploy simultaneously.

For example, if all branches deploy to a shared staging environment, use a fixed lock name:

~~~yaml
deploy_staging:
  stage: deploy
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
  resource_group: staging
~~~

If every branch deploys its own isolated review app, a slug-based lock can be appropriate:

~~~yaml
deploy_review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: "review/$CI_COMMIT_REF_SLUG"
  resource_group: "review/$CI_COMMIT_REF_SLUG"
~~~

Rule: the same physical or logical resource must use the same lock name. Two different lock names do not share a lock.

## 6. Isolating Locks per Environment While Allowing Different Environments in Parallel

CI/CD variables can be used inside `resource_group`. This is useful when a single job definition deploys to multiple environments:

~~~yaml
deploy:
  stage: deploy
  parallel:
    matrix:
      - TARGET_ENV: [development, staging, production]
  environment:
    name: "$TARGET_ENV"
  resource_group: "deploy-$TARGET_ENV"
  script:
    - ./scripts/deploy.sh "$TARGET_ENV"
~~~

Outcome:

- Two jobs deploying to staging across different pipelines wait for each other because they use `deploy-staging`.
- Two jobs deploying to production wait for each other because they use `deploy-production`.
- A staging deploy job and a production deploy job have distinct locks, so they can run in parallel if Runners and target systems permit.

If multiple logical environments actually mutate the same underlying cluster or database, share one lock at the cluster/database level. Never split lock names by environment label if the underlying resource is still shared.

## 7. Combining `parallel:matrix` with `resource_group`

`parallel:matrix` spawns multiple job instances with different variable values. It does not limit how many jobs access the same target system.

Example of four jobs deploying four stacks:

~~~yaml
deploy_stacks:
  stage: deploy
  parallel:
    matrix:
      - STACK: [api, web, worker, scheduler]
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy-stack.sh "$STACK"
~~~

All four jobs are created in the pipeline, yet because they share `resource_group: production`, they execute sequentially. If another pipeline also deploys to production, its jobs wait on the same lock.

If the four stacks are genuinely independent and safe to deploy concurrently, consider per-stack locks:

~~~yaml
deploy_stacks:
  stage: deploy
  parallel:
    matrix:
      - STACK: [api, web, worker, scheduler]
  environment:
    name: "production/$STACK"
  resource_group: "production-$STACK"
  script:
    - ./scripts/deploy-stack.sh "$STACK"
~~~

Each stack now has its own lock, while two pipelines still cannot deploy the same stack simultaneously.

GitLab allows `parallel` from 1 to 200 job instances per job. `parallel:matrix` can generate up to 200 combinations. If generated jobs exceed Runner capacity, excess jobs sit waiting for a Runner; if they exceed instance activity limits, pipeline creation itself may fail.

## 8. A Resource Group Locks Only One Job at a Time

An important detail: `resource_group` is not an arbitrary N-slot limiter like 2, 3, or 5 concurrent jobs. It guarantees mutual exclusion among jobs sharing that key—one slot at a time.

If a target system allows up to 3 concurrent deployments or 5 concurrent tasks, you need an N-slot semaphore in an external orchestration or locking service—such as a deployment controller, distributed semaphore, queue service, or API gateway.

Do not create three resource groups named `slot-1`, `slot-2`, `slot-3` and let jobs pick one randomly without exclusive slot allocation. Two jobs can still pick the same slot or distribute unevenly.

Additionally, a single job can fire many requests or spawn multiple threads inside its script. A resource group caps only how many jobs hold the lock; it does not cap internal fan-out. Enforce worker pools or semaphores inside scripts whenever a job generates parallel operations.

## 9. Choosing a Process Mode for the Resource Group Queue

Resource groups support four process modes. The default is `unordered`.

| Process mode | How the next job is selected | When appropriate |
| --- | --- | --- |
| `unordered` | Any ready job can be picked; order is not guaranteed | Deployment order does not matter |
| `oldest_first` | Lower pipeline IDs are prioritized first | Changes must be applied in pipeline creation order |
| `newest_first` | Higher pipeline IDs are prioritized first | Prioritize newer versions; jobs must be idempotent |
| `newest_ready_first` | Picks the newest job among those currently ready and waiting for the lock | Prioritize newer ready jobs without blocking on unready newer pipelines; jobs must be idempotent |

### `unordered`

This is the default mode. GitLab guarantees no two jobs in the same resource group run concurrently, without guaranteeing order. Use it when jobs are independent and deployment sequence does not alter the end state.

### `oldest_first`

Jobs from older pipelines are processed first. This fits workflows where every change must be applied sequentially, such as ordered state migrations. The downside is that older pipelines can delay newer versions.

### `newest_first`

Jobs from newer pipelines take priority. This is useful when the newest version matters more than older queued deploys. However, an older job can still execute after a newer one unless prevented. Pair this with outdated-deployment protection and idempotent jobs.

### `newest_ready_first`

GitLab selects the newest job among jobs already waiting for the resource. This avoids having a newer pipeline that is still blocked on dependencies stall an older job that is ready to run.

With `newest_first` and `newest_ready_first`, jobs should be idempotent: rerunning the operation must not leave the target system in a broken state or create duplicate resources.

## 10. Changing Process Mode via the Resource Groups API

Process mode is configured via the API, not as a subkey inside `.gitlab-ci.yml`.

Endpoint:

~~~text
PUT /projects/:id/resource_groups/:key
~~~

Example setting the `production` resource group to `newest_ready_first`:

~~~bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data "process_mode=newest_ready_first" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/resource_groups/production"
~~~

Valid values:

- `unordered`
- `oldest_first`
- `newest_first`
- `newest_ready_first`

The resource group must already exist in the project. You can list resource groups with:

~~~bash
curl --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/resource_groups"
~~~

Only authorized users should modify process mode. Note that the API uses a numeric project ID or URL-encoded project path; the key must also be URL-encoded if it contains special characters.

## 11. Distinguishing `resource_group` from Runner Concurrency

GitLab Runner exposes three common concurrency settings in `config.toml`:

| Setting | Scope | Meaning |
| --- | --- | --- |
| `concurrent` | Entire Runner process | Maximum total jobs executed concurrently across all runner entries in the process |
| `limit` | A single `[[runners]]` entry | Maximum concurrent jobs handled by that runner entry |
| `request_concurrency` | A single `[[runners]]` entry | Maximum concurrent requests polling GitLab for new jobs |

Example:

~~~toml
concurrent = 12

[[runners]]
  name = "build-runner"
  executor = "docker"
  limit = 8
  request_concurrency = 2

[[runners]]
  name = "integration-runner"
  executor = "docker"
  limit = 4
  request_concurrency = 2
~~~

In this example:

- The Runner process never runs more than 12 jobs simultaneously.
- The `build-runner` entry runs at most 8 jobs.
- The `integration-runner` entry runs at most 4 jobs.
- `request_concurrency` controls job polling against GitLab, not executing job count.

`concurrent` is a global ceiling, while actual active jobs are also bounded by each runner entry's `limit` and eligible queued jobs. Monitor CPU, RAM, disk, network, and autoscalers before raising these values.

Never use `request_concurrency` as a way to throttle deployments. It does not control requests sent by job scripts to target APIs.

## 12. When to Use Runner `limit` vs. `resource_group`

| Requirement | Suitable mechanism |
| --- | --- |
| Cap total jobs on a Runner host | `concurrent` |
| Cap jobs on a specific runner entry or executor pool | `limit` |
| Allow only one production deploy job at a time | `resource_group: production` |
| Run build/test in parallel while serializing deploys | `resource_group` on deploy jobs |
| Multiple projects updating one shared cluster | Central deployment project or external lock |
| One job issuing many parallel requests | Worker pool or semaphore inside the script |
| Limit requests per second/minute | Rate limiter or API gateway |
| Eliminate obsolete older pipelines | Auto-cancel redundant pipelines and `interruptible` |

Runner `limit` restricts jobs picked up by that Runner, including jobs unrelated to the target system being protected. A resource group targets jobs sharing the exact same resource, making it better suited for preventing concurrent deployment conflicts.

## 13. Resource Groups Are Scoped to a Single Project

Resource groups are managed per project. Two separate projects both declaring `resource_group: production` do not share a lock. Therefore, if multiple repositories deploy to the same cluster or database, per-project locks will not protect the shared resource.

Two common solutions:

- **Central deployment project:** application projects build and test independently, then trigger a pipeline in a central deployment project. Resource groups in the central project coordinate updates to the shared target.
- **External distributed lock/semaphore:** use an external locking system or deployment controller that every project acquires before mutating the target system.

Example of a parent pipeline holding a resource group while waiting for a child deployment pipeline:

~~~yaml
# .gitlab-ci.yml - orchestrator project
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - ./scripts/build.sh

test:
  stage: test
  script:
    - ./scripts/test.sh

deploy:
  stage: deploy
  trigger:
    include:
      - local: deploy.gitlab-ci.yml
    strategy: mirror
  resource_group: shared-production
~~~

`strategy: mirror` makes the trigger job mirror the downstream pipeline's status and hold the lock until the child pipeline completes. Without waiting for downstream completion, the lock would release while the target system is still deploying.

## 14. Avoiding Deadlocks with Parent-Child Pipelines

Do not have a parent trigger job wait on a child pipeline while another job in the parent and a job in the child both require the same resource group. Under `oldest_first` process mode, that pattern can deadlock: the parent's deploy job ranks ahead in the queue yet cannot run because the trigger job is waiting on the child, while the child sits behind the parent's deploy job in the queue.

Deadlock-prone configuration:

~~~yaml
# Parent pipeline - avoid this pattern
test:
  stage: test
  trigger:
    include: child-pipeline.yml
    strategy: mirror

deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
  resource_group: production
~~~

If `child-pipeline.yml` also requests `resource_group: production`, the parent's trigger job waits for the child to finish while the parent's `deploy` job sits ahead of the child in the `oldest_first` queue. The parent's `deploy` job cannot start before the trigger job completes, and the child cannot acquire the lock needed to complete.

A better design places the lock on the parent trigger job to guard the entire downstream operation, while child jobs do not compete for that same lock:

~~~yaml
# Parent pipeline
deploy_child:
  stage: deploy
  trigger:
    include:
      - local: child-deploy.yml
    strategy: mirror
  resource_group: production
~~~

Establish a single clear lock owner. When multiple pipelines or nested child pipelines use resource groups, review dependency ordering to prevent circular waits.

## 15. Preventing Outdated Deployments from Overwriting Newer Versions

Resource groups ensure deployments do not run concurrently, but they do not automatically guarantee the newest deployment runs last.

Example:

1. Pipeline A is created from an older commit.
2. Pipeline B is created from a newer commit.
3. Pipeline B's deploy job runs first and completes.
4. Pipeline A's deploy job runs afterward and overwrites the newer version with the older one.

GitLab provides **Prevent outdated deployment jobs** to stop older deploy jobs from running after a newer deployment has already occurred. When a job is detected as outdated, it can fail with a message stating the deployment job is older than the latest deployment.

To enable it in a project, go to **Settings > CI/CD > General pipelines**, select **Prevent outdated deployment jobs**, and save changes. Nearby is **Allow job retries for rollback deployments**; keep rollback policies aligned with operational requirements and production permissions.

This setting complements resource groups:

- Resource groups prevent two deployments from running at once.
- Prevent outdated deployment jobs stops older jobs from overwriting newer deployments.
- Process mode governs which waiting job gets picked next.

Note that job age is determined by when jobs start, not solely by commit SHA ordering. To roll back to an older version, use a controlled rollback workflow or a new pipeline per project policy. Never disable outdated-deployment protection just to force an old job to rerun.

## 16. Using Auto-Cancel and `interruptible` to Shed Obsolete Pipeline Load

When users push consecutive commits rapidly, older pipelines quickly lose value. GitLab can auto-cancel redundant pipelines to save Runner capacity and avoid testing superseded code.

Enable **Auto-cancel redundant pipelines** in **Settings > CI/CD > General pipelines**. `workflow:auto_cancel` in YAML lets you fine-tune per-pipeline behavior.

Example:

~~~yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - validate
  - test
  - deploy

lint:
  stage: validate
  interruptible: true
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  interruptible: true
  script:
    - ./scripts/test.sh

deploy_production:
  stage: deploy
  interruptible: false
  resource_group: production
  environment:
    name: production
  script:
    - ./scripts/deploy.sh
~~~

With `on_new_commit: interruptible`, GitLab cancels jobs marked `interruptible: true` when a new commit arrives. The deploy job sets `interruptible: false` so it is not canceled mid-deployment by a new pipeline.

Use `on_new_commit: conservative` if you want an entire pipeline canceled only when no non-interruptible job has started yet. Pick the mode based on rollback capability and script safety. Never mark a job mutating a target system as interruptible if mid-flight termination could leave inconsistent state.

Auto-cancel trims obsolete work, yet does not replace `resource_group`. Two distinct pipelines can still hit the same target without a lock.

## 17. Concurrency Is Not Rate Limiting

Concurrency is the number of operations running at the same instant. Rate limiting is the number of operations allowed over a time window.

Examples:

- An API allows at most 5 simultaneous requests: limit concurrency.
- An API allows at most 60 requests per minute: limit request rate.
- One job holding a resource group fires 100 parallel requests: the target can still be overloaded even with only one job running.

When a target system enforces time-window quotas:

- Use a token bucket or leaky bucket in the client or API gateway.
- Honor HTTP 429 responses and `Retry-After` headers when present.
- Apply exponential backoff with jitter on retries.
- Cap worker counts inside scripts.
- Avoid multiple jobs retrying on a fixed interval and causing synchronized bursts.

Example backoff retry loop for a request:

~~~bash
attempt=0
max_attempts=5

while [ "$attempt" -lt "$max_attempts" ]; do
  if curl --fail --silent --show-error "$TARGET_API"; then
    exit 0
  fi

  attempt=$((attempt + 1))
  delay=$((2 ** attempt))
  sleep "$delay"
done

echo "Target API did not recover after retries" >&2
exit 1
~~~

The example above illustrates basic exponential backoff. In multi-client environments, add jitter so jobs do not retry in lockstep, and handle HTTP 429/`Retry-After` explicitly per the API contract.

## 18. Holding the Lock for the Entire Duration of Target Mutation

A job must not release a resource group right after issuing an asynchronous deployment command while the rollout is still in progress.

Unsafe example:

~~~bash
kubectl apply -f deployment.yaml
exit 0
~~~

`kubectl apply` can return before the rollout finishes. The job exits, the resource group releases, and another pipeline can start deploying while the prior rollout is still changing workloads.

A safer approach is waiting for the target system to finish:

~~~bash
kubectl apply -f deployment.yaml

kubectl rollout status deployment/orders-api \
  --namespace=production \
  --timeout=300s
~~~

When invoking asynchronous deployment tools, wait until the operation ID reaches a terminal state, or run the full flow in a downstream pipeline with `strategy: mirror` on the parent trigger job.

If a sequence of migration, deployment, and smoke tests must be protected as a single transaction, hold the lock across the entire sequence—either in one orchestrating job or a child pipeline triggered by a parent job holding the resource group. Locking only individual jobs allows another pipeline to interleave between steps.

## 19. Monitoring Queues and Identifying Bottlenecks

When a job waits, distinguish whether it is waiting on a Runner or on a resource group.

| Status/symptom | Common cause | How to inspect |
| --- | --- | --- |
| `pending` | No matching Runner available or Runner slots full | Check online Runners, tags, `concurrent`, `limit` |
| `waiting_for_resource` | Resource group is currently held by another job | Open the job and view the job currently using the resource |
| Job runs slowly even with free Runner slots | Target system slowness, quotas, or external locks | Inspect logs, latency, HTTP 429s, and target metrics |
| Job waits long under `oldest_first` | Older pipeline or blocked dependency sits ahead in queue | Inspect upcoming jobs and blocking pipelines |
| Child pipeline waits on lock while parent waits on child | Deadlock from sharing a resource group across parent and child | Check `trigger:strategy`, process mode, and where the lock is declared |
| Older deploy runs after newer deploy | Prevent outdated deployment jobs is disabled or queue ordering is unsuitable | Inspect process mode and deployment safety settings |

Track these metrics:

- Counts of `pending` and `waiting_for_resource` jobs.
- Runner wait time vs. resource group wait time.
- Concurrent operations hitting each target.
- Target CPU, RAM, connection pools, database locks, and API latency.
- HTTP 429, timeout, retry, and deployment failure rates.
- Counts of auto-canceled pipelines and deployments marked outdated.

The Resource Groups API also lets you inspect the current lock holder and waiting jobs:

~~~bash
curl --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/resource_groups/production/current_job"

curl --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/resource_groups/production/upcoming_jobs"
~~~

The API returns details of the active job or queued jobs, including statuses such as `waiting_for_resource`, pipeline, ref, and creation timestamp. Use this data to identify the job holding the lock or an older pipeline blocking the queue.

Measuring queue time separately from execution time tells you whether to add Runner capacity or reduce parallelism toward the target. Adding Runners will not speed up a properly locked resource group; lowering job concurrency will not fix an API rate limit if one job sends too many requests itself.

## 20. Practical Scenario: Protecting Staging and Production

Suppose a team runs parallel build/test pipelines, while staging and production are shared environments. This configuration establishes two separate locks:

~~~yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - ./scripts/build.sh
  interruptible: true

tests:
  stage: test
  parallel: 4
  script:
    - ./scripts/test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
  interruptible: true

deploy_staging:
  stage: deploy
  needs:
    - build
    - tests
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy.sh staging
    - ./scripts/verify.sh staging
  interruptible: false

deploy_production:
  stage: deploy
  needs:
    - build
    - tests
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  script:
    - ./scripts/deploy.sh production
    - ./scripts/verify.sh production
  interruptible: false
  allow_failure: false
~~~

Expected behavior:

1. A single pipeline can run four test shards concurrently if Runners have enough slots.
2. Multiple pipelines can build and test at the same time.
3. Only one staging deploy job runs at any given moment.
4. Only one production deploy job runs at any given moment.
5. Staging and production deploys can run concurrently because they hold different locks, provided both environments do not share a contended underlying resource.
6. Production deployment appears only on protected tags and requires manual triggering.

If staging and production share a single database or cluster that cannot tolerate two concurrent deploys, use one shared lock for that underlying resource instead of splitting by environment.

## 21. Safe Concurrency Design Checklist

- [ ] Identify which resources are truly contended: clusters, databases, APIs, hardware devices, or quotas.
- [ ] Distinguish spawned job count, Runner execution capacity, and operations hitting the target system.
- [ ] Keep independent build/lint/unit test jobs parallel.
- [ ] Use `resource_group` for jobs updating the same target.
- [ ] Use the exact same resource key across all pipelines and branches mutating the same resource.
- [ ] Avoid branch-based lock names when the target environment is shared.
- [ ] Remember resource groups are project-scoped; identical keys in different projects do not form a shared lock.
- [ ] Use a central deployment project or external lock if multiple projects mutate one target.
- [ ] Pick the right process mode: `unordered`, `oldest_first`, `newest_first`, or `newest_ready_first`.
- [ ] Ensure jobs running under newest modes are idempotent.
- [ ] Consider Prevent outdated deployment jobs to keep older versions from overwriting newer ones.
- [ ] Use `interruptible` and auto-cancel for safely cancelable builds/tests.
- [ ] Do not cancel deploy jobs mid-flight if partial execution leaves inconsistent state.
- [ ] Hold resource locks until rollouts or asynchronous operations finish.
- [ ] Avoid parent-child pipelines competing for the same resource group and deadlocking.
- [ ] Understand Runner `concurrent`, `limit`, and `request_concurrency` scopes accurately.
- [ ] Never confuse concurrency with rate limiting; enforce per-second/minute limits separately.
- [ ] Cap internal fan-out inside scripts when one job issues parallel requests.
- [ ] Monitor `pending`, `waiting_for_resource`, queue times, latency, and target error rates.
- [ ] Test with multiple concurrent pipelines before rolling out to production.

## 22. References

- [Resource groups](https://docs.gitlab.com/ci/resource_groups/) — locking jobs across pipelines, process modes, parent-child pipelines, and troubleshooting.
- [Resource Groups API](https://docs.gitlab.com/api/resource_groups/) — viewing and updating resource group process modes.
- [GitLab Well-Architected: deployment and recovery](https://about.gitlab.com/resources/well-architected/best-practices/recommendations/design-deployment-and-recovery/) — project scoping of resource groups and coordinating multi-project deployments to a shared target.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — `parallel`, `parallel:matrix`, `resource_group`, `interruptible`, and `needs`.
- [GitLab Runner advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/) — configuring `concurrent`, `limit`, and `request_concurrency`.
- [Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/) — serializing deployments, preventing outdated deployments, and protecting environments.
- [Auto-cancel redundant pipelines](https://docs.gitlab.com/ci/pipelines/settings/) — canceling obsolete pipelines and configuring `workflow:auto_cancel`.
