# Keep Pipelines Readable with Clear Responsibilities for Each Job

This lesson belongs to the **Design and Maintenance** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on GitLab CI/CD pipeline design using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

A maintainable pipeline lets readers immediately see what each job is responsible for, what inputs it needs, what outputs it produces, and which steps it depends on. When a single job installs dependencies, builds, tests, publishes packages, deploys, and sends notifications, a failure in one part can leave partial side effects behind and make it hard to know where to rerun from. Splitting a pipeline into jobs with clear responsibilities limits the blast radius of failures, unlocks parallel execution, simplifies permission control, and makes changes easier to review.

This lesson covers designing jobs around a single primary responsibility, consistent naming, organizing stages and `needs`, sharing scripts/templates without creating hard-to-follow abstractions, managing `rules`, artifacts, and caches, and keeping publish/deploy steps behind controlled boundaries.

## 1. A Job Should Have One Primary Responsibility

A job is an execution unit with its own status, logs, runner, timeout, retry, and artifacts. Therefore, design each job to accomplish one goal that can be described in a short sentence.

Examples of clear responsibilities:

| Job | Primary Responsibility | Output or Result |
| --- | --- | --- |
| `lint` | Check style and static rules | Lint status, report if any |
| `compile` | Compile source code | Built binaries/classes |
| `unit-tests` | Run unit tests | Test result/report |
| `integration-tests` | Verify interactions between components | Test report and integration result |
| `package` | Package deliverables from tested outputs | Package/archive/image |
| `publish-package` | Upload package to a registry | Package version and URL |
| `deploy-staging` | Deploy package to staging | Deployment record/environment |
| `deploy-production` | Deploy release to production after a gate | Deployment record and running version |

A job does not need to contain only a single command. Multiple related commands can belong to one responsibility—for example, compiling may resolve dependencies, compile code, and generate build metadata. Boundaries should be based on operational goals, not shell line counts.

### Signs a Job Is Taking On Too Many Responsibilities

- The job is named `build-and-deploy-and-notify` or `all-in-one`.
- The job holds multiple different credentials for registries, cloud providers, and notifications.
- When tests fail, the job has already partially published or deployed.
- Operators have to retry the entire job even though only one independent step failed.
- The job has complex `rules`, `when`, `allow_failure`, and `environment` blocks to serve multiple scenarios.
- Logs are long, making it hard to tell which phase produced an artifact or side effect.

### Do Not Split Down to One Job per Command

Creating a separate job for `mkdir`, `echo`, or every compiler invocation floods the pipeline with nodes, back-and-forth artifact transfers, and runner startup overhead. Split work when it has one of these traits: a different goal, different permissions, a different runner, different run conditions, parallel execution potential, independent retryability, or separate audit requirements.

## 2. Name Jobs So the Pipeline Graph Is Readable

Job names appear in the pipeline graph, logs, API, and notifications. Names should describe the action and target, following one consistent convention across the project.

Examples:

| Unclear Name | Clearer Name | Reason |
| --- | --- | --- |
| `job1` | `lint-api` | States action and component |
| `build` | `build-web` or `compile-api` | Distinguishes produced artifacts |
| `test` | `unit-tests-api` | States test type and scope |
| `deploy` | `deploy-staging` | States target environment |
| `release` | `publish-container-image` | States primary side effect |
| `check2` | `verify-release-signature` | States condition being verified |

A readable naming pattern:

```text
<action>-<component>-<target>
```

For example: `build-api`, `test-web-e2e`, `publish-container`, `deploy-staging`. You do not have to force every name into a rigid pattern if a natural name is already clear; what matters is that readers understand what a job does without having to open its script first.

### Job Names and Stages Serve Different Roles

- A job name identifies a unit of work.
- A stage groups jobs by major pipeline phase.
- `needs` describes specific dependency relationships between jobs.

Do not create overly granular per-job stages, such as `stage: compile-api` with only a single job `compile-api`. Stages should represent general phases such as `validate`, `build`, `test`, `package`, and `deploy`.

## 3. Organize Stages Along the Workflow

Stages help readers recognize the overall sequence. By default, GitLab runs jobs in a later stage after required jobs in the preceding stage finish, unless DAG relationships with `needs` allow a job to start earlier.

A common structure:

```yaml
stages:
  - validate
  - build
  - test
  - package
  - deploy
```

| Stage | Question to Answer | Common Jobs |
| --- | --- | --- |
| `validate` | Do changes meet basic rules? | lint, format-check, config-validate |
| `build` | Does source produce deliverables? | compile, build-image |
| `test` | Do deliverables meet requirements? | unit-tests, integration-tests, e2e-tests |
| `package` | Are deliverables packaged and identified? | package, sign, generate-sbom |
| `deploy` | Which environment receives the deliverable? | deploy-review, deploy-staging, deploy-production |

Stages are an organizational layer, not a security boundary. If `publish` or `deploy` is a sensitive operation, you need rules, protected refs, protected environments, and separate token permissions.

### Avoid Too Many Stages

A pipeline with 15 stages containing one job each is usually harder to read than a 5-stage pipeline with well-named jobs. Introduce a new stage only when it creates a real boundary: needing one group of checks to complete before the next group, having an approval gate, or wanting a distinct phase shown in the graph.

## 4. Use `needs` to Express Real Dependencies

`needs` allows a job to start as soon as its direct dependencies finish, without waiting for every job in the previous stage. It creates a DAG (directed acyclic graph) pipeline, enabling parallelism and reducing wait time.

Example:

```yaml
stages:
  - build
  - test
  - package

build-api:
  stage: build
  script:
    - ./scripts/build-api.sh
  artifacts:
    paths:
      - dist/api/

unit-tests-api:
  stage: test
  script:
    - ./scripts/test-unit-api.sh

integration-tests-api:
  stage: test
  needs:
    - job: build-api
      artifacts: true
  script:
    - ./scripts/test-integration-api.sh dist/api/

package-api:
  stage: package
  needs:
    - job: build-api
      artifacts: true
    - job: unit-tests-api
      artifacts: false
    - job: integration-tests-api
      artifacts: false
  script:
    - ./scripts/package-api.sh dist/api/
```

`unit-tests-api` and `integration-tests-api` can run in parallel after the build stage completes. Unit tests run on source code and do not need build artifacts; integration tests need files from `build-api`. `package-api` only runs after the build and both test suites succeed. Artifacts are downloaded from `build-api` only into jobs declaring `artifacts: true`.

```mermaid
flowchart TD
    A[build-api] --> B[unit-tests-api]
    A --> C[integration-tests-api]
    A --> D[package-api]
    B --> D
    C --> D
```

### Declare Only Necessary Dependencies

If a job only needs to wait for tests to pass without needing the test job's files, set `artifacts: false`. If a job needs binaries or reports, declare the artifacts to download. Explicit dependencies help reviewers understand what data flows between jobs and avoid downloading unnecessary artifacts.

### Watch Out for Jobs with Different `rules`

If job A only exists on tags while job B always declares `needs: [A]`, branch pipelines can fail because the dependency does not exist. Make rules across related jobs compatible, or use `needs:optional` when a dependency can legitimately be absent and the pipeline remains valid without it.

Optional dependency example:

```yaml
release-summary:
  stage: package
  needs:
    - job: publish-prerelease
      optional: true
  script:
    - ./scripts/create-release-summary.sh
```

Do not use `optional: true` to hide a required dependency. If a job needs another job's artifacts or results for correctness, that dependency must exist and must be verified.

## 5. Separate Build, Test, Package, and Deploy

An understandable design typically builds an artifact once, tests that artifact, and then promotes the exact same artifact to publish/deploy. This reduces the risk of rebuilding a binary that differs from what was tested.

```mermaid
flowchart LR
    A[Source commit] --> B[Build]
    B --> C[Artifact]
    C --> D[Unit/Integration tests]
    D --> E[Package/Sign]
    E --> F[Publish]
    F --> G[Deploy staging]
    G --> H[Approval]
    H --> I[Deploy production]
```

Each step has its own responsibility:

- Build creates outputs from a source commit.
- Test verifies source or artifacts according to the test suite's goal.
- Package standardizes deliverables, checksums, and metadata.
- Sign produces attestation for the exact deliverable that was tested.
- Publish stores deliverables in a registry.
- Deploy delivers the exact version/digest to an environment.
- Approval controls who authorizes changes to sensitive environments.

Do not let a `test-and-publish` job both run tests and upload packages to a registry if publishing is only permitted after approval. If tests fail, the job may have already caused side effects; separating jobs clarifies both ordering and permissions.

## 6. Example Pipeline with Clear Responsibilities per Job

The following example illustrates a project with merge request, branch, and tag pipelines. Validation/build/test/package jobs share common rules so dependencies are always present; staging deploys only from the default branch; releases publish only from protected stable tags.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH'

stages:
  - validate
  - build
  - test
  - package
  - publish
  - deploy

.ci_rules: &ci_rules
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  - if: '$CI_COMMIT_BRANCH'
  - if: '$CI_COMMIT_TAG'

lint:
  stage: validate
  rules: *ci_rules
  script:
    - ./scripts/lint.sh

build-app:
  stage: build
  rules: *ci_rules
  script:
    - ./scripts/build.sh
    - mkdir -p dist
    - cp build/app.jar dist/app.jar
  artifacts:
    paths:
      - dist/app.jar
    expire_in: 7 days

unit-tests:
  stage: test
  rules: *ci_rules
  script:
    - ./scripts/test-unit.sh
  artifacts:
    when: always
    reports:
      junit: reports/unit/*.xml

integration-tests:
  stage: test
  rules: *ci_rules
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./scripts/test-integration.sh dist/app.jar
  artifacts:
    when: always
    reports:
      junit: reports/integration/*.xml

package-app:
  stage: package
  rules: *ci_rules
  needs:
    - job: build-app
      artifacts: true
    - job: unit-tests
      artifacts: false
    - job: integration-tests
      artifacts: false
  script:
    - ./scripts/package-release.sh dist/app.jar
  artifacts:
    paths:
      - release/
    expire_in: 30 days

deploy-staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  needs:
    - job: package-app
      artifacts: true
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy.sh release/ staging

publish-release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: package-app
      artifacts: true
  script:
    - ./scripts/publish.sh release/ "$CI_COMMIT_TAG"
```

In this example:

- `lint` only checks source rules.
- `build-app` builds the JAR and passes it as an artifact.
- `unit-tests` runs independent tests against source.
- `integration-tests` receives the JAR to test integrated behavior.
- `package-app` waits for the build and both test suites, then creates the release package.
- `deploy-staging` appears only on the default branch and deploys to staging.
- `publish-release` appears only on protected stable tags.

The `lint`, `build-app`, `unit-tests`, `integration-tests`, and `package-app` jobs use the same rules so required `needs` never point to a missing job. Real pipelines should adjust artifact paths, build tools, tag policies, and registries to match the project.

## 7. Reuse Scripts While Keeping Responsibilities in YAML

When multiple jobs share operations, put the logic into clearly named scripts in the repository:

```text
scripts/
  ci/
    lint.sh
    build.sh
    test-unit.sh
    test-integration.sh
    package-release.sh
  deploy/
    deploy-staging.sh
    deploy-production.sh
```

Job YAML should show the goal, conditions, dependencies, runner, environment, and artifacts. Scripts hold the long execution details. This split helps:

- Review shell script changes like normal source code.
- Run scripts locally when reproducing failures.
- Reuse scripts in other jobs without copy/pasting.
- Write tests for complex logic at the script/tool level.
- Keep YAML short and clearly focused on orchestration.

Do not push everything into a single monolithic `ci.sh` with dozens of boolean flags like `--build --test --publish --deploy`. An overly broad orchestrator script only shifts complexity from YAML into shell and blurs job boundaries. Split scripts according to their job responsibilities.

### Bounded Parameterization

Scripts can accept parameters such as component, version, or environment. Validate values against an allowlist before using them in shell commands, URLs, or paths. Never accept an arbitrary command string from a pipeline variable and execute it with `eval`.

## 8. Use `extends` and Hidden Jobs to Share Configuration

When multiple jobs share common configuration such as image, tags, retry, or before_script, you can create a hidden job starting with a dot and use `extends`:

```yaml
.node-job:
  image: node:22-alpine
  tags:
    - linux
    - docker
  before_script:
    - npm ci
  interruptible: true

lint-web:
  extends: .node-job
  stage: validate
  script:
    - npm run lint

test-web:
  extends: .node-job
  stage: test
  script:
    - npm test -- --ci
```

The hidden job `.node-job` does not run directly; it provides configuration for concrete jobs to inherit. Readers still clearly see what each job does via its `script`, stage, and job name.

### Understand How `extends` Merges

GitLab performs a reverse deep merge for hashes/maps across inheritance layers. However, arrays such as `script`, `before_script`, `rules`, and `tags` are not automatically concatenated the way many expect; a child job's value can replace the parent's array. Inspect the merged configuration in CI Lint/Pipeline Editor whenever inheritance gets complex.

For example, if the parent has:

```yaml
.base:
  before_script:
    - echo "prepare"
    - npm ci
```

and the child job declares:

```yaml
lint-web:
  extends: .base
  before_script:
    - echo "lint setup"
  script:
    - npm run lint
```

The child's `before_script` replaces the parent's list; `npm ci` is not automatically appended. If both are needed, rewrite the full list or use appropriate YAML anchors within the same file.

### Do Not Create Too Many Inheritance Layers

A long chain of hidden jobs like `.base` -> `.node` -> `.frontend` -> `.test` -> `.test-linux` -> `unit-tests` forces reviewers to open multiple definitions just to know what the job actually runs. Keep inheritance shallow and name templates after the shared configuration, not a single specific job.

## 9. Use YAML Anchors for Repeated Snippets in the Same File

YAML anchors/aliases can reuse a configuration snippet:

```yaml
.common_rules: &common_rules
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  - if: '$CI_COMMIT_BRANCH'
  - if: '$CI_COMMIT_TAG'

lint:
  stage: validate
  rules: *common_rules
  script:
    - ./scripts/lint.sh

unit-tests:
  stage: test
  rules: *common_rules
  script:
    - ./scripts/test-unit.sh
```

Anchors suit small repeated YAML blocks within the same file. They are not a mechanism for sharing across multiple included files; an anchor declared in one file should not be referenced from another file. When sharing across files, use `include` and `extends` or CI/CD components depending on your GitLab version and project capabilities.

### When to Use Anchors vs. `extends`?

| Scenario | Appropriate Approach |
| --- | --- |
| Repeating a `rules` list or a small map in the same file | YAML anchor |
| Multiple jobs sharing image/tags/cache/before_script | Hidden job + `extends` |
| Multiple projects sharing versioned templates | `include` or CI/CD component |
| Only two jobs with very short configuration | Repeating them can be clearer |

Do not eliminate every repeated line at all costs. A short, explicit declaration can be easier to maintain than an abstraction that forces readers to hunt down distant definitions.

## 10. Split Pipelines Across Files Using `include`

When `.gitlab-ci.yml` becomes too long, split it by domain or job group:

```yaml
include:
  - local: '.gitlab/ci/validate.yml'
  - local: '.gitlab/ci/build.yml'
  - local: '.gitlab/ci/test.yml'
  - local: '.gitlab/ci/release.yml'

stages:
  - validate
  - build
  - test
  - package
  - deploy
```

Example directory structure:

```text
.gitlab-ci.yml
.gitlab/
  ci/
    validate.yml
    build.yml
    test.yml
    release.yml
```

Each file should have a predictable scope. `build.yml` defines build jobs; `test.yml` defines tests; `release.yml` defines publish/deploy. Avoid splitting files by arbitrary line counts or creating one file per job unless there is a clear ownership/reuse benefit.

### Rules for `include`

- Prefer `include:local` for configuration in the same repository.
- For includes from other projects, pin a trusted ref/tag instead of pointing to a continuously changing branch when stability is required.
- Review external templates like executable code.
- Document clearly which file defines stages, workflow, and defaults to avoid scattered configuration.
- Avoid having multiple files unintentionally override `workflow`, `default`, or identically named jobs.
- Use CI Lint/merged YAML to inspect the final configuration after includes and extends.

`include` helps organize configuration; it does not create a security boundary on its own. Included files can define scripts and rules, so they require the same review rigor as `.gitlab-ci.yml`.

## 11. Use `default` for Meaningful Shared Configuration

`default` fits settings that apply to most jobs, such as default image, retry, interruptible, or shared cache:

```yaml
default:
  image: alpine:3.20
  interruptible: true
  retry:
    max: 1
    when:
      - runner_system_failure

stages:
  - validate
  - test

lint:
  stage: validate
  script:
    - ./scripts/lint.sh

unit-tests:
  stage: test
  image: registry.example.invalid/ci/test-tools:PINNED_VERSION
  script:
    - ./scripts/test.sh
```

`unit-tests` overrides the default image with an appropriate one. Use `default` only for genuinely common values; if a group of jobs needs different runners, images, or permissions, create a dedicated template or declare them on the job.

### `default` Does Not Deep-Merge Everything

Keywords supported in `default` are applied when a job does not define the corresponding keyword. When a job declares its own keyword, the job value can replace the default value rather than partially merging. Check keyword-specific behavior for your GitLab version and avoid setting a default that causes specialized jobs to accidentally inherit unintended permissions or behavior.

## 12. Keep `rules` Readable and Consistent

`rules` determines whether a job is added to a pipeline, using attributes like `if`, `changes`, `exists`, `when`, and `allow_failure`. When rules become overly long or duplicated across many jobs, it is hard to tell which jobs appear on branches, tags, merge requests, or schedules.

Principles:

- Use `workflow:rules` to decide which pipeline types are allowed to be created.
- Use job `rules` to determine which jobs fit the created pipeline.
- Place specific conditions before general ones.
- Use `CI_COMMIT_TAG` for tag pipelines and `CI_COMMIT_BRANCH` for branch pipelines.
- Do not rely solely on `CI_PIPELINE_SOURCE == "push"` if you need to distinguish branch pushes from tag pushes.
- Use protected ref checks for release jobs, combined with specific ref/source conditions.
- Reuse short rules via anchors or templates if they are genuinely identical.

Example:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH'

unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/test-unit.sh

publish-release:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-release.sh "$CI_COMMIT_TAG"
```

`unit-tests` runs in the selected pipelines; `publish-release` appears only on protected stable tags. When multiple jobs share the same rule, anchors/templates keep them synchronized. However, do not share rules if one job should run on MRs while another should run only on protected refs.

### `rules:changes` and Monorepos

In monorepos, `rules:changes` can run jobs only for affected components. When a job depends on a conditional build job, design compatible rules or use `needs:optional` appropriately. If a dependency is mandatory to create a package, do not allow the package job to appear when its corresponding build is excluded.

## 13. Distinguish Artifacts and Cache in Job Design

Artifacts are outputs that need to be passed between jobs or retained for download/review. Caches primarily speed up jobs by preserving dependencies or reproducible data.

| Criterion | Artifact | Cache |
| --- | --- | --- |
| Purpose | Pass deliverables/reports between jobs and store results | Speed up jobs with reproducible data |
| Correctness | Downstream jobs may need this exact artifact | Cache misses must still run correctly |
| Examples | JAR, binary, package, JUnit report, SBOM | npm cache, Maven repository cache, compiler cache |
| Relationship | Tied to a job/pipeline and retention | Can be shared by cache key/scope |
| Security | May contain source, binaries, or internal reports | May contain re-executable files; requires trust boundaries |

Dependency cache example:

```yaml
default:
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

unit-tests:
  stage: test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Artifact output example:

```yaml
build-web:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

Do not use cache in place of artifacts required for deployment. If a package must be verified and released as the exact binary built, store it via artifacts or a package registry with appropriate retention.

## 14. Set Permission and Side-Effect Boundaries by Job

Jobs can be categorized by impact level:

| Job Group | Examples | Recommended Permissions |
| --- | --- | --- |
| Source checks | lint, unit tests | No production secrets needed |
| Build/package | compile, package | Read dependencies and write required artifacts only |
| Publish | upload package/image | Least-privilege registry token; runs on authorized refs |
| Deploy review/staging | provision app, deploy staging | Dedicated credentials for that environment |
| Deploy production | deploy release | Protected environment, approval, production token, and suitable runner |

Splitting jobs ensures credentials are granted only at the step that needs them. For instance, do not expose `PRODUCTION_DEPLOY_TOKEN` to unit tests just because an all-in-one job performs both testing and deployment.

### Do Not Place Side Effects Before Quality Gates

An easy-to-review order:

1. Validate source and config.
2. Build deliverables.
3. Test deliverables.
4. Create package/signature/metadata.
5. Publish after required gates pass.
6. Deploy by environment and approval.

If a job must create temporary resources for testing, clearly record the resource owner, cleanup, and TTL. If a job is canceled, resources should not persist indefinitely.

## 15. Manage `allow_failure`, Retry, and Timeout Explicitly

Failure/retry controls directly affect how a pipeline is interpreted:

- `allow_failure: true` lets a job fail while the pipeline can still continue/succeed per policy.
- `retry` reruns a job when failures match configured conditions; do not retry arbitrary logic errors.
- `timeout` caps the maximum runtime for a job.
- `interruptible` specifies whether a job can be auto-canceled by policy when a new pipeline starts.

Example of a non-blocking lint job on an experimental branch:

```yaml
experimental-lint:
  stage: validate
  allow_failure: true
  script:
    - ./scripts/lint-experimental.sh
```

Example retry for runner system failures:

```yaml
build-app:
  stage: build
  retry:
    max: 1
    when:
      - runner_system_failure
  timeout: 20 minutes
  script:
    - ./scripts/build.sh
```

Do not use `allow_failure: true` for security scans, signature verification, or mandatory quality gates. Do not retry deploy jobs with side effects if the script is not idempotent or if you cannot determine how far the previous run modified the environment.

## 16. Use `parallel` and `parallel:matrix` When Responsibilities Are Identical

If the same test suite must run across multiple runtimes/OSes, do not copy a job for each version. `parallel:matrix` represents the same responsibility across multiple parameter sets:

```yaml
test-runtime:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: [20, 22]
        OS_IMAGE: ["node:20-bookworm", "node:22-bookworm"]
  image: "$OS_IMAGE"
  script:
    - node --version
    - npm ci
    - npm test
```

The example above only illustrates the concept; if you need to guarantee exact version-to-image pairings, declare variable pairs per entry instead of generating an unwanted Cartesian product. A clearer way:

```yaml
test-runtime:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: "20"
        OS_IMAGE: "node:20-bookworm"
      - NODE_VERSION: "22"
        OS_IMAGE: "node:22-bookworm"
  image: "$OS_IMAGE"
  script:
    - test "$(node -p 'process.versions.node.split(".")[0]')" = "$NODE_VERSION"
    - npm ci
    - npm test
```

Each matrix instance has its own job identity/logs. Job names and variables should help readers identify which instance failed. Do not use matrix to bundle inherently different tasks, such as build, publish, and deploy, into a multi-purpose job.

## 17. Avoid Design Patterns That Make Pipelines Hard to Read

| Hard-to-Maintain Pattern | Problem | How to Improve |
| --- | --- | --- |
| One job does everything | Permissions, side effects, and failures mix together | Split validate/build/test/package/publish/deploy |
| Generic job names | Hard to understand graph with many components | Name by action and target |
| One stage per job | Long graph that fails to show major phases | Group jobs into validate/build/test/deploy |
| Repeated config copy/paste | Rules/image/tags drift across jobs | Use anchor/extends/include judiciously |
| Overly deep abstractions | Must open many files to understand a job | Keep inheritance shallow and name scripts clearly |
| Giant orchestrator script | Loses per-step status and independent retry | Split scripts per job responsibility |
| Unclear `needs` | Jobs download excess artifacts or run before prerequisites | Declare dependencies and `artifacts` explicitly |
| Overly broad `rules` | Sensitive jobs appear in wrong pipelines | Distinguish MR/branch/tag/source/protected ref |
| Using cache as deliverable | Deploy cannot be sure it uses the exact tested binary | Use artifacts/package registry |
| Over-privileged job | Test job could publish/deploy unintentionally | Separate credentials and runners by side effect |
| Overusing `allow_failure` | Green pipeline even when critical gates fail | Allow failure only on non-mandatory checks |

## 18. Review Pipelines Like Code

Before merging `.gitlab-ci.yml` changes, reviewers should be able to quickly answer:

1. Which sources trigger pipeline creation?
2. What is each job's primary responsibility?
3. What inputs does each job need and what outputs does it produce?
4. Which jobs can run in parallel?
5. Do `needs` reflect real dependencies?
6. Which artifacts are passed and which jobs need to download them?
7. Are caches reproducible and separated by trust boundary?
8. Are rules compatible with dependencies and matched to the right pipeline types?
9. Which jobs have side effects or receive secrets?
10. Who is allowed to publish/deploy and where are approval gates enforced?
11. Could retry/timeout/allow_failure hide failures or repeat side effects?
12. Can a newcomer locate scripts and understand a job's purpose without tracing layers of abstraction?

### Inspect the Merged Configuration

When using `include`, `extends`, anchors, and `default`, source YAML does not always show the complete final configuration. Use GitLab's CI Lint or Pipeline Editor to check syntax and merged configuration. Specifically check:

- Do jobs have the right `stage`, `image`, `tags`, `rules`, and `script`?
- Did `extends` drop `before_script`, `rules`, or `tags` arrays?
- Do `needs` point to jobs that exist in all pipeline types?
- Are `default` settings overridden by jobs as intended?
- Do includes resolve to the expected ref/version?
- Do sensitive jobs appear on unauthorized branches/MRs?

CI Lint confirms the configuration is valid according to the GitLab parser and checks certain pipeline logic; it does not prove scripts are safe, credentials are least-privilege, or deployments are correct. Script contents and project policies still require review.

## 19. Workflow for Improving an Existing Pipeline

When a pipeline has grown long and hard to follow, do not rewrite the entire structure at once. Proceed in small steps:

1. Map the current pipeline: stages, jobs, `needs`, artifacts, and side effects.
2. Flag jobs with multiple responsibilities or names that do not convey purpose.
3. Identify each job's inputs/outputs and true inter-job dependencies.
4. Split a multi-purpose job into smaller jobs along permission or output boundaries.
5. Move repeated shell logic into clearly named scripts.
6. Share repeated configuration with anchors/extends/includes when it reduces duplication without obscuring logic.
7. Audit rules and needs together to prevent missing job dependencies.
8. Inspect artifacts/caches and restrict permissions/secrets per job.
9. Run CI Lint, then test on a merge request or trial branch.
10. Compare the pipeline graph, duration, job count, artifacts, and troubleshooting ease before and after.

### Measure the Results of Changes

Do not measure only YAML lines removed. A pipeline is better when:

- Job names and graphs clearly communicate the work.
- Failures are isolated faster.
- Independent jobs can run in parallel.
- Retries do not repeat unnecessary side effects.
- The right artifacts flow to downstream steps.
- Secrets and permissions are granted only to jobs that need them.
- Rules are easy to verify and never create jobs with missing dependencies.
- Template changes have a predictable blast radius.

## 20. Checklist for Keeping Pipelines Readable and Maintainable

- Each job has one primary responsibility, expressible in one sentence.
- Job names state the action and component/environment.
- Stages represent major phases, not individual job names.
- `needs` describes real dependencies and avoids unnecessary ones.
- `artifacts: true/false` is declared to match the data each job needs.
- Related jobs have compatible rules; optional dependencies are used only when genuinely optional.
- Build/test/package/publish/deploy are separated by goal and side effect.
- Long scripts are moved into clearly named files in the repository.
- `extends`, anchors, and includes reduce repetition without hiding logic.
- Inheritance depth stays low; array overrides are clearly understood.
- `default` contains only truly appropriate shared settings.
- Rules distinguish pipeline source, branch, tag, and protected ref.
- Artifacts are used for traceable deliverables; cache is used only for acceleration.
- Credentials and runners are scoped to job responsibilities.
- Retry/timeout/allow_failure do not mask failures or repeat side effects.
- Matrix is used only for identical responsibilities with input variations.
- CI Lint/merged configuration is checked before merging.
- Pipelines are improved incrementally and operational outcomes are compared.

A readable pipeline lets anyone understand each job's responsibility, how data flows across steps, and under what conditions side effects are permitted without guessing. When each job has a clear goal, stages/`needs` accurately reflect dependencies, and shared configuration is reused in moderation, pipelines become easier to review, easier to debug, and safer to scale.
