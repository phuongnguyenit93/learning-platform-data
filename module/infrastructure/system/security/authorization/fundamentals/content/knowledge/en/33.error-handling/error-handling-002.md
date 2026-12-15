# Do Not Disclose Resource Existence When Handling Authorization Errors

## Lesson Objectives

In the **Error handling** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, we learn how to design error responses so that unauthorized callers **cannot deduce whether a specific resource exists**. This is part of authorization based on **subject, action, resource, and context**, and is especially critical for object-level authorization and tenant isolation.

After this lesson, you will be able to:

- Explain why differing error responses can expose other people's invoices, profiles, orders, or accounts.
- Intentionally choose among **401**, **403**, and **404** when the caller is not permitted to observe a resource's existence.
- Structure server-side queries and authorization enforcement points to check permissions **before leaking information about the object**.
- Identify leak channels across error bodies, HTTP headers, response times, caches, listings, other APIs, and write operations.
- Design security tests covering existing-but-forbidden resources and genuinely nonexistent resources.

## 1. Why Is Resource Existence Also Information Worth Protecting?

Suppose a system exposes the endpoint:

```http
GET /tenants/tenant-a/invoices/INV-1002
Authorization: Bearer <access-token>
```

Alice is allowed to view her own invoice `INV-1001` but is not allowed to view Bob's invoice `INV-1002`. If the API returns:

- `404 Not Found` for an ID that does not exist in the system;
- `403 Forbidden` for `INV-1002` owned by Bob;

then Alice can probe multiple IDs and distinguish **which IDs actually exist**. Even without reading the invoice contents, Alice learns that a specific invoice, project, account, medical record, or order has been created.

This is a form of **information disclosure via response discrepancy** (*resource existence disclosure*), which frequently becomes a signal supporting **IDOR/BOLA** (Broken Object Level Authorization), object enumeration, and inferring others' activity.

For resources whose **existence must also remain confidential**, unauthorized callers must observe the same outward result in both cases:

1. The resource does not exist.
2. The resource exists, but the caller is not permitted to know about it.

Example public response for both:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: private, no-store

{"error":"NOT_FOUND","message":"Resource not found"}
```

Identical responses **do not replace permission checks**. The server must still authenticate the subject, check the action, tenant, and object-level permissions before returning data or performing mutations.

## 2. Choosing 401, 403, or 404 for the Right Context

| HTTP Status | General Meaning | When to Use in an Authorized API |
| --- | --- | --- |
| **401 Unauthorized** | Lacks valid authentication credentials for the protected resource | Not logged in, expired/invalid signature/invalid audience access token; the request can be re-authenticated |
| **403 Forbidden** | Authenticated, but lacks permission to perform the action | The caller **is allowed to know the resource exists**, yet cannot edit, delete, or use a specific feature |
| **404 Not Found** | The server did not find the resource, or intentionally does not disclose a forbidden resource | Resource is absent **or** hidden from the caller by policy |
| **200/204** | Operation accepted and processed successfully | Only after all applicable authorization conditions pass |

In HTTP, a server **may return 404 instead of 403** if it wants to hide the existence of a forbidden resource. This is a **policy choice**, not a rule to "turn every authorization error into 404."

Two examples show why a distinction is needed:

- **Bob's private profile:** Alice must not know whether the profile exists. `GET /profiles/bob-private` should return the same `404` as a nonexistent profile.
- **A public project Alice can view:** Alice can see the project but lacks edit permission. `PATCH /projects/public-42` may return `403` because the project's existence is already public; a `403` response helps the client understand it lacks edit permission.

For endpoints requiring authentication, **unauthenticated** requests typically receive `401` before accessing resource metadata; this must be consistent across IDs. If different IDs yield different error codes prior to authentication, the API has created an existence-probing channel. Authentication checks must be independent of whether an ID exists.

**Design principle:** explicitly determine **who is allowed to know a resource exists** before selecting error codes. Do not let a framework, ORM, or source code accidentally decide this policy for you.

## 3. Defining a Concealment Policy by Subject and Resource

Inputs to an authorization decision include:

| Component | Example | Conditions to Evaluate |
| --- | --- | --- |
| **Subject** | Alice in tenant A, or a service calling on Alice's behalf | Is the subject authenticated? Does it have valid membership and permissions? |
| **Action** | `invoice:read`, `invoice:update`, `invoice:export` | Which actions are permitted? |
| **Resource** | Invoice `INV-1002` in tenant A, owner Bob | Is the subject allowed to observe its existence, contents, and specific fields? |
| **Context** | Active tenant, invoice status, owner relationship, time | Do any business conditions or ABAC constraints apply? |

A realistic policy might specify:

1. Users outside the tenant: must not know resources belonging to that tenant exist → **404**.
2. Users inside the tenant without permission to view Bob's invoices: must not know Bob's private invoice exists → **404**.
3. Users granted read access, but lacking update permission: may know the invoice exists → **403** on update.
4. Administrators granted audit or support privileges: may receive more specific error details through a **controlled channel**, per policy and audit requirements.

**RBAC** determines permissions by role (e.g., `billing-admin`); **ABAC** evaluates tenant attributes, status, or department; **object-level authorization** determines permissions for each individual invoice. These mechanisms must all be enforced on the **actual target object**, not merely via route-level access checks.

### Decision Tree for Reading a Private Resource

```mermaid
flowchart TD
    A[Receive GET by resource ID] --> B{Valid credentials?}
    B -- No --> U[Consistent 401]
    B -- Yes --> C[Identify trusted subject and tenant]
    C --> D{Allowed to view resources in this scope?}
    D -- No --> N[Generic 404]
    D -- Yes --> E[Query scoped by tenant and object permissions]
    E --> F{Any viewable record found?}
    F -- No --> N
    F -- Yes --> G[200 with permitted fields]
```

The "allowed to view" scope can be determined by query filtering, a policy engine (PDP), membership, and ownership relationships. The critical part is revealing data only once the server-side **Policy Enforcement Point (PEP)** has confirmed authorization. A system lacking reliable information to make a decision must **deny by default** (*fail closed*).

## 4. Common Mistake: Fetching the Resource First and Then Leaking the Reason

The following pseudocode creates an oracle that lets users probe IDs:

```typescript
// DO NOT DO THIS: returns different error codes depending on existence.
const invoice = await db.invoices.findById(request.params.invoiceId);
if (!invoice) {
  return response.status(404).json({ error: "NOT_FOUND" });
}

if (invoice.tenantId !== currentUser.tenantId ||
    invoice.ownerId !== currentUser.id) {
  return response.status(403).json({ error: "INVOICE_ACCESS_DENIED" });
}
```

The caller knows the ID is valid because `403` only appears when a record exists. Returning `ownerId`, tenant name, username, or a message like "You are not the owner of this invoice" makes matters worse.

A better approach is to **filter directly in the query** by both tenant and object permissions. For reading invoices one owns:

```sql
SELECT id, amount, status
FROM invoices
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3;
```

If zero rows are returned, the handler does not need to distinguish among "ID does not exist," "belongs to another tenant," or "belongs to someone else." Simply return a generic `404`. The tenant and user parameters must come from the **authenticated and authorized context**, never trusting client-supplied headers or fields directly.

## 5. Secure API Implementation Example

The TypeScript example below illustrates an invoice-reading API with two permissions: `invoice:read:any` allows viewing any invoice in the tenant, and `invoice:read:own` only allows viewing invoices owned by the user. `requireAuthenticatedUser` is a middleware/library function that has validated the token (issuer, audience, signature, and expiration) and returns a trusted `userId`.

```typescript
type UserIdentity = { userId: string };
type Permission = "invoice:read:any" | "invoice:read:own";

function hiddenNotFound(res: HttpResponse) {
  return res.status(404)
    .set("Cache-Control", "private, no-store")
    .json({
      error: "NOT_FOUND",
      message: "Resource not found"
    });
}

async function getInvoice(req: HttpRequest, res: HttpResponse) {
  // Missing or invalid credentials -> 401; do not look up ID before this step.
  const user: UserIdentity = await requireAuthenticatedUser(req);
  const { tenantId, invoiceId } = req.params;

  // Verify membership from an authoritative source.
  const membership = await memberships.findActive(user.userId, tenantId);
  if (!membership) return hiddenNotFound(res);

  const permissions: ReadonlySet<Permission> = membership.permissions;
  const canReadAny = permissions.has("invoice:read:any");
  const canReadOwn = permissions.has("invoice:read:own");
  if (!canReadAny && !canReadOwn) return hiddenNotFound(res);

  // Filter by tenant AND permission scope directly at the query layer.
  const invoice = await db.oneOrNone(
    `SELECT id, amount, status
     FROM invoices
     WHERE id = $1 AND tenant_id = $2
       AND ($3::boolean OR ($4::boolean AND owner_id = $5))`,
    [invoiceId, tenantId, canReadAny, canReadOwn, user.userId]
  );

  // Indistinguishable between an absent ID and an existing but concealed ID.
  if (!invoice) return hiddenNotFound(res);

  return res.status(200)
    .set("Cache-Control", "private, no-store")
    .json({
      id: invoice.id,
      amount: invoice.amount,
      status: invoice.status
    });
}
```

Key points:

- **Authentication first:** endpoints requiring login do not validate tokens based on whether a record exists.
- **Trusted tenant membership:** a client passing `tenantId` in the URL does not mean the user is a member of that tenant.
- **Authorization coupled with the query:** uniform empty result for nonexistent, wrong tenant, or wrong owner.
- **Field-level control:** select and return only the fields permitted for display.
- **Uniform response:** identical status/body and cache policy for concealed cases.

The example above uses the user's direct permissions. In a multi-service architecture, the service owning the data must also verify the **caller workload**, the service token's audience, action scopes, and the **on-behalf-of** context before allowing reads. Never allow a service to use system-level privileges to bypass the permissions of the user it is serving.

**Limitation:** "same 404 code and same body" does not by itself guard against all inference channels. Latency, caches, behavior of other APIs, or inconsistently filtered data can still expose existence.

## 6. Disclosure Channels to Control

### 6.1. Error Body and HTTP Headers

Two cases that both return `404` but have different payloads still constitute a leak:

```json
{"error":"RESOURCE_MISSING"}
{"error":"RESOURCE_FORBIDDEN","resourceType":"invoice"}
```

Unify the public body, HTTP status, error structure, and relevant headers for cases **designated to be concealed**. Avoid placing `ownerId`, `tenantId`, internal state, or actual record IDs in the body.

Inspect headers that might unintentionally differ: `Content-Length`, `ETag`, `Last-Modified`, `Location`, `Allow`, `WWW-Authenticate`, and cache headers. Not every header must appear on every status—for example, `WWW-Authenticate` belongs to the `401` path—what matters is that **the same concealed error category** carries no hidden distinguishing signals.

### 6.2. Response Timing

If a nonexistent ID returns `404` in 5 ms, while an existing-but-forbidden ID runs several extra steps before returning `404` in 200 ms, an attacker can take repeated measurements to infer existence.

Reasonable mitigations include unifying execution flows where possible, using permission-scoped queries, avoiding calls to secondary services only when an object exists, and measuring latency across multiple samples under appropriate conditions. **It is impossible to guarantee every request takes the exact same time**, and fixed sleeps should not be inserted as a primary security control.

### 6.3. Caches and CDNs

`404` is a response type that may be cached in some configurations. If a shared cache does not differentiate by user/tenant, a response or metadata could be served out of scope.

For APIs handling private data and user/tenant-dependent authorization decisions, use an appropriate cache policy such as `Cache-Control: private, no-store`, and configure CDNs not to inadvertently cache personalized responses. If controlled caching is used, the cache key must properly scope by user/tenant/policy, and permission changes and data invalidation must be handled.

### 6.4. Related HTTP Methods and APIs

Do not check only `GET`:

| Surface | Leak Example | What to Ensure |
| --- | --- | --- |
| `HEAD` | Different headers between existing-forbidden ID and nonexistent ID | Concealment rules aligned with `GET` |
| `PATCH` / `PUT` / `DELETE` | "No permission to edit existing record" vs. "Not found" | Consistent response policy; check permissions before modifying data |
| Search or list APIs | `totalCount` includes invoices the user lacks permission to view | Filter permissions before computing counts, pagination, and returning lists |
| Bulk/export APIs | Returns IDs individually marked "exists but forbidden" | Do not disclose individual IDs outside permitted scope |
| GraphQL | `errors[].extensions.code` distinguishes forbidden vs. not found | Normalize errors and data per API policy |
| gRPC | `PERMISSION_DENIED` when existing, `NOT_FOUND` when absent | Choose consistent status if existence must be hidden |
| WebSocket / message consumer | Ack/Nack or events reveal record existence | Apply equivalent policy at every entry point |

For write operations, never "conceal with 404" **after modifying data**. Ensure authorization conditions are checked inside the transaction or conditional update—for example, `UPDATE ... WHERE id = ? AND tenant_id = ? AND owner_id = ? RETURNING id`—to prevent race conditions between check and operation.

### 6.5. Inconsistency Across Endpoints

`GET /invoices/INV-1002` might properly return `404`, yet `GET /invoices?search=INV-1002` returns a count of 1, or `GET /users/bob/invoices` lists the corresponding ID. A system that only protects one endpoint remains vulnerable to leaks through the remaining endpoints.

Resource-existence visibility policies should be enforced consistently across REST, GraphQL, exports, search, reports, caches, background jobs, and admin interfaces. Public data or validly authorized aggregate data needs its own explicit rules.

## 7. Designing Logs, Audits, and Operational Supportability

Users receive a generic response, while operators need sufficient data to diagnose the cause:

```text
Public response:
  404 {"error":"NOT_FOUND","message":"Resource not found"}

Restricted audit event:
  action=invoice:read
  decision=DENY
  reason=OBJECT_PERMISSION_DENIED
  actor=user-17
  tenant=tenant-a
  resource_ref=INV-1002
  correlation_id=req-7f2
  policy_version=2026-11
```

Audit details belong strictly to **access-controlled trusted channels**. Do not expose internal `reason` values in public errors; do not log access tokens, secrets, or sensitive resource contents unnecessarily. Use reference IDs, restrict log read access, and enforce retention policies and data masking according to security requirements.

When the policy or membership verification service is unavailable, do not default to permitting access. The API can return an appropriate service error (`5xx`) and record the authorization-check failure in internal logs. Returning the same `404` for every operational failure can mask outages and prevent clients from handling them properly.

## 8. Test Matrix for Detecting Existence Leaks

Prepare the test invoices:

- `INV-A`: exists in tenant A, owned by Alice.
- `INV-B`: exists in tenant A, owned by Bob and not shared with Alice.
- `INV-C`: exists in tenant B, not belonging to tenant A.
- `INV-NONE`: nonexistent ID.

| Scenario | Expected Result When Tested as Alice |
| --- | --- |
| Alice requests `INV-A` in tenant A | `200`, permitted fields only |
| Alice requests `INV-B` in tenant A | Generic `404` if Bob does not allow viewing its existence |
| Alice requests `INV-C` from tenant A's context | Generic `404` |
| Alice requests `INV-NONE` in tenant A | `404` with the same public body and headers as the two concealed cases |
| Alice tries `HEAD` with the same IDs | No headers/status revealing concealed IDs |
| Alice searches or lists invoices | Returns only permitted objects; count excludes forbidden objects |
| Alice tries export/bulk with `INV-B` and `INV-NONE` | No per-ID errors distinguishing the two cases |
| Request without token or with invalid token | Consistent `401`, independent of ID |
| Bob grants read permission on `INV-B` | `200` once all valid conditions are met |
| Alice has read permission on a public project but lacks edit permission | `403` may be valid for edit operations if existence is public information |
| Policy service fails or cannot verify permissions | No data returned; incident recorded for investigation |

### Integration Test Example (Pseudocode)

```typescript
const hiddenTargets = [
  "INV-B",     // Real, different owner
  "INV-C",     // Real, different tenant
  "INV-NONE"   // Nonexistent
];

const responses = [];
for (const invoiceId of hiddenTargets) {
  responses.push(await apiAsAlice.get(
    `/tenants/tenant-a/invoices/${invoiceId}`
  ));
}

for (const response of responses) {
  expect(response.status).toBe(404);
  expect(response.body).toEqual({
    error: "NOT_FOUND",
    message: "Resource not found"
  });
  expect(response.headers["cache-control"])
    .toBe("private, no-store");
}

// Compare relevant headers, HEAD endpoints, search, and export
// in separate tests. Measure latency across multiple samples if within threat model.
```

When testing timing, measure repeatedly in the same environment to identify **systematic differences** rather than drawing conclusions from a single measurement due to network noise and system load. Focus on points that allow unauthorized callers to deduce internal state.

## 9. Limitations and Complementary Controls

**Concealing existence** is one part of authorization and cannot guarantee hiding every fact if the system exposes metadata elsewhere. For example, IDs appearing in public URLs, email notifications sent to multiple people, or public statistics can reveal existence via another channel. Clearly identify which data is truly confidential and which surfaces require concealment.

Complementary measures include:

- **Unpredictable IDs**, rate limiting, and enumeration monitoring to reduce brute-force probing; these **do not replace** per-object permission checks.
- **Tenant and object constraints** in all queries, especially data exports, pagination, counts, and background jobs.
- **Least privilege and timely permission updates:** do not rely indefinitely on cached permissions when membership is revoked.
- **Consistent error messages** per disclosure policy; detailed diagnostics go only to access-restricted audits.
- **Multi-path verification:** REST, GraphQL, gRPC, internal tools, and admin APIs sharing the same data.

## 10. Practical Exercise

A recruitment tracking system has an API `GET /applications/{id}`. Recruiters may only view applications for positions they manage. Currently, the API returns `404` for nonexistent IDs and `403` for applications in other positions, while searching `/applications?query={id}` returns `total=1` when matching a real ID.

Redesign it following these steps:

1. Identify the subject, action, resource, context, and the required level of protection for application existence.
2. Specify when to return `401`, `403`, and `404` for the endpoint.
3. Propose query filtering conditions by recruiter, position, and tenant before counting results.
4. Point out data in the body/headers/search/latency that could cause leaks.
5. Design test cases comparing existing-but-forbidden IDs against genuinely nonexistent IDs.

**Key Takeaway:** When a caller is not authorized to **know** a resource exists, both **nonexistent** and **existing-but-concealed** cases must be handled uniformly across all observable surfaces. Security comes from **correct server-side authorization by subject–action–resource–context**, tenant/object-scoped data filtering, intentional error responses, and testing for side-channel leaks.
