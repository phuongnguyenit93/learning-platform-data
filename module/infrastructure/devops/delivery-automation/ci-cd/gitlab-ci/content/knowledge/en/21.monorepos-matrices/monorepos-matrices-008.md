# Managing Dependencies, Artifacts, and Job Limits at Scale

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. As a repository grows into a monorepo with many services, shared libraries, and test combinations, job counts can rise quickly. At that scale, the pipeline must not only run correctly—it must pass the right outputs between jobs, avoid downloading unnecessary data, and keep job counts within GitLab and Runner resource limits.

This lesson guides you through modeling dependencies between services, choosing `needs` and artifacts appropriately, using caches effectively, building/testing with matrices, and bounding fan-out as you scale. Learners also practice splitting pipelines with child pipelines and understanding limits that can prevent pipeline creation or cause long queues.

After this lesson, learners can:

- Build a dependency graph for services and shared libraries in a monorepo.
- Run only jobs relevant to modified source code.
- Use `needs` to form a DAG and start jobs as soon as dependencies complete.
- Control downloaded artifacts via `needs:artifacts` or `dependencies`.
- Distinguish between artifacts, caches, package registries, and container registries.
- Avoid artifact collisions when running parallel or matrix jobs.
- Use `parallel` and `parallel:matrix` without generating excessive jobs.
- Select exact shards using `needs:parallel:matrix`.
- Split pipelines into child pipelines when isolating services or generating dynamic configs.
- Monitor limits on `needs`, matrix permutations, pipeline hierarchy, and Runner concurrency.

## 1. Why does a monorepo need dependency and job count management?

A monorepo can contain many components:

```text
repo/
  services/
    api/
    web/
    billing/
  libs/
    common/
    auth/
  tools/
  deploy/
```

If every commit runs full build/test/deploy pipelines for every service, pipeline duration and job counts scale with total repository size. A small change in `services/web/` should not necessarily build `services/billing/`. Conversely, a change in `libs/common/` can affect multiple services and must trigger the corresponding verification paths.

Common scaling problems:

- Many jobs download the same large dependencies or artifacts without using them.
- Test jobs start late because they wait for the entire preceding stage to finish.
- Matrices generate hundreds of jobs for unnecessary combinations.
- Parallel jobs overwrite artifacts sharing the same name or path.
- Improper cache sharing degrades hit rates or pollutes builds.
- Runners lack concurrency, leaving most jobs pending.
- Pipelines hit limits on `needs`, active job counts, or hierarchy size.

The goal is a small, clear, and accurate dependency graph: run only what is needed, transfer only what is needed, and parallelize only within what infrastructure can serve.

## 2. Modeling the monorepo dependency graph

Before writing `.gitlab-ci.yml`, identify relationships between services and shared libraries. Example:

```mermaid
flowchart TD
    COMMON[libs/common] --> API[services/api]
    COMMON --> WEB[services/web]
    AUTH[libs/auth] --> API
    API --> API_BUILD[Build API]
    WEB --> WEB_BUILD[Build Web]
    API_BUILD --> API_TEST[Test API]
    WEB_BUILD --> WEB_TEST[Test Web]
    API_TEST --> API_IMAGE[Package API image]
    WEB_TEST --> WEB_IMAGE[Package Web image]
```

This graph shows which changes can affect which components. Dependency graphs can be managed by build tools such as Nx, Bazel, Turborepo, or a team-maintained manifest. Without dedicated tooling, start with a dependency table:

| Changed component | Jobs to run |
| --- | --- |
| `services/api/**` | Build, test, and package API. |
| `services/web/**` | Build, test, and package Web. |
| `libs/common/**` | Build/test API and Web since both use the library. |
| `libs/auth/**` | Build/test API. |
| `deploy/**` | Validate deployment configuration and check related releases. |
| `tools/**` | Run tests for tooling or components depending on those tools. |

Do not map directories strictly one-to-one to jobs. A change in a shared library must trigger consumers that depend on it. When the dependency graph grows complex, use an affected-project detector instead of maintaining ever-longer glob lists.

## 3. Running only relevant jobs with `rules:changes`

`rules:changes` runs a job when specified paths change. For small monorepos or simple dependency graphs, this is a fast, readable way to cut job counts.

Example:

```yaml
stages:
  - build
  - test

build_api:
  stage: build
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  script:
    - ./ci/build.sh api

build_web:
  stage: build
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  script:
    - ./ci/build.sh web
```

In this example, changing `libs/common/` triggers both API and Web; changing `libs/auth/` triggers only API. Jobs whose rules do not match are excluded from the pipeline.

### 3.1. Watch out for pipeline types

`rules:changes` compares changes based on pipeline context by default. On push pipelines, GitLab compares against the previous commit. On merge request pipelines, GitLab compares against the target branch. On pipelines without a push event—such as schedules, tags, manual runs, or web triggers—`changes` may evaluate to true because there is no prior commit to compare against.

When you need an explicit baseline ref, use `compare_to`:

```yaml
test_api:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/api/**/*
          - libs/common/**/*
  script:
    - ./ci/test.sh api
```

This example runs the scheduled API test only if content differs from `main`. Choose a comparison ref matching the project's branches and workflow; do not reference a deleted or non-existent ref.

### 3.2. Limitations of path rules

`rules:changes` handles path-based changes well, but does not automatically infer source-code dependencies. If a shared library affects multiple services, list consumers explicitly or let a build-graph tool resolve them. Patterns must be reviewed carefully, especially for root config files such as `pom.xml`, `package-lock.json`, `gradle/libs.versions.toml`, or shared Dockerfiles.

When combining rules with `needs`, ensure dependent jobs share consistent creation conditions. If an upstream dependency is excluded from the pipeline while a downstream job is still created, pipeline creation can fail. Use `needs:optional` only when the dependency is genuinely optional; otherwise, align rules so producers and consumers are created together.

## 4. Using `needs` to create a DAG instead of waiting for whole stages

By default, GitLab executes pipelines stage by stage: every job in the previous stage must finish before the next stage begins. `needs` creates direct dependencies between jobs. Once all its dependencies finish, a job can start immediately even while other jobs in the previous stage are still running.

Example:

```yaml
stages:
  - build
  - test
  - package

build_api:
  stage: build
  script:
    - ./ci/build.sh api

build_web:
  stage: build
  script:
    - ./ci/build.sh web

test_api:
  stage: test
  needs:
    - build_api
  script:
    - ./ci/test.sh api

test_web:
  stage: test
  needs:
    - build_web
  script:
    - ./ci/test.sh web
```

`test_api` does not have to wait for `build_web`; it only waits for `build_api`. Likewise, `test_web` does not wait for API. This creates two independent streams inside the same pipeline.

```mermaid
flowchart LR
    BA[Build API] --> TA[Test API]
    BW[Build Web] --> TW[Test Web]
    TA --> PA[Package API]
    TW --> PW[Package Web]
```

`needs: []` allows a job to run as soon as the pipeline is created, waiting on no other jobs. Use it for linting or independent config checks that truly need no source artifacts from earlier jobs.

## 5. Managing artifact downloads with `needs:artifacts`

When a job uses `needs`, GitLab downloads artifacts only from jobs listed in `needs`. You can toggle artifact downloads using `artifacts: true` or `artifacts: false`.

```yaml
build_api:
  stage: build
  script:
    - ./ci/build.sh api
  artifacts:
    paths:
      - dist/api/
    expire_in: 2 days

test_api:
  stage: test
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./ci/test-built.sh dist/api/

lint_api:
  stage: test
  needs:
    - job: build_api
      artifacts: false
  script:
    - ./ci/lint-source.sh services/api/
```

`test_api` requires the built binary, so it downloads the artifact. `lint_api` only needs the checked-out source code, so it skips downloading build outputs. Setting `artifacts: false` reduces network transfer and workspace disk usage.

When using `needs`, artifacts are not automatically downloaded from all jobs in prior stages. Only declared jobs act as artifact sources. Do not declare both `dependencies` and `needs` in the same job; choose one mechanism consistently for the pipeline flow.

## 6. When to use `dependencies`?

If a pipeline still uses stage ordering and only wants to restrict which prior-stage jobs supply artifacts, use `dependencies`:

```yaml
test_api:
  stage: test
  dependencies:
    - build_api
  script:
    - ./ci/test-built.sh dist/api/
```

`dependencies` controls only which jobs provide artifacts. It does not build a DAG and does not allow jobs to start earlier than stage ordering. If you want both early execution and selective artifact sources, use `needs` with `artifacts: true/false`.

To skip downloading artifacts from any prior-stage job, use:

```yaml
lint:
  stage: test
  dependencies: []
  script:
    - ./ci/lint-source.sh
```

Do not confuse `dependencies` with the source code's dependency graph. It strictly governs artifact transfers between jobs.

## 7. Distinguishing artifacts, caches, and package registries

These mechanisms serve different purposes:

| Mechanism | Used for | Characteristics |
| --- | --- | --- |
| Job artifacts | Exact output of one job needed by another job in the pipeline. | Tied to pipeline/job, has retention, serves as build/test evidence. |
| Cache | Downloaded dependencies or regenerable data to speed up later jobs. | Can miss or be overwritten; should never be the sole source guaranteeing a build. |
| Package registry | Versioned packages or releases reused across multiple pipelines/projects. | Has versions, access control, and a lifecycle independent of job artifacts. |
| Container registry | Container images identified by tag or digest. | Suited for build-once images promoted across environments. |

Examples:

- `dist/api/app.jar` built in the pipeline and tested immediately: artifact.
- `.m2/repository/` or `.npm/` to avoid re-downloading dependencies: cache.
- `com.example:api:2.7.0` consumed by multiple projects: Maven Package Registry.
- `registry.example.com/api@sha256:...` deployed to staging and production: Container Registry.

Never use a cache to pass mandatory binaries from build to deploy. Caches may be absent on another runner or evicted at any time. Never use short-lived artifacts as long-term release distribution for customers or external pipelines.

## 8. Keying caches by dependency manifest

Caches should rotate when lockfiles or dependency environments change. Use `cache:key:files` to derive keys from file contents:

```yaml
cache:
  key:
    files:
      - package-lock.json
    prefix: "npm-node20"
  paths:
    - .npm/

test_web:
  stage: test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

When `package-lock.json` changes, the key changes and the stale primary cache is not used. `prefix` separates caches by runtime or OS, such as `npm-node20-linux-amd64`.

Key principles:

- Cache only dependency directories, avoiding caching the entire workspace.
- Separate keys by lockfile, runtime, and platform if dependencies include native binaries.
- Never share untrusted caches between protected and unprotected branches if cache contents could be tampered with.
- Caches are not secure storage for secrets or credentials.
- Runners must share a cache backend or distributed cache if multiple runners read/write together.
- On a cache miss, the job must still install dependencies and succeed; caching is purely an optimization.

## 9. Using cache policies to avoid concurrent writes

If many parallel jobs share the same cache key, they may all upload the cache at job completion. This increases bandwidth consumption and introduces archive update races.

You can use a cache-preparation job with `policy: push`, while consumer jobs use `policy: pull`:

```yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  cache:
    key:
      files:
        - package-lock.json
      prefix: npm-node20
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm

test_web:
  stage: test
  cache:
    key:
      files:
        - package-lock.json
      prefix: npm-node20
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

The preparation job only uploads; test jobs only download and never overwrite. If `test_web` needs to update the cache, consider a dedicated cache-producer job or use `pull-push` when only one job owns that key.

Cache availability depends on runners and backends. With autoscaled runners, configure a distributed cache such as object storage or an appropriate sharing mechanism; never assume one runner's local cache exists on another runner.

## 10. Narrowing artifacts and retention periods

Artifacts should contain only files downstream jobs actually need. Avoid placing entire workspace directories, `.git`, dependency caches, or temporary files inside artifacts.

```yaml
package_api:
  stage: package
  script:
    - ./ci/package.sh api
  artifacts:
    name: "api-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/api/app.jar
      - dist/api/checksum.txt
    exclude:
      - dist/api/tmp/**
    expire_in: 7 days
```

`artifacts:paths` selects files to upload; `exclude` drops unneeded files. Set `expire_in` to cover downstream access windows. For long pipelines or manual approvals waiting days, ensure artifacts have not expired when deployment jobs start.

Artifact paths are relative to `$CI_PROJECT_DIR`. Never write secrets, production `.env` files, tokens, or credentials into artifacts. Downstream jobs and users with project permissions can download them.

By default, artifacts are uploaded only from successful jobs. Use `artifacts:when: always` to retain logs or diagnostics even when a job fails. For `artifacts:reports`, GitLab uploads reports regardless of job success or failure; however, certain findings are ingested only when the report-producing job succeeds.

Additional note: keeping artifacts for the latest pipeline per ref can retain artifacts longer than `expire_in`. In projects with many jobs or large artifacts, account for storage usage and consider disabling latest-artifact retention if unnecessary.

## 11. Avoiding artifact collisions in parallel jobs

A job using `parallel` or `parallel:matrix` spawns multiple job instances. If those instances upload the same artifact name/path, when a downstream job downloads all artifacts, files can overwrite one another, leaving only one copy.

Example avoiding collisions with per-instance paths and artifact names:

```yaml
build_service:
  stage: build
  parallel:
    matrix:
      - SERVICE: [api, web]
  script:
    - ./ci/build.sh "$SERVICE" --output "dist/$SERVICE/"
  artifacts:
    name: "$SERVICE-$CI_COMMIT_SHORT_SHA"
    paths:
      - "dist/$SERVICE/"
    expire_in: 2 days
```

Each instance outputs to `dist/api/` or `dist/web/` and embeds `SERVICE` in the artifact name. When downstream needs both, extract into non-overlapping paths or package outputs per service.

## 12. Using `parallel:matrix` to test multiple combinations

`parallel:matrix` spawns multiple jobs from variable values. It lets you test multiple runtimes, OSes, architectures, or services using the same script.

```yaml
test_matrix:
  stage: test
  parallel:
    matrix:
      - SERVICE: [api, web]
        RUNTIME: [node20, node22]
  script:
    - ./ci/test.sh "$SERVICE" "$RUNTIME"
```

Two variables with two values each generate (2 \times 2 = 4) jobs:

| Job | SERVICE | RUNTIME |
| --- | --- | --- |
| 1 | api | node20 |
| 2 | api | node22 |
| 3 | web | node20 |
| 4 | web | node22 |

You can combine different variable groups to create asymmetric matrices:

```yaml
test_matrix:
  parallel:
    matrix:
      - OS: [ubuntu, alpine]
        ARCH: [amd64, arm64]
      - OS: [windows]
        ARCH: [amd64]
```

This matrix creates five combinations, not six, because Windows declares only one architecture. Enumerate meaningful combinations rather than generating a large Cartesian product and skipping unneeded jobs.

## 13. Matrix and job count limits

GitLab bounds the number of job instances from `parallel` between 1 and 200. For `parallel:matrix`, maximum permutations are 200. Other limits also constrain pipelines:

| Limit | Default / current documented value | Impact |
| --- | --- | --- |
| `parallel` | 1–200 job instances per job definition. | Cannot scale a single job into thousands of shards. |
| `parallel:matrix` | Maximum 200 permutations. | Larger matrices fail to create a pipeline with that definition. |
| Dependencies in `needs` per job | Default 50; adjustable on GitLab Self-Managed/Dedicated. | A job cannot arbitrarily declare hundreds of upstream jobs. |
| Job activity limit | Configured by instance/project/group. | Can reject pipeline creation with `job_activity_limit_exceeded`. |
| Runner concurrency | Depends on Runner configuration and available runners. | Jobs are created but queue as pending when slots are scarce. |
| Pipeline hierarchy | Default maximum 1000 downstream pipelines. | Caps total pipelines across a parent/child tree. |

These numbers can vary by GitLab version, tier, and Self-Managed configuration. Check actual instance limits before designing large matrices. Creating jobs does not equal running them simultaneously: Runner concurrency and capacity dictate true parallelism.

## 14. Using `needs:parallel:matrix` to depend only on matching shards

If a downstream job declares `needs` on a matrix job without selecting a subset, it depends on all matrix instances. This forces every test job to wait for every build shard and download artifacts from all shards.

`needs:parallel:matrix` lets you specify the required instances:

```yaml
build:
  stage: build
  parallel:
    matrix:
      - OS: [ubuntu, alpine]
        ARCH: [amd64, arm64]
  script:
    - ./ci/build.sh "$OS" "$ARCH"
  artifacts:
    name: "$OS-$ARCH"
    paths:
      - "dist/$OS/$ARCH/"

test:
  stage: test
  parallel:
    matrix:
      - OS: [ubuntu, alpine]
        ARCH: [amd64, arm64]
  needs:
    - job: build
      parallel:
        matrix:
          - OS: ['$[[ matrix.OS ]]']
            ARCH: ['$[[ matrix.ARCH ]]']
  script:
    - ./ci/test.sh "$OS" "$ARCH"
```

Each `test` instance waits only for the `build` instance with the matching OS and ARCH. This cuts wait times and unnecessary artifact downloads. Matrix expressions were introduced in GitLab 18.6; they are resolved at pipeline creation, reference only matrix identifiers, and do not support arbitrary string transforms or logic. On older GitLab instances, declare explicit mappings or use suitable static pipelines.

The identifier order in `needs:parallel:matrix` must match the referenced matrix definition. Validate pipeline configurations with CI Lint whenever modifying matrix structures.

## 15. Managing artifacts in matrix `needs`

When `needs` references a matrix job without `needs:parallel:matrix`, GitLab defaults to depending on every instance of that job and downloading artifacts from all of them. If artifact files share identical names/paths, contents can be overwritten.

To prevent errors:

- Use distinct paths by service, OS, architecture, or shard.
- Include matrix variables in `artifacts:name`.
- Declare dependencies only on shards the downstream job actually needs.
- Use `artifacts: false` when you need to wait on a job without downloading its outputs.
- When outputs must be combined, create an explicit aggregation job and write distinct output artifacts.

Never rely on artifact download ordering to decide which file wins on name collisions. Make names and paths unique at the producer.

## 16. Splitting a monorepo into child pipelines

With many independent services, a parent pipeline can detect changed areas and trigger a child pipeline per service. This lets each service manage its own stages, rules, matrices, and artifacts.

Static child pipeline example:

```yaml
stages:
  - detect
  - services

api_pipeline:
  stage: services
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror

web_pipeline:
  stage: services
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  trigger:
    include:
      - local: services/web/.gitlab-ci.yml
    strategy: mirror
```

`strategy: mirror` makes the trigger job reflect the downstream pipeline's status, ensuring the parent pipeline does not succeed before child pipelines finish. If waiting for child status is not needed, select a trigger strategy matching your aggregation requirements.

### 16.1. Dynamic child pipelines

With a large dependency graph, a job can identify affected services and generate a YAML file containing pipelines only for those services:

```yaml
generate_child_config:
  stage: detect
  script:
    - ./ci/detect-affected-services.sh > generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run_affected_services:
  stage: services
  needs:
    - job: generate_child_config
      artifacts: true
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: mirror
```

Generated YAML can include jobs for affected services, each with its own matrix or dependencies. Configuration artifacts must stay within instance size limits. GitLab evaluates artifact paths on the server, so use `/` in child config paths even when the trigger job runs on a Windows runner.

CI/CD variables cannot be used inside `include` of a dynamic child pipeline. When dynamic values are needed, embed them directly into the generated YAML file or use supported input/variable mechanisms.

Child pipelines organize and partition pipelines, but do not eliminate total job counts. A pipeline hierarchy defaults to a limit of 1000 downstream pipelines; nested child pipelines go at most two levels deep. Avoid spawning a child pipeline per file or tiny change; group by service or bounded batch.

## 17. Fetching artifacts across pipelines or projects

Within the same pipeline, use `needs` or `dependencies`. Across parent/child pipelines, use `needs:pipeline:job` to fetch artifacts from a successfully completed job within the same pipeline hierarchy.

Example of a child pipeline fetching an artifact from its parent:

```yaml
consume_parent_build:
  script:
    - ./ci/test-built-app.sh dist/app.tar.gz
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build_app
```

`PARENT_PIPELINE_ID` must be passed from the parent pipeline via an appropriate variable. `needs:pipeline:job` fetches artifacts only from succeeded jobs within that hierarchy.

To fetch artifacts from another project/pipeline, you can use `needs:project`:

```yaml
consume_shared_library:
  stage: build
  needs:
    - project: platform/shared-library
      job: publish_snapshot
      ref: main
      artifacts: true
  script:
    - ./ci/build-consumer.sh
```

`needs:project` retrieves artifacts from the latest successful pipeline for the specified job/ref; it does not wait for an actively running external pipeline to finish. Therefore, do not treat it as a synchronization lock between two pipelines. When exact dependency versions are needed, prefer immutable package versions or pass explicit artifact/version references via release metadata.

## 18. Runner concurrency limits and resource pressure

A pipeline can create 100 jobs while runners can execute only 10 concurrently. Remaining jobs stay pending. Increasing `parallel` will not speed up a pipeline if runners, CPU, memory, network, or registries are already the bottleneck.

When tuning concurrency, monitor:

- Pending job count and queued duration.
- Runner `concurrent` and `limit` settings.
- CPU/memory on runner hosts and container executors.
- Network throughput to GitLab, container registries, package registries, and object storage.
- Artifact/cache download times and cache miss rates.
- Shared resources such as test databases, staging environments, and API quotas.
- Concurrent pipelines running in the same project/group.

If many jobs download a large dependency simultaneously, raising concurrency can slow down the network and registry. If every job spins up integration tests against a shared database, excessive concurrency can exhaust database connections. Pick limits based on measured throughput rather than the maximum number of jobs you can spawn.

## 19. Strategies for bounding jobs at scale

Several ways to control fan-out:

1. Use `rules:changes` or affected-project analysis to omit unrelated jobs.
2. Include only supported runtime/OS/architecture combinations in matrices.
3. Partition matrices into sensible groups instead of every possible combination.
4. Use `needs:parallel:matrix` so downstream jobs wait only on matching shards.
5. Split child pipelines by service or bounded groups rather than per file.
6. Match Runner concurrency to CPU, memory, and backing services.
7. Use `resource_group` for deployment environments/resources that cannot update concurrently; note this serializes jobs sharing the key rather than reducing job counts.
8. Avoid triggering many schedules at the exact same minute; stagger schedules to smooth clone/build bursts.
9. Set `interruptible: true` on build/test jobs that can safely stop when a newer pipeline supersedes an older one.
10. Track job activity limits and pipeline hierarchy limits on your GitLab instance.

When a job has too many upstream dependencies, consider an aggregation job or grouped artifacts rather than listing hundreds of entries in `needs`. The default `needs` limit is 50 dependencies per job; GitLab Self-Managed and Dedicated can adjust this in CI/CD limits.

## 20. Sample monorepo pipeline with dependencies and artifacts

The example below uses `rules` to select services, `needs` to form a DAG, and artifacts to pass build outputs to test/package stages:

```yaml
stages:
  - build
  - test
  - package

build_api:
  stage: build
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  script:
    - ./ci/build.sh api --output dist/api/
  artifacts:
    name: "api-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/api/app.jar
      - dist/api/manifest.json
    expire_in: 3 days

build_web:
  stage: build
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  script:
    - ./ci/build.sh web --output dist/web/
  artifacts:
    name: "web-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/web/
    expire_in: 3 days

test_api:
  stage: test
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./ci/test-built.sh api dist/api/app.jar

test_web:
  stage: test
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  needs:
    - job: build_web
      artifacts: true
  script:
    - ./ci/test-built.sh web dist/web/

package_api:
  stage: package
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  needs:
    - job: test_api
      artifacts: false
    - job: build_api
      artifacts: true
  script:
    - ./ci/package-image.sh api dist/api/app.jar

package_web:
  stage: package
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  needs:
    - job: test_web
      artifacts: false
    - job: build_web
      artifacts: true
  script:
    - ./ci/package-image.sh web dist/web/
```

In this example:

- API and Web are created only when their respective paths change.
- Changing `libs/common/` triggers both services.
- `test_api` waits only on `build_api`; `test_web` waits only on `build_web`.
- Package jobs wait on their corresponding tests and download artifacts from the build jobs.
- Artifact paths are isolated per service to avoid overwriting one another.
- Unrelated jobs are omitted from the pipeline and consume no runner slots.

This example assumes the build/test/package scripts exist. In production projects, if a dependency job might be excluded by rules differing from the consumer's, align the rules or use `needs:optional` when the dependency is truly optional. Run CI Lint and inspect the pipeline graph across representative changes to API, Web, common library, and auth library.

## 21. Common errors and resolutions

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Downstream job does not start even though dependency finished | `needs` references wrong job or dependency was excluded by rules. | Check job names, rules, and use `needs:optional` only when appropriate. |
| Pipeline fails to create with `job needs ... does not exist` | Dependency job was not created in that pipeline. | Align producer/consumer rules or declare an optional dependency. |
| Job downloads too many artifacts | Using stage defaults or `needs` on an entire matrix job. | Use `needs:artifacts` to pick sources and `artifacts: false` for dependencies whose files aren't needed. |
| Artifact files get overwritten | Multiple parallel jobs upload the same name/path. | Make artifact paths/names unique by service/shard. |
| Job reports artifact not found | Artifact expired, producer failed, or path wasn't uploaded. | Check producer status, `artifacts:paths`, `expire_in`, and retention. |
| Cache misses on other runners | Local cache, mismatched keys, or runners not using distributed cache. | Check cache key/backend and runner configuration. |
| Cache produces inconsistent results | Key is too broad or cache stores branch/runtime-specific outputs. | Separate keys by lockfile, runtime, OS, and architecture. |
| Matrix fails to create pipeline | Exceeds 200 permutations or job activity limit. | Reduce combinations, split into child pipelines, or adjust instance limits. |
| Many jobs stuck pending | Low runner concurrency or resource exhaustion. | Measure queued duration and scale capacity deliberately. |
| `job_activity_limit_exceeded` | Total active jobs exceed instance limit. | Reduce fan-out, stagger pipelines, and review CI/CD limits. |
| `needs` exceeds limit | A single job depends on too many upstream jobs. | Group dependencies or use an aggregation job; check default limit of 50. |
| Child pipeline does not reflect status to parent | Trigger does not wait on downstream per desired strategy. | Choose `strategy: mirror` or an appropriate trigger strategy. |
| `needs:project` fetches stale artifact | Endpoint pulls latest successful pipeline and does not wait for running pipelines. | Use immutable versions or synchronize publishing before consumer runs. |

## 22. Controlled pipeline scaling workflow

1. Diagram the dependency graph of services and shared libraries.
2. Measure build/test durations, artifact transfers, cache restores, and queue times.
3. Add `rules:changes` or affected-project detection to drop unrelated jobs.
4. Convert necessary relationships to `needs` to form a DAG.
5. Specify explicit artifact producers and consumers; skip unneeded artifact downloads.
6. Separate dependency caches from build output artifacts.
7. Use matrices for meaningful combinations and assign distinct output names.
8. Select shard dependencies with `needs:parallel:matrix` when supported by your GitLab version.
9. Split child pipelines by service when config or job counts grow too large.
10. Check job counts, `needs` counts, hierarchy size, and Runner capacity.
11. Run CI Lint, inspect the pipeline graph, and test representative change scenarios.
12. Compare duration and resource usage before and after scaling.

## 23. Principles for managing dependencies, artifacts, and job limits

- Model the dependency graph before deciding which jobs need to run.
- Build/test only affected services; remember to trigger consumers when shared libraries change.
- Use `needs` for true dependencies so jobs start early.
- Use `needs:artifacts` or `dependencies` to control downloaded data.
- Never combine `needs` and `dependencies` in the same job.
- Use artifacts for exact in-pipeline outputs; caches for regenerable dependencies; registries for versioned packages/images.
- Keep artifact paths, names, and cache keys distinct by service, runtime, and shard.
- Set `expire_in` long enough for downstream jobs without retaining unneeded outputs.
- Prevent artifact collisions across parallel/matrix jobs.
- Keep matrices within 200 permutations and `needs` within instance limits.
- Distinguish created jobs from jobs running concurrently on Runners.
- Use child pipelines to isolate services and dynamic configs while keeping total hierarchy size in check.
- Monitor queued duration, cache hit rates, artifact transfers, runner utilization, and job activity limits.
- Validate pipeline graphs and CI Lint before scaling up.

A monorepo pipeline can scale while staying fast if dependencies are modeled accurately, jobs run only when needed, and data is transferred selectively. `needs`, artifacts, caches, matrices, and child pipelines work together as complementary tools; GitLab and Runner limits define the safe concurrency envelope so the pipeline never creates more work than the infrastructure can handle.

## References

- [GitLab Docs: Improving monorepo performance](https://docs.gitlab.com/user/project/repository/monorepos/)
- [GitLab Docs: Make jobs start earlier with `needs`](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: CI/CD YAML syntax — `needs`, `parallel` and `parallel:matrix`](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Matrix expressions](https://docs.gitlab.com/ci/yaml/matrix_expressions/)
