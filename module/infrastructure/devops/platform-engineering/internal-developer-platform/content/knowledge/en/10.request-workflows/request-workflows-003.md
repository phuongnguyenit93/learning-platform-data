# Checking Permissions and Policies Before Creating a Job

In an **Internal Developer Platform (IDP)**, a self-service request typically triggers a **job (job/workflow execution)** capable of creating repositories, provisioning databases, changing permissions, or deploying applications. That job often runs under a platform technical identity with broader infrastructure privileges than the requester. Therefore, the system must **verify permissions and policies before creating an executable job**.

In the **Request Workflows** chapter, this verification step bridges the **service catalog** (owners, service scope), **templates** (standard configurations), **self-service API** (request intake), **policies/guardrails** (permitted conditions), and the orchestrator. The goal is to let developers create services, provision resources, and deploy along a **golden path** while safeguarding identity, cost, security, and traceability.

This article clarifies the order of checks, how to separate requests from executable jobs, API and policy patterns, approval handling, race conditions, and essential test cases. Examples are **illustrative designs**, not official configurations for any specific IDP product.

## 1. Why Is a Pre-Job Gate Needed?

Suppose the portal has a "Provision PostgreSQL" button. A user selects `serviceId=billing-api` and environment `staging`. If the API enqueues the payload before verifying who is authorized to call it and which configurations are allowed, a worker could:

- Provision a database for a service the requester does not own.
- Run against production even though the requester only has permissions in dev.
- Create a public database when policy mandates private.
- Create duplicate resources after client retries.
- Exceed quota or leave resources without an assigned owner.

An **admission gate** decides whether a request qualifies to become a job. This checkpoint must reside on the server side, along the shared path of the portal, CLI, and API.

**Three distinct objects to separate:**

| Object | Meaning | When Created? |
|---|---|---|
| **Request record** | Request content, requester, status, and reason | Can exist while awaiting approval |
| **Approval record** | Evidence that an authorized person approved specific content | When policy requires an approver |
| **Executable job** | Work that a worker can claim to mutate real resources | Only after admission and all required approvals are valid |

For `PENDING_APPROVAL`, the system can save the request and send approval notifications, but **must not create a provisioning job**. If a notification workflow is needed, it must be isolated from infrastructure-mutation privileges.

## 2. Distinguishing Types of Checks

"Checking permissions and policies" is not a single comparison.

| Layer | Question | Data Source | Illustrative Scenario |
|---|---|---|---|
| **Authentication** | Who is sending the request? | IdP, token/session, workload identity | Employee or pipeline token is valid |
| **Authorization** | What can they do on which resource? | IAM, RBAC/ABAC, service catalog | Permitted to create a DB for `billing-api` in dev |
| **Input validation** | Does the payload match the contract? | Action schema/version | `plan` is `small` or `medium` |
| **Precondition** | Does current state permit execution? | Inventory, quota, service status | Name is not taken and quota remains |
| **Policy/guardrail** | Does configuration comply with org boundaries? | Policy engine, security/cost baseline | Database must be private |
| **Approval** | Have judgment-required cases been signed off by an authority? | Approval service and evidence | Budget owner approves the large plan |

**Having permission does not mean any configuration is allowed.** Someone permitted to create a DB in dev can still be barred from creating a public DB. Conversely, a payload satisfying every security rule is still invalid if the requester lacks permission on the service.

### 2.1. Authorization Must Include Target and Context

A robust permission policy typically has four parts:

- **Subject:** authenticated human or workload, group, role, tenant.
- **Action:** actions like `database.create`, `deployment.promote`, `namespace.delete`.
- **Resource:** target service/project, environment, cluster, or resource.
- **Context:** data class, time, criticality, current request attributes.

For example: "Authorized members of `billing-api` may create standard-plan databases in `dev`, but may not alter production IAM permissions." A global `developer` role does not prove a user has rights over every service.

**Never trust** client-asserted fields like `isAdmin`, `ownerTeam`, `approved`, `estimatedCost`, or `quotaRemaining`. These attributes must come from governed sources.

### 2.2. Policies Must Return Explicit Decisions

| Decision | Meaning | API Action |
|---|---|---|
| `ALLOW_AUTO` | Permissions, inputs, and guardrails pass; no separate approval needed | Proceed to concurrency checks and write job |
| `REQUIRE_APPROVAL` | Eligible to request approval, but lacks execution evidence yet | Save pending request; do not create executable job |
| `DENY` | Missing permissions or violates mandatory conditions | Reject, record reason code and proper audit |
| `INDETERMINATE` / eval error | Missing trusted data or policy source unavailable | Do not issue job; return retryable error/status |

The precedence rule is **`DENY` overrides `REQUIRE_APPROVAL`, and only `ALLOW_AUTO` proceeds directly to job issuance**. Never use approvals as a way to bypass hard guardrails. Security exceptions, if allowed by the organization, must follow a separate process with explicit scope and expiration.

## 3. Processing Sequence at the Admission Gate

~~~mermaid
flowchart TD
    A["Portal / CLI / API: submit request"] --> B["Authenticate identity"]
    B -->|Invalid| E1["401: reject"]
    B -->|Valid| C["Normalize payload and validate schema"]
    C -->|Bad input| E2["400 / 422: input error"]
    C -->|Valid| D["Load ownership, IAM, quota, policy from trusted sources"]
    D -->|Source error| E3["503: unable to decide"]
    D -->|Data complete| F["Authorize action + resource + context"]
    F -->|Unauthorized| E4["403: reject"]
    F -->|Authorized| G["Evaluate hard guardrails and approval rules"]
    G -->|DENY| E5["403 / 422: policy denial"]
    G -->|REQUIRE_APPROVAL| H["Save request PENDING_APPROVAL"]
    H --> I["Await approval and re-evaluate"]
    I -->|No longer valid| E6["Reject, expire, or require re-approval"]
    I -->|Conditions met| J["Admission grants execution"]
    G -->|ALLOW_AUTO| J
    J --> K["Idempotency, quota reservation, uniqueness"]
    K -->|Unmet| E7["409 / 429 or appropriate error"]
    K -->|Passed| L["Persist durable job + outbox event"]
    L --> M["Worker runs template"]
    M --> N["Verify postconditions, update catalog/audit"]
~~~

The exact order may be tuned per system, but the key invariant is: **never create an executable job or emit a message causing a worker to provision before the request is fully authorized**. Frontend forms may run preflight checks for early feedback, but the backend must re-run all checks since CLIs and direct requests can bypass forms.

### 3.1. Step 1 — Authenticate the Calling User or Workload

The server validates the token/session, issuer, audience, expiration, tenant, and required scopes. For CI/CD, identify which repository/service the workload corresponds to and which environments it may deploy to. Never give every automation account broad admin rights by default.

If authentication fails, return an appropriate error without creating a job. Log security events appropriately without writing access tokens to logs.

### 3.2. Step 2 — Normalize Inputs

A versioned action contract should specify:

| Field | Illustrative Constraint | Purpose |
|---|---|---|
| `serviceId` | Required; ID exists in catalog and within allowed scope | Identifies the target |
| `environment` | Member of supported environments for the action | Prevents targeting the wrong cluster |
| `resourceName` | Valid format, unique within scope | Prevents naming collisions |
| `plan` | `small` or `medium`, safe default | Standardizes configuration |
| `networkMode` | `private` per baseline | Limits attack surface |
| `retentionDays` | Integer within permitted bounds | Resource cleanup |
| `idempotencyKey` | Valid format/length, scoped key storage | Prevents duplicates on retry |

Validation checks types, missing fields, allowed values, cross-field rules, and schema version. However, a syntactically valid value like `environment=production` can still be rejected by **authorization or policy** on an action restricted to `dev/staging`.

### 3.3. Step 3 — Load Trusted Context

- **Service catalog:** whether the service exists, is active, owner/team, criticality, supported environments.
- **IAM/IdP:** actual groups and permissions of the actor on the chosen resource.
- **Policy engine:** version, hard guardrails, approval thresholds.
- **Quota/budget:** limits, current usage, reservations, cost estimates from a trusted source.
- **Template registry:** golden paths and approved versions.

If an essential data source is unavailable, **do not default to allow**. Distinguish transient `POLICY_UNAVAILABLE` errors from deterministic `NOT_AUTHORIZED` denials. Permission/policy caches must have freshness limits, invalidation mechanisms, or re-checks when permissions are revoked.

### 3.4. Step 4 — Authorize by Action, Service, and Environment

An illustrative permission query:

~~~text
canPerform(
  actor    = verifiedPrincipal,
  action   = "database.create",
  resource = "service/billing-api",
  context  = {
    tenant: verifiedTenant,
    environment: "staging",
    plan: "medium"
  }
)
~~~

The server takes `verifiedTenant` from the trusted identity; it does not use a `tenantId` in the request as proof the actor belongs to that tenant. Likewise, `serviceId` is the **target being evaluated**, not proof of permission.

When the actor lacks permission, avoid returning full sensitive details about the resource. Depending on security policy, the system may mask the service's existence. Internal audits must still record the true reason with appropriate access controls.

### 3.5. Step 5 — Evaluate Policies and Preconditions

Example for provisioning PostgreSQL:

| Check | Illustrative Result |
|---|---|
| Valid owner, `dev/small`, private, quota sufficient | `ALLOW_AUTO` |
| Valid owner, `staging/medium`, exceeds auto-cost threshold but eligible for approval | `REQUIRE_APPROVAL` |
| Public database config forbidden by policy | `DENY` |
| Requester does not manage the service | `DENY` |
| Production not yet supported by this action | `DENY` and suggest production golden path |
| Policy service unresponsive | `INDETERMINATE`, halt job issuance |

Use approval thresholds only for risk types eligible for review, such as cost or process-approved changes. Conditions that cannot be waived via approval must be blocked outright.

## 4. Declaring Pre-Job Policies

A conceptual specification can be described as follows.

~~~yaml
# Explanatory example, not an executable schema for a specific tool.
action:
  id: database.postgresql.provision
  version: 1
  executionMode: asynchronous
  ownerTeam: platform-engineering

input:
  required: [serviceId, environment, resourceName]
  environment:
    enum: [dev, staging]
  plan:
    enum: [small, medium]
    default: small
  networkMode:
    enum: [private]
    default: private

admission:
  requireAuthentication: true
  authorization:
    action: database.create
    target: "service/{serviceId}"
    scopedBy: [tenant, environment]
  hardDenies:
    - when: "caller.canManage(serviceId, environment) == false"
      code: NOT_AUTHORIZED
    - when: "networkMode != private"
      code: NETWORK_MODE_FORBIDDEN
    - when: "quotaAvailable < requestedQuota"
      code: QUOTA_INSUFFICIENT
  requireApproval:
    - when: "environment == staging && plan == medium"
      code: STAGING_MEDIUM_APPROVAL
      approverRole: service-budget-owner
      noSelfApproval: true
      expiresAfterHours: 24
  autoAllowWhen: "allChecksPass && noApprovalRequired"

job:
  allowedOnlyAfter: admission-authorized
  enqueue: transactional-outbox
  idempotencyScope: "tenant+actor+action+idempotencyKey"
  template: postgresql-standard-v1

audit:
  fields:
    - requestId
    - actor
    - actionId
    - target
    - requestDigest
    - policyVersion
    - admissionDecision
    - reasonCodes
    - approvalEvidenceId
    - jobId
~~~

Values like `caller.canManage` and `quotaAvailable` are **conceptual variables**. In real implementations, map them to trusted IAM, catalog, and quota data. Never let clients supply those values directly or self-assert `approved=true`.

## 5. When to Create a Request vs. When to Create an Executable Job?

Many APIs operate asynchronously, making **accepting a request** and **creating a resource** two separate milestones.

### 5.1. Auto-Allowed Request

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: billing-dev-db-001
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "dev",
  "resourceName": "billing-report-db",
  "plan": "small",
  "networkMode": "private"
}
~~~

After the API authenticates, authorizes, evaluates policy, reserves quota per rules, and durably writes the job, it can respond:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_3001
Content-Type: application/json

{
  "requestId": "req_3001",
  "status": "QUEUED",
  "jobId": "job_8741",
  "admission": {
    "decision": "ALLOW_AUTO",
    "policyVersion": "2026.12"
  }
}
~~~

`202 Accepted` confirms intake for processing, **not that PostgreSQL is ready**. Only transition to `SUCCEEDED` once postconditions pass: database ready, owner and network policy correct, catalog updated, and credential references secured.

### 5.2. Request Requiring Approval

For `staging/medium`, it may return:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_3002
Content-Type: application/json

{
  "requestId": "req_3002",
  "status": "PENDING_APPROVAL",
  "jobId": null,
  "admission": {
    "decision": "REQUIRE_APPROVAL",
    "reasonCode": "STAGING_MEDIUM_APPROVAL",
    "approverRole": "service-budget-owner"
  }
}
~~~

The request is saved, **with no executable job yet**. After receiving approval, the system must verify the approver, request digest, scope, expiration, policy, and current conditions before creating the job. If the requester's permissions are revoked while waiting, a prior approval must not bypass the loss of permissions.

### 5.3. Rejected Request

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "error": {
    "code": "NETWORK_MODE_FORBIDDEN",
    "message": "This action only permits private database connections.",
    "correlationId": "corr_8192"
  }
}
~~~

If `public` is already rejected at the schema layer, the API can return `422` instead of `403`. HTTP status codes are a design choice requiring consistency; the core rule is **never emitting a provisioning job** when a request is rejected.

| Scenario | Illustrative HTTP | Executable Job Created? |
|---|---|---|
| Unauthenticated | `401 Unauthorized` | No |
| Lacks permission for service | `403 Forbidden` | No |
| Input fails schema | `400 Bad Request` or `422 Unprocessable Content` | No |
| Policy violation | `403` or `422` per contract | No |
| Same idempotency key, different payload | `409 Conflict` | No new job created |
| Exceeds rate limit | `429 Too Many Requests` | No |
| Policy/IAM dependency transient error | `503 Service Unavailable` | No |
| Eligible, awaiting approval | `202 Accepted` and `PENDING_APPROVAL` | No |
| Eligible to run, job persisted | `202 Accepted` and `QUEUED` | Yes |

Do not return `403` when the policy engine is temporarily unavailable, as users will mistake it for missing permissions.

## 6. Preventing Race Conditions Between Checks and Provisioning

A major risk is **time-of-check to time-of-use (TOCTOU)**: a user holds permissions at request submission, which are revoked before the worker executes; or quota was sufficient when read, but consumed by another request.

| Checkpoint | Responsibility | Limitation |
|---|---|---|
| **Preflight** before submission | Helps forms show errors/impacts early | Not final authorization |
| **Admission** before creating job | Decides permissions, policy, quota, approval, idempotency | Must synchronize with job persistence |
| **Execution boundary** before sensitive side effects | Re-checks dynamic conditions and admission validity | Prevents workers from acting under stale permissions |

Merely "checking twice" cannot guarantee quota isn't exceeded when two requests run concurrently. For shared resources, use **reservations, unique constraints, locks, or atomic updates** at the authoritative state store.

### 6.1. Idempotency: Retries Do Not Create Extra Resources

Clients may retry due to timeouts even after the server persisted the job. A sound design must:

1. Accept `Idempotency-Key` within a clear scope, e.g., tenant + actor + action.
2. Bind the key to a digest of the normalized payload.
3. If same key and same payload, return the existing request/job and its current state.
4. If same key but different payload, return conflict.
5. Use a unique constraint or transaction so two concurrent requests cannot both pass the lookup step.

**Key retention duration** must be published. API-level idempotency is insufficient if workers or provisioning providers can process duplicate events; mutating steps also need duplicate protection.

### 6.2. Safely Persisting Jobs and Enqueueing Messages

Avoid two failure modes: recording `QUEUED` without publishing the message, or publishing the message without persisting the job.

**Transactional outbox** is one option: persist the job record and outbox event in the same database transaction, publishing the event only after commit. Workers may receive duplicate events and must handle them idempotently. If quota lives in an external service, an outbox alone does not provide cross-system atomicity; use leases/reservations and compensation if job persistence fails.

### 6.3. Permissions and Policies Can Change After Admission

For requests awaiting approval or jobs waiting long in a queue:

- Re-check the actor's permissions for the service and environment.
- Verify the approval matches the immutable request, is unexpired, and comes from the right approver.
- Apply published policy version transition rules.
- Re-check quota, resource state, and critical limits right before provisioning.
- Never allow late approval callbacks to revive a cancelled or expired request.

For multi-step jobs, define **sensitive boundaries** requiring re-verification and how to handle mid-flight condition changes. Do not claim safe rollback if resources were partially created; record specific cleanup status instead.

## 7. Workers Must Verify Admission Context

An admission gate is valuable, but should not be the sole defense. Workers typically hold execution privileges on clouds/clusters and must avoid becoming a **confused deputy**.

A safe job typically carries:

- `requestId`, `jobId`, `actionId`, action/template version.
- Actor, tenant, service/resource, and normalized parameters.
- `policyVersion`, admission result, timestamp, reason codes, approval reference/digest if applicable.
- Quota reservation ID, idempotency key, or equivalent stable identifier.
- Correlation ID for API, worker logs, traces, and audit.

Workers must verify the job originates from a **trusted channel** and has a valid admission record, never trusting arbitrary externally sent messages. A worker's technical identity should follow **least privilege and narrow scope** per action/environment. Avoid letting all workflows share one global admin token across all infrastructure.

If secrets are needed, the worker receives a **reference** and retrieves the secret using appropriate permissions; never place secret values in job payloads, queues, logs, or API responses.

## 8. Admission Gate Pseudocode

The pseudocode below outlines logical responsibilities. Transaction handling, request storage, and quota reservations must be implemented according to the chosen technology.

~~~text
submitRequest(httpRequest):
    actor = authenticate(httpRequest)
    if actor == null:
        return error(401, "UNAUTHENTICATED")

    input = validateAndNormalize(httpRequest.body)
    if input.invalid:
        return error(422, "INVALID_INPUT")

    existing = findByIdempotencyKey(
        actor.tenant, actor.id, input.actionId, httpRequest.idempotencyKey
    )
    if existing:
        if existing.requestDigest != digest(input):
            return error(409, "IDEMPOTENCY_KEY_REUSED")
        return existing.currentResponse

    context = loadTrustedContext(actor, input)
    if context.unavailable:
        return error(503, "ADMISSION_DEPENDENCY_UNAVAILABLE")

    if not authorize(actor, input.actionId, context.target, context):
        auditDecision("DENY", "NOT_AUTHORIZED")
        return error(403, "NOT_AUTHORIZED")

    decision = evaluatePolicy(input, context)
    if decision == DENY:
        auditDecision("DENY", decision.reason)
        return error(403, decision.reason)
    if decision == INDETERMINATE:
        return error(503, "POLICY_UNAVAILABLE")

    if decision == REQUIRE_APPROVAL:
        pending = savePendingRequestWithUniqueIdempotencyKey(
            actor, input, digest(input), decision
        )
        return accepted(pending, "PENDING_APPROVAL")

    reservation = reserveQuotaAndTargetSafely(input, context)
    if not reservation.success:
        return conflictOrQuotaError(reservation)

    job = saveJobAndOutboxAtomically(
        actor, input, context.policyVersion, reservation, digest(input)
    )
    return accepted(job.request, "QUEUED")
~~~

To be production-ready, request/job persistence must guard against **race conditions** between looking up the idempotency key and inserting the record using unique constraints or transactions. If reservation succeeds but job persistence fails, there must be a release/compensation mechanism. The pseudocode also omits the post-approval branch, where **all mandatory conditions and approval evidence must be re-evaluated** before proceeding.

## 9. Developer Experience When Rejected

An IDP is an **internal product**. Admission must be strict, yet feedback should help users resolve issues themselves.

**Before submission**, forms can call a preflight API to show permissions, standard configs, available quota, and approval requirements. Preflight should clarify that results may change by the time the real request is submitted.

**When rejected**, return stable error codes and actionable guidance. For example:

- `NOT_AUTHORIZED`: check service owner/permissions or use the access-request channel.
- `QUOTA_INSUFFICIENT`: pick a smaller plan, wait for reclamation, or follow the quota increase process if available.
- `NETWORK_MODE_FORBIDDEN`: select private endpoint per template.
- `POLICY_UNAVAILABLE`: retry later; provide a correlation ID to report to the platform team if persistent.

**While awaiting approval**, display the approval type, approver role, status, deadline, and cancellation option. Do not include sensitive details or resource information the viewer is unauthorized to access in notifications.

**When permitted to run**, return the request ID and tracking URL; after job completion, provide the resource link in the service catalog, owner, usage instructions, and reclamation conditions.

## 10. Auditing and Measuring Gate Quality

Record why a job was issued or blocked:

| Audit Data | Example | Purpose |
|---|---|---|
| Identity and target | Actor, tenant, service, environment | Establishes accountability |
| Approved content | Action/version, request digest, template | Knows exact configuration evaluated |
| Policy | Policy version, decision, reason codes | Reconstructs the decision |
| Approval | Approval ID, approver, timestamp, expiration | Proves authority |
| Execution | Job ID, reservation ID, state, postconditions | Links decision to real side effects |
| Traceability | Correlation ID, timestamps | Incident investigation and support |

Never log tokens, passwords, secret values, or unfiltered full payloads. Restrict audit read access and protect change history.

Metrics helping the platform team improve golden paths include **admission latency p50/p95**, `ALLOW_AUTO`/`REQUIRE_APPROVAL`/`DENY` ratios, block reasons, `INDETERMINATE` rate, prevented duplicate jobs, quota contention rate, approval wait times, and incidents caused by permission/policy changes post-enqueue. Evaluate metrics alongside user feedback to distinguish necessary guardrails from unintended UX friction.

## 11. Testing Critical Boundaries

Core acceptance criterion: **ineligible requests must never create an executable job or infrastructure side effect**.

| Scenario | Expected | What to Verify |
|---|---|---|
| Invalid token | `401` | No provisioning job/outbox |
| Actor has developer role but lacks service permissions | `403` | No job emitted, accurate target in audit |
| Valid owner, `dev/small`, sufficient quota | `ALLOW_AUTO` | Exactly one job and admission record |
| `staging/medium` requiring approval | `PENDING_APPROVAL` | Request record exists, no executable job yet |
| Approved by unauthorized person | Reject approval | No job created |
| Approval expired or payload altered | Reject / re-approve | Stale evidence not used to run |
| Actor permissions revoked while waiting | Blocked on re-check | Does not provision beyond active permissions |
| Forbidden public database config | `DENY` | No job emitted even if someone tries to approve |
| Two requests with same resource name | Conflict/duplicate handled | No two resources share the same identifier |
| Two requests competing for last quota | Consistent reservation | Total provisioned quota stays within limit |
| Same idempotency key and payload | Same request/job | No duplicate queue entries |
| Same key, different payload | `409` | No second job created |
| Policy engine disconnected | `503` | Does not default to `ALLOW_AUTO` |
| Worker receives duplicate event | Idempotent execution | No duplicate resource provisioned |
| Enqueued job with changed resource/permissions | Re-check at sensitive boundary | Does not execute invalid actions |

In integration tests, verify the state of the **job store, outbox/queue, and actual resources**, not just HTTP status codes. An API returning `403` while accidentally publishing a provisioning event is still a security and operational bug.

## 12. Applying to Other IDP Operations

The same admission mechanism serves multiple golden paths, though each action needs appropriate conditions:

- **Create service from template:** repository/namespace creation rights, name checks, owner, template, and default settings.
- **Provision namespace:** service/project rights, CPU/RAM quota, network limits, and TTL.
- **Create preview environment:** repository/PR rights, test data, non-production secrets, timely auto-reclamation.
- **Deploy application:** service and environment permissions, trusted artifacts, release policy, rollback/approval rules.
- **Grant permissions or secrets:** right owner, least privilege, data classification, duration, and detailed audit.

The service catalog provides ownership; templates and action schemas reduce errors; the policy engine decides; the workflow engine executes; and audit and telemetry measure platform effectiveness.

### Applied Exercise

Design admission for **"Create preview namespace"** with the conditions: actor belongs to the service's owning team, quota has at least 2 vCPU and 4 GiB RAM available, max TTL is 7 days, private network only.

1. Valid owner, private, 2-day TTL, sufficient quota: **`ALLOW_AUTO`**.
2. Valid owner requesting a public namespace when policy forbids it: **`DENY`**.
3. User lacking service permissions submits a valid payload: **`DENY`**.
4. Valid owner, valid inputs, but quota/policy service temporarily unresponsive: **halt job issuance, return indeterminate error, and support safe retry**.

Add a scenario where the request was accepted at 09:00, but the actor's permissions were revoked before the worker ran at 09:10. Identify the re-check point, data to verify, request state if blocked, and how to clean up the held reservation.

An IDP provides trustworthy self-service when **permissions are checked against the exact action and resource**, **policies rely on trusted data**, and **only jobs that pass the admission gate execute**. This design lets developers follow golden paths with minimal waiting while preserving platform guardrails, transparency, and auditability.
