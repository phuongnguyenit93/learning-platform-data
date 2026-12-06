# Pipeline Trigger Tokens and Their Scope

This lesson belongs to the **Schedules and Triggers** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

A pipeline trigger token lets an external system ask GitLab to run a pipeline for a project's branch or tag. For example, Jenkins, a webhook, or a release service can call the GitLab API after completing an event. The token authenticates the request at the project's pipeline trigger scope; GitLab creates a pipeline and sets its trigger source to **trigger**.

Crucially, this token represents the project access permissions of the user who created it. Its effective scope therefore depends on the project owning the token, the requested ref, and the permissions the token owner holds in that project. If the token is exposed, unauthorized parties can trigger pipelines off-schedule and affect any actions the pipeline is permitted to perform.

After this lesson, you will be able to:

- Create, use, inspect, and revoke pipeline trigger tokens.
- Call the **POST /projects/:id/trigger/pipeline** endpoint with a token and ref.
- Explain how a token is bound to a project and its creator's permissions.
- Distinguish trigger tokens from **CI_JOB_TOKEN**, personal access tokens, and pipeline schedules.
- Pass parameters via pipeline inputs or CI/CD variables.
- Use **CI_PIPELINE_SOURCE** to identify pipelines triggered by a trigger token.
- Protect tokens, restrict refs, and troubleshoot common API errors.

## 1. What are pipeline trigger tokens used for?

A trigger token is a credential dedicated to the Pipeline Triggers API endpoint. A system holding the token can send a POST request to create a pipeline in the project that owns the token. The request specifies the branch or tag to run using the **ref** field.

Common scenarios:

- Another CI system finishes a build and wants GitLab to run tests or subsequent deployments.
- A webhook receives an event from an external system and triggers the project's pipeline.
- A release system wants to run a pipeline on a newly created version tag.
- An internal orchestrator wants to pass an environment choice or test mode into a pipeline.

Trigger tokens fit when the caller is outside GitLab or needs a dedicated credential solely to trigger the target project's pipeline. It is not a general-purpose token to read source code, edit issues, or call arbitrary GitLab APIs.

## 2. Scope and permissions of a trigger token

Each trigger token is created inside a specific project. When calling the API, the project ID or URL-encoded path identifies the target project; the token must belong to that project.

The token **impersonates the project access and permissions of the user who created it**. This has several implications:

- The token is created by someone with permissions in the project, and requests are processed under that user's permissions.
- Protected branch/tag access and environment protection controls still apply.
- The token never grants higher permissions than its owner holds.
- When the token creator loses permissions or changes roles, you must review the token and pipelines depending on it.
- A token from project A cannot serve as a shared credential to trigger pipelines in project B; create a token in target project B instead.

To create a trigger token through the UI, a user needs the **Maintainer** or **Owner** role in the project. Tokens are created at:

**Project → Settings → CI/CD → Pipeline trigger tokens → Add new token**

Enter a description to identify the system using the token, then generate and store the token value in an appropriate secret manager. The UI shows the full token only to its creator; tokens created by other members display only the first four characters for identification.

### Token scope does not equal deploy permission

A trigger token can create a pipeline for a ref the token owner is permitted to use, but that does not automatically bypass release controls. Protected branches, protected tags, protected environments, approval rules, deploy permissions, and pipeline rules still apply.

For example, if a pipeline has a production deploy job, restrict the job with rules on trusted refs and configure a protected production environment. Never treat holding a trigger token as a reason to bypass approvals or deployment permissions.

## 3. Creating trigger tokens and managing their lifecycle

You can create tokens in the project UI or via the trigger token management API. Common management endpoints:

| Action | Endpoint | Purpose |
|---|---|---|
| List tokens | **GET /projects/:id/triggers** | View the project's trigger tokens; token details are shown according to the caller's permissions. |
| Create token | **POST /projects/:id/triggers** | Create a new token with a description field. |
| View one token | **GET /projects/:id/triggers/:trigger_id** | Inspect token details by ID. |
| Update description | **PUT /projects/:id/triggers/:trigger_id** | Update the description to reflect the system using it. |
| Delete token | **DELETE /projects/:id/triggers/:trigger_id** | Revoke a token that is no longer needed. |

Example creating a token via the management API:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_ADMIN_TOKEN" \
  --form "description=external-release-service" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers"
~~~

The management API requires an access token with sufficient permissions to administer trigger tokens. This is an administrative step, distinct from using a trigger token to create a pipeline. The creation response contains the token value; transfer it directly to a secret manager or protected CI/CD variable store, and do not save the response in logs or artifacts.

When a token is no longer needed, revoke it in **Settings → CI/CD → Pipeline trigger tokens** or via the DELETE endpoint. A revoked token cannot be restored; if the integration needs to continue, create a new token and update the calling system before deleting the old token.

Set clear descriptions naming the system and purpose, such as **nightly-integration-gateway** or **release-orchestrator**. Periodically review descriptions, last-used timestamps, and owners to identify unused tokens.

## 4. Calling the Pipeline Triggers API

Pipeline trigger endpoint:

**POST /api/v4/projects/:id/trigger/pipeline**

Required and optional fields:

| Field | Required | Meaning |
|---|---|---|
| **id** | Yes | Project ID or URL-encoded project path. |
| **ref** | Yes | Branch or tag name to run. |
| **token** | Yes | Trigger token of the target project. |
| **inputs** | No | Pipeline inputs declared in the configuration. |
| **variables** | No | Pipeline variables as name/value pairs. |

Example using cURL with multipart form data:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$PIPELINE_TRIGGER_TOKEN" \
  --form "ref=main" \
  "$GITLAB_URL/api/v4/projects/$TARGET_PROJECT_ID/trigger/pipeline"
~~~

The request sends the token in the form body. Do not use GET to create a pipeline. You can use a numeric project ID or URL-encoded project path; the ref must be an existing branch or tag in the target project.

If the request succeeds, the API returns details of the newly created pipeline, including pipeline ID, ref, initial status, and source. With a trigger token, the **source** field has the value **trigger**.

### Passing variables to the triggered pipeline

You can pass CI/CD variables in the form **variables[KEY]=VALUE**:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$PIPELINE_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "variables[RUN_SMOKE_TESTS]=true" \
  --form "variables[DEPLOY_REGION]=ap-southeast-1" \
  "$GITLAB_URL/api/v4/projects/$TARGET_PROJECT_ID/trigger/pipeline"
~~~

Variables passed in a trigger request have high precedence and can override variables of the same name at other levels. Therefore:

- Avoid names colliding with predefined variables such as **CI_COMMIT_SHA** or **CI_PIPELINE_SOURCE**.
- Do not let callers set variables that control permissions or bypass security checks.
- Do not pass passwords or other tokens via pipeline variables when a proper secret store is available.
- Keep in mind that passed variables may be visible in pipeline/job details to users with view permissions.

### Prefer pipeline inputs for structured parameters

GitLab supports passing **pipeline inputs** through the Pipeline Triggers API. Inputs are declared in **spec:inputs** in the pipeline configuration and validated against defined types, options, or regexes.

Example pipeline configuration:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      description: "Target runtime environment"
      options: [staging, production]
      default: staging
    run-smoke-tests:
      type: boolean
      default: true
---

deploy:
  stage: deploy
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
    - if [ "$[[ inputs.run-smoke-tests ]]" = "true" ]; then ./smoke-test.sh; fi
~~~

Request passing inputs:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$PIPELINE_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "inputs[environment]=staging" \
  --form "inputs[run-smoke-tests]=true" \
  "$GITLAB_URL/api/v4/projects/$TARGET_PROJECT_ID/trigger/pipeline"
~~~

Input values are validated by GitLab against the declaration. If `environment=production` is passed when the configuration allows only `staging`, the request will not create a valid pipeline. Inputs fit typed control parameters with explicit allowed values; CI/CD variables remain useful for environment data or legacy integrations.

Inputs support in the trigger API was introduced in GitLab 17.10, enabled across offerings in 17.11, and became generally available in 18.1. For GitLab Self-Managed, check your instance version before use. Inputs are not a place to store secrets.

## 5. Identifying pipelines triggered by a trigger token

GitLab provides predefined variables to configure jobs based on the pipeline source:

| Variable | Value or meaning |
|---|---|
| **CI_PIPELINE_SOURCE** | **trigger** when the pipeline is created via the Pipeline Triggers API with a trigger token. |
| **CI_PIPELINE_TRIGGERED** | **true** in pipelines triggered by a trigger token. |
| **CI_COMMIT_REF_NAME** | Branch or tag name requested to run. |
| **CI_COMMIT_SHA** | Commit SHA on which the pipeline runs. |

Example running a synchronization job only when the pipeline is called from an external system with a trigger token:

~~~yaml
external_sync:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - when: never
  script:
    - ./ci/external-sync.sh
~~~

Rules are evaluated when GitLab creates the pipeline. Ensure pipeline-level **workflow:rules** do not exclude the `trigger` source if the project needs to accept such requests.

Do not confuse the **trigger** source with **pipeline**:

- **trigger**: Pipeline Triggers API called with a pipeline trigger token.
- **pipeline**: multi-project pipeline launched with **CI_JOB_TOKEN** or the `trigger` keyword in CI/CD configuration.
- **parent_pipeline**: child pipeline created from a parent pipeline within the same project.
- **schedule**: pipeline created on a schedule.

This distinction ensures jobs run only in the right type of pipeline. For example, if a job identifies downstream pipelines triggered by another GitLab job, the condition `CI_PIPELINE_SOURCE == "pipeline"` is more appropriate than `trigger`.

## 6. How do trigger tokens, CI_JOB_TOKEN, and access tokens differ?

These credential types differ in scope and usage. Choose the token type based on the caller and required permissions.

| Mechanism | Primary purpose | Scope and characteristics |
|---|---|---|
| Pipeline trigger token | External system requests a branch/tag pipeline in the token's project. | Bound to the project and creator's permissions; pipeline gets source `trigger`; not a general API credential. |
| **CI_JOB_TOKEN** | A running job interacts with projects or triggers a multi-project pipeline. | Short-lived token issued by GitLab for the job; permissions limited by allowlist and supported endpoints; downstream pipeline is linked to upstream. |
| Personal access token (PAT) | Calls the GitLab API on behalf of a user across many operations. | Permissions depend on scopes and role; usually broader than needed if you only want to trigger pipelines. |
| Project/group access token | Automation integration requiring API permissions at project/group scope. | Has a role and scopes; fits when a system needs multiple API operations beyond creating pipelines. |
| Pipeline schedule | Runs pipelines on a recurring schedule. | Uses a schedule and its owner's identity; no external service needs to call an API each time. |

### When to use a trigger token?

Use a trigger token when an external service needs to call a simple endpoint to run a pipeline on a branch or tag of a target project. The token is created specifically for that integration and can be revoked independently.

### When to use CI_JOB_TOKEN?

If a GitLab job needs to trigger another project's pipeline, consider the **trigger** keyword or the Pipeline Triggers API with **CI_JOB_TOKEN**. This preserves the upstream/downstream link in GitLab, and the token exists only for the duration of the job. Access to the target project also depends on the allowlist configuration and supported `CI_JOB_TOKEN` permissions.

When using `CI_JOB_TOKEN` with the Pipeline Triggers API, the triggered pipeline is a multi-project pipeline with source **pipeline**. If you use a trigger token inside a job to call the API instead, the new pipeline has source **trigger** and the calling job is not linked to the upstream pipeline in the same way.

### When to use a PAT or access token?

If a system needs to create issues, read repositories, manage releases, or call many other APIs, a least-scope access token may be more suitable. If you only need to trigger pipelines, avoid issuing a PAT with broad API permissions when a trigger token meets the need.

## 7. Triggering pipelines via webhook

A webhook can call the ref-based trigger endpoint:

~~~text
https://gitlab.example.com/api/v4/projects/123/ref/main/trigger/pipeline?token=<trigger-token>
~~~

In this URL format, `main` is the ref of the project receiving the trigger. If the ref name contains slashes, it must be URL-encoded. Because the token is in the query string, it risks appearing in proxy logs, URL history, or monitoring systems; use this format only when required by the webhook sender and with proper log protection. Whenever you control the request, prefer POST form bodies as shown earlier.

In a pipeline created by a webhook, GitLab provides the file variable **TRIGGER_PAYLOAD** containing the webhook payload and request variables/inputs. You can read its contents with:

~~~sh
cat "$TRIGGER_PAYLOAD"
~~~

The payload is provided as a file-type variable and is subject to file-type variable size limits. If the payload is too large, pipeline creation may fail. Reduce the webhook payload or use another suitable endpoint when passing large data.

Do not use **pipeline events** webhooks to directly trigger another pipeline if doing so could create a loop: the newly created pipeline can emit another pipeline event. GitLab may reject requests to prevent trigger loops. Choose intentional webhook events such as push or tag events and design loop-prevention checks.

## 8. Protecting trigger tokens

A trigger token is a secret that lets anyone holding it ask GitLab to execute pipelines under the token owner's project permissions. If the pipeline includes jobs that read CI/CD variables, deploy, publish packages, or push images, an exposed token becomes an entry point to those operations.

Apply these principles:

1. **Store in a secret manager or masked CI/CD variable.** For tokens used only on protected refs, mark the variable as protected.
2. **Do not commit tokens to repositories.** Never hardcode tokens in Dockerfiles, shell scripts, `.gitlab-ci.yml`, issues, or public docs.
3. **Prefer POST bodies.** Avoid putting tokens in query strings because URLs can be logged.
4. **Disable shell tracing when using tokens.** Avoid `set -x`, `echo`, or printing the entire environment.
5. **Create separate tokens per integration.** Do not share one token across unrelated systems so you can revoke one individually if retired or exposed.
6. **Restrict refs and jobs.** Use rules, protected branches/tags, and protected environments so sensitive work runs only from appropriate refs.
7. **Do not pass other secrets via variables.** Use secret providers or protected variables for credentials jobs actually need.
8. **Review and revoke.** Check descriptions, owners, and last-used dates; revoke tokens no longer needed.

Example using a token stored in a masked variable of a source-project job:

~~~yaml
request_target_pipeline:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - >
      curl --fail --silent --show-error
      --request POST
      --form "token=$TARGET_PIPELINE_TRIGGER_TOKEN"
      --form "ref=main"
      --form "inputs[environment]=staging"
      "$TARGET_GITLAB_URL/api/v4/projects/$TARGET_PROJECT_ID/trigger/pipeline"
~~~

`TARGET_PIPELINE_TRIGGER_TOKEN`, `TARGET_GITLAB_URL`, and `TARGET_PROJECT_ID` are supplied via CI/CD variables. Provide the token only to the jobs and refs that need it. If a job runs from an untrusted merge request, do not expose protected variables or sensitive trigger rights in that environment.

## 9. Troubleshooting trigger API calls

| Outcome or symptom | Possible cause | Resolution |
|---|---|---|
| 401 Unauthorized | Token invalid, revoked, or sent incorrectly. | Verify secret variable, confirm token belongs to the right project, and check form fields. |
| 404 Not Found | Wrong endpoint, wrong project ID/path, or using a PAT instead of a trigger token on this endpoint. | Use the Pipeline Triggers API, correct target project, and a trigger token. |
| 400 Bad Request | Ref does not exist, invalid input, or workflow config excludes the `trigger` source. | Check branch/tag, `spec:inputs`, and `workflow:rules`. |
| 403 Forbidden with webhook | A pipeline-event webhook may be causing a loop, or the request is unauthorized. | Use an appropriate webhook event and verify the token owner's permissions. |
| Pipeline created but required jobs do not run | `rules` based on `CI_PIPELINE_SOURCE` do not match `trigger`. | Check `CI_PIPELINE_SOURCE`, `CI_PIPELINE_TRIGGERED`, and job rules. |
| Job receives unexpected variable values | Trigger variables have high precedence and override same-named variables. | Use validated pipeline inputs; avoid colliding with critical variable names. |
| Pipeline lacks production deploy permission | Token owner lacks permission or protected environment requires approval. | Review owner permissions, protected refs, and deployment approvals. |
| Request succeeds but pipeline is not linked to source pipeline | A trigger token was used from another job to call the API. | If a downstream link is needed, consider `CI_JOB_TOKEN` and the `trigger` keyword. |

When inspecting responses, log the HTTP code, error message, and pipeline URL/ID if present; do not log the token or full request containing secrets. If the API returns 400, check `workflow:rules` as well: a rule excluding `CI_PIPELINE_SOURCE == "trigger"` can prevent pipeline creation even with a valid token.

## 10. Trigger token rollout workflow

When integrating an external system with GitLab:

1. **Choose the target project and ref:** identify exactly where the pipeline should run.
2. **Determine required permissions:** pick a token creator with appropriate permissions, especially for protected branches/tags and environments.
3. **Create a dedicated token:** give it a description naming the integrating system and purpose.
4. **Store the secret:** place the token in a secret manager or masked/protected CI/CD variable.
5. **Declare inputs:** use `spec:inputs` for pipeline parameters requiring validation; use variables only where appropriate.
6. **Call the POST endpoint:** pass token, ref, and inputs/variables in the request body.
7. **Inspect the response:** verify pipeline ID, ref, status, and source `trigger`.
8. **Verify rules:** ensure workflow and jobs allow the required `trigger` source.
9. **Verify release permissions:** protected refs, protected environments, and approval rules still apply.
10. **Monitor operations:** review logs and last-used timestamps; revoke the token when the integration ends or exposure is suspected.

## 11. Self-check

**Scenario 1:** An external service needs to run a pipeline on the `main` branch of the `deployment` project. In which project should the token be created?

Answer: create the token in the `deployment` project, because trigger tokens belong to the target project where the trigger endpoint creates pipelines.

**Scenario 2:** A Maintainer creates a trigger token, and later their role in the project is downgraded to Developer. The pipeline needs to deploy to a protected environment restricted to Maintainers. Will the token bypass that restriction?

Answer: no. A trigger token impersonates the creator's project permissions. Protected environments and deploy permissions still apply; the token cannot elevate privileges.

**Scenario 3:** A trigger request passes `variables[CI_PIPELINE_SOURCE]=push`. Why is this a dangerous design?

Answer: pipeline variables have high precedence and can override variables of the same name, tricking jobs into misidentifying the pipeline source and taking unintended logic paths. Never override predefined variables; use typed and constrained inputs for control parameters.

**Scenario 4:** A GitLab job needs to trigger a pipeline in another project and display the upstream/downstream relationship in GitLab. Which mechanism should be considered?

Answer: use the `trigger` keyword with `CI_JOB_TOKEN`, or the Pipeline Triggers API authenticated with `CI_JOB_TOKEN`. This creates a multi-project pipeline linked to the upstream job.

**Scenario 5:** Why should the token be sent in a POST form body rather than a query string?

Answer: URLs can appear in access logs, proxy logs, history, or monitoring systems. A POST body reduces the risk of leaking the token via URLs; you still need masked variables and to avoid shell tracing.

**Scenario 6:** The API returns 400 even though the token is valid and the branch exists. What could be a cause in `.gitlab-ci.yml`?

Answer: `workflow:rules` may be excluding pipelines when `CI_PIPELINE_SOURCE` equals `trigger`. Inspect workflow rules and allow the `trigger` source if the integration needs to run.

Pipeline trigger tokens provide a simple bridge between external systems and GitLab CI/CD. A token is bound to a project and its creator's permissions; requests select a ref and can pass inputs or variables. By choosing the right token type, keeping secrets safe, and letting protected refs/environments enforce release boundaries, pipelines can be triggered automatically while maintaining clear permission boundaries.

## References

- [GitLab: Trigger pipelines with the API](https://docs.gitlab.com/ci/triggers/)
- [GitLab Pipeline Triggers API](https://docs.gitlab.com/api/pipeline_triggers/)
- [GitLab Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
