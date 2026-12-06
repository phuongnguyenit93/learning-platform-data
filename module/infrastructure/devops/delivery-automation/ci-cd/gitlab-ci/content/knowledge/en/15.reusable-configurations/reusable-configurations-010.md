# Inspecting Merged Configurations to Avoid Unexpected Inheritance

A **.gitlab-ci.yml** file may look very short, yet the actual pipeline contains many jobs and attributes pulled from included files, hidden jobs, **extends**, YAML anchors, or default settings. When a job runs with the wrong image, misses preparation commands, receives wrong variables, or gets unexpected rules, reading only the initial declaration file is often insufficient to find the root cause.

GitLab provides a full configuration view and CI Lint to inspect the configuration after parts are combined. This lesson explains how to read merged configurations, understand how GitLab inherits mappings and sequences, identify override sources, and cross-check results against actual pipelines.

## 1. Source configuration and merged configuration

The **.gitlab-ci.yml** file can reference multiple configuration sources. Before a Runner receives a job, GitLab must parse YAML, load **include** files, resolve anchors and aliases, and apply **extends**, **!reference**, **default**, **inherit**, and merge rules.

For example, the main file might only declare:

~~~yaml
include:
  - local: .gitlab/ci/common.yml

unit_tests:
  extends: .node_test
  script:
    - npm run test:unit
~~~

Yet the **unit_tests** job can receive **image**, **before_script**, **stage**, variables, and other attributes from **.gitlab/ci/common.yml**. The merged configuration shows which attributes the final job has after GitLab applies inheritance rules.

Distinguish three layers:

| Layer | Contents | How to inspect |
|---|---|---|
| Source configuration | What is declared in .gitlab-ci.yml and included files. | Open individual configuration files in the repository. |
| Merged configuration | The result after loading includes, inheritance, and replacing references. | Pipeline editor, **Full configuration** tab, CI Lint, or GitLab CLI. |
| Actual pipeline | Jobs and behavior selected for a specific event, ref, variables, and permissions. | Trigger a test pipeline and inspect the job list, logs, and statuses. |

A valid merged configuration can still generate different job sets depending on branch, tag, merge request, schedule, or input variables. Therefore, inspect both the expanded configuration and pipelines created in the contexts you need to support.

## 2. Viewing Full configuration in Pipeline editor

In GitLab, open your project and go to **Build > Pipeline editor**. Select the **Full configuration** tab to view the CI/CD configuration expanded into a single combined file.

This tab helps verify:

- Contents from **include** files have been brought into the configuration.
- Jobs using **extends** display inherited and merged settings.
- YAML anchors and aliases are replaced by referenced contents.
- **!reference** tags are replaced by corresponding configuration sections.
- Configuration is presented as one complete listing for easy searching and comparison.

There is one important limitation: in the Full configuration view, conditions are evaluated assuming a push event on the default branch. This view is helpful for checking structure, but does not represent every runtime scenario. When **rules**, **include:rules**, **changes**, or pipeline variables alter configuration by event, also verify using CI Lint and a pipeline on the exact ref or event source.

The **Visualize** tab in Pipeline editor can help view stages, jobs, and **needs** relationships. It adds perspective on execution flow; it does not replace reading the full configuration when tracing the source of an inherited attribute.

## 3. Using CI Lint to validate configuration

CI Lint checks syntax and validity of GitLab CI/CD configurations, and can catch errors inside included or inherited configurations. CI Lint can be opened from Pipeline editor or the project's CI/CD section depending on your GitLab version.

Basic verification workflow:

1. Open CI Lint.
2. Select or paste the configuration to check depending on interface capabilities.
3. Run validation and read errors or warnings.
4. Open the expanded configuration view if provided by the interface.
5. Compare critical jobs and attributes against original intent.
6. Trigger a test pipeline on the target branch or event to verify runtime conditions.

If you want to compile configuration directly inside the repository, GitLab CLI provides:

~~~sh
glab ci config compile
~~~

This command runs inside a GitLab repository, resolves **include**s, and flattens inherited jobs into combined YAML printed to standard output. It is useful when reviewing changes or comparing configuration before and after a commit. Compiling does not replace test pipelines with real variables, permissions, and events.

Do not rely solely on CI Lint reporting valid to conclude a pipeline behaves correctly. CI Lint confirms the configuration can be parsed and create a pipeline in the validation context; it does not prove job commands succeed on a Runner.

## 4. Understanding the merge order of includes

GitLab processes files declared in **include** first, and then merges the main configuration from **.gitlab-ci.yml**. If multiple included files declare the same key, include order matters: a later included file can override configuration from an earlier file. Finally, settings in the main **.gitlab-ci.yml** are merged and take precedence over included content.

Example with two files:

**.gitlab/ci/base.yml**

~~~yaml
variables:
  LOG_LEVEL: info

build_app:
  stage: build
  script:
    - ./scripts/build.sh
~~~

**.gitlab-ci.yml**

~~~yaml
include:
  - local: .gitlab/ci/base.yml

variables:
  LOG_LEVEL: debug

build_app:
  script:
    - ./scripts/build.sh
    - ./scripts/write-manifest.sh
~~~

In the final configuration:

- **LOG_LEVEL** in the main file overrides **info** from the included file.
- The **build_app** job still has **stage: build** from the included file.
- The main file's **script** list replaces the **script** list from the include. The two lists do not automatically concatenate.

When you need to add commands to an existing **script**, declare the complete list or use an appropriate array reference mechanism. Do not assume GitLab automatically appends elements of arrays when merging includes.

Nested includes are also resolved recursively. With multiple configuration sources, document include order and the origin of each critical job to avoid a later-loaded file silently changing previously declared values.

## 5. Checking extends and reverse deep merge rules

**extends** allows a job to inherit configuration from one or more template jobs. GitLab performs a **reverse deep merge by key**: mappings are combined key by key, while key values are not automatically merged if they are sequences or other data types.

Example:

~~~yaml
.node_base:
  image: node:22-bookworm
  stage: test
  variables:
    NODE_ENV: test
    LOG_LEVEL: info
  before_script:
    - npm ci
  script:
    - npm test
    - npm run report

unit_tests:
  extends: .node_base
  variables:
    TEST_SUITE: unit
    LOG_LEVEL: debug
  script:
    - npm run test:unit
~~~

After merging, the job has these attributes:

~~~yaml
unit_tests:
  image: node:22-bookworm
  stage: test
  variables:
    NODE_ENV: test
    LOG_LEVEL: debug
    TEST_SUITE: unit
  before_script:
    - npm ci
  script:
    - npm run test:unit
~~~

Reading the result:

- **image**, **stage**, and **before_script** are inherited from **.node_base**.
- The **variables** mapping is merged by key. **NODE_ENV** remains, **LOG_LEVEL** is overridden, and **TEST_SUITE** is added.
- **script** is a sequence, so the job's new list replaces the template's entire list. The two commands **npm test** and **npm run report** are no longer in the final job.

This is a frequent source of bugs: an author adds a single command to a child job's **script** and unintentionally drops important setup or verification commands from the template.

### Multiple parents in extends

A job can inherit from multiple parents:

~~~yaml
.base:
  image: alpine:3.22
  variables:
    APP_MODE: test
    LOG_LEVEL: info

.docker:
  tags:
    - docker
  variables:
    CONTAINER_MODE: "true"

container_tests:
  extends:
    - .base
    - .docker
  stage: test
  script:
    - ./scripts/test-container.sh
~~~

GitLab merges parents in declaration order. When multiple parents define the same key, a parent listed later can override an earlier parent; non-conflicting keys are kept. The child job can in turn override parent values.

**extends** supports multiple levels of inheritance, but keeping chains to roughly three levels helps reviewers easily trace sources. If a job has multiple parents, check the Full configuration tab to confirm which parent determines **image**, **tags**, **variables**, **rules**, and command arrays.

## 6. Checking whether arrays were replaced

**extends** merges mappings but does not concatenate arrays. Common fields with sequence values include:

- **script**
- **before_script**
- **after_script**
- **rules**
- **tags**
- **needs**
- **services**

Example of a template with rules:

~~~yaml
.branch_policy:
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual

release_check:
  extends: .branch_policy
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
  script:
    - ./scripts/check-release.sh
~~~

**release_check** retains only the tag-checking rule. The two rules from **.branch_policy** are replaced because the child job declares a new **rules** array. To keep earlier conditions and add new ones, intentionally combine lists using **!reference** or appropriate YAML anchors, then inspect the merged configuration again.

Do not assume every key shares the same merge rule. When modifying a list-based field, check the key's data type in GitLab documentation and inspect the final result in Full configuration.

## 7. Checking default and inherit

**default** provides default values for jobs that have not declared the corresponding keyword. GitLab copies a default keyword into a job if the job lacks that keyword. Values in **default** do not merge with values under the same keyword declared inside a job.

Example:

~~~yaml
default:
  image: node:22-bookworm
  before_script:
    - npm ci
  retry: 1

lint:
  stage: test
  before_script:
    - npm run prepare-lint
  script:
    - npm run lint

unit_tests:
  stage: test
  script:
    - npm test
~~~

Result:

- **unit_tests** receives **image**, **before_script**, and **retry** from **default**.
- **lint** receives **image** and **retry**, but uses its own **before_script**. The **npm ci** command in **default** is not automatically appended to the job's **before_script** list.

**inherit:default** lets a job choose which default keywords are inherited:

~~~yaml
job_without_defaults:
  inherit:
    default: false
  script:
    - echo "No global default keywords"

job_with_selected_defaults:
  inherit:
    default:
      - image
      - retry
  script:
    - npm test
~~~

**inherit:variables** controls variables declared at the top level in **.gitlab-ci.yml**:

~~~yaml
variables:
  GLOBAL_MODE: test
  LOG_LEVEL: info

isolated_job:
  inherit:
    variables: false
  script:
    - echo "Run without top-level YAML variables"

selected_variables_job:
  inherit:
    variables:
      - GLOBAL_MODE
  script:
    - echo "$GLOBAL_MODE"
~~~

Note: **inherit:variables** controls receiving default variables from the top-level **variables** keyword in YAML. It is not a switch to disable all project, group, instance, or predefined variables.

## 8. Checking YAML anchors and !reference

Anchors and aliases are YAML syntax for referencing a data node within the same YAML document. They are useful for reusing mappings or sequences, but do not provide GitLab's deep merge mechanism.

~~~yaml
.common_commands:
  script: &common_script
    - npm ci
    - npm run lint

lint_frontend:
  stage: test
  image: node:22-bookworm
  script: *common_script
~~~

The **lint_frontend** job receives the entire anchored sequence. If the job needs custom commands, a sequence declared on the job replaces the entire referenced sequence; check command order after merging.

**!reference** is GitLab's mechanism for referencing a piece of configuration, including configuration inside included files:

~~~yaml
.shared_setup:
  before_script:
    - npm ci
    - node --version

unit_tests:
  stage: test
  before_script:
    - !reference [.shared_setup, before_script]
    - echo "Run unit test setup"
  script:
    - npm run test:unit
~~~

When using **!reference**, inspect Full configuration to understand the list after GitLab expands references. In some cases, the expanded output may display nested sequences with multiple dashes; check data types and actual job results rather than jumping to conclusions from indentation alone.

## 9. Procedure for tracing an unexpected attribute

When a job receives unexpected configuration, trace in order:

1. **Identify the job and pipeline context.** Note the job name, branch/tag, pipeline source, input variables, and pipeline ref.
2. **Open source configurations.** Find the job definition, **extends**, **default**, **inherit**, anchors, **!reference**, and relevant **include** files.
3. **Open Full configuration.** Locate the job in the merged configuration and check what value the keyword currently holds.
4. **Trace the keyword back to its source.** Cross-check the value against included files, parent templates, child job configuration, or **default**.
5. **Check array rules.** If the keyword is **script**, **rules**, **tags**, or **needs**, determine which array replaced the earlier array.
6. **Check include order.** Identify which file loaded later and whether the root configuration overrode includes.
7. **Verify rules in actual context.** Full configuration assumes a default branch push; run test pipelines for merge requests, tags, or schedules if those are target cases.
8. **Edit the right source.** Modify only the template or job owning the value to adjust, avoiding unnecessary overrides across multiple layers.
9. **Re-run CI Lint and test pipelines.** Compare before/after configurations and verify job logs show the right image, variables, commands, and execution conditions.

Example tracing table:

| Unexpected keyword | Sources to check first |
|---|---|
| **image** | Job, extends parents, default:image, include |
| **before_script** | Job, template, default:before_script, !reference |
| **script** | Child job and arrays in parents or includes |
| **rules** | Child job, parent template, include, and pipeline source |
| **variables** | Job variables, parent mappings, top-level variables, and CI/CD Variables in Settings |
| **tags** | Job, parent template, and default:tags |
| **needs** | Child job, template, and includes defining jobs |

## 10. Common issues

| Symptom | Cause | Resolution |
|---|---|---|
| Job loses preparation commands after adding extends | Child job declared a new before_script or script, replacing parent's array. | Use !reference, anchors, or declare the full command list. |
| Job gets a different image than expected | Another parent or included file overrode image; a job with its own image also skips default:image. | Inspect Full configuration and trace parent/include order. |
| Variables from template disappear | variables mapping at job or parent level was overridden at the wrong level. | Check mapping merge results and duplicate variable names. |
| Job stops running on merge requests | Child job's rules replaced all rules from template. | Combine required rules and test with a real merge request pipeline. |
| Default before_script does not run | Job declared its own before_script; default does not merge into that keyword. | Move default commands into a template or reference them in the job. |
| Configuration in main file has no effect | Another configuration or invalid YAML caused confusion about the overriding source. | Check include order and Full configuration; run CI Lint. |
| Retried job still uses old configuration | Retrying a job uses the configuration snapshot from when the pipeline was created. | Create a new pipeline after editing included files or .gitlab-ci.yml. |
| Configuration is valid but job set is wrong | Rules or conditional includes evaluated for a different source/ref. | Test pipeline with the exact event source, ref, and variables required. |

A pipeline stores a snapshot of its configuration at creation time. When retrying a single job, GitLab uses that pipeline's configuration; changing an included file after a pipeline was created does not automatically update retried jobs. Create a new pipeline to test configuration changes.

## 11. Hands-on exercise

Create a test repository with the following files:

~~~text
.gitlab-ci.yml
.gitlab/ci/
  defaults.yml
  test-templates.yml
~~~

Complete these tasks:

1. Put **default:image** and **default:before_script** in **defaults.yml**, then include the file in **.gitlab-ci.yml**.
2. Create a hidden job **.node_test** in **test-templates.yml** with **stage**, **variables**, **before_script**, and **script**.
3. Create a **unit_tests** job using **extends**, overriding one variable and replacing the **script** list. Open Full configuration to determine which values remain inherited.
4. Add a second parent with **tags** and a variable of the same name, then swap parent order to observe which source wins.
5. Declare a job-specific **before_script** on a job and verify whether commands from **default** still appear.
6. Test **inherit:default: false** and **inherit:variables: false**; identify exactly which values are no longer inherited.
7. Add **rules** to a child job to observe the parent's rules array being replaced. Then recombine needed rules using **!reference**.
8. Run CI Lint, view Full configuration, and create separate pipelines for branch push, merge request, and tag to compare.
9. Edit an included file and retry an old job; then create a new pipeline and confirm the new configuration loads.

After each test, record the keyword, pre-merge value, source, final value, and how you verified the result.

## 12. Self-check

- [ ] I can distinguish source configuration files, merged configuration, and actual pipelines.
- [ ] I know how to open the Full configuration tab in Pipeline editor.
- [ ] I understand Full configuration evaluates conditions assuming a default branch push.
- [ ] I know what CI Lint checks and why test pipelines are still required.
- [ ] I can explain the merge order of included files.
- [ ] I understand extends deep-merges mappings while replacing arrays.
- [ ] I know default does not merge with a keyword of the same name declared on a job.
- [ ] I can distinguish inherit:default and inherit:variables.
- [ ] I know how to inspect anchors, aliases, and !reference after expansion.
- [ ] I can trace override sources for image, script, rules, variables, and tags.

## References

- [GitLab Docs: Pipeline editor and Full configuration](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Optimize GitLab CI/CD configuration files](https://docs.gitlab.com/ci/yaml/yaml_optimization/)
- [GitLab Docs: Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab Docs: glab ci config compile](https://docs.gitlab.com/cli/ci/config/compile/)
