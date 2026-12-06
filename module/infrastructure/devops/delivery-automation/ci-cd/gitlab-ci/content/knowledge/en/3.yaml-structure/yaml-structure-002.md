# `stages`, `default`, and `variables` in Shared Configuration

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on practice in designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely.

In a pipeline, multiple jobs often share execution order, runtime environment, and certain configuration values. GitLab CI/CD provides three top-level keywords to describe these shared elements: `stages`, `default`, and `variables`. `stages` defines the phases of the pipeline; `default` provides default configuration for each job; `variables` declares default environment variables passed into jobs. Understanding the scope of each keyword keeps configurations concise, consistent, and easy to modify as the pipeline grows.

After this lesson, learners will be able to design stage ordering, explain how jobs receive configuration from `default`, declare and override variables at the pipeline or job level, and identify common mistakes when combining these three keywords.

## 1. Three Top-Level Keywords

These keywords are declared at the root level of the `.gitlab-ci.yml` file, at the same level as jobs:

```yaml
stages:
  - validate
  - build
  - test
  - deploy

default:
  image: alpine:3.21
  before_script:
    - echo "Starting job $CI_JOB_NAME"

variables:
  APP_ENV: "ci"
  OUTPUT_DIR: "dist"

check-config:
  stage: validate
  script:
    - echo "Checking configuration"
```

In this example, GitLab reads `stages` to determine the phase order; `default` provides a shared image and preparation command for jobs; `variables` sets two pipeline-scoped environment variables. The `check-config` job references the `validate` stage and receives the applicable default values.

You can visualize the scope as follows:

```mermaid
flowchart TD
    A[.gitlab-ci.yml] --> B[stages: phase ordering]
    A --> C[default: default job configuration]
    A --> D[variables: shared environment variables]
    B --> E[Jobs in each stage]
    C --> E
    D --> E
    E --> F[Runner executes jobs]
```

The three keywords serve different purposes. `stages` controls pipeline flow; `default` sets job-level configuration values; `variables` supplies configuration data for processes running inside jobs and for GitLab contexts that support variables.

## 2. Declaring Order with `stages`

`stages` accepts a list of stage names. The order in the list determines the normal execution order of the pipeline. For example:

```yaml
stages:
  - validate
  - build
  - test
  - package
  - deploy
```

Each job can declare its stage using the `stage` keyword:

```yaml
lint:
  stage: validate
  script:
    - echo "Lint source code"

compile:
  stage: build
  script:
    - echo "Compile application"

unit-test:
  stage: test
  script:
    - echo "Run unit tests"
```

GitLab runs jobs in the same stage in parallel if resources and runners allow. In standard stage-based flow, the next stage begins once the jobs in the preceding stage have finished without any pipeline-blocking failures. A job with `allow_failure: true` can fail without blocking the next stage according to GitLab rules.

### Default Stages and Special Stages

If `stages` is not declared, GitLab uses the default stage order: `.pre`, `build`, `test`, `deploy`, `.post`. A job without a `stage` declaration is assigned to the `test` stage. Therefore, when defining a custom stage list, ensure each job's `stage` matches a declared name; if you want to omit `stage` on a job, the custom list needs to include `test`.

`.pre` and `.post` are two special stages. Jobs in `.pre` run before regular stages; jobs in `.post` run after regular stages. They are built into GitLab and do not need to be added to a custom `stages` list. If a pipeline only contains jobs in `.pre` or only jobs in `.post`, GitLab does not create a pipeline to run them.

Stage names must be used consistently. For example, `build` and `Build` are two different strings; if you declare `stage: Build` while the list only has `build`, the configuration does not match. A job referencing a non-existent stage makes the pipeline configuration invalid.

### Stages and `needs`

`stages` creates ordering and waiting boundaries between phases. When optimizing execution time, `needs` lets a job declare direct dependencies on other jobs. A job with `needs` can start as soon as its dependencies complete, even while other jobs in the previous stage are still running. `needs: []` allows a job to start as soon as the pipeline is created without waiting for earlier stages.

For example, two independent test jobs can run right after the build completes without waiting for another long-running test job. When using `needs`, accurately describe the dependencies and required artifacts to download; do not assume stage ordering remains the sole barrier for every job.

```yaml
stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  script:
    - ./build.sh
  artifacts:
    paths:
      - dist/

test-app:
  stage: test
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./test.sh
```

In this example, `test-app` explicitly declares that it requires `build-app` and that job's artifacts. Once the build job finishes, the test job can be scheduled according to the dependency relationship.

## 3. Providing Shared Configuration with `default`

`default` is a mapping containing keywords allowed as default values for jobs. It helps avoid repeating settings such as image, `before_script`, cache, artifacts, tags, or retry across multiple jobs.

For example:

```yaml
default:
  image: alpine:3.21
  before_script:
    - echo "Starting $CI_JOB_NAME"
  interruptible: true

stages:
  - validate
  - test

check-format:
  stage: validate
  script:
    - echo "Check format"

run-tests:
  stage: test
  script:
    - echo "Run tests"
```

Both jobs receive the image, `before_script`, and `interruptible` from `default`, unless a job declares its own value for the corresponding keyword. Commonly supported keywords in `default` include `image`, `services`, `before_script`, `after_script`, `cache`, `artifacts`, `tags`, `retry`, and `interruptible`. Only place keywords supported by GitLab inside `default`; job-specific properties such as `stage` and `script` are declared directly inside each job.

### Override Rules

When a job declares the same keyword as `default`, the job-level configuration takes precedence. GitLab copies the default value into the job if the job has not defined that keyword. This mechanism does not automatically deep-merge lists or mappings.

For example:

```yaml
default:
  image: alpine:3.21
  before_script:
    - echo "Shared command"

job-a:
  script:
    - echo "Job A"

job-b:
  image: node:22-alpine
  before_script:
    - npm ci
  script:
    - npm test
```

`job-a` receives the Alpine image and the default `before_script` command. `job-b` uses the Node image and its own `before_script` list; the `echo` command from `default` is not automatically prepended to `npm ci`. If you want the job to run both commands, declare both in that job's `before_script` or use an appropriate shared YAML construct.

`default` is also not a mechanism for inheriting every pipeline property. For instance, `variables` is a separate top-level keyword and must not be placed inside `default` to create global variables. Distinguish default job configuration from shared environment variables.

### Controlling Inheritance with `inherit`

Normally, a job receives the values in `default` and global variables. When a specialized job should not receive them, use `inherit` to control what is inherited:

```yaml
special-job:
  inherit:
    default: false
    variables: false
  image: alpine:3.21
  script:
    - echo "Job declares all required configuration itself"
```

`inherit: default: false` disables receiving configuration from `default`; `inherit: variables: false` disables receiving global variables declared in `.gitlab-ci.yml`. These two options are independent. You can use a list instead of `false` when you want to inherit only specific default keywords or specific variables. Disabling inheritance does not remove configuration declared directly inside the job.

## 4. Declaring Shared Variables with `variables`

Top-level `variables` declares default variables for jobs in the pipeline. GitLab injects these values into the job environment so scripts and variable-aware features can use them.

```yaml
variables:
  APP_ENV: "ci"
  OUTPUT_DIR: "dist"
  ENABLE_REPORT: "true"

build-app:
  stage: build
  script:
    - echo "Environment: $APP_ENV"
    - echo "Output: ${OUTPUT_DIR}"
    - ./build.sh "$OUTPUT_DIR"
```

Inside a job's shell, variables are typically referenced as `$VAR_NAME` or `${VAR_NAME}`. Exact expansion syntax depends on where it is used: the shell expands variables in script commands; certain keywords are processed by GitLab or the Runner with their own mechanisms; not every value in `.gitlab-ci.yml` supports variable expansion in the same way. Check the rules for each keyword when using variables in configuration instead of assuming every field behaves like a shell.

### Job-Level Variables Override Global Variables

A job can declare its own `variables`. If a variable has the same name as a global variable, the job-level value takes precedence within that job:

```yaml
variables:
  APP_ENV: "ci"
  LOG_LEVEL: "info"

deploy-staging:
  stage: deploy
  variables:
    APP_ENV: "staging"
  script:
    - echo "Deploy to $APP_ENV with log level $LOG_LEVEL"
```

In `deploy-staging`, `APP_ENV` has the value `staging`; `LOG_LEVEL` still receives `info` from the pipeline level. Other jobs continue to receive `APP_ENV=ci` unless they override it.

GitLab also supports variables configured at the project, group, instance, or pipeline level, as well as predefined variables. When multiple sources declare the same name, GitLab applies CI/CD variable precedence order. Because this order depends on variable type and how the pipeline was triggered, whenever you see an unexpected value, check the variable source and the variable precedence documentation for your GitLab version. Never assume top-level file variables always win over all other sources.

### Data Types and Value Formatting

Variable values in `.gitlab-ci.yml` should be treated as strings. Wrap values in quotes if YAML might interpret them as booleans, numbers, empty strings, or if they contain special characters:

```yaml
variables:
  FEATURE_ENABLED: "false"
  RETRY_COUNT: "3"
  EMPTY_OPTION: ""
  API_BASE_URL: "https://example.invalid/api"
  MESSAGE: "build: release candidate"
```

Quoting makes the intended value explicit and prevents YAML from parsing `false` as a boolean or `3` as a number. For strings containing `:`, `#`, quotes, or other special characters, choose the appropriate YAML quoting style. When using values in shell commands, still quote arguments to avoid unexpected word splitting or character interpretation.

### Configuration Variables Are Not a Secrets Store

Variables declared directly in `.gitlab-ci.yml` are suitable for non-sensitive configuration values, such as environment names, output directories, or build modes. Do not commit passwords, access tokens, private keys, or credentials to the repository. For sensitive data, use managed CI/CD variables in GitLab settings or an appropriate secrets mechanism; configure protected, masked, and environment scopes as needed.

Masked variables help reduce the chance of raw values appearing in logs, but they do not stop a script from intentionally exfiltrating data or transforming a value before printing it. Protected variables are only exposed in protected ref contexts according to GitLab rules. Therefore, restrict permissions to edit pipelines, control pipelines from forks/merge requests, and supply secrets only to jobs that genuinely need them.

## 5. Combining `stages`, `default`, and `variables`

The following example combines all three keywords in a small pipeline. The pipeline has four stages; jobs share an image and startup command, except the build and test jobs override the image. The `APP_ENV` variable defaults to `ci`, while the deploy job overrides it to `production`.

```yaml
stages:
  - validate
  - build
  - test
  - deploy

default:
  image: alpine:3.21
  before_script:
    - echo "Starting $CI_JOB_NAME"

variables:
  APP_ENV: "ci"
  OUTPUT_DIR: "dist"

check-config:
  stage: validate
  script:
    - echo "Validate pipeline configuration"

build-app:
  stage: build
  image: node:22-alpine
  variables:
    NODE_ENV: "production"
  before_script:
    - npm ci
  script:
    - npm run build
  artifacts:
    paths:
      - dist/

test-app:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm test

deploy-app:
  stage: deploy
  variables:
    APP_ENV: "production"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - echo "Deploy to $APP_ENV"
```

Reading the configuration layer by layer:

1. `stages` defines the order `validate`, `build`, `test`, `deploy`.
2. `default` provides Alpine and `before_script` to jobs that do not override those keywords.
3. `variables` provides `APP_ENV` and `OUTPUT_DIR` to jobs.
4. `build-app` and `test-app` replace the default image with Node. `build-app` also replaces `before_script`, so only `npm ci` runs in the preparation step.
5. `build-app` adds `NODE_ENV` at the job level; `deploy-app` overrides `APP_ENV` to `production` and is only created when its `rules` condition matches.

This example focuses on illustrating how the three keywords work together. When applying this to a real project, ensure scripts, images, artifacts, dependencies, and runners fit the application and deployment environment.

## 6. Common Errors and How to Check Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Pipeline reports invalid stage | Job references an undeclared stage or has a case mismatch | Compare each job's `stage` against the `stages` list |
| Job without `stage` runs at an unexpected point | Job is assigned to `test` by default | Declare `stage` explicitly or include `test` in your custom stage list |
| Job does not receive shared image or `before_script` | Job declared the same keyword and overrode the default value | Inspect job configuration; include needed commands in the job-level value |
| Assuming `before_script` lists are automatically concatenated | `default` does not deep-merge with job configuration | Declare the complete list of commands in the job or use a shared YAML construct |
| Variable has an unexpected value | Variable with the same name comes from job, project, group, pipeline, or a higher-precedence source | Check variable sources, scopes, and precedence order |
| `false` or `3` is misinterpreted | YAML parsed the value as a boolean or number | Write variable values as quoted strings |
| Secrets appear in logs or repository | Sensitive data was written directly in YAML or scripts | Move secrets to CI/CD variables/secrets and restrict access permissions |

When inspecting a pipeline, ask in sequence: which stage contains the job and what does the next stage depend on; which keywords did the job receive from `default` and which were overridden; is the variable coming from the pipeline level, job level, or another CI/CD source. Checking by scope helps locate root causes without reading every line of script from the start.

## 7. Takeaways for Designing Shared Configuration

- Use `stages` to describe the main phases of the software delivery process; keep names short, clear, and consistent.
- Use `default` for shareable execution settings such as image, preparation commands, cache, or tags; check whether any jobs override those keywords.
- Use `variables` for non-sensitive configuration parameters needed across multiple jobs; declare job-specific variables when tasks differ.
- Use `inherit` when a job needs to restrict inherited settings or variables.
- Use CI/CD variables or an appropriate secrets mechanism to manage credentials; never store secrets in the repository.
- Validate `.gitlab-ci.yml` with CI Lint or GitLab's configuration validation tool before relying on the pipeline for releases.

When these three keywords are organized at the right scope, the pipeline configuration clearly expresses three decisions: **in what order jobs run, what default environment jobs receive, and which configuration values jobs use**. This forms the foundation for scaling pipelines to building, testing, packaging, and deploying while maintaining consistency across jobs.
