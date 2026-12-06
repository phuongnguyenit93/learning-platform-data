# Merge Order and How Maps or Lists Are Overridden

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. When configuration is split across multiple `include` files, uses job templates with `extends`, or reuses YAML anchors, GitLab must combine multiple declarations to produce the final configuration. Understanding merge order and the difference between maps and lists helps accurately predict which values are kept, added, or replaced.

This lesson explains how GitLab merges included configurations, how `extends` handles multi-layer inheritance, and how maps or arrays are overridden. After this lesson, learners can:

- Determine precedence order across included files and the root `.gitlab-ci.yml` file.
- Distinguish deep merging of maps from full replacement of lists.
- Predict effective configuration when a job is defined across multiple files.
- Explain precedence order when a job inherits from multiple parents via `extends`.
- Distinguish `default`, `inherit`, `extends`, YAML anchors, and `!reference`.
- Trace final values of `script`, `rules`, `variables`, `cache`, and `artifacts`.
- Inspect merged configurations using CI Lint or Full configuration.

## 1. Why understand merge order?

A large pipeline often splits configuration into specialized files:

```text
repository/
├── .gitlab-ci.yml
└── ci/
    ├── defaults.yml
    ├── build.yml
    ├── test.yml
    └── deploy.yml
```

The root file may include multiple files. A job can be defined in `build.yml`, extended by a template in `defaults.yml`, and further adjusted in `.gitlab-ci.yml`. The same keys—such as `image`, `variables`, `before_script`, `rules`, or `artifacts`—may appear in multiple locations.

GitLab does not simply concatenate all YAML contents into one file. It applies merge rules based on data type:

- Maps (key/value structures) are deep-merged by key.
- Lists (arrays) are replaced by the list from the higher-precedence layer; GitLab does not automatically append elements of two lists.
- Scalar values such as strings, numbers, or Booleans are replaced by the value in the higher-precedence layer.
- Certain constructs have special rules, such as `default`, which is copied into a job when the job has not declared that key.

Without knowing these rules, an author might assume a command in `before_script` is still preserved even though the child job replaced the entire list, or think `variables` was completely overwritten while other keys in the map were actually kept.

## 2. Merge order of included files

GitLab processes files declared in `include` in their order of appearance. If the same key or job is defined across multiple included files, a file processed later can override or supplement earlier configuration according to merge rules. After included files are merged, contents in the root `.gitlab-ci.yml` are merged last and take precedence over included files.

Example root file:

```yaml
include:
  - local: '/ci/defaults.yml'
  - local: '/ci/build.yml'
  - local: '/ci/security.yml'

stages:
  - verify
  - package
  - deploy
```

Processing order:

```mermaid
flowchart LR
    A[ci/defaults.yml] --> B[ci/build.yml]
    B --> C[ci/security.yml]
    C --> D[Root .gitlab-ci.yml]
    D --> E[Merged configuration]
```

If `defaults.yml` declares `variables.LOG_LEVEL`, `build.yml` adds `variables.BUILD_MODE`, `security.yml` replaces `variables.LOG_LEVEL`, and the root file redeclares `variables.BUILD_MODE`, the result contains both keys with the final values determined by precedence order. Maps are merged by key; redeclaring a map does not necessarily delete other keys inside that map.

For lists, the rule differs. If `defaults.yml` declares `stages: [verify, package]` and the root file declares `stages: [verify, package, deploy]`, the final list is the one in the root file. GitLab does not automatically append elements from two lists.

Include order is an important factor when investigating duplicate job names. If a `build` job is defined in multiple files, check the entire include order and the declarations in the root file to determine effective values.

## 3. Maps are deep-merged by key

A map is a structure containing key/value pairs. When GitLab merges corresponding maps, non-conflicting keys can be kept while duplicate keys take the value from the higher-precedence layer. For nested maps, the rule continues recursively.

Example `ci/base.yml`:

```yaml
build:
  image: node:20-alpine
  variables:
    LOG_LEVEL: info
    BUILD_MODE: development
  artifacts:
    paths:
      - dist/
    expire_in: 1 day
```

`ci/project-overrides.yml`:

```yaml
build:
  variables:
    BUILD_MODE: production
    SOURCE_MAPS: 'false'
  artifacts:
    expire_in: 1 week
```

If the second file is merged after the first, the effective map of the `build` job is conceptually:

```yaml
build:
  image: node:20-alpine
  variables:
    LOG_LEVEL: info
    BUILD_MODE: production
    SOURCE_MAPS: 'false'
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Explanation:

- `image` exists only in the first configuration, so it is kept.
- `variables` is a map; `BUILD_MODE` is overridden, `LOG_LEVEL` is preserved, and `SOURCE_MAPS` is added.
- `artifacts` is a nested map; `expire_in` is replaced by the new value, while `paths` is preserved because no new declaration is provided.

The key point is that the parent key is deep-merged, while the value of each inner key still obeys its own data type. In the example above, `artifacts.paths` is a list, so if redeclared, the old list is replaced.

## 4. Lists are replaced, not appended

Fields such as `script`, `before_script`, `after_script`, `rules`, `tags`, `needs`, `services`, `stages`, `artifacts.paths`, and `cache.paths` are common examples of lists. When a higher-precedence layer declares a list under the same key, the previous list is replaced entirely.

Example `ci/base.yml`:

```yaml
unit_test:
  before_script:
    - npm ci
    - npm run prepare
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Root file:

```yaml
unit_test:
  before_script:
    - npm ci --prefer-offline
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

As a result, `before_script` contains only `npm ci --prefer-offline`; `rules` contains only the single condition for the default branch. The two elements from the old lists are not automatically appended to the new lists. `script` is preserved because the root file did not redeclare that key.

This is a frequent source of bugs: an author adds a rule or command to a child job and accidentally wipes out rules or commands from the template. When you want to keep old elements and add new ones, redeclare the complete list or use an appropriate reuse mechanism such as `!reference`.

## 5. Combining multiple files in a complete example

Suppose `ci/build.yml` declares:

```yaml
build:
  stage: package
  image: node:20-alpine
  variables:
    BUILD_MODE: development
    LOG_LEVEL: info
  before_script:
    - npm ci
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day
```

`ci/release.yml` declares the same job:

```yaml
build:
  variables:
    BUILD_MODE: production
    SOURCE_MAPS: 'false'
  before_script:
    - npm ci --prefer-offline
    - npm run verify-env
  artifacts:
    expire_in: 1 week
```

Root `.gitlab-ci.yml`:

```yaml
include:
  - local: '/ci/build.yml'
  - local: '/ci/release.yml'

stages:
  - verify
  - package
  - deploy

build:
  variables:
    LOG_LEVEL: warn
  script:
    - npm run build:release
```

Effective configuration of `build`:

```yaml
build:
  stage: package
  image: node:20-alpine
  variables:
    BUILD_MODE: production
    LOG_LEVEL: warn
    SOURCE_MAPS: 'false'
  before_script:
    - npm ci --prefer-offline
    - npm run verify-env
  script:
    - npm run build:release
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Each value can be traced:

| Key | Final value | Deciding source |
| --- | --- | --- |
| `stage` | `package` | Declared only in `ci/build.yml`. |
| `image` | `node:20-alpine` | Declared only in `ci/build.yml`. |
| `variables.BUILD_MODE` | `production` | `ci/release.yml` overrides `ci/build.yml`. |
| `variables.LOG_LEVEL` | `warn` | Root file overrides `ci/build.yml`. |
| `variables.SOURCE_MAPS` | `'false'` | Only in `ci/release.yml`. |
| `before_script` | Two commands from `ci/release.yml` | List in later file replaces earlier list. |
| `script` | `npm run build:release` | List in root file replaces `script` in includes. |
| `artifacts.paths` | `dist/` | Not redeclared, so preserved. |
| `artifacts.expire_in` | `1 week` | Value in `ci/release.yml` replaces `1 day`. |

This example shows how the `variables` and `artifacts` maps are merged by key, whereas `before_script` and `script` are replaced as lists.

## 6. Precedence order when using extends

`extends` lets a job inherit configuration from one or more other jobs, typically hidden jobs prefixed with a dot. GitLab uses reverse deep merge by key: the child job's configuration takes precedence over parents; with multiple parents, a parent listed later takes precedence over an earlier parent when both declare the same key.

Example:

```yaml
.base:
  image: alpine:3.20
  variables:
    LOG_LEVEL: info
    RETRIES: '2'
  before_script:
    - echo 'Common setup'
  script:
    - echo 'Default command'

.node:
  image: node:22-alpine
  variables:
    RUNTIME: node
  before_script:
    - npm ci

unit_test:
  extends:
    - .base
    - .node
  stage: test
  variables:
    LOG_LEVEL: warn
  script:
    - npm test
```

Result of the `unit_test` job:

```yaml
unit_test:
  image: node:22-alpine
  stage: test
  variables:
    LOG_LEVEL: warn
    RETRIES: '2'
    RUNTIME: node
  before_script:
    - npm ci
  script:
    - npm test
```

Explanation:

- `.node` appears after `.base`, so `.node`'s `image` wins over `.base`'s `image`.
- The `variables` map is deep-merged: `RETRIES` from `.base` and `RUNTIME` from `.node` are both preserved; the child job's `LOG_LEVEL` overrides `.base`.
- `before_script` is a list; the list from `.node` replaces the list from `.base`.
- `script` is declared in the child job, so it replaces the script list from the parents.
- `stage` is declared only in the child job, so it is added to the final job.

Keep parent lists short and clearly ordered. If multiple parents declare an important key, reviewers need to check the order in `extends` to know which source wins.

## 7. Nested maps and nested lists in extends

Deep merge rules continue to apply inside nested maps. However, a map may contain lists; when such a list is redeclared, it is replaced.

Example:

```yaml
.base_job:
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

build:
  extends: .base_job
  cache:
    paths:
      - .npm-cache/
    policy: pull
  artifacts:
    expire_in: 2 days
```

Effective job structure:

```yaml
build:
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm-cache/
    policy: pull
  artifacts:
    paths:
      - dist/
    expire_in: 2 days
```

In `cache`, the `key` map is preserved, `policy` is overridden, and the `paths` list is replaced. In `artifacts`, `paths` is preserved because the child job did not redeclare it; `expire_in` is overridden. This is the right way to read nested maps containing both maps and lists.

## 8. default is not the same as extends

`default` declares default keys that can be copied into jobs. GitLab only applies a key from `default` when a job has not defined the corresponding key. It does not deep-merge that key's list or map with the job's contents.

Example:

```yaml
default:
  image: alpine:3.20
  before_script:
    - echo 'Common setup'

lint:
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

`lint` receives `image` and `before_script` from `default`. `unit_test` already defines both keys so it uses its own values; the default `before_script` is not appended. You can use `inherit:default` to selectively include or exclude default keys on a per-job basis.

Global-level `variables` have their own inheritance mechanism and can be controlled with `inherit:variables`. Do not equate global variables with keys inside `default`; when investigating effective variables, inspect both variable scopes and CI/CD variable precedence rules.

## 9. YAML anchors and merge keys

YAML anchors (`&`) and aliases (`*`) let you reuse content within the same YAML file. The merge key `<<` can combine YAML maps before GitLab processes the CI/CD configuration.

Example:

```yaml
.common_variables: &common_variables
  LOG_LEVEL: info
  RETRIES: '2'

lint:
  stage: verify
  variables: *common_variables
  script:
    - npm run lint

unit_test:
  stage: test
  variables:
    <<: *common_variables
    LOG_LEVEL: warn
  script:
    - npm test
```

Anchors avoid repeating maps within the same file. In `unit_test`, the merge key `<<` is placed inside the `variables` map, so `RETRIES` is kept and `LOG_LEVEL` is overridden to `warn`. If `<<: *common_variables` is placed at the job level while the `variables` key is also redeclared in the job, the `variables` map from the anchor can be replaced at the YAML level before GitLab merges configuration. Place anchors at the exact map level to combine, or use `extends` to leverage GitLab's deep merge rules.

Anchors are only valid in the YAML file where they are declared. You cannot declare an anchor in `ci/base.yml` and use an alias directly from `.gitlab-ci.yml` or another included file. To reuse configuration across multiple files, use `extends` or `!reference`.

## 10. Using !reference when you need to reuse lists

Because lists are not concatenated during merges, `!reference` can be used to explicitly insert elements from another job or section. This is useful when keeping standard commands while adding custom commands.

```yaml
.node_setup:
  before_script:
    - npm ci
    - npm run generate-config

unit_test:
  before_script:
    - !reference [.node_setup, before_script]
    - npm run prepare-test
  script:
    - npm test
```

Here, the `unit_test` job declares its own `before_script` list, with the first item referencing the list from `.node_setup`. The result includes the two standard commands plus `npm run prepare-test`. This is an intentional way to combine lists instead of expecting GitLab to concatenate two lists during merge.

`!reference` can reference configurations in included files, making it suitable for cross-file reuse. Check reference paths and the merged configuration whenever renaming jobs or sections. For `rules`, pay attention to rule order because the first matching rule decides job behavior.

## 11. How to trace effective values

When a job has an unexpected value, trace from the final configuration back to the source in sequence:

1. **Identify the job and key to check.** For example, `build.image`, `unit_test.before_script`, `deploy.rules`, or `test.cache.paths`.
2. **Open the merged configuration.** Use Full configuration or View merged YAML in GitLab to see the combined result.
3. **Locate all definitions of the job.** Check the root file and included files in their exact declaration order.
4. **Determine the data type.** Is the inspected key a map, a list, or a scalar? This determines whether it merges or replaces.
5. **Trace extends.** Inspect parents in order, then check the child job's declarations.
6. **Check default and inherit.** If the key is not directly present, verify whether the job receives default values.
7. **Check anchors or !reference.** Follow aliases or reference paths to see what content was inserted.
8. **Record the winning source.** Note the file, job/template, and rule that determined the selected value.

Example log:

| Value to trace | Final value | Deciding source | Rule |
| --- | --- | --- | --- |
| `build.variables.BUILD_MODE` | `production` | `ci/release.yml` | Maps merge by key; later value overrides earlier value. |
| `build.before_script` | Two release commands | `ci/release.yml` | Lists are replaced completely. |
| `unit_test.image` | `node:22-alpine` | Parent `.node` | Later parent in `extends` takes precedence over earlier parent. |
| `unit_test.rules` | One rule | Child job | Child job's list replaces parent list. |
| `lint.image` | `alpine:3.20` | `default.image` | Job did not declare the key, so it receives default. |

## 12. Verifying merged configuration with GitLab

GitLab provides CI Lint and Full configuration/Merged YAML views to inspect configurations after includes are processed. Typical workflow:

1. Open the project and navigate to CI/CD → Editor or Pipeline editor.
2. Select the full configuration view (Full configuration or View merged YAML).
3. Find the job and key under investigation.
4. Compare the result with included files, parent templates, and the root file.
5. Use Validate/CI Lint to check syntax and verify the configuration can create a pipeline.
6. Run test pipelines on relevant sources such as merge requests, default branch pushes, and tags.

CI Lint catches syntax errors or invalid configurations, but it does not guarantee every job will succeed at runtime. Runners might be unavailable, images might fail to pull, or scripts might fail. If `include:rules` or `workflow:rules` yield different configurations per pipeline source, verify using the exact context required.

## 13. Common errors when merging configurations

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Job loses `before_script` commands | A list in a later file or child job replaced the previous list. | Redeclare all commands or use `!reference`. |
| Job retains only some `rules` | A new `rules` list replaced the entire earlier list. | Check order and contents of all rules after merge. |
| Variable loses its previous value | Map was overridden at that specific key or `inherit:variables` restricted inheritance. | Inspect each variable key and inherit rules. |
| `artifacts.paths` misses directories | A `paths` list in a later layer replaced the earlier list. | Redeclare all paths that need to be kept. |
| Image differs from template | Child job or a parent listed later overrode `image`. | Inspect the `extends` chain and parent order. |
| Anchor is not recognized | Alias references an anchor in another file. | Use anchors within a single file or switch to `extends`/`!reference`. |
| Configuration in root file does not take effect as expected | Wrong job name, wrong structure, or key with special rules. | Inspect merged YAML and CI Lint. |
| Pipeline differs between MR and push | Conditional includes or rules depend on pipeline source. | Compare configurations under the exact source and ref. |

## 14. Principles for predictable configuration layout

- Split includes by responsibility and keep include order clear.
- Define each job in one primary place whenever possible; override in the root file only with specific intent.
- Use maps for settings that can be supplemented by key, such as `variables` or subfields of `artifacts`.
- When replacing lists such as `script`, `before_script`, `rules`, `needs`, or `paths`, declare all items that must remain.
- Keep `extends` chains short and maintain a consistent parent order.
- Use `default` for defaults copied when a job has not declared the key.
- Use YAML anchors within a single file; use `extends` or `!reference` when reusing across files.
- Check Full configuration and CI Lint when reviewing shared configuration changes.
- Test pipelines across each event source when includes or rules are conditional.

When you understand merge order and how maps/lists are handled, you can predict effective configurations rather than guessing from a single file. This makes reusing `.gitlab-ci.yml` controlled, prevents accidentally deleting critical commands or rules, and keeps pipelines easy to review, maintain, and scale.

## References

- [GitLab Docs: Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab Docs: Optimize GitLab CI/CD configuration files](https://docs.gitlab.com/ci/yaml/yaml_optimization/)
- [GitLab Docs: CI/CD YAML syntax reference — `extends`](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Pipeline editor and full configuration](https://docs.gitlab.com/ci/pipeline_editor/)
