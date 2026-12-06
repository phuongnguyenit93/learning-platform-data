# Linking success or failure status across pipelines

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. When splitting a workflow into parent and child pipelines or triggering pipelines in another project, teams need to know how outcomes in downstream pipelines affect upstream pipeline status. Without configuring waiting relationships and proper status propagation, a parent pipeline can turn green even when a child pipeline fails later.

This lesson explains trigger jobs, how to wait for downstream pipelines to finish, the difference between `depend` and `mirror`, and how to handle manual jobs, `allow_failure`, cancellation, and variables passed across pipelines. After this lesson, learners will be able to:

- Distinguish parent-child pipelines from multi-project downstream pipelines.
- Create trigger jobs to launch other pipelines.
- Explain trigger job status when `strategy` is omitted.
- Use `strategy: depend` or `strategy: mirror` to link upstream/downstream status.
- Predict parent status when a child succeeds, fails, is canceled, or waits on a manual job.
- Avoid accidentally turning downstream failures into success with `allow_failure`.
- Pass variables and artifacts properly across pipelines.
- Organize dynamic child pipelines and troubleshoot common errors.

## 1. Why link status across pipelines?

A large pipeline can be split into multiple smaller pipelines by component or responsibility. For example, a parent pipeline coordinates application builds, child pipelines test frontend and backend, and a downstream pipeline in a deployment project deploys them. This split improves maintainability, clarifies permissions, and enables independent team workflows.

However, the parent pipeline needs to know whether downstream work finished and succeeded. If a trigger job merely creates a pipeline and ends immediately, the parent can move on to the next stage while downstream tests or deployments are still running.

Risk example:

1. The parent pipeline triggers a testing child pipeline.
2. GitLab creates the child pipeline and the trigger job immediately finishes with success.
3. The parent pipeline advances to the publish step.
4. The child pipeline detects test failures afterward.

In this situation, the parent's green status does not reflect actual test results. To make the parent wait for and reflect downstream outcomes, configure `strategy` on the trigger job.

## 2. Distinguishing parent-child and multi-project pipelines

GitLab supports two common ways to launch downstream pipelines:

| Type | Trigger configuration | Scope | Downstream `CI_PIPELINE_SOURCE` value |
| --- | --- | --- | --- |
| Parent-child pipeline | `trigger: include` | Same project, ref, and commit SHA as parent. | `parent_pipeline` |
| Multi-project pipeline | `trigger: project` | Another project and specified ref/branch. | `pipeline` |

Parent-child fits splitting a single repository into pipelines by directory, module, or component. Multi-project fits when one project orchestrates another project's workflow, such as an application project triggering a deployment or integration-testing project.

Both types of downstream pipelines can be controlled by trigger jobs. Status-linking rules via `strategy` apply to trigger jobs; choose the right pipeline type before configuring.

## 3. Trigger jobs and default status

A trigger job uses `trigger` to ask GitLab to create a downstream pipeline. Example of a parent pipeline launching a child pipeline from another `.gitlab-ci.yml` file in the same repository:

```yaml
stages:
  - build
  - child
  - release

build_app:
  stage: build
  script:
    - ./ci/build.sh

run_tests:
  stage: child
  trigger:
    include:
      - local: '/ci/child-tests.yml'

publish_app:
  stage: release
  script:
    - ./ci/publish.sh
```

When `strategy` is omitted, the trigger job succeeds by default as soon as the downstream pipeline is created successfully. It does not wait for all jobs in the child pipeline to finish. Thus, `publish_app` can start before the child pipeline completes.

Default behavior is useful when the parent only needs to send a launch request to another pipeline without waiting for its result. However, if downstream is a mandatory verification or deployment step, configure the trigger job to wait and link status.

A trigger job is a special job type. It does not run `script` like standard jobs; its main content consists of the `trigger` configuration, variables, and attributes supported by GitLab for trigger jobs.

## 4. Using strategy: depend to wait for downstream

`strategy: depend` makes the trigger job wait for the downstream pipeline to finish. The trigger job's status is determined from the downstream outcome:

- Downstream succeeds: trigger job succeeds.
- Downstream fails: trigger job fails.
- Downstream is canceled: trigger job status reflects the cancellation per downstream behavior.
- Downstream is blocked by a required manual job: trigger job continues waiting.

Example:

```yaml
run_tests:
  stage: child
  trigger:
    include:
      - local: '/ci/child-tests.yml'
    strategy: depend
```

With this configuration, the parent pipeline cannot consider `run_tests` complete before the child pipeline finishes. If child tests fail, the trigger job fails and the parent pipeline normally fails as well.

`depend` remains supported, though there are differences in how it reflects statuses compared to the downstream pipeline. For new configurations, GitLab recommends `strategy: mirror` when the parent must accurately reflect downstream status.

## 5. Using strategy: mirror to accurately reflect status

`strategy: mirror` causes the trigger job status to mirror the downstream pipeline's status. This feature was introduced in GitLab 18.2. On supported versions, it is the preferred choice for pipelines requiring upstream status to stay synchronized with downstream.

```yaml
run_tests:
  stage: child
  trigger:
    include:
      - local: '/ci/child-tests.yml'
    strategy: mirror
```

When using `mirror`:

- The parent waits for the child pipeline to finish.
- If the child succeeds, the trigger job succeeds.
- If the child fails, the trigger job fails.
- Blocked status caused by a required manual job is reflected on the trigger job.
- Other downstream statuses such as canceled or skipped are reflected according to the corresponding pipeline status.

The difference from `depend` is that `mirror` accurately mirrors downstream statuses, including waiting for approval. `depend` waits for results and determines trigger job status from downstream outcomes without mirroring every status identically.

If your GitLab instance does not yet support `strategy: mirror`, use `depend` and verify behavior on your running version. Do not add `mirror` to configurations if your GitLab version does not support that keyword.

## 6. Comparing the three status-handling behaviors

| Trigger configuration | Does parent wait for downstream? | Does downstream failure fail the trigger job? | Reflects blocked status? |
| --- | --- | --- | --- |
| No `strategy` | No | No; trigger job usually succeeds right after creating the pipeline. | No. |
| `strategy: depend` | Yes | Yes, based on downstream outcome. | Does not mirror statuses as accurately as `mirror`. |
| `strategy: mirror` | Yes | Yes | Yes, mirrors downstream status. |

Diagram illustrating status flow:

```mermaid
flowchart TD
    A[Parent trigger job] --> B[Create downstream pipeline]
    B --> C{Has strategy?}
    C -->|No| D[Trigger job succeeds after creation]
    C -->|depend| E[Wait for downstream completion]
    C -->|mirror| F[Wait and mirror status]
    E --> G{Downstream result}
    F --> H{Downstream status}
    G -->|Success| I[Trigger job success]
    G -->|Failed| J[Trigger job failed]
    H -->|Success| K[Trigger job success]
    H -->|Failed| L[Trigger job failed]
    H -->|Blocked| M[Trigger job blocked]
```

When the parent must block a release until downstream tests finish, do not leave the trigger job in default mode.

## 7. Manual job status in downstream pipelines

A downstream pipeline may contain manual jobs requiring an authorized user to approve before continuing. With `strategy: mirror`, if the downstream pipeline is blocked by a mandatory manual job, the parent's trigger job also enters the blocked state. The parent pipeline is not considered complete until the manual job is handled.

Example child pipeline:

```yaml
stages:
  - test
  - deploy

integration_test:
  stage: test
  script:
    - ./ci/integration-test.sh

approve_release:
  stage: deploy
  script:
    - echo 'Approved release step'
  when: manual
  allow_failure: false
```

In this example, `approve_release` is a mandatory manual job. A parent trigger job using `strategy: mirror` reflects the child pipeline's blocked status until an authorized user runs the approval job.

If a manual job is purely optional, set `allow_failure: true` explicitly. An optional manual job does not block a downstream pipeline from succeeding. Distinguish carefully:

- Mandatory manual job: pipeline waits for user action.
- Optional manual job: pipeline can finish without running that job.
- Trigger job set to `when: manual`: parent waits for user to start the trigger; downstream is not created until the trigger job runs.

Clearly define which jobs are approval gates and which are optional actions to avoid unexpected parent pipeline blocks.

## 8. Impact of allow_failure

`allow_failure` alters how a failed state impacts the pipeline containing that job. If a trigger job has `allow_failure: true`, downstream failure is reflected as a failure on the trigger job, but treated as an allowed failure in the parent pipeline. The parent pipeline can continue and ultimately be marked successful.

Example:

```yaml
optional_security_pipeline:
  allow_failure: true
  trigger:
    include:
      - local: '/ci/security.yml'
    strategy: mirror
```

This configuration suits cases where the security pipeline is an optional informational step rather than a release gate. If downstream verification is mandatory, do not set `allow_failure: true` on the trigger job or on critical check jobs inside downstream.

Examine `allow_failure` at both levels:

- In a child pipeline, a test job with `allow_failure: true` counts as an allowed failure; it does not necessarily fail the child pipeline.
- In a parent pipeline, a trigger job with `allow_failure: true` allows the parent to continue even when downstream fails.

Do not use `allow_failure` to mask test or deployment failures that the team requires to pass before release.

## 9. Linking status with multi-project pipelines

Multi-project pipelines let one project launch a pipeline in another project. For example, an application project triggers a deployment project after build and test succeed.

```yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - ./ci/build.sh

test_app:
  stage: test
  script:
    - ./ci/test.sh

deploy_project:
  stage: deploy
  trigger:
    project: platform/deployment
    branch: main
    strategy: mirror
```

The trigger job instructs GitLab to create a pipeline in `platform/deployment`, branch `main`, then waits for and mirrors downstream status. If the deployment pipeline fails, the trigger job fails and the parent pipeline fails by default as well.

For this setup to work:

- The downstream project must exist and have the specified ref/branch.
- The user initiating the pipeline must have permission to trigger pipelines in the target project.
- The downstream project must have required runners and CI/CD configuration.
- Needed variables must be passed in a controlled manner.
- If the downstream project uses protected branches or protected environments, the initiator's permissions must satisfy those policies.

Multi-project pipelines run in a different project, so never assume parent workspaces, artifacts, or filesystem state appear downstream automatically. Pass data via artifacts, package/container registries, or explicitly designed sharing mechanisms.

## 10. Passing variables across pipelines

Status linking and variable passing are separate concerns. `strategy: mirror` only controls waiting and status reflection; it does not automatically copy all parent environment variables downstream.

Variables can be declared right inside the trigger job:

```yaml
run_child:
  variables:
    BUILD_VERSION: "$CI_COMMIT_SHORT_SHA"
    DEPLOY_ENV: staging
  trigger:
    include:
      - local: '/ci/deploy-child.yml'
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
```

`trigger:forward` controls variable forwarding downstream:

- `yaml_variables` controls forwarding YAML variables declared on the trigger job; defaults to `true`.
- `pipeline_variables` controls forwarding pipeline variables supplied when launching the parent pipeline; defaults to `false`.

Forwarded variables become pipeline variables downstream and carry high precedence. Therefore, use context-specific variable names, avoid unintentionally overriding identically named variables in the child project, and forward only what downstream genuinely needs.

Do not forward secrets broadly simply because downstream needs a bit of metadata. For credentials, prefer provisioning dedicated secrets for downstream via a secret manager or appropriately scoped and restricted CI/CD variables. Avoid printing secrets to logs, artifacts, or child configuration files.

## 11. Passing artifacts and reports across pipelines

A child pipeline cannot automatically see files in the parent's workspace. If a child needs build outputs, the parent must pass artifacts or store outputs in a shared registry.

A common approach is for a child job to fetch artifacts from the parent using `needs:pipeline:job`:

```yaml
# Parent pipeline
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/app.tar.gz
    expire_in: 1 day

run_child_tests:
  stage: test
  needs:
    - build_app
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include:
      - local: '/ci/child-tests.yml'
    strategy: mirror
    forward:
      yaml_variables: true
```

In the child pipeline:

```yaml
test_built_app:
  stage: test
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build_app
  script:
    - tar -tzf dist/app.tar.gz
    - ./ci/test-package.sh dist/app.tar.gz
```

To use `needs:pipeline:job`, pass `PARENT_PIPELINE_ID` to the child pipeline and ensure the producer job in the parent completed successfully, the artifact has not expired, and the name matches. The trigger job defines the variable using `$CI_PIPELINE_ID` and forwards YAML variables so the child receives the exact parent pipeline ID.

For multi-project pipelines, use package/container registries or appropriate cross-project artifact/API mechanisms. Do not rely on relative file paths because the two projects have independent workspaces.

GitLab can surface certain reports from child pipelines in the merge request UI when the trigger job uses `strategy: depend` or `strategy: mirror` and reports are configured properly. Displaying reports does not mean all child artifact files are automatically downloaded into the parent workspace.

## 12. Dynamic child pipelines

In some systems, the parent pipeline generates a child pipeline configuration based on a list of changed modules. The first job generates a YAML file and uploads it as an artifact; the next trigger job uses that artifact to create the child pipeline.

```yaml
stages:
  - prepare
  - child

generate_child_config:
  stage: prepare
  script:
    - ./ci/generate-child-config.sh > generated-child.yml
    - test -s generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run_generated_child:
  stage: child
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: mirror
```

GitLab downloads the artifact from `generate_child_config`, reads the YAML file, and creates the child pipeline. `strategy: mirror` makes the parent wait for the dynamically generated pipeline's result. If the YAML file is invalid or the config generator job fails, the downstream pipeline is not created and the trigger job fails.

For dynamic child pipelines, verify:

- The generated configuration file has valid YAML syntax and is non-empty.
- Job names and stages are valid, and all `needs` targets exist.
- Configuration content never injects untrusted data directly into shell commands.
- The trigger job uses the exact artifact path and producer job name.
- The child pipeline has rules compatible with the `parent_pipeline` source.

## 13. Rules inside child pipelines

Inside a child pipeline, `CI_PIPELINE_SOURCE` has the value `parent_pipeline`, not `merge_request_event`. This matters when the child is created by a parent MR pipeline.

Example of a child job running only when triggered from a parent pipeline:

```yaml
child_tests:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
  script:
    - ./ci/test-component.sh
```

If the child was created from an MR pipeline, `CI_MERGE_REQUEST_*` variables may be passed into the child context. When needing to check MR context inside a child, inspect an appropriate MR variable, for instance:

```yaml
child_mr_checks:
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
  script:
    - ./ci/check-mr-component.sh
```

Do not use `CI_PIPELINE_SOURCE == "merge_request_event"` in a child to detect an original MR source; the child's pipeline source remains `parent_pipeline`.

For multi-project downstream pipelines, `CI_PIPELINE_SOURCE` is `pipeline`. Distinguish these two values when sharing configurations across child and multi-project pipelines.

## 14. Pipeline cancellation and special status scenarios

A downstream pipeline can finish as success, failed, canceled, or blocked by a manual job. When using `strategy: mirror`, the trigger job mirrors downstream status and the parent pipeline is affected accordingly.

Scenarios to verify:

- **Child fails:** trigger job fails; parent pipeline fails unless the trigger job allows failure.
- **Child is canceled:** cancellation status is reflected; check retry workflows or launch a new pipeline.
- **Child is blocked:** parent trigger job also waits if downstream has a mandatory manual job.
- **Trigger job is canceled:** downstream may be affected depending on how it was canceled and pipeline config; inspect actual status rather than assuming ending a job stopped everything downstream.
- **Parent is auto-canceled:** downstream cancellation depends on auto-cancel settings, `interruptible`, and GitLab configuration; inspect both parent and child after cancellation.

Do not put `when: always` on a downstream job merely to mask the failure status of a mandatory verification step. If post-failure cleanup is needed, create a separate cleanup job and keep the test/deploy status intact so the parent reflects results accurately.

## 15. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Parent is green while child is still running | Trigger job uses default strategy. | Use `strategy: mirror` or `depend` if parent must wait. |
| Parent is green despite downstream failure | Trigger job does not wait or has `allow_failure: true`. | Drop default strategy and inspect `allow_failure` on both trigger and downstream jobs. |
| Parent is blocked | Child has a mandatory manual job or trigger job is manual. | Identify approval gates; set `allow_failure` explicitly on optional manual jobs. |
| Child is not created | Wrong include path, missing project/ref, insufficient permissions, or invalid dynamic YAML. | Check trigger config, artifact producer, and downstream permissions. |
| Child jobs do not run | Wrong `CI_PIPELINE_SOURCE` used in `rules`. | Use `parent_pipeline` for children or `pipeline` for multi-project pipelines. |
| Child cannot see parent variables | Variables not forwarded or out of forwarded scope. | Check `trigger:forward` and declare variables explicitly on the trigger job. |
| Child cannot download parent artifact | Missing `needs:pipeline:job`, wrong pipeline ID/job name, or expired artifact. | Pass exact parent pipeline ID, verify producer, and check artifact retention. |
| Downstream pipeline fails but parent status stays unchanged | Trigger job already succeeded before downstream finished or failure was allowed. | Use `mirror`/`depend` and review `allow_failure`. |
| Multi-project trigger rejected | Initiator lacks permission to create pipelines in target project. | Grant least-privilege permissions and check protected branches/refs. |

When investigating, inspect the trigger job status first, then open the corresponding downstream pipeline. Check strategy, `allow_failure`, manual jobs, forwarded variables, target project permissions, and downstream final status. Do not rely on a green parent pipeline if the trigger job is using default mode.

## 16. Comprehensive example: parent waiting for test and deploy children

Parent pipeline:

```yaml
stages:
  - build
  - verify
  - release

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/app.tar.gz
    expire_in: 1 day

run_child_tests:
  stage: test
  needs:
    - build_app
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include:
      - local: '/ci/child-tests.yml'
    strategy: mirror
    forward:
      yaml_variables: true

release_downstream:
  stage: release
  trigger:
    project: platform/release
    branch: main
    strategy: mirror
```

Child pipeline `ci/child-tests.yml`:

```yaml
stages:
  - test

package_test:
  stage: test
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build_app
  script:
    - ./ci/test-package.sh dist/app.tar.gz
```

Execution flow:

1. Parent builds the artifact and saves it.
2. Parent triggers the child test pipeline and forwards `PARENT_PIPELINE_ID`.
3. Child fetches the artifact from `build_app` in the parent and tests the package.
4. Parent waits for the child thanks to `strategy: mirror`.
5. If child tests fail, the parent trigger job fails and the subsequent release job does not run per default flow.
6. If the child succeeds, the parent can proceed to the downstream release step.
7. Parent triggers the release project and continues waiting for that project's status.

This example assumes `dist/app.tar.gz`, the test script, and project `platform/release` already exist, the initiator has access, and runners are configured. In real pipelines, synchronize `rules` conditions across jobs so trigger jobs do not depend on producers that were never created.

## 17. Principles for linking status across pipelines

- Use trigger jobs to launch child or multi-project downstream pipelines.
- Understand that without `strategy`, a trigger job usually succeeds right after downstream creation without waiting for results.
- Prefer `strategy: mirror` on GitLab 18.2+ when downstream status must be mirrored accurately.
- Use `strategy: depend` when the version lacks `mirror`, while verifying status behavior differences.
- Do not set `allow_failure: true` on a trigger job if downstream is a mandatory gate.
- Distinguish mandatory manual jobs from optional ones using explicit `allow_failure`.
- Forward variables selectively via `trigger:forward`; never forward unnecessary secrets.
- Use artifacts, registries, or explicit sharing mechanisms to pass outputs; never assume the parent workspace exists in the child.
- Use `parent_pipeline` in child pipelines and `pipeline` in multi-project downstream pipelines when writing rules.
- Verify downstream status under retry, cancel, and auto-cancel scenarios.
- Synchronize `rules`, `needs`, and pipeline creation conditions across all levels.

Status linking lets the parent pipeline accurately reflect outcomes of work delegated to downstream pipelines. When trigger jobs wait properly, manual gates are well defined, and errors are not hidden by `allow_failure`, teams can split pipelines into multiple parts while preserving consistent success/failure control.

## References

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: Trigger a downstream pipeline](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/#trigger-a-downstream-pipeline-from-a-job-in-the-gitlab-ciyml-file)
- [GitLab Docs: Control how jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: Predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
