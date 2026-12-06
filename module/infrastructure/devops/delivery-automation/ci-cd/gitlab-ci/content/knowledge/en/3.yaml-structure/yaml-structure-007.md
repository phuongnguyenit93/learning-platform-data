# Hidden Jobs as Reusable Configuration Templates

When multiple jobs in a pipeline share the same image, runner tags, environment variables, or preparation steps, copying the same YAML block into each job makes the configuration hard to maintain. GitLab CI/CD supports **hidden jobs** to define reusable configuration templates. Real jobs can inherit that template using the `extends` keyword, then add or override their own settings.

This lesson belongs to the **YAML Structure** chapter of the **Practical GitLab CI/CD Pipeline Design with `.gitlab-ci.yml`** module. Learners will recognize hidden jobs, create templates, use `extends`, understand configuration merge rules, and choose appropriate reuse mechanisms when a pipeline has many build, test, and packaging jobs.

## 1. What Is a Hidden Job?

In GitLab CI/CD, a job whose name starts with a dot (`.`) is called a hidden job. A hidden job is not added to the pipeline as a standalone executable job. It is commonly used to hold shared configuration for other jobs to inherit.

For example:

```yaml
.test_template:
  image: alpine:3.20
  before_script:
    - echo "Prepare test environment"
  script:
    - echo "Run tests"

unit_tests:
  extends: .test_template

integration_tests:
  extends: .test_template
  script:
    - echo "Run integration tests"
```

In this example:

- `.test_template` is a hidden job because its name begins with a dot.
- `unit_tests` and `integration_tests` are normal jobs added to the pipeline by GitLab if configuration conditions allow.
- Both jobs inherit `image` and `before_script` from the template.
- `unit_tests` also inherits `script`; `integration_tests` overrides `script` with its own command.

A hidden job can contain many job configuration keywords such as `image`, `stage`, `tags`, `variables`, `before_script`, `script`, `artifacts`, `cache`, and `rules`. These values only become active job configuration when inherited or referenced through a supported configuration mechanism.

Distinguish a hidden job from a job skipped by `rules`. A hidden job is a configuration template and is never scheduled for execution. A normal job excluded from a pipeline by `rules` is a conditional job; it may still be included in a pipeline on another branch or event.

## 2. Creating a Shared Template with `extends`

The `extends` keyword lets a job inherit configuration from another job, including a hidden job. The common pattern is to place shared properties inside a hidden job and declare `extends` on the jobs that use it.

Suppose a Node.js project has two jobs: linting and running unit tests. Both use the same image, dependency installation steps, and cache. You can declare a template:

```yaml
stages:
  - verify

.node_template:
  image: node:22-alpine
  stage: verify
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline

lint:
  extends: .node_template
  script:
    - npm run lint

unit_tests:
  extends: .node_template
  script:
    - npm test
```

When GitLab creates the pipeline, the effective configuration of `lint` and `unit_tests` is formed by inheriting from `.node_template`:

| Property | `lint` | `unit_tests` |
|---|---|---|
| `image` | `node:22-alpine` inherited | `node:22-alpine` inherited |
| `stage` | `verify` inherited | `verify` inherited |
| `cache` | Inherits `.npm/` cache | Inherits `.npm/` cache |
| `before_script` | Runs `npm ci` | Runs `npm ci` |
| `script` | `npm run lint` declared by job | `npm test` declared by job |

As a result, when upgrading the Node.js version or changing how dependencies are installed, the team only needs to update the template. Inheriting jobs receive the change without editing duplicate blocks everywhere.

A template is not required to contain `script`. In many projects, hidden jobs only hold image, tags, variables, cache, or setup steps; each real job defines its own script. This organization clearly separates shared setup from job-specific work.

## 3. How Does GitLab Merge Inherited Configuration?

When a job uses `extends`, GitLab merges the template configuration with the child job's configuration. There are two important rules:

1. For map structures such as `variables`, keys can be deep-merged. Values declared by the child job override keys of the same name from the template; other keys from the template are preserved.
2. For array values such as `script`, `before_script`, `after_script`, `tags`, `rules`, and `services`, the child job's array replaces the inherited array. GitLab does not automatically concatenate the two arrays.

### Example of Merging the `variables` Map

```yaml
.base_template:
  variables:
    APP_ENV: test
    LOG_LEVEL: info
    REGION: ap-southeast-1

api_tests:
  extends: .base_template
  variables:
    LOG_LEVEL: debug
    TEST_SUITE: api
  script:
    - ./ci/run-api-tests.sh
```

The effective `variables` configuration of `api_tests` is:

| Key | Effective Value | Source |
|---|---|---|
| `APP_ENV` | `test` | Inherited from template |
| `LOG_LEVEL` | `debug` | Overridden by child job |
| `REGION` | `ap-southeast-1` | Inherited from template |
| `TEST_SUITE` | `api` | Added by child job |

### Example of an Array Being Replaced

```yaml
.base_template:
  before_script:
    - echo "Shared preparation step"
    - ./ci/check-environment.sh

frontend_tests:
  extends: .base_template
  before_script:
    - echo "Frontend-specific preparation"
  script:
    - npm test
```

In this case, `frontend_tests` only runs the `before_script` line it declared itself. The two `before_script` lines from the template are not automatically appended. If you want to keep the shared steps and add specific steps, declare all required steps in the child job or structure an appropriate template.

This is a common reason a team adds `before_script` to a child job and unexpectedly loses registry login or tool setup commands from the template. Whenever overriding an array, check whether inherited steps need to be copied over.

## 4. Organizing Multiple Templates and Multi-Level Inheritance

A pipeline can have multiple templates serving different purposes. For example, one template defines the container environment while another contains testing variables. A job can inherit from multiple parents:

```yaml
.container_template:
  image: alpine:3.20
  before_script:
    - echo "Prepare container tools"

.test_variables:
  variables:
    APP_ENV: test
    RETRY_COUNT: "2"

container_tests:
  extends:
    - .container_template
    - .test_variables
  script:
    - ./ci/run-container-tests.sh
```

The `container_tests` job inherits non-conflicting keys from both templates. When multiple parents define the same key, the order in the `extends` list affects which value is chosen; the child job's configuration has higher precedence than any parent. To avoid unpredictable results, limit the number of parents and avoid defining the same key in multiple places without a clear reason.

GitLab allows multi-level inheritance, but you should avoid building overly deep template chains. Long inheritance chains make it difficult for readers to trace the final configuration and determine where a value came from. Prefer descriptive template names and keep the structure short and direct.

Examples of naming conventions that help readers recognize intent:

- `.base_job`: minimal shared properties.
- `.node_job`: image and preparation steps for Node.js projects.
- `.docker_job`: configuration for jobs requiring Docker tools.
- `.test_job`: settings dedicated to testing.
- `.deploy_job`: shared settings for deployment jobs, requiring careful permission control.

Do not cram everything into a single template. An overly broad template can cause jobs to inherit variables, tags, rules, or access permissions unsuitable for their tasks.

## 5. Hidden Jobs vs. Other Configuration Reuse Mechanisms

Hidden jobs with `extends` are one way to reuse configuration, alongside `default` and YAML anchors. Each mechanism fits a different need.

| Mechanism | Purpose | Usage |
|---|---|---|
| Hidden job and `extends` | Create named templates that jobs can inherit and override | Define `.template`, then use `extends: .template` |
| `default` | Set default values for jobs in the configuration | Declare keys under `default:` |
| YAML anchor and alias | Reuse a YAML fragment within the same YAML document | Define `&anchor`, reuse via `*alias` or `<<: *anchor` |

Example with `default`:

```yaml
default:
  interruptible: true
  retry: 1

unit_tests:
  script:
    - ./ci/test.sh

build:
  script:
    - ./ci/build.sh
```

Jobs receive the default values if they do not declare their own values for those keys. `default` is not a hidden job and cannot be referenced via `extends`.

Example with a YAML anchor:

```yaml
.common_job: &common_job
  image: alpine:3.20
  before_script:
    - echo "Shared preparation"

api_tests:
  <<: *common_job
  script:
    - ./ci/run-api-tests.sh

integration_tests:
  <<: *common_job
  script:
    - ./ci/run-integration-tests.sh
```

Anchors and aliases are a YAML feature. They are useful when reusing a structural snippet within the same document. Hidden jobs with `extends` express the intent to inherit a job configuration set more clearly and let GitLab merge settings according to `extends` rules. For files combined via `include`, remember that YAML anchors are scoped per file; job templates and `extends` are usually a better fit when sharing configuration across included files.

Choose the mechanism based on intent:

- Use `default` for universal job defaults.
- Use hidden jobs and `extends` for a group of jobs sharing a role or workflow.
- Use YAML anchors to avoid repeating a small YAML snippet within the same file.

## 6. Reusing `rules` and `tags` Intentionally

Hidden jobs can contain `rules` and `tags`, which directly determine whether a job appears and which runner can pick it up. When inheriting them, understand that child jobs receive those conditions unless overridden.

Example template for merge request verification jobs:

```yaml
.mr_verify_template:
  stage: verify
  image: alpine:3.20
  tags:
    - linux
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run merge request checks"

lint_mr:
  extends: .mr_verify_template
  script:
    - ./ci/lint.sh

unit_tests_mr:
  extends: .mr_verify_template
  script:
    - ./ci/test.sh
```

Both child jobs inherit stage, image, runner tags, and rules. They only appear when the pipeline is triggered by a merge request event and require a matching runner with the `linux` tag. If one job also needs to run on the default branch, the team must adjust the rule for that job. If a job uses different tags, overriding `tags` replaces the entire inherited tag array.

In particular, avoid placing overly restrictive rules in a shared template if child jobs have different schedules. A general template containing a merge-request-only rule can accidentally exclude build or deploy jobs from push pipelines. Split templates by purpose, such as `.mr_verify_template` and `.branch_build_template`, so conditions stay clear.

## 7. Practice: Refactoring Duplicate Configuration into a Hidden Job

Suppose a pipeline initially has two jobs duplicating configuration:

```yaml
stages:
  - verify

lint:
  image: node:22-alpine
  stage: verify
  before_script:
    - npm ci
  script:
    - npm run lint

unit_tests:
  image: node:22-alpine
  stage: verify
  before_script:
    - npm ci
  script:
    - npm test
```

Both jobs share the same image, stage, and dependency installation step. Refactor them into a hidden job:

```yaml
stages:
  - verify

.node_verify_template:
  image: node:22-alpine
  stage: verify
  before_script:
    - npm ci

lint:
  extends: .node_verify_template
  script:
    - npm run lint

unit_tests:
  extends: .node_verify_template
  script:
    - npm test
```

Follow these steps:

1. Create the hidden job `.node_verify_template` and move shared keys into it.
2. Add `extends: .node_verify_template` to each executable job.
3. Keep each job's dedicated `script`.
4. Inspect the merged configuration: each job still has the right image, stage, before_script, and script.
5. Run the pipeline on a test branch and verify both `lint` and `unit_tests` execute.
6. Try overriding `before_script` in one job and observe that the template's array is replaced; then restore the intended configuration.

You can validate the configuration in the GitLab UI using CI/CD configuration validation or CI Lint depending on version and permissions. Even after validation passes, run an actual pipeline to confirm the runner has the right environment and commands execute successfully. Syntax validation does not prove project scripts or dependencies work.

## 8. Common Mistakes When Using Hidden Jobs

- **Forgetting the leading dot in the template name.** Declaring `test_template` instead of `.test_template` causes GitLab to treat it as a regular job. It may be added to the pipeline and request a runner.
- **Forgetting `extends` on the child job.** Hidden jobs do not automatically apply their configuration to other jobs. Child jobs must reference the template or use another reuse mechanism.
- **Assuming arrays get concatenated.** When a child job defines `script`, `before_script`, `tags`, or `rules`, the new array replaces the inherited array.
- **Template contains mismatched rules.** All inheriting jobs may accidentally be restricted to the same pipeline type or branch.
- **Excessively deep inheritance chains.** Final configuration becomes hard to trace, especially when multiple parents define the same key.
- **Using an overly broad template.** A test job might inadvertently inherit tags or variables meant only for deployment jobs.
- **Confusing hidden jobs with `default`.** A hidden job is a template referenced via `extends`; `default` supplies job defaults through its own mechanism.

When a job behaves unexpectedly, check in order: the inherited template, its parents (if any), overrides in the child job, and the final merged result. Pay special attention to `rules`, `tags`, `variables`, and script arrays.

## 9. Principles for Designing Maintainable Templates

A good template reduces configuration duplication and clarifies pipeline intent. To keep templates easy to understand:

- Name templates by purpose, such as `.python_test_template` or `.container_build_template`.
- Only put properties in a template that are genuinely shared among inheriting jobs.
- Keep each template focused on one role; avoid mixing build, test, and deploy settings if they have different permissions or conditions.
- Limit inheritance depth and multiple parents; prefer short, traceable structures.
- Document clearly when a child job intentionally overrides an array so setup steps are not dropped by accident.
- Review `rules`, `tags`, variables, and secrets per job type; never pass production deployment permissions to every job just because they share a template.
- Validate configurations with CI Lint and test-run the pipeline after refactoring.

Hidden jobs are a configuration organization tool, not a security boundary. If a template contains sensitive variables, privileged runner tags, or production access commands, every inheriting job may receive those settings accordingly. Design template permissions and scope with care.

## 10. Conclusion

A hidden job is a configuration template whose name starts with a dot and never runs standalone in a pipeline. Executable jobs use `extends` to inherit settings from hidden jobs, reusing images, stages, tags, variables, cache, and preparation steps. GitLab deep-merges maps such as `variables`, while child arrays such as `script`, `before_script`, `tags`, and `rules` replace inherited arrays.

When organizing pipelines, build templates around roles, keep inheritance hierarchies shallow, and carefully check overridden keys. Well-structured reuse keeps pipelines consistent, easy to update, and scalable as the number of jobs grows.
