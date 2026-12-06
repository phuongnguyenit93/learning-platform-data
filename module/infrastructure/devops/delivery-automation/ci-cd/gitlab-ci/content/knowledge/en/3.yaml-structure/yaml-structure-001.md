# `.gitlab-ci.yml` Structure and Top-Level Keywords

GitLab CI/CD reads the `.gitlab-ci.yml` file in a repository to determine when a pipeline should be created, which jobs it includes, and how those jobs are organized. This file uses YAML syntax, a text format that represents data as key-value structures, lists, and nested groups.

When designing a pipeline, you need to distinguish between two configuration layers. **Top-level keywords** are placed at the root of the file to define general organization, such as `stages`, `workflow`, `variables`, `default`, and `include`. **Jobs** are also declared at the top level of the file, but each job has its own name and contains keywords describing the work, such as `script`, `stage`, `rules`, `artifacts`, or `needs`. Properly distinguishing these two layers makes the configuration readable, avoids misplacing keywords, and keeps the build, test, packaging, and deployment flow under control.

## 1. Location and Overall Structure

In a standard GitLab project, the `.gitlab-ci.yml` file resides in the root directory of the repository. The file is managed with Git just like application source code, so configuration changes are recorded in commits and can be reviewed through merge requests.

A CI/CD file typically has a structure like this:

```yaml
# Settings applied to the entire pipeline or multiple jobs
include:
  - local: '/ci/shared-jobs.yml'

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - when: never

stages:
  - verify
  - build
  - deploy

variables:
  APP_ENV: "test"

default:
  image: node:22-alpine
  before_script:
    - npm ci

# Specific pipeline jobs
lint:
  stage: verify
  script:
    - npm run lint

unit_tests:
  stage: verify
  script:
    - npm test

build_app:
  stage: build
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

This is an illustrative example of the main sections. To run as-is, the repository needs `/ci/shared-jobs.yml`, `package-lock.json`, and the corresponding scripts in `package.json`. If you are not using shared configuration yet, you can omit the `include` section and keep the rest.

The entries at the top level of the file are all nodes of a top-level YAML mapping. Some names such as `stages`, `workflow`, and `variables` are reserved by GitLab for pipeline configuration. Other names such as `lint`, `unit_tests`, and `build_app` are job names chosen by the development team. Job names must be unique in the configuration after included files are combined.

## 2. Essential YAML Rules

YAML relies on whitespace to express structure. Consistent indentation is mandatory for the parser to determine which key belongs to which group.

### Keys and Values

A key and value are typically written in the form `key: value`:

```yaml
variables:
  APP_ENV: "test"
  LOG_LEVEL: "info"
```

`variables` is a top-level key; `APP_ENV` and `LOG_LEVEL` are child keys. The two variables are at the same indentation level, so they are at the same level in the mapping.

### Lists

Lists use a hyphen `-` for each element:

```yaml
stages:
  - verify
  - build
  - deploy

script:
  - npm ci
  - npm run build
```

Elements must be aligned. In this example, `script` is a list of two commands; the runner executes them in order.

### Multiline Strings and Quotes

Strings can be written on a single line or across multiple lines. The `|` symbol preserves newline characters in the text block; the `>` symbol folds lines into a single string with spaces:

```yaml
script:
  - |
    echo "Starting checks"
    npm run lint
    echo "Completed"
```

You should wrap strings in quotes when a value contains characters with special meaning in YAML, such as `:`, `#`, brackets, or conditional expressions. For example:

```yaml
rules:
  - if: '$CI_COMMIT_BRANCH == "main"'
```

In the `if` expression, the outer single quotes tell YAML to preserve the expression as-is; the inner double quotes are part of the comparison expression.

### Indentation and Common Syntax Errors

- Use spaces for indentation; do not use tabs.
- Keys at the same level must have the same indentation level.
- List items must be placed under the correct key that holds the list.
- Do not place `script` at the same level as the job name if `script` is a configuration property of that job.
- Avoid declaring duplicate keys at the same level, as this causes confusion and may cause the configuration to be rejected.
- Comments start with `#` when this character is outside a quoted string.

Incorrect example because `script` is not nested inside the job:

```yaml
unit_tests:
stage: verify
script:
  - npm test
```

Correct example:

```yaml
unit_tests:
  stage: verify
  script:
    - npm test
```

GitLab must be able to parse the YAML before evaluating its CI/CD semantics. Therefore, a file with incorrect indentation structure can prevent the pipeline from being created, even if the commands inside are completely valid.

## 3. Commonly Used Top-Level Keywords

The following keywords typically appear at the top level of the file and shape the pipeline before GitLab evaluates individual jobs.

| Keyword | Role | Notes |
|---|---|---|
| `include` | Loads configuration from other files or sources. | Used to split configuration into reusable parts. |
| `workflow` | Decides when a pipeline is created. | `workflow: rules` runs at the pipeline level. |
| `stages` | Declares pipeline stages and their default order. | Each job belongs to a stage; stages run in order. |
| `variables` | Declares default variables for the pipeline and jobs. | Job-level values can override variables with the same name according to GitLab's precedence rules. |
| `default` | Sets shared job configuration. | A job only receives default values for keywords that the job has not declared itself. |
| `spec` | Declares specifications, such as inputs for a CI/CD component. | Commonly seen when building parameterized reusable configurations. |

### `include`: Sharing and Reusing Configuration

`include` allows loading CI/CD configuration from external sources so the main file stays concise and multiple projects can share templates. Common types include:

- `local`: another file in the same repository.
- `project`: a file in the repository of another GitLab project.
- `remote`: a YAML file via URL.
- `template`: a CI/CD template provided by GitLab.
- `component`: a CI/CD component referenced by component address and version.

Example of including shared files within the same repository:

```yaml
include:
  - local: '/ci/security-jobs.yml'
  - local: '/ci/container-build.yml'
```

Included files are combined with the project's configuration. If a key is declared in multiple places, GitLab applies configuration merge rules; values in the main configuration file can override corresponding sections from included files. For lists such as `script` or `rules`, do not assume GitLab automatically appends two lists together; when keys collide, lists may be replaced according to merge rules. Inspect the merged configuration whenever you need to understand the exact result.

When including from another project or URL, pin a specific `ref` or version so changes in the shared source do not silently alter the pipelines of projects using it.

### `workflow`: Controlling Pipeline Creation

`workflow` operates at the pipeline level. It determines which events are allowed to create a pipeline, typically through `workflow: rules`.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - when: never
```

GitLab evaluates the rules in order and uses the first matching rule. The example above allows merge request pipelines and branch pipelines; all other cases are excluded by the final `when: never` rule.

`workflow: rules` differs from job `rules`. `workflow` decides whether a pipeline is created at all. Once the pipeline is created, each job's `rules` decide whether that job is added to the pipeline and under what conditions it runs. Therefore, when no pipeline is created, check `workflow`; when a pipeline exists but a job is missing, check the `rules` of that job.

### `stages`: Ordering Pipeline Phases

`stages` declares a list of stages in execution order. A simple pipeline might use:

```yaml
stages:
  - verify
  - build
  - package
  - deploy
```

Jobs in the same stage can run in parallel if suitable runners are available. The next stage generally starts after required jobs in the previous stage succeed. GitLab also supports two special stages, `.pre` and `.post`: jobs in `.pre` run at the beginning of the pipeline, and jobs in `.post` run at the end.

If `stages` is not declared, GitLab uses the default stages `build`, `test`, and `deploy`, along with the two special stages `.pre` and `.post`. The stage name in a job's `stage` property must match a declared stage name or a default stage.

### `variables`: Shared Configuration Values

Top-level `variables` declares default environment variables passed to jobs:

```yaml
variables:
  APP_ENV: "test"
  IMAGE_TAG: "$CI_COMMIT_SHORT_SHA"
```

A job can override a variable with the same name:

```yaml
build_app:
  stage: build
  variables:
    APP_ENV: "build"
  script:
    - echo "Building for $APP_ENV"
```

GitLab also has variables defined at the project, group, and instance levels, predefined variables, and variables passed when running a pipeline. When the same name appears in multiple scopes, GitLab applies its variable precedence order. Therefore, do not assume the value in the file is always the final value; check variable sources and scopes if the result differs from expectations.

Sensitive information such as tokens, passwords, and access keys must be stored in CI/CD variables or an integrated secret manager, with appropriate scope, masking, and protected settings. Do not write secret values directly into `.gitlab-ci.yml`, source code, or logs. Variable names can be declared in YAML, but secret values should be provided through a secret management mechanism.

### `default`: Shared Settings for Jobs

`default` helps avoid repeating identical settings across multiple jobs. For example:

```yaml
default:
  image: node:22-alpine
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
```

Jobs receive the default `image`, `before_script`, and `cache` if they do not declare the corresponding key themselves. If a job defines its own `before_script`, the job-level value replaces the default value for that key; GitLab does not automatically concatenate the two command lists. This rule also means `default` is not a mechanism that merges every field of a job.

`default` is commonly used for settings such as `image`, `services`, `before_script`, `after_script`, `cache`, `artifacts`, `tags`, and `retry`. Only place settings in `default` that truly fit most jobs; specialized tasks can declare their own settings.

### `spec`: Inputs for Reusable Configuration

`spec` is used in configurations with specifications, especially when building parameterized CI/CD components with input arguments. A simple example of an input:

```yaml
spec:
  inputs:
    job_stage:
      default: test
---
component_job:
  stage: $[[ inputs.job_stage ]]
  script:
    - echo "Run reusable component job"
```

The `---` separator divides the spec declaration from the CI/CD configuration section. Component users can pass input values to reuse the configuration across different contexts. For regular pipelines, authors usually focus on `workflow`, `stages`, `variables`, `default`, and jobs; `spec` becomes necessary when developing component-style configurations.

## 4. Distinguishing Top-Level Keywords from Job Keywords

Some keywords can appear at multiple levels or have very similar names. Rely on position and function to interpret them correctly.

| Keyword | At Top Level | Inside a Job |
|---|---|---|
| `variables` | Shared default values for jobs in the pipeline. | Job-specific variables, which can override variables of the same name. |
| `image` | Legacy way to set a shared image; new configurations should use `default: image`. | Image used to create the job environment with a supported executor. |
| `services` | Can be used to set shared services; new configurations should use `default: services`. | Auxiliary services such as a database that the job needs to access. |
| `before_script` | Can set shared preparation commands; new configurations should use `default: before_script`. | Commands run before the job's `script` section. |
| `cache` | Can set shared cache; new configurations should use `default: cache`. | Cache policy and paths specific to the job. |
| `stages` | Declares the pipeline's list of stages. | Not a job configuration key; a job uses `stage` to select a single stage. |
| `workflow` | Controls pipeline creation. | Not a job key; a job uses `rules` to control inclusion/execution conditions. |

Legacy global settings such as `image`, `services`, `before_script`, and `cache` can still be encountered in existing repositories. For new configurations, group shared settings under `default` to make clear that they are job defaults.

## 5. Common Keywords Inside a Job

A job is declared at the top level using a name chosen by the development team. The content inside the job defines the work to be performed, when it runs, and which outputs to keep.

| Keyword | Meaning |
|---|---|
| `stage` | The stage to which the job belongs. |
| `script` | One or more commands executed by the runner. |
| `rules` | Conditions determining whether the job is added to the pipeline and how it runs. |
| `needs` | Declares direct dependencies to orchestrate jobs as a DAG and optionally download artifacts from dependent jobs. |
| `artifacts` | Saves job outputs for download or to pass to other jobs. |
| `cache` | Reuses data between runs to reduce preparation time. |
| `tags` | Selects a runner that has all matching tags to pick up the job. |
| `services` | Starts auxiliary services for the job, such as a database or Docker-in-Docker when properly configured. |
| `environment` | Associates the job with an environment such as staging or production. |
| `when` | Controls when the job runs, such as `on_success`, `on_failure`, `always`, or `manual`. |

A minimal job typically requires `script` or an equivalent mechanism to define its work. For example:

```yaml
unit_tests:
  stage: verify
  script:
    - npm test
```

The job name `unit_tests` is a top-level key chosen by the author. `stage` and `script` are indented inside, so they belong to that job's configuration. If `rules`, `artifacts`, or `needs` are added, those keys must also be nested inside the same job.

## 6. Reusing Configuration with Hidden Jobs, `extends`, and YAML Anchors

When multiple jobs share similar configurations, you can create templates to avoid repetitive copying.

### Hidden Jobs and `extends`

A job name starting with a dot, such as `.node_base`, is a hidden job. GitLab does not add hidden jobs to the pipeline as standalone executable tasks. Other jobs can inherit its configuration using `extends`:

```yaml
.node_base:
  image: node:22-alpine
  before_script:
    - npm ci

lint:
  extends: .node_base
  stage: verify
  script:
    - npm run lint

unit_tests:
  extends: .node_base
  stage: verify
  script:
    - npm test
```

GitLab merges configuration from the parent job and child job according to `extends` rules. Mappings can be merged, whereas lists are generally replaced by the list in the child job. Therefore, if a child job redefines `before_script`, you must include in the new list every preparation command the job still needs.

### YAML Anchors and Aliases

YAML supports anchors (`&`) and aliases (`*`) to reuse a structural fragment within the same YAML document:

```yaml
.common:
  script: &common_script
    - npm ci
    - npm run lint

lint:
  stage: verify
  script: *common_script
```

Anchors and aliases are processed by YAML when parsing the file. They are useful for short configuration snippets, but their scope is limited to the YAML document in which they are defined; you cannot create an anchor in one file and reference it directly from another included file. For complex job configurations or inheriting multiple properties, `extends` is usually easier to read.

## 7. Complete Pipeline Example

The example below combines top-level keywords and jobs in a Node.js pipeline. The example assumes the repository has `package-lock.json`, `lint`, `test`, and `build` scripts in `package.json`, and a runner compatible with the `node:22-alpine` image.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - when: never

stages:
  - verify
  - build
  - deploy

variables:
  APP_ENV: "test"
  NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"

default:
  image: node:22-alpine
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

lint:
  stage: verify
  script:
    - npm run lint

unit_tests:
  stage: verify
  script:
    - npm test

build_app:
  stage: build
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

deploy_staging:
  stage: deploy
  script:
    - echo "Replace this line with the staging deployment command"
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: true
    - when: never
```

Execution flow of the example:

1. `workflow: rules` allows pipeline creation on merge requests or branches; other non-matching sources do not create a pipeline.
2. `stages` sets the order `verify`, `build`, then `deploy`.
3. `variables` declares the application environment and shared npm cache location.
4. `default` provides the default image, preparation command, and cache for jobs.
5. `lint` and `unit_tests` run in the `verify` stage; once required jobs finish successfully, the pipeline moves to the `build` stage.
6. `build_app` generates the `dist/` directory and saves it as an artifact for one week.
7. `deploy_staging` only appears as an optional manual job on the default branch. The `echo` command is a placeholder; replace it with the actual deployment command before use.

This example focuses on structure and how keywords work together. A real-world release process also requires proper runner configuration, secret variables, deployment permissions, protected environments, and an artifact handling strategy.

## 8. How to Inspect and Read a Configuration

When reviewing a new `.gitlab-ci.yml` or troubleshooting an error, read it in the following order:

1. **Check YAML syntax**: verify indentation, colons (`:`), lists, and quotes are correct.
2. **Identify configuration sources**: look for `include` to see where else the pipeline pulls configuration from.
3. **Check pipeline creation conditions**: read `workflow: rules` and verify whether the current event matches.
4. **Read the stage order**: check `stages` and note which phases jobs will participate in.
5. **Find shared settings**: inspect `variables` and `default`, then check which jobs override those values.
6. **Read each job**: inspect `stage`, `script`, `rules`, `needs`, `tags`, `artifacts`, and `environment`.
7. **Inspect the merged configuration**: if there are multiple included files or inheritance, inspect the merged result to understand the exact final job.

GitLab provides CI Lint to validate the syntax and validity of CI/CD configurations; this tool can also display the configuration expanded from includes. Use CI Lint or the equivalent feature in the GitLab UI before merging significant configuration changes. Syntax validation does not replace test-running the pipeline, because a valid file can still reference the wrong runner, miss variables, lack dependencies, or run failing commands.

## 9. Common Pitfalls

- **Placing `script` at the top level**: `script` is a job keyword and must be nested inside a named job.
- **Confusing `workflow: rules` with job `rules`**: `workflow` decides whether a pipeline exists; job `rules` decide whether a job appears in the pipeline.
- **Confusing `stages` with `stage`**: `stages` is the pipeline-level list of stages; `stage` is a job property to select a stage.
- **Assuming `default` merges all configurations**: default values are only applied when the job has not declared the corresponding key.
- **Assuming `include` concatenates lists with duplicate keys**: understand merge rules; lists may be replaced.
- **Putting secrets into `variables` in the file**: YAML files are tracked in Git; secrets must be supplied via CI/CD variables or a secret manager.
- **Assuming valid YAML guarantees a successful pipeline**: valid syntax is only the first step; jobs still require suitable runners, permissions, variables, and environments.

## 10. Takeaways

Think of `.gitlab-ci.yml` as a structured specification: top-level keywords shape the pipeline and shared configuration; jobs at the same level declare specific units of work; keywords inside a job determine commands, conditions, dependencies, and outputs. When reading a file, first identify `include`, `workflow`, `stages`, `variables`, and `default`, then read each job in turn. This reading approach makes pipelines easier to maintain and lays the groundwork for safely automating testing, building, packaging, and deployment.
