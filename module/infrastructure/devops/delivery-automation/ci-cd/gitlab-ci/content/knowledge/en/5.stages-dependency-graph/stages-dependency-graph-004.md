# Distinguishing Execution Dependencies from Artifact Downloads

## Objectives

After this lesson, you can distinguish two common relationships in `.gitlab-ci.yml`: the relationship that determines when a job is allowed to run and the relationship that determines where a job receives artifacts from. You will know when to use `dependencies`, when to use `needs`, and how to configure jobs so they wait only for the tasks actually needed.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines from jobs, stages, rules, and runners to building, testing, packaging, and deployment. When a pipeline has many jobs, properly understanding the execution graph and artifact transfer flow helps shorten wait times while preserving all quality gates before release.

## Two Different Questions in a Pipeline

When a job needs output produced by another job, identify two things separately:

- **Which jobs must this job wait for to complete?** This is the execution relationship. It determines when the job can start.
- **Which files does this job need to receive from other jobs?** This is the artifact transfer relationship. It determines which outputs GitLab downloads into the job's workspace.

These two relationships are related but not synonymous. A job may need to wait for another job without downloading that job's artifacts. Conversely, when downloading artifacts, a job receives saved output files from the job that produced them; file transfer is not the sole meaning of an execution relationship.

## Stages Establish the Basic Execution Order

GitLab divides a pipeline into stages according to the order in `stages`. If a job does not declare `needs`, GitLab processes stages sequentially: jobs in a later stage normally wait for all required jobs in previous stages to complete successfully or be handled under the `allow_failure` policy.

For example, a pipeline has three stages:

```yaml
stages:
  - build
  - test
  - package
```

```mermaid
flowchart LR
    A[Stage build] --> B[Stage test]
    B --> C[Stage package]
```

In this model, `package` must wait for the `test` stage to complete. If the `test` stage has multiple jobs, one slow test job can hold up the entire `package` stage, even if the package job only needs the result of one specific test job.

## `dependencies` Selects Which Artifacts to Download

In a pipeline using standard stage order, the `dependencies` keyword specifies which jobs in earlier stages the current job will download artifacts from. It does not create an execution dependency path and does not alter stage ordering.

Suppose `build_app` creates the `dist/` directory, while `unit_test` runs source code tests. The `package_app` job needs the `dist/` directory to create a package. We can write:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - mkdir -p dist
    - printf 'Build %s\n' "$CI_COMMIT_SHORT_SHA" > dist/build-info.txt
  artifacts:
    paths:
      - dist/

unit_test:
  stage: test
  script:
    - npm ci
    - npm test

package_app:
  stage: package
  dependencies:
    - build_app
  script:
    - tar -czf app.tar.gz dist/
  artifacts:
    paths:
      - app.tar.gz
```

In this example:

- `build_app` runs in the `build` stage and saves `dist/` as an artifact.
- `unit_test` runs in the `test` stage. This job does not need artifacts from `build_app` if the test suite operates directly on the source code.
- `package_app` runs in the `package` stage. `dependencies: - build_app` instructs GitLab to download `build_app`'s artifacts into the workspace for the `tar` command to use.

Even though it only downloads artifacts from `build_app`, `package_app` still follows stage order. It must wait for the `test` stage to finish; `dependencies` does not allow packaging to start early while `unit_test` is still running.

If `dependencies` is not declared, a job normally downloads artifacts from all jobs in earlier stages. If you only need artifacts from a few jobs, list those jobs explicitly. If a job needs no artifacts, you can use `dependencies: []` to disable downloading artifacts from earlier stages.

```yaml
package_without_artifacts:
  stage: package
  dependencies: []
  script:
    - echo "No need to download artifacts from previous stages"
```

Point to remember: `dependencies` answers the question "where to download artifacts from?". It does not answer the question "which jobs must be awaited to start?".

## `needs` Creates Execution Relationships in a DAG

The `needs` keyword declares the jobs that the current job depends on in order to be allowed to run. When the listed jobs finish, the current job can start immediately, even if other jobs in the previous stage are still running. This organization creates a directed acyclic dependency graph (DAG — Directed Acyclic Graph) instead of forcing a wait for the entire previous stage.

With `needs`, GitLab can also download artifacts from the listed jobs. Each `needs` entry has an `artifacts` attribute to control file transfer:

- `artifacts: true` requests downloading artifacts from the listed job. This is the default value if omitted.
- `artifacts: false` keeps the execution wait relationship, without downloading artifacts from that job.

The example below has two jobs in the `test` stage: `unit_test` and `slow_lint`. The `package_app` job only needs to wait for `build_app` and `unit_test`; it needs artifacts from `build_app`, but does not need artifacts from `unit_test`.

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - mkdir -p dist
    - printf 'Build %s\n' "$CI_COMMIT_SHORT_SHA" > dist/build-info.txt
  artifacts:
    paths:
      - dist/

unit_test:
  stage: test
  script:
    - npm ci
    - npm test

slow_lint:
  stage: test
  script:
    - npm ci
    - npm run lint

package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_test
      artifacts: false
  script:
    - tar -czf app.tar.gz dist/
  artifacts:
    paths:
      - app.tar.gz
```

Dependency graph for the example:

```mermaid
flowchart LR
    A[build_app] -->|needs| C[package_app]
    A -.->|Download artifact dist/| C
    B[unit_test] -->|needs| C
    D[slow_lint]
```

Once `build_app` and `unit_test` finish, `package_app` can start without waiting for `slow_lint`. The `dist/` artifact is downloaded from `build_app` because that entry sets `artifacts: true`. `unit_test` remains an execution condition, but its artifacts are not downloaded because `artifacts: false` is set.

This is a key distinction: `needs` both describes which jobs must be awaited and allows selecting artifacts from those jobs. A job not in the `needs` list does not automatically become a waiting condition for the current job.

In the example, `slow_lint` was intentionally omitted from `needs` to illustrate early execution. If linting is a mandatory condition before packaging or releasing, add it to the `needs` list:

```yaml
package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_test
      artifacts: false
    - job: slow_lint
      artifacts: false
```

Then `package_app` starts only after all three listed jobs finish. Include all mandatory checks in the dependency graph of release jobs to avoid bypassing a quality gate.

## Comparing `dependencies` and `needs`

| Criterion | `dependencies` | `needs` |
| --- | --- | --- |
| Primary purpose | Select artifacts to download from jobs in earlier stages. | Declare jobs to wait for and build a DAG execution flow. |
| Changes start timing | No. Jobs still follow stage ordering. | Yes. Jobs can run when jobs in `needs` finish, without waiting for every job in the previous stage. |
| Artifact download control | List jobs to download from; `dependencies: []` disables artifact downloads. | Each entry uses `artifacts: true/false`; defaults to `true`. |
| Reference scope | Jobs in earlier stages. | Jobs in the same pipeline in the same or earlier stages, subject to GitLab configuration limits. |
| When suitable | Stage-based pipelines that only need to restrict transferred artifacts. | Pipelines capable of parallel execution that need jobs to start as soon as specific dependencies finish. |

Choose the keyword based on the job's needs. If you only need to limit downloaded files in a sequential pipeline, `dependencies` is usually sufficient. If you need to change run timing and create specific wait relationships, use `needs`; use the `artifacts` attribute on each entry to decide whether to download files.

**Do not combine `needs` and `dependencies` in the same job.** Once a job uses `needs`, configure artifact reception directly within each `needs` entry using `artifacts: true` or `artifacts: false`.

## How to Read the Graph and Troubleshoot

When a pipeline runs, open the pipeline details page to observe jobs and statuses. With standard stage configuration, look at the stage order and identify which job is holding up the next stage. With `needs` configuration, inspect the job's dependency list to see which jobs it is waiting on.

| Symptom | How to Check |
| --- | --- |
| Package job waits for a very slow test job despite already having the build artifact | If using standard stages, package must wait for the test stage to finish. To run early, design `needs` with the exact required jobs. |
| Package job runs but cannot find the build directory | Check whether the artifact-producing job properly declares `artifacts:paths`; check whether `dependencies` or `needs:artifacts` selects the producing job. |
| Job downloads many unnecessary files | Narrow down the `dependencies` list, or set `artifacts: false` for `needs` entries that only require a wait relationship. |
| Release job runs before mandatory checks finish | Inspect the `needs` list; add mandatory check jobs to the dependency graph. |
| Job does not start even though one dependency is done | Check the remaining jobs in `needs`; the current job must wait for all listed jobs. Also check pipeline status and runners. |

If a job has `needs` yet lacks artifacts from another job, check whether the artifact-producing job is listed in `needs` and has `artifacts` enabled. If using `dependencies`, make sure the artifact-producing job is in an earlier stage and the job name is spelled accurately.

`needs: []` is a special case: the job declares no execution dependencies and can start as soon as the pipeline is created, without waiting for earlier stages. Only use this when the work is truly independent of other jobs' results.

## Hands-On Practice

1. Create a pipeline with `build`, `test`, and `package` stages; have `build_app` save `dist/` as an artifact.
2. Use `dependencies: [build_app]` for `package_app`; observe that the package job still waits for the `test` stage to finish even though it only downloads artifacts from `build_app`.
3. Add two jobs to the `test` stage: a fast test job and a slow check job. Switch `package_app` to use `needs` with `build_app` and the fast test job.
4. Observe that packaging can start before the slow check finishes. Try setting `artifacts: false` for the test job to confirm packaging still waits for that job without downloading its artifacts.
5. If the slow check job is a mandatory quality gate, add this job to `needs` and confirm packaging waits for all required conditions.

Through this exercise, you will clearly see that job execution timing and artifact transfer are two separate configuration decisions. Properly combining stages, `needs`, and artifact settings enables pipelines to run efficiently in parallel while preserving all test steps and release conditions.
