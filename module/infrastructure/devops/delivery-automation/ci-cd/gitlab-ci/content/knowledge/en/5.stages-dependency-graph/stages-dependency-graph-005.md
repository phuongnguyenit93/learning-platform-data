# `needs:artifacts` and `dependencies` in Artifact Transfer Flows

This lesson belongs to the **Stages and Dependency Graph** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides GitLab CI/CD pipeline design using .gitlab-ci.yml, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

In a pipeline, each job typically runs in its own environment. Files created by a build job do not automatically appear in subsequent test or packaging jobs. GitLab CI/CD provides **artifacts** to store and pass outputs between jobs. Two commonly used mechanisms for selecting which artifacts to receive are **dependencies** and **needs:artifacts**. Understanding both mechanisms helps a pipeline pass the right deliverables, avoid downloading redundant files, and structure an appropriate execution flow.

After this lesson, you will be able to:

- Explain how artifacts are created and passed between jobs.
- Distinguish the execution-ordering role of `needs` from the artifact-selection role of `needs:artifacts`.
- Use `dependencies` to restrict downloaded artifacts in a stage-ordered pipeline.
- Choose between `needs:artifacts` and `dependencies` based on pipeline structure.
- Design a build → test → package flow with input control and troubleshoot common artifact errors.

## 1. Artifacts Are Deliverables Passed Between Jobs

Jobs run on a runner and have their own working directory. When a job finishes, files created in that job's workspace do not by default exist in another job's workspace. If a later job needs to use that output, the producing job must declare an artifact so GitLab stores and provides it to subsequent jobs.

For example, the `build_app` job compiles the application and produces the `dist/` directory. The `unit_test` job needs this directory to test, and the `package_app` job needs it to create a release package. The `artifacts` configuration specifies which paths to save:

~~~yaml
build_app:
  stage: build
  script:
    - ./build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

`artifacts:paths` specifies files or directories relative to the project's working directory to save after the job. `expire_in` sets the artifact retention period. If no explicit expiration is declared, GitLab applies the instance or project default artifact retention policy. Artifacts can be downloaded from the job page or downloaded by other jobs according to configuration.

When a job consumes an artifact, the runner downloads the artifact into that job's workspace before running the script. For example, if the artifact contains `dist/app.bin`, a later job can read the file at `dist/app.bin` after the artifact is downloaded successfully.

### Artifacts vs. Cache

Artifacts and cache can both transfer data between job runs, but their purposes differ:

| Mechanism | Primary Purpose | Examples |
|---|---|---|
| artifacts | Save a job's output for download, inspection, or passing to other jobs. | Build packages, test reports, binary files, frontend bundles. |
| cache | Reuse data to reduce execution time in subsequent runs. | Dependency directories for npm, Maven, or Gradle. |

An artifact is the output of a specific run and is typically a deterministic input for the next step. A cache is a performance optimization; a cache may be absent or refreshed and the pipeline must still run properly. Do not use cache in place of artifacts when you need to guarantee the packaging job receives the exact deliverable created by the build job.

## 2. Stages and `dependencies`: Keeping a Phase-by-Phase Flow

In a traditionally stage-organized pipeline, GitLab runs jobs in a stage after required jobs in the previous stage finish. By default, a job can download artifacts from jobs in earlier stages. When a pipeline has multiple jobs producing artifacts, a consuming job may download more data than necessary.

`dependencies` lets you specify which jobs in earlier stages the current job needs to download artifacts from. This keyword **controls only artifact downloading**; it does not change stage-based execution order.

~~~yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./build.sh
  artifacts:
    paths:
      - dist/

unit_test:
  stage: test
  dependencies:
    - build_app
  script:
    - ./test.sh dist/

package_app:
  stage: package
  dependencies:
    - build_app
  script:
    - mkdir -p release
    - cp -R dist release/app
    - tar -czf app.tar.gz release/
  artifacts:
    paths:
      - app.tar.gz
~~~

In this example:

- `build_app` creates `dist/` and saves that directory as an artifact.
- `unit_test` belongs to the `test` stage, downloads artifacts only from `build_app`, and then tests the output in `dist/`.
- `package_app` belongs to the `package` stage, and also downloads artifacts only from `build_app` to produce `app.tar.gz`.
- `dependencies` does not make `package_app` run earlier. The job still obeys stage ordering: it must wait for the `test` stage to finish per pipeline rules before starting the `package` stage.

If `dependencies` is omitted, a job downloads artifacts from jobs in earlier stages by default. If a list is declared, GitLab downloads artifacts only from the listed jobs. If no artifacts are needed, an empty list can be used:

~~~yaml
lint:
  stage: test
  dependencies: []
  script:
    - ./lint.sh
~~~

`dependencies: []` prevents the job from downloading artifacts from previous stages, while the job still waits for the previous stage under normal execution order. This is useful for lint or configuration check jobs that do not need build outputs.

`dependencies` should reference only jobs in earlier stages. Do not use it to create a dependency between two jobs in the same stage or to alter execution order. If the goal is to organize scheduling based on dependencies between jobs, look at `needs`.

## 3. `needs` Creates a Dependency Graph Between Jobs

`needs` declares the jobs that the current job must wait for. When using `needs`, GitLab can schedule jobs according to a dependency graph (DAG), rather than forcing a wait for the entire previous stage to finish.

For example, a pipeline has two independent build branches:

~~~yaml
stages:
  - build
  - test
  - package

build_api:
  stage: build
  script:
    - ./build-api.sh
  artifacts:
    paths:
      - dist/api/

build_web:
  stage: build
  script:
    - ./build-web.sh
  artifacts:
    paths:
      - dist/web/

test_api:
  stage: test
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./test-api.sh dist/api/

test_web:
  stage: test
  needs:
    - job: build_web
      artifacts: true
  script:
    - ./test-web.sh dist/web/
~~~

`test_api` can start as soon as `build_api` finishes successfully, even while `build_web` is still running. Similarly, `test_web` only needs to wait for `build_web`. The test jobs do not have to wait for all jobs in the `build` stage to finish as in a purely stage-organized pipeline.

When a job declares `needs`, this list defines the jobs it depends on. The job can start once the listed jobs finish successfully (or according to each job's status policy). Jobs not listed in `needs` do not automatically become waiting conditions for that job.

`needs` also affects artifact downloading: a job downloads artifacts only from jobs listed in `needs`, with the `artifacts` option determining whether to download them. This is why `needs` and `needs:artifacts` should be read together.

## 4. `needs:artifacts` Selects Artifacts from Dependent Jobs

Each entry in a `needs` list can declare `artifacts: true` or `artifacts: false`:

~~~yaml
package_release:
  stage: package
  needs:
    - job: build_api
      artifacts: true
    - job: build_web
      artifacts: true
    - job: test_api
      artifacts: false
    - job: test_web
      artifacts: false
  script:
    - mkdir -p release
    - cp -R dist/api release/api
    - cp -R dist/web release/web
    - tar -czf release.tar.gz release/
  artifacts:
    paths:
      - release.tar.gz
~~~

GitLab processes this list in two respects:

- `job` defines the dependency relationship. `package_release` must wait for the listed jobs to finish according to pipeline rules.
- `artifacts: true` enables downloading that job's artifacts into the current workspace. `artifacts: false` keeps the dependency relationship without downloading artifacts from that job.

In this example, `package_release` needs the build outputs of `build_api` and `build_web`, so both entries enable `artifacts: true`. It also requires successful completion of `test_api` and `test_web` before packaging, yet does not need to download artifacts from the test jobs, so those two entries set `artifacts: false`.

When using the `needs` syntax with `job`, the `artifacts` value defaults to `true` if omitted. You can write the shorthand `needs: [build_api, build_web]` when you only need to depend on and download default artifacts from those jobs. The long form helps readers clearly see which jobs supply deliverables and which are completion conditions only.

### Distinguishing `needs` from `needs:artifacts`

Do not view `needs:artifacts` as an independent scheduling mechanism. `needs` creates dependency edges in the graph; the `artifacts` option on each edge controls file transfer:

| Configuration | Must Job Wait for Source Job? | Are Artifacts from Source Job Downloaded? |
|---|---:|---:|
| `needs: - job: build_app` | Yes | Yes, by default |
| `needs: - job: build_app` with `artifacts: true` | Yes | Yes |
| `needs: - job: build_app` with `artifacts: false` | Yes | No |
| No `needs` pointing to `build_app` | Does not create wait relationship via `needs` | Does not download artifacts via `needs` list |

If `artifacts: false`, the job still waits for the source job. This option does not mean skipping tests or removing the dependency relationship; it only disables downloading the source job's artifacts.

## 5. Combining a Dependency Graph with Artifact Transfer Flow

Consider a pipeline with two components: API and Web. The two build jobs run in parallel. Each test job needs its corresponding artifact. The packaging job runs only when both test branches finish, while receiving both build outputs to produce the release package.

~~~mermaid
flowchart TD
    A[build_api] -->|artifact: dist/api| C[test_api]
    B[build_web] -->|artifact: dist/web| D[test_web]
    A -->|artifact: true| E[package_release]
    B -->|artifact: true| E
    C -->|needs, artifacts: false| E
    D -->|needs, artifacts: false| E
~~~

This flow has four characteristics:

1. `build_api` and `build_web` are independent and can run in parallel.
2. `test_api` needs artifacts from `build_api`; `test_web` needs artifacts from `build_web`.
3. `package_release` must wait for both build jobs and both test jobs. It downloads artifacts only from the two build jobs.
4. Once packaging finishes, `package_release` can publish `release.tar.gz` as an artifact for users or subsequent jobs.

This is a suitable use case for `needs:artifacts` because the pipeline wants to leverage a DAG to cut wait time while transferring only the deliverables actually needed.

### When to Use `dependencies` vs. When to Use `needs:artifacts`?

| Requirement | Suitable Choice | Reason |
|---|---|---|
| Pipeline runs in stage order and only needs to pick artifacts from a few jobs in earlier stages. | `dependencies` | Selects artifact sources without changing stage order. |
| Want a job to start as soon as specific input jobs finish, without waiting for the entire previous stage. | `needs` | Builds a dependency graph and enables earlier scheduling. |
| Want both to create dependency relationships and to choose which jobs pass artifacts. | `needs:artifacts` | Combines waiting conditions with artifact selection per source job. |
| Job needs no artifacts from earlier stages and still uses stage ordering. | `dependencies: []` | Disables artifact downloads without changing the run schedule. |
| Job uses `needs` and only needs to wait for a job without its files. | `needs` with `artifacts: false` | Preserves the completion condition without transferring data. |

Do not declare `needs` and `dependencies` simultaneously in the same job. These two mechanisms describe two different ways of organizing artifact flows; GitLab recommends not combining them. Choose the approach that matches the job's scheduling model.

## 6. Common Errors When Passing Artifacts

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Downstream job reports build directory or file not found. | Source job did not declare `artifacts:paths`, path is wrong, or consuming job did not download artifacts from that source. | Open the source job, inspect actual files and the artifact upload section; compare `dependencies` or `needs:artifacts`. |
| Job using `needs` runs yet lacks required files. | `needs` entry sets `artifacts: false`, or the artifact-producing job is not in the `needs` list. | Check each `needs` entry and its `artifacts` value. |
| Job does not start even though one build job is done. | Job still depends on other jobs in `needs`, or a required job has not finished/failed. | Read the `needs` list and the status of each source job. |
| Packaging job downloads many unnecessary files. | Stage-based job does not restrict sources with `dependencies`, or `needs` list includes more artifact sources than needed. | List the exact inputs required; narrow `dependencies` or set `artifacts: false` on wait-only edges. |
| Job reports artifact does not exist or expired. | Artifact passed its retention period, was deleted, or failed to upload. | Check `expire_in`, source job status, and artifact upload logs. |
| Job needs artifact but receives an unexpected version of the deliverable. | Selected source job or pipeline does not match the commit, or multiple jobs produce files at the same path. | Compare pipeline ID, commit SHA, source job, and artifact directory structure. |

Several practices help prevent errors:

- Name output directories clearly, such as `dist/api/`, `dist/web/`, `reports/`, and `release/`.
- Declare paths accurately in `artifacts:paths`; verify they are relative to the project's working directory.
- Pass only the artifacts required by the consuming job. This reduces download time and avoids overwriting unrelated files.
- Use `artifacts:expire_in` appropriate to the required retention period and when downstream jobs run.
- Cross-check the commit SHA when investigating to ensure artifacts belong to the right source code version.
- Do not rely on cache to transfer mandatory deliverables between jobs.

## 7. Notes When Designing `needs`

`needs` alters the execution graph, so every genuinely required condition must be declared:

- If a packaging job must wait for successful tests, include the test jobs in `needs`, even when no artifacts from the test jobs are needed. Use `artifacts: false` if only the completion condition is required.
- If only build jobs are placed in `needs`, the packaging job may start after the build finishes without waiting for unlisted test jobs. This can create an unsafe release flow.
- If a job requires artifacts, it must declare the producing job in `needs` and enable `artifacts: true` (or rely on the default `true`). Do not assume artifacts from every job in earlier stages will be downloaded automatically as in a pipeline without `needs`.
- `needs` creates waiting and artifact-download relationships within the same pipeline. If you need to retrieve artifacts from another pipeline or project, look into dedicated mechanisms such as `needs:project` or `needs:pipeline:job` and their respective limitations; these are outside the scope of this lab.
- A job referenced in `needs` must be present in the pipeline. If `rules` prevent a source job from being created, design appropriate conditions or investigate the `optional` option for dependencies that may be absent.

When a job has `needs`, do not rely on stages as the sole synchronization barrier. The dependency graph becomes the basis for determining when a job can run. Explicitly represent all required success conditions before packaging or deploying.

## 8. Process for Designing and Verifying Artifact Flows

When building a pipeline for a software product, follow this sequence:

1. **List outputs:** Identify which jobs create binaries, bundles, reports, or installer packages; specify paths and consuming jobs.
2. **Declare artifacts at the source:** Use `artifacts:paths` to save the right outputs. Choose an `expire_in` matching how long the pipeline needs the artifacts.
3. **Choose the execution model:** If you need to wait for an entire stage, keep stage order; if you want a job to start as soon as specific inputs are ready, design `needs`.
4. **Select artifact sources:** For stage-based pipelines, use `dependencies` to limit sources; for a DAG, use `needs:artifacts` to select sources on each edge.
5. **Declare test conditions:** Ensure package or deploy jobs wait for mandatory test jobs. You can set `artifacts: false` on test jobs if their reports are not needed in the packaging step.
6. **Check logs and workspace:** Confirm the consuming job downloads the artifacts, paths are present, and build/package commands use the right files.
7. **Verify the final deliverable:** Check the final artifact, filename, contents, and source commit before releasing.

When a pipeline fails, determine whether the error occurred during artifact creation, upload, download, or script usage. These four steps show distinct signs in the logs, so isolating the right stage saves investigation time.

## 9. Self-Check

**Scenario 1:** The `package_app` job runs by stage and only needs the artifact from `build_app`. You want the job to still wait for the entire previous stage while downloading only one artifact. What should you use?

Answer: Use `dependencies: [build_app]`. `dependencies` restricts downloaded artifacts while preserving stage-based execution order.

**Scenario 2:** `package_release` must wait for `build_api`, `build_web`, `test_api`, and `test_web`, yet only needs to download files from the two build jobs. What is the appropriate configuration?

Answer: Use `needs` with all four jobs; set `artifacts: true` for `build_api` and `build_web`, and `artifacts: false` for `test_api` and `test_web`.

**Scenario 3:** Does a job with `dependencies: []` start immediately when the pipeline is created?

Answer: No. This configuration only disables downloading artifacts from previous stages. The job still follows stage order.

**Scenario 4:** A job uses `needs` and declares `artifacts: false` for `build_app`. Must the job still wait for `build_app` to finish?

Answer: Yes. `needs` still creates a dependency relationship; `artifacts: false` only prevents downloading artifacts.

**Scenario 5:** The `package_release` job only declares `needs` pointing to the two build jobs, while test jobs are not in the list. Can you assume packaging will wait for tests to finish because tests are in an earlier stage?

Answer: You should not assume that. A job using `needs` can run according to the dependency graph once the listed jobs complete. If testing is a mandatory condition, include the test jobs in `needs`, even with `artifacts: false`.

Once you distinguish scheduling relationships from artifact transfer relationships, you can design pipelines that both run efficiently and guarantee that packaging jobs receive the right deliverables and proceed only after mandatory test steps. This is the foundation for extending the dependency graph to release and deployment steps in GitLab CI/CD.
