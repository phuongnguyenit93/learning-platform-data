# Creating `.gitlab-ci.yml` in the Repository

A GitLab CI/CD pipeline starts from a configuration stored alongside the project's source code. When a repository has a **.gitlab-ci.yml** file at its root directory and that file is pushed to GitLab, GitLab can read the configuration to create a pipeline, assign jobs to a GitLab Runner, and display results step by step.

In this lesson, you will create your first configuration file, declare stages and jobs, run a sample check, and then save the output of the packaging step as an artifact. After completing it, you will be able to read the pipeline structure and know where to check results when pushing a commit.

## 1. Identify the File's Location and Role

Create a file named exactly **.gitlab-ci.yml** at the root directory of the repository:

~~~
my-project/
├── .gitlab-ci.yml
├── README.md
├── src/
└── tests/
~~~

This is the YAML file that GitLab uses as the default entry point to find CI/CD configuration. The file must be committed and pushed to the GitLab repository so GitLab receives the configuration version corresponding to the commit. Because the filename begins with a dot, some file managers may hide it; enable showing hidden files if you do not see it.

In this first lesson, place the entire configuration in one file at the root directory so it is easy to observe. GitLab also supports splitting configurations into multiple files and loading them using the `include` mechanism, though that organization is better suited once a pipeline has many groups of tasks.

## 2. Understand the Minimal Pipeline Structure

A GitLab CI/CD configuration consists of the following main components:

| Component | Role |
|---|---|
| stages | Declares the order of pipeline stages, such as validation, testing, and packaging. |
| Job | A unit of work that GitLab can assign to a Runner to execute. Job names are chosen by the configuration author. |
| stage | Assigns a job to a stage declared in `stages`. |
| script | A list of shell commands that the Runner executes when running the job. This is a required part of a standard job. |
| image | Specifies the container environment used to run the job when the Runner uses an executor that supports images. |
| artifacts | Declares output files or directories to keep after the job completes. |

The most minimal example has one stage and one job:

~~~yaml
stages:
  - test

run_check:
  stage: test
  script:
    - echo "Pipeline started"
    - echo "Running check"
~~~

In this example, `run_check` is the job name. The job belongs to the `test` stage and runs two commands in `script`. YAML elements are indented with spaces; do not use tabs for indentation. Job names and stage names must be consistent between declaration and usage.

GitLab organizes pipelines by stage. Jobs in the same stage can run in parallel if enough suitable Runners are available. The next stage begins after all required jobs in the previous stage complete successfully. If a job fails, the pipeline usually stops at that stage and does not run subsequent stages.

## 3. Create the First Pipeline File

Open the repository locally, create the **.gitlab-ci.yml** file at the root directory, and add the following content:

~~~yaml
default:
  image: alpine:3.22

stages:
  - validate
  - test
  - package

variables:
  APP_NAME: "demo-app"

validate_config:
  stage: validate
  script:
    - test -f .gitlab-ci.yml
    - echo "Pipeline configuration file found"

sample_test:
  stage: test
  script:
    - |
      result=$((2 + 3))
      test "$result" -eq 5
      echo "Sample check succeeded"

package_demo:
  stage: package
  script:
    - mkdir -p dist
    - printf 'app=%s\ncommit=%s\npipeline=%s\n' "$APP_NAME" "$CI_COMMIT_SHORT_SHA" "$CI_PIPELINE_ID" > dist/build-info.txt
    - cat dist/build-info.txt
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

This is a demonstration pipeline for you to check how GitLab connects steps together. The calculation in the `sample_test` job is just a small shell check; when applying this to a real project, replace it with the test command of the language or framework your project uses.

### Reading the configuration from top to bottom

- **default.image** selects the Alpine image as the default environment for jobs that do not declare their own image. The Runner must use an executor that supports container images, such as Docker or Kubernetes. If the project's Runner does not support images, choose an image compatible with the Runner's environment or configure the corresponding executor.
- **stages** defines the order of three stages: `validate`, `test`, and `package`.
- **variables** declares the `APP_NAME` variable shared across jobs. GitLab also provides predefined variables such as `CI_COMMIT_SHORT_SHA` and `CI_PIPELINE_ID`, representing the short commit SHA and the current pipeline ID, respectively.
- **validate_config** checks that the configuration file is present in the job's working directory. The `test` command returns a non-zero exit code if the condition is false; GitLab marks the job as failed when a command in `script` fails.
- **sample_test** performs a small calculation and compares the result. The `|` block in YAML lets you write multiple lines of commands within a single `script` item.
- **package_demo** creates the `dist/` directory and writes commit and pipeline information into `build-info.txt`.
- **artifacts** tells GitLab to save the `dist/` directory after the job finishes. You can download the artifact from the job details page within the retention period declared by `expire_in`.

Commands in `script` run inside the Runner's environment. The pipeline only works when the project has an online Runner that is allowed to pick up the project's jobs and capable of running the environment requested by the configuration. If the Runner uses an executor that does not support container images, the job may fail to run with the `default.image` declaration above.

## 4. Check the Configuration Before Pushing

Before committing, verify the following points:

1. The filename is `.gitlab-ci.yml`, with the exact leading dot and extension.
2. The file is located at the root directory of the repository.
3. YAML uses space indentation, and nested levels are aligned properly.
4. Each job has a `script`; the job's `stage` value appears in the `stages` list.
5. The selected image is compatible with the Runner's executor.

You can use CI Lint or the Pipeline Editor in the GitLab UI to validate the syntax and structure of the configuration before running. Valid YAML only confirms that the configuration can be parsed; it does not guarantee that every command in a job will run successfully on the Runner.

## 5. Commit, Push, and Monitor the Pipeline

Add the configuration file to Git, commit, and push to the repository branch:

~~~bash
git add .gitlab-ci.yml
git commit -m "ci: add first GitLab pipeline"
git push
~~~

With a sample configuration that does not restrict trigger events using `workflow` or `rules`, pushing a commit normally creates a pipeline for the updated branch. GitLab reads the configuration associated with the commit, creates the jobs, and places them in a queue for a Runner to pick up and execute.

Open **CI/CD > Pipelines** in the project to view the new pipeline. Select the pipeline to see each stage, and select a job to read the command log. Once the pipeline succeeds, open the `package_demo` job and download the artifact if you want to inspect `dist/build-info.txt`.

Read the status in context:

- **Passed**: the required jobs in the pipeline completed successfully.
- **Failed**: a job returned an error. Open the log of the first failed job to find the failing command.
- **Pending**: the job is waiting for a Runner. Check whether a Runner is active, assigned to the project, and able to pick up jobs matching the configuration requirements.
- **Skipped**: the job was not run according to conditions or the current pipeline flow. With the basic example above, verify that the pushed configuration is on the exact commit you are viewing.

## 6. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No pipeline appears after push | File was not committed, wrong filename or location; trigger events are restricted by other configuration. | Check the file in the commit and view the pipeline history for the right branch. |
| GitLab reports invalid configuration | Invalid YAML syntax, incorrect indentation, or referencing a non-existent stage. | Run CI Lint and match stage names in each job. |
| Job stays in Pending state | No suitable Runner, or Runner is busy/inactive. | Check Runner status, job pickup permissions, and executor. |
| Job fails immediately on run | Image could not be pulled, command does not exist, or command returned a non-zero exit code. | Read the log from the start to the error line; check the image and execution environment. |
| Artifact not found | The artifact path did not exist in the working directory when the job finished, or the artifact expired. | Check the log for file creation, relative paths in `paths`, and `expire_in`. |

When fixing errors, modify the file, commit, and push again. Each new commit lets you correlate a configuration version with its corresponding pipeline, making it easy to identify which change fixed or caused an error.

## 7. Practice Exercise

Starting from the sample pipeline, complete the following tasks:

1. Change `APP_NAME` to your application name and observe the new value in the artifact.
2. Replace the sample calculation with your project's actual test command. Intentionally introduce a failing test to observe the job status and log, then fix it.
3. Add a source code formatting check command to the `validate` stage if your project has a lint tool.
4. Open the artifact of the packaging job and confirm the file was generated from the right commit.

After practicing, you should be able to explain why `stages` defines the order, `script` holds the executed commands, the Runner is the component that executes jobs, and `artifacts` preserves output for inspection or for passing to subsequent steps.

## 8. Self-Check

- [ ] I created `.gitlab-ci.yml` at the root directory and committed the file to the repository.
- [ ] I can distinguish between a stage and a job.
- [ ] I know each job runs the commands in `script` on a GitLab Runner.
- [ ] I understand that `image` must be compatible with the Runner's executor.
- [ ] I pushed a commit and found the pipeline in the GitLab UI.
- [ ] I know how to open job logs and download artifacts from the packaging job.

A good first pipeline should be short, readable, and produce verifiable results. As the project grows, you can add real build and test commands, job run conditions, cache, secrets management, and deployment steps according to your software delivery workflow.
