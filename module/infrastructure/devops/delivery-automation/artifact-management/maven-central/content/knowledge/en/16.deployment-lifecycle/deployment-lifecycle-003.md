# Understand the PUBLISHING, PUBLISHED, and FAILED states

When Central Publisher Portal receives a Maven bundle, uploading does not mean the artifact has been released. Portal continues inspecting the bundle, awaits a publish decision if using manual mode, and then distributes the files to Maven Central. In that sequence, the three states **PUBLISHING**, **PUBLISHED**, and **FAILED** indicate whether the deployment is currently distributing, has finished, or encountered an error.

Properly understanding these three states helps the release team control CI/CD pipelines accurately: not reporting a release complete while Portal is still processing, not re-uploading duplicates when a client times out, and having sufficient data to investigate failed deployments. This lesson belongs to the **Deployment Lifecycle** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, focusing on reading states, querying deployments, handling errors, and recording release evidence.

## 1. Which stages does a deployment pass through?

Central Publisher Portal manages each upload with a deployment ID. This ID is returned when a bundle upload succeeds and is used to query status, publish, or drop the deployment.

States returned by the Publisher API in the deploymentState field:

| State | Meaning | Typical action |
| --- | --- | --- |
| **PENDING** | Bundle has been uploaded and is waiting for the validation service to process. | Save deployment ID and wait for the next state. |
| **VALIDATING** | Validation service is inspecting the bundle. | Monitor results; do not publish yet. |
| **VALIDATED** | Bundle passed validation and awaits manual user publish if using USER_MANAGED. | Review deployment and publish if approved. |
| **PUBLISHING** | Deployment was manually or automatically published and is being uploaded/distributed to Maven Central. | Continue monitoring; do not mark release complete yet. |
| **PUBLISHED** | Deployment has been successfully uploaded to Maven Central. | Record release complete and verify public artifacts. |
| **FAILED** | Deployment encountered an error; Portal provides extra details in the errors field. | Read errors, preserve deployment ID, resolve root cause, and decide next step. |

Overall flow:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Bundle accepted
    PENDING --> VALIDATING: Validation starts
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation error
    VALIDATED --> PUBLISHING: Manual Publish or auto-publish
    PUBLISHING --> PUBLISHED: Distribution completed
    PUBLISHING --> FAILED: Publishing error
    FAILED --> [*]
    PUBLISHED --> [*]
~~~

Not every state appears in client logs at the same timing. A deployment can transition quickly, and a single query returns only the current state at the moment Portal processes the request.

**PUBLISHING is not PUBLISHED.** The former indicates Portal has begun releasing and is still distributing. Only the latter confirms the deployment was delivered to Maven Central successfully.

## 2. PUBLISHING: Portal is distributing the release

A deployment enters **PUBLISHING** after publishing is approved. This can happen in two ways:

- **USER_MANAGED:** an authorized person opens Central Publisher Portal and chooses Publish after the deployment reaches VALIDATED.
- **AUTOMATIC:** Portal automatically starts publishing after validation succeeds.

With the Publisher API, a USER_MANAGED deployment in the VALIDATED state can be published via a POST request to the deployment endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
Authorization: Bearer <encoded-user-token>
~~~

This request initiates the publish action. A successful HTTP response only confirms the request was accepted; the client still needs to query status to know whether Portal finished distributing.

While a deployment is PUBLISHING:

- Do not resend the same bundle merely because the state has not changed yet.
- Do not create a new version just to work around a brief distribution delay.
- Record the deployment ID, PUBLISHING start timestamp, and relevant logs.
- Continue checking status at bounded intervals.
- If the state lasts unusually long, check Central's status page and support info before taking other action.

PUBLISHING can take longer than validation because Portal is pushing files onto the repository system. Do not expect every release to complete in a fixed number of seconds; duration depends on file count/size and service status.

## 3. PUBLISHED: deployment has been released

**PUBLISHED** is the state where Portal confirms the deployment was uploaded successfully to Maven Central. This is the terminal completion state of the publication process on Portal.

Upon receiving PUBLISHED, the pipeline can:

1. Record the release record with GAV, deployment ID, timestamp, and publishing person/automation.
2. Save checksums and signature verification results of the published files.
3. Derive artifact URLs from PURLs or Maven Repository Layout.
4. Check POM/JAR via HTTP GET from the public repository.
5. Run a consumer smoke test from an independent environment.
6. Mark the release as Published if policy post-release checks all pass.

Example GAV:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

POM and JAR URLs per Maven Repository Layout:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
~~~

The URLs above are examples for an illustrative GAV. When verifying a real release, use the exact groupId, artifactId, and version from the deployment.

### PUBLISHED and searchability are two different things

The PUBLISHED state confirms Portal distributed the deployment to Maven Central. However, search results in the UI or Central Search index may update later than direct artifact downloadability. Therefore:

- Prefer checking direct POM/JAR URLs in the repository.
- Retry GET with backoff if files do not respond immediately after Portal reports PUBLISHED.
- Do not re-upload the same release just because search results have not appeared yet.
- If after a reasonable period the artifact is still not downloadable or URLs return wrong contents, save the deployment ID, URL, and timestamp, then contact Central Support.

An independent consumer can verify that Maven/Gradle resolves the exact GAV, transitive dependencies, and runtime API. PUBLISHED confirms publication at Portal; consumer testing confirms a specific consumption scenario works.

## 4. FAILED: deployment encountered an error

**FAILED** means Portal could not complete the deployment. The errors field in the status response provides additional context about the failure. Read the error details instead of merely recording a generic FAILED state.

Errors can arise at different stages:

| Stage | Example issue | Investigation direction |
| --- | --- | --- |
| Upload | Unreadable bundle, wrong archive format, or interrupted request. | Check archive file, size, content type, and upload response. |
| Validation | Missing POM, checksum/signature, wrong Maven layout structure, or metadata failing requirements. | Read Validation Results, fix bundle, and re-verify before submitting a new deployment. |
| Publishing | Portal encountered an error distributing after publish was approved. | Keep deployment ID, read errors, and check service status; consider contacting Central Support. |
| Authentication/authorization | Invalid token or account lacks namespace permissions. | Check user token, Verified namespace, and publisher permissions. |
| Artifact consistency | Files inside bundle have mismatched versions or POM references missing components. | Reconcile GAVs, file list, dependencies, and checksums. |

Do not guess the root cause solely from the HTTP status of the upload request. HTTP 201 may indicate Portal created the deployment, while FAILED appears later when validation or publishing processes the bundle. Similarly, a client network error does not necessarily mean Portal did not receive the bundle.

### Preserve evidence before cleaning up a deployment

If you need Sonatype support for a FAILED deployment, **do not drop the deployment before submitting the support request**. Publisher API documentation notes associated files can be helpful for the investigation.

Retain:

- Deployment ID and deployment name.
- GAVs/component PURLs if provided by the response.
- Final state and contents of the errors field.
- Upload, validation, or publish timestamps.
- Build logs, commit, plugin versions, and Maven/Gradle versions.
- Submitted bundle ZIP along with its checksum.
- Pre-upload verification results for POM, signatures, and checksums.

Do not include user tokens, Authorization headers, GPG private keys, or passphrases in support logs.

## 5. Querying status with the Publisher API

After a successful bundle upload, the API returns a deployment ID. Use that ID to query status via HTTP POST:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <encoded-user-token>
~~~

Bash example with token supplied from secret store:

~~~bash
set +x

curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID"
~~~

The CENTRAL_AUTH variable holds the Bearer value created per Portal guidelines from the token username/password pair; never print this value to logs. CENTRAL_DEPLOYMENT_ID is the ID returned at upload, not the GAV.

Illustrative response when deployment is complete:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "retry-client-1.6.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme.platform/retry-client@1.6.0"
  ]
}
~~~

When FAILED, the response contains an errors field with extra details. The exact structure depends on the error; preserve the raw response for investigation rather than extracting only a short message.

If the API returns authentication errors or HTTP errors, distinguish API call failures from deployment state. A failed status request does not automatically flip the deployment to FAILED; retry with limits or check the Portal UI.

## 6. Manual publish and dropping a deployment

For deployments with publishingType USER_MANAGED, Portal waits for a user to publish after the state reaches VALIDATED. This can be done via the Portal UI or Publisher API.

Publish via API:

~~~bash
set +x

curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$CENTRAL_DEPLOYMENT_ID"
~~~

The publish request transitions the deployment from VALIDATED to PUBLISHING. Afterward, query status until PUBLISHED or FAILED.

A deployment in VALIDATED or FAILED can be dropped via HTTP DELETE:

~~~bash
curl --silent --show-error --fail \
  --request DELETE \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$CENTRAL_DEPLOYMENT_ID"
~~~

Drop removes the deployment from the Portal workflow; it is not an action to fix already-published artifacts. Drop only deployments no longer intended for release or FAILED deployments after saving required evidence. If support is needed to investigate FAILED, keep the deployment and contact Central Support first.

Do not use DELETE on deployments that are PUBLISHING or already PUBLISHED. Do not confuse dropping an unpublished deployment with deleting a version published on Maven Central. Published releases follow Central's immutability policy.

## 7. Handling timeouts and avoiding duplicate deployments

The client can time out while Portal is still processing. For example, a Maven job stops waiting after 30 minutes while Portal is still PUBLISHING. A client timeout only states that the client has not received a result within the time limit; it does not prove the deployment FAILED or was never uploaded.

Handling procedure:

1. If the upload response returned a deployment ID, save that ID immediately.
2. When a job times out, call the status API using the existing deployment ID.
3. If state is PENDING, VALIDATING, or PUBLISHING, keep polling per policy.
4. If state is VALIDATED, check publishingType and perform manual approval if needed.
5. If state is PUBLISHED, finalize the release record and run consumer verification.
6. If state is FAILED, read errors and classify the root cause.
7. Upload a new bundle only after confirming the previous deployment can no longer complete and its root cause has been addressed.

Do not write retry logic that repeatedly resends uploads whenever the client fails to receive a response. An upload already accepted by Portal can create a deployment while the client disconnects before receiving the ID. When lacking an ID, inspect the Deployments page by name/time or contact support before retrying. Aggressive retries can create multiple duplicate deployments and increase the risk of triggering abuse detection.

### Example decision logic in CI

~~~text
if upload returns deploymentId:
    persist deploymentId
    poll status

    if state == PUBLISHED:
        mark publication complete
        verify public artifact
    else if state == FAILED:
        mark release failed
        preserve errors and deployment evidence
    else if state == VALIDATED and publishingType == USER_MANAGED:
        request approval
        publish deployment
        continue polling
    else:
        keep job pending or hand off to status monitor
else:
    inspect upload result and Portal deployments
    do not blindly submit the same bundle again
~~~

For asynchronous pipelines, you can separate the upload/validation job from the monitor/publish job. A mandatory requirement is storing the deployment ID in durable storage so downstream jobs continue the same deployment rather than creating a new one.

## 8. Using webhooks to receive status notifications

Central Publisher Portal can send webhooks when a deployment changes state. The webhook payload may include:

- deploymentId.
- deploymentName.
- timestamp.
- status.
- packageUrls.
- centralPaths.

Documented webhook statuses include VALIDATED, PUBLISHING, PUBLISHED, and FAILED. Webhooks help trigger the next step or notify CI/chatops systems.

However, webhooks have limitations to note:

- VALIDATED notifications are not sent when autoPublish is enabled in central-publishing-maven-plugin.
- PUBLISHED notifications may be sent multiple times or omitted under certain publishing conditions.
- The webhook receiving endpoint may be temporarily unavailable; the client must handle retries/idempotency on the receiving side.

Therefore, webhooks should serve as a signal to trigger work, not the sole source confirming final state. Use the Publisher API status endpoint to reconcile when needed; handle duplicate events by deployment ID and recorded state.

If a webhook reports PUBLISHING, keep waiting. If it reports FAILED, save the payload and query status to fetch detailed errors. If no webhook arrives, do not conclude the deployment failed; query status directly using the deployment ID.

## 9. Organizing the pipeline by state

A pipeline should represent Portal states explicitly rather than having only a generic “Deploy” step.

~~~mermaid
flowchart TD
    A[Build, test, sign, and create bundle] --> B[Upload bundle]
    B --> C{Has deployment ID?}
    C -- No --> D[Investigate upload response and Portal]
    C -- Yes --> E[Save deployment ID]
    E --> F[Poll status]
    F --> G{deploymentState}
    G -- PENDING / VALIDATING --> F
    G -- VALIDATED --> H{USER_MANAGED?}
    H -- Yes --> I[Approval and Publish]
    I --> F
    H -- No --> F
    G -- PUBLISHING --> F
    G -- PUBLISHED --> J[GET POM/JAR and consumer test]
    J --> K[Mark release complete]
    G -- FAILED --> L[Preserve errors and evidence]
    L --> M[Investigate, fix, and create new deployment when appropriate]
~~~

Stages can be named after actual milestones:

| CI Stage | Success condition |
| --- | --- |
| Build | Maven/Gradle build and tests pass. |
| Bundle upload | Portal accepts bundle and returns deployment ID. |
| Validation | deploymentState is VALIDATED or passed validation on the automatic path. |
| Publish | deploymentState is PUBLISHED. |
| Consumer verification | POM/JAR downloadable and consumer tests pass. |

If the pipeline ends after validation in manual mode, the overall status should be “Validated – awaiting approval”, not “Published”. If the job entered PUBLISHING yet timed out, record “Publication pending/unknown”; do not mark FAILED without an error from Portal.

## 10. Practice exercise: investigating three deployments

Team Acme has three deployments in Portal:

| Deployment | Current state | Facts |
| --- | --- | --- |
| A — retry-client 1.6.0 | PUBLISHING | Approved for publish; Maven job timed out after 30 minutes. |
| B — report-client 2.2.0 | PUBLISHED | Portal returned PUBLISHED yet Central Search does not show results yet. |
| C — metrics-agent 4.0.0 | FAILED | The errors field reports missing POM file in bundle. |

**Questions:**

1. Should A be re-uploaded immediately?
2. What has Portal confirmed for B, and how should verification proceed?
3. Should C be kept or dropped before investigating?
4. Can a single status “BUILD SUCCESS” be used for all three situations?
5. If deployment C needs fixing and resubmitting, how should it be done?

**Solution guide:**

1. No. Timeout does not prove the deployment failed. Use A's deployment ID to query status and keep monitoring PUBLISHING until PUBLISHED or FAILED.
2. PUBLISHED confirms Portal uploaded the deployment to Maven Central successfully. Check POM/JAR URLs directly and run consumer tests; the Search index may lag.
3. Keep deployment C during investigation, especially if submitting a support ticket. The Publisher API allows dropping FAILED, yet you should not drop before saving evidence and determining whether Sonatype support is needed.
4. No. A is still distributing, B is published yet needs post-verification, and C failed. CI must reflect each distinct state.
5. Fix the bundle creation process so the POM follows Maven Repository Layout, re-verify the archive, and create a new deployment. Keep the GAV/version per policy if never published previously; if any doubt exists about publication status, verify with Portal before resubmitting.

## 11. Evidence to store and history retention

Each release should store an auditable record:

| Field | Example |
| --- | --- |
| GAV | com.acme.platform:retry-client:1.6.0 |
| Deployment ID | UUID returned by Portal |
| Deployment name | retry-client-1.6.0 |
| Publishing type | USER_MANAGED or AUTOMATIC |
| Final state | PUBLISHED or FAILED |
| Timestamps | Upload, validation, publish, and last check |
| Artifact paths | POM, JAR, sources, Javadoc, and signatures |
| Checksums | SHA-256/SHA-512 of bundle and artifacts per policy |
| Build provenance | Commit, CI run, JDK, Maven/Gradle, and plugin versions |
| Validation/errors | Portal results and error details if any |
| Consumer test | Repository URL, toolchain, and resolve/test results |
| Responsible party | Authorized publisher/approver or service account |

Central Portal automatically purges old deployments on the Deployments tab after a period (FAQ docs note a policy purging deployments older than 90 days starting 2024-10-25). Therefore, do not use the Portal UI as the sole long-term audit repository. Store deployment IDs, logs, checksums, and release evidence in the organization's release management system.

## 12. State handling checklist

| State | Action required | Transition condition |
| --- | --- | --- |
| PUBLISHING | Poll using deployment ID, monitor service errors, and retain evidence. | PUBLISHED or FAILED. |
| PUBLISHED | Save release record, check artifact URLs, consumer tests. | Close release once post-verification passes. |
| FAILED | Read errors, save bundle/logs, classify failure, and decide support or fix. | New deployment after fix; drop old deployment only when no longer needed for investigation. |
| Client timeout | Re-query existing deployment; do not re-upload duplicates. | Proceed per Portal state. |
| Missing webhook | Call status API directly. | Record state verified from API. |
| Search has no results yet | Check repository URLs directly and wait for index update. | Consumer resolves successfully. |

A reliable release workflow clearly separates **PUBLISHING** as distributing, **PUBLISHED** as Portal having completed publication, and **FAILED** as a deployment encountering an error requiring investigation. Using the deployment ID to track, saving errors and evidence, treating timeouts as inconclusive states, and verifying artifacts directly from Maven Central ensures the pipeline reflects true outcomes and prevents duplicate release submissions.

## Official documentation

- [Sonatype – Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — defining deploymentState, querying status, publishing, and dropping deployments.
- [Sonatype – Central Publisher Portal Guide](https://central.sonatype.org/publish-ea/publish-ea-guide/) — validation, manual publishing, webhooks, and status notification caveats.
- [Sonatype – What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/) — deployment history cleanup policy and how to request audit support.
- [Sonatype – Support](https://central.sonatype.org/pages/support/) — publisher support when validation, publishing, or artifact distribution encounters issues.
