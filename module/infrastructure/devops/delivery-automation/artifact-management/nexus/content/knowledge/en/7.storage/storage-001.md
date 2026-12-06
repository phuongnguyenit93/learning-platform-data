# Selecting a Supported Database by Version and Edition

## 1. Context: Choosing a Database Before Putting Nexus into Operation

**Sonatype Nexus Repository** serves artifacts in the build and release pipeline: Maven JARs/POMs, npm packages, Docker/OCI images, and other repository formats supported by the product version. Behind the web UI, REST API, and hosted/proxy/group repository endpoints, Nexus must store **state and metadata** to determine what an artifact is, which repository it belongs to, who has access, and where the binary content resides.

Choosing a database (DB) is therefore a critical architectural decision right from initial installation. For an existing running system, it also determines the upgrade path, backup strategy, scalability, and downtime risk. **Do not choose a DB based solely on familiarity with PostgreSQL, H2, or OrientDB**: each Nexus version and edition has different support conditions.

After completing this lesson in the **Storage** chapter, readers will be able to:

1. Distinguish the metadata DB from the blob store that holds artifact content.
2. Identify H2, PostgreSQL, and OrientDB in the history of Nexus Repository 3.
3. Determine the DB choice by **Nexus version, edition, workload scale, and deployment model**.
4. Make decisions for a new instance, Community Edition, and Pro/Pro+/Enterprise editions.
5. Build a migration, backup, and testing plan when changing the DB or upgrading Nexus.

**Version scope:** The historical milestones and product requirements below are based on Sonatype documentation consulted as of **30/11/2026**. Sonatype may change support conditions or limits in newer release notes; before installing or upgrading production, you must verify the documentation for the exact target version and licensed edition.

## 2. Database and Blob Store Are Two Distinct Data Layers

A Nexus deployment consists of the application service, a database, and one or more blob stores:

~~~mermaid
flowchart LR
    C["Maven / npm / Docker / CI-CD"] --> A["Nexus Repository Application"]
    A <--> D[("Database: metadata / configuration / state")]
    A <--> B[("Blob store: artifact payload")]
    A <-. "Proxy request" .-> U["Upstream registry"]
~~~

| Component | What does it contain? | What is the consequence of data loss? |
|---|---|---|
| **Database** | Metadata about components, assets, repositories, configuration, and related state; content reference information | Nexus may be unable to identify the corresponding artifact, permissions, or configuration |
| **Blob store** | Binary bytes of artifacts: JARs, npm tarballs, container layers/manifests, Raw files... | Metadata may still be visible, but the payload cannot be downloaded |
| **Application and runtime configuration** | API logic, tasks, drivers, DB connection configuration, data paths, and secrets | The service may fail to start or fail to access the right data |

For example, when a Maven client requests <code>com.example:catalog-api:1.8.0</code>: Nexus uses metadata to locate the JAR/POM asset, then retrieves the payload from the blob store. For Docker, an image may involve multiple manifests/layers and does not correspond to a single physical file.

**Changing the DB does not mean moving the blob store.** A migration can move configuration, indexes, and metadata references while continuing to use existing blob contents. Even so, the DB and blob store must belong to the **same consistent logical state** when backing up or restoring. Never copy only the DB file and assume you have a complete Nexus backup.

## 3. Three Database Types to Identify

### H2: Embedded Database

H2 is a relational database management system running embedded inside the Nexus Java process, typically stored on the filesystem of the data directory. In modern Nexus versions, **a fresh installation uses H2 by default** unless another database is configured before first startup.

Advantages:

- No need to operate a separate PostgreSQL server.
- Easy to set up for learning environments, demos, testing, and small workloads.
- Fewer infrastructure components and lower initial operational overhead.

Limitations to note:

- According to Sonatype system requirements, H2 workloads are supported up to **200,000 requests/day or 100,000 components**; exceeding those limits is outside the support scope.
- Sonatype explicitly states that **container-based Nexus deployments are not supported with H2** in current system requirements.
- H2 is not suitable for high availability (HA) or production environments that are mission-critical or have high concurrent load.
- When operating an embedded DB file, shutdown, storage, and backup procedures must strictly follow documentation to avoid losing consistency.

The limits above apply to the **H2 backend**; they do not yet account for usage limits specific to an **edition**. For example, Community Edition currently has lower usage limits: **40,000 components and 100,000 requests/day** per Sonatype's edition matrix. When multiple limits apply, **all** of them must be satisfied.

### PostgreSQL: External Database

PostgreSQL is a relational database running outside the Nexus process, on an independent server or managed service. Sonatype **recommends PostgreSQL for production deployments**, especially when large workloads, supported container/Kubernetes models, and professional data management are required.

Advantages:

- Backup, point-in-time recovery, and replication managed using PostgreSQL or cloud provider mechanisms.
- Separates DB resources from the Nexus JVM; easier for monitoring, capacity planning, and tuning.
- Better suited for architectures requiring durability and high availability under supported Nexus/edition configurations.

Typical requirements:

- A PostgreSQL version within the PostgreSQL community support window and matching the Nexus release requirements.
- **Low-latency** connectivity between Nexus and the DB; when running in the cloud, place them in the same region.
- **The Nexus database user must be the owner of the database**, to support schema/migration operations during upgrades.
- The PostgreSQL <code>pg_trgm</code> extension must be installed per Sonatype documentation.
- Connections, disk capacity, transactions, indexes, autovacuum, and backups must be monitored.

**Do not assume Nexus supports every PostgreSQL HA topology.** Under current requirements, Nexus does not support active/active PostgreSQL or using Pgpool to load-balance requests across multiple DB servers; primary/standby or cloud multi-AZ services must follow a Sonatype-supported model. Nexus also does not use a standby DB as a read source during normal operation.

### OrientDB: Legacy Embedded Database

OrientDB used to be the embedded database of Nexus Repository 3. It is a **legacy option** that must be identified when upgrading long-lived instances, not a choice for new deployments:

- **3.70.x** is the final Nexus Repository branch supporting OrientDB.
- **3.71.0 and later do not support OrientDB**; the DB must be migrated along a Sonatype-documented path before or during the upgrade.
- Sonatype announced OrientDB entered extended maintenance in August 2024 and reached the end of official support in 2026.

Do not treat upgrading the Nexus installation binary as an automatic way to convert OrientDB into H2 or PostgreSQL. Converting schemas and metadata requires a **compatible migrator** along with dedicated verification steps.

## 4. Decision Matrix by Nexus Version Milestone

Support for H2/PostgreSQL has historically depended on **edition**. Older guides for OSS/Community editions may conflict with the capabilities of current releases if version milestones are ignored.

| Nexus Repository 3 Version | OrientDB | H2 | PostgreSQL and Edition Conditions |
|---|---|---|---|
| **Up to 3.70.x** (legacy) | May exist on old instances; do not choose for new installs | Available on corresponding supported paths of that era | Usage/migration depends on edition and 3.70 branch guidance; some operations require Pro |
| **3.71.0 to 3.77.1** | **Not supported** | Embedded option, especially for Community | Support differs between Community and Pro; Community did not yet have PostgreSQL as in newer versions |
| **From 3.77.2 onward** | **Not supported** | Still available but constrained by workload and deployment model limits | **PostgreSQL is available for Community Edition from 3.77.2**; Pro and higher editions also have the PostgreSQL option |
| **Current 2026 releases** | Do not use | Suitable for testing/small loads within limits | PostgreSQL is Sonatype's recommended choice for production; cross-check features, licensing, and HA capabilities by edition |

**Reading the table correctly:**

1. Milestone **3.71** determines whether OrientDB can continue running.
2. Milestone **3.77.2** determines whether Community Edition can select PostgreSQL.
3. Seeing PostgreSQL in the table **does not automatically grant permission to use HA, cloud blob stores, clustering, or commercial features**. Those capabilities have separate edition/license conditions.
4. For older branches, per-version migration documentation may specify intermediate steps. Do not infer from "PostgreSQL is supported today" that you can switch directly on every historical release.

**Example:** A new Community instance on 3.98.x can consider both H2 and PostgreSQL as DB choices. However, if that same release runs in containers for long-term internal CI/CD, **PostgreSQL** aligns with support requirements—while still respecting Community Edition limits. Conversely, a Pro instance running 3.70.x on OrientDB is a **migration problem**, not a matter of installing a new PostgreSQL instance and changing the JDBC URL.

The milestones above should be cross-checked against [Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html), [Database Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html), and the release notes for the target version.

## 5. How Does Edition Affect the Choice?

Nexus Repository offers editions such as **Community**, **Pro**, **Pro+**, and **Enterprise** in its 2026 product lineup. Binary version, license, and feature entitlements must be verified separately.

| Case | What to verify | Impact on DB |
|---|---|---|
| **Community Edition** | Minimum version for PostgreSQL; component/request limits; container needs | Can choose PostgreSQL from 3.77.2; must still comply with edition limits |
| **Pro Edition** | Production needs, HA, backup, and storage types | PostgreSQL is generally appropriate; HA must be deployed per Pro guidance and license |
| **Pro+ Edition** | Pro capabilities plus supply chain governance features per entitlement | DB does not change automatically just because governance features are added; still follow release requirements |
| **Enterprise Edition** | Large-scale operational models and advanced feature entitlements | Choose DB per supported topology; consult edition documentation and deployment design |

Avoid confusing **"PostgreSQL is supported"** with **"unlimited workload"**. For example, a Community Edition instance running PostgreSQL is still subject to the usage limits published in the edition policy. Conversely, using H2 on a licensed Pro instance **does not remove H2's technical limits**.

Limit tables may be updated by Sonatype. When sizing or proving license compliance, pull figures from [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) and your active license details.

## 6. Database Selection Flowchart for a New Instance

~~~mermaid
flowchart TD
    A["Identify version + edition + release notes"] --> B{"Fresh install or upgrading legacy data?"}
    B -- "Upgrade" --> M["Identify current DB and choose migrator path"]
    B -- "Fresh install" --> C{"Critical production, container, HA, or heavy load?"}
    C -- "Yes" --> P["Prefer external PostgreSQL"]
    C -- "No" --> H{"Does H2 satisfy both DB limits and edition limits?"}
    H -- "Yes" --> T["Can consider H2 for small / test environments"]
    H -- "No" --> P
    M --> V["Backup + rehearsal + compatibility verification"]
    P --> V
    T --> V
    V --> Z["Record decision / operations / RPO-RTO"]
~~~

### Questions to Answer Before Finalizing

1. **Version/edition:** Is this Nexus 3.70.x, 3.77.2, 3.98.x, or another release? Community, Pro, or a higher edition?
2. **Deployment model:** Single server, VM, Docker container, Kubernetes, managed database, or HA?
3. **Expected scale:** How many repositories, components, requests/day, concurrent CI jobs, and monthly metadata growth?
4. **Business criticality:** Does CI/CD need continuous uptime for releases/rollbacks? What are the RPO/RTO targets?
5. **DB administration staffing:** Is there a team to operate PostgreSQL, backups, monitoring, and patching?
6. **Existing data source:** What is the legacy DB, how many blobs exist, and what plugins/community formats are in use?
7. **Recoverability:** Have you ever restored the database, blob store, and configuration together to a consistent state?

If any decision input is missing, explicitly mark it **unconfirmed** in the selection record; do not assume the default installed DB is suitable for production.

## 7. Selection Examples for Four Real-World Environments

### Scenario A — Maven Lab on a Single VM

A team is learning how to build hosted/proxy/group repositories, using dummy data and running few requests per day. A modern Nexus version supports H2, is not running in containers, and the workload is below published limits.

**Viable choice:** H2 for testing. Note that this setup does not represent HA production; a persistent data directory is still needed if data must survive restarts.

### Scenario B — Registry for Docker and npm Pipelines

An organization runs Nexus in containers, has many build jobs, image pulls, and incident recovery requirements.

**Choice to evaluate:** External PostgreSQL with a supported topology, version, and latency. H2 does not match current system requirements for container deployments. Separately verify entitlements for HA or cloud blob stores by edition.

### Scenario C — Modern Community Edition

A team uses Community Edition 3.98.x and needs an external database to keep the service on a standardized container platform.

**Viable choice:** PostgreSQL has been supported for Community since 3.77.2. However, the team must track the edition's **40,000 components and 100,000 requests/day limit** if those thresholds remain in effect at deployment time. A stronger DB does not lift edition limits.

### Scenario D — Legacy OrientDB Instance Holding Years of Artifacts

The system is still on the 3.70.x branch, holding production Maven releases and Docker images. The organization wants to upgrade to a modern release.

**Correct decision:** Confirm edition, database type, formats, and plugins; select the **Database Migrator** or **Instance Migrator** matching the source/target version pair; back up everything and rehearse on a copy. Do not upgrade binaries straight to 3.71+ while metadata is still on OrientDB. If no valid migration path exists, keep the old instance under controlled risk while finalizing the plan.

## 8. Checking Which Database Nexus Currently Uses

Do not determine the DB type solely from directory names or the habits of whoever installed it previously.

### Step 1 — Record Version and Edition

In the admin UI or deployment info, record the **full version**, edition/license, and node count. Cross-check release notes to see whether a given DB is still supported in that version.

### Step 2 — Inspect Data Store in the Admin UI

Per Sonatype's PostgreSQL installation documentation, you can use the **Data Store view** under Settings to identify the mode of an initialized instance:

- An H2-related JDBC URL indicates H2 mode.
- A PostgreSQL JDBC URL indicates PostgreSQL is in use.
- If it is a legacy OrientDB release, cross-check against 3.70.x-specific configuration and guidance.

Menu names and paths may vary in the newer Nexus One UI; use the documentation for the running version to find the corresponding section.

### Step 3 — Cross-Check Runtime Config, Logs, and Infrastructure

PostgreSQL can be declared via **environment variables**, **JVM arguments**, or **properties files**. Sonatype documentation states the current precedence order is: environment variables → JVM arguments → properties files; do not mix configuration methods in unsupported ways.

Example variable names used in product documentation:

~~~text
NEXUS_DATASTORE_NEXUS_JDBCURL
NEXUS_DATASTORE_NEXUS_USERNAME
NEXUS_DATASTORE_NEXUS_PASSWORD
~~~

**Never print password/token values** into CI output, tickets, or inspection notes. Read configuration through authorized admin channels, mask sensitive fields, verify the connection in logs, and cross-check the actual DB server.

A <code>nexus.mv.db</code> file in the data directory can be an indicator of H2, but you should not rely solely on the presence of an old file. After a migration, the directory may still contain leftover files from a previous backend; what matters is **the database actively used by the Nexus process**.

## 9. PostgreSQL Operational Requirements Worth Checking

Choosing PostgreSQL means Nexus depends on an external DB system. DBAs and DevOps engineers must design, protect, and monitor this link.

### Compatibility and DB Permissions

Before running the service:

- Choose a **PostgreSQL major version still supported by PostgreSQL** and accepted by current Sonatype guidance.
- The Nexus database user must be the **owner**, not merely granted a few SELECT/INSERT privileges; upgrade/schema operations require owner privileges.
- Install the <code>pg_trgm</code> extension in the proper database/schema and ensure the connecting account has appropriate permissions.
- Configure secrets through a secret store, and set up networking and TLS per internal policy.
- Place Nexus and the DB close enough to avoid high per-query latency; cloud guidance recommends the same region.

The SQL below **only illustrates schema conditions for a fresh installation**, not a migration script permitted to run on an existing populated DB:

~~~sql
-- Run in a controlled manner with the proper owner and schema for a new installation.
-- Assumes the database already exists and the session is connected to that database.
CREATE SCHEMA nexus;
CREATE EXTENSION pg_trgm SCHEMA nexus;
~~~

Do not run this verbatim on an existing system: the schema/extension may already exist, and the owner or `search_path` may differ. Version-specific documentation provides the exact required commands and privileges.

### Availability, Backups, and Monitoring

| What to monitor | Questions to ask |
|---|---|
| **Connections/pool** | Are there timeouts, pool exhaustion, or <code>max_connections</code> breaches during concurrent CI uploads? |
| **Latency** | Is the DB in the same region? Is the network unstable or are TLS handshakes failing? |
| **Storage capacity** | How fast are data files, WAL, backups, and transaction logs growing? |
| **Maintenance** | Do autovacuum/indexes and maintenance policies impact CI/CD execution windows? |
| **Recovery** | Are full DB backups, WAL/PITR, restore drills, and recovery points consistent with the blob store? |
| **PostgreSQL HA** | Is primary/standby failover within a topology supported by Nexus/Sonatype? |

Do not assume adding <code>pgpool</code>, routing read queries to a replica, or building a custom active/active cluster is supported. Managed services such as RDS/Aurora PostgreSQL, Azure Flexible Server, or Google Cloud SQL can be used when they satisfy the corresponding connectivity and configuration requirements.

## 10. Database Migration Is Different from Upgrading Nexus Binaries

These two changes often accompany each other, but they are not synonymous:

| Task | Inputs | Risk of confusing the procedures |
|---|---|---|
| **Upgrade Nexus binary** | Current install, target version, Java/runtime, release notes | The new runtime may be unable to read the old DB backend |
| **Database migration** | Current data, version-matched migrator, target DB | Missing metadata/asset relationships, wrong paths, or broken indexes |
| **Move host/storage** | DB, blob store, configuration, network, secrets | DB references blobs that are no longer at the expected location |
| **Change edition/license** | Entitlements and usage limits | Features become unavailable or usage violates policy |

**Do not migrate OrientDB to PostgreSQL simply by editing the JDBC URL.** Likewise, an H2 file backup cannot be restored into PostgreSQL by renaming file extensions or running ad-hoc SQL.

### Common Migration Paths

- **OrientDB → H2 or PostgreSQL:** Use the Sonatype-supported tool for the source version; the 3.70.x branch has specific Java and migrator requirements. In some older Community paths, you must go through H2 before using PostgreSQL on a newer release.
- **OrientDB 3.70.5 → self-hosted 3.90.2+ or Sonatype Cloud:** Sonatype provides **Instance Migrator** for specific paths. This is a different workflow from Database Migrator.
- **H2 → PostgreSQL:** Use the **Database Migrator** matching the running version—do not just create an empty database and point Nexus at it.
- **PostgreSQL → H2:** Migration tooling exists for supported scenarios, but re-evaluate H2 limits before picking that target; reducing load capacity is not a default production move.

**2026 version note for OCI:** At the time of writing, Sonatype migration documentation notes a known issue when using **Database Migrator 3.94.0–3.98.0** to migrate H2 ↔ PostgreSQL on instances with OCI repositories: certain OCI tables may migrate incorrectly, causing HTTP 500 pull errors or missing data. Do not use affected migrator versions in that scenario; verify the bug status, fixed releases, and Sonatype guidance before changing production.

### Sample Operational Migration Workflow

~~~mermaid
flowchart TD
    S["Inventory version, edition, DB, formats, plugins"] --> K["Verify official upgrade/migrator path"]
    K --> B["Coordinated backup of DB + blob store + config/secrets"]
    B --> R["Rehearse on an isolated copy"]
    R --> T{"Do Maven/npm/Docker, permissions, and index tests pass?"}
    T -- "No" --> F["Analyze and adjust plan on the copy"]
    F --> R
    T -- "Yes" --> P["Lock downtime/change window or supported cutover procedure"]
    P --> X["Execute migration strictly per runbook/version"]
    X --> V["Post-migration checks + post-migration tasks"]
    V --> C["Re-open CI/CD with controls and monitoring"]
~~~

Every real change plan needs:

1. **Inventory:** Count of hosted/proxy/group repositories, formats, blob stores, components, DB version, and custom plugins/scripts.
2. **Constraints:** Supported backend/edition, Java version, migrator, estimated duration, and RAM/disk required for migration.
3. **Backup:** DB, blob store, configuration, and related secrets; record the timestamp and verify restorability.
4. **Appropriate freeze:** Stop or gate writes strictly per each tool's documentation; never casually run two instances mutating the same DB/blob store.
5. **Migration:** Run the exact version and mode; inspect logs and check for table/asset/format errors. Do not manually alter schemas to bypass errors without a supported procedure.
6. **Post-migration:** Wait for browse/search index rebuild tasks and version-required tasks to complete before upgrading further.
7. **Acceptance:** Download and verify checksums of JARs/POMs, npm tarballs, and Docker/OCI manifests/layers; test fresh publish/pull with CI/CD service accounts; verify group resolution, cleanup policies, and permissions.
8. **Rollback/cutover:** Keep the source copy and a tested rollback plan; once source and target diverge with different writes, you cannot simply "flip the URL back" and expect identical data.

**Do not treat a DB backup as the entirety of Nexus data:** blob store payloads must be present and consistent. A restore test where the UI boots but production artifacts cannot be downloaded is still a failure.

## 11. Case Study: Two DB Choices and Their Impact on CI/CD

A team runs Nexus Community Edition for Java/npm. After six months, they move pipelines to Kubernetes and want to add a Docker hosted registry. Initially Nexus was installed with the default H2 on a VM, with all critical artifacts in a file blob store.

### Option 1 — Carry H2 Directly into a Container

The team packages the app and mounts the old data directory into a pod. Although the pod may start during a few trials, **current Sonatype system requirements do not support container-based deployments with H2**. The design also lacks a plan for separating the DB, handling I/O, backups, and recovery. Do not adopt it as a production architecture just because it "worked in the lab."

### Option 2 — Controlled Migration to PostgreSQL

The team verifies that their Nexus version and edition support PostgreSQL, defines the DB owner and <code>pg_trgm</code>, provisions a PostgreSQL service in the same region, and prepares full backups. They spin up an isolated copy, run a compatible migrator, test Maven/npm, and verify Docker push/pull with checksums/digests. Only after post-migration tasks finish do they switch CI/CD endpoints to the new instance.

**Expected outcome:** The same Maven coordinates and npm packages remain downloadable; published Docker images preserve their manifest digests; CI/CD roles retain exact permissions; new backups can be restored together with the blob store.

However, the team must still monitor **Community Edition limits**: if expected components or requests grow past allowed thresholds, switching DBs alone does not solve the edition constraint. Architecture and edition upgrades must be evaluated under usage policy.

## 12. Diagnostic Matrix After Choosing or Changing a Database

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Nexus fails to start after changing JDBC | DB not ready, wrong permissions/schema, connection error, or migration not run | Check startup logs, actual DB type, owner user, <code>pg_trgm</code> extension, and official path |
| UI opens but artifact search misses results | Index or post-migration task incomplete | Check task logs, rebuild status, and query assets via proper endpoint |
| Component visible but JAR/OCI layer download fails | DB metadata references missing blob or storage read error | Check DB ↔ blob store, permissions, downloaded content, and checksums |
| CI dependency downloads slow after moving DB to cloud | Network latency, connection pool, queries/indexes, or DB resources | Check same-region placement, DB metrics, and per-endpoint response time |
| PostgreSQL reports missing extension or schema error | Owner/privileges, <code>pg_trgm</code>, search path, or DB version | Cross-check release DB requirements; do not manually edit app schema |
| DB snapshot restored but artifacts do not appear | DB/blob backups out of sync in time or missing config files | Restore a coordinated copy; verify metadata and payloads |
| Database Migrator reports error on OCI | Known issue in migrator version or incompatible format/plugin | Check release notes/known issues before re-running |
| H2 exceeds workload scale | H2 limits or edition limits, I/O, and concurrency | Measure requests/day and components; evaluate PostgreSQL and appropriate edition |

Avoid reacting by deleting DB directories, editing internal SQL files, or manually moving blob payloads. Such actions can destroy rollback capability and make incident analysis harder.

## 13. Practical Exercise: Writing a DB Selection Record

Suppose you are tasked with designing Nexus for a team using Maven, npm, and Docker:

- Planned to run on Kubernetes with a managed PostgreSQL service.
- The repository already holds internal artifacts needed for rollback.
- CI accounts need hosted upload, CD needs image pulls, and developers need dependency resolution via groups.
- The organization currently has a Community license and wants to determine if an edition upgrade is needed.

Create an Architecture Decision Record (ADR) like this example:

~~~yaml
decision: "Nexus Repository database backend"
date: "YYYY-MM-DD"
nexus:
  version: "CONFIRMED_VERSION"
  edition: "Community"
workload:
  deployment: "Kubernetes"
  estimated_components: "TO_BE_MEASURED"
  estimated_requests_per_day: "TO_BE_MEASURED"
database:
  selected: "PostgreSQL"
  postgres_major: "SUPPORTED_VERSION"
  region: "SAME_REGION_AS_NEXUS"
  owner_and_pg_trgm_checked: false
storage:
  blob_store: "VERIFY_BACKEND"
  consistent_backup_tested: false
migration:
  required: true
  source_backend: "TO_BE_VERIFIED"
  tool_and_version: "TO_BE_VERIFIED"
validation:
  maven_download_checksum: "PENDING"
  npm_install: "PENDING"
  docker_pull_digest: "PENDING"
  ci_publish_permissions: "PENDING"
approval: "PENDING"
~~~

This is an **illustrative record**, not a deployable Nexus configuration. Values like <code>PENDING</code> and <code>TO_BE_VERIFIED</code> must be filled from actual observations. Do not mark approved until compatibility, backups, and validation tests are complete.

**Self-check questions:**

1. Why can't OrientDB be chosen for Nexus 3.71 and above?
2. Which version milestone opened PostgreSQL support to Community Edition?
3. Why may H2 fit a lab environment yet should not be defaulted for container production?
4. Does the DB store JAR bytes and Docker layers, or only information helping Nexus locate the content?
5. Why does Pro on H2 still face H2's technical limits, while Community on PostgreSQL still faces edition limits?
6. Why can't OrientDB be migrated simply by editing the JDBC URL?
7. After migration, why must you verify checksums/digests and index rebuild task status?
8. If PostgreSQL is healthy but the blob store is lost, what problem will Maven or Docker clients encounter?

## 14. Pre-Deployment Decision Checklist

- [ ] Confirmed **full version**, edition/license, and corresponding documentation.
- [ ] Distinguished **H2/PostgreSQL/legacy OrientDB** and verified the actual backend.
- [ ] Checked **H2 workload limits** and **edition usage limits**.
- [ ] Single-host/container/HA model matches a supported backend.
- [ ] If using PostgreSQL: version, owner, <code>pg_trgm</code>, latency, security, connection pool, and failover topology reviewed.
- [ ] If upgrading: migrator and path for the exact source/target version pair verified; relevant known issues addressed.
- [ ] Have a consistent **DB + blob store + config/secrets** backup with a restore drill.
- [ ] After switching, Maven/npm/Docker and CI/CD operations pass with matching checksums/digests.
- [ ] Recorded the decision, approver, RPO/RTO, and rollback procedure.

Core principle: **version determines which technology Nexus supports, edition determines entitlements and additional limits, and workload determines which technology is fit to operate.** The database is only one part of the storage system; a reliable Nexus requires metadata, blob payloads, and configuration to be protected together.

## 15. Official References

The Sonatype pages below should be re-checked before every deployment or migration:

1. [Sonatype Nexus Repository System Requirements — Database Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): H2/PostgreSQL selection, H2 limits, DB requirements, and legacy OrientDB.
2. [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): Community limits and capability differences across Pro/Pro+/Enterprise.
3. [Install Nexus Repository with a PostgreSQL Database](https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html): owner, <code>pg_trgm</code>, connection configuration, and how to identify database mode.
4. [Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): 3.70.x OrientDB milestone, moving to H2/PostgreSQL, and the version where Community gained PostgreSQL support.
5. [Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): Database Migrator paths, execution requirements, post-migration tasks, and known issues.
6. [Nexus Repository Database](https://help.sonatype.com/en/database-options.html): backend differences, usage recommendations, and impact on plugins/backups.

These links serve as learning and planning references; they do not replace the release notes and support matrix for the exact Nexus version you operate.
