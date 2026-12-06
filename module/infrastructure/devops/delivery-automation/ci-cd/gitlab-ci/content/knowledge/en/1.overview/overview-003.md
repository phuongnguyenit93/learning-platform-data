# Flow from Source Code Change to Verification, Packaging, and Deployment

In module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, learners practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`: declaring jobs, stages, rules, and runners; automating software builds, tests, packaging, and deployment; and managing artifacts, caching, secrets, merge requests, and release environments. This lesson describes the path of a source code change through a pipeline, explains the role of each component, and illustrates it with a configuration that can be adapted for real-world projects.

After this lesson, learners can:

- Describe how a commit or merge request triggers a pipeline.
- Distinguish pipeline, stage, job, and runner; explain execution order.
- Use `workflow: rules`, `rules`, and `needs` to control workflow execution.
- Organize verification steps, builds, and output storage using artifacts.
- Distinguish artifacts from cache and identify which data needs to be retained.
- Design control gates before deploying to staging or production.

## 1. From Source Code Change to Pipeline

A software change usually begins when a developer creates a branch, modifies source code, runs local checks, and then commits and pushes to GitLab. A commit captures a specific state of the source code. Upon receiving an eligible event, GitLab reads the `.gitlab-ci.yml` configuration in the repository, determines the pipeline and jobs to run, and queues the jobs for runners to execute.

The overall flow can be visualized as follows:

```mermaid
flowchart TD
    A[Source code change] --> B[Commit and push or create merge request]
    B --> C[GitLab reads .gitlab-ci.yml]
    C --> D[Apply workflow and rules]
    D --> E[Pipeline consisting of jobs]
    E --> F[Runner executes checks and tests]
    F --> G{Checks pass?}
    G -->|No| H[Display errors for fixing]
    G -->|Yes| I[Build and package]
    I --> J[Store artifact or image]
    J --> K[Deploy to staging]
    K --> L[Verify and approve release]
    L --> M[Deploy to production]
```

This is a conceptual flow. Real-world pipelines may skip or add steps depending on event type, branch, protection rules, and application architecture. For example, a merge request pipeline typically focuses on verifying changes; a pipeline on the default branch may deploy to staging; and a pipeline created from a release tag may wait for an authorized user to confirm production deployment.

Common events that trigger pipelines include:

| Event | Common Purpose |
| --- | --- |
| Push to a branch | Verify newly committed changes. |
| Create or update a merge request | Verify source code prior to merging. |
| Push a tag | Confirm a version and prepare for release. |
| Schedule | Run periodic checks, such as regression tests or dependency scans. |
| Manual or API trigger | Support intentional actions or integration with external systems. |

`.gitlab-ci.yml` is the pipeline description stored alongside source code. As a result, changes to the CI/CD process can be reviewed via merge requests, tracked with Git, and applied consistently across project versions.

## 2. Pipeline, Stage, Job, and Runner

These four concepts are interconnected, each with distinct responsibilities:

| Component | Role | Example |
| --- | --- | --- |
| Pipeline | A single run of the CI/CD workflow created by an event or action. | Pipeline for commit `a1b2c3d`. |
| Stage | Groups work into phases and defines overall order between groups. | `verify`, `test`, `package`, `deploy`. |
| Job | A unit of work with its own script, environment, and status. | `lint`, `unit_test`, `build`. |
| Runner | An agent that picks up jobs from GitLab and runs their commands. | A runner using Docker executor or Kubernetes executor. |

A pipeline can contain multiple stages; each stage has one or more jobs. By default behavior, GitLab waits for jobs in the current stage to complete successfully before moving to the next stage. Jobs in the same stage can run in parallel if enough runners are available and they are not constrained by other dependencies. If a job fails, subsequent stages are usually skipped unless the configuration defines custom error-handling rules.

The runner is where commands are actually executed. GitLab orchestrates the job, while the runner provides resources such as CPU, memory, operating system, build tools, and network connectivity. Runners can be configured at the instance, group, or project level, and can use executors such as Shell, Docker, or Kubernetes. If a job requires tags that no available runner satisfies, the job stays in the `pending` state. If `image` is configured, an executor supporting container environments such as Docker or Kubernetes is required; the Shell executor does not automatically create containers from the `image` field.

A job typically includes the following sections:

- `stage`: the phase to which the job belongs.
- `image`: the container environment for running commands, if supported by the executor.
- `before_script`: preparation commands executed before `script`.
- `script`: the main commands of the job.
- `after_script`: cleanup or post-script processing commands.
- `artifacts` and `cache`: mechanisms for storing outputs to pass forward or data that speeds up subsequent runs.
- `rules`, `needs`, `when`, `allow_failure`: execution conditions, dependencies, and result handling.

Job statuses such as `pending`, `running`, `success`, `failed`, `canceled`, or `skipped` help the development team determine whether a pipeline is waiting for a runner, executing, or has encountered an error.

## 3. Controlling Flow with workflow, rules, and needs

`workflow: rules` decides whether a pipeline is created for the current event. Job-level `rules` determines whether a job is included in the pipeline and whether it runs automatically, manually, or under specific conditions. Rules are evaluated from top to bottom; the first matching rule determines the outcome.

For example, a project can prioritize merge request pipelines, run pipelines for tags, and avoid simultaneously creating a branch pipeline when that branch already has an open merge request:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
```

In this example, merge request pipelines are accepted first. Tag pipelines are also accepted. For a branch that has an open merge request, the third rule skips the pipeline triggered by pushing to the branch to limit duplicate runs; the merge request pipeline is still created. Other branches are allowed to create pipelines.

Several built-in variables commonly used in conditions:

| Variable | Meaning |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Source that triggered the pipeline, e.g., `push`, `merge_request_event`, `schedule`, or `web`. |
| `CI_COMMIT_BRANCH` | Branch name of the commit when the pipeline runs on a branch. |
| `CI_COMMIT_TAG` | Tag name when the pipeline runs for a tag. |
| `CI_DEFAULT_BRANCH` | Default branch name of the repository. |
| `CI_COMMIT_SHORT_SHA` | Shortened SHA of the current commit. |
| `CI_OPEN_MERGE_REQUESTS` | Information about open merge requests associated with the branch. |

`needs` declares which jobs a job depends on. When using `needs`, the pipeline can execute as a dependency graph (DAG): a job starts as soon as the jobs declared in `needs` complete, rather than waiting for the entire previous stage. `needs` can also explicitly specify which artifacts to download from dependent jobs. Only genuinely necessary relationships should be declared so the graph remains easy to understand and jobs do not run before their inputs are ready.

Example:

```yaml
deploy_staging:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh staging dist/
```

The `deploy_staging` job requires the output of `build`. GitLab downloads the artifact from that job so the deployment script can use the `dist/` directory.

## 4. Verifying Source Code and Building Release Packages

Verification steps should detect errors early, before the team spends resources on packaging or deployment. Depending on the project type, a pipeline may include:

1. **Formatting and code quality checks:** formatters, linters, type checks, and coding conventions.
2. **Unit tests:** verifying that individual functions or small components behave as expected.
3. **Integration tests:** testing collaboration between components, services, or databases.
4. **End-to-end tests:** simulating user behavior across critical flows.
5. **Security and dependency checks:** finding known vulnerabilities, accidentally committed secrets, or insecure configurations.
6. **Build:** compiling or creating deployable outputs, such as a static directory, binary package, or container image.

Each check type should have its own job and logs so developers know which step failed. A required check failing usually causes the pipeline to fail and prevents release steps from proceeding. For an informational check, a team can set `allow_failure: true`, while keeping in mind that the job will no longer act as a release-blocking gate.

Builds should produce outputs identifiable by commit or version. For web applications, the output may be a `dist/` directory; for backend applications, a JAR file, binary, or deployment package; for containerized applications, an image pushed to a Container Registry. Whenever possible, build once and promote the same artifact across environments. If staging and production are rebuilt independently, the two environments may receive different packages even though both originate from the same commit.

## 5. Artifacts and Cache

Both artifacts and cache store data across jobs or runs, but they serve two different purposes:

| Criterion | Artifact | Cache |
| --- | --- | --- |
| Purpose | Store job output for download, inspection, or transfer to downstream jobs. | Speed up execution by reusing regenerable data. |
| Examples | `dist/`, binary files, test reports. | Package download caches for npm, pip, or Maven. |
| Reliability | Output tied to a specific run; has a configured retention period. | May be overwritten or absent; jobs must still run properly on a cache miss. |
| Usage | Use `artifacts` and `needs` or artifact download mechanisms. | Use `cache` with an appropriate key and paths. |

Cache should not be used as a delivery channel for release packages because cache restoration is not guaranteed. Conversely, there is no need to store every dependency folder as an artifact if the goal is solely to reduce download time. Cache needs an appropriate key, typically based on a lockfile, so dependency version changes create a new cache. The pipeline must still run properly when the cache is empty or cleared.

Example of storing a build package:

```yaml
build:
  stage: package
  script:
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week
```

Here, the artifact contains the `dist/` directory and a name tied to the commit. The one-week expiration is only an example; it should be adjusted based on review cycles, release timelines, and project storage requirements. For packages that must persist long-term or be deployed repeatedly, packages or container images can be pushed to a registry and referenced by immutable version or digest.

## 6. Deploying Across Environments and Protecting Secrets

Deployment environments represent where the application runs, such as `development`, `staging`, and `production`. GitLab environments help track deployments by environment, commit, and pipeline. A common flow is deploying automatically to staging after building on the default branch, verifying the application in staging, and then requiring an authorized person to confirm before deploying to production from a release tag.

A deployment job typically requires:

- The artifact or image produced in the build step.
- Target environment details and necessary tools.
- Access permissions granted to the runner or job.
- An appropriate environment to track deployment history.
- Rules defining when deployment is automatic and when manual action is required.

Sensitive data such as tokens, passwords, SSH keys, and registry credentials must be stored in CI/CD variables or an integrated secret manager. Do not commit secrets to the repository, print secrets to logs, or pass secrets through artifacts. For GitLab variables, consider enabling `masked` and `protected`, setting an appropriate environment scope, and restricting who can edit variables. `protected` variables are only provided to pipelines running on protected refs; therefore, corresponding release branches or tags must be protected. The `production` environment can be protected to restrict who can deploy.

A manual job can create a confirmation gate before release:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production dist/
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
      allow_failure: false
```

`when: manual` requires a user to trigger the job. `allow_failure: false` makes the manual job a mandatory step for the pipeline to be considered successful. Actual trigger permissions also depend on project permissions, protected environment configuration, and the team's approval policy.

Deployments need a recovery plan if a new version fails. Depending on architecture, the team can redeploy the artifact of a previous stable version, shift traffic back to the old version, or perform a rollback using platform tools. Deployed versions must be recorded so recovery can identify the exact package to use.

## 7. Complete Pipeline Example

The example below describes a Node.js application that has `lint`, `test`, and `build` scripts in `package.json`, produces output in `dist/`, and has a deployment script at `scripts/deploy.sh`. Command names and paths are illustrative assumptions; replace them with actual repository commands. Deployment jobs also require an image and tools matching the target platform.

```yaml
stages:
  - verify
  - test
  - package
  - deploy

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

.node_job:
  image: node:22-alpine
  before_script:
    - npm ci --cache .npm --prefer-offline
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

lint:
  extends: .node_job
  stage: verify
  script:
    - npm run lint

unit_test:
  extends: .node_job
  stage: test
  script:
    - npm test

build:
  extends: .node_job
  stage: package
  script:
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week

deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh staging dist/
  environment:
    name: staging
    url: https://staging.example.com
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh production dist/
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
      allow_failure: false
```

In this configuration:

- `stages` orders the phases into verification, testing, packaging, and deployment.
- `.node_job` is a hidden job used as a shared template. Jobs extending it use Node.js, install dependencies, and share the npm cache based on `package-lock.json`.
- `lint` and `unit_test` check quality before building. If a required job fails, subsequent release steps do not execute under the default flow.
- `build` generates `dist/` and stores it as an artifact named with the commit.
- `deploy_staging` is included only in pipelines on the default branch. `needs` requests the `build` artifact to deploy.
- `deploy_production` appears only in tag pipelines and requires manual triggering by a user.
- `CI_COMMIT_SHORT_SHA`, `CI_COMMIT_TAG`, and `CI_DEFAULT_BRANCH` are predefined GitLab variables.

In a real environment, `alpine:3.21` is only an example image. If deployment scripts need SSH, `curl`, `bash`, `kubectl`, Helm, or cloud-provider-specific tools, choose an image that includes those tools or install them in the job. Credentials must be retrieved from protected variables configured in GitLab; scripts should not contain hardcoded keys or tokens.

## 8. Tracking Pipelines by Change Type

With the example configuration above, pipeline behavior can be read across three main scenarios:

| Scenario | Expected Jobs | Release Outcome |
| --- | --- | --- |
| Merge request created or updated | `lint`, `unit_test`, `build` | Does not deploy to staging or production. Pipeline results support the merge decision. |
| Push to default branch, no open merge request | `lint`, `unit_test`, `build`, `deploy_staging` | Automatically deploys the artifact to staging if prior steps succeed. |
| Push a tag | `lint`, `unit_test`, `build`, `deploy_production` | Production waits for an authorized user to manually trigger the job. |

For merge request pipelines to genuinely protect code quality, the team must enable appropriate merge request pipeline settings and set a policy requiring pipelines to succeed before merging. The production deployment job also needs to be restricted by access permissions and protected environments; `when: manual` by itself does not replace permission management.

After a pipeline runs, the pipeline page provides overall status and a job graph. Open the logs of failed jobs to identify the failing command, variable, or dependency. When investigating, distinguish YAML syntax errors, runner errors, script errors, test failures, and permission errors because each category has a different remediation path.

## 9. Troubleshooting Common Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Pipeline is not created | `workflow: rules` does not match the event or pipeline type rule. | Check `CI_PIPELINE_SOURCE`, branch/tag, and rule ordering. |
| Job stays pending for a long time | No available runner, runner is paused, or tags do not match. | Check runners assigned to the project, runner status, and job `tags`. |
| Job reports configuration error | Invalid YAML syntax or invalid configuration fields. | Use CI Lint in GitLab and inspect the reported error location. |
| Build command not found | Image lacks the runtime or script depends on uninstalled paths/tools. | Check `image`, `before_script`, execute permissions, and working directory. |
| Downstream job cannot find build files | Artifact not declared, expired, or downstream job does not download artifacts. | Check `artifacts.paths`, `expire_in`, and `needs: artifacts`. |
| Pipeline is slow despite caching | Cache key changes constantly, cache fails to restore, or job caches the wrong path. | Check key, paths, and cache logs; ensure the job still runs properly on an empty cache. |
| Deployment denied due to permissions | Protected variable unavailable on current ref or triggering user lacks deploy permission. | Check protected branches/tags, CI/CD variables, and environment permissions. |

After fixing an error, re-run the pipeline on the exact matching event type. A successful run on a regular branch does not prove that tag or merge request pipelines also work, because variables and rules differ by source.

## 10. Principles for Designing Maintainable CI/CD Flows

- Split the pipeline into small jobs with clear purposes so logs and statuses remain readable.
- Place fast checks early in the flow to detect errors before building or deploying.
- Use `rules` to explicitly state which jobs run on merge requests, the default branch, and release tags.
- Use `needs` when expressing direct dependencies and transferring specific artifacts between jobs.
- Use artifacts for outputs that must be inspected or deployed; use cache for regenerable data to speed up runs.
- Tie build packages to a commit or version, and prioritize promoting the same verified package across environments.
- Store secrets in secure variable management mechanisms, limit scope and access permissions, and avoid exposing them in logs.
- Protect the production environment and clearly define who can approve or trigger deployments.
- Track deployment history and prepare a way to restore a stable version when a release fails.

When these principles are expressed in `.gitlab-ci.yml`, every source code change passes through an observable and repeatable workflow: GitLab determines the right pipeline, runners execute verification steps, the build job creates a traceable package, artifacts are delivered to target environments, and control gates determine when a release takes place.
