# CI/CD Exercise: Designing a Pipeline with Authorization, Deduplication, and State Reconciliation

## 1. Exercise Context

You maintain the JVM library `telemetry-core` with the Maven coordinate:

~~~text
com.example:telemetry-core:1.5.0
~~~

The team wants to release a new version to Maven Central from a Git tag. The current pipeline simply runs `mvn deploy` and marks the job green when the command finishes. This approach carries three risks:

- Pull Requests or unreviewed source code could accidentally access the publishing token.
- Two concurrently running workflows could upload the same release multiple times.
- When a runner is interrupted after upload or after the Publish command, a retry does not know which state the deployment is already in and may repeat the operation.

The exercise requires designing a pipeline with three properties:

1. **Authorization:** only releases from protected tags can enter the publishing job; the publisher token is granted only to jobs with approval.
2. **Deduplication:** for a given repository/tag, only one active release process runs; workflow retries must resume the existing deployment.
3. **State reconciliation:** before uploading or publishing, the pipeline queries the release ledger and the Central Publisher API to decide the next step.

Examples use GitHub Actions, Maven, and the Central Publisher API. If using GitLab CI, Jenkins, or another platform, keep the same principles of authorization, concurrency locking, durable ledger, and state reconciliation.

### Learning Objectives

After this lesson, learners will be able to:

1. Separate Pull Request CI from release publishing.
2. Configure protected tags and environment approvals.
3. Restrict workflow permissions and store the Portal token in an environment secret.
4. Use concurrency groups to serialize releases.
5. Design an idempotency key and a durable release ledger.
6. Upload a bundle with publishingType USER_MANAGED and save the deployment ID.
7. Poll state, call Publish only when VALIDATED, and resume when PUBLISHING/PUBLISHED.
8. Handle timeouts, retries, duplicate webhooks, and ambiguous upload results.
9. Verify the release using an independent consumer project.

## 2. Final Outcome and Passing Criteria

A complete pipeline must produce an evidence chain:

~~~text
Protected Git tag
       |
       v
Commit SHA + build/test
       |
       v
Deployment bundle + SHA-256
       |
       v
Environment approval
       |
       v
Central upload + deployment ID
       |
       v
Publisher API: VALIDATED
       |
       v
Publish request + state polling
       |
       v
Publisher API: PUBLISHED
       |
       v
Clean Maven consumer verification
       |
       v
RELEASE_SUCCEEDED + release record
~~~

It does not pass if the pipeline only has BUILD SUCCESS, HTTP 201 after upload, or the VALIDATED state. Those states do not prove the artifact is public and usable by consumers.

## 3. Separation of Roles and Permissions

Do not grant the same permissions to code authors, reviewers, and the publishing job.

| Role | Allowed | Should Not Be Granted |
| --- | --- | --- |
| Contributor | Create branches, Pull Requests, edit source/POM/tests | Central token or Publish permission |
| CI verifier | Checkout, build, test, create bundle, save logs and checksums | Portal token, release GPG private key if the job does not sign |
| Release manager | Create/propose release tags per process | Self-approve a release they initiated if policy requires independence |
| Approver | Approve jobs using the `central-publish` environment | Edit source or secrets during release review |
| Publisher identity | Upload, view state, and Publish within authorized namespaces | Unnecessary organization/repository admin rights |
| Repository administrator | Manage rulesets, environment reviewers, and secrets | Use a personal account as a long-lived CI credential |

A Portal user token represents the user who created it. Use a dedicated publisher identity for CI, granted permission only to the namespaces needing publication. Do not use a developer's personal token in a shared repository secret.

## 4. Separating Pull Request CI from Release CI

### Pull Request / Branch CI

Pull Requests must verify code quality:

- Compile, unit tests, and integration tests.
- Check POM, dependencies, licenses, and API compatibility per project policy.
- Trial-build artifacts or bundles if structure verification is needed.
- Do not call the Publisher API.
- Do not receive the Portal token or signing secrets.

Code from forks or untrusted branches can run in this job without having publishing permissions.

### Release CI

Runs only on a protected release Git tag, for example `v1.5.0`:

- Verify the tag, commit SHA, and Maven version.
- Rebuild/retest from the exact commit.
- Create the bundle and checksums.
- Upload the bundle after environment approval is granted.
- Save the deployment ID.
- Monitor validation, Publish, and PUBLISHED.
- Run consumer verification and record the release record.

Do not rely on a single `if` condition as a security boundary. Combine protected tags/rulesets, minimal workflow permissions, environment protection, and secret scoping.

## 5. Protecting Release Git Tags

In repository settings, create a ruleset or tag protection for the release pattern, for example:

~~~text
v*
~~~

Policy should require:

- Only release managers or release automation can create tags.
- Tags cannot be force-updated or arbitrarily deleted.
- Tags point to commits that passed review and CI.
- The commit used for building must match the tag's exact commit.
- The Maven version in the effective POM must match the tag version after stripping the `v` prefix.

Example verification in shell:

~~~bash
set -eu

TAG="$GITHUB_REF_NAME"
TAG_COMMIT="$(git rev-parse "$TAG^{commit}")"

if [ "$TAG_COMMIT" != "$GITHUB_SHA" ]; then
  echo "Tag does not point to the workflow commit"
  exit 1
fi

EXPECTED_VERSION="${TAG#v}"
ACTUAL_VERSION="$(mvn -q help:evaluate \
  -Dexpression=project.version -DforceStdout)"

if [ "$ACTUAL_VERSION" != "$EXPECTED_VERSION" ]; then
  echo "Tag/POM version mismatch"
  exit 1
fi
~~~

With multi-module builds, do not assume every module shares the same version. Check the effective GAV of each publication/module and save the corresponding manifest.

## 6. Configuring a GitHub Environment for Release Approval

Create an environment named:

~~~text
central-publish
~~~

In Settings → Environments:

1. Restrict deployment branches/tags to protected release tags.
2. Add Required reviewers who are release managers or an authorized team.
3. Enable Prevent self-review if policy requires initiators not to self-approve.
4. Store the `CENTRAL_AUTH_B64` secret in the environment, not as a repository-wide secret if only the release job needs it.
5. Store the release ledger's secret separately if the ledger requires authentication.

A job declaring `environment: central-publish` will have to pass protection rules before running and before accessing environment secrets. Thus, the PR verifier cannot read publishing tokens.

Note that the availability of Required reviewers depends on the repository type and GitHub plan. Confirm this feature is enabled for your actual repository. https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments

### Central Portal Token

The Publisher API uses a user token. Sonatype instructs generating a token in the Central Portal; the token's username and password values are joined with a colon and Base64-encoded. Requests send:

~~~text
Authorization: Bearer <base64(username:password)>
~~~

The `CENTRAL_AUTH_B64` secret in the example is that Base64 string. Do not store usernames/passwords or tokens in POMs, source code, workflow YAML, artifact bundles, or logs.

## 7. Serializing Releases with Concurrency

Two concurrent runs could both upload the same GAV. Use a shared concurrency group for all Central publishing workflows in the repository:

~~~yaml
concurrency:
  group: central-publishing-${{ github.repository }}
  queue: max
  cancel-in-progress: false
~~~

Meaning:

- Only one workflow in the group runs at a time.
- `queue: max` allows up to 100 workflows to queue in the group instead of replacing older pending runs as the default behavior does.
- `cancel-in-progress: false` avoids canceling a release currently uploading or publishing.
- Other workflows in the same repository must use the same group name if they also publish to Central.

Concurrency is a coordination lock within a GitHub repository. It is not idempotency and does not create an organization-wide lock across multiple repositories. If multiple repositories share a publisher identity/namespace, use a shared release coordinator or external distributed lock outside GitHub concurrency.

Do not enable `cancel-in-progress: true` for jobs with publishing side effects. Canceling a runner does not reliably cancel an in-flight deployment at the Portal. https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency

## 8. Idempotency: One Logical Deployment Per Release

Idempotency means re-running the same release request does not create an additional new deployment and does not re-execute the Publish operation when the prior deployment has already progressed further.

Create a stable idempotency key:

~~~text
<repository>:<git-tag>
~~~

Example:

~~~text
example-org/telemetry-core:v1.5.0
~~~

Also store immutable attributes:

- Git commit SHA.
- Expected GAV/PURL.
- SHA-256 of the bundle.
- Deployment name.
- Deployment ID returned by the Portal.
- Publishing type.
- Latest state and timestamp.
- CI run ID/URL and approver.

If the same key has a different commit or bundle digest, the pipeline must fail with a conflict error. Do not reuse an old deployment for new content under the same tag.

### Upload API Does Not Replace a Release Ledger

The Publisher API describes `name` and `publishingType` parameters for upload, but the API documentation does not publish an `Idempotency-Key` guaranteeing that duplicate upload requests return the same deployment ID. The deployment name helps operators identify deployments; it should not be treated as a server-guaranteed deduplication key.

Therefore, do not blindly retry POST upload when the response times out. Save the ID immediately upon receipt, and if the request outcome is ambiguous, reconcile via the Deployments page/API before deciding to send a new request. https://central.sonatype.org/publish/publish-portal-api/

## 9. Designing a Durable Release Ledger

Runner filesystems, shell variables, or workflow outputs are insufficient as the sole state store. Runners can be killed, jobs can be retried, and temporary artifacts can expire.

A release ledger can be a database, an object store supporting conditional writes, or an internal service. Minimum requirements:

- Has a unique constraint/atomic create by idempotency key.
- Has a lock/lease so two jobs cannot claim the same release simultaneously.
- Stores commit SHA, bundle digest, and deployment ID.
- Has timestamps, state, CI run, and errors.
- Can be read back after the runner/job ends.
- Only the publisher workflow can write; approvers/auditors can read.

### Internal State Machine

| Ledger state | Meaning | Action on Workflow Rerun |
| --- | --- | --- |
| PREPARED | Bundle inspected, upload not yet sent | Can begin upload |
| UPLOAD_IN_FLIGHT | Upload intent recorded, ID not yet confirmed | Reconcile Portal; do not automatically re-POST upload |
| UPLOADED | Deployment ID saved | Query state by ID |
| VALIDATED | Portal validation passed | After approval, can Publish |
| PUBLISH_IN_FLIGHT | Publish request sent, response may be unclear | Query state; do not blindly re-POST |
| PUBLISHING | Portal is syncing | Continue polling by ID |
| PUBLISHED | Portal confirmed publish | Skip upload/Publish; run consumer verification |
| CONSUMER_VERIFIED | Consumer test passed | Record RELEASE_SUCCEEDED |
| FAILED | Portal or mandatory gate failed | Save errors and halt for investigation |
| PUBLISHED_BUT_UNVERIFIED | Published but consumer test not yet passed | Investigate; do not re-upload same GAV |

Before sending the upload, atomically record `UPLOAD_IN_FLIGHT`. After the API returns the deployment ID, record `UPLOADED` and the ID immediately. If the runner dies between these two steps, the ledger shows the request is in an ambiguous state; find the matching deployment in the Portal by deployment name, GAV/PURL, and timestamp.

Do not automatically delete ledger entries or FAILED deployments to “clean up” before preserving evidence.

## 10. Preparing Maven to Build a Bundle Without Uploading

Routine test jobs running on Pull Requests do not need the Portal token. When the release job is approved, it builds again from the tag and produces a signed bundle.

Example Maven plugin configuration in the POM:

~~~xml
<properties>
    <central.skipUpload>false</central.skipUpload>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <skipUpload>${central.skipUpload}</skipUpload>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

In the release job, run:

~~~bash
mvn -B -ntp -Dcentral.skipUpload=true clean deploy
~~~

The `central.skipUpload` property is a project property passed to the `skipUpload` configuration. The plugin will stage artifacts and create the bundle while skipping the upload step. The default bundle typically resides at:

~~~text
target/central-publishing/central-bundle.zip
~~~

Verify the bundle exists, extracts cleanly, and has the right structure before calling the Publisher API:

~~~bash
test -s target/central-publishing/central-bundle.zip
unzip -t target/central-publishing/central-bundle.zip
sha256sum target/central-publishing/central-bundle.zip
~~~

The plugin does not automatically fulfill every publishing prerequisite. Sources/Javadoc JARs, GPG signatures, and POM metadata must still be prepared per publishing requirements. Because the release job generates signatures, the signing key/passphrase must only be granted to jobs that passed environment protection; do not give them to the Pull Request verifier. https://central.sonatype.org/publish/publish-portal-maven/

## 11. Sample GitHub Actions Workflow

The example below illustrates the boundary between verify and publish. Action version tags are illustrative only; in production, pin actions to reviewed commit SHAs.

~~~yaml
name: Maven Central release

on:
  pull_request:
    branches: [main]
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  verify:
    if: github.event_name == 'pull_request' || startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Verify source and tests
        run: mvn -B -ntp clean verify

  publish:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    needs: verify
    runs-on: ubuntu-latest
    environment:
      name: central-publish
    concurrency:
      group: central-publishing-${{ github.repository }}
      queue: max
      cancel-in-progress: false
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Validate release tag and version
        run: ./ci/verify-release-ref.sh

      - name: Import release signing key
        env:
          SIGNING_KEY_B64: ${{ secrets.GPG_PRIVATE_KEY_B64 }}
        run: |
          set +x
          printf '%s' "$SIGNING_KEY_B64" | base64 --decode | gpg --batch --import

      - name: Build signed bundle without upload
        env:
          GPG_PASSPHRASE: ${{ secrets.GPG_PASSPHRASE }}
        run: mvn -B -ntp -Dcentral.skipUpload=true clean deploy

      - name: Publish or resume Central deployment
        env:
          CENTRAL_AUTH_B64: ${{ secrets.CENTRAL_AUTH_B64 }}
          RELEASE_LEDGER_URL: ${{ vars.RELEASE_LEDGER_URL }}
          RELEASE_LEDGER_TOKEN: ${{ secrets.RELEASE_LEDGER_TOKEN }}
        run: |
          set +x
          ./ci/central-release.sh \
            --bundle target/central-publishing/central-bundle.zip \
            --repository "$GITHUB_REPOSITORY" \
            --tag "$GITHUB_REF_NAME" \
            --commit "$GITHUB_SHA"
~~~

`central-release.sh` is the exercise's adapter, which must be implemented following the algorithm in the upcoming sections and connected to the organization's release ledger. The workflow does not supply tokens to the `verify` job; environment approval must complete before the `publish` job runs and reads secrets.

The publish job rebuilds from the exact verified commit to sign and package the bundle. If the organization uses a remote signing service, replace the key import step with the managed signer mechanism; do not export private keys into artifacts.

The GPG variable names in the workflow are examples. Configure the Maven GPG plugin or actual signer to accept the passphrase through a supported secret mechanism in batch/CI mode; do not assume the plugin automatically reads arbitrary environment variables and do not pass the passphrase directly on the command line.

## 12. Permission Analysis of the Sample Workflow

| Component | Has Secrets? | Why |
| --- | --- | --- |
| Pull Request verifier | No | PR source code must not access publisher credentials |
| Tag verifier | No | Only builds/tests and confirms commit |
| Publish job before approval | Not yet running | Environment protection holds the job awaiting reviewer |
| Publish job after approval | Has required Central token and signing credentials | Executes publishing side effects |
| Release ledger | Has its own credential if required by the ledger | Stores and reads durable deployment state |

Keep `permissions: contents: read` if the workflow does not need to write tags, create releases, or update the repository. Do not grant `write-all` merely for convenience.

Scripts invoked after secrets are granted must belong to a trusted commit/tag. Do not download and execute scripts from unpinned URLs, PR artifacts, or unreviewed branches in jobs that hold publishing secrets.

## 13. Uploading the Bundle and Saving the Deployment ID

The Central Publisher API accepts bundles via:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

The request uses `multipart/form-data`, with a part named `bundle`. Two useful query parameters:

- `name`: human-readable name for the deployment.
- `publishingType`: `USER_MANAGED` or `AUTOMATIC`.

In this exercise, select `USER_MANAGED` so the pipeline only calls Publish after the deployment is VALIDATED and the job has passed the approval gate.

Generate a deterministic deployment name from service, tag, and short commit, for example:

~~~text
telemetry-core-v1.5.0-a1b2c3d
~~~

Keep the deployment name within URL-safe characters such as lowercase letters, digits, and hyphens; if using names with spaces or special characters, URL-encode query parameters instead of concatenating strings directly.

Example request:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_AUTH_B64}" \
  --form "bundle=@target/central-publishing/central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED&name=${DEPLOYMENT_NAME}"
~~~

The API returns HTTP 201 and a plain-text body containing the deployment ID. Do the following:

1. Verify the HTTP status is 201.
2. Read the deployment ID from the response body.
3. Write the ID to the release ledger immediately, along with the idempotency key, commit, and bundle SHA-256.
4. Record state `UPLOADED`.
5. Never print the Authorization header or token to logs.

A deterministic deployment name aids reconciliation when an upload result is ambiguous; it does not by itself prevent the server from creating a new deployment. https://central.sonatype.org/publish/publish-portal-api/

## 14. Idempotent Upload Algorithm

The pseudocode below describes how the `central-release.sh` adapter should behave:

~~~text
key = repository + ":" + tag
bundleSha = SHA256(bundle)
deploymentName = service + tag + shortCommit

acquire_atomic_lock(key)
record = ledger.read(key)

if record exists:
    if record.commit != currentCommit:
        fail "tag is already bound to another commit"
    if record.bundleSha != bundleSha:
        fail "tag is already bound to another bundle"

    if record.deploymentId exists:
        continue_with_existing_deployment(record.deploymentId)
        return
    else if record.state == UPLOAD_IN_FLIGHT:
        reconcile_portal_by_name_and_time(deploymentName)
        do_not_upload_again_automatically()
        return
    else if record.state != PREPARED:
        fail "record requires explicit operator recovery"
else:
    ledger.create_atomically(
        key,
        state = PREPARED,
        commit = currentCommit,
        bundleSha = bundleSha,
        deploymentName = deploymentName
    )

ledger.update(key, state = UPLOAD_IN_FLIGHT)
deploymentId = portal.upload(bundle, USER_MANAGED, deploymentName)
ledger.update(key, state = UPLOADED, deploymentId = deploymentId)
~~~

The lock must be held while checking/claiming the release so two workflows cannot both observe “no record yet” and both upload. Use a unique constraint or compare-and-set; do not use a local temporary file as a distributed lock.

### Failure Window Between Upload and Saving the ID

There is one scenario that simple retries cannot solve:

1. The Portal receives the bundle and creates a deployment.
2. The runner loses connectivity before receiving the body containing the deployment ID, or crashes before writing the ID to the ledger.
3. The ledger remains in `UPLOAD_IN_FLIGHT`.

In that case, do not immediately send another POST upload. Use the Portal Deployments page or the API's deployments list to search by deployment name, timestamp, PURL/GAV, and publisher account. If a unique matching deployment is identified, record the ID in the ledger and resume. If it cannot be distinguished with certainty, halt for operator reconciliation.

This is how to handle ambiguous outcomes; there is no basis to assume the upload API automatically deduplicates by name.

## 15. Re-Reading State Before Calling Publish

Status endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Example:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_AUTH_B64}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}"
~~~

The response contains `deploymentId`, `deploymentName`, `deploymentState`, `purls`, and `errors` on failure. Always verify that the returned ID matches the ID in the ledger.

| Portal state | Adapter Action |
| --- | --- |
| PENDING | Wait and poll again |
| VALIDATING | Wait and poll again |
| VALIDATED | Check release record/approval; only then call Publish |
| PUBLISHING | Do not call Publish again; continue polling |
| PUBLISHED | Skip upload/Publish; proceed to consumer verification |
| FAILED | Save errors, preserve deployment, and halt for investigation |

Do not make decisions based on old logs or environment variables from a previous run. Reruns must read the latest state from the Publisher API.

## 16. Calling Publish Exactly Once Based on State

For a VALIDATED USER_MANAGED deployment, the Publish endpoint is:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Example:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_AUTH_B64}" \
  "https://central.sonatype.com/api/v1/publisher/deployment/${DEPLOYMENT_ID}"
~~~

The API returns HTTP 204 when the Publish request is accepted. HTTP 204 does not replace re-reading state; right afterward the deployment typically transitions to PUBLISHING.

Before POSTing, the adapter must read state:

~~~text
if state == VALIDATED:
    ledger.write(PUBLISH_IN_FLIGHT)
    POST publish once
    read status again
elif state == PUBLISHING:
    skip POST and continue polling
elif state == PUBLISHED:
    skip POST and continue to consumer test
elif state == FAILED:
    stop and preserve errors
else:
    wait until state changes or timeout
~~~

If POST Publish times out or drops the response, re-read status before retrying. If the state is PUBLISHING/PUBLISHED, do not resend. If still VALIDATED, check the outcome of the prior request and apply controlled retries per the runbook; do not run an infinite POST loop.

## 17. Bounded State Polling and Resuming After Timeout

A poller needs:

- A bounded polling interval.
- An overall deadline.
- HTTP status checking and JSON parsing.
- Immediate handling of `FAILED`.
- Saving state/timestamp after each observation.
- Retaining the deployment ID if the wait times out.

Example Bash logic:

~~~bash
deadline=$((SECONDS + 1800))

while [ "$SECONDS" -lt "$deadline" ]; do
  response="$(curl --fail-with-body --silent --show-error \
    --request POST \
    --header "Authorization: Bearer ${CENTRAL_AUTH_B64}" \
    "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}")"

  state="$(printf '%s' "$response" | jq -r '.deploymentState')"
  printf 'Deployment state: %s\n' "$state"

  case "$state" in
    PUBLISHED)
      exit 0
      ;;
    FAILED)
      printf '%s\n' "$response" | jq '.errors'
      exit 1
      ;;
    PENDING|VALIDATING|VALIDATED|PUBLISHING)
      sleep 10
      ;;
    *)
      echo "Unknown deployment state"
      exit 1
      ;;
  esac
done

echo "Polling deadline reached; keep deployment ID and resume later"
exit 2
~~~

This is an illustrative state poller. In a real adapter, handle VALIDATED and call Publish per section 16; the poller only waits for PUBLISHED once Publish has been accepted. A timeout exit code must leave the ledger preserving the state and deployment ID, without triggering a new upload.

## 18. Consumer Verification and Release Record

After the API confirms PUBLISHED, run an independent consumer project:

~~~bash
VERIFY_REPO="$(mktemp -d)"
mvn -B -U \
  -Dmaven.repo.local="$VERIFY_REPO" \
  -f ci/consumer-smoke/pom.xml \
  clean verify
~~~

The consumer project declares the exact release GAV. Do not run `mvn install` on the producer before the test, do not use the same Maven Reactor, and do not use a cache already containing artifacts from a previous run. If the consumer test does not resolve immediately, retry within bounds to account for propagation; if it still fails, record `PUBLISHED_BUT_UNVERIFIED`.

Minimum release record:

~~~json
{
  "idempotencyKey": "example-org/telemetry-core:v1.5.0",
  "repository": "example-org/telemetry-core",
  "tag": "v1.5.0",
  "commit": "<full-commit-sha>",
  "gav": "com.example:telemetry-core:1.5.0",
  "bundleSha256": "<bundle-sha256>",
  "deploymentName": "telemetry-core-v1.5.0-a1b2c3d",
  "deploymentId": "<central-deployment-id>",
  "portalState": "PUBLISHED",
  "consumerVerification": "PASS",
  "ciRun": "<workflow-run-url>",
  "approvedBy": "<reviewer>",
  "completedAt": "<utc-timestamp>",
  "releaseStatus": "RELEASE_SUCCEEDED"
}
~~~

Do not record Central tokens, passwords, private keys, or passphrases in the record. Retain the record alongside SBOM, provenance, checksums, and CI evidence according to the organization's retention policy.

## 19. Failure Tests: Proving the Pipeline Can Resume

A pipeline only proves idempotency after deliberately testing interruption scenarios. Execute on a sandbox namespace or test bundle not yet released to production.

| Simulated Scenario | How to Inject Failure | Mandatory Outcome |
| --- | --- | --- |
| Two workflows receive the same tag | Dispatch/re-run the same release twice nearly simultaneously | Concurrency lets only one publisher job run; ledger has only one key |
| Same tag, different bundle digest | Change build contents while keeping the tag in test environment | Ledger reports conflict; does not upload |
| Runner dies after upload | Stop job after HTTP 201 but before saving ID | Ledger holds UPLOAD_IN_FLIGHT; rerun reconciles Portal, does not blindly re-POST upload |
| Runner dies after saving ID | Stop job after writing UPLOADED | Rerun queries the exact deployment ID |
| Portal is VALIDATING | Resume while API returns VALIDATING | Continues polling, does not upload again |
| Runner dies after Publish request | Kill job after HTTP 204 but before saving state | Rerun reads status; if PUBLISHING/PUBLISHED, does not call Publish again |
| Portal returns FAILED | Use a test bundle with validation errors | Saves errors, preserves deployment, and halts |
| Reviewer rejects approval | Reject environment deployment | Job does not run; environment secret is not granted to the job |
| Consumer test fails after PUBLISHED | Use a consumer test declaring wrong API/dependency | Records PUBLISHED_BUT_UNVERIFIED; does not re-upload same GAV |

### Testing Concurrency

Create two workflow runs for the same tag or same key. Confirm:

- Only one job can hold the release ledger lock.
- The second job waits on concurrency or fails to claim the ledger.
- Two deployment IDs are never recorded for the same idempotency key.
- If one job has already reached PUBLISHED, the remaining job only proceeds with consumer verification/reading the record.

GitHub concurrency queues runs within the same repository; the ledger is what protects logical release uniqueness, even when jobs run from a different workflow.

### Testing the Ambiguous Upload Window

In a test environment, have the adapter record UPLOAD_IN_FLIGHT and then simulate losing the response after the request is sent. On rerun, the adapter must detect that the record lacks a deployment ID and enter the reconcile step. It must not automatically re-call upload merely because the ledger does not yet have an ID.

If the Portal has a single deployment matching the deterministic name, GAV/PURL, and timestamp, write the deployment ID to the ledger and resume. If multiple results exist or it cannot be determined, halt for an operator to choose the right deployment.

## 20. When Approval Is Needed After Portal Validation

The sample workflow uses one approval gate before upload. This works well when reviewers approve the tag, commit, test report, and release plan before the pipeline creates external side effects.

Some organizations require approvers to review Portal validation results before allowing Publish. In that case, split the flow into two jobs:

1. `stage`: uploads the deployment with `USER_MANAGED`, saves the ID, and waits for VALIDATED.
2. `publish`: uses the `central-publish` environment with required reviewers; after approval, re-reads status by ID and calls Publish only if the state is still VALIDATED.

The stage job also needs its own environment restricting release tags, workflow permissions, and secret scope. Note that a Central user token may carry both upload and Publish permissions for the user's namespaces; environment approval on the publish job does not automatically narrow the API token permissions granted to the stage job. Without a separate appropriately scoped token/identity, the stage job's code and environment must be protected as a sensitive job.

If the organization does not require post-validation approval, use a single pre-upload approval as in the sample workflow, or use the Maven plugin with `autoPublish=true` and `waitUntil=published`. Do not mix the two models without clearly defining who holds authority over publication timing.

## 21. Common Design Mistakes

| Bad Design | Risk | Fix |
| --- | --- | --- |
| Putting Central token in a repository secret available to all jobs | PR/fork or verifier script could access credentials | Place in an environment secret of the publisher job |
| Relying only on `if: startsWith(tag)` for protection | Workflow conditions do not replace tag rulesets and environment reviews | Combine protected tags, environment protection, and secret scoping |
| Using `cancel-in-progress: true` for publish | Runner gets canceled mid-upload/Publish while Portal keeps processing | Set false and resume by deployment ID |
| Using concurrency as idempotency | Workflow rerun after prior job completes can still re-upload | Use a durable ledger with a unique key |
| Storing deployment ID only in a shell variable | Lost when runner/job terminates | Store in a durable ledger |
| Re-POSTing upload on timeout | Portal may have received the request and created a deployment | Reconcile by deployment name/GAV/time first |
| Re-POSTing Publish on response timeout | Deployment may have transitioned to PUBLISHING | Read status before deciding |
| Marking success at VALIDATED | Artifacts are not yet public | Pass the publish gate only when state is PUBLISHED |
| Using the producer's Maven local repository for testing | Consumer test might pick up local artifacts | Use a separate project and fresh cache |
| Reusing the same key for a tag while accepting a different digest | One release identity gets bound to two contents | Fail closed when commit/digest differs |
| Automatically dropping FAILED deployments before saving errors | Loses evidence supporting investigation | Save errors and preserve deployment when support is needed |
| Assuming GitHub concurrency locks multiple repositories | Two repos can still publish in parallel | Use a shared coordinator/distributed lock |

## 22. Step-by-Step Hands-On Guide

Perform sequentially in a test repository:

1. **Set up permissions:** create a tag ruleset, `central-publish` environment, required reviewers, and environment secrets.
2. **Separate CI:** create a PR verifier without the Portal token; confirm workflows from forks cannot read secrets.
3. **Prepare Maven:** configure the plugin so `skipUpload` can be enabled via property; confirm the bundle builds without uploading.
4. **Add concurrency:** configure a shared group, `queue: max`, and `cancel-in-progress: false` for the publisher job.
5. **Create ledger:** implement atomic create/lock, storing idempotency key, commit, bundle digest, deployment name, deployment ID, and state.
6. **Upload:** call Publisher API with `USER_MANAGED`; save the deployment ID immediately upon receiving HTTP 201.
7. **Poll validation:** read state by deployment ID; handle PENDING/VALIDATING/VALIDATED/FAILED.
8. **Publish:** call Publish only when state is VALIDATED and the approval gate has passed.
9. **Resume:** if state is PUBLISHING/PUBLISHED, skip Publish and continue to the appropriate step.
10. **Consumer test:** after PUBLISHED, run the consumer project with a clean Maven repository cache.
11. **Failure injection:** test at least two duplicate runs, an ambiguous upload timeout, and a Publish timeout.
12. **Audit:** export the release record, deployment ID, bundle SHA-256, commit, approval, and consumer test results.

### Required Deliverables

- Workflow YAML with PR verifier and protected publish job.
- POM/plugin config building the bundle without uploading.
- Preflight script for tag/version and bundle checksum.
- Publisher API adapter with upload, status polling, and Publish.
- Release ledger schema/API with a unique idempotency key.
- Test case table covering duplicate runs, timeouts, FAILED, and resume.
- An illustrative release record showing PUBLISHED and consumer verification PASS.

No commercial artifacts or production versions need to be published to complete the exercise. You may use a sandbox namespace and test version per team policy.

## 23. Evaluation Criteria

| Criterion | Passed When |
| --- | --- |
| Least privilege | PR verifier lacks Portal token or signing key |
| Release authorization | Only protected tags enter the publisher job; environment approval is enforced |
| Tag integrity | Commit SHA and Maven version match the release tag |
| Build evidence | Has test results, bundle, and SHA-256 |
| Concurrency | Two publisher jobs in the same group do not run simultaneously; releases are not canceled mid-flight |
| Idempotency | Same key/commit/digest does not create a new deployment on rerun |
| Conflict detection | Same key with different commit/digest is rejected |
| Upload recovery | Ambiguous timeout leads to reconciliation, not automatic re-POST |
| State handling | Reads state API; calls Publish only on VALIDATED; PUBLISHING/PUBLISHED do not repeat Publish |
| Failure handling | FAILED saves errors and preserves deployment when needed |
| Consumer verification | Tested from a separate project with a clean cache after PUBLISHED |
| Auditability | Release record links tag, commit, bundle digest, deployment ID, approver, and results |

A pipeline is evaluated highly when it can prove these conditions with logs, ledger records, and test runs, not merely verbal descriptions.

## 24. Self-Check Exercises

**Question 1.** Why must the PR verifier not have the Central token?

*Answer:* PR code may come from forks or unreviewed changes. Never grant publishing credentials to jobs executing such code.

**Question 2.** What does a GitHub environment with Required reviewers protect?

*Answer:* The job must be approved before running and accessing environment secrets; it provides an approval gate for publishing operations.

**Question 3.** Does a concurrency group replace a release ledger?

*Answer:* No. Concurrency serializes jobs within a repository/group scope; the ledger preserves idempotency and state across runs.

**Question 4.** Why is a deterministic deployment name insufficient to prevent duplicate uploads?

*Answer:* The API documents name as a deployment label and does not promise request deduplication by name. A unique key and ledger are required; ambiguous timeouts must reconcile.

**Question 5.** What does HTTP 201 from upload indicate?

*Answer:* The Portal accepted the bundle and returned a deployment ID; it does not prove validation or publishing completed.

**Question 6.** When the status API returns VALIDATED, what is the next step?

*Answer:* Confirm the approval gate and release record; then call Publish for that exact deployment ID.

**Question 7.** The Publish API times out, but status returns PUBLISHING. Do you send POST Publish again?

*Answer:* No. Continue polling the state of the existing deployment.

**Question 8.** The runner dies after upload, but the ledger does not yet have a deployment ID. What should you do?

*Answer:* Keep UPLOAD_IN_FLIGHT, find the matching deployment via Portal/API by name, GAV/PURL, and timestamp; do not blindly re-upload.

**Question 9.** Why does consumer verification need a clean Maven cache?

*Answer:* To avoid resolving from already installed artifacts or stale caches, thereby confirming consumers download the release from the public repository.

**Question 10.** Which conditions allow recording RELEASE_SUCCEEDED?

*Answer:* Portal state is PUBLISHED, consumer verification passed, and complete release evidence is saved.

## 25. Official References

- Sonatype Central — Publisher API (upload, publishingType, status, Publish): https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Maven Plugin (skipUpload, autoPublish, waitUntil): https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- GitHub Docs — Managing Environments for Deployment: https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments
- GitHub Docs — Workflow Syntax and Concurrency: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency
- GitHub Docs — Deploying with GitHub Actions: https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/control-deployments

**Key takeaways:** authorization keeps secrets out of PRs; environment approval controls who authorizes releases; concurrency prevents publisher jobs from running simultaneously in the same group; the release ledger preserves idempotency across runs; Publisher API state determines the next step. Only when the deployment is PUBLISHED, independent consumer tests pass, and the release record is saved does the pipeline record RELEASE_SUCCEEDED.
