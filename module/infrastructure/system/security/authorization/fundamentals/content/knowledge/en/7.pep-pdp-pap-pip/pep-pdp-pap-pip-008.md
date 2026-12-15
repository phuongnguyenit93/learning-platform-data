# Trust Boundary Between PEP and PDP — Trust Boundaries in Authorization Decisions

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions rely on **principal, action, resource, and context**. The **PEP PDP PAP PIP** chapter explains the components participating in deciding and enforcing authorization. This lesson focuses on a particularly critical boundary: **what data does PEP send to PDP, how much does PDP trust that data, and how does PEP trust the returned result?**

After this lesson, you will be able to:

1. Distinguish the duties of **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, **Policy Administration Point (PAP)**, and **Policy Information Point (PIP)**.
2. Identify trust boundaries as principals travel from client to PEP and from PEP to PDP; determine where identity and attribute sources must be verified.
3. Design PEP–PDP request/response contracts with clear action, resource, tenant, version, context, and traceability data.
4. Secure PEP–PDP connections, control calling services, and prevent spoofing, cross-context decision reuse, tenant leaks, and **fail open** when PDP is unavailable.
5. Enforce outcomes on the server, integrating RBAC, ABAC, object-level permissions, auditing, and cross-boundary testing.

## 1. What Roles Do PEP, PDP, PAP, and PIP Play?

An authorization model commonly divides responsibilities across several components:

| Component | Responsibility | Example in a Document System |
| --- | --- | --- |
| **PEP (Policy Enforcement Point)** | Intercepts requests, sends required authorization info, **enforces** decisions | API checks permission before returning a file or updating a document |
| **PDP (Policy Decision Point)** | Evaluates policies against subject, action, resource, and context to reach a decision | Authorization service returns **PERMIT** or **DENY** |
| **PAP (Policy Administration Point)** | Manages, modifies, approves, and publishes policies | Tool managing RBAC/ABAC rules and policy versions |
| **PIP (Policy Information Point)** | Supplies attributes, relationships, and facts needed by PDP | Store of memberships, ACLs, ownership, document states |

**PEP is where an action is allowed or blocked.** PDP may return the exact right answer, yet if PEP ignores it, permissions are still bypassed. Conversely, PEP must never infer that an error response or unmatched PDP rule grants access.

In brief:

~~~text
Client -> PEP: "I want to read document doc-72"
PEP -> PDP: "Is principal usr-42 allowed document.read on doc-72?"
PDP -> PEP: "DENY"
PEP -> Client: Reject, do not return document contents
~~~

This model is a **logical separation of duties**. PEP and PDP may live in the same process as a library, or as two separate services over a network. When separated into two services, **the connection between them becomes an exploitable trust boundary**.

## 2. What Does the Trust Boundary Between PEP and PDP Mean?

A **trust boundary** is where data or control crosses from a domain of one trust level into another. At each boundary, specify: who sends the data, which source verified it, which parts the receiver may trust, and who is responsible for further checks.

~~~mermaid
flowchart LR
    C["Untrusted client / caller by default"]
    subgraph A["Application Domain"]
      PEP["PEP: API, middleware, or service"]
      DATA["Resource store"]
    end
    subgraph Z["Authorization Decision Domain"]
      PDP["PDP: policy engine"]
      PIP["PIP: attribute source"]
      PAP["PAP: policy management"]
    end
    C -->|"Request, token, self-asserted parameters"| PEP
    PEP -->|"Decision request: authenticated channel"| PDP
    PDP -->|"Query authoritative data"| PIP
    PAP -->|"Approved / published policies"| PDP
    PDP -->|"Decision and enforcement obligations"| PEP
    PEP -->|"Access only after valid PERMIT"| DATA
~~~

Three distinct boundaries exist even within a single request flow:

1. **Client → PEP:** clients can alter URLs, bodies, and headers. PEP must authenticate the user/service, derive a trustworthy principal, and never treat client-supplied roles or user IDs as truth.
2. **PEP → PDP:** PDP must verify the request comes from an **authorized calling PEP**; it must also know which fields PEP verified versus which must be re-checked with PIP. PEP must likewise verify the response genuinely came from a trusted PDP for the **exact request**.
3. **PDP → PIP/PAP:** a PDP called by a valid PEP can still decide wrongly if permission facts or policies are spoofed, cross-tenant, stale, or tampered with. Data sources and policy release pipelines also require access control.

The trickiest point is that **the identity of the service calling PDP and the identity of the end user being authorized are two different things**. For instance, the **service actor** is **documents-api**, whereas the **effective principal** under evaluation is user **usr-42**. Authenticating documents-api to PDP does not automatically prove what it asserts about usr-42 is true. Trust in user assertions depends on how documents-api is designed, controlled, and monitored.

## 3. Sample Flow Across Trust Boundaries

Suppose user **usr-42** wants to read document **doc-72** in tenant **org-a**. PEP resides in **documents-api**; PDP is **authorization-service**; PIP supplies memberships and ACLs.

~~~mermaid
sequenceDiagram
    participant U as User / Client
    participant E as PEP: documents-api
    participant D as PDP: authorization-service
    participant I as PIP: membership / ACL
    participant R as Resource store

    U->>E: GET /tenants/org-a/documents/doc-72 + token
    E->>E: Verify token and map usr-42
    E->>R: Load doc-72 metadata and real tenant
    R-->>E: doc-72 belongs to org-a, version=9
    E->>D: Request authorization check over authenticated PEP channel
    D->>D: Authenticate PEP calling service
    D->>I: Look up membership, grants, and policy attributes
    I-->>D: Verified attributes
    D-->>E: PERMIT or DENY + constraint metadata
    alt Valid PERMIT, matching inputs, obligations fulfilled
        E->>R: Read resource at checked version/scope
        R-->>E: Permitted contents
        E-->>U: Return permitted data
    else DENY, error, or unable to verify
        E-->>U: Block request
    end
~~~

Initial authentication primarily answers **who the request's principal is**. PEP-to-PDP authentication answers **which service is permitted to request decisions**. PDP's decision then answers **whether the principal may perform the action on the resource in the matching context**.

Skipping any of these three questions can open a privilege-bypass path even if the remaining components are built properly.

## 4. Threats When Data Crosses Boundaries

| Scenario | Problem | Design Mitigation |
| --- | --- | --- |
| Client sends **X-User-Id: admin** | PEP or PDP trusts self-asserted user ID | PEP derives principal from verified session/token; PDP trusts assertions only from authorized callers |
| Client sends **X-Role: tenant_admin** | Self-asserted role becomes a grant | Fetch role from authoritative source or use claims verified per policy |
| Client swaps **tenantId** | Cross-organization access | Verify membership, actual resource tenant, and grant scope |
| Unknown service calls PDP directly | Impersonates PEP to query with forged context | Authenticate/authorize **calling services**; restrict PDP network and APIs |
| Token issued for API A used to call PDP | Confused audience or token substitution | Verify issuer, audience, token type, expiry, and credential scope |
| **PERMIT** for resource X applied to Y | Decision applied to wrong request | Bind decision to principal, action, resource, tenant, version, and expiry |
| PDP unresponsive, PEP lets request pass | **Fail open** during timeouts or outages | Block operation without valid **PERMIT**; audit incident state |
| PIP metadata tampered or stale | PDP decides using wrong permission links | Authenticate PIP sources, verify integrity, version, and freshness |
| PEP skips redaction obligation | Conditional decision enforced incompletely | PEP allows only when all mandatory obligations can be applied |
| Unapproved new policy deployed | PDP evaluates flawed grant rule | Enforce PAP access control, reviews, versioning, and release gates |

Controls like **TLS/mTLS** or private networks protect transport and service identity. They **do not automatically make client-supplied business attributes trustworthy**. Both the origin and construction of data fed to PDP must be protected.

## 5. Where Should PEP Source Authorization Request Fields?

A PDP request contract should clarify both **values** and **trustworthy sources** for each field.

| Field | Example | Trustworthy Source |
| --- | --- | --- |
| **principal** | User **usr-42** | Verified session/token and internal mapping |
| **actor** | Service **documents-api-prod** | PEP workload/service identity authenticated by PDP |
| **action** | **document.read** | Fixed server-side mapping from route and operation |
| **resource.id** | **doc-72** | May come from URL, but must resolve exact server resource |
| **resource.tenantId** | **org-a** | Resource metadata in database or authoritative PIP |
| **resource.version** | **9** | Version/ETag from trusted data store |
| **context.tenantId** | **org-a** | Tenant verified by PEP against membership; never raw header alone |
| **context.authnLevel** | **mfa** | Verified authentication level for current session |
| **requestId** | **req-204** | Server-generated correlation ID |

Example internal request:

~~~json
{
  "schemaVersion": 1,
  "requestId": "authz-204",
  "actor": {
    "kind": "service",
    "id": "svc-documents-api-prod"
  },
  "principal": {
    "kind": "user",
    "id": "usr-42"
  },
  "action": "document.read",
  "resource": {
    "type": "document",
    "id": "doc-72",
    "tenantId": "org-a",
    "version": 9
  },
  "context": {
    "activeTenantId": "org-a",
    "authenticationLevel": "mfa",
    "requestedAt": "2026-11-28T10:00:00Z"
  }
}
~~~

This is an **illustrative contract between two controlled services**. It is not JSON that public clients may send straight to PDP while claiming to be **documents-api-prod**. PDP must verify the real caller from connection/credentials; if an actor object also appears in the payload, verify it **matches the authenticated transport identity**.

**Avoid putting end-user access tokens into logs or PDP requests unnecessarily.** Designs may pass a PEP-verified principal ID, signed assertions, or let PDP verify an identity proof scoped to PDP's audience. Each choice carries trade-offs in trust, privacy, and operations.

### 5.1. Two Ways to Control Attribute Provenance

**Approach A — PDP trusts assertions from authenticated, authorized PEPs.** PEP verifies the user, loads resource metadata, and passes attributes. PDP accepts assertions strictly from permitted PEPs conforming to schema and scope rules.

Benefits are fewer reverse lookups and lower latency. The risk is that a compromised or buggy PEP could assert false owners, tenants, or roles to fool PDP. Strong reviews, restricted PEP identities, and strict data-contract tests are required.

**Approach B — PDP re-fetches critical attributes via PIP.** PEP passes principal ID, action, and resource ID; PDP fetches membership, owner, tenant, classification, or grants from authoritative sources. This reduces reliance on PEP business assertions at the cost of extra latency, PIP dependencies, and state sync.

Real systems often **combine** both: PEP authenticates users and sets actions; PDP authenticates the PEP service and fetches sensitive relationships/attributes from PIP. Final designs need clear contracts defining who verifies which attribute and freshness thresholds.

### 5.2. Actions Must Be Normalized Server-Side

Strings like **read**, **get**, **view**, and **download** may carry distinct permission semantics. Do not pass raw HTTP verbs and leave PDP guessing permissions from URL paths. PEP should map endpoints to explicit business actions, e.g.:

| Endpoint | Action |
| --- | --- |
| GET /documents/:id | **document.read** |
| GET /documents/:id/download | **document.download** |
| POST /documents/:id/share | **document.share** |
| DELETE /documents/:id | **document.delete** |

Normalized actions allow PDP to apply a consistent permission matrix and prevent new routes from slipping past checks.

## 6. Authenticating and Authorizing the PEP–PDP Connection

A remote PDP may serve as a shared decision point across many services. Never assume "requests from the internal network" are automatically valid.

**Core control layers:**

1. **Authenticate calling service:** use mTLS, workload identity, or service access tokens. Actually verify PEP identity, not merely that a certificate exists or a token decodes.
2. **Authorize PEP:** only registered services may call corresponding PDP endpoints; restrict which PEPs can query which systems/tenants or resource types.
3. **Channel protection:** protect transport integrity and confidentiality. With mTLS, verify identity against registered SAN/workload identifiers and trusted anchors; with JWTs, check signature, issuer, audience, expiry, and scope.
4. **Bind assertions:** if principal/actor appears in the payload, prevent payloads from spoofing or overriding the transport-authenticated identity.
5. **Schema and input bounds:** validate action, resource type, ID, tenant, enums, payload size, deadlines, and required fields.
6. **Separate PAP/PDP/PIP permissions:** permission to query PDP for decisions must not grant permission to edit policies, update grants, or query another tenant's private records.

mTLS is only an example; in-process calls do not need mTLS between caller and library. However, passed objects must still be built from verified, normalized data. Even when the policy engine runs in-process, a **data trust boundary still exists** between raw HTTP requests and trusted authorization inputs.

### 6.1. Why Authenticating the PEP Service Alone Is Not Enough

Suppose PDP verifies the caller is **orders-api-prod**, which sends:

~~~json
{
  "principal": {"id": "usr-admin"},
  "action": "order.delete",
  "resource": {"id": "order-900", "tenantId": "other-tenant"}
}
~~~

Seeing **orders-api-prod** on the wire does not prove **usr-admin** logged in, which tenant **order-900** belongs to, or that this service may assert a user from another tenant. PDP must enforce trust policies on orders-api-prod assertions or verify those facts independently. Without trustworthy evidence for critical attributes, the outcome cannot be **PERMIT**.

## 7. PDP Responses Must Bind to the Exact Request

Suppose PDP permits **usr-42** to read **doc-72**, yet PEP mistakenly uses that response to let **usr-43** delete **doc-73**. Even a genuine **PERMIT** from a real PDP creates a vulnerability if applied out of context.

Illustrative response:

~~~json
{
  "schemaVersion": 1,
  "requestId": "authz-204",
  "decision": "PERMIT",
  "policyVersion": "policy-v17",
  "resourceVersion": 9,
  "obligations": [
    {
      "type": "redact_fields",
      "fields": ["internalNotes"]
    }
  ]
}
~~~

PEP must verify the response arrived over a trusted PDP channel, matches the **in-flight request**, matches the target resource/version or protocol fingerprint, and that all mandatory **obligations** can be executed.

**A request ID is a correlation token, not a cryptographic signature.** Comparing a request ID string alone proves no integrity if the channel or caller is compromised. Combine authenticated channels, pending-request tracking, and contract-level input/decision binding checks.

### 7.1. Obligations and Advice

A PDP may return extra conditions such as **show only specific fields**, **mask data**, **download quotas**, or **additional auditing**. If policy marks these as **mandatory obligations**, PEP must not ignore them and return full data when unable to comply.

Distinguish mandatory **obligations** from optional **advice** per the engine used. A PEP that does not understand or cannot safely apply a mandatory obligation must **deny** or follow defined failure protocols; never silently degrade to an unconditional permit.

### 7.2. Resources Can Change After a Decision

An evaluation for **doc-72 version 9** may no longer hold if the document moves tenants, changes owner, alters classification, or loses share access before execution.

For writes or deletes, execute authorization checks and mutations inside an appropriate transaction/conditional update. For reads, ensure returned data matches the evaluated version/scope or re-check upon state changes. This is the **time-of-check to time-of-use (TOCTOU)** issue; a **PERMIT** does not stay valid indefinitely nor apply across arbitrary resource versions.

## 8. TypeScript Example: PEP Safely Enforcing Decisions

The following depicts PEP inside a document-read API. Dependent functions are illustrative interfaces; auth middleware must build **VerifiedUser** from valid sessions/tokens, and the PDP client must use a trusted, service-authenticated connection.

~~~typescript
type VerifiedUser = {
  id: string;
  active: boolean;
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  version: number;
};

type AuthzInput = {
  requestId: string;
  actorServiceId: string;
  principalId: string;
  action: "document.read";
  resource: {
    id: string;
    tenantId: string;
    version: number;
  };
};

type PdpResponse = {
  requestId: string;
  decision: "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
  resourceVersion: number;
  policyVersion: string;
  obligations?: Array<{
    type: string;
    fields?: string[];
  }>;
};

type Request = {
  documentId: string;
  requestedTenantId: string;
};

type Result =
  | { status: 200; document: unknown }
  | { status: 403 | 404 | 503 };

interface TrustedServices {
  authenticatedUser(): Promise<VerifiedUser | null>;
  hasActiveMembership(userId: string, tenantId: string): Promise<boolean>;
  getDocumentMeta(id: string): Promise<DocumentMeta | null>;
  readDocumentAtVersion(id: string, version: number): Promise<unknown | null>;
  newRequestId(): string;
  // PDP client authenticates the PDP server and proves calling service identity.
  decide(input: AuthzInput): Promise<PdpResponse>;
  redactKnownFields(document: unknown, fields: string[]): unknown;
  audit(event: Record<string, unknown>): void;
}

async function readProtectedDocument(
  request: Request,
  services: TrustedServices
): Promise<Result> {
  const user = await services.authenticatedUser();
  if (!user?.active) return { status: 403 };

  const document = await services.getDocumentMeta(request.documentId);
  if (!document || document.tenantId !== request.requestedTenantId) {
    return { status: 404 };
  }

  if (!await services.hasActiveMembership(user.id, document.tenantId)) {
    return { status: 404 };
  }

  const input: AuthzInput = {
    requestId: services.newRequestId(),
    actorServiceId: "svc-documents-api-prod",
    principalId: user.id,
    action: "document.read",
    resource: {
      id: document.id,
      tenantId: document.tenantId,
      version: document.version
    }
  };

  let decision: PdpResponse;
  try {
    decision = await services.decide(input);
  } catch {
    services.audit({
      requestId: input.requestId,
      principalId: user.id,
      action: input.action,
      decision: "DENY",
      reason: "pdp_unavailable"
    });
    return { status: 503 }; // Refuse execution when PDP is unavailable.
  }

  const decisionMatches =
    decision.requestId === input.requestId &&
    decision.resourceVersion === input.resource.version &&
    typeof decision.policyVersion === "string" &&
    decision.policyVersion.length > 0;

  if (!decisionMatches || decision.decision !== "PERMIT") {
    return { status: 403 };
  }

  // Only support explicitly defined redaction obligations.
  const obligations = decision.obligations ?? [];
  if (obligations.some(item =>
    item.type !== "redact_fields" || !Array.isArray(item.fields)
  )) {
    return { status: 403 };
  }

  // Load exact evaluated version; do not return mutated state.
  const content = await services.readDocumentAtVersion(
    document.id,
    document.version
  );
  if (content === null) return { status: 404 };

  const fields = obligations.flatMap(item => item.fields ?? []);
  const safeContent = services.redactKnownFields(content, fields);

  services.audit({
    requestId: input.requestId,
    principalId: user.id,
    action: input.action,
    resourceId: document.id,
    tenantId: document.tenantId,
    decision: "PERMIT",
    policyVersion: decision.policyVersion
  });

  return { status: 200, document: safeContent };
}
~~~

**Limitations of the example:** It illustrates the logical PEP contract without implementing token verification, mTLS setup, runtime schema validation, or DB transactions. In production, validate PDP responses against schemas so runtime payloads cannot be mis-typed. **redactKnownFields** must use a valid field allowlist and handle unknown fields safely. If data or permissions can change between evaluation and return, **readDocumentAtVersion** must actually guarantee that invariant via datastore, snapshot, or equivalent mechanism.

Never accept a client-supplied boolean **true** in place of a PDP response. Nor take **actorServiceId** from a public header: in real systems, actor identity is established by PDP-side service authentication, and payload fields exist solely for cross-checking/auditing.

## 9. Tenant and Object-Level Permissions: Never Lose Context When Calling PDP

Suppose **usr-42** holds role **editor** in **org-a**, yet only **viewer** in **org-b**. Document **doc-72** actually belongs to **org-b**.

Common bug: PEP receives path **/tenants/org-a/documents/doc-72**, sends PDP **tenant=org-a** from the URL, PDP sees the user is editor in org-a and lets them edit doc-72. Both PEP and PDP ignored the **resource's real tenant**.

The correct sequence includes:

1. PEP authenticates the principal and verifies the selected tenant is valid for that principal.
2. PEP or PDP/PIP retrieves the **real tenant of doc-72** from an authoritative source.
3. Policy rules cross-check principal, action, membership, resource, tenant, and ABAC conditions.
4. If the resource belongs to org-b, org-a's editor role cannot grant actions in org-b.
5. Cross-tenant sharing must go through **explicitly defined policies**, never ad-hoc headers or references.

| Scenario | Expected Outcome |
| --- | --- |
| User has edit permission in org-a, edits org-a document | Can be **PERMIT** if other conditions pass |
| Same user edits org-b document while holding only viewer there | **DENY** |
| PEP sends resource tenant from header yet DB confirms another tenant | **DENY**, report contract error, or re-evaluate trusted data |
| Client changes **X-User-Id** to admin | No privilege escalation |
| Service calls PDP on behalf of user without delegation context | Must not auto-permit |

**Object-level authorization** always requires checking the exact target resource, especially on read/delete-by-ID, export, file download, and collection queries. Checking only broad roles leaves systems vulnerable to **BOLA/IDOR**.

### 9.1. Acting on Behalf of a User

In async workflows, the caller may be **report-worker** while the effective principal is **usr-42**. PDP needs to know **who is calling**, **who is represented**, **delegation scope**, and **tenant** to prevent **confused deputy** attacks where a privileged service performs an action the user lacks rights to trigger.

PDP must not accept an unverified **effectiveUserId** string as delegation proof. Use token exchange, delegated tokens, or trusted internal mechanisms with clear scope and lifetime. PEP and workers must preserve full context for PDP evaluation and auditing.

## 10. Unavailable PDP, Bad Data, and Decision Caching

A secure trust boundary must define behavior when PDP or PIP malfunctions.

| Condition | PEP Handling |
| --- | --- |
| PDP returns valid **PERMIT**, matches request, obligations fulfilled | Allow strictly within evaluated scope |
| PDP returns **DENY** | Block action |
| PDP returns **NOT_APPLICABLE** | **Deny by default** |
| PDP returns **INDETERMINATE** | **Fail closed**, block action |
| PDP timeout, TLS failure, expired service token | Never treat error as permit; block and emit operational alert |
| PDP returns malformed schema, missing request binding, or missing policy metadata | Do not execute; log contract error |
| Unable to load trusted tenant, ACL, or resource state | Never infer permit from missing data |
| Cache holds permit yet resource version changed | Do not reuse stale result |

**Fail closed** is a security behavior at PEP: return no protected data and execute no mutations without a trustworthy permit decision. The HTTP response may be **403**, **404** (hiding existence), or **503** (authorization service failure) per API contract, yet never leak protected data due to a missing PDP.

### 10.1. Properly Scoped PDP Result Caching

Caching lowers latency for frequent PDP calls, yet cache keys must cover **every factor affecting permissions**. Typically this includes principal, actor/delegation, action, resource, tenant, resource version/attributes, policy version, and relevant context conditions.

Never key solely on **resourceId** to serve a permit to every user. Never reuse a **document.read** decision for **document.delete**. Never assume a permit in tenant A holds in tenant B.

Cache lifetimes must reflect membership freshness, grant revocation, account state changes, resource transfers, and policy updates. When immediate updates are needed, use invalidation/versioning or re-query PDP/PIP per design. Enabling an **offline permit cache** during PDP outages is a **deliberate security exception** requiring threat modeling and tight bounds; never enable it automatically on sensitive operations.

### 10.2. Performance and Availability Bounds

Network calls to PDP add latency and operational dependencies. Apply clear timeouts, circuit breakers, bounded retries, and error-rate telemetry. Retries must avoid retry storms against PDP; read-only authorization checks can typically be retried while preserving exact context and outcomes.

Some deployments move PDP to a **sidecar** or in-process library to cut latency. That shifts connection topology, while PEP must still validate inputs and enforce outputs; policy versioning, bundle distribution, and data freshness still require management.

## 11. PAP and PIP Also Affect the Trust Boundary

The PEP–PDP boundary cannot protect permissions if the **policies** or **attributes** used by PDP are tampered with.

**PAP:** enforce authorization on who/what edits rules, require approvals for sensitive edits, version artifacts, monitor rollouts, and support controlled rollbacks. PEP's right to **evaluate policies** must never imply right to **modify policies**. Verify signatures/integrity of policy bundles delivered across untrusted infrastructure.

**PIP:** protect membership, role, ownership, resource classification, and tenant state data. When PDP queries PIP, authenticate PIP, constrain query scopes, and confirm data belongs to the **right tenant**. Unverified attributes must never silently default to permissive values.

**Policy version:** PEP may send input in schema v2 while PDP still expects schema v1. Verify compatibility and enforce rejection/recovery rules upon mismatch. Never interpret an unrecognized field as agreement to grant access.

## 12. Auditing and Cross-Service Decision Observability

Useful audit records answer **who requested**, **which PEP forwarded**, **which PDP evaluated**, **what data/policy was used**, **final decision**, and **whether the action executed**.

| Field | Example | Purpose |
| --- | --- | --- |
| **requestId / traceId** | authz-204 | Join PEP, PDP, and PIP logs for one operation |
| **actorServiceId** | svc-documents-api-prod | Trace which PEP called PDP |
| **principalId / effectivePrincipalId** | usr-42 | Trace evaluated subject |
| **action** | document.read | Distinguish read/edit/delete permissions |
| **resourceType/resourceId/tenantId** | document/doc-72/org-a | Trace scope |
| **decision / reason** | DENY / tenant_mismatch | Explain block |
| **policyVersion** | policy-v17 | Reproduce applied rules |
| **resourceVersion** | 9 | Cross-check data state at evaluation time |
| **enforcementOutcome** | blocked / returned_redacted | Separate decision from actual outcome |

Additional telemetry like PDP latency, PIP source, cache hit state, and contract error codes can be captured as needed. **Never log raw access tokens, cookies, private keys, sensitive resource contents, or full identity assertions unnecessarily.** Restrict log read access and set appropriate retention limits.

PDP logging **PERMIT** does not guarantee PEP returned data; PEP might still fail to load the resource or enforce an obligation. Audits must therefore distinguish **decision outcome** from **enforcement/execution outcome**.

## 13. PEP–PDP Boundary Test Matrix

Set up a test environment with two users (**usr-42**, **usr-99**), two tenants (**org-a**, **org-b**), two documents with different owners, one PEP **documents-api**, and one PDP **authorization-service**. Enable request-ID auditing to cross-check both sides.

| Test Case | Expected Result |
| --- | --- |
| Client sends **X-User-Id: usr-42** while auth token is usr-99 | PEP uses only verified user, ignores header |
| Client modifies role in body to **tenant_admin** | No privilege escalation |
| Service lacking valid PEP identity calls PDP directly | PDP rejects caller prior to evaluation |
| Real PEP sends actorId differing from authenticated workload identity | PDP rejects inconsistent payload |
| Service token has wrong audience/issuer or is expired | Cannot invoke PDP as a trusted PEP |
| PEP sends **document.update** with only **document.read** grant | **DENY** |
| Resource ID belongs to org-b while path says org-a | org-a role/grant not applied to org-b resource |
| PDP returns **PERMIT** for a different request or resource version | PEP rejects mismatched result |
| PDP returns **NOT_APPLICABLE** or **INDETERMINATE** | PEP denies |
| PDP timeout or invalid certificate | PEP does not execute; logs failure audit/telemetry |
| PDP returns obligation unknown to PEP | PEP refuses to serve unauthorized data |
| Grant revoked while cache still holds permit | Outcome honors freshness/revocation policy; no stale permit used |
| Resource moved to another tenant after evaluation | Read/write constrained by version or re-checked |
| Policy updated by account lacking PAP rights | Change rejected; PDP never loads unapproved policy |
| Worker calls delete on user's behalf with read-only scope | **DENY**, audit preserves both actor and effective user |

Run tests at **server/API and internal channels**, not merely inspecting hidden UI buttons. Test bypass paths like direct file downloads, object storage pre-signed URLs, GraphQL, batch APIs, background jobs, gateway routes, and unregistered endpoints.

## 14. Case Study Exercise: Right PDP, Still Vulnerable

**Context:** A company runs **orders-api** (PEP) and **authz-service** (PDP). User **usr-77** holds role **viewer** in tenant **north**, and **editor** in tenant **south**. Order **order-11** belongs to north. Currently PEP:

- Reads principalId from header **X-User-Id**.
- Reads tenantId from URL without looking up the order's actual tenant.
- Sends payloads to PDP over HTTPS without authenticating calling service identity.
- On PDP timeout, lets the route handler continue to avoid user errors.
- Upon receiving **PERMIT**, skips checking request ID, action, or resource state before updating.

Answer:

1. Which trust boundaries are broken, and why is one-way HTTPS insufficient?
2. If the client sends **X-User-Id: usr-admin**, how might PDP falsely return **PERMIT**?
3. If the user is editor in south, does sending **tenantId=south** for north's **order-11** grant edit rights in north?
4. When PDP times out, how must PEP protect the resource?
5. If a **PERMIT** for **order-11** gets misapplied to **order-12**, what bindings or checks are needed?
6. If PDP relies on order metadata sent by PEP, what helps reduce the risk of PEP supplying wrong owner/tenant?
7. What should audits record to distinguish network errors, missing permissions, and an authorized request whose update failed?

**Suggested Answers:**

1. Client→PEP is broken by trusting self-asserted headers; PEP→PDP lacks caller authentication; response path fails to bind decisions; PDP timeout turns into permit. HTTPS encrypts transport and typically authenticates the server, yet does not prove calling service identity or user attribute provenance.
2. PDP may believe usr-admin is the real subject and grant admin rights to the caller; PEP must derive principal from verified auth proofs, and PDP must restrict assertions to authenticated, authorized PEPs.
3. No. Compare the order's real tenant, current membership, and per-tenant permissions. Roles in south grant nothing in north.
4. **Fail closed**: block execution, log incident, and return an API-appropriate error code; never allow simply because PDP errored.
5. Bind to the pending request and principal, action, resource, tenant, version/relevant attributes; use trusted channels and guard against data mutation between check and write.
6. Have PDP/PIP independently fetch critical metadata from authoritative sources, or establish strict assertion contracts backed by reviews and tests; never trust unverified tenant claims.
7. Log service actor, principal/effective user, action, resource, tenant, request ID, policy version, PDP decision/reason, PEP final decision, and execution outcome; omit credentials.

## Key Takeaways

**The trust boundary between PEP and PDP governs service identity, authorization data, and decision outcomes.** PEP authenticates the calling subject and enforces decisions; PDP must accept calls only from authorized PEPs and evaluate trustworthy attributes. A **PERMIT** applies strictly to the **matching principal, action, resource, tenant, context, and relevant version**, and PEP must fulfill mandatory obligations. When data is missing, results mismatch, or PDP fails, systems protect resources via **deny by default** and **fail closed**. Properly separating PEP/PDP/PAP/PIP duties, testing boundaries, managing policies, and auditing across services catches access flaws before they become incidents.
