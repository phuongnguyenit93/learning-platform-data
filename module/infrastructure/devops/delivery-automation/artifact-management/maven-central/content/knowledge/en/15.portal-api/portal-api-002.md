# Role of the Publisher API in Tooling and Pipeline Integration

## 1. What problem does the Publisher API solve?

When a JVM library is prepared for release to Maven Central, the build tool must produce artifacts, POMs, sources/Javadoc, signatures, and checksums. Afterward, these files are packaged into a deployment bundle and sent to the **Central Publisher Portal** for validation and publishing.

The **Portal Publisher API** provides an HTTP interface for an automated tool or pipeline to perform deployment operations:

- Upload a deployment bundle.
- Receive a deployment ID to track that exact upload.
- Query validation and publishing status.
- Publish a validated deployment if user-managed mode is chosen.
- Drop an unpublished deployment when appropriate.
- Access a validated bundle to test consumers before publishing.

The API acts as a **bridge between the release tooling and the Central Publisher Portal**. It does not compile source code, does not generate POMs on its own, does not sign JARs, and does not replace the bundle content inspection workflow. Those responsibilities belong to the build tool and release preparation steps.

Sonatype notes that the Publisher API documentation is intended for those building clients that integrate with the Portal. If you only need to publish a Maven project's own components, the development team can prefer the Maven client/plugin provided by Sonatype. The API is suitable when you need to orchestrate the release flow yourself, integrate internal systems, or build a shared publishing tool.

### Learning objectives

After this lesson, learners can:

1. Explain the role of the Publisher API in library release architecture.
2. Distinguish the responsibilities of Maven/Gradle, Portal UI, and Publisher API.
3. Choose the appropriate endpoint to upload, check status, publish, or drop a deployment.
4. Structure an asynchronous pipeline based on deployment IDs and Portal states.
5. Use a validated deployment to test consumers before publishing.
6. Design retries, audit trails, secret management, and error handling in a safe integration.

## 2. Dividing responsibilities among build tool, API, and Portal

A release workflow has three main layers:

| Component | Responsibility | Examples |
| --- | --- | --- |
| **Build tool** | Compile, test, create JAR/POM/sources/Javadoc, sign, and prepare bundle | Maven, Gradle, JReleaser, or build scripts |
| **Publisher API** | Receive bundle, return deployment ID, provide status and deployment actions | HTTP client, curl, integration service |
| **Central Publisher Portal** | Authenticate publisher/namespace permissions, run validation, orchestrate publish, and display deployments | Portal UI and Sonatype backend services |

The API can only upload a bundle prepared according to requirements. If the bundle lacks a POM, signatures, checksums, or required artifacts, the Portal may accept the upload yet validation will still fail.

### API, Maven plugin, and Portal UI serve different roles

| Integration approach | When appropriate | Characteristics |
| --- | --- | --- |
| Maven Central Publishing Plugin | Maven projects wanting to publish from the build lifecycle | Plugin builds bundle, uploads, and can wait for status per config |
| Portal Publisher API | Teams building custom clients or deep CI/CD integrations | Actively orchestrates requests, deployment IDs, polling, and publish |
| Portal UI | Manual review, viewing validation results, publish/drop actions | Suitable for human checkpoints and incident handling |
| Bundle upload via UI | Build tool has no direct integration | Tool creates archive, publisher uploads manually |

You do not need to call the API directly if the Maven plugin already satisfies the project's workflow. Conversely, using only the Maven plugin can struggle to meet workflows requiring an internal release system to manage multiple build tools or integrate into a release gate.

## 3. Where the Publisher API fits in a pipeline

A typical release pipeline:

~~~mermaid
flowchart TD
    A["Git tag / release commit"] --> B["Maven or Gradle build"]
    B --> C["Unit tests and metadata checks"]
    C --> D["Build JAR, POM, sources/Javadoc"]
    D --> E["Sign artifacts and generate checksums"]
    E --> F["Package deployment bundle"]
    F --> G["Publisher API: upload"]
    G --> H["Receive deployment ID"]
    H --> I["Save release record"]
    I --> J["Publisher API: status"]
    J --> K{"Deployment state"}
    K -->|PENDING / VALIDATING| J
    K -->|FAILED| L["Save errors, halt and investigate"]
    K -->|VALIDATED| M["Test consumer and approve release"]
    M --> N["Publish via API or Portal UI"]
    N --> O["Monitor until PUBLISHED"]
    O --> P["Consumer smoke test on Maven Central"]
~~~

The Publisher API links these steps together via the deployment ID. CI does not need to keep a single terminal session running throughout the entire process; it can upload, save the ID, and hand off to a monitoring job or release approval step.

## 4. Authenticating requests with a Portal user token

Every Publisher API request must authenticate using a **Portal user token**. A token consists of a username and password generated from the user tokens page of the Central Publisher Portal.

The client concatenates both values as:

~~~text
username:password
~~~

and Base64-encodes the result. The recommended standard HTTP header is:

~~~http
Authorization: Bearer <BASE64(username:password)>
~~~

The API previously also accepted the non-standard `UserToken` scheme, but Sonatype recommends using `Bearer`; support for the old scheme may be removed in the future.

### Storing and passing tokens

- Store username/password in a secret manager or CI secrets.
- Construct the header at job runtime; never write real values into source code.
- Never print the token or Authorization header to logs.
- Never use your Portal login password in place of a Portal user token.
- Never confuse a Portal token with the PGP/GPG private key used to sign artifacts.
- Restrict which pipelines and users have permission to read the secret.

The example below assumes CI has provided the `CENTRAL_AUTH_HEADER` variable containing `Bearer ...`:

~~~bash
curl --silent --show-error --fail-with-body \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

This is an example calling the status API; `CENTRAL_AUTH_HEADER` and `DEPLOYMENT_ID` must be supplied by the pipeline. Avoid enabling `curl -v` in jobs with secrets because verbose logs can expose the authentication header.

## 5. Core endpoints

The Publisher API has a small set of endpoints for managing the deployment lifecycle.

| Action | HTTP method | Endpoint | Main result |
| --- | --- | --- | --- |
| Upload bundle | POST | `/api/v1/publisher/upload` | Returns deployment ID |
| Check status | POST | `/api/v1/publisher/status?id=<deploymentId>` | Returns deployment state, PURLs, and errors if any |
| Publish deployment | POST | `/api/v1/publisher/deployment/<deploymentId>` | Moves validated deployment to publishing |
| Drop deployment | DELETE | `/api/v1/publisher/deployment/<deploymentId>` | Deletes deployment in an allowed state |
| Download file from a specific validated deployment | Repository request | `/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>` | Returns artifact inside a specific deployment |
| Download file from any validated deployment | Repository request | `/api/v1/publisher/deployments/download/<relativePath>` | Returns artifact matching path from a validated deployment |

The upload/status/publish/drop APIs use the Portal user token. The two download URLs are used as repositories when Maven/Gradle resolves dependencies for testing; they do not replace public Maven Central.

## 6. Uploading a bundle and receiving a deployment ID

Upload endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

The request uses `multipart/form-data` with **a single part**:

- Part name: `bundle`.
- Part content type: `application/octet-stream`.
- Part has a specified filename.
- Contents are a deployment bundle following Maven Repository Layout.

Two optional query parameters:

| Parameter | Value | Meaning |
| --- | --- | --- |
| `name` | Human-readable name | Displays deployment name in the Portal |
| `publishingType` | `USER_MANAGED` or `AUTOMATIC` | Chooses waiting for human publish or auto-publishing after validation |

The default `publishingType` is `USER_MANAGED`.

### Upload example with curl

~~~bash
curl --silent --show-error --fail-with-body \
  --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.5.0&publishingType=USER_MANAGED"
~~~

The example uses deployment name `telemetry-core-1.5.0`. In a pipeline, you can construct the name from GAV and CI run for easy searching. Do not put tokens in URL query strings because URLs can be recorded in access logs or proxy logs.

### Upload response

When upload succeeds, the API returns HTTP `201 Created` and a text body containing the deployment ID:

~~~text
28570f16-da32-4c14-bd2e-c1acc0782365
~~~

This is an illustrative UUID. The returned body is **plain text**, not a JSON object. The client must read the body, trim extra newlines/whitespace, and validate that the ID has UUID format before saving.

Immediately upon receiving the ID, CI should store it in the release record. Do not wait until validation completes to record the ID, because the job may be interrupted while the Portal continues processing the deployment.

## 7. Querying deployment status

Status endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Example:

~~~bash
curl --silent --show-error --fail-with-body \
  --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

The JSON response may look like:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

Fields to inspect:

- `deploymentId`: identifier of the upload.
- `deploymentName`: human-readable name.
- `deploymentState`: current state.
- `purls`: Package URLs of components in the deployment.
- `errors`: error details if the deployment failed.

### States

| State | Meaning | What the pipeline should do |
| --- | --- | --- |
| `PENDING` | Uploaded and waiting for validation service | Wait, then query again |
| `VALIDATING` | Portal is validating | Wait; do not re-upload the same bundle merely because results are not ready |
| `VALIDATED` | Validation passed; awaiting manual publish if `USER_MANAGED` | Run consumer tests, request approval, or publish per policy |
| `PUBLISHING` | Publication to Maven Central has started | Continue monitoring |
| `PUBLISHED` | Published successfully | Record final state and run consumer smoke test |
| `FAILED` | Validation or publishing failed | Save `errors`, halt pipeline, and investigate |

`VALIDATED` does not mean the artifact is public. Only `PUBLISHED` confirms the Portal completed publication.

## 8. Publishing or dropping a deployment

### Publishing a deployment

For a deployment uploaded with `USER_MANAGED`, once state is `VALIDATED`, you can publish with:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Example:

~~~bash
curl --silent --show-error --fail-with-body \
  --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
~~~

The API typically returns HTTP `204 No Content` when accepting the action. A 204 response only confirms the publish request was accepted; continue calling status until `PUBLISHED` or `FAILED`.

Only publish after verifying the exact deployment ID, GAV/PURL, and validation results. If policy requires manual approval, this endpoint is a release action that must be guarded by an approval gate in CI.

### Dropping a deployment

A deployment in `VALIDATED` or `FAILED` state can be dropped with:

~~~text
DELETE https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Drop is useful when a deployment is not intended for release and history needs cleanup. This is a destructive delete operation; perform it only after verifying the exact ID and having proper authorization.

**If requesting Sonatype support for a `FAILED` deployment, do not drop that deployment.** The deployment's files may be needed for investigation. Keep the deployment, `errors`, ID, and logs for support.

## 9. Testing validated artifacts before publishing

A useful capability of the Publisher API is using a `VALIDATED` deployment as a temporary repository for testing. This allows CI to build a release candidate, upload and validate it, and then have a consumer project download the exact artifacts from the deployment before a publisher clicks Publish.

There are two URL forms:

~~~text
/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>
/api/v1/publisher/deployments/download/<relativePath>
~~~

- The first URL fetches files from **a specific deployment**.
- The second URL fetches files from **any validated deployment** containing the matching path.

### Gradle consumer example

~~~groovy
def deploymentId = providers.gradleProperty("centralDeploymentId").get()

repositories {
    maven {
        name = "centralDeploymentTest"
        url = uri(
            "https://central.sonatype.com/api/v1/publisher/deployment/" +
            deploymentId + "/download/"
        )
        credentials(HttpHeaderCredentials) {
            name = "Authorization"
            value = providers.gradleProperty("centralAuthHeader").get()
        }
        authentication {
            header(HttpHeaderAuthentication)
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example:telemetry-core:1.5.0")
}
~~~

In the example, `centralDeploymentId` is a Gradle property supplied by the pipeline; `centralAuthHeader` is a Gradle property containing `Bearer ...`. Configure both in user-level `gradle.properties` or pass them from CI; keep the authentication header in a secret store and never commit tokens or Base64 headers into the project.

The consumer test should check:

1. Exact GAV resolves from the deployment URL.
2. Compilation succeeds when importing public APIs.
3. Integration tests run with the published dependency graph.
4. Metadata and required classifiers are checked.

After consumer tests pass, the pipeline can move the deployment to approval/publish. This temporary repository is for pre-release testing; after publishing, production consumers should still use Maven Central.

## 10. Integration architectures for different pipeline types

### Simple Maven pipeline

If the project uses Maven and does not need a separate orchestration service, prefer `central-publishing-maven-plugin`. The plugin builds the bundle, uploads it, and can wait for `uploaded`, `validated`, or `published` per configuration. It also manages details such as checksums.

### Multi-tool pipeline

If an organization has Maven, Gradle, and other build tool projects, you can build a shared **publisher service**:

1. The build job creates a compliant bundle.
2. The publisher service receives the bundle and release metadata.
3. The service uploads via the Publisher API.
4. The service stores the deployment ID and state.
5. The release approval workflow triggers publish when appropriate.
6. The service updates the release record and reports results back to CI.

This architecture decouples Portal logic from individual build repositories. However, the publisher service must carefully manage credentials, authorization, bundle storage, and release history.

### Pipeline requiring manual approval

Choose `USER_MANAGED`. After validation, the pipeline pauses at an approval step. Authorized personnel inspect the deployment in the Portal or internal system, then trigger publish via Portal UI/API.

### Automated publishing pipeline

Choose `AUTOMATIC` only when the release has passed all required checks and the organization permits auto-publishing after validation. Even when automated, you must monitor until `PUBLISHED` and verify with a consumer.

## 11. Designing polling, retries, and timeout handling

Validation and publishing are asynchronous tasks. The upload request does not wait for the entire distribution process to finish; it returns a deployment ID for the client to track separately.

### Bounded polling

A client should:

- Save the deployment ID immediately after upload.
- Query status at reasonable intervals.
- Use bounded backoff instead of continuous polling.
- Set an overall job timeout per internal SLA.
- Stop polling when state is `PUBLISHED` or `FAILED`.
- On timeout, preserve the ID and hand off to a continuation monitoring job; do not assume the deployment failed by default.

The API documentation describes states and endpoints, but does not mandate a fixed polling schedule for all clients. Intervals must be chosen based on operational needs and Portal responsiveness.

### Caution when retrying uploads

Do not assume the upload endpoint has an idempotency key if the API docs do not state one. When a client times out after sending the bundle yet before receiving the response, the Portal may already have created a deployment even though the client failed to save the ID.

Safe sequence:

1. Record request context, deployment name, GAV, timestamp, and bundle checksum before uploading.
2. If HTTP 201 is received, save the ID immediately.
3. If a timeout or connection loss occurs without knowing whether the server received the request, check Deployments in the Portal and client logs.
4. Re-upload only after confirming the prior request did not create a deployment or a clear remediation decision has been made.
5. Never automatically retry POST upload indefinitely, as that can create multiple duplicate deployments.

### Error classification

| Situation | Handling |
| --- | --- |
| 401 Unauthorized | Check Portal token, Bearer header, and secret store |
| 403 Forbidden | Check account permissions and namespace |
| Upload request failed | Check format, size, multipart part, and connectivity |
| Status returns `PENDING`/`VALIDATING` | Wait and poll again |
| Status returns `FAILED` | Read `errors`, preserve bundle/checksum/logs, and investigate |
| Publish request returns error | Query status before deciding to call again |
| Client timeout | Use deployment ID if received; otherwise reconcile Portal before re-uploading |
| `PUBLISHED` yet consumer does not resolve | Check GAV, repository, artifact path, and sync time |

## 12. Security and traceability

The Publisher API can trigger public release actions. Therefore, controls are required:

- **Authentication:** store Portal user tokens in a secret manager; never log Bearer headers.
- **Authorization:** only approved release jobs may read secrets and call publish.
- **Approval gate:** protect the publish endpoint in `USER_MANAGED` workflows.
- **Artifact integrity:** PGP-sign and generate checksums before upload; the API does not replace these steps.
- **Audit:** record deployment ID, deployment name, GAV/PURL, Git tag/commit, CI run, bundle checksum, upload timestamp, and final state.
- **Retention:** store release records outside the Portal because deployment history in the UI may be cleaned up after 90 days.
- **Failure handling:** keep `FAILED` deployments when requesting Sonatype support; do not drop them and lose investigative data.

Minimal release record example:

~~~json
{
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "<deployment-uuid>",
  "publishingType": "USER_MANAGED",
  "gav": [
    "com.example:telemetry-core:1.5.0"
  ],
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-id>",
  "bundleSha256": "<bundle-checksum>",
  "lastObservedState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

Never store Portal username/password, tokens, PGP private keys, or passphrases in the record.

## 13. Limitations to understand before building your own client

The Publisher API is a deployment management API, not a full CI/CD system:

- The API does not replace build tools for compiling, testing, or generating artifacts.
- The API requires a valid bundle structured in Maven repository layout.
- The API does not replace PGP signing and POM metadata.
- `VALIDATED` does not automatically mean the release is public when using `USER_MANAGED`.
- The API does not provide an upload idempotency guarantee in the referenced documentation; clients must handle timeouts carefully.
- Deployment IDs and states must be persisted outside ephemeral runner logs.
- One deployment can contain multiple components, so all returned PURLs/GAVs must be recorded.
- Successful publishing does not replace consumer testing and verifying artifact resolution.

If the only need is publishing a Maven project, the Maven plugin usually reduces the integration code you must maintain. When using Gradle, `maven-publish` creates publication metadata; sending a bundle via the Portal requires an appropriate integration such as a community solution or a client calling the Publisher API. Sonatype does not provide an official Gradle publishing plugin for the Portal as of the time of this reference.

## 14. Self-check exercises

**Question 1.** Why can the Publisher API not generate a deployment bundle from Java source code on its own?

*Answer:* The API accepts an already-built and prepared bundle. Compiling, generating POM/JAR/sources/Javadoc, signing, and checksumming belong to the build tool or packaging tools.

**Question 2.** The upload endpoint returns HTTP 201 and a UUID. What has been confirmed?

*Answer:* The Portal received the bundle and created the deployment. It does not prove validation or publishing has completed.

**Question 3.** When should `USER_MANAGED` be used, and when should `AUTOMATIC` be used?

*Answer:* `USER_MANAGED` when human review and clicking Publish are required; `AUTOMATIC` when you want the Portal to auto-publish after validation succeeds per approved policy.

**Question 4.** Why must the client save the deployment ID before polling?

*Answer:* The status endpoint requires the deployment ID to query that exact upload; the ID also links logs, GAVs, and the release record.

**Question 5.** Status returns `VALIDATED`. Can consumers test the artifact before publishing?

*Answer:* Yes. Use the deployment-specific download URL or validated-deployments download URL as a temporary repository for Maven/Gradle.

**Question 6.** The client upload times out and receives no ID. Should it immediately resend POST upload?

*Answer:* No. First check the Portal and request context to determine whether the previous submission created a deployment; the API cannot be assumed to have an idempotency key.

**Question 7.** A deployment is `FAILED` and the team is opening a Sonatype support request. Should they call DELETE to clean it up?

*Answer:* No. Keep the deployment and related files to support investigation.

**Question 8.** Why does `PUBLISHED` still need a consumer smoke test?

*Answer:* `PUBLISHED` confirms the Portal published it; the consumer test confirms coordinates, metadata, dependencies, and APIs can be used by projects as expected.

## 15. Official References

- Sonatype Central — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Uploading a Deployment Bundle: https://central.sonatype.org/publish/publish-portal-upload/
- Sonatype Central — Generating a Portal Token for Publishing: https://central.sonatype.org/publish/generate-portal-token/
- Sonatype Central — What Happened to My Deployments?: https://central.sonatype.org/faq/what-happened-to-my-deployments/
- Sonatype Central — OSSRH Sunset and Migration: https://central.sonatype.org/publish/publish-maven/

**Key takeaway:** The Publisher API is the deployment orchestration layer for tools and pipelines. Build tools create the bundle; the API uploads and returns a deployment ID; the client tracks state, runs consumer tests, and publishes per policy. Save the ID alongside GAV, commit, and checksums, protect the Portal token, handle timeouts before retrying uploads, and only consider a release complete when state is `PUBLISHED` and consumer tests pass.
