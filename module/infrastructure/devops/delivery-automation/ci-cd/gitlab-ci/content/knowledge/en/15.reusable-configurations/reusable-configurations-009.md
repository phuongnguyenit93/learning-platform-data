# Designing Pipeline Libraries with Clear Input Contracts

When multiple repositories share a testing, build, or deployment workflow, copying `.gitlab-ci.yml` into each project produces many nearly identical configuration files. When the workflow changes, teams must update multiple places; over time, copies easily drift in security posture, tool versions, and error handling. Reusing configurations centralizes common logic, yet a library is only truly usable when integrators clearly know which values to pass and what each value means.

An input contract describes the interface that a reusable configuration exposes to calling projects. The contract should state the name, data type, meaning, default value, and valid constraints of each input. GitLab CI/CD supports declaring inputs in configurations and CI/CD components so callers pass explicit parameters instead of editing contents inside the template.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. In the Reusable Configurations chapter, learners will design pipeline libraries with stable interfaces, use `spec:inputs`, integrate components into consumer projects, and manage compatible changes.

## Learning objectives

After this lesson, learners can:

- Explain why a pipeline library needs a clear input contract.
- Distinguish included templates from CI/CD components with input interfaces.
- Declare inputs using `spec:inputs` and interpolate values with `$[[ inputs.name ]]` expressions.
- Choose appropriate types, default values, and constraints for each input.
- Integrate components or templates into a consumer project's `.gitlab-ci.yml`.
- Distinguish inputs from CI/CD variables and select the right mechanism for sensitive data.
- Design job names, stages, caches, and artifacts to avoid collisions.
- Version, test, and evolve a library without breaking consuming pipelines.

## Why is an input contract needed?

Suppose a platform team maintains a shared Node.js testing job. Projects need to choose the stage, Node.js version, and working directory. If the template requires users to open the file and edit lines directly inside it, every project creates its own variant. When the platform team updates dependency installation or tools, rolling out changes becomes difficult to control.

An input contract turns necessary choices into a public interface:

| Input | Meaning | Example |
|---|---|---|
| `stage` | Stage the job will join | `test` |
| `node-version` | Node.js version used in the image | `22` |
| `working-directory` | Directory containing the application | `frontend` |
| `job-name` | Job name in the calling project's pipeline | `frontend-test` |
| `run-lint` | Whether to include an additional lint step | `true` |

Users pass values via `inputs`; the library keeps the implementation internal. When the contract is well designed, integrators do not need to understand every detail of the job to use it correctly.

A clear contract helps:

- **Reduce configuration duplication:** build and test logic is maintained in one place.
- **Increase consistency:** repositories share the same default rules and error handling.
- **Constrain choices:** only supported values are permitted.
- **Simplify upgrades:** internal implementation changes without forcing every project to edit configuration.
- **Simplify testing:** teams can test individual inputs and input combinations before releasing the component.

## Configuration reuse approaches in GitLab

GitLab offers several mechanisms for sharing pipeline configuration. Choose a mechanism based on sharing scope and how much a versioned interface is needed.

| Mechanism | How it works | When suitable |
|---|---|---|
| `include:local` | Include another YAML file in the same repository | Sharing internal configuration within one project |
| `include:project` | Include a file from another GitLab repository | Using templates managed in a central repository |
| `include:remote` | Include a file from an external URL | Using configuration hosted at an accessible address |
| `include:template` | Include a template provided by GitLab | Starting from built-in standard templates |
| CI/CD components | Include a component by project, name, and version | Distributing pipeline libraries with an explicit interface and versioning |

Included files are merged into the calling project's pipeline configuration. Consequently, job names, variables, stages, cache keys, and other settings can interact with other entries in the same pipeline. A library must be designed to merge into existing configurations without accidentally overriding user jobs.

A CI/CD component is a reusable configuration unit distributed via a component catalog or GitLab project. Components typically declare `spec:inputs` to describe their interface, then use those inputs in job definitions. When projects call components by version, the platform team can release new versions without forcing every consumer to upgrade immediately.

## Declaring a contract with spec:inputs

`spec:inputs` defines the parameters a configuration file or component accepts. Declarations sit at the top of the file; the `---` separator ends the specification section and begins pipeline configuration.

Example Node.js testing component:

~~~yaml
spec:
  inputs:
    job-name:
      description: "Test job name in the calling project's pipeline"
      type: string
      default: node-test
    stage:
      description: "Stage to run tests"
      type: string
      default: test
    node-version:
      description: "Supported Node.js version"
      type: string
      options:
        - "20"
        - "22"
      default: "22"
    working-directory:
      description: "Application directory relative to repository root"
      type: string
      default: "."
    allow-failure:
      description: "Allow pipeline to continue if the job fails"
      type: boolean
      default: false
---

"$[[ inputs.job-name ]]":
  stage: $[[ inputs.stage ]]
  image: "node:$[[ inputs.node-version ]]"
  allow_failure: $[[ inputs.allow-failure ]]
  script:
    - cd "$[[ inputs.working-directory ]]"
    - npm ci
    - npm test
~~~

The part before `---` describes the contract. The part after is the job configuration using input values. When the pipeline is created, GitLab replaces `$[[ inputs.* ]]` expressions with corresponding values and processes the merged configuration.

In the example:

- `job-name` defaults to `node-test`, though consumers can rename it to avoid colliding with other jobs.
- `stage` defaults to `test`; consumers can pass another stage if that stage is already declared in the pipeline.
- `node-version` accepts only `20` or `22`, preventing users from picking an arbitrary unsupported value.
- `working-directory` specifies the application location.
- `allow-failure` is a boolean, avoiding string representations `"true"` or `"false"`.

An input without `default` is required, and consumers must supply a value when including. For inputs with defaults, callers can omit them if the default behavior is acceptable.

## Choosing types and constraints for each input

A good contract minimizes ambiguity. Choose data types and constraints based on real-world semantics, not merely YAML convenience.

### Data types

GitLab supports input types such as `string`, `number`, `boolean`, and `array`.

| Type | Used for | Example |
|---|---|---|
| `string` | Names, paths, stages, or text values | `working-directory: frontend` |
| `number` | Counts or numeric limits | `retry-count: 2` |
| `boolean` | Toggling a behavior on/off | `run-lint: true` |
| `array` | List of elements to pass into configuration | List of paths or tags per defined contract |

Choosing types enables GitLab to validate inputs early and helps users understand how to pass values. For example, if `retry-count` is a number, do not declare it as an arbitrary string and make scripts guess how to convert it.

### Default values

Set `default` when there is a safe, common behavior applicable to most consumers. For example, a test stage can commonly default to `test`; a typical log level can default to `info`.

Do not set defaults for information the library cannot guess accurately, such as a production environment name, cloud role name, or application path in a specific monorepo. In these cases, require consumers to supply the value to prevent accidental deployments.

### Options lists

`options` restricts an input to an allowed set of values. This is useful for runtime versions, environments, or operating modes supported by the library.

~~~yaml
spec:
  inputs:
    deploy-environment:
      description: "Target environment"
      type: string
      options:
        - staging
        - production
---
~~~

There is no default in the example, so consumers must pass `deploy-environment`. If you want to default to staging, add `default: staging`; production still requires explicit selection when needed.

### Regular expressions

`regex` can constrain the format of a string input. For example, a library might require an application name to contain only lowercase letters, digits, and hyphens:

~~~yaml
spec:
  inputs:
    app-name:
      description: "Application name used in resource naming"
      type: string
      regex: '^[a-z0-9-]+$'
---
~~~

Format constraints catch certain invalid values before configuration is used. Regex does not replace semantic checks: a syntactically valid name might still not exist in the target system.

### Input descriptions

Every public input should have a `description` clearly stating:

- Which part of the component the value controls.
- Expected units or format.
- Whether the value can be omitted.
- Any limitations or side effects of selecting that value.

For instance, describing `timeout` merely as "wait time" is insufficient. State clearly that the unit is minutes, the valid range, and which steps are affected.

## Passing inputs when including configuration

### Using a component from another project

Consumers can include a component by an address consisting of GitLab host, project path, component name, and version:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-test@1.2.0
    inputs:
      job-name: frontend-test
      stage: test
      node-version: "22"
      working-directory: frontend
      allow-failure: false
~~~

The `platform/ci-components` project provides the `node-test` component at version `1.2.0`. The consumer passes inputs matching exact names declared in `spec:inputs`. Inputs with defaults can be omitted; missing required inputs make the configuration invalid.

### Using templates in the same repository

For internal configurations, you can include a local file and pass inputs if that file declares `spec:inputs`:

~~~yaml
include:
  - local: '/ci-templates/container-build.yml'
    inputs:
      image-name: web-app
      dockerfile: Dockerfile
      build-stage: build
~~~

In `container-build.yml`, the library defines the corresponding inputs and uses them in jobs. Local paths resolve within the calling project's repository; the file must exist at the ref GitLab uses to create the pipeline.

### Defining pipeline-level inputs

Pipelines can also expose inputs to whoever runs the pipeline. A `spec:inputs` section at the top of `.gitlab-ci.yml` defines choices the pipeline accepts upon creation; configuration below uses them directly or forwards them to components:

~~~yaml
spec:
  inputs:
    target-environment:
      description: "Deployment environment"
      type: string
      options:
        - staging
        - production
      default: staging
---

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/deploy@2.1.0
    inputs:
      environment: $[[ inputs.target-environment ]]
~~~

The pipeline exposes a controlled choice and forwards that value to the deploy component. The component retains its own contract; the calling pipeline is responsible for mapping external inputs to the component's corresponding inputs.

## How do inputs differ from CI/CD variables?

Both inputs and variables pass data into configuration, but they serve different stages and purposes.

| Criterion | Inputs | CI/CD variables |
|---|---|---|
| When used | Validated and interpolated when generating pipeline configuration | Supplied to jobs as environment variables during execution |
| Data types | Can declare `string`, `number`, `boolean`, `array` | Typically handled as strings inside job environments |
| Value validation | Can declare default, options, regex, and type | Needs checks inside scripts or via corresponding configuration |
| Purpose | Parameterizing configuration and component interfaces | Runtime configuration, credentials, and environment data |
| Scope | Tied to the configuration/pipeline where declared and passed | Can be set at instance, group, project, pipeline, or job level |
| Secrets | Unsuitable for passing secrets | Can use protected/masked CI/CD variables or a secret manager |

Inputs are interpolated when GitLab creates the pipeline. Values are already injected into configuration and do not behave as runtime environment variables readable via `$INPUT_NAME` in the shell. If a job needs a value at runtime, the component can map the input to an environment variable or script argument in a controlled way.

Never pass passwords, tokens, private keys, or secret contents via inputs. Inputs are part of the configuration interface and can appear in merged configuration or pipeline metadata. Use protected CI/CD variables, file variables, or secret managers/OIDC as needed.

## Designing components to avoid conflicts with consumers

Because a component is included into an existing pipeline, its naming and resource scopes must be designed carefully.

### Making job names customizable

If multiple components create a job named `test`, definitions can collide or merge unintentionally. Provide an input such as `job-name` or `job-prefix` so consumers generate distinct names:

~~~yaml
spec:
  inputs:
    job-prefix:
      description: "Job name prefix to distinguish components"
      type: string
      default: shared
---

"$[[ inputs.job-prefix ]]-lint":
  stage: test
  script:
    - ./scripts/lint.sh
~~~

Consumers can use `frontend-lint` and `backend-lint` when including the same component for two parts of a codebase. Keep default names understandable and document when renaming is needed.

### Not overriding common consumer variables

Avoid declaring overly generic global variables such as `VERSION`, `ENV`, or `TOKEN` inside a component. When private variables are needed, use namespaced names such as `PLATFORM_NODE_TEST_CACHE_DIR`, and prefer job-scoped variables over pipeline-wide variables.

Do not overwrite variables consumers might already be using. If behavior must vary via input, map the input into job-specific configuration and document precedence rules clearly.

### Namespacing cache keys and artifact names

Unintentionally shared cache keys can cause components to overwrite incompatible data. Include the component name, runtime, or lockfile in the key. Artifact names should also reflect the component and version if multiple jobs produce similar outputs.

### Keeping stages under consumer control

A component should not assume every project shares an identical stage list. You can provide a `stage` input with a common default while documenting that consumers must declare that stage in `stages` if it does not already exist. Do not unexpectedly add unfamiliar stages or reorder stages of the calling pipeline.

## Designing secure inputs

Inputs can be injected into many positions in YAML, including job names, images, stages, variables, and script commands. Input values must not be treated as trusted code snippets.

Key principles:

- Restrict critical choices using `options` or `regex`.
- Use proper types to avoid inconsistent string representations of booleans or numbers.
- Do not accept an entire shell command as an input if the component can provide controlled options instead.
- When inserting an input into a shell command, wrap it in proper quotes and validate permitted characters.
- Never put secrets into inputs or log sensitive inputs.
- Never let free-form inputs decide production roles, target projects, or permissions beyond approved scope.

For example, if a component supports only two Node.js versions, use `options` instead of letting users pass an arbitrary string to interpolate into an image name. If an environment name is needed, restrict it to staging and production rather than accepting any string and using it as a deployment target.

## Versioning pipeline libraries

A shared library needs release rules so consumers know which contract they are using. For CI/CD components, the version in the include address identifies the component version. For project-included templates, you can pin a ref or tag of the source repository.

A common versioning policy:

| Change | Suggested release |
|---|---|
| Internal bug fix without changing the contract | Bump patch version |
| Adding optional input with a safe default | Bump minor version |
| Renaming/removing an input, changing types, or breaking default behavior | Bump major version |

Production pipelines should not point to a development branch or mutable ref when reproducible results are required. Pin components to a specific version so runs use the exact same interface and implementation. When upgrading, consumers deliberately update the version and test.

Backward-compatible changes typically include adding optional inputs with sensible defaults or fixing internal implementation without changing public behavior. Breaking changes require a new major version, migration guides, and advance notice to consumers.

## Testing a library before release

Do not test a component only in its source repository. Test it when included from an actual consumer pipeline.

Recommended test workflow:

1. **Test contract:** verify required inputs, defaults, types, options, regex, and descriptions are accurate.
2. **Test minimal config:** include the component with only required inputs and confirm defaults work.
3. **Test edge values:** try invalid inputs, wrong types, or out-of-options values; the pipeline must be rejected during configuration parsing.
4. **Test combinations:** verify supported combinations of stages, runtimes, directories, and behavior flags.
5. **Test conflicts:** include multiple times or alongside consumer jobs to detect duplicate job names, variables, cache keys, and artifacts.
6. **Test behavior:** run jobs in a test project with real Runners and tools.
7. **Test security:** confirm no secrets appear in inputs, merged configuration, logs, artifacts, or caches.
8. **Test compatibility:** run sample consumers against both the new version and the currently released version before shifting tags.

CI Lint and merged configuration views catch YAML errors, include errors, and input interpolation errors. However, valid configuration does not prove scripts execute cleanly; test pipelines are needed to confirm real behavior.

## Comprehensive example: testing component and consumer

Suppose a platform team maintains a `node-test` component in `platform/ci-components`. The component exposes inputs for job name, stage, Node.js version, and application directory:

~~~yaml
spec:
  inputs:
    job-name:
      description: "Test job name"
      type: string
      default: node-test
    stage:
      description: "Test stage"
      type: string
      default: test
    node-version:
      description: "Node.js version"
      type: string
      options:
        - "20"
        - "22"
      default: "22"
    app-directory:
      description: "Application directory"
      type: string
      default: "."
---

"$[[ inputs.job-name ]]":
  stage: $[[ inputs.stage ]]
  image: "node:$[[ inputs.node-version ]]"
  script:
    - cd "$[[ inputs.app-directory ]]"
    - npm ci
    - npm test
~~~

A frontend repository consumes the component:

~~~yaml
stages:
  - test
  - build

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-test@1.2.0
    inputs:
      job-name: frontend-test
      stage: test
      node-version: "22"
      app-directory: frontend

build_frontend:
  stage: build
  script:
    - npm --prefix frontend run build
~~~

The consumer pipeline is responsible for declaring its own stages and jobs. The component adds the `frontend-test` job with Node.js 22 and the `frontend` directory. When the platform team releases `1.3.0`, the consumer repository stays on `1.2.0` until it chooses to upgrade.

If a backend repository needs the same component, it can include the same version while passing `job-name: backend-test` and `app-directory: backend`. The contract does not force both consumers to share directory layouts or job names.

## Common errors and fixes

### Missing required input

If an input has no default, the consumer must pass a value. Read configuration validation errors and compare input names in `spec:inputs` against the `inputs` block of the include. Do not add a similarly named CI/CD variable expecting it to replace an input.

### Mismatched input name

The input name in the include must exactly match the name declared in the component. Use consistent naming conventions such as kebab-case and clearly document every field.

### Confusing inputs with environment variables

The `$[[ inputs.name ]]` expression is interpolated during configuration creation. It does not automatically create an environment variable named `name`. If a script needs a runtime variable, map the input into the job's `variables` or pass it safely as a command argument.

### Inappropriate default values

A bad default can cause a component to run in the wrong stage, wrong directory, or wrong environment. Only set defaults when that behavior is safe and sensible for most consumers; for high-impact choices, require explicit values.

### Colliding job names or caches

Two components may generate identical job names or unintentionally share a cache key. Add a `job-prefix` input, namespace variables and keys by component/runtime, and test including multiple components in one consumer.

### Component changes breaking consumers

Renaming or deleting an input is a contract-breaking change. Release a major version, keep the older release available during migration, and provide upgrade examples.

### Passing secrets into inputs

Inputs are not secret storage. Use protected CI/CD variables, file variables, secret managers, or OIDC. Never place tokens in inputs, public configurations, or logs.

### Checking YAML only without running jobs

CI Lint confirms the configuration can be parsed, but does not verify every shell command, Runner permission, or external service. Use a test consumer project to confirm jobs actually work.

## Workflow for building a pipeline library

When starting a new component, follow this order:

1. Identify which workflow needs to be shared and which parts must remain configurable by consumers.
2. Draft the input contract before implementing jobs: names, meanings, types, defaults, and constraints.
3. Create the component or template, declare `spec:inputs`, and interpolate using `$[[ inputs.* ]]`.
4. Namespace job names, variables, cache keys, and artifacts to avoid collisions.
5. Do not pass secrets via inputs; use proper credential management mechanisms.
6. Create a sample consumer and include the component at a specific version.
7. Run CI Lint, inspect merged configuration, and test valid and invalid input cases.
8. Run actual pipelines to verify behavior with Runners and tools.
9. Release a version, write a changelog, and guide consumers on upgrading.
10. Track usage, announce deprecations, and remove old inputs only according to compatibility policy.

## Key takeaways

- An input contract is the public interface between a pipeline library and consuming repositories.
- `spec:inputs` declares names, descriptions, types, defaults, and constraints; `---` separates the specification from job configuration.
- `$[[ inputs.name ]]` interpolates values when GitLab creates the pipeline.
- Inputs parameterize configuration; CI/CD variables supply runtime data and can manage secrets per policy.
- Never pass tokens, passwords, or private keys through inputs.
- Namespace job names, variables, cache keys, and artifacts to prevent conflicts when including multiple components.
- Pin components to specific versions; breaking contract changes require a new version and migration guidance.
- CI Lint validates configuration; test consumer pipelines confirm real behavior.

## Self-check questions

1. How does an input contract help a pipeline library and consuming repositories collaborate?
2. At what stage are `spec:inputs` and `$[[ inputs.name ]]` expressions processed?
3. When should `options` be used versus `regex` to constrain an input?
4. Why should access tokens or private keys not be passed via inputs?
5. If a component renames an input currently used by many repositories, how should the release and migration support be handled?
