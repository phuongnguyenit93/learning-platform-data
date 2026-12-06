# Leveraging Dependency Caching and Reducing Unnecessary Artifact Overhead

CI/CD pipelines frequently repeat time-consuming operations: downloading packages from registries, installing dependencies, compiling, and passing build files between jobs. Without proper data organization, Runners have to re-download the same dependencies on every run, store many unnecessary artifact copies, and transfer large directories over the network. The result is slower pipelines, wasted storage space, and higher operational costs.

GitLab CI/CD provides two primary mechanisms for managing data between jobs: cache and artifacts. Cache retains regenerable data—typically downloaded packages or intermediate results—to make subsequent runs faster. Artifacts store specific outputs of a job for another job to use, users to download, or the system to retain as build evidence. Understanding this distinction keeps pipelines fast, reproducible, and cost-controlled.

This lesson belongs to the hands-on module for designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through building, testing, packaging, and deploying. In the Performance and Cost chapter, learners will leverage lockfile-based dependency caching, choose appropriate cache keys and policies, limit artifacts to actual needs, and measure effectiveness in terms of duration, storage volume, and transfer traffic.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish cache from artifacts by purpose, lifecycle, and sharing behavior.
- Select appropriate data to cache versus data to store as artifacts.
- Build cache keys based on lockfiles and runtime versions.
- Use fallback keys and cache policies to reduce Runner load.
- Organize cache warm-up jobs and read-only cache consumer jobs.
- Prevent cache overwrites when multiple pipelines run concurrently.
- Limit artifacts using `paths`, `exclude`, `expire_in`, `dependencies`, and `needs:artifacts`.
- Distinguish `artifacts:paths` from `artifacts:reports`.
- Control sensitive data, cache poisoning, and artifact download permissions.
- Measure time saved against the cost of restoring, compressing, uploading, and storing data.

## Cache and Artifacts Solve Two Different Problems

Both cache and artifacts can transfer data between jobs or pipeline runs, but they serve different purposes.

| Criterion | Cache | Artifacts |
|---|---|---|
| Purpose | Speed up builds by reusing regenerable data | Store job outputs for handoff, download, or inspection |
| Examples | Package cache, downloaded dependency directories, compiler cache | Binaries, `dist` directories, built packages, test reports |
| Reliability | Best-effort; may be lost or not restored | Tied to a job/pipeline and managed by GitLab with retention |
| Scope | Can be shared across pipelines if cache key and Runner backend match | Usually tied to a specific pipeline/job |
| Storage location | Runner local or distributed cache backend | GitLab artifact storage |
| Timing | Restored before script and saved after job per policy | Created after job execution and uploaded per configuration |
| Selection | Cache key, `paths`, `policy`, and `fallback_keys` | `paths`, `reports`, `expire_in`, `dependencies`, or `needs` |
| Role in releases | Supports faster builds | Delivers the actual built and tested product |

A useful rule of thumb: if deleting the data still allows the pipeline to regenerate the exact same result, that data may fit a cache. If a downstream job needs the exact output of an earlier job, or you need to preserve evidence for auditing and release, use artifacts or a registry/package repository.

Cache paths and artifact paths should not overlap. GitLab restores cache first and then restores artifacts; if both write into the same directory, artifacts may overwrite cached files and produce unpredictable results.

Examples:

- Downloaded npm libraries: cache the `.npm` directory.
- `dist/` files built from source: artifact.
- Pushed container images: store in Container Registry; a manifest containing the digest can be an artifact.
- Test reports: `artifacts:reports`, optionally alongside `artifacts:paths` if raw files must be downloaded directly.
- `.env` files containing tokens: never cache and never upload as artifacts.

Cache is not a release store. Artifacts should not be abused as a long-term dependency cache when the only goal is avoiding package re-downloads.

## How GitLab Restores and Saves Cache

When a job starts, the Runner attempts to restore a cache with a matching key before running the script. After the job finishes, the Runner may re-upload the cache paths depending on cache `policy` and `cache:when`. Cache paths must reside inside the project directory; GitLab does not use cache to link files outside the project workspace.

A basic configuration:

~~~yaml
build:
  stage: build
  cache:
    key: project-dependencies
    paths:
      - .cache/
  script:
    - ./ci/build.sh
~~~

In this example, the Runner restores the contents of the cache keyed `project-dependencies` into the workspace and then executes the script. After the job, the cache is uploaded according to the default policy. If another pipeline uses the same key and has access to the corresponding cache, the Runner can restore that data.

Key points to remember:

- Cache paths are resolved relative to the job's project directory, usually `CI_PROJECT_DIR`.
- Cache may not exist on the first run or after eviction.
- Cache may not be shared across Runners if they do not share a cache backend or have distributed caching configured.
- GitLab caches are not shared directly between different projects; use the Package Registry to distribute packages across projects.
- Cache restoration is not guaranteed on every run; scripts must still succeed on a cache miss.
- Multiple jobs uploading to the same cache key can overwrite each other's contents.
- Never store data strictly required for deployment or rollback solely in cache.

For self-managed Runners, caches can live on local disk or in a distributed cache backend such as object storage. If jobs rotate across multiple Runner machines, configuring a distributed cache avoids re-downloading dependencies on every machine. However, distributed caching also incurs storage, request, and data transfer costs.

## Choosing the Right Data to Cache

Prioritize caching data that is expensive to download or recompute yet regenerable:

| Ecosystem | Commonly cached data | Tip |
|---|---|---|
| npm | `.npm/` | Store package tarballs; use `npm ci` to install from the lockfile |
| pnpm | pnpm store directory | Ensure a stable store path within the project or Runner |
| Yarn | Yarn cache directory | Align cache mode with the Yarn version |
| Python/pip | `.cache/pip/` | Set `PIP_CACHE_DIR` inside the project directory |
| Poetry | Poetry package cache | Key by `poetry.lock` and Python version |
| Maven | `.m2/repository/` | Key by POM and matching JDK/toolchain |
| Gradle | Gradle dependency cache | Distinguish dependency cache from build cache |
| Go | `GOMODCACHE` or `GOCACHE` | Key by `go.sum`, Go version, and OS |
| Rust/Cargo | Registry/git cache or selective target cache | Separate package sources from target-dependent build files |

Not every large directory should be cached. For instance, `node_modules` can contain huge numbers of small files, making compression and extraction cost more than installing from the package cache. Rust or Gradle `target` directories can depend on OS, architecture, compiler, and build flags; sharing them across incompatible scopes can cause hard-to-reproduce errors.

Before caching a path, ask:

1. Can the data be regenerated from source and dependency manifests?
2. Does regenerating it actually take significant time or resources?
3. Is the cache compatible across branches, Runners, OSes, and runtimes?
4. Does the data contain credentials or private information?
5. Are compression, upload/download, extraction, and storage costs lower than the benefit?

## Lockfile-Based Cache Keys

The cache key determines which jobs can share a cache. If you use a single fixed key across all changes, stale dependencies can linger in the cache after the lockfile changes. If the key changes on every commit, the cache becomes fragmented and is rarely reused.

GitLab supports `cache:key:files` to generate a key from file contents. When the lockfile changes, the key changes and the Runner creates a new cache:

~~~yaml
variables:
  NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"

install_dependencies:
  stage: build
  image: node:22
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
~~~

In this example:

- `package-lock.json` determines the resolved dependency versions.
- `prefix` separates caches by runtime or build environment.
- `.npm/` holds the package cache, not release deliverables.
- `npm ci` still installs dependencies according to the lockfile; cache merely reduces registry downloads.
- `pull-push` lets the job restore the cache and upload updated data afterward.

Do not use cache as a substitute for a lockfile. If `package-lock.json` is missing from the repository, fix dependency management before relying on cache keys.

### Combining Lockfiles with Runtimes

An identical lockfile does not guarantee a compatible build cache if a job uses a different runtime or architecture. For example, packages may include native binaries tied to Node.js, Python, OS, or CPU architecture. Add an appropriate prefix:

~~~yaml
cache:
  key:
    prefix: "python311-linux-amd64"
    files:
      - requirements.lock
  paths:
    - .cache/pip/
~~~

The prefix should describe factors that affect compatibility, such as OS, architecture, runtime major/minor version, or package manager. Do not include the commit SHA in every key if your goal is sharing cache across commits with identical dependencies; doing so causes frequent cache misses.

## Fallback Keys When the Primary Cache Is Absent

When a new key does not exist yet, GitLab can try declared `fallback_keys` before the job continues without a cache. Fallbacks let a new branch temporarily reuse cache from the default branch or a baseline cache with the same runtime.

Example:

~~~yaml
install_dependencies:
  stage: build
  image: node:22
  cache:
    key: "npm-node22-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-node22-$CI_DEFAULT_BRANCH"
      - "npm-node22-shared"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
~~~

A fallback provides warm starting data to cut package download time; the job must still verify dependencies against the current lockfile. Each fallback key works only if another job has already created a cache with that exact key; otherwise, GitLab tries them in order and proceeds with no cache. Each cache entry supports up to five fallback keys. Never use fallbacks to restore build directories that might contain incompatible binaries or data from another release.

If multiple branches share a fallback key and all upload back to it, the cache can be continuously overwritten. A safer pattern is having a warm-up job on the default branch maintain the baseline cache while other jobs only pull.

## Cache Policies: `pull-push`, `pull`, and `push`

The cache policy controls whether a job restores and/or uploads the cache:

| Policy | Restore cache | Upload cache | Use case |
|---|---:|---:|---|
| `pull-push` | Yes | Yes | Job that prepares or updates the cache |
| `pull` | Yes | No | Read-only cache consumer, typically parallel tests or builds |
| `push` | No | Yes | Job that creates/updates the cache without restoring first |

If multiple jobs run in parallel using the same cache key, leaving all of them on `pull-push` causes repeated uploads and overwrites. A common pattern is having one job prepare the cache while consumer jobs use `pull`:

~~~yaml
stages:
  - prepare
  - test

cache_dependencies:
  stage: prepare
  image: node:22
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_test:
  stage: test
  image: node:22
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

lint:
  stage: test
  image: node:22
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run lint
~~~

The `cache_dependencies` job runs before the `test` stage and updates the cache. `unit_test` and `lint` restore the same key without re-uploading. Every job still runs `npm ci` to populate `node_modules` accurately from the lockfile. If the cache is missing or fails to download, `npm ci` can still fetch packages from the registry.

A cache preparation job is not always beneficial. For small projects or pipelines with only one dependency-installing job, a simple `pull-push` setup can be faster than adding an extra stage. Measure before introducing a warm-up job.

### `cache:when`

`cache:when` controls when the cache is uploaded after a job:

- `on_success`: upload when the job succeeds; this is the default behavior.
- `on_failure`: upload when the job fails.
- `always`: upload after both success and failure.

Example:

~~~yaml
build:
  cache:
    key: "compiler-cache"
    paths:
      - .compiler-cache/
    when: on_success
  script:
    - ./ci/build.sh
~~~

Avoid uploading broken caches or incomplete data just to keep the cache fresh. If a job fails due to an interrupted dependency download, an `on_failure` cache can persist an incomplete state. Only use `always` or `on_failure` when the data remains safe and reusable.

## Caching Across Ecosystems

### Python with pip

Place the cache inside the project directory so the Runner can save it:

~~~yaml
install_python_dependencies:
  stage: build
  image: python:3.12
  variables:
    PIP_CACHE_DIR: "$CI_PROJECT_DIR/.cache/pip"
  cache:
    key:
      prefix: "pip-py312-linux"
      files:
        - requirements.lock
    paths:
      - .cache/pip/
    policy: pull-push
  script:
    - pip install -r requirements.lock
~~~

`requirements.lock` should pin dependency versions in a way suited to the project. If using Poetry or uv, the cache path and lockfile will differ; use the package manager's proper cache directory rather than arbitrarily caching the entire home directory.

### Maven

Maven usually stores downloaded dependencies in `.m2/repository`. You can cache by POM and JDK:

~~~yaml
maven_test:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  cache:
    key:
      prefix: "maven-jdk21"
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  variables:
    MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"
  script:
    - mvn --batch-mode test
~~~

If a project has multiple modules or a parent POM, the key should reflect all files that can alter dependency resolution. With multiple config files, you can generate a dependency fingerprint file in a prepare job or structure the cache key to match the repository layout. Do not share caches across incompatible JDKs or architectures.

### Go

Go has a module cache and a build cache. These two caches have different lifecycles and compatibility conditions:

~~~yaml
go_test:
  stage: test
  image: golang:1.24
  variables:
    GOMODCACHE: "$CI_PROJECT_DIR/.cache/go-mod"
    GOCACHE: "$CI_PROJECT_DIR/.cache/go-build"
  cache:
    key:
      prefix: "go124-linux-amd64"
      files:
        - go.sum
    paths:
      - .cache/go-mod/
      - .cache/go-build/
    policy: pull-push
  script:
    - go test ./...
~~~

The module cache mainly holds downloaded modules; the build cache holds compiled outputs tied to the toolchain and environment. If the build cache grows too large or has a low hit rate, keeping only the module cache may be more cost-effective.

## Cache Is Not Artifacts: Common Design Mistakes

Several scenarios invite mixing up the two mechanisms:

| Scenario | Right mechanism | Reason |
|---|---|---|
| Reusing downloaded packages on subsequent runs | Cache | Can be re-downloaded from the package registry |
| Passing `dist/` from build job to deploy job | Artifact | Deploy job needs the exact output of this build |
| Storing images to deploy across environments | Container Registry | Images need clear release identity and lifecycle |
| Passing a manifest containing image digests | Artifact or package registry | Manifest belongs to a specific release |
| Storing test logs and coverage reports | `artifacts:reports` and/or `paths` | Evidence of the run |
| Passing tokens to later jobs | Secret manager / scoped CI variable | Cache and artifacts are not secret stores |
| Passing a temporary directory to a downstream job in the same pipeline | Artifact if required output; cache if purely for speedup | Choose based on correctness and lifecycle |

If a deploy job pulls a binary from cache, a stale cache key could cause it to deploy the wrong version. Always use artifacts or a registry with release identity to hand off deliverables.

## Reducing Artifact Overhead

Artifacts are valuable for preserving job outputs, but uploading and downloading too much data increases pipeline duration and storage consumption. Keep only the files that downstream jobs or reviewers actually need.

Minimal artifact configuration example:

~~~yaml
build_application:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
      - release-manifest.yml
    expire_in: 1 week
~~~

Only the `dist` directory and manifest are uploaded. Do not upload `node_modules`, the entire workspace, package caches, or unnecessary debug logs.

### Selecting `paths` and `exclude`

`artifacts:paths` specifies the paths to upload relative to the project directory. Patterns can be used to select specific files. `artifacts:exclude` removes unnecessary files from the selected paths.

~~~yaml
test:
  stage: test
  script:
    - ./ci/test.sh
  artifacts:
    when: always
    paths:
      - reports/
    exclude:
      - reports/raw-traces/**/*
      - reports/screenshots/**/*.tmp
    expire_in: 3 days
~~~

This example keeps summary reports while dropping large raw traces and temporary files. Verify that exclude patterns match only the intended files; do not accidentally exclude files needed for incident investigation.

Patterns in `artifacts:exclude` do not automatically exclude all contents of a directory recursively. Specify patterns for child files explicitly, such as using `**/*` when matching nested subdirectories.

Avoid overly broad paths like `.` or the entire project if you only need `dist/`. Directories such as `.git`, `node_modules`, `.cache`, raw coverage data, or build intermediates can quickly bloat artifacts.

### Setting `expire_in` by Purpose

`expire_in` sets artifact retention. Choose retention according to purpose:

| Artifact type | Suggested retention | Reason |
|---|---|---|
| Intermediate files used only between jobs | Hours to a few days | Not needed long after the pipeline finishes |
| Test reports and coverage | A few days to a few weeks | Supports reviews and investigations |
| Trial build packages on feature branches | A few days | Cleans up quickly to save space |
| Release manifests and release evidence | Per audit/support policy | Needed for lookup during rollbacks |
| Production binaries/images | Per registry/package store retention | Needs longer retention than intermediate artifacts |

These values are only starting points; actual retention depends on storage policies and recovery requirements. If **Keep artifacts from most recent successful jobs** is enabled, GitLab retains artifacts from the latest pipeline on each ref and the latest successful pipeline if those are two different pipelines, regardless of `expire_in`. Check project/instance settings rather than assuming expiration always means immediate deletion.

For release deliverables that may need rollback months later, store images in Container Registry or packages in Package Registry with appropriate retention. Do not rely on short-lived intermediate artifacts as the sole copy of a release.

## Limiting Artifact Downloads Between Jobs

By default, a job may download artifacts from jobs in earlier stages. When a pipeline has multiple jobs producing large outputs, downloading every unnecessary artifact slows down jobs and increases network traffic.

### Using `dependencies`

`dependencies` restricts which jobs from earlier stages the current job downloads artifacts from:

~~~yaml
stages:
  - build
  - test
  - deploy

build_frontend:
  stage: build
  script:
    - ./ci/build-frontend.sh
  artifacts:
    paths:
      - frontend-dist/

build_docs:
  stage: build
  script:
    - ./ci/build-docs.sh
  artifacts:
    paths:
      - docs-site/

test_frontend:
  stage: test
  dependencies:
    - build_frontend
  script:
    - ./ci/test-frontend-dist.sh frontend-dist/

deploy_frontend:
  stage: deploy
  dependencies:
    - build_frontend
  script:
    - ./ci/deploy-frontend.sh frontend-dist/
~~~

`test_frontend` and `deploy_frontend` download artifacts only from `build_frontend`, skipping `docs-site` from `build_docs`. `dependencies` does not change stage ordering; it only controls which artifacts are downloaded from earlier stages.

If a job needs no artifacts from earlier stages, you can use `dependencies: []`:

~~~yaml
lint:
  stage: test
  dependencies: []
  script:
    - npm run lint
~~~

### Using `needs:artifacts` in a DAG

With `needs`, a job declares direct dependencies and can start earlier once those dependencies finish. By default, jobs declared in `needs` pass artifacts to the consuming job; set `artifacts: false` if only the dependency relationship is needed without downloading files.

~~~yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

security_scan:
  stage: test
  needs:
    - job: build_app
      artifacts: false
  script:
    - ./ci/scan-source.sh

deploy_app:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: security_scan
      artifacts: false
  script:
    - ./ci/deploy.sh dist/
~~~

`deploy_app` downloads `dist` from `build_app` and only waits for `security_scan` to succeed without downloading artifacts from it. This example illustrates data relationships; in a real project, determine whether the scanner analyzes source or built artifacts and declare dependencies accordingly.

When using `needs` to select artifact sources, do not combine it with `dependencies` on the same job. Stick to one explicit mechanism to avoid unpredictable configuration.

## `artifacts:paths` vs. `artifacts:reports`

`artifacts:paths` saves ordinary files for users to download or downstream jobs to consume. `artifacts:reports` declares structured report types for GitLab to parse and render in the appropriate UI sections.

Example:

~~~yaml
unit_test:
  stage: test
  script:
    - ./ci/test-with-junit.sh
  artifacts:
    reports:
      junit: reports/junit.xml
    expire_in: 1 week
~~~

`reports:junit` lets GitLab parse test results in JUnit format, and the report is uploaded whether the job succeeds or fails as long as the Runner reaches the upload step. You do not need to set `artifacts:when: always` solely for `reports`, as report artifacts are uploaded regardless of job status. The example omits `paths` because GitLab only needs to parse the report. If users need to download the raw XML file directly, you can add `reports/junit.xml` to `paths`; note that GitLab will store an additional artifact copy for that path.

Not every report needs to be added to `paths`. If GitLab only needs to parse the report and users do not need the raw file, declaring `reports` can suffice. If direct download is needed, add `paths`.

## Combining Cache and Artifacts

An effective pipeline often uses cache for dependencies and artifacts for build deliverables:

~~~yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  image: node:22
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
      - release-manifest.yml
    expire_in: 1 week

test:
  stage: test
  image: node:22
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  needs:
    - job: build
      artifacts: true
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
    - ./ci/test-built-output.sh dist/

deploy:
  stage: deploy
  needs:
    - job: build
      artifacts: true
    - job: test
      artifacts: false
  script:
    - ./ci/deploy-artifact.sh dist/ release-manifest.yml
~~~

Here the `.npm/` cache cuts package download time. The `dist/` and `release-manifest.yml` artifacts are concrete outputs of the `build` job. The `test` and `deploy` jobs receive the exact artifacts from `build`, and `deploy` does not download additional artifacts from `test`.

This streamlined example assumes the `test` job can reinstall dependencies from the package cache and test the built output. If `node_modules` or test reports need to be shared, decide clearly whether that data is a required handoff output or regenerable data.

## Caching for Docker/BuildKit and Image Layers

When building container images, application package caches and Dockerfile layer caches are two separate layers. BuildKit can store layer caches in a registry or compatible backend. Example skeleton with `buildx`:

~~~sh
docker buildx build \
  --cache-from type=registry,ref="$CI_REGISTRY_IMAGE:buildcache" \
  --cache-to type=registry,ref="$CI_REGISTRY_IMAGE:buildcache",mode=max \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --push .
~~~

This uses BuildKit's cache backend, not GitLab cache paths. You must authenticate to the registry, control who has write access to the `buildcache` tag, and choose a key/branch strategy so untrusted jobs cannot overwrite caches used for releases. Released images still need distinct tags/digests; layer caches are not release artifacts.

If a Dockerfile places frequently changing steps before dependency installation, layer caches are invalidated frequently. Place stable steps—such as copying lockfiles and installing dependencies—before copying the entire source when appropriate for the build process.

## Measuring Effectiveness and Cost

Caching pays off when the time to download and regenerate data exceeds the cost of restoring, compressing, and uploading the cache. A large, rarely hit cache can actually slow down a pipeline.

You can compare:

~~~text
Time without cache = T_cold
Time with cache    = T_restore + T_work_with_cache + T_save
Time savings       = T_cold - (T_restore + T_work_with_cache + T_save)
~~~

If the time savings are not positive, shrink the cache, change the cache path, or drop that cache. When evaluating, measure across multiple representative runs instead of a single warm-cache run.

Track these metrics:

- Job duration before and after enabling cache.
- Cache hit/miss rate and fallback frequency.
- Size of cache uploaded and downloaded.
- Compression/extraction time and Runner CPU usage.
- Artifact size per job and per pipeline.
- Artifact download traffic across stages.
- Artifact retention time and storage growth rate.
- Number of job failures caused by cache or artifact issues.

For artifacts, prioritize reducing data before upload. A huge zip file still takes time to create, upload, store, and download. Only compress manually if the output format or transfer workflow requires it; GitLab Runner already archives artifacts.

### Estimating Storage Volume

You can roughly estimate artifact storage:

~~~text
Storage volume = average artifact size
               x retained pipelines
               x artifact types per pipeline
~~~

This estimate excludes replication, metadata overhead, compression ratios, cache backends, or latest-pipeline retention policies. Use actual metrics from your project/instance for forecasting. If storage grows rapidly, narrow `paths`, shorten `expire_in` for temporary outputs, and move long-term releases to an appropriate registry.

## Cache and Artifact Security

Caches can be generated from source code and dependencies supplied by contributors. If an untrusted job can write to a cache key shared with release jobs, cache poisoning can alter files restored in subsequent runs.

Principles:

- Never cache secrets, private keys, `.env` files, tokens, or registry configs containing passwords.
- Never upload secrets in artifacts or test reports.
- Separate cache keys by runtime, OS, and trust level when needed.
- Never allow pipelines from forks to write to caches that protected-branch pipelines treat as trusted input.
- Check GitLab and Runner settings for protected/non-protected cache separation.
- Restrict read permissions on sensitive artifacts and set appropriate retention periods.
- Never use cache as a trusted source or provenance evidence.
- Use artifacts or registries with digest/signature verification for release deliverables.

GitLab enables separation between caches for protected and non-protected refs by default. Cache keys may receive corresponding suffixes; project administrators can adjust this setting. Exact suffix details depend on the GitLab version and the privileges of the user triggering the pipeline. Do not disable cache separation just to increase hit rates if untrusted contributors could write to caches used for releases.

Artifacts can also contain sensitive data: test reports, crash dumps, source maps, request logs, or config files. Upload only what is needed for the job, restrict download permissions, and delete according to retention policies.

## Common Errors and Troubleshooting

### Cache Always Misses

Check whether the cache key changes on every commit, whether the lockfile exists at the specified path, whether the runtime prefix matches across jobs, and whether Runners share the same cache backend. Verify that fallback keys are declared properly.

### Cache Downloads Yet Does Not Speed Things Up

Measure restore, extraction, and save times. The cache may be too large or contain too many small files. Try caching only the package download directory instead of the entire installed dependency directory.

### Multiple Jobs Overwrite Each Other's Cache

Use one `pull-push` job to update the cache and set the remaining jobs to `pull`. Separate keys by runtime/lockfile or by trust level.

### Dependencies Change Yet Stale Cache Is Still Used

Generate the key from the lockfile using `cache:key:files`. Avoid fixed keys when dependencies change with the lockfile. Ensure the package manager still verifies and installs according to the lockfile.

### Deploy Job Cannot Find Build Files

Check that the build job declares `artifacts:paths`, the artifact has not expired, and the deploy job fetches artifacts from the right job. When using `needs`, verify `artifacts: true`; when using `dependencies`, confirm the build job is listed.

### Job Downloads Too Many Artifacts

Restrict `dependencies` or use `needs:artifacts`. Set `dependencies: []` if the job needs no artifacts from earlier stages. Narrow `artifacts:paths` and exclude unneeded files.

### Artifacts Are Too Large or Expire Too Soon

Check whether `paths` includes `node_modules`, `.git`, `.cache`, or debug files. Adjust `expire_in` according to purpose and move long-term releases to a registry/package store.

### Tests Fail Without Producing Reports

Check `artifacts:reports` and `artifacts:when`. Properly declared reports are uploaded when a job fails; regular files in `paths` require `when: always` to be kept after failure.

### Cache Leaks Data Across Branches

Check cache keys, protected/non-protected separation, and Runner permissions. Remove secrets from cache paths, separate caches along trust boundaries, and never use caches from untrusted pipelines as inputs for releases.

## Workflow for Optimizing Cache and Artifacts

When improving an existing pipeline, follow these steps in order:

1. Measure job durations, cache sizes, and artifact sizes before making changes.
2. List data that is re-downloaded or regenerated in every pipeline.
3. Choose regenerable package caches; drop directories that yield no net benefit.
4. Build cache keys from lockfiles and compatible runtimes.
5. Set `pull-push` for cache-managing jobs; use `pull` for parallel consumer jobs.
6. Add fallback keys only when beneficial and within appropriate trust boundaries.
7. Keep build deliverables, manifests, and required reports in artifacts or a registry.
8. Narrow `artifacts:paths`, use `exclude`, and set `expire_in` by data lifecycle.
9. Restrict downloaded artifacts with `dependencies` or `needs:artifacts`.
10. Verify caches/artifacts contain no secrets and cannot be written by untrusted pipelines.
11. Compare restore, save, upload, and download times as well as storage volume after changes.
12. Re-measure whenever Runners, package managers, or pipeline structure change.

## Key Takeaways

- Cache speeds up runs with regenerable data; artifacts preserve specific job outputs.
- Cache is best-effort and can miss; never rely on cache as the sole source for releases or rollbacks.
- Use `cache:key:files` tied to lockfiles and add prefixes for runtime/OS/architecture when needed.
- `pull-push` both downloads and uploads; `pull` only downloads; `push` only uploads.
- Having one cache-managing job while consumer jobs only `pull` reduces overwrites during parallel runs.
- `cache:when` controls when caches are uploaded; do not upload broken data unless it is safe to reuse.
- Keep artifacts via targeted `paths` and lifecycle-based `expire_in`; long-term releases belong in a registry/package store.
- `dependencies` and `needs:artifacts` limit which artifacts are downloaded into a job.
- `artifacts:reports` is for structured reports; `artifacts:paths` is for downloadable/handoff files.
- Never cache or upload secrets; guard against cache poisoning and control artifact access permissions.
- Measure both restore/save times and storage volume; a larger cache is not automatically faster.

## Self-Check Questions

1. Why is a package cache suitable for cache while a specific build's `dist` directory should be stored as an artifact?
2. How does `cache:key:files` handle dependency changes?
3. When should you use `pull` instead of `pull-push`?
4. Why can multiple parallel jobs uploading to the same cache key cause problems?
5. How do `dependencies: []` and `needs:artifacts: false` reduce artifact download overhead?
6. How does `artifacts:reports` differ from `artifacts:paths` in purpose?
7. Which data should not be placed in caches or artifacts, and why?
8. How can you verify that a cache truly reduces pipeline duration and cost?

## References

- [GitLab: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab: CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/)
