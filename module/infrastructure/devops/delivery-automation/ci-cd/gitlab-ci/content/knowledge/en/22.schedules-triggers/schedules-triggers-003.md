# Calling Pipeline Creation APIs and Choosing the Right Identity

A GitLab pipeline can be launched from the UI, a schedule, a webhook, another CI system, or a running job. When calling the REST API to create a pipeline, sending the right project and ref is not enough. You must choose the right endpoint, token type, and underlying identity so the pipeline gets the proper access permissions, trigger source, and traceability.

GitLab has two common APIs: the **Pipeline Triggers API** to trigger a pipeline using a trigger token or `CI_JOB_TOKEN`, and the **Pipelines API** to create a pipeline using an access token with API permissions. The two APIs serve different purposes and use different authentication methods. Choosing the wrong token can cause the request to be rejected or cause the pipeline to run under an unintended identity.

## 1. Distinguishing the two pipeline creation APIs

| Need | Endpoint | Authentication | Typical pipeline source |
|---|---|---|---|
| External system or webhook triggers a branch/tag using a dedicated token | `POST /projects/:id/trigger/pipeline` | Pipeline trigger token | `trigger` |
| A job in one pipeline triggers a pipeline in another project | `POST /projects/:id/trigger/pipeline` | `CI_JOB_TOKEN` | `pipeline` |
| Automation service creates a pipeline using a bot/user's API permissions | `POST /projects/:id/pipeline` | Project/group access token, personal access token, or OAuth token with appropriate API scope | `api` |
| Pipeline in the same configuration needs a downstream with a clear graph relationship | `trigger` keyword in `.gitlab-ci.yml` | GitLab orchestrates the trigger job | `pipeline` with multi-project downstream |

Both the Pipeline Triggers API and Pipelines API create pipelines, but tokens cannot be swapped arbitrarily between them. For example, a pipeline trigger token is designed for the `/trigger/pipeline` endpoint; do not use it in place of an access token to call `POST /projects/:id/pipeline`.

If a GitLab job only needs to invoke a downstream project and show the upstream/downstream relationship in the pipeline graph, prefer the `trigger:project` keyword or the Pipeline Triggers API with `CI_JOB_TOKEN`. If an external system needs to create an independent pipeline and pass structured input data via the API, the Pipelines API with a bot access token may be a better fit.

## 2. Identifying the principal before choosing a token

A token is a credential; effective permissions still depend on the identity or principal the token represents, that principal's role, the target ref, and project policies.

| Token type | Identity/permissions used | When appropriate | Things to note |
|---|---|---|---|
| Pipeline trigger token | Represents the project access permissions of the token creator. | External systems, webhooks, or simple tools that need to trigger a branch/tag. | Only for the Pipeline Triggers API; an exposed token can trigger unauthorized pipelines. |
| `CI_JOB_TOKEN` | Short-lived job token carrying permissions tied to the pipeline initiator and restricted to supported endpoints. | A running job that needs to trigger a multi-project pipeline. | Valid only during job execution; target project may require an allowlist; not a general API access token. |
| Project access token | Bot identity scoped to one project with assigned role and scopes. | Services that need to call the Pipelines API for a single project. | Choose minimum role/scope, set expiration, and revoke when no longer needed. |
| Group access token | Bot identity scoped to a group. | Services that need to operate across multiple projects in a group. | Wider blast radius than a project token; do not use if only one project needs access. |
| Personal access token (PAT) | Identity of the user who owns the token. | Legacy integrations or cases with no suitable bot option. | Tied to user lifecycle and often overly broad; avoid for long-lived automation. |
| OAuth access token | Permissions granted via an OAuth application and its authorization flow. | Integrations that already use an OAuth application and require OAuth identity/delegation. | Scopes and lifetime depend on OAuth configuration; requires refresh/token lifecycle management. |

Quick selection rules:

- From one GitLab job to another project: prefer `CI_JOB_TOKEN` via the Pipeline Triggers API or the `trigger` keyword.
- From an external system that only needs to trigger a ref: use a project-specific pipeline trigger token.
- From an administrative service calling the Pipelines API: prefer a bot project access token; use a group token only when multiple projects truly need it.
- Use a PAT only for a specific reason, with a clear owner, expiration, scope, and rotation process.

## 3. Pipeline trigger token: triggering a branch or tag

A pipeline trigger token is created in the target project. The token creator needs Maintainer or Owner permissions to create one. The token represents the creator's project access permissions, so triggered pipelines run under the identity tied to the token.

In the GitLab UI, open the target project, go to **Settings > CI/CD > Pipeline trigger tokens**, create a token with a descriptive name, and store it in the caller's secret manager. Exact menu labels may vary slightly by GitLab version.

Example cURL request:

```bash
curl --fail --silent --show-error --request POST \
  --form "token=${PIPELINE_TRIGGER_TOKEN}" \
  --form "ref=main" \
  "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/trigger/pipeline"
```

Where:

- `GITLAB_URL` is the GitLab instance URL, e.g., `https://gitlab.example.com`.
- `TARGET_PROJECT_ID` is the target project ID.
- `PIPELINE_TRIGGER_TOKEN` is the trigger token stored in a secret store or masked CI/CD variable.
- `ref` is an existing branch or tag in the target project.

The project ID can be replaced with the URL-encoded project path, such as `platform%2Fpayments`. Using the numeric ID is usually simpler in integrations.

A pipeline trigger token does not require the `api` scope like an access token. It exists solely for the pipeline trigger flow. If you mistakenly pass a PAT to `/trigger/pipeline`, GitLab may return `404`; choose the right token type for the endpoint.

## 4. Passing variables or inputs when triggering a pipeline

The Pipeline Triggers API allows passing variables in the form `variables[key]=value`:

```bash
curl --fail --silent --show-error --request POST \
  --form "token=${PIPELINE_TRIGGER_TOKEN}" \
  --form "ref=main" \
  --form "variables[DEPLOY_ENV]=staging" \
  --form "variables[CHANGE_ID]=CHG-4821" \
  "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/trigger/pipeline"
```

Variables passed via the API have high precedence and can override variables of the same name configured at other scopes. Therefore, do not accept arbitrary variable names from untrusted requests, and do not let callers override variables that control permissions or deployment paths.

### Prefer pipeline inputs when supported by your version

Pipeline inputs provide a typed parameter interface with descriptions and constraints. Instead of passing everything as arbitrary environment variables, you can declare inputs in the pipeline configuration:

```yaml
spec:
  inputs:
    environment:
      type: string
      description: "Target deployment environment"
      options: [dev, staging, production]
      default: staging
    run_security_scan:
      type: boolean
      default: true
---

deploy_application:
  stage: deploy
  environment:
    name: $[[ inputs.environment ]]
  script:
    - ./ci/deploy.sh "$[[ inputs.environment ]]"
```

When calling the Trigger API, pass inputs as `inputs[name]=value`:

```bash
curl --fail --silent --show-error --request POST \
  --form "token=${PIPELINE_TRIGGER_TOKEN}" \
  --form "ref=main" \
  --form "inputs[environment]=staging" \
  --form "inputs[run_security_scan]=true" \
  "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/trigger/pipeline"
```

GitLab validates values against `spec:inputs`, such as type and options. Inputs are not a secret store; do not pass passwords, private keys, or access tokens through inputs.

**Version note:** Inputs for the Trigger API were introduced in GitLab 17.10, enabled by default on GitLab.com/Self-Managed/Dedicated in 17.11, and became generally available in 18.1. For older instances, check feature flags and version-specific documentation. If inputs are not yet supported, you can use variables, but you must validate values yourself inside the pipeline.

## 5. Using `CI_JOB_TOKEN` to trigger a multi-project pipeline

When a running job in a source project needs to trigger a pipeline in a target project, `CI_JOB_TOKEN` is usually the right choice. The token is generated by GitLab specifically for the job and revoked when the job finishes. Its permissions are tied to the user who initiated the pipeline, and it can call only a GitLab-supported subset of endpoints.

Example job calling the target project's Pipeline Triggers API:

```yaml
stages:
  - trigger

trigger_downstream:
  stage: trigger
  image: curlimages/curl:8.10.1
  variables:
    TARGET_PROJECT_ID: "24680"
    TARGET_REF: "main"
  script:
    - >-
      curl --fail --silent --show-error --request POST
      --header "JOB-TOKEN: ${CI_JOB_TOKEN}"
      --form "ref=${TARGET_REF}"
      --form "inputs[environment]=staging"
      "${CI_API_V4_URL}/projects/${TARGET_PROJECT_ID}/trigger/pipeline"
```

When authenticating with `CI_JOB_TOKEN`, the target pipeline is treated as a multi-project pipeline. The requesting job is linked to the upstream pipeline, and this relationship can appear in the pipeline graph. `CI_PIPELINE_SOURCE` in the target pipeline is `pipeline`.

### Allowlist and target project permissions

By default, the target project restricts job token access from other projects. To allow the source project to trigger a pipeline:

1. Open the target project and go to **Settings > CI/CD > Job token permissions**.
2. Under **CI/CD job token allowlist**, add only the source project or source group that truly needs access.
3. Confirm that the user initiating the job in the source project is a member of the target project with permission to run the operation.
4. Check the target ref, especially if it is a protected branch or protected tag.

The allowlist only permits the source project to use a job token to request access; it does not grant extra roles to the initiator. That user still needs the required permissions in the target project. Do not disable the allowlist broadly just as a quick fix for a 403 error.

### Limitations of `CI_JOB_TOKEN`

- The token is valid only while the job is running.
- The token accesses only supported endpoints; it is not a PAT and does not have full API permissions.
- Use it with the Pipeline Triggers API to trigger multi-project pipelines; do not use it to call `POST /projects/:id/pipeline` as a general API access token.
- When accessing another project, verify the allowlist, initiator permissions, and supported endpoints.
- Do not write the token to logs, artifacts, or caches; do not pass it to jobs that do not need it.

## 6. Creating a pipeline via the Pipelines API

The Pipelines API uses the endpoint:

```text
POST /projects/:id/pipeline
```

This endpoint is suitable when a service with an API-scoped access token needs to create a pipeline on a ref and pass variables or inputs. Tokens are typically sent via the `PRIVATE-TOKEN` header; for OAuth access tokens, use the Bearer mechanism per GitLab authentication documentation.

Example using a bot project access token:

```bash
curl --fail --silent --show-error --request POST \
  --header "PRIVATE-TOKEN: ${PROJECT_API_TOKEN}" \
  --header "Content-Type: application/json" \
  --url "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/pipeline?ref=main" \
  --data '{
    "inputs": {
      "environment": "staging",
      "run_security_scan": true
    },
    "variables": [
      {"key": "CHANGE_ID", "value": "CHG-4821"}
    ]
  }'
```

In this example:

- `PROJECT_API_TOKEN` is a project access token with the appropriate API scope.
- The bot associated with the token needs a role that permits creating pipelines on the target project and ref.
- `ref` can be an existing branch or tag.
- `inputs` is a hash of pipeline inputs declared in the configuration.
- `variables` is an additional key/value list if environment variables are genuinely needed.

When using a project path instead of an ID, URL-encode slashes, such as `platform%2Fpayments`. For merge request pipelines, the standard branch/tag pipeline creation endpoint does not replace the dedicated merge request endpoint; use the corresponding merge request API instead.

### Project access token or group access token?

A project access token is tied to a single project and has its own bot identity. It is usually the easiest option to scope down if a service only needs to create pipelines in one project. A group access token fits when the same service must call multiple projects in a group; because its scope is broader, carefully restrict its role/scope and manage its lifecycle.

The token must have the appropriate API scope, and the bot identity must have sufficient permissions on the target ref. If the ref is a protected branch or tag, ref protection policies still apply. Having an access token does not automatically allow running pipelines on every ref.

## 7. When to use a PAT or OAuth token?

### Personal access token

A PAT is tied to a user account. If that user leaves the organization, gets blocked, or has their permissions changed, automation can stop working. A PAT with the `api` scope can access far more endpoints than a pipeline-triggering task needs.

If a legacy system must use a PAT:

- Use a dedicated service/bot account per organizational policy, never a developer's personal token.
- Choose the smallest possible scope; the Pipelines API typically requires API permission.
- Set an expiration date, track the owner, and rotate before expiration.
- Store it in a secret manager or protected/masked CI/CD variable.
- Revoke the token when the integration stops or shows signs of exposure.

### OAuth access token

OAuth fits when a system already has an OAuth application and needs authorization, consent, or short-lived tokens per policy. Client credentials/authorization flows and exact scopes depend on your GitLab instance configuration. Do not treat an OAuth token as just another name for a PAT; follow the flow, audience, and lifecycle defined by the OAuth application.

## 8. Pipeline sources and job filtering

The authentication method affects `CI_PIPELINE_SOURCE` in the target pipeline. You can use this variable to run the right set of jobs:

| How the pipeline was created | `CI_PIPELINE_SOURCE` |
|---|---|
| Pipeline Triggers API with a pipeline trigger token | `trigger` |
| Pipeline Triggers API with `CI_JOB_TOKEN` | `pipeline` |
| Pipelines API `POST /projects/:id/pipeline` | `api` |
| Multi-project trigger job using `trigger` keyword | `pipeline` |
| User running from the UI | `web` |
| Pipeline created by a schedule | `schedule` |
| Commit push | `push` |

Example allowing only the expected trigger/API sources:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - when: never

deploy_staging:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger" || $CI_PIPELINE_SOURCE == "pipeline" || $CI_PIPELINE_SOURCE == "api"'
  script:
    - ./ci/deploy-staging.sh
```

This example only illustrates source filtering. Real pipelines should combine ref, inputs, protected environments, and credential permissions to determine which actions are allowed. `workflow:rules` can prevent a pipeline from being created if a source is missing from the list; check it whenever adding a new trigger method.

With a trigger token, `CI_PIPELINE_TRIGGERED` is also set to `true`. However, `CI_PIPELINE_SOURCE` is usually a clearer condition for classifying pipelines.

## 9. Inputs, variables, and input validation

When a caller creates a pipeline, incoming data should be split into two categories:

- **Inputs**: pipeline control parameters such as environment, build mode, or toggling a scan. Declare them in `spec:inputs` with appropriate type, options, default, regex, or description.
- **Variables**: environment values compatible with legacy scripts/tools or required supplemental data. Do not use arbitrary variables to replace a validated input interface.

Example input control:

```yaml
spec:
  inputs:
    environment:
      type: string
      options: [dev, staging]
      default: dev
    deploy_mode:
      type: string
      options: [rolling, blue-green]
      default: rolling
---

deploy:
  stage: deploy
  script:
    - ./ci/deploy.sh "$[[ inputs.environment ]]" "$[[ inputs.deploy_mode ]]"
```

Do not allow callers to pass `environment=production` if that pipeline is permitted to deploy only to dev/staging. If production requires a different workflow, use a separate protected project/ref/environment and independent permission controls. Input validation verifies data, but it does not replace authorization.

Do not pass secrets through variables or inputs in API requests. Variables passed into a pipeline can appear in metadata/job UIs for users with view permissions and have high precedence. Secrets should be provided from protected CI/CD variables, external secrets, or a secret manager with an appropriate scope.

## 10. Tracking API results after creating a pipeline

A successful pipeline creation request typically returns HTTP `201 Created` along with pipeline details, for example:

```json
{
  "id": 98765,
  "project_id": 24680,
  "sha": "abc123...",
  "ref": "main",
  "status": "pending",
  "web_url": "https://gitlab.example.com/platform/app/-/pipelines/98765"
}
```

HTTP 201 confirms only that the pipeline was created. It does not mean jobs have run or the pipeline succeeded. Save `id`, `web_url`, `ref`, `sha`, and `status` for tracking.

You can query status using:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: ${PROJECT_API_TOKEN}" \
  "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/pipelines/${PIPELINE_ID}"
```

The response returns statuses such as `created`, `pending`, `running`, `success`, `failed`, `canceled`, or `skipped`. The calling service should poll with increasing backoff intervals, enforce an overall timeout, and stop once the pipeline reaches a terminal state.

If an external system holds only a trigger token, it can use the pipeline ID returned in the response to track status with a separate read-only API credential. There is no need to expand trigger token permissions just to read status.

## 11. Handling retries, timeouts, and duplicate requests

An API request can time out after GitLab creates the pipeline but before the caller receives the response. If the caller immediately retries the POST, it can create a second pipeline.

Caller design should:

1. Generate a unique correlation ID for each business request.
2. Pass the correlation ID as a non-sensitive input or variable.
3. Persist the request state and pipeline ID when receiving a response.
4. If the connection drops after POST, look up by correlation ID/ref/time window before resending.
5. Retry only when you confirm the previous request did not create a pipeline or when duplicates are acceptable by policy.
6. Set timeouts, backoff, and maximum retry limits to prevent traffic spikes.

Do not assume the pipeline creation endpoint provides an idempotency key across all versions. If the business workflow cannot tolerate duplicate runs, implement deduplication in the orchestrator or in an early pipeline job that checks the correlation ID before performing side effects.

## 12. Token security and ref permissions

Tokens can trigger builds, publishes, or deployments. A leaked token can allow off-schedule pipeline runs, consume runner capacity, read data accessible to the token's identity, or execute release actions.

Practices to apply:

- Store tokens in a secret manager or masked/protected CI/CD variable; never commit them to a repository.
- Do not put tokens in URL query strings, as URLs easily appear in proxy logs, access logs, or shell history.
- Do not use `curl -v`, `set -x`, or commands that print environment variables inside jobs holding secrets.
- Send tokens only in necessary requests and always over HTTPS.
- Create separate tokens per integration/purpose so they can be revoked independently.
- Choose the minimum role and scope; avoid group tokens when a project token suffices.
- Set expiration dates and rotation schedules; revoke old tokens after verifying the integration uses the new one.
- Restrict target branches/tags; protect refs and environments with publish/deploy rights.
- Do not expose trigger/deploy tokens to pipelines from forks or untrusted sources.
- Review audit events and pipeline history to see which token triggered a pipeline.

A trigger token impersonates the project permissions of its creator. When the creator changes roles or leaves the project, the token's permissions may change or no longer meet requirements. Choosing a token owner is therefore an important operational decision.

## 13. Distinguishing API triggers from pipeline schedules

Calling the pipeline trigger API creates a single run as soon as the request is accepted. If you need periodic cron-based runs, create a **Pipeline Schedule** instead of having an external service call the trigger API repeatedly.

A pipeline schedule has its own owner. Pipelines run with the schedule owner's permissions; if the owner loses permissions or is removed, the schedule can be affected. Choose a stable owner/service account, restrict permissions, and review schedule variables.

The Pipeline Schedules API is a separate endpoint used to create/update schedules and schedule variables. A trigger token does not replace a schedule owner and does not turn a one-off trigger into a recurring schedule.

## 14. Choosing the API vs. the `trigger` keyword in `.gitlab-ci.yml`

| Criterion | REST API | `trigger` keyword |
|---|---|---|
| Initiator | External system, webhook, or a job making an HTTP call itself. | GitLab Runner/GitLab orchestrating from the current pipeline. |
| Pipeline graph link | Depends on auth; `CI_JOB_TOKEN` creates a multi-project relation. | Integrates natively into the parent/downstream pipeline graph. |
| Passing data | Form parameters, variables, or inputs per endpoint. | `trigger:inputs`, variables, or supported forwarding strategies. |
| Tracking | Caller stores pipeline ID and polls the API. | GitLab displays the trigger relationship in the pipeline graph. |
| Best fit | External systems or dynamic orchestration requiring an API. | Known downstream project where the flow is described in CI config. |

If the downstream relationship is known when writing `.gitlab-ci.yml`, the `trigger` keyword is usually easier to read and observe. Use the REST API when the caller genuinely needs to create pipelines over HTTP or integrate with an external system.

## 15. Common errors and troubleshooting

| HTTP/outcome | Possible cause | What to check |
|---|---|---|
| `400 Bad Request` | Ref does not exist, input has invalid type/options, or required parameter is missing. | Check `ref`, `spec:inputs`, input names, and body/form format. |
| `401 Unauthorized` | Token missing, invalid, expired, or sent in the wrong header/field. | Verify token type and how it is passed to the right endpoint. |
| `403 Forbidden` | Identity lacks permission, ref is protected, or job token allowlist entry is missing. | Check token owner/bot role, protected ref, and allowlist. |
| `404 Not Found` calling `/trigger/pipeline` | Mistakenly using a PAT/access token instead of a trigger token, wrong project ID/path, or wrong endpoint. | Use a trigger token or `CI_JOB_TOKEN` with the right API; verify target project. |
| `404` or `400` creating a pipeline | Wrong project/ref or wrong endpoint. | Check `POST /projects/:id/pipeline`, project ID, and that ref exists. |
| Pipeline created but expected jobs missing | `workflow:rules` or job `rules` do not allow the corresponding `CI_PIPELINE_SOURCE`. | Check whether source is `trigger`, `pipeline`, or `api`. |
| Pipeline runs under unexpected permissions | Token represents a different user/bot than expected. | Verify trigger token owner, project/group token bot, or OAuth principal. |
| Duplicate pipelines created | Caller retried POST after a timeout without checking the prior request. | Use a correlation ID and deduplication before retrying. |
| `429 Too Many Requests` | API or instance rate limit exceeded. | Honor `Retry-After`, apply backoff, and limit concurrency. |

When investigating, record the endpoint, HTTP status, project ID, ref, token type (never the token value), `CI_PIPELINE_SOURCE`, pipeline ID, and correlation ID. Do not enable debug logging that exposes authorization headers.

## 16. Checklist before integrating a pipeline creation API

- Choose the right endpoint: Trigger API or Pipelines API.
- Identify the principal that should appear in pipeline history.
- Choose the lowest-scope token that meets the requirement.
- Verify the bot/token owner has permissions on the target project and ref.
- If using `CI_JOB_TOKEN`, configure the allowlist on the target project and verify initiator permissions.
- Use typed/bounded inputs when supported by your GitLab version; do not send secrets in inputs/variables.
- Check `workflow:rules` and job `rules` for the corresponding `CI_PIPELINE_SOURCE`.
- Send requests over HTTPS; never place tokens in URLs or logs.
- Save the pipeline ID and web URL; do not treat HTTP 201 as pipeline success.
- Implement polling, timeouts, backoff, and duplicate request handling.
- Protect branches, tags, and environments that have publish/deploy permissions.
- Set token expiration, rotation, auditing, and revocation processes.

## 17. Key takeaways

Calling a pipeline creation API requires choosing the right endpoint and identity. A pipeline trigger token is for `POST /trigger/pipeline` and represents the token creator's permissions; `CI_JOB_TOKEN` is used from jobs to create multi-project pipelines, subject to endpoint limits, allowlists, and initiator permissions; project/group access tokens or OAuth tokens with appropriate API permissions are used for `POST /projects/:id/pipeline`. Inputs validate parameters against `spec:inputs`, while variables have high precedence and must be constrained. After receiving HTTP 201, save the pipeline ID and monitor status; design retries with correlation IDs to prevent duplicates. Protect tokens, refs, and environments so every pipeline is started by the right identity with the right permissions.

## References

- [GitLab: Trigger pipelines with the API](https://docs.gitlab.com/ci/triggers/)
- [GitLab: Pipeline Triggers API](https://docs.gitlab.com/api/pipeline_triggers/)
- [GitLab: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
