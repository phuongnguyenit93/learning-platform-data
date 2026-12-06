# Identifying OrientDB and Legacy Architecture When Taking Over a System

> **Chapter:** Upgrades and Migration  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage, distribute, and control artifacts in build/release pipelines; covering hosted/proxy/group repositories, Maven, npm, Docker registry, retention, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Identify whether Nexus Repository 3 is using embedded OrientDB or the newer datastore.
2. Recognize signs of the legacy architecture: 3.70.x line, Java 8/11, data directory, and database configuration.
3. Assess operational, security, and compatibility risks when taking over an OrientDB instance.
4. Inventory repositories, blob stores, security realms, plugins, tasks, and client integrations prior to migration.
5. Distinguish Database Migrator from Instance Migrator and select the path suited to the target deployment.
6. Understand Java, Nexus version, edition, and database constraints when leaving OrientDB.
7. Prepare backups, rehearsals, validation, and post-migration tasks without losing rollback capability.

## 1. What Is OrientDB in Nexus Repository?

In older Nexus Repository 3 releases, OrientDB was the embedded database used to store repository metadata and configuration. Artifact bytes typically reside in blob stores; the database stores component, asset, repository configuration, security, and related relational metadata.

The legacy architecture therefore has at least two data components that must be considered together:

~~~text
Nexus Repository (legacy)
  ├── Application/runtime
  ├── Data directory
  │    ├── db/                  # OrientDB database files
  │    ├── etc/                 # Nexus configuration
  │    ├── keystores/           # certificates / node identity
  │    └── log/                 # application and audit logs
  └── Blob stores               # artifact binary content
~~~

Actual paths depend on deployment, `data-dir`, container mounts, and storage backends. The diagram illustrates logical relationships; do not assume all blob stores reside inside `data-dir`.

The database and blob stores are tightly coupled: the database points to asset bytes in the blob store. Backing up only `db/` is insufficient to fully recover repositories; backing up only blob stores likewise cannot reconstruct metadata, components/versions, configurations, or security.

## 2. Why Is OrientDB Considered a Legacy Architecture?

Sonatype designates Nexus Repository 3.70.x as the final release line supporting embedded OrientDB. From Nexus Repository 3.71.0 onward, OrientDB is no longer supported. Sonatype marked OrientDB as officially sunset on January 9, 2026; deployments still running OrientDB must migrate to a supported database in order to continue upgrading.

This means an inherited OrientDB instance should be treated as a high-priority migration item rather than a platform that can be directly upgraded to modern releases.

| Milestone | Operational Meaning |
| --- | --- |
| Nexus 3.70.x | Last line supporting OrientDB; 3.70.5 is the milestone guided for current migrations |
| Nexus 3.71.0+ | OrientDB not supported; must migrate to H2 or PostgreSQL before upgrading |
| Jan 9, 2026 | OrientDB officially marked sunset by Sonatype |
| Nexus 3.90.2+ self-hosted target | Eligible to use Instance Migrator per current guidance when source is OrientDB |

Do not run 3.71.0+ against a data directory still running OrientDB. Nor should a new binary starting up on a test machine be mistaken as proof that database migration is complete.

## 3. Signs of an OrientDB Instance

When taking over an instance, verify multiple sources rather than just checking the version number:

1. **Nexus version/build:** check UI/System Information, startup logs, or administrator-recorded runtime info.
2. **Database implementation:** check database information in the administration/system page and startup logs per version guidance.
3. **Data directory:** inspect the `db/` structure and database files; treat this only as supporting evidence rather than concluding from a single filename.
4. **Configuration:** inspect `$data-dir/etc/nexus.properties`, `$data-dir/etc/nexus-store.properties` if present, and service/container mount configurations.
5. **Runtime:** determine the exact Java vendor/version the Nexus process is using.
6. **Deployment history:** cross-check release notes, backup formats, and handover documentation.

Example read-only commands on Linux:

~~~bash
# Identify process/runtime; adjust for systemd/container deployments
ps -ef | grep '[n]exus'
java -version

# Inspect datastore config without leaking secrets to shared terminals/logs
grep -E '^(nexus\.datastore\.enabled|nexus\.datastore\.path)=' \
  "$NEXUS_DATA/etc/nexus.properties"

# List filenames to inspect layout; do not modify or delete
find "$NEXUS_DATA/db" -maxdepth 2 -type f -printf '%P\n' | head -100
~~~

Do not `cat` entire configuration files into tickets or chats if they contain credentials, tokens, JDBC URLs, or secrets. For containers, inspect mounts and environment variables of the specific container/pod; host Java may not be the runtime used by Nexus.

### 3.1. Signs of OrientDB vs. the New Datastore

In deployments using the new datastore, `nexus.datastore.enabled=true` typically appears alongside H2/PostgreSQL mode per migration workflows. However, never rely on a single property as proof: configuration can be incomplete, overridden, or vary by version. Cross-check database info, runtime logs, and store configuration files.

Do not modify `nexus.datastore.enabled`, `nexus-store.properties`, or database files during inventory. These configurations directly govern which database Nexus opens on startup.

## 4. Java Runtime Is Part of the Legacy Architecture

OrientDB in Nexus 3.70.x does not support Java 17. Sonatype instructs keeping Java 8 or Java 11 until the transition off OrientDB is complete. Do not upgrade Java independently ahead of database migration if doing so prevents the legacy instance from starting.

Database Migrator uses OpenJDK, and OrientDB migration guidance requires Java 8 or 11. For Java 11 deployments, PostgreSQL migration commands may require JVM export options per official guidance; do not copy flags from another deployment without verifying your exact runtime and migrator package.

Once the database has been migrated:

- Nexus 3.71.0 and later do not support Java 8/11.
- Historical upgrade paths require Java 17 for corresponding releases.
- From Nexus 3.87.0 onward, official Sonatype installers and images include a Java 21 runtime; upgrading system Java is usually unnecessary if Nexus uses the bundled runtime.
- If configurations force an external JVM via variables like `APP_JAVA_HOME` or `INSTALL4J_JAVA_HOME_OVERRIDE`, assess them separately before upgrading.

Therefore, record **OrientDB source Java**, **migrator Java**, and **target Nexus Java** separately. They may not be the same version.

## 5. Security and Operational Risks to Record

OrientDB is not solely a compatibility issue. Sonatype has published security vulnerabilities affecting the OrientDB version used in legacy deployments, including high-severity flaws. Instances still running this database need a migration plan and risk controls in the interim.

Common risks upon handover:

| Area | Sign / Risk | What to Verify |
| --- | --- | --- |
| Security | Outdated database/runtime; patches no longer delivered to modern lines | Version, security advisories, network exposure, admin access |
| Upgrade | Cannot upgrade directly to 3.71.0+ | Path through 3.70.5 and supported migrator |
| Java | Dependency on Java 8/11 | Actual JVM, custom flags, truststore, and plugin runtime |
| Storage | Database and blob store backups may skew in timestamp | Snapshot/backup timestamps, filesystem/object storage, and restore tests |
| Plugin | Legacy plugins accessing database or repository internals | Name, version, vendor support, database compatibility |
| HA | Legacy HA-C is not equivalent to the new resilient/HA architecture | Topology and feature migration target |
| Formats | Certain formats/features are unavailable in PostgreSQL | Format usage and alternative target |
| Operations | Operational tasks/scripts relying on OrientDB files | Cron, backup, monitoring, repair, and automation |

### 5.1. Compatibility After Moving to PostgreSQL

Sonatype highlights several important differences when moving from OrientDB to PostgreSQL:

- Legacy high availability clustering (HA-C) is not supported with PostgreSQL under the legacy model.
- Community formats are not supported on PostgreSQL.
- The Bower format has been removed.
- External plugins that add repository types, interact with repository content, or access the database directly must be updated for PostgreSQL compatibility; incompatible plugins may fail to work.
- Existing OrientDB backups are not directly compatible with PostgreSQL.

Migration is therefore not just moving database files. You must inventory features in use and redesign incompatible parts before cutover.

## 6. Inventory Before Choosing a Migration Path

Do not start migrating merely because you confirmed the database is OrientDB. Inventory the entire instance:

| Item | Data to Record |
| --- | --- |
| Nexus | Version, build, edition/license, installation type |
| Database | OrientDB version, data path, approximate size, health/corruption evidence |
| Java | Vendor/version, launch options, custom runtime path |
| Repository | Hosted/proxy/group, format, online state, member order |
| Blob store | Name, storage type, path/bucket, size, permissions, shared usage |
| Security | Local users, LDAP/SSO, realms, roles, anonymous access, tokens |
| Plugins | Plugin name/version, vendor, code path, and DB dependency |
| Tasks | Cleanup, backup, repair, scheduled jobs, and scripts |
| Network | DNS, TLS, reverse proxy, connectors, outbound proxy, firewall |
| Clients | Maven/npm/Docker/NuGet/PyPI/Go configs, CI secrets, automation |
| HA/DR | Node topology, load balancer, shared storage, recovery procedure |
| Integrations | Firewall/IQ, monitoring, logging, backup, and alerting |

Specifically check whether active package formats and features are supported on the target database. Do not pick PostgreSQL solely on general recommendations while overlooking format/plugin/HA compatibility.

## 7. Selecting the Right Migrator

Sonatype currently provides guidance for two tools with distinct purposes:

| Tool | When to Use | Scope |
| --- | --- | --- |
| Database Migrator | Changing the database of a self-hosted instance | Migrates database/config/content metadata per supported source and target workflows |
| Instance Migrator | Moving a full OrientDB instance to self-hosted target 3.90.2+ or Sonatype Cloud | Instance-level migration; subject to its own workflows and version requirements |

High-level selection rules:

- OrientDB source targeting self-hosted 3.90.2 or later: evaluate Instance Migrator per current documentation.
- OrientDB source targeting Sonatype Cloud: evaluate Instance Migrator.
- Changing database within another self-hosted deployment target: evaluate Database Migrator and the supported version matrix.

Do not mix commands, parameters, or assumptions between the two migrators. Read the "What to Choose — Instance Migrator or Database Migrator" page and the release package notes accompanying your source/target versions before running.

### 7.1. Database Migrator Path: Pro and Community

For the Database Migrator path on Nexus 3.70.x:

- Nexus Repository Pro can migrate directly from OrientDB to PostgreSQL following the supported procedure.
- Community Edition must convert OrientDB to H2 first; Community migration from H2 to PostgreSQL is supported starting from releases after 3.77.0.
- Sonatype recommends PostgreSQL for production deployments.

These edition/version conditions apply to the documented database migration path; do not generalize them to all Instance Migrator paths or every target plan. Confirm licenses and support entitlements before choosing.

## 8. Pre-Migration Preparation Path

For the legacy Database Migrator path, overall steps generally begin at the last OrientDB-supported release:

1. Confirm the current instance runs stably and backups can be read/restored.
2. Upgrade within the OrientDB line to Nexus 3.70.5 per upgrade instructions.
3. Start 3.70.5 and verify repositories, login, downloads, and publishing before migration.
4. Keep Java 8/11 for this step; do not switch to Java 17 before OrientDB is removed.
5. Create backups and copy the backup set to an independent filesystem/location.
6. Select Database Migrator or Instance Migrator per target and support matrix.
7. Rehearse with copies of the data directory and blob stores in an isolated environment.

Sonatype recommends upgrading the OrientDB source to 3.70.5 before running current migrators. Do not run a newer migrator against an older OrientDB version without explicit support guidance.

### 8.1. Backing Up the OrientDB Database for Database Migrator

In the Database Migrator workflow, the `Admin - Export Database for backup` task generates the files used by the migrator, for example:

~~~text
component-<timestamp>.bak
config-<timestamp>.bak
security-<timestamp>.bak
~~~

Copy backups to an independent working location. Simultaneously back up blob stores, configurations, and secrets/certificates per supported backup procedures; database metadata backups do not replace blob content backups.

Verify sufficient capacity for backup files, extraction, the target database, and migrator logs. Size heap/memory/disk according to actual volume; heap examples in Sonatype documentation are not universal configurations for every instance.

### 8.2. OrientDB Health Check

Database Migrator includes a `--healthcheck` parameter to check for certain types of corruption in component and asset classes. This is a standalone check; when this parameter is used, migration does not execute.

Sonatype notes that this option has caused errors when run on OrientDB `*.bak` files; per documentation warnings, do not run `--healthcheck` directly on backup files. Follow guidance for the exact input/source and save output for the migration team to evaluate.

## 9. OrientDB to H2: Database Migrator Flow

This is a high-level view of the legacy/self-hosted flow; migrator and source versions must match Sonatype documentation:

~~~mermaid
flowchart TD
    A["OrientDB source on 3.70.5"] --> B["Export backup + backup blob stores"]
    B --> C["Stop Nexus"]
    C --> D["Run Database Migrator --migration_type=h2"]
    D --> E["Place generated nexus.mv.db in data-dir/db"]
    E --> F["Enable nexus.datastore.enabled=true"]
    F --> G["Start same Nexus source version"]
    G --> H["Complete post-migration tasks"]
    H --> I["Validate repositories, auth, download and publish"]
    I --> J["Only then upgrade to supported release"]
~~~

Illustrative command shape per documentation; you must use the exact version of the migrator package, OpenJDK, and memory parameters sized for your instance:

~~~bash
java -Xmx16G -Xms16G -XX:+UseG1GC \
  -XX:MaxDirectMemorySize=28672M \
  -jar nexus-db-migrator-<version>.jar \
  --migration_type=h2
~~~

The output file `nexus.mv.db` is placed in `$data-dir/db` per the procedure. `$data-dir/etc/nexus.properties` is updated with:

~~~properties
nexus.datastore.enabled=true
~~~

This illustrates the OrientDB-to-H2 flow; do not run verbatim without verifying backup files, migrator version, Java runtime, working directory, and data directory. Stop Nexus per documentation before swapping database files.

## 10. OrientDB to PostgreSQL: Conditions and Notes

The PostgreSQL target must be provisioned beforehand:

- Database with UTF8 encoding.
- Database user with required ownership privileges per Nexus requirements.
- Schema and grants if the DBA creates a database without a default schema.
- PostgreSQL connectivity, firewall, TLS, and backup/PITR policies.
- `pg_trgm` extension/module per system requirements of the target Nexus version.
- Connection pool sizing based on workload and support documentation.

Illustrative PostgreSQL property file example (containing no real credentials):

~~~properties
username=<postgres_user>
password=<secret_from_vault>
jdbcUrl=jdbc:postgresql://<database-host>:<port>/nexus
~~~

For Database Migrator OrientDB-to-PostgreSQL, Sonatype describes configuring `nexus-store.properties` under `$data-dir/etc/fabric/` and running migration with `--migration_type=postgres` and `--db_url`. Use proper syntax/escaping and protect passwords; never leave JDBC URLs containing secrets in shell history, process listings, or shared logs.

~~~bash
java -Xmx16G -Xms16G -XX:+UseG1GC \
  -XX:MaxDirectMemorySize=28672M \
  -jar nexus-db-migrator-<version>.jar \
  --migration_type=postgres \
  --db_url="jdbc:postgresql://<db-host>:5432/nexus?user=<db-user>&password=<secret>"
~~~

This is a reference shape from Sonatype's guide, not a copy-paste production command. Use proper secret handling and verify whether legacy Java 11 requires JVM export options. After migration, start Nexus at the same pre-migration version to complete post-migration tasks; upgrade only after those tasks finish.

## 11. Instance Migrator: Instance-Level Migration

Instance Migrator is an alternative to Database Migrator when migrating a full OrientDB instance to:

- Self-hosted Nexus Repository target 3.90.2+ per the upgrade paths page.
- Sonatype Cloud.

The 3.70.5 release notes introduce Instance Migrator supporting migration from OrientDB 3.70.5 to these target platforms without service interruption within published scope and conditions. Do not assume zero downtime for every topology, plugin, external integration, or cutover method; read the tool's operational behavior, prerequisites, network/credential requirements, and validation plan.

Before choosing Instance Migrator:

1. Confirm the 3.70.5 source and license/support conditions.
2. Confirm the target version/Cloud destination is in the support matrix.
3. Inventory all repositories, blob stores, identities, realms, and plugins.
4. Read the migrator's configure/run/operational behavior procedure.
5. Test with production-equivalent data and measure actual duration and impact.
6. Prepare cutover, DNS/client endpoints, rollback, and acceptance matrix.

Do not use Database Migrator commands in an Instance Migrator workflow. They are two distinct tools with different scopes, packaging, and operational behavior.

## 12. Post-Migration Tasks Are Mandatory

Even after Nexus starts, migration is not considered complete until post-migration tasks finish.

Sonatype describes tasks such as:

- Rebuilding repository browse.
- Rebuilding repository search.
- Rebuilding Helm metadata when using that format.
- Steps normalizing components/versions and migrating blob-store metrics to the new datastore.

States that may appear in task logs include:

~~~text
repository.rebuild-index
create.browse.nodes
repository.yum.rebuild.metadata
component.normalize.version
repository.metrics.blob.size.copy
file.blobstore.metrics.datastore.migration
~~~

**Do not restart the instance while browse/search rebuilds and post-migration tasks are running.** Restarting at this point can corrupt browse/search indexes or prolong recovery.

Keep Nexus in controlled maintenance mode; do not open full consumer/publisher traffic simply because UI login succeeds.

## 13. Architectural and Feature Changes to Evaluate

Database migration can alter behavior or feature availability:

| Item | What to Consider |
| --- | --- |
| Legacy HA-C | Not supported with PostgreSQL; evaluate target resilient/HA architecture |
| Community formats | Not supported on PostgreSQL per current documentation; define replacement/migration plan |
| Bower | Format has been removed |
| External plugins | Plugins accessing database or repository internals need PostgreSQL-compatible versions |
| Backup/restore | OrientDB backups are incompatible with PostgreSQL; build new backup procedures |
| Custom scripts | Scripts reading OrientDB files/internal APIs may break |
| Search/browse | Must wait for rebuilds to finish and re-test API/UI/clients |
| Metrics/identity | Ensure node ID, metrics, and integrations are carried over per guidance |

Do not check only whether packages can be downloaded. Verify repository types, plugin functions, task schedules, authentication realms, permissions, search/browse APIs, backup jobs, monitoring, and HA behavior.

## 14. Rollback and Limits of Reverting to OrientDB

Sonatype describes database migration as one-way and non-destructive to the original OrientDB database during the migrator step; the remaining source database can serve as a recovery point. However, once the new Nexus starts, the database and blob stores begin to diverge as uploads/deletes/metadata changes occur.

Therefore:

- Do not treat the remaining old OrientDB directory as a complete rollback.
- To revert, stop Nexus and restore blob stores from the backup matching the OrientDB recovery point per Sonatype guidance.
- Artifacts uploaded/deleted after cutover may not exist at the old recovery point.
- Do not merge a new database with an old blob store through ad-hoc filesystem operations.
- Define RPO, rollback window duration, and how write traffic is handled during cutover.

~~~mermaid
flowchart TD
    A["Pre-migration backup: OrientDB + blob stores"] --> B["Migrator creates target DB"]
    B --> C["Start target Nexus"]
    C --> D{"Any writes/deletes after cutover?"}
    D -->|No| E["Rollback can use old recovery point per runbook"]
    D -->|Yes| F["DB and blob store have diverged"]
    F --> G["Stop target + restore blob stores matching OrientDB backup"]
    G --> H["Revert config/start legacy version and reconcile per guidance"]
~~~

Rollback must be rehearsed before production with clear decisions on traffic freeze/write handling. Once the target database accepts live transactions, reverting to OrientDB requires synchronized restoration from backups, not merely deleting a property and restarting.

## 15. Safe Handover and Migration Procedure

Recommended runbook for a team taking over the system:

1. **Discover:** identify Nexus/OrientDB/Java versions, data directory, database, and blob stores.
2. **Contain risk:** restrict exposure, admin access, and unnecessary changes during assessment.
3. **Inventory:** repositories/formats, plugins, realms, tasks, clients, HA, and integrations.
4. **Assess:** check corruption, backup validity, capacity, feature compatibility, and edition constraints.
5. **Choose path:** Database Migrator vs. Instance Migrator, H2 vs. PostgreSQL/Cloud.
6. **Rehearse:** run on a production-equivalent data copy; measure duration, failure modes, and resource usage.
7. **Freeze/change window:** stop or restrict write traffic per migrator runbook.
8. **Backup:** save OrientDB exports, blob stores, configuration, secrets, and recovery evidence in an independent location.
9. **Migrate:** run the right migrator/package/version/Java per Sonatype documentation.
10. **Post tasks:** wait for browse/search/metadata/index/metrics migrations to finish; do not restart mid-process.
11. **Validate:** login, auth, permissions, Online repositories, downloads, publish canary, checksums, and client workflows.
12. **Upgrade:** only after migration and validation tasks pass; follow Java/version compatibility matrix.
13. **Cutover:** open traffic in phases, monitor logs/metrics, and maintain the rollback window.
14. **Retire legacy:** archive/delete OrientDB backups and legacy files per retention/security policy only after recovery approval.

## 16. Checklist When Inheriting an OrientDB Instance

| Status | Check | Evidence |
| --- | --- | --- |
| ☐ | Confirm 3.70.x version and exact build | UI/system info/startup log |
| ☐ | Confirm database is truly OrientDB | Database info/config/log |
| ☐ | Record Java vendor/version and launch options | Process/service/container config |
| ☐ | Identify data directory and blob stores | Mount/path/bucket inventory |
| ☐ | Verify database + blob store backups | Backup timestamp/restore test |
| ☐ | Check OrientDB health/corruption | Migrator healthcheck with proper input |
| ☐ | Inventory repositories/formats/group members | Repository export/list |
| ☐ | Inventory users/roles/realms/anonymous | Security configuration |
| ☐ | Inventory plugins and database dependencies | Plugin matrix/vendor confirmation |
| ☐ | Inspect HA-C and external integrations | Architecture diagram/runbook |
| ☐ | Select Database Migrator/Instance Migrator | Target/version/edition support matrix |
| ☐ | Rehearse migration on a clone | Test report/log/resource profile |
| ☐ | Prepare rollback and traffic freeze | Approved change/recovery plan |
| ☐ | Assign owner and maintenance window | Change record |

## 17. Hands-On Exercise: Assessing a Legacy Nexus Before Migration

**Context:** A Platform team takes over Nexus Repository 3.70.x running Java 11 with OrientDB, Maven hosted/proxy/group repositories, Docker hosted, LDAP, and an older external plugin. The team wants to move to a modern self-hosted release.

### Task A — Identify Architecture
1. Record running version/build, edition, and Java runtime.
2. Confirm the database engine via runtime info/configuration/logs.
3. Identify the data directory, OrientDB files, and separate blob stores.
4. Record `nexus.properties` and `nexus-store.properties` if present, masking secrets.
5. Diagram the application, database, blob stores, reverse proxy, and external services.

### Task B — Assess Compatibility
1. Inventory repository formats and group membership.
2. Identify whether any formats are unsupported on a PostgreSQL target.
3. Check whether the external plugin accesses the database/internal content.
4. Assess HA-C, LDAP/SSO, service accounts, and custom tasks.
5. Select target database and target Nexus version based on edition/license.

### Task C — Build Migration Plan
1. Upgrade source OrientDB to 3.70.5 per supported procedure.
2. Choose Database Migrator or Instance Migrator based on target.
3. Confirm Java 8/11 for the OrientDB phase and target runtime post-migration.
4. Build backup/checksum inventory and clone rehearsal.
5. Document post-migration tasks, cutover, and rollback gates.

### Task D — Lab Acceptance Testing
1. Execute migration per the chosen runbook.
2. Monitor migrator logs and post-migration tasks.
3. Confirm no restarts occur while browse/search rebuilds run.
4. Test admin login, LDAP, CI reader, and publisher.
5. Download Maven/Docker artifacts and compare checksums/digests.
6. Publish canary to a test hosted repo and read back.
7. Test plugin replacement, search/browse, tasks, backup/restore, and monitoring.

### Acceptance Record

| Field | Data to Record |
| --- | --- |
| Source | Nexus version/build, edition, OrientDB version |
| Runtime | Java vendor/version, JVM options |
| Data | Data directory, DB size, blob stores/size |
| Features | Formats, HA-C, plugins, realms, tasks |
| Backup | Export files, blob backup, timestamp, checksum |
| Target | Migrator type, Nexus version, H2/PostgreSQL/Cloud |
| Compatibility | Unsupported formats/plugins/features and disposition |
| Migration | Tool version, command/config reference, logs, duration |
| Post tasks | Browse/search/metadata/index/metrics task results |
| Validation | Login, read/write auth, downloads, publish canary, digest |
| Rollback | Recovery point, blob restore plan, RPO/RTO |
| Approval | Service owner, platform owner, security owner, sign-off |

### Self-Assessment Questions
1. What types of data does OrientDB hold in the legacy Nexus architecture?
2. Why is a database backup alone insufficient to recover Nexus?
3. Which Nexus version line is the last to support OrientDB?
4. Why shouldn't you upgrade to Java 17 before migrating off OrientDB?
5. How do you confirm the runtime uses OrientDB without relying solely on filenames?
6. How do Database Migrator and Instance Migrator differ in scope?
7. When is Instance Migrator appropriate for self-hosted or Cloud targets?
8. What feature/plugin limitations must be checked when moving to PostgreSQL?
9. Why does Community Edition have a different PostgreSQL path than Pro in legacy Database Migrator?
10. What does `--healthcheck` do and what input limitation does it have?
11. Which post-migration tasks must finish before continuing upgrades?
12. Why does keeping the old OrientDB directory not guarantee rollback once the target has received write traffic?

## 18. Key Takeaways

- **OrientDB is the legacy architecture of Nexus Repository 3.** The 3.70.x line is the last supporting it; 3.71.0+ does not support OrientDB.
- Sonatype marked OrientDB officially sunset on January 9, 2026; plan migration to H2/PostgreSQL or a supported target.
- Verify the database engine via runtime/config/logs and deployment inventory; do not change database properties during discovery.
- Keep Java 8/11 while the source remains on OrientDB; Database Migrator requires OpenJDK. Switch Java to the target's version after migration.
- Upgrade the source to 3.70.5 before using current OrientDB migration paths.
- Database Migrator is for changing the database of a self-hosted instance; Instance Migrator suits self-hosted targets 3.90.2+ or Sonatype Cloud per current documentation.
- Pro can migrate directly to PostgreSQL via legacy Database Migrator; Community requires H2 first and only gets a PostgreSQL path in releases after 3.77.0.
- DB and blob store backups must share the same recovery point; inventory plugins, formats, HA-C, realms, and scripts before cutover.
- Post-migration browse/search/metadata/metrics tasks must complete; do not restart mid-process, and upgrade only afterward.
- Rollback after write traffic requires restoring blob stores matching the OrientDB recovery point; the remaining old database alone does not constitute a complete rollback.

## References

- [Sonatype — Nexus Repository Database Options](https://help.sonatype.com/en/database-options.html)
- [Sonatype — Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html)
- [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html)
- [Sonatype — What to Choose: Instance Migrator or Database Migrator](https://help.sonatype.com/en/what-to-choose-instance-migrator-or-database-migrator.html)
- [Sonatype — Nexus Repository 3.70.x Downloads with OrientDB](https://help.sonatype.com/en/orientdb-downloads.html)
- [Sonatype — Nexus Repository 3.70.0–3.70.5 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-70-0-release-notes.html)
- [Sonatype — Reverting Back to OrientDB](https://help.sonatype.com/en/reverting-back-to-orientdb.html)
- [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)
