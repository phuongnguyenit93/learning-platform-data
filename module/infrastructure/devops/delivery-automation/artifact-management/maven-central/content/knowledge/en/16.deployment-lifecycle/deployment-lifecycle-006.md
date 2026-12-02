# Fix errors with a new deployment when a package fails requirements

A bundle submitted to Maven Central may be rejected due to missing POM metadata, wrong coordinates, missing sources/Javadoc, invalid signatures, wrong checksums, or improper archive structure. When that happens, the proper approach is reading the validation results, fixing the build in the workspace, recreating the bundle, and submitting **a new deployment**.

Central Publisher Portal does not allow editing contents of an already-uploaded deployment as if it were an overwritable staging directory. Every upload creates a separate deployment with its own deployment ID. The old deployment preserves the results and evidence of the prior attempt; the new deployment carries the fixed bundle for Portal to re-validate.

This lesson belongs to the **Deployment Lifecycle** chapter of the JVM library lifecycle management service. The focus is on classifying errors, fixing the bundle at source, submitting a new deployment, saving the new ID, handling the old deployment, and distinguishing unpublished fixes from already-PUBLISHED components.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish upload errors, validation errors, and publish errors.
2. Read deployment status alongside Validation Results or the errors field to find root causes.
3. Fix POM, artifacts, signatures, checksums, or Maven Repository Layout at the source.
4. Recreate a complete bundle and verify it before submission.
5. Upload the fixed bundle as a new deployment and record the new deployment ID.
6. Decide when to retain a FAILED deployment for investigation support and when it can be dropped.
7. Distinguish fixing an unreleased candidate from fixing an already-PUBLISHED component.
8. Design a traceable CI/CD loop, avoiding blind retries and avoiding overwriting published GAVs.

## 2. Why must a new deployment be created?

Portal treats each upload as an independent deployment. After receiving a bundle, Portal validates the components. If the bundle fails requirements, the deployment transitions to `FAILED` and the **Validation Results** section indicates which checks failed.

The Central Publisher Portal guide states clearly: after resolving issues in the local build, the publisher can resubmit via **Publish Component** to start a new deployment with the updated ZIP. The new deployment gets a new ID; the history of the previous attempt still helps the team pinpoint where the error occurred. [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/)

```mermaid
flowchart TD
    A["Build and create bundle attempt 1"] --> B["Upload deployment D1"]
    B --> C["Portal validation"]
    C --> D{"Validation passed?"}
    D -->|"No"| E["D1 = FAILED<br/>Read Validation Results / errors"]
    E --> F["Fix POM, source, or build config"]
    F --> G["Rebuild and create new bundle"]
    G --> H["Upload deployment D2"]
    H --> I["D2 gets new deployment ID"]
    I --> J["Portal re-validates"]
    J --> K{"Validation passed?"}
    K -->|"No"| E
    K -->|"Yes"| L["VALIDATED"]
    L --> M["Manual or automatic publish"]
    M --> N["PUBLISHED"]
```

Example:

| Attempt | Target GAV | Deployment ID | Outcome |
| --- | --- | --- | --- |
| Attempt 1 | `com.acme.platform:telemetry-core:1.4.0` | `D1` | `FAILED` due to missing sources JAR |
| Attempt 2 | `com.acme.platform:telemetry-core:1.4.0` | `D2` | `VALIDATED` after adding sources JAR |

If Attempt 1 was never published, the target GAV can still be used for the fixed deployment after confirming that version does not yet exist on Central. Attempt 2's deployment ID must still be recorded separately; do not replace the old ID with the new ID in the audit record.

**A new deployment does not always mean a version bump is required.** If the release has never been made public, fixing a validation bundle and resubmitting normally still belongs to the same intended release. If the version has already been made public, immutability applies and a new version must be released.

## 3. Identifying where the deployment stopped

Before fixing or resubmitting, read the deployment status. Portal Publisher API returns the `deploymentState` field:

| State | Meaning | How to handle |
| --- | --- | --- |
| `PENDING` | Upload created deployment, awaiting validation service | Wait for processing; do not rush to re-upload |
| `VALIDATING` | Portal is checking the bundle | Wait for validation results |
| `VALIDATED` | Bundle passed validation, awaiting Publish if USER_MANAGED | Review; if replacing bundle before publish, drop old deployment and create a new deployment |
| `PUBLISHING` | Publishing to Maven Central has started | Monitor status until completion; do not hastily create a replacement deployment |
| `PUBLISHED` | Artifact is public | Release contents cannot be changed; release a new version |
| `FAILED` | Validation or publish encountered an error | Read `errors` and decide to fix bundle, contact support, or drop after saving evidence |

With the API, status can be queried by deployment ID:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  "https://central.sonatype.com/api/v1/publisher/status?id=<DEPLOYMENT_ID>"
```

The JSON response contains `deploymentState` and may contain `errors` when FAILED. In the Portal UI, open the **Deployments** tab, select the right deployment, and read the **Validation Results** column. [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

### 3.1. Do not confuse upload failure with validation failure

Two cases require different handling:

- **Upload failed to create a deployment:** the request was rejected before Portal created a deployment, e.g. wrong token, archive too large, malformed multipart, or unextractable file. There may be no deployment ID to query.
- **Upload succeeded yet validation failed:** Portal created a deployment ID, then marked it FAILED because bundle contents failed requirements. Use that ID to read errors and preserve evidence.

If the client times out after sending the request, you cannot yet conclude Portal did not create a deployment. Check Deployments by name, timestamp, and GAV before retrying to avoid creating duplicate deployments.

### 3.2. FAILED is not always a bundle error

`FAILED` can happen due to validation or due to publishing after validation. Inspect `errors`, timestamps, and prior states:

- Metadata, signature, checksum, coordinate, or archive errors normally require fixing the local build.
- Service errors or errors occurring during PUBLISHING may require checking Central Status and contacting Central Support.
- Do not arbitrarily edit the POM or change versions if the actual error is a service outage or publisher permission issue.

## 4. Reading Validation Results and identifying files to fix

Validation Results are the starting point of the fix loop. Record each error by component, file path, failed rule, and intended fix.

| Error group | Example symptom | What to check |
| --- | --- | --- |
| POM metadata | Missing name, description, URL, license, developers, or SCM | Source POM and effective POM |
| Coordinates | groupId wrong namespace, inconsistent artifactId/version | GAV in each POM and namespace permissions |
| Version | Version ends in `-SNAPSHOT` or release already exists | Version policy and publish history |
| Sources/Javadoc | Missing required classifier file | Maven Source/Javadoc Plugin and attached files |
| Signature | Missing `.asc` or signature mismatches file | GPG key, signing phase, and exact file pairs |
| Checksum | Missing `.md5`/`.sha1` or wrong digest | Generate checksums from final files after build/signing |
| Repository layout | Wrong groupId/artifactId/version directories or wrong filenames | Archive structure before upload |
| Parent/dependency metadata | POM references unresolvable parent or invalid dependency metadata | Parent GAV and packaged POMs |
| Archive | Corrupt ZIP, extra wrapper directory, or out-of-scope files | Inspect file list and test extraction |

Do not read only a generic “validation failed” message. Pinpoint the exact failing component and file to avoid fixing the wrong module in a multi-GAV bundle.

## 5. Error-fixing and bundle-rebuilding workflow

Execute the fix loop in this order:

1. **Preserve evidence of the old deployment.** Save deployment ID, deployment name, GAV, state, Validation Results/`errors`, upload timestamp, Git tag, and commit SHA.
2. **Fix at the source.** Update the POM, plugin config, source code, or archive creation workflow in the repository/build workspace.
3. **Re-run build and tests.** Confirm changes do not break compile, tests, packaging, or integration tests.
4. **Regenerate artifacts.** Never manually patch a JAR/POM inside the uploaded ZIP; regenerate from fixed source and config for reproducibility.
5. **Regenerate signatures.** Every changed file must be re-signed with the appropriate release key.
6. **Regenerate checksums.** Compute digests from the exact finalized signed/packaged files.
7. **Create a new bundle.** Ensure layout and file list reflect a single consistent build.
8. **Verify bundle before upload.** Test extraction, check POM, classifiers, signatures, and checksums.
9. **Upload as a new deployment.** Save the new deployment ID immediately when the API returns it.
10. **Re-validate.** Publish the new deployment only after it meets requirements.

```mermaid
flowchart TD
    A["Save ID and errors of old deployment"] --> B["Fix POM / source / build config"]
    B --> C["Build + test"]
    C --> D["Produce artifacts and POM"]
    D --> E["Re-sign files"]
    E --> F["Generate new checksums"]
    F --> G["Package new bundle"]
    G --> H["Verify archive and GAV"]
    H --> I["Upload new deployment"]
    I --> J["Save new deployment ID"]
    J --> K["Validation"]
```

**Signing and checksum order matters:** modifying a single byte in a JAR or POM invalidates old signatures and digests. After changing contents, regenerate signatures/checksums for the new files; never copy sidecar files from the old bundle.

### 5.1. Example: fixing a missing sources JAR

Validation Results report missing:

```text
telemetry-core-1.4.0-sources.jar
```

The POM declares `jar` packaging and the main artifact is present. The team needs to:

- Enable or configure Maven Source Plugin to generate the sources JAR.
- Re-run the release lifecycle to produce the `sources` classifier file.
- Sign the new sources JAR.
- Generate checksums for the new sources JAR.
- Re-package the entire component following Maven Repository Layout.
- Upload as a new deployment.

Do not rename the main JAR to `-sources.jar` via a rename operation; the sources JAR must contain source code corresponding to the released artifact.

### 5.2. Example: fixing an invalid signature

Portal reports the signature for `telemetry-core-1.4.0.jar` is invalid. Identify the root cause:

- JAR was modified after signing.
- `.asc` file belongs to a different JAR build.
- Pipeline signed the wrong staging directory or wrong version.
- Public key/fingerprint does not match the signing key.
- Signing key or GPG config does not meet Central requirements.

After fixing the pipeline, rebuild the final artifacts, re-sign the exact files, generate fresh checksums, and package a new bundle. Never re-upload just an individual `.asc` file or copy old signatures into the new deployment.

### 5.3. Example: fixing wrong GAV or POM

If groupId, artifactId, or version in the POM mismatches the archive directory, fix the POM and archive structure in sync. For multi-module projects, check the effective GAV after parent inheritance; do not just change coordinates in ZIP directory names.

If the namespace is unverified or the user lacks publishing rights, the error is not in the POM. Verify namespace and publisher permissions before re-uploading; submitting the same bundle will not resolve authorization errors.

## 6. Creating a new deployment via Portal UI or API

### 6.1. Portal UI

After producing the new ZIP:

1. Open Central Publisher Portal and choose **Publish Component**.
2. Assign a new deployment name, optionally adding an attempt suffix or version for easy identification.
3. Select the fixed ZIP.
4. Start the upload.
5. Wait for Portal validation and open Validation Results.
6. If passed, Publish per the USER_MANAGED workflow or automatic configuration.

The Portal Guide states clearly that after resolving issues in the local build, the publisher resubmits via Publish Component to create a new deployment with the updated ZIP. [Sonatype — Component Validation](https://central.sonatype.org/publish/publish-portal-guide/)

### 6.2. Portal Publisher API

Upload the new bundle via the upload endpoint:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  --form "bundle=@central-bundle-fixed.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.4.0-fix-1&publishingType=USER_MANAGED"
```

If the upload succeeds, the API returns HTTP `201 Created` with a `text/plain` body containing the new deployment UUID. Example:

```text
HTTP/2 201
Content-Type: text/plain;charset=UTF-8

<NEW_DEPLOYMENT_UUID>
```

Save this UUID as the `deploymentId` for the fix attempt. Never reuse the old FAILED deployment's ID; the old ID remains for viewing prior history and errors.

Query status of the new deployment:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  "https://central.sonatype.com/api/v1/publisher/status?id=<NEW_DEPLOYMENT_UUID>"
```

Read `deploymentState` and `errors`. When the deployment reaches `VALIDATED` and uses `USER_MANAGED`, an authorized user can Publish via the Portal UI or API. If `AUTOMATIC` was chosen, Portal auto-publishes after validation passes. [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

## 7. Managing old deployments after fixing

Old deployments have traceability value. Do not delete them immediately simply because a new deployment exists.

| Old deployment state | How to handle |
| --- | --- |
| `FAILED` due to bundle error | Keep ID and errors in release record; if Sonatype support is needed, do not drop |
| `FAILED` and no investigation/support needed | Can drop after saving evidence |
| `VALIDATED` yet decided to replace bundle before publish | Do not publish old bundle; can drop then create a new deployment |
| `PUBLISHING` | Monitor to terminal state; do not create replacement before outcome is known |
| `PUBLISHED` | Cannot drop or modify a published artifact |

The Publisher API permits DELETE on deployments in `VALIDATED` or `FAILED` state. However, Sonatype asks not to drop a FAILED deployment if opening a support request, because deployment files may be needed for investigation. Never use DELETE to remove an already-PUBLISHED component. [Sonatype — Publish or Drop a Deployment](https://central.sonatype.org/publish/publish-portal-api/)

### 7.1. Saving deployment history

A release may have multiple attempts:

| Field | Attempt 1 | Attempt 2 |
| --- | --- | --- |
| Deployment ID | `D1` | `D2` |
| Bundle checksum | `SHA256-A` | `SHA256-B` |
| Commit SHA | `commit-A` | `commit-B` |
| GAV | `com.acme.platform:telemetry-core:1.4.0` | `com.acme.platform:telemetry-core:1.4.0` |
| Outcome | `FAILED` | `PUBLISHED` |
| Reason | Missing sources JAR | Added sources and re-signed |

This example shows one target GAV can go through multiple deployments before becoming public. Each ID maps to a distinct bundle and outcome. Keep old records for auditing; avoid overwriting the old ID with the new ID.

Central Publisher Portal automatically purges deployments displayed on the Deployments tab after 90 days. Therefore, store deployment ID, GAV, bundle checksum, Git tag, commit SHA, and errors in the organization's release record system; do not rely on Portal history persisting forever. [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/)

## 8. When to keep the same version, when to bump the version?

This is the most critical decision in the fix loop:

| Scenario | GAV/version | Action |
| --- | --- | --- |
| Upload rejected before creating deployment | Target version not yet published | Fix request/bundle and re-upload; inspect Portal first if request outcome is unclear |
| Deployment FAILED in validation, never published | Usually keep target release version if GAV does not exist publicly | Fix bundle and create a new deployment |
| Deployment VALIDATED yet unpublished, fix discovered | GAV not yet public | Drop old deployment if appropriate, fix bundle, and create a new deployment |
| Deployment currently PUBLISHING | Final outcome unknown | Monitor current ID; do not retry or bump version by guesswork |
| Artifact already PUBLISHED and bug discovered | Must use a new version | Fix source and release a new version |
| GAV/version already exists on Central | Cannot overwrite | Choose a new version per project policy |

Example using Semantic Versioning:

```text
1.4.0  -> published release, bug discovered
1.4.1  -> backward-compatible bugfix (patch release)
```

If the change breaks backward compatibility, choose a new MAJOR version per SemVer policy. Maven Central does not allow editing or deleting published contents, even when a bug is discovered minutes after release. [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)

### 8.1. Why is overwriting an already-published artifact forbidden?

Build tools and users may cache a release by GAV. If the same version returns different contents at different times, two machines building the same dependency could receive different bytes and produce non-reproducible results.

Signatures and checksums also lose meaning if artifacts can change under the same version. Therefore, Central enforces immutability: a published version must always represent the exact same contents. When fixes are needed, release a new version and notify consumers.

## 9. Distinguishing validation errors from post-publish errors

Not every error should be solved by immediately uploading a new bundle.

### 9.1. Validation FAILED

Indicators:

- Deployment has not reached `VALIDATED`.
- Validation Results name the violating component or file.
- GAV has not been made public from this deployment.

Handling direction: fix local build, create new bundle, upload new deployment, save new ID, and re-validate.

### 9.2. Publish FAILED after validation passed

Indicators:

- Deployment previously reached `VALIDATED`.
- Portal/API transitioned to `PUBLISHING`.
- State later became `FAILED`.

Handling direction:

1. Save the deployment ID and `errors` field.
2. Check Central Status to determine whether a service incident occurred.
3. Do not drop the deployment if Sonatype investigation is needed.
4. Do not blindly resend the bundle while component status on Central is unclear.
5. If Sonatype confirms another deployment is needed, create the bundle/deployment per support guidance.

### 9.3. Artifact is PUBLISHED yet consumers cannot resolve

This may be synchronization latency, cache, or wrong GAV/URL. Before releasing a new version:

- Confirm deployment status is `PUBLISHED`.
- Check POM and artifacts at Maven Repository Layout paths.
- Use direct repository URLs or PURLs to verify.
- Test from a clean local repository cache.
- Read consumer errors to distinguish 404, wrong coordinates, and metadata errors.

If the artifact is genuinely public and contents are flawed, do not recreate the same version. Release a new version.

## 10. Designing the fix loop in CI/CD

The pipeline must persist state and evidence so it can resume after failures. A useful model:

```mermaid
flowchart TD
    A["Approved release tag and commit"] --> B["Build + test"]
    B --> C["Package, sign, checksums"]
    C --> D["Inspect bundle"]
    D --> E["Upload"]
    E --> F["Save deployment ID"]
    F --> G["Poll status"]
    G --> H{"State"}
    H -->|"PENDING / VALIDATING"| G
    H -->|"VALIDATED"| I["Review / Publish"]
    I --> J["Monitor PUBLISHING"]
    J --> K["PUBLISHED"]
    H -->|"FAILED"| L["Save errors and artifacts"]
    L --> M["Create issue or fix build"]
    M --> N["Create new bundle"]
    N --> O["Upload new deployment ID"]
    O --> G
```

A minimal release record should store:

- GAV of each component.
- Git tag and commit SHA.
- Bundle checksum.
- Deployment ID for each upload attempt.
- Deployment name and publishing type.
- Validation Results or errors.
- Person/team approving publish.
- Final state and publish timestamp.

Never store Portal tokens, private keys, or passphrases in the release record.

### 10.1. Avoiding blind retries

If an upload request times out, the client may fail to receive a deployment ID even though the server created a deployment. Before re-uploading:

1. Inspect Deployments in Portal by name and timestamp.
2. Reconcile GAV, bundle checksum, and state.
3. If the deployment is found, resume using that ID.
4. If it cannot be determined whether the prior request created a deployment, gather logs and contact support as needed.
5. Submit a new request only after confirming the previous attempt created no deployment or after intentionally deciding to create a new deployment.

This avoids multiple unnecessary deployments and prevents mixing up IDs between an old bundle and a fixed bundle.

## 11. Practice exercise: fixing a deployment missing a signature

**Context:** Acme releases `com.acme.platform:telemetry-core:1.4.0`. Deployment `D1` transitions to `FAILED`. Validation Results report the JAR signature is invalid.

**Tasks:**

1. Save deployment ID `D1`, validation error, GAV, Git tag, commit SHA, and bundle checksum.
2. Check whether the JAR was altered after signing or whether the signature belongs to another file/version.
3. Fix the pipeline to sign the exact final artifact.
4. Rebuild the JAR and sources/Javadoc if related changes occurred.
5. Regenerate signatures and checksums for changed files.
6. Package a new ZIP following Maven Repository Layout and inspect the archive.
7. Upload via Portal UI or API.
8. Save the new deployment ID `D2`.
9. Query `D2` status until VALIDATED or FAILED.
10. If VALIDATED, perform publishing per the team's workflow.
11. After PUBLISHED, download the artifact from Central and verify signatures/checksums with an independent consumer.
12. Keep D1's record for auditing; drop D1 only when Sonatype support investigation is not needed.

### Assessment questions

1. Why can you not edit the JAR file inside deployment D1?
2. When uploading a new bundle, why must deployment ID D2 be saved?
3. If D1 FAILED in validation and was never published, is a version bump strictly required?
4. If D1 is already PUBLISHED, can you re-upload the same GAV/version with a new signature?
5. Why must checksums and signatures be regenerated after modifying an artifact?
6. When can a FAILED deployment be dropped?
7. When should a FAILED deployment not be dropped?
8. If a deployment is PUBLISHING, why should you not immediately re-upload?
9. If an upload request times out with no UUID response, what must be checked?
10. If consumers still cannot resolve after PUBLISHED, what should be checked before creating a new version?

**Suggested answers:**

| Question | Answer |
| --- | --- |
| 1 | A deployment is the record of an uploaded bundle; fixing source and building a new bundle creates a separate deployment. |
| 2 | Every upload gets its own deployment ID; the ID is used to query status and trace the bundle. |
| 3 | Not necessarily. If the version has never been public and the GAV does not exist on Central, the target version can be kept when submitting the fixed bundle. |
| 4 | No. A PUBLISHED component is immutable; a new version must be released. |
| 5 | Digests and signatures bind to file bytes; when contents change, old sidecars no longer match. |
| 6 | Once evidence is saved and there is no need to retain the deployment for investigation/support. |
| 7 | When requesting Sonatype support, because deployment files may be needed for investigation. |
| 8 | Because final outcome is not yet known; re-uploading can create duplicate deployments or confusion. |
| 9 | Check Portal by deployment name/timestamp/GAV and logs before retrying. |
| 10 | Check GAV, repository URL, POM, Central status, caches, and specific resolution errors. |

## 12. Checklist before submitting a new deployment

- [ ] Saved ID, state, and Validation Results of the old deployment.
- [ ] Identified whether the error belongs to upload, validation, or publish.
- [ ] Fixed at the source/POM/build configuration.
- [ ] Rebuilt and re-tested from source.
- [ ] Regenerated affected artifacts.
- [ ] Re-signed modified files.
- [ ] Regenerated checksums for exact final file bytes.
- [ ] Checked POM, GAV, classifiers, and Maven Repository Layout.
- [ ] Test-extracted the bundle and removed temporary/unrelated files.
- [ ] Confirmed GAV is not yet public before keeping the same version.
- [ ] Uploaded as a new deployment and saved the new ID.
- [ ] Verified new deployment status before publishing.
- [ ] Retained old FAILED deployment if investigation support is needed.
- [ ] If artifact is already PUBLISHED, chose a new version instead of overwriting.

## 13. Official references

- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation results, resubmitting an updated ZIP as a new deployment, and post-publish immutability policy.
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): deployment states, errors field, querying status, publishing, and dropping deployments.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): inability to edit/delete published components; remediation via releasing a new version.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, coordinates, sources/Javadoc, checksums, and signatures.
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): archive structure and requirements prior to upload.
- [Sonatype — 403 Updating Artifact FAQ](https://central.sonatype.org/faq/403-error/): error when attempting to update an existing artifact and distinguishing it from other permission errors.

GAVs, deployment IDs, and validation messages in this lesson are illustrative. When handling real releases, rely on the Validation Results/`errors` of the specific deployment, retain evidence, and consult Sonatype documentation before dropping or resubmitting bundles.
