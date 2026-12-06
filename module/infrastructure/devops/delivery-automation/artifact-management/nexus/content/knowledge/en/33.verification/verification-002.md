# Verifying Immutable Releases and Policy-Compliant Snapshots

In a build and release chain, the same artifact coordinates must carry a consistent meaning across every build agent and deployment environment. A release that has been tested and promoted to production must continue returning the exact approved content. Conversely, a SNAPSHOT version typically represents an in-development state that can change across builds.

Sonatype Nexus Repository supports separating these two streams through Maven **Version Policy** and **Deployment Policy** on hosted repositories. Configuring both policies, access permissions, and CI/CD workflows properly prevents overwriting releases, manages SNAPSHOT updates in a controlled manner, and ensures production environments only receive verified artifacts.

This lesson focuses on Maven repositories in Nexus Repository 3. The Version Policy concepts and release/SNAPSHOT distinction covered here are not generic settings for npm or Docker; those formats have their own versioning rules and recording mechanisms.

After this lesson, learners can:

- Explain why releases must be immutable while SNAPSHOTs are allowed to change.
- Distinguish Version Policy from Deployment Policy in Nexus.
- Configure hosted repositories for releases and snapshots according to their intended use.
- Verify artifacts and dependencies before releasing.
- Design CI/CD workflows to test, verify, and promote releases.
- Control write, delete, and cleanup permissions to protect production artifacts.

## 1. How do Release and SNAPSHOT differ?

### 1.1. Release is a stable version

A Maven release has a version that does not end with the `-SNAPSHOT` suffix, for example:

~~~text
com.acme:payment-api:2.4.0
com.acme:payment-api:2.4.1
com.acme:payment-api:3.0.0
~~~

Once released, the same GAV coordinates (groupId, artifactId, version) must always represent the exact same content. If `com.acme:payment-api:2.4.0` has been tested and deployed, subsequent downloads must retrieve the exact approved JAR, POM, and associated metadata.

If a build team downloads `2.4.0` today but receives a different JAR tomorrow for the same coordinates, build reproducibility is lost. Systems may produce different outputs even though the POM did not change. Incident investigation also becomes harder because the version no longer points to a single unique set of contents.

Therefore, releases require an immutability rule: once coordinates are published, do not alter the bytes of the artifact or POM under the same version. If a fix is needed, release a new version, such as `2.4.1`.

### 1.2. SNAPSHOT is a development version

A SNAPSHOT typically carries the `-SNAPSHOT` suffix, for example:

~~~text
com.acme:payment-api:2.5.0-SNAPSHOT
~~~

It represents an active development state. Multiple builds can publish the same base version as source code changes. Maven and the repository manager use metadata to map the base version to an actual deployed build containing a timestamp and build number, for example:

~~~text
payment-api-2.5.0-20261130.103015-4.jar
payment-api-2.5.0-20261130.151822-5.jar
~~~

Maven clients still declare the dependency as `2.5.0-SNAPSHOT`; metadata resolves the latest matching SNAPSHOT build. Consequently, SNAPSHOTs do not carry the stability guarantee of releases. Two builds run at different times may receive different contents even though the version string in the POM is identical.

SNAPSHOTs fit continuous integration, testing across development branches, or sharing unreleased builds. Avoid using SNAPSHOTs as direct production dependencies when the organization requires reproducibility and exact traceability.

### 1.3. Comparison

| Criterion | Release | SNAPSHOT |
|---|---|---|
| Version example | `2.4.0` | `2.5.0-SNAPSHOT` |
| Purpose | Stable release | Continuous development and testing |
| Content for same coordinates | Must remain unchanged | Can update across deployments |
| Maven metadata | Lists release versions | Tracks timestamp/build number and current SNAPSHOT |
| Write policy | Block redeploy after publish | Allow updates per snapshot workflow |
| Suitable consumers | Reproducible builds, locked UAT, production | Development branches, CI, and test environments |

## 2. Distinguishing Version Policy and Deployment Policy

These two policies answer different questions. Version Policy determines what types of versions a repository accepts. Deployment Policy governs how clients can write components to a hosted repository.

### 2.1. Maven Version Policy

Nexus Repository provides three options:

| Version Policy | Meaning | Example |
|---|---|---|
| **Release** | Release versions only | `2.4.0` |
| **Snapshot** | SNAPSHOT versions | `2.5.0-SNAPSHOT` |
| **Mixed** | Accepts both release and SNAPSHOT | Both forms above |

Version Policy is a Maven-specific configuration. If a pipeline sends `2.5.0-SNAPSHOT` to a hosted repository with a Release policy, the request can be rejected due to a version mismatch. Similarly, a Snapshot repository is not the normal target for release versions.

Mixed can be used when both version types truly belong in one repository, though it blurs the boundary between development and release. In systems with multiple teams and environment tiers, separating Release and Snapshot repositories usually makes permissions, cleanup, and publish workflows easier to enforce accurately.

### 2.2. Deployment Policy

Deployment Policy controls component deployment into a hosted repository:

| Deployment Policy | Behavior |
|---|---|
| **Disable redeploy** | Default. A component can only be deployed once; redeploying the same component is rejected. |
| **Allow redeploy** | Allows deploying and overwriting an existing component when redeploying the same component. |
| **Read-only** | Prohibits deploying to the repository. |

Deployment Policy does not replace Version Policy. For example, a repository with Version Policy = Release and Deployment Policy = Allow redeploy still accepts release versions while permitting overwrites of existing components. Conversely, Version Policy = Snapshot does not itself determine whether a component can be overwritten.

For releases, the appropriate configuration is usually **Version Policy = Release** and **Deployment Policy = Disable redeploy**. After promotion completes, a production repository can be switched to Read-only if the release workflow requires write-locking.

For snapshots, select Version Policy = Snapshot. Deployment Policy should reflect how the pipeline operates: if the pipeline only creates new timestamped snapshots, do not automatically enable overwrites just because it is a SNAPSHOT. Only use Allow redeploy when the workflow genuinely needs to overwrite the same component path, restrict publisher permissions, and test against the Maven client and Nexus version in operation.

## 3. Designing hosted repositories for releases and snapshots

A common layout is creating two separate Maven hosted repositories:

| Example repository | Version Policy | Starting Deployment Policy | Purpose |
|---|---|---|---|
| `maven-releases` | Release | Disable redeploy | Store verified internal releases |
| `maven-snapshots` | Snapshot | Disable redeploy or Allow redeploy per publish flow | Store in-development builds |

Repository names are examples only. In real environments, use the names and endpoints agreed upon by administrators.

### 3.1. Configuration in Nexus

Perform these steps in the administration UI:

1. Open **Settings → Repositories**.
2. Create a hosted repository using the Maven 2 format or open the repository to edit.
3. Name it clearly to distinguish release and snapshot repositories.
4. Select the appropriate Blob Store.
5. Set **Version Policy** to Release or Snapshot.
6. Set **Deployment Policy** according to the publish workflow.
7. Keep Layout Policy as Strict if clients follow the standard Maven repository layout.
8. Save the repository and verify the displayed URL.

For the release repository, double-check that Deployment Policy is Disable redeploy. For the snapshot repository, document who is allowed to publish and under what circumstances redeploy is permitted.

### 3.2. Maven deploy configuration

In `pom.xml`, declare separate deployment targets for releases and SNAPSHOTs:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

In `settings.xml`, configure credentials whose IDs match the IDs in `distributionManagement`:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_RELEASE_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_SNAPSHOT_TOKEN}</password>
    </server>
  </servers>
</settings>
~~~

Provision credentials through CI/CD secrets. Do not commit tokens or passwords into Git, POMs, build logs, or publicly shared configuration files. Separate accounts can be used for snapshot and release publishing to isolate permissions.

Maven chooses the deployment target based on the project version: versions ending in `-SNAPSHOT` use `snapshotRepository`; release versions use `repository`. Verify the effective POM and deploy logs if the project uses profiles or inherited configuration.

## 4. Release verification workflow before publishing

A successful deploy command should not be treated as the sole proof of a valid release. The pipeline must verify the version, source, dependencies, artifact content, and ability to re-download from Nexus.

### Step 1: Lock source and version

- Build from a reviewed and merged commit.
- Create a source control tag matching the release version.
- Confirm every module's POM uses a release version with no `-SNAPSHOT` suffix.
- Verify the version is unique and does not already exist in the release repository.
- Record commit hash, build ID, and pipeline run ID.

For example, if the project is preparing to release `2.4.0` from a finalized branch, do not publish `2.4.0` if source still carries `2.4.0-SNAPSHOT` or still references internal SNAPSHOT dependencies outside allowed policy.

### Step 2: Inspect dependencies

Inspect the dependency tree and effective POM to detect SNAPSHOT dependencies or disallowed repositories:

~~~bash
mvn -B -ntp help:effective-pom
mvn -B -ntp dependency:tree
mvn -B -ntp clean verify
~~~

The `dependency:tree` command audits resolved project dependencies. For multi-module builds or projects with multiple profiles, run checks under the appropriate profiles across all modules. Also review plugins and build extensions used in the pipeline.

If production policy prohibits SNAPSHOT dependencies, the pipeline must fail when they are detected. The Maven Release Plugin also checks for SNAPSHOT dependencies during its prepare release step; plugin configuration and versions should be managed consistently.

### Step 3: Publish to the release repository

After tests pass, run deploy using credentials scoped only to the appropriate release repository:

~~~bash
mvn -B -ntp deploy
~~~

Before running, confirm the effective POM points the release target to `maven-releases`. Never allow a release pipeline to use a snapshot token with broad write permissions or point accidentally to a Mixed repository.

If Nexus rejects the upload because the component already exists, halt the pipeline and inspect the version. Do not change Deployment Policy to Allow redeploy just to bypass the error. A release version that already has content must be treated as consumed; if the new content differs, create a new version or follow an approved remediation process.

### Step 4: Re-download and verify content

After deploying:

1. Open the component in Nexus and verify GAV coordinates, repository, and publish timestamp.
2. Download the POM and artifact through the endpoint consumers will use.
3. Compute SHA-256 on the downloaded artifact and compare it with the output file produced by the pipeline.
4. Check the POM, classifiers, extensions, and accompanying files.
5. Run a test build reading only from the release endpoint or production group.
6. Record the hash, URL, version, commit hash, and build ID in the release record.

Example hash calculation:

~~~bash
sha256sum target/payment-api-2.4.0.jar
sha256sum /tmp/payment-api-2.4.0.jar
~~~

Both values must match. If they do not, preserve logs and artifacts on both sides, and inspect the URL, proxy, group, and published content before allowing deployment.

## 5. SNAPSHOT publishing and management workflow

Snapshot repositories serve development builds. Pipelines typically publish after commits are integrated and required tests pass.

### 5.1. Publishing SNAPSHOTs

A development version can be declared as:

~~~xml
<version>2.5.0-SNAPSHOT</version>
~~~

When the pipeline deploys, Maven generates a timestamped/build-numbered snapshot and updates metadata. Consumers still reference `2.5.0-SNAPSHOT`, though the underlying content may change on subsequent publishes.

Practices to maintain:

- Use a dedicated snapshot repository, not the release repository.
- Restrict publish permissions to development branch CI or designated teams.
- Do not use SNAPSHOTs as production inputs if release rules require immutable versions.
- Verify metadata and timestamped artifacts after deploy.
- Apply an appropriate cleanup policy to remove old snapshots by age or lifecycle.
- Avoid multiple pipelines writing to the same SNAPSHOT concurrently without coordination.

### 5.2. Maven client update settings

In Maven repository policies, release and snapshot resolution can be enabled or disabled separately. `updatePolicy` controls when Maven checks for metadata updates:

| Value | Meaning |
|---|---|
| `always` | Check on every resolution |
| `daily` | Check once per day (default) |
| `interval:X` | Check every X minutes |
| `never` | Do not proactively check for updates per policy |

Example profile for snapshots:

~~~xml
<repositories>
  <repository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>always</updatePolicy>
      <checksumPolicy>fail</checksumPolicy>
    </snapshots>
  </repository>
</repositories>
~~~

The `-U` flag when running Maven forces checking for missing releases and updated SNAPSHOTs on remotes:

~~~bash
mvn -U -B -ntp verify
~~~

Distinguish Maven client `updatePolicy` from cache age on a Nexus proxy. Maven re-checking does not mean Nexus always queries upstream immediately if the proxy still holds valid metadata in cache.

### 5.3. Retention for SNAPSHOTs

Snapshot repositories can accumulate many timestamped builds for the same base version. Keeping all of them indefinitely causes blob store usage to grow rapidly.

Design cleanup policies around actual needs:

- Retain the latest SNAPSHOTs needed for active development branches.
- Delete SNAPSHOTs older than the team-agreed retention window.
- Retain builds currently referenced by UAT or other pipelines.
- Never apply snapshot deletion policies to release repositories.
- Preview affected components before running cleanup tasks.

Cleanup is a lifecycle and capacity management mechanism. It does not replace Deployment Policy and does not prove releases are immutable.

## 6. Isolating environments with staging and promotion

A release workflow can use dedicated hosted repositories per stage:

~~~mermaid
flowchart LR
    C["CI build"] --> D["maven-dev-hosted"]
    D --> T["Test / Verify"]
    T --> U["maven-uat-hosted"]
    U --> P["Release approval"]
    P --> R["maven-prod-hosted"]
    R --> G["maven-prod group"]
    G --> X["Consumer / Production"]
~~~

Group repositories provide read endpoints for each environment. Hosted repositories receive artifacts or serve as source/target of move/promotion operations. CI/CD orchestrates testing, build tagging, and moving artifacts once gates pass.

In Nexus Repository, Staging/Build Promotion supports moving components between hosted repositories via REST API and tags. Note:

- Only move between repositories with the same Version Policy.
- A SNAPSHOT cannot be moved directly from a Snapshot repository to a Release repository using staging move.
- To release from a development build, create a new release version and execute the release workflow from locked source.
- Staging/Build Promotion is available only with appropriate Nexus entitlements; verify your license and running version.
- Executing a move requires delete permission on the source repository and add permission on the target repository.

For Maven, the staging move endpoint can be used:

~~~text
POST /service/rest/v1/staging/move/{repository}
~~~

Pipelines should target the exact component or build tag, check the API response, and verify content in the target repository after promotion. Do not treat an HTTP success status as final proof; read back the component and compare hashes.

Once a release is promoted to the production repository, writes can be locked using Deployment Policy Read-only, granting only read permissions to consumers. Switching to Read-only must align with organizational operations and administrative permissions.

## 7. Protecting releases from overwrites and accidental deletion

Disable redeploy prevents redeploying the same component, but it is not the entire release protection mechanism.

### 7.1. Separate publisher and consumer permissions

Design roles around duties:

| Role | Suggested permissions |
|---|---|
| Developer | Read group and publish SNAPSHOTs to designated development repositories |
| CI snapshot publisher | Deploy to snapshot hosted; no release deletion |
| CI release publisher | Deploy releases from approved pipelines; no permission to delete production components |
| Release manager | Execute gates and promotions per workflow; additional approved permissions |
| Consumer | Read-only from production groups or repositories |
| Repository administrator | Manage repositories, policies, and tasks; use a dedicated admin account |

Least privilege reduces the blast radius if a CI token is leaked and could otherwise alter or delete released artifacts. Isolate credentials by repository and purpose; rotate tokens and monitor audit logs.

### 7.2. Control delete permissions and cleanup

Disable redeploy only prevents re-uploading an existing component. Users with delete permissions or matching cleanup tasks can still remove artifacts. Therefore:

- Restrict delete permissions on release repositories.
- Do not attach cleanup policies that delete releases actively used in production.
- Preview cleanup policies and verify retention criteria before execution.
- Monitor audit logs for deploy, delete, repository, and policy changes.
- Maintain backups and recovery procedures aligned with artifact retention requirements.

If the organization requires long-term protection for releases, consider archival storage or immutable copies at the storage/backup layer per data governance policy.

## 8. Common scenarios and troubleshooting

| Symptom | Possible cause | Remediation |
|---|---|---|
| Second deploy of `2.4.0` is rejected | Release repository has Disable redeploy and the version already exists | Inspect already-published content; if changes are needed, create a new version. |
| Deploying `2.5.0-SNAPSHOT` to release repo is rejected | Version Policy Release rejects SNAPSHOTs | Fix `distributionManagement` or project version to target the snapshot repository. |
| Deploying a release version to snapshot repo is rejected | Version Policy Snapshot rejects releases | Use a release hosted repository with matching policy. |
| Snapshot pipeline fails writing component | Deployment Policy, publisher permissions, or deploy collision | Check deploy logs, version policy, deployment policy, and concurrent writes to identical coordinates. |
| Production consumer downloads a SNAPSHOT | Production group includes a snapshot repo or production POM references a SNAPSHOT | Audit group membership, dependency tree, and release gate policies. |
| Component in release repo was modified | Allow redeploy enabled, overly broad upload rights, or loose governance | Lock writes, inspect audit logs and hashes, assess impact, and release a new version if needed. |
| Published release disappeared | Delete permissions or cleanup policy affected the component | Check task logs, audit logs, cleanup preview, and restore options. |
| Staging move from snapshot to release fails | Source and target repositories have different Version Policies | Cut a new release version from locked source; perform staging moves only between repositories with matching policy. |

## 9. Release and SNAPSHOT verification checklist

Before allowing pipelines to consume artifacts, confirm the following items.

**Release**

- [ ] Every module's POM uses a version without the `-SNAPSHOT` suffix.
- [ ] Production dependencies contain no SNAPSHOTs outside approved exceptions.
- [ ] Release repository has Version Policy = Release.
- [ ] Deployment Policy = Disable redeploy or Read-only after locking the release.
- [ ] Version does not yet exist or is confirmed as a unique release.
- [ ] Artifact, POM, classifiers, and extensions have been re-downloaded and hash-verified.
- [ ] Commit hash, build ID, version, and test results are stored with the release record.
- [ ] CI accounts lack delete permissions on production artifacts.

**SNAPSHOT**

- [ ] POM uses a version ending in `-SNAPSHOT`.
- [ ] Snapshot repository has Version Policy = Snapshot.
- [ ] Deployment Policy aligns with Maven deploy behavior and team update needs.
- [ ] Timestamp/build number metadata points to existing assets.
- [ ] Maven client `updatePolicy` matches freshness requirements.
- [ ] Cleanup policy retains builds still needed by CI/UAT.
- [ ] Production groups and release gates block SNAPSHOT dependencies from entering releases.

## 10. References

- [Sonatype: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — release and snapshot repositories, Version Policy, Maven layout, and how Maven handles SNAPSHOTs.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Version Policy, Deployment Policy, Disable redeploy, Allow redeploy, and Read-only.
- [Sonatype: Staging](https://help.sonatype.com/en/staging.html) — staging workflow, promotion, and restrictions on moving between repositories with different version policies.
- [Sonatype: Staging Concepts](https://help.sonatype.com/en/staging-concepts.html) — repository lifecycle design, tagging, and CI/CD promotion.
- [Apache Maven: Naming Conventions](https://maven.apache.org/guides/mini/guide-naming-conventions.html) — versioning conventions and SNAPSHOT semantics.
- [Apache Maven: Settings Reference](https://maven.apache.org/settings.html) — release/snapshot repositories, updatePolicy, and checksumPolicy.
- [Apache Maven Release Plugin: Prepare a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/prepare-release.html) — release preparation steps, SNAPSHOT dependency checks, source tagging, and development version increments.
