# The Kubernetes Executor and Pod Resources

GitLab Runner can use the Kubernetes executor to run each CI/CD job inside a Kubernetes Pod. When receiving a job, the Runner communicates with the Kubernetes API to create a pod, monitor execution, stream logs and status back to GitLab, and then clean up the pod per configuration. This approach leverages Kubernetes scheduling and scaling capabilities while creating a separate environment per job.

To operate reliably, you must understand which containers a pod holds, how resources are allocated to each container, how Kubernetes selects a node, and what data remains after a job finishes. CPU, memory, and ephemeral storage settings directly impact scheduling, job speed, and the risk of throttling, `OOMKilled`, or eviction.

## 1. Execution Flow of the Kubernetes Executor

The Kubernetes executor has two components to distinguish:

- **GitLab Runner manager**: the Runner process that registers with GitLab, picks up jobs, and calls the Kubernetes API to create, monitor, or delete pods. The manager typically runs in its own pod or on a host with cluster access.
- **Job pod**: the pod created for a specific job. Containers inside the pod perform checkout, run scripts, handle artifacts/caches, and provide auxiliary services.

```mermaid
flowchart TD
    G["GitLab: job pending"] --> R["GitLab Runner manager"]
    R -->|Kubernetes API| K["Kubernetes scheduler"]
    K --> N["Suitable node"]
    N --> P["Job pod"]
    P --> B["Build container: script"]
    P --> H["Helper container: Git, artifacts, cache"]
    P --> S["Service containers: database, broker..."]
    B --> O["Exit code and logs"]
    H --> A["Artifacts/cache"]
    O --> R
    A --> R
    R --> G
    R -->|Delete pod after job| P
```

General flow:

1. GitLab queues a job and the Runner manager picks up a matching job.
2. The Runner manager sends a pod creation request to the Kubernetes API in the configured namespace.
3. The Kubernetes scheduler finds a node that satisfies requests, node selectors, affinity, tolerations, quotas, and other constraints.
4. The pod starts the required containers. The build container executes scripts; the helper container handles GitLab Runner operations; service containers provide auxiliary services if declared by the job.
5. The Runner monitors pod and container statuses, collects logs, handles artifacts/cache, and reports results back to GitLab.
6. When the job finishes, the Runner cleans up pod resources per configuration.

Normally, each job gets its own pod. Two jobs in the same pipeline can run on different pods, and even on different nodes. Therefore, do not assume the filesystem, processes, or shell variables from an earlier job persist into a subsequent job.

## 2. Containers Inside a Job Pod

A job pod typically includes the following container groups:

| Container | Role | Example |
|---|---|---|
| Build container | Runs `before_script`, `script`, and the primary execution of the job. | `node:22-alpine` image to install dependencies and run tests. |
| Helper container | Assists the Runner with source checkout, artifacts, caching, and internal tasks. | Helper image compatible with the GitLab Runner version. |
| Service container | Provides auxiliary services declared in the job. | PostgreSQL, Redis, or services required for integration tests. |

Containers in the same pod share the pod's network namespace. With the Kubernetes executor, the build container normally reaches service containers via `localhost` and the service port; make sure to use the exact port the service listens on. Containers do not automatically share filesystems. Only mutually mounted volumes create shared file areas across containers.

### Build Container

The build container uses the image declared in the job or the Runner's default configuration:

```yaml
integration_tests:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm run test:integration
```

The image determines available tools, system libraries, and the command environment. Choose an image tailored to the application, pin specific versions, and avoid `latest` tags when reproducibility is required. The Runner must be able to reach the registry to pull the image; for private registries, configure credentials securely.

### Helper Container

The helper container performs the operations the Runner needs to prepare the workspace and exchange data with GitLab. The helper image version must be compatible with both GitLab Runner and the node architecture. Generally, let the Runner choose the matching helper image and customize it only when there is a clear requirement and compatibility has been verified.

### Service Containers

Jobs can declare services such as a database or message broker:

```yaml
integration_tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DATABASE_HOST: localhost
  script:
    - npm ci
    - npm run test:integration
```

This example assumes the project has securely declared the CI/CD variable `CI_TEST_DB_PASSWORD` with an appropriate value. Never store real passwords in the repository. The job must wait for the database to be ready before running tests; container startup does not always mean the service is accepting connections yet. Use a health check command or a bounded wait loop.

## 3. Requests and Limits: How Kubernetes Allocates Resources

Kubernetes uses **resource requests** and **resource limits** to schedule pods and bound container resource consumption.

- **Request** is the amount of resources a container requests. The scheduler uses requests to evaluate whether a node has enough capacity to host the pod.
- **Limit** is the maximum amount a container is allowed to use for limitable resources.

Common units:

| Resource | Example | Meaning |
|---|---|---|
| CPU | `100m`, `500m`, `1` | `1000m` equals 1 CPU; `500m` equals half a CPU. |
| Memory | `128Mi`, `512Mi`, `2Gi` | Memory capacity in binary units. |
| Ephemeral storage | `512Mi`, `2Gi` | Temporary storage capacity on the node for the container/pod. |

### CPU Request and CPU Limit

The CPU request influences where a pod is placed on a node. If the request exceeds available capacity, the pod can remain `Pending` with an unschedulable status.

The CPU limit caps the CPU time a container can consume. When a container needs more CPU than its limit, Kubernetes can throttle CPU usage. The job continues running, but more slowly—especially for compilation, parallel tests, or heavy data processing.

### Memory Request and Memory Limit

The memory request is used by the scheduler to pick a node. The memory limit sets a memory ceiling for the container. If a process exceeds this limit, the kernel may terminate the process and the container typically shows the `OOMKilled` status.

Unlike CPU, exceeding a memory limit usually kills the process rather than merely slowing it down. Setting memory limits too low can cause sudden job failures; setting them too high reduces how many pods fit on a node and increases cluster-wide resource exhaustion risks.

### Ephemeral Storage

Ephemeral storage is temporary node storage used for writable container layers, logs, and temporary volumes such as `emptyDir`. Requests affect scheduling; limits help control consumption. When a pod or node exceeds temporary storage thresholds, Kubernetes can evict the pod.

Frontend build jobs, dependency unpacking, or tasks generating large intermediate files can consume substantial ephemeral storage even when CPU and memory remain sufficient. Monitor workspace size, logs, and temp directories when investigating evicted pods.

## 4. Allocating Resources for Build, Helper, and Service Containers

A pod can contain multiple containers, and each container group can have separate requests/limits configured. The Runner supports general settings for the build container alongside dedicated settings for helper and service containers.

Example configuration in GitLab Runner's `config.toml`:

```toml
[[runners]]
  name = "kubernetes-ci"
  url = "https://gitlab.example.com"
  token = "REDACTED_RUNNER_AUTH_TOKEN"
  executor = "kubernetes"

  [runners.kubernetes]
    namespace = "ci-jobs"
    image = "alpine:3.20"
    cpu_request = "250m"
    cpu_limit = "1"
    memory_request = "256Mi"
    memory_limit = "1Gi"
    ephemeral_storage_request = "512Mi"
    ephemeral_storage_limit = "2Gi"
    helper_cpu_request = "100m"
    helper_cpu_limit = "500m"
    helper_memory_request = "128Mi"
    helper_memory_limit = "512Mi"
    service_cpu_request = "100m"
    service_cpu_limit = "500m"
    service_memory_request = "128Mi"
    service_memory_limit = "512Mi"
    privileged = false
```

The values above are starting examples only. Measure actual usage of your jobs, helpers, and services to pick fitting requests/limits. The token in the example is a placeholder; never commit real tokens or config files containing credentials to a repository.

### Overriding Resources per Job

In some environments, administrators want heavier jobs to use more resources than standard jobs. The Kubernetes executor supports job variables such as:

```yaml
variables:
  KUBERNETES_CPU_REQUEST: "500m"
  KUBERNETES_CPU_LIMIT: "1"
  KUBERNETES_MEMORY_REQUEST: "512Mi"
  KUBERNETES_MEMORY_LIMIT: "1Gi"
```

These variables only take effect when the Runner administrator enables overrides and sets corresponding maximum bounds in Runner configuration—for example `cpu_request_overwrite_max_allowed`, `cpu_limit_overwrite_max_allowed`, `memory_request_overwrite_max_allowed`, and `memory_limit_overwrite_max_allowed`. Otherwise, values supplied by the job may be ignored. Override limit policies prevent a job from requesting resources beyond the runner's or namespace's budget.

Resource override variables for helper/service containers have separate names and configuration requirements. When needed, verify against your deployed GitLab Runner version and allow only overrides appropriate for the workload.

## 5. How Kubernetes Selects a Node to Run a Pod

A pod is scheduled only when a node satisfies its resource requirements and scheduling constraints. Beyond requests, the Runner can configure attributes such as:

- `node_selector`: selects only nodes with matching labels, such as nodes dedicated to CI workloads.
- Node affinity: expresses more flexible node selection conditions, either required or preferred.
- Tolerations: allows pods to be scheduled onto nodes carrying matching taints.
- Namespace resource quotas and limit ranges: constrain total resources or set defaults within a namespace.
- Image pull secrets and registry access permissions: affect image pulling once the pod is scheduled.

Example node selector in `config.toml`:

```toml
[runners.kubernetes.node_selector]
  "kubernetes.io/os" = "linux"
  "workload" = "ci"
```

This node selector requires a node carrying both matching labels. If no node in the cluster satisfies them, the pod stays `Pending`. If a matching node exists but lacks enough CPU or memory to meet requests, the pod cannot be scheduled either.

### Impact of Concurrency

When many jobs run concurrently, each pod consumes a portion of node resources. If a runner permits too many concurrent jobs, total requests can exceed cluster capacity, leaving jobs queued in `Pending` state. Conversely, setting concurrency too low can leave runner capacity underutilized.

Set concurrency based on expected total pod requests and node pool capacity. When increasing concurrent jobs, monitor CPU, memory, ephemeral storage, scheduler wait times, and namespace quota limits.

## 6. Isolation and Access Permissions in the Kubernetes Executor

Running each job in its own pod helps bound the job's processes and filesystem to the pod lifecycle. Still, a pod is not an absolute security boundary like a virtual machine. Containers still share the node kernel; containers in the same pod share a network namespace and may share mounted volumes.

### Two Different Service Accounts

When designing permissions, distinguish between:

1. **Runner manager identity**: used to call the Kubernetes API to create, monitor, and delete pods and related resources. This identity needs sufficient RBAC permissions in the managed namespace.
2. **Job pod service account**: the identity used by processes inside the job when calling the Kubernetes API or in-cluster services. Jobs normally do not need cluster admin rights; grant least-privilege permissions only if the workload genuinely needs Kubernetes access.

Never grant `cluster-admin` to job pods just to make a pipeline work. If a deployment job needs cluster access, provide a dedicated service account scoped strictly to the required namespace and resource types.

### Reducing Container Privileges

For standard workloads, prefer:

- Not running containers in privileged mode unless genuinely needed.
- Not mounting the node's Docker socket into job pods.
- Running as a non-root user when supported by the image and tools.
- Restricting Linux capabilities and filesystem write permissions.
- Not mounting sensitive secrets or volumes into every job.
- Separating runners/namespaces between trusted and untrusted workloads when security requirements differ.
- Controlling allowed images, reachable registries, and credential lifetimes.

Docker-in-Docker or operations requiring special privileges may demand privileged mode depending on architecture. This is an exception that expands risk surface; carefully evaluate which runners may pick up such jobs and never share them with untrusted workloads.

## 7. Workspace, Volumes, and Data After Pod Termination

A job's workspace typically resides in the pod filesystem or a volume mounted by the Runner. When the pod is deleted, data existing only in the temporary filesystem layer or `emptyDir` is lost with the pod.

Select storage mechanisms by purpose:

| Mechanism | Lifecycle and Purpose |
|---|---|
| Container writable layer | Temporary data for the container's lifetime; lost when the container is deleted. |
| `emptyDir` | Temporary volume lasting for the pod's lifetime; suitable for sharing data between containers in the same pod. |
| PersistentVolumeClaim (PVC) | Volume that can persist across multiple pods per storage policy; requires access and lifecycle management. |
| GitLab artifacts | Stores job outputs for download or transfer to other jobs per artifact configuration. |
| GitLab cache | Reuses dependencies or regenerable data across runs. |
| Object storage or registry | Stores build packages, images, and data shared beyond the pod lifecycle. |

Do not rely on a pod's working directory to pass files between two jobs. Declare `artifacts` for required outputs, `cache` for regenerable data, or appropriate external storage/registries for longer-lived data.

Example saving build output:

```yaml
build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Artifacts are stored by GitLab per instance/project settings regardless of whether the build pod still exists. Caches are meant for speedup and should not serve as the sole copy of data required for release.

## 8. Pipeline Example Running on the Kubernetes Executor

The following example combines runner tags, images, services, job resource variables, and artifacts:

```yaml
stages:
  - verify
  - build

integration_tests:
  stage: verify
  image: node:22-alpine
  tags:
    - kubernetes
  services:
    - name: postgres:16-alpine
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DATABASE_HOST: localhost
    KUBERNETES_CPU_REQUEST: "500m"
    KUBERNETES_CPU_LIMIT: "1"
    KUBERNETES_MEMORY_REQUEST: "512Mi"
    KUBERNETES_MEMORY_LIMIT: "1Gi"
  script:
    - npm ci
    - npm run test:integration
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week

build_app:
  stage: build
  image: node:22-alpine
  tags:
    - kubernetes
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Assumptions in this example:

- A Runner is registered with the `kubernetes` tag, uses the Kubernetes executor, and the administrator allows job-level resource overrides.
- The namespace has sufficient quota and node pool capacity for the build container, helper container, and PostgreSQL service.
- The CI/CD variable `CI_TEST_DB_PASSWORD` is configured securely.
- The test script writes reports into the `reports/` directory.
- The repository contains `package-lock.json` and corresponding npm scripts.

Each job creates a separate pod. `integration_tests` includes the PostgreSQL service; `build_app` creates another pod with its own resource settings. Artifacts are the mechanism that preserves results after pods terminate.

## 9. Choosing Requests/Limits by Workload

Avoid giving every job identical resource settings. Start by measuring and classifying workloads:

| Job Type | Characteristics | How to Size Resources |
|---|---|---|
| Lint or formatting checks | Low CPU and memory, short duration. | Moderate requests; limits high enough for large repos without monopolizing nodes. |
| Unit tests | May spike CPU when running in parallel; memory depends on runtime and test suite. | Measure peak memory; set CPU requests high enough for scheduler capacity allocation. |
| Build/compile | Often needs higher CPU and ephemeral storage. | Check CPU throttling duration, workspace size, and intermediate files. |
| Integration tests | Require additional service containers such as databases or brokers. | Include service container requests/limits in total pod resource calculations. |
| Security scans or large analysis | May consume high memory and create many temp files. | Watch for `OOMKilled` and ephemeral storage eviction; split runner pools if needed. |

A practical process:

1. Run a representative workload and record CPU, memory, and ephemeral storage usage per container.
2. Choose requests sufficient for the scheduler to place the pod onto a suitable node.
3. Set limits based on reasonable peak usage and namespace budget.
4. Run multiple jobs concurrently to inspect total requests and node pool impact.
5. Tune based on logs, metrics, and pod states rather than blindly raising limits on failure.

## 10. Troubleshooting Pod and Resource Errors

When a job is pending or fails, check pod statuses and Kubernetes events before modifying `script`.

| Symptom | Common Causes | Investigation Focus |
|---|---|---|
| Pod `Pending` | Insufficient CPU/memory for requests, unmatched node selector, missing toleration for taint, exceeded quota. | Check pod events, node capacity, requests, and namespace quotas. |
| `ImagePullBackOff` or `ErrImagePull` | Wrong image name/tag, unreachable registry, missing image pull secret. | Check image reference, registry credentials, and pull permissions. |
| Container `OOMKilled` | Memory exceeded limit or node under memory pressure. | Check container status, memory metrics, and adjust request/limit appropriately. |
| Pod `Evicted` | Node resource pressure or ephemeral storage exceeded. | Check pod events, node disk space, logs, and temporary workspace usage. |
| Job runs unusually slow | CPU throttling, overloaded node, or slow image pull. | Check CPU usage/throttling, node utilization, and image pull duration. |
| Pod creation failed with `Forbidden` | Runner manager lacks RBAC permissions in the namespace. | Check the manager's service account and Role/RoleBinding. |
| Job cannot access Kubernetes API | Job pod's service account lacks permissions or token mounting is disabled by config. | Check pod service account, RBAC, and token automount policy. |
| Job cannot find service | Incorrect host, port, readiness, or service config. | Check service container, logs, and connectivity within the pod's network namespace. |

When cluster access is available, common diagnostic commands include:

```bash
kubectl get pods -n ci-jobs
kubectl describe pod <job-pod> -n ci-jobs
kubectl get events -n ci-jobs --sort-by=.lastTimestamp
kubectl logs <job-pod> -n ci-jobs -c build
kubectl top pod <job-pod> -n ci-jobs --containers
```

Actual container names may vary depending on Runner configuration and version. `kubectl describe pod` along with Events usually reveals why the scheduler could not place a pod or why kubelet terminated a container.

## 11. Common Misconceptions

- **Confusing the Runner manager with the job pod**: the manager orchestrates via the Kubernetes API; the job pod holds the containers running scripts.
- **Assuming one pipeline runs in one pod**: each job normally gets its own pod, so jobs in the same pipeline can run on different nodes.
- **Assuming `request` is the maximum ceiling**: requests govern scheduling; limits set the maximum cap for the respective resource.
- **Assuming CPU limits fail the same way as memory limits**: CPU is typically throttled; exceeding memory limits can trigger `OOMKilled`.
- **Counting only build container resources**: helper and service containers also consume CPU, memory, and storage.
- **Assuming workspace data persists after the job ends**: pods are cleaned up; use artifacts, cache, PVCs, or external storage for data that must persist.
- **Assuming pods are an absolute security boundary**: containers still share the node kernel; privileged mode and service account permissions must be controlled.
- **Sharing one high-privilege service account across all jobs**: enforce least privilege and separate the Runner manager identity from job pods.

## 12. Key Takeaways

The Kubernetes executor creates pods to run jobs and relies on the Kubernetes scheduler to choose nodes based on requests and scheduling constraints. Pods usually contain build, helper, and service containers; each group may require different resource settings. CPU requests affect scheduling and CPU limits can cause throttling; exceeding memory limits can trigger `OOMKilled`; insufficient ephemeral storage can lead to pod eviction. Separate the Runner manager permissions from job pod service accounts, use artifacts/caches or suitable storage to preserve data, and treat pods as per-job isolation environments with clear security boundaries. Measuring each workload, sizing requests/limits carefully, and inspecting pod events keep pipelines stable and use cluster resources efficiently.
