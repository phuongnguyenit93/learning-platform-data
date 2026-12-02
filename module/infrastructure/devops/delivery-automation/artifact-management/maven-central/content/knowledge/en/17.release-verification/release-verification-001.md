# Confirming Public Availability Before Announcing a Release

A successful upload command is not enough to announce that a library is available on Maven Central. Releasing through the Central Publisher Portal has multiple milestones: the bundle is received, validation finishes, the deployment is published, artifacts are transferred to the public repository, and search data is indexed. The release team must verify these milestones properly before sending announcements to consumers.

**Minimum criteria to confirm a release is public:** the deployment has status `PUBLISHED`, the Maven Central URLs for the exact GAV return the right release files, and a consumer can resolve that version from a clean environment. Central Search is a useful discovery channel, but merely seeing a deployment in the Portal or seeing an artifact name in search cannot replace downloading and inspecting the actual files.

This lesson belongs to the **Release Verification** chapter in the Maven Central artifact management module. The module guides the workflow of using and publishing JVM libraries, from GAV identification, namespace verification, POM preparation, and artifact signing to verifying releases with Maven, Gradle, and CI/CD.

After this lesson, you will be able to:

- Distinguish between upload, validation, publish, and public accessibility states.
- Check the deployment ID in the Central Portal or Publisher API.
- Construct repository URLs from GAV and verify the POM, JAR, sources/Javadoc, and signatures.
- Cross-check checksums against the signed and uploaded artifact set.
- Use Central Search and a clean consumer build to confirm discoverability and usability.
- Decide when to announce a release, when to wait for synchronization, or when to contact Central Support.

## 1. Distinguishing release signals

The following signals answer different questions:

| Signal | What it confirms | What cannot yet be concluded |
|---|---|---|
Upload command succeeds or returns a deployment ID | The Portal received the bundle and created a deployment | The bundle passed validation or is public |
Deployment is `VALIDATED` | The bundle passed validation | Artifacts have been published to Maven Central |
Deployment is `PUBLISHING` | The Portal is transferring the publication to Central | All files are downloadable from the public repository |
Deployment is `PUBLISHED` | Publisher API records that the deployment was successfully uploaded to Maven Central | All caches, search indexes, or consumer environments have updated |
Direct POM/JAR URL downloads | The file at the Maven Central path is accessible | The file has the right contents unless checksum/signature is compared |
Central Search finds the exact GAV/version | The component appeared in the official search index | All classifiers or attached files are complete |
Clean consumer build resolves successfully | The dependency can be consumed through a real Maven flow | The API is compatible with all consumer versions or all platforms |

The Publisher API defines `PUBLISHED` as the deployment having been successfully uploaded to Maven Central. With `USER_MANAGED` mode, the deployment must be published after validation succeeds; with `AUTOMATIC`, the Portal automatically transitions to publishing after validation. Always check the final status instead of inferring from the upload operation's HTTP response.

## 2. Locking in release identity before verifying

Before opening the Portal or running verification commands, record the approved release details:

| Field | Example |
|---|---|
Group ID | `com.acme.platform` |
Artifact ID | `date-utils` |
Version | `1.2.0` |
Deployment ID | UUID returned by the Central Publisher Portal |
PURL | `pkg:maven/com.acme.platform/date-utils@1.2.0` |
Source commit/tag | `v1.2.0` and corresponding commit |
Bundle | Filename of the final uploaded bundle |
Signing key fingerprint | Public key fingerprint published by the project |

The values above are illustrative. When verifying a real release, use the exact GAV and deployment ID from the pipeline/Portal. Do not search by `artifactId` alone, because multiple namespaces may contain artifacts with the same name.

In the Maven Repository Layout, dots in `groupId` are converted into `/` characters:

```text
groupId:    com.acme.platform
artifactId: date-utils
version:    1.2.0

repository path:
com/acme/platform/date-utils/1.2.0/
```

A fixed release path does not contain `-SNAPSHOT`. If the release has classifiers, filenames must also include the corresponding classifier, such as `date-utils-1.2.0-sources.jar`.

## 3. Checking the deployment in the Central Publisher Portal

After uploading, save the deployment ID and open the corresponding deployment in the Central Portal. Confirm:

- The deployment name matches the release being verified.
- The deployment ID matches the ID in pipeline logs.
- The PURLs/components in the bundle have the right `groupId`, `artifactId`, and `version`.
- Validation Results have zero errors.
- The deployment completed the Publish step according to the selected publishing mode.
- The final status is `PUBLISHED`.

If using the Publisher API, status can be retrieved with:

```sh
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

`CENTRAL_AUTH_B64` and `DEPLOYMENT_ID` are example variables. Generate authorization from a user token per Sonatype's guide and load it from a secret store; never print tokens to logs. The API returns `deploymentState`, `deploymentId`, `deploymentName`, and component PURLs when available.

Common statuses:

| Status | Decision |
|---|---|
`PENDING` | Wait for Portal processing |
`VALIDATING` | Wait for validation to complete |
`VALIDATED` | Review deployment; with `USER_MANAGED`, publish only after approval |
`PUBLISHING` | Keep monitoring, do not announce as public yet |
`PUBLISHED` | Proceed to checking URLs, checksums, signatures, and consumer |
`FAILED` | Halt release, read `errors`, fix the cause, and create a new deployment |

HTTP `201` on upload only indicates the Portal received the bundle and created the deployment. HTTP `204` on the publish action only confirms the publish request was accepted; you still must monitor status until `PUBLISHED`.

## 4. Constructing direct URLs from GAV

For the example `com.acme.platform:date-utils:1.2.0`, the directory URL on Maven Central is:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/
```

Basic file URLs:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.pom
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.jar
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0-sources.jar
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0-javadoc.jar
```

These are illustrative URLs. Replace the `groupId` path, `artifactId`, and `version` with the real GAV. Only check classifiers that the publication declared; a POM-only artifact such as a BOM or parent POM has no primary JAR, so do not flag an error just because the JAR URL does not exist.

### Checking HTTP and downloading files

You can check a URL with `curl`:

```sh
curl --fail --location --output /dev/null \
  --write-out "HTTP %{http_code}\n" \
  "https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.pom"
```

HTTP code `200` indicates the endpoint returned content successfully. To inspect actual contents, download the files:

```sh
mkdir -p release-check/downloaded

curl --fail --location \
  --output release-check/downloaded/date-utils-1.2.0.pom \
  "https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.pom"

curl --fail --location \
  --output release-check/downloaded/date-utils-1.2.0.jar \
  "https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.jar"
```

On Windows PowerShell, `curl.exe` or `Invoke-WebRequest` can be used. Do not rely solely on the version directory opening; check the exact files in the publication inventory.

### Inventory to verify

| File | Check |
|---|---|
POM | GAV, packaging, dependencies, scopes, parent/BOM, and metadata |
Primary JAR | Right bytecode/resources and right version |
Sources JAR | Contains source code matching the primary JAR if provided by the publication |
Javadoc JAR | Contains HTML API and renderable content if provided by the publication |
Gradle Module Metadata (`.module`) | Right variants/dependencies if the project publishes this file |
`.asc` signature | Corresponding signature exists for each artifact requiring signing |
Checksum | Can be cross-checked against release checksums/manifest |

## 5. Cross-checking checksums and signatures

The goal is to confirm that files downloaded from Maven Central are identical to the files verified and signed in staging.

Before uploading, the project should save a SHA-256 manifest of each artifact:

```sh
sha256sum release-staging/date-utils-1.2.0.pom
sha256sum release-staging/date-utils-1.2.0.jar
sha256sum release-staging/date-utils-1.2.0-sources.jar
sha256sum release-staging/date-utils-1.2.0-javadoc.jar
```

After downloading files from Central, recompute:

```sh
sha256sum release-check/downloaded/date-utils-1.2.0.pom
sha256sum release-check/downloaded/date-utils-1.2.0.jar
```

Both hashes must match the manifest of the exact artifact. On Windows:

```powershell
Get-FileHash .\release-check\downloaded\date-utils-1.2.0.jar -Algorithm SHA256
```

If detached signatures exist, download the `.asc` files as well and verify with a verified public key:

```sh
gpg --verify \
  release-check/downloaded/date-utils-1.2.0.jar.asc \
  release-check/downloaded/date-utils-1.2.0.jar
```

Repeat for the POM and attached artifacts requiring signatures. `Good signature` only confirms the signature matches the content and key used; you must still compare the public key fingerprint against the project's trusted channel. Checksums and signatures complement each other: checksums compare bytes, while signatures bind contents to the publishing key.

If hashes differ from staging or signatures fail, halt the release announcement. Check the URL, GAV, classifier, signature file, and upload step; do not attempt to patch already-public artifacts because Maven Central does not allow modifying components after release.

## 6. Finding the release in Central Search

Central Search at `https://central.sonatype.com` is Maven Central's official search tool. Search by exact `groupId`, `artifactId`, and `version`; confirm the result points to the right component and version, not just another version with the same `artifactId`.

The Central Search index typically updates within a few minutes after a component is published. Therefore:

- If the deployment is `PUBLISHED` and direct POM/JAR URLs download, yet search results have not appeared yet, the index may simply not have updated yet.
- If search already shows the new version, you must still check direct URLs and file contents.
- If search displays the wrong GAV/version or mismatched metadata, save evidence and resolve before announcing.

You can use the Central Search web UI for manual checks. The Search REST API can also be used for automation; Sonatype documentation provides query examples by `groupId`, `artifactId`, and `version`. Do not confuse search results with file download results: the search index is a discovery layer, whereas the repository URL is where consumers download artifacts.

## 7. Testing resolution with a clean consumer

An independent consumer build confirms that Maven can resolve the POM, dependencies, and JAR from Central. Use a fresh local repository to prevent stale cached results from skewing the check.

Minimal consumer POM example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.releasecheck</groupId>
    <artifactId>consumer-smoke-test</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>date-utils</artifactId>
            <version>1.2.0</version>
        </dependency>
    </dependencies>
</project>
```

Run in an environment with connectivity to Maven Central:

```sh
mvn --batch-mode --update-snapshots \
  -Dmaven.repo.local=release-check/m2-clean \
  -f release-check/consumer/pom.xml \
  dependency:tree
```

In a real project, you can add a Java class calling the library's public API and run `mvn verify`. The objective is to verify that an independent consumer can download the exact GAV and use the artifact.

With Gradle, create a new test consumer, declare `mavenCentral()` and the dependency using the newly released GAV; run with a fresh Gradle user home/cache if needed to rule out stale cache. Do not use internal repositories or `mavenLocal()` in the smoke test, because they can mask the fact that the artifact is not yet on Central.

## 8. Distinguishing repository delay from search index delay

After the Portal reports `PUBLISHED`, two streams can be observed:

1. **Repository content:** POM/JAR/signature files appear and are downloadable at Maven Central paths.
2. **Search index:** the component appears in Central Search and is searchable by GAV.

These two streams may update at slightly different times. Check direct URLs first, then check search. Central Search usually updates within a few minutes; if a release has not appeared on Central Search **4 hours after being published**, or if data is inconsistent, Sonatype documentation instructs publishers to contact Central Support.

Before opening a support request, check:

- The deployment is truly `PUBLISHED`, no longer `PUBLISHING`.
- There are no service incidents on the Central Repository Status Page.
- The direct URL has the right repository host, GAV, version, and classifier.
- Publish time and verification time are recorded in UTC.
- Downloading was retried from another client/network if possible.

If a URL returns `404` immediately after publishing, do not immediately conclude the component was lost. Recheck the deployment, Maven layout path, and sync status; retry with reasonable intervals and avoid flooding requests.

## 9. When can a release be announced?

Before sending a public announcement, use a go/no-go table:

| Criterion | GO when |
|---|---|
Central Portal | Deployment ID matches and `deploymentState=PUBLISHED` |
GAV | Downloaded POM contains the exact `groupId`, `artifactId`, and `version` |
Repository | Direct URLs of mandatory artifacts return content successfully |
Integrity | SHA-256 matches staging manifest; signature verifies with trusted fingerprint |
Classifiers | Sources/Javadoc and metadata present in inventory are all downloadable |
Search | Central Search finds the exact component/version, or the team has explicitly noted index delay within acceptable bounds |
Consumer | Test build from a clean cache resolves the dependency |
Release notes | Content, upgrade guide, compatibility, and documentation links have been reviewed |
Approval | Accountable owner has approved the announcement per organizational process |

If a mandatory condition is not met, defer the announcement. In particular, do not use phrases like “now available on Maven Central” when the deployment is only `VALIDATED` or `PUBLISHING`.

### What the announcement should include

Once checks pass, the release announcement should provide:

- Library name and version.
- Maven dependency coordinates (GAV).
- Link to Central Search or component page.
- Dependency declaration instructions for Maven/Gradle.
- Release notes and notable changes.
- Links to source, license, and support channels.

Only publish checksums/fingerprints that have been verified and taken from a trusted release source. Never include deployment tokens, publishing credentials, or private keys in announcements.

## 10. Handling cases where the release cannot yet be confirmed

| Symptom | Action required |
|---|---|
Portal still `VALIDATED` | Complete review and click Publish if approved |
Portal still `PUBLISHING` | Continue monitoring; do not announce as public yet |
Portal `FAILED` | Read errors, save deployment ID and validation results; fix build and create a new deployment |
Portal `PUBLISHED`, direct URL not available yet | Check GAV/path/host, service status, and sync delay; retry with backoff |
Direct URL downloads, not in Central Search yet | Monitor index; if past 4 hours since publish, contact Central Support |
URL downloads but hash mismatches | Halt announcement, compare staging file, classifier, and remote file |
Downloaded signature invalid | Check matching `.asc`/artifact pair, public key, and file contents; save evidence |
Consumer build fails | Check POM, dependency scopes, parent/BOM, and repository resolution |

When contacting Central Support, provide the deployment ID, GAV/PURL, publish timestamp, direct URLs, HTTP results, deployment status, and error messages. Never send passwords, publishing tokens, private keys, or passphrases; Sonatype does not require these secrets to provide support.

## 11. Archiving release evidence

The Central Portal purges old deployments from the Deployments tab after 90 days. Teams should archive release records in internal systems so they remain traceable after Portal history is no longer visible.

A record should include:

| Evidence | Contents |
|---|---|
Release identity | GAV, PURL, tag, and commit |
Portal | Deployment ID, deployment name, publishing type, final status |
Timing | Upload, validation, publish, and post-verification timestamps (UTC) |
Artifacts | File inventory, public URLs, classifiers, and sizes |
Integrity | SHA-256 manifest, GPG verify results, and public key fingerprint |
Consumer test | Maven/Gradle smoke test logs, environment, and results |
Search | Central Search link and timestamp when component appeared |
Approval | Reviewers, approver, and announcement sent |

Save logs with tokens and secret data stripped. Final bundles and manifests may be stored per retention policy, but never store publishing credentials, private keys, or passphrases in the archive.

## 12. Self-check exercises

**Exercise 1.** The Central Publisher API returns `PUBLISHED`. Can the announcement be sent immediately without checking files on the repository?

**Answer:** Not yet. `PUBLISHED` is an important signal from the Portal, but you should verify direct URLs for the POM/JAR and required artifacts, verify checksums/signatures, and test resolving from a clean consumer before announcing.

**Exercise 2.** The deployment is `PUBLISHED` and the JAR URL downloads, yet Central Search has not found the new version after two minutes. Can we conclude the release failed?

**Answer:** No. The search index typically updates within a few minutes. Verify the repository directly, continue monitoring the index, and only contact support if results still do not appear after the 4-hour threshold or if data is inconsistent.

**Exercise 3.** Central Search shows the right version, yet the Javadoc JAR URL returns `404`. Have release criteria been met?

**Answer:** Not if the Javadoc JAR is in the publication's mandatory inventory. A search result does not prove every classifier is downloadable. Check the publication and classifier path.

**Exercise 4.** A consumer test resolves the dependency from `mavenLocal()`. Can this result be used to prove Maven Central has publicly released it?

**Answer:** No. `mavenLocal()` may contain artifacts from the build machine. Use Maven Central as the sole repository and a fresh local repository cache to confirm remote downloading.

**Exercise 5.** The release is already public, but the POM is wrong. Can we re-upload with the same GAV to fix it?

**Answer:** No. Components published on Maven Central are immutable. You must fix the content and release a new version according to the project's versioning policy.

## 13. Pre-announcement verification workflow

1. **Lock release identity.** Record GAV, deployment ID, PURL, tag/commit, and inventory.
2. **Confirm Portal.** Wait for `PUBLISHED`; record status and timestamp.
3. **Check repository directly.** Build URLs from GAV, download POM/JAR and mandatory classifiers.
4. **Verify integrity.** Compare SHA-256 against staging and verify signatures with trusted public keys.
5. **Check discovery.** Find the exact component/version in Central Search; distinguish index delay from repository errors.
6. **Test a clean consumer.** Resolve the dependency from Maven Central using Maven or Gradle, without stale caches/local repositories.
7. **Approve announcement.** Review release notes, links, and dependency coordinates; send the announcement only after mandatory gates pass.
8. **Archive record.** Store deployment ID, URLs, hashes, fingerprint, verification logs, and approval for audit.

## References

- [Sonatype — Publisher API: verify deployment status](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/)
- [Sonatype — Central Search](https://central.sonatype.org/search/)
- [Sonatype — Central Search REST API](https://central.sonatype.org/search/rest-api-guide/)
- [Sonatype — Support and the four-hour publishing-results threshold](https://central.sonatype.org/pages/support/)
- [Sonatype — Maven Central component immutability](https://central.sonatype.org/publish/requirements/immutability/)

Announce a release only when there is sufficient evidence that the right version was published by the Portal, the right files are being served from Maven Central, and consumers can resolve it. This verification approach helps teams announce a release that is downloadable, verifiable, and usable.
