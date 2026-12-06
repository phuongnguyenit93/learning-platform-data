# Cache Is for Speed Optimization and Does Not Replace Artifacts

In GitLab CI/CD, many jobs need to repeatedly download the same dependencies or regenerate identical intermediate data. Installing packages, downloading compiler dependencies, or preparing libraries can account for most of the pipeline duration. `cache` helps reuse regenerable data across runs to reduce wait times and download volume.

Cache is designed to **speed up** execution, so pipelines must continue to work properly even when the cache does not exist yet, is deleted, expires, or is not restored by the runner. Output files that subsequent jobs strictly require must be passed using `artifacts` or stored in an appropriate registry/storage. Understanding this boundary is foundational for configuring caches with proper keys, avoiding stale data, and keeping pipelines free from dependencies on unguaranteed state.

## 1. What Problems Does Cache Solve?

Suppose a Node.js application has multiple jobs running `npm ci`. On each run, the package manager has to download dependencies from the registry. If the dependencies have not changed, most of the downloaded data can be reused.

Cache allows jobs to store reusable directories, for example:

- Package download caches for npm, pip, Maven, or Gradle.
- Compiler and build tool caches.
- Dependency caches for frameworks or code analysis tools.
- Intermediate data that can be regenerated from source and configuration.

Cache should not hold the unique output of a single build, mandatory reports, or release packages that a downstream job needs exact access to. Such data belongs in artifacts or a registry.

## 2. Distinguishing Cache and Artifacts

Both mechanisms can transfer files between jobs, but their purposes and reliability differ.

| Criterion | Cache | Artifact |
|---|---|---|
| Purpose | Speed up execution by reusing regenerable data. | Store a job's output for downloading, inspection, or passing to another job. |
| Data source | Can be created or updated by multiple jobs using the same cache key. | Tied to the job that created the artifact. |
| Availability | Not guaranteed; cache may fail to restore or be deleted. | Managed by GitLab according to artifact configuration and expiration policies. |
| Selection | `cache:key`, `cache:paths`, `cache:policy`. | `artifacts:paths`, `artifacts:reports`, `expire_in`. |
| Examples | Package manager download cache, compiler cache. | `dist/`, binary files, test reports, dotenv reports. |
| On data loss | The job must be able to re-download or regenerate the data. | Dependent jobs may lack required outputs and should be treated as a pipeline failure. |

For example: `.npm/` is a cache to reduce dependency downloads; `dist/` is an artifact containing build output needed by the deployment job.

```yaml
build_app:
  stage: build
  image: node:22-alpine
  cache:
    key:
      files:
        - package-lock.json
      prefix: npm
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

In this example, `.npm/` can be reused in subsequent runs. `dist/` is saved as an artifact of the build job. If the cache is lost, `npm ci` can still re-download the dependencies; if the `dist/` artifact is missing in the deployment job, that is an output issue requiring investigation.

## 3. Declaring Cache in `.gitlab-ci.yml`

Cache is configured inside a job using the `cache` keyword:

```yaml
unit_tests:
  stage: test
  image: node:22-alpine
  cache:
    key: npm-dependencies
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Basic attributes:

| Attribute | Role |
|---|---|
| `key` | Cache identifier. Jobs using the same key can share a cache area if the backend and runner policy allow it. |
| `paths` | List of paths to save and restore. Paths are relative to the project's working directory. |
| `policy` | Determines whether a job pulls the cache, both pulls and pushes, or only pushes. |
| `when` | Determines when the cache is uploaded based on job status. |
| `fallback_keys` | List of fallback keys when the primary key has no cache, if supported by the GitLab version in use. |

`paths` must point to the exact directory used by the tool. Declaring a directory to cache while the package manager writes data elsewhere yields no benefit. For paths outside the project workspace, check runner and tool limitations; the easiest approach to manage is placing the cache directory inside the project, such as `.npm/` or `.cache/pip/`.

## 4. Choosing an Appropriate Cache Key

The cache key determines which jobs can reuse data from other jobs. A key that is too generic can cause incompatible dependencies or environments to share a cache. A key that is too specific lowers the cache hit rate and duplicates data.

### Static Key

```yaml
cache:
  key: npm-cache
  paths:
    - .npm/
```

A static key fits when cached data can be shared across jobs in the same scope and the package manager verifies dependencies against the lockfile on its own. However, if multiple branches or tool versions have different configurations, a static key can cause unintended sharing.

### Branch- or Ref-Based Key

```yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  paths:
    - .npm/
```

A ref-based key separates caches between branches. `CI_COMMIT_REF_SLUG` is normalized for safe use in key names. This is useful when branches have differing dependencies or development workflows, though it can create many nearly identical cache copies.

### Lockfile-Based Key with `key:files`

For dependency caches, the lockfile is usually the right signal to determine when a cache needs refreshing:

```yaml
cache:
  key:
    prefix: npm
    files:
      - package-lock.json
  paths:
    - .npm/
```

GitLab generates part of the key based on the contents of the listed files. When `package-lock.json` changes, the key changes and the job starts using a new cache area. This ties the cache to the dependency versions rather than only to the branch name.

`key:files` works well when the chosen file exists in the repository and reflects dependencies. For example:

- Node.js: `package-lock.json`, `yarn.lock`, or `pnpm-lock.yaml`.
- Python: `poetry.lock`, `uv.lock`, or the corresponding lockfile for your tool.
- Ruby: `Gemfile.lock`.
- Java: lockfiles or dependency descriptor files appropriate for the tool in use.

Do not choose a file that changes frequently without affecting dependencies as a cache key, as that causes unnecessary cache invalidations. Conversely, if dependencies are governed by multiple files, consider including all critical files in the key.

### Key with Prefix and Fallback

`prefix` can distinguish cache types, while `fallback_keys` allows looking up a fallback cache if the primary key does not yet have data:

```yaml
cache:
  key:
    prefix: npm
    files:
      - package-lock.json
  fallback_keys:
    - npm-default
  paths:
    - .npm/
```

A fallback can help a new branch reuse a baseline cache before creating its own. However, a fallback is only an optimization; the package manager must still verify and install the exact dependencies per the lockfile. Check your GitLab and runner versions to confirm `fallback_keys` support before adopting it.

## 5. `cache:policy` Controls Download and Upload

GitLab provides three common policies:

| Policy | Behavior | Use Case |
|---|---|---|
| `pull-push` | Downloads the cache before the job and uploads it after the job. This is the default. | A job that both needs existing data and may update the cache. |
| `pull` | Only downloads the cache; does not upload a new copy. | Test/lint jobs that consume a cache created by another job. |
| `push` | Skips downloading the cache before the job; only uploads after running. | Jobs dedicated to preparing or refreshing the cache. |

Example of a cache-consuming job:

```yaml
unit_tests:
  stage: test
  cache:
    key: npm-dependencies
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

This job restores the cache if available, then runs `npm ci`. If the cache does not exist or cannot be downloaded, the package manager still fetches dependencies from the registry.

### Separating Cache Preparation and Consumption Jobs

When multiple jobs share the same cache key, leaving all of them as `pull-push` can cause several jobs to upload different versions of the cache nearly simultaneously. You can designate one job to update the cache while the remaining jobs only read from it:

```yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  image: node:22-alpine
  cache:
    key:
      prefix: npm
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22-alpine
  cache:
    key:
      prefix: npm
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

The `prepare_npm_cache` job only uploads the cache after running. `unit_tests` only restores the cache, avoiding multiple test jobs overwriting the shared cache. This example assumes the jobs share the same lockfile and cache backend configuration. `npm ci` still verifies and installs dependencies strictly per the lockfile; the cache simply helps reuse downloaded data.

## 6. When Is Cache Restored and Saved?

For a job with a cache, the Runner typically performs steps in the following general flow:

1. Prepare the job workspace.
2. Locate and download the cache matching the key and declared paths.
3. Download required artifacts according to the job's dependency configuration.
4. Run `before_script` and `script`.
5. If the job meets upload conditions, archive and save the new cache.
6. Finalize artifact handling and finish the job.

The exact ordering of certain operations can depend on the Runner version and executor. What matters is that the cache is restored before the script needs it and is only uploaded according to the configured `policy` and `when`.

`cache:when` can be used to control uploads:

```yaml
cache:
  key: npm-dependencies
  paths:
    - .npm/
  when: on_success
```

Common values are `on_success`, `on_failure`, and `always`. The default is `on_success`. For dependency caches, it is usually best to update only after a successful job to avoid saving incomplete state. Only use `always` or `on_failure` when there is a clear reason and the cached data remains safe even if the job fails.

## 7. Node.js Example: Caching npm Downloads and Build Artifacts

The following example shows how to use cache for package downloads while saving build outputs as artifacts:

```yaml
stages:
  - test
  - build

default:
  image: node:22-alpine
  cache:
    key:
      prefix: npm
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

unit_tests:
  stage: test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

build_app:
  stage: build
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

`default:cache` applies the default cache configuration to jobs that do not override it. Both jobs share the same lockfile-based key and the same `.npm/` directory. `unit_tests` uses the dependency cache to reduce package downloads; `build_app` generates `dist/` and stores it as an artifact. To minimize upload contention, you can switch to one `push` cache-preparation job and `pull` consumer jobs as shown in the previous section.

Do not blindly cache `node_modules/` when using `npm ci`, as this command deletes and reinstalls that directory. Caching the `.npm/` download directory is more suitable: npm can reuse downloaded packages while still rebuilding `node_modules` from the lockfile.

## 8. Python Example: Caching pip

For Python, you can place the pip cache inside the workspace so the Runner can save and restore it:

```yaml
python_tests:
  stage: test
  image: python:3.12-slim
  variables:
    PIP_CACHE_DIR: "$CI_PROJECT_DIR/.cache/pip"
  cache:
    key:
      prefix: pip
      files:
        - requirements.txt
    paths:
      - .cache/pip/
  script:
    - python -m pip install -r requirements.txt
    - pytest
```

A key based on `requirements.txt` creates a new cache when the dependency list changes. For projects using a lockfile such as `poetry.lock` or `uv.lock`, choose the lockfile as the key input to accurately reflect locked versions.

## 9. Cache Depends on the Runner and Storage Backend

Declaring `cache` in YAML is not enough to guarantee every job on every runner shares the cache. Runners need an appropriate cache storage mechanism.

Common scenarios:

- **A single fixed runner**: cache may be kept locally on the runner host per local configuration. A job routed to a different runner may not find that data.
- **Multiple runners or autoscaling**: if jobs run across multiple machines, configure a distributed cache backend or shared storage so runners can access the same cache.
- **Docker/Kubernetes executor**: container/pod filesystems may be deleted after the job; the cache must be saved by the Runner to a configured backend rather than relying solely on the container's ephemeral filesystem.
- **Remote cache backend**: object storage supported by the Runner can be used, such as S3-compatible storage, Google Cloud Storage, or Azure Blob Storage, depending on the version and deployment setup.

If cache hits are inconsistent, check the Runner logs to see whether the cache uploaded successfully, whether jobs use the same key, and whether runners share the same backend. Do not assume two jobs in the same project will automatically see the same cache just because they declare the same `cache:key`.

## 10. Cache Keys, Branches, and Protected Data

Caches can contain packages, intermediate files, or script-generated data. If pipelines with different trust levels share a cache, one job could read or overwrite data used by another job.

When designing keys, consider:

- Which branches or refs are allowed to share a cache.
- Whether the cache depends on lockfile, compiler, or runtime versions.
- Whether protected and unprotected branches have separate caches under GitLab settings.
- Whether jobs from forks or untrusted merge requests could write to a cache used by release pipelines.
- Whether the cache contains authentication data or sensitive configuration files.

GitLab provides a mechanism to separate caches between protected and non-protected refs depending on project/instance settings. Do not enable cache sharing between the two groups just to boost hit rates if the pipelines do not share the same trust level. Check the cache protection options in your GitLab instance and configure keys and fallbacks accordingly.

Never store tokens, private keys, `.env` files, registry credentials, or configuration files containing secrets in a cache. Caches can be restored in later pipelines and shared among jobs with the same key. Provide secrets via CI/CD variables or a secret manager, restricted to the jobs that need them and scoped by protected ref/environment policies.

## 11. Avoiding Stale Caches and Cache-Sharing Errors

Caches can cause hard-to-diagnose errors if keys do not accurately reflect dependencies or the environment.

### Key Does Not Change When Dependencies Change

If a static key is used for every run, stale cache entries may persist after the lockfile changes. Package managers generally verify dependency correctness, but mismatched caches can still bloat storage or cause unpredictable behavior. Use `key:files` with the lockfile to generate a new key when dependencies change.

### Two Jobs Uploading to the Same Key

When multiple jobs use `pull-push` with the same key, the job that finishes later can upload a different cache to the same storage location. If the jobs produce different contents, the resulting cache depends on which job uploaded last. Use one dedicated upload job and `pull` for the others, or split keys by environment, ref, or workload.

### Cache Shared Across Incompatible Environments

Dependencies may depend on OS, CPU architecture, runtime version, or compiler. For example, a cache with native packages built on Linux will not necessarily work on Windows or a different architecture. Include environment identifiers in the key/prefix, or isolate runner pools and cache scopes appropriately.

### Missing Cache

A cache miss is normal: first run, new key, expired cache, a different runner without a shared backend, or a cleared cache. Jobs must proceed by downloading or regenerating the data. If a job fails solely because the cache was not found, the design treats the cache as mandatory data; fix the script so it has a cache-free path.

## 12. Refreshing and Clearing Cache

When a cache is corrupted or needs refreshing, you can:

1. Change the key by updating the prefix or changing the lockfiles referenced in `key:files`.
2. Use a new key for the workload after changing the runtime or compiler.
3. Use GitLab's clear cache feature with appropriate administrative permissions.
4. Inspect and clean up caches on the runner backend or object storage according to operational policies.

Changing the key is usually a controlled way to start a fresh cache area without wiping all existing data. Clearing the cache may temporarily slow down subsequent pipelines while dependencies re-download; it must not alter the correctness of build or test results.

## 13. Troubleshooting When Cache Does Not Work

When jobs still download full dependencies or cache restoration fails, check in this order:

1. Confirm `cache:paths` points to the exact directory the tool actually uses.
2. Check job logs for messages indicating cache found, downloaded, uploaded, or cache miss.
3. Compare `cache:key` between the cache-producing job and the cache-consuming job; inspect prefix, ref, and lockfiles.
4. Confirm the producing job uploaded successfully and was not skipped due to `policy` or `when`.
5. Check whether the selected runner uses the same cache backend or distributed cache as the previous runner.
6. Verify object storage access permissions, endpoint configuration, bucket, credentials, and storage capacity if using a remote backend.
7. Check whether caches are separated between protected and unprotected refs or across environments.
8. Test running the job with an empty cache to ensure the script still downloads/regenerates dependencies and produces valid results.

Cache is an observable optimization. Runner logs and backend metrics help distinguish a normal cache miss from upload/download failures, mismatched keys, or storage misconfigurations.

## 14. Common Misconceptions

- **Using cache instead of artifacts**: cache is not guaranteed to exist and does not represent a job's official output; use artifacts for files strictly required by downstream jobs.
- **Caching the entire workspace**: easily pulls build files, logs, or unnecessary data into the cache; select only genuinely useful dependency/cache directories.
- **Using a static key for all dependencies**: lockfile or runtime changes can make the cache incompatible; key by lockfile and environment.
- **Caching `node_modules/` when running `npm ci`**: `npm ci` deletes and rebuilds this folder; caching the npm download directory is usually better suited.
- **Setting every job to `pull-push` on the same key**: multiple jobs can race to upload and overwrite the cache; consider one push job and pull for the rest.
- **Assuming all runners share the cache**: local or autoscaling runners may not share a filesystem; configure a distributed cache when needed.
- **Storing secrets in the cache**: caches can be reused by other pipelines; never place credentials or sensitive files there.
- **Treating a cache miss as a pipeline error**: caches can be absent; scripts must be able to download or regenerate the data.

## 15. Key Takeaways

Cache is a speed optimization mechanism that reuses regenerable data. Artifacts store job-bound outputs and serve to pass exact results to downstream jobs. Choose cache keys that reflect lockfiles and the environment, cache only the directories truly needed, use `policy` to control downloads and uploads, and configure a runner backend aligned with how jobs are distributed. Never store secrets in a cache and always ensure pipelines run properly on an empty cache. Maintaining this boundary reduces pipeline duration without compromising the reliability of builds, tests, and releases.
