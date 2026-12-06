# Separating Artifacts from Cache and Measuring Before/After Optimization

This lab belongs to the **Comprehensive Practice** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners through designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

Within a pipeline, multiple jobs may download the same dependencies, compile source code, and produce outputs. If every job repeats every step, execution time and runner costs increase. Conversely, if caches and artifacts are misused, pipelines can end up depending on unstable data, running against stale outputs, or exposing sensitive information.

This lab builds a sample pipeline for a Node.js application. First, you measure a baseline where each job installs dependencies independently without passing outputs between jobs. Then you optimize by using caches for reproducible dependency data and artifacts to pass required results between jobs, and re-measure under identical conditions. The goal is to know what got faster, why it got faster, and whether output integrity remains intact.

## 1. Objectives and Learning Outcomes

Upon completion, learners will be able to:

- Distinguish between a job's cache, artifacts, and workspace.
- Choose appropriate data to cache versus data to store as artifacts.
- Construct cache keys based on lockfiles and runtime versions.
- Specify which jobs read/write caches using cache policies.
- Pass installed dependencies from a preparation job to lint, test, and build jobs.
- Pass the build bundle from the build job to the deploy job using artifacts.
- Measure the execution time of individual steps and overall pipeline duration.
- Compare pre- and post-optimization performance across equivalent runs.
- Test cache misses, expired artifacts, and jobs running on different runners.

The lab deliverables consist of a baseline pipeline, an optimized pipeline, measurement tables with at least five runs for each state, and an explanation of trade-offs regarding speed, reliability, storage size, and cost.

## 2. Understanding Cache, Artifacts, and Workspace

These three mechanisms address three distinct needs:

| Mechanism | Purpose | Lifecycle | Examples |
| --- | --- | --- | --- |
| Workspace | Temporary files for a single running job | Typically tied to the job; should not be assumed usable by later jobs | Source checkout, temp files, build directory |
| Cache | Reuse recreatable data to reduce repeated work | Reusable across jobs/pipelines if sharing cache key and backend | npm download cache, Maven/Gradle dependency cache |
| Artifact | Store job outputs for downstream jobs or users | Stored by GitLab per pipeline/job and kept per expire policy | Binaries, packages, test reports, deployment files |

A practical rule of thumb:

- If losing the data means the job can regenerate it from scratch, that data may be suited for caching.
- If a downstream job needs the exact output produced by an upstream job, use an artifact.
- If data is used only within a single job, leave it in the workspace without uploading it to GitLab.

For example:

- The npm download cache directory `.npm/` fits caching because npm can re-download packages if the cache is empty.
- The `node_modules/` directory installed from a lockfile can be passed between jobs in the same pipeline via artifacts if jobs share the same runtime, OS, and architecture.
- The `dist/` directory is a build output to be deployed, so it should be saved as an artifact.
- Temporary log files or coverage scratch directories used by a single job do not need to be saved.

Caches are not guaranteed storage for required outputs. GitLab or the runner may miss a cache, or a cache may expire or be purged. The pipeline must still execute properly on a cache miss.

Artifacts are not shared caches across pipelines. Artifacts are tied to the output of a specific job, can be downloaded by dependent jobs, and have an expiration policy. If the deploy job needs the exact binary tested/built in that pipeline, artifacts are the right mechanism.

## 3. Sample Application Scenario

Assume the Node.js repository has the following structure:

~~~text
.
├── package.json
├── package-lock.json
├── src/
├── test/
├── scripts/
│   └── deploy-preview.sh
└── .gitlab-ci.yml
~~~

Scripts in `package.json` provide these commands:

| Command | Responsibility |
| --- | --- |
| `npm run lint` | Check code style/lint rules |
| `npm test` | Run unit tests |
| `npm run build` | Generate output in `dist/` |

Assume `npm ci` installs dependencies strictly according to `package-lock.json` and creates `node_modules/`. The build command produces `dist/`; the deploy command reads `dist/` and deploys to a preview environment. Script names can be adapted to real applications.

All jobs in this example use the same Linux Node.js 22 image to ensure `node_modules` is built and consumed in a compatible environment. If a project includes native modules, maintain consistency in OS, CPU architecture, Node.js version, and system libraries between the dependency-preparing job and artifact-consuming jobs.

## 4. Establishing a Pre-Optimization Baseline

Before optimizing, create a straightforward pipeline. Each job checks out source code and installs dependencies independently. No cache is configured, and `node_modules/` is not passed between jobs.

~~~yaml
stages:
  - verify
  - build
  - deploy

default:
  image: node:22-bookworm

lint:
  stage: verify
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: verify
  script:
    - npm ci
    - npm test

build:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

deploy_preview:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - test -d dist
    - ./scripts/deploy-preview.sh dist/
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: true
    - when: never
~~~

In the baseline, `lint`, `unit_tests`, and `build` each run `npm ci` separately. The two verify jobs can run in parallel, but both download and install the same dependencies. The `build` job reinstalls dependencies after the `verify` stage finishes.

The `dist/` artifact is passed to `deploy_preview` to represent required output for the next step. Deploy is manual and non-blocking; when comparing baseline times against the optimized version, either do not trigger manual deploy or measure deploy times separately in both states.

### Recording the Baseline

Run the pipeline on a fixed commit and the same group of runners. Record execution times for `npm ci`, `lint`, `test`, and `build`, along with total pipeline duration and queue time.

You can time a command using GNU `date` on Linux:

~~~bash
start_ms=$(date +%s%3N)
npm ci
end_ms=$(date +%s%3N)
elapsed_ms=$((end_ms - start_ms))
echo "npm_ci_ms=$elapsed_ms"
~~~

This measures command execution inside the script, excluding time the job spent waiting in the queue before the runner started. If a command fails, the job must still fail; do not ignore exit codes just to log timings.

Record measurements in a table. Run at least five pipelines to smooth out variance from runner load, network, and registry latency:

| Run | npm ci in lint (ms) | npm ci in test (ms) | npm ci in build (ms) | Lint + test (ms) | Build (ms) | Queue time (s) | Pipeline duration (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 |  |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |  |
| 3 |  |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |  |
| Median |  |  |  |  |  |  |  |

Do not enter estimated numbers. Take figures from job logs and GitLab pipeline/job pages. Use the median rather than picking only the fastest run.

## 5. Measuring Time Accurately

To make the comparison meaningful, distinguish between:

- **Queue time:** Time a job waits for a runner before executing.
- **Job duration:** Total time GitLab records for the entire job.
- **Command duration:** Time spent on a specific command such as `npm ci` or `npm run build`.
- **Pipeline duration:** Time from when the pipeline starts until it finishes; this can include queue times and waits between stages.

If command duration decreases while queue time increases, users may not perceive the pipeline as faster. When multiple jobs run in parallel, total pipeline duration is not the sum of all job durations; it depends on the critical path and concurrency.

When comparing:

1. Use the same commit SHA and the same test suite.
2. Keep the image, runner tags, CPU/RAM, and network region unchanged.
3. Keep concurrency and runner load conditions roughly equivalent.
4. Record cold-cache and warm-cache runs separately.
5. Run at least five times per state and calculate the median.
6. Record cache hit/miss counts, artifact sizes, and artifact download times.
7. Do not count a canceled or mid-run failed pipeline as a complete measurement.

To calculate the improvement percentage:

~~~text
improvement_percent =
  (median_before - median_after) / median_before * 100
~~~

Calculate this separately for pipeline duration and key commands. If the pre-optimization median is 0 or data was not collected under matching conditions, do not compute an improvement percentage.

## 6. Choosing What Data to Cache

For npm, the downloaded package cache directory `.npm/` is suitable for reuse. `npm ci` still rebuilds `node_modules` from the lockfile, but it can pull packages from the local cache rather than re-downloading everything from the registry.

`npm ci` deletes any existing `node_modules` before installing from the lockfile. As a result, caching `node_modules/` often yields less benefit than expected when jobs always run `npm ci`. Caching the `.npm/` download directory works better: npm still produces a clean `node_modules` while reusing downloaded tarballs.

Example cache key based on `package-lock.json`:

~~~yaml
cache:
  key:
    prefix: "npm-node22"
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
~~~

Components of this configuration:

- `prefix` isolates caches by ecosystem and Node.js version.
- `files` derives the key from the lockfile contents; when dependencies change, the key changes.
- `paths` defines which directories are saved and restored.
- `pull-push` allows the job to read the cache before running and update the cache after completing successfully.

Do not use a static key for all dependency states. If `package-lock.json` changes without the cache key changing, stale data may be reused unintentionally. A cache does not replace a lockfile; the lockfile remains the source of truth for exact dependencies.

### Cache Policy

| Policy | Behavior | Usage |
| --- | --- | --- |
| `pull-push` | Downloads cache before job and uploads cache after job | Dependency preparation job or designated cache writer |
| `pull` | Downloads cache only | Consumer jobs, preventing multiple jobs from concurrently writing the same cache |
| `push` | Uploads cache only, skips downloading before job | Dedicated job that populates a fresh cache when needed |

If multiple jobs write to the same cache key simultaneously, the job that finishes last can overwrite the cache created by an earlier job. Designate one intentional writer job and set others to `pull` when they actually need that cache.

### Why Not Cache Everything?

Avoid caching by default:

- Secret files, tokens, private keys, or configs containing credentials.
- The entire project workspace.
- Binaries that must be deployed directly from the current pipeline.
- Directories whose contents change constantly without being reflected in the cache key.
- `node_modules/` shared across different OSes, architectures, or runtime versions.

Caches must be recreatable. If the cache is purged, the pipeline must still regenerate dependencies or build outputs accurately.

## 7. Installing Dependencies Once and Passing via Artifacts

In the optimized pipeline, one job installs dependencies. The `lint` and `unit_tests` jobs receive `node_modules/` from that job as an artifact. The `.npm/` cache still speeds up the dependency-preparation job in future pipelines.

Data flow:

~~~mermaid
flowchart TD
    A[prepare_dependencies] -->|node_modules artifact| B[lint]
    A -->|node_modules artifact| C[unit_tests]
    B --> D[build gate]
    C --> D
    A -->|node_modules artifact| E[build]
    D --> E
    E -->|dist artifact| F[deploy_preview]
    G[.npm cache] -.-> A
~~~

The dependency-preparation job has two outputs serving different purposes:

- The `.npm/` cache reduces package downloads across pipelines.
- The `node_modules/` artifact passes installed dependencies to downstream jobs within the same pipeline.

If you only cache `node_modules/`, downstream jobs might hit a cache miss and have to reinstall dependencies. While that may remain functionally correct if scripts reinstall automatically, it creates no explicit handoff contract. Artifacts explicitly represent the exact output downstream jobs require.

On the other hand, a `node_modules/` artifact can be large and expensive to upload/download. For projects with small dependencies or very fast installs, transferring `node_modules` may not pay off. Measure installation, compression, upload, and download times before deciding.

## 8. Post-Optimization Pipeline Configuration

The example below uses:

- An npm package download cache in `prepare_dependencies`.
- A `node_modules/` artifact so `lint`, `unit_tests`, and `build` share installed dependencies.
- A `dist/` artifact so `deploy_preview` receives the exact build output of the pipeline.
- `needs` to specify job dependencies and required artifacts.
- Separate timing files to record step durations.

~~~yaml
stages:
  - prepare
  - verify
  - build
  - deploy

default:
  image: node:22-bookworm

prepare_dependencies:
  stage: prepare
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - mkdir -p metrics
    - start_ms=$(date +%s%3N)
    - npm ci --cache .npm --prefer-offline
    - end_ms=$(date +%s%3N)
    - elapsed_ms=$((end_ms - start_ms))
    - echo "DEPENDENCY_INSTALL_MS=$elapsed_ms" | tee metrics/dependency-install.env
  artifacts:
    paths:
      - node_modules/
      - metrics/dependency-install.env
    expire_in: 2 hours

lint:
  stage: verify
  needs:
    - job: prepare_dependencies
      artifacts: true
  script:
    - start_ms=$(date +%s%3N)
    - npm run lint
    - end_ms=$(date +%s%3N)
    - elapsed_ms=$((end_ms - start_ms))
    - mkdir -p metrics
    - echo "LINT_MS=$elapsed_ms" | tee metrics/lint.env
  artifacts:
    when: always
    paths:
      - metrics/lint.env
    expire_in: 1 week

unit_tests:
  stage: verify
  needs:
    - job: prepare_dependencies
      artifacts: true
  script:
    - start_ms=$(date +%s%3N)
    - npm test
    - end_ms=$(date +%s%3N)
    - elapsed_ms=$((end_ms - start_ms))
    - mkdir -p metrics
    - echo "UNIT_TEST_MS=$elapsed_ms" | tee metrics/unit-test.env
  artifacts:
    when: always
    paths:
      - metrics/unit-test.env
    expire_in: 1 week

build:
  stage: build
  needs:
    - job: prepare_dependencies
      artifacts: true
    - job: lint
      artifacts: false
    - job: unit_tests
      artifacts: false
  script:
    - start_ms=$(date +%s%3N)
    - npm run build
    - end_ms=$(date +%s%3N)
    - elapsed_ms=$((end_ms - start_ms))
    - mkdir -p metrics
    - echo "BUILD_MS=$elapsed_ms" | tee metrics/build.env
  artifacts:
    paths:
      - dist/
      - metrics/build.env
    expire_in: 1 day

deploy_preview:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - test -d dist
    - ./scripts/deploy-preview.sh dist/
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: true
    - when: never
~~~

This is a lab template; lint, test, build, and deploy commands must match your application. GNU `date` with `%s%3N` measures milliseconds on the Debian image. If using a different image, verify `date` supports this format or replace it with an appropriate timing tool.

### Reading the Artifact Flow in This Config

- `prepare_dependencies` saves `node_modules/` as an artifact for two hours.
- `lint` and `unit_tests` declare `needs` on `prepare_dependencies`, so they start as soon as dependencies are ready and receive that artifact.
- `build` waits for `prepare_dependencies`, `lint`, and `unit_tests`. Artifacts are downloaded only from `prepare_dependencies`; `lint` and `unit_tests` act solely as completion gates.
- `deploy_preview` receives artifacts only from `build`, ensuring `dist/` is the exact output produced by the `build` job in this pipeline.

Using `needs` allows jobs to start as soon as declared dependencies finish without waiting for every job in the previous stage. This helps in large DAGs, provided all required merge gates are declared. In this example, `build` requires both `lint` and `unit_tests`, so both are listed in `needs`.

## 9. Understanding Cache Misses and Artifact Expiration

The pipeline must handle these scenarios gracefully:

**Cache miss:** The runner cannot find the cache key, the cache backend is unavailable, or the cache expired. `prepare_dependencies` still runs `npm ci` and creates the `node_modules/` artifact. Results remain accurate, just slower.

**Lockfile change:** The cache key changes when `package-lock.json` changes. `npm ci` installs dependencies matching the new lockfile and populates the cache under the new key.

**Artifact expiration:** Downstream jobs in the same pipeline normally download artifacts produced via `needs`. If an artifact is deleted or expires before a dependent job runs, the consumer job cannot retrieve its inputs. Set `expire_in` long enough to cover pipeline duration, manual approvals, and expected deploy windows.

**Different runners:** Caches must be shared via an appropriate backend when jobs run across multiple runners. A local cache on one machine does not guarantee a subsequent job on another machine will find it. GitLab-managed pipeline artifacts ensure jobs fetch the exact outputs regardless of which runner executes them.

**Canceled jobs:** The cache may not be updated if the writer job does not complete successfully. Never design a pipeline assuming a cache is always written.

## 10. Securing Caches and Artifacts

Caches may be written by untrusted pipelines. If a trusted release job restores a cache populated by a merge request from a fork, cache contents could be poisoned and affect builds or executed tooling.

Safeguards:

- Never put secrets into caches or artifacts.
- Do not share writable cache keys between untrusted pipelines and release pipelines without a trust boundary.
- Keep protected/non-protected cache separation enabled per GitLab settings; do not disable separation without assessing risk.
- Designate which job writes the cache; consumers should use `policy: pull` if they require the cache.
- Limit artifact and cache retention times; purge sensitive data immediately if accidentally included.
- Use protected runners, protected refs, and protected environments for deploy jobs.
- Do not treat artifacts as long-term secret storage; artifacts can be downloaded by anyone with pipeline access.

If cache poisoning is suspected, change the cache key/prefix to establish a new namespace, clear old caches with admin privileges, and inspect which pipelines restored the affected data.

## 11. When Is a `node_modules` Artifact Not Appropriate?

Passing `node_modules/` via artifacts is convenient when jobs share a compatible environment. However, it is not optimal for every repository:

- Native addons may depend on OS, CPU architecture, libc, or Node.js version.
- `node_modules/` can contain large files, increasing compression and artifact transfer times.
- Some packages run postinstall steps tied to the consuming job's environment.
- Artifacts are subject to GitLab size limits or retention policies.
- Runners may have fast network access to the package registry while artifact transfer is slower than reinstalling.

Alternatives:

1. Have each job run `npm ci` while using the `.npm/` cache to reduce registry downloads.
2. Use a build image pre-packaged with stable dependencies if dependencies change infrequently and image updates are controlled.
3. Split the pipeline by package so only dependencies of affected workspaces are installed.
4. Cache dependencies per lockfile and runtime while still letting jobs reinstall when recreating the environment.

Measure the total cost of the solution, not just `npm ci` time. Large artifacts can shift bottlenecks from the package registry to GitLab artifact storage and network bandwidth.

## 12. Calculating Optimization Effectiveness

After applying the new pipeline, run at least five equivalent runs and record the results:

| Run | Cache State | Prepare dependency (ms) | Lint (ms) | Unit test (ms) | Build (ms) | Artifacts downloaded (MB) | Queue time (s) | Pipeline duration (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Cold |  |  |  |  |  |  |  |
| 2 | Warm |  |  |  |  |  |  |  |
| 3 | Warm |  |  |  |  |  |  |  |
| 4 | Warm |  |  |  |  |  |  |  |
| 5 | Warm |  |  |  |  |  |  |  |
| Median warm | Warm |  |  |  |  |  |  |  |

Do not mix the cold run with warm runs when calculating the warm median. Report separately:

- Baseline median pipeline duration.
- Optimized cold median pipeline duration.
- Optimized warm median pipeline duration.
- Median queue time.
- Median command durations for `npm ci`, `lint`, `test`, and `build`.
- Sizes of the `node_modules` and `dist` artifacts.
- Cache hit/miss status or restore/upload details from job logs.

A pipeline may show clear gains on warm runs without improving cold runs. That is not necessarily a problem if workloads typically execute consecutive pipelines; however, state the impact on the first pipeline after cache expiration or lockfile updates.

You can log directory sizes to help explain transfer overhead:

~~~bash
du -sh node_modules dist .npm 2>/dev/null || true
~~~

This command is only for diagnostics inside a Linux job; if a directory does not exist yet, output may report it missing. Do not substitute uncompressed directory size for the compressed artifact size uploaded to GitLab; cross-check upload/download stats in the job log.

## 13. Example Result Interpretation

Suppose after measuring, a team observes:

- Baseline installs dependencies three times across three jobs.
- The new pipeline installs dependencies once and passes `node_modules` via artifact.
- The `.npm/` cache makes subsequent dependency installs faster.
- Artifact upload/download time increases due to a large `node_modules`.

Conclusions should evaluate total duration:

| Component | Baseline | After Optimization | Interpretation |
| --- | --- | --- | --- |
| Number of `npm ci` runs | 3 | 1 | Eliminated redundant installation work |
| Dependency cache | No | Yes | Can reduce registry downloads on subsequent runs |
| `node_modules` transfer | No | Yes | Introduces artifact upload/download overhead |
| Build output | `dist/` artifact | `dist/` artifact | Deploy job receives exact build result |
| Pipeline duration | Measured | Measured | Compare medians under identical conditions |

This illustrates how to interpret results rather than actual numbers for a specific repository. Do not conclude a pipeline is faster solely because the count of `npm ci` runs dropped. If transferring the `node_modules` artifact takes too long, caching `.npm/` and letting each job run `npm ci` independently may be faster overall.

## 14. Critical Path Analysis

Pipeline duration is typically governed by the longest path in the DAG. In the baseline:

~~~text
Stage verify:
  lint:       npm ci + lint
  unit_tests: npm ci + test
  (both jobs run in parallel)

Stage build:
  build:      npm ci + build
~~~

In the optimized pipeline:

~~~text
prepare:
  prepare_dependencies: npm ci (once)

verify:
  lint:       receive node_modules + lint
  unit_tests: receive node_modules + test
  (both jobs run in parallel)

build:
  build:      receive node_modules + wait for lint and test + build

deploy:
  deploy_preview: receive dist artifact
~~~

If `prepare_dependencies` takes 40 seconds, `lint` takes 10 seconds, `unit_tests` takes 25 seconds, and `build` takes 15 seconds, the critical path is approximately 40 + max(10, 25) + 15 = 80 seconds, excluding queue time and artifact transfers. This is an illustrative calculation; replace it with measured data and account for artifact download time in consuming jobs.

If `build` depended only on `prepare_dependencies` without listing `lint` and `unit_tests` in `needs`, `build` could run sooner but would bypass the merge gate. Never trade correctness to shorten the critical path.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Job still downloads dependencies despite cache config | Cache miss, mismatched key, unshared runner cache, or wrong path | Check key, paths, backend, and cache restore logs |
| Stale cache used after dependency changes | Key does not track lockfile or prefix lacks runtime version | Use `cache:key:files` on lockfile and runtime prefix |
| Test job cannot find `node_modules` | Missing `needs` artifact or wrong artifact path | Check `artifacts:paths` and `needs:artifacts` |
| Deploy missing `dist/` | Build did not save artifact or deploy did not pull from build | Save `dist/` in artifacts and declare `needs` on build |
| Artifact too large, slow transfers | Too many files included in artifacts | Save only directories/files needed downstream; consider reinstalling dependencies |
| Pipeline breaks when cache is cleared | Cache treated as mandatory data | Design jobs to regenerate data on cache miss |
| Two jobs overwrite each other's cache | Multiple writers share the same key | Designate one writer; set consumers to `policy: pull` |
| `node_modules` fails on another runner | Different OS, architecture, or runtime | Standardize image/runtime or switch to per-job installs |
| Build/deploy uses outdated binary | Cache used for release outputs | Use artifacts tied to the current pipeline's build job |
| Artifact expires before manual deploy | `expire_in` shorter than approval wait time | Increase `expire_in` or adjust when artifacts are created |
| Cache contains credentials | Accidentally cached config directories or secret files | Revoke/rotate credentials, purge cache, and exclude files from paths |
| Job duration drops but pipeline is no faster | Queue time, artifact transfer, or another job became the critical path | Analyze each component and the DAG, not just command duration |

## 16. Hands-On Exercise

Work on a test branch so you can safely compare and modify pipelines.

### Step 1: Create the Baseline

1. Verify `package-lock.json` is committed.
2. Add the baseline pipeline from Section 4.
3. Run the pipeline on a fixed commit.
4. Measure `npm ci`, `lint`, `test`, `build`, queue, and pipeline durations.
5. Repeat at least five times and calculate the median.

### Step 2: Separate Cache and Artifacts

1. Add the `.npm/` cache keyed on `package-lock.json` with a Node.js prefix.
2. Create `prepare_dependencies` to run `npm ci` once.
3. Save `node_modules/` as an artifact with an appropriate `expire_in`.
4. Configure `lint` and `unit_tests` to receive the artifact from `prepare_dependencies`.
5. Keep `dist/` as an artifact of the `build` job.
6. Configure `deploy_preview` to receive artifacts only from `build`.

### Step 3: Verify Correctness

1. Run the pipeline with a warm cache.
2. Modify `package-lock.json` on the test branch to trigger a new cache key.
3. Re-run and verify a cache miss does not fail the pipeline.
4. Verify `lint`, `unit_tests`, and `build` receive the same dependency artifact.
5. Verify `deploy_preview` receives the exact `dist/` from `build`.
6. Confirm `build` does not run if `lint` or `unit_tests` fails.
7. Verify artifact retention is long enough for your review/deploy workflow.

### Step 4: Measure Post-Optimization

1. Run at least five equivalent pipelines.
2. Record the cold run separately from warm runs.
3. Measure command durations, queue times, artifact transfers, and pipeline durations.
4. Calculate medians and improvement percentages.
5. Explain where savings came from and any new overhead introduced.

### Step 5: Test Failure Scenarios

- Purge the cache or change the key to simulate a cache miss.
- Trigger the deploy job after artifact expiration in a test environment to understand the failure mode.
- Temporarily fail a test and confirm build/deploy are blocked.
- Run across different runners to verify artifacts download properly without relying on local workspaces.
- Inspect caches and artifacts to verify no secret files are included.

## 17. Completion Criteria

| Criterion | Required Evidence |
| --- | --- |
| Baseline works | Pipeline runs lint, test, and build successfully |
| Baseline measured | At least five runs and median calculated |
| Cache properly separated | Cache holds only recreatable dependency data |
| Appropriate cache key | Key changes when lockfile or runtime prefix changes |
| Dependencies handed off | lint/test/build receive `node_modules` artifact from prepare job |
| Build output handed off | deploy receives `dist` artifact from build job |
| Accurate merge gate | Build/deploy do not bypass failed lint/test |
| Safe on cache miss | Pipeline still regenerates dependencies and succeeds |
| Fair comparison | Same commit, runner, image, and load conditions |
| Meaningful report | Includes before/after medians, cold/warm runs, queue time, and artifact sizes |
| Security | No secrets in cache/artifacts and deploy permissions restricted |

## 18. Self-Assessment Questions

**Question 1: Why is `.npm/` suitable as a cache while `dist/` should be an artifact?**

Answer: `.npm/` is package download data that can be re-fetched if the cache is lost. `dist/` is a specific build output that `deploy` must receive directly from the current pipeline's `build` job, so it must be stored and passed as an artifact.

**Question 2: If the cache key is simply `npm`, what can happen when `package-lock.json` changes?**

Answer: Different dependency states share the same key. That makes caching unpredictable and can cause conflicts between jobs. A lockfile-based key isolates caches by dependency set.

**Question 3: Why must a cache miss never fail a pipeline?**

Answer: Caching is a performance optimization, and caches may be evicted or absent on the current runner. Jobs must be able to regenerate dependencies from the registry using the lockfile.

**Question 4: Why does `build` need `needs` on `lint` and `unit_tests`?**

Answer: To guarantee `build` runs only after required merge gates succeed. If `build` only depended on the prepare job, it could run before tests finish and produce outputs even when tests fail.

**Question 5: Why measure queue time separately from command duration?**

Answer: Queue time reflects runner availability; command duration reflects work inside the job. If queueing is the bottleneck, optimizing `npm ci` will not reduce the wait before jobs start.

**Question 6: When should `node_modules/` NOT be transferred via artifacts?**

Answer: When the artifact is too large and transfer takes longer than reinstalling dependencies, or when jobs run on different OSes/architectures/runtimes where native modules are incompatible. In those cases, cache package downloads and let each job install dependencies.

## Conclusion

Caches and artifacts play distinct roles in GitLab CI/CD pipelines. Caches reduce recreatable work across runs; artifacts preserve specific outputs for downstream jobs. By measuring a baseline, keying caches on lockfiles, installing dependencies once, passing dependencies and build outputs via artifacts, and re-measuring under identical conditions, teams can prove which optimizations truly help. A solid result reduces feedback time while preserving merge gates, succeeding on cache misses, and avoiding sensitive data leaks.
