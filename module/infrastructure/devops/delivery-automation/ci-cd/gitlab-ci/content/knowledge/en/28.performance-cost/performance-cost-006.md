# Allocating CPU, RAM, and Storage by Job Type

This lesson belongs to the **Performance and Cost** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and deployment environments to automate software delivery safely.

Each CI/CD job consumes resources differently. A lint job may finish quickly with little RAM; a compile or container image build job needs CPU and scratch disk space; integration tests may require substantial RAM and accompanying services; a deploy job usually uses little CPU but needs network access and environment permissions. Assigning the same configuration to every job can waste resources on lightweight jobs or starve heavy ones.

Effective resource allocation starts by measuring workloads, identifying executor constraints, and grouping jobs by demand. From there, configure Runner or Kubernetes requests/limits, tune concurrent job counts, manage artifacts/caches, and track actual costs.

After this lesson, you will be able to:

- Classify jobs by CPU, RAM, ephemeral storage, and runtime demands.
- Interpret CPU, memory, disk, and duration metrics to spot bottlenecked jobs.
- Distinguish requested resources (`request`), maximum caps (`limit`), and actual Runner capacity.
- Configure resources for the Kubernetes executor and understand configuration limits of Docker/Shell executors.
- Select Runner tags by resource class and trust level.
- Calculate the impact of parallel jobs, matrices, and concurrency on total resource demand.
- Reduce workspace, artifact, and cache footprint without sacrificing build reproducibility.
- Build a workflow for measuring, tuning, and controlling CI/CD costs.

## 1. Each Job Type Has a Different Resource Profile

Before choosing CPU or RAM values, understand what work a job performs and which resource is the bottleneck.

| Job type | Workload characteristics | Resources typically worth watching |
|---|---|---|
| Lint, formatting, static checks | Runs fast, reads source and parses syntax | Moderate CPU, low-to-moderate RAM, small workspace. |
| Unit tests | Runs multiple test processes or test runners | CPU aligned with parallelism, RAM per worker and fixtures. |
| Application compile/build | Compiles, bundles, produces binaries | CPU and RAM; scratch disk for intermediate files. |
| Container image build | Reads build context, builds layers, compresses image | CPU, RAM, disk/ephemeral storage, and network. |
| Integration tests | Runs app alongside database, broker, or services | RAM for multiple containers, CPU, and scratch storage for logs/data. |
| End-to-end/browser tests | Launches browser, driver, and application | Higher RAM than unit tests, CPU and disk for browser/cache. |
| Security scan/SBOM | Analyzes source, dependencies, or images | RAM and disk depending on repo, image, and vulnerability DB size. |
| Package/publish | Compresses, signs, uploads packages or images | CPU for compression/signing, scratch disk, and network bandwidth. |
| Deploy/stop | Calls cluster/cloud APIs, updates workloads | Usually low CPU/RAM, but needs network, credentials, and scoped permissions. |

These are relative profiles, not fixed quotas. A huge project might cause lint or security scanning to consume more RAM than a small project's build. Measure your own project's workload.

### CPU, RAM, and Storage Are Three Separate Constraints

- **CPU** governs processing speed. When CPU-constrained, jobs slow down due to throttling or CPU contention.
- **RAM** limits how many processes can run simultaneously. Exceeding memory limits can cause containers to be OOMKilled or OS-terminated.
- **Ephemeral storage** holds source checkouts, build outputs, container writable layers, logs, and temp files. Running out of disk fails jobs even when CPU and RAM remain free.
- **Network** impacts dependency downloads, image pulls, and artifact uploads. Too many parallel jobs can bottleneck registries or mirrors.
- **Runner occupancy time** affects availability for new jobs and hourly compute costs.

Do not try to solve every slowness issue by adding CPU. If time is spent downloading dependencies or uploading artifacts, optimize networking, caching, and data volume instead.

## 2. Measure Before Allocating Resources

Do not pick requests/limits by guesswork. Gather data from multiple representative runs:

1. Pick typical jobs across regular pipelines, heavy pipelines, and merge requests.
2. Record execution duration, CPU usage, peak memory, peak disk, and artifact/cache sizes.
3. Note concurrent job counts, Runner/executor types, and container images used.
4. Compare successful jobs, slow jobs, and OOM/disk-full failures.
5. Use percentiles like p50, p90, or p95 to see both typical load and high load instead of averages alone.

Sample measurement table:

| Job | p50 duration | p95 duration | Peak CPU | Peak RAM | Peak scratch disk |
|---|---:|---:|---:|---:|---:|
| `lint` | 35 seconds | 55 seconds | 0.4 cores | 450 MiB | 0.8 GiB |
| `unit_test` | 2 minutes | 4 minutes | 1.6 cores | 1.8 GiB | 1.2 GiB |
| `build_app` | 3 minutes | 7 minutes | 2.8 cores | 3.2 GiB | 4.5 GiB |
| `integration_test` | 5 minutes | 11 minutes | 2.0 cores | 5.5 GiB | 6 GiB |
| `build_image` | 4 minutes | 9 minutes | 3.5 cores | 4.0 GiB | 8 GiB |

These numbers merely illustrate how to structure the table, not GitLab defaults. A job with low peak CPU yet long duration may be waiting on network, disk, or external services; inspect logs and metrics before increasing CPU.

### Reading Bottleneck Signals

| Symptom | Likely areas to check |
|---|---|
| CPU consistently hits limit and duration rises | CPU throttling; check parallelism and request/limit settings. |
| Peak memory approaches limit or job is OOMKilled | Insufficient RAM, too many workers/processes, or memory leaks. |
| Very little disk left, no space left errors | Workspace, image layers, cache, or temporary artifacts too large. |
| Job waits long before starting | Lack of Runner slots, offline Runners, or tags with no matching Runner. |
| Low CPU yet job drags on | Dependency downloads, networking, service readiness, or I/O. |
| Many jobs slow down at the same time | Runner pool or node overloaded; check total concurrency. |

Separate **pending** time (waiting for a Runner) from **running** time (executing). Raising a job's CPU/RAM will not fix pending time caused by missing Runner slots or mismatched tags.

## 3. Distinguishing Requests, Limits, and Available Resources

In container environments, requests and limits mean different things:

- **Request** is the amount of resource declared for the scheduler to place the workload onto a node. In Kubernetes, CPU/memory requests influence node selection and allocatable capacity accounting.
- **Limit** is the maximum cap a container is allowed to consume. CPU may be throttled upon hitting the limit; exceeding the memory limit typically results in OOMKilled.
- **Allocatable** is the node capacity available to workloads after reserving resources for the OS and system daemons.

Requests are not actual usage, and limits are not guaranteed capacity. If requests are too low, nodes can become overcommitted; if limits are too low, jobs get throttled or OOMKilled. If requests are too high, the scheduler may find no suitable node even though workloads rarely use that much.

For example, a node with 8 total vCPUs and 32 GiB RAM does not provide all 8 vCPUs / 32 GiB to jobs. Kubernetes reserves portions for the OS, kubelet, container runtime, and daemons; plan against allocatable capacity.

### Calculating Total Concurrent Load

If a pool runs N jobs concurrently and each job has identical CPU/RAM requests:

\[
CPU_{requests,total}=N\times CPU_{request}
\]

\[
Memory_{requests,total}=N\times Memory_{request}
\]

For instance, 6 jobs each requesting 1.5 CPU and 2 GiB RAM require 9 CPU and 12 GiB RAM in total requests. If the node pool has only 8 allocatable CPUs left, the scheduler cannot schedule all 6 jobs simultaneously; some jobs wait or the pool must scale.

With multiple job types:

\[
CPU_{total}=\sum_i N_i\times CPU_{request,i}
\]

\[
Memory_{total}=\sum_i N_i\times Memory_{request,i}
\]

This is a capacity-planning calculation for concurrent load. Leave headroom for daemons, system pods, bursts, caches, and other cluster workloads. Do not treat summed limits as guaranteed node capacity; scheduling primarily evaluates requests.

## 4. Allocating Resources by Job Type with the Kubernetes Executor

When GitLab Runner uses the Kubernetes executor, each job runs inside a pod. The Runner can configure requests/limits for the build container, helper container, and service containers. Defaults and allowed override caps are configured in the Runner's `config.toml`.

Common CI/CD variables used to request resources for the build container:

| Variable | Meaning |
|---|---|
| `KUBERNETES_CPU_REQUEST` | CPU request for the build container. |
| `KUBERNETES_CPU_LIMIT` | CPU limit for the build container. |
| `KUBERNETES_MEMORY_REQUEST` | Memory request for the build container. |
| `KUBERNETES_MEMORY_LIMIT` | Memory limit for the build container. |
| `KUBERNETES_EPHEMERAL_STORAGE_REQUEST` | Ephemeral storage request. |
| `KUBERNETES_EPHEMERAL_STORAGE_LIMIT` | Ephemeral storage limit. |

In Kubernetes, CPU can be expressed in cores or millicores: `1` equals one CPU, `500m` equals half a CPU. Memory and ephemeral storage commonly use `Mi`/`Gi` (mebibytes/gibibytes); keep units consistent when comparing requests, limits, and metrics.

Override variables take effect only when the Runner is configured to permit overwrites and values stay within administrative caps. Not every project should be allowed to request arbitrary resources.

Example Runner configuration in `config.toml` (abbreviated):

~~~toml
[[runners]]
  name = "kubernetes-ci"
  executor = "kubernetes"

  [runners.kubernetes]
    namespace = "gitlab-runners"
    cpu_request = "500m"
    cpu_limit = "2"
    memory_request = "1Gi"
    memory_limit = "4Gi"
    ephemeral_storage_request = "2Gi"
    ephemeral_storage_limit = "8Gi"

    cpu_request_overwrite_max_allowed = "4"
    cpu_limit_overwrite_max_allowed = "8"
    memory_request_overwrite_max_allowed = "8Gi"
    memory_limit_overwrite_max_allowed = "16Gi"
    ephemeral_storage_request_overwrite_max_allowed = "20Gi"
    ephemeral_storage_limit_overwrite_max_allowed = "30Gi"
~~~

This is an illustrative example; verify field names against your GitLab Runner version and executor setup. The `*_overwrite_max_allowed` fields cap the maximum values jobs can override. Do not set caps higher than cluster capacity or namespace quotas.

Jobs can request appropriate profiles:

~~~yaml
lint:
  stage: test
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "250m"
    KUBERNETES_CPU_LIMIT: "1"
    KUBERNETES_MEMORY_REQUEST: "512Mi"
    KUBERNETES_MEMORY_LIMIT: "1Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "1Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "2Gi"
  script:
    - npm run lint

build:
  stage: build
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "2"
    KUBERNETES_CPU_LIMIT: "4"
    KUBERNETES_MEMORY_REQUEST: "3Gi"
    KUBERNETES_MEMORY_LIMIT: "6Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "5Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "10Gi"
  script:
    - npm ci
    - npm run build
~~~

This example requests a larger build container than lint. The Runner must permit overwrites up to those thresholds, and the cluster must have enough allocatable capacity/quota. If overwrites are disabled on the Runner, variables will not alter the pod's actual requests/limits.

### Helper and Service Container Resources

A Kubernetes job pod can include a build container, a helper container, and service containers. The helper typically handles source cloning, caching, and artifacts; services might be a database, Redis, or message broker. Therefore, increasing only the build container's memory may not resolve pod OOM failures if the helper or a service container is the one hitting its limit.

When a job runs multiple services:

- Estimate total requests/limits across all containers in the pod.
- Configure service resource requests/limits where the Runner supports and allows overrides.
- Limit the number of concurrent services.
- Clean up unnecessary test data and logs.
- Check pod events to identify which container was OOMKilled or exceeded ephemeral storage.

## 5. Docker Executor: Configuring Resources at the Runner

With the Docker executor, CPU/RAM limits for job containers are typically managed in Runner configuration, for example:

~~~toml
[[runners]]
  name = "docker-medium"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    cpus = "2"
    memory = "4g"
    memory_swap = "4g"
    memory_reservation = "2g"
~~~

Docker executor settings apply per Runner/runner instance configuration rather than as universal CI YAML variables where any job sets arbitrary CPU and memory limits. To offer distinct resource tiers, register separate Runners with different configurations and select them via tags:

~~~yaml
lint:
  tags:
    - docker-small
  script:
    - ./ci/lint.sh

integration_test:
  tags:
    - docker-large
  script:
    - ./ci/integration-test.sh
~~~

Tags merely route jobs to Runners carrying matching tags. They do not enforce quotas on their own; administrators must configure actual resources on each Runner and control who is allowed to use that Runner.

### Shell Executor

The Shell executor runs jobs directly on the Runner host. There is no per-job container isolation automatically capping CPU/RAM. Jobs can contend for CPU, memory, disk, and processes on the same host.

When using the Shell executor:

- Prefer dedicated hosts for CI workloads.
- Use OS-level controls such as cgroups/systemd or equivalent mechanisms to constrain workloads.
- Separate Runners by trust level and resource demand.
- Avoid running untrusted fork code on hosts holding credentials or sensitive data.
- Monitor host disk, process counts, file descriptors, and memory.

## 6. Choosing Runner Tags by Resource Class

A straightforward way to allocate workloads is defining a small set of Runner classes:

| Tag | Job group | Suggested profile |
|---|---|---|
| `ci-small` | Lint, formatting, metadata checks | Low CPU/RAM, short duration. |
| `ci-medium` | Unit tests, small packages | Moderate CPU/RAM, standard workspace. |
| `ci-large` | Heavy compilation, browser tests, image builds | High CPU/RAM, large ephemeral storage. |
| `ci-deploy` | Deploy/stop and API calls | Low compute, controlled network and credentials. |

Example:

~~~yaml
stages:
  - validate
  - test
  - build
  - deploy

lint:
  stage: validate
  tags: [ci-small]
  script:
    - ./ci/lint.sh

unit_test:
  stage: test
  tags: [ci-medium]
  script:
    - ./ci/unit-test.sh

build_image:
  stage: build
  tags: [ci-large]
  script:
    - ./ci/build-image.sh

deploy_staging:
  stage: deploy
  tags: [ci-deploy]
  script:
    - ./ci/deploy-staging.sh
~~~

Design tags around both resource needs and trust boundaries. A Runner with deployment privileges should not serve as the default Runner for every job. Privileged Runners or Runners with production access should be protected and accept jobs only from authorized refs/jobs.

If a job specifies multiple tags, a Runner must satisfy all required tags per GitLab's matching rules. Keep naming clear and avoid creating overlapping tags that make job routing hard to predict.

## 7. Concurrency and Parallel Jobs Multiply Total Resource Demand

One job's resource footprint is not the entire pipeline cost. When using `parallel`, `parallel:matrix`, or running multiple pipelines concurrently, active job counts can surge quickly.

Example:

~~~yaml
test_matrix:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        DATABASE: ["postgres", "mysql", "redis"]
  script:
    - ./ci/test.sh
~~~

This matrix spawns 6 jobs. If each job requests 1 CPU and 2 GiB RAM, peak requests for this group reach 6 CPUs and 12 GiB RAM when all run simultaneously. You must still account for build jobs, service containers, other pipelines, and system workloads.

### Capping Concurrent Jobs

Control layers can include:

- `concurrent` in GitLab Runner config: caps total concurrent jobs across all runner entries in that Runner process.
- `limit` per runner entry: caps concurrent jobs for an individual runner configuration.
- Kubernetes node capacity and namespace `ResourceQuota`: caps actual cluster workload.
- Autoscaling: adds/removes Runners or nodes based on queue depth and load.
- `parallel` / `parallel:matrix`: controls how many jobs a pipeline definition creates.

Raising `concurrent` does not create extra CPU or RAM. If job counts exceed pool capacity, jobs slow down due to resource contention or sit pending because the scheduler cannot place pods.

### Avoiding Redundant Pipelines

Both branch and merge request pipelines can trigger for the same commit if workflow rules are not designed to prevent duplication. Use `workflow:rules` to create only the pipeline sources you need. For jobs safe to cancel on new commits, consider `interruptible: true` paired with auto-canceling redundant pipelines per project policy.

`resource_group` serializes jobs acting on the same logical resource, such as deploying to staging. It is not a general CPU/RAM cap and does not replace Runner concurrency or quotas.

## 8. Workspace, Artifact, and Cache Storage

CI/CD storage spans several distinct areas:

1. **Workspace**: source checkout, build files, test outputs, and scratch data.
2. **Container writable layer**: files written inside the job container.
3. **Ephemeral storage**: workspace, logs, `emptyDir`, and container layers on Kubernetes nodes.
4. **Cache**: dependencies or data reused across jobs/pipelines.
5. **Artifacts**: outputs passed downstream or retained after a job.
6. **Registry/package storage**: container images, package versions, and layers.

Do not confuse `artifacts:expire_in` with Runner disk limits. Artifacts may live in object storage or GitLab storage, yet the job still needs local scratch disk to produce and archive them.

### Shrinking Checkout Size

If a project has a large Git history and jobs do not need full commit ancestry, use shallow cloning:

~~~yaml
variables:
  GIT_DEPTH: "20"
~~~

Reduce depth only when scripts do not rely on deep history, old tags, or commands like `git describe` reaching distant commits. Certain versioning and release tools require full history; test before applying.

### Upload Only Needed Files

~~~yaml
build:
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    exclude:
      - dist/**/*.map
      - dist/**/*.tmp
    expire_in: 7 days
~~~

Do not upload the entire workspace if only `dist/` is required. Exclude temporary files, debug dumps, dependency directories, and sensitive data from artifacts. Keep source maps if your debugging/release workflow needs them; base exclusions on real needs.

### Use Caching Intentionally

~~~yaml
cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
~~~

Dependency caching cuts repeated package downloads. Tie cache keys to lockfiles so caches stay separated when dependencies change. Avoid caching `node_modules` by default if environments or runtime versions differ; caching package manager download stores is generally more portable.

When multiple jobs share a cache, designate one job to update the cache with `pull-push` and set remaining jobs to `pull`. This prevents multiple jobs from concurrently uploading the same cache archive.

### Estimating Artifact Storage

If each pipeline produces A GiB of artifacts, with P pipelines per day and R days of retention, rough raw storage is:

\[
Storage \approx A\times P\times R
\]

For instance, 0.8 GiB/pipeline at 25 pipelines/day with 14-day retention requires roughly 280 GiB before accounting for compression, deduplication, and storage overhead. This is a budgeting estimate, not an exact billing forecast.

Review `expire_in`, retained package versions, stale image tags, and registry cleanup policies. Never purge artifacts needed for releases, audits, or rollbacks before the agreed retention period ends.

## 9. Improving Speed Without Over-Provisioning Resources

A job can run faster by eliminating wasted work or wait time rather than throwing CPU/RAM at it.

| Problem | Optimization approach |
|---|---|
| Repeated dependency downloads | Use package manager caches, internal mirrors, and deterministic lockfiles. |
| Rebuilding across multiple stages | Define clear artifacts and pass outputs via `needs:artifacts`. |
| Pipeline waits on a long stage despite ready jobs | Use `needs` for true dependencies so jobs start early. |
| Multiple test jobs loading identical datasets | Optimize fixtures or shared services; avoid re-downloading large datasets. |
| Oversized container build context | Use `.dockerignore`, `COPY` only needed files, and optimize layers. |
| Large images | Pick lean base images, strip build tools from runtime images, clean package caches. |
| Duplicate pipelines running | Configure `workflow:rules` and auto-cancel policies. |
| Slow artifact uploads | Store only necessary outputs, compress sensibly, place storage/network near Runners. |
| Jobs stuck pending | Tune capacity/autoscaling or tag routing rather than raising job limits. |

### Using `needs` to Reduce Wait Time

~~~yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths: [dist/]

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_test
      artifacts: false
  script:
    - ./ci/package.sh dist/
~~~

`needs` lets the package job start once declared dependencies succeed without waiting for unrelated jobs in the test stage. However, never drop mandatory test dependencies just to shave minutes off the pipeline.

## 10. Estimating Compute Costs

CI/CD cost depends on your infrastructure pricing model: vCPU-hours, memory-hours, node-hours, storage, network egress, or platform CI minutes. One internal cost-attribution model multiplies allocated resources by runtime:

\[
CPU\ hours=\sum_j CPU_{allocated,j}\times RuntimeHours_j
\]

\[
Memory\ GiB\ hours=\sum_j Memory_{allocated,j}\times RuntimeHours_j
\]

For example, a job allocated 2 vCPUs and 4 GiB RAM running for 10 minutes consumes:

- Allocated CPU consumption: 2 × 10/60 = 0.333 vCPU-hours.
- Allocated memory: 4 × 10/60 = 0.667 GiB-hours.

This is a normalized attribution metric, not necessarily how a cloud provider bills you. With Kubernetes autoscaling, billing may reflect node lifetime rather than summed pod requests. With fixed Runner VMs, costs accrue even when no jobs run.

### Attributing Costs by Team or Group

Attach traceable metadata to jobs/pipelines:

- Project ID/path.
- Runner or runner class.
- Job name and stage.
- Pipeline source.
- Commit/ref.
- Duration and status.
- CPU/memory requests, peak usage, and disk usage where metrics are available.
- Artifact/cache bytes.

Aggregate by project, job group, or team to locate the largest consumers of compute and storage. Do not attribute cost by job count alone: one 15-minute container image build consumes far more resources than dozens of few-second lint jobs.

## 11. Example Resource Allocation by Job Class

The example below uses the Kubernetes executor with overwrites enabled. Values are illustrative starting points; adjust after measuring and verifying quotas.

~~~yaml
stages:
  - validate
  - test
  - build
  - publish

lint:
  stage: validate
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "250m"
    KUBERNETES_CPU_LIMIT: "1"
    KUBERNETES_MEMORY_REQUEST: "512Mi"
    KUBERNETES_MEMORY_LIMIT: "1Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "1Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "2Gi"
  script:
    - ./ci/lint.sh

unit_test:
  stage: test
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "1"
    KUBERNETES_CPU_LIMIT: "2"
    KUBERNETES_MEMORY_REQUEST: "2Gi"
    KUBERNETES_MEMORY_LIMIT: "3Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "2Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "4Gi"
  script:
    - ./ci/unit-test.sh

build:
  stage: build
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "2"
    KUBERNETES_CPU_LIMIT: "4"
    KUBERNETES_MEMORY_REQUEST: "4Gi"
    KUBERNETES_MEMORY_LIMIT: "6Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "5Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "10Gi"
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

publish:
  stage: publish
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "500m"
    KUBERNETES_CPU_LIMIT: "1"
    KUBERNETES_MEMORY_REQUEST: "1Gi"
    KUBERNETES_MEMORY_LIMIT: "2Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "2Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "4Gi"
  needs:
    - job: build
      artifacts: true
  script:
    - ./ci/publish.sh dist/
~~~

Here `build` requests more CPU/RAM than `lint` and `publish` because it compiles and generates outputs. `publish` still needs disk to receive artifacts and package/upload them. All jobs share the same Runner tag; the Runner must permit resource overrides with high enough caps. In organizations requiring trust isolation, `publish` can be routed to a separate protected Runner.

## 12. Sizing and Tuning Workflow

When rolling out resource allocation into operations:

1. **Inventory jobs:** group into lint, test, build, scan, package, and deploy.
2. **Measure baseline:** collect duration, peak CPU, peak memory, peak disk, and artifact/cache sizes.
3. **Identify executor:** Docker, Kubernetes, or Shell; know whether resources are configured at the Runner or job level.
4. **Set requests:** reflect typical demand so the scheduler places workloads reliably.
5. **Set limits:** protect nodes/hosts from runaway jobs while allowing reasonable bursts.
6. **Tune concurrency:** sum concurrent job requests against Runner/node pool capacity.
7. **Separate resource classes:** route small, medium, large, and deploy jobs to appropriate Runners.
8. **Manage storage:** shrink checkouts/build contexts, tighten artifact paths, retention, and cache keys.
9. **Test changes:** compare p50/p95 durations, pending times, OOMs, throttling, and disk pressure.
10. **Adjust incrementally:** modify one job group at a time, observe impact, and keep config rollback easy.
11. **Track costs:** aggregate compute/storage/network by project and job category.

Do not raise CPU, RAM, and concurrency simultaneously before identifying the bottleneck. Changing one variable at a time isolates root causes and avoids higher bills with no speedup.

## 13. Self-Check

**Scenario 1:** A build job normally takes 6 minutes but recently jumped to 12 minutes. CPU utilization is low while dependency network downloads are high. Should you raise the CPU limit first?

Answer: Not yet. The data suggests the job may be waiting on dependency downloads. Inspect registries/mirrors, package manager caches, and networking before raising CPU.

**Scenario 2:** A job's Kubernetes pod is OOMKilled even though CPU usage is low. Which resources need adjustment?

Answer: Inspect peak memory and which container hit OOM. You can raise memory request/limit within Runner-allowed caps, reduce worker counts, or lower in-memory data retention. More CPU will not fix out-of-memory errors.

**Scenario 3:** A Runner pool has 8 allocatable CPUs. A pipeline spawns 8 jobs, each requesting 2 CPUs. What happens?

Answer: Total requests equal 16 CPUs, exceeding the 8-CPU capacity. Kubernetes can schedule only a subset of jobs; the rest sit pending until resources free up or workloads finish.

**Scenario 4:** A team increases Runner `concurrent` from 4 to 12 without changing the node pool. Why might pipelines become slower?

Answer: More jobs compete for the same CPU, memory, and disk; pods may stay pending or suffer CPU throttling/OOM. Increasing concurrency does not create more compute capacity.

**Scenario 5:** A deploy job needs little CPU yet often fails due to running out of disk. What should you inspect?

Answer: Downloaded artifacts, checked-out workspaces, container writable layers, caches, logs, and node ephemeral storage. Reduce downloaded/retained files or increase ephemeral storage appropriately.

**Scenario 6:** Multiple jobs share a cache and all upload the cache archive at the end of execution. What is the right way to cut overhead?

Answer: Designate one job to update the cache with `pull-push`; configure the remaining jobs to read-only `pull`. Key caches by lockfiles and never store secrets in cache.

Allocating CPU, RAM, and storage by job type aligns Runner resources with workload demand while reducing pending jobs, OOMs, and disk pressure. Real measurements, executor-aware configuration, concurrency math, and artifact/cache hygiene work together to boost performance while keeping costs under control.

## References

- [GitLab Runner: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Runner: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Runner configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab CI/CD: Parallel jobs](https://docs.gitlab.com/ci/jobs/job_control/#parallelize-large-jobs)
- [GitLab CI/CD: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [Kubernetes: Resource management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes: Resource quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)