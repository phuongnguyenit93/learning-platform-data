# Preventing Unintended Updates via Disallowed Fields

An API allowing users to edit an order's **shipping note** does not mean users may also edit its **owner**, **owning organization**, **total amount**, or **payment status**. If the server accepts every field in JSON and copies it straight into the data record, a completely syntactically valid request can produce changes that violate business rules.

This issue is commonly called **mass assignment** or **overposting**: automatically binding properties from client-supplied data into internal objects without an appropriate field allowlist and update authorization. In APIs, this is a risk associated with **Broken Object Property Level Authorization (BOPLA)**: the caller is authorized to access a resource yet can manipulate properties they are not permitted to modify.

This lesson belongs to the chapter **Protecting APIs Against Untrusted Input and Traffic**, part of the **INTEGRATION_API_FUNDAMENTALS** module. When designing an API as a contract between systems, you must explicitly define **which fields the client may send**, **which fields the server owns**, **which permissions apply to each field**, and **how the server rejects unintended updates**. Type-checking JSON is only the first step; controlling write permissions protects semantics and integrity.

## 1. A Small Update Flaw Can Alter Critical Data

Suppose the API supports editing the shipping note and shipping address while an order is still in **draft** state:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-901-v7"

{
  "shipping_note": "Deliver during business hours",
  "shipping_address": {
    "city": "Hà Nội"
  }
}
~~~

This is a valid request **if** the caller is authorized to update the order, its state allows modification, and the contract accepts those fields. However, an untrusted client can include extra fields that should only be managed by the server:

~~~json
{
  "shipping_note": "Deliver during business hours",
  "tenant_id": "org_other",
  "owner_id": "user_other",
  "total_amount": 0,
  "payment_status": "paid",
  "status": "delivered"
}
~~~

The server **must not treat extra fields as valid just because JSON parsing succeeds**. Those values could transfer ownership, corrupt reconciliation, or bypass fulfillment workflows if written directly to the database.

A dangerous implementation might follow this idea:

~~~typescript
// DO NOT DO THIS: caller-controlled body copied straight into persistence object.
const input = await request.json();
Object.assign(orderRecord, input);
await orderRepository.save(orderRecord);
~~~

This snippet **illustrates a design flaw**, not a recommended implementation. Even when an ORM tracks changes, uncontrolled bulk property assignment can still write fields the client should never decide.

**Key takeaway:** protection cannot rely on the UI displaying only two input boxes. API callers can craft raw HTTP requests, edit JSON, run scripts, or use modified clients. **The trust boundary sits on the server**, where data must be decoded, validated, authorized, and mapped intentionally.

## 2. Classifying Properties by Decision Authority

Before designing the request schema, group fields by ownership:

| Field Category | Order Examples | Update Rules |
| --- | --- | --- |
| **Client-editable** | shipping_note, selected shipping_address fields | Modifiable only via appropriate endpoints and states |
| **Server-owned** | tenant_id, owner_id, created_at | Determined by server from verified context or internal events |
| **Computed/derived** | total_amount, tax_amount, risk_score | Calculated by business rules; never trust client-asserted numbers |
| **Lifecycle-controlled** | status, payment_status, fulfilled_at | Changed only through authorized operations and transition guards |
| **Privileged** | approval_override, credit_limit | Requires dedicated privileges and typically auditing |
| **Read-only projection** | customer.display_name, last_modified_by | May appear in responses but never accepted as writable properties |
| **Reference relations** | customer_id, product_id | Restricted by tenant, access rights, and resource state |

A property **appearing in a response** is in no way synonymous with **being allowed in an update request**. This is why data contracts should be split per operation instead of reusing a single object schema for all requests and responses.

### 2.1. Write Permission Depends on More Than Field Name

Not every property has a static "editable" or "non-editable" label. For example:

| Field | Buyer in draft | Buyer in confirmed | Operations Staff |
| --- | --- | --- | --- |
| shipping_note | Editable | Policy-dependent | Editable if delegated |
| shipping_address | Editable | Usually requires separate change flow | Per operational workflow |
| status | Not directly editable | Not directly editable | Performs authorized business action |
| total_amount | No | No | Not directly editable; uses calculation/adjustment flow |
| tenant_id | No | No | Cannot arbitrarily transfer ownership |
| approved_by | No | No | Recorded by server from the actual approving identity |

Thus, **field-level authorization** is decided by **subject + action + resource + state + field**. A parser-level field allowlist prevents accepting out-of-contract fields, but the server must still enforce permission/business checks before writing.

## 3. Distinguishing Schema Validation from Permission Checks

There are at least four independent questions:

1. **Is the JSON syntactically valid?** Can the body be parsed?
2. **Are the fields in the update contract?** Does the API permit sending `shipping_note` while forbidding `tenant_id`?
3. **Are the values valid?** Is the note too long, is the address the right type, is the currency valid?
4. **Is the caller authorized to modify that field in the current situation?** May the buyer change the address after handoff to the carrier?

If a schema merely permits any field of the right type, a request with `"payment_status": "paid"` could pass validation even though the buyer has no right to confirm payment.

Conversely, even if an administrator has authority to update a field through a dedicated process, the **shipping-note edit endpoint** should still reject that field. A caller's privileges do not automatically change an endpoint's semantics.

### 3.1. Input Is Untrusted Even from Internal Systems

In service-to-service integrations, calling systems can also suffer serialization bugs, pass entire objects accidentally, or be compromised. A service holding a valid token does not mean its request body may overwrite every column. The server must still:

- Verify client identity and operation permissions.
- Apply the request schema matching the endpoint, version, and resource type.
- Accept only fields in the permitted allowlist.
- Verify invariants, relationships, and current state.
- Record audit logs for sensitive actions per policy.

The mindset **"trusted client, so it can write any property"** makes security boundaries hard to govern as integrations grow.

## 4. Separating Request DTOs / Input Models from Database Entities

An effective safeguard is maintaining a **separate request model** per operation and mapping only published fields. For example, the orders API supports an intentional update:

~~~json
{
  "shipping_note": "Leave at reception desk",
  "shipping_address": {
    "city": "Đà Nẵng",
    "postal_code": "550000"
  }
}
~~~

This request does not contain `tenant_id`, `owner_id`, `status`, `total_amount`, or `version`. Those fields may exist on the internal entity, but they are not part of this patch contract.

### 4.1. JSON Schema Restricting Input Fields

Example schema for a selective update payload using JSON Schema Draft 2020-12:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderEditableFields",
  "type": "object",
  "minProperties": 1,
  "additionalProperties": false,
  "properties": {
    "shipping_note": {
      "type": ["string", "null"],
      "maxLength": 500,
      "description": "null removes the note per Merge Patch convention"
    },
    "shipping_address": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "city": {
          "type": "string",
          "minLength": 1,
          "maxLength": 120
        },
        "postal_code": {
          "type": "string",
          "maxLength": 20
        }
      }
    }
  }
}
~~~

Setting `additionalProperties: false` at the top level rejects keys other than `shipping_note` and `shipping_address`; in the nested object, it rejects fields other than `city` and `postal_code`. You must check **every nested level**: placing `additionalProperties` on the root object does not automatically restrict child objects.

This schema illustrates a **structurally permitted field set**, without yet proving that:

- The caller has permission to update the order.
- The order is still in an editable state.
- City and postal_code actually match according to address rules.
- The final values after merging satisfy all resource constraints.
- Tenant or other cross-resource relationships are not violated.

Those conditions must be checked in business logic and appropriate data boundaries. JSON Schema describes and validates structure; **it does not replace authorization**.

### 4.2. `readOnly` in Schemas Is Not a Security Gate

In OpenAPI, `readOnly` is commonly used to describe fields that appear only in responses or should not be sent by clients for writes. However, documentation annotations **do not automatically cause every server/framework to reject writes**. Having `readOnly` in OpenAPI or annotations in JSON Schema is never a reason for the server to skip input and permission checks.

Use **dedicated request schemas** instead of reusing the response schema:

| Contract | Typical Fields |
| --- | --- |
| CreateOrderRequest | customer_id, items, shipping_address |
| UpdateOrderRequest | shipping_note, selected shipping_address fields |
| ConfirmOrderRequest | expected_version or required business parameters |
| OrderResponse | id, tenant_id, status, total_amount, created_at, version plus displayable data |

These names are examples. The point is that **each operation has an input field set independent of the entity and response structures**, preventing accidental privilege expansion when columns are added to the entity.

## 5. PATCH, PUT, and the Meaning of Omitted Fields

Choosing an HTTP method does not by itself define which fields may be edited. The server must publish explicit update scope per method and media type.

### 5.1. PATCH Updates Only Permitted Parts

For an API supporting **JSON Merge Patch**:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-901-v7"

{
  "shipping_note": "Deliver after 5 PM"
}
~~~

In the JSON Merge Patch model (RFC 7396), an **omitted** field means **no change requested** for that field; for object members, **null** means **remove the member** under the merge operation. The API must clarify how this maps onto the business model. For example:

~~~json
{
  "shipping_note": null
}
~~~

This payload requests removing the `shipping_note` member in the target JSON under Merge Patch; the server can map this to "clear the note" if the contract permits. It **does not mean** the caller may set any arbitrary field to NULL. If clearing an address is forbidden by policy, the server must reject it.

Given:

~~~json
{
  "shipping_address": {
    "city": "Đà Nẵng"
  }
}
~~~

JSON Merge Patch applies recursively to objects, so other members of `shipping_address` are preserved when unmentioned. **However, merging does not mean blindly merging JSON into the entity is valid.** The server must validate the payload, check child-field permissions, apply a controlled merge, and validate the resulting resource state.

**Important note:** JSON Merge Patch has limitations when representing an actual null value distinct from removing a member. If business logic must distinguish those two meanings, consider another media type or a dedicated endpoint, and document it in the contract.

### 5.2. PUT Is Not a License to Write the Entire Database Entity

**PUT** carries the semantics of replacing or creating the representation of the target resource per the contract. Yet the resource representation a client may submit need not contain server-managed fields. The server must distinguish a **valid write representation** from the full persistence structure.

For example, PUTting a user profile resource does not mean the client may alter `is_admin` or `tenant_id`. If an endpoint supports full replacement of client-owned fields, the contract must define which fields reset to defaults when omitted, which fields belong to the server and are non-writable, and how forbidden fields are rejected.

### 5.3. JSON Patch Must Validate Every Target Path

Another API might use **application/json-patch+json** (RFC 6902):

~~~json
[
  {
    "op": "replace",
    "path": "/shipping_note",
    "value": "Deliver before 6 PM"
  }
]
~~~

With this format, allowlisting cannot check only top-level field names: you must validate the **path**, the **op** operation, the target element, and permissions for nested fields. Operations targeting `/status`, `/tenant_id`, `/items/0/unit_price`, or structural edits that indirectly alter computed data must be governed by policy.

Operations such as **move** and **copy** also carry **from**, so both source and destination plus side effects must be checked. Do not inspect only the raw string prefix of the path; decode the JSON Pointer per standard rules before matching against allowed paths. A JSON Patch library can apply syntactically valid edits while remaining **unaware of system authorization rules**.

## 6. Allowlists Must Be Enforced at Mapping and Write Time

A robust strategy is an **allowlist**: explicitly define accepted fields at the endpoint and map only those fields into the update object. Avoid a **denylist** model that only blocks a few currently sensitive fields; when new properties are added to the entity, denylists easily miss them.

TypeScript example illustrating payload validation and constructing an intentional changeset:

~~~typescript
type UpdateOrderInput = {
  shipping_note?: string | null;
  shipping_address?: {
    city?: string;
    postal_code?: string;
  };
};

const ROOT_KEYS = new Set(["shipping_note", "shipping_address"]);
const ADDRESS_KEYS = new Set(["city", "postal_code"]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function parseUpdateOrderInput(raw: unknown): UpdateOrderInput {
  if (!isRecord(raw) || Object.keys(raw).length === 0) {
    throw new Error("INVALID_REQUEST_BODY");
  }
  for (const key of Object.keys(raw)) {
    if (!ROOT_KEYS.has(key)) throw new Error("FIELD_NOT_WRITABLE");
  }

  const update: UpdateOrderInput = {};
  if (Object.hasOwn(raw, "shipping_note")) {
    const note = raw.shipping_note;
    if (note !== null && (typeof note !== "string" || note.length > 500)) {
      throw new Error("INVALID_SHIPPING_NOTE");
    }
    update.shipping_note = note;
  }

  if (Object.hasOwn(raw, "shipping_address")) {
    const address = raw.shipping_address;
    if (!isRecord(address)) throw new Error("INVALID_SHIPPING_ADDRESS");
    for (const key of Object.keys(address)) {
      if (!ADDRESS_KEYS.has(key)) throw new Error("FIELD_NOT_WRITABLE");
    }
    const cleanAddress: UpdateOrderInput["shipping_address"] = {};
    for (const key of ["city", "postal_code"] as const) {
      if (Object.hasOwn(address, key)) {
        const value = address[key];
        if (typeof value !== "string") throw new Error("INVALID_ADDRESS_FIELD");
        cleanAddress[key] = value;
      }
    }
    update.shipping_address = cleanAddress;
  }
  return update;
}
~~~

This snippet shows that **fields outside the allowlist raise errors** and only validated values enter the update structure. It is an abbreviated illustration, omitting full address length constraints, address rules, normalization, field permissions, and general JSON Merge Patch edge cases; real systems should use thoroughly tested validation/schema mechanisms. **TypeScript types do not protect runtime data**: the raw value parsed from a request remains untrusted data.

Business-layer mapping must also be explicit:

~~~typescript
// Conceptual illustration; depends on actual repository and transaction boundaries.
async function updateOrder(raw: unknown, actor: AuthenticatedActor, orderId: string) {
  const input = parseUpdateOrderInput(raw);
  const tenantId = await requireAuthorizedTenant(actor, "orders:write");
  const order = await repository.findByTenantAndId(tenantId, orderId);
  if (!order) throw new Error("ORDER_NOT_FOUND");
  if (order.status !== "draft") throw new Error("ORDER_UPDATE_CONFLICT");
  await authorizeFields(actor, order, Object.keys(input));

  const changes: Record<string, unknown> = {};
  if (Object.hasOwn(input, "shipping_note")) {
    changes.shipping_note = input.shipping_note;
  }
  if (Object.hasOwn(input, "shipping_address")) {
    changes.shipping_address = mergeAndValidateAddress(
      order.shipping_address,
      input.shipping_address
    );
  }
  return repository.updateAuthorizedOrder({
    tenantId,
    orderId,
    expectedVersion: order.version,
    changes
  });
}
~~~

`AuthenticatedActor`, `requireAuthorizedTenant`, `authorizeFields`, `mergeAndValidateAddress`, and `repository` represent hypothetical system components, not built-in functions. The update must enforce **tenant, version, and status** conditions at an appropriate consistent write boundary, not rely solely on the previously read object. On a successful update, fields such as `updated_at`, `updated_by`, and `version` should be recorded by the server according to system rules.

### 6.1. SQL Updates Must Set Only Permitted Columns

Example conditional update statement:

~~~sql
UPDATE orders
SET shipping_note = :validated_shipping_note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND status = 'draft'
  AND version = :expected_version;
~~~

The server must check the affected row count, distinguishing missing records from status/version conflicts per contract. For optional fields omitted from a PATCH, never use the statement above to overwrite existing values: construct the updated column set **from fields that are both permitted and actually present**. Never concatenate untrusted column names from JSON into SQL.

**Never use `tenant_id` from the request body as an authorization condition.** Use the tenant determined from the verified authentication and authorization context. A payload containing `tenant_id` must be handled under the policy rejecting unsupported fields rather than altering operation scope.

## 7. Nested Fields, Arrays, and Relations Are Easy to Miss

A root-level allowlist is insufficient to protect nested objects:

~~~json
{
  "shipping_address": {
    "city": "Đà Nẵng",
    "verified_by": "admin",
    "is_verified": true
  }
}
~~~

If the endpoint only allows editing `city` and `postal_code`, then `verified_by` and `is_verified` must be rejected or handled by explicit rules. Never let a deep-merge utility automatically write those two fields into the database.

Similar risks arise with:

- **Nested objects:** account details, addresses, payment settings, or approval criteria.
- **Arrays:** updating a line item could accidentally allow editing `unit_price` or `discount` that must be server-computed.
- **Reference relations:** changing `customer_id` or `product_id` can point to another tenant's object; verify permissions and existence within valid scope.
- **Dynamic maps:** key/value maps, custom attributes, or client-defined metadata must have namespaces and restriction policies so they cannot collide with system fields.
- **Bulk updates:** every object and every element in a batch must go through authorization and validation; never validate only the first item.

### 7.1. Validate Before and After Applying Updates

An order might appear valid when `quantity` and `unit_price` are checked individually, yet the total amount after updating becomes inconsistent. If a client may only change `quantity`, the server must recompute total amount from authoritative pricing and verify invariants.

Similarly, an address might pass per-field validation yet still be ineligible for delivery in supported regions. An update flow should therefore:

1. Authenticate and authorize the request.
2. Parse and restrict permitted fields/paths.
3. Validate input value types and rules.
4. Apply intentional changes onto the current state.
5. Verify invariants and permission/business conditions against the **resulting state**.
6. Persist atomically, check for conflicts, and only then emit events per architecture.

Never persist part of an update before noticing another field is invalid, leaving the database partially modified contrary to contract. For multi-resource operations, publish clear atomicity boundaries and partial-success semantics if applicable.

### 7.2. Duplicate Keys, Casing Differences, and Field Name Transformations

Some systems transform field names from `snake_case` to `camelCase`, normalize Unicode, drop unknown fields, or allow aliases. If processing layers disagree, a field may pass a validator under one name and later map to a different property in the ORM.

Never assume:

- Validators and serializers interpret field names identically.
- JSON with duplicate keys is always rejected: parsers can behave differently.
- Alias/normalization mechanisms cannot map two different names to the same property.
- An object map safely allows assigning arbitrary user-supplied keys.

The solution is **one trusted normalization and parsing point**, validating the schema after normalization, defining clear rules for duplicate keys, and tightly controlling persistence mapping. In JavaScript, never use unchecked key names to arbitrarily mutate internal objects; that is also a source of prototype pollution vulnerabilities in certain object-handling patterns.

## 8. Reject or Ignore Disallowed Fields?

Two design options are commonly debated:

| Handling Strategy | Benefits | Risks and Considerations |
| --- | --- | --- |
| **Reject the entire request when out-of-contract fields appear** | Surfaces client bugs early; protects against unintended writes; easy to test | Older clients sending extra fields may break on incompatible contract changes |
| **Ignore unsupported fields** | Tolerates extra fields under some evolvable contracts | Clients may think the field was updated; hides serialization bugs and complicates diagnostics |

For endpoints **writing sensitive data or causing business effects**, **rejecting disallowed fields** is usually easier to govern. If choosing to ignore, you must distinguish:

- **Unrecognized fields (unknown)** sent by future clients.
- **Known fields the caller lacks permission to write (forbidden)**.
- **Server-owned / read-only fields**.

Never silently accept a known forbidden field and return success as if the change occurred. Regardless of error-response policy, **never write forbidden fields to persistence**. In some APIs, to avoid leaking authorization details, the response may use a generic error while the actual enforcement logic remains exact.

### 8.1. Returning Structured Errors

When a client sends a server-owned field in a PATCH, an API convention might return:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/field-not-writable",
  "title": "Request contains non-writable fields",
  "status": 422,
  "code": "FIELD_NOT_WRITABLE",
  "invalid_params": [
    {
      "name": "payment_status",
      "reason": "Field is not permitted to be updated via this endpoint."
    }
  ]
}
~~~

`422` is one contract option when the body is syntactically valid but violates input rules; other APIs may use `400 Bad Request` for unsupported fields. `403 Forbidden` may fit when the cause is insufficient caller permissions. `409 Conflict` fits when current state forbids the update, while `412 Precondition Failed` applies to HTTP preconditions such as `If-Match` mismatching the target resource's ETag.

No single HTTP code suits every field error; what matters is **distinguishing causes and publishing them consistently**. The example body uses **Problem Details** per RFC 9457; `code` and `invalid_params` are API-defined extensions. Never return current values of sensitive fields or another tenant's data merely to explain an error.

### 8.2. Failures Must Cause No Side Effects

If a request contains a valid `shipping_note` alongside a forbidden `payment_status`, the API should treat this as a **fully rejected request** under the example policy. Do not save the note and return an error only for `payment_status` unless a partial-success mechanism is explicitly published.

Clients need to know whether the request made no changes or partially wrote data. For most single-resource PATCHes, callers expect atomic updates. The server must test database state, events, and audit logs after errors.

## 9. Field-Level Permissions Vary by State and Role

A structurally valid field list is still insufficient when permissions vary by actor and state:

| Situation | Field | Decision |
| --- | --- | --- |
| Order owner edits in **draft** | shipping_note | Can be allowed |
| Order owner edits while **shipping** | shipping_note | May reject with 409 or require a special flow |
| User lacks tenant membership | shipping_note | Reject per authorization policy |
| Authenticated payment service | payment_status | Updated only via verified flow/webhook with separate invariants |
| Buyer directly sends payment_status | payment_status | Disallowed via order PATCH |
| Staff with approval authority | approved_by | Server records from approving identity, never trusts client value |

**Do not confuse field write permission with field visibility.** A user may read `payment_status` to track an order without having permission to change it. Another user may submit sensitive data for verification without having permission to read the raw value back. Input and output policies must be evaluated separately.

### 9.1. Do Not Escalate Privileges by Changing Tenant or Owner

In multi-tenant systems, `tenant_id`, `organization_id`, and `owner_id` must be determined or verified from trusted context. If a client sends an arbitrary tenant ID when creating a resource, the server must never trust it as valid ownership.

~~~sql
-- Illustrative query reading a resource within authorized scope.
SELECT id, tenant_id, owner_id, status, version
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
~~~

On updates, the tenant condition should remain in the write statement alongside version/state guards for concurrency. `owner_id` or `tenant_id` must never be copied from an update body; if ownership transfer is a business feature, design a **separate action with explicit authorization, validation, and auditing**.

### 9.2. Avoid Changing Lifecycle State via Disallowed Fields

The `status` field typically models a state machine. Setting `status: "delivered"` directly can bypass delivery checks, event emission, or history logging. Instead, the API can expose explicit actions:

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Content-Type: application/json

{"expected_version": 7}
~~~

This is an illustrative business action; `expected_version` is an application-layer precondition if defined by the contract. The server must verify permissions, source state, guards, and version before transitioning state. **Do not use `If-Match` with an ETag from the order URI assuming it applies directly to a separate `/confirm` URI**; HTTP preconditions bind to the request's target resource. When using PATCH on the order URI itself, `If-Match` applies under standard HTTP semantics.

## 10. Maintaining Compatibility as the API Contract Evolves

Suppose a new database version adds a `fraud_review_status` column. If the API automatically binds all entity fields, the new column can become a **client-writable property** without anyone explicitly approving write permissions. Separate allowlists and request DTOs prevent this accidental exposure.

Conversely, if the server adds a new editable field, older clients can omit it; adding optional fields is generally easier to evolve. Still, consider:

- Are older clients sending the **entire response object** back through PUT/PATCH instead of constructing a dedicated payload?
- Does the parser reject or ignore unknown fields, and was this behavior published from the start?
- Are `additionalProperties` and sub-schemas enforced at every nested level?
- Can field aliases or duplicate names alter mapping after a library upgrade?
- Does changing a field's permission break existing client workflows, and is there a migration path?

**A response schema change must never automatically expand a write schema.** Keep request and response types independent and test compatibility per operation.

### 10.1. Defense Layers That Must Work Together

~~~mermaid
flowchart TD
    A[Untrusted HTTP request] --> B[Authenticate token and tenant context]
    B --> C[Strict parsing and size limits]
    C --> D[Validate request schema and allowlist]
    D --> E[Check field permissions and resource state]
    E --> F[Map only explicitly permitted fields]
    F --> G[Verify post-update invariants]
    G --> H[Conditional write by tenant and version]
    H --> I[Contract-compliant response and events]
~~~

Each layer has its own responsibility. An **API gateway** can limit body size and perform initial request authentication, but it cannot replace the business service in checking permission to alter total amount. An **ORM** can prevent SQL injection via parameterized queries, yet it does not stop mass assignment on its own. A **schema** rejects unknown fields, yet it does not know who may change order status.

## 11. Testing Scenarios Often Overlooked

Test suites must prove that **forbidden values are not written**, not merely assert HTTP status codes:

| Test Case | Expectation |
|---|---|
| PATCH with only valid `shipping_note` | Writes only the allowed field; other fields untouched |
| PATCH containing `tenant_id` | Rejected per contract; tenant owner unchanged |
| PATCH containing `owner_id` | Ownership unchanged; no erroneous events emitted |
| PATCH containing `payment_status` or `total_amount` | Server-owned/computed fields not updated |
| PATCH containing out-of-flow `status` | State machine not bypassed; dedicated action required |
| PATCH with `shipping_address.is_verified` | Nested field outside allowlist rejected |
| PATCH with empty nested object or null | Handled per Merge Patch and published schema |
| JSON Patch with forbidden path | Forbidden op not executed even if JSON Patch is valid |
| PUT containing read-only properties | Server-owned fields not written per policy |
| User lacks write permission on valid field | Authorization denied; data unchanged |
| Caller from another tenant sends same order ID | No cross-tenant update |
| Two concurrent requests with same ETag | Newer change not overwritten; appropriate 412 response |
| Payload with duplicate keys / unusual aliases | Parser follows deterministic rules; allowlist not bypassed |
| Bulk request with one item containing forbidden field | Atomic rejection or partial success per contract |
| Server adds new field to entity | New field does not automatically become writable input |
| Rejected request | Database, events/outbox, and side effects remain unchanged as promised |

Testing should cover multiple roles, states, tenants, and media types. Testing a field only on the `PATCH` flow is insufficient if `PUT`, `POST /batch`, an admin endpoint, or a sync job can update the same resource differently.

### 11.1. Observability and Alerting

Record error categories such as `FIELD_NOT_WRITABLE`, HTTP status, operation, request ID, and trusted client identity per policy. Never log entire sensitive payloads or bearer tokens just for error investigation.

A high rate of requests containing forbidden fields may signal a misconfigured client or anomalous behavior, though not every occurrence is an attack. Use bounded telemetry, rate limits, and proper investigation workflows; do not create metric labels from arbitrary data keys that cause unbounded cardinality.

## 12. Workflow for Designing a Safe Update Endpoint

When preparing an update endpoint for a resource, follow these steps in order:

1. **List all resource fields** and classify them as client-editable, server-owned, computed, lifecycle-controlled, or privileged.
2. **Define the actions**: create, partial update, replace, approve, or transition state; never share one DTO across all operations.
3. **Author request schemas and allowlists** covering nested fields, arrays, and JSON Patch paths if supported.
4. **Define per-field permissions** by actor, tenant, resource, and state; avoid relying only on broad scopes.
5. **Define absence/null semantics** per media type; clarify atomicity and concurrency preconditions.
6. **Map explicitly** from validated input to permitted columns/properties and reject extra fields per contract.
7. **Check post-update invariants**, tenant boundaries, and versions at write time.
8. **Publish errors and recovery guidance** for unknown fields, forbidden fields, validation, conflicts, and preconditions.
9. **Write negative tests** for top-level forbidden fields, nested fields, relationships, batches, and alternate update paths.
10. **Monitor operations and evolution**: never automatically open write permissions when entities or responses expand.

### Practice Scenario

An API lets integration partners update `shipping_note` and `shipping_address.city` of an order while it is in `draft`. Orders also have `tenant_id`, `owner_id`, `payment_status`, `total_amount`, and `risk_score`; an internal worker updates payment status upon receiving verified events.

A partner request contains:

~~~json
{
  "shipping_note": "Call before delivery",
  "shipping_address": {
    "city": "Huế",
    "verified_by": "ops"
  },
  "payment_status": "paid",
  "total_amount": 0
}
~~~

Answer: which fields are permitted, and which must be rejected? If the request is rejected, are the valid fields saved first? How should the request schema and state-based permissions be designed? Why is it insufficient to mark `readOnly` in OpenAPI or hide inputs in the UI? If the partner holds the `orders:write` scope, does that permit updating `payment_status`?

**Guidance:** Only `shipping_note` and `shipping_address.city` belong to the supported field set; `verified_by`, `payment_status`, and `total_amount` are outside this update's authority. Reject the entire request under the example policy without persisting the valid subset before returning the error. The server verifies actor, tenant, write permission, and `draft` status, then strictly validates the schema, builds an allowlisted changeset, performs a conditional write, and never lets clients dictate payment values.

**Key Takeaway:** **Syntactically valid input does not mean valid to update.** Preventing mass assignment requires per-operation schemas, explicit allowlists, field-level authorization, state/resource verification, and explicit mapping on the server. New fields in the database or response **must never automatically become new client write permissions**.
