# Running Manual Pipelines with Controlled Inputs

## Objectives

After this lesson, you will be able to launch pipelines from the GitLab UI with clearly constrained parameters, such as the deployment environment and release version. You will learn how to declare CI/CD inputs, choose the appropriate ref, validate inputs at job runtime, and combine them with protected branches, protected environments, and user permissions.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. Manual pipelines are useful when you need to run an on-demand task, test a specific version, or deploy to staging/production after human decision-making. Inputs need a clear scope so operators do not accidentally select an unauthorized ref, environment, or operation.

## Running a manual pipeline vs. running a manual job

GitLab has two easily confused concepts:

- **Run pipeline:** a user opens the CI/CD UI, selects a branch or tag, enters parameters, and clicks Run. The pipeline is created with source `CI_PIPELINE_SOURCE=web`.
- **Manual job:** a pipeline has already been created, but a job with `when: manual` waits for a user to click the Play button to proceed.

Run pipeline determines which new pipeline is created and which inputs it receives. A manual job is an approval or action step waiting inside an existing pipeline. You can combine both; for example, a user manually runs a pipeline with the `production` environment, and then the production deploy job waits for an authorized user to click Play.

## Choosing a ref before running

On the **Build > Pipelines > New pipeline** page (or the equivalent section in your GitLab version), the operator selects a branch or tag. That ref determines the revision the pipeline checks out and uses.

Before clicking Run pipeline, verify that:

- The branch or tag exists and points to the intended commit.
- The commit has passed review and required checks appropriate for the release process.
- For production, the ref is protected according to repository policy.
- The operator has permission to create pipelines and permission to deploy to the target environment.
- The CI/CD inputs are selected for the right purpose.

Do not allow a free-form parameter to choose an arbitrary branch or commit inside a script. The ref selected in the pipeline UI is part of the execution context; branch/tag access and protected refs must be managed in GitLab.

## Using CI/CD inputs to constrain values

CI/CD inputs let you declare data types, default values, option lists, or regular expressions. When a user creates a pipeline, GitLab can render these inputs in the form and validate values before creating the pipeline.

Example header of `.gitlab-ci.yml` declaring two inputs:

```yaml
spec:
  inputs:
    target_environment:
      description: "Target deployment environment"
      type: string
      options:
        - staging
        - production
      default: staging
    release_version:
      description: "Release version in vMAJOR.MINOR.PATCH format"
      type: string
      regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'
---

variables:
  DEPLOY_ENV: "$[[ inputs.target_environment ]]"
  RELEASE_VERSION: "$[[ inputs.release_version ]]"
```

In this example:

- `target_environment` accepts only `staging` or `production`; the default is `staging`.
- `release_version` must match a format such as `v2.4.1`.
- The `---` separator divides the inputs declaration from the pipeline configuration.
- The configuration maps the inputs into clearly named variables for jobs to consume.

The `release_version` input has no default, so the operator must provide a value. If you want to allow a default value, declare it explicitly and ensure it aligns with release policy.

CI/CD inputs require a GitLab version that supports pipeline inputs. Syntax and UI rendering may depend on the instance version; verify using CI Lint and your project's New pipeline form.

## Choosing appropriate input types and constraints

Choose the input type based on the actual data:

| Type or constraint | When to use | Example |
| --- | --- | --- |
| `string` | Environment name, version, component name. | `staging`, `v2.4.1` |
| `number` | Retry count, worker count, or quantity limit. | `3`, `8` |
| `boolean` | Toggle a predefined behavior on or off. | `true`, `false` |
| `array` | List of components or structured choices. | `['api', 'web']` |
| `options` | A finite set of allowed values. | `staging`, `production` |
| `regex` | Strings matching a defined format. | `^v[0-9]+\.[0-9]+\.[0-9]+$` |

Prefer `options` for a finite set of choices and `regex` for formats expressible as a pattern. Avoid overly broad regexes such as `.*` if the goal is to constrain input.

Do not use CI/CD inputs to pass passwords, access tokens, private keys, or confidential data. Inputs can appear in expanded configurations, pipeline details, or job logs. Secrets must be stored in protected CI/CD variables or an appropriate secret manager.

## Re-validating before executing actions

GitLab validates inputs against the declaration, but jobs should still validate business conditions before deploying. For example:

```yaml
validate_manual_request:
  stage: validate
  image: alpine:3.21
  script:
    - |
      set -eu
      case "$DEPLOY_ENV" in
        staging|production) ;;
        *) echo "Unsupported deployment environment" >&2; exit 1 ;;
      esac
      printf '%s' "$RELEASE_VERSION" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'
      if [ "$DEPLOY_ENV" = "production" ] && [ "$CI_COMMIT_REF_PROTECTED" != "true" ]; then
        echo "Production deployment requires a protected ref" >&2
        exit 1
      fi
      echo "Manual request validation passed"
```

This job re-checks the allowlist, version format, and the protected ref requirement for production. Do not print secrets or the entire environment to logs.

Validation and authorization are two distinct concerns. `DEPLOY_ENV=production` may be a valid value, but the operator still needs permission to deploy to production. GitLab protected environments and user permissions form the authorization layer; a script cannot grant permissions to itself via an input variable.

## Example pipeline launched only from the UI

The complete example below allows pipeline creation only from Run pipeline in the UI. Staging is deployed after validation succeeds; production includes an additional manual job waiting for an authorized user to trigger it.

```yaml
spec:
  inputs:
    target_environment:
      description: "Target deployment environment"
      type: string
      options:
        - staging
        - production
      default: staging
    release_version:
      description: "Version in vMAJOR.MINOR.PATCH format"
      type: string
      regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'
---

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - when: never

variables:
  DEPLOY_ENV: "$[[ inputs.target_environment ]]"
  RELEASE_VERSION: "$[[ inputs.release_version ]]"

stages:
  - validate
  - deploy

validate_manual_request:
  stage: validate
  image: alpine:3.21
  script:
    - |
      set -eu
      case "$DEPLOY_ENV" in
        staging|production) ;;
        *) echo "Unsupported environment" >&2; exit 1 ;;
      esac
      printf '%s' "$RELEASE_VERSION" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'
      if [ "$DEPLOY_ENV" = "production" ] && [ "$CI_COMMIT_REF_PROTECTED" != "true" ]; then
        echo "Production requires a protected ref" >&2
        exit 1
      fi

deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - validate_manual_request
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web" && $DEPLOY_ENV == "staging"'
    - when: never
  environment:
    name: staging
  resource_group: staging
  script:
    - ./ci/deploy.sh staging "$RELEASE_VERSION"

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - validate_manual_request
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web" && $DEPLOY_ENV == "production" && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
  resource_group: production
  script:
    - ./ci/deploy.sh production "$RELEASE_VERSION"
```

In this configuration:

- `workflow:rules` creates pipelines only when the source is `web`, meaning a user launched it from the UI.
- The operator selects the environment and version in the inputs form.
- `validate_manual_request` checks the inputs and rejects production on an unprotected ref.
- `deploy_staging` is included only when staging is selected.
- `deploy_production` is included only when production is selected on a protected ref; the job is manual and blocking because `allow_failure: false`.
- `resource_group` serializes deployments to the same environment.

The protected environment `production` must be configured in the project to restrict who is allowed to deploy. If the project uses approval rules or deployment approvals, enable them according to organizational policy. A manual job does not replace permission configuration.

This example assumes the deploy image already contains `./ci/deploy.sh` and the necessary tools. In a real project, use a vetted deploy image pinned by version/digest, and provide credentials via protected variables or a secret manager with an appropriate environment scope.

## Manual pipeline is not a manual job

The following three cases behave differently:

| Case | How it is launched | Source or state |
| --- | --- | --- |
| Run pipeline from UI | User selects ref and inputs, then clicks Run pipeline. | Pipeline source is typically `web`. |
| Pipeline created by API | System calls the Pipelines API. | Pipeline source is `api`. |
| Manual job in a pipeline | User clicks Play on an already-created job. | Job has `when: manual`; no new pipeline is created. |

If `workflow:rules` allows only `web`, pipelines from the API or schedules will not be created. If the project needs those sources, add separate rules and specify which inputs are permitted for each source.

A manual job can be optional or blocking depending on where it is declared and `allow_failure`. When a manual job is inside `rules`, set `allow_failure` explicitly to avoid misunderstanding pipeline status. For production approvals, `allow_failure: false` is typically needed so the pipeline waits for a decision.

## Pipeline variables in versions without inputs support

If a GitLab instance does not yet support pipeline inputs, a project can use pipeline variables as parameters when running a manual pipeline. However, variables provide weaker type and value constraints; operators can enter arbitrary strings.

If you must use variables:

- Validate against an allowlist and expected format in the job before using them.
- Restrict the minimum role allowed to pass pipeline variables in project settings if your version supports it.
- Do not allow input variables to override critical control values such as script names, executables, or deploy permissions.
- Do not pass secrets through the input variables form; use protected CI/CD variables or a secret manager.
- Clearly document which variables are public parameters and which are administrator-managed configuration.

Pipeline variables follow specific precedence rules and can override values across scopes. When a value produces an unexpected result, inspect the variable source and precedence order rather than assuming a variable declared in YAML always wins.

## Controlling secrets and deploy permissions

Do not put the following values in user-entered inputs or parameters:

- Database or registry passwords.
- Personal access tokens, project access tokens, or trigger tokens.
- Private SSH keys, signing keys, or cloud secrets.
- Production credentials or internal connection details.

Store secrets in CI/CD variables or a secret manager. For GitLab variables, consider protected, masked/hidden attributes, and environment scope as needed. Protected variables are exposed only in protected-ref contexts; environment scope restricts access to jobs targeting the configured environment.

For production deployments, verify all of the following simultaneously:

1. The ref is protected and the commit has passed required checks.
2. The pipeline operator has the required permissions.
3. The protected environment restricts deployment to authorized users.
4. Deployment approval is completed if required by the project.
5. The job receives production secrets only within the right environment.
6. The deploy script verifies the version and artifact before changing the system.

Do not use an input like `SKIP_APPROVAL=true` or `FORCE_DEPLOY=true` to bypass GitLab policies. Approval authority must reside in authorization mechanisms, not in caller-supplied data.

## Recording and tracing manual runs

For investigation or auditing, record non-sensitive metadata:

- Pipeline ID and pipeline URL.
- Selected commit SHA, branch, or tag.
- User who launched the pipeline.
- Selected environment and version inputs.
- Deploy job, environment, and outcome.
- Deployed artifact version or checksum.

Safe logging example:

```sh
echo "Pipeline: $CI_PIPELINE_ID"
echo "Commit: $CI_COMMIT_SHA"
echo "Environment: $DEPLOY_ENV"
echo "Release version: $RELEASE_VERSION"
```

Do not print tokens, passwords, private keys, or outputs containing secrets. If inputs need to be logged, log only fields classified as non-sensitive.

## Troubleshooting common issues

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| Inputs not visible in the Run pipeline form | Instance does not support pipeline inputs, `spec:inputs` is misconfigured, or configuration file is invalid. | Check version, CI Lint, `---` separator, and placement of the `spec` section. |
| Pipeline not created from the UI | `workflow:rules` does not allow the `web` source. | Check rules and pipeline creation error messages. |
| Pipeline created but deploy job missing | Job `rules` do not match the input or ref; invalid environment. | Check resolved values, `CI_PIPELINE_SOURCE`, and protected ref status. |
| Production job skipped | Production selected on an unprotected ref or rule mismatch. | Run from an authorized protected ref and check the validation job. |
| Production job waiting for Play | This is a manual blocking job by design. | An authorized deployer must review and trigger the job. |
| Job rejected despite valid input | Operator lacks deploy permission or protected environment requires approval. | Check environment permissions and approval settings. |
| Variable value differs from entered value | A pipeline variable may override the variable via precedence. | Check variable source, project/group settings, and input mapping. |
| Script mishandles values with spaces | Variable is unquoted or concatenated into a command string. | Quote each argument, use an allowlist, and avoid `eval`/`sh -c`. |

When investigating, cross-check the pipeline source, ref, selected inputs, resolved variables, protected-ref status, and environment permissions. Do not ask users to re-send secrets or paste sensitive values into logs.

## Hands-on exercise

1. Declare the `target_environment` input with `options` containing staging and production, defaulting to staging.
2. Declare the `release_version` input with a regex for the `vMAJOR.MINOR.PATCH` format.
3. Create a pipeline that runs only when `CI_PIPELINE_SOURCE` is `web`.
4. Add a validation job that checks the environment, version, and protected ref.
5. Add an automatic staging job and a manual blocking production job.
6. Configure a protected `production` environment and restrict who is allowed to deploy.
7. Run the pipeline from an unprotected branch with the production input; verify that validation rejects it.
8. Run from a protected ref with the staging input; verify that the staging job is created.
9. Run from a protected ref with the production input; verify that the production job waits for an authorized user to click Play.
10. If your instance does not yet support inputs, test the pipeline variables approach with an allowlist and role restriction, and note the limitations.

Once complete, you can launch manual pipelines with typed and well-bounded parameters, validate them before taking action, and let GitLab enforce environment access control. Inputs reduce entry errors; protected refs, protected environments, and approvals determine who is allowed to release.
