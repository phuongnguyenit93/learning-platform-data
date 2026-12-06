# Typed Inputs with `inputs` Where Supported by Version

This lesson belongs to the **Variables and Inputs** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners in designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

When a pipeline or reusable configuration needs to accept parameters, CI/CD variables are commonly used. However, variables are environment strings that can be overridden across multiple levels and do not inherently describe their type or valid value set. **CI/CD inputs** provide a clearer input contract: declaring names, data types, default values, and validation rules directly in the configuration. GitLab validates inputs when creating the pipeline or loading the configuration, then interpolates the values into YAML before jobs run.

After this lesson, you will be able to:

- Declare inputs using **spec:inputs** in a GitLab CI/CD configuration header.
- Use the **string**, **number**, **boolean**, and **array** types.
- Constrain values using **default**, **options**, **regex**, and **description**.
- Explain when **$[[ inputs.name ]]** interpolation occurs and how values are inserted into configuration.
- Pass inputs to included configurations, manual pipelines, APIs, and downstream pipelines.
- Distinguish **spec:inputs** from CI/CD variables and job-level inputs according to version support.

## 1. Inputs are the configuration's input contract

**spec:inputs** declares the parameters that a CI/CD configuration file accepts. Each input has a name and can include attributes such as data type, default value, list of options, validation pattern, and description.

For example, a deployment configuration might accept:

- **environment**: target environment, allowing only staging or production.
- **replicas**: number of replicas to deploy, must be a number.
- **run-scan**: flag to enable/disable a check step, must be a boolean.

If an input fails to satisfy the contract, GitLab returns a validation error when creating the pipeline or loading the configuration. This catches invalid values before the Runner executes any script.

Inputs are not environment variables. Values are interpolated into the configuration when GitLab processes YAML; they do not automatically appear in scripts as `$ENVIRONMENT` variables. To pass a value to a shell command, place the input expression in the command or map it to an appropriate configuration variable.

## 2. Declaring `spec:inputs` and the `---` separator

**spec** must be placed at the top of the configuration file, in the header section. When the same file contains both input declarations and jobs, place the YAML document separator **---** after the header:

~~~yaml
spec:
  inputs:
    environment:
      description: "Deployment environment"
      type: string
      default: staging
      options:
        - staging
        - production
---

deploy:
  stage: deploy
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
~~~

The section before the separator defines the input contract. The section after is the pipeline configuration using the input. The **$[[ inputs.environment ]]** expression is replaced by the validated value when GitLab creates the pipeline.

If the file is only an included configuration, inputs are still declared in that file's own header. The calling file must pass values via **include:inputs** if an input has no default or if overriding the default value is desired.

### Required inputs and default values

An input without a **default** is required. Callers must provide a value every time that configuration is loaded. If a default is present, the input becomes optional and GitLab uses the default value when no other value is passed.

~~~yaml
spec:
  inputs:
    version:
      description: "Version to verify"
    environment:
      description: "Execution environment"
      default: staging
---

verify_release:
  script:
    - ./verify.sh "$[[ inputs.version ]]" "$[[ inputs.environment ]]"
~~~

In the example, `version` is required; `environment` defaults to `staging`.

For pipeline-level inputs in the main `.gitlab-ci.yml` file, it is best to declare a `default` for every input. Automated pipelines can be created from pushes, merge requests, tags, or schedules without a user entering data. If a pipeline-level input has no default and the trigger source does not pass a value, the pipeline can fail immediately at configuration creation. Required inputs without defaults are better suited for reusable configurations where every `include` site explicitly passes values.

## 3. Supported data types

By default, an input has type **string**. You can explicitly declare the type using **type**:

| Type | Accepted Values | Usage Example |
|---|---|---|
| string | Character string; this is the default type. | Environment name, stage name, application version. |
| number | Numeric value. | Replica count, retry count, parallel limit. |
| boolean | `true` or `false`. | Enable/disable a step or choose an error-tolerance policy. |
| array | List of values. | List of dependent jobs, tags, or components to process. |

Example:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      default: staging
    replicas:
      type: number
      default: 2
    allow-scan-failure:
      type: boolean
      default: false
    build-jobs:
      type: array
      default:
        - compile
---

compile:
  stage: build
  script:
    - ./compile.sh

test:
  stage: test
  needs: $[[ inputs.build-jobs ]]
  script:
    - ./test.sh

security_scan:
  stage: test
  allow_failure: $[[ inputs.allow-scan-failure ]]
  script:
    - ./security-scan.sh

deploy:
  stage: deploy
  script:
    - ./deploy.sh --environment "$[[ inputs.environment ]]" --replicas "$[[ inputs.replicas ]]"
~~~

Here:

- **build-jobs** is interpolated as the entire YAML value of `needs`, so it remains a list.
- **allow-scan-failure** is interpolated into `allow_failure` as a boolean.
- **environment** and **replicas** sit inside a shell command string, so the interpolation becomes text within the command string.

When an input replaces an entire YAML value, GitLab preserves the declared data type. When an input appears inside a larger string, the value is interpolated as a string. This distinction matters for YAML fields requiring a boolean, number, or array.

GitLab also enforces size limits on interpolation: strings containing inputs cannot exceed 1 MB and the input expression inside the interpolation markers cannot exceed 1 KB. Use inputs for concise, meaningful configuration parameters; do not pass large blocks of data via interpolation expressions.

## 4. Validating values with `options`, `regex`, and `default`

Inputs can be constrained so the pipeline only accepts expected values.

### `options`: list of valid choices

~~~yaml
spec:
  inputs:
    environment:
      type: string
      description: "Target environment"
      options:
        - development
        - staging
        - production
      default: staging
---

deploy:
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
~~~

The supplied value must match one of the options exactly, including case sensitivity. If a `default` is defined, the default value must also appear in the `options` list. Current GitLab documentation specifies a maximum of 50 choices per input. Support for `options` on array inputs was added in GitLab 19.0.

### `regex`: checking string format

~~~yaml
spec:
  inputs:
    version:
      type: string
      description: "Version in vX.Y.Z format"
      regex: '^v\d+\.\d+\.\d+$'
      default: v1.2.3
---

release:
  script:
    - ./release.sh "$[[ inputs.version ]]"
~~~

**regex** checks strings against an RE2 regular expression. Do not wrap the expression in `/` delimiters. This attribute only applies to string inputs; do not use `regex` to validate numbers or booleans. If a `default` is defined, the default value must match the pattern.

### `description`: describing purpose and format

**description** helps users understand what the input is for and what value to enter. It does not alter the value or validation behavior.

A good input contract should:

- Use short, meaningful, and consistent names.
- Include a `description` when the input name alone is not self-explanatory.
- Choose a safe `default` for automated pipelines.
- Use `options` when only a fixed set of values is allowed.
- Use `regex` when format validation is needed, such as versions or release codes.
- Choose the data type matching the YAML field that will receive the value.

## 5. Input interpolation and when values are processed

GitLab uses the **$[[ inputs.input-name ]]** syntax to insert input values into configuration. Inputs are evaluated when GitLab fetches and processes configuration during pipeline creation, before the Runner executes jobs.

~~~mermaid
flowchart TD
    A[Caller provides input] --> B[GitLab reads spec:inputs]
    B --> C{Valid type and constraints?}
    C -->|No| D[Validation error, pipeline not created]
    C -->|Yes| E["Interpolate $[[ inputs.name ]] into YAML"]
    E --> F[GitLab merges and creates pipeline]
    F --> G[Runner executes job]
~~~

Because inputs are interpolated before jobs run:

- They can substitute job names, stages, configuration values, `needs` lists, or script arguments.
- Scripts do not need to wait for an environment variable to be assigned at runtime to learn the input configuration.
- Modifying environment variables inside a job does not change the already-interpolated input value.
- Inputs defined in one file are only available in the file whose `spec` declares them. Other files must receive values through the appropriate input-passing mechanism.

Example of an input used in a job name:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: app
---

"$[[ inputs.job-prefix ]]-lint":
  stage: test
  script:
    - ./lint.sh
~~~

With `job-prefix=frontend`, the generated job name is `frontend-lint`.

### Preserving types and quoting values

When an input replaces an entire YAML value, keep the expression standalone:

~~~yaml
allow_failure: $[[ inputs.allow-scan-failure ]]
needs: $[[ inputs.build-jobs ]]
~~~

When placing an input inside a command string, enclose the expression in quotes appropriate for the shell:

~~~yaml
script:
  - ./deploy.sh --environment "$[[ inputs.environment ]]"
~~~

Input data types and constraints do not automatically sanitize every string for arbitrary shell command assembly. If an input comes from a user or external system, constrain it with `options`/`regex`, quote it appropriately for the context, and avoid constructing shell commands by unvalidated string concatenation.

## 6. Passing inputs to included configurations

Inputs are especially useful when building reusable configurations. The included file declares its contract using `spec:inputs`; the main file passes values via `include:inputs`.

File `ci/deploy.yml`:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      description: "Deployment environment"
      options:
        - staging
        - production
      default: staging
---

deploy:
  stage: deploy
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
~~~

Main `.gitlab-ci.yml` file:

~~~yaml
include:
  - local: ci/deploy.yml
    inputs:
      environment: production
~~~

GitLab loads `ci/deploy.yml`, validates the value `production` against that file's contract, and interpolates the value into the `deploy` job.

If the same file is included multiple times, each `include` entry must pass its own inputs for that inclusion. Inputs of an included file do not automatically become shared inputs in the main file. Likewise, an included file cannot directly read inputs declared in the calling file; if it needs a value, the calling file must pass it via `include:inputs`.

## 7. Pipeline-level inputs: manual runs, API, and schedules

Starting in GitLab 17.11, you can declare inputs for the entire pipeline in the `spec:inputs` header of the main `.gitlab-ci.yml` file. Users can enter values when running a pipeline manually; other systems can pass values via APIs or supported trigger mechanisms.

For example:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      description: "Deployment environment"
      options: [staging, production]
      default: staging
    replicas:
      type: number
      description: "Replica count"
      default: 2
---

deploy:
  stage: deploy
  script:
    - ./deploy.sh "$[[ inputs.environment ]]" "$[[ inputs.replicas ]]"
~~~

In the GitLab UI, open **Build > Pipelines > New pipeline**, choose a branch or tag, and fill in the declared inputs. GitLab displays default values and validates data types before creating the pipeline.

Pipeline inputs must be declared in `spec:inputs` of the main `.gitlab-ci.yml` file. Inputs located inside included files do not replace pipeline-level input definitions. A pipeline has a limit on the number of inputs; current documentation specifies a maximum of 20 pipeline inputs.

### Creating pipelines via the Pipelines API

Since GitLab 17.10, the Pipelines API supports the `inputs` attribute under a feature flag; this feature was enabled by default early on and became generally available in GitLab 18.1.

Example request:

~~~http
POST /api/v4/projects/123/pipeline?ref=main
Content-Type: application/json
PRIVATE-TOKEN: <api-token>

{
  "inputs": {
    "environment": "staging",
    "replicas": 3
  }
}
~~~

`ref` selects the branch or tag. `inputs` is an object mapping input names to their respective values; GitLab validates values against the pipeline's `spec:inputs`. The API access token must still have appropriate permissions to create pipelines. Never put real tokens in examples, repositories, or logs.

### Triggering via the Pipeline Trigger API

The Pipeline Trigger API also supports passing inputs. Example:

~~~sh
curl --request POST \
  --form "token=$TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "inputs[environment]=staging" \
  --form "inputs[replicas]=3" \
  "$GITLAB_URL/api/v4/projects/123/trigger/pipeline"
~~~

The trigger token must be stored in a secret store or protected CI/CD variable. Inputs pass typed and validated parameters; the token only authenticates the pipeline trigger request. Do not put the token in configuration files or print it to logs.

Pipeline-level inputs can also be supplied via pipeline schedules, push options, and trigger/downstream mechanisms supported by GitLab. For automated pipelines, default values allow pipelines to still be created when the trigger source does not send inputs.

## 8. Passing inputs to child pipelines and multi-project pipelines

A parent pipeline can pass inputs to a child pipeline or a pipeline in another project. The receiving pipeline must declare the inputs in `spec:inputs` of the configuration it runs.

### Child pipeline

Child pipeline configuration file `ci/child.yml`:

~~~yaml
spec:
  inputs:
    component:
      type: string
      options: [api, web]
      default: api
---

test_component:
  script:
    - ./test-component.sh "$[[ inputs.component ]]"
~~~

Job in the parent pipeline:

~~~yaml
test_web_child:
  stage: test
  trigger:
    include:
      - local: ci/child.yml
        inputs:
          component: web
~~~

`trigger:include:inputs` passes `component=web` to the child configuration. Passing inputs to child pipelines was introduced in GitLab 17.11.

### Multi-project pipeline

Downstream pipeline in project `platform/deployment` declares:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      options: [staging, production]
      default: staging
---

deploy:
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
~~~

The upstream pipeline can pass values using `trigger:inputs`:

~~~yaml
deploy_downstream:
  stage: deploy
  trigger:
    project: platform/deployment
    branch: main
    inputs:
      environment: production
~~~

`trigger:inputs` was introduced in GitLab 17.11. The downstream pipeline must declare the corresponding inputs; GitLab validates values against the contract in the target project. Access permissions and protected branch/environment policies of the target project still apply.

## 9. Distinguishing `spec:inputs` from CI/CD variables

Inputs and variables can both pass parameters, but they serve different purposes:

| Criterion | CI/CD inputs | CI/CD variables |
|---|---|---|
| Purpose | Declare parameters with a contract, types, and validation. | Provide configuration or environment variables to jobs and scripts. |
| Data types | `string`, `number`, `boolean`, `array`. | Primarily used as environment strings; has dedicated variable types such as `File`. |
| Validation | Can use `options`, `regex`, and `type`. | No equivalent declared type/value contract across every variable. |
| Timing | Interpolated when creating the pipeline or loading configuration. | Provided in the execution environment according to variable scope and precedence. |
| Reference syntax | `$[[ inputs.name ]]`. | `$VARIABLE` or `${VARIABLE}` in shell; YAML expansion depends on the field. |
| Secrets | Not suitable for storing secrets; values participate in pipeline configuration. | Can be managed with masked/protected variables or a secret provider. |
| Overridability | Value is locked in when processing configuration for that run. | Can be overridden by variables from a higher-precedence level. |

Use inputs for parameters with clear value sets or types, such as environments, versions, replica counts, dependent job lists, or test suite selections. Use variables for data needed inside the job environment, runtime configurations, and properly managed confidential data.

Never use inputs to pass passwords, tokens, private keys, or credentials. Inputs can be interpolated into configuration and viewed by anyone with permission to view the pipeline. Secrets belong in protected CI/CD variables or an external secrets management system.

### Inputs do not replace access controls

Having `production` in the `options` list only validates that the value satisfies the contract. It does not prove the requester is permitted to deploy to production. Combine inputs with protected branches, protected environments, deployment permissions, manual approvals, and runner protection rules.

## 10. Version scope and related features

Input capabilities have been added across multiple releases. For GitLab Self-Managed or GitLab Dedicated, check your exact version and feature flag status before using them:

| Feature | Notable Support Milestone | Meaning |
|---|---|---|
| `spec:inputs` | Introduced as beta in 15.11; generally available in 17.0. | Declare inputs for reusable configuration files or pipeline configurations. |
| `include:inputs` | Generally available in 17.0. | Pass values to inputs of an included file. |
| Pipeline-level inputs | Introduced in 17.11; generally available in 18.1. | Accept inputs when running pipelines via UI and supported mechanisms/APIs. |
| Inputs in Pipelines API and Trigger API | Behind feature flag from 17.10; generally available in 18.1. | Pass structured inputs when creating or triggering pipelines via API. |
| `trigger:inputs` and `trigger:include:inputs` | Introduced in 17.11. | Pass inputs to multi-project pipelines and child pipelines. |
| `spec:inputs:rules` | Introduced in 18.7. | Select `options` or `default` based on another input's value. |
| `default: null` in input rules | Introduced in 18.9. | Allow users to enter a custom value when a matching rule applies. |
| `spec:include` for external input definitions | Introduced in 18.6 behind feature flag; generally available in 18.9. | Reuse input definitions stored in a separate file. |
| Job-level inputs | Introduced in 18.10. | Job-specific inputs that can be overridden when running or retrying a manual job; uses `${{ job.inputs.NAME }}` syntax. |
| `options` for array inputs | Introduced in 19.0. | Constrain each element of an array input with a list of options. |

Two advanced capabilities to note:

- Starting in GitLab 18.7, **spec:inputs:rules** allows selecting `options` or `default` of one input based on the value of another input. Starting in 18.9, `default: null` can be used in matching rules to require users to supply a value themselves.
- Starting in GitLab 18.9, **spec:include** can load input definitions from a separate file. The external file contains only the inputs section; the main configuration declares the path in its `spec` header. This is useful when multiple configurations share the same input contract.

### Distinguishing pipeline/configuration inputs from job-level inputs

`spec:inputs` declares inputs for a configuration file or an entire pipeline. The reference syntax is:

~~~yaml
script:
  - echo "$[[ inputs.environment ]]"
~~~

Starting in GitLab 18.10, job-level inputs are a separate mechanism declared directly inside a job, allowing users to override them when running or retrying a manual job:

~~~yaml
test_job:
  inputs:
    test_suite:
      default: unit
      description: "Test suite to run"
      options: [unit, integration, e2e]
  script:
    - ./run-tests.sh "${{ job.inputs.test_suite }}"
~~~

The two syntaxes are not interchangeable. When a configuration needs parameters at the pipeline or reusable configuration level, use `spec:inputs`. When you need dedicated parameters for a manual/retry job and your version supports it, look into job-level inputs.

## 11. Common errors and fixes

| Symptom | Cause | Resolution |
|---|---|---|
| Pipeline fails to create due to missing input. | Required input has no `default`, and trigger source did not pass a value. | Add a `default` for pipeline inputs or ensure callers pass all required values. |
| Value rejected even though it looks right. | Wrong type, does not match `options`, or does not match `regex`. | Check type, case sensitivity, options list, and RE2 pattern. |
| Default value causes validation error. | Default value does not match type, `options`, or `regex`. | Fix `default` so it satisfies all input constraints. |
| Input has no value in included file. | Caller did not pass `include:inputs`, or referencing an input defined in a different file. | Pass separate inputs for each `include` and reference them in the file whose `spec` declares them. |
| Array input causes error in YAML field. | Input was inserted inside a string instead of replacing the entire value, or invalid structure. | Use array input on a field accepting arrays, e.g. `needs: $[[ inputs.build-jobs ]]`. |
| Number/boolean input unexpectedly becomes a string. | Expression is inside a larger string. | Place the expression so it replaces the entire YAML value when type preservation is needed. |
| Automated pipeline fails even though manual runs succeed. | Manual runner entered the input, but push/MR/tag pipelines had no value. | Set safe `default` values for all pipeline inputs. |
| Downstream pipeline does not receive input. | Receiving pipeline has not declared `spec:inputs`, or version does not support `trigger:inputs`. | Check target config and GitLab version; pass via `trigger:include:inputs` or `trigger:inputs` properly. |
| Input is used like a secret. | Credentials are passed in input values or interpolated into configuration. | Move secrets to protected/masked CI/CD variables or a secret provider. |

When debugging, identify which level declared the input: included file, main pipeline, downstream pipeline, or job-level. Then verify the exact passing and referencing syntax for that level. Do not fix errors by arbitrarily renaming an input on only one side, because caller and callee must share the same contract.

## 12. Workflow for designing inputs

When creating a pipeline or reusable configuration:

1. **Identify parameters:** list the values callers genuinely need to adjust.
2. **Choose the input level:** decide whether the input belongs to a reusable file, main pipeline, child/multi-project pipeline, or a manual job.
3. **Declare types:** choose `string`, `number`, `boolean`, or `array` matching the target configuration field.
4. **Set constraints:** add `default`, `options`, `regex`, and `description` where appropriate.
5. **Interpolate in the right place:** use `$[[ inputs.name ]]` and place the expression to preserve types if the YAML field expects an array, boolean, or number.
6. **Pass from caller:** use `include:inputs`, `trigger:inputs`, API, or the UI appropriately; every configuration accepting inputs must receive them explicitly.
7. **Check version support:** cross-check feature support history against your running GitLab instance.
8. **Check security:** never put secrets into inputs; protect environments and execution permissions for jobs with external impact.
9. **Test both valid and invalid cases:** verify valid values are accepted, invalid types or options are rejected, and automated pipelines still run with defaults.

## 13. Self-check

**Scenario 1:** An input declares `type: number` but the caller passes `three`. How does GitLab handle this?

Answer: type validation fails and GitLab reports an error when creating the pipeline or loading the configuration. No job is executed by the Runner.

**Scenario 2:** A pipeline input without a `default` is used in an automated merge request pipeline. Why might the pipeline fail to be created?

Answer: a merge request pipeline has no user manually entering values at creation time. If the trigger source does not pass the required input, GitLab cannot complete validation. Set a `default` or use required inputs only in included configurations where callers always supply them.

**Scenario 3:** A reusable file declares an `environment` input. Can the main `.gitlab-ci.yml` file directly reference `$[[ inputs.environment ]]` from that reusable file?

Answer: no. Inputs are only available within the file whose `spec` defines them. The calling file passes values via `include:inputs`; each file uses inputs within its own scope.

**Scenario 4:** A boolean input is used as the value of `allow_failure`. How should it be interpolated to preserve the boolean type?

Answer: place the expression to replace the entire YAML value, e.g. `allow_failure: $[[ inputs.allow-scan-failure ]]`. If concatenated into a string, the value is interpolated as text.

**Scenario 5:** An external system needs to create a pipeline with `environment=production` and `replicas=3`. Can the API pass these values as inputs?

Answer: yes. Since GitLab 18.1, the Pipelines API and Pipeline Trigger API support `inputs` at general availability. The pipeline must declare the corresponding inputs in `spec:inputs`; GitLab validates values before creating the pipeline.

**Scenario 6:** A job requires users to choose a test suite when running a manual job. Is this the same mechanism as pipeline-level `spec:inputs`?

Answer: not necessarily. Starting in GitLab 18.10, there are dedicated job-level inputs for manual/retry job parameters, referenced with `${{ job.inputs.NAME }}`. Pipeline-level and reusable configuration inputs use `spec:inputs` with `$[[ inputs.NAME ]]`.

By declaring inputs with clear types, defaults, and constraints, pipelines can reject invalid parameters before running jobs. Distinguishing configuration, pipeline, and job inputs helps pass data at the right scope, reuse configurations safely, and keep secrets in appropriate management mechanisms.

## References

- [GitLab CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [Run a pipeline manually](https://docs.gitlab.com/ci/pipelines/)
- [Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [Pipeline trigger tokens API](https://docs.gitlab.com/api/pipeline_triggers/)
- [Job inputs](https://docs.gitlab.com/ci/jobs/job_inputs/)
