# Checking Authorization at the Resource Rather Than Merely Checking for a JWT

## 1. A Valid JWT Does Not Mean Access to Every Resource

An API can successfully verify a JSON Web Token (JWT) access token: valid signature, trusted issuer, matching audience, unexpired timestamps, and proper token purpose. That result tells the API it can trust the identity or principal represented by the token within the verified scope.

However, the next question still must be answered: **is this principal allowed to perform the specific action on the exact requested resource?**

Suppose an employee has a valid access token containing:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "scope": "invoice:read",
  "tenant_id": "company-a"
}
~~~

The employee calls:

~~~http
GET /invoices/INV-100 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

A valid token with an invoice-read scope only proves that the request passed authentication checks and may request a read operation within the API. It **does not prove** that invoice INV-100 belongs to the caller, belongs to an authorized organization, is in a readable state, or is free from business-rule restrictions.

If the invoice belongs to company-b, belongs to another user, or is restricted by policy, the API must deny access even though the JWT is completely valid.

Core rule:

> **Verify the JWT to identify the principal; check permissions per resource and per action before execution.**

This lesson falls under general Security for JSON Web Tokens (JWT), applying to APIs and distributed systems in general, independent of any programming language or framework.

## 2. Distinguishing Authentication, Endpoint Authorization, and Resource Authorization

Three layers of control are often confused:

| Control Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Is the token valid, and who is the verified principal? | JWT signed by trusted issuer, sub = user-514. |
| **Endpoint/function authorization** | Is the principal allowed to invoke this category of functionality? | Token has scope invoice:read to request the invoice-reading API. |
| **Resource authorization (object-level authorization)** | Is the principal allowed to perform that action on this specific object? | user-514 can read INV-100 because they own it or have a valid auditor relationship. |

An endpoint can be protected at the first and second layers while still failing at the third layer.

### 2.1. Example: Protected Endpoint, Unprotected Resource

Suppose an API checks:

~~~text
1. Request must carry a valid JWT.
2. Token must have scope invoice:read.
3. If both hold, read the invoice by invoiceId from the URL.
~~~

A valid user can change:

~~~text
/invoices/INV-100
~~~

to:

~~~text
/invoices/INV-101
~~~

If the API simply loads the invoice by ID and returns it, the user can view someone else's invoice. This is an object-level access control flaw even though the endpoint requires sign-in and scope.

**An ID in the URL is not proof of ownership.** IDs may be sequential, random, UUIDs, or hard to guess; unpredictability does not replace authorization checks.

### 2.2. BOLA and IDOR

**Broken Object Level Authorization (BOLA)** is the name in the OWASP API Security Top 10 for flaws where an API fails to adequately verify a principal's permissions against the object referenced in a request. **Insecure Direct Object Reference (IDOR)** typically describes situations where an application lets users manipulate objects via a direct identifier without proper authorization checks.

The two concepts overlap substantially: an IDOR vulnerability in an API is usually an instance of BOLA. What matters is not the label, but the root cause: **the API trusts a client-supplied object ID without verifying the authorization relationship between principal and resource**.

Common examples:

- Swapping invoiceId, orderId, documentId, or userId in the URL path.
- Swapping IDs in the JSON body or query parameters.
- Calling a file download API using someone else's document ID.
- Reading records via nested endpoints like accounts/{accountId}/transactions/{transactionId} without verifying the relationship between the two IDs.
- Submitting a list of IDs to bulk-export or bulk-delete objects outside authorized scope.

## 3. Decision Model: Principal, Action, Resource, and Context

An object-level authorization decision can be expressed as:

**Decision = Policy(Principal, Action, Resource, Context)**

- **Principal:** the subject identified from the verified token, e.g., the (iss, sub) pair, principal type, and organization info.
- **Action:** the specific operation such as invoice.read, invoice.update, invoice.approve, or document.download.
- **Resource:** the actual object loaded from a trusted data source, including ID, tenant, owner, state, and relevant attributes.
- **Context:** additional context such as current membership, sharing relationships, authentication assurance level, time, session state, or business conditions.

Example invoice read policy:

~~~text
ALLOW invoice.read when:
    JWT is verified for the billing API
    AND token has scope invoice:read
    AND principal is an active member of the tenant
    AND invoice belongs to that tenant
    AND (
        principal is the invoice owner
        OR principal holds active audit permissions in the tenant
    )
    AND invoice is not locked by policy

All other cases: DENY
~~~

Crucially, Resource must come from data fetched by the API from an authoritative data store or resource service. The API must never take owner_id, tenant_id, classification, or approval_state from the client request and treat it as truth.

### 3.1. Principal Identity from JWT

In many systems, sub is only unique within a single issuer. Therefore, when mapping a subject to an internal account, use the pair:

~~~text
Principal identity = (iss, sub)
~~~

Do not assume:

- sub is always a human user; it may represent a service account or another entity.
- client_id is the end user's identity.
- tenant_id in the token proves any arbitrary resource belongs to that tenant.
- A role or permission claim grants access across all resources.

The API must know which principal types an endpoint accepts. For instance, an approval action may be restricted to authorized human users, while a sync job may accept a service principal under its own policy.

### 3.2. Scope Is a Capability-Level Condition, Not Permission on Every Object

Scope invoice:read may be a necessary condition for the API to offer read functionality. Afterward, the resource policy still decides which invoices can be read.

~~~text
Token has invoice:read
    ├── Read invoice in allowed scope     -> may ALLOW
    ├── Read another tenant's invoice     -> DENY
    └── Read restricted invoice           -> DENY
~~~

If the API skips resource checks, a broad scope turns into permission to read all data.

## 4. Step-by-Step Resource Authorization Verification

A verification flow can be implemented as follows:

1. **Extract token:** read the bearer token from the designated location, typically the Authorization header.
2. **Verify JWT:** check signature, allowed algorithms, issuer, audience, timestamps, token type, and required claim schema.
3. **Construct principal:** map (iss, sub) and principal type to a known internal identity.
4. **Determine action:** map the method/route or business operation to a stable action like invoice.read; never take arbitrary permission names from the client.
5. **Check functional capability:** verify whether token scope or token capability ceilings permit requesting the action.
6. **Load authoritative resource:** fetch the object by ID and data scope; determine true tenant, owner, state, and relationships.
7. **Evaluate policy:** combine principal, action, resource, and context; check current membership or live permissions as needed.
8. **Execute under control:** only read, modify, delete, download, or return data when the decision is ALLOW.
9. **Audit appropriately:** record principal, action, resource, outcome, and necessary reason without storing bearer tokens.

~~~mermaid
flowchart TD
    A["Request + JWT + resource ID"] --> B{"Valid JWT for API?"}
    B -- "No" --> X["401 or reject authentication"]
    B -- "Yes" --> C["Construct principal from verified claims"]
    C --> D{"Scope/capability allows action?"}
    D -- "No" --> Y["DENY"]
    D -- "Yes" --> E["Load resource from trusted data source"]
    E --> F{"Resource exists and within lookup scope?"}
    F -- "No" --> N["404 per policy"]
    F -- "Yes" --> G["Evaluate owner, tenant, relationship, state, and context"]
    G --> H{"Policy returns ALLOW?"}
    H -- "No" --> Y
    H -- "Yes" --> I["Execute action on resource"]
~~~

Not every API needs the exact same number of steps or the exact same policy service. However, every request accessing data must reach an authorization decision for the actual target object.

## 5. Patterns for Object-Level Authorization Checks

### 5.1. Ownership-Based Authorization

Only the owner may perform certain actions:

~~~text
ALLOW document.read if document.owner_id = principal.id
~~~

For example, a user viewing their own personal profile. owner_id must come from the profile record, not from a client-supplied ownerId parameter.

Ownership is simple and intuitive, but insufficient for systems with sharing, collaboration, administration, or many-to-many relationships. Non-owners may still gain access via a validly granted relationship.

### 5.2. Tenant- or Organization-Based Authorization

In multi-tenant systems, a principal may only access resources within tenants where they hold active standing:

~~~text
ALLOW invoice.read if:
    principal has active membership in tenant T
    AND invoice.tenant_id = T
~~~

The tenant in the token can help select context, but the API must still verify current membership and match the resource's tenant. Never trust a tenant ID solely because the client placed it in the URL or body.

### 5.3. RBAC - Role-Based Access Control

Roles can grant a group of permissions:

~~~text
role invoice_auditor:
    invoice.read
    invoice.export
~~~

Even after resolving roles and permissions, the API must still scope resources by tenant, data type, or relationship. An invoice_auditor in company-a does not automatically gain permission to read company-b's invoices.

### 5.4. ABAC - Attribute-Based Access Control

Attribute-Based Access Control (ABAC) evaluates attributes of the principal, action, resource, and context.

Example:

~~~text
ALLOW invoice.approve if:
    principal.department = "finance"
    AND principal.clearance >= invoice.classification
    AND invoice.amount <= principal.approval_limit
    AND invoice.state = "PENDING"
    AND principal.id != invoice.created_by
~~~

ABAC fits policies depending on multiple attributes. Attributes must come from authoritative sources and maintain required consistency.

### 5.5. ReBAC - Relationship-Based Access Control

Relationship-Based Access Control (ReBAC) decides based on relationships between principal and resource:

- User is a member of a workspace.
- User has been shared on a document.
- User belongs to a group granted folder access.
- User is the manager of the resource owner.

Example:

~~~text
ALLOW document.read if:
    principal is owner
    OR principal has active direct_share
    OR principal belongs to group with shared document access
~~~

Relationships can be stored in ACLs, membership tables, relationship graphs, or policy services. When a relationship is revoked, the API must read sufficiently fresh state so stale rights are not reused.

### 5.6. Combining Multiple Models

Real-world systems typically combine:

- RBAC to manage responsibility groups.
- ABAC to evaluate attributes and business conditions.
- ReBAC to check sharing, ownership, and organizational relationships.
- Scope to bound capabilities granted to the token.

Do not pick a model merely by label. Document the required authorization rules, data sources, revocation requirements, and testing strategy first.

## 6. Protecting Tenant Boundaries

Cross-tenant access flaws typically have severe impact because a valid user can view another organization's data.

Suppose:

~~~text
Principal: user-514
Token tenant: company-a
Invoice INV-100: tenant company-a
Invoice INV-200: tenant company-b
~~~

The user has scope invoice:read and valid membership in company-a. They may view INV-100 if other conditions pass, but must not view INV-200.

### 6.1. Restricting Queries at the Data Layer

A dangerous query pattern:

~~~sql
SELECT *
FROM invoices
WHERE invoice_id = :invoice_id;
~~~

This query searches solely by ID without restricting tenant. If later code forgets to check tenant, data can leak across tenants.

A safer approach binds the tenant directly in the query:

~~~sql
SELECT *
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

authorized_tenant_id must be determined from verified context and valid membership. Query scoping reduces the chance that an out-of-tenant object enters the processing pipeline.

Still, tenant-scoped queries do not replace all checks. The API must still verify action, membership, owner/relationship, and business rules. Also ensure a record's tenant_id is properly governed and cannot be arbitrarily altered via update requests.

### 6.2. Do Not Let Clients Choose a Tenant and Trust That Choice Blindly

A request like:

~~~http
GET /tenants/company-b/invoices/INV-200 HTTP/1.1
Authorization: Bearer <token-for-company-a>
~~~

cannot be accepted simply because the URL specifies company-b. The API must verify the principal's authorized tenant and the invoice's actual tenant. If a user belongs to multiple tenants, any context-switching mechanism must validate the selected tenant against an active membership.

### 6.3. Tenant in URL, Header, or Body

Tenant identifiers may be passed via path, header, query, or body for API design reasons. Transport placement does not make the value trustworthy. That value is solely an **input for context lookup**; the server must verify the principal is authorized for that tenant and the resource genuinely belongs to it.

## 7. Checking Authorization per Operation Type

Authorization does not apply only to GET requests. Each operation carries distinct risks and conditions.

| Operation | What to Check |
| --- | --- |
| **Read / GET** | Is the principal allowed to view this object and these data fields? |
| **List / Search** | Do result sets, filters, totals, facets, and pagination contain only authorized objects? |
| **Create / POST** | Is the principal allowed to create this resource type in the selected tenant/context? Owner and tenant must be server-determined per policy. |
| **Update / PATCH / PUT** | Does the principal have permission to edit this object and each submitted field? Does the current state allow editing? |
| **Delete** | Is deletion permitted on this exact object? Are there retention, archival, or approval prerequisites? |
| **Approve / Execute** | Is this state transition permitted? Are there creator/approver separation, amount limits, or state restrictions? |
| **Download / Export** | Is reading the file content or dataset permitted? Do file paths pass authorization checks? |
| **Share / Grant** | Is granting access to others permitted? Can the caller grant privileges broader than their own? |
| **Bulk action** | Is every object in the requested set authorized? Should processing be atomic or per-item per contract? |

### 7.1. Resource Creation: Owner and Tenant Must Be Controlled

Suppose a client sends:

~~~json
{
  "tenant_id": "company-a",
  "owner_id": "user-999",
  "title": "Quarterly Report"
}
~~~

The API must not implicitly accept client-specified owner_id or tenant_id. Per policy, the server should assign owner as the current principal, derive tenant from verified context, and check whether the creator has permission to create in that tenant.

If business rules allow creating on someone else's behalf, require a dedicated permission and explicit delegation verification.

### 7.2. Updates: Preventing Mass Assignment

A document update API might receive:

~~~json
{
  "title": "New Plan",
  "owner_id": "attacker",
  "tenant_id": "company-b",
  "classification": "PUBLIC",
  "approved": true
}
~~~

If the API automatically binds all body fields onto the object, the client could reassign ownership, move tenants, downgrade classification, or self-approve.

Explicitly define:

- Which fields clients are permitted to update.
- Which fields only the system or business workflows may modify.
- Separate permissions for sensitive mutations.
- Valid state transition rules.
- Re-checking permissions and state at write time.

**Having permission to edit a resource does not mean permission to edit every attribute of that resource.**

### 7.3. Deletion and State Transitions

A user may be permitted to edit an invoice description without being allowed to delete or approve the invoice. Map each action to a separate permission and enforce valid state transitions:

~~~text
DRAFT -> SUBMITTED -> APPROVED -> PAID
   \          \
    \          -> REJECTED
     -> CANCELLED
~~~

Do not accept a request just because the principal holds invoice.update if the actual operation is invoice.approve or the current state forbids the transition.

## 8. Collections, Search, and Pagination

Single-object authorization checks are insufficient when endpoints return lists.

Example:

~~~http
GET /invoices?status=PENDING&page=1
~~~

An API might verify the JWT and invoice:read scope, yet if the query fetches all invoices and returns the list, users could see objects outside their tenant or authorized relationships.

### 8.1. Filter by Authorization Before Pagination

Logically correct flow:

~~~text
1. Determine the set of resources the principal is authorized to read.
2. Apply client-requested business filters over that authorized set.
3. Sort and paginate over the authorized result set.
4. Return items, totals, and metadata derived solely from the authorized set.
~~~

If pagination happens over the entire dataset before filtering out unauthorized objects, the system can:

- Return under-filled pages even when authorized objects exist on later pages.
- Produce unstable pagination results.
- Leak the count or existence of unauthorized objects via total counts, facets, cursors, or ID gaps.

### 8.2. Filter Not Only Items, Also Metadata

The following can also leak information:

- Total record counts (total_count).
- Counts per status or group (facets).
- Autocomplete suggestions.
- Statistics, dashboards, and charts.
- Cursors or next IDs.
- Filenames and metadata in search results.

All metadata reflecting resources must be computed solely from the dataset the principal is permitted to know about.

### 8.3. Pseudocode for Listings

~~~text
function listInvoices(request):
    principal = validateAndResolvePrincipal(request.token)
    requireScope(principal, "invoice:read")

    membership = loadCurrentMembership(
        principal,
        request.selectedTenant
    )
    if membership is not active:
        deny

    allowedQuery = buildAuthorizedInvoiceQuery(
        principal,
        membership,
        request.filters
    )

    total = count(allowedQuery)
    page = paginate(allowedQuery, request.cursor, request.limit)

    return {
        items: page.items,
        total: total,
        nextCursor: page.nextCursor
    }
~~~

buildAuthorizedInvoiceQuery must embed authorization predicates into the query or use an equivalent mechanism ensuring out-of-scope objects are never returned. Never load all records and filter them in the UI.

## 9. Nested Resources and Multiple IDs in One Request

APIs often expose nested structures:

~~~text
/accounts/{accountId}/transactions/{transactionId}
/workspaces/{workspaceId}/documents/{documentId}
/projects/{projectId}/members/{memberId}
~~~

Never assume transactionId belongs to accountId merely because both IDs appear in the URL. A client can combine two valid IDs belonging to unrelated objects.

### 9.1. Verifying Parent-Child Relationships

Example request:

~~~http
GET /accounts/ACC-A/transactions/TXN-B
~~~

The API must verify:

1. The principal has permission to access account ACC-A.
2. Transaction TXN-B actually belongs to ACC-A.
3. The principal has permission to read the transaction under current policy.

A query can enforce the relationship:

~~~sql
SELECT t.*
FROM transactions t
JOIN accounts a ON a.account_id = t.account_id
WHERE a.account_id = :account_id
  AND t.transaction_id = :transaction_id
  AND a.tenant_id = :authorized_tenant_id;
~~~

Afterward, still evaluate the principal-account relationship and permissions for the specific action.

### 9.2. Bulk Operations

A request might submit:

~~~json
{
  "invoice_ids": ["INV-100", "INV-101", "INV-999"]
}
~~~

If the user is authorized for the first two invoices but not the third, the API needs a clear contract:

- **All-or-nothing:** reject the entire request if any object is unauthorized; appropriate when operations must be atomic, such as a batch of financial transfers.
- **Per-item result:** process each object and return individual outcomes; appropriate only if the API does not leak unauthorized information and business rules accept partial results.

Never silently skip unauthorized objects and report full success if that misleads the client about state. Also avoid returning excessive details about objects the caller is not permitted to know about.

## 10. Field-Level Permissions and Response Content

Permission to read an object does not necessarily grant permission to read every field. For instance, an HR record might contain:

~~~json
{
  "name": "An",
  "department": "Finance",
  "salary": 5000,
  "national_id": "...",
  "medical_notes": "..."
}
~~~

A manager might view team members' names and departments without being allowed to view national IDs or sensitive medical notes. The API needs **field-level authorization** or policy-based data classification.

Principles:

- Return only fields necessary for the endpoint's purpose.
- Never serialize an entire internal object and hope the client hides restricted fields.
- Evaluate field-level read permissions on the server.
- Allowed field sets may depend on role, relationship, purpose, or classification tier.
- Apply equivalent controls to exports, logs, search indexes, and data replicas.

Field-level authorization complements object-level authorization. It does not replace asking whether the principal may access the object at all.

## 11. Downloads, File Storage, and Indirect Access Paths

An API might check permissions when returning document metadata while generating a public download URL or an overly long-lived signed URL.

Example:

~~~text
GET /documents/DOC-100
    -> permission check passes
    -> returns download URL valid for 24 hours
~~~

If sharing permission is revoked after 1 minute, the URL might still allow downloading for nearly 24 hours depending on the storage mechanism. This is an indirect access path with its own lifecycle.

When designing file downloads:

- Check permission on the document before generating the URL.
- Signed URLs must be short-lived and scoped to the exact object, HTTP method, bucket/path, or operation.
- Do not use signed URLs as a long-term authorization mechanism.
- When rapid revocation is required, consider proxying downloads through the API or adding status checks.
- Prevent CDNs or public caches from serving private data after permissions change.
- Review permissions on thumbnails, previews, exports, copies, and attachments.

Someone authorized to view metadata is not automatically authorized to download full file contents.

## 12. GraphQL, Batch APIs, Background Jobs, and Other Invocation Paths

Resource authorization can be missed on access paths that do not look like conventional REST endpoints.

### 12.1. GraphQL

A single GraphQL request can query multiple objects at once:

~~~graphql
query {
  invoice(id: "INV-100") {
    id
    amount
    tenantId
  }
}
~~~

Checking permissions at the /graphql endpoint only proves the request entered the GraphQL service. Resolvers or data-access layers must enforce authorization per returned object and field. Do not assume users only send one simple query.

### 12.2. Batch and Nested Resolvers

Batch loaders aggregate multiple IDs to reduce database round-trips. This optimization must not drop principal or tenant context. Batch loader caches must be partitioned by appropriate principal/context; never reuse loaded objects for another user without re-evaluating authorization.

### 12.3. Background Jobs

A user may request an export, and the system executes the job later. Clarify:

- Are permissions checked at job creation, job execution, or both?
- If permissions are revoked before the job runs, is the job canceled or denied?
- Does the job run on behalf of the user or as a service principal?
- Does downloading the output file enforce authorization checks?
- Can another user guess the job ID and download the output?

For sensitive or delayed tasks, store principal, tenant, action, and authorized scope in the job context; re-verify privilege state per policy at execution time and result retrieval.

## 13. Authorization Checks and Writes Must Be Consistent

A flaw can occur when the API checks permissions and the data changes before writing. This is the **time-of-check to time-of-use (TOCTOU)** problem.

Example:

1. 10:00:00.000: API verifies the user still has permission to edit the invoice.
2. 10:00:00.050: administrator revokes permission or the invoice is locked.
3. 10:00:00.100: API still commits changes based on the stale check.

For sensitive operations, consider:

- Placing authorization checks and data mutations inside a transaction or proper synchronization boundary.
- Checking resource version and state during updates.
- Using conditional writes so updates apply only while the resource remains in an allowed state.
- Re-checking permissions if operations are long-running or multi-step.
- Auditing based on the executed outcome, not solely the initial check.

Example conditional update:

~~~sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :principal_id,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'PENDING'
  AND version = :expected_version;
~~~

This query illustrates checking tenant, state, and version at write time. The system must still verify the principal holds approval permission; data predicates do not replace the full policy.

## 14. HTTP Responses and Information Disclosure Risks

APIs must respond consistently when an object does not exist or the caller lacks permission.

| Case | Common Response |
| --- | --- |
| Missing or invalid token | 401 Unauthorized |
| Valid token without permission for action | 403 Forbidden |
| Object does not exist | 404 Not Found |
| Object exists but caller is not allowed to know it exists | May return 404 Not Found to conceal existence |
| Malformed request or missing required field | 400 Bad Request or contract validation error |

There is no rule requiring every BOLA denial to return one fixed HTTP status code. An API may return 404 for both nonexistent and out-of-scope objects to reduce enumeration. However, this behavior must be consistent and avoid side channels via response latency, payload size, logs, or metadata.

Do not return messages like "Invoice INV-200 exists but belongs to another company" to unauthorized principals. Internal reasons can be recorded in audit logs, while public responses should minimize information leakage.

## 15. End-to-End Pseudocode: Safely Reading an Invoice

The example below demonstrates a language-independent check path. validateAccessToken must fully verify the JWT before trusting claims.

~~~text
function getInvoice(request):
    token = extractBearerToken(request.headers)

    verified = validateAccessToken(
        token,
        trustedIssuer = "https://identity.example.test",
        expectedAudience = "https://api.example.test/billing",
        allowedAlgorithms = ["RS256"]
    )
    if verified.failed:
        return HTTP 401

    principal = resolvePrincipal(verified.claims.iss, verified.claims.sub)
    if principal is null:
        return HTTP 403

    if not exactScopeContains(verified.claims.scope, "invoice:read"):
        return HTTP 403

    tenant = resolveAuthorizedTenant(
        principal,
        request.selectedTenant,
        verified.claims.tenant_id
    )
    if tenant is null:
        return HTTP 404

    invoice = loadInvoiceBoundToTenant(
        tenant.id,
        request.path.invoiceId
    )
    if invoice is null:
        return HTTP 404

    membership = loadCurrentMembership(principal, tenant.id)
    if membership is null or not membership.active:
        return HTTP 404

    decision = policy.evaluate(
        principal = principal,
        action = "invoice.read",
        resource = invoice,
        context = {
            membership: membership,
            tenant: tenant
        }
    )

    if decision != ALLOW:
        auditDenied(principal, "invoice.read", invoice.id, decision.reason)
        return HTTP 404

    auditAllowed(principal, "invoice.read", invoice.id)
    return HTTP 200 with permittedInvoiceFields(invoice, principal)
~~~

Key points to note:

- request.path.invoiceId is merely a client-supplied identifier; it carries no authorization authority.
- loadInvoiceBoundToTenant constrains the object lookup to the verified tenant.
- Membership is checked against live state if policy requires.
- policy.evaluate receives the real resource and server-determined action.
- permittedInvoiceFields enforces field-level authorization where needed.
- 404 is chosen in this example to conceal objects; another API might return 403 per its published policy.

## 16. Common Mistakes

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Checking only that the JWT is valid | Signed-in users access out-of-scope objects. | Enforce permissions per action and resource. |
| Checking only endpoint scope | Read scope gets treated as permission to read all objects. | Combine scope with ownership, tenant, relationship, and state. |
| Trusting IDs in URL/body | Attackers swap IDs to read/edit/delete others' objects. | Load the object from a trusted source and evaluate policy. |
| Relying on hard-to-guess IDs instead of authorization | IDs still leak via logs, links, or related data. | Always enforce authorization even for UUIDs or random IDs. |
| Taking owner_id or tenant_id from the client | Clients claim ownership or move objects across tenants. | Determine sensitive attributes on the server per policy. |
| Checking tenant on one endpoint while skipping another | Secondary access paths bypass tenant boundaries. | Enforce checks across every read/write/export/download path. |
| Filtering lists after pagination | Metadata, totals, or result pages leak data. | Filter by authorization before counting and paginating. |
| Protecting objects while ignoring fields | Sensitive fields returned to under-privileged callers. | Apply field-level authorization and response projections. |
| Checking parent object without checking child object | Unrelated IDs can be paired together. | Verify relationships among all objects in the request. |
| Bulk processing without per-object checks | One unauthorized ID leaks or mutates data. | Use explicit all-or-nothing or per-item contracts. |
| Checking permissions early and writing after state changes | TOCTOU permits actions after privileges are revoked. | Synchronize checks and writes for sensitive operations. |
| Checking only at job creation, not at result download | Revoked users still download old export files. | Protect job context and output throughout its lifecycle. |
| Caching objects without authorization context | Data loaded for one user gets served to another. | Partition caches and evaluate authorization per request appropriately. |
| Returning overly verbose errors | Exposes object existence, tenant, or attributes. | Standardize responses and keep detailed reasons in audit logs only. |

## 17. Testing Object-Level Authorization

Authorization tests must cover both permitted and denied scenarios. Testing only that a legitimate user can read their own object is insufficient.

### 17.1. ID-Swapping Tests

Create two principals and two objects:

~~~text
User A owns INV-A
User B owns INV-B
~~~

Test:

~~~text
User A + INV-A -> ALLOW if other conditions pass
User A + INV-B -> DENY
User B + INV-B -> ALLOW if other conditions pass
User B + INV-A -> DENY
~~~

Execute with sequential IDs, UUIDs, IDs obtained from other responses, and IDs in path, query, and body.

### 17.2. Cross-Tenant Tests

~~~text
User A member of company-a
INV-A belongs to company-a
INV-B belongs to company-b

User A reads INV-A -> may ALLOW
User A reads INV-B -> DENY
User A changes URL tenant to company-b -> DENY
User A submits tenant_id=company-b in body -> DENY
~~~

### 17.3. Per-Action Tests

A principal may be allowed to read yet denied edit or delete:

| Principal and Resource | Read | Update | Delete | Approve |
| --- | :---: | :---: | :---: | :---: |
| Owner with read/update rights, no delete/approve rights | ALLOW | ALLOW | DENY | DENY |
| Read-only auditor in tenant | ALLOW | DENY | DENY | DENY |
| Approver with approve rights, object pending approval | Per policy | DENY without edit rights | DENY | ALLOW if no other rules violated |
| Member removed from tenant | DENY | DENY | DENY | DENY |

### 17.4. Collection and Metadata Tests

- Lists contain only objects the principal is permitted to view.
- total_count, facets, and statistics exclude unauthorized objects.
- Cursors do not leak unauthorized object IDs or ordering.
- Search, autocomplete, and exports apply the exact same authorization scope.
- Pagination does not drop authorized objects due to post-pagination filtering.

### 17.5. Nested, Bulk, and File Tests

- Valid parent ID paired with a child ID belonging to another parent must be denied.
- Bulk requests containing one unauthorized object must adhere to all-or-nothing or per-item contracts.
- Download URLs cannot fetch unauthorized objects.
- Signed URLs expire at the exact configured time and scope.
- Export jobs whose permissions are revoked before execution or before download must follow policy.

### 17.6. State Change and Concurrency Tests

- Owner changes between read and update.
- Membership is revoked while a request is in flight.
- Resource transitions from PENDING to APPROVED before another approval request commits.
- Permission is revoked between check and execution.
- Cache or authorization service becomes unavailable.

Integration tests should invoke actual APIs and assert zero side effects when requests are denied. Testing a policy function in isolation does not prove every access path calls that function.

## 18. Per-API Design Checklist

Before shipping an endpoint or resource operation, answer:

1. Which JWTs are accepted: issuer, audience, token type, algorithms, and lifetime?
2. Is the principal a user or service; how is identity mapped from (iss, sub)?
3. Which business action is performed; which scope or permission is necessary?
4. From which source is the actual resource loaded; are client-sent IDs treated purely as inputs?
5. Who is the owner; which tenant does the object belong to; which sharing or membership relations apply?
6. Are there conditions on state, time, amount, classification, or separation of duties?
7. Are separate permissions enforced for read, list, create, update, delete, approve, export, download, and share?
8. Do sensitive fields require field-level authorization?
9. Are collections filtered before pagination, and is metadata scoped to authorized items?
10. How are nested IDs and bulk IDs verified for relationships and permissions?
11. Do caches, signed URLs, background jobs, and indirect paths enforce the same policy?
12. Are permissions checked consistently with data writes and resource state?
13. Could responses leak the existence or attributes of unauthorized objects?
14. Are cross-user, cross-tenant, ID-swapping, action-swapping, bulk, nested, and TOCTOU tests in place?
15. Is auditing sufficient for investigations without logging tokens or sensitive data?

## 19. Key Takeaways

- A valid JWT confirms credentials and principal identity within a trust boundary; it does not prove access to every resource.
- Endpoint or scope checks are only one layer. APIs must also check **principal + action + resource + context**.
- Client-supplied IDs are not proof of ownership; load the resource from a trusted source and verify authorization relationships.
- Protect tenant, owner, relationships, state, and data fields across every read/write path, including lists, bulk actions, nested routes, downloads, and background jobs.
- Filter by authorization before pagination and metadata computation; avoid leaking out-of-scope objects.
- Authorization checks and data writes must be consistent enough to prevent TOCTOU.
- Deny by default when authorization evidence is missing; public responses must not leak information about objects the caller is not permitted to know about.

**Technical references:** OWASP API Security Top 10 (2023), especially API1: Broken Object Level Authorization; OWASP Authorization Cheat Sheet; CWE-639 (Authorization Bypass Through User-Controlled Key); CWE-862 (Missing Authorization); NIST SP 800-162 (Guide to Attribute Based Access Control). These references provide guidance on access control and object-access flaws; concrete authorization contracts must still be defined around each API's data model and business rules.
