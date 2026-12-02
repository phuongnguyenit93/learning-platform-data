# Reconciling SNAPSHOT Retention Policies and Their Impact on Reproducibility

A build may succeed today yet fail or produce a different binary when re-run a few weeks later. An often-overlooked cause is a dependency with the `-SNAPSHOT` suffix: these coordinates represent a changing version, not an immutable set of bytes. A repository may replace a snapshot with a newer deploy, delete old timestamped builds under retention policies, or update metadata to point to a new artifact.

To evaluate reproducibility, three independent policies must be distinguished:

1. **Repository retention**: how long a repository keeps snapshots and metadata, deleting by age, usage, or build count.
2. **Build tool cache**: how long Maven/Gradle keeps local resolution results before querying the repository again.
3. **Release immutability**: whether published release artifacts retain identical contents so subsequent builds fetch the exact same binary.

This lesson compares Central Publisher Portal with hosted Nexus Repository, explains Maven timestamp metadata, examines the impact of Maven/Gradle caching, and shows how to design retention workflows for investigation, reproducibility, and safe releasing.

## 1. SNAPSHOT and Release Carry Different Guarantees

Maven uses the `-SNAPSHOT` suffix for in-development versions. For example, `2.3.0-SNAPSHOT` is a base version name that a team can continue deploying multiple times. When ready to publish a stable build, the team releases `2.3.0` (or the next release version) and does not overwrite published contents.

| Attribute | SNAPSHOT | Release |
| --- | --- | --- |
| Purpose | Early integration, testing unstable changes | Distribute approved versions |
| Content at coordinates | Can change across deploys | Immutable after publishing to Central |
| Version name | Typically ends with `-SNAPSHOT` | Fixed version, no snapshot suffix |
| Repository | Separately enabled snapshot repository | Release repository |
| Metadata | Uses metadata to map base version to specific timestamp/build | Fixed version path |
| Retention | Per repository cleanup policy | Must be retained long-term per release store commitments |
| Use as official release dependency | Should not; Central rejects releases depending on unreleased snapshots | Allowed if dependency is also a release already on Central |

Sonatype describes SNAPSHOTs on Central as pre-release builds for testing that are permitted to be overwritten. Releases on Central cannot be modified or deleted after publishing; if a bug is found, the publisher must release a new version. Therefore, do not use SNAPSHOT as another naming scheme for stable releases. [Central's SNAPSHOT policy](https://central.sonatype.org/publish/publish-portal-snapshots/) and [release immutability policy](https://central.sonatype.org/publish/requirements/immutability/).

## 2. SNAPSHOT Retention Policy on Central Publisher Portal

Central Publisher Portal has a dedicated SNAPSHOT area. Before publishing, publishers must enable SNAPSHOTs for the namespace on the namespace management page. This is a separate permission; a namespace verified for publishing releases does not automatically mean SNAPSHOTs are enabled.

Portal snapshot endpoint:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

Key points per current Sonatype documentation:

- SNAPSHOTs are cleaned up after a period of time, currently **90 days**.
- This is a service-managed cleanup window; publishers cannot configure custom per-component retention on the Portal.
- SNAPSHOTs are not final releases and do not receive immutability guarantees like releases on Maven Central.
- The SNAPSHOT publishing flow does not run component validation like the release flow.
- If you need to test a validated deployment before releasing, use the Portal's staging deployment flow instead of treating the SNAPSHOT repository as a verified release.

The 90-day mark is the current policy in Sonatype documentation, not a long-term archival guarantee. When incident investigation plans, legacy branch maintenance, or build reproduction span longer than 90 days, you cannot rely on SNAPSHOTs on the Portal as the sole archive. [Sonatype — Publishing -SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/).

### Publishing SNAPSHOTs with Maven and Gradle

Central Publishing Maven Plugin supports SNAPSHOTs directly from version `0.7.0` and above. If using Maven Deploy Plugin or Gradle Maven Publish Plugin, you can configure the snapshot repository at the Portal's dedicated endpoint.

Maven configuration example:

```xml
<distributionManagement>
  <snapshotRepository>
    <id>central-snapshots</id>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

This snippet only declares the SNAPSHOT destination. Releases to Central Portal are handled by Central Publishing Maven Plugin and its corresponding publishing config; do not put the Portal upload API as a Maven repository URL in `distributionManagement`. Credentials are declared by repository ID in `settings.xml` or CI's secret store.

Maven consumer example enabling SNAPSHOTs only on the dedicated repository:

```xml
<repositories>
  <repository>
    <id>central-portal-snapshots</id>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>always</updatePolicy>
    </snapshots>
  </repository>
</repositories>
```

`updatePolicy=always` fits integration environments needing new snapshots on every resolution. For regular builds, consider less chatty policies such as `daily` or `interval:X`; checking more frequently does not make artifacts immutable.

Gradle consumers can restrict the snapshot repository to the exact module:

```kotlin
repositories {
    maven {
        name = "Central Portal Snapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")

        content {
            includeModule("com.example", "payment-client")
        }
    }

    mavenCentral()
}
```

The content filter avoids querying the snapshot repository for every dependency. Keep release dependencies on Maven Central and open the snapshot repository only for modules under test.

## 3. SNAPSHOT Retention in Hosted Nexus Repository

When an organization self-hosts Maven repositories with Nexus Repository, retention policies are configured by administrators. No single universal duration applies to every Nexus server. The decision depends on storage capacity, deploy frequency, bug reproduction windows, number of maintained branches, and organizational audit obligations.

Nexus supports hosted, proxy, and group repositories. For retaining snapshots published by development teams, check the policy of the **Maven hosted repository**. Proxy repositories cache upstream contents; cache age and usage mean something different from authoritative data uploaded by the team. [Nexus — Repository Types](https://help.sonatype.com/en/repository-types.html).

### Current Cleanup Policies

In Nexus Repository, administrators create a Cleanup Policy, attach it to a repository, and schedule cleanup. For Maven, you can select the pre-release release type to target versions containing `-SNAPSHOT`. Common criteria:

| Criterion | How It Is Calculated | Impact |
| --- | --- | --- |
| Component Age | Component age | On hosted repositories, counted from upload or update; on proxy repositories, counted from first download |
| Component Usage | Time since last download | Can clean up unused components; if never downloaded, publish/update date is used as baseline |
| Release Type | Version type | Maven versions containing `-SNAPSHOT` are classified as pre-release |
| Retain Select Versions | Keep a number of latest versions | For Maven, current documentation applies this to Releases; do not assume it acts as a snapshot counter equivalent to legacy tasks |

Policies can be attached to both hosted and proxy repositories. Preview the list of flagged components to avoid accidentally deleting artifacts depended on by maintenance branches or pipelines. Sonatype documentation notes previews are only point-in-time snapshots; actual results may shift with new uploads/downloads. [Nexus — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).

### Soft Delete and Reclaiming Storage

A Cleanup Policy does not necessarily delete blobs immediately when the task runs:

1. The cleanup task marks components for soft-delete.
2. Components disappear from the repository UI, yet data may still occupy disk space.
3. The Compact Blob Store task actually purges soft-deleted blobs to reclaim storage space.

This matters when planning recovery. Soft-delete may create a recovery window, yet should not be treated as a backup or artifact retention guarantee. With self-hosted Nexus, maintain repository/blob store and metadata backups per dedicated operational procedures. [Nexus — Cleanup Tasks and Compact Blob Store](https://help.sonatype.com/en/cleanup-policies.html).

### Legacy Delete SNAPSHOT Tasks

Some older Nexus versions or workflows have **Maven — Delete SNAPSHOT** tasks. This task cleans up timestamped builds inside a `-SNAPSHOT` version directory based on parameters:

- **Minimum snapshot count**: minimum number of snapshot builds retained per base version.
- **Snapshot retention (days)**: cleans up builds older than the specified days while preserving the minimum count.
- **Remove if released**: cleans up snapshots once a release with the same `groupId`, `artifactId`, and base version exists; this rule takes precedence over minimum count.
- **Grace period after release**: days to wait after a release exists before cleaning up matching snapshots.

For example, once `com.example:payment-client:2.3.0` is released, the task can clean up timestamped builds belonging to `2.3.0-SNAPSHOT` per the remove-if-released setting. The **Delete Unused SNAPSHOT** task based on days since last requested has been replaced by Cleanup Policies. Check your running Nexus version before following legacy task documentation. [Nexus — Maven SNAPSHOT Tasks](https://help.sonatype.com/en/maven-snapshot-tasks.html).

### Quick Comparison: Central Portal vs. Hosted Nexus

| Aspect | Central Portal SNAPSHOT | Nexus Maven Hosted |
| --- | --- | --- |
| Who sets retention? | Managed by Sonatype; currently cleaned up after 90 days | Configured by organization administrators |
| Cleanup criteria | Published service window | Age, usage, version type; legacy tasks also have minimum snapshot count and grace period |
| Latest build count | Publishers cannot set how many builds to retain | Configurable via legacy Delete SNAPSHOT task; current Cleanup Policies have feature limits by edition/database |
| How data is reclaimed | Service-managed | Cleanup soft-delete, then Compact Blob Store to reclaim space |
| Suitability | Short-term snapshot sharing for testing | Storing internal snapshots aligned with branch lifecycles and organizational policies |

Do not assume hosted Nexus keeps snapshots indefinitely just because it is an internal repository. Without cleanup policies, backups, and clear ownership, data can still be lost due to admin actions or storage incidents.

## 4. How Does Maven Store and Resolve SNAPSHOTs?

A dependency declaring `2.3.0-SNAPSHOT` is not necessarily stored in the repository under the exact filename `payment-client-2.3.0-SNAPSHOT.jar`. When deployed with unique versions (Maven's default), the repository generates a timestamped build and build number.

Example:

```text
Base version:       2.3.0-SNAPSHOT
Timestamp:          20250129.130020
Build number:       7
Resolved version:   2.3.0-20250129.130020-7
```

The binary file may be named:

```text
payment-client-2.3.0-20250129.130020-7.jar
```

Inside base version directory `2.3.0-SNAPSHOT`, `maven-metadata.xml` contains the mapping from the base version to a specific timestamp/build. Metadata includes `versioning/snapshot/timestamp`, `versioning/snapshot/buildNumber`, and `versioning/snapshotVersions`; each classifier/extension pair has its own mapping. This version-level metadata exists only in snapshot repositories. Maven uses it to locate the binary matching the base version coordinates declared by consumers. [Apache Maven — Repository Metadata](https://maven.apache.org/repositories/metadata.html).

Condensed example:

```xml
<metadata>
  <groupId>com.example</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.3.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20250129.130020</timestamp>
      <buildNumber>7</buildNumber>
    </snapshot>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>2.3.0-20250129.130020-7</value>
        <updated>20250129130020</updated>
      </snapshotVersion>
      <snapshotVersion>
        <classifier>sources</classifier>
        <extension>jar</extension>
        <value>2.3.0-20250129.130020-7</value>
        <updated>20250129130020</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
```

This is an illustrative structure example. On the next snapshot deploy, metadata is updated to point to the latest build for each classifier/extension. Users declaring `2.3.0-SNAPSHOT` typically receive the latest build according to metadata and client update policies.

### Why Do Both Old Metadata and Old Binaries Matter?

If cleanup deletes a timestamped file yet metadata still points to it, consumers may encounter 404 errors. If metadata updates to point to a newer build, consumers resolving the base version receive the new binary instead of the binary from the older build. If both metadata and old history are purged, identifying the exact snapshot used in an old build becomes much harder.

Therefore, recording only `2.3.0-SNAPSHOT` in CI logs is insufficient for exact reproduction. You must record the timestamped version or digest of the actual resolved binary.

## 5. Retention Differs from Maven Caching

Maven has a repository metadata update policy, typically declared via `updatePolicy`. Common values:

| Value | Behavior |
| --- | --- |
| `always` | Check for updates on every resolution |
| `daily` | Check once per day; this is the default |
| `interval:X` | Check every X minutes |
| `never` | Do not re-check when artifact/metadata exists locally |

Example snapshot repository configuration:

```xml
<repository>
  <id>team-snapshots</id>
  <url>https://repo.example.com/repository/maven-snapshots</url>
  <releases>
    <enabled>false</enabled>
  </releases>
  <snapshots>
    <enabled>true</enabled>
    <updatePolicy>interval:15</updatePolicy>
    <checksumPolicy>fail</checksumPolicy>
  </snapshots>
</repository>
```

`updatePolicy` controls how often Maven checks remote metadata/updates. It **does not** dictate how long the repository retains snapshots. For example, `never` does not stop a Nexus administrator from deleting snapshots on the server; it only makes Maven re-check less often when a local cache exists.

You can force Maven to check for new snapshots using:

```bash
mvn -U clean verify
```

`-U` asks Maven to check for updated snapshots. If the repository already deleted the timestamped build and stale metadata or caches lack sufficient data, refreshing cannot restore a deleted file.

Maven's default local repository typically lives at `~/.m2/repository`. This is a local cache and may allow one machine to keep building after remote cleanup, yet a new CI runner or new developer lacks that cache. Do not treat Maven's local repository as the team's long-term archive.

## 6. Retention Differs from Gradle Caching

Gradle automatically recognizes versions with the `-SNAPSHOT` suffix as changing dependencies. For changing modules, Gradle caches resolution results for **24 hours** by default. After that window, Gradle may query the repository to see if the snapshot changed.

You can configure the TTL for changing dependencies:

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(2, "hours")
}
```

Or mark a dependency version lacking the SNAPSHOT suffix yet having changing contents as changing:

```kotlin
dependencies {
    implementation("com.example:payment-client:2.3.0-SNAPSHOT")

    implementation("com.example:internal-client:2.3.0") {
        isChanging = true
    }
}
```

Gradle supports:

- `--refresh-dependencies`: forces re-resolving metadata/dependencies and checking for changes; does not necessarily re-download every file if checksums show artifacts are unchanged.
- `--offline`: uses only cached dependencies; if the cache lacks a needed artifact, the build fails.
- Cache cleanup: Gradle periodically cleans up cached artifacts unused for more than 30 days. This is local cache cleanup, not a remote repository retention policy.

The numbers 24 hours and 30 days describe two different mechanisms: TTL for changing dependencies and cleanup of unused caches. They do not alter snapshot retention periods on Central or Nexus. [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html).

## 7. Impact of Retention on Reproducibility

Suppose an application pipeline built successfully with `com.example:payment-client:2.3.0-SNAPSHOT` on August 1. Build logs only recorded the base version. Afterward the team deployed multiple times, repository cleanup deleted old timestamped builds, and on December 1 a clean runner re-ran the old commit.

There are three possibilities:

1. **Repository still keeps the old snapshot and metadata remains accessible**: the build can resolve the exact timestamped build if configured to use that exact timestamp/digest.
2. **Base version metadata now points to a new snapshot**: the old build resolves the same base version yet receives a different binary. Build output is no longer equivalent to the earlier run.
3. **Old timestamped snapshot was cleaned up**: a build needing the exact old binary cannot resolve it. Developer machine caches may mask this failure; a clean runner exposes it.

Retention shorter than the maintenance branch lifecycle reduces reproducibility. Longer retention improves incident investigation and reproduction, yet increases repository storage growth. Policies must balance storage costs against how long teams may need to rebuild a release candidate.

### Impact Matrix

| Change / Policy | Impact on Current Build | Impact on Historical Clean Rebuild |
| --- | --- | --- |
| Redeploy same base SNAPSHOT | May resolve new binary after cache expires | Hard to recover old binary if only base version was recorded |
| Delete old timestamped snapshot | Machines with cache may still build | Clean runner cannot fetch the deleted binary |
| Delete version-level metadata | Clients struggle to resolve timestamped snapshot via base version | Requires exact timestamp/digest coordinates and separate artifact archive |
| Gradle cache TTL expires | Gradle re-checks remote | Result may change if snapshot changed |
| Gradle/Maven offline cache still has files | Build can run offline | Reproducible only on machines with that exact cache; not guaranteed elsewhere |
| Switch dependency to immutable release | More stable builds | Can re-resolve exact version and contents from release repository |

A dependency lockfile helps control selected versions, yet locking `2.3.0-SNAPSHOT` does not turn mutable contents into an immutable artifact. For exact reproduction, you must store traces of the resolved binary, not merely the base version name.

## 8. How Should Retention Policies Be Designed?

Do not apply the same duration to every repository. Separate at least three groups:

| Repository | Contents | Retention Goal |
| --- | --- | --- |
| Developer snapshots | Frequent deploys from working branches | Keep short, serving active integration near development time |
| Release-candidate / integration snapshots | Builds used for cross-team or long-running testing | Keep long enough to finish test cycles, triage, and approval |
| Release repository | Approved versions | Store long-term per artifact preservation and backup policies |

A practical policy must answer:

- How long are old branches still supported?
- What is the maximum time between bug discovery and when the team needs to rebuild?
- Is a minimum number of latest snapshots kept?
- When a release with the same base version is published, are matching snapshots cleaned up?
- Are there exceptions for snapshots tied to release candidates or incidents?
- Do repository and blob store backups retain data longer than retention cleanup?
- Who is authorized to change cleanup policies and who reviews previews before applying them?

With Nexus, apply `Release Type = Pre-releases/Snapshots` and appropriate `Component Age`/`Usage`. If using legacy Delete SNAPSHOT tasks, evaluate minimum snapshot count, retention days, remove-if-released, and grace period. Do not adopt a sample number without comparing it against build cadence, branch lifecycles, and organizational audit requirements.

In particular, Component Usage may purge snapshots that have not been downloaded for a long time. A snapshot from an older branch may rarely be downloaded yet still be needed for incident investigation months later. For such artifacts, consider separate archiving or retention exceptions instead of relying solely on recent download counts.

## 9. Process for Preserving Evidence for Build Reproduction

If a snapshot plays a role in an auditable or releasable build, record the exact resolved binary:

1. **Record full coordinates**: `groupId`, `artifactId`, base version, timestamped version, classifier, and extension.
2. **Record source repository**: repository URL, repository ID, mirror/proxy if any.
3. **Save digest**: SHA-256 of the JAR/POM and related artifacts.
4. **Save actual binary**: archive the artifact, POM, and needed snapshot metadata in an artifact store with suitable retention.
5. **Record source provenance**: Git commit, tag, build number, pipeline run ID, and build timestamp.
6. **Lock build environment**: Maven Wrapper/Gradle Wrapper, JDK/toolchain, plugin versions, dependency locks, and build configuration.
7. **Save SBOM and build evidence**: list of resolved dependencies, checksums, and test results.
8. **Run periodic clean rebuild tests**: use a clean runner/cache to confirm repositories and archives still hold sufficient data.

Do not store credentials, tokens, or private signing keys inside evidence bundles. Signed artifacts can store signatures and public keys/fingerprints for verification; signing secrets must be protected separately.

### Example Evidence Manifest

A simple manifest file can be stored alongside the build record:

```yaml
build:
  commit: "a1b2c3d4"
  pipelineRun: "release-candidate-1842"
  tool: "Gradle 9.9"
  jdk: "Temurin 21"

dependency:
  groupId: "com.example"
  artifactId: "payment-client"
  baseVersion: "2.3.0-SNAPSHOT"
  resolvedVersion: "2.3.0-20250129.130020-7"
  classifier: ""
  extension: "jar"
  repository: "https://repo.example.com/repository/maven-snapshots"
  sha256: "replace-with-actual-digest"
```

Values above are samples; record actual data returned by the build tool/repository. Recording only `2.3.0-SNAPSHOT` does not pinpoint the exact binary used.

## 10. Transitioning from SNAPSHOT to an Immutable Release

A sound release workflow does not promote a mutable dependency directly while continuing to reference `-SNAPSHOT` in the release POM. Instead:

1. Select a tested snapshot and record its timestamp/digest.
2. Create a release candidate from a frozen commit.
3. Inspect the entire dependency graph so no `-SNAPSHOT` dependencies remain.
4. Build with a release version and immutable release dependencies.
5. Generate checksums, signatures, POM, and SBOM for the final artifact set.
6. Publish to Central via the validation/publish workflow.
7. Post-publish, verify artifacts from the repository and save release evidence.
8. Maintain the release repository/backups under long-term policy; old snapshots can be cleaned up once investigation needs end.

Maven Central requires releases to depend only on release files already available in repositories. Do not publish a release POM whose dependency graph still contains SNAPSHOTs; consumer builds will change along with upstream snapshots or fail once snapshots are purged. [Apache Maven — Guide to Uploading Artifacts to Central](https://maven.apache.org/repository/guide-central-repository-upload.html).

## 11. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Developer machine builds, clean runner fails | Old machine has snapshot in local cache; repository already cleaned up | Fetch artifact from evidence archive or switch dependency to a release |
| Same commit produces different build outputs | Base SNAPSHOT now points to a newer binary after metadata changed | Record timestamped version/digest and use immutable releases when reproducibility is needed |
| Maven does not pick up new snapshot | `updatePolicy` still valid or local metadata not expired | Use `-U`/appropriate policy and inspect repository metadata |
| Gradle still uses old snapshot | Changing dependency still within default cache TTL | Use `--refresh-dependencies` or configure TTL as needed |
| Offline build fails | Machine cache lacks a cleaned-up snapshot | Place artifact into a retained repository or archive build evidence |
| Nexus mistakenly purges maintenance branch snapshots | Cleanup policy relied solely on age/downloads | Preview policies, segment repositories, and create retention exceptions for branches to keep |
| Cleanup soft-deleted yet storage did not shrink | Blobs not yet compacted | Schedule Compact Blob Store per operational procedures |
| Snapshot vanishes after a release exists | Remove if released policy enabled | Check release with same GAV/base version and save evidence before cleanup |
| Release POM rejected or non-reproducible | Dependency graph still contains SNAPSHOT | Replace with release dependency and rebuild before publishing |
| Lockfile still points to `-SNAPSHOT` yet binary changed | Version lock does not pin bytes of changing artifacts | Record timestamped version and digest; do not rely solely on a lockfile |
| Assumed Central SNAPSHOTs are stored permanently | Confused snapshot repository with release repository | Remember current 90-day cleanup window and archive critical artifacts separately |

## 12. Scenario Exercises with Answers

**Scenario A.** A team publishes `2.3.0-SNAPSHOT` to Central Portal and plans to rebuild a release candidate four months later. Can they rely on the same coordinates to get the exact old binary?

**Answer:** They should not. Central currently cleans up SNAPSHOTs after 90 days and the base version may already point to a newer build. Archive the binary, POM, timestamped version, and digest in a storage system with suitable retention.

**Scenario B.** A hosted Nexus repository has a cleanup policy deleting pre-releases after 30 days. A maintenance branch sits idle for 45 days and then needs rebuilding. What could happen?

**Answer:** The branch's snapshot may have been soft-deleted even though builds succeeded earlier. A clean runner will fail to resolve the old binary; developer machine caches may hide the issue. Adjust retention to match branch lifecycles or archive required artifacts.

**Scenario C.** A Maven dependency declares `1.4.0-SNAPSHOT`; `maven-metadata.xml` updates with a new timestamp. Why can the same POM fetch a different JAR at two different times?

**Answer:** The base version is mapped by metadata to the latest timestamp/build number. When the publisher deploys a new snapshot, metadata changes and clients checking for updates can fetch the new binary.

**Scenario D.** Gradle cached a SNAPSHOT for 24 hours so the build has not picked up the new binary yet. Does that mean repository cleanup failed to run?

**Answer:** You cannot conclude that. The 24-hour TTL is Gradle's changing dependency cache policy; it is independent of cleanup on the repository. Use `--refresh-dependencies` to force re-resolution, then inspect remote metadata and artifacts.

**Scenario E.** A build needs reproduction after six months. The team saved a Gradle lockfile, yet the dependency is still `2.3.0-SNAPSHOT`. Is that sufficient evidence?

**Answer:** Not yet. A lockfile records the chosen version, yet snapshot versions remain mutable. You must save the actual binary, timestamped version, checksum, repository URL, commit, and toolchain.

**Scenario F.** Nexus soft-deleted snapshots yet blob store space has not decreased. Why?

**Answer:** Soft delete only marks components to hide them from the repository. You must run Compact Blob Store to purge blobs and reclaim space per Nexus documentation.

## 13. Official References

- [Sonatype — Publish Portal Snapshots](https://central.sonatype.org/publish/publish-portal-snapshots/): enabling namespace SNAPSHOTs, endpoints, publish/consume usage, and current cleanup window.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): releases on Central cannot be modified or deleted.
- [Sonatype — Nexus Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): cleanup by age, usage, release type, soft delete, and compact blob store.
- [Sonatype — Maven SNAPSHOT Tasks](https://help.sonatype.com/en/maven-snapshot-tasks.html): minimum snapshot count, retention days, remove-if-released, and grace period.
- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group and remote caching behavior.
- [Apache Maven — Repository Metadata](https://maven.apache.org/repositories/metadata.html): version-level metadata and timestamped SNAPSHOT mappings.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): snapshot enablement, `updatePolicy`, and `checksumPolicy`.
- [Apache Maven — Guide to Uploading Artifacts to Central](https://maven.apache.org/repository/guide-central-repository-upload.html): Central's release and dependency requirements.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): changing dependencies, 24-hour TTL, offline, and refresh.
- [Gradle — Declaring Versions and Ranges](https://docs.gradle.org/current/userguide/dependency_versions.html): SNAPSHOT and changing module semantics.

A good retention policy does more than control repository storage. It determines whether a team can recover the exact binary used in a historical build. Use SNAPSHOTs for short-term integration, keep releases immutable for distribution, and archive timestamped artifacts along with digests when reproducibility is needed beyond repository cleanup windows.
