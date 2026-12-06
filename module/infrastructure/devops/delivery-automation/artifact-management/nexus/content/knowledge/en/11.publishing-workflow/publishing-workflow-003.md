# Keeping Releases Immutable and Defining Snapshot Update Rules in Sonatype Nexus Repository

## 1. Goal: Reproducible Releases, Updatable Testing Builds

In the build and release pipeline, **Sonatype Nexus Repository** receives artifacts published by CI/CD into hosted repositories, distributes them to developers or deployment environments, and can provide external dependencies through proxy and group repositories. For Maven, the two most important artifact classes have distinct lifecycles:

- **Release** is a version approved for stable use, such as `com.example:payment-api:2.4.0`. The same release coordinates must always point to **the exact same published content**; fixing bugs requires releasing a new version.
- **Snapshot** is an in-development version, such as `com.example:payment-api:2.5.0-SNAPSHOT`. These logical coordinates can be published repeatedly to reflect newer builds; Maven typically uses metadata to resolve the corresponding timestamped snapshot.

This **Publishing Workflow** lesson focuses on designing this boundary in Nexus and in the pipeline so releases cannot be silently altered while development teams can still update snapshots as needed.

After this lesson, you will be able to:

1. Distinguish immutable release coordinates from snapshot coordinates that change across builds.
2. Configure Maven hosted repositories, **Version policy**, and **Deployment policy** appropriately in Nexus.
3. Write Maven `distributionManagement` and `settings.xml` configurations to route releases/snapshots to the right repositories.
4. Define rules for who can publish, when snapshots can be updated, and how to manage Maven caches.
5. Design CI/CD checks, store checksum evidence, preserve rollback capability, and set retention policies.
6. Diagnose redeploy errors, 401/403, 400/409, stale snapshot metadata, or artifacts missing after cleanup.

> **Scope and assumptions:** Examples use Maven 2 hosted repositories on Nexus Repository 3 named `maven-releases` and `maven-snapshots`. The URL `https://nexus.example.org`, group names, and versions are illustrative only. UI option names, error codes, retention/deletion mechanics, and per-format capabilities vary by Nexus version/edition; verify against your actual system when deploying.

## 2. How Do Immutable Releases Differ from Updatable Snapshots?

| Criterion | Release | Snapshot |
| --- | --- | --- |
| Example coordinates | `com.example:payment-api:2.4.0` | `com.example:payment-api:2.5.0-SNAPSHOT` |
| Purpose | Approved release milestone, traceable and rollback-ready | Share in-development build outputs |
| Desired behavior | Same version is never republished with different bytes | Multiple publishes throughout the development lifecycle |
| Recommended repository | Maven hosted `maven-releases` | Maven hosted `maven-snapshots` |
| Version policy | **Release** | **Snapshot** |
| Typical deployment policy | **Disable redeploy** | **Allow redeploy** to update metadata/assets when needed |
| CI permissions | Authorized release jobs only | Authorized snapshot jobs, scoped by branch/project |
| Consumer | Pins specific version, verifies checksum | Can pick up new builds per update policy/metadata |
| Retention | Retained per release, rollback, and compliance policies | Clean up old trial builds by age/count, except builds under investigation |
| Production usage | Suitable after approval | Generally unsuitable as a long-term deployment target |

**Immutability** means an artifact published under the same identity does not have its bytes silently altered. This is a **process and permissions requirement**, not just a `RELEASE` label on a filename. If an administrator has rights to delete and re-upload an artifact, if the blob store is manually modified, or if clients resolve from the wrong repository, results can still diverge from expectations.

Therefore, keeping releases immutable requires **defense in depth**: repository deployment policies, CI RBAC/credentials, release approval workflows, build evidence, checksums, and backup/monitoring. Meanwhile, snapshots must be updated **under clear rules**, not by allowing everyone to overwrite arbitrarily.

## 3. Two Identifier Types: Maven Coordinates and Artifact Bytes

### 3.1. Release: Fixed Identity for an Artifact Set

A Maven release usually consists of one logical component with multiple assets:

```text
Repository: maven-releases
Component:  com.example:payment-api:2.4.0

Assets:
  com/example/payment-api/2.4.0/payment-api-2.4.0.pom
  com/example/payment-api/2.4.0/payment-api-2.4.0.jar
  com/example/payment-api/2.4.0/payment-api-2.4.0-sources.jar  (if published)
```

In a proper release, each asset has its own path and checksum. If `payment-api-2.4.0.jar` in the morning has different bytes than in the afternoon—even with unchanged Maven coordinates—reproducibility and traceability of the release are broken.

`mvn deploy` can output multiple assets (POM, JAR, sources, javadoc, signatures when configured). Do not judge "release succeeded" just because one JAR file appears: confirm all assets required by consumers and their corresponding checksums.

### 3.2. Snapshot: Logical Coordinates Pointing to New Timestamped Builds

In Maven, `2.5.0-SNAPSHOT` is an in-development **base version**. When Maven deploys snapshots using the common timestamped layout, Nexus receives assets with names containing timestamps and build numbers, as illustrated below:

```text
Repository: maven-snapshots
Logical version: 2.5.0-SNAPSHOT

Publish A:
  payment-api-2.5.0-20261130.083000-1.pom
  payment-api-2.5.0-20261130.083000-1.jar

Publish B:
  payment-api-2.5.0-20261130.101500-2.pom
  payment-api-2.5.0-20261130.101500-2.jar

Metadata:
  .../2.5.0-SNAPSHOT/maven-metadata.xml
```

The timestamps/build numbers above are **illustrative only**, not filenames generated by a specific system. Maven metadata tells clients which timestamped snapshots exist and which matches their request. The same `2.5.0-SNAPSHOT` coordinate can resolve to **different bytes at different times**.

Thus, distinguish:

- **Immutability of a specific build:** timestamped artifacts and checksums identify the output of one build run. This does not mean Nexus cannot delete or modify content if permissions/policies allow.
- **Dynamism of the snapshot alias:** `2.5.0-SNAPSHOT` can shift to a newer build via metadata. This is expected during development, and unsuitable as a long-term production traceability key.

A snapshot **should not be treated as a release just because the build passed unit tests**. Only a release version with an approval workflow, clear identity, and a no-redeploy policy fulfills that role.

### 3.3. Why Metadata Matters Too

`maven-metadata.xml` and related metadata help Maven locate which snapshot to download. In practice, deploying a snapshot can create **new timestamped assets while updating metadata at the same path**. That is why snapshot repositories usually need **Allow redeploy** for legitimate update operations, rather than mechanically applying release policies.

Never manually edit `maven-metadata.xml` or blob files in Nexus to "force" Maven to pick a new build. Let the Maven deploy plugin and Nexus manage the protocol properly, then verify repository state, checksums, and metadata via supported APIs/UI.

## 4. Repository Design and Release Flow

### 4.1. Two Maven Hosted Repositories with Two Policies

Typical design:

```mermaid
flowchart TD
    G["Git commit / tag"] --> CI["CI build + tests + policy checks"]
    CI --> D{"Version has -SNAPSHOT?"}
    D -- "Yes" --> S["maven-snapshots (hosted)"]
    D -- "No" --> A["Release approval + protected tag"]
    A --> R["maven-releases (hosted)"]
    S --> B[("Nexus blob store / metadata")]
    R --> B
    DEV["Maven client / CI read"] --> GR["maven-public (group)"]
    GR --> R
    GR --> S
    GR --> P["maven-central-proxy (proxy)"]
    P --> UP["Maven Central upstream"]
```

The `maven-public` group here is an example **containing snapshots**. In practice, to prevent production environments from accidentally pulling snapshots, organizations can configure a **dedicated release group** containing only approved release and proxy repos, while developers/dev CI use another group authorized to read snapshots.

**Hosted** receives publishes, **proxy** fetches upstream, and **group** is a unified read endpoint; never publish releases directly to a group or proxy.

### 4.2. Configuring Maven 2 Hosted in Nexus

In the Nexus Repository 3 admin UI, navigate to **Administration → Repository → Repositories** and create a **maven2 (hosted)** repository (menu names may vary by version).

For `maven-releases`:

| Field | Target value |
| --- | --- |
| Name | `maven-releases` |
| Format/type | Maven 2 hosted |
| Version policy | **Release** |
| Deployment policy | **Disable redeploy** |
| Blob store | Approved persistent blob store |
| Online | Enabled when serving publish/read |
| Publish permissions | Approved release CI/service accounts only |

For `maven-snapshots`:

| Field | Target value |
| --- | --- |
| Name | `maven-snapshots` |
| Format/type | Maven 2 hosted |
| Version policy | **Snapshot** |
| Deployment policy | **Allow redeploy** in snapshot workflows requiring updates |
| Blob store | Approved persistent blob store |
| Online | Enabled when serving publish/read |
| Publish permissions | Scoped snapshot CI/service accounts only |
| Retention | Controlled cleanup policy; do not keep snapshots indefinitely |

Common Nexus policy names are **Allow redeploy**, **Disable redeploy**, and **Read-only**. General meaning:

- **Allow redeploy:** allows writing/updating content subject to permissions and format rules. Does not mean all repository actions are permitted, as permissions and validation still apply.
- **Disable redeploy:** blocks uploads that overwrite existing content via Nexus-supported enforcement. This is a critical safeguard for releases.
- **Read-only:** restricts publishing to the repository, suitable for freezing writes. Not the default mode for active snapshot pipelines.

**Version policy is not deployment policy.** "Release" determines which version types are accepted in a Maven hosted repo, whereas "Disable redeploy" restricts republishing existing assets. Picking only one is insufficient for immutability.

### 4.3. Controlling Delete and Admin Permissions Too

"Disable redeploy" should not be assumed to prevent anyone from deleting components/assets or changing settings with high administrative privileges. Therefore, you must:

- Separate **read accounts**, **snapshot publishers**, **release publishers**, and **repository admins**.
- Avoid granting `delete`, `edit`, or broad repository configuration permissions to regular CI jobs; grant only permissions genuinely needed per format/action.
- Restrict changing deployment policies or deleting releases to an approved change process with logs and evidence.
- Never grant `nx-all` or the `admin` account as a quick fix for deploy errors.
- Include the repositories and their blob stores in backup/restore plans.

Beyond application privileges, protect the filesystem/object storage holding blobs so no one can write/delete files outside Nexus mechanisms.

## 5. Configuring Maven to Publish to the Right Repository

### 5.1. Artifact Coordinates in the POM

For a Maven project:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>payment-api</artifactId>
  <version>2.5.0-SNAPSHOT</version>
  <packaging>jar</packaging>
</project>
```

When moving to release, update the version to a new release version, e.g., `2.5.0`, following your versioning process. Never modify code and rebuild under `2.4.0` if those release coordinates have already been published.

Some organizations use the Maven Versions Plugin or release automation to set versions; the pipeline must still verify the effective version at publish time to avoid deploying with values from an unintended profile-dependent POM.

### 5.2. Declaring `distributionManagement`

In the POM (or an organization-controlled parent POM):

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Maven Deploy Plugin normally selects `snapshotRepository` when the project version ends in `-SNAPSHOT` and `repository` for releases. Having both endpoints explicitly defined in the POM helps prevent CI from accidentally uploading snapshots into the release hosted repo.

**Do not replace `distributionManagement` with a mirror:** mirrors in `settings.xml` route repositories used for **reading/resolving**, whereas `distributionManagement` declares **deployment targets**. A build can read from a Nexus group while publishing to a separate hosted repo with different credentials.

### 5.3. Credentials via `settings.xml`

Example `settings.xml` for CI using a Nexus group to read and dedicated service accounts to deploy:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_RELEASE_USER}</username>
      <password>${env.NEXUS_RELEASE_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_SNAPSHOT_USER}</username>
      <password>${env.NEXUS_SNAPSHOT_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

This example uses environment variables in Maven settings, which must be injected from a secret manager and provided only to jobs authorized for those permissions. **Do not store all three credential sets in every pipeline if a job only needs read access**; split settings/secrets by job type in production. Never commit passwords to Git, never log interpolated settings, and never use the admin account as a service account.

`<server>` IDs must match the IDs Maven uses: the mirror ID for **reading**, and `distributionManagement` IDs for **deploying**. On a 401, check ID matching before broadening roles.

### 5.4. Build and Deploy Commands

On a configured Maven project with the appropriate `settings.xml`:

```bash
mvn -B -ntp -s ci/settings.xml clean verify
mvn -B -ntp -s ci/settings.xml deploy
```

This example separates two steps for visibility; in practice `mvn deploy` runs preceding Maven lifecycle phases according to packaging and plugin bindings. If a pipeline runs `verify` in one job and `deploy` in a separate job, ensure it publishes the exact **tested output**, rather than rebuilding from uncontrolled source/state.

Do not use `-DskipTests` to "force a publish" just because tests fail. Releases must pass test/security gates per policy; snapshots also need verification appropriate for their target environment.

## 6. CI/CD Workflow for Immutable Releases

### 6.1. Workflow Model

A reliable release typically includes:

1. **Select source:** check out exact commit on a protected branch/tag; avoid indeterminate workspaces.
2. **Validate version:** release version has no `-SNAPSHOT` suffix, conforms to organizational version policy, and has not been published at the target.
3. **Build and test:** run tests and appropriate scans/analyses; pin dependencies/plugins and build environment sufficiently for traceability.
4. **Release approval:** verify changelog, approver authorization, and required release gates.
5. **Publish once:** CI uses release credentials only on an approved job, deploying to hosted `maven-releases`.
6. **Verify:** confirm expected POM/JAR/attached assets; compute or compare checksums; download the artifact through a real consumer endpoint.
7. **Record provenance:** save version, Git commit SHA, pipeline run, timestamp, repository URL, checksum/signature, or SBOM where applicable.
8. **Protect and monitor:** ensure the release is not overwritten; alert on unauthorized config changes or deletions.

```mermaid
flowchart TD
    G["Protected Git tag / commit"] --> V["Verify version and release gates"]
    V --> T["Build, tests, policy checks"]
    T --> D{"Gates pass?"}
    D -- No --> F["Stop, do not publish"]
    D -- Yes --> C["CI fetches minimal release credentials"]
    C --> P["mvn deploy -> maven-releases hosted"]
    P --> E{"Repository accepts?"}
    E -- No --> X["Investigate duplicate version, policy, permissions"]
    E -- Yes --> K["Verify assets and checksum"]
    K --> R["Record build provenance / allow deployment"]
```

### 6.2. Checking Version Before Deploy

Example Bash snippet using Maven Help Plugin to extract the version:

```bash
set -eu

VERSION="$(mvn -q -DforceStdout help:evaluate -Dexpression=project.version)"
case "$VERSION" in
  ""|*"SNAPSHOT"*)
    echo "Release job requires a stable version, not SNAPSHOT"
    exit 1
    ;;
esac

printf 'Preparing release version: %s\n' "$VERSION"
```

This is an **early check layer**, not a replacement for Nexus immutability policies. In real pipelines, ensure the right Maven project/module is targeted and version output is parsed reliably without log/plugin warnings mixed in. Also verify that the release tag matches the version, the commit is approved, and the version has not already been released.

You can pre-check whether an asset/version already exists via Nexus-supported API/HTTP, but **pre-checks do not prevent race conditions** if two jobs publish simultaneously. **Disable redeploy at the repository** is the final backstop; a duplicate-version job must fail safely.

### 6.3. If a Defect Is Found After Release

Never "hotfix" the bytes of `2.4.0`. Instead:

1. Triage the bug, identifying affected releases and consumer scope.
2. Release a new version, e.g., `2.4.1`, from a fixed commit passing through checks again.
3. Update consumers or deployment manifests to use the new version (or revert to a prior release version if rollback is needed).
4. Mark the defective version as deprecated/not recommended and block promotion if policy requires; **do not delete artifacts needed for audit/forensics**.
5. If the organization must remove a dangerous release, follow an approved administrative process, log it, and assess cache/rollback impact.

This preserves the meaning of a Maven coordinate: someone downloading `2.4.0` yesterday and today will not receive two different artifacts with the same name.

## 7. Snapshot Update Rules in CI/CD

### 7.1. What Makes a Good Snapshot Rule?

Snapshots serve development teams, yet still require governance:

| Policy | Implementation example |
| --- | --- |
| Allowed publish source | Trusted internal branches only, or designated integration branch |
| Publish target | `maven-snapshots`, never `maven-releases` |
| Permissions | Snapshot service account, with no release/admin rights |
| Version coordinates | `2.5.0-SNAPSHOT` or branch-qualified snapshot when avoiding collisions |
| Frequency | On merge to integration branch, or scheduled milestones; avoid ad-hoc local pushes |
| Conditions | Minimum build/tests pass; do not publish unverified artifacts |
| Traceability | Log commit SHA, CI run, timestamped artifact, checksum |
| Consumers | Only teams/environments accepting dynamic updates |
| Retention | Clean up old builds by age/count, leaving a window for debugging and dependency tests |
| Incident handling | Pin timestamped version or build ID during investigation; never use snapshot alias as a production baseline |

There is no single right number of snapshot retention days for every system. For example, **14–30 days** is an assumption for lab discussion, **not a Sonatype default recommendation**; organizations must calculate based on CI run volume, storage capacity, investigation windows, branch lifetime, and rebuildability.

### 7.2. Snapshot Does Not Mean Everyone Can Overwrite

A snapshot hosted repo has **Allow redeploy** to support metadata and development lifecycles, yet **publishers and sources must still be restricted**. If every branch deploys `2.5.0-SNAPSHOT` into the same repository, builds can interleave, metadata can point to unexpected runs, or consumers cannot tell which build was tested.

Ways to reduce collisions:

- Publish shared snapshots from **a single integration branch** after merge/testing.
- For branches needing shared artifacts, use distinct version qualifiers, e.g., `2.5.0-feature-payments-SNAPSHOT`, ensuring valid Maven version syntax and compliance with organizational naming rules.
- Do not grant snapshot publish secrets to untrusted pull requests or external forks; separate build/test jobs from publish jobs.
- Block concurrent publishers for the same coordinates when needed; or use per-repository/component queues/locks in the pipeline.
- Record timestamped version, SHA-256, and build ID when downstream consumers need reproducibility.

Do not use snapshot versions for long-lived inter-team artifact contracts unless consumers have a strategy to pin or verify the exact tested build.

### 7.3. Snapshot Job Example

Assuming the POM has version `2.5.0-SNAPSHOT`, CI provides an appropriate snapshot account, and `distributionManagement.snapshotRepository` URL is correct:

```bash
set -eu

VERSION="$(mvn -q -DforceStdout help:evaluate -Dexpression=project.version)"
case "$VERSION" in
  *-SNAPSHOT) echo "Publishing snapshot: $VERSION" ;;
  *) echo "Snapshot job accepts -SNAPSHOT versions only"; exit 1 ;;
esac

mvn -B -ntp -s ci/settings-snapshot.xml clean deploy
```

The system must verify the read Maven version, branch type, source trustworthiness, and actual build conditions. The commands illustrate routing and lifecycle only; secrets must not be printed in logs, and the job must only hold permissions scoped to `maven-snapshots`.

### 7.4. Do Timestamped Snapshots Replace Releases?

No. Timestamped snapshots help trace **a single publish**, but the repository can clean up old builds, and they depend on metadata and different retention policies than releases. An environment needing recovery months later should reference an **immutable release** or an artifact preserved/protected under policy, not the latest snapshot alias.

## 8. When Do Consumers See New Snapshots? Maven Cache and `updatePolicy`

### 8.1. Maven Uses Metadata and Does Not Necessarily Re-Download on Every Build

When a consumer declares:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>payment-api</artifactId>
  <version>2.5.0-SNAPSHOT</version>
</dependency>
```

Maven uses the local repository `~/.m2/repository` and configured repository metadata to decide whether to re-check snapshots. In some cases, even though CI published a new snapshot, consumers still use the old one due to **`updatePolicy`** or local caching.

A partial repository configuration with a snapshot update policy might look like:

```xml
<repositories>
  <repository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
    <releases><enabled>false</enabled></releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>interval:15</updatePolicy>
    </snapshots>
  </repository>
</repositories>
```

This configuration is an example **if the Maven client actually uses that repository directly**. If the organization uses mirrors/groups in `settings.xml`, verify the effective repository and policy applied rather than looking solely at the POM.

Maven commonly accepts `always`, `daily`, `interval:X` (minutes), and `never` for `updatePolicy`. The right choice depends on how fast new snapshots are needed, CI load, and source stability. Do not set `always` on every job if continuous re-checking is unnecessary.

### 8.2. Role of `mvn -U`

The command:

```bash
mvn -B -ntp -U -s ci/settings.xml verify
```

forces Maven to check for updated snapshots and retry prior metadata/download failures per Maven rules. However, **`-U` does not guarantee the latest artifact** if requests traverse a Nexus group/proxy with other cache policies, repository metadata is out of sync, permissions are denied, or the snapshot publish never succeeded.

Distinguish two cache layers:

1. **Maven local cache:** on the developer machine/CI runner, holding metadata and downloaded artifacts; Maven controls it with update policies and flags like `-U`.
2. **Nexus proxy cache:** can cache external upstream content based on TTL/negative caches; `-U` on the client **does not clear** negative caches on Nexus.

For snapshots published directly by the organization into a **hosted repository**, do not assume stale results are caused by a proxy cache. Check `maven-metadata`, group members, client settings, and policies first.

### 8.3. Diagnostic Procedure When Consumers Do Not Receive New Snapshots

1. Verify CI publish **succeeded**, used the `-SNAPSHOT` version, and targeted the right hosted repo.
2. Inspect assets and `maven-metadata.xml` via Nexus-supported UI/API; verify the new timestamped build actually exists.
3. Check the URL the Maven client uses: which group, which hosted repo, and whether snapshot policy is enabled.
4. Verify `settings.xml`, mirror IDs, profiles, and `help:effective-settings`/`help:effective-pom` if needed.
5. Check the local Maven cache; test with an **isolated local repo** instead of wiping caches shared by other jobs.
6. Use `-U` when appropriate and correlate requests/logs; if traversing a proxy, inspect metadata TTL and cache servers.
7. Compare the received artifact's **checksum** against the expected build ID/timestamped artifact.

Never edit metadata directly in the blob store or bulk-clear production proxy caches just to check one snapshot.

## 9. Verifying a Release or Snapshot After Publish

### 9.1. Verify Version and Expected Assets

A Maven component may contain POM, JAR, sources, javadoc, or signatures. After publish:

- Open the target hosted repository; verify coordinates `groupId:artifactId:version`.
- Check that required POM/JAR files exist; do not infer from seeing one component that all assets are complete.
- Retrieve `downloadUrl` and checksum via the Nexus UI/API supported by your version.
- Test downloading with a **read-only** service account—the same credential type consumers use.
- Record Git SHA, CI run, and digest/hash in the release system.

When inspecting via the Nexus Repository 3 REST API, common component/asset listing endpoints are:

```http
GET /service/rest/v1/components?repository=maven-releases
GET /service/rest/v1/assets?repository=maven-releases
```

For snapshots, substitute the corresponding repository name. Responses may paginate with `continuationToken`; actual JSON field names and representations depend on format/version. Do not equate REST API component IDs/asset IDs with internal blob IDs.

### 9.2. Re-Downloading the Published Release

Example release POM URL:

```bash
curl --fail --show-error --location \
  --output payment-api-2.4.0.pom \
  'https://nexus.example.org/repository/maven-releases/com/example/payment-api/2.4.0/payment-api-2.4.0.pom'
```

If the endpoint requires authentication, supply credentials securely (e.g., `curl --user USERNAME` with password prompt), never putting passwords in URLs or logs. Download the POM/JAR to verify content and check checksums per procedure.

Note that **a single HTTP 200 does not prove `Disable redeploy` is active**. Immutability policy must be verified via configuration and an authorized test in a sandbox—not by intentionally attempting to overwrite a production release.

### 9.3. Safely Testing Redeploy Blocking

In a **dedicated Maven release hosted sandbox** with policies matching production and non-sensitive test assets:

1. Publish a non-existent demo version and verify success.
2. Keep the same version, alter the test build content, and attempt to republish using the sandbox service account.
3. Confirm Nexus **rejects** the overwrite per deployment policy; exact HTTP code/error details depend on plugin/version and server.
4. Verify the downloaded artifact still has the checksum from the first publish.
5. Clean up test data per sandbox procedures; never alter production policies.

Never use real releases or endpoints owned by other teams for destructive testing.

## 10. Retention, Cleanup, and Rollback Capability

### 10.1. Why Do Snapshots Usually Need Cleanup?

Each snapshot publish can create new timestamped assets and update metadata. Continuous CI across many branches grows component/asset counts and blob store usage. Keeping every snapshot indefinitely can rapidly inflate storage costs, backup sizes, and maintenance times.

Retention design should answer:

- How many recent builds do active branches need kept for investigation?
- Is a snapshot build currently referenced by test environments, QA, or trial customers?
- How long are end-to-end tests and the team's rollback window?
- Are there legal/audit requirements or open incidents requiring a specific build to be kept?
- Does the blob store have spare capacity and appropriate maintenance/compaction tasks?

Nexus supports cleanup policies/tasks depending on version and format. Check **content selection criteria**, task schedules, and impact on real assets/versions; never assume a cleanup rule keeps exactly "the last 3 builds" unless your Nexus version explicitly provides that criterion.

### 10.2. Release Does Not Mean Never Deletable

An immutable release means **not overwriting the same identity**, not necessarily keeping every release forever regardless of law or budget. Decisions to delete old releases belong to organizational retention, audit, rollback, security, and compliance policies—never ad-hoc impulses to free disk space.

If a release must be kept for rollback, legal, or investigation purposes, backup/retention settings must protect those exact assets and metadata. If a risky release must be removed, follow an approved administrative process and preserve evidence.

### 10.3. Blob Store Usage Does Not Drop Immediately

Deleting components/assets through Nexus may perform a logical delete; reclaiming physical bytes depends on the backend, maintenance tasks, and compaction. Never access storage directories/buckets directly to delete blobs by Maven filename; doing so breaks consistency between metadata and content.

Backups must also be **consistent between metadata/database and blob store**. Restoring only one side can leave artifacts listed in the UI but un-downloadable, or orphaned blobs without metadata references. Test restores in an isolated environment, verifying checksums and Maven resolve/deploy flows.

## 11. Rollback and Proving the Exact Deployed Version

### 11.1. Rolling Back Releases by Changing Version References

An application running release `payment-api:2.4.1` hits a defect. If release `2.4.0` is still present and approved, rollback can switch the dependency/deployment manifest back to `2.4.0`.

For a typical Maven artifact, e.g.:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>payment-api</artifactId>
  <version>2.4.0</version>
</dependency>
```

This is completely different from **re-uploading 2.4.0's bytes under coordinates 2.4.1**. Unchanged version names serve as reliable historical evidence when every release is immutable.

For rolling back a running system, you must also identify the matching container image, configuration, database migrations, and non-Maven dependencies. Maven artifact immutability is a vital prerequisite, **not by itself a guarantee that an entire deployment can roll back cleanly**.

### 11.2. What Should Be Stored in the Release Record?

| Field | Purpose |
| --- | --- |
| Maven coordinates | Identity of the released package |
| Hosted repository URL | Where the release is stored and distributed |
| Asset paths | List of POM/JAR/sources/signatures to verify |
| SHA-256/checksum | Compare artifact bytes across build, publish, and download |
| Git commit SHA, Git tag | Source code that produced the release |
| Pipeline ID / build run | Who, when, and which gates built/published |
| Toolchain and dependency info | Aids reproducibility analysis |
| Approval/release timestamp | Supports audit processes |
| Retention/backup location | Ensures the artifact remains retrievable |

Never alter the checksum stored in the release record just to "match" newly uploaded bytes. If a checksum changes unexpectedly, halt promotion/deployment and investigate.

## 12. Snapshots in Groups and Source Collision Risks

A Maven group may contain `maven-releases`, `maven-snapshots`, and `maven-central-proxy`. When consumers download packages, member order and policies can affect which asset is returned if **the same Maven coordinate** appears in multiple places.

Safeguards:

- Keep internal `groupId` namespaces under organizational control to prevent external collisions (dependency confusion).
- Never publish releases from two independent pipelines using the same version.
- Never publish `-SNAPSHOT` builds into a release repository due to a misconfigured version policy.
- Use a release-only group for consumers requiring stability, and snapshot-enabled groups only for appropriate environments.
- Validate version and checksum in consumers/CI rather than relying on undocumented group member ordering.
- When an external proxy exists, distinguish proxy metadata caching from internal hosted snapshot metadata.

If a group accidentally contains two releases with identical coordinates but different content, that is an **artifact provenance and integrity incident**, not merely a cache miss.

## 13. Comparing Maven with npm and Docker Registry

Immutable release principles matter across other formats Nexus manages, though **version representation and enforcement features differ from Maven**.

| Format | Identity consumers typically see | Key points to watch |
| --- | --- | --- |
| **Maven** | `groupId:artifactId:version` | `-SNAPSHOT` and timestamped metadata; hosted version/deployment policies |
| **npm** | `@scope/name@version` or dist-tag | Package version and dist-tag are distinct; dist-tags can be reassigned across releases |
| **Docker/OCI** | Image `repo/name:tag` or `repo/name@sha256:digest` | **Tags can be repointed** depending on registry/policy; digest identifies manifest content |
| **Raw or other formats** | Custom file paths/versions | Immutability must be designed via conventions, RBAC, and backend capabilities |

For instance, Docker image tag `service:prod` is not strictly equivalent to Maven release version `2.4.0`: tags can change targets in many registries, whereas the manifest digest provides a content reference. With npm, do not assume every Maven `Disable redeploy` policy applies with identical semantics to npm tarballs or dist-tags. Verify Nexus version/format behavior, permissions, APIs, and publish workflows for each ecosystem.

A general strategy is that **approved releases must have clear identifiers and checksums/digests**, while dynamic labels like snapshots, npm dist-tags, or Docker channels/tags require update policies and auditing.

## 14. Diagnosing Publish and Update Failures

| Symptom | Possible cause | Priority checks |
| --- | --- | --- |
| Release redeploy rejected | `Disable redeploy` active; coordinates/assets exist | Check prior version, checksum, duplicate CI job; **never enable Allow redeploy** to bypass |
| Release version with `-SNAPSHOT` rejected | Hosted Release version policy | Check POM/effective version; route to snapshot hosted |
| Snapshot deploy fails updating metadata | Snapshot repo set to `Disable redeploy`, read-only, or wrong permissions | Check deployment policy and authorized roles |
| Publish returns 401 | Missing/wrong credentials or `server id` mismatches `distributionManagement` | Maven settings, secret injection, realm, endpoint |
| Publish returns 403 | Account lacks privilege or policy blocks action | Effective roles, add/edit/deploy policy, branch gate |
| Publish returns 400/409 or conflict error | Invalid version, metadata, redeploy/policy, or malformed request | Read Nexus/Maven logs for true cause; HTTP codes vary by version/path |
| CI reports success but consumer misses new snapshot | Metadata/cache, Maven `updatePolicy`, group member, wrong endpoint | Check timestamped assets, `maven-metadata`, `-U`, and isolated local repo |
| Two branches share `x.y.z-SNAPSHOT` | Coordinates overwritten by multiple jobs; consumers unsure which build | Isolate naming/branches, limit publishers, record build provenance |
| Release downloaded yesterday has different checksum today | Unintended artifact modification or reading wrong source/URL | Pause deploy, inspect logs, permissions, group sources, and backups |
| Old snapshot disappeared | Cleanup/retention removed asset or permissions/path changed | Check cleanup policy, task/logs, retention needs, and backups |
| Deleted many snapshots but disk hasn't shrunk | Blob store reclamation incomplete | Check compaction/maintenance; never delete blobs directly |
| Maven verify passes, deploy to group fails | Group is a read endpoint; wrong deploy target | Point `distributionManagement` to hosted |
| CI release published before passing test gate | Split-job pipeline did not verify artifact provenance | Block publish, bind commit/build ID, release only tested artifacts |

Suggested investigation order: **POM version → Maven effective settings/`distributionManagement` → CI job and permissions → Nexus hosted/version/deployment policy → assets/metadata → blob store and consumer cache**. Avoid changing policies or deleting data before classifying the error.

## 15. Practice Scenarios with Answers

**Scenario A.** Job A published `com.example:payment-api:2.4.0`. Job B runs from a different commit using the same version and Nexus returns a redeploy error.

**Answer:** This is expected behavior if `maven-releases` has `Disable redeploy`. Do not enable Allow redeploy just to "get it through." Determine why two commits shared a version, pick a new release version, and protect jobs/tags.

**Scenario B.** Repository `maven-snapshots` has Version policy Snapshot but Deployment policy Disable redeploy. The second snapshot fails when updating metadata.

**Answer:** Version policy only permits the version type; deployment policy is blocking part of the update write flow. Review snapshot requirements and consider `Allow redeploy` for snapshot hosted, combined with RBAC and CI controls.

**Scenario C.** CI publishes `2.5.0-SNAPSHOT` twice successfully, yet consumers still receive the old build.

**Answer:** Check timestamped assets, `maven-metadata` on hosted, group membership, Maven local cache/`updatePolicy`, and mirrors. Test `-U`/isolated local repo as appropriate; do not bulk-wipe server caches right away.

**Scenario D.** Two feature branches both publish `2.5.0-SNAPSHOT`. QA cannot tell which build was tested.

**Answer:** Designate one publisher for shared snapshots or use valid branch qualifiers; record CI run, commit SHA, and timestamped artifact/checksum at QA test time.

**Scenario E.** A production deployment referenced `2.5.0-SNAPSHOT` for months. After cleanup, the version needed for rollback is gone.

**Answer:** Dynamic snapshot aliases and short retention are unsuitable as long-term production baselines. Use approved, immutable releases retained per policy, or protect specific artifacts per special requirements.

**Scenario F.** A team proposes treating Docker tag `stable` and npm dist-tag `latest` like an immutable Maven release `2.4.0`.

**Answer:** Dynamic labels have distinct semantics and can change targets. Distinguish **labels/channels** from fixed artifact versions/digests, apply format-appropriate policies, and retain source evidence.

**Scenario G.** A release has a critical security bug; the team wants to upload a patched JAR under the same Maven version so all consumers pick up the patch automatically.

**Answer:** Never overwrite a release. Create a new release version, issue a vulnerability notice, stop usage of the old version, and roll out the new version. If the old version must be withdrawn, follow security and audit procedures.

## 16. Implementation and Acceptance Checklist

- [ ] Nexus has two Maven hosted repositories with matching **Release/Snapshot Version policies**.
- [ ] `maven-releases` uses **Disable redeploy**; `maven-snapshots` has a policy permitting approved snapshot updates.
- [ ] Release and snapshot CI use separate credentials; no admin accounts or overly broad roles.
- [ ] `distributionManagement` points to the right hosted repos; read mirrors are not confused with publish targets.
- [ ] Release jobs enforce version gates, protected tags/commits, test/security approvals, and duplicate publish protection.
- [ ] Snapshot jobs restrict sources/branches, manage collisions, and record build IDs and checksums.
- [ ] Team understands how timestamped snapshots and `maven-metadata` affect Maven `-SNAPSHOT` resolution.
- [ ] Maven `updatePolicy` and `-U` rules are properly understood and not mistaken for Nexus cache invalidation.
- [ ] Post-publish releases are verified for complete POM/JAR/assets; checksums are recorded alongside provenance.
- [ ] Snapshot cleanup/retention has an owner and does not delete builds needed for ongoing investigations.
- [ ] Release retention, backup, and rollback have consistent metadata/blob store restore test plans.
- [ ] Any blocked-redeploy tests are performed in a sandbox without affecting production releases.
- [ ] Procedures exist for handling 401/403, version policy errors, redeploy conflicts, stale snapshots, and blob stores.

## 17. Summary

**Immutable releases** mean a published Maven version cannot have its bytes silently changed: Nexus hosted uses **Version policy Release** with **Disable redeploy**, CI enforces release gates and least privilege, and every release records its checksum and build source for reproducibility, auditing, and rollback.

**Updatable snapshots** mean `-SNAPSHOT` coordinates can resolve to newer timestamped builds via metadata, so snapshot hosted repos typically use **Version policy Snapshot** and **Allow redeploy**, paired with limits on publishers, branches, frequency, and retention. Maven consumers are also affected by local caches and update policies; verify the actual timestamped build rather than relying solely on the snapshot alias.

By cleanly separating these two lifecycles, an organization can operate Nexus as a reliable artifact source for Maven and extend traceability, immutability, access control, and dynamic-label rules to npm, Docker registries, and other CI/CD pipelines.
