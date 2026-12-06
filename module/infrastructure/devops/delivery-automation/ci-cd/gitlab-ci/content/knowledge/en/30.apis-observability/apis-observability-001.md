# Looking Up Pipelines, Jobs, and Statuses via the UI or API

This lesson belongs to the **APIs and Observability** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches practical GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely.

When a pipeline runs, operators need to know which commit/ref created the pipeline, what status it is in, which jobs are waiting for a runner, which jobs failed, and which artifacts were produced. GitLab provides a UI to view the pipeline graph, logs, and deployments; the REST API v4 lets you query the same data automatically to build reports, dashboards, or operations tooling.

This lesson explains how to look up pipelines and jobs through the GitLab UI, read key status fields, call REST API v4 endpoints, filter by branch/tag/status/source, handle pagination, inspect logs/artifacts/test reports, and protect tokens as well as sensitive data during observability workflows.

## 1. Pipelines and jobs: two levels to look up

A pipeline is a single execution of the CI/CD configuration on a ref and commit. A pipeline contains jobs arranged by stages or `needs` relationships. A job is a specific unit of work such as lint, build, test, publish, or deploy.

```mermaid
flowchart TD
    A[Pipeline #4812] --> B[Stage: build]
    A --> C[Stage: test]
    A --> D[Stage: deploy]
    B --> E[build-api]
    B --> F[build-web]
    C --> G[unit-tests]
    C --> H[integration-tests]
    D --> I[deploy-staging]
    E --> G
    E --> H
    F --> G
    G --> I
    H --> I
```

The pipeline status answers the question about the entire run. Job status helps identify whether a specific step is waiting, running, succeeded, or failed. A pipeline can fail because a required job fails; it can also still be running when another job has already completed.

| Object | Information to inspect | Operational question |
| --- | --- | --- |
| Pipeline | ID, ref, SHA, source, status, duration, URL | Which commit does this run belong to, and where is it at? |
| Job | ID, name, stage, status, runner, duration, allow_failure | Which step is causing slowness or failure? |
| Artifact | Filename, size, expiration, producing job | Can the right output of this run be downloaded? |
| Trace/log | Executed commands, stdout/stderr, executor errors | Why did the job fail or hang? |
| Bridge/trigger job | Downstream pipeline created | Which child or multi-project pipeline is being orchestrated? |
| Test report | Pass/fail/skipped tests and summary | Which failures did the test suite detect? |

## 2. Looking up via the GitLab UI

The UI is well suited when you need to investigate a specific pipeline, read logs in context, open artifacts, or inspect runners and environments.

### Opening the pipeline list

1. Open the project you want to inspect.
2. In the sidebar, open **Build → Pipelines** or **CI/CD → Pipelines** depending on your GitLab version/UI.
3. Use filters to narrow down by branch, tag, status, pipeline source, or time range.
4. Select the pipeline with the matching commit/ref and timestamp.

The list typically shows status, pipeline ID, ref, commit, creation time, and the user who triggered it. Do not rely on the branch name alone: multiple pipelines can run on the same branch but for different commits or different trigger sources.

### Reading the pipeline details page

The pipeline details page lets you observe:

- Pipeline status and pipeline ID.
- Branch or tag, commit SHA, and commit message.
- Pipeline source, such as push, merge request, schedule, or API.
- Stage/job graph and dependency relationships.
- Jobs that are pending/running or failed.
- Downstream pipelines created by trigger jobs.
- Execution duration and links to related merge requests/commits if applicable.

Click a job to open its details page. A job page typically includes the log trace, runner information, start/finish times, status, retry attempts, and an artifact download area if the job produced artifacts.

### Finding the root cause from job logs

When a job fails:

1. Open the failed job from the pipeline graph.
2. Check the end of the log to find the exit code, stack trace, or error message.
3. Scroll upward to identify the first command that produced an error; the final error may only be a consequence of an earlier command.
4. Check the runner/executor, image, service containers, and job duration.
5. Open artifacts or test reports if the job exported them.
6. Compare the commit SHA with the most recent successful run.

Logs can contain internal URLs, request data, workspace paths, or accidentally leaked tokens/passwords. Do not copy full logs into public issues or chats; filter and redact sensitive data before sharing.

### Viewing job retries and downstream pipelines

When a job is retried, GitLab creates a new attempt with a new job ID. The pipeline page may display multiple attempts depending on the UI. Make sure to identify the latest attempt when concluding the current status; an older failed attempt does not necessarily mean the final retry also failed.

For parent-child or multi-project pipelines, open the trigger/bridge job or downstream link to inspect the child pipeline. The parent status can depend on the trigger job's `strategy`; inspect both parent and child when a large pipeline fails in an individual component.

## 3. Understanding pipeline and job statuses

GitLab may add statuses depending on the version and pipeline type. Common statuses include:

| Status | General meaning | What to observe |
| --- | --- | --- |
| `created` | Pipeline/job has just been created | Check workflow rules and creation timestamp |
| `waiting_for_resource` | Waiting for a locked resource, typically related to a resource group | Check which job is holding the resource group and its process mode |
| `preparing` | Runner is preparing the execution environment | Check executor, image pull, and pod/container startup |
| `pending` | Waiting for a matching runner to pick up the job | Check online runners, tags, scope, protected status, and capacity |
| `running` | Pipeline/job is executing | Check logs, duration, runner, and stage progress |
| `success` | Completed successfully | Verify artifacts and deployments if needed |
| `failed` | Required work failed | Open the failed job and find the root error |
| `canceled` | Canceled by a user or an automatic mechanism | Check who or what canceled it and whether a newer pipeline replaced it |
| `skipped` | Job/pipeline was skipped due to rules or conditions | Check `rules`, `when`, and dependencies |
| `manual` | Waiting for a user to trigger a manual job | Check permissions and approvals if it is a sensitive action |
| `scheduled` | Scheduled to run | Check schedule configuration, owner, and ref |

Do not infer status solely from colors in the UI. Read the status label and job graph, because a single pipeline can contain `manual`, `skipped`, or `allow_failure` jobs without causing the pipeline to fail.

### Pipeline status and job status are not the same

- A `success` pipeline means the pipeline completed according to GitLab's success rules; some jobs may be skipped or allowed to fail.
- A `failed` pipeline typically has at least one required job that failed.
- A `running` pipeline can contain pending, running, or manual jobs depending on the graph and orchestration.
- A `canceled` pipeline can result from user cancellation or auto-cancel of redundant pipelines.
- A `failed` job must be distinguished from `allow_failure: true`; a job can fail without failing the overall pipeline.

When generating reports, store both the pipeline status and the list of job statuses instead of recording only a single aggregate status.

## 4. Key data fields during investigation

| Field | Object | How to use |
| --- | --- | --- |
| `id` | Pipeline/job | Identifier used in API endpoints; do not confuse with job name |
| `iid` | Pipeline within project | Sequential number displayed per project in contexts where provided |
| `ref` | Pipeline/job | Branch or tag on which the pipeline runs |
| `sha` | Pipeline | Commit SHA of the pipeline |
| `source` | Pipeline | Mechanism that created the pipeline, such as `push`, `web`, `api`, `schedule`, `trigger`, `merge_request_event`, or `parent_pipeline` |
| `status` | Pipeline/job | Current or terminal status |
| `created_at` | Pipeline/job | Creation timestamp |
| `started_at` | Pipeline/job | Start timestamp if execution has begun |
| `finished_at` | Pipeline/job | Completion timestamp if finished |
| `duration` | Pipeline/job | Execution duration as returned by GitLab |
| `queued_duration` | Pipeline/job | Queue wait time before starting, useful for evaluating runner capacity |
| `runner` | Job | Runner that executed the job, if available |
| `stage` | Job | Stage containing the job |
| `allow_failure` | Job | Whether the job is allowed to fail without failing the pipeline |
| `web_url` | Pipeline | Link to open the pipeline in the UI |

`duration` and `queued_duration` help distinguish whether a pipeline is slow due to execution work or waiting for a runner. If a job has a short duration but a high queued duration, inspect runner tags, capacity, scope, or executor startup rather than only optimizing the script.

## 5. REST API v4: preparing URLs and access permissions

The GitLab REST API v4 has the base URL:

```text
https://gitlab.com/api/v4
```

For self-managed GitLab, replace the host with your instance domain, for example:

```text
https://gitlab.example.com/api/v4
```

The endpoints below use `:id` for the project ID or URL-encoded project path. When writing operational scripts, using the numeric project ID is usually simpler and avoids encoding errors with `/` characters in group/project paths.

### API read tokens

For manual queries or monitoring tools, use a token with least-privilege permissions:

- Personal access token with the `read_api` scope if permitted by organization policy.
- Project access token or group access token with a role/scope sufficient only to read the needed data.
- OAuth access token via `Authorization: Bearer` if the system uses OAuth.
- `CI_JOB_TOKEN` only for endpoints and project access supported by GitLab; permissions also depend on job-token permissions/allowlist.

Example using a private token in the header:

```bash
export GITLAB_URL="https://gitlab.example.com"
export PROJECT_ID="12345"
export GITLAB_READ_API_TOKEN="<token-read-api>"

curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?per_page=20&page=1"
```

The token in the example is a placeholder. Do not hardcode tokens into scripts, URL query strings, repositories, or logs. Store tokens in a secret manager or protected CI/CD variable; do not enable shell tracing around commands containing tokens.

### Read permissions vs. mutating permissions

Listing pipelines, statuses, and logs requires appropriate read permissions. APIs for retry, cancel, play, or creating pipelines mutate state and require higher permissions. Separate read-only tokens from operational tokens; do not use a broad `api`-scoped token for a read-only dashboard when `read_api` suffices.

`CI_JOB_TOKEN` is not a full-permission REST API token. Some endpoints support the job token while others do not; cross-project access may require an allowlist. Check endpoint documentation and the GitLab instance's job-token permission settings before using it.

## 6. Listing a project's pipelines

Endpoint:

```http
GET /projects/:id/pipelines
```

Common query parameters:

| Parameter | Meaning |
| --- | --- |
| `ref` | Filter by branch or tag |
| `sha` | Filter by commit SHA |
| `status` | Filter by pipeline status |
| `source` | Filter by pipeline creation source |
| `username` | Filter by the user who created the pipeline in supported contexts |
| `scope` | Filter by scope group such as branches, tags, running, or finished |
| `updated_after` / `updated_before` | Constrain by update timestamp |
| `order_by` | Sort field supported by the API, such as `id`, `status`, `ref`, `updated_at`, `user_id` |
| `sort` | `asc` or `desc` |
| `per_page` | Number of results per page, usually up to 100 |
| `page` | Page number to fetch |

Example fetching the 20 latest pipelines on the `main` branch:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?ref=main&per_page=20&page=1&order_by=id&sort=desc" \
  | jq '.[] | {id, iid, status, ref, sha, source, created_at, updated_at, web_url}'
```

Example filtering failed pipelines:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?status=failed&per_page=50&order_by=updated_at&sort=desc" \
  | jq '.[] | {id, status, ref, sha, source, updated_at, web_url}'
```

`status` and `source` values must be from the list supported by the GitLab version in use. If the API returns an empty array, check the project ID, token permissions, ref, and filters before concluding the project has no pipelines.

## 7. Getting details of a single pipeline

Endpoint:

```http
GET /projects/:id/pipelines/:pipeline_id
```

`pipeline_id` is the pipeline ID obtained from the API response or details URL, not the branch name and not the job ID. The response typically includes fields such as `id`, `iid`, `project_id`, `sha`, `ref`, `status`, `source`, `created_at`, `updated_at`, `started_at`, `finished_at`, `duration`, `queued_duration`, and `web_url`.

Example:

```bash
PIPELINE_ID="4812"

curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID" \
  | jq '{id, iid, status, ref, sha, source, created_at, started_at, finished_at, duration, queued_duration, web_url}'
```

To investigate a pipeline, first confirm `ref`, `sha`, and `source`. Two pipelines on the same branch with different SHAs can represent two different code states. A tag pipeline must be cross-checked against `CI_COMMIT_TAG` and the tag's commit SHA; an MR pipeline must be inspected in the context of the source/target branches.

## 8. Listing jobs of a pipeline

Endpoint:

```http
GET /projects/:id/pipelines/:pipeline_id/jobs
```

The endpoint returns jobs belonging to the pipeline, typically including `id`, `name`, `stage`, `status`, `ref`, `tag`, `allow_failure`, timestamps, `duration`, `queued_duration`, `runner`, `pipeline`, and artifact metadata.

Example:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100&page=1" \
  | jq '.[] | {id, name, stage, status, allow_failure, created_at, started_at, finished_at, duration, queued_duration, runner}'
```

### Viewing retry attempts

By default, the API may return only the current/latest run of a job. Add `include_retried=true` when you need to investigate older attempts:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?include_retried=true&per_page=100" \
  | jq '.[] | {id, name, stage, status, created_at, started_at, finished_at}'
```

Each retry can have a different job ID. When downloading a trace or artifact, use the job ID of the exact attempt; do not use the job name as a unique identifier because matrix/parallel jobs can share similar names.

### Parent-child and trigger jobs

Trigger jobs/bridge jobs used to create downstream pipelines have their own endpoint:

```http
GET /projects/:id/pipelines/:pipeline_id/bridges
```

This endpoint lets you inspect bridge jobs and triggered downstream pipelines. Calling only the `/jobs` endpoint may not be enough to see the full orchestration relationship of child/multi-project pipelines. Open the returned downstream pipeline ID to query jobs inside the child pipeline.

## 9. Viewing job details and log trace

Job details:

```http
GET /projects/:id/jobs/:job_id
```

Log trace:

```http
GET /projects/:id/jobs/:job_id/trace
```

Example fetching job metadata:

```bash
JOB_ID="98765"

curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID" \
  | jq '{id, name, stage, status, ref, tag, allow_failure, created_at, started_at, finished_at, duration, queued_duration, runner, pipeline}'
```

Example saving the trace to a local file:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/trace" \
  --output job-trace.log
```

The trace is usually raw text content, not JSON. When using `jq`, apply it only to JSON responses; do not use `jq` to parse a raw trace.

### Reading logs systematically

1. Identify the job ID, pipeline ID, and attempt.
2. Find the first command that returned a non-zero exit code.
3. Categorize the error: script, dependency, network, permission, runner/executor, timeout, or resource exhaustion.
4. Correlate the job start time with runner logs/metrics if you have access.
5. Check the commit/ref and image/tool versions.
6. Compare the trace with a successful run on the same runner type.

Do not automatically collect traces from every project into broadly accessible storage. Logs can contain sensitive data and require retention and access controls equivalent to CI data.

## 10. Downloading artifacts and viewing test reports

Artifacts are attached to the job that produced them. API to download the full artifact archive:

```http
GET /projects/:id/jobs/:job_id/artifacts
```

You can download a specific file inside the artifact archive using the endpoint with a file path:

```http
GET /projects/:id/jobs/:job_id/artifacts/*artifact_path
```

Example downloading the archive:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/artifacts" \
  --output job-artifacts.zip
```

Artifacts can expire according to `expire_in` or be deleted by retention policies. If the API returns 404, check the job ID, read permissions, whether the artifact has expired, and whether the job actually uploaded artifacts.

### Test reports

If the pipeline exports a JUnit test report via `artifacts:reports:junit`, GitLab can aggregate test results. The API provides these endpoints:

```http
GET /projects/:id/pipelines/:pipeline_id/test_report
GET /projects/:id/pipelines/:pipeline_id/test_report_summary
```

Example fetching the summary:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/test_report_summary" \
  | jq
```

Results depend on the job producing a valid report and GitLab having processed it. If no report is present, check the `artifacts:reports:junit` declaration, file path, and artifact upload logs. Test reports do not replace the original log when you need to investigate stack traces.

## 11. Pagination and fetching complete data

The REST API typically returns paginated results. Each response may contain only part of the list; if you read only the first page, pipeline/job reports may miss data.

Common pagination headers:

| Header | Meaning |
| --- | --- |
| `X-Page` | Current page |
| `X-Per-Page` | Number of items per page |
| `X-Next-Page` | Next page number; empty when there are no more pages |
| `X-Prev-Page` | Previous page |
| `X-Total` | Total number of items if provided by the endpoint |
| `X-Total-Pages` | Total number of pages if provided by the endpoint |
| `Link` | Standard HTTP Link pagination headers if returned |

`per_page` is usually capped at 100. Use the `Link` or `X-Next-Page` header rather than assuming the last page number from total item counts; some endpoints do not return all total count headers.

Example Bash loop reading all pipeline pages:

```bash
PAGE=1
PER_PAGE=100

while :; do
  RESPONSE_FILE="pipelines-page-${PAGE}.json"
  HEADER_FILE="pipelines-page-${PAGE}.headers"

  curl --fail --silent --show-error \
    --dump-header "$HEADER_FILE" \
    --output "$RESPONSE_FILE" \
    --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
    "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?per_page=$PER_PAGE&page=$PAGE"

  NEXT_PAGE="$(awk 'BEGIN { IGNORECASE=1 } /^X-Next-Page:/ { gsub("\r", "", $2); print $2 }' "$HEADER_FILE")"
  if [ -z "$NEXT_PAGE" ]; then
    break
  fi
  PAGE="$NEXT_PAGE"
done
```

This illustrative script saves each page to a separate file to avoid holding all responses in memory. In production environments, check for empty/error responses, handle retries on HTTP 429/5xx, clean up temporary files after processing, and avoid writing tokens into header or log files. Do not query too aggressively; respect GitLab rate limits.

## 12. Building pipeline status reports

An operational report can combine pipeline metadata and job metadata:

| Report field | Source | Purpose |
| --- | --- | --- |
| Pipeline ID and URL | Pipeline API | Reopen the run for investigation |
| Ref, SHA, source | Pipeline API | Identify the commit and what triggered the pipeline |
| Pipeline status | Pipeline API | Overall status |
| Created/started/finished | Pipeline API | Pipeline timeline |
| Duration/queued duration | Pipeline API/job API | Distinguish execution time from runner wait time |
| Job name/stage/status | Pipeline jobs API | Identify failing or slow steps |
| Runner description/id | Job API | Find the relevant runner pool |
| Retry attempt/job ID | Jobs API with `include_retried` | Distinguish old and new runs |
| Artifact expiry | Job API | Know when temporary outputs are no longer downloadable |

Example `jq` command creating a compact JSON table from the job list:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100" \
  | jq '[.[] | {job_id: .id, job: .name, stage, status, runner: .runner.description, queued_seconds: .queued_duration, run_seconds: .duration}]'
```

To compare durations, use consistent units and handle `null` values for jobs that have not started or have no runner. Do not sum the durations of parallel jobs to infer total pipeline duration; jobs can overlap.

### Useful metrics

- **Pipeline success rate:** number of successful pipelines divided by total finished pipelines in the selected period; clearly define whether canceled/skipped pipelines are included.
- **Failure rate by stage:** number of failed jobs in the stage divided by finished jobs in the stage.
- **Queue time:** `queued_duration` helps detect insufficient runners or mismatched tags.
- **Execution time:** `duration` shows script/executor execution time.
- **Retry rate:** number of jobs with multiple attempts or retries compared to total jobs.
- **Artifact availability:** percentage of jobs with valid artifacts still within retention.

Do not compare metrics across time windows if filters, pipeline sources, or success/failure calculation rules differ. Explicitly record the timezone, time window, project/ref, and statuses included in the denominator.

## 13. Polling, webhooks, and API limits

A dashboard can poll the API periodically to update running pipelines. However, polling too frequently creates load on GitLab and easily hits rate limits.

Principles:

- Only poll pipelines in `pending`, `preparing`, `running`, or `waiting_for_resource`.
- Use an increasing polling interval for long-running pipelines.
- When a pipeline finishes, stop detailed polling and store the final result.
- Cache infrequently changing data such as project metadata.
- Use webhooks/system hooks if you need near-real-time change events and your system can authenticate incoming requests.
- When receiving HTTP 429, honor `Retry-After` if present; for 5xx errors, retry with backoff and a retry limit.
- Avoid querying all jobs/artifacts of every pipeline every few seconds.

Webhooks can reduce polling, but require verifying the secret/token, sender, timestamp, and payload. Do not trust a payload simply because the endpoint received a request; protect the endpoint and prevent replay according to your system's capabilities.

## 14. Read-only APIs vs. state-mutating APIs

This lesson focuses on lookup. However, when building operational tools, you must distinguish `GET` endpoints from endpoints with side effects.

| Action | Common API | Impact |
| --- | --- | --- |
| Read pipeline list | `GET /projects/:id/pipelines` | Read-only |
| Read pipeline | `GET /projects/:id/pipelines/:pipeline_id` | Read-only |
| Read job list | `GET /projects/:id/pipelines/:pipeline_id/jobs` | Read-only |
| Read job trace | `GET /projects/:id/jobs/:job_id/trace` | Read-only access to sensitive log data |
| Download artifact | `GET /projects/:id/jobs/:job_id/artifacts` | Read-only, though it may download internal data |
| Retry pipeline/job | `POST .../retry` | Creates a new execution attempt |
| Cancel pipeline/job | `POST .../cancel` | Stops running/pending work |
| Play manual job | `POST .../play` | Triggers work that may deploy/publish |

`POST` endpoints require appropriate permissions and approvals. A status-reading dashboard should not use a token capable of retry/cancel/play unless there is an explicit operational requirement. Do not automatically retry sensitive jobs simply because a `failed` status appears; first distinguish transient failures from logic bugs or side effects that already occurred.

## 15. Common API error codes

| HTTP status | Common meaning | How to handle |
| --- | --- | --- |
| `200 OK` | Query succeeded | Verify the response contains data and matches filters |
| `400 Bad Request` | Invalid query parameter or request format | Check project ID, pipeline ID, filters, and encoding |
| `401 Unauthorized` | Missing, invalid, or expired token | Check headers, token expiration, and secret injection |
| `403 Forbidden` | Valid token, insufficient permissions | Check scope, role, and endpoint permissions |
| `404 Not Found` | Project/pipeline/job not found, or resource is not visible to caller | Check ID, project path, permissions, and artifact retention |
| `429 Too Many Requests` | Rate limit exceeded | Honor `Retry-After`, reduce frequency, and use pagination/caching |
| `5xx` | Server or dependent service error | Retry with backoff; record request ID/timestamp for investigation |

In some cases, GitLab may return 404 instead of disclosing resources the caller lacks permission to view. Do not conclude a pipeline does not exist from a 404 alone without checking project access and token scope.

## 16. Protecting logs, artifacts, and observability data

Being able to read data via the API does not mean every dashboard user should be able to view all of that data. Pipeline logs, artifacts, and test reports may contain source code, infrastructure details, test data, or accidentally logged secrets.

Best practices:

- Use read-only tokens with minimal scopes and appropriate project access.
- Do not embed tokens in URL query strings; use authentication headers.
- Do not write tokens to debug output, exceptions, or HTTP traces.
- Collect logs/artifacts only when truly needed; pipeline metadata is usually sufficient for overview dashboards.
- Enforce dashboard access controls aligned with the corresponding project/group permissions.
- Mask or redact sensitive data before storing it in observability systems outside GitLab.
- Apply retention and access control to downloaded logs, reports, and artifacts.
- Do not expose raw job traces on public dashboards or in metric labels.
- Do not treat masked CI variables as a guarantee that all logs are safe; scripts can still expose data in other ways.

If a secret is detected in a log/artifact, treat it as a credential exposure incident: revoke/rotate the secret, restrict access to the exposed data, audit download history, and clean up artifacts according to policy.

## 17. Workflow for investigating a failed pipeline

```mermaid
flowchart TD
    A[Receive pipeline ID or URL] --> B[Read pipeline metadata]
    B --> C{Pipeline status?}
    C -- Running/Pending --> D[Check pending/running jobs and runners]
    C -- Failed --> E[List jobs]
    C -- Canceled --> F[Check who/what canceled and replacement pipeline]
    E --> G[Select first failed job by dependency]
    G --> H[Read job details and trace]
    H --> I{Has test report/artifact?}
    I -- Yes --> J[Cross-check report, artifact, and commit SHA]
    I -- No --> K[Inspect logs and executor]
    J --> L[Classify error and record root cause]
    K --> L
    D --> L
    F --> L
```

Steps:

1. Obtain the pipeline ID, project ID, ref, and SHA.
2. Call pipeline details to confirm status/source/timestamps.
3. Call pipeline jobs to identify failed/pending/running jobs.
4. If retried, fetch older attempts as well using `include_retried=true`.
5. Pick the first failing job along the dependency graph, not merely the last job.
6. Fetch job details and trace; read logs within the necessary scope.
7. Download test reports/artifacts if they help reproduce the failure.
8. Cross-check runner, duration, queued duration, and commit SHA.
9. Record the root cause, job ID, pipeline URL, and next actions.

## 18. Checklist for building a pipeline lookup tool

- Identify the project/group and the tool's user permissions.
- Use the correct API v4 base URL for GitLab.com or self-managed.
- Store numeric project IDs or properly URL-encode project paths.
- Use a `read_api`/least-privilege token when only reading is needed.
- Distinguish pipeline ID, pipeline IID, and job ID.
- Filter pipelines by ref, status, source, and time window.
- Fetch pipeline details before drawing conclusions from the list.
- Paginate completely using `Link` or `X-Next-Page`.
- Fetch jobs for the exact pipeline; use `include_retried=true` when investigating retries.
- Use the bridges endpoint for trigger/downstream jobs when needed.
- Download traces/artifacts only when necessary and protect sensitive data.
- Use test report endpoints when pipelines produce valid JUnit reports.
- Track `duration` and `queued_duration` separately.
- Poll with backoff, respect rate limits, and stop when the pipeline finishes.
- Separate read APIs from side-effecting retry/cancel/play APIs.
- Do not log tokens or store raw traces/artifacts beyond required access boundaries.

Looking up pipelines through the UI works well for interactive investigation and viewing logs in context; the REST API is suited for automating queries, reports, and dashboards. When combining pipeline metadata, job attempts, traces, artifacts, test reports, and least-privilege API permissions properly, teams can observe CI/CD state systematically while keeping data and operational permissions secure.
