# Trigger jobs and how to launch downstream pipelines

This lesson belongs to the **Child Pipelines** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

When a repository contains multiple components, a single pipeline can become long and difficult to maintain. GitLab allows a job to launch a downstream pipeline using the `trigger` keyword. With child pipelines, the parent pipeline selects another configuration file within the same project or a configuration generated at runtime, and instructs GitLab to create a child pipeline to handle part of the workload. This structure helps split pipelines by component, job group, or change conditions while preserving the relationship between parent and child pipelines.

## 1. What is a trigger job?

A trigger job is a job that uses the `trigger` keyword to instruct GitLab to create a downstream pipeline. For child pipelines, the trigger job selects the configuration using `trigger:include`. A trigger job does not run `script` like a standard job; GitLab processes the trigger configuration and creates the child pipeline.

The parent pipeline is called the *parent pipeline*. A pipeline created from a trigger job within the same project is called a *child pipeline*. GitLab displays this relationship in the pipeline graph so users can open the child pipeline from the trigger job.

A minimal trigger job:

```yaml
stages:
  - test
  - child

run_service_tests:
  stage: child
  trigger:
    include:
      - local: 'services/payment/.gitlab-ci.yml'
```

When the `run_service_tests` job executes, GitLab reads `services/payment/.gitlab-ci.yml` and creates a child pipeline from that configuration. The selected file must exist in the repository and ref that the parent pipeline is using. Trigger jobs do not need `script` or a Runner to execute commands; GitLab orchestrates pipeline creation.

## 2. Child pipelines and multi-project pipelines

GitLab has two common types of downstream pipelines. Both are launched by trigger jobs, but how their configurations and project scopes are defined differs:

| Aspect | Child pipeline | Multi-project pipeline |
| --- | --- | --- |
| How triggered | `trigger:include` | `trigger:project` |
| Execution project | Same project as parent pipeline | A different project |
| Ref and commit | Uses parent pipeline's ref and commit SHA | Uses the ref specified for the downstream project |
| Pipeline source (`CI_PIPELINE_SOURCE`) | `parent_pipeline` | `pipeline` |
| Common goal | Split a monorepo pipeline by service, module, or task group | Coordinate builds/deployments across multiple projects or repositories |

Example of a multi-project trigger:

```yaml
deploy_platform:
  stage: deploy
  trigger:
    project: platform/deployment
    branch: main
```

This example creates a pipeline in the `platform/deployment` project on the `main` branch. It is not a child pipeline; it is a multi-project downstream pipeline. The user or token initiating the pipeline must have appropriate permissions in the target project.

In this lesson, the focus is on child pipelines created from configuration files specified in `trigger:include`.

## 3. Launching a child pipeline from a static configuration file

The simplest approach is to store the child pipeline configuration in the repository. The parent pipeline can invoke that file using `include:local`:

```yaml
# Parent pipeline .gitlab-ci.yml
stages:
  - build
  - child

build_payment:
  stage: build
  script:
    - ./services/payment/build.sh

payment_child:
  stage: child
  trigger:
    include:
      - local: 'services/payment/child-pipeline.yml'
    strategy: depend
```

The `services/payment/child-pipeline.yml` file contains the child pipeline's jobs:

```yaml
# services/payment/child-pipeline.yml
stages:
  - test
  - package

payment_tests:
  stage: test
  script:
    - cd services/payment
    - ./test.sh

payment_package:
  stage: package
  script:
    - cd services/payment
    - ./package.sh
```

`include:local` keeps the child pipeline configuration versioned alongside the source code. When the parent runs on a branch or tag, the local file is fetched from the corresponding ref. Consequently, source code changes and child pipeline changes can be reviewed in the same merge request.

A child pipeline can declare `stages`, `workflow:rules`, `variables`, `default`, `include`, and jobs like an independent pipeline configuration. Jobs in the child pipeline have their own Runner lifecycle; they do not share the existing workspace of the trigger job.

## 4. Selecting child pipeline configuration from a project or template

In addition to local files, `trigger:include` can fetch configuration from another project or a supported GitLab template.

Example fetching a configuration file from a CI template project:

```yaml
run_shared_child:
  stage: child
  trigger:
    include:
      - project: platform/ci-templates
        ref: v2.4.0
        file: '/child-pipelines/java-library.yml'
    strategy: depend
```

Field meanings:

- `project`: path to the project containing the configuration file.
- `ref`: branch, tag, or commit GitLab uses to retrieve the file. Pin to a reviewed release tag or commit SHA to prevent unexpected template changes.
- `file`: path to the configuration file within the specified project.

The child pipeline is still created in the parent pipeline's project; the project named in `include:project` is only where the configuration file is stored. Ensure the template project is accessible and the file exists at the selected ref.

If using `include:template`, choose a GitLab template suited to the child pipeline's purpose and verify that the template is supported in your GitLab version.

## 5. Waiting for child pipeline completion with `strategy`

By default, a trigger job can finish as soon as GitLab creates the downstream pipeline. When the parent pipeline needs to reflect the execution outcome of the child pipeline, configure a strategy.

```yaml
run_tests_child:
  stage: child
  trigger:
    include:
      - local: 'ci/child-tests.yml'
    strategy: depend
```

With `strategy: depend`, the trigger job waits for the downstream pipeline to finish and receives a status dependent on the downstream outcome. If the child pipeline fails, the trigger job can fail and cause the parent pipeline to fail following normal stage flow.

In newer GitLab versions that support `strategy: mirror` (introduced in GitLab 18.2), `mirror` is the recommended choice when you want the trigger job status to accurately mirror the downstream pipeline status. If the project needs compatibility with older GitLab versions, check support before using it; `depend` remains commonly used in compatibility-oriented configurations.

Choose a strategy based on your goal:

- No need to wait for downstream results: the default behavior can be used.
- Parent pipeline needs to wait for the child pipeline and aggregate status: use `depend` or `mirror` according to your GitLab version.
- Parent pipeline must only turn green when child tasks meet conditions: do not let the trigger job finish early with the default behavior.

## 6. Passing variables from parent pipeline to child pipeline

A trigger job can declare `variables` to pass values to the child pipeline. Example:

```yaml
run_component_pipeline:
  stage: child
  variables:
    COMPONENT_NAME: payment
    DEPLOY_ENVIRONMENT: staging
  trigger:
    include:
      - local: 'ci/component-pipeline.yml'
    strategy: depend
```

Jobs in the child pipeline can use `COMPONENT_NAME` and `DEPLOY_ENVIRONMENT` as environment variables:

```yaml
component_tests:
  script:
    - echo "Testing ${COMPONENT_NAME}"
    - ./scripts/test-component.sh "$COMPONENT_NAME"
```

GitLab also provides `trigger:forward` to control variable forwarding:

```yaml
run_component_pipeline:
  stage: child
  variables:
    COMPONENT_NAME: payment
  trigger:
    include:
      - local: 'ci/component-pipeline.yml'
    strategy: depend
    forward:
      yaml_variables: true
      pipeline_variables: false
```

Two common options:

- `yaml_variables`: forwards variables declared in the parent pipeline's YAML configuration; defaults to `true`.
- `pipeline_variables`: forwards variables passed when starting the parent pipeline, such as via the UI or API; defaults to `false`.

Forwarded variables become pipeline variables downstream and carry high precedence. If the child pipeline declares a variable with the same name, the forwarded value can override the value in the child configuration. Therefore, use clear variable names, pass only necessary data, and avoid sending unnecessary secrets.

Do not use pipeline variables to pass passwords, private keys, or tokens simply because a trigger job can forward them. For secrets, use protected CI/CD variables or a secret manager, restricting permissions and allowed refs.

## 7. Conditional child pipeline creation with `rules`

A trigger job is a job in the parent pipeline, so `rules` can be used to decide when to create a child pipeline. For example, a monorepo runs the payment child pipeline only when files belonging to that service change:

```yaml
payment_child:
  stage: child
  rules:
    - changes:
        - services/payment/**
        - libs/payment-contract/**
  trigger:
    include:
      - local: 'services/payment/child-pipeline.yml'
    strategy: depend
```

If changes only touch another service, the `payment_child` trigger job may not be added to the pipeline. This reduces unnecessary child pipelines and Runner jobs.

Conditions can also target branches or pipeline sources:

```yaml
release_child:
  stage: child
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  trigger:
    include:
      - local: 'ci/release-child.yml'
    strategy: depend
```

In this example, the release child pipeline is only created from a protected tag. Check both the trigger job's rules and `workflow:rules` in the child config to avoid creating a trigger job whose child pipeline is filtered out by workflow rules.

## 8. `CI_PIPELINE_SOURCE` in child pipelines

An important detail when writing `rules` in a child pipeline is that `CI_PIPELINE_SOURCE` differs from the parent pipeline:

| Pipeline type | `CI_PIPELINE_SOURCE` value |
| --- | --- |
| Parent pipeline from push | `push` |
| Parent pipeline from merge request | `merge_request_event` |
| Child pipeline | `parent_pipeline` |
| Multi-project downstream pipeline | `pipeline` |

Thus, a child pipeline does not have `CI_PIPELINE_SOURCE=merge_request_event`, even when the parent pipeline was created from a merge request. If a child job needs to know whether the parent pipeline originated from a merge request, it can inspect merge request variables passed into the child, such as `CI_MERGE_REQUEST_ID`:

```yaml
mr_component_checks:
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
  script:
    - ./scripts/check-merge-request.sh
```

To detect a child pipeline in general, use:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
```

Do not copy `CI_PIPELINE_SOURCE == "merge_request_event"` verbatim from parent to child expecting it to match. Choose variables suited to the context the job needs to evaluate.

## 9. Creating dynamic child pipelines from job-generated configuration files

In large monorepos or multi-component systems, the list of child jobs may depend on source code analysis results. GitLab supports dynamic child pipelines: a job generates a YAML configuration file, saves it as an artifact, and a trigger job uses that artifact as the child pipeline configuration.

Example:

```yaml
stages:
  - prepare
  - child

generate_child_config:
  stage: prepare
  script:
    - ./scripts/detect-components.sh > generated-child.yml
    - ./scripts/validate-generated-config.sh generated-child.yml
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 day

run_generated_child:
  stage: child
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
```

Execution flow:

1. `generate_child_config` analyzes the repository and generates `generated-child.yml`.
2. The job validates that the generated file has valid syntax and content, then uploads it as an artifact.
3. `run_generated_child` instructs GitLab to fetch the artifact produced by `generate_child_config`.
4. GitLab parses the YAML file inside the artifact and creates a child pipeline from that configuration.

The job name in the `job` attribute must match the job producing the artifact. The path in `artifact` is the file path stored in the artifact; the GitLab server uses this path when loading the configuration. There is no need to download the file into the trigger job's workspace.

Dynamic child pipelines are helpful when generating jobs per changed service, selected module, or target environment. However, the generated YAML file determines which commands run. Do not place arbitrary content from issues, merge requests, or untrusted inputs directly into YAML. Validate/escape data, allow only component names from a predefined list, review the generator script, and validate the configuration before uploading the artifact.

## 10. Passing artifacts from parent to child

A child pipeline shares the commit and ref related to the parent pipeline, but it has its own workspace. Files created in a parent job do not automatically appear in the child's workspace. If a child needs artifacts from the parent, how to download them must be declared explicitly.

For a job in a child pipeline, GitLab supports `needs:pipeline:job` to download artifacts from a successful job in a pipeline within the same hierarchy. The parent can pass the pipeline ID to the child:

```yaml
build_parent:
  stage: build
  script:
    - ./scripts/build-shared.sh
  artifacts:
    paths:
      - shared-output/

run_child:
  stage: child
  variables:
    PARENT_PIPELINE_ID: $CI_PIPELINE_ID
  trigger:
    include:
      - local: 'ci/consume-parent-artifact.yml'
    strategy: depend
```

In the child config:

```yaml
consume_shared_output:
  stage: test
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build_parent
  script:
    - ./scripts/test-shared-output.sh shared-output/
```

The `build_parent` job must finish successfully and have artifacts. The child receives the parent ID via a variable and requests the artifact from the right job. Ensure the ID is passed properly, the job name matches, and the source job saved the artifacts.

If artifacts from the parent are not needed, the child pipeline can check out the same commit and build its own work. Weigh rebuild cost against artifact transfer; do not use cache as a mechanism to guarantee passing exact binaries between two pipelines.

## 11. Organizing monorepos with multiple child pipelines

A monorepo can contain multiple services or libraries. The parent pipeline analyzes changes and creates the corresponding trigger jobs:

```yaml
stages:
  - validate
  - components

validate_repository:
  stage: validate
  script:
    - ./scripts/validate-repository.sh

payment_pipeline:
  stage: components
  rules:
    - changes:
        - services/payment/**
        - libs/payment-contract/**
  trigger:
    include:
      - local: 'services/payment/child-pipeline.yml'
    strategy: depend

catalog_pipeline:
  stage: components
  rules:
    - changes:
        - services/catalog/**
        - libs/catalog-contract/**
  trigger:
    include:
      - local: 'services/catalog/child-pipeline.yml'
    strategy: depend
```

If only payment changes, GitLab creates the payment child pipeline; if catalog changes, the catalog child pipeline is created. If both change, both trigger jobs can run in the `components` stage in parallel depending on Runner resources.

This split allows each service to maintain its own stages, tests, and artifacts. The parent pipeline still provides a single aggregation point to inspect the status of all changes. Put shared configuration into versioned templates or include files to avoid excessive YAML duplication across child pipelines.

## 12. Common errors when triggering child pipelines

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Trigger job reports child config not found | Wrong local path, file absent on current ref, or wrong artifact/job name | Check the path, branch/tag, and the job name producing the artifact |
| Trigger job succeeds but parent does not wait for child tests | No downstream waiting strategy configured | Use `depend` or `mirror` depending on GitLab version |
| Child pipeline is not created | Trigger job filtered out by `rules` or parent pipeline created no job | Check `rules`, `workflow:rules`, and the pipeline graph |
| Child pipeline rejected by workflow | `workflow:rules` in child does not allow `parent_pipeline` source | Add the appropriate condition for the child pipeline |
| Merge request rule in child does not match | Child has `CI_PIPELINE_SOURCE=parent_pipeline` | Use MR variables like `CI_MERGE_REQUEST_ID` to detect MR context |
| Child cannot see files created by parent | Workspaces between the two pipelines are not shared automatically | Save artifacts in parent and use `needs:pipeline:job` in child |
| Child variable has unexpected value | Forwarded variable has high precedence and overrides variable of same name | Check `trigger:forward`, variable names, and values in parent/child |
| Dynamic child YAML is invalid | Generator script produces invalid syntax or uses unvalidated data | Validate YAML before upload and restrict input data |

## 13. Principles for designing safe and maintainable trigger jobs

- Split child pipelines along clear component or task-group boundaries; avoid creating a child pipeline for single small commands.
- Name trigger jobs to reflect the component or purpose, such as `payment_pipeline` or `security_scan_child`.
- Use local configuration files when the child pipeline changes alongside source code; use project/templates when versioned reuse is needed.
- Pin external template refs to reviewed tags or commits.
- Choose a strategy so the parent reflects downstream status as required.
- Pass as few variables as possible and avoid forwarding unnecessary secrets.
- Check `CI_PIPELINE_SOURCE` appropriately for parent, child, or multi-project contexts.
- Pass artifacts explicitly; never assume a shared workspace.
- Validate dynamic child YAML and never turn untrusted data into pipeline commands.
- Monitor the number of child pipelines and concurrency so Runners are not exhausted when multiple components change simultaneously.

## 14. Self-check scenarios

**Scenario 1:** A job needs to launch a child pipeline in the same project from `ci/test-child.yml`. Which keyword should be used?

**Answer:** Use `trigger:include` with `local: 'ci/test-child.yml'`. GitLab reads that configuration and creates the child pipeline.

**Scenario 2:** A parent pipeline is created by a merge request, but a job in the child checks `CI_PIPELINE_SOURCE == "merge_request_event"` and does not run. Why?

**Answer:** In a child pipeline, `CI_PIPELINE_SOURCE` is `parent_pipeline`. If you need to detect the merge request context, use a variable such as `CI_MERGE_REQUEST_ID` passed into the child.

**Scenario 3:** A trigger job succeeds right after the child pipeline is created, even though tests in the child are still running. What needs to change if the parent must wait for results?

**Answer:** Configure `strategy: depend` or `strategy: mirror` on supported GitLab versions so the trigger job waits for and reflects downstream status.

**Scenario 4:** A parent job creates `shared-output/result.zip`, but the child cannot find the file. What should be done?

**Answer:** Save the file as an artifact of the parent job, pass `PARENT_PIPELINE_ID` to the child, and use `needs:pipeline:job` with the exact producer job name to download the artifact.

**Scenario 5:** A parent pipeline only wants to create the payment child pipeline when the `services/payment/` directory changes. Which configuration is suitable?

**Answer:** Use `rules:changes` on the trigger job with the pattern `services/payment/**`. When no changes match the pattern, the trigger job is not added to the pipeline.

## Conclusion

Trigger jobs use `trigger:include` to launch child pipelines from static configuration files or dynamic configurations produced as artifacts. Configurations can be fetched from the current repository or shared projects/templates, a strategy can be chosen for the parent to wait for results, variables can be passed in a controlled manner, and rules can create child pipelines only when needed. Child pipelines have `CI_PIPELINE_SOURCE=parent_pipeline`, separate workspaces, and require explicit artifact passing. Mastering these rules helps break large pipelines into independent, manageable parts while still aggregating results in the parent pipeline.
