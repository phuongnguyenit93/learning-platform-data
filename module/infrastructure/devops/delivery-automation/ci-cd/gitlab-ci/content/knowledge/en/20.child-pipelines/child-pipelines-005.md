# Passing inputs, variables, and source code references across pipeline boundaries

Hierarchical pipelines split a large CI/CD workflow into independently manageable parts. A parent pipeline can invoke a child pipeline within the same project, or trigger a pipeline in another project. When splitting pipelines, teams must clearly decide which data is passed across, which data is used only during job execution, and which source code the receiving pipeline will build.

GitLab provides multiple mechanisms for these needs: **CI/CD inputs** to declare typed and validated parameters; **CI/CD variables** to pass values into job environments; **secrets** to retrieve credentials from managed stores; and **artifacts** to transfer output files between jobs/pipelines. These mechanisms serve different purposes. Choosing the right mechanism gives pipelines clear interfaces, makes them reusable, and avoids confusing the parent pipeline's commit with the child pipeline's commit.

## 1. Distinguishing child pipelines from multi-project pipelines

The two types of downstream pipelines have different source code boundaries:

| Characteristic | Parent-child pipeline | Multi-project pipeline |
| --- | --- | --- |
| Project | Same project as the parent pipeline | Different project |
| Ref and commit | Child pipeline runs on the same ref and commit SHA as the parent pipeline | Downstream pipeline uses a ref specified in the target project |
| Configuration | Typically uses `trigger:include` to load child configuration | Uses `trigger:project` to call another project |
| Pipeline variables | Can pass variables and inputs from the trigger job | Can pass variables and inputs if supported by the target project |
| Common goal | Split frontend/backend, test/deploy, or components within one repository | Coordinate multiple repositories, teams, or independent services |

With parent-child pipelines, GitLab preserves the parent pipeline's source code. The child pipeline uses the same commit SHA and ref, allowing it to build different directories of the same repository without checking out a different commit.

With multi-project pipelines, GitLab creates a pipeline in the called project. `CI_COMMIT_SHA` and `CI_COMMIT_REF_NAME` of the downstream pipeline describe the downstream project's source code, not the parent project's commit. If the target project needs to know which upstream commit triggered it, that reference must be passed via an explicit variable.

## 2. Choosing between inputs, variables, secrets, and artifacts

| Mechanism | What is it used for? | Examples |
| --- | --- | --- |
| CI/CD inputs | Named, typed, documented, and constrained input parameters | `target_environment=staging`, `run_integration=true` |
| CI/CD variables | Job environment values or contextual metadata passed via triggers | `UPSTREAM_COMMIT_SHA`, `UPSTREAM_PROJECT_PATH` |
| Secrets | Sensitive credentials delivered via secure mechanisms | Database password, deploy credential, signing key |
| Artifacts | Output files transferred from one job/pipeline to another | JAR, ZIP, report, manifest, checksum |

Inputs are suited when a pipeline configuration requires an explicit contract. GitLab validates values against `spec:inputs` declarations before creating the pipeline. Variables are suited for contextual data, runtime details, and values read by scripts from the environment. Artifacts are suited for file-based outputs.

Never pass passwords, access tokens, private keys, or credentials via inputs. Input values are pipeline configuration parameters, not a secret store. For secrets, use appropriately scoped GitLab CI/CD variables or external secrets/OIDC integrations so the pipeline receives short-lived permissions.

## 3. Declaring inputs in a child pipeline configuration

A pipeline file can declare `spec:inputs` at the top of the file. The `---` separator ends the header and begins the pipeline configuration.

~~~yaml
spec:
  inputs:
    target_environment:
      description: Target deployment environment
      type: string
      options:
        - staging
        - production
    run_integration:
      description: Whether to run integration tests
      type: boolean
      default: false
---
stages:
  - test
  - deploy

variables:
  RUN_INTEGRATION: "$[[ inputs.run_integration ]]"

integration-tests:
  stage: test
  rules:
    - if: '$RUN_INTEGRATION == "true"'
  script:
    - ./scripts/test-integration.sh

deploy:
  stage: deploy
  environment:
    name: $[[ inputs.target_environment ]]
  script:
    - ./scripts/deploy.sh "$[[ inputs.target_environment ]]"
~~~

In this example:

- `target_environment` is a string input accepting only `staging` or `production`.
- `run_integration` is a boolean input defaulting to `false`.
- `$[[ inputs.target_environment ]]` is substituted with the input value when GitLab processes the pipeline configuration.
- `RUN_INTEGRATION` is a CI/CD variable created from the boolean input so jobs can reference it in `rules`.

Inputs can specify `default`, `options`, `regex`, `type`, and `description` as needed. If no default is declared for a required input, the caller must supply a value. Values must match the type and constraints before the pipeline is created.

Inputs are interpolated into the configuration at pipeline creation time. They do not automatically become environment variables for every job. If a script needs to read a value, map the input to `variables` as shown above or use the input expression directly in configuration fields that support interpolation.

## 4. Passing inputs from parent pipeline to child pipeline

The parent pipeline passes inputs using `trigger:include:inputs`. Input names must match those declared in the child pipeline's `spec:inputs`.

~~~yaml
stages:
  - build
  - downstream

build-app:
  stage: build
  script:
    - ./gradlew --no-daemon build

run-child-pipeline:
  stage: downstream
  trigger:
    include:
      - local: .gitlab/ci/child-pipeline.yml
        inputs:
          target_environment: staging
          run_integration: true
    strategy: mirror
~~~

The `local` path is resolved from the parent pipeline's repository. In this example, the child pipeline receives the two declared inputs and uses them to determine the environment and test suite.

For downstream pipelines in another project, use `trigger:inputs` if the target project's configuration declares `spec:inputs`:

~~~yaml
run-acceptance-project:
  stage: downstream
  trigger:
    project: platform/acceptance-tests
    branch: main
    inputs:
      target_environment: staging
      test_suite: smoke
    strategy: mirror
~~~

Inputs for multi-project pipelines must match the names and types defined in the target project's receiving configuration. Check whether your GitLab version supports input syntax for the corresponding downstream pipeline type. On older GitLab versions lacking support, variables can serve as a compatibility interface, though the receiving pipeline must validate values itself.

## 5. Passing variables using trigger jobs

You can set `variables` on a trigger job to transfer the parent pipeline's context to the child pipeline. These values appear as CI/CD variables in the receiving pipeline.

~~~yaml
trigger-child:
  stage: downstream
  variables:
    UPSTREAM_PROJECT_PATH: $CI_PROJECT_PATH
    UPSTREAM_COMMIT_SHA: $CI_COMMIT_SHA
    UPSTREAM_REF_NAME: $CI_COMMIT_REF_NAME
    UPSTREAM_PIPELINE_ID: $CI_PIPELINE_ID
    UPSTREAM_PIPELINE_URL: $CI_PIPELINE_URL
  trigger:
    include:
      - local: .gitlab/ci/child-pipeline.yml
    forward:
      yaml_variables: true
      pipeline_variables: false
    strategy: mirror
~~~

These `UPSTREAM_*` variables carry parent contextual data. Distinct naming separates them from the receiving pipeline's predefined variables. For example, the child pipeline can use `$UPSTREAM_COMMIT_SHA` to record the source commit in a report, while `$CI_COMMIT_SHA` still describes the commit the child pipeline is running on.

`trigger:forward` controls which variable groups are forwarded:

| Property | Default | Meaning |
| --- | --- | --- |
| `yaml_variables` | `true` | Forwards variables defined in YAML, including global variables and trigger job variables per inheritance scope |
| `pipeline_variables` | `false` | Forwards pipeline variables supplied when creating/running a pipeline, such as via the API or Run pipeline action |

Forwarded variables become pipeline variables downstream and carry high precedence. If downstream defines the same key, the forwarded value can override the downstream configuration's value. Avoid reusing the same variable name for two different meanings.

Forwarded variables do not automatically propagate across every layer. If a child pipeline triggers yet another pipeline, configure `forward` on the subsequent trigger job as well.

## 6. Limiting inherited variables with inherit:variables

By default, a trigger job can inherit global YAML variables from the parent pipeline. When a project has many shared variables, pass only what downstream genuinely needs.

Disable inheriting global variables:

~~~yaml
trigger-child:
  stage: downstream
  inherit:
    variables: false
  variables:
    UPSTREAM_PROJECT_PATH: $CI_PROJECT_PATH
    UPSTREAM_COMMIT_SHA: $CI_COMMIT_SHA
  trigger:
    include:
      - local: .gitlab/ci/child-pipeline.yml
    forward:
      yaml_variables: true
    strategy: mirror
~~~

Or allow inheriting only a specific list of global variables:

~~~yaml
variables:
  GLOBAL_LOG_LEVEL: info
  INTERNAL_PROXY_CONFIG: proxy-a
  BUILD_REGION: ap-southeast-1

trigger-child:
  inherit:
    variables:
      - GLOBAL_LOG_LEVEL
      - BUILD_REGION
  variables:
    UPSTREAM_COMMIT_SHA: $CI_COMMIT_SHA
  trigger:
    include:
      - local: .gitlab/ci/child-pipeline.yml
~~~

`inherit:variables` limits YAML variables inherited from the global scope. Variables declared directly on the trigger job can still be forwarded according to `trigger:forward`. Review the trigger job's variable list to ensure unnecessary information is not inadvertently sent downstream.

## 7. Distinguishing inputs from variables when designing pipeline interfaces

Use inputs when a value is part of the pipeline interface and needs validation right at pipeline creation time. Examples: deployment environment, test suite, runtime version, or build mode.

Use variables when you need to:

- Pass the parent's commit SHA, project path, pipeline ID, or URL.
- Supply runtime configuration to scripts.
- Allow pipeline callers to pass dynamic data.
- Integrate with tools or scripts that already read environment variables.

Do not use inputs to pass values that must remain secret. Do not assume enabling `masked` in the parent guarantees identical masking downstream; masking settings are not a security boundary inherited across projects. For secrets, let the receiving pipeline retrieve them from a managed source using its own identity.

If a value passed via a variable only accepts a fixed set of values, validate it in the receiving pipeline using `rules`, `workflow:rules`, or validation scripts. Inputs with `options`/`regex` are generally cleaner if supported by your GitLab version.

## 8. Passing source code references across pipelines

### Parent-child: same source commit

A child pipeline within the same project runs on the same ref and commit SHA as the parent pipeline. Therefore:

- `$CI_COMMIT_SHA` in the child refers to the same commit as the parent.
- `$CI_COMMIT_REF_NAME` refers to the same branch or tag.
- The child can build another directory in the same repository without cloning a different project.

If you need to explicitly record the triggering source in logs, reports, or artifact metadata, pass `UPSTREAM_COMMIT_SHA`, `UPSTREAM_REF_NAME`, and `UPSTREAM_PIPELINE_ID`. These distinct variable names also make downstream configurations easier to read.

### Multi-project: downstream and upstream commits are two distinct references

When using `trigger:project`, `branch` selects the target project's ref. The target pipeline checks out that project's source code. Predefined variables like `CI_COMMIT_SHA` and `CI_COMMIT_REF_NAME` belong to the downstream repository.

If downstream needs to build or test the exact upstream source commit, pass those values explicitly:

~~~yaml
trigger-acceptance:
  stage: downstream
  variables:
    UPSTREAM_PROJECT_PATH: $CI_PROJECT_PATH
    UPSTREAM_COMMIT_SHA: $CI_COMMIT_SHA
    UPSTREAM_REF_NAME: $CI_COMMIT_REF_NAME
    UPSTREAM_PIPELINE_ID: $CI_PIPELINE_ID
  trigger:
    project: platform/acceptance-tests
    branch: main
    strategy: mirror
~~~

The target project may simply use these values to label test results. If it needs to check out the upstream source, the downstream job must fetch the exact `UPSTREAM_COMMIT_SHA` from the upstream repository using a credential with read access. With `CI_JOB_TOKEN`, the upstream project must allow the downstream project in its job token allowlist and repository access permissions must meet project policy.

Do not pass only a branch name and assume the source code will not change. A branch can advance to a new commit while the pipeline is running. For reproducible testing or releases, use an immutable commit SHA as the source reference.

## 9. Passing output files between parent and child pipelines

Variables only pass string values; they do not replace file transfers. For parent-child pipelines, use `needs:pipeline:job` so a child job downloads artifacts from a parent job or another pipeline in the same hierarchy.

Parent pipeline produces artifacts and passes the pipeline ID:

~~~yaml
build-package:
  stage: build
  script:
    - ./gradlew --no-daemon build
  artifacts:
    paths:
      - build/libs/app.jar
    expire_in: 1 week

trigger-deploy-child:
  stage: downstream
  variables:
    PARENT_PIPELINE_ID: $CI_PIPELINE_ID
  trigger:
    include:
      - local: .gitlab/ci/deploy-child.yml
    strategy: mirror
~~~

In the child pipeline:

~~~yaml
deploy-package:
  stage: deploy
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build-package
  script:
    - test -s build/libs/app.jar
    - ./scripts/deploy-package.sh build/libs/app.jar
~~~

The `build-package` job must finish successfully and save its artifacts. The child uses the exact parent pipeline ID to fetch artifacts, avoiding accidentally downloading files from another pipeline on the same branch. The job name in `needs:pipeline:job` must match the job that created the artifacts.

### Multi-project: fetching artifacts from another project

For multi-project pipelines, `needs:project` can be used:

~~~yaml
consume-upstream-build:
  stage: test
  needs:
    - project: platform/service-api
      job: build-package
      ref: main
      artifacts: true
  script:
    - test -s build/libs/service-api.jar
    - ./scripts/test-consumer.sh build/libs/service-api.jar
~~~

`needs:project` downloads artifacts from the latest successful job matching the specified project, job, and ref. It does not wait for a currently running upstream pipeline to complete. Thus, if multiple pipelines update the `main` branch, the job might fetch artifacts from the most recent successful pipeline instead of the pipeline that just triggered it.

When you need to match an exact artifact with a specific build run, use an immutable package version, release identifier, or storage mechanism addressable by commit SHA. Verify job token permissions and configuration allowing the downstream project to read artifacts from the source project.

## 10. Dynamic child pipeline configuration via artifacts

In some cases, a parent pipeline needs to generate a child pipeline configuration based on a list of changed modules or components. A job can generate a YAML file and then use `trigger:include:artifact` so GitLab loads that file as the child configuration.

~~~yaml
generate-child-config:
  stage: build
  script:
    - ./scripts/generate-child-config.sh > generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run-generated-child:
  stage: downstream
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate-child-config
    strategy: mirror
~~~

The GitLab server fetches the generated artifact file and parses the child configuration. The `artifact` path must exactly match the filename in the configuration-generating job's artifacts. For GitLab servers running on Windows, path separators in `artifact` must follow the server's rules; do not infer them from the operating system of the Runner that generated the file.

Dynamically generated configuration files must be governed like pipeline code: generate only from validated data, restrict allowed values, and never insert user-controlled strings directly into YAML or shell commands. Because generated configs can define jobs and execution commands, an injection flaw at this step can impact the entire pipeline.

## 11. Pipeline source rules in child and multi-project pipelines

A downstream pipeline's `CI_PIPELINE_SOURCE` differs from the parent's source:

| Pipeline | CI_PIPELINE_SOURCE value |
| --- | --- |
| Parent pipeline created from push | `push` |
| Parent pipeline created from merge request | `merge_request_event` |
| Child pipeline | `parent_pipeline` |
| Multi-project downstream pipeline | `pipeline` |

In a child pipeline, do not use `CI_PIPELINE_SOURCE == "merge_request_event"` to directly detect a merge request origin. A child's source is `parent_pipeline`. When a child is created from a parent merge request pipeline, appropriate merge request predefined variables can be used to inspect the context, such as `CI_MERGE_REQUEST_ID`.

Example workflow for a child accepting triggers only from a parent:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never
~~~

Example rules for a job that should run when the child is created from a merge request:

~~~yaml
mr-validation:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline" && $CI_MERGE_REQUEST_ID'
  script:
    - ./scripts/validate-merge-request.sh
~~~

For multi-project downstream pipelines, use `CI_PIPELINE_SOURCE == "pipeline"` if you need to restrict jobs to pipelines triggered from another project. If downstream needs to know which merge request triggered the upstream pipeline, pass the merge request IID, source branch, or URL explicitly via `UPSTREAM_*` variables; do not assume MR context automatically becomes predefined variables in the target project.

## 12. Synchronizing parent and child pipeline status

`strategy` determines how a trigger job waits for and reflects downstream outcomes:

- `strategy: mirror` makes the trigger job wait for downstream completion and mirror its status. This is the right choice when the parent pipeline should only be considered successful if the child succeeds.
- `strategy: depend` also waits for downstream, but is an older mechanism; use it when compatibility with GitLab versions not supporting `mirror` is needed.
- Omitting a strategy can let the trigger job finish immediately after downstream is created, without waiting for all downstream work.

Example:

~~~yaml
run-required-child:
  trigger:
    include:
      - local: .gitlab/ci/required-tests.yml
    strategy: mirror
~~~

For mandatory test/deploy pipelines, waiting for child results ensures the parent pipeline's status accurately reflects the quality of the whole workflow. Check your organization's GitLab version to pick a supported strategy.

## 13. Protecting trust boundaries when passing data

A downstream pipeline may have different permissions to access repositories, registries, environments, or secrets than the parent. Pass only necessary data and treat each trigger as a trust boundary.

- Do not pass passwords, private keys, or access tokens through inputs.
- Limit forwarded variables; use `inherit:variables` to reduce inherited global variables.
- Do not forward user-supplied pipeline variables if downstream does not need them.
- Avoid variable name collisions between parent and child since forwarded variables have high precedence.
- Never concatenate unvalidated input data directly into shell commands, branch names, or sensitive paths.
- For multi-project pipelines, scope trigger permissions and `CI_JOB_TOKEN` permissions strictly to the projects that need to communicate.
- Grant source/artifact/package read permissions to the receiving project only when necessary.
- Let downstream retrieve secrets from a secret manager via OIDC or its own identity mechanism; never forward secrets from the parent project.
- Record the upstream project, commit SHA, and pipeline ID to trace the triggering source.

If a downstream pipeline runs code controlled by a merge request or fork, do not grant production secrets or broad deployment privileges. Verify protected refs, triggering user permissions, job token allowlists, and protected environment policies before permitting downstream access to resources.

## 14. Diagnosing errors in passing inputs, variables, and source references

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Child pipeline fails to create | `trigger:include` path wrong or child YAML invalid | Check repository-relative path and validate child config |
| Missing input reported | Parent did not pass a required input and child lacks a default | Cross-check input names in `spec:inputs` and the trigger |
| Input value rejected | Wrong type, not in `options`, or fails `regex` | Check type and constraints in the receiving config |
| Child cannot see upstream variable | `trigger:forward`, `inherit:variables`, or variable name incorrect | Inspect variables on trigger job and forward settings |
| Downstream receives stale variable value | Same key defined at multiple levels or wrong artifact/ref | Check precedence and namespace variables with `UPSTREAM_*` |
| Child MR job does not run | Used `CI_PIPELINE_SOURCE == "merge_request_event"` in child | Use `parent_pipeline` and check `CI_MERGE_REQUEST_ID` |
| Multi-project checks out wrong commit | Confused downstream `CI_COMMIT_SHA` with upstream SHA | Pass `UPSTREAM_COMMIT_SHA` and fetch the exact commit if needed |
| `needs:pipeline:job` cannot find artifact | Wrong parent pipeline ID, job name, or artifact not created | Check pipeline ID, successful job, and `artifacts:paths` |
| `needs:project` fetches wrong artifact | Another pipeline updated the same ref after the desired build | Use immutable versions or artifacts/packages tagged with commit SHA |
| Trigger job stays green despite child failure | No downstream waiting strategy configured | Use `strategy: mirror` or `depend` depending on version |
| Downstream cannot access upstream repository | Job token not allowlisted or insufficient permissions | Check job token permissions and project allowlist |

When debugging, print only variable names and non-sensitive values. Do not dump the entire environment with `env`, `printenv`, or `set`, as doing so can expose tokens and credentials.

## 15. Hands-on practice

Create a parent pipeline with a trigger job calling `.gitlab/ci/child-pipeline.yml`. In the child, declare two inputs: `target_environment` with options `staging`/`production`, and boolean `run_integration`. Pass values from the parent and verify the child uses the right environment and creates the integration job according to the input.

Next, pass `UPSTREAM_PROJECT_PATH`, `UPSTREAM_COMMIT_SHA`, and `UPSTREAM_PIPELINE_ID` from the parent. In the child, write these values into non-sensitive report metadata. Verify that parent and child share the same commit SHA and the child has `CI_PIPELINE_SOURCE=parent_pipeline`.

Create an artifact-building job in the parent, then use `needs:pipeline:job` in the child to download the exact file from the parent pipeline. Try altering the pipeline ID or job name to observe the error and fix it. If two lab projects are available, create a multi-project trigger to the second project, pass the upstream SHA, and compare it with the receiving project's `CI_COMMIT_SHA`.

Finally, disable global variable inheritance with `inherit:variables: false`, pass only required variables, and verify downstream still works. Do not pass secrets via inputs or variables; let the downstream job fetch a test secret through its own mechanism. Document the input contract, forwarded variables, source commit, artifact source, and downstream status in your lab report.

## References

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
