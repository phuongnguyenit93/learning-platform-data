# Measuring Cache Effectiveness Instead of Assuming Bigger Is Better

## Objectives

After this lesson, you will be able to measure whether caching genuinely shortens pipeline duration, identify upload/download overhead, and choose data worth caching. You will learn how to compare uncached pipelines against cold-cache and warm-cache runs, select appropriate cache keys, control cache-writing jobs, and decide when to drop caching.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`. Caches can reduce the time spent downloading dependencies or regenerating intermediate data, yet every cache also incurs compression, download, extraction, and storage overhead. A larger cache can make a job slower if data transfer cost outweighs the time saved.

## Which Part of Job Time Does Cache Optimize?

GitLab caches save paths declared in `cache:paths` so subsequent runs can restore that data. Caches are typically well suited for dependency downloads or regenerable intermediate data, such as npm package caches, pip caches, or local Maven repositories.

A job using cache incurs the following time phases:

1. **Restore:** look up the cache by key, download the archive to the runner, and extract it.
2. **Work:** run dependency installation, build, or test commands using the restored data.
3. **Save:** archive and upload the new cache to storage after the job completes per policy.

To evaluate effectiveness, account for all three parts. If caching saves 20 seconds of dependency installation while taking 35 seconds to download and extract the archive, the overall job becomes slower.

```mermaid
flowchart LR
    A[Restore cache] --> B[Run work]
    B --> C[Save cache]
    A --> D[Download and extraction overhead]
    B --> E[Install/build time]
    C --> F[Compression and upload overhead]
    D --> G[Compare total duration]
    E --> G
    F --> G
```

Cache is not an authoritative project data source and is not guaranteed to exist. The runner may miss the cache, the cache may expire, or jobs may run on runners without shared storage. Pipelines must still run properly when the cache is empty.

## Distinguishing Caches from Artifacts

Both caches and artifacts can store files, but they serve different purposes:

| Criterion | Cache | Artifact |
| --- | --- | --- |
| Purpose | Speed up subsequent runs by reusing regenerable data. | Store job-generated results for downloading, reviewing reports, or passing to another job. |
| Reliability | May be absent or overwritten; should not be relied upon for correctness. | Output retained by GitLab per artifact settings and expiration policies. |
| Examples | Package manager download cache, dependency cache. | Build binaries, release packages, JUnit reports, files handed off to a deploy job. |
| Declaration | `cache:paths`. | `artifacts:paths` or `artifacts:reports`. |

If a build job generates `dist/` and a deploy job strictly requires that exact output, use an artifact. If a job simply wants to avoid re-downloading packages from a registry, caching the package manager directory is the right choice.

## Measuring an Uncached Baseline First

Before modifying the pipeline, measure an uncached baseline. Use the same commit, image, runner, lockfile, commands, and network conditions for a fair comparison.

Example Node.js dependency-install job without GitLab caching:

```yaml
install_without_cache:
  stage: test
  image: node:22-alpine
  cache: []
  script:
    - time npm ci --cache .npm --prefer-offline
```

`cache: []` disables GitLab caching for the job. npm still uses `.npm` inside the job workspace, but that directory is neither restored nor saved as a GitLab cache. When measuring baselines, run the job in isolation or in a dedicated test pipeline so two jobs do not contend for CPU, network, or runners simultaneously.

Record the total job duration reported by GitLab and the duration of the dependency install command. Take multiple runs to smooth out transient network jitter; the median is typically more informative than a single run. Note the runner, image, commit, and cache state so comparisons remain reproducible.

## Adding a Cache Keyed to the Lockfile

For npm, consider caching the package download directory rather than blindly caching `node_modules/`. `npm ci` rebuilds `node_modules` from the lockfile and deletes the existing directory before installing, meaning a cached `node_modules` may be wiped as soon as the job begins. Caching `.npm/` lets npm reuse downloaded packages while still installing accurately from `package-lock.json`.

```yaml
install_with_cache:
  stage: test
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-linux-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - time npm ci --cache .npm --prefer-offline
```

In this example:

- `cache:key:files` derives a key from the contents of `package-lock.json`. When dependencies change and the lockfile updates, a new key is used.
- `prefix` isolates caches by OS or runtime to avoid reusing incompatible data across environments.
- `paths` saves only the `.npm/` directory inside the project workspace.
- `pull-push` downloads the cache if present and uploads the updated cache afterward; this is the default policy when unspecified.

For projects using pnpm, pip, or Maven, cache the tool's download/repository directory and include the lockfile or dependency descriptor in the key. Avoid using one shared key across multiple runtimes or operating systems if cached data is incompatible.

## Choosing Cache Keys and Sharing Scope

The cache key dictates which cache jobs read and write. Keys that are too broad can reuse incompatible data; keys that are too narrow yield low reuse.

Factors to consider:

- **Lockfile:** include `package-lock.json`, `pnpm-lock.yaml`, `poetry.lock`, or equivalent so the cache rotates when dependencies change.
- **Runtime and OS:** add a prefix such as `linux-node22` or `python312-linux` when caches depend on the environment.
- **Branch or job group:** include the branch in the key only if caches need branch isolation. If all branches can safely share a package download cache, a shared key raises the hit rate.
- **Trust level:** never share caches holding sensitive data across jobs or projects with differing access permissions.
- **Compatibility:** compiler output or binary caches depend on architecture, toolchain, and flags and need stricter keys than package download caches.

GitLab can append suffixes separating caches for protected and unprotected refs per project settings. Verify your GitLab version's behavior when designing caches across protected and unprotected branches; never use cache to store secrets.

## Measuring Cache Hits, Transfer Overhead, and Total Time

On each run, record at least the following metrics:

| Metric | How to Obtain | Meaning |
| --- | --- | --- |
| Total job duration | Duration shown on the job or pipeline page. | Actual user-perceived runtime, including cache restore and save. |
| Main command duration | `time` or timestamps around the install/build command. | Shows whether the cache actually speeds up the core workload. |
| Cache hit/miss | Read the job trace: look for cache check, download, successful extraction, or cache not found messages. | Measures how often the job restores the expected cache. |
| Restore duration | Download and extraction timings in job trace/runner logs if logged. | Reveals cache read overhead. |
| Save duration | Archiving and upload timings in job trace/runner logs. | Reveals cache write overhead. |
| Cache size | Archive size or bytes transferred reported by logs/runner/object storage. | Spots bloated caches or contents with low reuse. |

For example, if 8 out of 10 eligible runs restore the cache successfully, the hit rate is 80%. Distinguish cache misses caused by a new key from cases where the runner failed to reach the cache; those two causes require different fixes.

Net savings can be calculated as:

\[
\text{Net savings} = \text{Median uncached duration} - \text{Median cached duration}
\]

If positive, caching shortens the job in this measurement. If zero or negative, caching delivers no time benefit in the current experiment. You can also examine the percentage improvement:

\[
\text{Improvement (\%)} = \frac{T_{\text{uncached}} - T_{\text{cached}}}{T_{\text{uncached}}} \times 100
\]

Here, \(T_{\text{cached}}\) must be the total job duration including restore and save, not just the dependency installation command time. If caching makes the core command faster yet slows down the total job, shrink the cache or reconsider what is being cached.

## Designing Cold-Cache and Warm-Cache Experiments

To evaluate cache stability, distinguish two states:

- **Cold cache:** the key has no data yet or the runner cannot restore a cache. This run typically downloads dependencies from upstream and may upload a new cache.
- **Warm cache:** the key already has a compatible cache and the runner restores it successfully. This is the state used to evaluate reuse benefits.

An experiment workflow can follow these steps:

1. Pick a fixed commit and record the runner, image, lockfile, concurrency, and network conditions.
2. Run the baseline with `cache: []`; record total duration and dependency installation duration.
3. Pick an isolated test cache key not previously used; run the cached job to measure the cold run and populate the cache.
4. Re-run the same job with the same key to measure warm runs.
5. Repeat runs, recording hit/miss, restore/save time, archive size, and total duration.
6. Compare the baseline median against warm runs; track cold runs separately because initial cache creation can be slower.
7. Test with a lockfile change to confirm keys invalidate at the right time.

Do not delete or purge a project's shared cache just to produce a cold run if doing so impacts other jobs. Use a dedicated test key/prefix or an isolated test environment.

## Controlling Cache-Writing Jobs

GitLab supports three primary policies:

| Policy | Behavior | When Suitable |
| --- | --- | --- |
| `pull-push` | Downloads cache before job and uploads cache after job. | Jobs creating or updating a shared cache. |
| `pull` | Only downloads cache; does not upload changes. | Cache-consuming jobs, especially when running in parallel. |
| `push` | Skips downloading beforehand; only uploads cache after job. | Jobs dedicated to creating caches from scratch or refreshing per design. |

If multiple concurrent jobs write to the same cache key and paths, archives can overwrite each other in completion order. Outcomes depend on whichever job finishes last and can produce unstable caches.

A more controllable pattern uses one cache-preparation job with `pull-push`, while test jobs use `pull`:

```yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-linux-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-linux-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

`prepare_npm_cache` creates or updates the cache. `unit_tests` only restores the cache without re-uploading, preventing parallel test jobs from overwriting the cache. Measure this pattern in practice: adding a cache-preparation stage also takes time and may not pay off if the pipeline has only one job installing dependencies.

For the `test` stage job to restore the cache, both jobs' runners must share a cache backend or the same local cache area. If they run on runners that do not share caches, `unit_tests` may miss even with an identical key.

## Oversized Caches Can Slow Down Pipelines

The larger the cache, the more storage, bandwidth, compression time, and extraction time it consumes. A cache containing many small files can also incur high metadata overhead even if total size appears modest.

Before expanding a cache, ask:

- Which data is genuinely reused across multiple runs?
- Does the tool delete or overwrite that data during dependency installation?
- What percentage of the cache is actually used on the next run?
- Does the cache contain old build files or obsolete data?
- Do restore and save take longer than the time saved?

For example, caching all of `node_modules/` can be huge and gets deleted by `npm ci` before reinstalling. Caching `.npm/` is smaller, serves package downloads, and usually reuses more efficiently. Nonetheless, measure on your real repository because effectiveness depends on dependencies, network, and runners.

## Runners and Distributed Cache Affect Results

Caches may live on a runner's local filesystem or in a shared storage backend if the runner is configured for distributed caching. If pipelines run across multiple runners that do not share caches, jobs can miss even with identical keys.

In multi-runner environments:

- Confirm runners use the same cache backend, endpoint configuration, and appropriate permissions when sharing is needed.
- Track cache hits per runner; one runner having a high hit rate while another always misses indicates caches exist only locally.
- Account for network transfer costs and remote storage latency.
- Never assume two jobs with the same key always see the same archive if they use different backends or cache scopes.

If distributed caching is unavailable, you can pin cache-needing jobs to more consistent runners. However, runner pinning can reduce scaling capacity and increase queuing; compare total pipeline duration rather than looking solely at hit rates.

## Never Put Secrets or Mandatory Outputs in Cache

Caches can be shared across multiple runs and jobs by key and policy. Never use cache to store tokens, private keys, passwords, credential config files, or sensitive data. Anyone with access to the cache or related jobs may be able to read archive contents depending on configuration and backend.

Never use cache in place of artifacts for mandatory outputs such as release binaries, JUnit reports, or files requiring exact handoff to a deploy job. Caches can be lost, overwritten, or fail to restore. Use artifacts and configure retention and download permissions appropriately.

## When Should You Shrink or Drop Caching?

| Measurement Result | Decision to Consider |
| --- | --- |
| Warm cache significantly reduces total job duration; hit rate is stable | Keep caching; continue monitoring size and efficiency trends. |
| Install command is faster, yet restore/save makes total job slower | Reduce cached paths, exclude low-reuse files, or drop caching. |
| Low hit rate due to constantly changing keys | Audit keys; add fallback keys only when fallback data is compatible and verifiable. |
| Cache overwritten by multiple concurrent jobs | Designate one writer job, use `pull` for consumers, or split keys by workload. |
| Cache causes flaky failures or stale data | Tighten keys, cache only regenerable data, and ensure pipeline runs cleanly on empty cache. |
| Cache saves negligible time | Consider removing caching to reduce complexity and storage cost. |

A good cache delivers measurable benefit at reasonable cost. There is no need to cache every directory simply because GitLab supports it.

## Practice

1. Pick a dependency-installation job with noticeable runtime; pin the commit, runner, image, and lockfile.
2. Run a baseline with `cache: []`, recording total duration and dependency installation command duration.
3. Add a cache for the package manager download directory keyed by lockfile and runtime prefix.
4. Run one cold-cache run and multiple warm-cache runs; record hit/miss, restore/save duration, archive size, and total duration.
5. Compute medians and net savings; determine whether caching makes the overall job faster.
6. Test another key or trim cache paths to observe how archive size affects performance.
7. If multiple jobs consume the cache, switch them to `policy: pull` with one writer job; compare stability.
8. Modify the lockfile to confirm the cache key changes and the job still succeeds on a cache miss.

Once completed, you can make caching decisions grounded in real timings, hit rates, and transfer overhead. The goal is shortening total pipeline duration with small, well-scoped caches that can be discarded without affecting build or test correctness.
