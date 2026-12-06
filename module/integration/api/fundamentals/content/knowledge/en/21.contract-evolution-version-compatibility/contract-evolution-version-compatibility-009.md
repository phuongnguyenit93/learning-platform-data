# Controlled Extensibility Design and Unknown Field Handling Expectations

## 1. A New Field Can Break an Old Client

An order management API initially returns:

```http
GET /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_401",
  "status": "READY",
  "totalAmountMinor": 250000,
  "currency": "VND"
}
```

After a few months, the development team needs to add the estimated packing time:

```json
{
  "id": "ord_401",
  "status": "READY",
  "totalAmountMinor": 250000,
  "currency": "VND",
  "estimatedPackingAt": "2026-11-27T11:30:00Z"
}
```

An old client only needs `id` and `status`, but its JSON deserializer is configured to **fail on any unrecognized property**, so requests begin failing as soon as the API adds the field. Meanwhile, another consumer ignores the new property and continues working normally.

In the opposite direction, a new client sends:

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v5"

{
  "shippingPriority": "EXPRESS"
}
```

If an old server **does not recognize** `shippingPriority` yet silently returns success and ignores the field, the client may mistakenly assume the order has been given shipping priority. When the system uses the new field for warehouse routing, the bug turns into a business discrepancy.

**Core lesson: tolerance for unknown fields cannot apply a single identical rule across every data direction.** Extensibility must be designed deliberately, with regions that can be open and regions that must remain closed, explicit error handling, and compatibility policies per contract type.

This lesson belongs to the chapter **Contract Evolution, Versioning, and Compatibility** of module `INTEGRATION_API_FUNDAMENTALS`. The module aims to build a foundation for designing APIs as **communication contracts between systems**, spanning request–response, exchanged data, and HTTP through errors, versioning, and compatibility, while considering security, reliability, performance, and integration requirements.

After this lesson, you will be able to:

1. Distinguish **unknown fields**, **optional fields**, **new enum values**, and **new event types**.
2. Choose appropriate handling for **responses received by clients**, **requests received by servers**, **PATCH**, **events/webhooks**, and **extension bags**.
3. Express open/closed policies in OpenAPI 3.1 and JSON Schema using `additionalProperties`, `patternProperties`, and `unevaluatedProperties`.
4. Reduce the risk of **silent data loss, mass assignment, unauthorized data exposure**, and contract changes that break clients.
5. Design a rollout process with compatibility testing, telemetry, and a rollback plan.

## 2. "Unknown Field" Does Not Have Just One Form

A property is considered *unknown* when the processor at the current version **has no contract rule to recognize and handle that property**.

Common cases:

| Case | Example | Decision Needed |
|---|---|---|
| New property in **response** | `estimatedPackingAt` added to the order object | Can old clients keep reading known fields? |
| New property in **request** | `shippingPriority` sent to an old server | Should the server reject or ignore it? How does the client know? |
| New property in **nested object** | `warehouse.zoneName` | Is extensibility allowed inside child objects? |
| Free-form key in **metadata map** | `metadata.campaignCode` | What are the valid keys/values, size limits, and permissions? |
| **New enum value** | `status: "AWAITING_PICKUP"` | Do old clients have a safe fallback? |
| **New variant/event type** | `type: "shipment.rescheduled"` | Can old consumers skip it or must they stop? |
| New field on **error response** | `retryableAfter` in Problem Details | Do old SDKs still understand `type`/`status`? |
| Unfamiliar field due to **typo** | `shipingPriority` | Should errors be detected instead of returning fake success? |
| **Sensitive** unfamiliar field | `isAdmin`, `creditLimit` | How do we prevent mass assignment and privilege escalation? |

Do not conflate:

- **Unknown**: the system **does not recognize the name or semantics** at that version.
- **Optional**: the schema **knows the field**, but it is not required to appear.
- **Nullable**: the schema allows the value `null` within a defined scope.
- **Deprecated**: the schema still **knows the field**, but plans to discontinue its use.
- **Reserved**: the name is reserved for a special purpose; it must not be used freely.
- **Extension point**: a region designed to accept extensible key/value entries within published limits.

An **optional** field is not automatically "unimportant"; when sent, it can have serious business impact. Conversely, an **unknown** field may be harmless when a client merely renders a list, yet dangerous when used in a write command.

## 3. Contracts Must Distinguish Between Producer and Consumer Sides

In a JSON API, the two directions carry different responsibilities:

```mermaid
flowchart LR
    A[Client builds request] --> B[Server receives and validates request]
    B --> C[Server builds response]
    C --> D[Client reads and processes response]
    D --> E[Application behavior]
```

### 3.1. Server Receiving a Request

The server owns the **operation semantics** and is responsible for ensuring input data is interpreted accurately. If it does not understand a new field yet still returns `200` or `201` as if it had been applied, the consumer may be misled.

**A generally sound starting policy:** reject unknown fields in **command/request schemas with business impact**, except for declared extension points.

### 3.2. Client Reading a Response

A client often only needs a subset of data for display or decisions. If the server adds a field **without changing the meaning of existing fields**, the client can ignore the new field and continue working.

**A generally sound starting policy:** the client does not fail merely because a response contains new properties beyond those it uses, while still validating the fields and types **required for correct behavior**.

### 3.3. Distinguishing "Does Not Understand" From "Not Authorized"

An old consumer can skip `estimatedPackingAt` when reading an order. However, a server must not ignore an `isAdmin` field in a request under the excuse "not needed" and then accidentally allow a data mapper to write it to the database.

**Tolerant reader does not mean permissive writer.**

## 4. Data Direction Matrix: Ignore, Reject, or Preserve?

| Context | Default to Consider | Why |
|---|---|---|
| Client reads response with **added independent field** | Ignore unused fields | Supports newer server versions |
| Client sees existing field **change type/meaning** | Detect error / do not misuse | No longer a harmless extension |
| Server receives **create/update command** request | Reject undeclared fields | Avoids typos, silent drops, and mass assignment |
| Server receives **opened** `metadata` object | Accept within allowlist/schema/quotas | Supports controlled customization |
| PATCH with unknown field | Reject per contract | Avoids reporting success without applying the change |
| Consumer reads **unknown enum** | Safe fallback or report unsupported status | A new value may change behavior requiring handling |
| Consumer receives **new event type** | Filter / route to unsupported handling per policy | Avoids running the wrong handler for an event |
| Intermediary proxy forwards payload | Preserve data if contract requires and safe | Avoids stripping fields when passing through an old version |
| Security-sensitive object | Strict parse/authorize | Never treat unfamiliar data as harmless |
| Error envelope with extension fields | Read standard fields, ignore unneeded extensions | Compatible with new error details |

This is a **decision pattern**, not an industry-wide mandate. If an API publishes that "the server ignores unknown fields in create requests" for specific compatibility reasons, it must state the effect clearly and provide a way for clients to determine which fields were actually applied. That risky choice should not be made the default.

## 5. When Is Adding a Field to a Response Compatible?

A change is generally considered **additive** when:

- A field is added to a response object; existing fields retain their **name, type, meaning, unit, and presence conditions**.
- The new field's value does not force the client to execute a different business step that it does not yet know.
- New fields do not disclose data that older callers are not authorized to read.
- Client-side serialization, discriminators, and validation are not configured too strictly against open fields.
- Size, timeout, caching, and performance constraints remain within limits.
- Documentation/schemas are updated and consumers are tested against the new response.

Example:

```json
{
  "id": "ord_401",
  "status": "READY",
  "totalAmountMinor": 250000,
  "currency": "VND",
  "estimatedPackingAt": "2026-11-27T11:30:00Z"
}
```

A UI that only renders order ID, status, and amount can continue operating if it selects known fields.

### Yet "Adding a Field" Is Not Always Safe

| Change | Why It Can Be Breaking |
|---|---|
| Adding `shippingAddress` to a public response | Leaks PII, even if it does not break the parser |
| Adding a very large field to every list item | Increases bytes, latency, cost/cache pressure |
| Adding a field matching an SDK keyword/constructor option | Code generation or reflection may collide |
| Adding a discriminator causing parser to choose a different variant | Changes how the object is interpreted, not just metadata |
| Adding a field so the response violates a client's `additionalProperties: false` | Strict clients will reject |
| Adding an enum value to an existing field | May exhaust switch branches or cause wrong decisions |

**Backward compatibility is a property of producer, consumer, and business expectations together**, not merely diffing two JSON Schema files.

## 6. Unknown Response Fields: "Read What You Understand" Without Dropping Critical Checks

A TypeScript client can deliberately map only the fields needed for the UI:

```typescript
type OrderSummary = {
  id: string;
  status: string;
  totalAmountMinor: number;
  currency: string;
};

function readOrderSummary(raw: unknown): OrderSummary {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Invalid order response");
  }

  const v = raw as Record<string, unknown>;
  if (
    typeof v.id !== "string" ||
    typeof v.status !== "string" ||
    !Number.isSafeInteger(v.totalAmountMinor) ||
    typeof v.currency !== "string"
  ) {
    throw new Error("Missing or invalid required order fields");
  }

  return {
    id: v.id,
    status: v.status,
    totalAmountMinor: v.totalAmountMinor as number,
    currency: v.currency
    // Other fields are ignored without breaking this read path.
  };
}
```

This example illustrates **tolerant projection** only. A real application also needs to validate enums, currency units, numeric ranges, authz/tenant, schema version, and data source depending on the task. `typeof number` or `Number.isSafeInteger` does not by itself prove an amount lies within a valid range.

### Right Mindset

- **Strict on what you use:** required fields must exist and match expected type/semantics.
- **Independent of what you do not use:** independent unknown fields should not break the UI.
- **Do not turn unknown into dangerous defaults:** for example, do not treat an unrecognized shipping status as `DELIVERED`.
- **Do not build authorization objects from self-reported data:** unverified response fields are not the backend's source of authority.
- **Have a fallback strategy:** display `Unsupported status` if an enum is unrecognized.
- **Have controlled telemetry:** know when old clients encounter unrecognized shapes to plan upgrades.

A JSON parser library configured with `ignoreUnknownProperties` can help with response parsing, but it is only **one part of the contract**; it does not automatically handle enum values, union variants, or business logic.

## 7. Server Receiving Unknown Request Fields: Silent Drops Are an Easy-to-Miss Bug

A client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "customerId": "cust_17",
  "deliveryMethod": "HOME",
  "shippingPrority": "EXPRESS"
}
```

The name `shippingPrority` is missing an `i` compared to `shippingPriority`. If the server silently ignores the unknown key and creates the order, the client may believe it requested express shipping while the actual order uses standard delivery.

A strict contract for create commands can return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/unknown-field",
  "title": "Unknown request field",
  "status": 400,
  "code": "UNKNOWN_FIELD",
  "invalidParams": [
    {"name": "/shippingPrority", "reason": "Field is not supported"}
  ]
}
```

Here `code` and `invalidParams` are **API-defined extension members** under RFC 9457, not required fields of every Problem Details response.

### 7.1. Should It Be 400 or 422?

- `400 Bad Request` can be used when the request is invalid against the input contract.
- `422 Unprocessable Content` can be used when request content is syntactically understood but cannot be processed under the requested instructions/semantics.
- One API may choose `400` for unknown fields and `422` for business validation; another chooses `422` for both.

**HTTP does not mandate a single dedicated status for an unknown JSON field.** What matters is publishing the policy, a stable code, and a path to the offending field, rather than returning a response that appears successful.

### 7.2. Errors Must Not Leak Sensitive Content

When reporting an unknown key, avoid echoing the entire value if it contains tokens, passwords, payment data, or unnecessary information. You can return a controlled JSON Pointer to the field name/path accompanied by an error code.

### 7.3. If Backward Compatibility Requires Ignoring

Some APIs have published from the start that unknown fields in a given input region **are ignored**. You cannot suddenly switch to rejecting them without evaluating breaking changes. In such cases, you may need a new API version, warnings/telemetry, or an agreed schema to improve safety. However, fields used for security or critical business logic must never be allowed to be silently dropped arbitrarily.

## 8. Mass Assignment: "Flexibility" Must Not Become "Writable Every Field"

A client sends:

```json
{
  "displayName": "Nguyễn A",
  "isAdmin": true,
  "creditLimitMinor": 999999999
}
```

If the backend takes every key from the request and writes it directly to the ORM entity, the sender can modify properties **they are not permitted to update**, even if the UI schema does not display them.

Required defenses:

- **Allowlist writable fields** by endpoint, role, and context.
- Map input DTOs explicitly to business commands; never auto-bind all properties.
- Enforce **object-level and field-level** authorization independently of parsing capability.
- Use schema validation to reject unknown fields outside extension points.
- Prevent `metadata`/`extensions` from acting as a backdoor into internal fields.
- Audit sensitive updates and monitor unauthorized attempts without leaking raw PII.

```text
Unsafe:
  entity.assign(request.body)
  entity.save()

Controlled contract:
  validated = validateCreateProfileRequest(request.body)
  profile.displayName = validated.displayName
  // Internal fields are not bound from the request.
  save(profile)
```

**A "tolerant" server can still be completely secure when ignoring unknown fields** if it maps strictly into an allowlisted DTO; however, silent drops can violate client expectations. Therefore, evaluate both **security** and **contract correctness**, not just one side.

## 9. JSON Schema: Objects May Be More Open by Default Than You Think

In JSON Schema, an object with `properties` **does not automatically forbid** other properties. Without additional constraints, unknown properties may be allowed.

Example schema:

```json
{
  "type": "object",
  "required": ["id", "status"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"}
  }
}
```

A JSON instance containing:

```json
{
  "id": "ord_401",
  "status": "READY",
  "estimatedPackingAt": "2026-11-27T11:30:00Z"
}
```

can still be **valid** under this schema because `additionalProperties` is not forbidden. However, **schema validity does not guarantee runtime code knows the field**; a client or deserializer may still enforce strict mode.

### 9.1. `additionalProperties: false` — Closing an Object

```json
{
  "type": "object",
  "required": ["id", "status"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"}
  },
  "additionalProperties": false
}
```

This definition rejects `estimatedPackingAt` unless it is declared in the corresponding schema. Suitable for **request commands requiring tight input boundaries**, but can hinder additive response evolution if old clients use this schema to validate all responses.

### 9.2. `additionalProperties` with a Schema — Bounded Openness

```json
{
  "type": "object",
  "required": ["id", "status"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"}
  },
  "additionalProperties": {"type": "string"}
}
```

This schema allows additional properties with **string values**, not arbitrary data types. However, it can still allow an unknown business key alongside `id` and `status`, so consider opening extensibility only inside a **dedicated child object** rather than opening the entire root.

### 9.3. `additionalProperties` Applies to Its Schema Location

A nested object can be **open** even when the root is **closed**, and vice versa. Responsibility must be placed at the right object boundary rather than assuming "closing the root closes all child objects."

## 10. Create Explicit Extension Points Instead of Opening the Entire Root

A controlled design:

```json
{
  "orderId": "ord_401",
  "deliveryMethod": "HOME",
  "extensions": {
    "partner.campaignCode": "CAMPAIGN_17",
    "partner.salesChannel": "MOBILE"
  }
}
```

In which:

- `orderId` and `deliveryMethod` are strictly defined business fields.
- `extensions` is the region permitted to expand under policy.
- Keys are clearly namespaced to avoid collisions.
- Values are restricted to permitted types, lengths, and sizes.
- The system still controls permissions, logging, retention, and data semantics.

An illustrative JSON Schema Draft 2020-12 schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "deliveryMethod"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1
    },
    "deliveryMethod": {
      "type": "string",
      "enum": ["HOME", "PICKUP"]
    },
    "extensions": {
      "type": "object",
      "maxProperties": 10,
      "propertyNames": {
        "type": "string",
        "pattern": "^[a-z][a-z0-9-]*\\.[A-Za-z][A-Za-z0-9]{0,39}$",
        "maxLength": 80
      },
      "additionalProperties": {
        "type": "string",
        "maxLength": 256
      }
    }
  },
  "additionalProperties": false
}
```

**This is an illustrative schema** whose pattern intentionally constrains the namespace and key name; it is not a universal extension-naming standard across all APIs. `maxProperties` caps the number of keys in extensions, `additionalProperties` constrains value type and length, and `propertyNames` constrains **key names**.

### Extension Policies Must Be Explicit

- Which namespace is granted to which partner?
- Can one partner overwrite another partner's keys?
- Which keys are forbidden (`role`, `isAdmin`, `authorization`)?
- Are extensions **persisted** and returned verbatim on GET?
- Are they wiped during update/replace or when record ownership changes?
- Is search/filter/sort by extension supported?
- Can extensions drive business decisions, routing, or access control?
- Are audit, consent, and retention required when values contain PII?
- Which extension schema version applies when consumers change?

**Safe default:** extensions are metadata **with no effect on authorization, billing, shipment routing, or critical business decisions** until they are standardized and validators/consumers are verified to support them.

## 11. `patternProperties`, `propertyNames`, and Dynamic Value Limits

An integration API sometimes needs customizable maps like:

```json
{
  "labels": {
    "team:warehouse": "south",
    "team:priority": "normal"
  }
}
```

`patternProperties` can constrain properties whose names match a regex:

```json
{
  "type": "object",
  "patternProperties": {
    "^team:[a-z][a-z0-9-]*$": {
      "type": "string",
      "maxLength": 60
    }
  },
  "additionalProperties": false,
  "maxProperties": 20
}
```

Keys shaped like `team:warehouse` or `team:priority` are valid; keys outside the pattern are rejected. In JSON Schema, regexes in `patternProperties` are not automatically anchored unless `^`/`$` are written; deliberately anchor patterns by design.

### 11.1. Limit Maps to Prevent Abuse

An extension bag accepting arbitrary keys, arbitrary values, and unbounded entry counts can cause:

- Memory/storage exhaustion.
- Index or query cardinality explosion.
- Field name collisions with standard fields across different systems.
- Logging PII or sensitive data into telemetry systems.
- Loss of compatibility guarantees when a client treats metadata as a business command.

Constrain **key count, total bytes, nesting depth, value types, and query policies**, not merely single-value validation.

## 12. `additionalProperties` and `allOf`: Be Careful When Composing Schemas

A common misconception: putting `additionalProperties: false` inside a base schema branch and then extending it with `allOf`.

An example that can disappoint:

```json
{
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": {"type": "string"}
      },
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "estimatedPackingAt": {"type": "string"}
      }
    }
  ]
}
```

The first branch only knows `id`, so it can **reject** `estimatedPackingAt`; `allOf` does not automatically merge all `properties` into a shared recognition table for `additionalProperties` inside the first branch.

### 12.1. `unevaluatedProperties: false` in Modern JSON Schema

JSON Schema 2019-09/2020-12 provides `unevaluatedProperties` to apply constraints to properties not yet evaluated after considering appropriate applicators. Draft 2020-12 example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": {"type": "string"}
      },
      "required": ["id"]
    },
    {
      "type": "object",
      "properties": {
        "estimatedPackingAt": {"type": "string", "format": "date-time"}
      }
    }
  ],
  "unevaluatedProperties": false
}
```

In this example, the schema can accept both fields processed across `allOf` while rejecting other unfamiliar keys. The behavior of `unevaluatedProperties` depends on **annotations and evaluation** details of the draft; choose a JSON Schema validator that genuinely supports the right draft version and test with instances.

**Do not blindly patch old schemas by adding `unevaluatedProperties` when validators or client codegen do not support it.** OpenAPI 3.1 aligns more closely with JSON Schema Draft 2020-12 than OpenAPI 3.0, though library support still varies.

## 13. OpenAPI: Unknown Field Handling Requirements Must Be Published by Direction

An abridged **OpenAPI 3.1** contract example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order with strictly declared input fields
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      responses:
        "201":
          description: Order created
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "400":
          description: Invalid syntax or unsupported input field
          content:
            application/problem+json:
              schema:
                type: object
        "422":
          description: Data cannot be processed under policy
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, deliveryMethod]
      properties:
        customerId:
          type: string
        deliveryMethod:
          type: string
          enum: [HOME, PICKUP]
        extensions:
          type: object
          maxProperties: 10
          additionalProperties:
            type: string
            maxLength: 256
      additionalProperties: false
    OrderResponse:
      type: object
      required: [id, status, customerId, deliveryMethod]
      description: >
        Clients should ignore additional response properties they do not use,
        while strictly validating fields required for their behavior.
      properties:
        id:
          type: string
        status:
          type: string
        customerId:
          type: string
        deliveryMethod:
          type: string
      additionalProperties: true
```

**Specific meaning in the example:**

- Request root is **closed**: only accepts `customerId`, `deliveryMethod`, `extensions`.
- `extensions` is an object with a capped key count and string values. Real implementations also need key naming/scope rules, total byte limits, and PII rules.
- Response root is **open**: adding fields does not cause an old schema to reject the response automatically.
- Clients may still reject unknown enums or missing fields; documentation must additionally state handling policy.
- `additionalProperties: true` describes that the schema allows other fields; **it does not guarantee every runtime deserializer will automatically ignore unfamiliar fields**.
- OpenAPI does not enforce authorization, DTO mapping, metadata quotas, or versioning simply because the schema declares them.

### 13.1. When an API Uses OpenAPI 3.0

OpenAPI 3.0 and 3.1 differ in schema systems and expressiveness, especially around JSON Schema 2020-12 and nullability. Do not mechanically copy `type: ["string", "null"]` or `unevaluatedProperties` from OAS 3.1 into OAS 3.0 assuming identical codegen behavior.

### 13.2. Supplemental Written Policy Is Mandatory

Schemas alone do not answer everything:

- Does the server reject unknown request fields with `400` or `422`?
- What must clients do when encountering a new enum value?
- Are extensions round-tripped through read–modify–write?
- If different API versions send extra fields, may proxies drop them?
- When the server changes strict mode in production, how are clients notified and migrated?
- If a validator does not understand a JSON Schema keyword, does the implementation fail open or warn?

These points must be documented in prose, request/response examples, and contract tests.

## 14. Unknown Fields in PATCH: Semantics Must Not Be Silently Ignored

With JSON Merge Patch (RFC 7396), the client sends an object containing the changes it wants applied. The server processes present properties according to merge patch rules and resource policy.

```http
PATCH /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "order-v5"

{
  "shippingPriority": "EXPRESS"
}
```

If the server does not support `shippingPriority`:

- Do not return `204 No Content` changing nothing **without explanation per contract**.
- Do not automatically persist the field to the database entity just because it appeared in the patch.
- You can return `400`/`422` with `UNKNOWN_FIELD` (per policy).
- Do not apply part of a patch and then return an error if the contract requires atomicity.
- Do not bypass `If-Match`/concurrency checks just because a field is unsupported.

### 14.1. JSON Merge Patch: Missing Differs From `null`

```json
{}
```

differs from:

```json
{"deliveryNote": null}
```

Under JSON Merge Patch semantics, a `null` value in a patch object typically indicates property removal, whereas absence indicates making no change to it. Validators and request fingerprints must not arbitrarily strip all `null` fields and treat both requests as equivalent.

### 14.2. JSON Patch: Paths and Operations Are Part of the Contract

With JSON Patch (RFC 6902):

```json
[
  {"op": "replace", "path": "/shippingPriority", "value": "EXPRESS"}
]
```

If the path does not exist or is not permitted to be updated, the server must enforce JSON Patch applicability conditions and API policy rather than silently skipping the operation simply because it touches a new field. Enforce authorization and document patch atomicity within the committed scope.

### 14.3. Full Updates (PUT)

If a client reads a representation containing extension fields and sends a PUT missing those fields, those fields may be removed or reset depending on resource semantics and the contract. An API should not claim "unknown fields will always be preserved" when its PUT replacement mechanism cannot guarantee that.

## 15. Read–Modify–Write and the Risk of Losing Future Fields

A common scenario:

1. An old client GETs a new order containing `deliveryInstructions`.
2. The old client only knows `id`, `status`, and `note`, so it deserializes into a DTO that **discards** unknown fields.
3. The client edits `note`.
4. The client sends a full PUT from the DTO, **omitting `deliveryInstructions`**.
5. The server treats PUT as full replacement and deletes the new field's data.

```mermaid
sequenceDiagram
    participant C as Old Client
    participant A as Orders API
    C->>A: GET /orders/ord_401
    A-->>C: id, status, note, deliveryInstructions
    Note over C: DTO discards deliveryInstructions
    C->>A: PUT only id, status, note
    A-->>C: 200/204 per replacement contract
    Note over A: New field may be lost if PUT performs full replacement
```

**A tolerant reader prevents the client from crashing, but is not enough to preserve unknown fields across a read–modify–write cycle.**

### Ways to Reduce Risk

| Approach | Benefit | Limitation |
|---|---|---|
| **Proper PATCH semantics** | Sends only fields to change, low risk of deleting other fields | Requires authz, validation, atomicity, concurrency |
| **Client retains unknown fields** | Can round-trip the whole object | Risk of replaying stale/unauthorized fields or schema drift |
| **ETag + If-Match** | Prevents overwriting when resource changed since read | Does not prevent field loss under the same version when PUT omits fields |
| **Versioned write DTO** | Server only allows updating fields of the chosen contract version | Requires deploying and operating multiple contracts |
| **Command endpoints** | Sends intent instead of replacing the entire resource | Requires proper domain operation design |
| **Separate server-managed fields** | Prevents clients from PUTting server-managed attributes | Requires explicit field ownership and replacement semantics |

### Caution With "Retaining All Unknown Fields"

If a client blindly stores and resends every unknown field, it can accidentally forward tokens, PII, or read-only fields. **Unknown data preservation must be bounded by contract and must never become mass assignment.**

## 16. Unknown Enum Values: Known Field, Unrecognized Value

A response has schema:

```json
{
  "id": "ord_401",
  "status": "READY"
}
```

The new version adds a status:

```json
{
  "id": "ord_401",
  "status": "AWAITING_CARRIER"
}
```

An old client knows the `status` key but does not recognize `AWAITING_CARRIER`. This is **not an unknown field** but an **unknown enum value**, which can cause more severe problems than adding an independent field.

### 16.1. Exhaustive Switches Can Break

```typescript
type KnownStatus = "READY" | "PACKING" | "SHIPPED";

function legacyLabel(status: KnownStatus): string {
  switch (status) {
    case "READY": return "Ready for packing";
    case "PACKING": return "Packing";
    case "SHIPPED": return "Shipped";
  }
}
```

If runtime data contains a value outside the declared type, the code may fail to handle it properly or fall into an uncontrolled logic path. Never treat a compile-time union as proof that runtime only produces those three values.

### 16.2. Fallbacks Must Be Safe

```typescript
function displayOrderStatus(value: unknown): string {
  switch (value) {
    case "READY": return "Ready for packing";
    case "PACKING": return "Packing";
    case "SHIPPED": return "Shipped";
    default: return "Unsupported status";
  }
}
```

This fallback may suffice for **text-only display UI**, but **is not sufficient** if the client uses `status` to authorize sending payment, shipping, or cancellation commands. For sensitive decisions, you must **fail closed** or call an authoritative API to verify capabilities.

### 16.3. Open Enums vs. Closed Enums

- **Closed enum:** the contract treats the set of values as fixed within a version; adding values may be breaking.
- **Open enum:** the contract states values can be added and clients must support `UNKNOWN`/an appropriate fallback.

Merely removing `enum` from the schema does not magically teach consumers how to handle new values. **Behavioral policies must be documented and tested.**

## 17. Unknown Union Variants and Discriminators: Do Not Guess Business Logic

A delivery contract has discriminator `kind`:

```json
{"kind":"HOME_DELIVERY","address":{"city":"Ho Chi Minh City"}}
```

The new version adds pickup lockers:

```json
{"kind":"LOCKER_PICKUP","lockerId":"locker_31","pickupDeadlineAt":"2026-11-27T18:00:00Z"}
```

An old client understands `HOME_DELIVERY` and `STORE_PICKUP`, but does not yet know `LOCKER_PICKUP`. This is an **unknown variant**, not merely a secondary property. You cannot simply read `address` or assume the new workflow matches home delivery.

Handling must fit the task:

- **Display-only UI:** can show "Unsupported delivery method" and prompt the user to update the app.
- **Client triggering delivery actions:** do not allow confirm/cancel based on an unrecognized variant; require the server to verify capability.
- **Forwarding middleware:** only preserve unfamiliar variants if the contract permits pass-through; never transform one into another variant.
- **API producer:** if known old clients cannot handle a new variant, version/capability negotiation or a distinct representation may be required.
- **SDK/codegen:** test actual `oneOf`/`discriminator` behavior and fallback branches; some strict deserialization libraries throw upon seeing a new variant.

**Adding a variant is not automatically as compatible as adding a display attribute.**

## 18. Events and Webhooks: Unknown Fields Differ From Unknown Event Types

A producer emits:

```http
POST /webhooks/orders HTTP/1.1
Host: partner.example.test
Content-Type: application/json
X-Event-Id: evt_901
X-Webhook-Signature: <signature_example>

{
  "id": "evt_901",
  "type": "order.status_changed",
  "data": {
    "orderId": "ord_401",
    "previousStatus": "READY",
    "currentStatus": "PACKING",
    "estimatedPackingAt": "2026-11-27T11:30:00Z"
  }
}
```

An old consumer can ignore `estimatedPackingAt` and still process the known event type **if the semantics of existing fields remain unchanged**. However, when the producer adds an event:

```json
{
  "id": "evt_902",
  "type": "order.recalled",
  "data": {"orderId":"ord_401","reason":"PRODUCT_SAFETY"}
}
```

a consumer unaware of `order.recalled` may need to raise alerts, reconcile, and upgrade; it cannot safely ignore a product safety recall event by default.

| Case | Handling Approach |
|---|---|
| Known event type with optional property added | Ignore unused property, validate parts needed for the handler |
| New event type carrying optional informational data | Can acknowledge/skip with logging if contract permits |
| New event type affecting finance, permissions, or safety | Do not mark as business-processed; alert, dead-letter/reconcile |
| Event with invalid signature | Reject before dispatching any handler |
| Duplicate event | Deduplicate by event ID/scope without creating duplicate side effects |
| Out-of-order event | Use sequence/version or perform an authoritative resource GET |

**HTTP 2xx returned for a webhook may only acknowledge delivery receipt**, not prove the consumer applied all business effects. Producer and consumer must publish policies for ACK/retry/dead-letter and optional vs. required event types. Some webhooks use at-least-once delivery: idempotency is needed even when event IDs exist.

If an HMAC/signature is computed over raw body bytes, middleware should not parse and re-serialize without accounting for the signing contract; changing field order can break signature validation.

## 19. Proxy/BFF: Preserve Unknown Data or Deliberately Transform?

A system has the flow:

```text
Mobile Client V2 → BFF V1 → Orders Service V2 → Partner Adapter
```

The client sends `shippingPriority`, but BFF V1 parses the request into an old DTO and re-serializes only the fields it knows. Orders Service V2 **never receives the new field**, even though the backend supports it. This is **data loss in an intermediary layer**.

Three distinct roles:

| Role | Sensible Policy | Watch Out For |
|---|---|---|
| Authoritative validator | Reject unsupported request fields | Never silently drop and return 2xx |
| Transparent forwarder | Preserve allowed fields/bytes per protocol | Must handle auth, signatures, sizes, and boundaries |
| Semantic translator | Map schema V1 ↔ V2 under explicit rules | Which fields are dropped, defaults, and compatibility all require testing |

When **unknown-field preservation** is needed for round-tripping through a proxy, the scope must be published. Do not retain or forward sensitive fields, tokens, or unauthorized data; do not forward `Authorization` to unauthorized origins; do not pass an unrecognized field into an ORM as an arbitrary writable property.

For signed requests, canonicalization rules must define bytes and included fields in the signature. If a server/proxy drops unknown fields while the partner verifies the entire payload, the message may be altered outside the integrity commitment.

## 20. Error Envelopes and Unknown Error Codes Also Need Fallbacks

An API returns Problem Details:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "traceId": "req_901",
  "invalidParams": [
    {
      "name": "/shippingPriority",
      "code": "UNSUPPORTED_VALUE",
      "reason": "Supported values are STANDARD and EXPRESS."
    }
  ]
}
```

`traceId` and `invalidParams` are **extension members** of the RFC 9457 model. An SDK that does not use them can ignore them while still reading `type`, `status`, and standard fields.

A new error code such as `EXTENSION_QUOTA_EXCEEDED` can also arise. Old clients must never do:

```text
if error.code is unknown:
    assume success
```

or automatically retry every POST when failing to recognize an error code. Rely on HTTP status, known error codes, and the retry/idempotency contract. For an unknown error code, the fallback is a safe error message that may guide the user to retry/reconcile **under appropriate conditions**, without claiming an unexecuted business outcome.

Error responses should disclose only necessary paths/codes; avoid echoing tokens, payloads containing PII, unsanitized extension values, or internal system structure.

## 21. "Adding an Optional Field" Is Only Compatible in Certain Directions

```text
CreateOrderRequest V1:
  customerId: string (required)
  deliveryMethod: HOME | PICKUP (required)

CreateOrderRequest V2:
  customerId: string (required)
  deliveryMethod: HOME | PICKUP (required)
  shippingPriority?: STANDARD | EXPRESS
```

If Server V2 accepts V1 input and defaults `shippingPriority=STANDARD`, V1 requests continue working. However, if Client V2 sends the new field to Server V1, it may be rejected—or worse, ignored without notice.

| Producer/Consumer | Compatibility to Verify |
|---|---|
| Client V1 → Server V2 | V2 accepts V1 input; old defaults/semantics are preserved |
| Client V2 (sends new field) → Server V1 | V1 may reject field; must not default to success |
| Server V2 (returns new field) → Client V1 | Works if Client V1 ignores unused new field |
| Server V1 (old response) → Client V2 | Client V2 must not require a V2-only field while still connecting to V1 |

### Required vs. Optional

Adding a **required request field** usually breaks old clients because they do not send it. Preserving compatibility may require defaults or a new version/capability.

Adding a **required response field** does not necessarily break old clients, but a new client will fail to read an old server if it assumes the new field is always present.

### An "Additive" Change Can Still Break Behavior

- The new field introduces unauthorized PII into a public response.
- The field multiplies body size, causing client timeouts.
- A new enum value leaves a switch without a matching branch.
- An added field alters how an old field is interpreted.
- Generated SDK types collide on names/properties.
- Cache/version logic fails to distinguish two representations.

Therefore, clarify **additive with respect to which contract, which data direction, and which client class**, rather than looking solely at a JSON diff.

## 22. Tolerant Reader Does Not Mean Permissive Server

The maxim "be liberal in what you accept" cannot serve as an absolute rule for APIs handling sensitive data.

**Tolerance is helpful** when a client reads a response containing an extra independent field it does not need, or when a consumer receives extra metadata that does not alter semantics.

**Tolerance is dangerous** when a server receives an unrecognized payment command, ignores the field, and reports success; when an update mapper binds every input field onto an entity; when a client interprets an unrecognized status as delivered; or when critical events are dropped because a handler "ignores all unknown."

A practical policy:

- Tolerant toward **supplemental response information designed to be open**.
- Strict toward **input commands, authorized fields, PATCH paths, and transaction boundaries**.
- Bounded toward **metadata/extension bags**.
- Fail-safe toward **enums/variants/event types with business impact**.

Not every server is required to reject unknown input in every case; if a legacy contract already documented ignoring them, changing the policy can be breaking. Use versioning/migration or telemetry before changing it.

## 23. Extensions Must Not Become an Authorization Bypass

Suppose a client sends:

```json
{
  "displayName": "District 7 Warehouse",
  "extensions": {
    "partner.note": "Deliver before 17:00",
    "system.role": "ADMIN",
    "system.routeOverride": "payment-vip"
  }
}
```

A server should not treat `system.*` as metadata that every caller is allowed to write. If downstream uses that key to decide routing or permissions, the extension has become an **effective business input** requiring dedicated constraints and authorization checks.

Defenses:

1. Namespace ownership: which partner is permitted to write which keys.
2. Reserved prefixes: reject `system.*`, `auth.*`, and internal keys per policy.
3. Field-level authorization: verify both read and write permissions for extensions.
4. Type/length/depth/total-byte quotas.
5. Never auto-bind metadata into ORM models, billing, routing, or roles.
6. Prevent prototype pollution on dynamic maps in JavaScript: never merge `__proto__`, `constructor`, or `prototype` keys arbitrarily into plain objects.
7. When rendering or storing values, apply encoding/sanitization according to the **usage context**, rather than treating key-name validation as sufficient.
8. When an extension graduates to a standard field, design migration/versioning and data-source conflict resolution.

**Not every unknown field is dangerous**, but being "unknown" never proves data is authorized to drive decisions.

## 24. Extensibility Must Have a Resource Budget

A JSON response inflated by 50 MB of metadata is **additive by field name**, yet can exhaust an old client's RAM. A request extension bag carrying hundreds of thousands of keys overloads validation, indexes, and logs.

| Limit | Role |
|---|---|
| Total body bytes | Reject over-budget requests/responses |
| JSON nesting depth | Prevent parser stack/memory exhaustion |
| Property and array item counts | Prevent excessive fan-out |
| Key name and value length | Avoid cardinality/storage explosion |
| Max extension keys | Cap custom metadata |
| Extension value types | Disallow arbitrary objects/nested arrays if only strings are needed |
| Validation complexity | Curb CPU-intensive regexes/schemas |
| Retention/PII policy | Do not retain sensitive data indefinitely |
| Field-level auth | Prevent unauthorized read/write extension |

A client ignoring a new field **still has to receive and parse the response bytes**, so performance is part of the compatibility SLO.

## 25. Choosing Between Standard Fields, Extension Bags, and Dedicated Resources

Three designs can let partners attach campaign codes:

| Option | Example | When Appropriate |
|---|---|---|
| **Standard field** | `marketingCampaignId` | Shared stable semantics genuinely understood by the server |
| **Namespaced extension** | `extensions["partner.campaignCode"]` | Unstandardized partner metadata that does not govern core logic |
| **Dedicated resource** | `/orders/{id}/annotations` | Independent lifecycle, permissions, audit, search, or retention |

### When Promoting an Extension to a Standard Field

If the backend begins using `partner.campaignCode` to calculate fees, grant access, or route shipments, standardize it: type, validation, authority, migration, version, default, permissions, and audit. Publish how conflicts are resolved when an old extension and the new field hold different values. Never silently prioritize unverified data.

## 26. When Are Versioning or Capability Negotiation Needed?

You cannot merely tell clients to "ignore unknown fields" if:

- Changing `amountMinor` from integer to string without compatible conversion.
- Changing units, timezones, or the meaning of an existing field.
- Removing or renaming a field clients rely on.
- Adding a mandatory business step to an old workflow.
- Adding an enum/event type that requires a new action from the client.
- Changing the permission/tenant model in a way consumers cannot infer.
- Requiring old requests to supply a previously non-required new field.

Versioning approaches:

| Approach | Example | What Must Be Controlled |
|---|---|---|
| URI versioning | `/v1/orders`, `/v2/orders` | Support/deprecation, migration |
| Media type | `Accept: application/vnd.example.orders.v2+json` | Negotiation, `Vary`, caching |
| Application header | `API-Version: 2026-11` | Version pinning and backend routing |
| Capability | `supportsLockerPickup=true` | Trustworthiness, fallback, feature rollout |
| Opt-in expansion | `include=estimatedPackingAt` | Selectable fields, body/permission limits |

No single versioning mechanism is mandatory for all REST APIs. Choose based on client base, breaking-change sensitivity, and operational capability.

**A capability merely signals representation-handling ability**, not authorization. A client claiming `supportsLockerPickup` does not gain permission to confirm a delivery.

When responses vary by a request header version, cache keys and `Vary` must be designed properly; never mix V1 and V2 representations.

## 27. Multi-Version Rollout: Expand First, Migrate Gradually, Contract Later

A typical roadmap:

```mermaid
flowchart TD
    A[Analyze current contract and consumers] --> B[Server supports new data while still reading old requests]
    B --> C[Add schemas, defaults, validators, and tests]
    C --> D[Canary / opt-in feature for a consumer group]
    D --> E[Measure deserialization, validation errors, and latency]
    E --> F{Meets compatibility criteria?}
    F -- No --> G[Disable feature / controlled rollback]
    F -- Yes --> H[Broader rollout]
    H --> I[Migration/Deprecation per notice]
```

### Server-First Example for `shippingPriority`

1. Server V2 is deployed and accepts V1 input (omitted new field still works).
2. Add validation and storage for the new field before enabling V2 clients to send it across all regions.
3. Client V2 sends it only when the target system/region supports it; use a feature gate or version negotiation.
4. Run contract tests across V1 and V2 servers and clients.
5. Monitor unknown fields and mismatches, then expand rollout.
6. Only after consumers have upgraded and the deprecation policy completes, consider changing required/default rules.

**Rolling back code does not mean rolling back data.** If records already contain the new field, the old server needs a safe way to read them without erasing unknown fields via full replacement, or it requires a migration/disabling new writes before rollback.

### Multi-Region Note

When backend regions do not upgrade simultaneously, requests from new clients can be load-balanced to an old region and hit unknown-field errors. Enforce consistent version/capability routing or defer sending the new field rather than assuming "deploying the new server in one region is done."

## 28. Consumer–Producer Matrix Contract Tests

| Scenario | Client/Producer | Server/Consumer | Expectation |
|---|---|---|---|
| New response field | Client V1 | Server V2 | Old client reads known fields, ignores extra field |
| Response lacks new field | Client V2 | Server V1 | New client does not require V2-only field unless negotiated |
| V1 request | Client V1 | Server V2 | Old defaults/semantics still hold |
| V2 request with new field | Client V2 | Server V1 | Explicit error or fallback; no fake success |
| Unknown field typo | Any client | Server V2 | `UNKNOWN_FIELD` error and no side effect |
| Valid extension | Client V2 | Server V2 | Value validated and stored/round-tripped per contract |
| Unauthorized extension | Any client | Server V2 | Not bound into privileged fields |
| JSON Patch unknown path | Any client | Server V2 | Rejected while preserving atomicity |
| GET → PUT from old DTO | Client V1 | Server V2 | New field not deleted contrary to contract |
| Unknown enum | Client V1 | Server V2 | Safe fallback or controlled error |
| Unknown event type | Consumer V1 | Producer V2 | No mis-dispatch; ACK/reconcile per policy |
| Error with extension members | Client V1 | Server V2 | Reads `type`/`status` without crashing |
| Server rollback | Client V1/V2 | Server V1 reading V2 data | No data loss violating policy |
| Multi-region mixed versions | Client V2 | Server V1/V2 | Accurate version/feature detection |

**Test real parsers, not just schema validation.** Java/Kotlin/C#/TypeScript SDKs may reject unknown fields due to runtime flags, exhaustive enums, or `oneOf` handling differences relative to a JSON Schema validator.

### Golden Payloads

Maintain test fixtures containing:

- V1 response, V2 response with added unknown fields.
- Missing required fields or wrong types.
- Responses with unknown enums and union variants.
- Create/PATCH requests with typos and forbidden fields.
- Unfamiliar optional and critical event types.
- Read–modify–write payload pairs with unknown fields to test for data loss.

Do not force all SDKs to store unknown fields; tests should compare **per-task contract behavior** rather than forcing every consumer into the same internal representation.

## 29. Security and Unexpected Data Testing

| Input/Scenario | Expected Outcome |
|---|---|
| POST with out-of-schema `isAdmin=true` | Privileged field is not written |
| POST with typo `shippingPrority` | Does not return fake success |
| PATCH undeclared field | Stable error, no partial side effect outside policy |
| JSON Merge Patch `null` vs. omitted field | Two cases are not interpreted identically |
| PUT from old client | Does not lose new fields contrary to contract |
| Extension key `system.role` | Rejected by namespace permissions |
| Extension key `__proto__` | Does not cause prototype pollution |
| Extension exceeding key count/bytes | Blocked by quota |
| Deeply nested / oversized item count JSON | Bounded by parser/validator limits |
| Response adds PII | Object/field-level authorization applied before return |
| Duplicate same event ID | No duplicate side effect |
| Event lacking valid signature | Handler is not dispatched |
| Critical unknown event type | Appropriate alert/reconciliation triggered |
| New error code | Client neither infers success nor blindly retries POST |
| New field through old BFF | Not silently dropped if contract requires preservation |
| Tampered signed payload | Fails integrity check |
| Cache returns different version representation | Validator/variant scope distinguishes properly |
| Request with duplicate JSON keys | Consistent parsing policy across gateway/validator/backend |
| Server receives unsupported schema keyword | Toolchain flags the issue instead of assuming validation works |
| Response bytes spike after new field | Latency/memory SLOs still pass or rollout halts |

For rejected write commands, do not check HTTP status alone; verify that **databases, external side effects, events/outbox, and idempotency state** contain no unintended effects.

## 30. Observability During Rollout and Legacy Consumer Support

Metrics to measure:

- `UNKNOWN_FIELD` rate per endpoint/API version/client class.
- Deserialization failures in instrumented SDKs.
- Count of unknown enum values/union variants/event types.
- 4xx errors after rollout and count of affected clients.
- Requests with new fields routed to old servers in multi-region setups.
- Data loss events in GET→PUT and read models.
- Response bytes, p95/p99 latency, CPU/memory.
- Extension key counts/bytes and quota violations.
- Authorization errors and out-of-scope data exposure.
- Webhook DLQs, ACK failures, and retry amplification.

A log entry can be as compact as:

```json
{
  "requestId": "req_901",
  "apiVersion": "v1",
  "clientClass": "mobile-legacy",
  "operation": "orders.update",
  "validationCode": "UNKNOWN_FIELD",
  "fieldPaths": ["/shippingPrority"]
}
```

Never log full request bodies, extension values, tokens, or PII just to detect unknown fields. Field names themselves can be untrusted input: sanitize/cap them before logging.

**Seeing zero errors does not mean every client is compatible**: offline apps, infrequent clients, and uninstrumented apps exist. Maintain a supported-consumer matrix, upgrade deadlines, and a notification/deprecation process.

## 31. Case Exercise: Multi-Partner Delivery Contract

An order management platform exposes:

```text
POST  /v1/orders
GET   /v1/orders/{id}
PUT   /v1/orders/{id}
PATCH /v1/orders/{id}
Webhook: order.status_changed
```

The product team plans to:

- Add `estimatedPackingAt` to responses for display.
- Accept `shippingPriority` and `extensions["partner.campaignCode"]` from new partners.
- Some V1 SDKs reject unknown response fields.
- Client V1 reads an order, edits `note`, then PUTs the full DTO, losing unknown fields.
- Server V1 currently ignores unknown fields in POST, including typo `shippingPrority`.
- An adapter JSON Schema uses `allOf`, while the base branch sets `additionalProperties: false`.
- Add status `AWAITING_CARRIER` and a new webhook `order.recalled`.
- The extension bag is unbounded and logged verbatim.
- Some regions have not upgraded during canary rollout.

**Questions:**

1. Classify each change by response field, input command, unknown enum/event, and workflow.
2. For `estimatedPackingAt`, which V1 clients will break and how must runtime settings be adjusted?
3. Why can Server V1 ignoring `shippingPriority` be more dangerous than returning `400`?
4. Design a request strict at the root while providing an extension bag with explicit namespaces, types, and quotas.
5. Why can `additionalProperties: false` inside an `allOf` branch reject fields from another branch?
6. Propose measures to prevent losing fields when Client V1 uses GET→PUT.
7. Should `AWAITING_CARRIER` be treated like `SHIPPED`? Why or why not?
8. What should consumers do with a new safety/product-critical event?
9. How do you prevent Client V2 from sending new fields to un-upgraded V1 backend regions?
10. Name ten contract tests and the three most important operational metrics.
11. When should API versioning/capabilities be used instead of telling clients to ignore unknown values?
12. If the server rolls back, how are records containing the new field handled?

### Hints

- **Additive response:** unused fields can usually be ignored, though privacy/size and strict runtimes still need checks.
- **Request extension:** the server must understand its semantics or reject it; never report applied when actually dropped.
- **Schema:** close the root, open `extensions` with explicit structure and quotas.
- **PUT:** use conditional PATCH, versioned write DTOs, or contract-defined field preservation.
- **Enum/event:** UI fallbacks can work, commands need authoritative validation; critical events need alerting/reconciliation.
- **Rollout:** server-first, canary, feature flags, capabilities/versioning, and a rollback plan.
- **Testing:** cover requests/responses, V1/V2 SDKs, workers, proxies, events, and business side effects.

**Extension exercise:** Create an OpenAPI 3.1 spec with request `additionalProperties: false` and a bounded extension bag, plus response extensibility. Diagram the GET→PUT data-loss sequence and the `If-Match` PATCH sequence. Explain why **accepting unknown response fields** does not guarantee **preserving unknown fields when writing back**.

## 32. Pre-Release Checklist for an Extensible Contract

- [ ] Distinguish unknown, optional, nullable, deprecated, reserved, and unknown enum/variant.
- [ ] Publish separate unknown-field policies for requests, responses, PATCH/PUT, and events.
- [ ] Clients do not crash on supplemental response fields unrelated to their task.
- [ ] Clients still validate fields/types required for correct behavior.
- [ ] Unknown enums/variants have safe fallbacks or unsupported notices.
- [ ] Unknown event types have ACK/retry/DLQ/reconciliation policies by criticality.
- [ ] Servers do not silently drop unknown command fields and return fake success.
- [ ] DTO mapping enforces allowlists, field-level auth, and mass-assignment protection.
- [ ] `400`/`422` statuses, error codes, and field paths for invalid input are documented.
- [ ] JSON Schema `additionalProperties`/`patternProperties`/`propertyNames` are placed at the right object boundaries.
- [ ] `allOf`/`unevaluatedProperties` are tested against actual target drafts and validators.
- [ ] Extension bags define namespaces, permissions, key/byte/depth quotas, and retention.
- [ ] Metadata never implicitly triggers sensitive business decisions.
- [ ] JSON Patch / JSON Merge Patch preserve semantics for unknown paths, omissions, and `null`.
- [ ] GET→PUT does not strip new fields outside replacement policy.
- [ ] `If-Match`/concurrency controls are preserved across contract changes.
- [ ] Proxies/adapters apply explicit preserve/reject/translate rules rather than stripping fields arbitrarily.
- [ ] Request signatures/canonicalization remain protected when forwarding new payloads.
- [ ] New error codes/extension members do not cause old consumers to treat errors as success.
- [ ] Additive request fields are tested against old servers and mixed-version rollouts.
- [ ] Breaking semantic changes have a version/capability strategy.
- [ ] Cache keys/ETags accurately reflect representation/version.
- [ ] Canary, telemetry, migration, and rollback strategies cover both data and code.
- [ ] Contract tests run with actual V1/V2 SDKs/clients, not just a JSON Schema validator.
- [ ] Body/CPU/memory budgets exist and post-extension performance is monitored.
- [ ] Unknown/extension values are not overly logged, preventing token or PII leaks.

## 33. Key Takeaways

**Controlled extensibility design does not mean allowing every object to contain every field.** Compatibility must distinguish three actions toward what a system does not yet understand: **ignore**, **reject**, and **preserve**.

**On the response side**, consumers can ignore unneeded new properties while still checking critical fields and providing safe fallbacks for new enums/variants. **On the request side**, servers should strictly validate impactful commands; unfamiliar keys outside permitted regions require explicit errors rather than silent drops or mass assignment. **At extension points**, enforce namespaces, schemas, ownership, quotas, and access permissions; never turn metadata into unstandardized business commands.

**Across read–modify–write cycles**, old clients can drop unknown fields and lose new data on PUT: use PATCH contracts, version/field ownership, or properly scoped preservation. In JSON Schema, `additionalProperties`, `patternProperties`, and `unevaluatedProperties` define open/closed boundaries, though behavior still depends on drafts, validators, and runtimes. When semantics, types, enums, events, or workflows change, use version/capability negotiation, verified rollouts, and a rollback strategy.

These practices help `INTEGRATION_API_FUNDAMENTALS` achieve its goal of designing APIs as **durable communication contracts** across client and server versions—flexible while preserving correctness, security, reliability, and integrability.

**References:**

- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): `properties`, `additionalProperties`, `patternProperties`, `propertyNames`, `unevaluatedProperties`.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): request/response schemas, content negotiation, and API contracts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): representations, method semantics, status codes, and conditional requests.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): handling missing fields vs. `null`.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): PATCH operations and paths.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): error extension members.
- [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): canonicalizing JSON when hashing/signing under contract.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): object/field authorization risks and untrusted input.
