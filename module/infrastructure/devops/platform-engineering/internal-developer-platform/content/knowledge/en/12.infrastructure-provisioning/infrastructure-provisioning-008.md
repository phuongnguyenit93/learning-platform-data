# Updating, Replacing, and Retiring Resources Across Their Lifecycle

> **Chapter:** Infrastructure Provisioning  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Direction:** Designing an Internal Developer Platform (IDP) as an internal product so developers self-create services, provision resources, and deploy via the service catalog, templates, and self-service APIs. The platform team owns guardrails, operability, and developer experience quality.

## 1. Why Does Resource Lifecycle Matter More Than Create?

A development team uses the golden path to stand up **invoice-api** with compute, private networking, object storage, and a database. Initial provisioning succeeds and resources register in the catalog. Over the coming months, they need to upgrade the compute profile, switch storage classes, move the database to another instance, and eventually decommission a testing environment.

If the IDP only provides self-service **Create**, developers have to file tickets or use the cloud console for everything else. Out-of-band actions easily create divergence across IaC, backends, and the service catalog—and become especially dangerous when altering access permissions, replacing data-bearing resources, or accidentally deleting shared systems.

**Lifecycle management** is the platform's capability for a resource to be **created, used, updated, replaced, migrated, retired, retained, or deleted** under published contracts. Post-creation operations demand just as much control, visibility, authorization, and recovery planning as initial creation.

### Learning Objectives

After this lesson, learners can:

1. Distinguish update in-place, rollout, replace, migrate, scale-down, retire, retain, and delete.
2. Publish lifecycle contracts for capabilities with mutable fields, replacement conditions, and data policies.
3. Design workflows from preview/approval through apply/reconcile/verify across multiple backends.
4. Protect access permissions, data, and consumers when resources change or retire.
5. Handle asynchronous operations, state locks, duplicate requests, stale plans, partial failures, and compensation.
6. Track lifecycles across inventory, service catalog, audits, and developer experience metrics.

## 2. Seven Lifecycle Actions and Their Impact Levels

A single developer request can map to very different backend operations. A simple action label like "Update" is insufficient to predict service impact.

| Action | Meaning | Example | What to Verify |
|---|---|---|---|
| **Update in-place** | Modify attributes on the same resource where backend supports it | Increasing volume capacity if driver supports it | Disruption, preconditions, capacity |
| **Rolling update** | Gradually replace instances/replicas while service stays up | Updating Deployment image or CPU/RAM | Readiness, connection draining, load |
| **Replace** | Create a new resource to replace the old one, keeping or changing logical ref | Changing volume type requiring a new resource ID | Migration, downtime, data loss |
| **Migrate** | Move data, consumers, or endpoints through a structured workflow | Switching database instance/region | Data consistency, cutover, RPO/RTO |
| **Scale down** | Reduce capacity without full retirement | Scaling workers from 8 down to 2 | Backlog, graceful termination, SLOs |
| **Retire/retain** | Stop active serving while intentionally keeping resources/data | Keeping object storage during retention period | Access revocation, owner, deletion date |
| **Delete/destroy** | Request deletion of physical or logical resources | Deleting endpoint/volume/database | Deletion rights, retention, backups, dependencies |

**Replace does not equal successful migration.** An IaC module spinning up a new database does not prove data, transactions, and applications moved there. Likewise, an in-place update such as widening a firewall rule can carry greater security risk than deleting an ephemeral pod.

### Logical Resources Differ from Physical Resources

An IDP should assign a stable **resourceRef** representing a product capability—e.g., `storage://billing/invoice-api/staging/invoices`. Physical cloud resources may change during a migration, yet the logical reference should persist only as long as the committed capabilities and semantics continue to be satisfied. Never mask region, residency, backup, or latency changes by returning the same URI.

## 3. Designing Lifecycle Contracts for Capabilities

The service catalog should not merely advertise how to create resources. For each profile, document **supported modifications, data-impacting behaviors, and deletion conditions**.

| Case | What Developers Need to Know | What the Platform Must Enforce |
|---|---|---|
| Changing compute profile | Does it restart/rollout and can it roll back? | Verify quota, capacity, readiness, and autoscaling |
| Changing network exposure | Which callers are affected; does it open public access? | Identity, TLS, network policies, approvals |
| Changing storage tier | Must data move or endpoints change? | Provider mutability, data migration, and cutover |
| Increasing/decreasing capacity | Is shrinking allowed; does the filesystem need resizing? | Backend limits, safety plans |
| Changing region | Are there data residency constraints or transfer costs? | Policies, replication, migration, and consent |
| Retiring an environment | Which resources are deleted vs. retained? | Dependency graph, retention, access revocation |
| Deleting a production database | Up to what point can data be recovered? | Data-owner approval, backup/restore evidence, RPO/RTO |

Some fields are editable only at creation time. Others require migration; others are wholly platform-controlled. **Mutability** should therefore be a versioned property of the capability contract.

~~~yaml
# Illustrative lifecycle contract model; not a built-in standard schema
apiVersion: platform.example.org/v1
kind: CapabilityLifecycle
metadata:
  capability: object-storage
  contractVersion: "v1"
spec:
  fields:
    retentionDays:
      owner: developer
      mutability: conditional
      requiredCheck: existing-data-retention
    region:
      owner: platform
      mutability: migration-only
    publicAccess:
      owner: platform
      mutability: policy-controlled
  operations:
    update: supported
    replace: approval-required
    retire: supported
    delete: data-policy-gated
  deletion:
    defaultBehavior: retain-until-eligible
    ownerAuthorizationRequired: true
~~~

The `conditional` rule requires evaluating live data state and permissions at update time. It **does not** mean any schema-valid value can apply immediately. Fields such as `requiredCheck` and `data-policy-gated` must be defined by the real platform; clients must never submit their own contract to disable protections.

## 4. Separating Resource State from Operation State

An update can fail while the older resource version remains Ready. A retirement can finish for compute while storage still holds retained data. Therefore, maintain **two separate state machines**.

### Resource Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> Ready: Conditions met
    Provisioning --> Failed: Cannot create
    Ready --> Updating: Update received
    Updating --> Ready: Verification succeeded
    Updating --> Degraded: Partial failure
    Degraded --> Updating: Retry/reconcile
    Ready --> Replacing: Migration required
    Replacing --> Ready: Cutover succeeded
    Replacing --> Degraded: Conditions unmet
    Ready --> Retiring: Retirement requested
    Retiring --> Retained: Data retention required
    Retiring --> Deleting: Eligible for deletion
    Retained --> Deleting: Eligible post-retention
    Deleting --> Deleted: Backend confirmed
    Deleted --> [*]
~~~

### Operation Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Validating
    Validating --> Rejected: Insufficient permission/policy
    Validating --> Planning
    Planning --> AwaitingApproval: Risk needs approval
    Planning --> Applying: Permitted
    AwaitingApproval --> Applying: Plan approved
    AwaitingApproval --> Cancelled: Rejected/cancelled
    Applying --> Verifying: Backend executed
    Applying --> RecoveryRequired: Outcome unclear
    Verifying --> Succeeded: Conditions met
    Verifying --> Failed: Conditions unmet
    RecoveryRequired --> Planning: Reconciled and retry
    RecoveryRequired --> Failed: Manual intervention required
    Succeeded --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Failed --> [*]
~~~

For example, a `DeleteComputeSucceeded` operation can complete while storage remains `Retained`. Never show the entire environment as `Deleted` while physical resources remain or permissions are unrevoked.

### Conditions and Evidence

Status should track `observedGeneration`, `lastObservedAt`, and conditions such as `DataReplicated`, `TrafficCutover`, `AccessRevoked`, `DeletionEligible`, and `ProviderDeletionConfirmed`. These fields must tie to **live observations** and helpful `reason` values; never mark Ready simply because an apply command or HTTP request was accepted.

## 5. Self-Service Requests and Mandatory Validation

Developers should submit **product intent**, never cloud CLI commands or admin privileges to the IaC runner.

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: invoice-api-staging
spec:
  serviceRef: service://billing/invoice-api
  environment: staging
  compute:
    profile: medium
    minReplicas: 2
    maxReplicas: 5
  storage:
    logicalName: invoices
    capability: object-storage
    profile: standard-private
    retentionDays: 90
~~~

A retire request can be a separate object:

~~~yaml
apiVersion: platform.example.org/v1
kind: LifecycleRequest
metadata:
  requestId: req-retire-412
spec:
  targetRef: environment://billing/invoice-api/preview-42
  action: retire
  reason: Pull request testing completed
~~~

Both are **example schemas**, not official APIs. The API must verify the requester's identity, service owner, environment permissions, policies, and live state. Client-supplied fields like `ownerTeam` or `approvedBy` are never proof of authorization.

Validate:

1. Does the contract allow modifying this field after creation?
2. Do the new profile/region/size satisfy quotas, data policies, and backend capabilities?
3. Is the resource already undergoing an update, migration, or incident?
4. Are there external consumers, active writes, or legal holds?
5. Does the update indirectly trigger a replace/delete plan?
6. Who is authorized to approve the risk and which preconditions remain unmet?

**Never allow `force: true` or `skipValidation: true` in routine requests to bypass guardrails.** Emergency changes must use a separate channel with special permissions, expiration, and auditing.

## 6. Standard Execution Flow for Lifecycle Operations

~~~mermaid
flowchart TD
    A["Portal / CLI / GitOps"] --> B["AuthN/AuthZ + verified owner"]
    B --> C["Read desired, state, actual, inventory"]
    C --> D["Resolve lifecycle contract + adapter"]
    D --> E["Preview diff, dependencies, cost, risk"]
    E --> F{"Policy gate"}
    F -->|Deny| X["Rejected + remediation"]
    F -->|Approval| G["Review + approve exact plan"]
    F -->|Allow| H["Acquire operation lock"]
    G --> H
    H --> I["Revalidate request/state/policy"]
    I --> J{"Action"}
    J -->|Update| K["Update / rolling rollout"]
    J -->|Replace| L["Provision + sync + cutover"]
    J -->|Retire| M["Drain + revoke + retain/delete"]
    K --> N["Observe + verify"]
    L --> N
    M --> N
    N --> O["Update inventory/catalog/audit"]
    O --> P["Release lock + publish result"]
~~~

Not every backend supports atomic transactions. A workflow may succeed partway in the cloud and lose connectivity before updating the catalog. The **operation store** must record checkpoints, resource IDs, step statuses, idempotency keys, and recovery paths.

### Cross-Cutting Invariants

- Every field/resource has one defined desired-state source; never let two tools compete over ownership.
- Apply the **exact inspected and approved plan version**, never swapping in a different plan silently.
- Never delete data solely to "clean up" after an error.
- Never declare success before capability conditions are verified.
- Operate on `resourceRef` with a verified owner and least privilege.
- Shared resources track a consumer graph; one service's request never deletes shared data automatically.
- Retention, cost tracking, audits, and catalog links persist as needed even after compute stops.

## 7. Updating Compute: Safe Rollouts Differ from Initial Provisioning

A developer changes the container profile from `small` to `medium`. Kubernetes can update the pod template and perform a rolling update, yet it is not automatically zero-disruption.

**Compute preflight** should check quotas, CPU/RAM requests, node capacity, rollout strategy, readiness/liveness/startup probes, minimum available replicas, graceful termination, and autoscaler interactions.

**Do not infer from a successful `kubectl apply` that the application can serve traffic.** Observe the rollout, verify readiness, and use smoke tests or traffic metrics where contracted.

### Scale-Down Also Carries Risks

Reducing workers from eight to two replicas saves cost but can build queue backlogs; killing a replica mid-job can drop or duplicate work if consumers lack idempotency. A golden path needs draining, grace timeouts, and health checks.

### Compute Update Pseudocode

~~~text
updateCompute(request):
    actor = authenticate(request)
    authorize(actor, request.serviceRef, "update")
    contract = resolveRuntimeContract(request)
    validateMutabilityAndQuota(contract, request)
    plan = generateReviewedChangePlan(request)

    if plan.requiresApproval:
        awaitApprovalBoundTo(plan.digest)

    revalidateStateAndPolicy(plan)
    applyIdempotently(plan)
    observeTargetGenerationAndReadiness()
    recordOperationResultAndCatalogLinks()
~~~

This is illustrative pseudocode. Compute rollback strategies must consider application versions and data state; rolling back an image does not automatically reverse schema migrations.

## 8. Updating Networking, DNS, and Access Identities

Network lifecycles can affect callers beyond the resource-owning service.

A gateway migration may involve:

1. Provisioning the new gateway/route and applying TLS, authorization, and network policies.
2. Granting permissions to the **verified workload identity**, never self-declared metadata.
3. Verifying authorized callers succeed while unauthorized callers are denied.
4. Shifting traffic via a supported strategy.
5. Monitoring errors and latency during cutover.
6. Retiring the old gateway/route/policy once consumers migrate.
7. Updating resource references and relationships in the catalog.

**Switching network exposure from internal to public is a sensitive change even if the backend reports only Update.** Access-control fields do not always require replacing a resource, yet can widen the attack surface significantly.

DNS caches and client connection pools exist; there is no guarantee every consumer switches endpoints the instant a record updates. Similarly, revoking IAM too early breaks older workloads, while keeping old permissions too long increases risk. Permission revocation timing must be part of the lifecycle plan.

## 9. Updating Storage: Data State Changes Decisions

For storage, a schema-valid field does not prove an update is safe.

| Request | Feasibility | What to Check |
|---|---|---|
| Increase volume size | Some backends resize in-place | Filesystem, quotas, restart requirements |
| Decrease volume size | Often heavily restricted or requires data copy | Data loss risk and migration cost |
| Change storage tier | Update or replace depending on provider | Performance, retrieval, transfer fees |
| Change region | Typically a migration | Data residency, endpoints, replication, egress |
| Change encryption key | Depending on mechanism, may require re-encryption | Permissions, key rotation, existing data |
| Shorten retention | Can trigger premature data deletion | Retention obligations, legal holds, data policies |
| Delete populated bucket | Backend may reject or destroy data | Object versions, locks, snapshots, consumers |

### Four Meanings of Retention

- **Lifecycle expiration:** objects are deleted after an age threshold per rules.
- **Immutable/minimum retention:** objects cannot be deleted or modified before a deadline.
- **Backup retention:** backups are kept according to a separate schedule.
- **Business record retention:** business/compliance obligations to retain records.

These are **not equivalent**. Auto-expiring after 90 days does not prove data cannot be deleted before 90 days. Contracts must name semantics clearly and map to backends implementing the exact feature.

### Storage Class Updates May Be Replacements

Even when IaC shows a single field edit, the backend may require creating a new volume and copying data. Preview must surface this as **replace/migrate** and enforce data-preservation preconditions rather than silently deleting the source.

## 10. Database or Volume Migration: A Data Workflow Separate from Replace

Suppose `invoice-db` must move to another instance due to architecture or region changes. Simply creating a new instance does not transfer transactions, sequences, schemas, permissions, DNS, or application connections.

~~~mermaid
flowchart TD
    A["Preflight: data class, owner, RPO/RTO"] --> B["Backup + restore verification"]
    B --> C["Provision destination + network/identity"]
    C --> D["Seed / replicate data"]
    D --> E["Verify consistency, lag, performance"]
    E --> F["Approve cutover + change window"]
    F --> G["Quiesce writes / final sync"]
    G --> H["Cutover traffic/endpoint"]
    H --> I["Observe data, SLOs, permissions"]
    I --> J{"Conditions met?"}
    J -->|Yes| K["Destination primary, source retained"]
    J -->|No| R["Runbook recovery"]
    K --> L["Retention elapsed + re-check -> delete source"]
~~~

**RPO (Recovery Point Objective)** is the maximum tolerable data loss upon recovery, typically expressed in data age. **RTO (Recovery Time Objective)** is the target time to restore functionality. Both targets must be validated against replication, backup, and cutover mechanics—never inferred merely because snapshots exist.

### Pre-Cutover Checks

- Replication lag within acceptable bounds.
- Record/object counts, checksums, or transaction consistency checks.
- Runtime permissions on destination verified, requiring no temporary elevated credentials.
- Endpoints, firewalls, TLS, backups, monitoring, and alerts operational.
- Traffic cutover plan includes rollback criteria and accountable owners.

**Dual-write** may be used in some migrations, yet introduces risks where one side succeeds and the other fails. Design idempotency, reconciliation, and write ordering carefully; never assume dual-write is safe by default.

### Points of No Return

Before cutover, cancelling the destination is relatively straightforward if the source has not changed. After cutover, new writes may land exclusively on the destination. Rolling back to the old source at that stage risks data loss unless reverse synchronization exists. Therefore, **rollback must be a conditional plan**, never simply re-running create/delete in reverse order.

## 11. Dependency Graphs and Shared Resources

An environment often spans interdependent resources: workloads, DNS, gateways, identities, databases, and object storage. Some resources are also consumed by external services.

~~~mermaid
flowchart TB
    OWNER["Team: commerce"] --> SVC["checkout-api"]
    SVC --> ENV["prod environment"]
    ENV --> WORK["Compute workload"]
    ENV --> NET["Internal endpoint"]
    ENV --> DB["Managed database"]
    ENV --> STORAGE["Object storage"]
    ENV --> ID["Workload identity"]
    WORK -->|runs-as| ID
    ID -->|uses| DB
    ID -->|uses| STORAGE
    ANALYTICS["Analytics consumer"] -->|reads| STORAGE
    NET -->|routes-to| WORK
~~~

If the team deletes `checkout-api`, object storage cannot be deleted blindly just because it lives inside the environment: `analytics` is still a consumer. Distinguish **owner**, **consumer**, **access grant**, and **provisioning dependency**.

### Dependencies to Inspect

| Dependency Type | Example | Impact on Delete/Replace |
|---|---|---|
| Runtime | API needs database to serve requests | Drain/migrate app before deleting DB |
| Data | Objects required for reporting/audits | Transfer ownership or retain |
| Identity | Workload holds access to storage | Revoke binding after use stops |
| Network | DNS, load balancers, routes | Cutover and drain before retirement |
| Shared ownership | Gateway/VPC serving multiple services | Block deletion from a single service |
| Provisioner | Binding needs resource ID and principal | Ordered creation/deletion constraints |
| Billing | Cost centers, subscriptions, reserved capacity | Track ongoing charges after retire |

Dependency graphs derived from the catalog, inventory, access bindings, and runtime telemetry are **never 100% complete**. Where coverage is partial, preview must note unknown gaps. Never conclude "zero consumers" merely because the catalog lacks recorded edges.

## 12. Preview, Cost Impact, and Pre-Apply Approvals

Before update/replace/retire, the IDP must produce a readable, decision-ready preview.

| Info Group | What to Publish |
|---|---|
| Resource identity | `ResourceRef`, service/environment, owner, known consumers |
| Change classification | Update, rollout, replace, migrate, delete, retain |
| Data impact | Existing data, backups, retention, restorability, legal holds |
| Service impact | Downtime/rollout, traffic, network, SLOs, capacity |
| Cost | Post-change recurring, one-time migration, dual-run, retained storage |
| Risk | Security, shared dependencies, irreversibility, unknowns |
| Policy | Requester rights, guardrails, approvers, change windows |
| Integrity | Request revision, plan digest, state context, TTL |
| Recovery | Checkpoints, retries, compensation, rollback conditions |

**Risk is not determined solely by action name.** An update opening public access can be high risk; replacing a stateless dev resource can be low risk when reproducibility is proven.

### Binding Approvals to Specific Plans

Approvers must review the **exact change** being executed. If a new commit shifts the data region after preview approval, never generate a new plan under the old approval. Re-evaluate diff, policy, and permissions against live request/state.

### Cost Breakdown

Previews should separate:

- **Current recurring:** cost if keeping existing config.
- **Projected recurring:** cost after update.
- **One-time migration:** copying, egress, snapshots, parallel runs.
- **Retained costs:** data, backups, IPs/endpoints, and ineligible-to-delete resources.
- **Unknown:** line items missing pricing or usage forecasts.

Never set unknown costs to 0. **Deleting compute does not immediately zero out an environment's bill** while storage and backups remain.

## 13. Executing via Terraform/OpenTofu: Plans, State, and Destroy Protection

In IaC backends, configuration changes can trigger `create`, `update`, `delete`, or `replace`. The IDP should normalize plan outputs into the product contract without hiding destructive operations.

### Illustrative Runner Flow

~~~bash
# Platform runner preconfigured with provider, state backend, and identity.
terraform init -input=false

# Store saved plan in a protected artifact store.
terraform plan -input=false -lock-timeout=5m -out=reviewed.tfplan

# JSON output may contain sensitive data.
terraform show -json reviewed.tfplan > restricted-plan.json

# Execute only while plan, policy, authorization, and approval remain valid:
terraform apply -input=false -lock-timeout=5m reviewed.tfplan
~~~

This sequence is **illustrative**, not a standalone production script. Version pinning, secure state backends, scoped provider rights, policy checks, stale-plan guards, and post-apply verification are all required. Saved plans, state, and JSON outputs **can hold secrets or sensitive attributes** even when outputs are marked sensitive.

### Replace Represented as Two Actions

In Terraform JSON plans, replacements may appear as `["delete","create"]` or `["create","delete"]`. Adapters must not simplify this into "one config edit" and obscure that the old resource gets destroyed. Inspect data, dependencies, unique naming constraints, capacity, and retention policies.

### IaC-Layer Guardrails

~~~hcl
# Structural example only, not a real provider resource.
resource "example_resource" "protected_storage" {
  name = var.resource_name

  lifecycle {
    prevent_destroy = true
  }
}
~~~

In Terraform, `prevent_destroy` blocks destructive plans while that resource declaration remains in configuration. **It is not complete protection for every case**—for instance, if the entire resource block is removed or the resource is deleted via another tool. Combine it with policy gates, cloud deletion protection where available, RBAC, backups, and retention.

`create_before_destroy` can reduce disruption on some replacements, yet unique names, quotas, capacity, or dependencies can prevent it from working; it **does not automatically migrate data**. Limit `ignore_changes` by field ownership, as broad usage hides drift and unapproved edits.

**Removing a resource from Terraform state does not delete the physical resource.** Conversely, `terraform destroy` affects everything inside the matching config/state scope and must pass policy gates; never treat it as a blanket cleanup button for multi-owner environments.

## 14. Managed Service APIs and Controllers: Asynchronous State

Not every backend offers saved plans like Terraform. Managed services often expose asynchronous create/delete APIs; Kubernetes and operators rely on reconciliation loops, finalizers, and status conditions.

### Managed API Returning 202 Accepted

~~~http
DELETE /internal/v2/database-tenants/db-staging-42
Idempotency-Key: retire-db-staging-42-v1

HTTP/1.1 202 Accepted
Location: /internal/v2/operations/db-delete-091

{
  "operationId": "db-delete-091",
  "state": "Deleting"
}
~~~

This is a **hypothetical endpoint**. HTTP 202 only confirms request receipt; **it does not prove the database was deleted or retention elapsed**. The IDP must track the operation ID, observe live resources, handle eventual consistency, and update the catalog once completion criteria hold.

For services with soft deletes, snapshots, or independent retention, distinguish `DeletionRequested`, `LogicallyDeleted`, `RetainedBackups`, and `ProviderDeletionConfirmed` per contract. Never promise billing stops immediately if the provider still bills for backups/snapshots.

### Kubernetes and Finalizers

Object deletion can be held by finalizers until controllers finish cleanup. For PVCs/PVs, reclaim policies and drivers affect whether underlying volumes are deleted or kept. A CRD may control external cloud resources as well.

**A stuck finalizer is not a license to delete the finalizer blindly.** Stripping cleanup hooks can orphan databases, gateways, cloud permissions, or DNS outside platform visibility. Follow a runbook checking the controller, external resources, permissions, active operations, and data conditions.

### Normalizing Without Hiding Backend Limits

| Backend | Preview / Apply Method | Verification Method |
|---|---|---|
| Terraform/OpenTofu | Plan + state + apply | Provider resource, state version, outputs, and policy |
| Kubernetes | Desired manifest, admission/diff, controller | Observed generation, readiness, finalizers, external resources if any |
| Managed service API | Validation/plan API if supported; async workflow | Operation state, resource existence, data/backups, and access bindings |
| Composite platform workflow | Multi-adapter dependency graph | Per-step migration, consumer cutover, and end state |

When a backend cannot predict critical impact, preview must state **Unknown / ReviewRequired** rather than defaulting to low risk.

## 15. Deletion Policy: Delete, Retain, Snapshot, and Transfer

Deleting an application environment does not automatically permit deleting every attached resource. Policies must weigh **environment, data classification, resource owner, consumers, retention periods, and other obligations**.

| Outcome | When Appropriate | Required Evidence |
|---|---|---|
| **Delete** | Resource unused and eligible for retirement | Owner, consumer graph, approvals, live deletion |
| **Retain** | Data still within retention window or legal hold | Data policy, owner, retention deadline, access restrictions |
| **Snapshot then delete** | Recoverable from policy-compliant copy | Backup/restore verification, metadata, expiry |
| **Archive / cold storage** | Active use ended while lookup remains needed | Retrieval rules, encryption, cost, retention |
| **Transfer ownership** | Resource still needed by another team/service | New owner consent, permissions, chargeback, audit |
| **Block deletion** | Missing authority, active consumers, unmet retention/hold | Error code, remaining conditions |

**A snapshot is not automatically equivalent to a recoverable application backup.** For example, snapshotting a volume mid-write may lack transaction consistency. Verify capture and restore mechanics against committed RPO/RTO.

### Illustrative Policy

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceDeletionPolicy
metadata:
  name: production-financial-data
spec:
  matches:
    environment: production
    dataClass: financial
  defaultAction: retain
  requiredEvidence:
    - verified-owner
    - checked-consumers
    - legal-hold-check
    - tested-recovery
    - data-owner-approval
  eligibleAction: snapshot-then-delete
  auditRequired: true
~~~

This is an **example schema**, not a standard policy engine. Developers cannot submit a policy with an empty `requiredEvidence` list to waive deletion gates. Authority to define and edit policies rests solely with platform/security-authorized config sources.

### Delete Compute, Retain Storage

An outcome can look like:

~~~yaml
environmentRef: environment://billing/invoice-api/preview-42
status:
  lifecyclePhase: RetiredWithRetainedResources
  resources:
    compute: Deleted
    network: Deleted
    workloadIdentity: Revoked
    storage: Retained
  retained:
    - resourceRef: storage://billing/invoice-api/preview-42/invoices
      ownerTeamRef: team://billing
      deletionEligibility: pending-retention-and-review
~~~

This state is **valid when permitted by contract**. The service catalog record must not vanish completely while retained data resources still need an owner, security oversight, and cost tracking. Where retention is only a minimum duration, its expiration **does not automatically authorize deletion**: legal holds, consumers, or updated policies may still apply.

## 16. Retirement Preflight: Don't Overlook Data, Permissions, and Costs

A solid retire/delete operation should answer at least ten questions:

1. **Which resource?** Stable `resourceRef`, physical locator, and verified source of truth?
2. **Who requested it?** Does the principal have permission to manage/delete that resource?
3. **Who owns it?** Are service owner, data owner, and platform owner verified?
4. **Who still uses it?** Runtime consumers, shared bindings, network dependencies?
5. **Is data retained?** Retention, legal holds, backups, and restorability?
6. **Operational impact?** Traffic, in-flight work, queue backlog, SLOs, downtime?
7. **Execution plan?** Direct delete vs. remove bindings, migrate, then retire?
8. **Approval conditions?** Who approves and which plan is approved?
9. **Residual costs?** Snapshots, archives, IP addresses, backups, and data egress?
10. **When is it complete?** Which provider, catalog, permission, and billing conditions are verified?

### Revoking Workload Identity

Once a workload stops using a resource, revoke **access bindings**, credential leases, runtime permissions, and unused routes. Never equate "pod deleted" with "IAM role and data permissions revoked."

While a resource sits in retention, only currently authorized principals may read the data. Never leave a deleted application's identity holding active access simply because the storage still exists.

### Post-Retirement Costs

Deleting compute reduces ongoing compute spend, yet volumes, object versions, snapshots, backups, static IPs, network egress, and migration fees may remain. The portal should separate **estimated savings**, **retained costs**, and observed **actual charges**. Never display "0 USD" where a component lacks price data.

## 17. Idempotency, Concurrency, and Stale Plans

Protect against conflicting requests on the same environment: one user scaling compute up while another requests retirement.

### Three Concurrency Boundaries

- **Operation queue/lock:** serializes per `resourceRef`/environment.
- **IaC state lock:** protects state operations per backend capabilities.
- **Resource ownership guard:** stops two states/controllers from editing the same shared resource outside the primary lock.

State locks do not stop manual cloud console edits, nor prove caller apply permissions. Enforce authorization and plan revalidation right before execution.

### Illustrative Timeline

~~~text
09:00  Operation A requests compute scale-up; plan approved.
09:01  Operation B requests retiring the same environment.
09:02  A begins applying; B enters WaitingForLock.
09:05  A completes; observed generation advances to 12.
09:06  B reconciles resource/dependency graph at generation 12.
09:07  B builds a fresh retire preview bound to generation 12.
09:08  If the plan differs from prior approval, B requests re-approval.
09:10  B applies only while policies, state, and permissions remain valid.
~~~

Never hold a backend state lock for hours waiting on human approval. Use operation queues and re-check versions before apply; exact mechanics depend on backend tooling.

### Request Retries

If an HTTP delete call times out, no response does not mean the command failed to run. APIs should accept idempotency keys, store `operationId`, and inspect the in-flight operation; **never spawn a second independent delete/replace operation just because a client retried**.

### Stale Plans

Approvals must bind to **resourceRef, request revision, state context, implementation version, policy version, plan digest, approver, and expiration**. If source, owner, consumers, or live state changed meaningfully, regenerate the preview and re-approve per rules. Never silently execute a plan different from what was reviewed.

## 18. Partial Failure, Compensation, and Conditional Rollback

A migration workflow can provision a destination, copy part of the data, bind permissions, and then fail at endpoint cutover. No single ACID transaction spans cloud APIs, DNS, IaC, and databases to trivially invert every step.

| Failure Point | Possible Remediation | Guard Condition |
|---|---|---|
| Destination creation failed | Keep source running; clean verified temporary resources | No retained data/consumers at destination |
| Data sync failed | Retry from checkpoint or take a fresh snapshot | Ensure integrity and monitor replication lag |
| Traffic cutover failed | Point endpoint back to source if safe | Source still holds all needed data or reverse-synced |
| Runtime access binding failed | Retry scoped policy; keep non-Ready | Never grant temporary admin credentials |
| Source deletion failed | Keep `DeletionPending`/`Retained` status | Never report Deleted; track permissions/costs |
| Catalog sync failed | Replay events/resync from inventory | Never create a second resource to "fix" missing catalog entry |

**Compensation is not a mechanical inverse of every API call.** Especially after cutover with new writes, rolling back can cause data loss. Publish points of no return, decision authority, and safe recovery procedures.

### `RecoveryRequired` When Backend Outcome Is Unknown

A runner can lose connectivity after a provider creates a resource yet before saving outputs/state. Blindly retrying "Create" risks duplicate buckets or databases. Recovery requires stable IDs, idempotency keys, provider lookups, state snapshots, inventory, and ownership verification. Never delete populated resources merely to tidy state.

## 19. Syncing Lifecycle into Inventory, Catalog, and APIs

A well-designed IDP exposes three separate views to developers:

- **Requested/desired state:** configuration and state the user asked for.
- **Observed resource state:** what backends currently report, with evidence and timestamps.
- **Lifecycle operation state:** workflow step, pending conditions, and required actors.

### Sample Status During Migration

~~~yaml
# Illustrative status; resourceRefs/URIs are not real endpoints
apiVersion: platform.example.org/v1
kind: ProvisionedResource
metadata:
  resourceRef: database://commerce/checkout-api/prod/orders
  serviceRef: service://commerce/checkout-api
spec:
  capability: managed-database
  ownerTeamRef: team://commerce
status:
  lifecyclePhase: Migrating
  desiredGeneration: 18
  observedGeneration: 17
  operationRef: operation://db-migration-301
  conditions:
    - type: DestinationProvisioned
      status: "True"
    - type: DataReplicated
      status: "True"
    - type: TrafficCutover
      status: "False"
      reason: WaitingForApproval
    - type: SourceDeletionEligible
      status: "False"
      reason: RetentionWindow
  lastObservedAt: "2026-12-01T09:00:00Z"
~~~

A logical resource may still appear in the catalog while the old physical resource stays `Retained` and the new physical resource serves traffic. Record mapping/cutover history and **never mark Done until critical conditions are met**.

### Events to Audit

- Requester, team/service owner, environment, `resourceRef`.
- Contract inputs, revisions, implementation, and policy versions.
- Previews, impact tier, cost estimates, approvals, and backup evidence.
- State locks/operation IDs, apply steps, retries, compensation, and actual outcomes.
- Verification results: `Ready`/`Retained`/`Deleted`, retention expiry, revoked permissions.
- Inventory/catalog sync status and support links.

Raw Terraform state, secrets, and credentials must stay out of the catalog and shared logs. Show only permissioned resource references and fields to users.

## 20. Self-Service UX: Reporting What Remains After Retirement

Developers mostly need to know **if a change/deletion is permitted, what the risks are, and what comes next**. A short form silent about retained data causes serious misunderstandings.

Example notice on an environment page:

> **Retire `preview-42` — confirmation required**  
> Expected retirement: 1 workload, 1 internal endpoint, 1 access binding.  
> Expected retention: 1 object store due to retention policy.  
> External consumers: none detected within verified inventory scope.  
> Residual cost: retained storage/backups; see separate estimate.  
> Conditions: owner approval and no active legal hold.  
> Status: `AwaitingApproval`. No destructive actions executed yet.

If the dependency graph is incomplete, the UI must disclose **coverage limits** rather than asserting "no consumers."

Interfaces/APIs should support viewing previews, requesting approvals, cancelling unexecuted operations, viewing filtered logs, checking migration status, authorized retries, viewing retained resources, and opening runbooks. Never offer a "Force Delete" button to all developers.

## 21. Lifecycle Testing: Proving Dangerous Actions Won't Slip Through

Tests must verify more than provider success responses. Test missing permissions, retained data, slow providers, and interrupted operations.

| Scenario | Outcome to Prove |
|---|---|
| Scaling compute within quota | Correct plan applied; rollout and health verified |
| Scaling down workers with active jobs | Graceful drain/queue semantics honored per contract |
| Modifying an immutable field | Replace/migration detected; no silent in-place attempt |
| Changing database region | Residency policy, replication/cutover, and approvals enforced |
| Replacing a data-bearing volume | Source never deleted before verification/retention |
| Shortening retention against policy | Rejected or routed to appropriate authorization |
| Deleting preview env with retained storage | Compute/network Deleted; storage Retained with owner |
| Deleting shared resource with active consumers | Blocked or routed to handover/approval |
| Unauthorized developer sends delete | API blocks before runner uses elevated rights |
| Client sends `skipPolicy`/`force` | Guardrails remain enforced |
| Plan approved while state changed | Apply blocks stale plan, requires refresh |
| Concurrent update and delete | Queue/lock prevents race on the same resource |
| Delete API call times out | Idempotent retry creates no duplicate operations |
| Provider returns 202 | Not marked Deleted prematurely |
| Kubernetes finalizer stuck | Handled via runbook and investigation, not blind removal |
| Cutover fails after writing new data | No data-losing rollback occurs |
| Catalog sync fails | Inventory stays accurate; replay/resync succeeds |
| Backup job succeeded while restore test failed | Policy blocks destroying source |
| Retained snapshots incur charges | Billing and owner remain tracked |
| Delete finishes while IAM binding remains | Lifecycle not marked complete per contract |

Test layers include **unit tests** for state machines/mutability, **policy tests** for permissions and retention, **contract tests** per adapter, **integration tests** in sandboxes, **migration tests** with sample data, **failure-injection tests** for timeouts and partial failures, and **security tests** for cross-team deletion or secret leaks.

Never run destructive experiments on production solely to verify whether the system can roll back.

## 22. Measuring Lifecycle Quality and Developer Experience

| Metric | Meaning | Improvement Question |
|---|---|---|
| **Update success rate** | Share of valid updates reaching Ready conditions | Are preflight and adapters stable? |
| **Migration success rate** | Share of cutovers meeting data, permission, and SLO goals | Do runbooks, replication, and verification need work? |
| **Time to Ready p50/p95** | From update request to usable resource | Are backends, approvals, or capacity slowing down? |
| **Time to retire** | From retire request to contract completion | Which dependencies/cleanups add drag? |
| **Deletion verification rate** | Deletions confirmed in both backend and inventory | Are resources leaking or showing fake statuses? |
| **Retained resource count/age** | Count and age of held data/resources | Are owners, expiries, and reviews tracked? |
| **Orphan resource cost** | Cost of resources lacking verified owners | Are inventory/cleanup processes missing items? |
| **Partial failure/recovery rate** | Operations needing recovery and recovery success rate | Are idempotency and checkpoints solid? |
| **Unexpected downtime/data incident** | Unforecasted disruptions and data violations | Are guardrails/rollouts missing checks? |
| **Approval cycle time** | Time awaiting plan decisions | Which low-risk changes can be automated? |
| **Developer satisfaction** | Clarity of impacts, statuses, and support | Where do UX or capability contracts fall short? |

Never optimize `time to retire` simply by flipping catalog status to Deleted without verifying permissions, providers, and retention. KPIs must measure **accuracy, safety, and residual costs**, not raw speed alone.

## 23. Exercise: Deleting an Environment While Retaining Reports

Suppose `payments-report` has a staging environment containing:

- Two queue-processing worker replicas.
- One internal endpoint and workload identity.
- Object storage holding financial reports from the past 180 days.
- An `analytics` service on another team reading selected reports via an approved binding.
- A policy mandating at least 365-day retention for reports.
- An owner wanting to delete the environment this week to cut costs.

### Analysis Tasks

1. Which resources can be stopped and which must be Retained?
2. What must be checked before stopping workers with in-flight jobs?
3. Which bindings must be revoked; should `analytics`'s permissions remain?
4. Why is object storage ineligible for Delete yet?
5. Which costs continue after compute is deleted?
6. Which lifecycle status should the catalog show for a retired environment still holding storage?
7. If private endpoint cleanup fails, what status should the operation report?
8. Once 365 days pass, can storage be deleted immediately without re-checking consumers/holds?

### Solution Guidance

**Drain/stop workers** per contract to finish or requeue in-flight jobs, then retire the endpoint and revoke the worker's runtime permissions. **Storage must be Retained** because it has not met the 365-day retention obligation; even when that deadline arrives, legal holds, consumers, and owner approvals must still be checked.

`analytics`'s binding is distinct from the stopped worker's permissions; keep it only if still valid under data policies and verified ownership. Never revoke everything blindly and break another consumer, nor leave overly broad permissions active when no longer needed.

The portal should display `RetiredWithRetainedResources` or an equivalent status listing retained `resourceRef`, owner, re-evaluation eligibility date, and storage/backup costs. If endpoint deletion fails, the operation reports `PartiallySucceeded` or `RecoveryRequired` per contract, detailing what remains. Never call an environment "fully deleted" merely because compute disappeared.

## 24. Acceptance Checklist

- [ ] Service catalog publishes update, replace, migrate, retire, delete, and retain behaviors per capability/environment.
- [ ] Mutability of every field is versioned, owned, and conditioned.
- [ ] Developers act through product contracts, never raw provider admin APIs.
- [ ] Resources and operations have separate state machines/conditions driven by observed evidence.
- [ ] Previews distinguish update in-place, rolling update, replace, migrate, delete, and retain.
- [ ] Data, permission, traffic, SLO, consumer, cost, and rollback impacts are stated explicitly.
- [ ] Approvals bind to the exact resource, revision, plan digest, state, and approver authority.
- [ ] Apply verifies plans, policies, quotas, and concurrency immediately prior to execution.
- [ ] Compute updates account for capacity, rollouts, readiness, and graceful shutdown.
- [ ] Network updates verify caller identities, endpoints, and post-cutover revocations.
- [ ] Storage/database migrations include backup/restore checks, consistency, RPO/RTO, cutover, and source retention.
- [ ] Dependency graphs track owners, consumers, and shared resources.
- [ ] Deletion preflight verifies retention, legal holds, backups, and approvals.
- [ ] Retained resources maintain owners, statuses, permissions, and cost tracking in the catalog.
- [ ] Access bindings, IAM, credential leases, and network paths are revoked on schedule.
- [ ] IaC plans/state, operation queues, and backend locks are used safely.
- [ ] Managed API 202 responses and Kubernetes finalizers have observe/verify loops.
- [ ] Retries use idempotency keys and stable IDs; recovery never auto-deletes data.
- [ ] Partial failures have checkpoints, compensation, and conditional runbooks.
- [ ] Catalog/inventory record old/new resources, migrations, and deletion statuses.
- [ ] Audits link requests, owners, plans, approvals, resources, versions, and actual outcomes.
- [ ] Policy, integration, migration, security, and failure-injection tests exist.
- [ ] Metrics track time-to-ready, time-to-retire, retained costs, safety incidents, and developer satisfaction.

### Conclusion

**Updating, replacing, and retiring resources across their lifecycle** is essential for operating an Internal Developer Platform as a genuine product. Developers need more than a resource-creation button—they need ways to resize capabilities, migrate data, decommission workloads, and retire resources without holding cloud admin privileges or wrestling directly with IaC state.

A versioned lifecycle contract—backed by **previews and approvals, dependency graphs, data protections, idempotency, state machines, backend observation, and catalog synchronization**—enables the platform to automate safe changes while preserving governance over migrations, shared resources, and retention obligations.
