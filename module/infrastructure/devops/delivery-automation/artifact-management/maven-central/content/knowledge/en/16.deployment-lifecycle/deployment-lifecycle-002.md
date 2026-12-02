# Understand the PENDING, VALIDATING, and VALIDATED states

## 1. What does deployment state represent?

When submitting a deployment bundle to Central Publisher Portal, the system creates a **deployment** with a unique identifier (*deployment ID*) and processes the bundle through verification steps. The deployment state indicates which step Portal is currently at for that bundle.

Three states to understand clearly:

- **PENDING:** the bundle has been uploaded and is waiting for the validation service to process.
- **VALIDATING:** the validation service is inspecting the bundle.
- **VALIDATED:** the bundle has passed validation. In user-managed publishing mode, the deployment is waiting for a user to decide to Publish in Portal.

This is the state of the **deployment**, not the Maven/Gradle build status. One bundle can contain multiple components; Portal tracks the progress of that upload attempt with a single deployment ID.

A common misconception is that **upload success means validation has finished**, and **VALIDATED means the artifact is already public on Maven Central**. After VALIDATED there is still a publish step, unless the deployment is configured for automatic publishing once validation passes.

~~~mermaid
flowchart TD
    A["Upload deployment bundle"] --> B["PENDING<br/>Received, awaiting validation"]
    B --> C["VALIDATING<br/>Checking bundle"]
    C --> D{"Validation result"}
    D -->|Passed, USER_MANAGED| E["VALIDATED<br/>Awaiting user Publish"]
    D -->|Passed, AUTOMATIC| F["PUBLISHING<br/>Auto-synchronizing"]
    D -->|Failed| X["FAILED<br/>Has errors"]
    E -->|Manual Publish| F
    E -->|Drop| Z["Deployment removed"]
    F --> G["PUBLISHED<br/>Available on Maven Central"]
~~~

The state is returned by the `deploymentState` field in the Portal Publisher API. Official documentation defines `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED`, and `FAILED`. See [Publish Portal API — Verify Status of the Deployment](https://central.sonatype.org/publish/publish-portal-api/).

## 2. Specific meaning of each state

| State | Meaning | What can be concluded? | Appropriate action |
| --- | --- | --- | --- |
| `PENDING` | Bundle uploaded and waiting for validation service to process | Portal created the deployment; content checks are not confirmed complete yet | Save deployment ID and wait; poll status again |
| `VALIDATING` | Validation service is processing the bundle | System is checking Central requirements | Wait for validation; inspect results after state changes |
| `VALIDATED` | Bundle passed validation | Portal's automated checks passed; not yet public in manual mode | Review deployment; Publish if using `USER_MANAGED` |
| `PUBLISHING` | Deployment was requested for release and is synchronizing to Maven Central | Validation passed and publishing is underway | Wait for final outcome; do not re-upload same release |
| `PUBLISHED` | Deployment uploaded to Maven Central successfully | Portal confirms publish completed | Check repository URLs and test with consumer |
| `FAILED` | Deployment encountered an error; API returns extra details in `errors` field | Upload, validation, or publish did not complete normally | Read errors, fix bundle, and create a new deployment; keep deployment if sending support ticket |

### 2.1. PENDING: deployment received, no validation result yet

`PENDING` is a queued state. After a successful upload, Portal returns a deployment ID. The validation service may not begin processing the bundle at the exact moment the client receives the ID.

For example, the upload API returns HTTP `201 Created` with a UUID as the response body. This tells you Portal created the deployment; it does not prove the POM, checksums, signatures, or Maven Repository Layout have been verified successfully.

When seeing `PENDING`:

- Save the deployment ID, deployment name, GAV, and upload timestamp.
- Wait a short interval and check again.
- Do not repeatedly upload the same bundle merely because the state has not changed immediately.
- If the state persists unusually long, check Central Status and upload logs before contacting support.

### 2.2. VALIDATING: validation service is inspecting

Upon moving to `VALIDATING`, Portal is processing the bundle to confirm components meet publishing requirements.

Checks can detect issues such as:

- Incorrect Maven Repository Layout or missing files for the GAV coordinates.
- POM missing required metadata or declaring invalid coordinates.
- Missing sources/Javadoc JARs when required by the component type.
- Missing required checksums or checksums not matching file contents.
- Missing `.asc` signatures or invalid signatures.
- Namespace/groupId outside the publisher's authorized scope.

These are examples of requirement categories; specific error details appear in Validation Results or the API's `errors` field when a deployment fails.

During `VALIDATING`, do not edit files locally and assume Portal is checking the new files. Portal is processing the already-uploaded bundle. If errors are found, fix source/bundle locally and create another deployment after validation completes.

### 2.3. VALIDATED: validation passed, not necessarily public yet

`VALIDATED` means the bundle passed Portal's checks. This is a good checkpoint to review before releasing, though you must check the chosen publishing type.

- With `USER_MANAGED` (default), the deployment waits for an authorized user to click **Publish** in Portal or call the publish API.
- With `AUTOMATIC`, upload API docs state the deployment automatically proceeds to publish after validation passes. Thus, `VALIDATED` may appear briefly or not be a state the operator needs to wait on to click a button.

Before manually publishing, verify the deployment name, GAV, component list, and release decision. If further testing is needed, you can use the manual testing feature on a validated deployment prior to public release.

## 3. Full state flow after upload

Normally, a deployment is processed along this flow:

~~~text
PENDING
   |
   v
VALIDATING
   |----------------------|
   |                      |
   v                      v
VALIDATED                FAILED
   |
   | USER_MANAGED: user Publishes
   | AUTOMATIC: Portal auto-continues publish
   v
PUBLISHING
   |
   v
PUBLISHED
~~~

Not every client observes every intermediate state. For example, if validation is fast or polling is infrequent, the first read might show `VALIDATING`, and the next already `VALIDATED`. With `AUTOMATIC`, Portal can transition quickly from passing validation to `PUBLISHING`.

Therefore, do not write CI logic assuming every state will always appear once or remain for a fixed duration. Handle the current `deploymentState` value and terminal states.

## 4. Creating a deployment and receiving the deployment ID

### 4.1. Uploading a bundle via Publisher API

The Publisher API accepts deployment bundles at the endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

The request uses `multipart/form-data`, with a part named `bundle` containing the archive. The API supports optional parameter `name` to name the deployment and `publishingType` to select publishing mode:

| `publishingType` | Meaning |
| --- | --- |
| `USER_MANAGED` | Default; after validation, a user must manually publish in Portal |
| `AUTOMATIC` | If validation passes, Portal automatically continues publishing to Maven Central |

Illustrative Bash example. Variable `CENTRAL_AUTH_B64` must be supplied from the secret store, containing the Base64 value of `username:password` from a Portal user token:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=slugify-core-1.2.0&publishingType=USER_MANAGED"
~~~

Never print tokens or Base64 values to logs. The API recommends using the `Bearer` scheme in the `Authorization` header; do not put user tokens in URLs or commit them into scripts.

### 4.2. Reading the response and saving the ID

When an upload is accepted, the API returns HTTP `201` and the deployment ID, e.g.:

~~~text
28570f16-da32-4c14-bd2e-c1acc0782365
~~~

The UUID above is an illustrative example. In an actual workflow, store the exact ID received from the response. This ID is needed for querying status, publishing, or dropping the deployment.

Record alongside the ID:

- Deployment name and publishing type.
- GAV or list of PURLs/components in the bundle.
- Commit/tag that produced the artifacts.
- Upload timestamp and initiating user/pipeline.
- Link to build logs and release record.

Saving only the `BUILD SUCCESS` line while discarding the deployment ID makes subsequent state tracing much harder.

## 5. Tracking deployment with the Portal Publisher API

### 5.1. Status check endpoint

After obtaining the deployment ID, send a `POST` request to:

~~~text
https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Example:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Note that the status endpoint uses **POST**, not GET. The API requires the user token in the `Authorization` header.

### 5.2. Reading the JSON response

An illustrative response:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "slugify-core-1.2.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example.libs/slugify-core@1.2.0"
  ]
}
~~~

Fields to pay attention to:

| Field | Meaning |
| --- | --- |
| `deploymentId` | Unique identifier of the deployment |
| `deploymentName` | Human-readable name assigned to the upload |
| `deploymentState` | Current state |
| `purls` | Package URLs of components in the deployment |
| `errors` | Additional error details when deployment fails |

Example using `jq` to extract only the state:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID" \
  | jq -r '.deploymentState'
~~~

If the state is `FAILED`, inspect the entire response rather than extracting only `deploymentState`, as details inside `errors` help identify what needs fixing.

### 5.3. Controlled polling

A client can check status periodically, but should not call the API continuously in a tight loop with no wait interval.

A reasonable operational pattern:

1. Call status after receiving the deployment ID.
2. If `PENDING` or `VALIDATING`, wait a short interval before the next check.
3. Use increasing wait intervals if validation takes longer.
4. Stop polling when encountering `VALIDATED`, `FAILED`, or a final publish state.
5. Save responses and timestamps for auditing.

Do not assume validation always finishes within a fixed number of seconds. Portal guidelines note validation typically takes a few minutes; actual duration varies with bundle size and service load.

## 6. Tracking via the Central Publisher Portal UI

Even if uploaded via Maven/Gradle or the API, you can track the same deployment in the Portal UI.

1. Log in to [Central Publisher Portal](https://central.sonatype.com/).
2. Open **Publishing Settings → Deployments** or the Deployments section.
3. Locate the deployment by name, ID, or upload time.
4. Click **Refresh** to fetch the latest status.
5. Observe the state and open **Validation Results** if the deployment failed.
6. When the deployment is `VALIDATED` with no errors, review and click **Publish** if using `USER_MANAGED`.

`Refresh` only updates the displayed information; it neither restarts validation nor publishes the deployment. If the page still shows a stale state, recheck the deployment ID or query the Publisher API to reconcile.

## 7. What happens after VALIDATED?

### 7.1. USER_MANAGED: awaiting release decision

This is the default mode. When the state is `VALIDATED`, the publisher can:

- Review GAV, deployment name, and component list.
- Use the validated deployment for manual testing.
- Click **Publish** in Portal when ready.
- Drop the deployment if deciding not to release.

The Publisher API also supports publishing via:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

When the request is accepted, the deployment moves to `PUBLISHING` and then proceeds to `PUBLISHED`. A successful response may be HTTP `204 No Content`; that only confirms the publish request was accepted, so keep monitoring status.

### 7.2. AUTOMATIC: Portal continues automatically after validation

When uploading with `publishingType=AUTOMATIC`, Portal automatically continues the publish process if validation passes. The pipeline does not need to wait for a user to click Publish manually.

Even so, the client must still track the deployment ID to its terminal state. Do not stop the pipeline as soon as upload returns HTTP `201`, because validation or publishing can still fail afterward.

### 7.3. FAILED: inspect errors and create a new deployment

When `FAILED`, the API may return an `errors` field. Read the error details, identify the affected component and file, and fix them in the build source.

Examples of root cause groups:

| Error group | Example | Mitigation |
| --- | --- | --- |
| Layout | Wrong GAV path or archive missing version directory | Fix Maven Repository Layout |
| Metadata | POM missing required fields or invalid version | Fix POM and rebuild |
| Artifact | Missing JAR, sources, or Javadoc | Configure task/plugin to produce required artifacts |
| Checksum | Missing `.md5`/`.sha1` or hash mismatch | Regenerate checksums from final bytes |
| Signature | Missing `.asc` or signature fails verification | Re-sign each content file and verify |
| Namespace | groupId outside authorized namespace | Check namespace and publisher permissions |

Do not edit uploaded files directly and do not assume a FAILED deployment can have its contents replaced. Fix the bundle locally, build a new archive, and upload to receive a new deployment ID.

If you need to submit a support request for a FAILED deployment, keep the deployment. Sonatype documentation notes you should not Drop a failed deployment while requesting support because associated files can be helpful for investigation.

## 8. Testing a VALIDATED deployment before publishing

A validated deployment can be used as a temporary repository to test dependencies before broad public release. This lets CI or a developer machine test a consumer while the artifact is not yet publicly published.

The API provides two download endpoint forms:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>
https://central.sonatype.com/api/v1/publisher/deployments/download/<relativePath>
~~~

- The endpoint with `<deploymentId>` fetches files from a specific deployment.
- The endpoint without an ID fetches files from any validated deployment containing the matching relative path.

Maven or Gradle can declare this repository with HTTP header authentication per [Manually Testing a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-api/). Use the Portal user token from a secret store; never put credentials into committed project files.

Run a smoke test:

1. Create a separate consumer project.
2. Declare the GAV of the component in the validated deployment.
3. Resolve the dependency via Portal's testing repository.
4. Compile and run code exercising the public API.
5. Check transitive dependencies and runtime resources.
6. Publish only after consumer tests pass and an authorized person approves.

Testing a validated deployment does not change its state to `PUBLISHED`; it merely provides an opportunity to test the artifact before public release.

## 9. Common misconceptions

| Misconception | Reality |
| --- | --- |
| HTTP `201` on upload means artifact is public | HTTP `201` means deployment was created and returned deployment ID; validation/publish remain |
| `PENDING` means validation has started | `PENDING` means waiting for the validation service to process |
| `VALIDATING` means the bundle is guaranteed to pass | Validation is in progress; outcome may be `VALIDATED` or `FAILED` |
| `VALIDATED` means component is on Maven Central | `VALIDATED` only confirms validation passed; with `USER_MANAGED` you still must Publish |
| Clicking Refresh reruns validation | Refresh only fetches the latest status |
| `AUTOMATIC` still requires clicking Publish | `AUTOMATIC` continues publishing automatically after validation passes |
| `PUBLISHED` means Search results appear immediately | Repository sync and search indexing can have different latencies |
| Re-uploading updates the old deployment | Every upload creates a new deployment; fixing the bundle and re-uploading gets a new ID |
| `FAILED` should be Dropped immediately to clean history | If Central Support investigation is needed, keep the FAILED deployment to preserve evidence |

## 10. Deployment tracking checklist

### After upload

- [ ] Record HTTP response and deployment ID.
- [ ] Store deployment name, publishing type, and GAV/PURLs.
- [ ] Do not treat the upload response as validation result.
- [ ] Put token in secret store and never print to logs.

### While PENDING or VALIDATING

- [ ] Check the exact deployment ID.
- [ ] Wait and poll in a controlled manner; do not re-upload duplicates just because it is waiting.
- [ ] Use Portal Refresh or Publisher API to reconcile.
- [ ] If delayed unusually long, check Central Status and logs.

### When VALIDATED

- [ ] Confirm GAV, components, and deployment name.
- [ ] Review validation results.
- [ ] Identify whether deployment uses `USER_MANAGED` or `AUTOMATIC`.
- [ ] With `USER_MANAGED`, complete review/consumer tests before Publishing.
- [ ] With `AUTOMATIC`, keep monitoring until PUBLISHING/PUBLISHED.

### When FAILED or PUBLISHED

- [ ] FAILED: read `errors`, fix bundle, and create a new deployment.
- [ ] Keep FAILED deployment if sending a support request.
- [ ] PUBLISHED: verify POM/JAR via repository paths.
- [ ] Run consumer smoke test from Maven/Gradle.
- [ ] Store deployment ID, terminal state, and release evidence.

## 11. Practice exercises

1. Upload a test bundle via Publisher API and save the returned deployment ID.
2. Call the status endpoint immediately after upload. Record `deploymentState` and explain why HTTP `201` does not prove validation passed.
3. Poll status until the deployment transitions to `VALIDATED` or `FAILED`. Record timestamps for each observation.
4. Compare `PENDING` and `VALIDATING`: which state is queued for processing, and which state is actively being processed by the validation service?
5. Upload a deployment with `USER_MANAGED`, observe `VALIDATED`, then manually publish and track `PUBLISHING` to `PUBLISHED`.
6. Read documentation on `publishingType=AUTOMATIC` and explain how its publish flow differs from `USER_MANAGED`.
7. Create a candidate deployment with a validation error in a test environment. Read the `errors` field, fix the bundle, and upload as a new deployment.
8. Use the manual testing endpoint to resolve a validated component from a Maven or Gradle project before publishing.

## 12. Self-assessment questions

1. How does `PENDING` differ from `VALIDATING`?
2. Why does `VALIDATED` not equate to `PUBLISHED`?
3. After HTTP `201` from the upload endpoint, what info should be saved to continue tracking?
4. Which HTTP method and endpoint does the Publisher API use to check deployment status?
5. How do `USER_MANAGED` and `AUTOMATIC` differ after validation passes?
6. When a deployment is `FAILED`, which field holds additional error details?
7. Why should you not re-upload the same bundle while a deployment is still `VALIDATING`?
8. How can dependencies from a validated deployment be tested before publishing?
9. If Portal UI displays a stale state, what should be checked to distinguish a display issue from actual state?
10. After `PUBLISHED`, which consumer checks still need to be performed?

## References

- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): deployment states definition, upload, status query, publish/drop, and manual testing.
- Sonatype — [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, Refresh, Validation Results, and Publish action.
- Sonatype — [Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): preparing bundles and tracking deployments via UI.
- Sonatype — [Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): automating upload, autoPublish, and waitUntil.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): artifact, POM, checksum, and signature requirements.
- Sonatype — [What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): old deployments purged from UI after 90 days.
- Sonatype — [Support](https://central.sonatype.org/pages/support/): service status and publishing support channels.
