# Reading Deployment Results and Saving Deployment IDs for Reconciliation

## 1. Why Save the Deployment ID?

When releasing a JVM library to Maven Central via **Central Publisher Portal**, every deployment bundle upload creates a **deployment** with a unique identifier. That identifier is the **deployment ID**, typically formatted as a UUID, for example:

~~~text
9590fb21-a026-4451-9722-a7216b258f4d
~~~

This is an illustrative ID. The deployment ID links build logs, the submitted bundle, validation/publish statuses, and published artifacts. When investigating a release, operators can use this ID to query status via the Publisher API or match against deployments in Portal.

**Never confuse deployment ID with GAV, Git commit, or deployment name.**

- **GAV** identifies the Maven artifact: `groupId:artifactId:version`.
- **Git commit/tag** identifies the built source code.
- **Deployment name** is a human-readable name set by the publisher for the submission.
- **Deployment ID** is the unique identifier returned by Portal for the deployment.

One GAV can appear across different build runs, whereas each upload gets its own deployment ID. Therefore, saving only the GAV or deployment name is insufficient to trace the exact upload reliably.

This lesson belongs to the **Publishing with Maven** chapter in the DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL module. Learners will read outputs from `central-publishing-maven-plugin`, track status with the Publisher API, and archive the ID alongside release metadata for future reconciliation.

### Learning Objectives

After this lesson, learners can:

1. Locate the deployment ID in logs of Maven Central Publishing Plugin.
2. Distinguish upload success, validation success, and publish completion.
3. Read Publisher API responses and explain each deployment state.
4. Query deployments by ID and handle non-terminal or failed states.
5. Save the deployment ID alongside GAV, commit, CI run, and bundle checksum as a release record.
6. Use the deployment ID to support audits, reconciliation, and support requests after Portal prunes old history.

## 2. At Which Step Does the Deployment ID Appear?

In Maven, `central-publishing-maven-plugin` creates a staging repository, prepares the bundle, uploads it to Portal, and receives the deployment ID. Plugin logs may look like:

~~~text
[INFO] Going to create .../central-bundle.zip
[INFO] Created bundle successfully .../central-bundle.zip
[INFO] Going to upload .../central-bundle.zip
[INFO] Uploaded bundle successfully, deployment name: telemetry-core-1.5.0, deploymentId: 9590fb21-a026-4451-9722-a7216b258f4d. Deployment will require manual publishing
[INFO] Waiting until Deployment 9590fb21-a026-4451-9722-a7216b258f4d is validated
[INFO] Deployment 9590fb21-a026-4451-9722-a7216b258f4d has been validated. To finish publishing visit https://central.sonatype.com/publishing/deployments
~~~

This is an illustrative log following the format published by Sonatype. The `deploymentId` value on the upload line is the identifier to save. The plugin may also print `deploymentName`, bundle path, and the awaited status.

### Configuring an Easy-to-Match Deployment Name

The plugin's default name is `Deployment`. Choose a meaningful name so operators can find it quickly in Portal:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <deploymentName>${project.artifactId}-${project.version}</deploymentName>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
    </configuration>
</plugin>
~~~

Version `0.12.0` is the version listed in current plugin documentation at the time of writing. When applying, check release notes and Maven compatibility for your project. You can include a CI run ID in the name if your organization has a convention, provided the name stays concise and contains no tokens or secrets.

`deploymentName` helps humans recognize a submission. **The deployment ID is the exact reconciliation key** for the Publisher API.

## 3. Reading mvn deploy Results Accurately

After configuring the plugin, run:

~~~bash
mvn clean deploy
~~~

The plugin runs build, staging, bundle creation, upload, and waits per `waitUntil`. Maven's final output must be interpreted together with the deployment state.

### Three Milestones to Distinguish

| Milestone | What happened | Does it mean the artifact is public on Central? |
| --- | --- | --- |
| **Uploaded** | Portal received the bundle and created a deployment | Not yet |
| **Validated** | Bundle passed validation | Not yet, if the deployment awaits manual publish |
| **Published** | Portal completed publishing to Maven Central | Yes; still run consumer checks afterward |

For example, the plugin's default configuration uses `autoPublish=false` and `waitUntil=validated`. When Maven reports `BUILD SUCCESS`, the deployment may have uploaded and passed validation, yet still be waiting for a user to click **Publish** in Portal. Never declare a release complete based solely on `BUILD SUCCESS`.

### Configuring waitUntil

The plugin supports these values:

| Value | Plugin waits until | Which errors appear in console output? |
| --- | --- | --- |
| `uploaded` | Bundle is uploaded to Central | Upload errors; validation must be checked separately |
| `validated` | Bundle is uploaded and validation finishes | Upload and validation errors |
| `published` | Bundle is uploaded, validated, and published | Upload, validation, or publish errors |

`waitUntil` defaults to `validated`. To use `waitUntil=published`, `autoPublish=true` must be enabled; the plugin will wait for publishing to finish:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <deploymentName>${project.artifactId}-${project.version}</deploymentName>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
~~~

Enable automatic publishing only when release policy permits. If a human must approve releases, keep manual mode and treat `VALIDATED` as awaiting approval, not released.

### Wait Duration and Timeouts

The plugin provides `waitMaxTime` and `waitPollingInterval`:

- `waitMaxTime` is the maximum time waiting for a state; default 1800 seconds.
- `waitPollingInterval` is the interval between checks; default 5 seconds.

If a job is cancelled or times out, **do not assume the deployment failed or was deleted**. Extract the deployment ID from saved logs and query current status via API/Portal.

## 4. Deployment States in Portal

The Publisher API returns the `deploymentState` field. States documented by Sonatype:

| State | Meaning | Next action |
| --- | --- | --- |
| `PENDING` | Bundle uploaded and awaiting validation service processing | Wait and query again |
| `VALIDATING` | Portal is validating the bundle | Wait for validation result |
| `VALIDATED` | Validation succeeded, awaiting user publish if using `USER_MANAGED` | Check release record and perform Publish per approval workflow |
| `PUBLISHING` | Deployment was published manually/automatically and is being pushed to Maven Central | Wait for terminal state |
| `PUBLISHED` | Deployment was successfully published to Maven Central | Save result and verify consumers |
| `FAILED` | Deployment encountered an error; response may include `errors` | Read errors, preserve ID and logs for investigation |

Not every state is terminal. `PENDING`, `VALIDATING`, and `PUBLISHING` indicate work is still underway. `VALIDATED` awaits publish in `USER_MANAGED` flows; only `PUBLISHED` confirms successful publication.

### State Model

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Upload bundle
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation failed
    VALIDATED --> PUBLISHING: Manual or automatic publish
    PUBLISHING --> PUBLISHED: Published successfully
    PUBLISHING --> FAILED: Publish failed
~~~

When state is `FAILED`, the API response may include error details. Save deployment error information in the release record or a controlled logging system; never include credentials or Authorization headers in records.

## 5. Querying Status via the Publisher API

After uploading, the API returns a deployment ID. Use that ID to call:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

The request requires a Portal user token in the HTTP header:

~~~http
Authorization: Bearer <BASE64(username:password)>
~~~

Tokens must be retrieved from a secret store. Never put real values into examples, source code, logs, or release docs.

Example response:

~~~json
{
  "deploymentId": "9590fb21-a026-4451-9722-a7216b258f4d",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

This is a hypothetical response. Key fields:

- `deploymentId`: identifier to save and use for future reconciliation.
- `deploymentName`: human-readable name of the deployment.
- `deploymentState`: current state.
- `purls`: list of Package URLs of components in the deployment.
- `errors`: additional error details when the deployment fails, if provided by the response.

A single deployment can contain multiple components, so save the entire PURL list rather than keeping only one representative GAV.

### Querying With curl Example

Suppose CI supplies the `CENTRAL_AUTH_HEADER` environment variable containing the Bearer header value:

~~~bash
DEPLOYMENT_ID="9590fb21-a026-4451-9722-a7216b258f4d"

curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: ${CENTRAL_AUTH_HEADER}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}" \
  | jq .
~~~

The UUID in the example is illustrative only. Never enable `curl -v` in jobs holding credentials because verbose output can log authentication headers. If `jq` is unavailable, save the raw JSON response to a release record file and parse it with an appropriate JSON tool.

## 6. When Is Manual Publishing Required?

If an upload uses `publishingType=USER_MANAGED` (the Publisher API default) or the Maven plugin sets `autoPublish=false`, the deployment can pause at `VALIDATED`.

Sequence:

1. Obtain the deployment ID from Maven logs or the upload response.
2. Call the status endpoint to confirm `deploymentState=VALIDATED`.
3. Verify deployment name, PURL/GAV, validation results, and bundle contents.
4. An authorized person opens Central Publisher Portal and selects Publish for the matching deployment ID/name.
5. Monitor through `PUBLISHING`, then `PUBLISHED`.
6. Update the release record with the final status and observation timestamp.

The Publisher API also supports publishing a `VALIDATED` deployment via:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

This action publishes the deployment. Call it only when the release is approved and targets the exact deployment to release; never use the publish endpoint as a test step.

If the deployment was submitted with `AUTOMATIC`, Portal continues publishing automatically after validation passes. Even then, verify the final state and save the deployment ID.

## 7. Saving the Deployment ID as a Release Record

Never leave the deployment ID solely inside the console output of a short-lived CI job. Logs can expire, rotate, or become inaccessible when an audit is needed. Save a **release record** with the release metadata.

Example JSON file:

~~~json
{
  "service": "DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL",
  "gav": [
    "com.example:telemetry-core:1.5.0"
  ],
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "9590fb21-a026-4451-9722-a7216b258f4d",
  "publishingType": "USER_MANAGED",
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-url-or-id>",
  "bundleFile": "central-bundle.zip",
  "bundleSha256": "<sha256-of-exact-uploaded-bundle>",
  "uploadedAt": "<UTC-timestamp>",
  "lastObservedState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

This is an illustrative template; replace placeholders with real release data. If the bundle contains multiple GAVs, include all of them in `gav` and save all `purls` from the status response.

### Fields to Archive

| Field | Reconciliation purpose |
| --- | --- |
| `deploymentId` | Key for querying deployment via API |
| `deploymentName` | Quick lookup in Portal UI |
| GAV/PURL | Identifies published components |
| `gitTag`, `gitCommit` | Pinpoints exact source code |
| CI run URL/ID | Traces back to logs, tests, and actor |
| Bundle filename and SHA-256 | Identifies the exact uploaded archive |
| Upload timestamp | Assists investigation once deployment history expires |
| `publishingType` | Indicates whether manual or automatic publish is used |
| `lastObservedState` and timestamp | Records latest confirmed state |
| PURL/central path | Links deployment to published packages |

**Never store** Portal username/password, Bearer tokens, private keys, or passphrases in release records. A deployment ID is not an authentication token, yet it still belongs in an access-controlled release record system with change history.

### Appropriate Storage Locations

- CI artifacts with retention long enough per release policy.
- Release manifests attached to GitHub/GitLab releases.
- Organizational change management or release registry systems.
- Audit storage with versioning and proper access controls.

Do not store it solely in a temporary runner workspace or a log file deleted once the job finishes.

## 8. Automatically Extracting the Deployment ID From Maven Logs

The plugin prints an upload line containing `deploymentId`. Pipelines can capture Maven logs, extract the UUID from that line, and write it into the release record. When automating, ensure:

1. Accept only a single deployment ID for one expected publish run.
2. Validate that the extracted string matches UUID format.
3. Record the ID alongside deployment name, GAV, and CI run.
4. If zero or multiple IDs are found, halt release record creation and require log inspection; never pick an arbitrary ID.
5. Keep raw logs in an access-controlled location without writing tokens or secrets into logs.

Example extraction with PowerShell after Maven writes logs to a file:

~~~powershell
$logText = Get-Content -LiteralPath ".\maven-publish.log" -Raw
$pattern = 'deploymentId:\s*([0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})'
$idMatches = [regex]::Matches($logText, $pattern)

if ($idMatches.Count -ne 1) {
    throw "Expected exactly one deployment ID in Maven publish log."
}

$deploymentId = $idMatches[0].Groups[1].Value
Write-Output "Deployment ID captured."
~~~

This snippet prints only a capture confirmation message, not authentication values. In real pipelines, write `$deploymentId` into a JSON release record along with GAV, commit, and CI run fields. If a multi-module run creates multiple deployments, create one record per ID rather than assuming only one exists.

You can generate a minimal record with PowerShell:

~~~powershell
$record = [ordered]@{
    gav = @("com.example:telemetry-core:1.5.0")
    deploymentName = "telemetry-core-1.5.0"
    deploymentId = $deploymentId
    gitTag = "v1.5.0"
    gitCommit = "<commit-sha>"
    ciRun = "<ci-run-url-or-id>"
    lastObservedState = "UPLOADED"
}

$record | ConvertTo-Json -Depth 5 |
    Set-Content -LiteralPath ".\deployment-record.json" -Encoding UTF8
~~~

Replace placeholders with pipeline values. After querying the API, update `lastObservedState` and append `purls` and `observedAt`; archive the JSON file as a CI artifact or release manifest per retention policy.

## 9. Reconciling Deployments via API Once the ID Is Saved

Once saved, the ID can be reused in scenarios such as:

- CI job was cancelled after upload and it is unknown whether Portal validated it.
- The publisher needs to confirm the deployment finished publishing after a manual action.
- Consumer tests report the artifact does not resolve and the team needs to check Portal state.
- Linking GAV to the bundle checksum, commit, and pipeline that produced the release.
- Auditors need proof of which release was submitted and its processing outcome.

Reconciliation workflow:

~~~mermaid
flowchart TD
    A["Release record containing deployment ID"] --> B["POST /publisher/status?id=..."]
    B --> C["Read deploymentState and PURLs"]
    C --> D{"State"}
    D -->|PENDING / VALIDATING| E["Wait and query again"]
    E --> B
    D -->|VALIDATED| F["Inspect and await Publish/approval"]
    F --> G["Publish per policy"]
    G --> B
    D -->|PUBLISHING| H["Wait for Portal completion"]
    H --> B
    D -->|PUBLISHED| I["Save final state, verify consumers"]
    D -->|FAILED| J["Save errors, logs, and investigate"]
~~~

On each query, update `lastObservedState` and `observedAt` in the release record. Do not overwrite past state history if the organization needs progress audits; store an event list containing timestamp, state, and error summary.

### If the Deployment ID Is Lost

Search in:

1. Archived CI logs.
2. Release records or artifact manifests.
3. The Deployments page of Central Publisher Portal, using deployment name and upload time to narrow results.
4. Publisher API deployments listing if a client uses the API and can match returned fields.

Never construct an ID from GAV or generate a random UUID. Deployment IDs are generated by Portal.

Sonatype automatically prunes deployment history older than **90 days** from the Portal list. If an old deployment must be looked up for auditing, Sonatype instructs contacting Central Support and providing the deployment ID; if the ID is gone, provide the deployment timestamp. This is why saving the ID and timestamp in an organizational record system immediately upon upload success is essential.

## 10. Handling Errors and Unusual Cases

| Scenario | Interpretation | Remediation |
| --- | --- | --- |
| Maven reports upload succeeded yet no `deploymentId` appears | Logs truncated, filtered out, or plugin output unsaved | Check full logs, Portal Deployments, and release run |
| `BUILD SUCCESS` yet status is only `VALIDATED` | Plugin waited until validation; manual publish is still pending | Check `autoPublish` and execute Publish after approval |
| CI times out while plugin is waiting | Job stopped waiting; deployment may still continue in Portal | Use saved deployment ID to query status |
| Status API returns `PENDING`/`VALIDATING` | Portal is processing | Wait a reasonable interval and query again |
| Status API returns `FAILED` | Validation or publish errored | Save `errors`, deployment ID, bundle checksum, and logs; do not drop deployment if support is needed |
| API returns 401 | Missing/wrong/expired token | Check Portal user token and secret store; never log tokens |
| API returns 403 | Account lacks permissions or namespace invalid | Check namespace permissions and publisher account |
| Status API returns 404 | Wrong ID, belongs to another account, or deployment history pruned | Check ID, account, timestamp; review history retention policy |
| Deployment `PUBLISHED` yet consumer cannot resolve | Possible propagation/index lag, wrong GAV, or repository config | Check PURL, central path, coordinates, and test an independent consumer |
| Multiple IDs in multi-module logs | Single build created multiple deployments or logs combined runs | Map each ID explicitly to its GAV, deployment name, and run |

### Do Not Drop FAILED Deployments When Support Is Needed

The Publisher API permits dropping deployments in `VALIDATED` or `FAILED` state. However, when requesting Sonatype support for a failed deployment, API documentation advises **not dropping that deployment**, because associated files can aid investigation.

Drop a deployment only after confirming no data is needed for support/auditing and the action is approved by an authorized person.

## 11. Practice Scenario: A Traceable Maven Release

A team prepares to release `com.example:telemetry-core:1.5.0` from Git tag `v1.5.0`.

1. CI checks out the exact tag and records the commit SHA.
2. Maven runs `clean deploy` with `central-publishing-maven-plugin`; `deploymentName` includes GAV and CI run.
3. The plugin prints the upload-success line with `deploymentId`. CI extracts the ID, validates UUID format, and writes it to the release record.
4. The plugin waits for `validated`; if validation passes and manual mode is configured, the release record logs `VALIDATED`.
5. The publisher inspects the deployment in Portal and clicks Publish.
6. CI or a post-verification job uses the deployment ID to call the Publisher API status endpoint until `PUBLISHED`.
7. The release record is updated to `PUBLISHED`, saving PURLs, confirmation timestamp, and CI URL.
8. An independent Maven/Gradle consumer resolves the GAV, runs API tests, and records verification results.

Example post-publish release record:

~~~json
{
  "gav": ["com.example:telemetry-core:1.5.0"],
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "9590fb21-a026-4451-9722-a7216b258f4d",
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-url-or-id>",
  "lastObservedState": "PUBLISHED",
  "observedAt": "<UTC-timestamp>",
  "purls": ["pkg:maven/com.example/telemetry-core@1.5.0"]
}
~~~

When an incident surfaces months later, the team can look up the release by GAV, pinpoint the source commit, open the CI run, retrieve the deployment ID, and request status/details from Sonatype. This record also distinguishes a failed upload from a successfully published release.

## 12. Self-Check Exercises

**Question 1.** Maven logs show `Uploaded bundle successfully` and `deploymentId`. What does this prove?

*Answer:* Portal received the bundle and created a deployment. It does not prove validation or publishing has completed.

**Question 2.** The plugin finishes with `BUILD SUCCESS`, `autoPublish=false`, `waitUntil=validated`. Is the release public yet?

*Answer:* No. The deployment passed validation and awaits manual Publish by a user.

**Question 3.** Which field in the status response indicates the current outcome?

*Answer:* `deploymentState`; read alongside `deploymentId`, `purls`, and `errors` if present.

**Question 4.** Why can GAV not substitute for deployment ID when querying status?

*Answer:* The status API accepts a deployment ID. GAV identifies a component; deployment ID identifies one specific upload.

**Question 5.** Why must deployment IDs be stored outside Portal?

*Answer:* Portal prunes deployment history older than 90 days. Saving the ID and upload timestamp supports later audits and traceability.

**Question 6.** A deployment has three PURLs. How many should the release record save?

*Answer:* Save all three PURLs mapped to their GAVs; do not save only a single representative component.

**Question 7.** When a deployment is FAILED and the team is opening a ticket with Sonatype, should the deployment be dropped immediately?

*Answer:* No. Keep the deployment so Sonatype can inspect associated files; drop only when confirmed unnecessary for support/audit.

## 13. Official References

- Sonatype Central — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — What Happened to My Deployments?: https://central.sonatype.org/faq/what-happened-to-my-deployments/
- Sonatype Central — Maven Central Publishing Plugin: https://central.sonatype.org/artifact/org.sonatype.central/central-publishing-maven-plugin/

**Key takeaway:** A deployment ID is issued by Portal when a bundle uploads successfully. The Maven plugin prints the ID in logs; Publisher API upload returns the ID, and the status endpoint uses that ID to retrieve `deploymentState`, PURLs, and errors. Save the ID alongside GAV, Git commit/tag, CI run, bundle checksum, and upload timestamp in a release record outside Portal. `BUILD SUCCESS` or `VALIDATED` does not mean a release is public; confirm completion only when the status is `PUBLISHED` and an independent consumer resolves the artifact.
