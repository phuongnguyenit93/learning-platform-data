# Retrying Upload Without Checking Whether the Previous Deployment Was Accepted

## 1. Scenario: client reports an error, yet the server may have received the bundle

A pipeline builds a JVM library, creates a bundle, and sends an upload request to the Central Publisher Portal. After sending nearly all the data, the connection resets, the runner times out, or the job is canceled. Logs only show that the curl/Maven/Gradle command failed; no deployment ID was written to the output.

The common reaction is to immediately rerun the upload step. This is a dangerous mistake because a client-side error does not prove the request was not accepted by the Portal. The server may have saved the bundle and created the deployment, while the response containing the deployment ID was lost on the way back.

If the same bundle is sent again, the pipeline may create an extra deployment for the same release candidate. Two deployments could both be validated, both await publish, or both be published automatically if the request uses automatic publishing. Operators then struggle to tell which deployment is the authoritative one.

In the Central Publisher API, uploading a bundle is a POST request to `/api/v1/publisher/upload`. When the upload is accepted, the Portal returns HTTP 201 and a deployment ID. This ID is used to check status, publish, or drop the deployment. The API documentation does not describe an `Idempotency-Key` or guarantee automatic deduplication when a client resends the same bundle. Therefore, the upload operation must not be treated as idempotent. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

This lesson focuses on one operational rule: **when the upload outcome is unclear, reconcile deployments before sending a new upload request.**

After this lesson, learners can:

1. Distinguish a rejected upload from an upload with an indeterminate outcome.
2. Create a release identity to link the bundle, GAV, CI run, and deployment.
3. Look up existing deployments via the Portal UI or Publisher API.
4. Decide whether to continue polling, wait for approval, publish, keep FAILED for investigation, or re-upload.
5. Design CI without blind retries after timeouts or HTTP 5xx.
6. Avoid publishing the same GAV twice and preserve audit evidence.

## 2. Why retrying immediately after a timeout is unsafe

### 2.1. Losing the response does not mean losing the request

An upload has two independent directions:

- **Request:** the runner sends the bundle over the network to the Portal.
- **Response:** the Portal sends the HTTP status and deployment ID back to the runner.

The connection can break after the server received and processed the request but before the runner received the response. Client-side logs in that situation are insufficient to determine whether the server created a deployment.

Example:

1. Runner sends bundle `report-core-1.4.0.zip`.
2. Portal receives the bundle and creates deployment D-123.
3. Portal sends HTTP 201 with ID D-123.
4. Proxy or runner loses connection before saving the response.
5. Pipeline ends with a timeout.
6. Operator reruns upload and Portal may create a second deployment D-456.

At step 5, the client does not know D-123 already exists. Retrying without checking turns an ambiguous outcome into two submissions.

### 2.2. POST upload has no exactly-once guarantee in the API docs

Portal documentation states that POST upload accepts a bundle and returns a deployment ID when accepted. It also documents APIs to list deployments and check status by deployment ID. The documentation does not publish an idempotency key mechanism allowing the same submission to be safely retried after a lost response.

Therefore:

- Do not assume the same filename or same deployment name will be deduplicated.
- Do not assume the same SHA-256 will make the Portal return the old deployment ID.
- Do not assume automatic HTTP client retries on POST are safe.
- Do not treat the runner failing to log a deployment ID as proof the deployment does not exist.

Deployment name is a human-readable label for operators to identify deployments. It aids reconciliation, not idempotency.

### 2.3. Two deployments can be created for the same GAV

Two identical or nearly identical bundles can be submitted as two separate deployment records. This creates several risks:

- A reviewer may publish the wrong deployment.
- One deployment may be VALIDATED while the other is still VALIDATING.
- An automatic job may proceed to publish while an operator is handling the other job.
- CI logs record different deployment IDs for the same version.
- If one deployment becomes PUBLISHED, Maven Central does not allow overwriting the contents of the same release version.

Central Publisher Portal is not a staging repository for updating the contents of an already published release. If an artifact is PUBLISHED and found to be wrong, a new version must be released per versioning policy. [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/).

## 3. Classifying upload outcomes before deciding to retry

| Client-side outcome | What can be concluded | Action |
| --- | --- | --- |
| Received HTTP 201 and deployment ID | Portal accepted upload and returned ID | Persist ID reliably then check status by ID |
| Connection failed before sending request body | Request likely never reached Portal | Verify logs/network; if certain it was not sent, may retry |
| Request body sent, but response timed out / connection lost | Outcome indeterminate | Stop retrying, reconcile deployment first |
| HTTP 502/503/504 or gateway error after sending body | Backend may have processed before gateway error | Reconcile Portal/API before re-uploading |
| HTTP 400/401/403 with clear response | Request usually rejected due to payload, auth, or permissions | Fix root cause; do not repeat the exact request |
| HTTP 413 | Bundle exceeds request/upload limit | Check bundle size and packaging |
| HTTP 429 | Request exceeded rate limit or quota | Respect backoff/policy; check deployments before resending if request was sent |
| CI canceled after upload but before saving ID | Unknown whether upload was accepted | Use deployment name, GAV, and timestamp to find deployment |
| Plugin reports timeout while waiting for validation | Upload may have succeeded; status-waiting step timed out | Check Portal and continue tracking existing deployment |

Not all HTTP errors mean the same thing. If the server returns a clear 4xx response, address the corresponding cause. For timeouts, lost responses, or gateway 5xx after sending data, treat the state as **unknown** until reconciled.

## 4. Preparing a release identity before uploading

To locate the right deployment after a timeout, the pipeline must create reconciliation information before sending the bundle.

### 4.1. Saving candidate information

A minimal release record should contain:

| Field | Example | Purpose |
| --- | --- | --- |
| GAV | com.example:report-core:1.4.0 | Identify component/version |
| Bundle name | report-core-1.4.0 | Locate deployment in Portal |
| Bundle SHA-256 | Hash of ZIP before upload | Distinguish which bundle was sent |
| CI run ID | release-1842 | Link deployment to pipeline |
| Run attempt | 1 | Distinguish reruns of the same workflow |
| Git commit | SHA of built source | Identify source contents |
| Trigger | Tag or manual request | Trace release reason |
| Publishing type | USER_MANAGED or AUTOMATIC | Identify publish flow |
| Upload start time | UTC timestamp | Narrow down deployment by time |
| Deployment ID | UUID returned by Portal | Query and control deployment |
| Deployment state | PENDING to PUBLISHED/FAILED | Determine next step |

For multi-module releases, record all GAVs or PURLs of components in the bundle. Do not rely solely on one module's name if the bundle contains multiple artifacts.

### 4.2. Setting a reconcilable deployment name

The Portal lets you pass the `name` query parameter to give the deployment a readable name. Include:

- Project or release train name.
- Release version.
- CI run ID or change request ID.

Examples:

```text
report-core-1.4.0-run-1842
platform-libraries-2026.11.30-run-1842
```

Do not put tokens, passwords, private repository URLs, or sensitive information into the deployment name. The name is only a reconciliation label; you must still verify GAV, timestamp, and state.

### 4.3. Computing checksums before upload

Linux/macOS:

```bash
sha256sum central-bundle.zip
```

Windows PowerShell:

```powershell
Get-FileHash .\central-bundle.zip -Algorithm SHA256
```

Save the hash alongside the release record before sending the request. The hash confirms the local file the pipeline intended to send; it does not by itself prove the Portal received the file. If the API/Portal does not provide a bundle hash to compare against, use deployment name, GAV, PURL, timestamp, and CI logs to identify the candidate.

## 5. Safe upload workflow

### 5.1. Prevent two pipelines releasing the same GAV concurrently

Configure CI concurrency/locking per project and version. GitHub Actions example:

```yaml
concurrency:
  group: maven-central-report-core-1.4.0
  cancel-in-progress: false
```

In multi-repository or multi-workflow setups, use a shared lock mechanism or release coordinator to prevent two independent pipelines from uploading the same GAV simultaneously.

Concurrency only prevents jobs with the same key from running in parallel. It does not resolve a deployment already accepted in a previous run, nor does it replace post-timeout reconciliation.

### 5.2. Pre-send checks

Before uploading:

1. Confirm GAV and release version.
2. Confirm the namespace belongs to the Portal account.
3. Confirm the bundle is complete and can be extracted.
4. Verify POM, JAR, Sources, Javadoc, checksums, and signatures.
5. Compute SHA-256 and save the release record.
6. Check the Portal for any previous deployment for the same candidate.
7. Set a deployment name containing the run ID.
8. Choose USER_MANAGED in pilots or when approval is required; use AUTOMATIC only when policy permits.

### 5.3. Upload and persist the ID immediately

Example using the Portal Publisher API:

```bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=report-core-1.4.0-run-1842&publishingType=USER_MANAGED"
```

When the upload is accepted, the success response is HTTP 201 and the body contains the deployment ID. Write the ID to the release record immediately upon receipt, before running polling or publish steps. [Sonatype — Uploading a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-api/).

Do not store the ID only in a process environment variable. Save it to a CI output/artifact or a release record system that persists after the job ends. Do not store tokens in the record.

## 6. Procedure when a timeout or lost response occurs

When the client does not receive a deployment ID, transition to internal state `UPLOAD_OUTCOME_UNKNOWN`. Do not rerun upload in the error-handling branch.

### Step 1 — Stop automatic retries

- Disable default HTTP client retry policies for the POST upload request.
- Do not re-trigger the release job before checking the Portal.
- Preserve the bundle, SHA-256, logs, and CI run ID.
- Record request start/end timestamps in UTC.
- If the request may have sent the body, treat the outcome as indeterminate.

### Step 2 — Check saved logs and responses

Look in:

- curl/Maven/Gradle logs around upload time.
- CI step outputs or output variables.
- Job artifact/log archives.
- Release records or deployment IDs written before the job timed out.
- Reverse proxy/API gateway logs if the organization manages an intermediary layer.

If HTTP 201 and a deployment ID are found, use that ID to check status. You no longer need to search by deployment name unless cross-verifying.

### Step 3 — List deployments for the right account

The Central Publisher API has the endpoint:

```http
GET https://central.sonatype.com/api/v1/publisher/deployments
```

This endpoint lists deployments and supports optional filters per the API reference. Send the request using the Portal token of the right publisher account:

```bash
curl --request GET \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/deployments"
```

You can inspect the same list in the Central Publisher Portal under the Deployments tab. Search by deployment name, upload time window, account, and component/GAV if the response includes PURLs. When using filters, check supported query parameters in the current OpenAPI spec; do not guess filter names. [Central Publisher API reference](https://central.sonatype.com/api-doc).

### Step 4 — Reconcile candidates

Do not select a deployment solely because the name matches. Compare at minimum:

- Deployment name recorded before upload.
- Creation timestamp close to upload start time.
- Correct publisher account.
- Component PURL/GAV matching the candidate.
- CI run ID or description if included in the deployment name.
- Current state.

If multiple deployments match, stop and investigate. Do not publish any candidate until the right deployment is identified.

If the list does not show the deployment immediately after the timeout, wait briefly and query again. One empty search is not enough to prove the request was never accepted.

### Step 5 — Check status by deployment ID

Once the deployment ID is found, call:

```bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

The status response provides deployment ID, deployment name, state, PURLs, and an errors field if the deployment failed. Use the deployment ID to continue tracking; do not re-upload the bundle simply because the previous client timed out. [Sonatype — Verify Status of the Deployment](https://central.sonatype.org/publish/publish-portal-api/).

### Step 6 — Decide based on deployment state

| State | Interpretation | Action |
| --- | --- | --- |
| PENDING | Portal created the deployment and is awaiting validation | Continue polling the same deployment ID |
| VALIDATING | Portal is checking the bundle | Wait for results; do not re-upload |
| VALIDATED | Bundle is valid and awaiting manual publish | Inspect GAV/bundle, await approval, then publish this deployment |
| PUBLISHING | Portal is syncing to Maven Central | Continue polling; do not submit a second deployment |
| PUBLISHED | Release is already published | Stop uploading, post-verify artifact on Maven Central |
| FAILED | Deployment was created but validation/publish failed | Read errors, keep evidence, fix bundle, then decide to create a new deployment |

FAILED does not mean the upload request was not accepted. It means the Portal has a deployment record and processing failed. If Sonatype Support investigation is needed, keep the FAILED deployment because files and errors may be needed for support. Only drop FAILED after saving evidence and confirming no investigation is needed.

## 7. If no deployment is found

Not finding a deployment on the first query is still not enough to retry. Check in order:

1. Was the right Portal account/token used?
2. Are you querying the wrong environment or endpoint?
3. Does the deployment name in the request match the release record?
4. Are filters or pagination omitting results?
5. Does the search time window cover the upload attempt?
6. Do logs prove the request body was never sent?
7. Do any webhooks, Portal UI entries, or API lists show a deployment was created?

If no deployment exists after reasonable reconciliation attempts, logs prove the request did not send a body or the connection failed before sending the request, and there is no evidence the server received the request, a new upload may be performed. Generate a new run/attempt ID and continue tracking the deployment ID.

If you cannot determine whether the request reached the server, keep the state as unknown and escalate to a release operator/Central Support with timestamps, deployment name, GAV, run ID, and credential-scrubbed logs. Do not create a new deployment just to test whether it works.

Note: deployments shown in the Portal are cleaned up after 90 days. For older releases, rely on the deployment ID saved in the release record or ask Central Support to look it up; do not use the Portal list as a permanent audit store. [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/).

## 8. Distinguishing upload, validation, and publish

Some mistaken retries stem from treating any non-PUBLISHED state as a failed upload.

| Stage | Evidence | Submit a new bundle? |
| --- | --- | --- |
| Request not sent | Logs prove no request body was sent | Can submit for the first time |
| Upload accepted | HTTP 201 and deployment ID | No |
| PENDING/VALIDATING | Deployment already exists, Portal is processing | No |
| VALIDATED | Validation succeeded, awaiting publish | No; publish existing deployment after approval |
| PUBLISHING | Portal is pushing artifact to Central | No |
| PUBLISHED | Artifact published | No; release version is immutable |
| FAILED | Deployment has errors | Only create a new deployment after understanding errors and fixing candidate |

If `publishingType=USER_MANAGED`, a VALIDATED deployment requires a publish action. If `publishingType=AUTOMATIC`, the Portal automatically publishes after validation succeeds. In both cases, a deployment in VALIDATING or PUBLISHING does not need re-uploading.

For an already PUBLISHED release, do not attempt to resend the same GAV to fix contents. Central requires published components to be immutable; create a new version if artifact fixes are needed.

## 9. Timeout errors when using the Central Publishing Maven Plugin

The Central Publishing Maven Plugin can build the bundle, upload, and wait for a deployment state according to configuration. By default, `autoPublish` is `false` and `waitUntil` defaults to `validated`. The plugin also has `waitMaxTime` to limit wait duration.

If the Maven command ends due to a timeout during the waiting phase:

1. Check logs before the timeout error for a deployment name/ID if printed by the plugin.
2. Open Portal Deployments and find the deployment by name, version, and time.
3. If an ID is present, check status or continue monitoring in the Portal.
4. If state is VALIDATED, perform approval/publish per workflow.
5. If state is PUBLISHED, run post-verification and mark the release complete.
6. Only create a new deployment if the previous deployment FAILED or was verified not to have been accepted.

Do not rerun `mvn deploy` simply because the Maven process timed out waiting. A timeout in the wait step does not mean the upload failed.

Example configuration waiting until publish:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
  </configuration>
</plugin>
```

`waitUntil=published` tells the plugin to wait until the deployment is uploaded, validated, and published. If the wait times out, you must still check Portal state before rerunning `deploy`. Check the current plugin version and configuration in Sonatype documentation. [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 10. Webhooks are not the single source of truth

Central Publisher Portal supports webhooks notifying deployment state. Webhooks can help CI or release systems know when a deployment reaches VALIDATED, PUBLISHING, PUBLISHED, or FAILED.

However, Sonatype documentation notes that PUBLISHED webhooks may be sent in duplicate or may not be sent depending on publish conditions. Therefore:

- Treat webhooks as a signal to trigger a check.
- Save the deployment ID from the webhook payload.
- When receiving a webhook, call the status API to confirm the current state.
- Have polling/reconciliation in case webhooks are lost.
- Do not re-publish or re-upload merely because a webhook has not arrived.

Duplicate webhooks also do not mean two deployments exist; a missing webhook also does not mean the deployment failed. The status API by deployment ID is what confirms current state. [Sonatype — Webhook request details](https://central.sonatype.org/publish/publish-portal-guide/).

## 11. Bash example for handling uploads without blind retries

The following shell snippet illustrates distinguishing HTTP 201, transport errors, and other HTTP statuses. It does not auto-retry when the outcome is unclear:

```bash
#!/usr/bin/env bash
set -euo pipefail

BUNDLE="central-bundle.zip"
DEPLOYMENT_NAME="report-core-1.4.0-run-1842"
UPLOAD_URL="https://central.sonatype.com/api/v1/publisher/upload"
RESPONSE_FILE="$(mktemp)"

cleanup() {
  rm -f "$RESPONSE_FILE"
}
trap cleanup EXIT

HTTP_CODE="000"
set +e
HTTP_CODE="$(curl --silent --show-error \
  --output "$RESPONSE_FILE" \
  --write-out '%{http_code}' \
  --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  --form "bundle=@$BUNDLE" \
  "$UPLOAD_URL?name=$DEPLOYMENT_NAME&publishingType=USER_MANAGED")"
CURL_EXIT=$?
set -e

if [ "$CURL_EXIT" -ne 0 ] || [ "$HTTP_CODE" = "000" ]; then
  echo "Upload outcome unknown. Reconcile Portal deployments before retry."
  exit 20
fi

if [ "$HTTP_CODE" = "201" ]; then
  DEPLOYMENT_ID="$(tr -d '\r\n' < "$RESPONSE_FILE")"
  if [ -z "$DEPLOYMENT_ID" ]; then
    echo "HTTP 201 received but deployment ID is missing. Reconcile before retry."
    exit 21
  fi
  printf '%s\n' "$DEPLOYMENT_ID" > deployment-id.txt
  echo "Upload accepted. Deployment ID saved."
  exit 0
fi

case "$HTTP_CODE" in
  4*)
    echo "Portal returned HTTP $HTTP_CODE. Inspect response and fix request/permissions."
    ;;
  5*)
    echo "Portal/gateway returned HTTP $HTTP_CODE. Reconcile deployments before retry."
    ;;
  *)
    echo "Unexpected HTTP $HTTP_CODE. Inspect response and reconcile before retry."
    ;;
esac
exit 22
```

This is a flow-control example, not a full production client. In production:

- Save `deployment-id.txt` to a durable CI artifact/output.
- Record bundle SHA-256, GAV, run ID, and deployment name alongside the ID.
- Validate response body and UUID format before using the ID.
- Never print the `Authorization` header contents.
- If the API returns 5xx or curl loses connection after sending the body, invoke the reconciliation workflow.
- Do not enable retries on POST upload without a state reconciliation mechanism.

## 12. Designing a retry policy for CI

A safe retry policy must distinguish repeatable operations from side-effecting operations.

| Operation | Auto-retryable? | Condition |
| --- | --- | --- |
| GET deployment list | Yes, with backoff | Same account/token, rate-limited |
| POST status by deployment ID | Yes, with backoff | Read-only status check for a known ID |
| POST upload bundle | No blind retry | Only upload a new bundle after reconciliation proves the previous attempt was not accepted or the previous deployment FAILED and the candidate was fixed |
| POST publish deployment ID | No blind repeat | Read status first; only call when state is VALIDATED with proper approval |
| DELETE deployment | No blind retry | Only when state permits, with exact ID and evidence saved |

Set exponential backoff for status-reading operations, avoiding continuous polling. For example, a 5, 10, 20, 40-second schedule may fit internal systems, while respecting Portal rate limits and timeout policies. Do not use a polling schedule as a substitute for checking deployment state.

### 12.1. Separating the upload task from the wait task

Design the pipeline into resumable steps:

1. `prepare`: build bundle, checksums, and release manifest.
2. `upload`: submit exactly once and save deployment ID.
3. `reconcile`: if upload outcome is unknown, search for deployment first.
4. `wait-validation`: poll by deployment ID.
5. `approve`: authorized person approves the VALIDATED deployment.
6. `publish`: publish the existing deployment.
7. `verify`: verify PUBLISHED state and artifact on Maven Central.

If a job is canceled during `wait-validation`, the next run only needs to read the saved deployment ID and resume polling. Do not rerun `prepare`/`upload` by default.

### 12.2. Persisting state outside the runner lifecycle

CI runners can be terminated, lose disk, or be replaced. Therefore, the release record must persist outside the process:

- CI artifacts or job outputs with sufficient retention.
- Internal release database or deployment registry.
- Change record linked to the run ID.
- Secret manager holds credentials only; do not use it to store deployment state.

At minimum, save the deployment ID immediately upon receiving HTTP 201. If the ID was not received, save state `UPLOAD_OUTCOME_UNKNOWN` and reconciliation data.

## 13. Things NOT to do

- Do not automatically rerun POST upload when curl returns a timeout error.
- Do not treat `deploymentName` as an idempotency key.
- Do not publish a deployment solely because the name matches; verify GAV/PURL and timestamp.
- Do not submit the same release across multiple concurrent runners or workflows without concurrency control.
- Do not use webhooks as the sole source for deciding whether to retry.
- Do not drop a FAILED deployment before saving errors/logs if investigation support may be needed.
- Do not delete a VALIDATED deployment just to try uploading again.
- Do not upload the same GAV after PUBLISHED to attempt overwriting the artifact.
- Do not allow tokens to appear in command echo, debug logs, or release manifests.
- Do not delete bundles/logs right after a timeout; they are evidence needed for reconciliation.

## 14. Post-incident decision matrix

| Scenario | Deployment found? | State | Decision |
| --- | --- | --- | --- |
| Client received HTTP 201 and ID | Yes | PENDING/VALIDATING | Continue tracking that ID |
| Client received HTTP 201 and ID | Yes | VALIDATED | Review and publish that deployment |
| Client received HTTP 201 and ID | Yes | PUBLISHING | Wait for completion |
| Client received HTTP 201 and ID | Yes | PUBLISHED | Post-verify; do not re-upload |
| Client timed out after sending body | One matching candidate | Any state | Link release record to ID; handle per state |
| Client timed out after sending body | Multiple matching candidates | Multiple states | Stop, compare GAV/name/time/run; do not publish yet |
| Client timed out after sending body | Not seen yet | Unknown | Query again, check account/filters/logs; do not retry yet |
| Request explicitly rejected | No | None | Fix root cause then send new request |
| Previous deployment FAILED | Yes | FAILED | Keep evidence, fix candidate; create new deployment per approved decision |
| Previous deployment PUBLISHED | Yes | PUBLISHED | Cannot change contents of same version; create new version if fixes needed |

## 15. Operational checklist

### Before upload

- [ ] GAV/version confirmed.
- [ ] Bundle verified and extractable.
- [ ] Bundle SHA-256 saved.
- [ ] Deployment name includes project/version and CI run ID.
- [ ] Release record has source commit, trigger, and publishing type.
- [ ] No other pipeline is uploading the same GAV.
- [ ] Checked previous deployments if this is a rerun.

### During upload

- [ ] POST upload is not blindly auto-retried.
- [ ] HTTP status recorded.
- [ ] HTTP 201 body deployment ID saved immediately.
- [ ] Tokens do not appear in logs.
- [ ] If response lost, job transitions to `UPLOAD_OUTCOME_UNKNOWN`.

### During reconciliation

- [ ] Using the right Portal account and token.
- [ ] Checked deployments API or Portal UI.
- [ ] Cross-checked deployment name, GAV/PURL, timestamp, and CI run.
- [ ] Retrieved status by deployment ID.
- [ ] Handled according to current state.
- [ ] Not publishing ambiguous candidates or multiple duplicate candidates.

### After publish

- [ ] State reaches PUBLISHED.
- [ ] Public artifact downloadable from Maven Central.
- [ ] POM/JAR/classifiers are correct.
- [ ] Checksums/signatures verified.
- [ ] Deployment ID and release evidence archived long-term.
- [ ] Pipeline reruns can resume from the saved deployment ID.

## 16. Hands-on exercises and self-assessment questions

### Exercise 1 — response lost after upload

A job sends a bundle to the Portal, the log ends with a connection reset, and there is no deployment ID. Design the steps to determine whether the Portal created a deployment. List the fields to compare before linking a found deployment to the release candidate.

### Exercise 2 — two deployments for the same GAV

An operator retries an upload after a timeout. The Portal shows two deployments with the same PURL but different names, and one deployment is VALIDATING. State how to determine which deployment came from the first CI run, which came from the retry, and why neither should be published yet.

### Exercise 3 — Maven plugin timeout

The Maven Central Publishing Plugin exits because waiting for `validated` timed out. Check logs and the Portal to determine whether the upload was accepted. Explain why immediately rerunning `mvn deploy` can create a duplicate deployment.

### Exercise 4 — duplicated or missing webhooks

A release system receives two PUBLISHED webhooks for the same deployment ID; another deployment never receives a PUBLISHED webhook. Design a mechanism calling the Publisher API status endpoint to synchronize state instead of relying on webhook counts.

### Exercise 5 — building a retry state machine

Design internal states including PREPARED, UPLOADING, UPLOAD_OUTCOME_UNKNOWN, ACCEPTED, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED, FAILED, and RECONCILIATION_REQUIRED. Define state transition events and conditions allowing a new upload.

### Self-assessment questions

1. Why does a client-side timeout not prove the Portal never received the bundle?
2. What do HTTP 201 and a deployment ID indicate?
3. Why should `deploymentName` not be treated as an idempotency key?
4. What information should be saved before sending POST upload?
5. Which API lists deployments and which checks status by ID?
6. When a VALIDATED deployment is found, what is the next step?
7. Why should you not re-upload while a deployment is PUBLISHING?
8. If a deployment is FAILED, when should it be kept to aid investigation?
9. Why should webhooks not be the sole source of truth?
10. Why does concurrency control not replace reconciliation?
11. If a deployment is already PUBLISHED but the artifact is wrong, how should the version be handled?
12. What condition is strong enough to allow a new upload after a timeout?

## 17. Official References

- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): bundle upload, deployment ID response, status, publish, and drop.
- [Sonatype — Central Publisher API OpenAPI](https://central.sonatype.com/api-doc): deployment list, status, published check, and control endpoints.
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, publish, post-publish immutability, and webhooks.
- [Sonatype — Maven Publishing](https://central.sonatype.org/publish/publish-portal-maven/): `autoPublish`, `waitUntil`, and Maven plugin wait times.
- [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment records cleaned up after 90 days and how to request audit information.

API and plugin documentation may change. When implementing retry/reconciliation in production, check the OpenAPI spec and release notes for the current version. If the API does not provide an idempotency guarantee for uploads, uphold the principle: reconcile state before resending a deployment-creating request.
