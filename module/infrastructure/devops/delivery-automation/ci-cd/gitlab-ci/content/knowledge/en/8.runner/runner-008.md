# Concurrency Limits and Capacity Allocation Across Projects

GitLab Runner can execute multiple jobs simultaneously. The number of concurrent jobs directly affects queue wait times, pipeline responsiveness, and consumption of CPU, memory, disk, and network. If limits are too low, the runner underutilizes resources; if set too high, concurrent jobs contend for resources and slow down all projects sharing the infrastructure.

This lesson belongs to the **Runner** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners in designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on limiting running jobs and allocating capacity across multiple projects sharing runners.

## Objectives

After this lesson, you can:

- Distinguish `concurrent`, `limit`, and `request_concurrency` limits in GitLab Runner.
- Estimate concurrency based on actual resources of the execution machine or cluster.
- Allocate runner pools for shared workloads and critical workloads.
- Understand how `tags`, runner scope, and executors affect job routing.
- Recognize the impact of `parallel`, DAGs, and `resource_group` on capacity demand.
- Diagnose pending jobs, overloaded runners, and capacity imbalances between projects.

## 1. What Does Concurrency Mean in GitLab Runner?

A pipeline consists of multiple jobs. When jobs are eligible to run and matching runners exist, GitLab Runner can execute them concurrently. Actual capacity depends on runner limit settings, the number of active runner managers, and the resources provided by the execution environment.

For example, a pipeline has three independent jobs: lint takes 1 minute, unit tests take 4 minutes, and build takes 5 minutes. If three slots are available and the runner has adequate resources, they can run simultaneously; total completion time approaches the longest job. If the runner has only one slot, jobs must queue and total duration approaches the sum of all three.

```mermaid
flowchart TD
    A["Project A: lint, test, build"] --> Q["Job queue"]
    B["Project B: test, package"] --> Q
    C["Project C: deploy"] --> Q
    Q --> R["Runner manager"]
    R --> G["Concurrency limit"]
    G --> P1["Slot 1"]
    G --> P2["Slot 2"]
    G --> P3["Slot 3"]
    P1 --> X["Job execution"]
    P2 --> X
    P3 --> X
```

Slot count is only an upper bound. Jobs also require CPU, memory, disk space, network bandwidth, images, and auxiliary services. There are three configuration limits to distinguish: `concurrent`, `limit`, and `request_concurrency`.

## 2. Distinguishing `concurrent`, `limit`, and `request_concurrency`

These options live in the GitLab Runner configuration, typically `config.toml` on the runner manager machine. They are not keys placed directly in `.gitlab-ci.yml`.

| Option | Scope | Function |
| --- | --- | --- |
| `concurrent` | Entire runner manager | Caps total jobs processed simultaneously across all runner entries in that manager process |
| `limit` | One `[[runners]]` entry | Caps concurrent jobs for the runner declared in that entry; `0` means no separate cap at this level |
| `request_concurrency` | One `[[runners]]` entry | Caps concurrent requests the runner sends to GitLab to fetch new jobs; not the count of executing jobs |

Overall execution capacity is bounded by `concurrent` and individual runner `limit` values. For example, if `concurrent = 8`, runner A has `limit = 6`, and runner B has `limit = 4`, total jobs running simultaneously in the manager still cannot exceed 8. If only runner A receives jobs, runner A cannot exceed 6 simultaneous jobs either.

`request_concurrency` addresses how the runner polls GitLab for new jobs. It can affect how quickly empty slots are filled, especially when GitLab enables long polling or a runner has many idle slots. Raising this value does not allow executing more jobs than `concurrent` or `limit` permits.

## 3. Example Limiting Multiple Runners in Configuration

Suppose a runner manager machine serves two workload groups: routine build/test and production releases. The operations team wants to allocate up to 8 slots for shared workloads and 2 slots for release workloads, with a combined cap of 10 jobs.

Abbreviated `config.toml` example:

```toml
concurrent = 10

[[runners]]
  name = "shared-build"
  url = "https://gitlab.com"
  token = "glrt-REPLACE_WITH_SHARED_RUNNER_TOKEN"
  executor = "docker"
  limit = 8
  request_concurrency = 4

  [runners.docker]
    image = "alpine:3.21"

[[runners]]
  name = "production-release"
  url = "https://gitlab.com"
  token = "glrt-REPLACE_WITH_RELEASE_RUNNER_TOKEN"
  executor = "docker"
  limit = 2
  request_concurrency = 2

  [runners.docker]
    image = "alpine:3.21"
```

In this example, `concurrent = 10` is the manager's global ceiling. `shared-build` can run up to 8 jobs and `production-release` up to 2 jobs. The runners must be created/assigned with corresponding scopes and tags in GitLab so projects send each job type to the right runner.

This partitions slots with separate caps. Even if the production pool is idle, `shared-build` jobs cannot automatically borrow the two reserved slots because `limit = 8` caps that runner. This allocation suits keeping standby capacity for releases, though it can leave resources idle. If maximizing utilization is preferred, use a shared pool with an appropriate `concurrent` setting and apply routing policies, quotas, or dedicated infrastructure as needed.

Tokens in configuration are authentication credentials. Never commit a `config.toml` containing real tokens to repositories or share configuration logs. Restrict read permissions on config files and use proper secrets management for runner hosts.

## 4. Estimating Concurrency from Resources

Do not set `concurrent` solely from logical CPU count or project count. Estimate the resource consumption of a typical job and reserve headroom for the operating system, runner manager, cache, auxiliary services, and other processes.

For example, a runner machine has 16 logical CPUs and 32 GiB RAM. An average build job uses roughly 2 CPUs and 4 GiB RAM. Theoretical estimates per resource:

\[
C_{CPU} = \left\lfloor \frac{16}{2} \right\rfloor = 8
\]

\[
C_{RAM} = \left\lfloor \frac{32}{4} \right\rfloor = 8
\]

Looking only at CPU and RAM, you might begin testing at 8 jobs. However, you must subtract headroom for the OS, runner manager, and usage spikes. If builds also consume heavy disk I/O or network bandwidth, those resources can become bottlenecks before CPU or RAM.

A general estimation model:

\[
C_{effective} = \min(C_{config}, C_{CPU}, C_{RAM}, C_{disk}, C_{network}, C_{backend})
\]

Here, `C_config` is the cap allowed by `concurrent` and `limit`; the remaining terms are the number of jobs each corresponding resource can sustain at acceptable performance. This is an estimation model to guide measurement, not a performance guarantee formula.

### Measure Load Instead of Guessing

When increasing concurrency, monitor:

- CPU usage and load average on the runner host.
- Available memory, swap usage, and OOM kill events.
- Disk space, read/write throughput, and artifact/cache extraction time.
- Network throughput, image pull times, and dependency download times.
- Job wait time in `pending` compared to actual execution duration.
- Job duration by workload type and retry/failure rate.

If increasing slots causes CPU/RAM to saturate frequently, slows jobs down, or triggers OOM kills, lower concurrency or add resources. If resources remain idle while jobs stay pending, check runner scope, tags, `limit`, `concurrent`, and polling rate before provisioning more machines.

## 5. Allocating Capacity Across Projects

When multiple projects share a runner, one project can spawn many jobs at once and occupy most available slots. GitLab Runner does not turn `tags` into a priority mechanism or per-project fair quota. Tags primarily route jobs to runners carrying those tags; they do not enforce a job quota per project.

There are several ways to organize capacity:

| Organization model | When suitable | Characteristics |
| --- | --- | --- |
| Shared pool | Many projects with similar trust levels and resource profiles | Easy slot utilization, though heavy load from one project can raise wait times for others |
| Group pool | Projects within the same unit needing shared tools and capacity | Bounds scope and helps track load by team |
| Dedicated project runner | Project with heavy workloads, specialized environments, or strict SLAs | Isolates load impact, though resources may sit idle |
| Dedicated release pool | Deployments or signing requiring high availability and restricted access | Reserves slots and isolated environments for critical tasks |

Example organization with three projects:

- `web-portal`: routine lint, unit tests, and builds.
- `data-platform`: heavy data processing jobs consuming high RAM and I/O.
- `payments-production`: production deployment jobs needing private network access.

You can use group or instance runners for standard checks, a dedicated runner pool for data workloads, and a dedicated project runner for production. Assign clear tags for routing:

```yaml
web_tests:
  stage: test
  tags:
    - shared-linux
  script:
    - ./scripts/test-web.sh

data_validation:
  stage: test
  tags:
    - data-large-memory
  script:
    - ./scripts/validate-data.sh

deploy_production:
  stage: deploy
  tags:
    - payments-production
  script:
    - ./scripts/deploy-production.sh
```

The tags in the example must be configured on the corresponding runners. When a job declares multiple tags, a runner must satisfy all of them. Avoid placing the same routing tag on both shared runners and specialized runners when workload separation is desired.

### Per-Runner Limits Are Not Per-Project Quotas

`limit` applies to a runner configuration entry, not to an individual project. If multiple projects share one runner, `limit = 8` caps total jobs for that runner rather than giving 8 slots per project or dividing slots evenly across projects.

If strict per-project limits are required, assign the project to a dedicated runner/pool with its own cap, or enforce quotas at the execution infrastructure layer (such as Kubernetes namespace/resource quotas). Design runner scope and assignment permissions so other projects cannot consume dedicated pools. Do not rely on tags alone as a quota or security control.

## 6. Managing Fan-Out Jobs and Shared Resources

Concurrency demand does not come only from pipeline count. A single job can fan out into multiple child jobs via `parallel` or `parallel:matrix`; DAGs using `needs` also allow more jobs to start earlier. Both can cause sudden spikes in slot demand.

Example using `parallel` to spawn five test jobs:

```yaml
integration_tests:
  stage: test
  parallel: 5
  tags:
    - shared-linux
  script:
    - ./scripts/integration-test.sh
```

When the pipeline reaches this job, GitLab creates five job instances. They need five matching slots to run simultaneously; if the pool has only two free slots, the rest wait. Choose parallelism counts based on execution time, per-instance resource footprint, and runner capacity.

### Using `resource_group` to Lock Shared Resources

Some jobs must not run concurrently because they mutate the same environment or resource, such as two staging deployments. You can use `resource_group`:

```yaml
deploy_staging:
  stage: deploy
  resource_group: staging-environment
  script:
    - ./scripts/deploy-staging.sh
```

Jobs within the same project using the same resource group are serialized to prevent concurrent operations on that resource. `resource_group` is not a total runner concurrency limit and does not create CPU/RAM quotas. Nor is it a cross-project distributed lock; if multiple projects control the same external system, coordination/locking at that system's level is required.

## 7. Runner Autoscaling and Executors

For variable load, autoscaling runner architectures can scale execution environments up or down on demand. For instance, the Kubernetes executor creates a pod per job; effective capacity depends on available cluster resources, pod requests/limits, and namespace quotas. VM-based autoscaling runner models can similarly spin up workers as queues grow.

Autoscaling does not eliminate concurrency limits. The runner manager still caps how many jobs it dispatches, and the cluster or cloud still caps how many pods/machines can be provisioned. Coordinate:

- Job limits at the runner manager.
- Resource requests and limits per job/pod.
- Cluster or namespace quotas for CPU, RAM, and pod count.
- Infrastructure cost limits and scale-out speed.
- Startup times for VMs/pods, image pulls, and dependency caching.

If `concurrent` is set higher than the cluster's allocatable capacity, many jobs may queue at the Kubernetes layer even after GitLab Runner has picked them up. In that case, inspect both runner logs and pod/cluster status to identify where the queue builds up.

## 8. Monitoring and Diagnosing Queues

When pipelines slow down, distinguish jobs waiting for a runner from jobs already running slowly. These two states require different fixes.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Jobs stay pending long with no free runner slots | `concurrent` or `limit` reached ceiling | Check `config.toml`, running job count, and queue depth |
| Jobs stay pending even with idle runner resources | Tag mismatch, disallowed scope, runner paused/offline, or protected mismatch | Check project assignment, tags, status, and protected branch/tag |
| Runner has free slots but picks up jobs slowly | Low `request_concurrency` or long polling delays | Inspect runner logs and request concurrency configuration |
| Jobs start fast but duration grows under heavy load | CPU, RAM, disk, or network contention | Correlate host resource metrics with job durations |
| One project frequently saturates the pool | High pipeline volume or `parallel` generating bursts | Route project to a dedicated pool or allocate separate capacity |
| Job pods stay pending in Kubernetes | Cluster lacks resources or hits quota | Check pod events, requests/limits, and namespace quotas |

Key metrics to track regularly:

- Number of pending jobs and wait time before execution starts.
- Number of running jobs per runner and per pool.
- CPU, RAM, disk, and network utilization of runner hosts or clusters.
- Execution duration by job type and project.
- Rates of job retries, timeouts, OOM kills, and executor initialization errors.

When tuning `concurrent`, `limit`, or runner count, compare comparable pipelines before and after changes. Higher concurrency can shorten queue wait times while lengthening execution duration due to resource contention; the goal is consistently lower total completion time while keeping resource usage safe.

## 9. Capacity Tuning Workflow

Capacity can be tuned using the following cycle:

1. **Measure baseline:** collect pending times, job durations, and resource metrics per pool.
2. **Classify workloads:** separate CPU-bound, memory-bound, I/O-bound, internal-network, and release jobs.
3. **Set initial limits:** configure `concurrent` based on manager/host capacity; set `limit` per runner pool; configure `request_concurrency` for timely polling.
4. **Route workloads:** use runner scope and tags to direct projects/jobs into appropriate pools.
5. **Controlled load testing:** adjust slot counts incrementally while monitoring pending times, job duration, and resource errors.
6. **Tune:** add resources, split pools, reduce `parallel`, or lower concurrency if contention appears.
7. **Review periodically:** update limits as project count, job footprint, or deployment models evolve.

Avoid changing multiple limits simultaneously without baseline measurements. Changing one factor at a time clarifies cause and effect and preserves a safe rollback path.

## Completion Checklist

- [ ] Distinguish `concurrent`, `limit`, and `request_concurrency`.
- [ ] Understand that `concurrent` applies to total jobs in a runner manager and `limit` applies per runner config.
- [ ] Estimate concurrency from CPU, RAM, disk, network, and backend limits.
- [ ] Allocate shared, group, and dedicated runner pools according to workload.
- [ ] Understand that tags route jobs rather than enforcing quotas or priority.
- [ ] Evaluate the impact of `parallel`, DAGs, and `resource_group`.
- [ ] Read pending states and metrics to identify bottlenecks.
- [ ] Adjust capacity based on measurements and re-verify pipeline durations.

By understanding concurrency limits and measuring real capacity, you can balance pipeline speed against cost and stability while reducing the chance of one project degrading shared CI/CD infrastructure for others.
