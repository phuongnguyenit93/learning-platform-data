# Checking Java, Database, and Operating System Requirement Changes

> **Chapter:** Upgrades and Migration. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage and distribute artifacts across build and release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and troubleshooting.

## 1. The Problem: Version Upgrades Can Simultaneously Change Runtime and Database

A platform team is running Nexus Repository 3 on Linux with Java 11 and an H2 database. The team wants to upgrade to a newer Nexus release to receive security fixes. If they simply replace the binary and restart, the instance may fail to start because Java is no longer supported, the older H2 database has not been exported/imported through the required workflow, or TLS configuration relying on the old Java truststore is no longer loaded.

Before upgrading, three compatibility layers must be checked:

- **Java runtime:** Java versions supported by the target Nexus; whether the runtime is bundled by the package or supplied by the OS; whether JVM flags, truststores, and custom providers remain valid.
- **Database:** OrientDB/H2/PostgreSQL; schema/version; migration window; PostgreSQL extensions, owner, and privileges; capacity and backups.
- **Operating system/platform:** supported OS and CPU architecture; file descriptor limits; process user permissions; filesystem and container memory/storage constraints.

These three layers are interconnected. For instance, Nexus 3.71+ drops support for both OrientDB and Java 8/11; leaving OrientDB therefore requires migrating the database before changing runtimes in Sonatype's prescribed sequence. Nexus 3.87+ defaults to bundled Java 21 in official installers/images; when switching to the new runtime, the old Java truststore is not automatically reused.

After this lesson, learners will be able to:

1. Build a compatibility inventory for source and target Nexus.
2. Select the right Java runtime based on database and Nexus version.
3. Distinguish bundled Java from external/system Java.
4. Determine the path when using OrientDB, H2, or PostgreSQL.
5. Check PostgreSQL version, `pg_trgm`, owner, and schema permissions.
6. Check OS, CPU architecture, service accounts, file descriptors, and filesystems.
7. Identify breaking changes involving Java truststore, Jetty, S3 SDK, and metadata tasks.
8. Perform rehearsal, backup, cutover, and post-upgrade validation with clear criteria.

Version details in this lesson are cross-checked against current Sonatype documentation as of November 30, 2026. Before every change, re-check the Java Compatibility Matrix, Upgrade Paths, and release notes for your exact target release.

## 2. Build a Compatibility Inventory Before Choosing a Target

Do not start by downloading a new installer. First record the current state:

| Category | Information to Collect | Verification Source |
| --- | --- | --- |
| Nexus | Full version, build, edition, deployment type | About/System Information, release record |
| Java | Java vendor/version, bundled vs. external JVM, JVM flags | Startup log, process command, runtime settings |
| Database | OrientDB/H2/PostgreSQL, version, schema, database size | Data Store settings, database config, DBA |
| PostgreSQL | Server version, `pg_trgm`, owner, schema/`search_path`, TLS | PostgreSQL catalog/config and DBA |
| OS | Distribution/name, release, kernel, package/runtime dependencies | OS inventory |
| CPU | x86-64 or ARM64, virtualized/containerized | Host/node metadata |
| Process | Service user, shell, UID/GID, ulimit/file descriptors | Service manager/OS |
| Storage | Data directory, blob stores, filesystem/mount, free bytes/inodes | OS/storage console |
| Network/TLS | Proxy, LDAP, SAML, remote registries, certificates/keystores | Nexus/IdP/proxy config |
| Extensions | Plugins, scripts, custom Jetty files, JVM options | Change inventory |
| Integrations | CI clients, REST API consumers, monitoring/exporters | Integration catalog |

Record both the component owner and the compatibility verifier. An inventory table must show **current state**, **target state**, **evidence**, **action required**, and **owner**; avoid vague entries like "newer Java" or "PostgreSQL installed."

### 2.1. Finding the Java Actually Used by Nexus

Running `java -version` in a shell may return a different Java than the one used by the Nexus service. Nexus might run the Java bundled in the distribution or be overridden by external JVM variables/configurations.

Linux, inspect the process and startup log:

```bash
ps -ef | grep '[j]ava'
jcmd -l
grep -iE 'java home|java version|jdk|jre' /path/to/nexus-data/log/nexus.log
```

Windows PowerShell, inspect the process command line:

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.Name -match '^java(w)?\.exe$' } |
  Select-Object ProcessId, ExecutablePath, CommandLine
```

Data directory paths and execution permissions depend on the deployment. These commands are inventory examples and do not alter the service.

### 2.2. Confirm the Database; Do Not Infer from File Names

For Nexus Repository 3 using H2/PostgreSQL, the new data store configuration can be enabled via `nexus.datastore.enabled=true` in `nexus.properties`. PostgreSQL also has its own JDBC URL/config. For legacy instances using OrientDB, inspect database status from configuration and logs. Do not infer the database merely from `db` directory size or file presence.

Do not toggle database flags just to "try" starting the target. Switching databases has a dedicated procedure that must be completed while Nexus is stopped and with valid backups.

## 3. Java Runtime Compatibility Matrix

Per Sonatype's Java Runtime Compatibility Matrix:

| Database / Nexus version | Java 8 | Java 11 | Java 17 | Java 21 |
| --- | --- | --- | --- | --- |
| Nexus on OrientDB | 3.0.0–3.70.x | 3.67.0–3.70.x | Not supported | Not supported |
| Nexus on H2/PostgreSQL | 3.31.0–3.70.x | 3.67.0–3.70.x | 3.69.0–3.86.x | 3.87.0 and later |

This is the external/system Java matrix. For official installers and images from Nexus 3.87.0 onward, Sonatype bundles Java 21; normally there is no need to install or upgrade system Java separately for the Nexus process. If `APP_JAVA_HOME` or `INSTALL4J_JAVA_HOME_OVERRIDE` is set, a custom JVM is used, or a startup wrapper replaces the runtime, verify which external Java is actually selected.

### 3.1. Version Boundaries to Remember

- Nexus 3.70.x is the final release line supporting OrientDB.
- Nexus 3.70.x is the final release line still supporting Java 8 and Java 11.
- Nexus 3.71.0 and later do not support OrientDB, Java 8, or Java 11.
- Nexus 3.69.0 is the first milestone supporting Java 17 for H2/PostgreSQL and includes the H2 SQL export task required in the legacy H2 upgrade path.
- Nexus 3.87.0 and later use Java 21 via the default official package and bundled runtime.

Consequently, an OrientDB instance on Java 8/11 cannot jump straight to Nexus 3.87+ by swapping the application directory. You must upgrade the source to an appropriate intermediate version, migrate the database, then switch the runtime and continue upgrading per Sonatype documentation.

### 3.2. Bundled Java vs. External Java

| Deployment Method | What to Check |
| --- | --- |
| Official installer/image from 3.87+ | Confirm service uses bundled Java 21; no need to upgrade system Java alone unless overridden |
| Older distributions | Identify external Java against the matrix for the exact Nexus version |
| External JVM override | Check path, vendor, version, architecture, and flags |
| Custom JVM options | Compare `nexus.vmoptions` against new file; remove flags no longer valid |
| JVM agents/providers | Verify agents, monitoring, crypto providers, and TLS behavior with target Java |

Metrics exported by the JVM via the Metrics API/Prometheus can change between Java versions. After upgrading the runtime, check dashboards, queries, and alerts to avoid misinterpreting metric name/type changes.

### 3.3. Java Truststore When Upgrading to 3.87+

Nexus 3.87.x and later use bundled Java 21. The default Java truststore from a previous installation is not automatically reused. If you imported internal CAs into the old Java truststore to access:

- Maven/npm/Docker remote proxies over HTTPS.
- LDAP/LDAPS.
- SAML/IdP or internal HTTPS endpoints.
- SMTP/API/backends with private certificate chains.

you must reconfigure the certificates in the new runtime or supply an appropriate truststore per Sonatype recommendations. Before cutover, list trusted CAs/aliases/endpoints; after upgrading, test TLS handshakes to every dependency. Do not blindly copy the entire old truststore, as it may carry over CAs that should no longer be trusted.

## 4. Database Compatibility and Migration Paths

Nexus Repository currently supports embedded H2 and external PostgreSQL databases. OrientDB is a legacy database whose support ended after the 3.70.x line. Database choice affects upgrade path, deployment scale, backups, and availability.

### 4.1. H2

H2 fits small workloads within current Sonatype limits; H2 deployments are not supported for container-based deployments per System Requirements. Sonatype states embedded H2 limits of up to 200,000 requests/day or 100,000 components; workloads exceeding these limits are unsupported.

H2 changed major versions in the Nexus 3.70/3.71 upgrade path:

- Earlier Nexus releases used H2 1.x.
- Nexus 3.70 onward requires H2 2.x.
- For legacy H2, you must export SQL in Nexus 3.69.0 before upgrading and import using the supported procedure.
- Importing an upgraded H2 database is only supported in Nexus 3.70.0–3.87.1; the import must be completed before upgrading beyond this milestone.

Do not leave sensitive SQL export files or backup ZIPs in broadly readable locations. Sonatype documentation requires deleting temporary migration/backup files after verification is complete per procedure, while retaining active database files.

### 4.2. PostgreSQL

Sonatype recommends external PostgreSQL for production-scale deployments. Verify:

- The PostgreSQL server is on a version still supported by the PostgreSQL community.
- Nexus and PostgreSQL have a low-latency connection; if using a cloud DB, the Nexus node should be in the same region.
- The Nexus database user is the owner of the database; upgrades/schema changes require owner privileges.
- The `pg_trgm` module is installed prior to upgrade; missing this module can cause upgrades to fail.
- Schema, `CREATE`/`USAGE` permissions, and `search_path` are configured properly if using a dedicated schema.
- TLS, connection pooling, backup/PITR, and restore rehearsals have been confirmed by the DBA.

Nexus does not support active/active PostgreSQL clusters. The two-node model in Sonatype's sizing reference is a writer and a read node for faster failover/backup, not two active/active writers.

### 4.3. OrientDB

OrientDB is only supported up to Nexus 3.70.x. High-level sequence:

1. Keep Java 8 or 11 runtime during the OrientDB phase.
2. Upgrade the OrientDB instance to a suitable 3.70.x version, typically 3.70.5 per the migration guide.
3. Stop Nexus and create/verify full backups.
4. Select the appropriate migrator (Database Migrator or Instance Migrator) based on target/deployment.
5. Migrate to H2 or PostgreSQL per entitlement and target version.
6. Verify the new database and complete post-migration tasks.
7. Switch Java to the runtime supported by the target.
8. Continue upgrading Nexus along the normal upgrade path.

Sonatype specifies that Community Edition must move from OrientDB to H2 first; migrating to PostgreSQL is only available after upgrading to a supported release (3.77.x or later per current guidance). Pro can migrate directly to PostgreSQL in supported workflows. Verify instance entitlements before scheduling.

### 4.4. Database Decision Summary

| Current database | Target | Primary Path | Risks to Check |
| --- | --- | --- | --- |
| OrientDB | H2 | Upgrade to 3.70.x → backup/export → migrator → H2 → target Java → upgrade | Java 8/11 used only during OrientDB phase; do not go to 3.71+ while still on OrientDB |
| OrientDB | PostgreSQL | Upgrade to 3.70.x → Pro entitlement/migrator → PostgreSQL → target Java → upgrade | License, PostgreSQL owner/schema/`pg_trgm`, migrator resources |
| H2 1.x | H2 2.x | Nexus 3.69 export SQL → Java 17 if needed → 3.70–3.87.1 import → verify → upgrade | Import window ends at 3.87.1 |
| H2 | PostgreSQL | Backup H2 → stop Nexus → Database Migrator → PostgreSQL → post-migration tasks | Migrator RAM/disk, schema, owner, `pg_trgm` |
| PostgreSQL | PostgreSQL | Verified backup/PITR → normal Nexus upgrade → schema upgrade | Java matrix, `pg_trgm`, ownership, DB support |

## 5. PostgreSQL Requirements and Compatibility

### 5.1. Checking PostgreSQL Version

Sonatype requires a PostgreSQL version still supported by the PostgreSQL project. Do not keep an end-of-life version just because an older Nexus happened to run on it. Verify compatibility with the target Nexus and DBA version policies.

Example inventory SQL:

```sql
SELECT version();
SHOW server_version;
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'pg_trgm';
```

Run queries against the right database/schema with DBA permissions; inspection queries do not substitute for installing the extension if missing.

### 5.2. Confirming `pg_trgm`

Nexus Repository 3 on PostgreSQL requires `pg_trgm`. On some Linux distributions, this extension is not installed by default. If missing, migration/upgrade can fail during schema/index operations.

The DBA must:

1. Verify the extension is available in the PostgreSQL installation.
2. Create the extension in the Nexus database with appropriate privileges.
3. Confirm the owner and schema containing the extension.
4. Run an upgrade rehearsal to catch permission/index errors before production.

Illustrative SQL command, run only after DBA approval:

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

### 5.3. Database Owner and Schema

The Nexus database user must be the owner of the database per System Requirements because upgrades and schema changes require owner privileges. If the DBA creates a dedicated schema:

```sql
CREATE SCHEMA nexus AUTHORIZATION nexus_user;
GRANT USAGE, CREATE ON SCHEMA nexus TO nexus_user;
ALTER ROLE nexus_user SET search_path TO nexus;
```

This is an example for the DBA to adapt to actual naming, roles, and permissions. Do not use a superuser as Nexus's runtime credential unnecessarily. Distinguish administrative privileges used during provisioning from long-term service account credentials.

## 6. Checking Operating System, CPU Architecture, and Process Limits

### 6.1. Supported Operating Systems

Current Sonatype System Requirements list:

- Linux.
- Windows.
- macOS.

Sonatype does not test or support other operating systems. The fact that a Linux distribution can run Java does not prove that the distribution/version is supported by Sonatype. Record the exact OS name/release/kernel and verify against published packages/deployment methods.

### 6.2. CPU Architecture

Current Download documentation lists:

| OS | Listed Architectures |
| --- | --- |
| Linux | x86-64 and AArch64 (ARM64) |
| macOS | x86-64 and AArch64/Apple silicon |
| Windows | x86-64 |

Check binary/image and host node architectures. Do not run an x86-64 distribution on ARM via emulation and treat it as a supported configuration unless confirmed by documentation.

### 6.3. Dedicated Process User and Not Running as Root

Sonatype recommends a dedicated operating system account for each process and that Nexus Repository must not run as root. The user running Nexus must have a valid shell and required permissions on the installation/data directories.

Checks:

Linux:

```bash
id nexus
getent passwd nexus
ulimit -n
ulimit -u
findmnt /nexus-data
df -h /nexus-data
df -i /nexus-data
```

Windows PowerShell:

```powershell
Get-CimInstance Win32_Service |
  Where-Object { $_.Name -match 'nexus' } |
  Select-Object Name, StartName, State, PathName
```

Paths and service names are examples. Verify the actual process user; do not recursively change owners/ACLs in production without a change plan.

### 6.4. File Descriptor Limits

Nexus uses more file handles than default Linux/macOS limits. Some container platforms like Amazon ECS may override container default limits. Exhausting file descriptors can prevent repositories from opening files/sockets and risks data impact.

Before upgrading:

- Read the open-files limit of the actual user/service.
- Check container ulimits and PID limits if containerized.
- Cross-check against Sonatype's Adjusting the File Handle Limits guidance.
- Confirm limits after service restart, not just in an admin's login shell.

### 6.5. Disk and Filesystem

Sonatype requires at least 4 GB of available disk space at all times; if lower, the database may switch to read-only. Beyond the application directory, account for the data directory, database, blob stores, logs, temp files, and backup/migration workspaces.

Distinguish:

- Embedded data/databases need responsive storage, preferring local disk.
- Blob storage needs high capacity and latency appropriate to workload.
- Backup/migrator requires dedicated temporary space, which can be multiple times larger than the database directory.
- Account for inodes, read-only mounts, quotas, and object-store lifecycles.

Do not place backups and active data on the same small filesystem and assume you have an independent recovery path.

## 7. Platform Changes That May Impact Integrations

### 7.1. S3-Compatible Blob Stores from Nexus 3.87.x

From Nexus 3.87.x onward, the AWS SDK for S3 blob stores switches from SDK for Java 1.x to 2.x. This change is especially important for non-AWS S3-compatible storage (Ceph, MinIO, or other compatible services). Before upgrading:

- Confirm endpoint/service compatibility with AWS SDK for Java 2.x.
- Check path-style/virtual-hosted-style, signing, region, and TLS.
- Check custom endpoints, proxies, credentials, and bucket policies.
- Rehearse upload/download/delete/compact on a test bucket.
- Record SDK/client versions and compatibility evidence from the storage vendor.

Do not assume compatibility simply because a storage product claims to be S3-compatible. The newer SDK version may send requests or handle errors differently from the older SDK.

### 7.2. Jetty and Custom Configurations

Nexus 3.78.0 removes the `jetty-rewrite` module ahead of moving to Jetty 12. If the instance has custom Jetty edits outside official support, review `etc/jetty` files and custom rewrite rules before upgrading. Identify the owner and purpose of each change; test reverse proxy/context path/TLS/redirects in staging.

Compare old configuration files against the new distribution; do not copy the entire old `etc` directory over the new version. Retain supported settings, ports, paths, and JVM options per target version documentation.

### 7.3. Certificates and Integrations

For target 3.87+:

- Reimport/rehydrate organization-trusted CAs into the bundled Java 21 runtime per guidance.
- Test proxy repository fetches over HTTPS.
- Test LDAP/LDAPS binds and group lookups.
- Test SAML/OIDC redirects, callbacks, and certificate chains.
- Test outbound webhooks, SMTP, or TLS-using integrations if present.
- Check client certificates and custom truststore paths.

Nexus may start successfully while proxy repositories fail to fetch due to a missing CA. This is why validation must cover integrations rather than stopping at an HTTP 200 from the UI.

### 7.4. Metadata and Post-Upgrade Tasks

Certain upgrade milestones require running metadata rebuild tasks:

| Target Milestone | What to Check |
| --- | --- |
| 3.41+ | Rebuild PyPI metadata per upgrade guidance |
| 3.48+ | Rebuild APT, Helm, and YUM metadata for each respective repository |
| 3.85+ | Run Repair – Rebuild repository search; search may be incomplete/inaccurate until finished |

Check the full upgrade path from source version to target; multiple milestones may apply. Create a per-repository task list and log results; do not run unrelated repair tasks.

## 8. Building an Organizational Compatibility Matrix

A good table must show current conditions and target changes:

| Component | Current | Target | Compatible? | Action Required | Owner/Evidence |
| --- | --- | --- | --- | --- | --- |
| Nexus | 3.70.x | 3.90.x | Conditional | Choose migration/upgrade path | Platform |
| Database | OrientDB | PostgreSQL | Not directly | Migrator, `pg_trgm`, owner/schema | DBA |
| Java | 11 | Bundled 21 | Conditional | Switch after leaving OrientDB | Platform |
| OS | Linux x86-64 | Linux x86-64 | Same architecture | Verify release, limits, mounts | Infra |
| Blob store | S3-compatible SDK v1 | SDK v2 | Unverified | Vendor test matrix | Storage |
| TLS trust | Custom Java cacerts | Bundled Java 21 trust | Not inherited | Reimport CAs and test endpoints | Security |
| Custom Jetty | Rewrite module | Jetty 12 | Breaking change | Review/remove unsupported config | Platform |
| Search index | Existing | New target | Mandatory task if target ≥3.85 | Rebuild repository search | Repository owner |

From every "No" or "Conditional" cell, create an action with an owner, deadline, and evidence. Do not mark green simply because an OS/Java version is "newer"; a new version is valid only when listed in the compatibility matrix for that exact target.

## 9. Selecting the Upgrade Path by Current Database

### 9.1. Decision Tree

```mermaid
flowchart TD
    A["Inventory Nexus, Java, DB, OS"] --> B{"Current DB?"}
    B -- "OrientDB" --> C["Remain on supported 3.70.x path"]
    C --> D["Backup and migrate to H2 or PostgreSQL"]
    D --> E["Verify migration; then move to supported Java"]
    B -- "H2 1.x" --> F["Reach 3.69 export checkpoint"]
    F --> G["Export SQL and follow supported H2 import window"]
    G --> H["Verify H2 2.x or plan PostgreSQL migration"]
    B -- "H2 2.x" --> I["Review H2 workload limits and target requirements"]
    B -- "PostgreSQL" --> J["Check server support, pg_trgm, owner/schema"]
    E --> K["Follow normal Nexus upgrade path"]
    H --> K
    I --> K
    J --> K
    K --> L["Pre-upgrade backup, install target, validate"]
```

The diagram is a decision aid, not a substitute for detailed migration instructions. Target version, edition/license, and deployment destination dictate the exact migrator/tool.

### 9.2. H2 Database Export/Import Checkpoint

The legacy embedded H2 upgrade path has mandatory checkpoints:

1. Upgrade the instance to Nexus 3.69.0 to gain the Export SQL database to script task.
2. Run the export and verify the `nexus-<timestamp>.sql` file in the database directory.
3. Protect the export file; restrict repository writes during cutover to avoid changes absent from the snapshot.
4. Switch Java along the upgrade path if needed.
5. Upgrade to a release within the supported H2 import window (3.70.0–3.87.1).
6. Verify database import completion, Nexus startup, and repository functionality.
7. Complete the import before upgrading beyond 3.87.1.

Do not skip the export checkpoint because an H2 1.x file is not directly compatible with H2 2.x.

### 9.3. Migrator Prerequisites

Sonatype's Database Migrator documentation specifies key prerequisites:

- Runs on OpenJDK; the migrator does not support Oracle JDK.
- Migrating from OrientDB requires Java 8 or 11 during the 3.70.x migrator step because OrientDB does not support Java 17+.
- The migrator requires at least 16 GB of available RAM.
- Requires temporary disk space roughly three times the database directory size and a minimum of 10 GB; `data-dir/db` and temp directories must have sufficient room for backup/extraction.
- For PostgreSQL targets, schema and user permissions must be provisioned beforehand.
- Nexus must be shut down while running database migration.

These are requirements specific to the migrator and should not be generalized to Nexus runtime sizing. Measure actual size before rehearsal; large databases may need more resources than the minimums.

### 9.4. Recovery Rules

Database migration is one-way and non-destructive to the source database per Sonatype documentation; however, the migrator does not support migrating back from H2/PostgreSQL to OrientDB. Running the migrator again may overwrite data in the target database.

Therefore:

- Keep the source database intact alongside independent backups.
- Do not let the migrator write into a target database containing data you need to keep.
- Do not re-run migration "to test" without restoring the target first.
- If you must go back, recover the source instance from backup/snapshot per the runbook.
- Prove restore works before production cutover.

## 10. Pre-Upgrade, Rehearsal, and Cutover Checklist

### 10.1. Before Rehearsal

1. Record source/target Nexus versions and Java/DB/OS matrix.
2. Read upgrade paths and release notes for every version milestone crossed.
3. Record plugins, scripts, custom configs, JVM flags, TLS/CAs, and integrations.
4. Verify license/edition for database migration.
5. Verify PostgreSQL support, `pg_trgm`, owner/schema, latency, backup/PITR.
6. Verify OS, architecture, file handles, service user, and disk/inodes.
7. Check S3-compatible storage with AWS SDK 2.x if targeting 3.87.x+.
8. Create database, data directory, and blob store backups using a Sonatype-supported model.
9. Test restore in an isolated environment.
10. Prepare target binary/image and SHA/checksum.

### 10.2. Rehearsal

Run the complete procedure on a production-like copy:

- Same source Nexus version/database.
- Same OS/architecture and deployment model.
- Equivalent dataset/metadata.
- Same backup/migrator method.
- Same target Java/Nexus package.
- Same certs, proxies, auth, and blob store integrations in a test environment.

Record durations for backup, migration, startup, index rebuild, and validation; measure estimated downtime rather than promising best-case small-dataset timings.

### 10.3. Cutover

1. Announce maintenance window and freeze configuration/repository changes.
2. Pause replication per upgrade checklist where applicable; upgrade both sides to the same version before resuming.
3. Stop Nexus completely and confirm no processes are writing to the data store/blob stores.
4. Take a final consistent backup/snapshot.
5. Perform database migration if applicable, then replace application package/runtime.
6. Compare `nexus.vmoptions`, `etc` configs, and service scripts against the new distribution.
7. Start the target and monitor startup logs.
8. Run mandatory post-upgrade tasks per version.
9. Verify repository read/write, proxy cache, auth/TLS, REST API, CI clients, and replication.
10. Open traffic incrementally by consumer group; monitor metrics and logs.

### 10.4. Rollback

Sonatype explicitly states that downgrading the Nexus Repository version is not supported; direct downgrades will fail because the data directory has been updated for new configurations/indexes. If the target has issues, recover the instance from synchronized pre-upgrade backups rather than installing the old binary over the new data directory.

The rollback runbook must specify:

- Target Nexus is stopped.
- Database restore/PITR targets the pre-cutover point.
- Data directory/configuration restored from the matching backup pair.
- Blob stores restored or remounted per consistency model.
- Old source version started with a compatible runtime.
- Artifacts, repositories, auth, proxies, and CI consumers verified.
- Decision on how to handle any post-cutover writes if they occurred.

Do not restore the database alone while skipping blob stores or vice versa; metadata and blob content must correspond to the same point in time.

## 11. Post-Upgrade Validation

| Category | Check | PASS When |
| --- | --- | --- |
| Runtime | Nexus version, Java version, JVM flags | Runtime matches target and startup has no fatal errors |
| Database | Connection, schema, `pg_trgm`, owner | Database queries/transactions succeed |
| OS | Service account, file handles, filesystem | Non-root, sufficient limits and disk space |
| UI/API | Login, status, REST API | Admin/consumer access works properly |
| Maven/npm/NuGet/PyPI | Resolve/download/publish to test repo | Metadata and artifacts are valid |
| Docker/OCI | Pull/push manifests/layers | Digest and layer retrieval succeed |
| Proxy | Fetch remote HTTPS | CA/TLS and upstream work |
| LDAP/SAML/OIDC | Authentication/group mapping | Login and role mapping succeed |
| Blob store | Upload/download/delete/compact test | Storage backend compatible and data readable |
| Search | Rebuild task if required by target | Search results complete |
| CI/CD | Pipeline read/publish | Tokens, clients, and URLs compatible |
| Monitoring | Metrics, alerts, logs | Dashboards/alerts receive accurate metrics |
| Backup | Target backup and restore test | Verified recovery point exists |

Do not open full consumer traffic merely because the UI allows login. Run synthetic transactions across critical formats and repositories first.

## 12. Hands-On Exercise: Assessing Compatibility Before Upgrading Nexus

**Lab Context:** The source instance runs Nexus Repository 3.70.x on Linux x86-64, Java 11, OrientDB, and an S3-compatible blob store. The goal is to move to a Nexus release using Java 21 and PostgreSQL. The system has Maven/npm proxies, Docker hosted, LDAP, and an internal CA.

### Execution

1. **Inventory source:** record Nexus build, actual process Java, OrientDB, OS/architecture, service user, JVM flags, blob stores, and integrations.
2. **Check target matrix:** open Java Compatibility Matrix and Upgrade Paths; identify the Java 21 milestone, database, and target package.
3. **Database route:** confirm edition/license and choose OrientDB→PostgreSQL or OrientDB→H2 before PostgreSQL migration on a supported release.
4. **Plan source checkpoint:** upgrade OrientDB to the appropriate 3.70.x patch, keeping Java 8/11 for this step.
5. **Migrator capacity:** measure database directory; prepare at least 16 GB available RAM and sufficient temp disk required by the migrator.
6. **PostgreSQL prep:** choose a supported version, same region/low latency, create database/schema, owner, and `pg_trgm`.
7. **OS review:** confirm Linux distribution, x86-64 package/image, dedicated `nexus` user, valid shell, file descriptor limit, disk/inodes.
8. **Storage compatibility:** verify S3-compatible endpoint with AWS SDK 2.x; test upload, download, and delete in a test bucket.
9. **Java trust review:** export list of internal CAs, LDAP/proxy/SAML endpoints, and prepare trust configuration for bundled Java 21.
10. **Custom config review:** compare `nexus.vmoptions`, Jetty files, service scripts, and custom JVM flags against the target distribution.
11. **Rehearsal:** back up, run the migrator and upgrade on a clone; record timings, logs, warnings, and post-upgrade tasks.
12. **Functional tests:** test Maven/npm/Docker, proxy fetch, LDAP, TLS, search, REST API, CI publish, and metrics.
13. **Rollback drill:** restore database/data/blob stores to pre-migration state and start the source version in an isolated environment.
14. **Approval:** finalize the compatibility matrix with evidence and owners; cut over only after all blockers are resolved.

### Acceptance Form

| Code | PASS Criterion | Evidence |
| --- | --- | --- |
| UP-MAT-01 | Accurate Nexus source/target versions recorded | Version/build inventory |
| UP-MAT-02 | Actual Java and bundled/external runtime identified | Process command/startup evidence |
| UP-MAT-03 | Target Java present in compatibility matrix | Matrix record |
| UP-MAT-04 | Current and target databases identified | DB config/DBA confirmation |
| UP-MAT-05 | OrientDB removed before target 3.71+ | Migration evidence |
| UP-MAT-06 | H2 export/import checkpoint at right versions if applicable | Export/import records |
| UP-MAT-07 | PostgreSQL supported version, `pg_trgm`, and owner/schema pass | DBA evidence |
| UP-MAT-08 | OS and CPU architecture supported | OS/package compatibility |
| UP-MAT-09 | Service user, shell, and file descriptors pass | OS command output |
| UP-MAT-10 | Disk/temp capacity sufficient for migration and backup | Capacity worksheet |
| UP-MAT-11 | Java truststore/CAs tested on target | TLS/LDAP/proxy tests |
| UP-MAT-12 | S3-compatible storage via SDK v2 verified | Storage vendor/test evidence |
| UP-MAT-13 | Custom Jetty/JVM/service config reviewed | Config diff |
| UP-MAT-14 | Backup/restore rehearsal succeeded | Restore report |
| UP-MAT-15 | Cutover/rollback and post-upgrade validation have owners | Approved runbook |

**Self-Check Questions:** Why does Nexus 3.71+ force leaving OrientDB and Java 8/11? What does bundled Java from 3.87 change? Why is the old truststore not automatically inherited? What checkpoint does H2 1.x need before importing into H2 2.x? Why must H2 import finish before moving past 3.87.1? What roles do `pg_trgm` and the database owner play? Why is "Linux OS can run it" not enough to conclude support? How do file descriptor limits affect Nexus? What must be tested on S3-compatible storage when the SDK changes to 2.x? Is binary downgrade a valid rollback?

Learners meet requirements when they can produce an evidence-backed compatibility matrix for Java, database, OS/CPU, storage, and integrations; choose the right migration path; rehearse backup/restore; and explain breaking changes before approving cutover.

## 13. Official References

- [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): pre-upgrade checklist, backup, upgrade, validation, and rollback.
- [Sonatype — Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): version milestones with mandatory procedures.
- [Sonatype — Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): leaving OrientDB, Java 17/21, and H2 migration path.
- [Sonatype — Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-compatibility-matrix.html): Java compatibility by Nexus version and database.
- [Sonatype — Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java and external runtimes.
- [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): migrator prerequisites, database workflows, resources, and recovery.
- [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): OS, architecture, database, file descriptors, memory, and disk.
- [Sonatype — Download](https://help.sonatype.com/en/download.html): distribution platforms and architectures.
