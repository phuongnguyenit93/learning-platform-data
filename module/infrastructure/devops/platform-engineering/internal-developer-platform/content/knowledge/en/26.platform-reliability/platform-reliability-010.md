# Rehearsing Recovery and Reconciling Actual Resources After an Incident

An Internal Developer Platform (IDP) can provision and manage many resource types: services, environments, clusters, namespaces, databases, queues, secrets, certificates, network rules, deployment pipelines, and self-service workflows. When a severe incident strikes, the platform team must restore the control plane, management data, workers, queues, identity integrations, and dependent services. Once systems come back online, state in the IDP database may differ from actual resources in the cloud or Kubernetes. Some resources may have been created successfully right before a worker lost connectivity; others may have been deleted manually; an operation may have executed twice; controllers may keep reconciling from stale state.

Therefore, recovery does not end the moment the portal opens or an API returns success. The platform must prove critical components recovered within objectives, establish the real state of resources, and bring inventory back into controlled consistency. Recovery rehearsals validate runbooks, backups, dependencies, and coordination before real incidents happen. Post-incident resource reconciliation uncovers gaps between desired state, IDP-recorded state, and provider-enforced state.

In DEVOPS_INTERNAL_DEVELOPER_PLATFORM, these two capabilities belong in one cohesive workflow: planning drills by failure scenario; restoring data and components in dependency order; verifying RTO/RPO and functionality; freezing operations that risk further divergence; discovering actual resources; classifying drift; selecting risk-aligned remediation; and finally updating inventories, audits, and lessons learned. This process must preserve resource ownership and avoid hastily deleting or recreating resources while state remains unclear.

## 1. Distinguishing Recovery, Restore, Failover, and Reconciliation

These concepts relate to one another yet solve distinct problems.

| Concept | Goal | Example |
|---|---|---|
| Backup | Create copies usable to restore data | Backing up catalog database and object storage |
| Restore | Bring data or components back to a recovery point | Restoring control-plane database from backup |
| Failover | Shift operations to a standby component or region | Switching APIs and workers to a backup region |
| Disaster recovery (DR) | Restore services after a major incident per plan | Rebuilding control plane and dependencies in another region |
| Reconciliation | Compare state sources and resolve discrepancies | Checking inventory records against cloud APIs |
| Failback | Return operations to primary site/region after stabilization | Moving control plane from DR region back to primary |
| Recovery validation | Prove data, functionality, and recovery targets hold | Testing requests, provisioning, audits, and resource ownership |

A restore may succeed while services still fail due to missing identity providers, DNS, secrets, or queues. Failover may route traffic to a standby region while data there lags behind. Reconciliation may spot resources existing outside the inventory without automatically deciding whether they should be deleted.

### 1.1. Two Questions to Answer

- **Did recovery work?** Have the control plane and dependencies restored required functions within RTO/RPO bounds?
- **Does current infrastructure match the inventory?** Which actual resources exist, who owns them, what state are they in, and which discrepancies need resolution?

Both questions must be verified separately and linked with evidence. A green dashboard does not prove every resource was reconciled; a matching inventory does not prove developers can provision new resources.

## 2. Recovery Scope of an IDP

An IDP spans many layers. DR plans must specify which components are critical, which are rebuildable, and which must restore from authoritative data.

| Layer | Components | Recovery questions |
|---|---|---|
| User interface | Portal, CLI endpoints, documentation | Can developers view statuses and guidance? |
| API/control plane | API gateway, backends, policy services | Are new requests authenticated and processed properly? |
| Identity | SSO, identity federation, workload identities | Can users and workers authenticate? |
| Metadata | Service catalog, ownership, dependency graphs | Do we know who owns each service and resource? |
| Workflow | Orchestrators, state machines, schedulers | Can in-flight operations resume safely? |
| Messaging | Queues, event buses, dead-letter queues | Are events preserved and handled safely regarding effects? |
| Workers | Provisioning, deployment, cleanup workers | Can actions execute with proper scope and idempotency? |
| Provider integrations | Cloud APIs, Kubernetes APIs, database adapters | Can resources be reached and verified? |
| Secrets and keys | Secret managers, KMS, certificates | Can decryption work and valid credentials issue? |
| Observability | Metrics, logs, traces, audits | Can operations be monitored and proved? |
| Artifacts | Templates, modules, images, policy bundles | Can identical approved versions be reproduced? |
| Governance | Policies, approvals, quotas, budgets | Are access and resource decisions still accurate? |

### 2.1. Classifying Data by Reconstructibility

- **Authoritative state:** data defining owners, requests, approvals, resource mappings, policy versions, and lifecycles. Needs consistent backups and restores.
- **Derived state:** caches, search indexes, dashboard aggregates. Rebuildable from authoritative sources, yet requires knowing rebuild time and steps.
- **Ephemeral state:** temporary sessions, TTL locks, token caches. Regenerable or expirable, yet needs safe handling post-restore.
- **Execution state:** operations, checkpoints, retry counters, provider request IDs. Must recover accurately enough to avoid repeating side effects or dropping in-flight operations.
- **Evidence state:** audit events, approval histories, deployment evidence, incident records. Needs integrity and policy-compliant retention.
- **External state:** resources managed by clouds, Kubernetes, or external systems. Never assume a database restore restores external resources.

Do not force every data class into one backup policy. Catalogs and audits demand high durability; caches can rebuild; operation state requires checkpoints and reconciliation; secrets need dedicated procedures with strict key custody.

## 3. RTO, RPO, and Recovery Criteria

Recovery Time Objective (RTO) is the maximum acceptable duration to restore a capability. Recovery Point Objective (RPO) is the maximum acceptable data loss in time. Each capability needs tailored targets because criticality and dependencies differ.

Illustrative examples:

| Capability | Reference RTO | Reference RPO | Verification |
|---|---:|---:|---|
| Identity and access gateway | 1 hour | 15 minutes | Login, token issuance, and authorization |
| Catalog and ownership metadata | 2 hours | 15 minutes | Service/resource lookups and owner mappings |
| Provisioning API | 2 hours | 15 minutes | Request submission and status responses |
| Workflow execution state | 1 hour | 5 minutes | Resuming operations without duplicate side effects |
| Audit records | 4 hours | 0–5 minutes per requirement | Querying evidence and verifying integrity |
| Metrics/log dashboards | 8 hours | 1 hour | Fresh telemetry and required history |
| Documentation portal | 24 hours | 24 hours | Runbooks and migration guides accessible |

Numbers merely illustrate tiering. Organizations must select targets based on business impact, contractual requirements, costs, and technical capabilities.

### 3.1. Do Not Measure RTO by When Servers Boot

Define when a capability is genuinely ready. For a provisioning API, readiness might mean users authenticate, submit requests, policies evaluate, workers claim jobs, and provider adapters execute a safe probe operation. For the catalog, verify services, owners, and dependency metadata together.

### 3.2. Calculate RPO per Data Type

A database backup may hit RPO while queue events remain unpreserved. Object storage, database transaction logs, queue offsets, and audit streams can land on different recovery points. Recovery plans must state which source is authoritative and how misaligned timestamps are handled.

### 3.3. Success Criteria

A DR exercise PASSES only with evidence for:
- Actual recovery time and recovery point achieved.
- Data integrity and readability.
- Identity, policies, and authorization.
- Zero lost or duplicated workflow operations.
- Provider connectivity and resource discovery.
- Audit continuity.
- Critical developer journeys.
- Inventory reconciliation and discrepancy handling.
- Assigned owners for every open exception.

## 4. Scenarios Exercises Should Cover

Never rehearse only database restores. IDPs face many distinct incident types.

| Scenario | Assumed impact | Capabilities tested |
|---|---|---|
| Primary region loss | APIs, workers, and DB unreachable | Regional failover and dependency bootstrap |
| Database corruption | Catalog or operation state corrupted | PITR, consistency validation, and recovery points |
| Accidental resource deletion | Actual resource gone while inventory lists it | Detection, owner confirmation, and recreate/restore |
| Worker outage | Mid-flight jobs or queue backlogs | Checkpoints, lease expiry, retries, and idempotency |
| Queue event loss or replay | Missed or reprocessed operations | Event reconciliation and duplicate suppression |
| Credential compromise | Secrets or tokens need revocation | Key rotation, identity containment, and recovery access |
| Cloud API outage | Cannot read or create resources | Degraded mode, retries, and operation states |
| Control plane restored from old backup | Inventory and cloud state diverge | Actual-state discovery and drift classification |
| Controller split-brain | Two controllers reconcile simultaneously | Leader fencing and single-writer guarantees |
| Audit pipeline outage | Delayed or missing evidence | Durable buffers and audit gap reconciliation |
| KMS/secret manager outage | Cannot decrypt backups or workload secrets | Key recovery and controlled access |
| Human error | Manual changes outside workflows | Drift discovery, attribution, and source-of-truth updates |

Scenarios need explicit assumptions, scope, start conditions, coordinators, safety limits, stop criteria, and expected evidence. Never inject real production faults without approvals, blast-radius caps, and clear rollback plans.

## 5. Levels of Recovery Exercises

Progressively increase realism and scope.

### 5.1. Tabletop Exercises

Operations teams walk through a hypothetical scenario, assign roles, review runbooks, and make decisions. This level tests ownership, escalation, communications, and procedural gaps.

### 5.2. Component Restore Tests

Restore an individual component in isolation, such as the catalog database or object store. Verify backups, restore commands, schemas, permissions, and data integrity.

### 5.3. Service Recovery Tests

Restore an end-to-end capability—like catalog lookups or provisioning workflows—in a DR environment. Verify dependencies, identity, queues, and provider adapters.

### 5.4. Regional Failover Exercises

Shift partial or full traffic to a standby region. Test DNS, certificates, networking, identity, data replication, and controller ownership.

### 5.5. Full Recovery Rehearsals

Simulate complete loss of the primary site or control plane, rebuild per runbook, verify capabilities, execute reconciliation, and rehearse failback if in scope.

### 5.6. Cyber Recovery Exercises

Assume backups or credentials may be compromised. Test immutable backups, clean-room restores, malware scanning, key rotation, trusted artifact provenance, and emergency access.

Not every drill needs a full recovery. Frequent tabletops validate procedures; periodic restore tests prove backups work; less frequent full rehearsals validate real integration and coordination.

## 6. Designing a Verifiable DR Exercise

An exercise needs a charter or manifest defining scope and evidence.

### 6.1. Exercise Charter

Specify:
- Exercise ID and execution date.
- Scenario and assumptions.
- In-scope capabilities/services.
- Environment and region.
- Target RTO/RPO.
- Selected recovery point.
- Coordinator and incident commander.
- Technical leads and resource owners.
- Safety boundaries and forbidden actions.
- Entry criteria and exit criteria.
- Communication channels.
- Evidence storage location and retention.
- Cleanup and reset plans.

### 6.2. Entry Criteria

Before starting:
- Latest backups are verified with checksums/manifests.
- Restore environment has required quotas and networking.
- Secret/key recovery has been rehearsed per procedure.
- Participants know scope and authority boundaries.
- Production protection and alert suppression are safely configured.
- Pre-exercise baseline inventory captured.
- Snapshots or markers exist to distinguish real resources from exercise resources.
- Provider test accounts/projects prepared where possible.

### 6.3. Exit Criteria

An exercise concludes when:
- Capabilities pass functional checks.
- Actual RTO/RPO are measured and documented.
- Actual resources have been discovered.
- Drift has been classified.
- No unresolved exercise operations remain.
- Temporary credentials and test resources are cleaned up.
- Owners sign off on outcomes.
- Findings have severity, owners, and deadlines.
- Runbooks and recovery artifacts are updated.

### 6.4. Example Exercise Manifest

~~~yaml
apiVersion: platform.example.internal/v1
kind: RecoveryExercise
metadata:
  id: idp-control-plane-restore-2026q4
  owner: platform-reliability
spec:
  scenario: restore-control-plane-after-region-loss
  scope:
    capabilities:
      - identity-integration
      - service-catalog
      - provisioning-api
      - workflow-engine
      - resource-inventory
    environment: dr-test
  objectives:
    rtoMinutes: 120
    rpoMinutes: 15
  safety:
    productionWrites: false
    isolatedProviderProject: true
    requireResourceTag: recovery-exercise
  evidence:
    requireRestoreLog: true
    requireFunctionalChecks: true
    requireInventoryReconciliation: true
  exit:
    requireOwnerSignoff: true
    requireOpenFindingsAssigned: true
~~~

Schemas and field names are illustrative. Real exercise manifests must be validated before driving automation.

## 7. Preparing Backups and Recovery Artifacts

Backups are useful only when restorable using valid keys, schemas, artifacts, and instructions.

### 7.1. Database Backups

Define:
- Full/incremental backups and transaction logs.
- Backup frequency and retention.
- PITR windows.
- Cross-region/cross-account copies.
- Encryption keys and key recovery.
- Restore consistency and schema versions.
- Backup verification and checksums.
- Access permissions isolated from production admins.

### 7.2. Object Storage and Artifacts

Ensure:
- Versioning and object locks where appropriate.
- Replication status and lag.
- Lifecycle policies and retention.
- Artifact manifests.
- Digests/checksums.
- Encryption metadata.
- Provenance and signatures.
- Relationships between template versions, module versions, and deployment records.

### 7.3. Configurations and Policies

Recovery also needs configs to stand up services:
- Infrastructure as Code.
- Policy bundles and versions.
- Deployment manifests.
- Network rules.
- DNS records.
- Identity mappings.
- Feature flags required for recovery.
- Controller configurations.
- Provider adapter configurations.

Never restore an old policy bundle and let it grant broader access than current policies. Check policy versions, hard guardrails, identity state, and security changes made after the recovery point.

### 7.4. Key and Secret Backups

Encrypted backups are unusable if keys cannot be recovered. Key recovery demands strict custody, dual control, access audits, and periodic tests. Never print plaintext secrets into exercise logs or manifests.

## 8. Restoring in Dependency Order

Starting every service simultaneously creates race conditions: workers execute before identity is ready, controllers reconcile before inventories restore, or notifications fire with incomplete ownership mappings.

A reference order:

1. Networking, DNS, and time synchronization.
2. KMS, key services, and secret recovery.
3. Identity provider integration and access gateways.
4. Authoritative databases and object storage.
5. Schema migrations and integrity checks.
6. Policy service and signed policy bundles.
7. Service catalog, ownership, and dependency metadata.
8. Queues, event buses, and schedulers in controlled mode.
9. Workflow engine and operation state.
10. Provider adapters and resource discovery.
11. Workers/controllers by group, starting in read-only or paused mode.
12. APIs and portal.
13. Notifications, dashboards, and secondary integrations.
14. Gradually open write paths after verification.

Actual order depends on architecture. For example, KMS may be needed before database restores; identity may use independent bootstrap credentials; queues may restore metadata without consuming until workers are ready.

### 8.1. Restoring Workers in Paused Mode

Post-restore, never let all workers immediately process backlogs. First:
- Disable or cap consumers.
- Inspect operation states and queue offsets.
- Identify jobs completed at providers yet un-updated in the DB.
- Reconcile operations using provider request IDs.
- Separate retry-safe from non-idempotent operations.
- Resume in batches only with evidence.

### 8.2. Restoring Controllers

Controllers reconcile actual state toward desired state. If restored desired state is older than live resources, controllers may accidentally delete or downgrade resources. Keep controllers in observe-only mode or pause mutations until inventories reconcile.

## 9. Verifying Data Post-Restore

A backup restore job reporting success only confirms the mechanical copy finished. Verify data readability, relational validity, and exact recovery point alignment.

### 9.1. Integrity Checks

- Database consistency checks.
- Foreign keys and referential integrity.
- Row/record counts across key tables.
- Sequence/identity values.
- Index validity.
- Object counts and checksums.
- Event offsets and queue metadata.
- Schema versions and migration histories.
- Audit sequences and hash chains where present.
- Timestamps and clock skew.

### 9.2. Semantic Checks

A catalog database may be structurally intact yet miss owner mappings. Semantic checks verify:
- Every service has a valid owner.
- Every resource mapping points to the right provider identity.
- Every request holds a valid state.
- Approvals match the right request revisions.
- Operation checkpoints do not lag behind completed provider operations.
- Dependency graphs contain no dangling references.
- Referenced policy versions are retrievable.
- Resource lifecycle states contain no contradictions.

### 9.3. Reconciling Recovery Points

Record backup IDs, transaction timestamps, queue offsets, and replication lag. If sources restored to differing timestamps, flag potential missing or duplicated windows. Never declare RPO met solely from the database backup timestamp.

## 10. Three State Sources to Reconcile

To understand drift, separate three states:

- **Desired state:** state declared in repositories, the catalog, or approved requests.
- **Recorded state:** state the IDP stores in its databases and inventories.
- **Observed state:** state read directly from providers, Kubernetes, or external systems.

Add **operation history** to understand why resources were created, modified, or deleted. Operation history is evidence of actions, not a substitute for observed state.

~~~mermaid
flowchart TD
    DES[Desired state<br/>Repository, catalog, approved request] --> COMP[Reconciliation engine]
    REC[Recorded state<br/>IDP database and inventory] --> COMP
    OBS[Observed state<br/>Cloud, Kubernetes, provider APIs] --> COMP
    HIST[Operation history<br/>Request, job, audit, provider IDs] --> COMP
    COMP --> CLASS[Classify drift and confidence]
    CLASS -->|Expected| ACCEPT[Update observed metadata]
    CLASS -->|Unknown or risky| REVIEW[Owner review / hold]
    CLASS -->|Approved safe action| PLAN[Create remediation plan]
    PLAN --> GATE[Policy, approval and preconditions]
    GATE --> EXEC[Execute idempotent action]
    EXEC --> VERIFY[Read back actual state]
    VERIFY --> INV[Update inventory and evidence]
~~~

### 10.1. Do Not Treat One Source as Always Right

A repository holds desired config, yet a resource may have been legitimately altered during an incident change. The IDP database may be stale post-outage. A provider API may return eventually consistent or metadata-incomplete responses. Define source authority per field type.

Examples:
- Owner and service relationships come from the approved service catalog.
- Provider resource IDs and runtime statuses come from providers.
- Desired configurations come from version-controlled manifests or approved requests.
- Operation outcomes reconcile against provider operation IDs and audits.
- Billing costs come from billing exports, never inferred from the catalog.

### 10.2. Freshness and Confidence

Every observed record should record:
- Source.
- Last observed timestamp.
- Provider/resource version or ETag.
- Discovery method.
- API result/permission scope.
- Confidence or completeness.
- Error/stale reason if applicable.

Never treat resources as absent if API calls timed out, list permissions failed, or providers are experiencing eventual consistency. Keep Unknown separate from NotFound.

## 11. Post-Incident Resource Discovery

Post-restore, discovery fetches actual resources from providers and matches them to the inventory.

### 11.1. Discovery Scope

- Cloud accounts/projects/subscriptions.
- Regions and availability zones.
- Kubernetes clusters, namespaces, and objects.
- Databases, storage, queues, and networks.
- IAM roles, service accounts, and bindings.
- Secrets, certificates, and key metadata.
- Load balancers, DNS, and firewalls.
- Resources managed by provider adapters.
- Team-created external resources registered in the catalog.

### 11.2. Using Multiple Identifiers

Display names can change or collide. Prioritize:
- Provider-native immutable IDs.
- Account/project/region scope.
- Kubernetes UIDs and cluster identities.
- ARNs/resource URIs.
- Creation timestamps.
- Owner/service tags.
- External references recorded in operation logs.

Never match resources by name or a single tag alone. A replaced resource may keep the same name with a new ID; an older ID may be reused elsewhere.

### 11.3. Paginated and Rate-Limited Discovery

Provider APIs paginate, throttle, and exhibit eventual consistency. Discovery must:
- Track pagination tokens.
- Retry with backoff and jitter.
- Cap concurrency per provider.
- Track coverage by account/region/resource type.
- Separate permission denied from empty results.
- Run incremental discovery after full scans.
- Save cursors and timestamps.
- Reconcile resources changed mid-scan.

Never mark resources missing when an account or region scan remained incomplete.

## 12. Classifying Discrepancies Post-Recovery

Classify every discrepancy before attempting remediation.

| Discrepancy type | Description | Example |
|---|---|---|
| Missing resource | Inventory lists it yet provider cannot find it | Database was deleted |
| Untracked resource | Provider holds resource unknown to IDP | VM manually created during incident |
| Configuration drift | Resource exists yet config differs from desired | Public access enabled |
| Ownership drift | Owner/tag/service mapping outdated | Resource transferred teams |
| Duplicate resource | Multiple resources for one logical purpose | Worker retry spawned second database |
| Orphan resource | Resource lacks valid owner/dependencies | Load balancer left after service delete |
| Stale recorded state | Inventory holds outdated state | Operation stuck at Provisioning while provider Ready |
| Partial resource | Only part of workflow succeeded | Network created, database uncreated |
| Unknown | Missing data or inconclusive discovery | Provider timeout or permission denied |
| Expected transitional state | Temporary mismatch allowed during recovery | Replica catching up |

### 12.1. Missing Does Not Mean Recreate

A resource may fail to appear because:
- Discovery scanned the wrong account or region.
- Permissions were revoked.
- Provider APIs are eventually consistent.
- The resource was renamed or replaced.
- Ownership shifted.
- The resource was genuinely deleted.
- The IDP inventory points to the wrong provider ID.

Before recreating, verify scope, provider status, operation history, backups, and owners. Recreating databases or networks risks duplicates, data loss, or changed endpoints.

### 12.2. Untracked Does Not Mean Unauthorized

Resources may have been created during incidents under break-glass, by external automation, or by teams mitigating outages. Identify actor, purpose, approval, owner, and whether to import into the catalog.

### 12.3. Orphans Require Dependency Evaluation

An unmapped load balancer might still serve legacy traffic. An unattached disk might hold critical data. Never delete orphans solely due to age or missing tags.

## 13. Safe Reconciliation Workflow

Reconciliation should run as a checkpointed, audited state machine.

~~~mermaid
stateDiagram-v2
    [*] --> DiscoveryPending
    DiscoveryPending --> Discovering
    Discovering --> SnapshotRecorded
    SnapshotRecorded --> Comparing
    Comparing --> Classified
    Classified --> NeedsReview
    Classified --> RemediationPlanned
    NeedsReview --> RemediationPlanned
    NeedsReview --> AcceptedException
    RemediationPlanned --> AwaitingApproval
    AwaitingApproval --> Approved
    AwaitingApproval --> Rejected
    Approved --> Executing
    Executing --> Verifying
    Verifying --> Resolved
    Verifying --> NeedsReview
    AcceptedException --> Monitoring
    Resolved --> Monitoring
    Rejected --> Monitoring
    Monitoring --> [*]
~~~

Steps:

1. **Freeze risky writes:** restrict provisioning, deletions, and controller mutations while state is untrusted.
2. **Discover:** fetch observed resources per account/region and resource type.
3. **Snapshot:** store immutable discovery snapshots with timestamps and scope.
4. **Compare:** cross-check desired, recorded, observed, and operation history.
5. **Classify:** assign drift type, severity, confidence, and owner candidates.
6. **Review:** require owner confirmation for high-impact or ambiguous mismatches.
7. **Plan:** construct remediation actions, preconditions, approvals, and rollbacks.
8. **Execute:** run actions with idempotency, concurrency controls, and audits.
9. **Verify:** re-read provider state and confirm postconditions.
10. **Update inventory:** update recorded state only once observed outcomes are verified.
11. **Close:** store evidence, exceptions, or follow-up tasks.

### 13.1. Read-Only Before Mutation

Post-restore, run discovery and comparison in read-only mode first. Enable remediation only when:
- Coverage is sufficient.
- Provider identities are verified.
- Resource owners are known or unknown-owner workflows exist.
- Operation states are no longer ambiguous.
- Policies and approvals are satisfied.
- Recovery/compensation exists for those actions.

### 13.2. Draft Remediation Plans Before Execution

Plans must specify:
- Resource identity and owner.
- Drift type and evidence.
- Desired/observed values.
- Proposed action.
- Blast radius.
- Preconditions.
- Approvals.
- Idempotency key.
- Rollback or compensation.
- Verification query.
- Timeout and retry policy.

## 14. Safety During Reconciliation and Remediation

### 14.1. Idempotency

Remediations can retry after timeouts. Use stable operation IDs or idempotency keys so provider adapters tell whether actions already ran. Before creating resources, query by external references and check operation histories.

### 14.2. Optimistic Concurrency

If resources change between discovery and remediation, actions acting on old snapshots can overwrite legitimate edits. Use ETags, generations, resource versions, or equivalent preconditions. If versions mismatch, halt and re-compare.

### 14.3. Fencing and Single Writer

Post-failover, old controllers can remain active across network partitions. Use leader leases, fencing tokens, or monotonically increasing epochs so only the active authoritative controller can mutate state. Expired locks alone fail if old processes still hold credentials or connections.

### 14.4. Do Not Auto-Delete Resources Lacking Clear Owners

For orphans or untracked resources:
- Mark quarantine/needs-owner.
- Keep resources intact during investigation if safe.
- Identify actors and dependencies.
- Require owners to claim them or verify non-usage.
- Clean up only once policies, retention, and approvals permit.

### 14.5. Do Not Recreate Resources by Name

Names may already belong to new resources or carry dependent DNS/endpoints. Recreation impacts provider IDs, state migrations, secret updates, network validations, and consumer coordination.

### 14.6. Do Not Blindly Overwrite Desired State with Observed State

Observed configs may contain unauthorized drift. Importing them as desired state legitimizes drift. Decide which fields sync back from providers, which must be fixed via Git/config repositories, and which warrant exceptions.

## 15. Handling In-Flight Operations Post-Restore

This is a primary source of duplicates and orphans. Workflows may have sent provider requests yet lost connectivity before saving results.

### 15.1. Operation State to Preserve

- Request ID and revision.
- Operation ID and idempotency key.
- Provider request/job ID.
- Target resource ID if known.
- Worker identity and lease.
- Checkpoints.
- Start/update timestamps.
- Last known provider status.
- Retry counts and deadlines.
- Results/evidence.

### 15.2. Reconcile Operations Before Retrying

For each operation:
1. Read checkpoint and provider request ID.
2. Query provider operation status.
3. If succeeded, record resource ID and verify.
4. If still running, resume polling with backoff.
5. If confirmed failed and retry-safe, issue a new execution with the same idempotency identity per contract.
6. If indeterminate, transition to NeedsReconciliation.
7. Never spawn a new operation for the same logical request while the previous one remains unresolved.

### 15.3. Queue Replay

Queues may redeliver events post-restore. Consumers require:
- Deduplication keys.
- Inbox/processed-event stores.
- Ordering or sequence checks.
- Visibility timeouts and leases.
- Dead-letter queues.
- Replay windows.
- Event schema versions.
- Audits for skipped or reprocessed events.

Never assume queues deliver exactly-once side effects. Design consumers so effects are idempotent and provider state is verified.

## 16. Reconciliation per Resource Type

### 16.1. Compute and Kubernetes

Reconcile:
- Cluster identity and version.
- Namespaces, workload UIDs, and owner references.
- Replica counts and rollout statuses.
- Node pools and machine profiles.
- Services, ingresses, and load balancers.
- Persistent volumes and claims.
- Service accounts, role bindings, and network policies.

Kubernetes objects can be recreated with the same name yet a different UID. Inventories must track UIDs and generations. Before deleting orphans, verify owner references, finalizers, persistent volumes, and live traffic.

### 16.2. Databases and Storage

Reconcile:
- Provider resource IDs.
- Engines/versions and parameter groups.
- Encryption keys and network endpoints.
- Backup/PITR states.
- Replication/cluster roles.
- Database/schema identities.
- Storage sizes, attachments, and snapshots.
- Data classifications and owners.

Never recreate a database just because the catalog lost the instance. The database may have been promoted in a DR region or received a new provider ID.

### 16.3. Networking and DNS

Reconcile:
- VPCs/VNets, subnets, and routes.
- Security groups/firewalls.
- Load balancers, listeners, and targets.
- DNS records, TTLs, and zones.
- Private endpoints and peering.
- NATs, gateways, and egress policies.
- Certificate bindings.

Routes or DNS records may change urgently during failovers. Record temporary changes and review deadlines before reverting to baselines.

### 16.4. Identity, Secrets, and Certificates

Reconcile:
- User/service principals and workload identities.
- Roles, bindings, and trust relationships.
- Secret versions/references (never log secret values into inventory logs).
- Certificate serials, issuers, expirations, and bindings.
- KMS key states and policies.
- Active tokens/sessions.
- Rotated/revoked credentials.

After cyber incidents, audit lingering credentials and rotate per plan. Never restore old secrets merely to make resources match stale inventory records.

### 16.5. Queue and Event Resources

Reconcile:
- Queue/topic identities.
- Partitions/offsets or sequences.
- Consumer groups and subscriptions.
- Retention, DLQs, and retry policies.
- Replication statuses.
- Backlogs and oldest message ages.
- Event schema versions.

New queues may carry the same name without preserving old message histories. Verify resource identity and recovery semantics before updating the catalog.

## 17. Post-Incident Ownership and Attribution

Every resource needs an owner or explicit handling state. During incidents, resources may be created by on-call engineers, incident commanders, platform automation, or cloud operators.

Combine:
- Provider audit logs.
- IDP request/operation records.
- Change/incident tickets.
- Resource tags/labels.
- Service catalog records.
- Cloud account/project ownership.
- Identity and session histories.

If ownership cannot be determined, assign UnknownOwner and route to a triage queue. Never assign resources to a team solely because the resource name contains a service name. Ownership must be confirmed by service owners or designated authorities.

### 17.1. Break-Glass-Created Resources

Emergency resources may be valid yet lack catalog entries. Ensure you:
- Link incident IDs and actors.
- Confirm resource purpose and owners.
- Import metadata into the catalog.
- Move enduring configurations back into sources of truth.
- Classify as temporary or long-lived.
- Set expirations and cleanup plans if temporary.
- Review security, costs, and dependencies.

### 17.2. Post-Recovery Handover

When platform teams hand operations back to service teams, document which resources were restored, which carry exceptions, which actions remain pending, and who monitors them. Never close an incident while critical resource ownership stays unresolved.

## 18. Integrating Inventory Reconciliation with the Service Catalog

The service catalog is where developers and operators view ownership, dependencies, and lifecycles. Post-recovery, the catalog should expose both recorded state and observed state.

A resource entry can track:
- Logical resource ID.
- Provider resource ID.
- Resource type and scope.
- Service/team owner.
- Environment and criticality.
- Desired profile/version.
- Observed state and last observed time.
- Recorded state and last updated time.
- Reconciliation status.
- Drift finding IDs.
- Operation/incident references.
- Exceptions and expirations.
- Source of truth per attribute.

Never replace the entire catalog from a single discovery snapshot. Update per resource and field post-verification, preserving audits of before/after values and data sources.

## 19. Observability and Evidence During Exercises

Exercises need telemetry to measure progress and spot bottlenecks.

### 19.1. Recovery Timeline

Record milestones:
- Incident/exercise declared.
- Recovery decision made.
- Backup selected.
- Restore started/completed.
- Identity available.
- Databases validated.
- Queues paused/resumed.
- Workers resumed.
- First passing functional check.
- Inventory discovery completed.
- Drift classification completed.
- Remediation completed.
- Service owner sign-off.
- Normal operations resumed.

Compute actual RTO and per-step durations. Track approval waits or provider throttling separately to reveal bottlenecks.

### 19.2. Metrics

| Metric | Meaning |
|---|---|
| Restore duration | Time to restore each component |
| Achieved RTO/RPO | Actual results vs. targets |
| Backup verification success | Ratio of backups restorable and passing validation |
| Functional recovery pass rate | Ratio of capability checks passing |
| Recovery dependency wait | Wait time on dependencies |
| Operation reconciliation backlog | Count of unresolved operations |
| Discovery coverage | Ratio of accounts/regions/resource types scanned |
| Unknown resource count | Resources lacking confirmed owners or purposes |
| Drift count by severity | Discrepancies grouped by severity |
| Duplicate/orphan count | Duplicate or orphaned resources |
| Remediation success rate | Ratio of actions verified successful |
| Reconciliation duration | Time from discovery start to stable inventory |
| Audit completeness | Ratio of operations linked to evidence |
| Controller fencing violations | Attempts by old controllers to mutate state |
| Post-recovery incident rate | Incidents arising after reopening operations |

### 19.3. Evidence Package

Archive:
- Exercise charter.
- Backup IDs and restore logs.
- Checksum/integrity results.
- Functional test results.
- Recovery timeline.
- Discovery snapshots and coverage.
- Drift reports.
- Remediation plans and approvals.
- Provider audit references.
- Owner sign-offs.
- Findings and action items.

Protect evidence per retention policies and exclude secret values or unnecessary sensitive data.

## 20. End-to-End Exercise Procedure

A general runbook:

### Phase A — Declare and Prepare

1. Incident commander or exercise lead declares start.
2. Confirm scenario, scope, and safety boundaries.
3. Capture baseline inventory and operation backlogs.
4. Select backups/recovery points.
5. Verify keys, credentials, and access.
6. Pause write paths capable of creating uncontrolled side effects.

### Phase B — Restore

1. Stand up foundational networking and dependencies.
2. Restore keys/secrets per procedure.
3. Restore databases/object stores.
4. Check integrity and semantic consistency.
5. Restore policies, identity integrations, and catalog.
6. Restore queues/workflows in paused mode.
7. Start provider adapters and read-only discovery.

### Phase C — Functional Validation

1. Verify login and authorization.
2. Query service catalog and owners.
3. Check request history and operation states.
4. Run dry-runs or sandbox test provisioning.
5. Check audits and telemetry.
6. Confirm RTO/RPO.

### Phase D — Resource Reconciliation

1. Scan actual resources within scope.
2. Persist discovery snapshots.
3. Compare desired, recorded, observed, and operation history.
4. Classify missing, untracked, duplicate, orphan, drift, and unknown.
5. Establish owners and blast radius.
6. Build remediation plans.
7. Obtain approvals per policy.
8. Execute in batches with idempotency and concurrency guards.
9. Re-read provider state.
10. Update catalog and evidence.

### Phase E — Resume and Close

1. Resume queues and workers in batches.
2. Watch operation backlogs and duplicate events.
3. Reopen write paths capability by capability.
4. Confirm service owner acceptance.
5. Close exercise or incident.
6. Assign owners for open findings.
7. Clean up test resources and temporary credentials.
8. Update runbooks and next drill schedule.

## 21. Example: Recovering the Provisioning Control Plane After Region Loss

Suppose the primary region loses connectivity. The portal and provisioning API go offline. Workers held pending jobs; one database was created at the provider right before the outage, yet the IDP never persisted the provider ID.

### 21.1. Control Plane Recovery

- Switch APIs and portal to the DR region.
- Restore databases from the selected PITR point.
- Restore identity integrations and policies.
- Keep queue consumers paused.
- Start catalog and workflow engine.
- Verify requests, approvals, and operation histories.

### 21.2. Resource Reconciliation

Discovery finds a new database in the provider account. Inventory holds no mapping, yet operation records hold a matching request ID and idempotency key. Provider audits confirm the worker sent the create request before the region went dark.

The team verifies:
- Database ID and creation timestamp.
- Owner/service tags.
- Networking and encryption.
- Operation status.
- Request revision and approval.
- Data initialization state.

If the resource matches the request, update the mapping and mark the operation completed after verification. Do not create a second database. If the resource mismatches or ownership is unclear, hold in `needs-review`.

### 21.3. Resuming the Backlog

After resolving ambiguous operations:
- Mark processed events.
- Resume queues in batches.
- Retain idempotency keys.
- Monitor duplicate creates and provider throttling.
- Re-reconcile once backlogs drop to normal.

~~~mermaid
sequenceDiagram
    participant Lead as Incident commander
    participant DR as DR control plane
    participant Queue as Queue/workers
    participant Provider as Cloud provider
    participant Inventory as Reconciliation service
    participant Owner as Service owner

    Lead->>DR: Declare recovery and select restore point
    DR->>Queue: Keep consumers paused
    DR->>DR: Restore catalog, workflow and policy
    DR->>Inventory: Start read-only resource discovery
    Inventory->>Provider: List and inspect actual resources
    Provider-->>Inventory: Resource IDs and observed state
    Inventory->>DR: Compare with restored inventory and operations
    DR-->>Owner: Review ambiguous or untracked resources
    Owner-->>DR: Confirm ownership and intended state
    DR->>Provider: Apply approved remediation if required
    Provider-->>Inventory: Return verified state
    Inventory-->>DR: Update inventory and close findings
    DR->>Queue: Resume workers in controlled batches
~~~

This example shows how operation histories and provider audits identify successfully created resources absent from the inventory. Mapping recovery must rely on multiple pieces of evidence and actual verification.

## 22. Failback After the Primary Region Recovers

Failback can be harder than failover because both regions may have evolved independently during split operations.

Ensure you:
- Identify which region holds write authority.
- Sync databases and object storage.
- Check queue/event offsets.
- Reconcile resources created or modified in DR.
- Handle differing provider IDs or endpoints.
- Plan DNS/traffic shifts.
- Transfer controller ownership using fencing.
- Verify operation backlogs and audits.
- Keep the DR region in standby until primary stabilizes.

Never switch write authority solely because the primary region came back online. Confirm data convergence, operation reconciliation, and single-writer guarantees. Keep DR active through an observation window before failing back.

## 23. Responsibilities and Approvals

| Role | Responsibilities |
|---|---|
| Incident commander / exercise lead | Coordination, scope, pause/resume decisions, and closure |
| Platform reliability owner | RTO/RPO, DR design, exercise schedule, and findings |
| Database/storage owner | Backups, restores, consistency, and retention |
| Identity/security owner | Credentials, keys, access, and containment |
| Platform operator | Control plane, workers, queues, and provider adapters |
| Service owner | Confirming ownership, desired state, and business impact |
| Resource owner | Reviewing drift and approving remediation |
| Auditor/compliance | Checking evidence and retention |
| FinOps/platform cost owner | Identifying spawned resources and cost impact |

Actions such as delete, recreate, detach, rotate keys, or modify networking require policy- and risk-aligned approvals. The incident commander coordinates yet does not automatically own every resource or data domain.

## 24. Exercise Cadence and Continuous Improvement

A reference schedule:
- Monthly: tabletops for incident scenarios and access escalation.
- Quarterly: database/catalog restore tests and backup verification.
- Quarterly or semi-annually: service recovery tests for provisioning workflows.
- Annually: full regional recovery rehearsals.
- After major architectural changes: targeted drills for new dependencies.
- After real incidents: replay the incident scenario and verify action items.

Frequency should match criticality, change rate, RTO/RPO, and prior drill results. Backup policy changes or KMS rotations may warrant earlier restore tests.

### 24.1. Blameless Reviews

Post-exercise, separate:
- Design gaps against requirements.
- Missing or unclear runbooks.
- Insufficient access permissions.
- Unusable backups.
- Overlooked dependencies.
- Missing idempotency in tooling.
- Missing provider mappings in inventories.
- Unclear ownership.
- Missing telemetry.
- Excessive coordination or approval waits.

Log action items with owners, due dates, severities, and verification criteria. Never close a review with a list of unassigned problems.

### 24.2. Updating Recovery Knowledge

After every exercise:
- Update runbooks to match reality.
- Update dependency graphs.
- Improve backup/restore automation.
- Add tests for newly uncovered failure modes.
- Refresh owners and escalation paths.
- Adjust RTO/RPOs if unfeasible or business needs shifted.
- Add discovery/reconciliation rules.
- Feed findings into the platform reliability backlog.

## 25. Common Mistakes

### 25.1. Checking Only Backup Job Success

Green backup jobs do not prove backups restore. Run restore tests and semantic data checks.

### 25.2. Starting Workers Immediately Post-Restore

Workers may replay jobs and create duplicate resources. Keep consumers paused, reconcile operation state, then resume in batches.

### 25.3. Treating the Database Inventory as Actual Truth

Provider resources can change outside the IDP or operations may go unrecorded. Discovery must inspect actual state.

### 25.4. Treating Permission Denied as Resource Missing

Lacking list permissions does not mean a resource was deleted. Separate Unknown from NotFound.

### 25.5. Auto-Deleting All Orphans

Orphans can hold live data or serve traffic. Confirm ownership and dependencies before cleanup.

### 25.6. Recreating Resources by Old Names

This can spawn duplicates or alter endpoints. Use provider IDs, idempotency, and operation histories.

### 25.7. Reconciling from Stale Snapshots Without Version Checks

Resources may have changed since discovery. Use ETags/generations and re-read prior to mutating.

### 25.8. Skipping Credential and Key Recovery

Database restores are useless if backups cannot be decrypted or workers cannot authenticate. Rehearse key recovery separately.

### 25.9. Failing Back Too Early

Primary coming online does not mean data and operations converged. Verify write authority, event offsets, and resource convergence.

### 25.10. Failing to Preserve Evidence

Without timelines, restore points, discovery snapshots, and approvals, proving exercise success or auditing actions becomes difficult.

## 26. Roadmap for Implementing Recovery and Reconciliation

1. **Inventory capabilities:** identify control planes, dependencies, authoritative data, and external resources.
2. **Define RTO/RPO:** set targets by capability and business impact.
3. **Standardize backups:** databases, objects, configurations, artifacts, policies, and keys.
4. **Build restore tests:** automate integrity and semantic consistency checks.
5. **Create exercise manifests:** scenario, scope, owners, safety, and exit criteria.
6. **Author recovery runbooks:** dependency order, paused workers, identity, and queues.
7. **Standardize operation state:** provider request IDs, idempotency, checkpoints, and leases.
8. **Build discovery inventory:** scan accounts, regions, clusters, and provider resources.
9. **Define source authority:** desired, recorded, observed, and operation histories.
10. **Build drift classifiers:** missing, untracked, duplicate, orphan, stale, partial, and unknown.
11. **Create remediation workflows:** review, approvals, preconditions, idempotency, and verification.
12. **Integrate service catalog:** owners, provider IDs, observed times, and reconciliation statuses.
13. **Rehearse failover/failback:** validate fencing and write authority.
14. **Measure and improve:** RTO/RPO, coverage, drift age, operation backlogs, and remediation success.

Start with a critical capability such as the catalog or provisioning API. Prove backups restore, workers resume safely, and provider resources reconcile cleanly; then expand to databases, networks, identity, and shared services.

## 27. Pre-, During-, and Post-Exercise Checklists

### Pre-Exercise

- [ ] Exercise ID, scenario, owner, and scope defined.
- [ ] RTO/RPO and functional acceptance criteria defined.
- [ ] Backups, PITR, and object artifacts verified.
- [ ] KMS/secret recovery procedures and authorized operators ready.
- [ ] Dependency order and bootstrap access documented.
- [ ] Baseline inventory and operation backlogs saved.
- [ ] DR environment, quotas, and networking ready.
- [ ] Safety boundaries and production protections clear.
- [ ] Participants know roles and escalation paths.

### During Recovery

- [ ] Recovery points and timelines recorded.
- [ ] Restores follow dependency order.
- [ ] Integrity and semantic consistency verified.
- [ ] Identity, policies, and audits operational.
- [ ] Queues/workers kept paused until operations are reconciled.
- [ ] Functional checks pass before opening write paths.
- [ ] Actual RTO/RPO recorded.

### Post-Recovery

- [ ] Discovery covered required accounts, regions, and resource types.
- [ ] Desired, recorded, observed, and operation histories compared.
- [ ] Permission denied/timeouts marked Unknown, never mistaken for Missing.
- [ ] Duplicates, orphans, untracked, and partial resources classified.
- [ ] Resource owners confirmed.
- [ ] Remediations carry preconditions, approvals, and idempotency.
- [ ] Provider state re-read after remediation.
- [ ] Catalog and audits updated.
- [ ] Queues/workers resumed in batches and backlogs monitored.
- [ ] Temporary credentials/test resources cleaned up.
- [ ] Findings assigned owners, deadlines, and verification.
- [ ] Runbooks and exercise schedule updated.

## 28. Operating Principles

- Rehearse data restores, functional recovery, and resource reconciliation together.
- Set RTO/RPO per capability rather than one blanket number for the entire IDP.
- Restore in dependency order and keep workers paused until operation states are clear.
- Verify backups via restore tests and semantic checks.
- Separate desired, recorded, observed state, and operation history.
- Match resources using provider-native immutable IDs, scopes, and versions.
- Separate Unknown from NotFound; incomplete discovery coverage cannot prove a resource is missing.
- Classify drift before remediating.
- Never auto-delete orphans or recreate resources when ownership and operation outcomes remain unclear.
- Enforce idempotency, optimistic concurrency, and fencing for remediations.
- Re-read provider state after every action and update inventories only once verified.
- Preserve audits, recovery timelines, discovery snapshots, and approval evidence.
- Rehearse failbacks and key recovery—not just failovers.
- Assign owners and deadlines for every post-exercise finding.

Rehearsing recovery and reconciling actual resources post-incident lets an IDP prove both resilience and platform consistency. Recovery brings the control plane and data back online; discovery identifies actual resources; reconciliation explains gaps among desired, recorded, and observed states; remediation returns systems to approved states under proper controls. When every step carries ownership, evidence, idempotency, and verification, the platform recovers orderly, curbs duplicate or orphaned resources, and improves reliability with every drill.
