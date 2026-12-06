# Pipelines from API, Trigger Tokens, and Other Pipelines

This lesson belongs to the **Pipeline Sources** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches how to design GitLab CI/CD pipelines using .gitlab-ci.yml, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate safe software delivery workflows.

A pipeline can start from many sources: a push, a merge request, a schedule, a UI action, an API call, or another pipeline. When integrating GitLab with external systems, you need to choose the right authentication method and endpoint to create pipelines. When splitting a workflow across multiple projects or child pipelines, you need to understand parent-child relationships, access permissions, and the statuses returned to the source pipeline.

After this lesson, you will be able to:

- Distinguish creating a pipeline via the Pipelines API from triggering a pipeline with a trigger token.
- Send trigger requests safely, passing refs and input variables in a controlled manner.
- Identify the CI_PIPELINE_SOURCE value corresponding to each pipeline type.
- Design child pipelines and multi-project pipelines using the trigger keyword.
- Choose the appropriate mechanism for external integrations, configuration splitting, and cross-project deployments.

## 1. Pipeline creation sources and CI_PIPELINE_SOURCE

GitLab associates each pipeline with a trigger source. The CI_PIPELINE_SOURCE variable indicates how the pipeline was created. You can use this variable in rules:if to select jobs appropriate for each event type.

| Trigger source | Typical CI_PIPELINE_SOURCE value | Example |
|---|---|---|
| Commit or tag push | push | A developer pushes code to the repository. |
| Running a pipeline from the UI | web | A user selects Run pipeline. |
| Creating a pipeline via Pipelines API | api | An integrated system calls the pipeline creation API with an API access token. |
| Triggering via pipeline trigger token | trigger | An external system calls the pipeline trigger endpoint. |
| Pipeline from another project | pipeline | A multi-project pipeline triggers a pipeline in a target project. |
| Child pipeline | parent_pipeline | A trigger job creates a child pipeline in the same project. |
| Schedule | schedule | A pipeline is started on a schedule. |
| Merge request | merge_request_event | A pipeline runs for a merge request. |

These values help configurations respond according to context. For example, a job that runs only when a pipeline is triggered by an external system can use:

~~~yaml
external_request_job:
  stage: validate
  script:
    - echo "Handling an externally requested pipeline"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
~~~

The condition above is for pipelines created via a trigger token. If a system calls the Pipelines API to create a pipeline, the source is api and the condition must be adjusted accordingly. If another project triggers a pipeline using the multi-project mechanism, the target pipeline has source pipeline. Child pipelines have source parent_pipeline.

Do not infer the source solely from the presence of CI/CD variables passed by an external system. Check CI_PIPELINE_SOURCE and the pipeline details in the UI to determine exactly how the pipeline was created.

## 2. Two different APIs: creating a pipeline and triggering a pipeline

GitLab provides two endpoints with similar purposes but different authentication mechanisms and pipeline source values.

| Mechanism | Endpoint | Authentication | CI_PIPELINE_SOURCE |
|---|---|---|---|
| Create pipeline via Pipelines API | POST /projects/:id/pipeline | API access token with appropriate permissions and api scope | api |
| Trigger pipeline with trigger token | POST /projects/:id/trigger/pipeline | Project pipeline trigger token | trigger |

The Pipelines API is suitable when an integrated application needs to create pipelines using an API access token authorized to call the API. The trigger endpoint is suitable when an external system only needs to request that a project run a pipeline on a ref with supplied input variables. A trigger token has a narrower usage scope than an API access token.

In both cases, the project must exist, the ref must be valid, and the user or token must have the required permissions. If the ref is a protected branch or protected tag, permission to run the pipeline also depends on the project's protection policies.

### Creating a pipeline via the Pipelines API

The example below calls the pipeline creation endpoint using an API access token. Replace the GitLab URL, project ID, and ref with values for your deployment environment:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "ref": "main",
    "variables": [
      {"key": "DEPLOY_ENV", "value": "staging"}
    ]
  }' \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline"
~~~

The API access token requires the api scope and must belong to a user or account permitted to create pipelines in the project. The endpoint returns information about the created pipeline, from which you can use the ID, ref, SHA, status, and web_url to track results. Protect API_TOKEN as a secret with API access; never write the token into the repository or logs.

### Triggering a pipeline with a trigger token

When you only need to trigger a pipeline, you can create a pipeline trigger token under Settings > CI/CD > Pipeline triggers in the project. Give it a name to identify the integrated system, generate the token, and store it in a secrets manager. The UI may vary by GitLab version.

The pipeline trigger endpoint accepts project ID, token, and ref. Example:

~~~sh
curl --request POST \
  --form "token=$TRIGGER_TOKEN" \
  --form "ref=$TARGET_REF" \
  --form "variables[DEPLOY_ENV]=staging" \
  --form "variables[RELEASE_REASON]=external-request" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/trigger/pipeline"
~~~

Where:

- TRIGGER_TOKEN is the target project's pipeline trigger token.
- TARGET_REF is the branch or tag name on which the pipeline should run.
- PROJECT_ID is the numeric ID of the project; the endpoint also supports URL-encoded project paths.
- The variables fields pass pipeline variables in the form variables[KEY].

The request uses POST and passes the token in the form body. Avoid placing the token in the query string or URL because URLs can be logged in browser history, proxies, access logs, or monitoring systems. Do not enable curl debug mode in environments that might record headers or sensitive data.

A trigger token is not an API access token and does not grant permission to call the entire GitLab API. It is used to trigger pipelines in the project associated with the token. The token is linked to its creator; if that person loses the necessary permissions in the project, the integration may stop working. Manage token ownership and verify permissions when project membership changes.

The trigger endpoint can also accept CI_JOB_TOKEN from a running job if the project and GitLab version allow it. This case differs from a pipeline trigger token: the pipeline is created under the multi-project model and CI_PIPELINE_SOURCE in the target pipeline is pipeline. CI_JOB_TOKEN is short-lived and scoped to the job, but you must still verify job token access permissions, allowlists, and the permissions of the user running the pipeline.

## 3. Passing input variables to a triggered pipeline

A pipeline trigger can accept variables to adjust job behavior. For example, a release system can pass an environment name or a request identifier:

~~~yaml
deploy_requested_environment:
  stage: deploy
  script:
    - ./deploy.sh "$DEPLOY_ENV"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
~~~

When the trigger endpoint receives variables[DEPLOY_ENV]=staging, the DEPLOY_ENV variable can be read by the job in its script. The variable names and meanings must be agreed upon between the requesting system and the receiving project.

Variables passed at pipeline creation time can take higher precedence than variables defined at lower levels in the project. Therefore, do not allow arbitrary input variables to overwrite critical variables such as target environment, security flags, or deployment metadata without validation. Principles to follow:

- Accept only a predefined set of values, such as staging or production.
- Validate the ref and environment on the receiving pipeline side; do not trust request data merely because the request carries a valid token.
- Do not pass passwords, private keys, or tokens as ordinary variables when protected CI/CD variables or a secret provider can be used.
- Do not print the entire environment or sensitive variable values in job logs.
- Restrict permissions to edit pipelines and permissions to run on protected branches.

If you need structured input data and want a clear input contract, check the pipeline inputs feature of the GitLab version you are running. Inputs have types and constraints declared in the configuration, making them well-suited to restrict the values a pipeline accepts. Feature support and syntax depend on the GitLab version; check your deployed version's documentation before using them. Variables remain useful for environment configuration and compatibility with existing integrations.

### Validating input variables before deployment

The following example restricts the deployment environment:

~~~yaml
deploy:
  stage: deploy
  script:
    - |
      case "$DEPLOY_ENV" in
        staging)
          ./deploy.sh staging
          ;;
        production)
          ./deploy.sh production
          ;;
        *)
          echo "Unsupported DEPLOY_ENV"
          exit 1
          ;;
      esac
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
~~~

An allowlist in the script blocks unexpected values. For the production environment, add protective controls such as protected environments, deployment approvals, and job execution permissions according to project policy.

## 4. Using trigger tokens from external systems

A system outside GitLab can call the trigger endpoint when an event requires a build or release, such as:

- A request management system creating a test build.
- A release tool requesting a project to deploy an approved version.
- An orchestration system needing to run integration checks after another component completes.

General flow:

~~~mermaid
sequenceDiagram
    participant X as External system
    participant G as GitLab Trigger API
    participant P as Project pipeline
    participant R as Runner
    X->>G: POST token, ref, variables
    G->>G: Authenticate token and validate ref
    G->>P: Create pipeline source=trigger
    G-->>X: Return pipeline info
    P->>R: Schedule jobs
    R->>P: Update job statuses
    X->>G: Query pipeline by ID (if needed)
~~~

The API response confirms that the pipeline was created and provides an ID or URL for tracking. That does not mean the jobs have succeeded. If the external system needs the final outcome, it must poll the pipeline by ID using the appropriate API or receive a callback from a purpose-built integration mechanism.

Do not repeatedly call the API in a tight loop without a clear response. Save the created pipeline ID and use that ID to query status. If a request times out after GitLab has already created the pipeline, check history or related status before resending to avoid creating duplicate pipelines.

### Managing trigger tokens

A trigger token is a secret capable of triggering pipelines, so manage it like any credential:

1. Create a separate token for each integration or purpose so they can be revoked independently.
2. Store tokens in the external system's secret manager or a protected CI/CD variable; avoid committing tokens into source code.
3. Restrict access to the token and to the logs of the request-sending system.
4. Monitor for unusual activity and rotate tokens according to credential management procedures.
5. Revoke a token when the integration is decommissioned or when token exposure is suspected.

If a token is exposed, others can trigger pipelines within the project's permissions and policies. They could consume runner capacity, produce artifacts, or launch jobs that affect environments. Therefore, pipelines receiving triggers must validate inputs and protect steps with external side effects.

## 5. Child pipelines in the same project

A child pipeline is a separate pipeline created by a trigger job in a parent pipeline. Both pipelines belong to the same project and usually share the same commit/ref, but they have separate pipeline configurations. This model is useful when configurations grow large, can be split by component, or require dynamically generated pipeline configurations.

Example of a parent pipeline invoking a child configuration located in the repository:

~~~yaml
stages:
  - validate
  - components

validate:
  stage: validate
  script:
    - echo "Validate repository"

run_component_pipeline:
  stage: components
  trigger:
    include:
      - local: ci/component-pipeline.yml
    strategy: mirror
~~~

The ci/component-pipeline.yml file is the child pipeline's configuration. Jobs in the child pipeline can identify their source using:

~~~yaml
child_job:
  script:
    - echo "Running child pipeline job"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
~~~

In a parent-child pipeline, the child pipeline's CI_PIPELINE_SOURCE is parent_pipeline. The trigger job in the parent pipeline establishes the relationship between the two pipelines; the child pipeline can have its own stages and jobs.

On GitLab versions supporting strategy: mirror, the status of the trigger job reflects the child pipeline's status and the parent pipeline can wait for the child pipeline to finish. On older versions, strategy: depend was used for waiting and mirroring status; check the capabilities of your running version. If strategy is omitted, the trigger job may complete right after the child pipeline is created, without necessarily waiting for the entire child pipeline to finish.

### Dynamically generated child pipelines

A job can generate a YAML configuration file and then use that job's artifact to start a child pipeline:

~~~yaml
generate_child_config:
  stage: validate
  script:
    - ./generate-ci-config.sh > generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run_generated_child:
  stage: components
  needs:
    - job: generate_child_config
      artifacts: true
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: mirror
~~~

In this example, the first job generates the configuration and saves the file as an artifact. The trigger job downloads that artifact via needs, and GitLab uses the configuration file as the child pipeline definition. Ensure the generated file is valid YAML and contains only permitted configuration; never inject untrusted data directly into executable YAML content.

## 6. Multi-project pipelines: triggering pipelines in another project

A multi-project pipeline allows a pipeline in a source project to trigger a pipeline in a target project. This is an appropriate structure when multiple repositories contribute to a single product or when a dedicated project handles deployments.

Example of an application project invoking a deployment project:

~~~yaml
trigger_deployment_project:
  stage: deploy
  trigger:
    project: platform/deployment
    branch: main
    strategy: mirror
~~~

In this configuration:

- project is the path of the target project, consisting of namespace and project name.
- branch is the ref to run in the target project.
- strategy: mirror tells the trigger job to reflect the target pipeline's status on GitLab versions supporting this option.

The target pipeline is a separate pipeline with its own ID, jobs, runners, and artifacts. CI_PIPELINE_SOURCE in the target pipeline is pipeline. Both the source pipeline and target pipeline can be monitored independently in the GitLab UI.

### Permissions in multi-project pipelines

The user or mechanism starting the source pipeline must have appropriate permissions to create a pipeline in the target project. Verify the permissions of the user running the pipeline, target project access permissions, and instance/project CI_JOB_TOKEN policies when configuring cross-project integrations. Do not assume that having Developer access in the source project grants permission to run pipelines in the target project.

Multi-project pipelines rely on trigger relationships between projects. If the source pipeline needs to pass information such as commit SHA, artifact version, or deployment environment, declare variables explicitly in the trigger job and verify how the target pipeline receives them. Do not pass secrets through unprotected variables or log secret values.

~~~yaml
trigger_deployment_project:
  stage: deploy
  variables:
    SOURCE_PROJECT: "$CI_PROJECT_PATH"
    SOURCE_COMMIT: "$CI_COMMIT_SHA"
  trigger:
    project: platform/deployment
    branch: main
    strategy: mirror
~~~

If the target pipeline needs to access resources in the source project using CI_JOB_TOKEN, check the allowlist and corresponding job token permissions. These permissions are managed at the project/instance level and may vary across GitLab versions.

## 7. Choosing the right integration model

| Need | Suitable mechanism | Considerations |
|---|---|---|
| An application outside GitLab needs to create pipelines and call multiple API features. | Pipelines API with API access token | Token has broader permissions; grant minimum required scopes and role. |
| An external system only needs to trigger a pipeline on a ref and pass variables. | Trigger endpoint with pipeline trigger token | Dedicated token for triggers; protect the token and validate input variables. |
| Split a large pipeline into sub-configurations within the same repository. | Child pipeline with trigger:include | Easy to separate by component; child pipeline has source parent_pipeline. |
| One project needs to trigger a build or deploy in another repository. | Multi-project pipeline with trigger:project | Check permissions in the target project and downstream pipeline status. |
| A job needs to invoke another pipeline using the job's temporary credential. | Trigger API with CI_JOB_TOKEN, if supported by endpoint and project policy | Short-lived token; verify permissions and corresponding pipeline source. |

A quick guide to choosing:

- Choose a child pipeline when you want to split one repository's configuration into parts that can run independently.
- Choose a multi-project pipeline when responsibility or ownership boundaries lie in different projects.
- Choose a trigger token when an external system needs a simple credential to request a pipeline run.
- Choose the Pipelines API when the integration needs broader pipeline management capabilities and can securely protect an API access token.

## 8. Monitoring and troubleshooting triggered pipelines

After calling the API or running a trigger job, monitor both pipeline creation and job execution:

1. **Verify the request:** check the HTTP status and response body. Authentication errors, invalid refs, or incorrect project IDs must be handled on the request side.
2. **Record pipeline identifiers:** log the pipeline ID, project, ref, and commit SHA for traceability.
3. **Check the source:** confirm CI_PIPELINE_SOURCE is api, trigger, pipeline, or parent_pipeline as expected for the chosen mechanism.
4. **Check job conditions:** check whether rules:if, workflow:rules, and input variables caused expected jobs to be skipped.
5. **Monitor downstream jobs:** open the related pipeline and jobs to inspect statuses, runners, and logs.
6. **Verify outputs:** if the pipeline builds or deploys, check artifacts and target environments before considering the request complete.

| Symptom | Possible cause | What to check |
|---|---|---|
| API returns authentication or permission error | Wrong, expired, or revoked token, or token creator lost permissions. | Check token type, scopes, project, and ref permissions. |
| API cannot find project or ref | Wrong project ID/path, ref does not exist yet, or improper URL encoding. | Verify project ID, branch/tag, and URL encoding if using a project path. |
| Pipeline created but expected jobs are missing | rules or workflow:rules excluded the jobs from the pipeline. | Check CI_PIPELINE_SOURCE, ref, and input variables. |
| Target pipeline does not run in multi-project setup | Initiator lacks permissions in the target project or trigger config is wrong. | Check user permissions, project path, branch, and job token policies. |
| Trigger job finishes while child pipeline is still running | Not using a strategy that waits for downstream results. | Use strategy: mirror on supported versions if parent status should reflect the child pipeline. |
| Pipeline created multiple times | System retried request after a timeout without checking the previous creation. | Store the pipeline ID and check status before resending. |

A successful API response proves only that GitLab accepted or created the pipeline for the request. To confirm a deployment succeeded, you must monitor the jobs and verify the target environment.

## 9. Self-check

**Scenario 1:** An external system calls POST /projects/:id/trigger/pipeline with a pipeline trigger token. What is the pipeline's CI_PIPELINE_SOURCE value?

Answer: trigger. If using the Pipelines API endpoint to create a pipeline with an API access token, the source is usually api.

**Scenario 2:** A trigger job invokes ci/child.yml in the same repository using trigger:include. What source does the child pipeline have?

Answer: parent_pipeline. This is a child pipeline created from a parent pipeline.

**Scenario 3:** An application project triggers a pipeline in the platform/deployment project using trigger:project. What source does the target pipeline have?

Answer: pipeline. This is a multi-project pipeline.

**Scenario 4:** The API returns pipeline details and an ID. Can you conclude that the application deployed successfully?

Answer: Not yet. The response confirms the pipeline was created. You need to monitor pipeline status, deployment jobs, and verify the target environment.

**Scenario 5:** Why should you not put a trigger token in the query string?

Answer: URLs can appear in history, proxies, or access logs. Pass the token in the POST body and store it in a secret store or protected CI/CD variable.

Once you can distinguish pipeline creation APIs, trigger tokens, child pipelines, and multi-project pipelines, you can connect GitLab with external systems and split CI/CD workflows across multiple repositories. Controlling pipeline sources, refs, input variables, and access permissions keeps trigger flows traceable and safe to operate.
