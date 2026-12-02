# Distinguish between an uploaded bundle, a validated bundle, and a published bundle

When releasing a JVM library to Maven Central, submitting a bundle to Central Publisher Portal only starts the deployment lifecycle. Portal receives the bundle, checks its structure and publishing requirements, and then waits for the publisher or an automatic policy to decide on publication. Therefore, **uploaded**, **validated**, and **published** are three distinct states.

If they are confused, a pipeline can report success while consumers still cannot download the artifact; a team might also overlook validation errors or publish an unreviewed version. This lesson explains the Central Portal deployment lifecycle, the meaning of API states, and how to inspect and handle each stage.

This lesson belongs to the **Deployment Lifecycle** chapter of the Maven Central artifact management module. The module helps learners master the workflow of consuming and publishing JVM libraries, from GAV identification, POM preparation, and artifact signing to verifying releases using Maven, Gradle, and CI/CD.

After this lesson, you can:

- Distinguish a bundle, a deployment, a Maven artifact, and a GAV coordinate.
- Describe the `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED`, and `FAILED` states.
- Explain the difference between `USER_MANAGED` and `AUTOMATIC`.
- Track deployments using the Central Portal UI or Publisher API.
- Handle validation failures, publish failures, and verify artifacts after publication.
- Store release records to trace deployments and verification evidence later.

## 1. What are a bundle, a deployment, and an artifact?

These three terms describe three different levels:

| Term | Meaning | Example |
|---|---|---|
Artifact | A Maven component with specific coordinates and files | `com.acme.platform:date-utils:1.2.0` |
Bundle | An archive package containing one or more components and required files | `central-bundle.zip` |
Deployment | A single submission of a bundle to Central Portal for processing | A deployment has its own `deploymentId` |

A bundle can contain multiple components, such as a main library, parent POM, or BOM from the same multi-module release. Each component can have a POM, JAR, sources JAR, Javadoc JAR, signatures, and checksums as required.

Example bundle structure after extraction:

```text
central-bundle/
└── com/
    └── acme/
        └── platform/
            └── date-utils/
                └── 1.2.0/
                    ├── date-utils-1.2.0.pom
                    ├── date-utils-1.2.0.pom.asc
                    ├── date-utils-1.2.0.jar
                    ├── date-utils-1.2.0.jar.asc
                    ├── date-utils-1.2.0-sources.jar
                    ├── date-utils-1.2.0-sources.jar.asc
                    ├── date-utils-1.2.0-javadoc.jar
                    └── date-utils-1.2.0-javadoc.jar.asc
```

This is an illustrative example of the Maven Repository Layout; an actual bundle needs the checksums and additional files required by the release workflow. A bundle can contain multiple GAV directories, not just a single artifact.

When an upload is accepted, Portal returns a **deployment ID**. This ID identifies the upload attempt, not the library's GAV. The deployment response can also provide a deployment name and package URLs (PURLs) to identify components inside the bundle.

## 2. Three important milestones in the lifecycle

Conceptually, a deployment passes through three milestones:

1. **Uploaded:** Portal received the bundle and created a deployment for processing. This does not yet prove the contents are valid.
2. **Validated:** Portal inspected the bundle and found no validation errors. If using user-managed mode, the deployment is waiting for the publisher to choose publish.
3. **Published:** Portal transferred the artifacts to Maven Central. Consumers can start resolving the artifacts once the repository syncs and public paths become available.

```text
Prepare bundle
      |
      v
Upload accepted
      |
      v
PENDING -> VALIDATING
                  |
          +-------+-------+
          |               |
        FAILED         VALIDATED
                          |
                  USER_MANAGED
                     Publish
                          |
                    PUBLISHING
                          |
                      PUBLISHED

AUTOMATIC: VALIDATING succeeds -> PUBLISHING -> PUBLISHED
```

The diagram shows the high-level flow. When using automatic publishing, a deployment can transition past validation to publishing without waiting for a manual Publish action; do not build automation assuming every deployment pauses at `VALIDATED`.

## 3. Deployment states in the Publisher API

Central Publisher API returns the `deploymentState` field. Documented states are:

| State | Meaning | Action required |
|---|---|---|
`PENDING` | Bundle has been uploaded and is waiting for the validation service to process | Record deployment ID and continue monitoring |
`VALIDATING` | Service is checking the bundle | Wait for result; do not publish yet |
`VALIDATED` | Bundle passed validation and awaits manual user publish | Review deployment, then choose Publish if approved |
`PUBLISHING` | Deployment was manually or automatically published and is being transferred to Maven Central | Wait for completion |
`PUBLISHED` | Deployment has been successfully uploaded to Maven Central | Post-verify URLs, GAV, signatures, and downloadability |
`FAILED` | Deployment encountered an error; response may contain an `errors` field | Read errors, save evidence, fix root cause, and submit an appropriate deployment |

Key points:

- `PENDING` does not mean Portal has confirmed the bundle is valid.
- `VALIDATING` is an in-progress state, not an outcome.
- `VALIDATED` indicates checks passed, yet in manual mode the artifact is still not public.
- `PUBLISHING` is not `PUBLISHED`; synchronization to the repository is still underway.
- `PUBLISHED` is the successful terminal state of a deployment in the API.
- `FAILED` can appear due to validation or publishing errors; inspect the specific error details.

The state names above are values of the API `deploymentState` field. The UI may display different labels or extra info, so automation should rely on the API contract and current documentation.

## 4. An accepted upload does not mean validation has passed

Central Portal supports uploading bundles via the Publisher API or the web UI. The upload API uses the endpoint:

```text
POST /api/v1/publisher/upload
```

The request sends the bundle as a multipart form with a part named `bundle`. The API returns a deployment ID upon successful upload acceptance. The command example below illustrates the request structure; `CENTRAL_AUTH_B64` is a credential generated per the user token guide and must be fetched from a secret store:

```sh
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  --form bundle=@central-bundle.zip \
  "https://central.sonatype.com/api/v1/publisher/upload"
```

A successful response typically returns HTTP `201` with the deployment ID as the body. This confirms Portal received the upload request and created a deployment. The validation service may not have started yet or may still be running.

Points to confirm before uploading:

- The bundle is a valid, extractable archive following Maven Repository Layout.
- Each component has the right GAV and POM.
- Required artifacts, signatures, and checksums are included in the bundle.
- The corresponding namespace has been verified.
- Archive size and format meet current Portal limits.

Do not use the upload HTTP status code or Gradle/Maven's `BUILD SUCCESS` line as proof that the artifact is public.

## 5. Manual publishing and automatic publishing

Portal allows choosing how a deployment is processed upon upload:

| Mode | Behavior after validation succeeds | When appropriate |
|---|---|---|
`USER_MANAGED` | Deployment moves to `VALIDATED` and waits for a user to publish | Need review before going public, approval-gated releases, or rolling out a new workflow |
`AUTOMATIC` | Portal automatically moves the deployment to publish after validation passes | Pipeline is thoroughly tested and the organization permits automatic publication |

If `publishingType` is not specified, the Publisher API defaults to `USER_MANAGED`. With `AUTOMATIC`, a deployment can transition from `VALIDATING` to `PUBLISHING` without pausing at `VALIDATED` for a user to click Publish.

### Manual publishing

Manual flow:

1. Upload the bundle.
2. Monitor until state is `VALIDATED`.
3. Open the deployment in Central Portal and inspect the component list and validation results.
4. Reconcile GAV, POM, artifacts, signatures, and checksums against the approved release.
5. Select **Publish** in Portal or call the Publisher API if the automation workflow is authorized.
6. Monitor `PUBLISHING` until `PUBLISHED`.

### Automatic publishing

With `AUTOMATIC`, Portal automatically publishes after validation succeeds. This reduces manual steps yet raises requirements for pre-upload control gates:

- Release tag/version must be approved.
- Artifacts must be built, checked, and signed prior to upload.
- Secrets are granted only to trusted release jobs.
- Review of POM, namespace, and bundle must finish before the publish task.
- Alerts must be configured when a deployment transitions to `FAILED`.

Do not enable automatic just to shorten release time. Use it only when the organization accepts an automatic publication policy and has controls preventing unapproved builds from using credentials.

## 6. Tracking a deployment with the Publisher API

After uploading, keep the deployment ID. To inspect status, the Publisher API provides the endpoint:

```text
POST /api/v1/publisher/status?id=<deploymentId>
```

Example:

```sh
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Credentials must be created from a user token per the Central Portal guide. Do not write tokens or authorization strings into logs, public scripts, or release documents.

The response may contain:

```json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "date-utils-1.2.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.acme.platform/date-utils@1.2.0"
  ]
}
```

Values in the JSON are examples. The `purls` field helps link the deployment to packages/components in the bundle; the deployment ID does not replace GAV coordinates.

### Controlled polling

A pipeline can poll the status endpoint periodically with reasonable wait intervals and a maximum timeout:

1. Save the deployment ID after upload.
2. Call the status endpoint after a wait interval.
3. If `PENDING`, `VALIDATING`, or `PUBLISHING`, keep waiting within the time limit.
4. If `VALIDATED`, proceed to the review/publish step per mode.
5. If `PUBLISHED`, mark the deployment complete and run post-verification.
6. If `FAILED`, save the `errors` field, halt the workflow, and send an alert.

Do not poll continuously at excessive frequency. If the timeout expires, record that the deployment is still processing and continue tracking later; a client-side timeout does not by itself prove the deployment failed.

## 7. Publishing or dropping a validated deployment

For a `USER_MANAGED` deployment that has reached `VALIDATED`, publishing can be requested via the API:

```text
POST /api/v1/publisher/deployment/<deploymentId>
```

Example:

```sh
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

This request moves the deployment to `PUBLISHING`; continue checking status until `PUBLISHED` or `FAILED`.

### Dropping a deployment

The API also allows deleting an unpublished deployment via:

```text
DELETE /api/v1/publisher/deployment/<deploymentId>
```

According to API documentation, the drop operation applies to deployments in the `VALIDATED` or `FAILED` state. Example:

```sh
curl --request DELETE \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

Drop removes the deployment from Portal's active workspace history. Before dropping:

- Save the deployment ID, timestamp, deployment name, and PURLs.
- Download or save the bundle, logs, and validation results as needed.
- Determine whether the deployment must be kept for investigation or support requests.

**If you need to open a support ticket for a FAILED deployment, do not drop that deployment first.** Sonatype notes that deployment files are often useful for investigation. Drop a failed deployment only after preserving sufficient evidence and confirming no support is needed.

## 8. Reading and handling the FAILED state

`FAILED` is an error state, not a single type of failure. The API response may contain an `errors` field with additional details; the UI also displays validation results or failure reasons.

Distinguish two groups:

| Error group | Example | Handling direction |
|---|---|---|
Validation failure | Missing POM, invalid metadata, missing signatures/checksums, incorrect archive structure | Fix build/packaging at source, create a new bundle, and upload as a new deployment |
Publishing failure | Portal encountered an error moving the deployment to Maven Central, service error, or publication processing error | Save deployment ID/logs/errors, check service status, and contact support if needed |

Handling procedure:

1. Fetch the latest status and `errors` field.
2. Determine whether the error occurred during validation or publishing.
3. Save the bundle, logs, deployment ID, GAV/PURLs, and timestamp.
4. Fix the root cause in the build or configuration.
5. Produce and verify a new bundle; never silently modify an already-signed bundle.
6. Re-upload as a new deployment and monitor from the start.

If the error relates to Central Portal or cannot be explained from validation results, check the service status page and contact Central Support with the deployment ID. Do not delete a failed deployment when Sonatype investigation is needed.

## 9. VALIDATED does not mean consumers can use it yet

When the state is `VALIDATED`, Portal has accepted the bundle contents per its checks. However, in `USER_MANAGED` mode, the deployment is still awaiting Publish and is not yet a public artifact on Maven Central.

After Publish, the deployment moves to `PUBLISHING`. Only when the API returns `PUBLISHED` can the upload to Maven Central be considered complete from the deployment state perspective. Even then, the pipeline should perform post-verification instead of stopping at the state alone:

- Use GAV/PURL to locate the artifact paths.
- Download the POM and JAR from the public repository.
- Inspect POM contents, dependencies, and classifiers.
- Verify signatures using a validated public key.
- Compare checksums against the artifact set signed prior to upload.
- Test dependency resolution with Maven or Gradle in an independent consumer test.

Example checking Maven Central paths:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.pom
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.jar
```

These URLs are examples for an illustrative GAV. Replace namespace, artifactId, and version with values from the real release. If URLs do not serve content immediately after `PUBLISHED`, check synchronization status and retry with a reasonable wait interval; then confirm a consumer can download the artifact from Central.

### Why is post-verification needed?

`PUBLISHED` confirms the deployment was uploaded to Maven Central, while post-verification confirms what consumers actually receive:

| Post-verification | Evidence |
|---|---|
Exact coordinates | Downloaded POM has the right groupId, artifactId, version |
Exact contents | SHA-256 of downloaded files matches staging manifest |
Valid signature | Detached signature verifies successfully with trusted public key |
Complete components | Sources/Javadoc JARs and required metadata are downloadable |
Consumable | Maven/Gradle consumer resolves and builds |

## 10. Published releases cannot be edited in place

Maven Central enforces an immutability policy for published components: once released, a published component cannot be deleted, updated, or altered. If a POM, JAR, or metadata is wrong, you cannot re-upload the same GAV to overwrite it.

Procedure for handling mistakes:

1. Determine the scope of impact and notify maintainers/consumers if needed.
2. Fix the source, POM, build, or pipeline.
3. Create a new version per the project's versioning policy.
4. Build, verify, sign, and upload a new deployment.
5. Publish and post-verify the new version.
6. Update release notes and instruct consumers to upgrade.

Do not bump a version merely to mask an operational mistake that is not yet understood; first identify the root cause and ensure the new version contains the properly fixed contents. If the flaw has security impact, follow the project's security advisory process.

## 11. Storing deployment records and release history

Central Portal automatically purges old deployments from the Deployments tab after 90 days. Therefore, teams need to store release records in an internal system if long-term auditing is required.

Each release should record:

| Field | Contents to store |
|---|---|
Deployment ID | UUID returned by Portal after upload |
Deployment name | Easily recognizable release name |
GAV/PURL | Coordinates of each component in the bundle |
Publishing type | `USER_MANAGED` or `AUTOMATIC` |
Final state | `PUBLISHED` or `FAILED` and timestamp |
Bundle | Final uploaded archive, per retention policy |
Validation result | Check results and error fields if any |
Integrity evidence | Checksums, signatures, and fingerprint of the verification key |
Approval | Reviewer and publish authorizer if applicable |
Post-publish check | Central URLs, download results, and consumer smoke test |

Never store tokens, private keys, or passphrases in release records. References to a secret manager and public key fingerprints can be stored, while secret credentials must be managed separately.

## 12. Self-check exercises

**Exercise 1.** The upload API returns HTTP `201` and a deployment ID. Is the artifact public yet?

**Answer:** No. That only indicates Portal accepted the bundle and created a deployment. You must monitor validation, then manually or automatically publish, and wait for the `PUBLISHED` state.

**Exercise 2.** Deployment is `VALIDATED` with `USER_MANAGED`. Can consumers resolve the artifact from Maven Central yet?

**Answer:** Not yet. The deployment passed validation yet awaits a user to Publish. Only after moving through `PUBLISHING` and reaching `PUBLISHED` should public paths be checked.

**Exercise 3.** A deployment is submitted with `AUTOMATIC` and validation succeeds. Must `VALIDATED` always appear for a user to click Publish?

**Answer:** No. With `AUTOMATIC`, Portal automatically transitions to publishing after validation; pipelines should not depend on manual intervention or a `VALIDATED` webhook.

**Exercise 4.** Deployment reports `FAILED` due to a missing signature. What should the team do?

**Answer:** Read the errors, save the deployment ID and evidence, fix the signing process to create a new bundle, and re-upload. If Sonatype support is needed, do not drop the FAILED deployment before submitting the request.

**Exercise 5.** Deployment reaches `PUBLISHED`, yet consumers cannot resolve the artifact. Can checks stop?

**Answer:** No. Check PURLs/GAVs, repository paths, synchronization, POM, and artifact downloadability; then test resolution from an independent Maven/Gradle consumer.

## 13. Standard operational workflow

1. **Prepare bundle.** Finalize POM, JAR, sources/Javadoc, signatures, and checksums as required.
2. **Upload.** Submit the bundle to Central Portal and save the deployment ID.
3. **Monitor validation.** Observe `PENDING` and `VALIDATING`; handle `FAILED` if it occurs.
4. **Review results.** At `VALIDATED`, check GAV, POM, artifacts, signatures, and checksums.
5. **Publish.** Choose Publish for `USER_MANAGED` or let Portal handle `AUTOMATIC`.
6. **Monitor synchronization.** Wait for `PUBLISHING` to finish and confirm `PUBLISHED`.
7. **Post-verify.** Download artifacts from Maven Central, verify checksums/signatures, and test resolution with a consumer.
8. **Archive record.** Record deployment ID, PURLs, bundle, validation, approval, and post-verification results.

## References

- [Sonatype — Central Publisher Portal API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish-ea/publish-ea-guide/)
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Deployment history cleanup](https://central.sonatype.org/faq/what-happened-to-my-deployments/)
- [Sonatype — Requirements for publishing](https://central.sonatype.org/publish/requirements/)

The key takeaway is that **uploading only creates a deployment; validation only confirms the bundle meets requirements; publishing is what delivers the artifact to Maven Central**. Track states accurately, post-verify downloaded contents, and store the deployment ID alongside release evidence so the process remains traceable long-term.
