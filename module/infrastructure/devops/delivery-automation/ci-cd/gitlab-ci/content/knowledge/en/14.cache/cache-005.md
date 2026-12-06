# Pull, Push, Pull-Push Policies and Avoiding Write Contention

Cache helps GitLab CI/CD jobs reuse data across runs, such as downloaded dependencies, compilation data, or regenerable intermediate results. Used properly, cache cuts down on repeated downloads and processing time. However, cache is also data that multiple jobs can read and write. If multiple jobs share a cache key and update it simultaneously, the stored result may depend on whichever job finishes last.

GitLab provides the `cache:policy` attribute to decide whether a job downloads the cache, downloads and updates it, or only uploads it. The three standard values are `pull`, `push`, and `pull-push`. Picking the right policy clearly separates cache-producing jobs from cache-consuming jobs, reduces write contention, and keeps pipelines predictable.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. In the Cache chapter, learners understand how GitLab downloads and saves caches, choose policies by job role, design cache keys, and handle multiple jobs or pipelines writing to the same cache.

## Learning Objectives

After this lesson, learners will be able to:

- Explain when caches are downloaded and saved during a job's lifecycle.
- Distinguish the behavior of `pull`, `push`, and `pull-push`.
- Select appropriate policies for cache-creating jobs and read-only consumer jobs.
- Design cache keys based on lockfiles, runtimes, or components.
- Recognize write contention when multiple jobs update the same cache key.
- Use a controlled writer job, separate cache keys, or serialization mechanisms to reduce conflicts.
- Distinguish regenerable caches from artifacts that must be handed off between jobs.

## How Cache Works in the Job Lifecycle

When a job starts, GitLab Runner can download the cache matching the cache key and extract it into the workspace. After the script finishes, the Runner can archive the declared paths and upload a new cache to the cache store. Downloading and saving depend on `policy`, job status, cache configuration, and storage availability.

A basic cache declaration:

~~~yaml
test:
  stage: test
  cache:
    key: npm-dependencies
    paths:
      - .npm/
  script:
    - npm ci --cache .npm
    - npm test
~~~

In this example, `.npm/` is a cache directory inside the project workspace. When `policy` is omitted, GitLab uses the default `pull-push` behavior: downloading the cache before running the job and updating it afterward according to save conditions.

Cache is a performance optimization mechanism. Jobs must still run properly when the cache does not exist yet, is deleted, expires, fails to download, or is recreated. Never put a pipeline's sole mandatory output in a cache.

## The Three Cache Policies

### pull — Download Cache Only

`policy: pull` instructs the Runner to download the cache before running the job, without uploading any cache changes created during the job back to storage when it finishes.

~~~yaml
unit_test:
  stage: test
  cache:
    key: npm-dependencies
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

The job can read and use the cached data, and even write extra files to the local directory during execution. However, those changes are not pushed back to the shared cache.

`pull` suits multiple test or build jobs running in parallel when they need the same cache. Designating a single writer responsible for updating the cache prevents the other jobs from overwriting one another.

### push — Upload Cache Only

`policy: push` skips downloading any existing cache, but uploads the contents of the cache paths from the workspace after the job runs according to save conditions.

~~~yaml
refresh_cache:
  stage: prepare
  cache:
    key: generated-tool-cache
    paths:
      - .tool-cache/
    policy: push
  script:
    - rm -rf .tool-cache/
    - ./scripts/rebuild-tool-cache.sh --output .tool-cache/
~~~

This policy works well when a job intentionally rebuilds the entire cache from scratch and does not need older data. Ensure the script actually produces the full set of contents to store. Because the job does not download the prior cache beforehand, an empty or partially populated directory can replace the previous cache with incomplete contents.

Do not choose `push` for jobs that only need to read a cache and add a few files, because the job will not receive prior data before updating. In that case, consider `pull-push` on a single writer or redesign the cache creation workflow.

### pull-push — Download and Update Cache

`policy: pull-push` downloads the cache before running the job, then uploads cache contents when the job finishes according to save conditions. This is the default policy if `policy` is not specified.

~~~yaml
prepare_dependencies:
  stage: prepare
  cache:
    key: npm-dependencies
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
~~~

The job can reuse old cache data and append new data. This is convenient when only one job writes to that key. If multiple jobs share `pull-push` on the same key and run concurrently, each job may download the same initial cache, modify its own workspace, and upload a copy. The later upload can overwrite the earlier one, losing the other job's updates.

## Quick Comparison of Policies

| Policy | Downloads Cache at Job Start | Uploads Cache After Job | Typical Role |
|---|---|---|---|
| `pull` | Yes | No | Parallel cache-reading jobs |
| `push` | No | Yes | Job rebuilding the cache from scratch |
| `pull-push` | Yes | Yes | Single writer reusing and updating cache |

You can remember them by role: `pull` is for readers, `push` is for jobs building a brand-new cache, and `pull-push` is for a writer that restores old cache and updates it. If multiple jobs write to the same key, policy alone does not resolve contention; reorganize writers or cache keys.

## Cache Keys Determine Which Jobs Share Data

A cache key is the identifier the Runner uses to locate and save a cache. Jobs with the same key can share a cache if they can reach the same storage. Different keys keep caches separate.

### Lockfile-Based Keys

For Node.js projects, dependency contents are determined by `package-lock.json`. You can use `cache:key:files` so the key updates whenever the lockfile changes:

~~~yaml
cache:
  key:
    files:
      - package-lock.json
    prefix: "npm-node20"
  paths:
    - .npm/
~~~

`prefix` distinguishes caches by runtime or data type. If the team upgrades Node.js or changes cache format, update the prefix to avoid reusing incompatible data.

### Separating Caches by Component or Job

In a monorepo, frontend and backend may use different dependencies or tools. Using separate keys prevents them from overwriting each other's caches:

~~~yaml
frontend_test:
  cache:
    key:
      files:
        - frontend/package-lock.json
      prefix: "frontend-npm-node20"
    paths:
      - frontend/.npm/
    policy: pull

backend_test:
  cache:
    key:
      files:
        - backend/package-lock.json
      prefix: "backend-npm-node20"
    paths:
      - backend/.npm/
    policy: pull
~~~

If multiple independent jobs need to write different kinds of data, use separate keys per cache type or writer. In exchange, cache sharing decreases and storage usage may rise. Choose keys based on data compatibility, not solely by job name.

### Including the Branch in Keys

Adding `CI_COMMIT_REF_SLUG` to the key isolates caches per branch:

~~~yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  paths:
    - .npm/
~~~

This reduces cross-branch writes to the same cache key, though it creates duplicate caches and lowers reuse across branches. It also does not prevent two pipelines on the same branch from writing concurrently to the same key. If the goal is a shared lockfile-based dependency cache, choose a lockfile key and manage writers separately.

## How Does Write Contention Occur?

Suppose `lint` and `unit_test` both declare cache key `npm-dependencies`, path `.npm/`, and both use `pull-push`. Both jobs start nearly simultaneously:

~~~mermaid
sequenceDiagram
    participant C as Cache store
    participant A as Job lint
    participant B as Job unit_test
    C-->>A: Initial cache
    C-->>B: Initial cache
    A->>A: Update .npm/
    B->>B: Update .npm/
    A->>C: Upload cache A
    B->>C: Upload cache B
    Note over C: Later upload may overwrite earlier one
~~~

Each job has its own workspace. Two jobs downloading the same cache do not create a shared directory updated concurrently; they edit two independent local copies. When both upload to the same key, whichever archive is saved last may lack updates from the other job.

A similar risk arises across different pipelines. For example, two pipelines on the same branch or two pipelines sharing a lockfile key may run writers concurrently. Therefore, simply separating jobs into different stages within one pipeline is not enough if multiple pipelines can still write to the same key.

Cache is not a transactional state store. Never rely on updates from multiple writers being merged.

## Safe Pattern: One Writer, Multiple Readers

A common pattern is creating one job to prepare the cache while test jobs only download it. Use stages or `needs` to ensure the preparation job completes before readers start.

~~~yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-node20"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

lint:
  stage: test
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-node20"
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run lint

unit_test:
  stage: test
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-node20"
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

In this configuration:

1. `prepare_npm_cache` is the only job in the pipeline with `pull-push` for this key.
2. `lint` and `unit_test` share the same key but only `pull`, so they never upload their own copies.
3. Test jobs can run in parallel without contending for cache writes.
4. `.npm/` is npm's package download cache; `npm ci` still installs dependencies per the lockfile and the pipeline can still fetch packages if the cache is empty.

The `prepare` stage runs before `test`. That guarantees ordering within a single pipeline, but does not by itself prevent a writer from another pipeline running concurrently. If different pipelines can write to the same key, add writer coordination or separate keys.

## Controlling Writers Across Multiple Pipelines

When multiple pipelines in the same project can write to the same key, you can use one of the following approaches:

### Serializing Cache-Writing Jobs

Attach the same `resource_group` to writer jobs sharing a cache key:

~~~yaml
prepare_npm_cache:
  stage: prepare
  resource_group: npm-cache-writer
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-node20"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
~~~

`resource_group` serializes jobs with the same resource group across the project, even across different pipelines. Attach the resource group to all writers that can update that key; `pull` readers do not need to acquire it. If a project has several independent cache keys, you can configure separate resource groups per writer group to avoid unnecessary serialization.

### Designating One Pipeline to Update the Shared Cache

For example, only pipelines on the default branch run the writer job; other branches only pull the cache. The `rules` condition must match the project's pipeline policy:

~~~yaml
prepare_shared_cache:
  stage: prepare
  cache:
    key: shared-dependencies
    paths:
      - .cache/dependencies/
    policy: pull-push
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  script:
    - ./scripts/prepare-dependencies.sh
~~~

Other pipelines use the same key with `policy: pull`. If the default branch pipeline can run multiple times concurrently, writer serialization or separate keys are still needed. Restricting by branch alone does not eliminate all concurrent write cases.

### Separating Cache Keys for Independent Writers

If two jobs need to update two different types of data, do not share one key. For example, the npm cache and a linter tool cache should have separate keys and paths. If two jobs must update the same data type and cannot be serialized, consider redesigning so each job uses its own cache, or having an aggregation job build the shared cache after child jobs finish.

## Choosing Policies by Scenario

| Scenario | Suitable Policy | Reason |
|---|---|---|
| Multiple test jobs reading the same dependency cache | `pull` | Prevents parallel readers from overwriting the cache |
| One job refreshing the entire cache from scratch | `push` | No need to download the old copy before rebuilding completely |
| Single writer restoring cache then adding data | `pull-push` | Reuses old data and updates the cache |
| Multiple parallel jobs sharing a key all using `pull-push` | Avoid this configuration | Risk of later upload overwriting updates from other jobs |
| Two components with different dependency caches | Separate keys per component | Reduces conflicts and avoids incompatible data |
| Different pipelines writing to one shared cache | Coordinated single writer or separate keys | Stages only control order within one pipeline |

## Cache Keys, Fallbacks, and Compatibility

Cache keys should represent data that can be safely shared. For dependency caches, a lockfile is a good basis because it changes when the dependency set changes. Prefixes can represent runtime, operating system, or cache format.

GitLab supports `fallback_keys` so jobs try backup keys when the primary key has no cache. Example:

~~~yaml
cache:
  key:
    files:
      - package-lock.json
    prefix: "npm-node20"
  fallback_keys:
    - npm-node20-default
  paths:
    - .npm/
  policy: pull
~~~

Fallbacks help reuse a shared cache when no cache matches the current lockfile yet. However, fallback data can be stale or partially incompatible. Dependency managers must verify the lockfile and fetch missing items; never rely on fallbacks to ensure installation correctness.

Do not place secrets, tokens, private keys, or credential configuration files into a cache. Caches can be shared across jobs or pipelines depending on keys and Runner configuration; anyone permitted to pull the cache can read its contents.

## Caches and Artifacts Serve Different Roles

Cache reuses data to reduce repeated work. Artifacts store a job's output to pass to another job or deliver to users per pipeline. The two mechanisms do not replace each other.

| Need | Recommended |
|---|---|
| Reusing downloaded dependencies across runs | Cache |
| Passing build packages from build job to deploy job | Artifact |
| Saving test reports for review | Artifact |
| Reusing regenerable compiler caches | Cache |
| Saving mandatory output files requiring the exact pipeline version | Artifact |

If a pipeline needs a file for a subsequent job to work properly, create an artifact and declare the appropriate artifact download relationship. If a cache is missing and the pipeline fails because a mandatory output cannot be found, that data may have been placed in the wrong storage mechanism.

## Common Mistakes and Fixes

### Every Job Uses pull-push

Parallel jobs can all download an old cache and upload diverging local copies. Pick one writer, switch remaining jobs to `pull`, or separate keys by data type.

### Using push for Partial Cache Updates

`push` does not download the prior cache before running. If a job generates only partial data, its upload can replace the old cache with incomplete contents. Use `pull-push` on a single writer or rebuild the full cache.

### Assuming Stages Prevent Writers in Other Pipelines

Stages only enforce job ordering within the same pipeline. Two different pipelines can still run writers simultaneously. Use `resource_group` for writers in the same project or separate cache keys.

### Sharing a Key for Incompatible Data

Caches from two Node.js versions, two operating systems, or two components may be incompatible. Use prefixes or separate keys to represent runtimes and components.

### Treating Cache as Guaranteed to Exist

Caches can be deleted, expire, go unshared across Runners, or fail to download due to storage errors. Jobs must be able to regenerate data on a cache miss.

### Using Cache to Transfer Build Packages

Cache does not guarantee a downstream job receives the exact output of an upstream job. Use artifacts for build packages, reports, or mandatory files tied to a specific pipeline.

### Storing Sensitive Data in Cache

Never cache directories containing secrets, `.env` files, credentials, or tokens. If stored by mistake, revoke or rotate credentials and review cache access permissions, retention periods, and related copies.

## Cache Policy Design Workflow

When configuring caching for a group of jobs, follow this sequence:

1. Identify which data is regenerable and genuinely benefits from reuse.
2. Select exact `paths` to save; exclude the full workspace or sensitive files.
3. Design keys by lockfile, runtime, and component so only compatible data is shared.
4. Identify which job is the writer and which jobs are strictly readers.
5. Use `pull-push` for a single writer that reads then updates; use `push` when rebuilding the entire cache; use `pull` for readers.
6. Ensure the writer finishes before readers within the same pipeline via stages or `needs`.
7. If multiple pipelines can write to the same key, serialize writers with `resource_group` or separate keys.
8. Test both cache hit and cache miss cases to confirm jobs still run properly.
9. Use artifacts for mandatory outputs and monitor size, transfer time, and cache hit rate.

## Key Takeaways

- `pull` only downloads the cache; `push` only uploads the cache; `pull-push` downloads first and updates after the job.
- `pull-push` is the default policy if unspecified.
- Multiple jobs writing to the same key can race and produce competing caches; the later upload can overwrite the earlier one.
- The single-writer `pull-push`, multi-reader `pull` pattern reduces contention within a pipeline.
- Stages do not serialize writers across pipelines; use `resource_group` or separate keys when needed.
- Cache keys should express lockfiles, runtimes, and components to prevent incompatible data reuse.
- Cache is a regenerable optimization; artifacts deliver mandatory pipeline outputs.
- Never store secrets in caches and always test behavior when the cache does not exist.

## Self-Check Questions

1. How do `pull`, `push`, and `pull-push` differ in their cache download and cache upload steps?
2. Why can multiple jobs using `pull-push` on a single cache key lose each other's updates?
3. In the single-writer, multi-reader pattern, which policy should the cache-preparation job use and which should the test jobs use?
4. Why aren't stages enough to stop two different pipelines from writing to the cache simultaneously? How does `resource_group` help?
5. When should you use a lockfile-based cache key, and when should you separate keys by runtime or component?
