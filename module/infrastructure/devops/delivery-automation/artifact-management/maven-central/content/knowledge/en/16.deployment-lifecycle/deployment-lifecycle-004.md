# Choose control checkpoints before artifacts become immutable

## 1. Why choose the right control checkpoints?

Publishing a JVM library to Maven Central is an action with lasting consequences. Before publication, the team can fix the POM, rebuild the JAR, re-sign artifacts, create a new deployment bundle, and re-run validation. After a release has been published publicly, the artifact attached to that GAV coordinate is treated as immutable: you cannot simply upload a different JAR to overwrite the same groupId, artifactId, and version.

For example, the team released:

~~~text
com.example:telemetry-core:1.5.0
~~~

Later they discover the JAR is missing a public class or the POM declares an incorrect dependency. You should not attempt to publish a new file under the same GAV 1.5.0. The standard remedy is fixing source/metadata, incrementing the version to 1.5.1, building, and releasing a new version; while also notifying users about the affected release.

Therefore, the critical operational question is: **which checks must complete before transitioning a deployment to the public state?**

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, the deployment lifecycle runs from build, bundle preparation, upload, validation, and publish to consumer verification. This lesson focuses on checkpoints at each stage, especially the final approval gate before publishing.

### Learning objectives

After this lesson, learners can:

1. Explain why published releases on Maven Central must be treated as immutable by GAV.
2. Distinguish pre-upload checks, Portal validation, pre-publish checks, and post-publish verification.
3. Choose appropriate stop points for USER_MANAGED or AUTOMATIC workflows.
4. Design an approval gate based on GAV, deployment ID, validation results, and consumer tests.
5. Handle faulty releases with a new version and migration guidance.
6. Store release evidence to trace who approved, which bundle was sent, and which artifacts were published.

## 2. Understanding the mutable vs. immutable boundary

The release lifecycle has an important boundary: **before publish**, a deployment can be inspected and halted; **after publish**, the release is public and the public repository must not be treated as a place where contents can be arbitrarily swapped.

| Stage | Can release contents be changed? | Appropriate action |
| --- | --- | --- |
| Unbuilt source code | Yes | Fix code, test, and create a new build |
| Artifacts/bundle in internal staging | Yes | Rebuild, re-sign, generate new checksums and bundle |
| Bundle uploaded, validating | Not yet public | Read results; if wrong, do not publish and handle deployment |
| Deployment VALIDATED, unpublished | Not yet public | Run final checks, approve or drop if unused |
| Deployment PUBLISHING | Publishing in progress | Do not create duplicate uploads; monitor state and act per Portal outcome |
| Deployment PUBLISHED | Release is public | Never overwrite same GAV; fix with a new version |

A deployment can be accepted by Portal and pass validation without being public yet. For USER_MANAGED flows, the VALIDATED state is a valuable pause point: the team can inspect the bundle and require an authorized person to approve before calling Publish.

Once the deployment is PUBLISHED, the team must verify real-world consumability. If an error is found, prepare a new release; never assume old files can be deleted or replaced the way an internal repository allows.

## 3. Control gates across the entire lifecycle

A safe workflow typically includes the following gates:

~~~mermaid
flowchart TD
    A["Select commit and release version"] --> B["Gate 1: source, version, metadata"]
    B --> C["Build, test, package, sign"]
    C --> D["Gate 2: inspect artifacts and bundle"]
    D --> E["Upload deployment bundle"]
    E --> F["Portal validation"]
    F --> G{"Validation passed?"}
    G -->|No| H["Keep errors, fix source, and build new bundle"]
    H --> C
    G -->|Yes| I["Gate 3: consumer test and approval"]
    I --> J{"Authorized to publish?"}
    J -->|No| K["Hold USER_MANAGED or drop if no investigation needed"]
    J -->|Yes| L["Publish"]
    L --> M["Monitor PUBLISHED"]
    M --> N["Gate 4: consumer verification and save release record"]
~~~

Each gate needs:

- **Entry criteria:** what state the artifact or deployment is in.
- **Evidence:** logs, test results, POM, checksums, validation results, or approvals.
- **Decision maker/process:** automated CI or an authorized person.
- **Stop conditions:** cases that must block publishing.
- **Outcome:** pass, fail, or awaiting additional info.

Not every gate requires a human to click a button. Deterministic, repeatable checks can be automated; public release decisions must follow the organization's release governance policy.

## 4. Gate 1 — Lock source, GAV, and version before building

Mistakes in identity or source code usually propagate through all downstream steps. Before creating artifacts, confirm:

1. Selected commit/tag is the official source of the release.
2. groupId belongs to a verified namespace and the account/pipeline has publishing rights.
3. artifactId matches the published library name.
4. version is a concrete release, without the -SNAPSHOT suffix.
5. Git tag to version conversion rules are clear, e.g. tag v1.5.0 corresponds to version 1.5.0.
6. Each module in a multi-module build has accurate GAVs and dependencies.
7. Release notes accurately describe the version and intended changes.

### Checking version and tag

~~~text
Git tag:        v1.5.0
Git commit:     8d9c... (commit pointed to by the tag)
Maven version:  1.5.0
Artifact:       com.example:telemetry-core:1.5.0
~~~

Do not check only the tag string; verify the tag points to the exact commit checked out by CI. If a pipeline allows rebuilding from a moved tag, artifact origin may become indeterminate. Protect release tags per repository policy and record the commit SHA in the release record.

### Checking namespace and permissions

A valid token does not prove permission to publish a GAV. Confirm:

- Namespace is verified on Central Publisher Portal.
- Account or organization has permission to publish to that namespace.
- Pipeline uses the right Portal user token and secret scope.
- No child module accidentally uses a groupId outside the verified scope.

If any condition is unmet, stop before uploading. Never use a real release to test permissions on an unverified namespace.

## 5. Gate 2 — Inspect artifacts and bundle before upload

After building and signing, inspect the exact final files to be submitted. Checks should include:

### Artifact contents

- Main JAR contains classes/resources in the right packages and public API.
- If targeting a library, do not mistakenly package a Spring Boot executable JAR containing classes under BOOT-INF/classes.
- POM has accurate GAV, packaging, dependencies, license, developers, and SCM.
- Parent POM and relevant dependencies can resolve from public repositories after publish.
- Sources JAR and Javadoc JAR are present as required for the artifact type.
- Classifiers are accurate; no test/debug files or unintended internal archives included.

### Integrity and signatures

- Detached PGP/GPG signatures correspond to the exact file contents.
- Public key fingerprint is matched against the project's trusted source.
- Checksums are generated after the final step that modifies files.
- No private keys, passphrases, Portal tokens, or settings.xml containing credentials appear in the bundle.

### Deployment bundle structure

- Archive uses a format supported by Portal.
- Maven repository layout paths sit at the archive root.
- Filenames match GAV and classifiers.
- Bundle contains no old versions, backup files, or extraneous build directories.
- Archive size is within current upload limits.
- Can be listed and test-extracted using local tools.

Example ZIP inspection:

~~~bash
unzip -t central-bundle.zip
unzip -l central-bundle.zip
~~~

This gate should run before granting upload permissions to the release job. If it fails, fix the build or bundle and regenerate signatures/checksums; never edit files after signing.

## 6. Gate 3 — Reading Portal validation results

After upload, Central Publisher Portal creates a deployment ID and validates the bundle. Validation can detect errors in:

- Repository layout and filenames.
- POM and GAV.
- Required artifact files.
- Signatures and checksums.
- Namespace/publish permissions.
- Central metadata and policies.

Key states:

| State | Interpretation | Decision |
| --- | --- | --- |
| PENDING | Bundle received, awaiting processing | Wait |
| VALIDATING | Checking | Wait |
| VALIDATED | Validation passed | Can move to final check gate |
| PUBLISHING | Publishing | Monitor, do not upload duplicates |
| PUBLISHED | Published | Run post-publish verification |
| FAILED | Validation or publish error | Block further release, read errors, and handle |

**Upload success does not equate to validation success. Validation success also does not equate to published.**

When FAILED, preserve the deployment ID, errors, bundle checksum, and logs. If Sonatype support is needed for investigation, do not drop the deployment until instructed or until confirming the data is no longer needed.

### Treating validation results as evidence

The approval gate should store:

- Deployment ID and deployment name.
- GAVs/PURLs returned by Portal.
- Observed states and timestamps.
- Validation errors/warnings if any.
- Uploaded bundle checksum.
- CI run and source commit.

Do not record only “upload succeeded” in logs. Approvers need visibility into the exact deployment awaiting publish and its contents.

## 7. Gate 4 — Consumer testing before publish

For a VALIDATED deployment, the team can use the deployment's download endpoint to test the artifact before public release:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>/download/
~~~

This endpoint can be configured as a temporary Maven/Gradle repository for consumer tests. It allows confirming actual dependency behavior before the publisher clicks Publish.

### What consumer tests should confirm

1. Resolve the exact GAV and classifiers from the validated deployment.
2. Compile successfully when importing the library's public classes.
3. Transitive dependencies resolve with expected versions/scopes.
4. API behaves properly in an independent consumer application.
5. Sources/Javadoc can be recognized by IDEs or appropriate tools when required by the release.
6. POM does not depend on unpublished internal parents or repositories.
7. Consumer does not rely on local files or caches existing only on the producer's build machine.

Maven consumer example:

~~~xml
<repositories>
    <repository>
        <id>central-deployment-test</id>
        <url>https://central.sonatype.com/api/v1/publisher/deployment/DEPLOYMENT_ID/download/</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.5.0</version>
    </dependency>
</dependencies>
~~~

DEPLOYMENT_ID is a placeholder to replace with the saved deployment ID. If the repository requires authentication, supply the Portal user token via local/CI machine config; never write tokens into consumer POMs or commit to Git.

Consumer testing does not replace Portal validation. It checks practical usability that structural validation may not cover, especially the dependency graph and public API.

## 8. Gate 5 — Pre-publish approval

This is the **final checkpoint before the release becomes public** in a USER_MANAGED workflow.

Approvers should confirm:

- Deployment ID matches the release record.
- Deployment name and all GAVs/PURLs match the intended release.
- Portal validation passed.
- Consumer tests passed in an independent environment.
- Git tag/commit, release notes, and version match.
- Artifact checksums/signatures are stored and verified.
- No unresolved blockers or unreviewed warnings remain.
- Release timing is appropriate and the accountable owner is identified.

### Sample decision checklist table

| Condition | Pass/Fail | Evidence |
| --- | --- | --- |
| GAV and namespace accurate |  | POM, Portal namespace |
| Source tag and commit accurate |  | Git tag, commit SHA |
| Bundle structure valid |  | Bundle listing, checksum |
| Signatures/checksums valid |  | Verification results |
| Portal validation passed |  | Deployment ID, state |
| Consumer tests passed |  | CI run, test report |
| Release notes accurate |  | Release document |
| Authorized person approved |  | Approval record |

Only when all mandatory conditions pass should the deployment move to publish. If any condition is unclear, keep the deployment pending and request additional evidence.

### Why is USER_MANAGED useful?

USER_MANAGED holds the deployment at VALIDATED after validation succeeds so the publisher can decide to Publish. This mechanism creates a pause for consumer testing and approval.

With the Maven plugin, configuring autoPublish=false keeps publishing manual; with the Publisher API, publishingType=USER_MANAGED is the equivalent choice. Once approved, an authorized person can Publish in Portal or call the publish endpoint under a controlled process.

## 9. When can AUTOMATIC be used?

AUTOMATIC is suitable when an organization has sufficiently automated all mandatory conditions and needs no manual approval stop after validation.

Consider automatic publishing only when:

- Release tags are protected and only trusted release workflows run.
- GAV/namespace are verified automatically.
- Build, unit tests, integration tests, and metadata validation all pass.
- Bundle is signed and checksum-verified.
- Portal validation is mandatory.
- Pre-publish consumer tests run automatically if required by process.
- A mechanism exists to halt the release when checks fail.
- Deployment ID, state, and bundle checksum are stored.
- Token usage permissions are restricted to the release job.

If the pipeline cannot yet pinpoint which deployment is being published or cannot store evidence, keep USER_MANAGED mode.

### Mode selection table

| Scenario | Suitable mode |
| --- | --- |
| New library, first release | USER_MANAGED |
| Major public API or dependency change | USER_MANAGED |
| Release with broad compatibility impact | USER_MANAGED |
| Pipeline already has full testing, controls, and auditing | AUTOMATIC may be considered |
| Manager confirmation needed on publication timing | USER_MANAGED |
| Only want to validate bundle | Upload for validation, do not publish yet |

Do not enable AUTOMATIC merely to shorten pipeline duration. Speed cannot compensate for lack of control before an action that cannot be reversed in normal ways.

## 10. Gate 6 — Verification after state reaches PUBLISHED

After publishing, the job is not finished. Confirm the artifact has been distributed and consumers can use it.

Checks:

1. Publisher API returns PUBLISHED or Portal displays publish complete.
2. GAVs/PURLs match the release record.
3. Test resolving from Maven Central using a clean consumer, without relying on producer local installs.
4. Build consumer with Maven and/or Gradle per supported scope.
5. Check public classes, transitive dependencies, and classifiers.
6. Check README/release notes instruct the exact new coordinates.
7. Save smoke test results and confirmation timestamp.

There may be sync/index latency after Portal reports publish complete. If consumers do not resolve immediately, check coordinates, repository URLs, and retry after a reasonable interval; do not immediately re-upload the same GAV.

### Maven consumer sample

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.5.0</version>
</dependency>
~~~

An independent consumer can run:

~~~bash
mvn -U clean verify
~~~

If verifying with Gradle:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:telemetry-core:1.5.0")
}
~~~

Then run consumer build/tests. This result confirms the artifact can be consumed via the public repository; it does not replace signature verification or provenance auditing.

## 11. If an error is discovered after publishing

Do not edit published files directly under the same GAV. Handling depends on the error type:

| Error discovered | Action |
| --- | --- |
| Bug in implementation | Fix code, test, and release a new version |
| Missing class/API or resource | Fix artifact and release a new version |
| POM has wrong dependency/scope | Fix metadata and release a new version |
| Wrong license/SCM/description | Verify info, release a new version with correct metadata, and announce change |
| Signature or checksum mismatch before publish | Stop publish, rebuild/re-sign, and create a new bundle |
| Wrong bundle yet unpublished | Do not publish that deployment; fix and upload a new deployment |
| Consumer fails to resolve due to sync | Check status, URL, GAV, and wait for distribution; do not create duplicate versions to test |

### Releasing a fix version

Example: release 1.5.0 has a dependency bug:

1. Retain the 1.5.0 release record and document the issue.
2. Fix the POM or build configuration in source.
3. Increment version per policy, e.g., 1.5.1.
4. Update tag, changelog, and release notes.
5. Re-run all pre-upload and pre-publish gates.
6. Release 1.5.1.
7. Notify users to upgrade and describe the impact of 1.5.0.

If the flaw is severe, publish mitigation or migration instructions. Do not assume users will automatically know to skip a faulty version.

## 12. Storing evidence and release records

Each release needs a record linking source, bundle, deployment, and consumption results. Example:

~~~json
{
  "service": "DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL",
  "gav": [
    "com.example:telemetry-core:1.5.0"
  ],
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-id-or-url>",
  "bundleName": "central-bundle.zip",
  "bundleSha256": "<sha256>",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "<deployment-uuid>",
  "publishingType": "USER_MANAGED",
  "validationState": "VALIDATED",
  "approval": {
    "decision": "APPROVED",
    "approvedAt": "<utc-timestamp>",
    "approver": "<approved-identity>"
  },
  "publishState": "PUBLISHED",
  "consumerTest": {
    "result": "PASS",
    "ciRun": "<consumer-test-run>"
  }
}
~~~

This is an illustrative structure. Replace placeholders with real data and follow the organization's storage/audit policy.

Do not record Portal username/password, Bearer token, private key, or passphrase in the release record. The deployment ID is not a credential, yet must be retained long enough for reconciliation; deployment history in Portal may be purged per Sonatype's retention policy.

## 13. Example pipeline design with an approval gate

A USER_MANAGED pipeline can be split into jobs:

~~~yaml
stages:
  - prepare
  - build
  - package
  - upload
  - validate
  - consumer-test
  - approve
  - publish
  - verify

prepare:
  script:
    - verify_release_tag_and_gav

build:
  script:
    - mvn clean verify

package:
  script:
    - create_sources_javadoc_and_signatures
    - create_deployment_bundle
    - verify_bundle_and_checksum

upload:
  script:
    - upload_bundle_to_central
    - save_deployment_id

validate:
  script:
    - poll_deployment_until_validated_or_failed

consumer-test:
  script:
    - resolve_from_validated_deployment
    - run_consumer_tests

approve:
  when: manual
  script:
    - verify_release_record_and_approval

publish:
  script:
    - publish_approved_deployment
    - poll_until_published

verify:
  script:
    - resolve_from_maven_central
    - run_public_consumer_smoke_test
    - archive_release_record
~~~

This is YAML pseudocode describing stages, not a pipeline file runnable directly on a specific CI vendor. Scripts must be implemented using the organization's tooling. The crucial point is that the publish job runs only after approve, and must use the deployment ID saved in the upload job.

### Coordination principles

- Never create a new deployment ID in the publish job.
- Never publish if the state is not yet VALIDATED.
- Never publish if consumer tests fail.
- Never allow untrusted pull requests to access the Portal token.
- Never blindly retry upload when a previous request times out.
- Never mark a release complete before PUBLISHED and consumer smoke tests pass.

## 14. Self-check exercises

**Q1.** Why are control checkpoints needed before publishing to Maven Central?

*Answer:* Because public releases bound to a GAV must be treated as immutable; you cannot swap contents under the same GAV like a file in an internal repository.

**Q2.** Does VALIDATED mean the artifact has already been published?

*Answer:* No. It indicates the bundle passed validation. With USER_MANAGED, the deployment is still awaiting Publish.

**Q3.** Why run consumer tests on a validated deployment?

*Answer:* To verify GAV resolution, public API, and dependency graph before making the release public.

**Q4.** When can AUTOMATIC be considered?

*Answer:* When all gates, tests, permissions, auditing, and stop conditions are automated and the organization permits publishing without manual approval.

**Q5.** A 1.5.0 JAR was published yet is missing a public class. Can you re-upload under the same GAV?

*Answer:* No. Fix the issue and release a new version, e.g. 1.5.1, while notifying users.

**Q6.** CI times out after upload yet before saving the deployment ID. Should it immediately re-upload?

*Answer:* No. Check Portal and the request context first to avoid creating duplicate deployments.

**Q7.** After Portal reports PUBLISHED, do consumers still need verification?

*Answer:* Yes. Confirm a clean consumer can resolve and use the artifact from Maven Central.

## 15. Official references

- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype Central — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Uploading a Deployment Bundle: https://central.sonatype.org/publish/publish-portal-upload/
- Apache Maven — Maven Repository Layout: https://maven.apache.org/repositories/layout.html

**Key takeaway:** The final gate before Publish must confirm the right GAV, source commit, bundle checksum, Portal validation, consumer tests, and approval. Use USER_MANAGED when human approval is needed; choose AUTOMATIC only when controls are reliably automated. After PUBLISHED, verify with a consumer and store the release record. If an error is found after publishing, fix with a new version instead of trying to overwrite artifacts under the same GAV.
