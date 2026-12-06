# Backing Up and Rehearsing Upgrades in an Isolated Environment

## Lesson Objectives

Upgrading Nexus Repository can modify database schemas, search indexes, the Java runtime, Jetty, HTTPS configuration, tasks, and how the application reads metadata. A successful upgrade on a small test machine does not prove production is safe: production may have larger Blob Stores, more repositories, custom Jetty configurations, internal certificates, legacy tasks/plugins, or concurrent traffic. Simply copying the new binary and restarting can cause failures hours later when clients download artifacts, proxies fetch from upstream, cleanup tasks run, or search indexes are queried.

A reliable process starts with an **inventory and upgrade-path review**, followed by creating a restorable copy of production, rehearsing the upgrade in an isolated environment, recording timings and errors, handling mandatory changes, running CI smoke tests, and only then scheduling production cutover. Always keep the source installation and sufficient backups to recover. Nexus Repository does not support downgrades as a standard rollback path; returning to an older version requires restoring the instance from compatible backups. (Sonatype: https://help.sonatype.com/en/upgrade-nexus-repository.html)

This lesson belongs to the **Upgrades and Migration** chapter in the module on operating Sonatype Nexus Repository for managing and distributing artifacts across build/release pipelines. After this lesson, you will be able to:

- Distinguish a Nexus version upgrade from a database migration, a Nexus 2-to-3 migration, and a deployment topology change.
- Identify source version, target, database engine, Java runtime, edition, and mandatory upgrade paths.
- Read release notes, known issues, and compatibility details before selecting a target.
- Back up the database, Blob Stores, Node ID, configuration, and certificates at the same recovery point.
- Create an isolated environment from production backups without writing data to production Blob Stores.
- Execute an upgrade rehearsal, measure timings, and log all discrepancies.
- Handle milestones 3.70/3.71, 3.78, 3.81, 3.85, and 3.87 per Sonatype documentation.
- Distinguish H2 database export/import from PostgreSQL backup/PITR.
- Upgrade HA using rolling upgrades when edition/topology qualify.
- Perform cutover, post-upgrade validation, and restore-based rollback.
- Build a production runbook with owners, approvals, communication, and change evidence.

> **Scope:** Nexus Repository 3 Self-Hosted, H2/PostgreSQL, single-node and HA. This lesson does not treat every upgrade as a simple one-step swap; version thresholds carry specific requirements. Check Upgrade Paths and release notes at the time of deployment. The Self-Hosted release notes page at the time of writing lists 3.98.3 released on 2026-11-19; this is a documentation snapshot as of 2026-11-30, not an endorsement that this target fits every instance. (https://help.sonatype.com/en/nexus-repository-2026-release-notes.html)

## 1. Distinguishing Upgrades from Migrations

The following changes are related but follow different procedures:

| Change Type | Example | Primary Work |
|---|---|---|
| **Version upgrade** | Nexus 3.96 to 3.98 | Review release notes, back up, swap binary/runtime, handle mandatory schemas/tasks |
| **Database migration** | H2 to PostgreSQL | Run Database Migrator per prerequisites, prepare DB/schema, rebuild metadata/indexes |
| **Legacy database migration** | OrientDB to PostgreSQL/H2 | Follow 3.70.x line and matching migrator prior to version 3.71+ |
| **Nexus 2 → Nexus 3 migration** | Nexus 2 Pro to Nexus 3 | Upgrade Wizard or migrator workflow per supported version |
| **Infrastructure migration** | VM to Kubernetes, filesystem to S3 | Move data/config/secrets/network, test storage, and cut over |
| **HA topology change** | Single node to cluster | Design PostgreSQL, shared/replicated Blob Store, licensing, and operator |

Do not combine multiple major changes at once without good reason. Changing the database, migrating Blob Stores, upgrading Nexus, changing Java, and moving from VMs to Kubernetes simultaneously multiplies variables and makes root-cause analysis hard if restore fails. You can run a multi-phase program where each phase has its own backup/acceptance gate.

### 1.1. Version Upgrade Is Not Restore

Upgrading changes the installation/runtime and may update database schemas or indexes. Restoring recovers a pre-incident recovery point. Because downgrades are not supported, rolling back after schemas or data have been upgraded normally means restoring the entire instance from backup, not just swapping the old binary back.

### 1.2. Database Migration Is Not Just Changing a Connection String

Database Migrator transfers data across engines that differ in search, cleanup, and metadata handling. Sonatype requires testing migration from production backups, checking unsupported formats/plugins, and running post-migration tasks. Do not change the JDBC URL before running migration as documented. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

## 2. Identifying Source and Target Before Starting

### 2.1. Gathering Inventory

Record at minimum:

| Item | Information to Collect |
|---|---|
| Nexus version | Full version/build and edition/license |
| Database | H2, PostgreSQL, or legacy OrientDB; version and size |
| Java runtime | Bundled or external JVM; version and overrides |
| Deployment | Archive install, service, container, Kubernetes, HA |
| Blob Store | File/object store, name, path/bucket, capacity |
| Repositories | Hosted/proxy/group, format, online status, member order |
| Security | Users/roles/realms, LDAP/SAML, certificates, truststore |
| Customization | Jetty XML, `nexus.vmoptions`, Logback, scripts/plugins |
| Integrations | CI agents, Maven/Gradle/npm/Docker, reverse proxy, replication |
| Tasks | Schedules, custom tasks, cleanup/compact, import/export |
| Operations | RPO/RTO, request rate, peak hours, maintenance window |

Inventory needs owners and evidence sources: UI/exports, REST API, config files, PostgreSQL DBA, infrastructure manifests, or runbooks. Do not infer the database engine from installation directory names.

### 2.2. Identifying the Database

In the Nexus UI, check Data Store/Database information per version, or obtain runtime/configuration details from the administrator. If uncertain, pause upgrade path selection and verify first. The legacy OrientDB line has entirely different constraints from H2/PostgreSQL.

### 2.3. Confirming the Source Version Is Still Supported

Not every source version can jump directly to the target. Some releases require intermediate upgrades or mandatory migrations. Sonatype publishes an Upgrade Paths table organized by version thresholds. Write out a concrete path, for example:

~~~text
Source Nexus: 3.70.x + H2
Target candidate: 3.98.x
Path review:
  1. Confirm exact 3.70 patch and Java runtime
  2. Read all upgrade thresholds crossed
  3. Check H2 database migration requirements
  4. Check required intermediate/export/import workflow
  5. Rehearse each step using isolated production copy
~~~

This example only illustrates how to write a plan. Do not use this path as execution instructions without verifying your source patch, H2 state, and current Upgrade Paths.

## 3. Reading Release Notes and Upgrade Paths

### 3.1. Always Read Release Notes at Every Threshold

Before downloading the target:

1. Open Nexus Repository Upgrade Paths.
2. Identify every threshold between source and target.
3. Open the release notes for each intermediate version/target.
4. Read Known Issues & Upgrade Guidance.
5. Record breaking changes, manual tasks, and config migrations.
6. Verify edition/license and supported database/Java.
7. Lock in the target build after review.

Do not read only the final target's release notes if your upgrade path crosses thresholds with dedicated requirements.

### 3.2. Key Thresholds

At the time of writing, the Upgrade Paths documentation highlights these milestones:

| Target Threshold | What Must Be Checked |
|---|---|
| 3.71.0+ | OrientDB, Java 8, and Java 11 no longer supported; legacy H2 requires export/import procedure |
| 3.78.0+ | Jetty rewrite module removed; review custom Jetty configurations |
| 3.81.0+ | Jetty 9 to Jetty 12; review HTTPS Jetty config, custom request logs, and metric names |
| 3.83.0+ | Expanded Docker Firewall support; check Audit and Quarantine on older Docker repos and pull impact |
| 3.85.0+ | Manually run the Repair – Rebuild repository search task after upgrade |
| 3.87.0+ | Bundled Java 21; old Java default truststore is not automatically reused |

Source: Sonatype Nexus Repository Upgrade Paths. Thresholds do not replace the release notes of your exact target. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 3.3. OrientDB and Version 3.71

Nexus 3.70.x is the final line supporting embedded OrientDB. Before upgrading to 3.71.0 or newer, instances using OrientDB must migrate to H2 or PostgreSQL using a supported migrator. Java 8/11 support is also removed from 3.71.0; Java selection depends on the migration process. (https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html)

### 3.4. H2 Prior to 3.69 and H2 1.x

If embedded H2 is from a version prior to 3.69, documentation requires upgrading first to 3.69, running the Export SQL database to script task, and then going through the compatible H2 import path. Current Upgrade Paths documentation notes this upgraded import is only supported on targets 3.70.0–3.87.1 and must be completed before going beyond that range. This is critical for older systems; do not skip or shortcut steps just because the newest target bundles Java. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 3.5. Bundled Java 21 from 3.87

Nexus 3.87.x and later use bundled Java 21 in official installers/images by default. Most instances do not need a system Java upgrade unless overridden by an external JVM. However, the old Java's default truststore is not reused; previously added internal certificates (proxy, LDAP, SAML) must be reconfigured or supplied to the new runtime. Also check service variables `APP_JAVA_HOME` and `INSTALL4J_JAVA_HOME_OVERRIDE`. (https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html)

## 4. Preparing the Isolated Environment

### 4.1. Purpose of an Isolated Rehearsal

The rehearsal environment must reproduce production conditions that affect upgrading:

- Same source version, edition, and database engine.
- Copies of the database and Blob Stores from the same recovery point.
- Similar repository count/formats/size as production.
- Same Java, Jetty, certificates, reverse proxy, and storage configurations.
- Same necessary plugins/custom tasks.
- Test network substituting upstreams/IdP and preventing writes to production endpoints.
- Dedicated DNS/hostname and dedicated CI test runners.

Do not simply spin up a fresh Nexus and install the new version; that tests a clean install, not migrating/upgrading legacy data.

### 4.2. Never Connect the Rehearsal Copy to Production Data

A backup can carry Blob Store configurations pointing to production S3/buckets. If you clone the database while keeping production credentials/paths, cleanup, upload, delete, or repair tasks could impact live data. Before starting rehearsal:

1. Isolate the network from production.
2. Replace or disable production credentials.
3. Inspect all Blob Store paths/buckets.
4. Disable replication and outbound integrations.
5. Block writes to production IdP/LDAP if not required for testing.
6. Replace SMTP/webhook/CI callback endpoints with test sinks.
7. Apply a banner/hostname clearly marking it as a test environment.

Sonatype warns that a backup instance connected to a production cloud Blob Store can still affect production data; migration may skip artifacts if the source database references missing files. Control Blob Store references before testing. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

### 4.3. Rehearsal Topology

~~~mermaid
flowchart TD
    Prod["Production Nexus"] --> Backup["Consistent DB + Blob + config backup"]
    Backup --> Clone["Restore to isolated environment"]
    Clone --> Guard["Replace endpoints, secrets, storage and integrations"]
    Guard --> Upgrade["Apply target version / migration steps"]
    Upgrade --> Tasks["Run required post-upgrade tasks"]
    Tasks --> CI["CI smoke tests and repository checks"]
    CI --> Report["Duration, errors, capacity and go/no-go"]
    Report --> Decision{"All gates pass?"}
    Decision -->|No| Fix["Adjust plan and repeat rehearsal"]
    Fix --> Upgrade
    Decision -->|Yes| Plan["Approve production cutover plan"]
~~~

### 4.4. Sensitive Data and Access Control

Production clones still contain metadata on users, tokens, URLs, and internal packages. Encrypt backups, restrict access, rotate credentials, and purge rehearsal environments per retention rules. Do not grant developers/contractors access to a clone merely because it is non-production.

## 5. Backing Up Before Rehearsal and Production Upgrade

### 5.1. Backup Must Cover All Components

Backup scope:

- H2 database files or native PostgreSQL/PITR backup.
- All Blob Stores (file or object storage).
- Node ID in `$data-dir/keystores/node/`.
- Required configuration/keystores/certificates.
- Nexus version, Java, edition, service scripts, and runtime overrides.
- Repository configuration, external endpoints, and network settings.
- Backup manifest, checksums, timestamp, and operator.

Database and Blob Stores must correspond to the same recovery point. If restored out of sync, the database may point to missing blobs, or blobs may exist without metadata.

### 5.2. PostgreSQL

Before upgrading a PostgreSQL-backed deployment, Sonatype mandates backing up PostgreSQL or ensuring PITR is configured and verified. The data directory is updated with configuration/indexing changes; downgrades are unsupported and require restoring the instance from backup. If choosing PITR, you must have proof of a restore point and functioning WAL chain, not just enabled configuration. (https://help.sonatype.com/en/upgrade-nexus-repository.html)

### 5.3. H2

Use the H2 backup task or an offline backup matching the source/target path. For older H2 versions requiring Export SQL database to script, retain both the SQL export and backup files per workflow. Do not copy a database file while Nexus is writing, and do not mix files from different timestamps.

### 5.4. Testing Backups Before Use

- Verify archive/checksums.
- Restore into a disposable environment.
- Start Nexus and inspect repository browsing.
- Download several representative Maven/Raw/Docker/npm artifacts.
- Compare checksums against the manifest.
- Verify users/roles/certificates and Blob Stores.
- Record actual restore RTO.

A backup that has never been restored is insufficient as a rollback plan.

## 6. Reviewing Configurations and Customizations Before Upgrading

### 6.1. Comparing Installation Files

Sonatype requires comparing `bin/nexus.vmoptions` against the current version because it holds temp paths and JVM memory; checking SSL keystore locations in `etc/jetty/jetty-https.xml`; reviewing manually edited files under `etc`; and porting relevant changes into the new installation. Do not copy the entire old `etc` directory over the new `etc`, as default files and schemas may have changed. (https://help.sonatype.com/en/upgrade-nexus-repository.html)

| File/Setting | Why Review It | How to Handle |
|---|---|---|
| `bin/nexus.vmoptions` | Heap, temp, JVM settings | Diff each option against the new version |
| `etc/jetty/jetty-https.xml` | HTTPS keystore/ciphers/TLS | Verify schema for the Jetty version |
| Custom Jetty XML | Connectors/rewrites/request logs | Port to supported configs for the new Jetty |
| `etc/logback` overrides | Loggers/appenders/audit | Validate compatible classes/appenders |
| JVM env overrides | External Java/truststore | Verify which runtime will be chosen |
| `nexus.properties`/database config | Data path, DB URL, storage config | Keep accurate environment-specific values |
| Service scripts/systemd | Install path, user, limits | Point to new binary, keep correct user/permissions |
| Reverse proxy/Ingress | Routing, TLS, request limits | Smoke test large uploads/downloads |

### 6.2. Jetty 12 from 3.81

If Nexus serves HTTPS directly, has custom Jetty configs, or uses custom request logs, re-verify configurations for Jetty 12. Legacy Jetty metric names changed; update dashboards/alerts if using older Dropwizard metrics. The Jetty rewrite module was removed in 3.78; unofficial custom rewrites must be reviewed separately. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 6.3. Java 21 and Truststore

If upgrading to 3.87+:

- Identify whether Nexus uses bundled Java or external Java.
- Check proxy repository CAs, LDAP/SAML CAs, and internal certificates.
- Re-import/reconfigure CAs into the truststore used by the new runtime.
- Check that service scripts do not force an older Java via environment overrides.
- Confirm plugins/integrations support the target runtime.

Do not assume pre-upgrade `cacerts` automatically carries over to Java 21. Test outbound HTTPS, LDAP/SAML, and inbound HTTPS before production cutover. (https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html)

## 7. Executing Upgrade Rehearsal in the Isolated Environment

### 7.1. Before Starting the Target

1. Record source version/build, database, and Blob Store IDs.
2. Confirm rehearsal uses isolated cloned storage.
3. Confirm source backups are restorable.
4. Block production traffic and outbound writes.
5. Verify target installer checksum/signature from official download channels.
6. Install the new binary into a separate installation directory.
7. Port reviewed configurations into the target's corresponding files.
8. Check service user, file permissions, temp path, data path, and ports.

Do not overwrite the old installation before rehearsal succeeds. Using versioned paths enables comparison and preserves the source installation intact.

### 7.2. Stop and Start

~~~text
1. Stop Nexus source service completely
2. Preserve source installation and data/backup
3. Point service to the new installation scripts
4. Start target Nexus against the intended data copy
5. Watch startup and migration/index logs
6. Wait until the application reports ready
~~~

Never start two Nexus instances concurrently connected to the same data directory or writable Blob Store. Never open load balancer traffic while migration/schema/index tasks are unfinished.

### 7.3. Monitoring Startup

Check `nexus.log` and service logs:

- Database connection/schema migration.
- Blob Store mount/read/write.
- Repository configuration loading.
- Search/browse index rebuilds.
- Certificates/truststore.
- Plugin initialization.
- Task startup.
- Jetty connectors and port binding.
- Errors regarding file permissions, disk/temp space, and database.

An accessible UI login page does not mean migration is over. Wait for tasks/indexes to complete and watch logs until steady state.

### 7.4. Measuring Duration

| Phase | Start/End Time |
|---|---|
| Stop source/backup freeze | T0–T1 |
| Data/database startup or migration | T1–T2 |
| Schema/index rebuild | T2–T3 |
| Repository/task validation | T3–T4 |
| CI smoke tests | T4–T5 |
| Total maintenance window | T0–T5 |

Clone timings may differ from production due to storage throughput, database size, and network. Use production-like capacity to estimate downtime.

## 8. Mandatory Post-Upgrade Tasks for Certain Versions

### 8.1. Repository Search After 3.85

When upgrading to 3.85.0 or newer, Sonatype requires manually running the **Repair – Rebuild repository search** task. Search results may be incomplete or inaccurate until the task completes. Add this task to your checklist and wait for task success before opening search-dependent traffic. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 8.2. Apt, Helm, and Yum Metadata After 3.48

For H2/PostgreSQL repositories upgraded to 3.48.0+, Sonatype requires running metadata rebuild tasks for each Apt, Helm, and Yum repository respectively. Identify which repositories actually use these formats and record task completion. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 8.3. PyPI Metadata After 3.41

Upgrading to 3.41.0+ requires handling metadata on older PyPI repositories via the task specified in Upgrade Paths. Do not run tasks for every format; check your source/target path and actual repositories.

### 8.4. Database Migration Post Tasks

Database Migrator may trigger or require browse/search rebuild steps. Sonatype warns against restarting the instance while post-migration tasks are running, as doing so can corrupt browse/search indexes. Monitor task logs/states until completion; Helm metadata may also require manual rebuild. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

## 9. H2 Database Upgrade Path

### 9.1. H2 3.70 and Later

The H2 database changed major versions in the 3.70/3.71 line. If the source uses H2 v1 (prior to 3.69), you must pass through 3.69 to export SQL using the task added in that release, then import within the supported target range. Current Upgrade Paths documentation states upgraded H2 database import is supported in 3.70.0–3.87.1; the import step must finish before upgrading beyond this range. (https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html)

### 9.2. Do Not Skip Export/Import Steps

1. Record H2 source version and DB file formats.
2. Upgrade source to 3.69 along a supported path.
3. Run Export SQL database to script.
4. Inspect the SQL export file and backup ZIP.
5. Take full database/Blob Store backups.
6. Move to a target version still within the supported import window.
7. Import per version-specific documentation.
8. Verify Nexus startup, repositories, assets, and downloads.
9. Only then upgrade past the end of the import window.

If the source is already beyond the supported import version range or missing export files, stop and seek guidance per current migration/upgrade paths. Do not manually edit SQL or rename database files to force startup.

## 10. OrientDB and Migration Before 3.71

### 10.1. OrientDB Must Be Exited Before 3.71+

Nexus 3.70.x is the final line supporting OrientDB. For self-hosted sources still on OrientDB:

1. Upgrade the source instance to 3.70.5 per documentation.
2. Select Database Migrator or Instance Migrator depending on your goal.
3. Use the migrator associated with 3.70.x for OrientDB.
4. Keep Java 8/11 during the OrientDB migrator phase when required.
5. After migration, switch Java to a runtime supported by the new version.
6. Only then continue version upgrades.

Do not start Nexus 3.71+ against a legacy OrientDB data directory; embedded OrientDB was removed in versions after 3.70.x. (https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html)

### 10.2. Database Migrator or Instance Migrator?

Choose by goal:

- **Database Migrator:** switches the database for a self-hosted deployment per supported versions and database engines.
- **Instance Migrator:** instance migration along Sonatype-supported flows for targets such as self-hosted-to-self-hosted or cloud, depending on source/target versions.

Do not choose a utility by name alone. Read the "What to Choose - Instance Migrator or Database Migrator" table, version requirements, source/target support, licensing, and unsupported data before running. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

## 11. H2 ↔ PostgreSQL Migration

### 11.1. H2 to PostgreSQL

The procedure per current documentation includes:

1. Back up H2 using the Admin - Backup H2 Database task.
2. Download the matching Database Migrator version and place it in `data-dir/db`.
3. Prepare PostgreSQL, schema, and permissions meeting requirements.
4. Do not start Nexus with PostgreSQL config before migration completes.
5. Run the migrator per source version instructions.
6. Read migration logs and resolve errors.
7. Run post-migration tasks; do not restart between rebuild tasks.
8. Validate components, assets, formats, cleanup policies, and consumer behavior.

### 11.2. PostgreSQL Schema Prerequisites

Documentation specifies the Nexus user needs `CREATE` and `USAGE` on the target schema; the schema must be in the user's `search_path`. The database administrator must provision the schema/permissions before running the migrator. The migrator requires OpenJDK, at least 16 GB RAM, and temporary space at least three times the database directory size (minimum 10 GB) per current documentation. Confirm exact requirements for your utility/version. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

### 11.3. Unsupported Data and Plugins

Sonatype notes PostgreSQL/H2 migration does not support Bower and certain community formats (e.g., APK, Composer, CPAN, Puppet); some NuGet v2 behavior also differs. Custom plugins accessing the database/assets/components may fail; Groovy scripting is not supported in newer versions. Repository Export/Import external files tasks containing environment paths are not migrated by the migrator; recreate them on the target instance if workflows still use them.

Before migration, inventory formats and plugins, identify non-migratable data, export/replace, or plan for accepted downtime. Do not declare migration successful merely because database migrator exited 0. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

## 12. HA Rolling Upgrade

### 12.1. Entitlement and Supported Topology

Zero-downtime rolling upgrades are a Pro feature. Current documentation requires Nexus Repository Pro 3.71.0 or later in an HA environment using PostgreSQL and supported HA Helm chart version 71.0.0 or later. Do not apply this procedure to single-node, Community Edition, or unsupported topologies. (https://help.sonatype.com/en/nexus-repository-zero-downtime-upgrades.html)

### 12.2. Rolling Upgrade Principles

Rolling upgrades update nodes sequentially while remaining nodes continue serving traffic, and only finalize the database schema afterward if required. The cluster can temporarily operate in mixed mode; this is permitted only during the upgrade window and must finish quickly. New features remain unavailable until the schema upgrade completes.

### 12.3. Mandatory Conditions

- Review the supported HA rolling upgrade path, which may require passing through intermediate versions.
- Enable zero-downtime upgrades on all nodes; restart per instructions before starting.
- Configure sticky sessions on the load balancer/Ingress.
- Pause content replication before upgrading per standard upgrade guidance and resume when both sides match versions.
- Do not add new nodes while a database schema migration is active.
- Keep mixed mode duration short.
- Monitor health/traffic per node.

### 12.4. Schema Finalization Is a Point of No Binary Return

If the upgrade requires schema migration, admins granted `nx-atlas-all` will see a banner to finalize. Before finalizing, nodes can be rolled back to the older version per guidance; once the schema is finalized, rollback requires restoring backups. Database schema upgrades are a one-way process. (https://help.sonatype.com/en/nexus-repository-zero-downtime-upgrades.html)

~~~mermaid
flowchart TD
    Prep["Enable rolling upgrade on all HA nodes"] --> Node1["Upgrade node 1"]
    Node1 --> Health1["Verify node 1"]
    Health1 --> Node2["Upgrade remaining nodes sequentially"]
    Node2 --> Mixed["All nodes target version / mixed mode ends"]
    Mixed --> Schema{"Schema finalize required?"}
    Schema -->|No| Validate["Validate cluster and traffic"]
    Schema -->|Yes| Plan{"Ready to commit schema?"}
    Plan -->|No| PreFinalizeRollback["Rollback nodes before finalize"]
    Plan -->|Yes| Finalize["Finalize database schema"]
    Finalize --> Validate
    Finalize --> RestoreOnly["Rollback after finalize requires backup restore"]
~~~

### 12.5. Do Not Confuse Zero-Downtime with Zero-Risk

Rolling upgrades reduce client downtime, but do not eliminate risks around schemas, plugins, storage, load balancers, sticky sessions, data consistency, and backups. You must still rehearse on a clone under production-like load and have verified backups/PITR.

## 13. Post-Upgrade Validation via CI

### 13.1. Repository Status

Sonatype recommends verifying repositories are online and accessible in the UI. Confirm status is Online; any other status may indicate storage mount or configuration errors. (https://help.sonatype.com/en/upgrade-nexus-repository.html)

### 13.2. Upload and Download Tests

Create a CI test build running representative steps:

- Download a Maven artifact from a group/proxy.
- Resolve an npm package and download its tarball.
- Pull a digest-pinned Docker image.
- Upload a test package to a test hosted repository.
- Re-download and compare checksums.
- Test a Raw asset path.
- Test API read/config endpoints needed for automation.

Do not use production release versions for upload/overwrite tests. Use a test namespace/version with its own cleanup policy.

### 13.3. Security/Integration Validation

- UI login with admin and test user.
- Verify users/roles/realms, LDAP/SAML.
- Test proxy TLS/CA trust, outbound requests, and remote auth.
- Check reverse proxy, HTTPS, and client certificates if used.
- Check task schedules, cleanup, compact, and replication.
- Check CI credentials/service accounts and robot accounts.
- Inspect audit/request/outbound logs.
- Verify post-upgrade backups.

### 13.4. Search and Browse

If target is 3.85+, run Repair – Rebuild repository search as required by Upgrade Paths. Check repository browsing, component search, tags, assets, and metadata. Do not open search-dependent production traffic until the index task finishes. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 13.5. Startup Logs

In `nexus.log`, look for successful startup messages such as:

~~~text
Started Jetty Server
Started Sonatype Nexus Repository
~~~

This is only one startup signal and does not replace repository, upload/download, and CI validation.

## 14. Production Cutover and Rollback

### 14.1. Go/No-Go Gate

Cut over only when:

- Rehearsal is complete on a production-like copy.
- All required intermediate steps/repair tasks are identified.
- Backups have been restore-tested.
- Database/Blob Store/Node ID recovery points align.
- Config diffs have been reviewed.
- CI smoke tests pass.
- Load/maintenance duration fits the window.
- Owner, operator, DBA, network, and incident contacts are available.
- Rollback decision points and commands/runbooks are approved.

### 14.2. Cutover Runbook

~~~text
T-24h: Freeze change, confirm release/target/backup, notify teams
T-1h: Check capacity, replication lag, backup state, tasks
T0: Stop or drain Nexus according to topology
T1: Take final consistent recovery point if required
T2: Deploy target version/config
T3: Start Nexus and monitor logs/schema/index tasks
T4: Run repository/security/CI smoke tests
T5: Re-enable replication/traffic and observe
T6: Announce completion and monitor heightened period
~~~

Timestamps are a template; rolling upgrades follow a different sequence and do not necessarily stop the entire cluster. Adjust to your deployment type and support documentation.

### 14.3. Rollback Decision

Roll back when errors impact data integrity, repository availability, authentication, upload/download, or SLOs fail to recover within the allotted window. Do not automatically roll back merely because an old dashboard metric name disappeared after a Jetty upgrade; update metrics to the new mapping if actual behavior is healthy.

For single-node or standard upgrades, stop the target and restore matching database + Blob Store + filesystem + installation/configuration backups. For HA rolling upgrades, prior to finalization you can revert nodes to the old version per procedure; after schema finalization you must restore from backups. Never start an old binary against a migrated database as a downgrade. (https://help.sonatype.com/en/upgrade-nexus-repository.html; https://help.sonatype.com/en/nexus-repository-zero-downtime-upgrades.html)

### 14.4. Preserving Source and Post-Stabilization Cleanup

Retain the source installation, backups, migration logs, config diffs, and change evidence until the rollback window expires. Clean up temporary import/export files only per Sonatype guidance and after confirming they are no longer needed. For H2 upgrades, temporary SQL exports/backups may contain sensitive data; store/delete per secure handling procedures without deleting active database files.

## 15. Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Nexus fails to start after upgrade | Wrong Java override, permissions, DB schema, Jetty config | Inspect `nexus.log`/service log and check source/target compatibility |
| Database schema/import error | Skipped intermediate H2/OrientDB step or wrong migrator | Stop; return to backup and upgrade path |
| Nexus starts but search is incomplete | Repair – Rebuild repository search not run since 3.85+ | Run the task and wait for completion |
| HTTPS error after 3.81/Jetty 12 | Custom Jetty XML incompatible | Port config to Jetty 12, verify keystore |
| Proxy/LDAP/SAML TLS fails after 3.87 | Old Java truststore not reused | Properly configure CAs in bundled Java 21 runtime |
| Slow Docker pulls after 3.83 | Firewall Audit and Quarantine on older Docker repo | Follow release/upgrade guidance, assess capability and performance |
| Repository offline | Wrong Blob Store mount/path/permissions | Verify storage, credentials, and repository status |
| Component counts drop or mismatch after migration | Unsupported formats or missing DB/blob references | Read migration logs, compare inventory, run supported repair |
| Rebuild task runs endlessly | Large dataset, slow DB/storage, or active work | Watch task logs; do not restart during post-migration tasks |
| Replication inconsistent | Replication not paused or peers on different versions | Pause, bring both to same version, then resume |
| Rolling upgrade mixed mode drags on | Un-upgraded node or failing health | Halt further rollout; finish nodes or roll back before finalize |
| Old binary rollback fails to start | Database schema already finalized/migrated | Restore full backup; do not downgrade directly |
| Migrator runs out of memory/disk | Minimums per requirements not provisioned | Stop and increase capacity; do not run with insufficient temp space |
| Plugin/custom task fails to run | Internal APIs/DB/extensions changed or unsupported | Disable cleanly, find compatible version, or replace workflow |

### 15.1. Do Not Self-Heal by Deleting Indexes or Databases

Search/index errors require running supported repair/rebuild tasks. Never delete index directories or edit database tables directly to force startup. For DB/blob mismatches, use backups and the version-appropriate Data Repair workflow.

### 15.2. Migration Logs Are the Source of Truth

Inspect migrator logs, task logs, and source/target counts. A run finishing without exceptions does not guarantee every component transferred; compare inventories, unsupported formats, and sample checksums. If critical data is missing, keep source and backups intact for investigation.

## 16. Practical Exercises

### Exercise 1 — Build an Upgrade Path from a Legacy Source

Simulate a 3.70.x instance on H2 targeting 3.98.x. Read Upgrade Paths and identify thresholds 3.71, 3.81, 3.85, 3.87, and the H2 import workflow. Write the list of intermediate steps and explain why steps cannot be skipped.

### Exercise 2 — Production Clone Rehearsal

Create a backup/restore clone from a staging instance with multiple repositories. Disable production Blob Store credentials, replication, outbound callbacks, and integrations. Execute the target upgrade, recording startup/task logs and timings for each phase.

### Exercise 3 — Legacy H2 Export/Import

In a disposable environment, practice SQL export on 3.69, backup ZIP creation, and import on a target version within the support window. Run CI smoke tests and inspect task logs. Never run destructive experiments on production.

### Exercise 4 — Java 21 Truststore Review

Build a list of CAs used for proxies, LDAP/SAML, and inbound HTTPS. Verify a 3.87+ target instance uses bundled Java 21. Reconfigure the truststore in the clone and test outbound proxies, directory logins, and TLS.

### Exercise 5 — Post-Upgrade Repair Tasks

Upgrade a clone past 3.85. Run Repair – Rebuild repository search. Check search results before and after the task, monitor task completion, and keep consumer traffic closed while the task runs.

### Exercise 6 — Database Migration Test

Clone a production H2 backup and prepare a PostgreSQL schema/user with `CREATE`/`USAGE` and `search_path`. Run the matching Database Migrator version, verify memory/disk prerequisites, and review migration logs, post-migration tasks, and unsupported formats.

### Exercise 7 — HA Rolling Upgrade Plan

For an eligible HA Pro/PostgreSQL/Helm deployment, write a runbook covering enabling rolling upgrades, sticky sessions, pausing replication, upgrading node-by-node, finalizing the schema, and pre/post-finalize rollback decision points.

### Exercise 8 — Go/No-Go and Rollback Drill

Simulate a CI smoke test failure or unavailable Blob Store after target upgrade. Use RTO and the decision matrix to choose fix-forward vs. restore; demonstrate restoring to the old version alongside database/blobs/config.

## 17. Acceptance Checklist

- [ ] Recorded source/target full Nexus versions, edition/license, database engine, and deployment topology.
- [ ] Read Release Notes and Upgrade Paths for every threshold between source and target.
- [ ] Identified OrientDB/H2/PostgreSQL-specific paths.
- [ ] Checked Java runtime, bundled/external JVM, and environment overrides.
- [ ] Reviewed Jetty 12/custom HTTPS/request logs if crossing 3.81.
- [ ] Reviewed search rebuild task from 3.85 onward.
- [ ] Reviewed Java 21/truststore transition from 3.87 onward.
- [ ] Handled pre-3.69 H2 export/import window properly if applicable.
- [ ] Inventoried repositories/formats/plugins/custom tasks and unsupported data.
- [ ] Backed up database, all Blob Stores, Node ID, and filesystem configurations.
- [ ] Aligned database/blob backups at the same recovery point and restore-tested them.
- [ ] Confirmed rehearsal clone does not point to writable production Blob Stores/endpoints.
- [ ] Confirmed production secrets/integrations are disabled in the clone.
- [ ] Diffed `nexus.vmoptions`, Jetty XML, keystores, Logback overrides, and service scripts.
- [ ] Measured timings for backup, migration, schema/index tasks, and CI validation.
- [ ] Executed required post-upgrade tasks and waited for completion.
- [ ] Verified repositories online, uploads/downloads, format clients, and CI smoke tests pass.
- [ ] Checked search/browse, users/roles/LDAP/SAML, proxy TLS, and logs.
- [ ] Restricted HA rolling upgrades to eligible license/topology/versions; kept mixed mode brief.
- [ ] Identified schema finalization decision point and rollback consequences.
- [ ] Assigned go/no-go approvers, incident contacts, maintenance window, and team communication.
- [ ] Rollback uses full backup restore, not direct binary downgrade.
- [ ] Retained source installation, backups, and migration logs through the rollback window.

## Official References

1. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): pre-upgrade checklist, backup prerequisite, stop/start, and post-upgrade validation.
2. [Sonatype — Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): intermediate steps and version thresholds 3.69–3.87+.
3. [Sonatype — 2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): build-specific release notes, known issues, and upgrade guidance.
4. [Sonatype — Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): OrientDB retirement, Java 17, and H2 major-version migration.
5. [Sonatype — Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java 21 from 3.87 and external Java compatibility.
6. [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): Database Migrator, prerequisites, unsupported formats/plugins, and post-migration tasks.
7. [Sonatype — Rolling Upgrades in High Availability](https://help.sonatype.com/en/nexus-repository-zero-downtime-upgrades.html): Pro entitlement, rolling upgrade, mixed mode, schema finalization, and rollback.
8. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): database, Blob Store, Node ID, and filesystem backup scope.
