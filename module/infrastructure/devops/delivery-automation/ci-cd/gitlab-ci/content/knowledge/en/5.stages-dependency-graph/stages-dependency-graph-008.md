# Identifying the Critical Path and Avoiding Unnecessary Serialization

A GitLab CI/CD pipeline can contain many build, test, code analysis, packaging, and deployment jobs. Stage configuration determines the overall ordering between groups of jobs; dependency relationships determine which job actually has to wait for which. If every job is forced to wait for the entire previous stage even when they do not depend on each other, the pipeline incurs unnecessary wait time.

This lesson belongs to the **Stages and Dependency Graph** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides pipeline design using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, deployment, managing artifacts, caches, secrets, merge requests, and release environments. Knowing how to identify the critical path helps shorten feedback time while preserving quality and safety conditions before release.

## Objectives

After this lesson, you can:

- Distinguish stage ordering from actual dependency relationships between jobs.
- Read a pipeline as a directed acyclic graph (DAG).
- Calculate the critical path and estimate the minimum pipeline duration.
- Use `needs` to allow a job to start as soon as its prerequisites finish.
- Manage artifact downloads when using `needs` and avoid creating unnecessary dependencies.
- Identify cases where a stage barrier should be kept to ensure quality or safety.

## 1. Stages Establish Overall Ordering

In `.gitlab-ci.yml`, `stages` declares the order of pipeline phases. Without DAG relationships changing execution order, GitLab runs stages in the declared sequence. Jobs in the same stage can run in parallel; the next stage starts only after required jobs in the current stage finish.

Example:

```yaml
stages:
  - build
  - test
  - package
  - deploy

build_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/

unit_tests:
  stage: test
  script:
    - npm ci
    - npm test

lint:
  stage: test
  script:
    - npm ci
    - npm run lint

package_app:
  stage: package
  script:
    - ./scripts/package.sh

deploy_app:
  stage: deploy
  script:
    - ./scripts/deploy.sh
```

In this configuration, `unit_tests` and `lint` can run concurrently because both belong to the `test` stage. However, `package_app` must wait for both jobs in the `test` stage to finish, even if packaging only needs the output from `build_app`. This is a stage barrier.

Stages make pipelines easy to read and reflect business phases, yet stage order does not always represent the complete set of real dependencies. When a job only needs a few specific jobs to finish, that relationship can be expressed directly using `needs`.

## 2. Modeling a Pipeline as a Dependency Graph

A dependency graph is a directed graph. Each vertex represents a job; an edge from job A to job B means B must wait for A to finish before starting. A valid pipeline must contain no dependency cycles, because a cycle causes jobs to wait on each other.

For example, an application has the following tasks:

- `compile_app`: compile source code.
- `unit_tests`: run unit tests.
- `lint`: analyze style and static errors.
- `package_app`: package the build output.
- `deploy_app`: deploy once the package is ready and mandatory checks pass.

If those are the actual prerequisites, the graph can be represented as follows:

```mermaid
flowchart LR
    A["compile_app"] --> D["package_app"]
    B["unit_tests"] --> E["deploy_app"]
    C["lint"] --> E
    D --> E
```

In this example, `unit_tests` and `lint` inspect source code and are therefore independent of compilation. `package_app` needs the output produced by `compile_app`. `deploy_app` needs both the release package and the results of the two check steps, as it is the convergence point of conditions before release.

Do not add an edge solely because two jobs sit in adjacent stages. Add a dependency only when the later job truly needs an output, status, or condition produced by the earlier job. Conversely, omitting a prerequisite can allow deployment to run before tests or security checks finish.

## 3. What Is the Critical Path?

The critical path is the path with the greatest total duration in the dependency graph from the start until the pipeline finishes. Assuming jobs have enough runners to run in parallel whenever permitted, the minimum duration of the pipeline is bounded by the total duration along the critical path.

The earliest finish time of each job can be computed by the rule: a job's earliest start time equals the latest finish time among its prerequisites; its finish time equals its start time plus the job duration. For a job with no prerequisites, the earliest start time is 0. The pipeline's finish time is the maximum finish time among the final jobs.

Suppose average job durations are as follows:

| Job | Assumed Duration |
| --- | ---: |
| `compile_app` | 4 minutes |
| `unit_tests` | 6 minutes |
| `lint` | 2 minutes |
| `package_app` | 3 minutes |
| `deploy_app` | 2 minutes |

With the stage barrier from the first example, the approximate duration is:

\[
T_{stages} = 4 + \max(6, 2) + 3 + 2 = 15\text{ minutes}
\]

The two test and lint jobs run in parallel, so the `test` stage takes about 6 minutes governed by the longest job. Even though `package_app` only needs the build output, it must still wait for the `test` stage to finish.

With the dependency graph above, compilation and the two check steps can run in parallel as soon as the pipeline starts. Once compilation finishes, packaging runs; deploy waits for the release package and both check steps to complete:

\[
T_{DAG} = \max(4 + 3, 6, 2) + 2 = 9\text{ minutes}
\]

The critical path is `compile_app → package_app → deploy_app`, with a total duration of 9 minutes. The other two paths are shorter: `unit_tests → deploy_app` takes 8 minutes; `lint → deploy_app` takes 4 minutes.

> This is an estimate assuming fixed durations, available runners, and zero queue wait time. Actual duration also depends on runner count, concurrency limits, image/dependency pull times, cache, network, and job duration variance.

To shorten a pipeline, first find the jobs on the critical path. Optimizing a job off the critical path may improve resource usage or stability, yet it will not necessarily reduce total pipeline completion time. Optimizing a job on the critical path usually has a more direct impact.

## 4. Using `needs` to Express Real Prerequisites

The `needs` key lets a job be scheduled as soon as the listed jobs finish, instead of waiting for every job in the previous stage. Consequently, the pipeline can run according to a DAG while keeping stage names to organize and display groups of tasks.

The following example implements the graph from the section above:

```yaml
stages:
  - build
  - test
  - package
  - deploy

default:
  image: node:22-alpine

compile_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

unit_tests:
  stage: test
  needs: []
  script:
    - npm ci
    - npm test

lint:
  stage: test
  needs: []
  script:
    - npm ci
    - npm run lint

package_app:
  stage: package
  needs:
    - job: compile_app
      artifacts: true
  script:
    - tar -czf release.tar.gz dist/
  artifacts:
    paths:
      - release.tar.gz
    expire_in: 1 week

deploy_app:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
    - job: unit_tests
      artifacts: false
    - job: lint
      artifacts: false
  script:
    - ./scripts/deploy.sh release.tar.gz
```

The example assumes the repository has `npm run build`, `npm test`, `npm run lint`, and an appropriate deployment script. The test and lint steps in the example inspect source code and therefore use `needs: []` to run independently from the start. If integration tests or another verification step need compiled output, replace `needs: []` with a dependency on `compile_app` and set `artifacts: true` to receive the `dist/` directory. Substitute the image, commands, and tools to match your actual application.

Key relationships:

- `unit_tests` and `lint` do not depend on build output, so `needs: []` allows them to start as soon as the pipeline is created.
- `package_app` needs the `dist/` directory created by `compile_app`, so it downloads the artifact via `artifacts: true`.
- `deploy_app` needs the `release.tar.gz` package from `package_app`, while also waiting for `unit_tests` and `lint` to succeed. The two check jobs do not need to transfer files, so `artifacts: false` is set.

As soon as the pipeline is created, `unit_tests` and `lint` can run alongside `compile_app`. When compilation finishes, `package_app` starts without waiting for the two check steps. `deploy_app` starts only when all three prerequisites complete. This cuts wait time between stages while preserving pre-deployment test conditions.

## 5. Managing Artifacts When Using `needs`

An artifact is output saved by a job for downloading or passing to another job. When a job uses `needs`, GitLab downloads artifacts by default from the jobs listed in `needs`. You can control this behavior using the `artifacts` attribute on each entry:

```yaml
needs:
  - job: build_app
    artifacts: true
  - job: unit_tests
    artifacts: false
```

In this example, the job receives artifacts from `build_app`, yet only waits for `unit_tests` to finish without downloading the test job's artifacts. If artifacts from a prerequisite are not needed, set `artifacts: false` to avoid unnecessary file transfers and reduce download time.

When a job uses `needs`, explicitly declare all jobs it must wait for and the artifacts it needs to receive. Do not rely on assuming it will automatically download artifacts from every job in previous stages as in default stage-based behavior.

Do not combine `needs` and `dependencies` in the same job. Use `needs` to represent DAG relationships and select artifacts to download on each `needs` entry.

## 6. Special Cases of `needs`

### Jobs with No Prerequisites: `needs: []`

If a job is completely independent, you can use an empty list:

```yaml
static_docs_check:
  stage: test
  needs: []
  script:
    - ./scripts/check-docs.sh
```

This job can start as soon as the pipeline is created without waiting for the previous stage; it also does not automatically download artifacts from earlier jobs. Only use this approach if the task genuinely requires no outputs or conditions from other jobs. If the script needs files produced by a build, declare the corresponding prerequisite in `needs` and enable artifact downloads for the file-providing job.

### Prerequisites That Appear Only in Certain Pipelines: `optional`

If a job is added to a pipeline by `rules` and sometimes does not exist, a dependent job can use `optional: true`:

```yaml
deploy_preview:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
    - job: collect_preview_metadata
      optional: true
      artifacts: false
  script:
    - ./scripts/deploy-preview.sh release.tar.gz
```

`optional: true` allows the pipeline to be created when `collect_preview_metadata` is not added to the pipeline. If that job is present, `deploy_preview` still waits for it. `package_app` remains a required prerequisite and supplies the release package. Only mark a dependency optional when its absence is valid by design. Do not use `optional` to skip mandatory tests or security checks.

## 7. When Should You Keep a Stage Barrier?

Not every stage barrier is wasteful. There are checkpoints where waiting for an entire group of checks to finish before proceeding is necessary, such as:

- Packaging a release only after all unit tests and integration tests pass.
- Deploying only after security scans, license checks, and acceptance tests finish.
- Running migrations or releasing only after a manual approval step has been performed.
- Limiting load on integration systems or shared environments by intentionally running sequentially.

Preserve prerequisites that express business conditions or risk controls. You can use `needs` to skip waiting for unrelated jobs, yet do not drop quality-protecting edges merely to make a pipeline faster.

## 8. How to Find Unnecessary Serialization Points

When a pipeline takes a long time, inspect the pipeline graph and each job's duration to spot waiting intervals:

1. Identify the longest job and the jobs along the prerequisite chain leading to deployment or the final output.
2. Compare the moment a job actually needs to start with the moment the previous stage finishes.
3. Check whether the job is waiting for the entire stage or only a few prerequisites.
4. If the job only needs specific outputs, consider declaring `needs` for those exact jobs.
5. Evaluate artifacts: download only required files and set `artifacts: false` for prerequisites used solely for ordering synchronization.
6. Rerun the pipeline and compare duration, runner queue wait time, test results, and output correctness.

Do not compare total duration from just a single run. Job duration varies with cache, runner load, network, and the size of source code changes. Inspect multiple representative runs and compare pipelines of the same type, such as the same branch and runner type.

### Common Errors

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Job still waits until previous stage finishes | Job has not declared `needs`, or a declared dependency has not completed | Check the pipeline graph and actual prerequisite list |
| Pipeline fails to be created because `needs` references a non-existent job | Referenced job was excluded by `rules` or is created only for certain pipeline types | Align job creation conditions or use `optional: true` when absence is valid |
| Output file is missing in dependent job | Artifact was not created, path is wrong, or `needs` entry sets `artifacts: false` | Check `artifacts:paths`, upload/download logs, and set `artifacts: true` when needed |
| Job runs early before mandatory tests finish | Missing `needs` edge from test job to release job | Add mandatory prerequisites to the release job's `needs` |
| Pipeline has many parallel jobs yet is no faster | Runners lack concurrency or queue/dependency download time dominates | Check runner limits, cache, images, and wait times |
| Dependency configuration is complex and hard to maintain | Too many unnecessary edges declared or `needs` does not follow actual data relationships | Simplify the graph, name jobs clearly, and document reasons for key prerequisites |

## Completion Checklist

- [ ] Can distinguish a stage barrier from a dependency between two jobs.
- [ ] Can read a DAG and identify each job's prerequisites.
- [ ] Can calculate the critical path from job durations.
- [ ] Uses `needs` to let independent work run earlier.
- [ ] Chooses `artifacts: true` or `artifacts: false` according to data needs.
- [ ] Uses `needs: []` and `optional: true` in the right scenarios.
- [ ] Preserves all prerequisites needed for testing, security, and pre-release approval.

Once you model the critical path and real prerequisites, you can structure pipelines so independent jobs run in parallel, dependent jobs start at the right time, and quality gates remain intact.
