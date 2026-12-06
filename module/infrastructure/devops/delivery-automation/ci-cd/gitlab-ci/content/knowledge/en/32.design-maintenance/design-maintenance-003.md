# Building Contracts for Shared Templates or Components

In an organization with many repositories, teams often repeat the same CI/CD configuration: installing dependencies, running lint, testing, security scanning, building images, exporting reports, or deploying. Copying YAML across projects creates many near-identical variants. When a bug needs fixing or a tool needs updating, every copy must be hunted down and edited separately; over time, pipelines drift and behavior becomes unpredictable.

Templates and CI/CD components package shared workflows so multiple projects can reuse them. However, simply putting a YAML file into a shared repository is not enough to create a reliable building block. Consumers need to know how to configure it, the component needs to know what it can assume, and both sides must agree on which jobs are created, which stages are used, which variables are read, which artifacts are produced, and how version changes are managed.

A contract for a shared template or component describes the interface and behavior consumers can rely on. A good contract enables a component to be reused without colliding with existing pipelines, leaking secrets, imposing unexpected Runners or permissions, and allows upgrades through a compatible workflow.

This lesson belongs to the hands-on module for designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. In the Design and Maintenance chapter, learners define contracts for shared templates or components, declare typed inputs with defaults, standardize job/variable naming, document dependencies and outputs, test with consuming projects, and manage versions safely.

## Learning Objectives

After this lesson, learners can:

- Distinguish CI/CD templates from CI/CD components and choose the right reuse mechanism.
- Define the consumer, provider, scope of responsibility, and interface of a component.
- Declare `spec:inputs` with descriptions, data types, default values, and valid value sets.
- Distinguish inputs from CI/CD variables and secrets.
- Design job names, variables, cache keys, and artifact paths to avoid collisions.
- Publish requirements for stages, Runners, images, networking, permissions, and GitLab versions.
- Describe outputs, artifacts, reports, exit status, and failure behavior.
- Test components in both the provider project and consuming projects.
- Apply semantic versioning, deprecation, and compatible release workflows.

## Templates, Components, and Reused Configuration

GitLab supports multiple ways to bring external configuration into a pipeline. They share YAML reuse in common, but differ in distribution and version management.

| Reuse Mechanism | How Referenced | Common Scope |
|---|---|---|
| GitLab-provided template | `include:template` | Standard workflows maintained by GitLab, such as security scans or Auto DevOps |
| File in the same repository | `include:local` | Splitting a large pipeline into smaller files within one project |
| File from another project | `include:project` with file and ref | Sharing internal configuration across repositories |
| CI/CD component | `include:component` with component path and version | Reusable configuration unit with published inputs and versions |

A template is typically an included configuration file. A component is a packaged configuration unit published with an interface, versioning, documentation, and tests. Components can be published to the CI/CD Catalog so consumers can discover and consume them by version.

Example of including a file from another project:

~~~yaml
include:
  - project: platform/ci-templates
    ref: v2.3.0
    file: /templates/node-test.yml
~~~

Example of including a component:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: api
      stage: test
      node-image: node:22
~~~

The consumer specifies the component, version, and required inputs. The component's YAML is responsible for generating jobs according to the published contract. Consumers should not depend on undocumented internal details such as temporary variable names, workspace directories, or how the component structures helper jobs.

## What Is a Contract?

A contract is a testable description of how a component is used and what it commits to doing. A contract is not merely an input list. It covers assumptions, preconditions, behavior, outputs, permissions, and operational limits.

A shared contract should answer:

1. Which task does the component solve, and which tasks does it not solve?
2. Which inputs must the consumer provide?
3. What types, formats, defaults, and constraints apply to each input?
4. Which jobs does the component create, and which stages does it use?
5. Which Runners, images, executors, networks, or services are required?
6. Which variables or secrets does the component read?
7. Which artifacts, reports, or side effects does the component produce?
8. When conditions are invalid or tools fail, how does the job behave?
9. What are the minimum GitLab and Runner versions?
10. What counts as a compatible change, and how are versions upgraded?

You can picture the contract as the boundary between consumer and provider:

~~~mermaid
flowchart LR
    A[Consumer project] -->|Inputs, variables, permissions| B[Component contract]
    B --> C[Reusable CI/CD component]
    C -->|Jobs, reports, artifacts, status| A
    D[GitLab version, Runner, network] --> C
    E[Version, tests, documentation] --> B
~~~

The consumer is responsible for selecting a version, passing configuration, and granting appropriate permissions. The provider is responsible for maintaining the published interface, testing the component, and documenting changes. Both sides must agree on who owns secrets, artifacts, and side effects.

## Define Responsibility Boundaries

A component should do one clear task well, such as:

- Running lint and unit tests for a Node.js application.
- Building a container image and exporting the image digest.
- Running a suite of security checks.
- Packaging a release manifest.
- Deploying a built artifact to an environment.

Avoid bundling lint, test, build, deploy, rollback, and notifications into one massive component when consumers only need part of it. An overly broad component tends to have many inputs, many assumptions, and broad permissions. It is hard to test, and every small edit can affect all projects.

### Consumer and Provider

| Party | Responsibility |
|---|---|
| Provider | Define the interface, implement jobs, document requirements, test, release versions, and handle deprecation |
| Consumer | Select versions, pass inputs, configure variables/secrets, ensure stages/Runners, and decide how to use outputs |
| Platform/DevOps owner | Set up the Catalog, project permissions, Runners, registries, policies, and shared release workflows |

Providers should not assume consumers have a secret variable or a dedicated Runner tag unless published in the contract. Consumers should not override internal details not guaranteed by the contract.

## Declare the Interface with `spec:inputs`

A CI/CD component can publish inputs in a `spec` header at the top of the file. Inputs allow consumers to pass values at pipeline creation time. GitLab validates values against declared types and rules, then interpolates them into the configuration.

Example of a Node.js check component:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: node
      description: Prefix used to generate job names, avoiding name collisions in the pipeline.
    stage:
      type: string
      default: test
      options:
        - build
        - test
      description: Stage that the check job will use.
    node-image:
      type: string
      default: node:22
      description: Container image containing Node.js and package manager tools.
    package-manager:
      type: string
      default: npm
      options:
        - npm
        - pnpm
      description: Package manager used to install dependencies and run lint.
---

"$[[ inputs.job-prefix ]]-lint":
  stage: $[[ inputs.stage ]]
  image: $[[ inputs.node-image ]]
  variables:
    COMPONENT_PACKAGE_MANAGER: $[[ inputs.package-manager ]]
  script:
    - |
      if [ "$COMPONENT_PACKAGE_MANAGER" = "pnpm" ]; then
        corepack pnpm install --frozen-lockfile
        corepack pnpm run lint
      else
        npm ci
        npm run lint
      fi
~~~

The `spec` section sits before the YAML document separator `---`; the section after contains jobs generated by the component. In this example, the consumer can change the prefix, stage, image, and package manager without editing component internals.

Consumer example:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: api
      stage: test
      node-image: node:22
      package-manager: npm
~~~

The component creates the `api-lint` job in the `test` stage. If including the same component a second time for the frontend, the consumer needs a different prefix so job names do not collide.

### Input Types

GitLab supports input types such as `string`, `number`, `boolean`, and `array`. Choose the type matching the data the component genuinely needs:

| Type | Examples | Usage |
|---|---|---|
| `string` | `test`, `node:22`, `api` | Stage names, images, components, or profiles |
| `number` | `3`, `15` | Retry counts or numeric thresholds |
| `boolean` | `true`, `false` | Toggle a clearly scoped behavior |
| `array` | `[lint, unit, integration]` | List of commands or structured configuration choices |

Do not turn every input into a `string` when the component needs to distinguish `boolean`, `number`, or `array`. Explicit types catch misconfigurations before jobs run.

### Default, Options, and Regex

An input can have a default value so consumers do not have to declare every parameter. An input without a default is required. You can use `options` to constrain the value set or `regex` to validate string formats when supported by your GitLab version.

Example:

~~~yaml
spec:
  inputs:
    deployment-tier:
      type: string
      default: staging
      options:
        - development
        - staging
        - production
    release-label:
      type: string
      regex: '^[a-zA-Z0-9][a-zA-Z0-9._-]{0,49}$'
      description: Release label containing no spaces or shell characters.
---
~~~

`options` fits small, fixed value sets. `regex` fits format validation. Never use `regex` as a substitute for permission checks: a syntactically valid `production` string does not mean the consumer is authorized to deploy to production.

When choosing defaults, pick safe, common values. For example, the `test` stage and `staging` environment are usually lower risk than `production`. Do not set defaults that could trigger production deployments, delete resources, or grant broad permissions.

### Inputs Are Interpolated at Pipeline Creation

Inputs are processed when GitLab creates the pipeline and interpolated into configuration. They are not runtime variables that can change while a job is running. An input passed into `image`, `stage`, job name, or `script` becomes part of the generated configuration.

This has several implications:

- Input values must be available when the pipeline is created.
- You cannot wait for a job to run and then alter inputs for the current pipeline.
- Input data can appear in the merged configuration, job names, or logs.
- Inputs suit configuration parameters; they do not suit passwords, tokens, or private keys.
- If you need runtime-discovered data, use artifacts, dotenv reports, or child pipelines generated from that data as appropriate.

## Inputs and CI/CD Variables Differ

Both inputs and CI/CD variables pass values into jobs, but they have different lifecycles and purposes.

| Criterion | CI/CD inputs | CI/CD variables |
|---|---|---|
| Timing | Interpolated when the pipeline is created | Can be used at job runtime; some predefined variables are also available at pipeline creation |
| Type checking | Can declare type, options, regex, default | Primarily string values in the job environment |
| Purpose | Configuring the component interface | Configuring jobs, environments, and credentials |
| Secret values | Not suitable | Can be stored in protected/masked variables or a secret manager |
| Scope | Usually tied to an include/component or pipeline input | Project, group, instance, job, or environment scope depending on type |
| Reuse | Consumer passes explicitly via include inputs | Jobs receive via GitLab's variable mechanism |

Examples:

- INPUT `stage` selects the `test` or `build` stage.
- INPUT `node-image` selects the image used to run the job.
- VARIABLE `REGISTRY_USER` and `REGISTRY_PASSWORD` hold registry login credentials.
- VARIABLE `DEPLOY_HOST` has `staging` or `production` environment scope.

Do not pass secrets through inputs because inputs can be interpolated into configuration and appear in merged YAML or pipeline metadata. Use protected CI/CD variables, external secrets, or OIDC depending on the target platform.

## Design Job Names to Avoid Collisions

Components are included alongside many configurations in a pipeline. If every include creates a job named `lint`, `build`, or `deploy`, job names can collide and GitLab will merge or override configurations according to include rules. This behavior causes subtle bugs.

Allow consumers to pass a prefix or custom job name:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: component
---

"$[[ inputs.job-prefix ]]-test":
  stage: test
  script:
    - ./ci/test.sh
~~~

The consumer can include it twice:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/test@1.2.0
    inputs:
      job-prefix: api
  - component: $CI_SERVER_FQDN/platform/ci-components/test@1.2.0
    inputs:
      job-prefix: web
~~~

The pipeline creates `api-test` and `web-test`. Prefixes must be clearly documented in the contract; the component should validate formats when job names are constructed from inputs.

Do not use overly generic job names like `test` or `deploy` if the component can be included multiple times. Also avoid creating too many hidden jobs or internal names that consumers would have to reference directly if they are not part of the public API.

## Namespace Variables and Global Settings

Components should prefix their variables, such as `NODE_CHECK_CACHE_DIR` or `RELEASE_COMPONENT_VERSION`. Avoid generic names like `VERSION`, `TOKEN`, `ENV`, or `IMAGE` that can collide with consumer variables or other components.

Do not set top-level global `variables`, `default`, `workflow`, or `stages` unless the component truly requires it. Global settings can affect the entire consumer pipeline and cause side effects outside the component's scope.

If a component needs a variable, prefer:

1. Inputs for public configuration values.
2. Namespaced job-level variables for internal variables.
3. CI/CD variables or a secret manager for credentials.
4. GitLab predefined variables for standard pipeline metadata.

Do not override predefined variables or variables used by consumers without a documented reason. If a component requires a mandatory variable name, document how consumers must declare it and its variable scope.

## Contract for Stages and Execution Order

A component may require a specific stage such as `build`, `test`, or `deploy`. If that stage does not exist in the consumer pipeline, the pipeline can become invalid.

Design approaches:

- Use standard stages available in default GitLab pipelines such as `build`, `test`, or `deploy`.
- Allow consumers to pass stages via inputs when flexibility is needed.
- Document required stages if the component cannot operate in other stages.
- Avoid unilaterally declaring or overriding the global `stages` list unless necessary.
- If the component creates multiple jobs, document their ordering and dependencies.

Example of a component with two steps, build and verify:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: component
    build-stage:
      default: build
    verify-stage:
      default: test
---

"$[[ inputs.job-prefix ]]-build":
  stage: $[[ inputs.build-stage ]]
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

"$[[ inputs.job-prefix ]]-verify":
  stage: $[[ inputs.verify-stage ]]
  needs:
    - job: "$[[ inputs.job-prefix ]]-build"
      artifacts: true
  script:
    - ./ci/verify.sh dist/
~~~

The contract must state that the consumer pipeline needs the `build` and `test` stages, or must pass suitable stages. The consumer also needs to choose a unique `job-prefix`. The `dist/` artifact is the output of the build job, and the verify job depends on it.

## Contract for Runners, Images, and Execution Environment

A component may only run on certain executors or images. For example, a container build component might need Docker-in-Docker, BuildKit, or Container Registry access; a browser testing component might need an image with a browser and sufficient shared memory.

Component documentation needs to publish:

- Supported Runner executors, such as Docker, Kubernetes, or Shell.
- Mandatory Runner tags if any; avoid forcing custom tags when consumers need to choose their own Runners.
- Images and tool versions used.
- Supported CPU architectures and operating systems.
- Required network endpoints such as package registries, container registries, or test services.
- Required service containers or daemons.
- Minimum recommended CPU, memory, disk, and timeout.
- Whether privileged mode, mounts, sockets, or special permissions are required.

Do not require a privileged Runner or Docker socket just for convenience. If a component needs elevated privileges, state the reason, risks, and lower-privilege alternatives.

### Pin Images and Tools

Avoid mutable image tags like `latest` in released components. Choose explicit toolchain versions and consider pinning images by digest when reproducibility is needed:

~~~yaml
component_scan:
  image: registry.example.com/ci/scanner:4.2.1
  script:
    - scanner --version
    - scanner run
~~~

If a component depends on an internal image, document the registry, pull permissions, and image update policy. When upgrading images or analyzers, run integration tests and publish changes in release notes.

## Contract for Artifacts and Reports

Artifacts are outputs that later jobs or reviewers can consume. The component needs to document:

- Which job creates the artifact.
- File paths and filenames.
- File format and schema.
- Default retention period.
- Which jobs download the artifact via `needs` or `dependencies`.
- Whether the artifact contains sensitive data.
- Whether consumers are allowed to override `expire_in` or `paths`.

Example:

~~~yaml
component_build:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    name: "component-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
      - release-manifest.yml
    expire_in: 1 week
~~~

The contract must clarify that `dist/` and `release-manifest.yml` are public outputs of the component. If consumers need to retain releases long-term, providers should recommend pushing artifacts to a Package Registry or Container Registry rather than relying solely on expiring job artifacts.

For structured reports, declare the matching `artifacts:reports` type such as `junit`, `coverage_report`, or security reports. Do not merely save arbitrary JSON in `paths` and describe it as though GitLab automatically parses that report type.

Avoid overly broad artifact paths such as the entire workspace. Never include `.env`, private keys, tokens, `.ssh` directories, or files containing personal data in artifacts.

## Contract for Cache

If a component uses caching, document:

- Cache paths created or restored.
- Cache key and key components.
- Runtimes, OSes, or architectures the cache is compatible with.
- `pull`, `push`, or `pull-push` policy.
- Fallback keys if any.
- Whether data can be regenerated on a cache miss.
- Cache poisoning risks and how caches are separated between trusted/untrusted pipelines.

Components should use a dedicated prefix in cache keys to avoid overwriting another component's cache:

~~~yaml
component_test:
  cache:
    key:
      prefix: "node-check-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Caching is best-effort. Consumers must be able to rerun when the cache is empty or cleared. Never use cache as the sole source for binaries, release manifests, or mandatory deployment data.

## Contract for Secrets and Access Permissions

Whatever permissions a component needs must be published and kept to the minimum required. Examples:

- A test job needs only read access to a package registry.
- An image build job needs push access to the project's registry.
- A deploy job needs permission to update a specific environment.
- A job fetching private dependencies needs a narrowly scoped read token.
- A job using OIDC needs expected `audience` and `claims` configured in the trust policy.

Do not hardcode secrets in components, pass secrets via inputs, or print all environment variables. Consumers are responsible for creating CI/CD variables or connecting a secret manager as documented.

If a component uses `id_tokens`, document the expected `audience`, `issuer`, and `subject` claims, and the target service must trust that token. Never grant an overly broad audience or require production permissions for a test-only component.

For deployment components:

- Bind the job to a specific `environment`.
- Document required protected environments and approvals.
- Do not automatically deploy to production by default.
- Use `resource_group` if multiple jobs can modify the same environment.
- Do not accept arbitrary image references without verifying provenance and digest.
- Do not require broad admin tokens when a deployment-scoped token suffices.

## Contract for `rules` and Failure Behavior

Components need to describe when jobs are created and how they respond to failures:

- Does the job run on branches, tags, merge requests, or schedules?
- Does it run in fork pipelines?
- Does it skip if no files changed?
- Are manual jobs allowed?
- Do findings or tool errors fail the job?
- Does the job use `allow_failure`?
- Does it retry on transient infrastructure errors?
- Is the job `interruptible` when a new pipeline starts?

Do not set overly narrow rules without informing consumers. A test component may be expected to run in MR pipelines, but if rules only match the default branch, consumers will not see results before merging.

Do not set `allow_failure: true` by default for security scans or mandatory checks if that misleads consumers into thinking the pipeline passed a quality gate. If a component intentionally does not block pipelines, state this clearly and let consumers decide policy.

### Avoid Altering Consumer Workflows

Do not add global `workflow:rules` just to make a component work if it could prevent consumer pipelines from being created. If a component only supports one pipeline type, document the condition or provide bounded inputs for consumers to select behavior.

When a component requires a manual job, clearly state whether it is blocking or non-blocking. Manual states and `allow_failure` can affect whether a pipeline is considered successful or waiting on action.

## Complete Contract Example for a Node Test Component

A Node.js check component can publish a contract like this:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: node
      description: Unique prefix for jobs created by the component.
    stage:
      type: string
      default: test
      options:
        - build
        - test
    node-image:
      type: string
      default: node:22
    package-manager:
      type: string
      default: npm
      options:
        - npm
        - pnpm
---

"$[[ inputs.job-prefix ]]-lint":
  stage: $[[ inputs.stage ]]
  image: $[[ inputs.node-image ]]
  variables:
    NODE_CHECK_PACKAGE_MANAGER: $[[ inputs.package-manager ]]
  script:
    - |
      if [ "$NODE_CHECK_PACKAGE_MANAGER" = "pnpm" ]; then
        corepack pnpm install --frozen-lockfile
        corepack pnpm run lint
      else
        npm ci --cache .npm --prefer-offline
        npm run lint
      fi
~~~

Consumer example:

~~~yaml
stages:
  - validate
  - test
  - build
  - deploy

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: api
      stage: test
      node-image: node:22
      package-manager: npm
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: web
      stage: test
      node-image: node:20
      package-manager: pnpm
~~~

The component creates two jobs: `api-lint` and `web-lint`. Consumers must ensure the corresponding lockfile exists in the working directory the component uses. This example illustrates the interface and include usage; if a monorepo has separate lockfiles per directory, the provider needs to extend the contract with a `working-directory` input or build a specialized component for that workspace layout.

### Contract Documentation for the Component

| Item | Sample Contract |
|---|---|
| Name | `node-check` |
| Purpose | Install dependencies from lockfile and run lint |
| Inputs | `job-prefix`, `stage`, `node-image`, `package-manager` |
| Defaults | `node`, `test`, `node:22`, `npm` |
| Stage | Consumer must have the selected stage; defaults to `test` |
| Runner | Runner supporting Docker executor or image-compatible executor |
| Network | Requires access to npm registry or configured package registry |
| Variables | Creates `NODE_CHECK_PACKAGE_MANAGER` at job scope |
| Secrets | No secrets required by default; private registry credentials supplied by consumer |
| Cache | No cache created by default; consumer can add cache per package manager and lockfile |
| Artifacts | No artifacts created by default |
| Exit status | Lint errors fail the job |
| Side effects | No deployments, no external environment mutations |
| Compatibility | Published tested GitLab/Runner versions |
| Versioning | Semantic versioning; consumer pins specific version |

Such a table helps consumers decide whether the component fits their project before including it.

## Shared Templates in a Project

Not every reusable configuration requires the CI/CD Catalog. An internal template may fit best when an organization only needs to share YAML across repositories within the same group.

Example template file included from another project:

~~~yaml
include:
  - project: platform/ci-templates
    ref: v2.3.0
    file: /templates/container-build.yml
~~~

Templates can use `spec:inputs` so consumers pass parameters if the GitLab version supports inputs syntax for included configs. Publish the file path, ref, inputs, required variables, and upgrade instructions.

With `include:project`, `ref` should be a tested tag or commit rather than a moving branch. If `ref` is `main`, a change in the template repository can alter consumer pipelines without any commit in the consumer repository.

Templates fit when:

- The configuration serves only one organization or group.
- Consumers need to share moderately abstracted YAML blocks.
- Publishing the component to the Catalog is not yet needed.
- The provider has an internal release process and documentation.

CI/CD components fit when:

- You want to publish a reusable unit with an explicit interface.
- Multiple teams need to discover and use it via the Catalog.
- Independent management of versions, inputs, and compatibility is required.
- You want to test consumer integration like a product.

## Test Components Before Releasing

Shared components must be verified for both configuration and runtime behavior. CI Lint confirms syntax and valid configuration, but it does not prove scripts run properly or that the component works for all consumers.

A testing strategy can include:

1. **Syntax validation:** check YAML, `spec:inputs`, interpolation, and merged configuration.
2. **Input validation:** test defaults, required inputs, valid values, and invalid values.
3. **Job contract tests:** verify job names, stages, images, variables, rules, and `needs` are generated accurately.
4. **Runtime tests:** run jobs on supported Runners/executors.
5. **Artifact tests:** verify paths, reports, names, and expiration behavior.
6. **Security tests:** confirm no secrets are printed, no excessive permissions are requested, and no credentials are saved in artifacts/caches.
7. **Consumer integration tests:** include the component in a sample project with stages, Runners, and variables close to real projects.
8. **Compatibility tests:** run against published supported GitLab and Runner versions.
9. **Upgrade tests:** verify consumers on older versions can upgrade following the guide.

### Testing Inputs

For a component with four inputs, test at least:

- Passing no inputs and verifying defaults.
- Passing all valid inputs.
- Passing a value outside `options`.
- Passing wrong types for number/boolean/array.
- Passing an empty string when disallowed.
- Using different prefixes when including the component multiple times.

Input validation should happen at pipeline creation time whenever possible. Do not wait until script execution to discover a consumer passed an invalid stage or package manager.

### Testing in a Consuming Project

Create a fixture project or an integration test pipeline using the component like a real consumer:

~~~yaml
stages:
  - test

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: fixture
      stage: test
      node-image: node:22
      package-manager: npm
~~~

The fixture project needs matching lockfiles and lint scripts. Verify that `fixture-lint` is created, gets the right image, runs the right package manager, and returns the expected status. If the component requires secrets or private registries, the fixture must use narrowly scoped test credentials.

Do not test a component solely in the provider's own repository because that environment may have variables, stages, or Runner tags that other consumers lack.

## CI Lint and Merged Configuration

GitLab CI Lint checks pipeline configuration and surfaces syntax or structural errors. When using `include` or components, inspect the merged configuration to see the final YAML after GitLab combines files.

Items to inspect:

- Is the component included with the right version and path?
- Have inputs interpolated into expected values?
- Are there any unintended duplicate job names?
- Do referenced stages exist?
- Do variables avoid overriding consumer variables?
- Do rules avoid excluding jobs in supported pipeline sources?
- Do `needs` point to the right jobs and artifacts?
- Are global `workflow`, `default`, and `stages` untouched unexpectedly?
- Do images, tags, and services match actual Runners?

CI Lint confirms valid configuration but does not run scripts. Runtime integration tests are needed to confirm package registries, networking, Runners, and job commands work.

## Semantic Versioning for Templates and Components

Consumers need to know how an update might change their pipeline. Semantic versioning communicates compatibility levels:

| Version Type | Change | Example |
|---|---|---|
| Patch | Bug fix that does not alter the public contract | Fixing quoting in a script or updating docs |
| Minor | Backward-compatible feature addition | Adding a new input with a safe default |
| Major | Incompatible change | Removing/renaming an input, renaming a public job, or changing a mandatory output |

Some changes are typically breaking changes:

- Removing or renaming an existing input.
- Changing an input type or narrowing `options` such that previously valid values fail.
- Renaming a job that consumers reference in `needs`.
- Changing a default stage in a way that invalidates consumer pipelines.
- Changing artifact paths or report types that downstream jobs depend on.
- Changing rules so jobs stop running in previously supported pipeline sources.
- Changing required permissions, Runner executors, or network prerequisites.
- Changing failure behavior from non-blocking to blocking or vice versa.

Adding a new input with a compatible default can usually be a minor release. Security fixes may require an emergency patch release; if public behavior changes, clearly document the impact and consider a major release.

### Pin Versions in Consumers

Production consumers should pin a specific version:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: api
~~~

Do not rely on the `main` branch or a floating reference if you want reproducible pipelines. When upgrading versions, open a merge request updating the version and inspect the merged configuration alongside integration test results.

### Deprecation Process

When retiring an input or component:

1. Mark the old input/feature as deprecated in documentation and release notes.
2. Provide a replacement and migration examples.
3. Maintain compatibility during the announced deprecation window if possible.
4. Track consumers still using old versions.
5. Release a major version when removing it.
6. Retain old tags per support and security policies.

Never silently mutate an already published component version. Consumers pinning a version must receive the exact content that was tested and released.

## Organizing Repositories and the CI/CD Catalog

A component provider project should have an easy-to-navigate structure:

- Component files containing `spec:inputs` and job configuration.
- A README or docs describing purpose, inputs, outputs, and prerequisites.
- Runnable consumer examples.
- Tests for inputs and behavior.
- Release notes and changelog.
- Protected version tags.

When publishing components to the CI/CD Catalog, verify project metadata, access permissions, and catalog status per your GitLab instance requirements. The Component Catalog helps consumers find and pick components; the catalog does not replace testing, version pinning, or contracts.

If an organization does not yet use the Catalog, it can maintain an internal template project with release tags and similar documentation. What matters is that consumers have a stable ref and providers have an auditable release workflow.

## Common Errors and Fixes

### Component Included but No Jobs Created

Check the component path, version, project read permissions, and inputs. Inspect the merged configuration to verify jobs were interpolated and whether rules include the jobs in the pipeline.

### Duplicate Job Names When Included Multiple Times

Add a prefix or custom job-name input. Do not make the component emit a single shared name that all consumers are forced to use.

### Stage Does Not Exist

Check the default stage and consumer `stages`. Allow a stage input or document required stages; do not unilaterally overwrite global `stages`.

### Input Is Syntactically Valid but Operationally Wrong

Use `type`, `options`, or `regex` to validate formats. Add runtime validation for environment-dependent checks, but do not use runtime checks to replace input validation that can happen at pipeline creation.

### Input Misused as a Secret

Move credentials to protected/masked CI/CD variables, external secrets, or OIDC. Never interpolate secrets into job names, images, literal scripts, or merged configuration.

### Component Overwrites Consumer Variables

Prefix internal variables and keep them at job scope. Avoid declaring unnecessary global variables.

### Consumer Lacks a Suitable Runner

Document required executors, tags, images, and permissions. Do not hardcode custom tags if the component can run on consumer-selected Runners.

### Component Turns Green but Outputs Are Unusable

Verify artifact paths, schemas, report types, retention, and job dependencies. Put outputs into the contract and test them in a consumer fixture.

### Upgrading Component Breaks Consumer Pipelines

Pin versions, use semantic versioning, and test consumer fixtures before releasing. Breaking changes require a major version and migration guide.

### Component Alters Global Workflow

Remove global `workflow`/`default`/`stages` if unnecessary. A component should create jobs within its own scope and leave overall pipeline policy to the consumer.

## Workflow for Building and Releasing Contracts

When creating a new template or component, follow this order:

1. Identify consumers and the specific problem to reuse.
2. Choose `include:local`, `include:project`, `include:template`, or CI/CD component.
3. Write the contract: purpose, inputs, defaults, outputs, stages, Runners, networking, permissions, and limits.
4. Declare `spec:inputs` with appropriate `type`, `description`, `default`, `options`, or `regex`.
5. Namespace job names, variables, caches, and artifact paths.
6. Keep secrets out of inputs; define how consumers supply credentials safely.
7. Define `rules`, `needs`, `allow_failure`, `retry`, `timeout`, and side effects.
8. Write a minimal consumer example and a multi-include consumer example.
9. Run CI Lint, inspect merged configuration, and test input validation.
10. Run integration tests on Runners and fixture projects.
11. Evaluate compatibility, performance, security, and output retention.
12. Release a tag following semantic versioning, write release notes, and update the Catalog if used.
13. Require consumers to pin versions and upgrade via reviewed merge requests.
14. Track usage errors, deprecations, and feedback from consuming projects.

## Key Takeaways

- Shared templates or components need a contract covering inputs, behavior, prerequisites, outputs, permissions, and versioning.
- CI/CD components can publish `spec:inputs` with `type`, `default`, `description`, `options`, and `regex`.
- Inputs are interpolated at pipeline creation time; they are configuration, not a secrets store.
- CI/CD variables suit runtime configuration and protected credentials.
- Use job prefixes and variable namespaces to prevent collisions when including multiple components.
- Publish stages, Runners, images, networking, permissions, artifacts, reports, and failure behavior.
- Avoid altering global `workflow`, `stages`, `default`, or `variables` outside the component's scope.
- Verify with CI Lint, merged configuration, input tests, and consumer integration tests.
- Use semantic versioning, pin specific versions, and never silently change a published release.
- Deprecations need notice, migration paths, a support window, and a major release when removing the old contract.

## Self-Check Questions

1. How does a template included from another project differ from a CI/CD component in how its interface is published and managed?
2. Why should a component declare `spec:inputs` instead of asking consumers to edit internal YAML directly?
3. How do inputs differ from CI/CD variables in evaluation timing and suitability for storing secrets?
4. Why are job prefixes and variable namespaces important when including a component multiple times?
5. What must a contract specify regarding Runners, artifacts, cache, and failure behavior?
6. Which changes should be treated as breaking changes and released under a major version?
7. Why is CI Lint alone insufficient to prove a component works in consuming projects?

## References

- [GitLab: CI/CD components](https://docs.gitlab.com/ci/components/)
- [GitLab: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab: Include component](https://docs.gitlab.com/ci/yaml/#includecomponent)
- [GitLab: CI/CD Catalog](https://docs.gitlab.com/ci/components/#cicd-catalog)
- [GitLab: CI Lint](https://docs.gitlab.com/ci/yaml/lint/)
