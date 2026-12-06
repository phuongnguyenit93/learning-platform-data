# Inspecting the Graph to Detect Missing Dependencies or Conflicts

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. When a pipeline has many parallel jobs, multiple `rules` conditions, and multiple artifact transfer steps, looking only at stage names is not enough to know which job must actually wait for which. A missing dependency edge can cause a job to run too early; a dependency pointing to an uncreated job can prevent pipeline creation; a cycle can make the configuration invalid.

This lesson explains how to read and inspect a GitLab CI/CD dependency graph to detect issues before putting a configuration into use. After this lesson, learners can:

- Model a pipeline as job nodes and dependency edges.
- Distinguish stage order from `needs` relationships and artifact transfer flows.
- Recognize jobs running unexpectedly early, jobs missing dependencies, and non-existent dependencies.
- Detect cycles, invalid stage references, and conflicts between `needs` and `dependencies`.
- Handle conditionally created jobs by aligning `rules` or using `needs:optional` for its intended purpose.
- Use CI Lint and the pipeline graph to verify configuration across event types.

## 1. Reading a Pipeline as a Graph

A pipeline can be viewed as a directed graph. Each job is a node. An arrow from job A to job B indicates that B depends on A and must wait for A to finish according to declared rules. A valid graph must have consistent execution direction and contain no cycles.

For example, a simple pipeline has code checks, build, integration tests, and deployment steps:

```mermaid
flowchart LR
    A[lint] --> C[build]
    B[unit_test] --> C
    C --> D[integration_test]
    C --> E[deploy_staging]
    D --> E
```

In this diagram, `lint` and `unit_test` can run in parallel. `build` waits for both to complete. `integration_test` requires the build package. `deploy_staging` runs only after build and integration tests succeed. The graph makes these relationships clear even when jobs reside in different stages.

When inspecting a pipeline, distinguish three layers of information:

| Layer | Question to Answer | Common GitLab Construct |
| --- | --- | --- |
| Overall ordering | Which group of jobs must complete before which group of jobs? | `stages` |
| Execution dependencies | Which job must wait for which job? | `needs` |
| Input data | Which job does a later job fetch artifacts from? | `needs:artifacts`, `artifacts`, or `dependencies` in pipelines not using `needs` for that job |

A pipeline may have a sensible stage order yet still have an incorrect dependency graph. For example, a deployment job in the `deploy` stage could start as soon as a build job finishes if it only declares `needs: [build]`, even while other test jobs in the `test` stage have not finished. This might be intentional, or it might be an omitted dependency.

## 2. Stages Create Default Ordering, `needs` Creates Specific Edges

Without `needs`, GitLab executes pipelines in stage order. Jobs in the same stage can run in parallel when runners have sufficient capacity. The next stage starts after required jobs in the previous stage finish according to GitLab status rules.

Example:

```yaml
stages:
  - verify
  - test
  - package
  - deploy

lint:
  stage: verify
  script:
    - npm run lint

unit_test:
  stage: test
  script:
    - npm test

build:
  stage: package
  script:
    - npm run build

deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
```

The default flow is `verify` → `test` → `package` → `deploy`. This is easy to read for small pipelines. However, if `lint` and `unit_test` are independent, placing them in separate stages forces `unit_test` to wait for `lint`, even though there is no data or execution relationship between the two jobs.

`needs` lets you describe specific dependency edges and run jobs according to a DAG (directed acyclic graph). A job can start as soon as the jobs listed in `needs` finish, without waiting for all jobs in the previous stage to end. Referenced jobs must be in the same pipeline and in an earlier stage or the same stage as the dependent job.

```yaml
stages:
  - verify
  - package
  - test
  - deploy

lint:
  stage: verify
  script:
    - npm run lint

unit_test:
  stage: verify
  script:
    - npm test

build:
  stage: package
  needs:
    - job: lint
      artifacts: false
    - job: unit_test
      artifacts: false
  script:
    - npm run build

deploy:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh dist/
```

Here `lint` and `unit_test` share a stage and can run concurrently. `build` waits only for those two jobs. `deploy` waits for `build` and receives artifacts from the build job. Once `build` finishes, deployment can start immediately because there are no other jobs it must wait for.

A job declaring `needs: []` has no dependencies to wait for and can start as soon as the pipeline is created, without waiting for previous stages. Use this only when the job is genuinely independent, such as checking version info or a preparation step that does not need outputs from other jobs.

## 3. Checking Execution Dependencies and Artifact Dependencies

`needs` can both define execution relationships and determine which artifacts are downloaded. For each edge in the graph, ask two separate questions:

1. Must the later job wait for the earlier job to finish?
2. Does the later job need to receive artifacts from the earlier job?

If it only needs to wait, set `artifacts: false`. If it needs files created by the earlier job, set `artifacts: true` or use the appropriate shorthand job declaration. Example:

```yaml
stages:
  - verify
  - package
  - test

lint:
  stage: verify
  script:
    - npm run lint

unit_test:
  stage: verify
  script:
    - npm test

build:
  stage: package
  script:
    - npm run build
  artifacts:
    paths:
      - dist/

security_scan:
  stage: test
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/scan-directory.sh dist/

quality_gate:
  stage: test
  needs:
    - job: lint
      artifacts: false
    - job: unit_test
      artifacts: false
  script:
    - ./scripts/check-quality-gate.sh
```

`security_scan` needs the `dist/` directory so it receives artifacts from `build`. `quality_gate` only needs to wait for `lint` and `unit_test`; it does not need to download artifacts from those two jobs.

For jobs using `needs`, declare artifacts per dependency so readers know the exact data sources. Do not use cache as a transfer channel for mandatory outputs because cache may be absent or overwritten. Artifacts also have an expiration period; the retention duration must be long enough for dependent jobs to download data within the pipeline.

`dependencies` serves to select artifacts from jobs in earlier stages under the stage-based pipeline model. It does not replace `needs` to create DAG edges. GitLab does not allow combining `needs` and `dependencies` in the same job. Once a job uses `needs`, use `needs:artifacts` to control downloaded artifacts.

## 4. Detecting Missing Dependencies

A missing dependency occurs when a job needs results or data from another job, yet the graph fails to represent that relationship. It can be spotted through signs such as:

- A job starts before a data preparation step finishes.
- A job reads a file produced only by another job, without receiving artifacts from the producing job.
- A deployment job does not wait for a mandatory test or approval gate.
- A job uses `needs` pointing to a build job while forgetting a required security check job.
- A pipeline succeeds on one attempt because runners happened to execute in a favorable order, yet fails when jobs run in parallel.

Example of a missing dependency:

```yaml
stages:
  - verify
  - package
  - test
  - deploy

lint:
  stage: verify
  script:
    - npm run lint

build:
  stage: package
  script:
    - npm run build
  artifacts:
    paths:
      - dist/

integration_test:
  stage: test
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/integration-test.sh dist/

deploy:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh dist/
```

The `deploy` job waits for `build` yet does not wait for `integration_test`. Because `deploy` uses `needs`, it can start right after the build finishes while integration tests are still running. If integration testing is a mandatory pre-release gate, the graph is missing the edge `integration_test` → `deploy`.

You can fix this by adding `integration_test` to `needs`:

```yaml
deploy:
  stage: deploy
  needs:
    - job: build
      artifacts: true
    - job: integration_test
      artifacts: false
  script:
    - ./scripts/deploy.sh dist/
```

Alternatively, create a `quality_gate` job that depends on all mandatory checks, then require deploy to wait for `quality_gate` and artifacts from build. The second approach is useful when there are multiple check types and you want a clear checkpoint.

## 5. Detecting Jobs Referenced Yet Not Created

A common configuration error arises when `needs` references a job created only under certain conditions. Example:

```yaml
build_release:
  stage: package
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/build-release.sh

deploy_staging:
  stage: deploy
  needs:
    - build_release
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/deploy.sh staging
```

In a pipeline on the default branch, `deploy_staging` may be created while `build_release` is not, because it runs only on tags. The pipeline then has a required dependency pointing to a non-existent job, and GitLab cannot create a valid pipeline.

There are two design approaches, depending on actual intent:

**Approach 1: Align conditions.** If staging deployment strictly requires `build_release`, ensure both jobs are created in the same context and verify the producer's conditions match the consumer's. Typically, you should use a dedicated build job for the default branch and a release build job for tags.

**Approach 2: Use `needs:optional`.** Use only when the dependent job can genuinely be absent and the consumer job remains valid without it:

```yaml
deploy_preview:
  stage: deploy
  needs:
    - job: optional_security_report
      optional: true
  script:
    - ./scripts/deploy-preview.sh
```

If `optional_security_report` is created, `deploy_preview` still waits for it. If it is not created due to `rules` or other conditions, the dependency is ignored. If all dependencies are optional and none are created, the consumer can run as a job with no `needs`. Do not use `optional: true` to mask the absence of a mandatory verification step.

When multiple jobs are created under different `rules`, check the graph for every pipeline source: push, merge request, tag, schedule, or manually triggered pipeline. A configuration may be valid for the default branch yet invalid for a merge request.

## 6. Detecting Cycles and Invalid Stage References

The dependency graph must be a DAG, meaning a directed graph with no cycles. If A needs B, B needs C, and C in turn needs A, no job can start first. GitLab detects circular dependency configurations and refuses to create the pipeline.

Example illustrating a cycle:

```yaml
job_a:
  stage: test
  needs: [job_b]
  script: echo A

job_b:
  stage: test
  needs: [job_c]
  script: echo B

job_c:
  stage: test
  needs: [job_a]
  script: echo C
```

The cycle is `job_a` → `job_b` → `job_c` → `job_a`. Remove an edge or split the work into properly ordered steps. You cannot resolve a cycle by adding more runners because it is a logic error in the graph.

Job-level `needs` can reference only jobs in the same pipeline in an earlier stage or the same stage. A job cannot use `needs` to depend on a job in a stage after it. For example, a job in the `test` stage cannot depend on a job in the `deploy` stage. If you need artifacts from another project's pipeline, `needs:project` can download artifacts from the latest matching successful pipeline; it does not wait for that pipeline to finish. In a parent-child pipeline relationship, `needs:pipeline:job` can download artifacts from a job in the related parent or child pipeline. These mechanisms have different semantics from same-pipeline job dependencies.

When inspecting the graph, verify:

- Are job names in `needs` exact and present in the merged configuration after include/merge?
- Is the referenced job in an earlier stage or the same stage?
- Does any dependency chain loop back to the starting job?
- Does any job inadvertently depend on a job in a later stage?
- Do jobs with `rules` conditions appear together in the current pipeline?

## 7. Detecting Conflicts and Inconsistencies

Beyond cycles and missing dependencies, a graph can contain semantic conflicts:

| Symptom | Risk | How to Handle |
| --- | --- | --- |
| Deploy only needs `build`, skipping mandatory tests or scans | Releases before checks complete. | Add required dependencies or a consolidated quality gate. |
| Job declares `needs` while still declaring `dependencies` | Invalid configuration under GitLab rules. | Use `needs:artifacts` to select artifacts to download. |
| `needs` points to a job excluded by `rules` | Pipeline may fail to be created. | Align rules or use `optional: true` when genuinely appropriate. |
| Job uses `needs: []` unintentionally | Job may start immediately, bypassing the stage barrier. | Remove `needs: []` if the job must wait for prior stages. |
| Multiple parallel jobs create artifacts at the same path | When downloading multiple artifacts, files can overwrite one another. | Use distinct artifact paths or names per job/matrix. |
| `needs` includes a job providing no artifacts yet consumer needs files | Job runs but lacks inputs. | Enable `artifacts: true` and declare `artifacts.paths` on the producer. |
| Consumer job has broader rules than its required producer | Some pipelines contain the consumer without the producer. | Inspect each pipeline source and align job creation conditions. |

For jobs using `parallel`, a dependency on a parallel job can make the consumer depend on all instances of that job. Artifacts from those instances may be downloaded together; if they write the same filename or directory, data can be overwritten. Use distinct directories per shard or matrix value, and depend only on the specific instance when the configuration supports selection via `needs:parallel:matrix`.

## 8. Example Pipeline with Clear Quality Gates and Artifact Flow

The following example describes a Node.js application. Two check steps run in parallel, build waits for both, integration testing receives build artifacts, and staging deployment runs only after both the quality gate and integration tests:

```yaml
stages:
  - verify
  - package
  - test
  - deploy

lint:
  stage: verify
  script:
    - npm ci
    - npm run lint

unit_test:
  stage: verify
  script:
    - npm ci
    - npm test

build:
  stage: package
  needs:
    - job: lint
      artifacts: false
    - job: unit_test
      artifacts: false
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

integration_test:
  stage: test
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/integration-test.sh dist/

quality_gate:
  stage: test
  needs:
    - job: lint
      artifacts: false
    - job: unit_test
      artifacts: false
  script:
    - ./scripts/quality-gate.sh

deploy_staging:
  stage: deploy
  needs:
    - job: build
      artifacts: true
    - job: integration_test
      artifacts: false
    - job: quality_gate
      artifacts: false
  script:
    - ./scripts/deploy.sh staging dist/
  environment:
    name: staging
```

The graph can be read as follows:

```mermaid
flowchart TD
    A[lint] --> C[build]
    B[unit_test] --> C
    A --> E[quality_gate]
    B --> E
    C --> D[integration_test]
    C --> F[deploy_staging]
    D --> F
    E --> F
```

`build` waits only for lint and unit tests. `integration_test` receives artifacts from build. `quality_gate` aggregates the results of the two check jobs. `deploy_staging` needs artifacts from build while waiting for both integration tests and the quality gate. Thus, deployment cannot run early merely because the build finished.

The example assumes the scripts and packages already exist in the repository. In a real project, dependency installation can be separated into a job or cached to avoid repeated installs; what matters is not letting optimization drop mandatory control edges.

## 9. Graph Inspection Process Before Merging

When reviewing changes to `.gitlab-ci.yml`, you can inspect in the following sequence:

1. **Identify each job's goal.** Briefly note the job's inputs, outputs, and completion conditions.
2. **Draw required edges.** For each job, list which jobs must finish before it runs.
3. **Inspect artifacts.** Identify which job produces files, artifact paths, and which job needs to receive them.
4. **Cross-check stages.** Ensure dependencies point only to earlier stages or the same stage; review jobs with `needs: []`.
5. **Cross-check rules.** Verify whether a producer job could be excluded from a pipeline while the consumer is still created.
6. **Look for cycles and redundant edges.** Identify paths looping back to a starting node, duplicate dependencies, or dependencies serving no requirement.
7. **Validate configuration with CI Lint.** Validate YAML and merged configuration before running pipelines.
8. **Test across pipeline sources.** At minimum test merge requests, default-branch pushes, and tags if the configuration supports those flows.
9. **Read the actual pipeline graph.** Verify created jobs, skipped jobs, start timing, and downloaded artifacts match the design.

In GitLab, use CI/CD → Editor or CI Lint to validate the configuration. After a pipeline runs, open the pipeline graph to view job relationships and statuses. CI Lint detects configuration errors prior to execution, yet it does not replace verifying actual artifacts, runner permissions, scripts, or jobs created under runtime conditions.

## 10. How to Investigate Graph Issues

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Pipeline fails to be created and reports required job does not exist | `needs` points to a job excluded by `rules`, `only`, or `except`. | Compare creation conditions of producer and consumer; consider `needs:optional`. |
| Pipeline reports a dependency cycle | Edges form a cycle. | Trace `needs` for each job, remove circular edge or split steps. |
| Job runs before a mandatory check | Job uses a DAG yet lacks an edge to the check job. | Add the dependency or a quality gate. |
| Job runs but reports missing files | Artifact was not created, path was not declared, or artifact was not downloaded. | Check `artifacts.paths`, `needs:artifacts`, and retention period. |
| Job stays pending despite finished dependencies | No matching runner or runners are busy. | Check runners, tags, concurrency limits, and job status. |
| Pipeline behaves differently between MR and branch | `workflow:rules`, `rules`, or conditional includes create different graphs. | Compare pipeline source, ref, and actual job lists. |
| Artifact files are overwritten | Multiple parallel jobs produce files at the same path. | Use separate paths per job or shard. |

When fixing, modify only edges or conditions related to the identified root cause. Then rerun the exact pipeline type that failed and verify both job statuses and artifact flow. A passing pipeline on the default branch does not prove merge request or tag pipelines are also valid.

## 11. Principles for Keeping Graphs Easy to Understand

- Each job should have a clear goal, inputs, and outputs.
- Use stages to group work into major phases; use `needs` for actual dependency relationships.
- Add edges only when the consumer needs the producer's results or data.
- Mark `artifacts: false` when you only need to wait for a job without downloading files.
- Align `rules` between producer and consumer; use `needs:optional` only for dependencies whose absence is valid.
- Avoid overly complex inheritance chains or graphs; consider a quality gate to consolidate release conditions.
- Do not use cache in place of mandatory artifacts.
- Use distinct artifact names and paths for parallel jobs.
- Validate configuration and test the pipeline types the repository actually uses.

When viewing a pipeline as a graph, development teams can catch missing edges, non-existent jobs, cycles, and conflicts between job creation rules and dependency relationships early. A clearly designed graph lets pipelines leverage parallel execution while ensuring testing, packaging, and deployment occur in the required order.
