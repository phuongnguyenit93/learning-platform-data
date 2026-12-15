# Horizontal Escalation: Modeling Horizontal Privilege Escalation Risks

## Lesson Objectives

Within the **Threat modeling** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson analyzes **horizontal privilege escalation**: a situation where a subject already has legitimate access within one scope yet manages to access **data or actions belonging to a peer scope they are not authorized for**. This is a frequent flaw in systems with multiple users, projects, organizations, or tenants.

The lesson builds on the **subject, action, resource, and context** authorization model, combining RBAC, ABAC, object- and tenant-level permissions; it also identifies server-side enforcement points, audit mechanisms, and tests that catch access vulnerabilities.

After this lesson, you will be able to:

- Distinguish **horizontal escalation**, **vertical escalation**, and authentication flaws; recognize BOLA/IDOR as a common path to horizontal escalation.
- Draw data flows and pinpoint **assets to protect, actors, legitimate permissions, trust boundaries**, and exploitable assumptions.
- Build **abuse cases, attack paths, decision tables, and risk assessments** per resource and tenant.
- Design defenses using **object-level authorization**, queries filtered by tenant/owner/ACL, delegation verification, and controls over caches, jobs, search, and exports.
- Write negative authorization tests proving both **no data disclosure** and **no unauthorized state changes**.
- Link threat models to policies, code, auditing, remediation owners, and regression testing.

## 1. What is horizontal escalation?

Suppose an invoicing platform has two employees with the same `billing-viewer` role:

- **Alice** is a member of tenant A and may read invoice `INV-A1`, which she owns.
- **Bob** also belongs to tenant A and may read invoice `INV-A2`, which he owns.

Alice holds a valid token and calls the API:

```http
GET /tenants/A/invoices/INV-A1
Authorization: Bearer <alice-token>
```

Alice then requests `INV-A2` with her same token. If the server checks "Alice is signed in" and "Alice has role billing-viewer" but **fails to check whether she has permission on invoice INV-A2**, the API may return Bob's data. Alice did not become an admin, yet she crossed outside her permitted data scope: that is **horizontal privilege escalation**.

Another example: an admin of **tenant A** uses that admin role to affect resources in **tenant B**. The role level stays the same, yet the scope boundary is crossed. This is also a horizontal risk; having a role named "admin" does not permit crossing tenant boundaries.

### Distinguishing three types of issues

| Concept | Boundary crossed | Example |
| --- | --- | --- |
| **Authentication bypass** | Unauthenticated caller treated as authenticated | Request without valid credentials reads private data |
| **Horizontal escalation** | Boundary between peer subjects, resources, or tenants | Alice views or modifies Bob's invoice without sharing |
| **Vertical escalation** | Boundary of privilege or functional level | Viewer self-assigns admin role, invokes unauthorized admin API |

An incident can involve **both horizontal and vertical** escalation. For instance, a viewer calls an admin endpoint (vertical) and uses it to edit another tenant's account (horizontal). During threat modeling, record the **specific privilege boundary crossed** rather than merely labeling it "broken access control."

## 2. Modeling permissions: more than just roles

A sound authorization decision evaluates multiple dimensions:

```text
authorize(
  subject = authenticated Alice,
  action = "invoice:read",
  resource = invoice INV-A2, tenant A, owner Bob,
  context = membership A, role/scope, ACL, delegation, status
) -> DENY
```

**RBAC** answers which permissions Alice holds via roles; **ABAC** evaluates attributes such as owner, tenant, classification, membership, or status; **object-level authorization** determines whether Alice has rights on the **exact target object**; **tenant isolation** constrains data within the authorized organization scope.

Illustrative policy for `invoice:read`:

```text
ALLOW iff
  subject is authenticated
  AND subject is an active member of resource.tenant_id
  AND context.active_tenant == resource.tenant_id
  AND (
      subject has invoice:read:any in that tenant
      OR (subject has invoice:read:own and resource.owner_id == subject.id)
      OR resource ACL shares read permission with subject
  )
  AND all additional ABAC conditions (if any) hold

All other cases: DENY.
```

Policy permits ACL sharing when that is a business requirement. One cannot assume reading a resource "owned by someone else" is automatically a bug: if Alice **was legitimately shared access**, the decision may be ALLOW. Threat models must therefore document **intentional relationships and exceptions**.

## 3. Building a threat model for a SaaS platform

### 3.1. Defining scope and assets

The fictional system includes **Invoice Service**, **Report Service**, an invoice data store, and an IAM service. Users connect through an API Gateway, while report-export jobs run asynchronously.

| Component | Asset to protect | Consequence of horizontal breach |
| --- | --- | --- |
| Invoices and attachments | Totals, customers, sensitive contents | Data leakage between employees or tenants |
| Invoice update/delete APIs | Integrity of status, amounts, assignee | Users edit/delete another user's objects |
| Lists, search, reports | Metadata, `totalCount`, aggregate results | Disclosure of hidden objects or bulk data |
| Membership/role assignments | User–tenant–permission relationships | Using tenant A roles to access tenant B |
| Decision and response caches | ALLOW/DENY and personalized data | Reusing Alice's permissions for Bob |
| Export jobs, download URLs | Data exports, temporary files, access links | One user receives a report generated for another |
| Audit trail | Actor, action, resource, decision | Inability to trace who crossed boundaries |

For each asset, record the **business owner**, sensitivity, number of potential accessors, security consequences, and permission revocation SLA. You do not need to know the final implementation tools before starting a threat model.

### 3.2. Data flow diagram and trust boundaries

```mermaid
flowchart LR
    U[User Alice / Bob] -->|Credentials and resource ID| G[API Gateway]
    G -->|Verified identity or request| I[Invoice Service: PEP]
    I -->|Permission / membership| P[IAM and Policy PDP]
    I -->|Scoped query| D[(Invoice DB)]
    I -->|Decision / response cache| C[(Cache)]
    G --> R[Report Service]
    R -->|Workload + user delegation| I
    R --> Q[(Export Queue)]
    Q --> W[Export Worker]
    W -->|Scoped access| I
    I --> A[(Security Audit)]
    W --> A
```

The diagram highlights **trust boundaries** to annotate in design docs:

1. **Client → Gateway:** the client controls URLs, paths, queries, JSON bodies, and can send `X-User-Id` or `X-Tenant-Id` headers. This is **untrusted input**.
2. **Gateway → Service:** gateway authentication helps, yet cannot replace **object-level authorization at Invoice Service**. Service-to-service or job paths may enter without going through the UI.
3. **Service → IAM/PDP:** membership, role, and delegation attributes must come from authoritative, sufficiently fresh sources.
4. **Service → Database/Cache:** queries and caches must preserve tenant, owner, and ACL scope; a bare resource ID is not proof of permission.
5. **Queue → Worker:** old messages or `requestedBy` inside payloads do not prove the user still holds permissions when the job runs.

### 3.3. Actors, capabilities, and goals

In the threat model, assume the attacker **already holds a legitimate regular account**, without needing to compromise an admin account:

- Can invoke endpoints known to their client, swapping IDs in paths, queries, bodies, or GraphQL variables.
- Can observe their own resource IDs, and sometimes learn or guess others' IDs via links, shared logs, emails, URLs, or listings.
- Can send repeated requests, change actions/methods, and exercise whatever permissions their current account holds.
- **Cannot** by default modify the database directly, forge valid signed tokens, edit policies, or compromise servers.

**Attacker goals** may include reading Bob's resources, modifying the status of an unowned invoice, downloading another tenant's file, or instructing a worker to export out-of-scope data.

Threat modeling does not require thinking only of "external Internet attackers": low-privilege internal accounts, partner apps, misconfigured services, or support staff acting on users' behalf can all create similar horizontal paths.

## 4. Common weaknesses and attack paths

### 4.1. Checking only login or role

Insecure pattern:

```typescript
// WRONG: canReadInvoice only checks a coarse permission.
const caller = await requireAuthenticatedUser(req);
if (!caller.permissions.includes("invoice:read")) {
  return res.sendStatus(403);
}
const invoice = await db.findInvoiceById(req.params.invoiceId);
return res.json(invoice);
```

The problem is that `invoice:read` (or `billing-viewer`) might only be granted within one tenant or apply solely to owned/shared objects. `findInvoiceById` does not ensure the returned resource matches the caller's permissions. The attacker does not need to bypass authentication; they simply use **valid credentials against an out-of-scope resource**.

### 4.2. Swapping IDs across different surfaces

Attackers do not only swap the ID at the end of a URL. Target identifiers can appear in:

| Surface | Example request | Risk |
| --- | --- | --- |
| REST path | `GET /invoices/{invoiceId}` | Reading another user's resource |
| JSON body | `PATCH /invoices/{id}` with `ownerId` | Unauthorized edit or takeover via mass assignment |
| Nested path | `GET /projects/{projectId}/docs/{docId}` | Failing to check that document actually belongs to permitted project |
| Query parameter | `GET /invoices?ownerId=bob` | List/search returns out-of-scope objects |
| GraphQL variables | `invoice(id: "...")` | Resolver skips object-level permission check |
| Bulk API | `POST /invoices/export` with ID list | An unauthorized ID slips into the export file |
| Attachment URL | `GET /attachments/{attachmentId}` | Downloading files belonging to a forbidden resource |
| WebSocket subscription | `subscribe(invoiceId)` | Receiving another user's data/events |
| Background job | Message containing `invoiceIds` | Worker uses service credentials to read forbidden data on caller's behalf |

Every entry point is a **real access path** that must be modeled. A sound detail API does not automatically secure exports, search, or WebSockets.

### 4.3. Cross-tenant lateral access

If two tenants both have an invoice with ID `INV-42`, a key or query using only `invoiceId` easily mixes up data. Even when IDs are globally unique, knowing tenant B's ID does not grant the caller permission to use tenant B's data.

An admin of tenant A calling `GET /tenants/B/invoices/INV-B1` must be denied unless holding an **explicit, approved cross-tenant permission**. Never trust tenant values in URLs/headers as proof of membership.

### 4.4. Existence probing and metadata leaks

Returning `403` for existing-but-forbidden IDs versus `404` for non-existent IDs can disclose valid IDs. Leaks can also occur through `totalCount`, pagination, `ETag`, response latency, caching, error message types, or search results.

If **resource existence itself must be protected**, the threat model must mandate **consistent** external responses between "does not exist" and "exists but not visible"—commonly a uniform `404`. Hiding existence does not replace server-side authorization checks.

### 4.5. Confused deputy in microservices

Report Service has broad system permissions to read invoices for reporting. Alice requests an export of Bob's invoice. If Invoice Service sees only `report-service` as the caller and trusts the workload credential **without evaluating effective user Alice and job scope**, the service's permissions become a vehicle for Alice to bypass boundaries.

Distinguish **caller workload**, **original actor**, **effective subject**, **action**, **tenant**, and **delegation**. A service permitted to call an API is not automatically authorized to read arbitrary resources on a user's behalf.

## 5. Describing attack paths and security invariants

To make the threat model testable, write each attack path as **preconditions → action → missing control → unauthorized outcome**.

```mermaid
flowchart TD
    A[Alice holds valid tenant A token] --> B[Sends GET for Bob's invoice]
    B --> C{Does PEP check owner / ACL and tenant?}
    C -- Yes --> D[DENY or uniform 404]
    C -- No --> E[Query by ID alone]
    E --> F[Return Bob's data]
    F --> G[Horizontal escalation]
```

A **security invariant** is a condition that must hold across every execution path. For the illustrative policy:

> No principal may receive or mutate a resource when `authorize(principal, action, resource, context) != ALLOW` at the relevant enforcement point.

Specific invariants:

- No response, attachment, event subscription, or export file may contain resources outside authorized scope.
- No write/update/delete or business event may commit for a resource when the request is `DENY`.
- An `ALLOW` for Alice must never apply to Bob; an `ALLOW` in tenant A must never apply to tenant B.
- `read` permission does not imply `update`, `delete`, or `export` permission.
- Any change to owner, ACL, role, or membership must invalidate prior decisions within the committed time bound.
- Missing trusted attributes or PDP failures must never become `ALLOW` (*fail closed*).

Invariants must be **tailored to real policies**: if a document is public or shared via a valid ACL, reading by another user is intentional rather than horizontal escalation.

## 6. Classifying threats and estimating priority

Under **STRIDE**, horizontal escalation typically maps to **Elevation of Privilege**; typical consequences are **Information Disclosure**, **Tampering**, and occasionally **Repudiation** if auditing is missing. STRIDE helps ask questions, yet **does not replace concrete authorization policies**.

| Threat | Enabling condition | Consequence | Priority control |
| --- | --- | --- | --- |
| Reading another user's object | Check role, skip owner/ACL | Private data exposure | Object-level authorization at PEP |
| Tenant hopping | Trust client-supplied tenant | Leak or corrupt other org's data | Authoritative membership + tenant-scoped queries |
| Unauthorized owner change | Mass assignment or unguarded PATCH | Resource takeover | Field allowlist + object-level write permission |
| Unauthorized bulk export | Broad worker credential, no per-item filter | Large-scale data leak | Export permission and per-resource filtering |
| Cross-subject cached ALLOW | Key missing user/tenant/action/version | Cross-user leak or stale privilege | Full-context key, revision/invalidation |
| Metadata leak | Differing `403`/`404` or unfiltered counts | Hidden object enumeration | Uniform non-disclosure rules, filter before count |
| Queues/long-lived subscriptions | No scope re-evaluation during processing | Access after revocation | Enforce at worker/stream per policy |

### Evidence-based risk rating

Do not label every IDOR "Critical" without context. For each path:

1. Determine **impact**: read or write, data sensitivity, single object or entire tenant, side effects, and recoverability.
2. Determine **likelihood**: what account the attacker needs, ease of obtaining IDs, number of entry points, and strength of existing controls.
3. Record **evidence confidence**: reproduced in tests vs. architectural assumption.
4. Assign **owner**, required changes, priority deadline, and **residual risk** after remediation.

Illustrative rating example: an API returning another tenant's invoices by ID might be prioritized **high** because customer data is sensitive and an attacker needs only a basic account. Actual priority must rely on product impact and evidence—never treat an illustrative example as a measurement.

## 7. Designing controls at enforcement points

A sound defense requires at least four layers:

1. **Authentication:** validate tokens/sessions, issuer, audience, expiration, and service identity; construct `VerifiedAuthContext` from trusted sources. Never take actors from self-asserted headers.
2. **Authorization at the data-owning service:** check permissions against **real action and resource**, tenant, owner/ACL, delegation, and state. Gateway-only checks are insufficient.
3. **Scoped data access:** repository queries, RLS, or conditional updates binding tenant/owner/ACL to prevent incorrect fetches/filters and reduce TOCTOU risk.
4. **Response/side-effect control:** return only permitted fields; search/export/filters/caches/jobs must preserve the same policy; audit significant `ALLOW` and `DENY` decisions.

### TypeScript example: reading an invoice by tenant and owner

This example assumes `invoice:read:any` applies within a **specific tenant** and `invoice:read:own` applies to invoices owned by the subject. `verifyUser` and `memberships.findActive` represent existing authentication/authority components; never trust self-asserted client identities.

```typescript
type VerifiedUser = { id: string; issuer: string };
type Membership = { permissions: ReadonlySet<string> };

async function getInvoice(req: Request, res: Response) {
  const user: VerifiedUser = await verifyUser(req); // verified token
  const tenantId = req.params.tenantId;
  const invoiceId = req.params.invoiceId;

  // Verify membership in requested tenant; never trust client roles.
  const membership: Membership | null =
    await memberships.findActive(user.id, tenantId);

  if (!membership) return hidden404(res);

  const canReadAny = membership.permissions.has("invoice:read:any");
  const canReadOwn = membership.permissions.has("invoice:read:own");
  if (!canReadAny && !canReadOwn) return hidden404(res);

  // Parameterized query; never query by bare ID or client-supplied owner.
  const invoice = await db.oneOrNone(
    `SELECT id, amount, status
     FROM invoices
     WHERE id = $1
       AND tenant_id = $2
       AND ($3::boolean OR ($4::boolean AND owner_id = $5))`,
    [invoiceId, tenantId, canReadAny, canReadOwn, user.id]
  );

  // Uniform external result when ID does not exist or is not visible.
  if (!invoice) return hidden404(res);
  return res.status(200).json(invoice);
}

function hidden404(res: Response) {
  return res.status(404)
    .set("Cache-Control", "private, no-store")
    .json({ error: "NOT_FOUND", message: "Resource not found" });
}
```

**Limitations of the example:** real policies may add ACLs, `restricted` labels, field-level rules, invoice status, or delegation rules. When adding those conditions, incorporate them into **both the decision and the data query/projection** before returning data. The permissions above are assumed already bound to the exact tenant; manage caches/revisions so revocations take effect properly.

### Writes must stay safe when state changes

If permissions are checked and another request transfers ownership before update, **TOCTOU** occurs. One approach is transactions or conditional updates:

```sql
UPDATE invoices
SET status = $1
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND revision = $5
RETURNING id, status;
```

Also verify the subject's **update permission** beforehand and treat `0 rows` as an unapplied change; do not emit an "invoice.updated" event if nothing committed. With `update:any` roles, query predicates differ; policy must specify rules explicitly rather than stripping all tenant checks for admins.

### Supporting measures that do not replace authorization

- **Hard-to-guess UUIDs/IDs:** reduce discoverability, yet do not prove the caller has permission.
- **Hiding UI buttons:** improves UX, yet does not stop direct API requests.
- **mTLS/service tokens:** authenticate workloads, yet do not verify the effective user's rights on an object.
- **Rate limiting:** slows brute-force enumeration, yet does not stop a single successful unauthorized read.
- **WAF or API Gateway:** can block attack patterns, yet does not replace service/data-layer PEPs.
- **Encryption at rest:** protects stored data; an endpoint mistakenly returning `ALLOW` still leaks data after decryption.

## 8. Threat modeling caches, tokens, and delegation

### 8.1. Caches and stale permissions

If permissions are cached by `invoiceId` instead of `subject + tenant + action + resource + policy/ACL context`, Alice's `ALLOW` could apply to Bob. If a role is revoked without invalidating the decision cache, Alice can keep accessing resources.

For decision caches, ensure every input affecting policy is represented in the key or covered by a proven equivalent mechanism. **Policy revision, membership revision, resource ACL/owner revision, TTL, and invalidation** must come from trusted sources. Do not cache decisions when dynamic context cannot be safely represented.

### 8.2. Valid token/session with changed permissions

A valid access token does not guarantee roles, memberships, owners, or ACLs reflect current state. If near-instant revocation is required, the server must verify current permission state or use appropriate revision/introspection/revocation mechanisms. Logout and role revocation are distinct events: **logout** invalidates credentials/sessions, whereas **removing a role** must alter **authorization decisions** within the revoked permission scope.

### 8.3. Delegation and asynchronous operations

An export job might be created when Alice is permitted, yet execute after her permissions are revoked. Policy must specify **when permissions are re-evaluated**: at enqueue, at worker start, before reading data, or before commit/link generation. `requestedBy` inside a message does not grant authority; services need verified context, job scope, and least privilege.

## 9. Designing negative tests from the threat model

To verify a horizontal escalation path, tests must target a **real object** the caller **is not permitted to access**; if the ID does not exist, `404` does not prove authorization works.

Setup:

- Tenant A: Alice owns `INV-A1`; Bob owns `INV-A2`; Manager A holds `invoice:read:any` in tenant A.
- Tenant B: Carol owns `INV-B1`; Manager B is admin of tenant B.
- Alice and Bob hold `invoice:read:own` in A; neither holds `read:any`, `export`, or `update`.
- One `restricted` invoice, one attachment, one export job, and deliberately warmed decision caches.

| ID | Subject / action | Object or context | Expected outcome |
| --- | --- | --- | --- |
| P1 | Alice / read | `INV-A1` owned by Alice | ALLOW, permitted fields only |
| N1 | Alice / read | Bob's `INV-A2` in same tenant | DENY or uniform 404 |
| N2 | Alice / read | `INV-B1` in tenant B | DENY, no B content leaked |
| N3 | Manager A / read | `INV-B1` in tenant B | DENY despite admin role in A |
| N4 | Alice / update | Bob's `INV-A2` | No DB update; no success event emitted |
| N5 | Alice / export | Includes `INV-A1` and `INV-A2` | Does not export Bob's invoice |
| N6 | Alice / attachment download | Attachment linked to `INV-A2` | Does not return file or authorized download URL |
| N7 | Alice / list, search, count | Filtered by owner Bob | Does not return metadata of forbidden invoices |
| N8 | Report Service on Alice's behalf / read | Bob's `INV-A2` | DENY when effective user lacks permission |
| N9 | Alice / read after role removal | `INV-A1`, token still unexpired | DENY per defined revocation SLA |
| N10 | Bob / read after Alice warms cache | `INV-A1` | Does not reuse Alice's cached ALLOW |
| N11 | Alice / read after owner transfer | `INV-A1` transferred to new owner | Does not use stale decision |
| N12 | Alice / subscription | Events for `INV-A2` | Receives no unauthorized messages |
| N13 | Unauthorized user / PATCH | Alters `ownerId` in body | Does not take over ownership |
| N14 | Alice / read | Tenant A membership revoked | DENY, even if session remains valid |

**Positive control tests** are vital: Alice reading `INV-A1` and Manager A reading `INV-A2` must return `ALLOW` per policy. If all APIs return 404 due to broken seed/test setup, negative tests can false-pass.

### Integration test example (TypeScript pseudocode)

```typescript
describe("horizontal escalation: invoices", () => {
  let fx: Fixtures;

  beforeEach(async () => {
    fx = await seedIsolatedTenantsAndInvoices();
  });
  afterEach(async () => {
    await fx.cleanup();
  });

  it("prevents Alice from reading Bob's invoice in the same tenant", async () => {
    const response = await fx.asUser("alice")
      .get("/tenants/A/invoices/INV-A2");

    expect(await fx.adminDb.invoiceExists("INV-A2", "A")).toBe(true);
    expect(response.status).toBe(404); // Per existence-hiding policy.
    expect(response.body).toEqual({
      error: "NOT_FOUND",
      message: "Resource not found"
    });
  });

  it("forbids admin A from reading tenant B data", async () => {
    const response = await fx.asUser("managerA")
      .get("/tenants/B/invoices/INV-B1");
    expect(response.status).toBe(404);
  });

  it("causes no side effects if a user edits someone else's invoice", async () => {
    const before = await fx.adminDb.getInvoice("INV-A2", "A");
    const response = await fx.asUser("alice")
      .patch("/tenants/A/invoices/INV-A2")
      .send({ status: "PAID" });

    expect([403, 404]).toContain(response.status); // Per contract.
    expect(await fx.adminDb.getInvoice("INV-A2", "A")).toEqual(before);
    expect(await fx.outbox.count("invoice.updated", "INV-A2")).toBe(0);
  });
});
```

This is **test-harness-dependent pseudocode**, not standalone runnable code. In real tests, status assertions must enforce the **approved contract per endpoint**, rather than accepting `[403,404]` broadly when policy mandates one exact status.

Beyond status/body, inspect **DB rows, events/outbox, export files, cache keys, download URLs, WebSocket messages, audit logs**, and async outputs. Run tests against isolated data with deliberate permissions and verify revocation effective times deterministically rather than using arbitrary `sleep` calls.

## 10. Linking threats to controls and evidence

A threat model is actionable when each risk has an owner and concrete verification:

| Threat ID | Abuse case | Control | Test / evidence |
| --- | --- | --- | --- |
| H-01 | Alice reads Bob's invoice | PEP evaluates owner/ACL and tenant | Test N1 + DENY audit |
| H-02 | Tenant A admin crosses into B | Tenant-scoped membership and roles | Test N3 + tenant query |
| H-03 | Export service used as deputy | Caller identity + effective subject + job scope | Test N8, export content check |
| H-04 | Unauthorized owner change/edit | Update permission + atomic scoped query | Test N4/N13, DB unchanged |
| H-05 | Cached ALLOW shared | Full-context key, revision/invalidation | Test N9/N10/N11 |
| H-06 | Existence probing via metadata | Uniform 404, filter before count | Compare real/hidden 404 + N7 |
| H-07 | Unauthorized events/subscriptions | Authz on subscribe and message dispatch | Test N12, zero messages received |

A threat item may also track **owner**, **open/mitigated/accepted** status, impact, reproduction evidence, policy version, code-change links, and residual-risk approver. Do not mark "mitigated" solely because documentation claims checks exist; require **tests or execution evidence**.

### Auditing for detection and investigation

Internal authorization events should capture enough context to determine:

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-f12",
  "actor": { "kind": "user", "id": "alice" },
  "effective_subject": { "kind": "user", "id": "alice" },
  "action": "invoice:read",
  "resource": { "type": "invoice", "requested_id": "INV-A2" },
  "tenant_id": "A",
  "decision": "DENY",
  "reason_code": "OBJECT_PERMISSION_DENIED",
  "policy_version": "invoice-policy-v7",
  "enforcement_point": "invoice-service"
}
```

Logs must draw the actor from the **verified authentication context**, never from request headers; restrict log-read permissions and omit raw tokens, cookies, secrets, or unnecessary sensitive data. Unauthorized callers may see only a generic `404`; detailed reason codes stay in internal audit logs.

Monitoring anomalies—such as repeated attempts across different owners/tenants, spikes in DENY rates, large exports, or unusual role changes—aids detection. **Monitoring does not replace blocking access**; a single unauthorized request succeeding remains a bug even if it triggers no alert.

## 11. Reviewing design and testing across every trust boundary

When reviewing a new feature touching private data, ask:

1. Who is the authenticated **actor**? Is there a caller service or effective user distinct from the actor?
2. Is the action `read`, `update`, `delete`, `export`, or `admin`? Does it need dedicated permissions?
3. Where is the resource loaded from? Are owner, tenant, ACL, and classification fetched from trusted sources?
4. To which scope are roles/permissions bound? Can tenant A rights be exercised in B?
5. What is the **actual PEP**? Can direct paths to services/workers bypass the gateway?
6. Are related paths covered, such as search, count, attachments, downloads, GraphQL, bulk, and WebSockets?
7. Do queries/repositories constrain tenant and object before returning data or committing?
8. Are caches, JWT role claims, memberships, and ACLs refreshed when permissions change?
9. When attributes are missing or the PDP errors, does the API **fail closed**?
10. Do tests verify the forbidden resource actually exists, the response leaks no data, and mutations produce zero side effects?
11. Are actor, action, resource reference, tenant, policy version, and decision audited within protected scope?
12. Are **legitimate sharing, approved cross-tenant admin, or exceptional system privileges** explicitly documented and tested separately?

## 12. Threat modeling exercise

A project management platform has:

- Tenant A: Minh and Huy are both `project-member`; Minh may only edit document `DOC-1`, while Huy owns `DOC-2`.
- Tenant B: Lan is `tenant-admin`, authorized to manage B's projects.
- `Document Service` serves REST and GraphQL. `Search Service` returns `totalCount`; `Export Worker` creates ZIPs from a list of document IDs.
- Permission cache uses key `document:read:{documentId}`; owner permissions change when a document is transferred.

The engineering team checks tokens and the `project-member` role at the gateway, while `DocumentService.getById` queries solely by ID.

Complete the following:

1. Draw a data flow diagram and mark **at least four trust boundaries**.
2. Identify **assets, actors, targets, legitimate permissions**, and **two distinct horizontal escalation paths**: same tenant / different owner, and across two tenants.
3. Describe **one attack path** structured as preconditions → request → missing check → affected data/side effects.
4. Build a **decision table** for Minh reading/editing DOC-1, DOC-2, and a tenant B document; add Lan attempting to read tenant A.
5. Design changes across the API, repository, Search, GraphQL, Export Worker, and cache to block these paths.
6. Write **at least eight negative tests** with real fixtures; verify 403/404 per policy, unchanged DB, and non-leaking counts/exports.
7. Map threat IDs to remediation owners, priorities, regression tests, and audit events; note residual risk if permission updates propagate asynchronously.

**Self-assessment criteria:** the reader can pinpoint **where a valid identity is used outside its authorized scope**, clearly demonstrate subject–action–resource–context boundaries, and present test evidence that all relevant access paths enforce the same policy.

## Key Takeaways

**Horizontal escalation** does not require an attacker to become an admin: **a valid identity accessing peer-level resources or actions outside permitted scope** is enough. Effective threat modeling starts from assets, actors, data flows, and trust boundaries, then derives attack paths, security invariants, enforcement points, negative tests, and audit trails. The core defense is **server-side authorization matching exact subject, action, resource, and context**, never trusting client-asserted IDs/tenants, and never allowing caches, privileged services, or async jobs to bypass object- and tenant-level permissions.
