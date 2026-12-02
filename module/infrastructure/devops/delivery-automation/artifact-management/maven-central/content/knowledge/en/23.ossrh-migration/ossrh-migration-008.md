# Verifying Release and Separate SNAPSHOT Workflows After Migration

After migrating from OSSRH to the Central Publisher Portal, the team must prove both publishing flows work properly: official releases and SNAPSHOTs for testing. The two flows use different repositories, version rules, result verification methods, and retention commitments. A deploy command finishing successfully or a log stating "upload complete" is not enough to conclude migration is complete.

For releases, you must verify the bundle is received by the Portal, validation passes, the deployment is published, and files can be downloaded from Maven Central. For SNAPSHOTs, you must verify the namespace has the feature enabled, the build sends to the right snapshot endpoint, consumers can fetch the new build, and the team understands SNAPSHOTs do not undergo component validation, can be overwritten, and are cleaned up after 90 days.

## 1. Two Flows Have Different Acceptance Criteria

| Criterion | Release | SNAPSHOT |
| --- | --- | --- |
| Version | Stable version, not ending in `-SNAPSHOT` | Ends in `-SNAPSHOT` |
| Endpoint | Central Publisher Portal / Maven Central release workflow | `https://central.sonatype.com/repository/maven-snapshots/` |
| Namespace condition | Namespace verified and account has publish permissions | Namespace verified and SNAPSHOT publishing enabled |
| Validation | Has component validation on Portal | Does not run component validation like releases |
| Completion state | Portal deployment reaches `PUBLISHED` and artifact is downloadable | New SNAPSHOT artifact resolves from snapshot repository |
| Can replace contents for same version | Cannot modify/overwrite published components | Can update the same SNAPSHOT coordinates |
| Retention | Release artifacts are not purged under the deployment UI's 90-day policy | SNAPSHOTs are currently cleaned up after 90 days |
| Verification method | Status API, Validation Results, artifact URLs, checksums/signatures, consumer test | Namespace badge, snapshot metadata/artifact URLs, Maven/Gradle consumer test |

Do not use a single shared checklist for both. If a SNAPSHOT does not appear in the Deployment tab or has no Validation Results, that does not automatically mean an error; it is a separate repository flow. Conversely, a release must not be considered complete merely because files were uploaded to staging.

## 2. Preparing the Post-Migration Verification Environment

Before running tests, agree on one set of details:

- Test namespace and GAV under the organization's management.
- Central Portal user token stored in the secret store.
- Plugin ID/version and API type used by the pipeline.
- Corresponding release endpoint or SNAPSHOT endpoint.
- Pinned Git tag/commit and build toolchain.
- Public GPG key/fingerprint published through a trusted channel.
- Artifact store or location storing logs, bundles, checksums, and release manifest.

Do not use an existing release GAV to attempt re-uploading. Release artifacts on Maven Central are immutable. Use a new version dedicated to the migration test; if you need to re-verify contents after publishing, create another version.

### Checking Endpoints and Tokens

Review the following items:

| Component | Release | SNAPSHOT |
| --- | --- | --- |
| Maven/Gradle plugin | Central Publishing Maven Plugin, Portal API client, or selected community plugin | Central Publishing Maven Plugin 0.7.0 or newer, Maven Deploy Plugin, or Gradle `maven-publish` |
| Target repository | Central Publisher Portal | Central Portal Snapshots |
| Credentials | Central Portal user token | Central Portal user token |
| Legacy endpoint | No more `oss.sonatype.org`/`s01.oss.sonatype.org` | Do not use legacy OSSRH snapshots endpoint |
| Confirmation step | Validation and publish | Confirm files can be downloaded from snapshot repository |

If the pipeline still uses the OSSRH Staging API compatibility service, note explicitly whether the plugin uses the Nexus Staging API or Maven-like PUT API. With a Nexus Staging plugin, the close operation transfers the staging repository to the Portal; with a Maven-like API, manual upload is required. Either way, inspect the Portal deployment after transfer.

## 3. Verifying Account and Namespace Information

Sign in to Central Portal using an account with publish permissions. Check:

1. The namespace appears in the list and has `verified` status.
2. The test GAV belongs to that namespace.
3. A new user token has been generated in the Portal.
4. CI secrets map accurately to the token username/password.
5. The server ID in Maven `settings.xml` matches the plugin's `publishingServerId` or repository ID.
6. Gradle properties/credentials are pulled from a secret store and not committed.
7. The pipeline no longer uses the old OSSRH token.

For SNAPSHOTs, open the Namespaces page and verify the namespace has the `SNAPSHOTs enabled` badge. If not, the namespace manager enables it via the three-dots menu > Enable SNAPSHOTs > Confirm. This feature is enabled per namespace.

Do not infer publish permissions merely because a user can sign in to the Portal. If a namespace does not appear or the account lacks permission, resolve access permissions before testing the pipeline.

## 4. Verifying the Release Flow Using a Compatible Nexus Staging Plugin

If migration retains a legacy plugin using the Nexus Repository Manager 2 Staging API, the base endpoint must point to:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/
~~~

After building and uploading, the plugin performs the close operation. In the compatibility service, close is the event that transfers the repository to the Central Publisher Portal; it does not mean the release has been published.

Verification process:

1. Run a release with a new test GAV.
2. Confirm the plugin uploads the complete POM, JAR/classifiers, signatures, and checksums.
3. Run close per the plugin's workflow.
4. Open Central Portal > Deployments and find the new deployment.
5. Save the Portal deployment ID; do not confuse it with the compatibility repository key.
6. Check the publishing type: `user_managed`, `automatic`, or `portal_api`.
7. Monitor the deployment until its final state.

If using `user_managed`, the deployment must reach `VALIDATED` before an authorized user clicks Publish or calls the publish API. If using `automatic`, the Portal automatically starts publishing after validation. If using `portal_api`, CI continues controlling status/publish via the Publisher API.

If close fails to create a deployment, check the repository key, plugin logs, namespace, and compatibility service status. Do not conclude publish succeeded from close's exit code alone.

## 5. Verifying the Release Flow Using Maven-like PUT API

If the pipeline uses Maven `maven-deploy` or Gradle `maven-publish` via the compatibility endpoint, the repository URL has the form:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
~~~

After all PUT requests finish, CI must call the manual upload endpoint from the same egress IP:

~~~text
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
~~~

Example:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.example?publishing_type=user_managed"
~~~

`CENTRAL_AUTH` is a Bearer token created from the Central Portal user token. Do not write real tokens into scripts or logs.

If CI does not call manual upload immediately after PUT, you can locate the repository key via the search endpoint and then call `manual upload/repository/<key>`. When found, record separately:

- Compatibility repository key.
- Portal deployment ID if already transferred.
- Release namespace/GAV.
- Egress IP and CI run that created the staging repository.

Do not use a repository key to call Portal Publisher API status. After manual upload creates a deployment, check the deployment ID and status in the Portal like a normal release flow.

## 6. Verifying Releases via Direct Portal Publisher API

For pipelines that build bundles themselves, upload via:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

The multipart request contains the `bundle` part. When the upload is accepted, the API returns HTTP 201 and a deployment ID. Save the ID into the release record before proceeding to the next step.

Query status via POST:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

States:

| State | Meaning | Verification Result |
| --- | --- | --- |
| `PENDING` | Deployment awaiting validation | Portal received bundle; continue polling |
| `VALIDATING` | Validating | Wait for result |
| `VALIDATED` | Validation succeeded | Can publish if `user_managed` |
| `PUBLISHING` | Syncing to Maven Central | Continue polling |
| `PUBLISHED` | Published successfully | Proceed to check files from repository |
| `FAILED` | Validation or publishing failed | Save errors and Validation Results, classify root cause |

HTTP 200 when calling status only means the API returned a response. If `deploymentState` is `FAILED`, the pipeline must still report a failed release. When `VALIDATED` with `user_managed`, call POST:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

After HTTP 204, continue polling until `PUBLISHED`. With `automatic`, do not call manual publish again.

## 7. Inspecting Release Contents Before Publishing

Before clicking Publish or letting automatic publishing run, inspect every component in the deployment:

- GAV matches the namespace and the release version has no `SNAPSHOT` suffix.
- POM has name, description, project URL, license, developers, and SCM.
- Parent POM/BOM needed by consumers can be resolved.
- Modules with non-`pom` packaging include the main JAR, sources JAR, and Javadoc JAR.
- Deployed files have valid `.md5` and `.sha1` checksums; `.sha256`/`.sha512` can also be included.
- Artifacts are OpenPGP-signed as required; signing key fingerprint is verified via a trusted source.
- Maven Repository Layout and filenames match GAV/version/classifier.
- No placeholders, secrets, or temporary build files in the bundle.

If validation fails, read each error in Validation Results, fix the build, and create a new deployment. Do not modify an uploaded deployment by swapping files in staging. If a `FAILED` deployment needs Central Support investigation, keep the deployment and error data.

## 8. Verifying a Release After PUBLISHED

`PUBLISHED` is a necessary condition, yet pipelines should also have a step verifying contents from the public repository.

Example GAV:

~~~text
com.example.platform:runtime-api:2.4.0
~~~

POM path:

~~~text
https://repo.maven.apache.org/maven2/com/example/platform/runtime-api/2.4.0/runtime-api-2.4.0.pom
~~~

JAR path:

~~~text
https://repo.maven.apache.org/maven2/com/example/platform/runtime-api/2.4.0/runtime-api-2.4.0.jar
~~~

You can check HTTP and download the file:

~~~bash
curl --fail --show-error --location \
  --output runtime-api-2.4.0.jar \
  https://repo.maven.apache.org/maven2/com/example/platform/runtime-api/2.4.0/runtime-api-2.4.0.jar
~~~

After downloading:

1. Compare GAV and metadata in the POM against the release manifest.
2. Compute SHA-256 of the downloaded file and compare against the approved artifact.
3. Verify the detached signature using a trusted public key.
4. Download sources/Javadoc if required by the publication.
5. Check every module in the release set, not just the root artifact.
6. Run a consumer smoke test with a fresh local Maven repository.

Do not rely solely on Central search results because the search index can update more slowly than the repository. If `PUBLISHED` yet artifact URLs are not immediately available, check status, perform bounded retries, and log timestamps. If after a reasonable time artifacts remain unavailable or contents are inconsistent, use the deployment ID to contact Central Support.

## 9. Maven Consumer Smoke Test for Releases

Create a standalone consumer POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.verification</groupId>
    <artifactId>release-smoke-test</artifactId>
    <version>1.0.0</version>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>runtime-api</artifactId>
            <version>2.4.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Run in a directory outside the library checkout, with a fresh local repository:

~~~bash
rm -rf /tmp/m2-release-smoke
./mvnw -f consumer/pom.xml \
  -Dmaven.repo.local=/tmp/m2-release-smoke \
  -B -ntp dependency:tree
~~~

This test confirms Maven can fetch the POM/JAR and resolve parent/dependency metadata from the remote repository, without relying on `~/.m2` of the build machine. If a child POM points to an unpublished parent, the smoke test will catch a `Non-resolvable parent POM` error.

## 10. Verifying Separate SNAPSHOT Permissions and Endpoints

SNAPSHOTs do not use the release upload endpoint. Before testing:

1. Open Central Portal > Namespaces.
2. Confirm the namespace is `verified`.
3. Confirm the `SNAPSHOTs enabled` badge appears.
4. Check that the version ends in `-SNAPSHOT`.
5. Confirm the build points to `https://central.sonatype.com/repository/maven-snapshots/`.
6. Use the new Central Portal user token.
7. Record the commit, timestamp, and test GAV.

If the namespace does not have SNAPSHOTs enabled, an authorized user enables it in the namespace menu. Do not send a SNAPSHOT version to a release deployment expecting the Portal to process it as a release.

## 11. Publishing SNAPSHOTs with Maven

Central Publishing Maven Plugin supports SNAPSHOTs starting in version 0.7.0 and above. When the version ends in `-SNAPSHOT`, the plugin automatically sends components to the appropriate snapshot repository.

Example POM:

~~~xml
<version>2.5.0-SNAPSHOT</version>

<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>YOUR_VERIFIED_PLUGIN_VERSION</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Replace the placeholder with a specific verified version, at least `0.7.0`. Credentials for server ID `central` must match `settings.xml` and contain the Portal token.

If using the default Maven Deploy Plugin, configure `snapshotRepository`:

~~~xml
<distributionManagement>
    <snapshotRepository>
        <id>central-portal-snapshots</id>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Run:

~~~bash
./mvnw -B -ntp clean deploy
~~~

Do not use the deploy task result to conclude a SNAPSHOT passed validation. This flow does not run component validation like releases.

## 12. Publishing SNAPSHOTs with Gradle

Gradle `maven-publish` can send SNAPSHOTs directly to the repository:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.platform"
version = "2.5.0-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "runtime-api"
        }
    }
    repositories {
        maven {
            name = "centralPortalSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("centralUsername").orNull
                password = providers.gradleProperty("centralPassword").orNull
            }
        }
    }
}
~~~

Load Gradle properties from user-level configuration or a CI secret store. Do not commit credentials.

Run the publish task matching the configured publication/repository:

~~~bash
./gradlew publish
~~~

After the task completes, verify the repository contains metadata and artifacts for the right GAV. Because SNAPSHOTs can update, check for a newer timestamp/build number rather than only checking the logical version name.

## 13. Verifying SNAPSHOTs from Repository and Consumers

The snapshot directory path has the form:

~~~text
https://central.sonatype.com/repository/maven-snapshots/com/example/platform/runtime-api/2.5.0-SNAPSHOT/
~~~

Check metadata:

~~~text
maven-metadata.xml
runtime-api-2.5.0-<timestamp>-<buildNumber>.pom
runtime-api-2.5.0-<timestamp>-<buildNumber>.jar
~~~

Timestamp/build number names are examples; do not manually create or rename these files. The repository manages mapping from the logical `-SNAPSHOT` version to the specific build.

### Maven Consumer

Declare the SNAPSHOT repository:

~~~xml
<repositories>
    <repository>
        <id>central-portal-snapshots</id>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

Dependency:

~~~xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>runtime-api</artifactId>
    <version>2.5.0-SNAPSHOT</version>
</dependency>
~~~

Run with a clean local repository and force SNAPSHOT updates:

~~~bash
rm -rf /tmp/m2-snapshot-smoke
./mvnw -f consumer/pom.xml \
  -Dmaven.repo.local=/tmp/m2-snapshot-smoke \
  -U -B -ntp dependency:tree
~~~

### Gradle Consumer

~~~kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")
        content {
            includeModule("com.example.platform", "runtime-api")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.platform:runtime-api:2.5.0-SNAPSHOT")
}
~~~

Verify:

~~~bash
./gradlew --refresh-dependencies dependencyInsight \
  --dependency runtime-api \
  --configuration runtimeClasspath
~~~

Refresh cache deliberately when verifying a new SNAPSHOT build. Do not keep refresh enabled continuously in every build as it increases network requests.

## 14. Separating the Two Pipelines and Two Acceptance Gates

Do not use the same condition "publish task exit code 0" for both releases and SNAPSHOTs.

| Gate | Release Acceptance | SNAPSHOT Acceptance |
| --- | --- | --- |
| Identity | Stable GAV, approved tag/commit | GAV has `-SNAPSHOT`, identified commit |
| Namespace | Verified, with release permissions | Verified and `SNAPSHOTs enabled` |
| Endpoint | Portal release workflow | Snapshot repository URL |
| Build evidence | Tests, POM, sources/Javadoc, signatures/checksums | CI tests, POM, artifact, and source revision |
| Portal validation | Must reach `VALIDATED` | Not applicable |
| Publish completion | `PUBLISHED` | Artifact and metadata downloadable |
| Consumer test | Resolve release from Maven Central | Resolve SNAPSHOT from snapshot repository |
| Immutability | Do not overwrite same GAV | Can update same SNAPSHOT |
| Retention | Stable release artifacts | Cleaned up after 90 days |

Job credentials and triggers should be separated:

- Release jobs run only on protected tags/release workflows.
- SNAPSHOT jobs may run on permitted development branches.
- Do not grant release tokens to untrusted pull requests.
- Use proper secret scoping; even if both flows use Portal tokens, job execution permissions must be restricted.
- Release jobs have an approval gate if using `user_managed`.
- SNAPSHOT jobs must run tests because the Portal does not validate components.

## 15. End-to-End Migration Test Suite

Execute in order to confirm both flows:

### Test A — Release via Compatible Plugin

1. Use a new test release GAV.
2. Confirm the new token and compatibility endpoint match the plugin type.
3. Build, sign, generate checksums, and upload.
4. Close the Nexus staging repository or call manual upload if using the Maven-like API.
5. Locate the Portal deployment and save the deployment ID.
6. Monitor validation and fix errors if needed.
7. Publish the `VALIDATED` deployment.
8. Wait for `PUBLISHED` and download files from Maven Central.

### Test B — Release Consumer

1. Create a consumer project outside the source checkout.
2. Use a fresh local Maven repository.
3. Resolve the dependency by the newly published GAV.
4. Verify POM, parent, dependency tree, and JAR.
5. Verify checksums/signatures against the release manifest.

### Test C — SNAPSHOT Publish

1. Confirm the namespace has the `SNAPSHOTs enabled` badge.
2. Use a version ending in `-SNAPSHOT`.
3. Publish to the snapshot repository URL.
4. Confirm metadata and new artifact appear.
5. Record the timestamp/build number and commit that built the SNAPSHOT.

### Test D — SNAPSHOT Consumer

1. Use a separate Maven or Gradle consumer.
2. Configure the snapshot repository only for the test module.
3. Use a fresh cache or deliberately refresh dependencies.
4. Resolve the exact SNAPSHOT.
5. Re-publish the same SNAPSHOT version with a verifiable test change.
6. Confirm metadata points to the new build and the consumer can fetch the new build after refresh.

### Test E — Negative Tests

- Try the old OSSRH token to confirm pipelines no longer rely on legacy secrets; requests may return 401.
- Try a release version with a `SNAPSHOT` suffix through the release workflow and confirm it is rejected.
- Test a release consumer using only Maven Central without declaring a snapshot repository.
- Verify the pipeline does not re-upload an already `PUBLISHED` release GAV.
- Verify a release cannot pass merely because upload/close commands returned exit code 0.

Negative tests should use test namespaces/versions and avoid polluting production coordinates. Do not attempt to republish an already released GAV to test immutability.

## 16. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Close succeeds yet release is not `PUBLISHED` | Close only transfers staging repository to Portal | Locate deployment, monitor validation, and publish per publishing type |
| No deployment after Maven-like PUT | Missing manual upload or different IP | Call manual endpoint after PUT from same IP; check repository key |
| Portal reports `FAILED` | Bundle failed validation | Read Validation Results, fix bundle, and create a new deployment |
| HTTP 401 | Still using OSSRH token or wrong header | Replace with Central Portal user token and check Bearer auth |
| `PUBLISHED` yet consumer resolution fails | POM/parent/dependency metadata unresolved or checking wrong repository | Download POM directly and use a fresh local Maven repository |
| Release artifact lacks sources/Javadoc | Plugin did not generate classifiers or bundle missing files | Check build lifecycle/publication and requirements |
| Checksum/signature mismatch | Artifact modified after signing or bundle is not the reviewed build | Halt verification, compare against manifest, and re-sign new bundle if unpublished |
| SNAPSHOT rejected | Namespace not enabled or wrong endpoint | Check badge and snapshot repository URL |
| SNAPSHOT has no Validation Results | Using snapshot workflow | Check artifact URL and CI tests; do not wait for release validation |
| Consumer does not pick up new SNAPSHOT | Metadata/dependency cache | Maven use `-U`; Gradle use `--refresh-dependencies` |
| Old SNAPSHOT disappeared | Exceeded 90-day cleanup window | Republish test build or move to a release if stable |
| Central search does not show release yet | Search index updates slowly | Check repository URL directly; monitor sync time |

When opening a support ticket, record namespace, GAV, plugin/version, endpoint, deployment ID, timestamp, errors, and logs with secrets masked. Do not send user tokens, passwords, or private keys.

## 17. Migration Acceptance Checklist

### Release

- [ ] No legacy OSSRH release endpoints remain.
- [ ] Uses Central Portal user token.
- [ ] Namespace verified and GAV belongs to namespace.
- [ ] Plugin/API properly classified.
- [ ] Nexus close or manual upload creates Portal deployment.
- [ ] Deployment ID saved and queried via Publisher API.
- [ ] Validation passes with no remaining errors.
- [ ] `USER_MANAGED` published; `AUTOMATIC` monitored.
- [ ] Deployment reaches `PUBLISHED`.
- [ ] POM/JAR/classifiers downloadable from Maven Central.
- [ ] Checksums and signatures match approved artifacts.
- [ ] Consumer test run with a clean local Maven repository.

### SNAPSHOT

- [ ] Namespace has SNAPSHOTs enabled.
- [ ] Version has `-SNAPSHOT` suffix.
- [ ] Endpoint matches Central Portal Snapshots.
- [ ] Credentials use Portal user token.
- [ ] Maven/Gradle publish task sends artifacts successfully.
- [ ] Snapshot metadata and timestamped artifacts downloadable.
- [ ] Consumer test resolves from snapshot repository.
- [ ] Cache refresh shows new build upon republish.
- [ ] Team understands there is no component validation and 90-day cleanup applies.
- [ ] No long-term production dependencies on SNAPSHOTs.

## 18. Practical Exercises

### Exercise 1: Nexus Close Succeeded

The Nexus Staging plugin reports close succeeded. The pipeline marks the release complete without checking the Portal.

**Question:** What evidence is missing?

**Answer:** You must confirm the deployment appeared in the Portal, save the deployment ID, track validation, and publish to `PUBLISHED`. Close in the compatibility workflow only transfers the repository to the Portal.

### Exercise 2: Maven-like API Creates No Deployment

Gradle `maven-publish` PUTs artifacts successfully yet the Deployments tab is empty.

**Question:** What should be checked first?

**Answer:** Determine whether manual upload was called and whether it ran from the same IP as the PUT requests. If not, call `manual upload/defaultRepository` or search the repository key and transfer.

### Exercise 3: Release Is PUBLISHED Yet Fails to Resolve

Portal shows `PUBLISHED` yet the Maven consumer reports `Non-resolvable parent POM`.

**Question:** Which test distinguishes local cache from an unpublished parent?

**Answer:** Use a standalone consumer with `-Dmaven.repo.local` pointing to a fresh directory, download the child/parent POMs directly, and run `dependency:tree`. Inspect the entire ancestor chain.

### Exercise 4: SNAPSHOT Has No Validation

The team publishes a SNAPSHOT and sees no Validation Results.

**Question:** Should a ticket be opened for missing validation?

**Answer:** No. SNAPSHOTs do not run component validation like releases. Verify namespace enabled, endpoint, metadata/artifacts, and the team's CI tests.

### Exercise 5: Consumer Does Not See New SNAPSHOT

The publisher re-sends the same version `2.5.0-SNAPSHOT` yet the Maven consumer still uses the old build.

**Question:** What should be checked and done?

**Answer:** Check `maven-metadata.xml`/timestamped artifacts and run Maven with `-U` or Gradle with `--refresh-dependencies`. Do not refresh continuously in every build.

### Exercise 6: Wrong Token Used

A release through the compatibility endpoint returns HTTP 401 after migration.

**Question:** What needs to be verified?

**Answer:** Check whether the pipeline is still using the legacy OSSRH token. Generate a Central Portal user token, update secrets, and confirm server ID and `Bearer` header.

### Exercise 7: Completion Criteria for Both Flows

A release reaches `VALIDATED` yet is not published; a SNAPSHOT uploads successfully and consumers can resolve it.

**Question:** Which flow is complete?

**Answer:** The SNAPSHOT meets the test publish/consume criteria if metadata and artifacts are accurate. The release is not yet complete because `VALIDATED` only means validation passed; you must publish and confirm `PUBLISHED`, then verify artifacts from Maven Central.

Migration is accepted only when the team can prove two independent outcomes: **releases pass through Portal validation and finish `PUBLISHED`, while SNAPSHOTs go to their separate repository and resolve for consumers after the namespace feature is enabled**. Keeping two pipelines, two acceptance gates, and two verification methods avoids mistaking an upload for an official release or expecting SNAPSHOTs to carry the same guarantees as releases.

## Official References

- [Sonatype: Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatibility workflow, close/manual upload, and limitations.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — bundle upload, status, publish, and drop.
- [Sonatype: Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — validation, publish, immutability, and deployment UI.
- [Sonatype: Publishing -SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) — enabling namespace, publishing/consuming SNAPSHOTs, no validation, and cleanup.
- [Sonatype: Publishing Requirements](https://central.sonatype.org/publish/requirements/) — GAV, POM, sources/Javadoc, checksums, and signatures.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — official Maven plugin and publish configuration.

This document was cross-checked against current Sonatype guidance on November 30, 2026. Check documentation and plugin versions before implementation because endpoints, UI, and service limits may be updated.
