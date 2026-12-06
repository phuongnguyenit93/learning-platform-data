# YAML Anchors and Single-File Scope

When a repository has multiple jobs sharing the same image, environment preparation commands, or configuration variables, copying the same YAML snippet across multiple places easily introduces discrepancies. Updating one job while another retains the old configuration can cause inconsistent pipeline runs.

YAML provides **anchors** and **aliases** to name a data node and reference that node elsewhere within the same YAML document. In GitLab CI/CD configurations, you can use them to reuse mappings or command lists in the **.gitlab-ci.yml** file. Understanding anchor scope helps prevent errors when splitting configurations across **include**d files.

## 1. What are anchors and aliases?

An anchor marks a YAML value with a name starting with **&**. An alias references that value again using **\***.

~~~yaml
message: &build_message "Build completed"
summary: *build_message
~~~

In the example, **&build_message** attaches the name **build_message** to the string **Build completed**. The **summary** line uses **\*build_message** to receive the same value. After YAML is parsed, both keys hold the same string value; anchors and aliases are YAML syntax, not environment variables or shell execution features.

Anchors can be attached to many YAML data types such as strings, mappings, or sequences. In **.gitlab-ci.yml**, the two most useful cases are:

- Reusing a mapping containing job attributes via an anchor combined with the merge key **<<**.
- Reusing a sequence such as a **script**, **before_script**, or **tags** list via an alias.

An anchor must be declared before an alias references it. Anchor names are case-sensitive; use short names that accurately describe their purpose so readers can recognize what is being shared.

## 2. Reusing mappings with the merge key

The merge key **<<** brings key-value pairs from an anchored mapping into the current mapping. This approach works well for sharing an image, environment setup, or job attributes.

~~~yaml
stages:
  - test

.node_defaults: &node_defaults
  image: node:22-alpine
  before_script:
    - npm ci

unit_tests:
  <<: *node_defaults
  stage: test
  script:
    - npm run test:unit

integration_tests:
  <<: *node_defaults
  stage: test
  script:
    - npm run test:integration
~~~

Reading the configuration in order:

1. **.node_defaults** is a hidden job because its name starts with a dot; GitLab does not create a separate executable job for this template configuration.
2. **&node_defaults** attaches an anchor to the mapping containing **image** and **before_script**.
3. **unit_tests** uses **<<: *node_defaults** to inherit the shared attributes, then declares its own **stage** and **script**.
4. **integration_tests** uses the same mapping but runs the integration test command.

When changing the image or dependency installation command in the anchor, jobs referencing that mapping receive the change after GitLab parses the configuration. Each job can still override individual attributes when needed.

## 3. Overriding inherited values

Keys declared directly in a mapping that receives an alias take precedence over values coming from the merge key. This allows a job to change a few attributes while keeping the rest of the configuration.

~~~yaml
.base_job: &base_job
  image: node:22-alpine
  before_script:
    - npm ci
  variables:
    LOG_LEVEL: info
    APP_MODE: test

unit_tests:
  <<: *base_job
  stage: test
  variables:
    LOG_LEVEL: debug
  script:
    - npm run test:unit
~~~

In the example, **unit_tests** uses the image and **before_script** from the anchor. The **variables** mapping declared directly in the job overrides the **variables** mapping merged from **.base_job**. Therefore, if only **LOG_LEVEL** is written in the new mapping, **APP_MODE** from the old mapping is not automatically deep-merged into the new mapping.

If you want to inherit the old variables and then change one variable, merge an anchor directly inside the **variables** mapping:

~~~yaml
.base_job: &base_job
  image: node:22-alpine
  variables: &base_variables
    LOG_LEVEL: info
    APP_MODE: test

unit_tests:
  <<: *base_job
  stage: test
  variables:
    <<: *base_variables
    LOG_LEVEL: debug
  script:
    - npm run test:unit
~~~

The resulting **variables** mapping in the job has **LOG_LEVEL: debug** while still keeping **APP_MODE: test**. This rule is mapping merge at the YAML level; **<<** should not be assumed to perform automatic deep merging for all nested mappings.

## 4. Reusing command lists with aliases

An anchor can also be attached directly to a sequence. An alias then references the entire list. This is useful when multiple jobs need to run the same group of environment check commands:

~~~yaml
stages:
  - test

check_node_runtime:
  stage: test
  image: node:22-alpine
  script: &runtime_check
    - node --version
    - npm --version

report_node_runtime:
  stage: test
  image: node:22-alpine
  script: *runtime_check
~~~

**&runtime_check** attaches an anchor to the two-command list. **script: *runtime_check** reuses that exact list for the second job. GitLab receives a normal command sequence after YAML is parsed.

A sequence alias replaces the entire value where it is used. If a job needs to run additional custom commands, you can declare a complete **script** list for that job or redesign the shared command groups. Do not place a sequence alias inside an element of another list unless you intentionally want a nested sequence; nested structures may not match the data type expected by the GitLab field.

## 5. What scope does an anchor have?

An anchor is scoped to **a single YAML document**. In GitLab CI/CD configuration practice, this means you can only use an alias to reference an anchor declared within the same configuration file being parsed.

For example, if **.gitlab-ci.yml** declares:

~~~yaml
.shared_job: &shared_job
  image: alpine:3.22
  before_script:
    - echo "Prepare environment"
~~~

then jobs below it in the same file can use **<<: *shared_job**. However, if you move the anchor to **.gitlab/ci/common.yml** and write the alias **\*shared_job** in **.gitlab-ci.yml**, GitLab cannot find that anchor. Each file loaded via **include** is a separate configuration source; YAML does not share an anchor table across files.

Distinguish between these cases:

| Case | Can anchor/alias be used? |
|---|---|
| Anchor declared at the top of .gitlab-ci.yml, alias used in a job below in the same file | Yes |
| Anchor declared in a job, alias used in another job later in the same file | Yes |
| Anchor declared in an included file, alias used in .gitlab-ci.yml | No |
| Anchor declared in .gitlab-ci.yml, alias used in an included file | No |
| Anchor declared in one included file, alias used in another included file | No |

When you need to share configuration across multiple files, use GitLab-level mechanisms such as **include** combined with **extends**, or **!reference** where appropriate. Anchors solve YAML data referencing within a single file; they are not a cross-file configuration inheritance system.

## 6. Anchors and hidden jobs are not the same concept

These two concepts often appear together but serve different roles:

- An **anchor** (**&name**) is YAML syntax for naming a data node; an alias (**\*name**) references that node.
- A **hidden job** is a GitLab configuration entry whose name begins with a dot, such as **.node_defaults**. GitLab does not include hidden jobs in the pipeline as standalone executable jobs.

You can place an anchor on a hidden job's mapping to create a reusable template, but an anchor does not by itself turn a job into a hidden job. Conversely, a hidden job does not require an anchor; it can be used as a template through **extends** or other GitLab mechanisms.

~~~yaml
.lint_template:
  image: node:22-alpine
  script:
    - npm run lint

lint_app:
  extends: .lint_template
  stage: test
~~~

This snippet uses a hidden job and **extends**, without using an anchor. GitLab applies its own configuration inheritance rules. When choosing between the two approaches, consider your goal: anchors suit reusing YAML nodes within one file; **extends** suits job inheritance under GitLab's configuration model.

## 7. Common limitations and errors

| Symptom | Cause | Resolution |
|---|---|---|
| GitLab reports a non-existent alias | The alias references an undeclared anchor or an anchor in another file. | Move the anchor above the alias in the same file or use GitLab's cross-file reuse mechanisms. |
| Job receives wrong attributes | The alias is attached to the wrong mapping or the job overrides a higher-level key. | Check the mapping marked by the anchor and keys declared directly in the job. |
| A variable disappears after overriding | A nested mapping like variables was replaced entirely instead of deep-merged. | Anchor the nested mapping and merge at the exact level where inheritance is needed. |
| Command list lacks expected extra commands | A sequence alias replaces the entire list where used. | Declare a complete sequence for the job or organize command groups appropriately. |
| Configuration breaks after splitting files | The alias remained while the anchor was moved to another included file. | Do not use anchors across files; switch to extends or !reference as appropriate. |
| Template job executes unexpectedly | The template name does not start with a dot or is declared as a normal job. | Prefix hidden job names with a dot when you want GitLab not to create an executable job for the template. |

Another mistake is creating too many layers of anchors or using unclear names. When a job receives configuration from multiple anchors, readers must trace several locations to know the final commands executed. Keep the number of reference layers small and use descriptive names like **node_defaults**, **docker_setup**, or **runtime_check**.

## 8. Procedure for verifying configurations with anchors

When editing anchors or aliases, check both YAML syntax and the merged GitLab configuration:

1. Confirm each alias has a corresponding anchor declared earlier in the same file.
2. Check that merged mappings are at the right level and do not accidentally overwrite nested mappings.
3. Verify that **script**, **before_script**, **after_script**, and **tags** sequences have the correct data types.
4. Use CI Lint or the CI/CD Editor to validate the GitLab configuration.
5. Trigger a test pipeline and inspect each job to confirm the image, variables, commands, and artifacts match expectations.

CI Lint helps catch parsing and configuration structure errors. A successful pipeline run confirms that the actual commands can execute in the selected Runner environment.

## 9. Hands-on exercise

In a test repository, complete the following tasks:

1. Create a hidden job **.node_defaults** with an anchor containing a Node.js image and dependency installation command.
2. Use the merge key **<<** to create two jobs—unit tests and integration tests—from the shared mapping.
3. Create an anchor for a command list checking Node.js and npm versions, then use an alias in another job.
4. Add a job-specific variable and observe how directly declared keys override values in the merged mapping.
5. Create a separate included file, move an anchor to that file, and try referencing the alias from **.gitlab-ci.yml**. Use CI Lint to observe the scope error, then replace it with **extends** or **!reference** as appropriate.
6. Read the merged configuration and explain which source each job receives its image, before_script, variables, and script from.

## 10. Self-check

- [ ] I know that **&name** declares an anchor and **\*name** creates an alias.
- [ ] I can distinguish between a mapping alias and a sequence alias.
- [ ] I know **<<** is used to merge mappings and directly declared keys can override merged values.
- [ ] I understand mapping merge does not automatically deep-merge nested mappings.
- [ ] I know anchors are only valid within the same YAML document and cannot be used across included files.
- [ ] I can distinguish between anchors, aliases, hidden jobs, and **extends**.
- [ ] I have validated the configuration with CI Lint and verified behavior in a test pipeline.
