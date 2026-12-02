# Checking Actual Status When Upload Fails or Response Is Lost Before Retrying

## 1. Dangerous scenario: client does not know whether upload succeeded

When sending a bundle to the Central Publisher Portal, the client may encounter a timeout, dropped connection, or CI process termination right after sending the request. In this situation, logs may record only a network error without a deployment ID.

That **does not prove the Portal never received the bundle**. The server may have received it and created a deployment, while the response containing the ID was lost on the way back to the client. If the pipeline immediately resends the same bundle, the Portal may create another deployment. The team will then struggle to tell which deployment was the initial submission, which one to publish, and which one needs error handling.

Therefore, when an upload has an unclear outcome, the publisher must **reconcile deployment status before resending**. The Central Publisher Portal provides APIs to list deployments and check status by deployment ID. Combining these APIs with an identifiable deployment name, GAV, namespace, and submission timestamp helps CI locate an upload that may have succeeded.

This lesson belongs to the Portal and API section of the workflow for releasing JVM libraries to Maven Central. After this lesson, learners can:

1. Distinguish definitively rejected uploads from indeterminate upload outcomes.
2. Record sufficient information to identify a single upload attempt.
3. Locate a deployment created by the Portal even when the client lost the response.
4. Interpret PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED, and FAILED states.
5. Decide when to keep waiting, publish, fix the bundle, or retry.
6. Design CI that avoids submitting duplicate deployments simply because a prior request timed out.

## 2. Understanding upload request outcomes

### 2.1. Uploading a bundle and deployment ID

The Portal Publisher API receives bundles via:

```http
POST https://central.sonatype.com/api/v1/publisher/upload
Content-Type: multipart/form-data
Authorization: Bearer <portal-token>
```

The multipart request has a single part named `bundle`, containing the archive and having a filename. The API supports two optional query parameters:

- `name`: identifiable name for the deployment in the Portal.
- `publishingType`: `AUTOMATIC` or `USER_MANAGED`; defaults to `USER_MANAGED` if omitted.

When the upload is accepted, the API returns HTTP 201 Created and the response body is the deployment ID. Illustrative example:

```text
HTTP/2 201
Content-Type: text/plain;charset=UTF-8

28570f16-da32-4c14-bd2e-c1acc0782365
```

Deployment ID is the identifying key that must be saved to query status, publish, or drop the deployment via API. CI should record the ID immediately upon receipt, together with GAV, deployment name, timestamp, build ID, and bundle checksum.

### 2.2. Why a timeout does not equal failure

An upload request has multiple stages: client connects, sends headers, sends multipart body, server receives and processes bundle, server creates deployment, and then returns response. The connection can drop at any stage.

| What the client observed | What can be concluded? | Appropriate action |
| --- | --- | --- |
| DNS lookup or TCP/TLS connect failed before sending request | Reasonable basis to conclude request did not reach endpoint, if logs prove body was not sent | Fix connectivity then send request |
| Client errored while sending multipart body | Unknown whether server received full body | Reconcile deployment before resending |
| Client reported timeout after sending body | Server may have created deployment yet response did not return | Reconcile deployment before resending |
| Server returned HTTP 201 and client received deployment ID | Upload was accepted by Portal | Save ID and query status |
| Server returned HTTP 4xx with error body | Request rejected per received response; must read code and error details | Fix root cause before retrying |
| Server returned HTTP 5xx or gateway timeout | Outcome may be indeterminate because error occurred at server/gateway | Reconcile before retrying |

Some HTTP clients only log a timeout without indicating how much of the request body was sent. If you cannot prove the request was never sent, treat the outcome as an **ambiguous outcome**.

### 2.3. Do not assume upload is idempotent

The upload API uses HTTP POST and Portal documentation does not publish an idempotency key mechanism for this endpoint. Query parameter `name` is only a recognizable label; it must not be treated as a deduplication key or a guarantee that two requests with the same name will merge into one deployment.

Therefore:

- Do not automatically retry POST upload on timeout.
- Do not treat the same filename, same deployment name, or same checksum as a guarantee that the Portal will create only one deployment.
- Before resending, check the deployment list and status of the previous submission.

## 3. Recording details before uploading

Reconciliation becomes difficult if every deployment has a generic name like `Deployment` or `release`. Before uploading, generate a searchable name and save a record of the release attempt.

### 3.1. Setting a traceable deployment name

You can use a structure such as:

```text
<project>-<version>-<ci-run>-<attempt>

Example:
report-core-1.4.0-build-582-attempt-1
```

This name helps operators distinguish multiple attempts within the same release. Deployment name is not an idempotency key; it is solely an attribute for identification and searching.

Avoid placing tokens, personal emails, internal paths, or sensitive data into the deployment name. Keep the name short enough to read easily in the Portal and logs.

### 3.2. Saving a release attempt record

Before sending, CI should record at minimum:

| Field | Example | Purpose |
| --- | --- | --- |
| Namespace / groupId | com.example | Narrow down deployment search scope |
| GAV | com.example:report-core:1.4.0 | Match components inside deployment |
| Deployment name | report-core-1.4.0-build-582-attempt-1 | Locate deployment in list |
| Publishing type | USER_MANAGED | Know whether deployment needs manual or automatic publish |
| CI run/build ID | 582 | Trace the job that built the bundle |
| Upload attempt | 1 | Distinguish submissions within a release |
| Bundle SHA-256 | Archive checksum value | Compare intended bundle with attempt bundle |
| Upload start time | UTC timestamp | Narrow search time window |
| Deployment ID | Recorded immediately upon HTTP 201 | Query exact status |
| Final state | PUBLISHED, FAILED... | Record actual outcome |

Do not write bearer tokens or secret values into the release attempt record. Only store secret name/version references if needed to trace authentication configuration.

### 3.3. Saving responses and logs safely

When calling the API, CI should record:

- HTTP status code.
- Request send timestamp and response receipt timestamp.
- Deployment name and bundle filename.
- Deployment ID if response had a body.
- Request/correlation ID if provided by intermediary systems.
- Secret-filtered error messages.

Do not enable logging that can print the Authorization header, tokens, passwords, or private signing key contents. You can retain curl or HTTP client stdout/stderr after verifying credentials are masked.

## 4. Finding the deployment when the upload response is lost

### 4.1. Using the list deployments API

The Central Publisher API provides the endpoint:

```http
GET https://central.sonatype.com/api/v1/publisher/deployments
Authorization: Bearer <portal-token>
```

This endpoint lists the account's deployments and supports optional filters. Current filter and pagination structures are documented in OpenAPI at:

https://central.sonatype.com/api-doc

When searching for a deployment whose ID was lost, use the list API to narrow by namespace, name, or state if the corresponding filters exist in the API version in use; otherwise, fetch the list and match locally. Check all result pages when the API returns paginated data.

Example calling the endpoint without filters:

```bash
curl --silent --show-error \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/deployments"
```

`CENTRAL_BEARER` is a secret created from the Central Portal user token and injected into the CI environment. Do not print this variable's value to the terminal or logs.

### 4.2. Matching deployment candidates

Do not pick a deployment solely because the name looks similar. Cross-check multiple signals:

1. Does the namespace match the expected `groupId`?
2. Does the deployment name match the name sent in the request?
3. Are `createTimestamp` and `updateTimestamp` close to the upload time?
4. Do deployment components or PURLs contain the exact artifact/version?
5. Does deployment state match the timing and publishing type?
6. If the API allows inspecting deployment files, does the file list match the expected bundle?

A deployment list item can provide `deploymentId`, `deploymentName`, `namespace`, `deploymentState`, creation/update timestamps, and component info. Use these fields to find candidates, then query detailed status using the deployment ID.

If multiple deployments share the same namespace or similar names, do not guess which one was the recent upload. Compare timestamps, GAVs/PURLs, and bundle components. If still indistinguishable, leave the deployments untouched and ask the release owner or Central Support to verify.

### 4.3. Checking on the Central Publisher Portal UI

The list API is convenient for automation; the Portal UI is a supplementary verification channel:

1. Open https://central.sonatype.com/publishing/deployments.
2. Sign in with an account authorized to view the namespace.
3. Search for the deployment by name and upload time window.
4. Inspect namespace, state, deployment name, and validation results.
5. Record the located deployment ID in the CI release record.

If the API and UI do not show the deployment immediately after a timeout, wait briefly and query again. Do not conclude "does not exist" from a single immediate search right after the request.

## 5. Querying status with the deployment ID

Once the ID is found, use the status endpoint:

```http
POST https://central.sonatype.com/api/v1/publisher/status?id=<deployment-id>
Authorization: Bearer <portal-token>
```

Example:

```bash
curl --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Illustrative response:

```json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "report-core-1.4.0-build-582-attempt-1",
  "deploymentState": "VALIDATING",
  "purls": [
    "pkg:maven/com.example/report-core@1.4.0"
  ]
}
```

This is an illustrative response. Actual data may include an `errors` field or other details depending on state.

## 6. Interpreting deployment states

The Central Publisher Portal API uses the following main states:

| State | Meaning | Next action |
| --- | --- | --- |
| PENDING | Bundle uploaded and awaiting validation service processing | Wait and query again; do not upload duplicates |
| VALIDATING | Validation service is checking the bundle | Wait for results; if unusually prolonged, check service status |
| VALIDATED | Bundle passed validation and awaits publisher clicking publish when using USER_MANAGED | Inspect GAV and deployment, then publish that exact deployment if release is approved |
| PUBLISHING | Deployment has been requested to publish and is syncing to Maven Central | Wait for final state; do not resend bundle |
| PUBLISHED | Deployment successfully uploaded to Maven Central | Verify artifact by GAV and record release complete |
| FAILED | Deployment encountered errors; status response may have `errors` field with details | Read errors, fix root cause; retain deployment if support is needed |

### 6.1. PENDING, VALIDATING, or PUBLISHING

These are in-progress states. When receiving one of these states:

- Keep the deployment ID.
- Continue polling status with reasonable intervals, increasing backoff if needed.
- Do not resend upload merely because the state has not changed yet.
- If the pipeline has a time limit, finish the job in a waiting state while preserving the deployment ID so another workflow can continue tracking.

A status request is a read-status operation; it differs from POST upload which creates a new deployment.

### 6.2. VALIDATED

VALIDATED means the bundle passed checks. With USER_MANAGED (default), the deployment still awaits a manual publish action in the Portal. If the workflow uses the API, you can call:

```http
POST https://central.sonatype.com/api/v1/publisher/deployment/<deployment-id>
Authorization: Bearer <portal-token>
```

Publish only after confirming the deployment contains the right GAV, right version, and has approval. Do not re-upload simply because the state is VALIDATED.

With AUTOMATIC, the Portal automatically transitions to publish after validation succeeds. Do not call manual publish as if the deployment were USER_MANAGED; continue monitoring until PUBLISHED or FAILED.

### 6.3. FAILED

Read the `errors` field in the status response and validation results in the Portal. Categorize the cause, such as:

- Missing required artifact, POM, or metadata.
- Missing or invalid `.asc` signature.
- Checksum mismatch.
- Inappropriate GAV/namespace or version.
- Improperly structured bundle or invalid files.

Fix in build/publishing configuration, create a new bundle, and submit a new deployment after understanding the previous outcome. Record both the old and new deployment IDs in the same release record for traceability.

If a Sonatype support request is needed, **do not drop the FAILED deployment before support reviews it**, because files attached to the deployment may help investigation. Only drop a deployment in an API-permitted state once confirmed no support retention is needed and an explicit cleanup decision is made.

### 6.4. PUBLISHED

PUBLISHED confirms the deployment was uploaded to Maven Central. Publishers should still verify from a consumer's perspective:

1. Cross-check PURLs/GAVs in the status response.
2. Verify the artifact is accessible at the published coordinates.
3. Create a Maven or Gradle consumer to resolve the dependency.
4. Verify POM, JAR, and signatures with the published public key.
5. Save the deployment ID, state, timestamp, and checksums in the release record.

Do not resend the bundle once the deployment is in PUBLISHED state. Maven Central does not allow editing or overwriting a published release; if a content error is discovered, handle it via a new version policy and appropriate support workflow.

## 7. Timeout-handling procedure before retrying

This is an actionable CI/CD playbook when POST upload fails to return a deployment ID.

### Step 1 — stop automatic retries

Mark the attempt as `UPLOAD_OUTCOME_UNKNOWN`. Preserve the bundle, checksums, deployment name, namespace, GAV, build ID, and secret-scrubbed logs. Do not re-trigger the upload task inside the same error-handling branch.

### Step 2 — search deployments by recorded metadata

Call `GET /api/v1/publisher/deployments` using the same Central Portal account/token. Filter or match by namespace, deployment name, timestamp, and GAV. If multiple pages exist, read all relevant pages.

### Step 3 — verify the candidate

If a matching candidate is found, take its `deploymentId` and call `POST /api/v1/publisher/status?id=...`. Cross-check PURLs/components and state before deciding the next step.

### Step 4 — handle by state

- PENDING, VALIDATING, PUBLISHING: wait and poll.
- VALIDATED: if USER_MANAGED, inspect and publish the existing deployment.
- PUBLISHED: record success, do not re-upload.
- FAILED: read errors, keep deployment if support is needed, fix bundle, and create a new attempt per release workflow.

### Step 5 — if no candidate is found yet

If the first query finds no deployment:

1. Wait briefly for the Portal to finish recording it.
2. Re-query the deployment list with the right namespace and time window.
3. Check the Deployments tab on the Portal.
4. Verify whether the client actually finished sending the multipart body or errored before sending.
5. If still absent yet the request may have reached the server, keep the attempt in an indeterminate state and consult Central Support or the release owner before resending.

Retry only with strong evidence that the prior upload did not create a deployment, or an operational decision accepting the risk of creating an extra deployment. Each retry needs a new attempt number and deployment name so it is not confused with the prior attempt.

Absence of a deployment in a single list call right after a timeout is not absolute proof the server never received the request.

## 8. Handling examples with curl

The following commands illustrate API usage. They use an environment variable for the bearer token; never substitute real tokens in docs or commits.

### 8.1. Finding a deployment

```bash
curl --silent --show-error \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/deployments"
```

Use OpenAPI at https://central.sonatype.com/api-doc to check current filters and pagination for the list endpoint. When fetching the full list, cross-check `namespace`, `deploymentName`, `createTimestamp`, `deploymentState`, and components.

### 8.2. Checking the located deployment ID

```bash
curl --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

If the response has `deploymentState` equal to FAILED, save `errors` and validation results before fixing the bundle.

### 8.3. Publishing a VALIDATED deployment

Use only for a USER_MANAGED deployment confirmed accurate and approved:

```bash
curl --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

The API can return HTTP 204 No Content when the publish request is accepted. Keep polling status until the deployment reaches a final state.

## 9. Avoiding operational mistakes in automation

| Wrong practice | Risk | Proper practice |
| --- | --- | --- |
| Auto-retrying every POST on timeout | Creates multiple deployments for the same bundle | Reconcile via deployment list and status before retrying |
| Using generic deployment names like `Deployment` | Hard to identify attempts | Name with project, version, CI run, and attempt |
| Checking only client HTTP status | Misses cases where server accepted yet response was lost | Check actual state on Portal |
| Treating VALIDATED as public | Consumers cannot download artifacts yet | Publish if USER_MANAGED then wait for PUBLISHED |
| Treating PUBLISHING as failed | May create duplicate deployments | Continue polling status |
| Dropping FAILED deployments immediately | Loses data needed for support | Retain deployment when investigation is needed |
| Relying solely on webhooks | Webhooks may miss or duplicate notifications depending on Portal conditions | Use status API as verification source; webhooks only assist notification |
| Not saving deployment ID | Loses track of release after job ends | Write ID to release record and build artifact metadata |
| Printing all request headers to logs | Exposes bearer token | Mask Authorization and secrets in logs |

### 9.1. Webhooks are a supplementary signal

Central Publisher Portal supports webhooks sending notifications with deployment ID, deployment name, timestamp, state, and package URLs. Webhooks are useful to wake monitoring workflows or notify release teams.

However, webhooks should not be the sole source for concluding state. Sonatype documentation notes some limitations: VALIDATED notifications are not sent when `autoPublish` is enabled in the Maven plugin; PUBLISHED notifications may be duplicated or omitted depending on publish conditions. When deciding to retry or confirming a release, query the status/list API or check the Portal.

### 9.2. Archiving deployment history

Central Publisher Portal cleans up old deployments from the Deployments tab after a period of time. Therefore, CI must store deployment ID, GAV, checksums, timestamp, final state, and build ID in the organization's release archive. Do not rely on the Portal keeping deployment history indefinitely.

## 10. Distinguishing the Publisher API from the compatible OSSRH Staging API

Some legacy plugins can submit artifacts via the OSSRH Staging API compatibility service instead of calling the Portal Publisher API directly. These are two distinct integration paths.

- **Portal Publisher API:** uploads bundles via `POST /api/v1/publisher/upload`, returns deployment ID, and queries via `POST /api/v1/publisher/status`.
- **OSSRH Staging API compatibility service:** legacy plugins can upload following Maven repository layout; the publisher must call manual endpoints per Sonatype guides to transfer the deployment into the Portal.

For the OSSRH compatibility flow, Sonatype docs describe `GET /manual/search/repositories` to find the repository key; results include `portal_deployment_id` which can be used with the Portal status API. When uploading via manual endpoints, `publishing_type=portal_api` can be chosen to upload into the Portal and then continue querying status via the Portal Publisher API.

Do not use the OSSRH compatibility service's repository key as a deployment ID. If the pipeline uses a legacy plugin, clearly identify the endpoint and staging transfer workflow before performing reconciliation.

## 11. Checklist before allowing a retry

Before resending a bundle whose upload outcome was unclear:

- [ ] Previous attempt marked `UPLOAD_OUTCOME_UNKNOWN`.
- [ ] Bundle, SHA-256, GAV, namespace, deployment name, and CI run ID saved.
- [ ] No old upload request still running in the background.
- [ ] Queried `GET /api/v1/publisher/deployments`.
- [ ] Checked relevant pages/filters and cross-checked name, namespace, timestamp, and components.
- [ ] Checked Deployments tab on the Central Publisher Portal.
- [ ] If a candidate was found, retrieved deployment ID and called status API.
- [ ] If status is PENDING/VALIDATING/PUBLISHING, chose to keep waiting instead of uploading anew.
- [ ] If status is VALIDATED, confirmed publishing type and decided to publish the exact deployment.
- [ ] If status is PUBLISHED, halted upload and verified artifact from the consumer side.
- [ ] If status is FAILED, saved errors and validation results before fixing.
- [ ] If deployment not yet found, re-queried and verified whether request could have reached the server.
- [ ] Retry decision recorded; new attempt has a distinct name and attempt number.

## 12. Hands-on exercises and self-assessment questions

### Exercise 1 — response lost after upload

A pipeline sends bundle `com.example:report-core:1.4.0` with deployment name `report-core-1.4.0-build-582-attempt-1`. The client times out after sending the multipart body and receives no deployment ID.

Describe the steps to search for the deployment in the Portal API, cross-check namespace/name/time/PURL, obtain the deployment ID, and inspect status. Explain why the bundle must not be resent immediately.

### Exercise 2 — handling states

For each state below, decide the next action:

- PENDING
- VALIDATING
- VALIDATED with publishing type USER_MANAGED
- VALIDATED with publishing type AUTOMATIC
- PUBLISHING
- PUBLISHED
- FAILED

Specify which states require waiting, which require publishing, which require fixing the bundle, and which must not be re-uploaded.

### Exercise 3 — designing safe retries

Design a pseudo-workflow for CI including branches: upload returns 201, timeout after sending body, 4xx, 5xx, deployment found, not found, and multiple candidates. Each branch must clearly record deployment ID, status, and retry conditions.

### Self-assessment questions

1. Why does a timeout after sending a request not prove the Portal never received the bundle?
2. What information does the HTTP 201 response provide that must be saved immediately?
3. Is deployment name an idempotency key? Why or why not?
4. Which endpoint lists deployments and which queries status by ID?
5. How does VALIDATED differ from PUBLISHED?
6. When should a FAILED deployment be retained for Central Support?
7. Why should multiple fields such as namespace, timestamp, and GAV/PURL be checked instead of only deployment name?
8. Why should webhooks supplement rather than replace the status API?
9. What is the difference between the Portal Publisher API and the OSSRH Staging API compatibility service?

A reliable release pipeline must know which deployments the Portal accepted, which are processing, and which are public. Reconciling status before retrying avoids duplicate uploads, preserves release traceability, and resolves errors on solid evidence.

## 13. Official References

- [Sonatype — Publishing By Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload endpoint, deployment ID, status, publish/drop, and inspecting deployments.
- [Sonatype — Central Publisher API OpenAPI](https://central.sonatype.com/api-doc): current endpoint list, filters, schemas, and API parameters.
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, deployment UI, and webhook notifications.
- [Sonatype — Publishing By Using the Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): legacy plugin compatibility flow, finding repository keys, and transferring deployments to the Portal.
- [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment history cleanup policy and how to request historical data.

APIs, filters, and UIs may be updated. When implementing a real client, verify the current OpenAPI spec and uphold the principle: if the POST upload outcome is indeterminate, reconcile deployments before resending.
