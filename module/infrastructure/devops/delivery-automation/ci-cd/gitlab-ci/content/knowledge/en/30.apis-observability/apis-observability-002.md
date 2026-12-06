# Linking Commits, Merge Requests, Pipelines, Jobs, and Deployments

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. When investigating a release, simply knowing a green pipeline or a commit SHA is often not enough. Teams need to trace the entire chain: which merge request introduced the code change, which pipelines verified that commit, which job built the artifact, which job deployed it, and which deployment is currently running in an environment.

GitLab provides identifiers and REST APIs to link these objects. This lesson focuses on reading relationships in the UI, using predefined variables in `.gitlab-ci.yml`, querying API v4, and connecting CI/CD to external observability systems. After this lesson, learners can:

- Distinguish commit SHA, project ID, merge request IID, pipeline ID, job ID, and deployment ID.
- Trace from a commit to merge requests and related pipelines.
- Retrieve a pipeline's job list, statuses, durations, runners, logs, and artifacts.
- Identify which job/pipeline created a deployment and which environment it is associated with.
- Query the merge requests included in a deployment when GitLab supports tracking.
- Use `CI_COMMIT_SHA`, `CI_PIPELINE_ID`, `CI_JOB_ID`, `CI_MERGE_REQUEST_IID`, and environment variables in the right context.
- Use `CI_TRACEPARENT` and `CI_TRACESTATE` to connect CI jobs with distributed tracing.
- Build a traceability workflow with pagination, least-privilege API permissions, and sufficient evidence for auditing.

## 1. Linking model of a software delivery

A software delivery flow typically starts from a commit on a source branch. That commit is added to a merge request, verified by one or more pipelines, executed through jobs, and finally promoted to an environment by a deployment job.

```mermaid
flowchart TD
    C[Commit SHA] --> MR[Merge request]
    C --> P1[Push pipeline]
    MR --> PMR[MR pipeline]
    MR --> CM[Merge or squash commit]
    CM --> PM[Pipeline on target branch]
    P1 --> J1[Build / test jobs]
    PMR --> J2[Review / security jobs]
    PM --> J3[Package / release jobs]
    J3 --> DJ[Deployment job]
    DJ --> D[Deployment record]
    D --> E[Environment: staging / production]
    D --> DM[Deployed merge requests]
```

These relationships can be traced, though not every object has a one-to-one mapping:

- A commit can appear in multiple pipelines: push, merge request, web, schedule, API, or external pipelines.
- A merge request can have multiple pipelines when the source branch is updated multiple times.
- A pipeline has many jobs and may have retried jobs with separate IDs.
- A pipeline can trigger child pipelines or multi-project downstream pipelines.
- A commit can be deployed multiple times or to multiple environments.
- A deployment can include multiple merge requests if it introduces multiple new commits into an environment.

Therefore, use stable identifiers to join relationships instead of relying solely on branch names, job names, or commit titles.

## 2. Distinguishing key identifiers

| Object | Identifier to store | Scope and meaning |
| --- | --- | --- |
| Project | `CI_PROJECT_ID` | Unique ID of the project on the GitLab instance. |
| Commit | `CI_COMMIT_SHA` | Full SHA of the revision the pipeline/job is running on. |
| Merge request | `CI_MERGE_REQUEST_IID` | MR number shown in the URL; unique within the project. `CI_MERGE_REQUEST_ID` is the instance-wide ID. |
| Pipeline | `CI_PIPELINE_ID` | Instance-wide unique pipeline ID. `CI_PIPELINE_IID` is unique only within the project. |
| Job | `CI_JOB_ID` | Instance-wide unique job ID; retries create a new job ID. |
| Environment | `CI_ENVIRONMENT_ID`, `CI_ENVIRONMENT_NAME` | Identifier and name of the environment associated with a deployment job. |
| Deployment | `deployment.id` from the Deployments API | ID of a deployment record in the project. |

When storing data outside GitLab, use the combination `project_id + commit_sha + pipeline_id + job_id + deployment_id + environment`. Pipeline ID and job ID identify the exact execution; SHA identifies the source code; deployment ID and environment show where the release was delivered.

Do not confuse pipeline ID with pipeline IID. UI URLs and some APIs return both; `CI_PIPELINE_ID` is the ID used in the `/pipelines/:pipeline_id` endpoint, whereas IID is the project-internal sequential number. Similarly, MR IID is the number shown in the `/merge_requests/:iid` URL.

## 3. Commits linked to merge requests

In the UI, open a commit to view its history, message, and related MRs. In the REST API, you can fetch commit metadata and the merge requests that introduced that commit.

Get a commit:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/repository/commits/$COMMIT_SHA"
```

List merge requests associated with a commit:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/repository/commits/$COMMIT_SHA/merge_requests"
```

The second endpoint returns information on merge requests that introduced the specific commit. If you need all commits belonging to an MR, use the endpoint that lists an MR's commits:

```text
GET /projects/:id/merge_requests/:merge_request_iid/commits
```

Useful merge request fields for traceability:

- `iid`: MR number in the project.
- `source_branch`, `target_branch`: source and target branches.
- `sha`: SHA recorded by the MR API for the MR.
- `merge_commit_sha`: SHA of the merge commit if the merge method creates a merge commit.
- `squash_commit_sha`: SHA of the squash commit if squash is enabled.
- `state`, `merged_at`: merge state and timestamp.
- `web_url`: direct link to the MR.

After merging, the commit SHA on the target branch may differ from the commit SHA on the source branch, especially when squashing or creating a merge commit. Do not assume that `CI_COMMIT_SHA` of a pipeline on `main` always matches the last SHA of the source branch before merging. Cross-check `merge_commit_sha`, `squash_commit_sha`, and the actual commit in the pipeline.

## 4. Merge requests linked to pipelines

An MR can have multiple pipelines. For example, each push to the source branch can create a new MR pipeline; a project can also run merged results pipelines or merge train pipelines.

To list pipelines for an MR:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/merge_requests/$MR_IID/pipelines?per_page=100"
```

The response typically contains `id`, `sha`, `ref`, and `status`. Compare `sha` against the commit you are investigating before selecting a pipeline. In merged results pipelines or merge trains, the pipeline may run on a synthetic merge result created by GitLab, so the pipeline SHA can differ from the source branch HEAD.

In an MR pipeline, important predefined variables include:

| Variable | Meaning |
| --- | --- |
| `CI_MERGE_REQUEST_ID` | Instance-wide unique MR ID. |
| `CI_MERGE_REQUEST_IID` | IID of the MR within the project. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Source branch name. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Target branch name. |
| `CI_MERGE_REQUEST_EVENT_TYPE` | `detached`, `merged_result`, or `merge_train`. |
| `CI_MERGE_REQUEST_REF_PATH` | MR ref, for example `refs/merge-requests/42/head`. |

`CI_MERGE_REQUEST_*` variables are present only in the context of an MR pipeline while the MR is open. After merging, a push pipeline on `main` no longer has these variables. For post-merge traceability, use the Commits API, MR API, or deployment tracking.

## 5. One commit can have multiple pipelines

To find pipelines by commit SHA, use the Pipelines API:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?sha=$COMMIT_SHA&per_page=100"
```

You can filter further by `ref`, `source`, `status`, `created_after`, or `created_before`:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?sha=$COMMIT_SHA&ref=main&source=push&per_page=100"
```

A pipeline response includes fields such as:

- `id`, `iid`, `project_id`.
- `sha`, `ref`, `source`, `tag`.
- `status`, `created_at`, `started_at`, `finished_at`.
- `duration`, `queued_duration`.
- `web_url` and `detailed_status`.

`source` distinguishes push pipelines from MR pipelines, schedules, web, API, triggers, or child pipelines. Filtering by SHA alone may return a pipeline other than the specific execution you need.

By default, the project pipelines list endpoint does not return child pipelines. To retrieve child pipelines, add `source=parent_pipeline`. You can query a child pipeline directly if you already know its ID.

## 6. Pipelines linked to jobs

A pipeline contains multiple jobs across different stages. Use the list jobs by pipeline endpoint:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100&include_retried=true"
```

`include_retried=true` is important when auditing. By default, GitLab excludes retried jobs from this result; if you fetch only the default list, you can miss earlier failed runs before a job succeeded on retry.

The job response contains useful fields:

| Field | Meaning during investigation |
| --- | --- |
| `id`, `name`, `stage` | Job identifier and position in the pipeline. |
| `status`, `failure_reason` | Outcome and failure reason if applicable. |
| `commit.id`, `pipeline.id`, `ref` | Confirms which commit, pipeline, and ref the job belongs to. |
| `created_at`, `started_at`, `finished_at` | Execution timestamps. |
| `duration`, `queued_duration` | Execution time and runner queue time. |
| `runner`, `runner_manager` | Runner executing the job. |
| `artifacts`, `artifacts_file`, `artifacts_expire_at` | Produced artifacts and retention expiry. |
| `web_url` | Link to the job in the UI. |

Job statuses can include `created`, `pending`, `preparing`, `running`, `success`, `failed`, `canceled`, `manual`, `skipped`, `waiting_for_resource`, and `waiting_for_callback`. Distinguish `pending` (waiting for a runner) from `waiting_for_resource` (waiting for a resource such as a resource group) when analyzing latency.

## 7. Retrieving job logs, artifacts, and test results

Once you have the `job_id`, you can fetch the job's log (trace):

```bash
curl --location \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/trace" \
  --output job-trace.log
```

Download the artifact archive:

```bash
curl --location \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/artifacts" \
  --output job-artifacts.zip
```

If you only need a single file from the artifacts, use the `/projects/:id/jobs/:job_id/artifacts/:artifact_path` endpoint. Artifacts can expire or be deleted according to retention policies; for critical release evidence, set an appropriate `expire_in` or store release outputs in a registry/package store with separate retention.

Pipelines also provide a Test Report API to retrieve JUnit results:

```text
GET /projects/:id/pipelines/:pipeline_id/test_report
GET /projects/:id/pipelines/:pipeline_id/test_report_summary
```

Do not confuse artifact archives with report metadata. A pipeline may hold JUnit files, coverage reports, security reports, and logs in different artifact formats.

## 8. Trigger jobs and downstream pipelines

A pipeline can launch a child pipeline or multi-project pipeline via a trigger job. To trace pipelines triggered from a pipeline, use:

```text
GET /projects/:id/pipelines/:pipeline_id/trigger_jobs
```

In GitLab 19.2, the `trigger_jobs` route was introduced and the older `bridges` route was deprecated; on newer GitLab versions, prefer `trigger_jobs`. From the trigger job, open the linked downstream pipeline to continue querying jobs.

Upstream/downstream variables can help join relationships:

- `CI_UPSTREAM_PROJECT_ID`: project that triggered the current pipeline.
- `CI_UPSTREAM_PIPELINE_ID`: upstream pipeline.
- `CI_UPSTREAM_JOB_ID`: upstream trigger job.

These variables were introduced in GitLab 18.9. On older GitLab versions, rely on the trigger job response or metadata passed explicitly.

## 9. Deployment jobs creating deployment records

GitLab creates a deployment record when a job declares `environment` and performs a deployment. Declaring an environment lets GitLab record deployment history, environment URLs, and deployment status.

Example:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  resource_group: production
  script:
    - ./ci/deploy.sh "$CI_COMMIT_SHA"
```

In this job:

- `CI_COMMIT_SHA` identifies the deployed commit.
- `CI_PIPELINE_ID` identifies the pipeline executing the deployment.
- `CI_JOB_ID` identifies the deployment job.
- `CI_ENVIRONMENT_ID`, `CI_ENVIRONMENT_NAME`, `CI_ENVIRONMENT_URL` identify the environment.
- `resource_group` serializes concurrent deployments; it does not replace environment tracking.

The Deployment API returns a `deployable` object containing the job and pipeline, along with commit and environment details. Key links are:

| Deployment field | Link |
| --- | --- |
| `id`, `iid`, `status` | Identifier and status of the deployment run. |
| `sha`, `ref` | Deployed commit and ref. |
| `environment.id`, `environment.name` | Environment receiving the deployment. |
| `deployable.id`, `deployable.name` | Job that created the deployment record. |
| `deployable.pipeline.id`, `deployable.pipeline.web_url` | Pipeline owning the deployment job. |
| `deployable.commit.id` | Commit of the deployment job. |

As a result, from a deployment record you can trace back to the exact job, pipeline, and commit.

## 10. Listing deployments by environment

To view the latest production deployments:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/deployments?environment=production&order_by=id&sort=desc&per_page=100"
```

The API supports filtering by environment, status, and timestamps. `deployable.pipeline` identifies the pipeline, while `deployable.id` identifies the deployment job. Save `deployment.id` so you can query details or link to incident/change management systems.

Get a specific deployment:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/deployments/$DEPLOYMENT_ID"
```

If a deployment was created by an external tool outside GitLab, the API may return `deployable: null`. In that case, keep `sha`, `ref`, `environment`, `status`, and the deployment ID as evidence. External tools can create deployment records via `POST /projects/:id/deployments` with `environment`, `sha`, `ref`, `tag`, and `status`.

## 11. Deployments linked to merge requests

GitLab can determine which new merge requests were included in each deployment. When a deployment succeeds, GitLab compares the commit of the current deployment with the previous deployment in the same environment to identify newly included MRs.

To enable tracking:

- The environment name does not use a `/` folder (a long-lived/top-level environment); or
- The environment tier is set to `production` or `staging`.

For example, `production`, `production/aws`, and `development` can be tracked; `review/$CI_COMMIT_REF_SLUG` and `testing/aws` are not tracked under current naming/tier rules. You can use `deployment_tier` in `.gitlab-ci.yml` to declare the tier explicitly. Configuration changes apply only to new deployments and do not retroactively add or remove links for older deployments.

When a deployment has tracking, query the deployed MRs:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/deployments/$DEPLOYMENT_ID/merge_requests"
```

Not every deployment can be linked to MRs. If the endpoint returns an empty list, check the environment tier/name, deployment status, merge method, and whether the deployment is a GitLab-tracked deployment. Do not automatically infer that a deployment contains no changes just because it lists no MRs.

## 12. Predefined variables for storing delivery context

GitLab provides predefined variables to pipelines and jobs. A job can write them into a release manifest, artifact, or telemetry event for external systems to query.

| Variable | Used to link |
| --- | --- |
| `CI_PROJECT_ID`, `CI_PROJECT_PATH` | Source project. |
| `CI_COMMIT_SHA`, `CI_COMMIT_REF_NAME`, `CI_COMMIT_TAG` | Commit, branch, or tag. |
| `CI_PIPELINE_ID`, `CI_PIPELINE_IID`, `CI_PIPELINE_URL` | Pipeline and UI link. |
| `CI_PIPELINE_SOURCE` | Push, MR, schedule, web, API, trigger, or other source. |
| `CI_JOB_ID`, `CI_JOB_NAME`, `CI_JOB_URL`, `CI_JOB_STAGE` | Executing job. |
| `CI_MERGE_REQUEST_IID`, `CI_MERGE_REQUEST_ID` | MR context when the pipeline belongs to an MR. |
| `CI_ENVIRONMENT_ID`, `CI_ENVIRONMENT_NAME`, `CI_ENVIRONMENT_URL`, `CI_ENVIRONMENT_TIER` | Environment of a deployment job. |
| `CI_UPSTREAM_PROJECT_ID`, `CI_UPSTREAM_PIPELINE_ID`, `CI_UPSTREAM_JOB_ID` | Relationship with an upstream pipeline. |

Not every variable is available at every stage. For example, `CI_JOB_ID` exists only once the Runner starts the job; `CI_MERGE_REQUEST_IID` exists only in MR pipelines; `CI_ENVIRONMENT_NAME` exists only when the job declares an environment. Always check for existence before writing or using a variable.

## 13. Example pipeline saving deployment metadata

The following example creates an artifact containing linking metadata from a deployment job. The metadata file contains no secrets and can be stored alongside job artifacts for auditing.

```yaml
stages:
  - test
  - deploy

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

deploy_production:
  stage: deploy
  needs:
    - unit_test
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  resource_group: production
  script:
    - ./ci/deploy.sh "$CI_COMMIT_SHA"
    - |
      {
        printf 'project_id=%s\n' "$CI_PROJECT_ID"
        printf 'project_path=%s\n' "$CI_PROJECT_PATH"
        printf 'commit_sha=%s\n' "$CI_COMMIT_SHA"
        printf 'ref=%s\n' "$CI_COMMIT_REF_NAME"
        printf 'pipeline_id=%s\n' "$CI_PIPELINE_ID"
        printf 'pipeline_url=%s\n' "$CI_PIPELINE_URL"
        printf 'job_id=%s\n' "$CI_JOB_ID"
        printf 'job_url=%s\n' "$CI_JOB_URL"
        printf 'environment=%s\n' "$CI_ENVIRONMENT_NAME"
        printf 'environment_url=%s\n' "$CI_ENVIRONMENT_URL"
        printf 'merge_request_iid=%s\n' "${CI_MERGE_REQUEST_IID:-}"
      } > delivery-context.txt
  artifacts:
    when: always
    paths:
      - delivery-context.txt
    expire_in: 90 days
```

This job captures delivery context with project, commit, pipeline, job, and environment. When deploying from a branch pipeline after merge, `merge_request_iid` may be empty; in that case, use the Commit/MR API or deployment tracking to find the MR that introduced the changes into the release.

Artifacts serve as job-level evidence. The deployment record remains the primary source for determining the deployment ID, status, commit, and environment. You can retrieve the deployment record after the job finishes and correlate it with `CI_JOB_ID`.

## 14. Passing context to observability systems

A monitoring or incident management system can ingest release metadata to display the running version alongside errors and metrics. At minimum, send:

- Project path and project ID.
- Commit SHA and tag/release version.
- Pipeline ID/URL and deployment job ID/URL.
- Environment name/tier.
- Deployment ID once retrieved.
- Deployment start/finish timestamps and status.
- Image digest or artifact checksum if the application is packaged as an image/artifact.

GitLab provides `CI_TRACEPARENT` and `CI_TRACESTATE` following the W3C Trace Context standard. `CI_TRACEPARENT` has the form `00-<trace_id>-<span_id>-01`; the trace ID is tied to the root pipeline and shared across jobs in the same pipeline hierarchy, while a unique span ID is generated for each job. `CI_TRACESTATE` carries GitLab metadata in the form `gitlab=pipeline:<pipeline_id>;job:<job_id>`. You can forward these headers to a telemetry collector or external API to connect CI/CD events with traces.

Example sending a request with trace context:

```bash
curl --fail --silent --show-error \
  --header "traceparent: $CI_TRACEPARENT" \
  --header "tracestate: $CI_TRACESTATE" \
  --header "Content-Type: application/json" \
  --data @delivery-event.json \
  "$OBSERVABILITY_INGEST_URL"
```

This example assumes the endpoint accepts W3C trace headers and `delivery-event.json` has already been created. Do not log tokens, passwords, or full environment dumps into metadata. Send only the fields needed by the observability system for tracing.

## 15. End-to-end release traceability workflow

When investigating a deployment, follow this sequence:

1. From the environment, open the deployment history and obtain the latest deployment ID.
2. Call the Deployments API to retrieve `sha`, `ref`, `status`, `environment`, `deployable.id`, and `deployable.pipeline.id`.
3. Use `deployable.pipeline.id` to open the pipeline and verify `sha`, `ref`, `source`, and `status`.
4. Fetch the pipeline's jobs with `include_retried=true` to see retry attempts.
5. Open the deploy job to inspect logs, artifacts, and execution duration.
6. Use the deployment's commit SHA to fetch commit metadata and related merge requests.
7. If the deployment has MR tracking, call the `deployment/merge_requests` endpoint to retrieve newly included MRs.
8. Open the MR and check its pipelines, approvals, commit list, and merge timestamp.
9. If the pipeline has downstream pipelines, fetch trigger jobs and continue tracing in the triggered project/pipeline.
10. Correlate release metadata with metrics, logs, traces, and the incident timeline.

```mermaid
sequenceDiagram
    participant O as Operator
    participant D as Deployments API
    participant P as Pipelines API
    participant J as Jobs API
    participant C as Commits/MR API
    O->>D: List deployments for production
    D-->>O: deployment id, sha, deployable job, pipeline
    O->>P: Get pipeline by pipeline id
    P-->>O: source, ref, sha, status, URL
    O->>J: List jobs include_retried=true
    J-->>O: job IDs, status, runner, duration
    O->>J: Get deploy job trace/artifacts
    J-->>O: log and evidence
    O->>C: Get commit and associated MRs
    C-->>O: commit metadata and MR references
```

## 16. Pagination, permissions, and API reliability

The REST API typically returns 20 records per page by default. Use `per_page` (usually up to 100) and follow `Link` headers with `rel="next"` to retrieve all results. For endpoints that support keyset pagination, prefer keyset when reading large datasets.

Key points to remember:

- Use the numeric project ID or URL-encoded project path matching the project that owns the object.
- Pipeline/job/deployment endpoints require the correct project context, even when certain IDs are instance-wide unique.
- The list jobs by pipeline endpoint excludes retried jobs by default; add `include_retried=true` for complete audits.
- The pipeline list endpoint excludes child pipelines by default; use `source=parent_pipeline` when needed.
- The Commits API omits some total pagination headers for performance reasons; do not assume `x-total-pages` is always present.
- The API may return incomplete MR data immediately after creation; `diff_refs` and `changes_count` may be populated asynchronously.
- Respect rate limits and retry on `429` according to `Retry-After`; avoid continuously polling individual jobs.

Regarding authentication:

- Use a personal access token or project access token with the minimal scope suitable for API read tasks.
- `CI_JOB_TOKEN` is supported only on certain endpoints; verify the endpoint list and job-token scope before using it.
- Store tokens as masked/protected CI/CD variables or in a secret manager; never commit tokens to a repository.
- Do not print `Authorization` headers, tokens, or full environment dumps into job logs.
- For cross-project integrations, grant access only to the target project and avoid using overly broad tokens.

## 17. Common mistakes when linking objects

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| One SHA returns multiple pipelines | Same commit ran push, MR, web, or schedule pipelines. | Filter additionally by `ref`, `source`, and time, and cross-check pipeline ID. |
| MR not visible in post-merge branch pipeline | `CI_MERGE_REQUEST_IID` is available only in MR pipelines. | Use the Commits API or MR/deployment tracking. |
| Pipeline SHA differs from source branch SHA | Pipeline is a merged results or merge train pipeline. | Check `CI_MERGE_REQUEST_EVENT_TYPE`, `merge_commit_sha`, and `squash_commit_sha`. |
| Retried job not found | API excludes retried jobs by default. | Use `include_retried=true`. |
| Child pipeline not visible | Project pipeline list excludes child pipelines by default. | Filter `source=parent_pipeline` or query the known child ID. |
| Deployment has no linked MRs | Environment does not qualify for tracking or deployment is not tracked by GitLab. | Check environment name/tier and deployment record. |
| `deployable` is null | Deployment record was created by an external tool or not tied to a CI job. | Use `sha`, `ref`, environment, and external metadata to trace. |
| Artifact cannot be downloaded | Artifact expired, job was erased, or permissions are missing. | Check retention, job ID, and API permissions; store release evidence with appropriate retention. |
| API returns 404 even though object exists | Wrong project ID, ID/IID mix-up, or token lacks view permissions. | Verify project context and correct ID type. |
| API returns 401/403 | Token expired, missing scope, or job token not permitted for endpoint. | Check token type, scope, and job-token allowlist. |
| MR fields missing immediately after creation | Some metadata is populated asynchronously. | Retry with backoff and re-check after diff metadata is processed. |
| Traces cannot link to pipeline | W3C trace context not forwarded or external system drops headers. | Propagate `CI_TRACEPARENT`/`CI_TRACESTATE` and verify trace propagation. |

## 18. Step-by-step API query example

The following shell example demonstrates how to use known IDs to fetch pipelines, jobs, and deployments. Replace sample values with your actual project ID, SHA, MR IID, and environment.

```bash
set -euo pipefail

: "${GITLAB_URL:?GITLAB_URL is required}"
: "${GITLAB_API_TOKEN:?GITLAB_API_TOKEN is required}"
: "${PROJECT_ID:?PROJECT_ID is required}"
: "${COMMIT_SHA:?COMMIT_SHA is required}"

API="$GITLAB_URL/api/v4"
AUTH_HEADER="PRIVATE-TOKEN: $GITLAB_API_TOKEN"

echo "Commit metadata"
curl --fail --silent --show-error \
  --header "$AUTH_HEADER" \
  "$API/projects/$PROJECT_ID/repository/commits/$COMMIT_SHA" \
  | jq '{id, short_id, title, committed_date, web_url}'

echo "Merge requests that introduced this commit"
curl --fail --silent --show-error \
  --header "$AUTH_HEADER" \
  "$API/projects/$PROJECT_ID/repository/commits/$COMMIT_SHA/merge_requests?per_page=100" \
  | jq '.[] | {iid, title, state, source_branch, target_branch, web_url}'

echo "Pipelines for this commit"
curl --fail --silent --show-error \
  --header "$AUTH_HEADER" \
  "$API/projects/$PROJECT_ID/pipelines?sha=$COMMIT_SHA&per_page=100" \
  | jq '.[] | {id, iid, sha, ref, source, status, web_url}'

echo "Latest production deployments"
curl --fail --silent --show-error \
  --header "$AUTH_HEADER" \
  "$API/projects/$PROJECT_ID/deployments?environment=production&order_by=id&sort=desc&per_page=20" \
  | jq '.[] | {id, sha, ref, status, environment: .environment.name, job_id: (if .deployable then .deployable.id else null end), pipeline_id: (if .deployable and .deployable.pipeline then .deployable.pipeline.id else null end)}'
```

This example assumes `curl` and `jq` are installed. For deeper queries, take `pipeline_id` from the output and call `/pipelines/:pipeline_id/jobs?include_retried=true`; take `job_id` to call `/jobs/:job_id/trace`; take `deployment_id` to call `/deployments/:deployment_id/merge_requests` if the deployment supports MR tracking.

## 19. Design principles for linking and observing delivery

- Use the full commit SHA to identify source code; do not rely solely on branches or short SHAs.
- Store project ID alongside pipeline, job, MR, and deployment IDs.
- Distinguish ID from IID; use the right type in API URLs.
- Filter pipelines by SHA, ref, and source because one commit can have multiple pipelines.
- Verify the pipeline SHA for MR, merged results, and merge train pipelines before comparing against the source branch SHA.
- Use `include_retried=true` when complete job history is required.
- Associate deployment jobs with the proper `environment` and deployment tier.
- Use the Deployment API to trace from a deployment to commit, job, and pipeline.
- Use deployment MR tracking when the environment qualifies.
- Store delivery metadata and evidence artifacts with appropriate retention.
- Use `CI_TRACEPARENT`/`CI_TRACESTATE` to connect CI jobs with distributed tracing when needed.
- Paginate API responses, respect rate limits, and grant least-privilege token permissions.
- Keep UI URLs from `web_url` in reports so operators can quickly open the original object.

When commits, merge requests, pipelines, jobs, and deployments are linked using clear identifiers, teams can quickly answer critical questions: what changes reached production, which pipeline verified them, which job deployed them, who ran it, and where the logs and evidence are stored. This forms the foundation for incident investigation, release auditing, and connecting GitLab CI/CD to operational observability systems.

## References

- [GitLab Docs: Commits API](https://docs.gitlab.com/api/commits/)
- [GitLab Docs: Merge requests API](https://docs.gitlab.com/api/merge_requests/)
- [GitLab Docs: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab Docs: Jobs API](https://docs.gitlab.com/api/jobs/)
- [GitLab Docs: Deployments API](https://docs.gitlab.com/api/deployments/)
- [GitLab Docs: Deployments and merge request tracking](https://docs.gitlab.com/ci/environments/deployments/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: REST API pagination](https://docs.gitlab.com/api/rest/#pagination)
