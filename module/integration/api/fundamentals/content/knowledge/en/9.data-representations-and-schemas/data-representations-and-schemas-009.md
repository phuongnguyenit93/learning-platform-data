# Handling Unknown Fields and Extension Data in Contracts

An old client receives a JSON response containing an extra `deliveryEstimate` field it does not recognize. Should it ignore it, throw an error, or store it? In the opposite direction, a new client sends a `discountRate` field that an older API does not yet support. Should the server silently ignore it or reject the request? Both scenarios involve **unknown fields**, yet **they do not necessarily share the same handling**. The decision directly affects business correctness, security, and the ability to upgrade each system independently.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is treated as a **communication contract between systems**, not merely a URL and working JSON. This lesson belongs to the chapter **Data Representations and Schema Contracts**. The focus is distinguishing data unrecognized by the schema from **intentional extension areas**, then designing policies for requests, responses, and integration events that are clear, testable, and compatible as the API evolves.

Running example: a sales system sends a request to create an **inventory reservation** to the warehouse API `POST /v1/reservations`. The API uses JSON and models `externalOrderId`, `warehouseId`, and `items`; all endpoints, keys, and error codes in this lesson are **illustrative examples**, not mandatory HTTP requirements.

## 1. What Is an Unknown Field? New Does Not Automatically Mean Wrong

Suppose the initial contract publishes the request:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ]
}
```

Another request arrives:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ],
  "salesChanel": "web",
  "discountRate": 0.15
}
```

If the current schema **does not declare** `salesChanel` and `discountRate`, both are unknown fields to that schema version. Yet their nature may differ greatly:

- `salesChanel` may be a **typo** for `salesChannel`. Ignoring it leads the consumer to assume the system recorded the sales channel when it did not.
- `discountRate` may be a feature from a newer client that an older server **does not support yet**. Ignoring it causes the order to be processed **without a discount**, potentially creating financial discrepancies.
- A new field in a **response** such as `deliveryEstimate` may simply supply extra information that an old client can ignore while still completing its business task.
- A field like `extensions.x-partner-campaign` may sit inside a **contract-permitted extension area**, so it is not treated as an error even though its exact key name was not enumerated upfront.

**Unknown is relative to the schema and version understood by the receiver.** A field may be supported by a newer provider while remaining "unknown" to an older consumer. Conversely, a field may appear in JSON yet **not be writable** on a specific endpoint even though the server uses it in responses.

### 1.1. Distinguishing Five Cases

| Case | Example | Proper perspective |
| --- | --- | --- |
| Declared field with valid value | `quantity: 2` | Schema-valid and still subject to business validation. |
| Declared field with invalid type/value | `quantity: "two"` | **Known field, invalid value**; not an unknown field. |
| Undeclared field at that location | `salesChanel` | **Unknown field** under the active schema. |
| Extension field allowed under dedicated structure | `extensions: {"x-channel": "web"}` | Valid **if** it satisfies the extension area's rules. |
| Field known to server but non-writable by client | `unitPrice` in an order creation request | **Forbidden/read-only input**, must block unauthorized updates; not merely "unknown." |

This classification must consider the **exact nesting position**: a schema might allow `extensions` at the request root while rejecting `extraFlag` inside each `items[]` element. Never apply one payload-wide "allow unknown" flag and blur that distinction.

## 2. Three Common Policies: Reject, Ignore, Preserve

| Policy upon receiving unknown field | Behavior | Strengths | Risks/limitations |
| --- | --- | --- | --- |
| **Reject** (*reject / strict*) | Return validation error identifying the unsupported field. | Catches typos, prevents misinterpretation, reduces attack surface. | Newer clients may fail against older servers when sending extra properties. |
| **Ignore** (*ignore / tolerant*) | Continue processing known fields; disregard unrecognized ones. | Allows some older consumers to keep reading extended responses. | Can silently drop caller business intent; does not guarantee absolute compatibility. |
| **Preserve** (*preserve / round-trip*) | Store or forward unrecognized data per policy, potentially returning it later. | Useful for relays/events and governed extensions. | Complex around schemas, authorization, privacy, size, mapping, and data lifecycle. |

**There is no universal "always ignore" or "always reject" rule.** Decide based on **data direction and impact level**.

### 2.1. Reject: Useful Choice for State-Changing Requests

When a request has business side effects, rejecting unknown fields is usually safer than **accepting successfully while dropping intent**:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Accept: application/problem+json

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "discountRate": 0.15
}
```

If `discountRate` is outside the request contract, this example API **does not silently ignore it**. It rejects the request, tells the consumer which field is unsupported, and **creates no reservation**. If business logic required applying the discount, ignoring it and returning `201 Created` would be a severe contract violation.

Note: no HTTP rule mandates that all unknown fields return `422`. Providers can choose `400 Bad Request` or `422 Unprocessable Content` per their published validation policy, as long as it is consistent and actionable.

### 2.2. Ignore: Useful for Responses Adding Optional Fields

An old client only needs `reservationId` and `status`:

```json
{
  "reservationId": "res_8472",
  "status": "reserved",
  "deliveryEstimate": "2026-11-29T08:00:00Z"
}
```

If the contract states responses may add **optional fields**, the old client can read the two known fields and ignore `deliveryEstimate` without affecting its reservation decision. This is purposeful **tolerant reader** design.

However, **ignoring a field does not mean understanding the whole response correctly**. If the server uses a new field to alter the meaning of `status`, or a new field carries an important warning requiring client action, ignoring it causes business bugs. Those changes require **capability negotiation, contract versioning, or a different representation**.

### 2.3. Preserve: Never Implicitly Promise to Keep Ununderstood Data

A gateway that merely validates and forwards JSON may pass the payload intact; an SDK that decodes a response into a struct with only two properties can **drop unknown fields** upon re-encoding.

```mermaid
flowchart LR
    P["Producer v2<br/>status + deliveryEstimate"]
    T["Transformer v1<br/>understands only status"]
    D["Consumer / storage"]
    P -->|"Full JSON"| T
    T -->|"Serializes only known fields"| D
    N["deliveryEstimate is lost<br/>without a preserve mechanism"]
    T -.-> N
```

**Round-trip preservation must be an explicitly designed and tested commitment**, never assumed just because a parser accepts unknown fields. Answer whether unknown fields are persisted, returned, forwarded across all services, or stripped under security policies.

## 3. Requests, Responses, and Events Should Have Separate Policies

| Data flow | Goal | Typically sensible policy | Warning |
| --- | --- | --- | --- |
| **Write request** (`POST`, `PUT`, `PATCH`) | Client requests state creation or mutation | **Strict for core fields**, permitting extensions in controlled areas | Never silently ignore fields affecting price, permissions, state, or persisted data. |
| **Read request** (query/filter) | Client specifies search criteria | Document parameters and set a clear policy for unknown parameters | Silently ignoring a misspelled `?includeDeleted=true` can return unexpected data. |
| **API response** | Server supplies representation | Clients usually **accept additional optional fields** | New fields must not silently change published semantics. |
| **Event/message** | Producer broadcasts changes to many consumers | Consumers may ignore new optional fields; relays may need to preserve | Schema registry, replay, ordering, enum growth, and sensitive data can impact compatibility. |
| **Proxy/adapter** | Forward or transform data | Define copy, filter, map, preserve, or reject explicitly | Never let adapters become validation bypasses or silent data droppers. |

**Tolerant reader and strict writer do not contradict each other.** A system can be flexible when **reading** responses from a provider while strict when **receiving** side-effecting commands from consumers. This cuts business bugs while still allowing additive response evolution.

### 3.1. Accepting an Unknown Field Does Not Mean Supporting the Feature

Suppose v2 has `allowPartialReservation`:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "allowPartialReservation": true
}
```

If server v1 does not recognize this field yet still returns `201`, the new client may assume the server **permitted partial reservation**, whereas the server actually enforced **all-or-nothing**. Reject it or select a published version/capability instead. **Ignoring unknown requests is not a reliable form of backward support for every operation.**

### 3.2. Multi-Step Data Pipelines Need Explicit Preservation Policies

```mermaid
sequenceDiagram
    autonumber
    participant C as New Client
    participant G as API Gateway
    participant S as Old Service
    participant DB as Database
    C->>G: POST payload + unknown field
    G->>S: Forward per policy
    alt Strict request schema
        S-->>G: 422 Unknown field
        G-->>C: Error with field path
    else Ignore unknown (only if contract allows)
        S->>DB: Persist supported fields
        DB-->>S: Commit
        S-->>C: 201, must not imply unknown field was processed
    end
```

The diagram highlights **two alternative policies**. This lesson's example endpoint chooses **strict for core requests**. The ignore branch fits only where the contract explicitly allows new fields to be ignored without altering required business outcomes.

## 4. Designing Extension Areas: Controlled Extensibility

A simple way to avoid opening up the entire JSON object is reserving **one explicit location** for extension metadata:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ],
  "extensions": {
    "x-sales-channel": "web",
    "x-partner-campaign": "spring-2027"
  }
}
```

Here, `extensions` is **declared in the schema**, while keys inside it follow an agreed convention and may have no special meaning to the warehouse service. The `x-...` prefix is merely an **example API convention**, not required by JSON or HTTP.

### 4.1. Extension Purpose Must Be Explicitly Stated

| Design property | Illustrative contract |
| --- | --- |
| Placement | Only `extensions` at request level; no arbitrary fields at root. |
| Key name | Starts with `x-`, lowercase letters, digits, hyphens only. |
| Value type | String up to 100 characters in this example. |
| Count | Up to 10 keys, bounding storage and transfer costs. |
| Meaning | Operational/reconciliation extension metadata; **does not control pricing, inventory, or access permissions**. |
| Valid unknown-key rule | May be stored/returned if contract promises preservation; never interpreted as a core field. |
| Access permissions | Authorized callers only; values treated as untrusted data that may still contain sensitive info requiring protection. |
| Compatibility | If a key graduates to a core feature, follow a clear promotion and migration process. |

If the business wants metadata stored as objects, booleans, numbers, or arrays, design a **bounded value schema** instead of allowing arbitrary types everywhere. Unbounded `additionalProperties: true` admits unpredictable payloads, complicating data governance and upgrades.

### 4.2. Never Use Extensions to Bypass Core Rules

Never accept:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "extensions": {
    "x-is-admin": "true",
    "x-charge-amount": "0",
    "x-approved": "true"
  }
}
```

and use those three keys to grant admin rights, alter monetary amounts, or approve transactions. Even when keys are **syntactically valid**, they remain **client-supplied data**. If the business needs such capabilities, add dedicated authenticated, authorized, and tested fields/endpoints—never promote free-form metadata keys into trusted decision sources.

Certain keys may be blocked via a **denylist** or registry, yet **denylists alone are insufficient** to protect business operations. Decision logic must rely on verified sources and allowlists of modifiable fields.

### 4.3. Naming to Avoid Collisions

Two partners both sending `extensions.priority`, where one means "technical processing tier" and the other means "delivery priority," creates semantic conflict. Use clear namespaces such as `partnerA.campaign`, `warehouse.clientContext`, or a published prefixed name; what matters is that **ownership and meaning are defined**, not whether dots or hyphens are used.

If an API only allows pattern `^x-[a-z0-9][a-z0-9-]*$`, dotted names will be **invalid**; using dotted namespaces requires adjusting the pattern/schema accordingly. A solid naming rule must be documented and tested rather than vaguely stating "name things clearly."

## 5. JSON Schema and OpenAPI: Expressing Policies in Machine-Readable Form

JSON Schema controls which properties may appear inside an object. Key keywords include:

- `properties`: declares names and schemas of known properties.
- `required`: lists mandatory properties; does not mean other properties are forbidden.
- `additionalProperties`: applies a schema (or boolean `false`) to properties not matching `properties`/`patternProperties` **within the same schema object**.
- `patternProperties`: defines schemas for keys matching a regular expression.
- `propertyNames`: validates property names without validating their values.
- `unevaluatedProperties`: useful when composing schemas/`allOf`, checking properties not yet evaluated by matching branches.
- `minProperties`/`maxProperties` and string/array limits: bound counts and sizes when appropriate.

**Important default:** in JSON Schema, **omitting `additionalProperties` does not automatically forbid unknown fields**. If you want to close an object, state the policy explicitly. Furthermore, the machine-readable schema must match the actual server validator implementation—OpenAPI on paper alone is not enough.

### 5.1. OpenAPI 3.1 Example: Strict Root, Controlled Extension Map

Below is an **illustrative schema** for the `POST /v1/reservations` JSON request, using OpenAPI 3.1 Schema Object syntax aligned with JSON Schema:

```yaml
type: object
required:
  - externalOrderId
  - warehouseId
  - items
properties:
  externalOrderId:
    type: string
    minLength: 1
    maxLength: 64
  warehouseId:
    type: string
    minLength: 1
    maxLength: 64
  items:
    type: array
    minItems: 1
    maxItems: 50
    items:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
      additionalProperties: false
  extensions:
    type: object
    maxProperties: 10
    propertyNames:
      pattern: '^x-[a-z0-9][a-z0-9-]*$'
    additionalProperties:
      type: string
      maxLength: 100
additionalProperties: false
```

Reading the semantics accurately:

1. `externalOrderId`, `warehouseId`, and `items` are **required**.
2. The root object may contain **only the four declared keys**; `discountRate` or `salesChanel` at root is rejected.
3. Each `items[]` element allows only `sku` and `quantity`; a `unitPrice` key inside an item is rejected.
4. `extensions` is **optional**, and when present holds at most 10 pattern-compliant keys, each with a string value up to 100 characters.
5. The schema checks only **basic shape and bounds**; it does not verify that the warehouse belongs to the caller's tenant, SKUs exist, or metadata is free of sensitive data.

Valid example:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "extensions": {"x-sales-channel": "web"}
}
```

Rejected example because field is outside the root schema:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "discountRate": 0.15
}
```

Rejected example because extension value has the wrong type:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "extensions": {"x-sales-channel": {"label": "web"}}
}
```

An API can expand the value schema in the future, yet changing from string-only to object is not automatically safe for consumers assuming values are strings. **Extension contracts also need versioning and testing.**

### 5.2. Example Response Allowing Additional Optional Fields

To let older consumers read responses carrying new fields, the contract can declare that responses may include extra *optional* fields:

```yaml
type: object
required: [reservationId, status]
properties:
  reservationId:
    type: string
  status:
    type: string
    enum: [reserved, confirmed, cancelled]
  deliveryEstimate:
    type: string
    format: date-time
additionalProperties: true
```

`additionalProperties: true` here means **the schema permits** additional properties; it **does not require consumers to process them**, nor does it guarantee SDKs will preserve them upon re-serialization. To constrain the data type of extra fields, supply a schema instead of boolean `true`. Clients must honor the contract's tolerant reader clause.

### 5.3. The `additionalProperties: false` Trap with `allOf`

A common source of confusion:

```yaml
# Intent: extend core schema and add reference
allOf:
  - type: object
    properties:
      id: {type: string}
    additionalProperties: false
  - type: object
    properties:
      reference: {type: string}
```

In this snippet, the first branch knows only `id` and **rejects `reference`** because `additionalProperties: false` is evaluated within **the same schema object** as `id`. `allOf` does not automatically "merge properties across all branches" for that keyword.

With JSON Schema 2019-09/2020-12 and compatible tooling, you can write:

```yaml
allOf:
  - type: object
    properties:
      id: {type: string}
  - type: object
    properties:
      reference: {type: string}
unevaluatedProperties: false
```

Or declare all properties inside the final closed schema. **Watch out for dialect and library differences:** OpenAPI 3.1 uses a newer JSON Schema foundation than OpenAPI 3.0, and SDK/validator generators vary in support. Test schemas against **your actual validator and code generator**, not just by reading YAML examples.

### 5.4. Keep Parsers and Schemas Aligned

JSON objects can syntactically contain repeated property names, yet parser behavior varies across implementations. Example:

```json
{
  "quantity": 1,
  "quantity": 100
}
```

The JSON standard recommends **unique** property names; some parsers keep the first value, some keep the last, and some error out. For requests with side effects, **reject duplicate property names** or enforce identical parsing policy across all gateways and services. If a gateway validates `quantity: 1` while the backend processes `quantity: 100`, that is a bigger vulnerability than ordinary unknown fields.

JSON property names are **case-sensitive**: `warehouseId` is not automatically equivalent to `warehouseID`. Avoid relying on framework "friendly" name-mangling features unless defined in the contract.

## 6. Defining Server Behavior Upon Encountering Unknown Fields

For a write endpoint, you can structure the pipeline as:

```mermaid
flowchart TD
    I["Receive JSON request"]
    P{"Parseable JSON,<br/>within limits?"}
    E0["400 or matching error<br/>no side effects"]
    A{"Caller authorized and<br/>within resource scope?"}
    E1["401 / 403 / 404 per policy"]
    S{"Request schema passes<br/>including unknown policy?"}
    E2["400 / 422 + field path<br/>no side effects"]
    B{"Business rules valid?"}
    E3["Matching 4xx business error"]
    W["Write via allowlist and transaction<br/>return response per contract"]
    I --> P
    P -->|"No"| E0
    P -->|"Yes"| A
    A -->|"No"| E1
    A -->|"Yes"| S
    S -->|"No"| E2
    S -->|"Yes"| B
    B -->|"No"| E3
    B -->|"Yes"| W
```

This is an **illustrative implementation model**, not a mandatory execution sequence for every API. For instance, a server may authenticate identity before reading the full body, and security errors must prioritize anti-resource-enumeration policies. What must hold: **never let an unknown field mutate data merely because the parser decoded it successfully**.

### 6.1. Map Only Explicitly Writable Fields

Anti-pattern:

```javascript
// DANGEROUS example: copies every key sent by the client
Object.assign(reservationRecord, requestBody);
```

If the data record contains `isApproved`, `tenantId`, `unitPrice`, or `deletedAt`, callers can overwrite **unauthorized properties** even if the API never published them. This flaw is known as **mass assignment / over-posting**.

A safer approach:

```javascript
// Illustrative example: writable core fields are an explicit allowlist
const record = {
  externalOrderId: body.externalOrderId,
  warehouseId: body.warehouseId,
  items: body.items.map(item => ({
    sku: item.sku,
    quantity: item.quantity
  }))
};

// Verify warehouseId authorization and business rules before writing.
// Handle extensions strictly per schema, quota, and dedicated policy.
```

This is a **conceptual illustration**, not a complete production endpoint: validate before mapping, handle errors properly, use transactions as needed, verify tenant/resource permissions, and enforce data limits. For extension maps, block dangerous keys such as `__proto__` in prototype-pollution-prone runtimes, use safe parsers/map types, and never merge free-form maps into privilege-bearing objects.

### 6.2. Security and Sensitive Data in Extensions

`extensions` areas typically face looser schema checks than core fields, so enforce:

- **Request size limits**, JSON depth limits, max keys, and value lengths to prevent resource abuse.
- **Content-type restrictions**: reject files, tokens, passwords, or sensitive PII sent merely because a client wants to "attach extra info."
- **Never trust client metadata for authorization** or altering prices, taxes, stock, and state.
- **Logging/tracing controls**: unknown extensions may carry secrets; never dump full bodies into logs unconditionally.
- **Retention and deletion governance** when preservation is promised; unrecognized data still carries data-protection obligations.
- **Prevent key collision and injection** when passing values into SQL, NoSQL, search indexes, templates, or HTTP headers.

When the server cannot safely verify extension metadata, **rejection is a valid option**. Never turn extension storage into a backdoor bypassing data governance.

## 7. Impact of Unknown Fields on PUT, PATCH, and Partial Updates

A subtle risk arises when **an old consumer reads a newer representation and sends it back** after changing just one field.

Suppose server v2 returns:

```json
{
  "id": "res_8472",
  "status": "reserved",
  "deliveryPolicy": "priority"
}
```

SDK v1 does not recognize `deliveryPolicy`, so it maps the object to:

```json
{
  "id": "res_8472",
  "status": "reserved"
}
```

If the SDK sends this object via **`PUT` to replace the entire representation**, the API may interpret `deliveryPolicy` as removed and reset or delete it under published replacement semantics. The old consumer just accidentally **wiped out new data**.

### 7.1. Do Not Equate "Ignore Unknown" with "Round-Trip Safe"

- **Tolerant reading:** client accepts new data without necessarily retaining unrecognized fields.
- **Full-replacement updates:** the API must specify what happens when fields are omitted in `PUT`; never assume new fields are automatically preserved.
- **Partial updates:** `PATCH` with a published media type and schema edits only specified fields, reducing accidental loss of unrelated fields.
- **Concurrency:** `ETag` and `If-Match` detect concurrent representation changes; they do not replace field-understanding rules or guarantee preservation of unknown data.

A good contract **separates update request schemas** from response schemas, forbids sending read-only fields, and allows updating selected fields. Do not blindly use a `GET` response representation as a `PUT` body.

### 7.2. Watch the Difference Between Absent and Null

```json
{"deliveryNote": "Deliver after 18:00"}
```

```json
{"deliveryNote": null}
```

```json
{}
```

These three representations mean different things when defined by the API:

- **With value:** sets a specific note.
- **`null`:** may clear the note or represent missing data, depending on schema/method.
- **Field omitted:** in partial updates usually means **leave that field unchanged**; in full replacement it may apply defaults or remove the field, per contract.

With **JSON Merge Patch** (`application/merge-patch+json`), `null` for an object member means **remove the member** under patch format rules. Do not apply that interpretation automatically to arbitrary JSON bodies or every API schema.

Confusing *absent*, `null`, empty strings, and unknown fields causes data loss or unintended updates. Document each field and method explicitly.

## 8. Adding New Response Fields and Handling Unknown Enums/Variants

### 8.1. Adding Optional Fields Is Usually Easier Than Changing Existing Meanings

Suppose response v1 is:

```json
{
  "reservationId": "res_8472",
  "status": "reserved"
}
```

Response v2:

```json
{
  "reservationId": "res_8472",
  "status": "reserved",
  "expiresAt": "2026-11-27T10:00:00Z"
}
```

A tolerant reader client v1 can ignore `expiresAt` and still process `reserved`. However, if v2 **changes the semantics** so `reserved` is now temporary and clients must obey `expiresAt` to avoid shipping expired reservations, that is a **breaking business change**, even though syntactically only an optional field was added.

Therefore, compatibility checks must inspect **the decisions consumers make**, not only whether schemas still parse.

### 8.2. Unknown Enum Values Are Not Unknown Fields

A response:

```json
{
  "reservationId": "res_8472",
  "status": "awaiting_manual_review"
}
```

`status` is a **known field**, while `awaiting_manual_review` may fall **outside v1's enum**. This is an **unknown enum value** problem, distinct from an unknown field.

A display-only consumer might render "Unsupported status" and retain the raw value for logging. Yet a consumer making business decisions—such as shipping on `reserved` or refunding on `cancelled`—**must never coerce an unknown enum to `reserved` or `confirmed`**. Upon seeing an unfamiliar status, fail closed or block automated actions under defined safety rules.

### 8.3. Unknown Union/Discriminator Variants Can Change the Whole Schema

If an API uses a `type` field to choose among payload shapes:

```json
{
  "type": "partial_reservation",
  "reservedItems": [{"sku": "SKU-101", "quantity": 1}],
  "unavailableItems": [{"sku": "SKU-102", "quantity": 2}]
}
```

A consumer knowing only `type = full_reservation` or `type = rejected` **cannot simply ignore new fields and pretend processing succeeded**. It does not understand the semantics of `partial_reservation`. It needs an explicit **unsupported variant** branch or capability/version negotiation. This is why "just adding a discriminator value" can be a breaking change.

## 9. Two-Way Compatibility as Contracts Evolve

**Backward compatibility** and **forward compatibility** must be defined relative to who reads whom. In this lesson:

- **Old consumer reading new provider data:** commonly called provider backward compatibility for older clients.
- **New consumer sending data to old provider:** requires acceptance by the older server, which **cannot be assumed** just because the server allows extra response fields.

| Schema/behavior change | Old client reads new response | Old server receives new request | Condition to be safe |
| --- | --- | --- | --- |
| Add **optional, semantics-preserving** response field | Usually fine if client is tolerant | Not applicable | Must not break old client parser/mapping/logic. |
| Add **must-understand** response field | Can break logic | Not applicable | Capability/version negotiation or preserve old behavior. |
| Add optional request field | Not applicable | May be rejected if strict | Client sends only when server advertises support. |
| Add required request field | Not applicable | Old server does not understand | Fallbacks/versioning; avoid forcing old clients immediately. |
| Rename a field | Old client may lose data | Old server misses new name | Parallel transition, controlled mapping/deprecation. |
| Remove field from response | Old client may fail | Not applicable | Audit consumers depending on that field. |
| Change `quantity` from integer to string | Usually breaks parser/logic | May be rejected | Design a new schema/version rather than silent edits. |
| Add `status` enum value | Can fail even though object schema unchanged | Not applicable | Consumers have safe fallback or controlled upgrade. |
| Open `additionalProperties` unrestricted | Clients may receive extra data | Server may accept unowned fields | Must analyze security, data, and semantics; not automatically safe. |

A change is "non-breaking" only if **real consumers** keep functioning properly. OpenAPI diffs and schema compatibility checkers help catch structural changes, yet do not prove all business rules remain compatible.

### 9.1. Do You Need a New Version for Every Extension Field?

Not necessarily. Adding a truly optional response field when all clients follow tolerant-reader rules can happen within the same contract version. However, when adding request fields **affecting outcomes**, new must-understand enums, tighter validation rules, or changing unknown-field policies, consider **capability negotiation, published feature flags, versioning, or parallel support windows**.

For instance, if a client wants partial reservation support:

```http
POST /v2/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "allowPartialReservation": true
}
```

`/v2` here is an **illustrative choice** for a major semantic change. Some systems use a new endpoint or media-type versioning instead; regardless of versioning style, clients must know **the server actually supports the behavior** before sending a control field.

### 9.2. Promoting an Extension to a Core Field

Suppose `extensions.x-sales-channel` later becomes official `salesChannel`:

1. Publish `salesChannel` with clear schema, semantics, and permissions.
2. Define migration rules for legacy data and support window for `x-sales-channel`.
3. If both appear in one request, **never pick randomly in silence**: reject conflicts or publish deterministic precedence rules.
4. Add tests covering old clients, new clients, and relay systems.
5. Never allow free-form metadata to bypass validation just because its key now matches a core field.

This prevents two competing "sources of truth" for the same business attribute.

## 10. Error Responses When Schemas Encounter Unknown Fields

For this **strict input** example API, it can return:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-8c31

{
  "type": "https://api.warehouse.example/problems/unsupported-field",
  "title": "Unsupported data field",
  "status": 422,
  "code": "UNKNOWN_FIELD",
  "invalidParams": [
    {
      "name": "discountRate",
      "reason": "Field is not part of the v1 request schema"
    }
  ]
}
```

This example uses **Problem Details (RFC 9457)**. Fields `type`, `title`, and `status` belong to the standard model; `code` and `invalidParams` are **extension members defined by this example API**. `X-Request-Id` is a system-convention correlation ID, not a mandatory standard header.

If the field sits inside an array or nested object, point to its location **unambiguously**:

```json
{
  "code": "UNKNOWN_FIELD",
  "invalidParams": [
    {"name": "items[0].unitPrice", "reason": "Not allowed in request"},
    {"name": "extensions.bad key", "reason": "Extension name fails pattern"}
  ]
}
```

`invalidParams.name` here is an **illustrative path convention** of this API, not standard JSON Pointer. If a cross-system machine-readable format is needed, choose JSON Pointer (e.g., `/items/0/unitPrice`) and publish character-escaping rules.

### 10.1. Clarifying Client and Server Responsibilities

| Incident | Expected response |
| --- | --- |
| Client sends new field not yet supported by endpoint | Client drops the field or calls a capable endpoint/version; never retries verbatim. |
| Client misspells a field name | Fix client bug; add schema/validation tests before deployment. |
| Server emits response with new optional field | Tolerant old client processes known fields without misreading semantics. |
| Server sends unsupported new enum/variant | Consumer blocks unsafe business action and logs incompatibility. |
| Proxy/SDK drops extension needing preservation | Inspect end-to-end serialization, fix adapter, or adjust contract. |
| Extension exceeds quota/size | Return clear error; never silently truncate and report success if integrity is required. |

**Never dump every situation into `500 Internal Server Error`.** Unknown request fields are contract/validation issues; a response breaching compatibility promises may be a provider bug, requiring root-cause investigation rather than arbitrary status codes.

## 11. Contract Testing Across Versions and Strictness Levels

| ID | Input / condition | Expected result |
| --- | --- | --- |
| SCH-01 | `POST` with valid core fields | Creates exactly one reservation; response matches schema. |
| SCH-02 | `POST` adds `discountRate` at root | Rejected under strict input; no data created. |
| SCH-03 | `POST` contains misspelled `salesChanel` | Reports unknown field clearly; never silently ignored. |
| SCH-04 | `items[0].unitPrice` in body | Rejected because item object is closed with `additionalProperties: false`. |
| SCH-05 | `extensions` with pattern-valid key and valid string | Accepted within limits; stored/preserved only if promised by contract. |
| SCH-06 | `extensions` with key failing pattern | Validation fails. |
| SCH-07 | `extensions` has object where only string is allowed | Validation fails; no implicit coercion. |
| SCH-08 | `extensions` exceeds `maxProperties` or `maxLength` | Validation fails, preventing oversized payloads. |
| SCH-09 | JSON has two duplicate `quantity` keys | Parser/API handles per clear policy; prefer rejecting so proxy and service never disagree. |
| SCH-10 | Response v2 adds optional `deliveryEstimate` | Tolerant v1 consumer still reads `reservationId`/`status` without error. |
| SCH-11 | Response adds `status = awaiting_manual_review` | Old consumer does not treat it as `reserved` or `confirmed` to trigger side effects. |
| SCH-12 | Old SDK reads new response then re-serializes | If preservation is claimed, new field survives; otherwise do not use round-trip flow for overwrites. |
| SCH-13 | Full-replacement `PUT` omits new field | Behavior with absent fields matches contract, avoiding unexpected data loss. |
| SCH-14 | `PATCH` updates only `deliveryNote` | Other fields remain unchanged; verify `null` vs absent. |
| SCH-15 | Request tries sending client-supplied `isApproved` or `tenantId` | Cannot elevate privileges or write forbidden fields; verify real authorization and allowlist. |
| SCH-16 | Client v2 sends new feature to server v1 | Server v1 does not return fake success when mandatory condition is unenforced; fallback/version exists. |
| SCH-17 | Event v2 traverses adapter v1 to consumer v2 | Extensions requiring preservation are not dropped if round-trip is promised. |
| SCH-18 | Extension data contains PII/token or dangerous key | Blocked/masked/controlled per policy; never leaked in unauthorized logs, caches, or responses. |

When testing, do not merely assert schema parser pass/fail. Verify **what was written to the database, which events were emitted, whether prices/permissions changed, whether adapters dropped fields, and whether older consumers made safe decisions**.

### 11.1. Three Acceptance Criteria in Given–When–Then

```text
AC-UNKNOWN-01: Reject unknown command input
Given API /v1/reservations uses a strict root schema
When  caller sends a valid POST with discountRate added at root
Then  request is rejected with code UNKNOWN_FIELD
And   no reservation is created and no reservation event is emitted

AC-UNKNOWN-02: Tolerant response consumer
Given consumer v1 needs only reservationId and status
When  provider also returns optional deliveryEstimate
Then  consumer still processes both known fields accurately
And   does not treat unrecognized data as a business action

AC-UNKNOWN-03: Controlled extension input
Given schema allows at most 10 string extensions matching pattern x-...
When  caller sends syntactically valid extensions allowed by policy
Then  request is processed under normal business rules
And   extensions never decide permissions, prices, or state
```

These are **illustrative criteria** that must be concretized with test datasets, API versions, caller roles, tenants, side effects, and observability checks in the project environment.

## 12. Scenario Exercises and Solutions

### Scenario 1 — Typo, Yet Server Returns `201`

Client sends `"salesChanel":"web"`; server ignores the unknown field and creates the order successfully.

**Issue:** Both systems can misunderstand the contract; client code has no idea the field was dropped. For fields with business significance, **reject the request** and return the path and error code instead of returning false success.

### Scenario 2 — Old Consumer Sees `estimatedDelivery`

Response adds an estimated delivery date field; old consumer displays only order ID and status.

**Approach:** If the new field is truly optional and does not alter existing field meanings, the client can ignore it to preserve compatibility. If the new delivery date becomes mandatory for payment/shipping decisions, use an upgrade or feature-negotiation mechanism.

### Scenario 3 — Partner Wants to Send Custom Metadata

Partner needs to store campaign code `campaign-2027`, while the API does not want to open all root properties.

**Approach:** Consider `extensions` with agreed namespaced keys, value schemas, quotas, and security rules—e.g., `"x-partner-campaign": "campaign-2027"`. Document whether the provider persists and returns the extension.

### Scenario 4 — SDK Drops New Field Over `PUT`

SDK v1 reads representation v2, ignores `deliveryPolicy`, and sends back only the data it knows via `PUT`.

**Issue:** May overwrite/delete `deliveryPolicy` under full-replacement semantics. Avoid this round-trip pattern if the SDK does not preserve fields; separate update schemas, use `PATCH` appropriately, and use preconditions to prevent concurrent overwrites.

### Scenario 5 — Unrecognized Status

Server returns `status: "awaiting_manual_review"`; client v1 knows only `reserved`, `confirmed`, and `cancelled`.

**Approach:** Never treat an unrecognized status as `confirmed` to auto-ship. Use a safe fallback, store/log the raw value, and follow a consumer upgrade process. An unknown enum **is not an unknown field**.

### Scenario 6 — Extension Field Grants Privileges

Caller sends `extensions.x-is-admin = "true"` and the server relies on it to allow admin operations.

**Issue:** Security vulnerability. Client-supplied metadata is not verified identity; the server must check real authorization and never let extensions control sensitive attributes.

### Scenario 7 — Message Passes Through Old Adapter

Producer v2 emits an event with a new `riskCategory`; adapter v1 decodes into an old struct and re-serializes, causing the field to vanish.

**Approach:** If the pipeline requires **preserve** and downstream consumers need the field, upgrade the adapter/serialization to retain it safely, or upgrade the contract. If policy is **ignore** only, never claim extensions pass through intact.

## 13. Checklist When Designing and Publishing Extensible Schemas

1. **Classify:** is the unknown field a typo, a newer-version field, a read-only field, or an allowed extension?
2. **Separate directions:** do write requests, read requests, responses, and events each have their own unknown-field policy?
3. **Publish reject/ignore/preserve:** if preserve, what are its scope, retention window, and path across services?
4. **Executable schema:** are `additionalProperties`, `required`, `propertyNames`, `maxProperties`, and nested object limits configured properly?
5. **Bounded extensibility:** are key namespaces, value types, quotas, semantics, and usage permissions clear?
6. **Business semantics:** never ignore fields affecting price, permissions, state, or required outcomes while returning success.
7. **Security:** guard against mass assignment, key injection, data leaks, token/PII storage, and tenant conflicts.
8. **Data synchronization:** do SDKs, gateways, adapters, message brokers, and replays actually preserve data when promised by the contract?
9. **Compatibility:** do unknown enums/variants, new required fields, type changes, field removals, and semantic changes have upgrade plans?
10. **Testing:** are there tests for old client/new provider, new client/old provider, nested unknowns, duplicate keys, null/absent, `PUT`/`PATCH`, side effects, and payload limits?

## Key Takeaways

An **unknown field** is one lacking a definition in the receiver's **current schema and context**; it may be a typo, an unsupported feature, or supplemental data. **Extension data** is valid only when the contract **deliberately reserves an area, rules, and bounds** for it. The three approaches—**reject, ignore, preserve**—serve different goals with different consequences, and no single rule fits every exchange direction by default.

For integration APIs, a reliable baseline is **strict validation on side-effecting requests, safe tolerant reading of extended responses, and preserving unknown data only under explicit commitment**. Combining JSON Schema/OpenAPI, authorization, input checks, versioning strategies, and cross-version testing lets systems evolve without silently corrupting business logic or losing data.
