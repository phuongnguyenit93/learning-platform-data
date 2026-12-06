# Managing Distributed Cache, Workspaces, and Disk Space

GitLab Runner stores significant amounts of data during pipeline execution: checked-out source code, downloaded dependencies, caches across runs, container images, build layers, temporary artifacts, and logs. As concurrent jobs scale up or Runners operate across multiple machines, this data can exhaust disk space, slow down jobs, break cache creation, or cause failures during job preparation and artifact upload.

Reliable operations require managing three distinct layers:

- **CI/CD Cache**: regenerable data used to reduce dependency download times.
- **Runner Workspace**: working directories, volumes, pods, or virtual machines used by jobs.
- **Storage Capacity**: local disks, Docker storage, Kubernetes ephemeral storage, and object storage used for distributed caching.

This lesson explains how to design caching across multiple Runners, configure cache backends, manage workspace lifecycles, clean up Docker storage, set Kubernetes storage limits, and monitor disk pressure.

## 1. Distinguishing Cache, Artifacts, and Workspaces

These three data types have different lifecycles and purposes:

| Data Type | Purpose | Typical Storage Location | Regenerable? |
|---|---|---|---|
| Cache | Reuses dependencies or intermediate data to speed up jobs. | Runner local storage or object storage such as S3, GCS, Azure Blob. | Yes. Jobs must still run accurately even if the cache is missing. |
| Artifact | Passes outputs between jobs or stores pipeline deliverables/reports. | GitLab artifact storage or GitLab-configured object storage. | Can be rebuilt, but must be retained according to release retention policy. |
| Workspace | Holds source checkout, temporary files, build outputs, and data during job execution. | Docker volumes, host directories, Kubernetes pod volumes, or VMs. | Typically regenerable from source and dependencies. |

Cache is not an official build repository. Never store unique release binaries, secrets, production config files, or irreproducible data in cache. To pass a build file between jobs, use **artifacts**. To store packages or images long-term, use the Package Registry or Container Registry.

Cache and artifact paths in **.gitlab-ci.yml** must reside inside the project directory. Caching is declared per job using the **cache** keyword; if omitted, the job does not use cache.

## 2. How Cache Works Across Runner Steps

With the Docker executor, a job typically proceeds through these steps:

~~~text
Prepare
  |
  v
Pre-job
  - clone/fetch source
  - restore cache
  - download artifacts from previous jobs
  |
  v
Job
  - run build/test/deploy scripts
  |
  v
Post-job
  - archive and upload cache
  - upload artifacts
~~~

The Kubernetes executor follows a similar flow: create pod, check out source, restore cache and artifacts, run scripts, and then archive and upload data. Because caches are downloaded and extracted before scripts execute, oversized caches can slow job startup and consume temporary space on the Runner.

Caches can be reused across pipelines within the same project. Different projects do not share CI/CD caches simply by using the same key. By default, caches for protected branches/tags are isolated from caches for unprotected refs. This is an important security boundary.

## 3. Designing Cache Keys Around Dependency Content

The cache key determines which archive a job looks up and writes to. If multiple jobs use the same key while caching different directories, they can overwrite each other's archives.

A good cache key should be tied to:

- Lockfiles or manifests defining dependency versions.
- Operating system and architecture if the cache contains native binaries/modules.
- Runtime or toolchain version when they affect cached content.
- Branch/ref when data needs isolation between development streams.

### Using cache:key:files

For a Node.js project, you can derive the cache key from the contents of **package-lock.json**:

~~~yaml
stages:
  - prepare
  - test

warm_npm_cache:
  stage: prepare
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

GitLab computes the cache key from the contents of the declared files. When the lockfile changes, the key changes and the job starts a fresh cache. If a listed file does not exist, it is skipped during key calculation; if none of the listed files exist, GitLab falls back to the default key. Therefore, verify lockfiles are committed and paths are accurate.

The example caches **.npm/** rather than **node_modules/**. Cached npm downloads can be reused safely while **npm ci** recreates the installation directory cleanly from the lockfile. This reduces the risk of reusing an installation directory mismatched with the current runtime.

### Using fallback_keys

When a branch-specific cache does not exist yet, you can restore from the default branch's cache:

~~~yaml
test_dependencies:
  image: node:22
  cache:
    key: npm-$CI_COMMIT_REF_SLUG
    fallback_keys:
      - npm-$CI_DEFAULT_BRANCH
      - npm-default
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

GitLab searches for caches in order:

1. The job's primary key.
2. Keys listed in **fallback_keys**, in the order declared.
3. The global fallback key if configured via **CACHE_FALLBACK_KEY**.

Once the first matching cache is found, restoration stops. Fallbacks only mitigate cold-start downloads; the package manager must still validate the lockfile and verify dependencies per its workflow.

### Key Limits and Caveats

- Each job supports up to four cache entries.
- The default key is **default** if **cache:key** is omitted. Jobs sharing the default key can overwrite each other's archives if their cache paths differ.
- Keys must not contain slashes or consist solely of dots.
- If a cache contains native modules, consider including OS, CPU architecture, and runtime version in the key.
- Never share a single key across dependency directories of incompatible toolchains.

## 4. Choosing Cache Policies to Avoid Concurrent Writes

The **cache:policy** keyword controls whether a job downloads cache, uploads cache, or both:

| Policy | At Job Start | At Job End | Use Case |
|---|---|---|---|
| **pull-push** | Downloads cache if present. | Uploads new/updated cache. | Default; fits a single job preparing the cache. |
| **pull** | Downloads cache only. | Does not upload. | Multiple parallel test jobs reading the same cache. |
| **push** | Does not download cache. | Uploads cache. | Jobs building caches from scratch or refreshing caches on a schedule. |

If multiple parallel jobs use the same key with **pull-push**, they can upload archives in an unpredictable order. This creates unnecessary load on object storage and may leave the final cache missing consistent paths.

An operationally clean pattern uses one dependency-preparation job with **pull-push**, while parallel test jobs use **pull**. Even on a cache miss, jobs still fetch dependencies from source and produce correct results; only runtime increases.

You can inherit a shared cache definition and override the policy per job:

~~~yaml
default:
  cache: &dependency_cache
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

unit_tests:
  cache:
    <<: *dependency_cache
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

If a job should not use caching, set **cache: []** in that job to disable inherited cache settings.

## 5. Cache Security Boundaries

A cache written by one pipeline can be restored by a subsequent pipeline. If a job on an untrusted branch writes data into a cache consumed by a trusted release job, tampered content could enter subsequent builds or tests.

Principles to maintain:

- Keep protected and non-protected branch/tag caches separated by default.
- Do not disable protected branch cache separation unless contributors are fully trusted.
- Never cache files containing tokens, passwords, private keys, kubeconfigs, or runtime secrets.
- Never use cache to pass sensitive data between projects.
- Verify dependencies using lockfiles, hashes, or signatures; a cache hit is not proof of dependency integrity.
- Separate fork/MR pipeline caches from caches used to publish or deploy.
- Scope object storage permissions so only required Runners can read/write their designated cache prefix.

Starting in GitLab Runner 18.4.0, you can enable **FF_HASH_CACHE_KEYS** so the Runner hashes cache keys with SHA-256 before constructing cache paths. This feature changes archive names and locations. Runner 19.0 added shard prefixes for distributed caches when this flag is enabled; upgrading may cause older caches not to be found, requiring the first job to re-download dependencies. Runners sharing the same cache must synchronize this flag configuration.

## 6. When Do You Need Distributed Cache?

Local caching works well when all jobs are likely to run on the same Runner host or share a single cache directory. When operating multiple independent Runners, a subsequent job may land on a different machine and miss the local cache.

With autoscaling, every job may run on a fresh VM or pod. Local caches from a previous machine do not exist on a new machine or are discarded once the job finishes. Distributed caching solves this by storing archives in shared object storage.

GitLab Runner supports these backends:

- Amazon S3.
- MinIO or S3-compatible services.
- Google Cloud Storage.
- Azure Blob Storage.

Operational model:

~~~mermaid
flowchart TD
    A["Runner A"] --> B["Object storage cache"]
    C["Runner B"] --> B
    D["Runner autoscale C"] --> B
    A --> E["Job restores cache"]
    C --> F["Job uploads cache"]
    D --> G["Job restores cache"]
~~~

The Runner downloads cache archives from object storage before running scripts and uploads archives after the job finishes. When one Runner populates a cache, another Runner can restore that same cache if the project, key, and permissions match.

Distributed caching does not cause different projects to automatically share caches. Caches remain partitioned by project and cache key. The **Shared** field in Runner configuration enables cache sharing across Runners using the same backend; it does not bypass GitLab's project boundaries.

## 7. Configuring Distributed Cache with S3

Example configuration for a Runner using S3 and an IAM role:

~~~toml
concurrent = 4

[[runners]]
  name = "runner-docker-a"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.22"
    volumes = ["/cache"]

  [runners.cache]
    Type = "s3"
    Path = "gitlab-runner"
    Shared = true
    MaxUploadedArchiveSize = 1073741824

    [runners.cache.s3]
      AuthenticationType = "iam"
      BucketName = "ci-runner-cache"
      BucketLocation = "ap-southeast-1"
      RoleARN = "arn:aws:iam::123456789012:role/gitlab-runner-cache"
      ServerAddress = "s3.amazonaws.com"
      Insecure = false
~~~

This is an illustrative configuration. Create the bucket, IAM role, and appropriate object read/write permissions before starting the Runner. The Runner's identity must obtain credentials from the AWS SDK default credential chain (such as an instance profile or workload identity) and be allowed to AssumeRole into RoleARN. The Runner uses short-lived object-scoped credentials to upload/download caches. Do not place long-lived access keys in repositories or share config.toml files containing credentials.

Field meanings:

- **Type** selects the object storage backend.
- **Path** adds a prefix to group caches inside the bucket.
- **Shared** allows Runners to share the cache backend.
- **MaxUploadedArchiveSize** caps the archive size the Runner will upload; enforce corresponding limits at the storage provider because this setting alone does not replace bucket policies.
- **RoleARN** uses an IAM role to issue time-limited upload/download URLs, avoiding static keys in config.
- **BucketLocation** should be close to the Runner's region to minimize latency and data transfer costs.

For Google Cloud Storage, configure **Type = "gcs"** and the **runners.cache.gcs** section with the appropriate bucket and credentials/Workload Identity. For Azure Blob Storage, use **Type = "azure"** and **runners.cache.azure**. Authentication fields and identity provisioning vary by backend; use managed/workload identities whenever possible.

### Securing and Managing the Bucket

- Grant the Runner manager read/write permissions only for the designated cache bucket or prefix.
- Enable encryption at rest and TLS in transit.
- Block public bucket access.
- Use lifecycle rules to expire old cache objects after a timeframe suited to build frequency.
- Monitor object counts, total size, request rates, 4xx/5xx errors, and request costs.
- Set archive and storage quotas/limits so a single job cannot upload an oversized cache.
- Never use the cache bucket to store release artifacts or backups.

Because caches are regenerable, retention is typically shorter than for release artifacts. Pick retention windows based on workflow cycles and costs; if a cache is purged, jobs must still be able to re-download dependencies from trusted sources.

## 8. Optimizing Distributed Cache Transfers

For large archives or Runners distant from object storage, upload/download time can represent a substantial portion of job duration.

Optimization techniques:

- Place the bucket in the same region or close to the Runners.
- Cache only directories that genuinely cut dependency installation time.
- Avoid caching outputs already fetched quickly from registries or artifact stores.
- Choose compression suited to available CPU and network bandwidth.
- Measure restore and upload times before enabling parallel transfers.

GitLab Runner supports **zip**, **tarzstd**, and **zipzstd** compression formats. TAR with Zstandard usually achieves strong compression ratios; ZIP-Zstandard compresses files in parallel, which can compress/extract faster on multi-core Runners while potentially producing larger archives.

Example setting compression format per job:

~~~yaml
dependency_cache:
  variables:
    CACHE_COMPRESSION_FORMAT: "tarzstd"
    CACHE_COMPRESSION_LEVEL: "fast"
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
~~~

Runner also supports **FF_USE_PARALLEL_CACHE_TRANSFER** for multi-range downloads or parallel multipart uploads when supported by the backend. **CACHE_CONCURRENCY** and **CACHE_CHUNK_SIZE** control parallelism and chunk size. Enable these only after benchmarking performance and confirming backend support for range/multipart operations; excessive concurrency can strain storage or networking.

## 9. Managing Workspaces and Build Directories

GitLab Runner manages build directories to check out repositories and run scripts. The default location depends on the executor:

| Executor | Default Build Directory |
|---|---|
| Docker, Kubernetes, Docker Machine | **/builds** inside the container. |
| Docker Autoscaler | **/builds** inside the container. |
| Shell | **$PWD/builds** on the Runner machine. |
| Instance, SSH, VirtualBox, Parallels | The **builds** directory inside the connecting user's home folder. |
| Custom | Must be configured explicitly. |

You can override **builds_dir** in **config.toml**. Project paths are partitioned by Runner, concurrent slot, namespace, and project. Do not store shared tools or persistent data inside the build directory; GitLab Runner requires full control over its contents and does not guarantee manually added files will persist reliably across runs.

Each job should prepare its own environment from source, lockfiles, images, and dependencies. To pass data between jobs, explicitly declare caches or artifacts. Do not rely on a prior job leaving files behind in a later job's workspace.

### Shell Executor Requires Extra Care

The Shell executor runs scripts directly on the host under the Runner user. Workspaces and temporary files can persist on the host filesystem, so:

- Isolate Runners by project or trust level.
- Never run jobs from untrusted forks on hosts holding production credentials.
- Clean workspaces on a schedule and by job status; never delete directories actively in use by running jobs.
- Watch for temporary files, tool caches, and Git configurations persisting across jobs.
- Never install long-lived dependencies or tools inside a project's build directory.

Starting with GitLab Runner 17.10, the Runner cleans up certain Git lock files and post-checkout hooks at the start/end of builds. **clean_git_config** is enabled by default for most executors, but disabled by default for the Shell executor and when **GIT_STRATEGY=none**. Check your actual settings, especially on multi-project Runners.

## 10. Managing Docker Volumes, Images, and Build Cache

The Docker executor typically stores:

- Workspaces at **/builds/namespace/project**.
- Caches at **/cache** inside containers.
- Persistent volumes declared in the Runner's **volumes** setting.
- Image layers and build cache inside the host's Docker storage.

Example volume configuration:

~~~toml
[[runners]]
  executor = "docker"
  [runners.docker]
    image = "alpine:3.22"
    volumes = [
      "/cache",
      "/srv/gitlab-runner/builds:/builds"
    ]
~~~

If you change the Docker executor's cache path, declare the corresponding volume under **volumes** so data persists. Directories listed in **volumes** persist across builds; therefore, monitor and clean them up according to lifecycle rules.

### Inspecting Docker Storage

On the Runner host, run:

~~~sh
df -h
df -i
docker system df
clear-docker-cache space
~~~

**df -h** shows filesystem usage; **df -i** shows remaining inodes; **docker system df** reports space used by images, containers, volumes, and build cache; **clear-docker-cache space** shows reclaimable Docker space.

### Cleaning Up Unused Data

GitLab provides the **clear-docker-cache** script to remove containers and volumes no longer used by the Runner. You can run it periodically, such as weekly, while retaining a recent set of images/containers so caching remains effective.

Example:

~~~sh
clear-docker-cache space
clear-docker-cache prune-volumes
~~~

The **clear-docker-cache** script does not delete Docker images. To reclaim unused images, inspect disk usage and image lists first before considering:

~~~sh
docker system df
docker image ls
docker system prune
~~~

**docker system prune** can remove unreferenced containers, networks, images, and unused build cache. Carefully review what will be deleted before running it on production Runners. Never run commands that wipe all Docker storage or delete volumes actively used by running jobs.

If using rootless Podman, cleanup scripts must run as the exact user owning the storage. Running under another user may show an empty storage view and fail to clean the real data.

## 11. Ephemeral Storage in the Kubernetes Executor

The Kubernetes executor creates one pod per job. A pod contains a build container, a helper container, and any service containers. The build directory is ephemeral by default; when the pod is deleted, data inside it is lost.

Locations that can consume storage:

- Container writable layers.
- Images pulled onto the node.
- **emptyDir** volumes holding workspaces or temp files.
- Container logs.
- Cache/artifact archives during compression and upload.
- PersistentVolumeClaims if configured to retain workspaces or environments.

### Setting Requests and Limits

The Kubernetes executor supports **ephemeral_storage_request** and **ephemeral_storage_limit** for the build container; matching fields can be set for helper and service containers. Requests assist the scheduler in sizing required capacity; limits cap container consumption.

Example:

~~~toml
[[runners]]
  executor = "kubernetes"
  [runners.kubernetes]
    ephemeral_storage_request = "2Gi"
    ephemeral_storage_limit = "6Gi"
    helper_ephemeral_storage_request = "1Gi"
    helper_ephemeral_storage_limit = "3Gi"
    service_ephemeral_storage_request = "1Gi"
    service_ephemeral_storage_limit = "3Gi"
~~~

These values are illustrative. Measure real workloads—accounting for workspace size, image layers, and cache/artifact archives—before setting requests/limits. If a job exceeds its ephemeral storage limit or the node runs low on space, the pod may be evicted or fail while writing files.

### Using emptyDir or PVCs

**emptyDir** creates temporary storage tied to the pod lifecycle. By default it uses node storage; you can set **size_limit** to cap capacity. Setting **medium = "Memory"** tells Kubernetes to use tmpfs, consuming RAM rather than disk.

~~~toml
[[runners.kubernetes.volumes.empty_dir]]
  name = "job-tmp"
  mount_path = "/tmp/job-data"
  size_limit = "2Gi"
~~~

Use PVCs only when data truly must survive across jobs or support resume workflows. PVCs increase costs and leave orphaned storage if not cleaned up. If using PVCs for build directories, prevent concurrent jobs from writing to the same directory; you may need one PVC per concurrency slot or storage supporting ReadWriteMany.

For experimental job suspend/resume environments, GitLab Runner includes a cleanup loop for expired PVCs. This feature requires specific feature flags and Kubernetes permissions; the default TTL for suspended environments is 7 days. Do not apply this temporary PVC setup to standard workspaces without verifying your executor and active features.

### Monitoring Nodes and Pods

When a job is evicted or fails to write files, check:

~~~sh
kubectl get pods -n gitlab-runner
kubectl describe pod <job-pod> -n gitlab-runner
kubectl describe node <node-name>
kubectl get events -n gitlab-runner --sort-by=.lastTimestamp
~~~

Look for **DiskPressure**, **ephemeral-storage**, eviction events, volume mount issues, or file write errors. Check both the node image filesystem and node local ephemeral storage; raising pod requests will not fix a node that is already out of disk space.

## 12. Capacity Planning Based on Concurrency

Do not size storage based solely on a single job's average usage. When multiple jobs run concurrently, workspaces, image pulls, cache restores, and temporary archives all consume space simultaneously.

Initial sizing estimate:

~~~text
Required Runner storage
  >= concurrent jobs
     x peak working space per job
   + Docker images and build layers
   + temporary cache archives during download/compression
   + temporary artifacts during packaging/upload
   + logs and system files
   + operational headroom
~~~

For example, if 8 jobs can each peak at around 3 GB of workspace/temp cache, job execution alone may require roughly 24 GB at peak. You must add space for Docker images, build caches, logs, artifact staging, and cleanup headroom. This is an estimation model, not a fixed allocation for all Runners.

Operational recommendations:

- Separate filesystems for **/builds**, **/cache**, and the Docker data root when needed to contain blast radius across data types.
- Monitor both byte capacity and inodes; filesystems can run out of inodes even with gigabytes remaining.
- Reserve headroom so jobs can compress and upload artifacts before cleanup runs.
- Do not size concurrency solely by CPU count; factor in RAM, disk throughput, network, and scratch space.
- Use autoscaling or dedicated node pools for workloads with distinct storage profiles.
- Schedule cleanup and retention policies for local volumes, object storage caches, and PVCs.
- Do not allow debug logs or unneeded artifacts to remain indefinitely.

## 13. Monitoring Runners, Caches, and Storage

GitLab Runner provides a Prometheus **/metrics** endpoint when the metrics server is enabled in **config.toml**. Metrics include running job counts, API requests, errors, CPU/memory/process stats, and Runner version metadata.

Example enabling metrics:

~~~toml
listen_address = "127.0.0.1:9252"
~~~

Prometheus can scrape:

~~~sh
curl -s http://127.0.0.1:9252/metrics
~~~

Do not expose metrics or pprof endpoints to the public Internet. The metrics server has no authentication by default; restrict access via loopback, firewall, or network policy.

Runner metrics do not replace filesystem metrics. Combine them with node exporter, cloud monitoring, or Kubernetes metrics to watch:

| Category | Metrics to Track |
|---|---|
| Runner | Jobs running, API request errors, runner errors, concurrency, and job duration. |
| Host | Disk used/free, inode used/free, I/O wait, memory, CPU, and network. |
| Docker | Image/volume/container/build cache size, reclaimable space, and leftover container count. |
| Kubernetes | Node DiskPressure, ephemeral storage usage, pod evictions, PVC usage, and events. |
| Object storage | Bucket size, object count, request latency, 4xx/5xx errors, lifecycle deletions, and cost. |
| Pipeline | Cache hit/miss rate, restore/upload duration, prepare/post-job failures, and artifact size. |

Set alerts on trends and growth rates, not just static disk thresholds. For instance, if filesystem usage climbs steadily after every pipeline without dropping after cleanup, track down the unmanaged data source.

## 14. Troubleshooting Cache and Out-of-Space Issues

When jobs report cache misses, archive errors, write failures, or Runners run out of disk space:

1. Record the job ID, Runner ID, executor, project, cache key, and timestamp.
2. Inspect the job log during cache restore/upload to distinguish a cache miss from permission or network errors.
3. Confirm whether the Runners share the same backend, prefix, bucket, and key configuration.
4. Check whether cache paths and YAML paths match; ensure jobs sharing a key also share the same path set.
5. Check local disk capacity, inodes, Docker storage, or Kubernetes ephemeral storage.
6. Verify object storage read/write permissions, IAM roles, bucket policies, TLS, and lifecycle rules.
7. If a cache is corrupted or incompatible, change the cache key or purge the cache per procedure.
8. Clean up unused containers/volumes and expired cache objects; never delete workspaces or volumes of active jobs.
9. Re-run the job and confirm it can fetch dependencies from source even with an empty cache.
10. Document the root cause and adjust cache keys, retention, concurrency, or storage capacity.

### Common Issues Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Job hits cache on Runner A but misses on Runner B | Both Runners use separate local caches. | Assign the job group to one Runner or enable distributed cache/shared NFS. |
| Frequent cache misses when autoscaling | New VMs/pods lack the previous machine's local cache. | Configure object storage distributed caching. |
| Cache overwritten between two jobs | Same key with different cache paths, or multiple concurrent writers. | Separate keys by content/path; use one writer and `pull` policy for consumers. |
| Job slow while restoring cache | Oversized archive, distant object storage, or CPU-heavy compression/extraction. | Narrow cached paths, place bucket near Runners, benchmark compression and parallel transfers. |
| S3 returns AccessDenied | IAM role or bucket policy missing GetObject/PutObject. | Verify role, prefix, region, endpoint, and effective permissions. |
| Cache upload fails due to oversized archive | Archive exceeds Runner limit or storage policy. | Shrink cached paths, set MaxUploadedArchiveSize and provider limits. |
| Runner reports no space left on device | /builds, /cache, Docker data root, or tmp is full. | Measure each filesystem, clean unused data, and adjust capacity/concurrency. |
| Docker disk usage climbs continuously | Containers, volumes, images, or build layers are not cleaned. | Run clear-docker-cache, check docker system df, and prune selectively. |
| Docker cleanup does not reduce image storage | clear-docker-cache does not delete Docker images. | Inspect images and run docker system prune after verification. |
| Kubernetes pod evicted | Node or container exceeded ephemeral storage. | Check DiskPressure, requests/limits, emptyDir, and image storage. |
| Subsequent job sees old files in workspace | Workspace/persistent volume reused unexpectedly. | Clean job data, isolate concurrency slots, and do not rely on workspace persistence across jobs. |
| Cache misses after Runner upgrade | Cache paths changed due to FF_HASH_CACHE_KEYS or volume naming changes. | Synchronize feature flags, read migration notes, and plan for cache rebuilds. |
| Job succeeds but cleanup does not run | Cleanup depends on executor/host or lacks deletion permissions. | Check Runner logs, storage owner user, and volume/PVC delete permissions. |

A cache miss by itself is not a correctness bug. If a job succeeds only when a cache is present, the dependency installation process has an improper dependency on acceleration data.

## 15. Hands-On Exercise

Create a test Node.js project and two Runners using the Docker executor:

1. Configure a job to cache **.npm/** using a key derived from **package-lock.json**.
2. Run the pipeline for the first time and record dependency download time alongside cache restore/upload duration.
3. Run the pipeline a second time and verify the cache is restored.
4. Modify package-lock.json, run again, and observe the new cache key.
5. Add fallback keys pointing to the default branch and verify a new branch can use the fallback cache.
6. Split a cache-preparation job using **pull-push** from parallel test jobs using only **pull**.
7. Route jobs to two different Runners and observe that local caches do not sync.
8. Configure S3/MinIO/GCS/Azure distributed cache in the lab environment and confirm the second Runner restores the cache created by the first.
9. Verify bucket policies and lifecycle rules; confirm old cache objects expire according to retention.
10. Create a test job that writes files into the workspace and inspect the build directory/volume after the job completes.
11. Run **docker system df** and **clear-docker-cache space**, then clean up unused containers/volumes.
12. If using the Kubernetes executor, set ephemeral storage requests/limits and an emptyDir size limit; observe pod events and node storage.
13. Enable Runner Prometheus metrics on an internal network alongside host/cluster disk metrics.
14. Delete the test cache or rotate the key; confirm the job still completes by fetching dependencies from the lockfile.

Never run cleanup across an entire production Docker host or delete PVCs serving real jobs. Perform this exercise using dedicated Runners, buckets, and namespaces.

## 16. Self-Check

- [ ] I can distinguish cache, artifacts, and workspaces.
- [ ] I can explain why a cache miss must never break build correctness.
- [ ] I can design cache keys around lockfiles, runtimes, and architectures.
- [ ] I know how to use fallback_keys and distinguish pull, push, and pull-push.
- [ ] I know protected and non-protected caches are isolated by default.
- [ ] I understand how distributed caching lets multiple Runners/autoscalers share data via object storage.
- [ ] I know how to configure S3/GCS/Azure with least-privilege permissions for Runners.
- [ ] I know how to configure lifecycle rules and archive size limits.
- [ ] I can locate build directories, cache directories, and Docker storage.
- [ ] I know how to clean up containers/volumes and understand clear-docker-cache does not delete images.
- [ ] I can configure ephemeral storage requests/limits and emptyDir size limits on Kubernetes.
- [ ] I know how to monitor byte capacity, inodes, Docker storage, PVCs, and object storage.
- [ ] I know how to troubleshoot cache mismatches, no space left on device, and pod evictions.
- [ ] I never store secrets or unique release artifacts in cache.

## References

- [GitLab Docs: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab Docs: CI/CD YAML syntax reference — cache](https://docs.gitlab.com/ci/yaml/#cache)
- [GitLab Docs: Advanced GitLab Runner configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Docs: Speed up job execution and distributed cache](https://docs.gitlab.com/runner/configuration/speed_up_job_execution/)
- [GitLab Docs: Docker executor — storage and cache cleanup](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Kubernetes executor — storage requests, limits and volumes](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Docs: Monitor GitLab Runner usage](https://docs.gitlab.com/runner/monitoring/)
- [GitLab Docs: Runner fleet configuration and best practices](https://docs.gitlab.com/topics/runner_fleet_design_guides/)
