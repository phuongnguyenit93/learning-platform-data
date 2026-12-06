# Adding Fields, Adding Endpoints, and the Limits of Safe-Change Assumptions

An API that already has users is rarely allowed to stand still. Product teams need to add data fields, publish new endpoints, support additional order statuses, or expand filtering capabilities. These changes are often called **additive changes** — additions that do not intentionally remove or modify existing parts. Consequently, they are often assumed "safe" and deployable without bumping the API's major version.

Yet **"additive-only" does not mean "every old client continues working properly"**. A client may use a JSON parser that rejects unknown fields; OpenAPI-generated code may map enums to closed lists; a new field may have a default value that alters order-creation behavior; a new endpoint may collide with an existing dynamic route; or a sensitive field may end up in logs/caches before consumers update their policies. Compatibility must be verified against the **actual behavior of each consumer**, not just the line count of a schema diff.

The lesson **"Adding Fields, Adding Endpoints, and the Limits of Safe-Change Assumptions"** belongs to the chapter **Contract Evolution, Versioning, and Compatibility** of the `INTEGRATION_API_FUNDAMENTALS` module. This module builds the foundation for designing APIs as **communication contracts between systems**: data exchange, request–response, HTTP, errors, versioning, security, reliability, and performance. We will use B2B order integration scenarios to evaluate changes that appear non-breaking on the surface.

**Key takeaway:**

> A change is considered compatible only when **clients within the supported scope can still send old requests, interpret new responses, and achieve correct business outcomes** under the published conditions. Accepting a change safely does not come from the keyword "optional" or from increasing the number of endpoints; it comes from contracts, parser/SDK behavior, operational dependencies, and testing.

After this lesson, you will be able to:

1. Distinguish **structural additions** from **semantic and behavioral compatibility**.
2. Assess the impact of adding response fields, adding optional inputs, adding enum values, and adding nested objects.
3. Identify risks from `unknown fields`, `null`, defaults, data types, validation, and client code generation.
4. Analyze adding endpoints considering route precedence, auth, rate limits, caching, versioning, and documentation.
5. Use compatibility matrices, OpenAPI diffs, contract tests, and consumer-driven tests to reduce risk.
6. Plan rollouts, observability, and rollbacks for an API change across multiple systems.
7. Know when to add endpoints/fields within the same version and when capability opt-in, a new version, or migration is required.

## 1. "Compatibility" always has a direction and a target

The phrase "the new API is compatible with the old API" is incomplete without stating who produces and who consumes the data.

An integration system typically looks like:

~~~mermaid
flowchart LR
    C1["Client v1"] --> G["API Gateway"]
    C2["Client v2"] --> G
    G --> S["Orders API v2"]
    S --> D[("Orders DB")]
    S --> E["Webhook/Event consumers"]
~~~

During deployment, several combinations may coexist simultaneously:

- Old clients calling the new server.
- New clients reaching an old server because deployment regions are not yet synchronized.
- Server and client sharing **the same nominal schema** while running different parsers or business logic.
- An intermediary application forwarding data to another service with its own validation rules.
- Webhook receivers lagging weeks behind the provider in updates.

Therefore, ask by interaction pair:

| Interaction pair | Question |
| --- | --- |
| Client v1 → Server v2 | Does the new server still understand old requests and return responses old clients can handle? |
| Client v2 → Server v1 | Does the new client account for environments where the server does not yet support the new field/endpoint? |
| Server v2 → Webhook consumer v1 | Does the old consumer accept the new event payload? |
| Gateway config v1 → Backend v2 | Do routing/auth/caching/timeouts actually let the new request through? |
| Old SDK → New contract | Do deserializers, validators, enum switches, and exception mappings remain valid? |

**Backward compatibility** generally refers to old consumers continuing to work with a new provider. **Forward compatibility** generally refers to consumers designed to tolerate extensions they do not yet recognize. How far each holds depends on the protocol and agreed support scope.

## 2. Structural additions and actual compatibility are different

Suppose the API initially returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_517",
  "status": "confirmed",
  "totalAmountMinor": 350000
}
~~~

After a release, the response adds:

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "totalAmountMinor": 350000,
  "fulfillmentChannel": "partner-warehouse"
}
~~~

In terms of **JSON object shape**, the server merely added one key. For a client that ignores unknown keys, the change usually has no impact. However, a client might:

- Deserialize into a class configured with `failOnUnknownProperties=true`.
- Validate responses against a schema with `additionalProperties: false`.
- Compare the entire JSON against a fixed string or golden snapshot.
- Compute an HMAC/hash over the full body under a contract forbidding changes.
- Log every field without a masking policy.
- Map generic JSON into a database with a fixed number/limit of columns.
- Render all arbitrary properties without escaping content.

Thus, safety requires evaluating both the **published contract** and **real consumers**. If the old contract **mandates exactly three fields and rejects any others**, adding a field can be a breaking change; you cannot simply demand that clients "be flexible" after shipping.

### Three evaluation levels

1. **Structural:** do JSON/OpenAPI types, required/optional fields, and paths remain valid?
2. **Behavioral:** do the same old requests still produce the same meanings and valid side effects?
3. **Operational/security:** do response size limits, quotas, authorization, logging, caching, latency, errors, and deployment still fit?

Passing only the structural level is **not enough** to claim end-to-end compatibility.

## 3. Quick matrix: which changes are usually safe?

| Change | Default assessment | Key conditions/risks |
| --- | --- | --- |
| Add non-required **response field** | Usually compatible | Consumers allow unknown fields, do not depend on exact body |
| Add **optional request field** | Usually compatible | Old requests keep same semantics/default; old servers may reject new field |
| Add a completely new endpoint | Usually compatible | Does not collide with existing routes, auth, cache, resource limits, methods/URIs |
| Add field to request **required list** | Usually breaking for old clients | Old clients do not send the field |
| Add enum value in response | Can be breaking | Exhaustive switch, strict enum decoder |
| Expand accepted enum in request | Usually compatible with old requests | Yet old servers may reject new clients; semantics must be clear |
| Add field with default altering side effects | Can be breaking | Old requests create resources under new behavior |
| Change field from nullable to non-null | Can be breaking | Old responses had null; client/server expectations differ |
| Change non-null response to nullable | Usually breaking | Old clients dereference directly |
| Change field meaning, currency unit, timezone | Semantically breaking | Schema may look identical while data is wrong |
| Add new HTTP status code | Can be breaking | SDK/error handler branches are closed over statuses |
| Add stricter validation error | Can be breaking | Previously valid old requests get rejected |
| Add lower limit | Can be breaking | Previously valid requests receive `413`/`429` |
| Add response header | Usually compatible | Yet cache/cookie/security semantics may change |
| Add supported query parameter | Usually compatible | If it does not alter defaults/filters/sorting of old requests |
| Add webhook event type | Can be breaking | Receivers reject unknown events, saturating retries/DLQ |

**This is a screening matrix**, not an automatic versioning rule. Compatibility still depends on committed standards, languages, SDKs, and consumer behavior.

## 4. New response fields: do clients accept unknown parts?

A JSON object response can add properties over time **if the contract permits**. Clients should parse the fields they need and ignore unknown fields when appropriate for the data model.

### Contract-tolerant consumer

~~~python
def parse_order(body: dict) -> dict:
    required = ["id", "status", "totalAmountMinor"]
    for key in required:
        if key not in body:
            raise ValueError("Missing required field: " + key)
    return {
        "id": str(body["id"]),
        "status": str(body["status"]),
        "totalAmountMinor": int(body["totalAmountMinor"]),
    }
~~~

This snippet illustrates **selecting only known fields**, not a production validator: stronger type/domain policy checks are needed, and arbitrary strings must not be accepted for every field.

### Strict consumer under the old schema

~~~json
{
  "type": "object",
  "required": ["id", "status", "totalAmountMinor"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"},
    "totalAmountMinor": {"type": "integer"}
  },
  "additionalProperties": false
}
~~~

With a JSON Schema validator enforcing `additionalProperties: false` as above, adding `fulfillmentChannel` can cause the response to be rejected.

**Never claim "it's standard JSON so clients must ignore unknown fields."** JSON defines data syntax, whereas rejecting/allowing unknown properties comes from the application's schema and parser.

### A well-evolvable contract should specify

- Which response objects are allowed to contain unknown fields?
- Is a new field optional because not every resource has it, or because rollout is incomplete?
- Are clients allowed to rely on field absence to make business decisions?
- Is there schema versioning or capability negotiation?
- Which clients are guaranteed compatibility, and for how long?

## 5. Request and response are asymmetric in extensibility

Adding a field to a **response** and adding a field to a **request** do not carry the same risk.

### Server adds a response field

Server v2 sends new data to client v1. Main question: can client v1 parse a body with more fields?

### Server accepts an optional request field

Server v2 receives a request from client v1 **without the new field**. Main question: does server v2 still accept the old input and preserve default behavior?

~~~json
{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}]
}
~~~

Client v2 can add:

~~~json
{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}],
  "deliveryPreference": "evening"
}
~~~

If server v1 uses a strict request schema, **client v2 → server v1** may receive `400`/`422` because `deliveryPreference` is unknown. That is a **forward deployment compatibility** issue. Therefore, the server must usually support the new field before clients begin sending it routinely.

### Do not ignore every unknown request field by default

In requests, ignoring a field sent by a client can cause **silent failure**:

~~~json
{"shippingAddressId":"addr_17","requireSignatureOnDelivery":true}
~~~

If an old server ignores `requireSignatureOnDelivery` and creates an order that does not require a delivery signature, the customer's safety requirement is not enforced even though the API returns 201.

Thus, a **strict unknown request fields** policy can be the right choice to prevent clients from believing an instruction took effect when it did not. Responses usually have stronger reasons to tolerate unknown fields, but **the decision must be explicit per direction**.

## 6. Does "Optional" speak to syntax or semantics?

A field omitted from a schema's `required` list may be **syntactically optional**: the client is allowed to omit it. Yet you still need to answer:

- When the field is absent, what does the server do?
- When the field is `null`, does that differ from being absent?
- When the field is an empty string, 0, or false, how is it handled?
- Is there a default, and does the default live in the contract or only in code?
- Can this value change after the resource is created?
- Must new clients send it even though the schema says optional?
- Can it be inferred from another field or inherited from a tenant policy?
- On rollback, does the default stay the same?

Example of an optional addition:

~~~json
{
  "customerId": "cus_104",
  "notifyCustomer": false
}
~~~

If old requests lacked `notifyCustomer` and the system previously **did not send notifications**, but after rollout the server defaults it to `true`, old requests now trigger a new side effect. This is **breaking behavior**, even though `notifyCustomer` is optional.

### Defining defaults on both sides

| Case | Expected behavior per contract |
| --- | --- |
| Field absent | Preserve historical or published behavior |
| Field `null` | Not necessarily the same as absent |
| Field `false` | Intentional value, not treated as missing |
| Field `0` | May be valid or invalid depending on domain |
| Field `""` | May be an empty value, needs validation |
| Unsupported field | Reject clearly or negotiate, avoid silent ignoring |

**An optional field is safe only if its behavior when absent is also compatible.**

## 7. Distinguishing absent, null, empty, and default

The following four inputs differ:

~~~json
{}
~~~

~~~json
{"deliveryNote": null}
~~~

~~~json
{"deliveryNote": ""}
~~~

~~~json
{"deliveryNote": "Deliver after 6 PM"}
~~~

In a resource-creation API, the contract may choose:

- **Absent:** apply default or leave unset.
- **Null:** clear/no value, or reject.
- **Empty string:** store empty string, or reject.
- **Non-empty string:** apply valid value.

Especially with `PATCH`, the distinction is critical.

### JSON Merge Patch has its own rules

Under `application/merge-patch+json` semantics, an absent field leaves the target field untouched; a `null` field generally signals **removing the member** from the target object, rather than simply "assigning null" in every case.

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Content-Type: application/merge-patch+json

{"deliveryNote": null}
~~~

An API using JSON Patch `application/json-patch+json` represents operations differently. Therefore, do not treat **null in a PATCH body** the same as null in POST/PUT or responses while ignoring media types.

### OAS 3.0 and 3.1 represent null differently

OpenAPI 3.0 commonly uses:

~~~yaml
type: string
nullable: true
~~~

OpenAPI 3.1 follows JSON Schema 2020-12 and can use:

~~~yaml
type: [string, "null"]
~~~

Do not swap syntax across specification versions without verifying tooling support. In both cases, **nullable does not make a field implicitly optional**, and `required` does not automatically forbid null.

## 8. Adding a field that old clients can misinterpret

Suppose the old response is:

~~~json
{"id":"ord_517","status":"confirmed","priceMinor":350000}
~~~

The server adds:

~~~json
{
  "id":"ord_517",
  "status":"confirmed",
  "priceMinor":350000,
  "discountMinor":20000
}
~~~

If `priceMinor` previously meant **the payable amount after discount**, but the new server starts treating `priceMinor` as the **pre-discount price** and expects clients to subtract `discountMinor`, this is no longer an additive change. Old clients will collect the wrong amount.

A new field **must not be used to silently redefine an old field**.

Other examples:

- Adding `timezone` and then changing `scheduledAt` from UTC to local time.
- Adding `currency` and then changing `amount` from cents to major currency units.
- Adding `statusDetail` while changing `status="complete"` to mean "received for processing".
- Adding `active` and causing an old GET endpoint to filter only active records by default.
- Adding `version` and then requiring `If-Match` on all old PATCH requests without a compatibility path.

**Semantic preservation** is a prerequisite before calling a change additive-safe.

## 9. Sensitive new fields can create security bugs

Initial response:

~~~json
{
  "id": "cus_104",
  "displayName": "B2B Customer"
}
~~~

Server adds:

~~~json
{
  "id": "cus_104",
  "displayName": "B2B Customer",
  "personalEmail": "customer@example.com"
}
~~~

Even if the client does not use `personalEmail`, adding the field can cause:

- Gateways/CDNs to cache responses containing PII under the old key.
- Client SDKs to log the entire body into telemetry.
- Data warehouses to ingest full JSON without PII classification.
- The field to be returned to roles without corresponding permission.
- OpenAPI/generators to expose accessors that spread the data further.
- Violations of personal data retention and export/delete policies.

Therefore, **adding a field** requires security/privacy review, field-level authorization, log redaction, cache policy review, and data classification, especially for multi-tenant resources.

Do not assume that because a response is authenticated at the route level, every added field may be returned to every principal allowed to read that route.

## 10. Adding request fields must pair with validation and authorization

An endpoint `POST /v1/orders` previously allowed:

~~~json
{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}]
}
~~~

Product wants to add:

~~~json
{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}],
  "requestedDiscountPercent": 15
}
~~~

The new field needs more than numeric type and `0..100` range validation. The service must know:

- Does the caller have permission to set discounts themselves?
- Does the discount exceed the tenant's contract?
- Is special approval or a specific role required?
- Does it alter price/side effects when absent?
- Can this field suffer mass assignment onto sensitive entities?
- When server v1 ignores this field, might client v2 mistakenly think the discount was applied?

A schema-valid request is not necessarily authorized to execute. **Field-level and business authorization** is the responsibility of a backend with full context.

### Allowlist model

~~~python
def build_order_create_command(body, principal):
    allowed = {"customerId", "items", "deliveryPreference"}
    unknown = set(body) - allowed
    if unknown:
        raise ValidationError("Unsupported request properties")

    if "requestedDiscountPercent" in body:
        raise ForbiddenOrUnsupportedFieldError()

    return validate_and_authorize_order_command(body, principal)
~~~

This code is **illustrative**, not production design: permission checks vary by role, business policy, and rollout flags. It shows that you should not automatically bind every new incoming field onto record attributes just because a client sent it.

## 11. Adding nested properties: watch out for closed objects and data invariants

An old response contains a nested object:

~~~json
{
  "id": "ord_517",
  "shipping": {
    "carrier": "fast-express",
    "trackingId": "trk_901"
  }
}
~~~

Later, `shipping.estimatedDeliveryAt` is added:

~~~json
{
  "id": "ord_517",
  "shipping": {
    "carrier": "fast-express",
    "trackingId": "trk_901",
    "estimatedDeliveryAt": "2026-12-01T09:00:00Z"
  }
}
~~~

If the client allows top-level object extension yet is **strict on the nested `shipping` object**, the change can still be rejected. Compatibility cannot be verified just by inspecting the top-level schema.

### Notable cases

- An object that was always `{}` now has fields.
- A `shipping` field changes from absent to a default object; clients may rely on presence to decide whether shipping applies.
- A response contains `meta` or `links` that clients treated as an arbitrary-key map; adding reserved keys causes conflicts.
- Using `oneOf`/`anyOf` causes clients to match a different schema branch when a new field appears.
- Adding a discriminator on a new property makes generators produce a different union type that old code cannot handle.

**Extensibility must be assessed at every structural level**, not only where the change was just added.

## 12. Changes to collections, lengths, and ordering can also break clients

An old response:

~~~json
{
  "items": [
    {"sku":"A","quantity":1},
    {"sku":"B","quantity":2}
  ]
}
~~~

The server adds a new item kind or metadata inside each element; structurally it is still an array. However:

- Clients may assume there is only one kind of item.
- Code may treat `items[0]` as the most important record.
- Larger collections may exceed memory/time limits.
- A new field may trigger different server-side sorting.
- Clients may apply exact-length validation.
- Null elements or missing element fields may break mappers.
- List APIs may return more items due to changed filter/default policies.

If an API is paginated, adding data **must not silently alter cursor, sort order, filter, or total count contracts** for the same old request.

### Do not assign arbitrary order if the contract defines none

If an API returns a list without a published order, clients should not depend on an incidental observed order. Still, if history and docs led customers to rely on consistent ordering, changing it can cause operational impact. Provide `sort` with explicit values and defaults, using a stable tie-breaker when paginating.

## 13. Adding enum values is the classic example of "additive yet breaks clients"

Initially:

~~~json
{"id":"ord_517","status":"pending"}
~~~

Client uses an enum:

~~~typescript
type OrderStatus = "pending" | "confirmed" | "cancelled";

function label(status: OrderStatus): string {
  switch (status) {
    case "pending": return "Pending";
    case "confirmed": return "Confirmed";
    case "cancelled": return "Cancelled";
  }
}
~~~

If the server adds `"on_hold"`, old code may:

- Fail to deserialize JSON because the enum parser rejects unknown values.
- Fall out of the switch with no return value.
- Incorrectly treat the new status as `cancelled` or `confirmed` in business logic.
- Accidentally disable the cancel button.
- Throw an exception and crash the entire screen.

### Designing intentionally extensible enums

One strategy is to add an `unknown` state or keep the raw value:

~~~typescript
type KnownOrderStatus = "pending" | "confirmed" | "cancelled";

type ParsedOrderStatus =
  | { kind: "known"; value: KnownOrderStatus }
  | { kind: "unknown"; raw: string };

function parseStatus(raw: string): ParsedOrderStatus {
  const known = ["pending", "confirmed", "cancelled"];
  return known.includes(raw)
    ? { kind: "known", value: raw as KnownOrderStatus }
    : { kind: "unknown", raw };
}
~~~

This is an **illustrative example of a client tolerating new enums**; business decisions must still remain safe: an unrecognized status **must never automatically authorize writes, payments, deletions, or refunds**.

### Request and response enums have different directions

- **Expanded response enum:** new servers may emit new values that break old readers.
- **Expanded request enum:** new servers accepting additional values usually do not break old requests; however, client v2 sending that value to server v1 may get `400`/`422`.
- **Changing old value meanings:** usually breaking even without adding/removing enum members.

Do not claim every enum change is safe just because the new value was not in old payloads; upon rollout, the server might start emitting it immediately for existing resources.

## 14. Adding workflow states without breaking integration behavior

A job API initially returns:

~~~text
queued → running → completed
queued → running → failed
~~~

Later, it adds:

~~~text
queued → running → waiting_external → running → completed
~~~

Structurally, the server only added enum value `waiting_external`. Yet old clients may:

- Poll forever because they only recognize `queued`/`running` as non-terminal and `completed` as terminal.
- Treat the unknown value as an error and create a new job.
- Interpret `waiting_external` as `failed`, showing a wrong message.
- Fail to back off polling intervals properly.
- Disable the cancel button because the status is outside the handled set.

An evolution path:

1. Publish upfront that statuses may gain new values, with **unknown-state rules**.
2. Expose a stable **`terminal`** or `resultAvailability` field if appropriate.
3. If the new status alters business outcomes, consider versioning/capabilities.
4. Test old SDKs with bodies containing the new status.
5. Do not force old clients to infer behavior they were never designed for.

**Do not add Boolean `terminal=false` and assume old clients will read it**: old clients do not know that field exists, so compatibility still needs evaluation.

## 15. Adding a new endpoint can collide with old routes

Suppose the API currently has:

~~~text
GET /v1/orders/{orderId}
~~~

The server adds:

~~~text
GET /v1/orders/search
~~~

By design, the new endpoint looks independent. However, a gateway/router may route `/v1/orders/search` as `orderId="search"`, especially when route matchers or precedence are unclear.

Another collision:

~~~text
GET /v1/users/{userId}
GET /v1/users/me
~~~

If `userId` allowed the string `"me"`, adding `/me` changes how the URI was previously interpreted. A client using a real user whose ID is `me` would get routed to the new endpoint.

### Ways to reduce risk

- Inspect route tables and precedence rules, not just OpenAPI.
- Avoid reserved-word collisions in path parameters, or add pattern constraints if appropriate.
- Clearly distinguish **static paths** from **parameter paths** before deploying.
- Test both new routes and old dynamic routes with edge-case values.
- If valid resource IDs can match a static segment, consider a non-ambiguous URI rather than silently changing precedence.
- Check URL decoding, encoded slashes, and proxy/gateway normalization.
- Never let a new route accidentally bypass authentication or tenant policies.

### Another example: methods and trailing slashes

~~~text
POST /v1/orders/{id}/confirmations
POST /v1/orders/{id}/confirmation
GET  /v1/orders/{id}/confirmations/
~~~

A new route similar to an old one may be normalized differently by the gateway than the backend, producing `404`/`405` or policy mismatches. Test end-to-end with exact methods, paths, trailing slashes, and encodings.

## 16. A new endpoint will not work if the gateway lacks the matching contract

Adding a controller in a service does not guarantee the API is properly published. Systems typically have:

~~~mermaid
flowchart LR
    C["Client"] --> W["WAF / Edge"]
    W --> G["API Gateway"]
    G --> S["Orders Service"]
    S --> D[("Database")]
    G -.-> T["Auth / Rate / Metrics"]
~~~

The gateway may require configuration for:

- Route/method allowlist.
- OAuth audience/scopes or API key policies.
- Reliable tenant identity propagation.
- WAF, header/body limits, and content-type constraints.
- Per-operation rate limits/quotas.
- Timeouts, retries, request buffering, and upstream routing.
- Cache policy and response headers.
- CORS/preflight if called from browsers.
- Observability: route templates, metrics, and logs.
- Error mapping for `401/403/404/405/413/429/503/504` per contract.

If an API adds `POST /v1/export-jobs` yet forgets quota limits, the new endpoint can consume massive resources even though old endpoints did not change. If it forgets scopes, it can let unauthorized callers create exports.

**A new endpoint can leave old client code untouched while still causing security or availability incidents on shared infrastructure.**

## 17. How does adding a new endpoint affect shared resources?

For example, the server adds:

~~~http
POST /v1/orders/bulk-import HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "orders": [
    {"customerId":"cus_104","items":[{"sku":"A","quantity":1}]}
  ]
}
~~~

If the new endpoint sends heavy writes to the same DB/queue as existing `GET /orders/{id}` and `POST /orders`, the old APIs may experience:

- Lock contention and higher transaction latency.
- Connection pool exhaustion.
- Retry storms when imports slow down downstream systems.
- Unallocated shared quotas/rate limits.
- Altered update ordering or pressure on event subscriptions.
- Backpressure causing old endpoints to return `503` or `504`.

Therefore, **having no path conflict is not enough to call adding an endpoint "zero impact on old clients"**. Performance, capacity, and isolation must be evaluated.

Controls:

1. Per-operation rate/concurrency limits.
2. Bulkheads or dedicated worker pools for batches.
3. Load testing and checking p95/p99 latency of old endpoints.
4. Per-tenant quotas so one partner cannot exhaust shared capacity.
5. Limiting fan-out and enforcing retry budgets.
6. Percentage rollouts, canaries, and rollback plans.

## 18. How does OpenAPI represent optional fields and enums?

OpenAPI 3.0.3 example:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.2.0

components:
  schemas:
    Order:
      type: object
      required:
        - id
        - status
        - totalAmountMinor
      properties:
        id:
          type: string
        status:
          type: string
          enum: [pending, confirmed, cancelled]
        totalAmountMinor:
          type: integer
          format: int64
        fulfillmentChannel:
          type: string
          description: >
            New response field; may be absent on older resources
            or before rollout completes.
      additionalProperties: true

    CreateOrder:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
              quantity:
                type: integer
                minimum: 1
        deliveryPreference:
          type: string
          enum: [standard, evening]
          description: >
            When absent, behavior matches the previously
            published standard default.
      additionalProperties: false

paths:
  /v1/orders:
    post:
      summary: Create order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Order created

  /v1/orders/{orderId}:
    get:
      summary: Read order
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
~~~

Key points to understand:

- `required` sits on the schema object, not inside individual properties.
- `additionalProperties: true` is an extensibility policy **declared on a specific object**; do not blindly set it to true everywhere and drop validation.
- `additionalProperties: false` on requests rejects unsupported fields, preventing silent ignores.
- Default/absence descriptions must match code and contract tests.
- Response enums expected to grow frequently may need client unknown-handling strategies rather than treating `enum` as an absolutely closed list.

This excerpt lacks full security schemes, error models, versioning policies, caching, idempotency, and rate limits. OpenAPI expresses **part of a contract**, not a guarantee that runtime/gateways comply.

## 19. Do not rely on an OpenAPI diff tool alone

Comparing old and new OpenAPI specs might report:

~~~text
+ property fulfillmentChannel (optional)
+ property deliveryPreference (optional)
+ POST /v1/orders/bulk-import
No schema breaking changes detected
~~~

This is only a **structural signal**. It cannot prove on its own that:

- Java or TypeScript clients have compatible exhaustive enum switches.
- Old requests preserve the same side effects when fields are absent.
- Authz policies grant proper scopes for bulk import.
- The new endpoint does not collide with routes/regexes.
- Backend latency for old APIs does not increase due to shared pools.
- Gateway/WAF already has the new route configured.
- Webhook consumers will not face a sudden flood of events.
- Caches/telemetry properly classify new fields containing PII.
- New clients do not require the field while old servers are still running.

**Schema diff should be the first step of review**, combined with contract tests, semantic checks, operational reviews, and security reviews.

### Do not skip review just because it is a SemVer minor bump

Bumping from `1.2.0` to `1.3.0` does not automatically make changes safe. Semantic Versioning is useful when backed by **public rules** on "compatible additions" and implementations following them. Clients cannot read patch/minor versions just because the URL did not change.

## 20. Code-generated SDKs can turn small changes into large errors

Clients are often generated from OpenAPI:

- Java/Kotlin classes or sealed enums.
- TypeScript interfaces and runtime validators.
- C# DTOs and JSON deserializers.
- Swift Codable types.
- Python Pydantic/models with strict configs.
- Go structs and JSON decoding configurable as strict/lenient.

Tolerance for unknown fields or new enums **depends on runtime, configuration, and code generator**, not just the language name.

### Some failure modes

| SDK/consumer assumption | When adding field/enum |
| --- | --- |
| Strict unknown property | Response parsing fails |
| Generated enum is closed | New value causes exception/unknown |
| Exhaustive switch | Missing branch or unsafe fallback |
| Non-null generated accessor | Server returning null causes crash |
| Golden JSON full equality | Unit/snapshot tests break |
| Model re-serializes object | Unknown fields may be dropped on round-trip |
| Field name matches keyword | Generator renames field or build fails |
| New field collides with case-insensitive alias | Two keys map to one property |
| New property shares name across base/derived schema | Code generation conflict |
| Strict runtime schema validation | New contract gets rejected |
| SDK auto-retries unrecognized new codes | Wrong error/retry behavior |

### What does a more resilient client need?

- Identify which parts of responses may expand.
- Use safe unknown enum handling or version negotiation.
- Never self-grant actions when encountering an unknown state.
- Strictly validate required fields for type and semantics.
- Allow added fields where the contract promises openness.
- Test directly with **payloads from the new provider**, not only mocks built from old models.
- When round-tripping, define a policy for preserving/dropping unknown fields; never assume every serializer preserves them.

**Tolerant parsing does not mean tolerant business authorization.** A client can accept unknown fields in a response while still refusing an operation when the resource state is not understood.

## 21. Intermediary systems can drop new fields

A real-world B2B flow:

~~~mermaid
flowchart LR
    C["Mobile App"] --> G["Public Gateway"]
    G --> A["Orders API"]
    A --> B["Integration Adapter"]
    B --> P["Partner ERP"]
~~~

Suppose Orders API sends `fulfillmentChannel`. The Integration Adapter still deserializes into an old DTO and re-serializes toward the ERP:

~~~text
Orders API v2:
{ id, status, totalAmountMinor, fulfillmentChannel }

Adapter v1 receives:
{ id, status, totalAmountMinor }

Adapter v1 sends to ERP:
{ id, status, totalAmountMinor }
~~~

**The new field is lost at the forwarding layer**, even though the adapter never crashes. This is a **semantic compatibility failure**: all HTTP requests still return `200`, yet the downstream system never receives the value the new client intended.

### Two distinct types of adapters

- **Projection adapter:** forwards only a known set of fields per contract. Dropping unknown fields can be intentional and right.
- **Transparent proxy/round-trip adapter:** promises to preserve payloads. Dropping unknown fields violates its contract.

You must know which type an adapter is. Do not simply toggle serializer settings to "preserve everything", as that could leak internal fields to partners or bypass field-level authorization.

### End-to-end path testing

A contract test should inject the new field at Orders API and verify the **actual output** of key adapters/consumers, not merely assert that the backend returned the field. If multiple consumers have different mappings, each has its own support level.

## 22. Webhooks and event payloads also face additive-change limits

Initial `order.updated` webhook:

~~~json
{
  "eventId": "evt_121",
  "eventType": "order.updated",
  "resourceId": "ord_517",
  "resourceVersion": 11
}
~~~

Provider adds `changedFields`:

~~~json
{
  "eventId": "evt_121",
  "eventType": "order.updated",
  "resourceId": "ord_517",
  "resourceVersion": 11,
  "changedFields": ["shippingAddressId"]
}
~~~

If receivers allow extension fields, adding this can be safe. However:

- Receivers may validate events with a closed schema.
- Webhook signature verification may fail if an intermediate layer re-serializes/normalizes the body.
- Consumers may require `changedFields` to process events, while replayed older events lack it.
- Adding PII fields may cause logs or DLQs to store sensitive data.
- Adding new event types may cause receivers to return `400` and the provider to retry endlessly.
- Adding fields may push payload sizes past a partner's reverse proxy limit.

### Are new event types "additive" or "breaking"?

If the provider committed to sending a **closed set** and consumers must process every event, adding an event type can break old receivers. If the contract permits new types and receivers must **ack uninteresting events** after minimal auth/validation, expansion is safer.

However, a business-critical event such as `payment.refunded` cannot be silently ignored by consumers while keeping business state accurate. Sometimes you need **opt-in subscriptions**, capability/feature flags, or versioned event streams.

## 23. Compatibility with caching, ETag, and response metadata

Adding a response field can impact caching:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_517-v9"
Cache-Control: private, max-age=30

{
  "id": "ord_517",
  "status": "confirmed",
  "fulfillmentChannel": "partner-warehouse"
}
~~~

If the body changed yet the ETag remains the token of the old representation, clients sending `If-None-Match` may get `304 Not Modified` and keep using a cached body lacking the new field.

### Points to check

1. Does the ETag accurately reflect the **representation** per validator rules?
2. Does the cache key isolate tenant/principal/locale/content negotiation when needed?
3. Does `Vary` cover all headers affecting representation?
4. Does the new field make the response more private than before?
5. Might a CDN cache responses carrying `Authorization` against policy?
6. Does the schema change require invalidation or TTL adjustment?
7. Does the client have a fallback if caches serve bodies without the new field?

Never assume `ETag = resource DB version` is always right when representations change by schema or permissions without the resource version changing. A validator must match the actual representation.

### Adding headers can also change behavior

Adding `Cache-Control`, `Vary`, `Set-Cookie`, `Content-Encoding`, or `Location` can alter caching, credentials, or redirects. That is not harmless metadata; HTTP semantics and proxies must be considered.

## 24. Adding fields can change API size and cost

A list response of 100 orders, each adding a 2 KiB object, grows by roughly 200 KiB uncompressed. This affects:

- JSON serialization/deserialization time.
- Mobile bandwidth and egress costs.
- Endpoint p95/p99 latency.
- Cache entry sizes.
- Memory and CPU on constrained clients.
- Gateway or SDK payload limits.
- Logging/tracing if bodies are recorded.
- Response read duration and client deadlines.

### Simple estimation formula

~~~text
Extra response bytes ≈ number_of_items × average_new_field_size

100 items × 2 KiB ≈ 200 KiB increase before compression/overhead
~~~

Not every response has exactly 100 items; compression ratios vary. Therefore, measure **serialized bytes, transfer bytes, latency, and memory** over real payload distributions.

### Cost-reduction strategies

- Do not automatically embed large nested objects in list projections when few consumers need them.
- Provide a separate detail endpoint or published `fields`/`include` parameter where reasonable.
- Limit page sizes; keep sorting/pagination stable.
- Apply caching/ETag suited to the data and permissions.
- Expose field availability metadata instead of sending huge blobs unnecessarily.
- Test old clients on weak network conditions.

An added field can be **structurally compatible yet violate SLOs**, inducing timeouts and retries for old clients.

## 25. Adding endpoints with dedicated scopes and quotas

For example, publishing:

~~~text
GET  /v1/orders/{id}           → orders:read
POST /v1/orders                 → orders:create
POST /v1/orders/{id}/refunds    → orders:refund   (new)
~~~

Do not assume a caller with `orders:create` automatically deserves `orders:refund`. You need:

- Token verification by issuer/audience.
- Coarse route-level scopes.
- Object-level authorization by order/tenant.
- Business rules: paid order, remaining refundable balance, approval rights.
- Idempotency for refund requests.
- Rate/quota limits to prevent abuse.
- Error contracts `401/403/404/409/422/429/503` per semantics.
- Auditing and financial reconciliation.

Adding `/refunds` may leave old HTTP endpoints untouched yet **expand the attack surface and alter security policy**. Do not review only route diffs; review **data, permissions, and side effects** of the new operation.

### New endpoints must not inherit wrong default retries

If the gateway is configured to auto-retry POSTs on certain upstream errors, a new refund endpoint might be re-sent after a timeout. For financial writes, enforce idempotency and unknown-outcome modeling. **Do not apply a generic GET policy to a new POST** simply because both share a service.

## 26. Changing filter/sort defaults is also a contract change

An old list API:

~~~http
GET /v1/orders?limit=50 HTTP/1.1
Accept: application/json
~~~

The server adds optional query parameters `status` and `sort`:

~~~http
GET /v1/orders?limit=50&status=confirmed&sort=createdAt:desc HTTP/1.1
~~~

Adding filtering is usually compatible **if old requests keep identical behavior**. However, if the server changes the default of `status` from "all" to "active", or default sort from ID to date, old clients may:

- Miss cancelled/incomplete orders.
- Encounter duplicate/missing pages when using old cursors.
- Reconcile inaccurately because `totalCount` changed.
- Misinterpret `hasMore=false` because the query filter changed.
- Cache responses under the same old URI with new semantics.

### Designing query evolution

1. Keep old request behavior when parameters are omitted.
2. Declare filter/sort defaults clearly and do not change them arbitrarily.
3. Bind cursors to filters/sort/scope.
4. If new defaults are needed, consider a new endpoint/version/opt-in capability.
5. Measure new query performance, indexes, and `limit` bounds.
6. Ensure new parameters cannot accidentally bypass tenant filters.

**A new parameter is safe only when requests omitting it preserve the old contract.**

## 27. New response fields should not become required too early

A release sequence might follow:

~~~text
T0: API v1 returns id/status
T1: Server v2 supports fulfillmentChannel (optional)
T2: New clients read it when present, fall back when missing
T3: Backfill data on old resources
T4: Provider verifies all data sources populate the field
T5: Consider making field required in an appropriate profile/version
~~~

If schema v2 immediately marks `fulfillmentChannel` as required while old records lack it, the service may emit schema-invalid responses or fabricate dummy values. Moreover, un-updated server instances may keep returning the old body during rolling deployment.

### Generally safe rollout rules

- **Server supports** the new field first.
- **Server emits** the field only when data is meaningful and authorized.
- **Clients use optional reads** with appropriate fallbacks.
- **Migrate/backfill** before tightening invariants.
- **Contract tests** with bodies both containing and omitting the field.
- If a long-term mandatory requirement is needed, use a published capability/version or a clear deprecation process.

Do not use `null` to mask every gap if business consumers must distinguish "unknown", "not applicable", and "not authorized".

## 28. Expand–migrate–contract: a controlled change path

A scenario: replacing `shippingAddressText` with object `shippingAddress`. Deleting the old field immediately is breaking. The path:

~~~mermaid
flowchart LR
    A["Expand: support both old/new"] --> B["Migrate: opt-in clients, backfill"]
    B --> C["Measure: verify adoption"]
    C --> D["Contract: retire old per policy"]
~~~

### Expand phase

- Server returns both old and new fields or supports appropriate projections.
- Server can accept both old and new inputs if unambiguous.
- Old field keeps its original semantics.
- Docs define precedence if both appear.
- Monitor usage of old fields/SDKs within privacy limits.

### Migrate phase

- New clients switch to the new field.
- Old consumers continue running within the compatibility window.
- Old datasets are backfilled or mapped soundly.
- Provide versioned SDKs, test fixtures, and migration guides.
- Run canaries and consumer-driven contract tests.

### Contract phase

- Announce deprecation and end-of-support dates.
- Retire the old field only after clear policy/criteria are met and users have a path.
- If breaking changes are required, use a new version/contract.
- Check gateways, webhooks, caches, jobs, and event history.

**Never call "adding a new field and deleting the old field on the same day" an additive change.** That is a migration containing a breaking step requiring governance.

## 29. Versioning can live in multiple places yet does not protect clients automatically

Versioning approaches:

| Mechanism | Example | Considerations |
| --- | --- | --- |
| URI major version | `/v1/orders`, `/v2/orders` | Easy route separation, but duplicates routing/maintenance |
| Header/version negotiation | `API-Version: 2026-11-01` | Gateway/cache/`Vary`, discoverability and testing |
| Media type | `Accept: application/vnd.example.order-v2+json` | More complex content negotiation |
| Date-based API version | A version date in requests | Contract snapshot rules and support windows |
| Schema/event version | `schemaVersion: 2` in webhooks | Consumers must dispatch by version |
| Feature/capability opt-in | `include=fulfillmentChannel` | Useful for controlled additive migration |

No strategy automatically guarantees compatibility. For instance, keeping `/v1/orders` while changing old field meanings still breaks clients; conversely, a new field can be safely added inside v1 if the contract allows it.

### When is a new version needed?

Consider a new version/capability when:

- Old clients cannot understand the new response without code changes.
- An existing field/operation must change meaning.
- Required request data must be added.
- Old error/status behavior must change abruptly.
- New enums/workflows have no safe fallback.
- Major representation changes break cost/performance contracts.
- Clear breaking changes affect supported consumer groups.

Do not assume "every added field needs v2", nor avoid v2 when a change cannot remain compatible under the committed contract.

## 30. Sometimes a new endpoint is safer than adding a field to an old endpoint

Suppose `GET /v1/orders/{id}` returns a small object widely used on mobile. A new requirement asks for detailed delivery tracking history requiring calls to multiple sources.

Two options:

**A. Add a large `trackingHistory` array to the existing response**

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "trackingHistory": [
    {"at":"2026-11-27T07:00:00Z","location":"Depot A"},
    {"at":"2026-11-27T11:00:00Z","location":"Depot B"}
  ]
}
~~~

**B. Add a separate endpoint**

~~~text
GET /v1/orders/{id}/tracking-events
~~~

B preserves size and latency of the old endpoint and allows separate pagination/permissions/retention. However, B also needs its own auth, quota, routing, schema, and lifecycle.

### Choosing by goal

| Criterion | Add field to response | Separate endpoint |
| --- | --- | --- |
| Small, always-needed data | Usually convenient | Can be overly fragmented |
| Large or rarely used data | Can waste bandwidth/load | Usually controls load better |
| Field with different access rights | Easy to leak if field authz is missed | Easier to enforce separate policy |
| Needs own pagination | Awkward when embedded | More natural |
| Different lifecycle/TTL | Can be ambiguous | Clearer |
| Client needs single-shot updates | Fewer round trips | Extra request |
| Different cache policy | Hard to optimize together | Easier to cache separately |

Both approaches have trade-offs; there is no fixed answer. **A safe change is one with controlled impact**, not necessarily the one with the fewest endpoints.

## 31. Consumer-driven contracts: verifying the needs of real clients

An OpenAPI spec describes what the provider **publishes**, while consumer-driven contracts (CDC) reveal what a specific consumer **actually expects** in interactions.

Suppose there are five consumers:

| Consumer | Notable dependency | Risk when adding field/endpoint |
| --- | --- | --- |
| Mobile v1 | Strict status enum, parses 3 fields | New enum or unknown response field |
| ERP Adapter v1 | Forwards JSON via known DTO | Drops new field, loses semantics |
| Analytics v1 | Ingests entire JSON | New field breaks schema or stores PII |
| Admin Web v2 | Uses new `fulfillmentChannel` | Server not yet deployed or field missing |
| Partner webhook receiver | Strict schema and HMAC verification | Extra field, new event type, size/signature |

CDC tests verify **consumer expectations**, though they do not replace security/performance tests. If a consumer accidentally relies on behavior never promised by the contract, CDC tests still uncover that reality; the engineering team must then **negotiate a support policy** rather than treating every accidental assumption as an eternal contract.

### Minimal compatibility test sample

~~~python
def test_old_client_tolerates_new_response(old_client_parser):
    response_from_new_server = {
        "id": "ord_517",
        "status": "confirmed",
        "totalAmountMinor": 350000,
        "fulfillmentChannel": "partner-warehouse",
    }
    parsed = old_client_parser(response_from_new_server)
    assert parsed.id == "ord_517"
    assert parsed.status == "confirmed"


def test_old_request_keeps_semantics(new_server):
    old_request = {
        "customerId": "cus_104",
        "items": [{"sku": "A", "quantity": 1}],
    }
    result = new_server.create_order(old_request)
    assert result.delivery_preference == "standard"
    assert result.notification_sent is False


def test_new_client_handles_old_response(new_client_parser):
    old_response = {
        "id": "ord_517",
        "status": "confirmed",
        "totalAmountMinor": 350000,
    }
    parsed = new_client_parser(old_response)
    assert parsed.fulfillment_channel is None
~~~

This code is an **illustrative test** with hypothetical fixtures/harnesses and cannot run directly without defining `old_client_parser`, `new_server`, or `new_client_parser`. Default values must also match the real contract rather than being copied blindly.

### Why test against the old server too?

In rolling deployments, client v2 may release while some regions still run server v1. If client v2 **always sends the new field** or calls an undeployed endpoint, it will fail in older regions. Test **new client ↔ old server** whenever architecture permits concurrent versions.

## 32. Test matrix for an additive change

For every change, verify at least two directions:

~~~text
                 Server v1             Server v2
Client v1        Baseline              Backward compatibility
Client v2        Rolling-deploy case   New feature behavior
~~~

Large systems also involve gateways, SDKs, webhook receivers, event schemas, and database versions.

| Scenario | What to verify |
| --- | --- |
| Client v1 calls GET on server v2 | New response parses, old behavior still works |
| Client v1 POSTs to server v2 | Absent optional field keeps unchanged default |
| Client v2 calls server v1 | Fallback/feature detection or guided rejection |
| Server v2 sends new enum to client v1 | No crash, no dangerous operation executed |
| Client v1 enforces strict unknown JSON fields | May need compatibility profile/new version |
| Server omits field on old records | Client v2 does not assume always present |
| Server returns `null` field | Client distinguishes from absent per contract |
| Field has `false`/`0`/`""` | Not mistaken for missing |
| New field contains PII | Field-level auth, no-store/redaction applied |
| New field is very large | Bytes, memory, and latency stay within SLO |
| Nested object has new field | Validators/DTOs tolerate at every level |
| Enum inside array has new value | No partial-parse crash |
| Add static route next to `/{id}` | No route collision |
| Trailing slash/percent encoding | Gateway and service interpret identically |
| Add POST with side effects | Authorization/idempotency/timeouts complete |
| New route needs CORS | Preflight and actual requests work |
| New route has rate quota | Does not starve old APIs |
| Cache returns ETag after schema change | Revalidation fetches the right representation |
| Legacy SDK deserializes then forwards | Fields preserved per contract |
| OpenAPI diff reports non-breaking | Security/semantic/perf reviews still run |
| Webhook envelope adds property | Old receiver verifies and acks properly |
| New event type | Old client handles unknown safely or uses opt-in subscription |
| Old field marked deprecated | Clients still work during support window |
| Multiple backend instances | No inconsistent schemas/behaviors outside policy |
| Server rollback v2→v1 | New clients fall back or feature locks safely |

This matrix is a **template framework**. Add axes for SDK languages, regions, tenant feature flags, caching modes, and strategic consumers.

## 33. Negative tests: safety is more than "still returns 200"

An additive change can let the system return `200` with wrong data or side effects. Thus, test **what must not be permitted**.

### Invalid example

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <ordinary-customer-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [{"sku":"A","quantity":1}],
  "requestedDiscountPercent": 99
}
~~~

If the user lacks permission to set discounts, the server must reject or handle per clear policy rather than applying a 99% discount simply because the new field exists in the schema.

### Important negative assertions

- Tokens with route scope yet **no object/field permission**.
- Another tenant with a valid ID that must remain inaccessible.
- Unknown request fields report clear errors if the contract is strict.
- Old and new fields appearing together with **conflicting** values.
- Unknown enum values never auto-map to "approved".
- Out-of-range/overflow values are not silently coerced.
- Clients sending `null` when policy only permits absent.
- New routes cannot bypass WAF/gateway allowlists.
- Error bodies do not leak resources or sensitive data.
- Gateway timeouts do not cause new POSTs to auto-replay side effects.
- New endpoints are rate-limited/quota-bound without starving other callers.
- Caches never serve responses containing PII fields to other principals.

**Compatibility must not be achieved by bypassing validation and authorization.** Security, correctness, and usability are facets of the same contract.

## 34. Safe rollout: deploy capability before mandatory usage

A phased plan:

~~~mermaid
flowchart TD
    A["Contract design + ADR"] --> B["Schema diff + security review"]
    B --> C["Server supports new field/endpoint"]
    C --> D["Canary + gateway/backend metrics"]
    D --> E["New SDK/client with fallbacks"]
    E --> F["Opt-in / per-tenant feature flag"]
    F --> G["Increase adoption and monitor"]
    G --> H["Retire old parts per deprecation policy, if needed"]
~~~

### Phase 1 — contract preparation

- Clarify whether the new field is response-only, request-only, or read-write.
- Define absent, null, default, schema version, and access permissions.
- Evaluate route precedence, HTTP methods, and status/errors.
- Check existing API consumers and generated SDKs.
- Decide whether capability opt-in or versioning is needed.

### Phase 2 — server understands first

- Backend v2 accepts both old and new valid bodies.
- Gateway has policies configured for new endpoints.
- Schema is published with accurate metadata.
- Database migrations run safely alongside both old and new code.
- API does not force old clients to send the new field.

### Phase 3 — controlled client adoption

- Client v2 checks capabilities or falls back while old servers remain.
- Feature flags limit blast radius.
- Existing data is backfilled when needed.
- Webhook consumers have unknown event/field strategies.
- SDK release notes clearly explain new semantics.

### Phase 4 — observe and expand

- Canary by region/tenant/partner.
- Track parser error rates and enum errors.
- Track `4xx/5xx` by version, `p95/p99` latency, and payload bytes.
- Check authorization denials, cache behavior, and log redaction.
- Maintain a rollback that works **without deleting data or losing side effects**.

### Rollback also has limits

If server v2 already wrote new fields to the database, reverting to server v1 can cause:

- Old code failing to read new enum/database values.
- New clients failing to find fields or endpoints.
- New webhook events already delivered to receivers.
- One-way migrations unable to reverse instantly.
- New write operations having side effects un-cancelable by deploy rollback.

Hence you need a **rollback plan for code and a migration plan for data/semantics**, not just a button to swap container images.

## 35. Observing compatibility breakage before customers file bugs

Key signals:

| Metric/signal | Risk detected |
| --- | --- |
| Response deserialization errors in SDKs | Unknown field/enum/null |
| `400/422` after deployment | Changed request validation/default |
| `404/405` on new routes | Misconfigured gateway/router policy |
| Unusual `401/403` | Scope/field/object authz drift |
| Rising `429` | Overly tight new rate limit or quota |
| Rising `503/504` on old endpoints | New endpoint causing resource contention |
| Median/p99 response size | New field bloating payloads |
| Client p95/p99 latency | Longer transfer/serialization times |
| Cache hit/304 anomalies | Mismatched ETag/Cache-Control/Vary |
| Webhook delivery failures | Old consumers failing on new events |
| Dead-letter queue growth | Incompatible event payloads/schemas |
| Usage of old fields/endpoints | Assessing deprecation readiness |
| Partner support tickets | Unmeasured semantic impact feedback |
| Data quality/reconciliation mismatches | 200 OK yet wrong data flowing |

Do not monitor only server `2xx`, because a client can receive `200` and crash during deserialization. **Compatibility is experienced at the client**, so permitted SDK/consumer telemetry is very valuable. Respect privacy and bound metric labels/cardinality.

### Alerting by release cohort

If 20% of clients run SDK v1 and parser errors rise only in that group after a server v2 canary, the signal is sharper than a system-wide error rate. Segment by **SDK major version, route, region, or capability**, without collecting unnecessary user identifiers.

## 36. Case study: adding fulfillmentChannel to Orders API

**Context:**

- `GET /v1/orders/{id}` returns ID, status, and total amount.
- `POST /v1/orders` creates an order with customer/items fields.
- Partner ERP reads orders via an old adapter.
- Some mobile clients use a strict JSON deserializer.
- Business wants to add `fulfillmentChannel` in responses and optional `deliveryPreference` in requests.

### Initial proposed change

~~~diff
 {
   "id": "ord_517",
   "status": "confirmed",
-  "totalAmountMinor": 350000
+  "totalAmountMinor": 350000,
+  "fulfillmentChannel": "partner-warehouse"
 }
~~~

At the diff level, this is one new response field. Yet preflight uncovers:

1. Old mobile SDKs **reject unknown properties**.
2. ERP adapter **drops fields** when forwarding.
3. The gateway enforces a JSON response size threshold.
4. Some older orders **do not yet have** `fulfillmentChannel`.
5. Order creation has default delivery behavior that customers rely on.

### Architectural decisions

- Do not turn on the new field for all old clients immediately if current contracts/SDKs cannot tolerate it.
- Offer a **capability opt-in** or new representation/version for callers needing the field.
- Ship an SDK updating the parser for the extensible contract and test it against payloads containing the new field.
- Server adds optional `deliveryPreference` while **preserving the old default when absent**.
- Keep the response field optional until resources are reliably backfilled.
- Perform field-level authorization and privacy review.
- Deploy Adapter v2 if forwarding the field to the ERP is needed, without opening out-of-scope field forwarding.
- Test routes/gateways, payload sizes, and cache validators.

### Sample rollout flow

~~~mermaid
sequenceDiagram
    participant C as Client v1/v2
    participant G as Gateway
    participant S as Orders Service
    participant E as ERP Adapter
    C->>G: GET order (legacy profile)
    G->>S: Forward + trusted context
    S-->>G: Legacy-compatible representation
    G-->>C: Compatible response
    Note over C,S: Client v2 opts in for new field
    C->>G: GET order + capability request
    G->>S: Forward negotiated representation
    S-->>G: Body includes fulfillmentChannel when available and authorized
    G-->>C: Extended response
    S->>E: Data per adapter's own contract
~~~

**This is an illustrative option**, not a rule that every API must add capability headers. If the contract allowed unknown response fields from day one and clients are verified, emitting the field directly can suffice. What matters is basing decisions on **real consumer facts**, not guesswork.

### Lessons from the case study

One seemingly small new field pulled in requirements across SDKs, data migration, privacy, caching, operations, and partner adapters. The best solution is not always bumping the major version, but **choosing a change path with a verified contract and controlled blast radius**.

## 37. Decision workflow: additive in the same version or new contract?

When reviewing an "add-only field/endpoint" proposal, walk through these questions:

~~~mermaid
flowchart TD
    A["Proposed new field/endpoint"] --> B{"Do old requests keep their meaning?"}
    B -->|"No"| V["Design migration/version/capability"]
    B -->|"Yes"| C{"Can old clients parse and handle it?"}
    C -->|"No"| V
    C -->|"Yes"| D{"Are auth/privacy/cache/perf still intact?"}
    D -->|"No"| F["Fix policy/architecture before rollout"]
    D -->|"Yes"| E{"Can old servers coexist?"}
    E -->|"No, new clients need feature immediately"| V
    E -->|"Yes via fallback or ordered deploy"| T["Tests + canary + metrics"]
    F --> T
    T --> R["Roll out per contract"]
~~~

### Minimum questions that must be answered

**A. Structure:** Is it added to an extensible object? Are nullable/required/enum behaviors clear?

**B. Semantics:** Do identical requests before and after share defaults, side effects, and business rules?

**C. Consumers:** Do SDKs, adapters, webhook receivers, and old clients understand or safely ignore the addition?

**D. Operations:** Do route precedence, caches, timeouts, rate limits, body sizes, and pools remain within SLOs?

**E. Security:** Does the new field/endpoint leak data, exceed scopes, or enlarge the attack surface?

**F. Migration:** Under rolling deployment or rollback, which server–client pairs coexist and do they have fallbacks?

If any answer is unclear, **flag a risk requiring investigation** rather than hastily labeling it "compatible".

## 38. Common misconceptions and design mistakes

| Misconception | Why it is dangerous | Remediation |
| --- | --- | --- |
| "Adding a response field is always compatible" | Clients have strict parsers/closed schemas | Test with old SDKs/consumers |
| "JSON forces clients to ignore unknown fields" | JSON does not define validator policies | Document contract per object/direction |
| "Adding an optional request field is always safe" | Defaults or side effects of old requests change | Test absence/defaults |
| "Absent and null are the same" | PATCH/validation have different semantics | Define tri-state clearly |
| "Nullable means optional" | Can be required while allowing null | Separate required/presence from nullability |
| "Adding an enum value is never breaking" | Exhaustive switches/decoders can crash | Unknown handling or versioning |
| "An unused new field cannot hurt" | Caches/logs/mappers still process it | Privacy/perf review |
| "Adding an endpoint does not touch old endpoints" | Route collisions, pool/DB contention | Test router + shared resources |
| "GET /users/me is always clean and independent" | Can collide with `/{userId}` | Check namespaces/precedence |
| "Adding the backend endpoint is enough" | Gateway scopes, WAF, quotas, CORS missing | Full edge-to-service policy |
| "New clients need not tolerate old servers" | Rolling rollouts and lagging regions | Two-way compatibility matrix |
| "Green OpenAPI diff means safe rollout" | Misses business/perf/security semantics | Multi-dimensional review |
| "SemVer minor cannot break clients" | Version labels do not make parsers compatible | Contract tests |
| "Tolerant parsers should accept all inputs" | Unknown request fields silently ignored dangerously | Strict inputs where needed |
| "Optional fields can always return null" | Clients may treat null differently from missing | Define field availability |
| "All generated SDKs behave alike" | Deserializer/enum configs vary | Test real languages/versions |
| "Adding a field barely affects latency" | N×payload in lists grows large | Measure bytes and tail latency |
| "Changing default filter just adds capability" | Old clients can lose records | Preserve old request semantics |
| "Caching depends only on resource version" | Permission/schema representations differ | ETag/cache keys by representation |
| "Route read access allows reading every field" | Field-level privacy differs from routes | Field/response authorization |
| "Drop deprecated field right after adding new one" | Consumers have not migrated | Expand–migrate–contract |
| "Rollback just means redeploying old image" | New data/events may be unreadable | Data/schema compatibility plan |
| "200 OK proves non-breaking" | Data or side effects can be wrong | Assert business outcomes |
| "Adding webhook fields/types is always safe" | Receivers have strict schemas/unknown events | Consumer contracts + opt-in |
| "Unknown statuses should map to approved" | Can trigger dangerous actions | Fail safe and handle unknown explicitly |
| "Major version is the answer to everything" | Operational duplication and higher cost | Use only when contract demands |
| "Zero staging errors means zero consumer impact" | Staging lacks old SDKs/real partners | Consumer inventory and canary |

## 39. Pre-merge review checklist for an additive change

- [ ] Clearly described the new field/endpoint and its **business meaning**.
- [ ] Identified the direction: request, response, event, webhook, or multiple.
- [ ] Built an old/new client and old/new server matrix matching real rollout.
- [ ] Identified supported versions/SDKs/partner consumers.
- [ ] Defined type, presence, nullability, and default for the new field.
- [ ] Preserved meanings of old fields/enums/statuses.
- [ ] Tested response objects against real strict and lenient parsers.
- [ ] Ensured requests do not dangerously ignore fields clients expect to take effect.
- [ ] Tested `false`, `0`, `""`, `null`, and absent separately.
- [ ] Tested nested objects, arrays, `oneOf`/discriminators, and expanded enums.
- [ ] Verified event/webhook consumers tolerate payloads/event types per contract.
- [ ] Avoided adding required request fields to the same old contract without migration.
- [ ] Ensured legacy data/backfills do not violate new required invariants.
- [ ] Verified static and dynamic routes do not collide; tested methods/trailing slashes/encoding.
- [ ] Configured gateway/WAF/ingress policies for new endpoints.
- [ ] Verified scopes, object/field authorization, and tenant isolation.
- [ ] Conducted privacy review when adding PII/sensitive fields.
- [ ] Verified `Cache-Control`, `Vary`, `ETag`, and response logging remain accurate.
- [ ] Measured payload bytes, response times, and client memory.
- [ ] Configured rate limits, quotas, timeouts, retries, and idempotency for new operations.
- [ ] Ensured new fields do not alter default filters/sorts/pagination of old requests.
- [ ] Verified adapters/proxies intentionally preserve or project new fields.
- [ ] Completed both OpenAPI diff and semantic review, not just one.
- [ ] Added consumer-driven tests and negative tests for auth/defaults/unknown enums.
- [ ] Tested rolling deployment with old servers and new clients where applicable.
- [ ] Prepared SDK releases and migration guides with real request/response examples.
- [ ] Planned rollout via feature flags/capabilities/canaries proportional to risk.
- [ ] Added client and server metrics to detect compatibility breakage.
- [ ] Defined rollback plans covering code, schemas, data, and side effects.
- [ ] Chose clear versioning/migration/deprecation policies for any breaking changes.
- [ ] Documented what may evolve in the future, not merely the current API.

## 40. Self-practice: evaluate safety and state the evidence

**Scenario A — Adding a response field.** The API adds `fulfillmentChannel` to JSON. An old Java SDK has reject-unknown-properties enabled. Can this be considered non-breaking for that SDK?

**Hint:** No. That group needs SDK updates/testing, negotiation, or versioning/capabilities.

**Scenario B — Optional default changes.** Added optional `notifyCustomer` defaulting to true; previously old requests sent no notifications. Is this change safe?

**Hint:** Not behaviorally. Identical old requests now trigger a new side effect; preserve the old default or use an accepted migration.

**Scenario C — New enum.** Order status adds `on_hold`. An old SDK uses an exhaustive switch and defaults unrecognized states to `confirmed`. What is the risk?

**Hint:** Wrong business decision; safe unknown handling is needed, along with evaluating whether to emit the new value to old clients.

**Scenario D — Route conflict.** `GET /users/{userId}` already exists and `me` is a valid user ID. Now `GET /users/me` is added. Is there a risk?

**Hint:** Yes. Old URIs can change meaning; design an unambiguous path or compatibility strategy.

**Scenario E — New client and old server.** Web v2 starts sending `deliveryPreference=evening`; region B still runs strict-schema server v1. What happens?

**Hint:** Old server rejects requests; roll out servers first, or use controlled capability detection/fallbacks.

**Scenario F — New field with PII.** Added `personalEmail` to an API response while keeping the read route unchanged. Is that enough to mark it compatible?

**Hint:** No. Needs field authz, cache policy, log masking, and retention/privacy review.

**Scenario G — Still 200 yet losing data.** Orders API returns an added field; adapter v1 deserializes and forwards only old fields. Is this a bug?

**Hint:** Depends on the adapter contract. If it promises full-fidelity round-tripping, yes; if it is an intentional projection, update mappings when consumers need the new field.

**Scenario H — Null vs absent.** JSON Merge Patch `PATCH` receives `{"deliveryNote":null}`. Can it be treated the same as a body omitting `deliveryNote`?

**Hint:** No. Merge Patch defines null as deleting a member; evaluate media type and contract.

**Scenario I — Heavy new endpoint.** Added `POST /orders/bulk-import`, and old clients begin seeing `504` due to connection pool exhaustion. Does this violate backward compatibility?

**Hint:** It can violate operational/SLO compatibility even though old schemas did not change; capacity isolation/backpressure is needed.

**Scenario J — Large list field.** Each order adds 2 KiB of delivery history; responses return 100 orders. What must be measured?

**Hint:** Payload bytes, serialization/download time, cache size, mobile memory, and p95/p99 latency.

**Scenario K — Stale ETag.** Server changes the JSON body yet returns the same old ETag and `304` to clients. Is this valid?

**Hint:** No, if the validator no longer matches the representation; redesign ETags/cache keys.

**Scenario L — Client tolerating unknown fields.** An SDK ignores unknown fields, yet a new webhook event type carries a mandatory refund instruction. Can this event be ignored forever?

**Hint:** No if doing so violates business obligations. Needs capability/opt-in, versioning, or guaranteed migration.

**Scenario M — New field marked required immediately.** Old data lacks values. What is the risk?

**Hint:** Schema-mismatched responses, new client crashes, or fabricated defaults; do optional-first, backfill, and migrate.

**Scenario N — Default query changed.** Added `status` filter, and unfiltered requests now return only active orders. Old clients use this list for reconciliation. Is it safe?

**Hint:** No. Old requests changed meaning; preserve defaults or create a new contract.

**Scenario O — API diff reports non-breaking.** Tooling detects a new POST endpoint. Can it go straight to production without further review?

**Hint:** No. Requires authn/authz, quotas, routing, errors, idempotency, performance/capacity, and consumer tests.

**Scenario P — Rollback.** Server v2 already stored a new enum in DB, which server v1's parser does not understand. Can image v1 be rolled back safely?

**Hint:** Uncertain. Needs data compatibility/dual-read/fallback/migration planning and testing.

**Scenario Q — Endpoint or field?** Delivery history is large, rarely used, and needs separate read permissions. Should it go in `GET /orders/{id}` or a separate endpoint?

**Hint:** A separate endpoint usually lowers load and isolates policies better, though round trips and UX must be weighed; decide from measured constraints.

**Scenario R — Consumer unaware of new enum.** A client is built to receive unknown values without crashing. May it auto-enable the "confirm" action on an unknown status?

**Hint:** No. Parsers can be tolerant, yet business actions must fail safe when state is unknown.

**Scenario S — Deprecation.** Add a new field today and remove the old field next week, while partners only update quarterly. Is that reasonable?

**Hint:** Only if contracts allow it; otherwise you need a migration window, adoption evidence, and versioning/deprecation policy.

**Scenario T — Determining compatibility.** Provider tests server v2 against client v2 with 100% pass rate. Is that enough to prove non-breaking for client v1?

**Hint:** No. Must test **old client ↔ new server**, plus adapters/webhook consumers and operational factors.

## Key takeaways

**Additive describes the form of a change; compatible is a conclusion about actual behavior across systems.** Adding a response field is usually safe **when** the contract permits extensions, consumers tolerate unknown fields, and existing data meanings stay intact. Adding an optional request field is usually safe **when** old requests preserve their defaults/side effects and new clients do not blindly send fields unsupported by old servers.

Adding new endpoints also requires inspecting **route collisions, gateway auth, tenant/field authorization, quotas, timeouts, caching, idempotency, and shared resources**. New enums, nullability, nested objects, generated SDKs, webhook events, and PII fields can turn an "add-only" diff into a breaking change.

Evaluate across **old client ↔ new server**, **new client ↔ old server**, consumers/adapters, and real rollout conditions. Combine **schema diffs + consumer-driven tests + semantic/security/performance testing**, then deploy via **expand–migrate–contract** or an explicit version/capability when necessary. An evolvable API is one that **can change while integrators still interpret it correctly, handle it accurately, and operate safely**.
