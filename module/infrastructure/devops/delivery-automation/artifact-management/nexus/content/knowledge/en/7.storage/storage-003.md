# Creating and Assigning a Blob Store to a Repository

> **Chapter:** Storage. **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — operating Sonatype Nexus Repository to manage, distribute, and govern Maven, npm, and Docker artifacts across hosted/proxy/group repositories, CI/CD, and retention policies.

## 1. Objectives and Real-World Problem

A company uses Nexus Repository to publish internal Java libraries and cache dependencies from Maven Central. When the backend team starts pushing large Docker images, the filesystem holding Nexus data grows rapidly. Operations wants to place Maven releases on long-term backed-up storage, isolate Docker images onto a larger volume, and keep short-lived caches in a separate area.

To do this properly, you need to know how to **create a blob store**, **assign a repository to use that blob store**, **verify that data goes to the right place**, and **protect the accompanying metadata**. Simply creating a new blob store does not make existing repositories use it; simply selecting a blob store in a group repository does not automatically move member contents.

After this lesson, learners will be able to:

1. Distinguish repository, component, asset, blob store, database, and blob store group.
2. Prepare a file blob store location with persistent filesystem storage, sufficient capacity, and proper OS permissions.
3. Create a file blob store in the Nexus UI, assign it to a Maven hosted repository, and extend the pattern to npm/Docker/proxy/group.
4. Verify publish/consume flows, soft quotas, cleanup, backups, and restorability.
5. Recognize the limitations of changing the blob store of a repository that already holds data and select a supported migration procedure.

Paths, hostnames, and figures below are **self-managed lab examples** and must be adapted to your actual version, edition, OS, and architecture.

## 2. What Role Does a Blob Store Play?

A **repository** is a Nexus configuration that receives/serves content by format (Maven, npm, Docker...) and type (hosted, proxy, group) while enforcing permissions, endpoints, and policies. A **blob store** is the layer storing binary large objects (blobs): JARs, POMs, npm tarballs, Docker layers, indexes, and certain repository-generated metadata files. The **database** stores configuration and metadata linking repositories, components, and assets to physical blobs.

```mermaid
flowchart LR
    CI["CI publisher / Client"] --> R["Repository Maven/npm/Docker"]
    R --> DB["Database: configuration and metadata"]
    R --> BS["Blob store: binary data"]
    BS --> S["Filesystem / Object storage"]
    CON["Consumer / Runtime"] --> R
```

| Component | Example | Role |
| --- | --- | --- |
| Hosted repository | `maven-releases` | Receives artifacts published by pipelines |
| Proxy repository | `maven-central-proxy` | Downloads/caches dependencies from upstream |
| Group repository | `maven-public` | Provides a unified read endpoint across same-format repositories |
| File blob store | `bs-maven-release` | Stores bytes at `/srv/nexus-blobs/maven-release` |
| Blob store group | Group of file/object blob stores | Routes physical writes according to fill policy; distinct from a group repository |
| Database | PostgreSQL/H2 per supported architecture | Stores metadata and references to blobs |

**One repository** is configured to use **one blob store or one blob store group**. **Multiple repositories can share a single blob store**. For example, `maven-releases` and `npm-hosted` can share `default`, though separating stores is useful when retention, backup policies, or growth forecasts differ.

File names and internal directory structures inside a blob store are managed by Nexus and may be obfuscated/renamed. Do not look for a file named `pricing-core-1.4.2.jar` inside the blob directory and conclude storage failed; verify through the repository UI/API and downloaded artifact checksums. Never manually edit, move, or delete internal files in the store.

## 3. Choosing the Blob Store Type and Separation Model

### 3.1. File, Cloud Object Storage, and Blob Store Groups

| Type | Suitable Use Case | What to Verify |
| --- | --- | --- |
| **File-based** | Labs, single VM instances, or filesystem infrastructure managed by operations | Persistent mount, UID/GID, ACL, I/O, capacity, backups |
| **S3** | Nexus running in AWS requiring object storage | Edition/entitlement, bucket, region, IAM, KMS, latency, and recovery policy |
| **Azure / Google Cloud** | Nexus running in the corresponding cloud ecosystem | Support by version/edition, cloud identity permissions, and availability |
| **Blob store group** | Using multiple underlying storage areas behind one logical name | Edition/entitlement, fill policy, member changes, performance, and maintenance tasks |

Sonatype recommends placing blob storage at **low latency** relative to Nexus. In self-hosted setups, the default `default` blob store usually sits under Nexus's `$data-dir`. To reduce the risk of artifacts filling the filesystem holding logs/databases and to simplify certain backup workflows, Sonatype recommends **separating blob stores outside `$data-dir`** where appropriate. That location must be persistent storage, not a temporary empty directory.

**Object storage warning:** Do not run Nexus on-premises pointing to a remote object store as primary storage merely because the API is supported. Sonatype recommends using cloud object storage when Nexus runs in the same cloud environment to avoid latency and operational risks. For commercial features or HA, check the feature matrix and documentation for your deployed version.

### 3.2. Example Separation by Lifecycle

| Blob Store | Intended Repositories | Rationale |
| --- | --- | --- |
| `bs-release` | `maven-releases` | Releases are hard to replace and require long-term backup and rollback |
| `bs-dev-cache` | `maven-snapshots`, `maven-central-proxy`, `npmjs-proxy` | Snapshots/caches can have shorter cleanup cycles |
| `bs-npm-internal` | `npm-hosted` | Internal packages have distinct retention and ownership |
| `bs-docker` | `docker-hosted` | Docker images/layers are large and grow quickly with release schedules |

This is an **illustrative design**. You do not have to create one blob store per repository. Sonatype notes that having too many blob stores also hurts performance and operations because queries, cleanup, and indexing must process each store. Split stores only when justified by capacity, failure domains, compliance, or backup needs; document the repository-to-store mapping.

## 4. Preparing the Filesystem and Permissions

In a Linux lab, assume Nexus runs under the OS account `nexus` and we want to place the blob store on a volume mounted at `/srv/nexus-blobs`.

**Before modifying the system**, verify: the mount is persistent storage; it contains no shared unrelated data; backups are active; the Nexus account has access; read/write works under the actual UID/GID; and free space covers projected growth. For Docker/Kubernetes, distinguish host paths, container paths, and container UIDs.

Once an administrator verifies the volume, prepare **a new dedicated lab directory**:

```bash
sudo install -d -o nexus -g nexus -m 0750 /srv/nexus-blobs/maven-release

id nexus
namei -l /srv/nexus-blobs/maven-release
df -h /srv/nexus-blobs/maven-release
findmnt -T /srv/nexus-blobs/maven-release -o TARGET,SOURCE,FSTYPE,OPTIONS

# Use the exact account running Nexus on the host
sudo -u nexus test -r /srv/nexus-blobs/maven-release
sudo -u nexus test -w /srv/nexus-blobs/maven-release
```

The `test` command returns exit code `0` when permissions succeed. Read/write permissions on the leaf directory are insufficient if parent directories lack `x` traverse permission. Do not use `chmod -R 777` or run `chown -R` blindly across all files in `$data-dir` as a quick fix. For volumes with SELinux, ACLs, or NFS, check labels, `root_squash`, and mount policies.

**Nexus running in containers:** A file blob store must be configured using the **path seen from inside the container**. If host `/srv/nexus-blobs` is mounted into the container at `/nexus-blob-vol`, the Nexus form must use `/nexus-blob-vol/maven-release`. The official Nexus Docker image typically uses UID 200; volume permissions must match the actual runtime UID/GID, not default to a host `nexus` user. On Kubernetes, you need a PVC, storage class, and Pod/CSI-compatible permissions.

### Sizing Capacity Before Creation

Illustrative numbers: an organization currently has 200 GiB of artifacts, grows by ~20 GiB/month, and wants 12 months of runway plus 30% operational headroom. Preliminary need is roughly `(200 + 20 × 12) / 0.7 ≈ 629 GiB`. This is only a planning estimate; it excludes replication factors, actual retention, temporary blobs, object storage overhead, or unexpected spikes. Cross-check real usage metrics and SLOs before purchasing or provisioning volumes.

## 5. Creating a File Blob Store in the Nexus UI

### 5.1. Nexus One UI

1. Log in with an account holding **blob store administration permissions**.
2. Go to **Settings → Blob Stores** and select **Create Blob Store**.
3. At **Select Type**, choose **File** and **Continue**.
4. At **Basic Configuration**, set `Name = bs-maven-release` and `Path = /srv/nexus-blobs/maven-release`; enter the real path visible to the Nexus process.
5. Complete any remaining steps shown by the UI for the chosen store type. For File, no S3 credentials or Global Distribution settings are needed.
6. Under **Advanced**, optionally configure a **Soft Quota** to alert on capacity; click **Create Blob Store**.
7. Re-open the newly created entry and verify **Name**, **Type**, **Path**, status, and quota.

### 5.2. Classic UI

1. Go to **Settings → Repositories → Blob Stores**.
2. Select **Create Blob Store**, **Type = File**.
3. Fill in `Name = bs-maven-release`, `Path = /srv/nexus-blobs/maven-release`.
4. Configure **Soft Quota** if needed, then **Save**.
5. Verify the blob store appears in the list with an appropriate status.

Menu paths may vary slightly across versions. Follow the actual labels **Blob Stores**, **File**, **Name**, **Path**, and **Soft Quota**. If creating the store fails, inspect Nexus logs, OS account permissions, mounts, disk space, and your logged-in user roles.

### What Does Soft Quota Actually Do?

Nexus supports:

- **Space Used:** raises a warning when used bytes exceed the threshold.
- **Space Remaining:** raises a warning when remaining space drops below the threshold.

Thresholds are configured in MB. **Soft quota does not block reads or writes**, so do not use it as a substitute for hard limits or infrastructure disk alerts. Quota breaches may appear in `WARN` logs, the blob stores status page, and relevant APIs. Set the threshold early enough to leave time to expand storage before the disk fills up.

## 6. Assigning a Blob Store to a New Repository

To create a Maven hosted repository using the new blob store:

1. Open **Settings → Repositories → Create Repository** (Nexus One UI) or **Settings → Repository → Repositories → Create repository** (Classic UI).
2. Choose **Maven → Hosted** or the **maven2 (hosted)** recipe.
3. Name it `maven-releases-lab` (avoiding collisions with existing repository names).
4. Set **Version policy = Release**, **Deployment policy = Disable redeploy** for immutable releases.
5. In the **Blob Store** field, select **`bs-maven-release`**.
6. Set the repository **Online** if permitted and click **Create Repository/Save**.
7. Re-open the repository and confirm the **Blob Store** field still points to `bs-maven-release`.

| Setting | Which Layer? | Illustrative Value |
| --- | --- | --- |
| Repository name | Repository | `maven-releases-lab` |
| Format/type | Repository | Maven hosted |
| Version policy | Repository | Release |
| Deployment policy | Repository | Disable redeploy |
| Blob Store | Repository → storage mapping | `bs-maven-release` |
| File store path | Blob store | `/srv/nexus-blobs/maven-release` |
| Soft Quota | Blob store | Per lab capacity |
| CI publisher permissions | Nexus RBAC | Add/edit only on assigned repository |

The `Disable redeploy` policy protects releases from being overwritten via standard deploy operations; it does not mean the blob store itself makes every byte immutable against delete/admin privileges. The blob store only stores bytes; the repository governs format, version policy, uploads, downloads, and permissions.

### 6.1. How Are Hosted, Proxy, and Group Assigned?

**Hosted:** receives artifacts from CI, e.g., `maven-releases-lab` using `bs-maven-release` or `docker-hosted` using `bs-docker`.

**Proxy:** caches artifacts from external sources, e.g., `maven-central-proxy` using `bs-dev-cache`. When a client requests an uncached dependency, the proxy fetches from upstream and stores it in the **proxy's** store.

**Group repository:** e.g., `maven-public` containing members `maven-releases-lab` and `maven-central-proxy`. Some group formats expose a Blob Store field to hold metadata/assets generated by the group itself; that field **does not move or replace** the member repositories' blob stores.

```text
bs-maven-release  <-- maven-releases-lab (hosted)
bs-dev-cache      <-- maven-central-proxy (proxy)
bs-group-data     <-- maven-public (group; own data if any)

maven-public = [maven-releases-lab, maven-central-proxy]
```

A **blob store group** is a different concept: it groups **multiple blob stores** into a single logical write target using a fill policy such as `Round Robin` or `Write to First`, depending on edition. Do not confuse it with `maven-public`, which is a **repository group**.

### 6.2. Applying to npm and Docker

| Repository | Format/Type | Candidate Blob Store | Verification Step |
| --- | --- | --- | --- |
| `npm-hosted` | npm hosted | `bs-npm-internal` | Publish an internal package and run `npm ci` from the appropriate registry/group |
| `npmjs-proxy` | npm proxy | `bs-dev-cache` | Download public dependencies and verify cache growth |
| `docker-hosted` | Docker hosted | `bs-docker` | Push an image, pull it back, and verify image digest |
| `maven-snapshots` | Maven hosted | `bs-dev-cache` | Publish SNAPSHOTs and verify separate retention |

A Docker registry requires routing/TLS/host/port compatible with the Docker CLI, unlike Maven/npm URL syntax. Assigning a blob store does not automatically configure the Docker endpoint for clients.

## 7. Maven Test: Publish, Download, and Verify Storage

Assume `maven-releases-lab` has been created, with least-privilege publisher and consumer accounts granted. The producer's `pom.xml` declares the deploy target:

```xml
<distributionManagement>
  <repository>
    <id>nexus-release</id>
    <url>https://nexus.example.internal/repository/maven-releases-lab/</url>
  </repository>
</distributionManagement>
```

The publisher account is configured in CI's Maven `settings.xml` with `server.id = nexus-release`. Use CI environment variables and a secret manager; never commit passwords to a repository. Then test:

```bash
mvn -B -s ./ci-settings.xml clean deploy
```

Suppose the build produces `com.acme:common-utils:2.0.0`. After deploying:

1. Open **Browse** on `maven-releases-lab`; verify the JAR/POM and version.
2. Open the repository configuration and confirm **Blob Store** = `bs-maven-release`.
3. Check blob store status/usage before and after, plus logs; new artifacts increase usage, though you should not assume the increase equals the exact JAR size due to metadata/overhead.
4. Have the consumer download from the direct repository or `maven-public` if the group includes the hosted repo; compare checksums/digests with the published build.
5. Attempt to re-publish **the same version** with different content: it must be rejected if `Disable redeploy` is set and the account has no override privilege.

**Key distinction:** Maven receiving the right artifact proves the repository serves content. Checking the blob store configuration UI and storage state proves the **storage mapping**. Looking at the Maven path alone does not tell you which file blob store holds the binary.

## 8. Observability, Cleanup, and Backups

### 8.1. Monitoring Store Status

Beyond soft quotas, monitor filesystem capacity and growth rate. The Blob Stores status indicator in the UI does not always update immediately when a store loses connectivity; Sonatype notes some indicators update on startup. Combine logs, system metrics, and read/write checks to evaluate true health.

| Signal | Cause to Check | Response |
| --- | --- | --- |
| `Permission denied` in `nexus.log` | UID/GID, ACL, SELinux, parent directories, volume | Verify exact path and runtime user |
| Soft quota exceeded | Artifact growth or insufficient capacity planning | Check usage, cleanup, capacity expansion plan |
| Disk/inodes nearly full | Small volume, growing images/caches, compact not run | Act before uploads fail; never delete blobs manually |
| Download fails after restore | Missing or out-of-sync DB/blob store | Restore from a consistent backup |
| Proxy cache spikes | Repeated builds, traffic increase, or upstream changes | Check proxy access logs and retention/cleanup |

### 8.2. Cleanup Differs from Compact

A **cleanup policy** selects components/assets for deletion according to rules. Once **soft-deleted**, a blob may no longer be visible to clients while still occupying storage. For file blob stores, the **`Admin - Compact blob store`** task reclaims space via supported mechanisms; schedule it off-peak and select the right store. Object storage backends may handle lifecycle differently; check type-specific documentation.

Never **run `rm -rf` inside a blob store directory** to reclaim space. The database may still reference deleted files, causing download errors and breaking recoverability. Verify which artifacts are used in production before applying retention policies, especially Maven releases and Docker digests.

### 8.3. Backing Up the Database Alongside the Blob Store

Sonatype stores binaries in blob stores while keeping metadata/configuration in the database. **Backing up only the database or only the blob store may not be enough to recover.** You must:

1. Document the map of repository → blob store → path/bucket → database.
2. Back up the DB and blob locations **at nearly the same point in time** using procedures supported for PostgreSQL/H2 and your storage backend.
3. Protect required configuration, keys, and secrets under organizational policy.
4. Restore into an isolated environment, test downloading Maven/npm/Docker artifacts, compare checksums/digests, and measure RPO/RTO.

Never treat a storage snapshot as a complete backup without checking database consistency and testing a restore.

## 9. Changing the Blob Store of an Existing Populated Repository

Creating a new repository and choosing a new blob store is straightforward. For a repository already holding many artifacts, **changing the store is a migration task**. Do not edit the path field or copy folders manually hoping Nexus will find the data.

Sonatype provides the **`Admin - Change repository blob store`** task for **licensed Nexus Repository entitlements**; by design, it moves a repository's blobs to a new store while maintaining accessibility during the move. Important conditions:

- The task requires an H2 or PostgreSQL database; it does not apply to legacy OrientDB.
- Supported for proxy repositories starting in `3.61.0`, and for group repositories starting in `3.65.0` (which requires PostgreSQL). For groups, the task moves metadata belonging to the group itself, not all member repositories.
- Certain older releases had integrity bugs when running this task; **read the release notes and advisories for your exact patch before migrating**, preferring patched releases.
- The task can take significant time; spare capacity and progress monitoring are required. Avoid running conflicting tasks concurrently, such as `Admin - Compact blob store` or related repair/reconcile tasks.
- Do not delete the source blob store while repositories still reference it or before the task finishes and is verified.

**Controlled workflow:** back up and test restore → create target store with sufficient permissions/capacity → configure task per edition/version → execute within a change window → monitor logs, service, and checksums → verify target mapping → clean up source store only after zero references remain.

If your Nexus release lacks the migration feature, design a supported alternative such as re-publishing artifacts into a new repository (when build sources and management permissions allow), shifting consumer endpoints in a planned cutover, or moving to an appropriate edition/version. **Never manually edit the database or move blob files via the OS** to replace a supported workflow.

## 10. Common Mistakes and How to Verify

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a blob store but forgetting to assign the repository | Artifacts still save to the old store | Verify the **Blob Store** field of every repository |
| Selecting a new blob store on a group and thinking members move automatically | Hosted/proxy members still use their own stores | Check each member; distinguish group repository from blob store group |
| Entering a host path in Dockerized Nexus without mounting it | Nexus cannot find the path or writes to the container's ephemeral layer | Use the in-container path and a persistent volume/PVC |
| Failing to grant write permission to the Nexus OS user | Uploads fail with 500/permission errors | Check UID/GID, ACLs, mounts, SELinux, logs |
| Treating soft quota as a hard limit | Disk still fills up as publishes continue | Monitor filesystem, alerts, and capacity expansion procedures |
| Deleting blob files directly to save disk | Metadata points to missing content | Use supported cleanup and compact tasks |
| Backing up only blob files | Missing metadata/repository relationships on restore | Back up DB and blobs together and test restores |
| Changing an active blob store's path without migrating | Artifacts fail to download | Use a supported migration workflow |

## 11. Lab Exercise and Acceptance Sheet

**Lab:** Self-hosted Nexus Repository 3, required admin privileges, a persistent filesystem, a test Maven project, and two Nexus accounts (publisher/consumer).

Steps: (1) verify the volume and OS account; (2) create `bs-maven-release` at `/srv/nexus-blobs/maven-release`; (3) configure a soft quota; (4) create `maven-releases-lab` using the new blob store; (5) publish a release `com.acme:common-utils:2.0.0`; (6) download it with the read-only account; (7) attempt to redeploy the same version; (8) document observations and backup plan.

| ID | PASS Criterion | Evidence |
| --- | --- | --- |
| `ST-01` | Blob store has exact name, File type, valid path | Blob Stores page and mount details |
| `ST-02` | Nexus OS user can write to volume with least privilege | `id`, `namei`, Nexus logs free of permission errors |
| `ST-03` | Repository points to the right store | Blob Store field of `maven-releases-lab` |
| `ST-04` | Artifact published/consumed intact | CI logs, version, checksum/digest |
| `ST-05` | Release cannot be overwritten | Second deploy attempt rejected |
| `ST-06` | Monitoring/soft quota behaves as expected | Thresholds and observed log/status locations recorded |
| `ST-07` | Backup paired with metadata | DB + blob plan and lab restore result if feasible |

**Self-check questions:** Why doesn't creating a store automatically send artifacts there? Why can a group repository have its own blob store while members stay in old stores? Does soft quota prevent disk exhaustion? Why must both DB and blobs be backed up? When must an official migration be used instead of editing a path?

The lab passes when the learner **creates the right storage location, assigns the right repository, verifies publish/consume paths, and establishes an operations/recovery plan**.

## 12. Official Documentation

- [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): concepts and relationships among repositories, blob stores, and the database.
- [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html): creating file/S3 blob stores, soft quotas, group blob stores, and operational notes.
- [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) and [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): selecting the Blob Store field when creating repositories.
- [Sonatype — Blob Store API](https://help.sonatype.com/en/blob-store-api.html) and [REST API Reference](https://help.sonatype.com/en/api-reference.html): managing blob stores via API.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): cleanup, soft delete, and compact.
- [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): consistent backup of database and blob store.
- [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html): migrating blob stores for existing repositories and limits by version/edition.
