# Verifying Post-Restore Integrity and Serviceability

A backup is only valuable when an organization can restore it into accurate data and return the service to a state capable of serving business operations. A successfully created backup file, a green job status, or an object appearing in a bucket does not prove that data is readable, recoverable to the required point in time, or that the application can run after restoration.

Within the scope of **DevOps Reliability Operations – Operational Readiness**, teams must verify both dimensions after restoration: **data integrity** and **serviceability**. Integrity answers whether data, structure, and cross-component relationships match expectations. Serviceability answers whether the application, dependencies, access permissions, business flows, and monitoring operate sufficiently to accept users.

A reliable restore workflow requires success criteria, evidence, designated validators, and handling procedures when checks fail. Operational Readiness Review (ORR) must inspect restore drill results, actual timings, potential data loss windows, detected defects, and remediation actions. Never treat a backup as acceptable merely because storage received the file.

## Distinguishing Backup Success from Restore Success

Data protection workflows involve multiple stages:

~~~text
Production data
      |
      v
Backup / Snapshot / Export
      |
      v
Transfer and storage
      |
      v
Retention, catalog and protection
      |
      v
Restore to isolated target
      |
      v
Integrity and consistency checks
      |
      v
Application and service validation
      |
      v
Owner acceptance and controlled cutover
~~~

Each stage can fail differently. A backup job may complete yet miss a volume, transaction log, or encryption key. A file may transfer completely yet suffer storage corruption. A snapshot may exist yet depend on a deleted key. A database may start after restoration yet miss tables, indexes, or recent transactions. An application may connect to the database while data across tables and related systems is inconsistent.

Therefore, distinguish:

- **Backup completion:** the copy creation process finished per technical tool status.
- **Backup integrity:** artifacts, manifests, metadata, and required components are intact, readable, and verifiable.
- **Restore completion:** data was loaded into the target environment in the right order.
- **Restore integrity:** post-restore data passes structural, checksum, transactional, and defined business rule checks.
- **Service recovery:** the application and needed dependencies can serve business flows within agreed limits.

A job status of Completed proves only that the backup step finished per the tool's definition. Restore testing provides direct evidence that artifacts can actually recover data.

## Defining Scope and Criteria Before Restoring

Before running a restore, identify the data and services requiring recovery. Scope may include databases, object storage, filesystems, configuration, secrets, certificates, message queues, search indexes, and platform metadata.

A restore plan should specify:

- Service, environment, tenant, or data scope to restore.
- Backup sets, snapshots, log archives, and target data timestamp.
- Restore target, region, account, and network isolation.
- Compatible database engine, application, schema, and tooling versions.
- Encryption keys, credentials, certificates, and permissions needed to read backups.
- Restore order across databases, objects, queues, and dependencies.
- Related RPO, RTO, and freshness objectives.
- Integrity, consistency, and serviceability criteria.
- Executor, data validator, and cutover approver.
- Rollback plan or fallback to the prior environment before shifting traffic.

Never restore over active production merely to test backups. Prefer isolated environments or dedicated targets with access controls and outbound network limits. If exercising on environments holding real data, comply with organizational data policies, access controls, and change processes.

## Verifying Backup Artifacts Before Restoration

Before loading data, verify that the selected backup set is complete and readable.

### Manifests and Catalogs

A manifest or catalog describes the components of a backup set. Depending on the tool, details may include:

- Backup ID, backup type, and creation timestamp.
- Covered databases, schemas, volumes, buckets, tenants, or partitions.
- Relationships across full backups, incremental backups, and transaction logs.
- Application order for logs or snapshots.
- Tool, engine, format, and compression versions.
- Size, file counts, object counts, or block counts.
- Encryption metadata and key identifiers.
- Upload, replication, retention, and immutability status.
- Checksums or hashes for each component.

Inspecting manifests helps detect missing files, wrong backup IDs, wrong environments, or missing incremental segments. An incremental chain typically requires the base full backup and every associated incremental segment; missing a single link can render a restore point unusable.

### Checksums and Hashes

Checksums detect unexpected data modification during creation, transfer, or storage. Use SHA-256 or the algorithm prescribed by the backup platform.

Linux example:

~~~bash
# Generate hash for a backup file
sha256sum backup-2026-12-01.dump

# Verify hash against a securely stored manifest
sha256sum -c backup-2026-12-01.sha256
~~~

Windows PowerShell example:

~~~powershell
# Compute SHA-256 of a file
Get-FileHash -Algorithm SHA256 -LiteralPath .\backup-2026-12-01.dump
~~~

Checksums must be compared against values generated and stored in a trusted manifest. If an attacker can alter both the backup file and the checksum file in the same location, a bare checksum does not prove origin. For higher assurance, protect manifests with digital signatures, separated write permissions, object locks, or platform integrity controls.

Checksums prove file contents match a reference value; they do not prove the backup holds accurate business data, complete transactions, or restores under the current software version. Those require verification in subsequent steps.

### Encryption, Keys, and Access Permissions

An encrypted backup may be unusable if keys or decryption rights are missing. Prior to restore, confirm:

- Required key identifiers and key versions still exist.
- The user or service account executing restore holds decrypt permissions.
- Keys have not been revoked or expired per policy.
- KMS/HSM or key management services are reachable inside the recovery environment.
- Needed secrets, certificates, and credentials are restored from trusted sources.
- Temporary privilege grants are time-bound and logged.

Never store decryption keys alongside backups such that one incident or unauthorized access compromises both. Never leak secrets, tokens, or private keys into restore verification logs.

### Readability Verification

For database dumps, archives, or proprietary backup formats, use the engine's or vendor's catalog/check tools to verify structural readability. For object storage, verify object counts, versions, metadata, and read permissions. For filesystems, check archive listings, file counts, and test extraction into a temporary directory.

Do not treat listing objects or reading headers as full-content verification. When appropriate, read the full artifact or run the backup tool's verify feature while accounting for I/O cost, duration, and storage impact.

## Verifying Data After Restoration

Once restoration finishes, validate across multiple levels. No single check fits every system.

### 1. Structural Verification

Confirm required databases, schemas, tables, partitions, indexes, constraints, sequences, views, stored procedures, and objects exist. For filesystems or object stores, inspect directory trees, object keys, metadata, and permissions.

Questions to answer:

- Were all in-scope databases/schemas/volumes restored?
- Are table, partition, collection, or object counts reasonable?
- Were indexes and constraints created or rebuilt successfully?
- Are sequences/identities at safe values to avoid duplicate IDs?
- Are owners, roles, grants, and access policies accurate?
- Are there any compatibility errors between engine versions or backup formats?

### 2. Checksum and Record Count Verification

Where per-file, block, object, or partition checksums exist, compare against manifests. For countable data, compare row counts, object counts, file counts, or total sizes against appropriate baselines.

Matching counts do not guarantee matching contents. Two tables with identical row counts can still miss critical records or hold wrong values. Conversely, counts may legitimately differ if restoring to a point before certain transactions or data created after the recovery point. Compare against snapshot/timepoint expectations and defined business rules.

### 3. Referential Integrity Verification

For relational databases, verify:

- Do foreign keys point to existing records?
- Are unique constraints and primary keys free of violations?
- Are header/detail, order/payment, and account/ledger relationships valid?
- Do monetary totals, balances, or inventory counts match reconciliation rules?
- Do sequences, identities, and ID generators resume from safe values?
- Do partitioned tables cover all required date ranges or keys?

For event-driven systems, check event IDs, aggregate versions, event ordering within guaranteed scopes, duplicates, and unprocessed messages. For object stores, check metadata, content types, version IDs, and whether database links point to existing objects.

### 4. Cross-Component Consistency Verification

A service often stores data across multiple places. Databases may hold file metadata while file contents live in object storage. Another system may store orders in a database, events in a message broker, and search copies in a search index.

Restoring each component independently can create inconsistent states:

- Database points to objects not yet restored.
- Objects are restored while the database lacks matching metadata.
- Search index holds newer data than the database.
- Queues hold messages already processed prior to the database restore point.
- Caches retain pre-restore state and overwrite or mask newly restored data.
- Two services are restored to different points in time, breaking business relationships.

Define the dependency graph and restore order. You may need to restore the database first, followed by object storage, queues, and search indexes—or rebuild caches/indexes from canonical data sources. Exact ordering depends on architecture and how components produce side effects.

### 5. Transaction and Point-in-Time Verification

For point-in-time recovery (PITR), verify the database recovered to the exact chosen timestamp or transaction boundary. Clarify:

- Which timezone and clock source govern the timestamp?
- How were in-flight transactions at backup time handled?
- Are continuous logs complete up to the target timestamp?
- Are there missing gaps or corrupted log segments?
- Are transactions committed prior to the target timestamp present?
- Were transactions after the target timestamp properly excluded?
- Do related systems share the same recovery point or have reconciliation procedures?

Do not inspect only timestamps in filenames. Use backup/database tool metadata and log positions to confirm the actual recovery point.

## Verifying Application Serviceability

A running database is only the first step. A service is serviceable only when critical business flows operate properly on the restored data.

### Health Checks and Readiness

Verify processes, health endpoints, readiness probes, and dependency status. Liveness shows whether a process runs; readiness shows whether an instance is eligible for traffic. Never place an instance behind a load balancer or service endpoint simply because its process started.

Health checks must reflect core functionality. If a health endpoint returns 200 while database recovery or schema migrations are still running, traffic may hit an unready instance.

### Business Smoke Tests

Select a small, representative, and safe set of operations:

- Sign in with test accounts and verify permissions.
- Read known records, including older records and records near the restore point.
- Query relationships across records.
- Create a uniquely identified test transaction in the restore environment.
- Update a test object and confirm changes persist accurately.
- Read or download a restored object/file.
- Call a required dependency or verify degraded mode if that dependency is intentionally off.
- Confirm logs, audit trails, and correlation IDs function.

Never use production data to create test transactions that send real emails, charge money, emit notifications, call webhooks, or trigger external actions. In the restore environment, disable or mock unwanted side effects and use approved test accounts, tenants, networks, and data.

### Permission and Security Checks

Restores can drop or alter owners, ACLs, roles, grants, secret references, and policies. Verify:

- Service accounts hold only least-privilege rights.
- Users do not receive broader permissions than existed prior to the incident.
- Roles, groups, tenant boundaries, and row-level security remain accurate.
- Secrets and certificates load from trusted management sources.
- Audit logs continue recording access and changes.
- Endpoints, buckets, or databases are not unexpectedly exposed publicly.
- The restore environment cannot exfiltrate sensitive data to unauthorized external systems.

Do not blindly restore access policies if the backup holds stale policies or privileges revoked after the backup timestamp. Certain security configurations should pull from current canonical sources rather than data backups.

### Post-Restore Performance Checks

Restoring can change caches, indexes, statistics, connection pools, query plans, or storage layouts. Before opening traffic, measure:

- Startup duration and recovery completion time.
- Key query latency at p50/p95/p99.
- Throughput and error rates of business endpoints.
- CPU, memory, disk I/O, connection pools, and lock contention.
- Index rebuilds, cache warm-up, and background job backlogs.
- Synchronization speed with replicas or downstream systems.

Do not compare a single smoke test run against production load and assume capacity is met. Use representative workloads, load limits, and SLO-aligned criteria. If the restore target is smaller than production, explicitly document the exercise's limitations.

## Reconciling Actual RPO and RTO

Two essential metrics for evaluating recovery capability:

- **Recovery Point Objective (RPO):** maximum data loss the organization accepts, typically expressed in time or transaction scope.
- **Recovery Time Objective (RTO):** target time to restore the service to a defined serviceable state.

RPO/RTO must be measured in exercises. RPO cannot be deduced solely from backup schedules because log shipping, replication, and restore points can shift recoverable data bounds. RTO cannot be deduced solely from decompression or database load time; it also includes verification, configuration, network setup, dependency startup, smoke testing, and cutover.

Example timeline:

~~~text
T0       Incident confirmed
T0+10m   Backup and PITR point selected
T0+25m   Data restore started
T0+70m   Restore completed
T0+85m   Integrity and consistency checks PASS
T0+100m  Smoke tests and security checks PASS
T0+115m  Owner sign-off and cutover complete
~~~

In this example, actual RTO must follow the organization's milestone definition—typically from disruption onset or confirmation until the service recovers to an accepted level. Never report just the 45-minute database load duration as RTO when the service became usable only after 115 minutes.

Actual RPO must compare the latest recoverable data point against incident onset or target time. Record the latest confirmed transaction and which transactions may be missing or require reconciliation.

## Step-by-Step Restore Verification Procedure

A repeatable workflow for periodic exercises:

### Step 1: Prepare and Isolate

1. Open a change/restore exercise record and assign the coordinator.
2. Select backup sets, PITR target, and data scope.
3. Verify manifests, checksums, encryption keys, and access permissions.
4. Prepare a target with adequate capacity, matching versions, and network isolation.
5. Disable integrations capable of external side effects.
6. Record integrity, serviceability, RPO, and RTO criteria.

### Step 2: Execute Restore

1. Restore the base full backup or snapshot.
2. Apply incremental backups and transaction logs in exact sequence if needed.
3. Restore dependent components like objects, files, configuration, and metadata.
4. Log start/end timestamps for each component, logs, and errors.
5. Confirm tools report completion and the target holds no unresolved recovery errors.

### Step 3: Verify Integrity

1. Inspect checksums or integrity reports.
2. Verify all databases/schemas/tables/partitions/objects exist.
3. Check constraints, relationships, counts, and business invariants.
4. Verify transaction boundaries and PITR point.
5. Reconcile database against object storage, queues, and indexes.
6. Record any discrepancies, missing data, or unverified portions.

### Step 4: Verify Application and Security

1. Start services in dependency order.
2. Check health and readiness.
3. Run smoke tests across critical business flows.
4. Verify permissions, secrets, certificates, and audit logs.
5. Confirm side effects remain isolated.
6. Run a representative workload and observe latency, error rate, and saturation.

### Step 5: Evaluate Recovery Objectives

1. Compute actual RPO by transaction or data timestamp.
2. Compute actual RTO to the defined serviceable milestone.
3. Compare against approved targets.
4. Document limits arising from test environments or sample data.
5. Identify conditions required before production cutover is permitted.

### Step 6: Sign Off and Close the Exercise

1. Service owner confirms data and business journeys.
2. Data owner or business owner confirms invariants and reconciliation.
3. Security/platform confirms permissions and environment.
4. Incident/operations owner confirms runbook and escalation.
5. Save evidence, findings, action items, owners, and due dates.
6. Delete or protect the restore environment per data policy.

Never mark a restore exercise PASS if only Step 2 succeeded. Mandatory criteria must be verified or explicitly flagged as unexecuted.

## Example: Recovering an Ordering Service and Attachments

Suppose an order management service stores transactional data in PostgreSQL, attachments in object storage, and processing events in a message broker. The database runs daily backups with continuous WAL archiving; object storage uses versioning and replication. The team must restore to just before a confirmed accidental data deletion.

### Defining Scope

- Select the latest full backup and WAL up to the target timestamp.
- Restore the database into an isolated cluster.
- Restore object versions aligned with that timestamp.
- Prevent consumers from connecting to the production broker to avoid reprocessing messages or sending notifications.
- Disable payment provider, email, and webhook integrations inside the test environment.

### Checking Data

The team confirms the database replayed WAL to the target point, inspects the final transaction, order counts, and order–item–payment relationships. For object storage, they check object versions and metadata referenced by the database. Objects deleted after the recovery point must exist in the target; objects created after the target point must be excluded if PITR policy requires a synchronized state.

The team runs reconciliation queries: order detail row counts must match corresponding orders; order monetary totals must equal line totals within rounding rules; every attachment reference must point to an existing object. They also check ID sequences so test transactions do not collide on IDs.

### Checking Serviceability

The application is pointed to the restored cluster and bucket. The team tests logging in with a test account, querying orders, downloading attachments, and creating a test order inside a test tenant. Payments, emails, and webhooks are mocked so no real transactions fire. Health/readiness transition to ready once migrations and cache initialization finish.

Exercise results record database restore time, object recovery time, integrity check duration, smoke tests, and serviceable timestamp. If total time exceeds RTO or some objects fail to restore, the team creates action items for retention, versioning, backup frequency, or reconciliation tooling.

This example illustrates that multi-component restores must be judged against a shared data timestamp. A valid database alongside missing objects or uncontrolled message queue replay can still produce an incorrect service recovery.

## Evidence to Retain for Every Restore

An exercise or recovery record should include:

| Evidence Category | Contents |
|---|---|
| Backup selection | Backup ID, type, timestamp, scope, and PITR point |
| Artifact integrity | Manifest, checksum/hash, verify report, and encryption metadata |
| Restore execution | Tool/version, target, logs, step durations, and errors |
| Data integrity | Structure, counts, constraints, checksums, invariants, and reconciliation |
| Cross-system consistency | Database–object references, queue/event positions, index/cache state |
| Application validation | Health/readiness, smoke tests, business flows, and outcomes |
| Security validation | Roles/grants, secrets, certificates, audit logs, and network isolation |
| Performance | Latency, throughput, error rate, saturation, and target limitations |
| Recovery objectives | Actual RPO/RTO, last data point, and serviceable timestamp |
| Acceptance | Sign-offs, roles, decision, findings, and action owners |

Evidence requires timestamps, environment, versions, and executor so it can be reproduced or audited independently. Avoid saving mere dashboard screenshots without queries, logs, or reconcilable reports.

## Criteria for PASS, CONDITIONAL PASS, and FAIL

Organizations should define concrete criteria prior to exercises. An illustrative classification:

| Outcome | Conditions |
|---|---|
| PASS | Artifacts verified; critical data and relationships accurate; critical smoke tests succeed; permissions and security pass; RPO/RTO within targets |
| CONDITIONAL PASS | Critical flows and mandatory integrity pass, yet known limitations exist with owners, interim mitigations, due dates, and approvals |
| FAIL | Backups unreadable/undecryptable; critical data missing; consistency fails; application unserviceable; or RPO/RTO exceeds unacceptable bounds |

Never use Conditional Pass to hide flaws affecting data correctness or safety. Authorized owners must explicitly accept residual risks, and interim conditions must carry clear boundaries and completion plans.

## Common Errors When Verifying Restores

- **Checking only backup jobs:** without restore tests, recoverability remains unproven.
- **Checking only file existence:** files may miss blocks, suffer corruption, have wrong versions, or fail decryption.
- **Using checksums without a trusted source:** if checksums and artifacts can be altered together, comparisons mean nothing.
- **Comparing only row counts:** misses wrong contents, broken relationships, or lost transactions.
- **Ignoring objects and queues:** the database may reference nonexistent files or messages may double-process.
- **Restoring components to different timestamps:** creates cross-system inconsistency.
- **Skipping sequence/identity checks:** post-restore transactions can generate duplicate IDs.
- **Opening traffic before readiness:** requests arrive before database recovery, migrations, or cache warm-up finish.
- **Letting integrations emit real side effects:** drills may send emails, trigger webhooks, or generate live transactions.
- **Skipping permission verification:** restores can drop grants or resurrect revoked privileges.
- **Measuring RTO solely by backup load duration:** omits checks, startup, cutover, and sign-off.
- **Failing to track action items:** defects are found without owners or remediation deadlines.

## Maintaining Recoverability Post-Deployment

Restore verification must repeat on schedule and after changes impacting recoverability: database engine upgrades, backup tool upgrades, encryption key changes, schema updates, storage migrations, retention edits, or new dependencies. Cadence must reflect data criticality, RPO/RTO, and organizational policy.

The service owner is accountable for post-recovery serviceability. The data owner confirms accuracy and reconciliation rules. Database/platform teams maintain backup chains, restore tooling, and storage capacity. Security confirms keys, permissions, and auditing. SRE/operations coordinates drills, measures RTO/RPO, maintains runbooks, and tracks action items.

After every restore, compare results against the previous run: duration, size, errors, mismatched data, verification time, and bottlenecks. If backup growth outpaces restore capacity, update capacity and procedures before RTO is threatened. If any step relies on one individual or hard-to-repeat manual work, standardize the runbook and assign backup permissions.

Verifying post-restore integrity and serviceability proves the organization can bring data back to an accurate state and resume serving within committed bounds. When artifacts, data, cross-system relationships, applications, security, and RPO/RTO all carry evidence, ORR has solid grounds to assess readiness and approve handover.
