# Requesting Publication of a Validated Deployment or Dropping an Unpublished Deployment

The Central Publisher Portal provides the Publisher API to automate deployment management after a bundle is uploaded. For a deployment in manual management mode, the publisher can ask the Portal to **publish a deployment that passed validation** or **drop an unpublished deployment**. The two actions have different impacts and are only valid in specific states.

In the **Portal and API** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson focuses on two operations: **POST /api/v1/publisher/deployment/{deploymentId}** and **DELETE /api/v1/publisher/deployment/{deploymentId}**. Learners will understand the deployment lifecycle, state preconditions, user token authentication, checking status before calling APIs, reading responses, and building a safe CI/CD workflow. The goal is to control pushing a valid release to Maven Central and handling unpublished deployments when you no longer intend to release them.

## 1. Publish and drop are two different decisions

In the Central Publisher Portal, a deployment represents a single bundle upload. After upload, the Portal runs validation to check whether the bundle meets Maven Central requirements. With publishing type **USER_MANAGED**, once validation succeeds, the deployment transitions to **VALIDATED** and waits for the publisher to decide whether to publish.

- **Publish** instructs the Portal to begin pushing a VALIDATED deployment to Maven Central. Once complete, the state is PUBLISHED and the component becomes available on Central.
- **Drop** removes an unpublished deployment from the managed deployment list. The API allows drop when the deployment is in VALIDATED or FAILED state.
- **Drop cannot be used to retract a PUBLISHED release.** Artifacts released to Maven Central follow the immutability policy; this API is not an endpoint to delete or edit public components.

Do not call publish merely because upload returned success. HTTP 201 at the upload step only indicates the Portal received the bundle and created a deployment ID; you must monitor validation before deciding to publish.

## 2. Endpoints to know

The Publisher API has base URL:

~~~text
https://central.sonatype.com/api/v1/publisher
~~~

Endpoints directly related to the lifecycle:

| Action | HTTP method and path | Purpose |
| --- | --- | --- |
| Upload bundle | POST /upload | Submit bundle and receive deployment ID |
| Read status | POST /status?id={deploymentId} | Retrieve validation/publishing state of deployment |
| Publish | POST /deployment/{deploymentId} | Request publishing a VALIDATED deployment |
| Drop | DELETE /deployment/{deploymentId} | Cancel a deployment in VALIDATED or FAILED state |
| List deployments | GET /deployments | Look up deployments using API-supported filters |

Full URL of the publish endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/{deploymentId}
~~~

Full URL of the drop endpoint:

~~~text
DELETE https://central.sonatype.com/api/v1/publisher/deployment/{deploymentId}
~~~

**deploymentId** is the UUID returned when uploading the bundle. Each upload creates a separate deployment; store the ID linked to the corresponding release, GAV, bundle name, and commit. Do not use GAV or filename in place of deployment ID.

## 3. Authenticating with a Central Portal user token

Requests require an HTTP Authorization header. Sonatype issues user tokens from the Central Publisher Portal. A token has two parts, username and password; the API requires Base64 of both values joined by a colon:

~~~text
base64(username:password)
~~~

Standard header format:

~~~http
Authorization: Bearer <base64-encoded-username-and-password>
~~~

Illustrative string example:

~~~text
username: example_username
password: example_password
Base64: ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
Authorization: Bearer ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
~~~

The values above only illustrate format, not usable credentials. Base64 is encoding, not encryption; anyone holding this string can recover the username/password. Never write the header into logs, shell history, bundle files, POMs, or CI outputs. Never enable HTTP wire logging or curl verbose when requests contain authentication credentials.

Sonatype also notes the non-standard `UserToken` header, yet recommends using `Bearer`; new integrations should not depend on a non-standard header that may be removed in the future. See [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) and [Generate a Portal Token](https://central.sonatype.org/publish/generate-portal-token/).

## 4. Understanding the deployment lifecycle before calling APIs

When uploading a bundle with `publishingType=USER_MANAGED` (default), a deployment goes through the following states:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Upload accepted
    PENDING --> VALIDATING: Validation starts
    VALIDATING --> VALIDATED: All checks pass
    VALIDATING --> FAILED: Validation error
    VALIDATED --> PUBLISHING: POST publish
    PUBLISHING --> PUBLISHED: Sync completed
    VALIDATED --> [*]: DELETE drop
    FAILED --> [*]: DELETE drop
~~~

| State | Meaning | Publishable via API? | Droppable via API? |
| --- | --- | --- | --- |
| PENDING | Bundle uploaded, awaiting validation | Not yet | No |
| VALIDATING | Portal is checking the bundle | Not yet | No |
| VALIDATED | Validation succeeded, awaiting publish decision | Yes | Yes |
| PUBLISHING | Portal is syncing components to Central | Do not call again as a new step | No |
| PUBLISHED | Components published successfully | Not needed | No |
| FAILED | Deployment encountered errors; response may contain `errors` field | No | Yes, if not needed to retain for investigation |

States are data returned by the Portal. Do not infer VALIDATED from the upload request's HTTP status or from the file appearing in the deployment list.

**Decision rule:** call publish only when state is VALIDATED; call drop only when state is VALIDATED or FAILED. If PENDING or VALIDATING, continue checking status. If PUBLISHING, wait for completion. If PUBLISHED, the workflow is complete.

## 5. Reading deployment status

After upload, the API returns a `deploymentId`. Use that ID to read status via `POST /status` with query parameter `id`:

~~~http
POST /api/v1/publisher/status?id=28570f16-da32-4c14-bd2e-c1acc0782365
Authorization: Bearer <base64-token>
~~~

Illustrative response:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "central-bundle.zip",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/vector-core@1.2.0"
  ]
}
~~~

Important fields:

- **deploymentId:** deployment identifier; use this value in publish/drop.
- **deploymentName:** display name provided at upload, useful for identifying the release.
- **deploymentState:** current state in the lifecycle.
- **purls:** package URLs of components in the deployment.
- **errors:** additional error context when the deployment is FAILED (if present in response).

If state is FAILED, read all errors before deciding to drop. Validation errors usually point to the component or file needing fixes; you may need to keep the deployment for Sonatype Support investigation. If state is VALIDATED, cross-check PURLs/GAVs against the intended release before publishing.

## 6. Requesting to publish a VALIDATED deployment

For a deployment uploaded under USER_MANAGED, once status returns VALIDATED, send the request:

~~~http
POST /api/v1/publisher/deployment/{deploymentId}
Authorization: Bearer <base64-token>
~~~

Example with illustrative ID:

~~~bash
curl --request POST \
  --header "Authorization: Bearer <base64-token>" \
  "https://central.sonatype.com/api/v1/publisher/deployment/28570f16-da32-4c14-bd2e-c1acc0782365"
~~~

The documented success response is HTTP 204 No Content. Having no response body is normal. Afterward, the deployment transitions to PUBLISHING, then PUBLISHED once the Portal finishes syncing to Maven Central.

Publish is not a metadata-fixing operation. If the POM, version, signatures, or artifact contents are wrong, return to the build and validation steps; do not publish a deployment merely to clear a state or fix FAILED.

Before sending the request, check:

1. `deploymentId` belongs to the right upload and right release.
2. Current `deploymentState` is VALIDATED.
3. `purls` contains the expected coordinates.
4. Validation Results have zero remaining errors.
5. Release branch/tag has been approved per release workflow.
6. This is an intentional decision to make the artifact public, because a published release cannot be edited/deleted like an unpublished deployment.

After receiving HTTP 204, read status again until PUBLISHED appears. HTTP 204 indicates the publish request was accepted, not necessarily that all files are immediately visible on every Central mirror/cache.

## 7. Canceling an unpublished deployment with DROP

If a deployment is no longer intended for release, the API allows canceling the deployment via DELETE:

~~~http
DELETE /api/v1/publisher/deployment/{deploymentId}
Authorization: Bearer <base64-token>
~~~

Example:

~~~bash
curl --request DELETE \
  --header "Authorization: Bearer <base64-token>" \
  "https://central.sonatype.com/api/v1/publisher/deployment/28570f16-da32-4c14-bd2e-c1acc0782365"
~~~

The documented success response is HTTP 204 No Content. The API allows this operation when the deployment is in VALIDATED or FAILED.

Drop is appropriate when:

- The bundle validated, yet the team decided not to release that version.
- A FAILED deployment was an old attempt and does not need to be retained for investigation/support.
- The team created a duplicate or mistaken release deployment, identified the exact ID to cancel, and confirmed the deployment has not been published.

**Do not drop a FAILED deployment if Sonatype Support investigation is needed.** The API documentation clearly notes that files associated with the deployment can be useful when requesting support; dropping deletes data needed for that process. Save the deployment ID, errors, and necessary evidence, then contact Support before cleaning up.

Drop is not an operation to roll back a public release. If the deployment is already PUBLISHING or PUBLISHED, this DELETE endpoint is not a way to stop or delete components. For published artifacts, follow Maven Central's immutability policy and official support workflow.

## 8. Choosing USER_MANAGED or AUTOMATIC at upload time

Publishing type is chosen at the upload step, not at the publish/drop step:

| Publishing type | Behavior |
| --- | --- |
| USER_MANAGED | Default. Portal validates and waits for the publisher to explicitly publish a deployment in VALIDATED state |
| AUTOMATIC | Portal automatically proceeds to publish after validation succeeds |

If uploaded with USER_MANAGED, you need a status-checking step and a publish or drop decision. If uploaded with AUTOMATIC, do not send an extra POST publish as if the deployment were still awaiting a decision; monitor status for the outcome. When using automatic mode, if a deployment fails validation, read `errors` and create a new bundle after fixing.

For pipelines requiring a manual approval gate, USER_MANAGED separates validation from the publication decision. For release workflows with pre-upload approval controls wanting full automation, AUTOMATIC may fit better. Mode selection must match release policy and pipeline trustworthiness.

## 9. Example API flow from upload to decision

Typical flow with USER_MANAGED:

~~~text
1. Build and inspect deployment bundle
2. POST /publisher/upload?publishingType=USER_MANAGED
3. Receive deploymentId
4. POST /publisher/status?id=<deploymentId>
5. If PENDING/VALIDATING: wait and check again
6. If VALIDATED:
      - cross-check PURL/GAV and approve release
      - POST /publisher/deployment/<deploymentId> to publish
        or DELETE /publisher/deployment/<deploymentId> to drop
7. If PUBLISHING: wait and check again
8. If PUBLISHED: record completion
9. If FAILED: read errors, keep deployment if support is needed
~~~

Example upload creating a deployment ID:

~~~bash
curl --request POST \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED&name=vector-core-1.2.0"
~~~

In a real request, include the Authorization header per Section 3. The endpoint requires `multipart/form-data`, a single part named `bundle`, `application/octet-stream` content, and a specified filename. A successful response is HTTP 201; the body contains the deployment ID for subsequent steps.

### 9.1. Safe invocation example from Bash/curl

The snippet below illustrates using environment variables in a Linux/macOS runner. A secret store supplies `CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD`; do not place real values directly in scripts or command-line arguments:

~~~bash
set +x
CENTRAL_AUTH="$(printf '%s' "${CENTRAL_TOKEN_USERNAME}:${CENTRAL_TOKEN_PASSWORD}" | base64 | tr -d '\r\n')"
export CENTRAL_AUTH
unset CENTRAL_TOKEN_USERNAME CENTRAL_TOKEN_PASSWORD

BASE_URL="https://central.sonatype.com/api/v1/publisher"

DEPLOYMENT_ID="$(
  curl --silent --show-error --fail \
    --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
    --form "bundle=@central-bundle.zip;type=application/octet-stream" \
    "$BASE_URL/upload?publishingType=USER_MANAGED&name=vector-core-1.2.0"
)"

printf 'Deployment created: %s\n' "$DEPLOYMENT_ID"
~~~

This example uses Bash process substitution; it does not run in every shell. In CI, never enable shell tracing (`set -x`), never print `CENTRAL_AUTH`, never use curl verbose, and never upload environment dumps or temporary files as artifacts. If the platform does not support process substitution, use an in-process HTTP client or an equivalent secure header configuration mechanism.

Reading status:

~~~bash
curl --silent --show-error --fail \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
  --request POST \
  "$BASE_URL/status?id=$DEPLOYMENT_ID"
~~~

Once VALIDATED status is confirmed, request publish:

~~~bash
curl --silent --show-error --fail \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
  --request POST \
  "$BASE_URL/deployment/$DEPLOYMENT_ID"
~~~

Or if deciding to cancel an eligible deployment:

~~~bash
curl --silent --show-error --fail \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
  --request DELETE \
  "$BASE_URL/deployment/$DEPLOYMENT_ID"
~~~

The publish/drop requests need no body. After receiving HTTP 204, call status again to confirm the final state. The script only illustrates the protocol; production pipelines should validate UUIDs, HTTP codes, JSON, and states before executing state-changing actions.

## 10. Automating decisions in CI/CD

A release job should be split into steps with clear purposes:

- Upload the bundle and save the deployment ID as a job output.
- Poll status with reasonable increasing intervals, avoiding unnecessary continuous calls.
- Proceed to publish only when `deploymentState == VALIDATED` and GAV/PURL matches the approved release.
- If FAILED, preserve the deployment and error logs for investigation; drop only once confirmed no support is needed and a cleanup decision is made.
- If PUBLISHING, keep waiting.
- If PUBLISHED, mark the release complete and record artifact PURLs/URLs.

Pseudo-code:

~~~text
state = getStatus(deploymentId)

while state in [PENDING, VALIDATING]:
    wait(backoff)
    state = getStatus(deploymentId)

if state == VALIDATED:
    verifyExpectedCoordinates()
    if releaseApprovalGranted:
        publish(deploymentId)
        pollUntil(PUBLISHED or FAILED)
    else:
        dropOnlyAfterExplicitCleanupDecision(deploymentId)

elif state == FAILED:
    preserveForDiagnosis()
    failPipelineWithValidationErrors()

elif state == PUBLISHING:
    pollUntil(PUBLISHED or FAILED)

elif state == PUBLISHED:
    recordReleaseSuccess()
~~~

Do not make `FAILED -> DELETE` a default reflex in the pipeline. If validation errors need support, deployment files are investigative evidence. Separate publish/drop permissions from untrusted test jobs; only protected release jobs should receive the token.

## 11. Handling timeouts, errors, and repeated operations

A request may time out on the client side after the Portal already received or processed the operation. In that situation, do not immediately resend publish/drop merely because the client did not receive a response.

Safe procedure:

1. Keep the upload's deployment ID.
2. Call `POST /status?id=...` to read the current state.
3. If PUBLISHING or PUBLISHED, do not send another publish.
4. If still VALIDATED, re-verify the decision and send only the needed operation.
5. If FAILED, read errors and retain the deployment if investigation is needed.
6. If the API returns authentication or permission errors, check tokens/accounts/namespaces in the secret store and Portal; never print the Authorization header to diagnose.
7. Record HTTP status, secret-scrubbed response body, deployment ID, and request timestamp.

Do not assume publish/drop endpoints have idempotent semantics just because the same request can be sent multiple times. The API documentation describes state preconditions and HTTP results, without making a blanket guarantee that every repeated request is harmless. **Reading status before retrying** is how to avoid wrong decisions when the first response is lost.

HTTP codes must be handled per actual responses and current OpenAPI schema. Do not treat every HTTP 2xx as PUBLISHED: `POST publish` can return 204 while the deployment is only at PUBLISHING; poll status to confirm.

## 12. Key limitations of publish/drop

| Scenario | What to understand |
| --- | --- |
| Deployment VALIDATED | Can publish or drop; must choose one decision |
| Deployment FAILED | Can drop, yet should retain if Sonatype Support investigation is needed |
| Deployment PENDING/VALIDATING | Not yet eligible for publish/drop per API |
| Deployment PUBLISHING | Sync has started; wait for state, do not treat as unpublished deployment |
| Deployment PUBLISHED | Release is public; DELETE drop is not an artifact deletion mechanism |
| Wrong bundle after validation | Fix build and create a new deployment; do not edit contents of an uploaded deployment |
| Accidentally uploaded an already published version | Follow immutability policy and official support workflow; cannot use drop to overwrite |

Maven Central enforces an immutability policy for published components. Once PUBLISHED, a component cannot be updated or deleted like a file in an internal repository. Therefore, the pre-publish approval gate must check GAV, POM, licenses, signatures, checksums, and consumer verification.

## 13. Checklist before publishing or dropping

**Before calling publish**

- [ ] Saved the exact `deploymentId` of the upload.
- [ ] Latest status is VALIDATED.
- [ ] PURL/GAV matches the intended release.
- [ ] Validation has no remaining errors.
- [ ] Publication approval obtained from authorized person/workflow.
- [ ] Request uses `POST /deployment/{deploymentId}` with a valid Bearer token.
- [ ] After HTTP 204, continue polling until PUBLISHED.

**Before calling drop**

- [ ] Confirmed deployment is not PUBLISHED and not in PUBLISHING.
- [ ] Current status is VALIDATED or FAILED.
- [ ] Confirmed this is the exact deployment to cancel, not the wrong ID.
- [ ] Reviewed errors and confirmed the deployment does not need to be retained for Sonatype Support investigation.
- [ ] Deployment cleanup decision approved per internal workflow.
- [ ] After HTTP 204, check status/history as supported by the Portal.

**After completion**

- [ ] Record deployment ID, GAV/PURL, timestamp, and final state.
- [ ] Archive responses/logs with tokens and credentials scrubbed.
- [ ] If PUBLISHED, verify the artifact from Maven Central.
- [ ] If FAILED, preserve evidence and create a new deployment after fixing errors.
- [ ] If dropped, record cancellation reason for audit.

## 14. Hands-on exercise and self-assessment questions

**Exercise.** A team uploaded `vector-core-1.2.0.zip` with `publishingType=USER_MANAGED`. The API returned deployment ID `28570f16-da32-4c14-bd2e-c1acc0782365`. Design the workflow:

1. Call the status endpoint and read `deploymentState`, `purls`, `errors`.
2. If state is VALIDATING, describe how to wait and poll again.
3. If state is VALIDATED and PURL matches `com.acme.libs:vector-core:1.2.0`, compose the `POST publish` request.
4. If state is VALIDATED yet the team decides not to release, compose the `DELETE drop` request.
5. If state is FAILED and the team needs to open a support ticket, explain why it should not be dropped yet.
6. If `POST publish` times out yet status is already PUBLISHING, explain why not to resend `POST`.
7. Record the final outcome and evidence to save for audit.

**Question 1.** Does upload returning HTTP 201 mean the component is public on Maven Central?

**Answer:** No. HTTP 201 indicates the upload created a deployment and returned a deployment ID. You must monitor validation; the deployment may be PENDING, VALIDATING, VALIDATED, or FAILED.

**Question 2.** When should `POST /deployment/{deploymentId}` be called?

**Answer:** When the deployment uses USER_MANAGED and current status is VALIDATED. After the request, state transitions to PUBLISHING, then PUBLISHED once complete.

**Question 3.** Can `DELETE` be called while a deployment is VALIDATING?

**Answer:** No, per documented API conditions. Drop is supported at VALIDATED or FAILED; while PENDING/VALIDATING, continue monitoring status.

**Question 4.** Why should you not drop a FAILED deployment as soon as the pipeline finishes?

**Answer:** The deployment's files may be needed by Sonatype Support for investigation. Keep the deployment, ID, and errors until confirming support is not needed.

**Question 5.** The API returns HTTP 204 after `POST publish`. Can you immediately mark the release PUBLISHED?

**Answer:** No. 204 indicates the request was accepted, while the deployment may still be PUBLISHING. Call the status endpoint until state is PUBLISHED or FAILED.

**Question 6.** Can `DELETE drop` be used to delete a published version because a wrong POM was discovered?

**Answer:** No. The drop endpoint only applies to unpublished deployments in allowed states. PUBLISHED components follow Central's immutability policy; follow the support workflow and release an appropriate fixed version.

---

## Official References

- [Sonatype — Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Central Publisher API OpenAPI/Swagger](https://central.sonatype.com/api-doc)
- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Publishing Requirements and Immutability](https://central.sonatype.org/publish/requirements/immutability/)
- [Sonatype — Uploading a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-upload/)

API endpoints, response schemas, and states may be updated by Sonatype. When implementing a real client, cross-check current OpenAPI and Portal docs, check status before state-changing operations, and retain the deployment ID for audit/support purposes.

**Applied principle:** Only publish a VALIDATED deployment after confirming the right GAV and obtaining release approval; only drop a VALIDATED or FAILED deployment after confirming support evidence does not need to be retained. After each request, read status to confirm actual state. PUBLISHED is a publication point that cannot be reversed via the drop endpoint.
