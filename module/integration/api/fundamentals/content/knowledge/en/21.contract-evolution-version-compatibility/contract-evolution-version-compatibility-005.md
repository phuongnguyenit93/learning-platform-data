# Changing Enums, Default Values, and Null-Handling Rules

## 1. Why can three small changes break integrations?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: request–response, HTTP, data representation, errors, security, reliability, performance, and compatibility all matter. A contract defines not only field names and JSON types, but also the **meaning of values**, **what happens when a field is omitted**, and **how the system reacts to new values**.

Suppose an Order API returns:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"ORD-81",
  "status":"processing",
  "reviewReason":null
}
~~~

Three seemingly minor changes:

1. The server adds `"awaiting_review"` to the `status` value set.
2. The server changes the default of `notifyCustomer` from `true` to `false` when the client omits this field.
3. The server changes `reviewReason:null` from "no reason for review" to "reason not permitted to be disclosed".

No endpoint name changed, no HTTP method changed, not even a JSON field was added. Yet the consequences can be major:

- Old apps using `switch(status)` without a new branch display **order completed** or crash.
- Old clients omitting `notifyCustomer` now **stop sending emails** even though the previous default behavior sent them.
- An analytics system reads `reviewReason:null` and wrongly concludes "no risk", when the value was actually **redacted for privacy**.

**Compatibility is behavioral and semantic compatibility, not merely whether JSON still parses.**

### Learning outcomes

After this lesson, learners can:

- Distinguish enum changes across **request inputs**, **response outputs**, and **events/webhooks**.
- Evaluate when adding, renaming, removing, or merging enums affects old clients/servers.
- Design handling for **unknown enum values** without misguessing business states or bypassing security checks.
- Distinguish **missing, null, empty string, empty array, false, 0, and default values**.
- Understand that `default` in a schema does not automatically make every runtime **insert the value** when a field is absent.
- Design JSON Schema/OpenAPI accurately expressing `required`, `enum`, and `null`.
- Distinguish omission semantics of `POST`, `PUT`, `PATCH`, JSON Merge Patch, and JSON Patch.
- Plan **expand → migrate → contract**, bidirectional compatibility testing, and rollout error monitoring.

## 2. Who is producer, who is consumer in each contract direction?

Before asking whether an enum change is compatible, determine **who writes the value and who reads it**.

~~~mermaid
flowchart LR
    C["Client / Consumer"] -->|"Request: client is producer"| S["API Server"]
    S -->|"Response: server is producer"| C
    S -->|"Event / Webhook: server is producer"| W["Webhook Consumer"]
~~~

In an HTTP exchange:

- **Request:** the client constructs JSON; the server parses and validates it.
- **Response:** the server constructs JSON; the client parses and decides the next action.
- **Webhook/event:** the emitter builds the payload; the receiver processes it—receivers usually run independently and are rarely upgraded simultaneously.

### 2.1. Backward compatibility and forward compatibility

Terms may be used differently across projects; always **state the exact pair of versions being compared** rather than merely writing "compatible".

In this lesson:

- **Old client → new server:** un-upgraded clients can still call the newly deployed server.
- **New client → old server:** new clients can still talk to old servers (during rollout or in un-updated regions).
- **Old consumer ← new producer:** do old clients/webhook handlers understand data emitted by the new producer?
- **New consumer ← old producer:** do new consumers accept old data lacking new fields?

**Reversing data direction can flip the compatibility conclusion.** A server accepting an additional input enum value keeps old clients working, yet a new client sending that new enum to an old server gets rejected.

### 2.2. Compatibility across three layers

| Layer | Question | Example |
| --- | --- | --- |
| **Syntax/schema** | Can the data be parsed/validated? | Does the client enum parser accept `awaiting_review`? |
| **Semantics** | Does the value keep the same meaning? | Does `null` still mean "not applicable" or now "hidden due to permissions"? |
| **Behavior/operations** | Does the client still make the right decision? | Does the UI accidentally allow "Ship" on an unrecognized new status? |

A change can pass the syntax layer while **breaking the semantic or behavioral layer**.

### 2.3. A contract is more than an OpenAPI document

A field is also tied to:

- API descriptions and examples.
- Runtime validation and authorization.
- Generated SDK/model code.
- Database constraints and migrations.
- Caches, search indexes, and metrics.
- State workflows, queues, events, and webhooks.
- Deployed consumers whose versions the producer does not control.

Therefore, **"OpenAPI diff reports no breaking change" is not enough to conclude the system is unaffected.**

## 3. Enum: a code set with business meaning

In JSON, an enum is not an independent data type: values remain string, number, boolean, or null. **An enum is a constraint and meaning** defined by the contract.

For example:

~~~json
{
  "status":"processing",
  "fulfillmentMethod":"delivery",
  "priority":"standard"
}
~~~

Code sets might be:

~~~text
status:
  created | processing | completed | cancelled

fulfillmentMethod:
  pickup | delivery

priority:
  standard | express
~~~

### 3.1. Closed enums and extensible enums

| Type | Commitment | When adding a value |
| --- | --- | --- |
| **Closed enum** | Consumers may rely on the published finite value set | Usually a contract change needing coordination/migration or versioning |
| **Extensible enum** | Producer may add values; consumers must handle unknown | Can be more compatible, yet business behavior still needs checking |

**Do not assume every enum is extensible.** The contract must state explicitly how consumers handle unknown values. Many generated SDKs turn enums into closed types and throw exceptions when parsing new values.

### 3.2. Enums are not free-form strings

If `currency` accepts ISO currency codes, or `regionCode` is governed by an external code table, the value set can grow independently of API versions. Sometimes it is better documented as a **string with a pattern/rule or registry** rather than hardcoding a frequently changing enum.

Conversely, a state machine with three strictly defined states may **need a closed enum** to safeguard logic.

Do not pick "always open" or "always closed" out of habit. Choose based on **code-set stability, safety, and consumer responsibility**.

### 3.3. Machine codes differ from display labels

Separate them:

~~~json
{
  "status":"awaiting_review",
  "statusLabel":"Awaiting review"
}
~~~

`status` is a **stable code** for logic; `statusLabel` is only a display translation/label. Never use human-language labels as machine enums because wording edits or localization can break clients.

## 4. Adding enums in responses: not always safe

### 4.1. Before the change

The server returns:

~~~json
{"id":"ORD-81","status":"processing"}
~~~

Old client:

~~~typescript
type OrderStatus = "created" | "processing" | "completed" | "cancelled";

function canShip(status: OrderStatus): boolean {
  switch (status) {
    case "created": return false;
    case "processing": return true;
    case "completed": return false;
    case "cancelled": return false;
  }
}
~~~

The code assumes a **closed enum set**. When the new server returns:

~~~json
{"id":"ORD-81","status":"awaiting_review"}
~~~

then:

- JavaScript runtime can fall through `switch` and return `undefined` instead of a boolean.
- SDKs may throw parse/deserialization errors for unknown enums.
- UIs may render a blank status.
- Another client might accidentally map unknown to `completed`.

**Adding an output value is not "add-only" compatible with every old client.**

### 4.2. Example of safer unknown handling

~~~typescript
type KnownOrderStatus =
  | "created"
  | "processing"
  | "completed"
  | "cancelled";

type ParsedOrderStatus =
  | { kind: "known"; value: KnownOrderStatus }
  | { kind: "unknown"; raw: string };

function parseOrderStatus(raw: string): ParsedOrderStatus {
  const known: KnownOrderStatus[] =
    ["created", "processing", "completed", "cancelled"];
  return known.includes(raw as KnownOrderStatus)
    ? { kind: "known", value: raw as KnownOrderStatus }
    : { kind: "unknown", raw };
}

function canShip(parsed: ParsedOrderStatus): boolean {
  if (parsed.kind === "unknown") return false;
  return parsed.value === "processing";
}
~~~

This is **illustrative code** for tolerating unrecognized values. Real applications must also validate data types (never just assume JSON fields are always strings), log unknown codes in a controlled way, and design UI states.

### 4.3. Unknown must not automatically become success

In a payment system:

~~~text
pending | succeeded | failed
~~~

Add `needs_manual_reconciliation`.

If an old client maps every status other than `failed` to `succeeded`, it may **ship goods before funds are confirmed**. Safe policy:

- Unknown → **do not perform irreversible actions**.
- Display "verifying" / "unsupported status", if appropriate.
- Re-query or guide users to update the app.
- Record telemetry (without secrets) to learn which clients lack support.

Equally, **do not default unknown to failed**: a payment may already be captured, and retrying as a new transaction causes a double charge. Consumer logic needs an `unknown/needs_reconciliation` state.

### 4.4. Should `unknown` itself be placed inside the enum?

An enum might contain:

~~~text
created | processing | completed | cancelled | unknown
~~~

However, there are two distinct concepts:

1. `unknown` as an **actual business state**, e.g., the provider has not yet determined the outcome.
2. The consumer encountering a **new string that its current code version does not understand**, e.g., `awaiting_review`.

Do not mix the two cases. A wrapper type `Unknown(rawValue)` preserves **the unrecognized value**; whereas `status:"unknown"` can be a valid domain value if the contract genuinely defines it.

## 5. Adding enums in requests: the reverse compatibility direction

Suppose a client sends:

~~~http
POST /v1/refund-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"paymentId":"PAY-81","reasonCode":"duplicate_charge"}
~~~

Initially the server accepts only:

~~~text
duplicate_charge | product_not_received
~~~

The new server additionally supports:

~~~text
customer_courtesy
~~~

### 5.1. Old client → new server

Old clients still send `duplicate_charge` or `product_not_received`. If the new server **preserves semantics and does not alter related validation**, old requests generally keep succeeding.

This **expands accepted inputs**, usually carrying lower risk to old clients than emitting new values in responses.

### 5.2. New client → old server

A new client sends:

~~~json
{"paymentId":"PAY-81","reasonCode":"customer_courtesy"}
~~~

If the request hits an old server, it may receive:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-reason",
  "title":"Unsupported refund reason",
  "status":422,
  "code":"UNSUPPORTED_REASON_CODE"
}
~~~

This is an **illustrative application error code**; some APIs use 400 instead of 422 per validation contract. The key point is that **new clients must not send new enums to unsupported servers** while mixed versions remain deployed.

### 5.3. Do not be "tolerant" of arbitrary input values

On responses, consumers can record unknown values without taking dangerous actions. On requests, however, the server must **strictly control values with business effects**, especially:

- Refund operations.
- Access control policies.
- Authentication methods.
- Transaction statuses.
- Resource types to delete.

Never auto-map every unrecognized `reasonCode` to `duplicate_charge` just to "avoid breaking clients": that can produce **wrong business decisions**.

### 5.4. Request enums can represent capabilities, not just schemas

A value is valid only if the caller holds the right **permission/capability**. For instance, `fulfillmentMethod:"priority_air"` requires carrier and tenant eligibility. An old server rejecting it can be correct behavior, not something to fix by editing OpenAPI alone.

During rollout, use **capability negotiation/version routing** or wait to enable the client to send new values until the entire server path supports them.

## 6. Renaming, removing, merging, or redefining enums

### 6.1. Renaming can break in both directions

Suppose:

~~~text
processing -> in_progress
~~~

If the server **stops emitting `processing`** and emits `in_progress`, old clients may fail to understand it. If the server **stops accepting `processing`** in requests, old clients get rejected.

Possible rollout path:

1. Announce the new code and rationale.
2. Temporarily **accept both inputs** if semantically identical and safe.
3. Normalize on the server to a single clear internal value.
4. For outputs, continue emitting the old code for un-upgraded consumers or via versions/adapters.
5. Monitor consumer usage before retiring the old code.

A new API version is not always required while maintaining aliases; however, if response outputs must change semantics for uncontrolled clients, a **versioned contract** is usually safer.

### 6.2. Merging multiple states into one

For example:

~~~text
old:
  packing | shipped

new:
  in_fulfillment
~~~

Merging statuses can drop information that old clients relied on to decide **when to display tracking**. Even though the new string is valid JSON, the old behavior cannot be reconstructed.

Evaluate:

- Which clients distinguish the old values?
- Can a detail field `fulfillmentStage` be kept or added to the new structure?
- Does the mapping preserve meaning, or is it only an approximation?
- Is a new version or migration phase needed?

### 6.3. Splitting one state into multiple states

~~~text
old:
  pending

new:
  pending_payment | pending_review
~~~

Old clients only know `pending`. Mapping both new values back to `pending` in a **compatibility adapter** can make sense if old clients do not need to differentiate them. Yet if `pending_review` must **block actions that `pending_payment` allows**, collapsing them can lose security/business invariants.

### 6.4. Redefining an existing string is the most dangerous

For example, `status:"approved"` used to mean **internally reviewed**, and is now reused to mean **payment completed**. Clients still parse it, SDKs report no errors, yet the system may ship orders improperly.

**Never reuse an old enum code for a different meaning.** Create a clearer code, add a separate status field, or version the contract with a migration plan.

## 7. Unknown-value strategy for consumers

### 7.1. Define behavior when encountering a new enum

A pragmatic policy:

| Field category | When encountering unknown | Why? |
| --- | --- | --- |
| **Non-decision display codes** | Show neutral label, keep raw code, emit telemetry | Preserves user experience |
| **Payment/refund states** | Do not treat as success/failure; query/reconcile | Prevents double charges or wrong shipments |
| **Permission/identity states** | Deny privileged decisions until reliable result | Avoid fail-open |
| **Unknown event types** | Quarantine/dead-letter or store raw event safely, then upgrade | Avoid blind side effects |
| **Extended error reasons** | Use HTTP status/category for safe handling, never parse prose | Avoid crashing on new codes |
| **Caller input values** | Reject if outside contract/capabilities | Never reinterpret as another action |

A **tolerant reader** policy does not mean **ignoring all unknowns and proceeding as if successful**. Tolerance must preserve business invariants.

### 7.2. Preserve raw values for investigation

For example:

~~~json
{
  "known":false,
  "rawStatus":"awaiting_review",
  "safeDisplayStatus":"processing",
  "actionsEnabled":[]
}
~~~

This is an **internal client model**, not a standard server body. If using `safeDisplayStatus`, guarantee it serves purely as a **UI label** and never lets the client enable actions reserved for `processing` without verification.

### 7.3. Do not swallow unknown values silently

If a client merely does:

~~~text
if unknown: return
~~~

the producer may roll out a new enum unaware of how many consumers dropped it. Telemetry should record:

- Field name and raw code (if non-sensitive).
- API/event schema version.
- Client/SDK version.
- Unknown rate per version.
- User/workflow impact.

Never log tokens, PII, or full payloads merely to observe a new enum.

## 8. Separate state enums from action permissions

An anti-pattern is inferring permissions directly from a status enum:

~~~text
if status != "cancelled":
    allowShipment()
~~~

When the server adds `awaiting_review`, the client accidentally enables shipping even though this state must block it.

Better approach:

- The server continues **enforcing authorization/business validation** on state-changing endpoints.
- When helpful, the server returns **`allowedActions`** to guide the UI, while still checking permissions on execution.
- Clients use an explicit allowlist for dangerous actions instead of "not failed means success".

For example:

~~~json
{
  "id":"ORD-81",
  "status":"awaiting_review",
  "allowedActions":["view","contact_support"]
}
~~~

`allowedActions` must be computed for the caller under trusted policy; never treat an array from an old cached response as an **immutable license** for subsequent write requests.

## 9. Defaults: runtime behavior differs from schema annotations

A **default value** answers: *if the field is not provided, which value does the system use?* Yet at least three layers must be separated:

1. **Schema/documentation default:** value written in OpenAPI/JSON Schema.
2. **Runtime/request normalization default:** value the server actually applies when the field is omitted.
3. **Persisted/read default:** value when the database has legacy records or when responses are serialized.

### 9.1. JSON Schema `default` does not auto-insert fields

~~~json
{
  "type":"object",
  "properties":{
    "notifyCustomer":{
      "type":"boolean",
      "default":true
    }
  }
}
~~~

In JSON Schema, `default` is an **annotation**, not a validation keyword requiring transformation of:

~~~json
{}
~~~

into:

~~~json
{"notifyCustomer":true}
~~~

Some frameworks have modes that inject defaults when parsing requests; others do not. **Simply writing `default` in a schema does not guarantee server behavior.** OpenAPI describes the contract; applying defaults must be implemented and tested at runtime.

### 9.2. Request and response defaults can differ

For example:

~~~text
Request omits "notifyCustomer"
Server interprets omitted value as true
Database stores notifyCustomer=true
Response serializes notifyCustomer=true
~~~

Another server might **not store the field**, computing the default only when reading the response. Both approaches return identical responses at first, yet behave differently if the default changes in the future.

### 9.3. Defaults are not tricks to paper over bad data

If a field is missing due to a buggy producer, silently injecting a default can **mask integration bugs**. For critical fields such as currency, tenant, authorization level, or payment instructions, consider requiring an **explicit value** instead of implicit defaults that risk misdirected transactions.

## 10. Changing defaults can break clients even when schemas stay unchanged

Suppose an order creation API:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"productId":"BOOK-42","quantity":2}
~~~

Old contract:

~~~text
notifyCustomer omitted -> true
~~~

New contract:

~~~text
notifyCustomer omitted -> false
~~~

Old clients still send **the exact same old JSON**. The new server accepts the request yet **no longer sends notifications**, violating expectations built on published behavior.

### 10.1. Why is it hard for schema diffs to catch?

Before and after can both be:

~~~json
{"notifyCustomer":{"type":"boolean"}}
~~~

The field stays optional, same type, same path. Yet **semantics when omitted** changed.

Diffing JSON structures alone without checking **default behavior** will miss the breaking change.

### 10.2. Three safer ways to change defaults

**Approach A — keep old default and let clients opt in:**

~~~json
{"productId":"BOOK-42","quantity":2,"notifyCustomer":false}
~~~

New clients explicitly send false; old clients keep benefiting from default true.

**Approach B — introduce a clearer field/operation:**

~~~json
{"notificationPreference":"do_not_notify"}
~~~

The new design needs a compatibility policy while the old field exists and must not accept conflicting values in both fields without an explicit rule.

**Approach C — new version or capability rollout:** if changing the default is business-mandatory, publish a new contract and migrate consumers in a controlled way.

### 10.3. Never roll out a default change silently within the same contract

If 20% of servers apply default true while 80% apply false, identical requests yield different outcomes depending on which replica handles them. You must:

- Pin version/capability/policy per tenant or client.
- Ensure request routing does not reinterpret retries of a single intent.
- Track which customers rely on the old default.
- Cut over only when compatibility conditions are met.

## 11. Contextual defaults: environment, version, and legacy data

### 11.1. Application defaults differ from database defaults

An application might have:

~~~text
API default = true
DB column default = false
~~~

If code inserts a row omitting the column, the DB stores false even though the API contract promises true. Or an ORM inserts null, bypassing the database default.

**End-to-end testing from request through models, ORM, and DB to response is essential**, not just controller unit tests.

### 11.2. Defaults on historical records

Suppose last year a record was saved as:

~~~json
{"id":"CUS-81"}
~~~

because `marketingOptIn` did not exist yet. If current read logic applies:

~~~text
missing marketingOptIn => true
~~~

a deployment can **retroactively infer that customers consented to marketing**, which is especially dangerous for privacy and consent validity.

Do not loosely apply implicit defaults to:

- Consent or personal data rights.
- Authorization permissions.
- Authentication/trust levels.
- Currencies/transaction units.
- Financial decisions or finalized statuses.

When legacy data lacks values, model **`unknown/not_collected`** or run evidence-backed migrations rather than treating missing data as consent.

### 11.3. Tenant/feature-flag defaults

Some APIs vary defaults by tenant or rollout program. Then defaults **are no longer simple constants**. The contract must explain:

- Which policy determines the value.
- Where current capabilities can be inspected.
- Whether retries of the same operation preserve the same policy version.
- Whether `omitted` differs from explicit `false`.

If behavior shifts silently by flag, clients struggle to diagnose issues. For critical operations, **requiring explicit intent from clients** is usually clearer.

## 12. Missing, null, empty, false, and zero are distinct states

In JSON:

~~~json
{}
~~~

differs from:

~~~json
{"comment":null}
~~~

differs from:

~~~json
{"comment":""}
~~~

and other values:

~~~json
{"tags":[],"notifyCustomer":false,"retryCount":0}
~~~

### 12.1. Table of potential meanings

| Representation | Field present? | Type | Potential semantics, must be defined by contract |
| --- | --- | --- | --- |
| **Omitted/missing** | No | — | Not provided, apply default, leave unchanged, or not applicable |
| **`null`** | Yes | null | Unknown, intentionally cleared, not applicable, or not authorized to disclose |
| **`""`** | Yes | string | Intentional empty string |
| **`[]`** | Yes | array | Empty list; distinct from "list unknown" |
| **`{}`** | Yes | object | Object with no properties; distinct from omitted |
| **`false`** | Yes | boolean | Intentionally disabled |
| **`0`** | Yes | number | Numeric value zero, not equivalent to missing |

**There is no universal meaning of `null` or omitted across all endpoints.** Contracts must define them per field and operation.

### 12.2. Why is `value || default` dangerous?

In JavaScript:

~~~typescript
const notify = input.notifyCustomer || true;
~~~

If the input sends `false`, this expression still evaluates to **true**. Same bug pattern:

~~~typescript
const retryCount = input.retryCount || 3;
~~~

If the caller sends a valid `0`, the server turns it into 3.

To default **only when nullish** in JavaScript:

~~~typescript
const retryCount = input.retryCount ?? 3;
~~~

Yet `??` treats **null and undefined** identically. If the contract distinguishes **missing** from **explicit null**, check presence explicitly:

~~~typescript
const hasField =
  Object.prototype.hasOwnProperty.call(input, "notifyCustomer");

if (!hasField) {
  // handle per omitted semantics
} else if (input.notifyCustomer === null) {
  // handle per explicit null semantics
} else {
  // handle validated boolean
}
~~~

**Never use truthiness as an implicit form of validation.**

### 12.3. Null can have multiple meanings, but must not change meaning arbitrarily

For instance, `deliveryDate:null` might be defined as:

- "Delivery date not yet scheduled."
- "No delivery date because order is store pickup."
- "Delivery schedule cleared."
- "Delivery date exists but is hidden due to permissions."

These meanings **cannot be used interchangeably**. If one field must convey several states, consider a clearer model:

~~~json
{
  "deliverySchedule":{
    "state":"not_scheduled",
    "date":null
  }
}
~~~

Never switch `null` from "unknown" to "cancelled" within the same contract without a migration plan.

## 13. Response null and request null can mean different things

### 13.1. Response: null as a data state

~~~json
{
  "id":"ORD-81",
  "trackingNumber":null
}
~~~

If the contract specifies `trackingNumber:null` = "no tracking number issued yet", clients may display "Tracking number not issued yet".

If a new server changes its meaning to "not authorized to view tracking number", old UIs can **misinform users**. That is a semantic change even though the schema still allows null.

### 13.2. Request POST: null may be forbidden

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"customerId":"CUS-81","deliveryAddress":null}
~~~

The server may:

- Reject because `deliveryAddress` cannot be null.
- Accept null for store pickup orders when `fulfillmentMethod:"pickup"`.
- Ignore in a specific workflow, **if explicitly stated in the contract**.

**Do not automatically treat null as "use default address" when the caller may be trying to clear or intentionally omit an address.**

### 13.3. Response omission may relate to authorization

If the server returns only:

~~~json
{"id":"CUS-81"}
~~~

because the caller lacks permission to read email, clients should not infer `email:null` or `email:""`. Better options include:

- Defining **field projection** by scope.
- Omitting unauthorized fields.
- Attaching representation metadata/profiles if consumers need to distinguish cases.

Yet such mechanisms must avoid leaking the existence of hidden fields or producing representations hard to cache safely. **An omitted field is not always equivalent to null.**

## 14. PUT, PATCH, and POST have different omission semantics

### 14.1. PUT usually represents the desired state of a resource

Example:

~~~http
PUT /v1/customer-preferences/CUS-81 HTTP/1.1
Content-Type: application/json

{
  "emailEnabled":false,
  "smsEnabled":true
}
~~~

In a **full replacement** model, omitting `smsEnabled` on a subsequent PUT can mean the resource **no longer has that property** or resets per contract. Never assume PUT omitted = preserve like PATCH.

However, **server-managed or non-writable** fields may have distinct semantics. The API must publish PUT's representation scope, required fields, and omitted-field handling.

### 14.2. PATCH usually describes partial updates, governed by patch format

An endpoint may define:

~~~http
PATCH /v1/customer-preferences/CUS-81 HTTP/1.1
Content-Type: application/merge-patch+json

{"emailEnabled":false}
~~~

Under **JSON Merge Patch**, omitted properties are untouched; a property with `null` means **delete the member** from the target JSON object (for object members), not store literal null.

A custom PATCH using `application/json` may have different semantics. **Do not infer from HTTP method PATCH that null always clears or omitted always preserves** without knowing the patch document format and contract.

### 14.3. POST commands can define their own defaults

~~~http
POST /v1/notification-requests HTTP/1.1
Content-Type: application/json

{"orderId":"ORD-81"}
~~~

In this POST command, omitted `channel` may mean "server selects channel per policy". Yet if the client sends `channel:null`, the server may reject it to avoid ambiguity with "do not notify".

**The same field name across POST/PUT/PATCH does not necessarily share omission/null semantics**, and documentation must explain each operation.

## 15. JSON Merge Patch and JSON Patch: null behaves differently

### 15.1. JSON Merge Patch (`application/merge-patch+json`)

Target:

~~~json
{
  "displayName":"Lan",
  "nickname":"Moon",
  "notifications":{"email":true,"sms":true}
}
~~~

Patch:

~~~http
PATCH /v1/profiles/CUS-81 HTTP/1.1
Content-Type: application/merge-patch+json

{
  "nickname":null,
  "notifications":{"sms":false}
}
~~~

Result at the JSON document level:

~~~json
{
  "displayName":"Lan",
  "notifications":{"email":true,"sms":false}
}
~~~

Here `nickname:null` instructs **removing the `nickname` key**, not storing `"nickname":null`. This makes JSON Merge Patch unsuitable when you need to **distinguish "set literal null" from "remove member"** on the same field.

### 15.2. JSON Patch (`application/json-patch+json`)

To set `nickname` to literal null:

~~~http
PATCH /v1/profiles/CUS-81 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/nickname","value":null}
]
~~~

With JSON Patch, `replace` can set null (if the path exists and business schema permits). To remove the member:

~~~json
[
  {"op":"remove","path":"/nickname"}
]
~~~

The two patches have **different semantics**. JSON Patch also has `test` to check preconditions before mutating; combine with ETag/`If-Match` or concurrency control to prevent lost updates.

### 15.3. JSON Merge Patch and arrays

JSON Merge Patch does not edit individual array elements by path like JSON Patch: when patching an array field, it typically **replaces the entire array value**. For example:

~~~json
{"tags":[]}
~~~

can mean **replace `tags` with an empty array**, not "ignore field because there are no items". Never conflate `[]` with `null` or omitted.

### 15.4. Changing PATCH format is a major contract change

If API v1 uses a custom PATCH:

~~~json
{"nickname":null}
~~~

meaning "set nickname = null", switching the same endpoint to JSON Merge Patch without changing media type/contract turns that exact request into "remove property". Even though the request JSON looks identical, **update semantics changed**.

When changing, publish a new media type, version/operation, migration guides, and contract tests.

## 16. JSON Schema and OpenAPI: required, nullable, and default are three separate axes

An API model must distinguish:

1. **Is the field required to appear?** → `required`.
2. **Is `null` a valid value?** → whether type includes `null`.
3. **If the field is omitted, what does runtime do?** → default semantics documented and implemented by the API.

### 16.1. JSON Schema Draft 2020-12

~~~json
{
  "$schema":"https://json-schema.org/draft/2020-12/schema",
  "type":"object",
  "required":["id","status"],
  "properties":{
    "id":{"type":"string","minLength":1},
    "status":{
      "type":"string",
      "enum":["created","processing","completed","cancelled"]
    },
    "reviewReason":{
      "type":["string","null"],
      "minLength":1
    },
    "notifyCustomer":{
      "type":"boolean",
      "default":true
    }
  },
  "additionalProperties":false
}
~~~

This states:

- `id` and `status` are required.
- `reviewReason` may be **absent**, a non-empty string, or null.
- `notifyCustomer` may be absent or boolean; `default:true` is only an **annotation**, not forcing validators to insert it.
- `additionalProperties:false` rejects unlisted fields **when a validator enforces the schema properly**.

To require `reviewReason` to **always appear** while accepting null, add it to `required`:

~~~json
"required":["id","status","reviewReason"]
~~~

**Required ≠ non-null.** This is a frequent source of bugs in SDK generation and model testing.

### 16.2. Comparing the four combinations

Suppose a field named `reason`:

| Schema | Is missing valid? | Is `null` valid? |
| --- | --- | --- |
| Not in `required`, `type:"string"` | Yes | No |
| Not in `required`, `type:["string","null"]` | Yes | Yes |
| In `required`, `type:"string"` | No | No |
| In `required`, `type:["string","null"]` | No | Yes |

**Changing from optional non-null to required nullable is not a "simple relaxation"**: it forces old producers that omitted the field to start supplying it.

### 16.3. OpenAPI 3.1

OpenAPI 3.1 uses modern JSON Schema semantics and can express null directly in a type union:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order representation
          content:
            application/json:
              schema:
                type: object
                required: [id, status, reviewReason]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [created, processing, completed, cancelled]
                  reviewReason:
                    type: [string, "null"]
                  notifyCustomer:
                    type: boolean
                    default: true
~~~

Here `reviewReason` is **required yet nullable**. `notifyCustomer` is **optional with a default annotation**. Whether the server actually emits the field or applies the default must be documented separately.

### 16.4. OpenAPI 3.0 differs in representing nullable

In OpenAPI 3.0, one notation is:

~~~yaml
reviewReason:
  type: string
  nullable: true
~~~

OpenAPI 3.1 uses JSON Schema union types for null. **Do not copy `nullable:true` from 3.0 documents into 3.1 and assume all validators/code generators interpret it identically**; verify tools and dialects.

### 16.5. Enums containing null

In JSON Schema 2020-12:

~~~json
{
  "type":["string","null"],
  "enum":["created","processing",null]
}
~~~

If you add `null` to `type` without adding it to `enum`, the `enum` constraint still restricts valid values. Never flip a nullable flag alone and assume null is accepted by the enum in every schema.

## 17. Compatibility evaluation table by change type

A single "breaking/non-breaking" label cannot cover every context; the table below outlines **typical risks** when no special extensibility mechanism is in place.

| Change | Old client → new server | Old consumer reads new response | New client → old server | Remarks |
| --- | --- | --- | --- | --- |
| **Server accepts additional input enum** | Usually fine | Not directly applicable | **May fail** when sending new value | Roll out servers first |
| **Server emits additional output enum** | Requests may stay fine | **Risky** for closed enums | Not directly applicable | Needs consumer unknown handling |
| **Server stops accepting old input enum** | **Breaking** if clients still send it | Not applicable | — | Do not drop early |
| **Server stops emitting old output value** | — | May affect historical/state logic | — | Evaluate semantics |
| **Rename output enum** | — | **Breaking** for old parsers/switches | — | Alias/version |
| **Change enum meaning, same string** | Syntax may pass | **Semantically breaking** | Syntax may pass | Especially dangerous |
| **Change request default when omitted** | **High risk** | — | May differ by version | Old clients still omit the field |
| **Add optional request field + default keeping old behavior** | Usually fine | — | New client sending field to old server may fail | Avoid defaults that alter meaning |
| **Change request field optional → required** | **Breaking** for clients omitting it | — | — | Needs migration |
| **Allow request field to accept null** | Usually does not break old clients | — | New client sending null rejected by old server | Define meaning of null |
| **Stop accepting null on request** | **Breaking** if clients send null | — | — | Monitor usage |
| **Previously non-null response can now be null** | — | **Risk** of NPE/logic errors | — | Do not treat as harmless widening |
| **Previously always-present response can now be omitted** | — | **Risky** | — | Breaks required presence |
| **Optional response now always present** | — | Usually lower risk, check semantics | — | May change client fallback logic |
| **Change meaning of null** | Depends on operation | **Semantically breaking** | Depends on operation | Hard for schema diffs to catch |

### 17.1. Evaluate concrete version pairs

For example, "adding an optional request field" may look safe for old clients, yet:

- If the new server **begins recording personal data** under a new default, behavior can still break the contract.
- If a new client sends the field to an **old server with `additionalProperties:false`**, the request gets rejected.
- If the old server **silently ignores** the new field, the new client may assume the instruction took effect when it did not.

**Accepting JSON does not mean the client's request was executed as intended.**

## 18. Compatibility across generated SDKs, client validation, and storage

### 18.1. Generated enums are often closed types

An SDK may generate:

~~~java
enum OrderStatus {
    CREATED,
    PROCESSING,
    COMPLETED,
    CANCELLED
}
~~~

When the server returns `"awaiting_review"`, the outcome depends on the serializer/generator:

- Throws an exception and fails to parse the whole response.
- Sets the enum field to null.
- Maps to an `UNKNOWN` constant if configured.
- Retains the raw string when the SDK supports extensible enums.

**Never assume every SDK tolerates unknowns.** Tests must use **the actual released SDK versions**.

### 18.2. Mapping unknown to null can lose information

If an SDK sees `"awaiting_review"` and outputs:

~~~json
{"status":null}
~~~

the consumer can no longer tell whether:

- The producer actually sent null.
- The field was omitted.
- The producer sent a new string the SDK did not recognize.

These are three distinct situations. For critical data, consider a type like:

~~~text
ParsedStatus =
  Known(value)
  | Unknown(raw)
  | ExplicitNull
  | Missing
~~~

Not every field needs four branches; choose based on the contract. Never discard **presence and unknown information** if business decisions rely on them.

### 18.3. Database constraints can block new enums

An application supports `awaiting_review`, yet the database still enforces a check constraint:

~~~sql
CHECK (status IN ('created', 'processing', 'completed', 'cancelled'))
~~~

New requests pass API validation yet fail on write. Migrate the DB before writers start emitting the new code.

Similarly, search index mappings, data warehouse enum dimensions, and event consumer validations must be expanded in time.

### 18.4. Historical data does not mutate when the schema updates

After `notifyCustomer` gets a new default, historical records may have:

- Stored explicit true.
- Missing field (legacy record).
- Stored null.
- Data backfilled under the old default.

Changing read logic can cause old records to **change meaning without migration**. Identify data lineage and presence states in storage.

## 19. Enums in webhooks, events, and asynchronous queues

Event-driven systems have greater latency and version dispersion than request–response.

~~~mermaid
sequenceDiagram
    participant S as Order Service v2
    participant Q as Event Bus
    participant A as Warehouse Consumer v1
    participant B as Notification Consumer v1
    S->>Q: OrderStatusChanged(awaiting_review)
    Q->>A: New event
    Q->>B: New event
    Note over A,B: Consumers may not be upgraded yet
~~~

### 19.1. New event enums can trigger dead-letters or wrong processing

- Consumers with closed enum parsers may reject events and route them to DLQ.
- Consumers with dangerous default branches may **send "order completed" notifications** while it is actually under review.
- Published events may sit in logs to be replayed **months later**.

Therefore, run compatibility reviews against **still-supported consumer versions**, not only the current server/web client.

### 19.2. Defaults must not rewrite historical event meanings

If an old `OrderCreated` event lacks `requiresReview` because the field did not exist yet, a new consumer should not infer:

~~~text
missing requiresReview => false
~~~

when the old event provides no evidence whether review occurred or not. It may need `unknown` or a migration per historical rules.

### 19.3. Do not swallow unknown event types

A consumer can:

- Quarantine/write to DLQ with the event ID.
- Preserve sanitized payloads per permissions and retention.
- Alert on unsupported schema versions.
- ACK only when an explicit policy allows skipping noncritical unknown events.

Never default to **"cannot parse so ACK and ignore"** for financial, security, or state-critical events.

### 19.4. Schema registries do not guarantee semantic compatibility

A registry can check optional field additions, type mismatches, or enum schema diffs. Yet it cannot automatically know that:

- `reviewReason:null` changed meaning.
- `completed` is now defined as "requested from provider" instead of "confirmed by provider".
- A consumer ships goods upon encountering unknown.

**Semantic contract tests and workflow-level tests remain necessary.**

## 20. When to use a new version, capability, or feature flag?

### 20.1. Not every enum addition requires a major API version

If an output enum was published from the start as **extensible** and consumers implement unknown-safe handling, the producer can add new codes within the same API version following a rollout workflow.

Yet if the contract previously promised a closed enum, or the new value alters business invariants, you need **client coordination** and sometimes a new version.

### 20.2. Capability negotiation

A client can send a published capability:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com
Accept: application/json
X-Client-Capabilities: order-status-awaiting-review
~~~

`X-Client-Capabilities` is a **hypothetical lesson header**, not an HTTP standard. The server can:

- Emit the new enum only when the client confirms support.
- Emit an equivalent legacy value via a compatibility adapter when safe.
- Require the client to upgrade if the meaning cannot be represented safely.

**Never trust capability headers to grant permissions.** They carry only representation/semantic capability hints; authorization must be checked independently.

### 20.3. URI or media type versioning

For example:

~~~http
GET /v2/orders/ORD-81 HTTP/1.1
Accept: application/json
~~~

The new version can define enum, default, and null semantics cleanly. Some APIs place versions in headers/media types instead of URIs; stay consistent within your ecosystem.

Still, **bumping to `/v2` does not fix consumers automatically**. You need migration guides, parallel support, routing, monitoring, and deprecation/sunset policies.

### 20.4. New field instead of redefining an old field

Suppose `reviewReason:null` previously meant "no review"; now you need to express "exists, but caller is not allowed to see".

Instead of overloading null, consider:

~~~json
{
  "review":{
    "state":"restricted",
    "reasonAvailable":false
  }
}
~~~

or a separate representation profile/version.

**A clearly named new field is usually safer than silently redefining an old field**, though you still must check response size, security, and whether old parsers ignore unknown fields.

## 21. Expand → migrate → contract: safe enum change workflow

A compatible rollout can follow three phases:

~~~mermaid
flowchart LR
    A["Expand<br/>Readers/DB/SDKs accept new value"] --> B["Migrate<br/>Writers emit gradually"]
    B --> C["Contract<br/>Retire old aliases when safe"]
~~~

### 21.1. Phase A — Expand

Before the producer emits the new value:

1. Update docs and schemas describing the new code.
2. Upgrade **consumers**, especially closed parsers and status-based action logic.
3. Add unknown-safe behavior to supported SDK versions.
4. Expand DB constraints, search indexes, and stream schemas/registries if needed.
5. Add telemetry by enum and client version.
6. Test **old/new combinations**.

Do not emit `awaiting_review` to all traffic before knowing what old clients will do with it.

### 21.2. Phase B — Migrate

Once readers are ready:

1. Enable writers to emit the new value behind a feature flag/canary.
2. Target a cohort of tenants/clients verified to support it.
3. Monitor unknown parse errors, 4xx validation errors, DLQs, and business failures.
4. If falling back to old codes, verify mapping preserves invariants.
5. Roll out incrementally with a **kill switch** if errors spike.

**Never treat "client parsed without error" logs as proof the client made the right decision.** Monitor the affected business logic.

### 21.3. Phase C — Contract

Once old consumers exit the support scope:

- Stop accepting old aliases per deprecation policy.
- Remove migration code and obsolete constraints if unneeded.
- Retain the ability to read **historical data**, or migrate persisted data.
- Update SDKs, docs, tests, and alerts.

If the system has offline clients or long-lived event replay, the contract phase **cannot close completely in a short window**. Account for data lifecycles, not just deploy timestamps.

### 21.4. When a new state cannot map to an old one

For example, `fraud_hold` must never be represented as `processing` if old clients automatically ship goods on `processing`.

Options:

- Do not return the new response to unsupported clients, and provide a clear upgrade error.
- Use a **safe compatibility representation** already in the contract if it preserves policy (e.g., `action_required` if its meaning fits).
- Version the endpoint and require clients to update.

**Never sacrifice business safety to keep a UI "error-free".**

## 22. Changing defaults: roll out by intent and preserve existing meaning

Default changes are harder to roll out than adding fields, because **old clients send nothing**.

### 22.1. Step 1 — Measure reliance on the omitted field

The server can record safe telemetry:

~~~text
createOrder.notifyCustomer:
  explicit_true
  explicit_false
  omitted
  explicit_null
~~~

Do not log full requests containing private info. Track by SDK/version/tenant category to see how many clients rely on the old default.

### 22.2. Step 2 — Encourage explicit intent

New SDKs should send:

~~~json
{
  "productId":"BOOK-42",
  "quantity":2,
  "notifyCustomer":true
}
~~~

If the user/integration intends not to notify, send explicit false. **Never rely on implicit defaults for behaviors with serious business or privacy consequences.**

### 22.3. Step 3 — Conditional adjustment

You can keep the old default for old client versions or on `/v1`, while applying the new default on a new contract/version.

A retry request carrying `Idempotency-Key` should bind to the **semantic fingerprint/operation policy** of the first attempt. If a default changes between two attempts, never turn a retry into a **different business intent**.

### 22.4. Step 4 — Data migration

If the field was stored as missing/null/false:

- Classify the origin of each record.
- Define rules for determining values on old rows.
- Never backfill consent or authorization via risky guesswork.
- Test reading historical data across API versions.

### 22.5. Step 5 — Contract/deprecation

Once no supported clients depend on the old default, publish the new behavior with a migration guide. If you cannot guarantee no old consumers remain, **versioning the contract** is usually clearer than a silent switch.

## 23. Changing null semantics: migration must preserve presence

### 23.1. Distinguish "unknown", "not applicable", "cleared", and "hidden"

A `deliveryDate` field may need an explicit state model:

~~~json
{
  "delivery":{
    "scheduleState":"not_applicable",
    "scheduledAt":null
  }
}
~~~

Compared with:

~~~json
{
  "delivery":{
    "scheduleState":"pending",
    "scheduledAt":null
  }
}
~~~

Both have `scheduledAt:null`, yet **their semantics differ**; a client checking only `null` loses information.

### 23.2. Migrating from a nullable field to a tagged object

Suppose v1:

~~~json
{"reviewReason":null}
~~~

v2:

~~~json
{
  "review":{
    "state":"not_required",
    "reason":null
  }
}
~~~

Path:

1. Add the new object **in parallel** with the v1 field if possible.
2. Populate according to verified old meanings without guessing ambiguous data.
3. Upgrade consumers to read the new object.
4. Once the new contract stabilizes, reduce reliance on the old field.
5. Remove the old field only per versioning/deprecation policy.

If historical data cannot distinguish "not required" from "not collected", represent `unknown` instead of assigning `not_required`.

### 23.3. Null and field-level authorization

Do not use the same `null` to mean both "actually empty" and "caller not permitted to see" if consumers must tell them apart. On the other hand, returning an extra `reasonRedacted:true` can leak **the existence of sensitive information**; balance against privacy policy.

You can choose a dedicated response profile with a published schema that **leaks no sensitive metadata** to unauthorized callers.

### 23.4. Queries and historical data

Databases distinguish:

~~~text
column NULL
missing JSON property
empty string
zero
false
~~~

ORMs, serializers, and database JSON operators can blur these boundaries if everything is coerced into a single language-level `null`. Test end-to-end from DB to JSON API response and back, including **migrations/backfills**.

## 24. Security: wrong defaults or unknowns can grant unauthorized access

### 24.1. Avoid defaults on critical permission fields

Especially dangerous:

~~~json
{"accessLevel":null}
~~~

if the server changes the meaning of null from `"deny"` to `"inherit_admin_permissions"`.

For permission fields, enforce:

- Explicit rules, **fail closed** when indeterminate.
- Server-side authorization, never trusting client enums.
- Strict validation on unknown inputs.
- Auditing of policy decisions and versions.
- Testing old clients sending missing/null and new clients sending new values.

### 24.2. Privacy-preserving defaults

A new `shareProfile` field is added to requests:

~~~json
{"shareProfile":true}
~~~

If old requests omit it, **never default to public sharing** just for convenience. New defaults can violate user privacy.

Use explicit consent/intent where appropriate, and **never infer consent** from old records missing the field.

### 24.3. New enums enabling new actions require new authorization

Suppose the server adds:

~~~json
{"approvalMode":"override"}
~~~

A client authorized to send `approvalMode:"standard"` is not automatically authorized for `override`. The server must check **scopes, roles, and business policy** for the new enum.

### 24.4. Do not use unknown fallbacks to bypass policy

Wrong:

~~~text
if unknownApprovalMode:
    treatAsStandardAndProceed()
~~~

If the unknown value was a privileged mode, this fallback can allow unauthorized actions or bypass controls. The safe path is to **reject unrecognized inputs**.

### 24.5. Logs and telemetry must minimize data

Tracking unknown enum/default usage should log:

- Operation type.
- Field name.
- Enum value if non-sensitive.
- SDK version/capability.
- Validation/compatibility outcome.

Never log raw access tokens, full payment bodies, customer PII, or free-form content solely to investigate schema evolution.

## 25. Caching, retries, and idempotency when semantics change

### 25.1. Caches can hold old enum representations

Suppose a CDN caches:

~~~json
{"status":"processing"}
~~~

New server emits:

~~~json
{"status":"awaiting_review"}
~~~

During transition, clients may receive **two different representations** depending on cache tiers, TTLs, and regions. When changes affect business logic, do not check only server deployments: understand **cache keys, TTLs, purging, and revalidation**.

Do not emit new codes to unsupported clients just because the origin upgraded.

### 25.2. Retrying the same intent after a default changes

Example request:

~~~http
POST /v1/notification-requests HTTP/1.1
Idempotency-Key: notification-ORD-81
Content-Type: application/json

{"orderId":"ORD-81"}
~~~

First attempt hits server v1, which interprets omitted `notifyCustomer` = true. Response is lost. Client retries and hits server v2, which interprets omitted = false.

If server v2 **creates a new operation** with a different meaning, idempotency breaks in **business intent**.

You must:

- Store the operation ID and normalized intent from the first attempt.
- Share the same idempotency scope across all server versions.
- Never alter fingerprints/default semantics between attempts of an already-claimed operation.
- When an operation outcome is unknown, reconcile instead of turning a retry into a new intent.

### 25.3. Event replay after default changes

A new consumer reads an old event lacking `notifyCustomer`. Using the **latest** default to interpret history can corrupt audits/notifications. You may need:

- Event schema version.
- Producer version or effective policy version.
- Explicit normalized value recorded when the event was created.

**A historical record must be interpreted under the semantics at the time it was created, unless an explicit migration is defined.**

### 25.4. ETag and concurrent updates

When a client edits a resource and the server changed null semantics, a retried PATCH may no longer express the original intent. Therefore:

- Use clear media types/contract versions.
- Use `If-Match` when updates require optimistic concurrency.
- Use idempotency/operation IDs for hard-to-reverse side effects.
- Never "retry under the new default" after a timeout when the previous outcome is unknown.

ETags help control resource versions, yet **do not automatically resolve changes in the meaning of null**.

## 26. Full case study: Order API evolving through three changes

### 26.1. Initial v1 contract

The Order API has:

~~~json
{
  "id":"ORD-81",
  "status":"processing",
  "deliveryNote":null,
  "notificationsEnabled":true
}
~~~

Rules:

| Field | Contract v1 |
| --- | --- |
| `status` | Closed enum: `created/processing/completed/cancelled` |
| `deliveryNote` | Required nullable; `null` means "no note yet" |
| `notificationsEnabled` | May be omitted in create request; defaults to **true** |

Consumers:

- Mobile App v1 parses status with a closed enum.
- Warehouse v1 ships when status = processing.
- Reporting v1 reads historical events, inferring missing notification flag as true.
- Admin Web v1 uses JSON Merge Patch to clear `deliveryNote` with null.

### 26.2. New business requirements

Product wants to:

1. Add `awaiting_review` before an order can ship.
2. Default to **not sending notifications** for a new experiment.
3. Distinguish a **missing** note from a note **hidden** for privacy.

Rushed change:

~~~json
{
  "id":"ORD-81",
  "status":"awaiting_review",
  "deliveryNote":null,
  "notificationsEnabled":false
}
~~~

Three risks arise:

- Mobile v1 encounters an unknown enum and may crash.
- Old create requests omitting `notificationsEnabled` now yield a different decision.
- `deliveryNote:null` can mean both "none yet" and "redacted", causing consumers to misinterpret it.

### 26.3. Migration design

**Step A — Open reading capability:**

- Mobile/warehouse update parsers so unknown → do not ship.
- Backend authorization always checks valid state before shipping.
- Reporting supports event versions.
- Schema/data store accepts the new status, though writers do not emit it widely yet.

**Step B — Keep old default on v1:**

- `POST /v1/orders` with omitted notifications keeps default true.
- Experiment clients send explicit false or use v2/capability contract.
- Operation records store normalized intent so retries never change meaning.

**Step C — Represent note clearly:**

~~~json
{
  "deliveryNoteInfo":{
    "availability":"redacted"
  }
}
~~~

or a tagged model tailored to authorized visibility, instead of redefining `deliveryNote:null`.

**Step D — Canary producer:**

- Emit `awaiting_review` to upgraded clients/tenants.
- Monitor parse errors, blocked actions, queues/DLQs, and compatibility metrics.
- Never map this status to `processing` if that would cause the warehouse to auto-ship.

**Step E — Version and contract:**

- Publish clear v2 schema/default/null semantics.
- Maintain v1 per support policy, deprecating with a timeline.
- Reconcile historical data before removing old fields.

### 26.4. Example v2 response

~~~http
GET /v2/orders/ORD-81 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"ORD-81",
  "status":"awaiting_review",
  "deliveryNoteInfo":{
    "availability":"redacted"
  },
  "notificationsEnabled":false,
  "allowedActions":["view","contact_support"]
}
~~~

This is an **illustrative sample**; `availability:"redacted"` fits only if privacy policy permits disclosing that content was hidden. If even the existence of a note is sensitive, design the representation differently.

### 26.5. Testing business outcomes

Important assertions:

~~~text
old client + old request -> new server v1:
  effective notificationsEnabled stays true

new status awaiting_review -> warehouse old/compat mode:
  does NOT ship without authorization and known state

same idempotency key retried after rollout:
  returns same operation / same normalized intent

deliveryNote omitted vs explicit null vs redacted:
  follows documented version semantics

historical event without notificationsEnabled:
  interpreted with historical policy/version, not arbitrary current default
~~~

This is **criteria pseudocode**, not concrete test code. The goal is verifying **behavior and invariants**, not merely `200 OK` responses.

## 27. Contract testing matrix for enums, defaults, and null

Compatibility testing must run across **multiple version pairs**, caller types, and asynchronous paths. Unit testing only the new server is insufficient.

### 27.1. Version combinations

| Client/consumer | Server/producer | What must be tested |
| --- | --- | --- |
| **v1** | **v1** | Baseline preserved |
| **v1** | **v2** | Old requests keep meaning; new responses do not break old clients |
| **v2** | **v1** | New clients do not accidentally send enums/fields unknown to old servers |
| **v2** | **v2** | New functionality works properly |
| **SDK v1** | **Response v2** | Deserialization and unknown-value behavior |
| **Webhook consumer v1** | **Event v2** | Does not drop or cause wrong side effects on new enums |
| **Consumer v2** | **Stored event v1** | Old data missing fields does not receive wrong default |

Use **consumer-driven contract tests** when there are many independent consumers, paired with provider and end-to-end tests.

### 27.2. Test cases for enums

| Scenario | Outcome to verify |
| --- | --- |
| Server adds `awaiting_review` in output | Old clients do not crash or execute wrong actions |
| Generated SDK receives new enum | Deserialization matches contract; otherwise flagged breaking |
| Old input enum on new server | Still accepted with preserved meaning |
| New input enum on old server | Detected/routed by capability, not silently ignored |
| Same enum code with changed meaning | Semantic test catches violation even if schema diff is silent |
| Server rejects unknown input enum | Returns 400/422 and stable error code per contract |
| Consumer receives unknown payment state | Does not treat as succeeded/failed; reconciles |
| Consumer receives unknown auth mode | Does not fail open |
| Rename output enum | Verifies aliases/versions and migration |
| Expand enum in DB constraint | Storage actually accepts the new value |
| Webhook replays event with old enum | New consumer processes historical schema properly |
| Unknown enum telemetry | Captures client/version without leaking tokens/PII |

### 27.3. Test cases for defaults

| Input | Default v1 | Desired v2 behavior | Must test |
| --- | --- | --- | --- |
| Omitted `notifyCustomer` | true | Wants false | Client v1 still gets old behavior while v1 is supported |
| Explicit `true` | true | true | Not overwritten by default |
| Explicit `false` | false | false | Not turned into true by truthiness bug |
| Explicit `null` | Per contract | Per contract | Not treated as omitted if semantics distinguish |
| Historical record missing field | Historical policy | Do not guess under new default | Proper migration/reader version |
| Retry same operation post-rollout | Old normalized intent | Same operation | Intent does not flip due to new default |

For every case, test across **HTTP request, normalized model, persisted state, response, and event**. Testing only controller defaulting can miss an ORM or serializer re-injecting another value.

### 27.4. Test cases for null and presence

| Case | Result to verify |
| --- | --- |
| Missing optional field | Follows published omission semantics |
| Explicit null for non-nullable field | Validation error, no silent coercion |
| Explicit null for nullable field | Accepted with proper meaning |
| Empty string/array/object | Not confused with null/missing |
| `false` and `0` | Not overwritten by falsy-default bug |
| Required nullable field omitted | Rejected by schema/runtime per contract |
| Optional non-null field sent as null | Rejected if type forbids null |
| Merge Patch null | Removes member per JSON Merge Patch semantics |
| JSON Patch replace null | Sets literal null when schema allows |
| JSON Patch remove | Deletes member at specified path |
| PUT omission | Preserves full-replacement semantics |
| GET response null ↔ omitted | Consumers do not equate them if contract distinguishes |
| Unauthorized field hidden | Does not substitute fake default or leak existence |

### 27.5. Intentional failure injection during rollout

One scenario:

~~~text
Given server instances v1 and v2 share a deployment
and an old client omits notifyCustomer

When the old client retries the same operation using the same key
and traffic reaches different server versions

Then:
    server keeps the original normalized business intent
    no second notification operation is created
    no silent change from true to false occurs
    result is discoverable by operation ID
~~~

Another scenario:

~~~text
Given Order status v2 adds awaiting_review
and a warehouse consumer supports only v1 values

When a message with awaiting_review arrives

Then:
    warehouse does not ship automatically
    message follows documented compatibility/quarantine policy
    telemetry identifies consumer version and unknown code
~~~

These assertions verify **true business behavior**, not just whether the parser threw an error.

## 28. Common mistakes when evolving contracts

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| "Adding output enums is always backward compatible" | Closed-enum clients crash or misbehave | Test old consumers against new producers |
| "Enum is a string so adding values is definitely safe" | Parsers have schema validation/closed generators | Specify extensible vs closed contract |
| Mapping unknown status to completed | Wrong shipments/payments | Fail safe, look up and reconcile |
| Silently mapping unknown input to nearest value | Altered business effect | Reject unsupported input |
| Changing enum meaning while keeping same string | Schema passes, semantics break | New code/field/version |
| Renaming enum without aliases or v2 | Old clients cannot parse | Expand–migrate–contract |
| Updating only OpenAPI, forgetting DB constraints | Server runtime writes fail | Migrate storage/SDKs/indexes |
| Changing default true to false without changing contract | Old clients behave differently with identical requests | Explicit opt-in or versioning |
| Thinking JSON Schema default auto-populates objects | Schema and runtime diverge | Implement/test normalization explicitly |
| Assuming DB, ORM, and API defaults match | Stored data differs from returned data | Test full stack |
| Using `value || default` for booleans/numbers | False/0 get overwritten | Proper presence or nullish semantics |
| Equating missing and null | Cannot distinguish preserve/clear/unknown | Clear schema and operation semantics |
| Switching JSON Merge Patch to "null = literal null" | Silently changes patch contract | Media type/version, JSON Patch if needed |
| Pasting OAS 3.0 `nullable:true` into OAS 3.1 unchecked | Toolchains interpret differently | Use version-appropriate types/schemas |
| Believing `required` means non-null | Broken type/presence validation | Check required separately from nullability |
| Non-null response changing to null | Client NPEs or logic bugs | Compatibility testing |
| Defaulting omitted consent to true | Privacy/user-intent violation | Explicit consent/unknown |
| Assuming caches/queues hold no old enums | Consumers still see mixed versions | Handle retention, replay, caches |
| Enabling writer feature flag before readers | Old clients hit unreadable data | Expand readers first |
| Testing only new clients against new servers | Misses mixed deployments | Two-way v1/v2 matrix |
| Parsing succeeded is good enough | Business decisions remain wrong | Behavioral invariants and canaries |
| Using new enum as admin permission without changing authz | Privilege escalation | Separate action/scope checks |

## 29. Scenario exercises with suggested solutions

### Exercise 1 — Adding a pending-review status

Server used to emit `pending/succeeded/failed`, now adds `manual_review`. Old client uses `status !== "failed"` to permit shipping. Is it compatible?

**Hint:** Unsafe. The new value passes the condition and may ship prematurely. Clients need an allowlist of shippable statuses and the server must enforce permissions/state on execution.

### Exercise 2 — Input vs output

New server accepts `refundReason:"courtesy"` yet does not emit it in any response. Are old clients broken simply because the server accepts more input?

**Hint:** Usually no if old inputs keep their semantics. Yet new clients sending `courtesy` to old servers will be rejected; needs capabilities/rollout.

### Exercise 3 — Renaming enum codes

API immediately changes `processing` to `in_progress` in all responses. SDK v1 has only `PROCESSING`. What happens?

**Hint:** SDK may throw or map to null; this is an output breaking change if the old contract was closed. Needs versioning/adapters or upgrading readers first.

### Exercise 4 — Unknown value and payment status

Client receives `paymentStatus:"needs_reconciliation"` yet understands only `succeeded/failed/pending`. Should it treat it as failed and retry payment with a new key?

**Hint:** No. Funds may already be captured; keep the same operation, query/reconcile per contract, and never create a second charge.

### Exercise 5 — Default changes without request changes

Client sends `{"orderId":"ORD-81"}`. Previously the server sent emails automatically; after an update it stops sending. Is there a breaking change?

**Hint:** It can be behaviorally breaking if clients relied on the old default, even though body/schema did not change.

### Exercise 6 — JSON Schema default

Schema declares `"default":true` and client sends `{}`. Do standard validators automatically inject `"notifyCustomer":true`?

**Hint:** No. `default` is an annotation; runtime defaulting must be explicitly implemented/configured and tested.

### Exercise 7 — `false` turned into `true`

Code `const enabled = input.enabled || true` receives `{"enabled":false}`. What is the effective value, and how should it be fixed?

**Hint:** Returns true because false is falsy. Use a presence check or `??` if the contract treats nullish as omitted.

### Exercise 8 — Missing vs null

JSON Merge Patch PATCH has body `{"nickname":null}`. Does it store literal null in the target?

**Hint:** No; for object members, null in JSON Merge Patch removes the member. To set literal null, use JSON Patch replace per schema.

### Exercise 9 — Required nullable

Schema has `required:["reviewReason"]` and `reviewReason.type:["string","null"]`. Is body `{}` valid? What about `{"reviewReason":null}`?

**Hint:** Empty body is invalid because the field is missing; body with explicit null is valid under those two constraints.

### Exercise 10 — Response drops field

Previously the server always returned `"trackingNumber":null` before issuance; now it omits `trackingNumber` completely. Client v1 always accesses the field. Could this be breaking?

**Hint:** Yes, if clients/contracts require presence. Omitted is not equivalent to null by default.

### Exercise 11 — Historical consent

Database has legacy customer rows without `marketingConsent`. The new server defaults it to true. What is the problem?

**Hint:** No evidence of user consent; privacy violation risk. Use `not_collected/unknown` and a proper consent flow.

### Exercise 12 — Old event meets new consumer

Consumer v2 replays a v1 event lacking `notifyCustomer`. Should it apply the newly changed v2 default to simulate the historical decision?

**Hint:** No. Event schema/policy version or historical normalized value is needed to avoid misinterpreting history.

### Exercise 13 — Assigning new meaning to null

In response v1, `riskReason:null` meant "no risk"; in v2 it can also mean "risk hidden". Can the same field be kept without changing the contract?

**Hint:** Better not. Semantic ambiguity; use a tagged representation/different field or version, ensuring sensitive data is not leaked.

### Exercise 14 — Adding enum to database

Application v2 supports `awaiting_review`, yet the DB constraint still allows only the four old statuses. API unit tests pass, yet production fails. Why?

**Hint:** The DB schema is also part of the system contract. Expand constraints/migrate storage before writers emit the new value.

### Exercise 15 — New request hitting old server

Server v2 supports `notificationPreference`, yet some v1 nodes are not yet deployed. Client v2 sends the new field everywhere. What can go wrong?

**Hint:** Server v1 may reject unknown properties or silently ignore them, leading to unfulfilled instructions. Roll out server readers first, or use capabilities/controlled routing.

### Exercise 16 — Testing only JSON comparison

QA verifies `GET` returns valid schemas in both v1 and v2 without testing the shipping workflow. Is that enough to declare the new enum compatible?

**Hint:** No. Behavioral contract tests are needed: old clients must not ship on unknown, plus business invariants and consumer-specific logic.

### Exercise 17 — PATCH empty array

Client sends Merge Patch `{"tags":[]}`. Should this be treated like omitted `tags`?

**Hint:** No. An empty array is an explicit value and usually replaces all tags with an empty array; omitted leaves the member untouched.

### Exercise 18 — Rollout via alias

Server accepts both `processing` and `in_progress` on input, yet always emits `processing` in v1 output. Can this be a reasonable compatibility strategy?

**Hint:** Yes, if both codes share exact meaning, the server normalizes internally, and a clear deprecation plan exists. Never alias if the new meaning differs.

## 30. Checklist before changing enum, default, or null semantics

- [ ] Identified **producer/consumer** for requests, responses, webhooks, and events.
- [ ] Built **old client → new server** and **new client → old server** matrix; did not test only v2/v2.
- [ ] Verified whether enums are **closed** or **extensible** per published contract.
- [ ] Checked generated SDKs/parsers across supported consumer versions.
- [ ] When producers add output enums, consumers have **unknown-safe behavior** and appropriate telemetry.
- [ ] Unknown values never auto-map to **success, failed, or granted permissions** without evidence.
- [ ] Server **never silently accepts** unknown input enums as another action.
- [ ] Never redefined a published enum code without migration/versioning.
- [ ] Rename/remove/merge/split enum plans include safe mapping and historical data handling.
- [ ] Reviewed DB constraints, search indexes, analytics, webhook receivers, and DLQs.
- [ ] Defaults are defined **per operation** and enforced/tested at runtime, not merely annotated as `default` in schema.
- [ ] Changing defaults of optional request fields is treated as a **potential behavioral change**, even with unchanged schemas.
- [ ] Old clients omitting fields still get appropriate semantics under supported contracts.
- [ ] Consent, permissions, payments, currencies, and security fields have no dangerous implicit defaults.
- [ ] Distinguished **missing, null, empty string, empty array, false, 0**.
- [ ] Eliminated truthiness fallbacks that overwrite explicit false/0.
- [ ] Checked JSON Schema `required` and nullability separately; `default` is not treated as mandatory auto-fill.
- [ ] OpenAPI 3.0/3.1 nullable syntax matches toolchain.
- [ ] Published null semantics per field across **POST, PUT, PATCH, and responses**.
- [ ] For `application/merge-patch+json`, accounted for null = delete member; for JSON Patch, separated replace null and remove.
- [ ] Evaluated client risk when previously non-null responses become nullable, or required becomes omitted.
- [ ] Followed **expand → migrate → contract**: readers/storage prepared before writers.
- [ ] New clients do not send features unsupported by old servers during mixed deployments.
- [ ] Provided versioning/capabilities/feature flags when changes cannot remain compatible within one contract.
- [ ] Capabilities are never used to replace **authentication/authorization**.
- [ ] Caches, operation retries, idempotency, and event replays use the right semantics/versions.
- [ ] Monitored parse errors, unknown enum frequency, 4xx, DLQs, and business errors during canary.
- [ ] Prepared migration guides, deprecation policies, and tests with **legacy records**.
- [ ] Executed schema validation, consumer-driven contract tests, and **behavioral end-to-end tests**.
- [ ] Did not claim compatibility solely because JSON parses or OpenAPI diff is unchanged.

---

**Key takeaway:** In an API contract, **enums, default values, and `null` all carry semantics**, not just JSON syntax details. Adding an enum in a **response** can break old clients with closed parsers or logic; adding an enum in a **request** can be safe for old clients yet fail when new clients hit old servers. Changing **defaults** can alter the behavior of identical omitted-field requests even with zero schema changes. **Missing, null, empty, false, and zero** must each be defined explicitly; JSON Merge Patch uses null to **remove a member**, whereas JSON Patch can **set literal null**. Evolve contracts via **expand → migrate → contract**, test both version directions, guard permissions and business invariants, and declare a change compatible only when **old consumers still interpret it correctly or reject safely** — not merely when HTTP responses remain syntactically valid.
