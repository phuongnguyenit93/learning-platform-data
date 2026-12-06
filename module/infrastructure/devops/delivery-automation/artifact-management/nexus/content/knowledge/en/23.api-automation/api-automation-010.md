# Designing Safe Retry Operations and Step-by-Step Error Handling

## 1. Why Does Automation Need Controlled Retries?

The Nexus Repository REST API enables CI/CD and operational tools to manage repositories, search components/assets, upload packages, run tasks, and collect status. Network requests can time out, drop with connection resets, receive `502`/`504` from reverse proxies, hit `429` from the server, or lose responses even after Nexus has finished processing.

Blindly retrying every request can cause pipelines to create duplicate repositories, upload conflicting artifact bytes, accidentally delete components, or launch tasks multiple times. Conversely, never retrying causes transient network glitches to fail pipelines even when server-side actions could succeed.

This lesson belongs to the **API and Automation** chapter in the Sonatype Nexus Repository operations module. The goal is designing API workflows that recover gracefully from failures while preserving repository state and artifact integrity.

After this lesson, you will be able to:

1. Discover the exact API for your running Nexus version.
2. Distinguish requests safe to retry from requests requiring prior state verification.
3. Design retries with exponential backoff, jitter, attempt caps, and overall timeouts.
4. Handle `401`/`403`/`404`/`409`/`429`/`5xx` according to root cause.
5. Use `continuationToken` to paginate without missing results.
6. Upload artifacts following verify-after-write and checksum verification.
7. Track asynchronous tasks, poll status, and avoid duplicate launches.
8. Write CI scripts with logging, checkpoints, and resumability.

> **Principle:** The Nexus REST API does not provide a universal idempotency key across all endpoints. Design idempotency on the caller side: identify resources using stable keys, inspect state before/after operations, and retry only when you know re-execution is safe.

## 2. Discovering the Version-Matched API

### 2.1. Using Your Nexus Instance's OpenAPI Spec

Nexus Repository serves its OpenAPI document at:

~~~text
https://nexus.example.org/service/rest/swagger.json
~~~

Swagger UI resides in the API section of the Nexus interface:
- Nexus One UI: API tab in navigation.
- Classic UI: **Settings → System → API**.

Instance documentation specifies endpoints, request schemas, responses, parameters, and security requirements matching the running version. The public API Reference is useful for quick lookup, provided you select the right product/version; never copy request schemas from another instance without verification.

Before automating, document in your script repository or runbook:

| Field | Value to Record |
|---|---|
| Nexus base URL | Official hostname and base path |
| Nexus version | Version/build from instance |
| API specification | OpenAPI URL or versioned reference |
| Authentication | Service account/user token or appropriate mechanism |
| Role | Privileges required for endpoints |
| Target repositories | Repository names and formats/types |
| Client runtime | `curl`/PowerShell/Python/Java and version |
| Network path | Proxy, TLS trust, timeouts |

### 2.2. Common Endpoints

| Goal | Illustrative Endpoint | Method |
|---|---|---|
| List repositories | `/service/rest/v1/repositories` | `GET` |
| Inspect repository | `/service/rest/v1/repositories/{name}` | `GET` |
| Create repository | `/service/rest/v1/repositories/{format}/{type}` | `POST` |
| Search components/assets | `/service/rest/v1/search` | `GET` |
| List components | `/service/rest/v1/components?repository=...` | `GET` |
| List assets | `/service/rest/v1/assets?repository=...` | `GET` |
| Get component by ID | `/service/rest/v1/components/{id}` | `GET` |
| Delete component | `/service/rest/v1/components/{id}` | `DELETE` |
| Upload component | `/service/rest/v1/components` | `POST` |
| List tasks | `/service/rest/v1/tasks` | `GET` |
| Invalidate proxy/group cache | `/service/rest/v1/repositories/{name}/invalidate-cache` | `POST` |
| Export configuration | `/service/rest/v1/configuration` | `GET` |

This is an orientation list; endpoints and request schemas depend on format, Nexus version, and edition. Repository creation endpoints are typically format/type-specific; never send one generic JSON body for all formats.

### 2.3. APIs Are Not Immutable Contracts

Nexus 3.81.0 migrated to Jetty 12 with stricter URL parsing. Requests violating RFC 3986 may receive `404` even if previously accepted. For instance, double quotes in queries must be percent-encoded as `%22` if the endpoint expects quoted values; usually unnecessary quotes can be omitted.

Search behavior also changed in Nexus 3.88.0 when migrating completely to SQL search and removing Elasticsearch. Certain wildcard patterns that previously worked may no longer be supported. Therefore:

- Check your instance's OpenAPI spec before upgrading scripts.
- Use proper URL encoding for query parameters.
- Do not rely on legacy wildcard searches without testing on your current version.
- When upgrading Nexus, run contract/smoke tests on critical automation endpoints.

## 3. Authentication and Least Privilege

Create a dedicated account/service account for each automation workload. Never use admin accounts in pipelines.

| Task | Privileges to Review |
|---|---|
| Read repository config | Appropriate repository read/view privilege |
| Search/list assets | Search and browse/read per API |
| Upload components | `nx-component-upload` and appropriate repository edit privilege |
| View assets after upload | Repository browse/read |
| Delete components | Delete privilege scoped to exact repository |
| Manage repositories | Corresponding repository admin privilege |
| Manage tasks | Privileges to view/run tasks |
| Export configuration | Appropriate configuration read privilege |

Sonatype notes component uploads require `nx-component-upload` and repository edit; viewing upload results requires corresponding browse/read permissions. Grant access strictly per repository/format instead of instance-wide wildcards.

### 3.1. Basic or Bearer

API clients can use HTTP Basic or Bearer depending on token/client/version. Bearer example:

~~~bash
curl --fail --show-error \
  -H "Authorization: Bearer $NEXUS_TOKEN" \
  -H "Accept: application/json" \
  "https://nexus.example.org/service/rest/v1/repositories"
~~~

Basic example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  -H "Accept: application/json" \
  "https://nexus.example.org/service/rest/v1/repositories"
~~~

Use HTTPS. Never write `Authorization` headers, passwords, or tokens to logs. Retrieve secrets from a CI secret store; never hardcode them in pipeline YAML or commit settings files.

If data-modifying API requests are authenticated via a reverse proxy rather than directly by Nexus, CSRF protection may require matching headers and cookies. Check Nexus/API documentation for your deployment and proxy flow; never disable CSRF to work around errors.

## 4. Idempotency: Knowing Whether a Request Can Be Re-Run

### 4.1. What Is Idempotency?

An operation is idempotent if executing the same request multiple times leaves the system in the same state as executing it once.

Examples:
- `GET` repository details: does not alter state.
- `PUT` configuration with identical payload: typically sets state to the desired value, though endpoint semantics must be checked.
- `POST` create repository: creates a resource or returns a conflict if the name exists.
- `POST` upload component: may upload or interact with redeploy policy; retries must verify the prior attempt's outcome.
- `DELETE` component: first call may succeed, subsequent calls may return `404`; callers must treat the end state as goal achieved or business error per contract.

**The HTTP method alone is not enough to determine idempotency.** Actual API semantics, deployment policies, and endpoint side effects govern retry behavior.

### 4.2. Retry Matrix

| Request Type | Auto-Retry? | Conditions |
|---|---|---|
| `GET`/`HEAD` reading config/search/assets | Yes, on transient errors | Identical query, bounded attempts and backoff |
| `PUT` setting config | Conditional | Identical payload; check version/state and side effects |
| `POST` create repository | Never blindly retry | After timeout, `GET` to check if name already exists |
| `POST` upload component | Never blindly retry | Verify asset/path/checksum before resending |
| `POST` run task | Never blindly retry | Check existing task/run or state first |
| `POST` invalidate cache/rebuild index | Conditional | Check task/state and impact of repetition |
| `DELETE` asset/component | Conditional | Define desired state and distinguish `404` from permission errors |
| `PATCH` partial update | Per endpoint | Re-read resource and verify update before retrying |

### 4.3. Caller-Side Idempotency Key

When an endpoint lacks an `Idempotency-Key` header, construct a stable key in the pipeline:

~~~text
operationKey = pipelineRunId + repository + artifactCoordinate + sha256
~~~

Store the operation key alongside its state:
- `planned`
- `submitted`
- `verified`
- `failed`
- `needs-investigation`

Before resending:
1. Look up the operation key in the state store.
2. If already `verified`, skip.
3. If `submitted` but the client lost the response, inspect Nexus by component/asset path and checksum.
4. If the exact artifact already exists, mark `verified`.
5. If absent and no request is in flight, resend.
6. If different bytes exist at the same path/version, halt and escalate; never overwrite blindly.

The state store can be a pipeline artifact, lightweight database, or controlled release manifest. Never rely solely on an ephemeral job variable if pipelines can resume on another runner.

## 5. Retry Policy: Exponential Backoff and Jitter

Retrying too aggressively can overload Nexus or upstreams, especially when multiple pipelines fail simultaneously. A baseline policy:

- Retry only transient errors: connection resets, timeouts, HTTP `429`, `502`, `503`, `504`.
- Never auto-retry request/auth/permission errors such as `400`, `401`, `403`.
- For `404`, inspect endpoint/path/resource; retry only if documentation confirms eventual consistency or an incomplete task.
- For `409`, re-read state before deciding.
- Use exponential backoff with jitter.
- Enforce maximum attempts and an overall deadline.
- Honor valid `Retry-After` headers when present.
- Never hold connections/workers open indefinitely.

Example:
- Attempt 1: wait ~1 second.
- Attempt 2: ~2 seconds.
- Attempt 3: ~4 seconds.
- Subsequent attempts grow exponentially up to a cap.
- Add random jitter so pipelines do not retry in lockstep.

Do not hardcode one wait duration across all endpoints. Search `GET` calls can retry faster than tasks or large uploads.

### 5.1. Avoiding Multiplicative Retries Across Layers

If a `curl` wrapper retries 5 times, the pipeline retries 4 times, and the job restarts 3 times, one operation could execute up to 60 times. Designate a single layer to own retries, propagate deadlines/correlation IDs across layers, and log attempt numbers.

## 6. Classifying Errors by HTTP Response

| Status | Common Meaning | Action |
|---|---|---|
| `200`/`201` | Synchronous success / created | Inspect response/body when returned by endpoint |
| `202` | Request accepted, processing asynchronously | Poll task/resource state |
| `204` | Success with no response body | Do not parse JSON |
| `400` | Invalid payload/query | Fix request, do not retry |
| `401` | Invalid credential/token/realm | Check secret, expiry, auth scheme |
| `403` | Missing privilege or CSRF | Check role/endpoint/CSRF |
| `404` | Wrong route or resource absent | Check version/path/id/URL encoding |
| `409` | Conflict / resource already exists | `GET` resource/state and reconcile |
| `413` | Body too large at proxy/gateway | Adjust upload/proxy limits |
| `429` | Rate limit / throttling | Read `Retry-After`, back off, reduce concurrency |
| `500` | Server-side error | Collect request/correlation logs; bounded retry if transient |
| `502`/`503`/`504` | Proxy/upstream/service temporarily unavailable | Back off, check backend and network |

Do not treat all non-`2xx` statuses identically. Log status codes, redacted response bodies, and endpoints for classification.

## 7. Pagination: Always Follow `continuationToken`

Many list/search APIs paginate. Responses typically look like:

~~~json
{
  "items": [
    { "id": "asset-or-component-id" }
  ],
  "continuationToken": "opaque-token"
}
~~~

If `continuationToken` is non-null, send the next request with the exact same query and that token. Repeat until the token is null.

Never increment offsets if unsupported by the endpoint; never assume fixed page sizes across APIs/versions; never drop `continuationToken` after one page; never change filters mid-pagination; and never reuse one query's token on another query.

Bash/`curl` example with `jq`:

~~~bash
set -euo pipefail

BASE="https://nexus.example.org"
REPO="maven-releases"
TOKEN=""

while :; do
  if [ -n "$TOKEN" ]; then
    RESPONSE="$(curl --fail --silent --show-error \
      --user "$NEXUS_USER:$NEXUS_PASSWORD" \
      --get "$BASE/service/rest/v1/components" \
      --data-urlencode "repository=$REPO" \
      --data-urlencode "continuationToken=$TOKEN")"
  else
    RESPONSE="$(curl --fail --silent --show-error \
      --user "$NEXUS_USER:$NEXUS_PASSWORD" \
      --get "$BASE/service/rest/v1/components" \
      --data-urlencode "repository=$REPO")"
  fi

  printf '%s\n' "$RESPONSE" | jq -c '.items[]'
  TOKEN="$(printf '%s\n' "$RESPONSE" | jq -r '.continuationToken // empty')"
  [ -n "$TOKEN" ] || break
done
~~~

In production, never dump responses containing secrets or sensitive data to the console. Write items to structured output, checkpoint tokens if resuming is needed, and protect output files.

## 8. Safe Uploads: Verify-After-Write

Uploads often fail ambiguously when clients time out after Nexus has already received all bytes.

Workflow:
1. Compute local file SHA-256.
2. Construct a release operation key from repository, coordinate/path, version, and digest.
3. Check whether the artifact/path already exists.
4. If present, retrieve metadata/digest and compare.
5. If absent, upload once.
6. If the response times out or drops, do not immediately upload a second time.
7. Search/list assets or `GET` the path to verify.
8. Compare server-side checksum if returned by the API; otherwise, re-download and compute locally.
9. Mark `verified` only when both artifact and metadata match.
10. If the same coordinate/path holds a different digest, halt the pipeline and raise a conflict.

### 8.1. Uploading Components via the Components API

Generic endpoint:

~~~text
POST /service/rest/v1/components
~~~

The body is typically `multipart/form-data` with fields depending on repository format. Maven requires coordinates; npm/PyPI/NuGet and other formats have their own fields. Inspect your instance's Swagger for exact field names, content types, and required metadata.

Illustrative Maven example; exact fields must follow the format API:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --form "maven2.groupId=com.acme" \
  --form "maven2.artifactId=network-client" \
  --form "maven2.version=1.4.0" \
  --form "maven2.asset1=@target/network-client-1.4.0.jar" \
  --form "maven2.asset1.extension=jar" \
  "https://nexus.example.org/service/rest/v1/components?repository=maven-releases"
~~~

Never copy fields from another format. Inspect the response and use the Search/Assets API afterward to verify. Some endpoints may redirect or return different bodies by version; do not assume a JSON response always exists.

### 8.2. Raw Uploads

Raw typically uses `PUT` to the repository path rather than the generic Components API:

~~~text
PUT /repository/raw-hosted/path/to/file
~~~

On timeout:
- `GET`/`HEAD` the path to check the file.
- If present, download or read metadata and compare SHA-256.
- If absent, verify whether the prior request finished or is still in flight before resending.
- If deployment policy forbids redeploy, never replace the path/file; publish a new versioned path.

## 9. Safe Repository Creation When `POST` Times Out

Repository creation is typically a `POST` and may lose its response after the server completes creation.

Caller-side idempotency workflow:

1. Choose a stable, unique repository name.
2. `GET` repository list or `GET` by name if supported by the API.
3. If it already exists, compare format, type, and key settings.
4. If absent, `POST` create.
5. If `POST` succeeds, re-`GET` to confirm.
6. On timeout, `GET` by name before sending another `POST`.
7. If the repository exists with matching config, treat the operation as having achieved its goal.
8. If the same name exists with different config, stop and require review; never blindly overwrite with `PUT`.
9. If still absent, retry `POST` within policy limits.

~~~yaml
desiredRepository:
  name: "maven-team-a"
  format: "maven2"
  type: "hosted"
  versionPolicy: "RELEASE"
  deploymentPolicy: "DISABLE_REDEPLOY"
~~~

Compare meaningful fields; do not compare JSON byte-for-byte since the server may return default fields or different ordering. Never treat HTTP `409` as guaranteed success: re-`GET` the resource and compare against desired state.

## 10. Asynchronous Tasks: Start Once, Poll Many Times

Some APIs create tasks or start long-running operations. Upon receiving HTTP `202` or a response containing a task ID, treat the request as accepted; never send `POST` start again simply because the task has not finished.

Workflow:
1. Send the start command exactly once.
2. Persist the task ID/operation ID and correlation ID.
3. `GET` task list or task details per available API.
4. Poll status with backoff.
5. Continue until terminal state or deadline.
6. If the client lost the start response, look up tasks by name/type/time window before resending.
7. If unable to determine whether the prior request ran, stop and request operator verification.

The Task API can return task ID, name, type, `currentState`, `lastRunResult`, `nextRun`, and `lastRun`. Check your instance's OpenAPI version to confirm the right detail/run endpoints; never assume every task type shares an identical lifecycle.

## 11. Sample Script: Bounded `GET` Retry

The shell function below is strictly for read-only `GET` calls. It retries network errors or selected transient statuses; other `4xx` errors return immediately.

~~~bash
api_get() {
  local url="$1"
  local attempt=1
  local max_attempts=5
  local delay=1
  local body_file
  body_file="$(mktemp)"

  while [ "$attempt" -le "$max_attempts" ]; do
    local status
    status="$(curl --silent --show-error \
      --output "$body_file" \
      --write-out '%{http_code}' \
      --user "$NEXUS_USER:$NEXUS_PASSWORD" \
      --header 'Accept: application/json' \
      "$url" || true)"

    case "$status" in
      200)
        cat "$body_file"
        rm -f "$body_file"
        return 0
        ;;
      429|500|502|503|504|000)
        if [ "$attempt" -eq "$max_attempts" ]; then
          cat "$body_file" >&2
          rm -f "$body_file"
          return 1
        fi
        sleep "$delay"
        delay=$((delay * 2))
        ;;
      *)
        printf 'Non-retryable HTTP status: %s\n' "$status" >&2
        cat "$body_file" >&2
        rm -f "$body_file"
        return 1
        ;;
    esac
    attempt=$((attempt + 1))
  done
}
~~~

This minimal template omits `Retry-After`, jitter, TLS options, overall timeout, and JSON error schemas. Use it to illustrate request classification; add production safeguards and never reuse it for `POST` upload/create/delete.

## 12. Logging, Correlation, and Checkpointing

Every automation operation should log:

| Field | Purpose |
|---|---|
| `operationKey` | Identify the operation across runs |
| `pipelineRunId` | Link to CI run |
| `attempt` | Request attempt number |
| `method`/`endpoint` | Request executed |
| `repository` | Data scope |
| `artifact coordinate`/`path` | Target object |
| `request timestamp` | Log correlation |
| `HTTP status` | Outcome classification |
| `elapsed time` | Detect timeouts/latency |
| `task ID` | Track async operations |
| `artifact digest` | Integrity check |
| `final state` | `verified`/`failed`/`needs-investigation` |

Never log credentials, `Authorization` headers, cookies, or multipart bodies containing sensitive artifacts.

### 12.1. Resuming After Job Cancellation

1. Load operation state.
2. If `verified`, skip.
3. If `submitted`/unknown, `GET` state from Nexus.
4. Compare metadata/checksum against desired state.
5. If matching, update to `verified`.
6. If absent, re-execute per retry policy.
7. If present with unexpected state, transition to `needs-investigation`.

This prevents pipeline retries from turning into duplicate operations or unintended overwrites.

## 13. Troubleshooting by Error Category

| Symptom | Common Cause | Action |
|---|---|---|
| `GET` returns `401` | Wrong/expired token/realm/credential | Check secret, auth scheme, realm |
| `GET` returns `403` | Missing search/read privilege | Check role and repository scope |
| `POST` create returns `409` | Repository name exists | `GET` and compare config |
| `POST` times out, repo already exists | Response lost after server commit | Do not re-`POST`; `GET` to verify |
| Upload times out, asset exists | Server received bytes | Compare checksum and mark `verified` |
| Upload times out, asset absent | Request incomplete or still processing | Wait bounded interval, recheck, then retry |
| `400` on quoted query | Bad URL encoding | Use RFC 3986 percent-encoding or omit quotes |
| `404` on search query | Malformed URL, wrong endpoint/version, or missing resource | Cross-check OpenAPI, URL encoding, query semantics |
| Search misses data | Pagination stopped early or unsupported wildcard | Follow `continuationToken` and test SQL search |
| `429` | Too many requests | Honor `Retry-After`, reduce concurrency |
| `502`/`504` | Proxy/Nexus/upstream timeout | Correlate reverse proxy and Nexus logs |
| Duplicate task runs | Retried `POST` start after timeout | Find existing task before restarting |
| Second delete returns `404` | Resource already deleted | `GET`/list to confirm desired state |
| Pipeline fails despite upload success | Missing verification step | Add search/download/checksum verification |
| Secret appears in logs | Debug/verbose flags or env dump | Redact, rotate secret, audit access |

## 14. Step-by-Step Automation Workflow Implementation

1. **Discover:** fetch OpenAPI, version, endpoints, and privileges.
2. **Define desired state:** target repository/artifact identity and config.
3. **Plan:** construct operation key, overall timeout, retry policy, and checkpoint.
4. **Preflight:** verify auth, repository, and whether the artifact already exists.
5. **Execute:** send request with appropriate timeouts.
6. **Classify:** inspect HTTP status and response; decide to retry or halt.
7. **Verify:** `GET`/search/list and checksum after writes.
8. **Persist:** save operation state, task ID, digest, and pipeline run.
9. **Resume safely:** on job restart, read state before executing.
10. **Review:** inspect logs, rates, error counts, and credential exposure.

Never bundle create/upload/delete operations into a monolithic script without checkpoints. Break operations into steps so every state is observable and recoverable.

## 15. Lab: Designing Retries and Idempotency

### Exercise A — `GET` Repository List

1. Call `GET` repositories.
2. Simulate timeouts and `503`.
3. Configure 5 retries with exponential backoff and jitter.
4. Confirm `401`/`403` are not retried.
5. Record attempt counts and elapsed times.

### Exercise B — Asset Pagination

1. Call the Assets API for a hosted repository with many assets.
2. Follow `continuationToken` until `null`.
3. Save all asset IDs/paths.
4. Count unique items and compare against Search/Browse.
5. Resume from a checkpoint token in lab.

### Exercise C — `POST` Create Repository Timeout

1. Send `POST` to create a lab repository.
2. Simulate the client losing the response after the request.
3. `GET` the repository by name/list.
4. If present with matching config, mark `verified`.
5. If absent, retry.
6. If config differs, halt and log a review record.

### Exercise D — Artifact Upload and Verify-After-Write

1. Create a test file and compute local SHA-256.
2. Upload via Components API or Raw `PUT` per format.
3. Simulate a timeout after the request.
4. Search for the asset/component.
5. Download the file and recompute its hash.
6. Re-upload only if the asset is absent or verified incomplete.
7. If the path exists with a different hash, halt.

### Exercise E — Asynchronous Tasks

1. Launch a lab task.
2. Persist the task ID.
3. Poll state via `GET` with backoff.
4. Simulate losing the start command response.
5. Look up existing tasks before resending start.
6. Record final state and execution duration.

### PASS Criteria

| Criterion | PASS When... |
|---|---|
| API contract | Uses exact instance/version OpenAPI |
| Auth | Uses service account with least privilege |
| Retry | Retries transient errors only, with bounds |
| Idempotency | `POST`/upload/task never duplicates when outcome is ambiguous |
| Pagination | Reads all `continuationToken` pages to `null` |
| Upload | Includes checksum/metadata verification |
| Task | Polls task ID, never blindly restarts |
| Logging | Includes operation key, attempt, status, and digest |
| Secrets | Never appear in logs |
| Resume | Job restarts read state and continue safely |

## 16. Self-Check Questions

1. **Does Nexus provide a universal idempotency key for all REST endpoints?** No; callers must design state checks and operation keys.
2. **Should `GET` retry on timeout?** Yes, with bounds and backoff.
3. **What do you do if `POST` create repository times out?** `GET` to check name and config before `POST`ing again.
4. **What if upload times out, yet the asset already exists?** Compare metadata/hash and mark `verified`, rather than blindly re-uploading.
5. **How should HTTP `429` be handled?** Honor `Retry-After`, reduce concurrency, and back off.
6. **Does HTTP `409` mean the operation succeeded?** No; re-read the resource and compare against desired state.
7. **How should HTTP `202` be handled?** Poll task/resource state instead of resending the start command.
8. **When does pagination end?** When `continuationToken` returns `null`.
9. **Should you assume a fixed page size?** No; follow responses/tokens and the API contract.
10. **Can old wildcard searches break after an upgrade?** Yes; Search moved to SQL in 3.88.0 and certain wildcards are no longer supported.
11. **What did Nexus 3.81.0 change regarding URLs?** Jetty 12 enforces stricter parsing; malformed requests may return `404`.
12. **What privileges are needed to upload components?** `nx-component-upload` and appropriate repository edit; browse/read to verify results.
13. **Why is verify-after-write necessary?** Responses can drop even after server commit, or artifacts may not match expected state.
14. **Why avoid retrying across multiple layers?** Retries multiply, causing heavy load and unexpected duplicate operations.
15. **When should you stop and investigate?** Indeterminate state, matching identity with different digest/config, or retries exceeding deadline.

## Official References

- [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): OpenAPI, endpoints, and schemas by version.
- [Automation](https://help.sonatype.com/en/automation.html): REST API, per-instance OpenAPI, URL parsing, and API UI.
- [Pagination](https://help.sonatype.com/en/pagination.html): `continuationToken` and page traversal.
- [Components API](https://help.sonatype.com/en/components-api.html): listing, getting, deleting, and uploading components.
- [Assets API](https://help.sonatype.com/en/assets-api.html): listing/getting assets, checksums, and pagination.
- [Search API](https://help.sonatype.com/en/search-api.html): searching components/assets, pagination, and SQL search changes in 3.88.0.
- [Repositories API](https://help.sonatype.com/en/repositories-api.html): creating/updating/getting repositories by format/type.
- [Tasks API](https://help.sonatype.com/en/tasks-api.html): listing and tracking tasks.
- [Uploading Components](https://help.sonatype.com/en/uploading-components.html): privileges and hosted repository uploads.

*Endpoints, request fields, authentication, and behavior may differ by Nexus version/edition. Scripts are examples requiring adjustment for your actual shell/client; verify OpenAPI on the exact instance, use lab repositories, and test post-server-commit timeouts before putting retry logic into production.*