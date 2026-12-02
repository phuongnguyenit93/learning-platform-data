# Store deployment id, checksums, and validation results for traceability

A JVM library release pipeline should not end at the line **BUILD SUCCESS**. When an incident occurs after release, the team needs to answer: which source commit produced the artifact, which workflow and toolchain ran the build, which files were uploaded, what is each file's checksum, which deployment ID Central Publisher Portal generated, what validation returned, who approved publishing, and how consumers verified the release.

That data forms the **release evidence**. Evidence must link source, build, artifact, deployment, and validation results using stable identifiers. Storing only CI logs or only a deployment ID leaves the team without the data needed to identify which binary was released and reconstruct the process during an investigation.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module. It covers designing a release record, computing and verifying checksums, saving the deployment ID, collecting Portal/CI results, attaching provenance, and preserving evidence across multiple jobs.

## 1. Purpose of a release evidence record

Each release needs a record tied to one exact release run and exact artifact contents. Example GAV:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

A minimal record must answer the following questions:

| Data group | Information to store | What it is used for |
| --- | --- | --- |
| Source | Repository, commit SHA, tag, branch, and working tree status | Identify the source that produced the release. |
| Build | Workflow/job/run ID, timestamp, builder/runner, JDK, Maven/Gradle, and plugin versions | Reconstruct the build environment and process. |
| Coordinates | groupId, artifactId, version, classifier, and extension | Identify the exact released components. |
| Artifact | Path, size, SHA-256, signature, and signing key fingerprint | Verify file bytes and signing source. |
| Bundle | Archive filename, size, SHA-256, and internal file manifest | Identify the exact archive sent to Portal. |
| Portal | Deployment ID, deployment name, publishing type, upload timestamp, and PURLs | Link the build with the Central deployment. |
| Validation | Portal state, validation errors, CI reports, and policy check results | Prove which checks the release passed. |
| Approval | Approver/role, timestamp, decision, and change/release ticket reference | Trace the release decision. |
| Publication | PUBLISHED status, verification timestamp, and repository URL | Confirm the release was distributed. |
| Consumer | Maven/Gradle, JDK, dependency tree, and smoke test results | Confirm an independent consumer can use the artifact. |

Not every field can come from a single API. Source/build metadata comes from CI; checksums come from actual files; deployment ID and state come from Central Publisher Portal; approval comes from the approval system; consumer tests come from the post-verification job. The pipeline must aggregate these sources into one consistent record.

## 2. Distinguishing types of evidence

The following types of data are related but do not replace one another:

| Evidence | What does it confirm? | What does it NOT prove by itself? |
| --- | --- | --- |
| Deployment ID | Portal created a deployment for tracking. | Does not prove the bundle passed validation or was published. |
| Deployment state | Current processing state in Portal. | Does not prove source commit or exact bytes unless linked to checksum/build records. |
| SHA-256 checksum | Current file has the same digest as the recorded file. | Does not confirm who created the file or whether the file is safe. |
| GPG/PGP signature | Contents match the signature created by the corresponding key. | Does not verify key identity if fingerprint is untrusted; does not prove code is bug-free. |
| Build provenance/attestation | Links artifact digest to source, builder, and described build process. | Does not guarantee source or builder was not compromised. |
| CI test/scanner report | Specific checks ran and results were saved. | Does not prove every scenario was tested. |
| Approval record | Authorized person made a decision per procedure. | Does not replace technical validation or consumer tests. |
| Consumer test | An independent environment resolved and used the artifact in the tested scenario. | Does not prove compatibility across all OSes/JDKs/configurations. |

A trustworthy release record combines these pieces of evidence and explicitly states the source of each result. For example, PUBLISHED is a Portal state; tests=PASSED is a CI result; signatureVerified=true is the pipeline's GPG verification result.

## 3. Creating a unique identifier for the release

The deployment ID returned by Central Publisher Portal is the most important link key between CI and Portal. When uploading a bundle via the Publisher API, the endpoint returns the deployment ID as text. Save the ID immediately upon receipt, before moving to polling or approval jobs.

A release record should include all of:

- **GAV/PURLs:** identify components inside the bundle.
- **Source commit:** commit SHA built.
- **CI run ID:** identifier of the release run.
- **Deployment ID:** deployment identifier on Central Portal.
- **Bundle SHA-256:** digest of the exact uploaded archive.

The deployment name should be human-readable and can include the GAV and CI run ID, e.g.:

~~~text
retry-client-1.6.0-run-8421
~~~

The deployment name is a label for humans to search in Portal; it does not replace the deployment ID and is not a duplicate-upload prevention mechanism. A retry can create another deployment even with the same name.

For multi-module releases, one deployment can contain multiple components. Store all PURLs or the full GAV list rather than only the main module's artifactId. If there is a BOM, parent POM, and multiple JARs, the record must reflect every component submitted.

## 4. Computing checksums for the bundle and each artifact

Compute digests after artifacts are completely built, signed, and packaged. If a single byte changes after computing checksums, recompute digests and regenerate the corresponding release evidence.

### Bundle checksum

For workflows uploading a ZIP bundle:

~~~bash
sha256sum build/central-bundle.zip \
  > release-evidence/central-bundle.sha256
~~~

Store all of:

- Bundle name and size.
- Bundle SHA-256.
- Timestamp when digest was computed.
- Commit/run ID that produced the bundle.
- Evidence file path.

This is the digest of the uploaded archive. If using a Maven plugin that uploads automatically without retaining an output archive, record checksums for each artifact before the plugin sends them; if the plugin creates a bundle file to keep, hash that exact bundle file.

### Per-file checksums in Maven Repository Layout

Suppose final files are staged in **build/central-staging/**:

~~~bash
mkdir -p release-evidence

(
  cd build/central-staging
  find . -type f -print0 | sort -z | xargs -0 sha256sum
) > release-evidence/artifacts.sha256
~~~

This manifest records the digest of every file in the staging tree, including POM, JAR, Sources/Javadoc, and existing signature/checksum files. This is an internal evidence file, not a sidecar checksum to upload to Maven Central.

Re-verify after copying or restoring artifacts:

~~~bash
(
  cd build/central-staging
  sha256sum --check ../../release-evidence/artifacts.sha256
)
~~~

Relative paths inside the checksum file must match the directory used to run sha256sum --check. If storing evidence in another location, adjust the working directory or regenerate the checksum file from the appropriate staging root.

On Windows PowerShell, you can compute per-file digests:

~~~powershell
Get-FileHash .\build\central-bundle.zip -Algorithm SHA256
Get-FileHash .\build\central-staging\com\acme\platform\retry-client\1.6.0\retry-client-1.6.0.jar -Algorithm SHA256
~~~

### Distinguishing internal checksums from Central sidecar checksums

Per current Sonatype requirements:

- Deployed files require .md5 and .sha1 checksums.
- .sha256 and .sha512 are supported, not mandatory per the current list.
- Deployed files require GPG/PGP .asc signatures.
- .asc files do not need checksum sidecars; checksum files do not need .asc signatures.

In internal release evidence, record SHA-256 of the bundle and artifacts for stronger verification. Do not assume internal checksums substitute for sidecars required by Central; the two serve different storage purposes. Also do not treat SHA-256 as proof of publisher identity: checksums only verify bytes.

## 5. Verifying signatures and recording key fingerprint

Before uploading, the pipeline must verify signatures of required files. Example:

~~~bash
gpg --verify \
  build/central-staging/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar.asc \
  build/central-staging/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
~~~

Match the public key fingerprint against the value verified via a trusted channel. Record in the manifest:

- Full fingerprint of the signing key/subkey.
- Verification result for each artifact.
- GnuPG version and verification timestamp.
- Fingerprint reference source or key policy.

Do not record only signature=OK; you must know which signature was checked and which key produced it. If the key is expired/revoked or the fingerprint is unverified, move the result to an investigation-required state per organizational policy.

Private keys, passphrases, and Central user tokens must never be written into the release manifest, checksum files, artifacts, or logs. Record only the public fingerprint and secret/key identifier reference if policy allows.

## 6. Saving the deployment ID immediately after upload

The Publisher API receives a bundle archive via multipart/form-data POST. With the user token placed in a secure environment variable, a sample request:

~~~bash
set +x

deployment_id="$(
  curl --fail --silent --show-error \
    --request POST \
    --header "Authorization: Bearer $CENTRAL_AUTH" \
    --form "bundle=@build/central-bundle.zip;type=application/octet-stream" \
    "https://central.sonatype.com/api/v1/publisher/upload?name=retry-client-1.6.0-run-8421&publishingType=USER_MANAGED"
)"

test -n "$deployment_id"
printf '%s\n' "$deployment_id" \
  > release-evidence/deployment-id.txt

printf 'deployment_id=%s\n' "$deployment_id" \
  >> "$GITHUB_OUTPUT"
~~~

This example uses USER_MANAGED, so the deployment requires an authorized person to publish after validation succeeds. If using AUTOMATIC, Portal publishes automatically after validation. Choose publishingType based on approval policy, not merely pipeline convenience.

CENTRAL_AUTH is the Bearer value created from the Central Portal user token per Sonatype's guide. Do not echo the variable, do not enable set -x, and do not use curl -v in jobs with secrets. The deployment ID is not a credential, yet it must still be stored for the exact release for traceability.

### Avoiding losing the ID across jobs

Within a workflow, the ID can be passed via job outputs or artifact files. When a workflow is canceled or the next job runs on another runner, files on the old runner's filesystem may be gone.

Storage options:

| Scope | Appropriate storage |
| --- | --- |
| Between steps in the same job | File in workspace or step output. |
| Between jobs in the same workflow | Job output, workflow artifact, or release evidence package. |
| Across workflows/retries | Evidence store queryable by GAV, commit, and CI run ID. |
| Long-term audit storage | Append-only object storage/release registry or organization's release archive. |

Do not rely solely on console logs. Logs can be truncated, expire past retention, or become inaccessible after the job completes.

## 7. Saving validation results and publication status

After uploading, use the deployment ID to query status:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID" \
  > release-evidence/portal-status.json
~~~

The status response can contain:

- deploymentId
- deploymentName
- deploymentState
- purls
- errors when the deployment encounters an error

Portal states include:

| State | Meaning for release evidence |
| --- | --- |
| PENDING | Portal received the deployment and is queued for processing. |
| VALIDATING | Portal is validating the bundle. |
| VALIDATED | Bundle passed validation; if USER_MANAGED, still awaiting manual publish. |
| PUBLISHING | Portal is distributing the deployment. |
| PUBLISHED | Portal confirms the deployment has been uploaded to Maven Central. |
| FAILED | Deployment encountered an error; save the errors field and related evidence. |

Save the status response with the query timestamp, e.g., **portal-status-2026-11-30T10-25-00Z.json**. When saving multiple times, do not overwrite earlier responses; keep history to observe transitions from VALIDATING to VALIDATED and then PUBLISHING/PUBLISHED.

VALIDATED and PUBLISHED are not the same outcome. With USER_MANAGED, also store the approval record and publish request. If FAILED, retain errors, the bundle, and logs; do not drop the deployment before deciding whether Central Support investigation is needed.

The status endpoint is a snapshot of deployment state; do not assume it contains the entire detailed validation report. When Portal UI displays specific validation information or errors, also save the report export/contents or an accessible reference to that deployment. On FAILED, preserve the raw errors field from the API; on VALIDATED, record the passed state and corresponding review/approval evidence. Never fabricate a PASS result for a check that the API or job did not actually perform.

### Saving validation results from multiple layers

A record can group results into categories:

| Group | Example fields | Source |
| --- | --- | --- |
| Build | compile, unitTests, integrationTests | Maven/Gradle and test runner |
| Package | pomMetadata, sourcesJar, javadocJar, bundleLayout | Build validation script |
| Integrity | sha256, gpgSignature, keyFingerprint | SHA-256 tool and GnuPG |
| Security | dependencyScan, secretScan, licenseCheck, sbom | Scanners and policy engine |
| Portal | deploymentState, portalErrors, purls | Publisher API/Portal |
| Approval | approvalState, approver, approvedAt | Release approval system |
| Consumer | mavenResolve, gradleResolve, smokeTest | Independent post-verification job |

Do not collapse everything into a single passed=true field. If security scanning passed while Portal validation has not run, the release cannot yet be described as having passed all checks.

## 8. Creating a structured release manifest

Use a JSON manifest or equivalent format readable by jobs and audit systems. Condensed example:

~~~json
{
  "schemaVersion": 1,
  "serviceName": "DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL",
  "release": {
    "coordinates": [
      {
        "groupId": "com.acme.platform",
        "artifactId": "retry-client",
        "version": "1.6.0"
      }
    ],
    "sourceCommit": "4b6c2d1f...",
    "sourceTag": "v1.6.0",
    "ciRunId": "8421"
  },
  "build": {
    "workflow": "release.yml",
    "builder": "github-actions",
    "jdk": "17",
    "maven": "3.9.x",
    "plugin": "central-publishing-maven-plugin"
  },
  "bundle": {
    "file": "central-bundle.zip",
    "sha256": "REPLACE_WITH_REAL_SHA256",
    "sizeBytes": 1234567
  },
  "artifacts": [
    {
      "path": "com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar",
      "sha256": "REPLACE_WITH_REAL_SHA256",
      "signaturePath": "retry-client-1.6.0.jar.asc",
      "signingFingerprint": "FULL_PUBLIC_KEY_FINGERPRINT"
    }
  ],
  "checks": {
    "unitTests": "PASSED",
    "integrationTests": "PASSED",
    "pomMetadata": "PASSED",
    "checksums": "PASSED",
    "gpgSignatures": "PASSED",
    "dependencyScan": "PASSED",
    "portalValidation": "PASSED",
    "consumerSmokeTest": "PASSED"
  },
  "portal": {
    "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
    "deploymentName": "retry-client-1.6.0-run-8421",
    "publishingType": "USER_MANAGED",
    "deploymentState": "PUBLISHED",
    "statusResponse": "portal-status.json",
    "purls": [
      "pkg:maven/com.acme.platform/retry-client@1.6.0"
    ]
  },
  "approval": {
    "state": "APPROVED",
    "approver": "release-manager",
    "approvedAt": "2026-11-30T10:20:00Z"
  },
  "consumerVerification": {
    "maven": "PASSED",
    "gradle": "PASSED",
    "verifiedAt": "2026-11-30T10:35:00Z"
  }
}
~~~

The REPLACE_WITH_REAL_SHA256, fingerprint, commit, and deployment ID values in the example are placeholders/illustrative. The pipeline must generate the manifest from actual run data; never copy sample values into release records.

Additional fields to include:

- URLs to build logs, test reports, SBOM, scan reports, and attestations.
- Explicit UTC timestamps and timezones.
- Tool versions and workflow commit SHA.
- List of all components in multi-module releases.
- History of status polls and validation errors if any.
- Digest of the final manifest itself if the record is signed or stored in an independent audit system.

## 9. Attaching build provenance to artifact digests

Checksums bind the record to the file bytes. Build provenance adds information about which source produced the file, by which builder/workflow, and in which run.

A provenance record should bind the subject digest to:

- Source repository and commit.
- Release tag or ref.
- Builder identity.
- Workflow file and revision.
- Build parameters/toolchain.
- Resolved input dependencies if available.
- Generated artifact digests.

With GitHub Actions, artifact attestations can generate provenance for binaries or bundles. Example workflow permissions required:

~~~yaml
permissions:
  contents: read
  id-token: write
  attestations: write
~~~

After the bundle build step, add a step:

~~~yaml
- name: Attest release bundle
  uses: actions/attest@v4
  with:
    subject-path: build/central-bundle.zip
~~~

The attestation is linked to the bundle's digest. It can be verified with the GitHub CLI:

~~~bash
gh attestation verify \
  build/central-bundle.zip \
  -R ORG/REPOSITORY
~~~

Replace ORG/REPOSITORY with the actual repository. During review, verify the repository/workflow signer identity and appropriate predicate type; do not merely check that an attestation file exists.

Artifact attestations and GPG/PGP signatures serve different purposes:

- GPG/PGP signatures are signatures on files uploaded to Maven Central per repository requirements.
- Attestations describe origin and how the artifact was built according to a predicate, bound to the digest.
- The release manifest links deployment ID, checksums, validation results, and evidence references.

GitHub docs note that artifact attestations for private/internal repositories require GitHub Enterprise Cloud; for public repositories, the feature is available under current plans. If the CI platform does not support attestations, still record source commit, builder, workflow, digests, and provenance in the evidence record in an organizationally accepted format.

## 10. Organizing the pipeline around evidence checkpoints

A release flow can be divided into the following stages:

~~~mermaid
flowchart TD
    A[Checkout tag and record commit] --> B[Build and test]
    B --> C[Create POM, JAR, sources, and Javadoc]
    C --> D[Sign artifacts and verify fingerprint]
    D --> E[Create checksums and bundle]
    E --> F[Create initial manifest and attestation]
    F --> G[Upload bundle to Central Portal]
    G --> H[Save deployment ID immediately]
    H --> I[Poll Portal status and save responses]
    I --> J{Portal state}
    J -- VALIDATING --> I
    J -- FAILED --> K[Save errors and retain evidence]
    J -- VALIDATED --> L[Approval if USER_MANAGED]
    L --> M[Publish]
    M --> I
    J -- PUBLISHING --> I
    J -- PUBLISHED --> N[GET artifact and consumer test]
    N --> O[Update final manifest and release record]
    O --> P[Store evidence durably]
~~~

Important checkpoints:

1. **After build:** commit, run ID, toolchain, test reports.
2. **After package/sign:** file list, GAV, checksums, signatures, and fingerprint.
3. **After upload:** deployment ID, deployment name, bundle SHA-256, and upload timestamp.
4. **After each poll:** Portal status response and observation timestamp.
5. **After approval:** approver, decision, timestamp, and ticket.
6. **After PUBLISHED:** artifact URLs, re-downloaded checksums, consumer tests.
7. **At completion:** finalized manifest and evidence archive location.

Each stage should append evidence or create timestamped files without overwriting prior history. When the manifest transitions from VALIDATED to PUBLISHED, preserve the earlier state snapshot so the event sequence can be reconstructed.

## 11. GitHub Actions integration example

The workflow snippet below illustrates the core steps; adjust bundle paths, token retrieval, build commands, and evidence storage for the actual repository.

~~~yaml
name: Maven Central Release Evidence

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read
  id-token: write
  attestations: write

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout release tag
        uses: actions/checkout@v4

      - name: Build and verify
        run: mvn -B -ntp clean verify

      - name: Prepare release bundle
        run: ./scripts/create-central-bundle.sh

      - name: Create checksums
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p release-evidence
          sha256sum build/central-bundle.zip \
            > release-evidence/central-bundle.sha256
          (
            cd build/central-staging
            find . -type f -print0 | sort -z | xargs -0 sha256sum
          ) > release-evidence/artifacts.sha256

      - name: Attest release bundle
        uses: actions/attest@v4
        with:
          subject-path: build/central-bundle.zip

      - name: Upload to Central Publisher Portal
        id: upload
        shell: bash
        env:
          CENTRAL_AUTH: ${{ secrets.CENTRAL_AUTH }}
        run: |
          set -euo pipefail
          set +x
          deployment_id="$(
            curl --fail --silent --show-error \
              --request POST \
              --header "Authorization: Bearer $CENTRAL_AUTH" \
              --form "bundle=@build/central-bundle.zip;type=application/octet-stream" \
              "https://central.sonatype.com/api/v1/publisher/upload?name=release-$GITHUB_RUN_ID&publishingType=USER_MANAGED"
          )"
          test -n "$deployment_id"
          printf '%s\n' "$deployment_id" \
            > release-evidence/deployment-id.txt
          printf 'deployment_id=%s\n' "$deployment_id" \
            >> "$GITHUB_OUTPUT"

      - name: Save initial evidence
        uses: actions/upload-artifact@v4
        with:
          name: release-evidence
          path: release-evidence/
~~~

This is a skeleton illustrating the flow. CENTRAL_AUTH must be injected from the CI secret store; never put raw username/password tokens in YAML or the repository. The upload step uses USER_MANAGED, so the workflow needs an approval gate and a separate publish step after Portal returns VALIDATED. If choosing AUTOMATIC, update publishingType and still monitor through PUBLISHED.

To poll in another job, pass deployment_id via job output or save evidence files as workflow artifacts. When a job is canceled after upload, look up the created deployment by ID/name before attempting another upload. For systems requiring long-term audits, copy evidence from workflow artifacts to a release registry or object store with appropriate retention; workflow artifacts should not be the sole copy.

## 12. Handling timeouts, retries, and unknown states

A common error is when the upload succeeds yet the runner times out before saving the deployment ID or before receiving the response. If the pipeline immediately retries the upload, it can create a second deployment for the same bundle.

Handling rules:

| Scenario | How to handle |
| --- | --- |
| Upload returns deployment ID | Immediately save ID to file and workflow output. |
| Upload times out, no response body | Check Deployments by name/timestamp; determine whether upload was accepted before retrying. |
| Has ID, status is PENDING/VALIDATING | Keep ID and continue polling; do not re-upload. |
| Status is VALIDATED, publishingType USER_MANAGED | Save validation response, await approval, then publish exact deployment ID. |
| Status is PUBLISHING | Continue monitoring; do not conclude publish is finished yet. |
| Status is PUBLISHED | Save final response, run direct GET and consumer tests. |
| Status is FAILED | Save errors, bundle digest, logs, and reports; investigate before creating a new deployment. |
| Status API temporary error | Retry status query with backoff; query errors do not alter deployment state. |

If the status API returns FAILED, record the exact errors contents in evidence, and classify upload, validation, namespace permission, or publishing failures. Do not store only the string deployment failed because that loses actionable diagnostic details.

If the client times out after Portal received the bundle, creating a new deployment can lead to duplicate release attempts. The deployment ID is the tracking key; do not use a checksum alone to guess whether Portal created a deployment.

## 13. Storing evidence securely and durably

Release evidence may contain internal information such as repository URLs, commits, dependency trees, scanner logs, and workflow names. Set appropriate access controls while preserving auditability.

Recommendations:

- Store manifests and reports in an append-only archive or object storage with versioning/retention locks if supported by the organization.
- Structure paths by service/GAV/version/commit or deployment ID.
- Do not overwrite finalized manifests; create a new revision when adding post-verification results.
- Store raw Portal status responses with headers/credentials stripped.
- Retain the uploaded bundle or a copy with an identical digest if policy and storage capacity permit.
- Store build/test/scan reports alongside tool versions.
- Set retention according to audit requirements and product support lifecycles.
- Grant read permissions for release evidence selectively; restrict edit/delete permissions.
- Optionally sign the final manifest or store its digest in an independent audit system to detect tampering.

Do not store:

- Central Portal user tokens, publishing usernames/passwords, or Authorization headers.
- GPG private keys, passphrases, or private signing material.
- Secret environment dumps or settings.xml files containing credentials.
- Debug logs containing sensitive request headers.
- Cloud storage or registry tokens.

Deployment IDs and checksums are typically not secrets, yet they are release traceability data. Share only within the necessary scope and avoid posting full internal details to public issues.

## 14. Investigating incidents using release evidence

When a consumer reports an issue in retry-client:1.6.0, the team can trace the chain:

1. Find the GAV in the release registry.
2. Retrieve the deployment ID and open the corresponding deployment in Central Portal.
3. Inspect the status response and PUBLISHED timestamp.
4. Retrieve the bundle SHA-256 and compare it with the stored archive.
5. Retrieve the artifact SHA-256 and compare it with the JAR downloaded by the consumer.
6. Verify the signature and signing key fingerprint.
7. Cross-check source commit, tag, and CI run.
8. Inspect tests, dependency scans, SBOM, and provenance.
9. Identify which exact GAV, JDK, and dependency graph the consumer used.
10. If discrepancies exist, open an incident with full deployment ID, digests, and relevant logs.

Classification examples:

| Observation | Evidence to compare | Investigation direction |
| --- | --- | --- |
| JAR downloaded by consumer differs from stored JAR | SHA-256, URL, GAV, cache/proxy | Inspect URLs, mirrors, proxies, and file integrity. |
| GPG verify fails | File digest, .asc, key fingerprint | Determine whether the file changed or the wrong public key was used. |
| Portal FAILED | Deployment ID, errors, bundle digest | Inspect validation errors and the submitted bundle. |
| Test report mismatches commit | CI run, source SHA, workflow ref | Check which checkout/tag the job used. |
| Release lacks provenance | Attestation reference, builder/workflow identity | Check whether the attest step ran after build on the exact artifact. |
| BOM points to wrong module version | BOM POM, component POM, consumer dependency tree | Check release matrix and dependency management. |

Checksums determine whether a file matches the recorded file; provenance links the file to the build; the deployment ID locates Portal status; validation/test evidence explains which checks were performed. Combining these pieces lets the team trace a consumer bug report back to the exact build and publish event.

## 15. Practice exercise: tracing a suspected mismatched release artifact

The Acme team releases com.acme.platform:retry-client:1.6.0. Two days later, a consumer reports that the JAR downloaded from a mirror behaves differently from what the team tested.

The release record shows:

~~~text
Source commit:       4b6c2d1f...
CI run:              8421
Deployment ID:       28570f16-da32-4c14-bd2e-c1acc0782365
Portal state:        PUBLISHED
Bundle SHA-256:      8a1f... (abbreviated)
Artifact SHA-256:    6d2e... (abbreviated)
GPG fingerprint:    A1B2... (abbreviated)
Consumer test:       PASSED
~~~

The consumer computes the SHA-256 of the JAR downloaded from the mirror and finds it differs from the digest in the release record. Portal still reports PUBLISHED.

**Questions:**

1. Does PUBLISHED prove the mirror is returning the exact bytes released?
2. Which evidence should be compared first?
3. If the JAR directly from Maven Central matches the digest while the mirror differs, where should investigation focus?
4. If the direct JAR also differs in digest, what must be verified?
5. Should the JAR be re-uploaded under the same version 1.6.0 to fix the discrepancy?

**Solution guide:**

1. No. PUBLISHED confirms Portal distributed the deployment; it does not confirm every mirror/cache always returns the same bytes at all times.
2. Compare digests of the stored bundle, artifact inside the bundle, JAR downloaded directly from Central, and JAR retrieved from the mirror. Verify the exact GAV/path and download timestamp.
3. Inspect the mirror cache, proxy, repository synchronization, URL rewriting, and checksums/signatures of the file returned by the mirror.
4. Verify .asc using a public key with a trusted fingerprint, compare staging/bundle files against the release manifest, inspect deployment ID/PURLs, build provenance, and source commit. Save responses/logs before drawing conclusions.
5. No. Releases on Central are immutable. If the artifact is truly defective, release a new version per policy, notify users, and retain the old version's evidence for investigation.

## 16. Release evidence acceptance checklist

| Item | Pass condition |
| --- | --- |
| Source identity | Stores repository, commit SHA, tag, and CI run ID. |
| Build identity | Stores builder, workflow, JDK, Maven/Gradle, and plugin versions. |
| Coordinates | Stores full GAV/PURLs for every component in the deployment. |
| Artifact inventory | Includes file list, classifiers, extensions, and sizes. |
| Bundle digest | Includes SHA-256 of the exact uploaded archive. |
| Artifact digests | Includes SHA-256 for staged files; re-verified upon restore/consumer check. |
| Central sidecars | .md5/.sha1 and .asc signatures per requirements; SHA-256/SHA-512 per policy. |
| Signature evidence | Stores GPG verify results and full trusted fingerprint. |
| Deployment ID | Recorded immediately after upload and passed across jobs/retries. |
| Portal validation | Stores status responses, timestamps, PURLs, and errors if any. |
| Approval | Stores publishingType, approver, decision, and timestamp. |
| Publication | Has PUBLISHED status and direct repository verification. |
| CI quality | Stores test, scan, POM, SBOM, and policy results that ran. |
| Provenance | Has attestation/provenance bound to digest and builder identity if platform supports it. |
| Consumer | Has independent Maven/Gradle resolve and smoke test results. |
| Evidence retention | Manifest, bundle, logs, and reports reside in storage with proper retention/permissions. |
| Secret hygiene | No tokens, Authorization headers, private keys, or passphrases in evidence. |

Release evidence is valuable when every result can be traced to its source, every file has a digest, and the deployment ID connects the CI run to Central Portal status. Combining checksums, signatures, provenance, validation results, approvals, and consumer tests creates an auditable release record. When an incident occurs, the team can pinpoint exactly which artifact was built, which was uploaded, and which controls passed before the release reached users.

## Official documentation

- [Sonatype – Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — uploading bundles, deployment ID, querying status, states, and errors field.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — checksums, GPG/PGP signatures, POM, Sources, and Javadoc requirements.
- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — integrating Maven with Portal and plugin limitations regarding prerequisites.
- [GitHub Docs – Using artifact attestations to establish provenance for builds](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) — workflow permissions, generating, and verifying artifact attestations.
- [GitHub CLI – gh attestation verify](https://cli.github.com/manual/gh_attestation_verify) — verifying attestations, signer identity, and predicate type.
- [SLSA – Build Provenance](https://slsa.dev/spec/v1.1/provenance) — provenance model, builder, inputs, dependencies, and output subjects.
