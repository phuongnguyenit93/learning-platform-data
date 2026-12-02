# Design CI reruns based on existing deployments and coordinates

A pipeline releasing a JVM library to Maven Central typically comprises many steps: building, generating POM and supplementary JARs, signing, packaging, uploading, validation, publishing, and post-release verification. If a job times out or a runner disconnects mid-flight, the operator may not know whether Portal received the bundle. Mechanically rerunning the entire pipeline from scratch can create duplicate deployments, resubmit the same GAV, or attempt to overwrite an already-published version.

A safe rerun must rely on the **existing deployment state and artifact coordinates currently being processed**. CI must store the deployment ID, GAV/PURL list, bundle checksum, commit/tag, and publishing type; when rerun, the pipeline reads this record and decides whether to resume monitoring, request publish, fix the bundle, or finish successfully.

## 1. Treat releasing as a stateful process

A release pipeline is not merely a sequence of commands runnable from the start. It creates a deployment on Central Portal, and that deployment has its own lifecycle. CI must preserve the linkage among:

- Source revision or released Git tag.
- GAV coordinates of each component.
- Actual uploaded bundle.
- Deployment ID returned by Portal.
- Publishing type: AUTOMATIC or USER_MANAGED.
- Deployment state and validation results.

Overall model:

~~~text
Release tag + GAV list
           |
           v
Build and verify artifacts
           |
           v
Create bundle + checksums + signatures
           |
           v
Store bundle and release manifest
           |
           v
Upload exactly once -> deployment ID
           |
           v
Query status by deployment ID
           |
      +----+-----+----------------+
      |          |                |
      v          v                v
   FAILED    VALIDATED         PUBLISHING
      |          |                |
      v          v                v
 Fix bundle  Approval/      Continue monitoring
 and get     publish
 new ID          |
                 v
             PUBLISHED
                 |
                 v
          Verify GAV and files
~~~

When the pipeline reruns, it must restore state from the release manifest or durable state storage. Do not rely on environment variables or temporary files of a prior runner because that runner may have been destroyed.

## 2. Using coordinates as the release identification key

GAV identifies the component being released:

~~~text
groupId:artifactId:version
~~~

Example:

~~~text
org.example.tools:date-kit:1.2.0
~~~

For multi-module projects, one bundle can contain multiple coordinates. In that case, the release identity must contain the full list of expected GAVs/PURLs, not only the root module's coordinate.

An internal release key can be constructed from:

~~~text
namespace + sorted(GAV list) + source revision
~~~

Example identification manifest:

~~~yaml
releaseKey: "com.acme.platform:runtime-api:2.1.0"
gitTag: "runtime-api-v2.1.0"
gitCommit: "4f9a6d2..."
publishingType: "USER_MANAGED"
coordinates:
  - "com.acme.platform:runtime-api:2.1.0"
~~~

With multiple modules, the coordinates list must be sorted and stored completely. releaseKey can be used for concurrency locking and looking up CI records. The deployment ID remains the official deployment identifier on Portal; releaseKey does not replace the deployment ID.

### Do not use deployment name as a unique key

The deployment name is a display label helping operators recognize a bundle. It does not replace the deployment ID and should not be treated as a unique key. Two uploads can have nearly identical or identical names.

### Do not rely solely on pipeline run ID

The pipeline run ID distinguishes CI executions, not the same release. Two reruns for the same tag and GAV can have different run IDs. Using the run ID as the sole key could cause the pipeline to create a new deployment on every retry while the old deployment is still processing.

## 3. Saving the release manifest after bundle creation

Before uploading, CI should generate a manifest containing enough info for subsequent runs to resume the exact deployment. Example:

~~~yaml
schemaVersion: 1
releaseKey: "org.example.tools:date-kit:1.2.0"
source:
  gitTag: "date-kit-1.2.0"
  gitCommit: "4f9a6d2..."
build:
  mavenVersion: "3.9.9"
  javaVersion: "17"
  pipelineRun: "release-1842"
bundle:
  file: "central-bundle.zip"
  sha256: "9b3f...example"
  createdAt: "2026-11-30T08:30:00Z"
portal:
  deploymentId: "28570f16-da32-4c14-bd2e-c1acc0782365"
  deploymentName: "date-kit-1.2.0"
  publishingType: "USER_MANAGED"
  lastKnownState: "VALIDATING"
coordinates:
  - "org.example.tools:date-kit:1.2.0"
~~~

Values in the example are illustrative. The real manifest must be updated after each major state transition:

- After bundle creation: record path, SHA-256, revision, and GAV.
- After upload returns HTTP 201: record deployment ID and deployment name.
- After each status query: record state, timestamp, and PURLs if returned by the API.
- After publish: record timestamp, PUBLISHED state, and artifact check results.
- On FAILED: save errors payload and links to logs/Validation Results.

Store the manifest and bundle in an artifact store or durable storage with access controls. Do not keep them solely in a temporary runner workspace. Never store user tokens, private keys, or passphrases in the manifest.

## 4. Uploading once and retaining the deployment ID

Portal Publisher API accepts bundles via POST /api/v1/publisher/upload. The multipart request has a part named bundle; on upload success, the API returns HTTP 201 with the deployment ID as a plain text body.

Example:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=date-kit-1.2.0&publishingType=USER_MANAGED"
~~~

In the pipeline, the upload step must:

1. Compute the bundle's SHA-256 and store it with the release manifest.
2. Submit the exact verified bundle.
3. Mark upload as confirmed only upon receiving a deployment ID.
4. Persist the ID immediately to durable state storage.
5. Proceed to monitoring the deployment using that ID.

Do not re-upload merely because a later step timed out. If a deployment ID already exists, use the existing ID to query status.

### When the upload response is lost

A tricky scenario occurs when CI sends the request, Portal receives the bundle and creates a deployment, yet the connection drops before the runner receives the 201 response. The pipeline does not know the deployment ID.

In this case:

- Do not immediately resend the same bundle.
- Search for the deployment in Central Portal by deployment name, namespace, timestamp, and publisher.
- Reconcile the bundle/release tag and expected coordinates to identify the exact deployment.
- Once found, record the ID in the manifest and resume status polling.
- If it cannot be determined whether Portal received the request, pause to investigate; retry uploading only after checking to avoid creating duplicate deployments.

The status endpoint requires a deployment ID; Publisher API docs do not describe a status operation querying directly by GAV. Therefore, do not fabricate a status URL by coordinate. If the deployment cannot be found in Portal, collect timestamp, bundle name, and request logs to handle with Central Support when needed.

## 5. Querying the existing deployment instead of creating a new one

When the manifest already has a deployment ID, CI calls POST /api/v1/publisher/status with query parameter id:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

The response typically contains deploymentId, deploymentName, deploymentState, and purls. On FAILED, the response includes errors to provide context.

Example response:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "date-kit-1.2.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/org.example.tools/date-kit@1.2.0"
  ]
}
~~~

CI must confirm that deploymentId in the response matches the exact ID being resumed. If purls are present, match them against the GAV list in the manifest. If the list mismatches, do not auto-publish; divert to review because the deployment might contain different modules or a bundle for the wrong release.

## 6. Decision matrix when rerunning CI

Deployment state dictates the next step. Do not use one blanket deploy command for every case.

| Current state | Meaning | Action on rerun |
| --- | --- | --- |
| No deployment ID yet, build not uploaded | No proof Portal received the bundle | Continue build/checks; upload once a valid bundle exists |
| Upload outcome unknown, ID not saved | Request may have created deployment yet response was lost | Look up deployment in Portal; do not blindly re-upload |
| PENDING | Portal received deployment, awaiting validation | Continue polling same ID |
| VALIDATING | Portal checking bundle | Continue polling same ID |
| VALIDATED + USER_MANAGED | Validation succeeded, awaiting publish confirmation | Review GAV/bundle; after approval, publish existing deployment ID |
| VALIDATED + AUTOMATIC | Validation succeeded in automatic flow | Continue polling; do not send manual publish command |
| PUBLISHING | Portal syncing artifacts to Maven Central | Continue polling same ID; do not re-upload |
| PUBLISHED | Deployment released successfully | Verify artifacts and finish successfully; do not re-release same GAV |
| FAILED due to validation | Bundle failed checks | Save errors, fix build, create new bundle, and upload as new deployment |
| FAILED during or after publishing | Error occurred in artifact transfer step | Retain evidence, check artifact status, and contact support when needed; do not auto-re-upload |

Key point: **FAILED does not always have the same handling**. Validation failures can be solved with a new bundle; publishing failures require determining whether artifacts were partially transferred and whether Sonatype support is needed.

## 7. Resuming from VALIDATED and PUBLISHING

### VALIDATED with USER_MANAGED

If the deployment was uploaded with publishingType USER_MANAGED and state is VALIDATED, publishing can be requested via:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
~~~

The API returns HTTP 204 when the publish request is accepted. CI then continues querying status until PUBLISHED.

Before sending the publish command, check:

- Deployment ID matches manifest.
- GAV/PURLs match expected list.
- Bundle checksum matches the reviewed copy.
- Validation Results contain no remaining errors.
- An authorized person approved the release.

Do not create a new deployment merely because the previous run stopped after validation succeeded. The VALIDATED deployment is the exact entity to continue publishing.

### VALIDATED with AUTOMATIC

With publishingType AUTOMATIC, Portal automatically continues publishing after validation succeeds. If CI reruns while state is VALIDATED, check publishingType in the manifest first and continue polling. Do not call the manual publish endpoint out of habit from USER_MANAGED flows.

### PUBLISHING

When state is PUBLISHING, the publish command was accepted or Portal is auto-publishing. Continue querying status with the same deployment ID. If processing exceeds pipeline timeout, save the ID and exit the job in a pending/resumable state; the next run will continue checking the existing ID.

Do not treat a CI timeout as proof the deployment failed. A timeout may simply mean the runner exceeded its wait budget while Portal is still working.

## 8. Handling FAILED without losing evidence

When status returns FAILED, save the raw errors payload and open Validation Results in Portal. Do not assume errors is always a string or a fixed nested JSON structure; clients should preserve whatever data the API returns.

### Validation failure

If the error occurred at validation:

1. Save deployment ID, bundle checksum, errors, and screenshots/exports of Validation Results if internal processes permit.
2. Classify the error: namespace/GAV, POM metadata, sources/Javadoc, checksums, signatures, Maven Repository Layout, or archive.
3. Fix configuration/build in the source repository.
4. Create a new bundle from the approved revision.
5. Check checksums, POM, artifacts, and signatures before uploading.
6. Upload the fixed bundle to obtain a new deployment ID.
7. Record the new ID in the manifest and track it independently.

Sonatype advises fixing issues in the local build and submitting a new deployment with an updated ZIP. Keep the old FAILED deployment in records for traceability; if Central Support investigation is needed, do not drop that deployment because files attached to the deployment may be helpful.

### Publishing failure

If the deployment had entered PUBLISHING and then transitioned to FAILED, do not mechanically apply the validation failure workflow. Before resubmitting:

- Save errors and deployment ID.
- Check Central paths for each PURL/GAV to see whether artifacts already appeared.
- Reconcile status on Portal and Central Status.
- If the outcome is unclear or partial publishing is possible, retain the deployment and contact Central Support.
- Create a replacement deployment only after determining the state and proper mitigation.

Do not drop a FAILED deployment if Sonatype support is needed; API documentation explicitly notes attached files can be helpful for support tickets.

## 9. PUBLISHED coordinates are immutable

Maven Central does not allow editing, deleting, or replacing component contents after release/publish. If an artifact has a bug, the publisher must create a new version.

Example:

~~~text
Already released:
org.example.tools:date-kit:1.2.0

Cannot re-upload different contents under:
org.example.tools:date-kit:1.2.0

Release a fix:
org.example.tools:date-kit:1.2.1
~~~

Therefore, before rerunning CI for a GAV:

1. Check the manifest and deployment ID first.
2. If state is PUBLISHED, treat the release as complete; do not re-upload.
3. If no deployment ID exists, check repository paths by GAV and Portal Deployments to detect any earlier release.
4. If the GAV already exists on Central, stop the release with a duplicate/immutable result; do not retry upload.
5. If published contents must be fixed, increment the version and create a new release.

HTTP 403 errors or messages disallowing artifact updates may indicate the pipeline is trying to re-release an existing coordinate. This is not a network glitch solvable by repeated retries.

## 10. Designing a pipeline with a resume step

A practical design can split the pipeline into jobs:

| Job | Inputs | Durable outputs |
| --- | --- | --- |
| prepare | Git tag, commit, version, module list | POM and expected GAV list |
| build | Revision and pinned environment | JAR, sources, Javadoc, test reports |
| package | Verified artifacts | Bundle, SHA-256, manifest without deployment ID yet |
| upload | Bundle and publishing type | Deployment ID recorded in manifest |
| monitor | Deployment ID | State, PURLs, errors, check timestamps |
| approve/publish | VALIDATED and USER_MANAGED deployment | Publish command outcome |
| verify | PUBLISHED deployment | Artifact URL check results and release record |

### Rules when re-triggering

When someone clicks rerun or CI auto-retries:

1. Locate the release manifest by releaseKey.
2. If a deployment ID already exists, query status for that ID.
3. If state is still processing, resume monitoring.
4. If VALIDATED/USER_MANAGED, await approval or proceed to publish per policy.
5. If PUBLISHED, run verification if incomplete and then succeed.
6. If FAILED, classify the error before deciding to create a new bundle.
7. Rebuild/re-upload only when no active deployment exists or a clear decision to fix the bundle has been made.

A RESUME_DEPLOYMENT_ID parameter can be used for manual operations, yet CI must match it against the release manifest and expected GAVs. Do not accept an arbitrary deployment ID merely because a caller supplied it.

## 11. Pseudocode for subsequent runs

Example coordination logic:

~~~text
release = loadManifest(releaseKey)

if release is missing:
    buildAndValidate()
    bundle = createBundle()
    saveManifest(bundleChecksum, coordinates, sourceRevision)
    deploymentId = upload(bundle)
    saveManifest(deploymentId)

status = queryStatus(release.deploymentId)

if status.deploymentId != release.deploymentId:
    stop("Deployment identity mismatch")

if status.purls do not match release.coordinates:
    stop("Unexpected coordinates; require review")

switch status.deploymentState:
    case PENDING:
    case VALIDATING:
    case PUBLISHING:
        scheduleResume(release.deploymentId)

    case VALIDATED:
        if release.publishingType == USER_MANAGED:
            requireApproval()
            publish(release.deploymentId)
            scheduleResume(release.deploymentId)
        else:
            scheduleResume(release.deploymentId)

    case PUBLISHED:
        verifyPublishedCoordinates(release.coordinates)
        markComplete()

    case FAILED:
        saveRawErrors(status.errors)
        classifyFailure()
        requireDecisionBeforeNewUpload()
~~~

This is pseudocode, not a directly runnable API client. Add HTTP error handling, timeouts, retry/backoff, locks, atomic state persistence, and approver authentication.

## 12. Preventing two concurrent runs from releasing the same GAV

Two pipelines can be triggered nearly simultaneously by tags, automatic retries, or manual runs. If both see no deployment ID yet, both could upload a bundle together.

Create a concurrency lock by the release coordinate set:

~~~text
lock key = namespace + sorted(GAV coordinates)
~~~

Workflow:

1. Acquire a distributed lock before checking manifest and deployment.
2. Re-read the latest state after acquiring the lock.
3. If a deployment ID already exists, resume that deployment.
4. If none exists, only one pipeline is allowed to package/upload.
5. Persist the deployment ID durably before releasing the lock.
6. Subsequent runs read the updated manifest and do not upload again.

For multi-module releases, the lock must cover all coordinates in the bundle to prevent another pipeline from releasing part of the same release set. In-memory runner locks are insufficient if CI has multiple workers or machines.

## 13. Retrying by error type

Retries apply only to transient errors. Do not retry every error under the same policy.

| Error type | Auto-retry? | How to handle |
| --- | --- | --- |
| Timeout querying status | Yes, bounded | Re-call with same deployment ID using exponential backoff |
| Transient HTTP 429 or 5xx | Yes, bounded | Respect Retry-After if present; backoff and keep deployment ID |
| HTTP 401 | Never loop infinitely | Check Portal token, headers, and secret mapping |
| HTTP 403 | Never loop infinitely | Check namespace permissions, GAV, and whether coordinate was already released |
| HTTP 400 due to bundle/request | Never resend identical request | Fix request or bundle structure and create a new deployment when appropriate |
| FAILED due to validation | Never retry unchanged bundle | Read errors, fix build, create a new bundle |
| PENDING/VALIDATING/PUBLISHING | Never re-upload | Continue status polling with same ID |
| PUBLISHED | Never retry publish/upload | Verify artifacts and finish |
| Lost upload response, ID unknown | Never immediately re-upload | Search Portal by name/timestamp and recover deployment ID |

Exponential backoff can start at a few seconds, increase gradually, and enforce a cap; exact numbers depend on timeouts and API limits. Always set an overall wait timeout so jobs do not hold runners indefinitely. If timed out, record a resumable state and exit gracefully.

## 14. Post-verification after deployment is PUBLISHED

PUBLISHED is the final state where Portal reports the deployment was uploaded successfully to Maven Central. CI should still verify actual contents:

- PURLs in the response match expected GAVs.
- POM at Maven Repository Layout paths returns accurate contents.
- Main JAR, sources JAR, and Javadoc JAR are downloadable if required by the publication.
- Signatures and checksums match the artifacts stored in the bundle.
- No module is missing from the release set.
- Release manifest is marked complete with deployment ID, timestamp, and checksums.

Do not use Maven Central search results as the sole signal because search indexing can update slower than the repository. Check direct repository URLs by GAV and record download results.

## 15. Storing records and deployment retention

Central Portal purges old deployments in the Deployments tab after 90 days. CI should not rely on the Portal UI as a long-term history store.

The release record should keep:

| Field | Value |
| --- | --- |
| releaseKey | Internal release key based on namespace/GAV |
| deploymentId | ID returned by Portal |
| coordinates/PURLs | List of modules in bundle |
| source revision | Git tag and commit |
| bundle checksum | SHA-256 of uploaded bundle |
| publishingType | AUTOMATIC or USER_MANAGED |
| final state | PUBLISHED or FAILED |
| validation errors | Raw error payload on failure |
| publish approval | Approver and timestamp, if USER_MANAGED |
| verification result | Post-publish URL, checksum, and signature check results |

Never store tokens, private keys, or passphrases. If investigation is needed after Portal's deployment retention expires, CI records supply the deployment ID and data for Central Support.

## 16. Illustrative scenarios

### Scenario A: CI times out while deployment is VALIDATING

The first run uploads successfully, saves the deployment ID, and then times out during polling. The second run finds the manifest and queries status using the old ID.

**Action:** Continue polling the same deployment ID. Do not rebuild/re-upload the same bundle simply because the first job timed out.

### Scenario B: CI stops after VALIDATED

The deployment uses USER_MANAGED and passed validation. The job was canceled before the publish step.

**Action:** Rerun reads the manifest, confirms GAV/PURLs and bundle checksum, requests approval if policy requires, and then POSTs publish with the existing deployment ID. Continue polling until PUBLISHED.

### Scenario C: Validation FAILED due to missing Javadoc

The deployment failed because the bundle lacked the Javadoc JAR. The team fixes the build and rebuilds the bundle.

**Action:** Save errors of the old deployment, create a new deployment from the fixed bundle, and record the new deployment ID. Reuse the GAV only if the component has never been published and no other deployment is publishing that coordinate.

### Scenario D: Upload times out before receiving deployment ID

The runner sends the bundle yet disconnects before reading the response. It is unknown whether Portal received it.

**Action:** Search the Deployments tab by bundle name, timestamp, and namespace; verify release contents. Once the deployment is identified, record the ID and resume. Do not blindly retry upload.

### Scenario E: Rerun after PUBLISHED

An operator clicks rerun wanting to see a green pipeline. The manifest indicates the deployment is already PUBLISHED.

**Action:** Re-run the artifact verification step if needed, then finish successfully. Never call upload or publish again for the same GAV.

### Scenario F: Same GAV already released from another pipeline

The local manifest has no deployment ID, yet the repository URL already contains the expected GAV coordinates.

**Action:** Halt upload. Cross-check POM, artifacts, and the organization's release records. If the GAV is already released, do not overwrite; use a new version for changed contents.

## 17. CI rerun design checklist

- [ ] Every release has a releaseKey tied to namespace and full GAVs.
- [ ] Bundle is persisted durably with SHA-256 and source revision.
- [ ] Deployment ID is recorded immediately after HTTP 201 upload response.
- [ ] Reruns read the manifest and query the existing ID before uploading.
- [ ] When an upload response is lost, CI inspects Portal before retrying.
- [ ] Deployment state dictates the next action.
- [ ] USER_MANAGED has an approval gate before publish.
- [ ] AUTOMATIC continues polling without sending manual publish.
- [ ] FAILED is classified as validation or publishing before creating a new deployment.
- [ ] FAILED needing support is preserved, not dropped.
- [ ] PUBLISHED is verified and never re-uploaded under the same GAV.
- [ ] Distributed locking exists for release sets sharing coordinates.
- [ ] Retries apply only to transient errors, with backoff and timeouts.
- [ ] Release manifest is stored outside the runner and contains no secrets.
- [ ] Deployment records are retained longer than Portal's UI retention window if the organization needs auditing.

## 18. Practice exercises

### Exercise 1: Timeout while VALIDATING

The pipeline uploads a bundle, receives HTTP 201, and saves the deployment ID. The job times out while the status API still returns VALIDATING.

**Question:** Which step should the rerun start from?

**Answer:** Read the manifest, query status with the saved deployment ID, and continue polling. Do not build/upload a new bundle simply because the previous job timed out.

### Exercise 2: Lost upload response

CI sends an upload request yet disconnects before receiving the deployment ID.

**Question:** Should POST upload be resent immediately?

**Answer:** No. Check the Deployments tab by bundle name, namespace, and timestamp to find the created deployment. Once the ID is recovered, save it to the manifest. Retry only after confirming no matching deployment exists.

### Exercise 3: VALIDATED with USER_MANAGED

The deployment is VALIDATED with publishingType USER_MANAGED, yet the job stopped before calling publish.

**Question:** Does the rerun need to upload a new bundle?

**Answer:** No. After reconciling the deployment ID, GAV, and bundle checksum, proceed with the approval/publish step on the current deployment and monitor until PUBLISHED.

### Exercise 4: FAILED due to validation

Validation reports a missing sources JAR. The team fixes the source archive generation configuration.

**Question:** Can the file inside the old FAILED deployment be replaced?

**Answer:** Do not assume an already-uploaded deployment's contents can be replaced. Build a new bundle, verify its contents, and upload as a new deployment. Keep the old FAILED deployment for traceability or support.

### Exercise 5: Already-PUBLISHED deployment

An operator reruns the release job for an already-PUBLISHED GAV to re-run verification steps.

**Question:** What should the pipeline do?

**Answer:** Run post-publish verification if incomplete, update the release record, and exit successfully. Never re-upload or alter artifacts under the same GAV.

### Exercise 6: Two pipelines running concurrently

Two runners receive the same Git tag and GAV list; both read the manifest before any deployment ID exists.

**Question:** What mechanism is needed to avoid two uploads?

**Answer:** Use distributed locking by namespace and GAV set. The pipeline acquires the lock before checking state; only one runner packages/uploads; the other runner reads the saved deployment ID and resumes.

### Exercise 7: FAILED after PUBLISHING

A deployment transitions from PUBLISHING to FAILED. The pipeline automatically attempts to re-upload the bundle.

**Question:** Why must this automatic decision be stopped?

**Answer:** This is a publishing-stage failure, which may require determining artifact status on Central or requesting Sonatype support. Save errors, inspect PURLs/repository paths, and retain the deployment for investigation before deciding to create a replacement deployment.

A safe CI rerun must **resume an existing deployment when its state is still valid, create a new deployment only when the bundle genuinely needs fixing, and never re-release an already-PUBLISHED GAV**. Storing the deployment ID, coordinates, checksums, and state in the release manifest enables pipelines to resume after timeouts, avoid duplicate uploads, and preserve release history for investigation.

## Official references

- [Sonatype: Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload, deployment ID, status, publish, and drop.
- [Sonatype: Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — validation, publish, and deployment visibility retention period.
- [Sonatype: Can I Change, Modify, Delete, Remove, or Update a Component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/) — immutability of released components.
- [Sonatype: Requirements](https://central.sonatype.org/publish/requirements/) — POM metadata, sources/Javadoc, checksums, and signatures.
- [Sonatype: What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/) — cleanup of old deployments after 90 days.

Check official documentation/APIs before implementing clients because states, limits, and response schemas may be updated.
