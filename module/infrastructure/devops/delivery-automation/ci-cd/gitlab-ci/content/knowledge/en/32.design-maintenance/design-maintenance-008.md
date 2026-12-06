# Reducing Configuration Duplication Without Creating Hard-to-Trace Inheritance Layers

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, pipelines are described in `.gitlab-ci.yml` with jobs, stages, rules, and runners to automate building, testing, packaging, and deployment. As job counts grow, many snippets repeat: images, caches, tags, dependency setup, run rules, or environment preparation steps. Copy-pasting these blocks makes maintenance tedious and lets configurations drift between jobs that share the same responsibility.

GitLab CI/CD provides multiple ways to reuse configuration, such as `default`, hidden jobs with `extends`, YAML anchors, and `include`. Each mechanism has a different scope and merge rule. Combining them without intent can produce deep inheritance chains, values overridden in other files, or a small edit silently stripping `rules`, `script`, or `tags` from a job without the editor noticing.

This lesson helps you identify configuration that genuinely belongs together, choose the simplest suitable mechanism, design file boundaries, and verify configurations after refactoring.

## 1. Identify Duplication Before Creating Shared Templates

Two jobs sharing a few identical lines do not automatically need to inherit from the same template. Before abstracting, confirm whether the shared parts share the same meaning and lifecycle.

For example, several test jobs may share a Node.js image, npm cache directory, and dependency install command. This can be shared if the jobs genuinely use the same Node.js version and install flow. By contrast, staging and production deploy jobs might share several `script` lines while differing significantly in permissions, environments, run conditions, and approval requirements. Bundling them into one big template can obscure critical differences.

Group duplicated configuration by purpose:

| Configuration Group | Example | Typically Suitable Reuse Mechanism |
| --- | --- | --- |
| Truly universal defaults | `interruptible`, `retry`, common `before_script` for all jobs | Pipeline-level `default` |
| Skeleton for a job type | image, cache, tags, and test setup for test jobs | Hidden job and `extends` |
| Small YAML block used repeatedly in one file | Variable list or short repeated config snippet | YAML anchors and merge keys |
| Configuration shared across multiple files | Build/test templates or deploy rules used across pipelines | `include` with hidden jobs/`extends` |
| Standardized workflow across many projects | A build, scan, or release unit with an explicit input interface | CI/CD components or versioned project includes |

If a snippet only appears twice and rarely changes, keeping it inline can be clearer than adding a layer of indirection. The goal is to reduce places to update while keeping every job's effective configuration easy for readers to determine.

## 2. Choose the Right Reuse Mechanism

### `default`: Pipeline-Wide Default Values

`default` suits settings that apply to most or all jobs, such as `image`, `retry`, `interruptible`, `before_script`, or `cache`. GitLab specifies which keywords are supported in `default`; you cannot place arbitrary keywords inside this block.

Example:

```yaml
default:
  image: alpine:3.21
  interruptible: true
  retry:
    max: 1
    when:
      - runner_system_failure

stages:
  - test

lint:
  stage: test
  script:
    - ./ci/lint.sh

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh
```

Both jobs inherit default values they do not declare themselves. If a job defines the same keyword, the job's value replaces the default for that keyword; GitLab does not concatenate two `before_script` or `cache` arrays together. Therefore, `default` should hold truly universal values rather than becoming a dumping ground for every job type's settings.

A job can control inheriting defaults with `inherit:default`. Example:

```yaml
publish_docs:
  inherit:
    default: false
  script:
    - ./ci/publish-docs.sh
```

In this example, `publish_docs` receives no keywords from `default`. Use this option when you have a clear reason and document why in the pipeline config or docs; if many jobs have to disable all defaults, redesigning the default scope may make more sense.

### Hidden Jobs and `extends`: Skeletons for a Job Group

A job whose name starts with a dot, such as `.node_test`, is a hidden job. GitLab does not schedule hidden jobs as standalone runnable jobs. Other jobs can inherit its configuration via `extends`.

```yaml
.node_test:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline

lint:
  extends: .node_test
  script:
    - npm run lint

unit_test:
  extends: .node_test
  script:
    - npm test
```

Both runnable jobs share the image, stage, cache, and dependency setup. Each job's specific `script` stays on the job itself, making each job's purpose easy to recognize. Later, updating the image or dependency setup requires editing only `.node_test`.

`extends` performs a reverse key-based merge: nested maps can be merged, whereas array values are replaced by the array in the higher-priority configuration. Child job settings override parent settings. This means whenever a child job declares `before_script`, `script`, `rules`, `tags`, or another array, do not assume parent array elements are retained.

The example below illustrates overriding `before_script`:

```yaml
.base_job:
  before_script:
    - echo "Common setup"
    - ./ci/check-environment.sh

special_test:
  extends: .base_job
  before_script:
    - echo "Custom setup for special test"
  script:
    - ./ci/special-test.sh
```

In `special_test`, the child job's `before_script` array replaces `.base_job`'s array; the two setup commands from the parent are not automatically appended. If both are needed, design a suitable shared setup, reference the reusable part explicitly, or write out the step sequence in a clear, verifiable way.

GitLab supports multiple parents in `extends`, though each parent adds another source to trace. Parents merge in order; higher-priority parents override earlier ones, and the child job can override them further. Avoid deep inheritance chains or overlapping multi-parent hierarchies. One specialized template inheriting from one base template is usually far easier to understand than a web of templates forcing readers to trace every job across many definitions.

### YAML Anchors: Reusing YAML Blocks Within the Same File

A YAML anchor (`&`) names a YAML node; an alias (`*`) reuses that node. A merge key (`<<`) can pull fields from an anchored map into another map. This works well for small, local blocks within the same `.gitlab-ci.yml` file.

```yaml
.linux_defaults: &linux_defaults
  image: alpine:3.21
  tags:
    - linux-small

lint:
  <<: *linux_defaults
  stage: test
  script:
    - ./ci/lint.sh

unit_test:
  <<: *linux_defaults
  stage: test
  script:
    - ./ci/unit-test.sh
```

Anchors resolve within the YAML document where they are declared; you cannot declare an anchor in an included file and reference its alias directly from another file. When sharing across files, use GitLab's configuration mechanisms like `include` and hidden jobs with `extends`.

Anchors suit short blocks with minimal inheritance semantics. When a configuration needs a role-descriptive name, serves multiple child jobs, or requires intentional overrides, hidden jobs with `extends` usually communicate intent better.

### `include`: Splitting Configuration by File and Responsibility Boundaries

`include` pulls configuration from other files into the pipeline. You can include files from the repository, other projects, URLs, or GitLab-supported templates. Example splitting test and deploy templates into separate files:

```yaml
# .gitlab-ci.yml
include:
  - local: '/.gitlab/ci/test-jobs.yml'
  - local: '/.gitlab/ci/deploy-jobs.yml'

stages:
  - test
  - deploy
```

In `.gitlab/ci/test-jobs.yml`:

```yaml
.python_test:
  image: python:3.12-slim
  before_script:
    - python --version
    - pip install -r requirements-dev.txt

unit_test:
  extends: .python_test
  stage: test
  script:
    - pytest tests/unit
```

Included files separate configuration groups by responsibility, yet splitting files does not automatically make a pipeline easier to understand. If you have to open several files just to see a job's `image`, `rules`, and `script`, file boundaries are adding lookup overhead.

GitLab merges included configurations in declaration order; identically named definitions can merge, with higher-priority sources overriding matching keys. Configuration declared directly in `.gitlab-ci.yml` can override included parts. Consequently, when a job is defined across multiple files, inspect all configuration sources and include ordering to know the final outcome.

For `include:local`, paths are resolved from the repository root. For includes from other projects or external sources, manage refs/versions explicitly so shared upstream edits do not silently change project pipelines. Avoid depending on a moving branch for critical deployment configs if the team requires reproducibility and auditability.

### CI/CD Components: Cross-Project Reuse with an Interface

When multiple repositories need the same standardized workflow, a CI/CD component can provide packaged, versioned configuration with declared inputs. For example, multiple projects can use a security-check component with inputs to choose scan paths or modes.

Components fit when there is an owner, versioning, documentation, and a stable input interface. For a handful of jobs used within a single repository, creating a component is usually overkill; hidden jobs and `include:local` are simpler. Treat components as managed cross-project interfaces, not a dumping ground for every small YAML block.

## 3. Understand Merge Rules to Prevent Unintended Overrides

Safe configuration reuse requires knowing how final values are computed. Three rules commonly cause confusion:

1. `default` supplies values for jobs that have not defined the corresponding keyword. A job defining that keyword replaces the default value rather than merging both configs.
2. `extends` merges maps by key, but arrays are replaced. A `rules` or `script` array in a child job can wipe out the entire array from the parent template.
3. `include` merges multiple configuration sources in order; the same job can be defined in multiple files, with higher-priority values overriding earlier keys.

The table below summarizes selection and main risks:

| Mechanism | Scope | Key Point to Remember | Risk When Overused |
| --- | --- | --- | --- |
| `default` | Entire pipeline | Jobs receive default keywords when not self-defined | Overly broad defaults make special jobs confusing or force constant opt-outs |
| Hidden job + `extends` | Jobs in merged config | Maps merge by key; arrays are replaced | Deep inheritance chains, multi-parent tangles, or unintended array overrides |
| YAML anchors | Single YAML document | Aliases reuse anchored nodes within the same file | Hard to follow with many aliases; cannot cross file boundaries |
| `include` | Multiple files or projects | Sources merge in order and can override each other | Scattered config, unstable source refs, accidental job name collisions |
| CI/CD components | Multiple projects | Versioned unit with inputs | Unnecessary packaging layers or overly broad interfaces |

Pay special attention to arrays such as `script`, `before_script`, `after_script`, `rules`, `tags`, `needs`, and `services`. When a child job defines a new array, treat it as an intentional replacement. If the real requirement is appending elements to a shared array, choose a GitLab-supported composition method that leaves the final result obvious to maintainers; never assume `extends` concatenates arrays.

## 4. Design Shallow, Role-Clear Templates

A maintainable structure typically uses at most three responsibility layers:

- `default`: values broadly applicable across the pipeline.
- Job-type templates: shared config for build, test, scan, or deploy.
- Executable jobs: names, stages, scripts, and conditions specific to concrete tasks.

You do not need all three layers. If jobs only need a few defaults, use `default`. If multiple jobs of the same kind share a clear skeleton, create a hidden job. If configuration is shared across teams or projects, consider `include` or components.

The example below has one base template and one specialized check template. Executable jobs inherit only from the check template:

```yaml
default:
  interruptible: true

.container_job:
  image: alpine:3.21
  tags:
    - linux-docker

.shell_check:
  extends: .container_job
  before_script:
    - apk add --no-cache bash shellcheck

shellcheck:
  extends: .shell_check
  stage: test
  script:
    - shellcheck ci/*.sh

shell_format_check:
  extends: .shell_check
  stage: test
  script:
    - ./ci/check-shell-format.sh
```

Here, `.container_job` describes the shared container environment, `.shell_check` adds the toolchain for shell checks, and the final two jobs describe two specific actions. Readers trace at most two templates to understand the configuration. If you start adding layers like `.base`, `.linux`, `.docker`, `.tooling`, `.quality`, `.test` where each layer alters only one property, consider collapsing them.

A good template is named after its role or capability, such as `.node_test`, `.docker_build`, or `.deploy_base`. Avoid vague names like `.common2`, `.default_job`, or `.base_final`, because the name does not explain which behaviors a job receives.

## 5. Refactoring Example from Duplicated Configuration

Suppose you start with three nearly identical Node.js jobs:

```yaml
lint:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline
  script:
    - npm run lint

unit_test:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline
  script:
    - npm test

type_check:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline
  script:
    - npm run typecheck
```

You can extract the shared parts into one template:

```yaml
.node_quality:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline

lint:
  extends: .node_quality
  script:
    - npm run lint

unit_test:
  extends: .node_quality
  script:
    - npm test

type_check:
  extends: .node_quality
  script:
    - npm run typecheck
```

After refactoring, changing the image, cache, or dependency install method happens in one place. Each job retains its own `script`, so the pipeline still clearly displays each check step.

Before applying, confirm all three jobs truly need the same image, stage, cache, and install workflow. If one job needs a different Node.js version or runs on a different runner, create a separate template or override intentionally. When overriding `cache` or `before_script`, remember arrays and maps merge differently; inspect the resulting configuration to ensure required settings remain intact.

## 6. Abstraction Patterns That Make Pipelines Hard to Trace

### Multi-Layer Inheritance Without Clear Per-Layer Responsibility

A job inheriting from `.base`, `.linux`, `.docker`, `.node`, `.test`, and then `.test_fast` forces maintainers to inspect multiple definitions to understand one job. If layers merely forward settings or tweak one minor value, merge them into a single role-based template.

### Multiple Parents Modifying the Same Keyword

For example, a job inherits `.base_test` and `.secure_job`, where both declare `before_script`, `rules`, and `tags`. The outcome depends on parent order and child configuration. This becomes a source of surprises whenever a new parent is added. Each template should own a clear responsibility group; avoid having multiple parents define the same keyword unless a documented precedence convention exists.

### One Template Holding Every Behavior of Every Job Type

A template loaded with control variables like `ENABLE_BUILD`, `RUN_SCAN`, `PUBLISH_IMAGE`, `DEPLOY_PRODUCTION`, and multiple `rules` branches is harder to read than separate jobs. When a template turns into a mini-pipeline with many modes, split it by real purpose such as build, test, and deploy.

### Including Too Many Tiny Files

Splitting a single keyword or a simple job into its own file forces readers to jump back and forth across files. Split files only when boundaries carry meaning: job groups, workflows, owning teams, or cross-project shared configuration.

### Relying on Moving Branches for Shared Config

If a project includes configuration from another repository on a continuously changing branch, the same project commit can receive different configurations over time. For reproducible pipelines, reference controlled tags or commits and update versions via a review workflow.

### Using `default` to Hide Environment Differences

If several jobs have to constantly override `image`, `tags`, `cache`, or `before_script`, those jobs likely do not belong to the same group. Scope defaults sensibly or move specialized configuration into separate templates.

## 7. Verify Configuration After Refactoring

YAML refactoring can leave a pipeline syntactically valid while altering behavior. Verify both the merged configuration and actual execution results.

1. **Use CI Lint:** check syntax, includes, and configuration validity for your GitLab version. When available, use pipeline simulation to verify which jobs `rules` create.
2. **Inspect effective jobs:** confirm each job has the right `stage`, `image`, `tags`, `variables`, `cache`, `before_script`, `script`, `rules`, `needs`, and `artifacts`.
3. **Inspect arrays:** verify that overriding `rules`, `script`, `before_script`, `tags`, or `needs` did not accidentally drop required entries.
4. **Inspect include ordering:** confirm configuration sources and merge order match intent; look for identically named jobs defined across multiple files.
5. **Run representative scenarios:** test the main branch, merge requests, tags, scheduled pipelines, and deployment pipelines if they follow different rules.
6. **Compare before and after:** created job counts, run conditions, artifacts, dependencies, and outputs must match except for intentional changes.
7. **Update documentation:** document shared templates, owners, include/component versions, and how to create new jobs following the pattern.

CI Lint confirms configuration can be parsed; it does not prove pipelines satisfy all business requirements. A valid pipeline can still drop a production job, lose an artifact, or deploy on the wrong branch if `rules` was unintentionally replaced.

## 8. Safe Workflow for Reducing Duplication

When maintaining a long-lived pipeline, proceed one job group at a time:

1. List duplicated configuration blocks and group them by purpose, not merely by matching line counts.
2. Identify the reuse scope: one job, a job group, one file, one repository, or multiple projects.
3. Pick the simplest matching mechanism: `default`, hidden job + `extends`, YAML anchor, `include`, or component.
4. Create a template whose name conveys its role; keep job-specific differences on the runnable job itself.
5. Keep inheritance depth shallow and avoid multiple parents owning the same keyword.
6. Check merge rules, especially for arrays and identically named blocks across includes.
7. Run CI Lint, inspect effective configuration, and test key pipeline types.
8. Document usage and ownership for shared configuration so future edits are reviewed in the right place.

## 9. Design Checklist

- [ ] Each shared config piece shares the same purpose and lifecycle.
- [ ] `default` contains only truly universal values.
- [ ] Hidden jobs have role-descriptive names and serve similar job groups.
- [ ] `extends` depth is shallow enough to trace quickly.
- [ ] Parents do not overlap responsibilities or edit the same keyword without conventions.
- [ ] Map merging vs. array replacement in `extends` is clearly understood.
- [ ] YAML anchors are used only within the file where they are declared.
- [ ] Includes are split along meaningful boundaries and external sources are version-pinned.
- [ ] No same-named jobs are unintentionally overridden across files.
- [ ] CI Lint and representative pipeline scenarios have been verified.
- [ ] Documentation specifies how to use templates and where shared config is managed.

A maintainable pipeline lets readers start from a job name, trace through a small number of clearly named templates, and understand the final configuration without guessing override order. Reducing duplication pays off when edits happen in one place and behavior stays consistent; if a reuse layer obscures behavior, simplify that layer.
