# Uploading a Bundle and Saving the Deployment ID Returned by the Service

When automating Maven Central releases with the Portal Publisher API, the upload command does not return the GAV or the full release status. It returns a **deployment ID** for the client to continue tracking the newly created deployment. Therefore, the workflow must retain this ID immediately after upload and use it for checking status, publishing, or investigating errors.

A successful upload typically returns HTTP `201 Created`, a `text/plain` content header, and a body containing the deployment's UUID. This response is **not JSON**. The client then calls the status endpoint with the deployment ID to receive JSON containing `deploymentState`, deployment name, PURLs, and error information if any.

This lesson belongs to the **Portal and API** chapter of JVM library lifecycle management. The focus is on preparing a properly structured bundle, authenticating requests, sending multipart uploads, reading and saving the deployment ID, querying status, and designing error handling in CI/CD.

## 1. Learning objectives

After this lesson, learners can:

1. Explain what a bundle is and why it must follow Maven Repository Layout.
2. Prepare an archive containing one or more components along with POMs, artifacts, signatures, and checksums.
3. Generate a Portal user token and send a properly formatted Bearer header.
4. Send a multipart request to the upload endpoint with a part named `bundle`.
5. Read the HTTP status and response body to obtain the deployment ID.
6. Persist the deployment ID as release metadata and link it to GAV, Git tag, commit, and bundle.
7. Call the status endpoint with the deployment ID and interpret deployment states.
8. Handle timeouts, error responses, duplicate uploads, and mid-run CI cancellations.

## 2. What is a bundle?

The Central Publisher Portal accepts an archive containing components and accompanying files to publish to Maven Central. The archive can be `.zip` or `.tar.gz`; inside, it must follow **Maven Repository Layout**.

With coordinates:

```text
groupId:    com.acme.platform
artifactId: telemetry-core
version:    1.4.0
```

The path inside the bundle starts from `groupId` with dots replaced by forward slashes:

```text
com/
  acme/
    platform/
      telemetry-core/
        1.4.0/
          telemetry-core-1.4.0.pom
          telemetry-core-1.4.0.pom.asc
          telemetry-core-1.4.0.pom.md5
          telemetry-core-1.4.0.pom.sha1
          telemetry-core-1.4.0.jar
          telemetry-core-1.4.0.jar.asc
          telemetry-core-1.4.0.jar.md5
          telemetry-core-1.4.0.jar.sha1
          telemetry-core-1.4.0-sources.jar
          telemetry-core-1.4.0-sources.jar.asc
          telemetry-core-1.4.0-sources.jar.md5
          telemetry-core-1.4.0-sources.jar.sha1
          telemetry-core-1.4.0-javadoc.jar
          telemetry-core-1.4.0-javadoc.jar.asc
          telemetry-core-1.4.0-javadoc.jar.md5
          telemetry-core-1.4.0-javadoc.jar.sha1
```

The example above is a typical JAR library. An actual bundle must contain the exact files required for each component's packaging and publishing requirements. The POM, main JAR, sources/Javadoc, signatures, and checksums must have matching names and reside together in the coordinate's version directory.

### 2.1. One bundle can contain multiple components

An archive can contain multiple GAVs, for example:

```text
com/acme/platform/telemetry-core/1.4.0/...
com/acme/platform/telemetry-json/1.4.0/...
com/acme/platform/telemetry-bom/1.4.0/...
```

Each component has its own directory by GAV. Do not create one ZIP per POM/JAR file and upload individual files separately; the API accepts **one archive per publishing request**, and that archive can bundle multiple components.

The Portal supports common archive formats such as ZIP and TAR.GZ. Current upload documentation limits the archive to a maximum of **1 GB**. If an upload fails or does not create a deployment, check the size and confirm the archive extracts cleanly before investigating tokens or the API. [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)

### 2.2. Inspecting the archive before uploading

Linux:

```bash
unzip -t central-bundle.zip
unzip -l central-bundle.zip
```

If using TAR.GZ:

```bash
tar -tzf central-bundle.tar.gz
```

PowerShell:

```powershell
tar -tf .\central-bundle.zip
```

Inspect the file list to ensure:

- The archive root starts with `groupId` directories such as `com/acme/platform/...`.
- There is no extra wrapper folder like `central-bundle/com/acme/platform/...` if that breaks repository layout.
- Filenames match `artifactId`, `version`, and classifiers.
- Every deployed file has required signatures/checksums.
- No temporary files, logs, internal sources, or out-of-scope artifacts are present.
- Total size does not exceed the upload limit.

An extractable archive is not guaranteed to be valid for publishing. The Portal still checks coordinates, metadata, signatures, checksums, and other requirements after upload.

## 3. Authenticating with the Portal Publisher API

The API requires a **Portal user token**. Tokens are generated from the Account page of the Central Publisher Portal via Generate User Token. The Portal displays a publishing username and password; this is not a normal login password.

To call the API, concatenate username and password in the form:

```text
username:password
```

Then Base64-encode this string and send it in the header:

```http
Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>
```

Illustrative example from Sonatype documentation:

```bash
printf '%s' 'example_username:example_password' | base64
```

The Base64 result goes into the Bearer header. The API still supports the legacy `UserToken` header, yet Sonatype recommends standard `Bearer` because `UserToken` support may be removed in a future API version. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

### 3.1. Protecting tokens in CI/CD

- Generate the user token from the exact account authorized to publish the target namespace.
- Store username/password in a secret manager or CI secret variables.
- Never commit tokens into POMs, source code, workflows, or bundle files.
- Never enable shell tracing or print the Authorization header to logs.
- Never use a regular Portal login token in place of a user token.
- Maintain expiration, rotation, and revocation schedules when team members or pipelines change.

A deployment ID is not a credential. It is an identifier referencing a deployment; it should still be saved with the release record for traceability, yet never confused with an authentication token.

## 4. Uploading a bundle via HTTP multipart

Upload endpoint:

```text
POST https://central.sonatype.com/api/v1/publisher/upload
```

The request requires:

- Method: `POST`.
- Content type: `multipart/form-data`.
- A single part named `bundle`.
- Part media type `application/octet-stream` and a specified filename.
- An Authorization header using a valid Bearer token.

Two optional query parameters exist:

| Parameter | Meaning |
| --- | --- |
| `name` | Human-readable name to identify the deployment in the Portal |
| `publishingType` | Choose `USER_MANAGED` or `AUTOMATIC` |

`USER_MANAGED` is the default: the deployment is uploaded and validated, after which the user explicitly publishes in the Portal UI. `AUTOMATIC` lets the Portal auto-publish if validation passes.

Manual-management upload example:

```bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.4.0&publishingType=USER_MANAGED"
```

`curl --form` automatically generates the boundary needed for multipart. Do not manually set a `Content-Type: multipart/form-data` header, because without the proper boundary the server may fail to parse the payload. Do not send the bundle as JSON or a raw body.

Auto-publish example:

```bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.4.0&publishingType=AUTOMATIC"
```

Regardless of the chosen publishing type, the Portal still runs validation. The difference is what happens after validation succeeds. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

## 5. The upload response contains the deployment ID

When upload succeeds, the API returns HTTP **201 Created**. Example response:

```http
HTTP/2 201
Content-Type: text/plain;charset=UTF-8
Content-Length: 36

28570f16-da32-4c14-bd2e-c1acc0782365
```

The UUID string in the body is the `deploymentId`. This is critical data for the client to interact further with the deployment.

**Do not parse the upload body as JSON.** The body is just a plain ID string with no surrounding `deploymentId` object. Running `jq -r .deploymentId` on this response will fail to parse.

### 5.1. Distinguishing HTTP status from deployment state

| Value | Which layer? | Meaning |
| --- | --- | --- |
| HTTP `201` | HTTP response | Upload request created the deployment |
| `PENDING` | Deployment state | Deployment is awaiting the validation service |
| `VALIDATING` | Deployment state | Portal is running validation |
| `VALIDATED` | Deployment state | Validation passed; awaiting user publish if USER_MANAGED |
| `PUBLISHING` | Deployment state | Pushing artifacts to Maven Central |
| `PUBLISHED` | Deployment state | Publicly released successfully |
| `FAILED` | Deployment state | Deployment failed; status response may contain `errors` |

HTTP 201 only confirms deployment creation. It does not prove validation passed or the artifact is public. To know progress, you must save the ID and call the status endpoint.

### 5.2. Deployment name aids identification; ID is used for operations

`name` is a human-readable name, such as `telemetry-core-1.4.0-release`. Names can be used to search deployments in the Portal UI, yet do not replace the deployment ID when calling status, publish, or drop APIs.

Do not construct IDs yourself by joining GAV, Git SHA, or timestamp. The ID is returned by the service; the client must preserve that exact UUID string.

## 6. Saving the deployment ID immediately after upload

Upon receiving HTTP 201, save the body UUID into a variable and a durable release record. Do not wait until validation finishes to record the ID, because CI may be canceled or time out while the Portal is processing.

Illustrative shell example:

```bash
set +x

HTTP_STATUS=$(curl --silent --show-error \
  --output upload-response.txt \
  --write-out '%{http_code}' \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.4.0&publishingType=USER_MANAGED")

if [ "$HTTP_STATUS" != "201" ]; then
  echo "Upload did not return HTTP 201. Inspect upload-response.txt and Portal."
  exit 1
fi

DEPLOYMENT_ID=$(tr -d '\r\n' < upload-response.txt)
printf '%s\n' "$DEPLOYMENT_ID" > deployment-id.txt
```

In the example, `CENTRAL_AUTH` is the Bearer value built from the Portal user token and loaded from a secret store. `upload-response.txt` holds the server body; `deployment-id.txt` saves the UUID normalized with line breaks stripped. Real scripts should additionally validate UUID format before use.

When running in CI, you can export the ID as a job output or artifact metadata so subsequent jobs can query status. Do not place tokens into outputs or artifact records.

### 6.1. Which fields should be saved?

Release record example:

```json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "telemetry-core-1.4.0",
  "publishingType": "USER_MANAGED",
  "gav": [
    "com.acme.platform:telemetry-core:1.4.0"
  ],
  "gitTag": "v1.4.0",
  "commitSha": "0123456789abcdef",
  "bundleSha256": "<sha256-of-central-bundle.zip>",
  "uploadedAt": "2026-11-30T10:00:00Z"
}
```

Values in the example are illustrative only. Record at minimum:

- Deployment ID and deployment name.
- GAV of each component in the bundle.
- Git tag and commit SHA that produced the release.
- Publishing type.
- Checksum of the uploaded bundle.
- Upload timestamp, HTTP status, and latest status result.

The deployment ID links CI logs to the deployment on the Portal and the final artifact. If a bundle contains multiple GAVs, save all GAVs instead of saving only one representative coordinate.

## 7. Querying status with the deployment ID

After upload, call:

```text
POST https://central.sonatype.com/api/v1/publisher/status?id=<DEPLOYMENT_ID>
```

Example:

```bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  "https://central.sonatype.com/api/v1/publisher/status?id=28570f16-da32-4c14-bd2e-c1acc0782365"
```

This is a `POST` request even though its purpose is reading status. The `id` parameter sits in the query string and holds the UUID taken from the upload body.

The JSON response may take the form:

```json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "central-bundle.zip",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme.platform/telemetry-core@1.4.0"
  ]
}
```

Key fields:

| Field | Meaning |
| --- | --- |
| `deploymentId` | ID of the deployment being queried |
| `deploymentName` | Display name of the deployment |
| `deploymentState` | Current state |
| `purls` | Package URLs of recognized components |
| `errors` | Additional error details when the deployment is FAILED |

`purls` is useful when a bundle contains multiple components: the client can check which packages the Portal recognized instead of relying solely on the ZIP name. If `deploymentState` is `FAILED`, read `errors` to see what issue validation or publishing encountered. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

## 8. Tracking deployment states

The API returns the following `deploymentState` values:

| State | Meaning | Action |
| --- | --- | --- |
| `PENDING` | Uploaded and awaiting validation service | Wait and query again |
| `VALIDATING` | Checking the bundle | Wait for validation results |
| `VALIDATED` | Validation passed; if USER_MANAGED, awaits publish | Review and publish via Portal/API |
| `PUBLISHING` | Distributing artifacts to Maven Central | Wait for completion |
| `PUBLISHED` | Publicly released successfully | Save result and test consumer |
| `FAILED` | Validation or publish failed | Read errors, save evidence, and investigate |

```mermaid
stateDiagram-v2
    [*] --> PENDING: Upload HTTP 201
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation failed
    VALIDATED --> PUBLISHING: Publish
    PUBLISHING --> PUBLISHED: Sync completed
    PUBLISHING --> FAILED: Publish failed
    FAILED --> [*]: Investigate
    PUBLISHED --> [*]
```

With `USER_MANAGED`, `VALIDATED` is a stopping point awaiting the user. With `AUTOMATIC`, the Portal starts publishing automatically when validation passes, so the deployment may quickly transition to `PUBLISHING`.

Do not treat `VALIDATED` as already public. Only `PUBLISHED` indicates the Portal has finished distributing to Maven Central. Afterward, you should still download the artifact by GAV and test in a consumer project.

## 9. Publishing or dropping a deployment by ID

If uploaded with `USER_MANAGED` and the deployment has reached `VALIDATED`, you can publish via endpoint:

```text
POST /api/v1/publisher/deployment/<deploymentId>
```

Example:

```bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  "https://central.sonatype.com/api/v1/publisher/deployment/28570f16-da32-4c14-bd2e-c1acc0782365"
```

The API returns HTTP `204 No Content` when the publish request is accepted. Afterward, poll status until `PUBLISHED` or `FAILED`.

A deployment in `VALIDATED` or `FAILED` state can be dropped via:

```bash
curl --request DELETE \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  "https://central.sonatype.com/api/v1/publisher/deployment/28570f16-da32-4c14-bd2e-c1acc0782365"
```

Do not drop a FAILED deployment if you need Sonatype support to investigate, as the deployment's files may help the support process. Do not use drop on an already published deployment. [Sonatype — Publish or Drop a Deployment](https://central.sonatype.org/publish/publish-portal-api/)

## 10. Handling timeouts and upload errors

### 10.1. Upload returns an HTTP error

If the API does not return HTTP 201:

1. Preserve the HTTP status and response body.
2. Check the user token, namespace permissions, and publish rights.
3. Confirm the archive is under 1 GB and extractable.
4. Verify the part name is `bundle`, along with media type and filename.
5. Check the Maven Repository Layout structure.
6. Read error messages before fixing or re-uploading.

An error response does not always mean a token error. The error may lie in the archive, multipart request, namespace permissions, or service. Use the status/body and secret-scrubbed logs to pinpoint the exact failure layer.

### 10.2. Client times out after sending the entire bundle

This is a tricky situation: the client sent the data yet disconnected before receiving the body containing the deployment ID. You cannot rely solely on the timeout to conclude the server did not create a deployment.

Safe procedure:

1. Record the request timestamp, deployment name, GAV, and bundle checksum.
2. Open Deployments in the Central Publisher Portal to check whether a deployment was just created.
3. Cross-check name, timestamp, and release contents; if found, record the displayed/queried deployment ID.
4. Until you determine whether the prior request created a deployment, do not blindly retry uploading.
5. If still indeterminate, provide request time, deployment name, checksum, and secret-filtered HTTP/client logs to Central Support.

Publisher API docs describe the upload endpoint and operations by deployment ID; they do not publish an idempotency key allowing a client to resend a request with a guarantee against creating a second deployment. Therefore, handle timeouts by **determining the outcome of the prior submission before retrying**.

### 10.3. Failing to receive the ID due to pipeline cancellation

If the upload response was received yet the job was canceled before writing the ID, the link between build and deployment can be lost. To avoid this:

- Write the response body immediately upon HTTP 201.
- Save the deployment ID as a CI output or artifact metadata.
- Separate the upload step from the polling step so the polling job can resume from the saved ID.
- Do not hold the ID only in an in-memory variable of a long-running process.
- Save deployment name, GAV, tag, and checksum as well to locate the deployment again if needed.

### 10.4. Status API returns FAILED

Read the `errors` field, record the deployment ID, and do not delete the deployment if support is needed. Fix the bundle in the workspace, create a new archive, upload as a new deployment, and save the new ID. Do not reuse the old ID to represent the fixed bundle.

## 11. Designing a CI/CD flow that can resume after upload

A pipeline should be divided into recoverable steps:

```mermaid
flowchart TD
    A["Build and test"] --> B["Create bundle in Maven layout"]
    B --> C["Verify ZIP, signatures, checksums"]
    C --> D["POST multipart upload"]
    D --> E["Receive HTTP 201"]
    E --> F["Save deploymentId + release record"]
    F --> G["POST status?id=deploymentId"]
    G --> H{"deploymentState"}
    H -->|"PENDING / VALIDATING"| I["Wait, bounded polling"]
    I --> G
    H -->|"VALIDATED"| J{"USER_MANAGED?"}
    J -->|"Yes"| K["Await approver / Publish"]
    J -->|"No"| L["Track automatic publish"]
    K --> G
    L --> G
    H -->|"PUBLISHING"| G
    H -->|"PUBLISHED"| M["Save result, consumer smoke test"]
    H -->|"FAILED"| N["Save errors, investigate, new deployment"]
```

In a pipeline, there should be two phases:

- **Upload job:** build, verify bundle, upload, save deployment ID and release metadata.
- **Monitor/release job:** use the saved ID to poll status, await approval if USER_MANAGED, or wait for PUBLISHED if AUTOMATIC.

This allows the monitoring job to rerun without having to upload the bundle again. If a pipeline is restarted, check the old release record before calling the upload endpoint.

## 12. Pre-upload and post-upload checklist

**Before upload:**

- [ ] Namespace is Verified and account has publish permission.
- [ ] Portal user token is valid and stored in a secret manager.
- [ ] Bundle is a valid ZIP/TAR.GZ, less than or equal to 1 GB.
- [ ] Archive root follows Maven Repository Layout with no wrong wrapper folder.
- [ ] Each component has required POM, artifacts, and accompanying files.
- [ ] Signatures and checksums match each exact file.
- [ ] Selected an identifiable deployment name and appropriate `publishingType`.

**Immediately after upload:**

- [ ] HTTP response is `201 Created`.
- [ ] `text/plain` body read as UUID, not JSON-parsed.
- [ ] Deployment ID durably saved before polling.
- [ ] Release record contains GAV, Git tag, commit SHA, bundle checksum, and deployment ID.
- [ ] Tokens and Authorization headers do not appear in logs.

**During tracking:**

- [ ] Status request uses `POST /api/v1/publisher/status?id=<deploymentId>`.
- [ ] Polling is bounded, not sending continuous requests.
- [ ] `VALIDATED` is distinguished from `PUBLISHED`.
- [ ] On `FAILED`, save `errors` and deployment ID for investigation.
- [ ] On upload timeout, determine whether prior request created a deployment before retrying.
- [ ] After `PUBLISHED`, test downloading artifacts by GAV in an independent consumer.

## 13. Hands-on exercise: uploading and saving the deployment ID

**Context:** Team Acme is preparing to release:

```text
com.acme.platform:telemetry-core:1.4.0
com.acme.platform:telemetry-json:1.4.0
com.acme.platform:telemetry-bom:1.4.0
```

All three components are packaged into a single `central-bundle.zip` file following Maven Repository Layout. The Portal user token has been stored in a secret manager.

**Requirements:**

1. Verify the archive extracts cleanly and has the right layout.
2. Send POST upload with part `bundle` and query `name`.
3. Select `USER_MANAGED` for the first attempt.
4. Confirm HTTP 201 and save the UUID body to a release metadata file.
5. Use the UUID to call POST status.
6. Record the returned deployment state and PURLs.
7. When state is VALIDATED, identify who has Publish permission and record the deployment ID in the release log.
8. After Publish, continue querying until PUBLISHED.
9. Create a clean consumer project to verify all three GAVs resolve.
10. Simulate a client timeout after upload and write out how to locate the deployment before retrying.

**Sample release record:**

```json
{
  "deploymentId": "<UUID-returned-by-upload>",
  "deploymentName": "acme-platform-1.4.0",
  "publishingType": "USER_MANAGED",
  "components": [
    "com.acme.platform:telemetry-core:1.4.0",
    "com.acme.platform:telemetry-json:1.4.0",
    "com.acme.platform:telemetry-bom:1.4.0"
  ],
  "gitTag": "v1.4.0",
  "commitSha": "<commit-sha>",
  "bundleSha256": "<bundle-sha256>",
  "deploymentState": "VALIDATED"
}
```

### Assessment questions

1. Why does HTTP 201 not mean the deployment is PUBLISHED?
2. Is the upload response a JSON object containing a `deploymentId` field?
3. Why does the status endpoint use POST and query parameter `id`?
4. If the upload body had a UUID yet the job died before saving it, where should you check to find the deployment again?
5. If a bundle contains three GAVs, are three uploads needed?
6. If an upload times out after sending the entire file, why should you not retry immediately?
7. When status returns FAILED, which field helps investigate the error?
8. Why should the deployment ID be saved together with the Git tag and bundle checksum?

**Suggested answers:**

| Question | Answer |
| --- | --- |
| 1 | HTTP 201 only indicates the deployment was created; validation and publish are subsequent steps. |
| 2 | No. The API returns a UUID as `text/plain` in the body. |
| 3 | This is the Publisher API protocol published by Sonatype; the ID is passed via query parameter to read the status of a specific deployment. |
| 4 | Check Deployments on the Portal by name/time, cross-check GAV and upload logs; contact Central Support if needed. |
| 5 | No. A single archive can contain multiple components following Maven Repository Layout. |
| 6 | The first request may have created a deployment even though the client lost the response; retrying can create a second deployment. |
| 7 | The `errors` field in the status response. |
| 8 | To link the deployment to the corresponding source, bundle contents, and release for auditing/investigation. |

## 14. Official References

- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): Bearer authentication, multipart upload, deployment ID body, status, publish, and drop.
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven Repository Layout, archive formats, size limits, and multi-component bundles.
- [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/): creating user tokens used for API authentication.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, sources/Javadoc, checksums, and signatures required in the bundle.
- [Apache Maven — Maven Repository Layout](https://maven.apache.org/repositories/layout.html): rules for mapping GAVs to artifact paths in a repository.

The UUIDs, GAVs, deployment names, and tokens in this lesson are illustrative placeholders. In real operations, use the Portal user token of an authorized account, preserve the exact deployment ID returned by the API, and consult Sonatype documentation before changing requests or retrying.
