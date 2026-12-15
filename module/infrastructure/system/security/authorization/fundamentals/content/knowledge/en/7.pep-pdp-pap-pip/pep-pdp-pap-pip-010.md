# AuthZEN and Policy APIs: Connecting PEP, PDP, PAP, and PIP

Suppose a document management application must decide: *May Lan, currently logged into tenant A, edit draft document `doc-42`?* Checking access requires identity data, tenant roles, per-document permissions, and current state. If every service invents its own way of asking permission questions and interpreting answers, the system quickly develops inconsistent policies.

**AuthZEN** is an initiative standardizing interoperability between a **Policy Enforcement Point (PEP)** and a **Policy Decision Point (PDP)**. Through the **Authorization API**, enforcement components can ask *which subject may perform which action on which resource in which context* and receive decisions over a uniform interface. **Policy API** commonly refers to policy administration interfaces: creating, validating, approving, versioning, and deploying rules. These two interface families serve distinct tasks and need separate permission boundaries.

This lesson belongs to the **PEP PDP PAP PIP** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It links authentication with authorization, RBAC, ABAC, object- and tenant-level rights, server-side enforcement, policy management, auditing, and testing access vulnerabilities.

> **Standards Scope:** As of November 2026, **OpenID AuthZEN Authorization API 1.0** is an OpenID Foundation Final Specification, approved in January 2026. This lesson uses the core components and fields from that specification; illustrative policy administration structures, business attributes, and custom application obligations are explicitly noted as illustrative.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the roles of **PEP, PDP, PAP, and PIP** and trace an authorization decision flow.
- Explain what AuthZEN standardizes and what still depends on the policy engine and application.
- Send **Access Evaluation** requests with `subject`, `action`, `resource`, and `context`, and interpret `decision` under the AuthZEN 1.0 contract.
- Distinguish decision-query APIs from **policy administration APIs**; specify who may edit policies and how to deploy safely.
- Implement server-side PEP, enforce tenant and object boundaries, handle timeouts/errors **fail closed**, and prevent TOCTOU.
- Analyze batch evaluation, authorized search, PIP attributes, auditing, caching, and integration test matrices.

## 2. How PEP, PDP, PAP, and PIP Work Together

| Component | Full Name | Responsibility |
| --- | --- | --- |
| **PEP** | Policy Enforcement Point | Blocks or allows operations **on the execution path**; sends evaluation requests, receives decisions, applies obligations and data constraints |
| **PDP** | Policy Decision Point | Evaluates policies based on subject, action, resource, and context; returns decisions |
| **PAP** | Policy Administration Point | Governs policy lifecycle: authoring, review, approval, versioning, release, rollback |
| **PIP** | Policy Information Point | Supplies or assists in looking up trustworthy attributes: membership, role, owner, classification, status, etc. |

For example, a logged-in user calls `PATCH /tenants/A/documents/doc-42`. PEP is the document service; PDP evaluates policies; PIP can provide memberships/roles; PAP is where authorized admins approve `document:update` rules.

```mermaid
flowchart TD
    C["Client sends request"] --> AU["Authentication: verify identity"]
    AU --> PEP["PEP at API / service"]
    PEP -->|"AuthZEN: subject, action, resource, context"| PDP["PDP: evaluate permissions"]
    PIP["PIP: membership, role, state, ACL"] -->|"Trusted attributes"| PDP
    PAP["PAP: author, review, deploy policies"] -->|"Published policy"| PDP
    PDP -->|"decision true/false, optional context"| PEP
    PEP --> EN{"Permitted and conditions satisfied?"}
    EN -- "Yes" --> DATA["Query / update exact tenant, object, version"]
    EN -- "No" --> DENY["Deny safely"]
    DATA --> RESP["Valid response + audit"]
    DENY --> LOG["Audit/telemetry per policy"]
```

**Note:** Authentication verifies who sent the request; holding a valid identity does not automatically grant permission to perform an action. Likewise, PDP decisions **do not enforce themselves**: PEP must block denied requests and protect real data operations. PAP does not sit on ordinary request paths; it supplies policies for PDP to evaluate. PIP may be embedded inside PDP or run as a standalone attribute service.

### Control Plane vs. Data Plane

- **Control plane:** PAP manages, tests, and publishes policies; APIs modifying roles or policies need separate administrative authorization.
- **Decision plane:** PEP queries PDP for decisions; AuthZEN focuses on this communication interface.
- **Enforcement/data plane:** PEP together with repositories/databases actually restricts data rows, fields, and actions; audits record outcomes.

A policy administration API must never share open access rights with a decision-query API. A caller permitted to ask `can_read` does not thereby hold permission to create an `allow_all` rule.

## 3. What Does AuthZEN Cover and Not Cover?

OpenID AuthZEN standardizes communication between systems **making decisions** and systems **enforcing decisions**. In Authorization API 1.0, key API groups include:

| API | Purpose | Use Case |
| --- | --- | --- |
| **Access Evaluation** | Ask for a single decision for one subject–action–resource | May Lan update `doc-42`? |
| **Access Evaluations** | Ask multiple decisions in one request (batch/boxcarring) | Check edit permissions across 20 documents |
| **Search Subject / Resource / Action** | Find **permitted** subjects, resources, or actions matching criteria | Which documents can Lan read? |
| **PDP metadata/discovery** | Publish configuration and supported endpoints/capabilities | PEP discovers PDP evaluation endpoints |

The specification defines the **exchange model**, endpoint conventions, and message formats, without **mandating** whether engines use RBAC, ABAC, ReBAC, ACLs, or a specific policy language. AuthZEN also does not perform:

- End-user authentication or application session issuance.
- Verifying tenant memberships, owners, or resource labels from databases on the app's behalf.
- Enforcing data filtering, transactions, and write-time version checks.
- Providing a **universal standard API to CRUD and publish all policy types**.
- Defining mandatory schemas for business obligations inside decision `context`.

Therefore, when selecting a product claiming "AuthZEN support", ask **which endpoints, which version, and what conformance level** are supported. Supporting Access Evaluation does not imply Search API, a policy editor, policy rollout, or audit tooling are included.

## 4. Information Model of AuthZEN Authorization API 1.0

An **Access Evaluation** request contains three required fields—`subject`, `action`, `resource`—and an optional `context` field.

| Field | Basic Type/Properties in AuthZEN 1.0 | Meaning |
| --- | --- | --- |
| `subject` | Object with `type`, `id`; optional `properties` | User or machine principal being evaluated |
| `action` | Object with `name`; optional `properties` | Operation to check |
| `resource` | Object with `type`, `id`; optional `properties` | Exact resource the action targets |
| `context` | Optional object, application-defined business schema | Environmental/contextual attributes |
| `decision` (response) | Mandatory Boolean: `true` or `false` | Permit or deny |
| `context` (response) | Optional object | Extra info, potentially reasons, advice, or obligations under custom contracts |

**Pay attention to naming:** In AuthZEN, `action` uses `name`, not `type`; the response returns a **Boolean `decision`**, not string `effect: "PERMIT"` as in some other policy models. Internal code may map `PERMIT ↔ true` and `DENY ↔ false`, yet never confuse wire formats.

### Example Evaluation Request

Suppose the server authenticated user `u-17`, loaded active membership in tenant A, and document `doc-42` owned by that user in state `DRAFT`:

```http
POST /access/v1/evaluation HTTP/1.1
Host: pdp.example.internal
Content-Type: application/json
Authorization: Bearer <pep-to-pdp-token>
X-Request-ID: req-6021

{
  "subject": {
    "type": "user",
    "id": "u-17",
    "properties": {
      "tenant_id": "tenant-A",
      "roles": ["editor"],
      "membership_status": "active"
    }
  },
  "action": {
    "name": "document:update"
  },
  "resource": {
    "type": "document",
    "id": "tenant-A/doc-42",
    "properties": {
      "tenant_id": "tenant-A",
      "owner_id": "u-17",
      "state": "DRAFT",
      "version": 8
    }
  },
  "context": {
    "tenant_id": "tenant-A",
    "request_id": "req-6021"
  }
}
```

**Distinguishing standard vs. illustrative properties:** `subject.type`, `subject.id`, `action.name`, `resource.type`, `resource.id`, and the `properties`/`context` containers belong to AuthZEN; whereas `tenant_id`, `roles`, `membership_status`, `owner_id`, `state`, `version`, and `request_id` inside bodies are **application business schemas**. AuthZEN defines no universal security meaning for those keys.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: req-6021

{
  "decision": true
}
```

Here, `decision: true` means PDP approved the operation given **the evaluated attributes and policies**. PEP must still ensure tenant, owner, state, and version do not change in ways that make the write violate policy.

### Avoiding Identifier Collisions Across Tenants

`resource.id` identifies resources within `resource.type`. If the database only guarantees `doc-42` is unique **per tenant**, the system needs a unique, consistent encoding such as `tenant-A/doc-42` or global resource identifiers understood identically by PEP and PDP. Putting tenant in `context` is **insufficient** if policies and queries could still confuse IDs from different tenants.

For subjects, track which issuer a user ID belongs to when multiple identity providers exist. Never merge colliding `sub` values from different IdPs. Use internally normalized IDs and map issuer–subject in trusted authentication components.

## 5. Distinguishing HTTP Success, Permission Denial, and PDP Failures

This is the most common integration mistake:

| PDP Call Result | Meaning | PEP Behavior |
| --- | --- | --- |
| HTTP `200`, JSON `{"decision": true}` | PDP **permits** | Fulfill mandatory obligations if any, then execute within scope |
| HTTP `200`, JSON `{"decision": false}` | PDP **denies** | **Do not** execute action; app API returns appropriate error (`403`/`404` per policy) |
| HTTP `400` from PDP | Evaluation request has invalid syntax/schema | Do not grant access; fix integration bug |
| HTTP `401`/`403` from PDP | PEP unauthenticated or unauthorized to call PDP | Do not grant access; check service credentials/permissions |
| HTTP `5xx`, timeout, network error | No trustworthy decision | **Fail closed**; emit telemetry and treat as system failure |
| HTTP `200` yet body lacks `decision` or non-Boolean | Invalid response | Never treat as `true`; fail closed and report integration fault |

**Distinguish two HTTP layers:** HTTP between **PEP and PDP** reports transport/handling status of the Authorization API call; HTTP between **application and client** reports the business operation result. A PDP call returning `200` with `decision: false` is a **successful API call whose permission was denied**. Never treat `response.ok === true` as user authorization.

```ts
// WRONG: PDP returns HTTP 200 even when decision=false.
if (pdpResponse.ok) {
  await updateDocument();
}

// RIGHT: grant access only after validating decision === true.
const evaluated = parseAuthZenDecision(await pdpResponse.json());
if (evaluated.decision !== true) {
  throw new ForbiddenError();
}
```

Never default to `ALLOW` when PDP times out, returns malformed bodies, or finds no matching policy. Applications may surface errors as `503 Service Unavailable`, `500`, or another suitable code, while still blocking unauthorized actions.

## 6. Server-Side PEP: Binding Decisions to Real Data

A document update controller must do more than call PDP:

1. **Authenticate** the actor on the server and identify target tenant.
2. **Resolve active tenant principal**; never pull roles from client body.
3. **Load tenant-scoped resource** and policy-relevant attributes.
4. **Query PDP** via AuthZEN with verified subject, action, resource, and context.
5. **Block** whenever `decision !== true` or no valid result arrives.
6. **Execute** the action with tenant, object, state, version, and obligation guards at the right point.
7. **Audit** both the decision and executed effects.

### Illustrative TypeScript Code

```ts
type AuthZenDecision = {
  decision: boolean;
  context?: Record<string, unknown>;
};

function parseAuthZenDecision(value: unknown): AuthZenDecision {
  if (typeof value !== "object" || value === null ||
      !("decision" in value) ||
      typeof value.decision !== "boolean") {
    throw new InvalidPdpResponseError();
  }
  // context if present must also be validated per used schema.
  return { decision: value.decision };
}

async function updateDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // If unauthenticated: 401.
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateUpdateFields(req.body); // Field allowlist for editor.

  const principal = await memberships.findActive({
    tenantId, actorId: actor.id
  });
  if (!principal) throw new ForbiddenError();

  // Query tenant and ID together; never look up document by ID alone.
  const document = await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  let decision: AuthZenDecision;
  try {
    const raw: unknown = await authZenClient.evaluate({
      subject: {
        type: "user",
        id: actor.id,
        properties: {
          tenant_id: tenantId,
          roles: principal.roles,
          membership_status: "active"
        }
      },
      action: { name: "document:update" },
      resource: {
        type: "document",
        id: tenantId + "/" + document.id,
        properties: {
          tenant_id: document.tenantId,
          owner_id: document.ownerId,
          state: document.state,
          version: document.version
        }
      },
      context: { tenant_id: tenantId }
    });
    decision = parseAuthZenDecision(raw);
  } catch (error) {
    // Never turn policy service errors into default ALLOW.
    auditPdpFailure(actor, tenantId, documentId, error);
    throw new ServiceUnavailableError();
  }

  if (decision.decision !== true) {
    await auditDeny(actor, tenantId, documentId, "document:update");
    throw new ForbiddenError();
  }

  // Successful evaluation does not lock state/owner in the database.
  // Write conditionally to prevent TOCTOU and check invariants.
  const changed = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: document.version,
    expectedState: "DRAFT",
    expectedOwnerId: actor.id,
    fields: input
  });
  if (!changed) throw new ConflictError();

  await auditAllow(actor, tenantId, documentId, "document:update");
  return res.status(200).json({ id: changed.id, version: changed.version });
}
```

This is **structurally illustrative code**, not a full library. `authZenClient.evaluate` must actually call an HTTPS endpoint, authenticate PEP to PDP, enforce timeouts, and validate responses. The example assumes **update policy allows only owners in `DRAFT` state**; if shared users are also allowed to edit, `updateIfCurrent` must express the complete grant rather than narrowing policy via an owner-only check.

To avoid errors when permissions change between the PDP call and write commit, transactions must provide the required consistency over **memberships, ACLs, resource state, and version**. Alternatively, place PEP near the database and re-check policy or permission conditions inside the transaction/conditional update. Never assume a Boolean `true` stays valid forever.

### Conditional SQL Update

```sql
UPDATE documents
SET title = :title,
    version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :tenant_id
  AND owner_id = :actor_id
  AND state = 'DRAFT'
  AND version = :expected_version
RETURNING document_id, version;
```

If `RETURNING` yields no rows, the request must not count as a successful write. State, owner, or version may have changed, or the resource was deleted; the server returns an error code matching information-disclosure policy. If permissions depend on memberships or roles that can be revoked concurrently, add constraints or lock/re-check inside the transaction.

## 7. Access Evaluations: Querying Multiple Decisions

When a page lists multiple documents, PEP may need to know which objects the user may read, edit, or export. Authorization API 1.0 supports **Access Evaluations** to send multiple evaluations in one request (also known as **boxcarring**).

Illustrative example:

```http
POST /access/v1/evaluations HTTP/1.1
Host: pdp.example.internal
Content-Type: application/json
Authorization: Bearer <pep-to-pdp-token>

{
  "subject": { "type": "user", "id": "u-17" },
  "action": { "name": "document:read" },
  "context": { "tenant_id": "tenant-A" },
  "evaluations": [
    {
      "resource": { "type": "document", "id": "tenant-A/doc-1" }
    },
    {
      "resource": { "type": "document", "id": "tenant-A/doc-2" }
    },
    {
      "resource": { "type": "document", "id": "tenant-A/doc-3" }
    }
  ]
}
```

Response:

```json
{
  "evaluations": [
    { "decision": true },
    { "decision": false },
    { "decision": true }
  ]
}
```

Each response element corresponds to one evaluation **in the exact same order**. Top-level `subject`, `action`, and `context` act as defaults for each evaluation item unless overridden inside that item. Before returning data, PEP selects only permitted resources and continues applying tenant/object scoping.

**Controls required:** limit batch size, enforce timeouts, handle partial errors, track policy/attribute versions and freshness, and map outcomes strictly by index order. Never grant the whole batch because one decision is `true`. For large lists, consider Search APIs or policy-driven query predicates to avoid N+1 calls.

## 8. Search API: Finding Permitted Objects

AuthZEN 1.0 also describes **Search APIs** to discover subjects, resources, or actions satisfying policy, for example:

- **Resource Search:** "Which documents may Lan read?"
- **Action Search:** "Which actions may Lan perform on `doc-42`?"
- **Subject Search:** "Which principals may view `doc-42`?"

Resource Search can express the question by omitting `resource.id` in the request per the Search endpoint schema. This is an interface for **discovering permitted sets**, not an API for querying document contents; detailed data must still come from the application while enforcing tenant boundaries.

Illustrative Resource Search payload:

```json
{
  "subject": { "type": "user", "id": "u-17" },
  "action": { "name": "document:read" },
  "resource": { "type": "document" },
  "context": { "tenant_id": "tenant-A" }
}
```

If PDP implements Search API, PEP can fetch permitted IDs and join them with its own queries to return exact documents. Still:

1. **Search does not replace checking source data:** documents may change state/owner after PDP builds the list; usage time must ensure policy still holds.
2. **Do not expose ID sets to actors lacking query rights:** PEP must protect search endpoints, tenant scopes, and metadata.
3. **Paginate safely:** use pagination/tokens defined by Search API; avoid dropping or mixing results when filters/context shift.
4. **Do not assume every PDP supports Search:** it is an optional capability; verify via metadata and product contracts.

For exports, searches, and counts, understand exact semantics: if the source table returns unauthorized rows, simply filtering "viewable" lists in the UI is insufficient. Wherever data is read, counted, aggregated, and exported, corresponding policies must apply.

## 9. PDP Metadata and Interoperability

AuthZEN 1.0 includes a **PDP metadata** mechanism so PEPs discover provided endpoints and capabilities. A PDP supporting metadata may publish JSON at `/.well-known/authzen-configuration`.

Illustrative example:

```http
GET /.well-known/authzen-configuration HTTP/1.1
Host: pdp.example.internal
```

```json
{
  "policy_decision_point": "https://pdp.example.internal",
  "access_evaluation_endpoint": "https://pdp.example.internal/access/v1/evaluation",
  "access_evaluations_endpoint": "https://pdp.example.internal/access/v1/evaluations",
  "search_resource_endpoint": "https://pdp.example.internal/access/v1/search/resource"
}
```

This is an **example of a service supporting all three endpoints**; not every PDP advertises every optional field. When reading metadata, PEP must validate PDP ID and endpoints per spec, trust configuration sources, use HTTPS, and guard against SSRF if endpoint URLs could be influenced by tenants/users. Never blindly fetch arbitrary client-supplied URLs as PDP addresses.

AuthZEN solves interoperability of the **authorization-query interface**; policy portability across different engines still depends on policy languages, data models, relationships, attribute schemas, and deployment workflows. Never interpret "both speak AuthZEN" as "migrate all rules without conversion".

## 10. Policy API: PAP Policy Management vs. PDP Decision Responses

**Policy decision APIs** answer: *"May this user perform this action right now?"* **Policy administration APIs** let authorized operators: *"Author, edit, validate, approve, and publish rules for PDP to evaluate in future queries?"*

| Criterion | Decision API (PEP ↔ PDP, AuthZEN) | Policy Management API (PAP ↔ store/engine) |
| --- | --- | --- |
| Caller | Enforcement services | Specially authorized admin users or services |
| Operations | `evaluate`, `evaluations`, `search` | Draft, validate, test, review, publish, rollback |
| Latency profile | On request hot path; typically needs low latency | Workflow-driven edits; usually involves review/approval |
| Inputs | Subject, action, resource, context | Policy ID, rules, permissions, metadata, version |
| Outputs | Decision and optional context | Version, approval/rollout state, audit |
| Risks | Wrong allow/deny, cross-tenant breach, PDP failure | Bulk rule changes, privilege escalation, unreviewed policies |
| Interface standard | AuthZEN 1.0 defines the APIs above | **No universal policy CRUD syntax specified by AuthZEN 1.0** |

For instance, an organization might design **custom** PAP APIs like:

```http
POST /internal/policies/drafts
POST /internal/policies/drafts/policy-73/validate
POST /internal/policies/drafts/policy-73/test
POST /internal/policies/drafts/policy-73/submit-review
POST /internal/policies/versions/policy-v12/publish
POST /internal/policies/versions/policy-v11/rollback
```

**These endpoints are purely application-defined examples, not standard AuthZEN endpoints.** Specific policy engines may provide REST APIs, Git policy files, Kubernetes CRDs, or custom governance mechanisms.

### Safe Policy Change Workflow

1. **Author rules:** explicitly define subject, action, resource, context, tenant, and validity.
2. **Validate syntax and schema:** reject invalid conditions, nonexistent actions, and attributes lacking trusted sources.
3. **Test against ALLOW/DENY matrices:** verify varied roles, owners, states, cross-tenant requests, and revoked memberships.
4. **Review and separation of duties:** policy editors cannot self-publish sensitive policies when independent reviewers are required.
5. **Version and release:** attach version, run canary/staging rollouts, maintain rollback plans, and monitor system impact.
6. **Audit:** record editor, approver, appropriate diff content, version, and release time.

**PAP also needs authorization**: a tenant A admin may edit policies inside A, never tenant B policies or platform-wide policies without explicit rights. Administrative API paths are critical security surfaces requiring strong authentication and reviews.

## 11. PIP and the Quality of Decision Attributes

AuthZEN standardizes request/response shape, yet decisions are only as accurate as the **trusted attributes**. PIP may provide:

| Attribute | Typical Authoritative Source | Risk |
| --- | --- | --- |
| `subject.id`, issuer | Verified session/token and account mapping | Subject collision across issuers, forged tokens |
| Tenant role | Membership store/IAM | Using another tenant's role or a revoked role |
| Object ACL/grant | Permission DB, owner/share links | Stale grants or resource ownership transfer |
| `resource.state` | Business database | Decisions based on stale state |
| Classification | Server-managed data classification store | Client setting `public` to bypass checks |
| Time/environment rules | Designated trusted sources | Using untrusted timestamps/IPs |

PIP can be queried by PDP at evaluation time, or PEP can load attributes and send them in `properties`. Both styles carry distinct risks:

- **PEP-supplied attributes:** must verify origins and never trust role/owner/state inside client request bodies.
- **PDP-queried PIP:** protect PIP queries, timeouts, tenant binding, freshness, and attribute lookup permissions.
- **Attribute caching:** enforce version/TTL/invalidation policies. Sensitive revocations may require live lookups.

Never accept `tenant_id` in a client JSON request as proof the user belongs to that tenant. A resource belonging to another tenant must still be denied even if PEP populated the target tenant inside `context`.

## 12. Securing PEP–PDP Communication and Error Handling

### Authenticating and Restricting PDP Callers

PEP calls PDP with a **trusted service identity** over HTTPS, using OAuth access tokens scoped to PDP, mTLS, or equivalent mechanisms. Tokens authenticating PEP to PDP differ from end-user tokens in many architectures; never forward user tokens across every service without explicit delegation requirements.

PDP must also restrict **which PEPs may query which tenants, actions, and resources** if required by the system; a service unauthorized for tenant B should not use PDP as an oracle to probe tenant B permissions. External clients must never call PDP directly with self-set `subject.roles = ["admin"]`.

### Fail Closed and Availability

If PDP is unresponsive, returns an error, or sends an invalid body:

```text
No trustworthy decision
  => PEP does not execute sensitive action
  => emit error telemetry (containing no secrets)
  => return appropriate system error to client
  => apply retries/timeouts/circuit breakers without default grants
```

To balance latency and availability, decision caching may be combined with very short TTLs and revocation strategies for select evaluated cases. **Never cache `ALLOW` by `userId` or `action` alone.** Keys must minimally include verified subject/issuer, tenant, action, resource, relevant context, and policy version per application. Caching must never bleed permissions across tenants, and risks when memberships/ACLs/states change must be explicitly bounded.

### Auditing and Protecting Sensitive Info

Decision logs can store `actorId`, `tenantPrincipalId`, `tenantId`, `action`, `resourceType/id`, outcome, `requestId`, timestamp, policy version, and technical errors at appropriate detail. Never log raw access tokens, service credentials, sensitive personal data, or full PIP payloads unnecessarily. Distinguish:

- **Decision audit:** PDP/PEP permission conclusion.
- **Enforcement audit:** whether the action actually executed, was blocked, or hit a state conflict.
- **Policy change audit:** which rules/versions PAP modified.

A `decision: true` does not prove the record updated; requests can fail optimistic locking or mandatory obligations. Logs should accurately reflect real outcomes.

## 13. Decision Context, Advice, and Obligations

AuthZEN 1.0 returns a Boolean `decision` and optionally a `context` object. The spec permits `context` to carry extra info such as reasons, advice, obligations, or step-up authentication hints, yet **does not standardize one unified business schema** for all such data.

Example **application-agreed** extension:

```json
{
  "decision": true,
  "context": {
    "obligations": [
      { "id": "redact_fields", "fields": ["personalPhone"] },
      { "id": "audit_sensitive_read" }
    ],
    "advice": [
      { "id": "display_internal_notice" }
    ]
  }
}
```

This is **not a mandatory AuthZEN schema**. If policy requires redaction before returning data, PEP must recognize, validate, and execute that obligation; **if a mandatory obligation is unsupported, refuse to return data**. Advice is optional guidance; it neither grants access nor mandates enforcement like obligations.

Never expose raw `context` to clients if it reveals internal reasons, rule IDs, owners, or data classifications the actor is not authorized to see. PEP must filter exposed fields via an allowlist. When PDP returns `decision: false`, advice cannot flip the result to permit.

## 14. Integration Testing AuthZEN and Policy APIs

Test data setup:

- Tenant A: Lan is an active `editor`, owner of `doc-A-1` (`DRAFT`); Minh is `viewer`; Hoa is `publisher`.
- Tenant B: holds `doc-B-1`; Lan has no membership in tenant B.
- Documents include `PRIVATE`/`CONFIDENTIAL` classifications, `APPROVED` states, and locked items.
- Update policy permits only `editor` owning a `DRAFT` document; publishing requires separate permissions and valid state.

| Test Case | Condition | Expected |
| --- | --- | --- |
| Valid `PERMIT` | Lan asks `document:update` on `doc-A-1` | PDP returns `200` + `decision:true`; PEP allows if DB still matches |
| Valid `DENY` | Minh asks update on same doc | PDP returns `200` + `decision:false`; PEP blocks |
| Wrong tenant | Lan asks for tenant B document | No read/write of B; no info leaked about B document |
| Wrong object | Lan swaps ID to another user's private doc in A | `decision:false` or lookup denial per architecture |
| Stale resource state | PDP saw `DRAFT`, DB changed to `IN_REVIEW` | Conditional update fails; submitted doc not modified |
| Revoked membership | Disable Lan before request/commit | Denied per revocation effectiveness contract |
| PDP timeout | Client receives no decision | Access denied; app handles system error |
| PDP `401` | Invalid PEP service credential | Not misclassified as normal user DENY; access denied |
| PDP `200` + bad body | Missing `decision`, string `decision:"true"` | Fail closed |
| Batch | Three documents with differing rights | Decisions stay ordered; whole batch not allowed due to one true item |
| Search | List documents Lan can read | No tenant B IDs, private ACLs, or unauthorized metadata leaked |
| Unsupported advice | PDP returns context with new advice | Boolean decision unchanged |
| Mandatory obligation fails | `decision:true` yet redaction/audit fails | Out-of-policy data not returned |
| Unauthorized policy edit | Regular user calls PAP API to publish `allow_all` | Denied and audited |
| Policy rollout | Publish new policy version | Decisions change as expected; rollback verifiable |
| Spoofed attributes | Client sends `role=admin`, `tenant_id=B` | PEP/PIP uses verified data only |
| Cross-tenant cache mix | Cached decision for A, queried for B | A's `ALLOW` never reused for B |

Beyond checking PDP responses, inspect **actual database state, exported files, emitted messages, audits, and public API paths**. Hiding UI buttons or logging `decision:false` is useless if the controller still executes writes.

### Inter-Product Contract Testing

When integrating PDPs and PEPs from different vendors, test at least:

1. API versions and endpoints match PDP's published capabilities.
2. Requests contain `subject`, `action`, `resource`; `context` conforms to contract.
3. Boolean `decision` is strictly parsed; HTTP errors stay distinct from `decision:false`.
4. Batch preserves element order and handles partial errors properly.
5. Search, discovery, and `context` structures are used only after confirming support.
6. Whenever PDP denies, errors, or updates policies, PEP preserves **deny by default**.

You can use OpenID Foundation's AuthZEN conformance test suites to verify the implemented interface layer. However, **protocol conformance testing never replaces business policy testing** covering tenant isolation, ownership, classification, state, transactions, and revocation.

## 15. Common Misconceptions

**"Using AuthZEN gives you ready-made authorization policies."** AuthZEN standardizes the request/response interface; policies, PIP, PAP, enforcement, and trusted data still must be designed and governed.

**"PDP HTTP 200 means ALLOW."** HTTP `200` with `{"decision":false}` is a **successful denial decision**.

**"PDP returned true so I can write immediately."** Action, object scope, and write-time data conditions still need checks; policies evaluated on stale state risk TOCTOU.

**"Client roles/tenant fields can go straight to PDP."** Spoofed attributes cause PDP to decide on bad facts even with a spec-compliant API.

**"PAP and PDP can share access permissions."** Querying decisions differs from rewriting all rules; policy administration needs separate permissions, reviews, and audits.

**"Search API returned a list so query limits aren't needed."** Result sets shift over time or policy; tenant/object scoping and usage-time checks remain necessary.

**"If context lists an obligation, PEP must have run it."** PDP only states the requirement; PEP must understand and execute mandatory obligations.

**"Caching decision true is safe forever."** Roles, ACLs, states, and policies change; caches need TTL/invalidation and properly scoped keys.

## 16. Implementation Checklist

- Have PEP, PDP, PAP, PIP, and authoritative attribute sources been defined for every permission type?
- Does PEP authenticate actors and verify tenant principals before querying PDP?
- Do `subject`, `action.name`, `resource`, and `context` conform to AuthZEN 1.0?
- Are **HTTP 200 + decision:false** and **PDP HTTP/timeout errors** handled distinctly?
- Does execution proceed strictly when `decision === true`, with all mandatory obligations fulfilled?
- Are resource ID, tenant ID, owner, state, ACL, and PIP facts verified on the server?
- Do query/write statements enforce tenant, object, state/version, and race-condition controls?
- Are batch/search paths protected for tenant scope, pagination, and metadata?
- Does PEP–PDP communication use HTTPS, service auth, timeouts, safe logging, and fail-closed handling?
- Do policy management APIs have review/version/rollback and independent admin authorization?
- Do decision/attribute caches support revocation and prevent cross-tenant collisions?
- Do tests cover ALLOW/DENY decisions, PDP failures, policy edits, cross-tenant, BOLA, stale state, and artifact permissions?

## Summary

**AuthZEN Authorization API** provides a common exchange language for PEP to ask PDP: **may which subject perform which action on which resource in which context?** In AuthZEN 1.0, the core answer is a Boolean `decision`; HTTP success of the call does not mean access is granted. **PAP** administers and publishes policies; **PIP** supplies trusted attributes; **PEP** bears final responsibility for blocking, scoping data, and enforcing obligations. Separating **decision APIs** from **policy management APIs**, combined with server-side checks, tenant isolation, object-level rights, RBAC/ABAC, auditing, and failure testing, lets services share consistent policies while upholding **least privilege** and **deny by default**.

## References

- [OpenID AuthZEN – Authorization API 1.0, Final Specification](https://openid.net/specs/authorization-api-1_0-final.html) — information model, Access Evaluation, Access Evaluations, Search, metadata, and HTTPS binding.
- [OpenID Foundation – Authorization API 1.0 Final Specification Approved](https://openid.net/authorization-api-1-0-final-specification-approved/) — January 2026 approval announcement.
- [OpenID Foundation – AuthZEN Conformance Testing](https://openid.net/certification/authzen_testing/) — protocol conformance test suite details and scope.
