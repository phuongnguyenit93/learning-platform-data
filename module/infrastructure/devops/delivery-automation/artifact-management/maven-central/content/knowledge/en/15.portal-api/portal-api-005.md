# Distinguishing USER_MANAGED from AUTOMATIC When Submitting a Deployment

The Central Publisher Portal receives a deployment bundle, validates its structure and metadata, and then publishes components to Maven Central if the bundle is valid. When submitting a bundle via the Portal Publisher API, the publisher can choose one of two modes:

- **USER_MANAGED**: The Portal validates the deployment and then waits for the publisher to explicitly confirm publish.
- **AUTOMATIC**: The Portal validates the deployment and then automatically proceeds to publish if validation succeeds.

Both modes run validation. The difference lies in the **control point before publication**: USER_MANAGED retains an approval step after validation; AUTOMATIC removes the manual confirmation wait once the bundle has been accepted for upload. This choice directly affects CI/CD design, approval permissions, and handling failed releases.

## 1. Two modes controlling the same validation workflow

The `publishingType` parameter of the upload endpoint accepts two uppercase values:

| Mode | Behavior after upload | Who decides to publish? | Default value |
| --- | --- | --- | --- |
| `USER_MANAGED` | Bundle is validated; once `VALIDATED`, the deployment waits for a separate publish step | Authorized publisher, via Portal UI or publish API command | **Yes** |
| `AUTOMATIC` | Bundle is validated; if requirements pass, the Portal automatically moves the deployment to publish | Portal's automated rule after validation; does not wait for Publish button | No |

Neither mode skips validation. `AUTOMATIC` does **not** mean uploading publishes immediately, nor does it mean the Portal accepts invalid bundles. It only continues automatically once validation has succeeded.

### USER_MANAGED: keeping an approval gate after validation

With `USER_MANAGED`, the process typically follows this sequence:

1. CI builds the bundle and submits it to the Portal.
2. The Portal accepts the deployment and runs validation.
3. If valid, the state transitions to `VALIDATED`.
4. The deployment waits for the publisher to inspect and confirm.
5. The publisher clicks **Publish** in the Portal UI or calls the publish API endpoint.
6. The Portal transitions to `PUBLISHING`, then `PUBLISHED`.

This approach is useful when the organization wants to review validation results, check GAVs, cross-check release notes, confirm the exact commit/tag, and approve the change before publishing. It is also suitable while initially setting up the pipeline or when releases require an accountable person's final confirmation.

### AUTOMATIC: continuing to publish immediately after validation succeeds

With `AUTOMATIC`, the sequence is:

1. CI builds the bundle from a verified and approved commit/tag.
2. CI submits the bundle with `publishingType=AUTOMATIC`.
3. The Portal accepts it and runs validation as usual.
4. If validation succeeds, the Portal automatically starts publishing.
5. The deployment transitions to `PUBLISHING`, then `PUBLISHED`.

If validation fails, the deployment stays `FAILED` and is not published. You must review errors, fix the bundle or configuration, and submit a new deployment. `AUTOMATIC` fits pipelines that already have pre-upload gates, such as protected release tags, mandatory tests, environment approvals, and artifact checks.

## 2. When to choose which mode

| Scenario | Appropriate choice | Reason |
| --- | --- | --- |
| Setting up the Portal Publisher API for the first time | `USER_MANAGED` | Gives time to inspect validation results and check the bundle before publishing |
| Release needs human approval after CI build finishes | `USER_MANAGED` | Retains a final confirmation step in the Portal or via API |
| Critical library or API changes needing release manager review | `USER_MANAGED` | Allows reviewing coordinates, versions, contents, and release plan |
| Release pipeline already protected by tags, tests, and pre-upload approvals | `AUTOMATIC` | No extra Publish action needed after validation |
| Periodic releases from a stable CI setup | `AUTOMATIC` | Reduces manual steps and shortens wait time |
| Uncertain whether the bundle has the right version or contents | `USER_MANAGED` | Can stop after validation to investigate before publishing |

A useful operational rule:

- If **post-validation approval** is needed, choose `USER_MANAGED`.
- If **pre-upload approval** is already done and you want the Portal to proceed after validation, choose `AUTOMATIC`.

Do not choose `AUTOMATIC` just to make the pipeline faster when release controls are not yet in place. Once a component is published on Maven Central, that version's contents cannot be edited or deleted; errors must be fixed with a new version.

## 3. Upload endpoint and the publishingType parameter

Endpoint receiving bundles:

```http
POST https://central.sonatype.com/api/v1/publisher/upload
```

The request uses `multipart/form-data` with a single part named `bundle`, containing the bundle archive (e.g., ZIP) and a specified filename. Two optional query parameters:

| Parameter | Meaning |
| --- | --- |
| `name` | Human-readable name to identify the deployment in the Portal |
| `publishingType` | `USER_MANAGED` or `AUTOMATIC` |

If `publishingType` is omitted, the API uses `USER_MANAGED`. In production pipelines, pass the mode explicitly to avoid relying on defaults and to help reviewers read release intent directly in the workflow.

`name` should include coordinates or a release tag, such as `com.example:payment-client:2.4.0`. This name helps locate the deployment in the Portal; it does not replace the GAV declared in the POM.

## 4. Authenticating with a Portal User Token

The Publisher API uses a user token created from a Central Portal account. A token consists of a username and password issued by the Portal. The API requires concatenating both values with `:` and Base64-encoding the string; the result is sent in the standard header:

```http
Authorization: Bearer <BASE64(username:password)>
```

The API documentation also mentions the `UserToken` scheme, yet recommends standard `Bearer`; new integrations should not be built around that non-standard scheme.

Example generating the bearer value in Bash from CI secrets:

```bash
CENTRAL_TOKEN="$(printf '%s:%s' \
  "$CENTRAL_TOKEN_USERNAME" \
  "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"
```

`CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD` must be supplied from the CI secret manager. Never write real tokens into source code, logs, artifacts, build caches, or committed config files. Only an account with permission to publish the corresponding namespace can submit valid deployments.

## 5. Submitting a deployment in USER_MANAGED mode

Example submitting `central-bundle.zip` while keeping a post-validation approval step:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=com.example:payment-client:2.4.0&publishingType=USER_MANAGED"
```

When upload succeeds, the API returns HTTP `201 Created` and a body containing the **deployment ID** (UUID), for example:

```text
28570f16-32da-4c14-bd2e-c1acc0782365
```

This is the deployment's ID in the Portal, not a version number or GAV. Save this ID in a CI job output or release record to query status in subsequent steps. Do not print tokens to logs; the deployment ID is not a credential yet remains useful for release traceability.

After validation succeeds, an authorized person can publish via the Portal UI. To control it via API, use the endpoint:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

The publish API endpoint only applies when the deployment is in `VALIDATED` state. A successful response is typically HTTP `204 No Content`; afterward, continue polling status until `PUBLISHED`.

Note: if the goal is genuine human approval, do not call the publish command immediately inside the same upload job without an approval gate. You can have CI upload and wait, and then have a release manager confirm in the Portal or trigger a separate publish job after an approval step.

## 6. Submitting a deployment in AUTOMATIC mode

The request is identical to USER_MANAGED mode, differing only in the `publishingType` value:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=com.example:payment-client:2.4.0&publishingType=AUTOMATIC"
```

When the API returns the deployment ID, save the ID and query status. Do not treat HTTP `201` as proof of publication. HTTP `201` only indicates the upload request created the deployment successfully; validation and publishing are still ongoing.

Once validation passes, the Portal proceeds on its own. There is no need to call `POST /api/v1/publisher/deployment/{deploymentId}` for a deployment using `AUTOMATIC`. That endpoint is for publishing a `USER_MANAGED` deployment waiting at `VALIDATED`.

If CI needs to wait until the artifact is on Central, continue polling until `PUBLISHED` instead of ending the job right after upload. If it only waits for `VALIDATED`, the job may succeed while the component is not yet published.

## 7. Tracking deploymentState

After receiving the deployment ID, query the status endpoint:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

The response is JSON with fields such as `deploymentId`, `deploymentName`, `deploymentState`, `purls`, and `errors` when errors occur. Key states:

| State | Meaning | Next action |
| --- | --- | --- |
| `PENDING` | Bundle uploaded and awaiting validation service processing | Keep waiting and checking status |
| `VALIDATING` | Portal is running validation | Wait for results; do not publish yet |
| `VALIDATED` | Validation succeeded; deployment awaits human publish | With USER_MANAGED, inspect and approve |
| `PUBLISHING` | Portal is pushing artifacts to Maven Central | Continue monitoring |
| `PUBLISHED` | Artifact published successfully | Verify GAV/files from repository |
| `FAILED` | Deployment encountered errors; response may include `errors` field | Read errors, fix bundle/build, and create new deployment |

With `USER_MANAGED`, `VALIDATED` is the approval checkpoint. With `AUTOMATIC`, after validation succeeds the Portal automatically transitions to publishing; during polling, the state may already have advanced to `PUBLISHING` before the client observes an intermediate state.

An abbreviated response might look like this:

```json
{
  "deploymentId": "28570f16-32da-4c14-bd2e-c1acc0782365",
  "deploymentName": "com.example:payment-client:2.4.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/payment-client@2.4.0"
  ]
}
```

`purls` are the Package URLs recognized by the Portal from the components. Cross-check the GAV in `purls` against the intended release to catch a wrong `groupId`/`artifactId`/`version` before manual publishing.

## 8. Designing CI/CD for each mode

### USER_MANAGED pipeline

A pipeline with a post-validation approval gate can be structured as follows:

```mermaid
flowchart TD
  A["Protected release tag"] --> B["Build + test + metadata checks"]
  B --> C["Package checksums and signatures"]
  C --> D["Upload publishingType=USER_MANAGED"]
  D --> E["Save deploymentId"]
  E --> F["Poll status"]
  F --> G{"deploymentState"}
  G -->|"PENDING / VALIDATING"| F
  G -->|"FAILED"| H["Read errors, fix, and create new deployment"]
  G -->|"VALIDATED"| I["Release manager checks GAV and validation"]
  I --> J{"Approved?"}
  J -->|"No"| K["Drop deployment if not needed for Support investigation"]
  J -->|"Yes"| L["Publish in Portal or call publish API"]
  L --> M["Poll until PUBLISHED"]
  M --> N["Verify artifact on Maven Central"]
```

The approval step may include:

- Cross-checking `groupId:artifactId:version` against the release tag.
- Confirming the right branch/commit and changelog.
- Checking POM, dependencies, sources/Javadoc, checksums, and signatures.
- Reviewing validation results and warning reasons (if any).
- Confirming the release manager accountable for the upcoming version.

### AUTOMATIC pipeline

With `AUTOMATIC`, approval must occur **before the upload step**, or reside in CI protection conditions:

```mermaid
flowchart TD
  A["Protected release tag"] --> B["Build + test + metadata checks"]
  B --> C["Approval environment / release gate"]
  C --> D["Package checksums and signatures"]
  D --> E["Upload publishingType=AUTOMATIC"]
  E --> F["Save deploymentId"]
  F --> G["Poll status"]
  G --> H{"deploymentState"}
  H -->|"PENDING / VALIDATING"| G
  H -->|"FAILED"| I["Read errors, fix, and create new deployment"]
  H -->|"PUBLISHING"| G
  H -->|"PUBLISHED"| J["Verify artifact on Maven Central"]
```

Pre-upload conditions should be protected by branch/tag policies, required checks, workflow execution permissions, production environments with approvals, and secrets granted only to release jobs. Once the bundle is sent with `AUTOMATIC`, the Portal will auto-publish if validation passes; therefore, do not place a manual approval step after upload expecting it to block publication.

## 9. Comparing the direct API with the Maven Publishing Plugin

The Portal Publisher API is suitable when a team wants to build a client or integrate a custom upload workflow. Sonatype documentation notes that if the goal is simply to publish a project's components to Maven Central, publishers may prefer the Maven client/plugin.

With `central-publishing-maven-plugin`, the `autoPublish` option maps to a similar operational choice:

| Maven plugin | Roughly corresponding behavior |
| --- | --- |
| `autoPublish=false` (default) | `USER_MANAGED` |
| `autoPublish=true` | `AUTOMATIC` |

Example:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>false</autoPublish>
    <waitUntil>validated</waitUntil>
  </configuration>
</plugin>
```

With the configuration above, `mvn deploy` uploads the bundle, waits for validation, and leaves the publisher to complete publishing. If `autoPublish` is changed to `true`, the plugin tells the Portal to publish automatically after validation. To make the Maven build wait until publication completes, configure `waitUntil=published`; this option requires automatic publishing.

Do not confuse `waitUntil` with `publishingType`: `waitUntil=validated` only tells the client which state to wait for before exiting; it does not turn the deployment into USER_MANAGED if `autoPublish=true`. Likewise, `waitUntil=uploaded` only confirms the bundle was uploaded, not that validation succeeded.

## 10. Handling FAILED, dropping deployments, and retries

When a deployment is `FAILED`, read the `errors` field in the status response and validation details on the Portal. Errors may stem from:

- Missing POM metadata, source/Javadoc JARs, checksums, or signatures.
- Incorrect Maven Repository Layout or filename/classifier.
- GAV outside a namespace the publisher has permission to release.
- Version already published previously or duplicate artifacts.
- POM/metadata not meeting Central requirements.

Fix the build source, create a new bundle, and submit a new deployment. Do not manually edit sidecars while skipping regeneration/signing on the final payload.

### Dropping a deployment

The API allows `DELETE /api/v1/publisher/deployment/{deploymentId}` when a deployment is in `VALIDATED` or `FAILED`. This operation deletes the deployment from Portal history, typically used when the bundle is no longer intended for release.

```bash
curl --fail-with-body --request DELETE \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

Do not drop a `FAILED` deployment if Central Support is needed to investigate; bundle data may be useful for support. Never use DELETE to handle an already `PUBLISHED` component.

### Retrying after a timeout

If the client loses connection after uploading, it is not certain that the Portal rejected the request. Before resending:

1. Check responses/logs to see whether a deployment ID was already received.
2. Open Deployments in the Portal or use the list deployments API to look up the newly created deployment by name and timestamp.
3. If found, use that deployment ID to query status.
4. Resend only after confirming the prior request did not create a deployment.

Publisher API documentation does not describe an idempotency key for uploads. Therefore, do not assume resending the same bundle will automatically deduplicate. Save `deploymentId` immediately after HTTP 201 and link it to the release run to prevent duplicate uploads from blind retries.

## 11. Testing a VALIDATED bundle before publishing

The Portal provides endpoints to download files from a validated deployment. This lets teams configure Maven or Gradle to use the staging bundle as a repository to run consumer smoke tests before publishing.

Two endpoints are documented:

- `/api/v1/publisher/deployment/{deploymentId}/download/{relativePath}`: fetches files from a specific deployment.
- `/api/v1/publisher/deployments/download/{relativePath}`: fetches files from a validated deployment containing the matching path.

This workflow is useful with `USER_MANAGED`: CI uploads and validates, consumer tests download dependencies from the staging deployment, and then the release manager decides to publish. With `AUTOMATIC`, if you want to test consumers before publication, run tests against the local bundle or staging before the upload step; once uploaded as AUTOMATIC and validation passes, the Portal may publish immediately.

## 12. Common mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Upload succeeded yet artifact not seen on Central | HTTP 201 only returns a deployment ID, does not mean published | Poll deployment status until `PUBLISHED` |
| `VALIDATED` yet component is not public | Deployment uses `USER_MANAGED` and is awaiting publish | Approve in Portal or call publish endpoint |
| `AUTOMATIC` still reports `FAILED` | Bundle did not pass validation | Read `errors`, fix bundle, and create a new deployment |
| Used `AUTOMATIC` yet expected post-upload human approval | Chose the wrong control point | Use USER_MANAGED or place approval gate before upload |
| `USER_MANAGED` got published immediately | CI called publish API right after validation or someone else clicked Publish | Check workflow, Portal permissions, and deployment audit/history |
| Polling status never reaches `PUBLISHED` | Deployment is `VALIDATING`/`PUBLISHING`, or Portal error | Poll with reasonable intervals, check Portal and `errors` |
| Publish API command rejected | Deployment not in `VALIDATED`, wrong ID, or account lacks permission | Check status, deployment ID, and publisher permissions |
| CI reports upload succeeded then job exits too early | Job only waited for `uploaded` or did not poll status | Wait for `validated` or `published` depending on mode |
| Upload retry created multiple deployments | Blind retry after timeout without checking history | Search existing deployments by name/time before re-uploading |
| Bundle published under wrong version | Failed to cross-check GAV against tag/commit before upload | Add POM and release tag checks in the CI gate |
| Wanting to replace JAR after `PUBLISHED` | Misunderstanding that Central allows editing releases | Publish a new version; published artifacts are immutable |

## 13. Case-study exercises with answers

**Scenario A.** An upload request omits `publishingType`. Portal validation succeeds and the deployment is `VALIDATED`. Which mode is the system using?

**Answer:** `USER_MANAGED`, because that is the default value of the Publisher API. The deployment waits for the publisher to confirm publishing in the Portal or via the publish API.

**Scenario B.** CI uploads with `publishingType=AUTOMATIC` and receives HTTP 201 with a deployment ID. Can the release manager consider the version available on Maven Central yet?

**Answer:** No. HTTP 201 only confirms the bundle was accepted and a deployment was created. You must track `deploymentState` until `PUBLISHED` to confirm publishing completed.

**Scenario C.** A `USER_MANAGED` deployment reaches `VALIDATED`. CI immediately calls `POST /api/v1/publisher/deployment/{id}` without an approval gate. Does manual approval still have meaning?

**Answer:** No. `USER_MANAGED` creates a separate publish checkpoint, yet if CI automatically calls the publish endpoint without approval, the pipeline bypasses the control goal. Place the publish job behind an approval gate or let the release manager act in the Portal.

**Scenario D.** A bundle submitted as `AUTOMATIC` becomes `FAILED` due to a missing Javadoc JAR. Will the Portal automatically retry publishing once the team adds the file to the workspace?

**Answer:** No. A submitted deployment is a specific bundle; workspace changes do not alter an uploaded bundle. You must rebuild, package a complete bundle, upload a new deployment, and track the new state.

**Scenario E.** A job loses connection right after sending an upload request and therefore receives no deployment ID. Should it rerun the upload immediately?

**Answer:** Not yet. First check Deployments in the Portal or the list deployments API to see if the prior request created a deployment. If found, continue tracking that deployment ID; avoid creating duplicate deployments from blind retries.

**Scenario F.** A team wants to test a Maven consumer with a validated but unpublished bundle. Which mode is more convenient?

**Answer:** `USER_MANAGED`. Once the deployment reaches `VALIDATED`, the team can use the staging deployment artifact download endpoint to run smoke tests. Publish only after consumer tests and the approval step complete.

## 14. Official References

- [Sonatype — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): authentication, bundle upload, `publishingType`, deployment ID, states, publish/drop, and testing endpoints.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): `autoPublish`, `waitUntil`, defaults, and automatic publishing flow.
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): bundle structure and Maven Repository Layout.
- [Central Publisher API OpenAPI](https://central.sonatype.com/api-doc): endpoint list and request/response models.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): policy against editing/deleting artifacts after publishing.

When choosing `USER_MANAGED`, keep the publication decision in a separate step after validation. When choosing `AUTOMATIC`, place all release controls before upload and track the deployment to `PUBLISHED`. Both require a valid bundle, protected credentials, and a saved deployment ID record for traceability.
