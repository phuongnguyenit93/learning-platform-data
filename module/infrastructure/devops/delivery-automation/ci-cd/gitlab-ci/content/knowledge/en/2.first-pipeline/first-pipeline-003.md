# Defining the First Job with `script` and `stage`

In GitLab CI/CD, a pipeline is created from the configuration in `.gitlab-ci.yml`. This file describes what tasks need to run, the order of stages, and the commands to execute. The basic unit of work is a **job**. To create your first job, place the job name at the top level of the YAML, declare `script` containing the commands to run, and use `stage` to specify which stage the job belongs to.

This lesson builds a simple job, walks through the job's YAML structure, and follows the job as GitLab Runner executes it. This serves as the foundation for expanding a pipeline into build, test, packaging, and software deployment steps.

## 1. Distinguish Pipeline, Stage, and Job

These three concepts describe three different levels of a CI/CD workflow:

- **Pipeline** is an entire CI/CD run created by GitLab for an event or a manual run. A pipeline contains one or more jobs.
- **Stage** is a logical phase in a pipeline, such as `build`, `test`, or `deploy`. The list of stages defines the overall order in which groups of jobs are executed.
- **Job** is a specific unit of work, such as compiling source code, running tests, or checking formatting. GitLab schedules jobs and assigns them to a suitable GitLab Runner.

A pipeline can have multiple stages; each stage can contain multiple jobs. By default, jobs in the same stage can run in parallel. GitLab moves to the next stage after the required jobs in the current stage finish successfully. The `needs` mechanism can define dependency relationships and change scheduling behavior, though it is not needed for a first job.

For example, an application's pipeline may go through three stages:

1. `build`: compile or package the application.
2. `test`: run tests to detect errors.
3. `deploy`: deliver the tested version to the target environment.

Within each stage, you can split work into multiple smaller jobs. Splitting work this way makes it easier to track logs, statuses, and failure causes for each individual task.

## 2. Create the First Job in `.gitlab-ci.yml`

GitLab reads pipeline configuration from `.gitlab-ci.yml` at the root directory of the repository. Create this file if the project does not have one yet, then add the following content:

```yaml
stages:
  - verify

hello-ci:
  stage: verify
  script:
    - echo "Hello from GitLab CI/CD"
    - echo "First job executed"
```

The configuration above declares one stage named `verify` and one job named `hello-ci`.

### `stages`: declaring the order of stages

`stages` is a list at the top level of the YAML file. Stages are executed in the order they appear in the list. In the example, the pipeline has only one stage, `verify`, matching the goal of testing a first job.

When a project does not declare `stages`, GitLab uses a default stage list consisting of `.pre`, `build`, `test`, `deploy`, and `.post`. A job that does not declare `stage` is placed in the default `test` stage. When declaring a custom `stages` list, ensure every `stage` value used by jobs exists in that list.

### `hello-ci`: the job name

`hello-ci` is the name of the job. This name is a YAML key at the top level, at the same level as `stages`; it is not an attribute nested inside another `job` block. Choose a name that describes the action, such as `lint-source`, `compile-app`, or `run-unit-tests`, so readers can easily understand the job's purpose in the GitLab UI.

Do not name a job using reserved top-level configuration keywords in GitLab, such as `stages`, `variables`, `workflow`, `include`, or `default`.

### `stage`: assigning a job to a stage

The `stage` attribute sits inside the job's configuration. The value `verify` tells GitLab that the `hello-ci` job belongs to the `verify` stage declared at the top of the file.

If `stage` is omitted, GitLab defaults to placing the job in `test`. If you specify a stage that is not in the project's declared `stages` list, the pipeline configuration will be invalid. Therefore, verify that the stage names in both places match.

### `script`: the job's commands

`script` specifies the commands that the Runner executes when running the job. The usual value is a list of strings, where each item is a command:

```yaml
script:
  - echo "Starting check"
  - echo "Check completed"
```

`script` can also be a multi-line YAML string. However, for beginners, a list of commands is usually easier to read and makes it easier to pinpoint which command failed.

Commands run inside the Runner's execution environment. This environment depends on the Runner's executor and operating system, so shell syntax or available tools may vary across projects. For example, `echo` is commonly available across popular shells, whereas file check commands or environment variable syntax may depend on the OS.

Normally, a command finishing with exit code `0` is considered successful; a non-zero exit code signals an error and can cause the job to fail. When a job fails, open the job log to see which command ran last and the error message returned by the Runner.

## 3. Expand to a Multi-Stage Pipeline

After understanding a single job, you can add a second job to see how stages control execution order. The example below simulates a preparation step and a verification step:

```yaml
stages:
  - build
  - test

prepare-demo:
  stage: build
  script:
    - echo "Preparing build step"

check-demo:
  stage: test
  script:
    - echo "Running test step after build"
```

GitLab executes `prepare-demo` in the `build` stage first. Once the `build` stage completes according to the pipeline's success rules, GitLab starts the `test` stage and runs `check-demo`. In this example, each stage has only one job, making the order easy to observe. If a stage has multiple jobs, those jobs can run in parallel when available Runners meet the requirements.

Two jobs in two different stages do not automatically share a filesystem or process state. When one job produces files needed by another job, the pipeline must configure an appropriate data-passing mechanism, usually `artifacts` or `cache` depending on the purpose. That topic will be covered in the dedicated lesson on storing outputs and caching.

## 4. Role of GitLab Runner

The `.gitlab-ci.yml` file describes the work; GitLab Runner is the component that picks up the job and executes the commands in `script`. When a pipeline is created, GitLab queues the job and searches for a Runner that satisfies the job's conditions.

In the first example, the job does not declare `tags`, so an active Runner permitted to pick up untagged jobs is required. If the project only has Runners requiring specific tags, the job must declare matching tags or an administrator needs to adjust the Runner configuration. When no matching Runner is available, the job typically stays in `pending` state even if the YAML configuration is valid.

The Runner executes the job using its configured executor, such as shell or Docker. The executor determines the environment, operating system, and available tools for running commands. Because of this, a job that succeeds on a Linux Runner may not run as-is on a Windows Runner if `script` uses OS-specific commands.

## 5. Save the Configuration and Observe the First Run

After creating `.gitlab-ci.yml`, save the file to the repository, commit, and push to GitLab:

```bash
git add .gitlab-ci.yml
git commit -m "Add first GitLab CI job"
git push
```

When the project allows pipeline creation on push events and no other rules exclude that branch, GitLab reads the configuration file and creates a pipeline. In the project UI, open **Build > Pipelines** (the menu name may vary slightly depending on the UI version) to view the new pipeline. Select the pipeline and open the `hello-ci` job to view its status and log.

Common statuses include:

| Status | Meaning |
| --- | --- |
| `pending` | The job is waiting for a matching Runner to pick it up. |
| `running` | The Runner is executing the commands in `script`. |
| `passed` | The job completed successfully. |
| `failed` | An error occurred during execution, or a command returned a non-zero exit code. |
| `canceled` | The job was canceled before completion. |
| `skipped` | The job was not executed due to conditions or pipeline configuration. |

If no pipeline appears, verify that the file is at the repository root and has been pushed; also review CI/CD settings and pipeline creation rules. If the pipeline appears but the job is `pending`, check the Runner. If the job is `failed`, read the log to identify the failing command and fix `script` or the execution environment accordingly.

## 6. Common Configuration Mistakes

- **Incorrect YAML indentation:** `stage` and `script` must be nested inside the job; commands must be nested inside the `script` list. YAML uses spaces to represent structure; do not use tabs for indentation.
- **Mismatched stage declaration:** a job's `stage` value must exist in the custom `stages` list.
- **Placing `stages` inside a job:** `stages` is a top-level configuration, at the same level as job names.
- **Missing `script` or valid execution configuration:** a standard job must declare `script` so the Runner knows which commands to run.
- **Using commands unavailable in the Runner environment:** check the executor, operating system, and tools installed on the Runner.
- **No matching Runner:** check the Runner's status, Runner usage permissions, and job tags if any are set.

You can validate the configuration before pushing using CI Lint in GitLab. CI Lint helps catch syntax errors and several configuration issues; a successful lint does not guarantee that every command in `script` will succeed on the actual Runner.

## 7. Practice

Create `.gitlab-ci.yml` with only one stage `verify` and the job `hello-ci` as shown in section 2. Push the change to a branch with pipelines enabled, then open the job log and confirm that both messages appear.

Next, try renaming the job to `check-pipeline`, changing its stage to `test`, and updating the `stages` list accordingly. Run the pipeline again to observe that the job name displayed in the UI changes, while how GitLab groups and executes jobs still depends on `stage`.

Finally, try adding a command that intentionally returns a non-zero exit code in `script`, run the pipeline, and examine the job status and log. After observing, remove the failing command to restore the job to passing. This practice helps connect command results with the job statuses displayed by GitLab.
