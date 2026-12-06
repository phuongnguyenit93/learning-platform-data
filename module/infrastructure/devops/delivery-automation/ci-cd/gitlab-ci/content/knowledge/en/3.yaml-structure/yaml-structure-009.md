# Merged Configuration and Tracing the Source of a Setting

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. As pipelines grow, configurations are often split across multiple `include` files, use job templates with `extends`, declare shared values via `default`, and define variables across multiple scopes. Consequently, what you see in a single YAML file may not show the complete configuration GitLab uses to create a job.

This lesson explains how GitLab merges CI/CD configurations and how to trace an effective setting back to its source. After this lesson, learners will be able to:

- Distinguish the root configuration file, included files, and a job's effective configuration.
- Explain how `include`, `default`, `extends`, YAML anchors, and `!reference` reuse configuration.
- Identify when values are overridden, inherited, or replaced during merging.
- Use the full configuration view and CI Lint to inspect the merged configuration.
- Trace a setting from the final job back to the file, template, or variable scope that provided it.
- Recognize configuration sources that cannot be inferred solely from merged YAML, especially CI/CD variables declared in the GitLab UI.

## 1. Why Inspect the Merged Configuration?

A small repository might use a single `.gitlab-ci.yml` file with a few jobs. As the number of applications, environments, and teams grows, duplicating configuration makes the file long and hard to maintain. Teams often split shared sections into separate files, for example:

```text
repository/
├── .gitlab-ci.yml
└── ci/
    ├── defaults.yml
    ├── node-jobs.yml
    ├── security.yml
    └── deploy.yml
```

The root `.gitlab-ci.yml` file can include files inside `ci/`. A job may also inherit configuration from a hidden template job, while default values may be declared at the pipeline level. Therefore, a setting such as `image`, `before_script`, `tags`, `variables`, or `rules` can originate from multiple places.

**Merged configuration** (or full configuration) is the combined view GitLab builds from the root file and all configurations loaded into the pipeline. It helps operators answer: for this pipeline, what declarations does GitLab see after combining all files? When investigating a job, check the job's effective configuration and trace back the layers that contributed values.

Do not confuse three concepts:

| Concept | Meaning |
| --- | --- |
| Source file | YAML files authored by the team and stored in the repository or referenced externally. |
| Merged configuration | Combined configuration after GitLab processes included files and configuration reuse mechanisms. |
| Runtime values | Values a job actually receives when the pipeline runs, which may also depend on GitLab UI variables, predefined variables, pipeline metadata, and environment settings. |

Merged YAML is very useful for investigating YAML-declared configuration, though it is not a snapshot of all runtime values. For example, a token stored in Settings → CI/CD → Variables does not appear as a plaintext value in the merged YAML file.

## 2. How Does GitLab Merge `include` Files?

`include` loads configuration from other files. Common sources include:

- `local`: another file in the same repository.
- `project`: a file from another GitLab repository, optionally specifying a branch or tag with `ref`.
- `remote`: a configuration file fetched from an external URL.
- `template`: a CI/CD template provided by GitLab.
- `component`: a CI/CD component referenced by address and version.

Example root file:

```yaml
include:
  - local: '/ci/defaults.yml'
  - local: '/ci/node-jobs.yml'
  - project: 'platform/ci-library'
    ref: 'v2.4.0'
    file: '/templates/security.yml'

stages:
  - verify
  - test
  - package
```

GitLab fetches the referenced configurations and merges them in the order declared. If the same key is declared across multiple included files, declarations in files merged later can override earlier ones. Configuration in the root `.gitlab-ci.yml` file takes precedence over included files when defining the same key or job. Therefore, when investigating a job with duplicate definitions, inspect both included files and the root file.

For example, `/ci/node-jobs.yml` contains a job:

```yaml
unit_test:
  stage: test
  image: node:20-alpine
  script:
    - npm test
```

If the root file redefines the same job:

```yaml
unit_test:
  image: node:22-alpine
  variables:
    TEST_MODE: 'strict'
```

Both definitions are merged according to GitLab configuration rules: `unit_test` in the root file adds or overrides the corresponding keys of the same-named job. The job retains `stage: test` and `script: npm test` from the included file; `image` becomes `node:22-alpine`, and the job gains the `TEST_MODE` variable. This is why reading only the included file can lead an investigator to the wrong conclusion about which image is used.

`include:rules` can cause a file to be loaded only in certain pipeline types. For example, a security scan configuration might be included only when the pipeline runs on the default branch. When comparing two pipelines, verify the pipeline trigger source and include conditions before concluding that both pipelines used the same configuration set.

For includes from another project or external URL, pin a stable tag or commit `ref` when reproducibility is required. Pointing to a moving branch means pipelines created at different times may receive different included contents even though the root file in the repository did not change.

## 3. Inheritance with `default` and `extends`

`default` declares default values that can apply to jobs, such as `image`, `before_script`, `retry`, `interruptible`, or `tags`. GitLab copies a key from `default` into a job when that job has not declared the corresponding key. Default values are not automatically appended to values already present on the job.

For example:

```yaml
stages:
  - verify
  - test

default:
  image: alpine:3.20
  before_script:
    - echo 'Common environment setup'

check_yaml:
  stage: verify
  script:
    - yamllint .gitlab-ci.yml

unit_test:
  stage: test
  image: node:22-alpine
  before_script:
    - npm ci
  script:
    - npm test
```

In this example, `check_yaml` receives `image: alpine:3.20` and the default `before_script`. `unit_test` defines its own image and `before_script`, so it uses those values; the job's command list is not concatenated with the list in `default`. You can use `inherit:default` to control whether a job receives default values.

`extends` lets a job inherit configuration from another job, usually a hidden job whose name begins with a dot. This works well when multiple jobs share an image, cache, tags, or preparation steps.

```yaml
stages:
  - test
  - package

.node_template:
  image: node:22-alpine
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

unit_test:
  extends: .node_template
  stage: test
  script:
    - npm test

build:
  extends: .node_template
  stage: package
  script:
    - npm run build
```

Both `unit_test` and `build` inherit settings from `.node_template`, then add their own fields. `extends` uses reverse deep merge: settings on the child job override matching keys from the parent job; nested maps can be merged by key. Array values such as `script`, `before_script`, `after_script`, `rules`, and `tags` are replaced by the child-level declaration, rather than concatenating parent and child array elements.

For example, if the child job declares:

```yaml
unit_test:
  extends: .node_template
  before_script:
    - npm ci --prefer-offline
```

the effective `before_script` list for `unit_test` contains only `npm ci --prefer-offline`. The `npm ci` command from the template is not retained automatically. If both commands are needed, declare both in the child job's list or use an appropriate reuse mechanism.

A job can inherit from multiple parent jobs. In that case, inspect the entire `extends` list and template order to see which key supplies the final value. Keep inheritance chains short, use clear template names, and avoid multiple layers of overrides that make sources hard to identify. GitLab limits inheritance depth to prevent overly complex configurations.

`inherit` can also control receiving `default` or global variables. When a job does not receive a value you expect, check `inherit` as well instead of looking only at `default`.

## 4. YAML Anchors, Aliases, and `!reference`

YAML anchors and aliases are YAML's mechanism for reusing a block within the same document. `&` names an anchor, and `*` references that anchor. For example:

```yaml
.common_setup:
  before_script: &common_script
    - npm ci
    - npm run lint

lint_and_test:
  image: node:22-alpine
  before_script: *common_script
  script:
    - npm test
```

When using anchors, mind their scope: an anchor is valid only inside the YAML file where it is declared. You cannot declare an anchor in one included file and reference it directly with an alias from another file. Additionally, understand array and map structures so you do not accidentally create nested arrays when using aliases.

GitLab supports `!reference` to reference a configuration section from another job or section, including included configurations. For example:

```yaml
.setup:
  before_script:
    - npm ci
    - npm run prepare

unit_test:
  before_script: !reference [.setup, before_script]
  script:
    - npm test
```

`!reference` helps reuse a command list without copying it. When tracing, follow the path inside `!reference` to the source job or section, then check which key receives those elements. Remember that `!reference` is processed before CI/CD inputs are interpolated, so it cannot be used as a substitute for all dynamic variables or expressions.

## 5. Variable Precedence and Scope

CI/CD variables are a common source of confusion because values can come from YAML or from configurations outside the repository.

In YAML, variables can be declared globally:

```yaml
variables:
  APP_ENV: 'test'
  LOG_LEVEL: 'info'
```

or at the job level:

```yaml
deploy_staging:
  stage: deploy
  variables:
    APP_ENV: 'staging'
  script:
    - ./scripts/deploy.sh
```

A job-level variable can override a global variable of the same name in YAML configuration. However, the final runtime value a job sees is also governed by GitLab's CI/CD variable precedence hierarchy. External sources can include instance, group, project, pipeline, schedule, trigger, deployment, dotenv report, and predefined variables. Precedence depends on variable type and configuration; never infer all runtime values solely from where a variable is declared in YAML.

When tracing a variable, check in this order:

1. Find the variable name in merged YAML and determine whether it is declared globally, on a job, or in a template.
2. Follow `extends`, `include`, `default`, and `inherit` to see how the YAML value was produced.
3. Check Settings → CI/CD → Variables at project and group scopes; if you have sufficient permissions, check instance variables as well.
4. Verify whether the pipeline received variables from a manual run, API call, trigger, schedule, or parent pipeline.
5. Check dotenv artifacts or variables exported by an earlier job if the pipeline uses that mechanism.
6. Safely cross-check job logs and runtime information. Never print tokens, passwords, or secret keys to logs for debugging.

Variables with the `protected` flag are only provided in protected ref contexts per GitLab settings. Variables with the `masked` flag help conceal values in logs under GitLab's rules, though masking does not replace avoiding writing secrets to output. Environment scope can also give the same variable name different values between `staging` and `production`.

## 6. Viewing Merged YAML and Validating Configuration

GitLab provides tools to inspect the combined configuration and catch errors before a pipeline runs. Control names and locations may vary by GitLab version, but the typical workflow is:

1. Open the project containing `.gitlab-ci.yml`.
2. Go to CI/CD → Editor or Pipeline editor.
3. Use the **Full configuration** or **View merged YAML** view to inspect the combined content, including included configurations.
4. Use **Validate** or CI Lint to check syntax, references, and pipeline creation validity.
5. Select the appropriate pipeline type or ref context if supported by the tool, because `include:rules` and `workflow:rules` can make configurations differ across events.

CI Lint helps detect invalid YAML syntax, invalid keys, or configurations that cannot create a pipeline. It can also display merged YAML so users can inspect the combined result. Passing lint does not guarantee every job will succeed: runners may be unavailable, images unreachable, script commands buggy, or deployment permissions insufficient.

When investigating a pipeline that already ran, compare the configuration against that specific pipeline. An included configuration from a ref might have changed afterward; pipeline variables and trigger sources can also differ. Inspecting the file on the current branch does not necessarily reproduce the exact configuration used by an older pipeline.

## 7. Process for Tracing the Source of a Setting

Suppose the `deploy_staging` job is using image `alpine:3.21`, but an operator cannot find that value in the job's declaration in the root file. Trace its source using the following steps:

**Step 1: Identify the job and setting to investigate.** Open the pipeline, select the `deploy_staging` job, and note the key to trace, such as `image`, `tags`, `before_script`, `rules`, or a variable name.

**Step 2: View the merged configuration.** Locate the job in Full configuration or merged YAML. Confirm the effective value shown in the combined configuration and check whether the job still references `extends` or `!reference`.

**Step 3: Search for direct declarations.** Search for the job name in the root `.gitlab-ci.yml` and all included files. If the job appears multiple times, note the include order and which final definition takes precedence.

**Step 4: Follow inheritance.** If the job uses `extends`, open each parent template and inspect the corresponding key. For nested maps, see which keys are merged; for arrays, identify which list replaced an earlier list.

**Step 5: Check defaults and `inherit`.** If the key does not appear directly, check `default` and `inherit:default`. If tracing a variable, check global `variables`, job variables, and `inherit:variables`.

**Step 6: Check sources outside YAML.** For variables, inspect CI/CD Variables at project, group, instance, pipeline, and other runtime sources. For runners, check the runner that actually picked up the job and matching tags. For environments, check the applied scope and permissions.

**Step 7: Document the source chain.** Write a short note in the form: effective value → key in job → template or included file → original source. If the value came from Settings or runtime, record the scope and source type.

Example tracking table:

| Setting | Effective Value | Source to Trace |
| --- | --- | --- |
| `image` | `node:22-alpine` | `.node_template` in `ci/node-jobs.yml`, inherited by `unit_test` via `extends`. |
| `before_script` | `npm ci --prefer-offline` | Declared directly in `unit_test`, replacing the list from the template. |
| `cache.paths` | `.npm/` | `cache` map in `.node_template`; child job did not override `paths`. |
| `APP_ENV` | `staging` | Variable on the deploy job or higher-precedence external variable; check variable configuration and environment scope. |

Recording both the source and the override rule lets others verify your findings and reduces investigation time when templates or included files change.

## 8. Comprehensive Example: From Source Files to Effective Job

Suppose a repository has `ci/base.yml`:

```yaml
default:
  image: alpine:3.20
  before_script:
    - echo 'Default setup'

.node_template:
  image: node:22-alpine
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

unit_test:
  extends: .node_template
  stage: test
  script:
    - npm test
```

Root `.gitlab-ci.yml` file:

```yaml
include:
  - local: '/ci/base.yml'

stages:
  - test
  - package

unit_test:
  before_script:
    - npm ci --cache .npm --prefer-offline
  variables:
    TEST_MODE: 'strict'
```

After applying includes and inheritance, `unit_test` has the following conceptual effective configuration:

```yaml
unit_test:
  image: node:22-alpine
  stage: test
  before_script:
    - npm ci --cache .npm --prefer-offline
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm test
  variables:
    TEST_MODE: 'strict'
```

Each value can be explained as follows:

- `image` comes from `.node_template`; because the job gets an image through inheritance, `default.image` is not used for this job.
- `stage` and `script` come from the `unit_test` definition in the included file.
- `before_script` is redeclared in the root file, replacing the command list from the template. It is also not concatenated with `default.before_script`.
- `cache` comes from the template and is preserved because the root job does not override that key.
- `TEST_MODE` is added in the job definition in the root file.

This shows how to read effective configuration to illustrate merge rules. When inspecting a real project, use the project's Full configuration or CI Lint to verify what your GitLab instance actually evaluates.

## 9. Limitations and Common Pitfalls When Tracing

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Job not found in root file | Job is defined in an included file or component. | Open merged YAML and trace `include`. |
| Job value differs from template value | Child job or root file overrode an inherited key. | Check duplicate job definitions and the `extends` chain. |
| Command in `before_script` is missing | Child job's array replaced the template or default array. | Compare complete lists at each level; never assume arrays concatenate. |
| Configuration changes between two pipelines | `include:rules`, include ref, or input variables differ. | Compare pipeline trigger source, refs, and included file versions. |
| Merged YAML does not reveal a secret value | Secret lives in CI/CD Variables or a secret manager. | Check variable scopes with appropriate permissions; never print secrets to logs. |
| Variable has an unexpected value | Higher-precedence variable source or different environment scope. | Check variable type, project/group/instance scope, pipeline source, and dotenv. |
| Runner differs from expected configuration | Job is constrained by tags or runners assigned at a different scope. | Check job tags and the actual runner assigned on the job details page. |
| CI Lint passes but job still fails | Failure occurs during script execution, image pull, network access, or permissions. | Check job log, runner, image, and access permissions. |

Another pitfall is editing a shared template file directly without checking which projects consume it. Changes to a shared include file can impact many pipelines. Review impact, pin refs, and test representative projects before releasing shared configuration changes.

## 10. Principles for Organizing Traceable Configurations

- Name include files and job templates after their purpose, such as `node-jobs.yml`, `.node_test_template`, or `.deploy_template`.
- Keep one authoritative source for each shared setting; avoid overriding the same key across multiple layers.
- Pin refs for shared configurations when pipeline reproducibility is required.
- Separate ordinary configuration variables from secrets; store secrets in an appropriate secure variable management mechanism.
- Keep `extends` chains short and document cases where a child job intentionally replaces an array from a template.
- Use Full configuration and CI Lint when reviewing changes to `.gitlab-ci.yml` or included files.
- When troubleshooting incidents, inspect the exact pipeline, ref, and pipeline trigger source; do not assume current configuration matches an earlier run.
- Document the source path of critical settings so operators can trace and fix them in the right place.

When you know how to read merged configurations, you can explain why a job receives a specific image, script, rule, cache, or variable. Tracing from effective values back to include files, templates, defaults, and variable sources makes GitLab CI/CD pipelines easier to review, investigate, and safely scale across multiple teams and environments.
