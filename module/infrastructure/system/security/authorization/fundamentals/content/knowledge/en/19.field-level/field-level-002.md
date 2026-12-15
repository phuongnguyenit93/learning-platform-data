# Read field permission: read authorization down to individual data fields

A user having permission to view a **customer record** does not mean they may view **every field** of that record. A customer support agent may need a name and phone number to make contact, but does not need an identity document number, internal risk assessment, or salary information. If the API returns the entire record after checking `customer:read`, the user may receive sensitive data that policy never granted.

**Read field permission** determines **which subject, under which action and context, is permitted to receive the value of which field on a specific object**. It is an additional protection layer on top of object-level authorization: check access to **the object** first, then decide which **fields** may be disclosed. Read field permissions must be enforced on the **server**, not merely by hiding columns in the UI.

This lesson belongs to the **Field-level** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, covering authorization by **subject – action – resource – context**, distinguishing authentication from authorization, practicing RBAC/ABAC, object- and tenant-level permissions, policy management, server-side enforcement, auditing, and testing access control vulnerabilities. The lesson focuses on **reading data**; editing fields is a separate action and must not be inferred from read permission.

## 1. Learning objectives

After completing this lesson, you will be able to:

1. Distinguish **record read permission** from **specific field read permission**, and separate both from data edit/export permissions.
2. Design a field permission matrix based on role, relationship to the object, tenant, data classification, and session context.
3. Choose how to respond—**omitting fields, rejecting the request, or partially masking values**—in alignment with the API contract.
4. Write server-side **allowlists/projections** so sensitive fields are not leaked via REST, GraphQL, lists, exports, or nested APIs.
5. Handle derived data, inter-object relationships, caching, search, sorting, and side channels that could expose forbidden fields.
6. Build negative tests, audits, and schema/policy change processes to detect and prevent broken object property level authorization.

## 2. Exact definition of "read field permission"

Suppose the database stores a customer object:

```json
{
  "id": "C42",
  "tenantId": "alpha",
  "ownerId": "u-sales-7",
  "displayName": "Nguyễn An",
  "email": "an@example.test",
  "phone": "0900000000",
  "nationalId": "000000000000",
  "creditLimit": 100000000,
  "internalRiskNote": "Requires additional review",
  "version": 8
}
```

This is **stored data**, not JSON that the API may return freely. An employee with `customer:read` might only be allowed to see:

```json
{
  "id": "C42",
  "displayName": "Nguyễn An",
  "email": "an@example.test"
}
```

The fields `nationalId`, `creditLimit`, and `internalRiskNote` are omitted due to insufficient permission. The record exists and the subject is allowed a partial read, but **lacks permission for the other individual fields**.

| Check level | Question | Example |
|---|---|---|
| **Function-level** | Is calling this function/API allowed? | Has `customer:read` permission |
| **Object-level** | Is reading record C42 allowed? | C42 is in the same tenant and assigned team |
| **Field-level** | Within C42, which fields may be disclosed? | Allow `displayName`, disallow `nationalId` |
| **Context-level** | Do current conditions satisfy sensitive field requirements? | Recent MFA, clearance, purpose of use |

Conclusion: **`customer:read` is not `customer:read:*`**. A role with permission to read customers might only be allowed to read basic fields. Permission on one field also does not grant permission on other records, other resources, or other tenants.

### "Reading a field" is not just seeing it on screen

Leaks can happen anywhere a field value appears or can be inferred: JSON responses, GraphQL nested resolvers, CSV/PDF exports, error messages, caches, search indexes, logs, webhooks, subscriptions, analytics, prefetched data, counts, filters, or sort orders. If a user is not allowed to read `creditLimit` yet the API allows filtering `creditLimit > 1000000`, filter results can still expose information even without displaying the exact number.

## 3. RBAC and ABAC for per-field read permission

RBAC can define field groups viewable per role; ABAC adds subject, object, and context attributes. Illustrative CRM system rules:

| Field | `viewer` | `sales` | `finance` | `compliance` |
|---|---|---|---|---|
| `id`, `displayName` | Yes, if object access suffices | Yes | Yes | Yes |
| `email`, `phone` | No by default | Yes if assigned | Yes if serving approved workflow | Yes per policy |
| `creditLimit` | No | No | Yes if matching tenant and assignment | Yes if granted by separate policy |
| `nationalId` | No | No | No by default | Conditional on clearance/MFA/purpose |
| `internalRiskNote` | No | No | No | Yes per classification policy and business permission |

This is a **hypothetical matrix for learning**, not an authorization standard for every industry. Actual permissions depend on organizational and regulatory requirements. Even when a role permits a field, other conditions must still hold:

```text
Permit read(customer.email) when:
  subject's session/identity is valid
  AND subject has permission to read this customer
  AND customer.tenantId == verifiedActiveTenantId
  AND subject has sales/compliance role per tenant policy
  AND assignment relationship to customer holds (if required)
  AND no overriding Deny policy or missing mandatory attribute error
```

Specifically, `nationalId` may require the `compliance` role, clearance, an approved business justification, and sufficiently fresh MFA evidence. **MFA does not replace permission.** A `viewer` who just completed MFA still does not automatically gain permission to read that field.

### Five-tuple decision model

At the field level, represent a request as:

```text
subject  = user Alice with role, tenant membership, clearance
action   = customer:read_field
resource = customer C42 (canonical ID, tenant, owner, classification)
field    = nationalId (canonical name and field classification)
context  = active tenant, session assurance, purpose, policy version
```

In modeling terms, `field` can be treated as a resource attribute or a **sub-resource**. Either representation works if enforced consistently. Policy must evaluate **the exact field on the exact object**: being allowed to read C42's `email` does not mean being allowed to read C99's `email` when C99 is out of scope.

## 4. Attribute sources and trust boundaries

The **PEP (Policy Enforcement Point)** on the server blocks unauthorized disclosure; the **PDP (Policy Decision Point)** evaluates permissions; the **PIP (Policy Information Point)** supplies trusted attributes; and the **PAP (Policy Administration Point)** manages permission matrices, field schemas, and policy versions.

| Attribute | Authoritative source | Must not be used to self-grant |
|---|---|---|
| `subject.id`, session | Middleware/IdP with verified token and session | `userId` in request body |
| Role, tenant membership, clearance | Verified entitlement/identity service | Client-sent `X-Role: compliance` |
| `customer.tenantId`, owner, team, status | Current database/resource service | Client-entered `tenantId`, `ownerId` |
| Field classification | Server-managed data classification registry | Self-declared `public` label from client |
| MFA event, purpose/approval | Session/step-up service, approved workflow | Unverified `mfa=true` or `purpose=auditing` |
| Clock/expiration | Server and appropriate time service | Client-sent timestamp to bypass expiration |

The client **may choose which fields it wants to fetch**, but that selection is only a **request**, not an entitlement. For example:

```http
GET /api/customers/C42?fields=id,displayName,nationalId
X-Role: compliance
```

The server must parse field names against an allowlist, check permissions from trusted sources, and return only authorized data. The `X-Role` header does not grant roles on its own. If the PIP times out or cannot determine mandatory membership/tenant/classification, it must not fall back to open access by default.

## 5. Designing schemas and the field permission catalog

To avoid each controller picking an ad-hoc set of fields, declare a catalog of fields eligible for API exposure:

| Field metadata | Example | Purpose |
|---|---|---|
| `fieldKey` | `customer.nationalId` | Stable identifier, decoupled from DB column name |
| `classification` | `sensitive-pii` | Determines clearance or use-case requirements |
| `readPermission` / policy | `customer:read_national_id` | Business permission scope |
| `allowedRoles` | `compliance` within tenant | RBAC, without bypassing object-level |
| `contextRequirements` | Fresh MFA, approved purpose | ABAC and session assurance |
| `representation` | `omit` or `masked` | Presentation when permission is lacking |
| `owner` / policy version | Data team and version | Change review and auditing |

**Do not expose all database columns in the API automatically.** Columns like `passwordHash`, `apiKeySecret`, `resetToken`, or internal keys should be **absent** from public response models/registries, even for users with an `admin` role. Field-level authorization does not mean every secret can be opened via a role.

### When adding a new field

Suppose the product team adds `customer.bankAccount`. If the serializer uses `{...customer}`, the new field could immediately appear in every response. The safe approach is **deny by default for new fields**: return it only after it is added to the public field registry, classified, assigned a policy, tested, and approved. Storage schema changes **do not automatically grant API read permission**.

Different API versions or legacy mobile apps may need a consistent response contract, but backward compatibility cannot justify automatically exposing secret fields. If a field is reclassified from public to sensitive, you must review existing caches, logs, exports, and clients that previously received the data.

## 6. From object permission to safe field projection

The ideal flow is **authenticate → identify action → resolve object → decide object permission → decide fields → project data → respond**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant I as PIP + resource store
    participant D as PDP
    C->>E: GET /customers/C42?fields=id,name,nationalId
    E->>E: Authenticate, action=customer:read
    E->>I: Resolve C42 within verified tenant
    I-->>E: Metadata + record from trusted source
    E->>D: CanReadObject(subject, C42, context)?
    D-->>E: Permit / Deny / Indeterminate
    alt No Permit on object
        E-->>C: Deny, disclose no fields
    else Permit on object
        E->>D: CanReadField(subject, C42, each field)?
        D-->>E: Permitted field set / error
        E->>E: Static allowlist + safe projection
        E-->>C: Only permitted fields
    end
```

Note three points:

1. Route-level `customer:read` permission is necessary but **insufficient**; object and field checks are required.
2. Data projection must happen **before the result is serialized or sent over the network**. Never return all fields and rely on the frontend to hide them.
3. Any PDP/PIP failure that prevents proving permission for a sensitive field must **fail closed**; if mandatory object conditions are missing, halt the entire object response.

### Choosing where to enforce projection

- **At the query layer (query projection):** select only server-authorized columns. Reduces sensitive data entering memory and logs. Requires field policy before constructing the query.
- **At an allowlist serializer layer:** from a loaded resource, construct the DTO using only valid fields. Easy to apply per-field rules, though sensitive data may already be in service memory.
- **At BFF/GraphQL resolvers:** still requires centralized policy and server checks. A BFF cannot assume downstream returned pre-filtered data unless the contract between the two services guarantees it.

Layers may be combined, but **no layer may be "skipped" on the assumption another layer handled it**. If the database uses row-level security, that restricts **rows**, not automatically **columns** or nested JSON fields.

## 7. Defining API behavior when a field is denied

There are three common ways to present results, each requiring a clear contract:

| Approach | Example | Advantages | Caveats |
|---|---|---|---|
| **Omit** (drop field) | `{"id":"C42","displayName":"An"}` | Does not send forbidden values | Client distinguishes missing field from `null` |
| **Deny entire request** | `403` or unified error code | Fits when client **explicitly requests** mandatory fields and must receive all of them | Do not leak detailed reasons revealing field names/status |
| **Mask/redact** | `"phone":"***123"` | Useful when business needs partial visibility | Masking is also **data disclosure** and needs its own policy |

Do not treat `"nationalId": null` as equivalent to a hidden field: `null` can mean real data has not been entered; using `null` to mask authorization can cause ambiguity or leak state through comparison. Values such as `"***"` or the last four digits **are still information**; return them only when policy authorizes the *masked form*, never as an automatically safe workaround.

A REST contract may specify: **by default return a safe field set**, and when the client explicitly specifies an unauthorized field, reject globally; another approach is returning the intersection of requested fields and allowed fields. Pick one approach and test it consistently; never let controller A omit, controller B return raw data, and controller C substitute `null` inconsistently.

## 8. TypeScript example: checking object and each field before returning DTO

This example uses a multi-tenant CRM. For clarity, the endpoint accepts a requested field list. The policy here is **strict explicit selection**: if the client requests any unauthorized field, the server rejects the whole request with a generic reason; if the client selects no fields, only the safe default set is returned. Forbidden field data is never disclosed in the response.

```ts
type Role = "viewer" | "sales" | "finance" | "compliance";

type Customer = {
  id: string;
  tenantId: string;  // DB, never from request body
  ownerId: string;
  assignedSalesId: string;
  classification: "normal" | "restricted";
  displayName: string;
  email: string;
  phone: string;
  creditLimit: number;
  nationalId: string;
  internalRiskNote: string;
  version: number;
};

type Subject = {
  id: string;
  active: boolean;
  activeTenantId: string;
  memberTenants: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
  mfaVerifiedAtMs?: number; // from verified session
};

type ReadContext = { sessionValid: boolean; nowMs: number };

// Only fields exposed via API are declared here.
const API_FIELDS = [
  "id", "displayName", "email", "phone",
  "creditLimit", "nationalId", "internalRiskNote",
] as const;
type ApiField = typeof API_FIELDS[number];
const DEFAULT_FIELDS: readonly ApiField[] = ["id", "displayName"];

type Result =
  | { kind: "ok"; data: Record<string, string | number> }
  | { kind: "rejected"; reason: string };

function isApiField(v: unknown): v is ApiField {
  return typeof v === "string" &&
    (API_FIELDS as readonly string[]).includes(v);
}

function resolveRequestedFields(input: unknown):
  | { valid: true; fields: ApiField[] }
  | { valid: false } {
  if (input === undefined) {
    return { valid: true, fields: [...DEFAULT_FIELDS] };
  }
  if (!Array.isArray(input) || input.length === 0 ||
      input.length > API_FIELDS.length || !input.every(isApiField)) {
    return { valid: false };
  }
  return { valid: true, fields: [...new Set(input)] };
}

function canReadObject(s: Subject, c: Customer, ctx: ReadContext): boolean {
  if (!ctx.sessionValid || !s.active) return false;
  if (!s.memberTenants.includes(s.activeTenantId)) return false;
  if (c.tenantId !== s.activeTenantId) return false;
  const roles = s.rolesByTenant[s.activeTenantId];
  if (!Array.isArray(roles) || roles.length === 0) return false;
  // Business assumption: owner, assigned sales, or compliance.
  return c.ownerId === s.id ||
    c.assignedSalesId === s.id ||
    roles.includes("compliance");
}

function isRecentMfa(s: Subject, nowMs: number): boolean {
  const at = s.mfaVerifiedAtMs;
  return typeof at === "number" && Number.isFinite(at) &&
    Number.isFinite(nowMs) && at <= nowMs &&
    nowMs - at <= 5 * 60_000;
}

function canReadField(
  s: Subject, c: Customer, field: ApiField, ctx: ReadContext,
): boolean {
  // Must be called after object-level Permit.
  const roles = s.rolesByTenant[s.activeTenantId];
  if (!Array.isArray(roles)) return false;
  if (field === "id" || field === "displayName") return true;

  if (field === "email" || field === "phone") {
    return (roles.includes("sales") && c.assignedSalesId === s.id) ||
      (roles.includes("compliance") && c.classification === "normal");
  }
  if (field === "creditLimit") {
    return roles.includes("finance") &&
      c.classification === "normal";
  }
  if (field === "nationalId") {
    return roles.includes("compliance") &&
      s.clearance === "restricted" &&
      isRecentMfa(s, ctx.nowMs);
  }
  if (field === "internalRiskNote") {
    return roles.includes("compliance") &&
      s.clearance === "restricted";
  }
  return false; // Field without policy: deny by default
}

// Server-defined getters, never reading arbitrary keys from request.
const FIELD_GETTERS: Record<ApiField, (c: Customer) => string | number> = {
  id: c => c.id,
  displayName: c => c.displayName,
  email: c => c.email,
  phone: c => c.phone,
  creditLimit: c => c.creditLimit,
  nationalId: c => c.nationalId,
  internalRiskNote: c => c.internalRiskNote,
};

function createCustomerView(
  subject: Subject, customer: Customer,
  requestedFields: unknown, ctx: ReadContext,
): Result {
  // In a real app: validate identity, resource, session sources
  // and schemas before constructing Subject/Customer/ReadContext objects.
  if (!canReadObject(subject, customer, ctx))
    return { kind: "rejected", reason: "not_authorized" };

  const selection = resolveRequestedFields(requestedFields);
  if (!selection.valid) {
    return { kind: "rejected", reason: "invalid_field_selection" };
  }
  if (selection.fields.some(field =>
    !canReadField(subject, customer, field, ctx))) {
    return { kind: "rejected", reason: "field_not_authorized" };
  }

  // Build response solely from checked getters.
  const data: Record<string, string | number> = {};
  for (const field of selection.fields) {
    data[field] = FIELD_GETTERS[field](customer);
  }
  return { kind: "ok", data };
}
```

**What the code does right:** checks permissions **on the object first**, allows only registered field names, evaluates server-side role/tenant/clearance/MFA, and never serializes the entire `Customer`. Undeclared fields or fields without `Permit` will not appear in successful responses.

**Learning limitations:** TypeScript types do not guarantee that network/DB data has been verified. Real applications must validate types and completeness of `Subject`, `Customer`, session, and source attributes at runtime; if mandatory `tenantId` or classification is missing, block instead of defaulting favorably. In this example, `finance` has object access only if the subject is also the owner, assigned sales, or holds the compliance role; a real system might use a separate ACL to grant object scope to finance. That is a business decision to express in policy—do not widen object permissions solely to make a field-permission test return `true`.

The sample code intentionally distinguishes **the default field group** from **the client-selected field list**. Product policy may choose to omit unauthorized fields instead of rejecting the entire request, but must never include unauthorized field values in the response. Granting field read permission **does not automatically grant** `customer:update_field` or `customer:export`.

## 9. Query projection: reading only authorized columns

In the previous example, the API loaded both `nationalId` and `internalRiskNote` into memory and filtered them when building the DTO. While correct for the response, this increases the risk of data being logged or leaked via exceptions/telemetry. For highly sensitive data, perform **field-level projection right at the database or resource service** after computing permissions.

### Minimal query for basic fields

```sql
-- Subject/tenant parameters come from verified identity.
SELECT c.id, c.display_name
FROM customers c
WHERE c.id = :customerId
  AND c.tenant_id = :verifiedTenantId
  AND (
    c.owner_id = :verifiedSubjectId
    OR c.assigned_sales_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM customer_acl a
      WHERE a.tenant_id = c.tenant_id
        AND a.customer_id = c.id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_read = TRUE
    )
  );
```

This is an **object-level policy pattern** and does not yet express roles/permissions or all ABAC conditions. Permission conditions from the PDP must be added, or a query proven equivalent to the policy must be used. Just because a row is found does not mean every field is granted.

### Never concatenate arbitrary column names from the request

Incorrect pattern:

```ts
// WRONG: fields come from client; SQL identifiers are not bind parameters.
const sql = "SELECT " + req.query.fields + " FROM customers WHERE id = ?";
```

Even with `customerId` parameterized, concatenating column names lets the client control SQL and potentially read unauthorized columns, causing injection flaws. Bind parameters protect **data values**, whereas most drivers cannot use bind parameters in place of **SQL identifiers**.

To select dynamically, map **only policy-granted fields** to **server-defined constant column names**:

```ts
const COLUMN_MAP = {
  id: "c.id",
  displayName: "c.display_name",
  email: "c.email",
  phone: "c.phone",
  creditLimit: "c.credit_limit",
  nationalId: "c.national_id",
  internalRiskNote: "c.internal_risk_note",
} as const;

// authorizedFields must be computed beforehand by PEP/PDP for the exact subject + resource.
function buildColumnList(authorizedFields: readonly ApiField[]): string {
  return authorizedFields.map(field => COLUMN_MAP[field]).join(", ");
}
```

The function above **does not grant permissions on its own**; it only translates **already permitted** field names into safe SQL fragments from an allowlist. The complete query still needs `WHERE` clauses protecting object/tenant, parameter binding for values, and avoidance of `SELECT *` in serializers or exports. If field permissions depend on **per-row data**, checks must be performed per row or equivalent row group, never decided once based on the first row.

### Column-level security and database views

Database views or DBMS column-level grants can reduce service access privileges. However, if the application accesses the DB with a shared technical account, the DB may not know the **actual user and tenant**. In that case, the application must still pass/apply verified context and enforce the appropriate PEP/PDP. **Row-level security (RLS)** protects rows; **column-level grants/views** can protect columns; the two mechanisms address two different levels.

## 10. REST, GraphQL, and nested data

### 10.1. REST: No endpoint may return a "raw entity"

All of the following endpoints can expose a customer:

```http
GET /customers/C42
GET /customers?team=alpha
GET /teams/T9/customers
GET /orders/O77/customer
GET /customers/C42/activities
```

If one endpoint returns a filtered DTO while another returns the full ORM object, the system remains vulnerable. Share **common serializers/projections** per resource and field policy, and specify the action and context for each entry point.

For instance, an order API returning a nested `customer` object does not mean the caller may view every customer field. Permissions must be checked on the **customer object** and **attached customer fields**, not inferred from `order:read`.

### 10.2. GraphQL: Field resolvers are an authorization surface

GraphQL lets clients select fields:

```graphql
query CustomerDetails {
  customer(id: "C42") {
    id
    displayName
    nationalId
    internalRiskNote
  }
}
```

A GraphQL schema declaring a field **does not mean** every caller may read it. Controls are needed at the resolver/policy layer using session context and the corresponding **parent object**:

```ts
// Resolver pseudocode: parent must be a customer resolved from a trusted source.
const resolvers = {
  Customer: {
    nationalId: async (parent: Customer, _args: unknown, ctx: ApiContext) => {
      const allowedObject = canReadObject(ctx.subject, parent, ctx.readContext);
      const allowedField = allowedObject &&
        canReadField(ctx.subject, parent, "nationalId", ctx.readContext);
      if (!allowedField) {
        throw new ForbiddenFieldError(); // Handle error per GraphQL contract
      }
      return parent.nationalId;
    },
  },
};
```

This snippet is illustrative; `ApiContext` and `ForbiddenFieldError` depend on the specific framework/app. In GraphQL, understand **null bubbling**: if a non-null field's resolver throws an error, the error may bubble up to the parent object or the whole query. Choose nullable/non-null schemas and error handling deliberately; never let a fallback resolver return the raw field when a security resolver errors.

Additional paths to check:

- **Aliases:** the same field requested under another name; never skip checks because the alias does not match the field name.
- **Fragments/nested relations:** fields appearing in fragments or child objects still require permission.
- **DataLoader/caching:** never reuse unfiltered `Customer` data from an admin's request for a viewer; cache by identity/tenant/policy or cache data with enforcement at the return boundary.
- **GraphQL introspection:** knowing a field's name in the schema differs from having permission to retrieve its **value**. Disabling introspection cannot replace field-level authorization.
- **Subscriptions:** events pushed later must check active permissions and field scope at delivery time, rather than assuming subscription-time permissions remain valid indefinitely.

### 10.3. REST sparse fieldsets and GraphQL selections are untrusted data

Clients can request `?fields[]=nationalId` or add fragments; the server must interpret them into **canonical field keys**. Do not check only the first string, and do not allow aliases or field paths such as `customer.nationalId` to bypass the registry. For nested fields, represent paths using a canonical schema, e.g., `customer.contact.email`, and enforce policy at **every resource boundary** along the path.

## 11. Side channels: leaking information without returning values

Restricting response fields is insufficient if the API uses those fields in ways observable by the caller.

| Leak channel | Example | Protection principle |
|---|---|---|
| **Filter** | `?creditLimit_gt=100000000` | Disallow filtering on sensitive fields unless policy grants appropriate inference permission |
| **Sort** | `?sort=nationalId` | Disallow sorting by restricted fields if order reveals information |
| **Aggregate/count** | `count(customers where riskScore=high)` | Require aggregate permission or dedicated inference protection |
| **Error** | "nationalId of C42 does not exist" | Do not reveal status of unauthorized fields |
| **Validation** | API responds differently depending on secret field value | Return only safe reasons; avoid using secret fields as value-guessing oracles |
| **Cache / ETag** | Viewer sees cached admin version or ETag reflects forbidden data | Cache responses per permission/view, generate valid validators |
| **Log/telemetry** | Logging full record JSON before filtering | Log minimal metadata; avoid serializing sensitive data |
| **Export/Webhook** | CSV or event contains unauthorized field | Same field-level policy across all sinks |

### Filtering on a secret field can act as an "oracle"

Suppose `nationalId` is hidden, yet the API allows searching `GET /customers?nationalId=...` and returns `0` or `1`. A user can probe multiple values to determine someone's national ID. **Read field permission must cover query/derived capabilities**, not just payload projection. A dedicated `customer:search_by_national_id` action can be designed for authorized business roles with rate limits, auditing, and minimal responses; never reuse `customer:read` to open search across every field.

### Derived data still originates from the underlying field

If reading `salary` is forbidden, `salaryBand` or `isHighIncome` may disclose partial information. Derived fields require **separate classification and policy**, depending on disclosure level and purpose. Simply converting a sensitive number into a boolean does not prove it is safe to expose.

With aggregated data, metrics can allow inferring information about individuals in very small groups. Appropriate aggregate policies are needed, such as restricting query types, group sizes, filter conditions, or adding dedicated protections. Never assume `count` is harmless.

## 12. Caching, pagination, and real-time data

### Cache by "visible view", not just ID

Do not cache full JSON for `customer:C42` and serve that cache directly to every user. Two readers of the same C42 may have different field permissions; one user might even have permissions revoked or change tenants.

Strategies:

1. **Cache internal data with strict controls**, then always run the field-level serializer on every permitted request.
2. **Cache filtered responses** with keys including subject/role/tenant, policy version, and factors affecting the decision; use appropriate TTL and invalidation.
3. **Never cache sensitive responses publicly**; configure `Cache-Control` or proper protections for browsers/CDNs/proxies, accounting for responses varying by authorization.

Do not rely on `Vary: Authorization` as the sole safeguard: CDN/proxy cache configurations and auth policies must be verified. ETags or 304 responses must also respect current permissions; never use an admin version's 304 to let a viewer reuse a full response.

### Lists with rows having different field permissions

Suppose Alice may read `email` for C42 but not for C43. In `GET /customers`, the response must apply policy **per row**, or use a query proven equivalent to the policy. Never evaluate field decisions on the first row and reuse them for all rows.

```json
{
  "items": [
    {"id":"C42","displayName":"An","email":"an@example.test"},
    {"id":"C43","displayName":"Bình"}
  ]
}
```

This example uses **omit** for unauthorized fields and assumes both C42 and C43 pass object-level permission. If the client explicitly requests `email` across all rows, the API must decide between an **all-or-nothing** or **per-row omission** policy and document it. Never let page 1 apply a field filter while page 2 uses a raw serializer.

### Permissions changing during streams or subscriptions

For streaming responses, CSVs, or WebSockets, roles/ACLs and classifications can change while data is generated. A clear consistency model is required: an authorized snapshot under policy, re-checking per chunk, or terminating the stream when active permissions can no longer be guaranteed. Never assume a `Permit` at connection open remains valid forever.

## 13. Separating read, write, export, mask, and reveal permissions

**Field read permission** differs from:

| Action | Meaning | Why it cannot be inferred from read |
|---|---|---|
| `customer:read_field` | Receive permitted field value | Only discloses information |
| `customer:update_field` | Modify field value | Viewing an email does not implicitly allow changing it |
| `customer:export_field` | Include field in bulk download | Export expands copying scope and persistence of data |
| `customer:reveal_sensitive` | View full form instead of masked value | Permission to see `***1234` is not permission to see the full number |
| `customer:search_by_field` | Use field as a lookup condition | Can disclose information indirectly through results |
| `customer:share_field` | Grant another subject access to the field | Changes ACLs; different risk from viewing |

**Mass assignment** is also related: an endpoint authorized for `customer:update` must not accept `{"nationalId":"...","tenantId":"..." }` and write everything without a write policy for those fields. This is a separate boundary, yet it must align with read permissions to avoid exposing data after manipulating fields.

If the API supports **masking**, define a valid representation, such as `phoneLast4`, with its own permission. Masking does not automatically render data harmless: trailing digits of account numbers, phone numbers, or salary bands can still be sensitive and require accurate classification.

## 14. Read field permission test matrix

Set up tenants `alpha` and `beta`. Alice is sales in `alpha`, assigned to C42, not assigned to C43. Bob is finance in `alpha`, with read ACL on C43. Chi is compliance in `alpha`, with `restricted` clearance. D9 belongs to `beta`. Policy from the TypeScript example: object must match tenant and ACL/relationship; `nationalId` requires compliance, restricted clearance, and MFA within 5 minutes.

| ID | Scenario | Expectation |
|---|---|---|
| F01 | Alice requests `id,displayName` on C42 | Permits only those two fields |
| F02 | Alice requests `email` on C42 | Permits if sales role and assigned |
| F03 | Alice requests `nationalId` on C42 | Does not output value; strict API rejects |
| F04 | Alice requests any field on C43 without object permission | Denied before field-level |
| F05 | Bob (finance) has object ACL on C43 and requests `creditLimit` | Permits if field conditions hold |
| F06 | Bob requests `internalRiskNote` despite finance role | Denied |
| F07 | Chi (compliance), valid tenant/ACL, restricted clearance, fresh MFA | Permits `nationalId` when full policy holds |
| F08 | Chi has compliance role but stale or missing MFA | Denies `nationalId` |
| F09 | Chi has fresh MFA but standard clearance | Denies `nationalId` |
| F10 | Alice has permission on C42 in `alpha`, tries an ID in `beta` | Returns no fields |
| F11 | Client sends `X-Role: compliance` and `mfa=true` | Does not alter decision |
| F12 | Client requests field not in registry | Returns field selection error; no raw property |
| F13 | Database adds `bankAccount` column before serializer policy exists | Does not expose new column |
| F14 | `GET /customers` includes C42 and C43 with different permissions | Applies projection per record |
| F15 | GraphQL uses alias/fragment to request `nationalId` | Still denied by field policy |
| F16 | GraphQL nested `order.customer.nationalId` | Re-evaluates permission on customer and field |
| F17 | Client uses `?sort=nationalId` or `?nationalId=...` | No side channel without appropriate search/sort permission |
| F18 | Export or webhook invoked via separate path | Does not output restricted fields |
| F19 | Cache previously held compliance response, then viewer reads C42 | Viewer does not receive sensitive fields |
| F20 | Role/clearance revoked while cache still exists | Decision obeys committed freshness |
| F21 | PIP returns missing `tenantId`/classification or invalid schema | Fail closed; do not default field to public |
| F22 | Request has duplicate, empty, overlong, or mistyped field list | Normalized or rejected per contract |
| F23 | `403` response contains secret field value in error/trace | Test detects; no data leak |
| F24 | Derived field `salaryBand` has unclear permission | Must have explicit policy before disclosure |
| F25 | Expired session or MFA timestamp in the future | Does not grant sensitive field permission |

### Illustrative unit tests for the DTO builder

```ts
// Assumes importing functions/types from section 8 and Jest/Vitest expect.
const NOW = 1_800_000_000_000;
const customer: Customer = {
  id: "C42", tenantId: "alpha", ownerId: "owner-1",
  assignedSalesId: "alice", classification: "normal",
  displayName: "An", email: "an@example.test", phone: "0900000000",
  creditLimit: 100_000_000, nationalId: "000000000000",
  internalRiskNote: "Internal only", version: 8,
};
const alice: Subject = {
  id: "alice", active: true, activeTenantId: "alpha",
  memberTenants: ["alpha"], rolesByTenant: { alpha: ["sales"] },
  clearance: "standard",
};
const ctx: ReadContext = { sessionValid: true, nowMs: NOW };

const base = createCustomerView(alice, customer, undefined, ctx);
expect(base).toEqual({
  kind: "ok", data: { id: "C42", displayName: "An" },
});

const contact = createCustomerView(alice, customer, ["email"], ctx);
expect(contact).toEqual({
  kind: "ok", data: { email: "an@example.test" },
});

expect(createCustomerView(alice, customer, ["nationalId"], ctx).kind)
  .toBe("rejected");
expect(createCustomerView(alice, { ...customer, tenantId: "beta" },
  ["id"], ctx).kind).toBe("rejected");
expect(createCustomerView(alice, customer, ["bankAccount"], ctx).kind)
  .toBe("rejected");

const chi: Subject = {
  ...alice, id: "chi", clearance: "restricted",
  rolesByTenant: { alpha: ["compliance"] },
  mfaVerifiedAtMs: NOW - 60_000,
};
expect(createCustomerView(chi, customer, ["nationalId"], ctx).kind)
  .toBe("ok");
expect(createCustomerView({ ...chi, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  customer, ["nationalId"], ctx).kind).toBe("rejected");
```

These tests verify field-selection and object-level logic against mock data. They **do not prove** that real HTTP routes use the serializer, that the PIP has accurate data, or that database queries read only safe columns. Integration tests must inspect real responses, compare **the exact set of keys** and **values** (not just status codes), test lists/GraphQL/exports/caches, and assert that logs/errors do not contain forbidden fields.

### Checking error precedence order

If a subject is not allowed to read C42, the API should deny the object before revealing which fields exist. If the PIP cannot supply mandatory tenant or resource classification, do not classify fields as public; return an indeterminate state and have the PEP block. Never return `200` with raw data when the serializer throws an exception.

## 15. Auditing, operations, and field policy lifecycle

Field-level auditing should provide evidence of *who was disclosed which field groups* without becoming a repository of secret data itself:

- Verified subject/tenant, action, canonical resource type/ID, and request correlation ID.
- List of **field names or classification groups** requested/permitted/denied, at the level required by logging policy.
- Decision `Permit/Deny/Indeterminate`, reason code, and policy version.
- Required attribute sources and freshness of role/ACL/session where relevant; do not store full identity tokens.
- Endpoint/serializer, enforcement outcome, and response format (REST, GraphQL, export) to aid investigation.

Never place `nationalId` **values**, emails, risk notes, tokens, or raw payloads into audits. For highly sensitive fields, consider logging only **field groups** or policy codes rather than specific field names if logging names is unnecessary.

When roles, schemas, or classifications change, review **every path using the field**: detail APIs, lists, search, sorting, aggregates, GraphQL, exports, webhooks, events, caches, and logs. New policies must include denial tests across different roles, tenants, and records. Do not interpret a wildcard `read:*` as permitting every new field if that expands permissions unintendedly.

For operability, monitor signals such as requests blocked due to unauthorized fields, invalid schemas, missing attributes, PIP/PDP errors, policy version mismatches, leaks caught by contract tests, and abnormal cache hits. Increases in errors after schema changes should be investigated rather than "fixed" by bypassing the projection step.

## 16. Scenario exercise: HR API and salary fields

A multi-tenant HR platform exposes `GET /employees/:id`. Stored fields:

```json
{
  "id": "E42",
  "tenantId": "north",
  "name": "Mai",
  "department": "Engineering",
  "salary": 50000000,
  "bankAccount": "sensitive-value",
  "performanceNote": "confidential",
  "managerId": "M7"
}
```

Intended policy:

- `employee:read` lets a manager read employees within their management scope in the right tenant.
- `name` and `department` can be viewed when object-level permission suffices.
- `salary` requires `employee:read_salary` permission, proper responsibility, and session assurance per policy.
- `bankAccount` requires its own protection policy and is not returned by default just for having `employee:read`.
- `performanceNote` may be read only by designated groups and must not be automatically emitted in `GET /employees`.

Incoming requests:

1. Manager M7 reads E42 with `fields=name,department,salary` without `read_salary` permission.
2. Manager M7 tries `?sort=salary` and `?salary_gt=40000000` on the employee list.
3. Alice in tenant `south` knows ID E42 and tries `GET /employees/E42`.
4. A GraphQL query fetches `team { employees { bankAccount } }` where root `team` is authorized.
5. A developer adds `taxIdentifier` to the entity and changes the serializer to `{...employee}`.
6. The system caches an HR employee's response who has salary view permission, then serves it to a manager lacking salary permission.

**Task:** For each scenario, identify the required protection layer, safe response, how to test at HTTP/database/cache layers, and necessary policy/schema changes.

**Hints:** Object-level before field-level; without salary permission, never reveal values even via sort/filter; cross-tenant has no record permission; nested resolvers must check employee and field permissions; new fields are excluded from public DTOs by default; cached responses must be separated by permissions or re-filtered before returning. Any masked field requires its own policy governing how much information remains disclosed.

## 17. Implementation checklist and key takeaways

Before releasing a data-returning API, verify:

1. **Authentication**, endpoint permissions, **object-level**, and **field-level** are all enforced on the server for the exact subject, action, resource, context, and tenant.
2. Every returned field is in a **public schema/allowlist** with classification, policy owner, and approved read permissions.
3. Reading a field and editing/exporting/searching/sharing it are **distinct actions**; do not use a broad `read` permission to imply every behavior.
4. Response DTOs are built only from permitted getters/columns; never use `SELECT *`/`{...entity}` to send raw data.
5. REST, list, nested, GraphQL, subscription, export, webhook, and event paths share the same data boundaries.
6. Derived fields, sorting, filtering, counts, masking, and error messages do not become indirect unauthorized read channels.
7. Caches and query data are segregated by tenant, permissions, and policy version, or re-filtered per request.
8. Missing attributes, PIP/PDP timeouts, invalid schemas, or undefined fields result in **default deny/fail closed**, never returning broader data.
9. Negative tests exist across roles, objects, tenants, clearances, MFA, new fields, and secondary paths; verify **response contents**, not just HTTP codes.
10. Logs/audits provide enough traceability for decisions without containing denied sensitive values.

**Key takeaway:** **Read field permission** decides *which fields may be viewed* on the **exact object** already authorized. RBAC can grant permission groups, while ABAC adds tenant, relationship, classification, and context; PEP enforces server-side, PDP evaluates, PIP supplies facts, and PAP manages policies. Only allowlist projections with default-deny rules, verified across every API and data path, can prevent sensitive field exposure even when initial object access is valid.
