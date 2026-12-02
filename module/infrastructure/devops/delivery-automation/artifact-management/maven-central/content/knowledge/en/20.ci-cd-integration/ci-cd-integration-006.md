# Create a verified artifact set to reuse throughout the release

A JVM library release pipeline typically has multiple steps: compiling, testing, packaging JARs, generating sources/Javadoc, signing, computing checksums, uploading, and publishing to Maven Central. If each job rebuilds from source, the tested artifact may differ from the signed artifact or the artifact finally uploaded. Differences can come from dependency changes, different toolchains, timestamps, generated sources, or inconsistent CI configurations.

To control this, the pipeline must **produce one complete artifact set, verify those files, and carry that exact set through review and publish steps**. Subsequent steps do not rebuild or alter files inside the bundle. They verify checksums, release identifiers, submit the exact approved archive, and re-verify contents after publishing.

## 1. What does a release artifact set contain?

A release artifact set is the collection of all files required for consumers to download and verify a component. For a typical Java library, this set may include:

| Component | Example | Role |
| --- | --- | --- |
| POM | date-kit-1.2.0.pom | GAV, packaging, dependencies, and project metadata |
| Main JAR | date-kit-1.2.0.jar | Bytecode and runtime resources |
| Sources JAR | date-kit-1.2.0-sources.jar | Source code corresponding to the binary |
| Javadoc JAR | date-kit-1.2.0-javadoc.jar | API documentation |
| OpenPGP signature | date-kit-1.2.0.jar.asc | Verifies the artifact was signed by the release key |
| Checksums | .md5, .sha1, .sha256, .sha512 | Verify integrity of downloaded files |
| Release manifest | release-manifest.yml | Origin of artifacts, GAV, checksums, fingerprint, and build metadata |
| Provenance/SBOM | provenance, SBOM (if policy requires) | Additional evidence of origin and software composition |

Not every component has a main JAR. A BOM or parent POM has packaging pom so the main artifact is the POM. A multi-module release can contain multiple GAVs; the manifest must list all modules in the bundle.

An artifact set is considered complete only when the file list matches the defined publication and each file has paths, names, checksums, and signatures conforming to release policy.

## 2. Principle: build once, promote the same bytes

The pipeline should clearly separate two phases:

- **Build and verify:** take the source revision, lock the toolchain, build/test, generate publications, sign, compute checksums, and package.
- **Promote and publish:** download the exact stored bundle, verify checksums/manifest, pass the approval gate, upload, and monitor deployment.

~~~text
Immutable Git tag + commit
          |
          v
Build once on pinned toolchain
          |
          v
Test + check POM/JAR/classifiers
          |
          v
Sign + checksums + release manifest
          |
          v
Bundle following Maven Repository Layout
          |
          v
Immutable artifact store
          |
          v
Review / approval
          |
          v
Upload that exact bundle to Central Portal
          |
          v
Monitor deployment + post-publish verification
~~~

What must remain unchanged are the **artifact bytes**. The release job can extract the bundle for inspection or upload the archive; it does not re-run the compiler, source generator, Javadoc generator, or signing task to produce a different file set.

If an artifact must be modified after signing, the old signature is no longer valid. If you must fix a POM, JAR, sources, or Javadoc, return to the build stage, generate a new artifact set, re-sign, recompute checksums, and release a new bundle through the review process.

## 3. Lock the release identity before building

Before building, CI must establish the release identity:

- Git tag, e.g. v1.2.0.
- Exact commit SHA the tag points to.
- GAV of each module.
- JDK, Maven/Gradle, and build plugin versions.
- Dependency lock or dependency pinning rules.
- Build configuration/profile used for the release.

Example:

~~~yaml
release:
  tag: "date-kit-1.2.0"
  commit: "4f9a6d2..."
  version: "1.2.0"
  coordinates:
    - "org.example.tools:date-kit:1.2.0"
build:
  java: "17"
  maven: "3.9.9"
  workflow: "release-library"
~~~

The values above are illustrative only. Do not use a mutable branch like main as the sole identity for a release; tag and commit must be stored alongside the manifest. When a pipeline reruns, confirm it still uses the exact released commit.

### Pinning toolchain and dependencies

- Commit the Maven Wrapper or Gradle Wrapper.
- Select a specific JDK/toolchain in CI.
- Pin build, signing, and publishing plugin versions.
- Use dependency locking or a version catalog per project strategy.
- Do not use dynamic versions like latest or version ranges for dependencies/plugins in releases.
- Record runner OS, architecture, and tool versions if they affect output.

Pinning the toolchain reduces environmental variability. However, it does not guarantee bit-for-bit reproducible builds by itself; external dependencies, build timestamps, and generated metadata can still affect output. Therefore, the manifest and checksums of the actual artifacts remain necessary.

## 4. Creating the artifact set with Maven

With Maven, run the lifecycle on the exact commit and pinned JDK. Plugins generating sources/Javadoc must be bound to the lifecycle before collecting artifacts:

~~~bash
./mvnw --version
./mvnw -B -ntp clean verify
~~~

In the release configuration, check:

- maven-compiler-plugin uses the agreed target release.
- Surefire/Failsafe runs the proper unit/integration test suites.
- maven-source-plugin generates the sources classifier.
- maven-javadoc-plugin generates the javadoc classifier.
- maven-gpg-plugin or the chosen signing mechanism generates signatures after artifacts are finalized.
- Multi-module modules all produce publications with the expected GAVs.

After verify, Maven typically places each module's artifacts in its target directory. The target directory is not by itself a Maven Repository Layout. The staging step must copy each module's exact POM/JAR/classifiers into the path:

~~~text
<groupId-as-path>/<artifactId>/<version>/
~~~

Example:

~~~text
staging-repository/
└── org/
    └── example/
        └── tools/
            └── date-kit/
                └── 1.2.0/
                    ├── date-kit-1.2.0.pom
                    ├── date-kit-1.2.0.jar
                    ├── date-kit-1.2.0-sources.jar
                    └── date-kit-1.2.0-javadoc.jar
~~~

For multi-module projects, the staging script must read each module's coordinates from reviewed release configuration rather than guessing artifactId/version from directory names. Inspect the final POM in staging, as that is the POM consumers will download.

If using Central Publishing Maven Plugin integrated into the deploy phase, let the plugin create and send the bundle within the same release job using the pinned version/configuration. If you want to separate artifact building from uploading to promote a single archive through multiple gates, generate the bundle in Maven Repository Layout and use the Portal Publisher API for that exact archive; avoid re-running the deploy lifecycle in the release job and accidentally regenerating artifacts.

## 5. Creating the artifact set with Gradle

With Gradle, you can publish to a local Maven repository inside the build directory to obtain the Maven Repository Layout structure:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "org.example.tools"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "date-kit"
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository").get().asFile)
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

In CI, load the signing key from the secret store as supported by the Gradle Signing Plugin. Do not commit private keys/passphrases into build.gradle.kts or gradle.properties in the repository.

Run the verification and publish-to-staging tasks:

~~~bash
./gradlew clean check publishAllPublicationsToStagingRepository
~~~

The publishAllPublicationsToStagingRepository task is generated by Gradle from the repository name staging. Check the project's actual tasks, especially when multiple publications or subprojects exist. After the task finishes, the staging repository contains the POM, JAR, and classifiers generated by the publication; the signing plugin creates signatures for the selected publication.

Do not publish directly to Central at this step if the goal is to produce an artifact set for inspection and storage. Subsequent release steps must take the exact contents from the staging repository, generate the manifest and bundle, and then transfer the verified archive to Portal.

## 6. Checking POMs and coordinate lists

Before signing and packaging, check each POM:

1. groupId, artifactId, version, and packaging match the release manifest.
2. POM does not contain a SNAPSHOT version in a release.
3. name, description, project URL, license, developers, and SCM are accurate.
4. dependencies and dependencyManagement do not contain internal repositories inaccessible to consumers.
5. Required parent POM and BOM have valid GAVs and can be resolved.
6. No placeholders such as YOUR_VERSION, TODO, or sample details remain.
7. The POM inside the bundle is the exact final POM to be published.

For a parent POM or BOM with packaging pom, do not require a dummy JAR. For libraries with packaging jar, check that the POM has dependencies and metadata consistent with the binary.

Create an expected coordinates table from the release plan:

| Expected GAV | Packaging | Main artifact | Required classifiers |
| --- | --- | --- | --- |
| org.example.tools:date-kit:1.2.0 | jar | date-kit-1.2.0.jar | sources, javadoc |
| org.example.tools:date-kit-bom:1.2.0 | pom | date-kit-bom-1.2.0.pom | Optional |

Cross-check this table against the staging repository file list. If a module is missing or an unlisted GAV is present, stop before signing/uploading.

## 7. Checking binary contents and classifiers

Do not only verify that files exist. Inspect contents and alignment:

- Open the JAR with jar tf or unzip -l to confirm expected packages/classes/resources.
- Verify the sources JAR contains source code from the exact commit.
- Verify the Javadoc JAR contains index/package documentation and is not an empty archive.
- Check the manifest and version metadata inside the JAR if the project publishes that metadata.
- Verify module counts and classifiers in multi-module bundles.
- Verify no local config files, secrets, logs, or non-publication build files were packaged.

Example:

~~~bash
jar tf staging-repository/org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar
jar tf staging-repository/org/example/tools/date-kit/1.2.0/date-kit-1.2.0-sources.jar
jar tf staging-repository/org/example/tools/date-kit/1.2.0/date-kit-1.2.0-javadoc.jar
~~~

Compare classes in the main JAR with their corresponding sources. A sources JAR taken from a different commit degrades debugging even if the filename matches.

## 8. Signing and generating checksums after artifacts are finalized

Ordering matters:

1. Finalize POM, JAR, sources, and Javadoc.
2. No remaining steps modify those files.
3. Sign each required artifact with the release key.
4. Verify each signature.
5. Compute checksums for deployed files.
6. Record fingerprints and checksums in the manifest.

Example signing one file:

~~~bash
gpg --armor --detach-sign \
  --output date-kit-1.2.0.jar.asc \
  date-kit-1.2.0.jar
~~~

Verify:

~~~bash
gpg --verify date-kit-1.2.0.jar.asc date-kit-1.2.0.jar
~~~

Repeat for the POM, main JAR, sources JAR, and Javadoc JAR per publication requirements. Match the full fingerprint of the signing key against the fingerprint published/approved by the project. Do not rely solely on the Good signature line.

Central requires .md5 and .sha1 checksums for deployed files, and also supports .sha256 and .sha512. Checksums can be generated with build tools or scripts:

~~~bash
sha256sum date-kit-1.2.0.pom date-kit-1.2.0.jar \
  date-kit-1.2.0-sources.jar date-kit-1.2.0-javadoc.jar
~~~

In an actual bundle, generate sidecar checksum files named as required by the repository layout. Signature .asc files do not need checksums; checksum files do not need .asc signatures. Use verified tools/versions to generate the required Central checksum formats.

Do not re-sign or recompute artifacts in the release job. A detached signature is proof for the exact bytes signed; if rebuilt or modified after this step, a new artifact set must be created and re-signed.

## 9. Creating the release manifest and bundle

The manifest links artifacts to the source revision and build environment. Example:

~~~yaml
schemaVersion: 1
release:
  tag: "date-kit-1.2.0"
  commit: "4f9a6d2..."
  publishingType: "USER_MANAGED"
build:
  java: "17"
  maven: "3.9.9"
  ciRun: "release-1842"
signing:
  format: "OpenPGP"
  fingerprint: "FULL_APPROVED_FINGERPRINT"
artifacts:
  - gav: "org.example.tools:date-kit:1.2.0"
    path: "org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar"
    sha256: "SHA256_OF_JAR"
    signature: "org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar.asc"
  - gav: "org.example.tools:date-kit:1.2.0"
    path: "org/example/tools/date-kit/1.2.0/date-kit-1.2.0.pom"
    sha256: "SHA256_OF_POM"
    signature: "org/example/tools/date-kit/1.2.0/date-kit-1.2.0.pom.asc"
~~~

The fingerprint/checksum values above are placeholders. The real manifest must contain values computed from the exact files in staging. Do not include tokens, passphrases, or private keys in the manifest.

The bundle must maintain Maven Repository Layout from the root directory:

~~~text
release-bundle/
├── release-manifest.yml
└── org/
    └── example/
        └── tools/
            └── date-kit/
                └── 1.2.0/
                    ├── date-kit-1.2.0.pom
                    ├── date-kit-1.2.0.pom.asc
                    ├── date-kit-1.2.0.jar
                    ├── date-kit-1.2.0.jar.asc
                    ├── date-kit-1.2.0-sources.jar
                    ├── date-kit-1.2.0-sources.jar.asc
                    ├── date-kit-1.2.0-javadoc.jar
                    └── date-kit-1.2.0-javadoc.jar.asc
~~~

Create the archive from inside the repository root so no unintended extra directory level is added:

~~~bash
cd release-bundle
zip -r ../central-bundle.zip .
cd ..
sha256sum central-bundle.zip
~~~

Store the archive's SHA-256 outside the archive itself or in CI release manifest/artifact metadata. Storing an archive's checksum inside itself is self-referential and meaningless.

## 10. Verifying the bundle before storing it in the artifact store

Before uploading the bundle to the CI artifact store:

1. Extract the archive into a fresh inspection directory.
2. Confirm the root contains release-manifest.yml and groupId directories.
3. Compare the file list against expected coordinates.
4. Recompute SHA-256 for each artifact and compare against the manifest.
5. Run gpg --verify on each artifact/.asc pair.
6. Check POM, JAR, and classifiers as in previous steps.
7. Confirm no secret files, temporary files, or non-release outputs are present.
8. Compute SHA-256 of the entire archive and store it outside the archive.

Example verifying one file:

~~~bash
sha256sum -c artifact-sha256sums.txt
gpg --verify org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar.asc \
  org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar
~~~

The artifact-sha256sums.txt file is the checksum list generated during the build stage. Ensure paths inside the file are relative to the directory where the verification command runs.

Only when all checks succeed should the bundle be marked ready-for-review.

## 11. Storing an immutable artifact set in CI

The artifact store must preserve the exact verified bytes. You can use CI artifact storage, an internal package/artifact repository, or object storage with versioning and retention policies.

Operational requirements:

- Name artifacts by release tag and commit, not only by job name.
- Store the bundle, release manifest, archive checksum, and verification logs.
- Enable immutable/versioned storage if the system supports it.
- Do not overwrite artifacts with the same release key.
- Restrict write/delete permissions after passing the verify step.
- Configure retention long enough for review, release, and investigation processes.
- Separate build permissions from publish permissions; the build job does not need the Central publishing token.

In GitHub Actions, artifacts are uploaded with upload-artifact and downloaded in the release job with download-artifact. Use action versions pinned by commit SHA, and check current documentation on artifact immutability and retention. Do not rely solely on the artifact name; the release job must still verify the SHA-256 and release manifest after downloading.

## 12. Promoting the bundle through CI/CD gates

A pipeline can be divided into jobs:

| Job | Tasks | Required permissions |
| --- | --- | --- |
| build | Check out tag, set up toolchain, build, and test | Read source, dependencies |
| assemble | Build Maven layout, sign, checksums, manifest, and ZIP | Read signing secret in protected release environment |
| verify-bundle | Extract, verify GAV, POM, hashes, signatures, and file list | No Central publishing token needed |
| approval | Review release manifest and checksums | Authorized approvers |
| publish | Download approved bundle and upload exact archive to Portal | Central Portal user token |
| verify-published | Poll status, download artifact, and compare checksums/signatures | Read Portal/repository permissions |

Do not grant Central tokens to pull requests from forks or workflows running on unreviewed code. If the signing key is used in the build stage, only protected release workflows may read the key; a dedicated signing environment or HSM/secret manager can be used per policy.

### Condensed GitHub Actions workflow example

This is a reference skeleton. Replace action SHA placeholders, scripts, and paths with values verified by your project:

~~~yaml
name: Release library

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  build-and-verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          fetch-depth: 0

      - uses: actions/setup-java@PINNED_COMMIT_SHA
        with:
          distribution: temurin
          java-version: "17"

      - name: Build and test once
        run: ./mvnw -B -ntp clean verify

      - name: Assemble, sign and verify bundle
        run: ./ci/create-and-verify-release-bundle.sh

      - name: Upload immutable release bundle
        uses: actions/upload-artifact@PINNED_COMMIT_SHA
        with:
          name: release-bundle
          path: |
            out/central-bundle.zip
            out/central-bundle.zip.sha256
            out/release-manifest.yml
          if-no-files-found: error
          retention-days: 30

  publish:
    needs: build-and-verify
    runs-on: ubuntu-latest
    environment: maven-central-production
    steps:
      - uses: actions/download-artifact@PINNED_COMMIT_SHA
        with:
          name: release-bundle
          path: release-input

      - name: Verify downloaded archive
        run: sha256sum -c release-input/central-bundle.zip.sha256

      - name: Upload the approved bundle
        env:
          CENTRAL_AUTH: INJECT_FROM_PROTECTED_ENVIRONMENT_SECRET
        run: ./ci/upload-central-bundle.sh release-input/central-bundle.zip
~~~

In a real workflow, pin actions by full commit SHA rather than using the string PINNED_COMMIT_SHA. The CENTRAL_AUTH secret is granted only to the publish job via the protected environment; the build/test job does not need publish secrets. The workflow must also re-verify the manifest and artifact checksums after downloading, not just the ZIP checksum.

If using Central Publishing Maven Plugin integrated with the deploy lifecycle rather than manually uploading the bundle, organize building and publishing in a single release job or preserve the exact bundle created by the plugin. Do not re-run the build in a later job and treat it as the same artifact set.

## 13. Uploading the exact approved archive

In workflows that build bundles manually, Central Publisher API accepts archives via POST /api/v1/publisher/upload. Example:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=date-kit-1.2.0&publishingType=USER_MANAGED"
~~~

CENTRAL_AUTH is a Bearer token created from a Central Portal user token and loaded from the secret store. Do not write real tokens in scripts or logs.

After HTTP 201, immediately save the deployment ID into the release record. Continue polling status; with USER_MANAGED, publish only after validation succeeds and policy approval is obtained. If the upload request times out and it is unclear whether Portal received the bundle, inspect Portal before retrying to avoid creating duplicate deployments.

The publish job must not recreate the ZIP or alter files inside the archive. You can re-verify the ZIP's SHA-256 before uploading and record the checksum alongside the deployment ID.

## 14. Post-publish verification

When Portal reports PUBLISHED, verify the actual artifacts on Maven Central:

1. PURL/GAV in the deployment matches the release manifest.
2. POM and JAR are downloadable at Maven Repository Layout paths.
3. Sources/Javadoc are present if required by the publication.
4. SHA-256 of downloaded files matches the saved manifest.
5. Detached signatures verify with the approved public key and fingerprint.
6. Every module in the release set has been published.
7. A consumer smoke test can resolve the dependency from a fresh local Maven repository.

Do not rely solely on Central search results because indexing can lag behind the repository. Check artifact URLs directly and save results to the release record.

If remote checksums differ from checksums in the manifest, halt release confirmation, retain the bundle and deployment ID, and investigate the exact file/GAV. Never silently update the manifest to match remote files.

## 15. Reruns and error handling without unintended rebuilds

When the pipeline is rerun:

| Scenario | Action |
| --- | --- |
| Build fails before bundle is saved | Fix the cause, rebuild from the exact tag/commit, and produce a new artifact set |
| Bundle saved and verification PASSED | Download the exact saved bundle; do not re-run compiler or signing |
| Artifact store download fails | Retry download with the same artifact identity, verify checksum after download |
| Bundle checksum mismatch | Halt publish; investigate why artifact changed or wrong one was downloaded |
| Upload returned deployment ID and job timed out | Query status using the existing deployment ID |
| Upload timed out, no deployment ID received | Look up Portal by name/timestamp/GAV; do not blindly re-upload |
| VALIDATED + USER_MANAGED | Review and publish the existing deployment |
| PUBLISHING | Continue polling the same ID |
| PUBLISHED | Re-run post-publish verification if needed; do not upload same GAV |
| FAILED due to validation | Save errors, fix build, create new artifact set and new deployment |

A new build should only be created when no artifact set exists yet or contents need fixing. If a bundle has passed verification, rerunning the publish job must use the exact stored archive and checksum.

### Do not confuse reproducible builds with promoting the same artifact

- **Promote same artifact:** stages use the exact same set of bytes already built and verified.
- **Reproducible build:** rebuilding from the same source/toolchain produces the same bytes.

Promoting the same artifact is a core requirement to avoid testing one binary while publishing a different binary. Reproducible builds are a complementary goal for independently verifying origin; they do not replace storing and promoting the exact approved artifact.

## 16. Common errors and troubleshooting

| Symptom | Cause | Mitigation |
| --- | --- | --- |
| Tested JAR differs from published JAR | Release job rebuilt from source | Store artifact set after build and promote that exact bundle |
| POM in bundle does not match GAV | Staging script read wrong version or used stale POM | Compare expected GAV against final POM before signing |
| Missing sources/Javadoc | Plugin did not run or archive was not attached | Check Maven lifecycle/Gradle publication and file list |
| GPG verify fails | Artifact modified after signing or wrong signature | Use exact final artifact, re-sign, and verify before bundling |
| Checksum mismatch after download | Artifact store overwritten, transfer error, or wrong release fetched | Halt pipeline, verify archive identity, and re-download exact artifact |
| Bundle has extra directory level | ZIP created from wrong working directory | Create ZIP from repository root and inspect archive listing |
| Multi-module missing a component | Manifest listed only root module or publish task omitted subprojects | Reconcile all expected GAVs against file list and PURLs |
| Publish job needs signing key even though bundle is signed | Release job re-signs artifacts | Remove signing step from publish job; only verify existing signatures |
| Secret appears in logs | Printed environment, enabled shell tracing, or passed secret on CLI | Use secret masking, disable tracing, and pass secrets via env/credential store |
| Rerun creates duplicate deployment | Pipeline re-uploaded after timeout without checking old deployment | Save deployment ID, query status, and inspect Portal before retrying upload |
| Remote artifact differs from manifest | Wrong bundle uploaded or contents altered | Keep release record, investigate checksums, and never edit manifest to hide discrepancies |

## 17. Release artifact set creation checklist

- [ ] Release tag and commit SHA identified.
- [ ] GAVs of all modules listed.
- [ ] JDK, Maven/Gradle, and plugin versions pinned.
- [ ] Build and tests run once on the designated source revision.
- [ ] Final POM has accurate GAV and metadata.
- [ ] JAR, sources, and Javadoc match the same revision.
- [ ] Required parent POM/BOM can be resolved.
- [ ] Final artifacts are signed and signature verification PASSED.
- [ ] Checksums generated per Central requirements.
- [ ] Release manifest contains commit, toolchain, GAV, fingerprint, and checksums.
- [ ] Bundle preserves exact Maven Repository Layout.
- [ ] Bundle extracted and verified in a fresh directory.
- [ ] Bundle and manifest stored in non-overwriting artifact storage.
- [ ] Publish job downloads exact bundle and verifies checksums before upload.
- [ ] Approval gate applied before publish if using USER_MANAGED.
- [ ] Deployment ID saved and status monitored until PUBLISHED.
- [ ] Remote artifacts re-downloaded and compared against checksums/signatures.

## 18. Practice exercises

### Exercise 1: Rebuilding in the release job

The test job builds date-kit-1.2.0.jar and passes. The publish job re-runs ./mvnw clean package before uploading.

**Question:** What is the risk and how should it be changed?

**Answer:** The published JAR may differ from the tested JAR due to changes in dependencies, environment, or generated output. The build job must save the verified artifact set; the publish job downloads that exact bundle, verifies checksums, and uploads without rebuilding.

### Exercise 2: Bundle missing parent POM

The bundle contains the JAR and POM for platform-api but lacks platform-parent referenced by the child POM.

**Question:** Can only the child JAR/POM be uploaded?

**Answer:** No, if consumers need that parent to resolve the model. Add the parent POM to the release set or ensure the parent is already published and downloadable from the repository before releasing the child.

### Exercise 3: Signature becomes invalid

The pipeline signs the JAR, then a subsequent step modifies the manifest inside the JAR and packages it into the ZIP.

**Question:** Can the old .asc file be kept?

**Answer:** No. Any byte change after signing invalidates the signature. Finalize edits first, re-sign the final artifact, verify it, and then generate new checksums and a new bundle.

### Exercise 4: ZIP checksum matches but artifact checksum is wrong

The SHA-256 of central-bundle.zip matches the checksum file stored in CI, but the SHA-256 of the extracted JAR does not match the manifest.

**Question:** Should it be published?

**Answer:** No. The ZIP checksum only proves the archive matches the stored file; it does not prove each artifact inside matches the manifest. Halt publish and investigate why the bundle was built or the manifest was written incorrectly.

### Exercise 5: Upload timeout

Central Portal may have received the bundle, but the runner timed out before reading the deployment ID.

**Question:** What should the rerun pipeline do?

**Answer:** Check the Deployments tab by bundle name, GAV, and timestamp. If the deployment is found, save the ID and resume status polling. Only re-upload once it is confirmed the previous request did not create a deployment.

### Exercise 6: PUBLISHED but remote checksum differs

Portal reports PUBLISHED, but the checksum of the JAR downloaded from Central differs from the checksum in the release manifest.

**Question:** Should the manifest be updated to match?

**Answer:** No. Keep the original manifest and bundle as evidence, halt release confirmation, cross-check the GAV, archive, and remote file, and investigate using the deployment ID. The manifest must reflect the artifact reviewed before publish.

### Exercise 7: Distinguishing two goals

A team wants to verify that builds are reproducible while also ensuring the tested binary is the exact binary published.

**Question:** How do these two goals differ?

**Answer:** Reproducible builds verify whether rebuilding from the same source/toolchain yields the same bytes. Promoting the same artifact ensures stages use the exact byte set that was tested and approved. You must store/promote the bundle to achieve the second goal; you can run a separate independent build to provide additional reproducibility evidence.

A trustworthy release pipeline must prove **which artifacts were produced from which commit, how they were tested and signed, which checksums identify that file set, and that those exact files were uploaded to Central**. Building the bundle once, storing it immutably, and re-verifying at every gate eliminates the gap between the tested binary and the binary users actually download.

## Official references

- [Sonatype: Publishing Requirements](https://central.sonatype.org/publish/requirements/) — POM metadata, sources/Javadoc, checksums, and signatures.
- [Sonatype: Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — uploading bundles, deployment ID, status, and publish.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — Central Publishing Maven Plugin.
- [Apache Maven: Maven Wrapper](https://maven.apache.org/wrapper/) — pinning the Maven runtime.
- [Gradle: Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — creating Maven publications and staging repositories.
- [Gradle: Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html) — signing publications.
- [GitHub Actions: Store and share data with workflow artifacts](https://docs.github.com/actions/using-workflows/storing-workflow-data-as-artifacts) — transferring artifacts between jobs.

This documentation is prepared for JVM library release workflows to Maven Central. Before releasing, verify plugin versions, Central requirements, and the CI configuration in use; never include tokens or private keys in artifact bundles.
