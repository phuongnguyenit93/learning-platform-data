# Monitoring Status and Reading Validation Error Details

After uploading a deployment bundle, the Central Publisher Portal accepts the request and puts the bundle through the validation workflow. A successful upload only confirms the Portal received the bundle and created a deployment; it does not prove the artifact passed validation or was published to Maven Central.

To track a release, you must save the deployment ID, call the status endpoint with that exact ID, read the `deploymentState` field, and inspect `errors` when the state is FAILED. If you need to know exactly which rule failed, open the corresponding deployment on the Central Publisher Portal and read the Validation Results section. The API provides status and error context; the Portal UI displays the failed checks so the publisher can fix the bundle.

This lesson belongs to the **Portal and API** chapter in the workflow for publishing JVM libraries to Maven Central. Learners will practice tracking status from upload to publish, distinguishing HTTP errors from validation errors, reading JSON responses, handling errors by artifact type, and integrating status notifications into CI/CD.

After this lesson, you will be able to:

- Save and use the deployment ID to track the right release.
- Call POST status and read the states PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED, and FAILED.
- Distinguish accepted upload, passed validation, and completed publish.
- Read the `errors` field without assuming a fixed JSON structure.
- Cross-reference API errors with Validation Results on the Portal and locate affected files/components.
- Fix bundle errors, create a new deployment, and preserve data needed for investigation.
- Design polling or webhooks to monitor releases in CI/CD.

## 1. Lifecycle of a deployment

The Central Publisher Portal processes deployments in stages. After an upload is accepted, the API returns a deployment ID. This ID is the reference key for subsequent status requests.

| State | Meaning | What to do |
| --- | --- | --- |
| PENDING | Bundle uploaded and waiting for validation service processing | Wait and query status again |
| VALIDATING | Portal is checking the bundle | Continue monitoring, do not publish yet |
| VALIDATED | Bundle passed validation and awaits manual publish if using USER_MANAGED | Review results and execute publish per release workflow |
| PUBLISHING | Deployment has been requested to publish and is being pushed to Maven Central | Wait for final state |
| PUBLISHED | Deployment has been successfully uploaded to Maven Central | Save result and run consumer checks |
| FAILED | Deployment encountered errors; API provides extra context in the `errors` field | Read errors, identify stage, and fix root cause |

Common lifecycle diagram:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Upload accepted
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation error
    VALIDATED --> PUBLISHING: Manual publish
    VALIDATED --> [*]: Not published yet
    PUBLISHING --> PUBLISHED: Sync succeeded
    PUBLISHING --> FAILED: Publish error
    PUBLISHED --> [*]
    FAILED --> [*]: Keep for investigation or drop when appropriate
~~~

With `publishingType=AUTOMATIC`, the Portal automatically transitions to publish after validation succeeds. With `USER_MANAGED`, the deployment stops at VALIDATED until the publisher explicitly publishes. Therefore, a pipeline should not treat VALIDATED as the completed release state if the goal is publishing the artifact.

The Publisher API documentation lists the six `deploymentState` values above. When FAILED, the status response includes an `errors` field to provide error context. [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/).

## 2. Saving the deployment ID immediately after upload

The upload endpoint returns HTTP 201 Created and the response body contains the deployment ID. Save the actual returned value; do not invent UUIDs, reuse IDs from old releases, or rely solely on the deployment name since names may not be unique.

Example upload response:

~~~http
HTTP/2 201
Content-Type: text/plain;charset=UTF-8

28570f16-da32-4c14-bd2e-c1acc0782365
~~~

This example illustrates the ID format. In the pipeline, record at minimum:

| Release record field | Purpose |
| --- | --- |
| deploymentId | Query status, look up in Portal, and aid investigation |
| deploymentName | Identify the release in the Deployments list |
| publishingType | Know whether the deployment auto-publishes or awaits a user |
| commit or tag | Identify the source revision that produced the bundle |
| GAV/PURL | Cross-check components included in the deployment |
| upload timestamp | Correlate API events with CI/CD logs |
| final deploymentState | Record the release outcome |

Do not store the Authorization header or Base64 token in the release record. The deployment ID is not an authentication secret, yet must be kept in release logs for lookup and audit.

## 3. Querying status via the Publisher API

The status endpoint uses HTTP POST and query parameter `id`:

~~~http
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <base64(username:password)>
~~~

cURL example:

~~~bash
curl --silent --show-error --fail-with-body \
  --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

The header must use the Portal user token per the published Bearer protocol. Do not put the token in query strings or print the header to logs. If the request succeeds, the API returns JSON describing the deployment.

Example PUBLISHED status response:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "codec-release-1.4.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme.codec/codec-core@1.4.0"
  ]
}
~~~

Common fields:

- `deploymentId`: ID of the deployment.
- `deploymentName`: human-readable name assigned at upload.
- `deploymentState`: current state.
- `purls`: list of Package URLs of components in the deployment.
- `errors`: additional context when the deployment encounters errors.

PURLs help cross-reference components without inferring solely from filenames. For example, the PURL above corresponds to `groupId` `com.acme.codec`, `artifactId` `codec-core`, and `version` `1.4.0`.

## 4. Reading the errors field properly

The Publisher API documentation confirms that a FAILED response includes an `errors` field containing additional context. However, the public API guide does not specify a detailed, fixed schema for all contents of this field. Therefore, the client should preserve the exact `errors` value returned by the API and avoid assuming it is always a string, an object, or an array with identical keys.

You can use `jq` to print just the error field:

~~~bash
printf '%s' "$STATUS_JSON" | jq '.errors // empty'
~~~

Or save the entire status response for reference:

~~~bash
printf '%s' "$STATUS_JSON" | jq . > deployment-status.json
~~~

Example response excerpt of interest:

~~~json
{
  "deploymentId": "deployment-id-from-upload",
  "deploymentName": "codec-release-1.4.0",
  "deploymentState": "FAILED",
  "purls": [
    "pkg:maven/com.acme.codec/codec-core@1.4.0"
  ],
  "errors": "<additional content returned by Portal>"
}
~~~

The `errors` value in the example is an explanatory placeholder, not a sample error message or schema from Sonatype. When implementing a client:

1. Read `deploymentState` first.
2. If FAILED, extract `errors` and preserve the raw JSON.
3. Check `purls` to identify affected components.
4. Open the deployment with the same ID on the Portal and read Validation Results.
5. Record the errors, component, file, and fix in the release report.
6. Only create a new bundle/deployment after fixing the root cause.

Do not save only a summary line saying FAILED. The `errors` field and Validation Results usually hold the clues to locate the exact violated rule or file.

## 5. Reading Validation Results on the Central Publisher Portal

Once the bundle is uploaded, the Portal begins validation. Open the Deployments page, locate the deployment by deployment ID or deployment name, and read the **Validation Results** section on the deployment card. The right column of the deployment card shows the failed validations.

Procedure for reading results:

1. Confirm the deployment ID on the Portal matches the ID in CI logs.
2. Check whether the current state is FAILED or VALIDATED.
3. Open Validation Results and record every failed validation.
4. Match the component/GAV or filename named in the results against the bundle's file list.
5. Determine whether the error stems from the POM, artifact, checksums, signatures, coordinates, or archive structure.
6. Fix the build in the source project, create a new bundle, and submit a new deployment.
7. Track the new ID until its final state.

Validation Results is where specific violated rules are explained. The API's FAILED state is only a general signal; it does not replace reading each validation result on the Portal.

Sonatype describes this workflow in [Central Publisher Portal Guide — Component Validation](https://central.sonatype.org/publish/publish-portal-guide/): after an upload is accepted, the Portal checks Maven Central requirements; if errors exist, the Deployment card displays the failed validations. After fixing the local build, the publisher resubmits the updated bundle in a new deployment.

## 6. Common validation error categories

Maven Central requirements cover POM metadata, sources/Javadoc, checksums, and signatures. When reading Validation Results, group errors by component to identify remediation steps.

| Error category | Signs to check | Remediation |
| --- | --- | --- |
| POM metadata | Missing POM or missing GAV, name, description, URL, license, developer, or SCM | Fix the exact component's POM, regenerate, and inspect the POM in the bundle |
| Sources/Javadoc | Main artifact lacks corresponding sources or Javadoc files | Generate sources JAR and Javadoc JAR for each applicable artifact |
| Checksum | Missing checksum or mismatch with file | Generate valid checksums for each deployed file |
| GPG/PGP signature | Missing `.asc` file or invalid signature | Re-sign each file with the right key and verify signature files |
| Coordinates/namespace | `groupId` outside verified namespace, invalid GAV, or version unsuitable for release type | Verify namespace, coordinates, and version rules |
| Maven layout/bundle | Files at wrong GAV path or improperly structured archive | Rebuild the bundle in Maven Repository Layout |
| Already published component | Resubmitting a GAV already on Central with different contents | Create a new version; do not attempt to overwrite a published component |

### POM metadata

Each component requires a POM with accurate coordinates and project-descriptive metadata. Fields commonly checked:

- `groupId`, `artifactId`, and `version`.
- `name`, `description`, and `url`.
- `licenses`.
- `developers`.
- `scm`.

If the bundle has multiple components, do not check only the root POM. Open each GAV's POM to ensure metadata matches that component. A module can build cleanly yet still be rejected by validation because the published POM lacks required fields.

### Sources and Javadoc

For projects with packaging other than `pom`, each main JAR needs corresponding sources and Javadoc JARs. Example:

~~~text
codec-core-1.4.0.jar
codec-core-1.4.0-sources.jar
codec-core-1.4.0-javadoc.jar
~~~

If there are multiple artifacts/classifiers, check each main artifact and its corresponding documentation files. A BOM with `pom` packaging has no main JAR like a normal library.

### Checksums

According to current Sonatype requirements, each deployed file needs valid checksums:

- `.md5` and `.sha1` are required.
- `.sha256` and `.sha512` are supported but optional.

Example:

~~~text
codec-core-1.4.0.jar
codec-core-1.4.0.jar.md5
codec-core-1.4.0.jar.sha1
~~~

Checksums must be computed from the exact contents of the file to be uploaded. If the file changes after computing checksums, regenerate the checksums.

### GPG/PGP signatures

Each deployed file needs a corresponding GPG/PGP signature in an `.asc` file. Example:

~~~text
codec-core-1.4.0.pom
codec-core-1.4.0.pom.asc
codec-core-1.4.0.jar
codec-core-1.4.0.jar.asc
~~~

`.asc` files do not need checksums; checksum files also do not need `.asc` files. When validation reports missing or invalid signatures, verify the published public key, the private key used for signing, and the actual files in the bundle. Do not modify files after signing without re-signing.

### Coordinates and namespace

`groupId` must reside within a namespace verified and authorized for the account/organization. Verify the spelling of `groupId`, `artifactId`, and `version` in each POM, then compare against the Maven Repository Layout directories. For standard releases, do not use the `-SNAPSHOT` suffix; Central has a separate workflow for snapshots.

### Maven Repository Layout

Inside the archive, component paths are built from `groupId`, `artifactId`, and `version`. Dots in `groupId` become directory slashes. Example:

~~~text
com/acme/codec/codec-core/1.4.0/
    codec-core-1.4.0.pom
    codec-core-1.4.0.jar
    codec-core-1.4.0.jar.asc
~~~

Inspect the archive by listing its contents before uploading:

~~~bash
unzip -l central-bundle.zip
~~~

If the archive includes an extra outer workspace folder, the Portal may fail to locate component paths at the expected position. Ensure the `groupId` path sits at the root of the archive.

Detailed requirements are described in [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/).

## 7. Distinguishing HTTP errors from validation errors

A status request can fail at the HTTP layer before the Portal returns deployment status. Distinguish these two error types:

| Error type | Signs | Remediation |
| --- | --- | --- |
| HTTP/API error | Request returns an HTTP error code with no valid status response | Check token, permissions, endpoint, deployment ID, and response body |
| Validation failure | Status request succeeds; JSON has `deploymentState=FAILED` and `errors` | Read `errors` and Validation Results, fix bundle |
| Publish failure | Deployment passed validation yet transitioned to FAILED during publishing | Check `errors`, Portal status, and contact support if needed |
| Pending/processing | PENDING, VALIDATING, or PUBLISHING | Continue monitoring within the configured time limit |

For example, 401 Unauthorized is an API request authentication issue. It is not a validation failure of the POM or JAR. Similarly, 404 on status may indicate a wrong deployment ID or a deployment that is no longer accessible; do not respond by editing the POM.

If the API returns an HTTP error, preserve the status code and response body with sensitive data scrubbed. If the API returns FAILED JSON status, keep the deployment ID, `purls`, and `errors` for investigation.

## 8. Bounded polling in CI/CD

A pipeline can periodically call the status endpoint until the deployment reaches a final state. Polling frequency should not be excessive; configure intervals, a maximum attempt limit, and an overall timeout. If time expires while the deployment is still processing, report an incomplete state so operators can continue monitoring.

The Bash example below illustrates polling up to 60 times, 10 seconds apart:

~~~bash
set -euo pipefail

for attempt in $(seq 1 60); do
  status_json="$(curl --silent --show-error --fail-with-body \
    --request POST \
    --header "Authorization: $CENTRAL_AUTH_HEADER" \
    "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID")"

  state="$(printf '%s' "$status_json" | jq -r '.deploymentState // empty')"
  printf 'Attempt %s: deployment state is %s\n' "$attempt" "$state"

  case "$state" in
    PENDING|VALIDATING|PUBLISHING)
      sleep 10
      ;;
    VALIDATED)
      printf 'Deployment passed validation and awaits manual publish.\n'
      printf '%s' "$status_json" | jq .
      exit 0
      ;;
    PUBLISHED)
      printf 'Deployment is published.\n'
      exit 0
      ;;
    FAILED)
      printf 'Deployment failed. API error details:\n' >&2
      printf '%s' "$status_json" | jq '.errors // empty' >&2
      exit 1
      ;;
    *)
      printf 'Unexpected or missing deployment state: %s\n' "$state" >&2
      exit 1
      ;;
  esac
done

printf 'Timed out while waiting for deployment %s\n' "$DEPLOYMENT_ID" >&2
exit 1
~~~

The script distinguishes VALIDATED and PUBLISHED. With USER_MANAGED, VALIDATED means validation passed yet the deployment awaits publishing. The pipeline can finish the validation step here to hand off to an approval gate; it must not report the release as public. With AUTOMATIC, the pipeline typically continues waiting for PUBLISHED.

In the FAILED branch, the script only prints the `errors` field from the status response. In real CI, you should also archive the inspected status JSON for auditing; ensure Authorization headers or environment secrets are not saved alongside artifact logs.

## 9. Using webhooks to receive status notifications

Central Publisher Portal supports configuring webhooks to send notifications when a deployment changes state. Webhooks help CI/CD or operations systems receive events without relying solely on polling.

In the Portal, open account management and select **View Webhooks**, enter the event receiver URL and authentication details if your organization's webhook endpoint requires them. The Portal sends an HTTP POST to the configured URL with a JSON body.

Documented webhook fields:

| Field | Meaning |
| --- | --- |
| `deploymentId` | Deployment UUID |
| `deploymentName` | Deployment name |
| `timestamp` | Event emission time, in Unix timestamp milliseconds |
| `status` | Deployment state |
| `packageUrls` | List of component PURLs |
| `centralPaths` | Artifact URLs on Maven Central `repo1` |

Example payload:

~~~json
{
  "deploymentId": "abcdefgh-1234-abcd-1234-abcdefghijkl",
  "deploymentName": "codec-release-1.4.0",
  "timestamp": 1710000000000,
  "status": "VALIDATED",
  "packageUrls": [
    "pkg:maven/com.acme.codec/codec-core@1.4.0"
  ],
  "centralPaths": [
    "https://repo1.maven.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0.pom"
  ]
}
~~~

Webhook statuses typically include VALIDATED, PUBLISHING, PUBLISHED, and FAILED. They do not emit all intermediate PENDING and VALIDATING states like the status API endpoint does.

### Limitations to know

Sonatype notes several webhook limitations:

- When `central-publishing-maven-plugin` enables `autoPublish`, the VALIDATED webhook is not sent.
- PUBLISHED notifications may be sent in duplicate or omitted depending on publish conditions.

Therefore, webhooks are well-suited for waking workflows or notifying teams, yet you should cross-check the status API when confirming the final result. Webhook receivers should also handle duplicate events safely: record `deploymentId` and `status`, and do not execute release actions multiple times simply because the same notification arrived twice.

Documentation: [Central Publisher Portal Guide — Adding a Webhook and Webhook Request Details](https://central.sonatype.org/publish/publish-portal-guide/).

## 10. Preserving investigative data and handling FAILED deployments

When a deployment is FAILED, do not rush to drop it immediately. Publisher API documentation recommends keeping FAILED deployments if Sonatype support may be needed because related files can aid investigation.

Before creating a new deployment, save:

- `deploymentId` and `deploymentName`.
- JSON status response, especially the `errors` field.
- Screenshots or text of Validation Results.
- List of affected PURLs/components.
- List of files and checksums in the bundle.
- Commit/tag that built the bundle.
- Relevant build logs with tokens and secrets scrubbed.

Then fix the source/build configuration, create a new bundle, and upload as a new deployment. Do not edit an already uploaded archive and expect the Portal to re-run validation automatically. Each new upload creates a new deployment ID, so track the new ID from the start.

If a deployment becomes FAILED due to a publishing error after validation passed, do not assume the POM or signatures are the cause. Read the state, `errors`, and Portal messages to identify the failing stage. When an error is unexplainable or needs support, keep the deployment and related data and submit a request through official support channels.

Deployments on the Deployments tab are cleaned up after 90 days. Therefore, the release system should persist deployment IDs, states, and investigative data in the organization's release record system instead of relying on Portal history indefinitely.

## 11. Hands-on lab: tracking a deployment and analyzing validation

This exercise uses a test deployment and a separately provisioned Portal user token. Never put real tokens into files, chats, or logs.

### Part A — Tracking status

1. Upload a test bundle with `publishingType=USER_MANAGED`.
2. Save the deployment ID from the HTTP 201 response.
3. Call `POST /api/v1/publisher/status?id=<deploymentId>`.
4. Record `deploymentState` and `purls` at each check.
5. Continue polling until VALIDATED or FAILED.
6. Explain why VALIDATED does not mean PUBLISHED.

### Part B — Reading validation errors

1. Use a test bundle missing a documentation artifact or required metadata in an authorized environment.
2. Wait for Portal validation and query status.
3. On FAILED, save the JSON response and extract the `errors` field.
4. Open the exact deployment ID in the Portal and read Validation Results.
5. Cross-reference component/PURL, filename, and failed validation.
6. Check POM, sources/Javadoc, checksums, signatures, and Maven Repository Layout.
7. Fix the build, create a new bundle, and upload a new deployment.
8. Confirm the new deployment reaches VALIDATED; publish only when the release is approved.

### Part C — CI/CD integration

1. Create an upload job and save the deployment ID as a job output.
2. Create a status polling job using that same ID.
3. On FAILED, archive status JSON and display secret-filtered `errors`.
4. On VALIDATED, transition to an approval gate if using USER_MANAGED.
5. On PUBLISHED, record release success state and run a consumer smoke test.
6. Try receiving a webhook, then query the API to cross-check state.

### Self-check questions

1. What does HTTP 201 from upload prove and what does it not prove?
2. What is the difference between VALIDATED and PUBLISHED?
3. Why should clients not assume `errors` is always an array or an object?
4. What information does Validation Results on the Portal add compared to `deploymentState`?
5. How should sources/Javadoc, checksums, and signatures be verified?
6. If the API returns 401, should you edit the POM to fix it? Why or why not?
7. Why should the deployment ID be stored in the release record?
8. When might a webhook skip VALIDATED or send duplicate PUBLISHED events?
9. Why should a FAILED deployment be kept when requesting support?
10. When fixing a bundle, why must a new deployment be created?

## 12. Checklist for tracking status and validation

- [ ] Deployment ID saved immediately after HTTP 201.
- [ ] Every status request uses the exact deployment ID.
- [ ] Status endpoint called via POST with user token Bearer header.
- [ ] Client recognizes all six deployment states.
- [ ] VALIDATED is distinguished from PUBLISHED.
- [ ] FAILED leads to reading `errors` and opening Validation Results on the Portal.
- [ ] Client preserves raw `errors` value without assuming undocumented schemas.
- [ ] PURLs used to identify affected components/GAVs.
- [ ] POM metadata checked on every component.
- [ ] Sources/Javadoc, `.md5`/`.sha1`, and `.asc` verified as required.
- [ ] Namespace and Maven Repository Layout confirmed.
- [ ] HTTP/API errors distinguished from validation failures.
- [ ] Polling has intervals, attempt limits, and a timeout.
- [ ] Webhook receiver handles duplicate events and cross-checks the status API.
- [ ] Do not drop FAILED deployments when Sonatype support is needed.
- [ ] Fixed bundle uploaded as a new deployment.
- [ ] Deployment ID and results stored in a long-term release record.

## Official References

- [Sonatype Central — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): status endpoint, `deploymentState`, and `errors` field.
- [Sonatype Central — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): Validation Results, webhooks, and notification payloads.
- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, sources/Javadoc, checksums, and GPG/PGP signatures.
- [Sonatype Central — Maven Repository Layout / Upload Bundle](https://central.sonatype.org/publish/publish-portal-upload/): archive structure and components inside bundles.
- [Sonatype Central — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): generating credentials for the API.
- [Sonatype Central — What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): retention period of deployments on the Portal and how to request support for retrieving older data.
