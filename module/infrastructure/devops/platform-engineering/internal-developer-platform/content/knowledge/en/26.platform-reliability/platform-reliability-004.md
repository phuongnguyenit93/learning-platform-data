# Designing Redundancy for State Data, Queues, and Control Services

A developer submits a request to provision PostgreSQL through the Internal Developer Platform (IDP). The portal returns a request ID and the workflow transitions to QUEUED. The cloud provider creates the database successfully, yet the workflow engine restarts before recording the provider resource ID in the state store. When the worker comes back up, it does not know the database already exists and sends the creation command again. As a result, two databases are provisioned—one unmanaged by the catalog—and costs begin rising. In another incident, the portal and API remain operational, yet the queue broker loses acknowledged data, causing hundreds of provisioning requests to vanish from tracking.

These scenarios show that IDP availability depends on more than the number of API replicas. The platform must also protect **state data**, **job queues**, and **control services**. If the API stays alive while workflow state is lost, the system can create duplicate resources or miss cleanups. If the queue retains data while no workers coordinate execution, backlogs stall unprocessed. If control services recover without knowing which operations already completed, retries can corrupt actual state.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is an internal product enabling developers to create services, provision resources, and deploy via golden paths. The service catalog, workflow orchestrator, policy engine, template registry, provisioning controllers, and deployment services all maintain state that must be protected. This lesson covers classifying data, designing high availability (HA) and disaster recovery (DR), protecting queues, preventing split brain, recovering control services, defining RPO/RTO, testing restores, and coordinating safe recovery.

Diagrams, configurations, figures, and thresholds in this lesson are educational examples. Real-world designs must account for your specific datastore/broker, topology, consistency model, provider contract, security requirements, costs, and organizational operational capabilities. HA does not replace backups; replication does not automatically guarantee restorable data; retries do not automatically guarantee safe operations.

## 1. Three Layers Requiring Redundancy

An IDP can be divided into three tightly coupled reliability layers:

1. **State data:** data describing services, resources, workflows, policies, ownership, deployments, and execution results.
2. **Queues and event transport:** infrastructure storing and delivering requests, events, retries, reconciliations, and notifications between components.
3. **Control services:** APIs, orchestrators, controllers, policy evaluators, catalog services, schedulers, and workers coordinating changes.

| Layer | Examples | Risk on loss | Outcomes to protect |
|---|---|---|---|
| State data | Service catalog, workflow DB, resource inventory | Loss of source of truth or progress state | Recover accurate, reconcilable state |
| Queue/event | Provisioning queues, deployment events, cleanup jobs | Jobs lost, duplicated, misordered, or stuck | Clear delivery semantics and safe replay |
| Control services | IDP API, orchestrator, controllers, policy service | Developers cannot make changes or reconcile | Ability to fail over, restart, and resume work |
| Runtime dependencies | Databases, Kubernetes, secrets, Git/provider APIs | Workflows cannot complete | Protect serving and provide recovery paths |
| Recovery evidence | Backups, snapshots, audits, manifests | Unknown what to restore and to which point | Verified, accountable restoration |

### 1.1. Distinguishing HA, Backups, and DR

- **High availability (HA):** minimizes disruption when an instance, node, or zone fails; typically relies on replicas, failover, and health detection.
- **Backup:** creates recoverable copies against accidental deletion, corruption, ransomware, or logic bugs.
- **Disaster recovery (DR):** restores services and data after a major disaster such as losing a region, cloud account, or control environment.
- **Business continuity:** maintains critical functions while full recovery proceeds.

Replicas can replicate accidental deletions or attacker-encrypted data. Therefore, HA never replaces backups. A snapshot does not prove an application can boot from it; restore tests are required. DR is not merely having a standby region—it requires identity, keys, networking, DNS, artifacts, secrets, and cutover procedures.

### 1.2. Determining What Must Continue

During an outage, priorities may include:
- Reading catalog and service status.
- Preserving already-accepted workflows.
- Preventing duplicate resource creation.
- Continuing safe cleanup.
- Permitting controlled rollbacks or emergency actions.
- Pausing new change requests when state cannot be trusted.

Not every capability must run at full capacity during a disaster. What matters is not losing committed data, avoiding uncontrolled side effects, and clearly communicating which capabilities are degraded.

## 2. Classifying State Data Before Selecting Datastores

Not all state carries the same criticality or recovery pattern.

| Data class | Examples | Source of truth | Rebuildable? | Redundancy requirement |
|---|---|---|---|---|
| Identity/ownership | Service ID, team owner, tenant mapping | Catalog/IAM source | Partially | Backup, audit, strict access |
| Resource inventory | Provider resource IDs, environment, bindings | Catalog + provider reconciliation | Reconcilable, never guessed | Durable state and reconciliation |
| Workflow state | Current step, attempts, terminal status | Workflow store | Not always accurately rebuildable | Durable transactions/state history |
| Queue state | Pending commands/events | Broker + outbox/inbox | Re-emittable from source if present | Replication, retention, replay |
| Policy/config | Versions, approvals, policy epochs | Policy/config registry | Recoverable from VCS with integrity checks | Signed versions, backup, rollback |
| Deployment state | Desired version, artifact digest, rollout | Git/deployment controller/runtime | Partially | Versioned desired state and actual-state reconciliation |
| Secrets/keys | Credential material, encryption keys | Secret manager/KMS | Cannot self-regenerate old values | Encrypted backups, access separation, rotation |
| Audit history | Actor, action, decision, timestamp | Immutable audit store | Difficult to reconstruct | Retention, integrity, isolated backup |
| Derived views/caches | Search index, dashboard projections | Primary catalog/event source | Usually yes | Rebuild procedures and freshness markers |
| Temporary state | Locks, leases, short-lived tokens | Coordination service | Usually re-issuable | TTLs, fencing, and safe expiry |

### 2.1. Source of Truth vs. Derived Projections

A service catalog may store primary records in a relational database while streaming events to a search index. The search index is a projection for fast queries, not necessarily the source of truth. If the index is lost, it can be rebuilt from the primary store and event log. If both the primary store and event history are lost, the projection alone cannot reliably restore ownership, dependencies, or resource identities.

Document for every dataset:
- Authoritative source.
- Consumers/projections.
- Version/schema.
- Rebuild procedure.
- Retention and backup policy.
- Accountable owner.
- Freshness/completeness verification method.

### 2.2. Distinguishing Rebuildable and Non-Rebuildable Data

Examples:
- Dashboard caches can be rebuilt from metrics backends.
- Catalog search indexes can be rebuilt from the catalog database.
- Workflow step histories may require audit/event stores to know which actions executed.
- Secret plaintext usually cannot be derived from hashes or references.
- Provider resource IDs must be stored or discoverable/reconcilable from providers.
- Approval records must retain actor, policy version, and timestamp for audits.

Do not label data "rebuildable" merely because a script can re-run. Rebuilding must preserve identity, ownership, side effects, audits, and security semantics.

## 3. Setting RPO and RTO per Data/Service Class

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured in time. **Recovery Time Objective (RTO)** is the target maximum duration to restore a capability after an outage. These are distinct goals and must align with service/data classes.

| Capability | Example RPO | Example RTO | Rationale |
|---|---:|---:|---|
| Service catalog primary | 5 minutes | 30 minutes | Losing owner/resource metadata impacts many services |
| Workflow state | 0–1 minute or durable commit | 15 minutes | Avoid losing in-flight side effects |
| Provisioning queue | 0 for acknowledged durable messages per contract | 15 minutes | Never lose accepted requests |
| Search projection | 1 hour | 2 hours | Rebuildable from primary |
| Template registry | 1 hour | 1 hour | Restorable from versioned source |
| Audit history | Per compliance contract, potentially near 0 | Per incident process | Requires integrity and traceability |
| Secret metadata/keys | Per KMS recovery contract | Per security tier | Losing keys renders backups unreadable |
| Dashboard cache | 1 day | 4 hours | Reconstructible from other sources |

Values are illustrative. RPO=0 cannot merely be written on paper; you must define durability acknowledgements, replication modes, failure scopes, and commit semantics. RTO must include detection, decision, restoration, validation, DNS/traffic switching, and reconciliation—not just how long the database process takes to start.

### 3.1. Choosing Targets Based on Business Impact

Ask:
- If 5 minutes of workflow events are lost, could duplicate resources be created?
- If the catalog loses the last 30 minutes of changes, could service ownership or tenant mappings become wrong?
- If the queue loses cleanup jobs, will resources incur unexpected costs or security risks?
- If audits lose events, does that violate investigations or compliance?
- If the search index is lost, can developers temporarily query the primary store?

A single blanket RPO/RTO across the entire IDP rarely reflects actual criticality.

### 3.2. Real RTO Is the Sum of Multiple Stages

\[
T_{\text{recovery}} =
T_{\text{detect}} +
T_{\text{decide}} +
T_{\text{restore}} +
T_{\text{validate}} +
T_{\text{reconcile}} +
T_{\text{switch}}
\]

If restoring the database takes 10 minutes yet reconciling provider resources takes 2 hours, the provisioning capability's RTO is not 10 minutes.

## 4. Designing HA for State Stores

Choose datastores based on consistency, transactions, write patterns, queries, durability, and operational expertise—not just because a "multi-AZ" checkbox exists.

### 4.1. Common Patterns

| Pattern | Advantages | Risks/trade-offs |
|---|---|---|
| Single primary + synchronous standby | Low-RPO failover | Write latency, quorum/availability trade-offs |
| Multi-node quorum cluster | Survives node loss per quorum | Requires understanding majority, split brain, and topology |
| Multi-region active-passive | Clear DR, region isolation | Replication lag and failover complexity |
| Multi-region active-active | Local writes/reads and geo-availability | Hard conflict resolution, consistency, and fencing |
| Managed database HA | Reduces operational toil | Must understand provider SLAs, failover behavior, and exports |
| Append-only event store + projections | Replay/rebuild projections | Schema evolution and retention/cost |

### 4.2. Synchronous vs. Asynchronous Replication

- **Synchronous replication:** commits wait for replica acknowledgements per durability contract. Reduces data loss yet can increase latency or lose write availability when quorum/replicas drop below threshold.
- **Asynchronous replication:** primary commits before replicas receive data. Lower latency, yet failover can lose recent commits.

Verify your datastore's exact semantics: does "replica acknowledged" mean flushed to disk, written to WAL, or merely buffered in memory? Managed services offer varying durability levels. Rely on documentation and failure testing of your specific product.

### 4.3. Quorum and Failure Domains

In quorum systems, a majority is required to proceed with certain operations. Three nodes placed in the same rack do not protect against losing that rack. Distribute nodes across independent AZs/zones and network paths; ensure failure domains are genuinely independent.

Never force a cluster to keep accepting writes without quorum by promoting a second primary. That leads directly to split brain and divergent writes.

### 4.4. Transaction Boundaries

A workflow update may need to write:
1. Workflow state.
2. Resource operation intent.
3. Outbox event.

If these three operations are not atomic, a process crash can leave state as "RUNNING" with no event for workers to pick up. Use proper transactions, the outbox pattern, or reconciliation so state and events remain reconcilable.

## 5. Backups: Protecting Against Corruption and Human Error

A reliable backup requires:
- Full/incremental snapshots or base backups.
- Transaction log/WAL/binlog archiving if point-in-time recovery is needed.
- Encryption at rest and in transit.
- An independent key recovery plan.
- Appropriate retention/immutability.
- Access separation from production administrators.
- Cross-account or cross-region copies where needed.
- Backup catalogs, timestamps, checksums, and restore instructions.

### 5.1. A Snapshot Is Not Proof of Restoration

A snapshot may succeed yet fail during recovery because:
- Transaction logs needed for the target timestamp are missing.
- Encryption keys are inaccessible.
- Schemas/versions are incompatible.
- Restoring creates the database yet the application fails to start.
- Data corruption already existed prior to the snapshot.
- Replicas faithfully replicated an accidental deletion.
- The backup account shared compromised permissions with production.

Therefore, run periodic restore drills, measure real RTOs, and validate data integrity.

### 5.2. Point-in-Time Recovery

For datastores supporting log-based recovery:
1. Select a valid base backup.
2. Verify a continuous log chain.
3. Choose a target timestamp prior to corruption/deletion.
4. Restore into an isolated environment.
5. Verify schemas, row counts, checksums, and referential integrity.
6. Run application compatibility checks.
7. Execute cutover per incident plan.

Never restore directly over production before understanding the blast radius and preserving current state for forensic investigation.

### 5.3. State Backups Go Beyond Databases

An IDP may need to back up:
- Catalog/workflow databases and stores.
- Queue/event logs and dead-letter stores.
- Object storage holding artifacts/configs.
- Policy/template registries.
- KMS/secret metadata and recovery materials per security processes.
- Audit logs.
- DNS/network/identity configurations.
- IaC and deployment manifests.

Never store plaintext secrets inside unprotected backups; enforce encryption, key custody, and access separation.

## 6. Disaster Recovery: Region, Account, and Identity

DR extends beyond database replication. Losing a region can simultaneously take out compute, networking, KMS endpoints, private DNS, and provider API access.

### 6.1. DR Topologies

| Topology | Description | Fits when |
|---|---|---|
| Backup/restore | Restore in another region post-disaster | Longer RTO, lower cost |
| Pilot light | Core infra/identity/networking pre-provisioned | Need faster startup time |
| Warm standby | Control services and datastore replicas run scaled down | Medium/low RTO |
| Hot standby | Redundant stack ready to take traffic immediately | Critical capabilities, high cost |
| Active-active | Multiple regions serving concurrently | High availability/latency needs with clear conflict model |

Do not choose topologies by buzzword. Measure actual time to restore DNS, secrets, identity, certificates, queues, workers, provider access, and data consistency.

### 6.2. Isolating Backup and Recovery Blast Radius

- Use separate backup accounts/projects with isolated permissions.
- Restrict production workloads from modifying/deleting backups.
- Protect encryption keys and recovery credentials.
- Enforce immutable/WORM retention where appropriate.
- Alert if backups are deleted, policies change, or jobs fail to run.
- Maintain rehearsed, audited break-glass access.
- Verify restore capability when the primary identity provider is unavailable.

### 6.3. Active-Active Is Not Automatically Better

Active-active setups must handle:
- Two regions concurrently creating resources for one request.
- Catalog write conflicts.
- Concurrent workflow lease grants.
- Differing sequence/event ordering.
- Duplicate provisioning.
- Desynchronized policy versions.
- Split-region partitions where both sides still accept writes.

If your domain lacks clear conflict-resolution semantics, active-passive can be far safer.

## 7. Split Brain, Leader Election, and Fencing

Split brain occurs when two nodes/regions both believe they are the leader and concurrently write state or execute side effects.

### 7.1. Why Leader Leases Alone Are Insufficient

A worker may lose connectivity to the coordinator, its lease expires, and another worker gets elected leader. The old worker may still be running and continue calling providers. Without fencing, both can execute the same operation.

### 7.2. Fencing Tokens

Each leadership/lease grant carries a monotonically increasing epoch or fencing token. Downstream state stores/provider adapters inspect the token and reject older tokens. Checking leases solely client-side is insufficient if a partitioned old client continues emitting side effects.

~~~text
Leader A receives fencing token 41
Leader A pauses / network partition
Lease expires
Leader B receives fencing token 42
Leader B executes operation with token 42
Leader A resumes and sends operation with token 41
State boundary rejects token 41 as stale
~~~

Not every cloud provider API supports fencing tokens. When fencing cannot be passed downstream, combine idempotency keys, single-writer ownership, provider-side conditional operations, and reconciliation.

### 7.3. Lock/Lease Semantics

- Lease duration longer than heartbeat jitter yet short enough for timely failover.
- Renewals use timeouts and appropriate monotonic clocks.
- Lease owners carry unique identities.
- Epochs never reset on failover.
- Side effects validate fencing/ownership.
- Stale leaders cannot self-renew after partitioning.
- Recoveries emit audits and detect duplicate attempts.

## 8. Redundancy for Durable Queues

IDP queues carry provisioning, deployments, cleanups, approval notifications, catalog reconciliations, and scheduled jobs. Losing a queue loses intent; duplicates or misordering can cause dangerous side effects.

### 8.1. Delivery Semantics

| Semantics | Meaning | Implication |
|---|---|---|
| At-most-once | Message delivered at most once, may be lost | Unsuitable for critical intent without another source |
| At-least-once | May deliver multiple times | Consumers must be idempotent |
| Effectively-once | System coordinates dedup/idempotency for single effect | Requires durable state and keys |
| Exactly-once | Guaranteed within strictly defined boundaries | Cannot generalize across external side effects |

Never promise "exactly once" for workflows calling multiple external providers that do not participate in transactions. In practice, rely on at-least-once delivery combined with idempotent operations and reconciliation.

### 8.2. Acknowledgements and Durability

A message should only be ACKed when:
- The consumer has processed and persisted the outcome appropriately; or
- Work has been safely handed off to another durable state store.

ACKing immediately upon reading into memory risks losing the message on crash. ACKing after a side effect yet before persisting state risks duplicates on retry. Design explicit transaction boundaries or outbox/inbox patterns.

### 8.3. Queue Replication and Retention

Define:
- Replication factor/quorum.
- Durable publish acknowledgements.
- Message retention/TTL.
- Maximum message size.
- Disk capacity and alert thresholds.
- Consumer offset/checkpoint durability.
- Replication lag and failover semantics.
- Cross-zone/region replication.
- Backup/export and replay windows.

Even replicated queues can lose messages if retention expires, an operator deletes a topic, or producers ignore publish failures.

## 9. Outbox, Inbox, and Idempotency to Prevent Lost or Duplicate Workflows

### 9.1. Transactional Outbox

When the API receives a request, write workflow state and an outbox record inside the same transaction. A relay reads the outbox and publishes messages. If the relay crashes after publishing yet before marking sent, it may republish; consumers must deduplicate.

~~~mermaid
sequenceDiagram
    participant API as IDP API
    participant DB as State DB
    participant Relay as Outbox Relay
    participant Q as Durable Queue
    participant Worker as Workflow Worker
    API->>DB: Transaction: workflow + outbox
    DB-->>API: Commit accepted request
    Relay->>DB: Read unsent outbox rows
    Relay->>Q: Publish event with event ID
    Q-->>Relay: Durable acknowledgement
    Relay->>DB: Mark outbox delivered
    Q->>Worker: Deliver message (at least once)
    Worker->>DB: Inbox/dedup + state transition
    Worker->>Worker: Execute idempotent step
~~~

### 9.2. Consumer Inbox/Dedup

Consumers can persist processed event IDs within the same transaction as state transitions. If an event arrives again, the consumer recognizes the duplicate and skips re-executing side effects. Dedup records need retention longer than the maximum replay/retry horizon.

### 9.3. Idempotency Keys per Logical Operation

A provisioning request needs a stable idempotency key, e.g., derived from tenant + request ID + operation type. Never generate random timestamps on each retry. Provider resource names/tags can carry correlation references so reconciliation finds already-created resources.

### 9.4. External Side Effects

If a provider lacks idempotency support:
- Check whether the resource exists before creating.
- Use deterministic resource names/tags where policy allows.
- Store provider operation IDs.
- Use conditional creates/updates.
- Reconcile before retrying.
- Transition to NEEDS_ATTENTION if outcome cannot be determined.

## 10. Ordering, Partitioning, and Workflow Dependencies

Not every message needs global ordering. Global ordering reduces throughput and widens blast radius. Ordering is usually needed only per logical entity/resource.

| Ordering scope | Example | Risk if misordered |
|---|---|---|
| Per service | Register → deploy → retire | Deploy before register or update after retire |
| Per resource | Create → bind secret → delete | Bind to an already-deleted resource |
| Per environment | Promote version 8 → version 9 | Old version overwrites new version |
| Per workflow | Step A → Step B → verify | B executes before A |
| Global | Rarely needed | Head-of-line blocking |

Pick partition keys that preserve required ordering while balancing load. Overly coarse keys create hot partitions; overly fragmented keys lose ordering.

### 10.1. Versioning and Compare-and-Set

State transitions should verify expected version/state. For example, a worker transitions a workflow from QUEUED to RUNNING only if the version still matches; stale messages cannot overwrite terminal states. Use optimistic concurrency, compare-and-set, or transactions depending on your datastore.

### 10.2. Delayed and Scheduled Messages

A scheduled cleanup job might be re-dispatched after worker failover. Messages should carry due time, resource lifecycle version, and idempotency key. Before deleting, consumers verify the resource still belongs to an expired preview rather than an extended one.

## 11. Retries, Backpressure, Dead-Letter Queues, and Replay

Retries overcome transient errors, yet unbounded retries crash queues and providers even harder.

### 11.1. Retry Policies

- Classify retryable vs. terminal errors.
- Exponential backoff with jitter.
- Maximum attempts and total retry duration.
- Journey-aligned deadlines.
- Per-provider concurrency/rate limits.
- Circuit breakers when dependencies degrade.
- Never infinitely retry authorization denials or invalid inputs.
- Never retry non-idempotent side effects when outcomes are unknown.

### 11.2. Backpressure

When workers fall behind:
- Limit producer admission/concurrency.
- Keep queues bounded within storage budgets.
- Prioritize critical recovery/cleanup per policy.
- Return QUEUED status with age/estimates if acceptable.
- Reject new requests early when deadlines cannot be met.
- Protect provider rate limits.
- Alert on oldest age, backlog growth, and disk usage.

Queue depth alone is insufficient; track oldest message age and deadline breaches.

### 11.3. Dead-Letter Queues (DLQs)

Send messages to a DLQ when:
- Retry budgets are exhausted.
- Payloads/schemas are invalid.
- Consumers encounter terminal errors.
- Messages cannot be safely processed after repeated attempts.
- Messages expire per contract.

DLQs require:
- Owner and reason codes.
- Original message ID and workflow correlation.
- Timestamp, attempt count, and redacted failure context.
- Retention and access policies.
- Replay authorization and audit logging.
- Dashboards tracking age/volume.
- Procedures to fix root causes before replay.

Never bulk-replay a DLQ without understanding side effects; doing so can recreate resources, send duplicate notifications, or overwrite newer state.

## 12. Backups and DR for Queue/Event Data

Queue durability alone does not solve every disaster. Decide which events are sources of truth versus mere transport.

- If workflow state + outbox is the source of truth, queues can be rebuilt from undelivered outbox rows.
- If the queue is the sole storage for ACKed messages, ensure replication/backups meet your RPO.
- If event logs serve as audit sources, enforce independent retention/integrity and backups.
- If consumer offsets are lost, replays can cause duplicates; dedup stores must remain intact.
- If a queue is restored from snapshot, know the snapshot timestamp and matching consumer offsets.

### 12.1. Queue Recovery Sequence

1. Verify broker cluster and storage health.
2. Determine committed/durable offsets.
3. Restore topic/partition metadata.
4. Restore consumer groups/checkpoints where appropriate.
5. Reconcile queue against outbox/inbox and workflow DB.
6. Rebuild or replay messages in small batches.
7. Throttle concurrency to prevent provider overload.
8. Monitor duplicates, DLQ, oldest age, and side effects.
9. Verify terminal outcomes and catalog consistency.

Never restore queues and consumer offsets independently without verifying their alignment; doing so risks skipping or replaying messages erroneously.

## 13. Control Services: Stateless Replicas and Stateful Coordination

API services should be stateless whenever possible: request state persists in datastores, sessions/identities are externally managed, and instances are replaceable. This eases scaling and failover.

| Component | Redundancy pattern | State to protect |
|---|---|---|
| Portal/API gateway | Multi-replica, health-based routing | Externalized sessions/configs |
| Catalog API | Multi-replica + HA datastore | Service/resource records |
| Workflow orchestrator | Multiple replicas + leader/partition ownership | Workflow DB, leases, event state |
| Worker pool | Horizontal replicas + durable queue | Attempt/idempotency state |
| Policy service | Replicas + signed policy bundles/caches | Policy version/epoch |
| Template registry | Replicas/read caches | Immutable versioned templates |
| Scheduler | Leader election/partitioned schedules | Schedule cursor/last-run state |
| Reconciliation controller | Multiple workers with leases/fencing | Desired/actual resource inventory |
| Secret broker | HA service + KMS dependency | Key metadata, audits, and rotation state |

### 13.1. Stateless Does Not Mean No State

An API replica may store no local sessions yet still rely on:
- Request idempotency.
- Workflow state transactions.
- Rate limit/quota counters.
- Authorization context.
- Correlation metadata.

Externalizing state simply moves reliability requirements onto datastores, queues, and caches. Those dependencies must have HA, timeouts, and clear failure semantics.

### 13.2. Leader Election

Components needing singleton behavior—such as schedulers or controllers—can use leader election. They require leases, fencing, durable checkpoints, and safe takeover. Multiple active replicas are not inherently bad when operations are idempotent and partitioned; conversely, a single leader alone does not prevent split brain.

### 13.3. Health Checks and Readiness

- Liveness confirms only that the process can make progress.
- Readiness confirms the instance can safely accept its class of traffic.
- Measure dependency health separately.
- Never mark all replicas unready solely because an optional backend failed.
- Never allow replicas to take writes before ownership/leases are established.
- Startup must load state/config and validate schemas before accepting traffic.

## 14. Reconciliation: Restoring Desired State and Actual State

IDPs drive cloud/Kubernetes providers, yet providers can commit side effects before workflow state is persisted. Reconciliation detects and resolves discrepancies.

### 14.1. Desired vs. Actual State

- **Desired state:** what the catalog/workflow says should exist and at what config/version.
- **Actual state:** what resources, states, and metadata actually exist in the provider.
- **Observed state:** the last provider state read by the controller.
- **Reconciled state:** verified comparison results and corrective actions.

A controller should:
1. Read desired state/version.
2. Read actual state from the provider.
3. Compute the diff.
4. Check policies and ownership.
5. Execute an idempotent action.
6. Verify postconditions.
7. Persist outcome and next reconcile timestamp.

### 14.2. Do Not Auto-Delete Orphans Without Proof

A resource without a catalog record might be an orphan, or it might have just been created before the workflow committed. Cleanup must enforce grace periods, owner/tenant tags, audits, and safe discovery. For sensitive resources, transition to NEEDS_ATTENTION for review rather than deleting immediately.

### 14.3. Drift and Duplicate Detection

Detect:
- Provider resources lacking catalog mappings.
- Catalog records pointing to non-existent resources.
- Two resources sharing an idempotency/correlation reference.
- Desired config differing from actual config.
- Terminal workflows whose provider operations remain pending.
- Secret bindings mismatched against resource lifecycles.

Reconciliation should emit owned, audited findings rather than silently overwriting source records.

## 15. HA for Policy, Template, Catalog, and Scheduler Services

Each control service has distinct redundancy patterns.

### 15.1. Policy Service

- Replicate versioned policy bundles.
- Sign or verify integrity.
- Local caches with TTLs and policy epochs.
- Per-action/data-class fail behavior.
- Emergency revocation paths.
- Prevent stale replicas from remaining authoritative once an epoch is revoked.

### 15.2. Template Registry

- Immutable/versioned templates.
- Regional/runner read-only caches.
- Artifact digests/signatures.
- Deprecation windows.
- Never pull latest mutable templates mid-creation if reproducibility matters.
- Pin the version active when the workflow started.

### 15.3. Service Catalog

- HA primary database and backups.
- Read replicas/caches with freshness indicators.
- Transactional outbox for catalog events.
- Rebuildable search projections.
- Optimistic concurrency for owner/lifecycle updates.
- Audits for destructive changes.

### 15.4. Scheduler

- Persist schedule definitions and next-run cursors.
- Fenced leader/partition ownership.
- Idempotent run IDs keyed by schedule + scheduled time.
- Misfire policies: skip, catch-up, or coalesce.
- Catch-up rate limits post-outage.
- Never launch thousands of missed historical runs simultaneously upon recovery.

## 16. Multi-AZ and Multi-Region: Designing Around Failure Domains

An architecture might combine:
- API replicas across multiple AZs.
- Database quorum or managed HA across AZs.
- Queue partitions/replicas across AZs.
- Workers distributed across zones.
- Versioned/replicated object storage.
- Backups in an independent account/region.
- DR control services in another region.

~~~mermaid
flowchart TB
    subgraph REGION_A["Primary region"]
      LB["Global / regional routing"]
      subgraph AZ_A["Zone A"]
        API_A["IDP API replica"]
        W_A["Workflow worker"]
        Q_A["Queue replica"]
      end
      subgraph AZ_B["Zone B"]
        API_B["IDP API replica"]
        W_B["Workflow worker"]
        Q_B["Queue replica"]
      end
      DB_A["State DB primary/quorum"]
      LB --> API_A
      LB --> API_B
      API_A --> DB_A
      API_B --> DB_A
      W_A --> Q_A
      W_B --> Q_B
    end
    subgraph REGION_B["Recovery region"]
      API_DR["Warm standby control services"]
      DB_DR["Replicated / restorable state"]
      Q_DR["Queue recovery / replay"]
    end
    DB_A -. "replication / backup" .-> DB_DR
    Q_A -. "replication / event recovery" .-> Q_DR
    API_DR --> DB_DR
~~~

This diagram is simplified. Real architectures must detail quorum members, broker replication, KMS, identity, networking, DNS, artifact registries, and ownership. Never assume all data can safely support multi-write across two regions.

### 16.1. AZ Failover

- Health detection should not be overly sensitive and cause flapping.
- Traffic routing must drain connections and preserve session semantics.
- Datastore failover must fence the old primary.
- Queue leadership/partition ownership must transfer safely.
- Workers must resume from durable checkpoints.
- Remaining capacity must handle full load post-failover.

### 16.2. Region Failover

- Failover decisions have an owner/incident commander.
- Determine actual replication lag and RPO.
- Fence the primary region if it may still be partially alive.
- Promote datastores/brokers per runbook.
- Restore KMS/identity/secrets/networking.
- Start control services in dependency order.
- Reconcile provider resources and workflow state.
- Switch DNS/traffic.
- Monitor duplicates/conflicts and serving SLIs.
- Never auto-failback immediately when the old region returns.

## 17. Recovery Ordering and Dependency Maps

A reference recovery sequence:

1. Networking, DNS, time synchronization, and emergency identity.
2. KMS/encryption keys, secret access, and certificate trust.
3. Primary state stores and schema compatibility.
4. Durable queues/event logs and offsets.
5. Catalog/policy/config services.
6. Workflow orchestrators, schedulers, and controllers.
7. Worker pools and provider integrations.
8. Portal/API read/write traffic.
9. Search projections, dashboards, and convenience services.
10. Queue replay, reconciliation, and routine operations.

Order varies by architecture. For instance, workers must not start before state stores and dedup records are ready; otherwise, they may unsafely replay side effects. Secret services may need to recover before control services needing credentials. Capture dependency order in runbooks and verify through testing.

## 18. Capacity, Quotas, and Recovery Storms

Post-outage, recovering services is only half the task—the backlog must also be drained. If 100,000 jobs retry simultaneously, provider APIs get throttled, database connection pools exhaust, and queue disks fill up.

Implement:
- Capacity headroom for failover.
- Admission control.
- Per-tenant fairness and priorities.
- Queue replay rate limits.
- Worker concurrency caps.
- Provider rate budgets.
- Jittered retry schedules.
- Dedicated capacity for emergency cleanup/revocation.
- Monitoring for disk, replication lag, and connection pools.

Do not scale worker replicas unboundedly to drain queues. Identify the real bottleneck: broker throughput, provider quota, state DB, CPU, networking, or lock contention.

## 19. Security and Integrity of State and Queues

State stores and queues can contain sensitive data, tenant IDs, resource references, policy decisions, and command payloads.

- Encryption at rest and in transit.
- Least-privilege producer/consumer identities.
- Tenant-scoped authorization.
- Schema validation and payload size limits.
- Secret/PII redaction in DLQs and logs.
- Immutable audits for destructive/replay actions.
- Message signatures/integrity if threat models require.
- Backup access separation and key rotation.
- Replay approvals for destructive workflows.
- Retention/deletion per data class.

DLQs are often overlooked yet can contain raw request payloads. Apply the same data classification, access controls, retention, and redaction as the original source.

## 20. SLIs/SLOs for State Stores, Queues, and Control Services

Measure availability separately per layer as well as end-to-end outcomes.

| Capability | SLI | Diagnostic signals |
|---|---|---|
| State store | Successful durable reads/writes per contract | Replication lag, quorum, disk, connections |
| Backup | Backup success and restore verification | Backup age, log-chain continuity |
| Queue publish | Durable publish acknowledgements | Broker availability, replication, disk |
| Queue processing | Logical jobs completing on time | Oldest age, backlog, retries, DLQ |
| Control API | Good authorized requests and latency | 5xx, p95/p99, saturation |
| Orchestrator | Valid workflow state transitions | Leases, leader changes, transition conflicts |
| Scheduler | Scheduled runs created on time | Last evaluation, misfires, duplicate runs |
| Reconciliation | Desired/actual drift resolved within deadline | Orphan count, drift age |
| DR | Restore/failover meeting RPO/RTO | Drill results, recovery duration |

Never use "database process up" as the sole SLI for a state store. A database may accept connections while write latency spikes, quorum drops, or commits lose durability.

### 20.1. SLIs for Durable Queues

Examples:
- Ratio of publishes durably acknowledged by the broker.
- Ratio of logical jobs completing within deadline.
- Ratio of messages surviving failover tests without loss.
- p95 oldest queued age.
- DLQ rate and retry exhaustion.

Publish success does not prove job completion. Completion SLIs must link messages to workflow outcomes.

### 20.2. SLIs for Backups/Restores

Measure:
- Backup age.
- Backup job success.
- Log archive continuity.
- Restore test success.
- Restore duration.
- Data validation results.
- RPO/RTO achieved during drills.

Green backup jobs that have never been restored are insufficient proof of DR readiness.

## 21. Alerting for State, Queues, and Control Plane

| Alert | Suggested trigger | Owner |
|---|---|---|
| State store quorum degraded | Member loss/narrow quorum margin | Database/platform on-call |
| Replication lag | Exceeds RPO budget | Datastore owner |
| Backup stale/failed | Backup age exceeds policy | Backup/DR owner |
| Restore drill failed | Integrity or RTO missed | Data/platform owner |
| Queue disk pressure | Disk/replica capacity near full | Messaging platform |
| Durable publish failures | Publish ack errors rising | Queue owner |
| Oldest message age | Exceeds workflow deadline | Journey/workflow owner |
| DLQ growth | Rising or critical jobs present | Consumer owner |
| Consumer lag | Falling behind arrival rate | Queue/worker owner |
| Leader churn | Frequent re-elections | Control service owner |
| Stale lease/fencing rejection | Old worker still sending actions | Orchestrator owner |
| Reconciliation drift | Drift age/volume exceeds policy | Resource/catalog owner |
| Scheduler misfire | Scheduled run missed | Scheduler owner |
| Recovery backlog | Queue replay exceeds capacity budget | Incident commander/platform |
| Key/backup access failure | Cannot decrypt/restore | Security/KMS owner |

Alerts need severity, primary/fallback owners, runbooks, scope, last successful state, RPO/RTO impact, and safe first actions. Avoid paging on every retry while retries handle transient errors within budget.

## 22. Runbook: Safe State Store and Workflow Recovery

A state recovery runbook should proceed in order:

1. Declare incident and identify affected datastore/tenant/region.
2. Stop or pause destructive consumers if state consistency is unclear.
3. Preserve logs, snapshots, and current state for investigation.
4. Identify primary/quorum and fence stale writers.
5. Select recovery point per RPO and incident timeline.
6. Restore into an isolated environment or standby.
7. Validate schemas, checksums, constraints, and encryption keys.
8. Inspect workflow state transitions and provider resource IDs.
9. Reconcile state against actual resources before starting workers.
10. Resume consumers at low concurrency and monitor duplicates.
11. Rebuild derived projections.
12. Verify catalog, ownership, deployments, and audits.
13. Reopen write traffic cohort by cohort.
14. Document actual RPO/RTO and follow-up actions.

Do not unleash all workers immediately after restore; an older state snapshot can cause workers to repeat side effects that occurred after the backup timestamp.

## 23. Runbook: Queue Outages, Replay, and DLQs

1. Identify affected broker/partition/region and last durable offset.
2. Check producer acknowledgements, outbox backlogs, and retention.
3. Fence old consumers if failover occurred.
4. Restore broker metadata/replicas/offsets per procedure.
5. Reconcile queue state against outbox/workflow DB.
6. Verify inbox/dedup retention and provider operation IDs.
7. Classify messages as replayable, expired, duplicate, terminal, or needs-review.
8. Replay in small, rate-limited batches.
9. Monitor provider 429s, queue age, DLQ, and duplicate resource findings.
10. Confirm logical jobs reach terminal outcomes.
11. Resolve/requeue DLQ items only after fixing root causes and obtaining approval.
12. Close the incident once queue state and business outcomes are reconciled.

Never purge a DLQ merely to turn dashboards green. Retain forensic evidence according to retention and privacy policies.

## 24. Testing HA, Backups, DR, and Consistency

A test plan should cover both component failover and end-to-end state correctness.

| Test | Scenario | Expected outcome |
|---|---|---|
| DB node failure | Stop primary/member in staging | Failover within RTO, no split brain |
| AZ loss | Lose an entire zone | Remaining quorum and capacity meet goals |
| Async replication lag | Induce controlled lag | Failover decision reflects RPO |
| Backup restore | Restore snapshot/log chain | Data validation passes |
| Point-in-time recovery | Restore prior to delete/corruption | State accurate at target time |
| Encryption key unavailable | Simulate KMS dependency failure | Restore fails clearly, alerts right owner |
| Queue broker failure | Stop broker/leader | Durable messages unlost per contract |
| Consumer crash after side effect | Kill worker before ACK | Retry creates no duplicate |
| Outbox relay crash | Crash after publish before mark-sent | Consumer dedup succeeds |
| Duplicate message | Replay identical event ID | Single logical side effect |
| Out-of-order event | Send older version event after newer | State transition rejects stale update |
| DLQ replay | Replay message after bug fix | Owner approval and full audit |
| Leader partition | Stale leader keeps issuing commands | Fencing/idempotency blocks side effects |
| Catalog projection loss | Delete search index | Rebuilt from source of truth |
| Provider partial success | Provider creates resource, DB commit fails | Reconciliation finds resource, no duplicate |
| Scheduler failover | Two schedulers briefly active | Single logical run via idempotency key |
| Region disaster | Lose primary region | DR meets RPO/RTO and dependency order |
| Recovery storm | Replay large backlog | Admission/concurrency keeps provider stable |
| Backup tampering | Simulate backup delete permission | Access separation/immutability catches it |
| Secret rotation during outage | Secret service disrupted | Workloads use credentials within policy window |
| Restore stale workflow | Restore before occurred side effect | Reconcile actual state before replay |
| Audit integrity | Test edit/delete of audit record | Integrity control detects tampering |

### 24.1. Restore Drills Must Include Application Validation

Do not stop when the database process reports Ready. Run:
- Catalog read/write tests.
- Workflow state transition tests.
- Resource ownership queries.
- Outbox/inbox consistency checks.
- Queue publish/consume canaries.
- Policy evaluations.
- Secret access and signature verification.
- Audit append/read checks.
- Provider reconciliation sampling.
- End-to-end sandbox creation/cleanup.

### 24.2. Bounded Chaos Engineering

- Start in staging or isolated environments.
- Pick a small blast radius and bounded duration.
- Define abort conditions and rollback plans.
- Protect production keys and tenant data.
- Never delete real backups or break production quorum arbitrarily.
- Assign an owner, incident communications, and evidence tracking.
- Expand tests only after understanding previous results.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating replicas as backups | Accidental deletes/corruption get replicated | Immutable backups and restore tests |
| Backing up only the primary DB | Queues, audits, keys, artifacts unrecoverable | Complete state inventory |
| RPO/RTO existing only on paper | Missed during real disasters | Regular drills and empirical measurement |
| ACKing messages before durable state | Messages lost on consumer crash | Transactions/outbox/inbox |
| Non-idempotent retries | Duplicate resources created | Stable keys and reconciliation |
| Promising cross-provider exactly-once | Unrealistic guarantee | At-least-once + idempotent effects |
| Not saving provider operation IDs | Unknown if side effects happened | Persist IDs and discovery tags |
| Leader election without fencing | Stale leader still writes | Epochs/downstream fencing |
| Active-active multi-region without conflict model | Split brain and divergent state | Single-writer or conflict semantics |
| Restoring queues and offsets independently | Erroneous skips/replays | Restore/reconcile as one unit |
| Bulk-replaying DLQs | Duplicates/unsafe operations | Triage, approvals, rate limits |
| Unbounded queue draining | Recovery storm | Controlled replay |
| Treating derived indexes as sources of truth | Inaccurate rebuilds | Explicit authoritative sources |
| Premature orphan cleanup | Deletes newly created resources | Grace periods and reconciliation |
| Secret backups without key recovery | Unreadable backups | KMS/escrow recovery plan |
| Scheduler failover without dedup | Jobs run twice | Logical run IDs and idempotency |
| Testing failover without testing restores | Unknown if data is usable | Periodic restore drills |
| Starting workers before state recovery | Repeated side effects | Recovery ordering |
| Not monitoring replication lag | Failover loses more data than RPO | Alert against RPO budget |
| Sharing backup access with prod admins | Attacker wipes production and backups | Separate accounts/roles/immutability |

## 26. IDP Redundancy Design Checklist

Before promoting a stateful capability to production, verify:

1. **State inventory:** Which datasets are sources of truth, projections, caches, secrets, audits, or temporary state?
2. **Ownership:** Does every dataset, queue, controller, and recovery procedure have an owner?
3. **RPO/RTO:** Are targets tailored by data/service class and measured via drills?
4. **HA topology:** Are node/AZ/region failure domains genuinely independent?
5. **Consistency:** Are synchronous/asynchronous replication and quorum semantics clear?
6. **Backups:** Immutable/encrypted, log chains, retention, key recovery, and access separation?
7. **Restores:** Point-in-time recovery, checksums, schemas, and application validation?
8. **Queue durability:** Publish acks, replication, retention, offsets, and replay semantics?
9. **Delivery:** Are at-least-once/at-most-once semantics published; are idempotency/inbox/outbox implemented?
10. **Ordering:** Do partition keys and state versions protect required ordering?
11. **Leader/fencing:** Are stale leaders blocked at state/side-effect boundaries?
12. **Retry/DLQ:** Retry budgets, backpressure, DLQ owners, and replay approvals?
13. **Control services:** Stateless replicas, readiness, leader election, and dependency health?
14. **Reconciliation:** Are desired/actual state, orphans, duplicates, and drift safely detected?
15. **DR:** Do identity, KMS, networking, DNS, artifacts, secrets, and provider access have recovery plans?
16. **Capacity:** Sufficient failover headroom, replay rates, and provider quotas?
17. **Security:** Tenant isolation, encryption, audits, backup access, and payload redaction?
18. **Observability:** Are replication lag, backup age, queue age, DLQ, leader churn, and recovery progress monitored via dashboards/alerts?
19. **Testing:** Have failover, restore, replay, duplicates, split brain, and region loss been rehearsed?
20. **Evidence:** Are actual RPO/RTOs, restore proofs, and action items documented?

### Hands-On Exercise: Recovering Provisioning Workflows After Broker and State DB Loss

An IDP includes:
- Service Catalog using HA PostgreSQL.
- Workflow orchestrator recording provisioning states.
- Message broker storing database provisioning, secret binding, and preview cleanup jobs.
- Workers calling cloud provider and Kubernetes APIs.
- Search index projected from the catalog.
- Audit store capturing actors and approvals.
- Hourly database backups, 5-minute WAL archives; broker replicated across AZs.
- Warm standby DR region.

At 14:00, the primary region loses connectivity. The broker had ACKed several messages while consumer offsets were corrupted; the PostgreSQL replica has 90 seconds of replication lag. A worker may have already created a database without committing the provider resource ID to the workflow DB. A preview cleanup batch was mid-flight. The portal displays requests as accepted yet workflow statuses stop updating.

Design:

**A — State inventory:** Identify sources of truth, derived projections, queue transports, audits, secrets, and temporary state; set RPO/RTO per class.

**B — Recovery decision:** Decide when to promote the PostgreSQL replica, how to handle the 90-second lag, and who approves the RPO trade-off.

**C — Queue recovery:** Define durable offsets, outbox/inbox, replay ranges, dedup retention, and preventing skipped/duplicate messages.

**D — Partial side effects:** Locate databases potentially created without committed IDs; use provider tags/idempotency/reconciliation before retrying.

**E — Leader safety:** Fence old orchestrators/workers and prevent stale leaders from continuing provisioning or cleanup.

**F — Recovery ordering:** Restore KMS/identity, state stores, broker, catalog, orchestrator, workers, search projection, and portal by dependency.

**G — Backpressure:** Cap replay concurrency, provider rates, queue draining, and prioritize cleanup/recovery.

**H — Validation:** Create at least fifteen tests covering DB failover, PITR, queue acks, consumer crashes, duplicates, out-of-order events, DLQs, split brain, scheduler failover, orphan detection, search rebuilds, audit integrity, key recovery, region DR, and stale workflow restores.

Deliverables should include a data inventory, RPO/RTO matrix, HA/DR diagram, queue delivery contract, outbox/inbox flow, fencing model, recovery runbook, alert matrix, and test plan. Success is achieved when the IDP restores **trustworthy state**, knows which side effects occurred, avoids duplicate resources, preserves audit trails, and resumes draining the backlog within provider limits.

**Redundancy for state data, queues, and control services forms the foundation for safe IDP recovery after incidents.** State stores need consistency, backups, and restore proof; queues need durability, idempotency, ordering, and replay policies; control services need HA, fencing, reconciliation, and recovery ordering. When these three layers are designed together, a platform recovers not only running processes, but also the truth about what changes have and have not taken place.
