# Read action — Resource Read Permissions in Authorization

> **Chapter:** Action (Supplement 2)  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Determining **who is permitted to read which data, at what level of detail, and through which access path**, and enforcing that decision on the server.

In an authorization system, the **read** action is not simply an HTTP `GET` request. Read is a **business permission**: it allows a subject to receive information about a resource within the scope and conditions defined by policy. When an application returns a document, a search result row, a total record count, file contents, or cached data, the application is performing the act of disclosing information to the caller.

For example, an employee may be permitted to read general announcements within their own tenant, but not a colleague's private documents. A user may view an invoice title without being allowed to view the payment account number. An administrator of tenant A does not by default have permission to read data belonging to tenant B.

This lesson clarifies the meaning of **`read action`** in the **subject – action – resource – context** model, how to combine RBAC/ABAC/object-level/tenant permissions, how to enforce read access on the server, and how to test common data exposure points.

## 1. What question does a read action answer?

A read authorization decision can be expressed as:

~~~text
decision = canRead(subject, resource, context, policy)

subject:  u17
action:   document.read
resource: doc_42 in tenant_acme
context:  membership=editor; visibility=team
decision: ALLOW
~~~

Each component has a distinct role:

| Component | Example | Meaning |
|---|---|---|
| **Subject** | `u17` | The subject requesting to view information |
| **Action** | `document.read` | The business permission to read a document |
| **Resource** | `doc_42`, `tenant_acme` | The specific object the user wants to read |
| **Context** | Active membership, document status, MFA requirement if any | Additional conditions for the decision |
| **Decision** | `ALLOW` / `DENY` | The outcome the server must enforce |

**Authentication** only verifies the identity `u17`. It does not decide whether that person can read `doc_42`. **Authorization** makes the decision based on information about the user, the resource, and the policy.

You cannot infer that:

- Being able to read one object means being able to read all objects of the same type.
- Being able to read a parent resource automatically grants read access to all child resources.
- Being able to view metadata grants permission to download the entire file contents.
- Being able to view a list of IDs grants permission to read the details of every ID.
- Having `document.update` permission necessarily implies having `document.read` permission. The relationship between the two permissions must be **explicitly defined in the policy**.

## 2. How does read differ from HTTP GET?

An HTTP method and a business action are related concepts, but they are not equivalent.

| Access Pattern | Common HTTP/API | Business Action to Evaluate |
|---|---|---|
| View document details | `GET /documents/:id` | `document.read` |
| Search documents | `GET /documents?query=...` | `document.search` / filter readable objects |
| View list | `GET /documents` | `document.list` / filter readable objects |
| Download attachment | `GET /attachments/:id/download` | `attachment.read` or `attachment.download` |
| Export multiple documents | `POST /reports/export` | `document.export` and permissions on the underlying data |
| GraphQL query | `POST /graphql` | Permissions on each queried field/object |
| Run saved search query | `POST /search/run` | Permission to read the returned results |
| View preview | `GET /documents/:id/preview` | `document.preview` or `document.read` per policy |

A `POST` request can still **read** data—for instance, running a GraphQL query or downloading a file via an API that creates an export job. Conversely, the fact that `GET` is designed as a *safe method* in HTTP semantics does not make a resource readable by just anyone.

Naming permissions by **business intent and information sensitivity**—such as `invoice.readSummary`, `invoice.readDetails`, and `invoice.export`—is easier to control than a generic `api.get` permission.

## 3. An end-to-end read policy: a multi-tenant document system

Suppose a document management service serves two organizations:

~~~text
tenant_acme
  u17: editor
  u18: viewer
  u19: admin

tenant_beta
  u20: admin

document doc_42: tenant_acme; owner=u17; visibility=team
document doc_43: tenant_acme; owner=u18; visibility=private
document doc_44: tenant_beta; owner=u20; visibility=team
~~~

Apply this **illustrative** policy:

1. The account must be active, and the membership in the tenant containing the document must be active.
2. `viewer`, `editor`, and `admin` may all read documents with `visibility=team` **within their own tenant**.
3. Documents with `visibility=private` may only be read by the **owner** or a valid `admin` of the same tenant.
4. Soft-deleted documents must not be returned through standard read APIs.
5. If no allow rule applies or a required attribute cannot be verified, the system **denies by default**.

| Requester | Resource | Decision | Explanation |
|---|---|---|---|
| `u17` – editor at Acme | `doc_42` – team, Acme | `ALLOW` | Valid tenant member |
| `u18` – viewer at Acme | `doc_42` – team, Acme | `ALLOW` | Team rule permits reading |
| `u17` – editor at Acme | `doc_43` – private, owner=u18 | `DENY` | Neither owner nor admin |
| `u18` – viewer at Acme | `doc_43` – private, owner=u18 | `ALLOW` | Owner is permitted to read |
| `u19` – admin at Acme | `doc_43` – private, Acme | `ALLOW` | Same-tenant admin is permitted to read |
| `u19` – admin at Acme | `doc_44` – team, Beta | `DENY` | Acme admin has no cross-tenant permission |
| `u17` – revoked membership | `doc_42` | `DENY` | Valid identity but no longer has permission |
| Any role at Acme | Soft-deleted document | `DENY` in standard API | Policy excludes deleted records |

This example combines:

- **RBAC:** `viewer`, `editor`, and `admin` roles per tenant.
- **ABAC:** `visibility`, `deletedAt`, and membership status attributes.
- **Object-level authorization:** comparing `resource.ownerId` with `subject.id` for private documents.
- **Tenant isolation:** requiring `resource.tenantId` to belong to a tenant where the subject holds an active membership.

If the application adds private document sharing via ACLs or group relationships (ReBAC), the policy must specify exactly which sharing relationships permit reading. An arbitrary ACL permission must never bypass tenant conditions if tenant isolation is a mandatory system boundary.

## 4. How finely can read permissions be divided?

A read action is not necessarily permission to “read the entire content.” In many systems, **the scope of exposed data** is what needs to be controlled.

### 4.1. Full-resource read vs. partial read

Consider an HR record:

~~~json
{
  "id": "employee_17",
  "displayName": "Minh",
  "department": "Engineering",
  "salary": 54000000,
  "personalId": "******"
}
~~~

Different groups may have different permissions:

| Subject | Allowed to View | Not Allowed to View |
|---|---|---|
| Employee in the same department | `displayName`, `department` | `salary`, `personalId` |
| Authorized manager | Certain salary data of managed employees | Records outside management scope |
| Designated HR staff | Sensitive fields per policy | Data of other tenants |

There are two common ways to express this:

1. **Separate actions:** `employee.readProfile`, `employee.readSalary`, `employee.readIdentity`.
2. **Field-level authorization:** deciding which fields may be read and enforcing it via projection/data masking.

Regardless of the approach, the API must filter fields **before constructing the response**. Never send the full payload to the browser and rely solely on JavaScript to hide sensitive fields.

### 4.2. Reading lists, statistics, and individual objects

The `document.list` permission must not automatically allow every record to appear in the list. Queries must restrict **each individual record** to the same read scope.

Statistics can also leak information. For example, an API returning “There is 1 confidential document about the merger” to someone not authorized to view that document can reveal its existence or business situation. Values such as **counts, facets, totals, charts, and metadata** must be computed over the set of records the caller is permitted to view, or follow a separate public statistics policy.

### 4.3. Reading metadata, previews, and file contents

File names, sizes, authors, thumbnails, snippets, or search titles can all be sensitive. When generating previews, indexing, downloading attachments, providing translations, or creating thumbnails, protect the output with the corresponding read rules. A secondary download path must never become a bypass around the document viewing policy.

## 5. How do the PEP and PDP handle a read action?

Permissions must be **decided** and **enforced** on the server.

~~~mermaid
flowchart TD
    A[Client requests to read resource ID] --> B[Server authenticates subject]
    B --> C[Validate ID format and scope]
    C --> D[Look up membership and resource within tenant]
    D --> E{Resource within allowed lookup scope?}
    E -- No --> F[404 or appropriate error]
    E -- Yes --> G[PDP evaluates read policy]
    G --> H{Decision ALLOW?}
    H -- No --> I[PEP denies]
    H -- Yes --> J[PEP selects allowed fields and data]
    J --> K[Return controlled response]
~~~

- **PDP (Policy Decision Point)** produces the `ALLOW`/`DENY` decision from the subject, action, resource, and context.
- **PEP (Policy Enforcement Point)** intercepts at the controller/service/data layer and returns information only if allowed.
- **PIP (Policy Information Point)** supplies information such as membership, owner, tenant, and visibility from trusted data sources.
- **PAP (Policy Administration Point)** manages rules, permission scopes, and policy versions.

A small application may combine these responsibilities into a single service, but it must **never skip authorization checks** across different access paths to the same resource. The UI may hide buttons or navigation items based on permissions to improve user experience, but the frontend never replaces the server-side PEP.

## 6. Writing a clear read policy in TypeScript

The following code implements the exact **illustrative policy from Section 3**. All inputs to the policy function must come from a trusted server environment. In particular, `role`, `visibility`, `ownerId`, and membership status must never be trusted from the request body.

~~~ts
type Role = "viewer" | "editor" | "admin";
type ReadDecision =
  | { effect: "ALLOW"; reason: "TEAM_READ" | "OWNER_READ" | "ADMIN_READ" }
  | { effect: "DENY"; reason: string };

type Subject = { id: string; suspended: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "team" | "private";
  deletedAt: Date | null;
};

function decideDocumentRead(
  subject: Subject,
  membership: Membership | null,
  document: Document
): ReadDecision {
  if (subject.suspended) {
    return { effect: "DENY", reason: "ACCOUNT_SUSPENDED" };
  }

  if (!membership?.active || membership.userId !== subject.id) {
    return { effect: "DENY", reason: "NO_MEMBERSHIP" };
  }

  if (membership.tenantId !== document.tenantId) {
    return { effect: "DENY", reason: "TENANT_MISMATCH" };
  }

  if (document.deletedAt !== null) {
    return { effect: "DENY", reason: "DOCUMENT_DELETED" };
  }

  if (document.visibility === "team") {
    return { effect: "ALLOW", reason: "TEAM_READ" };
  }

  if (document.ownerId === subject.id) {
    return { effect: "ALLOW", reason: "OWNER_READ" };
  }

  if (membership.role === "admin") {
    return { effect: "ALLOW", reason: "ADMIN_READ" };
  }

  return { effect: "DENY", reason: "PRIVATE_DOCUMENT" };
}
~~~

Key characteristics to note:

- **A specific resource** is a required parameter. Two documents in the same tenant with different `visibility` or `ownerId` values can yield different decisions.
- **Check tenant/membership before granting access.** An owner-based read rule must not automatically cross tenant boundaries.
- **No default permissions.** Invalid inputs or non-matching rules must result in denial; at the server boundary, runtime schema validation is required for data outside the type system.
- **Reason codes** are useful for internal logging but should not be arbitrarily exposed to the client.

If the application wants to allow an `admin` to read soft-deleted documents through a restore feature, define a **different action**, such as `document.readDeleted`, with its own policy and endpoint. Do not add exceptions to the regular read function without testing.

## 7. Applying the policy when returning document details

A secure endpoint obtains the user from the authenticated session; `tenantId` and `documentId` provided by the client are merely the **requested scope and target object**.

~~~ts
async function getDocument(request: Request) {
  const subject = request.authenticatedUser;
  if (!subject) return response(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return response(400);

  const membership = await membershipRepo.findForUser(
    subject.id,
    tenantId
  );

  // Look up the resource with a tenant constraint directly at the data layer.
  const document = await documentRepo.findByIdAndTenant(
    documentId,
    tenantId
  );

  if (!membership || !document) {
    return response(404);
  }

  const decision = decideDocumentRead(
    subject,
    membership,
    document
  );

  if (decision.effect !== "ALLOW") {
    return response(404); // API contract chooses to hide existence.
  }

  // Explicit projection: do not return the entire database entity.
  return json(200, {
    id: document.id,
    title: document.title,
    ownerId: document.ownerId,
    visibility: document.visibility
  });
}
~~~

This is **illustrative pseudocode**: the repository must ensure `findForUser` and `findByIdAndTenant` return up-to-date data, the `parse...` logic must validate ID formats, and server-side object data must be typed and validated. In this example, the projection includes only fields permitted for `document.read`; if `ownerId` or `visibility` is also sensitive in a real system, apply corresponding field-level permissions.

Do not write:

~~~ts
// Incorrect: checks only login status and fetches document by ID without restriction.
const doc = await db.documents.findUnique({ where: { id: documentId } });
return json(200, doc);
~~~

The code above has two flaws: **it does not check object-level permissions**, and **it returns the entire record**, which can expose internal attributes such as security settings, administrative flags, or sensitive data.

### HTTP status codes and existence leakage

Depending on the API contract:

- `401 Unauthorized`: not validly authenticated.
- `403 Forbidden`: authenticated, but not permitted to read.
- `404 Not Found`: not found within the lookup scope or intentionally not disclosing out-of-scope resources.

It is not mandatory for every `DENY` to return `403`; however, the choice between `403` and `404` must be **consistent** and avoid leaking details that allow guessing whether a document exists in another tenant.

## 8. Filtering lists and searches directly in data queries

A common mistake is:

1. Query all documents in the database.
2. Limit to 20 rows for pagination.
3. Filter by permissions in the application layer afterward.

This approach can leak records through metadata, total result counts, and pagination, while also causing result pages to be short on items or have unpredictable ordering. For lists to be accurate and efficient, **authorization conditions must be included in or applied before query pagination**.

PostgreSQL example illustrating the `team` or `private` policy by owner/admin:

~~~sql
-- $1 = requested tenantId
-- $2 = userId from the server-authenticated session
-- $3 = controlled record limit
SELECT d.id, d.title, d.owner_id, d.visibility, d.created_at
FROM documents AS d
JOIN memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $2
 AND m.active = TRUE
JOIN users AS u
  ON u.id = m.user_id
 AND u.suspended = FALSE
WHERE d.tenant_id = $1
  AND d.deleted_at IS NULL
  AND (
    d.visibility = 'team'
    OR d.owner_id = $2
    OR m.role = 'admin'
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT $3;
~~~

This query **simultaneously locates the right tenant, verifies active membership, and restricts documents by read permission**. It helps keep the list API and detail API consistent. If the `memberships` table allows multiple records for the same `(tenant_id,user_id)` pair, the data model must enforce uniqueness on active memberships or use `EXISTS` to avoid duplicating results.

Additional areas to protect:

- **Counts and facets:** compute over **the exact set of records the user is permitted to view**.
- **Search:** filter before returning titles, snippets, highlights, creator names, labels, and suggestions.
- **Sort/pagination:** apply to the filtered set; pagination cursors must bind or validate the query scope, never trusting a client-modified cursor.
- **Input filters:** do not let the client set `ownerId` or `tenantId` to bypass permissions; filters may only narrow an already authorized set.
- **RLS:** database row-level security can be used as an additional layer of protection if the actor and tenant are set reliably, but business policies and real tests are still required.

With very large result sets, cursor-based queries and appropriate indexes improve performance, but optimization changes must never drop the tenant/owner/visibility conditions.

## 9. Controlling field-level data on read

Suppose an `employee` record has both ordinary and sensitive fields:

~~~ts
type EmployeeRecord = {
  id: string;
  name: string;
  department: string;
  salary: number;
  personalId: string;
};
~~~

A policy may allow users to view `name` and `department`, while only HR staff are permitted to view `salary` and `personalId` under verified scope conditions.

The **response must be constructed from the list of permitted fields**:

~~~ts
function toEmployeeResponse(
  record: EmployeeRecord,
  rights: { readProfile: boolean; readSensitive: boolean }
) {
  if (!rights.readProfile) return null;

  const profile = {
    id: record.id,
    name: record.name,
    department: record.department
  };

  return rights.readSensitive
    ? { ...profile, salary: record.salary, personalId: record.personalId }
    : profile;
}
~~~

`rights` must be determined by the server based on the specific actor, tenant, and employee. Never read `readSensitive` from the request body or an unprotected cookie. The function above only illustrates response construction; for highly sensitive data, **avoid loading unauthorized fields directly in the query** when the data layer design supports it.

Some interfaces use **masking** (for example, showing only the last four digits), but masking is a separate data rule. Do not confuse partial field masking with authorizing full-value read access.

## 10. Download, preview, export, and indirect read channels

Protecting the document detail page is pointless if the file download endpoint allows direct access by ID.

### Downloading files from object storage

A system may store the document record in the DB and the actual content in object storage:

~~~text
document id = doc_42
tenant      = tenant_acme
storageKey  = tenant_acme/doc_42/content.pdf
~~~

Secure flow:

1. Authenticate the caller.
2. Load the document record using a valid ID/tenant, and check the `document.download` or `document.readContent` permission per policy.
3. Obtain `storageKey` **from the authorized record**; never construct a storage path from a client-supplied string.
4. Stream the content through the server or issue a signed URL with a **narrow scope and short expiration** designed appropriately for the requirement.
5. Write an audit log if the data is sensitive or the activity requires traceability.

A signed URL is a capability token carrying proof valid within time/action limits. Once issued, the holder of the URL can keep using it until expiration per the storage mechanism; if immediate revocation is required, consider proxying downloads or performing checks on every read.

### Exports and asynchronous processing

An export via `POST /reports/export` may read thousands of records and generate a file. The policy must clarify:

- Does the user have permission to **request an export**?
- **Which records** are included in the file? Filter conditions must align with read permissions.
- **Which fields** are included in the export? Do not add sensitive columns hidden in the normal UI unless policy permits it.
- When the job runs asynchronously, **which actor/tenant** is used to evaluate permissions? Should permissions be re-checked right before generating or downloading the file?
- Where is the generated file stored, what is its expiration, and **who has permission to download the output file**?

A job authorized at queue time does not implicitly retain access to any data indefinitely afterward. Define when permissions are snapshotted or re-evaluated, how revocation works, and the data scope to prevent stale privileges from persisting unintendedly.

### Other access channels

Read permissions also apply to: GraphQL nested resolvers, aggregate reports, search APIs, WebSocket subscriptions, lookup logs, indexing pipelines, thumbnails, AI retrieval, and metadata endpoints. Each channel may require a distinct enforcement point, but all must follow **the same business policy**.

## 11. Caching, HTTP 304, and conditional reads

Caching can leak data even when the policy at the origin endpoint is completely correct.

**Scenario:** user A reads `doc_43` and the response is stored in a shared cache keyed only by `/documents/doc_43`. Later, user B requests the same URL and receives A's cached copy without going through authorization checks.

Controls:

- For private/sensitive data, consider `Cache-Control: private, no-store` according to data sensitivity and product requirements.
- If private content must be cached, design cache keys that include or guarantee isolation by **tenant, subject/permission group, resource, and any factor affecting the output**, paired with invalidation when permissions change.
- Do not rely solely on `Vary: Authorization` as a substitute for authorization; understand the exact behavior of the deployed proxy/CDN/cache.
- When receiving `If-None-Match` or `If-Modified-Since`, **check permissions before deciding `304 Not Modified`**. A 304 response can also disclose information about a resource's state if authorization is skipped.
- For `HEAD`, `Range`, or streaming requests, verify permissions just as for a normal read; metadata, total size, or file byte ranges are also information that must be protected.

Cached authorization decisions (`ALLOW`/`DENY` results) also require care. Memberships, ownership, ACLs, and visibility can change. TTLs, policy versioning, and revocation events must match the risk profile; for sensitive data, re-evaluation often needs to happen close to access time.

## 12. Typical vulnerabilities related to the read action

| Vulnerability | Symptom | Prevention |
|---|---|---|
| **BOLA/IDOR** | Changing `documentId` allows reading someone else's document | Check resource/owner/ACL properly on every request |
| **Cross-tenant access** | Acme admin retrieves a Beta document ID | Always verify membership and the resource's tenant |
| **Excessive data exposure** | API returns the whole entity, including secret columns | Explicit projection and field-level authorization |
| **Unfiltered list/search** | Results/counts include unauthorized records | Filter by permissions directly in queries, counts, and facets |
| **Broken nested authorization** | Child resolver loads attachments by global ID | Verify parent–child relationship and tenant, then check the action |
| **Bypass via download/export** | Detail page blocks access, but download link/CSV still works | Enforce permissions on all read paths and on generated files |
| **Cross-subject cache poisoning/leak** | User B receives user A's response | Partition or disable caching for sensitive private content |
| **Trusting client-sent role/owner** | `role=admin` in body unlocks read access | Source authorization attributes from trusted server stores |
| **Fail-open on missing data** | Policy service fails, yet API still returns a response | **Deny by default**, handle errors without disclosing data |
| **Existence leakage** | Error codes/messages/counts reveal a secret document exists | Consistent error contracts; restrict metadata/internal details |

### Risks from content and timing

Even when a user is permitted to read a document, not every use of that data is automatically permitted. For example, an export path may require a separate `export` permission, or reading personal data may require purpose/sensitivity restrictions under organizational policy. Having read access at time T also does not guarantee the permission remains valid at T+1 if membership was just revoked.

## 13. Auditing and managing read policies

Read actions occur at high frequency, so not every system needs detailed logs of every ordinary document view. However, sensitive data reads or denied accesses may require an audit trail.

Example audit record:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-f914",
  "actorId": "u17",
  "tenantId": "tenant_acme",
  "action": "document.read",
  "resourceType": "document",
  "resourceId": "doc_43",
  "effect": "DENY",
  "reasonCode": "PRIVATE_DOCUMENT",
  "policyVersion": "documents.v1"
}
~~~

Points to note:

- Logs serve **investigations into who attempted to read or did read which data**, and must not contain tokens, cookies, document contents, or unnecessary sensitive fields.
- Detailed `reasonCode` values should be protected internally; client responses can use generic messages.
- Set audit access controls and retention periods appropriate to operational and regulatory requirements.
- Version policies whenever `visibility` rules, roles, ACLs, or export actions change; run regression tests to avoid unintentionally granting broader access.

**Principle of least privilege** also applies to reads: grant read access only to the data needed for the job, for the right tenant, object, fields, and duration.

## 14. Hands-on testing for the read action

Prepare isolated test fixtures:

~~~text
tenant_acme
  u17: editor, active
  u18: viewer, active
  u19: admin, active
  doc_42: owner=u17, team
  doc_43: owner=u18, private

tenant_beta
  u20: admin, active
  doc_44: owner=u20, team
~~~

Test **both the pure policy function and the live endpoint**. Unit tests verify `canRead`/`decideDocumentRead`; integration tests verify that the API actually enforces the decision, queries the right tenant, and returns no out-of-scope data.

| Request | Expected Outcome | Deeper Verification |
|---|---|---|
| Unauthenticated read of `doc_42` | Deny | No data in response body |
| `u17` reads `doc_42` | Allow | Only permitted fields returned |
| `u17` reads `doc_43` | Deny | No private title/content/metadata leaked |
| `u18` reads `doc_43` | Allow | Owner permission in the right tenant |
| `u19` reads `doc_43` | Allow | Acme admin permitted by policy |
| `u19` reads `doc_44` | Deny | No cross-tenant access even for admin |
| `u17` suspended or membership revoked | Deny | Unexpired token does not grant permission |
| Request modifies `role`, `ownerId`, `visibility` in query/body | No privilege escalation | Server uses trusted attribute sources |
| `u17` calls list/search in Acme | Filtered by permission | `doc_43` absent from list, count, facet, snippet |
| `u17` requests batch [`doc_42`, `doc_43`] | Per batch contract | No data returned for `doc_43` |
| `u17` calls download/preview/export for `doc_43` | Deny | Secondary APIs do not bypass policy |
| `u18` reads through cache populated by `u19` | Based on `u18`'s permissions | Wrong-scope cached entry is not served |
| Policy missing attributes or unavailable | Do not grant read access | No `ALLOW` fallback |
| `If-None-Match` on an unauthorized document | Deny | Do not return 304 before checking permissions |

For batch requests, the system must clearly define two options: **fail the entire batch** if any object is unauthorized, or **return only the authorized objects**. Either way, do not allow metadata of blocked objects to leak into the result.

Unit test example in TypeScript/Jest:

~~~ts
const subject = { id: "u17", suspended: false };
const membership = {
  userId: "u17",
  tenantId: "tenant_acme",
  role: "editor" as const,
  active: true
};

const privateDocument = {
  id: "doc_43",
  tenantId: "tenant_acme",
  ownerId: "u18",
  visibility: "private" as const,
  deletedAt: null
};

expect(
  decideDocumentRead(subject, membership, privateDocument).effect
).toBe("DENY");

expect(
  decideDocumentRead(
    subject,
    membership,
    { ...privateDocument, id: "doc_42", ownerId: "u17" }
  ).effect
).toBe("ALLOW");
~~~

This test only verifies the standalone policy. Add real API tests with two login sessions, swapping `documentId` and `tenantId`, and inspecting responses, caches, exported files, logs, and query outputs.

## 15. Practice exercises

Keeping the policy from Section 3, determine `ALLOW` or `DENY`:

1. `u17` reads document `doc_42` belonging to Acme with `visibility=team`.
2. `u17` reads `doc_43` belonging to Acme with `visibility=private` owned by `u18`.
3. `u18` reads `doc_43`, which they own.
4. `u19` is an Acme admin, knows the ID `doc_44` belonging to Beta, and tries to download its PDF.
5. `u17` is allowed to read `doc_42`, but the search endpoint also returns the title and snippet of `doc_43` in the total results.
6. `u18` reads a private document via a signed URL issued while they still had permission; afterward, the permission is revoked, but the URL has not expired yet.
7. `u17` sends an API request with `If-None-Match` for `doc_43`; the server is about to return `304` without checking permissions.
8. The detail API checks permissions properly, but the export function still runs `SELECT * FROM documents` across the entire system.

**Answers and explanations:**

1. **`ALLOW`** — valid membership, team visibility within the tenant.
2. **`DENY`** — another user's private document.
3. **`ALLOW`** — valid owner within the same tenant.
4. **`DENY`** — an Acme admin has no permission to read or download Beta's documents.
5. **Policy violation** — the read action must govern list/search/snippet/count within the read scope.
6. **Risk of continued access** until the signed URL expires or is invalidated by the storage mechanism; appropriate TTL and revocation design are needed.
7. **Policy violation** — `304` must still check permissions and must not leak resource state.
8. **Severe policy violation** — exports require permission checks and per-record filtering, never unrestricted reads.

### Self-check questions

**Can a system rely solely on login status to allow `GET` requests?** No. The read action must be checked for the specific resource, tenant, owner, role, and context.

**Does permission to read a title automatically grant permission to download the content?** No. This depends on policy; metadata, preview, content, and export can be separate actions or field-level permissions.

**Why is filtering permissions after pagination problematic?** Because pagination, counts, and search results can be influenced by out-of-scope records; the system risks leaking information and returning incorrect results. Filter by permissions at the data layer or before the pagination step.

**Can an `ALLOW` result be cached forever?** No. Permissions and resource states can change; caching must consider scope, expiration, revocation, and data sensitivity.

**Key takeaway:** **The read action is the right to receive information**, encompassing content, data fields, metadata, lists, searches, downloads, exports, and data served through caches. Every read path must use **an authorization decision on the exact subject, resource, tenant, and context**, enforced on the server, disclosing only permitted information and denying by default when authorization cannot be verified.
