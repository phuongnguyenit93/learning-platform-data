# Backing Up, Restoring, and Verifying Data Migration Outcomes

When migrating data in a Spring Data Neo4j (SDN) application, the team must ensure it can return to a safe state if the migration fails, while also proving the post-migration graph satisfies business rules. A backup file created without errors is not enough to conclude recovery is possible; a database starting up cleanly also does not prove the data was migrated correctly.

A reliable workflow has three layers of control:

1. **Recoverable backups:** create a consistent backup, store it separately from the production environment, and test restoring it.
2. **Controlled transformations:** run versioned migrations with checkpoints that can resume or re-run safely.
3. **Multi-layer verification:** check physical database consistency, graph data invariants, and SDN application behavior.

This lesson focuses on designing backups, restores, and validation before, during, and after a Neo4j data migration.

## 1. Distinguishing Backup, Restore, and Migration

Three related activities that do not substitute for one another:

| Activity | Goal | Example |
| --- | --- | --- |
| Backup | Capture a database state for potential recovery | Create a dump or backup artifact before migrating |
| Restore | Recreate a database from a backed-up artifact | Load a dump into a staging database |
| Data migration | Change data structures or values according to new rules | Rename properties, normalize emails, create new relationships |

A backup preserves the data state at the time of backup. A restore brings that state back into a database. A migration applies transformation logic to produce the target state. Do not treat a restore operation as a migration; nor should you treat exporting a few nodes to CSV as a full database backup.

A migration run can use a backup as a recovery point, run the transformation on a staging copy, verify results, and only then cut over to the target system.

~~~mermaid
flowchart TD
    A["Neo4j source"] --> B["Consistent backup"]
    B --> C["Restore to staging"]
    C --> D["Run data migration"]
    D --> E["Consistency check"]
    E --> F["Verify business invariants"]
    F --> G{"All checks pass?"}
    G -->|No| H["Fix migration or restore again"]
    H --> C
    G -->|Yes| I["Cut over to target database"]
    I --> J["Smoke tests and monitoring"]
~~~

## 2. Recovery Planning Before Running Migrations

Before taking a backup, agree on two recovery objectives:

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, typically expressed in time.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore service.

For example, an RPO of 15 minutes means the organization accepts recovering to a point that may lose up to roughly 15 minutes of the most recent data. An RTO of 60 minutes means the target is to restore service within one hour. These are operational targets, not guarantees that a backup command automatically ensures.

The plan must specify:

- Which databases are migrated and which need to be backed up together.
- Source Neo4j version and target Neo4j version.
- Neo4j Community or Enterprise, standalone, cluster, or Aura deployment.
- Database size and allowable downtime window.
- Write frequency during the migration window.
- Write freeze point before cutover or how final delta changes will be synchronized.
- Backup storage location, retention period, and access permissions.
- Who is responsible for performing the restore and signing off on results.

Do not run a production migration before knowing exactly how to recover, how long it will take, and who is responsible for executing it.

## 3. Choosing the Right Backup Method

Neo4j has two commonly used groups of administrative commands for backup and restore:

| Method | Edition / State | Characteristics |
| --- | --- | --- |
| Online backup and restore | Enterprise; backups are not supported this way on Aura | Can back up a running database; supports full and differential backups |
| Offline dump and load | Community and Enterprise, provided the database is offline as required by the command | Creates an archive dump to move or restore a database |

Online backup fits when downtime must be minimized and Enterprise infrastructure has the backup service configured. Offline dump fits environments where the database can be stopped during a maintenance window.

Do not directly copy a running database directory using ordinary file copy operations. Copying store files outside Neo4j's supported workflow can produce an inconsistent database. Use supported administrative tools.

### 3.1. Offline Dump with neo4j-admin database dump

The dump command creates an archive of an offline database:

~~~bash
bin/neo4j-admin database dump neo4j --to-path=/secure/backups
~~~

The target directory must exist and have appropriate permissions. The database must not be mounted in a running Neo4j server. On Community Edition, the DBMS must be offline when running the command. On Enterprise Edition, the command still must operate on a database not mounted in a running server.

Example maintenance workflow:

~~~bash
bin/neo4j stop
bin/neo4j-admin database dump neo4j --to-path=/secure/backups
bin/neo4j-admin database dump system --to-path=/secure/backups
bin/neo4j start
~~~

The commands above illustrate installations using scripts in the bin directory; script names and startup commands may differ by operating system or Neo4j installation method. On Windows, use the corresponding batch files in the bin directory.

Dumps store only database contents. The dump command does not back up users and roles metadata. Therefore, plan separately for accounts, roles, and security configuration if the environment requires full identity and access recovery.

### 3.2. Online Backup with Neo4j Enterprise

With Enterprise Edition, you can back up a running database:

~~~bash
bin/neo4j-admin database backup --to-path=/secure/backups/neo4j neo4j
~~~

Neo4j's backup service must be configured beforehand. The command creates an artifact for the database; the first run usually produces a full backup, while subsequent runs can create differential backups based on the previous artifact and available transaction logs.

A backup chain consists of a full backup and consecutive differential backups. When restoring, keep all artifacts in the chain intact. Never delete an older differential artifact while newer artifacts still depend on it.

You can explicitly request a full backup:

~~~bash
bin/neo4j-admin database backup --type=full --to-path=/secure/backups/neo4j neo4j
~~~

Online backups consume CPU, memory, and I/O resources. Monitor database load and consider running the backup client on a dedicated machine. Online backup via this command is not supported on Neo4j Aura; for Aura, use the backup/restore mechanisms provided by the Aura service.

### 3.3. Backing Up the System Database and Configuration Files

A DBMS can contain multiple databases. The system database holds administrative metadata such as the database catalog and states, security configuration, credentials, and roles. Graph schema such as node constraints and indexes belong to each business database; include the system database along with all business databases requiring recovery in the backup plan.

Beyond database artifacts, separately back up resources needed to rebuild the environment:

- `neo4j.conf` and per-cluster-member configurations if applicable.
- Private keys, certificates, and trust/revoked directories used for TLS.
- Custom plugins and their exact compatible plugin versions.
- License keys for add-on products if used in the environment.
- Documentation of database configuration, aliases, topology, and required access permissions.

Enterprise online backup can include users and roles metadata by default; the include-metadata option lets you choose which metadata to include. Offline dumps do not back up users and roles metadata. Do not assume having a dump file of the business database gives you everything needed to rebuild the DBMS.

## 4. Securing and Verifying Backup Artifacts

Backups often contain sensitive data. Protect them like production data:

- Store on storage separated from the production host or volumes.
- Restrict read and execute permissions on the backup directory; never leave the directory publicly accessible.
- Encrypt in transit and at rest per organizational policy.
- Never place passwords or tokens directly inside scripts, shell history, or logs.
- Record the database name, backup timestamp, Neo4j version, artifact type, and storage location.
- Retain all members of a differential backup chain.
- Verify artifact size, checksum, and readability.

On Linux, you can compute a SHA-256 checksum:

~~~bash
sha256sum /secure/backups/neo4j.dump
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 .\neo4j.dump
~~~

Checksums help detect files altered or corrupted during copying. They do not prove the database inside the artifact is consistent or able to start cleanly.

Maintain a backup manifest stored alongside the artifact or in a backup management system, containing:

| Field | Example |
| --- | --- |
| Database | neo4j |
| Backup time | 2026-11-26T02:00:00Z |
| Neo4j version | Actual server version |
| Artifact type | DUMP, FULL, or DIFFERENTIAL |
| Parent artifact | Parent artifact if differential |
| SHA-256 | Hash of the artifact file |
| Source environment | production-eu-1 |
| Owner | Responsible operations team |

## 5. Restoring to Staging Before Replacing Production

A safe practice is restoring the backup into a separate test database or DBMS. This lets you verify the artifact and run migrations without directly impacting the production source.

### 5.1. Loading an Offline Dump

You can load a dump into a target database:

~~~bash
bin/neo4j-admin database load --from-path=/secure/backups neo4j --overwrite-destination=true
~~~

If replacing an existing database, the database must be stopped before running the command and the overwrite option must be used. You cannot replace a database currently mounted in a running Neo4j server.

If loading into a new database on Enterprise Edition rather than replacing an existing one, create the database via Cypher on the system database after loading completes:

~~~cypher
CREATE DATABASE migration_staging
~~~

On Community Edition, the load command only runs while the DBMS is offline. On Enterprise Edition, load can run with the DBMS online or offline, though it cannot replace a database currently mounted in a running server.

### 5.2. Restoring an Online Backup Artifact

With Enterprise Edition, you can restore from a backup artifact:

~~~bash
bin/neo4j-admin database restore --from-path=/secure/backups/neo4j/neo4j-last.backup migration_staging
~~~

If restoring a differential artifact, the necessary backup chain must be present so Neo4j can locate the full backup and related differential artifacts. Typically you pick the final artifact in the chain to restore to the desired point in time.

After restoring into a new database, create the database on the system database if your deployment workflow requires it:

~~~cypher
CREATE DATABASE migration_staging
~~~

Do not use the overwrite option to replace a database inside a cluster as though it were a standalone database. Clusters carry additional topology and allocation state; use the Neo4j-supported restore/seed procedure for clusters. Restoring backup artifacts also does not support downgrading a database to an older Neo4j version; confirm version compatibility before proceeding.

## 6. Checking Consistency of a Database or Backup

Once you have an artifact, you can run the Neo4j Admin consistency checker:

~~~bash
bin/neo4j-admin database check --from-path=/secure/backups/neo4j.dump neo4j
~~~

For a restored database that is currently offline:

~~~bash
bin/neo4j-admin database check neo4j
~~~

The check command can verify consistency of a database, a dump, or a full recovered backup. It cannot run on a database currently in use. Some checks can be resource-intensive, especially on large graphs.

For online backup chains with differential artifacts, produce an appropriate full recovered backup artifact before running consistency checks; an individual differential backup or an unrecovered full backup is not valid input for the consistency checker.

The consistency checker can inspect graph structure, nodes, relationships, properties, tokens, counts, and indexes. If errors are found, the command returns a non-zero exit code and generates a consistency report. If no errors are found, the command succeeds without needing to generate a report.

**A consistency check does not prove the migration is business-correct.** A database can be structurally completely consistent while emails were normalized wrongly, relationships point to the wrong customers, or order counts are missing. Additional business data verification steps are required.

## 7. Preparing a Baseline Before Migrating

Before migrating, capture source metrics from the same logical snapshot. If the source continues receiving writes while the migration runs, source and target metrics taken at different points in time cannot be compared directly.

One straightforward approach is pausing writes during the cutover window. For systems requiring minimal downtime, you can run an initial migration from a snapshot and then sync the final delta using CDC or an appropriate change-capture workflow before switching the application to the target database.

Example capturing node count by label:

~~~cypher
MATCH (person:Person)
RETURN count(person) AS personCount
~~~

Count relationships by type:

~~~cypher
MATCH ()-[relationship]->()
RETURN type(relationship) AS relationshipType,
       count(relationship) AS relationshipCount
ORDER BY relationshipType
~~~

Count a business node group:

~~~cypher
MATCH (order:Order)
RETURN count(order) AS orderCount,
       count(order.totalCents) AS ordersWithTotal
~~~

Do not record only total node counts. The baseline should capture metrics tied to transformation rules:

- Node counts per label.
- Relationship counts per type and direction.
- Missing mandatory property counts.
- Unique business key counts.
- Distribution of statuses or data categories.
- Mandatory relationships between aggregates.
- Reconcilable business totals, such as total order monetary amounts.

If the migration changes the model, target node/relationship counts may differ from the source. Define expected mapping expectations upfront instead of demanding every number match identically.

## 8. Running Migrations with Checkpoints and Re-Runnability

Migrations should have a unique version or ID so you know which script ran, how far it progressed, and what the final outcome was.

Example migration tracking node:

~~~cypher
CREATE CONSTRAINT data_migration_id_unique IF NOT EXISTS
FOR (migration:DataMigration)
REQUIRE migration.id IS UNIQUE
~~~

Then create or read migration state:

~~~cypher
MERGE (migration:DataMigration {id: $migrationId})
ON CREATE SET
    migration.version = $version,
    migration.status = "STARTED",
    migration.startedAt = datetime()
RETURN migration
~~~

After a batch completes, update the checkpoint in the same transaction as the batch whenever possible:

~~~cypher
MATCH (migration:DataMigration {id: $migrationId})
SET migration.lastProcessedId = $lastProcessedId,
    migration.processedCount = $processedCount,
    migration.updatedAt = datetime()
~~~

Design migrations to resume after errors:

- Choose a stable key for batching.
- Use `MERGE` or idempotency keys when creating nodes/relationships.
- Mark a batch completed only after the batch data commits.
- Never persist a checkpoint before the corresponding data changes have committed.
- Record counts of records read, transformed, written successfully, and rejected.
- Store data errors requiring manual intervention separately.

Do not update checkpoints based on rows read if the batch write transaction has not committed yet. If the process stops partway, the checkpoint must accurately reflect what was durably saved.

## 9. Verifying Migration Results with Cypher

After migration, re-run baseline queries on the target and compare according to the defined mapping. The examples below illustrate a model with Person, Customer, Order, and `PLACED_BY` relationships.

### 9.1. Checking Mandatory Properties

~~~cypher
MATCH (person:Person)
WHERE person.email IS NULL OR trim(person.email) = ""
RETURN count(person) AS invalidEmailCount
~~~

If email is mandatory and the migration normalizes emails, the expected result may be 0. If legacy data permitted blank emails, explicitly document the handling policy for those cases instead of assuming every record must have an email.

### 9.2. Checking for Duplicate Business Keys

~~~cypher
MATCH (person:Person)
WHERE person.tenantId IS NOT NULL
  AND person.email IS NOT NULL
WITH person.tenantId AS tenantId,
     person.email AS email,
     count(*) AS occurrences
WHERE occurrences > 1
RETURN tenantId, email, occurrences
ORDER BY occurrences DESC
~~~

The query returns duplicated `(tenantId, email)` pairs. If the migration must guarantee uniqueness for this pair, the result must be empty before creating the corresponding uniqueness constraint.

### 9.3. Checking Mandatory Relationships

~~~cypher
MATCH (order:Order)
OPTIONAL MATCH (order)-[:PLACED_BY]->(customer:Customer)
WITH order, count(customer) AS customerLinks
WHERE customerLinks <> 1
RETURN count(order) AS ordersWithInvalidCustomerLink
~~~

If every Order must belong to exactly one Customer, the result must equal 0. This query checks actual relationship counts, not just a `customerId` property on the Order node.

### 9.4. Checking Reference Properties Without Target Nodes

If the model stores `customerId` as a property on Order instead of a relationship, you can check for dangling references:

~~~cypher
MATCH (order:Order)
WHERE order.customerId IS NOT NULL
OPTIONAL MATCH (customer:Customer {id: order.customerId})
WITH order, count(customer) AS matchedCustomers
WHERE matchedCustomers = 0
RETURN count(order) AS ordersWithMissingCustomer
~~~

Interpret results according to domain rules. Some records may be valid if the Customer was archived or moved to another system.

### 9.5. Reconciling Business Totals

~~~cypher
MATCH (order:Order)
RETURN count(order) AS orderCount,
       sum(order.totalCents) AS totalOrderValue,
       count(order.totalCents) AS ordersWithAmount
~~~

Compare `orderCount`, `totalOrderValue`, and `ordersWithAmount` against the baseline or expected post-mapping values. If the migration converted currencies, excluded canceled orders, or merged orders, compute expected target totals according to those exact transformation rules.

## 10. Comparing Source and Target by Stable Keys

Equal total record counts do not prove every individual record migrated accurately. Choose stable business keys for comparison.

Examples:

| Data | Comparison Method |
| --- | --- |
| Person | Compare by `tenantId + email` or `externalId` |
| Order | Compare by `orderNumber` or `sourceOrderId` |
| Relationship | Compare by both endpoint keys and relationship type |
| Amount | Compare values after rounding/unit-conversion rules |
| Timestamp | Compare after normalizing timezone and precision |
| Enum/status | Compare against the old → new status mapping table |

For large graphs, there is no need to pull all data into the application just to compare. You can compute counts, min/max, sums, status groupings, and key-partitioned aggregates. For critical attributes, you can compute deterministic checksums from canonicalized fields within each batch.

When computing checksums, standardize:
- Property ordering.
- Null normalization.
- Number and timestamp formatting.
- Character encoding.
- Relationship representation.
- Rules for skipping or transforming fields.

Checksums are meaningful only when source and target share the exact same canonicalization or defined reconciliation rules. For transformed data, raw property checksums usually cannot match; compute checksums from the post-mapping business representation.

## 11. Verifying Constraints and Indexes After Migration

A migration may produce new data that causes uniqueness constraints or property rules to fail. Before cutover, verify the target schema.

List constraints:

~~~cypher
SHOW CONSTRAINTS
~~~

List indexes and their states:

~~~cypher
SHOW INDEXES
YIELD name, type, entityType, labelsOrTypes, properties, state
RETURN name, type, entityType, labelsOrTypes, properties, state
ORDER BY name
~~~

Consider an index ready only when its state is appropriate, typically `ONLINE`. If an index is `POPULATING`, do not evaluate final query performance or open traffic assuming the index is ready.

Creating constraints after data cleanup helps catch lingering duplicates. If constraints are created before the migration, the migration must satisfy constraints throughout all writes. Choose the order based on consistency requirements and how existing data is handled.

## 12. Testing the Spring Data Neo4j Application Against the Target

After checking the database, run the application pointed at the staging target and confirm SDN mappings remain accurate.

Smoke tests should include:

1. Reading entities via repositories by ID and business keys.
2. Reading required relationships and confirming edge directions.
3. Saving a test entity in a transaction and rolling back to verify the transaction manager works.
4. Running critical custom Cypher queries, projections, and repository fragments.
5. Testing custom converters against migrated data.
6. Testing enums, temporal types, nulls, and reformatted properties.
7. Testing optimistic locking if entities use `@Version`.
8. Confirming critical indexes are `ONLINE` and query plans meet expectations.

Do not test only a single `findById` method. Entity or property model changes can affect relationship mappings, projections, converters, and custom queries even when simple reads succeed.

## 13. Cutover and Rollback Plan

A controlled cutover typically includes these steps:

1. Announce the migration window and establish the write-freeze time.
2. Take a final backup or record the source's last transaction position.
3. Sync the final delta if the migration ran from an earlier snapshot.
4. Run validation on the target and archive results.
5. Update application configuration to point to the target database.
6. Run smoke tests and verify core read/write flows.
7. Shift traffic gradually if architecture permits.
8. Monitor error rates, latency, record counts, and business invariants.
9. Retain source and backups for the agreed rollback period.

Post-cutover rollback must be designed in advance. If the target has already accepted new writes, restoring an old source backup can lose post-cutover changes. In that case, you need one of these options:

- Halt new writes and accept reverting to the old snapshot within the agreed RPO.
- Reverse-sync changes that occurred after cutover.
- Use dual-write or change capture designed and controlled from the start.
- Run a compensating migration to convert target data back to the source model.

Do not declare rollback safe merely because a backup still exists. You must know how data generated after the backup timestamp will be handled.

## 14. Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Backup command succeeds yet cannot restore | Restore was never tested, chain artifact missing, or version mismatch | Perform restore drills and keep a manifest |
| Dump lacks users/roles | Offline dump does not store users/roles metadata | Prepare a separate security metadata recovery procedure |
| Database restores yet application cannot log in | Missing system/security metadata or TLS configuration | Check system database, accounts, roles, and certificates |
| Source and target counts differ | Migration had missed mappings, filters, or batches | Compare using mapping rules and stable keys |
| Consistency check passes yet business data is wrong | Consistency checker does not validate business invariants | Run Cypher validation and application smoke tests |
| Missing or duplicated relationships | Migration created nodes without ensuring idempotent relationships | Check cardinality, use stable keys, and appropriate MERGE |
| Re-running migration creates duplicate data | Non-idempotent script or wrong checkpointing | Use migration IDs, unique keys, and transactional checkpoints |
| Restored target fails to bring database online | Database not created after load/restore as required by edition | Create the database on the system database and check status |
| Cutover rollback loses new writes | Rollback backup predates post-cutover changes | Define delta recovery or compensating workflows |

## 15. Complete Checklist Before Signing Off on a Migration

Use this checklist for every migration:

- [ ] Document source, target, Neo4j versions, and deployment type.
- [ ] Define RPO, RTO, write-freeze window, and owners.
- [ ] Back up required databases, including the system database.
- [ ] Back up necessary configs, certificates, plugins, and licenses.
- [ ] Verify access permissions and artifact checksums.
- [ ] Test restore into staging or a dedicated recovery environment.
- [ ] Run consistency checker on the appropriate dump/full recovered backup.
- [ ] Capture source baseline and define expected mappings.
- [ ] Run versioned, checkpointed, and idempotent migrations.
- [ ] Sync final delta or freeze writes before cutover.
- [ ] Check counts, uniqueness, mandatory properties, and relationship cardinality.
- [ ] Reconcile data by business keys and appropriate checksums.
- [ ] Verify constraints, index states, and application smoke tests.
- [ ] Archive validation reports, cutover timestamp, and rollback plan.
- [ ] Run periodic restore drills to ensure recovery procedures keep working.

## 16. Self-Check Exercises

1. How do backup, restore, and data migration differ in objective?
2. When should offline dump/load be used and when is online backup/restore needed?
3. Why must the system database be backed up alongside business databases?
4. Does offline dump store users and roles metadata?
5. Why does a backup file checksum not prove a database is recoverable?
6. What does the consistency checker verify, and what does it not verify?
7. Why compare data by business keys rather than only comparing total node counts?
8. At what point should checkpoints be updated so a migration can resume safely?
9. Why must a migration be idempotent when it may re-run after failures?
10. Why must writes occurring between the initial snapshot and cutover be handled?
11. Why can restoring an old backup after cutover lose new data?
12. Which SDN tests should run after data has been migrated?

Upon completing this lesson, you should be able to design a recoverable backup plan, restore a database into a test environment, run consistency checks, and verify graph data invariants. You should also be able to structure migrations with clear checkpoints, idempotency, cutover, and rollback to evolve data models in a Spring Data Neo4j application under control.

## References

- [Neo4j Operations Manual – Backup and restore planning](https://neo4j.com/docs/operations-manual/current/backup-restore/planning/)
- [Neo4j Operations Manual – Back up an offline database](https://neo4j.com/docs/operations-manual/current/backup-restore/offline-backup/)
- [Neo4j Operations Manual – Back up an online database](https://neo4j.com/docs/operations-manual/current/backup-restore/online-backup/)
- [Neo4j Operations Manual – Restore a database dump](https://neo4j.com/docs/operations-manual/current/backup-restore/restore-dump/)
- [Neo4j Operations Manual – Restore a database backup](https://neo4j.com/docs/operations-manual/current/backup-restore/restore-backup/)
- [Neo4j Operations Manual – Check database consistency](https://neo4j.com/docs/operations-manual/current/backup-restore/consistency-checker/)
- [Spring Data Neo4j – Reference Documentation](https://docs.spring.io/spring-data/neo4j/reference/)
