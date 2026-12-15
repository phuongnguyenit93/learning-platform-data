# Encoding Does Not Replace Authorization: Keeping Data, Syntax, and Access Rights Separate

## Learning Objectives

After this lesson, learners can:

1. Explain **encoding/escaping**, **serialization**, **parameterization**, **authentication**, and **authorization**, and why they solve different security questions.
2. Demonstrate how a value properly encoded in HTML, JavaScript, URL, JSON, or SQL can still **leak data or perform unauthorized actions**.
3. Distinguish **BOLA/IDOR**, **broken function-level authorization**, **broken object property-level authorization**, and **mass assignment** from injection vulnerabilities.
4. Design a pipeline: **receive input → parse/validate → authenticate → authorize → invoke safe sink → encode output contextually**.
5. Enforce **tenant/object/field/action authorization** before reading, modifying, exporting, or displaying data; never treat a valid, escaped, or signed ID as access permission.
6. Combine **SQL parameter binding** with tenant/owner query conditions and database privileges/RLS where appropriate.
7. Identify mistakes when using JSON encoders, HTML escaping, URL encoding, Base64, signatures, CSP, or sanitizers as an access control mechanism.
8. Protect less obvious paths such as GraphQL nested fields, caches, background jobs, CSV exports, object storage, WebSockets, template rendering, and second-order processing.
9. Build tests for **both encoding correctness and authorization decisions**, including negative cases between tenant A and tenant B.
10. Review system designs along two independent boundaries: **data-versus-syntax** and **principal-versus-resource/action**.

## 1. Core Message: Two Questions, Two Control Types

**Output encoding** ensures a value is represented as **data in a target context**, such as HTML text, HTML attribute, JavaScript literal, URL component, or CSS value.

**Authorization** determines **which principal** (user, service, or workload) **is allowed to perform which action on which resource, and within what scope**.

These two questions do not replace each other:

- Encoding asks: *Will this value be interpreted by the target parser as a command, markup, or expression?*
- Authorization asks: *Does the caller have permission to view, modify, send, or execute an action involving this value/resource?*

For example, a perfectly escaped HTML snippet can still contain **someone else's account balance**. A SQL query with placeholders and zero SQL injection can still read **every order of every tenant** if an authorization condition is missing.

Conversely, a principal **authorized** to view a comment can still suffer **XSS** if the comment content is inserted into `innerHTML` without proper HTML context handling.

> Guiding principle: **Being allowed access does not mean being allowed to interpret data as syntax; safely encoded data does not mean access is allowed.**

## 2. Input/Output Relationship: Looking at the Entire Data Path

```mermaid
flowchart TD
    A["Client/API/queue/file"] --> B["Parse, type & size validation"]
    B --> C["Authenticated principal"]
    C --> D{"Authorize action + tenant + object + field"}
    D -- "Deny" --> X["Do not read/modify/return data"]
    D -- "Allow" --> E["Data access with verified scope"]
    E --> F["Bounded domain result / DTO"]
    F --> G{"Output sink"}
    G --> H["HTML text → encode or textContent"]
    G --> I["JSON → serializer and content-type"]
    G --> J["URL → URL policy + component encoding"]
    G --> K["SQL → parameter binding"]
    G --> L["CSV/log/queue → sink-specific protections"]
```

In a system, permissions may need to be checked **before or at each data access/side effect**. Some field-level decisions can only be made after the specific object is known, but sensitive fields must be kept out of responses/logs/caches when unauthorized.

The pipeline above does not mean "authorize once and be done." When data or action changes, it may be necessary to **re-authorize** in domain methods, repositories, nested resolvers, or workers consuming jobs.

**Keep encoding as close to the sink as possible**, because only then do you know the exact grammar that will interpret the value. **Keep authorization as close to the resource/action as possible**, because only then are identity, ownership, and scope available to decide permissions.

## 3. Authentication, Authorization, Validation, Encoding: Comparison Table

| Control | Primary question | Example | What does it not prove? |
| --- | --- | --- | --- |
| **Authentication** | Who is the caller? | Verified session/JWT | Permission to read another order |
| **Authorization** | What can be done to which resource? | `orders.read` on an order in tenant A | Output will not cause XSS |
| **Input validation** | Does data match schema/type/range? | ID matches `ord_*`, limit 1–100 | ID is owned by the caller |
| **Canonicalization** | Do two representations have the same meaning? | Normalize URL/path/Unicode per contract | Resource is authorized for access |
| **Encoding/escaping** | Does data stay data at the sink? | HTML text encoding, JS-safe JSON | Data is non-sensitive or allowed to be viewed |
| **Parameterization** | Are values separated from query syntax? | SQL `WHERE id = $1` | Query includes a tenant filter |
| **Sanitization** | Which subset of rich content is permitted? | Policy-based HTML sanitizer | Viewer is authorized to see content |
| **Integrity/signature** | Were bytes/claims altered, by which issuer? | HMAC/JWS | Permission is still valid for the current resource/action |
| **CSP/Trusted Types** | Restricts script/DOM sinks in the browser | CSP script policy | Server does not leak cross-tenant PII |
| **Least privilege** | Does the process/role have minimal permissions? | DB role only reads approved views | Every request of the role is authorized for every record |

**Similar-sounding names do not imply similar effects.** "Escape string," "sanitize," "validate," and "authenticate" must not be used interchangeably in code reviews or architecture documents.

## 4. Two Trust Boundaries to Protect Independently

We can model two axes:

```text
Axis A — Language/syntax:
  Untrusted value
     → context-appropriate parser / serializer / encoder
     → data, does not become HTML/JS/SQL/OS command syntax

Axis B — Access rights:
  Authenticated principal
     → action + resource + tenant + field policy
     → allow / deny data access or side effect
```

When only one axis is protected:

| | Correct encoding | Incorrect encoding |
| --- | --- | --- |
| **Correct authorization** | Desired outcome when other required layers are present | Possible XSS/SQLi/command injection even if user is authorized to view data |
| **Incorrect authorization** | Unauthorized data exposure/modification possible even if payload cannot become commands | Simultaneous injection and broken access control possible |

For certain sinks, authorization also requires **capability control**. For example, just because a user is allowed to configure a webhook URL does not mean the backend is allowed to send HTTP requests to any host; that is an authorization/policy problem for **network destination**, not merely percent-encoding.

## 5. Example 1: Parameterized SQL Query Still Vulnerable to IDOR/BOLA

A service receives an order ID:

```http
GET /api/orders/ord_501
Authorization: Bearer [token]
```

Query code:

```javascript
// INSUFFICIENT: SQL injection is prevented, but object authorization is missing.
async function getOrder(db, orderId) {
  const result = await db.query(
    "SELECT id, tenant_id, total_cents FROM sales.orders WHERE id = $1",
    [orderId]
  );
  return result.rows[0] ?? null;
}
```

`$1` prevents `orderId` from altering SQL grammar. **However**, if tenant A learns tenant B's `ord_501`, the query still returns the record because it only checks ID.

This is an example of **BOLA (Broken Object Level Authorization)**; on APIs passing object IDs, it commonly appears under the name **IDOR (Insecure Direct Object Reference)**.

### Fix with tenant scope and object permissions

```javascript
async function getAuthorizedOrder(db, principal, orderId) {
  if (!principal?.tenantId ||
      !principal.permissions?.includes("orders.read")) {
    throw new Error("Forbidden");
  }

  const result = await db.query(
    `SELECT id, tenant_id, total_cents, status
      FROM sales.orders
      WHERE id = $1 AND tenant_id = $2`,
    [orderId, principal.tenantId]
  );

  return result.rows[0] ?? null;
}
```

This is a **tenant-scoped query** pattern, though not the complete policy for every domain. If the same tenant has multiple projects/orders with different owners, **proper object/action checks** by ownership, team, or ACL are still needed.

**Notes:**

- `principal.tenantId` must come from an authenticated and authorized identity/context, **not `req.query.tenantId`**.
- `orders.read` is just an illustrative role/scope; the service must resolve scope per actual resource/context.
- Returning `null` for unauthorized objects can limit enumeration by design, but response semantics must be consistent and not leak via timings/error details.
- Database roles/RLS are defense-in-depth; they do not replace business policy.

## 6. Why Does `encodeURIComponent(orderId)` Not Grant Authorization?

A frontend might construct a syntactically safe URL:

```javascript
const encodedId = encodeURIComponent(orderId);
const response = await fetch("/api/orders/" + encodedId);
```

`encodeURIComponent` helps represent the ID inside **a URL component** without accidentally creating path/query delimiters. It does not verify:

- Whether the ID exists.
- Which tenant/user owns the ID.
- Whether the caller is permitted to perform `GET` or `PATCH` on that ID.
- Whether the endpoint returns overly sensitive fields.
- Whether the backend scopes the query on the record.

Even an unpredictable random UUID or a Base64-encoded ID **is not a general replacement for object-level authorization**. Unpredictability can reduce guessing, but IDs can still leak through logs, URLs, referrers, emails, or shared links.

### Where controls belong

```text
Client:
  encodeURIComponent(orderId) to construct a valid URL

Server:
  parse/validate route parameter
  authenticate principal
  authorize read/update/delete on orderId
  query within authorized scope
  encode output for HTML/JSON/CSV sink
```

Protecting **URL syntax** on the client does not make a **resource** belong to the client.

## 7. Example 2: Proper HTML Escaping Yet Sensitive Data Still Leaks

Suppose the backend generates a customer details panel:

```html
<div class="customer">
  <span id="customer-email">ESCAPED_EMAIL</span>
</div>
```

Even if `ESCAPED_EMAIL` is properly HTML-text-encoded, the browser still displays the **email address**. If the viewer lacks permission to access that information, this is a **data exposure/field-level authorization failure**, not XSS.

Flawed server pattern:

```javascript
// INSUFFICIENT: formatter escapes HTML safely, but field-level auth is skipped.
const dto = {
  displayName: customer.displayName,
  email: customer.privateEmail,
};
return renderEscapedHtml(dto);
```

Correct data-access pattern:

```javascript
const dto = {
  displayName: customer.displayName,
  ...(await authz.can(
    principal, "customer.email.read", customer.id
  ) ? { email: customer.privateEmail } : {}),
};

return renderHtmlWithContextualEscaping(dto);
```

`authz.can` and `renderHtmlWithContextualEscaping` are illustrative interfaces, not built-in APIs. For many sensitive fields, it is better **not to load the field** from the repository at all if the caller lacks permission, rather than loading everything and stripping it in the presentation layer.

**Two things must both hold:**

1. The viewer is authorized to see the email.
2. When rendered, the email is context-appropriate text/attribute, not HTML source.

Encoding only solves item (2).

## 8. Authentication Does Not Imply Authorization

An API with only middleware:

```javascript
app.get("/api/customers/:id", requireLogin, handler);
```

only proves the request was sent by **an authenticated principal**. It does not prove that principal has permissions on `:id` or the returned fields.

Questions to establish:

- Which tenant does the principal belong to?
- For the specific resource, is the principal an owner, member, admin, or external guest?
- Is the action read, update, delete, export, invite, or share?
- Are there specific project/organization/record/field scope requirements?
- Is the current role still active or has it been revoked?
- Does a service-to-service caller have broader privileges than the end user?

**Authorization = decision based on principal + action + resource + context.** A properly signed token can be sent in requests with someone else's ID; an identity-authenticating token does not automatically grant permissions on every ID.

RBAC, ABAC, or ReBAC models can be used depending on the domain. The essence of protection remains **checking permissions on the actual object and action**, not relying on the encoding of the identifier.

## 9. Object-Level, Function-Level, and Property-Level Authorization

Three risk categories requiring independent review:

| Type | Scenario | Checkpoint |
| --- | --- | --- |
| **Object-level (BOLA/IDOR)** | User A reads B's order via `GET /orders/:id` | Repository/domain query has object/tenant scope |
| **Function-level (BFLA)** | Regular user calls admin endpoint `POST /accounts/:id/disable` | Service authorizes `accounts.disable` action |
| **Object property-level** | User views an allowed profile, but API returns `salary` or `privateEmail` | Field/column visibility policy |
| **Mass assignment** | User sends `isAdmin=true` and backend updates entire model | Updateable-fields allowlist and action policy |

For example, an API can be completely immune to SQL injection and XSS yet still fail on all three:

```text
GET /orders/other-tenant-id       -> object-level broken
POST /admin/export                -> function-level broken
GET /customers/own-id             -> privateEmail leaked
PATCH /profile                    -> isAdmin mass assignment
```

**Do not merely check "is the user logged in?" once at the gateway**. Permission decisions on each record/field/action must continue at the layer with sufficient domain data.

## 10. Output Encoding Is Not Data Minimization

A JSON response can be **well-formed JSON**, syntactically safe:

```json
{
  "id": "cust-101",
  "name": "Minh",
  "privateEmail": "private@example.test",
  "internalRiskScore": 87
}
```

But if the client is only authorized to view `id`/`name`, serializing `privateEmail` and `internalRiskScore` as well is an **excessive data exposure** bug.

Protection steps:

1. Select allowed fields **right at the query/DTO mapper**.
2. Check permissions on nested objects; not just the root object.
3. Do not use `SELECT *` or `serialize(entireEntity)` when the API only needs a few fields.
4. Review introspection/debug APIs, exports, logs, and error objects.
5. Do not let the frontend "hide with CSS" sensitive fields already sent by the backend.
6. Set cache keys and response headers to the proper user/tenant scope.
7. Check fields that could be inferred via counts/aggregates/search filters.

**A properly JSON-escaped field is still data sent to the client.** If permissions do not allow it, do not send it.

## 11. URL Encoding, Authorization, and SSRF: Three Separate Layers

A user authorized to create a webhook URL might submit:

```json
{
  "callbackUrl": "https://partner.example.test/hook"
}
```

Three decisions are needed here:

- **Value/schema:** Does the URL have valid type, length, scheme, and canonical form?
- **Authorization:** Does the user have permission to manage webhooks for this project/tenant?
- **Destination policy/SSRF:** Is the backend allowed to send requests to this host, IP, port, DNS endpoint, and redirect target?

Code like the following is insufficient:

```javascript
// INSUFFICIENT: encodeURIComponent is not an SSRF or authz policy.
const destination = encodeURIComponent(req.body.callbackUrl);
await sendWebhook(destination);
```

`encodeURIComponent` produces a **URL component representation**; passing an entire URL through it can even render it unusable as a complete URL. For server-side HTTP requests, use a URL parser, scheme/origin/host/IP policy, DNS/redirect handling, egress restrictions, and appropriate principal/project authorization.

**Do not confuse feature authorization ("allowed to create webhook") with network capability authorization ("allowed to call any internal IP").** Both must be controlled.

## 12. SQL Prepared Statement Does Not Mean the SQL Query Follows Policy

A prepared statement can easily have the wrong scope:

```sql
-- Syntactically safe against injection; wrong if caller may only view one tenant.
SELECT id, tenant_id, total_cents
FROM sales.orders
WHERE status = $1;
```

Parameter `$1` is safely bound, yet the query does not constrain `tenant_id`. Hence **results can still span multiple tenants**.

Improved approach:

```sql
SELECT id, tenant_id, total_cents
FROM sales.orders
WHERE status = $1
  AND tenant_id = $2
ORDER BY id DESC
LIMIT $3;
```

`$2` is the verified tenant from the authenticated context; `$3` is a page size within a server-enforced range. For permissions more granular than tenant-level, add ownership/ACL predicates or enforce via repository/domain access policy.

In multi-endpoint environments, PostgreSQL RLS or database views/roles can serve as defense-in-depth, though you must test semantics of **role, table owner, `BYPASSRLS`, view owner/invoker, pool session context**, and SQL injection pathways.

**Parameterization controls SQL grammar; RLS/ACL controls the dataset; API authorization controls the business action.** A system often needs all three.

## 13. GraphQL: Valid Queries and Safe JSON Responses Can Still Leak Data

GraphQL often allows fetching nested relationships:

```graphql
query OrderDetails($id: ID!) {
  order(id: $id) {
    id
    status
    customer {
      displayName
      privateEmail
    }
  }
}
```

The GraphQL parser can validate the query against the schema. Resolvers can return syntactically valid JSON and the serializer escapes characters properly. Yet those **do not prove** the caller is allowed to see:

- an `order` belonging to another tenant;
- a `customer` linked to the order that has a separate privacy policy;
- `privateEmail` as a sensitive field;
- data of a nested entity returned out of scope by DataLoader/cache.

Design approach:

```typescript
const resolvers = {
  Query: {
    order: async (_root, args, ctx) => {
      const principal = requirePrincipal(ctx);
      return ctx.repos.orders.findReadableById(
        principal, args.id
      );
    },
  },
  Customer: {
    privateEmail: async (customer, _args, ctx) => {
      if (!await ctx.authz.can(
        ctx.principal, "customers.email.read", customer.id
      )) {
        // Nullability/error semantics are determined by the GraphQL schema.
        return null;
      }
      return customer.privateEmail;
    },
  },
};
```

`findReadableById` and `ctx.authz.can` are illustrative APIs to implement. A child resolver must not assume **an authorized root** suffices for every field.

**Query complexity guards** address resource exhaustion and should be used when the schema permits nested lists/expensive fields; they **do not solve BOLA or field-level data leaks**.

## 14. Mass Assignment: Encoded Input Can Still Modify the Wrong Properties

An API receives:

```json
{
  "displayName": "Minh",
  "isAdmin": true
}
```

There is no quote breakout or special SQL syntax. `JSON.parse` parses it completely validly. If the code does:

```javascript
// UNSAFE: raw body is assigned onto the domain model.
Object.assign(account, req.body);
await account.save();
```

then `isAdmin` can be updated even though the user is only permitted to change their name.

This is **mass assignment/over-posting**, not a bug solved by HTML, JavaScript, or JSON encoding.

Right approach:

```javascript
function parseProfilePatch(input) {
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Invalid body type");
  }

  const keys = Object.keys(input);
  if (keys.some((key) => key !== "displayName") ||
      !Object.hasOwn(input, "displayName") ||
      typeof input.displayName !== "string" ||
      input.displayName.length > 80) {
    throw new TypeError("Disallowed field");
  }

  return { displayName: input.displayName };
}

async function updateOwnProfile(repo, principal, accountId, body) {
  const patch = parseProfilePatch(body);
  await repo.requirePermission(
    principal, "profile.update", accountId
  );
  return repo.updateAuthorizedFields(principal, accountId, patch);
}
```

In a real application, add Unicode/length rules and empty/whitespace handling per the business contract. The key point is **field allowlist + object/action authorization + scoped update**, rather than relying on JSON encoding/decoding.

## 15. Tenant Isolation: A Well-Formatted ID Is Not a Pass

An API may validate an ID:

```javascript
const ORDER_ID = /^ord_[A-Za-z0-9_-]{1,40}$/;

function validateOrderId(value) {
  if (typeof value !== "string" || !ORDER_ID.test(value)) {
    throw new TypeError("Invalid order ID format");
  }
  return value;
}
```

This is **validation**, not **authorization**. The exact same regex accepts IDs from both tenant A and B.

A multi-tenant service needs a clear model:

```text
Authenticated principal
  -> verify tenant memberships/scopes
  -> resolve target resource
  -> authorize principal + action + resource
  -> fetch/update in tenant-scoped repository
  -> field-level projection
  -> output encoding at sink
```

If a user has access to multiple tenants, the **active tenant** must be selected/authorized from a trusted context, rather than simply accepting any `tenantId` value sent by the client.

All access paths such as **detail, list, search, count, export, audit, attachments, and background jobs** must apply a consistent policy. A secure detail endpoint is insufficient if the export endpoint omits tenant filtering.

## 16. Authorization at Service and Database Layers: Which Layer Does What?

A service layer may hold permissions:

```text
Controller:
  Parse input, authenticate, validate

Application/domain service:
  Authorize action + object
  Determine allowed fields

Repository/database:
  Enforce tenant/owner scoped predicates
  Parameterize values
  Use least-privileged role / RLS as configured

Presenter:
  Construct allowed DTO
  Encode/serialize for sink
```

Benefits of **defense in depth**:

- If the controller forgets a permission check, the service/repository can still deny access.
- If a repository method is reused in a background worker, it still enforces the scoped contract.
- Database RLS/roles narrow blast radius when a query omits a predicate, provided policies are properly configured and applied to the role.
- DTO projection avoids accidentally serializing ORM entities with undisclosed fields.

**Simply adding an RLS policy does not exempt you from all authorization checks.** RLS can control row scope, but it does not automatically define every business action (such as "approve payment" or "change owner") or field-level policy.

Conversely, frontend-only authorization **has no value as a security boundary** if the server accepts direct API requests.

## 17. Signatures, HMAC, and Tokens: Integrity Does Not Replace Current Permissions

A signed token may carry information:

```json
{
  "sub": "user-21",
  "tenant": "tenant-a",
  "scope": ["orders.read"],
  "exp": 1893456000
}
```

If the token has been verified for valid signature, algorithm, issuer, audience, expiry, and relevant conditions, the server can trust that **the issuer attested to the claims at issuance time** within the contract scope.

Yet you must still ask:

- Does `orders.read` permit **this specific order**?
- Is the principal still a member of the tenant?
- Has the resource changed owner/been revoked/been deleted?
- Does the requested action match the token's scope and purpose?
- Could the token be replayed in another context?
- Does policy require looking up current permissions rather than trusting claims until expiry?

**A valid signature does not prove a claim suffices to authorize every resource.** For policies that change over time, use short TTLs, revocation, permission checks, or appropriate policy lookups.

### Signed URLs are an exception to understand properly

A **signed URL** can be intentionally designed as a **capability token**: whoever holds the URL can perform a very specific action within signed constraints. In this case, verifying the signature **is part of the authorization mechanism**, not just "encoding."

However, a signed URL must properly bind **resource, method/action, expiry, scope, audience, and relevant restrictions**; the token needs sufficient entropy, must be transmitted over TLS, and requires revocation/anti-replay policies when the business requires it.

**Percent-encoding or Base64 of a URL does not by itself create a secure capability.** Only the signature/secret, verification logic, and clearly designed permission policy create an authorization mechanism.

## 18. Base64, Hashing, and Encryption Do Not Create Permissions

Common mistakes:

```text
GET /api/reports/base64(reportId)
GET /files/hashOfFilename
GET /download/encryptedObjectId
```

Whether an ID is Base64-encoded, hashed, or encrypted does not prove the caller has permission to access the corresponding resource.

Distinguish:

- **Encoding (Base64, percent encoding):** changes data representation for transmission/storage.
- **Hashing:** maps input to an algorithmically derived digest, which can support integrity/lookup when properly designed; it is not access permission itself.
- **Encryption:** can protect confidentiality of bytes depending on key/mode/protocol; it does not verify permission to use an object after decryption.
- **Authorization:** policy regarding who is allowed to do what with the current resource.

An unpredictable ID can limit enumeration in some use cases. However, **you should not rely solely on the secrecy of an object identifier** unless the system has deliberately designed it as a **capability** with necessary constraints like a signed URL.

## 19. Caching: Properly Encoded Output Can Still Serve the Wrong Tenant

Suppose the application caches responses:

```javascript
// UNSAFE if response depends on principal/tenant.
const cacheKey = "order:" + orderId;
const cached = await cache.get(cacheKey);
if (cached) return cached;

const dto = await fetchAndEncodeOrder(orderId, principal);
await cache.set(cacheKey, dto);
return dto;
```

The response may be valid JSON and all HTML fields properly escaped. Yet if the cache key lacks **authorization scope**, tenant B can be served tenant A's entry.

**Cache safety concepts**:

1. Only cache results within the scope permitted by policy.
2. Include **tenant/principal/permission scope** in the cache key if the response depends on those factors.
3. Check authorization **before using a cached result**, per policy architecture.
4. Implement invalidation when permissions/resource state change.
5. Do not reuse ORM entities/GraphQL DataLoaders cross-request when sensitive scopes apply.
6. Consider HTTP cache headers `private`/`no-store` and CDN/Vary behavior for private content.
7. Do not treat "already encoded" as "safe for public caching."

**Note:** Simply adding tenant ID to the cache key is also insufficient if there are per-user field-level and object-level permissions within a single tenant.

## 20. Background Jobs: Authorization Across Time Boundaries

A user triggers an export:

```json
{
  "jobType": "orders.export",
  "tenantId": "tenant-a",
  "format": "csv",
  "statuses": ["paid"]
}
```

The gateway may authenticate the user when creating the job. Yet when the worker processes it minutes or hours later:

- The user's permissions may have been revoked.
- The job payload could be tampered with or replayed.
- The worker runs under a **highly privileged service account**.
- The dataset may have changed owner/tenant.
- Output could be sent to an out-of-scope email or object storage location.
- The CSV file may require dedicated **formula injection mitigations**.

An appropriate design stores **requester identity, authorized tenant/resource scope, action, expiry, policy version, and audit context** as part of the job contract. The worker must verify the job's origin and **re-authorize under current policy when required by business rules**, never treating raw `tenantId` as authority.

**Crucial point:** The worker must query via a scoped repository or a bounded job-specific capability, never using a service account to export arbitrary data merely because a valid queue entry exists.

CSV encoding keeps data cells from being interpreted as formulas by spreadsheets; it **does not** decide which rows are authorized for export.

## 21. CSV Export: Two Different Boundaries

A data export API:

```text
GET /orders/export.csv
  -> authentication
  -> authorize orders.export
  -> query scoped rows
  -> filter allowed fields
  -> CSV serialize / spreadsheet-aware treatment
  -> download response
```

There are two independent failure groups:

**Authorization failure:** The file contains orders/PII of another tenant or internal fields.

**Output injection failure:** A user-controlled cell starts with syntax that a spreadsheet can interpret as a formula when the file is opened, depending on the spreadsheet app and import settings.

`CSV quoting` ensures delimiters/quotes/newlines are represented properly in CSV structure, but **does not guarantee** every spreadsheet treats the cell as safe text. When an application serves spreadsheets, add **formula-aware cell treatment** per policy and test on target spreadsheet clients.

**Do not conflate them:** A CSV protected against formula injection can still leak data; an export containing only authorized data can still contain dangerous formulas.

## 22. Logging and Auditing: JSON Escaping Does Not Grant Log Read Permissions

Structured logging commonly serializes events as JSON:

```json
{
  "event": "orders.read",
  "tenantId": "tenant-a",
  "orderId": "ord-21",
  "outcome": "allowed"
}
```

JSON serialization helps avoid ambiguity from quotes/control characters in log records. However:

- Who has permission to access the log stream, index, and dashboard?
- Do logs contain emails, tokens, headers, raw request bodies, or private content?
- Are logs partitioned by tenant/sensitivity?
- Can a support role view unauthorized internal logs?
- Are retention, redaction, and access auditing in place?

**Structured logs do not automatically ensure privacy.** Data minimization, log RBAC, tenant filters, monitoring platform access controls, and retention periods are independent policies.

If logs are exported to CSV or rendered in an HTML dashboard, **sink-specific encoding** is also needed at the display step.

## 23. HTML-Safe SSR Bootstrap Does Not Mean the User May See All Data

Server-side rendering may embed JSON in HTML:

```html
<script id="bootstrap" type="application/json">
SERVER_GENERATED_HTML_SAFE_JSON_DATA
</script>
```

Even if the server escapes `<` to `\u003C` to prevent premature `</script>` closing, all data in the bootstrap **is still received by the browser** and users can inspect it via DevTools/View Source/network.

Authorization mistake example:

```javascript
const bootstrap = serializeJsonForHtmlScript({
  user: currentUser,
  allTenants: await db.getAllTenantRecords(), // Unauthorized.
});
```

The `serializeJsonForHtmlScript` helper only protects the HTML/JS parser boundary. It does not check query scope, strip PII, or isolate caches.

Right approach:

```javascript
const visibleRecords = await repo.listReadable(
  principal, authorizedTenant
);

const bootstrap = serializeJsonForHtmlScript({
  displayName: currentUser.displayName,
  records: visibleRecords.map(toAllowedRecordDto),
});
```

`repo.listReadable` and `toAllowedRecordDto` are service-specific functions that must be enforced within the proper trust boundary.

**Do not "render first and hide with JavaScript"** for sensitive data. Once data is placed into the HTML/JSON response, permissions have already been violated if the viewer is unauthorized to receive it.

## 24. API Response Content Type and CORS: Proper Configuration Still Needs Authz

A JSON endpoint should return the proper `Content-Type: application/json` and consider `X-Content-Type-Options: nosniff`. CORS defines **which web origins browsers allow to read responses under the CORS model**, not a complete API authorization mechanism.

Even if CORS only permits trusted origins:

- A client like `curl` or a mobile app does not enforce browser CORS checks the way a browser does.
- The API must still authenticate the principal and authorize the resource/action.
- An allowlisted origin does not prove the user is logged in or authorized for the data.
- Browsers send cookies per credential/cookie policy, requiring CSRF mitigation for state-changing operations when appropriate.
- CORS misconfiguration can expose responses when credentials are used; yet proper CORS configuration cannot rescue an endpoint that already returns unauthorized data.

**CORS, Content-Type, HTML/JSON escaping, and API-layer authorization are separate layers.**

## 25. Error Messages: Encoding Error Text Does Not Prevent Information Disclosure

Suppose an API queries an order by an unauthorized ID and returns:

```json
{
  "error": "Forbidden",
  "orderExists": true,
  "ownerEmail": "private@example.test"
}
```

The JSON is serialized completely validly. Yet disclosing `orderExists` or the owner's email can aid enumeration and leak metadata.

For unauthorized objects, the API should typically have an **information-limiting error contract**; whether to return 403 or 404 depends on policy, but it must be consistent and avoid leaking unauthorized details.

Check all leak channels as well:

- Error bodies, headers, and redirect targets.
- Significant timing differences between "does not exist" and "unauthorized" when the threat model requires anti-enumeration.
- Logs/observability exposed to support roles without proper permissions.
- Cache keys distinguishing existence.
- Batch APIs returning per-ID errors.
- Aggregate counts or search suggestions.

**Error text encoding only prevents turning error messages into HTML/JS injection**, not protecting the information the error itself discloses.

## 26. Authorization Must Cover Both Actions and Side Effects

Not every unauthorized outcome is **reading data**. An API may allow:

- Sending notification emails/SMS to others.
- Modifying a webhook destination.
- Triggering an export, report, job, or billing operation.
- Uploading a file and changing an ACL.
- Changing membership/role permissions.
- Deleting, archiving, or transferring a resource.
- Reading from an internal system using a user-supplied URL.
- Passing data into a higher-privileged downstream system.

A properly encoded email/header/URL string can still cause an **unauthorized action** if the service fails to verify the caller is permitted to trigger that action.

Instead of asking "does the input contain angle brackets, quotes, or special characters?", ask:

1. Who is the current principal?
2. Which business action is about to happen?
3. Which object/tenant/target is affected?
4. Which dataset leaves the boundary?
5. What capabilities does the service account or worker possess?
6. Does policy authorize the entire effect chain?
7. What encoding does the next output need?

## 27. An API May Need Permission Checks at Multiple Points in Time

For a read-then-modify workflow, steps may look like:

```text
1. Authenticate principal
2. Authorize requested action
3. Load scoped resource / verify ownership
4. Authorize property-specific access
5. Validate/prepare data per contract
6. Apply mutation within a transaction if needed
7. Recheck relevant invariants and constraints
8. Commit with optimistic lock or properly scoped condition
9. Emit authorized event/job
10. Serialize output for the sink
```

There is no single fixed order for every domain, but you must prevent **time-of-check/time-of-use (TOCTOU)** when data or permissions can change between check and write.

For example, a controller calling `authorize(order)` first and then updating via `WHERE id = $1` without tenant/owner scope or version can create a race if the object changes owner or state. A conditional update inside a transaction or atomic compare-and-set helps preserve invariants.

**Encoding cannot fix TOCTOU.** It only determines how a value appears in output/source; permissions must track resource state at action time per policy.

## 28. Field-Level Authorization When Data Is Aggregated

A GraphQL query may return computed fields:

```graphql
query {
  organization(id: "org-1") {
    totalPayroll
    employeeCount
    highestSalary
  }
}
```

There is no XSS or SQL injection string in the query, yet someone unauthorized to view salaries can infer individual figures from aggregates or small cohorts.

**Data authorization does not govern raw columns alone.** It may need to cover:

- Derived fields, aggregates, and search/count endpoints.
- Small-cohort thresholds and differencing attacks.
- Analytics/report exports and caches.
- Cross-tenant joins or data unions.
- Dataset membership, ownership, and permission validity windows.
- Policies limiting repeated queries when anti-inference is required.

Completely safe output encoding **has no bearing on** whether an aggregate figure discloses prohibited information.

## 29. Clients Must Not Grant Permissions via Optional Fields

A request may contain:

```json
{
  "resourceId": "ord_100",
  "includePrivateFields": true,
  "requestedRole": "admin",
  "tenantId": "tenant-b"
}
```

This is valid JSON with no metacharacters. However:

- `includePrivateFields` is merely a **presentation request**; the server must still check field permissions.
- `requestedRole` is a role requested by the client to assign, not the current role; it requires checking `roles.assign` permission and role hierarchy.
- `tenantId` may be a resource selector for a multi-tenant user, but membership must be verified.
- `resourceId` is merely a lookup reference, not proof of ownership.

**Do not reason "the client encoded it properly so trust the input."** Encoding solves representation, whereas permission is a decision grounded in trusted sources and current state.

## 30. TypeScript: Service Separating Authorization and Output DTO

A structural example, assuming authentication middleware and repository are implemented:

```typescript
type Principal = {
  userId: string;
  tenantId: string;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: string;
  totalCents: number;
  privateNote: string | null;
};

type OrderPublicDto = {
  id: string;
  status: string;
  totalCents: number;
};

async function getOrderForViewer(
  principal: Principal,
  orderId: string,
  repo: {
    findReadable: (
      principal: Principal, id: string
    ) => Promise<Order | null>;
  },
  authz: {
    canReadOrder: (
      principal: Principal, order: Order
    ) => Promise<boolean>;
  }
): Promise<OrderPublicDto | null> {
  if (!/^ord_[A-Za-z0-9_-]{1,40}$/.test(orderId)) {
    throw new TypeError("Invalid order ID");
  }

  const order = await repo.findReadable(principal, orderId);

  if (!order || !await authz.canReadOrder(principal, order)) {
    return null;
  }

  return {
    id: order.id,
    status: order.status,
    totalCents: order.totalCents,
  };
}
```

**Meaningful points:**

1. `Principal` is built from authenticated context, not read from raw request body.
2. ID validation checks syntax only.
3. `findReadable` must be tenant/ACL-scoped right at query time.
4. `canReadOrder` verifies business permission on the actual object.
5. DTO includes public fields only; `privateNote` is not serialized.
6. HTTP response uses a JSON/HTML encoder per sink **after** deciding which data is authorized to return.

In large systems, centralize policy and repository interfaces so endpoints do not invent conflicting permission logic.

## 31. PostgreSQL Repository: Bound Values and Explicit Scope

A repository dedicated to an **owner-only** policy can use:

```typescript
async function findReadableOrder(
  db: { query: Function },
  principal: { tenantId: string; userId: string },
  id: string
) {
  const result = await db.query(
    `SELECT id, tenant_id, owner_id, status, total_cents
      FROM sales.orders
      WHERE id = $1
        AND tenant_id = $2
        AND owner_id = $3
      LIMIT 1`,
    [id, principal.tenantId, principal.userId]
  );
  return result.rows[0] ?? null;
}
```

If the app lets team members/support roles also read the record, a typed policy-to-predicate and proper ACL query are needed, rather than simply dropping `owner_id` for everyone.

Do not concatenate raw `req.body.permissions` into a `WHERE` fragment. Use a trusted policy builder or parameterized query with pre-designed clauses.

**SELECT only the columns actually needed**, reducing the risk of sensitive fields leaking via logs/debugging/serialization. Repository/query authorization and output field policies can work together when permissions differ per field.

## 32. Express Route: Response Encoding Does Not Fix Permission Bugs

```javascript
app.get("/api/orders/:id", async (req, res, next) => {
  try {
    const principal = requireAuthenticatedPrincipal(req);

    const data = await getOrderForViewer(
      principal,
      req.params.id,
      repositories.orders,
      authorization
    );

    if (!data) {
      // 404 for both not-found and unauthorized per API policy.
      return res.status(404).json({ error: "Not found" });
    }

    res.set("Cache-Control", "private, no-store");
    res.type("application/json");
    return res.json(data);
  } catch (error) {
    next(error);
  }
});
```

This is a skeleton, not a complete route. `requireAuthenticatedPrincipal`, `repositories.orders`, and `authorization` are illustrative business components. Error middleware must map input errors to 400/403/404 per contract; rate limits and CSRF mitigation for state-changing cookie requests are also needed where applicable.

Do not write:

```javascript
// UNSAFE: HTML escaping does not decide permissions.
res.send(escapeHtml(JSON.stringify(await db.getOrder(req.params.id))));
```

That statement can expose unauthorized objects and produce the wrong media type. **Permission correctness must be achieved before serialization**; Content-Type/escaping only handle response representation.

## 33. Unit Tests: Service Must Respect Object-Level Authorization

Example for `getOrderForViewer` from Section 30 using Vitest:

```typescript
import { describe, it, expect, vi } from "vitest";

const viewer = {
  userId: "user-a",
  tenantId: "tenant-a",
};

const orderA = {
  id: "ord_A1",
  tenantId: "tenant-a",
  ownerId: "user-a",
  status: "paid",
  totalCents: 1200,
  privateNote: "internal",
};

const orderB = {
  ...orderA,
  id: "ord_B1",
  tenantId: "tenant-b",
  ownerId: "user-b",
};

describe("getOrderForViewer", () => {
  it("returns the exact public DTO", async () => {
    const repo = { findReadable: vi.fn().mockResolvedValue(orderA) };
    const authz = { canReadOrder: vi.fn().mockResolvedValue(true) };

    const dto = await getOrderForViewer(
      viewer, "ord_A1", repo, authz
    );

    expect(dto).toEqual({
      id: "ord_A1",
      status: "paid",
      totalCents: 1200,
    });
    expect(dto).not.toHaveProperty("privateNote");
  });

  it("does not return an order belonging to tenant B", async () => {
    const repo = { findReadable: vi.fn().mockResolvedValue(orderB) };
    const authz = { canReadOrder: vi.fn().mockResolvedValue(false) };

    const dto = await getOrderForViewer(
      viewer, "ord_B1", repo, authz
    );

    expect(dto).toBeNull();
    expect(authz.canReadOrder).toHaveBeenCalledWith(
      viewer, orderB
    );
  });

  it("rejects malformed ID before hitting the database", async () => {
    const repo = { findReadable: vi.fn() };
    const authz = { canReadOrder: vi.fn() };

    await expect(getOrderForViewer(
      viewer, "unexpected", repo, authz
    )).rejects.toThrow(TypeError);

    expect(repo.findReadable).not.toHaveBeenCalled();
  });
});
```

Mocking `authz.canReadOrder` only proves the service **respects** the policy result. It does not prove the authorization logic and repository are actually correct. Integration tests with tenant A/B data and production-like roles are needed, especially when object ownership or permissions change.

**Encoding tests must be written separately** for HTML/JSON/CSV/URL output. Do not treat object-level auth tests as proof against XSS.

## 34. Integration Tests: Use the Same Data to Test Both Boundaries

A small fixture:

```text
Tenant A:
  user A1
  order A-101 (owner=A1)
  customer A-5, privateEmail=A-private@example.test

Tenant B:
  user B1
  order B-101 (owner=B1)
  customer B-9, privateEmail=B-private@example.test
```

Cases to test:

1. User A reads order A; sees only allowed fields.
2. User A reads order B with a **valid** ID; retrieves no data.
3. User A updates/deletes order B; DB and events remain unchanged.
4. A URL-encoded ID of B still fails authorization.
5. SQL-looking input stays bound data and does not alter query syntax.
6. HTML-looking `displayName` of record A renders as text only.
7. GraphQL/export does not return `privateEmail` if the caller lacks permission.
8. Cache/search/report/queue do not let user A view B's data.
9. Sending `isAdmin` in a patch does not escalate privileges.
10. Support role views only granted scope and generates an audit record.
11. A job processed after a user's permissions are revoked obeys the active policy.
12. An object transferred to another owner before an update is not written if the permission condition no longer holds.

**HTTP 403/404 is insufficient** if the service already modified a record, wrote to cache, sent an email, or enqueued an export before denying. Verify both side effects and accessed resources.

## 35. Test Matrix: Encoding and Authorization Are Two Axes

A good test suite must include **negative authorization cases**, not just inputs containing special characters.

| Case | Input/condition | Defense to verify |
| --- | --- | --- |
| Permitted HTML text | Name containing `<`/`>` | Rendered via proper text/HTML encoding |
| Unauthorized HTML data | Another customer's email, escaped | Does not appear in response |
| JavaScript SSR | Text resembling closing script tag | HTML-safe JSON serialization |
| SSR wrong tenant | Bootstrap containing B's data | B's data must not be returned |
| SQL special value | Status containing quote | Parameter binding, no SQL syntax change |
| SQL query missing tenant filter | Valid query with overly broad scope | Repository/RLS/ACL denies or restricts |
| Valid-format ID, wrong owner | ID matching regex/UUID | Object-level authorization denies |
| URL-encoded ID | `encodeURIComponent` produces valid URL | Does not alter resource permissions |
| Unknown resource | Non-existent ID | Does not leak info outside error policy |
| Object property | User views profile without email permission | DTO/field policy omits email |
| GraphQL nested field | Querying `customer.privateEmail` | Nested resolver checks permission |
| GraphQL aliases | Same field under multiple aliases | Does not bypass authorization |
| GraphQL complexity | Very large nested lists | Work budget, separate from authz |
| Mass assignment | `isAdmin=true` in update | Field allowlist rejects |
| Function authorization | Regular user calls admin endpoint | Action denied despite valid schema |
| Valid signed token | Scope allows only `orders.read` | Cannot perform `orders.delete` |
| Revoked token | Signature/expiry still valid | Rejected per policy |
| Signed URL | Valid but wrong method/resource/expiry | Properly verifies capability contract |
| Cross-tenant cache | Same object ID/key | Scoped content is not reused |
| CDN-cached SSR | User A/B | Private content is not publicly cached |
| Background export | Permission revoked before execution | Worker does not export unauthorized data |
| CSV export | Cell with formula-like text | Spreadsheet-aware treatment |
| Wrong-scope CSV export | File includes tenant B rows | Those rows are not generated/returned |
| JSON log | Control characters | Proper structured logging |
| Wrong log permissions | Support role views PII | Log access policy denies |
| SSR HTML | Cache contains secrets | Do not serialize secrets, cache policy |
| Webhook URL | Percent-encoded URL | Host/port/IP/destination policy + action authz |
| CSRF | State-changing cookie session request | CSRF protection when applicable |
| CORS | Valid origin, unauthorized principal | API still denies |
| RLS/pool | Query A then B on same connection | Tenant context does not leak |
| TOCTOU | Object changes owner between check and update | Atomic scoped update/transaction |
| Unauthorized error | Request to object B | Error does not disclose private metadata |
| Output from DB | Data entered long ago by another user | Context-encoded at time of use |
| DataLoader/cache | Nested fields same ID different scope | Request-scoped loader isolation |
| API version migration | New DTO adds field | Authorization regression passes |
| Retry/fallback | Permission denied on query | Does not retry under elevated DB role |
| Rate-limit bypass | Many object IDs/exports | Per-principal/tenant work budgets |
| HTML sanitizer | User authorized to view rich text | Sanitizer accurate, does not grant object access |
| JSONP | Valid JSONP output | Does not create cross-origin leak/callback source |

A test showing only HTTP 200 or markup-free HTML **does not prove authorization**. Conversely, seeing only 403 does not prove permitted values render cleanly in their contexts. Both **data access decisions** and **how outputs are interpreted** must be measured.

## 36. Case Study: Order Dashboard in a Multi-Tenant SaaS

A SaaS platform has `GET /api/orders/:id`, an SSR dashboard, a GraphQL endpoint, and a CSV export button. Tenant A and tenant B share a database, but data must remain isolated.

### 36.1. Old design: focused only on injection prevention

```javascript
// UNSAFE for permissions despite parameter binding.
app.get("/api/orders/:id", async (req, res) => {
  const result = await db.query(
    "SELECT * FROM orders WHERE id = $1",
    [req.params.id]
  );
  return res.json(result.rows[0] ?? null);
});
```

The SSR page properly escapes HTML text; GraphQL serializes JSON per schema; exports use proper CSV quoting. The engineering team concluded the API was "secure because there is no XSS/SQL injection."

However, a tenant A user learns tenant B's ID `ord_B101` from a shared link or error message. The `WHERE id=$1` query still returns B because **there is no object/tenant policy**.

### 36.2. Independent issues

1. **BOLA/IDOR:** Syntactically valid query selects an unauthorized object.
2. **Excessive data exposure:** `SELECT *` includes private notes/emails.
3. **SSR bootstrap leak:** B's data is HTML-safe serialized but still reaches A's browser.
4. **GraphQL field leak:** `customer.privateEmail` lacks a field-level check.
5. **Cache scope:** Caching by `orderId` without policy can return B's data to A.
6. **CSV export:** File contains B's rows despite formula-injection mitigations.
7. **Background worker:** Service account can run an unscoped export.
8. **Mass assignment:** `PATCH /orders/:id` accepts `isAdmin` or `approvedBy`.
9. **Role overprivilege:** DB connection role reads all tables without guards.
10. **Error leakage:** Response distinguishes/exposes owner info for object B.
11. **TOCTOU:** Ownership changes between check and write.
12. **Second-order:** Saved filters/report jobs are reused after permissions change.

All of these can occur **even when every value is validly encoded**.

### 36.3. Fixed design

```mermaid
flowchart TD
    A["HTTP/GraphQL/export request"] --> B["Authenticate principal"]
    B --> C["Resolve authorized tenant/action"]
    C --> D["Validate ID, filters, fields, pagination"]
    D --> E["Scoped repository / RLS / least privilege"]
    E --> F["Object + field authorization"]
    F --> G["Minimal DTO"]
    G --> H{"Result channel"}
    H --> I["JSON serializer"]
    H --> J["HTML-safe SSR + DOM text APIs"]
    H --> K["CSV serializer + formula-aware policy"]
    H --> L["Authorized export job / storage"]
```

Each stage has a purpose:

- **Authentication:** Do not read role/tenant from raw JSON as truth.
- **Authorization:** On `orders.read`, each order, and each field; likewise `orders.export`.
- **Data access:** Tenant/owner-scoped queries, never returning unauthorized rows.
- **DTO:** Excludes notes/PII when unauthorized.
- **Encoding:** JSON/HTML/CSV appropriate to each sink.
- **Cache/storage:** Access isolation, expiry, retention, and revocation.
- **Audit:** Log verified principal/action/outcome, never log raw sensitive payloads.

### 36.4. Data and permission conditions

```text
User A1:
  tenant = A
  action = orders.read + orders.export
  resources = order A101, A102
  fields = id, status, totalCents

User B1:
  tenant = B
  action = orders.read
  resources = order B101
  fields = id, status, totalCents, customerEmail
```

Expected behavior:

- A1 calls `GET /orders/A101`: receives exactly those three fields.
- A1 calls `GET /orders/B101`: returns no data.
- A1 calls `GET /orders/A101` and requests email as well: email is omitted if policy does not grant it.
- B1 calls `GET /orders/B101`: receives policy-granted fields.
- A1 exports: only A101/A102 and columns permitted to A1; file is also protected for CSV/spreadsheet context.
- B1 exports: denied if missing `orders.export` even if data is well-formed.
- User A1 cannot query base tables directly under the API's credentials if the database privilege model is designed accordingly.

### 36.5. Where to be vigilant when using RLS

If using PostgreSQL RLS based on `app.tenant_id` in a transaction, the context must be set from the **authenticated tenant** and the role must be subject to the policy. However, RLS **does not automatically decide** `orders.export` permissions, visibility of a property, or signed URL lifetimes.

Nor should `app.tenant_id` be taken from an unauthoritative client header. If an attacker has SQL injection sufficient to alter settings, a policy relying solely on that setting can be bypassed; thus **parameterization + DB privileges + business authz** must still accompany RLS.

### 36.6. Acceptance tests

- Tenant B's IDs remain rejected even when URL-encoded or matching regex.
- SQL parameters cannot alter `WHERE` clause syntax.
- Detail queries, lists, GraphQL, exports, reports, and caches all preserve tenant scope.
- HTML script/JSON encoding creates no XSS for authorized data.
- SSR/data endpoints send zero B fields to viewer A.
- CSV contains no B rows, while cell values are handled for spreadsheet context.
- Revoked permissions cause jobs, subscriptions, and caches to obey the new policy.
- No mutation/email/job is triggered before authorization succeeds.
- Error responses do not disclose email, owner, or existence of out-of-policy objects.
- Tests run with the runtime DB role, not only superuser/mock authz.

## 37. Where Are Permission Decisions Made in Distributed Architectures?

Multi-service systems often look like:

```text
API Gateway
  -> Order Service
      -> Customer Service
      -> Reporting Worker
      -> Database/Object Storage
```

A gateway can authenticate JWTs and block certain routes. Yet downstream services still need a clear **authorization contract**:

- Which principal and token did the gateway authenticate?
- Does service B know the **end-user identity** or only see caller service A?
- Is service A authorized to ask service B to read/modify a specific object?
- Can a header like `X-User-Id` be spoofed by the client without a trusted boundary?
- Does a worker's service account use an **on-behalf-of** scope or a bounded job-specific capability?
- Who verifies tenant/field/action restrictions at each hop?

This is the **confused deputy** problem: a higher-privileged service can be tricked by a lower-privileged caller into performing unintended actions.

Solutions depend on architecture and include authenticated service identities, audience-bound tokens, scoped delegation, per-service authorization, limited service credentials, and auditing.

**Encoding API messages does not solve confused deputy.** A valid JSON message can still request an unauthorized action if the receiving service trusts the wrong principal/scope.

## 38. Authorization Decision Caching and Permission Changes

To reduce latency, many systems cache `authz.can(...)` results. Consider:

1. Does the cache key include **principal + action + resource + tenant + policy version**?
2. When permission is revoked, how long can the cache still serve an old `allow` decision?
3. Are negative caching and reasonable TTLs in place?
4. Is invalidation triggered on membership/ownership changes?
5. Is there key collision risk across tenants or environments?
6. Does field-level permission depend on a data classification that just changed?
7. Could a cached decision be misused for a different action?
8. If the authz service is unavailable, is policy fail-closed or is there an evaluated fallback mechanism?

Distinguish caching **permission decisions** from caching **response data**. Both carry risks if scope/version is wrong.

**Do not use an HTML-encoded value or a signed payload as proof that an `allow` decision is still valid.** Serialization/integrity does not determine TTL or revocation semantics of permissions.

## 39. Code Review Practice Along Two Parallel Tracks

When reviewing an endpoint taking client data and outputting to a browser, perform **two passes**:

### Pass A — Trace syntax and injection sinks

1. Where does data originate in HTTP/body/query/queue/cache/DB?
2. Does it enter SQL, NoSQL, shell, template, HTML, JavaScript, URL, CSS, log, or CSV?
3. Are context-appropriate parsers, parameter binding, safe APIs, or output encoders used?
4. Does it move to a second sink after being encoded once?
5. Is there generic interpolation/eval/dynamic SQL/unsafe HTML API usage?
6. Is there downstream decoding/canonicalization that changes input meaning?

### Pass B — Trace permissions

1. Which authentication context provides the principal?
2. Is the action read, update, delete, export, invite, or a network call?
3. Is the resource ID within the authorized scope?
4. Are tenant/object/field policies checked **before data access/side effects**?
5. Are nested objects, aggregate fields, caches, retries, jobs, and subscriptions covered?
6. Are permissions still valid at execution time?
7. Do error outputs, logs, and caches leak unauthorized metadata?

**A diff that only adds `escapeHtml(value)` cannot be accepted as a patch for an endpoint missing `authorize(principal, action, resource)`.** Similarly, adding authz middleware does not fix `eval(rawText)` or `innerHTML = userText`.

## 40. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "HTML-escaped so no data leaks" | HTML escaping mitigates one class of XSS; it does not grant permissions |
| "Parameterized SQL means I only see my own data" | Tenant/object scope and permissions are still required |
| "A URL-encoded ID is safe" | URL encoding only protects component syntax |
| "An unguessable UUID equals object authorization" | IDs can leak; permission checks are needed unless deliberately designed as capabilities |
| "Response `res.json` strips secret fields automatically" | Serializers typically serialize every field passed to them |
| "Logged in means allowed to view any object ID" | Authentication differs from object/action authorization |
| "A CORS allowlist is API authorization" | CORS is browser enforcement, not a substitute for API policy |
| "Validly signed JWT means permissions need no rechecking" | Scopes, resource, expiry, revocation, and state must be evaluated |
| "Signed URLs are unrelated to authorization" | Signed URLs can serve as scoped capabilities when properly designed |
| "Base64/encryption turns an object ID into permission" | Encoding/encryption itself does not define action/resource policy |
| "GraphQL schema validation checks permissions on every field" | Schema validity differs from nested/object/field authorization |
| "CSP prevents unauthorized data exposure" | CSP does not decide which PII the server returns |
| "Quoted CSV means any record can be exported" | CSV syntax and data authorization are independent |
| "RLS replaces all business permissions" | RLS generally governs row access, not every action/field |
| "One authz check at request start is always enough" | Stateful actions, nested fields, and TOCTOU may require additional checks |
| "Output encoding on DB write suffices for all channels" | Encode at each sink according to its context |
| "Cached responses need no further authz" | Caches must be scoped by permission and policy freshness |
| "Workers have a service account so they can export all data" | Workers must obey delegation/job/resource scope |
| "Returning 404 proves B's data was never accessed" | Queries, logs, caches, or side effects may have run before returning the error |
| "If the client hides sensitive fields, the server may send them" | The browser already received the data, viewable via DevTools/network |
| "Signing data means anyone holding the token can perform any action" | Capabilities/scopes must be bounded; authn/integrity differs from authz |

## 41. End-of-Lesson Checklist: Encoding Does Not Replace Authorization

1. Are **principal, action, resource, tenant, and field** clearly defined for the endpoint?
2. Do principal/tenant come from a trusted authentication context?
3. Are input IDs validated without **being mistaken for proof of ownership**?
4. Are there BOLA/IDOR negative tests using valid IDs from another tenant?
5. Do functions like export/delete/invite/approve have dedicated policies?
6. Are nested GraphQL resolvers and sensitive fields authorized?
7. Are updateable fields restricted to prevent mass assignment?
8. Do SQL/NoSQL queries use binding/typed query APIs **and** tenant/ACL scope?
9. Does the runtime DB role have least privilege and are RLS/role models tested?
10. Does the output DTO contain only fields the viewer is authorized to receive?
11. Do HTML/JS/CSS/URL outputs use proper context encoders and safe APIs?
12. Do you avoid passing JS/HTML-encoded data into another sink without re-evaluating?
13. Is URL encoding not confused with URL scheme/origin/SSRF policy?
14. Do signed URLs/tokens constrain action/resource/expiry/audience, and revocation where needed?
15. Are cache keys, DataLoaders, and CDN responses scoped by data permissions?
16. Do background jobs carry provenance, requester scope, and re-authorization when needed?
17. Do exports have separate **row/field authorization** and CSV/spreadsheet-aware treatment?
18. Do logs enforce redaction, retention, and viewer access permissions?
19. Do error messages avoid disclosing existence/owner/private fields?
20. Are CORS/CSP/Content-Type treated as defense-in-depth rather than authz?
21. Is TOCTOU handled when object owners/permissions change?
22. Can you verify **zero side effects** occur before authorization denial?
23. Are there integration tests with tenant A/B and real runtime credentials?
24. Are invalid inputs and injection-looking text tested at each separate sink?
25. Are secondary paths tested: search, count, export, GraphQL, cache, SSR, queue, webhook?
26. Does authz decision caching have proper TTL/invalidation and action/resource keys?
27. Do downstream services verify delegated identity and scope to prevent confused deputy?
28. Is PII/secret exposure reviewed in SSR bootstrap, HTML source, and JSON responses?
29. When schemas/APIs change, do regression tests cover field visibility and SQL scope?
30. Are there owners accountable for both **data authorization policy** and **encoding/sink policy**?

## 42. Conclusion

**Encoding and authorization are two independent yet equally mandatory boundaries.**

- **Encoding, escaping, serialization, and parameterization** prevent data from being interpreted by the target parser as HTML, JavaScript, SQL, URL, or another executable language.
- **Authentication and authorization** determine who may do what with which data/resources, down to tenant, object, field, and action.
- **Validation** verifies whether input conforms to schema, not permissions; **integrity/signatures** confirm integrity/issuer within protocol scope, not automatically replacing resource policy.
- **Output minimization** ensures only authorized data leaves the server; **sink-specific encoding** ensures that data does not become control syntax in the next channel.

A SQL statement with `$1` can still expose another person's orders. An HTML-escaped string can still be a private email. A percent-encoded URL can still point to an unauthorized resource. And an authorized principal can still hit XSS if content is placed into an unsafe `innerHTML`.

The model to uphold throughout:

```text
Untrusted input
  -> parse + schema validation
  -> authenticate principal
  -> authorize action/resource/tenant/field
  -> scoped data access + least privilege
  -> minimal typed DTO
  -> encode/serialize per output sink
  -> re-authorize/encode when context or resource changes
```

**Data should only ever be data at the target sink; permissions should only ever originate from verified policy.** That is the core relationship between input and output in preventing injection without introducing access control vulnerabilities.
