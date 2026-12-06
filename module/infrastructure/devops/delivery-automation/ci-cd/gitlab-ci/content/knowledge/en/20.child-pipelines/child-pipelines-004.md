# Multi-project pipelines for cross-repository workflows

A product may be split into multiple repositories: frontend, backend, shared libraries, infrastructure, and integration test suites. Each repository has its own pipeline to test and release its part of the work. When a change requires coordinating across multiple repositories, teams need a way to launch pipelines in other projects, pass version information, and track the outcome of the entire workflow.

GitLab CI/CD supports multi-project pipelines so a pipeline in a source project can trigger a pipeline in a target project. This mechanism establishes an upstream/downstream relationship between independent projects. The source pipeline can orchestrate cross-repository steps, while each target project continues managing its own source code, runners, variables, secrets, and release rules.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with .gitlab-ci.yml, covering jobs, stages, rules, and runners through building, testing, packaging, and deploying. In the Child Pipelines chapter, learners will use trigger:project to connect repositories, control refs and variables passed downstream, wait for results according to policy, hand off outputs, and protect access across projects.

## Learning objectives

After this lesson, learners will be able to:

- Explain the upstream/downstream relationship in multi-project pipelines.
- Distinguish multi-project pipelines from parent-child pipelines.
- Configure a bridge job using trigger:project to launch a target project pipeline.
- Intentionally choose a downstream branch or tag.
- Use strategy mirror or depend to control waiting and status propagation.
- Pass required parameters without exposing secrets or accidentally overriding configurations.
- Design handoffs of packages, images, and artifacts between repositories.
- Control trigger permissions, protected refs, and cross-project pipeline cycles.

## What is a multi-project pipeline?

A multi-project pipeline is a downstream pipeline launched from an upstream pipeline in another project. For example, a release coordinator repository can trigger frontend and backend pipelines after source integration completes. Each downstream pipeline runs in its own project, on a selected ref, and according to that project's own configuration.

Key components:

- **Upstream project:** the project containing the pipeline that initiates the cross-repository workflow.
- **Downstream project:** the project that receives the request and runs its own pipeline.
- **Trigger job (bridge job):** the job specifying the target project and ref to run; GitLab displays it as a bridge to the downstream pipeline.
- **Downstream pipeline:** the new pipeline created in the target project.
- **Pipeline graph:** the GitLab UI visualizing the relationship between the source pipeline and triggered pipelines.

Basic flow diagram:

~~~mermaid
flowchart TD
    A[Upstream pipeline: release coordinator] --> B[Bridge job: trigger frontend]
    A --> C[Bridge job: trigger backend]
    B --> D[Downstream pipeline: frontend]
    C --> E[Downstream pipeline: backend]
    D --> F[Frontend image/package]
    E --> G[Backend image/package]
    F --> H[Release integration]
    G --> H
~~~

An upstream pipeline can trigger multiple independent downstream pipelines. If the bridge jobs are in the same stage, they can launch in parallel. Subsequent stages start only once the preceding bridge jobs reach an acceptable status according to the configured strategy.

## How do multi-project and parent-child pipelines differ?

Both mechanisms create downstream pipelines, but their ownership boundaries differ:

| Criterion | Parent-child pipeline | Multi-project pipeline |
|---|---|---|
| Configuration location | Same project as the parent pipeline | Different project from the source pipeline |
| Repository | Shares the same repository | Each project has its own repository |
| Source code/ref | Usually uses the parent pipeline's commit/ref | Uses a selected branch or tag in the target project |
| Purpose | Split a large pipeline into smaller parts by directory or component | Coordinate workflows across repositories and owning teams |
| Access permissions | Follows the current project's permissions | Requires permission to launch pipelines in the target project |
| Declaration | trigger:include | trigger:project |

Choose parent-child when tasks belong to the same repository and share the same source lifecycle. Choose multi-project when frontend, backend, infrastructure, or libraries are managed independently with separate release schedules and access controls.

## Triggering downstream with trigger:project

A bridge job uses the trigger keyword and the project field to specify the target project. The branch field selects the ref on which the downstream pipeline will run:

~~~yaml
stages:
  - validate
  - components
  - release

validate_release:
  stage: validate
  script:
    - ./ci/validate-release.sh

trigger_frontend:
  stage: components
  trigger:
    project: acme/product/frontend
    branch: main

trigger_backend:
  stage: components
  trigger:
    project: acme/product/backend
    branch: main

release_summary:
  stage: release
  script:
    - ./ci/create-release-summary.sh
~~~

In this example:

1. The upstream pipeline validates release conditions.
2. Two bridge jobs trigger pipelines in the frontend and backend projects on the main branch.
3. GitLab creates a downstream pipeline for each project.
4. If no strategy is configured to wait for downstream, the bridge jobs may complete as soon as the downstream pipelines are created; the next stage does not necessarily wait for all downstream pipelines to finish.

Projects can be specified by full path such as group/subgroup/project. On the same GitLab instance, ensure the project path is accurate and the target project is accessible under the triggering user's permissions.

### Choosing the downstream ref

The ref determines the configuration version and source code the downstream pipeline runs against. Choose the ref according to the target repository's release conventions:

- Use the default or integration branch for continuous testing.
- Use a protected branch when pipelines are only allowed from controlled branches.
- Use a release tag when reproducing a specific component or service version.
- Use the upstream branch name only if the target repository guarantees that a matching branch exists.

Do not assume an upstream branch always exists downstream. For example, a feature/new-checkout branch in the coordinator repository may not exist in the backend repository. If synchronized multi-branch testing is needed, define naming conventions and verify ref existence before triggering.

For production releases, pinning downstream to a reviewed release tag or ref is generally more reproducible than always running a moving branch. When using tags, protect tags and restrict who can create or modify release refs per project policy.

## Waiting for downstream and propagating status

A bridge job can simply launch the downstream pipeline or wait for it to finish. Choose a strategy suited to what the upstream pipeline represents.

### No strategy specified

When no strategy is specified, the bridge job may succeed as soon as GitLab creates the downstream pipeline. The upstream pipeline can move on to the next stage while the downstream pipeline is still running. This suits cases where upstream only issues a launch command and does not need the downstream outcome to determine its own status.

Do not use this behavior if a later release stage must wait for all projects to complete testing or deployment.

### strategy: mirror

GitLab supports the mirror strategy starting in version 18.2. The bridge job waits for the downstream pipeline to finish and mirrors its status. This is the preferred choice when upstream needs to represent the overall outcome of a cross-repository workflow:

~~~yaml
trigger_frontend:
  stage: components
  trigger:
    project: acme/product/frontend
    branch: main
    strategy: mirror
~~~

If downstream fails, the bridge job reflects a failed status and upstream cannot treat that stage as successful. If downstream succeeds, the bridge job succeeds. Downstream status is reflected in the pipeline graph so viewers can trace failing projects.

### strategy: depend

The depend strategy also waits for downstream completion and propagates results back to the bridge job. It is a compatibility choice for older GitLab setups; current GitLab documentation recommends mirror when the instance version supports it. depend has some differences in how statuses are reflected, especially manual statuses, so the two strategies should not be treated as identical.

~~~yaml
trigger_backend:
  stage: components
  trigger:
    project: acme/product/backend
    branch: main
    strategy: depend
~~~

Check the GitLab instance version before using mirror. If the instance does not yet support mirror, use depend according to that version's documentation and test how the pipeline handles manual, skipped, and failed jobs.

## Orchestrating multiple projects in one pipeline

An orchestrator pipeline can trigger multiple downstream pipelines in parallel and then run an aggregation step only once all bridge jobs meet requirements:

~~~yaml
stages:
  - validate
  - components
  - integration

validate_release:
  stage: validate
  script:
    - ./ci/validate-release.sh

trigger_frontend:
  stage: components
  variables:
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_ID: "$CI_PIPELINE_ID"
    RELEASE_VERSION: "$CI_COMMIT_TAG"
  trigger:
    project: acme/product/frontend
    branch: main
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never

trigger_backend:
  stage: components
  variables:
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_ID: "$CI_PIPELINE_ID"
    RELEASE_VERSION: "$CI_COMMIT_TAG"
  trigger:
    project: acme/product/backend
    branch: main
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never

integration_check:
  stage: integration
  script:
    - ./ci/check-release-components.sh "$RELEASE_VERSION"
~~~

Both bridge jobs sit in the same stage, so they can run concurrently. With strategy mirror, each bridge job waits for its respective downstream pipeline to finish. The integration stage executes only after the bridge jobs in the components stage succeed according to pipeline rules.

Limiting triggers to tags prevents every branch push from launching a release workflow. In real projects, add tag validity checks, protected tags, and appropriate workflow rules. Do not rely solely on a user-supplied tag name to grant production permissions.

## Passing variables and parameters downstream

A downstream pipeline may need to know the release version, source project, or upstream pipeline for logging and package retrieval. Variables can be declared on the bridge job:

~~~yaml
trigger_service:
  stage: components
  variables:
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_URL: "$CI_PIPELINE_URL"
    RELEASE_VERSION: "$CI_COMMIT_TAG"
  trigger:
    project: acme/product/service
    branch: main
    strategy: mirror
~~~

Variables declared on a bridge job can be passed downstream as pipeline variables. Use clear prefixes like UPSTREAM_ or RELEASE_ to avoid colliding with the target project's own variables.

### Controlling forward behavior

The forward field determines which types of upstream variables are forwarded:

~~~yaml
trigger_service:
  stage: components
  variables:
    RELEASE_VERSION: "$CI_COMMIT_TAG"
  trigger:
    project: acme/product/service
    branch: main
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
~~~

- yaml_variables controls forwarding variables defined in the upstream YAML configuration.
- pipeline_variables controls forwarding pipeline variables supplied when creating the upstream pipeline, such as via the UI, API, or schedule.
- Disable unneeded variable categories to avoid sending unexpected parameters to the target project.

Forwarded variables can take high precedence and override variables of the same name downstream. Therefore:

- Use namespaced variable names; avoid generic names like ENV, TOKEN, or VERSION if the target project already uses them.
- Pass only parameters needed for the downstream contract.
- Do not forward all pipeline variables if upstream accepts inputs from users or untrusted sources.
- Do not pass passwords, private keys, or long-lived tokens using trigger variables.
- Let downstream fetch its own secrets from CI/CD settings, a secret manager, or OIDC under the downstream job's own identity.

If downstream requires a mandatory value, document the variable name, type, and meaning clearly in the contract between both projects. Inspect the merged configuration and logs to verify the variable is received accurately without exposing sensitive content.

## Handing off packages and artifacts between repositories

Multi-project pipelines do not automatically share workspaces or all artifacts between two projects. Each job runs in the isolated workspace of its own project and pipeline. Therefore, design an explicit handoff mechanism.

Common options:

| Mechanism | When suitable | Notes |
|---|---|---|
| Container Registry | Handing off container images | Use immutable tags or digests; downstream pulls the exact image |
| Package Registry | Handing off built packages or libraries | Use explicit versions and proper read/write permissions |
| Generic package or object storage | Handing off build files, manifests, or bundles | Identify by release version and verify checksums |
| Job artifacts via API or appropriate needs:project mechanics | Retrieving files produced by another project's job | Specify project, ref, job, and permission policy clearly; do not assume it automatically targets the current pipeline |

For cross-repository releases, publish packages/images with immutable versions or digests. Upstream passes that identifier downstream; downstream fetches the exact output, verifies checksums or signatures, and proceeds with deployment.

Avoid passing only a branch name and letting downstream pull latest, as branch contents can shift between runs. A release manifest might record:

~~~yaml
release:
  version: "2.4.0"
  frontend_image: "registry.example.com/acme/frontend@sha256:..."
  backend_image: "registry.example.com/acme/backend@sha256:..."
  source_pipeline: "https://gitlab.example.com/acme/release/-/pipelines/12345"
~~~

The manifest should be generated from tested outputs and stored in a location with appropriate access controls. Never put credentials inside the manifest.

### Using needs:project when artifacts from another project are needed

GitLab supports needs:project so a job can fetch artifacts from a job in another project on a specified ref when configuration and permissions allow. This mechanism retrieves artifacts from the latest successful pipeline matching that project/ref/job; it does not wait for the current upstream pipeline to finish. Therefore, if the exact artifact of a specific release run is required, use immutable versions or an exact identifier rather than assuming latest always belongs to the pipeline that just triggered it.

Before using it, verify artifact read permissions, job name, ref, and project path. If downstream needs to call the API or download artifacts using CI_JOB_TOKEN, configure the target project's job token permissions/allowlist as required; grant only needed permissions.

## Access permissions and protecting target projects

A multi-project pipeline is a cross-project action, so both the triggering user's permissions and the target project's policies matter. The downstream pipeline runs with the permissions of the user who triggered the upstream pipeline. That user must have permission to run pipelines in the target project; protected branches, protected tags, protected variables, and environment approvals still apply per the target project's configuration.

Before connecting two projects, verify:

- The user or account launching upstream has permission to create pipelines in downstream.
- The target project allows the selected ref and it is not unexpectedly restricted.
- Protected variables are only exposed on protected refs.
- Runners attached to the target project have the required permissions and network access.
- The job token allowlist is expanded only if downstream genuinely needs to call the API or read source project resources.
- Users cannot abuse a low-trust pipeline to trigger a deploy job holding production privileges.

Do not embed personal access tokens or pipeline trigger tokens inside .gitlab-ci.yml. With trigger:project, use bridge jobs and GitLab's built-in permission model. If external API integration outside GitLab is required, manage a dedicated token in a secret store, limiting its scope and lifetime.

## Safe release orchestration

A well-designed orchestrator pipeline clearly defines ordering and conditions:

1. Validate the release version and source repository state.
2. Determine the specific ref or version for each target project.
3. Trigger downstream with namespaced parameters.
4. Wait for results if the release depends on downstream testing or builds.
5. Collect packages/images by immutable digest or version.
6. Verify component compatibility and manifests.
7. Run release or deployment steps only when all mandatory downstream pipelines succeed.
8. Record pipeline URLs, commits, package versions, and image digests for auditing.

If a downstream pipeline is optional, express that clearly via rules or allow_failure by design. Do not let an optional component's failure accidentally block the entire release; likewise, do not mark a release successful when a mandatory component has not finished.

## Avoiding loops and unintended triggers

One project can trigger another; if downstream triggers back upstream without a stopping condition, the system can create a pipeline loop. Example:

~~~text
Project A -> Project B -> Project A -> Project B -> ...
~~~

To prevent this:

- Establish a single orchestrator project or a clear one-way dependency direction.
- Never let downstream trigger upstream back for the same release event.
- Use rules based on pipeline source, ref, and orchestration variables to prevent re-triggering.
- Pass a correlation ID or release version to identify the same orchestration run.
- Review the pipeline graph whenever adding a new connection.
- Do not rely on user-editable variables as the sole mechanism to bypass controls.

Beyond loops, a change in a library project can trigger multiple consumers. Control pipeline counts, concurrency limits, and release rules to prevent overloading Runners or registries.

## Monitoring and handling downstream failures

When a downstream pipeline fails to be created, check the project path, ref, triggering user permissions, and target project policies. When downstream is created but fails, open the bridge job in the upstream pipeline and follow the link to the downstream project and job.

Common scenarios:

- **Bridge job fails to create a pipeline:** wrong project path, missing ref, or triggering user lacks permissions.
- **Downstream blocked by workflow/rules:** target project config does not allow that pipeline type or ref.
- **Downstream pipeline succeeds while upstream already moved on:** bridge job lacks a waiting strategy.
- **Downstream fails while upstream stays green:** check strategy and how the source pipeline handles bridge job status.
- **Variables missing downstream:** check job variables declaration, forward settings, and variable names.
- **Downstream uses wrong package:** check passed version/digest, ref, and artifact source.
- **Job token rejected:** check allowlist, resource read permissions, and token policies of source/target projects.

When using strategy mirror, downstream status is mirrored in the bridge job. When using depend, verify manual/skipped edge cases for your GitLab version. When no strategy is used, upstream only knows downstream was created; tracking results requires a separate mechanism.

## Complete example: release coordinator

Suppose project acme/release coordinates frontend and backend releases. Both target projects have a release branch and accept the RELEASE_VERSION variable. Orchestrator pipeline:

~~~yaml
stages:
  - validate
  - downstream
  - finalize

validate_tag:
  stage: validate
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never
  script:
    - ./ci/validate-version.sh "$CI_COMMIT_TAG"

frontend_release:
  stage: downstream
  variables:
    RELEASE_VERSION: "$CI_COMMIT_TAG"
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_URL: "$CI_PIPELINE_URL"
  trigger:
    project: acme/product/frontend
    branch: release
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never

backend_release:
  stage: downstream
  variables:
    RELEASE_VERSION: "$CI_COMMIT_TAG"
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_URL: "$CI_PIPELINE_URL"
  trigger:
    project: acme/product/backend
    branch: release
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never

finalize_release:
  stage: finalize
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never
  script:
    - ./ci/verify-release-manifest.sh "$CI_COMMIT_TAG"
    - ./ci/publish-release-record.sh "$CI_COMMIT_TAG"
~~~

In each target project, the pipeline can validate the passed variables and execute the release:

~~~yaml
stages:
  - validate
  - build
  - publish

validate_release_input:
  stage: validate
  script:
    - test -n "$RELEASE_VERSION"
    - test -n "$UPSTREAM_PROJECT_PATH"
    - ./ci/validate-release-input.sh "$RELEASE_VERSION"

build_image:
  stage: build
  needs:
    - validate_release_input
  script:
    - ./ci/build-image.sh "$RELEASE_VERSION"

publish_image:
  stage: publish
  needs:
    - build_image
  script:
    - ./ci/publish-image.sh "$RELEASE_VERSION"
~~~

This is an illustrative template: the scripts and branches must exist in real repositories. Target projects still need their own credentials to push images; upstream only passes the version and traceability metadata. Protected tags in the release project and permissions to launch downstream pipelines must be configured appropriately.

## Key takeaways

- Multi-project pipelines use bridge jobs with trigger:project to launch pipelines in other repositories.
- Downstream runs on a ref in the target project; an upstream branch does not automatically exist in the target project.
- Parent-child fits splitting pipelines within the same project; multi-project fits coordinating independent repositories.
- Without a strategy, a bridge job can finish as soon as downstream is created; use mirror or depend if upstream must wait.
- mirror is supported starting in GitLab 18.2 and is the recommended choice when downstream status needs to be reflected.
- Forward only needed variables, use namespaced names, and never pass secrets via trigger variables.
- Workspaces and artifacts are not automatically shared across projects; use registries, packages, or explicitly identified artifact mechanisms.
- The triggering user's permissions, protected refs, variables, and Runners in the target project govern what downstream can run and access.
- Design one-way dependency directions, avoid pipeline loops, and retain traceability metadata for every release.

## Self-check questions

1. How do multi-project pipelines differ from parent-child pipelines regarding repositories and access permissions?
2. How does a bridge job using trigger:project without a strategy behave regarding waiting for downstream?
3. When should strategy mirror be used, and what should be checked on older GitLab instances?
4. Why should you avoid forwarding all pipeline variables or secrets downstream?
5. If downstream needs a package produced by upstream, why should an immutable version or digest be passed rather than just a branch name?
6. Pipeline A triggers B and B triggers A back. Which practices prevent such loops?
