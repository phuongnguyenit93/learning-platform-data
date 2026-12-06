# Diagnosing Maven Metadata or Checksum Mismatches

When Maven cannot find a new version, resolves the wrong SNAPSHOT build, or aborts a build with a checksum mismatch error, the cause may lie in metadata, the artifact itself, accompanying checksums, or caches along the path. In Sonatype Nexus Repository, you must distinguish data stored in a hosted repository, data fetched from upstream via a proxy, metadata merged at a group, and Maven's local cache.

This lesson guides you through identifying the exact mismatched file, comparing content and checksums across each endpoint, refreshing the right cache, and choosing the appropriate repair task. Examples use the Maven Repository Format of Nexus Repository 3.

After this lesson, learners can:

- Explain the roles of G-level, A-level, and V-level metadata in Maven.
- Distinguish metadata checksums from artifact checksums and recognize missing-checksum cases.
- Compare files returned by the Maven client, Nexus group, proxy, and upstream.
- Handle stale metadata in proxy caches, local repositories, and Maven hosted repositories.
- Choose an appropriate recovery approach without masking integrity errors or mutating already-published release artifacts.

## 1. Metadata and Checksums in Maven

### 1.1. What Is Maven Metadata?

Maven uses XML files named **maven-metadata.xml** to support version discovery and artifact resolution. Maven fetches and processes these files automatically; users rarely declare them as direct dependencies. Metadata can exist at multiple GAV coordinate levels:

| Metadata Level | Typical Location | Role |
|---|---|---|
| G-level | Directory corresponding to groupId | Maps plugin prefixes to artifactIds, primarily used for Maven plugins. |
| A-level | artifactId directory | Lists available versions of an artifact, along with latest, release, and lastUpdated details. |
| V-level | Base SNAPSHOT version directory | Maps a SNAPSHOT to specific timestamped and build-numbered files. |

For example, for coordinates **com.acme:payment-api:2.4.0**, A-level metadata typically resides at:

~~~text
com/acme/payment-api/maven-metadata.xml
~~~

For version **2.5-SNAPSHOT**, V-level metadata typically resides at:

~~~text
com/acme/payment-api/2.5-SNAPSHOT/maven-metadata.xml
~~~

Maven uses V-level metadata to locate timestamped filenames, such as **payment-api-2.5-20261130.103015-4.jar**. If metadata points to a build number or timestamp that no longer exists, Maven can report a missing artifact even while other files remain in the SNAPSHOT directory.

G-level metadata lives at the groupId path and is mainly involved in resolving Maven plugins by prefix. When encountering an error about a missing plugin prefix, inspect G-level metadata rather than only checking the artifact-level version list.

### 1.2. What Are Checksums Used For?

A checksum is a hash computed from the bytes of a file. Maven Resolver can fetch checksums from sidecar files alongside content in a repository, for example:

~~~text
maven-metadata.xml
maven-metadata.xml.sha1
maven-metadata.xml.md5

payment-api-2.4.0.jar
payment-api-2.4.0.jar.sha1
payment-api-2.4.0.jar.md5
~~~

Maven recomputes the checksum from the downloaded file and compares it against the supplied value. If the two values differ, the content and checksum do not describe the same byte sequence. If the checksum file does not exist, Maven may warn or fail depending on its checksum policy.

Distinguish three situations:

- **Checksum mismatch:** both the file and checksum exist, yet the recomputed hash does not match.
- **Checksum missing:** the file exists, but the expected sidecar or checksum is absent.
- **Metadata mismatch:** the XML may be valid and its checksum may match, yet the version list or timestamps inside the metadata do not match actual artifacts.

Checksums help detect transfer corruption or inconsistent data. A checksum downloaded from the same repository as the artifact does not by itself prove the publisher is trustworthy: anyone able to alter the artifact could also alter the checksum. When origin authenticity is required, combine digital signatures, provenance, or an appropriate trusted checksum mechanism.

## 2. Identify Symptoms Before Fixing

Do not start by wiping all caches. First, determine which file Maven is complaining about and at which step.

| Symptom | Common Indicators | Initial Suspects |
|---|---|---|
| New version not visible | Maven lists only older versions or reports version not found | Stale A-level metadata, negative cache, or unrefreshed local metadata. |
| SNAPSHOT resolves wrong build | Maven looks for a non-existent timestamped JAR/POM or uses an old build number | Stale V-level metadata or incomplete SNAPSHOT deployment. |
| Metadata checksum error | Log mentions maven-metadata.xml.sha1, .md5, or metadata checksum | Sidecar out of sync with XML, proxy cache serving two different versions, or partially updated metadata. |
| JAR/POM checksum error | Log mentions a specific artifact and expected/actual checksums | Binary disagrees with sidecar, corrupted local cache, proxy serving stale content, or upstream replaced content. |
| Metadata XML unparseable | XML parse error, missing tags, or non-XML payload returned | Interrupted upload, HTML page from reverse proxy/upstream, or corrupted metadata. |
| Build fails on one machine, passes on another | Same GAV yields different outcomes | Different local repositories, mirrors, endpoints, or cache timing. |

Record full coordinates (**groupId**, **artifactId**, **version**, plus classifier and extension if present), repository URL, filename, checksum algorithm, error timestamp, and relevant log lines. For SNAPSHOTs, record both the base version and the timestamp/build number Maven attempted to download.

## 3. Understand the Data Path Through Nexus

A request may traverse several layers before reaching Maven:

~~~mermaid
flowchart LR
    M["Maven client"] --> L["Local repository .m2"]
    L --> G["Nexus group"]
    G --> H["Hosted repository"]
    G --> P["Nexus proxy"]
    P --> U["Upstream Maven repository"]
~~~

- **Hosted repository** stores artifacts published by the organization. Maven deploy clients update metadata alongside artifacts here.
- **Proxy repository** caches metadata and artifacts fetched from upstream. Cached content ages and refreshes according to Maximum Metadata Age and Maximum Component Age.
- **Group repository** provides a single endpoint aggregating content from members. Member order affects resolution outcomes and effective metadata.
- **Local repository** on the build machine stores downloaded artifacts and metadata. Changes in Nexus do not automatically clear this local copy.

Therefore, a request through a group returning stale metadata is not enough to blame upstream. Inspect the group endpoint, each relevant proxy/hosted member, and upstream in turn. If calling the proxy directly returns fresh data while the group still returns stale data, focus on group caching and configuration. If both proxy and group are stale while upstream has the new version, check proxy metadata cache and negative cache.

## 4. Workflow for Inspecting Metadata and Checksums

### Step 1: Capture the Exact Failing URL and File

From Maven logs, obtain the full URL of **maven-metadata.xml**, JAR, or POM. Do not reconstruct the URL from memory; cross-check mirrors in settings.xml, repositories in POM/profiles, and the actual URL Maven accessed.

Example A-level metadata URL:

~~~text
https://nexus.example.com/repository/maven-public/com/acme/payment-api/maven-metadata.xml
~~~

If the build uses a group, keep the group endpoint for the initial check. Then inspect individual proxy or hosted member URLs to pinpoint which layer introduces the discrepancy.

### Step 2: Download Metadata and Checksum from the Same Endpoint

Use curl to download the XML and sidecar from the exact same repository URL:

~~~bash
REPO_URL="https://nexus.example.com/repository/maven-public"
REL_PATH="com/acme/payment-api/maven-metadata.xml"

curl -fsS "$REPO_URL/$REL_PATH" -o /tmp/maven-metadata.xml
curl -fsS "$REPO_URL/$REL_PATH.sha1" -o /tmp/maven-metadata.xml.sha1

cat /tmp/maven-metadata.xml
cat /tmp/maven-metadata.xml.sha1
sha1sum /tmp/maven-metadata.xml
~~~

Compare the hash in the sidecar against the hash computed by **sha1sum**. If sha1sum is unavailable, use **shasum -a 1** on macOS/Linux or **Get-FileHash -Algorithm SHA1** in PowerShell.

If the sidecar request returns 404, record it as missing checksum rather than calling it a mismatch. If the XML request returns HTML, a login page, or a reverse proxy error page, fix the endpoint/authentication issue before analyzing metadata.

Repeat the check against the direct proxy URL, group URL, and upstream URL if accessible. Compare both XML bytes and sidecars. Never fetch XML from a group and compare it against a checksum fetched from a separate proxy, as the two endpoints may serve different metadata versions.

### Step 3: Verify the Artifact Checksum

For a specific JAR, download both the binary and sidecar from the same endpoint:

~~~bash
ARTIFACT_PATH="com/acme/payment-api/2.4.0/payment-api-2.4.0.jar"

curl -fsS "$REPO_URL/$ARTIFACT_PATH" -o /tmp/payment-api-2.4.0.jar
curl -fsS "$REPO_URL/$ARTIFACT_PATH.sha1" -o /tmp/payment-api-2.4.0.jar.sha1

cat /tmp/payment-api-2.4.0.jar.sha1
sha1sum /tmp/payment-api-2.4.0.jar
~~~

If the hash computed from the JAR does not match the sidecar, check the same coordinates on hosted/proxy/upstream. If the checksum matches upstream yet differs on the proxy, suspect proxy cache or inconsistent returned data. If both checksum and binary differ across endpoints, identify the authoritative publishing source before repairing.

For large files, download and compare checksums without opening contents. Retain URLs, download timestamps, and hashes for verification. Do not put tokens or passwords into commands, logs, or shared docs.

### Step 4: Inspect XML Contents

If the XML checksum matches yet Maven still does not see the version, inspect the XML content. For A-level metadata, focus on:

- Whether groupId and artifactId match the coordinates.
- Whether the version list includes the expected version.
- Whether latest, release, and lastUpdated reflect the expected state.

For SNAPSHOT V-level metadata, check:

- snapshot timestamp and buildNumber.
- snapshotVersions entries with matching extensions/classifiers.
- Whether timestamped filenames referenced in metadata actually exist in the repository.

If the XML fails to parse, is truncated, or contains HTML/JSON, trace which source produced that payload. Do not manually edit metadata without knowing the publish workflow and cache state.

### Step 5: Cross-Check Group and Members

Open Settings → Repositories in Nexus and confirm the group contains the expected Maven hosted/proxy members. Check member order, especially when the same GAV appears in multiple repositories. Query each member directly to determine which metadata source provides the differing version or checksum.

Place the appropriate internal hosted repository at the priority dictated by your group design. If multiple proxies cover the same coordinates while pointing to different upstreams, clarify the authoritative source and adjust group members or repository policies to prevent inconsistent resolution.

## 5. Handling Stale Metadata in Proxy and Local Caches

### 5.1. Refreshing Metadata on a Nexus Proxy

In proxy repository configuration, two key fields are:

- **Maximum Metadata Age:** how long Nexus uses cached metadata before querying upstream for updates.
- **Maximum Component Age:** how long Nexus uses cached components before checking upstream for content changes.

Nexus also has **Not Found Cache** (negative cache). If an artifact did not exist at request time, the proxy may cache the 404 result for a period. When a new version is published, negative cache can cause clients to keep receiving 404 even though upstream already has the artifact.

To refresh metadata:

1. Open Settings → Repositories and select the relevant Maven proxy.
2. Confirm Remote Storage URL points to the right upstream.
3. Check Maximum Metadata Age and Not Found Cache status.
4. Select **Invalidate Cache** on the appropriate proxy or group.
5. Re-request metadata so Nexus fetches fresh data per cache policy.
6. Compare XML and checksums after the cache refreshes.

Invalidate Cache expires cache age so metadata is re-requested on next access and clears cached not-found results. When run on a group, it affects member repositories and clears group cache data such as Maven metadata.

**Invalidate Cache does not re-download cached binaries and does not delete components from local storage.** If the corruption is in a cached JAR binary, invalidating metadata alone will not repair the binary.

### 5.2. Refreshing Maven's Local Repository

Maven stores downloaded artifacts and metadata in its local repository, typically `.m2/repository` under the user's home directory. If only one build machine fails, compare endpoints and caches against another machine before modifying Nexus.

You can force Maven to recheck missing releases and updated SNAPSHOTs with:

~~~bash
mvn -U -X verify
~~~

Depending on updatePolicy, Maven may check on schedules like **always**, **daily**, **interval:X**, or **never**. The **-U** flag forces Maven to check for missing releases and updated SNAPSHOTs on remote repositories; it does not clear Nexus-side caches and does not guarantee a proxy bypasses Maximum Metadata Age.

If a specific local directory is suspected of corruption, save relevant logs and delete only that coordinate/version directory in the local repository so Maven re-downloads it. For example:

~~~bash
rm -rf ~/.m2/repository/com/acme/payment-api/2.4.0
~~~

Do not delete the entire `.m2/repository` as a first step; doing so wipes caches for all dependencies and forces every build to re-download them. Also never use deleting local caches to mask a checksum mismatch that still reproduces when downloading directly from Nexus.

## 6. Repairing Corrupted Metadata in a Maven Hosted Repository

Metadata in a hosted repository is normally generated or updated by the deploying client. If A-level metadata or checksum sidecars become corrupted, first verify which components were published, whether any upload was interrupted, or whether an out-of-policy release overwrite occurred.

Nexus Repository includes the task **Repair - Rebuild Maven repository metadata (maven-metadata.xml)**. This task:

- Regenerates maven-metadata.xml in a Maven hosted repository.
- Checks `.md5`/`.sha1` checksums during repair.
- Accepts filter parameters to scope which components are processed.
- Should only be run manually when repository metadata is corrupted.

This is a Repair task, not routine maintenance. Sonatype recommends running Repair tasks only as directed by Sonatype support personnel. Before running it, capture the error state, determine blast radius, verify backups, and schedule execution in an appropriate maintenance window.

Reference workflow:

1. Confirm the repository is Maven hosted, not a proxy.
2. Cross-check actual artifacts against the coordinates and metadata currently served.
3. Review deploy logs and checksum sidecars to identify affected components.
4. Take a backup per operational procedure and obtain approval before running the Repair task.
5. Go to System → Tasks, choose Repair - Rebuild Maven repository metadata, and configure the component scope to process.
6. Monitor task status and logs; once complete, re-download metadata and sidecars to verify hashes, XML, and version lists.

Do not confuse this task with **Rebuild repository search index**. Search index powers search/browse; it does not rebuild maven-metadata.xml. Also do not use hosted metadata tasks to fix proxy caches. For proxies, start with upstream checks, cache age, and Invalidate Cache.

If a published release's binary itself is wrong, rebuilding metadata will not fix the JAR's bytes. Never overwrite an already-published release to force checksums to match. Identify the canonical release source, respect deployment policy, and prefer publishing a new version. Only delete a component and redeploy when organizational artifact governance permits, consumer impact is assessed, and a rollback plan exists.

## 7. Specific Checks for SNAPSHOTs

A SNAPSHOT may be published multiple times under the same base version, e.g., **2.5-SNAPSHOT**. V-level Maven metadata maps that base version to timestamped files. Consequently, metadata can change while the base version remains identical.

When encountering a SNAPSHOT mismatch:

1. Verify the deploy pipeline completed uploading POM, JAR, classifiers, and checksums.
2. Read V-level maven-metadata.xml and note timestamp/buildNumber.
3. Verify every filename referenced by metadata actually exists in the repository.
4. Compare hosted/proxy/group and upstream directly.
5. Check Maven updatePolicy and Nexus proxy Maximum Metadata Age.
6. Refresh caches selectively, then run Maven with -U to re-verify the SNAPSHOT.

A pipeline interrupted mid-publish can leave an incomplete set of files. Inspect deploy logs and upload state rather than merely deleting metadata. Avoid having multiple concurrent pipelines deploy the exact same SNAPSHOT if they could overwrite or update metadata in non-deterministic order.

For releases, enforce immutability: once published, a release coordinate's contents should not change. If a bug fix is required, create a new version. SNAPSHOT is an updatable development stream; configure caching and deploy workflows appropriately for that lifecycle.

## 8. Causes and Actions Summary Table

| Symptom | Possible Cause | Appropriate Action |
|---|---|---|
| Group returns old version, direct proxy returns new version | Group cache or aggregated metadata not refreshed | Check group membership, member order, and run Invalidate Cache on the group. |
| Proxy returns old version, upstream already has new version | Maximum Metadata Age or negative cache still active | Check cache age, Not Found Cache, and Invalidate Cache on the proxy. |
| XML matches, yet .sha1 mismatches | Stale sidecar, out-of-sync upload, or cache serving two different versions | Re-download XML and sidecar from the same endpoint; compare proxy, hosted, and upstream. |
| JAR mismatches .sha1 across all endpoints | Artifact or checksum at the publishing source is wrong | Verify canonical source; inspect publish pipeline; release a new version if a release is bad. |
| Only one build machine reports checksum mismatch | Local repository may hold a partial download or stale metadata | Compare endpoints and hashes from Nexus, then delete only that local coordinate folder after saving logs. |
| SNAPSHOT points to non-existent timestamped file | Stale V-level metadata or incomplete deploy | Check publish logs, file list, proxy cache, and updatePolicy. |
| Maven reports checksum missing | Upstream/hosted lacks expected sidecar or endpoint blocks sidecar requests | Check sidecar HTTP status and checksum policy; fix at publishing source. |
| Metadata repair finishes yet JAR still mismatches | Discrepancy is in the binary, not maven-metadata.xml | Verify JAR checksum and artifact source; do not repeatedly rerun metadata rebuild. |

## 9. Adjusting Maven Checksum Policy

Maven lets you define checksum handling in repository policies:

- **fail:** aborts resolution if checksums are missing or mismatch.
- **warn:** continues while logging a warning.
- **ignore:** skips checksum verification.

Example repository configuration in a Maven profile:

~~~xml
<repositories>
  <repository>
    <id>nexus-maven-public</id>
    <url>https://nexus.example.com/repository/maven-public/</url>
    <releases>
      <enabled>true</enabled>
      <checksumPolicy>fail</checksumPolicy>
      <updatePolicy>daily</updatePolicy>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <checksumPolicy>fail</checksumPolicy>
      <updatePolicy>always</updatePolicy>
    </snapshots>
  </repository>
</repositories>
~~~

In CI/CD, **fail** stops the pipeline when checksums are invalid so operations can investigate before flawed artifacts advance further in the release pipeline. **warn** can help assess impact during policy rollouts; **ignore** discards integrity checks and should never be used as a workaround for mismatches.

Checksum policy is a Maven client decision on downloaded data. It does not repair metadata in Nexus, regenerate checksum sidecars, or alter proxy caching.

## 10. Preventing Recurring Errors

- Keep releases immutable; never redeploy the same release coordinates with different bytes.
- Make a single pipeline responsible for publishing complete POM, artifact, metadata, and checksums; verify deploy results before announcing release success.
- Separate internal hosted repositories from upstream proxies; verify group membership and member order so the same coordinates do not have ambiguous competing sources.
- Set Maximum Metadata Age and Maximum Component Age according to actual update frequency; avoid setting values too low if upstream enforces request limits.
- Configure updatePolicy appropriately for releases and SNAPSHOTs; use -U in verification steps when checking for fresh versions.
- Monitor Maven logs, Nexus logs, and deploy pipeline logs; record URLs, coordinates, hashes, and timestamps during incidents.
- Maintain backup and tested restore procedures for hosted repositories; only run Repair tasks after confirming the data type and corruption scope.
- When origin authenticity is required, add digital signatures or provenance. Standalone checksum sidecars do not prove publisher identity.

## 11. Troubleshooting Checklist

- [ ] Identified the exact failing file: maven-metadata.xml, checksum sidecar, POM, or binary.
- [ ] Recorded GAV, classifier/extension, repository URL, and full Maven logs.
- [ ] Distinguished checksum mismatch, checksum missing, and malformed/wrong XML metadata content.
- [ ] Downloaded the file and sidecar from the same endpoint, computed hash locally, and compared.
- [ ] Compared group, individual hosted/proxy members, and upstream.
- [ ] Checked Maven local repository, updatePolicy, and `-U` option.
- [ ] Checked Maximum Metadata Age, Maximum Component Age, and proxy negative cache.
- [ ] Used Invalidate Cache only when refreshing metadata/cache; remembered it does not re-download cached binaries.
- [ ] Used Repair - Rebuild Maven repository metadata only for corrupted metadata in Maven hosted repositories under proper operational guidance.
- [ ] Re-verified metadata, checksums, and artifact via live requests before reopening pipelines.

## References

- [Apache Maven: Maven Metadata](https://maven.apache.org/repositories/metadata.html) — G-level, A-level, V-level metadata and how Maven uses maven-metadata.xml.
- [Apache Maven: Repository Layout](https://maven.apache.org/repository/layout.html) — artifact paths, metadata, and checksum sidecars per Maven layout.
- [Apache Maven Resolver: Checksums](https://maven.apache.org/resolver/about-checksums.html) — artifact and metadata checksum verification mechanics and trust limitations.
- [Apache Maven: Settings Reference](https://maven.apache.org/settings.html) — checksumPolicy and updatePolicy for releases/snapshots.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — proxy Maximum Metadata Age, Maximum Component Age, and Not Found Cache.
- [Sonatype: Repository Actions](https://help.sonatype.com/en/repository-actions.html) — Invalidate Cache and impact scope on group members.
- [Sonatype: Tasks](https://help.sonatype.com/en/tasks.html) — Repair - Rebuild Maven repository metadata and related maintenance tasks.
