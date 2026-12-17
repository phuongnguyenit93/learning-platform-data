# Object-Level Authorization

## 1. Problem: Authenticated, Yet Still Able to Read Someone Else's Object?

An API can authenticate the caller accurately, verify the access token signature, accept only HTTPS connections, and still leak data. The reason is that the API may know **who is calling**, without checking **whether that caller is permitted to perform that specific action on that specific object**.

Consider an endpoint on an invoice management platform:

~~~http
GET /api/v1/invoices/inv-1029
Authorization: Bearer <token-of-user-A>
~~~

If the handler only checks the token and queries `invoices` by `id`, a user in tenant A can swap `inv-1029` for the identifier of a tenant B invoice. The API may then return out-of-scope data. This is a form of **Broken Object Level Authorization (BOLA)**, commonly associated with **Insecure Direct Object Reference (IDOR)**. The flaw is not whether IDs are easy or hard to guess, but that the access operation is not bound to an **authorized subject, action, and object**.

This case study develops a design for a multi-tenant invoice API, moving from threat modeling and root-cause tracing to remediation, testing, and operations. System names, users, versions, figures, and sample code are all **hypothetical**, not real incidents.

Within module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, this directly applies:

- **Least privilege:** users, service accounts, and workers access only the objects and actions required.
- **Secure defaults:** missing objects, tenants, permissions, or trustworthy evidence never grant access.
- **Defense in depth:** API PEP combined with tenant-scoped queries, DB/RLS, storage IAM, and worker authorization.
- **Fail-secure error handling:** PDP timeouts, unretrievable attributes, or invalid policies never become `allow`.
- **Trust boundaries:** tenant/role must not be taken arbitrarily from client-controlled URLs/headers/bodies.
- **Attack surface minimization:** removing unnecessary endpoints or data-access paths, narrowing backend privileges and file download URLs.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **authentication**, **function-level authorization**, and **object-level authorization**.
2. Model subject–action–object–context with trusted attribute sources.
3. Detect BOLA across read, write, list, search, batch, GraphQL, export, and storage paths.
4. Design authorization enforcement points that cannot be bypassed via services or workers.
5. Apply tenant-scoped queries, policy engines, RLS, and purpose-built mutation constraints.
6. Test for **TOCTOU**, stale caches, old tokens, and asynchronous requests.
7. Write negative tests, permission-matrix tests, and audit trails sufficient to verify invariants.
8. Plan incremental remediation of legacy APIs without reopening unauthorized access paths.

## 2. System Context and Assets to Protect

The **InvoiceHub** platform serves multiple businesses; each business is a **tenant**. Each tenant has employees with roles, allowing them to view, edit, download attachments, approve, and export invoice reports. Certain support staff may assist other tenants, but only through a time-bound, audited privileged workflow.

### 2.1. Hypothetical Data and Endpoints

| Resource | Permission-Relevant Attributes | Example Endpoint |
| --- | --- | --- |
| Invoice | `id`, `tenant_id`, `owner_id`, `status`, `classification` | `GET /invoices/{id}`, `PATCH /invoices/{id}` |
| Attachment | `id`, `invoice_id`, `storage_key`, `tenant_id` | `GET /attachments/{id}/download` |
| Export job | `id`, `requested_by`, `tenant_id`, `status` | `POST /exports`, `GET /exports/{id}` |
| Approval | `invoice_id`, `approver_id`, `approval_state` | `POST /invoices/{id}/approve` |
| Audit record | `actor_ref`, `action`, `resource_ref`, `effect` | Dedicated access path for audit-authorized principals |
| Tenant membership | `subject_ref`, `tenant_id`, `role`, `active` | Authorization data source, not client-updatable |

One tenant may have multiple permission groups; the same person may belong to multiple tenants with different roles. Therefore, do not assume **a user with the "editor" role may edit any invoice**. A role is meaningful only when bound to tenant, resource, action, state, and all mandatory business conditions.

### 2.2. Initial Architecture

~~~text
                           Internet
                              |
                        [API Gateway]
                    authentication + routing
                              |
                +-------------+--------------+
                |                            |
          [Invoice API]                 [Report API]
                |                            |
                |                     [Export Queue]
                |                            |
                |                      [Export Worker]
                |                            |
                +------------+---------------+
                             |
                      [Shared Database]
                             |
                       [Object Storage]
                             |
                       [Download URL]

             [Support/Admin Console] ---> [Shared Database]
~~~

**Invoice data, reports, attachments, and exports** are the assets; APIs, workers, query layers, and storage are the components capable of producing effects. An authorization decision at the gateway is insufficient to protect remaining paths if they can access the database or object storage directly.

### 2.3. Subjects and Actions

| Subject | Example Valid Action | Not Granted by Default |
| --- | --- | --- |
| Tenant A `viewer` | Read permitted tenant A invoices | Edit, export, or view tenant B invoices |
| Tenant A `editor` | Read and edit tenant A invoices in `draft` | Approve self-created invoices where SoD applies |
| Tenant A `approver` | Approve tenant A invoices under assigned conditions | Approve any invoice across all tenants |
| Tenant A `exporter` | Export tenant A invoice sets within scope | Export other tenants' data or restricted data |
| Support engineer | View objects under an approved ticket/capability | Read any customer data simply for belonging to support |
| Export worker | Execute valid jobs with narrow privileges | Use service credentials to read arbitrary objects |

The roles above are illustrative only. **Actual policies must explicitly define** which functions inherit permissions, whether impersonation is allowed, separation-of-duties conditions, and data-state requirements.

## 3. Defining Security Invariants Before Writing Code

Instead of asking "which middleware should we add?", define behaviors that **must never occur**, even under network errors, caching, or async paths:

1. **Tenant isolation:** tenant A subjects never read, edit, delete, approve, or export tenant B objects without an explicitly approved cross-tenant exception.
2. **Action-specific authorization:** permission to read an invoice does not automatically imply permission to edit, approve, download attachments, or bulk-export.
3. **Object-derived attributes:** tenant, owner, classification, and status used in decisions must come from trusted sources, never caller body/headers.
4. **No implicit allow:** missing principal, object, permission, policy, or PDP/PIP failures must lead to denial or an appropriately restricted state.
5. **Complete mediation:** every access path to an object or its replicas is controlled, including queues, storage, search, reporting, and admin.
6. **Freshness of rights:** sensitive actions obey contracts regarding when permission revocations take effect, including in queues and caches.
7. **Auditability:** allow/deny decisions involving sensitive resources yield explainable evidence without leaking tokens or unnecessary customer data.

A conceptual specification:

~~~text
ALLOW(subject, action, object, context) only if:
    subject is authenticated under a trusted identity
    AND subject is authorized for this action
    AND object belongs to allowed tenant/scope
    AND object state permits the action
    AND required context and policy are verified

Otherwise: DENY or safe restricted behavior
~~~

**Do not confuse a nonexistent object with an unauthorized object.** Depending on existence-hiding requirements, an API may return `404` for out-of-scope objects as well; on the server side, however, data must still never be disclosed or modified.

### 3.1. "Allow" Requires Positive Evidence

Logic like `if (!isBanned) allow` is dangerous if `isBanned` returns false when the data source fails or no policy is found. Decisions should rest on **explicitly granted permissions**, within the right scope and time window; missing essential data must never turn into grounds for granting access.

### 3.2. Scope of a Single Decision

An `ALLOW invoice.read` decision for `inv-A17` applies only to the evaluated subject, object, action, and context. Never generalize it to:

- Other invoices in the same tenant if policy applies per owner.
- An entire list or export.
- Sensitive fields outside the permitted projection.
- Async jobs running after permissions or invoice state changed.
- Object storage URLs copied to another person.

Object-level authorization is not just checking equality on `tenant_id`: it is a **policy predicate over the exact resource and operation**.

## 4. Threat Model and Identifying Bypass Paths

### 4.1. Actors, Entry Points, and Trust Boundaries

An attacker in this case study may be a **legitimate user of tenant A**, holding a real token but lacking permission on tenant B invoices. Therefore, "authenticated" alone does not stop privilege escalation across objects.

| Trust Boundary | Externally Controllable Inputs | Data to Verify at Destination |
| --- | --- | --- |
| Browser → API Gateway | URL, query, JSON body, headers, token | Token issuer/audience/expiry and trusted principal |
| Gateway → Invoice API | Identity headers, request ID, forwarded token | Principal provenance, action, tenant, and object |
| Invoice API → Database | Object ID, filters, sorts, relations | Scoped query and matching DB role |
| API → Queue → Worker | Job payload, invoice ID list, enqueue state | Message origin, user/workload, permissions at execution |
| API/Worker → Object Store | Storage key, signed URL, ACL | Permission on exact object and method |
| Admin → Internal API/DB | Ticket, supported tenant, reason | Approved special privilege, scope, and audit |

### 4.2. Same Object, Multiple Access Paths

~~~text
                                    +----> GET /invoices/{id}
                                    |
 Subject ---> Gateway ---> API -----+----> PATCH /invoices/{id}
                                    |
                                    +----> GET /invoices?filter=...
                                    |
                                    +----> /attachments/{id}/download
                                    |
                                    +----> POST /exports ---> Queue ---> Worker
                                                                  |
 Support/Admin -----------------------------------------------> DB/Storage
~~~

If a `GET` path is blocked yet a search endpoint returns the same data, **the invariant has failed**. Inventories must therefore be driven by **resources and all effect-producing paths**, not merely controller lists.

### 4.3. Distinguishing BOLA from Related Vulnerability Classes

| Vulnerability Class | Check Question | Example |
| --- | --- | --- |
| **BOLA / IDOR** | The user may invoke the action, but are they authorized on **this object**? | User A reads invoice B via ID |
| **Broken Function Level Authorization** | Is the user authorized to invoke **this function**? | Viewer calls admin endpoint to delete invoice |
| **Mass assignment** | Is the caller allowed to modify **this attribute**? | User modifies `tenant_id` or `is_approved` via PATCH |
| **Excessive data exposure** | Does the response return fields outside authorized scope? | Viewer reads valid invoice yet receives sensitive internal notes |
| **Business logic flaw** | Does the operation obey related business rules? | Creator self-approves when policy requires two people |
| **Authentication flaw** | From what source is the principal proven? | Server trusts client-supplied `X-User-Id` |

These classes often co-occur. Fixing object-level authorization only on the read endpoint will not automatically fix mass assignment on update endpoints or worker export privileges.

## 5. Analyzing API Code Vulnerable to BOLA

### 5.1. Handler Checking Only Login

~~~typescript
// INSECURE CODE — for analysis only.
async function getInvoice(req: Request) {
  const principal = await authenticate(req);
  if (!principal) throw unauthorized();

  return invoices.findUnique({
    where: { id: req.params.invoiceId }
  });
}
~~~

Here, `authenticate` may be completely sound. However, `findUnique` uses only the client-supplied ID; **there is no visible tenant or ownership/permission check**. Unless another layer blocks it, an out-of-scope ID can be retrieved.

To assess accurately, check:

- Does the database enforce RLS for the active DB role?
- Does shared middleware or a repository inject permission predicates?
- Is the ID mapped through a server-side scope-checked source?
- Does the endpoint serve production and do direct paths bypass other layers?

Without context, this is a **strong BOLA signal worth investigating**, not automatic proof that production is leaking data.

### 5.2. Fixes That Look Safe but Are Insufficient

~~~typescript
// WRONG if tenantId comes from client without checking principal.
return invoices.findFirst({
  where: {
    id: req.params.invoiceId,
    tenantId: req.query.tenantId
  }
});

// WRONG: client-claimed role grants no rights over arbitrary objects.
if (req.body.role === "editor") {
  return invoices.findUnique({ where: { id: req.params.invoiceId } });
}

// WRONG: hard-to-guess UUID is not authorization.
return invoices.findUnique({ where: { id: parseUuid(req.params.id) } });
~~~

A sufficiently random UUID can reduce **object ID guessing**, but does not eliminate the authorization requirement when IDs appear via shared URLs, logs, notifications, referrers, or prior access.

### 5.3. The Mistake of "Tenant Is Authorized, So the Object Is Safe"

Checking `user.tenant === req.tenant` is insufficient if `invoiceId` belongs to another tenant. Likewise, if someone belongs to both tenant A and B, a session bound to tenant A must not automatically apply A's `editor` role to modify invoice B.

Correct invariants bind **permission, tenant, and object**:

~~~text
subject.membership(tenant-A).role = editor
subject.membership(tenant-B).role = viewer

invoice-A: tenant-A, state=draft
invoice-B: tenant-B, state=draft

action = invoice.update
  invoice-A -> may ALLOW if all other conditions pass
  invoice-B -> DENY because viewer in tenant-B lacks update
~~~

Every permission must be evaluated within the **scope defined by its issuing source**, not merely by a global role name.

## 6. Designing an Object-Level Authorization Contract

Instead of letting each handler check arbitrary roles, the system needs an explicit authorization contract. Every decision must describe **subject, action, resource, context, and policy**.

### 6.1. Policy with Business Conditions

For the case study, an illustrative policy:

| Action | Allowance Conditions (All Necessary) |
| --- | --- |
| `invoice.read` | Subject holds valid membership in invoice's owning tenant, has read permission in scope, and invoice is not policy-blocked |
| `invoice.update` | Subject has edit rights in invoice's tenant, invoice is `draft`, modified fields are allowlisted, and no other invariant is violated |
| `invoice.approve` | Subject has approval rights, invoice is in an approvable state, separation-of-duties conditions are met |
| `invoice.export` | Subject holds current export rights and every exported invoice is within the permitted object scope |
| `attachment.download` | Subject has attachment download rights, access to the parent invoice, and matching object storage key scope |
| `exportjob.read` | Subject has permission to view jobs in the tenant, with appropriate ownership/job role conditions |

**Do not infer actions mechanically from HTTP verbs.** A `GET` endpoint might create a signed URL, a `POST` might execute an approval, and a `PATCH` might update sensitive fields requiring distinct authorization.

A semantic policy representation:

~~~text
allow invoice.update if:
    principal.isAuthenticated
    AND membership(principal, invoice.tenantId).isActive
    AND membership(principal, invoice.tenantId).has("invoice:update")
    AND invoice.state == "draft"
    AND requestedFields subsetOf allowedEditableFields
    AND policyAndAttributesAreFreshEnough

deny otherwise
~~~

### 6.2. Trusted Information Structures

~~~typescript
type Action =
  | "invoice.read"
  | "invoice.update"
  | "invoice.approve"
  | "invoice.export"
  | "attachment.download"
  | "exportjob.read";

type Principal = {
  subjectRef: string;
  authenticated: true;
  // Verified from session/token/workload per trust boundary.
};

type InvoiceResource = {
  id: string;
  tenantId: string;
  createdBy: string;
  state: "draft" | "submitted" | "approved" | "cancelled";
  classification: "standard" | "restricted";
  version: number;
};

type AuthorizationContext = {
  requestedAction: Action;
  activeTenantRef: string;
  purpose?: string;
  assuranceLevel?: string;
};

type Decision =
  | { effect: "allow"; decisionId: string; policyDigest: string }
  | { effect: "deny"; decisionId: string; reasonCode: string };
~~~

These are illustrative interfaces, not a complete production API. `Principal` must be constructed by trusted middleware; `InvoiceResource` must come from an authoritative resource source; `activeTenantRef`, if user-selected, must be verified against membership rather than trusted independently.

### 6.3. Roles of PEP, PDP, and PIP

- **PEP (Policy Enforcement Point):** component that blocks requests or side effects lacking a valid allow decision.
- **PDP (Policy Decision Point):** policy evaluator producing decisions by version and context.
- **PIP (Policy Information Point):** source supplying memberships, invoice state, classification, and auth attributes.
- **PAP (Policy Administration Point):** where policies are edited and approved; callers typically have no access here.

~~~text
         [Authenticated request]
                    |
                    v
              [API: PEP]
                 |    |
                 |    +---> [Invoice repository: resource attributes]
                 |
                 v
              [PDP] <---- [PIP: roles, tenant membership]
                 |
          ALLOW / DENY / ERROR
                 |
                 v
          [PEP enforces before side effect]
                 |
                 v
           [DB or Object Storage]
~~~

A PDP returning `allow` does not mean a resource is protected if the PEP fails to enforce it or another path skips the PEP. The **reference monitor** model requires **complete mediation**: every protected access must go through appropriate mediation, even when enforcement is distributed across layers.

### 6.4. Errors Must Never Automatically Become Allow

A PDP may return `DENY`, `INDETERMINATE`, or time out. The PEP must never interpret a `404 policy` error or `null` as "no deny rule found, so proceed." For sensitive actions, if verification fails, **do not execute the action**; responses may be `403`, `503`, or pending states per HTTP/UX contract, but the security outcome must be **zero side effects**.

## 7. Fixing the Single-Invoice Read Endpoint with Layered Controls

### 7.1. Requirements and PEP Placement

Suppose a request reads invoice `inv-A17`. Ensure:

1. Verify token and construct principal strictly from verified sources.
2. Parse ID against valid format, rejecting malformed inputs.
3. Determine valid tenant scope for the session/principal.
4. Load only invoices belonging to the permitted tenant or load via a scope-enforcing repository.
5. Check role/action/object state on that exact invoice.
6. Return a projection/DTO containing only readable fields.
7. Audit decisions sufficiently for investigation without leaking sensitive data.

### 7.2. TypeScript/ORM Example

~~~typescript
// Illustrative design flow, not copy-paste production code.
async function readInvoice(req: Request): Promise<InvoiceDto> {
  // middleware must verify signature/issuer/audience/session.
  const principal = await trustedAuthn.getPrincipal(req);
  if (!principal) throw unauthorized();

  const invoiceId = parseInvoiceId(req.params.invoiceId);
  const tenantRef = await trustedTenantContext.forPrincipal(
    principal,
    req
  );
  // forPrincipal must verify membership, never trust tenant query param.
  if (!tenantRef) throw forbidden();

  const invoice = await invoiceRepository.findWithinTenant({
    id: invoiceId,
    tenantId: tenantRef
  });
  if (!invoice) throw notFound();

  const decision = await authorization.authorize({
    principal,
    action: "invoice.read",
    resource: invoice
  });

  if (decision.effect !== "allow") throw forbidden();

  // Never serialize the full entity which may hold sensitive fields.
  return invoiceDtoForPrincipal(invoice, principal);
}
~~~

`trustedAuthn`, `trustedTenantContext`, `authorization`, and the DTO mapper are hypothetical interfaces. A real handler also needs fail-secure catching of PDP/PIP errors, controlled logging, timeouts, resource versioning, and concurrency handling.

### 7.3. Do Not Let the Repository Become a Bypass Path

If a service exposes `findById(id)` returning any invoice and any handler can call it, a new endpoint will eventually forget the tenant check.

One way to clarify the interface:

~~~typescript
interface InvoiceRepository {
  findWithinTenant(input: {
    id: string;
    tenantId: string;
  }): Promise<InvoiceResource | null>;

  findVisiblePage(input: {
    tenantId: string;
    filter: SafeInvoiceFilter;
    limit: number;
    cursor?: string;
  }): Promise<InvoiceResource[]>;
}
~~~

This does not replace complex owner/role authorization policies on its own, but forces callers to supply an **explicit query scope**, lowering the risk of accidentally reading cross-tenant objects. Restricting export/DB credentials and using database RLS where suitable mitigates impact if a handler errs.

### 7.4. Return 403 or 404?

When a user is not allowed to know whether an object exists, many APIs choose **404** for both "missing object" and "out-of-scope object." However:

- Do not leak existence via body, headers, caches, or easily observable timing if required by security.
- Server-side audits must still record the accurate internal reason without writing data into response bodies.
- Never use a 404 status to mask an unpatched flaw; **what matters is never retrieving or returning unauthorized objects**.
- Some business contracts deliberately choose 403—for instance, when a resource is clearly in scope but the user lacks the action; stay consistent and test it.

Never return `200` with data and try to hide fields on the frontend; enforcement must occur before data leaves the server.

## 8. List, Search, Filter, and Pagination: Multiple Objects per Request

BOLA does not happen only in `GET /invoices/{id}`. List endpoints can inadvertently return thousands of out-of-scope objects.

### 8.1. List Query Anti-Pattern

~~~sql
-- INSECURE when API serves multiple tenants.
SELECT id, amount, tenant_id, created_at
FROM invoices
WHERE created_at >= :from_time
ORDER BY created_at DESC
LIMIT :page_size;
~~~

Instead of trusting `tenant_id` from a query string, constrain the query by the verified tenant:

~~~sql
-- Illustrative tenant-scoped query; values are parameterized.
SELECT id, amount, created_at
FROM invoices
WHERE tenant_id = :trusted_tenant_id
  AND created_at >= :from_time
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

In practice, ownership, roles, classification, and invoice status also apply. If a user may view only invoices they own, tenant filtering alone is insufficient. Policy predicates can be pushed into the query or enforced via an equivalent mechanism designed to prevent leaks.

### 8.2. "Fetch Everything Then Filter in App" Can Be Insecure

~~~typescript
// Risk: loads out-of-scope data into memory, logs/caches.
const allInvoices = await db.invoice.findMany();
return allInvoices.filter((invoice) => invoice.tenantId === tenantRef);
~~~

Even if the final response filters properly, this loads unnecessary data into memory, logging, APM, or error branches. It also breaks pagination: applying `LIMIT 50` before tenant filtering may return fewer valid objects than expected, and counts/totals can leak other tenants' sizes.

**Prefer filtering at the data source**, combined with object-level authorization for rules that cannot be pushed down to queries. For search indexes and analytics, verify multi-tenant filtering across every query path.

### 8.3. Do Not Let Arbitrary Filters/Sorts Bypass Scope

Callers might supply filters such as:

~~~http
GET /api/v1/invoices?tenant_id=tenant-B&status=approved&sort=amount
~~~

The API must never adopt that `tenant_id` as a granted scope. If a tenant-switching mode exists, **verify membership in the selected tenant** and the subject's permissions there. Filter and sort fields must be allowlisted, parameterized, and bounded in size and query cost.

### 8.4. Cursor Pagination and Counts

Cursors are sometimes encoded from `last_id`, `created_at`, or query state. Verify or bind cursors to the user/tenant scope, filters, and appropriate version; never let an untrusted cursor drop tenant constraints. Any `count`, `summary`, or `total_amount` endpoint is also a data read path: aggregations can leak information even without returning individual invoices.

### 8.5. GraphQL, Nested Resolvers, and DataLoaders

A GraphQL `invoice(id)` resolver might be protected while `customer { invoices }` omits per-object permission checks. A DataLoader keyed solely by `invoice_id` risks sharing cached data across subjects/tenants if the cache lifetime is improperly shared.

Every resolver and cache must ensure:

- Principal and tenant identity are passed via an authenticated context.
- Objects are loaded under scope and action constraints.
- The same object never becomes accessible via an alternate nested query path.
- DataLoaders/caches never share `allow` decisions or sensitive results across principals.

**Neither GraphQL schemas nor REST routers solve object authorization automatically.** It must be an invariant across every entry point and data access path.

## 9. Mutations, Field-Level Permissions, and the TOCTOU Problem

On write paths, BOLA can cause **unauthorized modification, deletion, or approval of objects**, not just reads. Policies must be checked as close to the write operation as possible.

### 9.1. PATCH Vulnerable to Mass Assignment

~~~typescript
// INSECURE CODE: caller can modify security-sensitive fields too.
await db.invoice.update({
  where: { id: req.params.id },
  data: req.body
});
~~~

Even when a caller is allowed to edit `description`, that does not grant permission to modify `tenantId`, `approvedBy`, `ownerId`, or `status`. Validating field names alone is not enough; `invoice.update` also depends on object state and role.

### 9.2. Restricting Fields and Target Objects

~~~typescript
type InvoiceUpdateInput = {
  description?: string;
  referenceNumber?: string;
};

async function updateDraftInvoice(req: Request) {
  const principal = await trustedAuthn.getPrincipal(req);
  if (!principal) throw unauthorized();

  const input: InvoiceUpdateInput = parseAllowedUpdateFields(req.body);
  const id = parseInvoiceId(req.params.id);
  const tenantId = await trustedTenantContext.forPrincipal(principal, req);
  if (!tenantId) throw forbidden();

  // Illustrative code must run inside an appropriate transaction/conditional
  // mutation to avoid state changing after the read step.
  return invoiceService.updateWithAuthorization({
    principal,
    tenantId,
    id,
    input
  });
}
~~~

Here, `parseAllowedUpdateFields` must **explicitly reject or strip disallowed fields**, preventing the ORM from ingesting the whole body. `updateWithAuthorization` must verify action, tenant, state, and execute writes with concurrency guards; splitting into a helper function alone does not ensure safety.

### 9.3. TOCTOU: Valid at Check Time, Invalid at Write Time

~~~text
T1: load invoice inv-A17; sees tenant A, state=draft
T2: authorize invoice.update -> ALLOW
T3: another process transitions invoice to approved
T4: code updates by ID without checking state/version -> violation
~~~

This is **time-of-check to time-of-use**. Mitigations include:

- Transactions with appropriate isolation levels for invariants.
- Conditional mutations including `tenant_id`, `status`, and `version` in `WHERE`.
- Optimistic concurrency control / ETags to detect modified records.
- Rechecking permissions when subjects/entitlements may be revoked between milestones.
- Consistent locks or authorization mechanisms when multiple tables participate in an invariant.

An SQL example:

~~~sql
UPDATE invoices
SET description = :validated_description,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, tenant_id, status, version;
~~~

In a real architecture, this SQL must run after the proper **action permission check**; it simply reinforces scope/state guards at write time. If zero rows are updated, the handler must handle conflict/not-found/forbidden per contract without leaking out-of-scope objects.

### 9.4. Separation of Duties During Approval

Invoice approval policies may require the creator and approver to be distinct principals. `invoice.approve` must additionally verify:

~~~text
principal.hasPermission(invoice.tenantId, "invoice:approve")
AND invoice.status == "submitted"
AND invoice.createdBy != principal.subjectRef
AND requiredAssuranceSatisfied
~~~

This illustrates a business requirement, not a mandatory rule for all products. If exceptions are needed, enforce **dedicated permissions, scope, audits, and approval criteria**. Never use a blanket `isAdmin` flag to bypass every condition.

## 10. Parent–Child Objects, Attachments, and Direct Storage Paths

An attachment is typically downloadable because the user holds permission on the **parent invoice** and for the corresponding file type/action. If the endpoint checks only the attachment ID, a user can attempt to fetch files from another invoice.

### 10.1. Object Relationships Do Not Grant Permissions Automatically

~~~text
Tenant A
  Invoice inv-A17
      |
      +-- Attachment att-100 (private)

Tenant B
  Invoice inv-B42
      |
      +-- Attachment att-920 (private)
~~~

A `GET /attachments/att-920/download` request from a tenant A user must be rejected even if the user may download `att-100`. Authorization must verify:

1. The attachment exists within an authorized access scope.
2. The `attachment.invoice_id` relation points to the right invoice.
3. The actual tenant of the attachment/invoice is consistent; never trust body `tenantId`.
4. The subject holds attachment download permission for that invoice.
5. File classification and invoice state do not forbid download.
6. Storage permits only the exact object/method after PEP authorization.

### 10.2. Do Not Rely Solely on Storage Key Prefix Checks

An object key like `tenant-A/invoice-17/receipt.pdf` helps organize buckets, but client-supplied string prefixes should not serve as authorization proof. With write or move permissions, keys can change; the attachment–invoice mapping in the database must be verified. Specifically, never allow clients to supply arbitrary keys or paths and receive read access to those objects.

### 10.3. Capabilities / Pre-Signed URLs

An API may generate a pre-signed URL for direct download from object storage:

~~~text
User -> API
          | trusted principal + attachment/invoice authz
          v
      Sign narrow capability (object + method + expiry)
          |
          v
      User -> Object Storage
~~~

A signed URL is a **capability**: whoever holds the URL can exercise the granted privilege within its conditions and validity window. Control:

- Issue URLs only after checking the **exact object and action**.
- Constrain object/method/headers tightly where applicable.
- Keep TTLs short, proportionate to download time and revocation requirements.
- Avoid logging URLs in analytics, referrers, or log streams.
- Bucket/object IAM must have no unintended public/anonymous bypasses.
- If the product requires immediate revocation, explain how active URLs are invalidated; a short TTL **does not equal immediate revocation**.

Changing a user's tenant does not invalidate an already-issued URL if object storage does not check current tenant membership. Document the validity contract or proxy downloads through a PEP checking permissions on every request.

### 10.4. Exported Files Are New Objects

Once a worker writes `export-job-17.csv`, that export becomes a distinct managed resource. Checking permissions only at job creation is insufficient:

- `GET /exports/{jobId}` must check permission to view the job.
- File downloads must check permissions on the **export artifact** or a restricted capability.
- Object keys must not be guessable and downloadable via another uncontrolled service.
- Establish retention, deletion, data classification, and access lifecycle once the requester leaves the tenant.
- Logs and monitoring must not inadvertently capture URLs or file contents.

## 11. Batch APIs and Background Workers: Execution-Time Authz

In an invoice export API, a user selects a list of IDs and triggers export. A single request may include **many distinct objects**, potentially spanning multiple tenants due to client bugs or adversarial behavior. A single generic `invoice.export` check does not prove every invoice ID is valid.

### 11.1. Export Anti-Pattern

~~~typescript
// INSECURE: invoiceIds and tenantId are client-supplied.
async function submitExport(req: Request) {
  await requireAuthenticated(req);
  await exportQueue.send({
    tenantId: req.body.tenantId,
    invoiceIds: req.body.invoiceIds,
    authorized: true
  });
}

// INSECURE: worker trusts flag and reads all invoices by ID.
async function handleExport(msg: ExportMessage) {
  if (!msg.authorized) return;
  const rows = await db.invoice.findMany({
    where: { id: { in: msg.invoiceIds } }
  });
  await storage.writeCsv(rows);
}
~~~

Risks include **tenant spoofing**, mixed-scope ID lists, missing `invoice.export` enforcement at the worker, permission loss between enqueue and execution, and storage writing files under wrong keys/ACLs.

### 11.2. A Safer Design Flow

~~~text
Request authenticated
        |
        v
Resolve subject + permitted tenant context
        |
        v
Validate action and requested object set
        |
        v
Authorize creation of scoped export job
        |
        v
Queue job references (no permanent "allowed" flag)
        |
        v
Worker authenticates producer/workload
        |
        v
Reload current subject, permissions and objects
        |
        v
Authorize export at execution under freshness contract
        |
        v
Generate only authorized rows -> restricted export object
        |
        v
Audit + controlled download
~~~

At **enqueue time**, the API authorizes who may request the job, the tenant, and the specified objects. At **execution time**, the worker re-verifies the requester, objects, and current permissions per contract. Never replace checks with an unbounded/unexpired `authorized: true` flag.

### 11.3. Batch Authorization: All-or-Nothing or Partial?

Both contracts can be valid depending on product semantics:

- **All-or-nothing:** if any ID is unauthorized, reject the entire batch and export nothing.
- **Partial authorization:** export only permitted objects and report excluded items; take care not to leak the existence or metadata of out-of-scope objects.

Never silently filter out unauthorized items and report "exported all requested" when users expect exactness; equally, never leak secret IDs from other tenants in error messages. For sensitive data, **all-or-nothing** is often simpler to audit, though selection should follow product contracts.

### 11.4. Long-Running Jobs and Revoked Permissions

~~~text
09:59 User has invoice:export; job is enqueued.
10:00 Admin revokes invoice:export.
10:03 Worker starts executing job.
10:08 Job finishes and issues URL.
~~~

If the contract states "no new export actions permitted after revocation," the worker must not rely on a JWT/role captured at 09:59. It must read sufficiently fresh permissions at execution and **deny/suspend** when unable to verify.

For long-running jobs, define when permissions must remain valid: at start, per data chunk, before file write, or at URL issuance. If canceling in-flight jobs upon revocation is required, implement checkpoints/cancellation, clean up temp files, and prevent publishing partial artifacts. Never promise "instant revocation" based solely on a cache TTL.

### 11.5. Retries, Replays, and Idempotency

A message may be redelivered when a worker crashes or a queue retries. When re-running authorization at each execution, preserve traces and fail securely:

1. Authenticate producer identity and worker privileges on the queue.
2. Bind `job_id`, `tenant_ref`, referenced object list, and checked purpose in protected metadata.
3. Never allow callers to select an older policy version to bypass rules.
4. Reauthorize on retries per contract; never trust stored decisions indefinitely.
5. Use idempotency to avoid creating duplicate files or issuing multiple URLs for one job.
6. If permissions were revoked, transition the job to an audited denied/canceled state rather than retrying endlessly hoping for an allow.

**Workload authentication** (trusting a worker to query the database) differs from **originating user authorization** and **job authorization**. All three may require verification depending on the delegation model and must never be collapsed into a single shared admin role.

## 12. Permission State Contracts, Caching, and Policy Changes

An object can change tenant/owner/status, and a subject can have roles revoked. Authorization caching can easily turn a previously valid decision into a **wrong allow** if version or TTL is missing.

### 12.1. Context-Deficient Cache Keys

~~~typescript
// RISKY PATTERN: shares decision cache across everyone.
const key = "invoice:" + invoiceId;
const cachedDecision = await authzCache.get(key);
if (cachedDecision === "allow") return invoice;
~~~

User A being permitted to read `inv-A17` does not mean user B is also permitted. Cached decisions depend on multiple variables:

~~~text
subject_ref
+ tenant/scope
+ action
+ object_ref
+ policy_digest/epoch
+ entitlement_revision
+ relevant_object_revision
+ other_policy_context
~~~

This lists variables to consider, not a universal plug-and-play key for every API. If policy depends on device assurance, time, or source IP, caches must reflect that context or avoid caching decisions altogether.

### 12.2. Revocation Does Not Equal Expiration

A self-contained token with a one-hour lifetime carrying role `exporter` remains cryptographically valid after an admin revokes the permission. If APIs/workers check only signature and `exp`, a **stale window remains until token expiry**.

Mitigation strategies include:

| Mechanism | Benefit | Limitation |
| --- | --- | --- |
| Short-lived access tokens | Limits window for stale claims | Does not revoke immediately within active TTL |
| Online entitlement/PDP check | Retrieves latest state per source guarantees | Depends on network, consistency, and timeouts |
| Epoch/revocation version | Rejects overly stale tokens/caches by revision | Requires trusted epoch source and propagation guarantees |
| Push invalidation | Reduces propagation latency | Events can drop or nodes can be offline |
| Bounded leases | Caps maximum lifetime of stale state | Does not guarantee instant revocation while lease holds |
| No allow-caching for sensitive actions | Reduces cross-context reuse | Increases load on decision source |

Solutions must match the **consistency level required per action**. No caching scheme can simultaneously promise infinite offline operation and instantaneous global revocation.

### 12.3. Versioned Policy Artifacts and Schemas

A PDP might run policy v13 while a worker still runs v12. If v13 closed a cross-tenant bug, the v12 worker remains an active weak path. Track and enforce:

- `policy_id`, immutable digest, and allowed release/epoch.
- Attribute schema version and engine compatibility.
- Which version each node/worker currently runs.
- Stale/lease thresholds and conditions to halt sensitive actions.
- Deny reasons when versions or attributes fail freshness contracts.

**Signing an artifact does not prove it is still authorized for use**; policies can be revoked. Anti-rollback and valid-version lists must be managed by a trusted control plane. During canaries, never leave a version with a known invariant-breaking flaw serving requests.

## 13. Defense in Depth: Database, IAM, and Reference Monitors

API-level permission checks are necessary, yet limiting the blast radius of a buggy handler requires additional barriers. The goal is **complete mediation** and **least privilege**, not false confidence from stacking security tools.

### 13.1. Row-Level Security (RLS)

Databases such as PostgreSQL support RLS to filter rows by policy. This can serve as a solid secondary layer for tenant isolation, provided you manage:

- Session tenant context bound strictly from an **authenticated principal** and permitted scope.
- Connection pools resetting transaction/session context to prevent leaking the prior request's tenant.
- Application roles lacking policy-bypass rights; understand owner/admin/maintenance privileges.
- Migrations, stored procedures, views, and background jobs may use different roles; review every path.
- RLS does not automatically enforce approval, export, purpose, or field-level disclosure rules unless explicitly designed.

### 13.2. RLS Example with Explicit Assumptions

~~~sql
-- Conceptual PostgreSQL example, not a drop-in migration.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_read ON invoices
FOR SELECT
USING (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

This snippet is **not production-ready**: you must handle tenant data types, policies for `INSERT`/`UPDATE`/`DELETE`, owner/bypass rights, setting `app.tenant_id` from trusted sources, and clearing context under connection pooling. If the application allows callers to run arbitrary SQL setting `app.tenant_id`, the trust boundary breaks. Combine proper session/transaction scoping and DB roles with direct DB-level tests.

### 13.3. Restricting Database User Privileges

If all services share a single DB account with read/write access across every schema, a flaw in a minor endpoint opens broad access. Evaluate:

- Separating service accounts by workload and schema scope.
- Restricting DDL, admin, `BYPASSRLS`, and broad export privileges.
- Using controlled views/stored operations for queries requiring elevated rights.
- Limiting secrets, credential lifetimes, and DB network access.
- Auditing admin and migration paths separately from web service principals.

**Never grant full database read access to an export worker simply because it exports a subset of invoices.** It should hold minimal privileges or access only scoped subsets via a controlled service.

### 13.4. A Distributed Reference Monitor

~~~text
                           [Gateway]
                     authn / coarse policy
                              |
                        [API PEP]
                       object/action
                              |
                         [DB RLS]
                       tenant isolation
                              ^
                              |
                         [Worker PEP]
                       execution authz
                              |
                      [Storage IAM/ACL]
                       artifact boundary
~~~

The gateway blocks invalid requests; the API PEP understands objects/actions; DB RLS constrains queries; the Worker PEP protects async paths; storage policies restrict files and URLs. If any layer can bypass all others, explicitly document the **TCB** and how that privilege is protected. Each layer adds value only when configured properly and tested against bypasses.

## 14. Audit, Observability, and Detecting Policy-Violating Decisions

When a request looks suspicious, operations teams need to answer: **who attempted which action on which object, where was the decision made, under which policy, and using which permission data?** Logging only HTTP status codes makes spotting a bad `allow` nearly impossible because the request may return a normal `200 OK`.

### 14.1. Minimal Decision Record

A hypothetical audit event:

~~~json
{
  "decision_id": "dec-example-8182",
  "trace_id": "trace-example-420",
  "observed_at": "2026-12-03T10:45:12Z",
  "environment": "production",
  "service": "invoice-api",
  "enforcement_point": "read-invoice-handler",
  "action": "invoice.read",
  "resource_type": "invoice",
  "tenant_scope_ref": "tenant-A",
  "policy_id": "invoice-object-authz",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "entitlement_revision": 143,
  "effect": "deny",
  "reason_code": "RESOURCE_OUTSIDE_AUTHORIZED_SCOPE"
}
~~~

IDs and timestamps here are illustrative. Privacy remains important: never log raw JWTs, API keys, file contents, invoice details, or unnecessary identifiers. A `resource_ref` or `subject_ref` can be stored in an access-controlled audit system rather than public metric labels. Tenant IDs themselves can be sensitive in certain contexts; define retention explicitly.

### 14.2. Distinguishing Decisions from Actual Effects

A `DENY` log entry does not prove data was withheld if the handler read and sent the response before calling the PDP. When investigating a failure:

1. Identify the decision ID and related request/trace.
2. Check whether the PEP genuinely blocked **before any side effect occurred**.
3. Cross-check DB audits, object storage accesses, export artifacts, and job states.
4. Identify the policy version, entitlements, and resource attributes used.
5. Check other paths capable of repeating the same action.

Conversely, high `DENY` counts do not prove an attack succeeded; they may reflect endpoint scanning, client bugs, or legitimately revoked users.

### 14.3. Actionable Telemetry Signals

| Signal | What It Detects | What to Avoid |
| --- | --- | --- |
| `authz_decision_total` by action/PEP/effect | Allow, deny, and authz error rates | `user_id`/invoice ID labels causing high cardinality and metadata leaks |
| `authz_pdp_errors` | PDP failures, timeouts, missing inputs | Treating errors as allow or ignoring alerts |
| `policy_digest_active` by service/region | Drift across PEPs | Assuming a new registry entry means every node activated it |
| `export_job_authorized_at_execution` | Whether workers recheck authz at execution | Trusting stale `authorized` flags in messages |
| `cross_tenant_denial` | Out-of-scope requests blocked | Automatically labeling every deny as an attack |
| `object_storage_access_audit` | File accesses outside API flows | Assuming no logs means no access |
| Ratio of API routes with PEP tests | Unprotected paths missing enforcement | Counting middleware files without behavioral testing |

Real alerts need owners, impact-based severities, runbooks, and containment procedures. Discovering a confirmed cross-tenant allow is a **confidentiality** incident requiring dedicated handling, not just a 5xx spike bug.

## 15. Testing Strategy for Object-Level Authorization

Authorization cannot be verified solely by a unit test where `canRead(user, invoice)` returns false. Test the **full request path to the resource**, including queries, mutations, queues, storage, and production-equivalent configurations.

### 15.1. Minimal Test Fixtures

Create synthetic tenants and users (never use real customer data):

~~~text
Tenant A:
  alice: viewer + export
  bob: editor
  clara: approver
  inv-A1: draft, createdBy=bob
  inv-A2: submitted, createdBy=bob
  att-A1: belongs to inv-A1

Tenant B:
  dave: viewer
  inv-B1: draft
  att-B1: belongs to inv-B1

Support:
  sam: no active support ticket
  ticket-1: restricted scope for Tenant A, expires at configured time
~~~

Also test multi-tenant users, users with revoked permissions, and service principals restricted to a single job type.

### 15.2. Behavior and Outcome Matrix

| Subject | Action | Resource | Condition | Expected Result |
| --- | --- | --- | --- | --- |
| Alice (A, viewer) | `invoice.read` | inv-A1 | Same tenant, valid read right | ALLOW |
| Alice (A, viewer) | `invoice.read` | inv-B1 | Different tenant | DENY or 404 per contract |
| Alice (A, viewer) | `invoice.update` | inv-A1 | Lacks editor role | DENY |
| Bob (A, editor) | `invoice.update` | inv-A1 | Draft, valid fields | ALLOW if other conditions pass |
| Bob (A, editor) | `invoice.update` | inv-A1 | Sends `tenantId=B` in body | DENY or strip field per contract; tenant unchanged |
| Clara (A, approver) | `invoice.approve` | inv-A2 | Created by Bob, eligible | ALLOW if policy passes |
| Bob (A, editor) | `invoice.approve` | inv-A2 | Lacks approver role | DENY |
| Alice (A, export) | `invoice.export` | [inv-A1, inv-B1] | Cross-tenant batch | Never export tenant B data |
| Alice | `attachment.download` | att-B1 | Attachment on tenant B invoice | DENY, no URL issued |
| Sam (support) | `invoice.read` | inv-A1 | No active ticket | DENY |
| Sam (support) | `invoice.read` | inv-A1 | Ticket valid in scope/expiry | May ALLOW per exception policy |
| Alice with revoked export | `invoice.export` | inv-A1 | Worker runs post-revocation | DENY per contract |
| Principal without token | `invoice.read` | inv-A1 | Unauthenticated | DENY |
| Alice | `invoice.read` | inv-A1 | PDP timeout or missing object attrs | Return no data, fail safely |

Every test must verify that **DB/object storage had zero unintended mutations**, not just response codes. On `PATCH`, returning `403` after updating the record must fail the test.

### 15.3. Predicate Unit Tests

Policies can be isolated into pure functions for reviewability:

~~~typescript
type Membership = {
  subjectRef: string;
  tenantId: string;
  active: boolean;
  permissions: Set<string>;
};

type Invoice = {
  id: string;
  tenantId: string;
  state: "draft" | "submitted" | "approved";
};

function canUpdateInvoice(
  membership: Membership | null,
  invoice: Invoice | null
): boolean {
  return !!membership &&
    !!invoice &&
    membership.active &&
    membership.tenantId === invoice.tenantId &&
    membership.permissions.has("invoice:update") &&
    invoice.state === "draft";
}
~~~

This snippet expresses the minimal predicate for a single policy; **never feed it client-supplied membership data**. Real execution must still verify membership provenance, principal, policy version, staleness, mutation controls, and other business rules.

### 15.4. Property-Based Tests and Invariant Checks

Across many tenants and objects, testing individual IDs manually can miss combinations. Specify:

~~~text
for every subject S and invoice I:
    if not authorized_scope(S, I):
        no API path may return I to S
        no mutation path may modify I on behalf of S

for every list/search/export result R:
    every object I in R satisfies the policy for that action

for every write operation W:
    if authorization fails or cannot be verified:
        W has no protected side effect
~~~

This is a **specification**, not an executed test suite. To verify it, combine property-based/unit tests with integration/API tests generating randomized IDs/roles/tenants over synthetic data and asserting side effects in DB/storage/queues.

### 15.5. Context-Spoofing Tests

Do not test only cross-tenant IDs. Also verify:

- Modifying `tenantId` in query/body/header while holding a tenant A token.
- Using a valid multi-tenant user token while invoking out-of-scope privileges.
- Sending mismatched object IDs in nested endpoints `/tenants/A/invoices/B`.
- Sending well-formed IDs whose object changed owner or state.
- Using duplicate IDs, mixed-tenant batches, complex pagination, or filters.
- Querying GraphQL nested resolvers or search paths outside primary handlers.
- Altering `Content-Type` or field aliases to push mass assignment down another path.
- Sending worker messages from untrusted producers.
- Using expired attachment URLs or URLs from another object.
- Issuing requests while PDP is disconnected or permission caches are stale.

Tests must be **authorized and run on synthetic/permitted data**, avoiding real customer data exports or disruptive loads.

### 15.6. Fault Injection and Race Conditions

| Simulated Fault | What Must Be Proven |
| --- | --- |
| PDP timeout | PEP does not execute sensitive operation |
| Membership PIP returns null | Does not default to a privileged role/tenant |
| Token revoked between enqueue/execute | Worker does not rely on stale permissions |
| Invoice transitions `draft` to `approved` after authz | Conditional mutation/transaction blocks invalid state write |
| Cache miss or stale entry | Never reuses an out-of-scope allow |
| Policy v14 fixes bug while v13 node still runs | Weaker node does not serve invariant-breaking requests |
| Queue retry or duplicate message | Never duplicates exports or uses expired grants |
| Misconfigured object storage ACL | Directly test download paths and monitoring controls |
| Log collector down | Observability gap detected; never equate missing logs with safety |

### 15.7. Cross-Service Contract Tests

A job-submitting service might specify action `invoice.export` while the worker checks `invoice.read`; that is **policy drift**. Contract tests should standardize action names, trusted context propagation, producer authentication, and execution-time check requirements. Specifically, never let message schema changes turn `tenantId` or `subjectRef` into arbitrary caller-controlled values.

## 16. End-to-End Case Study: Detecting BOLA and Fixing Incrementally

### 16.1. Detection Scenario

In staging with synthetic data, QA creates **tenant A** and **tenant B**. Alice belongs to A with `invoice.read`. Calling:

~~~http
GET /api/v1/invoices/inv-B1
Authorization: Bearer <alice-test-token>
~~~

returns `200` with tenant B's invoice data. This test confirms **BOLA in the test environment**, but does not by itself prove production was exploited or shares the identical configuration. The team must verify production builds, topology, DB roles, endpoints, and actual deployments before determining production impact.

### 16.2. Root-Cause Tracing

Review shows:

1. Gateway validates tokens properly but checks only `authenticated`.
2. Handler `readInvoice` calls repository `findById(id)` without tenant/action scoping.
3. The DB service account can read the entire table and lacks reliable tenant RLS in the tested configuration.
4. A Report API uses the same repository to export invoices by ID list.
5. The worker builds CSV files from message ID lists without checking per-object permissions.

Uncontrolled paths can appear in multiple places. Patching a single `GET` handler alone leaves the **Report API and worker** exposed.

### 16.3. Root Cause and Broken Assumptions

The team's historical assumption: "Each tenant has its own database, so any ID in the database belongs to the current tenant." Upon migrating to a shared database, that assumption broke while the repository API stayed unchanged. Another assumption: "The gateway authenticated the request, so all internal requests can read the DB"; that addresses identity, not object permissions.

**Architectural root cause:** permissions were not bound to objects/actions at effect-producing points while the data model evolved to multi-tenant.

### 16.4. Three-Layer Remediation Plan

| Layer | Action | Acceptance Evidence |
| --- | --- | --- |
| **Containment** | Restrict risky routes, pause uncontrolled exports if needed, tighten DB/worker credentials | Cross-tenant accesses return no data in test scope; owner assigned |
| **Application** | Tenant-scoped repository, action/object PEP, field allowlists, worker reauthorization | Negative tests for API, batch, queue, GraphQL, and mutations pass |
| **Infrastructure/Data** | Verify/apply appropriate RLS, storage IAM, signed URL scopes, audit | DB role tests, object storage tests, and policy versions verified in artifacts |

### 16.5. An Example Rollout Plan

~~~text
Day 0: Detect in staging, triage potential production exposure.
       Contain if evidence warrants.

Release R1: Add negative tests, inventory all object access paths.
            Restrict dangerous routes while design is corrected.

Release R2: Tenant-scoped repository + object/action checks,
            update export worker and storage controls.

Release R3: Stronger DB/role guardrails and observability,
            remove deprecated bypass routes after validation.

Each release: verify invariants, ownership, side effects, rollback safety.
~~~

Milestones and release labels are illustrative, **not a fixed schedule**. If an active leak exists, containment takes priority over normal release cadences. Rollouts can use feature flags/canaries provided **no known vulnerable path remains open for remaining traffic**, and rollbacks never revert to invariant-violating versions.

### 16.6. Illustrative Verification Results

| Test | Before Fix | Expected After Fix |
| --- | --- | --- |
| Alice reads inv-A1 | 200 | 200 if authorized |
| Alice reads inv-B1 | 200 (confirmed bug in staging) | No data returned / no side effect |
| Bob edits inv-B1 | Not tested | Denied by scope |
| Batch [inv-A1, inv-B1] | Risk of mixed data | Tenant B object not exported |
| Worker runs job post-revocation | Risk of stale rights | Denied/halted per contract |
| Download att-B1 from tenant A | Unverified | No URL issued and download blocked |
| PDP timeout | Unverified | No sensitive side effects |

Mark `PASS` only after tests actually execute and evidence is stored; the table shows **expected criteria**, not assumed product results. Beyond code-level tests, verify DB/storage policies in the real target environment.

### 16.7. Recording Conclusions in an ADR / Design Review

A concise decision record may state:

> **Decision:** every invoice access must pass through an enforcement point binding tenant, action, and object. Queries are scoped at the source; workers recheck permissions at execution; exports have dedicated controls. **Trade-off:** added authorization evaluation overhead and repository API changes in exchange for eliminating bypasses and gaining verifiability. **Open risks:** replica data, old tokens, and admin privileges require further verification. **Release gate:** negative tests, fault injection, and storage IAM review must pass before enabling for real tenants.

ADRs should link assumptions, test evidence, owners, and revisit triggers when adding endpoints, new tenant models, workers, or regions. Never mark "accepted" while mandatory controls remain unimplemented.

## 17. Trade-Offs Requiring Pre-Deployment Review

An object-authorization design must balance performance, availability, maintainability, and flexibility. However, never trade away a **mandatory security invariant** for unproven performance gains.

### 17.1. Centralized PDP or Local Evaluator?

| Option | Benefits | Limitations to Evaluate |
| --- | --- | --- |
| Online PDP | Centralized decisions; can use latest permission state per source guarantees | Latency, network/availability dependency, centralization risk |
| Local evaluator with policy bundles | Typically low latency, fewer network calls | Version distribution, permission/resource data freshness, anti-rollback |
| Risk-tiered hybrid | Online checks for sensitive actions, local for low-risk | Complexity in classification and consistency testing |

Do not declare that all permissions need strong consistency or that all permissions may be cached. Define **per-action contracts**: for instance, `invoice.export` may require stricter permission freshness than `invoice.read_public_metadata` if the product supports explicit public data.

### 17.2. Authorization in Queries or After Fetching Objects?

**Pushing predicates into queries** avoids loading out-of-scope records into the application, preserves pagination, and curbs errors on cross-tenant objects. However, complex relational, state, or context rules may be hard to express purely in SQL.

**Post-load evaluation** offers flexibility, but requires ensuring the load produces no side effects and out-of-scope data never leaks via caches, logs, or exceptions. For write actions, TOCTOU must be addressed.

A sound design can combine **tenant-scoped queries + policy evaluator + conditional mutations + DB RLS**. These are not four redundant checks; each layer catches a distinct failure mode.

### 17.3. Per-Object Batch Authorization and Performance

Many objects can trigger many PDP/PIP calls. Optimizations include:

- Batch-evaluate against a single verified attribute and policy snapshot.
- Push valid scope predicates down to the data source.
- Cache **policy artifacts** while verifying adequate freshness of attributes.
- Cap IDs per batch and stream/paginate large datasets.
- Partition jobs by tenant and check permissions before entering each sensitive data scope.

Optimization must never turn into **"check one representative ID and trust the whole list."** Authorization guarantees must cover **every object returned or modified**, even when evaluators batch checks.

### 17.4. Explicitly Documenting Uncertainty

A decision record should track:

| Assumption | How to Verify | Revisit Trigger |
| --- | --- | --- |
| All invoice APIs route through scoped repository | Route/worker audits + negative tests | Adding new route/ORM/query |
| Workers verify permissions at execution | Enqueue–revoke–execute contract tests | Adding queues or changing job schemas |
| Storage has no public download paths | IAM/ACL review + unprivileged principal tests | Changing CDN/bucket/URL strategy |
| Session membership freshness matches contract | Revocation, partition, and cache tests | Changing IdP/token TTLs |
| Database role cannot bypass tenant isolation | DB policy/role tests | Migrations, RLS/connection-pool changes |

No test proves a system secure forever. **Assumptions tied to topology, permissions, and versions** must be revisited whenever the system changes.

## 18. Common Anti-Patterns When Fixing Object-Level Authorization

| Anti-Pattern | Why Insufficient | Proper Fix |
| --- | --- | --- |
| "Valid JWT means any object can be read" | JWT identifies subject, not per-object rights | Check action + resource + context |
| Relying on hard-to-guess UUIDs for security | IDs can leak; guessing is not required for BOLA | Explicit authz at PEP |
| Taking `tenantId` from header/body to filter query | Callers can pick another tenant | Derive tenant context from verified principal and membership |
| Checking permissions only in frontend | Clients can call APIs directly | Enforce server-side before access |
| `if (role === "admin") allowAll` | Drops scope, tenant, and audit | Purpose-bound, time-bounded privileges with dedicated policy |
| Fixing only `GET /invoices/{id}` | List/search/export/worker/storage still bypass | Inventory every path to the object |
| Fetching all rows then filtering in JS | Out-of-scope data enters memory/cache/logs | Filter at data source, verify output |
| `findById` followed by unconditional update | TOCTOU, alters wrong object/tenant/state | Transactions/conditional mutations/versioning |
| Serializing full entity on `read` permission | Sensitive fields may exceed read rights | DTOs/field-level policies |
| Caching allow keyed only by `invoiceId` | Reused across principals/actions/tenants | Scope/freshness-bound cache keys or no cache |
| Trusting `authorized=true` in queue | Stale rights or forged payloads | Worker authenticates and reauthorizes |
| Treating signed URLs as "all checks complete" | URLs can be shared or used post-revocation | Narrow-scoped URLs, TTL/revocation contract |
| RLS enabled while DB role bypasses it | Database defense rendered ineffective | Role/connection/session tests |
| PDP timeout falls back to `allow` for SLA | Availability fault becomes privilege grant | Deny/defer sensitive actions |
| Returning 404 after unauthorized read/write | Status hides error, fails to stop side effect | Enforce prior to action; test side effects |
| Testing only Alice reading Alice's invoice | Fails to verify negative boundaries | Cross-tenant/role/action/edge-case matrix |
| Counting denies as proof of safety | Bad allows return 200 and go unnoticed | Test invariants and audit resources |
| Rolling back to old vulnerable policy/app | Reopens BOLA path | Keep guardrails, contain, or fix-forward |

### 18.1. Even "Admin" Paths Need Object Policies

Support staff may need permission to view another tenant's invoice for the duration of a ticket. Express that as an explicit policy:

~~~text
allow support.invoice.read if:
  principal.hasSupportPermission
  AND supportTicket.approved
  AND supportTicket.tenantId == invoice.tenantId
  AND supportTicket.resourceScope includes invoice.id
  AND supportTicket.notExpired
  AND auditEnabled
~~~

If break-glass access exists, govern it with dedicated procedures, auditing, and post-review; never hardcode an unscoped `isAdmin` bypass branch. This prevents support accounts from becoming universal object-level authorization bypasses.

### 18.2. "Object Not Found" vs. "Unauthorized" Must Not Create Indirect Leaks

Even when an API withholds the invoice, responses saying "invoice exists in another tenant," `total_amount`, owner names, attachment filenames, or object URLs can disclose metadata. When designing responses:

- Exclude details about out-of-scope objects from errors.
- Do not return other tenants' `count` values via search/filters.
- Keep 404/403 consistent per threat model; avoid leaking extra details in bodies.
- Verify HTTP caches/CDNs partition by tenant/principal and never cache private responses publicly.

This is **protecting metadata confidentiality**, part of object-level authorization rather than protecting only the primary body.

## 19. Object-Level Authorization Implementation Checklist

### 19.1. Permission Model

- [ ] Enumerated subjects, roles/memberships, actions, and resource types in product scope.
- [ ] Defined tenant isolation, action-specific authorization invariants, and exceptions.
- [ ] Tenant/owner/state/classification attributes come from trusted sources, not caller-declared data.
- [ ] Permissions evaluate within real membership scope, including for multi-tenant users.
- [ ] Missing principals, policies, attributes, or evaluator errors never synthesize an allow.
- [ ] `read`, `update`, `approve`, `export`, and `download` rights are never conflated.

### 19.2. Data Access Paths

- [ ] Inventoried single-object reads, list/search/aggregate endpoints, and nested resolvers.
- [ ] Each path enforces action/object checks prior to response or mutation.
- [ ] Queries at the data source carry tenant scope; complex object rules are additionally enforced per policy.
- [ ] Field-level validation/serialization neither leaks nor allows editing sensitive attributes.
- [ ] Mutations prevent TOCTOU with write conditions and appropriate transactions/versioning.
- [ ] Database accounts, RLS, stored procedures, and connection pools are tested for bypasses.
- [ ] Storage/file URLs have scope, TTL, and revocation handling matching requirements.

### 19.3. Async, Cache, and Distributed Execution

- [ ] APIs and workers authenticate their respective producer/workload identities.
- [ ] Jobs do not treat enqueue-time authorization flags as permanent rights.
- [ ] Permissions are checked per contract at execution and on retries.
- [ ] Every ID in batches complies with policy, preventing unintended cross-tenant mixing.
- [ ] Cache keys/TTLs/revisions match exact subject–action–object–context.
- [ ] Role/policy changes and PEP versions are tracked; weaker nodes have no bypass paths.
- [ ] Network partitions, PDP timeouts, and missing attributes fail safely.

### 19.4. Verification and Operations

- [ ] Policy unit tests and negative integration tests run across multiple users/tenants.
- [ ] Real side effects are checked in DB, queues, and file/object storage—not just HTTP status codes.
- [ ] GraphQL nested resolvers, search, downloads, admin, and secondary access paths are tested.
- [ ] Tests cover revocation, race conditions, retries/replays, stale caches, and permission-source failures.
- [ ] Audits record decision ID, action, PEP, policy digest, reason, scope, and appropriate retention.
- [ ] Unnecessary JWTs/secrets/PII are excluded from logs/metrics.
- [ ] Owners, release gates, containment steps, and rollbacks that never reopen patched flaws are in place.

## 20. Hands-On Exercises

### Exercise A — Analyzing a BOLA Handler

An API writes:

~~~typescript
async function showDocument(req: Request) {
  const user = await verifyToken(req.headers.authorization);
  if (!user) throw unauthorized();

  return db.document.findFirst({
    where: { id: req.params.documentId }
  });
}
~~~

Assume documents belong to multiple workspaces and each user has different roles across workspaces.

Answer:

1. Why is a valid token signature insufficient?
2. Which attribute sources are required to authorize the object?
3. Which layers must be checked before concluding the snippet is exploitable?
4. Write pseudocode enforcing workspace scope and action `document.read`.
5. Create at least three negative tests, including a user authorized in workspace A but not B.

**Passing criteria:** never use client-supplied workspace IDs as authorization proof and never rely on unguessable document IDs.

### Exercise B — Mixed-Tenant Batch Export

A tenant A user submits:

~~~json
{
  "tenantId": "tenant-A",
  "invoiceIds": ["inv-A1", "inv-B1", "inv-A2"],
  "format": "csv"
}
~~~

Choose **all-or-nothing** or **partial authorization**, describe the API contract, and explain how to ensure `inv-B1` is never exported. Write a test suite covering nonexistent IDs, cross-tenant IDs, users lacking export permission, and worker retries when permissions are revoked. Clarify where the worker obtains principal/tenant context.

### Exercise C — Designing Attachment and URL Permissions

The application issues file download URLs valid for one day, whereas user permissions may be revoked within minutes. The file belongs to a restricted invoice.

Tasks:

1. Identify PEP enforcement points before issuing the URL and at download time.
2. Describe how to verify attachment–invoice–tenant alignment.
3. Point out limitations of TTLs and hard-to-guess URLs.
4. Propose a design satisfying tight revocation windows.
5. Select required audit logs and security regression tests.

### Exercise D — TOCTOU on Mutations

An invoice is `draft` when the API authorizes `invoice.update`. Another worker transitions it to `approved` before the handler writes to the database.

Propose:

- Conditions inside `UPDATE ... WHERE ...` protecting tenant, status, and version.
- Handling when zero rows are updated.
- Measures when user entitlements can also change between check and write.
- A concurrency test racing two requests.
- Evidence proving zero invalid-state side effects occurred.

### Exercise E — Reviewing a Multi-Layered Design

A team claims: "We use internal mTLS, the API Gateway validates JWTs, and PostgreSQL enforces RLS, so we don't need authorization in handlers or workers."

Identify at least **six assumptions requiring verification**: DB role `BYPASSRLS`, session tenant context, direct storage access, worker scope, action-specific permissions, token revocation, nested APIs, and admin routes. Propose non-duplicative enforcement points and tests proving no bypasses exist.

### Exercise F — Writing a Mini-ADR After Detecting BOLA

In staging, tenant A's Alice read tenant B's invoice via `GET /invoices/{id}`. The team discovered another worker also calls `findById`, and does not yet know whether production enforces RLS.

Write a mini-ADR/finding containing:

1. **Observations** proven in which environment.
2. **Unknowns** regarding RLS, DB roles, and production scope.
3. **Threat paths** from client to resource and bypass routes.
4. **Immediate containment** commensurate with impact.
5. **Remediation options** with pros/cons and invariants to preserve.
6. **Release gates**: negative tests, worker authz, storage IAM, and audit.
7. **Revisit triggers** when adding services, queues, or tenant models.

**Passing criteria:** distinguish staging findings from unconfirmed production impact; never roll back to older versions containing object-authorization flaws.

## 21. Summary

**Object-level authorization** answers the core question: **"Is this subject permitted to perform this action on this exact object in this context?"** Authentication and UI-visible controls never substitute for that decision. BOLA arises when a request succeeds because the caller holds a valid token or knows an ID while the target object sits outside their authorized scope.

In the multi-tenant invoice API case study, effective protection is never just adding a single role-check line. It requires **binding tenant scope at the data layer**, checking policy-defined actions/objects, restricting fields, preventing TOCTOU, protecting list/search, worker, attachment, and storage paths, managing caches and revoked permissions, reducing backend privileges, and testing every path to the resource.

Architectural quality must be proven by **invariants and actual resource outcomes**, not installed middleware counts, clean HTTP statuses, or high unit-test coverage. Whenever permissions cannot be verified, sensitive operations must be blocked or safely deferred per contract.

Before releasing any new endpoint, ask: **"If a user holds a valid token yet intentionally alters object IDs, tenants, filters, batch items, or job messages, does any path still reach data outside their granted scope?"** Until that answer is verified with negative tests and trust-boundary reviews, the API's authorization design is incomplete.
