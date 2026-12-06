# Failed Workflows Leave Orphan Resources Behind

## 1. Why Can Failed Workflows Leave Orphan Resources Behind?

An **Internal Developer Platform (IDP)** helps developers create services, provision resources, and deploy along standardized paths. A service creation request may create a repository, database, queue, identity binding, DNS record, secret reference, namespace, and deployment across different systems. Each system commits independently; workflow orchestration coordinates the steps but cannot open a single distributed transaction spanning every provider.

For example, a developer requests creation of an API service. The platform successfully creates a repository, database, and workload identity. The deployment step fails because the image fails an admission policy. The workflow stops in `FAILED` state while the database, repository, and identity remain. Without ownership records, lifecycle states, and recovery paths, these become orphan resources: continuing to accrue costs, expanding attack surface, confusing operators, or getting accidentally deleted when another cleanup job runs.

**A failed operation does not automatically make earlier side effects vanish.** The IDP must know which resources were created, by which operation, who owns them, whether consumers or data exist, and what safe action comes next. Cleanup is only one of several possible outcomes; in some cases, resources should be retained, adopted, reconciled, or sent to manual review.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish orphan resources, abandoned resources, unmanaged resources, and dangling references.
2. Explain failure windows that produce orphan resources in distributed workflows.
3. Design ownership/provenance metadata and multi-provider inventory.
4. Detect unmanaged resources without relying solely on names.
5. Classify resources by data, consumers, owner, and lifecycle before acting.
6. Design quarantine, adoption, reconciliation, and cleanup with preconditions.
7. Use idempotency, leases, finalizers, and state transitions to prevent duplicate cleanup.
8. Build guardrails, auditing, metrics, tests, and incident runbooks for orphan resources.

## 2. What Is an Orphan Resource?

An orphan resource is a resource that still exists in a provider or runtime while lacking a valid, verifiable management relationship to a corresponding resource intent, owner, or lifecycle operation.

Examples:
- Database exists while its component record was deleted.
- PersistentVolumeClaim deleted while the underlying cloud disk remains.
- DNS record pointing to a load balancer no longer managed by the catalog.
- Cloud IAM role created during provisioning where the binding step failed.
- Repository scaffolded while the workflow failed to persist the repository URL.
- Queue persisting after the service owner retired the service.
- Secret/certificate binding still active even though the workload was deleted.
- Load balancer or IP allocated while the deployment step never completed.

Orphan does not mean inactive. A database carrying live traffic and data may have lost its management mapping while still serving production. Conversely, a resource with zero traffic for several days may be a valid preview environment waiting for its user.

## 3. Distinguishing Orphan, Abandoned, Unmanaged, and Dangling References

Accurate classification drives the right action.

| Concept | Meaning | Example | Initial Action |
| --- | --- | --- | --- |
| Orphan resource | Resource lacking a valid owner/management relation | Database without catalog binding | Investigate and verify ownership |
| Abandoned resource | Owner still knows the resource yet no longer needs it | Expired preview environment | Confirm retention, then retire |
| Unmanaged resource | Resource existing outside the IDP lifecycle | Database created manually in cloud | Discover, classify, and consider importing |
| Dangling reference | Metadata pointing to a resource that no longer exists | Catalog storing a deleted volume ID | Reconcile reference |
| Temporarily unobserved | Controller cannot read resource due to outage/stale read | Provider API times out | Leave intact, retry readback |
| Shared resource | Used by multiple consumers concurrently | Shared DNS zone or queue cluster | Manage under shared owner; never clean up per single service |

Never label a resource an orphan just because a single query missed it or a catalog record lacks a field. Require multi-source evidence and an appropriate observation window.

## 4. Failure Windows That Create Orphan Resources

Orphan resources commonly arise at the boundary between external side effects and persisting results into the control plane.

### Failure Windows

1. Workflow records step intent, yet the worker crashes before calling the provider.
2. Provider receives the request and creates the resource, yet the response is lost.
3. Provider returns success, yet the worker crashes before persisting the resource ID.
4. Resource is created and its ID saved, yet the follow-up event fails to publish.
5. A later step fails and compensation does not run.
6. Compensation runs, yet provider times out with unclear outcome.
7. Operation is cancelled while the provider operation continues executing.
8. Catalog/service record is deleted before provider resources are retired.
9. Owner/team changes without updating ownership mappings.
10. Controller or adapter rolls back and no longer recognizes the new resource schema.

### Illustrative Failure Path

~~~mermaid
flowchart TD
    A[Create service request] --> B[Create repository]
    B --> C[Provision database]
    C --> D[Persist provider resource ID]
    D --> E[Create identity binding]
    E --> F[Deploy workload]
    F --> G{Health check}
    G -->|Pass| H[Mark service READY]
    G -->|Fail| I[Start recovery]
    I --> J{Compensation safe?}
    J -->|Yes| K[Retire eligible resources]
    J -->|No or unknown| L[Quarantine and owner review]
~~~

Every boundary requires an operation record durable enough for recovery to tell which steps committed and which resources need inspection.

## 5. What Risks Do Orphan Resources Pose?

### Cost and Capacity

- Databases, disks, IPs, load balancers, and node pools keep accruing charges.
- Occupied quotas cause valid requests to fail.
- Queues, buckets, and log volumes accumulate storage.
- Unretired preview environments inflate platform costs.

### Security

- IAM roles or service accounts retain permissions.
- Secrets/certificates remain valid after workloads disappear.
- DNS records point to unowned endpoints.
- Buckets or databases fall outside policy monitoring.
- Legacy firewall rules leave unnecessary access paths open.

### Reliability and Operations

- Catalog displays wrong dependencies or owners.
- Provider inventory and IaC state drift apart.
- Reused resource names cause confusion.
- Cleanup accidentally deletes resources with active consumers.
- Incident responders cannot tell who is accountable.

### Data Governance

- Databases or object storage retain data without a retention owner.
- Backups go unmonitored.
- Automated cleanup deletes data unexpectedly.
- Legal holds or retention policies get bypassed.

## 6. Design Ownership and Provenance at Resource Creation Time

Every resource provisioned via the IDP should carry metadata answering: who requested it, which operation created it, which capability owns it, and which lifecycle it belongs to.

### Minimum Metadata

- Stable resource ID from the provider.
- Logical resource reference in the catalog.
- Operation ID and step ID.
- Service/component owner.
- Tenant, environment, account/project, and region.
- Resource kind and capability owner.
- Created timestamp and last verified timestamp.
- Config/profile version or provider adapter version.
- Lifecycle state and retention class.
- Cleanup policy/reference.
- Adoption state if the resource was handed off.

### Illustrative Tagging

~~~yaml
metadata:
  tags:
    idp.managed: "true"
    idp.module: "database-provisioning"
    idp.serviceRef: "component:default/orders-api"
    idp.ownerRef: "group:default/team-checkout"
    idp.operationId: "op-01JQ9K8D"
    idp.environment: "production"
    idp.lifecycle: "active"
    idp.createdAt: "2026-12-01T10:00:00Z"
~~~

Tags are evidence, not absolute authority. Users or other automation can edit or remove tags. The control plane must keep its own ownership records and cross-check provider metadata.

## 7. Resource Identity Must Be Stable

Never rely on display names as the sole identity.

A database named `orders` can exist across multiple accounts, projects, regions, or environments. A repository can be renamed. A DNS record can change targets. Identity should include:
- Provider type.
- Account/project/subscription.
- Region/zone if applicable.
- Resource kind.
- Immutable provider ID.
- Logical ID in the IDP.
- Tenant/service ownership context.

If a provider lacks stable immutable IDs, establish a documented composite key with rules for renames/recreations. Never match resources automatically by similar names alone.

## 8. Resource Lifecycles Must Have Clear States

Lifecycle states distinguish resources that are provisioning, active, pending retirement, or under recovery.

| State | Meaning |
| --- | --- |
| `REQUESTED` | Intent accepted |
| `PROVISIONING` | Provider operation in progress |
| `ACTIVE` | Resource verified with an owner |
| `DEGRADED` | Resource exists yet has health/management issues |
| `ORPHAN_SUSPECTED` | Signs of broken management link |
| `QUARANTINED` | Automated mutations restricted during investigation |
| `ADOPTION_PENDING` | An owner has proposed taking over management |
| `RETIRING` | Approved for retirement and being torn down |
| `DELETED` | Provider confirmed deletion |
| `RECOVERY_REQUIRED` | Requires operator intervention |
| `UNKNOWN` | Insufficient evidence to conclude |

Never jump directly from timeout to `DELETED` or from missing catalog record to `RETIRING`. Every transition requires actor/controller, reason, expected revision, and evidence.

## 9. Building a Multi-Source Inventory

Detecting orphans requires combining multiple sources because no single source reflects full actual state.

### Data Sources

- Service catalog: components, owners, dependencies, and lifecycles.
- Provisioning operation store: requests, steps, attempts, provider IDs.
- IaC state backend: logical addresses and provider resource mappings.
- Provider APIs: live resources, tags, status, and creation metadata.
- Kubernetes API: objects, owner references, labels, finalizers, and PVCs/PVs.
- Cloud asset inventory: accounts, projects, regions, resource kinds.
- Secrets/identity manager: bindings, credential versions, and last-used data.
- DNS/network inventory: records, routes, load balancer targets.
- Billing/cost data: resource spend and chargeback owner.
- Audit logs: actors, operations, resource mutations, and deletion history.

Inventory records should store source, read timestamp, revision, and confidence level. Stale data must never be presented as live actual state.

## 10. Discovery Must Tolerate Eventual Consistency

Provider inventories and control planes can update slowly. A newly created resource may not appear immediately in asset inventory; a recently deleted resource can linger in caches.

### Discovery Safeguards

- Record last successful scan and provider watermarks.
- Perform direct readbacks for critical suspected resources.
- Distinguish authoritative `NOT_FOUND` from stale/partial responses.
- Retry read-only calls with backoff.
- Cross-check provider request IDs and operation IDs.
- Never run destructive cleanup off a single failed scan.
- Mark stale inventory sources as `UNKNOWN`.
- Enforce a grace period after provisioning/deletion.

If a provider API is unavailable, the discovery job must report degraded coverage instead of concluding that all unowned resources are orphans.

## 11. Orphan Detection via Reconciliation

Reconciliation compares authoritative sources to spot mismatches.

### Types of Mismatches

- Provider resource has an ID with no control-plane mapping.
- Catalog binding points to a nonexistent provider ID.
- Terminal `FAILED` operation while the resource remains `ACTIVE`.
- IaC state omits a resource present in provider inventory.
- Provider owner tag differs from catalog owner.
- Resource exceeded TTL yet still has active consumers.
- Secret binding persists after workload retirement.
- PVC/PV or cloud disk remains after namespace deletion.

### Illustrative Detection Rule

~~~yaml
rule:
  name: provider-resource-without-owner
  resourceKinds:
    - database
    - object-storage
    - load-balancer
  conditions:
    providerResourceExists: true
    controlPlaneOwnerMissing: true
    lastObservedAgeHours:
      greaterThan: 24
  action:
    type: ORPHAN_SUSPECTED
    requireDirectReadback: true
    autoDelete: false
~~~

Rules only raise suspicion and trigger verification. Never turn a detection rule directly into a delete command.

## 12. Risk Classification Before Taking Action

Not every orphan resource carries the same level of danger.

| Risk Class | Characteristics | Handling Direction |
| --- | --- | --- |
| Low | Empty sandbox, no consumers, TTL expired | Can enter quarantine, then policy-governed auto-cleanup |
| Medium | Dev/staging resource, known owner, missing mapping | Verify owner, adopt or retire |
| High | Production resource with traffic or dependencies | Preserve; incident/owner review |
| Critical | Sensitive data, identity, or security exposure | Escalate to Security/Data Owner; tighten access immediately |
| Unknown | Missing evidence, stale provider, ambiguous owner | No destructive actions; continue discovery/manual review |

Risk assessment must weigh data classification, internet exposure, identity privileges, consumer count, criticality, and reversibility—not just monthly cost.

## 13. Quarantine Before Cleanup

Quarantine is a phase that restricts changes to allow investigation and preserve the resource.

### Quarantine May Include

- Marking `ORPHAN_SUSPECTED`/`QUARANTINED` in the control plane.
- Blocking other workflows from automatically adopting or deleting.
- Pausing potentially destructive controller actions.
- Preserving the resource and data intact.
- Gathering provider readbacks, tags, usage, and audit trails.
- Notifying the owner via verified contact routes.
- Setting review deadlines and escalation.

Quarantine does not necessarily mean disabling traffic or revoking all permissions. For a production database serving live traffic, doing so could cause an outage. Choose containment measures based on the threat model and owner.

## 14. Owner Verification Process

Trace ownership using multiple pieces of evidence:
1. Operation creator and service owner at creation time.
2. Provider tags and resource IDs.
3. Catalog history/audit events.
4. IaC repository/state mappings.
5. Billing account/cost center.
6. Network/DNS consumer references.
7. Secret/identity bindings.
8. Service teams and dependency graphs.

If two sources conflict, do not mechanically pick the newest one. Determine the source of truth for that metadata type and record provenance. Resources with multiple consumers need a shared owner or confirmed dependency owner.

## 15. Adoption: Bringing Orphan Resources Back Under Management

A resource can become orphaned due to a lost control-plane record, a failed migration, or a service owner change. If the resource remains valid, adoption is usually safer than deletion.

### Adoption Workflow

1. Discover the provider resource and immutable ID.
2. Verify account/project, region, and resource kind.
3. Determine owner/tenant and data classification.
4. Check for consumers, traffic, or data.
5. Verify policy, encryption, backup, and network exposure.
6. Create a logical resource record in the IDP.
7. Import/rebind into IaC/state backend per contract.
8. Record provenance as discovered/imported; do not pretend the resource was newly created.
9. Run a read-only plan/reconciliation.
10. Allow controller mutations only after owner sign-off and passing invariants.

### Illustrative Adoption Record

~~~yaml
apiVersion: idp.example/v1
kind: ResourceAdoption
metadata:
  adoptionId: adopt-2026-014
spec:
  providerResourceId: db-882
  resourceKind: database
  account: prod-account-a
  region: region-a
  ownerRef: group:default/team-checkout
  source: orphan-recovery
  evidence:
    - provider-readback-882
    - audit-operation-1192
status:
  phase: VERIFIED
~~~

Never auto-import resources with ambiguous owners/data. Adoption alters control-plane ownership and requires auditing and authorization.

## 16. Cleanup Must Have Preconditions

Cleanup is a destructive operation. Before deleting, prove the resource is in scope and carries no remaining retention obligations.

### Preconditions

- Provider resource ID matches inventory snapshot.
- Ownership/provenance is verified.
- No active consumers or dependencies exist.
- No critical traffic/connections exist.
- Data retention/legal hold permits deletion.
- Backup/restore requirements are satisfied.
- Resource is not shared.
- Resource was not adopted or modified after review.
- Cleanup approval/policy is valid.
- Expected generation/revision still matches right before deletion.

If any precondition is `unknown`, halt cleanup and route to manual review.

## 17. Two-Phase Cleanup: Mark Then Delete

Avoid deleting immediately when a detection job spots an orphan.

### Phase 1 — Mark/Quarantine

- Flag `ORPHAN_SUSPECTED`.
- Record reason and evidence.
- Notify the owner.
- Wait through a grace period.
- Run consumer/usage checks.
- Allow the owner to claim/adopt or request retention.

### Phase 2 — Controlled Delete

- Revalidate every precondition.
- Create a dedicated cleanup operation.
- Use an idempotency key.
- Invoke provider delete.
- Poll to terminal status.
- Read back to confirm the resource is gone.
- Update the control plane and audit log.
- If the provider times out, transition to `UNKNOWN` and reconcile before retrying.

Never treat HTTP `202` or an accepted delete request as proof that the resource has been deleted.

## 18. Do Not Delete Resources Merely Because They Have No Traffic

A resource can receive zero requests for long periods while remaining essential:
- Databases serving scheduled batch jobs.
- Buckets storing backups or audit evidence.
- DNS records serving failover.
- Queues awaiting seasonal events.
- Certificates used by low-frequency integrations.
- Disaster recovery replicas.
- Warm standbys or reserved capacity.

Evaluate telemetry across full business cycles, scheduled workloads, retention classes, and owner confirmation. "No traffic" is a signal, not sufficient proof for deletion.

## 19. Handling Data-Bearing Resources

Databases, object storage, volumes, queues, and backups require dedicated policies.

### Data Safety Checks

- Data classification and retention owner.
- Existing backups/snapshots and restore tests.
- Legal holds or retention locks.
- Replication/backup dependencies.
- Consumer and writer inventory.
- Last successful access/write over an appropriate window.
- Encryption key lifecycle.
- Export/archive requirements.
- Data deletion approval and evidence.

If the data owner cannot be identified, never auto-delete. Keep the resource quarantined under controlled access and escalate to Data Governance/owner authorities.

## 20. Identity, Secrets, and Security Resources

Some orphan resources create severe security risk despite low billing cost.

### Identity Bindings

- Identify which workloads still use the binding.
- Check last-used/credential activity within data limits.
- Revoke redundant bindings via controlled change processes.
- Verify no valid workload loses required access.
- Inspect remaining role/policy attachments.

### Secrets and Certificates

- Distinguish secret objects from secret references.
- Check consumers and rotation state.
- Revoke compromised credentials.
- Never restore old secrets merely to roll back.
- Never log secret values into orphan inventory.
- Verify certificate trust and expiry.

### Network/DNS

- Identify targets and traffic.
- Check shared routes/load balancers.
- Drain/cut over before removing records receiving live traffic.
- Preserve management paths and break-glass access.
- Never use allow-all rules as a cleanup/recovery shortcut.

## 21. Kubernetes Orphan Resources

Kubernetes has many object types with distinct ownership and deletion semantics.

### Examples

- Pods/ReplicaSets missing owner references.
- PVCs persisting after workload/namespace deletion.
- PersistentVolumes with `Retain` reclaim policy.
- `LoadBalancer` Services deleted while provider LBs remain uncleaned.
- Namespaces stuck on finalizers.
- Secrets/ConfigMaps with no remaining consumers.
- CRD objects lacking compatible controllers.

### Investigation Steps

- Inspect `ownerReferences`, labels, annotations, and finalizers.
- Cross-check namespace/service catalog owners.
- Check PVC/PV bindings and reclaim policies.
- Query the cloud provider for actual disks/LBs.
- Check controller events and deletion timestamps.
- Identify shared resources prior to cleanup.

Never delete a PV or volume merely because the PVC vanished. Reclaim policy and data retention dictate the action.

## 22. Git Repositories and CI Resources

Scaffolded repositories can be left behind when provisioning fails.

### Checks

- Does the repo have commits beyond the template?
- Are there collaborators, branch protections, or open PRs?
- Are webhooks/CI runners still active?
- Does the repo have release/artifact references?
- Are there audit/retention requirements?
- Has the owner team accepted the repo?

Empty workflow-created repos can be archived after a grace period. Repos with developer commits require owner review; never auto-delete just because the catalog record is missing.

## 23. DNS, Load Balancers, and Network Artifacts

Network artifacts can continue receiving traffic even after a service record disappears.

### Detection

- DNS records pointing to unowned targets.
- Load balancers lacking service bindings.
- Unreferenced IP allocations.
- Firewall rules lacking a change owner.
- Routes/gateways retaining stale targets.
- Certificate bindings lacking consumers.

### Safe Cleanup

1. Check traffic and DNS TTLs.
2. Identify shared targets.
3. Verify owner/operation provenance.
4. Drain or cut over if traffic exists.
5. Remove in dependency order.
6. Verify propagation and health.
7. Keep a rollback window when possible.

A DNS record deleted at the authoritative provider can still persist in caches. Verification must account for propagation semantics.

## 24. TTLs and Leases Do Not Replace Ownership

TTLs are useful for ephemeral resources, yet insufficient on their own to decide cleanup.

- **TTL:** timestamp when a resource becomes eligible for expiry review.
- **Lease:** time-bounded usage/claim right with renewal semantics.
- **Ownership:** who is accountable and holds decision authority.
- **Retention:** how long data must be preserved.
- **Lifecycle:** permitted states and transitions.

A preview database with an expired TTL still requires checking owner adoption, active connections, data, and legal holds before deletion. An expired lease does not prove a resource is unowned.

### Ephemeral Resource Metadata

~~~yaml
lifecycle:
  class: preview
  expiresAt: "2026-12-03T10:00:00Z"
  ownerRef: group:default/team-checkout
  renewable: true
  cleanupPolicy: preview-environment-v2
  gracePeriodHours: 24
~~~

Expiry only initiates the retirement workflow; the cleanup controller must revalidate preconditions.

## 25. Finalizers and Cleanup Workflows

Finalizers let controllers clean up external resources before an object is completely deleted.

### Principles

- Finalizer owners and contracts must be clear.
- Cleanup operations must be retryable and idempotent.
- Provider timeouts lead to `UNKNOWN`; never strip finalizers prematurely.
- Never remove finalizers manually to mask a resource leak.
- Newer/older controller versions must understand existing finalizers.
- Alert on finalizer backlogs and age.
- Support audited manual overrides.

Finalizers can hold objects in `Terminating` for long stretches. That is preferable to deleting metadata and losing track of external resources, provided runbooks and owners exist to handle stuck finalizers.

## 26. Compensation When Provisioning Fails

Workflow orchestration should define compensation for each side effect before deployment.

| Completed Step | Failure in Later Step | Possible Compensating Action |
| --- | --- | --- |
| Catalog record | Repository create fails | Retain record as `FAILED` for audit or mark retryable |
| Repository | Database provision fails | Archive if repo is empty; retain if commits exist |
| Database | Identity binding fails | Retain/quarantine, or delete if empty and policy permits |
| Identity binding | Deploy fails | Revoke if not yet used by any workload |
| DNS record | Health check fails | Remove after verifying zero traffic |
| Load balancer | Catalog update fails | Rebind/import instead of creating a new LB |
| Secret reference | Workload setup fails | Revoke/retire version per rotation policy |

Never use one generic cleanup function across all resource kinds. Compensation needs resource-specific preconditions, retention semantics, and owner approval.

## 27. Idempotency and Concurrency in Orphan Cleanup

Cleanup jobs can run repeatedly, run concurrently, or retry after timeouts.

### Idempotency Requirements

- Cleanup operations carry stable IDs.
- Same resource ID and cleanup generation execute at most one logical delete.
- Repeated deletes return deleted or deleting status.
- New resources sharing a name are never confused with old resources.
- Expected revision prevents stale cleanup.
- Leases/fencing prevent stale workers from committing.
- Cleanup aborts if the resource was adopted or claimed by an owner.
- Provider timeouts trigger readback/reconciliation before retry.

### Conditional Delete

~~~text
DELETE resource
  WHERE providerResourceId = expected_id
    AND ownerOperationId = expected_operation
    AND lifecycleGeneration = expected_generation
    AND adoptionState != ADOPTED
~~~

This pseudocode illustrates preconditions, not literal SQL. Provider APIs may require adapter-side checks and control-plane compare-and-set.

## 28. Cost Attribution and Prioritization

Not every orphan resource should be prioritized strictly by highest billing cost.

### Cost Dimensions

- Monthly spend estimate.
- Resource class/size.
- Idle capacity.
- Storage growth.
- Egress/network charges.
- Reserved commitments.
- Quota consumption.
- Cost owner/team.
- Data/security criticality.

Prioritize by composite risk: security exposure, data retention, production dependencies, cost, and operational impact. An overprivileged IAM role may require action sooner than an inexpensive empty disk.

### Metrics

- Orphan suspected count/age.
- Verified orphan count.
- Quarantined/adopted/cleaned counts.
- Estimated monthly waste.
- Orphan resources by kind/account/region.
- Unowned production resources.
- Cleanup failure/unknown rate.
- Mean time to assign owner.
- Mean time to safe resolution.
- Resource recreation/duplicate rate post-cleanup.

Never make "number of resources deleted" the primary KPI; that metric incentivizes over-aggressive cleanup.

## 29. Security Model for Discovery and Cleanup Automation

Discovery needs moderately broad read access; cleanup needs narrow, tightly controlled write/delete permissions.

### Separation of Duties

- Discovery service: read-only provider inventory.
- Classifier: reads needed metadata, raises `ORPHAN_SUSPECTED`.
- Owner: claims/adopts or confirms retirement within authority.
- Cleanup executor: deletes only policy-allowlisted resource kinds.
- Security/Data Owner: approves critical/sensitive resources.
- Auditor: inspects evidence and action history.

### Controls

- Least-privilege provider roles.
- Account/region allowlists.
- Resource kind allowlists.
- Deny-by-default for production/data-bearing resources.
- Approval for destructive actions.
- Dry-run mode by default.
- Rate limits and max resources per batch.
- Immutable audit records.
- Break-glass with expiry and incident reference.

Never let a discovery worker run with credentials capable of deleting an entire cloud account.

## 30. Runbook for Handling Suspected Orphans

### Phase A — Confirm

1. Open a recovery case and assign a coordinating owner.
2. Confirm inventory sources are fresh.
3. Query the provider by immutable resource ID.
4. Cross-check operations, catalog, IaC state, and audit logs.
5. Check consumers, traffic, data, and retention.

### Phase B — Contain

1. Flag `ORPHAN_SUSPECTED`/`QUARANTINED`.
2. Halt related destructive automation.
3. Keep data and resources intact.
4. Restrict excess permissions if security exposure exists and a safe path is available.
5. Notify the owner/capability team.

### Phase C — Decide

Pick one path:
- Rebind/reconcile if mapping was lost.
- Adopt if valid and an owner assumes management.
- Retain if data/consumer/retention obligations exist.
- Retire if the owner confirms it is no longer needed.
- Delete if all preconditions and approvals pass.
- Manual review if evidence is insufficient.

### Phase D — Execute and Verify

1. Create a dedicated operation with an idempotency key.
2. Revalidate expected revision and ownership.
3. Execute action per resource-specific policy.
4. Poll/read back from provider.
5. Update catalog/IaC state/operation history.
6. Verify no dangling references or duplicate resources remain.
7. Close the recovery case with evidence.

## 31. Automation Maturity: From Report-Only to Cleanup

Never enable auto-delete immediately upon detecting orphans.

| Maturity | Behavior | Promotion Criteria |
| --- | --- | --- |
| 0. Inventory | Lists resources and evidence only | Reliable coverage/identity |
| 1. Report-only | Generates suspected orphan reports | False positives measured |
| 2. Owner notification | Sends claim/adopt/retire requests | Ownership routing accurate |
| 3. Quarantine | Restricts automated mutations | Quarantine semantics tested |
| 4. Approved cleanup | Executor runs after approval | Preconditions and audits pass |
| 5. Narrow auto-cleanup | Auto-deletes allowlisted low-risk cohorts | Rehearsals, rollback/restore, and stop controls verified |

Every level needs a kill switch, rate limits, auditing, and false-positive metrics. Expand automation only when evidence proves safety.

## 32. Testing Orphan Detection and Cleanup

### Unit Tests

- Resource lacking an owner.
- `FAILED` operation while provider resource exists.
- Provider ID mismatch.
- Expired TTL while owner renewed.
- Resource with an adoption record.
- Shared resource with multiple consumers.
- Legal hold blocking deletion.
- Expected generation changed before cleanup.

### Integration/Fault Tests

- Provider create commits, response times out.
- Control-plane DB loses record after provider create.
- Provider inventory stale or partial.
- Cleanup request times out after delete commits.
- Duplicate cleanup event.
- Worker crashes between delete and state update.
- Owner claims resource while cleanup is queued.
- Finalizer handler fails.
- Provider API rate limit.
- Resource mutated outside the IDP.

### Assertions

- Zero duplicate creates.
- Zero deletes when owner/data/consumers are unclear.
- Adoption preserves the provider resource ID.
- Cleanup deletes only the matching resource generation.
- Unknown outcomes get reconciled.
- Catalog and provider state eventually converge.
- Every destructive action leaves audit evidence.

## 33. Case Study: Database and Identity Left Behind After Deployment Failure

**Context:** A developer creates `orders-api` via the IDP. The repository is created, the database provisions successfully, and a workload identity binding is granted. Deployment is rejected by admission policy because the image lacks a valid signature. The workflow marks `FAILED` while two cloud resources remain.

### Step 1 — Detection

The orphan scanner spots a `FAILED` operation past the grace period where the database and identity binding still hold provider IDs while the catalog service is not `ACTIVE`. The scanner creates two `ORPHAN_SUSPECTED` records without deleting anything.

### Step 2 — Verify

Platform Operations queries the provider:
- Database exists with no application connections or data.
- Identity binding has not been used by any workload.
- Repository has template commits and no developer commits.
- DNS record was never published.
- No owner adoption event exists.

### Step 3 — Owner Decision

The Service Owner confirms they want to fix the image and resume provisioning. The database is retained temporarily to avoid recreating the resource. The identity binding is policy-checked and kept while valid. The catalog record moves to `RECOVERY_REQUIRED` with a clear next action.

### Step 4 — Resume

The developer publishes a signed image. A new workflow links the prior operation, reuses the database by resource ID, verifies the identity binding, and proceeds with deployment. The platform does not create a second database.

### Step 5 — Verify

- One logical database and one provider ID.
- Workload identity has the right owner/scope.
- Deployment health passes.
- Catalog dependency graph matches actual resources.
- Old and new operations show clear lineage.
- Zero unresolved orphan suspected records remain.

### Step 6 — Learn

The platform adds compensation policies for database/identity, surfaces admission reason codes in the operation view, and adds tests for post-provision failures. The orphan scanner remains in report-only mode until false-positive rates and ownership evidence meet thresholds.

## 34. Anti-Patterns When Handling Orphan Resources

| Anti-Pattern | Consequence | Proper Practice |
| --- | --- | --- |
| Deleting right after `FAILED` operation | Deletes live data or adopted resources | Quarantine, verify, and owner review |
| Matching by resource name | Mixes up accounts/regions or fresh resources | Immutable provider IDs and provenance |
| Treating timeout as failed create | Spawns duplicate resources | `UNKNOWN` and provider readback |
| Relying solely on catalog | Misses live provider resources | Multi-source inventory |
| Relying solely on provider tags | Tags get deleted or edited | Cross-check operations, state, and audits |
| Deleting no-traffic resources | Loses backup/batch/DR resources | Check lifecycles and consumers |
| Using TTL as delete authorization | Deletes renewed resources | Revalidate owner, lease, and data |
| Running cleanup with account-wide admin | Huge blast radius | Least privilege and allowlists |
| Stripping finalizers to unstick | External resources get orphaned | Finalizer-aware recovery |
| Deleting catalog record before resources | Loses ownership/provenance | Retire in dependency order |
| Measuring only deleted resource count | Encourages reckless cleanup | Measure safe resolution and false positives |
| Skipping audits | Cannot trace who deleted what | Immutable operation evidence |

## 35. Checklist to Prevent and Handle Orphan Resources

### Prevention

- [ ] Every resource has a stable provider ID and logical ID.
- [ ] Store operation ID, owner, tenant, environment, and provenance.
- [ ] Every step has an idempotency key and recovery behavior.
- [ ] Workflows preserve durable state across crashes/timeouts.
- [ ] Resource lifecycles and cleanup policies are defined.
- [ ] Shared resources have shared owners and consumer inventories.
- [ ] TTL/lease does not replace ownership and retention.

### Detection and Classification

- [ ] Inventory combines catalog, operation store, IaC, and providers.
- [ ] Freshness/watermarks are recorded per source.
- [ ] Direct readbacks exist for suspected resources.
- [ ] Orphans are distinguished from abandoned/unmanaged/dangling references.
- [ ] Consumers, traffic, data, and security exposure are checked.
- [ ] Risk classes and owner routes exist.
- [ ] Zero destructive actions when evidence is unknown.

### Adoption and Cleanup

- [ ] Adoption verifies immutable ID, owner, and data.
- [ ] Cleanup enforces preconditions and expected revisions.
- [ ] Quarantine/grace periods apply by risk.
- [ ] Data retention/legal holds are verified.
- [ ] Delete operations are idempotent and rate-limited.
- [ ] Timeouts after delete trigger reconciliation.
- [ ] Finalizers and provider states are verified.
- [ ] Catalog/IaC/provider state converge after actions.

### Operations and Continuous Improvement

- [ ] Dashboards track count, age, cost, risk, and resolution state.
- [ ] Alerts trigger for unowned production resources and security exposure.
- [ ] Recovery queues have owners/SLAs.
- [ ] Discovery and cleanup use separate permissions.
- [ ] Automation includes dry-run, kill switches, and audits.
- [ ] Tests cover commit-then-timeout, duplicates, races, and stale inventories.
- [ ] Post-incident reviews update failure matrices and policies.

### Self-Study Questions

1. Why does a `FAILED` operation not prove all resources were deleted?
2. Distinguish orphan, abandoned, unmanaged, and dangling references.
3. Which failure windows can drop resource mappings?
4. Why are provider tags not the sole source of truth?
5. When should you adopt instead of delete?
6. How does quarantine differ from cleanup?
7. Why is "no traffic" insufficient to conclude a resource is unneeded?
8. How do TTL, lease, ownership, and retention differ?
9. How do you avoid cleaning up a newly created resource sharing the same name?
10. Why shouldn't finalizers be stripped merely to unblock object deletion?
11. Which preconditions are required before destructive cleanup?
12. When must orphan automation escalate to manual review?

**Conclusion:** Orphan resources are a predictable consequence of distributed workflows where provider side effects and control-plane state do not commit in a single transaction. An IDP must record provenance from creation, maintain multi-source inventories, distinguish orphans from temporarily unobserved resources, and verify actual provider state before acting. Prioritize quarantine, adoption, or reconciliation when ownership/data are unclear; clean up only after preconditions, retention, consumers, and approvals are confirmed. Automation needs idempotency, expected revisions, least privilege, auditing, and kill switches. Success is not deleting the most resources, but restoring accurate ownership and lifecycles—cutting waste and risk without losing data or disrupting valid workloads.
