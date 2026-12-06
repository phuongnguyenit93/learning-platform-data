# Stage Execution Order and Parallel Jobs

A GitLab CI/CD pipeline typically consists of multiple tasks such as compiling source code, running tests, and packaging the product. To control task ordering, GitLab provides `stages` and the `stage` attribute on each job. Jobs in the same stage can execute in parallel; different stages are processed in the declared order by default.

Understanding how GitLab schedules jobs helps design pipelines that are both easy to follow and capable of utilizing GitLab Runner capacity. When you need to bypass waiting points between stages, you can declare direct dependency relationships with `needs` to create an execution graph (DAG).

## 1. Stages Define the Overall Order

`stages` is a top-level list in `.gitlab-ci.yml`. The order of elements in the list defines the default order of phases. Each job selects a phase using the `stage` attribute:

```yaml
stages:
  - build
  - test
  - package
  - deploy

compile-app:
  stage: build
  script:
    - echo "Compile application"

unit-tests:
  stage: test
  script:
    - echo "Run unit tests"

create-package:
  stage: package
  script:
    - echo "Create package"

deploy-staging:
  stage: deploy
  script:
    - echo "Deploy to staging"
```

In this example, the pipeline follows the order `build` → `test` → `package` → `deploy`. GitLab starts a stage after the required jobs of the previous stage have completed successfully. Under this default organization, a stage creates a synchronization boundary: jobs in a later stage wait for jobs in the previous stage to finish.

If a job does not declare `stage`, GitLab places the job in the default `test` stage. If a project does not declare a `stages` list, GitLab uses the default stages `.pre`, `build`, `test`, `deploy`, and `.post`. Jobs in `.pre` run before regular stages; jobs in `.post` run last. When declaring `stages` yourself, ensure every `stage` value used by a job is included in that list.

## 2. Jobs in the Same Stage Can Run in Parallel

Jobs belonging to the same stage do not need to wait for one another to finish. GitLab can assign them to suitable Runners at the same time, provided there is sufficient execution capacity. For example, an application with an API component and a web interface can be compiled in two separate jobs:

```yaml
stages:
  - build
  - test

build-api:
  stage: build
  script:
    - echo "Build API"

build-web:
  stage: build
  script:
    - echo "Build web application"

test-api:
  stage: test
  script:
    - echo "Test API"

test-web:
  stage: test
  script:
    - echo "Test web application"
```

The two jobs `build-api` and `build-web` are both in the `build` stage, so GitLab can run them in parallel. After the jobs in the `build` stage complete successfully, GitLab starts the `test` stage; the two test jobs can also run in parallel with each other.

```mermaid
flowchart TD
    A[Pipeline starts] --> B[build-api]
    A --> C[build-web]
    B --> D{Stage build complete?}
    C --> D
    D --> E[test-api]
    D --> F[test-web]
    E --> G[Pipeline complete]
    F --> G
```

The diagram shows that jobs within the same stage are independent branches, but the next stage must still wait for the synchronization boundary of the previous stage. The start or finish order between `build-api` and `build-web` is not guaranteed; one job may complete earlier than the other.

## 3. Parallelism Depends on Runners and Resources

Placing multiple jobs in the same stage enables parallel execution, but it does not mean all of them will definitely start at the exact same time. GitLab places jobs in a queue and assigns them to suitable Runners. Concurrent execution capability depends on:

- The number of active Runners allowed to pick up jobs for the project.
- The `concurrent` and `limit` bounds configured for the Runner.
- Job `tags` and the tags a Runner can pick up.
- Machine resources such as CPU, memory, disk space, and network capacity.
- The duration of jobs currently occupying Runners and other queued jobs.

For example, if the `build` stage has four jobs but there is only one Runner capable of running one job at a time, the jobs are still grouped in the same stage but will wait their turn sequentially. If there are two suitable Runners and each Runner has one slot available, at most two jobs can run concurrently. Once all jobs in the stage have completed, GitLab moves on to the next stage according to the default rule.

Therefore, when observing a pipeline, you should distinguish **configured parallelism potential** from **actual concurrency provided by Runners**. If many jobs frequently stay in the `pending` state, check your Runners, tags, and execution limits before changing the stage structure.

## 4. What Happens When a Job Fails?

By default, if a job fails, the pipeline transitions to a failed state and subsequent stages are not run. Other jobs that have already started in the same stage may continue until they finish or are canceled depending on pipeline status and configuration. This helps prevent deploying a version when a required test or build step has not passed.

For example, if `build-api` succeeds but `build-web` fails, the `test` stage will not start under the default stage flow. You need to open the logs of `build-web` to identify the failing command. If a task is allowed to fail without blocking the pipeline, you can configure `allow_failure: true` for that job; this should only be used when failure is genuinely not a required condition to proceed.

```yaml
lint-advisory:
  stage: test
  allow_failure: true
  script:
    - echo "Run advisory lint"
```

The job above is an example of an advisory check. If the job fails, GitLab marks it as an allowed failure and the pipeline can still continue. You should not enable `allow_failure` for critical builds or tests just to keep the pipeline green, as doing so can hide errors that need to be addressed.

## 5. From Stage Boundaries to a Dependency Graph with `needs`

The default stage model is easy to understand, but sometimes it creates unnecessary waiting time. Suppose `build-api` finishes quickly while `build-web` takes several more minutes. If `test-api` only needs the output of `build-api`, it does not necessarily have to wait for `build-web` to finish.

The `needs` attribute lets you declare the jobs that a job directly depends on. GitLab can start the job as soon as the jobs listed in `needs` complete, even if other jobs in the previous stage are still running. These relationships form a Directed Acyclic Graph (DAG): each arrow represents a dependency condition, not a fixed execution order across all jobs.

```yaml
stages:
  - build
  - test
  - deploy

build-api:
  stage: build
  script:
    - echo "Build API"

build-web:
  stage: build
  script:
    - echo "Build web application"

test-api:
  stage: test
  needs:
    - build-api
  script:
    - echo "Test API after build-api"

test-web:
  stage: test
  needs:
    - build-web
  script:
    - echo "Test web after build-web"

deploy-app:
  stage: deploy
  needs:
    - test-api
    - test-web
  script:
    - echo "Deploy after both tests"
```

With this graph, `test-api` can start right after `build-api` finishes, even while `build-web` is still running. Similarly, `test-web` only needs to wait for `build-web`. `deploy-app` requires both test jobs to finish, so it must wait for `test-api` and `test-web`.

```mermaid
flowchart LR
    A[build-api] --> C[test-api]
    B[build-web] --> D[test-web]
    C --> E[deploy-app]
    D --> E
```

When using `needs`, a job is scheduled based on its declared dependencies. Be sure to list all jobs that truly must complete before running. If a relationship is missing, the job may start earlier than intended. `needs` also affects artifact downloads: by default, a job can download artifacts from the jobs in its `needs` list; you can set `artifacts: false` for a relationship if you only need an ordering dependency without artifacts from that job.

`needs` does not eliminate the concept of stages. Stages still help group and display jobs by phase; `needs` refines the paths and launch timing between jobs. When a pipeline is simple, using the default stage order is often easier to maintain. When dependencies can be clearly identified and waiting time needs to be reduced, a DAG is the right choice.

## 6. Reading the Pipeline Graph to Find Bottlenecks

When a pipeline takes a long time, observe the start and finish times of each job rather than looking only at total duration. Several signs help identify bottlenecks:

- Multiple jobs in the same stage run sequentially even though they could be independent: check the number of Runners, concurrency limits, and tags.
- One job in a stage finishes early while the next stage still waits: identify which job is still running in the current stage.
- A job needs minimal inputs but has to wait for an unrelated long job: consider a DAG model with `needs`.
- Jobs stay in the `pending` state for a long time: check matching Runners, tags, and available capacity.
- Jobs fail frequently: read the logs and fix the root cause before optimizing execution order.

Adding more Runners or adding `needs` does not always improve a pipeline. Parallelization can increase CPU, memory, and shared service usage. If jobs contend for resources or run on the same environment that is unsafe for concurrent access, overall duration may not decrease and results may become unstable.

## 7. Hands-On Practice

Create a pipeline with three stages: `build`, `test`, and `deploy`. In the `build` stage, declare two independent jobs `build-api` and `build-web`. In the `test` stage, declare two corresponding jobs `test-api` and `test-web`. In the `deploy` stage, create `deploy-app`. Initially do not use `needs`; run the pipeline and observe the waiting boundaries between stages along with the parallel execution capability of jobs within a stage.

Next, add `needs` so that `test-api` depends only on `build-api`, `test-web` depends only on `build-web`, and `deploy-app` depends on both test jobs. Run the pipeline again and compare the start times of the test jobs. If the build times of the two components differ, you can observe the test job for the faster component starting before the other component's build finishes.

Finally, try limiting Runner capacity or assigning tags that cause some jobs to wait. Observe the `pending` state and when jobs start. Record the difference between Runner queue wait time, job execution time, and wait time caused by dependency relationships. Through this exercise, explain why two jobs in the same stage can run in parallel yet do not necessarily run concurrently in every project.
