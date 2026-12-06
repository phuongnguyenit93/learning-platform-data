# Rolling Back Platform Versions Without Losing Resource State

## 1. Why Can Rolling Back the Platform Lose Resource State?

An **Internal Developer Platform (IDP)** helps developers self-create services, provision resources, and deploy through standardized paths. The platform typically consists of a portal, self-service APIs, workflow engines, controllers/operators, runtime profiles, policies, provider adapters, and state-management services. While these components are being upgraded, the resources they manage continue to exist: clusters, namespaces, databases, buckets, queues, volumes, identity bindings, network routes, and application workloads.

Suppose the Platform Team upgrades the control plane from version 4 to version 5. The new release updates resource schemas, changes how operation state is stored, and adds metadata for database bindings. After rolling out, the controller repeatedly mis-reconciles a set of resources; the team wants to revert to version 4. Simply redeploying the old image can fail because the old controller may not parse the new schema, migrations may have altered storage formats, providers may have provisioned new resources, or the state backend may have incremented revisions. If the old controller sees a resource absent from its expected state, it might create duplicates or delete it by mistake. If a migration modified a database or volume, rolling back the binary cannot automatically reverse the data.

**Rolling back platform software does not mean rolling back resource state.** The goal is to restore platform capabilities and behavior while preserving resource identities, data, provider resources, ownership, operation history, and desired state. Achieving this requires knowing where state lives, which component owns it, which versions can read/write it, and what side effects have already occurred.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish rolling back the control plane, runtime, provider adapters, and resource/data state.
2. Identify state ownership, sources of truth, and compatibility boundaries.
3. Assess rollback safety from schemas, APIs, controllers, and provider behavior.
4. Prepare snapshots, backups, state locks, migration ledgers, and recovery evidence.
5. Halt reconciliation or rollouts cleanly without abandoning in-flight resource creation.
6. Choose rollback, roll-forward, restore, or compensation based on state type.
7. Restore dependencies in order and verify resources are neither duplicated nor accidentally deleted.
8. Design rollback rehearsals, observability, and post-incident reviews.

## 2. Distinguishing Platform Version from Resource State

A platform release can change many components, each holding a different relationship to state.

| Component | Examples | Related state | Risks on rollback |
| --- | --- | --- | --- |
| Portal/UI | Developer portal, catalog frontend | Caches, user preferences | Broken UI rendering or incompatible API calls |
| Self-service API | Workload/provisioning APIs | API contracts, operation records | Old clients fail to interpret new responses/states |
| Control plane | Workflow engine, reconcilers | Desired state, workflow database | Old controller misinterprets new state |
| CRD/schema | Resource definitions, conversion webhooks | Persisted resource objects | Incompatible storage versions or fields |
| Runtime | Kubernetes, node images, container runtimes | Pods, volumes, node state | Unsupported downgrades or workload disruption |
| Provider adapter | Cloud/database/network adapters | External resource IDs and state mappings | Duplicate creations, orphans, or destructive updates |
| Policy engine | Admission/authorization rules | Policy bindings, exceptions | Resources denied or guardrails loosened |
| State backend | IaC state, metadata databases | Resource mappings, serials/revisions | State locks/conflicts or lost mappings |
| Data services | Databases, brokers, object storage | Durable application data | Data formats/schemas cannot downgrade |

A single umbrella IDP version number is insufficient to decide rollback safety. You need a component matrix detailing individual component versions, schema versions, provider compatibility, and managed resource kinds.

## 3. Resource State Lives in Many Places

State can reside across platform databases, Kubernetes APIs, IaC backends, cloud providers, database engines, and applications. No single rollback button covers all of them.

### State Layers

- **Declared state:** desired configuration in Git or self-service requests.
- **Control-plane state:** operations, reconciliation cursors, ownership mappings, and resource lifecycles.
- **IaC state:** mappings between logical resource addresses and provider object IDs.
- **Provider state:** real resources in clouds/providers, including IDs, attributes, and lifecycles.
- **Runtime state:** pods, volume attachments, endpoints, leases, leaders, and connections.
- **Application data:** database rows, object data, event logs, queue offsets, and checkpoints.
- **Security state:** identity bindings, certificates, trust roots, keys, and policy exceptions.
- **Audit state:** who requested, approved, applied, migrated, or recovered.

A safe rollback identifies which layers to preserve intact, which to restore, and which to reconcile back from authoritative sources.

## 4. Desired State, Observed State, and Actual Provider State

These three concepts must stay strictly separated:

| State | Meaning | Example |
| --- | --- | --- |
| Desired | What the platform was asked to create/maintain | Database class standard, 3 replicas |
| Observed | What the controller/provider adapter most recently read | Resource phase `READY`, endpoint provisioned |
| Actual provider state | Resources and data actually existing in external systems | Cloud database ID, volume ID, object contents |

Controllers can hold stale observed state. IaC state can miss a resource even though the provider object exists. The portal can cache old status. Therefore, before rolling back, read back actual state from providers for critical resources and verify desired state revisions.

Never use observed status as the sole proof that a resource exists. Never use desired manifests to conclude that a provider completed an operation.

## 5. Rollback, Downgrade, Restore, and Compensation Differ

Several distinct actions are often loosely called rollback, yet carry different semantics.

| Action | Goal | Example |
| --- | --- | --- |
| Rollback | Revert to previously running platform artifacts/configs | Redeploy prior controller image |
| Downgrade | Move a runtime/provider/database to a lower version | Downgrade Kubernetes or database engine |
| Restore | Recover state/data from snapshots/backups | Restore metadata DB or volumes |
| Roll-forward | Advance to a patched version compatible with current state | Release controller 5.0.1 |
| Compensation | Execute offsetting actions for side effects already performed | Delete temporary resources after verification |
| Reconciliation | Read actual state and bring desired/observed mappings back into sync | Import provider resource into state backend |

Rolling back binaries is usually lower risk than downgrading data stores or providers. Many systems only support rolling forward once schemas have migrated. Choose actions based on compatibility and data semantics rather than command names.

## 6. Defining Rollback Boundaries and Ownership

Every state store and resource needs an accountable owner.

| State/resource | Typical owner | Primary evidence |
| --- | --- | --- |
| Platform release artifacts | Platform Engineering | Release manifests/digests |
| Control-plane database | Platform Data/Operations | Snapshots, migration ledgers, DB health |
| CRD/resource objects | Runtime Platform | API readbacks, storage versions |
| IaC state | Infrastructure Platform | Backend revisions, locks, state lineage |
| Cloud resources | Provider/Cloud Platform | Provider API/resource IDs |
| Application databases | Service/Data Owner | Backups, schema versions, consistency checks |
| Object storage/volumes | Storage Platform + Data Owner | Snapshot/restore evidence |
| Identities/certificates | Identity/Security | Key/cert versions, trust, and audits |
| Operation/job state | Workflow Platform | Operation history, leases, and checkpoints |

The Platform Team may own controllers without automatically owning the business data inside databases those controllers provisioned. Service Owners and Data Owners must participate whenever recovery touches application data.

## 7. Evaluating Rollback Compatibility Before Release

Every release should publish a rollback contract.

### What a Rollback Contract Needs

- Current component version and versions eligible for rollback.
- Schema/storage versions each binary can read and write.
- CRD/API versions and conversion behavior.
- Provider adapter compatibility.
- State backend formats and locking semantics.
- External side effects already committed.
- Whether downgrades are supported by vendors/providers.
- Resource kinds requiring freezing or draining.
- Backup/snapshot prerequisites.
- Recovery order and owners.
- Stop conditions and rollback deadlines.

### Illustrative Compatibility Matrix

| Component | Version N | Version N+1 | Can revert to N? |
| --- | --- | --- | --- |
| Portal | UI API v2 | UI API v2 + new fields | Yes, if API stays compatible |
| Controller | Reads schema v3 | Reads/writes schema v4 | Only if v4 remains readable by N |
| CRD | Storage v1 | Storage v2 | Requires conversion and storage-version review |
| IaC provider | State schema 7 | State schema 8 | Must confirm provider supports state downgrade |
| Runtime profile | profile 3.2 | profile 4.0 | Yes, if workloads and runtimes stay compatible |
| Database engine | major 14 | major 15 | May require restore; binary downgrade usually insufficient |
| Cloud resource | Resource class A | Resource class B | Provider-specific; may be irreversible |

Never document "rollback supported" after merely testing an image redeploy. Test the old binary reading post-migration state and handling resources created or modified under the new version.

## 8. Expand–Migrate–Contract Preserves Rollback Paths

When altering schemas, prefer deployment patterns with compatibility stages.

1. **Expand:** add new fields/tables/versions that old binaries can still read and write.
2. **Migrate:** perform controlled dual-read/dual-write or backfill state.
3. **Switch:** move consumers to the new schema.
4. **Verify:** check data, invariants, and consumer adoption.
5. **Contract:** drop the old schema only after the rollback window closes.

Avoid premature contraction during the rollback window. If version N+1 drops a field version N requires, rolling back the binary may start up yet fail to restore behavior.

### Example

Version N reads `spec.runtimeClass`. Version N+1 adds `spec.runtimeProfileRef` while still populating and reading the legacy field. Once all controllers/consumers have moved, a subsequent release retires the old field. This allows reverting to N early on because N still understands the persisted state.

## 9. Database Migrations and Downgrade Limits

Databases are critical stateful boundaries. Rolling back applications or controllers cannot automatically restore altered schemas or data.

### Migration Types

- Additive: adding compatible nullable columns/tables/indexes.
- Backfill: populating new data from existing data.
- Dual-write/read: maintaining two representations during transition.
- Destructive: dropping/renaming/transforming without keeping old data.
- Data rewrite: changing formats or encodings.
- Engine upgrade: changing database engine major/minor versions.

### Pre-Migration Requirements

- Verified backups/snapshots and restore tests.
- Defined schema versions and migration ledger.
- Measured lock duration, table sizes, and replication lag.
- Plans for long-running transactions.
- Verified concurrent reads/writes by old and new binaries.
- Clear cutoffs for when simple rollback ends.

If a migration dropped columns or performed lossy transformations, rollback typically requires a restore or roll-forward. Never run automated down-migrations in production without knowing whether new data has already been written to those fields.

## 10. CRDs and Kubernetes Storage Versions

Kubernetes APIs separate versions served to clients from the storage version persisted on disk. Changing CRD versions can alter resource representations.

### Items to Check

- Served versions and storage version.
- Conversion webhook availability.
- `storedVersions` in CRD status.
- Field pruning and defaulting behavior.
- Unknown fields and `preserve-unknown-fields`.
- Controller version skew.
- API clients and GitOps manifests.
- Whether resource instances have already been rewritten.

### Why Rollback Can Be Dangerous

If N+1 writes objects using a new schema that N does not understand, the old controller may drop fields, apply different defaults, or mis-reconcile. Simply reapplying the old CRD does not automatically convert persisted objects back to the old representation.

### How to Handle Safely

- Use conversion webhooks tested bidirectionally when needed.
- Preserve served/storage compatibility during the rollback window.
- Snapshot/export resource objects before major migrations.
- Verify round-trip conversion and semantic equivalence.
- Switch storage versions only with object migration and rollback plans ready.
- Never remove conversion webhooks while objects still need conversion.

## 11. IaC State Backends and Resource Identity

Terraform-like state or platform state backends map logical resource addresses to provider object IDs. If you roll back code after state changed, tooling may propose invalid creates or destroys.

### Protecting State Backends

- Use remote backends with versioning and backups.
- Enforce locking on every write operation.
- Record state lineage, serial/revision, and workspace.
- Back up prior to provider/schema upgrades.
- Never restore an old state file while writers remain active.
- Never manually edit state without review and audit logs.
- Use import/reconcile when provider objects exist but state mappings are missing.

### Example

Code version N manages `database.orders`. Version N+1 renames the resource address to `database.primary` and migrates state mappings. Rolling back to code N without restoring the matching mapping causes plans to treat the real database as a brand-new or unmanaged resource. Bidirectional state mappings or compatibility aliases are required during the rollback window.

Never equate rolling back source code with rolling back state files. State files can contain mappings more critical than the code changes themselves.

## 12. Provider Resources and External Side Effects

Provider APIs can create external resources outside the control plane's database transaction. If a request times out, the platform does not know whether the resource was created.

### Common Side Effects

- Creating databases, buckets, queues, or load balancers.
- Attaching IAM roles/policies.
- Allocating IPs, DNS records, or certificates.
- Creating volumes/snapshots.
- Modifying firewall/network routes.
- Raising quotas or scaling capacity.
- Emitting events or triggering downstream automation.

### Rollback Principles

- Query providers using idempotency keys, resource names, or tags.
- Confirm resource IDs and ownership before retrying.
- Never delete resources merely because a control-plane record is missing.
- Store external operation IDs.
- Use narrowly scoped compensation.
- Verify data retention before destructive cleanup.

Rollback controllers must never auto-delete resources the old controller does not recognize. Route them to `ORPHAN_REVIEW` or import/reconcile once ownership is verified.

## 13. Snapshots, Backups, and Restore Readiness

Backups are useful only if they restore within required timeframes and yield consistent state.

### Snapshot Plan

- Control-plane database snapshots.
- IaC/state backend versions.
- CRD/resource exports or etcd/provider backups per platform contract.
- Application database backups managed by Data Owners.
- Object storage/volume snapshots.
- Policy/config bundle digests.
- Identity/certificate metadata (without arbitrarily exporting secrets).
- Operation history, queue offsets, and checkpoints.

### Restore Tests

- Restore into an isolated environment.
- Check schemas/versions.
- Compare record counts and hashes.
- Verify foreign keys/relationships.
- Verify provider resource references.
- Check encryption keys and permissions.
- Run representative controller reconciliation in safe mode.
- Measure restore duration and data-loss windows.

Do not take a database snapshot and a state backend snapshot at different times and assume they are consistent. Use a consistency barrier or reconciliation plan.

## 14. Freezing and Pausing Reconciliation Before Rollback

When the platform is malfunctioning, active controllers can keep mutating resources and push state further away from recovery.

### Preparation Sequence

1. Open an incident/change record and assign an Incident Commander.
2. Halt new platform promotions and rollouts.
3. Pause related bulk operations.
4. Block creating new operations on affected capabilities if needed.
5. Identify which controllers/workers hold active leases.
6. Drain operations to safe points or route to recovery queues.
7. Freeze destructive reconciliation that could delete or replace resources.
8. Keep read-only inventory and provider access open for investigation.
9. Snapshot state stores per the recovery plan.

### Do Not Blindly Disable Every Controller

Some controllers sustain security, networking, or health-critical functions. Pauses must be scoped and time-bound. Keep essential protective controllers running and assign owners to monitor resources during the freeze.

## 15. Handling In-Flight Operations

Operations may be queued, running, waiting for retry, blocked, or unknown. Never blindly copy statuses back to an old version and assume old workers can resume safely.

| Operation state | Pre-rollback action |
| --- | --- |
| Queued | Pause intake; preserve payloads, idempotency keys, and retry schedules |
| Running, safe checkpoint | Drain, write checkpoints, revoke leases, then hand off |
| Running, non-checkpointable | Wait for completion or isolate and reconcile with provider |
| Retry wait | Preserve attempt counts, retry budgets, and next-attempt times |
| Blocked | Keep dependency/approval references; do not auto-unblock |
| Unknown | Query provider and operation logs before retrying |
| Terminal | Preserve history/evidence; never re-run |

Use fencing tokens or conditional updates so old workers cannot commit after operation ownership shifts. If a provider lacks fencing support, rely on idempotency keys and reconciliation while accepting that manual review may be necessary.

## 16. Dependency Order When Rolling Back Multiple Components

Platform components form a dependency graph. Rolling back out of order can leave a newer component writing state that an older component cannot read.

### Example Dependency Graph

~~~mermaid
flowchart TD
    A[Pause new operations] --> B[Freeze affected reconcilers]
    B --> C[Snapshot control-plane and IaC state]
    C --> D[Restore compatible schema/API layer]
    D --> E[Rollback controller and provider adapter]
    E --> F[Verify provider resource mapping]
    F --> G[Resume canary reconciliation]
    G --> H[Verify health and convergence]
    H --> I[Resume remaining cohorts]
~~~

Exact sequencing depends on architecture. Some systems roll back controllers before schema adapters; others keep a new conversion layer running until all objects can be read safely.

### Building a Dependency Matrix

- Which component reads/writes which schema?
- Which component calls which API?
- Who owns resource finalizers?
- Which provider adapter version understands resource attributes?
- Which workers can commit operations?
- Do any controllers auto-delete resources when owner references disappear?

Never execute rollbacks using a plain list of images alone.

## 17. Controlled Platform Rollback Workflow

### Phase A — Assess

- Identify symptoms, affected components, and change correlations.
- Compare release, config, and schema revisions.
- Determine whether resource/data state has changed.
- Consult the rollback contract and provider support rules.
- Decide between rollback, roll-forward, or restore.

### Phase B — Contain

- Stop rollouts and bulk operations.
- Pause scoped reconciliation.
- Drain or fence workers.
- Preserve resource/provider inventories.
- Block destructive cleanup.

### Phase C — Protect State

- Snapshot control-plane and state backends.
- Verify backup/restore evidence.
- Record watermarks and migration ledgers.
- Capture provider resource IDs and attributes.
- Record current desired/observed revisions.

### Phase D — Restore Compatible Platform

- Bring schema/API compatibility layers to a state supported by the old binary.
- Roll back components in dependency order.
- Pin immutable artifact digests—never use dynamic aliases.
- Retain migration metadata if needed to read current state.
- Never downgrade providers/databases without verified support evidence.

### Phase E — Reconcile Safely

- Start with a canary resource cohort.
- Read actual provider state before mutating.
- Import/rebind resources if state mappings are missing.
- Verify zero duplicate creations or deletions.
- Resume operations from checkpoints.
- Expand cohorts after health gates pass.

### Phase F — Close

- Confirm SLOs and resource invariants.
- Update catalog and operation statuses.
- Record incident timeline and recovery evidence.
- Decide whether to stay on the rolled-back version or roll forward with a patch.
- Lift freezes with owner approval and audit logs.

## 18. Canary Rollback and Staged Recovery

Do not revert the entire platform to an old version without verifying how it handles current state.

### Selecting Canaries

- A non-critical cluster or tenant.
- One resource of each critical kind.
- One terminal operation and one queued operation.
- One stateless workload and one stateful workload.
- One resource with recent provider side effects.

### Health Gates

- Controller reconcile errors.
- API/operation success rates.
- Provider API calls and throttling.
- Resource identity mappings.
- Duplicate/orphan resource counts.
- Database/queue/storage health.
- Workload availability and business SLIs.
- Drift and finalizer backlogs.
- Audit/event ingestion.

If a canary enters an unknown state, halt the wave. Never treat "controller process healthy" as proof that resource state is valid.

## 19. Rolling Back Runtime Profiles and Shared Capabilities

Runtime profiles can govern probes, resource limits, shutdown, networking, and autoscaling. Rolling back a profile does not necessarily require rolling back app images.

### Before Reverting

- Compare old and new profile digests.
- Identify which workloads adopted the new version.
- Check whether app code relies on the new behavior.
- Check pod restarts, volume mounts, and connection states.
- Check quotas/capacity upon reversion.
- Identify which fields require restarts vs. dynamic reloads.

### Rollback Strategy

- Pin workloads back to the old profile digest if still supported.
- Canary on representative services.
- Keep rollout rates low to avoid restart storms.
- Verify active/observed profiles.
- Leave application data and provider resources intact.
- If the old profile is incompatible with new apps, roll forward the app/profile pair or apply a compatibility profile.

Never mutate a `stable` alias expecting every workload to revert accurately. Store explicit versions/digests per consumer.

## 20. Rolling Back Policies, Identities, and Certificates

Policy and identity rollbacks can weaken security or break workload authentication.

### Policies

- Identify the failing rule and affected resources.
- Prefer reverting the specific rule rather than the entire bundle.
- Keep unrelated security baselines intact.
- Use scoped, time-bound temporary exceptions if needed.
- Monitor admission denials and policy bypasses.

### Identities/Certificates

- Verify old keys/certificates remain valid and uncompromised.
- Check trust bundles on both clients and servers.
- Never restore credentials revoked due to compromise.
- If new certificates were issued, evaluate overlap/rotation semantics.
- Issue replacement credentials if needed.
- Verify auth success and audit trails.

A security emergency can prohibit rolling back to an old version. In that case, roll forward with a patched version or a securely compatible configuration.

## 21. Rolling Back Network and Storage Components

Networking and storage often carry hard-to-reverse side effects.

### Networking

- CNI, gateway, DNS, mesh, and firewall versions.
- Route/table updates and connection states.
- IP allocations, NAT, and load balancer bindings.
- Network policy enforcement.
- Management-plane reachability.

Rollbacks must preserve operational access paths and verify routes and connectivity by cohort. Never apply allow-all rules as a default recovery shortcut.

### Storage

- CSI driver/controller versions.
- Volume attachment/mount states.
- Storage classes and provisioner parameters.
- Snapshot/restore capabilities.
- Filesystem and volume metadata.
- Replication/quorum status.

Never downgrade storage engines/drivers without vendor/provider support. For volumes with upgraded metadata or formats, restoring or rolling forward may be the only path. Always verify data integrity and mount/read/write behavior before resuming workloads.

## 22. Rolling Back Control-Plane Databases and Workflow Stores

Control-plane databases store resource records, operation states, locks, event cursors, and migration ledgers. Restoring a snapshot can erase newer operations or state transitions that happened after the snapshot.

### What You Need to Know

- Snapshot timestamp and transaction/log watermark.
- Schema version and migration history.
- Active writers and transactions.
- Event/outbox cursors.
- Operation/worker leases.
- Provider resources created post-snapshot.
- State backend serials/revisions.
- CDC/replay capabilities.

### Selective Repair vs. Full Restore

If only one table/schema is corrupted, controlled repair or roll-forward may beat a full database restore. A full restore can rewind operation states back before provider resources were created, causing duplicate provisioning when controllers reconcile. Post-restore, always reconcile provider resources and operation histories.

## 23. Resource Finalizers, Deletion, and Orphan Protection

Controllers often use finalizers to clean up external resources before deleting objects. Controller rollbacks must respect finalizer semantics.

### Risks

- The old controller does not recognize a new finalizer and skips cleanup.
- The new controller already deleted the external resource, yet the object has not updated to terminal state.
- Manually stripping finalizers orphans external resources.
- Owner reference changes trigger accidental garbage collection deletions.
- Cleanup retries cause duplicate side effects.

### Guardrails

- Inventory finalizers before rolling back.
- Retain controllers capable of processing existing finalizers.
- Never strip finalizers just to "unblock" a rollout.
- Verify external resources before cleanup.
- Implement orphan detection/reconciliation.
- Log manual interventions and approvers.

If rolling back a controller, you may need to keep the new version's compatibility controller/finalizer handler running while the rest reverts.

## 24. Terraform/Provider Plugins and State Migrations

Provider plugins can alter state schemas, resource addresses, or import behavior. Rolling back a provider binary may leave it unable to read state written by the newer version.

### Safe Workflow

1. Back up remote state and record lineage/serial.
2. Check provider version constraints.
3. Read migration notes regarding state upgrades/downgrades.
4. Run `plan` against a state copy or isolated workspace.
5. Inspect proposed resource replacements or destructions.
6. If state was upgraded, confirm whether the old provider supports reading it.
7. Run supported state migrations/imports per documentation.
8. Never apply plans with unreviewed destructive changes.
9. Verify provider object IDs post-operation.

A plan proposing numerous creates or destroys after a rollback signals broken state mapping or compatibility. Stop and investigate rather than applying to "force sync."

## 25. Rolling Back Application Databases or Brokers Is Not Platform Rollback

The platform may provision databases or brokers, yet business state belongs to service/data owners. Keep responsibilities distinct.

### Databases

- Check schemas and engine versions.
- Check transactions, replication, and backups.
- Determine if data was already written in the new format.
- Choose roll-forward or restore with the data owner.
- Verify business invariants post-recovery.

### Brokers/Queues

- Preserve message retention and DLQs.
- Never reset consumer offsets arbitrarily.
- Preserve message IDs, ordering, and idempotency.
- Reconcile producer/consumer versions.
- Monitor oldest message age and backlogs.

A platform rollback must never wipe databases, queues, or volumes to match old state. When data formats cannot downgrade, preserve data and roll the platform/app forward to a compatible version.

## 26. Resource Identity and Import/Reconciliation After Rollback

If platform state is lost or restored to an older snapshot, provider resources may still exist. Re-establish mappings before letting controllers create or update.

### Reconciliation Workflow

1. Read desired resource identities from catalog/Git.
2. Query providers using immutable tags/resource IDs.
3. Match owners, tenants, environments, and creation operations.
4. Inspect resource attributes and lifecycles.
5. Import/rebind into the state backend per reviewed mappings.
6. Record provenance and reconciliation operation IDs.
7. Run read-only diffs/plans.
8. Resume reconciliation only when zero duplicate/destroy risks remain.

### Never Match by Name Alone

Names can collide across regions/tenants or get reused. Match using provider IDs, account/project IDs, regions, owner tags, and creation metadata. Ambiguous matches must go to manual review.

## 27. Resource State When Rollbacks Are Partial

A rollback may succeed for some clusters/services while failing for others.

### Representing Status

- `ROLLED_BACK`: component/resource reverted to target version and verified.
- `ROLLBACK_PENDING`: requested but not yet applied.
- `ROLLBACK_FAILED`: operation failed.
- `STATE_RECONCILIATION_REQUIRED`: resource mapping/actual state unclear.
- `ROLL_FORWARD_REQUIRED`: safe downgrade impossible.
- `MANUAL_REVIEW`: requires owner decision.
- `VERIFIED`: postconditions and health gates passed.

Avoid reporting a single `SUCCESS` status for the entire change if cohorts had mixed outcomes. The portal must show which resources rolled back, which stayed unchanged, and which still need action.

## 28. Rollback Rehearsals and Game Days

An unrehearsed rollback plan is merely an assumption.

### Scenarios to Rehearse

- Binary rollback when schema has not changed.
- Rollback after an additive schema migration.
- Controller crash between provider creation and state commit.
- Worker lease expiration during handoff.
- IaC state serial mismatch.
- CRD storage conversion failure.
- Provider API timeout after resource creation.
- Partial cluster rollback.
- Control-plane DB restore and provider reconciliation.
- Roll-forward when downgrades are unsupported.

### Measurements

- Time to detect.
- Time to freeze/pause.
- Time to establish writer authority.
- Time to restore a compatible control plane.
- Resource reconciliation duration.
- Data loss / duplicate resource counts.
- Error budget consumed.
- Manual intervention counts.
- Achieved RTO/RPO.

Rehearse in isolated/sandbox environments or controlled canaries. Never run destructive restores on production solely to validate documentation.

## 29. Observability During Rollbacks

You need correlation across platform versions, resource states, and provider operations.

### Metadata to Attach to Telemetry

- Platform release ID / component digest.
- Schema/CRD/storage version.
- Controller/provider adapter version.
- Resource ID/tenant/cluster/region.
- Desired/observed generation.
- IaC state lineage/serial reference.
- Operation ID / attempt / fencing token.
- Provider request/resource ID.
- Rollback cohort and phase.

### Metrics

- Reconcile success/error rates.
- Resource create/update/delete rates.
- Duplicate/orphan resource counts.
- Unknown operation counts.
- Stale worker / fencing rejections.
- State backend lock/conflict errors.
- Provider API throttling/timeouts.
- CRD conversion failures.
- Finalizer backlogs.
- Drift counts/age.
- Database/queue/storage health.
- Application SLOs and business transaction success.

Never put secrets or raw sensitive payloads into labels. Use access-controlled logs/evidence to inspect individual resources.

## 30. Go/No-Go Checklist Before Rolling Back

### Scope and Ownership

- [ ] Incident/change owner and decision authority are clear.
- [ ] Affected platform components and cohorts are identified.
- [ ] Resource/data owners have been consulted.
- [ ] Desired, observed, and actual provider states are separated.
- [ ] Active operations, workers, and leases are inventoried.

### Compatibility and State Protection

- [ ] Old binary can read current schema/storage state.
- [ ] CRD/API conversions and storage versions are verified.
- [ ] IaC state backups, lineage, and serials are saved.
- [ ] Provider/database downgrade support is confirmed.
- [ ] Backups/snapshots and restore evidence are ready.
- [ ] Migration ledgers and external resource IDs are preserved.
- [ ] Destructive reconciliation and finalizer cleanups are controlled.

### Execution and Verification

- [ ] Rollouts/operations are paused across the appropriate scope.
- [ ] Workers are drained/fenced or have recovery plans.
- [ ] Dependency order and immutable artifact digests are pinned.
- [ ] Canary rollback passes before expanding.
- [ ] Resource identities show zero duplicates or orphans.
- [ ] Data integrity and application SLOs pass.
- [ ] Partial rollback/roll-forward states are clearly recorded.
- [ ] Incident evidence and audits are retained.

## 31. Case Study: Rolling Back the Control Plane After a Resource Schema Change

**Context:** The IDP upgrades its control plane from 4.8 to 5.0. Release 5.0 updates CRDs, controllers, and provider adapters for managed databases. After rolling out one cluster, the controller marks several database bindings `READY` while applications cannot connect. Several provisioning operations timed out even though the provider created the databases.

### Step 1 — Scope the Impact

The Platform Team halts rollout on the first cluster. The catalog identifies 32 database bindings and 14 related operations. Provider inventory reveals 5 databases were created without the control-plane operation committing their resource IDs.

### Step 2 — Classify State

- Desired state in Git remains valid.
- CRD objects were written in the new storage version.
- Control-plane database holds new operation states.
- Real provider databases exist.
- IaC state for several resources incremented serials/schemas.
- Application data has not been modified.

### Step 3 — Choose Recovery Path

Do not immediately deploy controller 4.8 because it is not verified to read the new CRD/state. The team keeps the 5.0 conversion layer running, exports resource objects, and backs up the control-plane DB and state backend. Managed database engines are not downgraded.

### Step 4 — Reconcile Unknown Operations

For the 14 timed-out operations:
- Query the provider via idempotency keys/tags.
- Match the 5 created databases to services, tenants, and operations.
- Import/rebind resource IDs into control-plane/IaC state.
- Confirm the remaining operations created no resources before retrying.

### Step 5 — Recover the Platform

The platform releases a compatibility patch for the controller to fix endpoint/status mapping. If forced to roll back the controller, retain a conversion adapter reading v2 schemas and translating to the contract old controllers understand. Roll back on a canary cohort, verifying zero duplicate creates/deletes and full database connectivity.

### Step 6 — Verify

- Every database binding holds the accurate provider resource ID.
- Zero duplicate databases exist.
- Operation history accurately reflects success/unknown/recovered.
- App connectivity, credentials, and query health pass.
- IaC state mappings/serials are consistent.
- Desired/observed resource generations converge.

### Step 7 — Close

The platform keeps current data/provider versions, rolls forward the control plane once the fix is verified, and updates the rollback contract. The post-incident review adds tests for timeout-after-create, CRD conversion, and provider readbacks.

## 32. Anti-Patterns When Rolling Back Platforms

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Merely redeploying old images | Binary fails to read new schema/state | Check compatibility matrix |
| Restoring DB snapshot without reconciling provider | Already-created resources get duplicated | Provider inventory and import |
| Arbitrarily downgrading databases/providers | Data corruption or unsupported state | Vendor support and restore plans |
| Deleting CRDs/resources to roll back | Loses desired state and metadata | Snapshots, conversion, staged migrations |
| Resuming all controllers simultaneously | Reconcile storms / destructive updates | Scoped canary resume |
| Resetting operation statuses | Loses retry history; reruns side effects | Preserve operation/attempt state |
| Stripping finalizers to unblock objects | Orphaned external resources | Finalizer-aware recovery |
| Restoring old IaC state while writers remain active | Split-brain / serial conflicts | Lock, quiesce, and reconcile |
| Treating timeout as provider non-creation | Duplicate provisioning | Query by idempotency key |
| Rolling back compromised security credentials | Reopens attack vector | Issue new credentials / roll forward |
| Applying plans with mass destroys/creates | Accidental resource deletion | Stop, inspect mappings, read-only plans |
| Marking rollback complete from process health alone | Resources/data remain broken | Postconditions and provider readbacks |

## 33. Rollback Runbook Template

~~~text
CHANGE
  change_id: platform-rollback-2026-12
  incident: INC-2048
  current_release: idp-control-plane@5.0.0
  target_release: idp-control-plane@4.8.3
  decision_owner: platform-incident-commander

SCOPE
  clusters: [prod-a]
  capabilities: [database-provisioning]
  resources: [database-bindings]
  excluded: [identity, network, storage]

PROTECT
  - Pause new database provisioning operations.
  - Drain/fence active workers.
  - Snapshot control-plane database and IaC state.
  - Export CRD/resource objects and migration ledger.
  - Inventory provider resource IDs.

COMPATIBILITY
  - Confirm target controller reads current schema.
  - Keep conversion adapter if required.
  - Do not downgrade managed database engine.
  - Pin immutable artifact digests.

EXECUTE
  - Roll back one canary controller cohort.
  - Reconcile provider IDs before enabling create.
  - Verify binding status and application connectivity.
  - Expand only after health gates pass.

VERIFY
  - No duplicate or orphan databases.
  - Operation history and retry counts preserved.
  - IaC state lineage/serial valid.
  - Data integrity and service SLO healthy.

RECOVERY
  - If target version cannot read state, stop and roll forward.
  - Escalate ambiguous provider resources to manual review.
  - Keep source snapshots through recovery window.
~~~

This runbook is a template that must be populated with real resource IDs, snapshot references, owners, and thresholds before execution.

## 34. Post-Rollback Checklist

- [ ] Platform component versions and digests match the target.
- [ ] Schema/CRD conversion layers still support existing resource objects.
- [ ] Controllers reconcile only after state compatibility is confirmed.
- [ ] Provider resource IDs and ownership mappings are verified.
- [ ] IaC state lineage/serials and lock states are valid.
- [ ] Operation histories, attempts, leases, and checkpoints are preserved.
- [ ] Database, queue, volume, and object data integrity is confirmed.
- [ ] Zero duplicate/orphan resources or abnormal finalizer backlogs exist.
- [ ] Desired/observed/actual states converge.
- [ ] Application SLOs and business paths function properly.
- [ ] Emergency overrides/freezes have owners and expirations.
- [ ] Backups, audits, incident timelines, and recovery evidence are stored.
- [ ] Decision to roll forward or remain on the rolled-back version has an owner.
- [ ] Rollback contracts and test suites are updated.

### Self-Check Questions

1. Why does rolling back a platform binary not automatically restore resource state?
2. Distinguish desired, observed, and actual provider state.
3. When does rollback differ from downgrade and restore?
4. Why does Expand–Migrate–Contract preserve a rollback window?
5. What can happen if an old controller reads a new CRD storage version?
6. Why should you never restore old IaC state while provider resources continue changing?
7. How do you handle timeouts after a provider has already created a resource?
8. Why must workers be paused/fenced before transferring operation ownership?
9. When must you roll forward instead of rolling back a database schema?
10. How can resource finalizers make controller rollbacks dangerous?
11. What evidence authorizes resuming reconciliation post-rollback?
12. What must be verified before declaring resource state preserved?

**Conclusion:** Safely rolling back platform versions requires separating artifact rollbacks from resource and data recovery. An IDP must know where state lives, who owns it, whether old binaries can read current schemas, what provider side effects occurred, and which operations are still active. Freeze within the right scope, protect snapshots/state backends, keep conversion/compatibility layers running when needed, roll back in dependency order, reconcile provider resources before resuming controllers, and verify invariants after each cohort. When schemas or data cannot safely downgrade, rolling forward or restoring under contract is the right choice. Sign off only once identities, data, operation histories, desired/observed states, and application behaviors are all verified.
