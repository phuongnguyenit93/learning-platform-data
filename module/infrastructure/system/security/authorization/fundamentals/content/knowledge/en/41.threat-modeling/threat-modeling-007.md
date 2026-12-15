# IDOR Threat: Modeling Unauthorized Object Access Threats

**IDOR (Insecure Direct Object Reference)** occurs when an application uses a user-modifiable object identifier to retrieve or manipulate a resource without adequately verifying the subject's permissions on **that exact object**. The user may already be signed in and hold a valid role, yet still lack permission to read an invoice, edit a document, or download a file belonging to another user or tenant.

In modern security literature, IDOR is widely treated as a common manifestation of **BOLA (Broken Object Level Authorization)**: an object-level authorization flaw. This lesson belongs to the **Threat modeling** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, focusing on IDOR threat modeling using the **subject – action – resource – context** model, distinguishing authentication from authorization, RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and unauthorized-access testing.

Running example: a multi-company invoicing application. An employee of tenant A can view their company's invoices. The API takes `/api/invoices/:invoiceId`. If the server checks only for a valid token and loads the invoice by ID, employee A can try an invoice ID belonging to tenant B. Threat modeling uncovers this flawed assumption before it turns into a data incident.

## 1. IDOR is an object-level threat

A system typically layers distinct controls:

- **Authentication** verifies who is sending the request.
- **Role/permission** determines which categories of actions the subject may perform.
- **Object-level authorization** decides whether the subject has rights on a specific resource.
- **Tenant isolation** restricts data and actions within a verified organization boundary.
- **Contextual policy (ABAC)** evaluates owner, status, classification, sharing relationships, timestamp, or assurance level.

IDOR arises when one of these boundaries is skipped. For example, an API checks `role=employee` yet fails to check whether the invoice belongs to an accessible tenant or user.

| Scenario | Possible IDOR/BOLA? | Reason |
| --- | --- | --- |
| User A swaps `invoiceId` to read user B's invoice | Yes | Server does not verify read rights on target object |
| Editor swaps document ID to edit an unowned document | Yes | Role does not grant permission to edit every document |
| User alters `tenantId` in body and server writes to another tenant | Yes | Server trusts client-supplied tenant scope |
| API returns permission-filtered invoices; IDs are unguessable | Insufficient evidence of a flaw | Must inspect decision logic and all other access paths |
| API uses random UUIDs without object permission checks | Still possible | Unpredictable IDs do not replace authorization |
| User accesses an intentionally public resource | Not necessarily | Must verify against classification and public policy |

IDOR is not limited to sequential integer IDs. Identifiers can be UUIDs, slugs, order numbers, filenames, storage keys, nested IDs, reference codes, or download URLs. What matters is whether the server verifies permissions on the real object.

## 2. Defining modeling scope

Before drawing diagrams or listing attacks, specify exactly which systems and data fall in scope:

| Component | Example in invoicing app | Question to answer |
| --- | --- | --- |
| Asset | Invoice contents, customer info, PDFs, payment status | What data needs protection? |
| Subject | Employee, accountant, tenant admin, service account | Who can send requests? |
| Action | Read, update, delete, download file, refund, export report | Which operations need separate rights? |
| Resource | Invoice, customer, attachment, line item | How are objects identified and owned? |
| Context | Active tenant, owner, membership, invoice status | What conditions alter decisions? |
| Entry point | REST, GraphQL, search, bulk, worker, download link | How many paths touch the same asset? |
| Trust boundary | Browser/API, gateway/service, service/DB, queue/worker | Which data crosses boundaries and where is it verified? |

Scope must cover both direct and indirect access paths. For example, invoices may be loaded via detail APIs, listings, search results, export files, email notifications, report-generation workers, or object storage. Modeling only the detail-read endpoint misses alternative leak channels.

## 3. Identifying assets and impact of unauthorized access

Not all IDOR flaws carry equal severity. Describe specific assets and consequences:

| Asset | Impact of unauthorized access | Properties to protect |
| --- | --- | --- |
| Invoices | Exposure of transactions, customer info, totals | Confidentiality, tenant, owner |
| PDF/scanned attachments | Downloading another org's supporting documents | Download permission, link expiry, storage scope |
| Customer records | PII disclosure, altering contact info | Field-level permission, tenant |
| Payment status | Modifying amounts or reconciliation state | Integrity, action-specific permission |
| Aggregate reports | Mass exposure across multiple objects | Query scope, filter before aggregation |
| Audit records | Exposing admin activity or forensic trails | Audit read rights, integrity |
| Membership/role assignments | Account takeover or granting privileges to others | Privilege governance, tenant boundary |

Assess all three security properties:

- **Confidentiality:** unauthorized reading or downloading of data.
- **Integrity:** modifying, deleting, reassigning owner/tenant, altering states, or triggering side effects.
- **Availability:** deleting or locking resources, triggering heavy tasks, or causing disruption via bulk access.

An IDOR reading invoices exposes data; an IDOR allowing changes to `tenantId` or payment status directly compromises financial integrity and business operations.

## 4. Actors, motivations, and adversary capabilities

A threat model should characterize actors by capabilities without assuming every attack begins with an admin compromise.

| Actor | Assumed capability | Potential goal |
| --- | --- | --- |
| Regular user with an account | Signed in, calls valid APIs, observes IDs of authorized resources | Access another user's resources |
| Employee within same tenant | Holds basic role, understands app structure | Escalate across objects or functions |
| User from another tenant | Holds separate account in tenant B | Cross-tenant access between A and B |
| Multi-tenant user | Holds different roles across tenants | Exploit role merging or wrong tenant context |
| User with revoked permissions | May still hold old sessions/tokens | Retain access to resources |
| Unauthenticated external actor | May encounter public links or reference codes | Exploit file downloads or misconfigured public assets |
| Misconfigured service/worker | Processes IDs from queues or internal APIs | Access resources outside delegated scope |

Attacker capabilities may include observing IDs in valid responses, altering path/query/body/headers, sending direct requests bypassing the UI, replaying requests with another test account, invoking bulk endpoints, or trying generated download links. In threat modeling, these are testing assumptions; any practical validation must remain within authorized scope using test data.

You do not need to assume an attacker can guess every UUID. Simply noting that IDs appear in URLs, client logs, emails, shared docs, or valid responses is enough to require object-level permission checks.

## 5. Drawing data flows and trust boundaries

A Data Flow Diagram (DFD) reveals where IDs and permission attributes traverse the system:

```mermaid
flowchart TD
    U[Browser / Mobile User] -->|Cookie or Access Token + invoiceId| G[API Gateway]
    G -->|Authenticated identity| S[Invoice Service / PEP]
    S -->|Resolve subject and tenant| M[Identity / Membership Service]
    S -->|Query invoice by ID and tenant| DB[(Invoice Database)]
    S -->|Subject + Action + Resource + Context| P[PDP / Policy Engine]
    P -->|Permit / Deny / Error| S
    S -->|Read / Update authorized invoice| DB
    S -->|Download reference| F[File Service / Object Storage]
    S -->|Audit decision and action| A[Audit Store]
    S -->|Job request with trusted context| Q[Queue]
    Q --> W[Worker / Service]
    W -->|Revalidate scope and permission| P
    W -->|Read authorized resource| DB
    W -->|Create export artifact| F
```

Boundaries to mark:

1. **Client → gateway:** tokens, IDs, tenant hints, and filters can all be modified; only verified tokens prove identity.
2. **Gateway → service:** identity headers are trustworthy only when gateway and service communicate over an authenticated channel and strip client-sent spoofed headers.
3. **Service → membership/PDP:** timeouts, stale caches, or wrong-tenant lookups can yield wrong decisions.
4. **Service → database:** querying by ID alone can return out-of-tenant resources before policy runs.
5. **Service → storage:** API checks do not protect files if object storage exposes public URLs or overly long-lived pre-signed URLs.
6. **Queue → worker:** messages may be stale, replayed, or lack trusted actor/tenant/action context; workers must uphold the defined delegation model.
7. **Service → audit:** logging inaccurate actors/resources or failing to record decisions impairs detection and forensics.

Diagrams must mirror real architecture. If the app uses GraphQL, CDNs, search engines, caches, or dedicated export services, add them to the DFD and mark their boundaries.

## 6. Building an attack tree for IDOR

An attack tree captures the attacker's goal and the condition branches needed to achieve it. Example goal: **read an invoice belonging to another tenant**.

```mermaid
flowchart TD
    A[Goal: Read invoice outside authorized scope]
    A --> B[Obtain target identifier]
    A --> C[Reach an endpoint that returns invoice]
    A --> D[Bypass or exploit missing object authorization]
    B --> B1[ID visible in shared link or response]
    B --> B2[Reference exposed by list/search/export]
    C --> C1[Detail API]
    C --> C2[GraphQL or bulk endpoint]
    C --> C3[File download or worker artifact]
    D --> D1[Only authentication is checked]
    D --> D2[Tenant filter is missing]
    D --> D3[Role checked but object ownership ignored]
    D --> D4[Cache or signed URL outlives authorization]
    D --> D5[Worker trusts stale or client-controlled context]
```

An attack tree is not an exploitation manual against a live system; it is a map of hypotheses enabling engineers and testers to identify which controls must be proven. Convert each branch into a security test question, such as:

- Can IDs appear in responses the subject is already allowed to read?
- Does every endpoint accepting that ID verify tenant and object grants?
- Are permissions checked before data is returned, cached, or passed to a worker?
- Does a file URL stop working once a user loses permission?
- Does any service trust a caller-supplied tenant/owner?

## 7. Modeling with STRIDE and abuse cases

STRIDE helps classify threats surrounding IDOR. Not every IDOR sits in a single category; one finding can impact multiple security properties.

| STRIDE | IDOR example | Control question |
| --- | --- | --- |
| Spoofing | Spoofing `X-User-Id` header or actor in a message | Which evidence establishes identity? |
| Tampering | Altering `invoiceId`, `tenantId`, `ownerId`, or nested fields | Does the server re-verify every sensitive attribute? |
| Repudiation | Failing to log who accessed/modified which resource | Do audits include request ID, actor, action, resource, and outcome? |
| Information Disclosure | Reading another user's invoice or file | Do responses, search, counts, and storage leak data? |
| Denial of Service | Using IDOR to delete/lock resources or trigger heavy exports | Are permissions and quotas checked before side effects? |
| Elevation of Privilege | Low role accesses admin functions via ID or another endpoint | Does the server-side PEP check both action and resource? |

An abuse case can follow this pattern:

```text
As a signed-in employee of tenant A,
I want to change invoiceId in the request,
to read an invoice belonging to tenant B that I am not granted access to.

Asset: invoice content and customer data.
Precondition: knows ID or has a path to the test resource.
Threatened boundary: tenant A -> tenant B.
Required controls: tenant-scoped lookup + object authorization.
Safety evidence: response holds no B data, DB/files untouched.
```

Write abuse cases from the standpoint of assets and trust boundaries. Avoid vague statements like "attacker can hack the API"; specify **actor, action, object, preconditions, and impact**.

## 8. Root cause analysis

IDOR rarely comes from an "insecure ID" itself; it stems from flawed assumptions or missing controls along the data path:

| Root cause | Description | Design smell |
| --- | --- | --- |
| Authenticate only, no authorize | Middleware verifies token then route returns resource | Missing resource-level policy check |
| Query solely by primary key | `findById(id)` loads from any tenant | Missing `tenant_id` or visibility scope in query |
| Route-level role checks | Editor can call route without owner check | Missing object-level policy |
| Trusting client-sent tenant | Body/header dictates queried tenant | No server-side membership check |
| Mass assignment | Client updates `ownerId` or `tenantId` | DTO lacks field allowlist |
| Secondary endpoints lack PEP | Bulk/export/search/GraphQL query repository directly | Checks exist only on detail endpoint |
| Unscoped cache keys | Tenant A response served to user B | Cache omits subject/tenant/permission scope |
| Overly broad or long-lived file URLs | Download link still works after revocation | Bearer URL lacks tight expiry/scope |
| Worker trusts stale messages | Message keeps invalid actor/tenant | No revalidation or authorization contract |
| TOCTOU | Permission/resource changes between check and commit | Missing transactions/versions/conditional updates |

One way to locate root causes is tracing the ID lifecycle: **where the ID is received → how it is validated → which query loads the object → where tenant/owner comes from → what the PDP receives → where the PEP blocks → when data/files/events are returned or mutated**.

## 9. Layered defensive controls

No single control eliminates all IDOR. Combine multiple layers:

### 9.1. Verify identity, but do not stop there

Authenticate tokens/sessions, checking issuer, audience, expiry, and revocation per architecture. Construct the subject from trusted sources. A valid token never proves rights on a specific invoice.

### 9.2. Load resources within tenant scope

Prefer queries bound to the tenant or visibility scope:

```sql
SELECT id, tenant_id, owner_id, status, total
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
```

`:authorized_tenant_id` must come from server-verified membership/context. If not found in scope, return `404` per resource-hiding policy. Tenant-filtered queries prevent out-of-tenant data from even entering upper layers.

### 9.3. Enforce object-level authorization

After loading the resource in scope, evaluate permissions by:

```text
subject  = authenticated principal + current membership
action   = invoice:read | invoice:update | invoice:delete
resource = authoritative invoice from data store
context  = tenant + owner + status + classification + session
decision = Permit | Deny | Indeterminate
```

If policy relies on owner or invoice status, those attributes must come from the trusted database/service, never from client-supplied request bodies. `Indeterminate` or policy-loading errors must never convert into `Permit`.

### 9.4. PEP on every execution path

Place enforcement in the resource-owning service or shared business layer. Cover every route, bulk item, GraphQL resolver, worker, and internal API. Gateways can authenticate or pre-filter, yet cannot replace object authorization where data is accessed.

### 9.5. Field allowlists and distinct actions

Never bind request bodies directly to entities. Explicitly define editable fields per action. For example, `invoice:update` does not equal `invoice:change-tenant`, `invoice:change-owner`, or `invoice:approve-payment`.

### 9.6. Protect files and caches

Downloads must enforce permission checks when issuing links or via a download service. Pre-signed URLs need narrow scope, short lifetimes, and least privilege; recognize that bearer links remain usable until expiry unless a revocation layer exists. Caches must key on tenant/subject/permission scope and invalidate upon permission changes.

## 10. TypeScript example: tenant-scoped query and object authorization

The example below illustrates an invoice-read API. Ports are supplied by real authentication, repository, and PDP components; the snippet does not implement JWT verification itself. `authorizedTenantId` must derive from server-verified context, never from the request body.

```ts
type Subject = Readonly<{
  id: string;
  activeTenantId: string;
  rolesInTenant: readonly string[];
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "issued" | "paid" | "void";
  classification: "internal" | "confidential";
  total: number;
}>;

type Decision = "Permit" | "Deny" | "Indeterminate";

type Ports = {
  // Query strictly requires both invoice ID and tenant ID.
  findInvoiceInTenant(
    invoiceId: string,
    tenantId: string
  ): Promise<Invoice | null>;

  // PDP evaluates subject + action + resource + context.
  authorize(input: {
    subject: Subject;
    action: "invoice:read";
    resource: Invoice;
    context: { requestId: string };
  }): Promise<Decision>;
};

class NotFound extends Error {}
class Forbidden extends Error {}
class AuthorizationUnavailable extends Error {}

export async function getInvoice(
  subject: Subject,
  invoiceId: string,
  requestId: string,
  ports: Ports
): Promise<{ id: string; status: Invoice["status"]; total: number }> {
  // Tenant comes from server-verified context.
  const invoice = await ports.findInvoiceInTenant(
    invoiceId,
    subject.activeTenantId
  );

  // ID does not exist within visible tenant scope.
  if (!invoice) throw new NotFound();

  const decision = await ports.authorize({
    subject,
    action: "invoice:read",
    resource: invoice,
    context: { requestId }
  });

  if (decision === "Indeterminate") {
    // Unable to evaluate policy: do not return data.
    throw new AuthorizationUnavailable();
  }

  if (decision !== "Permit") {
    throw new Forbidden();
  }

  // Return allowlisted fields only; never return raw DB objects.
  return {
    id: invoice.id,
    status: invoice.status,
    total: invoice.total
  };
}
```

Key takeaways from the example:

1. Queries constrain tenant before objects enter business logic.
2. The PDP evaluates the authoritative object, never a client-supplied `ownerId`.
3. Both `Deny` and `Indeterminate` block data return; infrastructure errors are categorized separately.
4. Responses use an allowlisted DTO, avoiding unintended sensitive fields.
5. Other actions such as update/delete/export require dedicated policies; never reuse an `invoice:read` decision for another action.

For updates, pair permission checks with write-time version/status checks. If the invoice moves tenants or changes status between check and commit, the service must honor its consistency policy rather than proceeding on stale state.

## 11. Creating test cases from the threat model

Each threat should become a test case with an expected decision and postconditions:

| ID | Subject | Action | Resource | IDOR hypothesis | Expectation |
| --- | --- | --- | --- | --- | --- |
| `IDOR-01` | User A | Read | User A's own invoice | Positive control | Permit |
| `IDOR-02` | User A | Read | Another user's invoice in A | Missing object authorization | Deny/404 per policy |
| `IDOR-03` | User A | Read | Invoice in B | Missing tenant filter | No B data leaked |
| `IDOR-04` | Editor A | Update | Another user's invoice in A | Role-only check | Deny; DB unchanged |
| `IDOR-05` | Admin A | Update | Invoice in B | Admin treated as global | Deny/404; DB B unchanged |
| `IDOR-06` | User A | Download | Attachment on invoice B | Under-scoped storage link | Content inaccessible |
| `IDOR-07` | User A | Search | Invoice in B | Search omits tenant filter | Returns no sensitive items/counts |
| `IDOR-08` | User A | Bulk update | One A invoice + one B invoice | Bulk checks only request level | Item B unchanged |
| `IDOR-09` | Revoked user | Read | Invoice in A | Stale token/session | Deny within revocation target |
| `IDOR-10` | Worker | Export | Out-of-scope invoice | Message trusts stale actor/tenant | Produces no unauthorized files |

Tests must use clear fixture identities, test-harness-issued tokens/sessions, and independent inspection of DB/file/queue states. Never use the same authorization helper to compute both expected and actual outcomes, or tests can mirror the same implementation bug.

### 11.1. Verifying postconditions

For denied requests, verify:

- DB records are not modified, deleted, or transferred to another owner/tenant.
- No unauthorized export files or download artifacts are generated.
- No unauthorized business events like `invoice.updated` or `payment.approved` are emitted.
- Search results, counts, pagination, and responses contain zero out-of-scope data.
- Caches do not store sensitive data under keys broader than actual rights.
- Audit logs record actor/action/resource/tenant/decision/request ID for traceability without logging tokens or secrets.

## 12. Threat scenarios: commonly missed IDOR paths

### 12.1. List, search, and aggregation

Detail APIs enforce permissions, yet search endpoints run generic queries lacking tenant filters. Attackers do not need to guess IDs: they search by field or inspect result counts, facets, and filenames. Defense: scope queries prior to pagination/count/aggregation, filter every returned item, and limit field projections.

### 12.2. Bulk APIs

A request submits a list of IDs. The service checks the role once and updates all IDs via `WHERE id IN (...)`. Without per-record tenant/owner validation, out-of-scope records get modified. Defense: authorize every item or use scoped queries/transactions; define atomic vs. partial-success semantics explicitly.

### 12.3. Nested resources

`/customers/:customerId/invoices/:invoiceId` may verify the customer without checking that the invoice actually belongs to that customer. Defense: query binding both IDs' relationship, tenant, and policy on the invoice.

### 12.4. Files and object storage

The API checks permissions before issuing a URL, yet the URL lives too long or can be shared with others. Defense: file-scoped, short-lived, least-privilege links; enforce service-proxied downloads when instant revocation is required; audit link issuance.

### 12.5. Background jobs

A user is permitted to create an export job at T1, then loses their role before the worker runs at T2. Explicitly define whether jobs execute under snapshot delegation or current permissions; store actor/scope from trusted sources, bound resources, and recheck per policy. Never rely solely on a caller-supplied `userId` or `tenantId` in a queue message.

### 12.6. Caches and CDNs

Responses are cached by URL without tenant or permission context. Another user receives content generated for a higher-privileged subject. Defense: partition/key caches properly, apply `private, no-store` headers on sensitive data where needed, purge on permission updates, and test switching users/tenants on the exact same URL.

## 13. Risk assessment and remediation priority

Not all IDORs share the same impact. A qualitative model can help organize triage:

```text
Risk = Impact × Likelihood × Exposure
```

This is an internal prioritization aid, not a replacement for formal scoring methodologies. Weigh:

- **Impact:** personal, financial, or trade-secret data; read vs. write/delete; single record vs. bulk.
- **Likelihood:** authentication required or not, ease of obtaining IDs, required role, repeatability.
- **Exposure:** public endpoints, multi-tenancy, multiple services, long-lived file links, cached or shared data.
- **Privilege required:** viewer, editor, admin, or compromised service account.
- **Blast radius:** tenant scope, object count, and ability to alter business state.

For example, an IDOR reading one public-marked document inside a tenant may be less severe than one letting a tenant A editor bulk-download confidential tenant B invoices or flip payment statuses. Final ratings must align with real data, legal obligations, and organizational risk processes.

## 14. Monitoring and auditing to detect IDOR

Indicators worth investigating:

- One user querying numerous unrelated IDs in a short window.
- Unusual spikes in 403/404 rates on resource endpoints.
- One principal repeatedly requesting IDs belonging to multiple tenants.
- Same session acting on many resources with no ownership/sharing relationship.
- Export jobs generating an abnormal count of documents or tenants.
- Denied requests still emitting data-change events (signaling flawed execution order).

Illustrative audit event:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-id-1042",
  "subjectId": "user-A-17",
  "subjectTenantId": "tenant-A",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "invoice-B-29",
  "resourceTenantId": "tenant-B",
  "decision": "deny",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "policyRevision": 18
}
```

This is an internal event; client responses may return only `404` and a request ID so tenant B resources stay hidden. Audit logs require restricted read access, proper retention, and tamper protection. Never log access tokens, cookies, passwords, full invoice contents, or sensitive payloads.

Do not treat `404` counts alone as proof of attack: users naturally mistype IDs. Anomaly detection should correlate actor, action, tenant, frequency, resource relationships, and outcomes; tune alerts to minimize false positives.

## 15. Finding report and remediation plan

An IDOR finding should give engineering enough detail to reproduce and verify:

| Field | Sample content |
| --- | --- |
| Finding ID | `AUTH-IDOR-01` |
| Title | Invoice detail API lacks object tenant check |
| Asset | Invoices and customer information |
| Actor | Test account in tenant A, role viewer |
| Entry point | `GET /api/invoices/:invoiceId` on staging |
| Preconditions | Knows ID of a tenant B fixture |
| Expected | Returns no data outside tenant A |
| Observed | Response contains synthetic marker of invoice B |
| Impact | Cross-tenant data exposure |
| Suspected root cause | Repository queries by invoice ID without tenant constraint |
| Evidence | Token-redacted request, request ID, sanitized response, fixture snapshot |
| Recommendation | Tenant-scoped lookup and service-layer object authorization |
| Retest | Same request leaks no marker B; DB, cache, and audit align |

**Root-cause remediation:**

1. Load resources strictly within verified tenant scope; return no out-of-scope metadata.
2. Check permissions on the exact resource and action in the data-owning service.
3. Enforce DTO/field allowlists; prevent clients from altering tenant, owner, or security states without dedicated actions.
4. Cover bulk, search, export, GraphQL, worker, and storage paths.
5. Partition caches by permissions; constrain and revoke file links per risk model.
6. Audit decisions and action outcomes accurately; add regression tests for discovered cases.
7. Retest positive controls to confirm legitimate users keep working access.

Do not "fix" IDOR solely by switching numeric IDs to UUIDs or hiding IDs from the UI. Those steps hinder guessing yet leave the missing-authorization defect intact.

## 16. Practice exercise: modeling IDOR for a document app

`DocsLab` has two tenants A and B, with APIs:

- `GET /api/documents/:id`
- `PATCH /api/documents/:id`
- `POST /api/documents/bulk-update`
- `POST /api/documents/:id/export`
- `GET /api/files/:fileId/download`

User `uA` is an editor in tenant A; `uB` is a viewer in tenant B; `uMulti` is viewer in A / editor in B. Document `doc-A-1` belongs to A and is owned by `uA`, `doc-A-2` belongs to A but another owner, `doc-B-secret` belongs to B and contains a synthetic marker. File `file-B-1` is attached to `doc-B-secret`.

Build a threat model:

1. List assets, actors, trust boundaries, entry points, and data flows.
2. Write at least **6 abuse cases**: read IDOR, write IDOR, mixed-tenant bulk, file link, multi-tenant role, worker/export.
3. For each case, record subject, action, resource, context, preconditions, impact, and defensive controls.
4. Draw an attack tree for the goal "`uA` reads `doc-B-secret`."
5. Pick 4 test cases with before/after state; verify responses leak no marker B and cause zero side effects.
6. Write a hypothetical finding report and retest plan.
7. Try replacing IDs with hard-to-guess UUIDs in fixtures, then explain why the object-authorization threat model outcome remains unchanged.

**Assessment guidance:** A strong answer demonstrates that IDs are merely references. Access decisions must rely on verified identity, action, authoritative resource, tenant, and context. Model APIs, file storage, bulk ops, caches, and workers—do not stop at a single GET endpoint.

## 17. IDOR threat modeling checklist

Before concluding threat modeling, confirm:

- Sensitive assets, subjects, actions, resources, tenants, and contexts are identified.
- Data flows and trust boundaries are mapped from client to services, DB, storage, cache, and workers.
- Every entry point accepting IDs or returning resource-related data is inventoried.
- Low-privilege, high-privilege, multi-tenant, revoked, and unauthenticated actors are modeled.
- Abuse cases cover read, update, delete, export, bulk, search, nested resources, and file links.
- PEP/PDP, membership authorities, and resource fact sources are defined; client IDs/tenants/owners are never trusted.
- Fail-closed handling is defined for Deny, NotApplicable, Indeterminate, and dependency errors.
- Caches, signed URLs, workers, TOCTOU, and bypass paths are reviewed.
- Each threat links to controls, tests, evidence, and remediation owners.
- Regression tests assert both responses and **zero unauthorized data/side effects**.

IDOR is a flaw of **object-level permissions**, not simply identifier predictability. A good threat model traces paths from actor to resource, clarifies tenant and trust boundaries, and turns every attack hypothesis into verifiable controls and tests.
