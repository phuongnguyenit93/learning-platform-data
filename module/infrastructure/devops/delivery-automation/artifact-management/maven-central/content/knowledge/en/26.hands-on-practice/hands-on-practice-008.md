# Workflow Exercise: Simulating Deployment States and Control Gates

A single upload to the Central Publisher Portal can pass through multiple states before artifacts appear on Maven Central. Releasers must know which state only confirms the bundle has been accepted, which state confirms validation passed, and when the release can actually be considered complete.

This hands-on exercise simulates a JVM library release from preparing the bundle to verifying public artifacts. You will track the deployment ID, read API responses, choose between manual and automatic publishing, handle a validation failure, and decide when the pipeline is allowed to report success.

This lesson belongs to the **Hands-on Practice** chapter in the Maven Central artifact management module. The module teaches identifying GAVs, verifying namespaces, preparing POMs, signing artifacts, and verifying releases. The scenario uses simulated data and sample responses; the goal is to practice operational decisions and control gates. No real artifacts need to be uploaded to Maven Central to complete the lesson.

After this lesson, you will be able to:

- Describe the deployment flow from upload, validation, and publish to PUBLISHED.
- Explain the meaning and transition conditions of each state.
- Distinguish between USER_MANAGED and AUTOMATIC publishing types.
- Use the deployment ID to track a single upload throughout the pipeline.
- Identify when to wait, when to Publish, and when to halt the release.
- Handle a validation failure by fixing the bundle and creating a new deployment.
- Design a release gate that reports success only after publishing completes.
- Record release evidence and verify artifacts from the public repository.

## 1. Practice Scenario

You are the maintainer of a JVM library with the following release information:

| Property | Simulated Value |
| --- | --- |
| Verified namespace | `com.acme.training` |
| GroupId | `com.acme.training` |
| ArtifactId | `codec-core` |
| Version | `1.4.0` |
| GAV | `com.acme.training:codec-core:1.4.0` |
| Publishing type | `USER_MANAGED` |
| Deployment name | `codec-core-1.4.0-release` |
| CI run | `release-2026-014` |
| Bundle | `target/central-publishing/central-bundle.zip` |

The release has passed source review and build tests. The expected bundle contains the POM, JAR, sources JAR, Javadoc JAR, and corresponding signatures and checksums. Before uploading, the team verified the GAV, namespace, POM metadata, archive contents, signatures, and file list.

To focus on the lifecycle, this exercise assumes the bundle has already been prepared. Creating artifacts, signing, and inspecting files are treated as preconditions; you must still confirm they pass before authorizing an upload in a real release.

### Roles in the Scenario

- **Maintainer:** prepares the bundle, initiates the upload, and monitors the deployment.
- **Reviewer:** inspects validation results, confirms the release matches the right GAV, and authorizes publish.
- **CI pipeline:** stores the deployment ID, polls status, enforces timeouts, and records release evidence.

In a small team, one person may wear multiple hats. Even so, the release gate must still clearly record who or what automated condition approved the publish operation.

## 2. Deployment State Map

The Central Publisher API returns a `deploymentState` field. The states have the following meanings:

| State | Meaning | Appropriate Action |
| --- | --- | --- |
| `PENDING` | The bundle has been uploaded and is waiting for the validation service to process it | Save the deployment ID and continue monitoring |
| `VALIDATING` | The validation service is checking the deployment | Wait for the result; do not re-upload merely because the state has not changed |
| `VALIDATED` | Validation passed; the deployment awaits the publisher clicking Publish if using USER_MANAGED | Review the result and decide whether to Publish or Drop |
| `PUBLISHING` | The deployment has been published manually or automatically and is syncing to Central | Wait for completion, continue polling |
| `PUBLISHED` | Artifacts have been pushed to Maven Central | Verify POM/JAR and record release completion |
| `FAILED` | The deployment encountered an error; the response may include an `errors` field | Read the errors, fix the root cause, and create a new deployment |

Typical flow diagram:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Upload accepted
    PENDING --> VALIDATING: Validation starts
    VALIDATING --> VALIDATED: Checks pass
    VALIDATING --> FAILED: Validation error
    VALIDATED --> PUBLISHING: Manual Publish or AUTOMATIC
    PUBLISHING --> PUBLISHED: Sync completed
    PUBLISHING --> FAILED: Publishing error
    FAILED --> [*]: Diagnose and create a new deployment
    PUBLISHED --> [*]: Verify public artifacts
~~~

Do not treat `PENDING` as a validated upload. Do not treat `VALIDATED` as a public artifact. Only `PUBLISHED` confirms Central successfully accepted the release; afterward, you should still check the artifact URLs consumers use.

Source: [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

## 3. Two Ways to Control Release Timing

When uploading via the Publisher API, the `publishingType` query parameter selects how the Portal handles the deployment:

| Publishing type | How It Works | Control Gate |
| --- | --- | --- |
| `USER_MANAGED` | Default. After validation passes, the deployment stays in `VALIDATED` and waits for the publisher to actively Publish in the Portal or via API | Has an explicit approval step before publishing |
| `AUTOMATIC` | The Portal automatically transitions the deployment to publish after validation passes | Release gates must complete before upload; pipeline tracks through PUBLISHED |

Choose USER_MANAGED when the team needs someone to review validation results and confirm the version, bundle contents, or release timing. Choose AUTOMATIC when all necessary checks and approvals are completed prior to upload, and the organization accepts automatic publishing once Portal validation passes.

Do not use AUTOMATIC to bypass review. If automatic publishing is enabled, checks on source revision, GAV, namespace, POM, signatures, file contents, and distribution rights must complete before the upload job begins.

The Central Publishing Maven Plugin also supports automatic publishing configuration via `autoPublish`. When the pipeline needs to wait until the final state, you can configure `waitUntil` to `published`. If waiting only for `validated`, the build may finish while the deployment still requires a manual Publish action or is awaiting publishing depending on the publishing type.

Source: [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/) and [Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 4. Pre-Upload Control Gates

Before sending a bundle, the maintainer must prove the release qualifies for Portal acceptance. Use the following table as a preflight gate:

| Check | Required Evidence | If Failed |
| --- | --- | --- |
| Namespace | Namespace `com.acme.training` is Verified and publisher has permission | Stop; resolve namespace permissions |
| GAV/version | GroupId falls under the namespace; version matches the expected release, not an unintended test version | Fix metadata and rebuild |
| POM | Valid name, description, URL, license, developers, SCM, and dependency metadata | Fix POM, regenerate bundle |
| Binary/source docs | JAR, sources JAR, and Javadoc JAR match module/version | Fix publication configuration |
| Signature | Valid GPG/PGP signatures; public key can be verified by consumers | Re-sign with the right signing key |
| Checksums | Valid checksum files per Central requirements | Regenerate checksums from final files |
| Archive contents | Bundle opens cleanly; no missing files or files outside the release manifest | Reassemble bundle |
| Security/content | No secrets, private keys, customer data, or unauthorized internal endpoints | Stop release and remediate |
| Approval | Release candidate and commit approved by reviewer | Wait for approval |

### Creating a Bundle Without Uploading

With Central Publishing Maven Plugin, you can use `skipUpload` to create the bundle and stop before uploading. Example:

~~~bash
mvn clean deploy -DskipUpload=true
~~~

The bundle is created by default at:

~~~text
target/central-publishing/central-bundle.zip
~~~

The output name and directory can be changed in the plugin configuration. Read the build log to get the exact actual path.

Use this step to:

1. List the ZIP contents.
2. Confirm POM/JAR/sources/Javadoc share the same GAV and version.
3. Verify signatures and checksums.
4. Scan archive contents per release policy.
5. Save the checksum of the bundle itself and the commit SHA in the release record.
6. Pass the reviewed bundle to the upload step.

`skipUpload` creates the bundle but does not prove the Portal has accepted or validated it.

Source: [Sonatype — Maven Plugin, skipUpload](https://central.sonatype.org/publish/publish-portal-maven/).

## 5. Practice A: Simulating USER_MANAGED

In this exercise, use a simulated deployment ID:

`dpl-2026-014-codec-core`

This is an illustrative code for filling out the practice worksheet, not an ID issued by the Portal.

### Step 1: Submit the Bundle

The Publisher API accepts a multipart/form-data POST to the upload endpoint. The request has a part named `bundle` containing the archive and may include `name` and `publishingType`.

Illustrative request example:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER_TOKEN" \
  --form "bundle=@target/central-publishing/central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=codec-core-1.4.0-release&publishingType=USER_MANAGED"
~~~

`PORTAL_BEARER_TOKEN` in the example is the Base64 value of the Portal token username, a colon, and the Portal token password; the header has the form `Authorization: Bearer <base64-value>`. Generate this value per Sonatype's authentication documentation and supply it through a secret manager or protected environment. Do not use a plain password, and do not put real tokens into source code, shell history, build logs, or reports. Do not run this command during the simulation exercise.

If the upload is accepted, the API returns a deployment ID. In a real system, you must save the exact returned ID; do not invent an ID. Example response:

~~~text
HTTP/2 201
dpl-2026-014-codec-core
~~~

In the exercise, record this illustrative ID in the release record and link it to the GAV, commit SHA, CI run, and bundle checksum.

### Step 2: Monitor Status

Send a POST to the status endpoint with the deployment ID:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=dpl-2026-014-codec-core"
~~~

Simulated responses over time:

**Response 1 — pending processing**

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "PENDING",
  "purls": []
}
~~~

Decision: keep waiting. Do not re-submit the bundle simply because the first response is PENDING.

**Response 2 — validating**

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "VALIDATING",
  "purls": []
}
~~~

Decision: continue polling at a bounded interval. Do not alter the bundle while it is being validated.

**Response 3 — validation passed**

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.acme.training/codec-core@1.4.0"
  ]
}
~~~

Decision: check the GAV/PURL, deployment name, and validation results. Only if everything matches the approved release candidate does the reviewer authorize Publish.

### Step 3: Deciding to Publish

With USER_MANAGED, a VALIDATED deployment can be published through the Portal UI or the Publisher API. The API uses a POST to the deployment resource:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/dpl-2026-014-codec-core"
~~~

A successful response is typically HTTP 204 No Content. This confirms the publish request was accepted; continue checking status.

### Step 4: Waiting for Publish Completion

The next response may be:

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "PUBLISHING",
  "purls": [
    "pkg:maven/com.acme.training/codec-core@1.4.0"
  ]
}
~~~

Do not report the release complete yet. Continue polling until you receive:

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme.training/codec-core@1.4.0"
  ]
}
~~~

Once PUBLISHED, proceed to inspect the POM/JAR on the repository endpoint and run the consumer test in section 9.

## 6. Practice B: Simulating AUTOMATIC

Use the same release candidate, but this time select `AUTOMATIC`. In a real system, the upload query parameter is:

~~~text
publishingType=AUTOMATIC
~~~

After the Portal receives the bundle, the state flow can be simulated as follows:

~~~mermaid
sequenceDiagram
    participant CI
    participant Portal
    participant Central
    CI->>Portal: Upload bundle (AUTOMATIC)
    Portal-->>CI: 201 Created + deploymentId
    Portal->>Portal: PENDING
    Portal->>Portal: VALIDATING
    Portal->>Portal: Validation passes
    Portal->>Portal: PUBLISHING
    Portal->>Central: Sync artifacts
    Central-->>Portal: Sync complete
    Portal-->>CI: PUBLISHED
~~~

Fill in the results table:

| Milestone | Simulated State | What CI Must Do |
| --- | --- | --- |
| Upload accepted | PENDING | Save deployment ID |
| Validation starts | VALIDATING | Poll, enforce timeout |
| Validation passes | VALIDATED or transitions to publish | No manual Publish action required |
| Portal syncing | PUBLISHING | Continue polling |
| Publishing completes | PUBLISHED | Verify artifact URLs, save release evidence |

Depending on polling timing, CI may not observe every intermediate state. For example, a deployment may transition from VALIDATING to PUBLISHING between two status calls. What matters is detecting the final state and properly handling any returned errors.

With AUTOMATIC, if validation passes, the Portal automatically proceeds to publish. Therefore, release approval must be placed before upload or enforced by a release gate in CI. Do not wait for someone to click Publish after upload as in the USER_MANAGED flow.

## 7. Practice C: Handling a Validation Failure

Suppose a second deployment is created with a bundle whose POM is missing SCM information or has an invalid signature. The Portal returns:

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core-failed",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "FAILED",
  "errors": [
    {
      "message": "Invalid signature for codec-core-1.4.0.jar"
    },
    {
      "message": "Missing required SCM metadata in POM"
    }
  ]
}
~~~

This is an illustrative response for practicing error reading; the exact content and structure of the `errors` field depend on the actual error.

### How to Handle It

1. Stop the release pipeline; do not call the publish endpoint.
2. Save the deployment ID and full validation results in the incident/release record.
3. Determine whether the error belongs to signatures, POM, file layout, or metadata.
4. Fix the build configuration or artifact generation source.
5. Rebuild from the same commit if only fixing release configuration; if source changed, record the new commit and re-review.
6. Create a new bundle and re-verify all files.
7. Upload as a new deployment.
8. Monitor the new deployment to the appropriate state.
9. Allow publish only when validation passes and the reviewer confirms the GAV, version, commit, and bundle are right.

Do not edit or overwrite the contents of an already uploaded deployment. When a bundle has errors, create a new deployment from the fixed bundle. A PUBLISHED release on Central is immutable; if errors are found after publishing, handle them by releasing a new version and following the corresponding remediation process.

### When to Drop a Deployment?

The Publisher API allows deleting a deployment in the VALIDATED or FAILED state via a DELETE request to the deployment resource. Dropping is appropriate when the deployment is no longer intended for release and does not need to be kept as investigation evidence.

If a support request is open for a FAILED deployment, do not Drop it before Sonatype reviews it because the deployment's files may be helpful during support. Keep the deployment ID and validation errors for traceability.

Source: [Sonatype — Publisher API, Publish or Drop the Deployment](https://central.sonatype.org/publish/publish-portal-api/).

## 8. Designing Release Gates and Polling in CI

A pipeline should not treat HTTP 201 after upload as a successful release. HTTP 201 only confirms the deployment was created and returns the deployment ID. The pipeline must retain the ID, monitor state, enforce a timeout, and decide the next step according to the publishing type.

### Conceptual Control Logic

~~~text
preflight_release()
deployment_id = upload_bundle(bundle, publishing_type)

if deployment_id is empty:
    fail("Upload was not accepted")

repeat until timeout:
    status = get_deployment_status(deployment_id)

    if status == PENDING or status == VALIDATING:
        wait_with_bounded_interval()
        continue

    if status == FAILED:
        collect_errors()
        fail("Validation or publishing failed")

    if status == VALIDATED:
        if publishing_type == USER_MANAGED:
            require_approval()
            publish_deployment(deployment_id)
        else:
            # AUTOMATIC: Portal proceeds to publishing
            wait_for_next_state()
        continue

    if status == PUBLISHING:
        wait_with_bounded_interval()
        continue

    if status == PUBLISHED:
        verify_public_artifacts()
        record_release_evidence()
        succeed()

fail("Deployment did not reach PUBLISHED before timeout")
~~~

This is pseudocode for pipeline design, not a directly runnable script. HTTP error handling, network retries, authentication, timeouts, and response schema parsing must be implemented in the real implementation.

### Mandatory Control Gates

- **Preflight:** upload only after source, GAV, namespace, POM, JAR, sources/Javadoc, signatures, checksums, and approvals have passed.
- **Identity:** save the deployment ID immediately after the upload response.
- **Polling:** use bounded wait intervals; do not poll status continuously causing unnecessary load.
- **Timeout:** if the final state is not reached within the allowed time, transition the pipeline to an investigation wait or controlled failure.
- **USER_MANAGED:** call Publish only after validation passes and the reviewer approves.
- **AUTOMATIC:** does not require a Publish call after upload; must still monitor PUBLISHING and PUBLISHED.
- **Failure:** save errors, do not proceed to publish, fix the bundle, and create a new deployment.
- **Success:** report release success only when PUBLISHED and artifacts are verified from Central.

### Wait Intervals and Retries

The status API may return the same state across multiple polls. This is not an error. Choose a polling interval suited to your pipeline SLA, enforce an overall timeout, and avoid tight API call loops.

Only retry status requests on network errors or transient failures according to the client's retry policy. If an upload request times out and the client does not know whether the Portal received the bundle, check Deployments in the Portal or query by saved details before re-uploading. Duplicate uploads can create multiple deployments for the same release candidate.

Do not blindly retry a publish or upload operation without determining whether the previous request was already processed.

## 9. Verifying After PUBLISHED

The PUBLISHED state is a necessary condition for the pipeline to record that the Portal published the deployment. You still need to verify the artifacts from a consumer's perspective.

With the simulated GAV `com.acme.training:codec-core:1.4.0`, the Maven repository path is:

~~~text
com/acme/training/codec-core/1.4.0/
~~~

Verify the POM and JAR on Central:

~~~bash
curl --fail --head \
  https://repo.maven.apache.org/maven2/com/acme/training/codec-core/1.4.0/codec-core-1.4.0.pom

curl --fail --head \
  https://repo.maven.apache.org/maven2/com/acme/training/codec-core/1.4.0/codec-core-1.4.0.jar
~~~

Also check sources/Javadoc if the release published those files. If the state just switched to PUBLISHED and the URL does not respond immediately, wait for sync and retry within limits; do not re-upload the same version merely because an early check ran too soon.

Then run a consumer test in a clean environment:

- Use a fresh Maven local repository or clean Gradle User Home.
- Do not add `mavenLocal()` to the consumer's repository list.
- Resolve the exact GAV and version just released.
- Run minimal compile/tests to confirm the consumer retrieves the dependency.
- Save the command, timestamp, and result.

Central Search may update more slowly than the deployment state. Prefer checking the POM/JAR directly via the repository endpoint and consumer resolution; do not rely solely on whether the search result has appeared yet.

## 10. Practice Worksheet: Recording Decisions by State

Use this table to record the USER_MANAGED scenario:

| Observation | deploymentState | Received Evidence | Decision |
| --- | --- | --- | --- |
| 1 | PENDING | Deployment ID saved | Wait |
| 2 | VALIDATING | Portal is validating | Wait |
| 3 | VALIDATED | PURL and validation result match GAV | Request reviewer approval |
| 4 | VALIDATED | Reviewer approved | Call Publish |
| 5 | PUBLISHING | Portal is syncing | Wait |
| 6 | PUBLISHED | POM/JAR return HTTP success | Record release complete |

For the AUTOMATIC scenario, fill in the corresponding table:

| Observation | deploymentState | Received Evidence | Decision |
| --- | --- | --- | --- |
| 1 | PENDING | Deployment ID saved | Wait |
| 2 | VALIDATING | Portal is validating | Wait |
| 3 | PUBLISHING | Validation passed and Portal automatically publishes | Wait |
| 4 | PUBLISHED | POM/JAR accessible | Record release complete |

If a poll does not observe VALIDATED, do not assume the Portal skipped validation. The deployment may have transitioned between two sampling polls.

### Decision Exercise

Read each scenario and write the appropriate action:

1. The Upload API returns HTTP 201 and a deployment ID, without calling status yet. May the pipeline report Published?
2. Status returns PENDING three times in a row. Should you re-upload the bundle?
3. USER_MANAGED reaches VALIDATED. May the pipeline automatically report the release complete?
4. AUTOMATIC reaches VALIDATED and then transitions to PUBLISHING. Does a person need to click Publish?
5. Deployment FAILED due to an invalid signature. May the Publish endpoint be called?
6. The upload request times out before the client receives a deployment ID. What must be done before re-uploading?
7. Deployment is PUBLISHED, but the Central URL returns 404 on the first check. What possibilities must be distinguished?
8. A FAILED deployment is being investigated by Sonatype Support. Should the deployment be Dropped to clean up the list?

## 11. Answers and Explanations

1. **No.** HTTP 201 and a deployment ID only confirm the upload was accepted. You must poll status.
2. **No.** PENDING is a valid state while waiting for validation. Continue monitoring with a bounded interval and timeout.
3. **No.** USER_MANAGED requires a Publish action after validation passes and the reviewer approves. Afterward, wait for PUBLISHING and then PUBLISHED.
4. **No.** AUTOMATIC automatically transitions to publishing after validation passes. CI continues polling until PUBLISHED.
5. **No.** FAILED is an error state. Collect errors, fix the bundle, create a new deployment, and re-run validation.
6. Check Deployments in the Portal and saved client/log data to determine whether the request was accepted. Avoid duplicate uploads creating duplicate deployments for the same release candidate.
7. Sync may need more time, the URL/path/GAV may be wrong, or the artifact may not actually have been published properly. Cross-check the deployment ID, PURL, and central path, and perform bounded retries before deciding on remediation.
8. **No.** Keep the deployment and errors to aid investigation. Only Drop when the deployment is no longer needed and there is no requirement to preserve evidence.

## 12. Release and Evidence Checklist

### Before Upload

- [ ] Namespace is Verified and publisher has permission.
- [ ] GAV, version, and commit SHA have been reviewed.
- [ ] POM metadata is valid.
- [ ] JAR, sources/Javadoc, and classifiers match the release manifest.
- [ ] Signatures and checksums have been verified.
- [ ] Bundle opens cleanly and has the expected file list.
- [ ] Security/content scan passed.
- [ ] Reviewer approved the release candidate.
- [ ] Publishing type USER_MANAGED or AUTOMATIC was intentionally selected.

### During Deployment

- [ ] Upload API returned a deployment ID.
- [ ] Deployment ID is stored in the CI run and release record.
- [ ] Publishing type is recorded.
- [ ] Pipeline polls status with a bounded interval/timeout.
- [ ] VALIDATED is treated only as validation passed.
- [ ] USER_MANAGED calls Publish only after reviewer approval.
- [ ] AUTOMATIC is monitored through PUBLISHED.
- [ ] FAILED halts the release and saves validation errors.
- [ ] Does not blindly re-upload or re-Publish when the prior request outcome is unclear.

### After Publish

- [ ] Deployment reached PUBLISHED.
- [ ] PURL/GAV matches the release candidate.
- [ ] POM/JAR are accessible on Maven Central.
- [ ] Required sources/Javadoc and classifiers can be downloaded.
- [ ] Consumer test from a clean environment resolves the exact version.
- [ ] Release record stores deployment ID, GAV, version, commit SHA, bundle checksum, publishing type, validation result, approver, and PUBLISHED timestamp.

### Sample Release Record

~~~yaml
release:
  gav: com.acme.training:codec-core:1.4.0
  commit: "<commit-sha>"
  ci_run: release-2026-014
  bundle: target/central-publishing/central-bundle.zip
  bundle_sha256: "<sha256>"
  publishing_type: USER_MANAGED
  deployment_id: "<deployment-id-returned-by-portal>"
  validation_state: VALIDATED
  publish_state: PUBLISHED
  approved_by: "<reviewer>"
  published_at: "<timestamp-with-timezone>"
  verification:
    pom_http: 200
    jar_http: 200
    clean_consumer_test: PASS
~~~

Values in the template are placeholders or simulated data. Do not record Portal tokens, private keys, or secrets in the release record.

## 13. Official References

- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): uploading bundles, deployment IDs, states, publishing, and dropping deployments.
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, validation results, and publishing components.
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): skipUpload, autoPublish, waitUntil, and output bundle.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, sources/Javadoc, signatures, and checksums.
- [Sonatype — What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment history and retention period on the Portal.
