# Committing Configuration and Observing the Created Pipeline

## Objectives

After this lesson, you can push `.gitlab-ci.yml` to GitLab in a commit, recognize when a pipeline is created, and find the right information to inspect that run. You can also distinguish between a pipeline that has not been created yet and a pipeline that exists with a job waiting for a runner.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`. Throughout the module, job, stage, rule, and runner configurations will be used to automate building, testing, packaging, and deployment; here, we focus on the first loop: committing the configuration, pushing to the repository, and observing the result GitLab generates.

## From Commit to Pipeline

When you create or edit `.gitlab-ci.yml` on your local machine, GitLab has not yet received that change. A commit sitting only in your local repository does not trigger GitLab to run a pipeline either. GitLab can process the change once the commit is pushed to the remote repository and the push event meets the pipeline trigger conditions.

The basic flow proceeds as follows:

1. You add `.gitlab-ci.yml` to the repository and verify the configuration.
2. You commit the change and push the commit to a branch on GitLab.
3. GitLab receives the push event and looks for the CI/CD configuration file at the path configured for the project. By default, this path is `.gitlab-ci.yml` at the repository root.
4. GitLab parses the configuration and applies pipeline creation conditions, such as `workflow: rules` and job `rules`.
5. If the configuration and conditions are valid, GitLab creates a pipeline associated with that commit. The jobs in the pipeline are then queued for runners to execute.

**A pipeline and a job are two distinct objects.** A pipeline represents a CI/CD run associated with a commit and a trigger source. A job is a specific task inside a pipeline. Therefore, a pipeline may already be created while a job remains waiting for a runner.

## Prepare a Minimal Configuration

At the root directory of the repository, create a file named exactly `.gitlab-ci.yml`. The example below declares one stage and one simple job:

    stages:
      - verify

    check-pipeline:
      stage: verify
      script:
        - echo "Pipeline created from commit $CI_COMMIT_SHORT_SHA"
        - echo "Current branch: $CI_COMMIT_REF_NAME"

In this configuration:

- `stages` declares the order of pipeline stages. The sample pipeline has only the `verify` stage.
- `check-pipeline` is the job name. This name will appear in the job list in the GitLab UI.
- `stage` places the job in the `verify` stage.
- `script` lists the commands the runner needs to execute.
- `CI_COMMIT_SHORT_SHA` and `CI_COMMIT_REF_NAME` are CI/CD variables provided by GitLab, showing the short commit SHA and the running branch or tag name, respectively.

The example uses only `echo` commands so you can easily recognize that the job ran and which commit triggered it. When the pipeline is created, a suitable runner still needs to be available to execute the job. If the project does not yet have an available runner, the job may remain in `pending` state even though the pipeline has appeared.

Before committing, inspect the file and the change contents. If the project has CI Lint or GitLab's Pipeline Editor, you can use configuration validation to catch YAML syntax errors and configuration issues before pushing.

    git status
    git diff -- .gitlab-ci.yml

## Commit and Push the Configuration

When the configuration is ready, commit the file and push the branch to GitLab. The following example uses the `main` branch:

    git add .gitlab-ci.yml
    git commit -m "Add first GitLab CI pipeline"
    git push -u origin main

If the repository uses a different branch name, replace `main` with that branch name. The `-u` option sets the upstream on the first push; if the branch already has an upstream, you usually only need to run `git push`.

After pushing, check the latest commit ID with `git log -1 --oneline` if needed. This commit ID helps you match your local change with the pipeline on GitLab. If you only ran `git commit` without pushing, push before looking for the pipeline in the GitLab UI.

## Find the Pipeline on GitLab

Open the project that received the commit and go to **Build > Pipelines**. In the pipeline list, locate the row with the branch and commit matching the push you just performed. Check the following details:

| Information | Meaning |
| --- | --- |
| Pipeline ID | Identifier of the pipeline run on the project. |
| Commit | Commit used by the pipeline; match this against the commit ID you just pushed. |
| Branch or tag | Branch or tag associated with the pipeline. |
| Source | Event that created the pipeline, such as `push` or `merge_request_event`. |
| Status | Current status of the pipeline. |

Click the pipeline ID to open its details page. The pipeline graph shows the configured stages and jobs. Select the `check-pipeline` job to view the execution log. If the job succeeds, the log displays the short commit SHA and branch name corresponding to the pipeline.

A normal push creates a pipeline with source `push` when the configuration allows this source. If the project enables merge request pipelines or has other source rules, the same change might relate to a different pipeline type. Check the **Source** field rather than relying solely on the branch name to determine how a pipeline was triggered.

## Read Pipeline and Job Statuses

The statuses help determine your next step:

| Status | How to interpret and what to check |
| --- | --- |
| `created` | The pipeline has been created; jobs are waiting to be processed. |
| `pending` | A job is waiting for a runner. Check whether a runner is active, permitted for the project, and has tags matching the job. |
| `running` | A runner is executing one or more jobs. Open the job to follow the log. |
| `success` | Required jobs completed successfully. Check the log to confirm expected commands ran. |
| `failed` | A job failed. Open the failed job, read the trace log, and find the command that returned a non-zero exit code or error message. |
| `canceled` | The pipeline or job was canceled. Check who or which process canceled it if investigation is needed. |
| `skipped` | A job or pipeline was skipped due to configuration conditions or control actions. Review `rules`, `workflow`, and the trigger context. |

Do not treat `pending` as proof that the configuration failed to create a pipeline. The pipeline already exists; a runner just has not picked up the job to run it yet. Conversely, if no pipeline is found for the commit, check the trigger step and pipeline creation conditions before inspecting runner logs.

## When You Push and See No Pipeline

Check these common causes in order:

1. **The commit was not pushed.** Confirm the commit exists on the remote and that you are viewing the right project and branch.
2. **Wrong filename or location.** By default, GitLab reads `.gitlab-ci.yml` at the repository root. If the project is configured to use a custom CI/CD configuration path, the file must be at that location.
3. **Invalid configuration.** Check YAML indentation, key names, job structure, and required fields. Use CI Lint to validate the configuration.
4. **Commit message requests skipping CI.** Markers like `[ci skip]` or `[skip ci]` in the commit message can cause the pipeline for that commit to be skipped.
5. **Pipeline creation conditions do not match.** `workflow: rules` can prevent a pipeline from being created for the current event. Job `rules` can also exclude jobs from the pipeline; if no matching jobs remain, the pipeline may not be created as expected.
6. **You are looking at the wrong pipeline type.** Check the branch, commit, and **Source** field. If checking a merge request pipeline, make sure the configuration and current event satisfy the conditions for that pipeline type.

If the pipeline appears but the job is `pending`, check the project's runners. A runner must be active, permitted to run jobs for the project, and satisfy any tags the job requires. If the job is `failed`, open the job to read the trace log; the overall status only indicates that an error occurred, whereas the log pinpoints the failing command or step.

## Verify a Pipeline Attached to a New Commit

After the first pipeline runs, edit a message line in `script`, such as changing the text in an `echo` command, then commit and push again. Open **Build > Pipelines** and confirm that a new pipeline is attached to the new commit ID. Open that pipeline to compare its commit, source, stage, and job log.

This exercise lets you verify the entire basic loop: edit configuration, commit, push, GitLab creates a pipeline, and a runner executes the job. Once you observe this loop, you have the foundation to add multiple stages, tests, artifacts, cache, rules, and deployment steps in subsequent lessons.

During practice, store only pipeline configuration and necessary source code in the repository. Do not write tokens, passwords, or access keys directly in `.gitlab-ci.yml` or `echo` commands; sensitive values must be managed using CI/CD variables with appropriate scope and access permissions.
