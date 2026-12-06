# Using `needs` to Design a Dependency Graph Instead of Waiting for an Entire Stage

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on GitLab CI/CD pipeline design with `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

In a GitLab CI/CD pipeline, `stages` provides the order of execution phases. Under standard stage-based execution, GitLab waits for jobs in the previous stage to finish before starting the next stage. This structure is easy to follow, but it can make pipelines wait too long: a test job that only needs the build output of a single component still has to wait for unrelated jobs in the previous stage.

The `needs` keyword lets you declare direct dependencies between jobs. GitLab uses these relationships to schedule jobs according to a dependency graph (DAG — directed acyclic graph). Once the jobs that a given job needs have finished, that job can start as soon as a suitable runner is available, even if other jobs in the previous stage are still running. As a result, the pipeline can make better use of time and clearly express which job actually needs another job's output.

After this lesson, learners can describe the difference between stage-based scheduling and a DAG, declare `needs` as a list or mapping, control which artifacts are downloaded from dependent jobs, handle conditional dependencies with `optional`, and design acyclic graphs.

## 1. From Stage Ordering to a Dependency Graph

Suppose a pipeline has two independent build jobs and two test jobs. `test-frontend` only needs `build-frontend`; `test-api` only needs `build-api`. If only stages are used, both test jobs typically have to wait for both build jobs to finish:

```yaml
stages:
  - build
  - test

build-frontend:
  stage: build
  script:
    - ./build-frontend.sh

build-api:
  stage: build
  script:
    - ./build-api.sh

test-frontend:
  stage: test
  script:
    - ./test-frontend.sh

test-api:
  stage: test
  script:
    - ./test-api.sh
```

In this organization, `test-frontend` must wait for `build-api` even though the two jobs have no data relationship. If building the API takes a long time, the ready frontend output still cannot be tested early.

Declaring `needs` expresses the actual dependencies:

```yaml
stages:
  - build
  - test

build-frontend:
  stage: build
  script:
    - ./build-frontend.sh

build-api:
  stage: build
  script:
    - ./build-api.sh

test-frontend:
  stage: test
  needs: [build-frontend]
  script:
    - ./test-frontend.sh

test-api:
  stage: test
  needs: [build-api]
  script:
    - ./test-api.sh
```

When `build-frontend` finishes, GitLab can queue `test-frontend` immediately without waiting for `build-api`. Likewise, `test-api` only needs to wait for `build-api`. Jobs still require a matching runner and execution resources; `needs` determines a job's dependency conditions, not guaranteed instant execution.

```mermaid
flowchart TD
    subgraph StageBuild[Stage build]
        BF[build-frontend]
        BA[build-api]
    end
    subgraph StageTest[Stage test]
        TF[test-frontend]
        TA[test-api]
    end
    BF --> TF
    BA --> TA
```

In this graph, each arrow represents a dependency relationship. Independent branches can progress in parallel. A job with multiple dependencies is only ready when all jobs listed in its `needs` have satisfied their completion conditions.

## 2. Declaring `needs`

### Job Name List Form

When you only need to declare simple dependency relationships, you can use a list of job names:

```yaml
test-unit:
  stage: test
  needs:
    - build-app
    - prepare-test-data
  script:
    - ./run-unit-tests.sh
```

`test-unit` is scheduled for execution only after both `build-app` and `prepare-test-data` complete according to pipeline rules. Job names in `needs` must match the exact job names declared in the same pipeline. If a name does not exist or that job is not created in the pipeline, the configuration can cause pipeline creation to fail; conditional dependencies are handled using `optional` in mapping form.

### Mapping Form

The mapping form lets you additionally configure how artifacts are downloaded or whether a dependency is optional:

```yaml
test-unit:
  stage: test
  needs:
    - job: build-app
      artifacts: true
    - job: lint
      artifacts: false
  script:
    - ./run-unit-tests.sh
```

In this example, the job must wait for both `build-app` and `lint`. Artifacts from `build-app` are downloaded to the test job's workspace; artifacts from `lint` are not downloaded. If `artifacts` is omitted, GitLab downloads artifacts from the job declared in `needs` by default (`artifacts: true`).

You can use the job-name list form when the configuration is simple and the mapping form when fine-grained control is needed:

| Syntax | Purpose |
| --- | --- |
| `needs: [build-app, lint]` | Wait for the listed jobs; download artifacts from them by default |
| `needs: [{ job: build-app, artifacts: false }]` | Wait for the job without downloading its artifacts |
| `needs: [{ job: optional-build, optional: true }]` | Depend on the optional job only if it is actually present in the pipeline |

## 3. `needs` and Artifact Flow

`needs` both defines scheduling conditions and can specify the source of downloaded artifacts. When a job uses `needs`, GitLab downloads artifacts only from the jobs declared in that list that have `artifacts: true`. This behavior differs from standard stage flow, where a job can receive artifacts from jobs in previous stages under the default artifact download behavior.

For example, a build job creates the `dist/` directory, and the test job needs that exact output:

```yaml
stages:
  - build
  - test
  - deploy

build-web:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

test-web:
  stage: test
  needs:
    - job: build-web
      artifacts: true
  script:
    - test -d dist
    - npm test

deploy-web:
  stage: deploy
  needs:
    - job: build-web
      artifacts: true
    - job: test-web
      artifacts: false
  script:
    - ./deploy.sh dist/
```

`test-web` waits for `build-web` and downloads the `dist/` artifact. `deploy-web` requires both build and test to finish, but only downloads artifacts from `build-web`; the test job acts solely as a dependency condition, so `artifacts: false` is set. In this way, required outputs are passed explicitly and unnecessary artifact downloads are avoided.

If a job does not need artifacts from a dependency, explicitly specify `artifacts: false`. This helps readers understand which job's output is awaited and avoids downloading unnecessary files. Artifact paths must be declared in the producing job's `artifacts:paths` and are relative to the project directory.

Do not use `dependencies` together with `needs` in the same job. `needs` already provides both the dependency relationship and artifact download options for the listed jobs. If a job needs traditional artifact download control without using a DAG, use `dependencies` with an appropriate stage model; when migrating to `needs`, move artifact selection to the `artifacts` attribute of each `needs` entry.

## 4. Jobs That Start Immediately with `needs: []`

A job with `needs: []` does not wait for any other job. GitLab can schedule this job as soon as the pipeline is created, provided other conditions allow and a runner is available.

```yaml
stages:
  - build
  - test

check-metadata:
  stage: test
  needs: []
  script:
    - ./scripts/check-metadata.sh

build-app:
  stage: build
  script:
    - ./build.sh

test-app:
  stage: test
  needs: [build-app]
  script:
    - ./test.sh
```

`check-metadata` can start immediately even though it is placed in the `test` stage, because it declares no dependencies. `test-app` still waits for `build-app`. This is useful for independent checks such as metadata validation, policy checks, or configuration analysis that do not need build outputs.

Do not set `needs: []` on a job just to make the pipeline look faster if the job actually needs output from another job. In that case, the job could run before the required data is produced. Declare accurate dependencies so the pipeline is both fast and correct.

## 5. Conditional Dependencies with `optional`

Some jobs are only created in certain pipelines—for example, a documentation build job that runs only when the `BUILD_DOCS` variable is enabled. If another job always declares `needs` pointing to this conditional job, the pipeline may fail when the referenced job does not exist.

Use `optional: true` to indicate that the dependency may be absent:

```yaml
stages:
  - build
  - test

variables:
  BUILD_DOCS: "false"

build-docs:
  stage: build
  rules:
    - if: '$BUILD_DOCS == "true"'
  script:
    - ./docs/build.sh
  artifacts:
    paths:
      - public/

test-docs:
  stage: test
  needs:
    - job: build-docs
      optional: true
      artifacts: true
  script:
    - ./docs/check.sh
```

When `build-docs` is created, `test-docs` waits for it and downloads its artifacts. When `build-docs` is not created due to `rules`, GitLab ignores the optional dependency. If all `needs` entries are optional dependencies and none of those jobs appear, the remaining dependency list is empty and the job can start like a job with no `needs`.

`optional: true` does not mean the dependent job is allowed to fail. It only handles the case where the referenced job is absent from the pipeline. If the job exists and fails, job status and `when` rules still govern whether the dependent job runs.

## 6. Failure Outcomes and Continuation Conditions

By default, a job using `needs` runs on success (`when: on_success`). If a dependent job fails, downstream jobs usually do not run. This keeps the pipeline from deploying an artifact that has not passed required steps.

For a dependent job with `allow_failure: true`, failure of that job is treated as a non-blocking failure under the `allow_failure` rule. Downstream jobs can continue when remaining dependency conditions are met. For example, a non-mandatory quality analysis job may be allowed to fail without blocking the main build or tests.

```yaml
stages:
  - build
  - test
  - package

build-app:
  stage: build
  script:
    - ./build.sh

quality-advisory:
  stage: test
  script:
    - ./quality/advisory-scan.sh
  allow_failure: true

package-app:
  stage: package
  needs:
    - build-app
    - quality-advisory
  script:
    - ./package.sh
```

In this example, `package-app` waits for both jobs to finish. If `quality-advisory` fails while allowed to fail, that failure does not necessarily block packaging. However, do not use `allow_failure` for mandatory security or quality checks if your organization requires errors to be fixed before release.

Manual jobs and `when` values also affect execution conditions. When designing a DAG with manual jobs, make clear whether downstream jobs must wait for manual action or can proceed when that job is not run. Do not infer behavior solely from stage position; inspect `when`, `allow_failure`, `rules`, and `needs` relationships together.

## 7. What Role Do Stages Still Play When Using a DAG?

With `needs`, `stages` remains useful for grouping jobs by purpose and providing a default order for jobs that do not declare dependencies. Stages also help the pipeline UI display the workflow across phases such as validate, build, test, package, and deploy.

What changes is that jobs with `needs` are scheduled according to their declared dependencies, so they can start before every job in the previous stage finishes. A job without `needs` still follows standard stage order. Thus, a pipeline can combine both organizational models: stages for grouping, and a DAG for expressing exact dependencies.

The following graph example has one independent check branch and two build/test branches:

```mermaid
flowchart TD
    A[Pipeline created] --> B[validate-config: needs empty]
    A --> C[build-frontend]
    A --> D[build-api]
    C --> E[test-frontend]
    D --> F[test-api]
    E --> G[package-release]
    F --> G
    B --> G
```

`package-release` only needs to wait for its declared jobs: `test-frontend`, `test-api`, and `validate-config`. Other jobs not on its dependency path do not create an extra waiting barrier. When a graph grows large, draw the diagram before writing YAML to verify the paths and which jobs truly need each other.

## 8. Distinguishing `needs`, `dependencies`, and `stages`

These three keywords are often confused because all three affect relationships between jobs, yet each solves a different problem:

| Element | Primary Role | Scheduling Impact |
| --- | --- | --- |
| `stages` | Groups jobs into phases and defines default stage ordering | Jobs in later stages normally wait for previous stages to finish unless a DAG specifies dependencies |
| `needs` | Declares direct job dependencies and optionally selects artifacts to download | Creates DAG relationships; a job can run when its dependencies are satisfied |
| `dependencies` | Selects artifacts from jobs in earlier stages under the traditional artifact download model | Creates no new scheduling relationships |

For example, if `test-app` declares `dependencies: [build-app]`, that controls which artifacts are downloaded; it does not replace `needs` to let the job skip waiting for the entire previous stage. If you want both DAG scheduling and artifact selection, use `needs` with `artifacts: true` or `false` for each dependent job.

## 9. Designing a Clear and Maintainable DAG

A good DAG reflects actual data relationships and conditions between jobs. When designing one, follow these steps:

1. List each job's outputs: binaries, build directories, test reports, container images, or release packages.
2. For each downstream job, identify which outputs it needs and which job produces them.
3. Declare `needs` only for jobs that are truly required. Avoid adding dependencies merely because two jobs sit in adjacent stages.
4. Set `artifacts: true` when you need to receive outputs; set `artifacts: false` when you only need to wait for job status.
5. Use `optional: true` when a source job might not be created due to `rules` or pipeline conditions.
6. Check dependency paths for cycles. A DAG must be a directed acyclic graph; a job cannot depend backward on a job that requires it to finish.
7. Review failure states, `allow_failure`, manual jobs, and `rules` conditions to verify the pipeline continues as expected.

Not every job needs many dependencies. The fewer unnecessary edges a DAG has, the easier it is to understand and the more opportunities it creates for parallel execution. However, missing edges are also dangerous: if a deploy job reads an artifact without declaring the build job as a dependency, the pipeline may lack the required files or run before the output is ready.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Pipeline fails to be created due to `needs` | Misspelled job name or referenced job does not exist in the current pipeline | Check job name spelling and `rules` that create the job |
| Downstream job still waits a long time | It still depends on a slow job or no runner has capacity to pick up the job | Check the `needs` list, status of dependent jobs, and runners |
| Job runs but is missing build files | Artifact was not declared or the `needs` entry sets `artifacts: false` | Check `artifacts:paths`, `needs:artifacts`, and artifact download logs |
| Job downloads too many files | Multiple dependencies that do not need artifacts still use the default `artifacts: true` | Set `artifacts: false` for wait-only dependencies |
| Optional dependent job breaks pipeline | Source job is not created by `rules`, but dependency lacks `optional: true` | Verify whether the job can be absent and declare `optional` if valid |
| Downstream job does not run after error | A dependency failed and the default condition is `on_success` | Check dependency status, `allow_failure`, and `when` |
| Pipeline does not speed up despite adding `needs` | Declared dependencies still include slow jobs or required jobs were not clearly separated | Review the graph, remove unnecessary edges while keeping required data dependencies |

When inspecting a waiting job, open its dependency relationships to identify which job is holding it back. Then check whether each dependency has finished, whether artifacts were produced and downloaded properly, and whether a runner is available. Separate scheduling causes from execution causes: `needs` may already be satisfied while the job is still waiting for a runner.

## 11. Key Takeaways

- `stages` groups jobs and provides default execution order; `needs` describes direct dependencies between jobs.
- A job with `needs` can start when its dependencies complete without waiting for every job in the previous stage.
- `needs: []` allows a job with no dependencies to be scheduled as soon as the pipeline is created and other conditions permit.
- When using `needs`, artifacts are downloaded only from jobs listed and enabled for download; `artifacts` defaults to `true`.
- `optional: true` handles dependencies that may not appear in the pipeline; it does not turn job failures into ignored errors.
- `dependencies` controls artifact downloads in the traditional model and does not replace a DAG; do not combine `dependencies` with `needs` in the same job.
- A proper DAG must reflect all required data dependencies and contain no cycles.

Design your pipeline starting from outputs and necessary relationships between jobs. When every edge in the DAG has a clear reason, GitLab can start independent branches earlier, reduce wait times, and keep build, test, package, and deploy workflows easy to control.
