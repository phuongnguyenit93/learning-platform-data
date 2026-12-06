# Local Cache vs. Distributed Cache Across Multiple Runners

GitLab CI/CD caches save reusable files between jobs or pipelines—typically downloaded dependencies, package manager caches, and intermediate data that reduce installation times. Where the cache is stored depends on the GitLab Runner configuration. By default, the cache lives on the machine running the Runner; when distributed cache is enabled, the Runner can upload and download caches from shared storage.

This distinction becomes critical when a project has multiple Runners, uses Docker/Kubernetes executors, or enables autoscaling. A job may be assigned to a different Runner than the one that created the cache. If the cache sits only on one machine's local disk, the other Runner will not find that data. This lesson explains both storage models, how to choose a model based on Runner architecture, and how to keep caches safe and predictable.

## 1. What Does Cache Store and When Does It Run?

A cache is a set of files or directories declared in `.gitlab-ci.yml` using the `cache` keyword. GitLab Runner restores the cache before running `before_script` and `script`; after the job finishes, the Runner can archive and save the declared paths according to `policy` and `when`.

For example, a Node.js job caching npm package downloads:

~~~yaml
unit-tests:
  stage: test
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

In this example, `.npm/` is the npm package data cache. `package-lock.json` creates a cache key based on the dependency lockfile contents. When the file stays unchanged, pipelines can look up the same cache; when dependencies change, a new key is generated and the cache is refreshed.

Cache is strictly a performance optimization. GitLab does not guarantee that a cache always exists or always restores successfully. Jobs must be able to install dependencies and run normally when the cache is empty, expired, deleted, or unreachable.

## 2. Local Cache on the Runner Host

Without distributed cache configured, GitLab Runner stores cache archives on the host machine where the Runner operates. Each job creates or restores caches scoped by project and cache key. The exact location depends on the executor and the Runner's `cache_dir` or volume configuration.

With this model, caches are easily reused when related jobs continue running on the same Runner and host. For example, a build job running on Runner A creates a dependency cache; a subsequent test job also assigned to Runner A can restore the cache from that machine's disk.

~~~mermaid
flowchart TD
    A[Build job] --> B[Runner A]
    B --> C[Cache on Host A disk]
    D[Next test job] --> E[Runner A]
    E --> F[Restore local cache]
    C --> F
~~~

Advantages of local cache:

- No additional object storage service or storage access permissions needed.
- Fast restoration speed when the cache sits on a fast local disk.
- Suitable for small projects, fixed Runners, and jobs typically handled on the same machine.
- No network upload/download traffic to external storage.

Limitations of local cache:

- Cache is tied to the Runner host. Jobs running on another machine will not see the newly created cache.
- Ephemeral or autoscaled Runners may be terminated after a job; caches on those machines are lost with them.
- Multiple Runners on separate machines build isolated caches, causing repeated cache misses.
- With the Docker executor, cache volumes may be created separately per Runner instance; concurrent Runners do not automatically share the same cache.
- If a Runner machine fails or is replaced, local caches can be lost and dependencies must be re-downloaded.

Local cache fits when there are few Runners, machines are stable, and jobs sharing a cache are routed to the same host. Runner tags can increase the chance that related jobs land on the same Runner pool, though tags alone do not guarantee they always run on the exact same machine.

## 3. Problems When Multiple Runners Only Use Local Cache

Suppose a project has two independent Runners:

- Runner A executes the build job and saves dependencies to disk A.
- Runner B executes the test job and looks for the cache on disk B.

Even though both jobs have the same cache key and cache paths, Runner B cannot automatically read data stored on Runner A's disk. As a result, the test job may re-download dependencies from scratch.

~~~mermaid
flowchart LR
    A[Build job] --> B[Runner A]
    B --> C[(Local cache A)]
    D[Test job] --> E[Runner B]
    E --> F[(Local cache B)]
    C -. Not shared automatically .-> F
~~~

This is not a cache key bug. The cache key identifies the name of the cache area to look up; it does not transport files across machines. For multiple Runners to share caches, pick one of these options:

1. Route jobs needing the cache to a single stable Runner.
2. Configure multiple Runners to share a cache directory over a suitable network filesystem, such as NFS, while managing architecture compatibility and access permissions.
3. Enable distributed cache so Runners upload and download caches via object storage.

In multi-host or autoscaling environments, distributed caching is generally easier to scale and operate than relying on a single local disk.

## 4. Distributed Cache

Distributed cache stores cache archives in a shared repository accessible to multiple Runners. GitLab Runner downloads caches from that repository before running a job and uploads caches after the job completes per configuration.

Backends supported by GitLab Runner include:

- Amazon S3 and S3-compatible services.
- Google Cloud Storage (GCS).
- Azure Blob Storage.

~~~mermaid
flowchart TD
    A[Build job] --> B[Runner A]
    B --> C[Upload cache]
    C --> D[(Object storage)]
    E[Test job] --> F[Runner B]
    D --> G[Download cache]
    G --> F
    F --> H[Restore and use cache]
~~~

With this model, Runner A and Runner B do not need to share a disk. As long as they are configured with the same backend, storage location, and cache key generation, jobs can share caches through object storage.

Advantages:

- Caches can be shared across multiple Runners and hosts.
- Suits autoscaling Runners or ephemeral execution machines provisioned per job.
- Runners can be replaced while caches persist in the storage backend.
- Capacity scales easily and object storage lifecycle rules can purge stale caches.

Trade-offs:

- Requires configuring the backend, access permissions, networking, and encryption.
- Jobs must transfer archives over the network; for very large caches, transfer time can exceed re-downloading dependencies.
- Object storage incurs storage, request, and data transfer costs.
- Multiple jobs uploading to the same key can overwrite each other's caches.
- When the backend has an outage or the Runner loses access, caches can miss; jobs must still run without a cache.

## 5. Configuring Distributed Cache on GitLab Runner

Distributed cache is configured on the GitLab Runner side in `config.toml`, not solely via `.gitlab-ci.yml`. The YAML defines cache keys and paths; `config.toml` defines where the Runner stores caches.

Minimal S3 configuration example:

~~~toml
[[runners]]
  name = "shared-docker-runner"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    volumes = ["/cache"]

  [runners.cache]
    Type = "s3"
    Path = "gitlab-runner-cache"
    Shared = true

    [runners.cache.s3]
      ServerAddress = "s3.amazonaws.com"
      BucketName = "company-gitlab-runner-cache"
      BucketLocation = "ap-southeast-1"
      AuthenticationType = "iam"
~~~

Meaning of key fields:

| Field | Role |
| --- | --- |
| `Type` | Selects the backend, e.g. `s3`, `gcs`, or `azure`. |
| `Path` | Object path prefix inside the bucket/container. |
| `Shared` | Allows sharing caches across Runners according to distributed cache configuration. |
| `ServerAddress` | Endpoint of S3 or S3-compatible service. |
| `BucketName` | Bucket holding cache archives. |
| `BucketLocation` | Bucket region. |
| `AuthenticationType` | S3 authentication method; `iam` uses the AWS SDK credential chain. |

The example above assumes the GitLab Runner host has an appropriate IAM role to access the bucket. In production environments, prefer IAM roles or temporary identity mechanisms over writing long-lived access keys into `config.toml`. If using static credentials, protect the configuration file and restrict read/write permissions strictly to the cache bucket.

Do not copy the sample configuration verbatim into production without replacing the bucket name, region, endpoint, IAM permissions, and encryption policies for your organization's infrastructure. GCS and Azure configurations use dedicated sections `[runners.cache.gcs]` and `[runners.cache.azure]`; do not change `Type` while leaving S3 fields intact.

## 6. Configuring Cache in `.gitlab-ci.yml`

The Runner backend determines where caches are stored; the job determines what is cached and when. Common attributes:

| Attribute | Effect |
| --- | --- |
| `key` | Identifies the cache a job wants to restore or update. |
| `paths` | List of files/directories in the working copy to cache. |
| `policy` | Chooses cache download, cache upload, or both. |
| `fallback_keys` | List of backup keys when the primary key has no cache. |
| `when` | Specifies which job statuses allow cache upload. |

Paths must reside inside the project's working copy. Do not use cache to store files outside the job's working directory. If no key is declared, GitLab uses the default key `default`; multiple jobs without specific keys may share that cache and inadvertently overwrite each other's contents.

Example using a lockfile as the key:

~~~yaml
install-dependencies:
  stage: build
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
~~~

`cache:key:files` derives a key from the contents of specified files. When the lockfile changes, the key changes; when the lockfile is unchanged, branches and pipelines can share the corresponding cache. This is usually better than a static project-wide key because the dependency cache stays bound to the locked dependency set.

You can use a branch-based key to isolate caches between branches:

~~~yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  paths:
    - .npm/
~~~

Do not include `/` directly in a cache key. `CI_COMMIT_REF_SLUG` is better suited than `CI_COMMIT_REF_NAME` because the slug value is normalized for key names.

## 7. Choosing a Policy to Avoid Multiple Jobs Writing One Cache

`policy` controls how a job interacts with the cache:

- `pull-push`: downloads the cache before the job and uploads after the job; this is the default.
- `pull`: only downloads the cache, does not upload a new copy.
- `push`: skips downloading at job start, only uploads after running.

When multiple jobs run in parallel using the same key, avoid setting all of them to `pull-push` if they write differing cache contents. A job finishing later can overwrite the archive from an earlier job. A common pattern is using one cache-preparation job to upload while test jobs only read:

~~~yaml
stages:
  - prepare
  - test

prepare-node-cache:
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

unit-tests:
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

integration-tests:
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
    - npm run test:integration
~~~

The `prepare-node-cache` job can create or update the cache. Both test jobs only download the cache and do not compete to upload. All jobs still run `npm ci` to install dependencies matching the lockfile; the `.npm/` cache simply reduces package downloads from the registry.

## 8. Using Fallback Keys When the Primary Cache Does Not Yet Exist

A new branch typically lacks its own cache. `fallback_keys` lets you try the default branch's cache or a shared cache before downloading dependencies from scratch:

~~~yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  fallback_keys:
    - npm-$CI_DEFAULT_BRANCH
    - npm-default
  paths:
    - .npm/
  policy: pull-push
~~~

GitLab tries the primary key first. If not found, it tries each fallback key in order; if none exist, the job continues without a cache. When the job completes, the Runner can upload a new cache under the primary key.

Fallback caches help when a new branch starts with dependencies matching the default branch. However, only use fallbacks among groups sharing the same cache format and compatible platform, architecture, and runtime version. Avoid overly broad fallbacks that feed stale or incompatible data into jobs.

## 9. Caches and Artifacts Serve Different Purposes

Caches and artifacts both transfer files across runs, but serve two distinct needs:

| Criterion | Cache | Artifact |
| --- | --- | --- |
| Purpose | Speed up execution by reusing dependencies or regenerable data | Hand off job outputs, build outputs, reports, or downloadable files |
| Storage location | Runner local cache or Runner-configured distributed object storage | GitLab artifact storage per job |
| Scope | Can be shared across pipelines and jobs with the same cache key | Typically bound to a specific job/pipeline |
| Reliability | Not guaranteed to persist; jobs must handle cache misses | Provides generated outputs with configurable retention |
| Examples | `.npm/`, `.cache/pip/`, `vendor/bundle/` | `dist/`, build packages, test reports |

Never use cache to store build outputs that must be delivered to a deploy job. For outputs requiring exact handoff, use `artifacts`. Conversely, do not upload a dependency cache as an artifact when the only goal is reducing re-download time.

## 10. Security and Cache Partitioning

Caches may contain files produced by untrusted code or dependencies. If one pipeline can write a cache that a more privileged pipeline reads back, cache contents can be tampered with or poisoned.

Core principles:

- Never store passwords, tokens, private keys, or files containing secrets in a cache.
- Separate caches by project, lockfile, platform, or architecture when contents are incompatible.
- Never share caches across different trust levels without controls.
- Keep cache separation enabled between protected and non-protected branches unless risks have been thoroughly evaluated and everyone with write access is trusted.
- Restrict object storage read/write permissions to the required Runners; do not grant broad bucket permissions to job scripts.
- Use encryption at rest and TLS in transit according to organizational policy.
- Set lifecycle rules to purge stale caches, reducing cost and limiting long-lived data.
- Use versioned or lockfile-bound keys to prevent reusing incompatible caches.

Cache is not a security boundary. Jobs can read cached data restored into the working directory. Therefore, never let untrusted jobs read caches containing sensitive content.

## 11. Choosing a Model by Runner Architecture

| Deployment Architecture | Suitable Cache Model | Notes |
| --- | --- | --- |
| Single fixed Runner on one host | Local cache | Jobs needing the cache should be routed to that Runner. |
| Multiple fixed Runners on separate hosts | Distributed cache or shared filesystem | With isolated local caches, jobs miss caches when switching hosts. |
| Docker executor with multiple Runner instances | Distributed cache or managed shared mount | Default Docker volumes may stay isolated per Runner instance. |
| Kubernetes executor | Distributed cache via object storage | Job pods can be scheduled on different nodes; pod local caches are ephemeral. |
| Autoscaling/ephemeral Runners | Distributed cache | New machines lack local caches from terminated hosts. |
| Runners using NFS/shared mounts | Controlled shared filesystem | Requires matching architecture and stable mount configuration; evaluate performance and locking. |

When adopting distributed cache, measure both archive transfer time and the time saved by avoiding dependency downloads. For small dependencies, downloading an archive from object storage may not be faster than pulling directly from a nearby package registry.

## 12. Diagnosing Unshared or Unrestored Caches

When jobs repeatedly re-download dependencies from scratch, check:

1. Do the jobs declare `cache` and `paths` accurately?
2. Is the cache key identical between the producing job and consuming job?
3. Are the jobs routed to the same Runner/host or different Runners?
4. If using Docker, are cache volumes properly shared across Runner instances?
5. If using distributed cache, do `Type`, bucket/container, region, endpoint, and `Shared` match across Runners?
6. Does the Runner manager have read/write permissions to object storage?
7. Are network, DNS, TLS, and the object storage endpoint working?
8. Does `policy` permit the job to upload the cache?
9. Is protected/non-protected cache separation producing different effective keys?
10. Is the cache being overwritten by another job on the same key or purged by a lifecycle rule?

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Job A creates cache, Job B cannot find it | Jobs run on different Runners/hosts with local cache only | Use distributed cache or route to the same stable Runner. |
| Cache miss after dependencies change | Lockfile changed the cache key | Expected behavior; the job builds a fresh cache. |
| Cache is frequently replaced | Multiple jobs share a key and `pull-push` conflicting uploads | Designate one writer job and set the rest to `pull`. |
| Runner fails to upload cache | Wrong bucket permissions, endpoint, region, or credentials | Inspect Runner manager logs and object storage permissions. |
| Stale cache breaks builds | Key omits runtime/OS/architecture or dependencies | Add missing dimensions to the key or bump version prefix. |
| Cache incompatible across two hosts | Different architecture or runtime | Isolate keys by OS/architecture/runtime. |
| Cache vanishes on autoscaled Runners | Host that created the cache was terminated | Switch to persistent distributed cache. |

To refresh a cache, change the cache key or clear caches via GitLab's management controls. Afterward, jobs will re-download dependencies; ensure dependencies are pinned via lockfile so installation outcomes do not drift unexpectedly.

## 13. Practice

Create a Node.js pipeline with a `prepare-cache` job and two test jobs (`unit-tests` and `integration-tests`). Use `package-lock.json` as the cache key and cache the `.npm/` directory. Configure the preparation job with `pull-push` and the test jobs with `pull`. Run the pipeline twice on the same Runner and compare package download logs.

Next, run the jobs on two Runners on separate hosts with distributed cache disabled. Observe cache misses when jobs switch Runners. Then configure object storage for your lab Runners, enable distributed cache, and re-run to confirm the second Runner restores the cache created by the first.

Finally, create a new branch and add `fallback_keys` pointing to the default branch's cache. Modify `package-lock.json`, check the new cache key, and observe the expected cache miss. Record run duration, archive size, upload/download duration, and cache hit/miss counts. Do not place credentials or sensitive files into the cache directory during practice.

## References

- [GitLab Docs: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab Docs: CI/CD YAML syntax reference — cache](https://docs.gitlab.com/ci/yaml/#cache)
- [GitLab Runner Docs: Advanced configuration — distributed cache](https://docs.gitlab.com/runner/configuration/advanced-configuration/#the-runnerscache-section)
- [GitLab Runner Docs: Autoscale and distributed cache](https://docs.gitlab.com/runner/configuration/autoscale/)
