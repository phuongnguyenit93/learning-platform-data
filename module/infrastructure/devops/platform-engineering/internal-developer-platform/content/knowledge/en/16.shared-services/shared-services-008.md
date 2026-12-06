# Managing Migrations and Approved Data Transfers

> **Chapter:** Shared Services  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product helping developers create services, provision resources, and deploy via golden paths; integrating service catalog, software templates, self-service APIs, guardrails, platform operations, and measuring developer experience.  
> **Focus:** Managing data movement across databases, caches, queues/event streams, and object storage; schema/format transformations, data synchronization, approvals, verification, cutover, rollback, and auditable operational ownership handovers.  
> **Convention:** System names, APIs, figures, timelines, and policies in this lesson are hypothetical examples for learning; they are not legal policies, internal regulations, or commitments of any specific provider.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **data migration**, **data transfer**, replication, synchronization, restore, archival, and application cutover.
2. Identify data sources, destinations, owners, data classifications, processing purposes, and approval authorities before starting.
3. Build a migration plan specifying scope, mappings, dependencies, consistency models, downtime, RPO/RTO, costs, and completion criteria.
4. Select suitable approaches: offline/bulk migration, snapshot/restore, incremental copy, CDC, replication, dual-write, or export/import.
5. Design data-transfer workflows for databases, caches, queues/event streams, and object storage respecting each type's semantics.
6. Protect data in transit, in temporary staging, and during processing via IAM, encryption, network controls, secrets, and auditing.
7. Establish approval gates, separation of duties, change records, data-owner sign-offs, and time-bound exceptions.
8. Verify completeness, accuracy, consistency, ordering, referential integrity, and access permissions post-migration.
9. Execute controlled cutovers, rollbacks, or forward recovery; recognize when rollback is no longer safe.
10. Manage dual-runs, delta sync, replication lag, duplicate events, idempotency, and incoming mutations during transition.
11. Hand over ownership, runbooks, alerts, backups/retention, cost allocation, and support responsibilities to receiving teams.
12. Measure migration success, data quality, downtime, operator toil, residual resources, and developer experience.
13. Build self-service/assisted workflows in the IDP without letting users bypass policies or transfer data without authority.
14. Create case studies and checklists ready for real migrations.

## 1. Migration and Data Transfer Are Risk-Bearing Journeys

An application team may need to move PostgreSQL from a shared instance to a dedicated instance, move a queue onto a new broker, move buckets to another account, or evolve event schemas. Often grouped under "migration," these efforts encompass distinct tasks:

- Copying initial datasets.
- Syncing changes generated while copying.
- Transforming schemas, encodings, keys, or object formats.
- Provisioning identities and workload permissions at the destination.
- Switching endpoints, bindings, routing, or consumer configs.
- Shifting traffic/producers/consumers to the new system.
- Verifying data and business behavior.
- Revoking old permissions and decommissioning sources once authorized.

A successful export/import command proves only that part of the job ran. If data is missing, misordered, duplicated, mis-permissioned, or apps keep writing to the old source, the migration is unfinished.

**A successful migration is a state verified across data, applications, permissions, and operational accountability.**

### 1.1. Terms to Separate

| Term | Meaning | Example |
| --- | --- | --- |
| **Data migration** | Moving data and/or changing structure, format, or storage location | PostgreSQL 15 to PostgreSQL 16 |
| **Data transfer** | Copying/transmitting data from one location/system to another | Copying objects between two buckets |
| **Replication** | Maintaining synced change copies between source and target | Streaming replication or object replication |
| **Synchronization** | Reconciling two state sets under defined rules | Watermark-based delta sync |
| **CDC** | Capturing changes from transaction logs or change streams | Database change data capture |
| **Restore** | Recovering data from a backup/recovery point | Restoring a DB onto a new instance |
| **Cutover** | Switching workloads/traffic/ownership to the target | Updating application bindings |
| **Archival** | Moving data to long-term storage per policy | Object storage archive tier |
| **Decommission** | Stopping and reclaiming the source system per procedure | Deleting old instance after retention review |
| **Handover** | Transferring operational and support accountability | Receiving team signs off on runbooks and alerts |

### 1.2. Migrations Rarely Move Only Bytes

A single migration can alter multiple dimensions simultaneously:

- Data models or schemas.
- Engines/providers or storage classes.
- Networks/accounts/regions.
- Authentication, IAM, and encryption keys.
- Backup/restore contracts.
- Consumer/producer protocols.
- Owners, cost centers, and support teams.

The more dimensions shifting together, the harder isolating failures becomes. Separate independent changes whenever doing so lowers risk while still meeting deadlines.

### 1.3. Initial Questions

Before choosing tools, answer:

1. Who owns the data and holds authority to approve moving it?
2. Which data is moving, from where, to where, and for what purpose?
3. What classification, residency, retention, or legal holds apply?
4. Does the source keep receiving writes during the copy?
5. At which level is consistency needed: record, transaction, aggregate, or whole system?
6. What maximum downtime or data loss is tolerable?
7. Who verifies outcomes and who approves cutover?
8. If the migration stalls midway, what states stay at source and target?
9. Can you revert to the source, and up to what point?
10. Afterward, who owns backups, alerts, costs, and incidents?

Without an identified owner and valid purpose, never start a real data transfer simply because you hold technical read/write rights.

## 2. Classifying Migrations by Change Type

| Change Type | Goal | Example | What to Control |
| --- | --- | --- | --- |
| Rehost | Move runtime location keeping behavior/data model largely intact | DB to another managed instance | Engine, networking, identity, backups |
| Replatform | Move to managed service or different config | Self-managed DB to managed DB | Provider semantics, operations, limits |
| Refactor | Change schema/data model or app contract | Splitting the orders table | Mappings, backfill, compatibility |
| Consolidation | Merge multiple resources | Many buckets into one data platform | Tenant isolation, key collisions, ownership |
| Split | Separate shared resources | Shared DB to dedicated DB | Tenant extraction, dependencies |
| Region/account transfer | Change infrastructure boundaries | Bucket to new account/region | Residency, IAM, keys, egress |
| Format migration | Change encoding/serialization | Event JSON v1 to v2 | Old/new readers, replay |
| Archival | Offload cold data | Objects to archive tier | Retrieval, retention, cost |
| Data ownership transfer | Transfer data accountability | Team A to Team B | Authority, access reviews, audits |
| Provider exit | Leave an old vendor or platform | Export to another system | Portability, semantics, lock-in |

### 2.1. Data Transfer Need Not Change Ownership

For instance, backups copy into a vault operated by the platform team. Data still belongs to the original data owner; the platform team operates copies under contract.

Conversely, transferring ownership need not copy every byte. Some transfers simply shift permissions, metadata, and accountability—while still verifying identities, billing, retention, and support.

### 2.2. Separating Data Migration from Application Cutover

Data can copy ahead of time and be validated thoroughly before switching apps. These are two distinct milestones:

- **Data-ready:** data copied and verified at the destination.
- **Application cutover:** workloads switch to the destination per plan.

Never announce a service finished migrating when only the initial data copy completed.

## 3. Governance: Approval Before Data Leaves the Source

Migrations can move data across accounts, regions, providers, or teams with different access postures. Having API permission to export does not prove authority to relocate that data.

### 3.1. Approval Gates

| Gate | Question | Potential Accountable Party |
| --- | --- | --- |
| Business purpose | Is the transfer purpose valid? | Data owner / app owner |
| Data classification | What class is the data? | Data owner / data governance |
| Destination eligibility | Is the target allowed to receive this data? | Security / compliance / platform |
| Access authorization | Who reads source and writes target? | Source/target owners, IAM |
| Residency/contracts | Do region, account, or vendor limits apply? | Governance/legal per policy |
| Change approval | Are timing and operational impact approved? | Change owner / operations |
| Data validation | Who certifies results are accurate? | Data / app owner |
| Cutover approval | Who authorizes shifting traffic/producers? | Application owner / change authority |
| Decommission approval | Can the source stop and be deleted yet? | Source owner / data owner |
| Handover acceptance | Can the receiving team operate it? | Receiving owner / platform ops |

Not every migration needs a formal change board. Approval rigor must scale with data class, environment, blast radius, and policy. Still, mandatory gates must be enforced—never skipped simply because a request came via the portal.

### 3.2. Separation of Duties

For sensitive or production data, separate roles:

- Migration requester.
- Data owner/authorizer.
- Destination and permissions approver.
- Technical migration executor.
- Data validator.
- Cutover approver.
- Source decommission authorizer.

In low-risk dev/test cases, roles can consolidate per policy. Never use one admin credential to simultaneously approve, copy, and delete the source on production migrations.

### 3.3. Approval Is More Than a Button Click

An approval record should bind:

- Request/change ID and scope.
- Source/destination resource IDs.
- Owners on both sides.
- Data class, purpose, and legal/retention constraints.
- Expected data volume and transfer route.
- Access profiles and encryption requirements.
- Validation/cutover/rollback plans.
- Approvers, timestamps, and policy version.
- Expiration or revocation triggers.
- Evidence and final outcome.

Approvals must bind to the **exact reviewed payload/plan**. If destination or scope changes post-approval, revalidate/re-approve per policy.

### 3.4. Never Derive Authority from Client-Sent Metadata

Requests may state `ownerTeam` or `dataClassification`, yet the server must cross-check the catalog, IAM, and trusted governance registries. Never let a client self-declare data as synthetic to skip approvals.

## 4. Data Inventory and Discovery Before Migrating

Sound migration plans begin with accurate inventories.

### 4.1. Source and Destination Inventory

| Category | Details to Collect |
| --- | --- |
| Identity | Resource ID, provider, account/project, region |
| Ownership | Data owner, source operator, destination owner, contacts |
| Scope | DB/schema/tables, topics/partitions, buckets/prefixes, keyspaces |
| Size | Rows/bytes/objects/messages, growth rate |
| Activity | Write rates, peak throughput, active consumers |
| Schema | Versions, constraints, indexes, serialization formats |
| Dependencies | Apps, jobs, APIs, downstream consumers |
| Security | Data class, encryption, IAM, networking, keys |
| Lifecycle | Retention, TTL, backups, legal holds, deletion rules |
| Recovery | Backup/PITR, restore paths, RPO/RTO |
| Constraints | Downtime windows, rate limits, provider quotas |
| Cost | Egress, storage, temporary capacity, dual-run |

### 4.2. Inventory Must Catch Low-Frequency Workloads

A weekend batch job, monthly replay consumer, or DR workflow lacking steady traffic can still depend on the source. Never rely solely on HTTP access logs or live connection counts to conclude no consumers remain.

Combine:
- Catalog/service bindings.
- Deployment manifests and scheduled jobs.
- IAM audit/access logs.
- Query/consumer/topic metrics.
- Owner confirmations.
- Data lineage and downstream contracts.
- Backup/restore workflows.
- Owned external integrations.

If inventory is incomplete, mark `unknown` and verify explicitly. Never proceed to cutover simply because one telemetry source showed zero dependencies.

### 4.3. Measuring Size and Growth Rate

Suppose a database holds 500 GiB and mutates at 4 GiB/hour during peak. Even if bulk copy estimates 2 hours, real copy planning cannot assume 500 GiB flat: deltas during copy add gigabytes, plus indexes, WAL/logs, retries, and validation overhead.

Likewise, object transfers must factor object counts, size distributions, version counts, metadata, and API rate limits; queues/streams must factor message age, throughput, partitioning, and retention.

## 5. Designing the Migration Plan and Data Contract

### 5.1. What a Migration Plan Needs

1. Objective and business outcome.
2. Source/destination and ownership.
3. In-scope / out-of-scope boundaries.
4. Data classification and approvals.
5. Source/target schemas, mappings, and transformations.
6. Consistency model and synchronization strategy.
7. Transfer method, network path, and security.
8. Capacity, throughput, rate limits, and cost.
9. Downtime/cutover window.
10. Validation criteria and thresholds.
11. Rollback/forward-recovery triggers.
12. Backup/recovery readiness.
13. Communications/support/on-call.
14. Decommission and retention plan.
15. Handover package and acceptance.
16. Audit evidence, sign-offs, and lessons learned.

### 5.2. Source-to-Target Data Contract

Data contracts must pin down:

- Field names/types/nullability/defaults.
- Primary keys, unique constraints, and referential integrity.
- Timezones, encodings, collations, and decimal precision.
- Ordering/sequence semantics.
- Event schemas, versions, and compatibility.
- Object keys, metadata, checksums, and content types.
- Tombstone/deletion semantics.
- Ownership and permitted transformations.
- Data quality rules/invariants.
- Versioning and consumer support windows.

Never map columns solely by name. Local timestamps lacking timezone info converting to UTC require explicit rules; altered numeric precision corrupts currency; case-sensitive keys can collide across systems.

### 5.3. Mappings and Transformations Must Be Versioned

Manage mappings as owned, versioned, tested artifacts:

~~~yaml
# Example mapping contract for a migration.
apiVersion: platform.example.org/v1
kind: DataMigrationMapping
metadata:
  id: orders-v27-to-v28
  version: "1"
spec:
  source:
    offering: postgresql-15
    schema: orders-v27
  destination:
    offering: postgresql-16
    schema: orders-v28
  fields:
    - source: customer_name
      target: customer_display_name
      transform: trim-and-normalize-unicode
    - source: created_at_local
      target: created_at_utc
      transform: convert-using-approved-source-timezone
  invariants:
    - order_id-unique
    - amount-decimal-precision-preserved
    - every-order-has-customer-reference
  owner: team-orders
~~~

This schema is illustrative. Transformations must be deterministic or recordable; changing a mapping mid-migration requires a new version and re-evaluating already-processed data.

## 6. Choosing a Migration Strategy

No single method fits every datastore. Choice depends on data size, write rates, downtime tolerance, consistency, provider features, networking, budget, and rollback options.

### 6.1. Common Strategies

| Strategy | Method | Pros | Risks / Conditions |
| --- | --- | --- | --- |
| Offline/bulk | Pause writes, export/copy/import | Simpler consistency | Downtime scales with copy/verify time |
| Snapshot/restore | Take snapshot and restore to target | Fast when provider supports | Granularity/engine compatibility/restore speed |
| Full + delta | Background bulk copy, then copy changes | Cuts downtime | Requires change tracking and clean watermarks |
| CDC | Stream transaction logs/change feeds | Keeps target near source while live | Ordering, schema shifts, lag, log retention |
| Replication | Maintain replica then promote/cutover | Can reduce downtime | Semantics, provider support, split brain |
| Dual-write | App writes both stores concurrently | Enables gradual cutover | Non-atomic without coordination; divergence |
| Shadow read | Read both source and target to compare | Catches discrepancies pre-cutover | Extra load; never serve unverified target data |
| Batch export/import | Chunk data by partition/range | Resumable and rate-controllable | Ordering, checkpoints, duplicates |
| Application replay | Rebuild from events/source of truth | Helpful for rebuildable data | Event retention, idempotency, side effects |

### 6.2. Offline Migration

Suitable when:
- Datasets are small or downtime windows are generous.
- Writes can stop cleanly and quiescence is verifiable.
- Transfer and validation times are predictable.
- Source remains intact for rollback with zero split writes.

Flow:
1. Announce and freeze schema changes.
2. Stop producers/writers per plan.
3. Wait for in-flight transactions/jobs to finish.
4. Capture a recovery point.
5. Export/import data.
6. Validate counts, constraints, and business invariants.
7. Bind apps to the target.
8. Open traffic per approval.
9. Monitor and retain source per retention policy.

### 6.3. Full Copy + Incremental Sync

Used when writes cannot stop throughout bulk transfer:

1. Establish an initial consistent snapshot/watermark.
2. Copy the full dataset.
3. Capture changes occurring after the watermark.
4. Apply changes respecting defined ordering or semantics.
5. Monitor lag and errors.
6. Meet freeze/cutover readiness criteria.
7. Drain or briefly pause writes.
8. Apply final deltas and verify.
9. Cut over.
10. Keep source read-only or rollback-eligible per plan.

Without reliable change capture, "delta copy by `updated_at`" can drop records due to clock skew, timestamp precision, or uncommitted transaction ordering.

### 6.4. CDC and Replication

CDC reads transaction logs, binlogs, WAL, or change streams depending on the engine. Understand:

- Starting position/LSN/offset and initial snapshot coordination.
- Ordering per partition/transaction.
- Schema evolution and DDL handling.
- Duplicate/retry semantics.
- Tombstones/deletes.
- Log retention and risk of losing read positions.
- Lag measurement and backpressure.
- Checkpoint persistence and recovery.
- Target apply failures and dead-letter/reconciliation.

CDC does not create distributed transactions across source and target. On apply errors, pause, retry, or quarantine per contract—never skip failing events and claim sync succeeded.

~~~mermaid
sequenceDiagram
    participant S as Source database
    participant L as Change log / CDC
    participant M as Migration worker
    participant T as Target database
    participant V as Validation
    M->>S: Capture consistent snapshot and start position
    S-->>M: Snapshot + checkpoint
    M->>T: Bulk copy initial data
    S->>L: Commit subsequent changes
    L->>M: Ordered changes after checkpoint
    M->>T: Apply idempotently and persist progress
    M->>V: Report lag, errors and checkpoints
    V-->>M: Continue, pause or quarantine
~~~

### 6.5. Dual-Write Is Not Free Synchronization

When an app writes source and target in two separate requests:
- Source succeeds, target fails.
- Target succeeds, source times out.
- One side commits while response drops.
- Retries create duplicates.
- Both sides apply writes in different orders.
- Older app versions write only one side.
- Compensation cannot undo external side effects.

If dual-write is unavoidable, require outbox/CDC, idempotency, reconciliation, and a clear source of truth. Avoid hand-rolled app dual-writes lacking state machines or divergence detection.

## 7. Consistency and Source of Truth

### 7.1. Pick Consistency Models Deliberately

| Model | Meaning | Risks Accepted |
| --- | --- | --- |
| Strong/transactional | State obeys defined transaction constraints | Downtime/coordination/capacity |
| Eventual consistency | Target may lag behind source | Cutover must wait out lag and reconcile |
| Read-after-write | Consumers see new writes per contract | Must understand provider semantics |
| At-least-once delivery | Changes may apply multiple times | Idempotent handlers required |
| At-most-once | Changes may drop if unretried | Unsuitable for critical data |
| Scope-limited exactly-once | Guaranteed inside a narrow technical scope | Never assume exactly-once across all side effects |

Never promise "zero data loss" without defining failure scope, source of truth, commit acknowledgments, and measurement mechanisms.

### 7.2. Designate the Authoritative Source per Phase

A migration must state explicitly:

- Before bulk copy: source is authoritative.
- During initial copy: source stays authoritative; target is a copy.
- During delta sync: source stays authoritative; target receives changes.
- During freeze/cutover: specify write-stop time, final watermark, and approver.
- Post-cutover: target becomes authoritative per decision.
- During rollback window: whether source stays read-only or reverse-synced; state clearly.
- Post-decommission: source stops serving, though copies may stay under retention.

If source and target both accept writes without conflict-resolution rules, neither copy can be trusted.

### 7.3. Watermarks and Checkpoints

Every batch/CDC workflow must persist auditable checkpoints:

- Source snapshot/LSN/offset/watermark.
- Partition/range currently processing.
- Last safely applied position.
- Target version and mapping version.
- Per-chunk counts/checksums.
- Retry counts and error/quarantined records.
- Timestamps and operator/operation IDs.

Persist checkpoints consistently with data writes. Advancing checkpoints before commits risks dropping records on resume; committing data before checkpoints requires idempotent retries to avoid duplicates.

## 8. Risk-Based Approval Gates and Change Control

### 8.1. Staged Gates

~~~mermaid
flowchart TD
    A["Request migration"] --> B["Source owner + data classification"]
    B --> C["Destination eligibility + purpose"]
    C --> D["Plan, mapping, consistency, and recovery"]
    D --> E["Security / policy / access review"]
    E --> F{"Approval required and granted?"}
    F -->|No| X["BLOCKED with remediation"]
    F -->|Yes| G["Execute controlled migration"]
    G --> H["Validate data and target"]
    H --> I["Cutover approval"]
    I --> J["Transfer ownership and operate"]
    J --> K["Source retirement approval"]
    K --> L["Retention-aware decommission + audit"]
~~~

### 8.2. Changes Requiring Re-Approval

- Changing destination account/project/region.
- Expanding data scope or adding tables/topics/prefixes.
- Changing data classification or purpose.
- Altering data-affecting mappings.
- Changing encryption/key handling.
- Changing transfer routes or vendors.
- Altering consistency/cutover/rollback plans.
- Expanding read/write permissions or opening networks.
- Waiving validation failures.
- Changing receiving owner or cost center.
- Switching from test to production.

One approval is never a blank check across revised migration plans.

### 8.3. Change Freezes and Timing Windows

Migrations can collide with:
- Major releases.
- Billing cycles or batch windows.
- Blackout periods.
- Peak traffic.
- Provider maintenance.
- Active incidents.
- Security events or legal holds.

Change owners must inspect calendars and dependencies; never assume any hour suits cutover.

### 8.4. Approvals and Policy-as-Code

Automated gates can check:
- Does the caller hold permissions on source and destination?
- Is the data class allowed in the target region/account?
- Does the target offering support required recovery/retention?
- Are quotas/capacity/egress budgets sufficient?
- Are mapping and plan versions approved?
- Are change windows and approvals still valid?
- Do target encryption/private networking comply?
- Are data owner and receiving owner assigned?
- Are operation ID, audit destination, and support route set?

Automation validates mechanics, while authorized humans must confirm purpose, retention, and business risk.

## 9. Data Validation: Proving Target Accuracy

A transfer tool returning exit code `0` does not prove data is accurate.

### 9.1. Validation Dimensions

| Dimension | Checks | Examples |
| --- | --- | --- |
| Completeness | Are all entities/objects/messages in scope present? | Per-partition row/object counts |
| Accuracy | Are values right post-transformation? | Decimals, timezones, encodings |
| Consistency | Do cross-record/datastore constraints hold? | Foreign keys, order-payment links |
| Uniqueness | No missing/duplicated keys | Primary keys, event IDs |
| Ordering | Is semantic ordering preserved? | Per-aggregate event order |
| Referential integrity | Are links/foreign keys valid? | Order references existing customer |
| Schema conformance | Does data fit the target schema? | Required fields/types/enums |
| Authorization | Do permitted/forbidden accesses behave right? | Positive/negative access tests |
| Operational readiness | Does the app run at the target? | Smoke tests, latency, errors |
| Retention/lifecycle | Are policies enforced? | TTL, versioning, holds, expiry |

### 9.2. Row Counts Alone Are Insufficient

Source and target may both report 1 million rows while:
- Field values shifted or truncated.
- Duplicate rows masked missing rows.
- Null/default mappings broke.
- Foreign keys point to missing IDs.
- Timestamps shifted timezones.
- Out-of-scope records leaked into the copy.
- Deleted records/tombstones failed to apply.

Combine counts with aggregates, checksums, key-range comparisons, and business invariants.

### 9.3. Checksums and Canonicalization

Raw byte checksums work when representations must match identically. If transformations change encodings, field order, or serialization, differing byte hashes do not imply bad data.

Canonicalize records per contract before hashing, or compare meaningful fields/aggregates. Record algorithms, versions, partitioning, and intentionally transformed fields.

### 9.4. Full Validation or Sampling?

- Critical financial records may require full verification or business reconciliation.
- Huge datasets may combine full per-partition counts/checksums with deep sampling.
- Object storage needs count, size, checksum, metadata, version, and permission checks.
- Streams need offset comparisons, event IDs, partition/ordering checks, and consumer state checks.
- Reproducible caches focus on rebuild capability and source load checks.

Never report `"sample passed"` as if 100% of records were fully verified.

## 10. Controlled Database Migrations

Database migrations require coordinating schemas, transactions, constraints, roles, extensions, backups, and app clients.

### 10.1. Options

| Approach | Best Fit | Limitations |
| --- | --- | --- |
| Logical export/import | Moving schemas/data across engines or versions | Duration, locks, object ordering |
| Physical backup/restore | Compatible engines/provider features | Tied to engine/format and scope |
| Native replication | Cutting downtime where source/target support | Version topology, lag, DDL limits |
| CDC pipelines | Flexible transforms and continuous sync | Schema changes, ordering, ops complexity |
| Application-level migration | Changing domain models or business rules | Needs idempotency, validation, duration |
| Read-only cutover | Pausing source writes before switch | Longer downtime |

### 10.2. Database Preflight

- Engine/version/extension compatibility.
- Charset, collation, timezone, locale.
- Schemas, indexes, constraints, sequences/identities.
- Roles, grants, functions, triggers, scheduled jobs.
- Large objects, partitioning, generated columns.
- Transaction isolation and sequence behavior.
- Connection limits, pool settings, prepared statements.
- Backup/PITR and restore tests.
- Source write rate, replication lag, target capacity.
- App driver/ORM compatibility.
- Networking/TLS/IAM and secret references.

### 10.3. Watch Sequences and Identities

After copying rows, target sequences can sit below the highest imported ID, causing duplicate-key errors on the next insert. Verify and advance sequence/identity state per engine semantics—never copy table rows alone.

### 10.4. Constraint Validation

Constraints/indexes may be deferred temporarily during bulk loads for speed, yet must be re-enabled and validated before serving. Never leave production serving with unvalidated constraints.

### 10.5. Connection Cutover

Switching endpoints requires checking:
- DNS TTLs and caches.
- Old connection pools.
- In-flight transactions.
- TLS certificates/hostnames.
- Workload identities and grants.
- Read/write routing.
- Background jobs and crons.
- Rollback routing if still safe.

## 11. Cache Migration and Warm-Up

Caches can often rebuild, yet data loss is not always safe. Before moving:

- Verify whether the cache holds sessions, locks, or critical state.
- Key namespaces and serialization versions.
- TTL, eviction, and memory limits.
- Client/cluster protocols.
- Invalidation events and sources of truth.
- Hot keys and request rates.
- Warm-up strategies and source DB capacity.
- Failover/reconnect behavior.

### 11.1. Cache Migration Pattern

1. Provision target cache with ACLs, network, metrics, and quotas.
2. Deploy readers supporting source/target behind feature flags if appropriate.
3. Warm up rate-limited from source or copy keys if semantics permit.
4. Shift a fraction of reads and compare correctness/latency.
5. Shift writes under one explicit source of truth.
6. Watch hit rates, evictions, source DB load, and errors.
7. Invalidate scoped source entries post-cutover.
8. Retain source briefly per approval, then retire.

### 11.2. Never Blindly Dump and Restore Cache Memory

Copying raw keys or memory dumps can carry over:
- Incompatible expiration semantics.
- Incompatible serialized payloads.
- Expired sessions/locks.
- Sensitive values disallowed from moving.
- Another tenant's cache keys.
- Data stale relative to source.

For reproducible caches, controlled rebuilding is safer than raw copying. If the cache holds critical state, design the migration like a stateful datastore.

## 12. Queue and Event Stream Migrations

Queues/streams carry pending messages, consumer offsets, retry state, DLQs, schema versions, and downstream side effects. Migrating brokers is far more than copying a topic.

### 12.1. Components to Inventory

- Producers, consumers, and consumer groups.
- Queue/topic names, partitions, replication.
- Message IDs, ordering keys, timestamps.
- Retention, compaction, visibility timeouts.
- Retries/backoff and DLQs.
- Offsets/checkpoints and committed positions.
- Schema registry/serialization versions.
- ACLs/IAM, encryption, and networking.
- Consumer lag and processing rates.
- Downstream side effects and idempotency stores.

### 12.2. Migration Strategies

- **Drain and switch:** stop producers, wait for queues to drain/consumers to finish, switch endpoints.
- **Mirror/replicate:** copy messages and stay synced across transition.
- **Replay from source:** re-emit from event logs/source of truth to target.
- **Dual publish:** producers send to both briefly with dedup/idempotency.
- **Bridge/forwarder:** forward messages via checkpointed routing.

Each trades off duplicates, ordering, retention, lag, and consistency. Never claim exactly-once if broker and consumer semantics cannot uphold it across business side effects.

### 12.3. Draining Queues Before Cutover

When draining:
1. Stop/redirect producers per change plan.
2. Monitor in-flight messages and consumers.
3. Wait until queue depth and active processing meet exit criteria.
4. Resolve retries/DLQs per owner approval.
5. Record final checkpoints and audits.
6. Switch consumer/producer bindings.
7. Run synthetic messages and business smoke tests.
8. Re-enable producers and monitor.
9. Retain source read-only/preserved per policy before deleting.

Non-empty queues are acceptable if the plan transfers backlogs—provided you track exactly which messages were copied, acked, or replayed.

### 12.4. Never Copy Consumer Offsets Blindly

Offsets only carry meaning inside a specific stream/partition layout. If the target creates a new partition layout, old integer offsets rarely align. Map or replay checkpoints using event IDs, timestamps, or business keys—never copy numeric offsets assuming resumption will be exact.

### 12.5. DLQs and Poison Messages

Migrations can expose unparseable or incompatible older messages. DLQs need owners, retention, replay plans, and audits. Never purge DLQs just to make queues look clean.

## 13. Object Storage Migrations

Object transfers span millions of objects, versions, metadata, tags, retention locks, legal holds, and cross-account permissions.

### 13.1. Object Storage Preflight

- Source and target buckets/accounts/projects/regions.
- Data class, residency, and permitted targets.
- Object counts, total bytes, size distributions.
- Versioning, delete markers, noncurrent versions.
- Incomplete multipart uploads.
- Metadata, tags, content types, checksums.
- Storage classes and retrieval semantics.
- Encryption keys/KMS policies.
- Object locks/retention/legal holds.
- Lifecycle policies and replication rules.
- IAM, presigned URLs, public access settings.
- Access logs, inventories, and billing.

### 13.2. Bulk + Delta Object Copy

1. Create private target bucket/prefix with approved policies.
2. Copy initial object inventory by partition/prefix.
3. Verify sizes/checksums/metadata and version semantics.
4. Track objects created/modified/deleted during bulk copy.
5. Sync deltas or pause writers.
6. Verify target lifecycles, retention, and access.
7. Switch application bindings/presigned URL signers.
8. Monitor upload/download errors.
9. Retain source per retention and cutover plan.
10. Decommission source after owner approval.

### 13.3. Presigned URLs and External References

If apps issue signed URLs pointing to the old bucket, updating SDK config does not redirect already-issued URLs. Account for URL expirations, external consumers, CDN caches, and database references.

Strategies include temporary redirects/proxies or waiting out old URL expirations before retiring the source, balancing semantics and security. Never make the source bucket public just to preserve compatibility.

### 13.4. Versioning and Deletion Semantics

Copying current objects while skipping old versions forfeits version recovery. Copying delete markers or misconfigured lifecycles can wipe target data. Explicitly specify whether scope covers noncurrent versions, tags, retention/holds, and legal obligations.

## 14. Protecting Data During Transfer

Migrations create an extra access path to data. Security must cover **source, transport, temporary storage, destination, logs, and cleanup**.

### 14.1. Controls by Stage

| Stage | Guardrails |
| --- | --- |
| Source read | Identity scoped strictly to needed read scope, time-bound if fitting |
| Export/staging | Encrypted, private storage, TTL, and access reviews |
| Transfer | TLS/private networking, egress policies, integrity checks |
| Transform | Approved tools/runtimes, no hardcoded secrets |
| Destination write | Scoped identity and target-specific grants |
| Validation | Data masking/restricted access, redacted logs |
| Cutover | Change approvals, binding verification |
| Cleanup | Wipe temporary files/credentials per policy |
| Audit | Who acted, which data, which target, results, and approvals |

### 14.2. Encryption and Key Management

- Enforce encryption in transit and at rest per policy.
- Identify owners of source and destination keys.
- Grant decrypt on source and encrypt on target strictly within scope.
- Never copy key material into scripts/logs.
- Verify key availability for DR/restores.
- Handle key rotation during long-running transfers.
- Ensure temporary exports stay inside encryption boundaries.
- Audit decrypt and export operations.

### 14.3. Data Minimization

Never transfer full production datasets when only an approved subset is required. Consider:
- Filtering by tenant, time range, or purpose.
- Masking/tokenizing sensitive fields.
- Stripping secrets and unneeded columns.
- Capping record counts.
- Preserving data lineage and mappings to explain transforms.

Masking can alter uniqueness, referential integrity, or distributions; test and document effects.

### 14.4. Never Leave Migration Credentials Around Indefinitely

Create dedicated identities scoped by operation, data scope, duration, and target. Once migration closes:
- Revoke temporary grants.
- Rotate/revoke secrets if exposure risk exists.
- Delete staging credentials and temporary endpoints.
- Audit IAM roles and service accounts.
- Retain audit metadata per retention without storing secret values.

## 15. Ownership Transfer: Data Moves Alongside Accountability

A migration can leave data sitting in the destination while operational accountability stays murky. For instance, team-orders transfers a database to team-commerce, yet nobody knows who approves restores, handles backup alerts, pays the bill, or authorizes deletion.

**Data transfer and ownership transfer are linked yet distinct actions.**

### 15.1. Types of Ownership

| Ownership Type | Decision Scope |
| --- | --- |
| Business/data owner | Data purpose, classification, retention, usage rights, business verification |
| Application owner | App reads/writes, schema/API contracts, and behavior |
| Resource owner | Instance lifecycle, quotas, sizing, TTL, and deletion |
| Infrastructure/operator owner | Capacity, patching, backup execution, monitoring, incidents |
| Security/key owner | IAM, encryption keys, access reviews, controls |
| Cost owner | Budgets, chargeback, invoices, residual costs |
| Receiving/support owner | Ticket routing, on-call, runbooks, service SLOs |

One team may wear multiple hats, yet the catalog must record accountability explicitly per decision type.

### 15.2. Handover Package

Receiving teams need enough information to operate without guessing:

- Resource IDs, source/destination refs, and offering versions.
- Data scope, schema/format versions, and mappings.
- Data classification, purpose, and retention.
- Workload identities, bindings, and granted permissions.
- Network, DNS, TLS, endpoint, and secret references.
- Backup/restore policy and latest verified recovery evidence.
- Monitoring dashboards, alerts, SLOs, and runbooks.
- Capacity/quotas, scaling limits, and known constraints.
- Cost center, billing tags, and forecasts.
- Dependencies, consumers, producers, and scheduled jobs.
- Open incidents, known issues, technical debt, and exceptions.
- Migration operation ID, approvals, validation reports, and sign-offs.
- Support route, escalation contacts, and change calendars.

### 15.3. Handover Acceptance

The receiving team must confirm:
1. Properly scoped access with zero excess privileges.
2. Understanding of schemas, data contracts, and consumer dependencies.
3. Ability to deploy/operate using runbooks.
4. Access to alerts and dashboards.
5. Familiarity with backup, restore, retention, and incident workflows.
6. Confirmed quota/capacity and cost ownership.
7. Explicit acceptance of operational and support expectations from an effective timestamp.

If the receiving team lacks readiness or has not accepted ownership, stay in **HANDOVER_PENDING** rather than declaring completion just because a catalog owner tag changed.

~~~mermaid
flowchart TD
    A["Prepare handover package"] --> B["Review access, backups, alerts, and runbooks"]
    B --> C{"Receiving owner accepts?"}
    C -->|No| D["HANDOVER_PENDING + actions"]
    D --> B
    C -->|Yes| E["Transfer support and cost ownership"]
    E --> F["Revoke temporary source permissions"]
    F --> G["Verify alerts, IAM, and billing routing"]
    G --> H["HANDED_OVER + audit"]
~~~

### 15.4. Ownership Transitions May Need Temporary Dual Access

During handover:
- The source team may assist investigating data discrepancies.
- The target team may need time-bound read/write rights.
- Legacy permissions must revoke on schedule, never lingering forever.
- Both sides must agree who holds authoritative ownership per phase.
- Never leave both sides holding uncontrolled delete/restore rights simultaneously.

An ownership transition plan specifies start/end timestamps, temporary permissions, final owner, and revocation triggers.

## 16. Network, Capacity, and Data Transfer Logistics

Data migrations hit bottlenecks in bandwidth, egress, provider API quotas, connection caps, encryption CPU, or target write throughput.

### 16.1. Rough Transfer Duration Estimate

A baseline estimate:

\[
T \approx \frac{D}{B_{\text{effective}}}
\]

Where:
- \(D\) is total data volume to transfer.
- \(B_{\text{effective}}\) is actual throughput after protocol overhead, throttling, retries, and resource contention.

Suppose transferring 2 TiB at steady measured 80 MiB/s takes roughly 7.3 hours in theory. Real elapsed time must add inventory scanning, checksums, retries, delta sync, validation, and cutover.

Never plug nominal link bandwidth into estimates as effective throughput.

### 16.2. Bottlenecks to Evaluate

- Source CPU, disk IO, and connection saturation.
- Target write throughput, index builds, and transaction-log growth.
- Network bandwidth, latency, and packet loss.
- Cross-zone/region egress costs.
- Provider API rate limits and object-listing pagination.
- Database connection caps and replication slots.
- Queue/stream throughput, partition skew, and consumer lag.
- Encryption/compression CPU.
- Temporary storage and staging quotas.
- Parallelism hurting live production workloads.

### 16.3. Rate Limiting and Backpressure

Migration tooling should support:
- Bytes/sec or records/sec caps.
- Concurrent worker limits.
- Exponential backoff with jitter on retries.
- Checkpointed pause/resume.
- Bounding source query impact.
- Target apply queues/backpressure.
- Dedicated migration quotas.
- Prioritizing live production workloads per policy.

Adding workers does not always speed transfers up. Saturating the target DB spikes app latency and can slow overall migration down.

### 16.4. Transfer Routes Must Be Approved

Whether data crosses public internet, VPN, private links, agents, or temporary storage, routes must fit data classification and security policy. Verify TLS termination points, where decryption occurs, and where staging/logs reside.

Never spin up a public temporary bucket or punch wide firewall holes just to accelerate migration.

### 16.5. Egress and Temporary Costs

A migration incurs:
- Source region/account egress.
- Temporary export/snapshot storage.
- Parallel target capacity.
- CDC/replication compute.
- Duplicate object versions.
- Restore/test instances.
- Elevated monitoring/logging.
- Vendor licensing or transfer fees.

Plans must assign a budget owner and automated stops if costs exceed approved thresholds.

## 17. Migration Workflows in the IDP

IDPs should offer stateful, durable workflows rather than creating tickets for manual human coordination.

### 17.1. Reference State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> VALIDATING
    VALIDATING --> WAITING_APPROVAL
    VALIDATING --> REJECTED
    WAITING_APPROVAL --> APPROVED
    WAITING_APPROVAL --> REJECTED
    APPROVED --> PREPARING
    PREPARING --> COPYING
    COPYING --> SYNCING
    SYNCING --> VALIDATING_DATA
    VALIDATING_DATA --> READY_FOR_CUTOVER
    VALIDATING_DATA --> FAILED
    READY_FOR_CUTOVER --> CUTOVER_APPROVAL
    CUTOVER_APPROVAL --> CUTTING_OVER
    CUTOVER_APPROVAL --> REJECTED
    CUTTING_OVER --> VERIFYING
    VERIFYING --> COMPLETED
    VERIFYING --> RECOVERY_REQUIRED
    COPYING --> PAUSED
    SYNCING --> PAUSED
    PAUSED --> COPYING
    PAUSED --> SYNCING
    RECOVERY_REQUIRED --> COMPLETED
    RECOVERY_REQUIRED --> FAILED
    COMPLETED --> HANDOVER_PENDING
    HANDOVER_PENDING --> HANDED_OVER
~~~

This is illustrative. Real workflows may add separate branches for cancellation, rollback, partial completion, approval expiration, and decommissioning.

### 17.2. Operation State Differs from Resource State

A migration operation may be `FAILED` while the source stays `READY` and the target holds partial data. Or `COPY_COMPLETE` while the app still uses the source. Track separately:

- **Operation state:** active step, result, and errors.
- **Source resource state:** writable/read-only/paused/decommissioning.
- **Target resource state:** provisioning/syncing/verified/serving.
- **Data validation state:** pending/pass/fail/partial.
- **Approval state:** pending/approved/expired/revoked.
- **Ownership state:** source-owned/transitioning/target-owned.
- **Cutover state:** not-started/approved/in-progress/verified.
- **Decommission state:** retained/eligible/deleted/blocked.

Never flatten all of these into a single `SUCCESS/FAILED` field.

### 17.3. Checkpointing and Resumability

- Every phase carries an operation ID and step ID.
- Source/target references freeze post-approval.
- Mappings/configs are versioned.
- Checkpoints persist durably.
- Retries never copy duplicates or advance watermarks erroneously.
- Pausing resumes cleanly without skipping validation.
- Plan edits bump plan version and trigger re-approval.
- Timeouts reconcile against actual state.
- Partial data can be quarantined or cleaned per policy.

## 18. API Contract for Approved Migration Requests

### 18.1. Creating a Migration Plan

Example request:

~~~http
POST /v1/data-migrations
Idempotency-Key: orders-db-migration-2026-001
Authorization: Bearer <trusted-user-token>
Content-Type: application/json

{
  "source": {
    "resourceId": "db-orders-shared-01",
    "scope": {
      "database": "orders",
      "schema": "public"
    }
  },
  "destination": {
    "offeringId": "postgresql-production-dedicated",
    "region": "approved-region-a",
    "ownerTeam": "team-orders"
  },
  "purpose": "Move orders workload to dedicated production service",
  "dataClassification": "approved-production",
  "strategy": "FULL_PLUS_CDC",
  "mappingVersion": "orders-v27-to-v28-v1",
  "consistency": "source-authoritative-until-cutover",
  "validationProfile": "orders-production-validation-v2",
  "changeReference": "CHG-2041"
}
~~~

Clients never self-authorize via payload fields. Servers must verify caller, source owner, destination eligibility, allowed regions, policies, quotas, and approval gates.

### 18.2. API Acceptance

~~~http
HTTP/1.1 202 Accepted
Location: /v1/data-migrations/mig-204
Content-Type: application/json

{
  "migrationId": "mig-204",
  "state": "VALIDATING",
  "planVersion": 1,
  "statusUrl": "/v1/data-migrations/mig-204"
}
~~~

202 means only that the request entered the workflow—not that approvals were granted or data was copied.

### 18.3. Approval Record Bound to Plan Version

~~~json
{
  "migrationId": "mig-204",
  "planVersion": 1,
  "approvalState": "APPROVED",
  "approvals": [
    {
      "role": "source-data-owner",
      "principal": "team-orders-data-owner",
      "decision": "APPROVED",
      "timestamp": "2026-12-01T10:00:00Z"
    },
    {
      "role": "destination-owner",
      "principal": "platform-data",
      "decision": "APPROVED",
      "timestamp": "2026-12-01T10:05:00Z"
    }
  ],
  "approvedScopeHash": "sha256:example",
  "expiresAt": "2026-12-03T10:00:00Z"
}
~~~

Hashes and payloads are illustrative. Store approval evidence in a trusted audit log and verify plan versions remain unaltered post-approval.

### 18.4. Status Response

~~~json
{
  "migrationId": "mig-204",
  "state": "SYNCING",
  "planVersion": 1,
  "source": {
    "resourceId": "db-orders-shared-01",
    "writeAuthority": "SOURCE"
  },
  "destination": {
    "resourceId": "db-orders-dedicated-02",
    "writeAuthority": "DISABLED"
  },
  "progress": {
    "initialCopy": "COMPLETE",
    "changeSync": "RUNNING",
    "lagSeconds": 4,
    "validation": "PENDING"
  },
  "approvalState": "APPROVED",
  "supportRoute": "platform-data-help"
}
~~~

Exclude credentials, raw customer records, and sensitive logs from status responses. Restrict source/destination details to authorized actors.

### 18.5. Idempotency and Concurrency

- Identical idempotency key and payload never spawn two migrations.
- Reusing a key with a differing payload returns conflict.
- Source resource version checked prior to execution.
- Prevent concurrent migrations mutating conflicting source/target scopes.
- Plan version increments whenever mapping, destination, or scope changes.
- Prior approvals invalidate if approved scope changes.
- Step retries verify actual state/checkpoints.
- Never auto-delete targets on failed migrations if targets hold data needing investigation.

## 19. Cutover: Shifting Write Authority and Traffic

Cutover is an operational milestone, not merely swapping a connection string.

### 19.1. Readiness Criteria

Before cutover, verify:

- Approvals and change windows remain valid.
- Source/target owners and receiving operators are online.
- Initial copy finished.
- Delta/CDC lag sits within approved thresholds.
- Mandatory validation passed.
- Target backup/recovery is ready.
- IAM/network/TLS/secret bindings tested.
- App/client versions compatible.
- Producers/consumers/batch jobs have cutover plans.
- Rollback/forward-recovery triggers are clear.
- Monitoring and incident support are active.
- Stakeholders received communications.

### 19.2. A Freeze-Based Cutover Procedure

1. Announce start of change window.
2. Pause or throttle writes per plan.
3. Wait for in-flight transactions/jobs.
4. Capture final source watermark/checkpoint.
5. Apply final deltas and check zero/acceptable lag.
6. Run final validation.
7. Obtain cutover approval.
8. Switch bindings/endpoints/routing.
9. Run smoke tests and safe business transactions.
10. Monitor errors, latency, consistency, and downstream impacts.
11. Confirm target authoritative.
12. Retain source per approved rollback/retention policy.

~~~mermaid
sequenceDiagram
    participant Owner as Application owner
    participant IDP as IDP workflow
    participant Source as Source service
    participant Target as Target service
    participant Approver as Change approver
    Owner->>IDP: Request final cutover
    IDP->>Source: Pause writes and drain in-flight work
    Source-->>IDP: Final checkpoint
    IDP->>Target: Apply final delta and validate
    Target-->>IDP: Validation evidence
    IDP->>Approver: Request cutover approval
    Approver-->>IDP: Approve exact plan version
    IDP->>Target: Enable target write authority
    IDP->>Source: Set source read-only
    IDP-->>Owner: Verify application and announce result
~~~

### 19.3. Shifting Write Authority

Avoid letting both source and target accept independent writes without conflict resolution.

Phase progression:
- Pre-cutover: source writable, target apply-only.
- Freeze: source writes stopped, final delta applied.
- Cutover: target opened for writes, source read-only.
- Post-verification: target authoritative, source retained strictly for rollback/retention if allowed.

If dual-write is mandatory, enforce protocols for partial failure, conflicts, and idempotency. Never assume two databases commit together just because an app fires two requests.

### 19.4. Canary Cutover

Shifting read subsets first can work, provided:
- Read/write paths never observe inconsistent data splits.
- Tenants/partitions are not split if cross-partition foreign keys/joins exist.
- Endpoints are not canaried while consumers still write to the source.
- Metrics compare source vs. target and business outcomes.
- Explicit abort triggers exist.

## 20. Rollback, Forward Recovery, and Safety Limits

### 20.1. Rollback Depends on Post-Cutover Writes

Once the target accepts fresh writes, reverting to the old source loses data unless you have:
- Tested reverse replication/CDC.
- Write pause plus delta reconciliation back to source.
- Moving forward via forward-fix instead of reverting.
- Controlled restore/repair per incident plan.

Never document "rollback: point DNS back to source" without proving the source contains all newly accepted writes.

### 20.2. Decision Table

| Scenario | Potentially Suitable Action |
| --- | --- |
| Copy not started, validation not run | Cancel operation, keep source intact |
| Partial copy, source still authoritative | Pause/resume or clean up target per policy |
| High sync lag pre-cutover | Hold cutover, keep syncing or reschedule |
| Validation fails pre-cutover | Keep source, investigate mappings/data |
| Cutover occurred without opening target writes | Revert bindings to source per plan |
| Target already accepted writes | Evaluate reverse sync/forward recovery; never blind-rollback |
| Data corruption on target | Isolate target, preserve evidence, recover via backups/logs |
| Source already deleted post-cutover | Use verified recovery path; never assume reversion |

### 20.3. Rollback Criteria

- Error rates exceed thresholds.
- Business invariant mismatches.
- Target fails latency/throughput targets.
- Uncontrolled replication/CDC lag.
- Authorization/data leaks.
- Queue drops/duplicates or ordering failures.
- Target backups/monitoring fail.
- Receiving owner cannot operate per support contract.

Thresholds belong in the change plan aligned with workloads. Once rollback is unsafe, trigger forward recovery and communicate clearly.

## 21. Approved Data Handover Across Teams, Accounts, or Providers

Not every migration stays within one team. Moves span team A to team B, shared platform to managed service, or legacy vendor to a new provider.

### 21.1. Pre-Transfer Verification

Verify:
- Does the data owner hold authority to transfer ownership?
- Does the receiving team have entitlements, training, and support capacity?
- Do contractual/legal/data-processing terms permit it?
- Does the destination comply with classification and residency?
- Did cost centers and budgets accept charges?
- Are access reviews complete?
- How do retention, backup, and restore responsibilities transfer?
- What open incidents and support obligations exist?

### 21.2. Ownership Transfer Checklist

- Freeze the resource/data scope list.
- Fix the timestamp when authoritative ownership shifts.
- Update catalog references and metadata.
- Grant destination roles/bindings per least privilege.
- Revoke source team permissions on schedule.
- Switch alert routing and on-call.
- Switch cost tags/billing ownership.
- Transfer backup policies, restore authority, and retention obligations.
- Hand over runbooks, dashboards, known issues, and exception records.
- Obtain receiving-owner sign-off.
- Record audits and effective timestamp.

### 21.3. Provider-to-Provider Transfers

Additionally verify:
- Export formats and portability limits.
- Schema/protocol differences.
- Egress/ingress costs, throttling, and transfer times.
- Key management on both sides.
- Data residency and deletion evidence at the outgoing provider.
- Support escalation across vendor boundaries.
- Exit plan ensuring zero unauthorized lingering copies.

## 22. Partial Failures and Reconciliation

Long migrations are rarely atomic. Part of a dataset may copy cleanly while another part fails.

### 22.1. Common Failures

- Network drops right after a batch commits.
- Target applies changes yet checkpoint fails to save.
- Checkpoint advances before target transaction commits.
- CDC log ages out of retention before sync catches up.
- Mapping fails on a subset of records.
- Object copies miss versions or metadata.
- Queue mirror copies messages while source ack desynchronizes.
- Permissions expire mid-operation.
- Approvals expire while workflow pauses.
- Provider times out even though resource creation succeeded.

### 22.2. Reconciliation Strategy

1. Read operation checkpoints and plan version.
2. Inspect actual source/target states.
3. Identify batches/partitions that truly committed.
4. Rely on idempotency keys or stable record/event IDs.
5. Retry safe portions; quarantine bad records.
6. Never skip validation failures just to advance progress.
7. If source change logs expired, plan a full resnapshot or resync.
8. Refresh approvals if scope/plan changed.
9. Audit repaired or skipped records/partitions.
10. Resume cutover only when criteria pass.

### 22.3. Partial Success Must Be Surfaced Honestly

Suppose 99% of objects copied while 1% hit permission errors. Never mark migration `COMPLETED`. Surface `PARTIAL` alongside:
- Total counts/bytes copied.
- Failed partitions/objects scoped by viewer permissions.
- Retryability.
- Owner/remediation steps.
- Current source vs. target authority.
- Retention rules for the partial target copy.
- Cost/resource cleanup options.
- Conditions required to resume.

## 23. Decommissioning the Source Post-Migration

Sources retire only after target acceptance and separate data-lifecycle approval.

### 23.1. Decommission Preflight

- Target authoritative and app health verified.
- All consumers switched or covered by approved exceptions.
- Scheduled jobs and external clients inventoried.
- Zero unexpected writes or bindings remaining on source.
- Data owner confirms which data must persist.
- Backups/retention/legal holds reviewed.
- Encryption keys and export copies governed.
- Logs/audits retained per policy.
- Residual costs and resource dependencies checked.
- Authorized deletion approval obtained.

### 23.2. Never Delete the Source Immediately Upon Green Target

Keeping the source read-only for a rollback window is common. Still, set a firm expiration date and criteria so legacy sources do not run forever creating split truths.

### 23.3. Deleting Compute Does Not Erase All Copies

After deleting the source instance, remnants may include:
- Snapshots/backups.
- Export files or staging objects.
- Object versions/replicas.
- Queue DLQs/replay archives.
- Temporary recovery targets.
- Logs/audit evidence.
- Keys and IAM roles.
- Cost reservations or lingering storage.

Retain or delete each piece per data policy and log evidence. Never claim permanent erasure after deleting compute alone.

## 24. Ownership, Support, and Post-Transfer Operations

### 24.1. Reference RACI

| Activity | Source Owner | Receiving Owner | Platform Team | DBA/SRE | Security/Governance |
| --- | --- | --- | --- | --- | --- |
| Declare purpose/scope | A/R | C | C | C | C |
| Select destination | C | R | R | C | A/C per policy |
| Approve data transfer | A | C | C | C | A/C per data class |
| Prepare resources | C | C | A/R | R | C |
| Execute copy/sync | C | C | R | A/R per service | C |
| Validate data | C | A/R | C | R | C |
| Approve cutover | C | A/R | R | C | C |
| Hand over operations | C | A/R | R | R | C |
| Decommission source | A/R | C | R | C | A/C per policy |

Actual RACI varies by org; putting `A/R` on a row never replaces naming one ultimately accountable owner per decision.

### 24.2. Post-Transfer Support Contract

Receiving teams must know:
- Service tier and support hours.
- SLOs/SLIs and alert thresholds.
- On-call routes and severity definitions.
- Backup/restore responsibilities.
- Change/maintenance windows.
- Capacity/quota escalation.
- Security/access reviews.
- Known limitations and technical debt.
- Cost center and billing owner.
- Runbooks, dashboards, and operational documentation.

### 24.3. Handover Is More Than Flipping a Team Tag

If the catalog swaps owners while alerts still page the old team, backup jobs stay under the old account, or secrets live in the old project, ownership did not actually transfer.

Verify real IAM, alert routing, provider accounts, key policies, billing, and support permissions after metadata updates.

## 25. Metrics and SLIs for Migration Lifecycles

### 25.1. Outcome Metrics

| Metric | Meaning |
| --- | --- |
| Migration completion rate | Share of operations reaching verified terminal states |
| Data validation pass rate | Share of scopes/partitions passing validation |
| Cutover success rate | Share of switches completing without recovery intervention |
| Data discrepancy count | Missing, extra, or corrupted records/objects/events |
| CDC/replication lag | Latency between source and target |
| Downtime | Duration service is unavailable per definition |
| Actual data loss/RPO gap | Data un-transferred/un-recovered |
| Time to verified target | Request-to-verified-ready duration |
| Approval lead time | Submission-to-approval duration |
| Manual intervention rate | Rate needing human operator steps outside workflow |
| Rollback/forward-recovery rate | Share of migrations requiring recovery |
| Handover acceptance | Share of receiving teams formally accepting operations |
| Residual source count | Leftover resources/copies/grants post-migration |
| Cost variance | Actual spend vs. planned budget |
| Policy violation count | Transfers violating scope/permissions/regions |

### 25.2. Metric Segmentation

Segment by:
- Resource type: database/cache/queue/stream/object storage.
- Strategy: offline, snapshot, CDC, dual-write, batch.
- Source/destination provider/account/region.
- Data class and environment.
- Shared vs. dedicated.
- Data size, write rate, concurrency.
- Team/owner and support tier.
- Approval path: self-service, approved, assisted.
- Schema/mapping version.
- Cutover mode and recovery outcome.

Never average durations across all migrations: moving a few GB of objects bears no resemblance to migrating multi-TB live databases.

### 25.3. Parallel Guardrails

- Zero migrations without data-owner or destination approvals.
- Zero unauthorized exports or public staging.
- Zero cutovers before mandatory validation passes.
- Zero skipped failed records when policy mandates full transfers.
- Zero source deletions while dependencies or retention holds persist.
- Zero declared handovers before receiving owners accept.
- Zero temporary credentials/resources outliving expiration.
- Zero dual-writes lacking conflict/idempotency strategies.
- Zero cutovers while CDC lag breaches thresholds.
- Never count operation accepted as completed.

## 26. TCO and Data Transfer Costs

### 26.1. Cost Components

| Category | Examples |
| --- | --- |
| Transfer | Egress, networking, API requests |
| Compute | Export workers, CDC, transforms, validation |
| Storage | Staging, target, duplicate copies, snapshots |
| Security | KMS, secrets, private endpoints, audits |
| Downtime | Lost throughput, delayed releases, business impact |
| Dual-run | Source and target running concurrently |
| Operations | DBA/SRE time, change management, support |
| Validation | Checksums, reconciliation, test environments |
| Cleanup | Source retirement, residual backups, temporary resources |
| Risk reserve | Buffer for retries, resyncs, rollbacks, or forward-fixes |

### 26.2. Illustrative Calculation

Suppose transferring 4 TiB of object data:

- Hypothetical egress + request fees: 45 currency units.
- Transfer workers/compute: 18 units.
- Staging storage for 2 days: 7 units.
- Validation and testing: 12 units.
- Dual-run across cutover window: 30 units.
- Cleanup/retained-copy review: 8 units.

Hypothetical direct cost total:

\[
45+18+7+12+30+8=120\ \text{currency units}
\]

This excludes engineering labor, downtime/business impact, and ongoing target run costs. Never call it full TCO until those are accounted for.

### 26.3. Time and Budget Buffers

Plans should include:
- Baseline duration.
- Measured throughput.
- Retry/resync buffer.
- CDC lag catch-up.
- Validation window.
- Cutover window.
- Dual-run expiry.
- Temporary resource expiry.
- Budget alerts/stop thresholds.

Never let a migration run unchecked if target capacity or egress spend blows past forecasts.

## 27. Case Study: Moving Shared PostgreSQL to Dedicated Production

**Hypothetical context:** Sao Bien Company has 12 app teams using a shared PostgreSQL cluster for dev/test and legacy production workloads. Team-orders wants to move `orders` to dedicated managed PostgreSQL for isolated capacity, backups, and maintenance contracts.

Source:
- Shared instance `db-shared-01`.
- Database `orders`, schema v27.
- Consumers: `order-api`, `billing-worker`, and `reporting-job`.
- A CDC stream consumed by analytics.
- Shared instance backup policy captures snapshots, yet per-tenant restores require an assisted path.

Destination:
- Dedicated instance `db-orders-prod-02`.
- Target engine verified compatible.
- Private network, workload identity, TLS, and production backup policy.
- Cost center `team-orders`.

### 27.1. Preflight and Approvals

- Source data owner confirms `orders` database scope.
- Destination owner confirms region/account and offering.
- Security reviews access and keys.
- DBA assesses engine, extensions, schemas, sizes, and replication.
- Application owners confirm drivers/clients.
- `reporting-job` owner confirms execution schedule.
- Data owner approves validation invariants and cutover impact.
- Change owner locks maintenance window and rollback/forward plans.

### 27.2. Strategy

Select **initial snapshot + CDC** to minimize downtime:

1. Provision dedicated target and configure access/monitoring/backups.
2. Snapshot/initial-copy `orders` database.
3. Start CDC from a verified checkpoint.
4. Monitor lag, errors, and target apply.
5. Run per-table/partition validation.
6. Rehearse cutover in staging.
7. Freeze source writes during the change window.
8. Apply final changes and verify.
9. Approve cutover; switch bindings/endpoints.
10. Run app smoke tests and billing/reporting reconciliation.
11. Monitor through rollback window.
12. Hand over operations, then decommission source DB per retention.

### 27.3. Failure Scenario

Mid-CDC, an unmapped source schema change deploys. Several changes quarantine and lag rises.

Actions:
- Pause cutover.
- Keep source authoritative.
- Identify schema/mapping versions.
- Approve mapping updates if scope/transforms shifted.
- Reprocess quarantined changes from checkpoint.
- Re-run validation.
- Never skip failing records just to hit a maintenance window deadline.

### 27.4. Post-Cutover

- Target is authoritative.
- Source switches read-only for an approved duration.
- Reporting job and analytics consumer confirmed healthy.
- Alerts, backup/restore, billing, and on-call shift to the receiving team.
- Source retained snapshot/database follows policy.
- Temporary CDC resources/credentials are revoked.
- Migration audits and handover sign-offs archived.

## 28. Anti-Patterns in Migrations and Data Transfers

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Copy first, seek approval later | Data already left boundaries unauthorized | Require approval before reading/transferring |
| Letting clients self-declare data class | Bypasses policy | Server-side classification lookup |
| Checking row counts only | Missed corruption or skew | Checksums, invariants, referential integrity |
| Uncontrolled timestamp-based deltas | Skips commits due to clocks/ordering | CDC/checkpoint semantics |
| App dual-writing two DBs with separate requests | Divergence and duplicates | Outbox/CDC/idempotency/reconciliation |
| Cutting over while CDC lag stays high | Drops recent changes | Catch-up thresholds and final freeze |
| Treating provider 202 as copy complete | Operation still running | Durable status and verified terminal state |
| Reusing one admin credential across all steps | Broad blast radius, poor audits | Scoped identities, separation of duties |
| Copying production data down to dev | Data leaks | Masking/approved recovery environments |
| Omitting scheduled jobs from inventory | Legacy consumers break quietly | Dependency discovery and owner checks |
| Copying current object versions without old versions | Loses history/recovery | Explicit version/retention scope |
| Copying queue offsets as raw integers | Consumers read wrong positions | Map by event IDs/checkpoints |
| Ignoring DLQs | Broken messages dropped or mis-replayed | DLQ owners, replay plans, audits |
| Warming caches by dumping whole sources | Overloads source databases | Throttling, prioritization, backpressure |
| Ignoring DB sequences/identities | Duplicate key errors post-import | Verify and advance sequence state |
| Deleting source immediately post-cutover | No recovery path if cutover fails | Rollback windows/retention policies |
| Rolling back via DNS after target took writes | Data loss | Reverse sync or forward recovery |
| Deleting source right when target turns green | Breaks lingering dependencies/holds | Separate decommission approval |
| Handing over only via catalog owner tag | Alerts/keys/billing stuck on old team | Acceptance checklist and verification |
| Staging exports lacking TTLs | Sensitive data lingers | Expiry, encryption, cleanup |
| Ignoring key lifecycles | Backups/targets unreadable | Key access/rotation validation |
| Unbounded transfer parallelism | Noisy neighbors and outages | Rate limits, concurrency quotas |
| Measuring only bytes transferred | Unknown data correctness | Validation and business outcomes |
| Omitting mapping versions | Unreproducible results | Versioned mappings/checkpoints |
| Resuming by restarting from zero | Duplicates and high costs | Durable checkpoints/idempotency |
| Equating transfer success with accepted ownership | Nobody owns support | Receiving-owner sign-off |
| Deleting source data solely on requester ask | Violates retention/holds | Data-owner/deletion approvals |
| Skipping residual cost reconciliation | Backups/staging keep billing | Resource/copy inventory |
| Approvals unbound to plan versions | Scope mutates post-approval | Approved plan hashes/versions |

## 29. Practice Exercise: Migrating Database, Event, and Object Data with Approvals

**Hypothetical context:** A company has 15 application teams. Its IDP supports shared PostgreSQL, dedicated PostgreSQL, a shared event broker, private object storage, workload identities, a secret manager, a service catalog, auditing, and self-service APIs. One team wants to separate data off the shared platform into a business-unit-managed account.

Needs:
- `orders` database: 900 GiB with variable write rates.
- An event stream with 45-day retention and 6 consumers.
- `invoices` bucket: 2.5 million objects, versioning, and retention policies.
- A nightly batch job.
- Source owner wants a 14-day read-only source hold post-cutover.
- Destination owner has not yet confirmed key policies or backup/restore support.
- Data owner mandates validation prior to traffic cutover.
- Application team proposes dual-write to minimize downtime.

In the pilot, there are 80 independent migration requests:
- 60 fall within offering/policy scope.
- 45 submit via the IDP.
- 36 achieve verified completion without operator intervention.
- 9 remain incomplete: 3 missing approvals, 2 mapping errors, 2 high CDC lag, 1 key access, 1 validation mismatch.
- 20 are out of scope because the destination is not yet approved.

### 29.1. Tasks

1. Distinguish data transfer, migration, replication, CDC, restore, cutover, and ownership handover.
2. Build an inventory covering database, event stream, bucket, batch job, and consumers.
3. Identify data owner, source owner, destination owner, and approval gates.
4. Evaluate the dual-write proposal; detail divergence cases and alternatives.
5. Select a migration strategy for the 900 GiB database and estimate transfer times/throughput needs.
6. Design CDC checkpoints, lag thresholds, retries, and quarantines.
7. Build a mapping/schema compatibility plan.
8. Propose an event stream migration covering offsets, replay windows, and 6 consumers.
9. Design object transfer covering versions, metadata, retention, checksums, and delete markers.
10. Build a validation matrix covering counts, checksums, business invariants, and negative access tests.
11. Write the state machine and request/approval/status APIs.
12. Define cutover freeze, final deltas, write authority, and rollback criteria.
13. State conditions to decommission the source after 14 days read-only.
14. Draft the receiving handover package and RACI.
15. Calculate coverage, adoption, self-service completion among starts, in-scope completion, and overall completion.
16. Propose metrics, budget controls, and residual-resource alerts.
17. Explain why migration cannot start while the destination owner has not confirmed key policies and backup support.

### 29.2. Calculation Hints

\[
Coverage=\frac{60}{80}=75\%
\]

\[
Adoption_{\text{scope}}=\frac{45}{60}=75\%
\]

\[
Completion_{\text{IDP starts}}=\frac{36}{45}=80\%
\]

\[
SelfService_{\text{scope}}=\frac{36}{60}=60\%
\]

\[
SelfService_{\text{overall}}=\frac{36}{80}=45\%
\]

Three requests missing approvals are valid blocks if mandatory approvals were absent. Two high CDC lag and two mapping errors are technical/plan issues needing remediation. Never merge all cases into a single technical failure rate.

### 29.3. Solution Hints

- **Unapproved destination:** do not transfer real data yet; confirm region/account, keys, backups, retention, and owners first.
- **Database:** full snapshot + CDC fits if source/target support it and schema shifts are governed; freeze/catch up before cutover.
- **Dual-write:** avoid creating two sources of truth unless backed by outbox/idempotency/consistency strategies.
- **Event stream:** inventory all 6 consumers, offsets, schema versions, 45-day retention, DLQs, and replay semantics.
- **Objects:** copy versions/metadata/retention per scope, check checksums and permissions; never copy current objects alone.
- **Validation:** data owner signs off on results and business invariants pre-cutover.
- **14-day source retention:** enforce read-only, verify zero lingering consumers/writers, preserve backups/holds, and schedule separate decommissioning.
- **Handover:** destination owner takes over IAM, alerts, runbooks, backup/restore, costs, and on-call before marking transferred.

## 30. Checklist Before Starting and Closing a Migration

| Question | Required Evidence |
| --- | --- |
| Are source and destination defined? | Resource IDs, account/region, scope |
| Are data owner and purpose clear? | Ownership and business justification |
| Were classification/residency checked? | Policy decision |
| Is the destination eligible? | Offering, keys, backups, network, support |
| Are approvals bound to plan version? | Actor, approvers, timestamps, scope |
| Are source/destination inventories complete? | Schemas, volumes, consumers, dependencies |
| Were mappings/versions reviewed? | Contracts, transformation tests |
| Is the consistency model explicit? | Source of truth, CDC/watermarks, ordering |
| Is the strategy suitable? | Offline/snapshot/CDC/replication/batch |
| Were throughput and capacity measured? | Load tests, quotas, rate limits |
| Is the transfer route secure? | TLS/private network, encryption |
| Does temporary data have a TTL? | Staging policies and cleanup owner |
| Are credentials scoped and expiring? | Migration identity, secret refs |
| Are backups/recovery ready? | Restore evidence and rollback assumptions |
| Are validation criteria concrete? | Counts, checksums, invariants, access tests |
| Can batches/checkpoints resume? | Durable state, idempotency |
| Does CDC/replication lag have thresholds? | Monitoring and cutover gates |
| Were queue/stream semantics checked? | Offsets, DLQs, ordering, replay |
| Are object versions/metadata in scope? | Inventory, retention, checksums |
| Are cutover windows and freeze plans ready? | Change approvals, communications |
| Is write authority clear at every stage? | Source/target state |
| Is rollback genuinely feasible? | Reverse sync or forward-recovery decision |
| Did the owner validate the data? | Signed validation report |
| Did the receiving owner accept handover? | Formal handover acceptance |
| Were IAM/alerts/keys/billing transferred? | Post-handover verification |
| Is source decommission separately approved? | Dependency, retention, hold reviews |
| Were residual copies inventoried? | Backups, exports, versions, staging |
| Were temporary permissions revoked? | IAM audits |
| Were costs reconciled? | Egress, dual-run, backups, residuals |
| Is audit evidence complete? | Requests, approvals, operations, validation |
| Was a post-migration review held? | Lessons, incidents, follow-up owners |

## 31. Key Takeaways

- **Migration is an approved journey**, not just copying bytes from source to destination. Require a valid purpose, owners, eligible destination, data scope, and authorization before transferring.
- Distinguish data migration, data transfer, replication, CDC, restore, cutover, archival, ownership transfer, and decommissioning.
- Strong plans cover source/target, schema mappings, consistency, downtime, RPO/RTO, capacity, cost, validation, rollback/forward recovery, and handover.
- Pick offline, snapshot, bulk-plus-delta, CDC, replication, dual-write, or replay based on semantics and workloads; **no method guarantees zero data loss by itself**.
- Databases demand attention to transactions/schemas/sequences/constraints; caches need key/TTL/warm-up plans; queues/streams require messages, offsets, ordering, DLQs, and idempotency; object storage needs versions, metadata, retention, and checksums.
- Approvals must bind to **plan versions and data scopes**. Changing destination, purpose, data class, mappings, or permissions triggers re-approval.
- Validation goes beyond row counts or bytes copied; confirm completeness, accuracy, consistency, referential integrity, ordering, permissions, and business invariants.
- **Cutover shifts write authority**; define the source of truth per stage, final deltas, write freezes, rollback triggers, and when only forward recovery stays safe.
- Ownership transfer requires receiving owners accepting runbooks, alerts, IAM, backups/restores, support, and costs. Flipping a team tag is not handover.
- Sources decommission only after validation, cutover, handover, dependency checks, retention/holds, and dedicated approval.
- Migrations need checkpoints, idempotency, retries/reconciliation, and partial states to avoid duplicates, dropped records, or false successes.
- Measure time to verified target, data discrepancies, lag, downtime, approval lead time, manual toil, cost variance, and residual resources.
- A mature IDP offers golden paths letting developers **plan, seek approval, move data, validate, cut over, and hand over** with clear permissions and proof.

**Self-check question:** A database copy finished with matching row counts, yet CDC still lags, the destination owner has not accepted backup/restore responsibility, and a scheduled job was never inventoried. Which migration state should you maintain, what extra evidence/approvals are required, and what conditions must pass before permitting cutover?
