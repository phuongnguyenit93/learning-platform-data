# Limits of Sharing State Between script and after_script

In a GitLab CI job, `script` performs the main work such as installing dependencies, building, testing, or packaging. `after_script` runs post-processing commands after the main script section, typically used to collect diagnostics, clean up temporary files, or prepare reports. These two sections belong to the same job but do not share the same shell session.

This directly affects pipeline design: shell variables and working directory changes made in `script` do not automatically appear in `after_script`, whereas files written into the job's workspace remain readable in both sections. This lesson belongs to the **Jobs and Scripts** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, focusing on designing pipelines with `.gitlab-ci.yml` to automate building, testing, packaging, deploying, and safely managing outputs.

## Objectives

After this lesson, you will be able to:

- Describe the execution order of `before_script`, `script`, `after_script`, and the artifact/cache upload step.
- Explain why shell variables, shell functions, and the current directory are not shared from `script` to `after_script`.
- Use workspace files to pass data between the two sections of the same job.
- Understand the impact of errors in `script` and `after_script` on job status.
- Choose the appropriate mechanism when passing data to another job or storing build outputs.

## 1. Execution Lifecycle of a Job

At a high level, a GitLab CI job goes through the following steps:

1. The Runner prepares the environment and retrieves source code.
2. The Runner restores caches and downloads artifacts from prior jobs if configured.
3. Commands in `before_script` execute.
4. Commands in `script` execute.
5. Commands in `after_script` execute in a new shell context.
6. The Runner uploads artifacts and saves caches as configured for the job.
7. The Runner performs environment cleanup.

`before_script` and `script` are combined to run in the same shell context. Consequently, shell variables created in `before_script` can be used in `script`, and directory changes made in `before_script` remain in effect when `script` starts.

`after_script` runs in a separate shell context. GitLab initializes a new shell for this section and sets the working directory back to the project's default directory. Therefore, `after_script` does not continue the shell session that `script` just used.

Example configuration:

```yaml
build:
  stage: build
  image: alpine:3.21
  before_script:
    - export BUILD_KIND="release"
  script:
    - echo "Build kind: $BUILD_KIND"
    - mkdir -p output
    - printf '%s\n' "$CI_COMMIT_SHORT_SHA" > output/revision.txt
    - cd output
    - pwd
  after_script:
    - echo "Collecting post-job information"
    - pwd
    - cat output/revision.txt
  artifacts:
    paths:
      - output/revision.txt
```

In this example, `BUILD_KIND` is declared in `before_script`, so it can be used in `script`. The file `output/revision.txt` is written to the workspace and can be read by `after_script`. Running `pwd` in `after_script` prints the default project directory again, not the `output` directory that `script` changed into.

## 2. State That Is Not Shared

Because `after_script` runs in a new shell, changes that exist only in the memory of the `script` shell are lost when transitioning to `after_script`.

| State Created or Modified in `script` | Available in `after_script`? | Reason |
| --- | --- | --- |
| Assigned or `export`ed shell variables | No | The new shell does not inherit the environment created by the previous shell |
| Shell functions, aliases | No | Definitions exist only within the shell where they were declared |
| Current working directory after `cd` | No | `after_script` starts at the default project directory |
| Changes to shell options or traps | No | These belong to the previous shell process state |
| Files written in the job's workspace | Yes | Both sections operate on the same job workspace |
| Content modifications to files in the workspace | Yes | Files persist for the subsequent section to read or modify |

The following example illustrates the scope limit of shell variables:

```yaml
report:
  script:
    - export RELEASE_LABEL="v1.4.0"
    - echo "script sees: $RELEASE_LABEL"
  after_script:
    - echo "after_script sees: ${RELEASE_LABEL:-not-set}"
```

The first command prints `v1.4.0`. The command in `after_script` prints `not-set`, because `RELEASE_LABEL` was created in the `script` shell, not provided to the job as a CI/CD variable by GitLab.

If the same value is needed in both sections, declare it as a CI/CD variable at the project, group, instance level, or in the job configuration depending on its scope:

```yaml
report:
  variables:
    RELEASE_LABEL: "v1.4.0"
  script:
    - echo "script sees: $RELEASE_LABEL"
  after_script:
    - echo "after_script sees: $RELEASE_LABEL"
```

Variables injected by GitLab into the job environment are available in both `script` and `after_script`. Distinguish these from variables created via `export` while the script is running.

## 3. Sharing State via Files in the Workspace

When `after_script` needs results produced by `script`, the simplest and most inspectable approach is writing data to a file in the job's workspace. Use paths relative to the project directory or paths anchored at `$CI_PROJECT_DIR` to avoid depending on the current working directory.

Example: `script` creates a build metadata file, then `after_script` reads it and appends diagnostic details:

```yaml
package:
  stage: build
  image: alpine:3.21
  script:
    - mkdir -p .ci-state dist
    - printf 'commit=%s\n' "$CI_COMMIT_SHORT_SHA" > .ci-state/build.env
    - printf 'created_by=script\n' >> .ci-state/build.env
    - printf 'sample package\n' > dist/app.txt
  after_script:
    - echo "Build metadata created by script:"
    - cat .ci-state/build.env
    - printf 'post_processed=true\n' >> .ci-state/build.env
  artifacts:
    paths:
      - .ci-state/build.env
      - dist/app.txt
```

`after_script` can read `.ci-state/build.env` because the file was written in the workspace. It can then append lines to the file. Since artifact upload occurs after `after_script`, the artifact will contain the `post_processed=true` line as well.

When designing intermediate files, keep these points in mind:

- Create the directory before writing the file and use stable paths.
- Choose an easily parseable format such as JSON, dotenv, or clearly structured text.
- Check that the file exists before reading it, because `script` might stop before the file creation step.
- Do not write passwords, access tokens, private keys, or sensitive data into files that will be packaged as artifacts.
- Avoid placing temporary files inside directories collected as artifacts if those files should not be saved or shared.

Example checking for existence before reading:

```yaml
diagnostics:
  script:
    - mkdir -p .ci-state
    - printf 'ready\n' > .ci-state/result.txt
  after_script:
    - |
      if [ -f .ci-state/result.txt ]; then
        cat .ci-state/result.txt
      else
        echo "No result file was produced"
      fi
```

Checking whether the file exists before reading ensures post-processing can still run when an earlier command failed or the output file was not created.

## 4. `after_script` and Job Success/Failure Status

`after_script` is primarily intended for post-processing. Commands in this section run after `script`, even when a command in `script` causes the job to fail, as long as the runner can still execute post-processing and the job was not terminated in a way that skips this step.

A key point: a command failure in `after_script` does not change the exit code of `script` and does not automatically turn a job into `failed`. Therefore, do not place mandatory tests, quality verification, or release-gating decisions solely in `after_script`.

| `script` Result | `after_script` Result | Job Status |
| --- | --- | --- |
| Passed | Passed | Passed |
| Passed | Failed | Still Passed |
| Failed | Passed | Failed |
| Failed | Failed | Failed due to error in the main script |

If a post-processing condition must determine whether the job passes or fails, place that condition in `script` or create a dedicated verification job. `after_script` is better suited for logging, collecting information, cleaning temporary files, and tasks that should not override the primary outcome.

Unsuitable example:

```yaml
security_scan:
  script:
    - ./scan.sh --generate-report
  after_script:
    - ./check-policy.sh report.json
```

If `check-policy.sh` detects a violation and returns an error code, the job could still be marked passed because errors in `after_script` do not determine the job's outcome. Move the policy check into `script`:

```yaml
security_scan:
  script:
    - ./scan.sh --generate-report
    - ./check-policy.sh report.json
  after_script:
    - echo "Security scan finished; collecting diagnostics"
```

### Job Status Variable in `after_script`

GitLab provides the `CI_JOB_STATUS` variable to represent the job's status. In `after_script`, this variable can be used to record the status the job has at post-processing time:

```yaml
diagnostics:
  script:
    - ./run-checks.sh
  after_script:
    - echo "Job status during after_script: $CI_JOB_STATUS"
```

This variable is useful when writing logs or naming reports. Do not use it as a substitute for the exit code of a quality check; keep mandatory verification commands inside `script`.

## 5. `after_script` Runs Before Uploading Artifacts and Cache

Execution order matters when a job needs to collect files created during the build. GitLab runs `after_script` before the artifact and cache upload step. Consequently, files created or updated in `after_script` can still be included in artifacts if their paths match `artifacts:paths`.

```yaml
test:
  stage: test
  image: alpine:3.21
  script:
    - mkdir -p reports
    - echo "unit tests passed" > reports/summary.txt
  after_script:
    - echo "Collected after script" >> reports/summary.txt
  artifacts:
    when: always
    paths:
      - reports/summary.txt
    expire_in: 1 week
```

Here, the `reports/summary.txt` artifact contains both the content from `script` and the line appended by `after_script`. `when: always` instructs GitLab to attempt artifact upload regardless of whether the job passes or fails, insofar as the runner can still complete the job's final steps.

Do not confuse artifacts with caches:

| Mechanism | Primary Purpose | Example |
| --- | --- | --- |
| Artifact | Store job outputs for download or passing to downstream jobs | Build outputs, test reports, release packages |
| Cache | Reuse data across runs to reduce execution time | Dependency directories such as `.npm/` |

If data is an output that must be retained or handed off, use an artifact. If data merely speeds up subsequent runs, consider a cache. Both rely on file paths, so modifying files before the upload step can affect the stored contents.

## 6. When You Need to Pass Data to Another Job

A job's workspace is not a direct shared-state area across jobs. Another job may run on a different runner or host. To pass data to a subsequent job, declare artifacts and configure appropriate dependencies.

### Passing Output Files via Artifacts

```yaml
stages:
  - build
  - test

build_app:
  stage: build
  script:
    - mkdir -p dist
    - echo "compiled output" > dist/app.txt
  artifacts:
    paths:
      - dist/

test_app:
  stage: test
  script:
    - test -f dist/app.txt
    - cat dist/app.txt
```

By default, jobs in later stages download artifacts from earlier stages. When using `needs` or `dependencies`, explicitly configure which jobs receive artifacts rather than assuming all files are automatically available.

### Passing Variables via a Dotenv Report

If you need to share a few environment-variable values with a downstream job, you can generate a dotenv file and declare it under `artifacts:reports:dotenv`:

```yaml
stages:
  - prepare
  - deploy

prepare_release:
  stage: prepare
  script:
    - mkdir -p reports
    - printf 'RELEASE_VERSION=%s\n' "$CI_COMMIT_SHORT_SHA" > reports/release.env
  artifacts:
    reports:
      dotenv: reports/release.env

deploy_release:
  stage: deploy
  script:
    - echo "Deploying version $RELEASE_VERSION"
```

GitLab parses the uploaded dotenv file and injects valid variables into the downstream job's environment when artifacts are downloaded. The dotenv file must follow the dotenv format supported by GitLab; do not put secrets in this file because report contents are stored as artifacts and may be exposed to jobs that receive artifacts.

## 7. Limitations and Considerations When Using `after_script`

`after_script` is part of the job lifecycle, not a guaranteed cleanup mechanism under all failure modes. A job can be canceled, the runner can lose connectivity, or the job can time out before post-processing finishes. If you must guarantee resource closure within the same shell, consider using `trap` in the script while keeping `after_script` for appropriate post-processing tasks.

Commands in `after_script` have their own execution timeout depending on runner configuration and GitLab Runner version. If post-processing tasks are lengthy, review the job timeout and runner configuration to ensure enough time remains for this section and artifact upload.

Do not use `after_script` as the sole place to delete sensitive information under the assumption that cleanup commands will always run. A safer approach is never writing secrets to the workspace or logs, using CI/CD variables with appropriate permissions and scopes, restricting artifact access, and saving only necessary files.

## 8. Choosing the Right Sharing Mechanism

| Need | How to Implement |
| --- | --- |
| Share variables across `before_script` and `script` | Assign shell variables within the same shell context |
| Use a configuration value in both `script` and `after_script` | Declare a CI/CD variable at the appropriate scope |
| Pass results generated by `script` to `after_script` | Write a file in the job's workspace |
| Use results after the job finishes | Save files as artifacts |
| Pass environment variables to a later job | Dotenv report artifact |
| Reuse dependencies to speed up the pipeline | Cache |
| Run checks that determine whether a job passes or fails | Place the check command in `script` or a dedicated job |

Before adding variables or intermediate files, determine the lifespan of the data: one shell, one job, or multiple jobs. That scope dictates the appropriate mechanism and avoids relying on unshared state.

## Completion Checklist

- [ ] Can explain that `before_script` and `script` run in the same shell context, while `after_script` runs in a new shell.
- [ ] Understand that shell variables, aliases, functions, and the current directory from `script` are not automatically retained.
- [ ] Know that files in the workspace can be read and updated by `after_script`.
- [ ] Understand that errors in `after_script` do not change the job's success/failure status.
- [ ] Know that `after_script` runs before artifact and cache upload.
- [ ] Choose artifacts or dotenv reports when passing data to other jobs.
- [ ] Keep secrets out of logs, intermediate files, and unintended artifacts.

Once you understand this state-sharing boundary, you can design more predictable jobs: the main `script` takes responsibility for build and test results, while `after_script` performs post-processing based on the files and variables that GitLab actually provides in the new shell.
