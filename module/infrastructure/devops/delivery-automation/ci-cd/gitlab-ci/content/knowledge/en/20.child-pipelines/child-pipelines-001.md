# Parent-child pipelines for organizing configuration sections within the same project

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module provides hands-on guidance for designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery workflows safely.

When a project has multiple components or independent build streams, a single `.gitlab-ci.yml` file can become long and hard to maintain. You can split the configuration into multiple files using `include`, or extract part of the work into a child pipeline. These two approaches are not the same: `include` merges configurations into the same pipeline, whereas a parent-child pipeline creates a separate child pipeline within the same project, launched by a trigger job in the parent pipeline.

After this lesson, learners will be able to design parent-child pipelines, organize child configurations with `trigger:include:local`, distinguish child pipelines from static `include` and multi-project pipelines, pass variables and artifacts between parent and child, control status with `strategy`, and diagnose common errors.

## 1. What is a parent-child pipeline?

A parent-child pipeline is a model in which a job in the parent pipeline creates a child pipeline within the same project. That job is declared with `trigger` and specifies the child pipeline configuration. The child pipeline has its own jobs, stages, rules, and status; the parent pipeline can wait for the child pipeline's result depending on the chosen trigger strategy.

A project can use parent-child pipelines to split pipelines by component, such as frontend, backend, mobile, documentation, or infrastructure. Each part has its own configuration file while still belonging to the same repository and the same GitLab project.

```mermaid
flowchart TD
    A[Commit to repository] --> B[Parent pipeline]
    B --> C[Validate and prepare]
    C --> D[Trigger frontend child]
    C --> E[Trigger backend child]
    C --> F[Trigger docs child]
    D --> G[Frontend build and test]
    E --> H[Backend build and test]
    F --> I[Docs lint and build]
    G --> J[Child pipeline status]
    H --> K[Child pipeline status]
    I --> L[Child pipeline status]
    J --> M[Parent aggregates results]
    K --> M
    L --> M
```

The parent pipeline can launch multiple child pipelines. Children can run in parallel if there are no dependencies forcing them to wait for each other and runners have available capacity. Each child pipeline has its own pipeline ID, while remaining attached to the same project and the same ref/commit that created the parent pipeline.

### Key characteristics to remember

- A child pipeline belongs to the same project as the parent pipeline.
- A child pipeline is created by a trigger job in the parent.
- A child pipeline has its own configuration, job graph, pipeline ID, and status.
- A child pipeline runs on the same ref and commit as the parent pipeline.
- In a child pipeline, `CI_PIPELINE_SOURCE` has the value `parent_pipeline`.
- A child pipeline is not a new push event; it is created by the parent pipeline.

## 2. Distinguishing configuration `include` from parent-child pipelines

GitLab allows splitting YAML into multiple files in two common ways. Choosing the right approach keeps pipelines readable and execution flows clear.

| Organization approach | Mechanism | Result |
| --- | --- | --- |
| `include:local` at configuration level | Merges YAML from another file into the current configuration | Still a single pipeline; jobs belong to the same graph |
| `trigger:include:local` in a job | Triggers a child pipeline using a YAML file in the repository | Creates a separate child pipeline with its own graph and status |
| `trigger:project` | Launches a pipeline in another project | Creates a downstream multi-project pipeline |

Example of `include:local` that only splits configuration files:

```yaml
include:
  - local: '.gitlab/ci/frontend-jobs.yml'
  - local: '.gitlab/ci/backend-jobs.yml'

stages:
  - build
  - test
```

Jobs from both files are merged into the same pipeline as `.gitlab-ci.yml`. There is no new child pipeline and no trigger job tracking another pipeline.

Example of a parent-child pipeline:

```yaml
stages:
  - components

frontend-pipeline:
  stage: components
  trigger:
    include:
      - local: '.gitlab/ci/frontend-child.yml'
    strategy: mirror
```

In this example, GitLab creates a child pipeline from `frontend-child.yml`. The trigger job's status reflects the child pipeline according to `strategy: mirror`.

Choose `include` when you only want to split a YAML file into smaller files while keeping a single pipeline graph. Choose parent-child when each component needs its own pipeline graph, status, execution flow, or orchestration control.

## 3. Configuration directory structure

A commonly used structure in a monorepo:

```text
project/
├── .gitlab-ci.yml
├── .gitlab/
│   └── ci/
│       ├── frontend-child.yml
│       ├── backend-child.yml
│       ├── docs-child.yml
│       └── shared/
│           └── test-template.yml
├── frontend/
├── backend/
└── docs/
```

The `.gitlab-ci.yml` file is the parent pipeline. The `*-child.yml` files describe separate graphs for each component. Child configuration files can further use `include` to reuse templates, provided all `local` paths resolve against the appropriate repository/ref.

Paths in `trigger:include:local` are resolved from the project's repository, not from the runner's current working directory. The file must exist in the commit/ref that the parent pipeline is using. Do not use paths on the runner machine such as `/builds/...`, because GitLab needs to read the configuration from the repository or a supported include source.

## 4. Creating a child pipeline with `trigger:include:local`

Minimal example consisting of a parent and a child:

File `.gitlab-ci.yml`:

```yaml
stages:
  - components

backend-child:
  stage: components
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
```

File `.gitlab/ci/backend-child.yml`:

```yaml
stages:
  - build
  - test

build-backend:
  stage: build
  script:
    - cd backend
    - ./mvnw -B -ntp package -DskipTests
  artifacts:
    paths:
      - backend/target/*.jar
    expire_in: 1 week

test-backend:
  stage: test
  needs:
    - job: build-backend
      artifacts: true
  script:
    - cd backend
    - ./mvnw -B -ntp test
```

The parent pipeline has a trigger job named `backend-child`. When this job runs, GitLab reads the child configuration file and creates a child pipeline. The `build-backend` and `test-backend` jobs appear in the child pipeline's graph, not as standalone jobs directly in the parent graph.

`strategy: mirror` makes the trigger job status reflect the child pipeline status and wait for the child pipeline to finish. This prevents the parent pipeline from reporting success while the child pipeline is still running or has already failed.

### `strategy: mirror` and `strategy: depend`

| Strategy | Behavior | When to use |
| --- | --- | --- |
| No strategy declared | Trigger job may finish immediately after the child pipeline is created; parent does not wait for full child results in a mirrored way | Use only when the parent does not need to synchronize child status |
| `depend` | Trigger job waits for the downstream pipeline and reflects the result via dependency mechanics | Compatible with older GitLab configurations or projects already using this strategy |
| `mirror` | Trigger job waits for and directly mirrors the downstream pipeline's status | Recommended choice on GitLab versions supporting `mirror` when the parent should aggregate child results |

`strategy: mirror` is supported starting in GitLab 18.2. If an older GitLab instance does not support it yet, check the version and use `depend` according to that version's documentation. Do not omit a strategy if the parent needs to ensure the child pipeline passes before subsequent parent steps are considered complete.

## 5. Splitting pipelines by component with `rules:changes`

In a monorepo, not every change requires building every component. The parent pipeline can use `rules:changes` on trigger jobs to create only the child pipelines associated with changed code.

```yaml
stages:
  - components

frontend-child:
  stage: components
  rules:
    - changes:
        - frontend/**/*
        - shared/ui/**/*
        - .gitlab/ci/frontend-child.yml
  trigger:
    include:
      - local: '.gitlab/ci/frontend-child.yml'
    strategy: mirror

backend-child:
  stage: components
  rules:
    - changes:
        - backend/**/*
        - shared/api/**/*
        - .gitlab/ci/backend-child.yml
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror

docs-child:
  stage: components
  rules:
    - changes:
        - docs/**/*
        - '**/*.md'
        - .gitlab/ci/docs-child.yml
  trigger:
    include:
      - local: '.gitlab/ci/docs-child.yml'
    strategy: mirror
```

If `shared/ui/` changes, the frontend child can run; if `backend/` changes, the backend child is created. A single commit can trigger multiple child pipelines if changes touch multiple areas.

### Notes on `rules:changes`

`rules:changes` determines whether paths have changed within the pipeline's comparison context. For MR pipelines, GitLab compares the merge request's changes; for push pipelines or pipelines without a push event, default behavior and `compare_to` may differ. Check the pipeline type being run and configure `compare_to` if you need to compare against a specific ref.

Placing component selection conditions on parent trigger jobs generally keeps child creation decisions centralized and easy to observe. Once a child pipeline is created, child jobs can continue applying `rules` for other purposes, but avoid inadvertently filtering out every job and leaving the child pipeline empty or with a confusing status.

If a child pipeline needs to run in all cases, you can use a default rule or add an overarching trigger job. Avoid overly broad globs if your goal is to save build time; doing so can cause every child to be created every time.

## 6. Identifying the pipeline source in a child

In a parent pipeline, `CI_PIPELINE_SOURCE` has the value corresponding to the source that launched the parent, such as `push`, `web`, or `merge_request_event`. In a child pipeline, `CI_PIPELINE_SOURCE` is always `parent_pipeline`, because the child is created by the parent pipeline.

Example:

```yaml
child-context:
  script:
    - echo "Child source: $CI_PIPELINE_SOURCE"
    - echo "Project: $CI_PROJECT_PATH"
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Commit: $CI_COMMIT_SHA"
```

If a child pipeline is created from a parent MR pipeline, MR variables such as `CI_MERGE_REQUEST_ID` can be passed into the child context. Therefore, do not use `CI_PIPELINE_SOURCE == "merge_request_event"` in a child to detect an MR. Check MR variables such as `CI_MERGE_REQUEST_ID` or another MR variable suited to your goal.

Example of running a job only when the child is created from an MR context:

```yaml
child-mr-check:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline" && $CI_MERGE_REQUEST_ID'
  script:
    - ./scripts/check-merge-request.sh
```

To run a job in a child pipeline regardless of whether the parent came from push, web, or MR:

```yaml
child-general-check:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
  script:
    - ./scripts/check-component.sh
```

### `workflow:rules` in child files

A child file can declare `workflow:rules`. If the workflow only allows `push` or `merge_request_event`, the child may be blocked because its actual source is `parent_pipeline`. Allow the parent pipeline source in the child configuration:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never
```

Use this minimal configuration only if the child is solely run from a parent. If the child file is also used standalone or from other sources, add the necessary rules according to project policy.

## 7. Passing variables from parent to child

A child pipeline runs in the same project and ref, but you should not assume all custom variables are passed as desired. GitLab provides `trigger:forward` to control forwarding YAML variables and pipeline variables.

```yaml
backend-child:
  stage: components
  variables:
    COMPONENT_NAME: backend
    RUN_EXTENDED_TESTS: "true"
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
```

Variables declared on the trigger job are passed to the child pipeline. `forward.yaml_variables` controls forwarding YAML variables; `forward.pipeline_variables` controls pipeline variables passed into the parent. By default, YAML variables are forwarded, whereas pipeline variables are not. Set these values explicitly when a pipeline has multiple variable sources or needs scope restrictions.

### Restricting global variable inheritance

If a child only needs a small set of variables, you can use `inherit:variables: false` to avoid inheriting default variables from the parent, and then explicitly pass the required variables:

```yaml
backend-child:
  stage: components
  inherit:
    variables: false
  variables:
    COMPONENT_NAME: backend
    BUILD_MODE: release
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
```

`inherit:variables` helps control inherited YAML variables. It is not a substitute for secret access controls or project permissions. Verify whether predefined variables, project/group variables, and secrets are exposed in the child context according to your GitLab settings.

Do not pass secrets as arbitrary pipeline variables unnecessarily. A child pipeline in the same project can still run scripts committed to the repository; ensure only trusted jobs and refs receive sensitive credentials. For configuration parameters, use non-sensitive values and validate inputs before passing them to a shell.

## 8. Sharing artifacts between parent and child

Artifacts produced by a job in the parent can be used by a job in the child. With parent-child pipelines, `needs:pipeline:job` allows a child to download artifacts from a specific job in the parent pipeline or within the same hierarchy, when the pipeline ID and producer job are specified.

Parent pipeline:

```yaml
build-common:
  stage: build
  script:
    - ./scripts/build-common.sh
  artifacts:
    paths:
      - shared-dist/
    expire_in: 1 day

backend-child:
  stage: components
  variables:
    PARENT_PIPELINE_ID: $CI_PIPELINE_ID
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
```

Child pipeline `.gitlab/ci/backend-child.yml`:

```yaml
use-parent-artifact:
  script:
    - test -d shared-dist
    - ./scripts/package-backend.sh shared-dist/
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build-common
```

The parent passes `PARENT_PIPELINE_ID` via a variable on the trigger job. The child uses `needs:pipeline:job` to download artifacts from the `build-common` job in that exact parent pipeline. The producer job must complete successfully and the artifacts must still be within their retention period. Verify the syntax for your deployed GitLab version and ensure the pipeline ID is passed as a valid value.

Do not use `needs:project` as a substitute when you need artifacts from a parent-child hierarchy. `needs:project` is meant for downloading artifacts from another project/ref via cross-project mechanics and has different semantics.

### Artifacts are not automatically transferred just because it is a child

A child pipeline has its own pipeline graph. Belonging to the same project does not mean files in the parent workspace automatically appear in the child. If a child needs artifacts, use a supported artifact-passing mechanism; if it only needs the same source code, the child can check out the same ref/commit of the project. Do not rely on the runner's filesystem or leftover local build directories across jobs.

## 9. Dynamic child pipelines: generating child configurations at runtime

Beyond `trigger:include:local`, GitLab can create a child pipeline from a YAML file generated by a preceding job. This is useful when the number of components or the job matrix is determined from the repository, a manifest, or a configuration generator tool.

```yaml
stages:
  - prepare
  - child

generate-child-config:
  stage: prepare
  script:
    - ./scripts/generate-ci-config.sh > generated-child.yml
    - ./scripts/validate-generated-config.sh generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run-generated-child:
  stage: child
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate-child-config
    strategy: mirror
```

The `generate-child-config` job creates the configuration file and uploads it as an artifact. The trigger job tells GitLab to read that file as the child pipeline configuration. YAML parsing is performed by GitLab; the `artifact` path is the path inside the producer's artifacts, not an absolute path on the runner machine.

Dynamic child pipelines are useful when the number of components changes based on a manifest or when tooling needs to generate jobs from a module list. However, the generated YAML file becomes executable CI configuration, so validate its content, restrict input data sources, and prevent untrusted data from injecting arbitrary commands into the configuration.

### Do not confuse dynamically generated configuration files with application artifacts

The `generated-child.yml` artifact is pipeline configuration, not a binary or release package. It is consumed at child pipeline creation time. Other application artifacts still need to be declared and passed separately if child jobs need them.

## 10. Parent-child pipelines vs. multi-project pipelines

Both models use `trigger`, but their project scopes differ:

| Criterion | Parent-child | Multi-project downstream |
| --- | --- | --- |
| Project | Same project as parent | Different project |
| Configuration | Typically uses `trigger:include` with local, template, or artifact | Uses `trigger:project` and the target project's ref |
| Ref/commit | Child uses the same ref/commit as parent | Downstream runs on the ref specified in the target project |
| Purpose | Splitting monorepo pipelines or decomposing work within the same project | Coordinating multiple repositories/projects or cross-project deployment chains |
| Permissions | Follows permissions and configuration of the same project | Requires controlling trigger permissions and target project access |

Example of a multi-project pipeline:

```yaml
trigger-deployment-project:
  stage: deploy
  trigger:
    project: platform/deployment-config
    branch: main
    strategy: mirror
```

This example launches a pipeline in the `platform/deployment-config` project, not a child pipeline of the current project. Choose parent-child when you want to divide work within the same repository; choose multi-project when you need to orchestrate another project.

## 11. Designing parent-child pipelines for monorepos

A monorepo containing frontend, backend, and docs can use a parent pipeline to detect changed areas and trigger the corresponding children. Each child manages its own build/test, while the parent acts as the unified entry point.

Design principles:

1. Keep the parent pipeline short: perform shared configuration checks, select components, and trigger children.
2. Place child YAML files near each component or under `.gitlab/ci/` with a clear naming convention.
3. Use `rules:changes` on trigger jobs to avoid creating unnecessary children.
4. Use `strategy: mirror` when the parent must reflect child results.
5. Use clearly named variables and forward only what the child needs.
6. Use `needs:pipeline:job` when the child needs artifacts produced by the parent.
7. Keep caches and artifacts separated by purpose; do not use cache as a transport channel for binaries requiring correctness.
8. Assign runners and secrets according to the trust level of each component/pipeline.
9. Monitor the duration of each child to identify which component slows down the overall pipeline.
10. Limit the number of child pipelines created if a monorepo has hundreds of modules or large matrices.

### Job graphs and dependency boundaries

A child pipeline is a separate graph. `needs` inside a child normally describes dependencies between jobs of that child. If artifacts from the parent are required, use `needs:pipeline:job` with the pipeline ID and producer job. Do not declare `needs` as if parent and child jobs belonged to the same regular graph.

A parent can trigger multiple children in parallel, but runner concurrency, pipeline limits, and service resources still apply. Some children may wait for runners even after the parent trigger has executed; distinguish a trigger job waiting on a child from a child job pending due to insufficient runners.

## 12. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Child pipeline is not created | Incorrect local path, file missing in ref, or invalid trigger configuration | Verify the file exists in the commit/ref and the path is relative to the repository root |
| Trigger job succeeds too early while child is still running | No waiting strategy declared | Use `strategy: mirror` or `depend` depending on your version |
| Parent pipeline passes even though child failed | Trigger job does not reflect child status or downstream runs asynchronously | Configure a waiting strategy and inspect the trigger job status |
| Child pipeline is empty or has no jobs | `workflow:rules` or job `rules` filtered out all jobs, or change globs did not match | Check `CI_PIPELINE_SOURCE=parent_pipeline`, rules, and changes |
| Child job does not detect MR | Using `CI_PIPELINE_SOURCE == "merge_request_event"` in the child | Use `CI_MERGE_REQUEST_ID` to check MR context; a child's source is `parent_pipeline` |
| Variables from parent are missing in child | Variables not forwarded, blocked by `inherit:variables`, or not declared on trigger job | Check `trigger:forward`, `inherit:variables`, and explicitly passed variables |
| Child cannot download parent artifact | Missing pipeline ID, wrong producer job, or expired artifact | Use `needs:pipeline:job`, verify producer succeeded, and check `expire_in` |
| Child runs on wrong commit/ref | Confusing child with multi-project downstream or different trigger source configuration | Check project, ref, and `CI_COMMIT_SHA` of parent/child |
| Dynamic child config is rejected | Generated YAML is invalid or artifact/job path is wrong | Validate generated config before triggering and verify the artifact producer |
| Pipeline creates too many children | Globs are too broad or rules do not scope components | Narrow `rules:changes`, group modules, and control fan-out |

### Investigation checklist

1. Confirm whether the trigger job was added to the parent pipeline or filtered out by `rules`.
2. Check the trigger job logs and downstream pipeline creation messages.
3. Confirm the child configuration file exists in the right ref/commit.
4. Open the child pipeline and inspect its source, ref, commit, graph, and job rules.
5. Check the strategy if parent status does not reflect the child.
6. Check forwarded variables and MR context in the child.
7. Check the pipeline ID, producer job, and retention if parent artifacts are needed.
8. For dynamic configs, inspect the generated YAML file and confirm artifact upload succeeded.

## 13. Comprehensive example: frontend and backend monorepo

Parent `.gitlab-ci.yml`:

```yaml
stages:
  - components

frontend:
  stage: components
  rules:
    - changes:
        - frontend/**/*
        - shared/ui/**/*
  trigger:
    include:
      - local: '.gitlab/ci/frontend-child.yml'
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false

backend:
  stage: components
  rules:
    - changes:
        - backend/**/*
        - shared/api/**/*
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
```

Child `.gitlab/ci/frontend-child.yml`:

```yaml
stages:
  - build
  - test

frontend-build:
  stage: build
  script:
    - cd frontend
    - npm ci
    - npm run build
  artifacts:
    paths:
      - frontend/dist/
    expire_in: 1 week

frontend-test:
  stage: test
  needs:
    - job: frontend-build
      artifacts: false
  script:
    - cd frontend
    - npm test
```

Child `.gitlab/ci/backend-child.yml`:

```yaml
stages:
  - build
  - test

backend-build:
  stage: build
  script:
    - cd backend
    - ./mvnw -B -ntp package -DskipTests
  artifacts:
    paths:
      - backend/target/*.jar
    expire_in: 1 week

backend-test:
  stage: test
  needs:
    - job: backend-build
      artifacts: true
  script:
    - cd backend
    - ./mvnw -B -ntp test
```

With this configuration, changes in frontend or shared UI create the frontend child; changes in backend or shared API create the backend child. If a commit touches both areas, two child pipelines are triggered. `strategy: mirror` makes trigger job status reflect child pipeline results so the parent pipeline represents the quality of the components that ran.

In real projects, ensure `rules:changes` covers shared files that can affect components, such as root build configs, lockfiles, Dockerfiles, or shared libraries. If a root-level change affects both frontend and backend, add that path to both groups or create an overarching verification job.

## 14. Checklist before adopting parent-child pipelines

- There is a clear reason to separate pipeline graphs, not just to split a YAML file.
- Child files reside in the repository and exist at the right ref/commit.
- Trigger jobs have appropriate `rules` to create children at the right time.
- `strategy: mirror` is used when the parent must wait for and reflect child results; verify GitLab version support.
- Child `workflow:rules` allows `CI_PIPELINE_SOURCE=parent_pipeline`.
- `CI_MERGE_REQUEST_ID` is used when MR context detection is needed in a child.
- Variables are passed intentionally via trigger jobs and `trigger:forward`.
- `needs:pipeline:job` is used if a child needs artifacts from the parent.
- Parent-child is kept distinct from multi-project pipelines and static `include`.
- Secrets, runners, and caches are scoped according to the trust level of the executed code.
- Fan-out, concurrency, and execution duration of each child are monitored.

Parent-child pipelines split a large pipeline into child graphs with clear responsibilities while keeping everything in the same project. When triggers, rules, variables, and artifacts are configured explicitly, each component can build and test independently while the parent pipeline orchestrates and aggregates results prior to release.
