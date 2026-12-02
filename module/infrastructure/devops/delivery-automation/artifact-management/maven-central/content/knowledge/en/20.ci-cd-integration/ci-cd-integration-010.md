# Design pipeline recovery when a CI process stops mid-flight

## 1. CI stopping does not mean the release failed

A Maven Central release traverses multiple systems: CI runner, build tool, artifact storage, Central Publisher Portal, and Maven Central. If a runner times out, a job is canceled, a VM disconnects, or a workflow stops, progress may already be partially completed in an external system.

For example: CI submits the deployment bundle, Central receives the upload and creates a deployment ID, yet the runner disconnects before logging the ID. If the entire job is re-run, the pipeline could upload the same bundle a second time. The result is multiple deployments for the same release, making control difficult and generating unnecessary requests.

Recovery design must answer:

1. Which checkpoints has the pipeline already completed?
2. Which bundle was built, signed, and uploaded?
3. Did Central receive the deployment, and what is the deployment ID?
4. Is the deployment PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED, or FAILED?
5. On rerun, which steps can resume and which must not be executed again?

**Core principle:** build and sign once per release candidate, store the bundle and verification data in durable storage, record the deployment ID immediately after upload, and recover by reading Central status before deciding the next action.

~~~mermaid
flowchart TD
    A["Release commit/tag"] --> B["Build, test, sign"]
    B --> C["Create bundle + SHA-256"]
    C --> D["Store bundle and release manifest"]
    D --> E["Upload once"]
    E --> F["Save deployment ID"]
    F --> G["Read Central status"]
    G --> H{"deploymentState"}
    H -->|PENDING / VALIDATING| I["Wait and poll"]
    I --> G
    H -->|VALIDATED| J{"USER_MANAGED?"}
    J -->|Yes| K["Approval then Publish"]
    J -->|No| L["Monitor automatic publish"]
    K --> M["PUBLISHING"]
    L --> M
    M --> G
    H -->|PUBLISHED| N["Verify repository and write release record"]
    H -->|FAILED| O["Save errors, investigate, and create fix deployment"]
~~~

## 2. Distinguishing CI status and deployment status

CI job status only reflects progress inside the runner. Deployment status is managed by Central Publisher Portal and can continue changing after the runner has stopped.

| Scenario | CI status | Possible Central status | Interpretation |
| --- | --- | --- | --- |
| Runner stops before build finishes | Failed/cancelled | No deployment yet | Can rerun build from the same commit |
| Build and bundle complete, not uploaded yet | Failed/cancelled | No deployment yet | Restore saved bundle and proceed to upload |
| Upload succeeded, runner disconnected | Failed/unknown | PENDING or VALIDATING | Central may still be processing the deployment |
| Validation finished, job timed out | Failed/timeout | VALIDATED | Bundle passed validation; continue per publishingType |
| Publish sent, runner canceled | Failed/cancelled | PUBLISHING or PUBLISHED | Query status before resending command |
| Job reports success | Success | May be PUBLISHED or only VALIDATED | Must inspect waitUntil config and actual state |

Do not use BUILD SUCCESS as the sole proof that the artifact is public. Central Publishing Maven Plugin defaults to waiting until the validated state; under default settings, the build can finish successfully while the deployment awaits user Publish. To make the plugin wait until public, enable autoPublish=true together with waitUntil=published.

## 3. Building checkpoints for the release pipeline

A resilient pipeline should divide work into checkpoints with clear inputs, outputs, and completion evidence.

| Checkpoint | Task | Evidence to store | On rerun |
| --- | --- | --- | --- |
| C1 — Source locked | Identify tag, commit SHA, version, and GAV list | Release manifest | Never change commit/version across resumes |
| C2 — Build verified | Compile, test, generate JAR/POM/sources/Javadoc | Test reports, toolchain, build log | Rebuild only if no valid bundle exists yet |
| C3 — Bundle ready | Sign artifacts, generate checksums, create ZIP | Bundle, SHA-256, file manifest | Reuse exact saved bundle |
| C4 — Uploaded | Send bundle to Central | Deployment ID, deployment name, publishingType | Do not re-upload if ID already exists |
| C5 — Validated | Central completes validation | Status response, errors if any | Poll status; do not rebuild/re-upload |
| C6 — Published | Central completes publish | PUBLISHED status, PURL/GAV, timestamp | Run only post-verification steps |
| C7 — Verified | Download POM/JAR and run consumer smoke test | Consumer test log, release record | Re-run post-verification without publishing again |

Each checkpoint must be recorded after outputs are generated and verified. When a job stops, the pipeline reads the last checkpoint and resumes only from there.

## 4. Storing the bundle and state durably

### 4.1. Files to store

A release candidate should have a storage structure similar to:

~~~text
release-record/
├── central-bundle.zip
├── central-bundle.zip.sha256
├── release-manifest.json
├── deployment-state.json
├── build-info.txt
├── test-reports/
└── logs/
    ├── build.log
    ├── upload.log
    └── status-history.jsonl
~~~

Role of each file:

- **central-bundle.zip:** exact bundle built and signed.
- **central-bundle.zip.sha256:** digest confirming the bundle was not altered when transferred between jobs.
- **release-manifest.json:** commit, tag, GAV, toolchain, and artifact list.
- **deployment-state.json:** deployment ID, publishingType, last observed state, and update timestamp.
- **build-info.txt:** JDK, Maven, plugin, and runner versions.
- **test-reports/:** pre-publish testing evidence.
- **logs/:** build/upload logs and status polling history.

Never store Portal tokens, passwords, GPG private keys, or passphrases in manifests, bundle artifacts, or logs. Secrets must be fetched fresh from the secret store upon resume.

### 4.2. Release manifest example

~~~json
{
  "schemaVersion": 1,
  "releaseTag": "v1.2.0",
  "commit": "0123456789abcdef0123456789abcdef01234567",
  "gav": ["com.example.libs:slugify-core:1.2.0"],
  "toolchain": {
    "java": "17",
    "maven": "3.9.x",
    "centralPublishingPlugin": "0.12.0"
  },
  "bundle": {
    "file": "central-bundle.zip",
    "sha256": "replace-with-real-digest"
  },
  "deployment": {
    "name": "slugify-core-1.2.0-01234567",
    "id": null,
    "publishingType": "USER_MANAGED",
    "state": "BUNDLE_READY"
  }
}
~~~

Values in the example are illustrative data. The pipeline must write actual digests, commit, GAV, and deployment ID. deployment.id can initially be null; once upload returns an ID, write and persist the manifest immediately.

### 4.3. Choosing storage

In GitHub Actions, workflow artifacts allow storing job-produced files and downloading them in another job. They suit passing bundles between jobs and supporting job reruns within the same workflow.

GitHub retains build logs and artifacts for 90 days by default; retention duration can be configured. Deleting a workflow run also deletes artifacts attached to that run. Therefore:

- Use workflow artifacts for short-term CI flows.
- Use object storage or an internal release repository with longer retention for bundles and release records kept for audit purposes.
- Record run ID, artifact name, digest, and expiration time.
- Do not rely solely on dependency caches to store release bundles; caches are intended for file reuse, whereas artifacts are intended for persisting job outputs.

For critical releases, signed bundles and manifests should be stored in an immutable or versioned location with restricted write access and clear retention policies.

## 5. Creating the bundle without uploading yet

Central Publishing Maven Plugin provides the skipUpload=true option. The plugin still stages artifacts and creates the bundle, then stops before uploading. This is an appropriate checkpoint for CI to store the ZIP before calling the Portal API.

Example plugin configuration in a profile used to prepare the bundle:

~~~xml
<profile>
  <id>release-bundle-only</id>
  <build>
    <plugins>
      <plugin>
        <groupId>org.sonatype.central</groupId>
        <artifactId>central-publishing-maven-plugin</artifactId>
        <version>0.12.0</version>
        <extensions>true</extensions>
        <configuration>
          <publishingServerId>central</publishingServerId>
          <checksums>all</checksums>
          <skipUpload>true</skipUpload>
        </configuration>
      </plugin>
    </plugins>
  </build>
</profile>
~~~

Run the profile:

~~~bash
mvn --batch-mode --no-transfer-progress \
  -Prelease-bundle-only \
  clean deploy
~~~

By default, the bundle is created at:

~~~text
target/central-publishing/central-bundle.zip
~~~

After creation:

~~~bash
sha256sum target/central-publishing/central-bundle.zip \
  > target/central-publishing/central-bundle.zip.sha256
~~~

Inspect the bundle, checksum, and signature files before uploading. Store both the ZIP and SHA-256 as workflow artifacts or in release storage.

Notes:

- skipUpload creates the bundle without sending it to Central.
- skipPublishing excludes a module's artifacts from the bundle; it is not an option to create the bundle and skip upload.
- Do not enable skipUpload in an actual publish job if that job expects the plugin to upload automatically.
- When using the API in a later step, upload the exact saved bundle; do not rebuild or re-sign in the resume job.

## 6. Uploading once and saving the deployment ID

### 6.1. Calling the Publisher API

Portal Publisher API accepts bundles via POST /api/v1/publisher/upload. The request uses multipart/form-data with the bundle field. On success, the API returns HTTP 201 with the deployment ID as the response body.

Portal user tokens are created in Central Portal. The Authorization: Bearer ... header value is the Base64 encoding of username:password from the user token. Retrieve this value from the secret store; never write it to files or logs.

Bash example:

~~~bash
set -euo pipefail
set +x

BUNDLE="target/central-publishing/central-bundle.zip"
DEPLOYMENT_NAME="slugify-core-1.2.0-01234567"

test -s "$BUNDLE"
sha256sum --check "$BUNDLE.sha256"

DEPLOYMENT_ID="$(
  curl --fail-with-body --silent --show-error \
    --request POST \
    --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
    --form "bundle=@$BUNDLE" \
    "https://central.sonatype.com/api/v1/publisher/upload?name=$DEPLOYMENT_NAME&publishingType=USER_MANAGED"
)"

test -n "$DEPLOYMENT_ID"
printf '%s\n' "$DEPLOYMENT_ID" > deployment-id.txt
~~~

CENTRAL_AUTH_B64 must be supplied from the secret store. Do not enable curl -v or shell tracing when handling credentials.

### 6.2. Recording state immediately after upload

Upon receiving the ID, record the fields:

~~~json
{
  "deployment": {
    "name": "slugify-core-1.2.0-01234567",
    "id": "28570f16-da32-4c14-bd2e-c1acc0782365",
    "publishingType": "USER_MANAGED",
    "state": "UPLOADED"
  }
}
~~~

This is an illustrative ID example. The pipeline must update the state file, save it to artifact/storage, and output the ID to workflow outputs for downstream jobs.

There is a very small failure window: Central may receive the upload and return an ID, while the runner stops before writing the ID to storage. If this occurs, the upload state is **unknown**. Do not automatically resend the POST upload. Search for the deployment by name and timestamp in the Portal UI, identify the created ID, and resume from that ID. If it cannot be determined, wait to inspect the service or contact Central Support before deciding to re-upload.

Deployment names should contain the GAV/version plus part of the commit or release run identifier for easy lookup. Do not use a generic name like Release for every run.

## 7. Recovering via deployment ID

### 7.1. Querying status

Once you have the deployment ID, call the status endpoint using the POST method:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

The response contains the deploymentState field, and on failure may also contain errors.

| Status | Meaning | How to resume |
| --- | --- | --- |
| PENDING | Uploaded, waiting for validation | Wait and poll again |
| VALIDATING | Validation service is processing | Wait and poll again |
| VALIDATED | Validation passed | USER_MANAGED: review/approval then Publish; AUTOMATIC: continue monitoring |
| PUBLISHING | Synchronizing to Maven Central | Wait and poll again; do not resend publish |
| PUBLISHED | Published | Skip upload/publish, run post-verification |
| FAILED | Deployment encountered an error; has errors | Save errors, investigate; create fix bundle/deployment per process |

### 7.2. Status query function

Bash example with jq:

~~~bash
STATUS_JSON="$(
  curl --fail-with-body --silent --show-error \
    --request POST \
    --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
    "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
)"

STATE="$(printf '%s' "$STATUS_JSON" | jq -r '.deploymentState')"
printf 'Deployment %s is %s\n' "$DEPLOYMENT_ID" "$STATE"
printf '%s\n' "$STATUS_JSON" >> status-history.jsonl
~~~

Store responses with timestamps in the release record. Do not store only the final state; history helps distinguish a deployment that is pending, published, or failed.

### 7.3. Polling with bounded backoff

Do not call the status API in too tight a loop. Use a wait interval with a total time cap:

~~~bash
attempt=0
max_attempts=30
PUBLISHING_TYPE="USER_MANAGED"

while [ "$attempt" -lt "$max_attempts" ]; do
  STATUS_JSON="$(
    curl --fail-with-body --silent --show-error \
      --request POST \
      --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
      "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
  )"

  STATE="$(printf '%s' "$STATUS_JSON" | jq -r '.deploymentState')"
  printf '%s\n' "$STATUS_JSON" >> status-history.jsonl

  case "$STATE" in
    PUBLISHED|FAILED)
      break
      ;;
    VALIDATED)
      if [ "$PUBLISHING_TYPE" = "USER_MANAGED" ]; then
        break
      fi
      ;;
    PENDING|VALIDATING|PUBLISHING)
      ;;
    *)
      echo "Unknown deployment state: $STATE" >&2
      exit 2
      ;;
  esac

  sleep 10
  attempt=$((attempt + 1))
done

if [ "$attempt" -ge "$max_attempts" ]; then
  echo "Polling window ended; preserve deployment ID and resume later."
  exit 10
fi
~~~

This is a simple example with a fixed sleep interval for readability. In practice, set PUBLISHING_TYPE from the manifest. For USER_MANAGED, stop at VALIDATED to wait for approval; for AUTOMATIC, keep polling since Portal can transition from VALIDATED to PUBLISHING. Production pipelines can use exponential backoff, jitter, and a total timeout. When the polling window ends, retain the deployment ID and observed state; subsequent runs continue querying the same ID.

Do not interpret a polling job timeout as deployment FAILED. The runner may have stopped while Central is still processing.

## 8. Publish only when the state permits

### 8.1. USER_MANAGED

With USER_MANAGED (default), once the deployment reaches VALIDATED, a release decision is required. Publish can be triggered via Portal UI or by calling:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
~~~

The API may return HTTP 204 No Content when the request is accepted. That is not yet proof that publishing completed; continue querying status until PUBLISHED.

If the runner stops right after the Publish request, do not immediately resend it. Query status first:

- PUBLISHING: keep waiting.
- PUBLISHED: complete, move to post-verification.
- VALIDATED: Publish request may not have been received; after confirming the exact ID and approval, resend.
- FAILED: read errors and stop to investigate.

### 8.2. AUTOMATIC

With AUTOMATIC, Portal automatically proceeds to publish after validation passes. The pipeline only needs to monitor the deployment until PUBLISHED or FAILED. Do not call the manual publish endpoint for automatic deployments.

### 8.3. Recording approval

If the organization requires an approver, place an approval gate before the Publish action. The approver should see at least:

- Release tag and commit SHA.
- GAVs/PURLs in the deployment.
- Bundle SHA-256.
- Validation result.
- Consumer smoke test results if available.
- Deployment ID and publishingType.

If the job stops after approval yet before Publish, the next run must verify the deployment is still VALIDATED and the approval remains valid per organizational policy. Do not assume an old approval applies to a different bundle or commit.

## 9. GitHub Actions example: persisting the bundle and supporting resume

The example below illustrates two phases: build creates the bundle and saves it as a workflow artifact; the publish job downloads that exact bundle, verifies the digest, and sends it to Portal.

~~~yaml
name: Maven Central Release

on:
  push:
    tags:
      - "v*"
  workflow_dispatch:

concurrency:
  group: central-release-${{ github.repository }}
  cancel-in-progress: false

permissions:
  contents: read
  actions: read

jobs:
  prepare:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
          cache: maven

      - name: Build and create bundle
        run: |
          mvn --batch-mode --no-transfer-progress \
            -Prelease-bundle-only clean deploy

      - name: Create digest and manifest
        run: |
          cd target/central-publishing
          sha256sum central-bundle.zip > central-bundle.zip.sha256
          printf '%s\n' "$GITHUB_SHA" > commit.txt
          printf '%s\n' "$GITHUB_REF_NAME" > release-tag.txt

      - name: Save release bundle
        uses: actions/upload-artifact@v4
        with:
          name: central-release-${{ github.run_id }}
          path: |
            target/central-publishing/central-bundle.zip
            target/central-publishing/central-bundle.zip.sha256
            target/central-publishing/commit.txt
            target/central-publishing/release-tag.txt
          retention-days: 90

  publish:
    needs: prepare
    runs-on: ubuntu-latest
    environment: maven-central-release
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: central-release-${{ github.run_id }}
          path: release-bundle

      - name: Verify saved bundle
        working-directory: release-bundle
        run: sha256sum --check central-bundle.zip.sha256

      - name: Upload to Central once
        id: upload
        env:
          CENTRAL_AUTH_B64: ${{ secrets.CENTRAL_AUTH_B64 }}
        run: |
          set -euo pipefail
          set +x
          DEPLOYMENT_NAME="release-$GITHUB_REF_NAME-$GITHUB_SHA"
          DEPLOYMENT_ID="$(
            curl --fail-with-body --silent --show-error \
              --request POST \
              --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
              --form "bundle=@release-bundle/central-bundle.zip" \
              "https://central.sonatype.com/api/v1/publisher/upload?name=$DEPLOYMENT_NAME&publishingType=USER_MANAGED"
          )"
          test -n "$DEPLOYMENT_ID"
          printf '%s\n' "$DEPLOYMENT_ID" > deployment-id.txt
          printf 'deployment_id=%s\n' "$DEPLOYMENT_ID" >> "$GITHUB_OUTPUT"

      - name: Persist deployment checkpoint
        uses: actions/upload-artifact@v4
        with:
          name: central-state-${{ github.run_id }}
          path: deployment-id.txt
          retention-days: 90
~~~

This is an illustrative skeleton, not a complete production workflow. The Persist deployment checkpoint step shows how to save the ID as a workflow artifact; production should also write the state manifest, publishingType, bundle digest, and logs to durable storage, then add poll/publish/post-verification jobs. Secret CENTRAL_AUTH_B64 must be created from a Portal user token and stored in GitHub Actions Secrets or Environment Secrets. When resuming, prefer rerunning the failed publish job or a dedicated resume workflow; do not blindly rerun the prepare job after a deployment has already been created.

### 9.1. Resuming from an old workflow run

If the publish job stopped after the prepare job completed:

1. Open the exact workflow run.
2. Identify artifacts by run ID.
3. Download the bundle and digest from that same run.
4. Verify the SHA-256.
5. Read the deployment ID from the release record if upload already occurred.
6. Query Central status and resume from the current state.

GitHub Actions allows rerunning the entire workflow or only failed jobs within the run's supported timeframe. Artifacts also have a retention limit; if the run is old or artifacts have expired, restore the bundle from release storage instead of arbitrarily rebuilding from the current branch.

### 9.2. Dedicated workflow_dispatch for resume

For large release systems, you can create a separate workflow accepting a deployment ID:

~~~yaml
name: Resume Maven Central Release

on:
  workflow_dispatch:
    inputs:
      deployment_id:
        description: Existing Central deployment ID
        required: true
        type: string

permissions:
  contents: read

concurrency:
  group: central-release-resume
  cancel-in-progress: false

jobs:
  resume:
    runs-on: ubuntu-latest
    environment: maven-central-release
    steps:
      - name: Inspect deployment
        env:
          CENTRAL_AUTH_B64: ${{ secrets.CENTRAL_AUTH_B64 }}
          DEPLOYMENT_ID: ${{ inputs.deployment_id }}
        run: |
          curl --fail-with-body --silent --show-error \
            --request POST \
            --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
            "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

This workflow only illustrates the status inspection step. Subsequent steps must branch by deploymentState and publishingType: poll if processing, Publish after approval if VALIDATED and USER_MANAGED, or run post-verification if PUBLISHED. Do not perform an upload inside a resume workflow unless it has been verified with certainty that the previous deployment was never created.

## 10. Using Central Publishing Maven Plugin in the pipeline

If you do not need to manage API calls yourself, you can let Central Publishing Maven Plugin handle uploading and waiting for status.

Example automatic publish configuration:

~~~xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <checksums>all</checksums>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
    <waitPollingInterval>10</waitPollingInterval>
    <waitMaxTime>3600</waitMaxTime>
  </configuration>
</plugin>
~~~

- autoPublish=true: automatically publishes after validation passes.
- waitUntil=published: keeps the Maven process waiting until the deployment is published.
- waitPollingInterval: interval between plugin checks.
- waitMaxTime: maximum wait time limit.

If the runner stops while the plugin is waiting, Central may still be processing. Find the deployment ID in saved logs or Portal Deployments, then use the Publisher API to check status. Do not re-run mvn deploy immediately without knowing the status of the previous upload.

For releases requiring manual approval, keep autoPublish=false and wait for validated; then use a job with an approval gate to Publish. When the Maven build reports success in this mode, the release may still be in VALIDATED.

## 11. Retry and idempotency rules

Not every step in a pipeline is equally safe to retry.

| Operation | Retryable? | How to handle |
| --- | --- | --- |
| Download bundle from artifact storage | Yes | Re-download the same artifact and verify digest |
| Check SHA-256 | Yes | Re-run at any time |
| Query deployment status | Yes | Retry with backoff, save timestamp and response |
| Build/test before upload | Conditional | Use the same commit, toolchain, and pinned configuration |
| Create new bundle after signing | Not for resuming old deployment | Create new candidate only if fixes are needed; generate new digest and signatures |
| POST upload | Never blindly retry | Determine whether previous request created a deployment |
| POST publish | Check status first | If PUBLISHING/PUBLISHED, do not resend |
| Consumer smoke test | Yes | Re-run without uploading/publishing again |

The Publisher API is documented with an upload endpoint and deployment ID; do not assume POST upload has an idempotency key. Therefore, an upload request that times out before receiving a response is an investigation case, not a signal to auto-resend immediately.

Sonatype has stated that overly aggressive retries can generate high request volume and trigger abuse detection. Set retry count limits, backoff intervals, and clearly log the deployment ID to avoid turning a temporary network error into an upload loop.

## 12. Handling common interruption scenarios

| Scenario | Indicator | Recovery method |
| --- | --- | --- |
| Runner dies during compile/test | No valid bundle exists | Rerun from the same commit/tag |
| Runner dies after signing, before saving bundle | Local target files exist without durable artifact | Verify complete files; if runner is lost, rebuild from same commit and pinned toolchain |
| Bundle saved, not uploaded yet | ZIP and SHA-256 exist, no deployment ID | Restore ZIP, verify digest, upload once |
| Upload timed out, no ID | Unknown whether Central received request | Look up Deployments by name/time; send no new POST until determined |
| Has ID, job stopped in PENDING | Status returns PENDING | Poll the same ID again |
| Has ID, job stopped in VALIDATING | Central is checking | Wait and poll; do not re-upload |
| VALIDATED yet job stopped | USER_MANAGED awaiting publish | Review, approval, then Publish using existing ID |
| PUBLISHING yet runner died | Publish request already received | Poll until PUBLISHED or FAILED; do not resend publish |
| PUBLISHED yet post-verification did not run | Central published the artifact | Re-run consumer verification, record release record |
| FAILED | Has errors | Preserve evidence, investigate, and create fix deployment |
| Token expired or revoked | API returns authentication error | Supply valid token; keep deployment ID and query again |
| CI artifact expired | Bundle no longer downloadable from workflow run | Restore from release storage; rebuild only when commit/toolchain can be verified |
| Multiple workflows for same release | Two runs upload same GAV/version | Serialize release jobs with concurrency groups |

### 12.1. Upload timeout and unknown state

This is the most dangerous scenario because the client does not know whether the server received the request.

Handling sequence:

1. Record the deployment name, GAV, commit SHA, timestamp, and request logs without secrets.
2. Check the Deployments page in Central Publisher Portal.
3. Look for a deployment with the matching name/timestamp.
4. If found, take the deployment ID and query status.
5. If not found, wait a reasonable interval and check again before concluding no request was created.
6. If still undetermined, use Sonatype support channels to clarify before re-uploading.

Never resend POST upload simply because the runner did not receive a response. A client-side timeout does not prove the server failed to create a deployment.

### 12.2. FAILED and preserving evidence

When a deployment is FAILED:

- Save the full JSON response, especially the errors field.
- Retain the original bundle, SHA-256, manifest, build log, and upload log.
- Do not Drop the deployment if Sonatype support assistance is needed for investigation; deployment files can be helpful for support.
- Fix the issue in source/build configuration.
- Create a new bundle, re-sign modified files, generate new checksums, and upload as a new deployment.

If the component is already PUBLISHED, the released version is immutable. Do not use the same version to replace bytes; release a new version and instruct consumers to upgrade.

## 13. Controlling concurrency and workflow cancellation

Two workflows releasing the same namespace or GAV can create race conditions: one job is uploading while another job also uploads, or a new job cancels an older job right as Central received the request.

With GitHub Actions, use a concurrency group to limit concurrent release jobs:

~~~yaml
concurrency:
  group: central-release-${{ github.repository }}
  cancel-in-progress: false
~~~

cancel-in-progress=false avoids canceling an in-progress release job merely because a new run arrives in the same group. If multiple waiting runs need queuing, check GitHub Actions queue behavior; by default it keeps only one pending run in a group and an older pending run may be replaced when a new run arrives.

Operational principles:

- Never use cancel-in-progress=true for jobs uploading/publishing releases.
- Scope groups by repository or namespace if modules share a release boundary.
- Never run two pipelines in parallel for the same GAV/version.
- If cancellation is necessary, prefer stopping before the upload checkpoint or waiting to confirm Central status before stopping.
- When a runner has been canceled, the resume job must read deployment state rather than defaulting to rerunning the entire pipeline.

## 14. Building status history and release record

A status-history.jsonl file can record each observation:

~~~json
{"at":"2026-11-30T08:00:00Z","deploymentId":"example-id","state":"PENDING","source":"publisher-api"}
{"at":"2026-11-30T08:00:10Z","deploymentId":"example-id","state":"VALIDATING","source":"publisher-api"}
{"at":"2026-11-30T08:01:10Z","deploymentId":"example-id","state":"VALIDATED","source":"publisher-api"}
{"at":"2026-11-30T08:02:00Z","deploymentId":"example-id","state":"PUBLISHING","source":"publisher-api"}
{"at":"2026-11-30T08:03:30Z","deploymentId":"example-id","state":"PUBLISHED","source":"publisher-api"}
~~~

This is illustrative data. Real history must use actual timestamps from the pipeline and actual responses.

The final release record should store:

- GAV/PURL and version.
- Commit SHA, tag, and repository URL.
- Bundle SHA-256 and artifact storage URI.
- Deployment ID, deployment name, and publishingType.
- Final state along with timestamp.
- Toolchain (JDK, Maven, plugins) and workflow run ID.
- Validation, consumer test, and release approval results.
- Initiating person/pipeline and approver if applicable.

Sonatype purges old deployments from the Deployments page after 90 days. Therefore, store deployment IDs and release records in the organization's audit system instead of treating Portal history as permanent storage.

## 15. Rehearsing recovery before production use

A pipeline is considered recoverable only after testing interruptions at every checkpoint and proving subsequent runs resume from the right state.

| Simulated stop point | Expected outcome on resume |
| --- | --- |
| After build/test | Re-run build from fixed commit |
| After bundle creation | Download bundle, verify SHA-256, do not rebuild |
| After upload yet before writing ID | Look up Portal by deployment name, do not blindly upload |
| After writing ID in PENDING | Poll same deployment ID |
| During VALIDATING | Wait on same deployment |
| After VALIDATED, before Publish | Approval then Publish same ID |
| During PUBLISHING | Poll same ID until terminal state |
| After PUBLISHED, before consumer test | Run only consumer test and record release record |

Run a rehearsal using a test deployment or non-public release environment. Intentionally terminate the runner after each checkpoint, then verify:

- Can the bundle be restored?
- Do digests match?
- Was the deployment ID preserved?
- Did the workflow avoid duplicate uploads?
- Did the pipeline distinguish VALIDATED from PUBLISHED?
- Can consumer verification run independently of upload/publish?

## 16. Checklist for designing a recoverable pipeline

### Before upload

- [ ] Tag, commit SHA, GAV, and toolchain locked in the release manifest.
- [ ] Build/tests completed.
- [ ] JAR, POM, sources/Javadoc, and signatures verified.
- [ ] Bundle created once and has SHA-256.
- [ ] Bundle and manifest stored in durable storage.
- [ ] No secrets inside artifacts or logs.

### During upload

- [ ] Deployment name identifies the GAV and release run.
- [ ] USER_MANAGED vs. AUTOMATIC explicitly chosen.
- [ ] POST upload sent only once when no deployment exists yet.
- [ ] Deployment ID recorded immediately after HTTP 201.
- [ ] ID saved to state store and workflow artifact.

### During resume

- [ ] Exact bundle downloaded and SHA-256 verified.
- [ ] If deployment ID already exists, status queried before any action.
- [ ] PENDING/VALIDATING/PUBLISHING polled with backoff.
- [ ] VALIDATED triggers Publish only when publishingType is USER_MANAGED and approval exists.
- [ ] PUBLISHED skips straight to post-verification.
- [ ] FAILED retains errors and evidence; fixed via a new deployment.
- [ ] Timeouts after upload/publish never trigger blind retries.

### After publish

- [ ] Central status is PUBLISHED.
- [ ] POM/JAR downloadable from Maven Central.
- [ ] Maven/Gradle consumer resolves and passes smoke tests.
- [ ] Deployment ID, bundle digest, workflow run ID, and release record saved.
- [ ] Artifacts and states retained under long-term retention policy.

## 17. Practice exercises

1. Create a test Maven project, configure Central Publishing Maven Plugin with skipUpload=true, generate the bundle, and store its SHA-256.
2. Upload the test bundle using the Publisher API. Record the deployment ID immediately after the response and save it to a state file.
3. Simulate stopping the CI process after upload. Create a resume job that accepts only the deployment ID, calls the status API, and records the state.
4. Simulate an upload timeout: assume the client received no response. Write a runbook to look up the deployment by name and timestamp before retrying.
5. Simulate a job stopping at VALIDATED with USER_MANAGED. Design an approval gate and then Publish using the existing deployment ID.
6. Simulate a job stopping at PUBLISHING. Demonstrate that the workflow only polls status without resending the Publish command.
7. Create a FAILED deployment in a test environment. Save errors, retain evidence, and upload a fixed bundle as a new deployment.
8. Create a GitHub Actions workflow with prepare/publish/resume jobs. Save the bundle as a workflow artifact and verify its digest upon download.
9. Simulate an expired artifact. Restore the bundle from release storage and verify SHA-256.
10. Write a release recovery record containing the last checkpoint, deployment ID, Central status, resume action, and final outcome.

## 18. Self-assessment questions

1. Why does a failed CI job not prove the Central deployment failed?
2. Which minimal checkpoints should be saved to resume a release?
3. Why must the exact signed bundle be stored instead of rebuilding when resuming?
4. How does skipUpload=true differ from skipPublishing=true?
5. What data does HTTP 201 from the Publisher API return, and why must it be saved immediately?
6. When an upload times out without a deployment ID, why should POST upload not be immediately retried?
7. How do PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED, and FAILED lead to different resume actions?
8. When USER_MANAGED reaches VALIDATED, what condition does the pipeline need before Publishing?
9. When AUTOMATIC reaches VALIDATED, what should the pipeline do next?
10. Why does a timeout after the Publish command require querying status before resending?
11. How do GitHub workflow artifacts differ from dependency caches in intended use?
12. Why must a release record store the deployment ID, bundle digest, and commit SHA?
13. What does Sonatype warn about regarding overly aggressive retries?
14. If a deployment is already PUBLISHED yet consumer tests fail, how should the pipeline handle it?
15. Which stop points should be rehearsed before taking the resume mechanism to production?

## References

- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): uploading bundles, deployment ID, status, publish/drop, and manual testing.
- Sonatype — [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): skipUpload, autoPublish, waitUntil, waitMaxTime, and waitPollingInterval.
- Sonatype — [Why Was My Publishing Access Removed?](https://central.sonatype.org/faq/publish-access-removed/): warning that overly aggressive retries can trigger abuse detection.
- Sonatype — [What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): old deployments purged from Portal after 90 days.
- GitHub — [Workflow Artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts): storing and sharing artifacts between jobs; distinguishing artifacts and caches.
- GitHub — [Managing Workflow Runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs): rerunning workflows/jobs, canceling runs, and downloading artifacts.
- GitHub — [Removing Workflow Artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts): retention, default period, and expiration of workflow artifacts.
- GitHub — [Control Workflow Concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency): limiting concurrent runs and cancellation/queue policies.
