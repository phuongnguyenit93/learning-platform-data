# Variable Expansion in YAML, GitLab, and the Shell

## Objectives

After this lesson, you will be able to identify at which stage a variable is processed in a GitLab CI/CD pipeline: when GitLab parses the configuration, when the Runner prepares the job, or when the shell executes `script`. You will know variable reference syntax, how to pass values between jobs, how to handle values containing spaces, and how to avoid exposing secrets when using variables.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing pipelines with `.gitlab-ci.yml`. Variables help reuse configuration across jobs and environments, pass commit or branch information, control `rules`, and supply settings to build tools. For a pipeline to work properly, you need to know which variables are available at each moment and which component is responsible for expanding values.

## A variable can be expanded at multiple stages

When reading a line like `IMAGE_REF: "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA"`, do not assume YAML itself substitutes the variables. YAML only parses the document's structure and values. Variable expansion is performed by GitLab, GitLab Runner, or the shell depending on where it is used.

| Stage | Processing Component | Example Responsibilities |
| --- | --- | --- |
| YAML parsing | YAML parser | Recognizes strings, numbers, booleans, lists, mappings, and `.gitlab-ci.yml` structure; does not run shell. |
| Pipeline creation and config evaluation | GitLab | Evaluates `workflow:rules`, `rules:if`, selects jobs, and processes variables in keywords GitLab supports. |
| Job preparation | GitLab Runner | Expands variables in certain Runner-supported keywords, such as image or service names. |
| Command execution | Job shell | Expands `$VAR`, `${VAR}`, command substitution, and shell expressions inside `script`. |

Not every keyword supports variables or uses the same expansion mechanism. Check the documentation for a specific keyword if you need to use variables in `image`, `services`, `cache`, `artifacts`, `environment`, or `rules`. A variable can only be expanded if it already exists at the stage when the processing component needs its value.

## YAML stores values, it does not execute shell

In `.gitlab-ci.yml`, declaring `variables` creates configuration values passed into the job. For example:

```yaml
variables:
  APP_NAME: "orders-api"
  BUILD_DIR: "dist"
  LOG_LEVEL: "info"

build_app:
  stage: build
  script:
    - mkdir -p "$BUILD_DIR"
    - echo "Building $APP_NAME"
    - npm run build
```

The YAML parser reads `"dist"` and `"orders-api"` as strings. When the Runner executes `script`, the shell replaces `$BUILD_DIR` and `$APP_NAME` with their respective values.

Enclose string values in quotes when they could be confused with YAML data types. For example, use `"false"` if you want the environment variable to contain the string `false` rather than the YAML boolean `false`.

```yaml
variables:
  FEATURE_ENABLED: "false"
  RETRY_COUNT: "3"
  RELEASE_CHANNEL: "stable"
```

Environment variables are typically passed as strings. If your application requires a boolean or number, convert and validate the type inside the script or consuming program.

A value in `variables` can reference another variable in contexts where GitLab supports variable expansion. However, such references do not run a shell and do not support all shell syntax. For complex concatenation or computed values, generate the derived variable inside `script` at job runtime.

## Expansion in GitLab configuration

GitLab evaluates certain variables before the Runner starts executing the job. For example, `workflow:rules` and `rules:if` can use predefined variables or CI/CD variables available at pipeline creation time.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

stages:
  - verify

unit_tests:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  script:
    - npm ci
    - npm test
```

In `rules:if`, GitLab compares variable values to decide whether the pipeline or job is created. This expression does not run in a shell. Therefore, do not write `$(command)` or use shell syntax like `$(git rev-parse ...)` inside `rules:if` expecting GitLab to execute commands.

A variable created by a job at runtime cannot affect job selection for that same pipeline. GitLab has already built the pipeline graph and evaluated rules before any script starts.

### Variables in keywords expanded by the Runner

Some keywords are expanded when the Runner prepares the job. For example, a job can choose an image based on a provided variable:

```yaml
variables:
  NODE_IMAGE: "node:22-alpine"

test_app:
  stage: test
  image: "$NODE_IMAGE"
  script:
    - node --version
    - npm ci
    - npm test
```

Here, `image` is a configuration field processed by the Runner according to supported variable expansion mechanisms. This does not mean every string in YAML is expanded automatically. If the variable is not yet available at the stage the Runner needs it, or the keyword does not support expansion, the value may not be substituted as expected.

For fields like `image` and `services`, distinguish between variables expanded before the container is created and variables that only exist inside the container after the job starts. A variable usable in `script` cannot be used to select an image if it is only created inside the script.

## Expansion in the shell when running `script`

In `script`, the Runner's shell executes commands and processes variables using shell syntax. Two common reference forms are `$VARIABLE` and `${VARIABLE}`. The braced form is useful when concatenating a variable with adjacent text:

```yaml
variables:
  APP_NAME: "orders-api"

build_image:
  stage: build
  script:
    - IMAGE_TAG="${CI_COMMIT_SHORT_SHA}"
    - IMAGE_REF="${CI_REGISTRY_IMAGE}/${APP_NAME}:${IMAGE_TAG}"
    - echo "Building ${IMAGE_REF}"
    - docker build -t "${IMAGE_REF}" .
```

The shell performs the steps sequentially:

1. Reads `CI_COMMIT_SHORT_SHA` from the job environment and assigns it to `IMAGE_TAG`.
2. Concatenates the registry, application name, and tag to construct `IMAGE_REF`.
3. Replaces `${IMAGE_REF}` with the constructed value when running the command.
4. Passes the complete image reference to the `docker build` command.

Variable assignments such as `IMAGE_TAG=...` create shell variables for subsequent commands in the same script context. If another job needs the value, pass it through an artifact, dotenv report, or an appropriate storage/exchange mechanism; shell variables do not automatically carry over to other jobs.

## Using quotes properly

Quoting affects how the shell handles a value after expansion:

| Syntax | Shell Behavior |
| --- | --- |
| `"$VAR"` | Expands the variable and preserves the entire result as a single argument, even if it contains spaces. |
| `'$VAR'` | Preserves the literal `$VAR` characters without expanding the variable. |
| `$VAR` | Expands the variable; the result may be split into multiple arguments or undergo wildcard expansion. |
| `${VAR:-default}` | Uses the default value if the variable is unset or empty. |

For example, if `DEPLOY_DIR` is `/srv/apps/orders api`, the following command keeps the path as a single argument:

```bash
mkdir -p "$DEPLOY_DIR"
```

Without quotes, the shell may split the path into two arguments `'/srv/apps/orders'` and `'api'`. When using variables containing paths, branch names, image references, or values that may contain spaces, enclose the variable in double quotes.

Do not use `eval` to force the shell to expand a string multiple times unless you strictly control the data source. `eval` can turn variable content into shell commands, creating a command injection risk if values come from users or untrusted pipelines.

## Variable sources and usage scopes

GitLab can supply variables from several places:

- **Predefined variables:** GitLab automatically generates information about the project, commit, branch, pipeline, job, and registry, such as `CI_PROJECT_PATH`, `CI_COMMIT_SHA`, `CI_COMMIT_REF_NAME`, and `CI_PIPELINE_SOURCE`.
- **Instance, group, and project CI/CD variables:** administrators or project maintainers configure shared values.
- **Pipeline variables:** values passed when creating a pipeline from the UI, API, trigger, or schedule, depending on permissions and project policy.
- **YAML variables:** values declared at the pipeline or job level in `.gitlab-ci.yml`.
- **Dotenv report:** variables written by a job to a dotenv file and published as an artifact for downstream jobs to use.

If multiple sources declare the same variable name, GitLab applies CI/CD variable precedence rules. The actual result may differ from the value you see in `.gitlab-ci.yml`. When debugging, identify the variable source and check the precedence rules for your GitLab version; avoid printing secret values to logs just to trace the source.

Variables declared at the pipeline level can be inherited by jobs; variables declared at the job level apply only to that job. A narrower scope does not inherently mean higher precedence: a variable from the project, group, or pipeline can beat a variable declared in YAML depending on GitLab's precedence rules. Consult the precedence table for your version rather than assuming job-level always overrides project-level. Name variables clearly and avoid duplicate names unless intentional.

## Passing variables between jobs with dotenv artifacts

Shell variables from one job do not automatically exist in another job because each job has its own execution environment. If a downstream job needs a value generated by an earlier job, you can use a dotenv report:

```yaml
stages:
  - prepare
  - deploy

prepare_release:
  stage: prepare
  script:
    - RELEASE_VERSION="1.8.${CI_PIPELINE_IID}"
    - echo "RELEASE_VERSION=${RELEASE_VERSION}" > release.env
  artifacts:
    reports:
      dotenv: release.env

deploy_release:
  stage: deploy
  script:
    - echo "Deploying release ${RELEASE_VERSION}"
    - ./deploy.sh "${RELEASE_VERSION}"
```

GitLab reads `release.env` from the `prepare_release` job's dotenv report and supplies the variables to eligible downstream jobs. The `deploy_release` job can use `RELEASE_VERSION` when running its script.

Dotenv reports are generated after the job runs. Therefore, variables in a dotenv report cannot be used to decide `workflow:rules` or `rules` of the currently running pipeline; those decisions were already made before `prepare_release` started. Do not use dotenv as a mechanism to feed data backward into pipeline creation.

Dotenv is suitable for small metadata such as build versions, preview URLs, or artifact names. Do not use dotenv reports to pass passwords, tokens, or confidential data; artifacts can be downloaded by users with appropriate access in the project.

## File-type variables and secrets

CI/CD variables can be configured with type `File`. With this type, GitLab creates a temporary file containing the value and sets the environment variable to the path of that file. Scripts must read the path from the variable:

```yaml
deploy:
  stage: deploy
  script:
    - deploy-tool --config "$DEPLOY_CONFIG_FILE"
```

If `DEPLOY_CONFIG_FILE` is a file-type variable, the variable holds the path to a temporary file, not the configuration content itself. Do not print the file contents to logs. After the job finishes, GitLab Runner manages the temporary file lifecycle according to the runner's execution mechanism.

For secrets:

- Store tokens, passwords, and keys in CI/CD variables or an organization-approved secret manager.
- Use `masked`/`hidden` where appropriate to reduce the risk of values appearing in logs; masking does not prevent scripts from sending secrets over the network or writing them to artifacts.
- Use `protected` to restrict variables to pipelines on protected refs according to project configuration.
- Use environment scope if a secret is only needed for a specific environment.
- Pass secrets only to jobs that need them and restrict who can modify `.gitlab-ci.yml` or run pipelines on permitted refs.

Do not assume every predefined variable is available at every stage. For example, variables that exist only at job runtime cannot be used to decide `workflow:rules`. Check the predefined variables availability table when you need to use a variable in a specific keyword.

## Troubleshooting when variables do not expand

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Log prints literal `$APP_NAME` | Shell does not see the variable, variable was not passed into the job, or value was enclosed in single quotes. | Check scope, variable name, and quoting; print only non-sensitive variables. |
| `image` is not selected from variable | Variable is unavailable at the stage the Runner needs it or keyword does not support the desired expansion. | Check the keyword and variable source; use a value available before job creation. |
| `rules:if` does not match | Variable does not exist yet when GitLab evaluates rules or expression syntax is invalid. | Check variable source, availability timing, and `if` expression. |
| Value containing spaces gets split | Variable is not quoted in the shell. | Use `"$VARIABLE"` or `"${VARIABLE}"` inside double quotes. |
| Downstream job does not see variable created by earlier job | Variable existed only in the earlier job's shell or dotenv report was not published/received. | Use a dotenv artifact and verify stage, artifact, and variable name. |
| Value differs from YAML declaration | Another variable source has higher precedence. | Identify the variable source and check for duplicate keys at project, group, pipeline, or job level. |

When investigating, record the variable name, declaration location, required stage, and referencing keyword. Never put secret values in logs, tickets, or debug messages.

## Practice exercise

1. Declare `APP_NAME` and `BUILD_DIR` in YAML; use them in `script` to create the build directory and print non-sensitive information.
2. Use `CI_COMMIT_SHORT_SHA` to construct `IMAGE_TAG`, then build an image reference using the shell.
3. Put a variable into `rules:if` and observe the job being included or omitted from the pipeline based on its value at pipeline creation time.
4. Use a variable in `image` or `services` per supported keywords; verify the Runner pulls the right image.
5. Create a `prepare_release` job that exports `RELEASE_VERSION` via a dotenv report and a downstream job that uses that variable.
6. Create a file-type variable in a test project and use its path in a tool command; do not print the file contents.
7. Try the same variable name in two scopes in a test project to observe precedence, then rename them to avoid conflict.

When finished, you can trace a variable's journey from YAML configuration to GitLab, the Runner, and the shell. Identifying the exact expansion stage helps you write accurate `rules`, select images at the right time, pass metadata between jobs, and protect secrets in both logs and artifacts.
