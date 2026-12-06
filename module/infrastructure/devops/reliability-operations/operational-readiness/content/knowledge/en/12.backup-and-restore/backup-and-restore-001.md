# Identifying Data, Configuration, and Evidence Required for Backup

When a service suffers hardware failure, human error, software bugs, malware attacks, or the loss of an entire deployment region, operations teams must restore both the data and the conditions required for the service to run again. A backup containing only the database may not be enough: the application also needs configuration, schemas, encryption keys, service identities, infrastructure definitions, artifacts, dependency details, and operational documentation. If a critical component is missing, the data may remain intact while the team is still unable to recover the service.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operational readiness assessment covers ownership, SLI/SLO, system capacity, alerting, runbooks, and incident response. Properly identifying the data, configuration, and evidence to back up is the foundation for proving recoverability. Teams must know what needs protection, why it needs protection, where copies are stored, who is responsible, in what order restoration must occur, and what evidence confirms that the data can be used again.

This lesson guides you through scoping backups based on business impact, classifying assets, aligning with RPO/RTO, choosing appropriate copy types, protecting backups, and maintaining a catalog usable during an incident. The focus is on deciding **what needs to be backed up and what evidence must be stored for recovery**, before selecting specific schedules and tools.

## 1. Backing Up to Recover What?

A backup is a copy created and retained to restore data or system state after the original data is lost, corrupted, erroneously modified, or no longer accessible. A sound backup strategy starts with the outcomes that must be restored, not with a list of available tools.

Identify the business outcomes the service must restore:

- Users can sign in and access the correct accounts.
- Orders, transactions, payment states, and processing history remain complete and consistent.
- The application can start with a compatible version and configuration.
- Background jobs can resume from the appropriate processing point without losing or duplicating work.
- Operations teams have the permissions, keys, certificates, and information needed for recovery.
- Dashboards, alerts, and runbooks operate to support post-recovery monitoring.
- It can be proven that data was restored to an appropriate point in time and that business checks passed.

Backup scope should cover assets whose loss would block one or more of the outcomes above. Not every file or metric needs to be backed up at the same frequency; the level of protection should match the impact of loss and rebuildability.

### Distinguishing Backup from Other Mechanisms

| Mechanism | Primary Purpose | Limitations to Understand |
|---|---|---|
| Backup | Keep copies for recovery after loss, corruption, or erroneous change | Requires testing restore capability, integrity, and retention period |
| Replication | Maintain near-real-time copies to improve availability or serve reads | Logic errors, accidental deletions, or malware may be replicated to replicas |
| High availability/failover | Shift operations to another component or region during failure | Does not necessarily preserve historical data prior to the failure |
| Archive | Retain data long-term for storage or lookup requirements | May not meet RTO for fast service recovery |
| Snapshot | Capture point-in-time state of a volume or system | Consistency depends on how snapshots and workloads are coordinated |
| Export/rebuild | Recreate assets from declarative sources or canonical data | Suitable only when the rebuild source is complete and tested |

Replicas do not replace backups. If a user accidentally drops a table and the operation is immediately replicated to the standby region, both copies can lose the data simultaneously. Backups must provide a recovery point prior to that event and be protected against simultaneous deletion or overwrite.

## 2. Starting from Business Impact and Recovery Requirements

Backup scope and frequency cannot be decided solely from data size or tool capabilities. Start from function criticality, the impact of data loss, and the recovery time the organization can tolerate.

### Identifying Critical Data by Function

For each critical function, ask:

- What data is created, updated, or read in this journey?
- Which data is the system of record?
- Which data can be rebuilt from another source?
- Which data must be restored together to preserve consistency?
- If data is lost over a period of time, how are users or the business affected?
- If data is restored to an older point in time, is reconciliation or event replay required?
- Who has authority to decide the recovery point and accept potential data loss?

For example, an ordering service may need to protect orders, payment ledgers, inventory, customer information, events/outbox, and reconciliation history. A product cache can be rebuilt from the catalog, whereas a payment ledger cannot be replaced by rebuilding from a cache.

### Aligning with RPO and RTO

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, typically expressed as the time interval from an incident back to the recoverable data point.
- **RTO (Recovery Time Objective):** the target time to restore a service or function to a usable level.

RPO/RTO must be approved based on business requirements and dependencies. They do not automatically equal the backup interval or application startup time.

For instance, if a function can tolerate at most 15 minutes of data loss, a backup running every 24 hours does not meet that RPO unless supplemented by log backups, replication, or point-in-time recovery mechanisms. If the RTO is 2 hours, an archive requiring 8 hours to download and restore fails the objective even if the data is stored completely.

RPO/RTO may differ across data types within the same service. Orders and payment ledgers may require tighter targets than analytics data or caches.

## 3. Classifying Assets to Consider for Backup

A backup inventory should cover business data, technical data, configuration, infrastructure, and operational evidence. The categories below are a starting point; each service should select items that actually exist and explicitly note those that do not apply.

### Business Data and State Data

- Transactional databases: orders, accounts, payments, inventory, permissions, and business state.
- Configuration or metadata databases: mappings, feature state, tenant settings, and business parameters.
- Object storage: documents, images, invoices, uploaded files, and user-generated content.
- Search indexes, materialized views, and derived data if they cannot be rebuilt within RTO.
- Caches containing non-rebuildable state or critical sessions.
- Queues, event streams, dead-letter queues, and offsets/checkpoints when processing continuity is needed.
- Ledgers, audit trails, reconciliation records, and change history needed for investigation or retention obligations.

You must distinguish primary source data from rebuildable data. If a search index can be rebuilt from the database within an acceptable timeframe, keeping only the configuration and rebuild evidence may suffice instead of backing up the index at the same protection level. However, if rebuilding takes days or the source is no longer complete, the index may require its own backup.

### Configuration and Infrastructure Definitions

- Infrastructure as Code (IaC): modules, manifests, templates, and deployment parameters.
- Application configuration: feature flags, routing rules, timeouts, retries, pool sizes, and limits.
- Kubernetes resources: deployments, stateful sets, services, ingresses, network policies, RBAC, and required custom resources.
- Cloud resource configuration: networks, security groups, load balancers, storage policies, DNS, backup policies, and IAM.
- Database schemas, migration history, stored procedures, triggers, and extensions.
- API specifications, schema registries, event contracts, and broker configuration.
- CI/CD pipelines, deployment workflows, release manifests, and build configuration.
- Service catalogs, dependency maps, topologies, and inventories valuable for recovery.

Configuration can be recreated from a repository if the repository, its history, and access permissions are protected. You must also record the deployed version or release reference to avoid rebuilding from the latest branch and producing a system incompatible with the restored data.

### Secrets, Keys, and Certificates

- Secret references, workload identities, and authorization policies.
- References to secret managers, key vaults, or PKI systems.
- Encryption keys, signing keys, and certificates needed to read backup data or authenticate services.
- Rotation settings, key versions, certificate chains, and re-issuance procedures.

Do not copy plaintext secrets into documentation or a general backup store. If key material must be backed up, use dedicated protection mechanisms, encryption, access control, separation of duties, and an approved recovery procedure. Losing a key can leave backups intact yet undecryptable; conversely, exposing a key can allow unauthorized reading of all backups.

### Operational Documentation and Evidence

- Recovery runbooks, incident response procedures, and escalation paths.
- Deployment architecture diagrams, data flows, and dependencies.
- Approved RPO/RTO and recovery priority matrices.
- Backup job reports, restore tests, and checksum/integrity verification.
- Backup catalogs, retention policies, copy locations, and owners.
- Access evidence, audit logs, and related change approvals.
- Application versions, artifact references, image digests, and release notes.
- Environment bootstrap guides, identity recovery, and break-glass access procedures.

These documents do not replace data backups, but serve as the evidence and instructions that enable teams to use the backups properly.

## 4. Deciding Which Assets Need Backup vs. Rebuild

Not every component requires its own stored copy. Some can be rebuilt from a source of truth or IaC; others require direct backup because they cannot be fully recreated.

### Decision Matrix

| Asset Type | Rebuildable? | Reference Handling Approach |
|---|---|---|
| Transactional database | Usually not fully rebuildable | Consistent backup, logs/PITR, and restore testing |
| User-uploaded objects | No, unless an independent source exists | Versioning/backup and integrity verification |
| Derived cache | Yes, if source is intact and rebuild meets RTO | Keep configuration, test rebuild; back up if rebuild takes too long |
| Container image | Can be rebuilt if source/dependencies/artifacts are retained | Retain source, lockfiles, artifact digests, and registry retention |
| IaC/manifests | Rebuildable from a protected repository | Version control, mirror/backup, and admin access protection |
| Secrets | Re-issuable in some cases, but not always | Protect secrets/keys or rehearsed re-issuance procedures |
| DNS/network policies | Rebuildable from IaC if complete | Retain config, required state, and applied evidence |
| Logs/audit | Not always rebuildable | Retain per investigation, security, and retention requirements |
| Short-term metrics | May not need backup if no retention requirement exists | Retain dashboards/queries and policies; archive when long-term analysis is needed |
| Runbooks/architecture | May have copies in repository but needed during incidents | Keep controlled copies and references outside the primary failure domain |

### Criteria to Consider an Asset Rebuildable

An asset should only be marked “rebuildable” when:

- The source is identified and has an owner.
- Required source code, dependencies, versions, and artifacts are available.
- The rebuild procedure is automated or documented in sufficient detail.
- Required access permissions and tools can still be obtained during an incident.
- Rebuild time has been measured and falls within RTO.
- Rebuild output can be verified for correctness.

Do not assume an image is rebuildable simply because a Dockerfile exists if the base image, package registry, or dependencies have disappeared. Do not assume configuration is rebuildable if repository access depends on the very identity provider lost in the incident.

## 5. Choosing Backup Types by Data Characteristics

Different data types require different backup methods. You must understand how each backup creates recovery points and its consistency boundaries.

### Databases

Common methods:

- **Full backup:** a complete copy of the database at a point in time or via a consistent snapshot mechanism.
- **Incremental/differential backup:** stores changes since a baseline backup, reducing storage size and backup duration.
- **Transaction log/WAL/binlog backup:** stores change logs to recover to a specific point in time (point-in-time recovery).
- **Snapshot:** volume or storage capture; requires ensuring the database is in a snapshot-consistent or application-consistent state.
- **Logical export:** exports schema and data at the logical layer, useful for migrations or selective recovery but potentially slow for large datasets.

A strategy may combine periodic full backups with more frequent incremental and log backups. You must document the dependency chain between backups: if a single incremental or log segment is missing, subsequent recovery points may become unusable.

### Object Storage and Files

Consider:

- Versioning to restore overwritten or deleted objects.
- Replication to another account/region per policy.
- Independent backup or copy with retention/immutability.
- Metadata, object tags, ACLs, lifecycle policies, and encryption keys.
- In-progress multipart uploads and related data if needed.
- Verification of checksums, object counts, and data sizes.

Versioning within the same bucket does not necessarily protect against an attacker with permissions to delete all versions or delete the entire bucket. Permissions and failure domains of the copy must be evaluated.

### Queues, Event Streams, and Checkpoints

For asynchronous processing systems, decide whether to back up:

- Unprocessed messages.
- Dead-letter queues and error metadata.
- Consumer offsets/checkpoints.
- Schema registries and event contracts.
- Outbox/inbox records and associated operation IDs.
- Partition details, retention, and broker configuration.

If messages can be replayed from a durable event source, prove that the source retains enough data and can replay within RTO. If a queue holds non-recreatable work, provide appropriate backups or durable storage. During restore, coordinate offsets and business state to avoid unexpected message loss or duplicate processing.

### Configuration and Artifacts

Store the configuration version actually deployed, not just the latest version in the repository. Artifacts need digests or immutable identifiers to ensure the exact verified binary/image can be deployed.

For IaC, retain:

- Source repository and corresponding commit/tag.
- Module/provider versions and lock files.
- Environment configuration variables without plaintext secrets.
- State files if the tool requires state to manage resources, along with protection and locking mechanisms.
- Policies, permissions, and access bootstrap procedures.
- Resource IDs, account/project, and region references.

Do not restore a state file by overwriting an active state without evaluating drift and locks. State files can contain sensitive data and require protection equivalent to secrets.

## 6. Ensuring Consistency Across Related Data

Backups of individual systems may each be valid yet mutually inconsistent. For example, the database records an order at time T1, a queue snapshot is taken at T2, and object storage is snapshotted at T3. Upon restore, the system may have an order referencing a file that does not yet exist, or an event already processed while the database state remains old.

### Defining Consistency Boundaries

Identify groups of data that must be restored together:

- Primary database and transaction logs.
- Database together with outbox/inbox or event store.
- Metadata database and object storage holding related files.
- Multiple databases participating in a single business workflow.
- Queue offsets and consumer state.
- Schema registry and event data recorded under those schemas.

Document how the consistency point is established: transaction-aware backup, workload quiesce/freeze, snapshot coordination, application hooks, log positions, or checkpoints.

### Crash-Consistent vs. Application-Consistent

- **Crash-consistent:** similar to data state after an abrupt machine shutdown; the filesystem or volume may be block-consistent, but the application requires recovery log replay.
- **Application-consistent:** the application is brought to a safe state or uses native mechanisms to create a transaction-consistent copy.

Storage snapshots are not automatically application-consistent. For databases, prefer native backup mechanisms or snapshot procedures supported by the vendor/database.

### Restore Order

When multiple components depend on one another, define the restore order and synchronization points:

1. Prepare required permissions, keys, network, and infrastructure.
2. Restore the database or canonical data source.
3. Restore compatible schemas, metadata, and configuration.
4. Restore objects/files and verify references.
5. Restore events/outbox/inbox or queues to the checkpoint position.
6. Deploy the matching application version and configuration.
7. Run business validation and reconciliation checks.
8. Open traffic in stages.

The actual order depends on the architecture. Some components must be stood up first but only permitted to receive traffic once data and dependencies are ready.

## 7. Backing Up Configuration, Secrets, and Access Capability

Restoring data without compatible configuration and access permissions can prevent the service from starting. However, secret and key backups require higher protection than ordinary documentation.

### Non-Secret Configuration

Retain the configuration required to reconstruct service behavior:

- Feature flags and configuration states with business impact.
- Endpoints, routing, timeouts, retries, circuit breakers, and pool limits.
- Application and database schemas/versions.
- Networks, DNS, load balancers, and policies.
- Autoscaling, quota references, and resource sizing.
- Dashboards, alert rules, notification routing, and integration configs.

Distinguish configuration rebuildable from code from dynamic configuration changed in production. If dynamic configuration is not synced back to a repository or canonical management system, provide backups/exports and change history.

### Secrets, Keys, and Certificates

- Secret references and management systems.
- Owner, purpose, scope, and environment.
- Key versions, certificate chains, and expiration dates.
- Re-issuance or recovery procedures.
- Break-glass permissions and approvers.
- Evidence of testing backup decryption/reading in a secure environment.

Do not store plaintext secrets in Markdown, sample YAML, backup logs, or unprotected export files. If a backup encryption key is stored in the same failure domain or depends on the very service unreachable after a disaster, the backup can become useless. An independent, protected, and tested key recovery plan is required.

### Identity and Permission Bootstrapping

Recovery teams need a way to access infrastructure when the primary identity system fails. Specify:

- Permitted break-glass identities or accounts.
- Multi-factor authentication methods and where recovery material is stored.
- Authorized approvers and dual-control procedures.
- Least-privilege permissions required to read backups, recover keys, and deploy.
- Procedures to audit and revoke emergency access after recovery.

Do not let recovery instructions depend solely on a lost system or a single unavailable individual.

## 8. Identifying Evidence to Back Up and Store Alongside Backups

Backup evidence serves two roles: confirming the copy was created properly and enabling operations teams to execute a restore. A backup without a catalog, timestamp, data source, and verification results can be hard to locate or lack sufficient basis for selecting the right recovery point.

### Backup Job Evidence

- Job ID, workload, and data source.
- Backup type and creation method.
- Start/end times, duration, and status.
- Consistency point, LSN/SCN/binlog position, or snapshot ID if applicable.
- Size, object/record count, or protected scope.
- Storage location, account/project, region, and secondary copy.
- Encryption/key reference and policy check results.
- Retention, immutability/lock, and expiration time.
- Alerts, errors, retries, and handler.

### Integrity Evidence

- Appropriate checksum/hash or integrity check.
- Results of reading/inspecting backup metadata.
- Record/object counts reconciled against the source.
- Database consistency check or log-chain continuity.
- Signatures, manifests, or catalogs confirming contents.
- Corruption detection results and remediation actions.

A checksum proves contents have not changed since the checksum was generated; it does not prove the business data is complete or that a restore will succeed. Combine it with logical validation and restore testing.

### Restore Capability Evidence

- Restore test ID, timestamp, environment, and backup point used.
- Tool/engine version and recovery configuration.
- Actual restore duration compared against RTO.
- Recovered data point compared against RPO.
- Verification results for schema, record counts, referential integrity, and business logic.
- Verification results for permissions, keys, certificates, and dependency connectivity.
- Executor, reviewer, issues found, and remediation actions.

### Documentation That Must Be Available Outside Production

Certain evidence must remain accessible even if production or the primary documentation system is lost:

- Backup/restore runbooks and contact/escalation lists.
- Backup catalog with paths or resource references.
- Architecture and dependency diagrams.
- Identity, key, and network bootstrap guides.
- Artifact/IaC versions and how to retrieve them.
- RPO/RTO, priority order, and recovery acceptance criteria.
- Restore test history and open gaps.

Maintain reference copies in an appropriate independent administrative domain, with controlled access and periodic verification.

## 9. Designing Retention Policies and Independent Copies

Backups must be kept long enough to recover from anticipated incidents, yet retention must also satisfy cost, privacy, storage obligations, and data deletion requirements.

### Choosing Retention

Determine based on:

- RPO/RTO and rate of data change.
- Incident detection time, including delayed detection.
- Time required to investigate and select a clean point before data corruption.
- Applicable business, audit, contractual, and regulatory requirements.
- Storage, restore, and data transfer costs.
- Deletion policies, legal holds, and data lifecycles.

If malware or accidental deletion is only discovered weeks later, a one-day retention period will not provide a clean recovery point. Balance near-real-time copies with historical recovery points.

### Multi-Copy and Independent Failure-Domain Principles

You can reference the 3-2-1-1-0 principle:

- Maintain multiple copies of data, including the active copy and backups.
- Use at least two suitable media types or storage domains.
- Keep at least one copy at an off-site location.
- Keep one offline or immutable/air-gapped copy suited to the threat model.
- Maintain zero unverified backup errors; verify integrity and restore capability.

This is a design guideline, not a rule replacing risk assessment. What matters is that copies are sufficiently independent from the failure domain, administrative privileges, and identities of the primary system.

### Immutability and Deletion Permissions

Immutable backups or object locks can reduce the risk of modification or deletion during a protection window. Verify:

- Who can create, read, delete, or alter retention locks.
- Whether production admins can delete the entire backup account.
- Whether the immutable duration aligns with retention and deletion requirements.
- How legal holds or exceptions are controlled.
- Whether encryption keys can be independently deleted, rendering backups unreadable.

Do not treat immutability as an absolute guarantee if the same identity administers the workload, backups, and keys.

## 10. Protecting Access and Backup Data

Backups typically contain all sensitive data of a service. Backup copies must be protected at least as strictly as the original data, and sometimes more strictly because backups centralize large volumes of data in one place.

### Required Controls

- Encryption in transit and at rest.
- Separate key management with versioning, auditing, and recovery paths.
- Backup read access restricted by role and duty.
- Deletion/retention-change permissions separated from backup creation permissions.
- MFA and dual control for privileged actions.
- Audit logs for reads, restores, deletions, retention changes, and key operations.
- Network isolation/private endpoints where appropriate.
- No secrets appearing in backup catalogs or logs.
- Non-production data protection when restoring production copies.

### Restoring into Another Environment

When restoring a production backup into staging or an investigation environment:

- Approve the purpose and authorized users.
- Isolate the network to prevent sending real emails, webhooks, or payments.
- Mask/tokenize data where possible.
- Prevent scheduled jobs and automated integrations from causing side effects.
- Use separate credentials for the restored environment.
- Enforce retention and tear down the environment upon completion.

A valid backup does not mean it may be freely restored into any environment. Evaluate data classification and applicable policies.

## 11. Building a Backup Catalog and Scope Matrix

A catalog is an index that helps operators locate the right backup, understand its contents, select a recovery point, and identify who is responsible. The catalog should store metadata and references, avoiding secrets or unnecessary sensitive data.

### Sample Catalog

~~~yaml
service: "<service-name>"
environment: "production"
asset:
  name: "<asset-name>"
  type: "database"
  business_function: "<critical-function>"
  owner: "<team>"
  source_of_truth: true
protection:
  method: "<full-plus-log-or-snapshot>"
  schedule: "<approved-schedule>"
  rpo: "<approved-target>"
  rto: "<approved-target>"
  retention: "<approved-retention>"
  immutable_copy: "<reference-or-not-applicable>"
  encryption_key_reference: "<key-reference>"
location:
  primary: "<backup-vault/account/region>"
  secondary: "<independent-copy-location>"
evidence:
  latest_backup_job: "<job-reference>"
  integrity_check: "<result-reference>"
  latest_restore_test: "<test-reference>"
  last_verified_at: "<YYYY-MM-DD>"
recovery:
  dependencies:
    - "<identity/network/key/schema>"
  runbook: "<runbook-reference>"
  priority: "<recovery-tier>"
~~~

### Reference Scope Matrix

| Asset | Owner | Planned Method | RPO/RTO | Required Evidence |
|---|---|---|---|---|
| Transactional database | Data/DB owner | Full + incremental/log/PITR | Per business requirement | Backup chain, log position, restore test |
| Object storage | Storage owner | Versioning + independent copy | Per rate of change | Object count, checksum, sample restore |
| Queue/event store | Messaging owner | Retention/replay or backup by design | Per event rebuildability | Offset, schema, replay test |
| IaC/config | Platform owner | Version control + protected mirror | Per release/change | Commit, module version, state recovery |
| Secrets/keys/certificates | Security/platform owner | Vault/PKI recovery process | Per access/decryption requirement | Key recovery test, access audit |
| Artifacts/images | Release/platform owner | Registry retention/mirror | Per release needing recovery | Digest, signature, retrieval test |
| Runbooks/architecture | Service owner | Versioned repository + independent reference | Updated per change | Read access and review history |
| Audit/logs | Security/operations owner | Archive per policy | Per investigation/compliance | Retention, integrity, retrieval test |

Fill in RPO/RTO according to approved targets rather than copying one generic value across every row. If an asset lacks an owner or a defined protection method, record the gap and remediation plan.

## 12. Verifying That Backups Are Recoverable

A backup job reporting success only proves that the copy creation step finished per the tool's criteria. It does not prove that the data is complete, decryptable, compatible with the application, or restorable within RTO.

### Automated Post-Backup Checks

- Are job status, duration, and size within baseline?
- Is the full/incremental/log chain continuous?
- Did checksums, manifests, or integrity checks pass?
- Are there abnormal fluctuations in record/object counts?
- Is the backup in the right location/account/region with the right retention policy?
- Has the secondary copy completed rather than remaining pending?
- Is the key reference still active and properly protected?
- Are alerts sent when a job fails or becomes overdue?

### Restore Testing

Execute a restore into an isolated or approved test environment:

1. Select a backup point matching the scenario to verify.
2. Confirm required permissions, keys, artifacts, and tools.
3. Restore data strictly following the runbook.
4. Check schemas, log chains, checksums, and data relationships.
5. Start the application with a compatible version/configuration.
6. Run business and dependency checks.
7. Measure actual duration and recovered data point.
8. Record issues, owners, and remediation actions.

Restore tests should cover both partial data and full recovery scenarios based on criticality. A sample restore can catch basic errors but does not prove a large system can recover within RTO.

### Business Validity Checks

Do not just count rows. Verify:

- Foreign key relationships and object references.
- Balances, totals, order states, and ledgers.
- Processed events versus offsets/checkpoints.
- Absence of duplicate transactions or abnormal gaps.
- Schema compatibility with the application version.
- Intact permissions and audit trails.
- End-to-end operation of critical user functions.

## 13. Roles and Responsibilities

Backup is a shared responsibility across service owners, data owners, platform/operations, security, and application teams.

| Role | Responsibilities |
|---|---|
| Service owner | Define critical functions, impact, RPO/RTO, and recovery priority |
| Data owner | Classify data, define system of record, retention, and integrity |
| DBA/data platform | Select database backup methods, logs, consistency, and restore procedures |
| Platform/infrastructure | Protect IaC, network, storage, accounts, quotas, and backup infrastructure |
| Security/key owner | Protect keys/secrets, access permissions, immutability, and audits |
| Application owner | Identify configuration, artifacts, schemas, dependencies, and business validation |
| Operations/on-call | Monitor backup jobs, handle alerts, execute runbooks, and record evidence |
| Review/approval authority | Approve targets, exceptions, residual risk, and go-live conditions |

Each asset requires a clear owner. If multiple teams share responsibility, record who holds final accountability when a backup fails or a recovery point decision is needed.

## 14. Example: Backup Scope for an Ordering Service

Suppose an ordering service consists of an Order API, a transactional database, a payment worker, a queue, object storage for invoices, deployment configuration, and several external services.

The team analyzes by function:

- Order creation requires the database, schema, API configuration, access identity, and outbox events.
- Payments require payment operation records, provider references, worker configuration, and reconciliation history.
- Invoices require object data, metadata database, encryption keys, and storage access permissions.
- Asynchronous processing requires queues or replayable event sources, offsets, and inbox/deduplication records.
- Restarting the service requires correctly versioned artifacts, IaC, network, secret references, certificates, and service identities.
- Post-incident investigation requires audit logs, backup job history, restore tests, runbooks, and change records.

The team decides the transactional database needs periodic full backups combined with log backups for point-in-time recovery; object storage needs versioning and an independent copy; queues need sufficient retention for replay and a procedure to align offsets with business state; IaC and artifacts must be retained by release; and secrets and keys use a dedicated recovery process.

During a restore test, the database is restored but the application fails to start because the certificate private key resides in a vault without an independent copy. This is a critical gap: the backup data is readable, yet the workload cannot establish secure connections. The team adds a controlled key/PKI recovery procedure, rehearses break-glass permissions, and updates the runbook.

This example shows that backup scope must cover the supporting conditions needed to use the data, not just the database and files themselves.

## 15. Using the Backup Inventory in Operational Readiness Review

ORR must confirm that critical assets are identified, protected, and backed by evidence of recoverability.

### Scope Questions

- Have critical functions and canonical data sources been listed?
- Do databases, objects, queues, events, files, and audit data have owners?
- Can configuration, IaC, schemas, artifacts, and release references be retrieved?
- Do secrets/keys/certificates have a secure recovery procedure?
- Do assets marked as rebuildable have verified sources, procedures, and rebuild times?

### Target and Policy Questions

- Are RPO/RTO approved based on business impact?
- Does the backup method satisfy required consistency and point-in-time recovery?
- Is retention long enough to cover delayed incident detection?
- Are copies independent from production failure domains and admin privileges?
- Have immutability, encryption, key management, and access controls been verified?

### Evidence and Recovery Questions

- Do backup jobs report status and alert on failure?
- Are checksum/integrity verification and a catalog available to locate the right backup?
- Do restore tests measure RPO/RTO and verify business logic?
- Are runbooks, permissions, keys, and dependencies accessible if production is lost?
- Are there owners, reviewers, and actions for open gaps?

If backups have never been restored, keys cannot be recovered, or the catalog cannot identify which copy to use, ORR should record the gap before a deployment decision is made.

## 16. Backup Scoping Checklist

Before handing over the service, confirm:

- [ ] Critical functions, loss impact, and systems of record are identified.
- [ ] RPO/RTO are approved for each critical asset group.
- [ ] Databases, objects, files, queues/events, ledgers, and audit data are reviewed.
- [ ] Application configuration, IaC, schemas, policies, pipelines, and artifacts are recoverable.
- [ ] Secrets, keys, certificates, and bootstrap identities have dedicated protection/recovery procedures.
- [ ] Assets marked rebuildable have verified sources, procedures, and rebuild times.
- [ ] Consistency boundaries and restore order across systems are documented.
- [ ] Backup locations, failure domains, encryption, retention, and immutability are recorded.
- [ ] The catalog includes owners, resource references, backup points, and runbooks.
- [ ] Backup jobs have logs, alerts, integrity checks, and execution history.
- [ ] Restore tests verify data, configuration, keys, and business functions.
- [ ] Evidence remains accessible when production or primary documentation systems are unavailable.
- [ ] Open gaps have owners, deadlines, and risk decisions.

## Conclusion

Backup scope should reflect what a service needs to restore business functions, not merely the data easiest to back up. Databases, objects, queues, configuration, IaC, schemas, artifacts, secrets/keys, access permissions, and operational evidence play different roles yet may all be required for a successful recovery.

When every asset has an owner, RPO/RTO targets, protection methods, copy locations, retention, dependencies, and restore evidence, teams can identify gaps prior to production and orchestrate recovery in a controlled order. Backups only deliver operational value when teams can locate, decrypt, restore, and verify both data and configuration working properly within target objectives.
