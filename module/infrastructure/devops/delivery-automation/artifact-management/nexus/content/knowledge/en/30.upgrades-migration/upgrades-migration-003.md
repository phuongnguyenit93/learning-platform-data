# Distinguishing Application Upgrades from Database Migrations

> **Chapter:** Upgrades and Migration
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Planning Sonatype Nexus Repository upgrades and distinguishing application version changes from database engine conversions. This lesson focuses on upgrade paths, H2/OrientDB/PostgreSQL, Java runtimes, migrators, backups, compatibility gates, and post-upgrade validation.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish an application upgrade, a database engine migration, and a platform/runtime migration.
2. Identify the current database and version thresholds affecting the upgrade path.
3. Build a decision matrix for H2, PostgreSQL, and legacy OrientDB.
4. Understand why upgrading Nexus does not automatically mean converting the database.
5. Select the right Database Migrator or Instance Migrator for your goal.
6. Prepare backups, capacity, Java, PostgreSQL permissions, and compatibility checks.
7. Execute upgrades/migrations in phases while retaining restore-based rollback capability.
8. Run post-upgrade tasks and verify repositories, metadata, search, blobs, and client workflows.
9. Recognize version-specific migration issues, including the stop condition when OCI repositories are present.

**Core Principle:** An application upgrade changes Nexus binaries, runtime, and compatible schemas/configurations; a database migration changes where and how metadata is stored. The two activities can be related, but they are not interchangeable. Always determine the current state and follow a Sonatype-supported path before modifying production.

## 2. Three Different Types of Changes

| Change Type | Primary Change | Example | Database Migrator Needed? |
| --- | --- | --- | --- |
| Application upgrade | Nexus application version/build, compatible schema/configuration, task/index behavior | 3.84 to 3.85 | Not by default; follow upgrade guide |
| Database migration | Moving metadata from one engine to another | H2 to PostgreSQL | Yes, use supported tool/path |
| Runtime/platform migration | Java, OS, container, storage, hostname, or cloud deployment | Bundled Java 21, host/storage move | Not by default; may combine with application upgrade |

For example: upgrading a PostgreSQL-backed Nexus from a supported release to a newer release is an application upgrade. Moving that same H2-backed instance to PostgreSQL is a database migration. Changing hosts/containers while keeping the same database engine is a platform migration.

### 2.1. Why Not Combine Both?

Application upgrades typically update application code and may modify schemas/indexes/configurations. Database migrations move database contents and may trigger post-conversion rebuild/index tasks. Performing both simultaneously without separate checkpoints makes faults harder to isolate and recovery harder to trace.

Unless the upgrade path documentation explicitly prescribes a combined sequence, complete one phase, verify it, record a backup point, and then move to the next phase.

### 2.2. No In-Place Downgrade

Sonatype warns that downgrading the Nexus Repository version is not supported. If an upgrade fails, restore the instance from the matching backup rather than installing the old binary over a data directory already modified by the newer version.

## 3. Inventory Current State Before Choosing a Path

Before planning commands, record completely:

| Item | Must Identify |
| --- | --- |
| Nexus | Exact version/build, edition/license, deployment model |
| Database | H2, PostgreSQL, or legacy OrientDB; DB version/schema |
| Java | Actual process runtime, bundled vs. external, major version |
| Data directory | `$data-dir`, database path, config, keystore, node ID |
| Blob stores | File/shared/S3/object storage, locations, group topology |
| Repository formats | Maven, npm, Docker, OCI, Helm, Yum, APT, PyPI... |
| Plugins | Built-in/third-party, version, PostgreSQL compatibility |
| Integrations | LDAP/SSO, IQ/Lifecycle/Firewall, CI, reverse proxy |
| Capacity | Database size, blob size, free disk, RAM, migration temp space |
| Availability | HA topology, maintenance window, RPO/RTO, consumers |

Do not guess the database from directory names or version numbers. Check runtime configuration, startup logs, and active database connections.

### 3.1. Database Topology

**H2:** embedded database inside the data directory. Some older Nexus releases used H2 1.x; from 3.70.0 onward, H2 2.x is required, with a dedicated export/import procedure for legacy instances.

**PostgreSQL:** external database. Backups, permissions, PostgreSQL version, modules, and networking are managed by the DBA/provider alongside Nexus configuration.

**OrientDB:** legacy embedded database. Nexus 3.70.x is the final release line supporting OrientDB; from 3.71.0 onward it is no longer supported.

### 3.2. Checking PostgreSQL Compatibility

Before a PostgreSQL upgrade or migration, confirm:

- The PostgreSQL major version is within the supported matrix;
- The Nexus database user owns the database per System Requirements;
- `pg_trgm` is installed and available;
- Schema, `search_path`, and `CREATE`/`USAGE` privileges are correct;
- Encoding/locale meet requirements;
- Connection pool, TLS, DNS/firewall, and backup/PITR are operational;
- Disk capacity is sufficient for schema migration, index rebuilds, and vacuuming.

Missing `pg_trgm` can cause upgrades to fail when the database runs operations needing trigrams. Do not wait until the maintenance window to verify.

## 4. Version Thresholds to Include in Your Upgrade Plan

The matrix below summarizes thresholds published by Sonatype. Before running in production, cross-check the latest Upgrade Paths page and release notes for your exact source/target versions.

| Threshold | Condition to Handle |
| --- | --- |
| From 3.41.0 | Certain PyPI repositories require an index rebuild/delete task per release guidance |
| From 3.48.0 | Rebuild metadata for each APT, Helm, and Yum repository using the designated task |
| 3.69.0 | Critical intermediate step to export an H2 1.x database before moving to H2 2.x |
| 3.70.0 and later | H2 2.x; importing an upgraded database is only supported in the 3.70.0–3.87.1 range |
| 3.71.0 and later | OrientDB, Java 8, and Java 11 are not supported |
| 3.78.0 and later | Jetty rewrite module removed; check custom Jetty configs/reverse proxies |
| 3.85.0 and later | Manually run `Repair - Rebuild repository search` after upgrading; search results may be incomplete until task completion |
| 3.87.0 and later | Official packages/images include bundled Java 21; old default truststore is not automatically reused |

A threshold does not mean every instance runs every task. Identify your source formats/database/version and read the exact procedure tied to the thresholds your path actually crosses.

## 5. Deciding Between Application Upgrade and Database Migration

### 5.1. Decision Matrix

| Current State and Goal | Path | Notes |
| --- | --- | --- |
| PostgreSQL-backed, only moving to a newer Nexus version | Application upgrade | Back up PostgreSQL/PITR and blobs; check PostgreSQL requirements, release notes |
| H2 2.x, only moving to a newer Nexus version | Application upgrade | Back up H2 + blobs; follow H2 upgrade path |
| H2 1.x from older release, moving to a newer version | Mandatory H2 export/import via intermediate path | May need to pass through 3.69.0 and finish import within supported window |
| OrientDB, wanting 3.71+ | Mandatory database migration first | 3.70.x is last supporting OrientDB; choose Database/Instance Migrator |
| H2, wanting to switch to PostgreSQL | Database migration | Database Migrator, shutdown, PostgreSQL schema/permissions, post-migration tasks |
| PostgreSQL, wanting to change Nexus host/container | Platform migration | Keep database/blobs/configs aligned; no need to change DB engine |
| Self-hosted OrientDB moving to Sonatype Cloud | Instance migration | Use Instance Migrator when source/target versions qualify |

### 5.2. Database Migrator vs. Instance Migrator

| Tool | Used For | Typical Scenario |
| --- | --- | --- |
| Database Migrator | Changing the database engine of a self-hosted deployment | H2 ↔ PostgreSQL; OrientDB → H2/PostgreSQL per corresponding procedure |
| Instance Migrator | Migrating a whole instance or deployment destination per Sonatype-supported workflows | Self-hosted OrientDB to self-hosted target 3.90.2+ or Sonatype Cloud |

Do not choose a tool by name alone. Consult the "What to Choose" page, exact version requirements, and specific source/target workflows. A standard database migration is not synonymous with migrating an instance to the cloud.

### 5.3. Stop Condition: OCI Repositories and Database Migrator

**Warning per current Sonatype documentation:** Database Migrator has a known issue affecting OCI repositories when migrating databases H2 ↔ PostgreSQL on Nexus versions **3.94.0–3.98.0**. OCI-related tables may not migrate properly, causing pulls to return HTTP 500 on hosted/proxy/group repositories and potentially leaving target database data missing or corrupted. Documentation currently states no workaround exists; the source database is unaffected.

If your instance has OCI repositories and the source/migration version is within the affected range:

1. Do not run Database Migrator using the standard procedure.
2. Keep the source instance and independent backups intact.
3. Confirm affected scope/versions with Sonatype Support.
4. Wait for official guidance or a fix before rescheduling migration.
5. Do not manually edit OCI tables via SQL or proceed with cutover "to see what happens."

This stop condition must be re-evaluated against advisories/release notes on the date of migration as affected scopes may change.

## 6. OrientDB: Mandatory Migration Path

### 6.1. The 3.70.x Boundary

Nexus Repository 3.70.x is the final release line supporting OrientDB. Do not upgrade an OrientDB instance directly to 3.71.0+; you must move off OrientDB first.

Sonatype instructs:

1. Upgrade the OrientDB instance to Nexus 3.70.5.
2. Keep Java 8/11 during the OrientDB migration step because OrientDB does not support Java 17+.
3. Choose Database Migrator or Instance Migrator based on your target.
4. After migrating to H2/PostgreSQL, switch Java to a supported runtime.
5. Continue the application upgrade along the supported path.

### 6.2. Pro vs. Community

Licensing conditions can change the sequence:

- Nexus Repository Pro can migrate directly from OrientDB to PostgreSQL using the supported procedure.
- Community Edition must convert OrientDB to H2 first; Community migration to PostgreSQL is only available starting from releases after 3.77.0 per Sonatype documentation.
- Sonatype recommends PostgreSQL for production deployments.

Verify entitlements and versions before choosing a target. Do not attempt a Pro path on Community without the corresponding feature/entitlement.

### 6.3. Database Migrator from OrientDB

Database migration from OrientDB requires the source to be running the latest 3.70.x and using the matching migrator. Published Sonatype requirements include:

- OpenJDK; Oracle JDK is not supported for the migrator;
- Java 8 or 11 when reading OrientDB;
- At least 16 GB of available RAM;
- Disk space for database backup and extracted/temp data; documentation cites roughly 3 times the database directory size (minimum 10 GB);
- Nexus stopped during migration;
- Matching backup/export files and version-aligned procedure.

This is an offline operation and can take significant time depending on database size. Calculate capacity across source, temp directory, and target PostgreSQL/H2.

## 7. H2: Distinguishing H2 1.x from H2 2.x

### 7.1. H2 1.x Prior to 3.70

H2 1.x from older releases is not directly compatible with the H2 2.x schema/runtime required from Nexus 3.70.0 onward.

The path described by Sonatype for legacy H2 instances:

1. Upgrade to Nexus 3.69.0.
2. Run the `Admin - Export SQL database to script` task to generate the export.
3. Verify the export file exists and take full database/blob/config backups.
4. Upgrade to a release within the supported import range 3.70.0–3.87.1.
5. Complete the H2 2.x import before upgrading past 3.87.1.
6. Start up and verify data/tasks/indexes.
7. Only after the import is complete should you continue application upgrades.

Current upgrade documentation states that importing an upgraded H2 database is only supported in Nexus 3.70.0–3.87.1. Do not leave an old export file and upgrade straight past this range.

### 7.2. Current H2 2.x

If the instance already uses H2 2.x, application upgrades follow the standard H2 path. Do not run Database Migrator just for upgrading the Nexus version.

### 7.3. Switching from H2 to PostgreSQL

This is a dedicated database migration:

1. Back up H2 using the `Admin - Backup H2 Database` task.
2. Prepare PostgreSQL server/database/schema/user permissions.
3. Verify the migrator version matches the Nexus release.
4. Stop Nexus.
5. Run Database Migrator with `migration_type=h2_to_postgres` per documentation.
6. Reclaim obsolete tuples in PostgreSQL per migrator/DBA guidance (e.g., `VACUUM FULL` when specified).
7. Configure Nexus to use PostgreSQL post-migration.
8. Start Nexus and wait for post-migration tasks to finish.
9. Only continue Nexus application upgrades after migration/post-migration validation passes.

Do not copy commands containing literal passwords into shell history. Use secret management and protect DB URLs. Do not start Nexus with PostgreSQL configuration before the migrator completes.

## 8. PostgreSQL-Backed Instance: Application Upgrade

If you are only upgrading the application and keeping PostgreSQL:

1. Verify PostgreSQL version/`pg_trgm`/owner permissions.
2. Back up the database or confirm PITR is configured and a restore point is testable.
3. Back up corresponding blob stores and required file-system data.
4. Check free disk space for database/index/config migration.
5. Review release notes, Java runtime, and custom configurations.
6. Stop Nexus completely.
7. Install the target binary/image using the supported upgrade procedure.
8. Keep `$data-dir` intact; update service/script/image configs.
9. Start Nexus and monitor startup/database/schema tasks.
10. Run post-upgrade tasks per version path.
11. Verify component/asset/search and client workflows.

Sonatype requires a verified PostgreSQL database backup or configured/verified PITR before upgrading. The data directory may be updated with configuration/indexing changes; downgrades are not supported.

## 9. Java Runtime and Custom Configuration

### 9.1. Java 8/11 to Java 17/21

Historical path:

- Nexus 3.71+ does not support Java 8/11.
- OrientDB migration steps must finish before using Java 17+.
- Official Nexus 3.87+ installers/images include Java 21.

With 3.87+, external Java overrides such as `APP_JAVA_HOME` or `INSTALL4J_JAVA_HOME_OVERRIDE` can prevent the instance from using the bundled runtime. Inspect the actual running process runtime rather than just checking which Java is installed on the host.

### 9.2. Truststore Change in 3.87

The default Java truststore from a previous installation is not automatically reused when moving to bundled Java 21. If Nexus trusts internal CAs for proxy repositories, LDAP, or SAML, you must reconfigure certificates for the new runtime or supply them in the truststore/keystore per official guidance.

Post-upgrade smoke tests:

- Proxy repository fetching upstream over HTTPS;
- LDAP/LDAPS or SSO login;
- IQ/Lifecycle/Firewall connectivity;
- Reverse proxy TLS and outbound proxies;
- SMTP or webhook TLS if used.

### 9.3. Custom Jetty Configuration

Nexus 3.78+ removes the Jetty rewrite module. If the instance has unsupported custom Jetty configs/rewrites, review and replace them with supported reverse proxy/ingress rules before upgrading.

Do not copy the entire `etc/jetty` directory from an old version to a new version without reviewing every file.

### 9.4. Custom JVM Options

Cross-check `nexus.vmoptions`/container environment settings with the new version. Keep options that remain needed and supported; do not blindly copy Java 8 flags to Java 21. Verify Docker 3.78+ uses `INSTALL4J_ADD_VM_PARAMS` instead of assuming in-image file edits take effect.

## 10. Preparing an Upgrade Runbook

### 10.1. Pre-Upgrade Checklist

- [ ] Nexus source version/build, edition, and database confirmed.
- [ ] Target version and supported upgrade path confirmed.
- [ ] Version thresholds (3.69, 3.70, 3.71, 3.78, 3.85, 3.87) evaluated.
- [ ] OCI repositories checked before running H2↔PostgreSQL Database Migrator.
- [ ] PostgreSQL/H2/OrientDB backups taken per procedure.
- [ ] Corresponding blob stores backed up/snapshotted.
- [ ] `$data-dir/etc`, node ID, keys/secrets, license/config preserved.
- [ ] PostgreSQL `pg_trgm`, owner, schema, and disk capacity checked.
- [ ] Java runtime and external overrides inventoried.
- [ ] Custom Jetty/VM options/plugins/integrations reviewed.
- [ ] Disk/RAM/temp space sufficient for export, import, and index rebuild.
- [ ] Maintenance window, consumer notification, and rollback owner confirmed.
- [ ] Restore test or recovery plan proven.

### 10.2. Freeze and Backup

Before stopping:

1. Notify developer/CI/CD/deploy teams.
2. Pause publishing, cleanup, and side-effecting tasks.
3. Record baseline component counts, repository list, and storage metrics.
4. Back up DB and blob stores at matching recovery points.
5. Back up configs, node ID, secrets/key material, and deployment manifests.
6. Verify checksums/backup completion.
7. Record exact Nexus version/Java/database before maintenance.

### 10.3. Stop, Install, and Start

1. Stop Nexus cleanly via service/orchestrator.
2. Confirm the process has stopped.
3. Update application binaries/images per procedure.
4. Keep data directory and storage mappings accurate.
5. Apply necessary runtime/JVM/Java truststore changes.
6. Update system service/entrypoint if needed.
7. Start a single instance/leader per supported topology.
8. Monitor `nexus.log`, `jvm.log`, task logs, and database logs.

Do not start multiple instances sharing the same data directory/blob store/database outside a supported HA topology.

## 11. Mandatory Post-Upgrade Tasks by Threshold

Not every upgrade runs every task below; run only tasks tied to your instance's source/target thresholds, formats, and release notes.

| Condition | Task / Action Required |
| --- | --- |
| After upgrading past 3.41.0 with legacy PyPI repositories | Run PyPI index task per version procedure |
| Upgrading to 3.48.0+ with APT/Helm/Yum | Rebuild metadata for each respective repository format |
| Upgrading to 3.85.0+ | Manually run `Repair - Rebuild repository search` |
| Database migration | Wait for repository browse/search rebuilds and migration tasks to finish |
| Helm repositories after DB migration | Run `Rebuild Helm metadata` if required by procedure |

### 11.1. Special Note for 3.85+ Search

Sonatype Upgrade Paths notes that repository search results may be incomplete or incorrect until `Repair - Rebuild repository search` finishes. Do not conclude an upgrade is broken solely from search while the task is running; similarly, do not open full normal production traffic if release workflows require waiting for the task to finish.

### 11.2. Do Not Restart During Post-Migration Tasks

Database migration may trigger browse/search rebuilds and component normalization/metrics migration. Sonatype documentation warns against restarting the instance while post-migration tasks are running, as doing so can corrupt browse/search indexes.

Monitor task states and logs until completion; allocate sufficient maintenance time.

## 12. Validation After Upgrade or Migration

### 12.1. Application/Runtime

- Nexus version/build matches target;
- Java runtime matches matrix, with no unintended external overrides;
- Database connection and schema valid;
- License/edition features active;
- Service, reverse proxy, TLS, and trusted certificates valid;
- JVM memory/runtime flags and startup logs free of errors.

### 12.2. Repositories and Artifacts

- Repository list, type, format, and blob store mappings accurate;
- Sample hosted components have readable metadata and binaries;
- Proxy cache hits work;
- Proxy cache misses fetch from upstream;
- Group repositories resolve members properly;
- Maven resolve/deploy, npm install/publish, and Docker pull/push tested per permissions;
- Sample checksums/digests match baseline;
- Search/browse tasks completed;
- APT/Helm/Yum/PyPI metadata rebuilt as required.

### 12.3. Security and Integrations

- Users/roles/privileges and anonymous access accurate;
- LDAP/SSO login works;
- TLS truststore/outbound proxy fetches work;
- IQ/Lifecycle/Firewall integrations connect;
- CI service identities retain proper scoped permissions;
- Webhooks/SMTP/monitoring/backup tasks remain configured.

### 12.4. Performance and Operational Readiness

- JVM heap/direct/RSS healthy;
- PostgreSQL query/index health and connection pool stable;
- Blob store read/write latency and storage metrics stable;
- Request error rate/latency within normal range;
- Task scheduler not paused/duplicated;
- Backup jobs continue running and new restore points can be created.

## 13. Rollback and Recovery

### 13.1. When to Roll Back

Roll back/restore when:

- Nexus fails to start or schema migration fails;
- Repository metadata/blobs mismatch;
- Critical artifacts fail to download;
- Security/identity/integrations are broken;
- Search/browse or post-migration tasks cannot recover per runbook;
- Performance or storage corruption exceeds acceptance thresholds.

### 13.2. Rollback Is Not a Binary Downgrade

Do not reinstall the old Nexus and point it at a data directory updated by the new version. Instead:

1. Stop the new instance.
2. Preserve logs and failure state.
3. Provision the old environment/source version.
4. Restore the database and corresponding blob stores from the same recovery point.
5. Restore configs, encryption secrets, node ID, and external settings.
6. Start the source version per recovery procedure.
7. Verify repositories/artifacts before opening consumer traffic.
8. Record the data loss window, actual RPO, and incident timeline.

Database Migrator is non-destructive to certain sources such as OrientDB backups, yet the target database can be overwritten if re-run. Do not treat that as a substitute for full backups.

### 13.3. When Is Data Repair Needed?

If the database and blob stores become out of sync after recovery, evaluate Data Repair Plan/Execute per Nexus version. Generate and review the plan before executing. Never edit the database directly or manually delete blobs.

## 14. Hands-On Exercise: Planning an Upgrade Path by Current Database

### Lab Prerequisites

- A lab/staging Nexus Repository capable of snapshot/restore;
- Clearly identified source version, database, and Java;
- Sample hosted/proxy/group repositories;
- Backups of DB/blobs/config/node ID;
- Access to release notes and compatibility matrix;
- Target build matching license and supported path.

Do not use a production instance to test Database Migrator or explore unsupported paths.

### Step A — Classify Source

Fill in the inventory:

| Field | Lab Value |
| --- | --- |
| Nexus source version | Fill in |
| Database engine/version | H2/PG/Orient + version |
| Java runtime | Fill in |
| OCI repositories present? | Yes/No |
| Repository formats | Fill in |
| Edition/license | Fill in |
| Target Nexus version | Fill in |
| Target database | Keep same / change engine |

### Step B — Map the Path

Choose the branch:

**Keeping PostgreSQL:** backup/PITR → verify `pg_trgm`/permissions → normal application upgrade → post-upgrade tasks → smoke test.

**Keeping H2 2.x:** backup H2/blobs → normal application upgrade path → version-specific tasks → smoke test.

**Legacy H2 1.x:** intermediate upgrade 3.69 → SQL export → import within 3.70.0–3.87.1 → verify → continue upgrade.

**OrientDB:** remain on 3.70.x, upgrade to 3.70.5 → migrate DB/instance with matching migrator and license → Java transition → application upgrade.

**H2 ↔ PostgreSQL:** check OCI stop condition/version → backup → prepare PostgreSQL → shutdown → Database Migrator → post-migration tasks → validation → subsequent application upgrade.

### Step C — Preflight

1. Cross-check target with Nexus Repository Upgrade Paths.
2. Cross-check Java compatibility/runtime.
3. Check disk/RAM/temp capacity and DB privileges.
4. Verify migrator utility/version.
5. Check plugin/format support and OCI advisory.
6. Restore backup to lab or confirm restore procedure has been tested.

### Step D — Execute in Lab

Run the exact procedure for the selected branch. Record start/end timestamps, logs, task statuses, versions, database states, and restarts. Do not skip intermediate steps.

### Step E — Post-Change Verification

- Nexus startup and login;
- Healthy database schema/connection;
- Complete repository list and blob stores;
- Search/browse tasks completed;
- Maven/npm/Docker/OCI smoke tests for present formats;
- TLS trust, LDAP/SSO, IQ, and CI integrations operational;
- Read/write tested with proper test identities;
- New backup created successfully.

### Acceptance Form

| Item | Result | Evidence |
| --- | --- | --- |
| Valid upgrade path | PASS/FAIL | Upgrade matrix |
| Proper DB migration path | PASS/FAIL/NA | Migrator log |
| Backup and recovery point | PASS/FAIL | Backup manifest |
| Java/runtime compatibility | PASS/FAIL | Runtime args/log |
| Application startup | PASS/FAIL | Nexus logs |
| DB/blob consistency | PASS/FAIL | Repair/validation report |
| Browse/search/index tasks | PASS/FAIL | Task logs |
| Repository client smoke tests | PASS/FAIL | Maven/npm/Docker/OCI output |
| Security/integrations | PASS/FAIL | Auth/TLS/IQ tests |
| Performance baseline | PASS/FAIL | Metrics/report |

**Passing Criteria:** source/target path is supported by Sonatype; application upgrade and database migration are not conflated; database/blobs/configs/node identity are preserved; post-upgrade tasks complete; artifacts and integrations work; rollback is proven.

## 15. Production Checklist

- [ ] Source version, edition, database, Java, and storage inventory complete.
- [ ] Target version lies on a supported upgrade path.
- [ ] OrientDB migrated before crossing Nexus 3.70.x.
- [ ] H2 1.x passed through mandatory export/import window.
- [ ] OCI repository condition checked prior to H2↔PostgreSQL migrator.
- [ ] PostgreSQL version, `pg_trgm`, DB owner, and schema privileges verified.
- [ ] Java runtime, bundled Java, and external overrides reviewed.
- [ ] Truststore certificates, Jetty rewrites, and JVM options reviewed.
- [ ] Plugins/integrations and format support checked.
- [ ] Database/blob backups taken at aligned recovery points.
- [ ] Node ID, encryption keys, `$data-dir/etc`, and configs preserved.
- [ ] Disk/RAM/temp space sufficient.
- [ ] Maintenance window and stop/start order approved.
- [ ] H2/Database/Instance Migrator matches use case and version.
- [ ] Post-migration browse/search/metadata tasks waited to completion.
- [ ] `Repair - Rebuild repository search` run if target is 3.85+.
- [ ] Artifact read/write, proxy fetches, and group resolution verified.
- [ ] TLS/LDAP/SSO/IQ/CI integrations verified.
- [ ] New post-upgrade backup can be created.
- [ ] Rollback uses backup restore; no binary downgrade.

## 16. References

Cross-check Sonatype documentation directly on the date of change:

1. [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): overall upgrade procedure, backup requirements, and post-upgrade validation.
2. [Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): version thresholds and required procedures.
3. [Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): OrientDB/H2/Java transitions.
4. [Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): Database Migrator, prerequisites, supported scenarios, and known OCI issue.
5. [What to Choose — Instance Migrator or Database Migrator](https://help.sonatype.com/en/what-to-choose---instance-migrator-or-database-migrator.html): choosing the right migration tool.
6. [Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): Java, PostgreSQL, `pg_trgm`, and database requirements.
7. [Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-runtime-compatibility-matrix.html): Java runtime by Nexus release.
8. [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java and external JVMs.
9. [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): recovery points and data directory/blob backups.

## 17. Summary

Application upgrades and database migrations are distinct procedures. PostgreSQL-backed instances generally follow the normal Nexus upgrade path; H2 1.x has a dedicated export/import transition; OrientDB must be exited prior to 3.71.0; and H2↔PostgreSQL requires Database Migrator along with specific stop conditions/compatibility checks. Java runtimes, truststores, Jetty customizations, search indexes, and repository format metadata also carry version thresholds that must be handled.

Before any production change, build a version/database decision matrix, back up databases and blob stores from matching recovery points, preserve configs/keys/node ID, execute in phases within a maintenance window, and wait for post-migration tasks to finish. Do not downgrade binaries on failure; recover via backups. In particular, check the Database Migrator OCI advisory for your exact version before running H2↔PostgreSQL. Reopen consumer traffic only once database, blobs, search, artifact clients, and integrations have all passed validation.
