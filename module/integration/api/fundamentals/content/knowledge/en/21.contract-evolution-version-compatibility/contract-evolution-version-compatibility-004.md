# Removing, Renaming, Retyping, and Tightening Constraints on Exchanged Data

An orders API has been integrated by multiple partners for two years. The first version returns `customerName` as a string and `totalAmount` as a JSON number. The development team wants to "clean up the schema": drop `customerName`, replace `totalAmount` with an object carrying currency, and require `note` to be at least 10 characters long. Those changes look reasonable in the new codebase, yet old clients may lose data, fail to parse JSON, or become unable to place orders.

**Evolving an API contract** is not simply swapping in a cleaner schema. An existing contract is a **communication commitment between the provider and running consumers**: which data must appear, what its types and meanings are, which inputs are accepted, which errors and behaviors are returned, and when each side can deploy or upgrade. In particular, **removing, renaming, retyping, and tightening constraints** are four change categories that must be analyzed from both the **request** and **response** sides.

This lesson belongs to the chapter **Contract Evolution, Versioning, and Compatibility** of the **INTEGRATION_API_FUNDAMENTALS** module. The module aims to build API design foundations as **communication contracts between systems**, from request–response, exchanged data, and HTTP to errors, versioning, compatibility, security, reliability, and performance. The lesson uses JSON/HTTP/OpenAPI examples and rollout plans to help designers distinguish **safe changes**, **conditional changes**, and **changes that must be managed as breaking changes**.

> **Central principle:** Never conclude "compatible" merely because the new schema is valid. Identify **who produces the data, who reads it, the old/new value sets, and actual consumer behavior**. Changes that drop promised values, emit shapes consumers cannot understand, or reject previously valid inputs are breaking change candidates.

Endpoints, IDs, statuses, timestamps, versions, and data in this lesson are **illustrative**. No single versioning rule is mandated by HTTP for every API.

## 1. Why can changing a schema break integrations?

Consider the initial contract:

```http
GET /v1/orders/ord_1042 HTTP/1.1
Host: api.orders.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_1042",
  "customerName": "Nguyễn An",
  "totalAmount": 299000,
  "currency": "VND",
  "note": null,
  "status": "confirmed"
}
```

An existing consumer may be:

- Displaying `customerName` on invoices.
- Parsing `totalAmount` as a number and saving it to an accounting system.
- Distinguishing `note: null` from `note: ""`.
- Using the `status` enum to decide when to dispatch shipments.
- Serializing that exact response into caches, events, or reports.

Now the provider returns:

```json
{
  "id": "ord_1042",
  "customer": {"displayName": "Nguyễn An"},
  "totalAmount": {"value": "299000.00", "currency": "VND"},
  "note": "Deliver during business hours",
  "status": "confirmed"
}
```

Even though the new JSON **parses**, it **no longer satisfies the same contract**:

- `customerName` vanished.
- `totalAmount` changed from **number** to **object**.
- `currency` moved into another structure.
- `note` used to be nullable, and may now require non-null or a minimum length.

Failures can occur during parsing, mapping, business logic, or **silently**: the screen still loads yet displays the wrong amount. Hence both **schema compatibility** and **semantic compatibility** must be verified.

### 1.1. A contract is more than field names and types

| Layer | Example commitment | Potentially breaking change |
| --- | --- | --- |
| Syntax | `application/json`, object with `totalAmount` field | Drop field, change number to object |
| Structure | `items` is an array, `note` may be null | Change array to object; require non-null |
| Semantics | `totalAmount` is total in VND | Same number changed from VND to thousands of VND |
| Permissions | `customerName` returned only to authorized users | Data leak or stopping permitted info |
| Behavior | `POST` accepts orders with optional `note` | Suddenly rejects requests omitting `note` |
| Errors | `409 ORDER_ALREADY_CONFIRMED` | Returning another code skips old handler branch |
| Time | Timestamp is a UTC instant | Switching to local datetime without offset |
| Observability | Statuses/fields still used by SDKs | No telemetry, unaware old clients still depend on them |

OpenAPI/JSON Schema catches many structural mismatches, yet **cannot automatically understand every business meaning**. Semantics must also be documented and tested.

## 2. Two compatibility directions: inbound data and outbound data

First determine **who produces and who consumes each representation**:

| Direction | Producer | Consumer | Question when provider upgrades |
| --- | --- | --- | --- |
| **Request body** | Client/partner | API server | Does the new server still accept previously valid requests? |
| **Response body** | API server | Client/partner | Do old clients still read and interpret new responses correctly? |
| **Outbound webhook/event** | Event-emitting service | Receiver | Do old receivers understand the new event payload? |
| **Inbound callback/request** | Partner sending callback | Receiving service | Does the new listener still accept old payloads? |

Do not say "adding a field is safe" without specifying **in which direction** and how consumers handle unknown fields.

### 2.1. Valid data set model

Let:

- \(I_{\mathrm{old}}\): the set of requests accepted by the old contract.
- \(I_{\mathrm{new}}\): the set of requests accepted by the new contract.
- \(O_{\mathrm{old}}\): the set of responses conforming to the old contract.
- \(O_{\mathrm{new}}\): the set of responses conforming to the new contract.

If you want the **new server to serve old clients** without forcing clients to change requests, the ideal structural condition is:

\[
I_{\mathrm{old}} \subseteq I_{\mathrm{new}}
\]

Meaning previously valid requests **are not newly rejected by the new server**.

For responses, old clients were only promised data within \(O_{\mathrm{old}}\). A structural condition strict enough not to emit outputs outside the promise is:

\[
O_{\mathrm{new}} \subseteq O_{\mathrm{old}}
\]

Meaning the new server **does not return data shapes outside what the old contract allowed**.

**This is a simplified model, not complete proof of compatibility.** You must also consider:

- Do consumers handle **unknown fields** or unknown enums?
- Do consumers truly treat optional fields as optional?
- Does narrowing response values alter business behavior?
- Does the new schema redefine currency, timezone, precision, uniqueness, or ordering?
- Are permissions, caching, error mapping, HTTP statuses, or retention changed?

A "tighter" response schema can still break a client if the provider **changes data meaning** or stops producing cases the client relies on. Never approve rollouts using set inclusion alone.

### 2.2. Example of tightening constraints in both directions

Suppose old request `note` allowed strings of 0 to 500 characters. The new server requires at least 10 characters:

```text
Old valid request: {"note":"Hi"}
New request:       requires note.length >= 10
Result:            previously valid request is rejected
```

This is a **breaking request change** if kept under the same old contract.

Conversely, if the server **always returned** `status` in `["draft","confirmed","cancelled"]` and now commits to returning only `["confirmed","cancelled"]`, the new data structurally lies inside the old set. Yet if a consumer waits to see `draft` to complete a workflow, **business behavior has changed**. Check both behavior and expectations.

## 3. Risk map of the four change types

| Change type | Request: new server receives data | Response: old client reads data | Default conclusion |
| --- | --- | --- | --- |
| **Remove field** | Rejects or ignores a field old clients still send | Field needed by old clients disappears | **High risk**, especially for required fields |
| **Rename field** | Old clients send old name, new server only accepts new name | Old clients look for old name and get missing | **Usually breaking** without an alias |
| **Change type** | Old input fails new type | Parser/mapping rejects new type | **Usually breaking**, even if values "look similar" |
| **Tighten constraints** | Excludes previously valid requests | Output stays in narrower set but may alter semantics | **Requests usually breaking; responses need semantic check** |

Words like "usually", "may", and "per contract" matter here. An already-optional field with zero remaining consumers, or a provider authorized to evolve via an extensibility mechanism, can be an exception. **Verify**, never approve by gut feeling.

### 3.1. Distinguishing syntactic compatibility from expectation compatibility

An SDK may deserialize JSON into a class and default `customerName = null` when the key is missing, throwing no exception. Yet the UI may then render "Customer: null" or generate an invoice missing the name. **Not crashing does not mean non-breaking.**

Similarly, an API might accept `"299000"` instead of `299000`, yet numeric mapping can lose precision, change rounding, or fail on decimal formats. Test **business outputs**.

## 4. Removing fields: difference between dropping from request vs response

### 4.1. Removing a field from a response

Old contract:

```json
{
  "id": "ord_1042",
  "customerName": "Nguyễn An"
}
```

New contract returns only:

```json
{
  "id": "ord_1042"
}
```

If `customerName` is **required** or actually used by a client, this is a breaking change. Even when the schema marks it optional, the server **ceasing to return it altogether** can be a semantic break for consumers built on the habit of the provider always supplying the field.

Distinguish:

- **Required field:** old schema guarantees presence; removing it violates structure.
- **Optional field:** old schema allows absence; removing may be structurally valid, yet actual consumption must be checked.
- **Nullable field:** if still required while allowing `null`, **field absence** still differs from `field: null`.
- **Deprecated field:** marking deprecated is a migration signal; **it does not allow immediate deletion** while clients remain supported.

### 4.2. Removing a field from a request

Old client sends:

```json
{
  "externalOrderId": "order-1042",
  "note": "Deliver after 6 PM"
}
```

The new server no longer stores `note`:

- If the schema has `additionalProperties: false` and `note` is removed from properties, old clients may receive `422` or `400`.
- If the server **ignores** `note`, the request is accepted yet **the client's delivery instruction is no longer executed**. This can be a **more dangerous semantic breaking change than an explicit error**.
- If the field carries sensitive information no longer permitted to be collected, continuing to accept/ignore it may violate compliance; a clear termination policy is required.

**"Accept but ignore" is appropriate only when the field is verified to have no remaining business effect, clients are clearly notified, and compatibility evidence/terms exist.** Do not mask data loss behind a `200` or `202` response.

### 4.3. A deprecated field remains a commitment during the support window

Documentation example:

```yaml
customerName:
  type: string
  deprecated: true
  description: >
    Use customer.displayName on new clients.
    This field continues to be returned for v1 clients
    during the published support window.
```

`deprecated: true` in OpenAPI lets tools show warnings; **it does not automatically migrate clients or stop field usage**. You need a retirement plan, usage monitoring, and support timelines.

### 4.4. When should a field be removed?

Evaluation criteria:

1. Has the old contract reached its **official end-of-support date**?
2. Do you know **which clients/SDKs use the field**, rather than guessing from access logs?
3. Is there an adapter or versioned endpoint serving old clients?
4. Are notices, migration examples, and old/new tests in place?
5. Does the field contain PII/secrets that must stop being exposed earlier than the normal schedule?

If a field must be removed to stop a severe data leak, **security can take precedence over compatibility**, though the provider still needs to announce the change, assess impact, update the contract, and help consumers adapt; do not label it "non-breaking".

## 5. Renaming fields: add a migration path, do not swap in one shot

Suppose you want to rename `customerName` to `customer.displayName` to accommodate more attributes.

### 5.1. Breaking rename

From:

```json
{
  "customerName": "Nguyễn An"
}
```

to:

```json
{
  "customer": {
    "displayName": "Nguyễn An"
  }
}
```

This is **not just relabeling**: both the **field name and data path** changed. A consumer reading `response.customerName` cannot automatically know to look at `response.customer.displayName`.

### 5.2. Expand: return both during the transition phase

Transition response:

```json
{
  "customerName": "Nguyễn An",
  "customer": {
    "displayName": "Nguyễn An"
  }
}
```

For consumers **allowing unknown fields**, adding `customer` can be compatible while new clients adopt the new path. However:

- Clients with strict `additionalProperties: false` parsers under the old schema may reject the new field.
- Both fields must share **one source of truth**; never return `customerName` differing from `customer.displayName`.
- Moving to an object can affect cached body size, ETags, and field-level authorization.
- If display names differ in locale, format, or redaction, the two fields cannot be called "equivalent aliases" without explicit definition.

### 5.3. Request aliases: accept old and new names

During the transition phase, the server can accept:

```json
{"customerName":"Nguyễn An"}
```

or:

```json
{"customer":{"displayName":"Nguyễn An"}}
```

Yet if a client sends **both**:

```json
{
  "customerName": "Nguyễn An",
  "customer": {"displayName": "Nguyễn Bình"}
}
```

there must be a **conflict resolution rule**. A safe option in this example: **reject the request when both representations are present with inconsistent values** using code `CONFLICTING_CUSTOMER_FIELDS`, instead of silently picking the new field.

When the values match, both can be accepted per migration policy, normalized to **one canonical value**, and accompanied by a deprecation warning. If the contract wants to accept **only one of the two**, use `oneOf`/appropriate validation and clearly explain why sending both is rejected.

### 5.4. Do not equate a new name with a new meaning

If `customerName` previously meant "name on invoice" while `customer.displayName` is "user display name", they **are not safe aliases**. Name the new field according to its exact semantics (e.g., `billingName`), and keep the old field until data conversion and consumer sign-off are complete.

## 6. Changing field types: bugs often hide in parsing and math

Changing `totalAmount` from a JSON number to an object:

```json
{"totalAmount":299000}
```

to:

```json
{
  "totalAmount": {
    "amount": "299000.00",
    "currency": "VND"
  }
}
```

is a **breaking type change**: `number` → `object`, adding nesting and changing the decimal representation. Reusing the name `totalAmount` **does not make the two shapes compatible**.

### 6.1. Table of common type changes

| Before | After | Risk |
| --- | --- | --- |
| `number` | `string` | SDK receives wrong type; numeric parsing, locale, precision differ |
| `number` | `object{amount,currency}` | Changes entire shape and path |
| `integer` | `number` allowing decimals | Integer-only consumers may fail |
| `string` | `integer` | Leading zeros in order codes, postal codes, or identifiers are lost |
| `string timestamp` | `integer epoch` | Changes type, unit, and timezone |
| `object` | `array` | Changes structure and ordering/uniqueness semantics |
| `array` | `object keyed by ID` | Consumers iterating over arrays stop working |
| `boolean` | `string enum` | `true/false` are not equivalent to `"yes"/"no"` |
| `string` | `string` with changed meaning | No parser error yet business logic breaks |

**A field keeping the same JSON type can still be breaking if semantics change.** For instance, `"2026-11-27"` was a calendar date and is now treated as a timestamp; `"299000"` changed from VND to thousands of VND without changing type.

### 6.2. Numbers, precision, and currency issues

JSON has a `number` type, yet client runtimes have precision limits. JavaScript `Number` represents integers accurately only up to `Number.MAX_SAFE_INTEGER`. A 19-digit order ID should be a **string identifier**, not turned into a number just because it "looks numeric".

Currency requires:

- Explicit monetary unit and currency code.
- Clear decimal precision and rounding rules.
- Rules for negative amounts, very large numbers, minor units, and null.
- Conversion code that does not silently alter meaning.

A safer migration is:

```json
{
  "totalAmount": 299000,
  "total": {
    "amount": "299000.00",
    "currency": "VND"
  }
}
```

The old `totalAmount` field **retains its old type and meaning**, while `total` carries the new meaning. New consumers gradually switch to `total`; after the support window, the old field is removed in a new version. Never put **two types in one field depending on the call**, as that makes parsers, schemas, and tests unpredictable.

### 6.3. Why `oneOf: [number, object]` is rarely a good solution

The server could publish a schema permitting both forms:

```yaml
totalAmount:
  oneOf:
    - type: number
    - type: object
      required: [amount, currency]
      properties:
        amount: {type: string}
        currency: {type: string}
```

Yet if the provider **starts returning an object** in the same response to old clients, parsers expecting only a number still crash. **Widening a schema on paper does not automatically upgrade deployed consumers.** Unions can be used in a new API or new version when consumers know both variants, but should not be treated as proof of backward compatibility with old clients.

### 6.4. Date/time types and timezones

For example, changing:

```json
{"orderedAt":"2026-11-27T10:00:00Z"}
```

to:

```json
{"orderedAt":1795773600}
```

changes **string → number** and also changes the unit convention (seconds vs milliseconds). Even switching from `Z` to `+07:00` requires knowing whether consumers compare instants or literal strings. For calendar dates like `2026-11-27`, timezone conversion can shift the **business date**. Explicitly define RFC 3339 instant, date-only, offset, precision, and nullability instead of guessing.

## 7. Tightening constraints: changing the valid value set

Constraints can live in JSON Schema/OpenAPI, validation code, DB constraints, or business rules. When tightening, the API **narrows the set of values it accepts or can return**.

### 7.1. Common constraint tightenings

| Constraint | Before | After | Common request impact |
| --- | --- | --- | --- |
| `minLength` | 0 | 10 | Old strings of length 1–9 are rejected |
| `maxLength` | 500 | 100 | Strings of length 101–500 are rejected |
| `minimum` | 0 | 1 | Previously valid 0 is rejected |
| `maximum` | 10000 | 1000 | Previously valid 1001–10000 are rejected |
| `pattern` | Any string | Uppercase + hyphen only | Old values fail regex |
| `enum` | draft, confirmed, cancelled | confirmed, cancelled | Previously valid draft is rejected |
| `required` | `note` optional | `note` required | Requests omitting note are rejected |
| `nullable` | `string \| null` | `string` | `note: null` is rejected |
| `additionalProperties` | Allows extra fields | `false` | Unknown request fields are rejected |
| `minItems` | 0 | 1 | Empty arrays are rejected |
| `uniqueItems` | Unconstrained | `true` | Previously valid arrays with duplicates are rejected |
| `format` / business validator | Loose check | Stricter check | May reject historical values clients used to send |

For **requests**, tightening any constraint can keep `I_new` from **containing all of** `I_old` and is a breaking change, unless the old contract already stated that requirement and the server previously **enforced it wrongly** (real impact must still be evaluated).

### 7.2. `required`, `nullable`, and `default` differ

JSON Schema example:

```yaml
type: object
required: [id, note]
properties:
  id:
    type: string
  note:
    type: [string, "null"]
```

Here `note` is **required to be present**, though its value may be `null`.

Three requests:

```json
{"id":"ord_1042"}
```

```json
{"id":"ord_1042","note":null}
```

```json
{"id":"ord_1042","note":""}
```

Under this example schema, the first request is **invalid** (missing `note`), while the next two are valid (unless a minLength also applies). Never conflate **absent / null / empty string** merely for serializer convenience.

A JSON Schema `default` carries default metadata for tools/consumers; **it does not guarantee every JSON Schema validator auto-inserts defaults**. If the API intends to apply a default when a field is omitted, publish the **runtime semantics** and test them.

### 7.3. Tightening constraints on responses can differ

If a response previously guaranteed `quantity` in `[0, 1000]` and the new server returns only `[1, 1000]`, the new response **still conforms to the old schema** in type and range. However:

- A consumer using `quantity=0` to detect out-of-stock items stops seeing that signal.
- Omitting `draft` orders can break workflows.
- If the old schema allowed `note` to be null and the new server always returns a string, that is **narrowing the response domain**, yet changes the semantics of "no note yet".

In summary: **narrowing outputs can be structurally compatible without being automatically business-compatible**.

### 7.4. Loosening constraints can also break in the opposite direction

If the server expands response `status` from a three-value enum to five values, that **expands the output set**. Consumers using exhaustive switches over three values may crash or take wrong branches.

If the server **loosens requests** to accept more values, old clients sending old requests are usually unaffected; yet if new clients start sending the new values to old servers during a distributed rollout, failures can occur. Always consider **mixed-version deployments and update ordering**.

## 8. Do not forget error responses, metadata, and enums

"Exchanged data" is not limited to `200 OK` JSON bodies. An API also sends errors, headers, and events:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.orders.example/problems/order-already-confirmed",
  "title": "Order is already confirmed",
  "status": 409,
  "code": "ORDER_ALREADY_CONFIRMED",
  "orderId": "ord_1042"
}
```

If the provider renames `code` to `ALREADY_DONE`, drops `orderId`, or switches `409` to `200` with `success=false`, consumers may stop handling errors properly.

### 8.1. Error codes are usually more stable than prose messages

With Problem Details (RFC 9457), `type` identifies the problem type, `title` and `detail` are human-readable descriptions, and `status` mirrors the HTTP status of the response. Fields `code` and `orderId` in the example are **API-defined extensions**, not mandatory RFC fields.

Changes should be classified:

| Change | Compatibility analysis |
| --- | --- |
| Fix typo in `title` or localize `detail` | Usually safe **if** consumers do not parse prose text |
| Change `type` or `code` in client use | Can be breaking, requires alias/versioning/transition |
| Drop `orderId` used by consumer for reconciliation | Breaking for that consumer |
| Add optional extension field | Conditional: consumers must tolerate unknown fields |
| Change `409` to `422` | Can break SDK retry/branching |
| Change `retryable` boolean or its meaning | Can trigger wrong retries and side effects |
| Change `Retry-After` format or omit it | Can alter load behavior and reliability |

### 8.2. Enums are easily misjudged

For **response enums**, adding `"on_hold"` to `status` can be breaking if old consumers use exhaustive switches with no unknown branch. For **request enums**, adding an accepted value usually widens inputs; however, new clients must send that value only to **supporting server versions**.

For **removing a request enum value**, old clients may keep sending the now-forbidden value. For **removing a response enum value**, the schema narrows, yet workflows depending on that state may stop triggering.

Designing SDKs with an `UNKNOWN` fallback helps tolerate **new response enum values** when the contract allows extension. Never silently turn an unknown payment status into `PAID` or `FAILED`; fallbacks must have safe semantics.

### 8.3. Webhooks and events also need contract migration

Suppose a consumer receives `order.confirmed` event v1:

```json
{
  "eventId": "evt_9021",
  "eventType": "order.confirmed",
  "eventVersion": 1,
  "data": {
    "orderId": "ord_1042",
    "totalAmount": 299000
  }
}
```

If `data.totalAmount` changes from number to object, **old event receivers** can break even if the REST API is versioned. **Messages/events need their own versioning/schemas**, preserving event IDs for deduplication and providing adapters/dual-publish if needed.

Publishing two versions of an event can cause consumers to process the same business event **twice** without proper scoping/event identity. Never "dual publish" while neglecting deduplication/idempotency design.

## 9. End-to-end case: upgrading the Order API while old clients keep running

**Design goal:** separate customer name, represent currency more accurately, and standardize notes without crashing the legacy ERP upon deployment.

### 9.1. Active v1 contract

```http
POST /v1/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 12d799bb-a2fe-4e87-a8e6-275ead2d68fb

{
  "externalOrderId": "ext-1042",
  "customerName": "Nguyễn An",
  "totalAmount": 299000,
  "currency": "VND",
  "note": "Deliver after 6 PM"
}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_1042
Content-Type: application/json

{
  "id": "ord_1042",
  "customerName": "Nguyễn An",
  "totalAmount": 299000,
  "currency": "VND",
  "note": "Deliver after 6 PM",
  "status": "created"
}
```

The v1 contract specifies:

- `customerName` is a **required string** in requests and must also appear in responses.
- `totalAmount` is an **integer VND in whole đồng** (not used for foreign currency decimals).
- `currency` currently supports only `VND`.
- `note` is optional in requests; responses may contain `null`.
- `status` returns one of `created`, `confirmed`, `cancelled`.

The team wants to add `customer.displayName` and `total: {amount, currency}`, while dropping `customerName`, `totalAmount`, and `currency` from v2.

### 9.2. Wrong approach: replacing the v1 representation directly

```json
{
  "id": "ord_1042",
  "customer": {"displayName": "Nguyễn An"},
  "total": {"amount": "299000.00", "currency": "VND"},
  "note": "Deliver after 6 PM",
  "status": "created"
}
```

If this response is immediately returned from `GET /v1/orders/{id}`, clients expecting `number totalAmount` and `string customerName` **have their contract broken**. Even though the new OpenAPI describes the object accurately, old SDKs have not been recompiled and deployed.

### 9.3. Expand phase when a version supports two client shapes

If the old response schema permits extension fields and clients are verified to tolerate unknown fields, you can **add new fields while keeping old fields**:

```json
{
  "id": "ord_1042",
  "customerName": "Nguyễn An",
  "customer": {
    "displayName": "Nguyễn An"
  },
  "totalAmount": 299000,
  "currency": "VND",
  "total": {
    "amount": "299000.00",
    "currency": "VND"
  },
  "note": "Deliver after 6 PM",
  "status": "created"
}
```

Conditions:

- **Single source of truth** for both old and new representations.
- Tests verifying exact amount mapping with zero currency drift.
- Schema/documentation stating new fields are optional for old clients.
- Strict clients rejecting unknown fields must receive the exact v1 representation or use a separate version/profile.
- Old fields are not removed merely because new client adoption is growing fast.

### 9.4. Requests during the migration phase

The server can accept **two shapes** and map them into an internal canonical model:

```mermaid
flowchart TD
    IN["POST /v1/orders or /v2/orders"]
    AUTH["Authn/authz, tenant scope, size limits"]
    V1["Validate v1<br/>customerName + integer totalAmount + currency"]
    V2["Validate v2<br/>customer.displayName + total.amount + currency"]
    MAP["Map into canonical domain model"]
    BIZ["Business validation, transaction, idempotency"]
    R1["Serialize v1 response"]
    R2["Serialize v2 response"]
    IN --> AUTH
    AUTH -->|"v1 profile"| V1
    AUTH -->|"v2 profile"| V2
    V1 --> MAP
    V2 --> MAP
    MAP --> BIZ
    BIZ --> R1
    BIZ --> R2
```

This is an **architectural diagram**, not an implication that the server runs both serializers per request. The API picks **exactly one version/profile** per request and returns the matching response.

### 9.5. Illustrative v2 contract

```http
POST /v2/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 818ab3d9-79e2-4e9b-841e-65a67e6c5e38

{
  "externalOrderId": "ext-2042",
  "customer": {
    "displayName": "Nguyễn An"
  },
  "total": {
    "amount": "299000.00",
    "currency": "VND"
  },
  "note": "Deliver during business hours"
}
```

```http
HTTP/1.1 201 Created
Location: /v2/orders/ord_2042
Content-Type: application/json

{
  "id": "ord_2042",
  "customer": {"displayName": "Nguyễn An"},
  "total": {
    "amount": "299000.00",
    "currency": "VND"
  },
  "note": "Deliver during business hours",
  "status": "created"
}
```

V2 **does not automatically inherit newly tightened constraints** if doing so breaks business needs of supported consumers. For example, to require `note` to be at least 10 characters, the provider must explain **why**, decide what to do with v1's `note=null`/missing, and ensure v2 migration is ready. New version constraints must not be applied implicitly to v1 while both remain supported.

### 9.6. Both versions writing the same order

During transition:

- Both v1 and v2 map to the **canonical domain model**, rather than storing two independent business objects.
- Business uniqueness such as `(tenantId, externalOrderId)` must still be enforced across versions when business rules require.
- `Idempotency-Key` needs clear namespace/operation semantics: **retrying the same logical operation must not create duplicates** merely because the URL changed from `/v1` to `/v2`.
- If cross-version replay is unsupported, document that clients must stay on **the original request version** and provide business lookup/reconciliation during migration.
- The old version response keeps old numeric and enum meanings; the new version uses the new projection.

Do not "dual write" to two separate databases assuming automatic consistency; use real transactions/outbox/reconciliation per architecture.

## 10. Expand → migrate → contract: risk-reduction workflow

The workflow typically has three stages, plus **observability and rollback checkpoints**:

### 10.1. Expand

The provider prepares to accept or emit **both old and new shapes** in the right supported profiles:

- Add new fields **without deleting old fields**, if compatible with consumers or via version-specific responses.
- Server keeps accepting old requests; v2 endpoint starts accepting new requests.
- Build v1↔domain and v2↔domain adapters, avoiding leaking v2 logic into v1 code.
- Add CI schema diffs, contract tests, and version/field usage telemetry.
- Add `deprecated` markers and migration docs, not just generic release notes.

### 10.2. Migrate

- Upgrade SDKs/clients by identified cohorts.
- Consumers read new fields with **semantically safe fallbacks**, never arbitrary guesses.
- Track which clients still request v1 responses; for specific response fields, traffic logs alone **do not prove** consumers stopped reading old fields.
- Reconcile old/new values to catch mapping drift.
- For reshaped inputs, monitor rejection rates, mismatch rates, data correctness, and duplicate side effects.
- Preserve rollback capability without corrupting data already written by v2.

### 10.3. Contract

Once exit criteria are met:

- Retire old fields **in the version/profile with published end-of-support**; do not break v1 data while v1 remains supported.
- Remove old adapters once no supported consumers, historical messages, or retries depend on them.
- Update documentation/changelogs, code generation, and contract tests.
- Remove feature flags/dual-writes after gathering evidence.

```mermaid
flowchart LR
    E["EXPAND<br/>schema + adapters supporting old/new"]
    M["MIGRATE<br/>client rollout + observation + reconciliation"]
    G{"Exit criteria met<br/>to retire support?"}
    C["CONTRACT<br/>remove old fields/adapters in new version"]
    H["Keep support<br/>investigate and communicate"]
    E --> M --> G
    G -->|"Yes"| C
    G -->|"Not yet"| H --> M
```

### 10.4. Exit criteria must be evidence-based

| Check | Example criterion |
| --- | --- |
| Consumer inventory | List of client owners, SDK versions, and contact channels |
| Version traffic | Zero v1 requests over an appropriate window, **if sufficient to conclude** |
| Field usage | Consumers confirmed dropping the field; new client contract tests running |
| Data conversion | Old/new values reconciled across diverse samples without precision loss |
| Backfill/history | Old data migrated or readable via adapters |
| Pending workflows | No remaining jobs/retries/historical events needing old shape |
| Change communication | Notices, timeline, and rollback instructions published |
| Security | Sensitive fields not kept longer than approved necessity |

**Not every field read by a client is observable from request logs.** The provider sees that a client called `GET /orders`, not whether it read `customerName`. Consumer-driven contracts and integrator confirmations close this gap.

## 11. Versioning when two schemas cannot live in one representation

When a change breaks the published contract, the provider must separate versions or profiles so old and new consumers are not forced onto the same representation.

### 11.1. Ways to express versions

| Method | Example | Decisions needed |
| --- | --- | --- |
| URL path | `/v1/orders` and `/v2/orders` | Visible in URLs; routing, caching, and docs must support both |
| Media type | `Accept: application/vnd.example.order-v2+json` | Content negotiation and cache `Vary: Accept` |
| Custom version header | `Api-Version: 2026-11-27` | Gateways, caches, and SDKs must forward accurately |
| Release-date API | `2026-11-27` | Needs version selection and sunset docs |
| Separate endpoint/resource | `/orders` vs `/order-views` | Suitable when model changes fundamentally, not just field names |

None of these automatically guarantees backward compatibility. **Version is a published contract boundary**, while the backend may share code/domain models. If headers select representations, cache keys, `Vary`, observability, and permissions must be handled.

### 11.2. SemVer does not replace consumer testing

Using a "major version" on breaking changes is a **good convention to adopt**, not an HTTP law. A schema diff tool may tag removing a required field as "major", yet cannot know:

- That the amount unit changed while the JSON type stayed `number`.
- That an old field may be returned only to one permission group.
- Whether clients use an old enum value to trigger a workflow.
- Whether legacy database tables still hold records violating new constraints.

Versioning must combine **semantic review, consumer contracts, and real deployments**.

### 11.3. Do not confuse API version with persistence version

A database can migrate `customer_name` into two separate columns while endpoint v1 still maps and returns `customerName` as before. Conversely, an unchanged database does not permit renaming API response fields.

Separating **internal schema evolution** from **external API contracts** lets providers improve storage without forcing all partners to upgrade simultaneously.

### 11.4. Deprecation, Sunset, and notices

Providers can publish a schedule:

```text
T0:  Announce customerName deprecated; support customer.displayName.
T1:  New SDKs and v2 endpoints live; migration begins.
T2:  Monitor usage, reconcile, contact remaining dependent clients.
T3:  Announce v1 end-of-support date and upgrade guide.
T4:  Retire v1 after support policies/exceptions are resolved.
```

HTTP offers header mechanisms to aid deprecation/sunset signaling, yet clients will not migrate automatically just because the server sends headers. If used, follow the semantics/format of the relevant specifications, and **never treat them as replacements** for docs, email/portal notices, SDK support, and consumer tracking.

### 11.5. Mixed-version deployment is normal

During rolling/canary deployments, part of the server or client fleet runs old versions:

```text
Client v1 -> Server v1 or v2
Client v2 -> Server v1 or v2
```

All four combinations in the matrix must be evaluated. If server v1 does not yet accept a new field, do not enable clients to send it across the fleet before servers support it. If new responses are emitted before clients update, long-offline devices can break.

## 12. OpenAPI/JSON Schema: testable before–after examples

### 12.1. Request schema v1

```yaml
OrderCreateV1:
  type: object
  required:
    - externalOrderId
    - customerName
    - totalAmount
    - currency
  properties:
    externalOrderId:
      type: string
      maxLength: 64
    customerName:
      type: string
      minLength: 1
      maxLength: 200
    totalAmount:
      type: integer
      minimum: 0
      description: Integer amount in whole VND
    currency:
      type: string
      enum: [VND]
    note:
      type: [string, "null"]
      maxLength: 500
  additionalProperties: false
```

### 12.2. Request schema v2

```yaml
OrderCreateV2:
  type: object
  required:
    - externalOrderId
    - customer
    - total
  properties:
    externalOrderId:
      type: string
      maxLength: 64
    customer:
      type: object
      required: [displayName]
      properties:
        displayName:
          type: string
          minLength: 1
          maxLength: 200
      additionalProperties: false
    total:
      type: object
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^[0-9]+(\.[0-9]{1,2})?$'
          description: Non-negative decimal string; explicit scale rules per currency
        currency:
          type: string
          enum: [VND]
      additionalProperties: false
    note:
      type: [string, "null"]
      maxLength: 500
  additionalProperties: false
```

These two schemas **are not interchangeable**. V2 uses different types/shapes, requiring versioning/adapters. Notice the example **does not tighten** `note` to demonstrate that **changing shape does not require tightening validation**. If tightening is desired, treat it as a separate decision evaluated for migration and historical data.

### 12.3. Response schema v1 stays intact while v1 is supported

```yaml
OrderResponseV1:
  type: object
  required: [id, customerName, totalAmount, currency, status]
  properties:
    id: {type: string}
    customerName: {type: string}
    totalAmount: {type: integer}
    currency: {type: string, enum: [VND]}
    note: {type: [string, "null"]}
    status: {type: string, enum: [created, confirmed, cancelled]}
  additionalProperties: false
```

Because of `additionalProperties: false`, adding `customer` directly to the v1 response **can break strict-schema clients**. In this example, the safe approach is **returning the v1 representation matching v1 schema** to v1 consumers; v2 responses are returned only on the v2 endpoint/profile. That is why "returning both old and new fields" cannot always be used on an endpoint with a published closed schema.

### 12.4. Response schema v2

```yaml
OrderResponseV2:
  type: object
  required: [id, customer, total, status]
  properties:
    id: {type: string}
    customer:
      type: object
      required: [displayName]
      properties:
        displayName: {type: string}
    total:
      type: object
      required: [amount, currency]
      properties:
        amount: {type: string}
        currency: {type: string, enum: [VND]}
    note: {type: [string, "null"]}
    status: {type: string, enum: [created, confirmed, cancelled]}
```

These snippets are **OpenAPI 3.1/JSON Schema fragments** for comparison, not complete OpenAPI files with `openapi/info/paths/securitySchemes` and full metadata. The server must validate at **runtime** and test mapping; writing a schema alone does not make an adapter work.

### 12.5. What can and cannot schema diff do?

Automated diffs usually detect:

- Added or removed required fields.
- Property type changes, `enum` changes, tightened min/max/patterns.
- Removed paths/methods/response codes.
- Changed media types, parameters, or security requirements.

Yet diffs cannot prove:

- That two aliased fields share the same meaning.
- That historical data converts without losing precision/currency.
- That business validation and authorization stay preserved.
- That auxiliary services still receive old event schemas.
- That running consumers have actually upgraded.

**Diff is an early signal for review, not a compatibility certificate.**

## 13. Adapters and data conversion: preserve meaning, not just cast types

Across two versions, choose a **canonical business model** to avoid two code branches having divergent order-processing logic.

```text
            Contract v1           Contract v2
                |                      |
         validate + map v1      validate + map v2
                |                      |
                +------ Canonical order model ------+
                               |
                        Business service
                               |
                    Persist / authorize / events
                               |
                  +------------+------------+
                  |                         |
             serialize v1             serialize v2
```

### 13.1. Illustrative TypeScript adapter pseudocode

```typescript
type OrderV1 = {
  externalOrderId: string;
  customerName: string;
  totalAmount: number; // integer VND, only when safe integer is guaranteed
  currency: "VND";
  note?: string | null;
};

type OrderV2 = {
  externalOrderId: string;
  customer: { displayName: string };
  total: { amount: string; currency: "VND" };
  note?: string | null;
};

type CanonicalOrder = {
  externalOrderId: string;
  billingDisplayName: string;
  amountMinorUnits: bigint;
  currency: "VND";
  note: string | null;
};

function fromV1(input: OrderV1): CanonicalOrder {
  if (!Number.isSafeInteger(input.totalAmount) || input.totalAmount < 0) {
    throw new Error("INVALID_TOTAL_AMOUNT");
  }
  return {
    externalOrderId: input.externalOrderId,
    billingDisplayName: input.customerName,
    amountMinorUnits: BigInt(input.totalAmount),
    currency: input.currency,
    note: input.note ?? null
  };
}

function fromV2(input: OrderV2): CanonicalOrder {
  // Example: VND uses whole-unit integers. Accept only .00 decimals;
  // never use Number(input.total.amount) to round silently.
  if (!/^(0|[1-9][0-9]*)(\.00)?$/.test(input.total.amount)) {
    throw new Error("INVALID_TOTAL_AMOUNT");
  }
  const whole = input.total.amount.split(".")[0];
  return {
    externalOrderId: input.externalOrderId,
    billingDisplayName: input.customer.displayName,
    amountMinorUnits: BigInt(whole),
    currency: input.total.currency,
    note: input.note ?? null
  };
}
```

This is an **academic snippet**, not complete validation. Before invoking the adapter, you still must validate schemas, authenticate callers, verify tenants, permissions, input lengths, and business amount bounds; when returning v1, verify the amount fits **v1's integer range**. The model uses `bigint` to avoid domain precision loss, yet JSON serializers **do not automatically stringify `BigInt`** in JavaScript: convert to the defined v1/v2 representation before sending over HTTP.

### 13.2. Do not auto-round data during migration

If v2 receives `"299000.50"` VND when the business only supports whole VND, the example adapter **rejects** it. If it silently rounded to 299001, converted to v1, and was fetched again via v2, the data **would no longer retain its original meaning**. Currencies with different minor units require currency-specific rules; never force all currencies into a single fixed regex and claim multi-currency compatibility.

### 13.3. Data backfill and schema migration

If legacy storage only has `customer_name`, v2 can read from it via an adapter without immediate backfilling. Yet when adding a new customer structure:

- **Expand the database schema** before new apps write new data.
- Backfill in checkpointed, idempotent, audited batches; never lock the system indefinitely.
- Write consistently or use a canonical source to keep old/new projections aligned.
- Reconcile migrated records, including nulls, Unicode, and large amounts.
- Drop old columns only when no readers, jobs, or historical events still rely on them.

**External API changes and database schema migrations follow separate schedules**; coordinate their ordering to prevent downtime, without leaking DB column names into the public contract.

## 14. Validation boundaries: do not apply v2 rules to v1 clients

Each version should have its own **schema and corresponding error mapping**:

```mermaid
sequenceDiagram
    autonumber
    participant C1 as Client v1
    participant C2 as Client v2
    participant A as API version router
    participant V1 as v1 validator/adapter
    participant V2 as v2 validator/adapter
    participant D as Domain service
    C1->>A: POST /v1/orders
    A->>V1: Validate v1 input
    V1->>D: Canonical order
    D-->>V1: Outcome
    V1-->>C1: Serialize v1 response
    C2->>A: POST /v2/orders
    A->>V2: Validate v2 input
    V2->>D: Canonical order
    D-->>V2: Outcome
    V2-->>C2: Serialize v2 response
```

### 14.1. Sensible validation order

1. Parse media type/request body within size bounds.
2. Authenticate/authorize within the verified scope.
3. Select **version/profile** from a valid route/header/media type.
4. Validate structure against the selected version's schema.
5. Normalize types in the adapter **without losing semantics**.
6. Apply business rules for the operation/caller, respecting contract version.
7. Execute idempotency/concurrency/transactions in the right scope.
8. Serialize the response under the **same selected version** and current permissions.

Exact ordering of authentication, parsing, and routing can vary by gateway/framework; the essential rule is **never choose policies based on an unverified self-declared caller field**, and never mix v2 validation into v1.

### 14.2. Unknown-field handling must be published

If the API **closes schemas** with `additionalProperties: false`, clients sending unlisted fields are rejected. That prevents input typos from being silently dropped, though it makes additive evolution harder.

If the API **opens schemas**, it can ignore unknown fields or retain extensions in designated places. However, **it must not ignore fields affecting side effects when consumers think they were processed**. For instance, ignoring `"sendEmail": false` and still sending an email is a dangerous semantic bug.

Best practices:

- Use allowlists for fields controlling business logic/security.
- Distinguish **unknown extensions** from **known-but-deprecated** fields.
- Never equate "JSON parser ignored it" with "server guarantees compatibility".
- For events, receivers can ignore unknown extensions yet must still validate the envelope and action-driving fields.

### 14.3. Mismatches between OpenAPI and runtime are contract bugs

If schema v1 specifies `note maxLength=500` yet the new server suddenly rejects notes over 100 characters, the contract **was tightened at runtime** even though OpenAPI did not change. An API diff comparing only OpenAPI files misses this.

You need contract tests sending **valid v1 boundary values** to the running provider, not just validating documents. Similarly, if the server returns an object in a field documented as a number, response validation must catch it.

## 15. Compatibility classification matrix for reviewing changes

For a v1 API serving old clients:

| Change | Request compatibility | Response compatibility | Notes |
| --- | --- | --- | --- |
| Add **optional** field to request schema; server still accepts old input | Usually fine | Not directly applicable | Does not force old clients to send immediately |
| Add **required** field to request | **Breaking** | Not applicable | Old requests lack the field |
| Drop required constraint from request schema | Can widen input if server keeps semantics | Not applicable | Dropping validation differs from dropping **behavior** of the field |
| Drop active request field; server rejects it | **Breaking** | Not applicable | Old clients keep sending it |
| Drop request field while server ignores it | May pass syntax | Not applicable | Can break side effects |
| Rename request field and accept only new name | **Breaking** | Not applicable | Needs alias/adapter or v2 |
| Change request type | **Usually breaking** | Not applicable | Needs semantic-preserving converter |
| Tighten request min/max/pattern/enum | **Breaking** if rejecting old values | Not applicable | Must measure real traffic values |
| Loosen request min/max/enum | Usually compatible with old clients | Not applicable | New clients must not send to old servers yet |
| Add optional field to response | Not applicable | **Conditional** | Strict parsers/closed schemas may reject |
| Add required field to response | Not applicable | Conditional | Output adds field; old clients may not know it |
| Remove required response field | Not applicable | **Breaking** | Old clients were promised it |
| Remove optional response field | Not applicable | May be structurally valid | Still must check real consumers |
| Rename response field | Not applicable | **Usually breaking** | Must retain old field or use v2 |
| Change response field type | Not applicable | **Usually breaking** | Do not emit union to old parsers |
| Narrow response value set | Not applicable | May be structurally valid | Check semantics and workflows |
| Widen response value/enum set | Not applicable | Can be breaking | Consumers need safe fallbacks |
| Change field meaning while keeping type | Can be breaking | Can be breaking | Hard for schema diffs to catch |

**A single change can span multiple rows.** For example, changing `totalAmount` to `total.amount` simultaneously **renames, retypes, restructures, and changes representation precision**.

## 16. CI and consumer-driven contract tests

### 16.1. Four complementary verification layers

| Layer | How it checks | What it cannot prove alone |
| --- | --- | --- |
| **Schema diff** | Compares old/new `OpenAPI` and classifies changes | Business semantics, actual runtime |
| **Provider contract tests** | Sends boundary requests, validates real responses | Which fields specific clients read |
| **Consumer-driven contracts** | Consumers describe needed contract slices; provider verifies | Every consumer is known or always up to date |
| **End-to-end migration tests** | Runs old/new SDKs, old/new data, tests mixed versions | Unrepresented environments/load behavior |

### 16.2. What must a v1 → v2 test suite prove?

For a supported v1 SDK:

- Still sends v1 requests without new fields.
- Provider still returns `customerName` as **string** and `totalAmount` as **integer VND**.
- `note=null`/missing follows **exact v1 rules**.
- Supported `status` values preserve their semantics.
- Error responses keep stable `status/type/code` or aliases/migration paths.
- Data suffers no precision loss or cross-tenant leakage.

For SDK v2:

- Sends `customer.displayName` and `total.amount` per schema.
- Does not expect v1-only fields absent in v2.
- Invalid amount values receive **stable** validation errors.
- On shared business references, dedup/idempotency is not broken by having two versions.
- Domain outcomes after v1/v2 mapping are **equivalent** across values representable in both versions.

### 16.3. Business equivalence testing

For example, the same order in two shapes:

```text
v1: totalAmount=299000, currency=VND
v2: total.amount="299000.00", currency=VND
expected canonical amount = 299000 VND
```

Tests do not just compare two JSON strings; they check **canonical amounts, order IDs, business actions, serializer output**, and error cases.

Do not test `v2 amount="299000.50"` and "expect v1 to return 299001" unless a rounding policy is published. A migration may **reject** values unrepresentable in the old model.

### 16.4. Test beyond "clean" examples

Inputs to include:

- Missing fields, `null`, empty string, whitespace-only.
- Vietnamese Unicode, emojis, diacritics, escaping.
- Large numbers at safe-integer boundaries and decimal precision edges.
- Unknown enums, misspelled field names.
- Lengths right at min/max, just below/above bounds.
- Different timezones/offsets representing the same instant.
- Both aliases present with matching values, and with differing values.
- Clients enforcing strict unknown fields and tolerant readers.
- Unauthorized tenants, guessable IDs, old consumers behind proxies/caches.

## 17. Safe rollout: telemetry, canary, and rollback

### 17.1. Before deploy

1. Record **supported contract versions** and dependent parties.
2. Add schema diff/consumer contracts/behavior tests in CI.
3. Ensure storage handles both old/new payloads and historical data.
4. Have a schema/routing rollback plan **that does not lose v2-written data**.
5. Prepare docs, migration examples, and owners for key consumers.

### 17.2. During canary

Controlled rollout and monitoring:

- `400`/`409`/`422` rates by version, operation, and **error code**.
- Remaining v1 request fields sent, tracked by **count/shape** without logging sensitive full payloads.
- Old→new mapping failure rates or round-trip mismatches.
- Client SDK versions where reliable metadata exists; note self-reported SDK headers never replace auth.
- Traffic share on `/v1`/`/v2` and remaining jobs/events on old schemas.
- Serialization performance, response sizes, and query latencies when temporarily emitting both fields.
- Cache/ETag bugs when serving multiple representations.

**Never use raw PII, access tokens, or order bodies as metric labels.** Use operation IDs, versions, codes, authorized caller groups, and aggregate counters.

### 17.3. When breaking impact is detected

- **Halt canary expansion** or roll back to a compatible schema/serializer.
- Do not delete/migrate v2-written data in a way that crashes old readers after rollback.
- Use temporary adapters to restore old fields with accurate semantics when possible.
- Notify affected consumers with specific error codes/symptoms.
- Add regression tests so the bug does not recur.

A rollback is not always just redeploying the old binary. If old code can no longer read newly written data, you need **forward/backward-compatible storage migrations** or a tested recovery path.

## 18. Security, permissions, and legitimate reasons for breaking contracts

### 18.1. Removing a sensitive field can be mandatory

If the provider discovers `customerName` is returned to unauthorized callers, keeping it to stay "non-breaking" perpetuates a data leak. Fix object/field-level authorization, trim returned data, notify affected customers, and assess impact.

**Never treat compatibility as an excuse to continue exposing unauthorized data.** Still, **label it explicitly as an impactful change** and plan workflow recovery with proper permissions.

### 18.2. Tightening validation for security

An API that previously accepted arbitrary URLs now accepts only HTTPS URLs from approved origins. That is **intentional input tightening** to prevent SSRF. Blocking an old request may be **the right security behavior**, yet legitimate partners using old URLs still need a migration path or dedicated connector.

Similarly, tightening string lengths, nesting depth, max items, or disabling unknown executable fields may be necessary against DoS/injection. You must:

- Separate unsafe values from valid cases needing support.
- Publish `400`/`413`/`422` errors per policy with stable codes.
- Avoid returning sensitive internal details in error details.
- Test old clients to avoid breaking more than necessary.

### 18.3. Aliases and dual representations increase attack surface

Accepting both `customerName` and `customer.displayName` can create **parameter pollution** if the two conflict. This requires explicit conflict rules so authz never reads the old name while business logic reads the new name.

When two amount representations exist, avoid validating `totalAmount` while executing transactions on unvalidated `total.amount`; when two tenant fields exist, **trust only the authenticated tenant scope**. Migration code can harbor security bugs even when the new schema looks clean.

## 19. Commonly overlooked design decisions

### 19.1. Is adding a new response field truly non-breaking?

For consumers ignoring unknown fields under open schemas, adding an optional field usually fits. However, if clients use strict deserializers, hash entire bodies, cache raw responses, or verify content signatures, changing the representation can break integrations. **Call it non-breaking only after verifying tolerance clauses or specific consumers.**

### 19.2. Field names changed yet ID/ETag did not?

If a `GET` response changes shape, ETag/cache keys must reflect the representation/version semantically. Never serve cached v1 JSON to a v2 request just because the resource ID matches. With `Accept`-based versioning, caches may need `Vary: Accept`; with URL versioning, distinct URIs help separate representations, though permissions must still be checked.

### 19.3. Old event schemas in queues

When a new consumer deploys, queues still hold days-old v1 messages. If the new consumer reads only v2, it will fail on older messages. Keep v1 deserializers/adapters until queues, DLQs, and replay windows drain, or migrate messages idempotently.

### 19.4. Request field types change while stored idempotency fingerprints hold old versions

A client sends `POST /v1/orders` with key `K` and times out. While retrying, it upgrades its SDK and sends `POST /v2/orders` with the same business data in a different shape. If fingerprints hash raw JSON, the server sees a mismatch; if scoped by route, it may create a second order/job.

A safe contract can require **retrying with the original version/key/payload** until an outcome is reached, then upgrading. If the provider supports cross-version retries, it must have a **canonical fingerprint and operation identity** with clear versioning, uniqueness, and reconciliation; do not assume it works automatically.

### 19.5. Is tightening a schema pattern always just a bug fix?

If the old contract published `^[A-Z0-9-]+$` yet runtime accepted lowercase, aligning runtime with the spec matches **the documentation**. However, clients may already depend on the lax behavior. The provider should notify, measure real requests, roll out warnings or a grace period when safe, and ensure errors do not cause silent data loss.

### 19.6. Is adding `required` in responses safer than in requests?

A provider that had an optional response field and now always populates a non-null value **narrows the allowed response set** and stays structurally compatible. Yet adding a field **absent from closed schema v1** and marking it required in a new schema can break strict clients. Evaluate real data and consumers rather than classifying by the word `required` alone.

## 20. Contract test matrix when fields change

Test in an authorized environment with **pinned v1 and v2 schemas, representative SDKs or contract fixtures, boundary data, and verification of actual side effects**. The IDs below are an illustrative lesson set, not an already-executed automated test framework.

| ID | Scenario | Expectation |
| --- | --- | --- |
| EVOL-01 | Client v1 sends v1 request without new fields | Supported v1 endpoint accepts valid v1 request |
| EVOL-02 | v1 response after server deploys v2 | Retains `customerName` string and `totalAmount` integer per v1 schema |
| EVOL-03 | Provider drops required `customerName` directly on v1 | Contract test detects breaking change |
| EVOL-04 | Provider drops optional response `note` | Schema may allow it; consumer-driven test still checks actual meaning |
| EVOL-05 | Closed-schema v1 response receives added `customer` | Strict deserializer/schema test catches disallowed field |
| EVOL-06 | Open-schema v1 response receives new optional field | Tolerant consumer handles it without breaking per policy |
| EVOL-07 | Client v1 sends `note` that previously had effect | Server does not silently ignore and lose delivery instructions |
| EVOL-08 | New server accepts only `customer` while v1 sends `customerName` | Test detects previously valid requests getting rejected |
| EVOL-09 | Alias phase receives only `customerName` | Adapter builds correct canonical value |
| EVOL-10 | Alias phase receives only `customer.displayName` | Adapter builds identical canonical value per semantics |
| EVOL-11 | Request contains both aliases with equal values | Accepted or rejected consistently per policy, no unstable mapping |
| EVOL-12 | Request contains both aliases with different values | Returns `CONFLICTING_CUSTOMER_FIELDS`, commits no side effects |
| EVOL-13 | `totalAmount` changes from number to object on v1 | Contract test catches type mismatch |
| EVOL-14 | v2 uses `total.amount` decimal string | SDK v2 parses without precision loss |
| EVOL-15 | VND v2 amount `"299000.00"` | Canonical value equals 299000 đồng if accepted by policy |
| EVOL-16 | VND v2 amount `"299000.50"` | Rejected per illustrative v2 policy; no silent rounding |
| EVOL-17 | v1 amount exceeds client's `Number.MAX_SAFE_INTEGER` | Not coerced with precision loss and accepted |
| EVOL-18 | External ID `"001042"` | Not turned into number `1042` |
| EVOL-19 | Timestamp instants with different offsets | Converts to same instant; does not alter calendar date out of semantics |
| EVOL-20 | Client v1 sends empty `note` when old minLength=0 | While v1 is supported, v2's minLength=10 is not applied to v1 |
| EVOL-21 | Client v1 sends 500 chars when v1 maxLength=500 | Valid boundary continues to be accepted |
| EVOL-22 | Client v2 sends 501 chars when maxLength=500 | v2 validation rejects clearly |
| EVOL-23 | Request v1 omits optional `note` | Server handles per v1, does not suddenly require it |
| EVOL-24 | Request v1 has `note: null` | Distinguishes null from missing/empty per v1 |
| EVOL-25 | Response v1 required nullable `note` | Absent field not treated as `null` when schema requires presence |
| EVOL-26 | Tighten request enum removing `draft` | Review flags that old requests may be rejected |
| EVOL-27 | Add response enum `on_hold` | Old consumers have safe fallback or separate version rollout |
| EVOL-28 | Edit `title` of Problem Details error | Clients do not parse Vietnamese message for business branching |
| EVOL-29 | Change error `code` `ORDER_ALREADY_CONFIRMED` | Contract test flags breaking if clients depend on it |
| EVOL-30 | Change HTTP `409` to `200` with error object | Contract test catches altered status semantics |
| EVOL-31 | JSON Schema `default` present yet runtime does not insert | Tests verify explicit default behavior rather than inferring from schema |
| EVOL-32 | Server v1 and v2 both process same `externalOrderId` | Business uniqueness/idempotency prevents duplicates in domain |
| EVOL-33 | Retry after timeout on `POST /v1/orders` | Keeps version/key/payload, does not create second order |
| EVOL-34 | Client switches v1→v2 mid-logical retry | Clear policy on fingerprints and business reconciliation |
| EVOL-35 | Event v1 still in message queue when new consumer deploys | New consumer still reads v1 or has adapter/migration |
| EVOL-36 | Dual-publish v1/v2 events for same business event | Dedup/event identity prevents double processing |
| EVOL-37 | SDK v1 hits new canary server | Same request/response semantics as published v1 |
| EVOL-38 | SDK v2 hits old server during rolling deploy | Does not send new shape to unsupported server; routing/rollout protects |
| EVOL-39 | API v1 response changes yet ETag/cache validator does not | Tests catch stale/wrong cached variant |
| EVOL-40 | Versioning via `Accept` | `Vary: Accept` and representation caching work properly |
| EVOL-41 | Response gains PII when expanding customer object | Field-level authz and caches do not leak out of scope |
| EVOL-42 | Request v2 sends conflicting amount fields via alias | Canonical mapping rejects conflict, does not "pick one randomly" |
| EVOL-43 | Runtime tightens maxLength while OpenAPI v1 unchanged | Provider contract test on boundary inputs catches it |
| EVOL-44 | v2 adapter reads old data lacking customer metadata | Builds proper fallback or published error state |
| EVOL-45 | Schema migration rollback after writing v2 data | Rollback code can still read/recover per plan |
| EVOL-46 | Consumer sends unknown field affecting business logic | Does not accept and silently ignore important intent |
| EVOL-47 | Remove sensitive field for security | Authorization and migration notice handled; leak not kept |
| EVOL-48 | Add `required` on v2 request | Enforced only on v2; v1 still accepts supported v1 shapes |
| EVOL-49 | Read old record via v2 endpoint | Converter preserves numbers, null semantics, and units |
| EVOL-50 | Write v2 record then read via supported v1 endpoint | Returns valid v1 representation or published representation-limit error |
| EVOL-51 | Change JSON number to string in event response | Event consumer contract catches mismatch |
| EVOL-52 | Change order code pattern including historical data | Backfill/compat tests ensure old records are not dropped |
| EVOL-53 | Provider adds field returned only to admin role | Non-admins never see sensitive field, even via cache |
| EVOL-54 | After deprecating field, v1 traffic drops yet client unconfirmed | Never equate "zero traffic = nobody reads field"; owner acceptance required |
| EVOL-55 | Retire v1 after support window | Executed only per published plan/milestones and exception policy |

### 20.1. Given–When–Then: behavior must be observed, not just compiled

```text
AC-EVOL-01: Dropping required response field is breaking
Given SDK v1 requires customerName per OrderResponseV1
When  provider tries returning v1 response without customerName
Then  provider contract test or consumer contract test fails
And   rollout under the same v1 version is blocked

AC-EVOL-02: Rename across versions preserves old clients
Given v1 returns customerName and v2 returns customer.displayName
When  both clients call their respective versions for the same order
Then  each client receives the promised shape
And   both fields represent the same source meaning when mappable
And   neither client must parse fields outside its version

AC-EVOL-03: Type changes yet money loses no precision
Given v1 represents 299000 whole VND as an integer
And   v2 represents amount="299000.00" currency=VND
When  adapters convert both requests through canonical domain model
Then  business amounts match
And   no floating-point rounding occurs
And   v2 values unrepresentable in v1 are handled per policy

AC-EVOL-04: Input tightening does not break v1
Given v1 publishes optional note with maxLength=500
When  client v1 sends a 200-character note
And   validator v2 has stricter constraints
Then  v1 route still processes per v1 during the support window
And   does not fail by accidentally picking v2 rules

AC-EVOL-05: Conflicting aliases must be detected
Given migration request has customerName="Nguyễn An"
And   customer.displayName="Nguyễn Bình"
When  provider normalizes input
Then  request is rejected with code CONFLICTING_CUSTOMER_FIELDS
And   no new order is committed

AC-EVOL-06: Versioning does not duplicate transactions
Given an order committed when client called POST v1
And   the response was lost on the network
When  client retries logical attempt per idempotency policy
Then  result points to the already created order
And   no second order side effect occurs
And   switching versions follows published cross-version policy

AC-EVOL-07: Mixed-version rollout
Given client v1 and v2 both operate during migration
When  provider deploys a new canary
Then  v1 requests/responses keep complying with v1 contract
And   v2 requests/responses comply with v2 contract
And   system does not mix schemas/caches/tenant permissions across groups

AC-EVOL-08: Controlled retirement
Given old field is deprecated and end-of-support date is published
And   consumer inventory and migration tests have been reviewed
When  provider ends support window for field/v1
Then  new behavior matches published version contract
And   rollback, audit, historical data, and remaining consumers are addressed
```

During evaluation, inspect **actual schemas, request/response bodies, persisted data, error codes, committed transactions, cache behavior, and tenant permissions**. A test checking only `HTTP 200` or successful `JSON.parse` **cannot detect wrong semantics or silent data loss**.

## 21. Case exercises and solutions

### Scenario A — "Drop required field because new frontend doesn't use it"

Backend drops `customerName` from `GET /v1/orders/{id}` because the new screen only displays the order ID.

**Solution:** The new frontend does not represent all consumers. If `customerName` is required in v1, deleting it is breaking. Keep the v1 representation or create v2, check consumer inventories/contracts, and publish migration notices before v1 support ends.

### Scenario B — "Rename directly and mark deprecated"

The team renames `customerName` to `customer.displayName` in the response and marks `customerName deprecated` in OpenAPI.

**Solution:** A deprecated marker does not bring back a missing field. You must **keep the old field during the support window** or serve two versions/profiles; the new field must preserve accurate meaning. Test old SDKs, not just swagger docs.

### Scenario C — "Same concept, two aliases with different values"

Client sends `customerName="An"` and `customer.displayName="Bình"` during migration.

**Solution:** Do not silently pick one alias because two layers might read different values. Under this lesson's policy, reject with `CONFLICTING_CUSTOMER_FIELDS`; log the error code without logging PII; do not persist the order.

### Scenario D — "Number to string to preserve precision"

The API wants to change amount from `299000` to `"299000.00"` on the same endpoint.

**Solution:** Sound technical rationale, yet changing JSON type is still breaking. Add a new field/version with clear decimal semantics, convert in adapters without rounding, and test boundary values. Never rely on some JavaScript clients auto-coercing strings to numbers.

### Scenario E — "Optional field now becomes required"

Old partners do not send `note`. The provider decides every order must have a note of at least 10 characters.

**Solution:** This tightens requests, excluding previously valid v1 requests. If the new rule is needed, apply it in v2 with migration, define real business fallbacks/defaults; do not fabricate dummy notes if that alters buyer intent.

### Scenario F — "Strict client crashes on seeing new field"

Provider adds `customer` alongside `customerName` and calls it additive non-breaking, yet an old SDK rejects unknown fields.

**Solution:** Check whether the old schema has closed objects/strict parsers. Keep the v1 response unchanged, serve v2 separately, or update the SDK after agreement. Never assume every additive output change is safe.

### Scenario G — "New enum while old servers still run"

Client v2 starts sending `status="on_hold"` while half of the server fleet still accepts only `created/confirmed/cancelled`.

**Solution:** Wrong deployment order. Server fleet must support the new input before new clients send it, or use version-aware routing. On responses, old clients need fallbacks if the contract permits enum expansion; never default unknown to confirmed.

### Scenario H — "New default yet only JSON Schema has default"

OpenAPI adds `default: "VND"` for currency and deletes old validation, thinking the server auto-fills VND when missing.

**Solution:** JSON Schema `default` does not force validators to auto-fill. Explicit runtime implementation is needed; test requests missing currency and verify the stored currency. If default semantics changed, review breaking impact.

### Scenario I — "Changing timestamp from seconds to milliseconds"

Response stays a JSON number, yet `orderedAt` switches from epoch seconds to epoch milliseconds.

**Solution:** Type is unchanged yet **unit changed**, a semantic breaking change. Create a new field (e.g., `orderedAtEpochMs`) or version, document timezone/unit/precision, and test fixed values across both representations.

### Scenario J — "Drop enum value because no longer newly created"

Provider stops creating `draft` orders and deletes `draft` from the schema, yet the database holds millions of old draft orders.

**Solution:** Distinguish **new writes** from **historical reads**. New writes may tighten in a new version, while GET responses may still need to represent historical drafts. Never erase old data or misclassify states just to satisfy a new schema.

### Scenario K — "Green OpenAPI diff yet clients still break"

Dev team keeps property name/type unchanged, only switching `totalAmount` from VND to thousands of VND.

**Solution:** Schema diff misses semantic breaks. You need domain examples/invariants, consumer contracts, value reconciliation tests, and versioning reviews. Same name and type do not prove same meaning.

### Scenario L — "Using v1 field to perpetuate a data leak"

An old response field containing customer names is still returned to a role no longer permitted to view it.

**Solution:** Prioritize fixing field-level authorization and privacy risk; that may be an intentional breaking change. Announce/assess impact and provide an authorized alternative representation instead of keeping a vulnerability to preserve the schema.

### Scenario M — "Two events for the same business occurrence, one v1 and one v2"

Receiver gets two `order.confirmed` webhooks for the same `orderId` and triggers shipment twice.

**Solution:** Dual-publishing requires clear event identity/dedup scope or per-version consumer channels. Enforce business idempotency rather than treating each event version as a separate transaction.

### Scenario N — "No v1 traffic so delete immediately"

Dashboard shows `/v1/orders` had zero requests for three days; team plans to remove the endpoint.

**Solution:** Offline clients, monthly batches, webhook retries, or infrequent partners may not have appeared yet. You need inventories, SLA-appropriate windows, notices, consumer confirmation, and exception policies. Traffic is a signal, not absolute proof.

## 22. Breaking/non-breaking change review checklist

1. **Direction:** is the change in request, response, event, or callback?
2. **Ownership:** which producer/consumer emits the data and who parses it?
3. **Old contract:** which schema, HTTP status, error codes, nullability, and semantics were published?
4. **Required/optional:** must the field be present, or merely nullable?
5. **Field removal:** do consumers use the field; is there an adapter or legacy version support?
6. **Renaming:** do old and new paths share the exact meaning; how long is the alias needed?
7. **Alias conflict:** if both values appear and conflict, how is it handled?
8. **Type changes:** do numeric/string/object/array changes, decimal precision, IDs, and timezones preserve meaning?
9. **Tightening constraints:** do min/max/length/pattern/enum/required reject previously valid requests?
10. **Output constraints:** does narrowing/widening the output set alter consumer workflows?
11. **Unknown fields:** closed schema/strict parser or tolerant reader—has it been verified?
12. **Enum fallback:** do consumers handle new unknown values safely?
13. **Defaults:** does real runtime apply defaults, or are they only schema annotations?
14. **OpenAPI/runtime:** do schema and validation code match on boundary data?
15. **Version boundary:** are v1/v2 selected via path, header, or media type, and cached under the right profile?
16. **Schema migration:** do database, backfill, and rollback read both old and new shapes?
17. **Source of truth:** are dual fields/dual writes consistent and checked for drift?
18. **Idempotency:** do retries, business IDs, and operation scopes prevent duplicates across versions?
19. **Events:** do queues/webhooks/DLQs/historical messages still support old schemas?
20. **Security:** are field-level authz, PII, request validation, and alias confusion checked?
21. **Error contract:** are Problem Details status/type/code/headers stable or migrated?
22. **Consumer inventory:** who still uses v1, with what owners and target upgrade dates?
23. **Verification:** have schema diffs, provider tests, consumer-driven tests, and mixed-version e2e run?
24. **Rollout:** are canaries, metrics, deprecation/sunset dates, rollback paths, and contract exit conditions published?
25. **Substantive compatibility:** were business outcomes, historical data, and permissions tested, not just JSON parse success?

## Key takeaways

**Removing, renaming, retyping, and tightening constraints on exchanged data can all break existing API contracts.** On requests, the new server must continue accepting promised legacy inputs; on responses, old consumers must continue receiving data shapes and meanings they can understand. An optional field can still be critical, an "additive" change can break strict parsers, and a field keeping the same type can still change meaning.

Instead of editing schemas and demanding every client upgrade at once, **evaluate each compatibility direction, separate versions/profiles when needed, expand first, migrate with measurement, and contract only when criteria are met**. Use adapters and a canonical domain model to preserve meaning, contract tests to catch both structural and behavioral bugs, and clear deprecation/retention notices for consumers. A well-evolved API is not one that never changes, but one that **changes under control, transparently, and without data loss or unintended duplicate side effects**.
