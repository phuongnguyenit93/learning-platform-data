# Verifiable Migration of Metadata and Work State

## 1. Why Must Metadata and Work State Be Migrated Verifiably?

An **Internal Developer Platform (IDP)** helps developers self-create services, provision resources, and deploy through standardized paths. As the platform evolves, an organization may replace its service catalog, alter resource schemas, switch workflow engines, change operation management APIs, or consolidate multiple metadata systems. When that happens, the data to migrate is not just service names or a few labels. It also includes owners, dependencies, runtime profiles, policy references, desired state, observed state, operation history, and the state of in-flight work.

Consider a platform where an old portal stores service ownership in the catalog, a workflow engine stores provisioning state, a Kubernetes controller holds observed state, CI pipelines store deployment statuses, and a ticketing system stores approvals. The Platform Team wants to migrate to a new catalog and operation API. If records are merely copied, metadata can lose owner relationships; running operations might be marked complete even though the provider has not created resources; retried jobs might execute again; or stale statuses might overwrite newer ones due to delayed events. The new portal looks all green while the actual service is not ready.

**Migrating metadata and work state means migrating both the data and the meaning of that data.** You must preserve identities, relationships, provenance, event ordering, state transitions, and evidence of actual state. A migration is complete only when target data reconciles cleanly, invariants hold, and downstream systems share the same state view.

### Learning Outcomes

After this lesson, you will be able to:

1. Classify metadata and work state within an IDP.
2. Determine sources of truth, owners, identities, and relationships across records.
3. Design schema mappings, state mappings, and migration contracts.
4. Migrate data with checkpoints, idempotency, provenance, and audit trails.
5. Preserve in-flight job/operation state using leases, fencing, and recovery plans.
6. Handle event ordering, duplicate deliveries, retries, and unknown states.
7. Verify migrations using counts, hashes, invariants, reconciliation, and business evidence.
8. Orchestrate safe cutovers, rollbacks/roll-forwards, retention, and retirement.

## 2. What Does Metadata in an IDP Consist Of?

Metadata is information that describes, identifies, classifies, governs, and links resources. It can live in the service catalog, Git, API databases, Kubernetes annotations/labels, cloud tags, registries, workflow engines, or CMDBs.

### Main Metadata Categories

| Category | Examples | Purpose |
| --- | --- | --- |
| Identity | Service ID, resource ID, operation ID | Stable identification across systems |
| Ownership | Team, owner, escalation contact | Know who is accountable |
| Classification | Tier, criticality, data class | Apply governance and support |
| Relationships | Depends-on, owned-by, runs-on | Describe dependency graphs |
| Runtime intent | Profile, region, environment, resource class | Express workload intentions |
| Policy | Policy bundle, exceptions, approval references | Control and explain decisions |
| Provenance | Source repo, revision, image digest, generator version | Trace resource origins |
| Lifecycle | Created, deprecated, retired, support state | Manage lifecycles |
| Desired state | Replicas, endpoint, runtime profile | Describe intended state |
| Observed state | Ready conditions, provider ID, actual version | Describe observed state |
| Operational history | Operation, attempts, timestamps, reason codes | Investigate and recover |

Not all metadata carries the same trustworthiness. A label typed by a developer, a field observed by a controller, and an approval record from a governance system represent three different types of evidence.

### Not All Metadata Is a Source of Truth

The service catalog may be the authority for ownership; Git for declared configuration; provider APIs for observed real resources; and the operation store for workflow state. A migration must identify the right source for each field rather than picking one database and treating every record in it as truth.

## 3. Distinguishing Descriptive Metadata, Desired State, and Observed State

A common mistake is stuffing all information into one object without distinguishing who declared it from what actually happened.

| Type | Examples | Typical source | Editable by |
| --- | --- | --- | --- |
| Descriptive metadata | Description, tags, docs URL | Catalog/Git | Service owner |
| Ownership metadata | Team, escalation route | Identity/catalog | Owner/governance |
| Desired state | Runtime profile, replica target | Git/self-service API | Authorized developer |
| Observed state | Actual replicas, Ready condition | Controller/provider | Reconciler/provider |
| Operation state | Provisioning, retrying, succeeded | Workflow engine | Operation orchestrator |
| Approval state | Pending, approved, denied | Governance system | Approver/workflow |
| Evidence | Provider readback, test results, attestations | Provider/CI/security | Trusted producer |

**Never write observed state into desired state fields just to make dashboards look green.** If a developer sets `status: READY` in a manifest, that is merely untrusted input. Controllers must read provider state and emit separate conditions/evidence.

### Example Resource Intent and Status

~~~yaml
apiVersion: idp.example/v1
kind: Workload
metadata:
  id: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  runtimeProfileRef: http-standard@4.0.0
  replicas: 3
status:
  observedGeneration: 12
  phase: READY
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
      observedAt: "2026-12-01T10:30:00Z"
~~~

This is an illustrative IDP schema. `spec` describes desired state; `status` is updated by the control plane/provider. `observedGeneration` indicates which generation `status` is confirming. If `spec` advances to generation 13 while `status` still observes generation 12, the portal must not report `READY` for the new desired state.

## 4. Work State in a Platform Is a State Machine

An operation may provision a service, create a database, deploy a workload, rotate credentials, or upgrade a capability. It typically runs asynchronously, retries on failure, and outlives a single HTTP request.

### Sample State Machine

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> RUNNING
    RUNNING --> FAILED
    RUNNING --> CANCELLING
    CANCELLING --> CANCELLED
    RUNNING --> TIMED_OUT
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
~~~

This is a simplified state machine. Real workflows may include states like `WAITING_APPROVAL`, `BLOCKED`, `PAUSED`, `COMPENSATING`, `PARTIALLY_SUCCEEDED`, or `UNKNOWN`.

### Every State Must Have Clear Semantics

| State | Meaning | Condition |
| --- | --- | --- |
| SUBMITTED | Request received by API | Request validation started/completed per contract |
| ACCEPTED | Operation ID created | Caller authorized and intent valid |
| QUEUED | Waiting for worker/capacity | Durable queue record exists |
| RUNNING | A worker is executing | Valid lease/claim held |
| RETRY_WAIT | Waiting to retry per policy | Retryable failure and next-attempt time recorded |
| BLOCKED | Waiting for dependency/approval | Block reason and owner/action clear |
| SUCCEEDED | Desired outcome verified | Postconditions and provider evidence satisfied |
| FAILED | Cannot continue per policy | Failure reason and recovery path clear |
| CANCELLING | Stopping in a controlled way | Cancellation requested, side effects being handled |
| CANCELLED | Operation stopped and end state verified | No uncontrolled workers or side effects remain |
| TIMED_OUT | Exceeded contract deadline | Must verify whether provider operation is still running |
| UNKNOWN | Insufficient evidence to determine | Requires reconciliation; never assume success |

### Do Not Equate "Worker Exited" with "Operation Succeeded"

A worker may terminate due to a killed process, expired lease, or network timeout. The provider might have already created the resource even though the worker missed the response. Operations require reconciliation to establish actual outcomes. When evidence is missing, the appropriate state is `UNKNOWN` or `RECONCILING`—not `FAILED` or `SUCCEEDED` by guesswork.

## 5. Invariants Before Migrating

Invariants are conditions that must hold before and after migration. They specify which data must never be lost or semantically altered.

### Metadata Invariants

- Every resource identity remains unique.
- Every service has a valid owner or is intentionally marked orphan.
- Relationships never point to nonexistent entities.
- Criticality/data classifications remain intact or use approved mappings.
- Desired state is never overwritten by observed state.
- Source revisions/image digests/provenance are preserved.
- Lifecycle statuses do not silently shift due to migration alone.
- Exceptions/approvals retain their scope and expirations.

### Operation Invariants

- Operation IDs are never reused.
- State transitions obey the state machine.
- Terminal states are never overwritten by stale events.
- Attempt counts and retry histories never shrink or disappear.
- Idempotency keys are preserved within scope.
- Running operations have owners/leases or enter recovery.
- Job checkpoints and input references are preserved.
- Success is recorded only when postconditions have evidence.

### Business Invariants

A catalog migration might preserve exact record counts yet fail business invariants if the payment service's owner is misassigned, a dependency edge is reversed, or a database provisioning operation is marked successful before an endpoint exists. Write invariants in terms of business meaning, not just database structure.

## 6. Defining the Source of Truth for Each Field

Before mapping, create a field ownership matrix.

| Field | Suggested source of truth | Observation/reconciliation source |
| --- | --- | --- |
| Service ID | Catalog identity registry | Git metadata, runtime labels |
| Owner team | Identity/catalog governance | Directory/group memberships |
| Description/tags | Catalog or repo metadata per policy | Catalog API |
| Declared runtime profile | Git/workload spec | Deployment manifest |
| Observed runtime profile | Controller/provider | Runtime inventory |
| Image digest | Artifact registry/deployment spec | Runtime container status |
| Operation state | Workflow/operation store | Worker events, provider readback |
| Approval status | Governance workflow | Audit records |
| Provider resource ID | Provider API/controller state | Cloud inventory |
| Exception expiry | Governance record | Policy engine |
| Job checkpoint | Job engine/durable checkpoint store | Execution logs |

A field can have multiple cached copies. Only one authority can decide its value; copies must track source references, revisions, and last-synced timestamps.

### Avoid "Last Write Wins" for Metadata

If an owner is updated in Git and the catalog concurrently, the latest timestamp does not prove which change is authoritative. Establish authority rules: for instance, ownership changes only through the directory-backed catalog workflow, while Git only references the owner ID. Conflicts must be surfaced and resolved per policy.

## 7. Identity Mapping and Preserving Identifiers

Moving between two systems often changes ID formats. An old catalog might use integer IDs, while the new catalog uses URNs or compound keys.

### Requirements

- Preserve stable external IDs if contracts allow.
- Store old ID → new ID mappings.
- Never reuse old IDs for different resources.
- Handle collisions and namespaces.
- Maintain aliases/references during the migration window.
- Migrate all relationships and foreign keys.
- Record provenance pointing to the source system.
- Support reverse lookups for historical investigations.

### Illustrative Mapping Record

~~~yaml
source:
  system: catalog-v1
  entityType: service
  id: "svc-004281"
target:
  system: catalog-v2
  entityType: Component
  id: component:default/orders-api
mapping:
  migrationId: catalog-move-2026-12
  mappedAt: "2026-12-01T11:00:00Z"
  method: explicit-registry-map
  verified: true
~~~

Never construct target IDs by truncating strings or slugifying display names if collisions could happen. Display names can change; identities must remain stable.

## 8. Schema Mapping and Semantics Mapping

Schema mapping translates fields from an old structure to a new one. Semantics mapping ensures equivalent meaning, not just renamed keys.

| Source field | Target field | Transformation | Verification |
| --- | --- | --- | --- |
| `team_slug` | `ownerRef` | Resolve via team registry | Owner exists and is active |
| `service_name` | `metadata.name` | Normalize per naming policy | Unique within namespace |
| `runtime_class` | `runtimeProfileRef` | Lookup compatibility mapping | Profile is supported |
| `is_live` | `lifecycle.status` | Rule-based boolean mapping | Do not infer runtime `Ready` |
| `last_deploy` | `lastDeploymentAt` | Parse timezone and format | Compare with source timestamp |
| `cluster_name` | `providerRef` | Resolve cluster identity | Matches provider inventory |
| `job_state` | `operation.phase` | State transition mapping | State semantics equivalent |

### Edge Cases to Handle Explicitly

- Null is different from an empty string.
- Unknown enums must never map to success.
- Timestamps must preserve timezone and precision.
- Units must be explicitly converted.
- Legacy booleans may conflate multiple distinct states.
- Many-to-many relationships require cardinality checks.
- Deprecated fields may lack target equivalents.
- Sensitive fields require redaction or exclusion per retention policy.

If semantics cannot be safely mapped, place the record in `UNMAPPED`/`REVIEW_REQUIRED` and route it to an exception queue. Never invent defaults that alter permissions or operational state.

## 9. Phased Metadata Migration Plan

A verifiable workflow typically includes:

1. **Discover:** inventory records, schemas, relationships, consumers, and owners.
2. **Classify:** identify sources of truth, sensitivity, criticality, and transformations.
3. **Design:** write mappings, invariants, error handling, and rollback strategies.
4. **Snapshot:** capture a consistent snapshot and watermark.
5. **Dry-run:** run transforms on samples/copies and generate reports.
6. **Backfill:** migrate data in batches with checkpoints.
7. **Shadow-read:** read source and target in parallel and compare outputs.
8. **Reconcile:** fix mismatches with owners and audit logs.
9. **Cutover:** switch readers/writers in order.
10. **Observe:** monitor drift, errors, and downstream behavior.
11. **Retire:** decommission the old source after the retention/recovery window.

~~~mermaid
flowchart TD
    A[Discover and inventory] --> B[Define mapping and invariants]
    B --> C[Snapshot with watermark]
    C --> D[Dry-run and validate]
    D --> E[Backfill target]
    E --> F[Shadow-read and compare]
    F --> G{Invariants pass?}
    G -->|No| H[Reconcile and repeat]
    H --> F
    G -->|Yes| I[Cut over readers/writers]
    I --> J[Observe and verify]
    J --> K[Retire source after recovery window]
~~~

Do not delete the source immediately after backfilling completes. You need an observation window under real traffic and operations.

## 10. Consistent Snapshots, Watermarks, and Change Capture

If the source continues accepting writes during migration, a point-in-time snapshot will quickly become stale.

### Three Common Approaches

- **Maintenance freeze:** temporarily pause writes during cutover; simple, though it may cause downtime.
- **Snapshot + change data capture (CDC):** copy a snapshot first, then apply changes from logs in order.
- **Dual-write:** application writes to both source and target; prone to inconsistency without transactions/outbox and reconciliation.

### Watermarks

A watermark marks the point covered by the source snapshot. Examples:
- Database transaction/log sequence number (LSN).
- Event stream offset.
- Catalog revision.
- Monotonic update sequence.

The migration must know exactly how far the snapshot covers and how far CDC has applied. Wall-clock timestamps alone are often insufficient due to clock skew, transaction commit ordering, and same-timestamp updates.

### Snapshot Consistency

For databases, use consistent snapshots and proper transaction isolation. Across multiple sources, you may need a cutover barrier or version vector to capture consistent state across systems. Do not claim a system-wide consistent snapshot if sources were captured at different times without reconciliation.

## 11. Idempotency and Checkpoints for Migrations

Migration jobs can retry due to network timeouts, worker restarts, or quotas. Every step must be re-runnable without duplicating or corrupting data.

### Idempotent Transforms

A transform should identify target records using stable source IDs and migration versions. On retry:
- If target does not exist, create it.
- If target holds the same source revision, verify and skip.
- If target holds a newer revision, do not blindly overwrite.
- If target contains incompatible differences, raise a conflict.
- Commit results by batch/checkpoint.

### Checkpoint Record

~~~yaml
migrationId: catalog-move-2026-12
partition: services-0004
sourceWatermark: "lsn:0000A91F"
lastSourceId: "svc-004281"
processed: 500
created: 472
updated: 18
skipped: 7
failed: 3
targetRevision: "catalog-rev-8821"
updatedAt: "2026-12-01T11:30:00Z"
~~~

Checkpoints must be committed only after the target batch is durable. Saving a checkpoint before data commits can cause retries to skip unsaved records. Saving data before the checkpoint means retries may revisit records, which idempotency handles safely.

### Batch Sizing

Choose batch sizes based on API rate limits, database locks, payload sizes, retry costs, and reconciliation times. Small batches resume easily but add overhead; large batches move faster but carry larger failure blast radii. Measure throughput and error rates in dry-run/canary before scaling up.

## 12. Migrating In-Flight Work State

Static metadata is easier to migrate than operations currently in `RUNNING`, because running operations hold side effects and active resource creation.

### Classify Operations Before Cutover

- Terminal: `SUCCEEDED`, `FAILED`, `CANCELLED`, `TIMED_OUT`.
- Queued: waiting for a worker.
- Running: worker holds a lease and may have created side effects.
- Retry wait: scheduled for retry.
- Blocked: waiting on approvals/dependencies.
- Unknown: unclear what the provider/worker has done.

### Strategy by State

| Source state | Strategy |
| --- | --- |
| Terminal | Copy history, status, timestamps, and evidence; never re-run |
| Queued | Transfer queue record with idempotency key and scheduling metadata |
| Running | Drain, checkpoint, or perform controlled lease handoff |
| Retry wait | Preserve retry count, next-attempt time, and error classification |
| Blocked | Transfer dependency/approval references and owners |
| Unknown | Reconcile with provider before deciding to retry or terminate |

Never copy `RUNNING` to `RUNNING` in the target system without transferring the corresponding worker lease/ownership. Two workers believing they own the same operation can create duplicate resources.

## 13. Leases, Fencing Tokens, and Worker Ownership

A lease grants a worker temporary ownership of an operation. However, lease expiration does not prove the old worker stopped; the process might have experienced a network partition and resumed executing.

### Fencing Tokens

Every time an operation is claimed, issue a monotonically increasing token. The provider adapter or state store only accepts side effects carrying the latest token.

~~~text
Operation op-123
  Worker A claims lease -> fencing token 41
  Worker A loses network; lease expires
  Worker B claims lease -> fencing token 42
  Worker B performs update with token 42 -> accepted
  Worker A resumes with token 41 -> rejected as stale
~~~

Fencing tokens must be validated where side effects commit, not just in worker memory. If a provider API lacks token support, use idempotency keys, conditional updates/ETags, or reconciliation to reduce risk.

### Handoff During Migration

1. Stop accepting new operations into the source queue.
2. Wait for running operations to reach checkpoints or safe points.
3. Revoke/expire leases per protocol.
4. Confirm old workers can no longer commit.
5. Transfer operations and attempt metadata.
6. Issue new leases/tokens to target workers.
7. Resume from checkpoints or reconcile with providers.
8. Verify side effects were not duplicated.

Do not kill a running worker and assume state is safe. Without checkpoints or handoff support, you may need to wait for jobs to finish or move them to a recovery queue.

## 14. Status Mapping Must Preserve Semantics

An older system might only have `DONE`, `ERROR`, and `IN_PROGRESS`, whereas the new system uses a more granular state machine.

### Do Not Guess Mappings

| Legacy state | Suggested target state | Condition |
| --- | --- | --- |
| `NEW` | `SUBMITTED` | Request durably recorded |
| `WAITING` | `QUEUED` or `BLOCKED` | Distinguish waiting on worker vs. dependency |
| `IN_PROGRESS` | `RUNNING` or `UNKNOWN` | Use `RUNNING` only with active lease/worker evidence |
| `DONE` | `SUCCEEDED` | Completion evidence and postconditions present |
| `ERROR` | `FAILED` | Terminal failure; map differently if retryable |
| `CANCELLED` | `CANCELLED` | Cancellation halted side effects |
| `TIMEOUT` | `TIMED_OUT` or `UNKNOWN` | Verify if provider operation is still running |
| `PARTIAL` | `PARTIALLY_SUCCEEDED`/`RECONCILING` | Partial side effects committed |

### Retain Both Legacy and Mapped Status

Store:
- Original `sourceState`.
- Mapped `targetPhase`.
- `mappingRuleVersion`.
- `migrationId`.
- `evidenceRefs`.
- `mappedAt`.
- `confidence` or `verificationStatus`.

That way, if a mapping rule is corrected, target states can be recomputed without losing the original state.

## 15. State Transition Versioning

A state machine is also a versioned contract. Adding states, changing terminal states, or altering transitions can affect old workers, dashboards, and automation.

### Example Transition Rules

~~~text
SUBMITTED -> ACCEPTED
ACCEPTED  -> QUEUED | BLOCKED | REJECTED
QUEUED    -> RUNNING | CANCELLED
RUNNING   -> SUCCEEDED | RETRY_WAIT | FAILED | CANCELLING | UNKNOWN
RETRY_WAIT -> RUNNING | FAILED | CANCELLED
BLOCKED   -> QUEUED | CANCELLED | FAILED
CANCELLING -> CANCELLED | UNKNOWN
UNKNOWN   -> RECONCILING
RECONCILING -> SUCCEEDED | FAILED | RETRY_WAIT | MANUAL_REVIEW
~~~

This is an example. Every transition needs an actor, precondition, expected generation/version, and event record. Never allow clients to send `phase: SUCCEEDED` directly to mutate operation state.

### Protect Terminal States

A late `RUNNING` event arriving after `SUCCEEDED` must never revert an operation back to `RUNNING`. Use sequence numbers/generations, compare-and-set, or transition validation. If a post-terminal correction is needed, record a separate correction/reconciliation event with auditing rather than erasing history.

## 16. Event Ordering, Duplicates, and Stale Updates

Distributed systems typically deliver events at least once, meaning duplicates or out-of-order deliveries occur. Migrations do not eliminate these properties.

### What Every Status Event Should Carry

- Operation ID / resource ID.
- Unique event ID.
- State sequence/version.
- Attempt number.
- Worker/fencing token.
- Event type and schema version.
- `occurred-at` and `recorded-at` timestamps.
- Correlation/causation IDs.
- Source system and migration lineage.

### Processing Rules

- Deduplicate by event ID.
- Reject or quarantine stale sequence numbers.
- Do not rely on timestamps alone for ordering guarantees.
- Validate transitions before applying.
- Retain raw events within audit/retention scope.
- Reconcile if sequence gaps appear.
- Separate event arrival time from business occurrence time.

### Sequence Example

If the target already received sequence 18 `SUCCEEDED` and a delayed sequence 16 `RUNNING` event arrives, the target skips the state mutation while optionally storing the raw event for audit. If sequence 20 arrives while 19 is missing, the operation can enter `RECONCILING` to fetch a fresh snapshot from the source/provider.

## 17. Transactional Outbox and Dual-Write

When a service updates a database and emits an event, one action can succeed while the other fails.

### Transactional Outbox

Within a single transaction:
1. Update the operation/resource record.
2. Insert the outbox event.
3. Commit the database transaction.
4. A publisher reads the outbox and emits the event.
5. Consumers deduplicate events and update projections.

This reduces cases where DB state changes while events are lost. It does not by itself guarantee end-to-end exactly-once processing; consumers still need idempotency.

### Dual-Write Between Source and Target

If a migration writes concurrently to two catalogs, one write can succeed while the other fails. Alternatives include:
- Single writer + CDC replication.
- Outbox + target projector.
- Write-through orchestrator with retries/reconciliation.
- Temporary freeze and final delta sync.

Never let two systems act as simultaneous authorities without a conflict policy. If dual-write is unavoidable, explicitly specify ordering, idempotency, retries, and conflict resolution.

## 18. Metadata Relationships and Graph Integrity

A service catalog is a graph: components, APIs, resources, teams, systems, domains, and dependencies. Migrating nodes while forgetting edges leaves a catalog that appears full of records yet lacks topology.

### Relationships to Verify

- Service → owner/team.
- Service → system/domain.
- Service → API/event.
- Workload → runtime profile/provider.
- Service → database/queue.
- Operation → resource/service.
- Resource → environment/cluster/region.
- Approval → operation/change.
- Exception → policy/resource/owner.
- Repository → source template/version.

### Graph Migration

1. Migrate entity identities first.
2. Build the old-to-new ID map.
3. Migrate relationships once target nodes exist.
4. Check for dangling edges and duplicate edges.
5. Check cardinality and direction.
6. Rebuild indexes/search projections.
7. Compare dependency graphs before and after.

An inverted `dependsOn` edge can break impact analysis. Relationships must have documented semantics, not just pairs of IDs.

## 19. Migrating Sensitive-Classified Metadata

Metadata may include owner emails, endpoints, data classifications, secret references, or internal topology. Moving to a new system must preserve proper access controls.

### Security Controls

- Classify fields before copying.
- Migrate only secret references/IDs; never export secret values unnecessarily.
- Preserve RBAC/ABAC scopes and tenant boundaries.
- Validate target permissions before cutover.
- Encrypt data in transit and at rest per policy.
- Audit reads, exports, transforms, and writes.
- Redact payloads/logs.
- Never broaden visibility when changing namespaces/projects.
- Retain source snapshots per retention policy.
- Purge temporary copies via approved procedures.

### Ownership Data

If `ownerRef` points to a group that no longer exists, do not map it to a default group. Route it to `OWNER_REVIEW_REQUIRED`, notify governance, and prevent critical resources from receiving wrong ownership.

## 20. Migration Dry-Runs and Previews

Dry-runs uncover mapping errors before modifying the target.

### What Reports Should Show

- Total records and relationships.
- Created/updated/unchanged/skipped counts.
- Invalid fields and unknown enum values.
- ID collisions.
- Missing owners/dependencies.
- Status mapping ambiguities.
- Sensitive fields excluded/redacted.
- Expected API/provider calls.
- Estimated duration and throughput.
- Records requiring manual review.
- Source snapshot/watermark.

### Do Not Test Only Random Samples

Sample intentionally across:
- Every resource type.
- Every lifecycle/status.
- Every owner/team/environment.
- Legacy/edge-case schemas.
- High-criticality services.
- Many-to-many relationships.
- Records with exceptions/approvals.
- Operations in queued/running/unknown states.

After sampling, run a full dry-run and review error distributions. For any record group that fails mapping, make an explicit decision: block, quarantine, or apply an approved transformation.

## 21. Verification: Proving Target Equivalence via Invariants

No single comparison check works for all metadata.

### Verification Layers

| Layer | Checks |
| --- | --- |
| Structural | Counts, required fields, uniqueness, nullability |
| Referential | Foreign keys, graph edges, owner/resource refs |
| Semantic | State mapping, units, defaults, lifecycle meaning |
| Temporal | Timestamps, event order, history continuity |
| Operational | Provider resource exists, job state, worker leases |
| Security | Access scopes, secret refs, auditing |
| Business | Service ownership, deployability, operation outcomes |

### Reconciliation Counts

Compare across resource type, owner, environment, and status. Matching total record counts is insufficient if records were misclassified. Use count vectors rather than a single total.

### Hashes/Checksums

Compute canonical hashes across selected fields:
- Normalize field ordering.
- Normalize timestamps/units per contract.
- Exclude volatile fields like `updatedAt` if not part of comparison.
- Exclude secrets from public hash reports.
- Record algorithm, canonicalization version, and source snapshot ID.

Hash mismatches must be classified: legitimate transformation, expected default, missing data, or corruption.

## 22. Semantic Verification and Business Invariants

A migration can pass structural validation while failing semantics.

### Example Invariants

- Critical service counts per team do not change outside approved changes.
- Every production service has an active owner or explicit exception/orphan status.
- Workload desired profiles remain unchanged across migration.
- `SUCCEEDED` operations have provider resource IDs and postcondition evidence.
- `CANCELLED` operations have no active workers or unhandled orphan resources.
- Job checkpoints never exceed input watermarks.
- Event consumer offsets never regress or skip messages.
- Approvals bind to the right operations and approvers.
- Exception scopes never widen compared to the source.
- Dependency relationships are neither lost nor inverted.

### Reconciliation Output

Every mismatch needs:
- Record/resource ID.
- Source/target value references.
- Violated invariant.
- Severity.
- Owner.
- Proposed action.
- Resolution evidence.
- Timestamp and audit reference.

Never automatically "fix" every mismatch by overwriting target from source; the target may have already received legitimate updates after the snapshot.

## 23. Shadow-Read and Dual-Read Verification

Shadow-read sends the same logical read to both source and target while returning only one result to the user. The other result is used for comparison.

### Workflow

1. Select cohorts and fields eligible for comparison.
2. Read source at its snapshot/revision.
3. Read target at the corresponding mapped revision.
4. Canonicalize values.
5. Compare structural and semantic fields.
6. Classify mismatches and emit metrics.
7. Ensure the shadow path triggers zero side effects.

### Dual-Read During Cutover

When the target becomes primary, you can temporarily fall back to the source if the target misses data. Avoid letting silent fallbacks hide migration defects. Emit metrics, set alerts, and enforce a deadline to remove fallback paths once stable.

## 24. Cutover: Shifting Source of Truth and Write Authority

Cutover is the moment authoritative control changes hands. Define the exact order in which readers and writers switch.

### Sample Cutover Sequence

1. Announce freeze/cutover window.
2. Block unrelated schema changes.
3. Capture final source watermark.
4. Apply final CDC/delta.
5. Verify invariants and clear reconciliation backlog.
6. Quiesce source writers.
7. Switch readers to target.
8. Enable target writer.
9. Verify new writes and observed status.
10. Monitor errors and drift.
11. Keep source read-only throughout the recovery window.
12. Retire source after sign-off.

### Avoiding Split-Brain

Never let source and target accept independent writes post-cutover. If failback is needed, use a verified reverse-replication/merge process with explicit writer authority. A DNS switch or config flag alone does not prove all clients stopped writing to the source.

## 25. Rollback and Roll-Forward for Metadata Migrations

Rollback is generally safe before the target accepts new writes. Post-cutover, the target may hold new data absent from the source.

| Phase | Typical recovery approach |
| --- | --- |
| Dry-run | Fix mapping, re-run |
| Backfill pre-cutover | Delete/quarantine target batch by migration ID or resume |
| Shadow-read | Keep source primary, fix target, re-compare |
| Reader cutover, writers still frozen | Revert readers to source if final delta caused no data loss |
| Target writer enabled | Usually requires reverse sync or roll-forward |
| Source retired | Restore from snapshot/backup or recover per data migration contract |

### What a Recovery Plan Needs

- Last known good snapshot/watermark.
- Current writer authority.
- Target/source revisions.
- Delta direction and conflict policy.
- Operation/job leases.
- Provider resources already created.
- Audit trail.
- Stop conditions and decision owner.
- Reconciliation procedure.

Never delete a target batch if operations have already provisioned external resources. Metadata rollback does not automatically delete real infrastructure; resource lifecycles require separate compensation or reconciliation.

## 26. Job Status Migration and Retry Semantics

Operation/job status must preserve attempt history and retry policies.

### Key Fields

- Operation ID and parent/correlation ID.
- State and state sequence.
- Attempt number / maximum attempts.
- Retryable / non-retryable classification.
- Next retry time / backoff policy.
- Started/updated/completed timestamps.
- Worker/lease/fencing token.
- Checkpoint/progress.
- Input/output references.
- Provider operation/resource IDs.
- Error code, safe message, and evidence.
- Cancellation request and completion state.

### Never Reset Attempt Counts When Switching Systems

If a job has already retried 4 times out of a max of 5, resetting attempts to 0 can let it execute several more times, causing duplicate side effects. Preserve retry budgets and history. If the target engine uses different retry semantics, map explicitly and obtain approval for the new behavior.

### Retry Classification

- Transient: network timeout, rate limit, temporary provider failure.
- Permanent: invalid intent, unsupported capability, authorization denied.
- Unknown outcome: request may have succeeded at the provider while the response was lost.
- Manual recovery: requires human handling or external dependencies.

Unknown outcomes must be queried/reconciled before retrying. Never treat a timeout as proof the provider did not create the resource.

## 27. Migrating Jobs with Checkpoints and Progress

A long job can run for hours or days. Simply copying `RUNNING` is not enough.

### What a Checkpoint Needs to Describe

- Input dataset/version/watermark.
- Last completed unit/partition.
- Output commit reference.
- Progress units and total.
- Already committed side effects.
- Retry-safe boundaries.
- Resume token / state format version.
- Code/artifact digest.
- Runtime dependencies.
- Timestamp and checkpoint checksum.

### Safe Points

Hand off only at safe points where the job can resume without duplicating or skipping work. If a job lacks checkpoints, you can:
- Wait for completion before cutover.
- Cancel and restart if side effects are idempotent.
- Build compensation/reconciliation.
- Keep old workers handling that cohort during transition.

### Checkpoint Compatibility

Checkpoints serialized by old code may be unreadable by new code. Version checkpoint schemas and provide converters or maintain worker compatibility for legacy checkpoints. Never deserialize untrusted payloads arbitrarily.

## 28. Job Queue Migration

Queue migrations can use broker bridges, mirrored topics, or drain-and-switch.

### Drain-and-Switch

1. Stop publishing new messages to the old queue.
2. Wait for consumers to drain backlog down to 0 or a known threshold.
3. Switch publishers to the new queue.
4. Verify consumer group offsets and subscriptions.
5. Resume producers/consumers by cohort.
6. Keep the old queue read-only through the replay window.
7. Retire after DLQs/archives are handled.

### Mirror/Bridge

You can mirror messages to the new queue during transition. Requires:
- Stable message IDs.
- Partition/key mappings.
- Ordering guarantees.
- Duplicate detection.
- Schema compatibility.
- Offset/watermark mappings.
- DLQ/replay policies.

Mirroring can create duplicates; consumers must be idempotent. Never artificially advance offsets or drop messages just to make numeric offsets match across queues.

## 29. Auditing and Lineage for Every Migration

Every data and state change must be traceable back to its source and rules.

### Migration Audit Record

~~~yaml
migrationId: catalog-move-2026-12
artifact: service-catalog
source:
  system: catalog-v1
  snapshot: snapshot-2026-12-01-01
  watermark: revision-8801
target:
  system: catalog-v2
  schemaVersion: catalog/v3
  revision: revision-8821
transform:
  mappingVersion: catalog-map/v2
  codeDigest: sha256:MIGRATOR_DIGEST
verification:
  structural: PASS
  semantic: PASS
  relationships: PASS
  security: PASS
  observedAt: "2026-12-01T12:00:00Z"
actor:
  type: service
  id: migration-controller
~~~

Never write secret values, raw customer payloads, or sensitive tokens into audit logs. Use references and access-controlled evidence.

### Lineage to Preserve

- Source system/record/revision.
- Transform rule version.
- Migrator image/code digest.
- Migration operation ID.
- Target record ID/revision.
- Verification results.
- Manual corrections/approvers.
- Timestamps and actor identities.

If a mapping rule changes, lineage identifies exactly which records need reprocessing and with what logic.

## 30. APIs for Metadata and Operation Migration

A self-service API can expose migration workflows, provided it exposes state clearly.

### Illustrative API Shape

~~~text
POST /v1/migrations
GET  /v1/migrations/{migrationId}
POST /v1/migrations/{migrationId}/validate
POST /v1/migrations/{migrationId}/apply
POST /v1/migrations/{migrationId}/pause
POST /v1/migrations/{migrationId}/resume
GET  /v1/migrations/{migrationId}/reconciliation
GET  /v1/operations/{operationId}/history
~~~

### Required Contract

- Idempotency keys for create/apply.
- Expected source/target revisions.
- Owner authorization and scope.
- Dry-run/plan output.
- Async operation IDs and polling/event subscriptions.
- State transition semantics.
- Retry/cancel/pause behavior.
- Conflict/error reason codes.
- Audit and evidence references.
- Rate limits and quotas.

`POST apply` returning HTTP 202 does not mean the migration succeeded. Clients must track the operation to a terminal state and inspect the verification summary.

## 31. Observability During Migration

Measure both progress and quality.

### Suggested Metrics

- Records discovered/processed/created/updated/skipped/failed.
- Relationship counts and dangling edges.
- Batch throughput and latency.
- Checkpoint age and resume counts.
- Source/target watermark lag.
- CDC lag and duplicate event counts.
- State mapping distributions.
- Unknown/unmapped status counts.
- Running jobs handed off/paused/reconciled.
- Lease expirations and stale worker rejections.
- Provider orphan resource counts.
- Reconciliation mismatch counts/ages.
- Shadow-read mismatch rates.
- Target API error rates.
- Migration completion and recovery durations.

### What Dashboards Should Display

- Migration phase and current owner.
- Source/target snapshots/watermarks.
- Batch progress and estimated remaining work.
- Before/after state distributions.
- Failed/unmapped records and remediation.
- Active leases/worker attempts.
- Verification gates.
- Cutover readiness.
- Rollback/roll-forward status.

Do not use a single progress percentage as a success indicator. Having 99% of records copied while the remaining 1% are critical payment services makes cutover unsafe.

## 32. Data Retention and Deleting the Old Source

Post-cutover, the old source generally needs to be retained through a recovery/audit window.

### What to Determine

- Retention period by data classification.
- Legal/audit holds.
- Backup/snapshot expirations.
- Read-only access and approvers.
- Encryption key lifecycles.
- PII/secret deletion requirements.
- Consumer access to historical operation records.
- Disaster recovery restore paths.
- Evidence retention for compliance.

### Controlled Source Retirement

- Block new writes.
- Maintain read-only access if policy allows.
- Verify backups/restores.
- Verify target coverage and reconciliation.
- Revoke credentials/service accounts.
- Tear down replication/CDC.
- Delete temporary exports/snapshots per retention.
- Update catalogs/docs/runbooks.
- Store a decommission record.

Do not retain sensitive data indefinitely simply for rollback convenience. Recovery windows and retention must balance risk, legal obligations, and privacy.

## 33. Case Study: Moving Catalog and Operation Status to a New Control Plane

**Context:** An IDP has catalog v1 and an older workflow engine. The platform wants to migrate to catalog v2 and a new operation API. Catalog v1 has 2,400 service/resource records; the workflow store holds 180 terminal operations, 23 queued, 7 running, and 4 unknown.

### Step 1 — Inventory and Sources of Truth

The team establishes:
- Ownership comes from the directory-backed team registry.
- Declared runtime profiles come from Git/workload specs.
- Observed runtime state comes from providers/controllers.
- Operation state comes from the workflow engine.
- Approval state comes from the governance service.

Do not use the old catalog's `is_live` field as runtime `Ready`, as its semantics merely meant the service had once been deployed.

### Step 2 — Mapping and Invariants

- Preserve stable service IDs via a mapping table.
- Convert `team_slug` to `ownerRef`.
- Convert runtime classes to profile references using the compatibility registry.
- Preserve legacy operation states and map them to target phases.
- Migrate relationships after entities exist.
- Place unresolved owners into a review queue.

### Step 3 — Dry-Run and Snapshot

Take a consistent snapshot, recording the catalog revision and workflow watermark. The dry-run uncovers 12 duplicate service names, 9 missing owner refs, 3 invalid profile aliases, and 2 operation states with unclear semantics. These records are triaged rather than defaulted automatically.

### Step 4 — Backfill Metadata

Run checkpointed batches. The target catalog stores source IDs, mapping versions, and lineage. Shadow-reads compare owners, relationships, lifecycles, and runtime references. The team resolves mismatches with owner approval.

### Step 5 — Hand Off Operations

- 180 terminal operations are copied with history/evidence without re-running.
- 23 queued operations transfer with idempotency keys and next-attempt times.
- 7 running operations drain to checkpoints or wait for completion.
- 4 unknown operations query the provider and enter reconciliation; no blind retries.

### Step 6 — Cutover

Halt source writes, apply the final delta, verify graph/invariants, and switch portal/API readers to catalog v2 and the new operation API. Target becomes the sole writer. Source remains read-only through the recovery window.

### Step 7 — Verification and Retirement

- Counts and state distributions reconcile across resource types.
- Owner/relationship invariants pass.
- Provider readbacks confirm operation success.
- Queued/running operations resume from accurate checkpoints/leases.
- Zero duplicate provisioned resources.
- Dashboards display observed state and migration lineage.
- Post recovery window, retire source workflow/catalog per retention policy.

### Completion Evidence

The migration receives sign-off only when structural, semantic, operational, and security verifications all pass; unknowns have resolutions/exceptions; and service owners confirm critical services.

## 34. Anti-Patterns When Migrating Metadata and Job Status

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Copying all fields and calling it migration | Incorrect semantics/ownership | Source-of-truth and mapping contracts |
| Using service names as identities | Collisions and broken references | Stable ID mappings |
| Mapping unknown states to `SUCCEEDED` | False success reporting | `UNKNOWN`/`REVIEW_REQUIRED` |
| Copying `RUNNING` without handing off leases | Two workers run the same operation | Leases/fencing/checkpoints |
| Resetting retry counts | Excessive duplicate side effects | Preserve attempt history/budgets |
| Using timestamps to resolve all conflicts | Clock skew and stale writes | Sequences/generations/authority |
| Dual-writing without reconciliation | Source/target drift | Outbox/CDC/single writer |
| Checkpointing before data commits | Dropped records after crashes | Commit data then checkpoint |
| Comparing only total record counts | Missed graph/state errors | Dimensional counts and invariants |
| Marking success from worker exit code | Provider resource may not be ready | Postconditions / provider readback |
| Cutting over with unknown operations remaining | Duplicate resources or lost jobs | Reconcile or quarantine first |
| Deleting source immediately after copy | Unable to recover/investigate | Recovery window and retention |
| Writing status from user input | Forged statuses | Controller-owned status/evidence |
| Unversioned mapping rules | Non-reproducible transforms | Mapping versions and lineage |

## 35. Verifiable Migration Checklist

### Discovery and Design

- [ ] Identify metadata types, operation states, and consumers.
- [ ] Define sources of truth per field.
- [ ] Store stable identities and old-to-new mappings.
- [ ] Version schema/semantics mappings.
- [ ] Document structural, semantic, operational, security, and business invariants.
- [ ] Define review workflows for unknown/unmapped values.
- [ ] Define lease/checkpoint/handoff strategies for running jobs.

### Execution

- [ ] Capture consistent snapshots and watermarks.
- [ ] Dry-run reports counts, collisions, missing refs, and status ambiguities.
- [ ] Transforms are idempotent and checkpointed.
- [ ] CDC/outbox/dual-writes have ordering and reconciliation policies.
- [ ] Worker ownership uses leases/fencing where required.
- [ ] Retries, duplicate events, and stale statuses are handled.
- [ ] Audit/lineage records source, mapping version, and target revision.

### Verification and Cutover

- [ ] Structural counts/uniqueness/nullability pass.
- [ ] Relationship graph has no unexpected dangling/duplicate edges.
- [ ] Desired/observed/operation/approval states remain separated.
- [ ] Business invariants and provider postconditions pass.
- [ ] Shadow-read mismatches are resolved.
- [ ] Unknown operations are reconciled or quarantined.
- [ ] Source writers are quiesced and target is the sole writer.
- [ ] Rollback/roll-forward plans reflect current writer authority and watermarks.

### Post-Migration

- [ ] Dashboards monitor drift, errors, and operation statuses.
- [ ] Source remains read-only through the recovery window.
- [ ] Retention, backup/restore, and access controls are verified.
- [ ] Temporary exports/secrets are handled per policy.
- [ ] Catalog, runbooks, and ownership are updated.
- [ ] Source retirement has approvals and audit logs.
- [ ] Post-migration review captures lessons and corrective actions.

### Self-Check Questions

1. Why is metadata migration about migrating meaning, not just copying fields?
2. How does a source of truth differ from observed state?
3. Why cannot a `RUNNING` operation simply be copied to the target and resumed?
4. What problem do fencing tokens solve when an old worker recovers after lease expiration?
5. Why are timestamps alone insufficient to handle event ordering?
6. When should checkpoints be committed relative to batch data?
7. How do you distinguish `FAILED` from `UNKNOWN` when a provider response is lost?
8. Why must the relationship graph be migrated after the identity map exists?
9. Which invariants must be checked before cutover?
10. When does rolling back a metadata migration stop being simple?
11. Why does `POST apply` returning HTTP 202 not mean the migration succeeded?
12. What evidence allows safe retirement of the source catalog/workflow?

**Conclusion:** Verifiable migration of metadata and work state requires preserving identity, ownership, relationships, provenance, state transitions, retry history, and evidence of actual state. An IDP needs a source-of-truth matrix, versioned schema/state mappings, snapshots/watermarks, idempotent batch migrations, checkpoints, leases/fencing for in-flight jobs, reconciliation, and invariant-based verification. Switch writer authority only after the target reconciles structurally, semantically, operationally, and securely; retain the source per recovery/retention policies before retiring it. When state is treated as a contract backed by lineage and evidence, the platform can swap catalog or workflow engines without creating false successes, duplicate jobs, or orphaned resources.
