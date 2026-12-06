# Designing Enums, Unknown Values, and Value-Set Extensibility

## 1. Why Are Enums a Critical Part of an API Contract?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**: providers and consumers must share a consistent understanding of request–response structure, exchanged data, errors, security, reliability, performance, and compatibility. Within that contract, fields representing **status**, **business type**, **reason**, or **tier** are commonly modeled as *enums* — sets of named values with well-defined meanings.

Order example:

~~~json
{
  "id": "ORD-42",
  "status": "confirmed",
  "paymentStatus": "pending",
  "fulfillmentMethod": "delivery"
}
~~~

The strings `confirmed`, `pending`, and `delivery` are not arbitrary prose. They represent **business codes** that clients rely on to render UI, trigger workflow steps, or evaluate conditions.

What happens if one day the server returns:

~~~json
{
  "id": "ORD-42",
  "status": "awaiting_manual_review"
}
~~~

while an older client only knows `draft`, `confirmed`, `shipped`, `cancelled`?

- The client might **crash while parsing** due to an unrecognized enum code.
- The client might default to `confirmed` and **allow an erroneous shipment**.
- The client might display “Unknown”, yet still let users **trigger a forbidden action**.
- Some clients might drop events or overwrite unknown values when sending back updates.

**Enum design therefore goes beyond listing values.** The contract must decide:

1. Is the value set **closed** or **extensible**?
2. What **stable meaning** does each code carry, and may it be renamed?
3. When receiving an **unknown code**, what must the consumer do?
4. How do we distinguish **unknown**, **other**, **absent**, **not applicable**, and **invalid data**?
5. What rollout process keeps old clients safe when the server introduces new codes?

## 2. An Enum Is a Semantic Code, Not Just a Valid String

An enum field comprises at least four elements:

| Component | Example | What Must Be Published |
| --- | --- | --- |
| **Field name** | `status` | Which state does the field describe? |
| **Wire code** | `"confirmed"` | Exact value transmitted over JSON/gRPC |
| **Business meaning** | Order confirmed under system rules | What outcomes are guaranteed? |
| **Consumer behavior** | Render confirmation; permit only valid actions | Handling, display, retries, state transition guards |

Example status set:

| Code | Suggested Meaning | Allowed to Ship? |
| --- | --- | --- |
| `draft` | Order being drafted, not finalized | No |
| `confirmed` | Order confirmed, awaiting next step | Only when other conditions hold |
| `fulfilling` | Preparing items | Depends on policy |
| `shipped` | Handed over to carrier | Do not create duplicate shipments |
| `cancelled` | Order cancelled | No |

This is purely an **illustrative model**, not a mandatory status list for every system.

An enum code **must not silently change meaning**. If `confirmed` previously meant “inventory confirmed” and later means “payment captured”, old clients will misbehave even though JSON schemas and code names remain unchanged. A semantic change can be a worse **breaking change** than a syntactic change.

### 2.1. Enums Differ from Display Text

Never use UI translations as contract codes:

~~~json
{"status":"Đã xác nhận"}
~~~

and then change it to:

~~~json
{"status":"Confirmed"}
~~~

simply because a user switched languages. Instead, keep codes stable:

~~~json
{
  "status": "confirmed",
  "statusLabel": "Confirmed"
}
~~~

`status` is the **stable machine code**, whereas `statusLabel` is **display text** that can change by language, channel, or branding. Clients should never embed `statusLabel` in business logic or store it as an identifier.

## 3. Closed Enums vs. Open/Extensible Enums

### 3.1. Closed Enums

A **closed enum** has a fixed set of values bounded by the contract. Any value outside that set is **invalid** within the published contract version.

Example of a precise, business-stable choice:

~~~json
{
  "sortDirection": "asc"
}
~~~

The contract specifies `sortDirection` accepts only `asc` or `desc`. A request sending `sideways` should be rejected, never silently coerced into another sort direction.

Characteristics:

- Validators can apply `enum` for strict checking.
- Clients can write exhaustive branches assuming **only published values are valid**.
- Adding a new code can break older clients/validators and requires an explicit versioning plan.
- Suitable when the value set constrains an operation tightly and must not change unexpectedly.

### 3.2. Open/Extensible Enums

An **open enum** has values known at publication time, yet **the server may add new codes** under an agreed policy without necessarily making a major endpoint/schema change.

Example `shipmentStatus` field in a response:

~~~json
{
  "shipmentId": "SHP-81",
  "shipmentStatus": "customs_inspection"
}
~~~

An older client unaware of `customs_inspection` still needs to:

- Read the response **without crashing**.
- Preserve the raw value for logging, display, or forwarding if appropriate.
- **Not** infer that an unknown status equals `delivered`.
- Avoid enabling delivery, refund, or completion actions based on guesswork.
- Be updatable later to recognize the new code.

Characteristics:

- **In responses**, clients must tolerate new codes per contract policy.
- Providers must document **known values**, extensibility rules, and fallback expectations for unrecognized values.
- **In requests**, the server still validates input and accepts only codes whose semantics it supports; an open response does not mean requests may send arbitrary strings.

### 3.3. Decision Table

| Criterion | Closed Enum | Open Enum |
| --- | --- | --- |
| Code set | Exhaustively defined for contract version | Documented codes, extensible over time |
| New code in response | May be treated as a current contract violation | Client needs an **unknown-handling branch** |
| Arbitrary code in request | Usually rejected | Still validated; “open” does not mean unconstrained input |
| JSON Schema | Can use strict `enum` | Can use `type: string` and document known values |
| Risk | Adding codes causes breaking changes | Clients implement unsafe fallback behavior |
| Common cases | Strictly bounded operation options | Partner statuses, event types, fulfillment methods evolving over time |

**Neither choice is universally right.** One field may require a closed enum for a **request command**, while another needs an open enum for a **response reflecting evolving real-world states**.

## 4. Distinguishing `unknown`, `OTHER`, `null`, Missing, and Invalid

The word “unknown” often hides several distinct situations. Collapsing them into one code obscures the contract and loses information.

| Data Form | Possible Meaning | Example |
| --- | --- | --- |
| **Unrecognized value** | A specific code exists, yet **the current consumer version does not recognize it** | Server sends `customs_inspection`; old client does not recognize it |
| **UNKNOWN/UNSPECIFIED** | Provider publishes an explicit “undetermined/unspecified” state within its domain | `"status":"unknown"` per convention |
| **OTHER** | Value belongs to an “other” bucket outside listed categories | `"reason":"other"` with description if needed |
| **null** | Field is present with `null` value per schema | `"assignedCarrier":null` |
| **Missing** | Field is absent from the object | Key `assignedCarrier` omitted |
| **Invalid/unsupported** | Code or structure violates current processing contract | Request `"sortDirection":"sideways"` |

### 4.1. Unrecognized Value Is a Client Perspective

The value `customs_inspection` may be **completely valid to the new server**. It is simply **unknown to the older client**. Do not replace it with `unknown` and discard the original string if it is still needed for diagnostics or forwarding.

One way to represent this inside the client:

~~~text
rawStatus = "customs_inspection"
parsedStatus = UNRECOGNIZED
displayLabel = "New / unsupported status"
allowSensitiveActions = false
~~~

Here `UNRECOGNIZED` is an **internal parser/client state**, not a code sent by the server.

### 4.2. `UNKNOWN` Is a Business Value If Defined by the Contract

For instance, the system genuinely has not received status from a partner:

~~~json
{
  "shipmentId": "SHP-81",
  "shipmentStatus": "unknown",
  "lastSyncedAt": "2026-11-27T08:00:00Z"
}
~~~

If `unknown` is a published code, it means **the provider does not currently know the status**; this differs from the server returning a brand-new code the client does not yet support.

Do not coerce every unfamiliar code into `unknown`, because doing so hides contract evolution and loses analytical detail.

### 4.3. `OTHER` Is an Intentional Classification Branch

Example rejection reason:

~~~json
{
  "rejectionReason": "other",
  "rejectionDescription": "Source document could not be verified"
}
~~~

`other` makes sense when a user or workflow **intentionally chooses “other reason”**. It is not a catch-all label to mask unrecognized values or typos. When using `OTHER`, specify **when a supplemental description field must be provided**.

### 4.4. `null` and Missing Have Separate Meanings

Two payloads:

~~~json
{"assignedCarrier":null}
~~~

~~~json
{}
~~~

can mean different things:

- `null`: field provided, no carrier currently assigned.
- Absent: API omitted carrier info from the current representation, e.g., due to permissions, projection mode, or version.

These are **business conventions to publish**, not things JSON infers automatically. **Required** and **nullable** also differ: a field in `required` can still hold `null` if the schema allows it.

## 5. Naming and Encoding Enums for Longevity

### 5.1. Choose Wire Values Built to Last

For JSON APIs, many teams prefer **string codes**:

~~~json
{"status":"awaiting_payment"}
~~~

Advantages: human-readable, easy to search in logs, no numeric lookup tables needed. Still, specify:

- Casing and separator style: `snake_case`, `kebab-case`, or `UPPER_SNAKE_CASE`.
- Case sensitivity: are `confirmed` and `CONFIRMED` the same code?
- Are renames or aliases permitted?
- Codes should carry stable business meaning and avoid transient UI phrasing.
- When retiring a code, can the server still read historical records?

**Never use display labels as wire values.** Language translations or marketing copy updates must never change client integration semantics.

### 5.2. Should Integers Be Used?

Example:

~~~json
{"status":3}
~~~

Integers suit some binary protocols or legacy systems, yet in JSON APIs they obscure meaning without a lookup table and break easily when developers **insert a value and shift numbering**.

If integers are used, **each number is a permanently assigned code**, not a mutable array index. Never reassign `3` from “confirmed” to “cancelled”.

### 5.3. Avoid Combining Multiple Dimensions into One Code

For example, avoid combining:

~~~json
{
  "status": "paid_shipped_customer_notified"
}
~~~

If payment, shipping, and notification evolve independently, separate them into dedicated fields:

~~~json
{
  "paymentStatus": "captured",
  "shipmentStatus": "in_transit",
  "notificationStatus": "sent"
}
~~~

Never construct an enum as a **Cartesian product** of independent dimensions, as code counts explode and create nonsensical combinations.

## 6. Designing Closed Enums in JSON Schema

For a field accepting only a fixed set, JSON Schema `enum` can be used:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["sortDirection"],
  "properties": {
    "sortDirection": {
      "type": "string",
      "enum": ["asc", "desc"]
    }
  },
  "additionalProperties": false
}
~~~

Requests:

~~~json
{"sortDirection":"asc"}
~~~

~~~json
{"sortDirection":"sideways"}
~~~

are **valid** and **invalid** respectively against this schema.

A server receiving an unsupported request code can return a structured validation error:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-enum",
  "title": "Invalid enum value",
  "status": 422,
  "errors": [
    {
      "path": "/sortDirection",
      "code": "UNSUPPORTED_VALUE",
      "allowedValues": ["asc", "desc"]
    }
  ]
}
~~~

`errors` and `allowedValues` in the example are **API extension fields**, not mandatory Problem Details fields. In security-sensitive domains, avoid disclosing internal codes or unnecessary details in errors.

**Do not silently default an invalid request value to `asc` or `desc`**, as the client may receive unintended results without realizing its request was wrong.

## 7. Expressing Open Enums in JSON Schema/OpenAPI

A schema using:

~~~json
{
  "type": "string",
  "enum": ["pending", "processing", "completed"]
}
~~~

**strictly bounds** the valid value set at schema level. If the server returns `needs_manual_review`, that response **fails validation against this schema**, even if the app can parse strings.

If the contract means “these three codes are currently known, and others may be added”, describe it differently.

### 7.1. Expressing an Open Field at the Wire Level

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["status"],
  "properties": {
    "status": {
      "type": "string",
      "minLength": 1,
      "description": "Extensible code. Known values: pending, processing, completed. Consumers must handle new string values safely."
    }
  }
}
~~~

This schema allows any **non-empty string**, documenting known codes in `description`. Consequently:

- Validators do not reject new codes solely because they are not yet documented.
- The issuer needs **code governance rules** to avoid ad-hoc unapproved codes.
- Clients may generate `string` or enum types depending on tooling and contracts; do not assume codegen automatically creates safe unknown branches.
- Schema validation cannot express the full business semantics of each code.

### 7.2. Understand OpenAPI Extensions Properly

Some ecosystems use extensions like `x-extensible-enum` to list known values without strictly closing the schema. This is a **vendor extension**, not a standard keyword understood by every OpenAPI/JSON Schema validator.

Illustrative example:

~~~yaml
type: string
description: >
  Extensible status code.
  Clients must handle unknown codes under safe policies.
x-extensible-enum:
  - pending
  - processing
  - completed
~~~

If a client generator ignores the extension, generated code may differ from expectations. Verify actual generator/runtime behavior and add **contract tests** rather than relying on the extension name.

### 7.3. Combining Known-Value Lists with Open Types

In JSON Schema, you can specify a general string type and provide examples, documentation, or annotations for **known values**. Avoid using `anyOf` with one `enum` branch and one `type: string` branch merely to “extend” it: that union is effectively equivalent to allowing any string, creating the illusion that validators still constrain known values.

**Version note:** OpenAPI 3.1 aligns closely with JSON Schema 2020-12; OpenAPI 3.0 differs in dialect and nullability syntax. Choose syntax matching the **specification version in use** rather than copying arbitrarily.

## 8. Designing Clients Resilient to New Enum Values

A resilient client separates **received value**, **recognized value**, and **business decision**. Do not deserialize directly from a string into a closed enum where the parser throws an exception on any unfamiliar code in a response published as extensible.

### 8.1. Parsing Pattern with an Unknown Branch

~~~text
function parseShipmentStatus(raw):
    switch raw:
        case "created":
            return {kind: KNOWN, value: CREATED, raw: raw}
        case "in_transit":
            return {kind: KNOWN, value: IN_TRANSIT, raw: raw}
        case "delivered":
            return {kind: KNOWN, value: DELIVERED, raw: raw}
        case "cancelled":
            return {kind: KNOWN, value: CANCELLED, raw: raw}
        default:
            return {kind: UNRECOGNIZED, raw: raw}
~~~

This is **pseudocode**, not a specific SDK. When the client detects `UNRECOGNIZED`:

1. **Do not crash** the entire screen or pipeline simply because a new code appeared.
2. **Do not map it to a known state** unless a published transition rule exists.
3. Preserve `raw` for logs/tracing and safe display if appropriate.
4. Provide UI or safe behavior reflecting **uncertain action eligibility**.
5. Emit metrics/alerts so teams know when the API emits codes the client does not yet support.

### 8.2. No Single Fallback Fits All Fields

| Data Category | Acceptable Fallback | What Not to Do |
| --- | --- | --- |
| Delivery label on a view screen | Show “Unsupported status” and let user view ID | Display “Delivered” by default |
| Account unlock decision | Do not grant access; require explicit status/checks | Treat new code as “allowed” |
| Payment status | Show undetermined; query authoritative confirmation | Auto-confirm payment collected |
| Reconciliation event type | Route to monitored unknown handler and retain trail | Silently ignore and mark sync complete |
| UI filter option | Display other/unsupported if contract allows | Resend arbitrary code as a write command |

**Tolerant reader does not mean “accept and act arbitrarily”.** It means the client ingests new data without breaking completely, while **sensitive decisions rely exclusively on understood states and explicit conditions**.

### 8.3. Fail-Closed vs. Fail-Open Policies

For **permissions, payments, approvals, financial transactions, and safety decisions**, an unrecognized status should usually result in **not executing the action automatically**, requiring verification or manual review.

For **informational display or non-authoritative analytics**, rendering a generic label while preserving raw data can be acceptable.

Never conflate:

- **Unrecognized value** → insufficient information to decide.
- **Confirmed allowed value** → system holds contract evidence to proceed.

Particularly dangerous example:

~~~text
if paymentStatus != "failed":
    shipOrder()
~~~

That expression ships orders even when `paymentStatus` is `pending` or a new code like `manual_review`. Replace it with an **affirmative check for allowed states** and required business guards:

~~~text
if paymentStatus == "captured" and orderIsReadyToShip():
    shipOrder()
else:
    keepForReview()
~~~

## 9. Requests and Responses Need Different Policies

A common design mistake is saying “open enum” without clarifying **open in which direction**.

### 9.1. Responses Can Be Open

A newer server can return `customs_inspection`, and older clients must tolerate it as an **unrecognized code** if the contract promises extensibility.

~~~http
GET /v1/shipments/SHP-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "SHP-81",
  "status": "customs_inspection"
}
~~~

An order-list client can continue showing a generic status badge and disable actions that depend on known states.

### 9.2. Request Commands Still Require a Supported Action Set

For example, an API allowing fulfillment preference updates:

~~~http
POST /v1/orders/ORD-42/fulfillment-preferences HTTP/1.1
Content-Type: application/json

{"method":"teleport"}
~~~

If `teleport` is not a method the server understands, sending a syntactically valid string **does not make it acceptable**. The server must return a contract error rather than silently converting it to `delivery` or creating an invalid transaction.

**Rule:** “Clients can read new enum values from the server” does not mean “the server must execute arbitrary enum values sent by clients.”

### 9.3. Echoing Unknown Values Back Can Also Be Dangerous

Suppose a client reads an object containing a new `status` and sends the entire object back in a PUT. If the client lost the raw string or the v2 server interprets values differently, **corrupted overwrites** can happen.

Recommendations:

- Design **request schemas** containing only fields the client is allowed to edit.
- Prevent clients from directly writing server-managed statuses.
- Use **field-specific PATCH** or dedicated operations for state transitions.
- Use ETag/`If-Match` to prevent stale-data overwrites.
- Preserve raw values if round-tripping is genuinely required without altering semantics.

## 10. Status Enums and Business State Machines

An enum field describes the **current state**, yet **does not by itself define** valid state transitions.

~~~mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed: confirm
    draft --> cancelled: cancel
    confirmed --> fulfilling: allocate
    confirmed --> cancelled: cancel
    fulfilling --> shipped: dispatch
    shipped --> delivered: confirm receipt
~~~

For instance, `status = "confirmed"` does not guarantee a client can simply call `PATCH {"status":"shipped"}`. The server must still verify permissions, inventory, payment, and external system states.

### 10.1. Adding a New State Can Alter Workflows

Suppose the system inserts:

~~~text
confirmed -> awaiting_manual_review -> fulfilling
~~~

An older client only knows `confirmed` and `fulfilling`. If it treats anything else as `fulfilling`, it may trigger fulfillment before review finishes.

Adding an enum value can be:

- **Representation-compatible:** JSON payload is still a string.
- **Codegen-incompatible:** clients using closed enum parsers may crash.
- **Business-incompatible:** older clients' state decision rules become invalid.

**Evaluating enum changes must cover all three layers**, not merely whether JSON still parses.

### 10.2. When to Use One Status vs. Multiple Dimensions?

Do not cram payment, shipping, and review into one huge enum:

~~~json
{"status":"payment_captured_shipping_waiting_review"}
~~~

If three domains have independent lifecycles, separate them:

~~~json
{
  "paymentStatus": "captured",
  "shippingStatus": "not_dispatched",
  "reviewStatus": "pending"
}
~~~

However, separating dimensions does not mean clients may combine values arbitrarily. The server must publish **business invariants** and reject nonsensical combinations.

## 11. Enums in Protobuf/gRPC: Numeric Codes and Defaults

In Protobuf, enums are defined using **constant names and integer numbers**:

~~~proto
syntax = "proto3";

package shipping.v1;

enum ShipmentStatus {
  SHIPMENT_STATUS_UNSPECIFIED = 0;
  SHIPMENT_STATUS_CREATED = 1;
  SHIPMENT_STATUS_IN_TRANSIT = 2;
  SHIPMENT_STATUS_DELIVERED = 3;
  SHIPMENT_STATUS_CANCELLED = 4;
}

message Shipment {
  string id = 1;
  ShipmentStatus status = 2;
}
~~~

### 11.1. Why Is `UNSPECIFIED = 0` Conventionally Used?

In `proto3`, the first enum value must have number **0**. For scalar enum fields without explicit presence tracking, omitting a value can yield a default representation of **0**. Therefore, the convention:

~~~proto
SHIPMENT_STATUS_UNSPECIFIED = 0;
~~~

prevents an unset default from being interpreted as a **successful business state** such as `DELIVERED`.

However, `UNSPECIFIED` is simply a value meaning **not specified** under the contract. If you need to distinguish an **omitted field** from a **field explicitly set to 0**, design explicit presence, such as using `optional` or another structure supported by your Protobuf version and runtime.

### 11.2. Never Arbitrarily Change Enum Numbers

Once published:

~~~proto
SHIPMENT_STATUS_DELIVERED = 3;
~~~

do not reassign `3` to `CANCELLED` or reorder numbers for code neatness. On the wire, older clients will interpret the number under its **old meaning**.

When removing an enum value, consider **`reserved` for both its number and name** to avoid accidental reuse:

~~~proto
enum ShipmentStatus {
  SHIPMENT_STATUS_UNSPECIFIED = 0;
  SHIPMENT_STATUS_CREATED = 1;
  SHIPMENT_STATUS_IN_TRANSIT = 2;
  SHIPMENT_STATUS_DELIVERED = 3;
  reserved 4;
  reserved "SHIPMENT_STATUS_CANCELLED";
}
~~~

This is an **example of evolution after retiring value 4**, not a recommendation to delete a code still used by active clients. `reserved` prevents future redefinition in source files; servers and clients still need a **strategy for historical data**.

### 11.3. Unknown Enum Values in `proto3`

Protobuf defines semantics for **undeclared numeric enum values**. Runtimes may expose or preserve raw numeric values through dedicated APIs. However, how generated code maps an unrecognized number to `UNRECOGNIZED`, a raw integer, or another mechanism **depends on the language and library version**.

Therefore:

- Do not assume every SDK automatically returns an `UNKNOWN` constant when encountering an undeclared number.
- Verify how your actual runtime handles unrecognized numbers during deserialization/serialization.
- Never equate **declared enum value 0** with **an unknown number sent by a newer server**.
- Never use default `0` as a success state when data may be missing.
- Run **contract tests between old clients and new servers**, especially after regenerating Protobuf code.

## 12. Adding Enum Values: A Compatibility Roadmap

Suppose a shipping system currently returns:

~~~json
{"status":"in_transit"}
~~~

and wants to add `customs_inspection`. Do not merely add the code on the server and assume every client understands it.

### 12.1. Controlled Rollout Steps

1. **Define the new code's meaning**: when does an entity enter this state, when does it leave, and is it terminal?
2. **Classify the contract**: is the response enum open or closed? Are clients already required to handle unknown values?
3. **Audit consumers**: check whether SDKs, browsers, batch jobs, external partners, or event pipelines use exhaustive switches.
4. **Update docs/schemas**: add the code to known values or prepare a new API version if closed.
5. **Deploy tolerant consumers first** if possible: add unknown branches, logging, permission guards, and tests.
6. **Roll out server changes carefully**: feature-flag or phase by tenant/consumer group if supported.
7. **Track new-code rates and errors**: parser failures, dropped events, rejected actions, outdated consumers.
8. **Expand rollout after verification** with a rollback plan that does not corrupt business states.

If consumers cannot upgrade beforehand, evaluate a **new API version**, adapters, or backward-compatible mapping **only when safe semantics are preserved**.

### 12.2. Mapping New Values to Old Codes Can Be Dangerous

For example, never automatically map:

~~~text
customs_inspection -> delivered
~~~

because both states carry completely different business consequences.

In some cases, an **agreed abstract category** can be defined:

~~~json
{
  "status": "customs_inspection",
  "statusCategory": "in_progress"
}
~~~

Here, `statusCategory` can be a **more stable enum** helping older clients display an overall state. However:

- `statusCategory` must itself have stable rules and semantics.
- Clients should not rely solely on the category to trigger sensitive actions.
- Even categories still require an unknown-handling strategy if new categories arise.
- Do not introduce a category layer merely to mask detailed states that clients actually need.

### 12.3. Removing an Enum Value Is Also a Contract Change

Before retiring `legacy_approved`, check:

- Do historical records still hold the old value?
- Do older consumers still send that code in requests?
- Can historical events be replayed?
- Have reports, BI, or partners hardcoded it as a constant?
- What are the deprecation window and data retention policy?

Never reuse a retired code for a new meaning simply because it is “no longer commonly used”.

## 13. Enums in Events and Webhooks: Observing New Values Without Losing Data

In request–response APIs, an unfamiliar value usually appears in a JSON response. In **webhooks or event streaming**, a new code can also determine whether a consumer processes an event at all.

Example:

~~~json
{
  "eventId": "EV-118",
  "eventType": "shipment.customs_inspection",
  "occurredAt": "2026-11-27T08:30:00Z",
  "data": {
    "shipmentId": "SHP-81",
    "status": "customs_inspection"
  }
}
~~~

A client knowing only older event types might:

- Log the unknown `eventType`, persist relevant metadata, and emit metrics.
- Skip **an unneeded event type** if the contract permits safe skipping.
- Route to an awaiting-upgrade queue or exception handling mechanism.
- Fetch current state from the API if authorized and verification is required.

**No “ignore all unknown events” rule fits every consumer.** A new event might be irrelevant to an analytics system yet critical for billing or risk control.

### 13.1. Deduplication and Ordering

New enum codes do not replace:

- `eventId` for duplicate-event detection.
- `occurredAt` and trusted time sources for analysis.
- `version`/`sequence` for business ordering where applicable.
- Replay, checkpointing, dead-letter, and reconciliation mechanisms.

For instance, if a consumer receives `shipment.delivered` and then a delayed old `in_transit` status event, comparing enum values alone is insufficient. Define version/sequence rules and late-event handling in the contract.

## 14. New Enum Values Affect Security and Reliability

Enums frequently govern authorization and business decisions:

| Field | Consequence of Poor Unknown Handling | Safe Behavior to Consider |
| --- | --- | --- |
| `authorizationDecision` | Granting access to unauthorized actors | Accept only explicitly verified **allow** decisions |
| `paymentStatus` | Shipping before payment is collected | Proceed only on confirmed payment states |
| `refundStatus` | Double refunding or closing cases prematurely | Query verification, idempotency, and reconciliation |
| `shipmentStatus` | Wrong delivery updates, misleading customer notices | Display unknown, verify before acting |
| `riskLevel` | Bypassing risk controls | Never downgrade unknown codes to `low` |
| `retentionPolicy` | Deleting data prematurely | Never infer “safe to delete” |

### 14.1. Do Not Use Overly Broad Negative Conditions

Dangerous:

~~~text
if status != "blocked":
    allowSensitiveOperation()
~~~

A new code `pending_review` is not `"blocked"`, so it gets permitted wrongly.

Better:

~~~text
if status == "approved":
    allowSensitiveOperation()
else:
    requireExplicitReviewOrDeny()
~~~

This is illustrative pseudocode. In production, authorization decisions also depend on authentication, permissions, and authoritative data; an enum is one input, never sole proof.

### 14.2. Monitoring Contract Changes

Systems should track metrics/logs for:

- Frequency of **unrecognized enum** occurrences by service, field, and consumer version.
- First appearance of new codes per integration (bounding cardinality to protect metrics).
- Requests rejected for **unsupported enum input**.
- Events routed to exception queues or dead-letter queues due to unfamiliar codes.
- Frequency of UI fallback displays and blocked sensitive actions.

Do not write sensitive payload data to logs. For partner-controlled codes, bound string length and character sets before using them in metric labels or observability systems.

## 15. Common Mistakes in Enum Design

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating a response enum as closed when server will add codes | Old clients crash on parse | Publish open enum with unknown handling, or version contract |
| Mapping all unknown values to `success` | Wrong business decisions | Allow actions only for explicitly recognized states |
| Merging unknown, `OTHER`, `null`, and missing | Loss of meaning and diagnostics | Define each state and retain raw code when needed |
| Renaming `confirmed` to `approved` unannounced | Breaks clients storing old constants | Keep codes stable, deprecate and migrate properly |
| Using Vietnamese/English labels as wire values | Translation breaks contracts | Separate stable codes from display labels |
| Changing meaning of an existing code | Silent, hard-to-detect bugs | Treat as breaking change; consider new code/version |
| Using JSON Schema `enum` yet emitting new strings | New server responses fail schema | Choose open schema and documentation rules |
| Assuming every tool understands `x-extensible-enum` | Client generators misbehave | Test actual tooling and run contract tests |
| Adding new value and rolling out server before sensitive clients | Workflows or legacy integrations break | Prepare unknown fallback/compatibility first |
| Using `UNKNOWN = 0` as a default success state in `proto3` | Missing values look like success | Reserve 0 as unspecified; track presence when needed |
| Reordering Protobuf enum numbers for neatness | Old clients misread wire numbers | Keep numbers and meanings stable; `reserved` retired values |
| Sending arbitrary codes in requests expecting server inference | Undefined or wrong operations | Validate and return clear errors per operation |
| Dropping every unknown event type | Misses critical business signals | Choose unknown policy based on consumer type and risk |

## 16. Enum Contract Template for a Status Field

A review-ready enum specification can include:

~~~yaml
field: shipmentStatus
type: string
direction: response
extensibility: open
nullable: false
required: true
wireFormat: lower_snake_case
knownValues:
  created:
    meaning: "Shipment has been created"
  in_transit:
    meaning: "Shipment is currently in transit"
  delivered:
    meaning: "Delivery confirmed per contract"
  cancelled:
    meaning: "Shipment has been cancelled"
unknownValuePolicy:
  parsing: "Accept unknown string; preserve raw value"
  display: "Display unsupported status message"
  actions: "Do not auto-trigger sensitive actions"
  telemetry: "Emit controlled metric/alert"
compatibility:
  addition: "New codes may be added in responses"
  renaming: "Never rename published wire codes"
  removal: "Deprecation and migration plan required"
~~~

This is an **illustrative contract specification sheet**, not an official OpenAPI schema. Fields like `extensibility` and `unknownValuePolicy` must be translated into documentation, validation, and actual client/server logic.

### 16.1. Contract Template for a Closed Request Enum

~~~yaml
field: sortDirection
type: string
direction: request
extensibility: closed
required: false
defaultWhenMissing: asc
allowedValues:
  - asc
  - desc
onUnsupportedValue: "422 with error code UNSUPPORTED_VALUE"
~~~

With `defaultWhenMissing: asc`, note that **absence** defaults to `asc`, whereas an **invalid value** like `sideways` must still be rejected rather than treated like missing.

## 17. Testing Strategy for Enums and Compatibility

Do not test only currently listed codes. A strong test suite intentionally injects **hypothetical new codes** to verify client behavior.

| Scenario | What to Prove |
| --- | --- |
| Response with known enum | Client parses and applies exact semantics |
| Response with unknown enum under open contract | Client does not crash, preserves raw value, uses safe fallback |
| Response with unknown enum in payment/auth decision | Client does not allow action by default |
| Response missing a required field | Parser/validator reports controlled contract failure |
| Response with `null` in non-null field | Not silently coerced to a known value |
| Request with code outside closed enum | Server returns validation error without executing wrongly |
| Server adds new code, old client runs | Contracted flows stay intact; workflow does not break |
| New client sends new code to old server | Server rejects clearly or applies compatibility rules, never guesses |
| Event carries new `eventType` | Consumer applies unknown policy without losing critical events |
| Replaying historical event with deprecated code | Historical data remains readable and reconcilable |
| Protobuf receives undeclared enum number | Runtime does not drop data or misread state per policy |
| Protobuf missing enum field | Default `0` is not mistaken for a success state |
| Enum value with unexpected casing or whitespace | Validation and normalization match contract, never arbitrary |
| Long or special-character unknown code | Logging/metrics/UI handle safely without injection or cardinality blowup |

### Client-Side Contract Test Example

~~~text
given response = {
    "shipmentId": "SHP-81",
    "status": "customs_inspection"
}

when client parses response under old known-values set

then:
    doesNotCrash = true
    parsed.kind = UNRECOGNIZED
    parsed.raw = "customs_inspection"
    markDelivered = false
    allowCapturePayment = false
    unknownMetricIncremented = true
~~~

The point is not the specific code `customs_inspection`, but the **ability to receive any type-valid new value** without crashing the system or making a dangerous decision.

## 18. Case Exercises with Solutions

### Exercise 1 — Delivery UI Encounters a New Code

Client knows `created`, `in_transit`, `delivered`. Server adds `customs_inspection` in responses. How should the client behave if the enum is published as open?

**Hint:** Parse into internal state `UNRECOGNIZED`, preserve the raw code, display a generic status, do not mark as delivered, record a metric, and upgrade the client when needed.

### Exercise 2 — A Required Yet Nullable Enum

JSON Schema has:

~~~json
{
  "type": "object",
  "required": ["decision"],
  "properties": {
    "decision": {
      "type": ["string", "null"],
      "enum": ["allow", "deny", null]
    }
  }
}
~~~

Is `{"decision":null}` valid? Is `{}` valid?

**Hint:** `null` is **valid** because both `type` and `enum` permit it. Omitting `decision` is **invalid** because the field is in `required`. The business contract must explain what `null` means.

### Exercise 3 — “Other” Reason Category

An API for `rejectionReason` has `fraud`, `missing_document`, and `other`. When a consumer receives an unrecognized code `document_expired`, should it automatically convert it to `other`?

**Hint:** Not by default. `other` is a specific business choice; unrecognized codes should be handled separately while retaining raw values. Map only under explicit contract rules where vital meaning is not lost.

### Exercise 4 — Fail-Open Risk

Code:

~~~text
if reviewStatus != "rejected":
    approveTransfer()
~~~

When a new code `pending_manual_review` arrives, what can happen?

**Hint:** Transfers could be wrongly approved. Permit transfers only upon a **verified `approved` state** and satisfied preconditions.

### Exercise 5 — Protobuf Enum Numbers

In a released enum, `DELIVERED = 3`. A developer wants to change it to `DELIVERED = 5` to group codes tidily. Is that safe?

**Hint:** No. Enum numbers are published wire values; changing numbers causes older clients to misinterpret messages. Keep numbers stable, add new codes using unused numbers, and follow deprecation procedures.

### Exercise 6 — Request Using an Open Enum

Response `shipmentStatus` is published as an extensible string. A consumer sends `POST /shipments/.../actions` with `{"action":"teleport"}` arguing “the enum is open so the server must accept it.” Where is this argument wrong?

**Hint:** Response reading contracts and command request contracts govern opposite directions. The server executes only supported actions and must validate incoming codes.

### Exercise 7 — New Server, Old Client

The server wants to add `awaiting_manual_review` to order statuses, while an old client uses an exhaustive switch with no default branch. What must happen before rollout?

**Hint:** Audit consumer contracts, add a safe unknown branch or appropriate adapter/version, re-verify sensitive flows, and then roll out with monitoring. Never just edit the server's enum list.

### Exercise 8 — OpenAPI Extensions

A schema uses `x-extensible-enum`. Can you conclude every validator and codegen will treat it as an open enum?

**Hint:** No; it is a vendor extension. Test the actual toolchain and document open-enum semantics; never rely on an extension alone to guarantee client behavior.

## 19. Enum Design Checklist for Integration APIs

- [ ] Every enum field has **business meaning, wire type, code names, and stable naming conventions**.
- [ ] Whether the enum is **closed or extensible** is decided, specifying **request/response/event direction**.
- [ ] For open response enums, clients have an **unrecognized** branch that does not crash and **preserves raw values** when needed.
- [ ] **Unrecognized**, **UNKNOWN/UNSPECIFIED**, **OTHER**, **null**, **missing**, and **invalid** are clearly distinguished.
- [ ] Sensitive decisions execute only on **explicitly permitted states**; never fail-open on unknown codes.
- [ ] `status`, `reason`, `type`, and `category` codes have documented semantics and relationships without stuffing multiple dimensions into one enum.
- [ ] Clients do not use translated display labels as wire values or business logic conditions.
- [ ] JSON Schema/OpenAPI accurately express closed/open enums; non-standard extensions are documented and tested.
- [ ] Unsupported request values are **validated** and rejected clearly, never coerced into another action.
- [ ] `null`/missing/default are defined separately from invalid values.
- [ ] Protobuf enum numbers remain stable; **UNSPECIFIED = 0** and presence tracking are designed appropriately.
- [ ] Retired enum codes are never reused for new meanings; historical data and event replay remain supported.
- [ ] Adding new codes follows a safe **consumer compatibility**, rollout, monitoring, and rollback path.
- [ ] Webhooks/events have unknown-handling policies matched to business risk, never silently dropping critical events.
- [ ] Contract tests cover **known, unknown, `null`, missing, invalid, version mismatch**, and auth/payment branches.
- [ ] New codes are observable via controlled logs/metrics without exposing sensitive data or causing cardinality explosions.

---

**Takeaway:** An enum is a **business-meaningful code in an API contract**, not merely a list of valid strings. **Closed enums** fit fixed, strictly validated sets; **open enums** fit responses or events where new values may emerge, provided consumers are built to **read them safely without guessing actions**. Distinguish **client-unrecognized values** from `UNKNOWN`, `OTHER`, `null`, and absent fields. When extending enums, safeguard **semantics, compatibility, authorization, correctness, and observability**—especially across payments, security, and critical state transitions.
