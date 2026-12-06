# Optimizing the DAG Before Scaling Runner Compute Resources

A slow pipeline does not necessarily mean runners lack CPU or RAM. Many pipelines lose time because jobs have to wait for an entire stage to finish even though they only depend on one specific job. In such cases, adding more runners or choosing larger machines can increase costs without eliminating the wait time caused by pipeline structure.

GitLab CI/CD supports the **Directed Acyclic Graph (DAG)** model via the `needs` keyword. A DAG allows a job to start immediately after its direct prerequisites finish, even while other jobs in the previous stage are still running. When designed properly, the pipeline reduces wait time, shortens the critical path, and utilizes runners more efficiently.

This lesson belongs to the **Performance and Cost** chapter of the **Hands-on GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. Learners will analyze stage barriers, identify the critical path, turn true dependencies into a DAG with `needs`, control artifact transfers, handle optional jobs with `needs:optional`, organize fan-out/fan-in patterns, and measure effectiveness before adding runner resources.

## 1. Why Can Stages Create Unnecessary Wait Time?

In a basic pipeline, GitLab runs jobs in the same stage in parallel if runners are available. The next stage starts only after all jobs in preceding stages succeed.

For example, a repository has both a frontend and a backend application:

```yaml
stages:
  - build
  - test
  - deploy

build_frontend:
  stage: build
  script:
    - ./ci/build-frontend.sh

build_backend:
  stage: build
  script:
    - ./ci/build-backend.sh

test_frontend:
  stage: test
  script:
    - ./ci/test-frontend.sh

test_backend:
  stage: test
  script:
    - ./ci/test-backend.sh

deploy_frontend:
  stage: deploy
  script:
    - ./ci/deploy-frontend.sh

deploy_backend:
  stage: deploy
  script:
    - ./ci/deploy-backend.sh
```

Even though the frontend only needs the frontend build and frontend tests, the frontend deploy job must wait for the entire test stage to complete. If backend tests take a long time, the frontend must wait despite having no dependency on the backend results.

```mermaid
flowchart TD
    subgraph B["Stage build"]
      BF[Build frontend]
      BB[Build backend]
    end
    subgraph T["Stage test"]
      TF[Test frontend]
      TB[Test backend]
    end
    subgraph D["Stage deploy"]
      DF[Deploy frontend]
      DB[Deploy backend]
    end
    BF --> TF
    BB --> TB
    TF --> DF
    TB --> DB
    TB -. stage barrier .-> DF
    TF -. stage barrier .-> DB
```

Two otherwise independent streams of work are coupled by stage barriers. As a result, the pipeline can have periods where runners are already idle on one branch while the next job is still not allowed to start.

## 2. DAGs and the Critical Path

A DAG is a directed graph with no cycles. In a pipeline, each node represents a job; each edge indicates that one job needs the output or status of another job before starting.

Instead of requiring every job in stage A to finish before stage B starts, a DAG declares only actual dependencies. A job can run as soon as all of its dependencies are complete.

The **critical path** is the dependency path with the longest total duration in the graph. When runners are always available and there is no queue wait, pipeline completion time is governed by this critical path.

It can be estimated as:

\[
T_{\text{pipeline}} \approx \max_{p \in \text{paths}} \sum_{j \in p} T_j
\]

In reality, duration is also affected by queues, runner load, source cloning, image pulling, artifact transfers, and external services. Therefore, the formula is a model for understanding dependencies, not an exact time guarantee.

### Duration Calculation Example

Suppose a pipeline has jobs with the following average durations:

| Job | Duration |
|---|---:|
| Lint | 2 minutes |
| Security scan | 9 minutes |
| Build frontend | 6 minutes |
| Build backend | 18 minutes |
| Test frontend | 8 minutes |
| Test backend | 4 minutes |
| Package release | 2 minutes |
| Deploy | 3 minutes |

If organized by stages where every job in a stage must finish before the next stage:

| Stage | Longest job in stage | Stage duration |
|---|---|---:|
| Verify | Security scan (9), lint (2) | 9 minutes |
| Build | Backend build (18), frontend build (6) | 18 minutes |
| Test | Frontend test (8), backend test (4) | 8 minutes |
| Package | Package release | 2 minutes |
| Deploy | Deploy | 3 minutes |
| **Total** | | **40 minutes** |

You can organize a DAG so that lint gates the two build jobs, security scan runs in parallel, and package waits only for the results it genuinely needs:

- Once lint finishes, both build jobs start.
- Once frontend build finishes, frontend test starts.
- Once backend build finishes, backend test starts.
- Security scan runs independently alongside build/test.
- Package waits for both test jobs and security scan.
- Deploy waits for package.

The longest path is:

\[
2 + 18 + 4 + 2 + 3 = 29 \text{ minutes}
\]

The security scan path is only:

\[
9 + 2 + 3 = 14 \text{ minutes}
\]

The frontend path is:

\[
2 + 6 + 8 + 2 + 3 = 21 \text{ minutes}
\]

Provided there are enough runners and no queue delays, the DAG can finish in around 29 minutes instead of 40 minutes. The gain comes from overlapping independent work and removing unnecessary stage wait times.

```mermaid
flowchart TD
    L[Lint<br/>2 minutes] --> BF[Build frontend<br/>6 minutes]
    L --> BB[Build backend<br/>18 minutes]
    BF --> TF[Test frontend<br/>8 minutes]
    BB --> TB[Test backend<br/>4 minutes]
    S[Security scan<br/>9 minutes] --> P[Package release<br/>2 minutes]
    TF --> P
    TB --> P
    P --> D[Deploy<br/>3 minutes]
```

A DAG does not make individual jobs run faster. It reduces pipeline duration by letting independent branches progress concurrently and allowing downstream jobs to start earlier.

## 3. Using `needs` to Declare Direct Dependencies

The `needs` keyword tells GitLab which jobs a job must wait for. Once all declared dependencies succeed, the job can start even if other jobs in the preceding stage are not done yet.

Example:

```yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

test_app:
  stage: test
  needs:
    - build_app
  script:
    - ./ci/test.sh dist/

deploy_app:
  stage: deploy
  needs:
    - test_app
  script:
    - ./ci/deploy.sh dist/
```

In this example, test depends only on build; deploy depends only on test. GitLab can run test right after build without waiting for other build jobs in the same pipeline to finish.

A job that does not declare `needs` still follows normal stage ordering. You can mix stage-barrier jobs and DAG jobs in the same pipeline, though it is best to keep the model consistent so readers can easily understand it.

### `needs: []` to Start Immediately

When a job does not need the output of any other job, you can declare `needs: []`. The job starts as soon as the pipeline is created without waiting for earlier stages.

Example:

```yaml
stages:
  - verify
  - build
  - test

lint_yaml:
  stage: verify
  needs: []
  script:
    - ./ci/lint-yaml.sh

dependency_audit:
  stage: verify
  needs: []
  script:
    - ./ci/audit-dependencies.sh

build_app:
  stage: build
  needs:
    - lint_yaml
  script:
    - ./ci/build.sh
```

`lint_yaml` and `dependency_audit` can start immediately. `build_app` waits only for `lint_yaml` because that is its declared prerequisite.

Only use `needs: []` when a job is truly independent of earlier results. Do not use it to bypass a mandatory check or let a deploy job start before artifacts and tests are ready.

## 4. Incrementally Migrating a Pipeline to a DAG

You do not have to convert the entire pipeline to a DAG all at once. You can pick a branch that waits too long, identify its direct dependencies, and refactor incrementally.

The example below illustrates a frontend/backend pipeline with security scan running in parallel:

```yaml
stages:
  - verify
  - build
  - test
  - package
  - deploy

lint:
  stage: verify
  image: alpine:3.21
  script:
    - ./ci/lint.sh

security_scan:
  stage: verify
  image: alpine:3.21
  needs: []
  script:
    - ./ci/security-scan.sh
  artifacts:
    when: always
    paths:
      - reports/security-summary.json
    expire_in: 1 week

build_frontend:
  stage: build
  image: node:22-alpine
  needs:
    - lint
  script:
    - ./ci/build-frontend.sh
  artifacts:
    paths:
      - frontend/dist/
    expire_in: 1 day

build_backend:
  stage: build
  image: golang:1.24-alpine
  needs:
    - lint
  script:
    - ./ci/build-backend.sh
  artifacts:
    paths:
      - backend/dist/
    expire_in: 1 day

test_frontend:
  stage: test
  image: node:22-alpine
  needs:
    - build_frontend
  script:
    - ./ci/test-frontend.sh frontend/dist/

test_backend:
  stage: test
  image: golang:1.24-alpine
  needs:
    - build_backend
  script:
    - ./ci/test-backend.sh backend/dist/

package_release:
  stage: package
  image: alpine:3.21
  needs:
    - job: build_frontend
      artifacts: true
    - job: build_backend
      artifacts: true
    - job: test_frontend
      artifacts: false
    - job: test_backend
      artifacts: false
    - job: security_scan
      artifacts: false
  script:
    - mkdir -p release
    - tar -czf release/application.tar.gz frontend/dist backend/dist
  artifacts:
    paths:
      - release/application.tar.gz
    expire_in: 1 week

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - package_release
  script:
    - ./ci/deploy.sh release/application.tar.gz
  environment:
    name: production
```

How to read the graph:

1. Lint and security scan start independently.
2. Both build jobs wait for lint, then run in parallel.
3. Each test job waits only for its corresponding component's artifacts.
4. Package waits for both test jobs and security scan to succeed.
5. Package downloads artifacts directly from the two build jobs.
6. Deploy waits only for package.

In this configuration, security scan does not block when build or test can start, yet remains a mandatory condition before packaging. This is how to overlap independent checks while keeping a control gate before creating a release.

Script names and artifact paths in the example are illustrative conventions. Real repositories must ensure scripts generate the exact directories that downstream jobs use.

## 5. Controlling Artifacts When Using `needs`

When a job uses `needs`, GitLab downloads artifacts only from the jobs listed in `needs`. By default, artifacts from each dependency are downloaded, equivalent to `artifacts: true`.

There are two cases:

- Job needs output files from a dependency: use `artifacts: true` or omit this attribute since the default is true.
- Job only needs to know the dependency succeeded: use `artifacts: false` to avoid unnecessary file downloads.

Example:

```yaml
package:
  stage: package
  needs:
    - job: build_frontend
      artifacts: true
    - job: build_backend
      artifacts: true
    - job: test_frontend
      artifacts: false
    - job: test_backend
      artifacts: false
  script:
    - ./ci/package.sh
```

Package receives output from both build jobs and only waits for the status of both test jobs. Test artifacts are not downloaded if package does not need them.

A common point of confusion: artifacts that a test job downloads from build are not automatically forwarded to the package job. If package needs the build files, declare the build jobs directly in package's `needs`.

Do not combine `needs` with the `dependencies` keyword in the same job. Use `needs:artifacts` to specify which artifacts to download in a DAG model.

In this lesson, `needs` is used to declare dependencies between jobs within the same pipeline. `needs:project` is used to download artifacts from another project's pipeline; `needs:pipeline` is used to reflect upstream pipeline status. These two forms do not replace `needs:job` when building an internal DAG.

### Distinguishing Cache from Artifacts

| Mechanism | Purpose | Examples |
|---|---|---|
| Cache | Reuse regenerable data across runs | Package manager cache, downloaded dependencies |
| Artifact | Pass deterministic outputs from one job to another or store reports | Binaries, bundles, test reports, packages |

Cache should not be used as a transfer channel for mandatory build outputs between two jobs. Cache can be missing or overwritten; artifacts explicitly identify the source job and the outputs required by downstream jobs.

A DAG can reduce wait time, but if every job downloads large artifacts unnecessarily, file transfer time can become a new bottleneck. Pass only the outputs that downstream jobs truly need, narrow artifact paths, and set appropriate expiration times.

## 6. Optional Jobs and `needs:optional`

When a job is created conditionally with `rules`, another job might reference it in `needs`. If the referenced job does not exist in the pipeline, GitLab may fail pipeline creation with an error:

```text
'deploy' job needs 'security_scan' job, but 'security_scan' does not exist in the pipeline.
```

If the dependency is truly optional, use `optional: true`:

```yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

test_app:
  stage: test
  needs:
    - build_app
  script:
    - ./ci/test.sh dist/

security_scan:
  stage: verify
  rules:
    - if: '$RUN_SECURITY_SCAN == "true"'
  script:
    - ./ci/security-scan.sh

package:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: test_app
      artifacts: false
    - job: security_scan
      optional: true
      artifacts: false
  script:
    - ./ci/package.sh
```

When `RUN_SECURITY_SCAN` is true, package waits for security scan to finish. When the variable is not enabled and the job is not created, the optional dependency is skipped.

If all dependencies of a job are optional and none appear in the pipeline, that job can start immediately when the pipeline is created. Keep at least one mandatory dependency if the job must wait for an important prerequisite.

Do not set `optional: true` for a mandatory check such as primary tests or an approval gate. If that job does not appear due to misconfiguration, the pipeline could still continue without the intended control check.

Another option is adjusting `rules` so the prerequisite job and the downstream job are always created together. This works well when both jobs share the same run condition.

## 7. Fan-out, Fan-in, and Parallel Jobs

DAGs commonly feature two structural patterns:

- **Fan-out:** one input job fans out into multiple independent jobs.
- **Fan-in:** multiple branches converge into one aggregation job.

Example of building a shared library and running tests across multiple platforms:

```yaml
build_sdk:
  stage: build
  script:
    - ./ci/build-sdk.sh
  artifacts:
    paths:
      - dist/sdk/
    expire_in: 1 day

test_sdk_linux:
  stage: test
  needs:
    - build_sdk
  tags:
    - linux
  script:
    - ./ci/test-sdk.sh linux dist/sdk/

test_sdk_windows:
  stage: test
  needs:
    - build_sdk
  tags:
    - windows
  script:
    - ./ci/test-sdk.sh windows dist/sdk/

test_sdk_macos:
  stage: test
  needs:
    - build_sdk
  tags:
    - macos
  script:
    - ./ci/test-sdk.sh macos dist/sdk/

publish_sdk:
  stage: deploy
  needs:
    - test_sdk_linux
    - test_sdk_windows
    - test_sdk_macos
  script:
    - ./ci/publish-sdk.sh
```

After build finishes, the three test jobs run independently. Publish waits for all three branches to succeed.

If a single test suite is too large, you can split it into multiple shards using `parallel`:

```yaml
test_suite:
  stage: test
  needs:
    - build_app
  parallel: 4
  script:
    - ./ci/test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
```

The test script must partition the test set based on `CI_NODE_INDEX` and `CI_NODE_TOTAL` so shards do not redundantly run the entire suite. If each shard produces artifacts with the same name, use index-specific paths to prevent overwriting when artifacts are downloaded together.

You can use `parallel:matrix` to test multiple runtimes or configurations. However, each matrix combination adds another job; keep only combinations that provide real testing value.

## 8. Avoid Turning a DAG into Too Many Jobs or Too Many Edges

A DAG does not mean every job should have a huge list of `needs`. Overly complex graphs are hard to understand and costly to maintain.

Common design mistakes:

- **All-to-all dependencies:** every downstream job depends on all upstream jobs even without needing their outputs. This recreates a stage barrier in DAG form.
- **Missing dependencies:** a package/deploy job starts before a mandatory check finishes.
- **Non-existent dependencies:** a job controlled by `rules` is not created, yet a downstream job declares a mandatory `needs` on it.
- **Excessive artifact transfers:** downstream downloads all files from a dependency even when it only needs its status.
- **Too many tiny shards:** runner startup, checkout, and image pull overhead exceed actual test execution time.
- **Ignoring runner capacity:** the DAG makes many jobs ready at once, but runners lack concurrency; jobs go pending and total duration does not drop.
- **Improperly converged branches:** a release job fails to wait for all required tests, scans, or packages.
- **Using cache as artifacts:** downstream receives stale or non-deterministic data when cache is updated concurrently.

Declare edges based on actual data dependencies and quality conditions. If two jobs share no inputs/outputs and have no ordering requirement, they can usually run independently.

## 9. Does a DAG Reduce Runner Costs?

A DAG usually reduces pipeline completion time, but it does not automatically reduce total billed runner time.

Distinguish three metrics:

| Metric | Meaning |
|---|---|
| Pipeline wall-clock duration | Time from when the pipeline starts until it finishes |
| Runner execution time | Total time runners spend executing jobs |
| Queue time | Time jobs spend waiting for a runner or a resource before starting |

For example, a stage-based pipeline runs in 40 minutes with four jobs running sequentially. A DAG might finish in 29 minutes by running multiple branches concurrently. Total runner time may remain almost unchanged—or even increase if additional clones, image pulls, or artifact downloads occur.

A DAG reduces cost when it eliminates redundant work, reduces runner idle waiting, or lets runners autoscale down sooner. If concurrent job counts spike sharply, compute minute costs can rise even though feedback is faster.

Therefore, measure all of the following together:

- Pipeline completion time.
- Total runner execution time.
- Queue time by job and by runner tag.
- Number of concurrent jobs and runner idle time.
- CPU, memory, disk I/O, and network on runners.
- Size of artifacts, caches, and container images downloaded.

If jobs wait a long time for a runner, the bottleneck may be runner capacity. If jobs are ready but waiting on an unrelated stage, the bottleneck is in the DAG. If time is spent mainly on cloning, image pulling, or downloading dependencies, optimize data and environment setup before adding CPU/RAM.

## 10. Measuring and Finding the Critical Path in GitLab

Before editing the pipeline, record a baseline across several representative runs. A single unusually fast or slow run is not enough to draw conclusions.

### Analysis Steps

1. Open recent pipelines and record the duration of each job.
2. Identify jobs that start late even after their direct dependencies finished.
3. Open **Full pipeline graph** and enable **Job dependencies** to view `needs` edges.
4. Identify the longest dependency path and which jobs lie on the critical path.
5. Compare wait time against script execution time.
6. Check runner tags, concurrency, pending states, and machine resources.
7. Check time spent pulling source, container images, caches, and artifacts.
8. Change one group of dependencies, then re-measure using the same pipeline type.

GitLab Pipeline Insights and duration charts help track total duration and job failure rates. Runner administrators can add Prometheus Node Exporter or Kubernetes metrics to observe CPU, memory, disk I/O, and runner process resources.

### Quick Diagnostic Table

| Symptom | Possible bottleneck | Remediation |
|---|---|---|
| Job in a later stage waits on an unrelated job | Stage barrier | Declare `needs` for direct prerequisites |
| Job's dependencies are done, yet it has not started | Runner queue or concurrency | Check runner tags, capacity, and autoscaling |
| Job runs fast, but clone takes a long time | Repository checkout | Review Git strategy, depth, submodules, and network |
| Every job spends significant time pulling images | Large container image or slow registry | Use slim images, a registry close to runners, or prebuilt tool images |
| Downstream downloads huge artifacts | Redundant artifact transfer | Use `artifacts: false` for status-only dependencies; narrow paths |
| Late-stage tests fail frequently | Fail-fast placed too late | Move fast checks earlier and run independent jobs in parallel |
| Consistently high CPU, slow job execution | Insufficient compute or unoptimized job | Profile scripts first, then consider larger runners |
| Memory pressure or job OOM | Insufficient RAM or memory leak | Check container limits, profile, and partition workload appropriately |
| High disk I/O when extracting caches/artifacts | Storage bottleneck | Remove unneeded files, optimize caches/artifacts, and eliminate repeated extractions |

GitLab also recommends reviewing repository size, total stages/jobs, dependency relationships, build dependencies, container images, and network latency when analyzing pipelines. Do not look only at job durations; inspect the dependency graph to find wait intervals along the critical path.

## 11. Workflow for Optimizing the DAG Before Scaling Runners

You can apply the following workflow to a slow pipeline:

**Step 1 — Define a goal.**

Choose a measurable target, such as reducing p50 pipeline duration from 40 to under 30 minutes without increasing runner minutes by more than 10%.

**Step 2 — Collect a baseline.**

Gather pipeline duration, job durations, queue time, runner execution time, and concurrent job counts across multiple runs.

**Step 3 — Map actual dependencies.**

For each job, note its required inputs, generated outputs, and mandatory prerequisites. Drop edges that exist solely because a job is in an earlier stage.

**Step 4 — Find the critical path.**

Sum durations along dependency paths. Prioritize optimizing jobs or edges on the critical path; optimizing a job off the critical path may not make the pipeline finish any sooner.

**Step 5 — Refactor branch by branch with `needs`.**

Use `needs` for direct prerequisites, `needs: []` for independent jobs, and `needs:optional` for truly conditional dependencies.

**Step 6 — Control artifacts.**

Download only needed artifacts. Use artifacts for job outputs and cache for regenerable dependencies.

**Step 7 — Check runner capacity.**

After the DAG allows more jobs to run concurrently, check queue times and runner resources. If queue times spike, cap concurrency or adjust shard counts before scaling machines.

**Step 8 — Compare results.**

Compare p50/p90 pipeline duration, total runner minutes, queue time, artifact bytes, and failure rate. Keep changes if they hit the target without unexpected cost increases.

## 12. Hands-on Exercise: Converting a Stage-based Pipeline to a DAG

Perform this on a test project or a separate branch.

**Step 1 — Create a basic stage-based pipeline.**

Create jobs for lint, security scan, frontend/backend build, frontend/backend test, package, and deploy. Place them in stages: verify, build, test, package, and deploy.

**Step 2 — Measure the baseline.**

Run the pipeline several times. Record each job's duration, total time, queue time, and runner minutes. Identify the longest job.

**Step 3 — Draw the dependency graph.**

Record the edges that are actually required:

- Build frontend needs lint.
- Build backend needs lint.
- Test frontend needs build frontend.
- Test backend needs build backend.
- Package needs both tests and security scan.
- Deploy needs package.

**Step 4 — Switch to `needs`.**

Declare direct dependencies for each job. Use `needs: []` for security scan if the scan can run independently on source code. Keep security scan as a mandatory dependency of package.

**Step 5 — Control artifacts.**

Have frontend/backend builds output artifacts. Tests download artifacts from their corresponding build. Package downloads build artifacts directly and only waits on test/scan status via `artifacts: false`.

**Step 6 — Try an optional job.**

Create an additional scan controlled by `rules`. Test both cases: when the job is created and when it is not. Use `needs:optional` if downstream can genuinely proceed when the additional scan is absent.

**Step 7 — Inspect the Full pipeline graph.**

Enable Job dependencies and verify that edges reflect true dependencies. Check whether frontend tests can start while backend build is still running.

**Step 8 — Re-measure.**

Compare pipeline completion time, total runner time, queue time, concurrent jobs, and artifact size against the baseline.

**Step 9 — Test concurrency limits.**

Reduce shard count or adjust runner concurrency in the test environment. Observe when the DAG becomes queue-time bound and determine the right level of parallelism.

**Step 10 — Write recommendations.**

Clearly document improvements from removing stage barriers, remaining duration governed by the critical path, and areas requiring runner or script optimization.

Upon completion, learners should be able to explain:

1. Why do stage-based pipelines create wait time between independent jobs?
2. How does a DAG differ from stage barriers in determining when a job starts?
3. How does the critical path affect total pipeline duration?
4. When should you use `needs: []`?
5. When is `needs:optional` needed?
6. Why must artifacts from build jobs be declared directly on package if package needs those files?
7. Why can `artifacts: false` reduce download time and transferred data volume?
8. Does a DAG always reduce runner minutes?
9. When does queue time indicate a need to increase runner capacity?
10. Why should you optimize the critical path before upgrading CPU/RAM?

## 13. Design Principles

Declare dependencies based on actual data and conditions. Keep independent jobs running in parallel, allow downstream jobs to start as soon as their direct prerequisites complete, and keep mandatory checks as gates before packaging/deploying. Use `needs:optional` only for genuinely optional jobs; pass artifacts selectively and never use cache as a channel for mandatory outputs.

Monitor critical path, queue time, and runner utilization after each change. If time is spent at stage barriers, refactor the DAG. If time is spent inside scripts, profile and optimize the work. If jobs sit pending due to runner shortages, adjust concurrency or capacity after removing redundant dependencies.

## 14. Conclusion

DAG optimization lets GitLab schedule jobs based on direct prerequisites instead of forcing the entire preceding stage to finish. The `needs` keyword enables independent branches to progress in parallel, downstream jobs to start early, and the critical path to shrink. `needs: []` is for independent jobs; `needs:optional` handles dependencies that may not be present; `artifacts: false` avoids downloading unnecessary outputs.

A DAG improves feedback time but does not automatically reduce total runner minutes. Measure wall-clock duration, queue time, runner execution time, critical path, artifact transfer, and host resources to pick the right solution. Once the graph is clean and dependencies are accurate, measured data will show whether increasing CPU, RAM, or runner count is truly needed.

## References

- [GitLab Docs: Pipeline efficiency](https://docs.gitlab.com/ci/pipelines/pipeline_efficiency/)
- [GitLab Docs: Make jobs start earlier with needs](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Troubleshooting job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts_troubleshooting/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)