# Policy Decision and Policy Enforcement

In secure design, **authentication** establishes who the calling user or service is; **authorization** decides **what actions that identity may perform, on which resources, and under what conditions**. When requests traverse an API Gateway, multiple microservices, queues, and databases, access control must be both **consistent in policy** and **non-bypassable at the point of execution**.

The two core responsibilities of *Authorization design* are:

- **Policy Decision Point (PDP)**: evaluates policies and answers whether an access request is permitted.
- **Policy Enforcement Point (PEP)**: intercepts requests at the access boundary, queries or uses a valid decision from the PDP, and **enforces** that decision.

Separating these two responsibilities enables controlling permissions according to **least privilege**, **deny by default**, and **defense in depth**. However, separating the PDP from the PEP is only effective when services cannot route around the PEP and all attributes used in the decision come from trusted sources.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish PDP, PEP, **Policy Administration Point (PAP)**, and **Policy Information Point (PIP)**; describe the authorization flow from receiving a request to accessing data.
2. Design the data contract between PEP and PDP along **subject – action – resource – context**.
3. Identify where PEPs must be placed, the responsibilities of resource-owning services, and why checking permissions only at the Gateway is insufficient.
4. Handle *Permit*, *Deny*, *NotApplicable*, *Indeterminate* results, mandatory obligations, and infrastructure failures in a fail-secure manner.
5. Evaluate caching, attribute freshness, permission changes between check and execution, availability, and auditability.

## 1. Scenario: Same Endpoint, Different Access Rights

An invoice management platform serves two tenants: `alpha` and `beta`. User An belongs to tenant `alpha`, holds the `accountant` role, and requests to view invoice `INV-102`. The invoice belongs to `alpha`; policy allows accountants to view invoices in their own tenant, but forbids modifying locked invoices.

Three requests look similar at the HTTP level yet must yield different outcomes:

| Request | Context | Correct Outcome |
|---|---|---|
| An reads `INV-102` | Invoice belongs to `alpha`; An has read permission | **Permit** if all other conditions hold |
| An edits `INV-102` | Invoice is locked | **Deny** even though An is an accountant |
| An reads `INV-209` | Invoice belongs to `beta` | **Deny** despite the same API and role |

Evaluating only "logged in" or "has role `accountant`" is insufficient. Decisions must examine the **specific operation** and **attributes of the real resource**. A self-asserted `tenant_id=alpha` sent by the client cannot substitute for verifying the invoice's tenant in the database.

## 2. Components and Responsibility Boundaries

| Component | Responsible For | Examples |
|---|---|---|
| **PEP** – Policy Enforcement Point | Intercepting all protected access paths; constructing decision requests; letting operations proceed only when permitted; enforcing accompanying conditions | Middleware in `invoices-api`, data-read permission layer, API Gateway, or sidecar |
| **PDP** – Policy Decision Point | Evaluating policies based on subject, action, resource, and context; returning the decision and required metadata | Authorization service or policy engine |
| **PAP** – Policy Administration Point | Managing, reviewing, versioning, approving, and distributing policies | Policy-as-code repository, review/CI pipeline, and deployment |
| **PIP** – Policy Information Point | Providing attributes to PDP/PEP from authoritative sources | HR service, role/group store, resource metadata, account status |

The PEP must not turn a "valid account" signal into arbitrary permissions. The PDP answers **whether access is allowed**, while the PEP **ensures the system obeys the answer**. The PAP and PIP support these two components, but do not replace the PEP's role in blocking access.

### 2.1. Standard Processing Flow

```mermaid
sequenceDiagram
    autonumber
    actor U as User An
    participant API as invoices-api / PEP
    participant R as Invoice metadata store
    participant PDP as Authorization PDP
    participant PIP as PIP / trusted attributes
    participant DB as Invoice DB
    U->>API: GET /invoices/INV-102 + access token
    API->>API: Verify token, extract principal
    API->>R: Fetch INV-102 metadata in a controlled manner
    R-->>API: tenant=alpha, status=locked
    API->>PDP: subject, invoice.read, resource, context
    PDP->>PIP: Look up additional attributes as needed
    PIP-->>PDP: Trusted role or state
    PDP-->>API: Permit / Deny + obligations
    alt Permit and all obligations enforced
        API->>DB: Read with permission/tenant constraints
        DB-->>API: Permitted data
        API-->>U: 200 OK
    else Deny, error, or unable to enforce obligations
        API-->>U: 403 or appropriate error
    end
```

Here, the service fetches only the **minimal metadata** needed for the permission check; sensitive invoice data is returned to the caller only after a valid decision. Another system might let the PDP query the PIP directly or combine PDP/PIP into the same service. What is mandatory is **trusted attributes**, **context-accurate decisions**, and **a PEP blocking operations when unauthorized**.

> A diagram showing the Gateway validating tokens only describes **entry-point authentication**. If internal services expose other endpoints, message consumers, or direct data APIs, each path still requires appropriate enforcement.

## 3. Decision Contract: subject, action, resource, context

The PEP sends the PDP the minimal data needed to evaluate, for example:

```json
{
  "subject": {
    "id": "user:an",
    "tenantId": "alpha",
    "roles": ["accountant"]
  },
  "action": "invoice.read",
  "resource": {
    "type": "invoice",
    "id": "INV-102",
    "tenantId": "alpha",
    "status": "locked"
  },
  "context": {
    "requestTime": "2026-12-03T03:00:00Z",
    "authenticationLevel": "mfa",
    "requestingService": "invoices-api"
  }
}
```

This is an **illustrative internal contract**, not a mandatory format of any specific standard. Fields must be verified before the PDP trusts them:

- **Subject**: `id`, tenant, and roles obtained from a verified token/session or an authoritative entitlement store; roles in request JSON are untrusted.
- **Action**: explicit business identifier, such as `invoice.read`, `invoice.update`, `invoice.approve`. Do not collapse operations with differing risk levels into `invoice.access`.
- **Resource**: id, tenant, owner, status, data classification, etc. fetched from a trusted resource store and bound to the **exact resource** being acted upon.
- **Context**: server time, MFA verification, workload identity, location, or device posture if the policy truly requires it and the data is verifiable. Do not rely on client-supplied IP addresses or headers as independent proof.

The PDP must have a way to know the **authenticity of its inputs**, not merely that the request JSON has all fields populated. If PEP and PDP communicate over the network, authenticate calling services, protect the transport channel, restrict which services may query or act on behalf of which subjects, and validate inputs to prevent abuse. A PDP accepting arbitrary roles from any caller will make decisions that are logically consistent with *forged data*, becoming a vulnerability.

### 3.1. Return Payload and Semantics

An illustrative contract:

```json
{
  "effect": "Permit",
  "policyVersion": "invoice-policy-v12",
  "decisionId": "dec-8c2f",
  "obligations": [
    { "type": "restrictTenant", "tenantId": "alpha" },
    { "type": "audit", "category": "financial-data-read" }
  ]
}
```

**Obligations** are actions the PEP **must** carry out to be allowed to proceed, such as filtering by tenant or writing mandatory audit logs. If the PEP does not understand or cannot fulfill an obligation, it must deny executing the operation. Optional *advice* may be non-mandatory if the contract specifies so; never downgrade obligations into advice.

Some policy engines distinguish four result types:

| Result | Meaning | How PEP Should Handle |
|---|---|---|
| **Permit** | Active policy allows the action in the evaluated context | Proceed **only if** all mandatory constraints/obligations are applied |
| **Deny** | Policy actively denies access | Stop |
| **NotApplicable** | No policy applies to the request | Stop under deny-by-default |
| **Indeterminate** | Unable to decide due to data/policy/evaluation error | Stop; return a safe error and emit appropriate operational signals |

Naming and result sets vary by tool; if an engine returns only booleans, the contract must specify how indeterminate cases are represented. **Never infer "no Deny means Permit."**

## 4. Writing Correct Policies Without Over-Privilege

RBAC (*Role-Based Access Control*) uses roles; ABAC (*Attribute-Based Access Control*) combines attributes; ReBAC (*Relationship-Based Access Control*) relies on relationships between subject and resource. A PDP can combine all three. Choose the model suited to the permission structure instead of forcing every case into static roles.

For the invoice example, policy can be expressed in pseudocode:

```text
ALLOW invoice.read IF
  subject.tenantId == resource.tenantId
  AND subject.active == true
  AND (subject.roles contains "accountant"
       OR resource.ownerId == subject.id)

ALLOW invoice.update IF
  subject.tenantId == resource.tenantId
  AND subject.active == true
  AND subject.roles contains "accountant"
  AND resource.status == "draft"

DEFAULT DENY
```

This is an *illustrative policy*, not the syntax of a specific policy engine. In practice, read and update permissions must map consistently to routes, HTTP methods, and business actions: for example, `POST /invoices/INV-102/approve` requires a separate `invoice.approve` permission, and must not inherit `invoice.update` merely because it targets the same resource.

Policy design principles:

1. **Default deny**: if no rule matches, a required attribute is missing, or the outcome is indeterminate, do not grant access.
2. **Explicit deny precedence by defined rules**: when allow and deny policies conflict, use a documented and tested decision-combining strategy (typically *deny overrides* for sensitive protection rules). Do not rely accidentally on policy load order.
3. **Least privilege**: separate read, edit, delete, export, and approve; restrict tenant, owner, state, and data scope.
4. **Separation of duties when needed**: for example, the invoice creator cannot also approve high-value invoices they created.
5. **Consistency across multiple PEPs**: the same subject, action, resource, context, policy version, and attribute snapshot must yield consistent decisions. Any divergence must have a predefined rationale.

### 4.1. Where to Place PEPs

| PEP Location | Protects Well | Limitations |
|---|---|---|
| API Gateway | Blocks external requests, enforces coarse checks, rate limits, or token requirements | Usually lacks resource state; does not cover all internal paths |
| Middleware/application layer | Understands business actions, subjects, and resources; easy to attach policy to use cases | Must ensure every endpoint and handler traverses this mechanism |
| Service mesh/sidecar | Authenticates services, blocks connections, enforces network permissions | Difficult to replace per-invoice, row-level, or business-relationship checks |
| Data layer (row-level security, query constraints) | Defense in depth by tenant and data row | Requires passing verified context properly; does not replace all business logic |
| Worker or message consumer | Protects background tasks and queue-driven operations | Cannot blindly trust that the upstream publisher already checked permissions |

A sound design typically features **multiple PEP layers by responsibility**. The Gateway blocks bad tokens and external access; the resource-owning service evaluates business permissions; the data layer can enforce additional tenant restrictions. Layers reinforce a shared goal rather than assuming one layer replaces the rest.

## 5. Implementation Pattern: PEP Queries PDP Before Using Resources

The TypeScript pseudocode below focuses on **check ordering**; authentication and lookup functions must be implemented using trusted libraries/mechanisms in a real system.

```typescript
async function getInvoice(request) {
  // Subject data comes from a verified access token/session.
  const principal = await requireVerifiedPrincipal(request);

  // Fetch only minimal metadata required for authorization.
  const metadata = await invoiceStore.getMetadata(request.params.id);
  if (!metadata) return http404();

  const input = {
    subject: {
      id: principal.userId,
      tenantId: principal.tenantId,
      roles: principal.roles,
      active: principal.active
    },
    action: "invoice.read",
    resource: {
      type: "invoice",
      id: metadata.id,
      tenantId: metadata.tenantId,
      ownerId: metadata.ownerId,
      status: metadata.status
    },
    context: {
      requestTime: trustedClock.now(),
      requestingService: verifiedWorkloadIdentity(request)
    }
  };

  const decision = await authorizationPdp.evaluate(input);
  if (decision.effect !== "Permit") {
    auditDeniedDecision(principal, metadata.id, decision);
    return http403();
  }

  // Proceed only if the PEP understands and can apply all obligations.
  const constraints = enforceMandatoryObligations(decision.obligations, input);
  if (!constraints.valid) return http403();

  // Ensure tenant is enforced in the data query itself.
  const invoice = await invoiceStore.getAuthorized({
    id: metadata.id,
    tenantId: principal.tenantId,
    constraints: constraints.queryFilter
  });
  if (!invoice) return http404();

  auditAllowedDecision(principal, invoice.id, decision);
  return http200(invoice);
}
```

This is a sketch, **not directly runnable**. Specific designs are required for error responses when the PDP is unavailable, securing the PDP connection, validating response schemas, limiting sensitive data in logs, and preventing resource changes between check and read. `enforceMandatoryObligations` must **reject** unsupported obligations; never silently ignore them.

Another approach places the PDP close to the service as a library/sidecar receiving distributed policies and managed local attributes. Whether the PDP runs in-process or over the network, **the PEP must still block actions at the point of effect**.

## 6. Consistency and Data Freshness

Authorization is a **conditional decision at a point in time**. A user may have just had a role removed, an invoice may have moved from `draft` to `locked`, or an employee may have lost tenant access. If the PDP decides from stale attributes, the PEP may allow an operation that is now forbidden.

### 6.1. TOCTOU Risk

*Time-of-check to time-of-use (TOCTOU)* occurs when conditions used to check permissions change before the system acts:

1. PEP reads invoice `INV-102` in `draft` state.
2. PDP permits `invoice.update`.
3. Another service locks the invoice.
4. PEP writes the update based on the stale decision.

For sensitive state changes, handle via transactions and **atomic conditional updates** based on version/state, or recheck permissions within an appropriate transaction scope. Conceptual example:

```sql
UPDATE invoices
SET amount = :new_amount, version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant
  AND status = 'draft'
  AND version = :checked_version;
```

If zero rows are updated, the condition no longer holds: the system must reject or require re-reading and re-evaluating. This SQL only expresses resource constraints; **it does not replace user authorization decisions**.

### 6.2. Caching Decisions and Attributes

Caching can reduce latency but increases the risk of honoring revoked permissions. If a decision depends on `subject`, `action`, `resource`, `tenant`, `context`, and `policyVersion`, then cache keys and invalidation mechanisms must reflect those meaningful components.

Considerations:

- Never cache a `Permit` result solely by `resource.id` if two users or two tenants have different rights.
- Never use an overly long fixed TTL for permissions that may need urgent revocation; consider short TTLs, event-driven invalidation, or direct lookup for sensitive operations.
- Distinguish caching **decision outcomes** from caching **PIP attributes**: stale data in either layer can still produce the wrong outcome.
- If the cache misses or expires and the PDP cannot re-evaluate, apply fail-secure rules for the corresponding permission.
- Reuse decisions only for the *exact valid context*; do not share tokens/decisions across non-equivalent principals.

## 7. Availability, Latency, and Safe Error Handling

PDP deployment options carry different trade-offs:

| Approach | Advantages | Challenges to Solve |
|---|---|---|
| Centralized PDP over network | Easy to centralize policy, audit, and behavior changes | Latency, network/PDP dependency, inter-service access control |
| Sidecar/agent PDP | Lower call-path latency, policies evaluated near PEP | Policy sync, PIP data freshness, sidecar upgrades |
| Embedded library PDP | Fast evaluation, no network calls for local rules | Policy/engine versions can diverge across applications |
| Hybrid model | Unified policy, controlled local evaluation and dynamic data | More complex cache governance, consistency, and availability |

When the PDP times out, returns an error, gives an ambiguous result, or the PIP lacks a required attribute, the PEP **must not default to Permit**. *Fail-closed* design means **do not execute unauthorized actions**, though the HTTP response returned to the caller should reflect the cause: infrastructure errors may be `503 Service Unavailable`, missing/invalid tokens `401 Unauthorized`, and insufficient permissions `403 Forbidden`. Do not turn a PDP outage into "user forbidden" if the root cause is infrastructure, as that hampers diagnostics.

For services that must remain operational when the central PDP is disconnected, consider **verified policy snapshots**, very short-lived caches, or minimal permissions for low-risk tasks; duration and recovery policies must be pre-approved by risk. Never implement "if PDP fails, let it through." Configure sensible timeouts, monitor error rates and latency, and tag the active policy version.

## 8. Audit, Policy Change Control, and Incident Investigation

The PDP and PEP produce two distinct types of events:

- **Decision:** what was requested, which policy version, what result, and why denied at a disclosable level.
- **Enforcement:** which PEP actually blocked/allowed, which obligations were applied, and whether the business operation completed.

Do not log access tokens, session cookies, raw invoice data, or full sensitive attributes. A sound audit record may include `decisionId`, `policyVersion`, subject ID, workload ID, action, resource ID, tenant ID, effect, enforcement outcome, and `traceId`. Restrict log read access and retention duration.

The PAP should govern policy changes like security-sensitive source code:

1. Policies have clear owners, reviewers, and versions.
2. Rules undergo syntax validation and tests for both **allowed** and **denied** cases, especially cross-tenant and high-privilege scenarios.
3. New policies are compared against test request suites (*shadow evaluation* or simulation) to detect unexpected drift. Shadow results **must not** grant permissions to real requests.
4. Rollouts are observable, support reverting to a known safe policy, and notify accountable teams.
5. During incidents, teams can trace the policy version behind a decision and PIP attribute state at check time, within data protection bounds.

## 9. Design Flaws to Catch in Review

| Flawed Design | Why Dangerous | Remediation |
|---|---|---|
| Gateway checks token, backend service defaults to allow | Internal endpoints or message consumers can bypass Gateway | Place PEPs at business action boundaries plus defense-in-depth layers |
| PEP forwards `role=admin` from request body | Attacker can self-assert roles | Use verified principals/attributes from trusted sources |
| PDP permits reads by role without checking record's tenant | Cross-tenant reading | Pass trusted resource metadata; enforce tenant match in policy and query |
| PDP returns `Permit`, but PEP ignores `restrictTenant` | Decision is only valid if obligations are enforced | PEP validates and enforces obligations; deny if unable |
| `NotApplicable` treated as `Permit` | New resources lacking policies become public | Default deny with coverage tests |
| `Permit` cached by generic URL | Another user inherits previous subject's permission | Key by authorization context and implement invalidation |
| Invoice changes state after PDP check | Decision applied to modified record | Atomic/version check or re-evaluation |
| Policies deployed manually per service | Versions and permission semantics diverge | PAP, versioning, testing, and controlled deployment |
| PDP fails, so PEP "skips check and proceeds" | Authz service outage becomes a backdoor | Do not execute operations without a valid decision |

## 10. Practical Exercise: Designing Report Export Authorization

**Context:** An API exposes `POST /reports/export`. An employee may only export data belonging to their own tenant, requires MFA for "sensitive" reports, is subject to a row limit, and must generate an audit entry. Reports may be generated asynchronously by a worker.

**Design Requirements:**

1. Identify the PEP at the job-creation API and the PEP at the executing worker; describe who is allowed to access the output file after creation.
2. Define PDP inputs: subject, action `report.export`, tenant scope, data classification, MFA status, row limit, and timestamp.
3. Design a Permit result with obligations for tenant restriction, row limit, audit logging, and export file expiration.
4. State how the worker authenticates via workload identity; specify whether permissions are "locked in" at job creation or re-checked at execution, especially if the account loses permissions.
5. Describe behavior when the PDP times out, source metadata is missing, or the PEP cannot enforce the tenant limit.

A sound solution: the API authenticates the user and checks job-creation permission; stores **verified context along with job constraints**, without copying the user's access token into the queue. The worker has its own identity and re-checks permissions or uses a policy-permitted scoped, time-bound job delegation. Permission to create a job does not implicitly waive checks at data retrieval and output download time.

### Minimum Test Suite

| Test Case | Input | Expected Outcome |
|---|---|---|
| Valid | Tenant A employee, report A, right scope | Permit with obligations; PEP enforces |
| Cross-tenant | Employee A requests report B | Deny |
| Missing MFA | Sensitive report, principal without MFA | Deny or require step-up authentication per protocol |
| Forged header | Client sends `X-Role: admin` | Does not elevate privileges |
| Missing policy | Undefined action | NotApplicable or Deny → PEP denies |
| Missing PIP data | Unable to read report classification | Execution disallowed |
| Unenforceable obligation | PEP cannot enforce tenant/row limit | Report not generated |
| Wrong cache context | User A's Permit attempted for user B | Prevented |
| PDP unavailable | Timeout before evaluation | No unauthorized new job created |
| Revocation while queued | User loses rights before worker runs | Handled per defined and tested execution-time permission policy |

### Pre-Production Checklist

- [ ] Every sensitive action/resource has a non-bypassable PEP.
- [ ] PEP and PDP responsibilities are clearly separated; PIP supplies trusted attributes.
- [ ] Policies use deny-by-default and a tested conflict-resolution strategy.
- [ ] Subject, action, resource, and context have explicit schemas and tenant/resource bindings.
- [ ] PEPs enforce all mandatory obligations and reject error/indeterminate results.
- [ ] Write operations guard against state changes between check and execution.
- [ ] Caches have TTLs, complete keys, invalidation plans, and freshness controls.
- [ ] Policy versioning, decision/enforcement auditing, and authz tests covering denied cases exist.
- [ ] Safe degradation strategy exists when the PDP or PIP is unavailable.

## Key Takeaways

**The PDP decides; the PEP enforces.** For authorization to be effective, decision inputs must be authenticated, permissions checked against specific resources, all critical access paths intercepted, and execution halted whenever a valid permit decision is absent. The PAP governs policy changes; the PIP supplies trusted attributes; service- and data-layer controls prevent bypasses. This is how **least privilege, secure defaults, and defense in depth** are translated into testable, auditable checkpoints before deployment.
