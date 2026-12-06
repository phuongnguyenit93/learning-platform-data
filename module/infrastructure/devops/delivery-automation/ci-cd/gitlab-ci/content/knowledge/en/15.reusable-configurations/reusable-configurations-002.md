# `extends` and Job Inheritance Rules

This lesson belongs to the **Reusable Configurations** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

When multiple jobs share the same image, runner tags, environment variables, or preparation steps, duplicating configuration makes `.gitlab-ci.yml` lengthy and hard to maintain. GitLab provides `extends` so a job can inherit configuration from another job, usually a hidden job acting as a template. To use `extends` accurately, you need to understand how GitLab merges maps, how it handles arrays, and which values take precedence when multiple templates are involved.

## 1. What is `extends` used for?

`extends` allows a job to inherit configuration from one or more other jobs. Templates are typically declared as hidden jobs: their names start with a dot (`.`). Hidden jobs do not run independently in a pipeline, but they can hold keywords that real jobs need.

For example, multiple jobs in a project share an Alpine image, runner tag, and preparation command:

```yaml
.base_job:
  image: alpine:3.20
  tags:
    - docker
  before_script:
    - apk add --no-cache curl

unit_tests:
  extends: .base_job
  stage: test
  script:
    - ./scripts/unit-tests.sh

integration_tests:
  extends: .base_job
  stage: test
  script:
    - ./scripts/integration-tests.sh
```

`unit_tests` and `integration_tests` inherit `image`, `tags`, and `before_script` from `.base_job`, then declare their own `stage` and `script`. If the image or runner tag needs to change, the team only needs to edit the shared template.

Starting a name with a dot is the convention for creating a hidden job. A job whose name does not start with a dot can still be used as an `extends` source, but if it has executable configuration and is declared as a regular job, it may also appear in the pipeline as a separate job. Therefore, shared templates are usually prefixed with a dot to avoid unintended execution.

## 2. Configuration merging rules during inheritance

GitLab applies a *reverse deep merge* mechanism when merging configuration from `extends`. This can be understood through the following core rules:

1. The template's configuration serves as the base.
2. If the child job declares the same key, the child job's value takes precedence.
3. With multiple templates, a template listed later has higher precedence than one listed earlier when two templates declare the same key.
4. Maps/hashes are merged recursively by key.
5. Arrays are not concatenated; an array in a higher-precedence configuration replaces the entire array from a lower-precedence configuration.

Example:

```yaml
.node_base:
  image: node:22-alpine
  variables:
    LOG_LEVEL: info
    RETRIES: "2"
  before_script:
    - npm ci
  script:
    - npm run build

unit_tests:
  extends: .node_base
  variables:
    LOG_LEVEL: debug
  script:
    - npm test
```

The inheritance result for `unit_tests` can be read as follows:

| Key | Final value | Reason |
| --- | --- | --- |
| `image` | `node:22-alpine` | Only present in the template |
| `variables.LOG_LEVEL` | `debug` | Child job overrides the key with the same name |
| `variables.RETRIES` | `"2"` | The `variables` map is merged; non-overridden keys are preserved |
| `before_script` | `npm ci` | Child job does not declare this key |
| `script` | `npm test` | Child job's array replaces the entire array in the template |

The most common point of confusion is that `variables` and `script` are handled differently. `variables` is a map, so different keys can coexist after merging. `script` is an array, so a child job declaring its own `script` replaces the entire inherited command list rather than appending to `npm run build` from the template.

## 3. Inheriting from multiple templates

`extends` can accept a single template name or a list of names. When there are multiple templates, the order in the list matters: configuration from a template on the right takes precedence over a template on the left; the child job's configuration has the highest precedence.

```yaml
.base:
  image: alpine:3.20
  tags:
    - docker
  variables:
    REGION: ap-southeast-1
    RETRIES: "2"

.security:
  tags:
    - secure-runner
  variables:
    SECURITY_SCAN: "true"

package_app:
  extends:
    - .base
    - .security
  stage: package
  variables:
    RETRIES: "3"
  script:
    - ./scripts/package.sh
```

Result for `package_app`:

- `image` is `alpine:3.20`, inherited from `.base`.
- `tags` is `[secure-runner]`, because `.security` comes after `.base` and replaces the `tags` array.
- `variables` contains `REGION`, `SECURITY_SCAN`, and `RETRIES`.
- `RETRIES` has the value `"3"`, because the child job overrides the value from the template.
- `script` contains only `./scripts/package.sh`.

When ordering the template list, place base templates first and specialized templates afterward. This clearly expresses precedence. If two templates both set `image`, `tags`, `rules`, or `script`, determine which template should win rather than relying on arbitrary ordering.

## 4. Arrays are replaced, not concatenated

Common list-based keywords include `script`, `before_script`, `after_script`, `tags`, `rules`, `services`, and several other settings. When a child job or higher-precedence template redeclares an array, GitLab replaces the entire inherited list.

```yaml
.common_checks:
  before_script:
    - echo "Prepare environment"
    - ./scripts/check-tools.sh

lint:
  extends: .common_checks
  before_script:
    - echo "Run lint"
  script:
    - ./scripts/lint.sh
```

In `lint`, the final `before_script` contains only `echo "Run lint"`. The two commands in `.common_checks.before_script` are not automatically appended. If the job still needs the tool check, redeclare the complete list:

```yaml
lint:
  extends: .common_checks
  before_script:
    - echo "Prepare environment"
    - ./scripts/check-tools.sh
    - echo "Run lint"
  script:
    - ./scripts/lint.sh
```

This is especially important for `rules`. If a template has rules to restrict pipelines but the child job declares its own `rules`, the new array replaces all old rules. A protective rule or pipeline exclusion condition can be lost if not included in the new list. After replacing an array, review the final configuration and verify which pipeline cases should be allowed or excluded.

## 5. Maps are merged by key

Unlike arrays, maps can accept additional keys from both templates and child jobs. For example, with `variables`:

```yaml
.test_defaults:
  variables:
    NODE_ENV: test
    LOG_LEVEL: info
    RETRIES: "2"

api_tests:
  extends: .test_defaults
  variables:
    LOG_LEVEL: debug
    API_BASE_PATH: /v1
  script:
    - ./scripts/api-tests.sh
```

The `api_tests` job receives these variables:

| Variable | Final value |
| --- | --- |
| `NODE_ENV` | `test` |
| `LOG_LEVEL` | `debug` |
| `RETRIES` | `"2"` |
| `API_BASE_PATH` | `/v1` |

`variables` is merged by key name. New keys in the child job are added, duplicate keys are overridden by the child job, and keys present only in the template are preserved.

The map rule also applies to other map-shaped structures in CI/CD configuration. However, do not assume every keyword merges identically: identify whether a keyword's data type is a map or an array and verify the final configuration using CI Lint or a test pipeline.

## 6. Using `null` to remove inherited configuration

In some cases, a job does not just want to override a value—it wants to remove an entire section of inherited configuration. You can set the corresponding key to `null` in the extending configuration to exclude that setting from the merge result.

```yaml
.with_defaults:
  variables:
    LOG_LEVEL: info
    RETRIES: "2"
  before_script:
    - ./scripts/prepare.sh

minimal_job:
  extends: .with_defaults
  variables: null
  before_script: null
  script:
    - ./scripts/minimal-check.sh
```

In the example, `minimal_job` removes the entire `variables` map and `before_script` list inherited from `.with_defaults`. Only use `null` when you truly want to remove that key; if you only want to change one variable, declare a `variables` map with the key to override so the remaining keys are kept.

`null` is not an empty string. Do not confuse `variables: null` with `variables: {}` or `variables: ""`; these values have different data types and configuration meanings. After using `null`, inspect the merged configuration to ensure you did not accidentally drop a required preparation step or policy.

## 7. `extends` with hidden jobs and templates from included files

Templates can live in the same `.gitlab-ci.yml` or in a configuration file brought in via `include`. This helps teams maintain a shared set of rules across multiple projects, such as templates for testing, container builds, or deployments.

Example file structure:

```yaml
# .gitlab-ci.yml
include:
  - local: '/ci/templates/node-jobs.yml'

unit_tests:
  extends: .node_test_template
  script:
    - npm run test:unit
```

```yaml
# ci/templates/node-jobs.yml
.node_test_template:
  image: node:22-alpine
  stage: test
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm test
```

GitLab merges included configurations before processing jobs. `unit_tests` can inherit `.node_test_template` if the template name is referenced accurately and the included file loads successfully. `unit_tests`'s own `script` replaces the template's `script`, while `image`, `stage`, `before_script`, and `cache` are inherited unless overridden.

When reusing templates across multiple projects, manage the included source version, file access permissions, and backward-compatible changes. A change in a shared template can affect many pipelines; review and test changes before rolling them out widely.

## 8. Distinguishing `extends`, `default`, and `inherit`

All three mechanisms relate to shared configuration, but they have different purposes and rules:

| Mechanism | Purpose | How it applies |
| --- | --- | --- |
| `extends` | Inherit configuration from one or more jobs/templates | Merges configuration via reverse deep merge; maps merge, arrays replace |
| `default` | Provide default values for job-level keywords | A keyword defined explicitly on a job replaces the corresponding default; keyword contents are not deep-merged |
| `inherit` | Control whether a job receives top-level `default` and global variables | Can restrict keywords from `default` or disable inheriting top-level variables |

Example of `default`:

```yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Common setup"

unit_tests:
  before_script:
    - echo "Test-specific setup"
  script:
    - ./scripts/test.sh
```

In this case, `unit_tests.before_script` replaces `default.before_script`; the two lists are not concatenated. `default` only supplies default keywords when a job does not define them.

Example of controlling inheritance:

```yaml
default:
  image: alpine:3.20
  retry: 1

variables:
  GLOBAL_MODE: ci

isolated_job:
  inherit:
    default: false
    variables: false
  script:
    - echo "Job declares its own environment"
```

`isolated_job` does not receive keywords from `default` and does not receive top-level variables under the `inherit` configuration above. `inherit` controls those high-level inheritance sources; it is not a replacement for `extends` and does not change merge rules between templates and child jobs.

## 9. Depth limits and how to organize templates

GitLab allows multi-level `extends` chains, up to 11 levels of inheritance. However, GitLab documentation recommends keeping structures simple, typically no more than three levels, so readers can easily trace the final configuration.

A maintainable structure typically consists of:

1. Base template: image, tags, and safe default variables.
2. Task-type template: Node test, container build, staging deploy, or production deploy.
3. Concrete job: the job's specific stage, rules, script, and artifacts.

Avoid creating multiple overlapping templates that all modify `rules`, `tags`, `variables`, or `script`. If multiple parents are necessary, clearly document each parent's purpose and precedence order. Name templates to reflect their roles, such as `.node_base`, `.container_build`, or `.deploy_protected`, so readers understand why a job inherits that configuration.

## 10. Comprehensive example: build and deploy templates

The following example illustrates a base template, build template, deploy template, and concrete jobs. Arrays in child jobs are declared intentionally so required preparation commands are not accidentally dropped.

```yaml
stages:
  - test
  - build
  - deploy

.node_base:
  image: node:22-alpine
  before_script:
    - npm ci --cache .npm --prefer-offline
  variables:
    NODE_ENV: ci

.node_test:
  extends: .node_base
  stage: test
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

.node_build:
  extends: .node_base
  stage: build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

.protected_deploy:
  image: alpine:3.20
  stage: deploy
  tags:
    - protected-deploy
  before_script:
    - apk add --no-cache curl

unit_tests:
  extends: .node_test
  script:
    - npm test

build_app:
  extends: .node_build
  script:
    - npm run build

deploy_staging:
  extends: .protected_deploy
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/deploy.sh staging
```

In this configuration:

- `unit_tests` receives image, `before_script`, variable `NODE_ENV`, stage, and cache from `.node_test`/`.node_base`; the job only adds the test `script`.
- `build_app` receives image, `before_script`, variables, and artifacts from `.node_build`/`.node_base`; its own `script` performs the build.
- `deploy_staging` receives image, stage, tag, and `before_script` from `.protected_deploy`; the job adds environment, rules, and the deployment command.
- Each job's `script` is its own array, so no default script set in a parent template runs when the job declares its own script.

This example only illustrates inheritance mechanics. In a real project, ensure runners have the `protected-deploy` tag, deploy permissions are properly restricted, secrets are supplied via secure mechanisms, and stages/rules match the release workflow.

## 11. Verifying inherited configurations

When a job runs the wrong command, uses the wrong runner, or is unexpectedly skipped, inspect the final configuration after GitLab has processed `extends`, `include`, `default`, and `inherit`.

Useful verification steps:

1. Open CI Lint in GitLab and check `.gitlab-ci.yml` syntax.
2. View the merged YAML or processed pipeline configuration to verify final job values.
3. Check that `image`, `tags`, `variables`, `before_script`, `script`, `rules`, `needs`, and `artifacts` match expectations.
4. With multiple parents, swap template order in a small test to confirm the rightmost parent wins on conflicting keys.
5. For arrays, inspect the entire list after merging; do not assume elements from an older template remain.
6. Run a test pipeline on a safe branch before modifying templates used by multiple projects.

If a job does not appear, check `rules` and `workflow: rules` after inheritance. If a job runs without preparation steps, check whether `before_script` was replaced by the child job's array. If no runner picks up the job, check the final `tags` because a parent or child job may have replaced the tag array.

## 12. Self-check scenarios

**Scenario 1:** A template declares `before_script` with two commands. A child job declares `before_script` with one command. How many `before_script` commands exist in the final configuration?

**Answer:** Only the child job's single command, because the array in the child job replaces the entire inherited array. To keep old commands, redeclare them in the new list.

**Scenario 2:** `.base` declares `variables: { REGION: ap-southeast-1, RETRIES: "2" }`. The child job only declares `variables: { RETRIES: "3" }`. Which variables does the child job receive?

**Answer:** The job receives both `REGION=ap-southeast-1` and `RETRIES=3`, because maps are merged by key and the child job's value for a matching key takes precedence.

**Scenario 3:** A job declares `extends: [.base, .security]`. Both templates declare `tags`. Which template determines the final `tags` array?

**Answer:** `.security`, because it appears after `.base` in the list and has higher precedence when declaring the same key. If the child job also declares `tags`, the child job's array wins.

**Scenario 4:** A job wants to drop all `variables` inherited from a template. What configuration can be used?

**Answer:** Declare `variables: null` in the child job to exclude the inherited `variables` map. If you only want to change one variable, use a map and override that key instead of removing everything.

**Scenario 5:** Both `default.before_script` and an `extends` template provide `before_script`. How should these two mechanisms be understood?

**Answer:** `default` provides default values when a job does not declare the corresponding keyword; `extends` merges configuration from a template using reverse deep merge rules. Neither automatically concatenates `before_script` arrays; always inspect the job's final configuration.

## Conclusion

`extends` enables reusing job configuration by inheriting from one or more templates. GitLab merges maps by key, replaces arrays according to precedence order, and lets child job settings override templates; with multiple parents, the rightmost parent beats earlier parents on conflicting keys. Hidden jobs are the standard way to define templates that do not run independently. Distinguishing `extends` from `default` and `inherit`, keeping inheritance chains short, and checking merged YAML make pipelines consistent, readable, and less error-prone.
