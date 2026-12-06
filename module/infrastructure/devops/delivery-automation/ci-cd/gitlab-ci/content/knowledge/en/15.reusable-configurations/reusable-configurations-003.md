# Using !reference to Reuse Specific Configuration Sections

In a CI/CD module, multiple jobs often need the same set of environment preparation commands, execution rules, or configuration variables. If these YAML snippets are copied into every job, updating a shared step may require edits in many places. GitLab supports the custom YAML tag **!reference** to select a declared configuration section and insert it where needed.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners design pipelines with **.gitlab-ci.yml**, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. **!reference** helps organize shared configuration snippets, keep jobs consistent, and reduce errors when workflows change. This lesson focuses on reference syntax, usage with scripts, rules, variables, and included files, along with limitations to check.

## 1. What problem does !reference solve?

Suppose multiple Node.js jobs all need to:

1. Check the Node version.
2. Install dependencies with npm ci.
3. Prepare a test configuration file.
4. Run each job's specific command.

If each job redeclares the first three steps on its own, the configuration repeats itself:

~~~yaml
test_api:
  stage: test
  script:
    - node --version
    - npm ci
    - ./scripts/prepare-test-env.sh
    - npm run test:api

test_web:
  stage: test
  script:
    - node --version
    - npm ci
    - ./scripts/prepare-test-env.sh
    - npm run test:web
~~~

When changing how dependencies are installed or how the environment is prepared, both jobs must be edited. With many components, repetition easily leads to unintended behavioral differences across jobs.

You can move the common part into a hidden job or shared configuration section, then use **!reference** to pull in the exact keyword needed:

~~~yaml
.node_setup:
  before_script:
    - node --version
    - npm ci
    - ./scripts/prepare-test-env.sh

test_api:
  stage: test
  before_script:
    - !reference [.node_setup, before_script]
  script:
    - npm run test:api

test_web:
  stage: test
  before_script:
    - !reference [.node_setup, before_script]
  script:
    - npm run test:web
~~~

.node_setup is a hidden job because its name begins with a dot. GitLab does not create a standalone runnable job for this configuration. Other jobs select its before_script section using **!reference**, while keeping their own scripts.

**!reference** is a GitLab CI/CD custom YAML tag. It allows selecting configuration from other job sections and reusing it elsewhere in the merged configuration.

## 2. Syntax and reference paths

General syntax:

~~~yaml
!reference [<section-name>, <keyword>, <subkey>, ...]
~~~

The path is a list of elements:

- The first element identifies the job or section containing the source configuration.
- The next element identifies the keyword, such as script, rules, variables, or after_script.
- Subsequent elements traverse deeper into nested structures to select a specific value.

Example referencing an entire command list:

~~~yaml
.shared_setup:
  before_script:
    - echo "Prepare environment"
    - ./scripts/setup.sh

test:
  before_script:
    - !reference [.shared_setup, before_script]
  script:
    - ./scripts/test.sh
~~~

Example referencing a specific variable inside a map:

~~~yaml
.shared_variables:
  variables:
    API_URL: "https://api.example.test"
    TEST_TIMEOUT: "60"

test_api:
  variables:
    API_URL: !reference [.shared_variables, variables, API_URL]
  script:
    - ./scripts/test-api.sh
~~~

In the second example, the job only pulls the value of API_URL from the shared section. TEST_TIMEOUT is not automatically included in the job because the reference path selects only one value.

The path must point to a section and keyword that actually exist in the merged configuration. A wrong job name, wrong keyword, or wrong subkey can prevent GitLab from parsing the pipeline.

## 3. Reusing before_script, script, and after_script

Common command blocks are typically placed in before_script, script, or after_script.

- **before_script** prepares the environment before the main commands.
- **script** performs the main work of the job.
- **after_script** runs cleanup commands after the script section, including in some cases when the job has failed or been canceled depending on Runner behavior.

Example:

~~~yaml
.common_commands:
  before_script:
    - node --version
    - npm ci
  script:
    - npm run lint
  after_script:
    - ./scripts/cleanup-temp-files.sh

lint_api:
  stage: test
  before_script:
    - !reference [.common_commands, before_script]
    - ./scripts/prepare-api-test.sh
  script:
    - !reference [.common_commands, script]
    - npm run lint:api
  after_script:
    - !reference [.common_commands, after_script]
~~~

The lint_api job executes the common preparation, adds an API-specific step, runs the common lint command, and then runs the specialized lint. Cleanup is pulled from the shared section.

When adding custom commands, place references and new commands in the desired order. For example, if a job needs to set an environment variable before installing dependencies, add that command before the before_script reference. If extra checks need to run after common linting, place those commands after the reference in script.

Do not assume after_script runs in the same shell process as script. The Runner may launch it in a separate shell, so shell variables assigned in script do not necessarily persist into after_script. Use files, artifacts, or appropriate CI/CD variables to pass data between the two sections.

## 4. Reusing rules across multiple jobs

A group of jobs often shares the same run conditions, such as:

- Not running in scheduled pipelines.
- Running on the default branch.
- Running in merge request pipelines.
- Running only when changes occur in a directory.

You can store the rule list in a separate section:

~~~yaml
.default_branch_rules:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

test_api:
  stage: test
  rules:
    - !reference [.default_branch_rules, rules]
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/test-api.sh

test_web:
  stage: test
  rules:
    - !reference [.default_branch_rules, rules]
  script:
    - ./scripts/test-web.sh
~~~

The test_api job uses the shared rules and adds a condition for merge requests. The test_web job uses only the shared rules.

**Rule order matters greatly.** GitLab evaluates rules from top to bottom and stops at the first match. In the example, the rule excluding scheduled pipelines precedes the default branch rule. If a broad rule is placed at the top, subsequent rules may never be evaluated.

You can reference a rule list directly if the source section is an array:

~~~yaml
.rules_for_release:
  - if: '$CI_COMMIT_TAG'
  - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

publish:
  stage: deploy
  rules:
    - !reference [.rules_for_release]
  script:
    - ./scripts/publish.sh
~~~

This style is useful when the source section contains only a rule list without wrapping it inside a rules keyword. Choose one consistent structure in the repository so readers know what reference path to expect.

## 5. Combining multiple configuration arrays

Multiple **!reference** tags can be used in a single list to combine configuration blocks. GitLab supports this for arrays such as rules, script, and stages.

Example combining rules for staging and production environments:

~~~yaml
.rules_staging:
  - if: '$CI_COMMIT_BRANCH =~ /^staging-/'
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

.rules_production:
  - if: '$CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/'

deploy:
  stage: deploy
  rules:
    - !reference [.rules_staging]
    - !reference [.rules_production]
  script:
    - ./scripts/deploy.sh
~~~

The job's rule list is built from elements of both sections. Reference order determines evaluation order. Therefore, inspect the condition and when clause of each rule to avoid an earlier rule capturing cases meant for later rules.

A stage list can also be reused:

~~~yaml
.common_stages:
  - validate
  - build
  - test

stages:
  - !reference [.common_stages]
  - package
  - deploy
~~~

When combining arrays, the data type must match the target keyword. Do not place a list where a scalar or map is required. GitLab may report a validation error such as **config should be an array of** if a reference is placed with the wrong type or uses array merging where the keyword does not support it.

## 6. Reusing variables and nested values

**!reference** can select either an entire variables map or an individual variable. This is useful when multiple jobs need the same non-sensitive configuration, such as test service URLs, test mode flags, or output directory names.

Reusing an entire map:

~~~yaml
.test_variables:
  variables:
    APP_ENV: "test"
    API_BASE_URL: "https://api.test.example"
    LOG_LEVEL: "info"

api_test:
  variables: !reference [.test_variables, variables]
  script:
    - ./scripts/test-api.sh
~~~

Reusing a single value and assigning a new name:

~~~yaml
.shared_values:
  variables:
    API_BASE_URL: "https://api.test.example"

contract_test:
  variables:
    CONTRACT_TARGET: !reference [.shared_values, variables, API_BASE_URL]
  script:
    - ./scripts/contract-test.sh "$CONTRACT_TARGET"
~~~

A reference path can traverse multiple keys to retrieve a specific value. However, keeping the structure simple helps reviewers easily locate the source and understand inherited values.

Do not store secrets such as tokens or passwords in YAML sections merely to reuse them with **!reference**. Values in a repository can be viewed by anyone with source code read access. Use protected CI/CD variables or external secrets systems for sensitive data.

## 7. Using !reference with included configurations

A major advantage of **!reference** is its ability to reference sections located in YAML files loaded via include. YAML anchors only work in the file where they are declared, whereas **!reference** can select configuration from included files after GitLab merges the configuration.

Suppose a repository has two files:

~~~text
.gitlab-ci.yml
ci/
└── common.yml
~~~

In ci/common.yml, define the shared snippets:

~~~yaml
.shared_node_setup:
  before_script:
    - node --version
    - npm ci

.shared_node_cleanup:
  after_script:
    - ./scripts/remove-test-temp.sh

.shared_test_rules:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

In .gitlab-ci.yml, load the file and reference the sections:

~~~yaml
include:
  - local: "/ci/common.yml"

stages:
  - test

api_test:
  stage: test
  before_script:
    - !reference [.shared_node_setup, before_script]
  script:
    - npm run test:api
  after_script:
    - !reference [.shared_node_cleanup, after_script]
  rules:
    - !reference [.shared_test_rules, rules]

web_test:
  stage: test
  before_script:
    - !reference [.shared_node_setup, before_script]
  script:
    - npm run test:web
  after_script:
    - !reference [.shared_node_cleanup, after_script]
  rules:
    - !reference [.shared_test_rules, rules]
~~~

GitLab loads the included files and merges them with the main configuration. Once merged, jobs can reference sections in the included files. Shared sections do not become standalone runnable jobs if their names start with a dot.

When referencing from an included file, ensure that:

- The include path is correct and the pipeline triggerer has read access to the source file.
- Section and keyword names in **!reference** match the loaded configuration.
- If multiple files define the same job or section name, you understand how GitLab merges and overrides configuration.
- The ref of an included project is controlled; for shared templates, pin versions using an appropriate tag or commit SHA rather than depending on a continuously changing branch.

Do not use **!reference** as a complete substitute for designing a template interface. If users need to pass typed parameters, default values, or validated choices, CI/CD inputs may be more appropriate.

## 8. Nesting and multi-level references

GitLab supports nesting **!reference** inside script, before_script, and after_script sections up to 10 levels deep. This allows breaking steps into small groups and combining them into a larger workflow.

Example:

~~~yaml
.snippets:
  install:
    - npm ci
  verify:
    - !reference [.snippets, install]
    - npm run lint
  test:
    - !reference [.snippets, verify]
    - npm test

full_check:
  script:
    - !reference [.snippets, test]
~~~

The full_check job runs dependency installation, linting, and testing. Each section describes one level of work that can be reused in other jobs.

Nesting reduces repetition, but too many levels make tracing the actual commands harder. Limit nesting depth to what reviewers can follow quickly; use section names that express intent, such as .node_install, .run_unit_tests, or .cleanup_workspace.

The 10-level limit is documented by GitLab for script, before_script, and after_script. Do not assume this limit applies to every other keyword or YAML structure.

## 9. Comparing !reference, YAML anchors, and extends

GitLab offers multiple configuration reuse mechanisms. Choosing the right tool keeps configurations readable and maintainable.

| Mechanism | How it works | Scope and strengths |
| --- | --- | --- |
| YAML anchors (&, *, <<) | Name a YAML node and use an alias or merge key | Single-file reuse; concise for local hashes or arrays. |
| extends | Job inherits configuration from one or more jobs/templates | Works across included files; deep-merges hashes but does not merge arrays. |
| !reference | Select a keyword or nested value from another section | Can reference included files; useful when extracting a specific part or combining arrays. |
| CI/CD inputs | Pass typed values into reusable configuration | Suits templates needing parameters, defaults, options, or validation. |

For example, extends fits when a job wants to inherit a base configuration:

~~~yaml
.base_test:
  image: node:22
  before_script:
    - npm ci
  variables:
    NODE_ENV: "test"

api_test:
  extends: .base_test
  script:
    - npm run test:api
~~~

GitLab performs a reverse deep merge for hashes when using extends, whereas arrays such as script, rules, or tags are not automatically concatenated; a child job's array can replace the inherited array. If you need to pull part of an array and append custom elements, **!reference** is usually more suitable.

YAML anchors are convenient when the entire configuration resides in a single file. When reusing configuration across included files, use **!reference** or extends.

Practical selection rules:

- Use extends when you want to inherit a job template and leverage hash merging.
- Use YAML anchors when the configuration is in one file and simple aliases or merge keys suffice.
- Use **!reference** when you need to pick a keyword, nested value, or combine arrays from other sections, especially across included files.
- Use CI/CD inputs when a template requires caller-supplied parameters with type/value validation.

## 10. Limitations when combining with CI/CD inputs

**!reference** and CI/CD inputs have different processing orders, so they cannot be mixed arbitrarily.

Do not place an input inside a **!reference** path:

~~~yaml
# Not supported
script:
  - !reference [.settings, "$[[ inputs.script_key ]]"]
~~~

The **!reference** path is read when YAML is parsed, before inputs are interpolated. GitLab treats `$[[ inputs.script_key ]]` as literal text in the path and fails to find a matching key.

Also do not use **!reference** as an input value:

~~~yaml
# Not supported
spec:
  inputs:
    shared-script:
      default: !reference [.shared, script]
~~~

The **!reference** tag is processed after the input interpolation stage, so it cannot be used this way. If you need to pass a list of settings into a template via an input, use an array input and pass valid YAML values per CI/CD inputs rules; if you need internal reuse within the merged configuration, use **!reference**.

When a template needs both fixed shared parts and customizable parameters, the two mechanisms can be combined in independent positions: use **!reference** for well-defined internal snippets and inputs for values callers need to pass in. Do not nest this tag inside an input value or reference path.

## 11. Workflow for designing shared sections

Before creating a section for **!reference**, identify which configuration parts truly repeat and where customization is needed.

1. **Find repeated parts:** such as dependency installation, tool verification, run rules, or cleanup.
2. **Choose the target keyword:** determine whether the configuration belongs in script, before_script, rules, variables, or another keyword.
3. **Name sections clearly:** use hidden sections like .node_setup, .release_rules, or .shared_variables.
4. **Choose file scope:** keep in the main file if used by only one repository; place in an included file if multiple jobs or projects share it.
5. **Reference matching types:** array into an array position, map into a map position, scalar into a scalar position.
6. **Check ordering:** especially for rules, before_script, and script.
7. **Inspect the expanded configuration:** use Pipeline Editor to inspect content after GitLab resolves include, extends, and **!reference**.
8. **Validate before pushing:** run CI Lint or Pipeline Editor to catch invalid paths, malformed structures, and invalid keywords.

A shared section should be small and have a focused purpose. If a section holds too many commands or unrelated settings, each job may end up referencing something complex and hard to understand.

## 12. Comprehensive example: sharing setup, rules, and cleanup

Suppose a repository has an API and a frontend. Both jobs need Node.js setup, should not run in scheduled pipelines, should run on merge requests or the default branch, and should clean up a temporary directory afterward.

File ci/common.yml:

~~~yaml
.node_setup:
  before_script:
    - node --version
    - npm ci

.node_cleanup:
  after_script:
    - rm -rf .tmp/test-data

.shared_test_rules:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

File .gitlab-ci.yml:

~~~yaml
include:
  - local: "/ci/common.yml"

stages:
  - test

api_test:
  stage: test
  before_script:
    - !reference [.node_setup, before_script]
    - mkdir -p .tmp/test-data
  script:
    - npm run test:api
  after_script:
    - !reference [.node_cleanup, after_script]
  rules:
    - !reference [.shared_test_rules, rules]

web_test:
  stage: test
  before_script:
    - !reference [.node_setup, before_script]
    - mkdir -p .tmp/test-data
  script:
    - npm run test:web
  after_script:
    - !reference [.node_cleanup, after_script]
  rules:
    - !reference [.shared_test_rules, rules]
~~~

Result:

- Both jobs use the same setup and cleanup workflow.
- The first rule excludes scheduled pipelines.
- Merge request pipelines include the jobs.
- Default branch pipelines include the jobs.
- If setup or run conditions need to change, only the section in ci/common.yml needs editing.
- Specific test scripts for API and frontend remain in their respective jobs.

In practice, if setup diverges by component, create separate sections for API and frontend rather than adding hard-to-read conditionals into one shared section. The goal is to share what is genuinely identical while keeping each job's specific behavior clear.

## 13. Troubleshooting common issues

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Pipeline reports reference not found | Wrong section name, keyword, or subkey | Check the **!reference** path and source configuration after includes are merged. |
| YAML editor marks !reference as invalid | The editor's YAML schema does not recognize the custom tag | Configure custom tags in the editor or use Pipeline Editor/CI Lint to validate. |
| Reports config should be an array of | An array reference was placed into a keyword expecting another type or merged in an unsupported position | Check the data type expected by the target keyword; only combine arrays where supported. |
| Commands repeat or run out of order | Referencing multiple sections or misplacing custom commands | Inspect the expanded list and reorder accordingly. |
| Later rules are never evaluated | An earlier rule already matched | Check rule order; remember the first matching rule decides. |
| Cannot reference a section in an included file | The included file was not loaded or the path/branch/ref is wrong | Check include, access permissions, and merged configuration. |
| Input does not work inside reference path | !reference does not support inputs inside paths | Use a static path or design the template with CI/CD inputs in a supported way. |
| Nesting too deep | Exceeded the 10-level limit in script/before_script/after_script | Reduce nesting levels, merge sections, or reorganize shared snippets. |
| Full configuration shows nested dashes | How arrays render after expanding references | Inspect the expanded configuration and CI Lint; nested dashes can be normal rendering. |

In Pipeline Editor, the **Full configuration** tab displays the configuration after GitLab expands include, extends, YAML anchors, and **!reference**. You can use this tab to trace the exact commands each job receives. If an external YAML editor flags the custom tag as an error, that alone does not mean the pipeline is broken; validate using GitLab's tools.

## 14. Pre-use checklist for !reference

- [ ] Source section has a clear name and exists in the merged configuration.
- [ ] Reference path points to the exact job/section, keyword, and subkey.
- [ ] Data type of the referenced content matches the target location.
- [ ] Arrays for rules, script, or stages are combined with valid structure and order.
- [ ] Shared rules are placed before/after in the desired precedence order.
- [ ] Sections in included files are loaded and readable by the pipeline triggerer.
- [ ] YAML anchors are not used to reference across included files.
- [ ] Inputs are not used inside reference paths, and **!reference** is not used as an input value.
- [ ] Nested references in script/before_script/after_script do not exceed 10 levels.
- [ ] Secrets are not placed directly in shared repository sections.
- [ ] Inspected Full configuration to verify the expanded configuration.
- [ ] Ran CI Lint or Pipeline Editor before pushing changes.

## 15. References

- [Optimize GitLab CI/CD configuration files](https://docs.gitlab.com/ci/yaml/yaml_optimization/) — YAML anchors, extends, **!reference**, nested references, and IDE configuration.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — examples of reusing rules with **!reference**.
- [CI/CD inputs](https://docs.gitlab.com/ci/inputs/) — typed inputs, array inputs, and limitations when combined with **!reference**.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — keyword syntax in .gitlab-ci.yml.
- [Pipeline editor](https://docs.gitlab.com/ci/pipeline_editor/) — viewing the full configuration after expanding reuse mechanisms.
