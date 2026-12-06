# Jobs That Do Not Wait Using Empty `needs`

Normally, GitLab CI/CD runs a pipeline in stage order: a job in a later stage starts only when required jobs in the previous stage finish successfully. However, there are tasks independent of build or test results. If they do not need to wait for any other job, we can declare `needs: []` so GitLab allows them to start as soon as the pipeline is created and a suitable runner is available.

This lesson belongs to the **Stages and Dependency Graph** chapter of the **Hands-On GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. Learners will understand how `needs: []` removes dependencies on previous stages, distinguish it from stage-ordered jobs and jobs using a regular `needs` list, and recognize its impact on artifacts and safe pipeline design.

## 1. How Pipelines Run in Default Stage Order

When `.gitlab-ci.yml` declares stages, GitLab groups jobs by stage and orchestrates them in the declared order. If a job has no custom dependency configuration, jobs in later stages wait for required jobs in earlier stages to complete successfully.

Example:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - echo "Build application"

unit_tests:
  stage: test
  script:
    - echo "Run unit tests"

package_app:
  stage: package
  script:
    - echo "Package application"
```

Default execution flow:

1. GitLab creates the pipeline and queues `build_app`.
2. When `build_app` completes successfully, `unit_tests` can start.
3. When required jobs in the `test` stage complete successfully, `package_app` can start.

If there are multiple jobs in the same stage, they can run in parallel when runners and resources permit. Later stages still wait for required jobs of the previous stage to finish.

Stage-based execution is easy to read and fits simple sequential pipelines. Yet sometimes there is a job that only reads source code, checks metadata, or validates repository conventions. That job does not need build files, artifacts, or test results. Waiting for the entire previous stage to finish adds unnecessary wait time.

## 2. Meaning of `needs: []`

Declaring `needs: []` means the job does not depend on any other job in the pipeline. GitLab can schedule the job as soon as the pipeline is created, regardless of which stage the job is placed in.

Example:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - echo "Build application"

unit_tests:
  stage: test
  script:
    - echo "Run unit tests"

repository_check:
  stage: package
  needs: []
  script:
    - echo "Check repository metadata and rules"
```

In this example, `repository_check` is placed in the `package` stage yet does not need to wait for `build_app` or `unit_tests`. The job can start at the same time as `build_app`, provided GitLab has created the pipeline, the job is included in the pipeline according to configuration conditions, and a matching runner is available to pick it up.

This shows that stages still serve to group jobs and display the pipeline, whereas for a job using `needs: []`, stage order is no longer a waiting condition. A job's dependency graph determines who it must wait for.

### What `needs: []` Does Not Do

`needs: []` does not:

- Skip syntax validation and pipeline creation.
- Force the job to run if `rules` or `workflow: rules` do not include it in the pipeline.
- Provision a runner or guarantee an available runner.
- Make the script succeed; the script's exit code still determines the job outcome.
- Automatically fetch artifacts from earlier build or test jobs.

The job still needs a runner, permissions, and required variables. If no matching runner is available or runners are busy, the job may remain in the pending state even with no dependencies.

## 3. Comparing Three Ways to Declare Dependencies

We can distinguish three common cases:

| Configuration | Start Condition | Purpose |
|---|---|---|
| No `needs` declared | Follows default stage order | Sequential pipeline; job waits for previous stage |
| `needs: []` | Waits for no jobs; can run as soon as pipeline is created | Job independent of other steps |
| `needs: [build_app]` or a job list | Waits for the listed jobs to finish | Creates a DAG flow, waiting only for inputs actually needed |

Example using a `needs` list:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

unit_tests:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - ./ci/test-built-app.sh

package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
      artifacts: false
  script:
    - ./ci/package.sh
```

`unit_tests` only needs to wait for `build_app` and receives its artifact. `package_app` waits for both build and tests, while downloading artifacts only from `build_app`. Other jobs in previous stages do not automatically become dependencies of a job that uses `needs`.

With `needs: []`, the dependency list is completely empty. The job does not wait for build or test jobs and does not receive artifacts from them via the `needs` mechanism. Therefore, use an empty declaration only when the script can genuinely run independently.

## 4. How Does Empty `needs` Affect Artifacts?

This is an important point to watch when switching a job from default stage ordering to `needs: []`.

When a job does not declare `needs`, GitLab downloads artifacts from jobs in earlier stages by default, provided artifacts were created and have not expired. When a job declares `needs`, GitLab downloads artifacts only from jobs listed in `needs` that are configured to provide artifacts. With an empty list, no source jobs are listed, so the job receives no artifacts from earlier jobs through this mechanism.

Example:

```yaml
stages:
  - build
  - test

build_app:
  stage: build
  script:
    - mkdir -p dist
    - echo "Application content" > dist/app.txt
  artifacts:
    paths:
      - dist/

check_repository:
  stage: test
  needs: []
  script:
    - echo "Check repository structure"
    - test -f .gitlab-ci.yml

test_built_app:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - test -f dist/app.txt
    - echo "Build artifact received"
```

`check_repository` only inspects configuration files in the repository, so it needs no artifacts. It can run immediately and does not download `build_app` artifacts.

`test_built_app` needs the `dist/app.txt` file produced by `build_app`, so it must declare `needs` pointing to the artifact-producing job with artifact download enabled. If you change this job to `needs: []`, `dist/app.txt` will not be provided by the build job and the file check will fail.

When a job needs output data from another job, declare the dependency explicitly. Do not use `needs: []` merely because you want a job to start earlier if the work actually still requires artifacts or results from a previous step.

## 5. Observing the Dependency Graph

Suppose a pipeline has four jobs:

- `build_app` creates application artifacts.
- `repository_check` checks repository metadata and has `needs: []`.
- `unit_tests` needs artifacts from `build_app`.
- `package_app` requires a successful build and completed unit tests.

Dependency graph:

```mermaid
flowchart TD
    A[Pipeline created] --> B[repository_check<br/>needs: []]
    A --> C[build_app]
    C --> D[unit_tests<br/>needs: build_app]
    C --> E[package_app<br/>needs: build_app and unit_tests]
    D --> E
```

`repository_check` can run in parallel with `build_app`. `unit_tests` starts only once the build finishes and artifacts are provided. `package_app` waits for its declared inputs.

The graph helps answer a key question: whose results does a job need in order to work? If the answer is no job, `needs: []` may be appropriate. If it needs an artifact or test result, declare the source job in `needs`.

## 6. When Should You Use `needs: []`?

`needs: []` is useful when a job is truly independent of other jobs. Suitable use cases include:

- Checking formatting or syntax of configuration files stored in the repository.
- Checking metadata, branch names, commit conventions, or directory structure.
- Running a quick check that only requires the checked-out source code.
- Generating informational reports that do not require build artifacts.
- Checking documentation or licenses without needing compiled deliverables.

Example of a quick check job:

```yaml
stages:
  - build
  - test

build_app:
  stage: build
  script:
    - ./ci/build.sh

lint_pipeline_config:
  stage: test
  needs: []
  image: alpine:3.20
  script:
    - test -f .gitlab-ci.yml
    - echo "Pipeline configuration found"
```

The `lint_pipeline_config` job does not need to wait for the build because it only checks for the existence of the configuration file. If you need to run an actual YAML linting tool, add the corresponding tool and command to the image or script.

Do not use `needs: []` for jobs such as:

- Tests that require binaries or artifacts produced by a build job.
- Packaging that requires an output directory from the build step.
- Deployments that require an already-tested image or package.
- Jobs that require security test results before releasing.

These tasks require explicit dependencies on the jobs that produce data or verify prior conditions.

## 7. Risks of Bypassing Dependencies

A job placed in the `deploy` stage with `needs: []` can start as soon as the pipeline is created, even when build and tests have not finished. If that job's script has deployment permissions, this configuration can create an unsafe release flow.

Example of an inappropriate configuration:

```yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - ./ci/build.sh

unit_tests:
  stage: test
  script:
    - ./ci/test.sh

deploy_production:
  stage: deploy
  needs: []
  script:
    - ./ci/deploy-production.sh
```

`deploy_production` does not wait for build or tests. It can be scheduled as soon as the pipeline starts. This is a dangerous configuration if the intent is to release only a version that has been built and tested successfully.

A proper configuration needs to state dependencies explicitly:

```yaml
deploy_production:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
      artifacts: false
  script:
    - ./ci/deploy-production.sh
```

In addition to dependencies, deployment jobs also need appropriate protection controls such as protected environments, user permissions, branch conditions, or manual approvals depending on organizational policy. Merely defining the dependency graph correctly does not replace full release controls.

## 8. Combining `needs: []` with `rules` and Stages

A job with `needs: []` is still subject to the conditions that include a job in a pipeline. Example:

```yaml
quick_check:
  stage: test
  needs: []
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Quick check for merge request"
```

This job does not wait for any other job, yet it only appears when the pipeline is created from a merge request event. If the rule does not match, the job is not added to the pipeline.

Distinguish two questions:

- **Is the job included in the pipeline?** GitLab evaluates `workflow: rules` and `rules` to decide.
- **If the job is included in the pipeline, who must it wait for?** `needs` defines dependencies; an empty list means waiting for no job.

Stages can still help categorize jobs in the UI. However, with `needs: []`, the stage creates no waiting barrier for prior stages. Therefore, when inspecting a pipeline, do not infer run timing solely from the stage name; check the dependency configuration.

## 9. Lab Exercise: Comparing Stage-Based Jobs and Empty `needs`

Perform this in a test branch or sandbox project. Use inspection commands that do not have permissions to modify release environments.

**Step 1 — Create a pipeline using default stages.**

```yaml
stages:
  - build
  - test

build_demo:
  stage: build
  script:
    - echo "Starting build"
    - sleep 10
    - echo "Build complete"

check_demo:
  stage: test
  script:
    - echo "Independent check"
```

Run the pipeline and observe: `check_demo` waits for the build stage to finish even though its script does not use build results.

**Step 2 — Add empty `needs`.**

Replace the `check_demo` job with:

```yaml
check_demo:
  stage: test
  needs: []
  script:
    - echo "Independent check, not waiting for build"
```

Run the pipeline again. Observe when `check_demo` starts compared to `build_demo`. The job can run as soon as the pipeline is created and a runner is ready, while the build is still running.

**Step 3 — Verify artifacts.**

Create a build job with an artifact and a test job that needs that file. Compare a job using `needs: []` with a job declaring `needs` pointing to the build job. Confirm that only the job declaring the artifact source receives the corresponding output file.

**Step 4 — Check job conditions.**

Add `rules` so that the job appears only on merge requests. Trigger pipelines from different branches or events and observe the difference between a job being selected and a job having to wait.

**Step 5 — Review the graph before applying.**

Draw the jobs and dependency arrows. Identify which jobs are independent, which need artifacts, which must wait for tests, and which have deployment permissions. Use `needs: []` only for jobs that genuinely do not need inputs from other jobs.

Upon completion, learners should be able to explain:

1. Why can a job in a later stage run before a job in an earlier stage when `needs: []` is declared?
2. What runner and conditions does a job with `needs: []` require to start?
3. Why does a job with `needs: []` not receive artifacts from an earlier build job?
4. When should a `needs` list with specific jobs be used?
5. Why should `needs: []` not be set on a deployment job that needs to wait for build and tests?

## 10. Design Principles

When optimizing pipeline duration, start from the data and results each job actually needs. Independent jobs can run early using `needs: []`. Jobs needing artifacts or outputs from other jobs must declare those dependencies. Deployment jobs must wait for all required quality verification and release protection steps.

The dependency graph should reflect real data relationships and conditions. Declaring fewer dependencies can shorten wait times, but omitting a necessary dependency will cause a job to run without inputs or bypass a quality gate. Verify execution order, passed artifacts, and pipeline status after making changes.

## 11. Conclusion

`needs: []` declares that a job does not depend on any other job. The job can start as soon as the pipeline is created and a suitable runner is available, even when the job resides in a later stage. This configuration is useful for quick checks and independent tasks, helping reduce stage-based waiting time.

Because the job has no source jobs in its `needs` list, it also does not receive artifacts from earlier jobs through this dependency mechanism. When a task requires build data, test results, or release conditions, declare source jobs explicitly. An accurate dependency graph enables pipelines to run safely in parallel and accurately reflects the software delivery sequence.
