# Designing Cancellation and Resource Cleanup for Incomplete Project Creations

## 1. The Problem: "Create Project" Is Not an Atomic Transaction

In an **Internal Developer Platform (IDP)**, developers select a project template and create a service in a single self-service action. Behind the **Create project** button, the system typically executes multiple steps: validating the owner, reserving the project name, creating a repository, pushing generated code, setting branch protection, registering the service catalog entry, configuring CI, requesting a namespace, and wiring observability.

These steps span **different external systems**. No single distributed transaction can atomically commit or roll back Git hosting, the service catalog, the CI provider, a secret manager, and Kubernetes simultaneously. Even when every API supports retries, an operation can still land in a state where **some resources were provisioned, yet the service could not be handed off**.

For example, the Checkout team requests `orders-api`. The system creates `example-org/orders-api` and provisions namespace `checkout-dev`, then fails during catalog registration. Seeing "project creation failed," the developer clicks **Cancel** and retries with the same name. If the IDP merely deletes the task record without checking provisioned resources, it leaves behind orphaned repos/namespaces, name collisions, wasted quota, or lingering permissions.

**Lesson objective:** design *cancel*, *compensation*, and *cleanup* flows that are explainable, safely repeatable, and never accidentally delete resources already adopted by users.

A reliable design answers four questions:

1. **What stops?** An incomplete workflow, in-flight API calls, or an already-handed-off service?
2. **What stays?** Audit trails, repositories containing user data, resources adopted by app teams, or state needed for retries?
3. **What can be deleted?** Which resources are proven to belong to this operation, unused, and eligible for removal?
4. **How do we know cancellation finished?** Read back provider state rather than trusting a delete HTTP status alone.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish **cancel request**, **stop execution**, **compensate**, **cleanup**, and **decommission**.
- Build a state machine for asynchronous project creation, including the point of no automatic cancellation.
- Apply **sagas and a resource/compensation ledger** instead of assuming distributed transactions.
- Design **resource ownership proof**, idempotency, and concurrency controls to prevent unsafe deletions.
- Handle timeouts, retries, eventual consistency, and cancellations arriving mid-creation.
- Design transparent APIs/UX, orphan reconciliation, auditing, guardrails, and partial-failure test suites.

## 2. Five Frequently Confused Concepts

| Concept | Exact Meaning | What Must Never Be Assumed |
| --- | --- | --- |
| **Cancel request** | User/operator asks not to continue an in-progress operation | Accepting the request **does not mean** all side effects stopped |
| **Stop/quiesce** | Prevent new steps from starting; wait/halt in-flight steps as feasible | Cannot always "kill" an API call already sent to a provider |
| **Compensation** | Run compensating actions for partially committed steps | Does not necessarily restore byte-for-byte initial state |
| **Cleanup** | Remove temporary or out-of-scope resources after verifying permissions & ownership | Never delete every resource whose name matches the operation |
| **Decommission** | Retire an already-handed-off service via its own lifecycle workflow | Not the job of a scaffolder Cancel button |

For instance, if the repository has not been created yet, cancellation can stop the workflow after validation and release the **reservation**. If the repo exists prior to handoff, the IDP can propose deleting it after verifying zero user commits exist. Once the service reaches `READY`, permissions are handed off, and developers start coding, "cancel creation" is no longer appropriate—use a formal **decommission** workflow with approvals.

### "Rollback" Is Not "Compensation"

A database transaction rolls back uncommitted mutations inside one managed boundary. A service-creation saga uses explicit compensating steps: unregistering a catalog entity, revoking temporary tokens, deleting an empty namespace, and releasing a reservation. These actions:

- May **not be fully reversible**: emails sent, workflows triggered, events recorded.
- Can **fail or time out**, requiring safe retries.
- May be **intentionally blocked** when resources hold user data.
- May require **approvals and auditing** even if initial creation was automated.

Therefore, "rollback all" must never be an unconditional bulk delete command.

## 3. Defining the Cancellation Contract Up Front in the Template

A template needs not only an **output contract**, but also a **failure and cancellation contract**: every provisioning step must specify how it stops or compensates, who has authority, and which safety guards apply.

| Property | Question Answered |
| --- | --- |
| `stepId` | What is this step, and can it be retried independently? |
| `sideEffect` | Does it create/modify state outside the operation store? |
| `resourceIdentity` | Where is the real provider ID persisted after creation? |
| `idempotency` | Will retries create duplicate resources? |
| `compensation` | Does a compensating action exist, or must the resource be retained? |
| `deleteEligibility` | Under what conditions is automatic deletion permitted? |
| `ownership` | Who owns the resource, and has handoff occurred? |
| `dependencies` | What must stop/delete first to avoid orphans or broken links? |
| `authorization` | Which identity is permitted to create vs. clean up? |
| `verification` | How is provider state read back to confirm completion? |

For example, an HTTP service template can declare: **before handoff**, a newly created empty repo can be cleaned up if untouched; **after handoff**, repos always require decommissioning rather than Cancel. A namespace is auto-deleted only if proven created by that operation, free of foreign resources, and unadopted.

### Illustrative Contract, Not a Product-Ready Schema

~~~yaml
# Example custom IDP DSL; must be implemented by real engine/policies
templateId: node-http-service
templateVersion: 2.3.0
cancellation:
  allowedUntil: before-handoff
  defaultMode: stop-and-assess
  requireExplicitConfirmationForDestructiveActions: true
steps:
  - id: reserve-service-name
    sideEffect: internal-reservation
    compensate: release-if-no-owned-resources

  - id: create-repository
    sideEffect: git-repository
    compensate: delete-if-created-by-operation-and-not-adopted

  - id: register-catalog
    sideEffect: catalog-entity
    compensate: unregister-if-owned-and-unreferenced

  - id: request-dev-namespace
    sideEffect: kubernetes-namespace
    compensate: remove-if-owned-empty-and-authorized

  - id: handoff
    sideEffect: ownership-transfer
    compensate: manual-decommission-only
~~~

These action names convey design semantics and **are not built-in action IDs** for Backstage, Kubernetes, or provisioning tools. In production, each condition must be implemented and tested in the backend/provider, not just written in YAML.

## 4. State Machine: Separating "Cancel Requested" from "Cancelled"

Asynchronous project creation requires durable state persistence so workers can restart and resume or stop cleanly.

### Reference State Set

| State | Meaning | Can Accept Cancel? |
| --- | --- | --- |
| `RECEIVED` | Operation created, not yet validated | Yes |
| `VALIDATING` | Checking schema, owner, quota, policies | Yes |
| `RESERVED` | Target identifiers/resources reserved | Yes, reservation must be handled |
| `PROVISIONING` | Side effects may be running | Yes, though immediate halt isn't guaranteed |
| `CANCEL_REQUESTED` | Cancellation intent durably persisted | Repeated cancels are idempotent |
| `QUIESCING` | Blocking new steps and reconciling in-flight steps | Cancellation in progress |
| `COMPENSATING` | Running guarded compensations | Cancellation in progress |
| `CANCELLED` | Contract cancellation criteria and verifications met | Terminal state |
| `CLEANUP_BLOCKED` | Resources remain that cannot be safely auto-cleaned | Requires human action or approval workflow |
| `PARTIAL_FAILURE` | Creation failed with side effects needing assessment | Retryable or cancellable per policy |
| `READY` | Mandatory resources handed off | Reject cancel; direct to decommission |
| `FAILED` | Creation failed; resources handled per policy | Terminal if no cleanup remains |

Exact names and counts are **suggestions**. What matters is clearly publishing **state semantics** and **cancellation scope**. `CANCELLED` does not necessarily mean "every trace erased": audits, operation records, and policy-retained artifacts persist. If resources were kept because deleting them was unsafe, display them clearly rather than claiming "fully cleaned."

### State Transition Diagram

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> RESERVED
    RESERVED --> PROVISIONING
    PROVISIONING --> READY
    VALIDATING --> FAILED
    PROVISIONING --> PARTIAL_FAILURE
    RECEIVED --> CANCEL_REQUESTED
    VALIDATING --> CANCEL_REQUESTED
    RESERVED --> CANCEL_REQUESTED
    PROVISIONING --> CANCEL_REQUESTED
    PARTIAL_FAILURE --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> QUIESCING
    QUIESCING --> COMPENSATING
    COMPENSATING --> CANCELLED
    COMPENSATING --> CLEANUP_BLOCKED
    CLEANUP_BLOCKED --> COMPENSATING: Retry after resolving blocker
    READY --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
~~~

One critical edge case: a worker commits `READY` right as the API receives Cancel. Use atomic state updates in the operation store so **only one transition wins**. If `READY` committed first per contract, Cancel must reject with an appropriate code pointing to decommission. Never transition states via non-atomic read-then-write, which invites race conditions.

### Cut-Offs and Points of No Return

Define a **handoff barrier**: once the repo, catalog, CI, and permissions are handed off to the Service Owner, operations cannot delete resources via Cancel. The barrier must be a **durable, verified state**, not a client-side timestamp.

If provisioning creates stateful workloads, establish **smaller resource-level barriers**: as soon as a datastore holds data or another user depends on it, automatic compensation must halt even if the overall operation is not yet `READY`.

## 5. Designing the Saga and Compensation Order

A **saga** orchestrates a sequence of side-effect steps paired with compensating actions. Each step commits independently in a target system; the coordinator logs results and runs compensations on failure or cancellation.

### Example Service-Creation Saga

| Creation Step | Side Effect | Planned Compensation | Risks to Evaluate |
| --- | --- | --- | --- |
| `reserveName` | Lock `orders-api` in scope | Release if no bound resources remain | Name collision during retries |
| `createRepo` | Create Git repository | Delete **if eligible**, else retain and hand off | User commits, branches, forks |
| `configureCI` | Branch rules, runner/workflow perms | Revoke temp perms / disable workflow if allowed | Running jobs, issued tokens |
| `registerCatalog` | Create entity, location | Unregister exact operation-managed entity | References from other systems |
| `provisionNamespace` | Namespace, quota, service account | Clean owned resources then empty namespace | Foreign resources, PVCs, data |
| `configureTelemetry` | Dashboard/alert integration | Remove operation-created objects if unused | Shared or hand-edited dashboards |
| `handoff` | Transfer ownership/permissions | **Never auto-delete via cancel** | Service belongs to product team |

Steps above are examples; real ordering depends on template dependencies. Compensation usually runs in **reverse dependency order**: stop producers/deployments before deleting underlying resources, remove catalog links appropriately, and release name reservations only when no resource still needs the lock.

However, **do not mechanically reverse the creation list**. If temporary credentials are exposed or CI jobs are running, prioritize revocation/quiescing to block new side effects. If data exists, protect data before tearing down infrastructure. Compensation is a **conditional plan** driven by observed state, not a rigid `undoStepN` loop.

### Illustrative Dependency Graph

~~~mermaid
flowchart TD
    A[Git repository] --> B[CI / workflow settings]
    A --> C[Catalog registration]
    D[Namespace] --> E[Workload deployment]
    E --> F[Telemetry / dashboard]
    G[Name reservation] --> A
    G --> D
    B --> H[Handoff]
    C --> H
    F --> H
~~~

When cancelled before handoff, the coordinator uses the graph to identify dependent resources and steps to block. Some edges express **logical dependencies** rather than meaning deleting an upstream node always deletes downstream nodes. Reading live state and ownership at cleanup time remains mandatory.

## 6. Resource Ledger: Knowing What Is Safe to Delete

A dangerous mistake is deciding "this resource belongs to the operation" solely by matching the name `orders-api` or a label `createdBy=idp`. Names collide, labels can be copied, and resources can change owners or get reused.

The IDP needs a **resource ledger** bound to the operation, storing verifiable provider facts.

### Essential Fields

| Field | Example | Purpose |
| --- | --- | --- |
| `operationId` | `op-8127` | Links resource to the creation request |
| `stepId` | `create-repository` | Identifies which step created it |
| `provider` / `scope` | Git org, cloud account, cluster ID | Prevents searching/deleting outside scope |
| `resourceType` | Repository, Namespace, Catalog Entity | Selects the right handler and policy |
| `providerResourceId` | Provider's immutable ID when available | Stronger than matching display names |
| `requestedName` | `orders-api` | Human-readable cross-check, never sole proof |
| `creationEvidence` | Provider request ID, response, timestamp, immutable tags | Proves link to the operation |
| `ownershipState` | `PROVISIONAL`, `ADOPTED`, `UNKNOWN` | Controls whether auto-cleanup is allowed |
| `lastObservedState` | `EXISTS`, `NOT_FOUND`, `UNKNOWN` | Distinguishes unverified from deleted |
| `cleanupPolicy` | `DELETE_IF_UNTOUCHED`, `RETAIN` | Safety guardrail |
| `etag` or revision | Change detection token if provider supports it | Prevents deleting modified resources |
| `createdAt` / `observedAt` | Timezone-aware timestamps | Auditing and age-based review |
| `attemptCount` / `lastError` | Retry counter and error type | Drives retries and escalation |

**Note:** ledger records are critical internal evidence, yet they do not independently prove the live resource is still owned by the operation. Before destructive actions, verify **live resource identity and state** at the provider, confirming no handoff or user adoption occurred.

### Sample Ledger Record (Provider-Agnostic)

~~~json
{
  "operationId": "op-8127",
  "stepId": "create-repository",
  "resource": {
    "type": "git-repository",
    "providerScope": "example-org",
    "providerResourceId": "git-repo-id-456",
    "displayName": "orders-api"
  },
  "ownership": {
    "state": "PROVISIONAL",
    "adoptedBy": null
  },
  "cleanupPolicy": "DELETE_IF_UNTOUCHED",
  "creationEvidence": {
    "providerRequestId": "req-create-981",
    "operationIdTag": "op-8127"
  },
  "lastObservedState": "EXISTS"
}
~~~

IDs and scopes are illustrative, not live Git provider data. `operationIdTag` helps but cannot be sole proof since tags can be edited or copied; combine provider IDs, API history, and live permissions.

### Recording Ledger Entries Before and After Provider Calls

Provider calls can time out **after the provider created the resource but before the worker receives the response**. Therefore:

1. Before the call, record **intent**: step ID, scope, canonical name, idempotency/correlation key, and `IN_FLIGHT` status.
2. Call the provider with an idempotency key if supported.
3. On response, persist the provider ID and outcome **before** advancing to the next step.
4. On timeout or worker crash, run **reconciliation** searching by identity and creation evidence—never assume "timeout = not created."
5. Only after verification decide whether to retry creation, resume, or compensate.

Not every API supports idempotency keys. For those without, rely on atomic name locks/lookups and uncertainty-handling rules; avoid blindly repeating `create` without checking prior side effects.

## 7. Cancelling Mid-Execution: Halting New Work While Respecting In-Flight Calls

Cancellations often arrive between steps. The harder case is arriving **while** a worker calls a Git provider or cloud API. Aborting an HTTP client connection does not guarantee the server cancels a request it already accepted.

### Safe Quiescing Procedure

1. API verifies cancellation permission and persists `cancelRequestedAt` in the operation store via conditional update.
2. Before every new step, the worker checks the cancel flag, state, and a valid **lease/fencing token**.
3. Dispatch zero new side effects once cancellation wins the state race.
4. Wait for or mark `IN_FLIGHT` actions for reconciliation; if a worker crashes, another takes over using a valid lease.
5. Coordinator locks out transitions to `READY` once cancellation is accepted per state rules.
6. Once the ledger is complete, build the compensation plan, verify each resource, and clean up or retain safely.

### Race Between Creation and Cancellation

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant A as IDP API
    participant W as Provisioning Worker
    participant G as Git Provider
    U->>A: Create orders-api
    A->>W: Start create-repository
    W->>G: Create repository
    U->>A: Cancel operation
    A->>A: CAS state -> CANCEL_REQUESTED
    A-->>U: 202 Cancel accepted, not complete
    G-->>W: Repository created
    W->>A: Persist provider repo ID
    W->>A: Observe cancellation
    A->>A: QUIESCING + compensation assessment
    A-->>U: CLEANUP in progress or blocked details
~~~

In practice, the Git response may time out, requiring provider queries and reconciliation. The key invariant is **preventing stale workers from starting new creation steps once their execution authority expires**.

### CAS, Leases, and Fencing Tokens

- **Compare-and-swap (CAS):** transition states only if the current state/version matches, preventing `READY` and `CANCEL_REQUESTED` from committing concurrently.
- **Lease:** grants one worker temporary authority over an operation with renewal; other workers wait while the lease is valid.
- **Fencing token:** monotonically increasing generation number incremented on lease transfer; side-effect handlers or gateways reject stale generations **when target systems support checking it**.
- **Cancellation flag:** checked right at every side-effect decision point, not only at workflow start.

A database-only lease cannot stop a cloud provider from executing a request an old worker already sent. Understand real API guarantees and reconcile late-completing side effects.

## 8. Idempotency Across Creation, Cancellation, and Cleanup

Users may click "Cancel" multiple times, clients may retry timeouts, or queues may redeliver messages. Proper design guarantees repeated invocations **never delete resources outside scope**.

### Three Idempotency Layers

| Layer | Key / Precondition | Expected Behavior |
| --- | --- | --- |
| **Create request** | Caller/scope + idempotency key + payload fingerprint | Retries return the same operation without creating a second project |
| **Cancel request** | Operation ID + caller permission + state precondition | Retries return current cancellation state without duplicate cleanup jobs |
| **Compensation step** | Operation ID + resource ID + action/version | Safe retry of delete/unregister; distinguishes already-deleted from wrong target |

For example, when removing a catalog entry, `404 Not Found` can represent **idempotent success** if identity was proven and the delete step was legitimately initiated. However, never treat every 404 as success under eventual consistency or wrong scopes; require evidence and clear confirmation rules.

### Protecting Reserved Names

Never release the `orders-api` reservation immediately when Cancel arrives. If cleanup fails and the repo still exists, another request could claim the same name and collide. Release reservations only after proving zero conflicting resources remain or ownership transferred safely.

A name may require locks across multiple scopes: Git org, catalog namespace, cloud account/region, or Kubernetes namespace. **IDP locks do not replace provider unique constraints or conflict handling.**

## 9. Classifying Resources to Decide Clean Up, Retain, or Hand Off

Not every resource should be deleted on cancellation. Define **cleanup policies by type, data presence, state, and recoverability**.

| Resource Type | When Can It Auto-Clean? | When Must It Be Retained or Reviewed Manually? |
| --- | --- | --- |
| Temp workspace rendered files | When no handoff/audit evidence is needed | If needed for investigation, keep redacted copy per policy |
| Internal name reservation | When no active resources or valid requests hold the name | If repo/catalog/resource still exists or ownership is uncertain |
| IDP-created repository | Pre-handoff, matching provider ID, zero user commits/branches, policy allows | User edits exist, forks, data protection, or altered permissions |
| CI workflows/rules | Temp perms disabled/revoked on unhanded-off repo | Active jobs with valid artifacts, or repo already adopted |
| Catalog entity/location | Operation-managed entity with no dependent references | Referenced by other teams or owner changed |
| Temporary dev namespace | Exact resource ID, zero foreign workloads, zero data | PVCs, foreign secrets/workloads, changed owner, or prod tier |
| Database / data volume | Normally **never auto-deleted** unless strictly ephemeral sandbox with proof & policy | Contains user data, backup/retention rules, or legal holds |
| Dashboards / alerts | Dedicated operation-created objects with no other users | Shared dashboards, manual edits, or incident-linked alerts |
| Temporary secrets / roles | Revoke scoped credentials/grants when unneeded | Shared across services; revocation requires dependency check |
| Registry artifacts | Unreferenced temp artifacts where policy permits | Digest deployed or consumed elsewhere |

**Fail-safe rule when uncertain:** never auto-delete; mark `CLEANUP_BLOCKED` or `NEEDS_MANUAL_REVIEW` with full evidence and next steps.

### Ownership State Should Advance Unidirectionally Through Handoff

~~~text
PROVISIONAL  ->  READY_FOR_HANDOFF  ->  ADOPTED
      |                  |
      +--> CLEANUP_ELIGIBLE (if unadopted)

ADOPTED -> Decommission workflow, NEVER scaffold-cancel
UNKNOWN -> Manual reconciliation, NEVER auto-delete
~~~

Handoff should be a conditional decision tied to provider resource IDs, group identities, and audit logs. Once `ADOPTED`, a resource must never revert to `PROVISIONAL` merely because a stale worker processes a cancel message.

## 10. Preconditions Before Every Destructive Action

A **deletion guard** must run in both the coordinator and action workers; high-risk resources also warrant independent policy/admission/provider constraints.

### Minimum Guard Checklist

Before deleting an operation-created resource, verify:

1. **Identity:** provider/account/project/cluster matches recorded scope and immutable ID—not just display name.
2. **Provenance:** ledger, provider response/correlation, and creation evidence tie to this operation.
3. **Ownership:** resource is unhanded-off, unadopted, and has no foreign owners.
4. **State:** zero user commits, workloads, data, attachments, or external dependencies exist.
5. **Policy:** resource type and environment permit auto-cleanup and have no retention/legal hold.
6. **Authorization:** cleanup actor holds explicit permission for that resource and operation.
7. **Concurrency:** no stale worker/action can concurrently create or mutate the resource uncoordinated.
8. **Verification plan:** readback mechanism exists post-delete with timeouts and recovery if uncertain.

If the provider supports ETags, generation numbers, or conditional deletes, use them to avoid deleting a version modified between check and delete. **Plain read-then-delete still suffers TOCTOU**; without conditional operations, mitigate using leases, tight checks right before deletion, and conservative halts on any sign of mutation.

### Cleanup Guard Pseudocode

~~~typescript
// Pseudocode: replace interfaces with real provider and policy implementations.
async function compensateResource(op: Operation, entry: ResourceEntry) {
  await operationStore.assertCancellationOwnsLease(op.id);

  const current = await provider.readByImmutableId(
    entry.providerScope,
    entry.providerResourceId
  );

  if (current === "NOT_FOUND") {
    return ledger.markVerifiedAbsent(entry);
  }

  await policy.assertCanCleanup({
    operation: op,
    recordedResource: entry,
    observedResource: current,
    currentOwnership: await ownership.resolve(current),
    dependencies: await dependencyScanner.inspect(current)
  });

  if (await ownership.isAdopted(current)) {
    throw new CleanupBlocked("RESOURCE_ADOPTED");
  }

  const result = await provider.deleteConditionally({
    id: entry.providerResourceId,
    expectedRevision: current.revision,
    cleanupOperationId: op.id
  });

  await ledger.recordDeleteAttempt(entry, result);
  await verifier.confirmAbsentOrEscalate(entry);
}
~~~

`deleteConditionally` is an illustrative interface: **not every provider supports revision-checked deletes**. Where providers delete only by name, actions need extra identity/scope verification, strict permission bounds, and manual fallback when guarantees are weak.

### Never Use TTL as a Deletion License

An `expiresAt` tag or expired reservation does not prove a repo or namespace is unused. TTLs help **flag resources for inspection**, not authorize blind deletion without ownership and policy evidence.

## 11. Designing the Cancel API and Developer Portal UX

Developers need clarity on what their action affects. The **Cancel** button must be clearly distinct in wording and scope from **Delete repository** or **Decommission service**.

### Illustrative HTTP Contract

~~~http
POST /v1/project-operations/op-8127/cancel
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cancel-op-8127
~~~

~~~json
{
  "reason": "No longer needed",
  "mode": "stop-and-assess"
}
~~~

Appropriate response when accepted while cleanup runs asynchronously:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/project-operations/op-8127
~~~

~~~json
{
  "operationId": "op-8127",
  "status": "CANCEL_REQUESTED",
  "message": "Cancellation recorded; in-flight steps will be reconciled before cleanup.",
  "cleanup": {
    "mode": "stop-and-assess",
    "requiresConfirmation": false
  }
}
~~~

**`202 Accepted` does not mean cancellation completed.** Users poll or watch `GET /v1/project-operations/op-8127` for terminal state, retained resources, blocking reasons, and required follow-ups.

If the operation is already `READY`, the backend can return `409 Conflict` with code `ALREADY_HANDED_OFF` and link to decommissioning. Duplicate cancel requests while processing should return the active state idempotently rather than spawning parallel cleanup jobs.

### Example Response When Cleanup Is Blocked

~~~json
{
  "operationId": "op-8127",
  "status": "CLEANUP_BLOCKED",
  "completedActions": ["revoke-temporary-credential", "unregister-catalog"],
  "retainedResources": [
    {
      "type": "git-repository",
      "resourceId": "git-repo-id-456",
      "displayName": "example-org/orders-api",
      "reasonCode": "USER_CHANGES_DETECTED",
      "actionRequired": "Service owner confirms adoption or requests decommission"
    }
  ],
  "nextAction": "manual-review"
}
~~~

This is an **illustrative lesson schema**, not an out-of-the-box API. Real systems may redact provider IDs/metadata based on viewer permissions; never leak secrets or unredacted internal debug logs to the portal.

### Key UX Elements

- Before confirming Cancel, show **already created resources** and anticipated actions: what stops, what stays, and what may be cleaned after verification.
- When data deletion or repos with commits are involved, require **explicit confirmation**, policy approval, or redirect to decommissioning.
- Show step-by-step progress, operation ID, and last-updated timestamp—never just an indefinite "Cancelling..." spinner.
- On blockers, display clear reasons: provider timeout, resource adopted, policy denied, or missing ownership evidence.
- Never instruct developers to run privileged cloud admin commands manually unless the authorization workflow genuinely requires an authorized operator.
- Offer **Resume/Retry** when retained resources can complete creation instead of forcing a new project under a different name.

## 12. Automated Cleanup Requires Dedicated, Bounded Permissions

Permission to **create a project** differs from permission to **delete repositories, namespaces, or data**. Using one broad service identity for both creation and cleanup magnifies blast radius from bugs or abuse.

### Permission Model

| Role | Permitted Actions | Must Not Automatically Hold |
| --- | --- | --- |
| Requester | Cancel operations they are authorized to manage | Delete resources transferred to another team |
| Service Owner | View progress, decide adoption or decommission | Delete resources outside their team or bypass retention |
| Scaffolder Worker | Halt new steps, update ledger/state | Arbitrarily delete provider resources |
| Cleanup Worker | Execute compensation on approved resource IDs/scopes | Global `cluster-admin` or Git org-admin |
| Policy / Security Owner | Define rules and authorized exceptions | Make un-audited changes |
| Platform Operator | Investigate, retry, reconcile, and support | Arbitrarily delete product data |

Issue **short-lived credentials scoped tightly to action** (provider account, org, environment, resource type). With OIDC/workload identity, bind trust policies strictly to the right worker, audience, workflow, and conditions. Never store tokens in generated repos, YAML, or operation logs.

### Execution Principles

- Every cleanup command records **operation ID, policy decision, resource ID, requester/actor, and rationale**.
- Authenticate both **requester** and **execution identity**; never trust a raw client-supplied owner field.
- Never allow clients to pass raw resource paths or shell commands to cleanup workers.
- Apply concurrency and rate limits so mass cancellations cannot overwhelm Git or cloud providers.
- For irreversible deletions, enforce approvals and backup/retention checks per policy.
- Audit logs must capture cleaned resources, retained resources, and reasons.

## 13. Handling Failures: Timeouts, Eventual Consistency, and Incomplete Cleanups

The hardest cleanup bugs arise from **uncertain state**, not explicit delete errors.

### Incident Matrix

| Situation | What Not to Do | Safe Handling |
| --- | --- | --- |
| Git create times out with no response | Assume repo wasn't created and retry create | Reconcile by ID/key/scope against provider first |
| Delete returns timeout | Assume resource was definitely deleted | Read back and retry within bounds |
| Catalog index lags behind | Immediately delete and recreate | Account for eventual consistency and backoff |
| Worker restarts between steps | Re-run full project creation | Resume from state/ledger with idempotency guards |
| Cleanup token expires | Fall back to static admin token | Mint fresh scoped credential and log audit |
| Repo receives user commit after cancel | Delete blindly by operation tag | Halt cleanup, inspect ownership/handoff |
| Namespace contains PVC or foreign workload | Force-delete namespace | Halt and triage data/ownership |
| Name reservation TTL expires | Immediately let new request claim name | Cross-check live resources and leases first |
| Provider returns inconsistent 404 | Always treat as delete success | Verify scope and confirmation criteria |
| Compensation fails repeatedly | Infinite retry loop | Exponential backoff/jitter, retry cap, alert, manual review |
| Operation commits `READY` as cancel arrives | Start deleting as if still provisioning | Reject cancel; direct to decommission |

### Retry Rules

Retry only transient errors on **proven-idempotent actions**. Apply exponential backoff, jitter, attempt/time caps, finite timeouts, and circuit breakers during provider outages. Never hammer stateful deletions hundreds of times per second.

Authorization/policy denials, uncertain ownership, and adopted data **are not transient errors**—never retry them. Transition to `CLEANUP_BLOCKED`, assign an owner, and require explicit intervention.

## 14. Reconciliation and Orphan Sweepers: Long-Term Hygiene Without Auto-Delete

Any asynchronous system faces worker crashes, dropped logs, provider timeouts, and network blips. Thus, platforms need a **reconciler** for stalled operations and optionally an **orphan inventory/sweeper** to spot resources lacking valid links.

### Permitted Reconciler Actions

1. Identify operations stuck in non-terminal states past SLA based on `lastProgressAt`.
2. Check whether the active lease/worker is alive or another worker already holds it.
3. Use the ledger and provider readback to determine which side effects occurred.
4. Resume creation, run compensation, or route to manual review **per state and policy**, never ad hoc.
5. Surface status and reason codes in the portal; audit every transition.

### Orphan Sweepers Should Run Discovery-First

Suppose a resource carries tag `idp.operationId=op-8127`, yet the operation store has no record. That is a clue to investigate, not proof for deletion. It might be:

- Adopted by an app team whose metadata lagged.
- Missing operation logs due to expired retention.
- A tag copied from another resource.
- Imported or migrated from elsewhere.
- Shared across multiple services.

**Safe workflow:** discover → reconcile inventory/ownership → generate cleanup plan → verify permissions/approvals → clean resource-by-resource → read back provider → record outcome. Full auto-cleanup may be permitted **only for explicitly contracted ephemeral sandbox resources with strong evidence**.

### Separating Retention from Cleanup

Retaining audit logs, cost records, or provider evidence per policy is not a "dangerous orphan." Conversely, leaving an over-privileged cloud role active "just for debugging" is a risk: revoke temporary credentials/roles promptly when safe while retaining audit metadata longer.

## 15. Protecting Data and Production Environments

A golden path for bootstrapping dev services should not ship with an automatic production deleter. Classify cleanup rules by **environment, data classification, lifecycle, and ownership**.

### Three Illustrative Policy Tiers

| Tier | Scope | Default Cleanup |
| --- | --- | --- |
| **Ephemeral sandbox** | Temporary repo/namespace, no user data, published TTL | Auto-cleanup permitted after strict verification |
| **Development shared** | Team repos, potentially shared namespaces with PVs | Halt new provisioning; graph/policy cleanup after proving no active users |
| **Production or sensitive data** | Production databases, PVCs, service accounts, DNS, ingress | Never auto-delete via cancel; route to decommission/change management |

"Ephemeral" must be established by **contract prior to creation**. Never retroactively label resources ephemeral after a failure to justify deleting them.

### Data, Backups, and Compliance

Deleting a database, bucket, or volume can permanently destroy irrecoverable data. Evaluate retention, backups, snapshots, legal holds, data classification, and dependencies before removal. Production resources require named approvers, proof of drained traffic, and roll-forward/restore plans.

**Never auto-delete under the excuse "creation was incomplete" once users or data exist.** The unfinished step might merely be catalog registration while developers already found the repository and started working.

## 16. Measuring Cancellation and Cleanup Quality

Platform teams need to know whether cancellations **genuinely stop side effects**, clean up safely, and guide developers clearly.

| Metric | How to Measure | Meaning |
| --- | --- | --- |
| `cancel_request_rate` | Cancel requests / operations by template version | Does UX cause accidental creations? |
| `cancel_ack_latency` | Request to persisted `CANCEL_REQUESTED` | Control-plane responsiveness |
| `time_to_quiesce` | Cancel request to zero new actions | Workflow control responsiveness |
| `cleanup_completion_time` | `COMPENSATING` to terminal state | Compensation efficiency |
| `auto_cleanup_success_rate` | Eligible resources cleanly reconciled / total eligible | Automated cleanup reliability |
| `cleanup_blocked_count` | Operations retaining resources needing human intervention | Ownership/guardrail friction |
| `resources_retained_by_reason` | Count by safe reason code | Detects overly strict policies or uncertain states |
| `orphan_inventory_age` | Time suspected orphans remain unresolved | Resource hygiene and cost control |
| `duplicate_creation_incidents` | Duplicate resources from retry/cancel races | Workflow idempotency health |
| `unsafe_delete_incidents` | Accidental deletions or data loss events | Top-priority safety metric |
| `post_cancel_support_tickets` | Support tickets / 100 cancelled operations | UX and error message clarity |

Restrict metric labels to template ID, version, step ID, provider, environment, and reason code; **never attach random resource IDs, user emails, secrets, or request bodies**. Store rich details in role-protected audit/event logs with appropriate retention.

### Interpreting Metrics

If cancellations acknowledge in milliseconds yet 30% of operations still provision resources afterward, workers likely lack quiesce checkpoints or fail to reconcile in-flight calls. Polishing the UI will not fix that.

If auto-cleanup success drops because many repos hold user commits, that may not be a bug: **the guardrail is doing its job protecting user data**. Improve handoff timing, UX clarity, and adoption/decommission flows rather than weakening checks to boost "cleanup success."

## 17. Dedicated Test Suite for Cancellation and Compensation

Happy-path testing never catches race conditions or ambiguous partial states. Run **fault injection**, concurrency tests, and sandbox end-to-end tests across supported template versions.

### Mandatory Test Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Cancel immediately in `RECEIVED` | Zero side effects; operation ends cleanly |
| Cancel after name reservation, before repo | Reservation released when safe |
| Cancel while Git create is in-flight | No new steps start; late-arriving repo reconciled |
| Cancel after repo created, before catalog | Repo assessed by ownership/perms; never blindly deleted |
| Cancel after catalog, before namespace | Dependency-ordered compensation; catalog entry reconciled |
| Worker crashes right after provider success before ledger write | Reconciler locates resource without duplicating |
| Two simultaneous cancels | Only one compensation runner holds the lease |
| Cancel races with `READY` | CAS commits one winner; if READY wins, zero auto-delete |
| Same idempotency key with different payload | Explicit conflict returned; old operation untouched |
| Repo receives user commit after creation | Cleanup blocked; repo preserved |
| Namespace has PVC or foreign objects | Never force-deleted; routed to manual review |
| Provider delete times out | Readback and bounded retry; no premature assumptions |
| Retry cleanup after resource already absent | Idempotent success when evidence matches |
| Stale worker wakes after lease expiry | Blocked from creating/deleting beyond allowed generation |
| Catalog eventual consistency | Backoff/verify against authoritative source |
| Insufficient or expired approval | High-risk delete blocked |
| Cleanup worker credential revoked | Halts safely with permission error; no admin fallback |
| Orphan sweeper sees name-only match | Never auto-deletes without strong provenance |

### BDD for User-Modified Resources

~~~text
Given: operation op-8127 created repository example-org/orders-api
And:   provider repository ID is stored in the resource ledger
And:   team-checkout pushed a user commit
When:  caller requests Cancel before catalog registration finishes
Then:  IDP stops dispatching new provisioning steps
And:   verifies the repo changed after creation
And:   DOES NOT auto-delete the repository
And:   retains reservation/ownership to prevent collisions
And:   returns CLEANUP_BLOCKED with reason USER_CHANGES_DETECTED
And:   guides the owner to adopt or trigger decommission
~~~

### Fault-Injection Testing with Side Effects

When integration tests create/delete real repos or namespaces, use a **dedicated test tenant/sandbox** with unique prefixes, quotas, TTLs, and isolated cleanup. Never test deletion logic in production on resources "nobody probably uses." Use fake providers returning scheduled timeouts, delayed successes, duplicate callbacks, or 409/404 responses to prove the state machine holds.

## 18. Practical Scenario: Cancelling `orders-api` Mid-Creation

**Context:** a member of `group:default/team-checkout` requests `orders-api` using `node-http-service@2.3.0`. Planned flow: reserve name → create repo → configure CI/rules → register catalog → request dev namespace → hand off.

### Scenario A — Cancelled Before Any Resource Exists

**Event:** operation is in `VALIDATING`. Developer clicks Cancel; API persists `CANCEL_REQUESTED`. No external side effects occurred.

**Handling:** worker skips `reserveName`, confirms zero linked resources, and transitions to `CANCELLED`. No provider compensation runs; audit still records requester, timestamp, and reason per policy.

**Takeaway:** stopping early beats creating and deleting.

### Scenario B — Repo Created, Catalog Failed, Untouched Repo

**Event:** `createRepository` returned a provider ID, skeleton pushed initial commit, CI hasn't run or shows zero user edits. `registerCatalog` timed out. Developer chooses Cancel.

**Handling:** API accepts cancel, coordinator halts new steps and reconciles catalog (timeout might have created the entity). Compensation checks exact repo ID, owner, and revision, confirming only scaffolder commits exist and handoff hasn't occurred. If policy allows deleting **unadopted repos**, the worker uses a scoped credential to delete the repo and verify absence; any operation-created catalog entry is also removed safely. Reservation releases only once zero conflicting resources remain.

**Takeaway:** "catalog timeout" does not mean "catalog absent"; ledger plus provider readback govern compensation.

### Scenario C — Developer Already Pushed a Commit

**Event:** same timing as B, except a developer opened the repo URL and pushed code while catalog registration was still incomplete.

**Handling:** although the operation isn't `READY`, the repo holds **live evidence of adoption**. Cleanup guards refuse deletion; the system retains the repo and offers resuming catalog registration or opening an owner-approved decommission flow. Operation enters `CLEANUP_BLOCKED` listing the retained resource.

**Takeaway:** an "incomplete workflow" never authorizes destroying user data.

### Scenario D — Dev Namespace Contains a PVC

**Event:** provisioning created a namespace and a PersistentVolumeClaim. Cleanup sees `idp.operationId` on the namespace, yet the PVC holds test data of unclear ownership.

**Handling:** pause namespace cleanup and verify resource IDs, owners, and data policies. Never default to `kubectl delete namespace --force`. Without proof of safe deletion, route to manual review; temporary tokens/service accounts can be revoked first without touching data.

**Takeaway:** orphan resource costs must be managed, but never at the expense of accidental data loss.

### Scenario E — Cancel Races with Handoff Completion

**Event:** worker is about to commit `READY` just as the API receives Cancel.

**Handling:** the operation store uses CAS and version checks so only one transition wins. If Cancel wins prior to handoff, the worker quiesces/reconciles before compensating. If `READY` wins, Cancel returns a conflict directing to decommissioning. Never return "service handed off" while silently deleting its resources.

**Takeaway:** cut-off semantics must be verified with concurrency tests, not assumed from portal UI order.

### Acceptance Checklist for `orders-api`

- [ ] Create operations carry an operation ID and scoped idempotency key.
- [ ] Every resource-creating step records intent, provider ID, ownership, and result.
- [ ] Cancels are authorized, durably persisted, and block new steps via state/leases.
- [ ] In-flight side effects are reconciled before deciding cleanup.
- [ ] Compensation uses only verified resource IDs/scopes and checks handoff state.
- [ ] Repos with user changes, namespaces with data, or uncertain ownership are never auto-deleted.
- [ ] Catalog and cloud resources are read back after create and delete operations.
- [ ] Reservations release only when zero conflicting resources remain.
- [ ] Cleanup enforces timeouts, bounded retries, idempotency, audits, and manual review paths.
- [ ] Portal distinguishes "Cancel requested," "Cleanup running," "Cancelled," "Blocked," and "Decommission."
- [ ] Fault injection covers create/delete timeouts, worker crashes, and cancel/`READY` races.

## 19. Design Summary and Non-Negotiable Principles

A trustworthy Internal Developer Platform excels not only at **provisioning resources**, but also at **stopping cleanly and reclaiming safely** when self-service project creation fails or cancels.

Decisive principles:

1. **Cancel is a stateful request**, never a promise that all side effects vanished instantaneously.
2. **Saga compensation differs from transaction rollback**; every action needs preconditions and post-checks.
3. **Ledgers + provider IDs + ownership proof** drive cleanup—never names or TTLs alone.
4. **Idempotency, CAS, leases, and reconciliation** defend against retries, crashes, and races.
5. **Handoff is the ownership boundary**: adopted resources require decommissioning rather than automatic cancellation.
6. **Fail closed on destructive actions** when proof is lacking; retaining audited resources for human review beats accidental deletion.
7. **Verify live provider state after cleanup**, rather than trusting HTTP 200/202 responses.
8. **Keep developer UX transparent**: display remaining resources, reasons, and paths to resume or resolve.

When these guarantees are designed alongside project templates, self-service APIs, and platform operations, developers can safely experiment with creating services, cancel incomplete requests, or recover from partial failures **without risking source code, data, or ownership of existing systems**. This is essential to safe golden paths and scaling an IDP as an internal product.
