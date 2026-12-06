# Using `inherit` to Control Inheritance of Default Configuration

In a GitLab CI/CD pipeline, multiple jobs often share the same execution environment, preparation commands, or configuration variables. Repeating those settings in every job quickly makes `.gitlab-ci.yml` long and hard to maintain. GitLab provides `default` to declare shared settings and a top-level `variables` section to declare global variables for jobs.

However, not every job needs to receive all shared settings. A production deployment job might need its own image, skip test preparation commands, or require only a few configuration variables. The `inherit` keyword lets each job choose what to inherit from `default` and from top-level `variables`. This allows the pipeline to reuse shared settings while maintaining clear boundaries between different types of work.

This lesson belongs to the module on practical GitLab CI/CD pipeline design with `.gitlab-ci.yml`. Learners will explore the scope of `inherit:default` and `inherit:variables`, how to select full or partial inheritance, how to combine inherited settings with job-specific settings, and common misconceptions when controlling inheritance.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the purpose of `default`, global variables, and the `inherit` keyword.
- Distinguish `inherit:default` from `inherit:variables`.
- Use `true`, `false`, or a list of names to select inherited content.
- Combine inherited configuration with each job's own configuration.
- Distinguish `inherit` from `extends` and other CI/CD variable sources.
- Design inheritance rules that keep pipelines readable, safe, and maintainable.

## Why Control Inheritance?

Imagine a project with jobs for linting, unit testing, packaging, and deployment. Most jobs use the same container image, the same environment setup commands, and variables like `APP_ENV`. If these values are repeated across every job, updating an image version or setup command requires editing many places, and missing one job can cause steps to run in inconsistent environments.

GitLab allows declaring shared settings in `default` and global variables in `variables`, which jobs receive by default. However, a specialized deployment job may need a release-tooling image, skip installing application dependencies, and need only the `DEPLOY_REGION` variable. Without inheritance control, the job could receive unsuitable settings or risk conflicting with its dedicated environment.

`inherit` solves this by letting a job decide:

- Whether to receive all keywords from `default`, none of them, or only selected keywords.
- Whether to receive all global YAML variables, none of them, or only selected variables.

This allows shared configuration to be reused intentionally, with each job receiving only settings appropriate for its role.

## Distinguishing `default`, `variables`, and `inherit`

The three elements serve distinct roles:

| Element | Scope | Controlled Content |
|---|---|---|
| `default` | Top level of configuration | GitLab-supported default keywords, such as `image`, `before_script`, `after_script`, `cache`, `retry`, `services`, `tags` |
| `variables` | Top level of configuration | CI/CD variables defined in YAML that jobs can use |
| `inherit` | Inside individual job configuration | Whether the job receives all, part, or none of `default` and global `variables` |

For example, `default` provides a shared image and setup commands; `variables` declares `APP_ENV` and `LOG_LEVEL`; and `inherit` sits inside a job to adjust which parts that job receives.

`inherit` is a job-level setting. It is not declared as a global filter inside `default`. Each job can have its own inheritance policy tailored to its task.

## Controlling Inheritance from `default`

`inherit:default` controls whether a job receives keywords declared in the top-level `default` block.

### Inheriting Everything

If `inherit:default` is omitted, a job inherits `default` keywords according to GitLab rules. You can write `true` explicitly to show intent:

~~~yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Prepare common environment"
  retry: 1

unit_test:
  stage: test
  inherit:
    default: true
  script:
    - echo "Run unit tests"
~~~

In this example, `unit_test` inherits `image`, `before_script`, and `retry` from `default`. Commands in `before_script` run before commands in `script` as part of the job's execution flow.

### Disabling Default Configuration Inheritance

Set `inherit` with `default: false` so a job does not inherit keywords from the `default` block:

~~~yaml
release:
  stage: deploy
  inherit:
    default: false
  image: registry.example.com/release-tools:2.1
  script:
    - ./release.sh
~~~

The `release` job does not inherit `image`, `before_script`, or `retry` from `default`. It uses the image specified on the job itself. If a keyword such as `retry` or `before_script` is needed, the author must declare it inside the job.

When `inherit` sets `default: false`, the job does not receive default keywords. This setting does not erase the job's own configuration and does not automatically disable global YAML variables; variable inheritance is controlled separately by `inherit:variables`.

### Inheriting Only Specific Keywords

You can pass a list of keyword names to `inherit:default` so the job receives only what it needs:

~~~yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Install application dependencies"
  retry: 1
  interruptible: true

smoke_test:
  stage: test
  inherit:
    default:
      - image
      - retry
  script:
    - echo "Run smoke tests"
~~~

The `smoke_test` job receives `image` and `retry`, and does not receive `before_script` or `interruptible` from `default`. This is useful when part of the shared configuration applies broadly while other settings only fit a subset of jobs.

The list must use valid `default` keyword names. Adding an invalid or misspelled name may cause CI Lint to reject the configuration.

## Controlling Inheritance of Global Variables

Top-level `variables` declares global YAML variables. By default, jobs inherit these variables. `inherit:variables` lets you restrict which variables are passed to a job.

### Inheriting All Variables

When `inherit:variables` is omitted, a job inherits global variables by default. You can write `true` explicitly:

~~~yaml
variables:
  APP_ENV: "test"
  LOG_LEVEL: "info"
  DEPLOY_REGION: "ap-southeast-1"

unit_test:
  stage: test
  inherit:
    variables: true
  script:
    - echo "Environment: $APP_ENV"
    - echo "Log level: $LOG_LEVEL"
~~~

The `unit_test` job can use `APP_ENV`, `LOG_LEVEL`, and `DEPLOY_REGION` declared at the top level, even though the example only prints the first two.

### Disabling Global Variable Inheritance

Set `inherit` with `variables: false` so the job does not receive variables declared in the global `variables` section:

~~~yaml
variables:
  DEPLOY_REGION: "ap-southeast-1"
  LOG_LEVEL: "info"

publish:
  stage: deploy
  inherit:
    variables: false
  variables:
    RELEASE_CHANNEL: "stable"
  script:
    - echo "Channel: $RELEASE_CHANNEL"
    - ./publish.sh
~~~

The `publish` job does not inherit `DEPLOY_REGION` or `LOG_LEVEL` from top-level `variables`. The `RELEASE_CHANNEL` variable declared inside the job itself is still available. This is an important point: disabling global variable inheritance does not prevent a job from having its own variables.

When `inherit` sets `variables: false`, the job can still receive variables supplied by GitLab from other sources. Predefined variables and variables configured in project, group, or instance settings follow their own mechanisms. This setting controls inheritance of variables declared in the configuration file's global `variables` block.

### Inheriting Only Specific Variables

If a job needs only a few global variables, specify a list of variable names:

~~~yaml
variables:
  APP_ENV: "production"
  DEPLOY_REGION: "ap-southeast-1"
  LOG_LEVEL: "info"
  LEGACY_MODE: "false"

deploy_app:
  stage: deploy
  inherit:
    variables:
      - APP_ENV
      - DEPLOY_REGION
  script:
    - echo "Deploy $APP_ENV to $DEPLOY_REGION"
    - ./deploy.sh
~~~

The `deploy_app` job receives `APP_ENV` and `DEPLOY_REGION`; it does not inherit `LOG_LEVEL` or `LEGACY_MODE` from global variables. This makes the configuration data a job actually relies on explicit.

## Combining Both Inheritance Controls

`inherit:default` and `inherit:variables` are independent. A job can inherit selected default keywords while disabling global variables, or inherit selected variables while inheriting no default keywords at all.

The following example describes a security scan job that uses the default image without needing global application variables:

~~~yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Prepare shared tools"
  retry: 1

variables:
  APP_ENV: "test"
  DATABASE_URL: "postgres://test-db/app"
  LOG_LEVEL: "info"

security_scan:
  stage: test
  inherit:
    default:
      - image
      - retry
    variables: false
  script:
    - echo "Run security scan"
~~~

The `security_scan` job inherits `image` and `retry`, without `before_script`. It also does not receive `APP_ENV`, `DATABASE_URL`, or `LOG_LEVEL` from global variables. Because `image` is inherited, the Runner still needs an executor that supports that image.

Another example is a release job requiring a custom image and no default settings, yet needing the deployment region from global variables:

~~~yaml
variables:
  DEPLOY_REGION: "ap-southeast-1"
  APP_ENV: "production"
  LOG_LEVEL: "info"

publish:
  stage: deploy
  inherit:
    default: false
    variables:
      - DEPLOY_REGION
  image: registry.example.com/release-tools:2.1
  script:
    - echo "Publish to $DEPLOY_REGION"
    - ./publish.sh
~~~

The `publish` job uses its own image, inherits nothing from `default`, yet still receives `DEPLOY_REGION`. It does not inherit `APP_ENV` or `LOG_LEVEL`. Both options sit in the same `inherit` block, each controlling a separate inheritance source.

## Job-Specific Configuration and Override Rules

Inheritance supplies shared settings, while jobs can still declare their own values. For keywords placed in `default`, GitLab applies this rule: a default keyword is copied to a job if the job has not defined that keyword itself. If the job already defines the same keyword, the job's configuration takes precedence; GitLab does not automatically deep-merge the two settings.

For example:

~~~yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Common setup"

build:
  stage: build
  image: node:22
  script:
    - npm run build

test:
  stage: test
  script:
    - npm test
~~~

The `build` job uses `node:22` declared on the job itself instead of `alpine:3.20` from `default`. The `test` job does not define `image`, so it receives the default image. Both jobs inherit `before_script` unless they declare their own.

For variables, a variable declared in a job's `variables` block overrides a global YAML variable of the same name within that job's scope:

~~~yaml
variables:
  LOG_LEVEL: "info"

debug_test:
  stage: test
  variables:
    LOG_LEVEL: "debug"
  script:
    - echo "Log level: $LOG_LEVEL"
~~~

The `debug_test` job uses `debug` for `LOG_LEVEL` in this job. Other jobs still receive the global value `info` unless they define their own override or a different inheritance policy.

When designing inheritance controls, clarify three questions: which default keywords the job needs, which global variables the job needs, and whether the job needs its own overriding values.

## How Does `inherit` Differ from `extends`?

`inherit` and `extends` both relate to configuration reuse, but they solve two different problems:

| Mechanism | Purpose | Configuration Source |
|---|---|---|
| `inherit:default` | Selects which default keywords a job receives | Top-level `default` block |
| `inherit:variables` | Selects which global YAML variables a job receives | Top-level `variables` block |
| `extends` | Inherits configuration from another job or hidden job | Referenced job, usually used as a template |

For example, `extends` fits when multiple jobs share a testing or deployment setup grouped into a hidden job. `inherit` fits when deciding whether a job should receive the global image, `before_script`, or global variables.

Both mechanisms can appear on the same job because they control different configuration sources. However, always inspect the configuration after GitLab processes inheritance to verify the final result. Never treat `inherit` as a replacement for `extends`, or assume that setting `inherit:default` to `false` removes settings pulled in via `extends`.

## Workflow for Designing an Inheritance Policy

When creating a pipeline or adding a new job, follow these steps:

1. **List shared settings.** Identify the image, `before_script`, cache, retry, and YAML variables needed by most jobs.
2. **Declare shared settings in the right scope.** Put supported keywords in `default`, and put global configuration variables in `variables`.
3. **Categorize jobs.** Group jobs by purpose such as linting, building, packaging, and deploying. Note which jobs need all shared settings and which need only a subset.
4. **Choose the `inherit` policy.** Use the default behavior or `true` when a job needs everything; `false` when it needs none; a list when it needs only specific keywords or variables.
5. **Declare job-level exceptions.** If a job needs a dedicated image or variable, set it explicitly on the job and check override rules.
6. **Validate configuration.** Run CI Lint to catch syntax or configuration errors, then inspect the generated pipeline and observe logs in an actual run.
7. **Review changes.** In merge requests, explain why a job opts out of inheritance or selects only specific values, especially for deployment jobs or jobs with sensitive access.

## Common Mistakes and Fixes

### Confusing `default` with `variables`

`default` holds GitLab-supported default configuration keywords. Global variables are declared in the separate `variables` block. `inherit:default` is not how you filter global variables; use `inherit:variables` for that.

### Disabling `default` While Still Expecting `before_script`

When `inherit` sets `default: false`, the job does not receive `before_script` from `default`. If the job still needs preparation commands, declare `before_script` directly in the job or include that keyword in the inheritance list.

### Disabling `variables` While Still Referencing Global YAML Variables

When `inherit` sets `variables: false`, global YAML variables are not inherited by the job. If the script still uses a variable like `DEPLOY_REGION`, declare it inside the job or allow inheriting that variable name.

### Assuming `false` Disables All Environment Variables

Setting `inherit` with `variables: false` only controls global YAML variables. GitLab predefined variables and variables supplied from project, group, or instance settings have their own sources and rules. When debugging a job, identify where a variable originates rather than looking only at the file's `variables` block.

### Incorrect Names in Inheritance Lists

The `inherit:default` list must contain valid default keyword names; the `inherit:variables` list must contain exact declared variable names. Check spelling and casing, then run CI Lint after fixing.

### Using `inherit` Instead of `extends`

If multiple jobs need to inherit a group of settings from a hidden job, `extends` is the right mechanism. `inherit` only controls two sources: `default` and global variables. When a job uses both, review each source separately to avoid missing configuration.

## Principles for Safe and Maintainable Usage

- Only put settings in `default` that are genuinely shared and meaningful across many jobs.
- Choose an inheritance list when a job only needs part of the configuration; this makes the job's dependencies explicit.
- Do not place secrets such as passwords or tokens in global YAML variables. Use CI/CD variables or a secrets manager with proper access controls and environment scoping.
- For deployment jobs, consider restricting inherited variables so the job receives only the data it needs.
- Set job-level exceptions explicitly and explain why in merge requests if an exception affects operational behavior.
- Combine CI Lint with real pipeline testing. An accepted configuration does not guarantee the image, Runner, script, or service permissions work as expected.

## Takeaways

- `default` provides default configuration keywords for jobs; top-level `variables` provides global YAML variables.
- `inherit:default` controls inheriting keywords from `default`; `inherit:variables` controls inheriting variables from top-level `variables`.
- For each inheritance type, `true` inherits everything, `false` disables inheritance, and a list selects specific items.
- Disabling default keyword inheritance does not disable variable inheritance; the two policies are controlled independently.
- Jobs can declare their own settings. For `default` keywords, the job's configuration wins if the job defines the same keyword.
- `inherit` differs from `extends`: one filters two global configuration sources, while the other inherits configuration from job templates.
- After changing inheritance policies, validate the configuration and test the actual pipeline.

## Self-Check Questions

1. Does setting `inherit` with `default: false` affect variables declared in the top-level `variables` block? Explain.
2. When should you use a list in `inherit:default` instead of `true`?
3. A job sets `inherit` with `variables: false` but declares `RELEASE_CHANNEL: stable` in its own `variables` section. Which variables can the job's script use?
4. If a job declares `image: node:22` while `default` declares `image: alpine:3.20`, which image is used and why?
5. How do `inherit` and `extends` differ regarding the source of inherited configuration?
