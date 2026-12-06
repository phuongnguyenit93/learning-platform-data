# Migrating Step-by-Step from a Sequential Pipeline to a DAG

Stage-based GitLab CI/CD pipelines typically have barriers: jobs in a later stage wait for all jobs in the previous stage to finish. This structure is easy to understand, but it can make pipelines wait unnecessarily when jobs only depend on part of the previous stage's output. A DAG (Directed Acyclic Graph) lets you describe direct dependencies between jobs using `needs`, allowing a job to start as soon as its actual prerequisites finish.

Migrating to a DAG is the process of clarifying the data relationships and execution conditions of each job, then moving each dependency group to `needs`. The goal is to reduce wait times while preserving all testing, security, packaging, and approval gates before release.

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, learners design pipelines with `.gitlab-ci.yml` from jobs, stages, rules, and Runners through build, testing, packaging, and deployment; while also managing artifacts, caches, secrets, merge requests, and release environments. A DAG connects these elements into an execution graph that can be read, verified, and optimized.

## 1. Why Can Sequential Pipelines Wait Too Long?

In a pipeline relying solely on `stages`, GitLab typically waits for all jobs in the current stage to complete before starting the next stage. For example:

~~~yaml
stages:
  - build
  - test
  - package
  - deploy

build-api:
  stage: build
  script:
    - ./gradlew :api:assemble

build-web:
  stage: build
  script:
    - npm --prefix web run build

test-api:
  stage: test
  script:
    - ./gradlew :api:test

test-web:
  stage: test
  script:
    - npm --prefix web test

package-release:
  stage: package
  script:
    - ./ci/package-release.sh

deploy-production:
  stage: deploy
  script:
    - ./ci/deploy.sh
~~~

`test-api` may only need the output of `build-api`, while `test-web` only needs `build-web`. However, both test jobs must wait for every job in the build stage to finish. Similarly, `package-release` waits for the entire test stage, even if one test job finished long ago.

Stage barriers are useful when you want a group of tasks to always run in a shared sequence. They create unnecessary wait time when jobs have independent prerequisites and can start as soon as their required data is ready.

## 2. DAGs Describe Direct Dependency Relationships

A DAG is a directed graph with no cycles. In GitLab CI/CD, each job is a node; an edge represents that a job must wait for the result of another job. When `needs` is declared, a job only waits for its specified dependencies rather than waiting for every job in all prior stages.

~~~mermaid
flowchart TD
    A[build-api] --> C[test-api]
    B[build-web] --> D[test-web]
    C --> E[package-release]
    D --> E
    G[static-analysis] --> H[quality-gate]
    C --> H
    D --> H
    H --> E
    E --> F[deploy-production]
~~~

`test-api` can start as soon as `build-api` completes, even while `build-web` is still running. `test-web` does not need to wait for the API build. `package-release` only starts after the required tests and builds for packaging have completed.

Stages remain useful for grouping jobs and displaying the pipeline by phase. Jobs without `needs` still follow normal stage ordering; jobs with `needs` are scheduled based on their declared dependencies.

## 3. W1 — Record Current Behavior Before Making Changes

Before editing YAML, capture a baseline of the current pipeline. A change is only valuable if the team can prove that business behavior is preserved and execution time improves.

Collect the following information:

- Stages in their current order.
- Jobs created per pipeline source: push, merge request, schedule, tag, parent/child, or trigger.
- Remaining `rules`, `only/except`, `when`, and `allow_failure` settings on each job.
- Execution duration, Runner wait time, and start/end timestamps.
- Artifacts created, which jobs read them, and retention periods.
- Caches used for acceleration, not for passing mandatory data.
- Variables, secrets, environments, resource groups, approvals, and side effects.
- Jobs that can run in parallel but are currently blocked by stage barriers.

Collect multiple representative runs, including successful pipelines, pipelines with test failures, merge requests, and releases/tags. A single run can be skewed by cold caches, Runner load, or slow registries.

### Distinguish Wait Time from Execution Time

Pipeline duration is not just the sum of command durations. A job might execute in 30 seconds yet wait 5 minutes before a Runner picks it up. When optimizing a DAG, distinguish:

- Queue time: time a job waits for a Runner.
- Execution time: time the Runner spends executing the job.
- Dependency wait: time a job waits for prerequisites.
- Transfer/setup time: source checkout, downloading artifacts, initializing the executor and image.

A DAG can reduce dependency wait. It does not automatically increase Runner count, CPU, quota, or artifact download speeds. If queue time dominates total duration, address Runner capacity or parallel allocation alongside editing the graph.

## 4. W2 — Map Each Job's Real Prerequisites

Do not convert stages to `needs` mechanically. Identify which job genuinely requires the output of which other job.

| Job | Which job must finish? | Which artifact is needed? | When can it run? |
| --- | --- | --- | --- |
| `build-api` | Source checkout | None | When the pipeline creates the job |
| `build-web` | Source checkout | None | When the pipeline creates the job |
| `test-api` | `build-api` | API build output | Immediately after API build |
| `test-web` | `build-web` | Web build output | Immediately after web build |
| `static-analysis` | Source checkout | None | Immediately when the pipeline creates the job |
| `package-release` | Both builds and both tests | API and web outputs | When all prerequisites complete |
| `deploy-production` | `package-release` | Release bundle | When packaging completes |

Ask for each job:

1. Does the job read files produced by another job?
2. Does the job depend on test results or approvals?
3. Does the job write shared data or modify an environment?
4. Can the job run independently from source checkout?
5. If a dependency is skipped by `rules`, is this job allowed to proceed?
6. If a dependency fails, should the downstream job be skipped, run cleanup, or still generate a report?

A job that needs to know another job finished does not necessarily need to download its artifacts. Conversely, if the downstream job needs output files, the dependency edge must allow artifact transfer.

## 5. W3 — Migrate a Small Branch to `needs`

Start with an independent branch that has minimal side effects, such as API build and API test. Add `needs` to the test job so it waits for its corresponding build.

~~~yaml
test-api:
  stage: test
  needs:
    - job: build-api
      artifacts: true
  script:
    - ./gradlew :api:test
~~~

`needs` lets `test-api` start as soon as `build-api` finishes. `artifacts: true` requests downloading artifacts from that dependency job. In a `needs` list, artifacts are downloaded by default unless `artifacts: false` is set; declaring it explicitly helps reviewers see what data is transferred.

The test job also needs to produce its own output if you want GitLab to display a test report:

~~~yaml
test-api:
  stage: test
  needs:
    - job: build-api
      artifacts: true
  script:
    - ./gradlew :api:test
  artifacts:
    when: always
    reports:
      junit: api/build/test-results/test/TEST-*.xml
~~~

The example assumes the API build creates the required output in workspace/artifacts and the JUnit path matches the project structure. Adjust commands and paths to fit your actual build tool. `needs` does not transfer files automatically if the upstream job does not declare matching artifacts.

After migrating one branch, run a lab pipeline and verify:

- The test job starts right after its corresponding build.
- The job does not read files from other branches outside declared dependencies.
- Test failures still fail the pipeline according to policy.
- JUnit/report artifacts are still uploaded as configured.
- Unrelated jobs do not run prematurely or unexpectedly.

## 6. Complete DAG Pipeline Example

The following example migrates a pipeline with two components—API and web—to a DAG. Builds run in parallel; each test waits for its corresponding build; static analysis runs independently; package waits for both builds and tests; deploy waits for package.

~~~yaml
stages:
  - build
  - test
  - package
  - deploy

build-api:
  stage: build
  script:
    - ./gradlew --no-daemon :api:assemble
  artifacts:
    expire_in: 1 day
    paths:
      - api/build/libs/

build-web:
  stage: build
  script:
    - npm --prefix web ci
    - npm --prefix web run build
  artifacts:
    expire_in: 1 day
    paths:
      - web/dist/

static-analysis:
  stage: test
  needs: []
  script:
    - ./ci/static-analysis.sh

test-api:
  stage: test
  needs:
    - job: build-api
      artifacts: true
  script:
    - ./gradlew --no-daemon :api:test
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: api/build/test-results/test/TEST-*.xml

test-web:
  stage: test
  needs:
    - job: build-web
      artifacts: true
  script:
    - npm --prefix web test
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: web/test-results/junit.xml

package-release:
  stage: package
  needs:
    - job: build-api
      artifacts: true
    - job: build-web
      artifacts: true
    - job: test-api
      artifacts: false
    - job: test-web
      artifacts: false
    - job: static-analysis
      artifacts: false
  script:
    - ./ci/package-release.sh
  artifacts:
    expire_in: 1 week
    paths:
      - release/

deploy-production:
  stage: deploy
  needs:
    - job: package-release
      artifacts: true
  script:
    - ./ci/deploy.sh release/
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
~~~

Key points to note:

- `static-analysis` uses `needs: []`, so it can start as soon as the pipeline creates the job; it does not wait for builds.
- `test-api` only waits for `build-api`; `test-web` only waits for `build-web`.
- `package-release` downloads artifacts from the two builds; the test and static analysis jobs are completion gates only, so they set `artifacts: false`.
- `deploy-production` receives only the release bundle from the package job and retains the manual gate in the example.
- `stages` still organizes jobs visually, while `needs` relationships allow bypassing stage barriers once prerequisites finish.

Commands and artifact paths are illustrative. If the package job needs additional files from another job, declare that job in `needs` with `artifacts: true`. Do not rely on files accidentally remaining in the workspace: each job has its own workspace and must receive data via artifacts or an appropriate storage mechanism.

## 7. Understand Empty `needs` Before Using It

`needs: []` means the job has no job dependencies. It can start as soon as the pipeline is created without waiting for jobs in earlier stages.

This is useful for:

- Lint or static analysis that only needs source checkout.
- Independent configuration, metadata, or policy checks.
- Preparation tasks that do not need build outputs.

However, do not use it for:

- Deployments that require build/package artifacts.
- Publishing images that require test/security gates.
- Migrations or production changes requiring approval.
- Jobs creating releases before input sources are verified.

If a job must wait for testing, declare the test jobs in `needs` instead of leaving an empty list. An accidental `needs: []` added to a deploy job can seriously alter release ordering.

## 8. Managing Artifacts When Using a DAG

In traditional stage-based pipelines, artifacts are typically downloaded from successful jobs in earlier stages by default. When using `needs`, a downstream job only downloads artifacts from jobs listed in `needs` with `artifacts: true`.

| Configuration | Behavior |
| --- | --- |
| `needs: [build-api]` | Waits for `build-api` and downloads artifacts from it by default |
| `needs: [{ job: build-api, artifacts: true }]` | Waits for the job and explicitly downloads artifacts |
| `needs: [{ job: static-analysis, artifacts: false }]` | Waits for the job to finish without downloading its artifacts |

A job can have multiple artifact sources. Avoid having multiple jobs generate files with the same name at the same path because overwrites or collisions can happen during download. Place outputs in separate directories, such as `artifacts/api/` and `artifacts/web/`.

### Do Not Combine `dependencies` with `needs`

`dependencies` is the mechanism for selecting artifacts from prior stages in the stage-based model. When migrating a job to `needs`, configure artifacts directly on each `needs` entry. Do not combine `dependencies` with `needs` in the same job.

Avoid:

~~~yaml
package-release:
  stage: package
  needs:
    - build-api
  dependencies:
    - build-web
~~~

Fix this into a single `needs` list:

~~~yaml
package-release:
  stage: package
  needs:
    - job: build-api
      artifacts: true
    - job: build-web
      artifacts: true
~~~

## 9. Distinguish Artifacts from Caches

Artifacts are outputs that must be passed between jobs or stored for download/review. Caches are reproducible data meant to reduce dependency download time or repeated work.

| Data Type | What to Use | Reason |
| --- | --- | --- |
| Built binary/package needed for test or deploy | Artifact | It is the output of a specific job and the exact version must be passed |
| JUnit, coverage, security reports | `artifacts:reports` | GitLab needs to parse the reports |
| Package manager download cache | Cache | Can be re-downloaded on a cache miss |
| Compiler cache | Cache | Speeds up builds, not a single source of truth |
| Release bundle | Artifact or package registry | Must be traceable to the exact commit/build |
| Config file generated in one job and used in a later job | Artifact or dotenv report if appropriate | Must pass data intentionally |

Do not rely on caches to guarantee a downstream job has input files. Caches can expire, be evicted, fail to restore, or use a different key. If a missing artifact must fail the job, pass it as an artifact and verify file existence.

## 10. Handling Dependencies That May Not Be Created by `rules`

A job might not appear in a pipeline due to `rules`, `only/except`, or workflow conditions. If a downstream job has a required `needs` pointing to a job that is not created, the pipeline can become invalid.

Use `optional: true` when a dependency can be absent and the downstream job is allowed to proceed without it:

~~~yaml
security-scan:
  stage: test
  script:
    - ./ci/security-scan.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

publish-report:
  stage: package
  needs:
    - job: build-api
      artifacts: true
    - job: security-scan
      optional: true
      artifacts: false
  script:
    - ./ci/publish-report.sh
~~~

If `security-scan` is present in the pipeline, `publish-report` still waits for it to finish. If the scan job is not created, the optional dependency is skipped.

Only use `optional: true` when absence is a valid state under policy. Do not use it to mask a missing required security gate or test. If production releases always need a security scan, adjust `rules` so the scan is created in all relevant release pipelines rather than making the dependency optional.

## 11. Constraints and Limits of `needs`

When designing the graph, keep these rules in mind:

- `needs` only references jobs within the same pipeline; do not use a job name as if it were a dependency from another pipeline.
- A job cannot `needs` a job in a later stage under normal stage ordering; check stage ordering and the graph to avoid invalid dependencies.
- A job can `needs` a job in the same stage to create fine-grained ordering relationships.
- `needs: []` starts the job immediately upon pipeline creation, so security conditions and side effects must be carefully reviewed.
- `needs` has a per-job dependency limit configured in GitLab; if the graph gets too wide, split jobs or aggregate artifacts intentionally.
- Jobs using `parallel` can create multiple job instances. When you only need part of a matrix, use `needs:parallel:matrix` if supported by your GitLab version and check identifier order.
- With artifacts from multiple parallel jobs, avoid duplicate file paths to prevent unintended overwrites.

If you need dependencies across another pipeline, use the proper mechanism for parent-child or multi-project pipelines, such as `needs:pipeline:job` or `needs:project` depending on the use case and version. `needs:project` fetches artifacts from the latest successful pipeline of the specified ref; it does not wait for another running pipeline to finish. Do not use it in place of a guaranteed synchronous relationship.

## 12. Preserve Release Conditions and Side Effects

A DAG changes when jobs can run. Therefore, during migration, pay special attention to jobs involving:

- Deploys, rollbacks, migrations, and traffic shifts.
- Publishing packages, container images, or release tags.
- Signing artifacts and generating provenance.
- Modifying protected environments or secrets.
- Jobs with `resource_group`, `when: manual`, or approval gates.
- Cleanup jobs that might delete data needed by other jobs.

A deploy job must wait for the right artifacts, tests, and security gates. Do not let a deploy job run just because an earlier stage was replaced by a missing dependency. For production environments, retain protected environments, required approvals, protected refs, and appropriate Runner permissions. `needs` does not replace environment protection mechanisms.

If multiple pipelines can deploy to the same environment concurrently, use `resource_group` or an appropriate serialization mechanism. A DAG allows independent jobs to run concurrently; it does not automatically prevent two competing releases from updating production at the same time.

## 13. Calculating Gains Using the Critical Path

In a sequential pipeline, total duration is close to the sum of stage durations plus queue/setup overhead. In a DAG, ideal duration is governed by the longest path from the first job to the last job (critical path), plus queue and artifact transfer time.

Example:

| Job | Assumed Duration | Dependency |
| --- | ---: | --- |
| `build-api` | 4 minutes | None |
| `build-web` | 3 minutes | None |
| `test-api` | 5 minutes | `build-api` |
| `test-web` | 2 minutes | `build-web` |
| `package-release` | 1 minute | Both builds and tests |
| `deploy-production` | 2 minutes | Package |

If Runners have capacity to run builds in parallel and tests in parallel, the longest path is build API (4) + test API (5) + package (1) + deploy (2) = 12 minutes, excluding queue/setup. A sequential pipeline may wait for web build to finish before starting API test, and then wait for web test even after API test finished; total time could be nearly 17 minutes in this model.

This is an ideal estimate. In practice, if Runners only have one slot, jobs cannot execute in parallel; if two jobs download the same large dependency, transfer time can increase. Re-measure queue time and duration after every change to determine real gains.

## 14. Test the Graph and Roll Out Incrementally

Do not migrate the entire pipeline at once if dependency edges are not fully understood. Migrate branch by branch, review the graph, and verify outputs before broad adoption.

Checklist after each step:

1. CI Lint accepts the configuration.
2. The pipeline graph accurately reflects the `needs` edges.
3. Downstream jobs only download required artifacts.
4. Output files have the right paths, contents, and versions.
5. Tests, security scans, and quality gates still block releases on failure.
6. `rules` create the right set of jobs for push, MR, tag, schedule, and trigger.
7. Manual jobs and protected environments still require the proper approvals.
8. Child/downstream pipelines still receive artifacts via the designed mechanism.
9. Jobs with side effects remain serialized.
10. Both passing and failing pipelines have sufficient logs/reports for investigation.

At a minimum, test these scenarios:

| Scenario | Result to Verify |
| --- | --- |
| All builds/tests succeed | Package and deploy are scheduled per policy |
| API test fails | Package/deploy do not run if test is a required gate |
| Web test fails | Package/deploy do not run if test is a required gate |
| Static analysis fails | Quality gate blocks release per policy |
| Optional scan is not created | Downstream continues only when policy allows |
| Missing or expired artifact | Downstream job fails clearly without falling back to cache |
| MR pipeline | No unintended production deploy appears |
| Tag/release pipeline | Manual gates and protected environments are preserved |
| Low Runner capacity | Increased queue wait is recorded; do not conclude DAG is ineffective from a single run |

Compare baseline and DAG using the same commit type, Runner class, similar cache state, and same pipeline source. Record median/p95 pipeline duration, queue time, job failure rate, and artifact transfer. When a change causes behavioral divergence or yields no meaningful gain, fix or roll back the relevant DAG edges before expanding.

## 15. Recommended Migration Workflow

You can roll out in reviewable steps:

**Step 1 — Pick a clearly bounded flow.** Choose an independent build/test component; avoid starting with deploy jobs or production migrations.

**Step 2 — Document inputs/outputs.** Identify input files, artifacts, reports, caches, and side effects of each job.

**Step 3 — Draw the current graph and target graph.** Mark true prerequisites, wait-only dependencies, and gates that must never be bypassed.

**Step 4 — Add `needs` for one branch.** Declare only required jobs; enable artifact transfer where needed.

**Step 5 — Run failure-path tests.** Intentionally fail tests in a lab environment to verify downstream jobs do not bypass gates.

**Step 6 — Expand by group.** Migrate subsequent independent branches while checking artifact collisions, optional dependencies, and capacity.

**Step 7 — Compare metrics.** Measure critical path, queue, setup, and transfer; identify new bottlenecks if any.

**Step 8 — Standardize and document.** Update diagrams, job descriptions, owners, and dependency conventions so future pipeline edits do not break the graph.

## 16. Common Pitfalls When Migrating to a DAG

| Symptom | Common Cause | Resolution |
|---|---|---|
| Pipeline fails to be created | `needs` points to a job not created by `rules` | Use `optional: true` if genuinely optional or fix rules so the gate always exists |
| Job starts too early | Missing required dependency or `needs: []` used improperly | Add prerequisite job and verify release gates |
| Build files missing downstream | Missing `artifacts: true`, wrong artifact path, or upstream job did not upload artifacts | Check artifact declaration and job download logs |
| Job runs but uses stale output | Relying on cache or downloading artifacts from the wrong ref/pipeline | Pass artifacts tied to the current job |
| Test fails but package still runs | Test job omitted from `needs` or accidentally set to optional/`allow_failure` | Declare required test gates and review policy |
| Downstream job downloads too many files | Multiple dependencies default to downloading artifacts unnecessarily | Set `artifacts: false` for wait-only dependencies |
| Files overwritten | Multiple parallel jobs export the same name/path | Create separate directories per component or matrix |
| Queue time increases after migration | Runner capacity is insufficient for new parallelism | Adjust concurrency/capacity and monitor host resources |
| Child pipeline missing output | Using local dependencies instead of the right cross-pipeline mechanism | Use the appropriate parent-child or multi-project artifact mechanism |

## 17. Practice Exercise

Create a lab pipeline with two independent branches: API and web. Initially configure it with stages only to observe sequential barriers. Record start/end times for each job and total pipeline duration.

Next, add artifacts for each build. Move `test-api` to `needs: build-api` and `test-web` to `needs: build-web`. Add `static-analysis` with `needs: []` to verify that an independent job can start immediately.

Update the package job to wait for both builds and both tests. Download artifacts only from the builds; set `artifacts: false` on tests if the package job does not need their files. Update deploy to wait for package and preserve manual/protected gates.

Create scenarios where API tests fail, web tests fail, artifacts are missing, and the scan job is not created. Verify that package/deploy never bypass required gates, while optional dependencies are only skipped when allowed by policy. Finally, compare pipeline duration and queue time against the baseline, draw the final DAG, and document each edge along with its rationale.

## References

- [GitLab Docs: Make jobs start earlier with needs](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: Control how jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: Pipeline editor and visualization](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab Docs: Parent-child pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
