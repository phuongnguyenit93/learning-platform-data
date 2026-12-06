# Running Pipelines from the User Interface

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module provides hands-on guidance on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate safe software delivery workflows.

GitLab CI/CD can automatically create pipelines on events such as pushes, merge requests, or schedules. In certain situations, users need to proactively start a pipeline—for example, re-running a test suite on a branch, verifying a fix before merging, or requesting a deployment to an environment within granted permissions. The GitLab UI provides functionality to create a new pipeline, choose a ref, and pass input parameters for that run.

After this lesson, learners can trigger a pipeline from the project UI, select an appropriate branch or tag, distinguish pipeline inputs from CI/CD variables, explain the `CI_PIPELINE_SOURCE=web` value, and diagnose cases where a pipeline is not created or does not run jobs as expected.

## 1. Starting a pipeline from the GitLab UI

In the project, open **Build > Pipelines**, then select **New pipeline** or the **Run pipeline** button depending on the GitLab version and UI layout. GitLab displays a form to select a ref and enter parameters if the project configuration allows it.

Basic workflow:

1. Open the exact project where you want to run the pipeline.
2. Go to **Build > Pipelines** and open the new pipeline creation form.
3. Select the branch or tag to run. This ref determines the repository version and the `.gitlab-ci.yml` file used to create the pipeline.
4. If the project declares pipeline inputs, fill in the required values. If pipeline variables are permitted, enter the variable names and values to pass.
5. Double-check the ref and parameters, then select **Run pipeline** to create the pipeline.
6. Open the newly created pipeline and monitor job statuses, logs, artifacts, and results.

Section names and button locations may vary by GitLab version or UI configuration. Confirm the project and ref before launching, especially when the pipeline contains deployment jobs or operates on shared environments.

### Choosing a branch or tag

The ref is the branch or tag on which the pipeline will run. GitLab uses the repository contents at that ref, including `.gitlab-ci.yml`. Therefore, if a branch does not yet contain the latest pipeline configuration, the pipeline will run using the configuration currently present on that branch.

- Choose a development branch when you want to verify unreleased changes.
- Choose the default branch when you want to run the project's main integration workflow.
- Choose a tag when you want to verify or process a marked version.

Do not confuse a ref with a deployment environment. Selecting the `main` branch does not automatically mean jobs will deploy to production; deployment still depends on `rules`, variables, environments, permissions, and scripts in the configuration.

## 2. What happens after clicking Run pipeline?

When the user submits the form, GitLab creates a new pipeline based on the selected ref and valid parameters. A pipeline initiated from the UI has the `web` source, represented by the predefined variable `CI_PIPELINE_SOURCE`.

GitLab reads the CI/CD configuration at the ref, evaluates `workflow:rules` to decide whether to create the pipeline, and then determines jobs based on `rules`, stages, and dependencies. Eligible jobs are queued; a suitable GitLab Runner picks them up and executes them.

```mermaid
flowchart TD
    A[User opens New pipeline] --> B[Select branch or tag]
    B --> C[Enter inputs or variables if any]
    C --> D[Click Run pipeline]
    D --> E[GitLab creates pipeline with source web]
    E --> F[Read .gitlab-ci.yml at ref]
    F --> G{workflow:rules allows?}
    G -- No --> H[Pipeline is not created]
    G -- Yes --> I[Evaluate rules for each job]
    I --> J[Queue eligible jobs]
    J --> K[Suitable runner picks up and runs jobs]
    K --> L[Monitor status, logs, and artifacts]
```

`CI_PIPELINE_SOURCE` helps configurations distinguish trigger sources:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never

show-pipeline-source:
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Ref: $CI_COMMIT_REF_NAME"
```

This example allows pipeline creation from the UI, merge requests, and pushes. Other sources are blocked by the final rule. In real-world configurations, arrange `workflow:rules` to fit project policies and avoid unintended duplicate pipelines.

## 3. Pipeline inputs and CI/CD variables on the form

When running a pipeline from the UI, users can supply parameters. Two common mechanisms are pipeline inputs and pipeline variables. Both help customize a run, but they differ in declaration and control.

### Pipeline inputs

Pipeline inputs are declared in the CI/CD configuration using `spec:inputs`. They describe the values a launcher is permitted to choose, optionally with types, default values, or option lists. When a project supports inputs in the UI, GitLab renders the corresponding fields for the user to fill in when creating a pipeline.

Example:

```yaml
spec:
  inputs:
    target_environment:
      description: "Environment to test"
      options:
        - staging
        - production
      default: staging
---

deploy-preview:
  script:
    - echo "Target: $[[ inputs.target_environment ]]"
    - ./deploy.sh "$[[ inputs.target_environment ]]"
```

The `spec:inputs` section declares a selection with two allowed values. If the user does not change it, the default value is `staging`. The expression `$[[ inputs.target_environment ]]` is substituted by GitLab when processing the pipeline configuration. Because the options are constrained, a user cannot enter an arbitrary value outside the `options` list for this input.

Inputs are well-suited for parameters with clear semantics that must be validated before pipeline creation, such as target environment, release version, or test mode. Only declare choices that users are permitted to request; inputs do not replace role-based permissions for environments.

### Pipeline variables

Pipeline variables are key/value pairs passed when creating a pipeline. For example, a form might allow entering `RUN_INTEGRATION_TESTS=true`, which a job then uses in `rules` or scripts.

```yaml
integration-tests:
  rules:
    - if: '$RUN_INTEGRATION_TESTS == "true"'
    - when: never
  script:
    - ./tests/integration.sh
```

If the user passes `RUN_INTEGRATION_TESTS=true` from the form, the job is created according to the rule above. If it is omitted or has a value other than `true`, the final rule excludes the job from the pipeline.

Pipeline variables are generally more flexible than inputs, but their values are primarily strings and must be validated in configuration. Allowing users to pass variables may be restricted by project/group/instance settings, including the minimum role required to provide pipeline variables. If the form does not allow entering variables or GitLab rejects pipeline creation, check this policy and the user's permissions.

| Characteristic | Pipeline inputs | Pipeline variables |
| --- | --- | --- |
| Declaration | `spec:inputs` in CI/CD configuration | CI/CD variables or values passed at pipeline creation |
| Purpose | Named parameters with clear descriptions and input rules | Flexible environment values for jobs and configuration |
| Value validation | Can be restricted by type, options, regex, or supported input rules | Must be validated in configuration/scripts and comply with variable policies |
| Reference syntax | `$[[ inputs.name ]]` in configuration | `$NAME` in scripts and variable-supported locations |
| Best suited for | Controlled choices such as environment or run mode | Compatible configurations, operational parameters, and CI/CD variables |

When designing new pipelines, prefer inputs for parameters users need to select at pipeline creation time if the GitLab instance supports them. Use variables for environment configuration and compatible CI/CD integrations. Never enter secrets into the form as a way of sharing credentials.

## 4. Controlling UI-triggered pipelines with rules

A pipeline created from the UI has `CI_PIPELINE_SOURCE=web`. You can use this value to control pipeline creation or job creation.

Example of creating a manual-verification job only from the UI:

```yaml
manual-validation:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - when: never
  script:
    - ./scripts/validate-release.sh
```

The job appears only in pipelines started from the UI. Push or merge request pipelines will not include this job. Pipeline source conditions are useful when dedicated verification actions are needed, but they should not be used as the sole protection mechanism for production.

`workflow:rules` and job `rules` have different scopes:

- `workflow:rules` decides whether the pipeline is created. If no rule permits it, GitLab may refuse to create the pipeline even though the user clicked Run pipeline.
- Job `rules` decides whether the job is added to the pipeline and which attributes apply to that job. A pipeline can be created successfully while certain jobs do not appear.

For example, allowing UI pipeline creation only from the default branch:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

deploy-check:
  script:
    - ./scripts/check-deploy.sh
```

This condition allows the `web` source only when the ref is the default branch. When a user selects another branch or a tag, the pipeline is not created under these rules. If the project needs to allow release tags, add a tag condition explicitly.

## 5. Distinguishing Run pipeline from running a manual job

In GitLab, there are two UI actions that are easy to confuse:

**Run pipeline / New pipeline** creates a new pipeline. GitLab reads `.gitlab-ci.yml` at the selected ref, evaluates `workflow:rules`, creates jobs, and launches the pipeline with source `web`.

**Play job** runs a job that is in a `manual` state inside an already existing pipeline. This action continues the current pipeline and does not create a new pipeline. For example:

```yaml
deploy-staging:
  stage: deploy
  when: manual
  script:
    - ./deploy.sh staging
```

The `deploy-staging` job appears as a manual action. An authorized user can click the Play button to request execution of the job. The pipeline remains the original pipeline; the pipeline source does not change to `web` simply because a user clicked Play on a job.

| Action | Result | Context |
| --- | --- | --- |
| New pipeline / Run pipeline | Creates a new pipeline | Select a ref and provide inputs/variables when allowed |
| Play on a manual job | Runs a waiting job in the current pipeline | Continues an already created workflow |
| Retry job | Re-executes a job that already ran | Creates a new attempt of the job in the existing pipeline |
| Retry pipeline | UI action option on an existing pipeline depending on GitLab UI | Not equivalent to selecting a ref and creating a new pipeline from the Run pipeline form |

Clarify your objective before acting: if you need to re-run the entire workflow on a new ref or set of parameters, create a new pipeline; if you only need to approve a waiting step, click Play on the manual job.

## 6. Access permissions and safety when running pipelines

Not every project user can run every pipeline or pass every type of variable. Allowed actions depend on roles, project permissions, ref protection status, pipeline variable policies, and environment protection settings.

Points to verify:

1. **Pipeline creation permission:** the user must have appropriate permissions in the project. If the New pipeline button is missing or you cannot launch a pipeline, check your role and project status.
2. **Protected branch/tag:** pipelines on protected refs can receive protected variables and protected runners according to GitLab policy. Selecting an unprotected ref may make these secrets unavailable.
3. **Variable-passing permissions:** a project or group may enforce a minimum role allowed to supply pipeline variables. Do not lower this restriction merely for convenience if variables can affect deployments or security.
4. **Secrets:** do not enter passwords, tokens, or private keys into regular variable fields. Manage secrets in organization-approved CI/CD variables or a secret manager with appropriate protected and scope settings.
5. **Input values:** validate branches, environments, versions, and paths before using them in shell commands. Do not concatenate untrusted data into shell commands without proper validation and quoting.
6. **Deployment jobs:** restrict who can run production jobs, and use protected environments and approvals if the workflow requires them. `CI_PIPELINE_SOURCE=web` only identifies the source; it does not prove the user is authorized to deploy.

`masked` values help limit secrets from appearing verbatim in logs, but they do not prevent scripts from reading and exfiltrating them or transforming them before logging. Access controls and pipeline code trustworthiness remain critical layers of defense.

## 7. Monitoring a newly launched pipeline

After clicking Run pipeline, GitLab navigates to the pipeline details page or displays the new pipeline in the list. Check:

- **Ref and commit:** confirm the pipeline is running on the expected branch/tag and commit.
- **Pipeline source:** inspect `CI_PIPELINE_SOURCE` in job logs or pipeline details; for a UI-created pipeline, the value is `web`.
- **Created jobs:** if a job is missing, check `workflow:rules`, `rules`, legacy `only/except`, and variable conditions.
- **Job status:** `pending` usually indicates no runner has picked up the job yet; `running` indicates execution is underway; `failed` requires checking the failing step's log.
- **Artifacts and reports:** open the relevant job to check saved artifacts, test reports, and logs.
- **Manual jobs:** if a job is waiting for action, verify the target environment and permissions before clicking Play.

A simple diagnostic job can print non-sensitive context:

```yaml
show-run-context:
  script:
    - echo "Source: $CI_PIPELINE_SOURCE"
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Commit: $CI_COMMIT_SHA"
    - echo "User: $GITLAB_USER_LOGIN"
```

Do not print the entire environment using `env` or `printenv` in pipelines with secrets, because the output can expose credentials or sensitive data.

## 8. Common errors when running from the UI

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| New pipeline button not visible | Insufficient permissions, inactive project, or menu location varies by version | Check your role and open the Pipelines section in the project |
| Clicked Run pipeline but no pipeline created | `workflow:rules` blocked the `web` source, invalid ref, or invalid CI configuration | Check GitLab error messages, CI Lint, and workflow conditions |
| Pipeline created successfully but jobs are missing | Job `rules` do not match the ref, source, or variables | Check `CI_PIPELINE_SOURCE`, ref, and rule ordering |
| Cannot enter pipeline variables | Minimum role policy or pipeline variables restricted | Check CI/CD variable settings and user permissions |
| Input rejects a value | Value does not match declared type, options, or rules | Choose a valid value or update the input declaration per approved requirements |
| Deployment job cannot see secret | Ref is not protected, variable scope mismatch, or job is not in an allowed environment | Check protected ref, protected variable, and environment scope |
| Job stays `pending` after pipeline creation | No matching runner, runners are busy, or missing tags | Check runners, tags, runner status, and concurrency |
| Clicked Play but pipeline source did not change | Play only runs a manual job within the existing pipeline | Create a new pipeline from the UI if you need source `web` or different ref/inputs |

When troubleshooting, distinguish three stages: **pipeline initialization**, **job list generation**, and **job execution**. Errors in the first stage usually involve refs, permissions, inputs, or `workflow:rules`; missing jobs usually involve `rules`; jobs that appear but do not run usually involve runners or dependency states.

## 9. Operational takeaways

- New pipeline / Run pipeline creates a new pipeline from the project UI; selecting the ref determines the configuration and source code version.
- Pipelines started from the UI have `CI_PIPELINE_SOURCE=web`.
- Pipeline inputs provide structured parameters with value constraints; pipeline variables provide more flexible CI/CD values governed by permission policies.
- `workflow:rules` determines whether a pipeline is created; job `rules` determines which jobs appear.
- Play runs a manual job in the current pipeline and does not create a new pipeline.
- Protect secrets using CI/CD variables/secrets, protected refs, environment scopes, and appropriate permissions; do not use the `web` source as an authorization mechanism.
- After running, verify the ref, commit, pipeline source, jobs, runner, logs, and artifacts.

Running pipelines from the UI is useful when you need to proactively test a ref or request a parameterized workflow. When pipeline sources, inputs, permissions, and job conditions are clearly configured, manual execution remains repeatable, controllable, and aligned with safe software delivery practices.
