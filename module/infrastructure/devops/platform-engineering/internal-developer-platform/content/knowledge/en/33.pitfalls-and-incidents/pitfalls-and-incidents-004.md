# API Reports Acceptance Success, Yet Resources Are Not Created or Not Ready

> **Chapter:** Pitfalls and Incidents  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) helps developers create services, provision resources, and deploy via a service catalog, templates, self-service APIs, policy guardrails, and golden paths. Many provisioning APIs operate asynchronously: the API accepts a request, queues an operation, a worker calls a cloud/Kubernetes/database provider, and then waits for controllers to converge. HTTP `200`/`202` or an enqueued job only proves that one step of the process occurred. Developers need to know where the operation stands, whether the resource exists yet, which conditions remain unmet, and when it can be safely used.

## 1. Symptoms: API Returns 202, Yet the Resource Never Appears

A developer submits a request to create a database via the IDP. The API returns `202 Accepted` with the message "Request submitted successfully." The portal displays a green checkmark. Minutes later, however, the database has not appeared in the provider console, the connection endpoint does not exist, and the service cannot deploy.

Common manifestations:

- The API returns `200`/`202` without an operation ID to track.
- The portal treats request accepted as resource created.
- The queue receives the message, yet workers do not process it.
- The worker calls the provider successfully, yet the resource remains `Pending`/`Creating`.
- The provider returns `Accepted`, yet the controller has not reconciled.
- The resource is created, yet network, encryption, or identity attachments are missing.
- The resource exists, yet health/readiness checks fail.
- Timeouts cause clients to resubmit and create duplicate resources.
- The UI fails to distinguish validation errors, pending approvals, quotas, provider failures, and eventual consistency.
- Developers must inspect multiple consoles or open tickets to ask about status.

The core problem is that the API contract fails to separate **request acceptance, operation progress, provider outcome, and resource readiness**. Users receive a premature success signal with no evidence of what comes next.

## 2. Distinguishing Accepted, Created, Configured, Healthy, and Ready

These statuses describe different events. Using a single "Success" label for all of them sets false expectations.

| Status | Meaning | Required Evidence |
|---|---|---|
| Accepted | API completed basic auth/validation and received the request | Request/operation ID generated |
| Queued | Operation is durably persisted and waiting for a worker | Queue/outbox reference |
| SubmittedToProvider | Provider accepted the request | Provider request/job ID |
| Created | Resource exists in the provider | Stable resource ID and provider observation |
| Configured | Mandatory attributes have been applied | Config readback or controller conditions |
| Healthy | Latest health checks pass | Timestamped health observation |
| Ready | All capability postconditions are met | Readiness evidence and dependency checks |
| Failed/Partial | A step failed or caused partial side effects | Error, completed steps, and recovery plan |

### HTTP 202 Is Not a Completion Guarantee

HTTP `202` indicates the request has been accepted for processing. It does not say that the provider created the resource or that the resource is usable. The client must receive an operation reference and have a way to inspect status afterward.

### HTTP 200 Also Does Not Prove Readiness

A synchronous API can return `200` after finishing the endpoint's own logic. If the endpoint only enqueues a job or writes desired state, the status code cannot represent the final provider state.

## 3. Why Provisioning Is Usually Asynchronous

Creating resources in a cloud or cluster can take seconds to many minutes, depending on quotas, controllers, networking, encryption, policies, and other dependencies.

### Technical Causes

- Provider APIs return an operation/job ID and process in the background.
- Kubernetes operators/controllers require multiple reconciliation loops.
- DNS, certificates, private endpoints, or IAM propagation introduce latency.
- Databases must allocate storage, replicate, and apply configuration.
- Approvals or quota reviews require humans/other systems.
- Workflows involve multiple provider actions that cannot run in a single transaction.
- Rate limits and capacity force workers to wait.
- Provider responses can time out while side effects continue executing.

### Typical Architecture

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant A as IDP API
    participant O as Operation Store
    participant Q as Queue
    participant W as Worker
    participant P as Provider
    participant R as Readiness Observer
    D->>A: POST create request
    A->>O: Persist operation
    A->>Q: Publish operation reference
    A-->>D: 202 + operation ID
    Q->>W: Deliver work
    W->>P: Create resource
    P-->>W: Accepted + provider job ID
    W->>O: Update provider submission
    R->>P: Observe resource/conditions
    P-->>R: Creating / Configuring / Ready
    R->>O: Update verified conditions
    D->>A: GET operation
    A-->>D: Current state + next action
~~~

The API responds quickly so the developer does not hold an open connection. The operation store, queue, worker, and observer handle tracking the remaining work.

## 4. API Contracts Must Return a Trackable Operation Reference

A resource creation endpoint should return a stable request/operation ID, initial state, and a way to query progress.

### Reference Response

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-271
Retry-After: 3
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-271",
  "status": "QUEUED",
  "submittedAt": "2026-12-01T10:00:00Z",
  "statusUrl": "/v1/operations/op-271",
  "resourceRef": "database://billing/invoice-api/staging/orders",
  "message": "Request accepted for asynchronous provisioning."
}
~~~

### Contract Specifications

- Operation ID and resource reference with stable identities.
- Idempotency key and client retry behavior.
- Status URL or event subscription.
- State enum and transition semantics.
- Expected polling interval/`Retry-After` if polling is used.
- Error codes, retryability, and next action.
- Timeouts/deadlines and expiration policy.
- Authorization to view operations/resources.
- Correlation ID and support reference.
- Versioning and compatibility.

`statusUrl` must be protected by authorization and return live state from the operation store. Never return a link to the provider console as a substitute for operation tracking, as developers may lack provider access and provider state does not explain the overall workflow.

## 5. Operations and Resources Are Distinct Entities

An operation describes a single request to perform work. A resource is the entity created or modified. They are related, but do not share the same lifecycle.

### An Operation Can

- Create one resource.
- Create multiple resources and access bindings.
- Update an existing resource.
- Fail before any resource exists.
- Create a resource yet fail during configuration.
- Succeed, only for the resource to later become degraded/deleted.
- Be retried or resumed across multiple execution attempts.

### Resources Can Exist Beyond the Initial Operation

Resources can be updated, imported, drifted, or deleted by other actors. Thus an operation `Succeeded` at time `T` does not mean the resource remains `Ready` at time `T+1`.

### Relationships to Persist

| Operation Field | Resource Field |
|---|---|
| `operationId` | `resourceId` |
| `operationType` | `resourceType` |
| requester/owner | resource owner |
| `submittedAt`/`completedAt` | `createdAt`/`observedAt` |
| desired plan/version | observed generation/version |
| step attempts | current conditions |
| provider request IDs | provider resource ID |
| final operation outcome | current lifecycle/health |

Never use an old operation status as the current runtime status of a resource.

## 6. State Machine for Operations and Steps

A composite operation comprises multiple steps. Each step needs its own state so operators know where work stopped.

### Reference Operation States

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Validating
    Validating --> Rejected
    Validating --> AwaitingApproval
    Validating --> Queued
    AwaitingApproval --> Queued: Approved
    AwaitingApproval --> Cancelled: Rejected or expired
    Queued --> Running
    Running --> WaitingProvider
    WaitingProvider --> Running
    Running --> Verifying
    Verifying --> Succeeded
    Verifying --> RecoveryRequired
    Running --> Failed
    Running --> Partial
    RecoveryRequired --> Running: Resume
    Partial --> RecoveryRequired
    Queued --> Cancelled
    Succeeded --> [*]
    Rejected --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

### Step States

Steps can be `Pending`, `ReadyToRun`, `Claimed`, `Running`, `Submitted`, `Waiting`, `Succeeded`, `RetryableFailure`, `PermanentFailure`, `Skipped`, or `Compensating`.

### Transitions Must Have Guards

- Only a worker holding a valid lease may claim/complete a step.
- Clients cannot set operations to `Succeeded`/`Ready` themselves.
- Verifiers must supply evidence before a step transitions to `Verified`.
- Retries only occur when error classification permits.
- Dependent steps only run when preconditions pass.
- Every transition increments the state version and emits an audit event.

## 7. Provider Accepted Differs from Provider Resource Ready

Many provider APIs return `Accepted` or a job reference before the resource exists. Some providers create a resource object in `Creating` state before configuring networking, backups, or replication.

### Provider Semantics to Know

- Is the API call synchronous or asynchronous?
- Request ID/job ID and how to poll status.
- Is the resource ID available immediately or only upon completion?
- Status enums and terminal states.
- Event/webhook delivery guarantees.
- Retry/idempotency support.
- Eventual consistency windows.
- Delete/cancel semantics.
- Rate limits/quotas and `Retry-After` behavior.

### Adapters Must Normalize Semantics

The IDP should not let each provider adapter interpret `success` differently. Adapters translate provider-specific responses into normalized conditions—`Submitted`, `Creating`, `Configuring`, `Ready`, `Degraded`, `Failed`, or `Deleted`—while retaining raw provider references for operators.

### Do Not Assume Status Enums Mean the Same Thing

`ACTIVE`, `AVAILABLE`, `RUNNING`, and `SUCCEEDED` can carry different semantics across providers. Adapters need contract mappings and contract tests. Never map every terminal provider state to `Ready` if postconditions remain unmet.

## 8. Readiness Must Be Determined by Postconditions

A resource appearing in inventory does not guarantee a service can use it. Readiness must rest on conditions required by the specific capability.

### Example: Database Ready

- Instance exists with a stable provider ID.
- Engine/version and storage profile match.
- Encryption at rest is enabled.
- Private endpoint/network attachment is configured.
- Firewall/security groups restrict to the right sources.
- Backup policy is applied.
- Workload access binding has the right scope.
- Credential/identity path works.
- Health/connection check succeeds.
- Owner, tags, and lifecycle metadata are synchronized.

### Condition Records

A condition should carry type, status, reason, safe message, `observedAt`, source, generation, and evidence reference. For example, `NetworkAttached=True` and `BackupConfigured=True`; `Ready=True` only when all required conditions pass.

### Readiness by Capability Profile

Dev, staging, and production databases can have different requirements. Profiles define required conditions, freshness, and verification methods. Never apply one generic checklist to every resource tier.

## 9. Desired State, Provider State, and Runtime Health

A request can create desired state before the provider converges. Separate concepts so the UI does not report `Ready` prematurely.

- **Desired:** what the user/platform requested.
- **Submitted:** request sent to the provider.
- **Observed:** provider/controller observed the resource.
- **Configured:** mandatory attributes applied.
- **Healthy:** latest health check passed.
- **Ready:** capability postconditions met.
- **Drifted:** observed state differs from desired state.
- **Degraded:** resource exists, yet one or more conditions fail.

### Do Not Blindly Update Desired to Match Observed

If a provider rejects an encryption setting, do not overwrite desired state to `encryption=false` just to make both sides match. Keep desired state, log drift/failure, and require remediation or a valid policy exception.

### Health Freshness

Health observations need timestamps and TTLs. A resource that showed green health yesterday cannot be presented as healthy if the observer stopped working. When health is stale, show `Unknown`/`Stale` instead of `Ready`.

## 10. The Portal Must Present Progress and Next Actions

Developers do not need raw provider logs, yet they need to know which step the operation has reached and who holds the work.

### Operation Details

- Current state and time spent in that state.
- Timeline of steps, attempts, and dependencies.
- Created resource references.
- Who approval is waiting on or which conditions remain unmet.
- Safe-level provider submission/observation details.
- Error code, retryability, and next action.
- Workflow and capability owners/on-call.
- Last updated timestamp and observation freshness.
- Links to runbooks/support when needed.

### Status Language

Instead of a generic "Success", use:
- "Request received; waiting for worker."
- "Provider accepted; resource is being created."
- "Resource created; configuring private endpoint."
- "Awaiting production approval."
- "Insufficient quota; platform capacity team is handling."
- "Resource ready; health check verified at..."

The UI must distinguish request accepted from resource usable and provide an appropriate next action.

## 11. Idempotency: Resubmitting Must Not Create Duplicate Resources

A client can time out after the API persists an operation yet before receiving the response. The developer clicks Submit again. Without server-side idempotency, a single intent can spawn two databases or two namespaces.

### Idempotency Key

The client sends a unique key per business intent. The API stores the key alongside principal/tenant, request fingerprint, and operation ID.

| Scenario | Behavior |
|---|---|
| New key | Create operation |
| Same key, same request | Return existing operation |
| Same key, different request | Reject with conflict |
| Key past retention window | Follow contract; do not silently assume the old request never happened |
| Retry after timeout | Resolve existing operation |
| Worker retries provider call | Use provider idempotency token if supported |

### Key Scoping

Keys should be scoped by tenant, caller, and endpoint/operation type to avoid collisions or replays across principals. Request fingerprints must canonicalize meaningful fields and exclude volatile fields like client timestamps or request trace IDs.

### Idempotency Across Provider Boundaries

API idempotency only prevents duplicate IDP operations. Workers also need idempotency for provider calls, deterministic resource naming, or lookup-before-create. If a provider lacks idempotency support, the adapter must reconcile before sending create again.

## 12. Timeouts Do Not Prove Provider Failure

Timeouts can occur at the client, gateway, worker, provider, or observer. Each timeout has distinct semantics.

### Timeout Types

- Client timeout: client stops waiting for response; server may have received the request.
- API timeout: API does not know whether the persist/enqueue transaction finished.
- Queue visibility timeout: message is redelivered if the worker has not acked.
- Worker timeout: process stops while provider operation may continue.
- Provider request timeout: response lost while side effect may have occurred.
- Observation timeout: resource has not appeared yet or provider API is not yet consistent.

### Safe Handling

1. Record the request/operation ID before starting side effects.
2. Use bounded timeouts per step and provider contract.
3. On provider timeout, look up request/job/resource by idempotency reference.
4. If outcome is unclear, transition to `Unknown`/`Reconciling` rather than creating anew.
5. Retry only after confirming retry safety.
6. Expose last attempt, timeout class, and next action in the operation.

### Do Not Retry Every Timeout

A timeout after a create call can represent an unknown outcome. Immediate retry can create duplicates. For destructive or non-idempotent actions, require lookup/reconciliation or manual review first.

## 13. Queues and Outbox: Requests Must Persist Durably Before Returning Accepted

A common bug is returning `202` after publishing to a queue while the operation record fails to commit, or conversely creating the operation while the message never publishes.

### Transactional Outbox

If the operation store and outbox share a datastore, write the operation and outbox event in one transaction. A publisher reads and dispatches events, marking them delivered after broker acknowledgement. Consumers handle at-least-once delivery with deduplication.

### Acceptance Boundary

The API returns `Accepted` only when:
- Request is validated against the contract.
- Authorization/approval preconditions are determined.
- The operation record is persisted.
- Queue/outbox intent is persisted in the same transaction or equivalent mechanism.
- Client receives a stable operation ID.

If the broker is temporarily unavailable while the outbox is durably written, the publisher can retry. If durable acceptance cannot be guaranteed, return an error so the client is not misled into believing the request was accepted.

### Dead-Letter Queues

Messages exceeding the retry policy move to a DLQ carrying operation/step reference, failure class, and attempt history. DLQs must have owners, alerts, and replay procedures; never let messages vanish from the workflow.

## 14. Worker Leases, Concurrency, and Duplicate Delivery

Queues can deliver the same message multiple times. A worker can crash between executing a provider side effect and updating the operation store.

### Claiming via Lease

Workers claim a step using a lease/visibility timeout, execution ID, and state version. Only the worker holding a valid lease may update the step. Lease expiration lets another worker resume after reconciling prior side effects.

### Fencing and Optimistic Concurrency

Use monotonically increasing lease tokens or state versions so stale workers cannot overwrite newer workers' results. Every update requires compare-and-swap or conditional writes by version.

### Never Assume Exactly-Once Queues

Design for at-least-once delivery:
- Stable event IDs.
- Idempotent consumers.
- Per-operation/step state guards.
- Provider idempotency tokens.
- Leases/heartbeats and fencing.
- Duplicate delivery metrics.
- Worker crash recovery.

### Limiting Concurrency

Limit by provider account, region, tenant, resource class, and quota. Never allow an onboarding surge to spawn thousands of concurrent resources that exhaust quotas or rate-limit other services.

## 15. Error Classification and Retry Policy

Retry policies must rest on root cause and action semantics, not just HTTP status codes.

| Error Category | Example | Behavior |
|---|---|---|
| Validation | Bad input, nonexistent profile | Permanent failure; require request fix |
| Authorization | Invalid actor/grant | Deny/hold; no automatic retry |
| Approval pending | Waiting for reviewer | Wait; do not retry provider |
| Quota/capacity | Out of quota or capacity | Wait/remediate; conditional retry |
| Rate limit | `429`/provider throttling | Backoff respecting `Retry-After` and jitter |
| Transient network | Connection reset/temporary `5xx` | Retry if action is idempotent |
| Provider conflict | Resource name already exists | Lookup and reconcile |
| Unknown outcome | Timeout after side effect | Reconcile before retry |
| Permanent provider error | Unsupported region/profile | Stop and guide modification |
| Verification failure | Postcondition unmet | Retry observer or recover per condition |

### Exponential Backoff with Jitter

Backoff eases load when providers struggle. Jitter keeps multiple workers from retrying simultaneously. Enforce maximum attempts, total deadline, retry budgets, and circuit breakers. Never retry a misconfiguration indefinitely.

### Retry-After and Provider Guidance

Respect `Retry-After` when supplied by providers. If a provider specifies a polling interval, adapters must obey it to avoid overly aggressive polling that worsens throttling.

## 16. Quotas, Capacity, and Approvals Are Workflow States

A resource may remain uncreated due to quotas, budgets, or approvals rather than a provider failure. The UI must explain the true cause and route to an owner who can act.

### Distinguishing Cases

- Hard quota limit: provider rejects; requires quota increase or different profile.
- Transient capacity: region/zone temporarily out of capacity; can retry or choose valid placement.
- Budget guardrail: policy holds operation for cost review.
- Approval pending: requires authorized human.
- Policy denied: request is disallowed.
- Provider outage: dependency unavailable.
- Platform capacity: internal worker pool or broker overloaded.

### Never Silently Downgrade Configurations

If a production database lacks quota, do not automatically provision a smaller instance, a public endpoint, or weaker backups just to finish quickly. Profile/plan changes require approval by someone with authority and policy re-evaluation.

### Capacity Workflow

Operations need an owner, requested capacity, target region/profile, quota request reference, expiry, and next action. Once quota is granted, revalidate the request/plan before resuming.

## 17. Partial Failure: Resource Created, Capability Incomplete

A workflow might create a database yet fail while attaching networking or configuring backups. Developers need to know the resource exists and whether it is usable.

### Example Step Outcomes

| Step | Outcome | Meaning |
|---|---|---|
| Create database | Succeeded | Instance exists |
| Enable encryption | Succeeded | Encryption verified |
| Attach private endpoint | Failed | Not yet permitted under profile |
| Configure backup | Pending | Readiness not met |
| Create access binding | NotStarted | Runtime lacks access |

The operation should enter `Partial` or `RecoveryRequired`. The resource may be `Configuring`/`Degraded` and must not publish connection details to workloads if policy requires private access/backups first.

### Recovery Options

- Resume from the failed step after remediation.
- Retry the step if the action is idempotent.
- Reconcile provider state before repeating.
- Compensate operation-owned resources if continuation is impossible.
- Escalate to manual recovery if side effects cannot be automatically reversed.

### Preserve Evidence

Store completed step outputs, resource IDs, provider request IDs, failed conditions, retry history, and owners. Never force developers to submit a brand-new request to rerun the whole workflow.

## 18. Cancellation and Compensation

Clients may want to cancel an operation that waits too long. Cancelling an operation does not make provider resources vanish automatically.

### Cancellation Semantics

- Before worker claim: safe to cancel.
- While worker is running: send cancel signal and check whether the step supports cancellation.
- After provider submission: call provider cancel API if available; otherwise wait/reconcile.
- After resource creation: requires a separate authorized cleanup workflow.
- For shared resources: never auto-delete.
- When data already exists: require retention/backup/approval checks prior to destructive cleanup.

### Clear States

Use `Cancelling`, `Cancelled`, `CancelRequested`, or `CleanupRequired` depending on semantics. Never transition to `Cancelled` merely because the client sent a `DELETE` operation call. Record remaining resources and required actions.

### Compensation Is Not Transaction Rollback

Compensation is a new action that can itself fail and requires separate audit/authorization. For instance, deleting a namespace after creating a repository does not mean the repository should also be deleted; cleanup must consider ownership and dependencies.

## 19. Reconciliation When Provider Outcomes Are Unclear

Reconciliation resolves cases where provider requests time out, events are lost, or workers crash after side effects.

### Reconcile Loop

1. Read the operation/step and provider request reference.
2. Query the provider via job ID, idempotency token, or deterministic resource reference.
3. Determine whether the resource exists.
4. Read observed generation, conditions, and configuration.
5. Compare with desired plan and step postconditions.
6. Classify as `NotSubmitted`, `InProgress`, `Succeeded`, `Partial`, `Failed`, or `Unknown`.
7. Update the operation using a state version guard.
8. Resume/retry/recover according to error classification.
9. Record audit events and notifications.
10. Route unresolvable conflicts to operators.

### Do Not Conclude NotFound Too Early

Provider inventories can be eventually consistent. One query missing a resource does not prove it does not exist. Use provider contracts, retry windows, request references, and lookups with backoff. If still unclear after the deadline, transition to `Unknown`/`ManualReview`.

### Reconciliation Must Be Independent of Workers

Workers can crash or queues can break. A periodic reconciler should detect stale operations, expired leases, non-terminal provider jobs, and resources diverging from desired state.

## 20. Dependency Readiness and Execution Order

A resource can be created successfully yet remain unready because another dependency has not finished. Readiness must evaluate both resources and relationships between resources.

### Example Dependency Chain

~~~mermaid
flowchart TD
    N["Private network Ready"] --> DB["Database Created"]
    DB --> E["Encryption and backup configured"]
    E --> A["Access binding created"]
    A --> C["Connection check"]
    C --> R["Database Ready"]
    ID["Workload identity Ready"] --> A
    R --> S["Service deployable"]
~~~

### Dependency Contract

Each dependency needs a stable reference, required conditions, freshness TTL, owner, and timeout. If the database is `Ready` yet workload identity is not `Ready`, the capability "application can connect" is still not `Ready`.

### Do Not Wait on a Single Generic Status

A resource can have multiple independent conditions. The UI should display unmet conditions and dependency owners. The orchestrator only launches downstream steps after preconditions are verified, never relying on a generic badge.

## 21. Incident 1: API Returns Accepted, Yet the Queue Has No Message

### Symptoms

The developer receives an operation ID and the portal displays `Queued`. The operation makes no progress; there are zero worker attempts, queue depth stays `0`, and there is no provider request ID.

### Root Cause

- Operation record committed, yet queue publish failed.
- API returned `202` before durably persisting the operation/outbox.
- Publisher crashed after broker ack but before marking the outbox delivered.
- Wrong consumer subscription or worker pool offline.
- Dead-letter queue lacked alerts/owners.

### Recovery

1. Look up the operation and outbox event by operation ID.
2. Check publisher lag, broker acknowledgements, and consumer subscriptions.
3. If the outbox is undelivered, republish with the same event ID.
4. If the message landed in the DLQ, classify the error before replaying.
5. Verify worker step claim and state version.
6. Update the operation timeline and notify the requester.

### Prevention

Persist operations and outbox intent prior to acceptance. Use idempotent publishers/consumers, queue lag alerts, DLQ owners, and a reconciler checking for operations stuck in `Queued` beyond SLA.

## 22. Incident 2: Provider Created Resource, Worker Timed Out and Retried Creating a Duplicate

### Symptoms

A worker calls the provider to create a database. The request times out before a response returns. The worker retries with a new request, and the provider creates a second instance. The catalog references only one instance while costs climb.

### Root Cause

- Provider timeout treated as definitive failure.
- No idempotency token or deterministic resource name used.
- Worker did not look up provider state before retrying.
- Operation did not store provider request ID or desired resource key.
- Queue redelivery spawned parallel executions.

### Recovery

- Halt retries and concurrency for the operation.
- Query the provider by request ID, tags, and deterministic name.
- Identify the canonical resource and owner/consumers.
- Assess data/traffic before cleaning up duplicates.
- Delete the extra resource under destructive approval and retention policy.
- Update resource mappings and record cost/incident evidence.

### Prevention

Unknown outcomes must transition to `Reconciling`. Retry creates only after lookup and when the action is idempotent. Attach operation/resource tags to uncover unrecorded side effects.

## 23. Incident 3: Database Exists, Yet Service Cannot Connect

### Symptoms

The provider console shows the database as `Available`. The IDP API reports `Success`. The application finishes deploying yet fails with connection timeouts because the private endpoint is unattached, firewall rules exclude the workload, or identity bindings are missing.

### Root Cause

- Adapter mapped provider `Available` directly to `Ready`.
- Readiness only checked resource existence.
- Dependency graph omitted network/identity/access bindings.
- Portal published connection endpoints before security conditions passed.
- No end-to-end connection test existed.

### Recovery

1. Set capability state to `Configuring`/`Degraded` and pause downstream releases if needed.
2. Inspect network attachments, DNS, routing, firewall rules, and workload identity.
3. Reconcile access bindings and credentials.
4. Run a connection test from the actual workload identity/environment.
5. Transition to `Ready` only once all required conditions pass.
6. Update the readiness profile and adapter contract.

### Prevention

Capability readiness must verify both the resource and the consumer path. Provider `Available` is just one condition; connection checks and policy conditions are separate evidence.

## 24. Incident 4: Insufficient Quota While Portal Shows Generic Error and Developer Spams Submits

### Symptoms

The provider rejects cluster/database creation due to quota. The portal displays only "Provisioning failed." The developer retries repeatedly, spawning multiple pending operations that add load and complicate capacity tracking.

### Root Cause

- Adapter failed to normalize quota/capacity errors.
- Requests were not routed to the quota owner.
- Retry policy ran on permanent/quota failures.
- UI did not surface next action or retry eligibility.
- Client/API lacked rate limits/idempotency.

### Recovery

- Classify the error code as `QuotaExceeded`/`CapacityUnavailable`.
- Stop automatic retries on hard quota errors.
- Consolidate duplicate requests by idempotency/business key.
- Route the quota request to the platform capacity owner.
- Once quota is granted, revalidate the plan and resume the operation.
- Inform the requester about valid alternate profiles/regions if available.

### Prevention

Error contracts must separate quotas, transient capacity, throttling, and policy denials. Dashboards must track quota headroom, blocked operations, and queue age.

## 25. Incident 5: Portal Shows Ready While Readiness Observer Stopped Updating

### Symptoms

A resource keeps a green badge in the portal even though the observer has been failing for hours. The provider resource is degraded and health checks are no longer running.

### Root Cause

- UI held last-known `Ready` without `observedAt`.
- Observer pipeline failed without freshness alerts.
- Operation success was treated as long-term runtime status.
- No `Unknown`/`Stale` states existed.
- Readiness conditions had no TTL.

### Recovery

1. Mark observations `Stale`/`Unknown` once past the freshness window.
2. Restore the observer and verify provider/health sources.
3. Reconcile current resource state.
4. Update portal/API and notify owners if state is degraded.
5. Identify workflows that relied on stale `Ready`.
6. Assess impact and open an incident if production actions were affected.

### Prevention

Readiness is an observation with timestamp, source, and TTL. Observer heartbeats, sync lag, and stale conditions need SLOs/alerts. Last-known-good must be clearly labeled as old data.

## 26. Runbook for Non-Progressing Operations

### Triage by Operation ID

1. Confirm the operation exists, along with requester/tenant and current state.
2. Check state age, deadline, and the first incomplete step.
3. Inspect outbox, queue, worker lease, and attempt history.
4. Locate provider request/job/resource references.
5. Verify provider state directly if outcome is unclear.
6. Classify failure: validation, approval, quota, queue, worker, provider, or verification.
7. Check idempotency and duplicate side effects before retrying.
8. Choose wait, retry, resume, reconcile, compensate, or manual recovery.
9. Assign owner/ETA and notify requester.
10. Verify postconditions and update the resource catalog.
11. Check dependent operations.
12. Close the incident after operation/resource states are consistent.

### Mandatory Questions Before Retrying

- Could a side effect already have happened?
- Does the provider support idempotency tokens or request lookups?
- Does the resource already exist under another name/reference?
- Is the action destructive or non-idempotent?
- Are approvals/credentials still valid?
- Are dependencies and quotas ready?
- Could retrying incur costs or disrupt other consumers?

If you cannot answer these, reconcile before retrying.

## 27. Testing Asynchronous and Provisioning APIs

Tests must prove durable acceptance, accurate operation tracking, verified provider outcomes, and duplicate-free retries.

### API/Operation Matrix

| Case | Test | Expected Outcome |
|---|---|---|
| O01 | Valid POST | `202` + operation ID + status URL |
| O02 | Operation persistence fails | Do not return `Accepted` |
| O03 | Slow outbox publish | Operation remains trackable |
| O04 | Same idempotency key/request | Return same operation |
| O05 | Same key/different request | Conflict |
| O06 | Client timeout then retry | No duplicate operation/resource |
| O07 | Unauthorized status lookup | Do not leak other tenants' operations |
| O08 | Invalid state transition | Rejected and audited |

### Worker/Provider/Readiness Matrix

| Case | Test | Expected Outcome |
|---|---|---|
| P01 | Duplicate queue delivery | One logical side effect |
| P02 | Worker crashes after provider create | Reconciler finds the resource |
| P03 | Provider timeout with unknown outcome | Lookup before retry |
| P04 | Provider returns `Accepted` | Operation stays in `WaitingProvider` |
| P05 | Resource `Created` yet config missing | Not `Ready` |
| P06 | Unknown provider status enum | Do not map to `Ready` |
| P07 | Hard quota failure | Stop retries, route owner |
| P08 | Rate limit `429` | Backoff/jitter per provider |
| P09 | Stale readiness observer | `Unknown`/`Stale` |
| P10 | Network/identity dependency not Ready | Downstream steps do not run |
| P11 | Cancel after provider submission | State reflects actual cancellation/cleanup |
| P12 | Partial resource creation | `RecoveryRequired` and retain resource refs |
| P13 | Duplicate resource exists | Conflict/reconcile, do not create another |
| P14 | Provider delete outside operation | Resource status updated |
| P15 | Cross-tenant resource reference | Authorization deny |
| P16 | `Ready` condition past TTL | Reverification before sensitive actions |

### End-to-End Test

In a provider sandbox, submit a create request, receive an operation ID, verify outbox/queue, run the worker, observe the provider job, verify resource/config/network/access, confirm `Ready`, then test duplicate requests and provider drift. Tests must prove the portal does not report `Ready` before postconditions pass.

## 28. Metrics and SLOs for Asynchronous Provisioning

Do not measure success by HTTP `202` rate. Measure end-to-end time from acceptance to resource `Ready` and how well failed operations are handled.

| Metric | How to Measure | Meaning |
|---|---|---|
| Acceptance durability | Accepted operations with durable operation/outbox | Requests not lost |
| Time to first worker | Accepted to worker claim | Queue/worker health |
| Queue age p95 | Age of unprocessed messages | Backlog |
| Provider submission latency | Worker call to provider ack | Adapter/provider performance |
| Provisioning duration p50/p95 | Accepted to provider `Created` | Creation speed |
| Time to Ready p50/p95 | Accepted to verified `Ready` | Time to value |
| First-attempt success | Operations reaching `Ready` without retries | Workflow quality |
| Retry/duplicate rate | Attempts and duplicate side effects | Idempotency |
| Unknown outcome count | Unresolved provider outcomes | Reconciliation gap |
| Partial failure backlog | `Partial`/`RecoveryRequired` operations by age | Recovery toil |
| Readiness verification latency | `Created` to `Ready` | Config/dependency bottlenecks |
| False Ready rate | Portal `Ready` while postconditions fail | Status reliability |
| Queue/DLQ backlog | Message age/count | Delivery health |
| Quota blocked duration | Time operations wait on quota | Capacity planning |
| Manual recovery rate | Operations needing operator intervention | Automation gap |

### SLOs Need Tiering

Set separate targets for acceptance durability, queue dispatch, provider provisioning, and readiness per resource profile. Do not promise all databases will be `Ready` within one fixed duration if provider quotas/regions are outside your control. Publish percentiles, exclusions, and dependency limitations.

### Alert on Symptoms

Alert when operations remain `Queued` too long, worker leases turn stale, DLQs grow, provider outcomes stay `Unknown` past deadline, false `Ready` occurs, readiness observers go stale, or `RecoveryRequired` backlogs exceed thresholds. Alerts need owners/runbooks and correlation references.

## 29. Roadmap for Improving Provisioning APIs

### Phase A — Fix Semantics and Visibility

- Separate `Accepted` from `Created`/`Ready` in APIs/UI.
- Add operation IDs, status endpoints, and timelines.
- Standardize operation/resource references and error codes.
- Surface last updated, owner, and next action.
- Baseline queue age and time-to-ready.

**Deliverable:** Developers can track requests after the API responds.

### Phase B — Ensure Durable Execution

- Persist operations and transactional outbox.
- Use idempotency keys and provider request references.
- Add worker leases, fencing, and concurrency limits.
- Classify retryable/permanent/unknown outcomes.
- Add DLQs, backoff, jitter, and queue alerts.

**Deliverable:** Requests are not lost and retries do not duplicate side effects.

### Phase C — Readiness and Recovery

- Standardize provider status mapping.
- Define postconditions per capability profile.
- Separate desired/observed/health/Ready.
- Add observers and periodic reconcilers.
- Handle partial failures, cancellation, and compensation.
- Rehearse provider timeouts, quotas, and worker crashes.

**Deliverable:** `Ready` rests on evidence and operations have recovery paths.

### Phase D — Productize and Improve

- Set SLOs for queues, provisioning, and time-to-ready.
- Integrate quota/capacity workflows and approvals.
- Expand metrics, audits, dashboards, and runbooks.
- Optimize based on bottlenecks and developer feedback.
- Version API/adapter contracts and migrations.

**Deliverable:** Provisioning becomes a reliable, operable capability.

## 30. Acceptance Checklist: API Accepted Is Not Confused with Resource Ready

- [ ] API contract clearly explains HTTP `200`/`202` and acceptance semantics.
- [ ] `Accepted` is returned only after operation/outbox intent is durably persisted.
- [ ] Responses include operation ID, status URL, correlation ID, and resource reference when known.
- [ ] Operations and resources have distinct identities/lifecycles.
- [ ] State machine includes `Submitted`, `Queued`, `Running`, `WaitingProvider`, `Verifying`, `Succeeded`, `Partial`, `Failed`, and `RecoveryRequired`.
- [ ] Clients cannot transition operations to `Ready`/`Succeeded` themselves.
- [ ] Provider-specific `Accepted`/`Creating`/`Available`/`Failed` map per contract.
- [ ] Unknown provider outcomes are reconciled before retrying.
- [ ] Resource `Created`, `Configured`, `Healthy`, and `Ready` are distinguished.
- [ ] Readiness conditions include source, `observedAt`, generation, and evidence.
- [ ] Readiness profiles match dev/staging/production and capability tiers.
- [ ] Desired state is separated from observed state and runtime health.
- [ ] Health/readiness have freshness TTLs and stale behavior.
- [ ] Idempotency keys are scoped by tenant/caller/operation and request fingerprint.
- [ ] Provider calls use idempotency tokens or lookup-before-create.
- [ ] Timeouts are classified across client/API/queue/worker/provider/observer.
- [ ] Queues/outboxes support durable delivery, deduplication, and DLQ owners.
- [ ] Worker claims use leases, heartbeats, fencing, and state version guards.
- [ ] Retries have classification, backoff, jitter, max attempts, and total deadlines.
- [ ] Quota/capacity/approval are workflow states with owners and next actions.
- [ ] Profiles/security settings are never silently downgraded to bypass quotas.
- [ ] Partial failures preserve resource refs and recovery checkpoints.
- [ ] Cancellation does not declare completion while provider side effects persist.
- [ ] Compensation requires authorization and checks shared resources.
- [ ] Reconciler catches stale operations, unknown provider outcomes, and orphan resources.
- [ ] Dependency readiness is verified prior to downstream steps.
- [ ] Portal displays timeline, state age, owner, error, and next action.
- [ ] Metrics measure acceptance durability, queue age, time-to-ready, false Ready, and recovery.
- [ ] Tests cover duplicates, timeouts, worker crashes, quotas, provider lag, partial failures, and stale observers.
- [ ] Runbooks exist for stuck operations, unknown outcomes, duplicate resources, and readiness failures.

### Conclusion

**An API reporting acceptance success while resources are not created or not ready** typically stems from equating acceptance with completion. In an asynchronous IDP, a request may be saved, a queue may hold a message, or a provider may return `Accepted` while the resource does not yet exist, is unconfigured, or fails usability checks.

A reliable design requires **operation references, durable queues/outboxes, idempotency, worker leases, provider status mapping, retry classification, partial-failure recovery, desired/observed separation, readiness postconditions, reconciliation, and time-to-ready SLOs**. When the API communicates clearly which step a request is on and only declares `Ready` after verifying evidence, developers can self-serve while knowing precisely how far resources have been created, configured, and verified.
