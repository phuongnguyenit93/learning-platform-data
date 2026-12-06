# Designing Logs and Evidence Sufficient for Investigation Without Leaking Secrets

## Objectives

After this lesson, you will be able to design logs and evidence bundles to trace a CI/CD run, an API request, or a deployment without recording tokens, passwords, or sensitive data. You will learn how to use structured logs, consistent timestamps, correlation IDs, pipeline metadata, and request IDs; collect minimal evidence; restrict access permissions and retention; and verify the integrity of evidence bundles.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. Good logs answer who or which component performed an action, when it happened, on which revision, what the outcome was, and how it links to related requests or jobs. The goal is to preserve enough investigative context while limiting what gets collected and exposed.

## What questions do logs and evidence answer?

When a pipeline or service experiences an incident, teams usually need to determine:

- Which request, commit, schedule, trigger, or manual action started the event?
- Which pipeline, job, commit, and environment handled the event?
- What status did the API or target system return, and how long did it take?
- Which runner/executor ran the job, and were there retries or timeouts?
- Which artifact or image digest was produced and deployed?
- What changes occurred right before the failure appeared?
- Is the evidence trustworthy enough to reconstruct the sequence of events?

Logs are event records emitted during execution. An evidence bundle is a curated collection of logs, reports, and metadata needed to investigate an issue or verify a release. A useful evidence bundle must have clear identifiers, timestamps, origin, and scope; it does not need the entire environment, full request bodies, or secrets.

## Designing structured logs

Prefer logging in JSON Lines format (each line is one JSON object). Structured data is easier to filter, aggregate, and correlate than free-form plain text logs.

An event should include appropriate fields:

| Field | Meaning | Example |
| --- | --- | --- |
| `timestamp` | Event time in UTC, ISO 8601. | `2026-12-01T09:20:31.482Z` |
| `level` | Log severity level. | `INFO`, `WARN`, `ERROR` |
| `event` | Stable event name. | `api_request_completed` |
| `service` | Service or component emitting the log. | `orders-api` |
| `environment` | Environment. | `staging` |
| `pipeline_id` | Related GitLab pipeline. | `4812` |
| `job_id` | Related GitLab job. | `9271` |
| `commit_sha` | Revision tested or deployed. | Full SHA |
| `request_id` | Request ID issued by gateway or service. | `req-...` |
| `trace_id` | Trace ID linking multiple services if tracing is enabled. | W3C trace ID |
| `duration_ms` | Processing duration. | `83` |
| `status_code` | HTTP status or result code. | `200` |
| `error_code` | Standardized error code. | `DEPENDENCY_TIMEOUT` |

Not every event needs every field. Standardize field names and types across jobs/services; fields with no value should be omitted or set to null according to the chosen schema. Avoid free-form text as event names because it hinders aggregation and can easily contain sensitive data.

Example of a completed API request event:

```json
{
  "timestamp": "2026-12-01T09:20:31.482Z",
  "level": "INFO",
  "event": "api_request_completed",
  "service": "orders-api",
  "environment": "staging",
  "pipeline_id": "4812",
  "job_id": "9271",
  "commit_sha": "a1b2c3d4...",
  "request_id": "req-7f21c9",
  "http_method": "GET",
  "route": "/v1/orders/{order_id}",
  "status_code": 200,
  "duration_ms": 83,
  "retry": 0
}
```

This example logs the route template rather than the full URL. The `order_id` value could be business data or personal data; if object correlation is needed, use classified and policy-protected IDs rather than arbitrarily logging every path parameter.

## Timestamps, event ordering, and clocks

Use UTC and ISO 8601 format so logs from runners, API gateways, and services can be compared directly. For example, `2026-12-01T09:20:31.482Z` represents a UTC timestamp with millisecond precision.

Synchronize machine clocks with NTP or an organization-managed time synchronization mechanism. If clock skew between a runner and a service is large, an event may appear to occur before its own cause. During investigation, note:

- `event_time`: timestamp recorded by the emitting component.
- `observed_time`: timestamp when the collection system received the log, if supported by the platform.
- `duration_ms`: duration measured via a monotonic clock within the same process, never by subtracting timestamps from two different hosts.
- `sequence` or span relationship: extra ordering context when multiple events share close timestamps.

Do not infer causality solely from log line ordering across multiple machines. Combine request ID, trace ID, pipeline/job ID, and timestamps to reconstruct the flow.

## Linking logs to GitLab pipelines and jobs

GitLab provides predefined variables usable as non-sensitive metadata:

- `CI_PROJECT_PATH`: project path.
- `CI_PIPELINE_ID`: pipeline ID.
- `CI_JOB_ID`: job ID.
- `CI_COMMIT_SHA`: commit processed by the job.
- `CI_PIPELINE_SOURCE`: pipeline creation source, such as `push`, `merge_request_event`, `schedule`, `web`, or `api`.
- `CI_COMMIT_REF_NAME`: branch or tag name.
- `CI_ENVIRONMENT_NAME`: environment name if the job declares an environment.
- `CI_JOB_URL`: link to the job when available in job context.

Never dump all of `env` or `printenv` just to capture these fields. Select only permitted variables explicitly and construct purposeful log metadata.

Example shell function writing JSON events:

```sh
log_event() {
  level="$1"
  event="$2"
  result="${3:-}"

  jq -cn \
    --arg timestamp "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
    --arg level "$level" \
    --arg event "$event" \
    --arg project "${CI_PROJECT_PATH:-unknown}" \
    --arg pipeline_id "${CI_PIPELINE_ID:-unknown}" \
    --arg job_id "${CI_JOB_ID:-unknown}" \
    --arg commit_sha "${CI_COMMIT_SHA:-unknown}" \
    --arg source "${CI_PIPELINE_SOURCE:-unknown}" \
    --arg environment "${CI_ENVIRONMENT_NAME:-none}" \
    --arg result "$result" \
    '{timestamp:$timestamp,level:$level,event:$event,project:$project,pipeline_id:$pipeline_id,job_id:$job_id,commit_sha:$commit_sha,pipeline_source:$source,environment:$environment,result:(if $result == "" then null else $result end)}'
}

log_event INFO pipeline_started
log_event INFO validation_completed PASS
```

The job image must have `jq` installed. The function accepts only selected fields; never pass tokens, global environment variables, or raw request data to the logger.

## Correlation IDs and trace IDs

When a request traverses a gateway, API, queue worker, and downstream services, each component emits its own logs. Correlation IDs link events belonging to the same operation; trace IDs/span IDs show parent-child relationships and timing across services.

Practical guidelines:

- Prefer preserving the request ID created by the gateway or entry system.
- If none exists, generate a sufficiently random ID at the ingress boundary and propagate it via headers/context.
- Log the ID, but never treat it as a credential or proof of authentication.
- Standardize header names, such as `X-Request-ID`, or use W3C `traceparent` tracing when supported.
- Validate the format and length limit of caller-supplied IDs; prevent arbitrary strings from enabling log injection.
- Never embed emails, usernames, tokens, or personal data inside correlation IDs.

A correlation ID does not replace pipeline ID, job ID, or commit SHA. A single request may interact with different jobs/pipelines; log all relevant identifiers to connect the systems.

Example of an API gateway generating and forwarding a request ID:

```text
Client -> Gateway: GET /v1/orders/123
Gateway: request_id=req-7f21c9
Gateway -> orders-api: X-Request-ID: req-7f21c9
orders-api -> inventory-api: X-Request-ID: req-7f21c9
```

In logs, record the route template like `/v1/orders/{order_id}` and the request ID. Do not log full query strings or request headers, which may contain tokens, emails, or business data.

## Recording API requests without storing sensitive payloads

For API calls, minimal investigative details typically include:

- Service/client name and operation or route template.
- HTTP method and status code.
- Start time or processing duration.
- Request ID/trace ID returned by or passed to the system.
- Retry count, timeout, and error category.
- Related pipeline/job/commit if the request originated from CI.
- Normalized target host or service name, not necessarily the full URL.

Usually you should avoid logging:

- `Authorization`, `Cookie`, `Set-Cookie`, or API key headers.
- Full request/response bodies.
- Query strings with tokens or personal information.
- URLs containing userinfo or credentials.
- Private keys, passwords, connection strings, or global environment variables.
- Stack traces that may expose secrets or user data; if stack traces are required, inspect and redact them before persisting.

### Example of safely measuring API latency

```sh
set -eu

response_file="$(mktemp)"
trap 'rm -f "$response_file"' EXIT

if metrics="$(curl --silent --show-error \
  --output "$response_file" \
  --write-out '%{http_code} %{time_total}' \
  --connect-timeout 5 --max-time 20 \
  --header "PRIVATE-TOKEN: ${API_READ_TOKEN}" \
  "${APPROVED_API_ENDPOINT}")"; then
  http_code="${metrics%% *}"
  elapsed_seconds="${metrics#* }"
  printf '{"event":"api_request_completed","status_code":%s,"duration_seconds":%s}\n' \
    "$http_code" "$elapsed_seconds"
else
  printf '%s\n' '{"event":"api_transport_error","level":"ERROR"}'
  exit 1
fi
```

This example assumes `APPROVED_API_ENDPOINT` is a fixed, controlled endpoint and `API_READ_TOKEN` is provisioned as a secret only to jobs that need it. Do not echo the URL if it might contain query tokens. The response body goes to a temporary file outside the evidence directory, is excluded from logs and artifacts, and is deleted when the script exits.

In production, also capture the request ID from response headers by extracting only that allowlisted header; do not save all response headers because they may include `Set-Cookie` or authentication details. If responses must be saved for debugging, filter fields, cap sizes, and classify data before creating artifacts.

## Redaction must happen before data leaves the process

The safest approach is not to collect secrets in the first place. If a log sink receives a secret and masks it afterward, that secret may already have appeared in job traces, temp files, crash dumps, or intermediate systems.

Follow this order:

1. Select only the fields needed for logging; never serialize whole objects, requests, or environments.
2. Strip sensitive headers and fields in the logger or middleware.
3. Normalize free-form strings: strip control characters, cap lengths, and escape newlines.
4. If sensitive entities must be correlated, use classified internal IDs or proper tokenization/pseudonymization.
5. Test log output using mock payloads containing dummy secret markers before deploying to production.
6. Restrict log read permissions and retention according to purpose.

GitLab masking only masks values meeting masking criteria in job logs. It does not stop scripts from sending secrets over the network, writing secrets into artifacts, splitting/encoding secrets to bypass masking, or printing transformed values. Do not treat masked variables as a comprehensive redaction mechanism.

Never enable `set -x`, `CI_DEBUG_TRACE`, or verbose HTTP header debugging in jobs holding secrets unless governed by special procedures with sanitized data. Debug modes can print commands, expanded variables, or headers directly into traces.

## Evidence bundles for a pipeline run

An evidence bundle should contain enough information to reconstruct the run without copying secrets:

| Component | What to keep | What to exclude |
| --- | --- | --- |
| Run metadata | Project, pipeline ID, job ID, source, ref, commit SHA, runner ID if needed. | Tokens, global environment variables, credentials. |
| Event log | Timestamp, event, level, result, request/trace ID, duration. | Request bodies, auth headers, unfiltered free-form text. |
| Test evidence | JUnit reports, test summaries, failure codes, and test names. | Fixtures containing production data or personal information. |
| Build/release metadata | Artifact names, versions, digests, SBOM references, deployment environments. | Secrets used to publish or deploy. |
| API evidence | Endpoint template, method, status, latency, request ID. | URLs with tokens, cookies, sensitive payloads. |
| Change reference | Commit SHA, tag, merge request ID, or deployment ID. | Internal review comments unnecessary for investigation. |

You do not have to pack every type of evidence into a single archive. You can combine GitLab job traces, JUnit reports, artifact manifests, and centralized logging systems separately. What matters is that each piece has clear identifiers, timestamps, access controls, and retention.

## Creating evidence artifacts in GitLab CI

The following example writes JSON Lines events, selected metadata, and checksums into `evidence/`, then saves them as job artifacts:

```yaml
stages:
  - observe

collect_evidence:
  stage: observe
  image: alpine:3.21
  before_script:
    - apk add --no-cache jq coreutils
  script:
    - mkdir -p evidence
    - |
      log_event() {
        jq -cn \
          --arg timestamp "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
          --arg level "$1" \
          --arg event "$2" \
          --arg project "${CI_PROJECT_PATH:-unknown}" \
          --arg pipeline "${CI_PIPELINE_ID:-unknown}" \
          --arg job "${CI_JOB_ID:-unknown}" \
          --arg commit "${CI_COMMIT_SHA:-unknown}" \
          '{timestamp:$timestamp,level:$level,event:$event,project:$project,pipeline_id:$pipeline,job_id:$job,commit_sha:$commit}'
      }
      log_event INFO evidence_collection_started >> evidence/events.jsonl
      log_event INFO validation_completed >> evidence/events.jsonl
      jq -n \
        --arg project "$CI_PROJECT_PATH" \
        --arg pipeline "$CI_PIPELINE_ID" \
        --arg job "$CI_JOB_ID" \
        --arg commit "$CI_COMMIT_SHA" \
        --arg source "$CI_PIPELINE_SOURCE" \
        '{project:$project,pipeline_id:$pipeline,job_id:$job,commit_sha:$commit,pipeline_source:$source}' \
        > evidence/run-metadata.json
      sha256sum evidence/events.jsonl evidence/run-metadata.json > evidence/SHA256SUMS
  artifacts:
    when: always
    paths:
      - evidence/
    expire_in: 30 days
```

This example records only non-sensitive metadata and puts no tokens into evidence. `when: always` preserves evidence even when the script fails, provided the job reaches the artifact upload phase; it cannot guarantee uploads if a runner dies abruptly or the job is canceled before finishing.

The 30-day expiry is an example. Choose retention based on investigation windows, audit requirements, release lifecycles, and storage policies. If your GitLab version supports `artifacts:access`, restrict artifact downloads to required roles; also review project visibility, membership roles, and job trace access.

Never place `.env` files, home directories, credential files, raw HTTP dumps, or response bodies inside `evidence/`. Before uploading, verify the file list and sizes; artifacts can be downloaded by anyone with sufficient permissions.

## Checking and verifying evidence bundles

Checksums help detect file modification after creation:

```sh
cd evidence
sha256sum --check SHA256SUMS
```

A checksum alone does not prove who created a file or that it came from a trusted pipeline. Anyone who can alter the file can replace the checksum too. For higher-assurance evidence:

- Store artifacts in locations with strict access control and audit trails.
- Bind manifests to pipeline ID, job ID, commit SHA, and artifact digest.
- Sign manifests or generate attestations using separately managed keys.
- Store copies in retention-locked/immutable storage if required by policy.
- Audit who downloads, exports, or transfers evidence.

Never describe an artifact as tamper-proof merely because it includes a `SHA256SUMS` file. Describe the exact integrity mechanism actually enforced.

## Access permissions and retention

Logs and evidence can still reveal internal details such as project names, endpoints, component versions, misconfigurations, and deployment topologies. Even with secrets removed, they require protection.

Access design:

- Grant job trace and artifact read access only to members who need to investigate.
- Configure appropriate project/group roles and restrict visibility.
- Separate permissions to generate evidence from permissions to delete or alter retention when auditing is required.
- Restrict cross-project artifact downloads and never use overly broad job tokens just to pull logs.
- For centralized logging, enforce role-based access, access auditing, and tenant/project isolation.

Retention design:

- Retain operational logs long enough to cover incident detection and investigation cycles.
- Retain release evidence across support, audit, and rollback lifecycles.
- Purge data once its purpose expires per policy; do not retain indefinitely simply because storage allows it.
- Under legal hold or active incident investigation, preserve relevant records per organizational procedures.
- Do not set retention so short that artifacts expire before operators can investigate.

Job trace retention, artifact retention, and centralized log retention may be governed by separate policies. Changing `artifacts:expire_in` does not necessarily change job log retention or retention in external logging systems.

## Observing APIs and pipelines in the same flow

To investigate an API-initiated deployment, link the following layers:

```mermaid
flowchart TD
    A[API request] -->|request_id / trace_id| B[Deployment service]
    B -->|pipeline_id| C[GitLab pipeline]
    C -->|job_id + commit_sha| D[Deploy job]
    D -->|environment + artifact digest| E[Deployment target]
    A --> F[API event log]
    B --> G[Service event log]
    C --> H[GitLab job trace / evidence artifact]
    E --> I[Deployment event log]
```

An investigator can start from the request ID, find the event at the API gateway, retrieve the pipeline ID, open the pipeline/job, verify the commit and artifact digest, and cross-check the deployment event in the target environment. Each system does not need to duplicate every piece of data; they only need shared correlation identifiers and safe metadata.

## Common logging mistakes

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Cannot match events between two services | Request ID not propagated or field names inconsistent. | Standardize correlation headers/fields and log them in every service. |
| Logs have timestamps, yet ordering makes no sense | Clock skew or inconsistent timezones. | Sync NTP, log in UTC, and use trace/span relationships. |
| Secret appears in job trace | Debug trace, `set -x`, echo commands, or exceptions printing variables. | Stop sharing the log, rotate the secret, fix the log source, and assess exposure scope. |
| Secret leaked in artifact | Raw responses, `.env`, or config files included in `artifacts:paths`. | Narrow the file allowlist, redact before saving, and inspect bundles before upload. |
| Logs too large and hard to query | Logging request bodies, repeated stack traces, or schema-less events. | Standardize events, cap string lengths, reduce repetition, and use appropriate log levels. |
| Evidence missing when job fails | Artifacts uploaded only on success or script halted before generating manifest. | Use `artifacts:when: always`, write evidence incrementally, and preserve partial output. |
| Checksum passes yet origin is unclear | Stored only hashes without pipeline/commit/job metadata. | Bind manifests to source revision, pipeline ID, and artifact storage location. |
| Unauthorized people can download evidence | Project visibility or artifact access is too permissive. | Tighten project/artifact permissions, review audit logs, and limit cross-project access. |

When a secret exposure is detected, treat that credential as compromised: revoke or rotate it per procedure, check access logs on target systems, and identify every artifact/log copy containing the value. Never merely delete the log line and keep using the old credential.

## Repeatable investigation workflow

1. Record the initial timestamp, environment, symptoms, and request ID or pipeline ID.
2. Identify the trigger source: API, push, merge request, schedule, trigger, or manual action.
3. Query event logs by correlation ID/trace ID and UTC time window.
4. Correlate with project, pipeline ID, job ID, commit SHA, and runner.
5. Inspect status codes, durations, retries, timeouts, and standardized error codes.
6. Identify the relevant artifact/image digest and deployment environment.
7. Download evidence through authorized channels, verify manifests/checksums, and log access.
8. Compare against the most recent successful run or an equivalent baseline.
9. Document conclusions, supporting evidence, and unknowns; avoid guessing from a single isolated log line.
10. If any secret exposure is suspected, rotate credentials and handle copies under incident response procedures.

## Practice exercise

1. Add a JSON Lines logger to a CI job and record UTC timestamp, project, pipeline, job, commit, and event.
2. Call a test API; log method, route template, status, latency, and request ID without logging headers or bodies.
3. Propagate a correlation ID across two test services and verify events can be traced in both places.
4. Build an `evidence/` directory containing only run metadata, event logs, test reports, and checksums.
5. Add `artifacts:when: always` and appropriate retention; verify artifacts are still produced on normal job failures.
6. Use test inputs containing dummy secret markers to verify the logger drops sensitive fields.
7. Confirm artifacts contain no `.env` files, raw responses, or credential files.
8. Download evidence with an appropriately scoped account, verify checksums, and cross-check pipeline/job IDs.
9. Trace end-to-end from a request ID to pipeline, commit, and deployment event.
10. Write a short incident report grounded strictly in the collected evidence, stating clearly what was verified and what remains unknown.

Once complete, you can produce logs and evidence sufficient to link requests, pipelines, jobs, commits, and deployments without storing secrets. Structured logs, correlation IDs, redaction at source, access-controlled artifacts, and clear retention policies speed up investigations and reduce the risk of data exposure.
