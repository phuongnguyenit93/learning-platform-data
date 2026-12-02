# Equating VALIDATED with PUBLISHED

## 1. Why is this a dangerous mistake?

In the Central Publisher Portal, the VALIDATED state means the bundle has passed validation checks. That state does not mean the artifact has been published on Maven Central. For a USER_MANAGED deployment, after validation succeeds, the deployment still waits for the publisher to explicitly click Publish in the Portal or call the Publisher API. After that action, the deployment transitions to PUBLISHING and only completes when it reaches PUBLISHED.

The mistake often appears in CI/CD: the pipeline runs `mvn deploy`, the plugin prints `BUILD SUCCESS`, and the release team assumes consumers can already download the version. However, the default Maven plugin configuration waits until VALIDATED. The build can finish successfully while the deployment is still waiting for manual Publish.

Consequences can include:

- Release notes announce the new version before the artifact is present on Maven Central.
- Downstream builds receive 404 when resolving the newly announced internal GAV.
- The pipeline marks the release as succeeded even though the deployment has not gone through the publish step.
- Jobs depending on the new version run too early and fail.
- Operators re-upload the bundle, creating duplicate deployments or making tracking difficult.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, it is essential to distinguish validation, publish, and consumer verification to avoid reporting false release status.

### Learning objectives

After this lesson, learners can:

1. Explain accurately the meaning of VALIDATED, PUBLISHING, and PUBLISHED.
2. Distinguish `publishingType` USER_MANAGED and AUTOMATIC.
3. Read Maven plugin logs to recognize that `BUILD SUCCESS` only confirms validation.
4. Query deployment state via the Publisher API or Portal UI.
5. Configure the Maven plugin to wait until PUBLISHED when automatic publishing is enabled.
6. Build a release gate that does not mark success before the Portal confirms publishing.
7. Verify the artifact from a consumer's perspective after PUBLISHED.

## 2. Deployment lifecycle on the Central Publisher Portal

A deployment goes through distinct states. Do not treat intermediate states as equivalent:

| State | Meaning | Can it be considered published to Maven Central? |
| --- | --- | --- |
| PENDING | Bundle has been uploaded and is waiting for the validation service | No |
| VALIDATING | Portal is running validation checks | No |
| VALIDATED | Validation passed; with USER_MANAGED, deployment awaits publisher clicking Publish | No |
| PUBLISHING | Published manually or automatically; Portal is syncing the artifact to Maven Central | Not yet |
| PUBLISHED | Artifact has been successfully uploaded to Maven Central | Yes |
| FAILED | Validation or publishing encountered errors; response may include errors | No |

Two points to remember:

- VALIDATED confirms the bundle meets Portal validation requirements.
- PUBLISHED confirms the publishing process to Maven Central has completed according to deployment state.

Typical flow:

~~~mermaid
flowchart TD
    A["Upload bundle"] --> B["PENDING"]
    B --> C["VALIDATING"]
    C --> D{"Validation passed?"}
    D -->|No| X["FAILED"]
    D -->|Yes: USER_MANAGED| E["VALIDATED"]
    E --> F["Publisher clicks Publish"]
    F --> G["PUBLISHING"]
    D -->|Yes: AUTOMATIC| G
    G --> H{"Publishing completed?"}
    H -->|No / error| X
    H -->|Yes| I["PUBLISHED"]
~~~

The AUTOMATIC flow transitions to publish automatically after validation passes. The USER_MANAGED flow stops at VALIDATED until an authorized person performs Publish. The Publisher API clearly documents these states and how to transition from VALIDATED to PUBLISHING. https://central.sonatype.org/publish/publish-portal-api/

## 3. What does VALIDATED confirm?

Portal validation checks the deployment bundle against Maven Central publishing requirements. Depending on artifact type, checks may include:

- The POM has required coordinates and metadata.
- Namespace and component comply with publishing rules.
- Valid Maven Repository Layout structure.
- Artifacts have required checksums and signatures.
- Required files such as sources/Javadoc are present.
- Version and release details meet policy.

If validation fails, the deployment transitions to FAILED and the Portal displays Validation Results with error details.

If validation succeeds, the Portal confirms the bundle is eligible to publish. Validation is not the operation of syncing the artifact to the public repository. With USER_MANAGED, the publisher must still choose Publish; with AUTOMATIC, the system starts the publish step automatically.

Therefore, VALIDATED is an entry quality gate for the release. It is not proof that consumers can already resolve the GAV from Maven Central.

## 4. A successful upload does not mean publishing succeeded either

The Publisher API accepts bundles via the endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

When the upload is accepted, the API returns HTTP 201 and a deployment ID. This ID is used to query status and perform appropriate publish/drop actions.

Example response:

~~~text
HTTP/2 201
28570f16-da32-4c14-bd2e-c1acc0782365
~~~

HTTP 201 here only confirms the deployment has been created from the uploaded bundle. It does not confirm validation has completed and certainly does not prove the artifact is PUBLISHED.

Store the deployment ID immediately after upload. Use that exact ID to query state until the deployment reaches a final state or FAILED. Do not use an identical deployment name to infer that two uploads are the same deployment.

## 5. Distinguishing USER_MANAGED and AUTOMATIC

The Publisher API supports two publishing types:

| publishingType | Behavior after upload | Who triggers publish? |
| --- | --- | --- |
| USER_MANAGED | Runs validation; when VALIDATED, waits for user | Publisher via Portal UI or Publisher API |
| AUTOMATIC | Runs validation; if passed, automatically proceeds to publish | Central Publisher Portal |

USER_MANAGED is the default if `publishingType` is not specified. This mode is suitable when human release approval is needed after validation, such as verifying PURLs, release manifests, or change management approvals.

AUTOMATIC is suitable for release pipelines that already have sufficient approvals and internal gates before upload. Regardless of the mode used, the pipeline must still check actual deployment state; do not infer PUBLISHED merely from selecting `publishingType`.

## 6. USER_MANAGED workflow: VALIDATED then Publish

For a workflow with human approvers:

1. Build artifacts and create the deployment bundle.
2. Upload the bundle with `publishingType` USER_MANAGED.
3. Save the deployment ID.
4. Wait for Portal validation to complete.
5. When state is VALIDATED, read Validation Results and confirm GAV/PURL.
6. An authorized person checks release evidence and clicks Publish.
7. Monitor the deployment transitioning to PUBLISHING.
8. Wait for state PUBLISHED.
9. Run consumer verification from Maven Central.
10. Only after all required gates pass, mark the release pipeline as succeeded.

In the Portal UI, the publisher opens the Deployments tab, selects the right deployment ID/name, checks status, and clicks Publish. The Publish button only appears when the deployment has passed validation and is ready to be released.

### Publishing with the Publisher API

For a USER_MANAGED deployment already in VALIDATED, you can send a POST to the endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Example:

~~~bash
curl --request POST \
  --header "Authorization: Bearer ${CENTRAL_TOKEN}" \
  "https://central.sonatype.com/api/v1/publisher/deployment/${DEPLOYMENT_ID}"
~~~

The token must be retrieved from a secret store or protected environment variable. Do not write real tokens into committed scripts, shell history, or CI logs.

The API accepts the publish action and the deployment transitions to PUBLISHING. HTTP 204 from this command only indicates that the publish request was accepted; you still need to poll status until PUBLISHED.

## 7. AUTOMATIC workflow: validation automatically transitions to publish

With `publishingType` AUTOMATIC, or Maven plugin configuration `autoPublish=true`:

1. Upload the bundle.
2. Portal runs validation.
3. If validation passes, Portal automatically initiates publishing.
4. Deployment transitions to PUBLISHING.
5. Portal syncs the artifact to Maven Central.
6. Deployment reaches PUBLISHED or FAILED.

There is no manual Publish click step in this flow. Even so, the CI job needs to track state up to PUBLISHED if the release contract requires confirming publication completion.

If the job finishes at VALIDATED because it only waited for validation, automatic publishing may still be running on the Portal side. This is another reason why `BUILD SUCCESS` alone is not enough to conclude the release is finished.

## 8. Common mistake with Maven central-publishing-maven-plugin

According to Sonatype documentation, the plugin's default configuration is:

- `autoPublish` defaults to `false`.
- `waitUntil` defaults to `validated`.

Therefore, `mvn deploy` can upload the bundle, wait for validation, print a message that the deployment is VALIDATED, and finish with `BUILD SUCCESS`. Sonatype's sample log even directs users to visit Deployments to finish publishing manually.

Manual configuration example:

~~~xml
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
~~~

With this configuration, `BUILD SUCCESS` means the plugin reached its configured wait state of VALIDATED. The publisher must still perform Publish.

### Configuring automatic and waiting until PUBLISHED

If CI is allowed to publish automatically, configure:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>true</autoPublish>
        <waitUntil>published</waitUntil>
    </configuration>
</plugin>
~~~

The two options have different roles:

- `autoPublish=true` tells the Portal to publish automatically after validation passes.
- `waitUntil=published` tells the Maven plugin to keep waiting until the deployment is published successfully.

`waitUntil=published` requires automatic publishing to be enabled. Do not use this configuration as a wait mechanism in place of the USER_MANAGED approval step. If manual approval is needed, keep the USER_MANAGED flow and perform Publish in a separate step.

## 9. Understanding waitUntil values properly

The Maven plugin supports these values:

| waitUntil | Plugin waits until | Errors reflected in command result |
| --- | --- | --- |
| uploaded | Bundle is uploaded to Portal | Upload errors; validation must be checked separately |
| validated | Bundle is uploaded and validation passes | Upload and validation errors |
| published | Bundle is uploaded, validation passes, and publishing completes | Upload, validation, and publish errors |

The default value is `validated`. Therefore, merely seeing the Maven command finish waiting does not tell you the final Portal state unless the configuration is read alongside the log.

Some combined configurations:

| autoPublish | waitUntil | Result to understand |
| --- | --- | --- |
| false | validated | Stops after validation; awaits manual Publish |
| true | validated | Automatically triggers publish after validation, but Maven command may finish before publishing completes |
| true | published | Waits until Portal confirms PUBLISHED |
| false | published | Invalid for this goal because waiting for published requires automatic publishing |

The current plugin also has a maximum wait limit and polling interval. If the timeout expires before the Portal reaches the requested state, the job may fail/timeout even while the deployment is still processing. In that case, use the deployment ID to continue polling; do not re-upload merely because the runner stopped waiting.

Plugin configuration documentation: https://central.sonatype.org/publish/publish-portal-maven/

## 10. Reading logs to spot an assumed BUILD SUCCESS

Example log under default configuration:

~~~text
[INFO] Uploaded bundle successfully, deployment name: Deployment,
       deploymentId: 9590fb21-a026-4451-9722-a7216b258f4d.
       Deployment will require manual publishing
[INFO] Waiting until Deployment 9590fb21-a026-4451-9722-a7216b258f4d is validated
[INFO] Deployment 9590fb21-a026-4451-9722-a7216b258f4d has been validated.
       To finish publishing visit https://central.sonatype.com/publishing/deployments
[INFO] BUILD SUCCESS
~~~

Read in order:

1. Bundle upload succeeds and Portal issues a deployment ID.
2. Plugin waits for VALIDATED.
3. Portal reports validation passed.
4. Log explicitly states the deployment requires manual publishing.
5. `BUILD SUCCESS` is only the Maven lifecycle outcome under the active configuration.

If the log contains `Deployment will require manual publishing` or `To finish publishing visit...`, the release has not been published yet. That deployment must be Published and awaited until PUBLISHED.

Do not just search for the string `BUILD SUCCESS` in logs. Check the deployment ID, `waitUntil`, and Portal status lines.

## 11. Querying status with the Publisher API

After upload, use the deployment ID to query:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Example:

~~~bash
curl --request POST \
  --header "Authorization: Bearer ${CENTRAL_TOKEN}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}"
~~~

Sample response:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

The verification job must:

- Compare `deploymentId` with the ID received from the current upload.
- Confirm `deploymentName` matches the expected release.
- Confirm PURL/GAV matches the component list.
- Read `deploymentState` from the response.
- Proceed to the next gate only when state is PUBLISHED.
- If state is FAILED, save errors and halt the release.

Example logic:

~~~text
if deploymentState == PUBLISHED:
    continue_to_consumer_verification()
elif deploymentState == FAILED:
    fail_release_and_archive_errors()
else:
    keep_waiting_with_bounded_polling()
~~~

Do not mark success when state is PENDING, VALIDATING, VALIDATED, or PUBLISHING.

## 12. Do not use webhooks as the sole proof

Central Publisher Portal provides webhooks to notify deployment state. Webhooks are useful to wake jobs or notify release teams, but they have limitations explicitly documented by Sonatype:

- VALIDATED notifications are not sent when the Maven plugin enables `autoPublish`.
- PUBLISHED notifications may be sent multiple times or may not be sent depending on publish conditions.

Therefore:

1. Use webhooks as a signal that a change occurred.
2. Extract the deployment ID from the payload.
3. Query the Publisher API status for that exact ID.
4. Only update status from the confirmed API response.
5. Handle duplicate webhooks idempotently.
6. Have fallback polling/reconciliation in case a webhook is missed.

An HTTP 200 webhook only proves the webhook receiver processed the request; it does not replace verifying deployment state.

## 13. VALIDATED can be used for pre-publish testing, not as a public release

The Portal supports downloading the contents of a VALIDATED deployment via the Publisher API so publishers can test before publishing:

~~~text
/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>
~~~

This is useful when CI creates a release candidate and the team wants to test locally:

- Consumer tests resolving the POM/JAR from the specific deployment.
- Checking BOMs, parent POMs, and the dependency graph.
- Running compile/tests against the upcoming version.
- Confirming classifiers and metadata before clicking Publish.

Artifacts fetched from the deployment download endpoint are contents of a deployment awaiting publish. It does not mean the component has appeared on the Maven Central public repository.

After publishing, you still need to re-verify using the public repository URL and a clean consumer cache.

## 14. Post-PUBLISHED verification with an independent consumer

PUBLISHED confirms the Portal successfully uploaded the deployment to Maven Central. To verify practical usability, run an independent consumer project.

Example Maven consumer declaring:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.5.0</version>
</dependency>
~~~

Run with a fresh local repository on Linux/macOS:

~~~bash
VERIFY_REPO="$(mktemp -d)"
mvn -B -U -Dmaven.repo.local="$VERIFY_REPO" clean verify
~~~

On Windows PowerShell:

~~~powershell
$verifyRepo = Join-Path $env:TEMP ("m2-central-" + [guid]::NewGuid().ToString("N"))
mvn -B "-Dmaven.repo.local=$verifyRepo" -U clean verify
~~~

The consumer test must be in a separate project, not in the same Maven Reactor, and must not have previously run `mvn install` on the producer artifact. Otherwise, Maven may resolve from the local repository instead of Central.

With Gradle, use a consumer project declaring `mavenCentral()` and the published GAV dependency; set `GRADLE_USER_HOME` to a new directory to avoid old caches.

If Central Search does not display it immediately, check the POM/JAR files via the direct repository URL and API status first. Search indexing and file download availability are two different checks.

## 15. Defining a release success contract for CI/CD

Do not use a single condition like Maven command exit code equals 0. Define explicit gates:

| Gate | Evidence |
| --- | --- |
| Source approved | Protected tag, commit SHA, and CI run |
| Build/test | Compile, unit/integration tests, and quality checks |
| Bundle ready | GAV, POM, signatures, checksums, and archive verified |
| Upload accepted | Deployment ID returned by Portal |
| Validation passed | API state is VALIDATED or Portal shows validation succeeded |
| Publish completed | API state is PUBLISHED |
| Consumer verified | Independent consumer resolves and tests artifact from Maven Central |
| Release record | Stores deployment ID, PURL/GAV, commit, checksums, and results |

Suggested internal states:

| State | Meaning |
| --- | --- |
| BUILD_SUCCEEDED | Build/tests passed |
| UPLOADED | Portal received bundle and returned deployment ID |
| VALIDATED | Portal validation passed |
| WAITING_FOR_APPROVAL | Waiting for an authorized person to Publish |
| PUBLISHING | Portal is syncing the release |
| PUBLISHED | Portal confirmed publication to Maven Central |
| CONSUMER_VERIFIED | Consumer test passed |
| RELEASE_SUCCEEDED | All required gates passed |
| FAILED | A required gate failed |

With USER_MANAGED, the pipeline can intentionally pause at WAITING_FOR_APPROVAL and resume after an approver clicks Publish. Do not attach the `RELEASE_SUCCEEDED` state to the upload/validation job.

## 16. Handling timeouts and retries without creating duplicate deployments

If the Maven plugin times out while the Portal is still PUBLISHING:

1. Save the deployment ID from the log.
2. Query the Publisher API using that ID.
3. If state is still PUBLISHING, continue bounded polling.
4. If state is PUBLISHED, proceed to consumer verification.
5. If state is FAILED, save errors and address the root cause.
6. Only upload a new deployment when the bundle needs fixing or a new release is created.

If the upload request times out before receiving a deployment ID, check Portal Deployments by deployment name, GAV, and upload timestamp before resending. Do not blindly retry uploads, as that can create multiple deployments for the same release.

Webhooks may be duplicated or missing; therefore, resume jobs must be idempotent. The same deployment ID and state must not trigger multiple Publish actions or duplicate release records.

## 17. Common misconceptions and fixes

| Misconception | Why it is wrong | Fix |
| --- | --- | --- |
| BUILD SUCCESS means published | Maven plugin defaults to waiting for VALIDATED | Check `waitUntil` and API state |
| HTTP 201 upload means public | 201 only returns a deployment ID | Poll until PUBLISHED |
| VALIDATED is PUBLISHED | Validation and publish are two separate stages | Perform Publish or use AUTOMATIC |
| PUBLISHING is finished | Portal is still syncing to Central | Wait for PUBLISHED |
| `autoPublish=true` guarantees Maven waits until the end | Plugin still defaults to `waitUntil=validated` | Also set `waitUntil=published` |
| `waitUntil=published` works with manual approval | This value requires automatic publishing | Keep USER_MANAGED and create a separate approval/publish job |
| PUBLISHED webhook is sole proof | Webhooks can be duplicated or missed | Confirm via Publisher API |
| Artifact not in Search yet means publish failed | Search indexing and repository availability differ | Check API state and direct POM/JAR URLs |
| Local consumer resolves successfully means Central has the file | Local Maven/Gradle cache may contain the artifact | Test with a clean cache from an independent consumer project |
| Runner timed out so immediately re-upload | Previous deployment may still be publishing | Resume by deployment ID |

## 18. Self-check exercises

**Question 1.** The Portal shows VALIDATED. Can any consumer download the artifact from Maven Central yet?

*Answer:* Not necessarily. VALIDATED only confirms validation passed; USER_MANAGED still requires clicking Publish and waiting for PUBLISHED.

**Question 2.** Maven finishes with `BUILD SUCCESS` and the log says "Deployment has been validated". Is the release finished?

*Answer:* No. Check `waitUntil` configuration and deployment state; this log usually indicates Maven only waited until VALIDATED.

**Question 3.** How does USER_MANAGED differ from AUTOMATIC?

*Answer:* USER_MANAGED waits for the publisher to trigger Publish after validation; AUTOMATIC automatically proceeds to publish if validation passes.

**Question 4.** Which configuration makes the Maven plugin wait until PUBLISHED?

*Answer:* Enable `autoPublish=true` and set `waitUntil=published`.

**Question 5.** The publish API returns HTTP 204. Can you immediately mark PUBLISHED?

*Answer:* No. HTTP 204 confirms the publish request was accepted; you must poll status until PUBLISHED.

**Question 6.** What does PUBLISHING mean?

*Answer:* The deployment has had publishing triggered and is being synced to Maven Central; it is not yet the final state.

**Question 7.** The webhook did not send a PUBLISHED event. Could the deployment still have been published?

*Answer:* Yes. Webhooks can be missed; query the Publisher API by deployment ID.

**Question 8.** Why is a consumer test needed after PUBLISHED?

*Answer:* To confirm an independent project can download the POM/JAR and use the dependency from Maven Central without relying on the producer's cache.

## 19. Official References

- Sonatype Central — Publisher API (deployment states, manual Publish): https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Maven Plugin (`autoPublish`, `waitUntil`, default behavior): https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Publisher Portal Guide (validation, Publish action, webhooks): https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype Central — Manually Testing a Deployment Bundle: https://central.sonatype.org/publish/publish-portal-api/#manually-testing-a-deployment-bundle
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- Sonatype Central — What Happened to My Deployments? (deployment history cleanup): https://central.sonatype.org/faq/what-happened-to-my-deployments/

**Key takeaway:** VALIDATED only means validation passed. USER_MANAGED still requires Publish; AUTOMATIC publishes after validation, yet the pipeline still needs to wait for the final state. PUBLISHING is not finished; only PUBLISHED confirms the Portal has published the artifact to Maven Central. Afterward, an independent consumer test confirms the release can be used as intended.
