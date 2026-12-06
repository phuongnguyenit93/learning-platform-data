# Checking Syntax with CI Lint and the Pipeline Editor

A pipeline configuration file can look reasonable to the naked eye and still cause GitLab to reject pipeline creation. A single wrong indentation, a mismatched stage name, or a run rule that does not fit the event type can make a job disappear or prevent the pipeline from being created. Therefore, after writing or editing a GitLab CI/CD configuration, the team should validate the configuration before relying on real execution results.

GitLab provides CI Lint to analyze and validate CI/CD configurations. The Pipeline Editor helps edit the configuration file, view the configuration after merging `include` files, run CI Lint checks, and view the pipeline diagram. Combining these two tools helps developers catch errors early, understand why jobs appear or do not appear, and reduce trial-and-error cycles when building a first pipeline.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines using `.gitlab-ci.yml`. It focuses on checking syntax and configuration logic, using the Pipeline Editor, reading validation results, and understanding the limits of linting before running actual jobs.

## Learning Objectives

After this lesson, learners can:

- Explain which aspects of a GitLab CI/CD configuration CI Lint checks.
- Distinguish between YAML syntax errors, GitLab configuration errors, pipeline creation logic errors, and job execution errors.
- Use the Pipeline Editor to edit, validate, and visualize a pipeline.
- Read CI Lint results, locate the error, and fix the configuration based on its root cause.
- Check the impact of `workflow` rules, job `rules`, and `include` on the created pipeline.
- Choose the appropriate next verification step after the configuration passes CI Lint.

## Why Validate Configuration Before Running a Pipeline?

GitLab reads `.gitlab-ci.yml` to know how to construct a pipeline. This is structured configuration data, so even a minor mistake can prevent GitLab from understanding the author's intent.

Consider a scenario: a team adds a testing job to a pipeline. The job is placed in the `test` stage, but the `stages` list only declares `verify` and `package`. The YAML may still be syntactically valid, yet the GitLab configuration is invalid because the job references an undeclared stage. Another scenario is a completely valid configuration whose `rules` do not match the branch being tested, causing the job not to be added to the pipeline.

Four validation layers can be distinguished:

| Validation layer | Question to answer | Example errors |
|---|---|---|
| YAML syntax | Can the file be parsed into a valid YAML structure? | Wrong indentation, missing closing quote, ambiguous colon |
| GitLab CI/CD configuration | Are the keys and values supported by GitLab and placed in the right positions? | Job referencing an undeclared stage, invalid job structure |
| Pipeline creation logic | Given a specific event and ref, which pipeline and jobs will be created? | `workflow` rules exclude the entire pipeline, job `rules` do not match |
| Runtime execution | Can the Runner execute the script and complete the task? | Missing Runner, missing access permissions, failing build command |

CI Lint checks structure and configuration before running. When using pipeline creation simulation with an appropriate ref, the author can also verify the outcome of applying pipeline creation rules. This validation does not execute all build or test commands inside jobs, so an actual pipeline still needs to run after saving changes.

## What Is CI Lint?

CI Lint is GitLab's tool for checking CI/CD configuration. The tool parses YAML content and validates the configuration against the rules GitLab applies to pipelines. Results typically report whether the configuration is valid and provide error details so the author can locate what needs to be fixed.

When a configuration uses `include`, `extends`, or components assembled from multiple files, inspecting the configuration merged by GitLab helps uncover issues located outside the main file. Depending on how the tool is opened and the GitLab version, users can view the merged configuration or run pipeline creation simulation against a selected ref.

CI Lint is useful in the following cases:

- Just created a new `.gitlab-ci.yml` file and want to confirm its basic structure.
- Added or modified a job, `stage`, `rules`, `needs`, or `workflow`.
- Used `include` to reuse configuration from other files or templates.
- Investigating why GitLab reports an invalid configuration or fails to create a pipeline.
- Checking configuration before committing or opening a merge request.

CI Lint does not prove that an application builds successfully, that tests are correct, that a Runner is ready, or that credentials can be used. It verifies the configuration that GitLab can parse and turn into a pipeline under the checked context.

## Pipeline Editor and Its Workspace Areas

The Pipeline Editor is a tool in the GitLab project UI for working with CI/CD configuration. In many UI versions, it can be opened from **Build** and selecting **Pipeline editor**. Menu names or locations may vary depending on the GitLab version and UI configuration.

The Pipeline Editor typically provides the following workspace areas:

### Edit — editing the configuration

The Edit area displays the contents of `.gitlab-ci.yml`. Users can write or modify keys such as `stages`, `variables`, `workflow`, `include`, and jobs. The editor assists with YAML configuration; syntax highlighting or key suggestions depend on the GitLab version.

When editing directly in the UI, pay attention to editing the right project and branch. Changes only become part of the repository's configuration once saved or committed via the UI action. If working directly on the main branch, a configuration error can affect the entire team's pipeline; therefore, make changes on an appropriate branch and submit them through a merge request per project workflow.

### Validate — validating the configuration

The Validate area uses CI Lint to check the configuration. Users can run validation, read the status and error messages, and return to the editor to fix issues. If the tool provides an option to simulate pipeline creation, choose a ref reflecting the exact scenario you want to test, such as a development branch or the default branch.

Choosing the ref matters because `rules` expressions can depend on branch name, tag, pipeline type, or CI/CD variables. A configuration might create a pipeline for the default branch but not for a tag; simulation results must be interpreted in the exact selected context.

### Visualize — viewing the pipeline diagram

The Visualize area renders stages and jobs as a diagram so users can inspect the workflow structure. The diagram helps reveal stage ordering, jobs sitting within the same stage, and configured dependency relationships.

If a job does not appear, check whether the job is defined, whether the stage is valid, whether `rules` excludes the job from the pipeline, and whether `workflow` allows pipeline creation in that context. The diagram only illustrates the parsed structure; it does not prove that commands inside jobs will succeed.

### Merged configuration

A pipeline can pull configuration from multiple files via `include`, and then inherit or combine configuration using `extends` and YAML mechanisms. When a project uses split configurations, reading only the main `.gitlab-ci.yml` file may not be enough to understand the resulting job.

If the UI provides a feature to view merged YAML or full configuration, use it to inspect the content GitLab receives after processing all `include` and inheritance entries. This is a helpful way to identify which file a value came from and why a job has its final configuration. If an included file cannot be accessed or is referenced incorrectly, fix the include source or access permissions before continuing.

## Validation Workflow Using CI Lint

A validation workflow can follow these steps:

1. **Determine the change context.** Select the project, branch, and configuration file to inspect. Confirm that `.gitlab-ci.yml` sits at the path GitLab uses for the project's pipeline.
2. **Edit the configuration.** Open the Pipeline Editor or your code editor. Check YAML structure, job names, stages, rules, and references to other files.
3. **Run Validate.** Open the Validate area or CI Lint and run the check. Read the entire message, paying special attention to key names, job names, line numbers, or configuration snippets cited.
4. **Fix by root cause.** Return to Edit and fix the indicated error. Do not arbitrarily delete a key just to make the error disappear, because that key may be necessary for the workflow.
5. **Re-validate.** Run CI Lint after each set of edits until the configuration is accepted.
6. **Check pipeline creation logic.** If simulation is available, pick an appropriate ref and context to inspect which pipeline and jobs are created. Check `workflow` rules and each job's `rules`.
7. **Inspect the diagram.** Open Visualize to confirm stages, jobs, and dependency relationships match the intended design.
8. **Save and run a real pipeline.** Commit the change to an appropriate branch, then trigger the pipeline through the corresponding event such as push or merge request. Monitor logs and job statuses to verify runtime behavior.

This workflow separates configuration errors from execution environment errors. When CI Lint reports an error, fix the configuration first. When lint passes but a job fails, switch to reading logs and checking the Runner, script, environment variables, or dependent services.

## Sample Configuration for Validation

The configuration below illustrates a small three-stage pipeline. It can run in branch and merge request pipelines, provided the project has a suitable Runner that supports container images.

~~~yaml
stages:
  - validate
  - test
  - package

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'

validate_config:
  stage: validate
  image: alpine:3.20
  script:
    - echo "Configuration accepted"

unit_test:
  stage: test
  image: alpine:3.20
  script:
    - echo "Run unit tests"

package:
  stage: package
  image: alpine:3.20
  script:
    - mkdir -p dist
    - printf 'Sample build output\n' > dist/build.txt
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

You can use this example to observe the following parts:

- `stages` declares the order of the three stages: `validate`, `test`, and `package`.
- `workflow` rules determine which events create a pipeline. The first rule allows merge request pipelines; the second rule allows branch pipelines when the branch variable has a value.
- `validate_config`, `unit_test`, and `package` are three jobs. Each job references a declared stage.
- `image` chooses the container environment for the job. The Runner must support the corresponding executor and be able to pull the image.
- `artifacts` saves the `dist` directory created by the `package` job so users or subsequent jobs can use it within the configured retention period.

The `echo` commands in the example only demonstrate job structure; they do not perform real configuration checks or application tests. The `dist/build.txt` file is also just sample output. When using this in a project, replace the illustrative commands with your application's inspection tools, test commands, and packaging workflow.

After entering the configuration into the Pipeline Editor, run Validate. Once the configuration is accepted, check the diagram to confirm the three stages appear in order. Next, test with branch and merge request contexts if the tool supports simulation. In a tag context, the two `workflow` rules in the example do not allow pipeline creation because `CI_COMMIT_BRANCH` is not set for tag pipelines; this is intentional behavior for the sample configuration and must be changed if the project wants to release by tag.

## Identifying and Fixing Common Errors

### Invalid YAML

YAML uses spaces to represent structure. Indentation levels must be consistent; do not use tabs for indentation. A string containing a colon or special characters may need quotes to prevent YAML from misinterpreting it.

The example below has an error because the `script` command list is not placed at the right indentation level under the job:

~~~yaml
check:
  stage: validate
 script:
   - echo "Check configuration"
~~~

Corrected configuration:

~~~yaml
check:
  stage: validate
  script:
    - echo "Check configuration"
~~~

When CI Lint reports a YAML parsing error, inspect the indicated line and the lines immediately above it. The actual mistake sometimes sits in a quote or colon on the previous line, causing the parser to detect it only when reading the next line.

### Job references a non-existent stage

A job can have valid YAML syntax yet reference a stage not in the `stages` list. For example, a job is declared with stage `integration` while `stages` only contains `validate` and `test`. Add the missing stage if it is genuinely needed, or fix the job's stage to match the design.

If `stages` is not declared, GitLab uses its default stages. However, when a pipeline has multiple custom stages, declare them explicitly so readers understand the order and avoid referencing wrong names.

### Pipeline or job does not appear

When CI Lint accepts the configuration but the simulated pipeline lacks an expected job, inspect the control rules:

- `workflow` rules control overall pipeline creation. If no rule matches, the pipeline may not be created.
- Job `rules` control whether the job is included in the pipeline and the job's run attributes. If no rule matches, the job may be omitted.
- Expressions may depend on `CI_PIPELINE_SOURCE`, `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, or other variables. Each pipeline type has a different set of available variables.
- `changes` or `exists` conditions depend on the repository and comparison context. Simulate on the appropriate ref and verify the state of the relevant files.

Do not conclude `rules` is wrong just because a job does not appear in one simulation. First, confirm that the ref and pipeline type used by the tool match the scenario the project requires.

### Cannot load `include` configuration

If CI Lint reports that an included file cannot be found or accessed, check the path, project name, ref, filename, and read permissions. For includes from another project or external source, configuration validity also depends on whether that source exists and is accessible at validation time.

When using merged YAML, inspect the configuration after merging to confirm the final contents. If the include source varies by ref, ensure you are validating against the exact ref the real pipeline will use.

### Lint succeeds but job still fails

This group of errors occurs during runtime execution, such as:

- No Runner matches the job's tags or executor requirements.
- The Runner cannot pull the image or access the registry.
- A command in `script` returns a non-zero exit code.
- A CI/CD variable is not declared, is out of scope for the current branch, or is not provided to that pipeline.
- A token, password, or service access permission is invalid.
- A dependent service is not ready, or the execution environment lacks required tools.

In these cases, read the job log to identify the failing command and step. CI Lint does not execute scripts, does not verify that external services work, and does not test whether secret values can be used successfully.

## Safe Working Principles with Pipeline Editor and CI Lint

- Make changes on an appropriate branch, then use a merge request to review pipeline configuration just like other code changes.
- Run CI Lint after modifying key structures or rules, especially when adding `include`, `extends`, `rules`, `needs`, or `workflow`.
- Select the right ref and pipeline type when simulating. Validation results are only meaningful for the selected context.
- View merged YAML when configurations are split across multiple files to understand the final values and jobs.
- Never place passwords, tokens, private keys, or sensitive data directly inside configuration content used for linting. Manage secrets through CI/CD variables with appropriate scope and access permissions.
- After linting succeeds, still run an actual pipeline and check each job's log. Only runtime status shows that the Runner and commands worked in the project environment.
- Document helpful error messages in merge requests or team discussions so others understand why the configuration changed.

## Key Takeaways

- CI Lint validates GitLab CI/CD configuration and helps detect errors before running pipelines.
- Valid YAML does not guarantee valid GitLab configuration; valid configuration does not guarantee pipeline creation across all event types.
- The Pipeline Editor supports editing, validating, and visualizing pipelines; merged YAML helps inspect configurations assembled from multiple sources.
- `workflow` rules decide whether a pipeline is created; job `rules` decide whether a job is included in the pipeline.
- Pipeline creation simulation helps test conditions by ref, but does not execute job scripts.
- After linting passes, save the configuration, run a real pipeline, and check logs to verify Runners, scripts, variables, and dependent services.

## Self-Check Questions

1. Why can a YAML file be valid while CI Lint still reports an invalid GitLab CI/CD configuration?
2. How do CI Lint and running a real pipeline differ?
3. How do `workflow` rules and a job's `rules` differ in scope of impact?
4. A job does not appear in the pipeline diagram. Which conditions would you check before editing the configuration?
5. CI Lint succeeds, yet the deployment job fails due to a missing token. Why was this error not detected during the lint step?
