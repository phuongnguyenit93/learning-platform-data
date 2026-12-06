# Backup, Data Retention, and Recovery Policies by Operational Responsibility

> **Chapter:** Shared Services  
> **Context:** Platform Engineering's Internal Developer Platform (IDP) — an internal product helping developers self-serve service creation, resource provisioning, workload connectivity, and deployments via golden paths.  
> **Focus:** Defining clear backup, retention, restore, and responsibility policies across application teams, platform teams, data/SRE/security teams, and providers when an IDP delivers databases, caches, queues/event streams, and object storage.  
> **How to Read:** Offering names, APIs, backup schedules, timelines, and calculations in this lesson are **hypothetical design-learning examples**, not mandatory policies or commitments of any specific vendor.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **backup**, **snapshot**, **replication**, **high availability (HA)**, **durability**, **retention**, **archival**, **restore**, **disaster recovery (DR)**, and **business continuity (BC)**.
2. Translate data-protection needs into **RPO/RTO** targets, retention, point-in-time/version recovery, data scopes, and corresponding support levels.
3. Design self-service packages with a **backup/retention/recovery contract**, making supported features, limits, and exclusions explicit.
4. Identify the right **data owner**, operator, restore requester, data validator, and escalation paths.
5. Compare backup/restore mechanisms suited to PostgreSQL/relational DBs, caches, work queues, event streams, and object storage.
6. Design policies for data retention, backup retention, TTLs, versioning, legal holds, and deletion protection without conflating resource lifecycles with data obligations.
7. Build self-service/assisted backup and restore paths with asynchronous APIs, authorization, idempotency, outputs, and verification states.
8. Define backup security: least privilege, separation of duties, encryption/key lifecycles, immutability against tampering/deletion, auditing, and recovery when production accounts are compromised.
9. Plan restore drills, consistency verification, cutovers, rollbacks, or forward recovery by workload.
10. Handle failed backups, partial restore failures, provider timeouts, multi-tenant instances, and lingering backup costs after resource deletion.
11. Measure coverage, backup age, restore success, actual RPO/RTO, drill readiness, compliance, and developer time-to-usable-resource.
12. Author a verifiable operational policy with clear accountability tied to the service catalog, golden paths, policy-as-code, and IDP lifecycles.

## 1. Why Does a "Backup Enabled" Toggle Not Create Recovery Capability?

Imagine team **team-orders** provisioning production PostgreSQL through the IDP. The catalog page displays `"Backup enabled: Yes"`. One day, an application deployment accidentally drops the transactions table. When requesting recovery, the application team discovers:

- They do not know how long backups are retained or whether **Point-in-Time Recovery (PITR)** is supported.
- Backups may exist, yet access permissions or encryption keys are gone.
- Snapshots cover the entire instance containing multiple teams' data, so overwriting blindly is impossible.
- Restoring into an isolated environment was never tested, leaving unknown whether the copy is even readable.
- Nobody is designated to approve the recovery point or verify the data.
- The provider reports restore completed, yet the app cannot connect and the schema is incompatible.
- Queues kept processing events emitted after the restore point, skewing data state.
- After the incident ends, users do not know how long the new backup and old resource are kept.

**Having backups does not mean having verified recoverability.** An IDP is responsible for turning these questions into concrete policies and supported operational paths.

### 1.1. Three Different Promises

| Promise | Meaning | Required Evidence |
| --- | --- | --- |
| **Backup configured** | System declared and enabled backup methods per policy | Configuration and policy state |
| **Recoverable** | Fresh-enough recovery points, usable data/keys, feasible restore workflow | Backup inventory, integrity checks, and restore drills |
| **Recovery objective met** | Recovered within committed data-loss and time bounds | Measured actual RPO/RTO against scenario and target |

A provider may report a backup job **SUCCESS** while the copy cannot recover a business workflow spanning multiple datastores. Conversely, a cache holding reproducible data may **not need** the same backup regimen as a transactional database.

### 1.2. Recovery Contracts Belong Inside Offerings

If an IDP offers **PostgreSQL Dev Standard** and **PostgreSQL Production Standard**, both must clarify:

- Are backups automated, at what frequency, and how verified?
- How long are backups and transaction logs retained?
- Is restore self-service or approval/operator-gated?
- Is PITR supported, and over what window?
- Can it restore to a new instance, in the same or another region?
- Who owns the data, encryption keys, and costs?
- Have restore drills run, and which RPO/RTO levels are truly backed?
- What is explicitly not promised?

Never slap "production ready" onto an offering just because the cloud provider has a backup checkbox while the org lacks operations, testing, monitoring, and support.

## 2. Core Concepts: Data Protection Is More Than Making Copies

| Concept | Pragmatic Definition | Do Not Equate With |
| --- | --- | --- |
| **Backup** | Managed copy/recovery point governed by protection goals and retention | Replicas, arbitrary temporary snapshots |
| **Snapshot** | Point-in-time state capture per provider/engine mechanics | Always application-consistent |
| **PITR** | Recovery to a timestamp within a supported window using base backups + logs | Restoring from any point in history |
| **Replication** | Maintaining data copies across nodes/regions | Independent backup, protection from all accidental deletes |
| **HA** | Reducing downtime on component failure | Protection against logical corruption or ransomware |
| **Durability** | Likelihood accepted writes survive failures per contract | Availability or business-correct data |
| **Retention** | Policy governing how long data/backups are kept under conditions | Instance TTL, backup frequency |
| **Archival** | Moving cold data to long-term storage per policy | Fast default restores |
| **Restore** | Reconstructing data/resources from protection points | Immediately usable by the app |
| **Disaster Recovery** | Recovering systems after major outages with scope and ops plan | Merely enabling replication |
| **Business Continuity** | Sustaining acceptable business execution during disruptions | A single database restore script |
| **Legal hold** | Obligation to preserve data blocking normal deletion | A TTL that auto-deletes at expiry |
| **Immutability** | Preventing modification/deletion of copies within configured scope | Immunity to all threats if keys/trust break |

### 2.1. Replicas Are Not Backups

If an app deletes records by mistake and deletes replicate to replicas, both primary and replicas lose those records. Replicas mitigate certain infrastructure outages, yet separate backup/PITR/versioning mechanisms are needed to recover from logical errors.

### 2.2. Snapshots Do Not Guarantee Business Consistency

A filesystem or block-storage snapshot may capture only crash-consistent state or a specific consistency tier. For databases, verify whether the engine coordinates checkpoints/logs, active transactions, write ordering, or quiescing.

If an app writes transactions across a database and object storage simultaneously, independent snapshots at two timestamps do not automatically form a **cross-system consistent recovery point**. Account for data flows/outboxes, replay, reconciliation, and decision authority in the DR plan.

### 2.3. "7-Day Backup" Can Mean Several Things

State precisely:

- Keep **each backup** for 7 days after creation?
- Support PITR to any second within a 7-day window?
- How long is the final snapshot kept after an instance is deleted?
- Do transaction logs have different retention than base backups?
- Retention measured by **calendar days** or exact duration?
- Are there minimum retention, immutability windows, or legal holds?
- Where are timezones/UTC and deletion boundaries calculated?

Never leave users guessing from an ambiguous `"7d retention"` label lacking a source of truth.

## 3. Defining Targets: RPO, RTO, Which Data, Which Scenarios

### 3.1. RPO and RTO

**RPO (Recovery Point Objective)** is maximum acceptable data loss, usually expressed as a duration. **RTO (Recovery Time Objective)** is the target maximum time to restore service after an outage.

~~~mermaid
flowchart LR
    A["Last usable recovery point"] --> B["Incident timestamp"]
    B --> C["Verified restored service"]
    A -. "Data gap to evaluate: actual RPO" .-> B
    B -. "Elapsed recovery duration: actual RTO" .-> C
~~~

These are targets measured per incident, not properties automatically generated by a Backup toggle.

### 3.2. Quantitative Example

Suppose an app accidentally wipes data at **14:00**. The last valid recovery point reflects data up to **13:45**. The application is restored and accepted at **16:10**.

- **Data gap vs. incident time:** 15 minutes, assuming no other log/replay source recovers transactions between the two timestamps.
- **Elapsed time from incident to acceptance:** 2 hours 10 minutes.

If the offering targets a 10-minute RPO, this event **misses** the goal at 15 minutes lost; if RTO is 3 hours, it **meets** the time target assuming measurement began at 14:00.

In reality, the "last surviving data" timestamp must be verified via logs/transactions/reconciliation, not just reading a backup timestamp. A backup started at 13:45 might not include every transaction committed up to 13:45.

### 3.3. Classify Recovery Scenarios

| Scenario | What Must Be Protected | Blind Spot If You Only Have Backups |
| --- | --- | --- |
| Accidental record/table deletion | Point-in-time accurate data | No PITR/logical recovery |
| Node/instance loss | Service availability and data | No failover/restore path |
| Engine/upgrade failure | Schema and compatibility | Backup incompatible with new version |
| Leaked keys or credentials | Unaltered/undeleted copies | Backups share compromised admin permissions |
| Region outage | Data copies and compute in another region | Backups sit in same failure domain |
| Prolonged corruption | Identifying clean historical copy | Retention too short or all copies tainted |
| Faulty app deployment | Cross-DB/queue/object state consistency | Restoring one datastore skews others |
| Ransomware/insider threat | Recovery from isolated backups | Attacker deletes/alters backups via broad access |
| Lifecycle deletion | Accurate retention/holds | TTL wrongly wipes backups or keys |

RPO/RTO require **scenario scope**: single-node loss, instance failure, regional outage, or widespread corruption? One number rarely applies to all scenarios without stating assumptions/exclusions.

### 3.4. Recovery Objectives Trade Off Across Multiple Dimensions

Lowering RPO typically demands denser log shipping/snapshots or replication; lowering RTO may require warm standbys, automation, spare capacity, and more frequent drills. Both affect cost, data safety, and complexity. A low-RPO design does not automatically guarantee a low RTO.

## 4. Commitment Layers: Provider, Offering, Workload, and Business

An IDP offering databases as an internal product cannot simply link the provider's SLA and treat it as a whole-system recovery contract.

| Layer | What Is Measured/Committed | Typically Involved Parties |
| --- | --- | --- |
| **Provider infrastructure** | Durability, availability, product backup mechanics | Cloud provider / operator |
| **Platform offering** | Backup policies, access, restore workflows, support, observability | Platform team + data/SRE |
| **Workload service** | App reconnects and health endpoints pass post-restore | Application team |
| **Business journey** | Orders, payments, reports, or business transactions accurate | Business/data owner + app team |
| **Governance** | Retention, residency, legal holds, audits, and data erasure | Data governance/security/compliance |

### 4.1. "Backup Success" Differs from "Business Recoverable"

A database restore may finish while:

- The API still points to the old endpoint.
- Current deployment migrations clash with the restored schema.
- Queue replay causes duplicate processing.
- Invoice files in object storage mismatch order state.
- Encryption keys needed for older objects are gone.
- Consumer credentials were not created on the restored instance.

**Recovery completion criteria** must be defined at the right level: resource healthy, bindings ready, data validated, app smoke tests, and owner sign-off when required.

### 4.2. Operational Support Does Not Replace Data Ownership

The platform team can run backup automation without having authority to delete customer transaction histories. The data owner can approve retention without executing PITR directly. Build a responsibility matrix separating **decision rights** from **technical execution**.

## 5. Data Lifecycles and Coexisting Copies

Data can exist across multiple copies simultaneously:

~~~mermaid
flowchart TB
    A["Primary application data"] --> B["Managed backup / snapshots"]
    A --> C["Replica / HA"]
    A --> D["Archive / export"]
    A --> E["Observability / audit logs"]
    B --> F["Backup copy in separate boundary"]
    B --> G["Restored test instance"]
    D --> H["Long-term retention / legal hold"]
    C --> I["Failover target"]
~~~

Deleting an instance does not automatically delete every branch. Conversely, fulfilling a data erasure request cannot succeed accurately unless inventory knows where all copies reside.

### 5.1. Why Data Inventory Matters

Before writing retention rules, know:

- Which service/owner owns the primary data?
- Which datastores, buckets, logs, exports, and copies exist?
- Which backups contain multiple teams'/tenants' data?
- Are there cross-region/cross-account archives, replicas, or DR copies?
- Are there dedicated encryption keys or shared-key dependencies?
- Does sensitive, regulated, or privacy-governed data exist?
- Can deletion workflows honor expirations, legal holds, and exceptions?
- Who holds authority to purge, restore, export, and audit?

Never infer all copies solely from one portal resource ID if backups/exports can be generated out of band.

## 6. Designing Policies from Data Class and Risk Level

A company can use **data classification** and **business criticality** to define recovery tiers, yet should never arbitrarily pair "critical" with unproven RPO/RTO numbers.

### 6.1. Example Classification Table

| Criterion | Questions When Defining a Tier |
| --- | --- |
| Data class | Synthetic, internal, confidential, regulated, personal? |
| Criticality | How long an outage causes what impact? |
| Data loss tolerance | Maximum acceptable transaction or time loss? |
| Recovery scope | Record/table, DB instance, region, entire app? |
| Data lineage | Does a source system exist to rebuild from? |
| Reconstruction cost | How long to rebuild/replay and is evidence sufficient? |
| Retention obligations | Which laws, contracts, business rules, or erasure rights apply? |
| Restore authority | Who requests, approves, and validates? |
| Operations | Who handles incidents; after-hours capability? |
| Budget | Acceptable protection and standby-capacity spend? |

### 6.2. Illustrative Tiers

| Dimension | **Dev/Test Recoverable** | **Production Standard** | **Production Critical** |
| --- | --- | --- | --- |
| Data | Synthetic/test per policy | Permitted production | Critical data/workloads per review |
| Backup | Dev policy, possibly fewer copies | Verified backup schedule and restores | Advanced recovery architecture and drills |
| RPO/RTO | May omit fixed numbers | Targets when verified | Tighter targets if capacity supports |
| Restore | Possibly assisted | Supported workflow | Escalation/on-call and DR exercises |
| Retention | Per test needs and obligations | Per data governance | Per specialized requirements |
| Failure domain | May share zone/infra | Per availability tier | Cross-zone/region analysis required |
| Backup protection | Access, encryption, audit | With split privileges/defense in depth | Stronger isolation/immutability if needed |
| Cost | Cost-saving and TTL prioritized | Cost balanced with risk | Substantial standby may be required |

**Note:** Tier names do not automatically guarantee HA, PITR, multi-region DR, or 24/7 support. Capabilities must be documented in detail on the service catalog and approved per real accountability.

### 6.3. Non-Negotiable Questions

- If backups exist, **whose data do they hold**?
- Does the platform have authority to restore, or must the data owner approve?
- Minimum/maximum backup retention duration?
- When a backup job fails, what happens to SLOs and alerts?
- When a resource is deleted, are backups deleted along with it?
- If an encryption key is revoked, can data still be recovered?
- Are DR copies in another region allowed by residency policies?
- If an application spans three datastores, what checkpoint yields business consistency?

## 7. Fields Needed in a Service Offering's Backup Policy

A **backup policy** is a versioned, owned operational contract with applicability rules—not just a cron schedule.

| Field | Details Required |
| --- | --- |
| Policy ID/version | Identifier and traceable changes |
| Applicability | Offering type, engine, environment, data class |
| Backup method | Snapshots, physical/logical backups, PITR/log shipping, versioning |
| Backup schedule | Frequency/window and triggers after major changes |
| Recovery-point range | Earliest/latest recoverable points per semantics |
| Retention | Minimum/maximum, deletion, exceptions, legal holds |
| Isolation | Region/account/project, encryption/key ownership |
| Immutability | Yes/no, scope, and lock duration |
| Verification | Integrity checks, test restores, and evidence |
| Restore modes | In-place, new instance, table/object-level, alternate region |
| Eligibility | Who self-serves, who needs approval |
| RPO/RTO | Scenario targets, measurement method, assumptions |
| Monitoring | Backup age, failures, restore success, key availability |
| Operations | Support hours, incident escalation, and runbooks |
| Cost | Backup GB-month, requests, egress, restore compute, retained data |
| Lifecycle | Post-deletion backups, expiration, archiving, final deletion |
| Exceptions | Authorized workflow, expiry, audit |

### 7.1. Example Policy in YAML

~~~yaml
# Illustrative schema, not an actual CRD or provider standard.
apiVersion: platform.example.org/v1
kind: DataProtectionPolicy
metadata:
  id: postgres-dev-recoverable
  version: "1.0"
  ownerTeam: platform-data
spec:
  appliesTo:
    offerings: [postgresql-dev-standard]
    environments: [dev, test]
    allowedDataClasses: [synthetic, approved-test]
  backup:
    method: provider-managed-snapshot
    frequency: "daily"
    retentionDays: 7
    encryptionRequired: true
    accessProfile: backup-operator-scoped
    crossRegionCopy: false
  restore:
    modes: [restore-to-new-instance]
    accessModel: assisted
    verification:
      - snapshot-visible
      - data-integrity-check
      - app-identity-connectivity
      - owner-validation
  governance:
    resourceDeletionDoesNotOverrideHold: true
    onResourceDelete: retain-backups-per-policy
    auditRequired: true
  monitoring:
    backupAgeAlertRef: alerts/postgres-dev-backup-age
    failedBackupAlertRef: alerts/postgres-dev-backup-failure
  support:
    route: platform-data-help
    hours: business-hours
  limitations:
    productionRpoRtoCommitted: false
    regionOutageRecoveryCommitted: false
~~~

**Accurate reading:** Daily snapshots with 7-day retention is a hypothetical policy for test data. It **does not** promise recovery to any moment of the day, an exact 24-hour RPO in every scenario, or a few-minute RTO.

### 7.2. Policies and Offerings Must Be Versioned Separately

- **Offering version:** user contract and features, e.g., new PITR support.
- **Backup policy version:** schedule, retention, security, and restore modes.
- **IaC/provider config version:** implementation mechanics.
- **Runtime engine/version:** backup format reading and compatibility.
- **Data schema/application version:** whether the app can use restored data.

Changing backup retention from 7 to 30 days impacts cost, compliance, and access even if the Create API is unchanged. Communicate and audit per established rules.

## 8. Selecting Backup Types by Goal and Engine Traits

Never enable one identical backup job across every datastore type.

### 8.1. Physical, Logical, and Snapshot

| Method | Suitable For | Trade-Offs to Check |
| --- | --- | --- |
| Physical backup | Backing up data and engine structures at physical level | Engine/version/format compatibility, consistency |
| Logical export | Databases/schemas/tables or extractable data | Duration, restore ordering, roles/permissions |
| Provider snapshot | Restoring instances/volumes per provider semantics | Scope, accessibility, restore granularity |
| Transaction/WAL logs | PITR when engine and policy support | No missing log segments, valid base backup |
| Application-level export | Structured business/records | Must manage schema, consistency, dependencies |
| Object versioning | Retaining prior object versions per policy | Old versions still cost money; does not block all deletes |
| Replication | Availability/read scale, some DR paths | Can replicate logic errors, lag, and corruption |

### 8.2. Backup Consistency

Before declaring recoverable, ask:

- Does the backup guarantee transaction consistency per the engine?
- Does the app need write pauses/quiescing or coordinated checkpoints?
- Must transaction logs and metadata be included to recover?
- Are secrets/keys, grants, extensions, stored procedures, and job schedules protected?
- Do external data stores (object files, queue offsets) have a sync point?
- Are integrity validation/checksums and test restores possible?

**Technically successful backups do not prove business correctness.** Application owners must check suitable invariants: balances, orders, checksums, data reconciliation.

## 9. PostgreSQL/Relational Databases: PITR, Roles, and Data Recovery

Transactional databases are classic cases needing targeted backups. In PostgreSQL, PITR typically pairs base backups with continuous WAL archiving when deployed appropriately; managed databases may offer different abstractions.

### 9.1. Requirements to Declare

- Instance/engine version and data owner.
- Backup method, schedule, start/end times, and retention.
- PITR capability, available window, and granularity.
- Encrypted backups/transaction logs, key holder, and location.
- Replicas/HA and failure domain if present.
- Restore to new instance vs. in-place, and limits of each mode.
- DB users/roles, networking, and TLS during restore.
- Extensions, schema migrations, and client compatibility.
- Process for verifying transaction integrity.
- Post-cutover rules for the old instance.

### 9.2. Illustrative PITR Workflow

Suppose order-api writes bad data at 10:34. Users want to revert before the faulty operation:

1. Isolate the faulty action and agree on the recovery point with the data owner.
2. Verify the PITR window covers that timestamp and logs/base backups are intact.
3. Evaluate valid data written after that timestamp; rolling back the entire DB could lose good records.
4. Consider restoring to an isolated instance, extracting needed records, or applying compensating changes instead of overwriting production.
5. Recover technically per runbook; verify integrity and schema.
6. Verify connections using app identity and TLS.
7. Reconcile business state with downstream/queue/object storage.
8. Approve cutover and record audit/incident logs.
9. Clean up recovery copies, temporary backups, and permissions per retention once unneeded.

**Never automatically pick the second before an error** without assessing valid transactions that a full restore would discard.

### 9.3. Restore Permissions and Environments

A production copy restored into staging carries sensitive data. Never automatically allow staging developers to read full production data just because an instance was restored from backup.

Options:

- Restore inside a private recovery environment with restricted access.
- Mask/tokenize data per policy before broader access.
- Restrict permissions strictly to restore operators and data owners.
- Audit all access and exports.
- Clean up the recovery instance/copies once the purpose concludes.

### 9.4. Connection and Schema Compatibility

The provider may restore the DB cleanly while:

- The current app deployment expects a newer schema.
- Roles or secret references changed.
- IPs/DNS or certificates are new.
- Connection pools cache old endpoints.
- Migrations or async consumers trigger side effects.

Thus **RESTORE_SUCCEEDED** technically differs from **APPLICATION_RECOVERED** and **BUSINESS_VALIDATED**.

## 10. Caches: When Not Backing Up Is an Intentional Decision

Caches typically hold data reconstructible from source systems. Therefore a **Cache Dev Ephemeral** offering can explicitly state **no cache data backups** when aligned with use cases, policies, and failure tolerance.

### 10.1. Questions Before Deciding

- Is cached data 100% reproducible from other sources?
- Does the app handle TTLs/eviction?
- When the cache vanishes, can the source DB survive a cache stampede?
- Does the cache hold sessions, locks, job state, or irreplaceable data?
- Does the engine offer persistence/replication, and does the package commit to them?
- How long does cold start/warm-up take?
- Does a shared cache hold keys for multiple tenants?
- When recovery is needed, is point-in-time recovery required?

### 10.2. Never Label Critical Data "Ephemeral"

If an app uses a cache as the sole store for payment sessions/state, skipping backups can lose business data. Re-evaluate the **storage architecture**; lengthening TTL or enabling persistence does not necessarily turn a cache into a transactional database.

### 10.3. Recovery May Mean Rebuilding Rather Than Restoring

A cache runbook might look like:

1. Isolate the failed instance or provision a replacement per offering.
2. Restore networking/identity/TLS and bindings.
3. Cap client retries and requests hitting the source DB.
4. Rebuild/warm the cache from source data in priority order.
5. Measure hit rate, latency, and source load post-recovery.
6. Verify key isolation if multi-tenant.

In the contract, distinguish **RTO to restore cache reachability** from **warm-up time until app performance stabilizes**. Those two milestones can differ.

## 11. Work Queues: Retention, Retries, and Recovery Are Not Backups

Queues and brokers store messages, handle acks, visibility timeouts, retries, and dead-letter queues (DLQs). They **do not automatically** provide a history to reconstruct all business state.

### 11.1. Targets to Define

| Scenario | Data-Protection Question |
| --- | --- |
| Consumer crashes | Under what semantics are unacked messages redelivered? |
| Producer sends duplicates | Are consumers idempotent? |
| Message fails repeatedly | Are there DLQ, retention, and an owner? |
| Queue accidentally deleted | Can messages be regenerated from source/outbox? |
| Payload contains sensitive data | What are encryption, TTL, and access rights? |
| Region/broker outage | How far do retention/replication and failover reach? |
| Retries after database restore | Does replay cause duplicate side effects? |

### 11.2. A Work Queue Contract

Example:

- Queue has published message retention.
- Retries/backoff and DLQ have controlled defaults.
- Producer identity publishes only; consumer identity receives/acks only.
- App team owns idempotent processing and business side effects.
- Platform manages broker provisioning/monitoring/ACLs and capabilities per offering.
- Purge/delete/rewind actions require separate permissions and procedures.
- If message backup/replay is unsupported, state plainly that **recovering deleted messages is not promised**.

A 3-day queue retention does not prove previously acked and deleted messages can be replayed. Know the engine semantics.

### 11.3. Data Safety When Restoring a Database While Queues Keep Running

If a database reverts to 10:00 while queues processed through 10:20, consumers may already have sent emails or written to other services. Restoring the DB alone creates divergence.

Coordinate:

- Pause/drain producers/consumers when appropriate.
- Record recovery points and offsets/checkpoints per technology.
- Assess which messages to replay/skip and who has authority.
- Use idempotency keys, outbox/inbox, or reconciliation.
- Account for irreversible side effects (emails/payments).
- Obtain business/data-owner approval before cutover.

**Never promise transactional consistency across databases and queues** without matching architecture and recovery procedures.

## 12. Event Streams: Offsets, Retention, and Bounded Replay

Event streams differ from work queues by retaining logs for multiple consumers and supporting retention-bounded replay, yet:

- Logs have retention/compaction limits per provider and config.
- Consumer offsets/checkpoints have their own lifecycles.
- Adding/removing partitions affects ordering and routing depending on technology.
- Schemas/event contracts evolve across versions.
- Producers can also emit faulty or duplicate data.
- Stream retention does not replace data lineage and archives when long-term retention is obligated.

### 12.1. A Consumer Recovery Request

Suppose a reporting consumer suffered a logic bug and wants to replay from time T:

1. Verify data since T remains within retention.
2. Check event schema versions and parsing compatibility.
3. Use a separate consumer group/offset if suitable to avoid disrupting live consumers.
4. Estimate replay load cost and shared-broker impact.
5. Guard side effects with idempotency.
6. Measure lag and reconciliation results.
7. Clean up replay consumer and log audit.

### 12.2. When Long-Term Event Preservation Is Needed

If event data carries multi-year audit obligations, a **policy-managed archive/data lake** beyond operational broker retention may be needed. The archive path needs its own owner, encryption, retention, deletion/holds, and restore tests.

**Stream retention** and **archive retention** are separate contracts; never use a `"keep forever"` field to obscure costs and retrieval behavior.

## 13. Object Storage: Versioning, Retention, Archival, and Controlled Deletion

Object storage typically holds files, images, records, exports, and backups. One bucket may hold multiple data types with different retention obligations; storage classes, versioning, lifecycles, and permissions must match data policy.

### 13.1. Mechanisms and Limits

| Mechanism | Value | What to Verify |
| --- | --- | --- |
| Versioning | Access prior object versions while retained | Version history, delete markers, permissions, and costs |
| Replication | Copy to another location | Replication lag, scope, encryption/keys, propagating logical deletes |
| Object retention lock | Block deletion/modification for a period per provider feature | Lock mode, legal holds, keys, authority |
| Lifecycle rules | Transition storage tiers or delete by condition | Tags/prefixes/versions, minimum durations, data class |
| Archive tier | Lower storage costs for certain workloads | Retrieval delays, request fees, restore workflows |
| Object checksums/integrity | Detect certain data corruptions | Algorithms, verified data, end-to-end verification |
| Bucket IAM/policies | Constrain GET/PUT/LIST/DELETE and admin | Action/prefix permissions, role trust, audits |
| Encryption/key management | Protect data at rest and in transit | Key availability, rotation, separation, restores |

### 13.2. Versioning Is Neither Free Nor Immutable

Enabling versioning lets old versions persist long after users think an object was deleted. That helps recover from overwrites yet creates risks of retaining data past retention and rising costs.

Never claim **objects are immutable** just because versioning is enabled. Immutability requires provider-enforced modification/deletion locks properly configured with evaluated admin rights and retention.

### 13.3. What an Object Storage Package Must Clarify

For example, **Private Object Storage Production** may publish:

- Private access is mandatory, never public by default.
- Workload identities get PUT/GET only on the right bucket/prefix.
- Encryption at rest and TLS per policy.
- Versioning/retention per data class/tier.
- Lifecycle transitions, retrieval, and deletion behavior.
- Conditions for using presigned URLs.
- Whether out-of-region backups/copies/replication exist.
- Which object versions can be restored, by whom, and how long it takes.
- Costs for GB-month, old versions, retrieval, requests, and egress.
- Legal holds and that policy overrides are disallowed in standard self-service.

### 13.4. Deleting a Bucket Is a Multi-Step Problem

A bucket may still contain:

- Current objects, old versions, and delete markers.
- Incomplete multipart uploads.
- Retention/holds blocking deletion of certain versions.
- Cross-region replicas or archive copies.
- Unexpired presigned URLs and active IAM roles.
- Access logs/audit data and residual billing.

**Delete bucket successful** must not mean "all data and all copies were destroyed" if these items were not evaluated under policy.

## 14. Retention: Separating Resource Lifetime from Data Retention Obligations

In an IDP, users may encounter several time fields serving different purposes.

### 14.1. Seven Common Retention Windows

| Period | Target | Example Meaning |
| --- | --- | --- |
| **Resource TTL** | Dev/preview instances | When to review resource reclamation |
| **Primary data retention** | Business data | How long data must/may stay in the app |
| **Backup retention** | Snapshots/logs/backup copies | Which backups expire and when |
| **PITR window** | Recoverable time range | How far back recovery can reach |
| **Object version retention** | Noncurrent object versions | How long old versions survive |
| **Archive retention** | Cold/archive tier data | When it can be retrieved/deleted |
| **Audit/log retention** | Evidence of access, edits/deletions, incidents | How long history remains auditable |

### 14.2. Relationship Between Retention and Deletion

A **14-day TTL** on a dev database may permit deleting the instance after verification. It does not automatically permit deleting backups if backup retention is 30 days. Conversely, a 30-day backup retention does not mean the instance must stay running for 30 days.

A user erasure request may be governed by privacy/contract rules while backups follow delayed handling or restoration restrictions per policy. Involve Data Governance/Legal review when obligations conflict rather than inventing one rule for all orgs.

### 14.3. Minimums, Maximums, and Exceptions

A useful retention policy specifies:

- **Minimum retention:** do not delete earlier than mandatory threshold.
- **Maximum retention:** do not retain longer than permitted or necessary.
- **Trigger:** when counting starts—creation, deletion, contract end, or business event.
- **Scope:** data type, tenant, environment, region, backup version.
- **Hold/exception:** which conditions pause deletion?
- **Authority:** who decides and approves exceptions?
- **Enforcement:** which provider lifecycle/policy and job executes it?
- **Evidence:** audits verifying timely retention/deletion.
- **Residual:** which systems still hold copies and why.

Real retention periods must come from business and legal requirements confirmed by authorized parties—never copied from a cloud default.

### 14.4. Example Conflict in a Shared Bucket

Team-lab stores test images needing cleanup in 14 days; team-audit stores documents requiring multi-year retention. Sharing one bucket without separated data lifecycles means a blanket rule can:

- Delete audit records prematurely.
- Retain test images longer than allowed.
- Disrupt storage-class transitions and retrieval fees.
- Create overly broad deletion permissions.

Solutions include separate buckets, prefix/tag policies if the provider **enforces accurately**, or separate offerings/data tiers. Never assume naming a prefix protects data obligations.

## 15. Legal Holds, Immutability, and Authorized Data Deletion

A copy protected from unauthorized deletion defends against ransomware or human error, yet stronger protection demands even stricter governance over retention and key lifecycles.

### 15.1. Permission Boundaries to Separate

- Permission to create backups or change backup schedules.
- Permission to view backup inventory and metadata.
- Permission to read/export data from backups.
- Permission to restore into an environment.
- Permission to alter retention/immutability policies.
- Permission to delete or release holds.
- Permission to manage encryption keys.
- Permission to alter backup operator IAM.
- Permission to create or delete the source resource.

Never bundle all of these into a single credential used daily by app runtimes or developers.

### 15.2. Tamper/Delete Protection Must Account for Attack Paths

| Risk | Consideration |
| --- | --- |
| Production admin account compromised | Are backups in a boundary outside those admin privileges? |
| Attacker shortens retention to wipe quickly | Are policy locks/approvals and auditing enforced? |
| Key deleted or locked out | Are key lifecycle, recovery, and separation of duties in place? |
| Corrupted snapshot | Integrity checks, multiple recovery points, drills |
| Backup jobs stop running for days | Backup-age alerts and owner escalation |
| Restores expose sensitive data | Isolated scope, role/time-bound access, and audits |
| Unauthorized cross-region copy | Residency/data classification policies |
| Immutability retains data too long | Retention reviews, capacity, and erasure obligations |

### 15.3. Never Advertise Immutability as an Absolute Guarantee

Object lock/immutable backup semantics, lock levels, and authorities vary across providers/engines. If account identities or encryption keys are destroyed, an "immutable" backup may become unusable. If backups are never tested, locking inconsistent data still fails recovery.

**Protection mechanisms defend against a defined set of risks**, not every conceivable threat.

### 15.4. Data Minimization and Right to Erasure

A system may need to delete data after a window or upon valid request. Backup immutability/retention must align with authorized retention/deletion obligations. Platform teams should build classification, approval, audit, and expiration mechanisms—never make legal determinations on behalf of accountable parties.

## 16. Protecting Backups via Identity, Network, and Encryption

### 16.1. Separating Application and Backup Operator Permissions

~~~mermaid
flowchart TB
    App["Application workload identity"] --> Primary["Primary resource"]
    Operator["Scoped backup operator"] --> Primary
    Operator --> Vault["Backup vault / protected storage"]
    IAM["Policy + Audit + Approval"] --> Operator
    IAM --> Restore["Time-bound restore operator"]
    Restore --> Vault
    Restore --> Recovery["Isolated recovery environment"]
    Key["Managed encryption keys + policy"] --> Vault
    Key --> Recovery
    Recovery -. "Validation / approved cutover" .-> App
~~~

- Runtime workloads hold only business permissions.
- Backup operators hold resource/backup-scoped permissions, not full application data access by default.
- Restore operators require permissions and approvals matching the data revealed during restore.
- Key managers and retention decision-makers may need separation of duties.
- Access to backup inventories and logs can also reveal sensitive metadata.

### 16.2. Encryption at Rest and in Transit

Backup policies should specify:

- Is data encrypted at rest?
- Do backup transfers/copies use TLS or supported transport protection?
- Which account/region holds keys and who owns them?
- Can key rotation break reading older backups?
- Does key retention at least cover backup retention?
- Can restores in a new region/account access keys per authorization?
- Is every decrypt/restore logged/audited?

**Destroying a key at the wrong time makes backups unrecoverable**, even while snapshots/objects remain.

### 16.3. Never Route Backups Through Unmanaged Paths

Dangerous practices:

- Downloading production database exports/snapshots to personal laptops.
- Uploading backups to public buckets for convenience.
- Pasting credentials/keys into CI logs, chat, or tickets.
- Copying production backups into dev without data controls.
- Keeping encryption keys and backups under one unprotected shared admin credential.
- Restoring into projects with broader read access than production.

Golden paths should provide **approved restore targets** and controlled data access to eliminate these workarounds.

## 17. Multi-Tenancy: When One Backup Holds Multiple Applications' Data

Sharing instances saves money yet can complicate single-tenant recovery.

### 17.1. Two Separate Issues

1. **Isolation of access:** can tenant A read tenant B's backups or data?
2. **Isolation of recovery:** can tenant A be restored without rolling back tenant B's data?

A shared PostgreSQL instance with strong role/schema isolation may still take snapshots only at the whole-instance level.

### 17.2. Restoring One Tenant on a Shared Database

Suppose team-orders and team-billing run separate logical DBs on one instance:

1. Team-orders discovers a table was accidentally dropped.
2. Never overwrite shared production with the snapshot, which would roll back team-billing.
3. Create a separate recovery instance inside an authorized boundary.
4. Restore the backup and verify DBs/roles/schemas.
5. Extract team-orders's data under proper permissions, data classification, and app checks.
6. Apply verified changes/cutover to team-orders's resource.
7. Reconcile good transactions created after the backup timestamp.
8. Delete the recovery copy and revoke permissions per retention.

If the engine/provider lacks a safe path to restore a single tenant, the offering must publish **assisted/limited restore** or choose stronger resource isolation.

### 17.3. Securing the Recovery Environment

Recovery instances hold point-in-time data that may contain sensitive records. Require:

- Private networking and scoped permissions.
- Fresh credentials; never reuse shared admin passwords across teams.
- Encryption/key access per policy.
- Restricted exports, logs, and debug dumps.
- Dedicated owner and TTL/lifecycle for recovery resources.
- Cost monitoring and cleanup criteria.
- Auditing of who accessed and extracted data.
- Cross-tenant negative access tests where applicable.

### 17.4. Dedicated Does Not Remove All Shared Recovery Risks

Two dedicated instances can still share dependencies on:

- Backup vaults or key services.
- Region and identity providers.
- Backup controllers with shared bugs.
- On-call teams and change processes.

Map actual **failure domains** rather than inferring recovery resilience solely from the word "dedicated."

## 18. Responsibility Matrix: Who Decides, Who Executes, Who Validates?

This is the core of operational policy. "Platform handles backups" is incomplete because **data decisions** differ from **technical tasks**.

### 18.1. Sample Accountability Matrix

| Activity | Application Owner | Platform Team | DBA/SRE/Data Services | Security/Governance | Provider |
| --- | --- | --- | --- | --- | --- |
| Classify data | States type and purpose | Checks in offering | Advises on constraints | Defines policies/approvals | Does not decide business obligations |
| Select recovery tier | Proposes RPO/RTO and impact | Catalog/support contract | Evaluates feasibility | Reviews as needed | Supplies technical capabilities |
| Configure backups | Declares intent | Policy/IaC/workflow/audit | Designs and operates per tier | Controls permissions/retention | Backup API/backend |
| Monitor jobs | Monitors app impact | Alerts and status | Fixes backup engine/jobs | Reviews control failures | Provider state |
| Request restore | States data, timestamp, purpose | Authz, workflow/status | Preflight, executes recovery | Approves sensitive data | Restore mechanism |
| Choose recovery point | Business approval | Records decision log | Advises technical feasibility | Checks data policy | Available backups/PITR |
| Verify DB/schema | Runs app tests, reconciles | Binding/health refs | Verifies integrity/engine | Audits when needed | Restore state |
| Approve cutover | Accountable for business impact | Orchestration/communications | Runbooks and engineering | Risk-based | Resource operations |
| Retain/delete copies | Confirms purpose | TTL/lifecycle implementation | Technical execution | Decides retention/holds | Provider deletion |
| Key/secret lifecycle | Avoids ad-hoc credential storage | Bindings and secret integration | Key usage in restores | Leads key policy/access | KMS/secret service |
| DR drills | Tests functions | Coordinates end-to-end | Runs restore/failover | Reviews evidence | DR infrastructure |
| Cost | Explains data needs | FinOps, quotas, chargeback | Capacity planning | Retention compliance | Billing facts |

Organizations may combine roles or use provider-managed operations. Still, the service catalog needs **one clear support entry point** that escalates internally as needed.

### 18.2. Permission to Request Differs from Permission to Execute

Developers may be permitted to submit **restore requests** within their team, yet not automatically allowed to read all production backups, decrypt data, or overwrite production DBs. Separate:

- Who **proposes** recovery.
- Who **approves** data loss/recovery points.
- Who **executes** operations.
- Who **verifies** data/applications.
- Who **closes incidents and reviews** policies.

In low-risk dev/test scenarios, one person may handle multiple steps. For critical data, separation of duties can be a mandatory guardrail.

### 18.3. Tie RACI to Outcomes

Avoid tables listing "Platform = Responsible" for everything. Example:

- **Platform** is accountable that the workflow starts, is controlled, and is observable.
- **DBA/SRE** is accountable for executing the restore by approved methods.
- **Data/Application owner** is accountable for approving the recovery point and business data correctness.
- **Security/Data Governance** is accountable for retention rules and access controls.
- **Provider** executes backend operations within product/contract bounds.

If any link is missing, an operation may finish technically while still unable to declare **recovered** to users.

## 19. Self-Service vs. Assisted Recovery

An IDP need not turn every restore capability into a one-click automated button. True self-service also means **knowing how to request, tracking progress, and never guessing whom to contact**.

### 19.1. Three Action Tiers

| Level | Example | Conditions |
| --- | --- | --- |
| **Standard self-service** | Restore dev DB to new instance in permitted data class | Matching permissions, quota, backup, and scope |
| **Self-service with approval** | Restore production to isolated target after data-owner sign-off | Preflights, permissions, and auditing present |
| **Assisted recovery** | Production PITR across multiple datastores, complex cutovers, cross-region DR | Supported by incident commander/data owner/DBA/SRE |

### 19.2. Different Restore Modes

- **Restore to new instance:** low risk of overwriting live resources, yet requires fresh data/identity/network setup and cleanup.
- **In-place restore:** can overwrite current data; requires strict approvals and rollback/recovery plans.
- **Object version recovery:** restores authorized versions by key/version/time.
- **Table/record-level recovery:** requires data extraction and reconciliation, not always direct provider APIs.
- **Cross-region recovery:** requires matching keys, networking, residency, capacity, and support.
- **Dry-run/verification restore:** proves capability and integrity without shifting production traffic.

### 19.3. Policy-as-Code Applied to Restores

Decisions can evaluate:

- Caller identity and owner/team permissions.
- Resource/data classification and environment.
- Backup location, retention/hold, encryption key availability.
- Whether the target environment meets data security standards.
- Whether restore mode risks overwriting other data/consumers.
- Quotas/budget and capacity for parallel runs.
- Required approvals and valid signatories.
- Presence of incident/change ID, auditing, and recovery-environment expiry.
- Whether the operation is supported in this tier.

Enforce guardrails at the API/provider level, not solely by hiding portal buttons.

## 20. Asynchronous APIs for Restore Requests

Restores can run long, fail midway, or wait for manual approvals. Use durable operation states and idempotency.

### 20.1. Hypothetical Request

~~~http
POST /v1/data-recovery-requests
Idempotency-Key: restore-orders-dev-20261201-01
Content-Type: application/json
Authorization: Bearer <trusted-requester-token>

{
  "resourceId": "db-orders-dev-01",
  "recoveryMode": "RESTORE_TO_NEW_INSTANCE",
  "recoveryPoint": {
    "type": "SNAPSHOT",
    "snapshotReference": "snap-orders-dev-042"
  },
  "target": {
    "environment": "dev",
    "ownerTeam": "team-orders",
    "networkProfile": "private-dev"
  },
  "purpose": "Verify application recovery",
  "approvalReference": null
}
~~~

This is an illustrative interface. Real implementations must verify ownership from trusted sources rather than trusting client inputs completely.

~~~http
HTTP/1.1 202 Accepted
Location: /v1/data-recovery-operations/rec-204
Content-Type: application/json

{
  "operationId": "rec-204",
  "state": "VALIDATING",
  "resourceId": "db-orders-dev-01",
  "statusUrl": "/v1/data-recovery-operations/rec-204"
}
~~~

**202 Accepted does not mean backups are valid, restore succeeded, or the app recovered.** It only means the request entered the workflow.

### 20.2. Status Must Distinguish Individual Steps

~~~json
{
  "operationId": "rec-204",
  "state": "VERIFYING",
  "resourceId": "db-orders-dev-01",
  "targetResourceId": "db-orders-recovery-01",
  "recoveryPoint": {
    "reference": "snap-orders-dev-042",
    "observedValid": true
  },
  "steps": [
    {"name": "authorize-and-policy", "state": "SUCCEEDED"},
    {"name": "backup-integrity", "state": "SUCCEEDED"},
    {"name": "provision-recovery-target", "state": "SUCCEEDED"},
    {"name": "restore-provider-data", "state": "SUCCEEDED"},
    {"name": "apply-identity-and-network", "state": "SUCCEEDED"},
    {"name": "application-data-validation", "state": "RUNNING"}
  ],
  "requestedByTeam": "team-orders",
  "supportRoute": "platform-data-help",
  "recoveryTargetExpiration": "2026-12-04T00:00:00Z"
}
~~~

Responses must exclude secrets/passwords. Reading status and resource refs must also follow owner/data scopes.

### 20.3. Meaningful States

| State | Meaning |
| --- | --- |
| REQUESTED | Request durably recorded |
| VALIDATING | Checking scope, owner, policy, backups, and keys |
| WAITING_APPROVAL | Awaiting authorized approval |
| PROVISIONING_TARGET | Creating or verifying recovery environment |
| RESTORING | Provider/engine reconstructing data |
| BINDING | Configuring IAM/networking/secrets |
| VERIFYING | Verifying integrity, schema, app, and data |
| READY_FOR_CUTOVER | Trial restore passed, awaiting switch decision |
| CUTTING_OVER | Shifting endpoints/traffic per plan |
| RECOVERED | Target verified per contract |
| FAILED | Error with step, resource state, and remediation |
| BLOCKED | Data policy, retention, approval, or key unmet |
| CANCELLED | Request canceled under safe semantics |

A test-only restore can end at **VERIFIED_TEST_RESTORE** rather than cutting over production; never use one ambiguous RECOVERED state for both.

### 20.4. Idempotency, Retries, and Concurrency

- Retrying requests must not create multiple uncontrolled recovery instances.
- Bind idempotency keys to actor/resource/recovery point/target scope and expiration.
- On provider timeouts, reconcile actual target state before retrying.
- Never run two restores overwriting the same database simultaneously.
- Check resource versions and policy changes while awaiting approval.
- If the recovery point ages out of retention before execution, report BLOCKED/FAILED clearly.
- Never delete production resources just because restoring to a new instance failed.
- Clean up recovery targets per data policy/retention, never auto-wiping blindly on any step failure.

### 20.5. Actionable Errors

~~~json
{
  "operationId": "rec-204",
  "state": "BLOCKED",
  "error": {
    "code": "RECOVERY_POINT_NOT_AVAILABLE",
    "category": "RETENTION",
    "retryable": false,
    "message": "Requested recovery point falls outside the supported window",
    "remediation": "Select an available recovery point or contact the data owner and support",
    "supportRoute": "platform-data-help"
  }
}
~~~

Never offer ways to bypass retention/holds or access copies beyond the requester's permissions. A helpful error explains boundaries and valid support paths.

## 21. End-to-End Restore Journey: From Incident Detection to Business Acceptance

Recovery procedures need **decision milestones**, not merely lists of technical commands.

### 21.1. Phases

~~~mermaid
flowchart TD
    A["Incident / restore request"] --> B["Triage scope and preserve evidence"]
    B --> C["Identify data owner, RPO/RTO, and recovery point"]
    C --> D["Authz, approval, backup/key verification"]
    D --> E{"Backup suitable and readable?"}
    E -->|No| X["BLOCKED + incident escalation + alternatives"]
    E -->|Yes| F["Create isolated recovery target"]
    F --> G["Restore data / logs / object versions"]
    G --> H["Integrity, schema, IAM, network checks"]
    H --> I{"Data/application tests pass?"}
    I -->|No| J["Keep isolated, investigate, try another point if allowed"]
    J --> C
    I -->|Yes| K["Business owner sign-off"]
    K --> L["Canary / approved cutover"]
    L --> M["Monitor, reconcile downstream, audit"]
    M --> N["Retire old/temporary copies per policy"]
~~~

### 21.2. Inputs and Exit Criteria per Step

| Step | Inputs | Completion / Decision Criteria |
| --- | --- | --- |
| Triage | Symptoms, incident ID, time, owner | Impact scope and severity level |
| Select point | Recovery objective, logs, available points | Data owner accepts data loss/gap impact |
| Validate backup | Manifest, integrity, keys, location | Backup usable without violating policy |
| Provision target | Region/network, size, IAM, quota | Safe recovery environment ready |
| Restore | Engine/provider operation | Data reverted to point without unhandled errors |
| Verify | Checksums, schema, sample queries, app tests | Integrity and app behavior pass |
| Cutover | Traffic/endpoint/binding plan, approval | App uses right target |
| Reconcile | Downstream events, missing transactions | Business owner confirms consistency |
| Closure | Monitoring, costs, temporary resources | Audit, report, cleanup per retention |

### 21.3. Preserving Evidence and Avoiding Compounding Mistakes

When data is corrupted or accidentally deleted:

- Limit ongoing writes that complicate pinpointing recovery timestamps where needed.
- Capture logs/incident timelines per permissions and retention.
- Never operate directly on production without a plan.
- Never overwrite the last valid backup.
- If pausing consumers, ensure message retention/backpressure.
- Identify irreversible side effects.
- Never declare "zero data loss" prior to reconciliation.

### 21.4. Right Restore Points Depend on Cross-Service Consistency

An ordering system may use:

- PostgreSQL for order state.
- Queue for email dispatch.
- Object storage for PDF invoices.
- Cache for catalog.
- An external payment API.

Restoring PostgreSQL alone to 10:00 while emails already sent up to 10:30 can duplicate emails upon replay. **Business-level reconciliation**, idempotency, and trusted sources are required rather than assuming cross-provider transactions.

## 22. Cutover, Rollback, and Reversibility Limits

Successfully restored data still must not replace live applications without authorization and a cutover plan.

### 22.1. Cutover Options

| Approach | Suitable When | Warnings |
| --- | --- | --- |
| Switch endpoint/binding | App uses switchable configuration refs | Connection pools/certs/identities may need refresh |
| Blue/green resources | Parallel environments with clear validation | Dual-run cost, data sync, and routing |
| Canary traffic | Small scoped traffic slice testable | Stateful writes need consistency plans |
| Read-only recovery | Need to query/extract data without overwriting | Sensitive data, permissions, and exports |
| In-place overwrite | Permitted with strict recovery plans | High risk of losing current data |
| Forward repair | Patch only bad records or replay missing events | Must know invariants and idempotency |

### 22.2. "Rollback" Is Not Always Just Switching DNS

Once apps start writing to the restored database, reverting to the old database loses newly accepted transactions. Once queues ack events on a new target, reverting brokers can duplicate processing.

Before cutover, document:

- Latest timestamp where rollback stays safe.
- Reverse sync mechanisms if any.
- Data potentially unrecoverable via rollback.
- Who approves switching to forward-fix.
- Write-freeze timing and draining in-flight requests.
- Connection draining, identity, and TLS changes.
- Decision rules if metrics/health diverge from expectations.

### 22.3. Verification Checklist

- Source/target data checksums or matching reconciliation pass.
- Schemas, extensions, users/roles, and migrations match.
- App identity connects over private network and TLS.
- Permitted actions succeed; forbidden actions stay blocked.
- Queues/outbox/consumer offsets handled per plan.
- Object references and files exist accurately.
- Customer-facing flows/passive checks pass.
- Telemetry, backup policy, and alerts active on target.
- Costs, residual resources, and owners updated.
- Incident/change logs have accountable owners.

## 23. Recovery Drills: Backups Are Trustworthy Only When Tested

A **restore drill** proves recoverability under defined conditions, measures real durations, and uncovers bottlenecks before incidents hit.

### 23.1. Drills Must Represent Real Risk

| Drill Level | Approach | Limitations |
| --- | --- | --- |
| Backup inventory check | Verify backup existence, age, and metadata | Does not prove data is readable |
| Integrity/manifest check | Engine checksum/verification | Does not prove app can run |
| Restore to sandbox | Spin up new instance from copy | Does not prove production cutover |
| Application recovery rehearsal | Binding + smoke tests + data reconciliation | May miss regional/real failure-domain conditions |
| Cross-region/DR exercise | Test workflow when a boundary goes down | High cost/risk, requires planning and approval |
| Multi-system game day | DB, queue, object, identity, and operators | Demands strict safety controls and scope |

### 23.2. Minimum Drill Plan

~~~yaml
# Hypothetical model for practice.
apiVersion: platform.example.org/v1
kind: RecoveryExercise
metadata:
  id: drill-orders-db-quarterly
spec:
  offeringId: postgresql-production-standard
  resourceReference: db-orders-prod-01
  scenario: accidental-table-deletion-in-sandbox
  scope: restore-to-isolated-environment
  recoveryPoint: approved-snapshot-or-pitr-point
  targets:
    targetEnvironment: recovery-isolated
    dataAccess: restricted
  checks:
    - backup-availability
    - key-access
    - engine-data-integrity
    - app-identity-tls-connectivity
    - schema-compatibility
    - business-invariant-sample
    - cleanup-policy
  measures:
    - actualRecoveryPointGap
    - elapsedTimeToVerifiedRecovery
    - operatorInterventions
    - failedOrManualSteps
  approvals:
    required: [resource-owner, data-owner]
  evidence:
    destination: approved-audit-system
  cleanup:
    retainPerDataPolicy: true
~~~

"Quarterly" in the ID is illustrative; drill frequency must reflect risk/tier and support capacity. Some dev packages may drill less often, yet if restores are promised, matching evidence is needed.

### 23.3. Executing Drills

1. Choose a risk case within non-production-disruptive scope.
2. Approve resources and permitted data classes.
3. Pick a valid recovery point and record timestamps.
4. Restore into an isolated environment.
5. Verify keys, identities, schemas, row counts, and checksums where relevant.
6. Run app smoke tests and invariant checks.
7. Measure real elapsed time per step, including manual approvals.
8. Record what was not exercised (e.g., regional outage).
9. Log defects, remediation owners, and deadlines per workflow.
10. Clean up recovery resources per policy and track costs.
11. Update runbooks, offerings, and RPO/RTO claims if evidence falls short.

### 23.4. Metrics Should Go Beyond "Drill Passed"

| Metric | Explanation |
| --- | --- |
| Drill coverage | Share of offerings/resources/tiers tested |
| Last successful drill age | How long since recovery was proven |
| Actual RTO distribution | Time until truly usable, not just provider restore |
| Actual recovery point gap | How recent data can actually be recovered |
| Manual step count | Dependency on human specialists |
| Validation failure rate | Integrity, schema, IAM, and app check failures |
| Cleanup completion | Recovery instances/keys/bindings handled |
| Evidence completeness | Owners, timestamps, and outcomes recorded for audit |

### 23.5. Never Use Real Production Data in Under-Secured Sandboxes

If testing with real data is required:

- Environment must satisfy data classification.
- View/export permissions remain scoped.
- Masking/tokenization applied where suitable.
- Never retain copies past retention.
- Drill logs and screenshots never leak data/secrets.
- Recovery keys never stored in broadly accessible docs.

**Data-protection drills must not become a new data-leak vector.**

## 24. Monitoring, SLIs, and Alerts for Backup/Restore

### 24.1. Backup Observability Goes Beyond Job Status

| Metric | Question |
| --- | --- |
| Last successful backup age | How fresh is the newest valid copy? |
| Backup job success/failure | Which jobs failed and for how long? |
| Backup duration | Does the backup window impact workloads? |
| Bytes/objects protected | Does protected scope cover target data? |
| PITR/log shipping lag | Are there gaps in the recovery window? |
| Backup copy/replication lag | Are out-of-boundary copies up to date? |
| Encryption/key health | Can keys be read and used? |
| Retention policy compliance | Are backups retained/deleted on schedule? |
| Backup immutability status | Are locks/holds and permissions right? |
| Verified restore availability | How many resources have recent passing drills? |
| Restore operation failures | Which step failed and who owns remediation? |
| Recovery target orphan count | Which temporary recovery copies lingered post-job? |

### 24.2. Backup-Age Alerts Differ from Provider-Job Alerts

Last night's snapshot job may report FAILED while the prior valid backup still satisfies dev/test RPO—warranting a warning alert. Conversely, if log shipping stalls for 20 minutes on a tight-RPO tier, policy escalation is needed even if the newest nightly snapshot reported success.

Thresholds must reflect **the tier's recovery objectives**, rather than one blanket "24h backup age" rule across all offerings.

### 24.3. Illustrative SLI/SLO Example

> For PostgreSQL Dev Recoverable, track the percentage of eligible instances with at least one valid backup within the published window, backup age within policy, and restoration checks performed on the approved schedule. All exclusions, valid-backup verification rules, and measurement windows must be recorded in the metric contract.

This example intentionally omits an SLO percentage because **targets** must be set based on real capability and risk. When committing to a percentage, specify measurement source, review window, owner, and breach consequences.

### 24.4. Do Not Collapse Everything into One Green Status

A database can be simultaneously:

- **HEALTHY** for app queries.
- **BACKUP_DEGRADED** due to log shipping lag.
- **RESTORE_NOT_VERIFIED** due to overdue drills.
- **RETENTION_NONCOMPLIANT** because copies were not deleted on time.
- **KEY_ACCESS_AT_RISK** because key permissions are changing.
- **COST_AT_RISK** because old snapshots are accumulating.

One aggregate `"Database OK"` metric hides these conditions. The IDP should surface clear conditions/status fields rather than folding everything into uptime.

### 24.5. Correlation IDs and Log Protection

A restore operation should link:

- Request/incident/change ID.
- Resource ID, offering/policy version.
- Snapshot/log references per permissions.
- Actor/approver, target ID, timestamps.
- Provider job ID and error codes.
- IAM, key, network, integrity, and app validation states.
- Cost/cleanup references.

Never log credentials, tokens, encryption keys, or raw sensitive records. Expose only info authorized for the actor.

## 25. Managing Backups During Resizes, Upgrades, and Decommissioning

### 25.1. Before Data-Risky Changes

An engine upgrade or schema migration may require:

1. Identifying data owner and change scope.
2. Checking active backup/PITR windows.
3. Creating a pre-change recovery point if needed.
4. Verifying restore compatibility across old/new engines and schemas.
5. Estimating recovery duration against objectives.
6. Preparing a plan for one-way upgrades that cannot roll back.
7. Communicating downtime/failover and support contacts.
8. Recording operation ID, approvals, and audit trails.

Never treat pre-upgrade snapshots as "1-click rollback" if data file formats/schemas change irreversibly.

### 25.2. During Size or Storage Changes

Resizing a database can alter topology, IOPS, backup duration, cost, or restore speed. For caches, data may be rebuilt from sources rather than backups. For queues, retention/disk and DLQs may shift. For object storage, changing classes alters retrieval delays and fees.

If a change breaks a tier's recovery objective, the IDP should **block or require assisted review**, rather than keeping the supported label intact.

### 25.3. When Deleting a Service Instance

Separate three milestones:

- **Resource deletion requested:** owner requests retirement.
- **Resource removed at provider:** instance no longer exists per provider.
- **Data protection lifecycle resolved:** backups/copies/keys/retention/holds, access, and residual costs handled cleanly.

Example:

~~~text
Production DB deleted by approved change
  -> database instance removed
  -> final snapshot retained per policy
  -> backup permissions kept with scoped operator
  -> app bindings revoked
  -> cost center still accountable for retained backup
  -> backup expires or hold released by authorized process
  -> final deletion verification + audit
~~~

Never report "all data permanently deleted" solely because the database instance disappeared.

### 25.4. Tombstones for Retired Resources

Retain necessary metadata per policy:

- Resource ID, owner, offering/policy versions.
- Deletion date and approver.
- Remaining backup references and expirations/holds.
- Encryption key dependencies if any.
- Ongoing charges and cost center.
- Support contact for recovery needs.
- Final deletion verification outcome when complete.

**Tombstones must not contain secret values or full deleted data.** Audit metadata retention must also have limits and scoped access.

### 25.5. Cleanup Must Handle Backup Residuals

A dev database deleted while snapshots linger unintentionally for six months drives cost and data risk. Maintain inventory and alerts for:

- Backups lacking a clear parent resource/owner.
- Final snapshot retention exceeding policy.
- Recovery environments past TTL.
- Unneeded object versions.
- KMS keys at risk of deletion prior to backup expiry.
- Unclassified cross-region copies.
- Reserved quotas occupied by unneeded copies.

Never auto-delete copies under legal hold/retention even when they incur charges.

## 26. DR and Cross-Boundary Recovery

### 26.1. Distinguishing High Availability from Disaster Recovery

HA handles localized infrastructure failures via failover/replication, potentially without backup restores. DR addresses broader events—such as regional outages, widespread corruption, or compromised control planes—requiring recovery of data, infrastructure, identities, and applications.

No single DR architecture fits every package. Pick based on workload, data classification, RPO/RTO, cost, and risk appetite.

### 26.2. Conceptual DR Patterns

| Pattern | Characteristics | What Must Be Verified |
| --- | --- | --- |
| Backup-and-restore | Rebuild resources from backups on disaster | Restore time, keys, networking, capacity, logs |
| Pilot light | Core components/metadata/replicas kept minimal | What must spin up, consistency |
| Warm standby | Standby environment running with scaled-down capacity | Failover, data lag, scaling |
| Active/active | Multiple locations serving live by design | Consistency/conflicts, routing, cost, complexity |

These names do not guarantee specific RPO/RTO values. A "warm standby" lacking working auth/networking or data validation cannot serve apps after cutover.

### 26.3. Check Shared Dependencies Across Boundaries

For cross-region DR targets, do not check only whether data copied:

- Can DNS/traffic routing switch?
- Do IAM/STS and workload identities work in the target region?
- Are encryption keys available and authorized?
- Are secrets, certificates, and service bindings provisioned?
- How are queue/stream offsets and side effects handled?
- Are object references and data residency compliant?
- Are capacity/quotas sufficient in the target region?
- Are catalog/ownership/on-call updated?
- Are actual RPO/RTO and business validation reported?

### 26.4. A DR Test Can Affect Production

Switching traffic or testing failover can disrupt service. Plan tests with explicit scope and approvals, assumptions, rollback/forward-recovery scripts, notices, and accepted risk bounds. Start with sandboxes and verification drills while acknowledging their limits.

## 27. TCO of Data Protection and Recovery

Backups are not free. Costs span long-term storage and real recovery capability.

### 27.1. Cost Components

| Category | Examples |
| --- | --- |
| Backup storage | GB-month snapshots, database logs, object versions |
| Data movement | Cross-region/account backup copies, egress/retrieval |
| Compute | Export/import jobs, restore instances, warm standbys |
| Encryption/keys | KMS usage and key-management operations |
| Monitoring/audit | Job logs, compliance evidence, alerts |
| Labor | Restore drills, incidents/on-call, runbooks, security reviews |
| Retention/holds | Copies blocked from early deletion |
| Migration | Parallel resources, consistency checks, and cutover |
| Residual data | Post-deletion backups, archive copies |
| Opportunity cost | Resource/engine downtime or approval waits |

### 27.2. Illustrative Backup Retention Calculation

Suppose a team keeps **10 full backups**, averaging **20 GiB** each. Storage is hypothetically **0.05 currency units/GiB-month**, held for a full billing period without incremental compression/dedup, metadata overhead, or request fees.

Hypothetical billed storage:

\[
10\times20=200\ \text{GiB}
\]

Period storage cost:

\[
200\times0.05=10\ \text{currency units}
\]

Cutting retained backups from 10 to 5 cuts model storage cost from 10 to 5 units; **however, never shorten retention solely to save money** if doing so violates recovery objectives or data obligations.

### 27.3. Retention and Costs Are Not Always Linear

- Incremental backups can deduplicate data.
- Database WAL/log growth tracks write rates.
- Snapshot copies may carry different rates than primary snapshots.
- Immutable/locked copies cannot be deleted early to cut costs.
- Restore compute incurs charges even when storage is small.
- Object archive tiers carry retrieval/early-deletion fees.
- Egress, cross-region traffic, and key operations can add up.

Validate true savings against verified bills, usage, and policies.

### 27.4. Evaluating Trade-Offs Against Targets

A tier needing very low RTO may need always-on warm standby, costing more than backup-and-restore. If the business accepts longer downtime, backup-and-restore makes sense—only after the application owner confirms downtime/data-loss tolerance and drills confirm feasibility.

**The goal is not minimizing all backup spend; the goal is protecting data and recovering within accepted risk/financial bounds.**

## 28. Comprehensive Scenario: Recovering an Ordering Service Across Multiple Datastores

**Hypothetical context:** An Binh Company runs an IDP serving 18 application teams. Team **team-orders** operates production order-api, email-worker, and invoice-service. Dependencies:

- PostgreSQL storing orders and transaction state.
- Work queue dispatching confirmation emails.
- Object storage storing invoice PDFs.
- Cache speeding up catalog reads.
- An external payment service recording payments.

Production PostgreSQL offering provides backup/PITR within supported scope, private IAM, dashboards, and a data owner. Queue has its own retention/DLQ. Bucket has policy-driven versioning/retention. Cache supports rebuilding without promising key persistence.

### 28.1. Incident

At **11:10**, a faulty deployment runs a migration dropping a required column and corrupting some order records. The team detects it at **11:18**.

Initial steps:

1. Triage, assess impact, and declare an incident.
2. Throttle write traffic or disable the faulty action per runbook.
3. Block further migrations; preserve existing logs/manifests.
4. Check provider resource health and valid backup/PITR points.
5. Consult data owner on options: local data repair, single-table restore, or instance recovery.
6. Identify valid orders created after 11:10 and how to preserve them.
7. Coordinate queue, object storage, and payment service to avoid duplicate side effects.
8. Never delete the production database just because restoring to another target fails.

### 28.2. Technical Options

| Option | Benefit | Risk/Conditions |
| --- | --- | --- |
| In-place data/schema patch | Keeps newer transactions, minimizes cutover | Requires knowing exact damage scope and testing |
| PITR to isolated instance | Gives pre-error snapshot for comparison | Requires extracting data without overwriting good txns |
| Full production restore before 11:10 | Simplifies some technical cases | Risk losing valid transactions after that time |
| Table restore from logical export | Narrower scope if tooling supports | Schema, foreign-key, consistency dependencies |
| Replay events/outbox | Reconstructs certain mutations | Duplicates, ordering, external side effects |

No single option fits all incidents; decide by data consistency, business impact, recovery capability, and approvals.

### 28.3. A Decision Runbook

~~~mermaid
flowchart TD
    A["Incident: corrupted orders data"] --> B["Identify logic error and stop spread"]
    B --> C["Assess recovery points, logs, and post-error data"]
    C --> D{"Can repair locally and verify?"}
    D -->|Yes| E["Scoped data repair + tests + audit"]
    D -->|No| F["Restore into isolated environment"]
    F --> G["Compare pre/post-error state"]
    G --> H["Design selective merge or cutover"]
    E --> I["Reconcile queue, object, payment"]
    H --> I
    I --> J{"Business owner confirms accuracy?"}
    J -->|No| K["Continue investigation / alternate recovery path"]
    J -->|Yes| L["Declare recovered + monitor + cleanup"]
~~~

### 28.4. Party Responsibilities

| Party | Primary Role During Incident |
| --- | --- |
| Application owner | Business validation, chooses data to preserve, smoke tests |
| Data owner | Approves recovery point/data-loss impact, copy retention/deletion |
| Platform team | IDP workflows, IAM, networking, status, audits, coordination |
| DBA/SRE | Engine analysis, PITR/restores, integrity, cutover support |
| Security/Governance | Monitors sensitive data access, retention, and evidence |
| Provider | Backup/restore APIs/resources within product bounds |

### 28.5. Evidence to Preserve

- Incident detection and containment timestamps.
- Last valid recovery point and actual data gap.
- Backup policy and evaluated recovery points.
- Engine/schema versions, restored roles/keys/networking.
- Who chose the recovery plan and accepted trade-offs.
- Job logs and integrity/app/business test outcomes.
- Cutover timestamp and business-service verification timestamp.
- Queue replay/idempotency and object version decisions.
- Recovery-target cleanup/retention and residual costs.
- Policy/drill/runbook updates post-incident.

**Case takeaway:** A successful PostgreSQL restore solves only part of the problem. IDP value lies in a recovery path that is **properly authorized, data-consistent, business-validated, and leaves no exposed sensitive resources behind**.

## 29. Measuring Policy Quality by Journey and Package

Reporting only `"100% backup jobs enabled"` tells the organization nothing about whether developers can actually recover applications.

### 29.1. Demand Classification

- **Demand:** independent protection or recovery need by service/job.
- **Eligible:** within supported offerings, policies, permissions, and recovery modes.
- **Adopted:** team uses the IDP self-service/standard request path.
- **Accepted:** request accepted yet incomplete.
- **Verified restored:** data and application pass matching acceptance criteria.
- **Self-served:** completed without operators stepping in for allowed journeys.
- **Assisted:** completed with specialist teams—potentially the right design for production.
- **Denied/blocked:** rightly blocked by retention/holds/scope/permissions/unavailable backup.
- **Failed:** workflow/provider error or failed validation.
- **Unprotected:** in-scope resource lacking a valid backup per policy.

### 29.2. Example Funnel for Dev/Test Self-Service Restore

Suppose in one period there are 100 independent restore/recovery-verification needs, deduplicated of retries:

- 70 fall within self-service package scope.
- 56 of 70 choose the IDP path.
- 45 of 56 reach verified completion without operator intervention.
- 11 fail/hit quotas or require intervention.
- 30 lie outside self-service scope, including production cases needing assisted handling.

| Metric | Formula | Value |
| --- | --- | ---: |
| Coverage | 70 / 100 | **70%** |
| In-scope adoption | 56 / 70 | **80%** |
| Verified completion on IDP starts | 45 / 56 | **80.4%** |
| In-scope self-service completion | 45 / 70 | **64.3%** |
| Overall self-served demand | 45 / 100 | **45%** |

Do not treat the 30 assisted production requests as a "product failure" when that is the intended responsible operating mode. Track a separate **assisted outcome** metric: did recovery finish, how long did it take, and what risks occurred?

### 29.3. Balanced Scorecard

| Goal | Metric | Segment By |
| --- | --- | --- |
| Valid copies exist | Backup compliance/age, policy coverage | Offering, tier, region, data class |
| Recoverable | Restore-drill success, last success age | Resource, restore mode, engine version |
| Targets met | Actual RPO gap and measured RTO | Scenario, tier, recovery scope |
| Developer self-service | Verified completion, p75 request-to-result | Dev/test vs. prod, approval path |
| Safety | Access/policy violations, denied unsafe restores | Actor, environment, data class |
| Lifecycle | Stale backups, recovery targets past TTL | Owner, retention/hold reason |
| Cost | Cost per protected GB, cost per drill, residual storage | Provider, tier, resource type |
| Readiness | On-call response, manual steps, runbook freshness | Operator team, scenario |
| Risk detection | Backup copy lag, key rotation risk, restore failures | Failure domain |
| Experience | Developer confidence and time to understand policy | New teams, common journeys |

### 29.4. Never Optimize the Wrong Metric

- Raising backup success by skipping backup verification is wrong.
- Cutting costs by shrinking retention below obligations or RPO/RTO is wrong.
- Boosting restore completion by skipping authorization or cutover checks is wrong.
- Lowering incident counts by skipping DR exercises merely hides risk.
- Counting provider restore success in place of app validation builds false confidence.
- Measuring average RTO hides long-tail incidents.
- Denying a restore request that violates data policy can be right protection, not a technical failure.

## 30. Anti-Patterns That Undermine Backup and Recovery Policies

| Anti-Pattern | Why It Is Dangerous | Solution |
| --- | --- | --- |
| Enabling backup and calling it done | Unknown whether restore works | Integrity checks, restore drills |
| Using replicas instead of backups | Logic corruption/deletes replicate | Appropriate backup/PITR/versioning |
| One RPO/RTO for all incidents | Failure modes and scopes vary | Scenario- and tier-specific objectives |
| Promising restore to any timestamp | Logs may be missing or outside PITR window | Publish valid recovery range |
| Checking only snapshot timestamps | Does not prove real transaction/data age | Verify recovery points and actual data gaps |
| Treating storage snapshots as always app-consistent | May miss checkpoints/logs | Engine-aware backups/verification |
| Keeping all data forever | Cost/privacy/governance risks | Data-specific retention and expiry |
| Instance TTL wiping all backups | Data loss violating retention | Separate resource and backup lifecycles |
| Enabling versioning and calling backups immutable | Old versions can still be modified/deleted via permissions | Enforced locks/immutability where needed |
| Storing backups and keys under one broad admin role | Attacker wipes/locks both | Separation of duties, protected boundaries |
| Auto-copying production backups to dev | Sensitive data leaks | Isolated recovery and restricted access |
| Restoring a shared instance over all tenants | Rolls back unrelated tenants | Isolated restores, selective extraction |
| Letting DBAs run alone without data owners | Nobody approves the right recovery point | Business/data sign-off |
| Calling restore done when provider returns OK | App still breaks on schema/bindings | End-to-end verification |
| Ignoring queues after DB restore | Duplicate side effects or state skew | Reconciliation/idempotency |
| Promising rollback just via DNS switch | Newer writes can be lost | Cutover/forward-recovery plans |
| Skipping drills across engine upgrades | Old backups may be incompatible | Version-aware restore drills |
| Not measuring backup copy lag | DR copy too stale | Monitored lag and escalation |
| Not checking whether restore keys still exist | Copies unusable | Key lifecycle validation |
| Retrying RESTORE without idempotency | Spawns multiple targets and risk | Durable operations and reconciliation |
| Deleting failed recovery targets without checking holds | Loses key evidence/data | Retention/approval/cleanup policies |
| Deleting service instance and claiming zero cost | Backups/old versions still bill | Residual inventory and FinOps |
| One-click self-service for every restore | Lacks approvals for production data | Standard/approval/assisted paths |
| Sharing one admin role across apps and backups | Expands blast radius | Separate runtime/provisioner/restore identities |
| Logging credentials/backup payloads | Data leaks | Redaction, scoped access, and audits |
| Having docs without a support owner | Nobody responds during incidents | Escalation, runbooks, and ownership |
| Lifting recovery targets from vendor marketing | Ignores app/identity/network reality | Measure actual app recovery |
| Not publishing unsupported features | Users expect DR incorrectly | Scope, exclusions, support tiers |
| Auto-deleting copies under legal hold | Policy violations | Hard policy gates and reviews |

## 31. Practice Exercise: Building a Recovery Policy for an IDP

**Hypothetical context:** A company has 16 application teams. Its IDP offers PostgreSQL Dev Standard, PostgreSQL Production Standard, Cache Dev Ephemeral, Work Queue Standard, Event Stream, and Private Object Storage. It has SSO, workload identities, a secret manager, IaC, monitoring, a backup controller, and a catalog. The platform recently piloted **restore-to-new-instance** for dev/test.

One month of observation:

- 150 restore/recovery-verification needs after deduplicating retries.
- 105 needs fall within current IDP self-service scope.
- 84 of 105 use the IDP.
- 69 of 84 achieve restored targets, verified identities/bindings, and verified data without operator intervention.
- 15 remain incomplete: 4 missing valid backups, 3 encryption key/permission errors, 3 IAM/network bindings, 3 provider timeouts, 2 failed app validations.
- 12 dev databases expired TTL yet backups were not checked against retention.
- One production PostgreSQL needs PITR to 09:58 after a batch job corrupted data at 10:00; valid transactions also happened between 09:58 and 10:15.
- One shared database instance holds two teams' data, and one team wants to restore to yesterday.
- One bucket has versioning and old versions without a lifecycle owner.
- One queue holds a DLQ backlog that the app wants to replay after DB restore.

### 31.1. Tasks

1. Distinguish HA, replication, snapshots, backups, PITR, retention, restores, and DR using distinct examples.
2. Write a **backup policy** for PostgreSQL Dev Standard: scope, method, retention, access, restore modes, alerts, and exclusions.
3. Define RPO, RTO, and two examples where one goal passes while the other fails.
4. Explain why 09:58 cannot automatically be chosen to revert production without losing valid transactions.
5. Design a restore-to-new-instance flow with REQUESTED/VALIDATING/RESTORING/VERIFYING/READY_FOR_CUTOVER states.
6. Build a responsibility matrix across app owner, data owner, platform, DBA/SRE, security, and provider.
7. Propose handling when encryption keys are missing or backup integrity fails.
8. Design a strategy for shared DBs so restoring avoids overwriting another tenant's data.
9. Explain how to coordinate queue/DLQ replay with a database restore while avoiding duplicate side effects.
10. Distinguish backup retention from resource TTL across the 12 expired dev databases.
11. Propose a lifecycle policy for bucket versioning, legal holds, and old versions.
12. Calculate coverage, adoption, completion among IDP starts, in-scope self-service completion, and overall self-served demand.
13. Define five recovery metrics and five critical guardrails.
14. Outline a restore drill with approvers, data validation, and cleanup.
15. Draft a preliminary TCO covering backup storage, copies, restore compute, keys, audits, on-call, and retained backups.
16. State criteria for promoting an offering to production-supported rather than dev/test preview only.

### 31.2. Calculation Hints

\[
Coverage=\frac{105}{150}=70\%
\]

\[
Adoption_{\text{scope}}=\frac{84}{105}=80\%
\]

\[
Completion_{\text{IDP starts}}=\frac{69}{84}\approx82.1\%
\]

\[
SelfService_{\text{scope}}=\frac{69}{105}\approx65.7\%
\]

\[
SelfService_{\text{overall}}=\frac{69}{150}=46\%
\]

Never claim **82.1% of all needs were recovered**. That rate covers only started IDP journeys. Assisted production cases must be tracked separately; never encourage bypassing approvals just to inflate self-service rates.

### 31.3. Solution Hints

**Dev PostgreSQL policy:** Can define scheduled backups retained for an approved day count, private/encrypted access, and restore-to-new-instance. If PITR or production RPO/RTO are absent, state limits explicitly.

**Production recovery:** Restoring to 09:58 preserves pre-fault state yet drops valid transactions afterward. Restore isolated, reconcile records, and decide selective repair or reconciliation rather than overwriting live DBs blindly.

**Shared instances:** Never restore whole snapshots over other teams; restore separately, extract tenant data, and verify permissions.

**Queues:** Retention/DLQ alone do not guarantee exact replay of side effects; use idempotent consumers/outboxes and reconciliation.

**TTLs:** Instance expiration never authorizes deleting backups violating retention/legal holds. Backups need expiry, owners, key lifecycles, and residual-cost visibility.

**Pilot focus:** Fix backup availability/key/permission errors before opening production. Practicing drills and measuring true recovery matter more than inflating API success rates.

## 32. Checklist Before Publishing a Backup/Retention/Restore Policy

| Question | Required Evidence |
| --- | --- |
| Are data classification and data owner known? | Owner, classification, purpose |
| Are RPO/RTO scoped clearly by scenario? | Business impact and approved targets |
| Were provider mechanics evaluated? | Snapshots/logs/PITR, limits, availability |
| Are backups distinguished from replicas/HA? | Architecture and failure-mode reviews |
| Is the backup policy versioned? | ID, scope, schedule, retention, exclusions |
| Are earliest/latest valid recovery points known? | Backup inventory and log retention |
| Are backups checked for integrity? | Evidence and failure alerting |
| Are real restore drills run? | Last passing drill and audit |
| Is application/business validation present? | Schema, identity, data invariants, sign-off |
| Are restore modes documented clearly? | New instance, in-place, object versions, assisted |
| Is self-service risk-aligned? | Eligibility, policies, and status |
| Are approvals required for prod/sensitive data? | Decision rights and audits |
| Are idempotency and timeout reconciliation handled? | No duplicate targets or accidental deletes |
| Does restore status go beyond provider OK? | Separate READY/verification and cutover |
| Are backup copies/keys in proper boundaries? | Trust, encryption, key lifecycle |
| Is separation of duties enforced? | Runtime, backup, restore, delete privileges |
| Are locks/holds supported where needed? | Immutability scope, expiry, authority |
| Is TTL separated from retention? | Distinct resource and data lifecycles |
| Does retention define min/max/trigger? | Valid rules and enforcement |
| Are legal holds handled? | Delete protection, reviews, and audits |
| Do post-deletion backups have owners? | Final snapshots and retained costs |
| Are residual data inventoried? | Backups, object versions, recovery targets |
| Is restored data kept in secure boundaries? | Isolated targets, access, and TTLs |
| Are shared multi-tenant restores addressed? | Never roll back other tenants |
| Are queue/stream replay runbooks ready? | Retention, offsets, DLQ, idempotency |
| Does cache recovery fit reproducibility? | Rebuild/warm-up and source protection |
| Are object versioning/lifecycles checked? | Noncurrent versions, cost, legal holds |
| Does cross-region DR cover dependencies? | Keys, DNS, IAM, capacity, residency |
| Are backup age/lag/failures monitored? | Alerts, owners, escalation |
| Are actual RPO/RTO measured? | Incident/drill timestamps and outcomes |
| Is developer documentation available? | Catalog card, modes, limits, support |
| Are policy versions and retention edits audited? | Change history, approvals |
| Does the cost model span the full lifecycle? | Storage, copies, restores, keys, labor |
| Was decommissioning tested? | Instance deletes never break backup policies |
| Are DR exercises owned? | Schedules, evidence, remediation |
| Are incident channels clear? | Support entry point and communication plan |
| Is policy drift monitored? | Desired vs. actual retention/permissions |
| Are logs protected from backup/secret leaks? | Redaction and view permissions |
| Did the pilot pass guardrails? | Recovery tests, negative auth, cleanup |
| Do claims match evidence? | Realistic scope/exclusions and targets |

## 33. Key Takeaways

- **Backups are not proof of successful recovery.** True recoverability needs valid copies, keys, permissions, runbooks, restore drills, and business-validated app data.
- Distinguish **backups, snapshots, PITR, replicas, HA, durability, archives, retention, and DR**; each defends against a different risk class.
- **RPO** defines acceptable data loss; **RTO** defines target recovery time. Tie them to scenarios, tiers, and actual measurements—never lift them from provider SLAs.
- Every IDP offering needs a **data protection contract** covering backup method, schedule, retention, regions/keys, restore modes, support, limits, and costs.
- **Data owners decide on data and recovery points**, while platform/DBA/SRE execute technical steps per authorization. Providers never own business correctness.
- Databases may need PITR/logical recovery; caches can rebuild instead of backing up; queues/streams require understanding retention/replay/duplicates; object storage needs versioning, lifecycles, permissions, and key policies.
- **Instance TTL, backup retention, archive retention, and legal holds are independent axes.** Never delete copies or retain data against policy merely because a resource retired.
- Backups carry sensitive data and demand equal protection: **least privilege, encryption, separation of duties, isolated restores, and audits**.
- **Shared resources** can share backups while single-tenant recovery remains difficult. Never overwrite peer tenants when one team requests a restore.
- Restores are asynchronous workflows that can fail per step. Use **operation IDs, idempotency, reconciliation, approvals, clear states, and app validation**.
- **Cutovers are not reversible by default**; account for new writes, queues, object references, side effects, and safe transition boundaries.
- Track backup age, log lag, restore success, last drill, actual RPO/RTO, residual data/costs, and policy violations; never stop at counting `SUCCESS` jobs.
- An IDP adds value when developers know **which data is protected, to what extent, who is accountable, what to do in an incident, and how recovery is proven**.

**Self-check question:** A production PostgreSQL instance has daily snapshots, a same-region streaming replica, and object versioning for invoices; the team claims a 5-minute RPO and 30-minute RTO without ever running a restore/cutover drill. Which evidence, responsibility divisions, retention checks, and tests would you demand before accepting those targets?
