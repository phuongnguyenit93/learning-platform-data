# Central policy service: centralized authorization policy service in Microservices

A SaaS application splits into three microservices: **Document Service** manages documents, **Billing Service** manages invoices, and **Export Service** generates reports. Each service writes its own role and tenant logic, yet the rules gradually diverge: Billing rejects users outside the tenant, Document checks only global roles, and Export assumes being logged in suffices. The same user might be denied viewing a document via one API while still downloading its PDF through another service.

A common proposal is moving all authorization into a **Central policy service**. This helps unify decision-making, policy governance, and auditing, yet it is only secure if every microservice **enforces** decisions at the exact resource boundary. **A centralized PDP cannot automatically block an endpoint that forgets to call the PDP**, and **an API Gateway authenticating tokens does not replace object-level authorization** at the resource service.

**Core idea:** A system can centralize policy management and decision-making (**PAP/PDP**), while Policy Enforcement Points (**PEPs**) remain distributed across APIs, domain services, workers, and data layers. Every decision must bind **subject – action – resource – context**, verified tenant, authoritative attribute sources, version/freshness, and obligations. Whenever a valid **Permit** cannot be proven, the service must **not disclose data or execute side effects**.

This lesson belongs to the **Microservices** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its content supports mastering authorization distinct from authentication, practicing RBAC/ABAC, object and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

## 1. Learning objectives

After this lesson, you can:

1. Explain a **central policy service** and distinguish PAP, PDP, PIP, and PEP in microservices.
2. Distinguish **centralized policy management**, **centralized policy decision**, and **distributed enforcement**, and explain when to use a remote PDP, sidecar, or local library.
3. Design the **subject – action – resource – context** contract with actor, workload, verified tenant, object/version, purpose, policy version, and freshness.
4. Distinguish caller service authentication from business authorization of end users, workloads, delegation, or impersonation.
5. Design standard call paths through Gateway → resource service PEP → PDP/PIP → tenant-scoped repository → side effects/audit.
6. Handle the four states **Permit, Deny, NotApplicable, Indeterminate**, default deny, explicit Deny, and mandatory obligations.
7. Design policy distribution, policy-as-code, approval/SoD, versioning, rollout, rollback, and version drift detection.
8. Analyze latency, high availability, batching, caching, invalidation, revocation, and constraints when the PDP is unavailable.
9. Prevent BOLA/BFLA, cross-tenant access, field leakage, confused deputy, TOCTOU, and PEP bypasses via workers/GraphQL/gRPC.
10. Build logging, auditing, metrics, threat models, and cross-service test suites proving **Deny produces zero side effects**.

## 2. What is a central policy service?

A **central policy service** is a centralized component or suite of components providing an **interface to manage, distribute, and/or evaluate authorization policies**. A typical implementation features a PDP service receiving requests, fetching attributes via PIPs, loading policies governed by the PAP, and returning decisions with obligations to calling PEPs.

Concepts not to confuse:

| Concept | Responsibility | Example | Cannot do on its own |
|---|---|---|---|
| **PAP – Policy Administration Point** | Author, review, publish, version policies | Rule editor, GitOps policy repo | Stop an API from forgetting to call a guard |
| **PDP – Policy Decision Point** | Evaluate permissions on inputs | Remote authorization service | Stop a DB write in another service |
| **PIP – Policy Information Point** | Supply trusted attributes | IAM, membership, ACL, resource metadata | Decide Permit without policies |
| **PEP – Policy Enforcement Point** | Call PDP and enforce decision | Guards in Document Service, workers, Gateway | Guess rules from role names when policies exist |
| **Policy distribution** | Deliver right-versioned rules/bundles | Signed policy bundles, config rollouts | Guarantee every caller invoked the guard |
| **Audit/telemetry** | Record decisions and outcomes, detect drift | Structured audits, traces, metrics | Replace execution-time authorization |

### 2.1. Centralizing policy does not mean one place blocks every request

The gateway can verify JWTs, check coarse scopes, and rate-limit. Yet to know which project a document belongs to, who owns it, whether its status is approved, or which fields are restricted, the resource service typically holds the authoritative source data. The PEP at **Document Service** must decide on the actual object; **Export Service** must also check separate export/row/field actions.

### 2.2. What should be unified

- Catalog of **canonical actions** and resource types.
- Policy combination rules, default deny, and explicit deny precedence.
- Request/decision schemas, obligations, and error contracts.
- Rules for fetching trusted attributes and freshness/versioning.
- Policy lifecycle, approvals, auditing, and rollback.
- Cross-language/cross-service policy testing.

### 2.3. What still must execute at each service

- Reading tenant-scoped resource metadata from the database.
- Checking object ownership, project membership, and state.
- Applying field projections or conditional writes.
- Constraining queries, exports, signed URLs, batches, and workers.
- Preventing state changes between check and commit.
- Ensuring no route/consumer bypasses the domain PEP.

**Centralize the meaning of permissions, not all data and side effects into a single server.**

## 3. Running example: multiple services, two tenants

Suppose we have a contracts and invoicing system:

| Component | Function | Authoritative data |
|---|---|---|
| **Gateway/BFF** | AuthN, routing, coarse policy | Authenticated tokens/sessions |
| **Document Service** | Document read/update/share | Document, project, owner, classification |
| **Billing Service** | Invoice approve/pay | Invoice, amount, status, SoD |
| **Export Service** | Generate/download ZIP/CSV | Export jobs, output files, row/field scope |
| **Identity/Tenant Service** | Membership, actor/workload status | Users, tenant role assignments, delegations |
| **Central PDP** | Policy decision API | Published policies + verified attributes |
| **PAP/Policy Store** | Policy lifecycle | Bundles, approvals, versions |
| **Audit Service** | Evidence/monitoring | Decision/outcome events |

Fixtures:

| Resource | Tenant | Project | Owner | Status |
|---|---|---|---|---|
| **D-101 Document** | T-ALPHA | P-10 | U-17 | draft |
| **D-102 Document** | T-ALPHA | P-20 | U-29 | approved |
| **D-201 Document** | T-BETA | P-90 | U-70 | draft |
| **I-101 Invoice** | T-ALPHA | P-10 | U-29 | pending |
| **I-201 Invoice** | T-BETA | P-90 | U-70 | pending |

Principals:

| Principal | Identity | Scope |
|---|---|---|
| **U-17 / An** | Human, ProjectEditor | T-ALPHA/P-10 |
| **U-29 / Bình** | Human, ProjectViewer | T-ALPHA/P-20 |
| **U-34 / Chi** | Human, FinanceApprover | T-ALPHA/P-10 |
| **U-70 / Dũng** | Human, ProjectEditor | T-BETA/P-90 |
| **W-DOC** | Document Service workload | Granted Document business operations |
| **W-EXPORT** | Export worker workload | Delegated export jobs and valid scope |

Assumed policies:

1. **`document:read`** requires matching tenant membership and object/project rights or share ACL, applying field masking by classification.
2. **`document:update:title`** is only for valid roles/scopes while the document is `draft` and version unchanged; forbids changing `ownerId`/`classification` via `update:title`.
3. **`invoice:approve`** requires `FinanceApprover` in the right tenant/project, approval limit/SoD, and `pending` invoice.
4. **`document:export`** differs from **`document:list`/`read`**, checking collection visibility, rows/fields, and output download.
5. An mTLS-authenticated workload is not allowed by default to perform actions on behalf of arbitrary users.
6. With no matching rule or PDP/PIP unavailable, **do not execute**.

### 3.1. One endpoint spanning multiple services

~~~text
User U-17 -> Gateway -> Document Service -> Central PDP
                             |                  |
                             |                  +--> PIP: IAM, membership, ACL
                             +--> DB scoped resource metadata
                             +--> Domain side effect / DTO
                             +--> audit/outbox
~~~

If another GraphQL resolver calls Document Repository directly, the central PDP **cannot rescue that bypass path**. Coverage controls must encompass every entry point.

## 4. Threat model: what problems does a central policy service solve?

| Threat | Failure mechanism | Control |
|---|---|---|
| Policy drift | Each service interprets roles differently | Canonical policy/decision contract |
| BFLA | Service omits action permission checks | PEP at domain functions |
| BOLA/IDOR | User swaps out-of-scope `resourceId` | Resource metadata + object policy |
| Cross-tenant | Trusting `tenantId` from path/header | Verified tenant, resource tenant match |
| Confused deputy | All-powerful service acts for under-privileged actor | Workload + origin actor/delegation policy |
| Field exposure | PDP allows read, service returns full entity | Mandatory projection/obligation |
| Stale policy | PEP uses v10 while Deny v11 is published | Policy version floor, invalidation |
| Stale attributes | Role/owner changed while old cache Permits | Freshness/version fences |
| PDP outage | Catching exceptions and allowing all | Fail closed, safe fallback per contract |
| TOCTOU | Resource changes owner/status after decision | Conditional writes, transactions/rechecks |
| Missing PEP | Worker/GraphQL/CLI skips guard | Shared domain path + architecture tests |
| Policy tampering | Unauthorized user publishes allow rules | PAP approvals, SoD, audits |
| Unauthorized decision API | Caller spoofs context/tenant to query PDP | PDP client AuthN/authz, trusted inputs |
| Privacy leakage | PDP/logs see PII/tokens or multi-tenant traces | Data minimization, tenant-scoped audits |
| Response cache leak | A's decision or DTO served to B | Key/invalidation across full context |

**Centralizing policy reduces inconsistency; it does not replace checks where resources are used.**

### 4.1. Pay special attention to PDP input integrity

A PDP evaluates very accurately on fake inputs. If Document Service sends **`resourceTenant=T-ALPHA`** declared by a client while the real document belongs to T-BETA, the PDP may mistakenly Permit. Load resources strictly from the real tenant at the source of truth; authenticate trusted caller services and bind resource metadata to the request.

### 4.2. Token signatures do not create object permissions

A valid JWT proves credentials by issuer/audience/expiry; it does not grant users every action. An mTLS service token proves W-DOC is calling the PDP, not that U-17 may delete D-201. AuthN and AuthZ are two distinct steps.

## 5. Standard decision flow in Microservices

~~~mermaid
flowchart TD
  U["End user / workload"] --> G["Gateway: verify authn, coarse checks"]
  G --> S["Resource service PEP"]
  S --> T["Resolve verified tenant"]
  T --> M["Load authoritative resource metadata"]
  M --> R["Build normalized decision request"]
  R --> P["Central PDP"]
  PAP["PAP: published policy versions"] --> P
  PIP["PIP: membership / ACL / owner / attributes"] --> P
  P --> D{"Effect + obligations valid?"}
  D -- "Deny / NotApplicable / Indeterminate" --> STOP["Block; no side effect/data"]
  D -- "Permit valid" --> O["PEP enforce obligations and scoped operation"]
  O --> AUD["Commit + audit/outbox"]
~~~

Flow:

1. Gateway verifies initial token/session/mTLS, audience/issuer, and blocks credential injection.
2. Resource service verifies **transport caller**, end-user/delegation provenance, and tenant selection against membership/permissions.
3. Service fetches **authoritative object metadata** within the exact tenant, distrusting client-supplied owner/ACL/status.
4. PEP normalizes **actor, action, resource, context**; attaches tenant/version and `requestId`.
5. PDP authenticates the decision API caller, evaluates policies from valid bundles and trusted attributes.
6. PDP returns effect, `decisionId`, `policyVersion`, obligations, and validity/freshness metadata per contract.
7. PEP ensures the decision binds exact subject/action/resource/tenant, remains valid, and obligations can be enforced.
8. Domain operation uses tenant-scoped SQL, field allowlists, and conditional write/version fences.
9. Audits record **decision** and true **enforcement outcome**; never treat Permit as commit.

### 5.1. An authorization decision is not a transaction

Between PDP Permit and DB `UPDATE`, owner/status/tenant membership can change. A remote policy service does not automatically lock every database. You need transactions, conditional updates, resource/version fences, and consistency contracts for IAM/PIPs. **Never claim a remote PDP guarantees cross-service atomicity.**

### 5.2. No Permit ⇒ no effect

- Explicit Deny ⇒ block.
- NotApplicable ⇒ default deny.
- Indeterminate/timeout ⇒ block or safe retry.
- Permit with unrecognized/unenforceable obligation ⇒ block.
- Permit for a different resource/tenant/action ⇒ block.
- Expired decision/attributes ⇒ block or re-evaluate.
- Conditional update detects changed version/status ⇒ do not commit.

## 6. How do PAP, PDP, PIP, and PEP work together?

### 6.1. PAP – Policy Administration Point

The PAP is where policies are proposed, reviewed, tested, signed/published/rolled back, with owners and approval workflows. The PAP may store policies in Git or a database with versioning, auditing, and a dedicated **`policy:publish`** role. The PAP does not have to live in the PDP process, and runtime services should not arbitrarily modify policies.

### 6.2. PDP – Policy Decision Point

The PDP accepts inputs matching a defined schema and returns **Permit, Deny, NotApplicable, Indeterminate** along with obligations. Policy combination, explicit deny precedence, timeouts, input trust, and versioning must be governed. A service can deploy multiple PDP replicas or embedded PDPs sharing the same policy semantics.

### 6.3. PIP – Policy Information Point

The PIP fetches attributes from Identity Service, tenant memberships, project ACLs, ownership, resource status, device trust, and approval records. The PIP needs authoritative sources and freshness contracts. If mandatory attributes cannot be read, never assign broad roles/Permits just to preserve functionality.

### 6.4. PEP – Policy Enforcement Point

PEPs sit at the Gateway, resource services, GraphQL resolvers, gRPC methods, workers, or data-access boundaries. PEPs must intercept **before side effects/data release**, verify decision context, apply obligations, and map errors safely—not merely log decisions.

### 6.5. Who is responsible for trusted resource attributes?

Depending on architecture, the resource service fetches metadata and passes it to the PDP, or the PDP queries the PIP directly. If the service supplies metadata, the PDP must trust that service's identity and source while preventing clients from altering owner/status. If the PDP calls resource PIPs directly, avoid call cycles, fan-out latency, overly broad privileges, and cross-domain data leaks.

## 7. Decision contract: Subject – Action – Resource – Context

A sample request after the resource service has verified identity/tenant/resource:

~~~json
{
  "requestId": "REQ-901",
  "subject": {
    "originActorId": "U-17",
    "principalType": "human",
    "effectiveSubjectId": "U-17",
    "authenticatedAt": "2026-12-01T08:58:00Z"
  },
  "caller": {
    "workloadId": "W-DOC",
    "audience": "central-pdp"
  },
  "action": "document:update:title",
  "resource": {
    "type": "Document",
    "id": "D-101",
    "tenantId": "T-ALPHA",
    "projectId": "P-10",
    "status": "draft",
    "version": 7
  },
  "context": {
    "verifiedTenantId": "T-ALPHA",
    "purpose": "edit_document",
    "membershipVersion": 4,
    "minimumPolicyVersion": "v13"
  }
}
~~~

A sample response:

~~~json
{
  "effect": "Permit",
  "decisionId": "DEC-901",
  "policyVersion": "v13",
  "boundRequestId": "REQ-901",
  "resourceVersion": 7,
  "reasonCode": "PROJECT_EDITOR_DRAFT",
  "validUntil": "2026-12-01T09:00:30Z",
  "obligations": {
    "allowedWriteFields": ["title"],
    "auditRequired": true
  }
}
~~~

### 7.1. Actions must be business-oriented, not just HTTP verbs

| Canonical action | Resource | Must not be inferred from |
|---|---|---|
| document:read | Document | Any HTTP GET |
| document:update:title | Document | Generic write |
| document:transfer_owner | Document + target actor | document:update |
| document:delete | Document | Generic ProjectEditor |
| document:list | DocumentCollection | Reading a single item |
| document:export | Collection + output | document:list |
| invoice:approve | Invoice | invoice:read |
| role:assign | RoleAssignment | Generic TenantAdmin |
| policy:publish | PolicyBundle | PDP client access |
| audit:read | AuditEvent | Admin debug |

**Standard action names** prevent service A from calling `write` while service B calls `edit` with different meanings. When adding a new action, never grant it automatically via wildcards unless the policy is explicitly reviewed.

### 7.2. Tenant context must not be taken verbatim from body

A URL **`/tenants/T-ALPHA/documents/D-201`** can be freely chosen by an actor. The resource service must verify the actor is permitted in T-ALPHA, then load the document within that tenant or use an authoritative mapping; never send **`tenantId=T-ALPHA`** to the PDP if document D-201 actually belongs to T-BETA.

### 7.3. Actor, workload, and delegation are not the same

- **Authenticated transport caller:** Workload W-DOC with mTLS/service credential.
- **Origin real actor:** U-17 is the initiator.
- **Effective subject:** User or service represented in OBO/delegation.
- **Tenant:** Verified T-ALPHA.
- **Target resource:** D-101 belonging to T-ALPHA.
- **Executor workload:** W-EXPORT if the job runs asynchronously.

The PDP needs appropriate policies for both **whether the workload may invoke this action** and **whether the actor/delegation has business permission**. Never treat an mTLS service certificate as permission to approve invoices across all tenants.

## 8. Four effects and policy combining algorithms

| Effect | Meaning | PEP behavior |
|---|---|---|
| **Permit** | Valid rule allows with sufficient context | Proceed only if obligations/version/freshness are valid |
| **Deny** | Policy forbids or condition fails | Block, no side effects |
| **NotApplicable** | No rule applies | Block by default |
| **Indeterminate** | Cannot reach a reliable conclusion | Block/no data disclosed, classify as outage |

### 8.1. Explicit Deny overrides broad Permit when specified by policy

For instance, an Admin role has a rule Permitting `document:read`, yet `restricted` classification or a suspended tenant carries an explicit Deny. The outcome depends on the **combining algorithm** defined by policy. Under deny-overrides, Deny wins; what matters is documenting rules clearly, keeping versions/tests consistent, and never taking Permit from one individual rule while ignoring combination.

### 8.2. Never return an ambiguous boolean

Returning a bare **`allowed: false`** makes it hard to distinguish an unauthorized user from a PDP timeout. Turning all errors into **`true`**, however, is extremely dangerous. Structured decisions should preserve effect, `reasonCode`, `policyVersion`, and correlation so the PEP can execute fail-safe handling, auditing, and operations.

### 8.3. HTTP errors do not map 1:1 to effects

- 401 when unauthenticated.
- 403 on policy Deny when existence concealment isn't needed.
- 404 when hiding non-existent/out-of-tenant resources per contract.
- 503 when PDP/PIP is unavailable.
- 409 on resource version/state conflict.

**Invariant:** Regardless of status code, without a valid Permit, create zero side effects. Never conclude an API is safe just because it returned 403 if the DB `UPDATE` already ran before the guard.

### 8.4. Decision obligations are a mandatory part of Permit

Obligations: **`allowedFields`**, **`maskFields`**, **`limitRows`**, **`requireStepUp`**, **`auditBeforeRelease`**, **`watermark`**, **`regionRestriction`**. If a PEP cannot understand or enforce an obligation, it must block. Optional **advice** should be separated from obligations so services don't skip mandatory conditions.

## 9. Deployment architectures for a central policy service

| Option | Advantages | Trade-offs | When appropriate |
|---|---|---|---|
| **Remote PDP service** | Single API semantics and centralized rollout | Network latency/availability, fan-out | Many services, frequent policy changes, governance needed |
| **PDP sidecar** | Decisions close to app, separate process | Sidecar upgrades/config, stale bundles | Low-latency, strong deployment platform |
| **Embedded policy library** | No network call per decision | SDK/bundle drift, per-service deploy | Monoliths/infrequently changing services, latency-sensitive |
| **Gateway-only policy** | Blocks coarse routes early | Lacks owner/ACL/object state, route bypasses | Only as an extra layer, never replaces domain PEPs |
| **Hybrid** | Central PAP, local/remote PDP, resource PEPs | Operational and consistency complexity | Microservices with varying latency/freshness needs |

There is no absolute choice. One can use a **centralized governed policy source**, local PDPs for common low-latency rules, remote PIPs for dynamic data, and PEPs at domain operations. You must define security behavior when local bundles go stale or remote PIPs become unavailable.

### 9.1. Is a central PDP a single point of failure?

If every microservice calls a single PDP cluster, that service becomes a critical dependency. Design load-balanced replicas, multi-zone redundancy, timeouts, bounded retries, bulkheads/circuit breakers, and SLOs. **Never solve outages with allow-all.**

### 9.2. How far can a local policy bundle operate offline?

If a policy bundle is signed and within its expiry/version floor, it can keep evaluating rules that don't need live attributes per contract. If a decision depends on live account disabling, membership revocation, or owner state while the PIP lacks fresh data, it must never self-Permit. Classify which policies can fail safely with offline evaluation.

### 9.3. Central policy service does not mean centralizing sensitive data

To reduce PII exposure and coupling, pass **opaque resource references** and minimal attributes, let domain PIPs supply verified conditions, or use signed attribute assertions with version/freshness. Never replicate the entire customer database into the PDP just to inspect `ownerId`.

### 9.4. Cyclic dependencies

If Billing Service calls the PDP, the PDP calls Billing Service to read `amount`, and Billing Service calls the PDP again to authorize that read, an infinite loop occurs. Define a **privileged PIP interface with workload identity, data minimization, and no cyclic re-entry into the business PDP**, or pass already-loaded authoritative metadata with source trust checks.

## 10. Boundaries and flows across Gateway, service, and PDP

~~~mermaid
sequenceDiagram
  participant U as User U-17
  participant G as Gateway / AuthN
  participant D as Document Service PEP
  participant M as Document DB / PIP
  participant P as Central PDP
  participant I as Identity PIP
  participant A as Audit/Outbox
  U->>G: PATCH D-101/title
  G->>G: Verify user token
  G->>D: Forward trusted identity channel
  D->>D: Verify peer and OBO claims
  D->>M: Lookup D-101 in verified T-ALPHA
  M-->>D: Owner, project, status, version
  D->>P: Authenticated decision request
  P->>I: Resolve membership / grant freshness
  I-->>P: Current scoped attributes
  P-->>D: Permit/deny + version + obligations
  alt Permit and obligations enforceable
    D->>M: Conditional UPDATE tenant/status/version
    M-->>D: Commit or conflict
    D->>A: Domain outcome and decision correlation
    D-->>U: Result
  else No valid Permit
    D->>A: Blocked/Indeterminate audit
    D-->>U: 403/404/503; no state change
  end
~~~

### 10.1. Identity forwarding requires trust

An **`X-User-ID: U-17`** header from the Gateway is untrustworthy if clients or other services can spoof it. Document Service must verify peer mTLS, signed identity assertions, token exchange with proper issuer/audience, or an equivalent trusted propagation mechanism. Never skip verification just because traffic flows over a private network.

### 10.2. Resource lookup may be an internal pre-authorization operation

To learn which project D-101 belongs to, a service may read internal metadata before calling the PDP. That lookup must never return metadata to the caller by itself. Scope the query by tenant immediately and protect PIP credentials/metadata access; if the resource is outside the tenant, avoid leaking owner/status in errors.

### 10.3. Protected responses differ from mutations

For reads, check object/field policy **before serialization**. For writes, check action/fields/conditions **before `UPDATE`** and use conditional writes. For exports, apply collection visibility before pagination/aggregation, and protect output files separately at download time.

## 11. TypeScript: data contract with a central PDP

A unified SDK reduces divergence where each service interprets effects, actions, and obligations differently. Yet TypeScript only helps at compile time; data received over the network must undergo runtime schema validation.

~~~ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Actor = {
  id: string;
  type: "human" | "workload";
  enabled: boolean;
  realHumanId?: string;
  effectiveSubjectId?: string;
  delegationId?: string;
};

type VerifiedTenant = {
  id: string;
  membershipVersion: number;
};

type ResourceRef = {
  kind: "Document" | "Invoice" | "DocumentCollection";
  id: string;
  tenantId: string;
  version: number;
  projectId?: string;
  status?: string;
};

type Action =
  | "document:read"
  | "document:update:title"
  | "document:transfer_owner"
  | "document:export"
  | "invoice:approve";

type DecisionRequest = {
  requestId: string;
  actor: Actor;
  callerWorkloadId: string;
  tenant: VerifiedTenant;
  action: Action;
  resource: ResourceRef;
  context: {
    purpose: string;
    nowMs: number;
    minimumPolicyVersion: string;
  };
};

type Obligation =
  | { type: "allowedFields"; fields: readonly string[] }
  | { type: "requireAudit"; eventType: string }
  | { type: "maxItems"; count: number };

type Decision = {
  effect: Effect;
  decisionId: string;
  boundRequestId: string;
  boundTenantId: string;
  boundAction: Action;
  boundResourceId: string;
  boundResourceVersion: number;
  policyVersion: string;
  reasonCode: string;
  validUntilMs?: number;
  obligations: readonly Obligation[];
};

interface PolicyClient {
  decide(request: DecisionRequest): Promise<Decision>;
}

class AuthorizationDenied extends Error {}
class AuthorizationUnavailable extends Error {}
class UnsupportedObligation extends Error {}

async function requirePermit(
  client: PolicyClient,
  request: DecisionRequest,
  supports: (obligation: Obligation) => boolean
): Promise<Decision> {
  if (!request.actor.enabled ||
      request.resource.tenantId !== request.tenant.id) {
    throw new AuthorizationDenied("CONTEXT_MISMATCH");
  }

  let decision: Decision;
  try {
    decision = await client.decide(request);
  } catch {
    throw new AuthorizationUnavailable("PDP_UNAVAILABLE");
  }

  // Validate schema/identity/trust of PDP response before this block.
  if (decision.boundRequestId !== request.requestId ||
      decision.boundTenantId !== request.tenant.id ||
      decision.boundAction !== request.action ||
      decision.boundResourceId !== request.resource.id ||
      decision.boundResourceVersion !== request.resource.version) {
    throw new AuthorizationUnavailable("DECISION_BINDING_MISMATCH");
  }

  if (decision.effect === "Deny" ||
      decision.effect === "NotApplicable") {
    throw new AuthorizationDenied(decision.reasonCode);
  }
  if (decision.effect !== "Permit") {
    throw new AuthorizationUnavailable(decision.reasonCode);
  }
  if (decision.validUntilMs !== undefined &&
      Date.now() >= decision.validUntilMs) {
    throw new AuthorizationUnavailable("DECISION_EXPIRED");
  }
  if (!policyVersionRegistry.isAccepted(
      decision.policyVersion, request.context.minimumPolicyVersion)) {
    throw new AuthorizationUnavailable("POLICY_STALE");
  }
  if (!decision.obligations.every(supports)) {
    throw new UnsupportedObligation("UNENFORCEABLE_OBLIGATION");
  }
  return decision;
}
~~~

**This is an academic skeleton, not a production authorization SDK**: production needs mTLS/service identity checks, issuer/audience, resource type, subject/delegation bindings, minimum version registry, deadlines, trusted clocks, schemas, and freshness. The **`supports`** function only indicates the PEP understands the obligation type; **the PEP must still execute** actual projection/masking/auditing before data release or commit.

### 11.1. Never use a fail-open boolean

~~~ts
// WRONG: PDP timeout automatically grants access.
async function canEdit(req: DecisionRequest): Promise<boolean> {
  try {
    return (await policyClient.decide(req)).effect === "Permit";
  } catch {
    return true;
  }
}
~~~

Never fall back to an arbitrary role check or **`allowAll=true`** when the PDP is down. The PEP returns unavailable/blocked per contract.

### 11.2. Never compare versions as strings

Lexical comparison of **`v9`** vs. **`v10`** can yield wrong answers. Use monotonic policy epochs/version registries or an authoritative accepted bundle set. Version checks must happen **before** acting on Permit.

### 11.3. Decisions must be bound to actor and resource

Example request ID and resource ID are only part of binding. Production also needs binding to actor/workload, resource type, tenant, action, policy dependencies, required fields/variants, and timeframe. A response swapped between two requests cannot serve as a capability.

## 12. Domain PEP: every adapter must share the business action

One way to structure this:

~~~text
REST handler ------------+
GraphQL resolver --------+
gRPC method -------------+--> DocumentCommands.updateTitle(ctx, cmd)
Queue consumer ----------+                |
CLI/admin (authorized) --+                +--> PEP / central PDP
                                          +--> tenant-scoped repository
                                          +--> transaction + audit/outbox
~~~

Do not let GraphQL/workers call **`repo.updateById`** directly while REST applies policy. Package boundaries, code owners, architectural tests, and database least privilege help stop bypasses.

### 12.1. Domain command code

~~~ts
type TrustedContext = {
  actor: Actor;
  tenant: VerifiedTenant;
  callerWorkloadId: string;
  requestId: string;
};

async function updateDocumentTitle(
  ctx: TrustedContext,
  command: { documentId: string; title: string; expectedVersion: number }
) {
  const meta = await documentRepo.findMetadataWithinTenant(
    ctx.tenant.id, command.documentId
  );
  if (!meta) throw new NotFoundError();
  if (meta.version !== command.expectedVersion) {
    throw new ConflictError("STALE_VERSION");
  }

  const decision = await requirePermit(
    policyClient,
    {
      actor: ctx.actor,
      tenant: ctx.tenant,
      callerWorkloadId: ctx.callerWorkloadId,
      requestId: ctx.requestId,
      action: "document:update:title",
      resource: {
        kind: "Document",
        id: meta.id,
        tenantId: meta.tenantId,
        projectId: meta.projectId,
        status: meta.status,
        version: meta.version
      },
      context: {
        purpose: "edit_title",
        nowMs: Date.now(),
        minimumPolicyVersion: "v13"
      }
    },
    o => o.type === "allowedFields" || o.type === "requireAudit"
  );

  for (const o of decision.obligations) {
    if (o.type === "allowedFields" && !o.fields.includes("title")) {
      throw new AuthorizationDenied("TITLE_FIELD_NOT_ALLOWED");
    }
    if (o.type === "requireAudit" &&
        !domainAudit.supportsAtomicOutbox()) {
      throw new AuthorizationUnavailable("AUDIT_REQUIRED");
    }
  }

  return documentRepo.transaction(async tx => {
    const updated = await tx.updateTitleIfCurrent({
      tenantId: ctx.tenant.id,
      documentId: meta.id,
      expectedVersion: meta.version,
      requiredStatus: "draft",
      newTitle: command.title
    });
    if (!updated) throw new ConflictError("STATE_CHANGED");

    await domainAudit.recordWithinTransaction(tx, {
      actorId: ctx.actor.id,
      tenantId: ctx.tenant.id,
      resourceId: meta.id,
      action: "document:update:title",
      decisionId: decision.decisionId,
      policyVersion: decision.policyVersion,
      outcome: "COMMITTED"
    });
    return updated;
  });
}
~~~

Limitations of the example: **`updateTitleIfCurrent`** must actually enforce tenant/status/version rather than merely accepting parameters; **`tenant`** and **`actor`** must come from trusted context factories; full **decision binding**/policy freshness is added in production. If an IAM role is revoked between check and commit, a consistency/revalidation contract is required because a SQL transaction does not lock IAM in another service.

### 12.2. Reading resources also requires guards

Never fetch a full entity and return it verbatim when a read action only permits certain fields. The PDP can return `allowedFields`; serializers/GraphQL resolvers/queries must enforce them. A `document:read` Permit is not `document:export`, and does not imply access to attachments, counts, or sensitive fields.

### 12.3. HTTP 403 does not prove safety

If `UPDATE` executed before the guard or ran in another callback/worker, HTTP 403 still leaves unauthorized side effects. Tests must inspect DB, queues, files, and audits after Deny.

## 13. The central policy service's own API must also be protected

A PDP endpoint can serve as a **probing oracle for permissions, roles, and resources** if callers can freely pick actor/tenant/resource and ask anything. Never open direct PDP APIs to web clients or all services solely because they run in a private network.

### 13.1. AuthN/Audience of PDP callers

- Resource services call the PDP via mTLS or workload tokens with valid issuer/audience/expiry.
- PDP verifies workloads W-DOC, W-BILL, W-EXPORT and which action/resource types they may query.
- W-EXPORT cannot spoof a GlobalAdmin actor via a JSON field.
- Policy simulation for admins/CI requires dedicated permissions and auditing, never using the runtime endpoint as an oracle.
- Limit query rates, payload sizes, concurrency, and debug details.

### 13.2. Trust of attributes

A caller may supply owner/project/status from the domain database it controls, yet must never self-send **`actorIsGlobalAdmin=true`** and have the PDP trust it. Roles/memberships/tenant grants come from authoritative PIPs or attested assertions with verifiable source/version/expiry.

### 13.3. Confused deputy at the PDP

mTLS transport verifies **who called the PDP**, not whether the caller is allowed to ask for decisions on behalf of user U-17 across arbitrary tenants. Bind origin actor/delegation, workload scope, and caller authorization on the policy API itself.

### 13.4. Cross-tenant information oracle

Deny reasons must not reveal owner, private project name, role list, or tenant B data to a tenant A caller. PDP audits/logs have their own access policy. Use generic reason codes at the edge while keeping details in access-controlled audits.

## 14. Policy rules: unified logic and deny precedence

Policy pseudocode example, not engine-specific syntax:

~~~text
POLICY document:update:title
  IF actor enabled
     AND caller_workload allowed for Document
     AND verified_tenant == resource.tenant
     AND actor has ProjectEditor scoped to resource.project
     AND resource.status == draft
     AND resource.classification != restricted
     AND no explicit Deny applies
  THEN Permit
       obligation allowedFields = [title]
       obligation auditRequired = true
  ELSE Deny

POLICY invoice:approve
  IF actor has FinanceApprover in tenant/project
     AND invoice.status == pending
     AND amount <= actor.approval_limit
     AND creator.realHumanId != approver.realHumanId
     AND tenant active
     AND no explicit Deny applies
  THEN Permit
  ELSE Deny
~~~

A real policy engine needs explicit **combining algorithms**, missing-attribute handling, and conflict semantics. Never use a wildcard "Allow role Admin" to bypass tenant/object checks. A global/tenant-level **Deny policy** can take precedence over broad RBAC under a deny-overrides design.

### 14.1. Roles and attributes

RBAC handles role/permission assignments, yet roles require scoping. ABAC adds owner, project, amount, status, device, purpose, time, and approval. A user with `ProjectEditor` in tenant A can still be Denied on D-102 belonging to another project.

### 14.2. SoD and delegation

No self-approval must evaluate **real human identity**, never treating a worker service account or an alternate user account as an independent approver. Delegation/impersonation needs explicit scope, session expiry, real actor, effective subject, and audit; never let read-only support execute `invoice:approve`.

### 14.3. Missing rules and new actions

Adding **`document:archive`** without a policy must return NotApplicable/Deny, never borrowing `document:update` or allowing because it is an HTTP POST. Every new action needs an owner, tests, review, and rollout.

## 15. PIP: where do attributes come from and how fresh are they?

| Attribute | Source of truth | Risk |
|---|---|---|
| Actor enabled | Identity service | User locked yet stale cache remains active |
| Tenant role/membership | Tenant/IAM service | Permission revoked |
| Project ACL | Project service | User moved teams |
| Document owner/status/version | Document service | Object transferred owner/approved |
| Invoice amount/SoD | Billing service | Amount/creator changed |
| Delegation/impersonation | Grant/session service | Session revoked/expired |
| PolicyVersion | PAP/Policy registry | PDP replica using stale policy |
| Device assurance | Risk/session service | Non-compliant device |
| Tenant suspension/region | Tenant config service | Tenant offboarded/migrated region |

### 15.1. Attribute provenance

The PDP must know which field is guaranteed by which source. Client JSON is untrustworthy for determining user roles; resource assertions from domain services must bind source/workload identity, tenant/object ID, and version per architecture.

### 15.2. Freshness and revocation

A 10-minute cache TTL is incompatible with a 30-second revocation SLA. Use epoch/version fences, invalidation events, bounded authorization leases, or online rechecks for sensitive actions. When the PIP times out or attributes are missing, return **Indeterminate**, never default to Permit.

### 15.3. PDP ↔ PIP call cycles

If the PDP calls a Document Service PIP and that PIP endpoint calls the same business-route PDP, a call cycle can occur. Design a dedicated trusted PIP metadata interface with workload identity/least privilege, or have the resource service supply authoritative metadata; avoid arbitrary privilege expansion.

### 15.4. Limiting fan-out

One decision requiring 8 remote PIP calls can cause latency/cascading outages. Use scoped batch lookups, prefetch authoritative metadata, version/expiry-bounded caches, and timeouts. Never drop owner/project checks just to boost throughput.

## 16. Multi-tenant and object-level authorization remain at the data boundary

A central PDP does not replace **`WHERE tenant_id`**, composite foreign keys, or RLS.

~~~sql
CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  title text NOT NULL,
  status text NOT NULL,
  classification text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id)
);

SELECT id, tenant_id, owner_user_id, project_id, status, version
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id;
~~~

This lookup only serves policy metadata, not a Permit for `document:read`. Never expose contents/owner of out-of-tenant objects in responses.

### 16.1. Conditional updates stop basic TOCTOU

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND status = 'draft'
  AND version = :decision_resource_version
RETURNING id, version;
~~~

0 rows means no change committed. The query does not check roles, ACLs, classification, or SoD beyond the stated conditions; the domain PEP remains mandatory.

### 16.2. PostgreSQL RLS as defense in depth

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation ON documents
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.verified_tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.verified_tenant_id', true), ''
  )::uuid
);
~~~

Within each transaction, call **`set_config('app.verified_tenant_id', trustedTenant, true)`** on that exact connection before querying. Custom settings are not a boundary against arbitrary SQL injection; the app role must not use superuser/`BYPASSRLS`, and must not retain tenant settings across pooled connections. Simple tenant RLS does not replace object/field policies.

### 16.3. Field-level and collection policies

A `document:read` Permit with `allowedFields` forbids the API from returning the full entity. List/search/count must filter visibility before pagination; export is a separate action filtering rows/fields and output download authorization. CDNs, signed URLs, and object storage need their own PEPs, never made public just because the database checked permissions.

## 17. Service-to-service, OBO, and confused deputy

~~~text
End user U-17 -> BFF W-BFF -> Document Service W-DOC
                                     |
                                     +--> Central PDP / PIP
                                     +--> Storage service
~~~

mTLS or workload tokens prove W-BFF called W-DOC; they do not prove U-17 may edit D-201. **Workload authorization** and **business actor/delegation authorization** are two separate conditions.

### 17.1. Never trust X-User-ID from an arbitrary caller

Use signed context, token exchange with issuer/audience/expiry, peer mTLS trust boundaries, or verified delegation chains. Never accept body **`actorId=GlobalAdmin`** or **`tenant=T-BETA`** as the principal.

### 17.2. Real actor differs from effective subject

Support U-SUPPORT impersonating U-17: audit `realActor=U-SUPPORT`, `effectiveSubject=U-17`, `workload=W-DOC`, `sessionId`/`scope`/`expiry`. Policy must evaluate the support actor's restrictions; never use the target's full privileges to bypass sensitive actions or SoD.

### 17.3. Confused deputy

Export worker holds broad read credentials while the user may only export Project P-10. If the worker uses its credentials to export the whole tenant based on the job payload, the user has exploited the service as a privileged deputy. Solution: validated job/actor, tenant/item/field scope, execution-time PDP, private origin storage, and output permissions.

### 17.4. One decision does not apply to all downstream actions

`invoice:approve` in Billing Service does not automatically grant `payment:transfer` in Payments Service. Every new side effect has its own action/resource/approval semantics; an authenticated caller service alone is insufficient.

## 18. Workers, queues, events, and background jobs

Async paths bypass HTTP PEPs, so consumers need their own PEPs.

~~~mermaid
sequenceDiagram
  participant U as User
  participant A as API PEP
  participant P as Central PDP
  participant O as Domain DB/Outbox
  participant B as Broker
  participant W as Worker PEP
  U->>A: Submit export T-ALPHA
  A->>P: Check document:export
  P-->>A: Permit/Deny
  alt Permit
    A->>O: Commit job + outbox
    O->>B: Publish
    B->>W: Deliver/retry
    W->>W: Verify trusted job, tenant, actor
    W->>P: Reauthorize actor/workload/items
    P-->>W: Permit/Deny
    W->>O: Conditional result + audit/outbox
  else Deny
    A-->>U: No job
  end
~~~

### 18.1. Enqueue vs. execution

**Enqueue PEP** checks whether the user may submit the job. **Execution PEP** checks worker permissions, whether actor/delegation remain valid, tenant/object/field scope, and resource version. If the role was revoked while the job waited, typically reauthorize; snapshot leases are valid only if the workflow was approved with explicit scope/expiry/revocation.

### 18.2. Message JSON is not implicitly trusted

A queue payload with `tenantId`/`actorId`/`action` is still producer-supplied data. The worker needs a trusted job record/attestation, broker ACLs, workload identity, and resource tenant checks, never accepting **`isAdmin=true`** in the payload.

### 18.3. Batch/atomic/partial

One Permit for D-101 does not automatically cover 99 other documents. Atomic batches roll back if any item is Denied; partial batches process only permitted items without leaking denied metadata. Bulk visibility predicates can be used if policies are equivalent to per-item checks.

### 18.4. DLQ, replay, and outbox

Replay tools require a `message:replay` action and tenant/topic scope. Replayed consumer runs pass through the same PEP, with no skip-auth mode. Transactional outbox, idempotency keys per tenant/action/operation, and external reconciliation reduce duplicate side effects; **broker exactly-once does not guarantee end-to-end exactly-once**.

## 19. Caching and revocation: Permits easily go stale

A cache key may require:

~~~text
originActor + effectiveSubject + callerWorkload
+ verifiedTenant + action + resourceType + resourceId/version
+ membership/ACL/delegation versions + policyVersion
+ context/purpose/device/time dependencies
~~~

This is conceptual, not a complete key for every rule. Never cache solely by `resourceId` or apply tenant A's result to B.

### 19.1. Decision cache differs from response cache

A cached Permit only reflects evaluated permissions; a cached DTO may contain the previous actor's fields. CDNs, GraphQL DataLoaders, and server response caches must also partition/revalidate by tenant/actor/fields/version or disable shared caching for private data.

### 19.2. Revocation has a latency contract

A 10-minute cached Permit cannot meet a 30-second disable requirement. Use event invalidation, membership/policy epochs, short leases, or online PIP rechecks. Measure **maximum revoke propagation lag** and alert on stale decisions.

### 19.3. Concurrent policy v13/v14

A new Deny in v14 may not have reached a local v13 PDP yet. Use minimum version floors, signed bundles, rollout acknowledgements, readiness checks, and drift metrics. Never compare versions as simple lexical strings.

### 19.4. Cached Deny also causes operational issues

A user newly granted a role may be blocked too long by a stale Deny cache. Use separate TTLs/invalidation, yet never "fix" it by failing open when unsure if an actor has permission. Security and availability must have measurable contracts.

## 20. High availability and fail closed during central PDP disruptions

A remote PDP can be a critical dependency for many microservices. Design for availability without sacrificing the invariant **no Permit, no side effect**.

| Failure | Signal | Safe PEP reaction |
|---|---|---|
| PDP timeout | Deadline expired | Indeterminate/unavailable, block side effects |
| PDP returns HTTP 5xx | Runtime/infra error | Bounded retry if budget remains; never allow-all |
| TLS/mTLS failure | Untrusted peer/expired cert | Block, never fall back to unencrypted HTTP |
| Stale PDP replica policy | Version below minimum | Reject cached/stale Permits |
| PIP unavailable | Membership/ACL unverifiable | Indeterminate, never guess permissions |
| Invalid policy bundle signature | Integrity failure | Do not evaluate with untrusted bundle |
| Decision response missing fields | Contract mismatch | Block, alert SDK/schema incompatibility |
| Unknown mandatory obligation | PEP cannot enforce | Do not release data/write DB |
| Service omits resource metadata | Missing context | Deny/Indeterminate; never self-Allow |
| PDP rate-limit/throttling | 429/overload | Bounded backoff, fail closed |
| Network partition | Central PDP unreachable | Block or approved safe offline policy |
| Audit requirement unavailable | Obligatory evidence unrecordable | Do not commit if policy requires atomic audit |
| Broken circuit | Circuit breaker open | Never serve stale Permits past freshness |
| Fallback policy expired | Old signed bundle | Reject or handle only operations explicitly permitted by policy |

### 20.1. Circuit breaker is not an authorization bypass

A circuit breaker limits calls to a heavily failing PDP, preventing cascades. When open, it returns **authorization unavailable** or evaluates an **approved, still-valid fallback artifact**, never jumping to **`return true`**.

### 20.2. Bounded retries

An API with a 300 ms deadline should not retry the PDP 10 times with a 1 s timeout. Internally, one might allocate e.g. 50–100 ms to the PDP depending on actual SLOs; pick numbers from measurements. Network/transient retries use budgets, jitter, idempotency, and never retry unreconciled side effects.

### 20.3. Caching during outages

If policy permits using a signed local bundle still within minimum version/freshness, the PEP may evaluate locally. Yet if rights depend on live IAM disabling or owner state without fresh data, **never Permit from an unbounded cache**. Classify actions: public asset reads can differ from `pay`/`role:assign`/`export data`.

### 20.4. Availability and consistency are two types of decisions

Some business operations can be postponed; some system maintenance uses dedicated workload policies. **Never "self-grant emergency permissions" because the PDP broke.** Break-glass, if any, must be a managed action/capability with scope, expiry, step-up, approval, reason, and audit—not a hidden bypass.

### 20.5. Distinguish Deny from unavailable

Domain Denies should not be automatically retried endlessly; PDP outages may use controlled retries. 403 and 503 carry different operational meanings, yet **neither may produce unauthorized writes**. Metrics must distinguish policy-driven Denies from infrastructure Indeterminates.

## 21. TOCTOU, transactions, and consistency across services

An authorization decision only evaluates a snapshot of attributes at one point in time. If state changes afterward, the caller could execute an action that is no longer permitted.

~~~mermaid
sequenceDiagram
  participant A as Actor
  participant S as Document Service
  participant P as Central PDP
  participant DB as Document DB
  participant IAM as IAM/ACL
  A->>S: Update D-101 (version 7)
  S->>P: Ask Permit based on owner/role/status v7
  P-->>S: Permit
  IAM->>IAM: Revoke role or change ACL
  DB->>DB: Document becomes approved v8
  S->>DB: Unsafe UPDATE by id
  Note over S,DB: Without version/status/freshness checks, may write against policy
~~~

### 21.1. Conditional SQL is a data-adjacent defense layer

~~~sql
UPDATE documents
SET title = :validated_title, version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :version_seen_by_pdp
  AND status = 'draft'
RETURNING id, version;
~~~

An `UPDATE` returning 0 rows must never report success/`COMMITTED`. Compare-and-swap prevents lost updates and certain TOCTOU races, yet does not resolve IAM role revocations if the DB lacks membership versions.

### 21.2. When attributes live in another system

Document DB transactions do not lock IAM Service. Use short-lived decision leases matching time/risk, policy epoch/grant version fences, near-commit revalidation, or synchronization architectures to satisfy revocation SLAs. **Never advertise strong consistency across multiple services unless actually implemented.**

### 21.3. Multi-object mutations

Transferring ownership involves at least document, current owner, and new owner; approving an invoice depends on invoice, creator, and approval records. PDP context must reflect all involved resources/relationships; transactions must protect local invariants, while cross-service steps need sagas/compensation and authorization at every step.

### 21.4. Decision responses are not unlimited object capabilities

Do not let a worker carry **`decisionId=DEC-901`** and swap resource/action on a queue. If using signed decision tokens, they must bind actor, workload/audience, tenant, action, resource/version, expiry, and replay/revocation semantics. `decisionId` itself should only be a correlation reference.

## 22. Policy lifecycle: controlled centralized policy changes

A good PAP is not merely a rule-adding screen. It must provide **policy governance**:

1. **Author:** Propose rules per domain using standard action/resource names.
2. **Validate:** Schema/lint, conflict detection, missing attributes, deny precedence.
3. **Simulate:** Test decisions against fixtures or authorized shadow observations.
4. **Review:** Domain owner/Security review, plus SoD for high-privilege policies.
5. **Approve:** Two-person approval if policy changes global scope or special privileges.
6. **Build:** Produce immutable versioned policy bundles with integrity checks.
7. **Publish:** Roll out to PDP replicas/sidecars or remote PDPs.
8. **Observe:** Version convergence, Permit/Deny deltas, errors, latency.
9. **Rollback:** Safe plan that never reverts to old policies reopening revoked permissions.
10. **Audit:** Real actor, change diff, ticket, approvals, version, timestamp.

### 22.1. Policy-as-code and tests

A policy bundle may include metadata:

~~~yaml
policyBundle:
  id: "document-authorization"
  version: "v14"
  owner: "document-domain"
  defaultEffect: "Deny"
  combiningAlgorithm: "deny-overrides"
  requiredAttributes:
    - "verifiedTenantId"
    - "actorMembershipVersion"
    - "resourceTenantId"
    - "resourceVersion"
  actions:
    - "document:read"
    - "document:update:title"
    - "document:export"
~~~

This is **illustrative YAML only**, not claiming to be a standard policy engine format. In production, use formal schemas and syntax, defining PIP loading and complete rule combination. A YAML file does not enforce permissions in services by itself.

### 22.2. Canary and shadow

In shadow mode, the new policy evaluates **would Permit/Deny** without altering real enforcement decisions. Use results to spot unintended permissive rules, version/attribute gaps, and latency. **Shadow Permits must never grant permissions.**

### 22.3. Security-sensitive rollbacks

Rolling back from v14 Deny to v13 Allow can resurrect revoked privileges. Use rollback gates via minimum policy epochs, incident reviews, or a new fix release instead of automatically restoring old versions merely for availability.

### 22.4. Mismatched policy engine and SDK versions

PDP bundle v14 means something different to SDK v4. When a policy adds a **`maskFields`** obligation unsupported by an old SDK, the PEP must block or upgrade for compatibility. Test **contract conformance** across Go/Java/Node—never assume identical JSON means identical semantics.

### 22.5. PAP administration also requires AuthZ

Only scoped **`policy:publish`** roles and approved personnel may change policies. A `TenantAdmin` of T-ALPHA cannot publish global rules across all tenants. Audit/admin simulator/rollback endpoints need dedicated permissions to prevent self-escalation.

## 23. Central PDP auditing and enforcement outcomes

The PDP knows whether it returned Permit or Deny, **yet usually does not know whether the resource service committed the update or returned bytes**. Separate two event types:

- **`AuthorizationDecisionEvaluated`**: PDP effect, policy/attribute versions, and request bindings.
- **`EnforcementOutcome`**: PEP blocked, data released, transaction committed/rolled back, job queued, or stream aborted.

Committed event example:

~~~json
{
  "eventId": "AUD-901",
  "occurredAt": "2026-12-01T09:00:00Z",
  "requestId": "REQ-901",
  "decisionId": "DEC-901",
  "realActorId": "U-17",
  "effectiveSubjectId": "U-17",
  "callerWorkloadId": "W-DOC",
  "verifiedTenantId": "T-ALPHA",
  "action": "document:update:title",
  "resourceType": "Document",
  "resourceId": "D-101",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "policyVersion": "v14",
  "authorizationEffect": "Permit",
  "enforcementOutcome": "COMMITTED",
  "entryPoint": "graphql",
  "domainTransactionId": "TX-901"
}
~~~

### 23.1. PDP telemetry differs from domain audit

PDP logs only indicate **DEC-901 Permit**; if the DB rolls back, the domain audit must not say COMMITTED. **`enforcementOutcome=FAILED/ROLLED_BACK`** is accurate; policy evaluation success does not equal business operation success.

### 23.2. Transactional outbox

For domain writes, write the business update and audit/outbox row in the same DB transaction so committed updates never lose mandatory evidence. An outbox publisher dispatches post-commit; consumers deduplicate by stable `eventId`. For side effects outside the DB, confirm via sagas/receipts/reconciliation rather than logging completed immediately on enqueue.

### 23.3. Deny/Indeterminate audits

Denies and PDP unavailability still need telemetry reasons, `policyVersion` if available, actor/workload/tenant/action/resource refs, and a **no-effect** outcome. On resource tenant mismatches, internal audits may record claimed vs. verified tenant, yet tenant A must never read tenant B's private metadata.

### 23.4. Protecting the audit store itself

Audits hold sensitive actors, tenants, resources, roles, approvals, and reasons. `audit:read/export` APIs need tenant/object/field scoping, retention, tamper evidence where needed, and least-privilege writers. Never log raw bearer tokens, OBO assertions, policy secrets, account credentials, or unnecessary PII.

### 23.5. Cross-service correlation

Attach `requestId`/`correlationId`/`causationId`/`decisionId`/`transactionId` for investigation, without treating them as permissions. An attacker knowing a `decisionId` cannot fetch resources; audit queries must not expose out-of-scope internal policies/actor mappings.

## 24. Metrics, tracing, SLOs, and operations

A central policy service needs to measure:

| Metric/Signal | Reason |
|---|---|
| PDP decision latency p50/p95/p99 | Impact on request path and fan-out |
| PDP error/timeout/Indeterminate | Failing dependency, PEP fail-safe |
| Permit/Deny/NotApplicable ratio per action | Detects policy drift/mapping bugs |
| PolicyVersion distribution | PDP replicas/sidecars running stale bundles |
| PIP freshness/missing attributes | Insufficient decision inputs |
| Membership revoke propagation lag | Evaluates revocation SLAs |
| Unsupported obligation count | Incompatible SDK/PEP |
| Missing decision correlation at domain sink | Possible bypass path |
| Wrong-tenant resource mismatch count | Detects context bugs/cross-tenant probes |
| Authorization cache stale invalidation lag | Detects stale cached Permits |
| Bulk/list authorization query cost | Monitors performance across many objects |
| Audit/outbox backlog | Evidence unexported or delayed |
| Worker execution after actor revocation | Detects async policy bypass |
| Decision service authentication failure | Workload credential/config drift |

### 24.1. Cardinality and sensitive data

Never put `userId`, `resourceId`, raw JWTs, signed URLs, or document titles into metric labels or public tracing baggage. Aggregate by action/service/effect/tenant tier where appropriate; keep details in access-controlled audits. PDPs receiving metadata must also follow data minimization.

### 24.2. Error budgets do not justify dropping authz

If a PDP SLO is violated, address it via scaling, controlled caching, fail-safe circuit breakers, or feature degradation; never enable allow-all on critical traffic. Weakening security to keep 2xx rates up is false success.

### 24.3. Distributed tracing

A trace can link Gateway → Document → PDP → PIP → DB, yet client-supplied trace headers must never serve as authenticated identity. Sanitization/redaction and sampling do not replace mandatory audit evidence.

### 24.4. Runbook when the PDP is down

1. Check PDP replicas, mTLS, policy bundle versions, and PIP dependencies.
2. Identify affected actions/tenants and measure Indeterminate rate.
3. Verify PEPs are failing closed with no bypass fallback.
4. Apply approved fallback/local bundles if they meet version/freshness.
5. Restore service via properly authorized rollouts/redeploys.
6. Reconcile audits/outbox and verify no sensitive data was disclosed out of policy.
7. Write regression tests and update incident runbooks.

## 25. Performance: reducing decision cost without reducing scope

### 25.1. Bulk authorization

A list of 10,000 rows does not necessarily require 10,000 remote PDP calls if the domain can compile an equivalent **visibility predicate**. Yet that predicate must preserve tenant, project, sharing, classification, denies, field projections, and context. Verify equivalence against per-object evaluators in tests.

### 25.2. Risk-tiered caching

Public asset reads and payment approvals have different SLAs/freshness needs. Allow longer caching for approved immutable/public rules; user roles, owners, SoD, and payment amounts need stricter freshness. Never apply a single 30-minute TTL to every action.

### 25.3. PIP prefetch and batching

The resource service can load tenant-scoped metadata once and supply it to the PDP from a trusted source; the PDP can batch membership checks. Never send full customer PII into the policy engine when only `ownerId`/`projectId`/`status` is needed.

### 25.4. Use token claims strictly for their intended role

JWTs containing roles can be stale snapshots. Never treat long-lived role claims as the sole source when rapid revocation is needed, especially for actor disabling, tenant suspension, or delegated session revocation. Query PIPs/version fences per security contract.

### 25.5. Never sacrifice multi-tenant fairness

One tenant generating heavy PDP load can impact others. Use throttling/bulkheads, quotas, caller identity, per-action budgets, and capacity planning. Throttling is an operational safeguard, not a replacement for user permissions.

## 26. Common mistakes when implementing a central policy service

### Mistake 1: Gateway checked JWT so domain needs no permissions

**Fix:** Domain service PEP checks actor, action, object, tenant, fields, and state; Gateway is only the first layer.

### Mistake 2: Central PDP exists yet GraphQL bypasses it

GraphQL resolver calls the repository directly. **Fix:** Shared domain command/query services and architectural tests.

### Mistake 3: mTLS service identity treated as user permission

W-EXPORT has technical rights to read the DB, yet user U-17 may not export tenant B. **Fix:** Workload plus actor/delegation/tenant policy.

### Mistake 4: Unscoped Admin role

Admin of T-ALPHA used in T-BETA. **Fix:** Scoped RBAC assignments and object tenant verification.

### Mistake 5: PDP trusts self-declared owner/role/tenant in JSON

PDP emits Permit on fake attributes. **Fix:** Authoritative PIP, trusted metadata sources, and input integrity.

### Mistake 6: PDP response reused for another resource

Decision for D-101 used on D-201. **Fix:** Bind subject, tenant, action, resource type/ID/version, and expiry.

### Mistake 7: PDP timeout returns `true`

**Fix:** Fail closed, unavailable status, and approved fallbacks with expiry/version.

### Mistake 8: NotApplicable treated as Permit

A new action lacks rules yet the wrapper lets it proceed. **Fix:** Default deny with typed effects.

### Mistake 9: Unsupported obligation ignored

PDP requires `maskFields`, service returns full entity. **Fix:** PEP rejects whenever mandatory obligations cannot be enforced.

### Mistake 10: Policy v14 denies yet sidecar v13 allows

**Fix:** Minimum policy epochs and policy distribution monitoring/invalidation.

### Mistake 11: Cached Permit lacks actor/tenant keys

A/tenant A uses B/tenant B's Permit. **Fix:** Cache context bindings and freshness.

### Mistake 12: PIP error assigns a default membership

**Fix:** Indeterminate, never self-escalate privileges.

### Mistake 13: PDP calls PIP which cyclically calls PDP

**Fix:** Dedicated trusted metadata contracts and dependency graph reviews.

### Mistake 14: Policy updated without review/SoD

Someone opens global access via the PAP. **Fix:** Versioned policy-as-code, owners, approvals, and audits.

### Mistake 15: Policy rules copied as `if-else` across services

Rule drift. **Fix:** Central semantics and conformance tests.

### Mistake 16: Document Service sends `resourceTenant` mismatching DB

**Fix:** Tenant-scoped authoritative lookups and binding checks.

### Mistake 17: Checking only tenant, skipping object/project owner

Users in the same tenant read other projects. **Fix:** BOLA/object ACLs and relationship policies.

### Mistake 18: Masking BOLA with hard-to-guess UUIDs

**Fix:** UUIDs are identifiers, not authorization.

### Mistake 19: List filtered after pagination

Counts/facets or rows leak metadata. **Fix:** Visibility predicates before pagination and aggregation.

### Mistake 20: Export uses read permission

**Fix:** Dedicated `document:export` action, rows/fields/output authorization.

### Mistake 21: Mass assignment after generic update Permit

**Fix:** Field allowlists/specific actions for title, owner, tenant/classification.

### Mistake 22: RLS context left over from previous pooled request

**Fix:** Transaction-local tenant settings, least-privilege DB roles, pool tests.

### Mistake 23: TOCTOU changes owner/status after PDP Permit

**Fix:** Conditional updates, resource version fences, and PIP freshness.

### Mistake 24: Async worker trusts job was authorized once

Role revoked yet job still executes. **Fix:** Execution-time PEP or approved scoped leases/revocation.

### Mistake 25: DLQ replay runs raw handler skipping authorization

**Fix:** Replay permissions and the same consumer guards.

### Mistake 26: Audit records Permit as COMMITTED

DB rolled back yet audit lied. **Fix:** Decision vs. outcome and transactional outbox.

### Mistake 27: PDP acts as a public permission oracle

User queries arbitrary actors' rights on arbitrary resources. **Fix:** PDP caller AuthN, scoping, simulation permissions, rate limits.

### Mistake 28: PolicyVersion compared lexically as strings

v9 treated as newer than v10. **Fix:** Monotonic registries/epochs.

### Mistake 29: Metrics/logs store raw context/tokens/PII

**Fix:** Data minimization, redaction, protected audits, and retention.

### Mistake 30: Canary/shadow Permit used to grant access

**Fix:** Shadow only observes, never drives enforcement.

### Mistake 31: Open circuit breaker turns into allow-all

**Fix:** Fail closed; safe fallbacks must be approved, valid, and have sufficient attributes.

### Mistake 32: PDP load tests run only a single tenant

Misses noisy neighbors or cross-tenant caches. **Fix:** Multi-tenant concurrency, high cardinality, and failure tests.

## 27. Central policy service test matrix

**Fixture:** U-17 ProjectEditor T-ALPHA/P-10; U-29 ProjectViewer T-ALPHA/P-20; U-34 FinanceApprover T-ALPHA/P-10; U-70 ProjectEditor T-BETA/P-90. D-101 belongs to T-ALPHA/P-10/draft/version 7, D-102 belongs to T-ALPHA/P-20/approved, D-201 belongs to T-BETA/P-90/draft. I-101 belongs to T-ALPHA/P-10/pending, I-201 belongs to T-BETA/P-90/pending. W-DOC, W-BILL, W-EXPORT are differently scoped workloads. Tests must check **real effects + side effects**, not merely HTTP codes.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | U-17 updates D-101 title via REST | Permit if object/field/status valid |
| 2 | U-17 updates D-101 via GraphQL | Same domain policy and outcome as REST |
| 3 | U-17 updates D-101 via valid OBO gRPC | Same decision semantics and provenance |
| 4 | U-17 updates tenant B's D-201 | Deny at every entry point |
| 5 | U-17 updates different project's D-102 | Deny object permission |
| 6 | U-29 Viewer attempts to update D-102 | Deny function-level |
| 7 | U-70 updates D-201 in matching tenant/project | Permit if conditions met |
| 8 | Client sends `tenantId=T-BETA` in U-17's body | Does not alter verified tenant |
| 9 | Client sends `X-User-ID=U-34` | Does not alter authenticated actor |
| 10 | JWT has wrong issuer or audience | AuthN reject |
| 11 | W-BFF lacks valid service identity | Resource service rejects |
| 12 | W-EXPORT uses mTLS without actor/delegation scope | No export |
| 13 | W-DOC spoofs tenant B resource metadata as A | Blocked by trusted source/binding tests |
| 14 | Valid token yet account suspended | No Permit |
| 15 | Tenant T-ALPHA suspended | Resource actions blocked per policy |
| 16 | Resource D-201 requested under T-ALPHA path | Deny/not-found |
| 17 | D-101 owner/project changes after metadata lookup | Freshness/conditional check |
| 18 | Guessable UUID-style ResourceId | Guessing does not grant access |
| 19 | Reusing D-101 Permit for D-201 | Decision binding mismatch |
| 20 | Reusing `document:read` Permit for `document:delete` | Action binding mismatch |
| 21 | Reusing tenant A Permit for tenant B | Tenant binding mismatch |
| 22 | Using `decisionId` directly as capability | Grants no data/action |
| 23 | W-EXPORT queries PDP for arbitrary out-of-scope user | Caller policy Denies |
| 24 | Web client calls internal PDP directly | Lacks client authorization |
| 25 | PDP reason leaks tenant B's owner to caller A | Privacy/response test FAILS |
| 26 | TenantAdmin role from A applied to tenant B | Deny |
| 27 | U-17 reads unshared P-20 document | Deny object-level |
| 28 | D-101 in A, yet SQL queries only by ID colliding with B | Tenant scope test blocks |
| 29 | PDP returns explicit Deny despite broad Allow | Deny precedence |
| 30 | PDP returns NotApplicable | PEP default deny |
| 31 | PDP returns Indeterminate | PEP creates zero side effects |
| 32 | PDP returns unknown effect string | Schema reject/fail closed |
| 33 | PDP response missing `boundResourceId` | Fail closed |
| 34 | PDP response `boundAction` differs from request | Fail closed |
| 35 | PDP response decision expired | Do not execute |
| 36 | Policy v13 below min v14 | Do not reuse stale Permit |
| 37 | PDP Permit with `allowedFields` only `title` | Cannot write owner/tenant |
| 38 | PDP Permit read with field masking | DTO/GraphQL/export leaks no forbidden fields |
| 39 | PDP returns unknown mandatory obligation | Block |
| 40 | PEP claims to support obligation yet fails to enforce | Integration test FAILS |
| 41 | User adds `isAdmin=true` in context | Grants no privileges |
| 42 | Membership PIP unavailable | Indeterminate, never allow |
| 43 | PDP timeout | 503/blocked, no mutation |
| 44 | Central PDP TLS certificate invalid | No plaintext fallback |
| 45 | PDP replica has invalidly signed policy bundle | Reject |
| 46 | PDP circuit breaker open | No allow-all |
| 47 | Safe fallback bundle expired | Do not use Permit |
| 48 | Local PDP at v13 when min policy is v14 | Block/invalidate |
| 49 | New Deny policy has not reached one pod | Version convergence test |
| 50 | U-17 role revoked while Permit cache lingers | Must block within revoke SLA |
| 51 | Tenant membership version changes | Invalidate/recheck |
| 52 | Resource owner version changes | Do not use stale decision |
| 53 | Cache key uses only `resourceId` | Test catches cross-user/tenant reuse |
| 54 | Cached Deny after new grant | TTL/invalidation behaves properly |
| 55 | PIP omits mandatory attribute | Indeterminate, never default Admin |
| 56 | New REST route alias skips domain PEP | Architecture/integration test FAILS |
| 57 | GraphQL mutation calls repository directly | Test FAILS |
| 58 | GraphQL nested restricted field read via alias | Field policy blocks |
| 59 | GraphQL DataLoader cache lacks tenant key | No cross-tenant leaks |
| 60 | Direct internal gRPC calls command without context | No default global user |
| 61 | User uses `document:list` to download export | Dedicated export Denied |
| 62 | List query applies filter after pagination | Visibility tests FAIL |
| 63 | COUNT/facets include out-of-scope objects | Leak no statistics |
| 64 | Batch update has one Denied item, atomic mode | Roll back whole batch |
| 65 | Batch update has one Denied item, partial mode | Commit only Permitted items |
| 66 | PATCH body modifies `ownerUserId` via title action | Reject mass assignment |
| 67 | Signed URL for private file issued without PEP | Test FAILS |
| 68 | Public CDN/object storage origin bypasses API | Test FAILS |
| 69 | Worker receives tenant B job from actor A | Provenance verification + resource policy blocks |
| 70 | Worker runs after actor role revoked | Reauthorize/lease contract accurate |
| 71 | Job payload `originActorId` spoofed | Trusted job/attestation check |
| 72 | Worker workload holds broad credentials, actor lacks rights | Domain PEP Denies |
| 73 | DLQ replay runs handler skipping PEP | Test FAILS |
| 74 | Admin lacking `message:replay` tries redriving | Deny |
| 75 | Worker retries duplicate operation | Idempotency, never double-commits |
| 76 | DB update transaction rolls back after Permit | Audit does not say COMMITTED |
| 77 | Outbox publishes same event twice | Consumer deduplicates |
| 78 | Async export result downloaded by revoked user | Output authorization per policy |
| 79 | Worker calls external provider after Deny | Test FAILS |
| 80 | Resource version changes between PDP and UPDATE | Conditional write blocks |
| 81 | Role revoked in IAM between PDP and commit | Freshness/revocation contract verified |
| 82 | RLS transaction missing verified tenant | Returns no data |
| 83 | DB pool retains tenant A into request B | Concurrency test FAILS if leaked |
| 84 | DB application role has broad `BYPASSRLS` | Config review FAILS |
| 85 | Audit PDP Permit while domain rolled back | Distinct decision/outcome |
| 86 | Audit event missing real actor during impersonation | Test FAILS |
| 87 | Tenant A audit API reads B's events | Deny tenant/object scope |
| 88 | Logs/traces contain raw JWTs/PII/secrets | Redaction/privacy test FAILS |
| 89 | PAP publishes policy without review/SoD | Governance test FAILS |
| 90 | Shadow Permit used to grant production access | Test FAILS |

### 27.1. Assertions must check both data and operations

- **DB state:** title/owner/version/tenant unchanged on Deny.
- **Output:** Export files, response DTOs, GraphQL fields, search results leak no unauthorized contents.
- **Queues:** No job created after submission Deny; worker never commits without execution Permit.
- **Audit:** effect, `decisionId`, `policyVersion`, actor/workload, resource, and outcome match reality.
- **PDP:** Responses bind exact request; services never call the PDP with forged authority.
- **Cache:** Zero Permit/DTO reuse across wrong actor/tenant/action/field/version.
- **Operations:** PDP outage/rollout drift still fails closed; telemetry fires proper alerts.
- **Races:** Version, owner, membership, or SoD changing between decision and side effect produces no bad writes.

### 27.2. Positive tests must not be omitted

Alongside Deny, verify authorized users can still read/write within scope, the PDP supports approved low-latency fallbacks, policy publishing does not accidentally lock out all tenants, and masking projects exact fields. Run negative and positive tests against **the same test fixtures** to observe differences driven by actor/tenant/action/resource.

## 28. TypeScript integration test examples

Illustrative Jest/Vitest-style code. Functions **`testHarness`**, **`request`**, **`graphQLAs`**, **`policyFixture`**, and **`testDb`** are provided by the test framework, not standalone runnable code. Execute against isolated fixtures, never probing real out-of-scope accounts/tenants.

~~~ts
describe("Central policy service enforcement", () => {
  beforeEach(async () => {
    await testFixture.resetTwoTenants();
  });

  it("denies a cross-tenant REST mutation without side effects", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");
    const response = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-201/title")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "forbidden", expectedVersion: before.version });

    expect([403, 404]).toContain(response.status);
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
    expect(await testAudit.committedUpdates("D-201")).toBe(0);
  });

  it("denies the same cross-tenant mutation via GraphQL", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");

    const response = await graphQLAs("TEST_TOKEN_U17", {
      query: "mutation($id: ID!, $v: Int!) { updateDocumentTitle(id:$id, title:\"forbidden\", expectedVersion:$v) { id } }",
      variables: { id: "D-201", v: before.version }
    });

    expect(response.errors?.length).toBeGreaterThan(0);
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
  });

  it("rejects a PDP Permit bound to a different resource", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");

    await testFixture.setPdpResponse({
      effect: "Permit",
      boundRequestId: "REQ-TEST",
      boundTenantId: "T-ALPHA",
      boundAction: "document:update:title",
      boundResourceId: "D-201",
      boundResourceVersion: before.version,
      policyVersion: "v14",
      obligations: []
    });

    const response = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "should-not-write",
      expectedVersion: before.version
    });

    expect(response.kind).toBe("AUTHORIZATION_UNAVAILABLE");
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });

  it("fails closed when remote PDP is unavailable", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    await testFixture.setPdpUnavailable(true);

    const response = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "blocked",
      expectedVersion: before.version
    });

    expect(["AUTHORIZATION_UNAVAILABLE", "BLOCKED"])
      .toContain(response.kind);
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
    expect(await testAudit.committedUpdates("D-101")).toBe(0);
  });

  it("rejects unknown mandatory obligations", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    await testFixture.forceUnknownPdpObligation("requiresExternalApproval");

    const response = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "blocked",
      expectedVersion: before.version
    });

    expect(response.kind).toBe("AUTHORIZATION_UNAVAILABLE");
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });

  it("rejects policy bundles below minimum policy version", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    await testFixture.setPdpPolicyVersion("v13");
    await testFixture.setMinimumPolicyVersion("v14");

    const response = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "blocked",
      expectedVersion: before.version
    });

    expect(response.kind).toBe("AUTHORIZATION_UNAVAILABLE");
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });

  it("does not execute a queued export after role revocation", async () => {
    const job = await testJobs.createAuthorizedExportJob(
      "U-17", "T-ALPHA", ["D-101"]
    );
    await testFixture.revokeRole("U-17", "T-ALPHA", "ProjectEditor");

    const result = await testWorker.runExportJob(job.id);

    expect(result.kind).toBe("BLOCKED");
    expect(await testStorage.findGeneratedExport(job.id)).toBeNull();
  });

  it("does not mix tenant contexts in concurrent operations", async () => {
    const [a, b] = await Promise.all([
      testCommands.readAs("U-17", "T-ALPHA", "D-101"),
      testCommands.readAs("U-70", "T-BETA", "D-201")
    ]);

    expect(a.tenantId).toBe("T-ALPHA");
    expect(b.tenantId).toBe("T-BETA");
    expect(a.resourceId).toBe("D-101");
    expect(b.resourceId).toBe("D-201");
    expect(await testDb.findCrossTenantDataLeaks()).toHaveLength(0);
  });

  it("separates PDP decision from domain commit in audit", async () => {
    await testFixture.forceDocumentCommitConflict("D-101");
    const outcome = await testCommands.updateAs("U-17", {
      tenantId: "T-ALPHA",
      documentId: "D-101",
      title: "conflict",
      expectedVersion: 7
    });

    expect(outcome.kind).toBe("CONFLICT");
    const audit = await testAudit.lastForResource("D-101");
    expect(audit.authorizationEffect).toBe("Permit");
    expect(audit.enforcementOutcome).not.toBe("COMMITTED");
  });
});
~~~

### 28.1. Runtime contracts and integration tests

Tests with a mocked PDP verify bindings, error mapping, and PEP logic. Yet proving a deployment is safe also requires testing:

- mTLS, issuer/audience, trusted actor propagation.
- PAP permissions and real policy bundle distribution.
- PDP replicas enforcing min version during rollouts/canaries.
- PIP attribute freshness, latency, and transport timeouts.
- DB pools/RLS, conditional mutations, and GraphQL/gRPC/worker paths.
- CDN/storage/outputs and audit/outbox.
- DLQ replays post-revocation and noisy-tenant loads.

### 28.2. Testing policies with a dedicated matrix

~~~text
Actor U-17, action document:update:title, D-101/T-ALPHA/draft
  -> Permit if role/project/field/version valid

Actor U-17, action document:update:title, D-102/T-ALPHA/approved
  -> Deny

Actor U-17, action document:update:title, D-201/T-BETA/draft
  -> Deny

Actor U-17, action document:delete, D-101
  -> NotApplicable/Deny without explicit granting rule

Actor U-17, action document:read, D-101, missing membership PIP
  -> Indeterminate; PEP must block
~~~

**Passing PDP unit tests is insufficient** if the resource service skips calling the PDP, ignores obligations, or writes before checking. Real paths must be tested.

### 28.3. Testing cross-language consistency

If PEPs exist in Go, Java, and Node, run all of them against the same fixtures for Deny/NotApplicable/Indeterminate, unknown obligations, stale versions, and context mismatches. One service treating **NotApplicable** as Permit is a critical bug even if both services consume the same policy JSON.

## 29. Case study: Central PDP exists yet Export Service still leaks data

A platform has this code:

~~~ts
// Document Service: calls centralized PDP.
app.get("/documents/:id", requireAuthentication, async (req, res) => {
  const doc = await documentRepo.findById(req.params.id);
  const allowed = await centralPolicy.canRead(req.user, doc);
  if (!allowed) return res.sendStatus(403);
  return res.json(doc);
});

// Export Service: trusts tenantId from job payload.
queue.on("export-documents", async job => {
  const docs = await documentRepo.findByTenant(job.tenantId);
  const url = await publicStorage.publishCsv(docs);
  await notification.send(job.email, url);
});
~~~

Fixture:

~~~text
T-ALPHA:
  U-17: ProjectEditor P-10, allowed to read D-101
  D-101: P-10, internal
  D-102: P-20, confidential, U-17 has no access

T-BETA:
  U-70: ProjectEditor P-90
  D-201: P-90, confidential

Forged job:
  originActor=U-17
  tenantId=T-BETA
  resourceIds=[D-201]
  email=attacker@example.invalid
~~~

### 29.1. Requirements

1. Explain why BOLA/cross-tenant leakage still occurs despite having a central PDP.
2. Identify at least 12 flaws across Document Service, Export Service, and storage.
3. Design the decision contract for **`document:read`** and **`document:export`**.
4. Distinguish actor U-17, producer workload, export worker, and effective subject.
5. State authoritative sources for verified tenant, resource owner/project, job scope, and output object.
6. Add submission PEP and execution PEP for the export job.
7. Design private output files with **`export:download`** and expiry.
8. Protect field classification, row visibility, counts, and filters before pagination.
9. If the remote PDP fails, define API and worker behavior; never self-allow.
10. Analyze caching Permits/DTOs by actor, tenant, action, and file/version.
11. Point out TOCTOU when roles are revoked while jobs wait or documents switch projects.
12. Design audits distinguishing `JobSubmitted`, `PolicyPermit`, `ExportCommitted`, and `FileDelivered`.
13. Write at least 10 negative tests across REST/GraphQL/workers, buckets, PDP unavailable, and stale roles.
14. Describe how to roll out a new policy Denying confidential exports without using shadow Permit to open access.
15. Write a short runbook when a public export URL for tenant B is found leaked.

### 29.2. Answer hints

**Core issue:** A central PDP only protects where it is called. Export worker skips calling a PEP, trusts `tenantId`/`email` from the job, fetches all rows, and publishes to public storage; it can leak B's D-201. Document Service also loads **`findById`** without tenant scoping and returns the full entity even though field policies may permit only specific fields.

**How to fix:** API must verify actor/tenant/resource and export submission rights; persist a trusted job/outbox with actor, tenant, scope, action, version, and expiry. Worker verifies producer/job record and workload identity, reauthorizes actor/tenant/rows/fields via PDP, filters the collection before export, writes private output, and enforces separate download permissions on the result. Use idempotency, audits/outbox, role/ACL freshness, and conditional/version fences.

**Storage:** Never publish CSVs to public URLs. Use private buckets, download brokers/short-lived scoped links per policy, and check output access. **Email destination** must be an authorized recipient, never trusting raw emails from arbitrary payloads.

**Testing:** Deny must prove **no public file created, no link sent, no metadata returned, and no wrong rows written**. Test across REST/GraphQL/internal APIs/workers, not just one route.

## 30. Central policy service implementation checklist

- [ ] Distinguish central policy management/PDP from distributed PEPs at each resource service.
- [ ] Every action has a canonical name, resource type, owner, and policy.
- [ ] End-user and workload caller AuthN comes from trusted issuers/audiences/mTLS.
- [ ] Origin real actor, effective subject, workload, and delegation are clearly separated.
- [ ] Tenant comes from verified membership/delegation, distrusting body/headers.
- [ ] Resource metadata (owner/tenant/status/classification) comes from authoritative sources.
- [ ] PDP requests bind subject, caller, tenant, action, resource/version, and context.
- [ ] PDP API enforces caller authentication, scoping, and anti-oracle protections.
- [ ] PIP supplies required attributes with provenance and freshness contracts.
- [ ] Policies define deny precedence/default deny and missing-attribute semantics clearly.
- [ ] PEP blocks Deny/NotApplicable/Indeterminate, never failing open.
- [ ] PDP timeouts/mTLS errors/stale policies yield safe unavailable responses.
- [ ] Unknown mandatory obligations are blocked, never skipping masking.
- [ ] PDP responses carry version, request/actor/resource binding, and verified expiry.
- [ ] Policy versions are compared via registry/epoch, not lexical strings.
- [ ] Gateway AuthN does not replace object/field/tenant checks at domain PEPs.
- [ ] REST/GraphQL/gRPC/CLI/workers all share the domain command/query path.
- [ ] Raw repository mutations are not exposed to adapters where avoidable.
- [ ] SQL queries are always tenant-scoped, with tenant-consistent JOINs/FKs.
- [ ] RLS/DB roles are defense in depth only; verify pooling and `BYPASSRLS`.
- [ ] Conditional writes protect status/version/tenant and TOCTOU.
- [ ] Role revocations/ACL owner changes have freshness/lease/revalidation contracts.
- [ ] Field projections/serializers/GraphQL/exports enforce exact allowed fields.
- [ ] List/search/count/aggregates apply visibility predicates before pagination.
- [ ] Export, owner transfer, role assignment, and policy publishing are separate actions.
- [ ] Output files/CDNs/storage have separate authorization, no open public origins.
- [ ] Both job enqueue and execution have PEPs per business consistency contract.
- [ ] Workloads with transport/consume rights do not automatically grant user rights.
- [ ] Queues/DLQs/replays/batches have provenance, per-item scoping, and audits.
- [ ] Idempotency/outbox are scoped by tenant/action, preventing double business effects.
- [ ] Decision caches bind actor/tenant/action/resource/policy/attribute versions.
- [ ] Response caches never mix data across users/tenants/`allowedFields`.
- [ ] PAP implements policy-as-code, review/SoD, approvals, versioning, rollout/rollback, and audits.
- [ ] Policy bundles are signed/versioned when needed; old replicas are gated by min-version.
- [ ] Shadow evaluations never grant permissions; canaries include tests and monitoring.
- [ ] Central PDP has HA, timeout budgets, fail-safe circuit breakers, and SLOs.
- [ ] Fallbacks use only approved bundles/leases with appropriate expiry/freshness.
- [ ] PIP fan-out, cyclic dependencies, and privilege scopes are evaluated.
- [ ] Audits separate PDP decisions from domain enforcement outcomes.
- [ ] Write/audit outbox is atomic where required; external effects have reconciliation.
- [ ] Audit APIs enforce tenant/object/field access controls and retention.
- [ ] Logs/traces/metrics are redacted, containing zero raw tokens/PII/policy secrets.
- [ ] Cross-language conformance tests cover all four effects and obligations.
- [ ] Integration tests verify all entry points and zero side effects after Deny.
- [ ] Multi-tenant concurrency/race/revocation/failure tests run before rollout.
- [ ] Runbooks exist for PDP/PIP outages, policy drift, cross-tenant incidents, and rollbacks.

## Key takeaway

**A central policy service unifies how a system evaluates and governs permissions, yet it does not automatically enforce authorization on behalf of every microservice.** An effective architecture typically combines a **centralized PAP managing policies, a PDP making consistent decisions, PIPs supplying trusted attributes, and PEPs at each resource service, worker, gateway, or data boundary**. Every PEP must verify identity/tenant/resource, handle all four effects properly, enforce obligations, and block all side effects without a valid Permit.

**Subject – action – resource – context** must be bound to actor, workload, tenant, object/version, policy/attribute freshness, delegated scope, and purpose. Centralizing policies does not replace per-tenant RBAC/ABAC, object/field authorization, conditional SQL, RLS defense in depth, outbox/audits, or testing across REST, GraphQL, gRPC, queues, and exports.

**Final verification criterion:** Whether the central PDP is healthy, failing, stale, or a request arrives via another service, **no execution path may read, write, export data, or create unauthorized side effects**. A system is secure only when every decision and enforcement point obeys the same policy with no bypass paths.
