# Organizing a Monorepo with Child Pipelines or Matrices

A monorepo stores multiple services, libraries, or applications in a single repository. This structure allows teams to share source code, validation rules, and coordinated changes in one commit. However, when every change triggers the entire build and test suite, pipelines quickly become slow, consume excessive runners, and make it hard to tell which services were actually affected.

In GitLab CI/CD, there are two common patterns for splitting work in a monorepo. Child pipelines separate each team's workflow into sub-pipelines, fitting services with distinct configurations and lifecycles. `parallel:matrix` creates multiple runs of the same job across combinations of variables, fitting tasks that share the same structure across multiple services, test suites, or environments. A project can also combine both: the parent pipeline selects affected components, child pipelines orchestrate each component, and matrices generate repeated test runs inside each component.

## 1. Pipeline Design Goals for a Monorepo

Suppose a repository has the following structure:

```text
.
├── .gitlab-ci.yml
├── services/
│   ├── catalog/
│   │   ├── src/
│   │   ├── tests/
│   │   └── .gitlab-ci.yml
│   ├── billing/
│   │   ├── src/
│   │   ├── tests/
│   │   └── .gitlab-ci.yml
│   └── notification/
│       ├── src/
│       ├── tests/
│       └── .gitlab-ci.yml
├── libs/
│   ├── shared/
│   └── observability/
└── ci/
    ├── scripts/
    └── generate-child-config.py
```

The parent pipeline lives in `.gitlab-ci.yml`. Each service can own its own child pipeline; shared libraries are declared as dependencies affecting the services that consume them. The `ci/` directory holds orchestration scripts and configuration.

A sound design answers five questions:

1. Changes to which paths affect which services?
2. Which services can be built and tested independently?
3. Which tasks repeat the same structure across multiple variable values?
4. Does the parent pipeline need to wait for child pipelines to finish to determine status, or simply launch them?
5. At which level are artifacts, caches, variables, and deployment permissions managed?

Do not split pipelines merely by directory count. Good boundaries usually follow ownership and deployment boundaries: a service that can build, test, package, and release with well-defined inputs. If two directories must always build together and have no independent lifecycle, splitting them into two child pipelines adds complexity without benefit.

## 2. Choosing Between Child Pipelines and `parallel:matrix`

| Criterion | Child Pipeline | `parallel:matrix` |
|---|---|---|
| Purpose | Split workflows into sub-pipelines with dedicated configurations | Run the same job across multiple variable combinations |
| Structure | Can define separate stages, jobs, rules, and dependencies | All runs share one job definition |
| Orchestration | Parent pipeline triggers one or more child pipelines | GitLab spawns parallel jobs inside the same pipeline |
| Directory filtering | Can put `rules:changes` on each trigger job; dynamic configs can select affected services | Rules on a matrix job generally govern creating the whole matrix; do not assume each combination gets separate `changes` evaluation |
| Best suited when | Services have distinct workflows or need clear isolation | Runs vary mainly by service, version, OS, or test suite |
| Orchestration overhead | Adds child pipelines and parent-child relationships | Adds jobs without creating separate pipelines per combination |

### 2.1. When to Use Child Pipelines

Child pipelines work well when each service has a relatively independent workflow. For example, `catalog` needs to build a container image and run integration tests against a database, whereas `notification` packages a worker and checks email templates. The parent pipeline decides which services run; the child pipeline owns that service's detailed steps.

A child pipeline runs in the same project, on the same commit and ref as its parent pipeline. It is created by a trigger job. Inside a child pipeline, `CI_PIPELINE_SOURCE` is `parent_pipeline`. Therefore, rules in child pipeline files must check this source; do not check `merge_request_event` inside a child pipeline to infer the parent pipeline's source directly.

### 2.2. When to Use `parallel:matrix`

Matrices fit when the exact same operation runs across multiple values—for instance, testing `catalog` and `billing` across `unit` and `integration` suites, or testing a library across multiple runtime versions. GitLab creates one job for each variable combination in `parallel:matrix`.

Matrices do not automatically infer directory-to-service mappings. When a matrix job is added to a pipeline, all combinations defined in the matrix are generated. If you only want to run changed services, use separate trigger jobs with `rules:changes` or dynamically generate a child pipeline configuration containing only the affected services.

### 2.3. Combining Both Approaches

An effective pattern often looks like:

- The parent pipeline identifies the trigger event and affected services.
- Each trigger job spawns a child pipeline for a service or related service group.
- Child pipelines use `parallel:matrix` for structurally identical test runs, such as multiple test suites or platforms.

This lets the parent control scope, child pipelines manage service lifecycles, and matrices handle repetitive tasks.

## 3. Mapping Change Scope in a Monorepo

Before writing YAML, create a path mapping. Example:

| Changed Path | Components to Run |
|---|---|
| `services/catalog/**/*` | `catalog` |
| `services/billing/**/*` | `billing` |
| `services/notification/**/*` | `notification` |
| `libs/shared/**/*` | All three services if all consume this library |
| `libs/observability/**/*` | Services integrating the observability library |
| `.gitlab-ci.yml`, `ci/**/*` | Shared config checks; may require re-running all components |

Maintain this dependency map alongside the source code. If both `catalog` and `billing` depend on `libs/shared`, changes to that library must trigger both workflows. If `notification` does not use it, there is no need to run `notification` just because a shared path changed.

### 3.1. `rules:changes` Semantics

`rules:changes` adds a job when at least one matching path has changed. GitLab determines the change set based on pipeline type:

- In merge request pipelines, GitLab compares changes against the merge request's target branch.
- In branch pipelines created by push, GitLab compares against the previous commit on the branch.
- For pipelines not tied to a Git push, such as scheduled or manual pipelines, `rules:changes` without `compare_to` may evaluate to true. Pipelines on a brand-new branch may also lack a prior commit for comparison.

Always specify which pipelines should be supported before writing rules. If a job should only run when files change relative to a reference branch, use `compare_to` and `paths` for sources lacking a default diff. For the initial pipeline on a branch or scheduled pipelines, choose an explicit policy: run everything, compare against the default branch, or skip.

Common glob patterns:

```yaml
rules:
  - changes:
      - "services/catalog/**/*"
      - "libs/shared/**/*"
```

Quote patterns starting with `*` so YAML does not misinterpret them as aliases. Use `/**/*` when matching files in nested subdirectories.

### 3.2. Managing Shared Changes

Do not copy-paste lists of shared paths across multiple places without a convention. A change to a core library can affect multiple services; omitting a single path yields a green pipeline even though a service was never tested against the new code.

Maintain a dependency table reviewed alongside code changes. Example:

| Library | Dependent Services | Action on Change |
|---|---|---|
| `libs/shared` | catalog, billing, notification | Run checks for all three |
| `libs/observability` | catalog, notification | Run checks for catalog and notification |
| `ci/scripts` | All | Run config validation and affected pipelines |

When dependency tables grow complex, dynamically generated child pipeline configurations can be easier to maintain than long `rules:changes` lists in the root file.

## 4. Designing the Parent Pipeline

The parent pipeline needs a `workflow:rules` policy specifying which events create pipelines. Then each trigger job selects its corresponding service.

The example below allows merge requests, branch pushes without an open merge request, tag pushes, and scheduled pipelines. It suppresses branch pipelines when a branch already has an open merge request to avoid duplicating the merge request pipeline:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

stages:
  - prepare
  - fanout

root_pipeline_marker:
  stage: prepare
  image: alpine:3.20
  script:
    - echo "Root pipeline accepted; service fan-out is evaluated below"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

trigger_catalog:
  stage: fanout
  trigger:
    include:
      - local: services/catalog/.gitlab-ci.yml
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "services/catalog/**/*"
        - "libs/shared/**/*"
        - "libs/observability/**/*"
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - "services/catalog/**/*"
        - "libs/shared/**/*"
        - "libs/observability/**/*"
    - when: never

trigger_billing:
  stage: fanout
  trigger:
    include:
      - local: services/billing/.gitlab-ci.yml
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "services/billing/**/*"
        - "libs/shared/**/*"
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - "services/billing/**/*"
        - "libs/shared/**/*"
    - when: never

trigger_notification:
  stage: fanout
  trigger:
    include:
      - local: services/notification/.gitlab-ci.yml
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "services/notification/**/*"
        - "libs/shared/**/*"
        - "libs/observability/**/*"
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - "services/notification/**/*"
        - "libs/shared/**/*"
        - "libs/observability/**/*"
    - when: never
```

This example focuses on merge requests and branch pushes. The workflow permits tags and schedules, though the trigger jobs above do not yet include rules for those two sources. If your release workflow builds services on tags, add tag rules matching your project's tag naming convention. If schedules should test the entire monorepo, add explicit schedule rules and decide how changes are evaluated.

`root_pipeline_marker` ensures at least one job remains in tag and scheduled pipelines in this example, even when no service child pipeline is selected. In real projects, replace this marker job with config validation or a change-scope report.

`strategy: mirror` mirrors child pipeline status back to the parent pipeline and makes the trigger job wait for the child pipeline to finish. This option was introduced in GitLab 18.2. On older GitLab versions, check `strategy: depend` support or choose an orchestration approach compatible with your version. Without a wait strategy, trigger jobs can finish immediately after spawning child pipelines, so later child failures would not fail the parent pipeline as desired.

### 4.1. Why Do Trigger Jobs Use Separate Rules?

Each trigger job represents a unit of work. When changes stay inside `services/catalog/`, GitLab creates only the `catalog` child pipeline. When changes touch `libs/shared/`, both `catalog` and `billing` are triggered per the dependency map.

Checking `CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH` restricts branch rules strictly to branch pushes. Checking only `CI_COMMIT_BRANCH` would also match scheduled pipelines running on branches. Likewise, tag pipelines must check `CI_COMMIT_TAG`, since tags do not populate `CI_COMMIT_BRANCH`.

### 4.2. Service-Specific Child Pipelines

`services/catalog/.gitlab-ci.yml` can define catalog's complete workflow:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never

stages:
  - build
  - test
  - package

catalog_build:
  stage: build
  image: node:22
  script:
    - npm ci
    - npm run build --workspace=catalog
  artifacts:
    paths:
      - services/catalog/dist/
    expire_in: 1 day

catalog_unit_tests:
  stage: test
  image: node:22
  script:
    - npm ci
    - npm run test:unit --workspace=catalog

catalog_package:
  stage: package
  image: docker:27
  services:
    - docker:27-dind
  script:
    - docker build -t "$CI_REGISTRY_IMAGE/catalog:$CI_COMMIT_SHA" services/catalog
```

`workflow` here restricts this file to acting solely as a child pipeline. When created by a trigger job, `CI_PIPELINE_SOURCE` is `parent_pipeline`. `CI_PIPELINE_SOURCE` inside the child does not retain the parent's `merge_request_event` value. If merge-request-specific conditions are needed, use merge request variables propagated into the child pipeline context, such as `CI_MERGE_REQUEST_ID`:

```yaml
catalog_mr_checks:
  stage: test
  image: node:22
  script:
    - npm run test:mr --workspace=catalog
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline" && $CI_MERGE_REQUEST_ID'
    - when: never
```

Never write `rules: if: '$CI_PIPELINE_SOURCE == "merge_request_event"'` inside a child pipeline to detect a parent MR; it will never match because the child's source is `parent_pipeline`.

These examples illustrate pipeline boundaries. In production projects, ensure build commands, Docker daemons, runner tags, and dependencies align with your infrastructure. Never hardcode tokens or passwords into YAML; use protected CI/CD variables and appropriate registry access permissions.

## 5. Organizing Repetitive Tasks with `parallel:matrix`

Suppose `catalog` and `billing` share the same test structure. We can define a matrix across services and test suites:

```yaml
service_tests:
  stage: test
  image: node:22
  parallel:
    matrix:
      - SERVICE: [catalog, billing]
        TEST_SUITE: [unit, integration]
  script:
    - npm ci
    - npm run "test:${TEST_SUITE}" --workspace="${SERVICE}"
  artifacts:
    when: always
    paths:
      - "services/${SERVICE}/test-results/"
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

This matrix generates four jobs:

| SERVICE | TEST_SUITE | Executed Job |
|---|---|---|
| catalog | unit | Unit tests for catalog |
| catalog | integration | Integration tests for catalog |
| billing | unit | Unit tests for billing |
| billing | integration | Integration tests for billing |

Each job receives its corresponding `SERVICE` and `TEST_SUITE` values. Artifact paths include the service variable so results from parallel jobs do not overwrite one another when downloaded or aggregated.

### 5.1. Expanding the Matrix

A matrix can include multiple dimensions, such as service, runtime, and test suite:

```yaml
parallel:
  matrix:
    - SERVICE: [catalog, billing]
      NODE_VERSION: ["20", "22"]
      TEST_SUITE: [unit, integration]
```

This generates $2 \times 2 \times 2 = 8$ runs. Adding dimensions multiplies job counts rapidly by the product of each dimension's size. Before expanding a matrix, verify which combinations are genuinely needed; for instance, there is no need to run integration tests on every runtime if production only targets one runtime for integration environments.

Matrix variable names become environment variables on each job. Use clean conventions without spaces or characters that make generated job names hard to read. Combinations must produce distinct names so GitLab creates separate jobs.

### 5.2. Matrix Limitations When Filtering by Changed Files

Attaching `rules:changes` to a matrix job controls adding the job definition as a whole. Do not assume each `SERVICE` value in the matrix is automatically matched against a corresponding directory to spawn only changed items.

For example, if a matrix job covers `catalog` and `billing`, a rule matching `services/catalog/**/*` causes the entire matrix group to be added when `catalog` changes. If you want to spawn only `catalog` and skip `billing`, use separate trigger jobs per service or generate a dynamic child pipeline selecting only jobs matching changed paths.

### 5.3. Combining Matrices with Child Pipelines

Inside the `catalog` child pipeline, a matrix can test `catalog` across multiple test suites:

```yaml
catalog_tests:
  stage: test
  image: node:22
  parallel:
    matrix:
      - TEST_SUITE: [unit, integration, contract]
  script:
    - npm ci
    - npm run "test:${TEST_SUITE}" --workspace=catalog
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
```

The parent pipeline triggers the `catalog` child pipeline only when `catalog` paths or dependent libraries change. Once triggered, the child pipeline runs all three test suites in parallel. This combines both mechanisms: filtering services at the parent level and repeating work at the child level.

## 6. Generating Dynamic Child Pipelines at Scale

For a handful of services, static trigger jobs are easy to read and review. When a repository grows to dozens or hundreds of components, maintaining manual rules becomes tedious and prone to missing dependencies. Dynamic child pipelines allow a job to inspect changed files, determine affected services, and generate YAML configuration for the child pipeline.

The workflow has three steps:

1. A `generate_child_config` job computes the diff between the current commit and an appropriate base commit.
2. A script maps changed files to services and writes `generated-child.yml`.
3. A trigger job consumes that artifact as the child pipeline configuration.

Parent pipeline example:

```yaml
stages:
  - prepare
  - fanout

variables:
  GIT_DEPTH: "0"

generate_child_config:
  stage: prepare
  image: python:3.12
  script:
    - python ci/generate-child-config.py
    - test -s generated-child.yml
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 hour
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

run_selected_children:
  stage: fanout
  needs:
    - job: generate_child_config
      artifacts: true
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

`GIT_DEPTH: "0"` fetches full history so the script can read the base commit. In large repositories, you can optimize by fetching only the specific ref and base commit, provided you verify both exist before calling `git diff`.

### 6.1. Choosing the Base Commit

Do not use the same variable as the base commit across all pipeline types:

- For merge request pipelines, use `CI_MERGE_REQUEST_DIFF_BASE_SHA` as the comparison starting point.
- For branch pipelines triggered by push, `CI_COMMIT_BEFORE_SHA` typically represents the prior commit on the branch.
- For the first pipeline on a branch, some pipeline sources or non-push runs may set `CI_COMMIT_BEFORE_SHA` to all zeros.

If the base commit is empty, all zeros, or missing from fetched history, the script must fall back explicitly. A safe fallback treats all services as affected and runs everything. Skip pipelines only when the team is certain no work is needed.

Example base selection logic in a script:

```python
import os

source = os.environ.get("CI_PIPELINE_SOURCE", "")
if source == "merge_request_event":
    base_sha = os.environ.get("CI_MERGE_REQUEST_DIFF_BASE_SHA", "")
else:
    base_sha = os.environ.get("CI_COMMIT_BEFORE_SHA", "")

zero_sha = "0" * 40
if not base_sha or base_sha == zero_sha:
    # No reliable comparison base: run all services.
    selected_services = {"catalog", "billing", "notification"}
else:
    # Proceed with git diff and the repository dependency map.
    selected_services = find_affected_services(base_sha, os.environ["CI_COMMIT_SHA"])
```

`find_affected_services` is a project function that reads changed paths and applies the dependency map. Before diffing, verify both base and current commits exist in the repository. If `git diff` fails or scope cannot be determined, the script should fail so the pipeline does not silently skip tests.

### 6.2. Generating the Child Pipeline Configuration

The script can emit build and test jobs for each selected service. Abbreviated example of generated YAML:

```yaml
stages:
  - build
  - test

build_catalog:
  stage: build
  script:
    - ./ci/build-service.sh catalog

test_catalog:
  stage: test
  needs: [build_catalog]
  script:
    - ./ci/test-service.sh catalog

build_billing:
  stage: build
  script:
    - ./ci/build-service.sh billing

test_billing:
  stage: test
  needs: [build_billing]
  script:
    - ./ci/test-service.sh billing
```

If only `catalog` is affected, the generator emits only `build_catalog` and `test_catalog`. If no service is affected, the generator should still emit a valid configuration with a no-op notification job, such as `no_relevant_changes`, so the child pipeline completes cleanly with an audit trail in the UI.

```yaml
stages: [report]

no_relevant_changes:
  stage: report
  script:
    - echo "No service requires a pipeline for this change"
```

GitLab downloads the config artifact from the generator job to create the child pipeline. The artifact path in `include:artifact` must match the path declared under `artifacts:paths` verbatim. GitLab resolves artifact paths server-side; always use forward slashes `/` in artifact names, even on Windows runners.

Do not place CI/CD variables inside `include` sections of dynamically generated child configs expecting GitLab to expand them at parse time. Generated configurations must be self-contained and valid as standalone YAML files. If you need dynamic includes, write explicit include entries directly into the generated YAML rather than relying on runtime variables.

### 6.3. Securing the Generator

Because the generator decides which checks get skipped, treat it as critical CI infrastructure:

- Use an allowlist of permitted services in source code; never interpolate arbitrary filenames into job names or shell commands.
- Normalize paths and check prefixes at directory boundaries so `services/api` is not confused with `services/api-v2`.
- Map shared libraries completely to every dependent service.
- When diffs cannot be resolved, fail safe by running broader checks or halting the pipeline with a clear error.
- Emit structured YAML and verify the file is non-empty before saving the artifact.
- Never write tokens, secret contents, or sensitive data into generated YAML.

## 7. Passing Artifacts, Variables, and Status Between Parent and Child

A child pipeline is an independent pipeline. It can use artifacts and caches via standard CI/CD mechanisms, but never assume in-memory state or local workspace files from a parent job automatically carry over into child jobs.

### 7.1. Passing Data via Artifacts

If a parent job produces a manifest or service list, save it as an artifact and consume it from trigger jobs via `needs` or an appropriate artifact download mechanism. For dynamic child pipelines, the artifact holds the YAML file used in `trigger:include`.

If a child pipeline needs build outputs from the parent pipeline, design an explicit artifact path. Jobs inside a child pipeline can fetch artifacts from the parent using `needs:pipeline:job` where supported; pass the exact parent pipeline ID and artifact-producing job name. Do not confuse `needs:project` with parent-child artifact fetching: `needs:project` fetches artifacts from jobs in a different project and carries distinct constraints.

Whenever practical, let each child pipeline build its own inputs. This allows individual child pipelines to be retried independently and reduces coupling to parent job state.

### 7.2. Passing Variables

Project/group variables and predefined variables are available within supported scopes in child pipelines. To pass custom variables from a trigger job, declare `variables` on the trigger job:

```yaml
trigger_catalog:
  stage: fanout
  variables:
    SERVICE_NAME: "catalog"
    BUILD_PROFILE: "release"
  trigger:
    include:
      - local: services/catalog/.gitlab-ci.yml
    strategy: mirror
```

Inside the child pipeline, read these variables like any CI/CD variable. Never pass secrets by writing values into dynamically generated YAML or printing variables to logs. Use masked/protected variables and enforce protected refs, environment permissions, and runner controls per project policy.

### 7.3. Parent-Child Pipeline Status

When the parent pipeline must reflect child outcomes, choose the matching strategy. `mirror` propagates child pipeline status onto the trigger job and parent pipeline. This is vital when merge requests can merge only if every affected service passes verification.

If the parent simply launches background tasks without waiting for completion, explicitly decide how downstream status is tracked. Never accidentally mark a parent green immediately upon spawning child pipelines when release policy requires all child pipelines to pass.

## 8. Managing Dependencies and Execution Order

In a monorepo, distinguish two kinds of dependencies:

- Intra-pipeline job dependencies—for example, build finishing before tests. Use `stages`, `needs`, and artifacts.
- Inter-service dependencies—for example, `billing` needing a new version of `libs/shared`. Capture these in the dependency map and decide which services run when libraries change.

If `catalog` and `billing` do not depend on each other's build outputs, their child pipelines can run in parallel. If one service consumes another service's build artifact, define storage locations, versioning, and download paths explicitly. Avoid relying on trigger job ordering within a single stage to assume an earlier child pipeline has finished; use `strategy: mirror` or explicit dependencies to express wait conditions.

### 8.1. `needs` with Matrix Jobs

In pipelines with matrix jobs, `needs` can express relationships between jobs. When a downstream job needs all results from an upstream matrix job, a dependency on the matrix job pulls in all parallel instances. If you only need a single instance, use matrix-selection syntax supported by your GitLab version and confirm matrix variable order matches the declaration.

Never define `needs` pointing to a job that could be excluded by `rules` without handling its absence. If the dependency is genuinely optional by design, `needs:optional` may fit; if the input is mandatory, align rules so both upstream and downstream jobs appear together.

## 9. Cache, Artifacts, and Runner Efficiency

Monorepos often share package managers and libraries. Caching avoids re-downloading dependencies, while artifacts preserve outputs passed between jobs. The two mechanisms serve distinct purposes:

| Mechanism | Used For | Examples |
|---|---|---|
| Cache | Recreatable data that speeds up future jobs | Package manager cache, compiler cache |
| Artifact | Outputs that must be retained or passed to other jobs | `dist/` folder, test reports, generated child pipeline configs |

Example npm cache keyed on lockfile:

```yaml
default:
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

install_dependencies:
  stage: build
  script:
    - npm ci --cache .npm --prefer-offline
```

If each service maintains its own lockfile, cache keys should track the service's lockfile or relevant dependency set. Poorly keyed shared caches can cause jobs to overwrite or reuse incompatible data. With concurrent jobs, consider having one job populate the cache while others use `policy: pull` to prevent simultaneous cache writes.

Set appropriate `expire_in` values on artifacts. Test reports and logs may have shorter retention than release packages; released images or packages belong in registries with dedicated retention policies. Never use temporary job artifacts as long-term release storage.

## 10. Secrets and Deployment Permissions in Monorepos

Child pipelines do not automatically make secrets safer. Access still depends on project, ref, protected variables, runners, and environments. When a monorepo hosts services with varying sensitivity levels, isolate permissions by environment and job:

- Provide production deploy variables only to protected branches or protected tags.
- Use protected environments and approvals when policy requires authorized release sign-off.
- Never put secrets inside child pipeline config artifacts, log files, or unprotected plain variables.
- Separate unprivileged build/test jobs from deploy jobs holding write permissions to registries or live environments.
- Use `environment` to declare deployment targets and track deployments.

Example manual deploy job on protected tags:

```yaml
deploy_catalog_production:
  stage: deploy
  script:
    - ./ci/deploy-service.sh catalog production
  environment:
    name: production/catalog
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
```

Production permissions must be enforced in project/environment settings. YAML merely describes job conditions and target environments; it does not replace GitLab access controls.

## 11. Comprehensive Practice Exercise

A team develops a monorepo with three services: `catalog`, `billing`, and `notification`. `catalog` and `billing` use `libs/shared`; `catalog` and `notification` use `libs/observability`. Each service has its own pipeline with build, unit tests, and packaging. `catalog` also has three test suites: unit, integration, and contract.

The team must satisfy these requirements:

1. Merge request pipelines run when a merge request is created or updated.
2. Branch pipelines run on pushes to branches without an open merge request.
3. When a branch has an open merge request, new pushes create only a merge request pipeline.
4. Changes inside a service directory trigger only that service.
5. Changes inside a shared library trigger every service that depends on that library.
6. Each service's child pipeline owns its build, test, and package steps.
7. `catalog` runs its three test suites in parallel via `parallel:matrix`.
8. The parent pipeline succeeds only when all triggered child pipelines complete successfully.
9. Production deploy runs manually only on protected tags.

### Tasks

**Part A — Dependency Map:** Create a table mapping each directory to the services that must run. Define the behavior when `.gitlab-ci.yml` or `ci/scripts/` changes.

**Part B — Parent Pipeline:** Write `workflow:rules` and three trigger jobs. Each trigger job uses `include:local`, `strategy: mirror`, and `rules:changes` per the dependency map. Verify the branch-suppression rule is scoped to `CI_PIPELINE_SOURCE == "push"`.

**Part C — Child Pipelines:** Write `.gitlab-ci.yml` files for `catalog`, `billing`, and `notification`. Each file includes a `workflow` accepting `parent_pipeline`, build/test/package stages, and required artifacts.

**Part D — Matrix:** Inside `catalog`'s child pipeline, create a `TEST_SUITE` matrix for unit, integration, and contract. Ensure each run produces separate reports.

**Part E — Controls:** Add a manual production deploy job gated on protected tags. Identify which variables must be protected, which environments need protection, and who holds deploy permissions.

**Part F — Design Verification:** Build a test matrix proving only the intended services trigger and that the parent pipeline reflects child pipeline outcomes.

### Test Scenario Matrix

| Event | Changed File | Expected Child Pipelines |
|---|---|---|
| Merge request | `services/catalog/src/item.ts` | catalog |
| Merge request | `libs/shared/src/date.ts` | catalog, billing |
| Merge request | `libs/observability/logger.ts` | catalog, notification |
| Branch push without MR | `services/billing/tests/payment.test.ts` | billing |
| Branch push with open MR | `services/notification/src/mail.ts` | Merge request pipeline only; notification child within it |
| Merge request | `README.md` | No service child pipelines if README does not affect builds |
| Merge request | `.gitlab-ci.yml` | Run shared config checks and affected services per CI policy |

If the team decides any shared configuration change must trigger all three services, document that rule explicitly in the dependency map and add the corresponding paths to trigger jobs or the generator. Never leave this behavior to implicit assumptions.

## 12. Pre-Rollout Verification Process

Test in layers to isolate issues at the right boundary:

1. **Validate YAML:** Use CI Lint or Pipeline Editor to validate `.gitlab-ci.yml`, child pipeline files, and included configs.
2. **Test workflow:** Test merge requests, branch pushes, tags, schedules, and all supported sources. Confirm parent pipelines are created as expected.
3. **Test `rules:changes`:** Modify a file inside each service, a shared library file, and an unrelated file. Confirm the exact expected trigger jobs are added.
4. **Test child pipelines:** Confirm trigger jobs spawn the expected child pipelines, children see `CI_PIPELINE_SOURCE=parent_pipeline`, and status propagates back to the parent per the configured strategy.
5. **Test matrices:** Count generated combinations, inspect job variables, verify artifact names, and check runner concurrency capacity.
6. **Test dependencies:** Confirm `needs` references only jobs present in the same pipeline; handle optional dependencies with `needs:optional` where appropriate.
7. **Test data flow:** Verify artifacts pass cleanly, cache keys do not collide, and artifact retention fits workflow timing.
8. **Test security:** Confirm jobs never print secrets, only deploy jobs receive sensitive credentials, and protected environments enforce permissions.
9. **Test fallbacks:** Test brand-new branches, missing base SHAs, generator failures, and no-op cases with zero affected services. Never let generator failures silently skip tests.

CI Lint simulates a single pipeline context; passing validation once does not prove every event source generates the right jobs. Test every supported pipeline source in practice, especially merge requests, tags, schedules, and child pipelines.

## 13. Common Errors and Resolutions

| Error | Cause | Resolution |
|---|---|---|
| Every service runs after a small change | Trigger jobs lack `changes` or rules are too broad | Scope rules by service and dependency map |
| No services run when editing a shared library | Missing library paths in trigger jobs or generator | Update dependency map and test shared changes |
| Child pipeline ignores MR rules | Child has `CI_PIPELINE_SOURCE=parent_pipeline` | Match parent source and MR variables propagated to child context |
| Parent pipeline turns green before child finishes | Trigger job does not wait on child per desired strategy | Use `strategy: mirror` on supported versions or configure waiting accordingly |
| Child pipeline fails because included file is missing | Wrong path or file absent on running commit | Check paths relative to project root and parent ref |
| Dynamic child pipeline reports no jobs | Generator emitted empty YAML or no matching jobs | Emit a no-op job when no services are affected |
| Generator cannot find base commit | Shallow clone or base variable is all zeros | Fetch sufficient history, pick base by source, and fall back to running all |
| Matrix spawns too many jobs | Combinations multiply across dimensions | Reduce dimensions, drop unneeded combinations, or split by service |
| Artifacts overwritten | Matrix jobs share a single output path | Include service/test-suite variables in artifact paths |
| Downstream job depends on excluded upstream job | Rules out of sync between two jobs | Synchronize rules or use `needs:optional` if truly optional |
| Child pipeline missing secrets | Protected variable unavailable on current ref or permissions mismatch | Check protected branch/tag, environment, and variable policies |

## 14. Monorepo Design Checklist

- [ ] Mapped paths and dependencies between services and shared libraries.
- [ ] Chose child pipelines for independent workflows and matrices for repetitive tasks.
- [ ] Defined workflow policies for merge requests, branches, tags, and schedules.
- [ ] Configured `rules:changes` per pipeline type with explicit handling when no diff base exists.
- [ ] Verified shared library edits trigger all dependent services.
- [ ] Confirmed child pipelines use `CI_PIPELINE_SOURCE=parent_pipeline`.
- [ ] Selected a trigger strategy so parent pipelines reflect child status as required.
- [ ] Bounded matrix combinations and isolated artifacts per run.
- [ ] Designed artifact, cache, and variable flows across pipeline levels.
- [ ] Added safe fallbacks when a dynamic generator cannot resolve diffs.
- [ ] Protected secrets, runners, and production environments.
- [ ] Validated with CI Lint and real runs for every supported pipeline source.

## References

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/) — parent-child pipelines, multi-project pipelines, trigger strategies, and data passing.
- [GitLab Docs: YAML syntax reference — trigger](https://docs.gitlab.com/ci/yaml/#trigger) — configuring jobs that launch downstream pipelines.
- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — rule ordering, pipeline sources, and `rules:changes`.
- [GitLab Docs: parallel:matrix](https://docs.gitlab.com/ci/yaml/#parallelmatrix) — spawning jobs across variable combinations.
- [GitLab Docs: needs](https://docs.gitlab.com/ci/yaml/needs/) — DAG dependencies and execution order.
- [GitLab Docs: CI/CD artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) — storing and passing artifacts between jobs.
- [GitLab Docs: CI/CD caching](https://docs.gitlab.com/ci/caching/) — designing cache keys and cache policies.
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — pipeline source, commit, branch, tag, and merge request variables.
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — pipeline configuration syntax and keywords.
