# Reading Release Notes, Security Advisories, and Supported Upgrade Paths

## 1. Why Read Documentation Before Upgrading?

Upgrading Sonatype Nexus Repository impacts the application, database, Java runtime, web server configuration, repository metadata, blob stores, authentication, and CI/CD integrations. A new version may add features, fix bugs, or patch vulnerabilities, but it may also change Java requirements, database schemas, endpoints, truststores, repair tasks, or client behavior.

A plan based solely on downloading a new binary and restarting can lead to:
- The database no longer being supported by the target version.
- H2 data not being exported using the proper procedure or having exceeded the supported import version range.
- An incompatible Java runtime.
- Certificates used for proxies, LDAP, or SAML disappearing after switching runtimes.
- Custom Jetty/HTTPS configurations failing to start.
- Repository metadata needing to be rebuilt while mandatory tasks were not run.
- Internal plugins or scripts being incompatible.
- Database Migrator generating invalid metadata or breaking OCI repository pulls.
- Being unable to roll back by reinstalling the old binary because the database/data directory has already been updated.

Therefore, the first step is not picking a maintenance window. The operator must determine the **Sonatype-supported upgrade path from the exact source version to the target version**, read every release note along that path, check security advisories, and rehearse the procedure on a production copy.

This lesson belongs to the **Upgrades and Migration** chapter, within the module on operating Sonatype Nexus Repository to manage, distribute, and control artifacts in build/release pipelines. The content explains how to read release notes, where to look up advisories, how to identify breaking changes, how to select the right migrator for each scenario, and how to build an evidence-backed upgrade plan.

### Learning Objectives

After this lesson, learners will be able to:

1. Collect the current version, database, Java runtime, edition, and deployment topology.
2. Read release notes in sequence from source to target.
3. Check Known Issues & Upgrade Guidance and security advisories before selecting a target.
4. Identify key upgrade thresholds such as Nexus 3.71, 3.81, 3.85, and 3.87.
5. Choose between Instance Migrator, Database Migrator, or a standard upgrade procedure.
6. Plan dedicated handling paths for legacy OrientDB and older H2 databases.
7. Distinguish an application upgrade from a database, blob store, or instance migration.
8. Test the upgrade, build a backup/rollback strategy, and perform post-upgrade acceptance validation.

> **Version Note:** Sonatype documentation is updated regularly. The milestones and advisories below are key examples based on current documentation at the time of writing; before each deployment, you must check the latest Upgrade Paths, Release Notes, Version Status, and Known Issues pages for your specific target. Do not treat examples in this lesson as permission to skip guidance for your running version.

## 2. Inventory Before Checking Upgrade Paths

You cannot select an upgrade path without knowing the exact current instance.

### 2.1. Information to Collect

| Category | Information | Verification Method |
|---|---|---|
| Nexus | Full version/build | UI/System Information, startup log, or API |
| Edition/license | Community/Pro/Pro+ or corresponding entitlement | UI/license and contract |
| Database | OrientDB, H2, or PostgreSQL; DB version | Configuration and database administration |
| Java | Bundled or external JVM; Java version | Startup log, service environment |
| Deployment | Standalone, Docker, Kubernetes/HA | Deployment manifest/service |
| Storage | File, S3, Azure, blob store group | Blob Stores UI and infrastructure config |
| Network | Reverse proxy, TLS termination, custom Jetty | Ingress/load balancer and configuration files |
| Security | LDAP, SAML, certificates, truststore, secrets | Capability/configuration inventory |
| Plugins | Third-party plugins and versions | Plugin directory/inventory |
| Repositories | Format, type, count, metadata tasks | Repository inventory |
| Integrations | CI, package managers, Docker clients, REST scripts | Pipeline and application config |
| Data size | Database, blob count, blob bytes | DB/storage metrics |

Record changes not managed by IaC as well: manually edited configuration files, certificates imported into the Java truststore, startup scripts, custom JVM options, symlinks, mounts, and service environment variables.

### 2.2. Distinguishing the Install Directory and Data Directory

Nexus has an install directory containing binaries, libraries, and configurations bundled with the installation; the data directory contains the database, repository data, and state that must be preserved. For archive-based upgrades, you typically install/extract the new version into a separate install directory, then configure the service to run the new binary with the existing data directory following the supported procedure.

Do not extract the new version over a running install directory. Do not delete the data directory to do a "clean install." Verify the exact actual paths in the service file/environment before making changes.

### 2.3. Establishing a Baseline

Save a pre-upgrade baseline:
- Nexus version and database backend.
- Java runtime and truststore.
- All repository IDs/types/formats/online statuses.
- Blob store mappings and metrics.
- Users/roles/realms/capabilities.
- Custom configurations and plugins.
- Request rate/error/latency baseline.
- Task inventory and task results.
- Sample component/asset paths and checksums.

The baseline enables post-upgrade comparison and supports rollback decisions.

## 3. Reading Release Notes in the Right Order

### 3.1. Do Not Read Only the Target Release Notes

If upgrading from 3.70.5 to a new version, read the release notes for every threshold crossed along the path, database/runtime changes, and related Known Issues. A change in 3.81 or 3.87 can still affect you even if your target version is 3.98.

Reading procedure:
1. Open Nexus Repository Upgrade Paths.
2. List every version threshold between source and target.
3. Open the special instructions for each threshold.
4. Open the release notes for the target version and intermediate releases along the path as guided.
5. Read Known Issues & Upgrade Guidance at the end of the release notes.
6. Look up security vulnerabilities/advisories by product and CVE.
7. Cross-check against your database, Java, edition, and deployment topology.
8. Record applicability conditions, post-upgrade tasks, and acceptance evidence.

### 3.2. Change Extraction Table

When reading a release note, convert the content into an impact table instead of keeping unstructured notes:

| Field | Question |
|---|---|
| Version/Build | Which release introduced the change? |
| Breaking change | Which configuration, API, DB, or client is affected? |
| Security | Is there a CVE/advisory or certificate trust change? |
| Database | Is there a schema migration, DB version change, or data task? |
| Runtime | Which Java/JDK is supported/bundled? |
| Web/Network | Did Jetty, HTTPS, URL parsing, proxy, or TLS change? |
| Repository | Did format, metadata, search, or browse tree behavior change? |
| Operational task | Is there a mandatory task to run after upgrading? |
| Known issue | Is there a condition that makes the target unsuitable? |
| Mitigation | What preparation or changes are needed before/after upgrading? |
| Validation | Which test proves the change has been handled? |

Each row should include a link to the official Sonatype source or CVE/advisory and an assigned owner.

### 3.3. Release Notes and Security Advisories Are Separate Sources

Release notes describe changes by version; security advisories describe scope of impact, affected conditions, and remediation. A release note might only summarize a CVE while the advisory explains which configuration needs to be checked.

When reviewing security:
- Search for CVEs affecting Nexus Repository, Java/runtime, Jetty, and related dependencies.
- Identify affected versions and fixed versions.
- Read exploitability/configuration conditions.
- Check mitigations/workarounds if you cannot upgrade immediately.
- Determine whether secrets, certificates, or tokens need to be rotated.
- Record when the advisory was last updated.
- Do not assume a version is "safe" merely because it is newer than your running version; check advisories and known issues for the exact release.

If multiple CVEs exist, prioritize by exploitability, exposure, privilege requirements, impact, and mitigability. Target selection must still follow a supported upgrade path.

## 4. Key Upgrade Thresholds to Identify

The following changes are representative examples in the history of Nexus Repository 3. They illustrate why you must read the upgrade path rather than just installing the newest version.

### 4.1. Nexus 3.71: Dropping OrientDB and Java 8/11

Nexus Repository 3.70.x is the final release line supporting embedded OrientDB and Java 8/11. Starting from 3.71.0:
- OrientDB is no longer supported.
- Java 8 and Java 11 are no longer supported.
- Instances using OrientDB must migrate the database before moving past 3.70.x.
- H2 has a major version change and requires the corresponding export/import procedure.
- PostgreSQL deployments must move to Java 17 when upgrading past the 3.70 milestone per Sonatype guidance.

Do not upgrade an OrientDB instance directly from 3.70.x to 3.71+ by swapping the binary. You must complete migration to a supported database using the proper tool and version.

### 4.2. Legacy H2: Export/Import and Version Limits

H2 1.x from older releases cannot be treated as H2 2.x in newer releases. Sonatype instructs:
1. Upgrade the legacy H2 instance to 3.69.0 along a supported path.
2. Run Admin - Export SQL database to script.
3. Verify the SQL export is completely generated in the database directory.
4. Upgrade Java as required by the path.
5. Upgrade to a 3.70.x version within the supported import range.
6. Complete importing the exported database before upgrading beyond the supported import version range.

Current documentation states that importing an upgraded H2 database is only supported on Nexus 3.70.0–3.87.1 and must be completed before upgrading beyond this range. Do not defer the import step and continue upgrading to a newer version.

For large H2 databases, evaluate limits and recommendations to migrate to PostgreSQL; do not treat embedded H2 as suitable for every production workload.

### 4.3. Nexus 3.78 and 3.81: Jetty Changes

Milestones to review:
- 3.78.0 removes the jetty-rewrite module; custom rewrite rules in Jetty config must be reviewed.
- 3.81.0 transitions from Jetty 9 to Jetty 12.
- Custom Jetty configurations, HTTPS served directly by Nexus, and custom request logs may require updates.
- Dropwizard metric keys related to Jetty were renamed; dashboards/parsers need updates.

If TLS is terminated at a reverse proxy, still check proxy configuration, forwarded headers, URI/context paths, and health checks. If Nexus serves HTTPS directly, verify the keystore path and class/config syntax compatible with the new Jetty version.

### 4.4. Nexus 3.85: Rebuilding Repository Search

Starting from 3.85.0, the Upgrade Paths documentation requires running the **Repair - Rebuild repository search** task after upgrading. Until the task completes, search results may be incomplete or inaccurate.

Add this task to your post-upgrade checklist; do not validate search with a single query before the rebuild finishes. The task can generate load, so account for it in the maintenance window and monitor runtime/logs.

### 4.5. Nexus 3.87: Bundled Java 21 and Truststore

Starting from 3.87.0, official installers/images include a bundled Java 21 runtime. Normally you do not need to upgrade system Java if using the default bundled runtime. However:
- If the instance forces an external JVM via APP_JAVA_HOME or INSTALL4J_JAVA_HOME_OVERRIDE, you must verify a compatible Java version.
- The default Java truststore from previous installations is not automatically reused.
- Previously imported certificates for proxy repositories, LDAP, or SAML must be reconfigured or provided to the new runtime.
- JVM metrics may change between Java versions.

This is one of the most critical checks for organizations with internal CAs or proxies/LDAP using private certificates. Inventory certificate aliases/chains before upgrading and test live connections after switching runtimes.

## 5. Upgrade Path Selection Workflow

~~~mermaid
flowchart TD
    A["Inventory source Nexus"] --> B{"Database backend?"}
    B -->|"OrientDB"| C["Stay on 3.70.x path and migrate database/instance"]
    B -->|"H2"| D{"H2 1.x / Nexus <= 3.69?"}
    B -->|"PostgreSQL"| E["Check version thresholds and DB compatibility"]
    D -->|"Yes"| F["3.69 export SQL then supported import workflow"]
    D -->|"No"| G["Check current H2 and target compatibility"]
    C --> H{"Migration target?"}
    H -->|"Self-hosted 3.90.2+"| I["Evaluate Instance Migrator"]
    H -->|"Other self-hosted DB change"| J["Evaluate Database Migrator"]
    F --> K["Check target path, Java and release notes"]
    G --> K
    E --> K
    I --> L["Rehearse migration on a copy"]
    J --> L
    K --> M["Review every threshold and advisory"]
    L --> M
    M --> N["Backup, maintenance window, upgrade"]
    N --> O["Post-upgrade tasks and client validation"]
~~~

The decision tree helps identify the branch. It does not replace the official Upgrade Paths table. If your source/target does not exactly match a documented scenario, pause to verify with documentation or Sonatype Support before proceeding.

## 6. Distinguishing Upgrade, Database Migration, and Instance Migration

| Activity | Goal | Tool/Path |
|---|---|---|
| Application upgrade | Change Nexus version on the same deployment/data path | Upgrade procedure for standalone/HA |
| Database migration | Convert database schema/data between H2 and PostgreSQL in a self-hosted instance | Database Migrator |
| Instance migration | Move configuration and hosted content from a source instance to a target instance | Instance Migrator |
| Blob storage migration | Move repositories/blobs to another backend or store | Dedicated task/storage procedure |
| Nexus 2 → Nexus 3 migration | Migrate product/architecture from older major version | Upgrade Wizard/tool per Sonatype-specified version |

Do not use Database Migrator when the goal is moving all configuration/content between two instances. Conversely, do not use Instance Migrator merely to switch the database backend within a single self-hosted instance.

### 6.1. Database Migrator

Database Migrator is a database-level migration tool that runs offline. Per Sonatype documentation:
- Used when changing the database for a self-hosted deployment.
- Both source and target instances must be shut down during migration.
- Migrates schema/metadata between supported database backends.
- Runs once; lacks live asset polling resumability.
- Requires a migrator version corresponding to the supported source/Nexus release.
- Environment-specific tasks/paths may need to be recreated on the target.

Before running, read the migration matrix and known issues for the exact Database Migrator version. Do not assume "H2↔PostgreSQL supported" means every repository format is safe in every migrator release.

**Critical Known Issue:** Sonatype currently documents a bug in Database Migrator 3.94.0–3.98.0 affecting OCI repositories when migrating databases between H2 and PostgreSQL. OCI-related tables may not be migrated properly; pulls from hosted/proxy/group repositories may return HTTP 500 or data may be missing/corrupted in the migrated database. The source database is unaffected. Documentation currently notes no workaround; if the instance has OCI repositories, do not use Database Migrator within the affected version range for this scenario. Check current advisories before selecting a migrator.

### 6.2. Instance Migrator

Instance Migrator is a CLI tool that transfers configuration and hosted repository content from a source instance to a target instance:
- Both source and target are running.
- Uses the REST API.
- Exports configuration-as-code and applies configuration to the target.
- Migrates hosted assets progressively with parallel transfer.
- Provides state tracking, logging, and resume/retry capability.
- Can continue polling to capture new content during migration.

Key limitations:
- Instance Migrator transfers hosted repository content; it does not migrate proxy repository cached content.
- The target must be prepared with the proper version/edition/database.
- Source and target require appropriate access/credentials.
- Verify repository configurations and external integrations on the target.
- Migration state/logs must be protected.

Per current documentation, Instance Migrator supports:
- OrientDB self-hosted Nexus 3.70.5 to Nexus Repository Cloud.
- OrientDB self-hosted 3.70.5 to self-hosted H2 or PostgreSQL 3.90.2 or later.

Documentation requires Java 25 for the current Instance Migrator. This is a requirement of the tool itself, not an indication that the Nexus server must run Java 25. Check the downloaded migrator version and exact requirements at execution time.

### 6.3. Quick Comparison

| Characteristic | Instance Migrator | Database Migrator |
|---|---|---|
| Transfers from source instance to target | Yes | No, focuses on database |
| Transfers configuration | Yes | Database metadata; config outside DB handled separately |
| Transfers hosted assets | Yes | Blob storage is not the tool's copy target |
| Transfers proxy cache | No | Depends on storage/data design; not treated as instance migration |
| Source/target online | Yes in supported flows | Offline |
| Resume/state tracking | Yes | No live resumable asset transfer |
| Used when switching H2/PostgreSQL | Not the default choice | Yes, if scenario/version is supported |
| Used for legacy OrientDB | Yes for 3.70.5 source and eligible target | Other scenarios per version/tool |

If the target needs proxy repositories, recreate the remote configuration and let the cache repopulate; verify remote availability and credentials before opening to consumers.

## 7. Legacy OrientDB Procedure

OrientDB must be handled separately because Nexus 3.70.x is the final release line supporting embedded OrientDB.

### 7.1. Before Migration

1. Inventory repositories, components, users/roles, capabilities, blob stores, and plugins.
2. Upgrade source to 3.70.5 per documentation.
3. Verify the source starts cleanly and repositories can read/write.
4. Use compatible Java 8/11 for the OrientDB source phase per documentation; do not switch to Java 17 before completing steps requiring OrientDB.
5. Check license and select target database/edition.
6. Create backups of the database, blob stores, configuration, and node identity per documentation.
7. Clone the environment for rehearsal.

### 7.2. Choosing Target and Migrator

- With Pro and a supported scenario, PostgreSQL target can be evaluated.
- Community Edition at Nexus 3.70.x has migration constraints; documentation states it must pass through H2 at that stage and can migrate to PostgreSQL after upgrading to a release beyond 3.77.0.
- Instance Migrator supports OrientDB 3.70.5 source to self-hosted Nexus 3.90.2+ or Cloud per the matrix.
- For other targets/versions, use Database Migrator when matching a published supported scenario.

Do not mix tools or skip steps based on "similar" versions. Document exact source version, target version, edition, database, migrator version, and Java tool runtime.

### 7.3. After Migration

- Compare repository configurations and hosted component counts.
- Verify users/roles/realms/capabilities.
- Confirm blob stores and sample downloads.
- Verify component/asset metadata.
- Recreate environment-specific task paths, webhooks, URLs, and external integrations if needed.
- Check proxy repositories since cached content is not transferred by Instance Migrator.
- Switch consumers/DNS once the target passes acceptance.
- Keep the source in rollback readiness for the agreed retention period; do not allow both source and target to receive publishes without arbitration.

## 8. Legacy H2 Procedure

H2 has special version thresholds. A condensed diagram:

~~~mermaid
flowchart TD
    A["Nexus with H2 1.x / older release"] --> B["Upgrade to Nexus 3.69"]
    B --> C["Run Export SQL database to script"]
    C --> D["Verify SQL export and backup files"]
    D --> E["Upgrade Java as path requires"]
    E --> F["Upgrade to 3.70.x and import supported H2 data"]
    F --> G["Verify database and Nexus"]
    G --> H["Complete H2 import before upgrading beyond 3.87.1"]
    H --> I["Continue supported upgrade path"]
~~~

Key points:
- The Export SQL database to script task was added in 3.69 to prepare for H2 1.x migration.
- Importing an upgraded H2 database is only supported in the 3.70.0–3.87.1 range per documentation; complete it before upgrading higher.
- After startup and verification, handle temporary SQL/backup files per Sonatype security requirements. Do not delete the active database files.
- Backing up the H2 database does not automatically back up blob stores; protect both.
- If the H2 database is large, consider PostgreSQL per version/edition support.

If an instance has already moved past the required import range without completing the H2 upgrade workflow, stop and determine a recovery/migration path with Sonatype Support. Do not attempt manual import into an undocumented version.

## 9. Checking Security Advisories Before Selecting a Target

### 9.1. Required Sources

| Source | Information |
|---|---|
| Nexus Repository Release Notes | Fixes, breaking changes, known issues per release |
| Nexus Repository Upgrade Paths | Thresholds and mandatory upgrade procedures |
| Sonatype Nexus Repository Versions Status | General availability, extended maintenance, sunset/support dates |
| Sonatype Security Vulnerabilities | CVEs, affected/fixed versions, and severity |
| Important Announcements/Advisories | Certificate, malware, authentication, or configuration incidents |
| Sonatype Support Knowledge Base | Deployment conditions and verified workarounds |

### 9.2. Security Review Checklist

For each advisory:
1. Record the CVE/advisory ID and last updated date.
2. Check the affected version range.
3. Check the configuration conditions required to be affected.
4. Determine instance exposure (Internet/internal, anonymous, admin endpoints).
5. Identify the fixed version and a valid upgrade path to reach it.
6. Document temporary mitigations if you cannot upgrade immediately.
7. Check whether credentials, tokens, or certificates need rotation/revocation.
8. Add regression tests for affected functionality.
9. Record risk acceptance and exception expiration date if deferred.

Do not simply pick the highest version number. The target version must address the risk, fall within support policy, and have a valid upgrade/migration path.

### 9.3. Certificate/Truststore Review

When upgrading to Nexus 3.87+:
- Export an inventory of certificate aliases, subjects, issuers, expirations, and chains.
- Identify certificates imported into the old default Java truststore.
- Identify proxy remotes, LDAP, SAML, or webhooks relying on private CAs.
- Prepare the truststore/config for bundled Java 21 or a supported external Java.
- Test TLS handshakes to each endpoint after upgrading.
- Monitor for PKIX path building/SSL handshake errors in nexus.log.

Do not blindly overwrite the new truststore with the old file. Check the structure/runtime and import certificates using the supported method.

## 10. Pre-Upgrade Preparation

### 10.1. Locking Down Source and Target

Document clearly:
- Full source version/build.
- Full target version/build.
- Database backend/version.
- Java runtime.
- Edition/license.
- Upgrade path URL and migrator/tool version.
- Reviewed release notes/advisories.
- Whether intermediate upgrades or export/import are required.

Do not record "latest" as the target in the change record; record the exact version/build for reproducibility.

### 10.2. Backup and Rollback Strategy

Before upgrading:
- Back up the database using the method appropriate for its backend.
- Back up all blob stores/repository data.
- Back up node ID, configuration, certificates, and external configs.
- Verify backups can be restored.
- Lock in backup timestamp and consistency between database/blobs.
- Prepare the old installation package and service config.
- Clearly note that downgrade is not supported; rollback means restoring the entire matching recovery set.

Sonatype warns that downgrading the Nexus version is not supported; the data directory may have had its schema/index updated during upgrade. Do not simply point the service back to the old binary and expect it to run. You must stop and restore the matching database + blob/config backups per the recovery plan.

### 10.3. Compatibility Checks

- Java version/bundled runtime.
- Database platform and version.
- Operating system/architecture.
- Memory/heap/JVM options.
- File descriptors, disk/inodes, and temporary space.
- Blob store backend/permissions.
- Reverse proxy/Jetty/HTTPS customizations.
- Plugin compatibility.
- Auth realms/LDAP/SAML/certificates.
- Package manager/client compatibility.
- Monitoring parsers/metric names.
- API automation and custom integrations.

### 10.4. Cleanup and State Recording

Before maintenance:
- Check for Running tasks.
- Do not start an upgrade while cleanup/compact/migration/repair tasks are running.
- Assess orphaned uploads or failed tasks.
- Save component counts and blob store metrics.
- Finalize publish/replication freeze times per guidance.
- Notify consumer teams.

## 11. Rehearsing on a Production Copy

The copy must have data, configuration, and scale close to production. The upgrade test is where issues are caught before downtime occurs.

### 11.1. Rehearsal

1. Restore production backups into an isolated environment.
2. Isolate network/hostname to prevent clients from hitting the wrong target.
3. Execute the exact upgrade/migration path.
4. Record the duration of each step.
5. Collect task logs and nexus.log.
6. Run mandatory post-upgrade tasks.
7. Run repository/client validation.
8. Compare counts, checksums, and behavior.
9. Test post-upgrade backups.
10. Rehearse rollback by restoring backups, not downgrading the database.

### 11.2. Test Scenarios

| Scenario | Expected Result |
|---|---|
| Nexus startup | No startup/database errors |
| Database migration | Counts/schema/metadata verified |
| Hosted Maven | POM/JAR resolution/download succeeds |
| npm/NuGet/PyPI/Helm | Package metadata and client operations work properly |
| Docker/OCI | Pull by tag and digest succeeds |
| Proxy | Remote TLS/auth works |
| LDAP/SAML | Login/group mapping works |
| TLS | Valid certificate chain |
| REST API | Integration scripts compatible |
| Search/browse | Rebuild/reindex task completes with accurate results |
| Backup | New backup can be created and restored |
| Monitoring | Metrics/logs/alerts work |

### 11.3. Acceptance Thresholds

Set thresholds in advance:
- No critical repositories offline outside approved exceptions.
- No missing critical components.
- Sample checksums match.
- Error rates and latency return to baseline.
- All required post-upgrade tasks Completed.
- Authentication and permission tests pass.
- Backup pipeline is green.
- Consumer owners sign off.

If a test fails, log the issue, adjust the plan, and rehearse again. Do not use production as the first trial run.

## 12. Executing a Standalone Upgrade

General procedure per Sonatype documentation, always prioritizing specific steps for your source/target:
1. Complete backups.
2. Review pre-upgrade checklist and release notes.
3. Pause content replication if required by architecture.
4. Stop Nexus via service manager and confirm the process has fully stopped.
5. Prepare the new install directory from the distribution matching your platform/version.
6. Compare and migrate necessary configurations to the new installation.
7. Keep the identified data directory intact; do not overwrite data.
8. Update the service script/environment to point to the new installation.
9. Start Nexus.
10. Monitor startup logs, migration tasks, and database behavior.
11. Run post-upgrade tasks.
12. Test repositories, clients, security, and monitoring.

### 12.1. Configuration Comparison

Do not copy the entire old `etc` directory into the new version without reviewing. Compare:
- `nexus.vmoptions`.
- `jetty-https.xml` and keystore paths.
- Request log customizations.
- JVM environment overrides.
- Truststore/certificate config.
- Supported custom properties and feature flags.
- Service wrapper/scripts.
- Proxy/ingress configuration.

Apply each custom setting only after verifying it is still supported by the new version. Do not restore an old Jetty configuration that overwrites security/runtime changes in the new version.

### 12.2. Monitoring the First Startup

The first startup after an upgrade may run migration or reindex tasks. Watch:
- Database schema migration.
- Log ERROR/WARN entries.
- Heap/GC/disk.
- Task states.
- Blob store connectivity.
- Search/browse behavior.
- Plugin load errors.
- Authentication/TLS.

Do not repeatedly restart while migration is running or before understanding the root cause of an error. Read the logs, identify which step is executing, and apply the version-specific runbook.

## 13. Upgrading HA and Container Deployments

### 13.1. HA

HA upgrades must follow the dedicated runbook for your topology/version:
- Identify node coordination and maintenance mode/rolling procedure.
- Verify node version compatibility during a rolling upgrade.
- Check the shared database and blob storage.
- Verify load balancer/drain behavior.
- Pause replication when required by guidance.
- Prevent multiple nodes from running schema migrations out of sequence.
- Monitor cluster/coordination health and individual node logs.
- Return nodes to the load balancer only after passing health checks.

Do not apply a standalone procedure by arbitrarily stopping a node in a cluster. Read the HA upgrade guide for your exact version and operator/platform.

### 13.2. Docker/Kubernetes/Helm

When deploying via image/chart:
- Pin image tags/digests explicitly; do not use unpinned `latest`.
- Cross-check image variant and Java runtime.
- Check persistent volume mounts/paths.
- Preserve proper UID/GID and file permissions.
- Check environment variables and JVM options.
- Back up database/blobs before changing image/chart.
- Review Helm values/operator CRDs and upgrade notes.
- Configure readiness/liveness probes accommodating startup duration.
- Verify the data volume is not newly created or mis-mounted.

If the chart/operator has its own rolling update procedure, follow its version compatibility matrix. Do not change the image tag before rehearsing the database migration path.

## 14. Post-Upgrade Validation

### 14.1. Technical Checks

- Nexus version/build matches target.
- Database is connected with no migration errors.
- Blob stores are operational.
- Node ID and metrics.
- Repositories/realms/capabilities.
- TLS certificates and authentication.
- No recurring errors in logs.
- Task scheduler is running.
- Metrics API/monitoring parsers are compatible.

### 14.2. Post-Upgrade Tasks by Threshold

Examples from Upgrade Paths:
- From 3.48+: rebuild metadata for APT, Helm, and Yum using the specified tasks.
- From 3.41+: handle PyPI indexes per guidance.
- From 3.85+: run Repair - Rebuild repository search.
- Individual release notes may specify additional tasks or migrations.

Do not blindly run every task in the table. Run only tasks applicable to your source/target and existing repository formats. Verify exact task names in your version's UI/API.

### 14.3. Client Smoke Tests

Run tests through the actual endpoints used by consumers:
- Maven dependency resolution and deploy to a test hosted repo.
- npm view/install/publish test package.
- NuGet restore/push test package.
- PyPI pip install/Twine test.
- Helm pull/install chart test.
- Docker/OCI pull by tag/digest.
- Raw download and checksum.
- Group repository resolving members in proper priority order.
- Proxy repository connecting upstream over TLS.

Do not test UI access alone; test the data plane and authentication from actual runners/clients.

### 14.4. Security Acceptance

- Certificates and truststore work.
- Admin/anonymous policies are preserved.
- LDAP/SAML/SSO and role mappings are accurate.
- REST/API clients authenticate properly.
- CVEs/advisories are remediated or exceptions have an owner.
- Secrets/tokens are not exposed in logs.
- Incompatible plugins have been removed/resolved.

## 15. Rollback and Stop Conditions

### 15.1. When to Stop an Upgrade

Stop and do not open traffic if:
- Startup does not complete or database migration errors occur.
- A blob store is missing/inaccessible.
- Critical repositories/components fail to resolve.
- Authentication/authorization is broken.
- Data repair plans have unreviewed scope.
- TLS trust chains fail for critical upstreams.
- Mandatory search/metadata tasks have not finished.
- Backup/consistency cannot be confirmed.

### 15.2. Practical Rollback

Direct binary/database downgrades are not supported. Rollback is a recovery procedure:
1. Stop the target Nexus.
2. Preserve logs and current state data for investigation.
3. Identify the pre-upgrade recovery point.
4. Restore the database and blob stores from the same recovery set.
5. Restore necessary node ID/configuration.
6. Start the source version with its matching dataset.
7. Smoke test and return consumers.
8. Document that data generated after the recovery point may be lost.
9. Investigate root cause and update the rehearsal.

If both source and target received writes after migration, identify the authoritative copy and avoid split-brain/dual-publish before rolling back.

### 15.3. Go/No-Go Decision

| Criterion | Go | No-go |
|---|---|---|
| Supported path | Source→target confirmed | Missing intermediate steps or unsupported |
| Security | Advisories/known issues reviewed | Unresolved blocker present |
| Database | Backend/schema/migrator aligned | OrientDB/H2 workflow incomplete |
| Java | Compatible runtime and truststore ready | Java/certificates unverified |
| Backup | Restore test passed | No viable recovery set |
| Rehearsal | Production copy passed acceptance | Unresolved critical errors |
| Configuration | Custom settings reconciled | Unclear Jetty/plugin/secret paths |
| Operations | Owner/runbook/change window ready | No operator/escalation assigned |
| Rollback | Restore plan and RPO accepted | Only planning binary downgrade |

## 16. Lab: Reading Release Notes and Building an Upgrade Plan

### Prerequisites

- A lab Nexus or non-production data copy.
- Known source version, database backend, and Java runtime.
- Access to Sonatype Release Notes, Upgrade Paths, and Security Advisories.
- A backup/restore environment if practicing the actual upgrade.
- An inventory checklist and change record template.

### Step 1 — Inventory Source

Record version/build, edition, database, Java, blob stores, deployment topology, Jetty/TLS customizations, truststore, plugins, and repository formats.

### Step 2 — Choose Target and Read Path

Select a specific target. Look up Nexus Repository Upgrade Paths. Record every threshold and special procedure to cross. Do not record the target as `latest`.

### Step 3 — Read Release Notes/Advisories

Create a table of breaking changes, CVEs/security fixes, known issues, Java/DB changes, required tasks, and validations. Also check Security Vulnerabilities/Versions Status.

### Step 4 — Select Migration Tool if Needed

If changing databases or instances, use the decision matrix to select Database Migrator or Instance Migrator. Check source/target versions, edition, format support, OCI repositories, migrator Java version, and proxy content limitations.

### Step 5 — Rehearse

Restore backups onto an isolated environment. Execute the exact upgrade path, measure duration, run post-upgrade tasks, and execute client smoke tests. Record all discrepancies.

### Step 6 — Go/No-Go

Verify backups, security, supported path, certificates, plugins, tasks, target capacity, and rollback. Have the owner approve rehearsal results.

### Step 7 — Write Runbook

Specify accurately:
- Source/target versions.
- Release note/advisory links.
- Upgrade/migration steps and order.
- Stop/go checkpoints.
- Backup/restore IDs.
- Owner/time window.
- Validation commands/clients.
- Rollback triggers and recovery procedure.

### Upgrade Assessment Template

| Field | Value |
|---|---|
| Source version/build | |
| Target version/build | |
| Edition/license | |
| Database backend/version | |
| Java runtime | |
| Deployment topology | |
| Blob store types | |
| Repository formats | |
| Upgrade path URL | |
| Intermediate versions/tasks | |
| Release notes reviewed | |
| Security advisories/CVE | |
| Known issues | |
| Migrator/tool version | |
| Java/truststore changes | |
| Jetty/TLS customization | |
| Plugins/integrations | |
| Backup/restore rehearsal | |
| Post-upgrade tasks | |
| Smoke test results | |
| Go/no-go approver | |
| Rollback recovery point | |

Do not record tokens, passwords, private keys, or secrets in the assessment.

## 17. Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Target fails to start with OrientDB | OrientDB is no longer supported after 3.70.x | Return to supported migration path; do not bypass database requirement |
| H2 database import fails | Exceeded import window, missing SQL export, or missing files | Check 3.69 source export and 3.70.0–3.87.1 import limit; contact Support if outside path |
| Java runtime error | Wrong external Java version or environment override | Check bundled/external JVM and compatibility matrix |
| LDAP/proxy TLS fails after 3.87 | Old truststore not automatically reused | Import/reconfigure certificates for the new runtime and test chain |
| Jetty fails to read config | Custom Jetty 9/rewrite syntax incompatible | Compare config against 3.78/3.81 guidance |
| Search results missing after upgrade | Search rebuild task not run since 3.85+ | Run Repair - Rebuild repository search and verify |
| OCI pull HTTP 500 after DB migration | Database Migrator 3.94.0–3.98.0 known H2/PostgreSQL issue | Halt migration, keep source, choose confirmed version/path; no workaround per advisory |
| Proxy cached artifacts missing after Instance Migrator | Instance Migrator does not transfer proxy repository content | Recreate remote config and let cache repopulate; verify upstream |
| Plugin fails to load | Plugin does not support version or PostgreSQL mode | Check compatibility, remove/replace unsupported plugins |
| Downgrade does not work | Database/data directory already upgraded | Restore full pre-upgrade backup; do not just swap binaries |
| API automation fails after upgrade | Endpoints/permissions/schemas changed | Read new OpenAPI/REST API release docs and update clients |
| Metrics dashboard missing series | Jetty/Java metric keys changed | Update parsers/dashboards per release notes |
| Container restart loop | Wrong volume/permissions/runtime/values | Check pod logs, UID/GID, mounts, Java, and readiness probes |

## 18. Documentation Review and Upgrade Approval Checklist

### Documentation Review
- [ ] Full source and target version/build known.
- [ ] Upgrade Paths and all special thresholds crossed have been read.
- [ ] Target release notes read.
- [ ] Known Issues & Upgrade Guidance read.
- [ ] Security Vulnerabilities/advisories read.
- [ ] Support status and edition requirements confirmed.
- [ ] Mandatory post-upgrade tasks documented.

### Compatibility and Migration
- [ ] Database backend supported by target.
- [ ] OrientDB migrated before 3.71+.
- [ ] H2 export/import completed within supported range.
- [ ] Database Migrator/Instance Migrator matches scenario/version.
- [ ] OCI repositories reviewed against migrator advisory.
- [ ] Java runtime and truststore checked.
- [ ] Jetty/HTTPS/metrics customizations checked.
- [ ] Plugins and integrations confirmed compatible.

### Readiness and Validation
- [ ] Database/blob/config/node ID backups confirmed restorable.
- [ ] Rehearsal on production copy passed.
- [ ] Downtime and RPO/RTO accepted.
- [ ] Go/no-go and rollback criteria approved.
- [ ] Post-upgrade tasks completed.
- [ ] Client smoke tests by format passed.
- [ ] Security/auth/TLS and monitoring passed.
- [ ] Owner signed off that service is restored.

## 19. Self-Check Questions

**Question 1.** Why must you read the entire upgrade path instead of only the target release notes?

*Hint:* Thresholds between source and target may require database export/import, Java upgrades, Jetty configs, or mandatory rebuild tasks.

**Question 2.** From Nexus 3.71 onward, why can an OrientDB instance not simply swap binaries?

*Hint:* 3.70.x is the last release line supporting OrientDB; you must migrate the database to a supported backend before upgrading past the threshold.

**Question 3.** What special step does the legacy H2 workflow have and what is the import limit?

*Hint:* Upgrade to 3.69, export SQL database to script, then import along the supported path; current documentation limits upgraded H2 import to 3.70.0–3.87.1.

**Question 4.** From Nexus 3.87 onward, what must operators watch out for regarding the Java truststore?

*Hint:* Official installers/images bundle Java 21 and the old default truststore is not automatically reused; internal certificates must be re-provided.

**Question 5.** When do you use Instance Migrator vs. Database Migrator?

*Hint:* Instance Migrator transfers configuration and hosted content between instances; Database Migrator changes the database schema/backend within a self-hosted deployment.

**Question 6.** Does Instance Migrator transfer proxy cache?

*Hint:* No. Recreate the remote repository configuration and let the cache repopulate.

**Question 7.** Why does Database Migrator 3.94.0–3.98.0 require caution if OCI repositories exist?

*Hint:* Sonatype documents a bug migrating OCI tables when switching H2/PostgreSQL, potentially causing HTTP 500 or corrupted data; there is currently no workaround per advisory.

**Question 8.** Can you roll back by reinstalling the old Nexus binary?

*Hint:* No. Downgrade is not supported; you must restore the database, blob stores, and configuration from a pre-upgrade recovery set.

**Question 9.** What important post-upgrade task applies when upgrading to 3.85+?

*Hint:* Repair - Rebuild repository search; search may be incomplete/inaccurate until the task finishes.

### Lesson Takeaway

A safe upgrade starts with **source inventory → supported upgrade path → release notes/advisories → rehearsal → backup → execution → post-upgrade validation**. In particular, handle OrientDB before 3.71, legacy H2 export/import, Jetty 12 from 3.81, search rebuild from 3.85, and Java 21/truststore from 3.87 separately. Choose the right Database Migrator or Instance Migrator for your goal; check the OCI migration advisory and all known issues before moving data. Binary downgrade is not rollback: rollback is restoring the database, blob stores, and configuration from a verified recovery set.

## 20. References

1. [Sonatype – Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): version thresholds, special procedures, and post-upgrade tasks.
2. [Sonatype – Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): pre-upgrade checklist, backup, standalone upgrade, and post-upgrade validation.
3. [Sonatype – 2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): release notes and known issues by release line.
4. [Sonatype – Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): OrientDB sunset, H2 export/import, and Java changes.
5. [Sonatype – Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java 21 from 3.87 and external Java compatibility.
6. [Sonatype – Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): Database Migrator scenarios and 3.94.0–3.98.0 OCI known issue.
7. [Sonatype – Instance Migrator](https://help.sonatype.com/en/instance-migrator.html): OrientDB 3.70.5 migration, target requirements, configuration/hosted asset transfer, and tracking.
8. [Sonatype – What to Choose: Instance Migrator or Database Migrator](https://help.sonatype.com/en/what-to-choose---instance-migrator-or-database-migrator.html): decision matrix and proxy content limitations.
9. [Sonatype – Nexus Repository Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html): lifecycle, GA, extended maintenance, and support status.
10. [Sonatype – Security Vulnerabilities](https://help.sonatype.com/en/sonatype-security-vulnerabilities.html): product security advisories and affected/fixed versions.
11. [Sonatype Support – Best Practices for Upgrading Nexus Repository 3](https://support.sonatype.com/hc/en-us/articles/24148134771987-Best-Practices-for-Upgrading-Nexus-Repository-3): rehearsal, backup, cleanup, and upgrade readiness.
12. [Sonatype – Nexus Repository 3.96.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-96-0-release-notes.html): example of known issues and security mitigation on a current release line.
