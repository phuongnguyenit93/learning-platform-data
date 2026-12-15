# Attribute trust: trustworthiness of attributes in ABAC

## Learning objectives

**Attribute-Based Access Control (ABAC)** decides access permissions based on attributes of the **subject**, **action**, **resource**, and **context/environment**. For instance, an instructor may update only drafts they own, within a tenant where they are an active member, while their authentication session meets policy requirements.

An ABAC condition can look tight on paper yet become meaningless if the attributes fed into the decision are **untrusted**. If the server trusts `role="admin"` from an HTTP body, `ownerId` from a client, or `tenantId` asserted by an unverified job, an attacker can alter inputs to make the policy return `Permit`.

**Attribute trust** means establishing and verifying **provenance, authority, integrity, freshness, and contextual binding of attributes** before relying on them as grounds for authorization. This is the foundation that makes ABAC genuinely effective on the server, rather than mere condition comparisons inside a policy.

After this lesson, you will be able to:

1. Distinguish attributes that are **present**, **syntactically valid**, and **trustworthy for a specific authorization decision**.
2. Classify attribute providers across clients, identity providers, PIPs, databases, internal services, devices, and infrastructure.
3. Verify attributes across **provenance, integrity, authority, freshness, scope, and binding**.
4. Handle missing attributes, verification failures, stale caches, conflicting data, and concurrent mutations according to **fail closed**.
5. Design PDPs/PEPs using trusted subject–action–resource–context sources, complete with TypeScript examples.
6. Test spoofing vectors targeting roles, tenants, owners, resource status, MFA, IP addresses, workload identities, and job payloads.

## 1. Why are attributes a potential weak spot in ABAC?

Consider the policy:

```text
Permit document:update if:
  subject.role == editor
  AND subject.tenantId == resource.tenantId
  AND resource.ownerId == subject.id
  AND resource.status == draft
Otherwise: Deny
```

This policy looks reasonable. However, if the handler constructs the evaluation input as follows:

```ts
// WRONG: taking authorization facts directly from the request body.
const input = {
  subject: {
    id: req.body.userId,
    role: req.body.role,
    tenantId: req.body.tenantId,
  },
  action: "document:update",
  resource: {
    id: req.params.documentId,
    tenantId: req.body.resourceTenantId,
    ownerId: req.body.ownerId,
    status: req.body.status,
  },
};
```

the caller can declare every condition `true`. The PDP evaluates the policy consistently, yet on **forged information**. The flaw lies in the **attribute collection and trust pipeline**, not necessarily in policy syntax.

Instead, the server must establish:

- **Subject ID:** from an authenticated session/credential.
- **Role/membership:** from a trusted authorization source, scoped to the resource's real tenant.
- **Resource ID:** clients may request an ID, yet requesting it does not prove access to that ID.
- **Owner, tenant, status:** from authoritative backend resource records.
- **Context:** from server clocks, verified authentication evidence, approval states, or appropriate authoritative sources.

**Core principle:** client data may *propose* or *reference* targets, yet **must never become authorization evidence** merely by appearing in a request.

## 2. Having data does not mean having trustworthy attributes

Distinguish three layers:

| Layer | Meaning | Example |
| --- | --- | --- |
| **Presence** | A value exists to inspect | Header `X-Tenant-Id: tenant-A` |
| **Validity** | Value matches expected type, format, and domain | `tenant-A` is a valid tenant code |
| **Trustworthiness for authorization** | Value verified from an authoritative source, bound to the right subject/resource/context, and still valid | Backend verifies the user holds active membership in tenant A and the resource belongs to A |

An `X-Tenant-Id` header may be syntactically valid yet **carry no authority to assert membership**. A validly signed JWT may still carry a revoked role; the signature proves the token was not altered after issuance, **not that the role remains active right now**.

The same field can also be trustworthy for one purpose yet **insufficiently trustworthy for another**:

- A user-entered `displayName` may be fine for display.
- That `displayName` must not determine who holds admin privileges.
- A `deviceName` may aid UI convenience.
- `deviceName` does not prove the device complies with security policy.

**Trustworthiness is always tied to a specific policy requirement**, never a permanent blanket “trusted/untrusted” label across all uses.

## 3. Four ABAC attribute groups and trusted sources

| Group | Example attributes | Potential authoritative sources | Risk of using the wrong source |
| --- | --- | --- | --- |
| **Subject** | `userId`, role, membership, department, account status | Authenticated session; verified IAM and membership/HR stores | Admin spoofing or cross-tenant role abuse |
| **Action** | `document:read`, `document:update`, `report:export` | Server-normalized handler/command | Client chooses a lower-privilege action to bypass checks |
| **Resource** | `tenantId`, `ownerId`, `classification`, `status`, ACL | Resource repository, storage metadata, or verified source of truth | Altering ID/owner/status for object-level privilege escalation |
| **Environment/context** | Timestamp, MFA/step-up, source IP, device posture, approval | Server clock; authentication service; trusted proxies; device/approval services | Spoofing device posture, MFA, IP, or time bounds |

This table lists **potentially appropriate sources**, not a guarantee that every value from those systems is safe by default. For example, HR is authoritative for departments yet may **not** govern application-specific access roles; an audit system knows who accessed something yet has no authority to approve current memberships.

### An attribute can be replicated across multiple systems

```mermaid
flowchart LR
    I[Identity provider] -->|Signed claims| S[Session service]
    H[HR / Directory] -->|Department info| M[Membership service]
    S --> P[Attribute resolver / PIP]
    M --> P
    R[Resource database] -->|Owner, tenant, status| P
    C[Client request] -->|Target ID, payload| E[PEP / Handler]
    E --> P
    P --> D[PDP: policy evaluation]
    D -->|Permit/Deny| E
    E -->|Permit + guards| DB[Protected Database / Service]
```

When a claim or attribute flows across multiple systems, know **who originally issued it, who may change it, what the recipient verified, which version/timestamp it carries, and what scope it covers**. Copying a value into an internal service does not turn a client-asserted value into authoritative evidence.

## 4. Six questions to assess attribute trustworthiness

### 4.1. Provenance

Where did the value originate? Was it read from a primary database record, issued by an identity provider, approved by an authorized admin, or merely typed by the requester?

Example:

```text
role=teacher from:
  A. req.body.role
  B. JWT claim verified for signature, issuer, and audience
  C. Current membership store for the course's tenant
```

Source A cannot serve as authorization grounds. Source B confirms the claim was legitimately issued, yet may be **stale**; source C is generally better suited to verify current membership, provided the store is truly authoritative and queried for the right tenant.

### 4.2. Integrity

Is there proof the data was not tampered with in transit or at rest? This might involve digital signatures, mTLS, DB access controls, signed messages, or change controls. However, **integrity differs from correctness and authority**.

An `isAdmin=true` message signed by a service unauthorized to grant admin rights is still not a valid authorization basis. A signature only confirms the message came from the holder of that key; you must verify **whether the issuer is authorized to assert that attribute**.

### 4.3. Authority

Does this source have the right to make assertions about this specific attribute?

| Attribute | Appropriate authoritative source |
| --- | --- |
| Who the logged-in user is | Authentication/session service after token verification |
| Which tenant and role a user holds | Authoritative membership/IAM at that tenant |
| Which tenant and status a document has | Resource repository / source of truth |
| When MFA was completed | Verifying authentication provider / session service |
| Whether publishing approval is valid | Approval workflow service |
| Current system time | Reliable server clock |
| On whose behalf a job may act | Verified delegation/authorization system |

A source may be accurate about HR records yet lack authority over resource attributes. **No single attribute provider is authoritative for all claims.**

### 4.4. Freshness

When was the attribute recorded, and could it be expired or revoked? Admin rights or memberships can change after a user receives a token. Document status can transition from `draft` to `published` right after a check.

For sensitive actions, policies must define:

- Which attributes must be freshly updated close to evaluation time?
- Which cache TTLs or data versions are acceptable?
- Are invalidation mechanisms triggered when roles, owners, status, or policies change?
- Is re-checking required at write/commit time?

Cache expiration **does not itself guarantee revocation** if immediate blocking is required.

### 4.5. Binding — tying to the right subject, object, and request

A claim or delegation can be genuine yet **belong to a different target**. For instance, a `report:export` token for tenant A used to export tenant B data; or a cached PDP `Permit` for `doc-42` mis-reused for `doc-43`.

Bind decisions and attributes to the exact **subject, action, resource, tenant, conditions, and expiration**. Never detach them and reuse them across requests merely because role or action names match.

### 4.6. Scope and semantics

What does `role=editor` mean and where does it apply? An editor role in tenant A does not equate to editor in tenant B. `approved=true` might represent approval of a single lesson when the action requires approval of the **entire course**. `MFA=true` might indicate a session used MFA once, without proving recent step-up within 10 minutes.

Attributes need consistent **definitions, namespaces, data types, units, and applicability scopes**. Never treat identically named attributes with different semantics as interchangeable.

## 5. Trust boundaries: client, gateway, and server

An HTTP request might look like:

```http
PATCH /api/tenants/tenant-A/documents/doc-42
Authorization: Bearer <token>
X-User-Role: tenant_admin
X-Tenant-Id: tenant-A
X-MFA-Verified: true
Content-Type: application/json

{
  "ownerId": "u-17",
  "status": "draft",
  "title": "New revision"
}
```

The values `X-User-Role`, `X-Tenant-Id`, `X-MFA-Verified`, and object attributes in the body can all be crafted by the client. A secure backend can treat the path tenant as a **target identifier**, yet must verify:

- which principal owns the token/session;
- whether that principal holds valid membership/role in that tenant;
- which tenant `doc-42` actually belongs to;
- what the current owner and status are;
- whether MFA occurred in a trusted session and still satisfies policy.

**Validating header syntax alone does not prove header contents are trustworthy.**

### What if a gateway injects identity headers?

Some architectures place a reverse proxy/API gateway to verify tokens and forward `X-Authenticated-User` to backend services. This is safe only when **the gateway is a protected trust boundary**: internal links are authenticated, the gateway strips/overwrites identically named client headers, services cannot be reached directly via untrusted paths, and a clear contract governs forwarded data.

Without those guarantees, an attacker can forge headers intended for the gateway. Even when the gateway authenticates the user, sensitive roles and resource context still need fetching from authoritative, up-to-date sources.

## 6. Token claims: signed does not mean always accurate

A JWT might contain:

```json
{
  "iss": "https://identity.example.test",
  "aud": "learning-api",
  "sub": "u-17",
  "tenant_id": "tenant-A",
  "roles": ["editor"],
  "iat": 1795800000,
  "exp": 1795803600
}
```

This merely illustrates claim data; do not treat it as a verified token. The server must check **allowed signatures/algorithms, issuer, audience, validity window, and other applicable constraints** before using any claim.

Even then, ask:

1. Who issued `roles`, and do they hold authority for this app/tenant?
2. Could the role be revoked before the token expires?
3. Is the token being used outside its intended audience/scope?
4. Is current membership verification needed for sensitive actions?
5. Does `tenant_id` denote the active tenant, issuing tenant, or a membership list? Policy must know exact semantics.

A validly signed token **is not an all-access pass across resources**. If a resource belongs to tenant B, an editor claim for A grants no rights in B.

### Long-lived role tokens and revocation requirements

If a role is removed at 10:00 while a JWT remains valid until 11:00, a PEP **checking only the token** may keep accepting the stale role. Depending on sensitivity, mitigations include server-side membership lookups, session/permission versions, token introspection, short TTLs, and credential invalidation/revocation. Explicitly define **acceptable revocation latency**; never claim “instant revocation” if your implementation cannot deliver it.

## 7. Resource attributes and object-level permissions

For `PATCH /documents/doc-42`, the client may specify `doc-42`, yet cannot assert that it belongs to tenant A, is owned by them, or is in draft state.

Source-of-truth example:

```text
Document from repository:
  id       = doc-42
  tenantId = tenant-A
  ownerId  = u-90
  status   = published
  version  = 18

Client body:
  ownerId  = u-17
  status   = draft
```

The PDP must evaluate using repository data: `ownerId=u-90` and `status=published`. Using body values lets a read-only user spoof owner/status to pass ABAC conditions.

### BOLA/IDOR stems from missing binding

A user holding an editor role in tenant A might change path `/documents/doc-42` to `/documents/doc-99`. If the server checks only the role without loading `doc-99`'s tenant/owner, the user can access an unauthorized object. **Unguessable IDs do not replace object-level authorization.**

Load resources by verified ID and tenant boundaries, then evaluate owner/assignment/state on that exact resource. For not-yet-existing resources (create), verify against a verified **virtual resource/collection or parent**, never blindly trusting body `ownerId`/`tenantId` as authorization evidence.

## 8. Context/environment: the most commonly misunderstood data

Some contextual attributes look objective yet can still be spoofed or stale.

| Attribute | Safer collection method | Pitfall |
| --- | --- | --- |
| Evaluation timestamp | Synchronized server clock | Trusting `clientTimestamp` for expiration checks |
| MFA/step-up | Verified session/IdP with auth timestamp | Trusting `mfa=true` in body/headers |
| Real client IP | Socket peer or normalized data from **trusted reverse proxy** | Trusting arbitrary client-sent `X-Forwarded-For` |
| Managed device | Attestation/posture from authoritative device-management system | Trusting User-Agent or device name |
| Data sensitivity | Classification from managed store/metadata | Trusting client-set `classification=public` |
| Approval status | Authoritative workflow/approval service | Trusting `approved=true` in payload |
| Geolocation | Source with assessed confidence and margin of error | Treating client GPS or IP geo as absolute proof |

### IPs and proxy chains

An `X-Forwarded-For` header can list multiple IPs; clients can inject values if proxies mishandle it. Servers should use forwarded metadata solely from **explicitly trusted proxy chains** with clear real-IP extraction rules; if unverifiable, do not treat that IP as satisfying sensitive allowlists.

### Recent MFA vs. “had MFA once”

A policy requiring “MFA completed within 10 minutes” needs a trustworthy auth timestamp from the session/authentication service compared against server time. A boolean `mfaVerified=true` carries no freshness information; an old auth claim does not prove recent step-up.

### Never elevate probabilistic sources into absolute proof

IP geolocation, device posture, or content classification can carry errors and lag. If a sensitive action demands stronger assurance than those sources offer, add stronger controls (step-up auth, explicit approvals) or fail safely per policy; never inflate confidence merely because an API returned a value.

## 9. PIP contracts: return more than raw attribute strings

The **Policy Information Point (PIP)** feeds data to the PDP, requiring a clear contract for **provenance and validity windows**. A model response might contain:

```json
{
  "name": "membership.role",
  "value": "editor",
  "subjectId": "u-17",
  "tenantId": "tenant-A",
  "source": "membership-service",
  "observedAt": "2026-11-28T09:00:00Z",
  "version": "membership-rev-42"
}
```

This structure is illustrative, not a universal ABAC format. These fields **do not automatically create trust** if copied verbatim from an unverified payload. The receiving service must authenticate the source/transport, verify the bound entity, and validate the source's authority to assert that claim.

### What a trustworthy contract must specify

- **Schema:** name, type, units, value bounds, null/missing semantics.
- **Authority:** which service is authorized to provide the attribute.
- **Binding:** which subject/resource/tenant is referenced.
- **Temporal rules:** observed time, TTL, version, and staleness rules.
- **Error semantics:** distinguish `not found`, `not member`, timeouts, and system errors.
- **Conflict policy:** when two sources disagree, which is authoritative—or halt.
- **Auditability:** trace source, policy version, and reason without logging excessive sensitive data.

Never adopt a **“pick whichever source permits”** strategy when sources conflict. Merging multiple sources must be predefined to avoid unintended privilege escalation.

## 10. PIP → PDP → PEP flow with trustworthy data

Typical steps:

1. **PEP** receives a command from a route and identifies the business action, e.g., `document:update_content`.
2. Authentication verifies credentials and constructs a principal with a trustworthy identity.
3. Backend fetches the resource by ID and tenant, loading trustworthy owner, status, and version.
4. **PIP/attribute resolver** retrieves membership, role, and assignments from authoritative sources.
5. Verify freshness, binding, schema, and attribute semantics; if essential data is missing, do not fabricate a permissive request.
6. **PDP** evaluates against the right version of policy and context.
7. **PEP** executes only upon a valid `Permit`, applying field scopes, row filters, and mandatory obligations.
8. On writes, prevent TOCTOU with transactions/guards; audit both decision and actual outcome.

### The PDP must never “guess” missing data

Dangerous mistakes:

```ts
// Wrong: role failed to load, so grant admin.
const role = membership?.role ?? "tenant_admin";

// Wrong: owner info missing, so assume user owns the document.
const ownerId = document?.ownerId ?? actor.userId;

// Wrong: status unknown, so assume draft.
const status = document?.status ?? "draft";

// Wrong: role source errored, so skip role check entirely.
if (rolesUnavailable || userHasEditorRole) {
  return "Permit";
}
```

Missing required attributes never generate permissions. The system must distinguish **policy Deny** from **unable to evaluate due to infrastructure failure**, while **neither may execute the protected operation** without a trustworthy Permit.

## 11. TypeScript example: separating request input from verified attributes

Suppose the policy states: only an editor with active membership in **the document's tenant** may edit draft content they own. Workflows needing per-document assignments or higher sensitivity should add assignment, MFA, or approval checks accordingly.

### 11.1. Types and sources of truth

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type VerifiedSession = {
  userId: string;
  sessionId: string;
  // Constructed after credential/session verification, never from body.
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  revision: number;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  version: number;
};

type AuthzInput = {
  subject: {
    userId: string;
    tenantId: string;
    role: Role;
  };
  action: "document:update_content";
  resource: Document;
  context: {
    evaluatedAtMs: number;
    membershipRevision: number;
  };
};

type Decision = { effect: "Permit" } | { effect: "Deny" };
```

`VerifiedSession` is constructed solely by the authentication layer after verification. `Membership` comes from the membership repository, and `Document` from the resource repository. TypeScript types **do not verify data provenance**: runtime trust boundaries, DB/service access controls, and input validation are still needed.

### 11.2. Resolver verifying bindings and fetching attributes

```ts
// Repositories and requests are illustrative interfaces.
// req.params.documentId and req.params.tenantId are TARGET REQUESTS,
// not proof the user holds access.
async function resolveUpdateAuthzInput(
  session: VerifiedSession,
  requestedTenantId: string,
  documentId: string,
): Promise<AuthzInput | null> {
  const doc = await documentRepo.findById(documentId);
  if (!doc) return null;

  // Authoritative resource; ignore tenant in request body.
  if (doc.tenantId !== requestedTenantId) return null;

  const membership = await membershipRepo.findByUserAndTenant(
    session.userId,
    doc.tenantId,
  );
  if (!membership || !membership.active) return null;

  // Prevent mismatched membership from another user/tenant.
  if (
    membership.userId !== session.userId ||
    membership.tenantId !== doc.tenantId
  ) {
    return null;
  }

  return {
    subject: {
      userId: session.userId,
      tenantId: membership.tenantId,
      role: membership.role,
    },
    action: "document:update_content", // Server-determined.
    resource: doc,
    context: {
      evaluatedAtMs: Date.now(),        // Server clock.
      membershipRevision: membership.revision,
    },
  };
}
```

In this example, `doc` and `membership` come from trusted repositories with defined data contracts. Production implementations must distinguish **not found**, **no membership**, and **repository/PIP outage** for proper responses/audits; technical failures must never turn into `Permit`.

### 11.3. PDP evaluates only verified facts

```ts
function decideDocumentUpdate(input: AuthzInput): Decision {
  const { subject, action, resource } = input;

  if (action !== "document:update_content") {
    return { effect: "Deny" };
  }

  if (
    subject.tenantId !== resource.tenantId ||
    subject.role !== "editor" ||
    resource.ownerId !== subject.userId ||
    resource.status !== "draft"
  ) {
    return { effect: "Deny" };
  }

  return { effect: "Permit" };
}
```

This function cannot tell whether its inputs originally came from client or backend. **Trust is established by the resolver and upstream repository/authentication boundaries**; passing client-constructed objects to the PDP can still trick the policy.

### 11.4. PEP enforces decisions and protects write paths

```ts
async function updateDocumentContent(
  req: RequestContext,
  res: ResponseContext,
) {
  // Mandatory token/session verification; never trust role claims blindly.
  const session = await authn.requireVerifiedSession(req);
  if (!session) return res.sendStatus(401);

  const patch = validateContentPatch(req.body);
  // Allow title/description only; forbid ownerId, tenantId, status.
  if (!patch.ok) return res.sendStatus(400);

  let input: AuthzInput | null;
  try {
    input = await resolveUpdateAuthzInput(
      session,
      req.params.tenantId,
      req.params.documentId,
    );
  } catch {
    await auditAuthzFailure(req, "ATTRIBUTE_SOURCE_UNAVAILABLE");
    return res.sendStatus(503); // Do not write data.
  }

  if (!input) return res.sendStatus(404);

  const decision = decideDocumentUpdate(input);
  if (decision.effect !== "Permit") {
    await auditAuthzDenial(req, "document:update_content");
    return res.sendStatus(403);
  }

  // Mandatory contract: repository must re-verify current role,
  // membership revision/status, owner, tenant, and version
  // within a transaction or guard consistent with grant changes.
  const outcome = await documentRepo.updateContentWithAuthzGuards({
    actorId: session.userId,
    action: "document:update_content",
    tenantId: input.resource.tenantId,
    documentId: input.resource.id,
    expectedVersion: input.resource.version,
    expectedMembershipRevision: input.context.membershipRevision,
    patch: patch.value,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome !== "updated") return res.sendStatus(503);

  await auditAuthzApplied(req, "document:update_content");
  return res.sendStatus(204);
}
```

**Important note:** naming a function `updateContentWithAuthzGuards` or passing `expectedMembershipRevision` does not by itself guarantee safety. The repository must actually verify current permissions and resource conditions inside an appropriate transactional mechanism. When sources reside separately and cannot share a transaction, explicitly define consistency guarantees, version/lease mechanisms, or execution-time re-verification.

This example returns `404` when resource/membership is absent to avoid leaking existence; another API might return `403` after confirming existence. **The invariant is neither mutating nor returning unauthorized data**, while still distinguishing PIP/DB errors internally.

## 12. Freshness, caching, and TOCTOU flaws

Two kinds of staleness matter:

1. **Stale before PDP:** PIP/cache returns outdated role, owner, status, or policy; decision is computed on stale data.
2. **Stale after PDP:** facts were accurate at check time yet changed **before the actual operation executed**.

Example:

```text
t0: An is editor in tenant A, doc-42 is draft with owner=An.
t1: PDP returns Permit for document:update_content.
t2: Admin revokes editor or someone else publishes doc-42.
t3: Original request writes content without re-checking conditions.
```

This is a **time-of-check/time-of-use (TOCTOU)** flaw. A SQL guard can enforce resource conditions:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :verified_actor_id
  AND status = 'draft'
  AND version = :expected_document_version;
```

That SQL query **does not verify current membership/role**. Those must also be checked under the same transactional consistency model or via valid authorization evidence. Never emit success events if affected rows equal 0 or permission guards fail.

### Attribute caching requires more than TTL

Caches must be designed around:

- Subject, tenant, and resource described by the attribute.
- Action/context if caching an authorization decision.
- Membership revision, owner/status, classification, or policy version where relevant.
- Expiration and invalidation strategies when roles/grants/assignments change.
- Behavior when cache expires and PIP/PDP is unavailable.

A cache key omitting tenant can let an editor role in A apply in B. A cache omitting resource ID can misapply a `Permit` for `doc-42` to `doc-43`. Unversioned caches can keep honoring revoked roles.

**Never turn cache failures or disconnects into `role=admin` or an indefinite stale `Permit`.** For sensitive actions, failing closed and returning an appropriate service error is safer.

## 13. Conflicting attributes, missing data, and indeterminate decisions

A request may encounter conflicting information:

```text
Request path:        tenant-A
Document repository: tenant-B
Membership service:  user-17 is editor in tenant-A
```

Never “pick tenant A because the client asked for it” just to make comparisons pass. The document belongs to B, and editor permissions in A confer no edit rights in B. The PEP must deny/hide the resource and refuse to write.

Another example: the identity provider says the user holds `editor`, while the current membership store says it was revoked. If policy designates the membership store as authoritative for current roles, follow it. If two recognized sources conflict with no safe merge rule, **never pick the permissive source**.

### Distinguishing three data states

| Condition | Meaning | Illustrative handling |
| --- | --- | --- |
| Attribute present, proves insufficient permission | `viewer` role when update requested | `Deny` |
| Missing required attribute | Cannot verify membership/resource owner | Do not grant access; `Deny` or error per contract |
| Attribute source unavailable | PIP timeout, DB outage, invalid signature | Do not execute; return `503`/appropriate error |

Some policy engines distinguish `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`. The PEP must execute only on a **valid `Permit` per policy combining**, with required obligations fulfilled. `NotApplicable` or `Indeterminate` never justifies allowing access.

## 14. Enforcement across channels: REST, GraphQL, workers, and internal services

Attribute sources may vary by entry point, yet the final policy must preserve identical permission boundaries.

| Execution path | Commonly over-trusted attributes | Protection required |
| --- | --- | --- |
| REST/HTTP | `role`, `ownerId`, `tenantId` in body/headers | Bind action on server, load roles/resources from backend |
| GraphQL | Mutation arguments, nested resolvers, aliased fields | Check action/resource/field at resolver or domain service |
| WebSocket | Role data sent in messages, stale session | Authenticate connection and check action/resource per sensitive message |
| Worker/queue | `actorId`, `tenantId`, `isAuthorized` in job payload | Verify job provenance, delegation, TTL, and dataset scope |
| Internal RPC | `actingForUser` header, service name | Authenticate workload and authority to act on user's behalf |
| File download | Export ID and signed URL | Enforce owner/tenant/TTL/capability; never trust ID alone |
| Database query | Client-supplied tenant filter | Use verified tenant context and row/field guards |

### Should a job authorized at enqueue still run after revocation?

Never assume yes. A job can enter a queue while a user holds rights and execute after roles are revoked. The system must pick a clear rule:

- Worker **re-evaluates** actor permissions and scope at execution time; or
- Uses an **integrity-protected, bounded, currently valid delegation/capability** if business logic allows continuation; or
- Cancels affected jobs upon revocation.

In every model, workers must enforce tenant, row/column, and action boundaries. A service account with broad infrastructure privileges is no excuse to bypass the delegating user's authorization (**confused deputy**).

## 15. Attribute trustworthiness must be governed like policy

Attribute trust does not reside solely in resolver code. You must govern **attribute definitions, sources, and who may modify them**.

For instance, `course.approvalState` should update solely through an approved workflow. If an instructor permitted to edit content can send `approvalState="approved"` directly in a PATCH, then even if the PDP reads status from the DB, that data has been “poisoned” through an under-authorized write path.

This leads to two additional principles:

1. **Protect attribute write paths too:** role, ACL, ownership, approval, classification, and tenant mappings require dedicated actions and proper administrative privileges.
2. **Never assume the DB is inherently authoritative:** records may have been mis-entered or altered via an unguarded path; maintain provenance/audits and remediation processes.

### Changing an attribute source requires review

Switching membership sourcing from a database to a token claim is a **security change**, not just a refactor. Assess stale windows, revocation, issuer/role semantics, tenant binding, and tests. Likewise, switching MFA sourcing from a session store to a new header requires ensuring the header is issued and protected across boundaries.

### Trusted attributes are not immutable

Attributes legitimately change: users switch groups, documents change owners, courses get approved, or courses migrate tenants via workflow. Authoritative sources must provide versions/timestamps so consumers notice changes, and authorization decisions must honor effective timestamps.

## 16. Common attack vectors and mistakes

### 16.1. Role spoofing

Client sends `role=tenant_admin` to gain `membership:assign_role`. **Fix:** use roles solely from verified IAM/membership sources, matching tenant and validity.

### 16.2. Tenant spoofing

Client alters `X-Tenant-Id` or path tenant to apply tenant A roles to tenant B resources. **Fix:** verify principal membership, resource's real tenant, and action together.

### 16.3. Owner/status spoofing

Client sends `ownerId=me` or `status=draft` to edit someone else's or published records. **Fix:** load resource attributes from a trusted repository and restrict updatable fields.

### 16.4. Stale claim/permission caches

Role was revoked yet JWT/cache still holds `editor`. **Fix:** enforce TTLs, permission revisions, introspection, or live checks for sensitive actions.

### 16.5. MFA and device posture spoofing

Client sends `mfaVerified=true` or `deviceCompliant=true`. **Fix:** obtain evidence from authoritative authentication/MDM services; check timestamps and scope.

### 16.6. Forged forwarded headers

Client directly sends `X-Forwarded-For: 10.0.0.1` to spoof an internal IP. **Fix:** trust forwarded chains solely from configured proxies, and avoid relying on IP alone for sensitive rights.

### 16.7. Attribute collision or semantic mismatch

Two attributes share the name `role`—one meaning HR department role, the other meaning access role. **Fix:** use clear namespaces and reviewed mappings; never assume equivalence.

### 16.8. Confused deputy via queues

A worker with system-wide DB read access executes a job submitted by a low-privilege user simply because the payload carries `isAuthorized=true`. **Fix:** verify delegation evidence and enforce data scope inside the worker.

### 16.9. Authoritative data poisoned via unguarded writes

A profile update endpoint accidentally lets users edit `tenantId` or `role` in the DB. The PDP reads from the DB, yet data was tampered with. **Fix:** lock down write paths, use input allowlists, guard transactions, and audit privilege-impacting fields.

### 16.10. Fail open on source failure

PIP times out and the service defaults to `editor` for UX. **Fix:** distinguish technical errors from lack of permission; never execute operations without a valid Permit.

## 17. Auditing and decision explainability

A sound audit record should help answer:

- **Who** requested the action?
- Which **action** and **resource/tenant** were targeted?
- Which policy/version produced the decision?
- Which **authoritative sources**, versions, and freshness backed critical attributes?
- Did the PEP **execute, deny, or hit a conflict** during the operation?

Example:

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "u-17",
  "action": "document:update_content",
  "tenantId": "tenant-A",
  "resourceId": "doc-42",
  "attributeSources": {
    "subject.role": "membership-service",
    "resource.ownerId": "document-repository",
    "resource.status": "document-repository"
  },
  "membershipRevision": 42,
  "resourceVersion": 18,
  "policyVersion": "abac-v9",
  "authorizationDecision": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "executionOutcome": "NotExecuted",
  "traceId": "req-xyz"
}
```

This is an illustrative sample. Audits should capture **source names/versions** where useful without copying tokens, passwords, secrets, or full personal attributes. Logs must have read access controls, integrity protection, and retention aligned with policy.

A PIP failure yielding `Indeterminate` must be distinguished from a `Deny` caused by insufficient user permissions. Likewise, if the PDP returns `Permit` yet the transaction conflicts because resource status changed, the audit must record **Permit + Conflict**, never report a successful write.

## 18. Testing attribute trust from source to enforcement

Testing the PDP with valid values is **necessary but insufficient**. You must also test the attribute-collection pipeline and server-side enforcement.

### 18.1. Scenario matrix

| Scenario | Affected attribute | Expected |
| --- | --- | --- |
| Editor A updates own draft in A | Role, tenant, owner, status all trustworthy | May `Permit` |
| Viewer A sends `role=editor` | Body role | `Deny`; no update |
| Editor A puts `tenantId=B` in body | Client-asserted tenant | `Deny` if resource in B or no B membership |
| Editor A sends `ownerId=me` | Body owner | Cannot change resource owner; deny unauthorized action |
| Editor A sends `status=draft` while DB has published | Client-asserted status | `Deny` |
| Role revoked while old token still has `editor` | Membership freshness | Denied per revocation SLA |
| Membership PIP times out | Missing essential attribute | Do not execute; appropriate service error |
| Resource repo returns different tenant than URL path | Resource/tenant binding | Do not apply tenant A membership to B |
| Client sends `X-MFA-Verified=true` | Untrusted MFA context | Not accepted as step-up proof |
| Client spoofs `X-Forwarded-For` | IP context | Do not rely on untrusted header |
| GraphQL nested resolver reads sensitive field | Field + subject/resource binding | Do not return unauthorized fields |
| Worker receives `isAuthorized=true` for tenant B | Job delegation and scope | Do not query tenant B data |
| Status/role changes between check and commit | Write-time freshness | Guard refuses unauthorized commit |
| Policies/data sources conflict | Provenance and authority | Never pick permissive outcome |

### 18.2. Unit tests for resolver and PDP

Pseudocode example:

```text
Given: authenticated session for user u-17
And:   documentRepo returns doc-42 tenant A owner u-17 status draft
And:   membershipRepo returns editor for u-17 in tenant A
When:  resolveUpdateAuthzInput(u-17, tenant A, doc-42)
Then:  input contains owner/status/role from backend
And:   action is pinned to document:update_content
And:   decideDocumentUpdate(input) is Permit

Given: membershipRepo returns viewer
When:  client sends role=editor in body
Then:  resolver does not override role from client
And:   decideDocumentUpdate(input) is Deny

Given: documentRepo returns doc-99 in tenant B
When:  client requests doc-99 under tenant A
Then:  resolver does not build a permissive input

Given: membershipRepo times out
When:  server checks update authorization
Then:  no fake editor membership is fabricated
And:   PEP writes no data
```

### 18.3. Integration tests for PEP and write boundaries

Send real requests over REST/GraphQL/jobs and verify:

1. **Database:** no row, owner, status, tenant, or version changes on denial.
2. **Events/side effects:** no `DocumentUpdated` emitted, no job enqueued, no unauthorized notification sent.
3. **Response:** no cross-tenant data or sensitive fields returned.
4. **Audit:** captures source, decision/outcome, and trace without logging secrets.
5. **Cache:** changing role or owner stops stale decisions from being reused past timing commitments.
6. **Fault injection:** PDP/PIP/DB timeouts never fall back to `Permit`.
7. **Proxy boundary:** clients cannot inject gateway-reserved headers to impersonate another user.
8. **Concurrency:** test role revocation or draft→published transitions before write.

Key specifications:

```text
Given: user u-17 is editor in tenant A, doc-42 is draft owned by u-17
And:   API verified attributes and PDP returned Permit
When:  u-17's role is revoked before write transaction
Then:  update guard refuses to commit when policy requires immediate revocation
And:   no DocumentUpdated event is emitted

Given: user holds only viewer role in tenant A
When:  calling API with header X-User-Role: tenant_admin
Then:  server does not treat header as evidence
And:   request is denied if action requires admin

Given: worker holds DB credentials spanning multiple tenants
When:  message contains tenantId=tenant-B while actor holds delegation only for A
Then:  worker exports no tenant B data
And:   audit records the job as denied
```

**Success criteria:** go beyond unit-testing `role == editor`; prove trustworthy attributes reach the PDP/PEP and unauthorized access is **genuinely blocked**.

## 19. Hands-on exercise: trust-source map for a training platform

A product provides these actions:

- `course:update_content`: assigned instructor edits drafts in the right tenant.
- `course:publish`: publisher publishes approved courses.
- `membership:assign_role`: tenant admin assigns lower roles to members in the right tenant.
- `report:export`: analyst exports tenant data with approved fields.

The system handles web/mobile requests, issues JWTs via an identity provider, and runs a membership store, course database, approval workflow, and queue workers.

Complete the following:

1. **Build an ABAC attribute table:** for each action, list subject, action, resource, context, and authoritative source.
2. **Define trust boundaries:** which fields may the client propose (ID, payload), and which must be retrieved/verified from the backend?
3. **Design role/membership sourcing:** JWT carries old roles for 30 minutes while admins can revoke immediately; choose a validity check for admin actions.
4. **Design resource checks:** courses have `tenantId`, `ownerId`, `status`, `approval`; specify defenses against ID, tenant, and state tampering.
5. **Design PIP contracts:** version, freshness, errors, authority, and binding for membership and approvals.
6. **Design PEP behavior:** when PIP is unavailable, when policy returns `NotApplicable`, when caches are stale, and when writes occur after role revocation.
7. **Test:** write at least eight tests covering spoofed role, spoofed MFA, forged forwarded IP, tenant mismatch, stale JWT, cross-tenant job, missing owner, and TOCTOU.
8. **Audit:** propose an audit record explaining sources, attribute versions, decision, and execution outcome.

**Self-assessment:** A user sends `{"role":"publisher","approved":true}`, and the backend evaluates ABAC conditions and allows publishing the course even though the source of truth records the user as only a viewer and the course as unapproved. Where is the bug? **The PDP accepted untrusted attributes.** Inputs must be built from verified principal, membership, and approval facts; the PEP must block whenever no valid `Permit` rests on those verified attributes.

## Key takeaways

**Attribute trust is a prerequisite for reliable ABAC.** Writing policy comparisons over `role`, `tenantId`, `ownerId`, or `mfaVerified` is not enough; you must know **who provides the attribute, whether that source holds authority, and whether the data has integrity, freshness, and accurate subject–action–resource–context binding**. Signed tokens, internal headers, caches, and databases are trustworthy **only within verified scopes and contracts**. Sound design pairs a PIP governing attribute sources, a PDP rendering decisions, a PEP enforcing on the server, write-time guards, fail-closed defaults, auditing, and testing for spoofing, staleness, and TOCTOU. Whenever attributes are wrong or missing, an ungrounded `Permit` enables unauthorized access even when the ABAC expression looks accurate.
