# resource_group to serialize operations sharing a resource

GitLab CI/CD pipelines often run multiple jobs and multiple pipelines concurrently to shorten feedback time. However, some operations act on a shared resource: deploying to production, updating a test device, running migrations against the same database, or modifying a staging environment. If two jobs perform these operations at the same time, they can overwrite each other's state or leave the system in an inconsistent state.

The **resource_group** keyword creates a mutual-exclusion lock for jobs. At any given time, only one job within the same project can hold a specific resource group; other jobs using the same key must wait. Jobs that do not need that resource can still run in parallel. This lesson covers choosing resource groups, controlling waiting job order, applying locks to deployment pipelines, and troubleshooting jobs waiting on a resource.

## 1. Why is serialization needed?

Suppose two commits are pushed closely together. Each commit creates a pipeline with a production deploy job:

~~~text
Pipeline A                         Pipeline B
-----------                        -----------
build image                        build image
test                               test
deploy production  -----------     deploy production
                    at the same time
~~~

If both deploy commands run simultaneously, they can:

- Update the same deployment or service concurrently and overwrite each other's configuration.
- Run migrations or alter schemas in an unpredictable order.
- Write simultaneously to the same device, shared directory, or cloud account.
- Produce intermediate states that the other deployment does not expect.
- Cause logs and release records to no longer accurately reflect the running version.

You could lock the entire pipeline, yet that reduces parallelism unnecessarily. Usually only the step modifying the resource needs serialization. Builds, linting, and tests should still run concurrently.

## 2. Declaring resource_group on a job

To serialize production deploy jobs, add the same key to every job that can modify production:

~~~yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - ./scripts/build.sh

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh

deploy_production:
  stage: deploy
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

When two pipelines both have a job using the resource group named **production**, GitLab grants the lock to only one job at a time. The other job transitions to waiting for the resource until the job holding the lock finishes or is canceled.

A resource group behaves similarly to a semaphore in programming:

- A job requests the lock before starting its execution phase.
- One job is granted the lock per resource group at a time.
- When the job finishes, the lock is released so the next job can run.
- Jobs using different keys do not block each other.

For example, **deploy_staging** uses the **staging** key and **deploy_production** uses the **production** key. Both jobs can run in parallel because they operate on two independent resources. Every job that can modify production together must share the **production** key.

## 3. Resource group and environment solve two different problems

The **environment** keyword records the environment a job deploys to or manages. It supports deployment history, environment status, rollbacks, and environment protection policies. An environment by itself does not serialize jobs.

The **resource_group** keyword controls concurrent access to a shared resource. It does not create an environment, does not track the deployed version, and does not replace approval policies.

| Keyword | Responsibility |
|---|---|
| **environment: name: production** | Associates the job with the production environment and deployment history. |
| **resource_group: production** | Allows only one job to hold the production lock at a time within the project. |
| **protected environment** | Restricts who can deploy or approve deployments per project settings. |

A deployment job typically needs both an environment and a resource group:

~~~yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy.sh staging

deploy_production:
  stage: deploy
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy.sh production
~~~

Do not assume identical names between an environment and a resource group create an automatic link. GitLab only serializes jobs that declare the same resource group key.

## 4. Lock scope and how to choose keys

Resource groups are managed within the scope of a single GitLab project. Jobs across different pipelines of the same project sharing the same key compete for the same lock. A resource group does not automatically lock jobs in another project, even if both projects deploy to the same production server.

Choose keys based on the actual resource that needs protection:

| Resource | Suggested key | Reason |
|---|---|---|
| Production environment | **production** | All production deployments must wait for each other. |
| Staging environment | **staging** | Staging deployments are independent of production. |
| Shared database | **shared-database-migration** | Prevents multiple migrations from modifying schema or data concurrently. |
| Test device #12 | **device-12** | Only serializes operations on that specific device. |
| Cloud account or namespace | **cloud-account-main** | Prevents operations from mutating the same account state concurrently. |

Do not use a broad key like **deployment** for all environments if staging and production can deploy independently. An overly broad key reduces concurrency. Conversely, an overly granular key lets two jobs acting on the same physical resource avoid competing for the lock.

### One resource group per device

If multiple devices can be tested in parallel, yet each device may only be used by one job at a time, generate keys per device ID:

~~~yaml
test_device:
  stage: test
  variables:
    DEVICE_ID: "device-12"
  resource_group: "device-12"
  script:
    - ./scripts/run-device-tests.sh "$DEVICE_ID"
~~~

Jobs testing **device-12** and **device-13** can run concurrently since they use different keys. Two jobs both using **device-12** will wait for each other.

A resource group accepts only one resource per job. If a job needs to lock multiple resources, consider designing a key representing the combined resources or splitting the operation into explicitly ordered jobs. Do not assume declaring multiple resource groups in one job creates a multi-resource lock.

## 5. Using variables to select a resource group

A resource group value can use CI/CD variables. This is helpful when the same template deploys to multiple environments or devices:

~~~yaml
deploy_environment:
  stage: deploy
  variables:
    TARGET_ENVIRONMENT: staging
  environment:
    name: "$TARGET_ENVIRONMENT"
  resource_group: "$TARGET_ENVIRONMENT"
  script:
    - ./scripts/deploy.sh "$TARGET_ENVIRONMENT"
~~~

When `TARGET_ENVIRONMENT` is changed to **production**, the job uses the **production** lock. Pipelines deploying to the same environment compete for the same key.

Resource group values only support a specific character set: letters, digits, hyphens, underscores, slashes, dots, curly braces used for variables, and spaces. A key must not start or end with a slash. Normalize input values before using them as keys, especially when values come from branch names, customer names, or external data.

Do not pass arbitrary unvalidated input strings directly as a resource group. A typo or different formatting can produce a distinct key and allow two jobs that should be serialized to run concurrently.

## 6. Process mode decides which waiting job runs first

By default, a resource group uses the **unordered** process mode. When the lock is released, GitLab picks an eligible job via the default mechanism; there is no guarantee that a job from an older pipeline runs first.

GitLab supports four process modes:

| Process mode | Processing order | When suitable |
|---|---|---|
| **unordered** | Jobs are processed as ready; pipeline order is not guaranteed. This is the default. | Order does not matter; simplicity and concurrency are prioritized. |
| **oldest_first** | Jobs are picked in ascending pipeline ID order, older pipelines first. | Need sequential processing in pipeline creation order. |
| **newest_first** | Jobs are picked in descending pipeline ID order, newer pipelines first. | Want to prioritize new requests; jobs must be idempotent and older queued jobs handled carefully. |
| **newest_ready_first** | Prioritizes newer pipelines among jobs waiting on the resource that are ready to run. | Want to prioritize newer work without letting an unready newer pipeline block other jobs. |

Example with three pipelines waiting for the **production** lock:

~~~text
Pipeline 120: deploy A
Pipeline 121: deploy B
Pipeline 122: deploy C
~~~

- With **oldest_first**, the order is 120, 121, 122.
- With **newest_first**, the priority order is 122, 121, 120.
- With **unordered**, the order cannot be reliably predicted.

**newest_first** is not an automatic cancellation mechanism for old jobs. It orders waiting jobs by pipeline ID. If the newer job runs first and the older job remains in the queue, the older job can still run afterward. Combine with version or commit checks before deploying if older versions must not be re-applied to the environment.

### Idempotency when using newest_first

An idempotent job can run repeatedly without causing unintended side effects beyond the intended target state. For example, commands that declaratively apply desired deployment state can be re-run safely if the tool and workflow are designed accordingly.

Conversely, operations such as incrementing counters, inserting new records without deduplication keys, or applying one-time migrations may not be idempotent. Do not choose **newest_first** or **newest_ready_first** for such jobs without anti-duplication guards and stale-version handling.

If the requirement is to deploy only the latest version, add a freshness check before mutating resources. For instance, the job can compare the commit SHA or target release version against the version already accepted in the environment; if the pipeline is obsolete, exit successfully without deploying. Resource groups only serialize execution, while skipping older versions belongs to release logic.

## 7. Changing process mode via the Resource Groups API

Process mode is not declared in job YAML. A resource group is created when a pipeline uses its key; to change processing order, use the Resource Groups API.

List a project's resource groups:

~~~sh
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups"
~~~

Read a specific resource group:

~~~sh
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production"
~~~

Change process mode to **oldest_first**:

~~~sh
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --data "process_mode=oldest_first" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production"
~~~

Valid values for `process_mode` are **unordered**, **oldest_first**, **newest_first**, and **newest_ready_first**. The API updates an existing resource group; run a pipeline with a job declaring that key before calling the API if the group has not been created yet.

In the examples, **GITLAB_API_TOKEN** is an access token with appropriate permissions to manage resource groups; **PROJECT_ID** is the project ID or URL-encoded path; **GITLAB_URL** is the GitLab instance URL. Never store tokens in repositories or logs. For keys containing characters requiring URL escaping, URL-encode the key before calling the endpoint.

Changing process mode affects jobs currently waiting on that resource group. Agree on policy with the release team before changing ordering, especially while production pipelines are running.

## 8. Serializing an entire child pipeline via a trigger job

When an entire downstream pipeline represents one operation on a shared resource, you can set the resource group on the trigger job. To keep the lock held until the child pipeline finishes, wait for downstream status using **strategy: mirror**:

~~~yaml
deploy_production:
  stage: deploy
  trigger:
    include:
      - local: .gitlab/ci/deploy-production.yml
    strategy: mirror
  resource_group: production
~~~

In the example, the bridge job holds the **production** lock while the child pipeline performs deployment steps. When the child pipeline completes, the trigger job mirrors its status and releases the lock.

If the trigger job does not wait for downstream completion, the lock may be released right after the child pipeline is created while deployment jobs inside the child are still running. That defeats the goal of serializing the entire operation.

If both parent and child declare the same resource group, especially when process mode is **oldest_first**, a deadlock can occur. For example, the parent waits on the child via `strategy: mirror`; the child waits on the `production` lock; a parent job in a later stage is queued ahead of the child and also waits on that lock. The parent job cannot run until the child finishes, yet the child cannot acquire the lock ahead of the parent.

To avoid this situation, place the resource group on the parent trigger job representing the entire downstream workflow, and do not require the child to re-acquire the same lock. Keep the dependency graph unidirectional and verify stage order along with process mode before deploying.

## 9. Limitations when locking across multiple projects

Resource groups are project-scoped. If two separate projects both deploy to the same Kubernetes cluster or modify the same database, declaring **resource_group: production** in both projects does not create a shared lock. Each project has its own resource group.

Approaches when coordination across multiple projects is needed:

- Create a central deployment project; application projects trigger downstream pipelines in that project. The resource group resides in the central project.
- Use an external locking system with shared scope, such as a deployment controller or distributed lock service.
- Route resource-modifying operations through a single service with access control and execution history.

Do not reuse the same key name across multiple projects assuming GitLab automatically locks across projects. If multiple projects update the same resource, a central coordinator or external lock with corresponding scope is needed.

## 10. Inspecting the lock holder and queue

When a job displays **Waiting for resource: production**, first identify which job holds the lock. On the job detail page, GitLab can display a **View job currently using resource** action to open the job currently owning the resource group.

You can also inspect via the Resource Groups API:

~~~sh
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production/current_job"

curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production/upcoming_jobs"
~~~

The **current_job** endpoint returns the job currently using the resource; **upcoming_jobs** lists waiting jobs ordered by process mode. Use the results to check:

- Is the current job running or pending on a Runner?
- Is the pipeline containing the lock-holding job blocked by an earlier stage or manual job?
- Are there obsolete old pipelines in the queue that no longer need to deploy?
- Is process mode prioritizing a job that cannot start yet due to another dependency?
- Are parent/child jobs competing for the same lock in a deadlocking order?

If the lock-holding job is running normally, wait for it to complete so the lock is released. If the job is in `created` or `waiting` state while its pipeline is blocked on an upstream step, open that pipeline and resolve the dependency first. Only cancel old jobs or pipelines once confirmed unnecessary; canceling the wrong job can drop an approved release.

## 11. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Two production deploy jobs still run concurrently | One job omits `resource_group` or uses a different key. | Use the exact same key for all jobs in the project that can modify production. |
| Job waits even though the environment is idle | Another job still holds the lock, or a job ahead in queue is blocked by dependencies. | Check `current_job` and `upcoming_jobs`; open the pipeline of the lock-holding job. |
| Staging and production deploys block each other | Both environments share an overly broad key. | Separate keys per independent resource. |
| Newer pipeline runs first, then older pipeline deploys again | Process mode prioritizes newer jobs without canceling older ones. | Add freshness checks or logic to skip obsolete versions. |
| Old job blocks newer jobs | `oldest_first` mode is prioritizing a stuck old pipeline. | Check dependencies and status of the old job; cancel only if no longer needed. |
| Parent-child pipeline hangs | Parent and child compete for the same resource group; parent trigger waits on child. | Place the lock on the parent trigger job and remove duplicate lock requests in the child. |
| Two projects deploy without serialization | Resource groups are project-scoped only. | Use a central deployment project or external distributed lock. |
| Job reports invalid key | Variable value contains unsupported characters or starts/ends with a slash. | Normalize and validate resource group values before creating the pipeline. |
| Job fails while holding the lock | Deploy command failed after partially modifying resources. | Inspect actual state, run reconciliation or rollback; resource groups do not restore resources automatically. |
| Queue order is not as expected | Group's `process_mode` differs from YAML assumptions. | Read `process_mode` via API and update with the Resource Groups API if needed. |

A resource group provides concurrency control, not an atomic transaction. It does not automatically roll back, guarantee deployment success, or verify resource state after failure. Deployment scripts still need logging, safe retries, state checks, and recovery procedures.

## 12. Hands-on exercise

In a test project with staging and production environments:

1. Trigger two pipelines closely together, each with a production deploy job sharing the same resource group key.
2. Observe one job running while the other waits for the resource; verify build/test jobs in both pipelines can still run in parallel.
3. Create a staging job using the `staging` key and verify it does not wait on the production lock.
4. Use the Resource Groups API to inspect the current process mode.
5. Switch mode to **oldest_first**, trigger three pipelines, and record the deployment order.
6. Switch mode to **newest_first** or **newest_ready_first**; compare order and verify the script safely handles repeated runs.
7. Intentionally create a blocked job before deploy to observe the queue and **current_job**/**upcoming_jobs** endpoints.
8. Create a deployment child pipeline; set the resource group on the trigger job with `strategy: mirror` and verify the lock is held until the child finishes.
9. Test configuring parent/child sharing the same lock in a test environment to observe the deadlock risk, then fix it by holding the lock only on the bridge job.
10. Document the protected resource, key, process mode, lock owner, and recovery plan if deployment fails.

## 13. Self-check

- [ ] I can explain how resource groups prevent two jobs with the same key from running concurrently within a project.
- [ ] I can distinguish `environment` from `resource_group`.
- [ ] I choose keys matching the actual resource that needs locking.
- [ ] I know different keys can run in parallel.
- [ ] I can distinguish `unordered`, `oldest_first`, `newest_first`, and `newest_ready_first`.
- [ ] I understand `newest_first` does not auto-cancel old jobs and why freshness checks are needed.
- [ ] I know process mode is changed via the Resource Groups API.
- [ ] I know how to place a resource group on a trigger job with `strategy: mirror` to lock an entire child pipeline.
- [ ] I can identify deadlock risks when parent and child compete for the same lock.
- [ ] I understand resource groups do not lock across multiple projects.
- [ ] I know how to inspect `current_job` and `upcoming_jobs` when a job is waiting for a resource.
- [ ] I understand concurrency locks do not replace rollback, idempotency, and reconciliation.

## References

- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: CI/CD YAML syntax reference — resource_group](https://docs.gitlab.com/ci/yaml/#resource_group)
- [GitLab Docs: Resource Groups API](https://docs.gitlab.com/api/resource_groups/)
- [GitLab Docs: Downstream pipelines and pipeline-level concurrency control](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
