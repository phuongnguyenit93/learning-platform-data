# Choosing Cache Paths for Dependencies and Build Tools

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through to building, testing, packaging, and deploying. Many jobs repeatedly download the same packages or let build tools regenerate intermediate data. Storing the right regenerable directories in cache allows subsequent runs to reduce download and build times.

This lesson explains how to choose cache paths for package managers and build tools, design stable cache keys based on lockfiles and toolchains, and share caches across jobs. After this lesson, you will be able to:

- Distinguish data suitable for caching from outputs that should be stored as artifacts.
- Select `cache:paths` pointing to the right directories within the project workspace.
- Create cache keys based on lockfiles, tool versions, and execution platforms.
- Choose `pull`, `push`, or `pull-push` to control cache reads and writes.
- Use fallback keys when a lockfile-specific cache does not yet exist.
- Organize caches for npm, pip, Maven, and Gradle.
- Identify cache misses, cache races, runner differences, and cache-sharing risks.

## 1. What Is Cache Used For?

Cache stores regenerable data for reuse by later jobs or pipelines. For example, a package manager can download hundreds of packages once and save the downloaded copies; a build tool can store metadata, resolved dependencies, or intermediate compilation results to avoid redoing the entire workload.

Cache reduces run duration and external network traffic. However, cache is strictly a performance optimization. GitLab or the runner may fail to find the cache, or the cache may expire, be overwritten, or not be shared across two runners. Therefore, jobs must run properly even when the cache is empty.

Key configuration fields:

| Field | Role |
| --- | --- |
| `cache:paths` | Specifies directories or files to save and restore. |
| `cache:key` | Defines which cache group is shared. |
| `cache:policy` | Chooses whether a job only downloads, only uploads, or both downloads and uploads the cache. |
| `cache:fallback_keys` | Declares fallback keys when the primary key has no cache. |
| `cache:untracked` | Whether to include all untracked files in the cache; evaluate carefully due to its broad scope. |

Cache can be declared globally or per job. Job-level configuration fits when each tool type requires distinct paths and keys.

## 2. Choosing Cache Data vs. Artifact Data

The first step is determining whether data is regenerable or an output that must be retained.

| Data Type | Recommended | Reason |
| --- | --- | --- |
| Downloaded packages from npm, pip, Maven, or NuGet | Cache | Can be re-downloaded if the cache does not exist. |
| Gradle or compiler metadata and intermediate data | Cache | Helps tools avoid resolving dependencies or rebuilding from scratch. |
| Output directory `dist/`, JAR files, or deployable binaries | Artifact | Specific output of a single build that needs forwarding and traceability. |
| JUnit, coverage, or security reports | Report artifact | GitLab needs to parse and display the reports. |
| Config files or source code already in the repository | Do not cache | The runner checks out the repository in every job. |
| Tokens, private keys, or files containing credentials | Do not cache | Caches can be shared or downloaded by other jobs. |

For example: with npm, cache the downloaded package directory such as `.npm/`; do not use cache instead of `dist/` if the deploy job requires the exact build from the current pipeline. `dist/` should be declared under `artifacts:paths`.

Cache does not guarantee long-term data persistence. If job B strictly needs a file produced by job A in the same pipeline, pass that file as an artifact and declare the dependency relationship. Do not rely on two jobs incidentally sharing a cache to hand off outputs.

## 3. Choosing the Right Cache Paths

`cache:paths` specifies paths relative to the project's working directory (`CI_PROJECT_DIR`). Prefer cache directories inside the repository workspace and avoid absolute paths to private directories on the runner machine.

Example:

```yaml
cache:
  paths:
    - .npm/
    - .cache/pip/
    - .gradle/caches/
```

The paths above are only examples. You must configure the package manager or build tool so that it actually writes its cache to that directory. If a tool uses a different cache location, check the tool's configuration and update the path accordingly.

Common locations:

| Tool | Cacheable Directory | How to Confirm |
| --- | --- | --- |
| npm | `.npm/` | Invoke npm with `--cache .npm` or configure `cache` in `.npmrc`. |
| Yarn | `.yarn/cache/` for Yarn Berry or configured cache directory | Check the Yarn version and configure `enableGlobalCache`/cache folder. |
| pnpm | Store path configured by pnpm | Run `pnpm store path` to find the location; configure the store inside the workspace if caching with `cache:paths`. |
| pip | `.cache/pip/` | Set `PIP_CACHE_DIR` to point to a directory inside the project. |
| Maven | `.m2/repository/` | Use `-Dmaven.repo.local=.m2/repository` or configure Maven settings. |
| Gradle | `.gradle/caches/` | Set `GRADLE_USER_HOME` inside the workspace, e.g. `$CI_PROJECT_DIR/.gradle`. |
| NuGet | `.nuget/packages/` | Set `NUGET_PACKAGES` inside the workspace or configure the package folder. |

Do not arbitrarily cache the entire user home directory. A tool's default path may lie outside `CI_PROJECT_DIR`, in which case GitLab cannot save it via standard `cache:paths`. Configure the tool to write its cache into a subdirectory of the workspace.

## 4. Cache Paths for npm

For Node.js projects, `npm ci` installs exact dependency versions from `package-lock.json`. You can cache downloaded packages to reduce network transfer time:

```yaml
node_dependencies:
  image: node:22-alpine
  stage: test
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

In this example:

- `--cache .npm` instructs npm to use the `.npm/` directory in the project workspace.
- `package-lock.json` acts as input for the cache key; when dependencies change, the key changes too.
- `prefix` separates caches for the Node.js 22 toolchain on Linux. If the project spans multiple operating systems or Node.js versions, use a separate prefix for each compatible combination.
- `pull-push` allows the job to download the cache before running and upload the updated cache afterward.

Caching `node_modules/` is not necessarily desirable. That directory can be large, contain platform-specific files, or get wiped and recreated by `npm ci`. Caching the npm download cache is usually better suited for reuse across installs because it holds downloaded packages rather than a directory built for a specific environment. Measure actual timings to pick directories with a clear benefit.

## 5. Cache Paths for pip and Python

For pip, the package download directory can be relocated into the workspace using the `PIP_CACHE_DIR` variable:

```yaml
python_test:
  image: python:3.12-slim
  stage: test
  variables:
    PIP_CACHE_DIR: "$CI_PROJECT_DIR/.cache/pip"
  cache:
    key:
      prefix: "pip-python312-linux"
      files:
        - requirements.lock
    paths:
      - .cache/pip/
    policy: pull-push
  script:
    - python --version
    - pip install -r requirements.lock
    - pytest
```

If the project uses `requirements.txt`, `poetry.lock`, or `uv.lock`, choose the lockfile that actually determines the dependencies. Do not use a file that does not reflect package versions as the cache key, as the cache could be reused after dependencies have changed.

Caching downloaded packages does not replace a virtual environment. A `.venv/` directory can depend on absolute paths, Python version, operating system, and native binaries. It is generally better to recreate the virtual environment in each job while caching downloaded wheels/packages to reduce installation time.

## 6. Cache Paths for Maven and Gradle

Maven typically stores dependencies in a local `.m2/repository`. You can place this repository inside the workspace so GitLab can cache it:

```yaml
maven_test:
  image: maven:3.9-eclipse-temurin-21
  stage: test
  cache:
    key:
      prefix: "maven-jdk21-linux"
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -Dmaven.repo.local=.m2/repository test
```

If the project uses multiple modules, a parent POM, or separate dependency management files, consider including all files that affect dependency resolution in the key. A key that is too broad may reuse a stale cache after dependencies change; a key that is too narrow can generate many near-duplicate caches and lower the hit rate.

Gradle can use a `.gradle` directory inside the workspace:

```yaml
gradle_test:
  image: gradle:8.10-jdk21
  stage: test
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      prefix: "gradle8-jdk21-linux"
      files:
        - gradle.lockfile
    paths:
      - .gradle/caches/
      - .gradle/wrapper/
    policy: pull-push
  script:
    - gradle --version
    - gradle test --build-cache
```

Adjust paths and lockfiles to fit your project. Gradle may use dependency locking, a version catalog, or other configuration files to specify dependencies. If `gradle.lockfile` does not exist, use an appropriate existing file or a prefixed key that reflects the toolchain version and your team's dependency strategy.

Gradle caches can grow large. Do not cache every file in `.gradle/` if only a subset provides real value. Start with the dependency cache and required wrapper distribution, then measure archive size, upload/download time, and build duration to tune further.

## 7. Designing Cache Keys by Dependency and Toolchain

The cache key determines which jobs can share a cache. If the key fails to reflect dependency or execution-environment changes, a job may receive a stale or incompatible cache.

A common strategy combines:

- **Lockfile:** determines the dependency versions installed by the package manager.
- **Toolchain prefix:** isolates caches by Node.js, Python, JDK, compiler, or package manager version.
- **Platform:** separates Linux, Windows, macOS, or CPU architectures when cached data is OS- or binary-dependent.
- **Project scope:** applies the cache key within the proper project or permitted namespace.

Example:

```yaml
cache:
  key:
    prefix: "node22-linux-amd64"
    files:
      - package-lock.json
  paths:
    - .npm/
```

GitLab derives the key from the contents of files declared under `key:files`. When lockfile contents change, a new key is generated. If you need to separate caches when changing tool versions, update the prefix or use a stable, controlled variable.

Avoid using `$CI_COMMIT_SHA` as the sole dependency cache key. Every commit would get a new key, preventing cache reuse across commits even when the lockfile is unchanged. Conversely, using one static key across all tool versions can cause incompatible environments to share the same cache.

`key:files_commits` can use the latest commit touching the specified files as the key basis when you want the cache to rotate according to the commit history of those files. Choose `files` when file content is the better signal; choose `files_commits` when per-commit semantics are what your team actually needs.

## 8. Using Fallback Keys When the Primary Cache Is Absent

A lockfile-based cache key may not exist yet on the first run or right after dependencies change. `fallback_keys` lets GitLab try backup keys in order:

```yaml
cache:
  key:
    prefix: "node22-linux"
    files:
      - package-lock.json
  fallback_keys:
    - "node22-linux-default"
    - "node22-default"
  paths:
    - .npm/
  policy: pull-push
```

If the primary key has no cache, GitLab tries the fallback keys sequentially. This allows reusing previously downloaded packages when the lockfile has just changed. The package manager still verifies integrity and versions against the lockfile; the cache simply reduces data transfer.

Fallback keys must share the same compatibility level as the target cache. Never fall back from a Linux cache to Windows if the data includes platform-dependent binaries, or across different JDKs when a build tool stores runtime-version-specific data. Overly broad fallbacks can raise cache hit rates while increasing the risk of incompatible data.

Fallback keys do not guarantee a cache exists. Jobs must handle cases where all keys miss and re-download dependencies from official sources.

## 9. Choosing a Policy to Avoid Unnecessary Cache Writes

`cache:policy` controls cache download and upload behavior:

| Policy | Pull Cache Before Job | Push Cache After Job | When to Use |
| --- | --- | --- | --- |
| `pull-push` | Yes | Yes | Job both needs the cache and is responsible for updating it. This is the default. |
| `pull` | Yes | No | Read-only jobs, such as multiple parallel test jobs. |
| `push` | No | Yes | Jobs dedicated to warming or refreshing the cache. |

If multiple jobs run in parallel and write to the same cache key, they can upload different archives; the last write can overwrite earlier ones. This does not necessarily break the pipeline if the cache only contains regenerable data, but it can reduce efficiency or produce inconsistent caches.

One way to organize this is to have a dependency-preparation job write the cache while test jobs only pull it:

```yaml
stages:
  - prepare
  - test

.npm_cache:
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/

warm_npm_cache:
  extends: .npm_cache
  stage: prepare
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_test:
  extends: .npm_cache
  stage: test
  needs:
    - warm_npm_cache
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Here, `warm_npm_cache` can pull and update the cache; `unit_test` only pulls the cache to avoid multiple test jobs writing to the same key. In projects with many independent jobs, you can use a shared warm-up job or let each job `pull-push` if write overhead is low and runner storage handles it well. Base the choice on actual measurements.

## 10. Sharing Cache Between Jobs and Runners

Jobs using the same key and paths can reuse a cache if the runner and storage backend allow access to the same data. With runners using local cache, the cache resides on the runner machine. If two jobs are scheduled onto two different machines, the local cache on the second machine may be absent.

To share across multiple runners, organizations commonly configure a distributed cache on object storage or a shared backend supported by GitLab Runner. When operating multiple runners, verify:

- Do the runners share the same cache backend and bucket/prefix configuration?
- Are read/write permissions configured properly?
- Is the cache scoped or restricted by runner, project, or namespace?
- Is there a lifecycle policy to clean up old caches?
- Do archive size and transfer time outweigh the time saved?

An identical cache key does not mean every runner automatically sees the same archive. Without a shared cache, treat cache hits across machines as unguaranteed. Pipelines must still run properly if a job is scheduled on a different runner.

## 11. Safety When Choosing Paths and Sharing Cache

Caches can be created by jobs from other branches or merge requests. If a privileged job restores a cache produced by untrusted code, cached data could be deliberately altered or contain malicious files. This risk is especially significant when the cache is consumed by deploy jobs or jobs running with privileged credentials.

Safety principles:

- Never cache secrets, tokens, private keys, kubeconfigs, or files containing credentials.
- Do not use `cache:untracked: true` unless untracked files are tightly controlled; this option can pull unintended files into the archive.
- Cache only specific paths rather than the entire workspace or home directory.
- Separate caches by toolchain and platform when contents are incompatible.
- Check the GitLab instance's cache isolation settings between protected and non-protected branches; do not assume every project shares the same policy.
- Do not let privileged deploy jobs depend on caches writable by untrusted pipelines.
- Use lockfiles and trusted package registries; caching does not replace checksum or package signature verification.
- Set lifecycle rules and storage limits so stale caches do not accumulate indefinitely.

Caches should hold speed-optimization data, never data relied upon as the sole basis for permissions or release integrity.

## 12. Measuring Effectiveness and Handling Cache Misses

Not every cache makes a pipeline faster. The runner has to download the cache archive, extract it, and potentially upload a new archive. For large directories or many small files, archiving and transfer time can exceed the time required to download dependencies from the registry.

When evaluating, compare:

- Cache restore duration.
- Dependency installation duration on cache hit vs. cache miss.
- Cache archiving and upload duration.
- Archive size.
- Cache hit rate across pipelines and runners.
- Number of cache keys created and storage growth rate.

Common symptoms:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Always cache miss | Key changes every commit or `key:files` uses an unstable file. | Use a lockfile and a stable toolchain prefix. |
| Cache exists but job cannot find it | Different runner host, unshared local cache, or backend failure. | Check runner cache backend and storage permissions. |
| Cache restore takes longer than package install | Archive is too large or contains too many small files. | Narrow `paths`, drop low-value directories, and re-measure. |
| Stale cache used after dependency change | Key does not reflect lockfile or toolchain. | Include the lockfile in the key and update the prefix when changing runtime. |
| Jobs overwrite each other's cache | Multiple parallel writers on the same key. | Use one `push` job and `pull` for the others, or split keys per job. |
| Job fails when cache is missing | Script depends on cache as mandatory data. | Design so the package manager re-downloads dependencies on an empty cache. |
| Deploy job receives wrong data from cache | Using cache to pass outputs between jobs or cache written by untrusted source. | Use artifacts for outputs and restrict who can write to the cache. |

To investigate a cache miss, inspect the job log sections for cache restore and cache upload. The logs show the requested key, whether an archive was found, and whether saving succeeded. Do not assume the cache is broken just because the job still downloads packages; the package manager may simply fetch from the registry when the cache lacks data.

## 13. Comprehensive Node.js Pipeline Example

The following example uses a lockfile-based npm cache where lint and test jobs only read the cache, while the build job stores its output as an artifact:

```yaml
stages:
  - prepare
  - verify
  - package

.node_job:
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull

prepare_dependencies:
  extends: .node_job
  stage: prepare
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

lint:
  extends: .node_job
  stage: verify
  needs:
    - prepare_dependencies
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run lint

unit_test:
  extends: .node_job
  stage: verify
  needs:
    - prepare_dependencies
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

build:
  extends: .node_job
  stage: package
  needs:
    - lint
    - unit_test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

In this pipeline:

- `prepare_dependencies` is the job that writes the npm cache after installing packages.
- `lint` and `unit_test` restore the cache with `pull` policy, avoiding overwriting the shared archive.
- `build` waits for both verification steps to succeed and outputs `dist/` as an artifact.
- The cache holds only downloaded package data; `dist/` is the build output and is therefore saved as an artifact.

This example assumes the repository contains `package-lock.json`, the corresponding npm scripts, and a runner supporting the Node.js image. Cache hits reduce network traffic; on a cache miss, `npm ci` still installs dependencies per the lockfile and the pipeline continues to work properly.

## 14. Principles for Selecting Cache Paths

- Cache package download directories or regenerable intermediate build tool data.
- Redirect a tool's default cache into a directory inside `CI_PROJECT_DIR`.
- Use specific `cache:paths`; avoid caching the entire workspace, home directory, or uncontrolled untracked files.
- Use lockfiles in `cache:key:files` so the cache updates when dependencies change.
- Add prefixes reflecting toolchain version and platform when cached data depends on them.
- Use `pull` for shared reader jobs, `push` for dedicated refresh jobs, and `pull-push` when a job needs both.
- Use fallback keys with the same compatibility level and always tolerate cache misses.
- Use artifacts to pass mandatory outputs between jobs; never use cache as release storage.
- Check distributed cache configuration if jobs run across multiple runners.
- Never store secrets or allow untrusted jobs to write to caches used by privileged jobs.
- Measure restore duration, dependency install time, upload duration, and storage size before expanding caching.

Choosing the right cache paths allows GitLab CI/CD to reuse regenerable packages and build data while preserving output consistency. When keys reflect dependencies and toolchains, policies align with job roles, and artifacts carry deliverables, pipelines run faster without relying on cache for correctness.
