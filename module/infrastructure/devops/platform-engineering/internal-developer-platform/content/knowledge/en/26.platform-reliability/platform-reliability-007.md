# Recovering Workloads After Incidents Without Duplicates or Lost Resource Tracking

An Internal Developer Platform (IDP) workflow creates a new service across multiple steps: registering in the catalog, creating a Git repository, provisioning a database, binding secrets, deploying a workload, and running smoke tests. During an incident, a worker restarts after the cloud provider creates the database but before the workflow store records the resource ID. When the system restarts, the workflow still sits in RUNNING and has no idea the provider already executed the call. If the worker re-issues the create command under a new request, the platform can spin up a second database. If an operator marks it FAILED and moves on, the first database becomes an orphaned resource with no clear owner, quietly accruing costs.

Another incident causes the message broker to lose part of its messages while the workflow database still holds QUEUED state. Blindly replaying the entire queue risks re-running messages consumers already processed before crashing. Blindly trusting the workflow database risks missing external side effects that already occurred. Safe recovery requires reconstructing **the truth about every logical operation and every resource**, then resuming work from trustworthy checkpoints.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP helps developers self-serve service creation, resource provisioning, and deployment via golden paths. These workflows mutate external systems such as Git, cloud providers, Kubernetes, secrets, DNS, and observability. A single database transaction cannot roll back side effects across all providers. This lesson explains how to recover workflows post-incident without creating duplicates or losing resource tracking: selective change freezes, preserving evidence, operation identities/idempotency, resource ledgers, checkpoints, reconciliation, resume/retry/compensation, fencing, controlled replay, handling orphans/duplicates, manual intervention, audits, and testing.

States, schemas, timelines, and configurations in this lesson are design examples. Adapt them to provider APIs, transaction semantics, retention, security boundaries, quotas, and per-resource-type requirements. No replay or retry is safe merely because it is labeled a retry; safety comes from stable identity, side-effect evidence, and reconciliation capability.

## 1. Recovery Goal: Know What Happened Before Continuing

After an incident, a system may hold three kinds of information:
- **Intent:** What did the user ask to do?
- **Recorded state:** How far did the workflow store record progress?
- **Actual side effects:** What did providers/runtimes actually create, update, or delete?

These three can fall out of sync. A QUEUED workflow record does not prove no side effect occurred; a provider resource existing does not prove the workflow finished; an ACKed queue message does not prove the catalog reconciled.

Recovery goals are to:
1. Preserve intent and audit trails.
2. Prevent old workers or replayed messages from creating additional side effects.
3. Determine the actual state of resources.
4. Link every resource to its correct tenant, service, environment, and logical operation.
5. Resume from unfinished steps or transition to intervention states.
6. Retry only once safe preconditions are established.
7. Never delete resources without proving they are orphans and unused.
8. Verify postconditions before reporting SUCCEEDED.

### 1.1. Distinguishing Recovery, Retry, Replay, and Compensation

| Action | Meaning | When used |
|---|---|---|
| **Recovery** | Process of bringing systems/workflows back to consistent state after an incident | Overall process |
| **Resume** | Continuing the same logical workflow from a valid checkpoint | Prior steps verified |
| **Retry** | Re-attempting a failed or retryable step/operation | Side effect idempotent or outcome confirmed absent |
| **Replay** | Re-delivering persisted events/messages | Consumers need reprocessing per delivery contract |
| **Reconcile** | Comparing desired state with actual state and updating records/actions | Mismatched state or unclear outcomes |
| **Compensation** | Executing a compensating action for already-occurred side effects | Workflow cannot continue or must unwind per business rules |
| **Resubmit** | Creating a brand-new logical request | User genuinely wants a new operation |

Never use these terms interchangeably. Replaying an event does not necessarily mean retrying a provider call; resuming a workflow must not rerun already-completed steps; compensation does not always mean deleting all resources.

### 1.2. Recovery Principles

- Keep the same logical operation ID across retries and recovery.
- Persist intent before calling providers.
- Persist provider operation/resource references as early as possible.
- If a response is lost, mark UNKNOWN and reconcile.
- Verify state versions and leases before side effects.
- Use stable idempotency keys.
- Never ACK or advance checkpoints before required state is persisted.
- Retain evidence long enough to investigate and deduplicate.
- Reopen throughput only once state consistency conditions are met.

## 2. Classifying the Incident Before Running Recovery

Not every incident calls for replay. First understand the failure domain and affected state scope.

| Incident class | Examples | Recovery risk |
|---|---|---|
| Worker/process crash | Worker stops between steps | In-flight step may have produced side effects |
| Broker/queue outage | Lost messages, duplicates, or bad offsets | Erroneous skips/replays |
| Workflow DB failover | State rolled back to older recovery point | Actual provider state ahead of DB |
| Provider timeout/outage | Request sent yet response lost | Unknown outcomes |
| Identity/secret outage | Workers unable to authenticate or bind | Expired/partially issued credentials |
| Region/network partition | Old workers keep running in another region | Split brain and concurrent actions |
| Operator error | Bad replay, accidental deletion, manual DB edits | Inconsistent evidence and ownership |
| Schema/deployment defect | New worker misreads older state | Incompatible state transitions or payloads |
| Data corruption | Corrupted workflow/catalog records | Reconciliation needs authoritative source |
| Security incident | Compromised credentials/provider accounts | Must revoke/fence before resuming |

### 2.1. Scoping the Blast Radius

Gather:
- Start/end timestamps.
- Affected providers, regions, accounts, tenants, and operation types.
- Worker versions and deployment changes.
- Workflow IDs, queue partitions, offsets, and retry attempts.
- Database failover/restore points and replication lag.
- Resource types with side effects.
- Manual actions already taken.
- Credentials/keys needing rotation or revocation.

Never start by re-running every workflow. First categorize which cohorts can auto-resume, which need reconciliation, and which require manual review.

## 3. Selective Change Freezes

While state cannot be trusted, continuing to accept all new requests complicates recovery. Yet shutting down the entire IDP blocks read-only views and emergency actions.

### 3.1. Freeze Modes

| Mode | Behavior | When used |
|---|---|---|
| NORMAL | Accept and process all operations per policy | No incident |
| ADMISSION_LIMITED | Throttle new requests/concurrency | Provider or queue overloaded |
| CHANGE_PAUSED | Pause new side effects | State/ownership unverified |
| READ_ONLY | Allow viewing snapshots with clear freshness | Write path unavailable |
| RECOVERY_ONLY | Permit only authorized reconciliation, cleanup/recovery | Active incident remediation |
| EMERGENCY | Permit critical emergency actions with heightened controls | Rollback/revocation/critical mitigation |

### 3.2. Do Not Freeze Every Capability at Once

Can continue:
- Reading catalog snapshots when permissions and freshness remain valid.
- Viewing workflow history.
- Reading runbooks and incident notices.
- Running read-only provider inventories.
- Collecting evidence and audit trails.
- Executing credential revocation or rollbacks via approved emergency paths.

Should pause:
- New provisioning if idempotency/resource ledgers are untrusted.
- Destructive cleanup before ownership is verified.
- Bulk replays.
- Deployments/promotions if desired state is inconsistent.
- Automated drift remediation while sources of truth are restoring.

### 3.3. Recording Freeze Decisions

Every freeze requires:
- Incident ID and decision-maker.
- Scope: tenant, region, provider, operation.
- Mode and start timestamp.
- Permitted actions.
- Release criteria.
- Approver/incident commander.
- Audit trail for mode transitions.

Do not use a single global maintenance flag across all workflows if it can accidentally block critical recovery actions.

## 4. Preserving Evidence and Snapshots Before Recovery

Before mutating state, preserve evidence so you can explain what occurred.

### 4.1. Evidence to Preserve

- Workflow records and state histories.
- Outbox/inbox rows.
- Queue messages, offsets, consumer group state, and DLQs.
- Provider operation IDs and resource inventories.
- Audit logs and actor identities.
- Worker logs/traces, versions, and deployment markers.
- Lease/fencing epochs.
- Database backup/WAL recovery points.
- Catalog records and projection checkpoints.
- Manual actions and approvals.

Protect evidence according to data classification; redact secrets/tokens and restrict access.

### 4.2. Do Not Directly Edit Workflow Records to Turn Dashboards Green

If a workflow is UNKNOWN, do not flip it to SUCCEEDED merely because a provider resource seems to exist. Save the evidence, reconcile, and apply a valid transition carrying reason/source. Manual state overrides require actor, approval, evidence reference, and audit logging.

### 4.3. Recovery Snapshots

Build a logical snapshot per cohort:
- Incident ID.
- Workflow IDs and versions.
- Current states/steps.
- Attempts and deadlines.
- Resource references.
- Last known provider observations.
- Queue/outbox statuses.
- Owners/tenants/environments.
- Recovery classifications.

Snapshots yield a reviewable recovery plan before unpausing workers.

## 5. Logical Operation Identity and Idempotency

To avoid duplicates, every side-effecting operation needs a stable identity.

### 5.1. Distinguishing Identifiers

| Identifier | Scope | Example |
|---|---|---|
| Request ID | Caller request | `req-2042` |
| Workflow/Journey ID | Logical multi-step workflow | `wf-2042` |
| Step ID | Single step within workflow | `wf-2042/provision-db` |
| Attempt ID | Single step execution attempt | `attempt-03` |
| Idempotency key | Single logical side effect | `tenant-a/db/wf-2042` |
| Provider operation ID | Operation accepted by provider | `cloud-op-8831` |
| Provider resource ID | Actual resource | `db-71a9` |
| Event ID | Single event/message | `evt-9920` |
| State version | Monotonically increasing state version | `17` |

Retries generate a new Attempt ID while preserving Workflow ID, Step ID, and idempotency key. Intentional resubmissions create a new workflow.

### 5.2. Idempotency Contracts

An operation contract must define:
- Which logical request properties form the key.
- Key scope: tenant, resource type, operation, and environment.
- Key/dedup record retention period.
- Behavior when the same key arrives with an identical payload.
- Behavior when the same key arrives with a different payload.
- How to query the accepted operation's result.
- Whether the provider supports native idempotency.
- If not supported, deterministic lookup/reconciliation mechanics.

Same key with identical payload should return the existing operation/result. Same key with a different payload must conflict—never silently run a new request.

### 5.3. Idempotency Is Not Just Short-Term Dedup

If dedup records expire after 24 hours yet old messages can replay after 7 days, duplicates still happen. Retention must exceed the maximum replay/retry horizon and align with resource lifecycles. For long-lived resources, resource ledgers and provider tags must preserve correlation beyond short-lived dedup caches.

## 6. Workflow Checkpoints Before and After Side Effects

Workflows must persist detailed enough state to tell which operations started, which were accepted by providers, and which were verified.

### 6.1. Step Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> INTENT_RECORDED
    INTENT_RECORDED --> DISPATCHED
    DISPATCHED --> PROVIDER_ACCEPTED
    PROVIDER_ACCEPTED --> VERIFYING
    VERIFYING --> SUCCEEDED
    DISPATCHED --> UNKNOWN: Response lost / timeout
    PROVIDER_ACCEPTED --> UNKNOWN: Observation unavailable
    UNKNOWN --> VERIFYING: Reconciliation
    VERIFYING --> RETRYABLE_FAILED: Confirmed no side effect
    RETRYABLE_FAILED --> INTENT_RECORDED: Retry same operation
    VERIFYING --> NEEDS_ATTENTION: Ambiguous or partial state
    INTENT_RECORDED --> CANCELLED: Safe before dispatch
~~~

State names are examples. Some provider operations are synchronous and skip PROVIDER_ACCEPTED; asynchronous operations require repeated polling.

### 6.2. Persist Intent Before Dispatch

A safe sequence:
1. Validate request and policy.
2. Generate logical operation ID/idempotency key.
3. Persist step intent and desired payload/version.
4. Commit transaction.
5. Send provider request with the same key/correlation where supported.
6. Persist provider operation ID/response upon receipt.
7. Poll or query operation.
8. Verify postconditions.
9. Persist terminal outcome.
10. Publish event via outbox.

If a worker crashes at step 5, state shows the request was dispatched while outcome may be unknown. Do not immediately send a new operation; reconcile first.

### 6.3. Transactional Outbox/Inbox

Outbox ensures state transitions and event publication do not drift apart. Inbox/dedup prevents consumers from processing identical events twice. However, outbox does not guarantee external provider side effects happen exactly once; provider operations still require idempotency or reconciliation.

## 7. Resource Ledger: Tracking Every Created Resource

Workflow state may be restored to an earlier timestamp while providers hold newer created resources. A resource ledger links intent, workflows, and actual resources.

### 7.1. Resource Ledger Record

~~~yaml
resourceLedger:
  logicalResourceKey: tenant-a/billing/staging/postgresql/primary
  tenantId: tenant-a
  serviceId: svc-billing
  environment: staging
  resourceType: postgresql
  provider: cloud-x
  region: region-a
  workflowId: wf-2042
  stepId: provision-db
  idempotencyKey: tenant-a/db/wf-2042
  providerOperationId: cloud-op-8831
  providerResourceId: db-71a9
  desiredGeneration: 12
  observedGeneration: 12
  lifecycleState: READY
  ownerTeam: team-billing
  createdAt: "2026-12-01T10:00:00Z"
  lastVerifiedAt: "2026-12-01T10:04:00Z"
~~~

This schema is illustrative. Never store plaintext credentials/secrets in the ledger. Resource IDs and tenant metadata require proper access control, auditing, and retention.

### 7.2. Bidirectional Ledger Lookups

Support:
- Workflow → created resources.
- Resource → creating workflow/request.
- Resource → tenant/service/environment/owner.
- Provider operation → logical operation.
- Logical resource key → provider resource candidates.
- Resource generation → desired/observed state.

Having only a workflow ID without a provider resource ID—or vice versa—makes reconciliation painful and increases orphan risk.

### 7.3. Track Ephemeral Resources Too

Preview environments, temporary namespaces, short-lived databases, build artifacts, and ephemeral credentials need owners, expiry/TTLs, and cleanup workflows. Never omit temporary resources simply because they stay out of the main service catalog.

## 8. Reconciling Desired State with Actual Provider State

Reconciliation is central whenever workflow stores, queues, and providers drift out of sync.

### 8.1. Reconciliation Flow

1. Select workflow/resource cohort by incident scope.
2. Read desired state and state versions from authoritative sources.
3. Read resource inventory from providers via read-only APIs.
4. Match by provider ID, tags, deterministic names, and correlations.
5. Verify tenant, owner, region, resource type, and generation.
6. Classify as MATCHED, MISSING, ORPHAN_CANDIDATE, DUPLICATE_CANDIDATE, DRIFTED, or UNKNOWN.
7. Persist evidence and `observedAt`.
8. Decide state transition or manual review.
9. Execute mutations only after policy/approval.
10. Verify postconditions and update ledger/catalog.

### 8.2. Multi-Signal Matching

Never match solely by resource name, as names can collide or be reused. Combine:
- Provider resource ID.
- Immutable correlation tags.
- Logical resource key.
- Tenant/account/region.
- Creation timestamp window.
- Resource type/config fingerprint.
- Attachment/network/secret bindings.
- Workflow/provider operation references.

If evidence conflicts, never auto-adopt or delete resources.

### 8.3. Reconciliation Does Not Auto-Fix Every Drift

Separate three phases:
- **Observe:** read and classify.
- **Plan:** propose state transitions or mutations.
- **Apply:** execute policy/approval-cleared actions.

During incident recovery, prioritize observe/plan first. Applying destructive mutations or touching production resources may require explicit approval.

## 9. Deciding Between Resume, Retry, Compensate, or Manual Review

| Current evidence | Suggested decision | Conditions |
|---|---|---|
| Step un-dispatched, intent persisted | Resume dispatch | Valid lease/version |
| Provider confirms operation running | Resume polling | Use provider operation ID |
| Provider confirms resource created matching desired state | Reconcile then resume next step | Owner/tenant/config match sufficiently |
| Provider confirms no operation/resource exists | Retry same logical operation | Same idempotency key, retry budget remains |
| Timeout, provider lookup inconclusive | UNKNOWN/NEEDS_ATTENTION | Do not create a new operation |
| Resource exists yet owner/config mismatches | Manual review/security triage | Do not auto-adopt/delete |
| One step succeeded, next step failed | Resume or compensate per workflow policy | Evaluate dependencies/usage |
| Duplicate resource confirmed | Select canonical, plan duplicate cleanup | Approval, data/traffic safety |
| Cleanup sent yet response lost | Reconcile deletion state | Do not blindly repeat deletes |
| Workflow expired yet resource is in use | Preserve resource, escalate | Never delete solely because workflow expired |

### 9.1. Resume

Resume fits when:
- Prior steps have terminal evidence.
- Checkpoints/versions remain valid.
- Desired state has not changed.
- Current lease/fencing token is held.
- Required dependencies have recovered.

### 9.2. Retry

Retry fits when:
- The error is classified as retryable.
- Prior side effects are verified absent or the operation is idempotent.
- The same logical operation key is reused.
- Deadlines/retry budgets remain.
- Provider quotas/circuits permit.

### 9.3. Compensation

Compensation fits when:
- Workflows cannot proceed per business contract.
- Side effects occurred and safe compensating actions exist.
- Resources are unused or transitioned into safe states.
- Explicit owner/approval exists for destructive actions.
- Compensation has its own idempotency and audit trail.

### 9.4. Manual Review

Use NEEDS_ATTENTION when:
- Provider outcomes remain ambiguous.
- Ownership mismatches.
- Resources may hold data.
- Duplicate candidates cannot be distinguished.
- Side effects are irreversible.
- Security/audit evidence is missing.

Manual review is an owned state with deadlines and evidence—not a dumping ground where hard errors are forgotten.

## 10. Detecting and Resolving Duplicate Resources

Duplicates arise when:
- Retries use new idempotency keys.
- Old and new workers run concurrently.
- Providers create resources while responses drop.
- Queues replay after consumer dedup records expired.
- Workflow DBs restore to before side effects occurred.
- Human operators resubmit requests.
- Provider operations fire twice across failover.

### 10.1. Duplicate Detection

Compare:
- Logical resource keys.
- Correlation/idempotency tags.
- Tenant, service, environment.
- Provider resource IDs and creation timestamps.
- Configuration fingerprints.
- Attachment/network/secret bindings.
- Actual usage/traffic/data state.

Two resources sharing a name are not necessarily duplicates; two resources with different IDs yet identical logical keys and generations are strong duplicate candidates.

### 10.2. Selecting the Canonical Resource

Do not blindly keep the oldest or cheapest resource. Check:
- Which resource workloads are already using.
- Which resource holds the latest data.
- Which resource has proper secret/network bindings.
- Which resource the catalog references.
- Whether safe migration/replication is needed.
- Owner and change approvals.

### 10.3. Safe Duplicate Cleanup

1. Verify duplicates using multiple pieces of evidence.
2. Pick the canonical resource and update ledger/catalog.
3. Check workload traffic/data connections.
4. Check snapshots/backups and retention.
5. Detach routes/secrets/consumers per plan.
6. Obtain approvals for destructive actions.
7. Delete duplicates using operation IDs/idempotency.
8. Verify resources are gone with no lingering attachments.
9. Record audits, cost impact, and incident references.

Never delete a candidate just because it lacks a catalog record; it might be newly created during state lag.

## 11. Detecting and Handling Orphan Resources

Orphans are resources lacking valid owner/workflow mappings or active management. However, an unreconciled resource is not automatically an orphan.

### 11.1. Orphan Candidate Signals

- Provider resources lacking catalog mappings.
- Terminal workflows leaving resources outside desired state.
- Nonexistent or unauthorized owner/team.
- Expired TTLs.
- Prolonged absence of traffic/attachments.
- Correlation tags pointing to nonexistent workflows.
- Resources stuck pending/failed long-term.
- Rising costs without clear ownership.

These signals only surface candidates; verify before cleanup.

### 11.2. Grace Periods and Quarantine

A safe workflow:
- Detect candidates.
- Cross-check multiple sources.
- Tag as ORPHAN_CANDIDATE.
- Notify owners and start a grace period.
- Quarantine/deny-new-usage if policy permits.
- Take snapshots/backups where needed.
- Review dependencies, data retention, and legal/security constraints.
- Obtain cleanup approval.
- Delete and verify.
- Record audits and cost closure.

Never immediately delete resources created during incidents or holding unclassified data.

### 11.3. Orphans Can Signal Catalog Lag

If the catalog event stream lags, newly created resources may temporarily lack records. Factor in projection lag and creation windows to prevent wrongful cleanup. When evidence is insufficient, leave as UNKNOWN/ORPHAN_CANDIDATE.

## 12. Cleanup and Delete Are Also Workflows Needing Recovery

Deletes are often riskier than creates because side effects can be irreversible.

A cleanup workflow needs:
- Validation of owner, tenant, and resource generation.
- Verification of TTL/retirement requests.
- Confirmation resources are no longer used by workloads.
- Persisted intent and approvals.
- Delete dispatch with idempotency/correlation.
- Provider operation tracking.
- Verification of deletion or terminal retained state.
- Catalog/ledger updates.
- Reconciliation of attachments, snapshots, secrets, and DNS.

### 12.1. Delete Timeouts

If a delete request times out:
- Never assume the resource still exists.
- Never resend delete with a new key.
- Query provider operation/resource state.
- If DELETING, keep polling.
- If gone, reconcile to DELETED.
- If provider cannot confirm, keep UNKNOWN without marking cleanup complete.
- If delete failed, transition to NEEDS_ATTENTION with an owner.

### 12.2. Finalizers and Dependency Ordering

Resources have dependencies: databases need snapshots/backups; namespaces hold workloads; DNS points to ingresses; secret bindings serve deployments. Cleanups require explicit ordering and finalizers. Never wipe secrets/networking while workloads still rely on them if doing so causes outages; equally, never leave credentials dangling indefinitely after retirement.

## 13. Fencing and Stopping Stale Workers

After network partitions or worker pauses, old workers can wake up after new workers already claimed leases.

### 13.1. Leases and Fencing Tokens

Each ownership epoch carries a monotonically increasing fencing token. State stores and provider adapters must reject actions bearing older tokens. Where providers lack fencing support, adapters must check leases/epochs right before dispatch and rely on idempotency/conditional operations to narrow race windows.

~~~text
Worker A owns workflow wf-2042 with epoch 17
Worker A loses coordinator connection
Lease expires
Worker B claims workflow with epoch 18
Worker B reconciles provider state and resumes
Worker A resumes and attempts stale action with epoch 17
State/adapter rejects epoch 17
~~~

### 13.2. Checkpoint Compare-and-Set

Workers may transition state only if current version matches expected version. For example:
- Expected: RUNNING, version 17.
- Actual: RUNNING, version 18.
- Update from old worker is rejected.

This stops stale workers from overwriting newer state. However, database CAS alone cannot prevent provider calls dispatched before checking; enforce fencing/idempotency at side-effect boundaries.

## 14. Controlled Queue Replay

Replaying messages does not mean every message should re-execute.

### 14.1. Classifying Messages Before Replay

- **Safe to replay:** consumer idempotent, state/version still valid.
- **Already applied:** dedup/inbox or state proves already processed.
- **Expired:** deadline/TTL passed, no longer valid.
- **Superseded:** newer desired generation replaced it.
- **Needs reconciliation:** side-effect outcome unclear.
- **Manual review:** destructive/security-sensitive or lacking evidence.
- **Dead-letter:** terminal errors needing root-cause fixes first.

### 14.2. Replay Plan

1. Scope cohort by incident/time/partition/job type.
2. Snapshot offsets and message IDs.
3. Join against workflow state and outbox/inbox.
4. Deduplicate logical operations.
5. Reconcile external side effects.
6. Drop expired/superseded messages per policy.
7. Set rates/concurrency/priorities.
8. Replay a small batch in staging/canary if possible.
9. Watch duplicates, DLQ, provider throttling, and oldest age.
10. Ramp throughput gradually.
11. Verify terminal outcomes and catalog consistency.
12. Retain replay reports/audits.

### 14.3. Do Not Replay by Blindly Resetting Offsets

Resetting consumer offsets can:
- Skip unprocessed messages.
- Rerun already-executed side effects.
- Violate ordering.
- Bypass expired dedup retention.
- Trigger retry storms.

Use workflow state/outbox/inbox and provider inventories to decide replay ranges—never rely on a raw offset alone.

## 15. Recovery Ordering and Cohort Rollout

After major incidents, reviving all workflows simultaneously can overwhelm providers or spark state races.

A reference order:
1. Secure identity, KMS, secrets, and audits.
2. Restore state stores and verify schemas/consistency.
3. Fence old workers/leaders.
4. Restore brokers, outbox/inbox, and offsets.
5. Run read-only inventory/reconciliation.
6. Resolve UNKNOWN and partial side effects.
7. Restore catalog/resource ledgers.
8. Resume critical recovery/cleanup/revocation.
9. Resume production workflows by cohort.
10. Resume standard onboarding/provisioning.
11. Resume preview/noncritical jobs.
12. Drain DLQs/replay approved messages.
13. Re-enable normal admission.
14. Verify SLIs/SLOs and close the incident.

Exact order follows your dependency graph. Never start workers before state and dedup evidence are ready.

### 15.1. Cohort Recovery

Partition cohorts by:
- Provider/region.
- Resource type.
- Tenant/team.
- Workflow state.
- Risk/criticality.
- Age/deadline.
- Side-effect uncertainty.

Start with a small cohort with an owner and rollback plan. Expand only once consistency and provider capacity are verified.

### 15.2. Backpressure During Recovery

- Cap worker concurrency.
- Respect provider rates/quotas.
- Prioritize cleanup/revocation/recovery per policy.
- Do not batch-run expired preview jobs.
- Isolate queues by provider/resource type.
- Jitter retries.
- Monitor queue age and recovery capacity.
- Preserve headroom for normal serving/control traffic.

## 16. Human Intervention and NEEDS_ATTENTION

Not every state resolves automatically. Cases needing owner review include:
- Resource exists yet owner mismatches.
- Two databases hold diverging data.
- Provider offers no reliable lookup.
- Non-idempotent side effects.
- Deletions carrying data-loss risk.
- Compromised credentials/secrets.
- Workflows restored from excessively old snapshots.
- Incomplete audit evidence.

### 16.1. Manual Task Contracts

Every task needs:
- Incident/workflow/resource IDs.
- Summary of knowns and unknowns.
- Evidence links and timestamps.
- Possible actions and risks.
- Primary owner and fallback.
- Approval requirements.
- Deadlines/escalation.
- Audit results.

Never assign "investigate" tasks lacking context and clear next decisions.

### 16.2. Manual Overrides

When operators must adjust state:
- Use only audited tools/APIs—never raw DB edits when controlled paths exist.
- Require explicit reasons and evidence.
- Verify state versions/preconditions.
- Enforce risk-aligned approvals.
- Record before/after values and actors.
- Trigger reconciliation post-override.
- Schedule follow-ups to ensure automation stops repeating the bug.

## 17. Audits and Chain of Custody

Recovery touches production resources, secrets, tenant boundaries, and destructive actions. Track who decided what based on which evidence.

Audit records should contain:
- Incident ID.
- Actor/service identity.
- Operation/workflow/resource IDs.
- Action: pause/resume/retry/replay/reconcile/compensate/delete.
- Before/after states and versions.
- Evidence references.
- Approval/change tickets.
- Timestamps.
- Provider operation IDs.
- Results/reasons.
- Correlation IDs.

Never log plaintext secrets or tokens. Audit stores need retention/integrity protections and restricted access. Unaudited manual overrides destroy post-incident explainability.

## 18. Developer-Facing Statuses and Messages During Recovery

During recovery, developers need to know where requests stand and whether to act.

| State | Suggested message | User action |
|---|---|---|
| RECOVERY_PAUSED | Request paused while verifying resource state | Wait; do not resubmit |
| RECONCILING | Reconciling with provider | Monitor |
| RESUMING | Resuming from verified step | Monitor |
| RETRY_WAIT | Will retry same request after backoff | Do not resubmit |
| NEEDS_ATTENTION | Partial resources created; requires platform handling | View ticket/status |
| COMPENSATING | Running compensating action per workflow | Do not modify resource |
| SUCCEEDED | All postconditions verified | Proceed to use |
| FAILED | Verified terminal failure, no uncertain side effects | Fix cause or submit new request |
| UNKNOWN | Outcome not yet determined | Do not create new request |

Show last observed timestamp, source, affected step, and next update. Never leak provider account/secret details.

## 19. SLIs/SLOs for Workflow Recovery

Measure recovery capability, not just orchestrator uptime.

| SLI | Definition | Meaning |
|---|---|---|
| Recovery classification coverage | Ratio of affected workflows classified within deadline | Visibility into incident scope |
| Reconciliation completion | Ratio of UNKNOWN/partial ops reconciled | Reduces ambiguity |
| Duplicate prevention | Count of duplicate side effects in recovery cohort | Measures idempotency/fencing |
| Orphan detection coverage | Ratio of provider resources mapped to owners/workflows | Prevents lost resources |
| Safe resume rate | Ratio of workflows resuming without manual repair | Checkpoint quality |
| Recovery time | Duration from incident mitigation to terminal consistent state | Recovery capability |
| Replay correctness | Ratio of replays causing zero duplicates/skips | Queue recovery safety |
| Cleanup verification | Ratio of deletes/compensations with postcondition proof | Destructive action safety |

### 19.1. Do Not Optimize Recovery Time by Skipping Evidence

A fast recovery that spawns duplicate databases or deletes live resources is not a success. Recovery SLIs must pair with correctness guardrails, manual review rates, and post-incident findings.

### 19.2. Error Budgets and Backlogs

During recovery, track:
- Count of UNKNOWN workflows.
- Oldest NEEDS_ATTENTION age.
- Orphan/duplicate candidates.
- Replay backlog and throughput.
- Provider rate limits.
- Resource cleanup age/cost.
- Terminal outcome verification.
- User-visible status freshness.

## 20. Runbook: Recovering Workflows After a Worker/Broker Incident

1. Declare incident and scope affected workers/brokers.
2. Pause affected consumers or enable RECOVERY_ONLY.
3. Preserve workflow DB, queue offsets, outbox/inbox, and logs.
4. Fence stale workers/leases.
5. Determine recovery points and schema/version compatibility.
6. Group workflows into cohorts by state/step/provider.
7. Reconcile workflow records against provider inventories.
8. Record provider operation/resource IDs into the resource ledger.
9. Classify workflows as resume, retry, compensate, expired, or NEEDS_ATTENTION.
10. Handle duplicate/orphan candidates with proper approvals.
11. Replay deduplicated messages in rate-limited batches.
12. Resume critical workflows first.
13. Watch provider quotas, queue age, and duplicate signals.
14. Verify terminal outcomes, catalog, secrets, and runtime.
15. Reopen normal admission cohort by cohort.
16. Document recovery report and follow-up actions.

## 21. Runbook: Unknown, Duplicate, and Orphan Resources

### 21.1. Unknown Outcomes

- Preserve logical operation/idempotency keys.
- Query provider operations and resource inventories.
- Match by provider IDs, tags, tenant, region, and generation.
- Never retry using a new key.
- Update evidence/`observedAt`.
- Resume if postconditions pass; otherwise mark NEEDS_ATTENTION.

### 21.2. Duplicate Candidates

- Confirm matching logical resource keys and generations.
- Check traffic/data/attachments.
- Pick canonical resource with the owner.
- Draft cleanup plan and obtain approval.
- Detach dependencies in sequence.
- Delete candidate via idempotent operation.
- Verify absence and update ledger.

### 21.3. Orphan Candidates

- Check catalog lag and workflow cohorts.
- Locate owner/correlation tags.
- Confirm no active workload/traffic/data dependencies.
- Quarantine and enforce a grace period.
- Notify owners.
- Clean up only after approval/policy clearance.
- Record audits and cost closure.

## 22. Testing Recovery and Idempotency

| Test | Scenario | Expected outcome |
|---|---|---|
| Worker crash before dispatch | Crash after persisting intent | Resumes same operation |
| Worker crash after provider create | Response lost before persisting ID | UNKNOWN then reconciles; zero duplicates |
| Duplicate message | Event delivered twice | Single logical side effect |
| Stale worker resumes | Old lease epoch | Rejected by fencing/CAS |
| DB restored behind provider | Workflow DB older than resource | Reconciles inventory before replay |
| Queue offset rollback | Consumer redelivers message | Deduplicated via inbox/idempotency |
| Outbox relay crash | Crash after publish before mark-sent | Duplicate event creates no duplicate action |
| Provider lookup unavailable | Cannot verify side effect | NEEDS_ATTENTION, retries disabled |
| Same key, same payload | Client retries logical request | Returns existing operation |
| Same key, different payload | Misused key | Conflict; no mutation |
| Partial create workflow | Repo created, DB unfinished | Resumes step or compensates per policy |
| Delete timeout | Provider may have deleted | Reconciles prior to retrying delete |
| Duplicate database | Two resources share logical key | Canonical selection + approved cleanup |
| Orphan resource post-outage | Resource lacks catalog record | Candidate/grace period; no auto-delete |
| Expired preview replay | Old cleanup job replayed | Checks lifecycle generation/TTL |
| Out-of-order event | Older state version arrives late | Never overwrites newer state |
| Replay storm | Large post-outage backlog | Bounded concurrency/backpressure |
| Provider 429 during recovery | Low quota | `Retry-After` and slow ramp |
| Manual override | Operator adjusts state | Approvals, CAS, audit, and reconciliation |
| Partial secret binding | Resource Ready, secret unbound | Service not marked usable |
| Cleanup with active workload | Orphan candidate carries traffic | Blocks destructive cleanup |
| Cross-tenant tag collision | Resource tags lack scope | Never adopts into wrong tenant |
| Recovery cohort canary | Single cohort resumed | Verified before expanding |
| Recovery completion | All workflows terminal | Ledger/catalog/provider consistent |

### 22.1. Contract Tests

- Idempotency key lifecycles and retention.
- State transition/terminal rules.
- Checkpoint transaction boundaries.
- Provider adapter unknown outcomes.
- Resource ledger uniqueness.
- Fencing epochs/CAS.
- Replay eligibility and dedup.
- Compensation safety preconditions.
- Orphan grace periods.
- Tenant ownership matching.
- Audit record completeness.
- Status/API retry guidance.

### 22.2. Live Drills

In staging:
1. Run workflows with multiple provider side effects.
2. Kill workers right before/after dispatch.
3. Drop provider responses after side effects complete.
4. Restore the workflow DB to an older checkpoint.
5. Replay duplicate/out-of-order events.
6. Slow down provider inventory APIs.
7. Generate duplicate/orphan candidates.
8. Execute recovery plans cohort by cohort.
9. Confirm zero duplicates, preserved ownership, and zero wrongful cleanups.
10. Measure recovery time and update runbooks.

Never inject destructive faults onto production resources or live tenants without authorization and a blast-radius plan.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Retrying with a new request ID | Creates duplicate resources | Stable logical operation/idempotency keys |
| Treating workflow DB as actual truth | Misses provider side effects | Reconcile provider inventories |
| Treating provider resource existence as workflow success | Secrets/catalog/deploy may be incomplete | Verify all postconditions |
| Replaying the entire queue | Duplicates and misordering | Cohorts, dedup, and replay plans |
| Resetting offsets arbitrarily | Skips or replays wrong messages | Join outbox/inbox/workflow state |
| ACKing before durable checkpoints | Lost jobs | Persist-before-ack contracts |
| Resuming workers before fencing | Stale workers run concurrently | Fence old epochs |
| Restoring DB then launching workers immediately | Post-restore side effects repeat | Reconcile actual state first |
| Deleting resources lacking catalog records | Deletes newly created resources | Orphan candidates + grace periods |
| Treating delete timeouts as delete failures | Duplicate deletes or wrong states | Query provider before retrying |
| Always deleting all steps on compensation | Destroys live resources/data | Business-specific compensation |
| Unaudited manual state edits | Lost forensic evidence | Audited recovery actions |
| Too-short dedup retention | Late replays create duplicates | Match retention to replay horizon |
| Matching solely on resource names | Cross-tenant/wrong adoption | Multi-signal matching |
| Draining queues at max speed immediately | Provider recovery storm | Bounded cohorts/ramps |
| Unowned NEEDS_ATTENTION states | Unmanaged lingering resources | Owners/deadlines/escalation |
| Green status before postconditions | Developers hit unusable resources | Evidence-based terminal success |
| Cleanup without checking traffic/data | Data loss or outages | Usage/ownership/approval checks |

## 24. Safe Workflow Recovery Checklist

Before resuming/replaying after an incident, confirm:

1. **Incident scope:** Are provider, region, tenant, workflow type, and time window clear?
2. **Freezes:** Are admission/worker modes and allowed actions recorded?
3. **Evidence:** Are DBs, queues, outbox/inbox, logs, audits, and provider inventories preserved?
4. **Identities:** Are request/workflow/step/attempt/event/provider IDs linked?
5. **Idempotency:** Are stable keys, dedup retention, and provider capabilities clear?
6. **Checkpoints:** Intent persisted before dispatch; outcomes verified?
7. **Resource ledger:** Do resources record owner, tenant, environment, and provider IDs?
8. **Reconciliation:** Desired/actual state compared using multi-signal evidence?
9. **Decisions:** Each cohort classified as resume/retry/compensate/manual/expired?
10. **Fencing:** Are stale workers/leaders blocked from causing side effects?
11. **Replay:** Offsets/messages deduplicated, ordered, deadline-checked, and rate-limited?
12. **Duplicates:** Canonical resource selection and cleanup approvals clear?
13. **Orphans:** Grace periods, owner notices, usage/data checks, and audits?
14. **Deletes:** Side effects and postconditions verified?
15. **Secrets:** Credential/secret bindings and rotation states valid?
16. **Capacity:** Sufficient provider quotas, queue, DB, and worker headroom?
17. **User status:** Honest UNKNOWN/DEGRADED/NEEDS_ATTENTION and next actions?
18. **Ownership:** Primary owners, fallbacks, deadlines, and escalation?
19. **Validation:** Cohort canaries, terminal outcomes, and catalog/provider consistency?
20. **Closure:** Recovery report, RPO/RTO, duplicate/orphan counts, and follow-ups?

### Hands-On Exercise: Recovering Provisioning After a Broker Outage and Database Rollback

An IDP serves 40 development teams. Its service creation workflow:
- Creates a catalog record.
- Creates a Git repository.
- Provisions PostgreSQL.
- Binds secrets.
- Deploys the workload.
- Runs smoke tests.
- Updates service readiness.

At 10:00, the message broker loses a partition for 12 minutes. Worker A sent a PostgreSQL creation request to the provider yet timed out before saving the provider resource ID. Worker B receives the redelivered message once the broker recovers. Concurrently, the workflow database fails over to a replica with 60 seconds of replication lag. Several preview environment cleanup jobs are also replayed. The portal displays numerous requests as Pending; some provider resources may already exist without appearing in the catalog.

Design:

**A — Incident scope:** Determine workflow cohorts, partitions/offsets, worker versions, database recovery points, provider regions, and potential side effects.

**B — Freeze policy:** Decide admission limits, worker pauses, read-only modes, and emergency recovery actions; assign approvers.

**C — Identity/checkpoints:** Map request/workflow/step/attempt/idempotency/event/provider IDs; identify trustworthy checkpoints.

**D — Resource ledger:** Design records for PostgreSQL/repositories/namespaces/secrets; specify correlation tags and uniqueness constraints.

**E — Reconciliation:** Discover created resources missing workflow commits; match tenant/service/environment/generation; classify matched, unknown, duplicate, and orphan candidates.

**F — Recovery decisions:** Choose resume, retry with same key, compensate, or NEEDS_ATTENTION for each step.

**G — Queue replay:** Separate replayable, deduplicated, expired, and manual-review messages; set batch/concurrency/rate limits.

**H — Cleanup safety:** Handle replayed preview cleanups, active workloads, finalizers, snapshots, and orphan grace periods.

**I — Fencing/ownership:** Block old workers from continuing; specify lease epochs, CAS, and manual override audits.

**J — Validation:** Write at least fifteen tests covering crash-before/after-provider-call, DB rollback, duplicate messages, unknown outcomes, stale workers, delete timeouts, orphans, duplicates, cross-tenant mismatches, replay storms, and recovery canaries.

Deliverables should include an incident recovery plan, state/identity map, resource ledger schema, reconciliation matrix, retry/resume/compensation policy, queue replay plan, cleanup approval flow, runbooks, SLIs, and a test matrix. Success is achieved when the platform team can establish **which resources each logical request created, which side effects occurred, which steps can resume, which actions need compensation, and which resources need owner intervention**—without creating duplicates or deleting the wrong resources.

**Post-incident workload recovery is the process of restoring consistency among intent, workflow state, and actual resources.** When an IDP keeps identities stable, checkpoints before side effects, maintains a complete resource ledger, reconciles before retrying, fences stale workers, and replays in bounded cohorts, the platform resumes work without losing resource tracking or triggering unintended changes.
