# Waiting for the Appropriate State so Pipelines Do Not Report Success Too Early

A `mvn deploy` command can finish with `BUILD SUCCESS` while the artifact has still not been publicly released to Maven Central. With Central Publisher Portal, bundle upload, validation, and publish are separate stages. If a pipeline waits only until the bundle is uploaded or validated, the job's success certifies progress only up to that milestone.

To report release status accurately, select a `waitUntil` matching your publish mode, understand each deployment state's meaning, and treat timeouts as an inconclusive outcome. This lesson belongs to the **Publishing with Maven** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL` module, focusing on coordinating `autoPublish`, `waitUntil`, wait durations, and post-publish verification.

## 1. Distinguishing Build Success From Publication Success

When Maven runs through Central Publishing Maven Plugin, there are several distinct completion milestones:

- Maven build/test/package finishes.
- The plugin builds the bundle and uploads it successfully.
- Central Portal validates the bundle and confirms validity.
- The deployment is published.
- The artifact is downloadable from the public repository and usable by consumers.

These are not a single state. Each milestone answers a different question:

| Milestone | What has been confirmed | What cannot yet be concluded |
| --- | --- | --- |
| Build succeeded | Goals/lifecycles ran with no build-level errors. | Whether the bundle was uploaded or published. |
| Upload succeeded | Portal accepted the bundle and returned a deployment ID. | Whether the bundle is valid or public. |
| Validation succeeded | Bundle passed Portal's checks. | Whether the deployment is published if mode is manual. |
| Publish succeeded | Portal pushed the deployment to Maven Central. | Whether all search indexes/mirrors updated instantly or project consumers have zero issues. |
| Consumer test succeeded | An independent project downloaded and used the artifact in the tested environment. | Compatibility across every OS, JDK, and configuration. |

In pipelines, stage names and reported statuses must reflect the exact milestone reached. For example, a job completing after validation should report "Validated – waiting for publish approval," never "Released" or "Published."

## 2. Central Portal Deployment Lifecycle

After upload, Portal processes deployments through these states:

| State | Meaning | Is it a terminal state? |
| --- | --- | --- |
| `PENDING` | Bundle received and awaiting validation. | No. |
| `VALIDATING` | Portal is checking the bundle. | No. |
| `VALIDATED` | Bundle passed validation and awaits user publish if using manual mode. | Not published yet. |
| `PUBLISHING` | Deployment was accepted for publish and is being distributed to Maven Central. | No. |
| `PUBLISHED` | Deployment was pushed to Maven Central successfully. | Yes, for the deployment's publication state. |
| `FAILED` | Upload, validation, or publishing failed; Portal provides additional error details. | Yes, requires error remediation. |

Typical state flow:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Upload accepted
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation failed
    VALIDATED --> PUBLISHING: Manual Publish / Auto Publish
    PUBLISHING --> PUBLISHED: Distribution completed
    PUBLISHING --> FAILED: Publishing failed
    FAILED --> [*]
    PUBLISHED --> [*]
```

Two points to remember:

- `VALIDATED` means the bundle passed validation. Under `USER_MANAGED`, an authorized user still must enter Portal and click Publish.
- Only `PUBLISHED` confirms Portal released the deployment to Maven Central.

Never treat `PENDING`, `VALIDATING`, or `PUBLISHING` as final success. These are in-progress states; pipelines must keep waiting or hand off per policy rather than finishing with a "release complete" message.

## 3. Three Options for waitUntil

Central Publishing Maven Plugin supports three `waitUntil` values:

| Value | How far does the plugin wait? | Which errors surface in Maven output? |
| --- | --- | --- |
| `uploaded` | Bundle uploaded to Central URL. | Upload errors only; validation errors must be checked separately in Portal. |
| `validated` | Bundle uploaded and validation completed. | Upload and validation errors. |
| `published` | Bundle uploaded, validation passed, and publish succeeded. | Upload, validation, or publishing errors. |

The default is:

```xml
<waitUntil>validated</waitUntil>
```

Hence, the default configuration suffices to confirm bundle validity prior to manual publishing, yet **does not confirm the deployment is public**.

### When to Use uploaded?

Use `uploaded` when you only need to know Portal accepted the bundle and another system will monitor subsequent stages. This is the earliest wait level; if Portal rejects the bundle during validation, the Maven job may have already exited without reflecting that failure.

Do not use `uploaded` as the sole criterion for marking a release successful. If an organization chooses this level for asynchronous pipelines, an independent deployment-monitoring step must track validation and publish.

### When to Use validated?

Use `validated` when Portal must confirm the bundle meets requirements before moving to an approval step. This is the default choice and usually pairs with manual publishing workflows.

Job output at this milestone should be interpreted as:

```text
Upload: successful
Validation: passed
Publication: awaiting manual approval
```

### When to Use published?

Use `published` when the pipeline must wait until Portal confirms the deployment is released. This value requires `autoPublish=true`; otherwise, deployments can stop at `VALIDATED` and never reach `PUBLISHED` without human intervention.

## 4. Combining autoPublish and waitUntil Correctly

These two settings control two different things:

- `autoPublish` decides whether Portal auto-publishes after validation passes or waits for user confirmation.
- `waitUntil` decides which state the Maven job waits for before exiting.

Combination matrix:

| autoPublish | waitUntil | Behavior | Can pipeline conclude Published on success? |
| --- | --- | --- | --- |
| `false` | `uploaded` | Waits for upload; validation and publish remain ahead. | No. |
| `false` | `validated` | Waits for validation; manual Publish action still required afterward. | No. |
| `false` | `published` | Invalid: automatic publish is off so the deployment will not advance to the waited state on its own. | No. |
| `true` | `uploaded` | Waits for upload and may exit while validation/publish continues. | No. |
| `true` | `validated` | Waits for validation; auto-publish may continue after this point. | No. |
| `true` | `published` | Waits for upload, validation, and automatic publish to finish. | Yes, if the plugin finishes successfully at this state. |

### Manual Publish Workflow

Configuration:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>false</autoPublish>
    <waitUntil>validated</waitUntil>
</configuration>
```

Pipeline workflow:

1. Run `mvn deploy` and wait for validation.
2. Record deployment ID, deployment name, and validation results.
3. Mark the stage `VALIDATED`, not `PUBLISHED`.
4. Have an authorized person inspect the deployment in Portal and click Publish.
5. A separate monitoring step polls the deployment until `PUBLISHED` or `FAILED`.
6. Only upon reaching `PUBLISHED`, update the release record to Published and run consumer verification.

This approach suits workflows requiring human bundle approval before publication.

### Automatic Publish Workflow

Configuration:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
```

After validation passes, Portal automatically moves the deployment to publishing. The plugin keeps waiting until `PUBLISHED`; if upload, validation, or publish fails, Maven output reflects the error.

Enable automatic publishing only when pre-release controls pass: approved source/tag, prepared bundle, complete POM/signatures, valid namespace and permissions, protected secrets, and team acceptance of auto-release after validation.

## 5. Why Can BUILD SUCCESS Report Too Early?

Several common setups easily produce false conclusions:

| Configuration or practice | Why it can report early? | Correct interpretation |
| --- | --- | --- |
| Using default `waitUntil=validated` while naming the job "Publish release" | Job finishes at validation; manual publish has not occurred. | Rename stage to "Upload and validate" or add a publish step. |
| Using `waitUntil=uploaded` | Plugin does not wait for validation; validation errors may not surface yet. | Poll status and handle validation separately. |
| Setting `autoPublish=true` while keeping `waitUntil=validated` | Maven can exit right after validation passes while publishing still runs. | Use `waitUntil=published` if the job must confirm final publication. |
| Manual publish with no accountable owner to click Publish | Deployment sits in `VALIDATED` indefinitely until acted on. | Assign an approval owner and explicit tracking step. |
| Checking only the HTTP upload response | HTTP response confirms upload/deployment ID, not validation/publish. | Poll deployment state. |
| Job times out and blindly re-runs `mvn deploy` | Previous run may have created a deployment still processing. | Query deployment ID before retrying; avoid duplicate releases. |
| Checking only Maven Central Search | Search index updates on a different schedule from repository artifact serving. | After `PUBLISHED`, check direct artifact URLs and consumer resolution. |

**BUILD SUCCESS is meaningful only within the scope of steps the command awaited and checked.** Read `autoPublish`, `waitUntil`, and plugin logs before concluding a release is complete.

## 6. Configuring Wait Timeouts and Polling Intervals

The plugin provides two related options:

| Option | Default | Documentation constraint | Meaning |
| --- | --- | --- | --- |
| `waitMaxTime` | 1800 seconds (30 minutes) | Cannot be less than 1800 seconds. | Maximum duration the plugin waits for `waitUntil` state. |
| `waitPollingInterval` | 5 seconds | Cannot be less than 5 seconds. | Interval between plugin status checks. |

Example configuration:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
    <waitMaxTime>3600</waitMaxTime>
    <waitPollingInterval>10</waitPollingInterval>
</configuration>
```

This example waits up to 60 minutes, polling every 10 seconds. Choose durations based on project SLAs and release history; never lower the polling interval below plugin minimums just for faster feedback.

### Timeout Does Not Mean Deployment FAILED

If the plugin's wait duration expires before the deployment reaches the target state, the pipeline lacks proof of the final state. This differs from `FAILED` returned by Portal.

On timeout:

1. Keep pipeline status as `WAIT_TIMEOUT` or `PUBLICATION_NOT_CONFIRMED`.
2. Record the deployment ID if logs already printed it.
3. Query current status in Portal or the Publisher API.
4. If still `PENDING`, `VALIDATING`, or `PUBLISHING`, keep monitoring per policy.
5. If `VALIDATED` in manual mode, hand off to the approval step.
6. If `FAILED`, read detailed errors and fix the root cause.
7. If `PUBLISHED`, update the release record even though the initial wait command timed out, and preserve evidence.

Never automatically re-run the entire `mvn deploy` merely due to a client timeout. The earlier upload may have been accepted by Portal and processed asynchronously. Check deployment ID/status before deciding to retry.

## 7. Tracking Status via Central Publisher API

When separating wait time from the Maven command, the Publisher API can query deployment state. The status endpoint uses **POST** with query parameter `id`:

```text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <base64(username:password)>
```

The token username/password pair is joined with a colon and Base64-encoded per Sonatype guidance. Base64 is not encryption; never print headers or token values to logs.

Example querying a known deployment:

```bash
curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID"
```

The response may contain:

```json
{
  "deploymentId": "12345678-1234-1234-1234-123456789abc",
  "deploymentName": "com.acme:retry-client:1.6.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme/retry-client@1.6.0"
  ]
}
```

This payload only illustrates response structure. In practice, save the deployment ID returned at upload and check `deploymentState`. When state is `FAILED`, also inspect the `errors` field to identify the cause.

### Bounded Polling Example

A separate tracking job can poll a deployment ID after manual approval or when the main pipeline runs asynchronously. The Bash example below illustrates stopping on `PUBLISHED`, `FAILED`, or timeout:

```bash
set +x

attempt=0
max_attempts=360

while [ "$attempt" -lt "$max_attempts" ]; do
  response="$(curl --silent --show-error --fail \
    --request POST \
    --header "Authorization: Bearer $CENTRAL_AUTH" \
    "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID")"

  state="$(printf '%s' "$response" | jq -r '.deploymentState // "UNKNOWN"')"
  printf 'Deployment state: %s\n' "$state"

  case "$state" in
    PUBLISHED)
      echo "Publication completed"
      exit 0
      ;;
    FAILED)
      printf '%s\n' "$response" | jq -c '.errors // []'
      exit 1
      ;;
    PENDING|VALIDATING|VALIDATED|PUBLISHING)
      ;;
    *)
      echo "Unknown deployment state"
      exit 2
      ;;
  esac

  attempt=$((attempt + 1))
  sleep 10
done

echo "Timed out waiting for publication; deployment state is not confirmed"
exit 3
```

With a 10-second interval and 360 checks, this example waits roughly up to one hour. The script requires `curl`, `jq`, and securely supplied `CENTRAL_AUTH` and `CENTRAL_DEPLOYMENT_ID` variables. In real pipelines, handle retries for transient network/HTTP errors, distinguish auth errors from timeouts, and avoid printing responses containing non-public details.

The script returns distinct exit codes for `FAILED`, unknown states, and timeouts. This lets CI distinguish failed publications from inconclusive publications. Never treat every state other than `PUBLISHED` as a terminal error; in-progress states must continue being tracked.

## 8. Designing a Pipeline for Manual Approval

With manual publishing, a Maven job can finish at `VALIDATED`, followed by an approval gate and downstream tracking step. It can be organized as follows:

```mermaid
flowchart TD
    A[Build, test, and sign bundle] --> B[mvn deploy: waitUntil validated]
    B --> C{Portal state}
    C -- FAILED --> D[Fail release and investigate]
    C -- VALIDATED --> E[Manual approval]
    E -- Rejected --> F[Drop deployment or halt per policy]
    E -- Approved --> G[Authorized user publishes in Portal]
    G --> H[Poll status API]
    H --> I{State}
    I -- PUBLISHING --> H
    I -- PUBLISHED --> J[Mark release complete]
    I -- FAILED --> D
```

Responsibilities should be separated:

- **Maven job:** build, test, sign, upload, and wait for validation.
- **Approver:** review deployment and approve publishing.
- **Portal publisher:** account authorized to execute Publish.
- **Status monitor:** poll status until `PUBLISHED` or `FAILED`.
- **Release recorder:** record version, deployment ID, status, and final evidence.

Never bind manual Publish actions to an unaccountable bot account. If calling the API to publish, design permissions, approvals, and auditing per Portal documentation; calling the publish API is an actual release action, not a status check.

## 9. Designing a Pipeline for Automatic Publish

If the team chooses auto-publish, the pipeline can await the entire cycle in one job:

```mermaid
flowchart TD
    A[Approved release tag] --> B[Build and test]
    B --> C[Verify POM, sources, Javadoc, signatures]
    C --> D[mvn deploy: autoPublish=true, waitUntil=published]
    D --> E{Maven result}
    E -- Success --> F[Confirm PUBLISHED and save deployment ID]
    E -- Failure --> G[Read Portal errors and remediate]
    F --> H[Consumer smoke test]
    H --> I{Artifact resolves and test passes?}
    I -- Yes --> J[Mark release complete]
    I -- No --> K[Incident/compatibility investigation]
```

Configuration:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>true</autoPublish>
        <waitUntil>published</waitUntil>
        <waitMaxTime>3600</waitMaxTime>
        <waitPollingInterval>10</waitPollingInterval>
    </configuration>
</plugin>
```

If Maven returns success after waiting for `published`, the deployment reached Portal's final state according to the plugin. Even so, the team should run a consumer smoke test and archive results. Short retries may be needed if public repository URLs do not respond immediately after Portal reports PUBLISHED; those retries verify distribution availability, never re-uploading the bundle.

## 10. Verifying Artifacts After PUBLISHED Status

`PUBLISHED` indicates Portal pushed the deployment to Maven Central. A subsequent step should check URLs per Maven Repository Layout:

```text
https://repo.maven.apache.org/maven2/com/acme/retry-client/1.6.0/retry-client-1.6.0.pom
https://repo.maven.apache.org/maven2/com/acme/retry-client/1.6.0/retry-client-1.6.0.jar
```

These are illustrative URLs for GAV `com.acme:retry-client:1.6.0`. You can check with:

```bash
curl --fail --silent --show-error --output /dev/null \
  --write-out '%{http_code}\n' \
  https://repo.maven.apache.org/maven2/com/acme/retry-client/1.6.0/retry-client-1.6.0.pom
```

If not immediately reachable, retry with bounded backoff. Never treat Central Search results as the sole gate because the search index and direct artifact downloads can update at different times.

Once POM/JAR are downloadable, create an independent consumer using the release GAV and run `mvn verify` or the Gradle equivalent. The consumer test must confirm transitive dependencies resolve, APIs compile, and runtime smoke tests pass. This verifies users can consume the release in a real environment.

## 11. Common Issues and How to Respond

| Symptom | Interpretation | Action |
| --- | --- | --- |
| `BUILD SUCCESS`, state `VALIDATED` | Bundle passed validation; manual publish has not occurred. | Perform approval and Publish; keep polling to PUBLISHED. |
| `BUILD SUCCESS`, state `PENDING`/no terminal state | Pipeline awaited upload only or failed to track the deployment properly. | Look up deployment ID and continue polling; do not mark release complete. |
| `FAILED` during validation | Bundle failed requirements. | Read Portal errors, fix bundle, and create a new deployment per version/release plan. |
| `FAILED` during publishing | Portal hit a distribution error. | Retain deployment ID, check errors and Portal status; do not blindly re-upload immediately. |
| Plugin times out while Portal is `PUBLISHING` | Client wait window expired; deployment still running. | Track current deployment; mark complete only when PUBLISHED. |
| `waitUntil=published` yet deployment stops at `VALIDATED` | `autoPublish` may be off or publish mode mismatched. | Check `autoPublish=true` and Portal config. |
| `waitUntil=uploaded` yet Portal reports validation fail | Wait level checked upload only. | Switch to `validated` or poll status API after upload. |
| API returns `401` | Wrong/expired/revoked token or malformed header. | Check user token and Bearer header construction; never log secrets. |
| API returns `403` | Account authenticated yet lacks operation/namespace rights. | Check namespace permissions and account. |
| Artifact not downloadable despite `PUBLISHED` state | Public repository may need propagation time or URL/GAV was computed wrongly. | Check direct URL, bounded retries, and deployment PURLs. |
| Job retry creates duplicate deployment | Pipeline did not query prior deployment after timeout. | Store deployment ID and check status before retrying. |

Whenever a wait fails, preserve the deployment ID and last observed status. This data is essential to avoid duplicate uploads and helps distinguish Maven client errors from Portal processing errors.

## 12. Practice Exercise: Choosing Wait Milestones for Each Release Policy

A team has two pipelines:

- **Pipeline A:** releases an organizational library to Maven Central with manual approval. A manager must review the deployment before Publish.
- **Pipeline B:** releases a public library from an approved tag, all automated checks passed, and the organization permits auto-publish.

Initial configuration of both:

```xml
<autoPublish>false</autoPublish>
<waitUntil>validated</waitUntil>
```

One run of Pipeline A ends with `BUILD SUCCESS` and Portal shows `VALIDATED`. Pipeline B also ends with `BUILD SUCCESS` and Portal shows `VALIDATED`, yet the team wants the system to report release success only after it is public.

**Questions:**

1. Can Pipeline A mark the release Published immediately after `mvn deploy`?
2. Which steps must Pipeline A add to confirm completion?
3. Which two settings must Pipeline B change?
4. If Pipeline B times out while Portal is in `PUBLISHING`, should it re-upload the bundle?
5. If the deployment is `PUBLISHED` yet the POM URL is not immediately downloadable, what should be done?

**Solution Guide:**

1. No. `VALIDATED` confirms only bundle validation; manual publish has not happened yet.
2. Hand off the deployment to the approver, perform Publish in Portal, then poll the deployment to `PUBLISHED` or `FAILED`.
3. Enable `autoPublish=true` and set `waitUntil=published`. The Maven job will then await the full cycle.
4. No. Timeout does not prove deployment failure. Query status using the deployment ID; keep monitoring if still `PUBLISHING`.
5. Verify URL/GAV and retry downloading the POM with bounded backoff; once downloaded, run consumer smoke tests. Never re-upload an already Published release.

## 13. Checklist so Pipelines Report Accurate Status

| Item | Passing condition |
| --- | --- |
| Publish mode | Manual or automatic explicitly chosen and matches approval policy. |
| `waitUntil` | `validated` for manual gates; `published` with `autoPublish=true` when waiting for final release. |
| Upload-only | If using `uploaded`, an independent validation/publish tracking step exists. |
| Deployment ID | Saved from logs/API to track after timeouts or in asynchronous jobs. |
| Intermediate states | `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING` are never labeled Published. |
| FAILED | Error fields are read and the job ends in a failed state requiring investigation. |
| Timeout | Recorded as unconfirmed, never assumed FAILED or PUBLISHED. |
| Polling | Has bounded interval, max duration, and retries for transient network errors. |
| Manual approval | Has approver, publisher, and post-approval polling step. |
| Auto publish | Enabled only when release gates and CI permissions are controlled. |
| Consumer verification | After PUBLISHED, POM/JAR download cleanly and an independent project consumes them. |
| Release record | Records GAV, deployment ID, status, timestamps, and verification evidence. |

A trustworthy release pipeline must report the exact milestone it verified. `uploaded` confirms Portal received the bundle, `validated` confirms the bundle passed checks, and `published` confirms the deployment was released. Properly combining `autoPublish`, `waitUntil`, timeouts, and deployment ID tracking prevents CI/CD from exiting prematurely, prevents duplicate uploads on client timeouts, and marks releases complete only with proper evidence.

## Official Documentation

- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — `autoPublish`, `waitUntil`, `waitMaxTime`, `waitPollingInterval`, and plugin behavior.
- [Sonatype – Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — deployment states, querying deployment IDs, and state meanings.
- [Sonatype – Central Publisher Portal](https://central.sonatype.org/publish/publish-portal/) — manual publish operations and managing deployments.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — bundle prerequisites prior to validation.
