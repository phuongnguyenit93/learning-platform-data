# Controlling Which Fields Can Be Read and Updated

An API can verify identity accurately, confirm the caller belongs to the same organization as the record, and still leak sensitive data. For instance, a support agent may be allowed to open a customer profile to view the name and account status, yet `GET /v1/accounts/{id}` returns the email address, credit limit, and internal investigation notes too. Another bug occurs when a client is only allowed to edit the display name, yet the backend binds the entire JSON request onto the record and accidentally allows changing `role` or `tenantId`.

This is **field-level authorization**: for **a specific identity, resource, and operation**, the API must decide **which fields may be read** and **which fields may be written**. Checking “may the caller access this record?” is necessary, but not enough to decide which attributes of that record may appear in the response or be modified.

This lesson belongs to the **Authorization, Data Isolation, and Privacy** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. Viewing an API as **a communication contract between systems**, field-level access relates directly to request/response schemas, HTTP errors, client experience, personal data safety, and contract evolution. We will design controls clear enough to implement, test, and operate in a multi-tenant system.

After this lesson, learners will be able to build a field-level read/write permission matrix, distinguish field authorization from OpenAPI `readOnly`/`writeOnly`, prevent data leaks when constructing responses, block *mass assignment* during updates, and inspect indirect leak paths across search, sorting, caching, logging, and integrated APIs.

## 1. Two Authorization Layers: Resource and Field

Suppose a system manages customer accounts across multiple organizations. An internal record looks like:

```json
{
  "id": "acc_204",
  "tenantId": "tenant_A",
  "displayName": "Minh An Company",
  "contactEmail": "contact@example.test",
  "phone": "+84-900-000-000",
  "status": "active",
  "creditLimitMinor": 50000000,
  "riskFlag": "review",
  "internalNote": "Verify documents before raising credit limit.",
  "passwordHash": "<internal-password-hash>",
  "createdAt": "2026-11-27T09:00:00Z"
}
```

This is an **illustrative internal data model**. It is not a safe response to return verbatim to every caller.

There are at least two independent questions:

1. **Object-level authorization:** Is the caller allowed to access account `acc_204` at all? Which tenant owns the account, and is there a valid ownership or support relationship?
2. **Property-level authorization:** Within an account the caller is allowed to access, may they view `contactEmail`, `creditLimitMinor`, or `riskFlag`? May they update them?

| Check | Example Question | Failure When Omitted |
|---|---|---|
| Resource level | Can a Tenant B user access `acc_204` belonging to Tenant A? | Unauthorized object access (BOLA/IDOR) |
| Field level on read | Can a support agent view `creditLimitMinor`? | Sensitive or internal data leak |
| Field level on write | Can an account owner send `"riskFlag":"clear"`? | Privileged field tampering (*mass assignment*) |
| Action/context level | Does permission to edit `phone` still apply when the account is locked? | Business workflow bypass |
| Processing purpose level | Is returning email genuinely needed to check account status? | Excessive data collection/disclosure |

**Foundational rule:** Verify resource access before resolving per-field permissions; both checks must use **trusted identity and context**. Client-supplied `tenantId` or `role` in a request is never proof of authorization.

In a multi-tenant API, an account may be visible at a summary level while certain attributes remain protected. Permission to read a resource does not imply permission to read the entire database row.

## 2. Distinguishing `readOnly`/`writeOnly` from Actual Permissions

In OpenAPI, `readOnly: true` typically marks a field intended for **responses**, while `writeOnly: true` marks a field intended for **requests**. This is useful for generating docs, SDKs, and directional schemas, yet **it does not enforce role- or user-based authorization**.

Comparison:

| Concept | What It Expresses | Example |
|---|---|---|
| `readOnly: true` | Field documented as output-only, not client-assigned under the contract | `createdAt` |
| `writeOnly: true` | Field submitted in input, not echoed in responses | `newPassword` |
| **Field read permission** | May the current identity/context **view** the field's value? | Account owner sees email; support agent does not |
| **Field write permission** | May the current identity/context **modify** the field via this operation? | Account owner edits name; risk staff clears risk flag under workflow |
| **Server-managed/derived** | Who determines the authoritative value? | `tenantId` from verified context, `createdAt` server-generated |

For example, `contactEmail` is not necessarily globally `readOnly: true`: a user may request an email change via a dedicated verification flow. However, **regular support staff may not be allowed to read the email**, and no one should update email through the display-name endpoint.

A `readOnly` flag on a shared schema cannot express “member can read, support cannot read, admin can read while handling a case.” These rules must be **enforced on the backend by principal, resource, operation, and context**. For complex APIs, separate schemas per operation or response variant help express the contract clearly.

## 3. Modeling Permissions by Caller, Resource, Action, and Field

A field-level decision can be modeled as a function:

```text
canAccessField(
  principal,   // verified identity and permissions
  action,      // read or write for the operation
  resource,    // record's tenant and current state
  fieldPath,   // e.g. "/contactEmail" or "/addresses/0/phone"
  context      // purpose, session, approval requirements...
) -> allow | deny
```

Data sources for each parameter must be explicit:

- **principal:** built after authentication, including user ID, tenant ID, and granted roles/scopes.
- **action:** actual executing operation such as `accounts.read`, `profiles.update`, or `credit-limit.change`; never arbitrarily supplied by the client.
- **resource:** record retrieved within permitted scope along with its business state.
- **fieldPath:** exact field path, including nested fields inside objects/arrays.
- **context:** policy factors such as ownership, assigned support case, approval decision, and permission expiration.

### 3.1. Roles Are Only Part of the Condition

**RBAC** (*Role-Based Access Control*) grants permissions by role, such as `member`, `tenant_admin`, `finance`, and `support`. For private data, knowing only “support” or “admin” is rarely enough.

**ABAC** (*Attribute-Based Access Control*) adds relationships and attributes: does the caller belong to the record's tenant, are they the account owner, are they assigned to the support case, what is the account state, and is the action within approved bounds?

A typical policy:

```text
Allow reading contactEmail when:
  same tenant
  AND (
    principal is account owner
    OR has accounts.contact.read permission
       with an authorized business purpose
  )
```

Never conclude “everyone with the admin role gets to see every field” if privacy policy restricts it.

### 3.2. Separate Read and Write Policies

Someone may be allowed to **read** a field without being allowed to modify it. Conversely, some flows allow **submitting** sensitive data without reading it back, such as entering a password or token.

Policies must evaluate **the specific action**. Having `accounts.read` does not grant `accounts.update`; having `accounts.update` does not mean permission to change `creditLimitMinor`.

## 4. Permission Matrix for a Multi-Tenant API

Consider an illustrative rule set for customer profiles. Four caller groups:

- **Account owner:** profile owner authenticated in the matching tenant.
- **Tenant admin:** administers general organizational data, not financial or investigation data by default.
- **Finance staff:** holds valid financial permissions within the tenant.
- **Support agent:** accesses only accounts tied to assigned cases for a valid work purpose.

The table below illustrates **read permissions**; “Conditional” must be checked via explicit policy:

| Field | Account Owner | Tenant Admin | Finance | Case-Assigned Support |
|---|---|---|---|---|
| `id`, `displayName`, `status` | Read | Read | Read if responsible | Read |
| `contactEmail` | Read | Conditional | Conditional | No |
| `phone` | Read | Conditional | No by default | No |
| `creditLimitMinor` | No by default | No by default | Read if granted | No |
| `riskFlag` | No | No | No by default | No |
| `internalNote` | No | No | No | Read when case permits |
| `passwordHash` | Never returned via public API | No | No | No |

The **write permission** matrix can look completely different:

| Field | Allowed Operation | Who May Perform | Conditions |
|---|---|---|---|
| `displayName` | `PATCH /v1/me/profile` | Account owner | Matches schema, account editable |
| `phone` | `PATCH /v1/me/profile` | Account owner | Phone verification policy if required |
| `contactEmail` | `POST /v1/me/email-change-requests` | Account owner | Verify new address before official update |
| `creditLimitMinor` | `POST /v1/accounts/{id}/credit-limit-changes` | Finance-authorized user | Approval, limit checks, and audit |
| `internalNote` | Case-note update endpoint | Assigned support | Valid case and tenant permission |
| `tenantId`, `id`, `createdAt` | Not directly assignable | Server | Derived from trusted sources |
| `passwordHash` | No request writes raw hash | Server | Passwords handled via dedicated endpoint |

Each row is an **illustrative product decision**, not a mandatory HTTP rule. In a real design, business and privacy owners must align on **data sources, processing purpose, roles, conditions, actions, and permission lifecycles**.

## 5. Controlling Returned Fields: Response Projection

A serious flaw is fetching an internal object and returning it straight out:

```javascript
// UNSAFE: DB object may contain secret fields.
const account = await accountRepository.getById(request.params.id);
return json(account);
```

If the record holds `passwordHash`, `internalNote`, `riskFlag`, `creditLimitMinor`, or partner data, a default serializer can leak all of it—even if the current UI hides those fields. Clients can read every byte sent in the response, including fields hidden with CSS.

Safer practice is building the **response from the permitted field set** after checking permission on the record itself.

### 5.1. Account Owner Response

Suppose the account owner views their profile:

```http
GET /v1/me/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "acc_204",
  "displayName": "Minh An Company",
  "contactEmail": "contact@example.test",
  "phone": "+84-900-000-000",
  "status": "active"
}
```

Even though the backend knows the credit limit and internal notes, the profile endpoint returns only fields needed for the account owner in this context.

### 5.2. Support Agent Response

Suppose a support agent has an assigned case to view an account **summary**:

```http
GET /v1/support/cases/case_81/account-summary HTTP/1.1
Host: api.example.test
Authorization: Bearer <support-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "acc_204",
  "displayName": "Minh An Company",
  "status": "active",
  "internalNote": "Verify documents before raising credit limit."
}
```

Here, `internalNote` is included only when **the specific case** permits the support agent to view notes. If the agent lacks access to the case, the entire endpoint must deny per policy. Fields such as `contactEmail` and `creditLimitMinor` must not be included merely because they exist on the internal model.

Avoid a single response schema carrying all attributes while telling clients to “ignore fields outside your role.” **The server must decide what data is disclosed before sending it.**

### 5.3. Should Forbidden Fields Be Omitted or Returned as `null`?

The two options mean different things:

```json
{
  "displayName": "Minh An Company"
}
```

```json
{
  "displayName": "Minh An Company",
  "contactEmail": null
}
```

- **Omit the field:** Signals it is not part of the representation the caller is permitted to view.
- **Return `null`:** Usually means the field is part of the representation and **its value is null**; using it for redaction risks clients misreading “no email on file.”

For field-level authorization, the clearer and safer convention is **omitting forbidden fields from the representation**. If an API wants to communicate a “redacted” state, define an explicit structure and policy rather than mixing it randomly with business nulls. Also avoid emitting metadata that reveals a secret field's existence when the caller is not permitted to know.

When a field is omitted based on permissions, **the response schema must reflect its optionality**; never mark a field `required` in a shared response contract if it only appears for certain roles without documenting schema variants.

## 6. Controlling Update Requests: Accept Only Writable Fields

Context: the account owner may only update `displayName` and `phone` via the profile endpoint. Valid request:

```http
PATCH /v1/me/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "displayName": "Minh An Trading",
  "phone": "+84-911-222-333"
}
```

Request attempting to update privileged fields:

```json
{
  "displayName": "Minh An Trading",
  "creditLimitMinor": 100000000000,
  "riskFlag": "clear",
  "tenantId": "tenant_B"
}
```

The server must **not write** the three forbidden fields. Depending on policy, the endpoint can return a validation or write-permission error in the published format. For critical APIs, **explicitly rejecting requests containing disallowed fields** helps clients spot bugs and reveals probing; however, error details must avoid leaking hidden field names or internal state to unauthorized callers.

### 6.1. Mass Assignment / Over-Posting

An unsafe implementation:

```javascript
// UNSAFE: applies every client-sent key straight to the model.
await accountRepository.update(accountId, request.body);
```

If the ORM or data mapper exposes `isAdmin`, `tenantId`, `creditLimitMinor`, `role`, or `status`, clients can submit them to escalate privileges. This is **mass assignment**: mistaking a field's presence in the model for permission to set it through the API.

Safeguards:

1. Use an **operation-specific** request DTO/schema declaring only valid fields.
2. Reject out-of-schema keys or apply a documented handling policy.
3. Selectively map validated input into the update command.
4. Check **field write permissions** by principal and resource at execution time.
5. Ensure the persistence layer has no alternate update paths that bypass policy.

Conceptual example:

```javascript
const input = validateProfilePatch(request.body);

const patch = {
  ...(input.displayName !== undefined
    ? {displayName: input.displayName} : {}),
  ...(input.phone !== undefined
    ? {phone: input.phone} : {})
};

// Check ownership / tenant and account state.
await profileService.updateAllowedFields(principal, patch);
```

This pseudocode illustrates an **allowlist**; real implementations must accurately distinguish “omitted field” from an explicit valid `null`, manage transactions, and enforce policy in the service rather than trusting a lone request handler.

### 6.2. Guarding Nested Fields and Arrays

Filtering only top-level keys is not enough. For example:

```json
{
  "displayName": "Minh An Trading",
  "preferences": {
    "theme": "dark",
    "security": {
      "allowExternalExport": true
    }
  }
}
```

If a user is only allowed to edit `preferences.theme`, the backend must not accept the whole `preferences` object and overwrite `preferences.security.allowExternalExport`. Define permissions on **specific property paths** (e.g., JSON Pointer) and validate nested structures.

With arrays of objects, each element may reference another resource ID; check permissions **per element** and tenant scope on updates. Block clients from slipping someone else's ID into a list to alter data even when the JSON syntax is completely valid.

## 7. PATCH, `null`, and Per-Operation Update Permissions

Partial updates require unambiguous semantics. These three payloads usually mean different things:

```json
{}
```

```json
{"phone": null}
```

```json
{"phone": ""}
```

Under **JSON Merge Patch** (RFC 7396), `null` in an object usually means **delete the member**, whereas an omitted field means no change requested. Under **JSON Patch** (RFC 6902), clients send operations like `add`, `remove`, or `replace` with paths. If an API uses a custom PATCH format, document its semantics explicitly.

Crucially, **permission to delete a field is still write permission**, never a way around validation. A caller forbidden from updating `riskFlag` must also be barred from clearing it via `null` or `remove`.

Example JSON Patch attempting to modify a forbidden field:

```http
PATCH /v1/accounts/acc_204 HTTP/1.1
Content-Type: application/json-patch+json
Authorization: Bearer <access-token>

[
  {"op": "replace", "path": "/riskFlag", "value": "clear"}
]
```

The backend must inspect **every operation and path**, including `from` in `move`/`copy`, since copying a value can read a restricted field. When a path targets an array index or nested object, check permissions against the actual referenced resource, not only the raw path string.

### 7.1. Avoid Returning Success After Silently Dropping Forbidden Parts

Suppose a client sends both a valid `displayName` and a forbidden `creditLimitMinor`. If the server saves `displayName` and returns `200 OK` with no explanation, the caller may assume both updates succeeded.

A clear policy is **rejecting the entire update** when a request contains disallowed fields. If a system intentionally supports partial success, define a per-field result schema and transaction behavior; never treat silent partial drops as default PATCH behavior.

### 7.2. State and Concurrent Transactions

Even when a caller is allowed to edit `phone`, a request can be rejected if the record was locked or changed since it was read. **`ETag`/`If-Match`** or version fields help detect concurrent updates:

```http
PATCH /v1/me/profile HTTP/1.1
If-Match: "profile-v7"
Content-Type: application/merge-patch+json

{"displayName": "Minh An Trading"}
```

Versioning prevents lost updates; **it does not replace field authorization**. When returning `412 Precondition Failed` or `409 Conflict` per contract, the backend must still protect the current record and never leak values of fields the caller may not view.

## 8. A Testable Authorization Architecture

Centralize authorization decisions in a policy layer with a clean interface instead of duplicating `if (role === "admin")` across controllers and serializers.

```mermaid
flowchart TD
  A["Authenticated request"] --> B["Resolve trusted principal and tenant scope"]
  B --> C["Locate resource within visibility scope"]
  C --> D{"Authorized to access resource?"}
  D -->|No| N["403 or 404 per concealment policy"]
  D -->|Yes| E{"Read or write operation?"}
  E -->|Read| F["Per-field read policy"]
  F --> G["Response DTO with permitted fields only"]
  E -->|Write| H["Validate request schema and field paths"]
  H --> I{"Permitted to write all fields?"}
  I -->|No| J["Reject request per contract"]
  I -->|Yes| K["Check business rules, transaction, concurrency"]
  K --> L["Persist allowed attributes, audit"]
  L --> G
```

The diagram shows the logical flow; in practice validation and authentication order may vary across defense layers, yet **writes must never run before verifying resource and field permissions**.

### 8.1. Policy and Response DTO Pseudocode

```javascript
function canReadField(principal, account, field, context) {
  if (principal.tenantId !== account.tenantId) return false;

  const isOwner = principal.accountId === account.id;
  const hasSupportCase =
    principal.permissions.includes("support.case.read") &&
    context.assignedCaseAccountId === account.id;

  switch (field) {
    case "id":
    case "displayName":
    case "status":
      return isOwner || hasSupportCase ||
        principal.permissions.includes("accounts.summary.read");
    case "contactEmail":
    case "phone":
      return isOwner;
    case "internalNote":
      return hasSupportCase &&
        principal.permissions.includes("support.note.read");
    case "creditLimitMinor":
      return principal.permissions.includes("accounts.credit.read");
    default:
      return false;
  }
}

function toAccountResponse(principal, account, context) {
  const permitted = [
    "id", "displayName", "status",
    "contactEmail", "phone",
    "internalNote", "creditLimitMinor"
  ];
  const output = {};

  for (const field of permitted) {
    if (canReadField(principal, account, field, context)) {
      output[field] = account[field];
    }
  }
  return output;
}
```

**Example limitations:** This pseudocode uses a single `tenantId` and simple permissions for illustration. Real systems may involve cross-organization delegation, time-bound policies, assigned cases, and richer business requirements that must be designed and tested separately. Permissions like `accounts.credit.read` must be **validly granted and scoped**, never trusted from a client-sent permission list.

Protecting `passwordHash` by **never including it in `permitted`** is a fixed design choice. Never offer a debug mode that bypasses the allowlist.

### 8.2. Pre-Update Write-Check Pseudocode

```javascript
const EDITABLE_PROFILE_FIELDS = new Set(["displayName", "phone"]);

async function patchOwnProfile(principal, body, ifMatch) {
  const account = await accountRepository.findVisibleForUpdate({
    tenantId: principal.tenantId,
    accountId: principal.accountId
  });
  if (!account) throw notFound();

  const requestedFields = Object.keys(body);
  for (const field of requestedFields) {
    if (!EDITABLE_PROFILE_FIELDS.has(field)) {
      throw forbiddenField();
    }
  }

  const patch = validateProfilePatch(body);

  if (account.status !== "active") {
    throw conflict("ACCOUNT_NOT_EDITABLE");
  }

  return accountRepository.updateAllowedFields({
    accountId: account.id,
    tenantId: principal.tenantId,
    fields: patch,
    expectedVersion: ifMatch
  });
}
```

This is pseudocode. With JSON Merge Patch, permission checks must traverse **the entire change tree** if the endpoint accepts nested objects; top-level `Object.keys` works only for flat DTOs like this example. `findVisibleForUpdate` and the update query must enforce permissions/tenant within the same trusted workflow; a prior successful GET is not a permanent write permit.

## 9. Optimizing Queries Without Leaking Forbidden Fields

To save bandwidth, the server can SELECT only columns needed for the endpoint:

```sql
SELECT id, display_name, status
FROM accounts
WHERE tenant_id = :principal_tenant
  AND id = :account_id;
```

This works well for a summary endpoint **when the caller is allowed to read all three fields**. Still, selecting SQL columns alone does not replace policy: the SQL may serve multiple endpoints, and role-dependent dynamic fields must be resolved before choosing a projection.

An effective architecture:

1. Resolve identity and resource access permission.
2. Determine the set of returnable fields for the operation and context.
3. Query data with an **appropriate projection** if supported by the repository.
4. Still build the response through an allowlisted DTO/serializer.
5. Skip fan-out calls to services holding sensitive data when the caller lacks permission and the endpoint does not need that data.

This keeps less sensitive data out of memory and logs, reducing both privacy risk and I/O cost. If a permission check needs extra internal metadata, the backend may query it within the trust zone while **never exposing it in the response**.

## 10. Controlling Field Selection, `expand`, and `include`

Many APIs let clients pick returned attributes to optimize payloads:

```http
GET /v1/accounts/acc_204?fields=id,displayName,contactEmail HTTP/1.1
```

**The `fields` query parameter selects only from fields already permitted for reading**; it never grants new permissions. A support caller requesting `contactEmail` still must not receive it.

Two possible policies:

- **Strict:** Reject the request if the client selects any field outside the permitted set. Helpful for SDKs to catch bugs early, though error messages must avoid leaking forbidden info.
- **Intersect:** Return only the intersection of requested fields and permitted fields, clearly documenting that unauthorized fields are omitted. Useful for some aggregator APIs, though clients may mistake omission for missing data.

Choose one rule and publish it consistently. If invalid-field errors could reveal **the name or existence of a secret attribute**, keep messages neutral and avoid listing “hidden” fields to the caller.

Likewise, queries like `include=contacts` or `expand=paymentMethods` must check permissions on **both the relationships and the fields of the expanded objects**. Never let summary-read permission automatically expand into detailed records.

### 10.1. Filtering, Sorting, and Searching Are Also Leak Surfaces

Blocking `creditLimitMinor` from the response is insufficient if clients can run:

```http
GET /v1/accounts?minCreditLimit=100000000
```

or:

```http
GET /v1/accounts?sort=-riskFlag
```

Callers can infer sensitive values or attributes from **whether records appear, result ordering, result counts, or response times**, even without receiving the field directly.

Field permissions must therefore cover **filtering, sorting, grouping, search, exports, statistics, and aggregations**, not only JSON responses. Maintain policy-controlled allowlists of filterable/sortable fields and never build raw SQL from client-supplied column names.

A field used internally for policy enforcement (such as `riskFlag`) does not mean clients may filter or observe based on it.

## 11. HTTP Error Decisions: `400`, `403`, and `404`

Three error categories to distinguish:

| Case | Typically Appropriate HTTP | Handling |
|---|---|---|
| Field not in request schema or wrong type | `400 Bad Request` or `422 Unprocessable Content` per contract | Client fixes payload structure |
| Field exists in business schema, caller lacks write permission | `403 Forbidden` or normalized input error to avoid leaking details | Client should not retry with same permissions |
| Caller must not know resource exists | Intentional `404 Not Found` per visibility policy | Client should not probe hidden resources |
| Permission valid, object locked and uneditable | Potentially `409 Conflict` or matching business error | Client handles updated state |
| Missing or invalid authentication | `401 Unauthorized` with proper challenge | Client re-authenticates per policy |

**Do not reuse one status code for every failure**; clients need to distinguish “malformed payload” from “unauthorized” and “not found.” However, when protecting object existence or field names, **do not leak sensitive distinctions** through error codes, messages, response times, or metadata.

Example error for an endpoint whose public contract states `creditLimitMinor` cannot be modified there:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/field-not-writable",
  "title": "Field update not permitted",
  "status": 403,
  "detail": "A field in the request is not permitted to be modified.",
  "requestId": "req_4F2"
}
```

`application/problem+json` follows Problem Details (RFC 9457); `requestId` is an API-specific extension. If policy allows, the API may include a pointer to the invalid field so the client can fix it; for undisclosed sensitive fields, avoid naming the field or internal details.

In APIs serving multiple caller classes, publish error behavior **per endpoint and disclosure tier**, rather than leaving it to whatever exceptions a validator happens to throw.

## 12. Protecting Privacy in Caches, Logs, Exports, and Integrations

### 12.1. Caches and CDNs

Two callers request `GET /v1/accounts/acc_204` with different field permissions. If a shared cache reuses one response without separating by identity/permissions, a response carrying an authorized caller's email can be served to an unauthorized caller.

A conservative policy for private account data:

```http
Cache-Control: private, no-store
```

If caching is needed, design cache keys and authorization checks carefully, fully understanding shared cache behavior, `Authorization`, and related headers. **`Vary: Authorization` does not replace cache isolation and authorization**, and changing permissions complicates invalidation. For sensitive data, `no-store` is usually simpler.

### 12.2. Logs, Traces, Analytics, and Data Exports

A response without email is still unsafe if raw request/response bodies, ORM objects, or full SQL results are written to logs or traces. Ensure that:

- Logs record only necessary details, such as `requestId`, operation, verified principal, and allow/deny decision per policy.
- Tokens, passwords, secret values, and full records containing forbidden fields are never logged.
- Access to logs, support data, and exports is itself authorized.
- When business requirements demand auditing before/after values on critical fields, apply dedicated audit data protection, restricted viewer access, and retention rules.
- Exports, reports, and webhooks **never default to internal schemas** exposing fields already forbidden on standard GETs.

### 12.3. Multi-System Dependency Flaws

If API A calls Service B for customer info, A should request and forward only fields required for the stated purpose. Do not assume that because Service B authorized A, A can relay everything to the end client; service-to-service identity and end-user identity carry different permissions.

When fanning out to downstream services, pass trusted delegation context or re-apply policy at the response boundary. **A service's technical identity** often holds broad operational permissions, which must never become the end user's visibility scope.

## 13. Performance and Consistency of Field Controls

Field-level authorization adds policy evaluation overhead, so design for predictable cost:

- Batch decisions across common fields of a representation rather than calling a policy service separately for every attribute unnecessarily.
- Prefer **evaluating policy once from verified context**, then applying it to projections and serializers.
- Never cache authorization decisions longer than the freshness guarantees of roles, ownership, state, or support cases.
- Fetch only metadata needed for policy decisions; index tenant and access-relationship columns properly.
- On list endpoints, avoid N+1 per-record policy calls; push permission filters into queries alongside field projections.

Decisions must remain accurate under **changing state**. If support access was just revoked, new requests must not keep reading data via stale policy caches. For updates, permission checks and writes should sit inside suitable transactions/concurrency controls to curb **TOCTOU**: permissions or states shifting between check and write.

A GET request may validly read data while access is active, yet that does not mean permission holds for a PATCH minutes later. Every operation must check at execution time.

## 14. Testing Field Permissions: Essential Matrix

Testing **right role on wrong object**, **right object on wrong field**, and **nested updates** catches flaws that an “admin reads account” test misses.

| Case | Principal / Input | Expected Result |
|---|---|---|
| Owner reads profile | Tenant A owner calls `GET /v1/me/profile` | Name, email, phone present; no internal fields |
| Support reads assigned summary | Support assigned to Tenant A case | Permitted summary/case fields; no email/credit limit |
| Support without case | Support calls unassigned case | Resource denied; no fields disclosed |
| Cross-tenant | Tenant B caller requests A's `acc_204` | Cannot read, filter, update, or infer forbidden info |
| Owner edits name | `PATCH` with valid `displayName` | Succeeds per policy and validation |
| Attempts to edit credit limit | `PATCH` adds `creditLimitMinor` | Rejected; no fields modified if policy is atomic |
| Attempts to edit tenant/role | Body contains `tenantId` or `role` | Rejected; no mass assignment |
| Attempts to edit nested field | Body contains `preferences.security.allowExternalExport` | Deep path checked; parent access grants no child permission |
| JSON Patch `move` | `from` reads a forbidden field | Rejected even if destination path is writable |
| Merge Patch deletion | Sends `null` for forbidden field | Cannot clear field via null |
| Field selector | Support requests `fields=contactEmail` | Follows strict/intersect policy; email never returned |
| Secret filter/sort | Caller without permission filters on `riskFlag` | Denied/restricted; no leaks via result count |
| Response serializer | Internal model contains `passwordHash` | Never appears in JSON, logs, or exports |
| Permission caching | Owner then support call same URI | Never serves owner-field response to support |
| Revoked permission | Revoke case/role then retry | Decision reflects new permissions per contract |
| Concurrent update | Field update racing state/permission change | Never bypasses policy; prevents lost updates |
| Job/export/webhook | External channel reads same account | Applies matching field set and disclosure purpose |
| Legacy client | Response adds new optional field | Verify client ignores unknown fields and permissions hold |

Test cases where payloads are **schema-valid yet unauthorized**. Also assert that responses **exclude** forbidden keys, since a serializer bug may not change the HTTP status code.

### 14.1. Testing Authorization Model Invariants

Key invariants to automate:

- Adding a column to a DB model **never automatically** exposes it in API responses.
- Adding a property to a JSON request **never automatically** lets the backend persist it.
- No principal ever receives `passwordHash` via a public API.
- Every read/write by `accountId` enforces matching tenant/permission boundaries.
- Revoking read permission never leaves data accessible via list, export, or cache endpoints.
- Higher privilege in one business domain **never automatically** grants access to all fields in another domain.

These invariants are especially valuable when adding fields or updating ORMs/serializers, catching unintended data exposure from seemingly unrelated code edits.

## 15. Field Changes and API Compatibility

Permission changes can impact clients even when data types stay unchanged:

| Change | Impact |
|---|---|
| Hiding `contactEmail` from a caller group | Clients in that group may assume the field is always present |
| Removing direct write access to `creditLimitMinor` | Legacy requests fail; must migrate to authorized workflow |
| Adding a sensitive field to the DB | Serializing full entities leaks the new field |
| Adding an optional field to response | May affect strict-schema clients; still requires read checks |
| Changing `null` rules in PATCH | May delete or preserve data unexpectedly |
| Changing roles/ABAC conditions | Must re-evaluate both allow and deny cases per field |
| Varying response fields by role | SDKs must model optional/variant fields properly rather than assuming presence |
| Changing cache policies | Can leak data or serve stale data after revocation if uncontrolled |

When tightening field read or write access for security, prioritize data protection while giving clients a valid migration path if feasible. Permission changes are part of the **business and privacy contract**, not merely tweaking role-check code.

For SDKs, model permission-dependent fields as **optional in public responses** or use dedicated endpoints/response schemas. Avoid claiming a field is “required for all callers” in OpenAPI when the server may validly omit it by policy.

## 16. Practical Scenario: Viewing and Editing Customer Profiles

A new API receives this requirement:

> “Support agents need to confirm customers are active and record progress notes. Account owners need to edit their own name and phone number. Finance staff may view credit limits. Nobody may receive password hashes.”

The design breaks into four steps:

1. **Classify data:** `displayName` and `status` are summary; `contactEmail`/`phone` are contact data; `creditLimitMinor` is financial; `internalNote` is case data; `passwordHash` is internal-only.
2. **Define scope by principal/resource:** matching tenant, ownership, case assignment, finance permission, and record state.
3. **Separate operations:** `GET /v1/me/profile`, `PATCH /v1/me/profile`, `GET /v1/support/cases/{id}/account-summary`, a dedicated finance endpoint, and a verified email-change flow.
4. **Test both read and write:** sensitive fields never appear improperly; attempts to edit privileged fields have no effect; permissions hold consistently across endpoints and caches.

Suppose a support agent adds `fields=creditLimitMinor` to the account-summary endpoint. The right result is **not disclosing the credit limit**; the API either rejects the query with a neutral error or returns only the intersection with permitted fields per contract. Having the value in the backend DB creates no right to view it.

Suppose an account owner sends `PATCH /v1/me/profile` with `{"displayName":"New Name","riskFlag":"clear"}`. Policy should **reject the request** per contract and keep `riskFlag` unchanged. If the owner wants to appeal a risk flag, the API must provide a separate review workflow with auditing and an authorized decision-maker.

## 17. Field Control Design Checklist

- [ ] Resource/tenant access checked before deciding field-level permissions.
- [ ] Explicit table or policy per field: who can read, who can write, and in which operations/contexts.
- [ ] `readOnly`/`writeOnly` in OpenAPI never used as the sole security control.
- [ ] All responses built via allowlisted DTOs/projections, never serializing full internal entities.
- [ ] Secret fields (hashes, tokens, internal flags) never exposed unintentionally via APIs.
- [ ] All write requests validated by schema and field path, including nested fields and arrays.
- [ ] No mass assignment; client input cannot set roles, tenants, or server-managed fields.
- [ ] PATCH handles missing/null/replace/remove and checks permissions on all involved paths.
- [ ] Field selectors, `include`, `expand`, search, filters, sorts, aggregations, and exports enforce matching policies.
- [ ] HTTP statuses and errors distinguish structural errors from permission errors without leaking hidden details.
- [ ] Caches, logs, traces, webhooks, and downstream integrations never leak forbidden fields.
- [ ] State- and permission-dependent policies rechecked at execution time with concurrency controls where needed.
- [ ] Negative tests cover roles, tenants, objects, fields, nested paths, and secondary channels.
- [ ] Read/write permission changes evaluated as contract changes with SDK compatibility plans if needed.

**Reading a record does not mean reading every attribute; editing a record does not mean editing every field.** When an API governs **resources**, **fields**, **actions**, and **context**, private data is disclosed strictly as needed, privileged fields are shielded from unauthorized writes, and clients observe consistent behavior across every request/response contract.

### References

- **OWASP API Security Top 10 (2023) — API3: Broken Object Property Level Authorization**: https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/
- **OWASP API Security Top 10 (2023) — API1: Broken Object Level Authorization**: https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/
- **OWASP Authorization Cheat Sheet** (least privilege, deny by default, per-request authorization): https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OpenAPI Specification 3.1** (Schema Object, readOnly and writeOnly): https://spec.openapis.org/oas/v3.1.1.html
- **RFC 7396 — JSON Merge Patch**: https://www.rfc-editor.org/rfc/rfc7396
- **RFC 6902 — JSON Patch**: https://www.rfc-editor.org/rfc/rfc6902
- **RFC 9110 — HTTP Semantics** (401, 403, 404 and HTTP preconditions): https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: https://www.rfc-editor.org/rfc/rfc9457
