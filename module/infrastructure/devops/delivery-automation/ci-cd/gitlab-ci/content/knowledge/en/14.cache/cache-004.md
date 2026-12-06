# Fallback Keys and Handling Cache Misses

This lesson belongs to the **Cache** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

Caches help jobs reuse data downloaded or generated in previous runs, such as dependency packages and intermediate build tool data. However, a cache may not exist yet, may not be shared across Runners, or may have changed after dependency updates. If a job looks up only a single cache key, the first run on a new branch often has to re-download all dependencies.

GitLab supports **fallback keys** so jobs can attempt to restore a cache from backup keys when the primary key is missing. This lesson explains the lookup order, how to choose branch-based fallback keys, and how jobs proceed when all caches are absent.

After this lesson, you will be able to:

- Explain the primary cache key, `fallback_keys`, and the global fallback key.
- Describe the order in which GitLab searches for caches and the stop condition once a cache is found.
- Design a fallback key chain from the current branch to the default branch and shared caches.
- Distinguish a cache miss from a job execution failure.
- Understand how `policy`, `when`, and protected/non-protected cache isolation affect fallbacks.
- Diagnose cases where a fallback is not found or a restored cache is no longer compatible.

## 1. A Cache Miss Is Normal

Cache is a performance optimization, not mandatory data required for a job to succeed. Any job that installs dependencies must be able to download or regenerate them when no cache is available.

A cache miss occurs when the Runner cannot find an archive matching the cache key to restore. Common causes include:

- It is the first time the job or branch uses that cache key.
- The cache was manually cleared or the key changed.
- The job runs on a different Runner and local caches are not shared.
- The cache backend or distributed cache is temporarily unavailable. This may produce access or archive transfer errors in the logs rather than a simple normal cache miss.
- The effective cache key differs from expected due to variables, protection suffixes, or an incremented index after clearing the cache.
- Another branch's cache exists but cannot be shared due to protected branch policies.

When no cache is present, GitLab Runner still runs the job. The dependency installation or build commands in `script` must regenerate the required data. With an appropriate cache upload configuration, the Runner can save the new data after the job finishes for future runs.

Never design a job that depends on a cache being guaranteed to exist. If a file is a mandatory output needed by a downstream job in the same pipeline, consider `artifacts` and `needs`/`dependencies`; cache is better suited for regenerable data.

## 2. Cache Lookup Order

GitLab has three layers of restoration keys:

1. **Primary cache key**: the value in `cache:key`.
2. **Per-cache fallback keys**: the `cache:fallback_keys` list, tried in exact declaration order.
3. **Global fallback key**: the key set in the `CACHE_FALLBACK_KEY` variable.

GitLab stops searching immediately once a cache is successfully restored. Remaining keys are not tried for that cache entry.

~~~mermaid
flowchart TD
    A[Job starts restoring cache] --> B{Found cache:key?}
    B -->|Yes| H[Extract cache and continue job]
    B -->|No| C{More fallback_keys?}
    C -->|Yes| D[Try next fallback key]
    D --> E{Found cache?}
    E -->|Yes| H
    E -->|No| C
    C -->|No| F{CACHE_FALLBACK_KEY set?}
    F -->|Yes| G[Try global fallback key]
    G --> I{Found cache?}
    I -->|Yes| H
    I -->|No| J[Run job without cache]
    F -->|No| J
~~~

Each cache entry supports up to **5 fallback keys**. Fallback keys are searched sequentially, so place the closest match at the top of the list and more general keys at the bottom.

For example, a feature branch might search in this order:

| Order | Cache Key | Purpose |
|---:|---|---|
| 1 | npm-feature-login | Cache specific to the current branch. |
| 2 | npm-main | Most recent cache from the default branch. |
| 3 | npm-seed | Shared seed cache as a starting point. |
| 4 | CACHE_FALLBACK_KEY (if declared) | Project-wide global fallback cache. |

If `npm-main` has a cache, GitLab stops at step 2. It does not merge contents from `npm-feature-login`, `npm-main`, and `npm-seed`; only the first archive found is restored.

## 3. Declaring Per-Cache Fallback Keys

`fallback_keys` lives inside a cache entry at the same level as `key`, `paths`, and `policy`. Example:

~~~yaml
dependencies:
  stage: build
  image: node:22
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-$CI_DEFAULT_BRANCH"
      - "npm-seed"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
~~~

In this example:

- The primary cache is named after the current branch, such as `npm-feature-login`.
- If no branch cache exists, the Runner tries `npm-main` when the default branch is `main`.
- If the default branch cache also does not exist, the Runner tries `npm-seed`.
- If no cache is found, `npm ci` still downloads the required packages according to `package-lock.json`.

The `.npm/` path stores npm's package download cache. `npm ci` still respects the lockfile and validates dependencies against the manifest; the cache simply reduces re-downloading already cached packages. Never treat the cache directory as the authoritative source for dependency versions.

### Choosing Fallback Keys by Compatibility

A fallback cache must contain content compatible with the running job. A sensible ordering is typically:

1. Current branch cache.
2. Default branch cache in the same project.
3. Seed or shared cache with the same runtime/toolchain.

For instance, a cache holding packages downloaded for Node.js 22 should not serve as a shared fallback for a Node.js 18 job if cache format or contents depend on runtime version. Include the runtime or operating system in the key prefix:

~~~yaml
cache:
  key: "npm-node22-$CI_COMMIT_REF_SLUG"
  fallback_keys:
    - "npm-node22-$CI_DEFAULT_BRANCH"
    - "npm-node22-seed"
  paths:
    - .npm/
~~~

Do not configure an overly broad fallback just to inflate the cache hit rate. A cache with the wrong version or architecture can slow down jobs, cause unpredictable errors, or introduce incompatible data.

## 4. Global Fallback Key via CACHE_FALLBACK_KEY

If multiple cache entries across a project need a common fallback key, you can set the `CACHE_FALLBACK_KEY` variable. This is a global fallback key checked by the Runner after the primary cache key and the entry's `fallback_keys`.

~~~yaml
variables:
  CACHE_FALLBACK_KEY: "shared-dependencies-node22"

install_dependencies:
  image: node:22
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-$CI_DEFAULT_BRANCH"
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
~~~

With the example above, the Runner searches caches in this order:

1. `npm-$CI_COMMIT_REF_SLUG`.
2. `npm-$CI_DEFAULT_BRANCH`.
3. `shared-dependencies-node22`.

The global fallback key is not declared inside `cache:fallback_keys`; it is supplied via the `CACHE_FALLBACK_KEY` variable. If a job declares multiple cache entries and one entry misses, the global fallback may be downloaded for each missing entry. Therefore, avoid using the global fallback as one massive archive containing every type of dependency.

### When to Use Per-Cache Fallback vs. Global Fallback?

| Mechanism | Scope | Suitable Use Case |
|---|---|---|
| `fallback_keys` | Single cache entry | Branch cache with its own backup chain, e.g. branch → default branch → seed. |
| `CACHE_FALLBACK_KEY` | Job/project global fallback key | Multiple cache entries that can share a compatible baseline cache. |

When there is only one cache entry or caches have different lifecycles, per-cache fallbacks are usually clearer and easier to control. Global fallback is convenient for shared caches, though sharing scope and compatibility require attention.

## 5. What Happens After a Fallback Is Found?

Fallback keys only control **cache restoration**. They do not change the job's primary cache key.

With `policy: pull-push` (default):

- At job start, the Runner tries the primary cache key and then the fallback keys.
- If a fallback is found, the Runner downloads and extracts that archive into the workspace.
- The script runs with the restored data and may add to or update the cache.
- When the job finishes successfully, the Runner saves the cache under the job's **primary cache key**, without overwriting the fallback key that was read.

This allows a new branch to start from the default branch's cache and then build its own dedicated cache.

~~~yaml
test:
  stage: test
  image: python:3.12
  cache:
    key: "pip-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "pip-$CI_DEFAULT_BRANCH"
      - "pip-seed"
    paths:
      - .cache/pip/
    policy: pull-push
  script:
    - python -m pip install --cache-dir .cache/pip -r requirements.txt
    - pytest
~~~

If branch `feature-x` has no cache of its own but restores `pip-main`, after the job succeeds the Runner saves the new data under `pip-feature-x`. Subsequent runs on that branch can use its dedicated cache.

### How policy Affects Fallbacks

| `cache:policy` | Restores Cache at Job Start | Saves Cache at Job End |
|---|---|---|
| `pull-push` (default) | Yes; tries primary key and fallbacks. | Yes, under the primary key if save conditions allow. |
| `pull` | Yes; tries primary key and fallbacks. | No. |
| `push` | Does not download cache; no fallback lookup for restoration. | Yes, under the primary key if save conditions allow. |

If a job only consumes the cache and should not update a shared archive, set `policy: pull`. If a job is dedicated to creating the cache, use `policy: push`. For pipelines with many parallel consumers, one cache-preparation job can use `pull-push` or `push`, while consumer jobs use `pull` to avoid overwriting each other.

### when Determines Save Timing

`cache:when` controls cache upload based on job status:

- `on_success` is the default: saves cache only when the job succeeds.
- `on_failure`: saves cache only when the job fails.
- `always`: saves cache regardless of whether the job succeeds or fails.

`when` does not alter the fallback lookup order at job start. For example, `policy: pull` still restores fallbacks without uploading; `when: always` does not make a job with `policy: pull` start uploading.

Only use `on_failure` or `always` when cached data remains safe and consistent after a failure. If a job fails midway through updating dependencies, saving partial state can cause the next run to encounter further errors.

## 6. When No Cache Is Found

If the primary cache key, all fallback keys, and the global fallback key have no archive, the Runner continues executing the job without restoring a cache. This is not a pipeline configuration error and does not automatically fail the job.

The job must include a step to regenerate the data:

~~~yaml
install:
  stage: build
  image: node:22
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-$CI_DEFAULT_BRANCH"
      - "npm-seed"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
~~~

Without a cache, `npm ci` downloads packages according to the lockfile. If the job succeeds, the Runner can upload the `.npm/` directory under the key `npm-$CI_COMMIT_REF_SLUG`. The next run on the same branch can reuse that newly created cache.

To handle cache misses properly:

- Keep dependency installation or generation commands in `script`; never skip them just because a cache is expected.
- Pin dependency versions using a lockfile or equivalent lock mechanism.
- Never place a job's sole mandatory output inside a cache.
- Inspect cache restoration logs to distinguish a normal cache miss from backend access errors.
- Accept that the first run will be slower; the goal of fallbacks is to reduce the cost of subsequent runs.

## 7. Protected and Non-Protected Caches Affect Fallbacks

GitLab can isolate caches between protected and unprotected branches/tags. When **Use separate caches for protected branches** is enabled, GitLab appends the corresponding suffix to the cache key and per-cache fallback keys:

- `-protected` for the protected cache group.
- `-non_protected` for the non-protected cache group.

As a result, `npm-main` in your configuration may actually be stored under an internal name with a protection suffix. A job from an unprotected branch may not find a protected branch's cache even though the key base before the suffix matches.

The global fallback key is an exception: GitLab does not append `-protected`/`-non_protected` suffixes to the global fallback key. Consequently, the global fallback can be shared across the protection boundary if configuration and permissions allow. Place only non-sensitive, compatible data in the global cache; never use it to share credentials, secret config files, or restricted data.

Do not enable `cache:unprotect: true` merely to fix a cache miss. This option allows caches to be shared between protected and unprotected branches; users without access to protected branches could read and write cache keys used by protected branches. Only consider it when every Developer in the project is trusted and cached contents pose no security risk.

## 8. Cache Fallbacks and Clearing Caches

When clearing caches manually from the GitLab UI, GitLab increments an internal cache index. Per-cache fallback keys are handled the same way as primary cache keys and also receive the index. Thus, after clearing caches, a fallback key with the same YAML name will be looked up under the new internal name.

There are two ways to refresh caches:

1. **Change the cache key:** add a version to the key, e.g. `npm-v2-$CI_COMMIT_REF_SLUG`. This creates a new cache namespace and leaves old caches until storage cleanup removes them.
2. **Manual cache clear:** use **Clear runner caches** on the Build > Pipelines page. Subsequent runs use the new index.

When changing keys, update fallback keys as well if they should also move to the new namespace. If you only change the primary key while fallbacks still point to the old cache, jobs may unexpectedly keep restoring stale data.

Do not clear caches simply because a job failed. First verify whether the cache is genuinely corrupted or the failure stems from scripts, lockfiles, toolchains, or Runner configuration. If dependencies are not pinned, clearing the cache can cause a fresh install to pull newer upstream versions and alter pipeline results.

## 9. Designing Safe and Effective Fallback Keys

A solid strategy balances cache hit probability, compatibility, and security boundaries.

### Choosing Suitable Content to Cache

Recommended to cache:

- Package manager download directories such as `.npm/`, `.cache/pip/`, or `vendor/bundle/`.
- Downloaded dependencies that can be re-verified via lockfiles or package manager metadata.
- Regenerable intermediate build data compatible with the running runtime/architecture.

Avoid caching:

- Access tokens, passwords, private keys, or files containing secrets.
- Release artifacts requiring exact retention or handoff between jobs.
- Mandatory outputs that downstream jobs cannot regenerate themselves.
- Directories that may hold data from multiple projects or trust levels.

### Designing a Fallback Chain

Example strategy for a Node.js project:

~~~yaml
default:
  cache:
    key: "npm-node22-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-node22-$CI_DEFAULT_BRANCH"
      - "npm-node22-seed"
    paths:
      - .npm/
    policy: pull-push

stages:
  - build
  - test

install_dependencies:
  stage: build
  image: node:22
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build

unit_tests:
  stage: test
  image: node:22
  cache:
    key: "npm-node22-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-node22-$CI_DEFAULT_BRANCH"
      - "npm-node22-seed"
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Here, the dependency-installation job can update the branch cache. The test job only pulls the cache without uploading, preventing parallel jobs from contending to write the same archive. Both jobs can fall back to the default branch or seed cache when their branch cache does not exist yet.

In real configurations, you can use YAML anchors to reuse the cache definition and override only `policy` per job. Note that `default:cache` does not merge with job-level cache declarations: if a job defines its own `cache`, the default cache configuration is replaced. Therefore, either inherit via YAML anchors or repeat all required fields.

### Ensuring Fallbacks Do Not Mask Dependency Errors

Fallback caches should only help the package manager work faster. Let the package manager verify dependencies using lockfiles, checksums, or appropriate metadata. For binary caches, include OS, CPU architecture, compiler version, and runtime in the key whenever those factors affect compatibility.

If a fallback lets a job start faster but frequently forces re-downloads or cache repairs, revisit the key strategy. Keys that are too specific cause frequent misses; keys that are too broad lead to incompatible caches and difficult troubleshooting.

## 10. Diagnosing When Fallbacks Do Not Work

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Primary key misses and no fallback hits. | Archive does not exist yet or fallback name is incorrect. | Compare variable-expanded keys against Runner logs. |
| Default branch fallback not found from feature branch. | `-protected`/`-non_protected` suffixes result in different internal names. | Check protected branch cache isolation settings and ref status. |
| Cache exists on one Runner but another cannot restore it. | Cache stored locally only; no shared/distributed cache. | Use a shared Runner, shared storage, or properly configured distributed cache. |
| After clearing cache, old fallback is no longer found. | Internal cache index incremented. | Inspect key logs after clearing; verify fallback keys use the new index. |
| Cache hit occurs but dependencies still re-download. | Cache contains different package versions, missing files, or package manager cannot reuse it. | Check lockfile, runtime, cache path, and install command. |
| Cache upload does not appear after job. | `policy: pull`, job failed with `when: on_success`, or cache backend upload error. | Check `policy`, `when`, and upload logs. |
| Job downloads global fallback multiple times. | Multiple cache entries missed; global fallback is attempted per missed entry. | Split caches by purpose and avoid oversized global archives. |
| Protected and non-protected jobs do not share cache. | Cache isolation policy is enabled. | Keep isolation if required; adjust policy only after evaluating risk. |
| Job runs slowly despite fallback hit. | Large cache archive, slow network transfer, or unsuitable fallback. | Trim `paths`, optimize runner/cache backend, and tune fallback order. |

When investigating, read logs in order: primary cache key, each fallback key, global fallback key, download/extraction result, and end-of-job upload result. This shows exactly where the job missed and whether no cache existed or the cache backend was unreachable.

## 11. Workflow for Designing and Testing Fallbacks

When adding a fallback to a cache:

1. **Define the primary cache:** set a key per branch or per job purpose.
2. **Identify compatibility scope:** list runtime, architecture, package manager, and lockfiles affecting cache contents.
3. **Select fallbacks:** prioritize the closest cache first, then default branch, then compatible seed/shared caches.
4. **Limit key count:** use at most 5 fallback keys and avoid duplicates.
5. **Decide on global fallback:** declare `CACHE_FALLBACK_KEY` only when multiple cache entries can genuinely share that archive.
6. **Choose policy:** use `pull-push` for cache-creating/updating jobs, `pull` for consumers, and `push` for upload-only jobs.
7. **Check save conditions:** determine whether `cache:when` needs to retain the cache when a job fails.
8. **Verify protection boundaries:** confirm fallbacks do not unintentionally bridge protected and unprotected refs.
9. **Test a cache miss:** use a new key or new branch to verify the job still installs dependencies and completes.
10. **Test a fallback hit:** populate the default branch cache, run a new branch, and check logs to confirm the fallback restores.
11. **Verify cache write:** with `pull-push`, confirm the new cache uploads under the branch's primary key.

## 12. Self-Check

**Scenario 1:** The primary cache key does not exist, and the first fallback key has a cache. Does GitLab continue checking subsequent fallback keys?

Answer: No. GitLab stops searching after successfully restoring the first matching cache.

**Scenario 2:** Neither the primary key, per-cache fallbacks, nor the global fallback is found. Does the job automatically fail?

Answer: No. The Runner continues running the job without a cache. The script must download or regenerate required data itself.

**Scenario 3:** A new branch restores a cache from the default branch with `policy: pull-push`. Under which key is the new cache uploaded?

Answer: Under the job's primary cache key—the key for the new branch. The fallback key is used to read initial data, not as the upload target.

**Scenario 4:** A job has `policy: pull`. Even with `fallback_keys` declared, does the Runner download a fallback cache?

Answer: Yes. `pull` allows restoring caches (including fallbacks) without uploading a cache after the job finishes.

**Scenario 5:** Why does the global fallback key require separate security consideration?

Answer: The global fallback key does not receive `-protected`/`-non_protected` suffixes like per-cache keys when cache isolation is enabled. It can become a cache shared across protection boundaries, so it should contain only non-sensitive, compatible data.

**Scenario 6:** A job hits a fallback cache, yet the package manager still downloads dependencies. What should be checked?

Answer: Check the lockfile, runtime/package manager version, cache path, and whether the fallback contents are compatible. Cache is only an optimization; the package manager still has to verify dependencies.

Fallback keys help new branches leverage existing caches while still creating isolated caches for subsequent runs. Understanding lookup order, upload policies, and protected cache boundaries lets you handle cache misses intentionally and keep pipelines running reliably even when no archive is available to restore.

## References

- [Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab CI/CD YAML syntax reference: cache](https://docs.gitlab.com/ci/yaml/#cache)
- [CI/CD caching examples](https://docs.gitlab.com/ci/caching/examples/)
