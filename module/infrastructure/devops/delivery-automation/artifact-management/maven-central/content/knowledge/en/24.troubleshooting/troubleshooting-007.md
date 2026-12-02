# Handling Conflicts When a Version Already Exists and Cannot Be Overwritten

When publishing to Maven Central encounters `403 Forbidden`, `Artifact updating`, or `RepositoryWritePolicy`, the pipeline is usually attempting to push different content to an already published release coordinate. Maven Central enforces immutability for releases: once a component has been published, the publisher cannot replace the JAR, POM, sources, Javadoc, signatures, or checksums, nor delete the component to re-upload under the same version.

How to handle it depends on the actual state:

- If the GAV is already in **PUBLISHED** state, release a new version and guide consumers to upgrade.
- If the new deployment is only **VALIDATED** or **FAILED**, you can drop the unpublished deployment, fix the bundle, and create a new deployment; first confirm the GAV does not already exist from an earlier publish.
- If the deployment is **PENDING**, **VALIDATING**, or **PUBLISHING**, wait for a clear state before retrying.
- If Central Search does not show the version yet while files already exist in the repository, inspect the Maven repository directly and check deployment state before republishing.

This lesson guides you through identifying conflicting GAVs, reading Portal states, handling 403 errors, distinguishing unpublished deployments from public releases, releasing a replacement version, and preventing pipelines from reusing versions.

## 1. Why Cannot a Published Release Be Overwritten?

Maven Central is a release repository. When a publisher releases a component, the contents of that version become a stable anchor so other projects can rebuild reliably with the same dependency. If the same GAV could change after publishing, two consumers declaring the same version could download different bytes at two different times.

Therefore, Sonatype does not allow modifying, replacing, or deleting published components. This rule applies even if the publisher discovers a bug only minutes after releasing. The remedy is to release a new version containing the fixed content. [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/) and [FAQ — Can I change or delete a published component?](https://central.sonatype.org/faq/can-i-change-a-component/).

A Maven component is identified by coordinates:

```text
groupId:artifactId:version
com.example.payment:payment-client:1.4.2
```

In Maven Repository Layout, this coordinate maps to the directory:

```text
com/example/payment/payment-client/1.4.2/
```

The version directory can contain the POM, main JAR, sources JAR, Javadoc JAR, signatures, and checksums. These files are part of the published release. If the sources JAR is wrong or missing, you cannot upload a new sources file into the same GAV afterward; you must release a new version with the complete, accurate set of files.

### Conflict Example

A published release:

```text
com.example.payment:payment-client:1.4.2
```

The pipeline is later re-run with a fixed JAR while still using version `1.4.2`. Central rejects it because the pipeline is trying to alter the contents of an existing release. Renaming the deployment, clearing local caches, creating a new Portal token, or rerunning deploy commands will not make that version writable.

If the fix is backward-compatible per the project's versioning policy, you can release `1.4.3`. If the change breaks compatibility, choose a minor/major version aligned with the library's SemVer rules.

## 2. Identifying the Exact Conflicting Component

Before changing the version, locate the exact coordinate Central is reporting errors on. Do not look only at the JAR filename or deployment name.

Record the following fields:

| Field | What to check |
| --- | --- |
| groupId | Are the namespace and group path accurate? |
| artifactId | Does any module in a multi-module build reuse an artifactId? |
| version | Do the POM, Gradle publication, release tag, and CI variables share the same version? |
| classifier | Is the conflicting file the main JAR, sources, javadoc, or a custom classifier? |
| extension | Is the file a JAR, POM, ZIP, or another format? |
| Deployment ID | Is this the current deployment or an older upload? |
| Deployment state | Is it PUBLISHED, VALIDATED, FAILED, or still processing? |

Some common causes:

- A CI release tag was used previously and the pipeline was re-run.
- Version is hardcoded in a parent POM or Gradle convention plugin.
- Multiple modules accidentally share the same GAV.
- Sources/Javadoc were built in a separate job and attempted to upload later after the main release had published.
- A job retried after a timeout when the previous upload had actually succeeded in publishing.
- A release tag was moved to a different commit from the released commit while still producing the same version.
- A parent POM or BOM was already published and the pipeline tried to update dependency management under the same version.

A different classifier does not create a new release version. Adding `sources`, `javadoc`, or another classifier after a GAV has already published still counts as trying to append content to an already published release.

## 3. Distinguishing an Unpublished Deployment from an Existing Component

Central Publisher Portal manages upload, validation, and publishing through deployment states. Deployment state is not the same as the state of a component already existing on Maven Central.

| Deployment state | Meaning | Appropriate action |
| --- | --- | --- |
| PENDING | Bundle uploaded and waiting for validation processing | Wait, query the same Deployment ID again |
| VALIDATING | Portal is validating the bundle | Wait for results; do not re-upload just because a job is waiting |
| VALIDATED | Bundle passed validation, waiting for manual publish if using user-managed | Publish that deployment or drop if you do not want to release |
| PUBLISHING | Portal is syncing components to Central | Wait until PUBLISHED or FAILED |
| PUBLISHED | Deployment has been pushed to Maven Central | GAV is immutable; fix issues with a new version |
| FAILED | Upload, validation, or publishing failed; details in errors | Read errors, fix root cause, and create a new deployment; keep deployment if sending to Support |

The Portal Publisher API provides status via the `/api/v1/publisher/status?id={deploymentId}` endpoint. If using the API, save the Deployment ID from the upload response and continue querying that exact ID. [Sonatype — Publisher API: Verify Status](https://central.sonatype.org/publish/publish-portal-api/).

### When Can a Deployment Be Dropped?

A deployment in `VALIDATED` or `FAILED` state can be dropped via the Portal UI or Publisher API. This cleans up an unpublished deployment; it does not delete a release already on Maven Central.

If a deployment is `FAILED` and requires a support ticket, Sonatype recommends keeping the deployment so they can inspect the files and associated data. Do not drop it merely to tidy the screen before saving errors and evidence. [Sonatype — Publish or Drop a Deployment](https://central.sonatype.org/publish/publish-portal-api/).

If a deployment is `PENDING`, `VALIDATING`, or `PUBLISHING`, do not immediately create a second upload. First wait or query status. Uncontrolled retries can create multiple deployments for the same release and make it harder to tell which deployment gets published.

## 4. Diagnosing 403 Errors and RepositoryWritePolicy

A common symptom when attempting to republish a release is:

```text
403 - Forbidden
RepositoryWritePolicy
Artifact updating: Repository='releases:Releases'
does not allow updating artifact='/com/example/payment/payment-client/1.4.2/payment-client-1.4.2-sources.jar'
```

The `Artifact updating` or `RepositoryWritePolicy` message indicates the publisher is trying to update an artifact already present in the release repository. Sonatype advises checking the version and artifact name in the publishing job to confirm whether the component was previously uploaded. If it is indeed a duplicate release, use a new version. If you verified that you are not attempting to republish an existing component yet still receive 403, contact Central Support. [Sonatype — 403 Forbidden or does not allow updating artifact](https://central.sonatype.org/faq/403-error/).

### 403 Diagnostic Checklist

1. Extract the exact GAV and artifact path from the error message.
2. Check the release tag and actual version produced by Maven/Gradle.
3. Search for the GAV in Central Portal or query the Maven repository directly.
4. Check pipeline history to see whether the same version was published in a prior run.
5. Inspect the parent POM, BOM, and child modules for duplicated published artifacts.
6. If the GAV already exists, create a new version; do not alter repository permissions or look for ways to enable redeploy.
7. If the GAV does not exist yet the error persists, save logs and contact Central Support to verify namespace permissions or repository state.

HTTP 403 does not always mean a duplicate GAV. Read the body and specific rule message. For `RepositoryWritePolicy` errors with `Artifact updating`, check for GAV reuse before changing credentials or plugins.

## 5. Checking Maven Central Directly

Central Search and the Maven repository serve two different purposes. Search helps locate components; the repository URL shows whether artifact files are directly downloadable yet. After the Portal reports `PUBLISHED`, Search may take time to update its index.

### Checking the POM Path

Convert dots in groupId to slashes and append artifactId/version:

```text
groupId:    com.example.payment
artifactId: payment-client
version:    1.4.2

Repository path:
com/example/payment/payment-client/1.4.2/payment-client-1.4.2.pom

URL:
https://repo.maven.apache.org/maven2/com/example/payment/payment-client/1.4.2/payment-client-1.4.2.pom
```

On Linux/macOS, you can inspect the response headers:

```bash
curl -fI \
  https://repo.maven.apache.org/maven2/com/example/payment/payment-client/1.4.2/payment-client-1.4.2.pom
```

If it returns `200`, the POM file is already served at that path. Inspect the JAR, sources, Javadoc, and checksums as needed. If it returns `404`, recheck the GAV, path, publish timestamp, and deployment state; do not immediately assume the version does not exist based solely on Central Search.

### Using Maven with a Clean Local Repository

Maven may serve results from the local cache. To test remote resolution in a fresh local repository:

```bash
mvn -Dmaven.repo.local=./target/m2-check \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get \
  -Dartifact=com.example.payment:payment-client:1.4.2
```

This confirms whether coordinates resolve in a clean local repository. If your organization uses a Nexus/Artifactory mirror, requests may still go through an internal proxy; when verifying contents directly from Central, check your repository manager URL and upstream checksums accordingly.

Do not delete all of `~/.m2/repository` or the Gradle cache as a way to resolve publish conflicts. Local caches do not govern Maven Central write permissions and cannot make a published release writable.

## 6. Choosing a Replacement Version Properly

Once a GAV is published, create a new version according to the project's versioning policy. Examples:

| Situation | Published version | Suggested next version |
| --- | --- | --- |
| Backward-compatible bug fix | 1.4.2 | 1.4.3 |
| Backward-compatible API addition | 1.4.2 | 1.5.0 |
| Breaking API change | 1.4.2 | 2.0.0 |
| Fixing POM metadata or dependency declarations | 1.4.2 | 1.4.3 or appropriate version per project policy |
| Missing or wrong Sources/Javadoc | 1.4.2 | 1.4.3 with complete file set |

The table above follows Semantic Versioning as an example; a project may have a different policy. What matters is that the new version represents a new release and does not collide with any already published version.

Avoid:

- Attempting to re-upload the same version with a fixed JAR.
- Changing only the classifier to bypass the conflict.
- Creating a different groupId or artifactId just to evade duplicate-version checks when the component is still the same library.
- Using timestamp or build-number versions outside the project's release policy.
- Using `-SNAPSHOT` as a way to patch an already published stable release.

A new version must be updated consistently across the POM, Gradle publication, release tag, changelog, BOM/platform, and installation documentation.

### Maven Example

Old POM:

```xml
<groupId>com.example.payment</groupId>
<artifactId>payment-client</artifactId>
<version>1.4.2</version>
```

New POM for a backward-compatible fix:

```xml
<groupId>com.example.payment</groupId>
<artifactId>payment-client</artifactId>
<version>1.4.3</version>
```

If the version is managed by a parent POM or property, update the exact central version source and verify the effective POM to avoid a module still publishing with the old version.

### Gradle Example

```kotlin
group = "com.example.payment"
version = "1.4.3"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            groupId = project.group.toString()
            artifactId = "payment-client"
            version = project.version.toString()
        }
    }
}
```

Inspect the publication task and generated POM before running publish. Do not change only the Git tag while the publication version still reads from an old property.

## 7. Multi-Module Builds: Skipping Already Published Modules

In a multi-module Maven project, the parent and some child modules may already have been published in a previous release. When only one child module has a new version, including all old components in the bundle can cause the publish to fail due to duplicate GAVs.

Central Publishing Maven Plugin has the `ignorePublishedComponents` option. When enabled, the plugin skips previously published components in the current bundle. This option is useful when publishing only new modules or new versions of specific modules. The default is `false`. [Sonatype — Maven plugin configuration: ignorePublishedComponents](https://central.sonatype.org/publish/publish-portal-maven/).

Example:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <ignorePublishedComponents>true</ignorePublishedComponents>
  </configuration>
</plugin>
```

Understand its exact behavior:

- The plugin skips previously published components; it does not update old components.
- Modules with new versions are still included in the bundle.
- If the parent POM changed dependency management while keeping the old GAV, that parent cannot be updated either. You must release a new version of the parent if the parent's contents changed.
- Do not enable this option to hide an already published version whose binary was just modified. That case requires a new version for the modified module.

With Gradle multi-project builds, configure publications so only modules with new versions are published and do not re-run publications for already released modules under the same GAV.

## 8. Distinguishing Release Conflicts from Validation Errors

Not every publish failure is a version conflict. Portal validation can reject a bundle due to missing POM metadata, source/Javadoc JARs, signatures, checksums, namespaces, or Maven Repository Layout structure.

| Symptom | Likely cause | Action |
| --- | --- | --- |
| 403 / Artifact updating | Trying to republish files belonging to an existing GAV | Check GAV; if already published, bump version |
| Deployment FAILED / missing POM | Bundle missing POM or wrong Maven layout | Fix bundle and create a new deployment |
| Deployment FAILED / missing sources | Sources JAR not generated | Add sources JAR to a new bundle |
| Deployment FAILED / invalid signature | Signature does not match file or wrong key | Re-sign bundle before publishing |
| Deployment VALIDATED yet not on Central | Waiting for Publish action or sync state | Publish deployment or wait for PUBLISHING to complete |
| Missing in Search yet repository URL returns 200 | Search index not yet updated | Use repository URL and wait for index update |
| PUBLISHED yet consumer dependencies still pull old copy | Local cache or proxy cache | Check checksums and consumer/proxy caches |
| New POM did not change dependencies | Consumer still uses old BOM/version | Update dependency declarations or dependency management |

If validation fails before publishing and the GAV does not yet exist, you can fix the errors and upload a new deployment. Central Publisher Portal describes the workflow: view Validation Results, fix the build locally, and submit an updated deployment. There is no need to bump the version simply because a validation attempt failed, provided no release component with the same GAV has been published yet. [Sonatype — Component Validation](https://central.sonatype.org/publish/publish-portal-guide/).

## 9. Guiding Consumers to Move to the New Version

Publishing a new version only completes the producer side. Consumers still need to update their dependencies to pick up the fix.

### Maven Dependency

```xml
<dependency>
  <groupId>com.example.payment</groupId>
  <artifactId>payment-client</artifactId>
  <version>1.4.3</version>
</dependency>
```

If a project uses a Maven BOM, update the BOM version or `dependencyManagement` so consumer modules resolve the new version properly. Inspect the dependency tree:

```bash
mvn dependency:tree \
  -Dincludes=com.example.payment:payment-client
```

### Gradle Dependency

```kotlin
dependencies {
    implementation("com.example.payment:payment-client:1.4.3")
}
```

Inspect the resolved version:

```bash
./gradlew dependencyInsight \
  --dependency payment-client \
  --configuration runtimeClasspath
```

If using version catalogs, platforms/BOMs, or dependency constraints, update the corresponding version management source. Do not rely on dynamic versions to automatically dodge bugs; concrete versions keep builds reproducible and reviewable.

### Communicating to Users

Release notes should state:

- What issue existed in the old version and its scope of impact.
- Which issue the new version fixes.
- Whether there are breaking API or behavioral changes.
- How consumers need to update dependencies, BOMs, or plugins.
- If security-related, provide the advisory/CVE and recommended upgrade urgency.

You cannot expect Central to automatically switch consumers from an old version to a new version. Consumers will continue using the old version until their dependency declarations are updated.

## 10. Preventing Duplicate Version Publishes in CI/CD

Version conflicts often stem from uncontrolled release pipelines. Put checks in place before granting publish execution:

1. **Version preflight**: confirm the version has not been released and the tag has not been used for different content.
2. **Protected release tags**: restrict tag creation permissions and disallow modifying tags after a release pipeline runs.
3. **Single publisher lock**: prevent two pipelines from publishing the same GAV concurrently.
4. **Build once**: produce the bundle from a fixed commit, record checksums, and do not rebuild different contents under the same version.
5. **Persist Deployment ID**: record the deployment ID in pipeline logs/artifacts so status can be queried after timeouts.
6. **State-aware retry**: if a job times out after upload, query the previous deployment before creating a new deployment.
7. **Multi-module filtering**: use `ignorePublishedComponents` or per-module publication configuration when appropriate.
8. **Release manifest**: store GAV, Git commit, build number, file list, SHA-256, signing fingerprint, and publish timestamp.
9. **Post-publish verification**: confirm deployment is PUBLISHED and test-download the POM/JAR from the repository.
10. **Consumer updates**: update BOMs, dependencies, version catalogs, lockfiles, and release notes in the same release wave.

For example, pipeline preflight checks should not check versions merely by grepping logs. Check the full GAV, Portal deployment history, and repository path. If checks show the GAV is already published, stop the job and require releasing a new version.

### Do Not Rely on "Allow redeploy" for Central

Some self-hosted repository managers like Nexus have an `Allow redeploy` deployment policy. That is an internal hosted-repository setting. It does not change Maven Central's immutability policy. Do not confuse an internal Nexus allowing overwrites with permission to overwrite artifacts published to Central.

## 11. Can SNAPSHOTs Resolve the Conflict?

Maven `-SNAPSHOT` is designed for mutable pre-release versions. Central has a separate snapshot repository, and snapshots can be updated during development. However, SNAPSHOTs are not a way to fix an already published stable release:

- Production consumers usually need fixed release versions.
- SNAPSHOTs do not undergo the same validation workflow as releases.
- Snapshots on Central are cleaned up after a retention period, currently 90 days.
- Release POMs should not depend on SNAPSHOTs if a stable dependency graph is desired.

If you need to share a fix for pre-release testing, you can use SNAPSHOTs in the appropriate repository. When releasing officially, create a new release version with verified release dependencies. [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/).

## 12. Step-by-Step Incident Handling Workflow

When the pipeline reports that a version already exists, follow in order:

1. **Stop retrying publish** to avoid creating additional deployments.
2. **Collect error messages**: HTTP status, rule name, GAV, classifier, extension, URL, and job ID.
3. **Locate the deployment**: check Portal Deployments by name, timestamp, and Deployment ID.
4. **Read the state**: if PENDING/VALIDATING, wait; if VALIDATED/FAILED, inspect errors and decide on dropping; if PUBLISHING, wait; if PUBLISHED, treat the release as immutable.
5. **Check the repository**: fetch the POM/JAR by GAV from Maven Central and compare checksums.
6. **Identify the error category**: GAV already published, deployment validation failed, bundle contains duplicate modules, or Search index lag.
7. **Choose the fix**: if GAV is already published, bump version; if only validation failed and GAV is not published, fix bundle and submit a new deployment; if only old modules were included in the bundle, filter out published modules.
8. **Update consumers**: BOMs, dependencies, version catalogs, lockfiles, and release notes.
9. **Verify the new release**: PUBLISHED status, POM/JAR downloadable, valid checksums and signatures.
10. **Preserve evidence**: Deployment ID, logs, file list, SHA-256, Git commit, and version decision.

If the error persists even though the GAV has not been published and no deployment is in progress, preserve logs along with the Deployment ID and contact Central Support. Never send private signing keys, passphrases, or Portal tokens.

## 13. Common Error Matrix

| Symptom | Cause | Remedy |
| --- | --- | --- |
| 403 / Artifact updating | Version already published | Create a new version, update consumers |
| RepositoryWritePolicy | File at the same release path already exists | Check GAV/classifier; do not try enabling redeploy |
| 403 without Artifact updating | May be a permission issue or another policy | Check namespace, token, and contact Support if unclear |
| Portal reports deployment contains duplicate component | Bundle contains a previously published GAV | Remove old module from bundle or release a new version |
| CI timed out then reran and hit duplicate | Earlier upload may have completed | Query Deployment ID before retrying |
| Only sources/Javadoc rejected | Secondary file already published or bundle inconsistent | Release a new version with full JAR/POM/sources/Javadoc |
| Parent POM duplicated | Parent at same version already published | If parent changed, release a new version of parent |
| Central Search does not show version yet | Search index not yet synced | Check Maven repository directly |
| Consumers continue using old version | BOM, lockfile, or cache not updated | Update version and verify dependency tree |
| Internal Nexus serves different file from Central | Proxy cache or hosted repository shadows same GAV | Compare checksums and identify repository source |
| Retries created multiple deployments | Pipeline did not track previous upload state | Persist Deployment ID and retry state-aware |
| Release contains wrong dependencies | Published POM cannot be edited | Release a new version with accurate dependency metadata |

## 14. Scenario Exercises with Answers

**Scenario A.** A library already published `1.4.2`. A developer discovered a bug in the JAR and re-ran the pipeline with the same version. Central returned 403 and Artifact updating. What should be done?

**Answer:** Confirm that GAV `groupId:artifactId:1.4.2` is already on Central. Release a new version, such as `1.4.3` if it is a backward-compatible fix, then update consumer dependencies.

**Scenario B.** Deployment `1.4.3` is in FAILED state because the Javadoc JAR is missing. Version `1.4.3` has never been published. Do you need to bump the version to `1.4.4`?

**Answer:** Not necessarily. Fix the build to generate the Javadoc JAR, keep the same version if no GAV with that version has been published yet, and create a new deployment. You can drop the FAILED deployment after saving evidence; if contacting Support, keep the deployment.

**Scenario C.** Portal reports VALIDATED, yet Maven Central does not have the files immediately. Should you re-upload the same version?

**Answer:** No. VALIDATED means the bundle passed validation and is waiting for manual publish if using user-managed mode. Publish that deployment in the Portal or monitor status; do not create a new deployment.

**Scenario D.** A multi-module Maven build has a parent and two children. Parent and child1 are already published; child2 has a new version. How do you avoid resending old components?

**Answer:** Use `ignorePublishedComponents=true` in Central Publishing Maven Plugin or configure the build to publish only child2. Verify the parent has no changes that need releasing under a new version.

**Scenario E.** Central Search cannot find `payment-client:1.4.3`, yet the POM URL on `repo.maven.apache.org` returns 200. What does this indicate?

**Answer:** The artifact is already served from the repository; the issue may just be Search indexing latency. Do not republish the same version. Check the JAR/checksums and wait for Search to update.

**Scenario F.** A publisher uploads only the sources JAR after the binary was already published. Why does Central reject it?

**Answer:** The sources JAR is part of the release under that GAV. Once a release is published, files cannot be added or replaced for that version. Create a new version with complete binary, POM, sources, Javadoc, signatures, and checksums.

**Scenario G.** A publish job timed out after the Portal received the bundle. Retrying creates extra deployments. What should change in CI?

**Answer:** Persist the Deployment ID immediately after upload. On timeout, query status by ID before retrying. Create a new deployment only after confirming the previous attempt failed or a new bundle is needed.

## 15. Official References

- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): immutability policy and guidance on releasing new versions.
- [Sonatype — Can I change, modify, delete, remove, or update a component?](https://central.sonatype.org/faq/can-i-change-a-component/): explains why releases cannot be modified or deleted.
- [Sonatype — 403 Forbidden or does not allow updating artifact](https://central.sonatype.org/faq/403-error/): Artifact updating and RepositoryWritePolicy errors.
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, publish, drop, and deployment lifecycle.
- [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): deployment status, publish, and drop.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): ignorePublishedComponents, excludeArtifacts, autoPublish, and waitUntil.
- [Sonatype — Requirements](https://central.sonatype.org/publish/requirements/): GAV, POM metadata, sources/Javadoc, and signatures.
- [Sonatype — Publish SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): scope of use and SNAPSHOT cleanup retention.
- [Sonatype — Support](https://central.sonatype.org/pages/support/): how to contact support when 403 is not caused by duplicate publishing or an unexpected deployment.

A published release is an immutable milestone. When an error occurs, determine which state the deployment reached and whether the GAV already appears on Central. If already published, create a new version, update consumers, and retain evidence of the old release so users know how to upgrade.
