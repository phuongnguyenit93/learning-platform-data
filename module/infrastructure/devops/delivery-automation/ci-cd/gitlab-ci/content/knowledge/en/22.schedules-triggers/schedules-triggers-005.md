# Triggering from Another Pipeline or External System

GitLab CI/CD can receive requests to run a pipeline from multiple sources: a pipeline in another project, a build system like Jenkins, a webhook, or a release orchestration service. To choose the right integration approach, you need to distinguish **trigger tokens**, **`CI_JOB_TOKEN`**, and tokens used with the Pipelines API. All three mechanisms can create pipelines, but they differ in permissions, lifetime, source state, and how GitLab links the new pipeline to the job that invoked it.

In the module focused on designing pipelines with **.gitlab-ci.yml**, selecting the right trigger mechanism ensures jobs receive the right inputs, run on the intended ref, and preserve audit traceability. This lesson focuses on pipeline-to-pipeline triggers and external systems; recurring schedules are configured separately via Pipeline schedules.

## 1. Choosing a trigger mechanism by caller source

Not every request to run a pipeline requires the same token type:

| Caller source | Appropriate mechanism | `CI_PIPELINE_SOURCE` | Relationship to calling pipeline |
|---|---|---|---|
| A job in project A triggers project B via `trigger:project` | `trigger` keyword in `.gitlab-ci.yml` | `pipeline` | GitLab displays the downstream pipeline in A's pipeline graph. |
| A job in project A calls the API to trigger project B | `CI_JOB_TOKEN` via Pipeline Triggers API | `pipeline` | The new pipeline is linked to the pipeline containing the calling job. |
| Jenkins, release system, or host outside GitLab | Pipeline trigger token via Pipeline Triggers API | `trigger` | Pipeline is created in the target project without an automatic link to a GitLab upstream pipeline. |
| Webhook from another system | Trigger token via webhook trigger URL | `trigger` | Webhook payload can be read in the pipeline via `TRIGGER_PAYLOAD`. |
| Service needing to create pipelines and use broader API permissions | Access token via Pipelines API | `api` | Pipeline is created as an API pipeline; not a downstream linked via `CI_JOB_TOKEN`. |

For integrations that simply ask a branch or tag to run a pipeline, a **Pipeline trigger token** is usually sufficient. When a GitLab job calls another project and needs to preserve the upstream/downstream link, **`CI_JOB_TOKEN`** is the better fit. Use an access token with the API scope only when the integration genuinely needs other API operations beyond triggering pipelines.

## 2. Triggering another project with `trigger` in `.gitlab-ci.yml`

If both projects use GitLab CI/CD, you can declare the downstream pipeline directly in configuration. GitLab creates a trigger job (bridge job) and starts a pipeline in the target project.

Example of an application project triggering a deployment pipeline:

~~~yaml
stages:
  - test
  - deploy

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh

trigger_staging_deploy:
  stage: deploy
  variables:
    RELEASE_COMMIT: "$CI_COMMIT_SHA"
    UPSTREAM_PROJECT: "$CI_PROJECT_PATH"
  trigger:
    project: platform/deployment
    branch: main
    strategy: mirror
    inputs:
      environment: staging
      version: "$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

In this example:

- **project** is the full path of the downstream project.
- **branch** selects the branch or tag in the target project on which to create the pipeline.
- **variables** at the trigger job level pass CI/CD variable values downstream.
- **inputs** pass typed, validated parameters declared in the downstream configuration.
- **strategy: mirror** makes the trigger job wait for and mirror the downstream pipeline's status. This option is supported starting in GitLab 18.2; on older instances, check the YAML reference for your specific version.

The user initiating the upstream pipeline must have permission to create pipelines in the downstream project. Otherwise, the trigger job fails when GitLab attempts to create the downstream pipeline. Adding a project to the job token allowlist does not automatically grant users permission to create pipelines.

### Declaring inputs in the downstream project

The `platform/deployment` project can declare inputs in its `.gitlab-ci.yml` file:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      options:
        - staging
        - production
      default: staging
    version:
      type: string
      description: "Commit SHA or image version to deploy"
---
stages:
  - deploy

deploy_application:
  stage: deploy
  script:
    - ./scripts/deploy.sh "$[[ inputs.environment ]]" "$[[ inputs.version ]]"
  environment:
    name: "$[[ inputs.environment ]]"
~~~

**spec:inputs** defines names, types, descriptions, default values, and valid options. GitLab validates values before creating the pipeline, catching mistakes like sending **prod** when only **staging** or **production** is accepted.

**trigger:inputs** is supported starting in GitLab 17.11. If the downstream project has not declared a given input, do not send that input from upstream. For integrations spanning multiple GitLab versions, verify **inputs** support in both the source and target projects.

### When to use variables vs. inputs?

| Criterion | CI/CD variables | Pipeline inputs |
|---|---|---|
| Purpose | Passing environment values or maintaining compatibility with legacy configurations. | Parameterizing pipeline configuration with an explicit contract. |
| Type and choice validation | Mostly validated by scripts or job logic. | Provides type, options, default, and built-in validation. |
| Scope | Can be consumed by multiple jobs via inheritance rules. | Explicitly referenced using input syntax. |
| Precedence | Variables passed from upstream can override same-named values downstream. | Do not act as normal environment variables unless explicitly referenced. |
| Confidential data | Should not be used to pass secrets this way. | Do not use inputs to pass secrets; use a secret manager or protected variables in the target project. |

For new pipelines, prefer inputs for selections like environment, version, test mode, or service group. Use variables when downstream genuinely expects environment variables or needs compatibility with existing pipelines.

## 3. Creating a Pipeline trigger token for external systems

A pipeline trigger token enables an external system to ask a GitLab project to create a pipeline for a branch or tag. The token is bound to the project and runs under the project access permissions of the token creator. The creator needs the Maintainer or Owner role in the project.

### Creating a token in the GitLab UI

1. Open the project to be triggered.
2. Go to **Settings > CI/CD**.
3. Expand the **Pipeline trigger tokens** section.
4. Select **Add new token**.
5. Enter a description for the calling system, e.g., **jenkins-release**.
6. Create the token and copy its full value to store in the external system's secret store.

GitLab shows the full token only to its creator; other members see only the first four characters. Create a separate token per integration so usage can be attributed and revoked independently.

### Calling the API with cURL

The pipeline trigger endpoint is:

~~~text
POST /api/v4/projects/:id/trigger/pipeline
~~~

The request requires a token and a ref. Example command run from Jenkins or a release host:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$GITLAB_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "inputs[environment]=staging" \
  --form "inputs[version]=$RELEASE_VERSION" \
  "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID/trigger/pipeline"
~~~

The variables in this example are provided by the calling system's secret store or secure configuration:

- **GITLAB_URL**: **https://gitlab.com** or a GitLab Self-Managed URL.
- **GITLAB_PROJECT_ID**: numeric ID of the target project.
- **GITLAB_TRIGGER_TOKEN**: the created pipeline trigger token.
- **RELEASE_VERSION**: version to pass into the pipeline.

**ref** is the branch or tag name in the target project. The branch/tag must exist, and the token creator must have required permissions for protected refs. If the ref name contains slashes, pass it via a form field so cURL encodes it properly.

For legacy systems not yet using inputs, you can pass CI/CD variables:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$GITLAB_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "variables[UPSTREAM_SYSTEM]=jenkins" \
  --form "variables[RELEASE_VERSION]=$RELEASE_VERSION" \
  "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID/trigger/pipeline"
~~~

Variables sent in the request have high precedence and can override variables of the same name in the target pipeline. Do not let external systems set variables that affect permissions, protection rules, or release behavior unless the project strictly validates that data. For new configurations, clearly defined inputs are easier to validate.

Do not pass masked variables by forwarding variables to a multi-project pipeline: the source project's masking settings do not carry over to the target project, so values could appear unmasked in downstream logs. Keep secrets in the target project or a secret manager to which downstream jobs are granted access.

The trigger API introduced inputs support under a feature flag in GitLab 17.10; inputs were enabled across offerings in GitLab 17.11 and became generally available in GitLab 18.1. On older instances, use the parameter mechanism supported by that version.

## 4. How trigger tokens differ from CI_JOB_TOKEN and access tokens

These three token types are often confused because all can participate in pipeline creation:

| Token | Lifecycle and permissions | API/usage | Pipeline source |
|---|---|---|---|
| Pipeline trigger token | Used to trigger pipelines in the project; acts with the token creator's project permissions. | `POST /projects/:id/trigger/pipeline`, sending token and ref. | `trigger` |
| `CI_JOB_TOKEN` | Short-lived token generated for a job, expiring when the job ends; permissions scoped by initiator and allowlist. | Used with the Pipeline Triggers API to trigger another project. | `pipeline` |
| PAT or Project/Group Access Token with API scope | Token with broader API rights based on scopes and role; requires lifecycle management as a long-lived credential. | `POST /projects/:id/pipeline` of the Pipelines API. | `api` |

If you call the Pipeline Triggers API with **`CI_JOB_TOKEN`**, GitLab links the new pipeline to the pipeline containing the job that made the request. The downstream pipeline appears in the pipeline graph, and **`CI_PIPELINE_SOURCE`** in the target pipeline is **`pipeline`**.

If you use a Pipeline trigger token inside a job to call the same endpoint, the downstream pipeline is not linked to the upstream pipeline. **`CI_PIPELINE_SOURCE`** is **`trigger`** and **`CI_PIPELINE_TRIGGERED`** is set to **`true`**.

Therefore:

- Use a trigger token for Jenkins, webhooks, or external systems that do not have `CI_JOB_TOKEN`.
- Use `CI_JOB_TOKEN` for GitLab jobs that need to trigger another project and want a clear upstream/downstream relationship.
- Use the Pipelines API with an access token when you need to create pipelines alongside other API operations that trigger tokens cannot perform.

Do not send a PAT to the trigger token endpoint simply because it has API permissions. That endpoint requires a pipeline trigger token or `CI_JOB_TOKEN`; PATs/Access Tokens are used with the Pipelines API creation endpoint.

## 5. Triggering another project from a job using CI_JOB_TOKEN

When a job in project A needs to trigger a pipeline in project B, it can call the Pipeline Triggers API with `CI_JOB_TOKEN`:

~~~yaml
trigger_deployment_project:
  stage: deploy
  image: curlimages/curl:8.12.1
  script:
    - |
      curl --fail --silent --show-error \
        --request POST \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        --form "ref=main" \
        --form "inputs[environment]=staging" \
        --form "inputs[version]=$CI_COMMIT_SHA" \
        "$CI_API_V4_URL/projects/$DEPLOY_PROJECT_ID/trigger/pipeline"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Use the **`JOB-TOKEN`** header to send `CI_JOB_TOKEN`. The token is valid only while the job is running and cannot be saved for future releases.

For project B to accept tokens from project A:

1. Open project B, the target project.
2. Go to **Settings > CI/CD > Job token permissions**.
3. Under **CI/CD job token allowlist**, add project A or the group containing project A.
4. Confirm the user who triggered the pipeline in project A is a member of project B with permission to create pipelines there.
5. If the project uses fine-grained permissions, grant the exact API permissions required.

The allowlist only permits job tokens from the source project to authenticate against the target project. It does not grant user permissions on its own. The job initiator must still have the required permissions in the target project. By default, a project's allowlist includes only itself; do not open it to all projects without a clear operational reason.

### When to use `trigger:project` instead of the API?

If the goal is simply to trigger a downstream project and the configuration already lives in **.gitlab-ci.yml**, the **`trigger:project`** keyword is usually much easier to read than a cURL command. It makes the relationship explicit in the pipeline graph and avoids managing API endpoints manually.

Use `CI_JOB_TOKEN` via the API when you need to look up a project ID dynamically, choose a ref or parameters from runtime data, or make the request from a script. Do not place a long-lived trigger token inside an internal job if `CI_JOB_TOKEN` already meets the requirement.

## 6. Creating pipelines via the Pipelines API with an access token

The Pipelines API provides a standard pipeline creation endpoint:

~~~text
POST /api/v4/projects/:id/pipeline
~~~

This endpoint fits when an orchestrator needs to create pipelines while also using other API functions. It requires an access token with the appropriate API scope and permission to create pipelines in the target project.

Example:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --form "ref=main" \
  --form "variables[RELEASE_VERSION]=$RELEASE_VERSION" \
  "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID/pipeline"
~~~

The Pipelines API also supports **inputs** to create pipelines with values validated against **spec:inputs**:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"ref":"main","inputs":{"environment":"staging","run_smoke_tests":true}}' \
  "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID/pipeline"
~~~

Inputs in the Pipelines API became generally available in GitLab 18.1. Check the instance version and target project schema before sending requests.

An access token can carry broader permissions than needed just to trigger pipelines. If you only need to launch a branch or tag, prefer a trigger token. If using an access token, create one with minimal scopes, restrict it to the project, store it in a secret manager, and establish a rotation/revocation schedule.

## 7. Triggering pipelines via webhook

Another system can send a webhook on a push or tag. GitLab supports webhook trigger URLs in the format:

~~~text
https://gitlab.example.com/api/v4/projects/<project_id>/ref/<ref_name>/trigger/pipeline?token=<trigger_token>
~~~

In this URL:

- **project_id** is the target project ID.
- **ref_name** is the branch or tag on which the pipeline will run.
- **trigger_token** is the target project's Pipeline trigger token.

If the ref contains slashes, URL-encode the ref. The ref value in the URL takes precedence over **`ref_name`** in the webhook payload.

When a pipeline is created from a webhook trigger, GitLab provides the **`TRIGGER_PAYLOAD`** variable as a file-type variable. It contains the entire request body along with the API call's variables and inputs. Scripts can parse the file with a JSON parser to extract needed fields:

~~~yaml
process_external_event:
  stage: verify
  image: alpine:3.22
  before_script:
    - apk add --no-cache jq
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
  script:
    - test -f "$TRIGGER_PAYLOAD"
    - jq -r '.project.path_with_namespace // "unknown-project"' "$TRIGGER_PAYLOAD"
    - jq -r '.ref // "unknown-ref"' "$TRIGGER_PAYLOAD"
~~~

Do not print the entire payload to logs if the webhook might contain sensitive information or personal data. Extract only the needed fields, check types, and enforce input size limits. **`TRIGGER_PAYLOAD`** is subject to file-type variable size limits; if the payload is too large, pipeline creation may fail. For large payloads, consider the Pipelines API instead of a trigger webhook.

Do not use pipeline events as a webhook source to re-trigger pipelines uncontrollably. GitLab may reject requests to prevent webhook/pipeline loops. If a workflow needs to report results back, send an event to an orchestrator or dedicated endpoint rather than re-triggering the same pipeline from a self-amplifying event.

## 8. Controlling jobs by pipeline source

**`CI_PIPELINE_SOURCE`** lets you configure jobs to run based on what created the pipeline. Key values in this lesson:

| Value | Pipeline creation source |
|---|---|
| **trigger** | Pipeline trigger token calling the Pipeline Triggers API or webhook trigger. |
| **pipeline** | Multi-project pipeline from **trigger:project** or `CI_JOB_TOKEN` calling the Pipeline Triggers API. |
| **api** | Pipelines API creating a pipeline with an access token. |
| **parent_pipeline** | Child pipeline created from a parent-child trigger. |
| **push** | Branch or tag push. |
| **web** | User running a pipeline from the GitLab UI. |
| **schedule** | Pipeline schedule. |

Example separating webhook checks from tests triggered by another pipeline:

~~~yaml
external_event_checks:
  stage: test
  script:
    - ./scripts/check-external-event.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'

downstream_integration_tests:
  stage: test
  script:
    - ./scripts/integration-tests.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'

api_created_validation:
  stage: test
  script:
    - ./scripts/validate-release-request.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "api"'
~~~

If a job lacks a rule matching the new source, the pipeline may be created without that job. Check both pipeline-level **workflow:rules** and individual job **rules**. An earlier matching **when: never** condition can prevent pipeline creation even when the token and ref are valid.

## 9. Protecting tokens and limiting trigger permissions

A pipeline trigger token is a credential that can cause the system to execute jobs under the token creator's permissions. If leaked, an unauthorized party can trigger off-schedule pipelines, attempt to read CI/CD variables, or launch deployment jobs. Manage tokens as operational secrets:

- Create tokens only in projects that truly need to receive triggers.
- Create separate tokens per calling system; include owner and purpose in the description.
- Store tokens in the secret manager of Jenkins, the release system, or a vault; never commit them to repositories.
- If stored in GitLab CI/CD Variables, enable **Masked** and **Protected** when jobs run only on protected refs.
- Do not place tokens in URL query strings when a POST form body can be used; URLs often appear in access logs and request history.
- Do not print tokens, environment variables, or expanded commands to logs.
- Restrict allowed **ref** values on the calling side; use protected branches/tags for release pipelines.
- In **.gitlab-ci.yml**, use **rules** to restrict publish/deploy jobs to protected refs while still enforcing permissions in project settings.
- Revoke tokens immediately when an integration is retired or suspected of compromise; then create a new token and update the secret store.

Masked variables only redact values according to log-masking rules. They do not stop a script with variable access from sending the token externally. Therefore, expose tokens only to jobs and Runners your organization trusts.

For `CI_JOB_TOKEN`, the lifetime is shorter, but the token still carries permissions tied to the job initiator. Protect Runners, avoid sharing shell executors across projects of differing trust levels, and do not widen allowlists beyond what is required.

## 10. Troubleshooting common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| API returns **400 Bad Request** | **ref** does not exist, input fails type/options, or request misses a required field. | Verify branch/tag, **ref**, **spec:inputs** schema, and form/JSON formatting. |
| API returns **401 Unauthorized** | Trigger token or access token invalid, revoked, or sent in wrong field. | Confirm the right token type is used for the right endpoint; update secret store. |
| API returns **403 Forbidden** | Token creator or initiator lacks permission for project/ref; allowlist or project policy blocks request. | Check role, protected branch/tag, job token allowlist, and pipeline user permissions. |
| API returns **404 Not Found** | Using a PAT with the Pipeline Triggers API, wrong project ID, or using GET instead of POST. | Use trigger token/`CI_JOB_TOKEN` with **/trigger/pipeline**; use access token with **/projects/:id/pipeline**; verify ID and POST. |
| Multi-project trigger reports ambiguous ref | Target project has both a branch and a tag with the requested ref name. | Choose an unambiguous branch or tag name and re-trigger. |
| Pipeline created with no jobs | **workflow:rules** or **rules** do not match **CI_PIPELINE_SOURCE**. | Check source (**trigger**, **pipeline**, or **api**) and rule order. |
| Downstream pipeline missing from graph | Trigger token used instead of `CI_JOB_TOKEN`, or pipeline created independently via API. | Use **`CI_JOB_TOKEN`** if a downstream link is needed; trigger tokens do not create an upstream link. |
| Trigger job stays pending | GitLab failed to create downstream pipeline, often due to permissions, project path, or ref. | Open the bridge job, read the error message, and verify target project/ref. Trigger jobs do not use a Runner. |
| Job token rejected at target project | Source project not in allowlist or initiator lacks permissions. | Add the right project/group to the target project's allowlist and verify role. |
| **TRIGGER_PAYLOAD** does not exist | Pipeline was created via a method other than webhook trigger or request lacked a payload. | Verify trigger source and read this variable only in jobs expecting webhook payloads. |
| Webhook triggers in a loop | Pipeline event generates a new webhook that re-triggers the pipeline. | Avoid using pipeline events as triggers; add idempotency checks in the orchestrator. |

When debugging, record HTTP status, endpoint (with token redacted), project ID, ref, token type, **`CI_PIPELINE_SOURCE`**, and the error message. Never include tokens or URLs containing tokens in support tickets.

## 11. Hands-on exercise

Create two test projects—**application** and **deployment**—plus a simulated external system via shell or Jenkins. Do not use production tokens.

1. In the **deployment** project, declare **spec:inputs** for **environment** and **version**.
2. From the **application** project, create a **trigger:project** job to trigger the **main** branch of **deployment**, passing **staging** and the commit SHA as inputs.
3. Observe the downstream pipeline in the source project's graph and verify **CI_PIPELINE_SOURCE** in the target project is **pipeline**.
4. Add **application** to **deployment**'s CI/CD job token allowlist; call the Pipeline Triggers API using **`CI_JOB_TOKEN`** and compare with **trigger:project**.
5. Create a dedicated Pipeline trigger token for the external system; call the API via POST form with **ref** and inputs.
6. Verify **CI_PIPELINE_SOURCE** is **trigger** and **CI_PIPELINE_TRIGGERED** is **true** in the pipeline created by the trigger token.
7. Create a test webhook trigger and read a few fields from **TRIGGER_PAYLOAD** without printing the whole payload.
8. Test sending an invalid option input or nonexistent ref; record the HTTP status and fix.
9. Revoke the test trigger token, update or delete the secret in the calling system, and verify the old token can no longer trigger pipelines.

Record the caller source, target project, ref, token type, source variable, pipeline status, and credential owner. The exercise is complete only when you can distinguish pipelines created by a trigger token, `CI_JOB_TOKEN`, and an access token.

## 12. Self-check

- [ ] I can choose between **trigger:project**, the Pipeline Triggers API, and the Pipelines API.
- [ ] I can distinguish trigger tokens, **`CI_JOB_TOKEN`**, and access tokens with the API scope.
- [ ] I know a trigger token requires **ref** and is sent via a POST request.
- [ ] I know how to use inputs and declare **spec:inputs** in the downstream project.
- [ ] I understand variables passed from upstream can override same-named variables downstream.
- [ ] I know `CI_JOB_TOKEN` is valid only for the job duration and requires an allowlist when accessing other projects.
- [ ] I can distinguish **CI_PIPELINE_SOURCE=trigger**, **pipeline**, and **api**.
- [ ] I know when a new pipeline is linked to upstream in the pipeline graph.
- [ ] I know webhook triggers provide **TRIGGER_PAYLOAD** as a file-type variable.
- [ ] I protect tokens using secret stores, masking, protected refs, and revocation procedures.
- [ ] I inspect **workflow:rules**, **rules**, refs, and permissions when a pipeline has no jobs or is not created.

## References

- [GitLab Docs: Trigger pipelines with the API](https://docs.gitlab.com/ci/triggers/)
- [GitLab Docs: Pipeline trigger tokens API](https://docs.gitlab.com/api/pipeline_triggers/)
- [GitLab Docs: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
