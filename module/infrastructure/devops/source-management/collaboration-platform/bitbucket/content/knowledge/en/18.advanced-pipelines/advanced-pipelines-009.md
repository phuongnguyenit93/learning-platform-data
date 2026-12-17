# Optimizing Duration, Reproducibility, and Change-Scoped Builds

A high-quality pipeline must satisfy **three goals simultaneously**: return fast feedback so reviewers are not kept waiting; produce verifiable, reproducible results from an exact commit; and run only the checks warranted by changed files **without missing hidden risks**. A pipeline that finishes quickly by skipping tests when a shared library changes destroys the value of code review. Conversely, running the full suite on every documentation tweak may be safe, yet wastes time and compute.

This lesson belongs to the **Advanced Pipelines** chapter of the **`COLLABORATION_BITBUCKET`** module. Its concepts apply across team collaboration workflows on Bitbucket—workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security policies. The focus is **measured optimization**: shrinking *wall-clock time*, guaranteeing *reproducible builds*, and accurately computing *affected scope*.

> **Scope:** Examples use **Bitbucket Cloud Pipelines** and `bitbucket-pipelines.yml`. Paths such as `services/api`, `apps/web`, npm script names, workspace names, and release formats are illustrative rather than Bitbucket defaults. Runner availability, resource tiers, dynamic conditions, concurrency quotas, and merge-check enforcement depend on plan, runtime version, and workspace policy. Cross-check Atlassian documentation and test in a sandbox repository before applying to production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Measure pipeline duration and identify steps on the **critical path**.
2. Distinguish **wall-clock wait time** from **total compute time / build minutes**.
3. Use caches for dependencies while understanding why caches never replace lockfiles or artifacts.
4. Keep build environments deterministic via commit SHAs, tool versions, Docker image digests, and pinned configs.
5. Run tests in parallel, shard test suites, and transfer artifacts cleanly between steps.
6. Use `condition: changesets`, `includePaths`, and `excludePaths` to scope work to changed files.
7. Recognize the risk that PR pipelines inspect multiple commits whereas branch pipelines inspect only the last commit for changeset conditions.
8. Prevent skipped steps from producing **false green builds**, especially around shared dependencies, CI configs, secrets, and branch protection.
9. Plan rollout, validation, and rollback when improving pipelines.

## 2. Three Optimization Axes That Cannot Be Equated

| Axis | Core question | Metrics or evidence | Risk when over-optimized blindly |
| --- | --- | --- | --- |
| **Duration (speed)** | How soon after push/PR do reviewers get results? | Median/p95 wall-clock, queue time, setup/install/test/upload time. | Adding parallelism inflates total cost or saturates runners. |
| **Reproducibility** | Do identical inputs, environment, and revision yield identical results? | Commit SHA, lockfile, image digest, toolchain, artifact checksum, stable tests. | Stale caches, drifting image tags, or live network calls alter outcomes. |
| **Affected scope** | Which components must be built/tested for this change? | Paths, dependency graph, test matrix, false-skip rate. | Edits to shared code or configs skip mandatory tests. |

The real goal is not "the shortest possible pipeline," but **fast feedback with high confidence before merging into protected branches**.

### 2.1. What Makes Up Pipeline Duration?

One breakdown:

~~~text
Total wait time = queue + startup/clone + restore cache
                + install/build/test + upload artifacts/reports
                + other sequential steps
~~~

Each step has its own duration, yet when steps run **in parallel**, group wait time tracks the **slowest step** rather than the sum of all steps. That is why measuring the *critical path* matters.

Illustrative example:

| Phase | Sequential execution | Proper parallel execution |
| --- | --- | --- |
| Setup + install dependencies | 3 min | 3 min |
| API unit tests | 7 min | Runs alongside Web tests. |
| Web unit tests | 5 min | Runs alongside API tests. |
| Aggregate reports | 2 min | 2 min |
| **Approximate wall time** | **17 min** | **12 min** |

This illustration omits container overhead. **Total billed build minutes may not drop** with parallelism; billed minutes sum step durations multiplied by resource tier per billing rules. Parallelism primarily helps developers **get results sooner**.

Source: [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/).

## 3. Measure First, Optimize Second

### 3.1. Establishing a Baseline

Before touching YAML, sample multiple PRs spanning different sizes and change types:

- Runner queue wait time and container startup time.
- Clone/fetch time, cache extraction, and dependency installation.
- Compile time, per-suite test time, security scans, and artifact/report uploads.
- Total **elapsed wall-clock time** and build-minute consumption.
- P50 and P95 durations, failure rates, rerun rates, and flaky test rates.
- Frequency of docs-only PRs vs. API/web/shared-config changes.
- Frequency of skipped steps and skip reasons.

Sample baseline table:

| PR category | Pre-optimization P50 | Bottleneck | Hypothesis |
| --- | --- | --- | --- |
| `docs/**` only | 9 min | Still builds entire application. | Keep basic lint/secret scan; skip unrelated app builds. |
| API edit | 15 min | Package downloads and sequential tests. | Cache downloads; parallelize independent tests. |
| Shared package edit | 18 min | Both API and Web tests must run. | Keep full scope; optimize build and caching. |
| CI config edit | 14 min | No validation for pipeline config. | Run validation and affected paths. |

Never treat **one warm-cache build** as representative performance. Measure both **cold cache** and **warm cache**, varying PR sizes, runner load, and network variance.

### 3.2. Distinguishing Real Optimization from Metric Gaming

- Shaving runtime by **skipping necessary tests** degrades quality rather than optimizing.
- Raising `size` may cut wall time while consuming more compute credits.
- Parallelism cuts elapsed time without necessarily lowering total minutes.
- Oversized caches can spend more time downloading/extracting than fresh installs.
- One flaky test causing reruns wastes more time than fixing the root flake.

**Rule:** Every optimization requires a clear hypothesis, before/after telemetry, and a non-regression quality bar.

## 4. Reproducibility Starts with Pinning Inputs

Reproducing a build means matching **the exact code, dependencies, configuration, toolchain, and runtime environment**. A "green pipeline" does not guarantee reproducibility.

### 4.1. Five Input Layers to Control

| Layer | How to control | Common failure example |
| --- | --- | --- |
| **Source code** | Build the exact commit SHA triggered by the pipeline. | Uploading artifacts under moving `main` HEAD. |
| **Toolchain** | Pin Node/JDK/Go versions, image digests, and build tools. | `image: node:latest` silently changes between pulls. |
| **Dependencies** | Commit lockfiles and install in strict locked mode. | Running `npm install` that mutates lockfile inside CI. |
| **Environment** | Pin configs, locales, timezones, and feature flags. | Tests sensitive to current date or default timezone. |
| **External inputs** | Fixed test fixtures, mocks, or versioned snapshots. | Pulling unpinned "latest" remote data on every run. |

Bitbucket provides built-in `BITBUCKET_COMMIT` identifying the pipeline's commit SHA. Record it in artifact metadata alongside source branch/PR when relevant. Never assume scan results from commit A remain valid for commit B merely because they share a branch name.

### 4.2. Docker Image Tags Are Not Immutable Digests

Example:

~~~yaml
# Readable illustration, though a mutable tag can be updated by the registry:
image: node:22
~~~

Use **SHA-256 digests** to pin exact image contents:

~~~yaml
# Replace YOUR_VERIFIED_IMAGE_DIGEST with a real digest from a trusted registry.
# Structural template only; CANNOT run verbatim.
image:
  name: node@sha256:YOUR_VERIFIED_IMAGE_DIGEST
~~~

Never put a placeholder digest into production pipelines. Proper workflow:
1. Select an image from an approved registry and verify CPU architecture support.
2. Obtain the registry-published digest and record version/digest in build provenance.
3. Verify toolchain versions inside the image (`node --version`, `npm --version`).
4. Bump digests periodically via PR, running tests before merge.
5. Scan images and apply security patches; **pinning never means keeping vulnerable images frozen forever**.

Source: [Atlassian — Use Docker images as build environments](https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/).

### 4.3. Installing Strictly from Lockfiles

For Node.js projects with a committed `package-lock.json`:

~~~bash
node --version
npm --version
npm ci
npm run build
npm test
~~~

`npm ci` enforces lockfile consistency and installs exact pinned versions. If the lockfile is stale or missing entries, the pipeline must **fail** instead of mutating the lockfile during CI. For pnpm, Yarn, Gradle, or Maven, use equivalent strict/frozen-lockfile flags rather than assuming `npm ci` fits every ecosystem.

**Stronger reproducibility** also requires controlling registries, integrity checksums, native compilation toolchains, base images, timezones/locales, test data, and tool versions.

## 5. Caches Accelerate Builds; They Are Not Sources of Truth

**Caches** store *reproducible* intermediate data so pipelines skip re-downloading or recompiling unchanged dependencies. Caches differ from lockfiles and artifacts:

| Object | Purpose | Safe to lose? | Valid as a release artifact? |
| --- | --- | --- | --- |
| **Lockfile** | Pins the dependency tree. | No; must be versioned in Git. | No, describes inputs only. |
| **Cache** | Speeds up dependency downloads and intermediate builds. | **Yes**, treat strictly as ephemeral. | **No**. |
| **Artifact** | Passes outputs between steps or stores build evidence. | Subject to retention/quotas; not long-term release storage. | Possibly, with verified provenance and checksums. |
| **Release image/package** | Deliverable deployed to environments. | Requires registry/storage with retention policy. | **Yes**, tagged with explicit SHA/tag/digest. |

### 5.1. Pre-Defined Caches vs. Custom Caches

Bitbucket Pipelines provides pre-defined caches like `node`, `pip`, `maven`, `gradle`, and others. Pre-defined caches **do not support file-based cache keys**; to key cache invalidation on a lockfile, define a **custom cache**.

Example custom cache for npm's download cache:

~~~yaml
definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm
~~~

Inside a step:

~~~yaml
- step:
    name: Install and test
    caches:
      - npm-downloads
    script:
      - npm ci --prefer-offline
      - npm test
~~~

`npm ci` cleans and reinstalls `node_modules` from the lockfile while `~/.npm` speeds up tarball retrieval, avoiding blindly reusing an incompatible `node_modules` tree.

**Note:** `definitions.caches` and `key.files` are Bitbucket Pipelines syntax; `package-lock.json` and the referenced npm scripts must actually exist in the repository.

### 5.2. Cache Lifecycle and Invalidation

Per Atlassian documentation:
- Caches are saved upon successful build completion if the cache key does not already exist.
- Existing caches are restored at the start of matching steps.
- Caches are saved only when **compressed size is under 1 GB**.
- Caches **older than one week** may expire automatically and require rebuilding.
- Caches can be cleared manually from the Pipelines UI.
- Caches may not preserve symlinks in ways every tool expects.

**Consequence:** Pipelines must succeed even with an empty cache. If deleting the cache breaks a build, the bug lies in project correctness or reproducibility, not caching.

Source: [Atlassian — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/).

### 5.3. Cache Risks

- **Cache key omits lockfile:** dependencies change yet old cached packages get restored.
- **Cache contains secrets:** sensitive files linger outside intended scope.
- **Oversized cache:** downloading/extracting takes longer than fresh installation.
- **Cache poisoned from untrusted source:** supply-chain risk; control who can write and read caches.
- **Cache eviction:** must never break builds.
- **Concurrent steps writing the same cache:** unpredictable which write persists; populate in a prior setup step or test carefully.

**Rule:** Key caches on **every input affecting their contents**; when toolchains change substantially, include config files and versions in invalidation keys.

## 6. Parallel Execution to Shorten the Critical Path

Independent tests can run in parallel; steps with data dependencies must remain sequential.

~~~mermaid
flowchart LR
    A["Clone + restore dependencies"] --> B["Build output"]
    B --> C["API integration tests"]
    B --> D["Web smoke tests"]
    B --> E["Security scan"]
    C --> F["Aggregate results"]
    D --> F
    E --> F
    F --> G["Review / merge checks"]
~~~

### 6.1. Parallel Steps Example

~~~yaml
pipelines:
  custom:
    full-validation:
      - step:
          name: Build once
          script:
            - ./scripts/build.sh
          artifacts:
            - "dist/**"
      - parallel:
          fail-fast: true
          steps:
            - step:
                name: Contract tests
                script:
                  - ./scripts/test-contract.sh
            - step:
                name: Smoke tests
                script:
                  - ./scripts/test-smoke.sh
~~~

`./scripts/build.sh`, `./scripts/test-contract.sh`, and `./scripts/test-smoke.sh` are **project-authored scripts** that must exist and be tested—they are not built into Bitbucket. Here both parallel test steps read `dist/**` exported by the **step before the parallel group**.

**Critical Atlassian limits:**
- Steps inside **the same parallel group cannot consume artifacts just created by sibling steps in that group**.
- Steps executing **after** a parallel group can consume artifacts from preceding steps, subject to path collision rules.
- If two parallel steps export artifacts to the exact same path, the step appearing later in YAML wins per merge rules; always use **distinct filenames or directories**.
- `fail-fast: true` terminates sibling steps when one fails; use when remaining results lose value upon failure.
- Step counts, concurrency, and resources depend on workspace plan and runtime limits.

Sources: [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/) and [Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/).

### 6.2. Sharding Test Suites

When a long test suite is order-independent, split it across N shards. Atlassian provides:
- `BITBUCKET_PARALLEL_STEP`: **0-based** index of the step in the group.
- `BITBUCKET_PARALLEL_STEP_COUNT`: total number of steps in the group.

Illustrative script call inside a parallel step:

~~~bash
./scripts/run-tests-shard.sh \
  "$BITBUCKET_PARALLEL_STEP" \
  "$BITBUCKET_PARALLEL_STEP_COUNT"
~~~

This script **must be implemented by the project**. It must partition tests deterministically so **every test runs exactly once** with zero omissions or duplicates, and catch missing shards. If tests touch databases, ports, or fixed files, isolate state per shard to prevent race conditions.

### 6.3. Not Every Step Should Be Parallelized

| Step | Parallelize? | Explanation |
| --- | --- | --- |
| Independent API and Web unit tests | Usually yes | Cuts wait time if no shared state exists. |
| Two integration suites sharing one DB | Only with isolation | Concurrent writes to one DB cause flakes. |
| Build producing artifact and test consuming it | **Build first**, test after | Tests cannot consume outputs not built yet. |
| Independent scans post-build | Yes, often | Depends on required inputs/reports. |
| Staging and production deployments | Never automatically | Requires approvals, ordering, and environment permissions. |
| DB migration and starting new app | Usually sequential | Requires compatibility ordering and rollback plans. |

Parallelism cuts **wait time**, yet adding too many steps can trigger resource contention and worsen real elapsed duration.

## 7. Scoping Builds to Changes with `changesets`

`condition: changesets` in Bitbucket Pipelines **runs or skips a step/stage** based on changed files. Two primary selectors exist:
- **`includePaths`**: step runs if **at least one changed file** matches a listed pattern.
- **`excludePaths`**: step is **skipped only if every changed file** matches an excluded pattern; if any file falls outside, the step runs.

**Never combine `includePaths` and `excludePaths` inside the same `changesets` condition.** Patterns are globs evaluated **relative to the repository clone root**, not arbitrary regular expressions.

### 7.1. `includePaths` Syntax

~~~yaml
- step:
    name: Test API when relevant
    condition:
      changesets:
        includePaths:
          - "services/api/**"
          - "packages/shared/**"
          - "package-lock.json"
          - "bitbucket-pipelines.yml"
    script:
      - npm ci
      - npm run test:api
~~~

Goal: API tests run when editing API code, shared packages, lockfiles, or CI config. Paths are illustrative and must reflect the **true dependency graph**. If `apps/web` consumes an API via generated SDKs, edits to OpenAPI schemas or code generators must also be included in `includePaths`.

### 7.2. `excludePaths` Syntax

~~~yaml
- step:
    name: Build unless docs-only
    condition:
      changesets:
        excludePaths:
          - "docs/**"
          - "*.md"
    script:
      - npm ci
      - npm run build
~~~

If a PR edits only `docs/guide.md` and root `README.md`, the step may skip. If the PR also modifies `services/api/refund.ts`, the step still runs because at least one file falls **outside** the exclusion set.

**Watch out:** `*.md` typically matches only a single directory level; deeply nested Markdown files need explicit patterns. Never exclude `**/*.yml` if YAML files affect builds, deployments, or security configurations.

### 7.3. Crucial Difference Between PR and Branch Pipelines

Per Atlassian:

- In **`pull-requests` pipelines**, `changesets` inspects **all commits in the PR**. Any matching file across those commits triggers the step.
- In **other pipeline types**, changeset conditions inspect **only the last commit**. If you push multiple commits at once, changes in earlier commits may not be reflected in that check.

Example:
1. Commit 1 edits `packages/shared/auth.ts`.
2. Commit 2 edits only `docs/README.md`.
3. A **branch pipeline** with `includePaths: ["packages/shared/**"]` can skip tests by looking only at Commit 2.
4. A **PR pipeline** inspects all PR commits and catches the shared package change.

That is why copying PR `changesets` verbatim to protected branches and assuming every change gets tested is unsafe. On **`main`, release branches, or deployments**, run comprehensive verification or a verified full-range diff engine.

Source: [Atlassian — Step options: changesets](https://support.atlassian.com/bitbucket-cloud/docs/step-options/).

### 7.4. Single-Level vs. Multi-Level Globs

| Pattern | Illustrative match | Common misconception |
| --- | --- | --- |
| `services/api/*` | Files one level under `services/api`. | Does not reliably match nested files like `src/auth/x.ts`. |
| `services/api/**` | Nested files and directories. | Not a regex. |
| `package-lock.json` | Lockfile at repo root. | Misses subproject lockfiles. |
| `**/*.ts` | TypeScript files in nested directories. | Per dynamic conditions docs, may **not** match `.ts` files at repo root. |
| `docs/**` | Documentation under `docs`. | Does not include root `README.md`. |

Multiple `includePaths` entries use **OR** logic: any single match triggers the step. With `excludePaths`, the step runs if any changed file falls **outside** every excluded pattern.

Source: [Atlassian — Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/).

## 8. Comprehensive Example: Payments Monorepo

Suppose repository `acme-engineering/payments-platform` has layout:

~~~text
payments-platform/
├── bitbucket-pipelines.yml
├── package.json
├── package-lock.json
├── services/
│   └── api/
├── apps/
│   └── web/
├── packages/
│   └── shared/
├── scripts/
│   └── ci/
└── docs/
    └── README.md
~~~

Team requirements:
- Every PR runs **mandatory baseline checks that cannot be skipped**.
- PRs touching API or shared package run API tests.
- PRs touching Web or shared package run Web tests.
- Docs-only PRs can skip app builds, yet **never skip baseline docs/security checks**.
- `main` always runs full post-merge verification without relying on last-commit-only changesets.
- npm download caching is keyed on lockfile to speed installs without skipping strict installation.

### 8.1. Sample `bitbucket-pipelines.yml`

~~~yaml
# Bitbucket Cloud example; replace scripts with real repository commands.
# image: node:22 is for readability; production should pin an approved digest.
image: node:22

definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  pull-requests:
    '**':
      # Baseline step always runs on every PR.
      - step:
          name: Baseline lint and critical checks
          caches:
            - npm-downloads
          script:
            - npm ci --prefer-offline
            - npm run lint
            - npm run test:critical

      # Two independent test suites, each running only when relevant files change.
      - parallel:
          fail-fast: true
          steps:
            - step:
                name: API tests
                condition:
                  changesets:
                    includePaths:
                      - "services/api/**"
                      - "packages/shared/**"
                      - "package.json"
                      - "package-lock.json"
                      - "bitbucket-pipelines.yml"
                      - "scripts/ci/**"
                caches:
                  - npm-downloads
                script:
                  - npm ci --prefer-offline
                  - npm run test:api

            - step:
                name: Web tests
                condition:
                  changesets:
                    includePaths:
                      - "apps/web/**"
                      - "packages/shared/**"
                      - "package.json"
                      - "package-lock.json"
                      - "bitbucket-pipelines.yml"
                      - "scripts/ci/**"
                caches:
                  - npm-downloads
                script:
                  - npm ci --prefer-offline
                  - npm run test:web

      # Skipped only when all changed files belong to docs-only paths.
      - step:
          name: Build affected application
          condition:
            changesets:
              excludePaths:
                - "docs/**"
                - "*.md"
          caches:
            - npm-downloads
          script:
            - npm ci --prefer-offline
            - npm run build
          artifacts:
            - "dist/**"

  branches:
    main:
      - step:
          name: Full verification on main
          caches:
            - npm-downloads
          script:
            - npm ci --prefer-offline
            - npm run verify:all
~~~

**Assumptions:** `package.json` defines `lint`, `test:critical`, `test:api`, `test:web`, `build`, and `verify:all`, and `build` writes to `dist/`. These are **project scripts**, not Bitbucket defaults. For pnpm/Yarn/Turborepo monorepos or per-package lockfiles, adapt cache keys, commands, and dependency graphs accordingly.

### 8.2. Analyzing Decisions in This Template

| Design choice | Benefit | What must be verified |
| --- | --- | --- |
| Unconditional baseline step | Every PR produces mandatory signal. | Baseline runs real checks, never just `echo ok`. |
| API and Web in parallel | Cuts wait time to review results. | Suites are truly isolated without shared DBs or ports. |
| `packages/shared/**` in both | Shared edits trigger both API and Web tests. | Check for any other shared code paths. |
| `package-lock.json` & `package.json` in `includePaths` | Dependency edits retest both suites. | Are there subproject lockfiles elsewhere? |
| `bitbucket-pipelines.yml` & `scripts/ci/**` | CI edits never skip downstream suites. | Other build scripts may also affect outcomes. |
| Build uses `excludePaths` for docs-only | Skips redundant builds on docs edits. | Mixed docs + code PRs still trigger builds. |
| `main` runs `verify:all` | Avoids last-commit changeset blind spots. | Aligns with branch protection and merge checks. |
| npm cache keyed by lockfile | Speeds installs; auto-invalidates on changes. | Test cold cache, cache loss, and secret safety. |

### 8.3. Explicit Limitations

- This is a **learning template**; Bitbucket does not infer a dependency graph from folder names.
- `Build affected application` still invokes `npm run build` for the whole app whenever any non-docs file changes; building only affected packages requires graph-aware build tooling.
- PR pipelines and `main` branch pipelines are **distinct runs on distinct events**. Avoid duplicate triggers adding no extra verification.
- If policy requires full build/tests **before merging**, running `verify:all` only **after merging to `main`** is insufficient. Enforce full pre-merge checks or merge checks accordingly.
- If the repo includes code generation, migrations, schemas, workflows, or scripts outside listed paths, add them to `includePaths` or default to **fail-safe full builds**.
- `node:22` is not digest-pinned; pin approved digests for strict release reproducibility.

## 9. Dependency-Graph-Aware Build Scoping

File-path filtering is only an approximation. In monorepos, a change can transitively affect multiple targets.

~~~mermaid
flowchart TD
    S["packages/shared"] --> A["services/api"]
    S --> W["apps/web"]
    A --> IT["API integration tests"]
    W --> E2E["Web E2E tests"]
    C["Root config / lockfile"] --> A
    C --> W
~~~

### 9.1. Illustrative Impact Matrix

| Changed file | API tests | Web tests | Full / integration |
| --- | --- | --- | --- |
| `services/api/refund.ts` | Yes | Depends on contract | Yes if API contract changed. |
| `apps/web/components/Button.tsx` | No, if decoupled | Yes | Yes if affecting end-to-end flows. |
| `packages/shared/auth.ts` | Yes | Yes | Run related integration checks. |
| `package-lock.json` | Yes | Yes | Broad verification recommended. |
| `bitbucket-pipelines.yml` | Yes | Yes | Verify CI config and runtime. |
| `docs/README.md` | Not necessarily | Not necessarily | Docs lint, link, and secret scan still needed. |
| `db/migrations/2026...sql` | Yes | Possibly | Mandatory integration/migration tests. |
| `infra/runner-config.yaml` | Possibly | Possibly | Full CI/security validation. |

This is a **team-owned decision matrix**, not something Bitbucket computes automatically. Whenever uncertain whether a file impacts a target, **err on the side of running more tests** rather than skipping for a green icon.

### 9.2. Moving from Path Filters to an Affected-Target Engine

For large repos, use graph-aware tools like Nx, Bazel, Turborepo, or an internal script. Workflow:
1. Identify the **base revision** and commit under analysis.
2. Compute changed files across the **correct diff range**.
3. Map changed files to packages/targets and **transitive dependents**.
4. Treat root configs, lockfiles, CI configs, and unmapped files as **global impact**.
5. Execute affected targets and log/export the computed target list.
6. Run scheduled or release-branch full suites to catch graph-inference blind spots.

**Never blindly run `git diff HEAD~1` on PRs.** A PR can contain multiple commits, merge commits, or shallow clones lacking expected parents. Compute diffs using verified base/head refs with adequate Git history fetched.

## 10. Artifacts and Caches: Using the Right Data Between Steps

### 10.1. When to Use Artifacts

Artifacts pass outputs generated by **an earlier step** to a later step:
- Compiled packages `dist/**`.
- Test reports `reports/**`.
- Coverage reports `coverage/**`.
- Non-sensitive scan results or controlled metadata.

Example:

~~~yaml
pipelines:
  custom:
    verify-built-output:
      - step:
          name: Produce package
          script:
            - ./scripts/build.sh
          artifacts:
            - "dist/**"
      - step:
          name: Verify same output
          script:
            - ./scripts/verify-dist.sh
~~~

Here step 2 inspects step 1's exact output. Never **rebuild the artifact** from fresh dependencies later and claim it is the exact tested artifact. Release reproducibility also demands checksums and provenance.

### 10.2. Artifact Provenance Evidence

A minimal provenance manifest might record:

~~~text
repository: acme-engineering/payments-platform
source_commit: <SHA actually built>
build_pipeline: <pipeline/run identifier>
toolchain: <approved image digest, package manager version>
dependency_lock: <checksum of lockfile>
artifact_sha256: <SHA-256 of the produced archive/package>
security_scan: <linked report/check IDs>
~~~

Do not mistake this placeholder format for a Bitbucket-generated file. Teams can generate a manifest in the build step, store it alongside the artifact in controlled storage, and deploy **that exact artifact**. Rebuilding in production with unlocked `npm install` breaks proof that deployed code matches tested code.

### 10.3. Artifact Limits and Permissions

Artifacts have retention, size, and download constraints depending on type/version. Never treat ephemeral Pipelines artifacts as permanent compliance storage; publish release packages to an approved registry or object store. Never place secrets, tokens, customer data, or private keys into artifacts or test reports.

Source: [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/).

## 11. Optimizing Runners and Resources

### 11.1. Queue Time Is Not Execution Time

If a step takes 4 minutes to run yet sits 12 minutes waiting for a self-hosted runner, cutting `npm ci` from 2 minutes to 1 minute misses the primary bottleneck. Track:
- Queue wait times and workspace/runner concurrency limits.
- Runner online/offline health, capacity, CPU, RAM, disk I/O, and network.
- Multiple pipelines contending for the same runner or shared temporary paths.
- Heavy vs. light workloads; avoid giving heavy machines to trivial lint steps.
- Balancing parallel branch count against quotas and billing.

### 11.2. `size` and `max-time`

Bitbucket provides step options like `size` for compute allocation and `max-time` for step timeouts; exact valid tiers depend on plan, runner, and runtime.

Illustrative example:

~~~yaml
- step:
    name: Memory-intensive integration tests
    size: 2x
    max-time: 30
    script:
      - ./scripts/test-integration.sh
~~~

Do not assume `size: 2x` runs twice as fast. If the bottleneck is network I/O, queuing, or lock contention, adding CPU/RAM barely helps while increasing billed minutes—always measure before and after.

### 11.3. Separating Workloads by Trust Level

- Build/test steps for fork PRs or untrusted branches should run in environments **with zero production secrets**.
- Release steps need dedicated credentials guarded by deployment permissions and approvals where supported.
- Self-hosted runners can reach internal networks and host filesystems; isolate environments so untrusted PRs never run on privileged runners.
- Never pass tokens via Docker build arguments where they linger in layers/logs; use supported secret mechanisms.
- Cap parallelism against shared test dependencies like databases to avoid overload and flaky tests.

Sources: [Atlassian — Run Docker commands in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/), [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 12. Never Optimize by Weakening Quality Gates

Bitbucket Pipelines and merge checks operate as separate layers:
- **Pipelines** determines which steps execute and their outcomes.
- **Build status** reports CI outcomes on a commit.
- **Merge checks** evaluate build, approval, and task requirements per branch settings, plan, and enforcement mode.
- **Branch restrictions** limit who can push or merge to critical branches.
- **Reviewers** catch design and security issues automated checks miss.

### 12.1. The "Green via Skip" Trap

Suppose a PR edits `packages/shared/auth.ts`, while `includePaths` lists only `services/api/**`. API tests get skipped, baseline lint passes, and the PR shows a passing build. That green check **proves nothing about API correctness**.

Verify:
1. Which steps ran and which were **skipped**.
2. Whether changeset rules capture all transitive dependencies.
3. Whether build statuses required by merge checks cover all mandatory tests.
4. Whether high-risk PRs require full validation before merging.
5. When new commits reach a PR, checks update for the new revision and approvals are re-evaluated if required.

**Never judge by "green build count"** if builds run trivial commands or skip mandatory suites.

### 12.2. Fail-Safe Policy

| Change category | Recommended policy |
| --- | --- |
| Clearly scoped docs-only | Skip app builds, yet run docs lint, link checks, secret scans, and baseline. |
| Lockfiles, toolchains, root configs | Re-run all affected targets or full pipeline. |
| Shared libraries / schemas | Run dependent tests and related integration suites. |
| CI config, runners, secret wiring | Full CI validation and security review. |
| Auth, payments, DB migrations | Never skip security/integration tests due to narrow path filters. |
| Releases / hotfixes | Full validation, provenance manifest, and approved release gates. |

On plans supporting **enforced merge checks**, enable them to protect target branches; never assume every workspace plan enforces checks identically. Test a failing/incomplete PR in a sandbox repository to confirm actual enforcement behavior.

Source: [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

## 13. Testing Changeset Strategy with an Expected-Run Matrix

Before rolling out, build an expected-run matrix:

| PR changes | Baseline | API | Web | Build | Risks to watch |
| --- | --- | --- | --- | --- | --- |
| Only `docs/README.md` | Run | Skip | Skip | Skip | Docs checks still required. |
| `services/api/refund.ts` | Run | Run | Skip* | Run | *If API contract impacts Web, add tests. |
| `apps/web/cart.tsx` | Run | Skip | Run | Run | Monitor E2E coverage. |
| `packages/shared/auth.ts` | Run | Run | Run | Run | Auth may require integration/security scans. |
| `package-lock.json` | Run | Run | Run | Run | Broad dependency impact. |
| `bitbucket-pipelines.yml` | Run | Run | Run | Run | CI/security review required. |
| `docs/README.md` + `services/api/refund.ts` | Run | Run | Skip* | Run | Ensure `excludePaths` doesn't skip mixed PRs. |
| `db/migrations/001.sql` | Run | **Expand rules** | **Architecture-dependent** | Run | Migration/integration checks needed. |
| Commit 1 edits shared; Commit 2 edits docs | Run | Runs in PR | Runs in PR | Runs in PR | Differs from branch pipelines checking last commit only. |

`Skip*` is valid only when Web is proven unaffected. If shared API contracts, generated clients, or E2E suites depend on it, adjust the matrix. Treat this as a **design expectation** until tested in a sandbox and verified against actual step lists.

## 14. Implementation Plan: Cutting PR Pipeline Time from 18 Minutes Sensibly

### 14.1. Scenario

The Payments team maintains a monorepo with `services/api`, `apps/web`, and `packages/shared`. Every PR currently runs lint, package install, API unit tests, Web unit tests, and build sequentially. They want faster feedback without ever skipping auth, payment, or CI config checks.

### 14.2. Rollout Steps

1. **Measure baseline** across 10–20 representative PRs: wall time, billed minutes, queue wait, setup, install, compile, tests, cache hit/miss, and retries/flakes.
2. **Map the dependency graph** and group critical paths: API, Web, shared packages, lockfiles, CI configs, migrations, and infra.
3. **Pin inputs**: lockfiles, Node/tool versions, approved Docker image digests, test fixtures/locales.
4. **Add custom cache** `npm-downloads` keyed on lockfile; test both cold and warm cache runs.
5. **Parallelize API and Web tests**, isolating any shared DBs or ports.
6. **Keep baseline unconditional** with explicit minimum required checks.
7. **Add `includePaths`** for API/Web, ensuring shared deps and CI configs trigger both.
8. **Add `excludePaths`** only for expensive build steps on policy-approved docs-only PRs.
9. **Keep full verification** on protected branches or pre-merge gates as required.
10. **Open test PRs** covering every row of section 13's matrix and verify exact run/skip states.
11. **Verify artifact provenance**: the same built SHA is tested without uncontrolled rebuilds.
12. **Re-measure** p50/p95, build minutes, queue time, failure rates, and false skips.
13. **Security review**: runners, secrets, tokens, fork PRs, branch restrictions, and merge checks.
14. **Gradual rollout** with a documented rollback plan if regressions appear.

### 14.3. Acceptance Criteria

| Criterion | Expected result |
| --- | --- |
| **Speed** | P50/p95 drops, or any non-reduction has a measured explanation. |
| **Cost** | Total minutes, sizes, and concurrency stay within approved budget. |
| **Reproducibility** | Builds succeed with empty caches; identical SHA and inputs yield consistent results. |
| **Scope** | Shared code, configs, and migrations never skip required tests. |
| **Parallelism** | Isolated tests with zero DB, port, or artifact race conditions. |
| **Artifacts** | Outputs carry matching SHAs, checksums, and provenance. |
| **Quality gates** | CI statuses and merge checks verified; zero "green via skip" gaps. |
| **Security** | No secrets in caches/artifacts; runners follow least privilege. |
| **Rollback** | Previous working config PR and rollback procedure ready. |

## 15. Common Issues and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Adding cache did not speed up pipeline | Cache too large, slow restore, or network already fast. | Measure restore vs. install; narrow cached paths. |
| Edited lockfile yet old dependencies used | Static cache key omitting lockfile. | Switch to file-based key and strict `npm ci` (or equivalent). |
| Build passes only with warm cache | Project relies on undeclared cached state. | Clear cache and fix dependency/build inputs for clean cold builds. |
| Same image tag gives different results | Mutable tag updated upstream; toolchain drifted. | Pin image digest and update deliberately via PR. |
| Parallel tests aren't faster | Queue congestion, service contention, or duplicated setup. | Measure critical path; tune sharding and concurrency. |
| Parallel step cannot see sibling's artifact | Artifact created by a **sibling** in the same parallel group. | Produce shared artifacts before the group or align pipeline dependencies. |
| Artifacts overwrite each other | Parallel steps write to identical paths. | Write to separate paths/filenames and aggregate afterward. |
| Docs-only PR still triggers build | `excludePaths` missing patterns or non-docs file also changed. | Inspect changed files, root README, and glob matches. |
| API tests skipped when shared package edited | `includePaths` only matched the API folder. | Add shared dependencies, schemas, and configs. |
| Branch pipeline skips tests after multi-commit push | Changesets evaluate only the last commit. | Use PR pipelines, full validation, or a verified diff-range script. |
| Pipeline green even though vital tests didn't run | Skipped steps don't fail; merge checks checked overall status only. | Keep baseline/full gates; inspect step lists and merge policies. |
| `npm ci` fails after package update | Lockfile out of sync or uncommitted. | Fix lockfile in the PR; never auto-mutate lockfiles in CI. |
| Builds crawl on internal runners | Queuing, resource exhaustion, disk/network limits, or offline runner. | Measure queue/capacity and scale authorized runner pool. |
| Build passes yet production differs | Rebuilt artifact at deploy time, env drift, or mismatched secrets/configs. | Deploy the exact tested digest/artifact with versioned env checks. |
| Cache or artifact contains secrets | Uploaded directory holding auth configs or sensitive debug logs. | Revoke/rotate immediately, purge per policy, tighten globs. |

## 16. Optimized Pipelines Implementation Checklist

**Duration**
- [ ] Captured baseline p50/p95, queue time, step durations, and build minutes.
- [ ] Identified the real critical path instead of guessing.
- [ ] Parallel tests share no mutable state or isolate it cleanly.
- [ ] Caches deliver net savings after download/restore overhead.
- [ ] `size` and `max-time` fit workload and budget.

**Reproducibility**
- [ ] Uses exact commit SHA and committed lockfiles.
- [ ] Toolchains and Docker images are version/digest-pinned per policy.
- [ ] Builds succeed cleanly with empty caches.
- [ ] Test data, timezones, locales, and external dependencies are controlled.
- [ ] Artifacts include manifests/provenance without uncontrolled rebuilds.
- [ ] Zero secrets in caches, artifacts, or logs.

**Change Scope**
- [ ] `includePaths` covers code, shared dependencies, lockfiles, and CI configs.
- [ ] `excludePaths` used only when all changes are safely ignorable.
- [ ] Never mixes `includePaths` and `excludePaths` in the same changeset.
- [ ] Tested docs-only, API, Web, shared, config, migration, and multi-commit PRs.
- [ ] Understands PR changesets vs. branch/default changesets.
- [ ] Maintains a baseline or full-validation fallback for uncategorized files.

**Quality and Operations**
- [ ] Merge checks and branch restrictions configured and verified.
- [ ] Reviewers can clearly see which steps were skipped.
- [ ] Fork PRs receive no production secrets or privileged runner access.
- [ ] Logs, artifacts, and reports have clear owners tracking false skips and flakes.
- [ ] Change, post-rollout measurement, and rollback procedures documented.

## 17. Official Atlassian References

1. [Bitbucket Cloud — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/): built-in caches, custom caches with `key.files`, retention/size limits, and cold/warm builds.
2. [Bitbucket Cloud — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `condition: changesets`, `includePaths`, `excludePaths`, PR vs. branch differences, and step resources.
3. [Bitbucket Cloud — Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/): globs and change/variable conditions.
4. [Bitbucket Cloud — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/): parallelism, `fail-fast`, step indexes, and artifact limits.
5. [Bitbucket Cloud — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): passing outputs between steps and artifact management.
6. [Bitbucket Cloud — Use Docker images as build environments](https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/): pinning images by digest.
7. [Bitbucket Cloud — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): `BITBUCKET_COMMIT`, parallel variables, and credentials.
8. [Bitbucket Cloud — Run Docker commands in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/): runtimes, Docker services, caching, and secret protection.
9. [Bitbucket Cloud — Pipeline configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML structure for stages, steps, clone, and parallel blocks.
10. [Bitbucket Cloud — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): quality gates and plan-based enforcement.

## 18. Key Takeaways

Optimizing Bitbucket Pipelines means far more than **shaving seconds**. An effective pipeline **measures the true critical path**, uses caches to accelerate installs while **installing strictly from lockfiles and staying reproducible with empty caches**, parallelizes cleanly across artifact and data boundaries, and applies `changesets` to **skip work only when changes are proven unrelated to that check**. In PR pipelines, changesets evaluate all commits of the PR; in branch/default pipelines, path filters may inspect only the last commit. Above all, treat **shared libraries, lockfiles, CI configs, migrations, and security checks as cross-cutting impacts** rather than isolated folders, and preserve **peer reviews, branch restrictions, build statuses, merge checks, and deployment permissions** as independent control layers—a faster pipeline is only valuable when its results stay accurate, traceable, and trustworthy.
